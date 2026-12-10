#!/opt/anaconda3/bin/python3
"""
Phase O1 read-only scan and text extraction for IT3100 (OOP) source materials.

STRICTLY READ-ONLY on source directory:
  <REPO_ROOT>/Subjects/OOP IT3100

Outputs (all gitignored under .extracted/it3100/):
  - .extracted/it3100/text/<materialId>.txt   (PII-redacted page-delimited text)
  - .extracted/it3100/raw_scan.json           (full technical scan, zero raw PII)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import mimetypes
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
# Locate OOP IT3100 handling macOS NFD
DEFAULT_SOURCE_CANDIDATES = [
    Path.home() / "Documents/Web o\u0302n thi/Exam Web/Subjects/OOP IT3100",
    Path.home() / "Documents/Web \u00f4n thi/Exam Web/Subjects/OOP IT3100",
]

EXTRACT_ROOT = WORKSPACE_ROOT / ".extracted" / "it3100"
TEXT_DIR = EXTRACT_ROOT / "text"
RAW_SCAN_PATH = EXTRACT_ROOT / "raw_scan.json"

WORKERS_STATIC_LIMIT = 25 * 1024 * 1024  # 25 MiB

# PII & watermark regexes (matched against raw text, NEVER emitted raw)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")
LMS_URL_RE = re.compile(
    r"(?:https?://)?[A-Za-z0-9.\-:]*(?:lms\.hust\.edu\.vn|blearning\.hust\.edu\.vn|blearning\.soict\.hust\.edu\.vn|"
    r"study\.soict\.ai|soict\.daotao\.ai|daotao\.ai|bangoc\.bk|192\.168\.\d+\.\d+/moodle|forms\.office\.com|qlh\.hust\.edu\.vn)"
    r"[^\s<>\"')]*",
    re.I,
)
QUERY_TOKEN_RE = re.compile(r"(attempt=\d+|cmid=\d+|fbclid=[A-Za-z0-9_-]+|id=[A-Za-z0-9_-]{12,}|token=[A-Za-z0-9._-]+|sesskey=[A-Za-z0-9]+)", re.I)
FORM_GREETING_RE = re.compile(r"Hi,\s+[A-ZÀ-Ỹ][^\.\n]{1,35}\.\s+When you submit this form", re.I)
STUDOCU_DL_RE = re.compile(r"(?:Downloaded by\s+[^\n\r]{1,80}|messages\.downloaded_by)", re.I)
STUDOCU_ID_RE = re.compile(r"lOMoARcPSD\|\d+", re.I)
STUDOCU_GENERIC_RE = re.compile(r"\bstudocu\b", re.I)
SCRIBD_RE = re.compile(r"\bscribd\b", re.I)
CRED_RE = re.compile(
    r"\b(?:password|mật khẩu|api[_-]?key|secret[_-]?key|access[_-]?token|cookie|sessionid)\s*[:=]\s*['\"]?[^\s'\"]{6,}",
    re.I,
)
OPEN_LICENSE_RE = re.compile(
    r"\b(?:creative commons|CC\s*BY(?:-[A-Z]{2})?(?:\s*\d\.\d)?|MIT License|Apache License|GPLv?\d|BSD\s+\d-Clause|Public Domain|CC0)\b",
    re.I,
)
ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
HUST_EMAIL_STUDENT_RE = re.compile(r"@sis\.hust\.edu\.vn\b", re.I)
HUST_EMAIL_STAFF_RE = re.compile(r"@(?:soict\.)?hust\.edu\.vn\b", re.I)

# Institution detection markers
INSTITUTION_PATTERNS = {
    "HUST": re.compile(
        r"(?:ĐẠI HỌC BÁCH KHOA HÀ NỘI|TRƯỜNG ĐẠI HỌC BÁCH KHOA HÀ NỘI|HANOI UNIVERSITY OF SCIENCE AND TECHNOLOGY|"
        r"\bHUST\b|\bSoICT\b|TRƯỜNG CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG|VIỆN CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG|"
        r"\bIT3100\b|\bIT3100E\b|\bIT3103\b|blearning\.soict|lms\.hust\.edu\.vn|Bách khoa Hà Nội)",
        re.I,
    ),
    "UET_VNU": re.compile(
        r"(?:TRƯỜNG ĐẠI HỌC CÔNG NGHỆ|ĐHQGHN|ĐẠI HỌC QUỐC GIA HÀ NỘI|\bUET\b|INT2204|VNU-UET|University of Engineering and Technology)",
        re.I,
    ),
    "HCMUT_BKHCM": re.compile(
        r"(?:BÁCH KHOA TP\.?\s*HCM|ĐH BÁCH KHOA.*HCM|\bHCMUT\b|\bBKHCM\b|ĐẠI HỌC BÁCH KHOA.*THÀNH PHỐ HỒ CHÍ MINH|CO2003|CO2039)",
        re.I,
    ),
    "VNU_HCM": re.compile(
        r"(?:ĐẠI HỌC QUỐC GIA TP\.?\s*HCM|ĐHQG-?HCM|ĐẠI HỌC CÔNG NGHỆ THÔNG TIN.*HCM|\bUIT\b|ĐH KHOA HỌC TỰ NHIÊN.*HCM|IT002)",
        re.I,
    ),
    "PTIT": re.compile(r"(?:HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG|\bPTIT\b)", re.I),
    "FPT": re.compile(r"(?:ĐẠI HỌC FPT|\bFPT University\b|PRO192)", re.I),
}

VN_DIACRITIC_RE = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


def find_source_dir() -> Path:
    for p in DEFAULT_SOURCE_CANDIDATES:
        if p.is_dir():
            return p
    raise FileNotFoundError("Could not locate OOP IT3100 directory in authorized locations")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_mime(path: Path) -> str:
    with path.open("rb") as f:
        head = f.read(16)
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"PK\x03\x04"):
        ext = path.suffix.lower()
        if ext == ".docx":
            return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if ext == ".pptx":
            return "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        return "application/zip"
    guess, _ = mimetypes.guess_type(str(path))
    return guess or "application/octet-stream"


def is_likely_date(val: str) -> bool:
    if len(val) != 8 or not val.isdigit():
        return False
    mm = int(val[4:6])
    dd = int(val[6:8])
    return 1 <= mm <= 12 and 1 <= dd <= 31


def scan_and_redact_text(raw: str, page_num: int, flags: dict[str, list[int]]) -> str:
    """Detect PII/watermarks without recording raw values, and return redacted text for local cache."""
    text = raw

    # Emails
    for m in EMAIL_RE.finditer(text):
        em = m.group(0)
        # Skip Java/code-like false positives if any (rare)
        if HUST_EMAIL_STUDENT_RE.search(em):
            flags["student_email_hust_sis"].append(page_num)
        elif HUST_EMAIL_STAFF_RE.search(em):
            flags["lecturer_email_hust"].append(page_num)
        elif em.lower().endswith(("@example.com", "@domain.com", "@abc.com", "@xyz.com", "@test.com", "@gmail.com")) and any(
            tok in em.lower() for tok in ("example", "abc@", "test@", "user@", "a@b", "foo@", "bar@", "student@", "name@")
        ):
            flags["sample_code_email_benign"].append(page_num)
        else:
            flags["personal_or_other_email"].append(page_num)
    text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)

    # Studocu downloader / watermark
    if STUDOCU_DL_RE.search(text):
        flags["studocu_downloader_footer"].append(page_num)
        text = STUDOCU_DL_RE.sub("[REDACTED_STUDOCU_DOWNLOADER]", text)
    if STUDOCU_ID_RE.search(text):
        flags["studocu_watermark_id"].append(page_num)
        text = STUDOCU_ID_RE.sub("[REDACTED_STUDOCU_ID]", text)
    if STUDOCU_GENERIC_RE.search(text):
        flags["studocu_brand_mention"].append(page_num)
    if SCRIBD_RE.search(text):
        flags["scribd_brand_mention"].append(page_num)

    # Form greetings
    if FORM_GREETING_RE.search(text):
        flags["form_user_greeting_name"].append(page_num)
        text = FORM_GREETING_RE.sub("Hi, [REDACTED_USER]. When you submit this form", text)

    # LMS / internal URLs
    for m in LMS_URL_RE.finditer(text):
        url = m.group(0)
        if QUERY_TOKEN_RE.search(url):
            flags["lms_url_with_attempt_or_token"].append(page_num)
        else:
            flags["internal_lms_or_mooc_url"].append(page_num)
    text = LMS_URL_RE.sub("[REDACTED_LMS_URL]", text)

    if QUERY_TOKEN_RE.search(text):
        flags["url_query_token"].append(page_num)
        text = QUERY_TOKEN_RE.sub("[REDACTED_QUERY_TOKEN]", text)

    # Phones (skip inside hex or obvious Java code numbers)
    def phone_repl(m: re.Match[str]) -> str:
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (e < len(text) and text[e].lower() in "0123456789abcdef"):
            return m.group(0)
        digits = re.sub(r"\D", "", m.group(0))
        if digits.startswith("84"):
            digits = "0" + digits[2:]
        if len(digits) == 10:
            # Check obvious dummy phone numbers in Java examples like 0912345678, 0987654321, 0900000000
            if digits in {"0912345678", "0987654321", "0123456789", "0900000000", "0999999999", "0988888888", "0901234567"}:
                flags["sample_phone_benign"].append(page_num)
                return m.group(0)
            flags["vn_mobile_phone"].append(page_num)
            return "[REDACTED_PHONE]"
        return m.group(0)

    text = PHONE_RE.sub(phone_repl, text)

    # 8-digit MSSV (skip YYYYMMDD dates and hex)
    def mssv_repl(m: re.Match[str]) -> str:
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (e < len(text) and text[e].lower() in "0123456789abcdef"):
            return m.group(0)
        val = m.group(1)
        if is_likely_date(val):
            return m.group(0)
        # Skip academic year ranges like 20212022, 20222023, 20232024, 20242025
        y1, y2 = int(val[:4]), int(val[4:])
        if y2 == y1 + 1:
            return m.group(0)
        # Skip dummy like 20200001 / 20190001? Still flag for review!
        flags["student_id_mssv_8digit"].append(page_num)
        return "[REDACTED_MSSV]"

    text = MSSV_RE.sub(mssv_repl, text)

    if CRED_RE.search(text):
        flags["possible_credential_pattern"].append(page_num)

    return text


def detect_language(text: str) -> str:
    clean = re.sub(r"\[REDACTED_[A-Z_]+\]", "", text)
    letters = re.findall(r"[A-Za-zÀ-ỹ]", clean)
    if len(letters) < 30:
        return "unknown"
    vn = len(VN_DIACRITIC_RE.findall(clean))
    ratio = vn / max(len(letters), 1)
    if ratio >= 0.04:
        # Check if mixed Vietnamese + English code/terms
        en_words = len(re.findall(r"\b(?:public|private|protected|class|interface|extends|implements|void|return|static|final|new|null|override|abstract|Exception|String|System)\b", clean))
        if en_words >= 15:
            return "vi+en"
        return "vi"
    return "en"


def shingles(text: str, k: int = 5) -> set[str]:
    clean = unicodedata.normalize("NFC", text).lower()
    clean = re.sub(r"\[redacted_[a-z_]+\]", " ", clean)
    words = re.findall(r"[a-z0-9à-ỹ]+", clean)
    if len(words) < k:
        return set(words)
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


def main() -> int:
    src_root = find_source_dir()
    TEXT_DIR.mkdir(parents=True, exist_ok=True)

    # Collect all non-junk files in deterministic order: Slide/, exams/HUST/, exams/OtherSchool/, then any others
    raw_files: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(src_root):
        dirnames.sort()
        for fn in sorted(filenames):
            if fn in (".DS_Store", "Thumbs.db") or fn.startswith("._"):
                continue
            full = Path(dirpath) / fn
            rel_native = str(full.relative_to(src_root))
            rel_nfc = unicodedata.normalize("NFC", rel_native)
            raw_files.append((rel_nfc, full))

    def sort_key(item: tuple[str, Path]) -> tuple[int, str]:
        rel = item[0]
        if rel.startswith("Slide/"):
            return (0, rel.lower())
        if rel.startswith("exams/HUST/"):
            return (1, rel.lower())
        if rel.startswith("exams/OtherSchool/"):
            return (2, rel.lower())
        return (3, rel.lower())

    raw_files.sort(key=sort_key)

    records: list[dict[str, Any]] = []
    sha_groups: dict[str, list[str]] = defaultdict(list)
    doc_shingles: dict[str, set[str]] = {}
    page_hashes: dict[str, list[tuple[str, int]]] = defaultdict(list)

    for idx, (rel_nfc, full_path) in enumerate(raw_files, start=1):
        mid = f"it3100-mat-{idx:03d}"
        rel_native = str(full_path.relative_to(src_root))
        is_nfd_path = rel_native != rel_nfc
        size_bytes = full_path.stat().st_size
        sha = sha256_file(full_path)
        sha_groups[sha].append(mid)
        mime = detect_mime(full_path)
        ext = full_path.suffix.lower().lstrip(".")

        rec: dict[str, Any] = {
            "materialId": mid,
            "subjectId": "it3100",
            "originalFilename": unicodedata.normalize("NFC", full_path.name),
            "relativePath": f"OOP IT3100/{rel_nfc}",
            "subFolder": rel_nfc.rsplit("/", 1)[0] if "/" in rel_nfc else "",
            "isNfdPath": is_nfd_path,
            "extension": ext,
            "mimeType": mime,
            "sizeBytes": size_bytes,
            "sizeMiB": round(size_bytes / (1024 * 1024), 2),
            "exceeds25MiB": size_bytes > WORKERS_STATIC_LIMIT,
            "sha256": sha,
            "corrupt": False,
            "encrypted": False,
            "repaired": False,
            "pageCount": None,
            "textLayerStatus": "NON_PDF",
            "totalChars": 0,
            "zeroTextPages": [],
            "lowTextPages": [],
            "imageOnlyPages": [],
            "vectorOnlyPages": [],
            "pagesWithImages": 0,
            "totalEmbeddedImages": 0,
            "pdfMetadata": {},
            "hasEmbeddedFiles": False,
            "hasFormWidgets": False,
            "annotationCount": 0,
            "piiFlags": {},
            "openLicenseHits": [],
            "institutionHits": {},
            "language": "unknown",
            "firstPageSample": "",
            "extractedTextPath": None,
            "imageDimensions": None,
            "exifKeys": [],
            "zeroWidthCharCount": 0,
        }

        if mime == "application/pdf":
            try:
                doc = fitz.open(full_path)
                rec["encrypted"] = bool(doc.is_encrypted)
                rec["repaired"] = bool(doc.is_repaired)
                rec["pageCount"] = doc.page_count
                meta = doc.metadata or {}
                # Sanitize metadata before storing
                meta_clean: dict[str, str] = {}
                flags: dict[str, list[int]] = defaultdict(list)
                for mk, mv in meta.items():
                    if not mv:
                        continue
                    sval = str(mv)
                    if EMAIL_RE.search(sval):
                        flags["metadata_email"].append(0)
                        sval = EMAIL_RE.sub("[REDACTED_EMAIL]", sval)
                    if MSSV_RE.search(sval):
                        flags["metadata_mssv"].append(0)
                        sval = MSSV_RE.sub("[REDACTED_MSSV]", sval)
                    if mk.lower() == "author" and sval.strip():
                        # Keep author only if generic/institutional, otherwise redact
                        low = sval.lower()
                        if any(k in low for k in ("soict", "hust", "microsoft", "adobe", "latex", "tex")):
                            meta_clean[mk] = sval[:120]
                        else:
                            meta_clean[mk] = "[AUTHOR_PRESENT_REDACTED]"
                            flags["metadata_author_present"].append(0)
                    else:
                        meta_clean[mk] = sval[:160]
                rec["pdfMetadata"] = meta_clean
                rec["hasEmbeddedFiles"] = doc.embfile_count() > 0

                all_pages_redacted: list[str] = []
                total_chars = 0
                zero_pages: list[int] = []
                low_pages: list[int] = []
                img_only_pages: list[int] = []
                vec_only_pages: list[int] = []
                pages_with_imgs = 0
                total_imgs = 0
                annot_count = 0
                has_widgets = False
                open_lic_hits: list[dict[str, Any]] = []
                inst_counter: Counter[str] = Counter()
                zw_count = 0

                for pno in range(doc.page_count):
                    page = doc.load_page(pno)
                    pnum = pno + 1
                    raw_txt = page.get_text("text") or ""
                    zw_count += len(ZW_RE.findall(raw_txt))
                    cleaned_raw = ZW_RE.sub("", raw_txt)

                    imgs = page.get_images(full=False)
                    n_imgs = len(imgs)
                    if n_imgs > 0:
                        pages_with_imgs += 1
                        total_imgs += n_imgs

                    drawings = page.get_drawings()
                    n_draw = len(drawings)

                    annots = list(page.annots() or [])
                    annot_count += len(annots)
                    widgets = list(page.widgets() or [])
                    if widgets:
                        has_widgets = True

                    # Check links/URIs on page annotations for LMS/Studocu URLs
                    for lnk in page.get_links() or []:
                        uri = lnk.get("uri") or ""
                        if uri:
                            if LMS_URL_RE.search(uri):
                                if QUERY_TOKEN_RE.search(uri):
                                    flags["lms_url_with_attempt_or_token"].append(pnum)
                                else:
                                    flags["internal_lms_or_mooc_url"].append(pnum)
                            if STUDOCU_GENERIC_RE.search(uri):
                                flags["studocu_link_annotation"].append(pnum)

                    redacted_txt = scan_and_redact_text(cleaned_raw, pnum, flags)

                    # Measure non-watermark meaningful chars
                    meaningful = re.sub(r"\[REDACTED_[A-Z_]+\]", "", redacted_txt)
                    meaningful = re.sub(r"(?:Downloaded by|Studocu|Scan to open on Studocu|Studocu is not sponsored or endorsed by any college or university)", "", meaningful, flags=re.I)
                    meaningful_stripped = re.sub(r"\s+", "", meaningful)
                    n_chars = len(meaningful_stripped)
                    total_chars += n_chars

                    if n_chars == 0:
                        zero_pages.append(pnum)
                        if n_imgs > 0:
                            img_only_pages.append(pnum)
                        elif n_draw >= 20:
                            vec_only_pages.append(pnum)
                    elif n_chars < 40:
                        low_pages.append(pnum)
                        if n_imgs > 0:
                            img_only_pages.append(pnum)

                    for m in OPEN_LICENSE_RE.finditer(cleaned_raw):
                        open_lic_hits.append({"page": pnum, "match": m.group(0)})

                    for inst, pat in INSTITUTION_PATTERNS.items():
                        hits = pat.findall(cleaned_raw)
                        if hits:
                            inst_counter[inst] += len(hits)

                    if n_chars >= 80:
                        norm_p = re.sub(r"\s+", " ", unicodedata.normalize("NFC", meaningful).lower()).strip()
                        ph = hashlib.sha256(norm_p.encode("utf-8")).hexdigest()[:16]
                        page_hashes[ph].append((mid, pnum))

                    all_pages_redacted.append(f"=== PAGE {pnum} ===\n{redacted_txt.strip()}\n")

                doc.close()

                full_redacted = "\n".join(all_pages_redacted)
                txt_out = TEXT_DIR / f"{mid}.txt"
                txt_out.write_text(full_redacted, encoding="utf-8")

                # Classify textLayerStatus
                pc = rec["pageCount"] or 0
                ocr_needed_pages = sorted(set(img_only_pages) | set(vec_only_pages))
                if pc == 0:
                    tls = "SCANNED_IMAGE_ONLY"
                elif len(ocr_needed_pages) == pc or (len(zero_pages) + len(low_pages) == pc and total_chars < pc * 35):
                    tls = "SCANNED_IMAGE_ONLY"
                elif len(ocr_needed_pages) > 0 or len(zero_pages) > max(1, int(pc * 0.1)):
                    tls = "PARTIAL_TEXT"
                else:
                    tls = "FULL_TEXT"

                rec["textLayerStatus"] = tls
                rec["totalChars"] = total_chars
                rec["zeroTextPages"] = zero_pages
                rec["lowTextPages"] = low_pages
                rec["imageOnlyPages"] = sorted(set(img_only_pages))
                rec["vectorOnlyPages"] = sorted(set(vec_only_pages))
                rec["pagesWithImages"] = pages_with_imgs
                rec["totalEmbeddedImages"] = total_imgs
                rec["hasFormWidgets"] = has_widgets
                rec["annotationCount"] = annot_count
                rec["zeroWidthCharCount"] = zw_count
                rec["openLicenseHits"] = open_lic_hits[:20]
                rec["institutionHits"] = dict(inst_counter)
                rec["language"] = detect_language(full_redacted)
                rec["extractedTextPath"] = str(txt_out.relative_to(WORKSPACE_ROOT))
                # First page sample (redacted)
                first_sample = all_pages_redacted[0] if all_pages_redacted else ""
                rec["firstPageSample"] = re.sub(r"\s+", " ", first_sample)[:450]
                rec["piiFlags"] = {
                    k: {"count": len(v), "pages": sorted(set(v))[:25]}
                    for k, v in sorted(flags.items())
                }

                if total_chars >= 150:
                    doc_shingles[mid] = shingles(full_redacted, k=5)

            except Exception as exc:
                rec["corrupt"] = True
                rec["error"] = str(exc)

        elif mime.startswith("image/"):
            rec["pageCount"] = 1
            rec["textLayerStatus"] = "NON_PDF"
            rec["imageOnlyPages"] = [1]
            rec["pagesWithImages"] = 1
            rec["totalEmbeddedImages"] = 1
            try:
                with Image.open(full_path) as im:
                    rec["imageDimensions"] = {"width": im.width, "height": im.height, "format": im.format, "mode": im.mode}
                    exif = im.getexif()
                    if exif:
                        rec["exifKeys"] = [str(k) for k in exif.keys()][:30]
            except Exception as exc:
                rec["corrupt"] = True
                rec["error"] = str(exc)

        records.append(rec)

    # Exact duplicate groups
    exact_dups = [
        {"sha256": sha, "canonicalId": mids[0], "memberIds": mids}
        for sha, mids in sha_groups.items()
        if len(mids) > 1
    ]

    # Pairwise shingle Jaccard similarity for near-duplicates
    near_dups: list[dict[str, Any]] = []
    mids_with_sh = sorted(doc_shingles.keys())
    for i in range(len(mids_with_sh)):
        a = mids_with_sh[i]
        sa = doc_shingles[a]
        if len(sa) < 20:
            continue
        for j in range(i + 1, len(mids_with_sh)):
            b = mids_with_sh[j]
            sb = doc_shingles[b]
            if len(sb) < 20:
                continue
            inter = len(sa & sb)
            if inter == 0:
                continue
            union = len(sa | sb)
            jacc = inter / union
            contain_a_in_b = inter / len(sa)
            contain_b_in_a = inter / len(sb)
            if jacc >= 0.15 or max(contain_a_in_b, contain_b_in_a) >= 0.35:
                near_dups.append({
                    "idA": a,
                    "idB": b,
                    "jaccard": round(jacc, 4),
                    "containmentAinB": round(contain_a_in_b, 4),
                    "containmentBinA": round(contain_b_in_a, 4),
                    "sharedShingles": inter,
                })

    # Shared exact-text pages across different materials
    cross_doc_page_dups: dict[tuple[str, str], int] = Counter()
    for ph, hits in page_hashes.items():
        docs = sorted({m for m, _ in hits})
        if len(docs) > 1:
            for i in range(len(docs)):
                for j in range(i + 1, len(docs)):
                    cross_doc_page_dups[(docs[i], docs[j])] += 1

    output = {
        "generatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sourceRootName": "OOP IT3100",
        "totalFiles": len(records),
        "exactDuplicateGroups": exact_dups,
        "nearDuplicatePairs": sorted(near_dups, key=lambda x: -max(x["jaccard"], x["containmentAinB"], x["containmentBinA"])),
        "crossDocIdenticalPagePairs": [
            {"idA": a, "idB": b, "identicalPages": c}
            for (a, b), c in cross_doc_page_dups.most_common()
        ],
        "files": records,
    }
    RAW_SCAN_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    # Print concise summary
    print(f"Scanned {len(records)} files -> {RAW_SCAN_PATH}")
    tls_counts = Counter(r["textLayerStatus"] for r in records)
    print("textLayerStatus:", dict(tls_counts))
    print("exceeds25MiB:", [f"{r['materialId']} ({r['originalFilename']}, {r['sizeMiB']} MiB)" for r in records if r["exceeds25MiB"]])
    print("exactDuplicateGroups:", exact_dups)
    print("nearDuplicatePairs:", len(near_dups))
    for p in output["nearDuplicatePairs"][:15]:
        print("  NDUP:", p)
    print("crossDocIdenticalPagePairs:", output["crossDocIdenticalPagePairs"][:15])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
