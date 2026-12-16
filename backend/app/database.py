from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from app.utils.config import get_settings

settings = get_settings()

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

database_url = settings.DATABASE_URL

if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

engine = create_engine(
    database_url,
    connect_args=connect_args,
    future=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def sync_extracted_medicines(
    db: Session,
    doc_id: int,
    extracted,
    medicines: list[dict],
) -> None:
    """Replace child ExtractedMedicine rows ONLY for this specific document (never touches other docs)."""
    from app.models.entities import ExtractedMedicine

    db.query(ExtractedMedicine).filter(ExtractedMedicine.extracted_data_id == extracted.id).delete()
    for med in medicines:
        db.add(
            ExtractedMedicine(
                document_id=doc_id,
                extracted_data_id=extracted.id,
                name=med["name"],
                strength=med["strength"],
                frequency=med["frequency"],
                duration=med["duration"],
                verification_status=med["verification_status"],
            )
        )


def ensure_schema_migrations() -> None:
    """Create missing tables/columns and backfill ExtractedMedicine safely without data loss."""
    from app.models.entities import ExtractedMedicalData, ExtractedMedicine
    from app.services.ocr_service import normalize_medicine_items

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        if settings.DATABASE_URL.startswith("sqlite"):
            cols = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(extracted_medical_data)")).fetchall()
            ]
            if cols and "patient_metadata" not in cols:
                conn.execute(
                    text("ALTER TABLE extracted_medical_data ADD COLUMN patient_metadata JSON NOT NULL DEFAULT '{}'")
                )

    db = SessionLocal()
    try:
        rows = db.query(ExtractedMedicalData).all()
        changed = False
        for ext in rows:
            if not ext.medicines:
                continue
            existing_count = (
                db.query(ExtractedMedicine)
                .filter(ExtractedMedicine.extracted_data_id == ext.id)
                .count()
            )
            if existing_count == 0:
                normalized = normalize_medicine_items(ext.medicines)
                if normalized:
                    sync_extracted_medicines(db, ext.document_id, ext, normalized)
                    changed = True
        if changed:
            db.commit()
    finally:
        db.close()
