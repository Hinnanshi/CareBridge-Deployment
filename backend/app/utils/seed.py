from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.database import SessionLocal, ensure_schema_migrations, sync_extracted_medicines
from app.models.entities import (
    ClinicalSummary,
    ConsentRecord,
    Doctor,
    ExtractedMedicalData,
    MedicalDocument,
    Patient,
    PatientVisit,
    QuestionnaireResponse,
    QueueToken,
    Staff,
    User,
)
from app.services.ai_summary_service import generate_visit_summary
from app.services.ocr_service import normalize_medicine_items, process_medical_document
from app.services.queue_service import create_or_update_visit_token, update_token_status
from app.services.triage_engine import ensure_default_triage_rules, evaluate_questionnaire_triage
from app.utils.config import get_settings
from app.utils.security import hash_password

settings = get_settings()


def _create_sample_lab_pdf(path: Path, patient_name: str, uhid: str) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    y = 790
    lines = [
        "METRO DIAGNOSTIC & PATHOLOGY LAB (DEMO REPORT)",
        "---------------------------------------------------------------",
        f"Patient Name: {patient_name}",
        f"UHID: {uhid}",
        "Date: 14/12/2026",
        "Referring Dept: General Medicine OPD",
        "",
        "BIOCHEMISTRY & HEMATOLOGY PANEL",
        "Hemoglobin: 13.4 g/dL (Ref: 13.0 - 17.0 g/dL)",
        "Fasting Blood Glucose: 148 mg/dL (Ref: 70 - 100 mg/dL)",
        "HbA1c: 7.4 % (Ref: 4.0 - 5.6 %)",
        "Serum Creatinine: 1.0 mg/dL (Ref: 0.7 - 1.3 mg/dL)",
        "Total Cholesterol: 212 mg/dL (Ref: 125 - 200 mg/dL)",
        "",
        "Note: Synthetic sample laboratory report for CareBridge demonstration.",
    ]
    c.setFont("Helvetica-Bold", 13)
    c.drawString(50, y, lines[0])
    y -= 22
    c.setFont("Helvetica", 11)
    for line in lines[1:]:
        c.drawString(50, y, line)
        y -= 20
    c.save()


def _load_demo_font(size: int = 22):
    for candidate in (
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _create_sample_prescription_png(path: Path, patient_name: str) -> None:
    img = Image.new("RGB", (1100, 620), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    title_font = _load_demo_font(24)
    body_font = _load_demo_font(20)
    lines = [
        "CAREBRIDGE DEMO CLINIC - PREVIOUS PRESCRIPTION",
        f"Patient Name: {patient_name}",
        "Date: 10/11/2026",
        "",
        "Rx",
        "Tab. Metformin 500mg BD after meals",
        "Tab. Amlodipine 5mg OD morning",
        "Tab. Atorvastatin 10mg HS",
        "Cap. Pantoprazole OD before breakfast",
        "",
        "Synthetic demonstration prescription (not real patient data).",
    ]
    y = 35
    for idx, line in enumerate(lines):
        draw.text((40, y), line, fill=(15, 23, 42), font=title_font if idx == 0 else body_font)
        y += 44
    img.save(path)


def seed_demo_data(db: Session) -> None:
    ensure_default_triage_rules(db)

    if db.query(User).count() > 0:
        return

    now = datetime.now(timezone.utc)

    # 1. Doctor & Staff
    doc_user = User(
        email="doctor@carebridge.demo",
        full_name="Dr. Ananya Sharma",
        password_hash=hash_password("Doctor@123"),
        role="doctor",
        preferred_language="en",
    )
    staff_user = User(
        email="staff@carebridge.demo",
        full_name="Rajesh Kumar",
        password_hash=hash_password("Staff@123"),
        role="staff",
        preferred_language="en",
    )
    db.add_all([doc_user, staff_user])
    db.flush()

    doctor = Doctor(
        user_id=doc_user.id,
        full_name="Dr. Ananya Sharma",
        specialization="General Medicine",
        registration_number="MCI-DEMO-45821",
        department="OPD Block A",
    )
    staff = Staff(
        user_id=staff_user.id,
        full_name="Rajesh Kumar",
        staff_code="CB-STF-001",
        department="OPD Reception & Triage",
    )
    db.add_all([doctor, staff])
    db.flush()

    # 2. Five synthetic demonstration patients
    demo_patients_spec = [
        {
            "email": "patient1@carebridge.demo",
            "name": "Aarav Verma",
            "uhid": "CB-2026-0001",
            "age": 29,
            "gender": "Male",
            "phone": "9810011223",
            "blood_group": "B+",
            "conditions": [],
            "surgeries": [],
            "medications": ["Paracetamol 500mg SOS"],
            "allergies": ["None known"],
            "family_history": "No major chronic illness reported",
        },
        {
            "email": "patient2@carebridge.demo",
            "name": "Sunita Devi",
            "uhid": "CB-2026-0002",
            "age": 54,
            "gender": "Female",
            "phone": "9810022334",
            "blood_group": "O+",
            "conditions": ["Hypertension"],
            "surgeries": [],
            "medications": ["Amlodipine 5mg OD"],
            "allergies": ["Sulfa drugs"],
            "family_history": "Father had coronary artery disease",
        },
        {
            "email": "patient3@carebridge.demo",
            "name": "Ramesh Patel",
            "uhid": "CB-2026-0003",
            "age": 61,
            "gender": "Male",
            "phone": "9810033445",
            "blood_group": "A+",
            "conditions": ["Type 2 Diabetes Mellitus", "Hypertension"],
            "surgeries": ["Cataract surgery (2023)"],
            "medications": ["Metformin 500mg BD", "Amlodipine 5mg OD", "Atorvastatin 10mg HS"],
            "allergies": ["Penicillin"],
            "family_history": "Mother had Type 2 Diabetes",
        },
        {
            "email": "patient4@carebridge.demo",
            "name": "Meena Kumari",
            "uhid": "CB-2026-0004",
            "age": 38,
            "gender": "Female",
            "phone": "9810044556",
            "blood_group": "AB+",
            "conditions": ["Migraine"],
            "surgeries": [],
            "medications": [],
            "allergies": [],
            "family_history": "None reported",
        },
        {
            "email": "patient5@carebridge.demo",
            "name": "Vikram Singh",
            "uhid": "CB-2026-0005",
            "age": 45,
            "gender": "Male",
            "phone": "9810055667",
            "blood_group": "O-",
            "conditions": ["Allergic Rhinitis"],
            "surgeries": ["Appendectomy (2015)"],
            "medications": ["Cetirizine 10mg HS SOS"],
            "allergies": ["Dust mites"],
            "family_history": "Asthma in sibling",
        },
    ]

    patients = []
    for spec in demo_patients_spec:
        u = User(
            email=spec["email"],
            full_name=spec["name"],
            password_hash=hash_password("Patient@123"),
            role="patient",
            preferred_language="en",
        )
        db.add(u)
        db.flush()
        p = Patient(
            user_id=u.id,
            uhid=spec["uhid"],
            full_name=spec["name"],
            age=spec["age"],
            gender=spec["gender"],
            phone=spec["phone"],
            blood_group=spec["blood_group"],
            existing_conditions=spec["conditions"],
            previous_surgeries=spec["surgeries"],
            current_medications=spec["medications"],
            known_allergies=spec["allergies"],
            family_history=spec["family_history"],
        )
        db.add(p)
        db.flush()
        db.add(
            ConsentRecord(
                user_id=u.id,
                patient_id=p.id,
                consent_version="v1.0",
                consent_given=True,
                consent_scope="pre_consultation_history_and_ocr",
                language="en",
            )
        )
        patients.append(p)
    db.commit()

    p1, p2, p3, p4, p5 = patients

    # Visit 1: Aarav Verma (Low-priority waiting in queue)
    v1 = PatientVisit(
        patient_id=p1.id,
        visit_code="VST-DEMO-0001",
        chief_complaint="Fever",
        visit_status="QUEUED",
        triage_level="GREEN",
    )
    db.add(v1)
    db.flush()
    qr1 = QuestionnaireResponse(
        visit_id=v1.id,
        patient_id=p1.id,
        language="en",
        chief_complaint="fever",
        duration="1-2 days",
        severity="Mild",
        associated_symptoms=["cough", "sore_throat"],
        followup_answers={"temperature_f": "100.4 °F", "fever_pattern": "evening_rise"},
        additional_notes="Mild throat irritation since yesterday evening.",
        input_mode="touch",
    )
    db.add(qr1)
    db.commit()
    evaluate_questionnaire_triage(db, v1, qr1)
    generate_visit_summary(db, v1)
    create_or_update_visit_token(db, v1, assigned_room="OPD Room 1")

    # Visit 2: Sunita Devi (RED-FLAG demonstration scenario: Chest discomfort + 3 days + Shortness of breath)
    v2 = PatientVisit(
        patient_id=p2.id,
        visit_code="VST-DEMO-0002",
        chief_complaint="Chest discomfort / chest pain",
        visit_status="QUEUED",
        triage_level="GREEN",
    )
    db.add(v2)
    db.flush()
    qr2 = QuestionnaireResponse(
        visit_id=v2.id,
        patient_id=p2.id,
        language="en",
        chief_complaint="chest_discomfort",
        duration="3 days",
        severity="Moderate",
        associated_symptoms=["shortness_of_breath", "sweating"],
        followup_answers={"pain_character": "pressure_tightness", "worse_on_exertion": "yes"},
        additional_notes="Chest heaviness when climbing stairs with breathlessness.",
        input_mode="touch",
    )
    db.add(qr2)
    db.commit()
    evaluate_questionnaire_triage(db, v2, qr2)
    generate_visit_summary(db, v2)
    create_or_update_visit_token(db, v2, assigned_room="Triage Bay / OPD Room 1")

    # Visit 3 (Previous completed visit) + Visit 3B (Current visit with uploaded sample lab report & prescription) for Ramesh Patel
    v3_prev = PatientVisit(
        patient_id=p3.id,
        doctor_id=doctor.id,
        visit_code="VST-DEMO-0003-PREV",
        chief_complaint="Routine follow-up / other complaint",
        visit_status="COMPLETED",
        triage_level="GREEN",
        doctor_notes="Blood sugar and BP reviewed. Advised diet adherence and repeat HbA1c in 3 months.",
        reviewed_at=now - timedelta(days=34),
        created_at=now - timedelta(days=34),
    )
    db.add(v3_prev)
    db.flush()
    db.add(
        ClinicalSummary(
            visit_id=v3_prev.id,
            patient_id=p3.id,
            generation_method="template_fallback",
            status="VERIFIED",
            is_ai_draft=False,
            chief_complaint="Routine diabetes and hypertension follow-up",
            history_of_present_illness="61-year-old Male on regular anti-diabetic and antihypertensive therapy.",
            past_medical_history="Type 2 Diabetes Mellitus, Hypertension, Cataract surgery (2023)",
            current_medications="Metformin 500mg BD, Amlodipine 5mg OD, Atorvastatin 10mg HS",
            known_allergies="Penicillin",
            key_investigations="Previous fasting glucose mildly elevated.",
            relevant_previous_records="Regular OPD follow-up.",
            red_flag_information="No red-flag rules triggered.",
            doctor_notes="Stable. Continue monitoring.",
            verified_by_doctor_id=doctor.id,
            verified_at=now - timedelta(days=34),
            created_at=now - timedelta(days=34),
        )
    )

    v3_curr = PatientVisit(
        patient_id=p3.id,
        visit_code="VST-DEMO-0003",
        chief_complaint="Routine follow-up / other complaint",
        visit_status="QUEUED",
        triage_level="GREEN",
    )
    db.add(v3_curr)
    db.flush()
    qr3 = QuestionnaireResponse(
        visit_id=v3_curr.id,
        patient_id=p3.id,
        language="en",
        chief_complaint="general_followup",
        duration="1-4 weeks",
        severity="Mild",
        associated_symptoms=["fatigue"],
        followup_answers={"visit_purpose": "Routine diabetes & lab report review"},
        additional_notes="Brought latest blood test report for review.",
        input_mode="touch",
    )
    db.add(qr3)
    db.commit()

    # Generate real sample PDF & PNG documents and process with OCR service
    sample_pdf = settings.upload_path / "CB-2026-0003_sample_lab_report.pdf"
    _create_sample_lab_pdf(sample_pdf, p3.full_name, p3.uhid)
    ocr_pdf = process_medical_document(sample_pdf, "application/pdf", document_type="lab_report")
    doc_pdf = MedicalDocument(
        patient_id=p3.id,
        visit_id=v3_curr.id,
        document_type="lab_report",
        original_filename="sample_lab_report.pdf",
        stored_filename=sample_pdf.name,
        file_path=str(sample_pdf),
        mime_type="application/pdf",
        file_size_bytes=sample_pdf.stat().st_size,
        ocr_status=ocr_pdf["ocr_status"],
    )
    db.add(doc_pdf)
    db.flush()
    pdf_meds = normalize_medicine_items(ocr_pdf["medicines"])
    ext_pdf = ExtractedMedicalData(
        document_id=doc_pdf.id,
        raw_ocr_text=ocr_pdf["raw_ocr_text"],
        ocr_engine_used=ocr_pdf["ocr_engine_used"],
        patient_name_extracted=ocr_pdf["patient_name_extracted"],
        document_date_extracted=ocr_pdf["document_date_extracted"],
        patient_metadata=ocr_pdf.get("patient_metadata") or {},
        medicines=pdf_meds,
        investigations=ocr_pdf["investigations"],
        uncertain_fields=ocr_pdf["uncertain_fields"],
        verification_status="NEEDS_VERIFICATION",
    )
    db.add(ext_pdf)
    db.flush()
    sync_extracted_medicines(db, doc_pdf.id, ext_pdf, pdf_meds)

    sample_rx = settings.upload_path / "CB-2026-0003_sample_prescription.png"
    _create_sample_prescription_png(sample_rx, p3.full_name)
    ocr_rx = process_medical_document(sample_rx, "image/png", document_type="prescription")
    doc_rx = MedicalDocument(
        patient_id=p3.id,
        visit_id=v3_curr.id,
        document_type="prescription",
        original_filename="sample_prescription.png",
        stored_filename=sample_rx.name,
        file_path=str(sample_rx),
        mime_type="image/png",
        file_size_bytes=sample_rx.stat().st_size,
        ocr_status=ocr_rx["ocr_status"],
    )
    db.add(doc_rx)
    db.flush()
    rx_meds = normalize_medicine_items(ocr_rx["medicines"])
    ext_rx = ExtractedMedicalData(
        document_id=doc_rx.id,
        raw_ocr_text=ocr_rx["raw_ocr_text"],
        ocr_engine_used=ocr_rx["ocr_engine_used"],
        patient_name_extracted=ocr_rx["patient_name_extracted"],
        document_date_extracted=ocr_rx["document_date_extracted"],
        patient_metadata=ocr_rx.get("patient_metadata") or {},
        medicines=rx_meds,
        investigations=ocr_rx["investigations"],
        uncertain_fields=ocr_rx["uncertain_fields"],
        verification_status="NEEDS_VERIFICATION",
    )
    db.add(ext_rx)
    db.flush()
    sync_extracted_medicines(db, doc_rx.id, ext_rx, rx_meds)
    db.commit()

    evaluate_questionnaire_triage(db, v3_curr, qr3)
    generate_visit_summary(db, v3_curr)
    create_or_update_visit_token(db, v3_curr, assigned_room="OPD Room 2")

    # Visit 4: Meena Kumari (Currently IN_CONSULTATION)
    v4 = PatientVisit(
        patient_id=p4.id,
        doctor_id=doctor.id,
        visit_code="VST-DEMO-0004",
        chief_complaint="Headache or dizziness",
        visit_status="IN_CONSULTATION",
        triage_level="GREEN",
    )
    db.add(v4)
    db.flush()
    qr4 = QuestionnaireResponse(
        visit_id=v4.id,
        patient_id=p4.id,
        language="hi",
        chief_complaint="headache_dizziness",
        duration="1-2 days",
        severity="Moderate",
        associated_symptoms=["nausea"],
        followup_answers={"sudden_severe": "no"},
        additional_notes="सुबह से सिर के एक तरफ दर्द और हल्की मतली।",
        input_mode="touch",
    )
    db.add(qr4)
    db.commit()
    evaluate_questionnaire_triage(db, v4, qr4)
    generate_visit_summary(db, v4)
    tok4 = create_or_update_visit_token(db, v4, assigned_room="OPD Room 1")
    update_token_status(db, tok4, status="IN_CONSULTATION")

    # Visit 5: Vikram Singh (COMPLETED + VERIFIED summary)
    v5 = PatientVisit(
        patient_id=p5.id,
        doctor_id=doctor.id,
        visit_code="VST-DEMO-0005",
        chief_complaint="Cough, cold, or throat discomfort",
        visit_status="COMPLETED",
        triage_level="GREEN",
        doctor_notes="Upper respiratory allergy symptoms. Patient counselled.",
        reviewed_at=now - timedelta(hours=2),
    )
    db.add(v5)
    db.flush()
    qr5 = QuestionnaireResponse(
        visit_id=v5.id,
        patient_id=p5.id,
        language="en",
        chief_complaint="cough_cold",
        duration="4-7 days",
        severity="Mild",
        associated_symptoms=["sore_throat"],
        followup_answers={"cough_type": "dry"},
        input_mode="touch",
    )
    db.add(qr5)
    db.commit()
    evaluate_questionnaire_triage(db, v5, qr5)
    s5 = generate_visit_summary(db, v5)
    s5.status = "VERIFIED"
    s5.is_ai_draft = False
    s5.verified_by_doctor_id = doctor.id
    s5.verified_at = now - timedelta(hours=2)
    s5.doctor_notes = "Reviewed and confirmed in OPD."
    tok5 = create_or_update_visit_token(db, v5, assigned_room="OPD Room 2")
    update_token_status(db, tok5, status="COMPLETED")
    db.commit()


if __name__ == "__main__":
    ensure_schema_migrations()
    session = SessionLocal()
    try:
        seed_demo_data(session)
        print("CareBridge demonstration database seeded successfully.")
    finally:
        session.close()
