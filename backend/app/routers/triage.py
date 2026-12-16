from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Patient, TriageAlert, TriageRule, User
from app.schemas.all_schemas import AcknowledgeAlertRequest, TriageAlertOut, TriageRuleOut
from app.services.audit_service import log_audit_event
from app.services.triage_engine import ensure_default_triage_rules
from app.utils.security import require_roles

router = APIRouter(prefix="/api/triage", tags=["Explainable AI Triage"])


@router.get("/rules", response_model=List[TriageRuleOut])
def list_triage_rules(
    current_user: User = Depends(require_roles("doctor", "staff", "patient")),
    db: Session = Depends(get_db),
):
    ensure_default_triage_rules(db)
    return db.query(TriageRule).order_by(TriageRule.alert_level.desc(), TriageRule.id.asc()).all()


@router.get("/alerts", response_model=List[TriageAlertOut])
def list_triage_alerts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    level_filter: Optional[str] = Query(default=None, alias="level"),
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    q = db.query(TriageAlert)
    if status_filter:
        q = q.filter(TriageAlert.status == status_filter)
    if level_filter:
        q = q.filter(TriageAlert.alert_level == level_filter)
    alerts = q.order_by(TriageAlert.created_at.desc()).all()

    patient_ids = {a.patient_id for a in alerts}
    patients = {
        p.id: p for p in db.query(Patient).filter(Patient.id.in_(patient_ids)).all()
    } if patient_ids else {}

    out = []
    for a in alerts:
        p = patients.get(a.patient_id)
        out.append(
            TriageAlertOut(
                id=a.id,
                visit_id=a.visit_id,
                patient_id=a.patient_id,
                patient_name=p.full_name if p else None,
                uhid=p.uhid if p else None,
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
        )
    return out


@router.post("/alerts/{alert_id}/acknowledge", response_model=TriageAlertOut)
def acknowledge_triage_alert(
    alert_id: int,
    payload: AcknowledgeAlertRequest,
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    alert = db.query(TriageAlert).filter(TriageAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Triage alert not found.")

    alert.status = "ACKNOWLEDGED"
    alert.acknowledged_by_user_id = current_user.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.acknowledgement_note = payload.acknowledgement_note
    db.commit()
    db.refresh(alert)

    patient = db.query(Patient).filter(Patient.id == alert.patient_id).first()

    log_audit_event(
        db,
        action="TRIAGE_ALERT_ACKNOWLEDGED",
        resource_type="triage_alert",
        resource_id=str(alert.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"alert_level": alert.alert_level, "note": payload.acknowledgement_note},
    )

    return TriageAlertOut(
        id=alert.id,
        visit_id=alert.visit_id,
        patient_id=alert.patient_id,
        patient_name=patient.full_name if patient else None,
        uhid=patient.uhid if patient else None,
        rule_code=alert.rule_code,
        alert_level=alert.alert_level,
        triggering_symptoms=alert.triggering_symptoms or [],
        matched_rule_title=alert.matched_rule_title,
        explanation=alert.explanation,
        recommended_action=alert.recommended_action,
        disclaimer=alert.disclaimer,
        status=alert.status,
        acknowledged_by_user_id=alert.acknowledged_by_user_id,
        acknowledged_at=alert.acknowledged_at,
        acknowledgement_note=alert.acknowledgement_note,
        created_at=alert.created_at,
    )
