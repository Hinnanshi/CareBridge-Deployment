from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import ClinicalSummary, Doctor, Patient, PatientVisit, User
from app.schemas.all_schemas import ClinicalSummaryOut, ClinicalSummaryUpdateRequest
from app.services.ai_summary_service import generate_visit_summary
from app.services.audit_service import log_audit_event
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/api/summaries", tags=["Clinical Summaries"])


def _authorize_visit(current_user: User, visit: PatientVisit, db: Session):
    if current_user.role in ("doctor", "staff"):
        return
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if patient and visit.patient_id == patient.id:
        return
    raise HTTPException(status_code=403, detail="Access denied for this clinical summary.")


@router.post("/generate/{visit_id}", response_model=ClinicalSummaryOut)
def trigger_summary_generation(
    visit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visit = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found.")
    _authorize_visit(current_user, visit, db)

    summary = generate_visit_summary(
        db,
        visit,
        force_overwrite_edited=current_user.role in ("doctor", "staff"),
    )
    log_audit_event(
        db,
        action="CLINICAL_SUMMARY_GENERATED",
        resource_type="clinical_summary",
        resource_id=str(summary.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"method": summary.generation_method, "status": summary.status},
    )
    return summary


@router.get("/visit/{visit_id}", response_model=ClinicalSummaryOut)
def get_visit_summary(
    visit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visit = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Visit not found.")
    _authorize_visit(current_user, visit, db)

    summary = (
        db.query(ClinicalSummary)
        .filter(ClinicalSummary.visit_id == visit_id)
        .order_by(ClinicalSummary.created_at.desc())
        .first()
    )
    if not summary:
        summary = generate_visit_summary(
        db,
        visit,
        force_overwrite_edited=current_user.role in ("doctor", "staff"),
    )
    return summary


@router.put("/{summary_id}", response_model=ClinicalSummaryOut)
def update_summary(
    summary_id: int,
    payload: ClinicalSummaryUpdateRequest,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    summary = db.query(ClinicalSummary).filter(ClinicalSummary.id == summary_id).first()
    if not summary:
        raise HTTPException(status_code=404, detail="Clinical summary not found.")

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(summary, field, value)

    if summary.status != "VERIFIED":
        summary.status = "EDITED"
    db.commit()
    db.refresh(summary)

    log_audit_event(
        db,
        action="CLINICAL_SUMMARY_EDITED",
        resource_type="clinical_summary",
        resource_id=str(summary.id),
        user_id=current_user.id,
        actor_role=current_user.role,
    )
    return summary


@router.post("/{summary_id}/verify", response_model=ClinicalSummaryOut)
def verify_summary(
    summary_id: int,
    current_user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    summary = db.query(ClinicalSummary).filter(ClinicalSummary.id == summary_id).first()
    if not summary:
        raise HTTPException(status_code=404, detail="Clinical summary not found.")

    doctor = db.query(Doctor).filter(Doctor.user_id == current_user.id).first()
    summary.status = "VERIFIED"
    summary.is_ai_draft = False
    summary.verified_by_doctor_id = doctor.id if doctor else None
    summary.verified_at = datetime.now(timezone.utc)

    visit = db.query(PatientVisit).filter(PatientVisit.id == summary.visit_id).first()
    if visit:
        visit.doctor_id = doctor.id if doctor else visit.doctor_id
        if visit.visit_status in ("PRE_CONSULTATION", "QUEUED", "IN_CONSULTATION"):
            visit.visit_status = "REVIEWED"
        visit.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(summary)

    log_audit_event(
        db,
        action="CLINICAL_SUMMARY_VERIFIED",
        resource_type="clinical_summary",
        resource_id=str(summary.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"visit_id": summary.visit_id},
    )
    return summary
