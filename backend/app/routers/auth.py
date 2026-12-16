from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import ConsentRecord, Doctor, Patient, Staff, User
from app.schemas.all_schemas import (
    AuthResponse,
    ConsentRequest,
    ConsentResponse,
    LoginRequest,
    RegisterPatientRequest,
    UserSummary,
)
from app.services.audit_service import log_audit_event
from app.utils.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & Consent"])


def _build_auth_response(db: Session, user: User) -> AuthResponse:
    patient_id = None
    doctor_id = None
    staff_id = None
    if user.role == "patient":
        p = db.query(Patient).filter(Patient.user_id == user.id).first()
        patient_id = p.id if p else None
    elif user.role == "doctor":
        d = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        doctor_id = d.id if d else None
    elif user.role == "staff":
        s = db.query(Staff).filter(Staff.user_id == user.id).first()
        staff_id = s.id if s else None

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return AuthResponse(
        access_token=token,
        user=UserSummary.model_validate(user),
        patient_id=patient_id,
        doctor_id=doctor_id,
        staff_id=staff_id,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_patient(
    payload: RegisterPatientRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    if not payload.consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient consent is required before collecting pre-consultation health data.",
        )

    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="patient",
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    max_patient_id = db.query(func.max(Patient.id)).scalar() or 0
    uhid = f"CB-2026-{max_patient_id + 1:04d}"

    patient = Patient(
        user_id=user.id,
        uhid=uhid,
        full_name=payload.full_name.strip(),
        age=payload.age,
        gender=payload.gender,
        phone=payload.phone,
        address=payload.address,
        emergency_contact=payload.emergency_contact,
        blood_group=payload.blood_group,
    )
    db.add(patient)
    db.flush()

    consent = ConsentRecord(
        user_id=user.id,
        patient_id=patient.id,
        consent_version="v1.0",
        consent_given=True,
        consent_scope=payload.consent_scope,
        language=payload.preferred_language,
        ip_address=request.client.host if request.client else None,
    )
    db.add(consent)
    db.commit()
    db.refresh(user)

    log_audit_event(
        db,
        action="PATIENT_REGISTERED",
        resource_type="patient",
        resource_id=str(patient.id),
        user_id=user.id,
        actor_role=user.role,
        details={"uhid": uhid, "consent_recorded": True},
    )

    return _build_auth_response(db, user)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    log_audit_event(
        db,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        actor_role=user.role,
    )
    return _build_auth_response(db, user)


@router.get("/me", response_model=AuthResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_auth_response(db, current_user)


@router.post("/consent", response_model=ConsentResponse, status_code=status.HTTP_201_CREATED)
def record_consent(
    payload: ConsentRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == current_user.id).first()
    consent = ConsentRecord(
        user_id=current_user.id,
        patient_id=patient.id if patient else None,
        consent_version="v1.0",
        consent_given=payload.consent_given,
        consent_scope=payload.consent_scope,
        language=payload.language,
        ip_address=request.client.host if request.client else None,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    log_audit_event(
        db,
        action="CONSENT_UPDATED",
        resource_type="consent_record",
        resource_id=str(consent.id),
        user_id=current_user.id,
        actor_role=current_user.role,
        details={"consent_given": payload.consent_given, "scope": payload.consent_scope},
    )
    return consent


@router.get("/consent/history", response_model=list[ConsentResponse])
def get_consent_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == current_user.id)
        .order_by(ConsentRecord.consented_at.desc())
        .all()
    )
