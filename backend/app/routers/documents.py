from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db, sync_extracted_medicines
from app.models.entities import (
    ExtractedMedicalData,
    MedicalDocument,
    Patient,
    PatientVisit,
    User,
)
from app.schemas.all_schemas import (
    ExtractedDataUpdateRequest,
    ExtractedMedicalDataOut,
    MedicalDocumentOut,
)
from app.services.ai_summary_service import generate_visit_summary
from app.services.audit_service import log_audit_event
from app.services.ocr_service import (
    ALLOWED_EXTENSIONS,
    ALLOWED_MIME_TYPES,
    normalize_investigation_items,
    normalize_medicine_items,
    process_medical_document,
    recompute_uncertain_fields,
)
from app.utils.config import get_settings
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/api/documents", tags=["Documents & OCR"])
settings = get_settings()


def _refresh_active_draft_summaries(db: Session, patient_id: int, visit_id: Optional[int]) -> None:
    """Keep unedited DRAFT clinical summaries aligned when uploaded OCR data is edited, verified, or reprocessed."""
    target_visits: List[PatientVisit] = []
    if visit_id:
        v = db.query(PatientVisit).filter(PatientVisit.id == visit_id).first()
        if v:
            target_visits.append(v)
    else:
        target_visits = (
            db.query(PatientVisit)
            .filter(
                PatientVisit.patient_id == patient_id,
                PatientVisit.visit_status.in_(["PRE_CONSULTATION", "QUEUED", "IN_CONSULTATION"]),
            )
            .all()
        )
    for v in target_visits:
        generate_visit_summary(db, v, force_overwrite_edited=False)


def _authorize_patient_doc(current_user: User, patient: Patient):
    if current_user.role in ("doctor", "staff"):
        return
    if current_user.role == "patient" and patient.user_id == current_user.id:
        return
    raise HTTPException(status_code=403, detail="Not authorized to access this document.")


@router.post("/upload", response_model=MedicalDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_medical_document(
    file: UploadFile = File(...),
    document_type: str = Form("prescription"),
    visit_id: Optional[int] = Form(None),
    patient_id: Optional[int] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "patient":
        patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    elif patient_id:
        patient = db.query(Patient).filter(Patient.id == patient_id).first()
    else:
        raise HTTPException(status_code=400, detail="patient_id is required for staff/doctor uploads.")

    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")

    if document_type not in ("prescription", "lab_report", "other"):
        raise HTTPException(status_code=400, detail="Invalid document_type.")

    orig_name = file.filename or "document"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only PDF, JPG, and PNG files are accepted.",
        )

    mime = (file.content_type or "").lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid MIME type. Only PDF, JPG, and PNG files are accepted.",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    # Validate visit belongs to patient if provided
    visit = None
    if visit_id:
        visit = (
            db.query(PatientVisit)
            .filter(PatientVisit.id == visit_id, PatientVisit.patient_id == patient.id)
            .first()
        )
        if not visit:
            raise HTTPException(status_code=404, detail="Referenced visit not found for patient.")

    stored_name = f"{patient.uhid}_{uuid.uuid4().hex[:12]}{ext}"
    dest_path = settings.upload_path / stored_name
    dest_path.write_bytes(content)

    doc = MedicalDocument(
        patient_id=patient.id,
        visit_id=visit.id if visit else None,
        document_type=document_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        file_path=str(dest_path),
        mime_type=mime or ("application/pdf" if ext == ".pdf" else "image/png"),
        file_size_bytes=len(content),
        ocr_status="PENDING",
    )
    db.add(doc)
    db.flush()

    ocr_result = process_medical_document(
        dest_path, doc.mime_type, document_type=doc.document_type
    )
    doc.ocr_status = ocr_result["ocr_status"]
    normalized_meds = normalize_medicine_items(ocr_result["medicines"])

    extracted = ExtractedMedicalData(
        document_id=doc.id,
        raw_ocr_text=ocr_result["raw_ocr_text"],
        ocr_engine_used=ocr_result["ocr_engine_used"],
        patient_name_extracted=ocr_result["patient_name_extracted"],
        document_date_extracted=ocr_result["document_date_extracted"],
        patient_metadata=ocr_result.get("patient_metadata") or {},
        medicines=normalized_meds,
        investigations=ocr_result["investigations"],
        uncertain_fields=ocr_result["uncertain_fields"],
        verification_status="NEEDS_VERIFICATION",
    )
    db.add(extracted)
    db.flush()
    sync_extracted_medicines(db, doc.id, extracted, normalized_meds)
    db.commit()
    db.refresh(doc)

    # Refresh visit or active draft clinical summary after OCR extraction
    _refresh_active_draft_summaries(db, patient.id, visit.id if visit else None)

    log_audit_event(
        db,
        action="DOCUMENT_UPLOADED_AND_OCR_PROCESSED",
        resource_type="medical_document",
        resource_id=str(doc.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={
            "filename": orig_name,
            "ocr_engine": ocr_result["ocr_engine_used"],
            "ocr_status": doc.ocr_status,
        },
    )
    return doc


@router.get("/my", response_model=List[MedicalDocumentOut])
def list_my_documents(
    current_user: User = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
    return (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )


@router.get("/patient/{patient_id}", response_model=List[MedicalDocumentOut])
def list_patient_documents(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    _authorize_patient_doc(current_user, patient)
    return (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient.id)
        .order_by(MedicalDocument.created_at.desc())
        .all()
    )


@router.get("/{doc_id}/file")
def download_document_file(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(MedicalDocument).filter(MedicalDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    patient = db.query(Patient).filter(Patient.id == doc.patient_id).first()
    _authorize_patient_doc(current_user, patient)

    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found on disk.")

    return FileResponse(
        path=str(file_path),
        media_type=doc.mime_type,
        filename=doc.original_filename,
    )


@router.put("/{doc_id}/extracted", response_model=ExtractedMedicalDataOut)
def update_extracted_data(
    doc_id: int,
    payload: ExtractedDataUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(MedicalDocument).filter(MedicalDocument.id == doc_id).first()
    if not doc or not doc.extracted_data:
        raise HTTPException(status_code=404, detail="Extracted document data not found.")
    patient = db.query(Patient).filter(Patient.id == doc.patient_id).first()
    _authorize_patient_doc(current_user, patient)

    ext = doc.extracted_data
    if payload.patient_name_extracted is not None:
        ext.patient_name_extracted = payload.patient_name_extracted.strip() or None
    if payload.document_date_extracted is not None:
        ext.document_date_extracted = payload.document_date_extracted.strip() or None
    if payload.patient_metadata is not None:
        ext.patient_metadata = payload.patient_metadata
    if payload.investigations is not None:
        ext.investigations = normalize_investigation_items(
            payload.investigations,
            force_status="VERIFIED" if payload.mark_verified else None,
        )
    elif payload.mark_verified and ext.investigations:
        ext.investigations = normalize_investigation_items(ext.investigations, force_status="VERIFIED")

    if payload.medicines is not None:
        normalized_meds = normalize_medicine_items(
            payload.medicines,
            force_status="VERIFIED" if payload.mark_verified else None,
        )
        ext.medicines = normalized_meds
        sync_extracted_medicines(db, doc.id, ext, normalized_meds)
    elif payload.mark_verified and ext.medicines:
        verified_meds = normalize_medicine_items(ext.medicines, force_status="VERIFIED")
        ext.medicines = verified_meds
        sync_extracted_medicines(db, doc.id, ext, verified_meds)

    if payload.mark_verified:
        if current_user.role not in ("doctor", "staff"):
            raise HTTPException(
                status_code=403,
                detail="Only doctors or clinical staff can mark extracted records as verified.",
            )
        ext.verification_status = "VERIFIED"
        ext.verified_by_user_id = current_user.id
        ext.verified_at = datetime.now(timezone.utc)
        ext.uncertain_fields = []
        doc.ocr_status = "COMPLETED"
    else:
        ext.verification_status = "NEEDS_VERIFICATION"
        ext.verified_by_user_id = None
        ext.verified_at = None
        ext.uncertain_fields = recompute_uncertain_fields(
            document_type=doc.document_type,
            raw_ocr_text=ext.raw_ocr_text,
            patient_name=ext.patient_name_extracted,
            document_date=ext.document_date_extracted,
            patient_metadata=ext.patient_metadata or {},
            medicines=ext.medicines or [],
            investigations=ext.investigations or [],
            mark_verified=False,
        )
        doc.ocr_status = "NEEDS_VERIFICATION" if ext.uncertain_fields else "COMPLETED"

    db.commit()
    db.refresh(ext)

    _refresh_active_draft_summaries(db, doc.patient_id, doc.visit_id)

    log_audit_event(
        db,
        action="OCR_DATA_UPDATED",
        resource_type="extracted_medical_data",
        resource_id=str(ext.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"verification_status": ext.verification_status, "uncertain_count": len(ext.uncertain_fields or [])},
    )
    return ext


@router.post("/{doc_id}/reprocess", response_model=MedicalDocumentOut)
def reprocess_document_ocr(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(MedicalDocument).filter(MedicalDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    patient = db.query(Patient).filter(Patient.id == doc.patient_id).first()
    _authorize_patient_doc(current_user, patient)

    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Document file missing from disk.")

    ocr_result = process_medical_document(
        file_path, doc.mime_type, document_type=doc.document_type
    )
    doc.ocr_status = ocr_result["ocr_status"]
    ext = doc.extracted_data
    if not ext:
        ext = ExtractedMedicalData(document_id=doc.id)
        db.add(ext)
        db.flush()

    normalized_meds = normalize_medicine_items(ocr_result["medicines"])
    ext.raw_ocr_text = ocr_result["raw_ocr_text"]
    ext.ocr_engine_used = ocr_result["ocr_engine_used"]
    ext.patient_name_extracted = ocr_result["patient_name_extracted"]
    ext.document_date_extracted = ocr_result["document_date_extracted"]
    ext.patient_metadata = ocr_result.get("patient_metadata") or {}
    ext.medicines = normalized_meds
    ext.investigations = ocr_result["investigations"]
    ext.uncertain_fields = ocr_result["uncertain_fields"]
    ext.verification_status = "NEEDS_VERIFICATION"
    ext.verified_by_user_id = None
    ext.verified_at = None
    sync_extracted_medicines(db, doc.id, ext, normalized_meds)
    db.commit()
    db.refresh(doc)

    _refresh_active_draft_summaries(db, doc.patient_id, doc.visit_id)

    log_audit_event(
        db,
        action="DOCUMENT_OCR_REPROCESSED",
        resource_type="medical_document",
        resource_id=str(doc.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"ocr_engine": ocr_result["ocr_engine_used"], "ocr_status": doc.ocr_status},
    )
    return doc
