from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    ConsentRecord,
    Patient,
    PatientVisit,
    QuestionnaireResponse,
    QueueToken,
    User,
)
from app.schemas.all_schemas import (
    ClinicalSummaryOut,
    QuestionnaireResponseOut,
    QuestionnaireSubmitRequest,
    TriageAlertOut,
)
from app.services.ai_summary_service import generate_visit_summary
from app.services.audit_service import log_audit_event
from app.services.queue_service import create_or_update_visit_token, serialize_queue_tokens
from app.services.translation_service import QUESTIONNAIRE_CONFIG, get_complaint_label
from app.services.triage_engine import evaluate_questionnaire_triage
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/api/questionnaire", tags=["Symptom Questionnaire"])


@router.get("/config")
def get_questionnaire_config():
    return QUESTIONNAIRE_CONFIG


@router.get("/active-visit")
def get_active_patient_visit(
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    """Return the patient's latest PRE_CONSULTATION or QUEUED visit so they can update it without duplicating tokens."""
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")

    active_visit = (
        db.query(PatientVisit)
        .filter(
            PatientVisit.patient_id == patient.id,
            PatientVisit.visit_status.in_(["PRE_CONSULTATION", "QUEUED"]),
        )
        .order_by(PatientVisit.created_at.desc())
        .first()
    )
    if not active_visit:
        return None

    latest_qr = (
        db.query(QuestionnaireResponse)
        .filter(QuestionnaireResponse.visit_id == active_visit.id)
        .order_by(QuestionnaireResponse.created_at.desc())
        .first()
    )
    token = db.query(QueueToken).filter(QueueToken.visit_id == active_visit.id).first()
    return {
        "visit_id": active_visit.id,
        "visit_code": active_visit.visit_code,
        "visit_status": active_visit.visit_status,
        "triage_level": active_visit.triage_level,
        "chief_complaint": active_visit.chief_complaint,
        "queue_token": serialize_queue_tokens(db, [token])[0] if token else None,
        "latest_questionnaire": QuestionnaireResponseOut.model_validate(latest_qr) if latest_qr else None,
    }


@router.post("/submit")
def submit_questionnaire(
    payload: QuestionnaireSubmitRequest,
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")

    latest_consent = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == current_user.id)
        .order_by(ConsentRecord.consented_at.desc())
        .first()
    )
    if not latest_consent or not latest_consent.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active patient consent is required before submitting medical history.",
        )

    # Update medical history fields on patient profile if provided
    if payload.existing_conditions is not None:
        patient.existing_conditions = payload.existing_conditions
    if payload.previous_surgeries is not None:
        patient.previous_surgeries = payload.previous_surgeries
    if payload.current_medications is not None:
        patient.current_medications = payload.current_medications
    if payload.known_allergies is not None:
        patient.known_allergies = payload.known_allergies
    if payload.family_history is not None:
        patient.family_history = payload.family_history

    visit = None
    is_visit_update = False
    if payload.visit_id:
        visit = (
            db.query(PatientVisit)
            .filter(PatientVisit.id == payload.visit_id, PatientVisit.patient_id == patient.id)
            .first()
        )
        if not visit:
            raise HTTPException(status_code=404, detail="Referenced visit not found.")
        if visit.visit_status not in ("PRE_CONSULTATION", "QUEUED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only PRE_CONSULTATION or QUEUED visits can be updated. Please start a new consultation.",
            )
        is_visit_update = True

    complaint_label = get_complaint_label(payload.chief_complaint, "en")
    if not visit:
        max_visit_id = db.query(func.max(PatientVisit.id)).scalar() or 0
        visit_code = f"VST-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{max_visit_id + 1:04d}"
        visit = PatientVisit(
            patient_id=patient.id,
            visit_code=visit_code,
            chief_complaint=complaint_label,
            visit_status="PRE_CONSULTATION",
            triage_level="GREEN",
        )
        db.add(visit)
        db.flush()
    else:
        visit.chief_complaint = complaint_label

    qr = QuestionnaireResponse(
        visit_id=visit.id,
        patient_id=patient.id,
        language=payload.language,
        chief_complaint=payload.chief_complaint,
        duration=payload.duration,
        severity=payload.severity,
        associated_symptoms=payload.associated_symptoms,
        followup_answers=payload.followup_answers,
        additional_notes=payload.additional_notes,
        input_mode=payload.input_mode,
        raw_answers=payload.model_dump(),
    )
    db.add(qr)
    db.commit()
    db.refresh(qr)
    db.refresh(visit)

    # 1) Evaluate Explainable AI Triage Engine
    triage_level, alerts = evaluate_questionnaire_triage(db, visit, qr)

    # 2) Generate Clinical Summary Draft (if requested)
    summary_out = None
    if payload.generate_summary:
        summary = generate_visit_summary(db, visit)
        summary_out = ClinicalSummaryOut.model_validate(summary)

    # 3) Generate / escalate Queue Token (if requested)
    token_out = None
    if payload.assign_queue_token:
        token = create_or_update_visit_token(db, visit)
        token_out = serialize_queue_tokens(db, [token])[0]

    log_audit_event(
        db,
        action="QUESTIONNAIRE_SUBMITTED",
        resource_type="patient_visit",
        resource_id=str(visit.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={
            "triage_level": triage_level,
            "alerts_triggered": len(alerts),
            "input_mode": payload.input_mode,
        },
    )

    return {
        "visit_id": visit.id,
        "visit_code": visit.visit_code,
        "is_visit_update": is_visit_update,
        "triage_level": triage_level,
        "questionnaire": QuestionnaireResponseOut.model_validate(qr),
        "alerts": [
            TriageAlertOut(
                **{
                    **{c.name: getattr(a, c.name) for c in a.__table__.columns},
                    "patient_name": patient.full_name,
                    "uhid": patient.uhid,
                }
            )
            for a in alerts
        ],
        "clinical_summary": summary_out,
        "queue_token": token_out,
    }


@router.get("/visit/{visit_id}", response_model=list[QuestionnaireResponseOut])
def get_visit_questionnaires(
    visit_id: int,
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
    return (
        db.query(QuestionnaireResponse)
        .filter(QuestionnaireResponse.visit_id == visit_id)
        .order_by(QuestionnaireResponse.created_at.desc())
        .all()
    )
