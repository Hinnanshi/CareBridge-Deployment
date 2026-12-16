from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Doctor, Patient, PatientVisit, QueueToken, User
from app.schemas.all_schemas import QueueDoctorOut, QueueStatusUpdateRequest, QueueTokenOut
from app.services.audit_service import log_audit_event
from app.services.queue_service import (
    create_or_update_visit_token,
    serialize_queue_tokens,
    update_token_status,
)
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/api/queue", tags=["Smart Queue Management"])


@router.get("", response_model=List[QueueTokenOut])
def list_queue(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(QueueToken)
    if status_filter:
        q = q.filter(QueueToken.status == status_filter)
    tokens = q.order_by(QueueToken.priority_level.asc(), QueueToken.sequence_number.asc()).all()
    return serialize_queue_tokens(db, tokens)


@router.get("/doctors", response_model=List[QueueDoctorOut])
def list_queue_doctors(
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    return db.query(Doctor).order_by(Doctor.full_name.asc()).all()


@router.get("/my-token", response_model=Optional[QueueTokenOut])
def get_my_active_token(
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
    token = (
        db.query(QueueToken)
        .filter(QueueToken.patient_id == patient.id)
        .order_by(QueueToken.created_at.desc())
        .first()
    )
    if not token:
        return None
    return serialize_queue_tokens(db, [token])[0]


@router.post("/generate/{visit_id}", response_model=QueueTokenOut)
def generate_queue_token(
    visit_id: int,
    assigned_room: str = "OPD Room 1",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visit = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found.")
    if current_user.role == "patient":
        patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
        if not patient or visit.patient_id != patient.id:
            raise HTTPException(status_code=403, detail="Access denied.")

    token = create_or_update_visit_token(db, visit, assigned_room=assigned_room)
    log_audit_event(
        db,
        action="QUEUE_TOKEN_GENERATED",
        resource_type="queue_token",
        resource_id=str(token.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"token_number": token.token_number, "priority": token.priority_level},
    )
    return serialize_queue_tokens(db, [token])[0]


@router.patch("/{token_id}", response_model=QueueTokenOut)
def modify_queue_token(
    token_id: int,
    payload: QueueStatusUpdateRequest,
    current_user: User = Depends(require_roles("staff", "doctor")),
    db: Session = Depends(get_db),
):
    token = db.query(QueueToken).filter(QueueToken.id == token_id).first()
    if not token:
        raise HTTPException(status_code=404, detail="Queue token not found.")

    if payload.doctor_id is not None:
        doctor = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found.")

    updated = update_token_status(
        db,
        token,
        status=payload.status,
        assigned_room=payload.assigned_room,
        doctor_id=payload.doctor_id,
        priority_level=payload.priority_level,
        is_priority_escalated=payload.is_priority_escalated,
    )
    log_audit_event(
        db,
        action="QUEUE_TOKEN_UPDATED",
        resource_type="queue_token",
        resource_id=str(updated.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details=payload.model_dump(exclude_unset=True),
    )
    return serialize_queue_tokens(db, [updated])[0]
