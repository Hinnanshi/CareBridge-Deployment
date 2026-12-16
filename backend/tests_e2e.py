"""
Comprehensive end-to-end integration test suite for CareBridge FastAPI backend.
Uses FastAPI TestClient against a fresh temporary SQLite test database.
"""
import io
import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas

# Isolate test DB before importing app
tmp_dir = tempfile.mkdtemp(prefix="carebridge_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tmp_dir) / 'test_carebridge.db'}"
os.environ["UPLOAD_DIR"] = str(Path(tmp_dir) / "uploads")

from app.main import app  # noqa: E402
from app.services.ocr_service import parse_extracted_text  # noqa: E402


ACTUAL_WINDOWS_OCR_RX_TEXT = (
    "CityCare Hospital 123 MG Road, Bengaluru - 560001 Phone: +91 80 4567 8900 "
    "Patient Name: Rohan Sharma PRESCRIPTION OPD No.: OPD-45821 Date Patient ID "
    "16-Dec-2026 CB-2026-0002 Age / Sex Diagnosis: 54 Years / Male Hypertension (I10) "
    "and Type 2 Diabetes Mellitus (E11.9) S. No. 1. 2. 3. 4. Advice: "
    "Medicine Amlodipine 5 mg tablet Metformin 500 mg tablet Atorvastatin 10 mg tablet Pantoprazole 40 mg tablet "
    "Dose 5 mg 500 mg 10 mg 40 mg "
    "Frequency Once daily (morning) Twice daily (after meals) Once daily (night) Once daily (before breakfast) "
    "Duration 30 days 30 days 30 days 14 days."
)


def _make_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 760, "Patient Name: Test Patient")
    c.drawString(50, 740, "Date: 16/12/2026")
    c.drawString(50, 710, "Hemoglobin: 11.2 g/dL (Ref: 12.0 - 16.0 g/dL)")
    c.save()
    return buf.getvalue()


def _make_rx_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 760, "Patient Name: Test Patient")
    c.drawString(50, 740, "Date: 16/12/2026")
    c.drawString(50, 710, "Tab. Paracetamol OD")
    c.save()
    return buf.getvalue()


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (600, 300), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((20, 30), "Patient Name: Test Patient", fill=(0, 0, 0))
    d.text((20, 70), "Date: 16/12/2026", fill=(0, 0, 0))
    d.text((20, 110), "Tab. Amlodipine 5mg OD", fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_columnar_rx_png_bytes() -> bytes:
    """Render a realistic columnar prescription PNG image to test Windows Media OCR + parser end-to-end."""
    img = Image.new("RGB", (1100, 760), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    lines = [
        (40, 30, "CityCare Hospital   123 MG Road, Bengaluru - 560001   Phone: +91 80 4567 8900"),
        (40, 70, "PRESCRIPTION"),
        (40, 110, "Patient Name: Rohan Sharma          OPD No.: OPD-45821"),
        (40, 145, "Date: 16-Dec-2026                   Patient ID: CB-2026-0002"),
        (40, 180, "Age / Sex: 54 Years / Male"),
        (40, 215, "Diagnosis: Hypertension (I10) and Type 2 Diabetes Mellitus (E11.9)"),
        (40, 270, "S. No.   Medicine                     Dose      Frequency                      Duration"),
        (40, 310, "1.       Amlodipine 5 mg tablet       5 mg      Once daily (morning)           30 days"),
        (40, 350, "2.       Metformin 500 mg tablet      500 mg    Twice daily (after meals)      30 days"),
        (40, 390, "3.       Atorvastatin 10 mg tablet    10 mg     Once daily (night)             30 days"),
        (40, 430, "4.       Pantoprazole 40 mg tablet    40 mg     Once daily (before breakfast)  14 days"),
        (40, 500, "Advice: Follow up after 14 days with fasting blood sugar report."),
    ]
    for x, y, txt in lines:
        d.text((x, y), txt, fill=(10, 10, 10))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_raw_ocr_prescription_parsing():
    parsed = parse_extracted_text(ACTUAL_WINDOWS_OCR_RX_TEXT, document_type="prescription")
    assert parsed["patient_name_extracted"] == "Rohan Sharma", parsed
    assert parsed["document_date_extracted"] == "16-Dec-2026", parsed
    meta = parsed["patient_metadata"]
    assert meta["opd_number"] == "OPD-45821", meta
    assert meta["patient_id"] == "CB-2026-0002", meta
    assert meta["age"] == "54", meta
    assert meta["sex"] == "Male", meta
    assert meta["diagnosis"] == "Hypertension and Type 2 Diabetes Mellitus", meta
    assert meta["doctor_name"] == "Needs Verification", meta
    assert parsed["investigations"] == [], parsed["investigations"]

    meds = parsed["medicines"]
    assert len(meds) == 4, meds
    expected = [
        ("Amlodipine", "5 mg", "Once daily (morning)", "30 days"),
        ("Metformin", "500 mg", "Twice daily (after meals)", "30 days"),
        ("Atorvastatin", "10 mg", "Once daily (night)", "30 days"),
        ("Pantoprazole", "40 mg", "Once daily (before breakfast)", "14 days"),
    ]
    for idx, (name, strength, freq, dur) in enumerate(expected):
        assert meds[idx]["name"] == name, meds[idx]
        assert meds[idx]["strength"] == strength, meds[idx]
        assert meds[idx]["frequency"] == freq, meds[idx]
        assert meds[idx]["duration"] == dur, meds[idx]


def test_ocr_edge_cases():
    # 1) Real noisy Windows OCR CityCare string (IO mg, Diagnosis ., MBBS credential)
    noisy_citycare = (
        "CityCare Hospital 123 MG Road, Bengaluru - 560001 Phone: +91 80 4567 8900\n"
        "Patient Name : Rohan Sharma\nPRESCRIPTION\nOPD No.: OPD-45821\n"
        "Date\nPatient ID\n16-Dec-2026\nCB-2026-0002\nAge / Sex\nPhone\nDiagnosis .\n"
        "54 Years / Male\n+91 98765 43210\nHypertension (110) and Type 2 Diabetes Mellitus (El 1.9)\n"
        "Advice:\nMedicine\nAmlodipine 5 mg tablet\nMetformin 500 mg tablet\n"
        "Atorvastatin IO mg tablet\nPantoprazole 40 mg tablet\n"
        "Dose\n5 mg\n500 mg\n10 mg\n40 mg\n"
        "Frequency\nOnce daily (morning)\nTwice daily\n(after meals)\nOnce daily (night)\nOnce daily\n(before breakfast)\n"
        "Duration\n30 days\n30 days\n30 days\n14 days\n"
        "• Review after 4 weeks.\nDr. Ananya Sharma\nMBBS, MD (Internal Medicine)"
    )
    res1 = parse_extracted_text(noisy_citycare, document_type="prescription")
    assert res1["patient_name_extracted"] == "Rohan Sharma", res1
    assert res1["document_date_extracted"] == "16-Dec-2026", res1
    assert res1["patient_metadata"]["diagnosis"] == "Hypertension and Type 2 Diabetes Mellitus", res1
    assert res1["patient_metadata"]["doctor_name"] == "Dr. Ananya Sharma", res1
    assert res1["medicines"][2]["name"] == "Atorvastatin" and res1["medicines"][2]["strength"] == "10 mg", res1["medicines"][2]
    assert len(res1["medicines"]) == 4, res1["medicines"]

    # 2) Dot date, honorific title, 2-line 1-0-1 regimen, missing strength
    rx2 = (
        "GREENVALLEY CLINIC\nPatient Name: Mr. Sachin Sansare 28/M\nDt. 16.12.2026\n"
        "Dr. Vivek Nair MD, MBBS\nRx\nTab. Augmentin 625mg\n1 - 0 - 1 x 5 days\n"
        "Tab. Enzflam\n1 - 0 - 1 x 5 days"
    )
    res2 = parse_extracted_text(rx2, document_type="prescription")
    assert res2["patient_name_extracted"] == "Mr. Sachin Sansare", res2
    assert res2["document_date_extracted"] == "16.12.2026", res2
    assert res2["patient_metadata"]["doctor_name"] == "Dr. Vivek Nair", res2
    assert res2["medicines"][0]["duration"] == "5 days" and res2["medicines"][0]["frequency"] == "1-0-1", res2["medicines"][0]
    assert res2["medicines"][1]["strength"] == "Needs Verification", res2["medicines"][1]

    # 3) Tabular lab report + ordinal date + full test name preservation + reference ranges + missing unit
    lab_txt = (
        "METRO LAB\nPatient Name: Anita Deshmukh\nReport Date: 16th Dec 2026\nDOB: 12/05/1980\n"
        "Fasting Blood Glucose: 148 mg/dL (Ref: 70 - 100 mg/dL)\n"
        "Serum Creatinine: 1.0 mg/dL (Ref: 0.7 - 1.3 mg/dL)\n"
        "Platelet Count   2,45,000   /cumm   1,50,000 - 4,50,000\n"
        "CRP   < 0.5   mg/L   (< 5.0 mg/L)\n"
        "HbA1c: 7.4"
    )
    res3 = parse_extracted_text(lab_txt, document_type="lab_report")
    assert res3["patient_name_extracted"] == "Anita Deshmukh", res3
    assert res3["document_date_extracted"] == "16 Dec 2026", res3
    invs = {i["name"]: i for i in res3["investigations"]}
    assert "Fasting Blood Glucose" in invs and invs["Fasting Blood Glucose"]["reference_range"] == "70 - 100 mg/dL", invs
    assert "Serum Creatinine" in invs and invs["Serum Creatinine"]["reference_range"] == "0.7 - 1.3 mg/dL", invs
    assert invs["Platelet Count"]["value"] == "2,45,000", invs["Platelet Count"]
    assert invs["CRP"]["value"] == "< 0.5" and invs["CRP"]["reference_range"] == "< 5.0 mg/L", invs["CRP"]
    assert invs["HbA1c"]["unit"] == "Needs Verification", invs["HbA1c"]

    # 4) Handwritten noisy OCR must stay Needs Verification without hallucinating
    noisy_hw = "Smile Designing Teeth Whitening\nTHE OHITE TUSK\ngavt--S.Q9ve\n(YIR-os e"
    res4 = parse_extracted_text(noisy_hw, document_type="prescription")
    assert res4["patient_name_extracted"] is None, res4
    assert res4["medicines"] == [], res4
    assert len(res4["uncertain_fields"]) > 0, res4


def run_all_tests():
    test_raw_ocr_prescription_parsing()
    test_ocr_edge_cases()
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "ok"

        # 2. Seeded demo logins + role checks
        doc_login = client.post(
            "/api/auth/login",
            json={"email": "doctor@carebridge.demo", "password": "Doctor@123"},
        )
        assert doc_login.status_code == 200, doc_login.text
        doc_token = doc_login.json()["access_token"]
        doc_hdr = {"Authorization": f"Bearer {doc_token}"}

        staff_login = client.post(
            "/api/auth/login",
            json={"email": "staff@carebridge.demo", "password": "Staff@123"},
        )
        assert staff_login.status_code == 200, staff_login.text
        staff_token = staff_login.json()["access_token"]
        staff_hdr = {"Authorization": f"Bearer {staff_token}"}

        # 3. Consent enforcement on registration
        bad_reg = client.post(
            "/api/auth/register",
            json={
                "email": "noconsent@example.com",
                "password": "Password@123",
                "full_name": "No Consent User",
                "age": 35,
                "gender": "Male",
                "phone": "9998887776",
                "consent_given": False,
            },
        )
        assert bad_reg.status_code == 400

        reg = client.post(
            "/api/auth/register",
            json={
                "email": "newpatient@example.com",
                "password": "Password@123",
                "full_name": "Kavita Rao",
                "age": 48,
                "gender": "Female",
                "phone": "9998887771",
                "preferred_language": "hi",
                "consent_given": True,
            },
        )
        assert reg.status_code == 201, reg.text
        pat_token = reg.json()["access_token"]
        pat_id = reg.json()["patient_id"]
        pat_hdr = {"Authorization": f"Bearer {pat_token}"}

        # Role isolation: patient cannot access doctor dashboard or acknowledge alerts
        assert client.get("/api/doctors/dashboard", headers=pat_hdr).status_code == 403
        assert client.get("/api/analytics/overview", headers=pat_hdr).status_code == 403

        # 4. Questionnaire submission + RED-FLAG chest discomfort + shortness of breath
        q_resp = client.post(
            "/api/questionnaire/submit",
            headers=pat_hdr,
            json={
                "language": "en",
                "chief_complaint": "chest_discomfort",
                "duration": "3 days",
                "severity": "Moderate",
                "associated_symptoms": ["shortness_of_breath"],
                "followup_answers": {"pain_character": "pressure_tightness"},
                "additional_notes": "Discomfort while walking.",
                "input_mode": "touch",
                "existing_conditions": ["Hypertension"],
                "known_allergies": ["Aspirin"],
                "generate_summary": True,
                "assign_queue_token": True,
            },
        )
        assert q_resp.status_code == 200, q_resp.text
        q_data = q_resp.json()
        assert q_data["triage_level"] == "RED"
        assert len(q_data["alerts"]) >= 1
        alert = q_data["alerts"][0]
        assert alert["alert_level"] == "RED"
        assert "Shortness of breath" in alert["triggering_symptoms"]
        assert "predefined high-priority" in alert["explanation"].lower()
        assert q_data["clinical_summary"]["status"] == "DRAFT"
        assert q_data["clinical_summary"]["is_ai_draft"] is True
        assert q_data["queue_token"]["token_number"].startswith("CB-")
        assert q_data["queue_token"]["is_priority_escalated"] is True
        visit_id = q_data["visit_id"]
        summary_id = q_data["clinical_summary"]["id"]
        alert_id = alert["id"]
        token_id = q_data["queue_token"]["id"]
        token_number = q_data["queue_token"]["token_number"]

        # 4b. Active visit update retains same visit_id & queue token without duplication
        av = client.get("/api/questionnaire/active-visit", headers=pat_hdr)
        assert av.status_code == 200 and av.json()["visit_id"] == visit_id
        q_upd_resp = client.post(
            "/api/questionnaire/submit",
            headers=pat_hdr,
            json={
                "visit_id": visit_id,
                "language": "en",
                "chief_complaint": "chest_discomfort",
                "duration": "3 days",
                "severity": "Moderate",
                "associated_symptoms": ["shortness_of_breath", "sweating"],
                "followup_answers": {"pain_character": "pressure_tightness"},
                "additional_notes": "Updated with sweating.",
                "input_mode": "touch",
                "generate_summary": True,
                "assign_queue_token": True,
            },
        )
        assert q_upd_resp.status_code == 200, q_upd_resp.text
        assert q_upd_resp.json()["is_visit_update"] is True
        assert q_upd_resp.json()["visit_id"] == visit_id
        assert q_upd_resp.json()["queue_token"]["token_number"] == token_number

        # 5. Document Upload & OCR (Lab PDF + Prescription PDF + Columnar PNG)
        pdf_up = client.post(
            "/api/documents/upload",
            headers=pat_hdr,
            data={"document_type": "lab_report", "visit_id": str(visit_id)},
            files={"file": ("lab_test.pdf", _make_pdf_bytes(), "application/pdf")},
        )
        assert pdf_up.status_code == 201, pdf_up.text
        pdf_doc = pdf_up.json()
        assert pdf_doc["extracted_data"]["ocr_engine_used"] == "pypdf"
        assert len(pdf_doc["extracted_data"]["investigations"]) >= 1
        assert pdf_doc["extracted_data"]["investigations"][0]["reference_range"] == "12.0 - 16.0 g/dL"
        assert pdf_doc["extracted_data"]["medicines"] == []

        rx_pdf_up = client.post(
            "/api/documents/upload",
            headers=pat_hdr,
            data={"document_type": "prescription", "visit_id": str(visit_id)},
            files={"file": ("rx_test.pdf", _make_rx_pdf_bytes(), "application/pdf")},
        )
        assert rx_pdf_up.status_code == 201, rx_pdf_up.text
        rx_pdf_doc = rx_pdf_up.json()
        assert rx_pdf_doc["extracted_data"]["ocr_engine_used"] == "pypdf"
        # Paracetamol OD has no dosage -> must be marked Needs Verification, never invented!
        assert any(
            m["name"] == "Paracetamol" and m["dosage"] == "Needs Verification"
            for m in rx_pdf_doc["extracted_data"]["medicines"]
        )

        png_up = client.post(
            "/api/documents/upload",
            headers=pat_hdr,
            data={"document_type": "prescription", "visit_id": str(visit_id)},
            files={"file": ("rx_rohan.png", _make_columnar_rx_png_bytes(), "image/png")},
        )
        assert png_up.status_code == 201, png_up.text
        png_doc = png_up.json()
        # Verify subsequent uploads did NOT overwrite earlier document records
        all_my_docs = client.get("/api/documents/my", headers=pat_hdr).json()
        assert len(all_my_docs) == 3
        assert png_doc["extracted_data"]["investigations"] == []

        # Edit patient metadata & medicine on PNG doc and confirm DB persistence
        edit_png = client.put(
            f"/api/documents/{png_doc['id']}/extracted",
            headers=pat_hdr,
            json={
                "patient_name_extracted": "Rohan Sharma",
                "document_date_extracted": "16-Dec-2026",
                "patient_metadata": {
                    "opd_number": "OPD-45821",
                    "age": "54",
                    "sex": "Male",
                    "diagnosis": "Hypertension and Type 2 Diabetes Mellitus",
                    "doctor_name": "Dr. Meera Iyer",
                },
                "medicines": [
                    {
                        "name": "Amlodipine",
                        "strength": "5 mg",
                        "frequency": "Once daily (morning)",
                        "duration": "30 days",
                    }
                ],
                "mark_verified": False,
            },
        )
        assert edit_png.status_code == 200, edit_png.text
        reloaded = client.get("/api/documents/my", headers=pat_hdr).json()
        reloaded_png = next(d for d in reloaded if d["id"] == png_doc["id"])
        assert reloaded_png["extracted_data"]["patient_metadata"]["doctor_name"] == "Dr. Meera Iyer"
        assert reloaded_png["extracted_data"]["medicines"][0]["duration"] == "30 days"
        # All prescription fields filled -> uncertain_fields cleared automatically
        assert reloaded_png["extracted_data"]["uncertain_fields"] == [], reloaded_png["extracted_data"]

        # Test OCR Reprocess endpoint
        reproc = client.post(f"/api/documents/{rx_pdf_doc['id']}/reprocess", headers=pat_hdr)
        assert reproc.status_code == 200, reproc.text
        assert reproc.json()["extracted_data"]["medicines"][0]["name"] == "Paracetamol"

        # Unsupported extension rejected
        bad_up = client.post(
            "/api/documents/upload",
            headers=pat_hdr,
            data={"document_type": "other"},
            files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_up.status_code == 400

        # Restricted document access: another patient cannot download Kavita's PDF
        p1_login = client.post(
            "/api/auth/login",
            json={"email": "patient1@carebridge.demo", "password": "Patient@123"},
        )
        p1_hdr = {"Authorization": f"Bearer {p1_login.json()['access_token']}"}
        assert client.get(f"/api/documents/{pdf_doc['id']}/file", headers=p1_hdr).status_code == 403
        assert client.get(f"/api/documents/{pdf_doc['id']}/file", headers=doc_hdr).status_code == 200

        # 6. Staff alert acknowledgement & queue status update
        ack = client.post(
            f"/api/triage/alerts/{alert_id}/acknowledge",
            headers=staff_hdr,
            json={"acknowledgement_note": "Immediate nursing triage initiated."},
        )
        assert ack.status_code == 200, ack.text
        assert ack.json()["status"] == "ACKNOWLEDGED"

        docs_res = client.get("/api/queue/doctors", headers=staff_hdr)
        assert docs_res.status_code == 200 and len(docs_res.json()) >= 1
        assigned_doc_id = docs_res.json()[0]["id"]
        # Patient must not access hospital queue doctors list
        assert client.get("/api/queue/doctors", headers=pat_hdr).status_code == 403

        q_upd = client.patch(
            f"/api/queue/{token_id}",
            headers=staff_hdr,
            json={
                "status": "IN_CONSULTATION",
                "assigned_room": "Emergency Screening Desk",
                "doctor_id": assigned_doc_id,
            },
        )
        assert q_upd.status_code == 200, q_upd.text
        assert q_upd.json()["status"] == "IN_CONSULTATION"
        assert q_upd.json()["doctor_id"] == assigned_doc_id
        assert q_upd.json()["doctor_name"] == docs_res.json()[0]["full_name"]
        assert q_upd.json()["department"] == docs_res.json()[0]["department"]

        # 7. Doctor & Staff role checks + EDITED summary protection + verification
        assert client.get(f"/api/doctors/visits/{visit_id}", headers=staff_hdr).status_code == 200
        assert client.put(f"/api/summaries/{summary_id}", headers=staff_hdr, json={"doctor_notes": "Nope"}).status_code == 403
        assert client.post(f"/api/doctors/visits/{visit_id}/review", headers=staff_hdr, json={"visit_status": "COMPLETED"}).status_code == 403

        doc_ws = client.get(f"/api/doctors/visits/{visit_id}", headers=doc_hdr)
        assert doc_ws.status_code == 200, doc_ws.text

        ocr_verify = client.put(
            f"/api/documents/{pdf_doc['id']}/extracted",
            headers=doc_hdr,
            json={"mark_verified": True},
        )
        assert ocr_verify.status_code == 200
        assert ocr_verify.json()["verification_status"] == "VERIFIED"
        assert ocr_verify.json()["uncertain_fields"] == []

        sum_edit = client.put(
            f"/api/summaries/{summary_id}",
            headers=doc_hdr,
            json={"doctor_notes": "ECG ordered immediately."},
        )
        assert sum_edit.status_code == 200
        assert sum_edit.json()["status"] == "EDITED"

        # Editing OCR data after doctor edited summary must NOT overwrite EDITED status back to DRAFT
        client.put(
            f"/api/documents/{png_doc['id']}/extracted",
            headers=doc_hdr,
            json={"mark_verified": True},
        )
        sum_check = client.get(f"/api/summaries/visit/{visit_id}", headers=doc_hdr)
        assert sum_check.status_code == 200 and sum_check.json()["status"] == "EDITED"

        visit_rev = client.post(
            f"/api/doctors/visits/{visit_id}/review",
            headers=doc_hdr,
            json={
                "doctor_notes": "ECG and troponin ordered.",
                "visit_status": "COMPLETED",
                "verify_summary": True,
            },
        )
        assert visit_rev.status_code == 200, visit_rev.text

        # Completed visit cannot be updated via active-visit update; patient starts a new consultation instead
        bad_upd = client.post(
            "/api/questionnaire/submit",
            headers=pat_hdr,
            json={
                "visit_id": visit_id,
                "language": "en",
                "chief_complaint": "fever",
                "duration": "1-2 days",
                "severity": "Mild",
            },
        )
        assert bad_upd.status_code == 400
        new_consult = client.post(
            "/api/questionnaire/submit",
            headers=pat_hdr,
            json={
                "language": "en",
                "chief_complaint": "fever",
                "duration": "1-2 days",
                "severity": "Mild",
            },
        )
        assert new_consult.status_code == 200
        assert new_consult.json()["visit_id"] != visit_id
        assert new_consult.json()["queue_token"]["token_number"] != token_number

        # Staff can cancel waiting token
        cancel_tok = client.patch(
            f"/api/queue/{new_consult.json()['queue_token']['id']}",
            headers=staff_hdr,
            json={"status": "CANCELLED"},
        )
        assert cancel_tok.status_code == 200 and cancel_tok.json()["status"] == "CANCELLED"

        # Verify summary persisted as VERIFIED
        sum_after = client.get(f"/api/summaries/visit/{visit_id}", headers=doc_hdr)
        assert sum_after.status_code == 200
        assert sum_after.json()["status"] == "VERIFIED"
        assert sum_after.json()["is_ai_draft"] is False

        # 8. Patient timeline & Analytics
        tl = client.get(f"/api/patients/{pat_id}/timeline", headers=pat_hdr)
        assert tl.status_code == 200
        assert len(tl.json()["events"]) >= 4  # 1 visit + 3 documents

        an = client.get("/api/analytics/overview", headers=staff_hdr)
        assert an.status_code == 200
        assert an.json()["summary"]["total_registered_patients"] >= 6

    print("ALL E2E INTEGRATION TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    run_all_tests()
