from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth & Users ----------
class RegisterPatientRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    age: int = Field(ge=0, le=120)
    gender: str = Field(min_length=1, max_length=32)
    phone: str = Field(min_length=7, max_length=32)
    preferred_language: str = Field(default="en", pattern="^(en|hi)$")
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    blood_group: Optional[str] = None
    consent_given: bool = True
    consent_scope: str = "pre_consultation_history_and_ocr"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserSummary(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    preferred_language: str

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary
    patient_id: Optional[int] = None
    doctor_id: Optional[int] = None
    staff_id: Optional[int] = None


class ConsentRequest(BaseModel):
    consent_given: bool
    consent_scope: str = "pre_consultation_history_and_ocr"
    language: str = "en"


class ConsentResponse(BaseModel):
    id: int
    user_id: int
    patient_id: Optional[int]
    consent_version: str
    consent_given: bool
    consent_scope: str
    language: str
    consented_at: datetime

    model_config = {"from_attributes": True}


# ---------- Patient Profile ----------
class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    blood_group: Optional[str] = None
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|hi)$")
    existing_conditions: Optional[List[str]] = None
    previous_surgeries: Optional[List[str]] = None
    current_medications: Optional[List[str]] = None
    known_allergies: Optional[List[str]] = None
    family_history: Optional[str] = None


class PatientResponse(BaseModel):
    id: int
    user_id: int
    uhid: str
    full_name: str
    age: int
    gender: str
    phone: str
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    blood_group: Optional[str] = None
    existing_conditions: List[str] = []
    previous_surgeries: List[str] = []
    current_medications: List[str] = []
    known_allergies: List[str] = []
    family_history: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Questionnaire ----------
class QuestionnaireSubmitRequest(BaseModel):
    visit_id: Optional[int] = None
    language: str = Field(default="en", pattern="^(en|hi)$")
    chief_complaint: str = Field(min_length=2, max_length=255)
    duration: str = Field(min_length=1, max_length=120)
    severity: str = Field(min_length=1, max_length=64)
    associated_symptoms: List[str] = []
    followup_answers: Dict[str, Any] = {}
    additional_notes: Optional[str] = None
    input_mode: str = Field(default="touch", pattern="^(touch|voice|mixed)$")
    # Optional medical history updates collected during pre-consultation
    existing_conditions: Optional[List[str]] = None
    previous_surgeries: Optional[List[str]] = None
    current_medications: Optional[List[str]] = None
    known_allergies: Optional[List[str]] = None
    family_history: Optional[str] = None
    generate_summary: bool = True
    assign_queue_token: bool = True


class QuestionnaireResponseOut(BaseModel):
    id: int
    visit_id: int
    patient_id: int
    language: str
    chief_complaint: str
    duration: str
    severity: str
    associated_symptoms: List[str]
    followup_answers: Dict[str, Any]
    additional_notes: Optional[str]
    input_mode: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------- Documents & OCR ----------
class ExtractedDataUpdateRequest(BaseModel):
    patient_name_extracted: Optional[str] = None
    document_date_extracted: Optional[str] = None
    patient_metadata: Optional[Dict[str, Any]] = None
    medicines: Optional[List[Dict[str, Any]]] = None
    investigations: Optional[List[Dict[str, Any]]] = None
    mark_verified: bool = False


class ExtractedMedicalDataOut(BaseModel):
    id: int
    document_id: int
    raw_ocr_text: str
    ocr_engine_used: str
    patient_name_extracted: Optional[str]
    document_date_extracted: Optional[str]
    patient_metadata: Dict[str, Any] = {}
    medicines: List[Dict[str, Any]]
    investigations: List[Dict[str, Any]]
    uncertain_fields: List[str]
    verification_status: str
    verified_by_user_id: Optional[int]
    verified_at: Optional[datetime]

    model_config = {"from_attributes": True}


class MedicalDocumentOut(BaseModel):
    id: int
    patient_id: int
    visit_id: Optional[int]
    document_type: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    ocr_status: str
    created_at: datetime
    extracted_data: Optional[ExtractedMedicalDataOut] = None

    model_config = {"from_attributes": True}


# ---------- Triage ----------
class TriageRuleOut(BaseModel):
    id: int
    rule_code: str
    title: str
    alert_level: str
    required_chief_complaints: List[str]
    required_associated_symptoms: List[str]
    min_severity: Optional[str]
    reason_template: str
    recommended_action: str
    is_demo_rule: bool
    is_active: bool

    model_config = {"from_attributes": True}


class TriageAlertOut(BaseModel):
    id: int
    visit_id: int
    patient_id: int
    patient_name: Optional[str] = None
    uhid: Optional[str] = None
    rule_code: str
    alert_level: str
    triggering_symptoms: List[str]
    matched_rule_title: str
    explanation: str
    recommended_action: str
    disclaimer: str
    status: str
    acknowledged_by_user_id: Optional[int]
    acknowledged_at: Optional[datetime]
    acknowledgement_note: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AcknowledgeAlertRequest(BaseModel):
    acknowledgement_note: Optional[str] = "Reviewed and escalated to clinical staff."


# ---------- Clinical Summary ----------
class ClinicalSummaryOut(BaseModel):
    id: int
    visit_id: int
    patient_id: int
    generation_method: str
    status: str
    chief_complaint: str
    history_of_present_illness: str
    past_medical_history: str
    current_medications: str
    known_allergies: str
    key_investigations: str
    relevant_previous_records: str
    red_flag_information: str
    doctor_notes: Optional[str]
    is_ai_draft: bool
    verified_by_doctor_id: Optional[int]
    verified_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ClinicalSummaryUpdateRequest(BaseModel):
    chief_complaint: Optional[str] = None
    history_of_present_illness: Optional[str] = None
    past_medical_history: Optional[str] = None
    current_medications: Optional[str] = None
    known_allergies: Optional[str] = None
    key_investigations: Optional[str] = None
    relevant_previous_records: Optional[str] = None
    red_flag_information: Optional[str] = None
    doctor_notes: Optional[str] = None


class DoctorVerifyVisitRequest(BaseModel):
    doctor_notes: Optional[str] = None
    visit_status: str = Field(default="REVIEWED", pattern="^(REVIEWED|COMPLETED)$")
    verify_summary: bool = True


# ---------- Queue ----------
class QueueDoctorOut(BaseModel):
    id: int
    full_name: str
    specialization: str
    department: str

    model_config = {"from_attributes": True}


class QueueTokenOut(BaseModel):
    id: int
    visit_id: int
    patient_id: int
    doctor_id: Optional[int] = None
    doctor_name: Optional[str] = None
    department: Optional[str] = None
    patient_name: Optional[str] = None
    uhid: Optional[str] = None
    chief_complaint: Optional[str] = None
    triage_level: Optional[str] = None
    token_number: str
    sequence_number: int
    priority_level: int
    status: str
    assigned_room: str
    patients_ahead: int = 0
    estimated_wait_minutes: int
    estimate_label: str = "Estimated wait time (may vary based on clinical priority)"
    is_priority_escalated: bool
    called_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class QueueStatusUpdateRequest(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(WAITING|PRIORITY_ESCALATED|IN_CONSULTATION|COMPLETED|CANCELLED)$",
    )
    assigned_room: Optional[str] = None
    doctor_id: Optional[int] = Field(default=None, ge=1)
    priority_level: Optional[int] = Field(default=None, ge=1, le=3)
    is_priority_escalated: Optional[bool] = None
