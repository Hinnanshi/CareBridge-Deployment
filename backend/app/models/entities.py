from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(200), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, index=True)  # patient | doctor | staff
    preferred_language = Column(String(8), nullable=False, default="en")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient_profile = relationship("Patient", back_populates="user", uselist=False)
    doctor_profile = relationship("Doctor", back_populates="user", uselist=False)
    staff_profile = relationship("Staff", back_populates="user", uselist=False)
    consent_records = relationship("ConsentRecord", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    uhid = Column(String(32), unique=True, nullable=False, index=True)  # e.g., CB-2026-0001
    full_name = Column(String(200), nullable=False)
    age = Column(Integer, nullable=False)
    gender = Column(String(32), nullable=False)
    phone = Column(String(32), nullable=False)
    address = Column(Text, nullable=True)
    emergency_contact = Column(String(120), nullable=True)
    blood_group = Column(String(16), nullable=True)
    existing_conditions = Column(JSON, nullable=False, default=list)
    previous_surgeries = Column(JSON, nullable=False, default=list)
    current_medications = Column(JSON, nullable=False, default=list)
    known_allergies = Column(JSON, nullable=False, default=list)
    family_history = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="patient_profile")
    visits = relationship("PatientVisit", back_populates="patient", order_by="PatientVisit.created_at.desc()")
    documents = relationship("MedicalDocument", back_populates="patient", order_by="MedicalDocument.created_at.desc()")
    consent_records = relationship("ConsentRecord", back_populates="patient")


class Doctor(Base):
    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = Column(String(200), nullable=False)
    specialization = Column(String(120), nullable=False, default="General Medicine")
    registration_number = Column(String(64), unique=True, nullable=False)
    department = Column(String(120), nullable=False, default="General OPD")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="doctor_profile")
    assigned_visits = relationship("PatientVisit", back_populates="doctor")


class Staff(Base):
    __tablename__ = "staff"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = Column(String(200), nullable=False)
    staff_code = Column(String(64), unique=True, nullable=False)
    department = Column(String(120), nullable=False, default="OPD Reception & Triage")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="staff_profile")


class PatientVisit(Base):
    __tablename__ = "patient_visits"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True, index=True)
    visit_code = Column(String(40), unique=True, nullable=False, index=True)
    chief_complaint = Column(String(255), nullable=False)
    visit_status = Column(
        String(40),
        nullable=False,
        default="PRE_CONSULTATION",
        index=True,
    )  # PRE_CONSULTATION | QUEUED | IN_CONSULTATION | REVIEWED | COMPLETED
    triage_level = Column(String(16), nullable=False, default="GREEN", index=True)  # RED | AMBER | GREEN
    doctor_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="visits")
    doctor = relationship("Doctor", back_populates="assigned_visits")
    questionnaire_responses = relationship(
        "QuestionnaireResponse",
        back_populates="visit",
        order_by="QuestionnaireResponse.created_at.desc()",
    )
    documents = relationship("MedicalDocument", back_populates="visit")
    clinical_summaries = relationship(
        "ClinicalSummary",
        back_populates="visit",
        order_by="ClinicalSummary.created_at.desc()",
    )
    triage_alerts = relationship(
        "TriageAlert",
        back_populates="visit",
        order_by="TriageAlert.created_at.desc()",
    )
    queue_token = relationship("QueueToken", back_populates="visit", uselist=False)


class QuestionnaireResponse(Base):
    __tablename__ = "questionnaire_responses"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(Integer, ForeignKey("patient_visits.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    language = Column(String(8), nullable=False, default="en")
    chief_complaint = Column(String(255), nullable=False)
    duration = Column(String(120), nullable=False)
    severity = Column(String(64), nullable=False)
    associated_symptoms = Column(JSON, nullable=False, default=list)
    followup_answers = Column(JSON, nullable=False, default=dict)
    additional_notes = Column(Text, nullable=True)
    input_mode = Column(String(32), nullable=False, default="touch")  # touch | voice | mixed
    raw_answers = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    visit = relationship("PatientVisit", back_populates="questionnaire_responses")


class MedicalDocument(Base):
    __tablename__ = "medical_documents"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    visit_id = Column(Integer, ForeignKey("patient_visits.id", ondelete="SET NULL"), nullable=True, index=True)
    document_type = Column(String(40), nullable=False, default="prescription")  # prescription | lab_report | other
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    file_path = Column(String(512), nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    ocr_status = Column(String(32), nullable=False, default="PENDING")  # PENDING | COMPLETED | NEEDS_VERIFICATION | FAILED
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    patient = relationship("Patient", back_populates="documents")
    visit = relationship("PatientVisit", back_populates="documents")
    extracted_data = relationship("ExtractedMedicalData", back_populates="document", uselist=False)


class ExtractedMedicalData(Base):
    __tablename__ = "extracted_medical_data"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("medical_documents.id", ondelete="CASCADE"), unique=True, nullable=False)
    raw_ocr_text = Column(Text, nullable=False, default="")
    ocr_engine_used = Column(String(64), nullable=False, default="none")
    patient_name_extracted = Column(String(200), nullable=True)
    document_date_extracted = Column(String(64), nullable=True)
    patient_metadata = Column(JSON, nullable=False, default=dict)  # {opd_number, patient_id, age, sex, diagnosis, doctor_name}
    medicines = Column(JSON, nullable=False, default=list)  # [{name, strength, dosage, frequency, duration, verification_status, status}]
    investigations = Column(JSON, nullable=False, default=list)  # [{name, value, unit, reference_range, status}]
    uncertain_fields = Column(JSON, nullable=False, default=list)
    verification_status = Column(String(32), nullable=False, default="NEEDS_VERIFICATION")  # NEEDS_VERIFICATION | VERIFIED
    verified_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    document = relationship("MedicalDocument", back_populates="extracted_data")
    medicine_records = relationship(
        "ExtractedMedicine",
        back_populates="extracted_data",
        cascade="all, delete-orphan",
        order_by="ExtractedMedicine.id.asc()",
    )


class ExtractedMedicine(Base):
    __tablename__ = "extracted_medicines"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("medical_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    extracted_data_id = Column(Integer, ForeignKey("extracted_medical_data.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    strength = Column(String(64), nullable=False, default="Needs Verification")
    frequency = Column(String(120), nullable=False, default="Needs Verification")
    duration = Column(String(64), nullable=False, default="Needs Verification")
    verification_status = Column(String(32), nullable=False, default="NEEDS_VERIFICATION")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    extracted_data = relationship("ExtractedMedicalData", back_populates="medicine_records")


class ClinicalSummary(Base):
    __tablename__ = "clinical_summaries"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(Integer, ForeignKey("patient_visits.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    generation_method = Column(String(32), nullable=False, default="template_fallback")  # llm | template_fallback
    status = Column(String(32), nullable=False, default="DRAFT")  # DRAFT | EDITED | VERIFIED
    chief_complaint = Column(Text, nullable=False, default="")
    history_of_present_illness = Column(Text, nullable=False, default="")
    past_medical_history = Column(Text, nullable=False, default="")
    current_medications = Column(Text, nullable=False, default="")
    known_allergies = Column(Text, nullable=False, default="")
    key_investigations = Column(Text, nullable=False, default="")
    relevant_previous_records = Column(Text, nullable=False, default="")
    red_flag_information = Column(Text, nullable=False, default="")
    doctor_notes = Column(Text, nullable=True)
    is_ai_draft = Column(Boolean, nullable=False, default=True)
    verified_by_doctor_id = Column(Integer, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    visit = relationship("PatientVisit", back_populates="clinical_summaries")


class TriageRule(Base):
    __tablename__ = "triage_rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_code = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    alert_level = Column(String(16), nullable=False, default="RED")  # RED | AMBER | GREEN
    required_chief_complaints = Column(JSON, nullable=False, default=list)
    required_associated_symptoms = Column(JSON, nullable=False, default=list)
    min_severity = Column(String(32), nullable=True)
    reason_template = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    is_demo_rule = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TriageAlert(Base):
    __tablename__ = "triage_alerts"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(Integer, ForeignKey("patient_visits.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_id = Column(Integer, ForeignKey("triage_rules.id", ondelete="SET NULL"), nullable=True)
    rule_code = Column(String(64), nullable=False)
    alert_level = Column(String(16), nullable=False, default="RED", index=True)
    triggering_symptoms = Column(JSON, nullable=False, default=list)
    matched_rule_title = Column(String(200), nullable=False)
    explanation = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    disclaimer = Column(
        Text,
        nullable=False,
        default="Demonstration rule-based triage alert. Not clinically validated; requires human clinical triage.",
    )
    status = Column(String(32), nullable=False, default="ACTIVE", index=True)  # ACTIVE | ACKNOWLEDGED | RESOLVED
    acknowledged_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    acknowledgement_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    visit = relationship("PatientVisit", back_populates="triage_alerts")


class QueueToken(Base):
    __tablename__ = "queue_tokens"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(Integer, ForeignKey("patient_visits.id", ondelete="CASCADE"), unique=True, nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    token_number = Column(String(24), unique=True, nullable=False, index=True)  # e.g. CB-001
    sequence_number = Column(Integer, nullable=False)
    priority_level = Column(Integer, nullable=False, default=3)  # 1=RED emergency, 2=AMBER urgent, 3=GREEN standard
    status = Column(
        String(32),
        nullable=False,
        default="WAITING",
        index=True,
    )  # WAITING | PRIORITY_ESCALATED | IN_CONSULTATION | COMPLETED | CANCELLED
    assigned_room = Column(String(64), nullable=False, default="OPD Room 1")
    estimated_wait_minutes = Column(Integer, nullable=False, default=10)
    is_priority_escalated = Column(Boolean, nullable=False, default=False)
    called_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    visit = relationship("PatientVisit", back_populates="queue_token")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=True, index=True)
    consent_version = Column(String(32), nullable=False, default="v1.0")
    consent_given = Column(Boolean, nullable=False, default=True)
    consent_scope = Column(String(255), nullable=False, default="pre_consultation_history_and_ocr")
    language = Column(String(8), nullable=False, default="en")
    ip_address = Column(String(64), nullable=True)
    consented_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="consent_records")
    patient = relationship("Patient", back_populates="consent_records")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_role = Column(String(32), nullable=True)
    action = Column(String(120), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="audit_logs")
