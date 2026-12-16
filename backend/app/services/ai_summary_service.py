import json
from typing import Any, Dict, List
import httpx
from sqlalchemy.orm import Session

from app.models.entities import (
    ClinicalSummary,
    MedicalDocument,
    Patient,
    PatientVisit,
    QuestionnaireResponse,
    TriageAlert,
)
from app.services.translation_service import get_complaint_label, get_symptom_label
from app.utils.config import get_settings

settings = get_settings()


def _format_list(items: List[str], empty_label: str = "None reported by patient") -> str:
    cleaned = [str(x).strip() for x in (items or []) if str(x).strip()]
    return ", ".join(cleaned) if cleaned else empty_label


def _build_template_summary(
    patient: Patient,
    visit: PatientVisit,
    questionnaire: QuestionnaireResponse | None,
    documents: List[MedicalDocument],
    previous_visits: List[PatientVisit],
    alerts: List[TriageAlert],
) -> Dict[str, str]:
    complaint_en = (
        get_complaint_label(questionnaire.chief_complaint, "en")
        if questionnaire
        else visit.chief_complaint
    )

    if questionnaire:
        assoc_labels = [get_symptom_label(s, "en") for s in (questionnaire.associated_symptoms or [])]
        followup_parts = [
            f"{k.replace('_', ' ').title()}: {v}"
            for k, v in (questionnaire.followup_answers or {}).items()
            if v is not None and str(v).strip() != ""
        ]
        hpi_lines = [
            f"{patient.age}-year-old {patient.gender} presenting with {complaint_en} "
            f"for {questionnaire.duration} (reported severity: {questionnaire.severity})."
        ]
        if assoc_labels:
            hpi_lines.append(f"Associated symptoms: {', '.join(assoc_labels)}.")
        else:
            hpi_lines.append("Associated symptoms: None selected.")
        if followup_parts:
            hpi_lines.append("Follow-up responses: " + "; ".join(followup_parts) + ".")
        if questionnaire.additional_notes:
            hpi_lines.append(f"Patient notes ({questionnaire.input_mode}): {questionnaire.additional_notes}")
        hpi_text = " ".join(hpi_lines)
    else:
        hpi_text = "Structured questionnaire not yet completed for this visit."

    pmh_parts = [
        f"Existing conditions: {_format_list(patient.existing_conditions)}",
        f"Previous surgeries: {_format_list(patient.previous_surgeries)}",
        f"Family history: {patient.family_history or 'None reported'}",
    ]
    pmh_text = " | ".join(pmh_parts)

    # Combine profile meds + extracted prescription meds
    med_entries: List[str] = list(patient.current_medications or [])
    inv_entries: List[str] = []
    for doc in documents:
        ext = doc.extracted_data
        if not ext:
            continue
        for m in (ext.medicines or []):
            strength = m.get("strength") or m.get("dosage") or "Needs Verification"
            freq = m.get("frequency") or "Needs Verification"
            dur = m.get("duration")
            dur_part = f", {dur}" if dur else ""
            label = f"{m.get('name', 'Unknown')} ({strength}, {freq}{dur_part}) [OCR: {ext.verification_status}]"
            med_entries.append(label)
        for inv in (ext.investigations or []):
            inv_label = (
                f"{inv.get('name', 'Test')}: {inv.get('value', '?')} {inv.get('unit', '')} "
                f"(Ref: {inv.get('reference_range', 'Not visible')}) [{ext.verification_status}]"
            )
            inv_entries.append(inv_label)

    meds_text = _format_list(med_entries, "No current medications reported")
    allergies_text = _format_list(patient.known_allergies, "No known allergies reported")
    investigations_text = (
        "; ".join(inv_entries)
        if inv_entries
        else "No laboratory investigation values extracted for this visit."
    )

    if previous_visits:
        prev_items = [
            f"{pv.created_at.strftime('%Y-%m-%d')}: {get_complaint_label(pv.chief_complaint, 'en')} "
            f"(Status: {pv.visit_status}, Triage: {pv.triage_level})"
            for pv in previous_visits[:5]
        ]
        prev_text = " | ".join(prev_items)
    else:
        prev_text = "No prior recorded visits in CareBridge."

    if alerts:
        rf_items = [
            f"[{a.alert_level}] {a.matched_rule_title} — Triggered by: {', '.join(a.triggering_symptoms or [])}. "
            f"Action: {a.recommended_action} (Alert status: {a.status})"
            for a in alerts
        ]
        red_flag_text = " | ".join(rf_items)
    else:
        red_flag_text = f"No red-flag rules triggered (Current triage level: {visit.triage_level})."

    return {
        "chief_complaint": f"{complaint_en} ({questionnaire.duration if questionnaire else 'Duration not recorded'})",
        "history_of_present_illness": hpi_text,
        "past_medical_history": pmh_text,
        "current_medications": meds_text,
        "known_allergies": allergies_text,
        "key_investigations": investigations_text,
        "relevant_previous_records": prev_text,
        "red_flag_information": red_flag_text,
    }


def _optional_llm_summary(context_payload: Dict[str, Any], template_fallback: Dict[str, str]) -> tuple[Dict[str, str], str]:
    if not settings.OPENAI_API_KEY:
        return template_fallback, "template_fallback"

    base_url = (settings.LLM_API_BASE_URL or "https://api.openai.com/v1").rstrip("/")
    prompt = (
        "Summarize the patient pre-consultation data below into a concise, factual draft for a doctor. "
        "STRICT RULES: Never diagnose, never prescribe or suggest medicines/dosages, never invent missing facts. "
        "Return strict JSON with keys: chief_complaint, history_of_present_illness, past_medical_history, "
        "current_medications, known_allergies, key_investigations, relevant_previous_records, red_flag_information.\n\n"
        f"DATA:\n{json.dumps(context_payload, default=str)[:5000]}"
    )
    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": "You generate non-diagnostic pre-consultation clinical summary drafts requiring doctor verification.",
                    },
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=18.0,
        )
        if resp.status_code == 200:
            parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
            merged = {k: str(parsed.get(k) or template_fallback[k]) for k in template_fallback}
            return merged, "llm"
    except Exception:
        pass
    return template_fallback, "template_fallback"


def generate_visit_summary(
    db: Session,
    visit: PatientVisit,
    force_overwrite_edited: bool = False,
) -> ClinicalSummary:
    existing = (
        db.query(ClinicalSummary)
        .filter(ClinicalSummary.visit_id == visit.id)
        .order_by(ClinicalSummary.created_at.desc())
        .first()
    )
    if existing:
        if existing.status == "VERIFIED":
            return existing
        if existing.status == "EDITED" and not force_overwrite_edited:
            return existing

    patient = db.query(Patient).filter(Patient.id == visit.patient_id).first()
    questionnaire = (
        db.query(QuestionnaireResponse)
        .filter(QuestionnaireResponse.visit_id == visit.id)
        .order_by(QuestionnaireResponse.created_at.desc())
        .first()
    )
    documents = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == visit.patient_id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )
    previous_visits = (
        db.query(PatientVisit)
        .filter(PatientVisit.patient_id == visit.patient_id, PatientVisit.id != visit.id)
        .order_by(PatientVisit.created_at.desc())
        .all()
    )
    alerts = (
        db.query(TriageAlert)
        .filter(TriageAlert.visit_id == visit.id)
        .order_by(TriageAlert.created_at.desc())
        .all()
    )

    template_sections = _build_template_summary(
        patient=patient,
        visit=visit,
        questionnaire=questionnaire,
        documents=documents,
        previous_visits=previous_visits,
        alerts=alerts,
    )

    context_payload = {
        "patient": {
            "age": patient.age,
            "gender": patient.gender,
            "existing_conditions": patient.existing_conditions,
            "previous_surgeries": patient.previous_surgeries,
            "current_medications": patient.current_medications,
            "known_allergies": patient.known_allergies,
            "family_history": patient.family_history,
        },
        "template_draft": template_sections,
    }
    sections, method = _optional_llm_summary(context_payload, template_sections)

    if existing:
        for field, value in sections.items():
            setattr(existing, field, value)
        existing.generation_method = method
        existing.status = "DRAFT"
        existing.is_ai_draft = True
        db.commit()
        db.refresh(existing)
        return existing

    summary = ClinicalSummary(
        visit_id=visit.id,
        patient_id=visit.patient_id,
        generation_method=method,
        status="DRAFT",
        is_ai_draft=True,
        **sections,
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    return summary
