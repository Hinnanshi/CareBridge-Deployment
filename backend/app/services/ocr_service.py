import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pytesseract
from PIL import Image, ImageEnhance, ImageOps
from pypdf import PdfReader

from app.utils.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/jpg",
    "image/png",
}

COMMON_LAB_NAMES = [
    "Hemoglobin",
    "Haemoglobin",
    "Hb",
    "WBC",
    "Total Leukocyte Count",
    "TLC",
    "RBC",
    "Platelets",
    "Platelet Count",
    "PCV",
    "Hematocrit",
    "MCV",
    "MCH",
    "MCHC",
    "ESR",
    "Fasting Blood Glucose",
    "Fasting Blood Sugar",
    "Blood Glucose",
    "Fasting Glucose",
    "Postprandial Blood Sugar",
    "PPBS",
    "Random Blood Sugar",
    "FBS",
    "RBS",
    "HbA1c",
    "Creatinine",
    "Serum Creatinine",
    "Blood Urea",
    "Urea",
    "BUN",
    "Uric Acid",
    "eGFR",
    "Total Cholesterol",
    "Triglycerides",
    "LDL",
    "HDL",
    "VLDL",
    "TSH",
    "T3",
    "T4",
    "FT3",
    "FT4",
    "SGOT",
    "SGPT",
    "AST",
    "ALT",
    "Alkaline Phosphatase",
    "ALP",
    "Bilirubin",
    "Total Bilirubin",
    "Direct Bilirubin",
    "Indirect Bilirubin",
    "Total Protein",
    "Albumin",
    "Globulin",
    "CRP",
    "Sodium",
    "Potassium",
    "Chloride",
    "Calcium",
    "Vitamin D",
    "Vitamin B12",
    "Ferritin",
    "Iron",
    "Troponin",
    "D-Dimer",
    "INR",
    "PT",
    "SpO2",
]

NON_LAB_LINE_KEYWORDS = (
    "hospital",
    "clinic",
    "road",
    "marg",
    "street",
    "avenue",
    "bengaluru",
    "bangalore",
    "mumbai",
    "delhi",
    "chennai",
    "hyderabad",
    "kolkata",
    "pune",
    "pin",
    "pincode",
    "phone",
    "tel",
    "mobile",
    "mob",
    "fax",
    "email",
    "opd",
    "uhid",
    "patient id",
    "patient name",
    "diagnosis",
    "prescription",
    "advice",
    "address",
    "referring",
    "reg. no",
    "reg no",
    "tablet",
    "capsule",
    "syrup",
    "tab.",
    "cap.",
)

MONTH_PATTERN = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)

UNIT_PATTERN = r"(?:mg|mcg|ug|g|gm|ml|IU|%|units?)"


def _resolve_tesseract_cmd() -> str | None:
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]:
        if Path(candidate).exists():
            return candidate
    return None


def _preprocess_image_for_ocr(image_path: Path) -> Optional[Path]:
    """
    Create a temporary grayscale, padded, gently upscaled & contrast-enhanced PNG
    to improve local WinRT/Tesseract OCR legibility without modifying the source upload.
    """
    try:
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img).convert("L")
            if img.width < 1500:
                scale = min(2.0, 1600.0 / max(img.width, 1))
                new_w = min(3600, max(img.width, int(round(img.width * scale))))
                new_h = min(3600, max(img.height, int(round(img.height * scale))))
                if new_w > img.width:
                    img = img.resize((new_w, new_h), Image.Resampling.BICUBIC)
            img = ImageEnhance.Contrast(img).enhance(1.2)
            img = ImageOps.expand(img, border=24, fill=255)
            tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            tmp_path = Path(tmp.name)
            tmp.close()
            img.convert("RGB").save(tmp_path, format="PNG")
            return tmp_path
    except Exception:
        return None


def _run_windows_ocr_single(image_path: Path) -> str:
    """Invoke Windows.Media.Ocr directly via .NET FileStream (avoids StorageFile broker restrictions)."""
    if platform.system() != "Windows":
        return ""
    ps_script = (
        "$ErrorActionPreference = 'Stop'; "
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]; "
        "$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]; "
        "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
        "Function Await($WinRtTask, $ResultType) { $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask)); $netTask.Wait(-1) | Out-Null; $netTask.Result }; "
        "$fs = [System.IO.File]::OpenRead($env:CAREBRIDGE_OCR_FILE); "
        "try { "
        "  $ras = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs); "
        "  $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder]); "
        "  $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]); "
        "  $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); "
        "  if ($null -eq $engine) { return }; "
        "  $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult]); "
        "  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "  $lines = ($result.Lines | ForEach-Object { $_.Text }) -join [Environment]::NewLine; "
        "  if ([string]::IsNullOrWhiteSpace($lines)) { Write-Output $result.Text } else { Write-Output $lines } "
        "} finally { $fs.Dispose() }"
    )
    env = os.environ.copy()
    env["CAREBRIDGE_OCR_FILE"] = str(image_path.resolve())
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=25,
        )
        if proc.returncode == 0:
            return (proc.stdout or "").strip()
    except Exception:
        return ""
    return ""


def _run_windows_ocr(image_path: Path) -> str:
    """Run WinRT OCR on a preprocessed copy first, falling back to the raw image if needed."""
    if platform.system() != "Windows":
        return ""
    prep_path = _preprocess_image_for_ocr(image_path)
    try:
        if prep_path and prep_path.exists():
            prep_text = _run_windows_ocr_single(prep_path)
            if prep_text:
                return prep_text
        return _run_windows_ocr_single(image_path)
    finally:
        if prep_path and prep_path.exists():
            try:
                prep_path.unlink()
            except Exception:
                pass


def _extract_image_text(image_path: Path) -> Tuple[str, str]:
    tesseract_cmd = _resolve_tesseract_cmd()
    if tesseract_cmd:
        prep_path = _preprocess_image_for_ocr(image_path)
        try:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            target = prep_path if prep_path and prep_path.exists() else image_path
            with Image.open(target) as img:
                text = pytesseract.image_to_string(img).strip()
                if text:
                    return text, "tesseract_ocr"
            if target != image_path:
                with Image.open(image_path) as img:
                    text = pytesseract.image_to_string(img).strip()
                    if text:
                        return text, "tesseract_ocr"
        except Exception:
            pass
        finally:
            if prep_path and prep_path.exists():
                try:
                    prep_path.unlink()
                except Exception:
                    pass

    win_text = _run_windows_ocr(image_path)
    if win_text:
        return win_text, "windows_media_ocr"

    return "", "ocr_unavailable_or_unreadable"


def extract_raw_text(file_path: Path, mime_type: str) -> Tuple[str, str]:
    """
    Returns (extracted_text, engine_name).
    Supports PDF (pypdf + embedded-image OCR fallback) and JPG/PNG (Tesseract or Windows Media OCR).
    """
    ext = file_path.suffix.lower()

    if ext == ".pdf" or mime_type == "application/pdf":
        try:
            reader = PdfReader(str(file_path))
            pages_text = [(page.extract_text() or "").strip() for page in reader.pages]
            combined = "\n".join(t for t in pages_text if t).strip()
            if combined:
                return combined, "pypdf"

            # Local OCR fallback for scanned PDFs containing embedded page images
            scanned_texts: List[str] = []
            engine_used = "pypdf_no_embedded_text"
            for page in reader.pages[:5]:
                for img_obj in getattr(page, "images", []) or []:
                    img_data = getattr(img_obj, "data", None)
                    if not img_data:
                        continue
                    suffix = Path(getattr(img_obj, "name", "page.png")).suffix or ".png"
                    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
                    tmp_path = Path(tmp.name)
                    try:
                        tmp.write(img_data)
                        tmp.close()
                        txt, eng = _extract_image_text(tmp_path)
                        if txt:
                            scanned_texts.append(txt)
                            engine_used = f"pypdf+{eng}"
                    finally:
                        if tmp_path.exists():
                            try:
                                tmp_path.unlink()
                            except Exception:
                                pass
            if scanned_texts:
                return "\n".join(scanned_texts).strip(), engine_used
        except Exception:
            pass
        return "", "pypdf_no_embedded_text"

    return _extract_image_text(file_path)


def classify_document_type(raw_text: str, requested_type: str = "other") -> str:
    """Route explicitly typed documents or classify conservatively when type is 'other'."""
    if requested_type in ("prescription", "lab_report"):
        return requested_type

    low = raw_text.lower()
    rx_score = sum(
        1
        for kw in ("prescription", "rx", "opd no", "medicine", "dose", "frequency", "duration", "tab.", "cap.")
        if kw in low
    )
    lab_score = sum(
        1
        for kw in ("pathology", "biochemistry", "hematology", "reference range", "ref:", "hemoglobin", "hba1c", "sample date")
        if kw in low
    )
    if rx_score >= lab_score and rx_score > 0:
        return "prescription"
    if lab_score > rx_score:
        return "lab_report"
    return "prescription"


def normalize_medicine_items(items: list[dict], force_status: str | None = None) -> list[dict]:
    """Normalize extracted or edited medicine dicts without inventing missing values."""
    normalized = []
    for raw in items or []:
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        strength = str(raw.get("strength") or raw.get("dosage") or "Needs Verification").strip() or "Needs Verification"
        frequency = str(raw.get("frequency") or "Needs Verification").strip() or "Needs Verification"
        duration = str(raw.get("duration") or "Needs Verification").strip() or "Needs Verification"
        status_val = force_status or str(
            raw.get("verification_status") or raw.get("status") or "NEEDS_VERIFICATION"
        )
        normalized.append(
            {
                "name": name,
                "strength": strength,
                "dosage": strength,
                "frequency": frequency,
                "duration": duration,
                "verification_status": status_val,
                "status": status_val,
            }
        )
    return normalized


def normalize_investigation_items(items: list[dict], force_status: str | None = None) -> list[dict]:
    """Normalize edited investigation dicts and remove blank entries without inventing missing values."""
    normalized = []
    for raw in items or []:
        name = str(raw.get("name") or "").strip()
        if not name:
            continue
        value = str(raw.get("value") or "").strip() or "Needs Verification"
        unit = str(raw.get("unit") or "").strip() or "Needs Verification"
        ref_range = str(raw.get("reference_range") or "").strip() or "Not visible"
        resolved = value != "Needs Verification" and unit != "Needs Verification"
        status_val = force_status or ("EXTRACTED" if resolved else "NEEDS_VERIFICATION")
        normalized.append(
            {
                "name": name,
                "value": value,
                "unit": unit,
                "reference_range": ref_range,
                "status": status_val,
            }
        )
    return normalized


def recompute_uncertain_fields(
    document_type: str,
    raw_ocr_text: str,
    patient_name: Optional[str],
    document_date: Optional[str],
    patient_metadata: Dict[str, Any],
    medicines: List[Dict[str, Any]],
    investigations: List[Dict[str, Any]],
    mark_verified: bool = False,
) -> List[str]:
    """Recompute remaining Needs Verification flags after user/doctor edits."""
    if mark_verified:
        return []

    uncertain: List[str] = []
    if not (raw_ocr_text or "").strip() and not medicines and not investigations:
        uncertain.append("Document text could not be automatically extracted. Needs Verification.")
    if not (patient_name or "").strip():
        uncertain.append("Patient Name (Needs Verification)")
    if not (document_date or "").strip():
        label = "Report Date" if document_type == "lab_report" else "Prescription Date"
        uncertain.append(f"{label} (Needs Verification)")

    doc_kind = classify_document_type(raw_ocr_text or "", document_type)
    if doc_kind == "lab_report":
        if not investigations:
            uncertain.append("Laboratory investigation values were not clearly detected. Needs Verification.")
        for inv in investigations:
            if inv.get("value") == "Needs Verification":
                uncertain.append(f"Value for {inv.get('name', 'Test')} (Needs Verification)")
            if inv.get("unit") == "Needs Verification":
                uncertain.append(f"Unit for {inv.get('name', 'Test')} (Needs Verification)")
    else:
        doc_name = (patient_metadata or {}).get("doctor_name")
        if not doc_name or doc_name == "Needs Verification":
            uncertain.append("Doctor Name (Needs Verification)")
        if not medicines:
            uncertain.append("Medicines could not be structured automatically (Needs Verification)")
        for med in medicines:
            mname = med.get("name", "Medicine")
            if (med.get("strength") or med.get("dosage")) == "Needs Verification":
                uncertain.append(f"Strength for {mname} (Needs Verification)")
            if med.get("frequency") == "Needs Verification":
                uncertain.append(f"Frequency for {mname} (Needs Verification)")
            if med.get("duration") == "Needs Verification":
                uncertain.append(f"Duration for {mname} (Needs Verification)")

    return list(dict.fromkeys(uncertain))


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _is_valid_person_name(candidate: str) -> bool:
    if not candidate or len(candidate) < 2 or len(candidate) > 60:
        return False
    if any(ch.isdigit() for ch in candidate):
        return False
    if not re.fullmatch(r"[A-Za-z][A-Za-z\s\.\-']+", candidate):
        return False
    words = [w.strip(" .-'") for w in candidate.split() if w.strip(" .-'")]
    if not words or len(words) > 5:
        return False
    if not any(len(w) >= 2 for w in words):
        return False
    bad_tokens = (
        "hospital",
        "clinic",
        "prescription",
        "opd",
        "address",
        "phone",
        "mobile",
        "report",
        "diagnostic",
        "pathology",
        "laboratory",
        "dental",
        "center",
        "centre",
        "medical",
        "carebridge",
        "unknown",
        "male",
        "female",
        "years",
        "yrs",
        "needs verification",
        "uhid",
        "patient id",
        "diagnosis",
        "doctor",
        "sample",
        "date",
    )
    low = candidate.lower()
    if any(tok in low for tok in bad_tokens):
        return False
    return True


def _extract_patient_name(text: str) -> Optional[str]:
    stop_boundaries = (
        r"(?=\s+(?:PRESCRIPTION|LAB\s*REPORT|PATHOLOGY|OPD\s*(?:No|Number|#)?|Patient\s*ID|UHID|Date|"
        r"Age(?:\s*/\s*Sex)?|Sex|Gender|Diagnosis|Phone|Mobile|Tel|Address|Doctor|Dr\.|Referring|Ref\.?|"
        r"S\.\s*No|Advice|Rx|Sample|Reg\.?|Visit|Token|Ward|DOB|Consult|\d{1,3}\s*(?:Years?|Yrs?|Y|/)|"
        r"\(\s*\d{1,3})|[\r\n]|$)"
    )
    patterns = [
        rf"(?:Patient\s*Name|Name\s*of\s*Patient|Pt\.?\s*Name)\s*[:.\-;]?\s*(.+?){stop_boundaries}",
        rf"(?<!Hospital\s)(?<!Clinic\s)(?<!Doctor\s)(?<!Lab\s)(?<!Test\s)(?<!Father\s)(?<!Mother\s)\bName\s*[:.\-;]\s*(.+?){stop_boundaries}",
        rf"\bPatient\s*[:\-]\s*(?!ID\b|No\b|History\b)(.+?){stop_boundaries}",
    ]

    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if not m:
            continue
        candidate = _normalize_whitespace(m.group(1)).strip(" :.-,;")
        if _is_valid_person_name(candidate):
            return candidate

    # Columnar fallback: label on one line, value on following line(s)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    label_only_re = re.compile(
        r"^(?:Patient\s*Name|Name\s*of\s*Patient|Pt\.?\s*Name)\s*[:.\-]?$",
        re.IGNORECASE,
    )
    skip_label_re = re.compile(
        r"^(?:Date|Patient\s*ID|UHID|OPD\s*(?:No\.?|Number)?|Age(?:\s*/\s*Sex)?|Sex|Gender|Phone|Mobile|PRESCRIPTION|LAB\s*REPORT)\b",
        re.IGNORECASE,
    )
    for idx, line in enumerate(lines):
        if label_only_re.match(line):
            for nxt in lines[idx + 1 : idx + 5]:
                if skip_label_re.match(nxt):
                    continue
                cand = re.split(stop_boundaries, nxt, maxsplit=1, flags=re.IGNORECASE)[0]
                cand = _normalize_whitespace(cand).strip(" :.-,;")
                if _is_valid_person_name(cand):
                    return cand

    # Honorific fallback in header (e.g., "Mr. Sachin Sansare 28/M")
    header = text[:500]
    hon_m = re.search(
        r"\b((?:Mr|Mrs|Ms|Miss|Smt|Shri)\.?\s+[A-Z][a-zA-Z]{1,20}(?:\s+[A-Z][a-zA-Z]{1,20}){1,2})(?=\s+\d|\s*[\r\n]|$)",
        header,
    )
    if hon_m:
        cand = _normalize_whitespace(hon_m.group(1)).strip(" :.-,;")
        if _is_valid_person_name(cand):
            return cand

    return None


def _is_plausible_date(token: str, strict_4digit_year: bool = False) -> bool:
    clean = _normalize_whitespace(token)
    # Month-name formats
    if re.search(MONTH_PATTERN, clean, re.IGNORECASE):
        nums = [int(n) for n in re.findall(r"\d+", clean)]
        if len(nums) >= 2:
            day = nums[0] if nums[0] <= 31 else nums[1]
            year = nums[-1]
            if year < 100:
                year += 2000
            return 1 <= day <= 31 and 1990 <= year <= 2100
        return False

    parts = re.split(r"[/\-.]", clean)
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return False
    a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
    if len(parts[0]) == 4:
        return 1990 <= a <= 2100 and 1 <= b <= 12 and 1 <= c <= 31
    if strict_4digit_year and len(parts[2]) != 4:
        return False
    if len(parts[2]) == 4 and not (1990 <= c <= 2100):
        return False
    return (1 <= a <= 31 and 1 <= b <= 12) or (1 <= a <= 12 and 1 <= b <= 31)


def _clean_date_str(token: str) -> str:
    cleaned = re.sub(r"\s*([/\-.])\s*", r"\1", _normalize_whitespace(token))
    cleaned = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", cleaned, flags=re.IGNORECASE)
    return _normalize_whitespace(cleaned).strip(" .,:;")


def _extract_document_date(text: str) -> Optional[str]:
    date_token = (
        rf"(?:\d{{1,2}}(?:st|nd|rd|th)?[-/ .]{MONTH_PATTERN}[-/ .,]\d{{2,4}}|"
        rf"{MONTH_PATTERN}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|"
        rf"\d{{1,2}}\s*[/.\-]\s*\d{{1,2}}\s*[/.\-]\s*\d{{2,4}}|"
        rf"\d{{4}}\s*[/.\-]\s*\d{{1,2}}\s*[/.\-]\s*\d{{1,2}})"
    )

    # Priority 1: Explicit date labels (excluding Date of Birth / DOB), handles columnar labels like "Date Patient ID 16-Dec-2026"
    label_re = re.compile(
        rf"(?<!of\s)(?<!Birth\s)\b(?:Prescription\s*Date|Report(?:ed)?\s*(?:On|Date)|Sample\s*(?:Collected\s*)?Date|"
        rf"Collection\s*Date|Visit\s*Date|Consultation\s*Date|Dated|Date\s*/\s*Time|Date(?!\s+of\s+Birth\b)|Dt\.?)"
        rf"\s*[:.\-]?\s*(?:[A-Za-z0-9\s/:.\-]{{0,45}}?)(?<![\d/.\-])({date_token})(?![\d/.\-])",
        re.IGNORECASE,
    )
    for m in label_re.finditer(text):
        cand = _clean_date_str(m.group(1))
        if _is_plausible_date(cand, strict_4digit_year=False):
            return cand

    # Priority 2: First plausible date in header area (excluding DOB/Birth/Expiry lines)
    header_lines = text[:900].splitlines()
    for line in header_lines:
        low = line.lower()
        if any(skip in low for skip in ("dob", "birth", "exp", "expiry", "valid")):
            continue
        for m in re.finditer(rf"(?<![\d/.\-])({date_token})(?![\d/.\-])", line, re.IGNORECASE):
            cand = _clean_date_str(m.group(1))
            if _is_plausible_date(cand, strict_4digit_year=True):
                return cand
    return None


def _extract_patient_metadata(raw_text: str, doc_kind: str) -> Dict[str, Optional[str]]:
    flat = _normalize_whitespace(raw_text)

    # OPD Number
    opd_number = None
    opd_match = re.search(
        r"\bOPD\s*(?:No\.?|Number|#)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})",
        flat,
        re.IGNORECASE,
    )
    if opd_match and any(c.isdigit() for c in opd_match.group(1)):
        opd_number = opd_match.group(1).strip(" .,:;")

    # Patient ID / UHID
    patient_id = None
    pid_match = re.search(
        r"\b(?:Patient\s*ID|UHID)\s*[:.\-]?\s*(?:\d{1,2}[-/. ][A-Za-z0-9]{2,9}[-/. ]\d{2,4}\s+)?([A-Z]{1,6}[-/]\d{2,4}[-/]\d{2,6}|[A-Z0-9]{2,}[-/][A-Z0-9\-]{2,})\b",
        flat,
        re.IGNORECASE,
    )
    if pid_match:
        patient_id = pid_match.group(1).strip(" .,:;")

    # Age & Sex (supports both "Age: 54 Sex: Male" and columnar "Age / Sex ... 54 Years / Male" or "28/M")
    age = None
    sex = None
    age_sex_pair = re.search(
        r"\b(\d{1,3})\s*(?:Years?|Yrs?|Y)?\s*/\s*(Male|Female|Other|M|F)\b",
        flat,
        re.IGNORECASE,
    )
    if age_sex_pair:
        age_val = int(age_sex_pair.group(1))
        if 0 <= age_val <= 120:
            age = str(age_val)
            raw_sex = age_sex_pair.group(2).capitalize()
            sex = {"M": "Male", "F": "Female"}.get(raw_sex, raw_sex)
    else:
        age_m = re.search(r"\bAge\s*[:.\-]?\s*(\d{1,3})\s*(?:Years?|Yrs?|Y)?\b", flat, re.IGNORECASE)
        if age_m and 0 <= int(age_m.group(1)) <= 120:
            age = age_m.group(1)
        sex_m = re.search(r"\b(?:Sex|Gender)\s*[:.\-]?\s*(Male|Female|Other)\b", flat, re.IGNORECASE)
        if sex_m:
            sex = sex_m.group(1).capitalize()

    # Diagnosis (handles ":" or "." OCR glitch and interleaved Age/Sex + Phone values)
    diagnosis = None
    diag_match = re.search(
        r"\bDiagnosis\s*[:.\-]?\s*(.+?)(?=\s*\b(?:S\.\s*No|Medicine|Medicines|Advice|Rx|Dr\.|Doctor|Investigations|BIOCHEMISTRY|HEMATOLOGY)\b|$)",
        raw_text,
        re.IGNORECASE | re.DOTALL,
    )
    if diag_match:
        diag_text = _normalize_whitespace(diag_match.group(1))
        diag_text = re.sub(
            r"^(?:\d{1,3}\s*(?:Years?|Yrs?|Y)?\s*/\s*(?:Male|Female|Other|M|F)\s*)+",
            "",
            diag_text,
            flags=re.IGNORECASE,
        )
        # Strip interleaved phone numbers like "+91 98765 43210"
        diag_text = re.sub(r"\+?\d[\d\s\-]{7,16}\d", " ", diag_text)
        # Strip ICD-10 parenthetical codes including OCR-mangled variants like (I10), (110), (E11.9), (El 1.9)
        diag_text = re.sub(r"\s*\([A-Za-z0-9\s\.]{1,8}\d+(?:\.\d+)?[A-Za-z0-9]*\)", "", diag_text)
        diag_text = _normalize_whitespace(diag_text).strip(" .,:;")
        if diag_text and len(diag_text) >= 2:
            diagnosis = diag_text

    # Doctor Name (for prescriptions)
    doctor_name = None
    if doc_kind == "prescription":
        doc_match = re.search(
            r"(?:Consulting\s*Doctor|Prescribed\s*By|Doctor)\s*[:.\-]\s*(Dr\.?\s*[A-Za-z][A-Za-z\s\.]{2,40}?)(?=\s+\b(?:Reg|MBBS|MD|MS|BDS|MDS|DNB|Date|Phone|OPD|Patient|Signature)\b|[\r\n]|$)",
            raw_text,
            re.IGNORECASE,
        )
        if not doc_match:
            doc_match = re.search(
                r"\b(Dr\.?\s+[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,2})\b",
                raw_text,
            )
        if doc_match:
            cand = _normalize_whitespace(doc_match.group(1))
            cand = re.sub(
                r"\s+\b(?:MBBS|MD|MS|BDS|MDS|DNB|DM|MCh|BAMS|BHMS|PhD|Reg\.?)\b.*$",
                "",
                cand,
                flags=re.IGNORECASE,
            ).strip(" .,:;")
            if cand and "hospital" not in cand.lower():
                doctor_name = cand

    return {
        "opd_number": opd_number,
        "patient_id": patient_id,
        "age": age,
        "sex": sex,
        "diagnosis": diagnosis,
        "doctor_name": doctor_name,
    }


def _normalize_ocr_dosage_tokens(text: str) -> str:
    """Fix OCR digit/letter confusions exclusively inside dosage-unit contexts (e.g., 'IO mg' -> '10 mg')."""
    out = re.sub(rf"\b[Il1][O0]\s*({UNIT_PATTERN})\b", r"10 \1", text, flags=re.IGNORECASE)
    out = re.sub(rf"\b([1-9])[O0]{{2}}\s*({UNIT_PATTERN})\b", r"\g<1>00 \2", out, flags=re.IGNORECASE)
    out = re.sub(rf"\b([1-9])[O0]\s*({UNIT_PATTERN})\b", r"\g<1>0 \2", out, flags=re.IGNORECASE)
    return out


def _clean_medicine_name(raw_entry: str) -> Tuple[str, Optional[str]]:
    """Strip numbering, dosage forms, and embedded strength from a medicine entry."""
    entry = _normalize_whitespace(_normalize_ocr_dosage_tokens(raw_entry))
    entry = re.sub(r"^(?:\d+[\.\)]\s*|[-*]\s*)", "", entry)
    entry = re.sub(r"^(?:Tab\.?|Tablet|Cap\.?|Capsule|Syp\.?|Syrup|Inj\.?|Injection|Rx)\s+", "", entry, flags=re.IGNORECASE)

    strength_match = re.search(
        rf"\b(\d+(?:\.\d+)?\s*{UNIT_PATTERN})\b",
        entry,
        re.IGNORECASE,
    )
    embedded_strength = _normalize_whitespace(strength_match.group(1)) if strength_match else None

    cleaned = re.sub(
        rf"\s+\d+(?:\.\d+)?\s*{UNIT_PATTERN}\b.*$",
        "",
        entry,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\s+\b(?:tablets?|tab\.?|capsules?|cap\.?|syrup|syp\.?|injection|inj\.?|drops|ointment|gel|cream|inhaler|suspension|solution)\b.*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = _normalize_whitespace(cleaned).strip(" .,-:")
    return cleaned, embedded_strength


def _split_columnar_medicines(med_block: str) -> List[Tuple[str, Optional[str]]]:
    """Split a columnar Medicine block into individual (name, embedded_strength) tuples."""
    block = _normalize_whitespace(_normalize_ocr_dosage_tokens(med_block))
    if not block:
        return []

    form_pattern = re.compile(
        rf"([A-Za-z][A-Za-z0-9\-\+\s/()]{{1,50}}?(?:\s+\d+(?:\.\d+)?\s*{UNIT_PATTERN})?\s+\b(?:tablets?|tab\.?|capsules?|cap\.?|syrup|syp\.?|injection|inj\.?|drops|ointment|gel|cream|inhaler|suspension|solution)\b)",
        re.IGNORECASE,
    )
    matches = form_pattern.findall(block)
    if matches:
        results = []
        for m in matches:
            name, strength = _clean_medicine_name(m)
            if name:
                results.append((name, strength))
        if results:
            return results

    lines = [ln.strip() for ln in med_block.splitlines() if ln.strip()]
    if len(lines) > 1:
        results = []
        for ln in lines:
            name, strength = _clean_medicine_name(ln)
            if name:
                results.append((name, strength))
        return results

    strength_split = re.findall(
        rf"([A-Za-z][A-Za-z0-9\-\+\s]{{1,40}}?\s+\d+(?:\.\d+)?\s*{UNIT_PATTERN})",
        block,
        re.IGNORECASE,
    )
    if strength_split:
        return [
            (n, s)
            for n, s in (_clean_medicine_name(item) for item in strength_split)
            if n
        ]

    name, strength = _clean_medicine_name(block)
    return [(name, strength)] if name else []


def _parse_columnar_prescription_table(raw_text: str) -> List[Dict[str, Any]]:
    """
    Parse prescription tables where OCR reads columns sequentially:
    Medicine ... Dose ... Frequency ... Duration ...
    """
    col_match = re.search(
        r"\bMedicines?\b\s*(.*?)\s*\b(?:Dose|Dosage|Strength)\b\s*(.*?)\s*\bFrequency\b\s*(.*?)(?:\s*\bDuration\b\s*(.*?))?(?=\s*(?:•|\*\s*[A-Za-z]|\b(?:Advice|Instructions|Doctor|Dr\.|Signature|Follow\s*up|Review\s*after|Note)\b)|$)",
        raw_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not col_match:
        return []

    med_block = col_match.group(1) or ""
    dose_block = _normalize_ocr_dosage_tokens(col_match.group(2) or "")
    freq_block = col_match.group(3) or ""
    dur_block = col_match.group(4) or ""

    med_items = _split_columnar_medicines(med_block)
    if not med_items:
        return []

    doses = [
        _normalize_whitespace(d)
        for d in re.findall(
            rf"\b\d+(?:\.\d+)?\s*{UNIT_PATTERN}\b|(?<!\w)[-—]{{1,2}}(?!\w)|\bN/?A\b",
            dose_block,
            re.IGNORECASE,
        )
    ]

    freq_pattern = re.compile(
        r"(?:Once\s+(?:daily|a\s+day)|Twice\s+(?:daily|a\s+day)|Thrice\s+(?:daily|a\s+day)|"
        r"Three\s+times(?:\s+a\s+day|\s+daily)?|Four\s+times(?:\s+a\s+day|\s+daily)?|"
        r"Every\s+\d+\s*(?:hours?|hrs?)|\bQ\d+H\b|\bSTAT\b|"
        r"\bOD\b|\bBD\b|\bTDS\b|\bQID\b|\bHS\b|\bSOS\b|\bPRN\b|\b[01]\s*-\s*[01]\s*-\s*[01]\b)"
        r"(?:\s*\([^)]+\)|\s+(?:morning|night|evening|at\s+bedtime|before\s+breakfast|after\s+meals?|before\s+meals?|after\s+food|before\s+food))?",
        re.IGNORECASE,
    )
    freqs = [_normalize_whitespace(f) for f in freq_pattern.findall(freq_block)]

    durations = [
        _normalize_whitespace(d)
        for d in re.findall(
            r"\b\d+\s*(?:days?|weeks?|wks?|months?|mos?)\b|\b(?:SOS|Ongoing|As\s+directed)\b",
            dur_block,
            re.IGNORECASE,
        )
    ]

    exact_doses = len(doses) == len(med_items)
    records: List[Dict[str, Any]] = []
    for idx, (med_name, embedded_strength) in enumerate(med_items):
        if exact_doses:
            raw_d = doses[idx]
            strength = embedded_strength or "Needs Verification" if raw_d.upper() in ("-", "--", "—", "N/A", "NA") else raw_d
        else:
            strength = embedded_strength or "Needs Verification"

        frequency = freqs[idx] if idx < len(freqs) else "Needs Verification"
        frequency = re.sub(r"\b([01])\s*-\s*([01])\s*-\s*([01])\b", r"\1-\2-\3", frequency)
        duration = durations[idx] if idx < len(durations) else "Needs Verification"

        all_resolved = (
            bool(med_name)
            and strength != "Needs Verification"
            and frequency != "Needs Verification"
            and duration != "Needs Verification"
        )
        ver_status = "EXTRACTED" if all_resolved else "NEEDS_VERIFICATION"

        records.append(
            {
                "name": med_name,
                "strength": strength,
                "dosage": strength,
                "frequency": frequency,
                "duration": duration,
                "verification_status": ver_status,
                "status": ver_status,
            }
        )
    return records


def _expand_prescription_lines(raw_text: str) -> List[str]:
    """Split flattened multi-medicine lines and separate glued OCR frequency suffixes."""
    expanded: List[str] = []
    for raw_ln in raw_text.splitlines():
        ln = _normalize_whitespace(_normalize_ocr_dosage_tokens(raw_ln))
        if not ln:
            continue
        ln = re.sub(
            r"\b(OD|BD|TDS|QID|HS|SOS)(after|before|morning|night|evening|daily)\b",
            r"\1 \2",
            ln,
            flags=re.IGNORECASE,
        )
        # Split if multiple Tab./Cap./Syp./Inj. commands were collapsed onto one line
        parts = re.split(
            r"(?<!^)(?=\b(?:Tab\.?|Cap\.?|Syp\.?|Inj\.?)\s+[A-Za-z])",
            ln,
            flags=re.IGNORECASE,
        )
        for p in parts:
            p_clean = _normalize_whitespace(p)
            if p_clean:
                expanded.append(p_clean)
    return expanded


def _parse_line_by_line_medicines(raw_text: str) -> List[Dict[str, Any]]:
    """Fallback parser for row-wise / numbered / Rx-prefixed / 2-line prescriptions."""
    medicines: List[Dict[str, Any]] = []
    rx_line_re = re.compile(
        rf"^(?:(?P<num>\d+[\.\)])\s*|[-*]\s*)?"
        rf"(?P<prefix>Tab\.?|Tablet|Cap\.?|Capsule|Syp\.?|Syrup|Inj\.?|Injection|Rx)?\s*"
        rf"(?P<name>[A-Za-z][A-Za-z0-9\-\+\s/']{{1,45}}?)"
        rf"(?:\s+(?P<str1>\d+(?:\.\d+)?\s*{UNIT_PATTERN}))?"
        rf"(?:\s+(?P<form>tablets?|tab\.?|capsules?|cap\.?|syrup|syp\.?|injection|inj\.?|drops|ointment|gel|cream|inhaler))?"
        rf"(?:\s+(?P<str2>\d+(?:\.\d+)?\s*{UNIT_PATTERN}))?"
        rf"(?:\s+(?P<freq>(?:Once\s+(?:daily|a\s+day)|Twice\s+(?:daily|a\s+day)|Thrice\s+(?:daily|a\s+day)|"
        rf"Three\s+times(?:\s+a\s+day|\s+daily)?|OD|BD|TDS|QID|HS|SOS|PRN|STAT|[01]\s*-\s*[01]\s*-\s*[01])[^\r\n]*?))?"
        rf"(?:\s+(?:(?:x|×|for)\s*)?(?P<dur>\d+\s*(?:days?|weeks?|wks?|months?|mos?)))?$",
        re.IGNORECASE,
    )
    regimen_cont_re = re.compile(
        r"^(?:(?:Once\s+(?:daily|a\s+day)|Twice\s+(?:daily|a\s+day)|Thrice\s+(?:daily|a\s+day)|"
        r"OD|BD|TDS|QID|HS|SOS|[01]\s*-\s*[01]\s*-\s*[01])(?:\s+.*)?|"
        r"(?:x|×|for)\s*\d+\s*(?:days?|weeks?|wks?|months?|mos?))$",
        re.IGNORECASE,
    )
    skip_words = (
        "patient",
        "hospital",
        "clinic",
        "diagnosis",
        "advice",
        "opd",
        "date",
        "phone",
        "mobile",
        "email",
        "www.",
        "s. no",
        "synthetic",
        "demonstration",
        "previous prescription",
        "follow up",
        "review after",
        "reg. no",
        "mbbs",
    )

    lines = _expand_prescription_lines(raw_text)
    idx = 0
    while idx < len(lines):
        clean_line = lines[idx]
        low_line = clean_line.lower()
        if not clean_line or any(w in low_line for w in skip_words):
            idx += 1
            continue

        # Merge next-line regimen continuation (e.g., "Tab. Augmentin 625mg" + "1 - 0 - 1 x 5 days")
        consumed_next = False
        if idx + 1 < len(lines) and regimen_cont_re.match(lines[idx + 1]):
            if not re.match(r"^(?:Tab\.?|Cap\.?|Syp\.?|Inj\.?)\s", lines[idx + 1], re.IGNORECASE):
                candidate_line = f"{clean_line} {lines[idx + 1]}"
                consumed_next = True
            else:
                candidate_line = clean_line
        else:
            candidate_line = clean_line

        m = rx_line_re.match(candidate_line)
        if not m and consumed_next:
            m = rx_line_re.match(clean_line)
            consumed_next = False
        if not m:
            idx += 1
            continue

        has_rx_cue = bool(
            m.group("prefix")
            or m.group("form")
            or (m.group("num") and (m.group("str1") or m.group("str2") or m.group("freq")))
        )
        if not has_rx_cue:
            idx += 1
            continue

        med_name = _normalize_whitespace(m.group("name")).strip(" :-,.")
        if (
            len(med_name) < 3
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9\s\-\+\./']+", med_name)
            or any(w in med_name.lower() for w in skip_words)
        ):
            idx += 1
            continue

        strength = _normalize_whitespace(m.group("str2") or m.group("str1") or "") or "Needs Verification"
        freq_raw = _normalize_whitespace(m.group("freq") or "")
        dur_raw = _normalize_whitespace(m.group("dur") or "")

        if not dur_raw and freq_raw:
            dm = re.search(
                r"(?:(?:x|×|for)\s*)?\b(\d+\s*(?:days?|weeks?|wks?|months?|mos?))\b",
                freq_raw,
                re.IGNORECASE,
            )
            if dm:
                dur_raw = _normalize_whitespace(dm.group(1))
                freq_raw = _normalize_whitespace(freq_raw[: dm.start()] + freq_raw[dm.end() :]).strip(" ,-x×")

        freq_raw = re.sub(r"\b([01])\s*-\s*([01])\s*-\s*([01])\b", r"\1-\2-\3", freq_raw)
        frequency = freq_raw or "Needs Verification"
        duration = dur_raw or "Needs Verification"
        all_resolved = (
            strength != "Needs Verification"
            and frequency != "Needs Verification"
            and duration != "Needs Verification"
        )
        ver_status = "EXTRACTED" if all_resolved else "NEEDS_VERIFICATION"

        medicines.append(
            {
                "name": med_name,
                "strength": strength,
                "dosage": strength,
                "frequency": frequency,
                "duration": duration,
                "verification_status": ver_status,
                "status": ver_status,
            }
        )
        idx += 2 if consumed_next else 1
    return medicines


def parse_prescription_document(raw_text: str) -> Dict[str, Any]:
    """Dedicated parser for prescriptions. Never classifies addresses/phones/OPD numbers as labs."""
    uncertain_fields: List[str] = []
    if not raw_text.strip():
        return {
            "patient_name_extracted": None,
            "document_date_extracted": None,
            "patient_metadata": {},
            "medicines": [],
            "investigations": [],
            "uncertain_fields": [
                "Document text could not be automatically extracted. Needs Verification."
            ],
        }

    patient_name = _extract_patient_name(raw_text)
    if not patient_name:
        uncertain_fields.append("Patient Name (Needs Verification)")

    doc_date = _extract_document_date(raw_text)
    if not doc_date:
        uncertain_fields.append("Prescription Date (Needs Verification)")

    metadata = _extract_patient_metadata(raw_text, doc_kind="prescription")
    if not metadata.get("doctor_name"):
        metadata["doctor_name"] = "Needs Verification"
        uncertain_fields.append("Doctor Name (Needs Verification)")
    if not metadata.get("opd_number"):
        uncertain_fields.append("OPD Number (Needs Verification)")

    medicines = _parse_columnar_prescription_table(raw_text)
    if not medicines:
        medicines = _parse_line_by_line_medicines(raw_text)

    if not medicines:
        uncertain_fields.append("Medicines could not be structured automatically (Needs Verification)")
    else:
        for med in medicines:
            if med["strength"] == "Needs Verification":
                uncertain_fields.append(f"Strength for {med['name']} (Needs Verification)")
            if med["frequency"] == "Needs Verification":
                uncertain_fields.append(f"Frequency for {med['name']} (Needs Verification)")
            if med["duration"] == "Needs Verification":
                uncertain_fields.append(f"Duration for {med['name']} (Needs Verification)")

    return {
        "patient_name_extracted": patient_name,
        "document_date_extracted": doc_date,
        "patient_metadata": metadata,
        "medicines": medicines,
        "investigations": [],
        "uncertain_fields": list(dict.fromkeys(uncertain_fields)),
    }


UNITLESS_LAB_TESTS = {"inr", "sp02", "spo2", "ph", "specific gravity"}
QUALITATIVE_VALUES = {"positive", "negative", "reactive", "non-reactive", "non reactive", "trace", "absent", "nil"}
LAB_UNIT_RE = re.compile(
    r"^(?:[A-Za-zµμ%]+(?:/[A-Za-zµμ\^\d]+)?|/[A-Za-z]+|10\^\d+/[A-Za-zµμ]+|"
    r"million/[A-Za-z]+|lakhs?/[A-Za-z]+|cells/[A-Za-z\s]+)",
    re.IGNORECASE,
)


def _is_known_lab_name(test_name: str) -> bool:
    low = test_name.lower().strip()
    return any(re.search(rf"\b{re.escape(k.lower())}\b", low) for k in COMMON_LAB_NAMES)


def _is_non_lab_line(line: str, test_name: str, value: str, unit: str) -> bool:
    low_line = line.lower()
    low_name = test_name.lower().strip(" :-.")
    if not low_name or len(low_name) < 2:
        return True
    if any(kw in low_line for kw in NON_LAB_LINE_KEYWORDS):
        if not _is_known_lab_name(test_name):
            return True
    if low_name in {
        "date",
        "age",
        "phone",
        "mobile",
        "uhid",
        "id",
        "token",
        "patient",
        "ref",
        "reference",
        "reference range",
        "opd",
        "pin",
        "reg",
        "bill",
        "sample",
        "time",
        "sex",
        "gender",
        "page",
        "s. no",
    }:
        return True
    if unit.lower() in {"phone", "pin", "road", "years", "yrs", "y", "male", "female", "days", "weeks", "months", "tab", "tablet", "cap"}:
        return True
    digits_only = value.replace(",", "")
    if re.fullmatch(r"\d{5,}", digits_only) and not unit and not _is_known_lab_name(test_name):
        return True
    return False


def _extract_unit_and_ref(tail: str) -> Tuple[str, str]:
    """Parse unit and reference range cleanly from the portion of a lab line following the value."""
    work = _normalize_whitespace(tail)
    work = re.sub(r"(?<!\d)0/0(?!\d)", "%", work)
    ref_range = ""

    # 1. Explicit labeled parenthetical e.g. (Ref: 13.0 - 17.0 g/dL), (Reference Range: 70-100)
    labeled_ref = re.search(
        r"\(\s*(?:Ref(?:erence)?\s*(?:Range|Interval|Values?)?|Normal(?:\s*Range)?|Bio\.?\s*Ref\.?\s*Interval)\s*[:.\-]?\s*([^)]+)\)",
        work,
        re.IGNORECASE,
    )
    if labeled_ref:
        ref_range = _normalize_whitespace(labeled_ref.group(1)).strip(" :;-")
        work = _normalize_whitespace(work[: labeled_ref.start()] + " " + work[labeled_ref.end() :])

    # Strip status flags like (High), (Low), (Normal), [H], [L]
    work = re.sub(r"\(\s*(?:High|Low|Borderline|Normal|Abnormal|H|L)\s*\)", "", work, flags=re.IGNORECASE)
    work = re.sub(r"\[\s*(?:H|L|High|Low)\s*\]", "", work, flags=re.IGNORECASE)
    work = _normalize_whitespace(work)

    # 2. Unlabeled parenthetical numeric range e.g. (13.0 - 17.0 g/dL) or (< 200 mg/dL)
    if not ref_range:
        paren_ref = re.search(
            r"\(\s*((?:[<>]=?\s*|Up\s+to\s+)?\d[\d,]*(?:\.\d+)?(?:\s*[-–to]+\s*\d[\d,]*(?:\.\d+)?)?(?:\s*[A-Za-z/%µμ\^\d\*]+)?)\s*\)",
            work,
            re.IGNORECASE,
        )
        if paren_ref:
            ref_range = _normalize_whitespace(paren_ref.group(1)).strip(" :;-")
            work = _normalize_whitespace(work[: paren_ref.start()] + " " + work[paren_ref.end() :])

    # 3. Trailing tabular range without parens e.g. "g/dL 13.0 - 17.0" or "mg/dL < 200"
    if not ref_range:
        tab_ref = re.search(
            r"(?:^|\s)((?:[<>]=?\s*\d[\d,]*(?:\.\d+)?|Up\s+to\s+\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s*[-–]\s*\d[\d,]*(?:\.\d+)?)(?:\s*[A-Za-z/%µμ\^\d\*]+)?)$",
            work,
            re.IGNORECASE,
        )
        if tab_ref:
            ref_range = _normalize_whitespace(tab_ref.group(1)).strip(" :;-")
            work = _normalize_whitespace(work[: tab_ref.start()])

    # Strip leading H/L flag token before unit
    work = re.sub(r"^(?:H|L|High|Low)\b\s*", "", work, flags=re.IGNORECASE).strip(" :;-")
    # Strip trailing Ref: prefix if anything partial remained
    work = re.sub(r"\bRef(?:erence)?\b.*$", "", work, flags=re.IGNORECASE).strip(" :;-(")

    unit = ""
    if work:
        um = LAB_UNIT_RE.match(work)
        if um:
            unit = _normalize_whitespace(um.group(0))
        elif len(work) <= 18 and not re.search(r"\d{2,}", work):
            unit = work

    return unit, ref_range


def _parse_columnar_lab_table(raw_text: str) -> List[Dict[str, Any]]:
    """Parse lab tables where WinRT OCR reads Test / Result / Unit / Reference Range sequentially."""
    col_m = re.search(
        r"\b(?:Test\s*Name|Investigation|Parameter)s?\b\s*(.*?)\s*\b(?:Result|Observed\s*Value|Value)s?\b\s*(.*?)"
        r"(?:\s*\bUnits?\b\s*(.*?))?(?:\s*\b(?:Reference\s*Range|Ref\.?\s*Range|Bio\.?\s*Ref\.?|Normal\s*Range)\b\s*(.*?))?"
        r"(?=\s*\b(?:Note|Comment|Interpretation|End\s+of\s+Report|Dr\.|Pathologist)\b|$)",
        raw_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not col_m:
        return []

    test_lines = [ln.strip(" :-•") for ln in (col_m.group(1) or "").splitlines() if ln.strip()]
    test_lines = [t for t in test_lines if _is_known_lab_name(t) or len(t) >= 3]
    val_tokens = re.findall(
        r"(?:[<>]=?\s*\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\b|\b(?:Positive|Negative|Reactive|Non[\-\s]?Reactive|Trace|Absent|Nil)\b)",
        col_m.group(2) or "",
        re.IGNORECASE,
    )
    unit_lines = [ln.strip() for ln in (col_m.group(3) or "").splitlines() if ln.strip()]
    ref_lines = [ln.strip() for ln in (col_m.group(4) or "").splitlines() if ln.strip()]

    if not test_lines or not val_tokens or len(test_lines) > 30:
        return []

    results: List[Dict[str, Any]] = []
    exact_units = len(unit_lines) == len(test_lines)
    exact_refs = len(ref_lines) == len(test_lines)
    for idx, tname in enumerate(test_lines):
        if idx >= len(val_tokens):
            break
        val = _normalize_whitespace(val_tokens[idx])
        unit = unit_lines[idx] if exact_units else ""
        ref = ref_lines[idx] if exact_refs else ""
        is_qual = val.lower() in QUALITATIVE_VALUES or tname.lower() in UNITLESS_LAB_TESTS
        if not unit:
            unit_out = "N/A" if is_qual else "Needs Verification"
            status = "EXTRACTED" if is_qual else "NEEDS_VERIFICATION"
        else:
            unit_out = unit
            status = "EXTRACTED"
        results.append(
            {
                "name": tname,
                "value": val,
                "unit": unit_out,
                "reference_range": ref or "Not visible",
                "status": status,
            }
        )
    return results


def parse_lab_report_document(raw_text: str) -> Dict[str, Any]:
    """Dedicated parser for laboratory reports with strict guards against address/PIN/phone false positives."""
    uncertain_fields: List[str] = []
    if not raw_text.strip():
        return {
            "patient_name_extracted": None,
            "document_date_extracted": None,
            "patient_metadata": {},
            "medicines": [],
            "investigations": [],
            "uncertain_fields": [
                "Document text could not be automatically extracted. Needs Verification."
            ],
        }

    patient_name = _extract_patient_name(raw_text)
    if not patient_name:
        uncertain_fields.append("Patient Name (Needs Verification)")

    doc_date = _extract_document_date(raw_text)
    if not doc_date:
        uncertain_fields.append("Report Date (Needs Verification)")

    metadata = _extract_patient_metadata(raw_text, doc_kind="lab_report")

    investigations = _parse_columnar_lab_table(raw_text)
    if not investigations:
        seen_tests = set()
        val_group = r"([<>]=?\s*\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?|Positive|Negative|Non[\-\s]?Reactive|Reactive|Trace|Absent|Nil)"
        colon_lab_re = re.compile(
            rf"^(?:\d+[\.\)]\s*)?([A-Za-z][A-Za-z0-9\s\-\/\(\)&]{{1,45}}?)\s*[:\-]\s*{val_group}\b(.*)$",
            re.IGNORECASE,
        )
        tabular_lab_re = re.compile(
            rf"^(?:\d+[\.\)]\s*)?([A-Za-z][A-Za-z0-9\s\-\/\(\)&]{{1,45}}?)\s{{2,}}{val_group}\b(.*)$",
            re.IGNORECASE,
        )
        known_names_alt = "|".join(re.escape(k) for k in sorted(COMMON_LAB_NAMES, key=len, reverse=True))
        known_single_space_re = re.compile(
            rf"^(?:\d+[\.\)]\s*)?({known_names_alt})\s+{val_group}\b(.*)$",
            re.IGNORECASE,
        )

        # Split flattened multi-test lines ONLY after a previous value/unit/closing-paren, never inside a test name
        candidate_lines: List[str] = []
        for raw_ln in raw_text.splitlines():
            ln = raw_ln.strip()
            if not ln:
                continue
            parts = re.split(
                rf"(?<=[)\d%])\s+(?=(?:{known_names_alt})\s*[:\-])",
                ln,
                flags=re.IGNORECASE,
            )
            candidate_lines.extend(p.strip() for p in parts if p.strip())

        for clean_line in candidate_lines:
            m = colon_lab_re.match(clean_line) or tabular_lab_re.match(clean_line) or known_single_space_re.match(clean_line)
            if not m:
                continue
            test_name = _normalize_whitespace(m.group(1)).strip(" :-.")
            value = _normalize_whitespace(m.group(2))
            tail = m.group(3) or ""
            unit, ref_range = _extract_unit_and_ref(tail)

            if _is_non_lab_line(clean_line, test_name, value, unit):
                continue

            is_known = _is_known_lab_name(test_name)
            if not is_known and not ref_range:
                continue

            key = test_name.lower()
            if key in seen_tests:
                continue
            seen_tests.add(key)

            is_qual_or_unitless = value.lower() in QUALITATIVE_VALUES or key in UNITLESS_LAB_TESTS
            if unit:
                unit_out = unit
                status = "EXTRACTED"
            elif is_qual_or_unitless:
                unit_out = "N/A"
                status = "EXTRACTED"
            else:
                unit_out = "Needs Verification"
                status = "NEEDS_VERIFICATION"
                uncertain_fields.append(f"Unit for {test_name} (Needs Verification)")

            investigations.append(
                {
                    "name": test_name,
                    "value": value,
                    "unit": unit_out,
                    "reference_range": ref_range or "Not visible",
                    "status": status,
                }
            )
    else:
        for inv in investigations:
            if inv["unit"] == "Needs Verification":
                uncertain_fields.append(f"Unit for {inv['name']} (Needs Verification)")

    if not investigations:
        uncertain_fields.append("Laboratory investigation values were not clearly detected. Needs Verification.")

    return {
        "patient_name_extracted": patient_name,
        "document_date_extracted": doc_date,
        "patient_metadata": metadata,
        "medicines": [],
        "investigations": investigations,
        "uncertain_fields": list(dict.fromkeys(uncertain_fields)),
    }


def _optional_llm_refine(raw_text: str, rule_parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Optional LLM refinement if OPENAI_API_KEY is configured; strictly non-fabricating."""
    if not settings.OPENAI_API_KEY or not raw_text.strip():
        return rule_parsed

    base_url = (settings.LLM_API_BASE_URL or "https://api.openai.com/v1").rstrip("/")
    prompt = (
        "Extract structured fields ONLY from the OCR text below. "
        "NEVER guess or invent missing dosages, numbers, or units. "
        "Use 'Needs Verification' for any missing or unreadable dosage, frequency, duration, or unit. "
        "Return strict JSON with keys: patient_name_extracted, document_date_extracted, patient_metadata, "
        "medicines ([{name, strength, dosage, frequency, duration, verification_status}]), "
        "investigations ([{name, value, unit, reference_range, status}]), uncertain_fields ([string]).\n\n"
        f"OCR TEXT:\n{raw_text[:4000]}"
    )
    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": "You are a cautious medical OCR parser."},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=15.0,
        )
        if resp.status_code == 200:
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            return {
                "patient_name_extracted": parsed.get("patient_name_extracted"),
                "document_date_extracted": parsed.get("document_date_extracted"),
                "patient_metadata": parsed.get("patient_metadata") or rule_parsed.get("patient_metadata") or {},
                "medicines": parsed.get("medicines") or [],
                "investigations": parsed.get("investigations") or [],
                "uncertain_fields": parsed.get("uncertain_fields") or [],
            }
    except Exception:
        pass
    return rule_parsed


def parse_extracted_text(raw_text: str, document_type: str = "other") -> Dict[str, Any]:
    """Classify and route OCR text to the dedicated Prescription or Lab Report parser."""
    doc_kind = classify_document_type(raw_text, document_type)
    if doc_kind == "lab_report":
        structured = parse_lab_report_document(raw_text)
    else:
        structured = parse_prescription_document(raw_text)
    return structured


def process_medical_document(
    file_path: Path,
    mime_type: str,
    document_type: str = "other",
) -> Dict[str, Any]:
    raw_text, engine_used = extract_raw_text(file_path, mime_type)
    structured = parse_extracted_text(raw_text, document_type=document_type)
    structured = _optional_llm_refine(raw_text, structured)

    ocr_status = "COMPLETED" if raw_text.strip() else "NEEDS_VERIFICATION"
    if structured.get("uncertain_fields"):
        ocr_status = "NEEDS_VERIFICATION"

    return {
        "raw_ocr_text": raw_text,
        "ocr_engine_used": engine_used,
        "ocr_status": ocr_status,
        **structured,
    }
