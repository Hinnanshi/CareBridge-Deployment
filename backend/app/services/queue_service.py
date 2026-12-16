from datetime import datetime, timezone
from typing import Dict, List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import Doctor, Patient, PatientVisit, QueueToken
from app.utils.config import get_settings

settings = get_settings()

TRIAGE_TO_PRIORITY = {
    "RED": 1,
    "AMBER": 2,
    "GREEN": 3,
}


def recalculate_queue_estimates(db: Session) -> None:
    """Recompute estimated waiting times for active waiting tokens based on priority order."""
    active_tokens = (
        db.query(QueueToken)
        .filter(QueueToken.status.in_(["WAITING", "PRIORITY_ESCALATED"]))
        .order_by(QueueToken.priority_level.asc(), QueueToken.sequence_number.asc())
        .all()
    )
    avg_mins = max(1, settings.AVG_CONSULTATION_MINUTES)
    for idx, token in enumerate(active_tokens):
        token.estimated_wait_minutes = idx * avg_mins
    db.commit()


def create_or_update_visit_token(
    db: Session,
    visit: PatientVisit,
    assigned_room: str = "OPD Room 1",
) -> QueueToken:
    existing = db.query(QueueToken).filter(QueueToken.visit_id == visit.id).first()
    priority = TRIAGE_TO_PRIORITY.get(visit.triage_level or "GREEN", 3)

    if existing:
        if priority < existing.priority_level:
            existing.priority_level = priority
            if priority == 1:
                existing.is_priority_escalated = True
                if existing.status == "WAITING":
                    existing.status = "PRIORITY_ESCALATED"
        db.commit()
        recalculate_queue_estimates(db)
        db.refresh(existing)
        return existing

    max_seq = db.query(func.max(QueueToken.sequence_number)).scalar() or 0
    next_seq = max_seq + 1
    token_number = f"CB-{next_seq:03d}"

    is_escalated = priority == 1
    initial_status = "PRIORITY_ESCALATED" if is_escalated else "WAITING"

    token = QueueToken(
        visit_id=visit.id,
        patient_id=visit.patient_id,
        token_number=token_number,
        sequence_number=next_seq,
        priority_level=priority,
        status=initial_status,
        assigned_room=assigned_room,
        estimated_wait_minutes=0,
        is_priority_escalated=is_escalated,
    )
    db.add(token)
    if visit.visit_status == "PRE_CONSULTATION":
        visit.visit_status = "QUEUED"
    db.commit()
    recalculate_queue_estimates(db)
    db.refresh(token)
    return token


def serialize_queue_tokens(db: Session, tokens: List[QueueToken]) -> List[Dict]:
    waiting_ordered = (
        db.query(QueueToken)
        .filter(QueueToken.status.in_(["WAITING", "PRIORITY_ESCALATED"]))
        .order_by(QueueToken.priority_level.asc(), QueueToken.sequence_number.asc())
        .all()
    )
    ahead_map = {t.id: idx for idx, t in enumerate(waiting_ordered)}

    patient_ids = {t.patient_id for t in tokens}
    visit_ids = {t.visit_id for t in tokens}
    patients = {
        p.id: p for p in db.query(Patient).filter(Patient.id.in_(patient_ids)).all()
    } if patient_ids else {}
    visits = {
        v.id: v for v in db.query(PatientVisit).filter(PatientVisit.id.in_(visit_ids)).all()
    } if visit_ids else {}
    doctor_ids = {v.doctor_id for v in visits.values() if v.doctor_id is not None}
    doctors = {
        d.id: d for d in db.query(Doctor).filter(Doctor.id.in_(doctor_ids)).all()
    } if doctor_ids else {}

    result: List[Dict] = []
    for t in tokens:
        p = patients.get(t.patient_id)
        v = visits.get(t.visit_id)
        d = doctors.get(v.doctor_id) if v and v.doctor_id else None
        ahead = ahead_map.get(t.id, 0)
        result.append(
            {
                "id": t.id,
                "visit_id": t.visit_id,
                "patient_id": t.patient_id,
                "doctor_id": d.id if d else None,
                "doctor_name": d.full_name if d else None,
                "department": d.department if d else None,
                "patient_name": p.full_name if p else None,
                "uhid": p.uhid if p else None,
                "chief_complaint": v.chief_complaint if v else None,
                "triage_level": v.triage_level if v else "GREEN",
                "token_number": t.token_number,
                "sequence_number": t.sequence_number,
                "priority_level": t.priority_level,
                "status": t.status,
                "assigned_room": t.assigned_room,
                "patients_ahead": ahead,
                "estimated_wait_minutes": t.estimated_wait_minutes,
                "estimate_label": "Estimated wait time (subject to clinical prioritization by staff)",
                "is_priority_escalated": t.is_priority_escalated,
                "called_at": t.called_at,
                "completed_at": t.completed_at,
                "created_at": t.created_at,
            }
        )
    return result


def update_token_status(
    db: Session,
    token: QueueToken,
    status: str | None = None,
    assigned_room: str | None = None,
    doctor_id: int | None = None,
    priority_level: int | None = None,
    is_priority_escalated: bool | None = None,
) -> QueueToken:
    now = datetime.now(timezone.utc)
    visit = db.query(PatientVisit).filter(PatientVisit.id == token.visit_id).first()

    if status:
        token.status = status
        if status == "IN_CONSULTATION":
            token.called_at = token.called_at or now
            if visit:
                visit.visit_status = "IN_CONSULTATION"
        elif status == "COMPLETED":
            token.completed_at = now
            if visit and visit.visit_status not in ("REVIEWED", "COMPLETED"):
                visit.visit_status = "COMPLETED"
        elif status == "PRIORITY_ESCALATED":
            token.is_priority_escalated = True
            token.priority_level = min(token.priority_level, 1)
        elif status == "CANCELLED":
            token.completed_at = now
            if visit and visit.visit_status == "QUEUED":
                visit.visit_status = "PRE_CONSULTATION"

    if assigned_room:
        token.assigned_room = assigned_room
    if doctor_id is not None and visit:
        visit.doctor_id = doctor_id
    if priority_level is not None:
        token.priority_level = priority_level
    if is_priority_escalated is not None:
        token.is_priority_escalated = is_priority_escalated

    db.commit()
    recalculate_queue_estimates(db)
    db.refresh(token)
    return token
