#!/opt/anaconda3/bin/python3
"""Read-only text, answer-marker, scanned-page, and figure extractor for CNPM IT3180/.

Produces deterministic artifacts strictly under:
  - .work/it3180/catalog.json
  - .work/it3180/texts/<slug>.txt
  - .work/it3180/scanned-pages.json
  - .work/it3180/answer-markers.json
  - .work/it3180/figures-index.json (when --extract-figures is passed)
  - public/figures/it3180/it3180-fig-<short>-p<page>-<seq>.png

STRICTLY READ-ONLY on `CNPM IT3180/` — preserves macOS APFS NFD raw paths for disk access
while normalizing Unicode to NFC for IDs, matching, and display.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Enforce single-threaded behavior (16 GB M1 Pro safety rule)
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import fitz  # PyMuPDF 1.28.0
from PIL import Image

fitz.TOOLS.mupdf_display_errors(False)

WORKSPACE_ROOT = Path.cwd()
SOURCE_DIR_NAME = "CNPM IT3180"
INVENTORY_PATH = WORKSPACE_ROOT / "docs" / "audit" / "SOURCE-INVENTORY.json"
WORK_DIR = WORKSPACE_ROOT / ".work" / "it3180"
TEXTS_DIR = WORK_DIR / "texts"
FIGURES_DIR = WORKSPACE_ROOT / "public" / "figures" / "it3180"

SCANNED_CHAR_THRESHOLD = 40

# Priority final exams / official final essay answer keys for selective Vision OCR (<= 30 pages total)
PRIORITY_OCR_MATERIAL_IDS = [
    "it3180-mat-066",  # cuối kì 20211 (23 scanned pages)
    "it3180-mat-070",  # phần tự luận cuối kì 20231 (2 scanned pages)
    "it3180-mat-079",  # đáp án phần tự luận cuối kì 20251 (3 scanned pages)
]
MAX_OCR_PAGES_PER_RUN = 30

# Material layout classification for accurate reading order & visual answer markers
AMC_TWO_COL_IDS = {"it3180-mat-076", "it3180-mat-080"}
MOODLE_LMS_IDS = {
    "it3180-mat-060",
    "it3180-mat-061",
    "it3180-mat-063",
    "it3180-mat-064",
    "it3180-mat-073",
}
RED_TEXT_EXAM_IDS = {
    "it3180-mat-065",
    "it3180-mat-081",
    "it3180-mat-082",
    "it3180-mat-083",
}
OPEN_EDX_IDS = {"it3180-mat-067", "it3180-mat-074"}
MS_FORMS_VECTOR_ID = "it3180-mat-071"
MAI_ANH_FORMS_ID = "it3180-mat-072"
TWO_COL_MIDTERM_ID = "it3180-mat-068"

# FontAwesome / Moodle UI navbar PUA glyphs to drop cleanly
MOODLE_NOISE_PUA = {
    "\uf015",  # home
    "\uf107",  # angle-down
    "\uf105",  # angle-right
    "\uf002",  # search
    "\uf007",  # user
    "\uf0f3",  # bell
    "\uf075",  # comment
    "\ue682",  # sidebar icon
    "\uf09a",  # facebook
    "\uf0d2",  # pinterest
    "\uf17e",  # skype
    "\uf0d5",  # google-plus
    "\uf0c9",  # bars
    "\uf070",  # eye-slash
    "\uf06e",  # eye
    "\uf059",  # question-circle
    "\uf024",  # flag
    "\uf11d",  # flag-o
    "\uf119",  # ms-forms icon
    "\uf0d7",  # caret-down
    "\uf0da",  # caret-right
    "\uf14a",  # check-square
    "\uf096",  # square-o
    "\uf00e",  # search-plus
    "\uf010",  # search-minus
    "\uf044",  # edit
    "\uf013",  # cog
}

# PII redaction regexes (applied strictly to text output; raw values never logged)
RE_STUDENT_EMAIL = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@(?:sis\.hust\.edu\.vn|gmail\.com|yahoo\.com|outlook\.com|hotmail\.com)\b",
    re.IGNORECASE,
)
RE_FORMS_TOKEN = re.compile(
    r"(https?://forms\.office\.com/[^\s]*?[?&]id=)([A-Za-z0-9_\-…\.]{12,})",
    re.IGNORECASE,
)
RE_MOODLE_ATTEMPT = re.compile(
    r"(https?://[^\s]*?(?:lms|hust|soict)[^\s]*?[?&]attempt=)(\d+)",
    re.IGNORECASE,
)
RE_SESSKEY = re.compile(r"([?&](?:sesskey|token|auth)=)([^&\s]+)", re.IGNORECASE)
RE_MSSV_LABEL = re.compile(
    r"((?:MSSV|Mã\s*số\s*SV|Mã\s*SV|Student\s*ID)\s*[:\-–]\s*)(\d{8})\b",
    re.IGNORECASE,
)
RE_HUST_MSSV_IN_EMAIL_HANDLE = re.compile(r"\b[A-Z]{2,12}\.[A-Z]{1,4}\d{6,8}\b")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def slugify_ascii(text: str) -> str:
    s = nfc(text).replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = s.strip("-")
    return re.sub(r"-{2,}", "-", s)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def snapshot_source_tree(root: str) -> list[tuple[str, int, int]]:
    snap: list[tuple[str, int, int]] = []
    for dp, dns, fns in os.walk(root):
        dns.sort()
        fns.sort()
        for fn in fns:
            p = os.path.join(dp, fn)
            st = os.stat(p)
            snap.append((p, st.st_size, st.st_mtime_ns))
    return snap


def redact_pii(text: str) -> tuple[str, dict[str, int]]:
    counts: Counter[str] = Counter()

    def _sub(pattern: re.Pattern[str], repl: Any, key: str, s: str) -> str:
        out, n = pattern.subn(repl, s)
        if n:
            counts[key] += n
        return out

    s = text
    s = _sub(RE_STUDENT_EMAIL, "[REDACTED_EMAIL]", "student_emails", s)
    s = _sub(RE_FORMS_TOKEN, r"\1[REDACTED_TOKEN]", "forms_tokens", s)
    s = _sub(RE_MOODLE_ATTEMPT, r"\1[REDACTED_ATTEMPT]", "moodle_attempt_ids", s)
    s = _sub(RE_SESSKEY, r"\1[REDACTED_TOKEN]", "auth_tokens", s)
    s = _sub(RE_MSSV_LABEL, r"\1[REDACTED_MSSV]", "labeled_mssv", s)
    s = _sub(RE_HUST_MSSV_IN_EMAIL_HANDLE, "[REDACTED_STUDENT_HANDLE]", "student_handles", s)
    return s, dict(counts)


def clean_zw_and_ws(s: str) -> str:
    s = s.replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", s).strip()


def rgb_from_int(color_int: int) -> tuple[int, int, int]:
    return (color_int >> 16) & 255, (color_int >> 8) & 255, color_int & 255


def is_strong_red(color_int: int) -> bool:
    r, g, b = rgb_from_int(color_int)
    return r >= 180 and g <= 60 and b <= 60


def is_strong_green(color_int: int) -> bool:
    r, g, b = rgb_from_int(color_int)
    return g >= 110 and r <= 80 and b <= 80


def get_subfolder_group(rel_nfc: str) -> str:
    parts = rel_nfc.split("/")
    if len(parts) <= 2:
        return "(root)"
    return parts[1] + "/"


def load_inventory() -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    if not INVENTORY_PATH.exists():
        return {}, []
    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    by_nfc_path: dict[str, dict[str, Any]] = {}
    for item in data.get("files", []):
        if item.get("subjectId") == "it3180":
            by_nfc_path[nfc(item["relativePath"])] = item
    ndups = [g for g in data.get("nearDuplicateGroups", []) if g.get("subjectId") == "it3180"]
    return by_nfc_path, ndups


def get_non_tiny_images_info(pg: fitz.Page) -> list[dict[str, Any]]:
    seen_xrefs: set[int] = set()
    infos: list[dict[str, Any]] = []
    pw, ph = pg.rect.width, pg.rect.height
    for img in pg.get_images(full=True):
        xref = img[0]
        w, h = img[2], img[3]
        if w < 100 or h < 60:
            continue
        if xref in seen_xrefs:
            continue
        seen_xrefs.add(xref)
        rects = pg.get_image_rects(xref)
        if not rects:
            continue
        r = rects[0]
        if r.width < 40 or r.height < 25:
            continue
        coverage = (r.width * r.height) / max(pw * ph, 1.0)
        infos.append({
            "xref": xref,
            "pxWidth": w,
            "pxHeight": h,
            "rect": [round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)],
            "coverage": round(coverage, 3),
        })
    return infos


def extract_page_amc_two_col(
    pg: fitz.Page,
    page_num: int,
    marker_records: list[dict[str, Any]],
) -> tuple[str, dict[str, int]]:
    """Extract 2-column AMC LaTeX PDF (`076`, `080`) with solid-black option box detection."""
    raw_txt = pg.get_text("text")
    marker_counts: Counter[str] = Counter()

    if "PHIẾU TRẢ" in raw_txt and ("MSSV" in raw_txt or "Mã số" in raw_txt):
        return clean_lines_plain(raw_txt), dict(marker_counts)

    pw = pg.rect.width
    mid_x = pw / 2.0

    # Collect solid-black AMC option boxes (6..12pt square, y > 85 to skip top binary barcode)
    black_boxes: list[fitz.Rect] = []
    for dr in pg.get_drawings():
        r = dr["rect"]
        fc = dr.get("fill")
        if r.y0 > 85 and 5.5 <= r.width <= 13.0 and 5.5 <= r.height <= 13.0 and fc is not None:
            if len(fc) == 3 and max(fc) <= 0.08:
                black_boxes.append(r)
            elif len(fc) == 1 and fc[0] <= 0.08:
                black_boxes.append(r)

    # Skip continuation bubble-sheet pages (e.g. `076` p.15: 68 grid bubbles, 0 question stems)
    if len(black_boxes) >= 20 and not re.search(r"(?:Câu|Question)\s+\d+\s*:", raw_txt):
        return "[AMC_ANSWER_SHEET_GRID_PAGE]\n" + clean_lines_plain(raw_txt), dict(marker_counts)

    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)

    # Flatten lines with bbox and column assignment
    header_lines: list[tuple[float, float, str]] = []
    left_lines: list[tuple[float, float, str]] = []
    right_lines: list[tuple[float, float, str]] = []
    matched_boxes: set[int] = set()

    def build_line_with_amc_boxes(spans: list[dict[str, Any]], lbbox: tuple[float, float, float, float]) -> str:
        # Handle inline horizontal options (e.g. `A 1 và 2   B 2 và 3` on same y row!)
        pieces: list[str] = []
        for s in spans:
            t = s["text"].replace("\u200b", "").replace("\xa0", " ")
            if not t:
                continue
            sx0, sy0, sx1, sy1 = s["bbox"]
            s_xc = (sx0 + sx1) / 2.0
            s_yc = (sy0 + sy1) / 2.0
            st = t.strip()
            marked = False
            if st in {"A", "B", "C", "D", "E", "F"} or re.match(r"^[A-F]\b", st):
                for bi, br in enumerate(black_boxes):
                    if bi in matched_boxes:
                        continue
                    b_xc = (br.x0 + br.x1) / 2.0
                    b_yc = (br.y0 + br.y1) / 2.0
                    # AMC places the option letter A/B/C/D centered inside the 8.6x8.6pt square box
                    if abs(b_yc - s_yc) <= 6.0 and (br.x0 - 2.5 <= sx0 <= br.x1 + 2.5) and abs(b_xc - sx0) <= 6.5:
                        marked = True
                        matched_boxes.add(bi)
                        break
            if marked:
                marker_counts["amc_filled_correct"] += 1
                pieces.append(f"[MARKED:amc_filled_correct] {t}")
                # Extract nearby short option text for answer-markers.json
                col_limit = mid_x - 8 if sx0 < mid_x else pw - 20
                clip = fitz.Rect(sx0 - 2, sy0 - 2, min(sx0 + 260, col_limit), sy1 + 3)
                opt_preview = clean_zw_and_ws(pg.get_text("text", clip=clip))
                marker_records.append({
                    "page": page_num,
                    "type": "amc_filled_correct",
                    "reliability": "official_amc_corrected_box",
                    "letter": st[0],
                    "x": round(sx0, 1),
                    "y": round(sy0, 1),
                    "preview": opt_preview[:120],
                })
            else:
                pieces.append(t)
        return re.sub(r"[ \t]+", " ", "".join(pieces)).strip()

    # Check if two spans on same horizontal y belong to left vs right column (rare)
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            spans = l.get("spans", [])
            if not spans:
                continue
            lx0, ly0, lx1, ly1 = l["bbox"]
            if ly0 < 78:
                txt = clean_zw_and_ws("".join(s["text"] for s in spans))
                if txt and txt not in {"y"}:
                    header_lines.append((ly0, lx0, txt))
                continue
            # Split spans by mid_x if line crosses center gutter
            l_spans = [s for s in spans if (s["bbox"][0] + s["bbox"][2]) / 2.0 < mid_x]
            r_spans = [s for s in spans if (s["bbox"][0] + s["bbox"][2]) / 2.0 >= mid_x]
            if l_spans:
                t = build_line_with_amc_boxes(l_spans, l["bbox"])
                if t:
                    left_lines.append((ly0, l_spans[0]["bbox"][0], t))
            if r_spans:
                t = build_line_with_amc_boxes(r_spans, l["bbox"])
                if t:
                    right_lines.append((ly0, r_spans[0]["bbox"][0], t))

    # Fallback: if any black box was missed (e.g. letter inside box rendered as path/white glyph without text span)
    for bi, br in enumerate(black_boxes):
        if bi in matched_boxes:
            continue
        col_limit = mid_x - 8 if br.x0 < mid_x else pw - 20
        yc = (br.y0 + br.y1) / 2.0
        clip = fitz.Rect(br.x0 - 2, yc - 5.5, min(br.x0 + 260, col_limit), yc + 5.5)
        opt_preview = clean_zw_and_ws(pg.get_text("text", clip=clip))
        if not opt_preview:
            continue
        marker_counts["amc_filled_correct"] += 1
        marker_records.append({
            "page": page_num,
            "type": "amc_filled_correct",
            "reliability": "official_amc_corrected_box",
            "letter": opt_preview[0] if opt_preview[:1] in "ABCDEF" else "?",
            "x": round(br.x0, 1),
            "y": round(br.y0, 1),
            "preview": opt_preview[:120],
            "fallbackClip": True,
        })
        target = left_lines if br.x0 < mid_x else right_lines
        # Attach inline marker to nearest line in y
        best_i = None
        best_dy = 999.0
        for idx, (ly, lx, lt) in enumerate(target):
            dy = abs(ly - br.y0)
            if dy < best_dy and dy <= 6.0 and abs(lx - br.x0) <= 180.0:
                best_dy = dy
                best_i = idx
        if best_i is not None:
            ly, lx, lt = target[best_i]
            if "[MARKED:amc_filled_correct]" not in lt:
                target[best_i] = (ly, lx, f"[MARKED:amc_filled_correct] {lt}")

    def merge_same_row(rows: list[tuple[float, float, str]]) -> list[str]:
        rows.sort(key=lambda item: (round(item[0], 1), item[1]))
        merged: list[str] = []
        i = 0
        while i < len(rows):
            y0, x0, txt = rows[i]
            parts = [(x0, txt)]
            j = i + 1
            while j < len(rows) and abs(rows[j][0] - y0) <= 3.0:
                parts.append((rows[j][1], rows[j][2]))
                j += 1
            parts.sort(key=lambda p: p[0])
            line_str = "   ".join(p[1] for p in parts) if len(parts) > 1 else parts[0][1]
            # Normalize accidental duplicate space
            merged.append(line_str.strip())
            i = j
        return merged

    out_parts: list[str] = []
    if header_lines:
        out_parts.extend(merge_same_row(header_lines))
    if left_lines:
        out_parts.append("--- COL 1 ---")
        out_parts.extend(merge_same_row(left_lines))
    if right_lines:
        out_parts.append("--- COL 2 ---")
        out_parts.extend(merge_same_row(right_lines))
    return "\n".join(out_parts), dict(marker_counts)


def extract_page_moodle(pg: fitz.Page) -> tuple[str, dict[str, int]]:
    """Extract HUST Moodle LMS PDF (`060`, `061`, `063`, `064`, `073`) pairing left sidebar Question box with body."""
    marker_counts: Counter[str] = Counter()
    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)

    # Sort blocks by vertical slot using top y0 so sidebar `Question N` sits directly above its stem!
    rows: list[tuple[float, float, str]] = []
    for b in d.get("blocks", []):
        b_lines: list[tuple[float, float, str]] = []
        for l in b.get("lines", []):
            parts: list[str] = []
            for s in l.get("spans", []):
                t = s["text"]
                if not t:
                    continue
                if "\uf00c" in t:
                    cnt = t.count("\uf00c")
                    marker_counts["moodle_check"] += cnt
                    t = t.replace("\uf00c", " [MARKED:moodle_check] ")
                if "\uf00d" in t:
                    cnt = t.count("\uf00d")
                    marker_counts["moodle_cross"] += cnt
                    t = t.replace("\uf00d", " [MARKED:moodle_cross] ")
                # Strip navbar/icon PUA noise
                t = "".join(ch for ch in t if ch not in MOODLE_NOISE_PUA)
                parts.append(t)
            lt = clean_zw_and_ws("".join(parts))
            if lt:
                b_lines.append((l["bbox"][1], l["bbox"][0], lt))
        if b_lines:
            bx0, by0 = b["bbox"][0], b["bbox"][1]
            # Collapse sidebar block into compact single header line if narrow left column
            joined = "\n".join(x[2] for x in b_lines)
            if bx0 < 155 and b["bbox"][2] < 210 and ("Question " in joined or "Câu hỏi " in joined or "Mark " in joined or "Điểm " in joined or "Not yet answered" in joined or "Correct" in joined or "Incorrect" in joined or "Flag question" in joined):
                compact = " | ".join(x[2] for x in b_lines)
                rows.append((by0 - 4.0, bx0, f"[{compact}]"))
            else:
                for ly, lx, lt in b_lines:
                    rows.append((ly, lx, lt))

    rows.sort(key=lambda r: (round(r[0] / 3.0), r[1]))
    # Merge inline option labels or short split lines on identical y within body
    out: list[str] = []
    i = 0
    while i < len(rows):
        y, x, t = rows[i]
        if t.startswith("["):
            out.append(t)
            i += 1
            continue
        grp = [(x, t)]
        j = i + 1
        while j < len(rows) and not rows[j][2].startswith("[") and abs(rows[j][0] - y) <= 2.5:
            grp.append((rows[j][1], rows[j][2]))
            j += 1
        grp.sort(key=lambda g: g[0])
        out.append(" ".join(g[1] for g in grp))
        i = j
    return "\n".join(out), dict(marker_counts)


def extract_page_red_text_exam(
    pg: fitz.Page,
    page_num: int,
    marker_records: list[dict[str, Any]],
) -> tuple[str, dict[str, int]]:
    """Extract PDFs with student-colored `#ff0000` red marks (`065`, `081`, `082`, `083`)."""
    marker_counts: Counter[str] = Counter()
    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    out: list[str] = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            raw_parts: list[str] = []
            red_chars = 0
            total_chars = 0
            for s in l.get("spans", []):
                t = s["text"].replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
                if not t:
                    continue
                raw_parts.append(t)
                vis = t.strip()
                if vis:
                    total_chars += len(vis)
                    if is_strong_red(s["color"]):
                        red_chars += len(vis)
            line_txt = re.sub(r"[ \t]+", " ", "".join(raw_parts)).strip()
            if not line_txt:
                continue
            if red_chars > 0:
                tag = "red" if red_chars >= max(4, int(total_chars * 0.4)) else "red_prefix"
                marker_counts[tag] += 1
                out.append(f"[MARKED:{tag}] {line_txt}")
                marker_records.append({
                    "page": page_num,
                    "type": tag,
                    "reliability": "student_red_text_provisional",
                    "redChars": red_chars,
                    "totalChars": total_chars,
                    "preview": line_txt[:120],
                })
            else:
                out.append(line_txt)
    return "\n".join(out), dict(marker_counts)


def extract_page_ms_forms_071(
    pg: fitz.Page,
    page_num: int,
    marker_records: list[dict[str, Any]],
) -> tuple[str, dict[str, int]]:
    """Extract `it3180-mat-071` (`quiz 100 câu.pdf`): p.1-48 vector MS Forms + p.49-103 raster OCR layer."""
    marker_counts: Counter[str] = Counter()
    # Check if this page is a full-page raster scan (pages 49..103)
    imgs = pg.get_images(full=True)
    is_raster_page = any(max(im[2], im[3]) >= 1500 for im in imgs)

    # Collect selected gray radio/checkbox vector shapes (`fill ≈ 0.74`) on vector pages
    selected_ys: list[float] = []
    if not is_raster_page:
        for dr in pg.get_drawings():
            r = dr["rect"]
            fc = dr.get("fill")
            if fc and len(fc) == 3 and 12.0 <= r.width <= 18.0 and 12.0 <= r.height <= 18.0 and r.x0 < 110:
                if 0.65 <= fc[0] <= 0.82 and abs(fc[0] - fc[1]) < 0.05 and abs(fc[1] - fc[2]) < 0.05:
                    selected_ys.append((r.y0 + r.y1) / 2.0)
            # Also handle dark-checked checkboxes (green/blue/teal/gray)
            elif fc and len(fc) == 3 and 12.0 <= r.width <= 18.0 and 12.0 <= r.height <= 18.0 and r.x0 < 110:
                if fc[0] < 0.55 and (fc[1] > 0.35 or fc[2] > 0.45):
                    selected_ys.append((r.y0 + r.y1) / 2.0)

    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    lines: list[tuple[float, float, float, str]] = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            t = clean_zw_and_ws("".join(s["text"] for s in l.get("spans", [])))
            if t:
                ly0, ly1 = l["bbox"][1], l["bbox"][3]
                lines.append((ly0, (ly0 + ly1) / 2.0, l["bbox"][0], t))
    lines.sort(key=lambda item: (round(item[0], 1), item[2]))

    used_sel: set[int] = set()
    out: list[str] = []
    if is_raster_page:
        out.append("[LAYOUT:RASTER_MS_FORMS_OCR_LAYER]")
    for ly0, lyc, lx0, t in lines:
        matched = False
        if not is_raster_page and lx0 >= 75:
            for si, sy in enumerate(selected_ys):
                if si in used_sel:
                    continue
                if abs(sy - lyc) <= 10.0:
                    matched = True
                    used_sel.add(si)
                    break
        if matched:
            marker_counts["selected_radio"] += 1
            out.append(f"[MARKED:selected_radio] {t}")
            marker_records.append({
                "page": page_num,
                "type": "selected_radio",
                "reliability": "ms_forms_selected_pair_with_correct_flag",
                "y": round(ly0, 1),
                "preview": t[:120],
            })
        else:
            out.append(t)
    return "\n".join(out), dict(marker_counts)


def extract_page_mai_anh_072(
    pg: fitz.Page,
    page_num: int,
    marker_records: list[dict[str, Any]],
) -> tuple[str, dict[str, int]]:
    """Extract `it3180-mat-072` (`quiz cô Mai Anh.pdf`) with Forms PUA check/cross, radio dot & Ink annots."""
    marker_counts: Counter[str] = Counter()
    # Selected inner radio dot: gray ~0.46, size ~7..10pt
    selected_ys: list[float] = []
    for dr in pg.get_drawings():
        r = dr["rect"]
        fc = dr.get("fill")
        if fc and len(fc) == 3 and 5.5 <= r.width <= 11.0 and 5.5 <= r.height <= 11.0 and r.x0 < 130:
            if 0.25 <= fc[0] <= 0.58 and abs(fc[0] - fc[1]) < 0.06 and abs(fc[1] - fc[2]) < 0.06:
                selected_ys.append((r.y0 + r.y1) / 2.0)

    ink_rects = [a.rect for a in (pg.annots() or []) if a.type[1] == "Ink"]

    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    lines: list[tuple[float, float, float, str]] = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            parts: list[str] = []
            for s in l.get("spans", []):
                t = s["text"]
                if "\uf116" in t:
                    marker_counts["forms_check"] += t.count("\uf116")
                    t = t.replace("\uf116", " [MARKED:forms_check] ")
                if "\uf129" in t:
                    marker_counts["forms_cross"] += t.count("\uf129")
                    t = t.replace("\uf129", " [MARKED:forms_cross] ")
                t = "".join(ch for ch in t if ch not in MOODLE_NOISE_PUA)
                parts.append(t)
            lt = clean_zw_and_ws("".join(parts))
            if lt:
                ly0, ly1 = l["bbox"][1], l["bbox"][3]
                lines.append((ly0, (ly0 + ly1) / 2.0, l["bbox"][0], lt))
    lines.sort(key=lambda item: (round(item[0], 1), item[2]))

    used_sel: set[int] = set()
    used_ink: set[int] = set()
    out: list[str] = []
    for ly0, lyc, lx0, t in lines:
        tags: list[str] = []
        for si, sy in enumerate(selected_ys):
            if si not in used_sel and abs(sy - lyc) <= 9.0:
                tags.append("[MARKED:selected_radio]")
                marker_counts["selected_radio"] += 1
                used_sel.add(si)
                break
        for ii, ir in enumerate(ink_rects):
            if ii not in used_ink and (ir.y0 - 4 <= lyc <= ir.y1 + 4):
                tags.append("[MARKED:ink_annot]")
                marker_counts["ink_annot"] += 1
                used_ink.add(ii)
                break
        if "[MARKED:forms_check]" in t:
            marker_records.append({
                "page": page_num,
                "type": "forms_check",
                "reliability": "embedded_forms_check",
                "y": round(ly0, 1),
                "preview": t[:120],
            })
        prefix = (" ".join(tags) + " ") if tags else ""
        out.append(f"{prefix}{t}")
    return "\n".join(out), dict(marker_counts)


def extract_page_open_edx(
    pg: fitz.Page,
    page_num: int,
    marker_records: list[dict[str, Any]],
) -> tuple[str, dict[str, int]]:
    """Extract Open edX MOOC `daotao.ai` exam PDFs (`067`, `074`) sorted top-to-bottom + blue radio + Ink annots."""
    marker_counts: Counter[str] = Counter()
    blue_ys: list[float] = []
    for dr in pg.get_drawings():
        r = dr["rect"]
        fc = dr.get("fill")
        if fc and len(fc) == 3 and 5.0 <= r.width <= 16.0 and 5.0 <= r.height <= 16.0 and r.x0 < 120:
            # Blue #0075ff selected radio/checkbox
            if fc[2] > 0.75 and fc[0] < 0.25 and 0.25 < fc[1] < 0.70:
                blue_ys.append((r.y0 + r.y1) / 2.0)

    ink_rects = [a.rect for a in (pg.annots() or []) if a.type[1] == "Ink" and max(a.rect.width, a.rect.height) >= 8]

    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    lines: list[tuple[float, float, float, str]] = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            raw = "".join(ch for s in l.get("spans", []) for ch in s["text"] if ch not in MOODLE_NOISE_PUA)
            lt = clean_zw_and_ws(raw)
            if lt:
                ly0, ly1 = l["bbox"][1], l["bbox"][3]
                lines.append((ly0, (ly0 + ly1) / 2.0, l["bbox"][0], lt))
    lines.sort(key=lambda item: (round(item[0], 1), item[2]))

    used_blue: set[int] = set()
    used_ink: set[int] = set()
    out: list[str] = []
    for ly0, lyc, lx0, t in lines:
        tags: list[str] = []
        for bi, by in enumerate(blue_ys):
            if bi not in used_blue and abs(by - lyc) <= 10.0 and lx0 >= 45:
                tags.append("[MARKED:selected_radio_blue]")
                marker_counts["selected_radio_blue"] += 1
                used_blue.add(bi)
                marker_records.append({
                    "page": page_num,
                    "type": "selected_radio_blue",
                    "reliability": "ungraded_student_submission_unverified",
                    "y": round(ly0, 1),
                    "preview": t[:120],
                })
                break
        for ii, ir in enumerate(ink_rects):
            if ii not in used_ink and (ir.y0 - 6 <= lyc <= ir.y1 + 6):
                tags.append("[MARKED:ink_annot]")
                marker_counts["ink_annot"] += 1
                used_ink.add(ii)
                marker_records.append({
                    "page": page_num,
                    "type": "ink_annot",
                    "reliability": "student_handdrawn_ink_unverified",
                    "y": round(ly0, 1),
                    "preview": t[:120],
                })
                break
        prefix = (" ".join(tags) + " ") if tags else ""
        out.append(f"{prefix}{t}")
    return "\n".join(out), dict(marker_counts)


def extract_page_two_col_generic(pg: fitz.Page) -> tuple[str, dict[str, int]]:
    """Extract 2-column landscape midterm `it3180-mat-068` cleanly."""
    pw = pg.rect.width
    mid_x = pw * 0.49
    d = pg.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    left: list[tuple[float, float, str]] = []
    right: list[tuple[float, float, str]] = []
    wide: list[tuple[float, float, str]] = []
    for b in d.get("blocks", []):
        for l in b.get("lines", []):
            t = clean_zw_and_ws("".join(s["text"] for s in l.get("spans", [])))
            if not t:
                continue
            lx0, ly0, lx1, _ = l["bbox"]
            if lx0 < mid_x - 30 and lx1 > mid_x + 40:
                wide.append((ly0, lx0, t))
            elif (lx0 + lx1) / 2.0 < mid_x:
                left.append((ly0, lx0, t))
            else:
                right.append((ly0, lx0, t))
    if len(wide) > max(len(left), len(right)):
        all_lines = sorted(wide + left + right, key=lambda r: (round(r[0], 1), r[1]))
        return "\n".join(r[2] for r in all_lines), {}
    left.sort(key=lambda r: (round(r[0], 1), r[1]))
    right.sort(key=lambda r: (round(r[0], 1), r[1]))
    wide.sort(key=lambda r: (round(r[0], 1), r[1]))
    out: list[str] = []
    if wide:
        out.extend(r[2] for r in wide)
    if left:
        out.append("--- COL 1 ---")
        out.extend(r[2] for r in left)
    if right:
        out.append("--- COL 2 ---")
        out.extend(r[2] for r in right)
    return "\n".join(out), {}


def clean_lines_plain(raw_txt: str) -> str:
    out: list[str] = []
    for line in raw_txt.splitlines():
        s = clean_zw_and_ws(line)
        if s:
            out.append(s)
    return "\n".join(out)


def extract_pdf_text(
    raw_path: str,
    material_id: str,
    is_slide: bool,
) -> dict[str, Any]:
    doc = fitz.open(raw_path)
    page_count = len(doc)
    page_blocks: list[str] = []
    scanned_pages: list[int] = []
    zero_char_pages: list[int] = []
    total_chars = 0
    total_markers: Counter[str] = Counter()
    total_redactions: Counter[str] = Counter()
    marker_records: list[dict[str, Any]] = []
    page_image_summary: dict[str, list[dict[str, Any]]] = {}

    for pi in range(page_count):
        pg = doc[pi]
        pnum = pi + 1
        img_infos = [] if is_slide else get_non_tiny_images_info(pg)
        if img_infos:
            page_image_summary[str(pnum)] = img_infos

        if material_id in AMC_TWO_COL_IDS:
            ptxt, mcnt = extract_page_amc_two_col(pg, pnum, marker_records)
        elif material_id in MOODLE_LMS_IDS:
            ptxt, mcnt = extract_page_moodle(pg)
        elif material_id in RED_TEXT_EXAM_IDS:
            ptxt, mcnt = extract_page_red_text_exam(pg, pnum, marker_records)
        elif material_id == MS_FORMS_VECTOR_ID:
            ptxt, mcnt = extract_page_ms_forms_071(pg, pnum, marker_records)
        elif material_id == MAI_ANH_FORMS_ID:
            ptxt, mcnt = extract_page_mai_anh_072(pg, pnum, marker_records)
        elif material_id in OPEN_EDX_IDS:
            ptxt, mcnt = extract_page_open_edx(pg, pnum, marker_records)
        elif material_id == TWO_COL_MIDTERM_ID:
            ptxt, mcnt = extract_page_two_col_generic(pg)
        else:
            ptxt = clean_lines_plain(pg.get_text("text"))
            mcnt = {}

        # Measure raw non-tag char length before markers for scanned detection
        raw_plain_len = len(clean_zw_and_ws(pg.get_text("text")))
        if raw_plain_len == 0:
            zero_char_pages.append(pnum)
        if raw_plain_len < SCANNED_CHAR_THRESHOLD:
            scanned_pages.append(pnum)

        ptxt_redacted, rcnt = redact_pii(ptxt)
        total_redactions.update(rcnt)
        total_markers.update(mcnt)
        total_chars += len(ptxt_redacted)

        header = f"=== PAGE {pnum} ==="
        if img_infos:
            sizes_str = ", ".join(f"{im['pxWidth']}x{im['pxHeight']}" for im in img_infos[:6])
            header += f"\n[IMAGES_ON_PAGE: {len(img_infos)} ({sizes_str})]"
        if raw_plain_len < SCANNED_CHAR_THRESHOLD and not is_slide:
            header += f"\n[SCANNED_PAGE: raw_chars={raw_plain_len}]"

        page_blocks.append(f"{header}\n{ptxt_redacted}".rstrip())

    doc.close()
    return {
        "pageCount": page_count,
        "totalChars": total_chars,
        "scannedPages": scanned_pages,
        "zeroCharPages": zero_char_pages,
        "markerCounts": dict(total_markers),
        "markerRecords": marker_records,
        "redactionCounts": dict(total_redactions),
        "pageImageSummary": page_image_summary,
        "fullText": "\n\n".join(page_blocks) + "\n",
    }


SWIFT_VISION_OCR_SOURCE = r"""
import Foundation
import PDFKit
import Vision
import AppKit

struct OcrPageOut: Encodable {
    let page: Int
    let text: String
    let lineCount: Int
    let avgConfidence: Float
}

guard CommandLine.arguments.count >= 4 else {
    fputs("Usage: vision_ocr <pdfPath> <dpi> <commaPages>\n", stderr)
    exit(2)
}

let pdfPath = CommandLine.arguments[1]
let dpi = CGFloat(Double(CommandLine.arguments[2]) ?? 180.0)
let pages = CommandLine.arguments[3]
    .split(separator: ",")
    .compactMap { Int($0.trimmingCharacters(in: .whitespaces)) }

let url = URL(fileURLWithPath: pdfPath)
guard let doc = PDFDocument(url: url) else {
    fputs("ERROR: Failed to open PDF: \(pdfPath)\n", stderr)
    exit(1)
}

let scale = dpi / 72.0
var results: [OcrPageOut] = []

for pageNum in pages {
    autoreleasepool {
        guard pageNum >= 1, pageNum <= doc.pageCount, let page = doc.page(at: pageNum - 1) else {
            return
        }
        let media = page.bounds(for: .mediaBox)
        let w = max(1, Int(media.width * scale))
        let h = max(1, Int(media.height * scale))
        let colorSpace = CGColorSpaceCreateDeviceRGB()
        let bitmapInfo = CGImageAlphaInfo.premultipliedLast.rawValue
        guard let ctx = CGContext(
            data: nil,
            width: w,
            height: h,
            bitsPerComponent: 8,
            bytesPerRow: 0,
            space: colorSpace,
            bitmapInfo: bitmapInfo
        ) else {
            return
        }
        ctx.setFillColor(red: 1.0, green: 1.0, blue: 1.0, alpha: 1.0)
        ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
        ctx.scaleBy(x: scale, y: scale)
        ctx.translateBy(x: -media.origin.x, y: -media.origin.y)
        page.draw(with: .mediaBox, to: ctx)

        guard let cgImg = ctx.makeImage() else {
            return
        }

        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        req.recognitionLanguages = ["vi-VT", "en-US"]
        req.usesLanguageCorrection = true

        let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
        do {
            try handler.perform([req])
            let obs = req.results ?? []
            // Sort top-to-bottom (Vision origin is bottom-left!), then left-to-right
            let sorted = obs.sorted { a, b in
                let ay = 1.0 - a.boundingBox.midY
                let by = 1.0 - b.boundingBox.midY
                if abs(ay - by) > 0.012 {
                    return ay < by
                }
                return a.boundingBox.minX < b.boundingBox.minX
            }
            var lines: [String] = []
            var confSum: Float = 0.0
            for o in sorted {
                if let top = o.topCandidates(1).first {
                    lines.append(top.string)
                    confSum += top.confidence
                }
            }
            let avgConf: Float = lines.isEmpty ? 0.0 : confSum / Float(lines.count)
            results.append(OcrPageOut(
                page: pageNum,
                text: lines.joined(separator: "\n"),
                lineCount: lines.count,
                avgConfidence: (avgConf * 1000).rounded() / 1000
            ))
        } catch {
            fputs("OCR error p\(pageNum): \(error)\n", stderr)
            results.append(OcrPageOut(page: pageNum, text: "", lineCount: 0, avgConfidence: 0.0))
        }
    }
}

let enc = JSONEncoder()
enc.outputFormatting = [.withoutEscapingSlashes]
if let data = try? enc.encode(results), let s = String(data: data, encoding: .utf8) {
    print(s)
}
"""


def run_priority_vision_ocr(
    catalog_entries: list[dict[str, Any]],
    dpi: int = 180,
) -> dict[str, Any]:
    """Compile a tiny single-process Swift Vision OCR helper and run <= 30 priority final exam pages."""
    ocr_plan: list[tuple[dict[str, Any], list[int]]] = []
    planned_total = 0
    for mid in PRIORITY_OCR_MATERIAL_IDS:
        entry = next((e for e in catalog_entries if e["materialId"] == mid), None)
        if not entry:
            continue
        sp = entry["scannedPages"]
        if not sp:
            continue
        take = sp[: max(0, MAX_OCR_PAGES_PER_RUN - planned_total)]
        if take:
            ocr_plan.append((entry, take))
            planned_total += len(take)

    if not ocr_plan:
        return {"ran": False, "totalPagesOcrd": 0, "files": []}

    summary_files: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="it3180_vision_ocr_") as tmp:
        swift_src = Path(tmp) / "vision_ocr.swift"
        swift_bin = Path(tmp) / "vision_ocr"
        swift_src.write_text(SWIFT_VISION_OCR_SOURCE, encoding="utf-8")
        subprocess.run(
            ["swiftc", "-O", str(swift_src), "-o", str(swift_bin)],
            check=True,
        )

        for entry, pages in ocr_plan:
            raw_path = entry["rawPath"]
            pages_arg = ",".join(str(p) for p in pages)
            proc = subprocess.run(
                [str(swift_bin), raw_path, str(dpi), pages_arg],
                capture_output=True,
                text=True,
                check=True,
            )
            ocr_rows = json.loads(proc.stdout)
            ocr_by_page = {r["page"]: r for r in ocr_rows}

            txt_path = WORKSPACE_ROOT / entry["textFile"]
            content = txt_path.read_text(encoding="utf-8")
            page_chunks = re.split(r"(?=^=== PAGE \d+ ===$)", content, flags=re.MULTILINE)
            new_chunks: list[str] = []
            ocr_chars_added = 0
            redaction_delta: Counter[str] = Counter()

            for ch in page_chunks:
                m = re.match(r"^=== PAGE (\d+) ===", ch)
                if not m:
                    if ch.strip():
                        new_chunks.append(ch.rstrip())
                    continue
                pnum = int(m.group(1))
                if pnum in ocr_by_page:
                    row = ocr_by_page[pnum]
                    ocr_txt, rcnt = redact_pii(clean_lines_plain(row["text"]))
                    redaction_delta.update(rcnt)
                    ocr_chars_added += len(ocr_txt)
                    # Keep image metadata line if present
                    meta_lines = [
                        ln for ln in ch.splitlines()[1:]
                        if ln.startswith("[IMAGES_ON_PAGE:")
                    ]
                    header_lines = [
                        f"=== PAGE {pnum} [OCR:vision-vi-VT conf={row['avgConfidence']:.3f}] ===",
                        *meta_lines,
                    ]
                    new_chunks.append("\n".join(header_lines) + "\n" + ocr_txt)
                else:
                    new_chunks.append(ch.rstrip())

            txt_path.write_text("\n\n".join(new_chunks) + "\n", encoding="utf-8")
            entry["ocrPagesCompleted"] = pages
            entry["ocrCharsAdded"] = ocr_chars_added
            entry["totalCharsAfterOcr"] = entry["totalChars"] + ocr_chars_added
            if redaction_delta:
                rc = Counter(entry.get("redactionCounts", {}))
                rc.update(redaction_delta)
                entry["redactionCounts"] = dict(rc)

            avg_conf = (
                round(sum(r["avgConfidence"] for r in ocr_rows) / len(ocr_rows), 3)
                if ocr_rows else 0.0
            )
            summary_files.append({
                "materialId": entry["materialId"],
                "filename": entry["originalFilename"],
                "pagesOcrd": pages,
                "pageCountOcrd": len(pages),
                "ocrCharsAdded": ocr_chars_added,
                "avgConfidence": avg_conf,
                "dpi": dpi,
            })

    return {
        "ran": True,
        "engine": "macOS Vision VNRecognizeTextRequest (accurate, vi-VT + en-US)",
        "dpi": dpi,
        "totalPagesOcrd": planned_total,
        "files": summary_files,
    }


def extract_exam_figures(catalog_entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Extract genuine inline diagram/chart figures from exam & quiz PDFs into public/figures/it3180/.

    Excludes:
      - Slide decks (slides keep reference-only figures unless needed)
      - Full-page scanned quiz/exam screenshots (coverage > 0.72 on pages with < 80 chars, or raster MS Forms sheets)
      - Tiny UI icons/logos/avatars (< 140x90 px or display size < 60x35 pt)
      - Repeated course logos/banners (deduplicated by image pixel SHA-256)
      - Recompressed near-duplicate `it3180-mat-073` (prefer `it3180-mat-064`)
    """
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    # Remove previously generated files inside public/figures/it3180/ from earlier script reruns
    for old in FIGURES_DIR.glob("it3180-fig-*.png"):
        old.unlink()

    # Target exam/quiz PDFs that contain inline question diagrams (not pure full-page scan dumps)
    target_ids = [
        "it3180-mat-080",  # đề mẫu kì 20252 (UML use case / class / sequence / CFG!)
        "it3180-mat-076",  # ôn tập trắc nghiệm (IT4082E practice test diagrams)
        "it3180-mat-068",  # giữa kì 20231 (UML2 use case / class diagrams)
        "it3180-mat-067",  # cuối kì 20221 (MOOC inline diagrams)
        "it3180-mat-078",  # đáp án phần tự luận cuối kì 20242 (solution diagrams)
        "it3180-mat-060",  # giữa kì 20242
        "it3180-mat-063",  # quizz lms ck 20242
        "it3180-mat-072",  # quiz cô Mai Anh (UML2 / PERT / class association diagrams)
        "it3180-mat-064",  # Đáp án quiz hàng tuần (BL-IT3180 weekly LMS quizzes)
        "it3180-mat-061",  # quiz-LMS-kì-20242-VN (complementary BL-IT4082 quizzes)
    ]

    seen_img_hashes: dict[str, str] = {}
    figures: list[dict[str, Any]] = []
    skipped_stats: Counter[str] = Counter()

    by_id = {e["materialId"]: e for e in catalog_entries}
    for mid in target_ids:
        entry = by_id.get(mid)
        if not entry:
            continue
        mat_num = mid.split("-")[-1].lstrip("0") or "0"
        mat_short = f"m{int(mat_num):02d}"
        doc = fitz.open(entry["rawPath"])
        for pi in range(len(doc)):
            pg = doc[pi]
            pnum = pi + 1
            pw, ph = pg.rect.width, pg.rect.height
            page_text_raw = clean_zw_and_ws(pg.get_text("text"))
            is_scanned_pg = len(page_text_raw) < 80
            seq = 0
            page_xrefs: set[int] = set()
            for img in pg.get_images(full=True):
                xref = img[0]
                if xref in page_xrefs:
                    continue
                page_xrefs.add(xref)
                w, h = img[2], img[3]
                if w < 140 or h < 90:
                    skipped_stats["tiny_px"] += 1
                    continue
                # Skip extreme aspect-ratio thin divider bars/banners
                aspect = max(w / max(h, 1), h / max(w, 1))
                if aspect > 6.5:
                    skipped_stats["banner_aspect"] += 1
                    continue
                rects = pg.get_image_rects(xref)
                if not rects:
                    continue
                r = rects[0]
                if r.width < 60 or r.height < 35:
                    skipped_stats["tiny_rect"] += 1
                    continue
                coverage = (r.width * r.height) / max(pw * ph, 1.0)
                # Skip full-page scanned quiz screenshot sheets
                if is_scanned_pg and coverage > 0.35:
                    skipped_stats["scanned_sheet"] += 1
                    continue
                if coverage > 0.72:
                    skipped_stats["full_page_img"] += 1
                    continue
                # Skip header logo positioned at very top bar on Moodle exports
                if mid in MOODLE_LMS_IDS and r.y1 < 95 and r.height < 65:
                    skipped_stats["moodle_header_logo"] += 1
                    continue
                # Skip footer/corner QR or tiny badge
                if mid in MOODLE_LMS_IDS and r.y0 > ph - 110 and r.height < 70:
                    skipped_stats["moodle_footer_logo"] += 1
                    continue

                extracted = doc.extract_image(xref)
                if not extracted or not extracted.get("image"):
                    continue
                raw_bytes = extracted["image"]
                img_sha = hashlib.sha256(raw_bytes).hexdigest()
                if img_sha in seen_img_hashes:
                    skipped_stats["duplicate_img"] += 1
                    # Record alias reference on existing figure?
                    existing_id = seen_img_hashes[img_sha]
                    for fg in figures:
                        if fg["figureId"] == existing_id:
                            fg.setdefault("alsoAppearsIn", []).append({
                                "materialId": mid,
                                "page": pnum,
                            })
                            break
                    continue

                # Decode with Pillow, flatten alpha onto crisp #FAF8F3 / white background, resize max 1400px wide
                try:
                    im = Image.open(io.BytesIO(raw_bytes))
                    # Check if image has SMask in PDF (handle alpha cleanly)
                    smask_xref = img[1]
                    if smask_xref and smask_xref > 0:
                        pix = fitz.Pixmap(doc, xref)
                        mask = fitz.Pixmap(doc, smask_xref)
                        if pix.colorspace and pix.colorspace.n > 3:
                            pix = fitz.Pixmap(fitz.csRGB, pix)
                        rgba = fitz.Pixmap(pix, mask)
                        im = Image.open(io.BytesIO(rgba.tobytes("png")))
                    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                        im_rgba = im.convert("RGBA")
                        bg = Image.new("RGBA", im_rgba.size, (255, 255, 255, 255))
                        bg.paste(im_rgba, mask=im_rgba.split()[3])
                        im = bg.convert("RGB")
                    elif im.mode != "RGB":
                        im = im.convert("RGB")
                except Exception:
                    skipped_stats["decode_error"] += 1
                    continue

                # Skip near-blank solid white/solid color boxes
                extrema = im.convert("L").getextrema()
                if extrema and (extrema[1] - extrema[0]) < 15:
                    skipped_stats["blank_solid"] += 1
                    continue

                # Resize oversized bitmaps gently to keep PNG light for web
                max_dim = 1400
                if max(im.width, im.height) > max_dim:
                    im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                seq += 1
                fig_id = f"it3180-fig-{mat_short}-p{pnum:02d}-{seq:02d}"
                out_name = f"{fig_id}.png"
                out_path = FIGURES_DIR / out_name
                im.save(out_path, format="PNG", optimize=True)
                file_bytes = out_path.stat().st_size

                # Capture short surrounding question context text (above & below rect)
                ctx_rect = fitz.Rect(max(0, r.x0 - 40), max(0, r.y0 - 95), min(pw, r.x1 + 40), min(ph, r.y1 + 55))
                ctx_raw = pg.get_text("text", clip=ctx_rect)
                ctx_raw = "".join(ch for ch in ctx_raw if not (0xE000 <= ord(ch) <= 0xF8FF))
                ctx_txt = re.sub(r"\s+", " ", clean_zw_and_ws(ctx_raw)).strip()
                ctx_txt, _ = redact_pii(ctx_txt)
                ctx_txt = nfc(ctx_txt)[:220]

                seen_img_hashes[img_sha] = fig_id
                figures.append({
                    "figureId": fig_id,
                    "publicPath": f"/figures/it3180/{out_name}",
                    "repoPath": f"public/figures/it3180/{out_name}",
                    "materialId": mid,
                    "sourceFilename": entry["originalFilename"],
                    "page": pnum,
                    "width": im.width,
                    "height": im.height,
                    "sizeBytes": file_bytes,
                    "sha256": img_sha,
                    "pdfRect": [round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)],
                    "pageCoverage": round(coverage, 3),
                    "contextSnippet": ctx_txt,
                })
        doc.close()

    total_bytes = sum(f["sizeBytes"] for f in figures)
    return {
        "schemaVersion": "1.0.0",
        "subjectId": "it3180",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "figureCount": len(figures),
        "totalSizeBytes": total_bytes,
        "skippedStats": dict(skipped_stats),
        "figures": figures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only extractor for CNPM IT3180/")
    parser.add_argument("--run-ocr", action="store_true", help="Run selective Swift Vision OCR on priority final exams (<=30 pages)")
    parser.add_argument("--extract-figures", action="store_true", help="Extract inline exam/quiz diagram PNGs into public/figures/it3180/")
    parser.add_argument("--ocr-dpi", type=int, default=180, help="DPI for Swift Vision OCR rendering")
    args = parser.parse_args()

    if not os.path.isdir(SOURCE_DIR_NAME):
        print(f"ERROR: Source directory not found: {SOURCE_DIR_NAME} (cwd={os.getcwd()})", file=sys.stderr)
        return 1

    before_snap = snapshot_source_tree(SOURCE_DIR_NAME)
    inv_by_nfc, near_dup_groups = load_inventory()

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    TEXTS_DIR.mkdir(parents=True, exist_ok=True)

    # Discover all non-.DS_Store files keeping raw OS paths
    discovered: list[dict[str, Any]] = []
    for dp, dns, fns in os.walk(SOURCE_DIR_NAME):
        dns.sort()
        fns.sort()
        for fn in fns:
            if fn == ".DS_Store":
                continue
            raw_p = os.path.join(dp, fn)
            nfc_p = nfc(raw_p)
            st = os.stat(raw_p)
            inv_item = inv_by_nfc.get(nfc_p, {})
            discovered.append({
                "rawPath": raw_p,
                "nfcPath": nfc_p,
                "isNfdOnDisk": raw_p != nfc_p,
                "originalFilename": nfc(fn),
                "extension": os.path.splitext(fn)[1].lower().lstrip("."),
                "sizeBytes": st.st_size,
                "sha256": sha256_file(raw_p),
                "materialId": inv_item.get("materialId"),
                "inv": inv_item,
            })

    # Sort deterministically by materialId (fallback nfcPath) so primary representative of dup group matches inventory
    discovered.sort(key=lambda d: (d["materialId"] or "zzzz", d["nfcPath"]))

    # Group by SHA-256
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in discovered:
        groups[d["sha256"]].append(d)

    unique_entries: list[dict[str, Any]] = []
    all_files_index: list[dict[str, Any]] = []
    answer_markers_summary: dict[str, Any] = {}
    scanned_non_slide: list[dict[str, Any]] = []
    scanned_slides: list[dict[str, Any]] = []

    for sha, members in groups.items():
        # Prefer member with duplicateOf == None from inventory
        members.sort(key=lambda m: (1 if m["inv"].get("duplicateOf") else 0, m["materialId"] or "zzzz"))
        primary = members[0]
        aliases = members[1:]

        mid = primary["materialId"] or f"it3180-mat-unknown-{sha[:6]}"
        stem = os.path.splitext(primary["originalFilename"])[0]
        slug = f"{mid}-{slugify_ascii(stem)}"[:96].rstrip("-")
        rel_nfc = primary["nfcPath"]
        group_name = get_subfolder_group(rel_nfc)
        is_slide = group_name == "Slide/"

        ext_res = extract_pdf_text(primary["rawPath"], mid, is_slide=is_slide)
        txt_rel = f".work/it3180/texts/{slug}.txt"
        (WORKSPACE_ROOT / txt_rel).write_text(ext_res["fullText"], encoding="utf-8")

        inv = primary["inv"]
        # Upgrade answer presence flag when our extractor found concrete visual markers missed by plain-text audit
        has_answers = inv.get("hasAnswers", "UNKNOWN")
        detected_marker_note = None
        if mid == "it3180-mat-080" and ext_res["markerCounts"].get("amc_filled_correct", 0) > 0:
            has_answers = "OFFICIAL_AMC_BOX"
            detected_marker_note = (
                f"UPGRADED from inventory 'NONE': {ext_res['markerCounts']['amc_filled_correct']} "
                "solid-black AMC option boxes detected (54/54 official answers in 20252 sample exam!)."
            )
        elif mid == "it3180-mat-076" and ext_res["markerCounts"].get("amc_filled_correct", 0) > 0:
            has_answers = "OFFICIAL_AMC_BOX"
            detected_marker_note = (
                f"{ext_res['markerCounts']['amc_filled_correct']} solid-black AMC option boxes detected."
            )
        elif mid in RED_TEXT_EXAM_IDS and (ext_res["markerCounts"].get("red", 0) + ext_res["markerCounts"].get("red_prefix", 0)) > 0:
            has_answers = "PROVISIONAL_RED_MARKS"
            r_tot = ext_res["markerCounts"].get("red", 0) + ext_res["markerCounts"].get("red_prefix", 0)
            detected_marker_note = (
                f"Student/community red (#ff0000) option marks detected on {r_tot} lines — "
                "PROVISIONAL only, must verify against official slides!"
            )
        elif mid == "it3180-mat-067" and ext_res["markerCounts"].get("selected_radio_blue", 0) > 0:
            has_answers = "STUDENT_UNGRADED_PICKS"
            detected_marker_note = (
                f"Ungraded Open edX submission: {ext_res['markerCounts'].get('selected_radio_blue', 0)} "
                f"blue radio picks + {ext_res['markerCounts'].get('ink_annot', 0)} red ink annotations (UNVERIFIED)."
            )

        entry: dict[str, Any] = {
            "materialId": mid,
            "slug": slug,
            "sha256": sha,
            "rawPath": primary["rawPath"],
            "nfcPath": rel_nfc,
            "isNfdOnDisk": primary["isNfdOnDisk"],
            "originalFilename": primary["originalFilename"],
            "fileType": primary["extension"],
            "sizeBytes": primary["sizeBytes"],
            "subfolderGroup": group_name,
            "contentType": inv.get("contentClassification", "SLIDE" if is_slide else "UNKNOWN"),
            "relatedCourseCode": inv.get("relatedCourseCode", "IT3180"),
            "semester": inv.get("semester"),
            "hasAnswers": has_answers,
            "inventoryHasAnswers": inv.get("hasAnswers"),
            "detectedMarkerNote": detected_marker_note,
            "sourceOrigin": inv.get("sourceOrigin"),
            "displayTitle": inv.get("displayTitle"),
            "pageCount": ext_res["pageCount"],
            "totalChars": ext_res["totalChars"],
            "scannedPageCount": len(ext_res["scannedPages"]),
            "scannedPages": ext_res["scannedPages"],
            "zeroCharPageCount": len(ext_res["zeroCharPages"]),
            "textLayerStatus": inv.get("textLayerStatus"),
            "textFile": txt_rel,
            "markerCounts": ext_res["markerCounts"],
            "nonTinyImagePages": len(ext_res["pageImageSummary"]),
            "nonTinyImageTotal": sum(len(v) for v in ext_res["pageImageSummary"].values()),
            "piiInventoryStatus": (inv.get("piiScan") or {}).get("status"),
            "redactionCounts": ext_res["redactionCounts"],
            "duplicateAliases": [
                {
                    "materialId": a["materialId"],
                    "rawPath": a["rawPath"],
                    "nfcPath": a["nfcPath"],
                    "isNfdOnDisk": a["isNfdOnDisk"],
                    "originalFilename": a["originalFilename"],
                    "subfolderGroup": get_subfolder_group(a["nfcPath"]),
                }
                for a in aliases
            ],
        }
        unique_entries.append(entry)

        if ext_res["markerCounts"] or ext_res["markerRecords"]:
            answer_markers_summary[mid] = {
                "materialId": mid,
                "originalFilename": primary["originalFilename"],
                "hasAnswers": has_answers,
                "markerCounts": ext_res["markerCounts"],
                "note": detected_marker_note,
                "recordCount": len(ext_res["markerRecords"]),
                "records": ext_res["markerRecords"],
            }

        if ext_res["scannedPages"]:
            s_obj = {
                "materialId": mid,
                "originalFilename": primary["originalFilename"],
                "nfcPath": rel_nfc,
                "subfolderGroup": group_name,
                "contentType": entry["contentType"],
                "semester": entry["semester"],
                "pageCount": ext_res["pageCount"],
                "scannedPageCount": len(ext_res["scannedPages"]),
                "zeroCharPageCount": len(ext_res["zeroCharPages"]),
                "scannedPages": ext_res["scannedPages"],
                "isRecompressedNearDup": mid == "it3180-mat-073",
                "nearDupPreferredId": "it3180-mat-064" if mid == "it3180-mat-073" else None,
            }
            if is_slide:
                scanned_slides.append(s_obj)
            else:
                scanned_non_slide.append(s_obj)

        all_files_index.append({
            "materialId": mid,
            "nfcPath": rel_nfc,
            "sha256": sha,
            "isPrimary": True,
            "canonicalMaterialId": mid,
            "textFile": txt_rel,
        })
        for a in aliases:
            all_files_index.append({
                "materialId": a["materialId"],
                "nfcPath": a["nfcPath"],
                "sha256": sha,
                "isPrimary": False,
                "canonicalMaterialId": mid,
                "textFile": txt_rel,
            })

    unique_entries.sort(key=lambda e: e["materialId"])
    all_files_index.sort(key=lambda e: e["materialId"] or e["nfcPath"])

    # Selective Vision OCR (if requested, <= 30 pages total)
    ocr_report: dict[str, Any] = {"ran": False, "totalPagesOcrd": 0, "files": []}
    if args.run_ocr:
        ocr_report = run_priority_vision_ocr(unique_entries, dpi=args.ocr_dpi)

    ocrd_map = {f["materialId"]: set(f["pagesOcrd"]) for f in ocr_report.get("files", [])}
    for s_obj in scanned_non_slide:
        done_pages = sorted(ocrd_map.get(s_obj["materialId"], set()))
        rem_pages = [p for p in s_obj["scannedPages"] if p not in ocrd_map.get(s_obj["materialId"], set())]
        s_obj["ocrCompletedPages"] = done_pages
        s_obj["ocrRemainingPages"] = rem_pages
        s_obj["ocrRemainingCount"] = len(rem_pages)

    # Extract key inline figures (if requested)
    figures_report: dict[str, Any] | None = None
    if args.extract_figures:
        figures_report = extract_exam_figures(unique_entries)
        (WORK_DIR / "figures-index.json").write_text(
            json.dumps(figures_report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    # Write scanned-pages.json
    total_scanned_non_slide_all = sum(x["scannedPageCount"] for x in scanned_non_slide)
    total_scanned_non_slide_no_073 = sum(
        x["scannedPageCount"] for x in scanned_non_slide if not x["isRecompressedNearDup"]
    )
    remaining_all = sum(x["ocrRemainingCount"] for x in scanned_non_slide)
    remaining_no_073 = sum(
        x["ocrRemainingCount"] for x in scanned_non_slide if not x["isRecompressedNearDup"]
    )

    scanned_doc = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3180",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "thresholdCharsPerPage": SCANNED_CHAR_THRESHOLD,
        "summary": {
            "nonSlideFilesWithScannedPages": len(scanned_non_slide),
            "totalScannedNonSlidePages": total_scanned_non_slide_all,
            "totalScannedNonSlidePagesExclRecompressed073": total_scanned_non_slide_no_073,
            "ocrCompletedPages": ocr_report["totalPagesOcrd"],
            "ocrRemainingPagesAll": remaining_all,
            "ocrRemainingPagesExclRecompressed073": remaining_no_073,
            "slideFilesUnder40Chars": len(scanned_slides),
            "slidePagesUnder40Chars": sum(x["scannedPageCount"] for x in scanned_slides),
            "slidesOcrPolicy": "NOT_OCRD (slides skipped per local resource rule)",
            "ocrDelegatedTo": (
                "@source-auditor (.work/ocr/) — sequential Vision OCR delegated per coordinator directive #17 "
                "to avoid competing local heavy processes on 16 GiB M1 Pro"
            ),
        },
        "ocrRun": ocr_report,
        "recommendedNextOcrBatches": [
            {"batch": 1, "materialId": "it3180-mat-074", "pages": 15, "reason": "Thi thử kì 20221 (sample exam)"},
            {"batch": 2, "materialId": "it3180-mat-064", "pages": 22, "reason": "Đáp án quiz hàng tuần Ch.9 image pages (note: check overlap with it3180-mat-061 text first!)"},
            {"batch": 3, "materialId": "it3180-mat-061", "pages": 30, "reason": "Quiz LMS 20242 VN Ch.3 image pages (note: overlap with it3180-mat-064 text!)"},
            {"batch": 4, "materialId": "it3180-mat-062", "pages": 35, "reason": "Quiz.pdf (image-only LMS quiz dump, 2 batches of <=20p)"},
            {"batch": 5, "materialId": "it3180-mat-075", "pages": 88, "reason": "Ôn tập cuối kì 20252 (3 batches of <=30p)"},
            {"batch": "skip", "materialId": "it3180-mat-073", "pages": 42, "reason": "Recompressed iLovePDF near-duplicate of it3180-mat-064"},
        ],
        "nonSlideFiles": scanned_non_slide,
        "slidesUnder40": scanned_slides,
    }
    (WORK_DIR / "scanned-pages.json").write_text(
        json.dumps(scanned_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Write answer-markers.json
    markers_doc = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3180",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "note": (
            "All 83 files in CNPM IT3180/ are PDF (0 DOCX/PPTX). Visual answer markers extracted "
            "from PDF vector drawings, PUA icon glyphs, span colors, and Ink annotations."
        ),
        "filesWithMarkers": len(answer_markers_summary),
        "byMaterialId": answer_markers_summary,
    }
    (WORK_DIR / "answer-markers.json").write_text(
        json.dumps(markers_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Write catalog.json
    group_counts = Counter(get_subfolder_group(d["nfcPath"]) for d in discovered)
    ext_counts = Counter(d["extension"] for d in discovered)
    total_size = sum(d["sizeBytes"] for d in discovered)
    unique_size = sum(e["sizeBytes"] for e in unique_entries)
    total_pages_unique = sum(e["pageCount"] for e in unique_entries)
    total_chars_unique = sum(e["totalChars"] for e in unique_entries)
    total_chars_after_ocr = sum(e.get("totalCharsAfterOcr", e["totalChars"]) for e in unique_entries)

    catalog_doc = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3180",
        "sourceRoot": SOURCE_DIR_NAME,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "sourceReadOnlyVerified": False,  # updated right after after_snap comparison
        "summary": {
            "totalFilesOnDisk": len(discovered),
            "uniqueSha256Files": len(unique_entries),
            "exactDuplicateFiles": len(discovered) - len(unique_entries),
            "extensions": dict(ext_counts),
            "subfolderCountsAllFiles": dict(group_counts),
            "totalSizeBytesAllFiles": total_size,
            "totalSizeBytesUnique": unique_size,
            "totalPagesUnique": total_pages_unique,
            "totalExtractedCharsBeforeOcr": total_chars_unique,
            "totalExtractedCharsAfterOcr": total_chars_after_ocr,
            "ocrPagesCompleted": ocr_report["totalPagesOcrd"],
            "figuresExtracted": figures_report["figureCount"] if figures_report else 0,
            "nfdPathsOnDisk": sum(1 for d in discovered if d["isNfdOnDisk"]),
        },
        "nearDuplicateGroups": near_dup_groups,
        "uniqueFiles": unique_entries,
        "allFilesIndex": all_files_index,
    }

    after_snap = snapshot_source_tree(SOURCE_DIR_NAME)
    if before_snap != after_snap:
        print("CRITICAL ERROR: Source directory changed during read-only extraction!", file=sys.stderr)
        return 2
    catalog_doc["sourceReadOnlyVerified"] = True

    (WORK_DIR / "catalog.json").write_text(
        json.dumps(catalog_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"OK: {len(discovered)} total files ({len(unique_entries)} unique SHA-256, "
        f"{len(discovered) - len(unique_entries)} exact dup), "
        f"{total_pages_unique} unique pages, "
        f"{total_chars_unique:,} chars (+{total_chars_after_ocr - total_chars_unique:,} OCR chars from {ocr_report['totalPagesOcrd']} pages), "
        f"figures={figures_report['figureCount'] if figures_report else 0}, "
        f"readOnlyVerified=True"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
