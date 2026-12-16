from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    ClinicalSummary,
    MedicalDocument,
    Patient,
    PatientVisit,
    QuestionnaireResponse,
    QueueToken,
    TriageAlert,
    User,
)
from app.schemas.all_schemas import PatientProfileUpdate, PatientResponse
from app.services.audit_service import log_audit_event
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/api/patients", tags=["Patients & Timeline"])


def _check_patient_access(current_user: User, patient: Patient):
    if current_user.role in ("doctor", "staff"):
        return
    if current_user.role == "patient" and patient.user_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access this patient record.",
    )


@router.get("", response_model=List[PatientResponse])
def list_patients(
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(Patient)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Patient.full_name.ilike(term),
                Patient.uhid.ilike(term),
                Patient.phone.ilike(term),
            )
        )
    return q.order_by(Patient.created_at.desc()).all()


@router.get("/me", response_model=PatientResponse)
def get_my_patient_profile(
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
    return patient


@router.put("/me", response_model=PatientResponse)
def update_my_patient_profile(
    payload: PatientProfileUpdate,
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")

    data = payload.model_dump(exclude_unset=True)
    lang = data.pop("preferred_language", None)
    if lang:
        current_user.preferred_language = lang
    for k, v in data.items():
        setattr(patient, k, v)
    if "full_name" in data and data["full_name"]:
        current_user.full_name = data["full_name"]

    db.commit()
    db.refresh(patient)
    log_audit_event(
        db,
        action="PATIENT_PROFILE_UPDATED",
        resource_type="patient",
        resource_id=str(patient.id),
        user_id=current_user.id,
        actor_role=current_user.role,
    )
    return patient


@router.get("/{patient_id}", response_model=PatientResponse)
def get_patient(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    _check_patient_access(current_user, patient)
    return patient


@router.get("/{patient_id}/timeline")
def get_patient_timeline(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    _check_patient_access(current_user, patient)

    visits = (
        db.query(PatientVisit)
        .filter(PatientVisit.patient_id == patient.id)
        .order_by(PatientVisit.created_at.desc())
        .all()
    )
    documents = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )

    timeline_events = []
    for v in visits:
        qr = (
            db.query(QuestionnaireResponse)
            .filter(QuestionnaireResponse.visit_id == v.id)
            .order_by(QuestionnaireResponse.created_at.desc())
            .first()
        )
        summary = (
            db.query(ClinicalSummary)
            .filter(ClinicalSummary.visit_id == v.id)
            .order_by(ClinicalSummary.created_at.desc())
            .first()
        )
        alerts = (
            db.query(TriageAlert)
            .filter(TriageAlert.visit_id == v.id)
            .order_by(TriageAlert.created_at.desc())
            .all()
        )
        token = db.query(QueueToken).filter(QueueToken.visit_id == v.id).first()

        timeline_events.append(
            {
                "event_type": "VISIT",
                "timestamp": v.created_at,
                "visit_id": v.id,
                "visit_code": v.visit_code,
                "chief_complaint": v.chief_complaint,
                "visit_status": v.visit_status,
                "triage_level": v.triage_level,
                "doctor_notes": v.doctor_notes,
                "reviewed_at": v.reviewed_at,
                "token_number": token.token_number if token else None,
                "questionnaire": {
                    "duration": qr.duration,
                    "severity": qr.severity,
                    "associated_symptoms": qr.associated_symptoms,
                    "input_mode": qr.input_mode,
                    "additional_notes": qr.additional_notes,
                }
                if qr
                else None,
                "clinical_summary": {
                    "id": summary.id,
                    "status": summary.status,
                    "is_ai_draft": summary.is_ai_draft,
                    "chief_complaint": summary.chief_complaint,
                    "history_of_present_illness": summary.history_of_present_illness,
                    "current_medications": summary.current_medications,
                    "key_investigations": summary.key_investigations,
                    "red_flag_information": summary.red_flag_information,
                    "verified_at": summary.verified_at,
                }
                if summary
                else None,
                "alerts": [
                    {
                        "id": a.id,
                        "alert_level": a.alert_level,
                        "matched_rule_title": a.matched_rule_title,
                        "triggering_symptoms": a.triggering_symptoms,
                        "explanation": a.explanation,
                        "status": a.status,
                    }
                    for a in alerts
                ],
            }
        )

    for doc in documents:
        ext = doc.extracted_data
        timeline_events.append(
            {
                "event_type": "DOCUMENT",
                "timestamp": doc.created_at,
                "document_id": doc.id,
                "visit_id": doc.visit_id,
                "document_type": doc.document_type,
                "original_filename": doc.original_filename,
                "ocr_status": doc.ocr_status,
                "extracted_data": {
                    "verification_status": ext.verification_status,
                    "document_date_extracted": ext.document_date_extracted,
                    "medicines": ext.medicines,
                    "investigations": ext.investigations,
                }
                if ext
                else None,
            }
        )

    timeline_events.sort(key=lambda item: item["timestamp"], reverse=True)

    return {
        "patient": PatientResponse.model_validate(patient),
        "events": timeline_events,
    }
