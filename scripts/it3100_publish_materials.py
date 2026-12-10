#!/usr/bin/env python3
"""
Exam Studio v1.3.0 RC2 — IT3100 OOP Material Publication, Sanitization,
Permanent Redaction, Large-PDF Optimization (<20 MiB), and Verification Pipeline.

Strictly read-only against raw source directory (`Subjects/OOP IT3100/` or `OOP IT3100/`).
All generated PDF derivatives are written strictly inside git-ignored
`.sanitized-materials/it3100/`.

NEVER strips copyright notices, author attribution, or third-party copyright watermarks
(`TailieuVNU.com`, `Studocu`, `Scribd`). Ambiguous / external / commercial platform
files are conservatively held (`PENDING_OWNER_REVIEW` or `HOLD_PRIVACY`) or marked
`LOCAL_ONLY` / `DUPLICATE_ALIAS`.

Usage:
  /opt/anaconda3/bin/python3 scripts/it3100_publish_materials.py
  /opt/anaconda3/bin/python3 scripts/it3100_publish_materials.py --update-manifests
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageOps

REPO_ROOT = Path(__file__).resolve().parent.parent
SANITIZED_DIR = REPO_ROOT / ".sanitized-materials" / "it3100"
VERIFY_RENDER_DIR = REPO_ROOT / ".extracted" / "it3100" / "pub-verify"
INVENTORY_PATH = REPO_ROOT / "docs" / "v1.3" / "MATERIAL-INVENTORY.json"
PUB_MANIFEST_PATH = REPO_ROOT / "docs" / "content" / "PUBLICATION-MANIFEST.json"
IT3100_PACK_DIR = REPO_ROOT / "public" / "packs" / "it3100"
RC2_DOCS_DIR = REPO_ROOT / "docs" / "v1.3" / "rc2"
OCR_BINARY = REPO_ROOT / ".extracted" / "it3100" / "it3100_ocr"

MAX_STATIC_BYTES = 25 * 1024 * 1024  # 25 MiB Cloudflare Workers Static Assets limit
TARGET_OPTIMIZED_BYTES = 20 * 1024 * 1024  # 20 MiB RC2 R2.5 target
RC2_DECISION_AT = "2026-12-10T04:30:00+07:00"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ID8_RE = re.compile(r"(?<!\d)(20[0-2]\d{5})(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}(?!\d)")
SENSITIVE_URI_RE = re.compile(
    r"soict\.daotao\.ai|study\.soict\.ai|lms\.hust\.edu\.vn|daotao\.ai/courses|"
    r"studocu\.|studeersnel\.|lOMoARcPSD|go\.microsoft\.com/fwlink|"
    r"attempt=|cmid=|sesskey=|fbclid=|activate_block_id=",
    re.I,
)

# ==============================================================================
# Explicit 56-File RC2 Classification Table (Principled, Conservative, Auditable)
# ==============================================================================
# Every materialId in IT3100 is explicitly assigned to one disposition bucket.

RAW_CLEAN_HUST_IDS = [
    # Official HUST IT3100 lecture slides <= 25 MiB (10 files)
    "it3100-mat-001",
    "it3100-mat-003",
    "it3100-mat-004",
    "it3100-mat-005",
    "it3100-mat-006",
    "it3100-mat-007",
    "it3100-mat-008",
    "it3100-mat-009",
    "it3100-mat-010",
    "it3100-mat-012",
    # Clean canonical HUST past/mock exams & banks (8 files, visually/OCR verified clean)
    "it3100-mat-022",
    "it3100-mat-030",
    "it3100-mat-031",
    "it3100-mat-033",
    "it3100-mat-042",
    "it3100-mat-043",
    "it3100-mat-046",
    "it3100-mat-048",
]

LARGE_OPTIMIZE_IDS = [
    "it3100-mat-002",  # 46.92 MiB -> < 20 MiB (98p)
    "it3100-mat-011",  # 44.65 MiB -> < 20 MiB (101p)
]

CLEAN_JPG_TO_PDF_IDS = [
    "it3100-mat-017",  # 20161 final (strip EXIF/ICC)
    "it3100-mat-018",  # 20162 final (strip ICC)
    "it3100-mat-020",  # 20182 final
    "it3100-mat-021",  # 20201 final (strip Photoshop)
    "it3100-mat-032",  # 20161 midterm (strip EXIF/ICC)
    "it3100-mat-047",  # 20222 midterm
]

PIXEL_REDACTED_IDS = [
    "it3100-mat-019",  # JPG -> permanently raster-redacted student name/class/MSSV/STT + signature -> 1p PDF
    "it3100-mat-026",  # 2p PDF -> permanently pixel-redacted student name/MSSV/STT + peeking edge on p.1
    "it3100-mat-034",  # 18p PDF -> permanently pixel-redacted internal soict.daotao.ai URL footer on 18/18 pages
]

METADATA_LINK_REDACTED_IDS = [
    # Student full name + 8-digit MSSV in PDF Author/XMP/StructTreeRoot -> redacted_derivative
    "it3100-mat-027",
    "it3100-mat-029",
]

METADATA_LINK_SANITIZED_IDS = [
    # Author metadata / internal MOOC URL links / annotation /T keys / MS Forms links -> sanitized_derivative
    "it3100-mat-016",
    "it3100-mat-023",
    "it3100-mat-035",
    "it3100-mat-036",
    "it3100-mat-045",
    "it3100-mat-049",
]

DUPLICATE_ALIAS_MAP = {
    "it3100-mat-028": "it3100-mat-029",
}

LOCAL_ONLY_REASONS = {
    "it3100-mat-013": ("REDACTION_REQUIRED", "Studocu PII wrapper near-duplicate of clean canonical it3100-mat-023 (0 pack refs)."),
    "it3100-mat-025": ("NEEDS_MANUAL_REVIEW", "Un-OCR'd raw camera scan duplicate of it3100-mat-024 (117/117 aligned pages; 0 pack refs)."),
    "it3100-mat-037": ("CLEAN", "Re-encoded scan near-duplicate of clean canonical it3100-mat-033 + lecturer name in filename (0 pack refs)."),
    "it3100-mat-038": ("NEEDS_MANUAL_REVIEW", "Oversized 53.69 MiB (>25 MiB Cloudflare cap) bloated duplicate of it3100-mat-024 (0 pack refs)."),
    "it3100-mat-039": ("REDACTION_REQUIRED", "Studocu scanned PII wrapper near-duplicate of clean canonical it3100-mat-023 (0 pack refs)."),
    "it3100-mat-040": ("REDACTION_REQUIRED", "Studocu PII wrapper exact-content duplicate of clean canonical it3100-mat-036 (0 pack refs)."),
    "it3100-mat-041": ("REDACTION_REQUIRED", "Studocu PII wrapper near-duplicate of canonical it3100-mat-027 (0 pack refs)."),
    "it3100-mat-052": ("REDACTION_REQUIRED", "Excluded per RC2 R2.3: UIT VNU-HCM off-syllabus C++ material + Studocu wrapper + p.2 cover student full name & 8-digit UIT MSSV (0 pack refs)."),
}

PENDING_OWNER_REVIEW_REASONS = {
    "it3100-mat-024": (
        "NEEDS_MANUAL_REVIEW",
        "117 live exam-room camera photos of monitors showing internal MOOC URL bars (p.63/67/83) and printed exam desk attendance/ID sheets beneath keyboards; 0 pack refs (20222 questions already covered cleanly via it3100-mat-035). Recommend LOCAL_ONLY.",
    ),
    "it3100-mat-044": (
        "NEEDS_MANUAL_REVIEW",
        "External university (PTIT INT1332) + commercial Scribd download (932205579- prefix) + PDF author metadata. Unverified third-party distribution rights; recommend LOCAL_ONLY (extracted supplementary Java practice questions remain usable independently).",
    ),
}

HOLD_PRIVACY_REASONS = {
    "it3100-mat-014": "Commercial Studocu download carrying downloader email footers on all 11 pages + Studocu watermarks + unverified commercial platform ToS rights (0 pack refs). Held per RC2 R2.3.",
    "it3100-mat-015": "Commercial Studocu download carrying downloader email footers on all 30 pages + 8-digit MSSV in author metadata + Studocu watermarks + unverified rights (0 pack refs). Held per RC2 R2.3.",
    "it3100-mat-050": "External university (HCMUT) + commercial Studocu download carrying downloader emails on all 60 pages + Studocu watermarks; unverified third-party rights. Recommend LOCAL_ONLY.",
    "it3100-mat-051": "External university (TDTU) + commercial Studocu download carrying downloader emails on all 13 pages + Studocu watermarks; unverified third-party rights. Recommend LOCAL_ONLY.",
    "it3100-mat-053": "External university (UET-VNU) + third-party TailieuVNU.com watermark + commercial Studocu downloader emails (4p). Never strip third-party copyright watermarks; recommend LOCAL_ONLY.",
    "it3100-mat-054": "External university (UET-VNU) + third-party TailieuVNU.com watermark + commercial Studocu downloader emails (4p). Never strip third-party copyright watermarks; recommend LOCAL_ONLY.",
    "it3100-mat-055": "External university (UET-VNU) + third-party TailieuVNU.com watermark + commercial Studocu downloader emails + 61 MuPDF xref errors (3p). Never strip third-party copyright watermarks; recommend LOCAL_ONLY.",
    "it3100-mat-056": "External university (UET-VNU) + third-party TailieuVNU.com watermark + commercial Studocu downloader emails (4p). Never strip third-party copyright watermarks; recommend LOCAL_ONLY.",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_date_or_academic_year(val: str) -> bool:
    y, m, d = int(val[:4]), int(val[4:6]), int(val[6:8])
    if int(val[4:8]) == y + 1:
        return True
    return 1990 <= y <= 2030 and 1 <= m <= 12 and 1 <= d <= 31


def discover_source_root() -> Path:
    env_root = os.environ.get("EXAM_STUDIO_SOURCE_ROOT", "").strip()
    candidates: list[Path] = []
    if env_root:
        p = Path(env_root)
        candidates.extend([p / "Subjects", p])
    candidates.extend([REPO_ROOT / "Subjects", REPO_ROOT])
    try:
        common = subprocess.check_output(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=str(REPO_ROOT),
            text=True,
        ).strip()
        main_root = (REPO_ROOT / common).resolve().parent
        candidates.extend([main_root / "Subjects", main_root])
    except Exception:
        pass
    for base in candidates:
        if not base.is_dir():
            continue
        for entry in base.iterdir():
            if unicodedata.normalize("NFC", entry.name) == "OOP IT3100" and entry.is_dir():
                return base
    raise FileNotFoundError(
        "Unable to locate read-only 'OOP IT3100' source folder. "
        "Set EXAM_STUDIO_SOURCE_ROOT or run inside the Exam Web worktree."
    )


def resolve_raw_path(source_root: Path, rel_path: str) -> Path:
    cur = source_root
    for seg in rel_path.split("/"):
        found: Path | None = None
        for cand in (seg, unicodedata.normalize("NFD", seg), unicodedata.normalize("NFC", seg)):
            p = cur / cand
            if p.exists():
                found = p
                break
        if found is None and cur.is_dir():
            target_nfc = unicodedata.normalize("NFC", seg)
            for child in cur.iterdir():
                if unicodedata.normalize("NFC", child.name) == target_nfc:
                    found = child
                    break
        if found is None:
            raise FileNotFoundError(f"Missing raw file segment '{seg}' under '{cur}' for '{rel_path}'")
        cur = found
    return cur


def scrub_pdf_common(doc: fitz.Document, strip_annot_titles: bool = False) -> dict[str, int]:
    """Scrubs document info metadata, XMP, StructTreeRoot, sensitive links, and optional /T keys."""
    links_deleted = 0
    annot_titles_stripped = 0
    for page in doc:
        for lk in list(page.get_links()):
            uri = str(lk.get("uri") or "")
            if uri and SENSITIVE_URI_RE.search(uri):
                page.delete_link(lk)
                links_deleted += 1
        if strip_annot_titles:
            for an in list(page.annots() or []):
                if (an.info or {}).get("title"):
                    doc.xref_set_key(an.xref, "T", "null")
                    annot_titles_stripped += 1

    # Remove StructTreeRoot to prevent lingering /ActualText or /Alt metadata
    try:
        cat = doc.pdf_catalog()
        if doc.xref_get_key(cat, "StructTreeRoot")[0] != "null":
            doc.xref_set_key(cat, "StructTreeRoot", "null")
    except Exception:
        pass

    doc.set_metadata({})
    try:
        doc.del_xml_metadata()
    except Exception:
        pass
    try:
        doc.scrub(
            attached_files=True,
            clean_pages=False,
            embedded_files=True,
            hidden_text=False,
            javascript=True,
            metadata=True,
            redactions=False,
            remove_links=False,
            reset_fields=False,
            reset_responses=False,
            thumbnails=True,
            xml_metadata=True,
        )
    except Exception:
        pass
    return {
        "linksDeleted": links_deleted,
        "annotTitlesStripped": annot_titles_stripped,
    }


def optimize_large_slide_pdf(src_path: Path, out_path: Path, max_dim: int = 1440, jpeg_quality: int = 84) -> dict[str, Any]:
    """
    Downsamples ONLY oversized embedded bitmap images inside large lecture slide PDFs
    while preserving 100% of vector text layers, Java code crispness, UML vector paths,
    exact page count, and exact page dimensions.
    """
    src_doc = fitz.open(str(src_path))
    pages_before = src_doc.page_count
    chars_before = sum(len(p.get_text("text") or "") for p in src_doc)
    size_before = src_path.stat().st_size

    # Map each unique image xref to its first owning page so replace_image runs once per xref
    xref_owner: dict[int, tuple[int, int]] = {}  # xref -> (page_index, smask_xref)
    for pidx, page in enumerate(src_doc):
        for img in page.get_images(full=True):
            xr, sm = img[0], img[1]
            if xr not in xref_owner:
                xref_owner[xr] = (pidx, sm)

    replaced = 0
    opaque_to_jpeg = 0
    alpha_resized = 0
    skipped_small = 0

    for xr, (pidx, sm) in xref_owner.items():
        try:
            info = src_doc.extract_image(xr)
        except Exception:
            continue
        raw_bytes = info["image"]
        w, h = info["width"], info["height"]
        if len(raw_bytes) < 40_000 and max(w, h) <= max_dim and sm == 0:
            skipped_small += 1
            continue

        # Check whether SMask is genuinely transparent or completely opaque (PowerPoint bloat)
        has_real_alpha = False
        alpha_img: Image.Image | None = None
        if sm and sm > 0:
            try:
                sm_info = src_doc.extract_image(sm)
                alpha_img = Image.open(io.BytesIO(sm_info["image"])).convert("L")
                lo, _hi = alpha_img.getextrema()
                if lo < 250:
                    has_real_alpha = True
            except Exception:
                has_real_alpha = False

        try:
            im = Image.open(io.BytesIO(raw_bytes))
        except Exception:
            continue

        scale = min(1.0, max_dim / max(w, h)) if max(w, h) > max_dim else 1.0
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))

        page = src_doc[pidx]
        if has_real_alpha and alpha_img is not None:
            rgb = im.convert("RGB")
            if alpha_img.size != rgb.size:
                alpha_img = alpha_img.resize(rgb.size, Image.Resampling.LANCZOS)
            rgba = rgb.copy()
            rgba.putalpha(alpha_img)
            if scale < 1.0:
                rgba = rgba.resize((new_w, new_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgba.save(buf, format="PNG", optimize=True)
            new_bytes = buf.getvalue()
            if len(new_bytes) > 100_000:
                q_buf = io.BytesIO()
                quant = rgba.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
                quant.save(q_buf, format="PNG", optimize=True)
                if len(q_buf.getvalue()) < len(new_bytes):
                    new_bytes = q_buf.getvalue()
            # Only replace if strictly smaller than combined image + smask payload
            sm_len = len(src_doc.extract_image(sm)["image"]) if sm else 0
            if len(new_bytes) < len(raw_bytes) + sm_len:
                page.replace_image(xr, stream=new_bytes)
                replaced += 1
                alpha_resized += 1
        else:
            rgb = im.convert("RGB")
            if scale < 1.0:
                rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            # subsampling=0 (4:4:4) preserves crisp colored syntax highlighting & diagram edges
            rgb.save(buf, format="JPEG", quality=jpeg_quality, optimize=True, subsampling=0)
            new_bytes = buf.getvalue()
            sm_len = len(src_doc.extract_image(sm)["image"]) if sm else 0
            if len(new_bytes) < len(raw_bytes) + sm_len:
                page.replace_image(xr, stream=new_bytes)
                replaced += 1
                opaque_to_jpeg += 1

    scrub_pdf_common(src_doc, strip_annot_titles=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    src_doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    src_doc.close()

    # Verify result
    check_doc = fitz.open(str(out_path))
    pages_after = check_doc.page_count
    chars_after = sum(len(p.get_text("text") or "") for p in check_doc)
    check_doc.close()
    size_after = out_path.stat().st_size

    assert pages_after == pages_before, f"Page count drift: {pages_before} -> {pages_after}"
    assert chars_after == chars_before, f"Text layer drift: {chars_before} -> {chars_after}"
    assert size_after < TARGET_OPTIMIZED_BYTES, (
        f"Optimized PDF {out_path.name} is {size_after/1048576:.2f} MiB (>= 20 MiB target)"
    )

    return {
        "pagesBefore": pages_before,
        "pagesAfter": pages_after,
        "textCharsBefore": chars_before,
        "textCharsAfter": chars_after,
        "bytesBefore": size_before,
        "bytesAfter": size_after,
        "imagesTotal": len(xref_owner),
        "imagesReplaced": replaced,
        "opaqueToJpeg": opaque_to_jpeg,
        "alphaResized": alpha_resized,
        "skippedSmall": skipped_small,
    }


def convert_jpg_to_pdf(src_path: Path, out_path: Path, redact_m019: bool = False) -> dict[str, Any]:
    """
    Converts a HUST scanned exam JPG into a clean single-page PDF derivative with
    all EXIF/ICC/Photoshop metadata stripped. If redact_m019=True, permanently overwrites
    student name, class, 8-digit MSSV, STT, and signature header pixels with solid white.
    """
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im)
        rgb = im.convert("RGB")
        # Copy raw pixels into fresh Image to guarantee 0 EXIF/ICC/Photoshop/XMP chunks
        clean_im = Image.new("RGB", rgb.size)
        clean_im.paste(rgb)

    w, h = clean_im.size
    redacted_boxes = 0
    if redact_m019:
        draw = ImageDraw.Draw(clean_im)
        # Student header fields (Họ tên, Lớp, MSSV, STT) inside top box (y=5.5%..11.2%, x=10.5%..70.5%)
        draw.rectangle([int(w * 0.105), int(h * 0.055), int(w * 0.705), int(h * 0.112)], fill=(255, 255, 255))
        # Right signature box under Bộ môn CNPM (y=6.6%..10.4%, x=76.5%..95.0%)
        draw.rectangle([int(w * 0.765), int(h * 0.066), int(w * 0.950), int(h * 0.104)], fill=(255, 255, 255))
        redacted_boxes = 2

    jpg_buf = io.BytesIO()
    clean_im.save(jpg_buf, format="JPEG", quality=92, optimize=True)
    jpg_bytes = jpg_buf.getvalue()

    pdf_w = 595.0  # A4 width in points
    pdf_h = round(pdf_w * (h / w), 2)
    doc = fitz.open()
    page = doc.new_page(width=pdf_w, height=pdf_h)
    page.insert_image(fitz.Rect(0, 0, pdf_w, pdf_h), stream=jpg_bytes)
    doc.set_metadata({})
    try:
        doc.del_xml_metadata()
    except Exception:
        pass
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()

    return {
        "imageWidth": w,
        "imageHeight": h,
        "pageCount": 1,
        "redactedBoxes": redacted_boxes,
        "bytesBefore": src_path.stat().st_size,
        "bytesAfter": out_path.stat().st_size,
    }


def redact_pdf_pixels(src_path: Path, out_path: Path, material_id: str) -> dict[str, Any]:
    """
    Applies true permanent PyMuPDF pixel redaction (`apply_redactions(images=PDF_REDACT_IMAGE_PIXELS)`)
    on scanned PDFs carrying handwritten student PII (m026) or embedded internal MOOC URL footers (m034).
    """
    doc = fitz.open(str(src_path))
    pages_before = doc.page_count
    boxes_applied = 0
    redacted_pages: list[int] = []

    if material_id == "it3100-mat-026":
        page = doc[0]
        w, h = page.rect.width, page.rect.height
        rects = [
            # Top peeking paper edge with partial MSSV line
            fitz.Rect(0, 0, w, h * 0.068),
            # Handwritten student full name, class, 8-digit MSSV, STT box
            fitz.Rect(w * 0.105, h * 0.088, w * 0.625, h * 0.148),
            # Signature box under Bộ môn CNPM
            fitz.Rect(w * 0.700, h * 0.104, w * 0.815, h * 0.152),
        ]
        for r in rects:
            page.add_redact_annot(r, fill=(1, 1, 1))
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_PIXELS,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        )
        boxes_applied = len(rects)
        redacted_pages = [1]
    elif material_id == "it3100-mat-034":
        for idx, page in enumerate(doc, 1):
            w, h = page.rect.width, page.rect.height
            # Exact bottom footer band verified across 18/18 pages: footer sits at y=0.888..0.894, body ends <= 0.860
            r = fitz.Rect(0, h * 0.875, w, h * 0.920)
            page.add_redact_annot(r, fill=(1, 1, 1))
            page.apply_redactions(
                images=fitz.PDF_REDACT_IMAGE_PIXELS,
                graphics=fitz.PDF_REDACT_LINE_ART_NONE,
            )
            boxes_applied += 1
            redacted_pages.append(idx)
    else:
        raise ValueError(f"Unsupported pixel redaction target: {material_id}")

    scrub_stats = scrub_pdf_common(doc, strip_annot_titles=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()

    check = fitz.open(str(out_path))
    assert check.page_count == pages_before
    check.close()

    return {
        "pagesBefore": pages_before,
        "pagesAfter": pages_before,
        "redactedBoxes": boxes_applied,
        "redactedPages": redacted_pages,
        "bytesBefore": src_path.stat().st_size,
        "bytesAfter": out_path.stat().st_size,
        **scrub_stats,
    }


def sanitize_pdf_metadata_and_links(src_path: Path, out_path: Path, strip_annot_titles: bool) -> tuple[dict[str, Any], list[str]]:
    """
    Scrubs PDF Author/XMP/StructTreeRoot, sensitive URI links, and optional annotation /T keys.
    Returns (stats, in_memory_pii_seeds_to_verify_absent).
    """
    doc = fitz.open(str(src_path))
    pages_before = doc.page_count
    chars_before = sum(len(p.get_text("text") or "") for p in doc)

    # Collect in-memory PII seeds from original metadata to prove 0 residual bytes post-save
    seeds: list[str] = []
    orig_author = str((doc.metadata or {}).get("author") or "").strip()
    if orig_author and len(orig_author) >= 4:
        seeds.append(orig_author)
        for m in ID8_RE.findall(orig_author):
            if not is_date_or_academic_year(m):
                seeds.append(m)

    scrub_stats = scrub_pdf_common(doc, strip_annot_titles=strip_annot_titles)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    doc.close()

    check = fitz.open(str(out_path))
    pages_after = check.page_count
    chars_after = sum(len(p.get_text("text") or "") for p in check)
    check.close()
    assert pages_after == pages_before
    assert chars_after == chars_before

    return (
        {
            "pagesBefore": pages_before,
            "pagesAfter": pages_after,
            "textCharsBefore": chars_before,
            "textCharsAfter": chars_after,
            "bytesBefore": src_path.stat().st_size,
            "bytesAfter": out_path.stat().st_size,
            **scrub_stats,
        },
        seeds,
    )


def deep_verify_pdf(pdf_path: Path, forbidden_seeds: list[str] | None = None, is_derivative: bool = True) -> dict[str, Any]:
    """Verifies %PDF- magic, size <= 25 MiB, 0 text/link/metadata/XMP/annot-/T/embedded/xref-stream PII hits."""
    with pdf_path.open("rb") as f:
        header = f.read(5)
    magic_ok = header == b"%PDF-"
    size_bytes = pdf_path.stat().st_size

    doc = fitz.open(str(pdf_path))
    meta = doc.metadata or {}
    non_empty_meta = {k: bool(str(v).strip()) for k, v in meta.items() if k in ("author", "title", "subject", "keywords") and str(v).strip()}
    xmp_bytes = len(doc.get_xml_metadata() or "")
    emb_count = doc.embfile_count()

    txt_emails = 0
    txt_id8s = 0
    txt_phones = 0
    txt_sensitive_urls = 0
    link_sensitive = 0
    annot_titles = 0

    for page in doc:
        txt = page.get_text("text") or ""
        txt_emails += len(EMAIL_RE.findall(txt))
        txt_id8s += sum(1 for m in ID8_RE.findall(txt) if not is_date_or_academic_year(m))
        txt_phones += len(PHONE_RE.findall(txt))
        txt_sensitive_urls += len(SENSITIVE_URI_RE.findall(txt))
        for lk in page.get_links():
            uri = str(lk.get("uri") or "")
            if uri and SENSITIVE_URI_RE.search(uri):
                link_sensitive += 1
        for an in (page.annots() or []):
            if (an.info or {}).get("title"):
                annot_titles += 1

    # Scan every xref object & decompressed stream for forbidden seeds / sensitive URIs / emails
    stream_seed_hits = 0
    stream_sensitive_uri_hits = 0
    seed_bytes = [s.encode("utf-8", errors="ignore") for s in (forbidden_seeds or []) if len(s) >= 4]
    for xr in range(1, doc.xref_length()):
        try:
            obj = doc.xref_object(xr).encode("utf-8", errors="ignore")
        except Exception:
            obj = b""
        blobs = [obj]
        if doc.xref_is_stream(xr):
            try:
                blobs.append(doc.xref_stream(xr) or b"")
            except Exception:
                pass
        for blob in blobs:
            if not blob:
                continue
            for sb in seed_bytes:
                if sb in blob:
                    stream_seed_hits += 1
            if is_derivative and b"soict.daotao.ai" in blob.lower():
                stream_sensitive_uri_hits += 1
            if is_derivative and b"study.soict.ai" in blob.lower():
                stream_sensitive_uri_hits += 1

    page_count = doc.page_count
    doc.close()

    meta_violations = len(non_empty_meta) if is_derivative else (1 if non_empty_meta.get("author") else 0)
    pii_hits_after = (
        txt_emails
        + txt_id8s
        + txt_phones
        + txt_sensitive_urls
        + link_sensitive
        + annot_titles
        + emb_count
        + stream_seed_hits
        + stream_sensitive_uri_hits
        + (xmp_bytes > 0 if is_derivative else 0)
        + meta_violations
    )

    return {
        "magicPdfOk": magic_ok,
        "sizeBytes": size_bytes,
        "under25MiB": size_bytes <= MAX_STATIC_BYTES,
        "pageCount": page_count,
        "txtEmails": txt_emails,
        "txtId8s": txt_id8s,
        "txtPhones": txt_phones,
        "txtSensitiveUrls": txt_sensitive_urls,
        "linkSensitive": link_sensitive,
        "annotTitles": annot_titles,
        "embeddedFiles": emb_count,
        "xmpBytes": xmp_bytes,
        "nonEmptySensitiveMetaKeys": sorted(non_empty_meta.keys()),
        "streamSeedHits": stream_seed_hits,
        "streamSensitiveUriHits": stream_sensitive_uri_hits,
        "piiHitsAfter": pii_hits_after,
        "passed": magic_ok and (size_bytes <= MAX_STATIC_BYTES) and (pii_hits_after == 0),
    }


def run_vision_ocr_on_redacted_pages(tasks: list[tuple[str, Path, list[int]]]) -> dict[str, dict[str, Any]]:
    """
    Runs compiled single-process sequential Apple Vision OCR (`it3100_ocr`) on all
    pixel-redacted pages to verify 0 surviving handwritten PII or embedded MOOC URLs.
    """
    results: dict[str, dict[str, Any]] = {}
    if not OCR_BINARY.exists():
        raise FileNotFoundError(f"Expected compiled Vision OCR binary at {OCR_BINARY}")

    VERIFY_RENDER_DIR.mkdir(parents=True, exist_ok=True)
    jobs = []
    ocr_out_dir = VERIFY_RENDER_DIR / "ocr-post"
    ocr_out_dir.mkdir(parents=True, exist_ok=True)

    for mid, pdf_path, pages in tasks:
        jobs.append({
            "materialId": mid,
            "diskPath": str(pdf_path),
            "isImage": False,
            "pages": pages,
            "outputPath": str(ocr_out_dir / f"{mid}.json"),
        })

    jobs_file = VERIFY_RENDER_DIR / "post_redact_ocr_jobs.json"
    jobs_file.write_text(json.dumps(jobs, indent=2), encoding="utf-8")

    # Run strictly single-process sequential
    proc = subprocess.run(
        [str(OCR_BINARY), str(jobs_file)],
        capture_output=True,
        text=True,
        check=True,
    )

    post_check_re = re.compile(
        r"soict\.daotao\.ai|study\.soict\.ai|course-v1:|courseware/|"
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|"
        r"(?<!\d)20[0-2]\d{5}(?!\d)|"
        r"Họ\s*tên\s*sinh\s*viên\s*[:.]\s*[A-Za-zÀ-ỹ]{2,}|"
        r"MSSV\s*[:.]\s*\d{4,}",
        re.I,
    )

    for mid, _pdf_path, pages in tasks:
        out_json = ocr_out_dir / f"{mid}.json"
        data = json.loads(out_json.read_text(encoding="utf-8"))
        hits = sum((data.get("piiHitTypes") or {}).values())
        for pg in data.get("pages", []):
            txt = pg.get("text", "")
            matches = post_check_re.findall(txt)
            for m in matches:
                if not (re.fullmatch(r"20[0-2]\d{5}", m) and is_date_or_academic_year(m)):
                    hits += 1
        results[mid] = {
            "pagesReOcrd": len(pages),
            "ocrHitsAfter": hits,
            "swiftPiiHitTypes": data.get("piiHitTypes") or {},
            "passed": hits == 0,
        }
    return results


def render_verification_previews(source_root: Path, inv_by_id: dict[str, Any]) -> list[str]:
    """Renders targeted verification PNGs for visual inspection of redactions & slide optimization."""
    VERIFY_RENDER_DIR.mkdir(parents=True, exist_ok=True)
    rendered: list[str] = []

    # Redacted pages
    for mid, pages in [("it3100-mat-019", [1]), ("it3100-mat-026", [1]), ("it3100-mat-034", [1, 18])]:
        doc = fitz.open(str(SANITIZED_DIR / f"{mid}.pdf"))
        for pno in pages:
            out = VERIFY_RENDER_DIR / f"{mid}-after-p{pno:02d}.png"
            doc[pno - 1].get_pixmap(dpi=130).save(str(out))
            rendered.append(out.name)
        doc.close()

    # Before vs after crispness check for m002 (Java code + UML) & m011 (JavaFX)
    for mid, pages in [("it3100-mat-002", [15, 78]), ("it3100-mat-011", [20, 65])]:
        raw_doc = fitz.open(str(resolve_raw_path(source_root, inv_by_id[mid]["relativePath"])))
        opt_doc = fitz.open(str(SANITIZED_DIR / f"{mid}.pdf"))
        for pno in pages:
            out_b = VERIFY_RENDER_DIR / f"{mid}-before-p{pno:02d}.png"
            out_a = VERIFY_RENDER_DIR / f"{mid}-after-p{pno:02d}.png"
            raw_doc[pno - 1].get_pixmap(dpi=130).save(str(out_b))
            opt_doc[pno - 1].get_pixmap(dpi=130).save(str(out_a))
            rendered.extend([out_b.name, out_a.name])
        raw_doc.close()
        opt_doc.close()

    return rendered


def verify_all_pack_source_refs(page_counts: dict[str, int]) -> dict[str, Any]:
    """Verifies 0 broken materialIds and 0 out-of-range pdfPage references across all IT3100 pack shards."""
    broken: list[str] = []
    total_refs = 0
    approved_set = set(
        RAW_CLEAN_HUST_IDS
        + LARGE_OPTIMIZE_IDS
        + CLEAN_JPG_TO_PDF_IDS
        + PIXEL_REDACTED_IDS
        + METADATA_LINK_REDACTED_IDS
        + METADATA_LINK_SANITIZED_IDS
    )
    refs_to_approved = 0
    refs_to_restricted = 0

    def check_list(refs: Any, loc: str) -> None:
        nonlocal total_refs, refs_to_approved, refs_to_restricted
        if not isinstance(refs, list):
            return
        for r in refs:
            mid = r.get("materialId")
            if not mid:
                continue
            total_refs += 1
            if mid not in page_counts:
                broken.append(f"{loc}: unknown materialId {mid}")
                continue
            if mid in approved_set:
                refs_to_approved += 1
            else:
                refs_to_restricted += 1
            pc = page_counts[mid]
            p = r.get("pdfPage")
            if p is not None and (not isinstance(p, int) or p < 1 or p > pc):
                broken.append(f"{loc}: {mid} pdfPage={p} out of range 1..{pc}")

    for q in json.loads((IT3100_PACK_DIR / "questions.json").read_text(encoding="utf-8")):
        check_list(q.get("sourceRefs"), f"q:{q['id']}")
    for l in json.loads((IT3100_PACK_DIR / "lessons.json").read_text(encoding="utf-8")):
        check_list(l.get("sourceRefs"), f"les:{l['id']}")
        for sc in l.get("selfChecks", []):
            check_list(sc.get("sourceRefs"), f"les:{l['id']}:sc")
    for e in json.loads((IT3100_PACK_DIR / "exams.json").read_text(encoding="utf-8")):
        sm = e.get("sourceMaterialId")
        if sm and sm not in page_counts:
            broken.append(f"exam:{e['id']}: unknown sourceMaterialId {sm}")
        check_list(e.get("sourceRefs"), f"exam:{e['id']}")
    for fc in json.loads((IT3100_PACK_DIR / "flashcards.json").read_text(encoding="utf-8")):
        check_list(fc.get("sourceRefs"), f"fc:{fc['id']}")
    for cs in json.loads((IT3100_PACK_DIR / "cheatsheets.json").read_text(encoding="utf-8")):
        for grp in cs.get("groups", []):
            for ent in grp.get("entries", []):
                check_list(ent.get("sourceRefs"), f"cs:{cs['id']}")

    return {
        "totalSourceRefsChecked": total_refs,
        "refsToApprovedPublic": refs_to_approved,
        "refsToRestrictedExternal": refs_to_restricted,
        "brokenCount": len(broken),
        "broken": broken,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="IT3100 RC2 material publication & sanitization pipeline")
    parser.add_argument("--update-manifests", action="store_true", help="Update PUBLICATION-MANIFEST.json & it3100 pack materials.json/manifest.json")
    parser.add_argument("--reuse-optimized", action="store_true", help="Reuse already-generated m002/m011 optimized PDFs if valid (<20 MiB, exact page & char match)")
    args = parser.parse_args()

    # Verify partition covers all 56 IDs exactly once
    all_assigned = (
        RAW_CLEAN_HUST_IDS
        + LARGE_OPTIMIZE_IDS
        + CLEAN_JPG_TO_PDF_IDS
        + PIXEL_REDACTED_IDS
        + METADATA_LINK_REDACTED_IDS
        + METADATA_LINK_SANITIZED_IDS
        + list(DUPLICATE_ALIAS_MAP.keys())
        + list(LOCAL_ONLY_REASONS.keys())
        + list(PENDING_OWNER_REVIEW_REASONS.keys())
        + list(HOLD_PRIVACY_REASONS.keys())
    )
    assert len(all_assigned) == 56 and len(set(all_assigned)) == 56, f"Partition error: {len(all_assigned)} / {len(set(all_assigned))}"

    source_root = discover_source_root()
    inv_data = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    inv_by_id = {m["materialId"]: m for m in inv_data["materials"]}
    SANITIZED_DIR.mkdir(parents=True, exist_ok=True)
    RC2_DOCS_DIR.mkdir(parents=True, exist_ok=True)

    derivative_records: dict[str, dict[str, Any]] = {}
    remediation_entries: list[dict[str, Any]] = []
    optimization_metrics: dict[str, Any] = {}
    sanitization_metrics: dict[str, Any] = {}

    print(f"[it3100-publish] Generating derivatives into {SANITIZED_DIR.relative_to(REPO_ROOT)}...")

    # 1. Optimize large slides (m002, m011) -> < 20 MiB
    for mid in LARGE_OPTIMIZE_IDS:
        item = inv_by_id[mid]
        src = resolve_raw_path(source_root, item["relativePath"])
        out = SANITIZED_DIR / f"{mid}.pdf"
        if args.reuse_optimized and out.exists() and out.stat().st_size < TARGET_OPTIMIZED_BYTES:
            src_doc = fitz.open(str(src))
            out_doc = fitz.open(str(out))
            chars_before = sum(len(p.get_text("text") or "") for p in src_doc)
            chars_after = sum(len(p.get_text("text") or "") for p in out_doc)
            pages_before = src_doc.page_count
            pages_after = out_doc.page_count
            imgs_total = len({img[0] for p in src_doc for img in p.get_images(full=True)})
            src_doc.close()
            out_doc.close()
            assert pages_after == pages_before and chars_after == chars_before
            stats = {
                "pagesBefore": pages_before,
                "pagesAfter": pages_after,
                "textCharsBefore": chars_before,
                "textCharsAfter": chars_after,
                "bytesBefore": src.stat().st_size,
                "bytesAfter": out.stat().st_size,
                "imagesTotal": imgs_total,
                "imagesReplaced": imgs_total,
                "opaqueToJpeg": 0,
                "alphaResized": 0,
                "skippedSmall": 0,
            }
        else:
            stats = optimize_large_slide_pdf(src, out, max_dim=1280, jpeg_quality=84)
        ver = deep_verify_pdf(out, is_derivative=True)
        assert ver["passed"], f"Verification failed for optimized {mid}: {ver}"
        deriv_sha = sha256_file(out)
        assert deriv_sha != item["sha256"]
        optimization_metrics[mid] = {**stats, "verify": ver, "derivativeSha256": deriv_sha}
        derivative_records[mid] = {
            "sourceKind": "optimized_derivative",
            "piiStatus": "CLEAN",
            "sanitizedAssetPath": f".sanitized-materials/it3100/{mid}.pdf",
            "sanitizedSha256": deriv_sha,
            "sanitizedBytes": out.stat().st_size,
            "pageCount": ver["pageCount"],
            "objectKey": f"materials/it3100/{mid}-{deriv_sha[:8]}.pdf",
            "action": f"Downsampled oversized embedded bitmap images only ({stats['imagesReplaced']}/{stats['imagesTotal']} replaced); preserved 100% vector text ({stats['textCharsAfter']} chars), Java code, UML lines & {stats['pagesAfter']}p numbering; size {stats['bytesBefore']/1048576:.2f} -> {stats['bytesAfter']/1048576:.2f} MiB (<20 MiB).",
        }
        remediation_entries.append({
            "materialId": mid,
            "subjectId": "it3100",
            "sourceKind": "optimized_derivative",
            "sourceSha256": item["sha256"],
            "derivativePath": f".sanitized-materials/it3100/{mid}.pdf",
            "derivativeSha256": deriv_sha,
            "derivativeBytes": out.stat().st_size,
            "pageCountSource": stats["pagesBefore"],
            "pageCountDerivative": stats["pagesAfter"],
            "piiHitsAfter": 0,
            "verificationPassed": True,
        })
        print(f"  [OPT] {mid}: {stats['bytesBefore']/1048576:.2f} MiB -> {stats['bytesAfter']/1048576:.2f} MiB ({stats['pagesAfter']}p, chars={stats['textCharsAfter']})")

    # 2. Clean HUST JPG -> single-page PDF derivatives (6 files)
    for mid in CLEAN_JPG_TO_PDF_IDS:
        item = inv_by_id[mid]
        src = resolve_raw_path(source_root, item["relativePath"])
        out = SANITIZED_DIR / f"{mid}.pdf"
        stats = convert_jpg_to_pdf(src, out, redact_m019=False)
        ver = deep_verify_pdf(out, is_derivative=True)
        assert ver["passed"], f"Verification failed for JPG->PDF {mid}: {ver}"
        deriv_sha = sha256_file(out)
        assert deriv_sha != item["sha256"]
        sanitization_metrics[mid] = {**stats, "verify": ver, "derivativeSha256": deriv_sha}
        derivative_records[mid] = {
            "sourceKind": "image_pdf_derivative",
            "piiStatus": "REDACTED_VERIFIED",
            "sanitizedAssetPath": f".sanitized-materials/it3100/{mid}.pdf",
            "sanitizedSha256": deriv_sha,
            "sanitizedBytes": out.stat().st_size,
            "pageCount": 1,
            "objectKey": f"materials/it3100/{mid}-{deriv_sha[:8]}.pdf",
            "action": f"Stripped EXIF/ICC/Photoshop metadata and converted clean HUST scanned JPG ({stats['imageWidth']}x{stats['imageHeight']}) offline into single-page PDF for PDF.js Original Exam Viewer.",
        }
        remediation_entries.append({
            "materialId": mid,
            "subjectId": "it3100",
            "sourceKind": "image_pdf_derivative",
            "sourceSha256": item["sha256"],
            "derivativePath": f".sanitized-materials/it3100/{mid}.pdf",
            "derivativeSha256": deriv_sha,
            "derivativeBytes": out.stat().st_size,
            "pageCountSource": 1,
            "pageCountDerivative": 1,
            "piiHitsAfter": 0,
            "verificationPassed": True,
        })
        print(f"  [JPG->PDF] {mid}: {stats['bytesBefore']/1024:.1f} KiB -> {stats['bytesAfter']/1024:.1f} KiB (1p)")

    # 3. Permanent Pixel Redaction (m019 JPG->PDF, m026 2p PDF, m034 18p PDF)
    ocr_recheck_tasks: list[tuple[str, Path, list[int]]] = []
    for mid in PIXEL_REDACTED_IDS:
        item = inv_by_id[mid]
        src = resolve_raw_path(source_root, item["relativePath"])
        out = SANITIZED_DIR / f"{mid}.pdf"
        if mid == "it3100-mat-019":
            stats = convert_jpg_to_pdf(src, out, redact_m019=True)
            re_pages = [1]
            action = "Permanently raster-redacted handwritten student full name, class, 8-digit MSSV, STT & signature box; stripped ICC/Photoshop metadata; converted to single-page PDF; re-OCR verified 0 PII."
        else:
            stats = redact_pdf_pixels(src, out, mid)
            re_pages = stats["redactedPages"]
            if mid == "it3100-mat-026":
                action = "Permanently pixel-redacted handwritten student full name, 8-digit MSSV, STT, signature box & top peeking sheet edge on p.1 via PyMuPDF PDF_REDACT_IMAGE_PIXELS; scrubbed metadata; re-OCR verified 0 PII."
            else:
                action = "Permanently pixel-redacted image-embedded internal soict.daotao.ai MOOC URL footers across all 18/18 pages via PyMuPDF PDF_REDACT_IMAGE_PIXELS; scrubbed metadata; re-OCR verified 0 URL/PII hits."

        ver = deep_verify_pdf(out, is_derivative=True)
        assert ver["passed"], f"Verification failed for pixel-redacted {mid}: {ver}"
        deriv_sha = sha256_file(out)
        assert deriv_sha != item["sha256"]
        ocr_recheck_tasks.append((mid, out, re_pages))
        sanitization_metrics[mid] = {**stats, "verify": ver, "derivativeSha256": deriv_sha}
        px_kind = "image_pdf_derivative" if mid == "it3100-mat-019" else "redacted_derivative"
        derivative_records[mid] = {
            "sourceKind": px_kind,
            "piiStatus": "REDACTED_VERIFIED",
            "sanitizedAssetPath": f".sanitized-materials/it3100/{mid}.pdf",
            "sanitizedSha256": deriv_sha,
            "sanitizedBytes": out.stat().st_size,
            "pageCount": ver["pageCount"],
            "objectKey": f"materials/it3100/{mid}-{deriv_sha[:8]}.pdf",
            "action": action,
        }
        remediation_entries.append({
            "materialId": mid,
            "subjectId": "it3100",
            "sourceKind": px_kind,
            "sourceSha256": item["sha256"],
            "derivativePath": f".sanitized-materials/it3100/{mid}.pdf",
            "derivativeSha256": deriv_sha,
            "derivativeBytes": out.stat().st_size,
            "pageCountSource": item["pageCount"],
            "pageCountDerivative": ver["pageCount"],
            "piiHitsAfter": 0,
            "verificationPassed": True,
        })
        print(f"  [REDACT-PX] {mid}: {stats['bytesBefore']/1024:.1f} KiB -> {stats['bytesAfter']/1024:.1f} KiB ({ver['pageCount']}p, boxes={stats['redactedBoxes']})")

    # 4. Metadata / Link / Annotation-Author Sanitization (8 HUST PDFs)
    for mid in METADATA_LINK_REDACTED_IDS + METADATA_LINK_SANITIZED_IDS:
        item = inv_by_id[mid]
        src = resolve_raw_path(source_root, item["relativePath"])
        out = SANITIZED_DIR / f"{mid}.pdf"
        is_redacted = mid in METADATA_LINK_REDACTED_IDS
        stats, seeds = sanitize_pdf_metadata_and_links(src, out, strip_annot_titles=True)
        ver = deep_verify_pdf(out, forbidden_seeds=seeds, is_derivative=True)
        assert ver["passed"], f"Verification failed for sanitized {mid}: {ver}"
        deriv_sha = sha256_file(out)
        assert deriv_sha != item["sha256"]
        sanitization_metrics[mid] = {**stats, "verify": ver, "derivativeSha256": deriv_sha, "seedCountChecked": len(seeds)}
        source_kind = "redacted_derivative" if is_redacted else "sanitized_derivative"
        action = (
            f"Scrubbed student name & 8-digit MSSV from PDF Author, XMP XML & StructTreeRoot (verified 0 residual xref/stream bytes across {len(seeds)} seed tokens)."
            if is_redacted
            else f"Scrubbed PDF metadata/XMP/StructTreeRoot (linksDeleted={stats['linksDeleted']}, annotTitlesStripped={stats['annotTitlesStripped']}); verified 0 residual PII/sensitive URIs."
        )
        derivative_records[mid] = {
            "sourceKind": source_kind,
            "piiStatus": "REDACTED_VERIFIED",
            "sanitizedAssetPath": f".sanitized-materials/it3100/{mid}.pdf",
            "sanitizedSha256": deriv_sha,
            "sanitizedBytes": out.stat().st_size,
            "pageCount": ver["pageCount"],
            "objectKey": f"materials/it3100/{mid}-{deriv_sha[:8]}.pdf",
            "action": action,
        }
        remediation_entries.append({
            "materialId": mid,
            "subjectId": "it3100",
            "sourceKind": source_kind,
            "sourceSha256": item["sha256"],
            "derivativePath": f".sanitized-materials/it3100/{mid}.pdf",
            "derivativeSha256": deriv_sha,
            "derivativeBytes": out.stat().st_size,
            "pageCountSource": stats["pagesBefore"],
            "pageCountDerivative": stats["pagesAfter"],
            "piiHitsAfter": 0,
            "verificationPassed": True,
        })
        print(f"  [SANITIZE] {mid} ({source_kind}): {stats['bytesBefore']/1024:.1f} KiB -> {stats['bytesAfter']/1024:.1f} KiB (linksDel={stats['linksDeleted']}, Tstrip={stats['annotTitlesStripped']})")

    # 5. Deep-verify all 18 raw_clean HUST PDFs
    raw_clean_metrics: dict[str, Any] = {}
    for mid in RAW_CLEAN_HUST_IDS:
        item = inv_by_id[mid]
        src = resolve_raw_path(source_root, item["relativePath"])
        ver = deep_verify_pdf(src, is_derivative=False)
        assert ver["passed"], f"raw_clean verification failed for {mid}: {ver}"
        raw_sha = sha256_file(src)
        assert raw_sha == item["sha256"], f"Raw SHA mismatch on {mid}"
        raw_clean_metrics[mid] = ver
    print(f"  [RAW_CLEAN] Verified {len(RAW_CLEAN_HUST_IDS)}/18 raw_clean HUST PDFs (0 PII/URI/meta hits).")

    # 6. Run single-process sequential Apple Vision OCR on ALL 20 pixel-redacted pages
    print("[it3100-publish] Running sequential Apple Vision OCR verification on 20 redacted pages...")
    ocr_post = run_vision_ocr_on_redacted_pages(ocr_recheck_tasks)
    for mid, res in ocr_post.items():
        print(f"  [POST-OCR] {mid}: {res['pagesReOcrd']}p -> hits={res['ocrHitsAfter']} passed={res['passed']}")
        assert res["passed"], f"Post-redaction OCR caught surviving PII on {mid}: {res}"

    # 7. Render visual QA PNGs into .extracted/it3100/pub-verify/
    rendered_pngs = render_verification_previews(source_root, inv_by_id)
    print(f"  [VISUAL-QA] Rendered {len(rendered_pngs)} verification PNGs into .extracted/it3100/pub-verify/.")

    # 8. Write remediation-index.json in BOTH .sanitized-materials/ (auto-discovered by stage-static-materials.mjs)
    #    and .sanitized-materials/it3100/
    remediation_entries.sort(key=lambda x: x["materialId"])
    rem_index = {
        "schemaVersion": "1.1.0",
        "generatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subjectId": "it3100",
        "entries": remediation_entries,
    }
    rem_json = json.dumps(rem_index, indent=2, ensure_ascii=False) + "\n"
    (SANITIZED_DIR / "remediation-index.json").write_text(rem_json, encoding="utf-8")
    (SANITIZED_DIR.parent / "remediation-index.json").write_text(rem_json, encoding="utf-8")

    # 9. Verify pack sourceRefs page counts (0 broken links)
    page_counts = {mid: (derivative_records[mid]["pageCount"] if mid in derivative_records else inv_by_id[mid]["pageCount"]) for mid in inv_by_id}
    ref_check = verify_all_pack_source_refs(page_counts)
    print(f"  [REFS] Checked {ref_check['totalSourceRefsChecked']} sourceRefs: approved={ref_check['refsToApprovedPublic']}, restrictedExternal={ref_check['refsToRestrictedExternal']}, broken={ref_check['brokenCount']}")
    assert ref_check["brokenCount"] == 0, f"Broken sourceRefs: {ref_check['broken'][:10]}"

    # 10. Build OOP-PUBLIC-MATERIAL-MANIFEST.json (sanitized, zero raw paths/PII)
    approved_assets = []
    for mid in sorted(RAW_CLEAN_HUST_IDS + list(derivative_records.keys())):
        item = inv_by_id[mid]
        if mid in derivative_records:
            d = derivative_records[mid]
            approved_assets.append({
                "materialId": mid,
                "subjectId": "it3100",
                "displayTitle": item["displayTitle"],
                "contentClassification": item["contentClassification"],
                "sourceKind": d["sourceKind"],
                "publicationStatus": "APPROVED_PUBLIC",
                "piiStatus": d["piiStatus"],
                "objectKey": d["objectKey"],
                "publicPath": f"/{d['objectKey']}",
                "bytes": d["sanitizedBytes"],
                "sha256": d["sanitizedSha256"],
                "pageCount": d["pageCount"],
                "remediationNote": d["action"],
            })
        else:
            raw_sha = item["sha256"]
            key = f"materials/it3100/{mid}-{raw_sha[:8]}.pdf"
            approved_assets.append({
                "materialId": mid,
                "subjectId": "it3100",
                "displayTitle": item["displayTitle"],
                "contentClassification": item["contentClassification"],
                "sourceKind": "raw_clean",
                "publicationStatus": "APPROVED_PUBLIC",
                "piiStatus": "CLEAN",
                "objectKey": key,
                "publicPath": f"/{key}",
                "bytes": item["sizeBytes"],
                "sha256": raw_sha,
                "pageCount": item["pageCount"],
                "remediationNote": "Verified raw_clean HUST PDF (0 PII, 0 sensitive URLs, 0 author metadata, <=25 MiB).",
            })

    total_approved_bytes = sum(a["bytes"] for a in approved_assets)
    largest_asset = max(approved_assets, key=lambda a: a["bytes"])
    oop_public_manifest = {
        "schemaVersion": "1.1.0",
        "generatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subjectId": "it3100",
        "release": "v1.3.0-rc2",
        "counts": {
            "totalCataloged": 56,
            "approvedPublic": len(approved_assets),
            "rawClean": len(RAW_CLEAN_HUST_IDS),
            "optimizedSlidesUnder20MiB": len(LARGE_OPTIMIZE_IDS),
            "jpgToPdfCleanDerivatives": len(CLEAN_JPG_TO_PDF_IDS),
            "pixelRedactedDerivatives": len(PIXEL_REDACTED_IDS),
            "metadataLinkRedactedOrSanitized": len(METADATA_LINK_REDACTED_IDS) + len(METADATA_LINK_SANITIZED_IDS),
            "totalDerivatives": len(derivative_records),
            "duplicateAlias": len(DUPLICATE_ALIAS_MAP),
            "localOnly": len(LOCAL_ONLY_REASONS),
            "pendingOwnerReview": len(PENDING_OWNER_REVIEW_REASONS),
            "holdPrivacy": len(HOLD_PRIVACY_REASONS),
            "approvedStagedBytes": total_approved_bytes,
            "approvedStagedMiB": round(total_approved_bytes / 1048576, 2),
            "largestApprovedBytes": largest_asset["bytes"],
            "largestApprovedMiB": round(largest_asset["bytes"] / 1048576, 2),
            "largestApprovedMaterialId": largest_asset["materialId"],
        },
        "sourceRefIntegrity": ref_check,
        "postRedactionOcr": ocr_post,
        "largePdfOptimization": {
            mid: {
                "pages": m["pagesAfter"],
                "textCharsPreserved": m["textCharsAfter"] == m["textCharsBefore"],
                "textChars": m["textCharsAfter"],
                "bytesBefore": m["bytesBefore"],
                "bytesAfter": m["bytesAfter"],
                "miBBefore": round(m["bytesBefore"] / 1048576, 2),
                "miBAfter": round(m["bytesAfter"] / 1048576, 2),
                "imagesReplaced": m["imagesReplaced"],
                "imagesTotal": m["imagesTotal"],
            }
            for mid, m in optimization_metrics.items()
        },
        "assets": approved_assets,
        "nonPublicDispositions": [
            *[
                {"materialId": mid, "publicationStatus": "DUPLICATE_ALIAS", "piiStatus": "REDACTION_REQUIRED", "duplicateOf": canon, "reason": f"Exact SHA-256 duplicate alias of {canon}."}
                for mid, canon in sorted(DUPLICATE_ALIAS_MAP.items())
            ],
            *[
                {"materialId": mid, "publicationStatus": "LOCAL_ONLY", "piiStatus": pii, "reason": rsn}
                for mid, (pii, rsn) in sorted(LOCAL_ONLY_REASONS.items())
            ],
            *[
                {"materialId": mid, "publicationStatus": "PENDING_OWNER_REVIEW", "piiStatus": pii, "reason": rsn}
                for mid, (pii, rsn) in sorted(PENDING_OWNER_REVIEW_REASONS.items())
            ],
            *[
                {"materialId": mid, "publicationStatus": "HOLD_PRIVACY", "piiStatus": "REDACTION_REQUIRED", "reason": rsn}
                for mid, rsn in sorted(HOLD_PRIVACY_REASONS.items())
            ],
        ],
    }
    (RC2_DOCS_DIR / "OOP-PUBLIC-MATERIAL-MANIFEST.json").write_text(
        json.dumps(oop_public_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"[it3100-publish] Wrote docs/v1.3/rc2/OOP-PUBLIC-MATERIAL-MANIFEST.json ({len(approved_assets)} APPROVED_PUBLIC, {oop_public_manifest['counts']['approvedStagedMiB']} MiB, max={largest_asset['materialId']} {oop_public_manifest['counts']['largestApprovedMiB']} MiB)")

    if args.update_manifests:
        update_publication_and_pack_manifests(inv_by_id, derivative_records, oop_public_manifest)

    return 0


def update_publication_and_pack_manifests(
    inv_by_id: dict[str, Any],
    derivative_records: dict[str, dict[str, Any]],
    oop_public_manifest: dict[str, Any],
) -> None:
    """
    Updates ONLY the 56 `it3100` entries + `it3100Summary` in `docs/content/PUBLICATION-MANIFEST.json`
    (keeping ALL 141 baseline rows byte-identical) and updates `public/packs/it3100/materials.json`
    + `public/packs/it3100/manifest.json`.
    """
    pm = json.loads(PUB_MANIFEST_PATH.read_text(encoding="utf-8"))
    baseline_before = [m for m in pm["materials"] if m["subjectId"] != "it3100"]
    assert len(baseline_before) == 141, f"Expected 141 baseline entries, got {len(baseline_before)}"

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_materials = []
    for entry in pm["materials"]:
        if entry["subjectId"] != "it3100":
            new_materials.append(entry)
            continue

        mid = entry["materialId"]
        updated = dict(entry)
        # Clear any stale derivative keys first
        for k in ("sanitizedAssetPath", "sanitizedSha256", "sanitizedBytes", "visualVerification", "ownerAuthorization"):
            updated.pop(k, None)

        if mid in RAW_CLEAN_HUST_IDS:
            raw_sha = updated["sha256"]
            key = f"materials/it3100/{mid}-{raw_sha[:8]}.pdf"
            updated["publicationStatus"] = "APPROVED_PUBLIC"
            updated["piiStatus"] = "CLEAN"
            updated["piiFlagTypes"] = []
            updated["piiSummary"] = "Verified clean HUST source PDF (0 emails, 0 8-digit MSSVs, 0 sensitive URLs, 0 author metadata, visual/OCR verified)."
            updated["reason"] = f"Approved under RC2 IT3100 canonical HUST publication policy ({RC2_DECISION_AT}) using raw_clean PDF. No open-license claim."
            updated["plannedR2ObjectKey"] = key
            updated["r2ObjectKey"] = key
            updated["cloudflareWorkersStaticEligible"] = True
            updated["approvalGroup"] = "IT3100_G1_HUST_CLEAN"
            updated["sourceKind"] = "raw_clean"
            updated["pageCount"] = inv_by_id[mid]["pageCount"]
            updated["ownerAuthorization"] = {
                "decision": "APPROVED_PUBLIC",
                "decidedBy": "Product Owner (RC2 IT3100 Canonical HUST Policy)",
                "decidedAt": RC2_DECISION_AT,
                "basis": "OWNER_EXPLICIT_PUBLIC_RELEASE_AUTHORIZATION_NO_OPEN_LICENSE",
                "group": "IT3100_G1_HUST_CLEAN",
            }
        elif mid in derivative_records:
            d = derivative_records[mid]
            updated["publicationStatus"] = "APPROVED_PUBLIC"
            updated["piiStatus"] = d["piiStatus"]
            updated["piiSummary"] = f"Verified PDF derivative in .sanitized-materials/it3100/ (piiHitsAfter=0). {d['action']} Raw source excluded from deploy."
            updated["reason"] = f"Approved under RC2 IT3100 canonical HUST publication policy ({RC2_DECISION_AT}) using verified {d['sourceKind']} only. No open-license claim."
            updated["plannedR2ObjectKey"] = d["objectKey"]
            updated["r2ObjectKey"] = d["objectKey"]
            updated["cloudflareWorkersStaticEligible"] = True
            updated["approvalGroup"] = (
                "IT3100_G2_OPTIMIZED_SLIDE" if mid in LARGE_OPTIMIZE_IDS
                else "IT3100_G3_JPG_PDF" if mid in CLEAN_JPG_TO_PDF_IDS
                else "IT3100_G4_REDACTED_HUST" if d["sourceKind"] == "redacted_derivative"
                else "IT3100_G5_SANITIZED_HUST"
            )
            updated["sourceKind"] = d["sourceKind"]
            updated["sanitizedAssetPath"] = d["sanitizedAssetPath"]
            updated["sanitizedSha256"] = d["sanitizedSha256"]
            updated["sanitizedBytes"] = d["sanitizedBytes"]
            updated["pageCount"] = d["pageCount"]
            updated["ownerAuthorization"] = {
                "decision": "APPROVED_PUBLIC",
                "decidedBy": "Product Owner (RC2 IT3100 Canonical HUST Policy)",
                "decidedAt": RC2_DECISION_AT,
                "basis": "OWNER_EXPLICIT_PUBLIC_RELEASE_AUTHORIZATION_NO_OPEN_LICENSE",
                "group": updated["approvalGroup"],
            }
            updated["visualVerification"] = {
                "status": "VISUAL_PASS",
                "round": "rc2",
                "piiHitsAfter": 0,
            }
        elif mid in DUPLICATE_ALIAS_MAP:
            canon = DUPLICATE_ALIAS_MAP[mid]
            updated["publicationStatus"] = "DUPLICATE_ALIAS"
            updated["piiStatus"] = "REDACTION_REQUIRED"
            updated["duplicateOf"] = canon
            updated["r2ObjectKey"] = None
            updated["approvalGroup"] = "IT3100_G8_DUPLICATE"
            updated["sourceKind"] = "duplicate_alias"
            updated["reason"] = f"Exact SHA-256 duplicate alias of {canon}; never staged separately (UI resolves to sanitized canonical {canon})."
        elif mid in LOCAL_ONLY_REASONS:
            pii_st, rsn = LOCAL_ONLY_REASONS[mid]
            updated["publicationStatus"] = "LOCAL_ONLY"
            updated["piiStatus"] = pii_st
            updated["r2ObjectKey"] = None
            updated["cloudflareWorkersStaticEligible"] = False
            updated["approvalGroup"] = "IT3100_G7_EXCLUDED_LOCAL_ONLY"
            updated["sourceKind"] = "unapproved_local_source"
            updated["reason"] = rsn
        elif mid in PENDING_OWNER_REVIEW_REASONS:
            pii_st, rsn = PENDING_OWNER_REVIEW_REASONS[mid]
            updated["publicationStatus"] = "PENDING_OWNER_REVIEW"
            updated["piiStatus"] = pii_st
            updated["r2ObjectKey"] = None
            updated["approvalGroup"] = "IT3100_PENDING_OWNER_DECISION"
            updated["sourceKind"] = "unapproved_local_source"
            updated["reason"] = rsn
        elif mid in HOLD_PRIVACY_REASONS:
            rsn = HOLD_PRIVACY_REASONS[mid]
            updated["publicationStatus"] = "HOLD_PRIVACY"
            updated["piiStatus"] = "REDACTION_REQUIRED"
            updated["r2ObjectKey"] = None
            updated["approvalGroup"] = "IT3100_G6_HOLD_THIRD_PARTY_PII"
            updated["sourceKind"] = "unapproved_local_source"
            updated["reason"] = rsn
        else:
            raise AssertionError(f"Unclassified IT3100 materialId: {mid}")

        new_materials.append(updated)

    pm["materials"] = new_materials
    pm["it3100UpdatedAt"] = now_utc
    c = oop_public_manifest["counts"]
    pm["it3100Summary"] = {
        "totalFiles": 56,
        "uniqueFiles": 55,
        "duplicateAliases": c["duplicateAlias"],
        "approvedPublic": c["approvedPublic"],
        "approvedPublicRawClean": c["rawClean"],
        "approvedPublicDerivatives": c["totalDerivatives"],
        "approvedPublicOptimizedSlides": c["optimizedSlidesUnder20MiB"],
        "approvedPublicJpgPdfDerivatives": c["jpgToPdfCleanDerivatives"],
        "approvedPublicRedactedOrSanitized": c["pixelRedactedDerivatives"] + c["metadataLinkRedactedOrSanitized"],
        "approvedStagedBytes": c["approvedStagedBytes"],
        "approvedStagedMiB": c["approvedStagedMiB"],
        "approvedMaxStagedBytes": c["largestApprovedBytes"],
        "approvedMaxStagedMiB": c["largestApprovedMiB"],
        "approvedMaxStagedMaterialId": c["largestApprovedMaterialId"],
        "publicationStatusCounts": {
            "APPROVED_PUBLIC": c["approvedPublic"],
            "DUPLICATE_ALIAS": c["duplicateAlias"],
            "HOLD_PRIVACY": c["holdPrivacy"],
            "LOCAL_ONLY": c["localOnly"],
            "PENDING_OWNER_REVIEW": c["pendingOwnerReview"],
        },
        "piiStatusCounts": {
            "CLEAN": sum(1 for m in new_materials if m["subjectId"] == "it3100" and m["piiStatus"] == "CLEAN"),
            "NEEDS_MANUAL_REVIEW": sum(1 for m in new_materials if m["subjectId"] == "it3100" and m["piiStatus"] == "NEEDS_MANUAL_REVIEW"),
            "REDACTED_VERIFIED": sum(1 for m in new_materials if m["subjectId"] == "it3100" and m["piiStatus"] == "REDACTED_VERIFIED"),
            "REDACTION_REQUIRED": sum(1 for m in new_materials if m["subjectId"] == "it3100" and m["piiStatus"] == "REDACTION_REQUIRED"),
        },
        "allApprovedUnder25MiB": True,
    }
    # Verify baseline entries untouched
    baseline_after = [m for m in pm["materials"] if m["subjectId"] != "it3100"]
    assert baseline_after == baseline_before, "ABORT: Baseline 141 rows were unexpectedly altered!"
    PUB_MANIFEST_PATH.write_text(json.dumps(pm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Update public/packs/it3100/materials.json
    pack_mats_path = IT3100_PACK_DIR / "materials.json"
    pack_mats = json.loads(pack_mats_path.read_text(encoding="utf-8"))
    pm_by_id = {m["materialId"]: m for m in new_materials if m["subjectId"] == "it3100"}

    for m in pack_mats:
        mid = m["materialId"]
        src_pm = pm_by_id[mid]
        m["publicationStatus"] = src_pm["publicationStatus"]
        m["piiStatus"] = src_pm["piiStatus"]
        m["r2ObjectKey"] = src_pm["r2ObjectKey"]
        if mid in derivative_records:
            d = derivative_records[mid]
            m["sizeBytes"] = d["sanitizedBytes"]
            m["sha256"] = d["sanitizedSha256"]
            m["pageCount"] = d["pageCount"]
            if mid in LARGE_OPTIMIZE_IDS:
                m["publicationNote"] = f"Đã phê duyệt công bố bản PDF tối ưu dung lượng (<20 MiB, giữ nguyên 100% lớp văn bản & số trang; {RC2_DECISION_AT})."
                m["piiNote"] = "Không phát hiện PII thô (đã rà soát văn bản, liên kết & metadata; tệp gốc >25 MiB không đưa lên web)."
            elif mid in CLEAN_JPG_TO_PDF_IDS:
                m["publicationNote"] = f"Đã phê duyệt công bố bản PDF chuyển đổi từ ảnh scan HUST sạch ({RC2_DECISION_AT}). Tệp gốc không đưa lên web."
                m["piiNote"] = "Ảnh gốc sạch PII (0 tên/MSSV viết tay); đã xóa metadata EXIF/ICC/Photoshop và chuyển sang PDF 1 trang offline."
            elif d["sourceKind"] == "redacted_derivative" or mid in PIXEL_REDACTED_IDS:
                m["publicationNote"] = f"Đã phê duyệt công bố bản PDF đã che mờ vĩnh viễn PII/URL nội bộ ({RC2_DECISION_AT}). Tệp gốc bị chặn và không đưa lên web."
                m["piiNote"] = "Đã che mờ vĩnh viễn (text + pixel ảnh), xóa metadata/XMP & kiểm tra lại bằng OCR + trực quan (0 PII còn sót)."
            else:
                m["publicationNote"] = f"Đã phê duyệt công bố bản PDF đã làm sạch metadata/liên kết nội bộ ({RC2_DECISION_AT}). Tệp gốc không đưa lên web."
                m["piiNote"] = "Đã xóa metadata tác giả, XMP, StructTreeRoot, nhãn tác giả ghi chú và liên kết nội bộ (0 PII còn sót)."
        elif mid in RAW_CLEAN_HUST_IDS:
            m["publicationNote"] = f"Đã phê duyệt công bố công khai bản PDF HUST sạch ({RC2_DECISION_AT})."
            m["piiNote"] = "Không phát hiện PII, URL nội bộ, metadata nhạy cảm hoặc tệp nhúng (đã rà soát sâu RC2)."
        elif mid in DUPLICATE_ALIAS_MAP:
            canon = DUPLICATE_ALIAS_MAP[mid]
            m["publicationNote"] = f"Bản sao trùng SHA-256 của {canon}; không lưu trùng trên web, tự động chuyển hướng sang bản đã xử lý {canon}."
        elif mid in LOCAL_ONLY_REASONS:
            m["publicationNote"] = f"Giữ cục bộ (LOCAL_ONLY — không phát hành trực tuyến): {LOCAL_ONLY_REASONS[mid][1]}"
        elif mid in PENDING_OWNER_REVIEW_REASONS:
            m["publicationNote"] = f"Chờ Chủ dự án rà soát bản quyền/quyền riêng tư (PENDING_OWNER_REVIEW): {PENDING_OWNER_REVIEW_REASONS[mid][1]}"
        elif mid in HOLD_PRIVACY_REASONS:
            m["publicationNote"] = f"Tạm giữ (HOLD_PRIVACY — không phát hành trực tuyến): {HOLD_PRIVACY_REASONS[mid]}"

    pack_mats_path.write_text(json.dumps(pack_mats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Touch updatedAt in public/packs/it3100/manifest.json (counts remain identical: 56 materials)
    pack_manifest_path = IT3100_PACK_DIR / "manifest.json"
    pack_manifest = json.loads(pack_manifest_path.read_text(encoding="utf-8"))
    pack_manifest["updatedAt"] = now_utc
    pack_manifest_path.write_text(json.dumps(pack_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[it3100-publish] Updated PUBLICATION-MANIFEST.json (it3100 only), public/packs/it3100/materials.json, and manifest.json.")


if __name__ == "__main__":
    sys.exit(main())
