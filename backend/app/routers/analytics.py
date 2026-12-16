from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AuditLog,
    Patient,
    PatientVisit,
    QueueToken,
    TriageAlert,
    User,
)
from app.utils.security import require_roles

router = APIRouter(prefix="/api/analytics", tags=["OPD & Hospital Analytics"])


@router.get("/overview")
def get_hospital_analytics(
    current_user: User = Depends(require_roles("doctor", "staff")),
    db: Session = Depends(get_db),
):
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_patients = db.query(Patient).count()
    total_visits = db.query(PatientVisit).count()
    todays_visits = db.query(PatientVisit).filter(PatientVisit.created_at >= today_start).count()
    waiting_tokens = (
        db.query(QueueToken)
        .filter(QueueToken.status.in_(["WAITING", "PRIORITY_ESCALATED"]))
        .all()
    )
    in_consultation = (
        db.query(QueueToken).filter(QueueToken.status == "IN_CONSULTATION").count()
    )
    completed_consultations = (
        db.query(PatientVisit)
        .filter(PatientVisit.visit_status.in_(["REVIEWED", "COMPLETED"]))
        .count()
    )
    active_alerts = db.query(TriageAlert).filter(TriageAlert.status == "ACTIVE").count()

    avg_wait = (
        round(sum(t.estimated_wait_minutes for t in waiting_tokens) / len(waiting_tokens), 1)
        if waiting_tokens
        else 0.0
    )

    red_count = db.query(PatientVisit).filter(PatientVisit.triage_level == "RED").count()
    amber_count = db.query(PatientVisit).filter(PatientVisit.triage_level == "AMBER").count()
    green_count = db.query(PatientVisit).filter(PatientVisit.triage_level == "GREEN").count()

    # Aggregate live complaint counts + synthetic demo baseline for rich OPD charts
    live_visits = db.query(PatientVisit).all()
    complaint_counts: dict[str, int] = {}
    for v in live_visits:
        key = v.chief_complaint or "Other"
        complaint_counts[key] = complaint_counts.get(key, 0) + 1

    common_complaints = [
        {"complaint": k, "count": v}
        for k, v in sorted(complaint_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # Clearly labeled synthetic/demonstration 7-day OPD volume trend
    synthetic_daily_volume = [
        {"day": "Mon", "patients": 42, "red_flags": 3, "completed": 39},
        {"day": "Tue", "patients": 48, "red_flags": 4, "completed": 45},
        {"day": "Wed", "patients": 39, "red_flags": 2, "completed": 37},
        {"day": "Thu", "patients": 55, "red_flags": 5, "completed": 51},
        {"day": "Fri", "patients": 61, "red_flags": 4, "completed": 56},
        {"day": "Sat", "patients": 46, "red_flags": 3, "completed": 42},
        {"day": "Today (Live)", "patients": todays_visits, "red_flags": red_count, "completed": completed_consultations},
    ]

    recent_audit = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    )

    return {
        "data_notice": (
            "Live CareBridge database metrics are combined with clearly labeled synthetic/anonymized "
            "7-day OPD trend data for academic demonstration only."
        ),
        "summary": {
            "total_registered_patients": total_patients,
            "total_visits": total_visits,
            "todays_patients": todays_visits,
            "waiting_patients": len(waiting_tokens),
            "in_consultation": in_consultation,
            "completed_consultations": completed_consultations,
            "active_red_flag_alerts": active_alerts,
            "average_estimated_wait_minutes": avg_wait,
        },
        "triage_distribution": [
            {"level": "RED", "count": red_count, "color": "#dc2626"},
            {"level": "AMBER", "count": amber_count, "color": "#d97706"},
            {"level": "GREEN", "count": green_count, "color": "#0d9488"},
        ],
        "common_complaints": common_complaints,
        "daily_volume_synthetic_demo": synthetic_daily_volume,
        "recent_audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "actor_role": log.actor_role,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "created_at": log.created_at,
            }
            for log in recent_audit
        ],
    }
