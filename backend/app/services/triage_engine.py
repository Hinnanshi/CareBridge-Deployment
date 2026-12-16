from typing import Any, Dict, List, Tuple
from sqlalchemy.orm import Session

from app.models.entities import PatientVisit, QuestionnaireResponse, TriageAlert, TriageRule
from app.services.translation_service import get_complaint_label, get_symptom_label

SEVERITY_RANK = {"mild": 1, "moderate": 2, "severe": 3}
LEVEL_RANK = {"GREEN": 1, "AMBER": 2, "RED": 3}

DEFAULT_TRIAGE_RULES: List[Dict[str, Any]] = [
    {
        "rule_code": "RED_CHEST_CARDIOPULMONARY",
        "title": "Chest Discomfort with Cardiopulmonary Warning Symptoms",
        "alert_level": "RED",
        "required_chief_complaints": ["chest_discomfort", "chest discomfort", "chest pain"],
        "required_associated_symptoms": [
            "shortness_of_breath",
            "sweating",
            "left_arm_jaw_pain",
            "dizziness",
        ],
        "min_severity": None,
        "reason_template": (
            "A predefined high-priority demonstration warning rule matched the patient's responses "
            "({matched_list})."
        ),
        "recommended_action": "Immediate staff attention and human clinical triage.",
    },
    {
        "rule_code": "RED_SEVERE_BREATHING",
        "title": "Acute Breathing Difficulty with Hypoxia / Distress Indicators",
        "alert_level": "RED",
        "required_chief_complaints": ["breathing_difficulty", "shortness of breath", "breathing difficulty"],
        "required_associated_symptoms": ["bluish_lips", "shortness_of_breath", "chest_discomfort"],
        "min_severity": None,
        "reason_template": (
            "A predefined respiratory warning rule matched the patient's reported symptoms "
            "({matched_list})."
        ),
        "recommended_action": "Immediate staff attention, SpO2 check, and human clinical triage.",
    },
    {
        "rule_code": "RED_NEURO_DEFICIT",
        "title": "Neurological Warning Symptoms (Weakness / Speech / Fainting)",
        "alert_level": "RED",
        "required_chief_complaints": ["headache_dizziness", "fever", "general_followup"],
        "required_associated_symptoms": [
            "weakness_numbness",
            "slurred_speech",
            "fainting",
            "confusion",
        ],
        "min_severity": None,
        "reason_template": (
            "A predefined neurological warning rule matched the patient's reported responses "
            "({matched_list})."
        ),
        "recommended_action": "Immediate staff attention and human clinical evaluation.",
    },
    {
        "rule_code": "RED_GI_BLEEDING",
        "title": "Gastrointestinal Bleeding Warning Symptom",
        "alert_level": "RED",
        "required_chief_complaints": ["abdominal_pain"],
        "required_associated_symptoms": ["blood_in_stool_vomit"],
        "min_severity": None,
        "reason_template": (
            "A predefined gastrointestinal warning rule matched the patient's reported symptoms "
            "({matched_list})."
        ),
        "recommended_action": "Immediate staff attention and human clinical triage.",
    },
    {
        "rule_code": "AMBER_FEVER_BREATHING",
        "title": "Fever or Cough with Shortness of Breath",
        "alert_level": "AMBER",
        "required_chief_complaints": ["fever", "cough_cold"],
        "required_associated_symptoms": ["shortness_of_breath"],
        "min_severity": None,
        "reason_template": (
            "A predefined priority review rule matched fever/respiratory symptoms with breathing "
            "discomfort ({matched_list})."
        ),
        "recommended_action": "Priority nursing/doctor screening and vital signs check.",
    },
    {
        "rule_code": "AMBER_SEVERE_PRESENTATION",
        "title": "Patient-Reported Severe Symptom Intensity",
        "alert_level": "AMBER",
        "required_chief_complaints": [],
        "required_associated_symptoms": [],
        "min_severity": "severe",
        "reason_template": (
            "Patient reported severe symptom intensity for {complaint} ({matched_list})."
        ),
        "recommended_action": "Priority staff assessment to determine clinical urgency.",
    },
]


def ensure_default_triage_rules(db: Session) -> None:
    existing_codes = {r.rule_code for r in db.query(TriageRule.rule_code).all()}
    created = False
    for rule_def in DEFAULT_TRIAGE_RULES:
        if rule_def["rule_code"] not in existing_codes:
            db.add(TriageRule(**rule_def, is_demo_rule=True, is_active=True))
            created = True
    if created:
        db.commit()


def _normalize(value: str) -> str:
    return (value or "").strip().lower().replace(" ", "_")


def evaluate_questionnaire_triage(
    db: Session,
    visit: PatientVisit,
    response: QuestionnaireResponse,
) -> Tuple[str, List[TriageAlert]]:
    """
    Evaluate predefined, transparent demonstration rules against questionnaire responses.
    Low-risk rules NEVER override RED/AMBER alerts or clinician decisions.
    """
    ensure_default_triage_rules(db)
    rules = db.query(TriageRule).filter(TriageRule.is_active.is_(True)).all()

    complaint_norm = _normalize(response.chief_complaint)
    complaint_raw_lower = (response.chief_complaint or "").strip().lower()
    assoc_norms = {_normalize(s) for s in (response.associated_symptoms or [])}
    assoc_raw_lower = {(s or "").strip().lower() for s in (response.associated_symptoms or [])}
    sev_norm = (response.severity or "").strip().lower()
    sev_rank = SEVERITY_RANK.get(sev_norm, 1)

    triggered_alerts: List[TriageAlert] = []
    highest_level = visit.triage_level or "GREEN"

    for rule in rules:
        req_complaints = [c.strip().lower() for c in (rule.required_chief_complaints or [])]
        req_symptoms = [s.strip().lower() for s in (rule.required_associated_symptoms or [])]

        complaint_matches = (
            not req_complaints
            or complaint_norm in {_normalize(c) for c in req_complaints}
            or any(c in complaint_raw_lower for c in req_complaints)
        )
        if not complaint_matches:
            continue

        matched_symptom_keys: List[str] = []
        if req_symptoms:
            for sym in req_symptoms:
                sym_n = _normalize(sym)
                if sym_n in assoc_norms or any(sym in a for a in assoc_raw_lower):
                    matched_symptom_keys.append(sym_n)
            if not matched_symptom_keys:
                continue

        if rule.min_severity:
            min_rank = SEVERITY_RANK.get(rule.min_severity.lower(), 3)
            if sev_rank < min_rank:
                continue

        # Also check chest_discomfort + shortness_of_breath specifically if chest pain is selected
        complaint_label = get_complaint_label(response.chief_complaint, "en")
        triggering_labels = [complaint_label] + [
            get_symptom_label(k, "en") for k in matched_symptom_keys
        ]
        if rule.min_severity:
            triggering_labels.append(f"Severity: {response.severity}")

        matched_list_text = ", ".join(dict.fromkeys(triggering_labels))
        explanation = rule.reason_template.format(
            matched_list=matched_list_text,
            complaint=complaint_label,
        )

        # Avoid duplicating identical active rule alert for the same visit
        existing = (
            db.query(TriageAlert)
            .filter(
                TriageAlert.visit_id == visit.id,
                TriageAlert.rule_code == rule.rule_code,
                TriageAlert.status == "ACTIVE",
            )
            .first()
        )
        if existing:
            existing.triggering_symptoms = list(dict.fromkeys(triggering_labels))
            existing.explanation = explanation
            triggered_alerts.append(existing)
        else:
            alert = TriageAlert(
                visit_id=visit.id,
                patient_id=visit.patient_id,
                rule_id=rule.id,
                rule_code=rule.rule_code,
                alert_level=rule.alert_level,
                triggering_symptoms=list(dict.fromkeys(triggering_labels)),
                matched_rule_title=rule.title,
                explanation=explanation,
                recommended_action=rule.recommended_action,
                disclaimer=(
                    "Demonstration rule-based triage alert (not clinically validated). "
                    "Never overrides clinician judgement."
                ),
                status="ACTIVE",
            )
            db.add(alert)
            triggered_alerts.append(alert)

        if LEVEL_RANK.get(rule.alert_level, 1) > LEVEL_RANK.get(highest_level, 1):
            highest_level = rule.alert_level

    # Never downgrade an existing RED/AMBER visit triage level automatically
    if LEVEL_RANK.get(highest_level, 1) > LEVEL_RANK.get(visit.triage_level or "GREEN", 1):
        visit.triage_level = highest_level

    db.commit()
    for a in triggered_alerts:
        db.refresh(a)
    db.refresh(visit)

    return visit.triage_level, triggered_alerts
