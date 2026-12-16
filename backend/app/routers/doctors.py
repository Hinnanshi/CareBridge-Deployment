from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    ClinicalSummary,
    Doctor,
    MedicalDocument,
    Patient,
    PatientVisit,
    QuestionnaireResponse,
    QueueToken,
    TriageAlert,
    User,
)
from app.schemas.all_schemas import (
    ClinicalSummaryOut,
    DoctorVerifyVisitRequest,
    MedicalDocumentOut,
    PatientResponse,
    QuestionnaireResponseOut,
    TriageAlertOut,
)
from app.services.ai_summary_service import generate_visit_summary
from app.services.audit_service import log_audit_event
from app.services.queue_service import recalculate_queue_estimates, serialize_queue_tokens
from app.utils.security import require_roles

router = APIRouter(prefix="/api/doctors", tags=["Doctor Clinical Workspace"])


@router.get("/dashboard")
def get_doctor_dashboard(
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
    visits = (
        db.query(PatientVisit)
        .order_by(PatientVisit.created_at.desc())
        .all()
    )

    patient_ids = {v.patient_id for v in visits}
    patients = {
        p.id: p for p in db.query(Patient).filter(Patient.id.in_(patient_ids)).all()
    } if patient_ids else {}

    visit_cards = []
    for v in visits:
        p = patients.get(v.patient_id)
        token = db.query(QueueToken).filter(QueueToken.visit_id == v.id).first()
        summary = (
            db.query(ClinicalSummary)
            .filter(ClinicalSummary.visit_id == v.id)
            .order_by(ClinicalSummary.created_at.desc())
            .first()
        )
        active_alerts = (
            db.query(TriageAlert)
            .filter(TriageAlert.visit_id == v.id, TriageAlert.status == "ACTIVE")
            .count()
        )
        visit_cards.append(
            {
                "visit_id": v.id,
                "visit_code": v.visit_code,
                "patient_id": v.patient_id,
                "patient_name": p.full_name if p else "Unknown",
                "uhid": p.uhid if p else "",
                "age": p.age if p else None,
                "gender": p.gender if p else None,
                "chief_complaint": v.chief_complaint,
                "visit_status": v.visit_status,
                "triage_level": v.triage_level,
                "token_number": token.token_number if token else None,
                "queue_status": token.status if token else None,
                "priority_level": token.priority_level if token else 3,
                "is_priority_escalated": token.is_priority_escalated if token else False,
                "summary_status": summary.status if summary else "NONE",
                "active_alerts_count": active_alerts,
                "created_at": v.created_at,
            }
        )

    # Sort so RED triage / staff-escalated / active queue visits appear clearly at the top
    triage_order = {"RED": 0, "AMBER": 1, "GREEN": 2}
    visit_cards.sort(
        key=lambda c: (
            0 if c["visit_status"] in ("IN_CONSULTATION", "QUEUED", "PRE_CONSULTATION") else 1,
            0 if c["is_priority_escalated"] else 1,
            min(triage_order.get(c["triage_level"], 2), max(0, (c["priority_level"] or 3) - 1)),
        )
    )

    active_red_alerts = (
        db.query(TriageAlert)
        .filter(TriageAlert.alert_level == "RED", TriageAlert.status == "ACTIVE")
        .count()
    )

    return {
        "doctor": {
            "id": doctor.id if doctor else None,
            "full_name": doctor.full_name if doctor else current_user.full_name,
            "specialization": doctor.specialization if doctor else "General Medicine",
            "department": doctor.department if doctor else "OPD",
        },
        "stats": {
            "total_visits": len(visits),
            "pending_review": sum(1 for v in visits if v.visit_status in ("PRE_CONSULTATION", "QUEUED", "IN_CONSULTATION")),
            "reviewed_or_completed": sum(1 for v in visits if v.visit_status in ("REVIEWED", "COMPLETED")),
            "active_red_alerts": active_red_alerts,
        },
        "visits": visit_cards,
    }


@router.get("/visits/{visit_id}")
def get_doctor_visit_workspace(
    visit_id: int,
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    visit = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found.")

    patient = db.query(Patient).filter(Patient.id == visit.patient_id).first()
    questionnaires = (
        db.query(QuestionnaireResponse)
        .filter(QuestionnaireResponse.visit_id == visit.id)
        .order_by(QuestionnaireResponse.created_at.desc())
        .all()
    )
    documents = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )
    alerts = (
        db.query(TriageAlert)
        .filter(TriageAlert.visit_id == visit.id)
        .order_by(TriageAlert.created_at.desc())
        .all()
    )
    summary = (
        db.query(ClinicalSummary)
        .filter(ClinicalSummary.visit_id == visit.id)
        .order_by(ClinicalSummary.created_at.desc())
        .first()
    )
    if not summary:
        summary = generate_visit_summary(db, visit)

    token = db.query(QueueToken).filter(QueueToken.visit_id == visit.id).first()
    previous_visits = (
        db.query(PatientVisit)
        .filter(PatientVisit.patient_id == patient.id, PatientVisit.id != visit.id)
        .order_by(PatientVisit.created_at.desc())
        .all()
    )

    return {
        "visit": {
            "id": visit.id,
            "visit_code": visit.visit_code,
            "chief_complaint": visit.chief_complaint,
            "visit_status": visit.visit_status,
            "triage_level": visit.triage_level,
            "doctor_notes": visit.doctor_notes,
            "reviewed_at": visit.reviewed_at,
            "created_at": visit.created_at,
        },
        "patient": PatientResponse.model_validate(patient),
        "questionnaires": [QuestionnaireResponseOut.model_validate(q) for q in questionnaires],
        "documents": [MedicalDocumentOut.model_validate(d) for d in documents],
        "alerts": [
            TriageAlertOut(
                id=a.id,
                visit_id=a.visit_id,
                patient_id=a.patient_id,
                patient_name=patient.full_name,
                uhid=patient.uhid,
                rule_code=a.rule_code,
                alert_level=a.alert_level,
                triggering_symptoms=a.triggering_symptoms or [],
                matched_rule_title=a.matched_rule_title,
                explanation=a.explanation,
                recommended_action=a.recommended_action,
                disclaimer=a.disclaimer,
                status=a.status,
                acknowledged_by_user_id=a.acknowledged_by_user_id,
                acknowledged_at=a.acknowledged_at,
                acknowledgement_note=a.acknowledgement_note,
                created_at=a.created_at,
            )
            for a in alerts
        ],
        "clinical_summary": ClinicalSummaryOut.model_validate(summary),
        "queue_token": serialize_queue_tokens(db, [token])[0] if token else None,
        "previous_visits": [
            {
                "id": pv.id,
                "visit_code": pv.visit_code,
                "chief_complaint": pv.chief_complaint,
                "visit_status": pv.visit_status,
                "triage_level": pv.triage_level,
                "doctor_notes": pv.doctor_notes,
                "created_at": pv.created_at,
            }
            for pv in previous_visits
        ],
    }


@router.post("/visits/{visit_id}/review")
def verify_and_review_visit(
    visit_id: int,
    payload: DoctorVerifyVisitRequest,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    visit = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found.")

    doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
    now = datetime.now(timezone.utc)

    visit.doctor_id = doctor.id if doctor else visit.doctor_id
    visit.visit_status = payload.visit_status
    if payload.doctor_notes is not None:
        visit.doctor_notes = payload.doctor_notes
    visit.reviewed_at = now

    if payload.verify_summary:
        summary = (
            db.query(ClinicalSummary)
            .filter(ClinicalSummary.visit_id == visit.id)
            .order_by(ClinicalSummary.created_at.desc())
            .first()
        )
        if summary:
            summary.status = "VERIFIED"
            summary.is_ai_draft = False
            summary.verified_by_doctor_id = doctor.id if doctor else None
            summary.verified_at = now
            if payload.doctor_notes is not None:
                summary.doctor_notes = payload.doctor_notes

    if payload.visit_status == "COMPLETED":
        token = db.query(QueueToken).filter(QueueToken.visit_id == visit.id).first()
        if token and token.status != "COMPLETED":
            token.status = "COMPLETED"
            token.completed_at = now
            recalculate_queue_estimates(db)

    db.commit()
    db.refresh(visit)

    log_audit_event(
        db,
        action="DOCTOR_VISIT_REVIEWED",
        resource_type="patient_visit",
        resource_id=str(visit.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"visit_status": visit.visit_status, "verify_summary": payload.verify_summary},
    )
    return {"message": "Visit reviewed and updated by doctor.", "visit_status": visit.visit_status}
