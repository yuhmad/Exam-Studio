#!/opt/anaconda3/bin/python3
"""
Read-only extraction pipeline for IT3120 (Phân tích & Thiết kế Hệ thống).
Source dir (STRICTLY READ-ONLY): PTTKHT IT3120/
Outputs:
  - .work/it3120/catalog.json
  - .work/it3120/texts/<file-slug>.txt
  - .work/it3120/scanned-pages.json
  - .work/it3120/answer-markers.json
  - .work/it3120/uml-and-figures.json
  - .work/it3120/ocr-cache.json
  - public/figures/it3120/it3120-fig-<short>-p<page>-<seq>.png

Single-threaded. Preserves raw macOS APFS NFD paths when opening files,
normalizes to NFC for display/matching.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from lxml import etree
from PIL import Image, ImageChops, ImageStat

WORKSPACE_ROOT = Path.cwd()
SOURCE_ROOT = "PTTKHT IT3120"
INVENTORY_PATH = WORKSPACE_ROOT / "docs" / "audit" / "SOURCE-INVENTORY.json"
OUT_WORK = WORKSPACE_ROOT / ".work" / "it3120"
OUT_TEXTS = OUT_WORK / "texts"
OUT_FIGURES = WORKSPACE_ROOT / "public" / "figures" / "it3120"

# Strict thresholds
SCANNED_CHAR_THRESHOLD = 40
MIN_IMG_W = 100
MIN_IMG_H = 60
MAX_PNG_DIM = 1600
MAX_ASPECT = 14.0
MIN_STDDEV = 4.0

# Near-duplicate exam files whose figures are covered by canonical supersets
SKIP_FIGURE_MATERIAL_IDS = {
    "it3120-mat-015",  # oosad-pp2-1 (1).pdf -> merged in mat-022
    "it3120-mat-016",  # oosad-pp2-1.pdf -> merged in mat-022
    "it3120-mat-017",  # oosad-pp2-2.pdf -> merged in mat-022
    "it3120-mat-019",  # cuối kì 20202.pdf -> p1-2 in mat-038, p3-14 handwritten student PII photos
    "it3120-mat-020",  # cuối kì 20211.pdf -> 46 full-page unreviewed image scans
}

# Material short code for stable figure IDs: it3120-fig-m22-p01-01.png
def mat_short(material_id: str) -> str:
    m = re.search(r"(\d+)$", material_id)
    if m:
        return f"m{int(m.group(1)):02d}"
    return slugify_ascii(material_id)[:8]


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def strip_vi(text: str) -> str:
    s = nfc(text)
    s = s.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def slugify_ascii(text: str) -> str:
    s = strip_vi(text).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "item"


def sha256_file(raw_path: str) -> str:
    h = hashlib.sha256()
    with open(raw_path, "rb") as f:
        while True:
            chunk = f.read(1 << 16)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Conservative PII redaction for extracted .work texts (keeps years/course codes intact)
RE_EMAIL_HUST = re.compile(r"\b[A-Za-z0-9._%+-]+@(?:sis\.|soict\.)?hust\.edu\.vn\b", re.IGNORECASE)
RE_EMAIL_GENERIC = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
RE_VN_PHONE = re.compile(r"(?<!\d)(?:\+84[\s.-]?|0)(?:3|5|7|8|9)\d(?:[\s.-]?\d{3,4}){2}(?!\d)")
RE_MSSV_CTX = re.compile(
    r"((?:MSSV|Mã\s*SV|SHSV|Student\s*ID|Email\s*:?|\.)\s*[:#-]?\s*)(20[12]\d{5})\b",
    re.IGNORECASE,
)
RE_MSSV_STANDALONE_HUST = re.compile(r"\b(20(?:1[5-9]|2[0-6])\d{4})\b")
RE_LMS_QUERY = re.compile(
    r"(https?://[^\s)\]>]+?\?(?:[^\s)\]>]*?(?:attempt|cmid|sesskey|token|fbclid)=[^\s)\]>]*))",
    re.IGNORECASE,
)


def sanitize_text(text: str, is_student_header_pdf: bool = False) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = Counter()

    def repl_email(m: re.Match[str]) -> str:
        counts["email"] += 1
        return "[REDACTED_EMAIL]"

    def repl_phone(m: re.Match[str]) -> str:
        raw = re.sub(r"\D", "", m.group(0))
        if len(raw) in (10, 11):
            counts["phone"] += 1
            return "[REDACTED_PHONE]"
        return m.group(0)

    def repl_mssv_ctx(m: re.Match[str]) -> str:
        counts["mssv"] += 1
        return f"{m.group(1)}[REDACTED_MSSV]"

    def repl_lms(m: re.Match[str]) -> str:
        url = m.group(1)
        base = url.split("?", 1)[0]
        counts["lms_url_params"] += 1
        return f"{base}?[REDACTED_PARAMS]"

    out = text.replace("\u200b", "").replace("\u200c", "").replace("\ufeff", "")
    out = RE_EMAIL_HUST.sub(repl_email, out)
    out = RE_EMAIL_GENERIC.sub(repl_email, out)
    out = RE_VN_PHONE.sub(repl_phone, out)
    out = RE_MSSV_CTX.sub(repl_mssv_ctx, out)
    if is_student_header_pdf:
        re_standalone_line = re.compile(r"^\s*20(?:1[5-9]|2[0-6])\d{4}\s*$")
        def repl_mssv_line(line: str) -> str:
            low = line.lower()
            if re_standalone_line.match(line) or any(k in low for k in ("redacted_email", "daotao.ai", "kết thúc bài thi", "thí sinh", "sinh viên", "họ tên", "mssv", "lớp")):
                new_line, n = RE_MSSV_STANDALONE_HUST.subn("[REDACTED_MSSV]", line)
                if n:
                    counts["mssv"] += n
                return new_line
            return line
        out = "\n".join(repl_mssv_line(ln) for ln in out.splitlines())
    out = RE_LMS_QUERY.sub(repl_lms, out)
    return out, dict(counts)


def rgb_tuple_to_hex(rgb: tuple[float, ...] | list[float] | None) -> str | None:
    if not rgb:
        return None
    if len(rgb) == 1:
        v = max(0, min(255, int(round(rgb[0] * 255))))
        return f"#{v:02x}{v:02x}{v:02x}"
    if len(rgb) >= 3:
        r, g, b = (max(0, min(255, int(round(c * 255)))) for c in rgb[:3])
        return f"#{r:02x}{g:02x}{b:02x}"
    return None


def is_highlight_fill(rgb: tuple[float, ...] | None) -> bool:
    if not rgb or len(rgb) < 3:
        return False
    r, g, b = rgb[0], rgb[1], rgb[2]
    # Bright/soft yellow highlights (e.g. Word (1,1,0), PDF (1,0.94,0.4))
    if r >= 0.88 and g >= 0.80 and b <= 0.62:
        return True
    # Soft green highlight (not Moodle page bg)
    if g >= 0.82 and r <= 0.72 and b <= 0.72:
        return True
    # Cyan/pink highlight
    if r >= 0.88 and b >= 0.75 and g <= 0.65:
        return True
    return False


def is_red_span_color(color_int: int) -> bool:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return r >= 170 and g <= 75 and b <= 75


def is_green_span_color(color_int: int) -> bool:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return g >= 95 and r <= 75 and b <= 75


def load_source_inventory() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    if not INVENTORY_PATH.exists():
        return {}, {}, []
    data = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    by_sha: dict[str, dict[str, Any]] = {}
    by_path: dict[str, dict[str, Any]] = {}
    for item in data.get("files", []):
        if item.get("subjectId") != "it3120":
            continue
        if item.get("sha256"):
            by_sha[item["sha256"]] = item
        if item.get("relativePath"):
            by_path[nfc(item["relativePath"])] = item
    nd_groups = [
        g for g in data.get("nearDuplicateGroups", [])
        if g.get("subjectId") == "it3120"
    ]
    return by_sha, by_path, nd_groups


def classify_diagram_type(page_text: str, is_small_option: bool = False) -> str:
    low = strip_vi(page_text).lower()
    scores: list[tuple[str, int]] = []
    patterns = {
        "use-case": [r"\buse[\s-]?case\b", r"\bca su dung\b", r"\btac nhân\b", r"\btac nhan\b", r"\b<<include>>\b", r"\b<<extend>>\b", r"\bactor\b"],
        "sequence": [r"\bsequence\b", r"\btuan tu\b", r"\btrinh tu\b", r"\bssd\b", r"\blifeline\b", r"\balt\b.*\bopt\b", r"\bactivation\b"],
        "communication": [r"\bcommunication diagram\b", r"\bcollaboration\b", r"\bgiao tiep\b", r"\bcong tac\b"],
        "class": [r"\bclass diagram\b", r"\bbieu do lop\b", r"\bso do lop\b", r"\bobject diagram\b", r"\bbieu do doi tuong\b", r"\bcomposition\b", r"\baggregation\b", r"\bgeneralization\b", r"\bassociation\b", r"\btong quat hoa\b", r"\bket tap\b", r"\bthanh phan\b"],
        "activity": [r"\bactivity\b", r"\bhoat dong\b", r"\bswimlane\b", r"\bfork\b.*\bjoin\b"],
        "state": [r"\bstate\s*(machine|chart|diagram)?\b", r"\btrang thai\b", r"\btransition\b"],
        "component": [r"\bcomponent\b", r"\bthanh phan he thong\b"],
        "deployment": [r"\bdeployment\b", r"\btrien khai\b", r"\bnode\b.*\bartifact\b"],
        "package": [r"\bpackage\b", r"\bgoi\b"],
        "erd-rdbms": [r"\b3nf\b", r"\b2nf\b", r"\b1nf\b", r"\brdbms\b", r"\bcsdl\b", r"\bco so du lieu\b", r"\bdatabase\b", r"\berd\b", r"\bkhoa ngoai\b", r"\bforeign key\b", r"\bquan he bang\b"],
        "architecture": [r"\barchitecture\b", r"\bkien truc\b", r"\bmvc\b", r"\blayered\b", r"\b3-tier\b", r"\bclient-server\b", r"\bbce\b", r"\bboundary\b.*\bcontrol\b.*\bentity\b"],
        "ui-wireframe": [r"\bgiao dien\b", r"\bwireframe\b", r"\bdieu huong\b", r"\bnavigation\b", r"\bman hinh\b", r"\binterface design\b", r"\bmenu\b"],
        "dfd": [r"\bdfd\b", r"\bluong du lieu\b", r"\bdata flow\b"],
    }
    for dtype, pats in patterns.items():
        cnt = sum(len(re.findall(pat, low)) for pat in pats)
        if cnt:
            scores.append((dtype, cnt))
    if scores:
        scores.sort(key=lambda x: -x[1])
        top_type = scores[0][0]
        if is_small_option:
            return f"{top_type}-option"
        return top_type
    return "uml-option" if is_small_option else "diagram-other"


def extract_question_refs(page_text: str) -> list[str]:
    refs: list[str] = []
    seen = set()
    for pat in (
        r"\b(Question\s+\d+)\b",
        r"\b(Câu\s*(?:hỏi\s*)?(?:#[0-9a-f]+|\d+))\b",
        r"\b(Bài\s+\d+)\b",
        r"\b(Phần\s+\d+)\b",
        r"\b(Q\d+)\s*[:.]",
    ):
        for m in re.finditer(pat, page_text, flags=re.IGNORECASE):
            val = re.sub(r"\s+", " ", m.group(1).strip())
            key = val.lower()
            if key not in seen:
                seen.add(key)
                refs.append(val)
    return refs[:12]


def trim_white_border(img: Image.Image, pad: int = 8) -> Image.Image:
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg)
    # Ignore very faint JPEG noise (<= 8/255)
    diff = diff.point(lambda x: 255 if x > 10 else 0)
    bbox = diff.getbbox()
    if not bbox:
        return rgb
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(rgb.width, bbox[2] + pad)
    y1 = min(rgb.height, bbox[3] + pad)
    if (x1 - x0) < 20 or (y1 - y0) < 20:
        return rgb
    return rgb.crop((x0, y0, x1, y1))


def image_is_informative(img: Image.Image) -> tuple[bool, str]:
    w, h = img.size
    if w < MIN_IMG_W or h < MIN_IMG_H:
        return False, f"too_small:{w}x{h}"
    aspect = max(w / h, h / w)
    if aspect > MAX_ASPECT:
        return False, f"extreme_aspect:{aspect:.1f}"
    stat = ImageStat.Stat(img.convert("RGB"))
    max_std = max(stat.stddev)
    if max_std < MIN_STDDEV:
        return False, f"uniform_blank:std={max_std:.2f}"
    return True, "ok"


def pixmap_to_white_rgb_pil(doc: fitz.Document, xref: int, smask: int) -> Image.Image | None:
    try:
        pix = fitz.Pixmap(doc, xref)
        if smask > 0:
            mask_pix = fitz.Pixmap(doc, smask)
            if pix.n - pix.alpha > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            if pix.alpha:
                pix = fitz.Pixmap(pix, 0)
            if pix.width == mask_pix.width and pix.height == mask_pix.height:
                pix = fitz.Pixmap(pix, mask_pix)
            mask_pix = None
        if pix.alpha:
            # Composite onto solid white background
            base = fitz.Pixmap(fitz.csRGB, pix) if pix.n - pix.alpha != 3 else pix
            pil_rgba = Image.frombytes("RGBA", (base.width, base.height), base.samples)
            white = Image.new("RGB", pil_rgba.size, (255, 255, 255))
            white.paste(pil_rgba, mask=pil_rgba.split()[3])
            return white
        if pix.n not in (1, 3):
            pix = fitz.Pixmap(fitz.csRGB, pix)
        if pix.n == 1:
            return Image.frombytes("L", (pix.width, pix.height), pix.samples).convert("RGB")
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    except Exception:
        return None


def render_rect_to_pil(page: fitz.Page, rect: fitz.Rect, scale: float = 2.2) -> Image.Image:
    clip = rect & page.rect
    if clip.is_empty or clip.width < 1 or clip.height < 1:
        clip = page.rect
    # Limit rendered output size to avoid excessive memory
    max_dim_pt = max(clip.width, clip.height)
    eff_scale = min(scale, MAX_PNG_DIM / max(1.0, max_dim_pt))
    eff_scale = max(1.0, eff_scale)
    mat = fitz.Matrix(eff_scale, eff_scale)
    pix = page.get_pixmap(matrix=mat, clip=clip, alpha=False, annots=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def save_clean_png(img: Image.Image, dest: Path) -> tuple[int, int, int, str]:
    rgb = trim_white_border(img, pad=6)
    w, h = rgb.size
    if max(w, h) > MAX_PNG_DIM:
        ratio = MAX_PNG_DIM / max(w, h)
        rgb = rgb.resize((max(1, int(round(w * ratio))), max(1, int(round(h * ratio)))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    rgb.save(buf, format="PNG", optimize=True, compress_level=9)
    raw = buf.getvalue()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    return rgb.width, rgb.height, len(raw), sha256_bytes(raw)


def rect_overlap_ratio(a: fitz.Rect, b: fitz.Rect) -> float:
    inter = a & b
    if inter.is_empty:
        return 0.0
    area_a = max(1e-6, a.width * a.height)
    return (inter.width * inter.height) / area_a


def collect_page_lines(page: fitz.Page) -> list[dict[str, Any]]:
    """Return text lines with bounding boxes and span metadata."""
    lines_out: list[dict[str, Any]] = []
    d = page.get_text("dict")
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            txt = "".join(s.get("text", "") for s in spans).strip()
            if not txt:
                continue
            bbox = fitz.Rect(line["bbox"])
            lines_out.append({
                "text": txt,
                "bbox": bbox,
                "spans": spans,
            })
    return lines_out


def nearest_line_for_radio(dot_rect: fitz.Rect, lines: list[dict[str, Any]], img_rects: list[tuple[int, fitz.Rect, str]]) -> dict[str, Any]:
    cy = (dot_rect.y0 + dot_rect.y1) / 2.0
    # Prefer text line to the right of dot_rect with close vertical alignment
    best_line = None
    best_dist = 9999.0
    for ln in lines:
        r: fitz.Rect = ln["bbox"]
        # Radio button sits immediately left of option label (x0 >= dot.x0 - 4)
        if r.x0 < dot_rect.x0 - 4 or r.x0 > dot_rect.x1 + 140:
            continue
        lcy = (r.y0 + r.y1) / 2.0
        dy = abs(lcy - cy)
        if dy <= 16.0:
            dist = dy + max(0.0, r.x0 - dot_rect.x1) * 0.12
            if dist < best_dist:
                best_dist = dist
                best_line = ln
    # Also gather continuation text right beside same option (e.g., "a. " + option text)
    text_match = ""
    if best_line is not None:
        ref_y = (best_line["bbox"].y0 + best_line["bbox"].y1) / 2.0
        same_row = [
            ln for ln in lines
            if ln["bbox"].x0 >= dot_rect.x0 - 4 and abs(((ln["bbox"].y0 + ln["bbox"].y1) / 2.0) - ref_y) <= 8.0
        ]
        same_row.sort(key=lambda ln: ln["bbox"].x0)
        text_match = " ".join(ln["text"] for ln in same_row)
    # Check if an image sits directly to the right on the same vertical band (image MCQ option!)
    matched_img = None
    for xref, ir, fig_id in img_rects:
        if ir.x0 >= dot_rect.x0 and (ir.y0 - 12.0 <= cy <= ir.y1 + 12.0):
            matched_img = {"xref": xref, "figureId": fig_id, "rect": [round(v, 1) for v in ir]}
            break
    return {
        "text": text_match[:200],
        "imageOption": matched_img,
        "dotRect": [round(v, 1) for v in dot_rect],
    }


def nearest_text_for_rect(rect: fitz.Rect, lines: list[dict[str, Any]], expand: float = 8.0) -> str:
    expanded = fitz.Rect(rect.x0 - expand, rect.y0 - expand, rect.x1 + expand, rect.y1 + expand)
    hits = []
    for ln in lines:
        if not (ln["bbox"] & expanded).is_empty:
            hits.append(ln)
    if hits:
        hits.sort(key=lambda ln: (round(ln["bbox"].y0, 1), ln["bbox"].x0))
        return " ".join(h["text"] for h in hits)[:220]
    # Fallback: closest word/line within 30pt
    cx, cy = (rect.x0 + rect.x1) / 2.0, (rect.y0 + rect.y1) / 2.0
    best = None
    best_d = 35.0
    for ln in lines:
        r = ln["bbox"]
        dx = max(r.x0 - cx, 0.0, cx - r.x1)
        dy = max(r.y0 - cy, 0.0, cy - r.y1)
        d = math.hypot(dx, dy)
        if d < best_d:
            best_d = d
            best = ln["text"]
    return (best or "")[:220]


def extract_pdf_page_markers(
    page: fitz.Page,
    page_num: int,
    lines: list[dict[str, Any]],
    drawings: list[dict[str, Any]],
    page_img_refs: list[tuple[int, fitz.Rect, str]],
    is_student_header_pdf: bool = False,
) -> list[dict[str, Any]]:
    markers: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    def add_marker(kind: str, text: str, detail: dict[str, Any]) -> None:
        clean_txt, _ = sanitize_text(text.strip(), is_student_header_pdf=is_student_header_pdf)
        key = (kind, f"{clean_txt[:80]}|{detail.get('color')}|{detail.get('figureId')}")
        if key in seen_keys:
            return
        seen_keys.add(key)
        markers.append({"page": page_num, "kind": kind, "text": clean_txt, **detail})

    # 1. Text span color & FontAwesome check/cross marks
    for ln in lines:
        red_parts = []
        for sp in ln["spans"]:
            t = sp.get("text", "")
            ts = t.strip()
            if not ts:
                continue
            col = sp.get("color", 0)
            if "\uf058" in t or "\uf00c" in t:  # FontAwesome check-circle / check
                row_txt = nearest_text_for_rect(
                    fitz.Rect(0, ln["bbox"].y0 - 2, page.rect.width, ln["bbox"].y1 + 2),
                    lines,
                    expand=0.0,
                )
                row_txt = row_txt.replace("\uf058", "").replace("\uf00c", "").strip()
                add_marker("icon_correct_check", row_txt, {"color": f"#{col:06x}"})
            elif "\uf057" in t or "\uf00d" in t:  # FontAwesome times-circle / cross
                row_txt = nearest_text_for_rect(
                    fitz.Rect(0, ln["bbox"].y0 - 2, page.rect.width, ln["bbox"].y1 + 2),
                    lines,
                    expand=0.0,
                )
                row_txt = row_txt.replace("\uf057", "").replace("\uf00d", "").strip()
                add_marker("icon_incorrect_cross", row_txt, {"color": f"#{col:06x}"})
            elif is_red_span_color(col):
                red_parts.append(ts)
        if red_parts:
            add_marker("red_text", " ".join(red_parts), {"color": f"#{ln['spans'][0].get('color', 0):06x}"})

    # 2. Vector drawings: highlight rects & selected radio/checkbox dots
    hl_rects: list[tuple[fitz.Rect, str]] = []
    for d in drawings:
        fl = d.get("fill")
        if fl is None:
            continue
        r: fitz.Rect = d["rect"]
        hx = rgb_tuple_to_hex(fl)
        # Selected radio dots:
        # - Moodle disabled checked grey dot: fill~(0.46,0.46,0.46), size ~4..8pt
        # - daotao.ai blue checked radio/checkbox: fill~(0.0,0.47,0.83), size ~4..16pt
        if len(fl) >= 3:
            fr, fg, fb = fl[0], fl[1], fl[2]
            is_moodle_dot = (
                3.0 <= r.width <= 8.5 and 3.0 <= r.height <= 8.5
                and abs(r.width - r.height) <= 2.0
                and 0.38 <= fr <= 0.54 and 0.38 <= fg <= 0.54 and 0.38 <= fb <= 0.54
            )
            is_daotao_blue_dot = (
                3.0 <= r.width <= 16.0 and 3.0 <= r.height <= 16.0
                and fr <= 0.12 and 0.35 <= fg <= 0.58 and fb >= 0.72
            )
            if is_moodle_dot:
                info = nearest_line_for_radio(r, lines, page_img_refs)
                fig_id = info["imageOption"]["figureId"] if info["imageOption"] else None
                add_marker(
                    "radio_selected_moodle",
                    info["text"] or (f"[IMAGE:{fig_id}]" if fig_id else "[UNMATCHED_OPTION]"),
                    {"color": hx, "rect": info["dotRect"], "figureId": fig_id},
                )
            elif is_daotao_blue_dot:
                info = nearest_line_for_radio(r, lines, page_img_refs)
                fig_id = info["imageOption"]["figureId"] if info["imageOption"] else None
                add_marker(
                    "radio_selected_blue",
                    info["text"] or (f"[IMAGE:{fig_id}]" if fig_id else "[UNMATCHED_OPTION]"),
                    {"color": hx, "rect": info["dotRect"], "figureId": fig_id},
                )
        if r.width >= 14 and 5 <= r.height <= 42 and is_highlight_fill(fl):
            hl_rects.append((r, hx or "#ffff00"))

    # Merge highlighted spans line by line
    for ln in lines:
        matched_color = None
        for hr, hx in hl_rects:
            if rect_overlap_ratio(ln["bbox"], hr) >= 0.25:
                matched_color = hx
                break
        if matched_color:
            add_marker("vector_highlight", ln["text"], {"color": matched_color})

    # 3. PDF Annotations (Highlight, Ink circles, FreeText notes)
    for annot in (page.annots() or []):
        atype = annot.type[1]
        if atype == "Link":
            continue
        arect = annot.rect
        colors = annot.colors or {}
        stroke_hex = rgb_tuple_to_hex(colors.get("stroke") or colors.get("fill"))
        if atype == "Highlight":
            # Extract text inside vertices/rect
            words = page.get_text("textbox" if False else "text", clip=arect).strip()
            if not words:
                words = nearest_text_for_rect(arect, lines, expand=3.0)
            if words:
                add_marker(
                    "pdf_annot_highlight",
                    re.sub(r"\s+", " ", words),
                    {"color": stroke_hex, "rect": [round(v, 1) for v in arect]},
                )
        elif atype == "Ink":
            # Skip tiny accidental dots (< 4x4 pt)
            if arect.width < 4 and arect.height < 4:
                continue
            # Prefer exact word inside circle (e.g., "A.", "B.", "C.", "D.") plus row context
            inner = re.sub(r"\s+", " ", page.get_text("text", clip=fitz.Rect(arect.x0 - 2, arect.y0 - 2, arect.x1 + 2, arect.y1 + 2)).strip())
            ctx = nearest_text_for_rect(arect, lines, expand=6.0)
            label = f"{inner} | ctx: {ctx}" if inner and inner != ctx else (inner or ctx or "[INK_OVER_IMAGE_OR_BLANK]")
            add_marker(
                "pdf_annot_ink",
                label,
                {"color": stroke_hex, "rect": [round(v, 1) for v in arect]},
            )
        elif atype == "FreeText":
            content = (annot.info or {}).get("content", "").strip()
            ctx = nearest_text_for_rect(arect, lines, expand=10.0)
            add_marker(
                "pdf_annot_freetext",
                f"{content} | near: {ctx}" if ctx else content,
                {"color": stroke_hex, "rect": [round(v, 1) for v in arect]},
            )

    return markers


def extract_docx(raw_path: str, material_id: str, slug: str) -> dict[str, Any]:
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs_out: list[str] = []
    markers: list[dict[str, Any]] = []
    extracted_figs: list[dict[str, Any]] = []
    short = mat_short(material_id)

    with zipfile.ZipFile(raw_path, "r") as z:
        media_entries = sorted(n for n in z.namelist() if n.startswith("word/media/"))
        seq = 0
        for mname in media_entries:
            data = z.read(mname)
            try:
                im = Image.open(io.BytesIO(data))
                ok, _ = image_is_informative(im)
                if ok:
                    seq += 1
                    fig_id = f"it3120-fig-{short}-p01-{seq:02d}"
                    dest = OUT_FIGURES / f"{fig_id}.png"
                    w, h, sz, fsha = save_clean_png(im, dest)
                    extracted_figs.append({
                        "figureId": fig_id,
                        "materialId": material_id,
                        "page": 1,
                        "seq": seq,
                        "file": f"public/figures/it3120/{fig_id}.png",
                        "publicPath": f"/figures/it3120/{fig_id}.png",
                        "source": mname,
                        "width": w,
                        "height": h,
                        "sizeBytes": sz,
                        "sha256": fsha,
                        "diagramType": "docx-embedded",
                    })
            except Exception:
                continue

        if "word/document.xml" in z.namelist():
            root = etree.fromstring(z.read("word/document.xml"))
            body = root.find(f"{W}body")
            if body is not None:
                for p_idx, p in enumerate(body.iter(f"{W}p"), 1):
                    pstyle_el = p.find(f"{W}pPr/{W}pStyle")
                    pstyle = pstyle_el.get(f"{W}val", "") if pstyle_el is not None else ""
                    parts: list[str] = []
                    run_flags: list[tuple[str, list[str]]] = []
                    for r in p.findall(f".//{W}r"):
                        t_chunks = [t.text or "" for t in r.findall(f"{W}t")]
                        rt = "".join(t_chunks)
                        if not rt:
                            continue
                        rpr = r.find(f"{W}rPr")
                        tags: list[str] = []
                        if rpr is not None:
                            hl = rpr.find(f"{W}highlight")
                            if hl is not None and hl.get(f"{W}val") not in (None, "none"):
                                tags.append(f"highlight={hl.get(f'{W}val')}")
                            shd = rpr.find(f"{W}shd")
                            if shd is not None and shd.get(f"{W}fill") not in (None, "auto", "FFFFFF", "ffffff"):
                                tags.append(f"shd=#{shd.get(f'{W}fill')}")
                            col = rpr.find(f"{W}color")
                            if col is not None:
                                cv = (col.get(f"{W}val") or "").lower()
                                if cv and cv not in ("auto", "000000", "222222", "333333"):
                                    tags.append(f"color=#{cv}")
                            b_el = rpr.find(f"{W}b")
                            if b_el is not None and b_el.get(f"{W}val") not in ("0", "false"):
                                tags.append("bold")
                            u_el = rpr.find(f"{W}u")
                            if u_el is not None and u_el.get(f"{W}val") not in (None, "none"):
                                tags.append("underline")
                        run_flags.append((rt, tags))
                        parts.append(rt)

                    full_line = "".join(parts).strip()
                    if not full_line:
                        continue
                    has_non_bold = any(rt.strip() and "bold" not in tags for rt, tags in run_flags)
                    annotated_parts: list[str] = []
                    for rt, tags in run_flags:
                        sig_tags = [tg for tg in tags if tg != "bold" or (has_non_bold and "heading" not in pstyle.lower())]
                        if sig_tags and rt.strip():
                            annotated_parts.append(f"[MARKED:{','.join(sig_tags)}]{rt}[/MARKED]")
                            if any(tg.startswith(("highlight=", "color=", "shd=")) or tg == "underline" for tg in sig_tags):
                                markers.append({
                                    "page": 1,
                                    "paragraph": p_idx,
                                    "kind": "docx_run_marker",
                                    "tags": sig_tags,
                                    "text": rt.strip()[:200],
                                })
                        else:
                            annotated_parts.append(rt)
                    prefix = f"[{pstyle}] " if pstyle and "heading" in pstyle.lower() else ""
                    paragraphs_out.append(prefix + "".join(annotated_parts).strip())

    raw_body = "\n".join(paragraphs_out)
    clean_body, pii_counts = sanitize_text(raw_body)
    text_file = OUT_TEXTS / f"{slug}.txt"
    header = (
        f"# FILE: {slug}\n"
        f"# MATERIAL_ID: {material_id}\n"
        f"# TYPE: docx\n"
        f"=== PAGE 1 ===\n"
        f"[IMAGES_ON_PAGE: {len(extracted_figs)}]\n"
    )
    text_file.write_text(header + clean_body + "\n", encoding="utf-8")
    return {
        "pageCount": 1,
        "totalChars": len(clean_body),
        "scannedPages": [],
        "imagesPerPage": {"1": {"total": len(extracted_figs), "big": len(extracted_figs), "extracted": len(extracted_figs)}},
        "totalEmbeddedImages": len(extracted_figs),
        "markers": markers,
        "figures": extracted_figs,
        "piiRedactions": pii_counts,
        "textFile": f".work/it3120/texts/{slug}.txt",
    }


SWIFT_OCR_SOURCE = r"""
import Foundation
import Vision
import AppKit

struct OcrTask: Decodable {
    let id: String
    let imagePath: String
}

struct OcrResult: Encodable {
    let id: String
    let ok: Bool
    let error: String?
    let text: String
    let lineCount: Int
    let avgConfidence: Double
}

func runOcr(imagePath: String) -> (Bool, String?, String, Int, Double) {
    return autoreleasepool {
        guard let nsImage = NSImage(contentsOfFile: imagePath),
              let cgImage = nsImage.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
            return (false, "image_load_failed", "", 0, 0.0)
        }
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.recognitionLanguages = ["vi-VT", "en-US"]
        request.usesLanguageCorrection = true
        let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
        do {
            try handler.perform([request])
        } catch {
            return (false, error.localizedDescription, "", 0, 0.0)
        }
        let observations = request.results ?? []
        var lines: [String] = []
        var confSum: Double = 0.0
        for obs in observations {
            if let top = obs.topCandidates(1).first {
                lines.append(top.string)
                confSum += Double(top.confidence)
            }
        }
        let avg = lines.isEmpty ? 0.0 : confSum / Double(lines.count)
        return (true, nil, lines.joined(separator: "\n"), lines.count, avg)
    }
}

guard CommandLine.arguments.count >= 2 else {
    fputs("Usage: swift_ocr <tasks.json>\n", stderr)
    exit(2)
}

let inputUrl = URL(fileURLWithPath: CommandLine.arguments[1])
guard let data = try? Data(contentsOf: inputUrl),
      let tasks = try? JSONDecoder().decode([OcrTask].self, from: data) else {
    fputs("Failed to parse tasks JSON\n", stderr)
    exit(2)
}

var results: [OcrResult] = []
results.reserveCapacity(tasks.count)
for t in tasks {
    let (ok, err, txt, cnt, avg) = runOcr(imagePath: t.imagePath)
    results.append(OcrResult(id: t.id, ok: ok, error: err, text: txt, lineCount: cnt, avgConfidence: (avg * 1000).rounded() / 1000))
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]
if let out = try? encoder.encode(results) {
    FileHandle.standardOutput.write(out)
} else {
    exit(3)
}
"""


def run_swift_vision_ocr(tasks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Run single-process Swift Vision vi-VT + en-US OCR on rendered temporary PNGs."""
    if not tasks:
        return {}
    tmp_dir = OUT_WORK / "_tmp_ocr"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    swift_tasks: list[dict[str, str]] = []
    # Group by PDF path so we open each PDF once
    by_pdf: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        by_pdf[t["rawPath"]].append(t)

    try:
        for raw_path, pdf_tasks in by_pdf.items():
            doc = fitz.open(raw_path)
            for t in pdf_tasks:
                pg = doc[t["page"] - 1]
                # Target ~1600-2000px long side for sharp Vietnamese diacritics without high RAM
                max_side = max(pg.rect.width, pg.rect.height)
                scale = min(2.4, 2000.0 / max(1.0, max_side))
                pix = pg.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False, annots=True)
                img_path = tmp_dir / f"{t['id']}.png"
                pix.save(str(img_path))
                pix = None
                swift_tasks.append({"id": t["id"], "imagePath": str(img_path)})
            doc.close()

        tasks_json = tmp_dir / "tasks.json"
        tasks_json.write_text(json.dumps(swift_tasks, ensure_ascii=False), encoding="utf-8")
        swift_file = tmp_dir / "ocr.swift"
        swift_file.write_text(SWIFT_OCR_SOURCE, encoding="utf-8")

        env = os.environ.copy()
        env["OMP_NUM_THREADS"] = "1"
        proc = subprocess.run(
            ["swift", str(swift_file), str(tasks_json)],
            capture_output=True,
            text=True,
            timeout=300,
            env=env,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Swift Vision OCR failed (rc={proc.returncode}): {proc.stderr[:600]}")
        parsed = json.loads(proc.stdout)
        return {item["id"]: item for item in parsed}
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract IT3120 read-only sources.")
    parser.add_argument("--max-ocr", type=int, default=35, help="Max scanned exam pages to OCR via Swift Vision (default 35)")
    parser.add_argument("--skip-ocr", action="store_true", help="Reuse cached OCR results if present without invoking Swift")
    parser.add_argument("--include-slide-figures", action="store_true", default=True, help="Extract curated UML reference diagrams from slides")
    parser.add_argument("--no-slide-figures", action="store_false", dest="include_slide_figures")
    parser.add_argument("--clean-figures", action="store_true", default=True, help="Remove stale PNGs from public/figures/it3120/ before writing")
    args = parser.parse_args()

    os.environ["OMP_NUM_THREADS"] = "1"
    OUT_WORK.mkdir(parents=True, exist_ok=True)
    OUT_TEXTS.mkdir(parents=True, exist_ok=True)
    if args.clean_figures and OUT_FIGURES.exists():
        for old in OUT_FIGURES.glob("*.png"):
            old.unlink()
    OUT_FIGURES.mkdir(parents=True, exist_ok=True)

    inv_by_sha, inv_by_path, nd_groups = load_source_inventory()

    # 1. Discover every non-.DS_Store file under PTTKHT IT3120/
    raw_files: list[tuple[str, str]] = []
    for dp, dn, fn in os.walk(SOURCE_ROOT):
        dn.sort()
        fn.sort()
        for f in fn:
            if f == ".DS_Store":
                continue
            rp = os.path.join(dp, f)
            raw_files.append((rp, nfc(rp)))

    raw_files.sort(key=lambda x: (
        inv_by_path.get(x[1], {}).get("materialId", "zzz"),
        x[1],
    ))

    # Deduplicate by SHA-256 (keep full alias list)
    sha_to_primary: dict[str, dict[str, Any]] = {}
    unique_entries: list[dict[str, Any]] = []
    total_files_discovered = len(raw_files)

    for rp, nfc_path in raw_files:
        st = os.stat(rp)
        fsha = sha256_file(rp)
        inv = inv_by_sha.get(fsha) or inv_by_path.get(nfc_path) or {}
        if fsha in sha_to_primary:
            sha_to_primary[fsha]["duplicateAliases"].append({
                "rawPath": rp,
                "nfcPath": nfc_path,
                "materialId": inv.get("materialId"),
                "sizeBytes": st.st_size,
            })
            continue
        mid = inv.get("materialId") or f"it3120-mat-{len(unique_entries)+1:03d}"
        base_no_ext = os.path.splitext(os.path.basename(nfc_path))[0]
        slug = f"{mat_short(mid)}-{slugify_ascii(base_no_ext)}"
        ext = os.path.splitext(nfc_path)[1].lower().lstrip(".")
        is_slide = "/Slide/" in nfc_path
        entry: dict[str, Any] = {
            "materialId": mid,
            "slug": slug,
            "shortCode": mat_short(mid),
            "sha256": fsha,
            "rawPath": rp,
            "rawPathIsNfd": (rp != nfc_path),
            "nfcPath": nfc_path,
            "filename": os.path.basename(nfc_path),
            "folder": "Slide" if is_slide else "Đề cuối kỳ",
            "isSlide": is_slide,
            "type": ext,
            "sizeBytes": st.st_size,
            "semester": inv.get("semester"),
            "contentType": inv.get("contentClassification") or ("SLIDE" if is_slide else "EXAM"),
            "inventoryAnswerPresence": inv.get("hasAnswers") or "UNKNOWN",
            "effectiveAnswerPresence": inv.get("hasAnswers") or "UNKNOWN",
            "sourceOrigin": inv.get("sourceOrigin"),
            "displayTitle": inv.get("displayTitle") or base_no_ext,
            "nearDuplicateNote": inv.get("nearDuplicateNote"),
            "piiStatus": (inv.get("piiScan") or {}).get("status") or "UNKNOWN",
            "duplicateAliases": [],
        }
        sha_to_primary[fsha] = entry
        unique_entries.append(entry)

    # 2. Extract texts, embedded images, drawings, visual answer markers
    catalog_out: list[dict[str, Any]] = []
    all_answer_markers: dict[str, list[dict[str, Any]]] = {}
    scanned_exam_pages: list[dict[str, Any]] = []
    low_char_slide_summary: list[dict[str, Any]] = []
    uml_pages: list[dict[str, Any]] = []
    extracted_figures_index: list[dict[str, Any]] = []
    # Deduplicate identical extracted PNG bytes globally inside exams (and separately slides)
    exam_fig_sha_to_meta: dict[str, dict[str, Any]] = {}
    slide_fig_sha_to_meta: dict[str, dict[str, Any]] = {}
    skipped_images_stats: Counter[str] = Counter()

    # Keep rendered page text buffers for PDFs that will receive OCR backfill
    pdf_page_buffers: dict[str, list[dict[str, Any]]] = {}
    pdf_entry_by_id: dict[str, dict[str, Any]] = {}

    # Curated UML slide decks eligible for clean diagram extraction
    CURATED_SLIDE_MIDS = {
        "it3120-mat-005",  # l04 FunctionalAnalysis (Use Case)
        "it3120-mat-006",  # l05 AD Overview (BCE / Architecture)
        "it3120-mat-007",  # l06 UC Analysis (Sequence / Communication / Analysis Class)
        "it3120-mat-008",  # l06.1 Behavioral Analysis (Activity / State / Sequence)
        "it3120-mat-009",  # l07 Architecture (Component / Deployment / Layers)
        "it3120-mat-010",  # l08 Design (Design Class / Patterns)
        "it3120-mat-011",  # l09 Interface Design
        "it3120-mat-012",  # l10 Design Classes & Database (O-R mapping)
        "it3120-mat-014",  # object-oriented-modeling
    }

    for entry in unique_entries:
        mid = entry["materialId"]
        slug = entry["slug"]
        short = entry["shortCode"]
        rp = entry["rawPath"]
        is_slide = entry["isSlide"]
        pdf_entry_by_id[mid] = entry

        if entry["type"] == "docx":
            res = extract_docx(rp, mid, slug)
            entry.update({
                "pageCount": res["pageCount"],
                "totalChars": res["totalChars"],
                "scannedPages": res["scannedPages"],
                "imagesPerPage": res["imagesPerPage"],
                "totalEmbeddedImages": res["totalEmbeddedImages"],
                "extractedFigureCount": len(res["figures"]),
                "visualMarkerCount": len(res["markers"]),
                "visualMarkerSummary": dict(Counter(m["kind"] for m in res["markers"])),
                "piiRedactions": res["piiRedactions"],
                "textFile": res["textFile"],
            })
            if res["markers"]:
                all_answer_markers[mid] = res["markers"]
            extracted_figures_index.extend(res["figures"])
            catalog_out.append(entry)
            continue

        if entry["type"] != "pdf":
            entry["pageCount"] = 0
            entry["totalChars"] = 0
            entry["scannedPages"] = []
            entry["imagesPerPage"] = {}
            catalog_out.append(entry)
            continue

        doc = fitz.open(rp)
        pc = len(doc)
        is_student_header_pdf = mid in ("it3120-mat-035", "it3120-mat-023", "it3120-mat-019", "it3120-mat-020")

        # Count how many pages each xref appears on (to identify slide templates & repeated logos)
        xref_page_count: Counter[int] = Counter()
        for pg in doc:
            seen_on_pg = {im[0] for im in pg.get_images(full=True)}
            for x in seen_on_pg:
                xref_page_count[x] += 1

        total_chars = 0
        scanned_pages_list: list[int] = []
        images_per_page: dict[str, dict[str, int]] = {}
        total_embedded_images = 0
        file_markers: list[dict[str, Any]] = []
        file_pii_redactions: Counter[str] = Counter()
        file_extracted_figs = 0
        page_bufs: list[dict[str, Any]] = []

        for p_idx in range(pc):
            pnum = p_idx + 1
            pg = doc[p_idx]
            raw_text = pg.get_text("text") or ""
            stripped_len = len(raw_text.strip())
            clean_text, pii_c = sanitize_text(raw_text, is_student_header_pdf=is_student_header_pdf)
            for k, v in pii_c.items():
                file_pii_redactions[k] += v
            total_chars += len(clean_text.strip())

            raw_imgs = pg.get_images(full=True)
            total_embedded_images += len(raw_imgs)
            drawings = pg.get_drawings()
            drawings_count = len(drawings)
            lines = collect_page_lines(pg) if not is_slide else []

            # Inspect images on page
            big_count = 0
            page_fig_records: list[dict[str, Any]] = []
            page_img_refs_for_radio: list[tuple[int, fitz.Rect, str]] = []
            seq = 0

            # Track unique (xref, rounded rect) on page
            seen_img_slots_on_page: set[tuple[int, int, int, int]] = set()
            is_low_char = stripped_len < SCANNED_CHAR_THRESHOLD

            # Check if this page is a full-page scanned exam page
            if not is_slide and (is_low_char or (mid == "it3120-mat-020" and pnum == 25)):
                note = "image_only_scan"
                if len(raw_imgs) == 0 and stripped_len == 0:
                    note = "blank_page"
                elif mid == "it3120-mat-020" and pnum == 25:
                    note = "scan_with_typed_student_overlay_note"
                elif mid == "it3120-mat-019" and pnum >= 3:
                    note = "handwritten_student_solution_pii_hold"
                elif mid == "it3120-mat-024" and pnum == 9:
                    note = "official_solution_diagram_low_text"
                if is_low_char:
                    scanned_pages_list.append(pnum)
                scanned_exam_pages.append({
                    "id": f"{short}-p{pnum:02d}",
                    "materialId": mid,
                    "filename": entry["filename"],
                    "rawPath": rp,
                    "nfcPath": entry["nfcPath"],
                    "semester": entry["semester"],
                    "contentType": entry["contentType"],
                    "page": pnum,
                    "pageCount": pc,
                    "rawCharCount": stripped_len,
                    "embeddedImageCount": len(raw_imgs),
                    "vectorDrawingCount": drawings_count,
                    "pageSizePt": [round(pg.rect.width, 1), round(pg.rect.height, 1)],
                    "classification": note,
                    "piiStatus": entry["piiStatus"],
                    "ocrPerformed": False,
                    "ocrSkippedReason": None,
                })
            elif is_slide and is_low_char:
                scanned_pages_list.append(pnum)

            # Extract embedded figures
            should_extract_exam_figs = (
                not is_slide
                and mid not in SKIP_FIGURE_MATERIAL_IDS
                and not (mid == "it3120-mat-023" and pnum in (10, 11, 21))  # full-page scan pages -> OCR'd, not raw image dump
                and not (mid == "it3120-mat-035" and pnum == 7)             # blank page (p9 has 2 clean UML generalization figs, verified PII-free via OCR)
            )
            should_extract_slide_figs = (
                is_slide
                and args.include_slide_figures
                and mid in CURATED_SLIDE_MIDS
                and pnum > 1 and pnum < pc  # skip cover & thank-you slide
            )

            rects_cache: dict[int, list[fitz.Rect]] = {}
            def get_rects_cached(x: int) -> list[fitz.Rect]:
                if x not in rects_cache:
                    rects_cache[x] = pg.get_image_rects(x)
                return rects_cache[x]

            for im in raw_imgs:
                xref, smask, nat_w, nat_h = im[0], im[1], im[2], im[3]
                rects = get_rects_cached(xref)
                candidate_rects = rects if rects else [fitz.Rect(0, 0, 0, 0)]
                for primary_rect in candidate_rects:
                    slot_key = (
                        int(round(primary_rect.x0)),
                        int(round(primary_rect.y0)),
                        int(round(primary_rect.x1)),
                        int(round(primary_rect.y1)),
                    )
                    if not primary_rect.is_empty:
                        if slot_key in seen_img_slots_on_page:
                            continue
                        seen_img_slots_on_page.add(slot_key)
                    else:
                        if (xref, -1, -1, -1) in seen_img_slots_on_page:
                            continue
                        seen_img_slots_on_page.add((xref, -1, -1, -1))

                    if nat_w >= MIN_IMG_W and nat_h >= MIN_IMG_H:
                        big_count += 1
                    else:
                        skipped_images_stats["below_min_natural_px"] += 1
                        continue

                    if is_slide:
                        # Skip slide template backgrounds (repeated >= 3 pages or covering >= 88% of slide)
                        if xref_page_count[xref] >= 3:
                            skipped_images_stats["slide_repeated_template_or_logo"] += 1
                            continue
                        if (
                            primary_rect.width >= pg.rect.width * 0.88
                            and primary_rect.height >= pg.rect.height * 0.85
                        ):
                            skipped_images_stats["slide_full_page_bg"] += 1
                            continue
                        # For curated slide reference diagrams, require a substantive diagram size
                        if not should_extract_slide_figs or nat_w < 360 or nat_h < 220:
                            skipped_images_stats["slide_non_curated_or_small"] += 1
                            continue
                    else:
                        # Exam PDFs: skip repeated site header/footer logos (appearing on >= 5 pages)
                        if xref_page_count[xref] >= 5 and (nat_w < 300 or nat_h < 120):
                            skipped_images_stats["exam_repeated_logo"] += 1
                            continue
                        # Skip small top-margin corner institutional logos (e.g. SoICT header emblem in mat-021/mat-031)
                        if (
                            not primary_rect.is_empty
                            and primary_rect.y1 <= 72.0
                            and primary_rect.width <= 110.0
                            and primary_rect.height <= 55.0
                            and (primary_rect.x0 >= pg.rect.width * 0.65 or primary_rect.x1 <= pg.rect.width * 0.30)
                        ):
                            skipped_images_stats["exam_header_corner_logo"] += 1
                            continue
                        if not should_extract_exam_figs:
                            skipped_images_stats["exam_skipped_near_dup_or_scan_pii"] += 1
                            continue
                        # For mat-035 (daotao.ai with student email headers), skip full-page screenshot dumps
                        if mid == "it3120-mat-035" and primary_rect.height >= pg.rect.height * 0.80:
                            skipped_images_stats["exam_mat035_fullpage_pii_guard"] += 1
                            continue

                    pil_img = pixmap_to_white_rgb_pil(doc, xref, smask)
                    if pil_img is None:
                        skipped_images_stats["decode_failed"] += 1
                        continue

                    # If exam page has SMask transparency or overlapping dropped small images ON TOP of diagram
                    # (like Moodle drag-and-drop questions in 20251), render the tight page rect
                    # (with annots=False so student Ink scribbles are excluded!).
                    used_render = False
                    if not is_slide and not primary_rect.is_empty and primary_rect.width >= 80 and primary_rect.height >= 45:
                        if smask > 0:
                            pil_img = render_rect_to_pil(pg, primary_rect, scale=2.4)
                            used_render = True
                        else:
                            overlap_rects: list[fitz.Rect] = []
                            base_area = max(1.0, primary_rect.width * primary_rect.height)
                            for im2 in raw_imgs:
                                if im2[0] == xref:
                                    continue
                                for r2 in get_rects_cached(im2[0]):
                                    if (r2.width * r2.height) < base_area * 0.35 and rect_overlap_ratio(r2, primary_rect) >= 0.25:
                                        overlap_rects.append(r2)
                            if overlap_rects:
                                render_box = fitz.Rect(primary_rect)
                                for r2 in overlap_rects:
                                    render_box |= r2
                                pil_img = render_rect_to_pil(pg, render_box, scale=2.4)
                                used_render = True

                    ok, reason = image_is_informative(pil_img)
                    if not ok:
                        skipped_images_stats[reason.split(":")[0]] += 1
                        continue

                    # Trim outer white margins; since natural px already passed MIN_IMG_W x MIN_IMG_H,
                    # preserve compact UML arrow/option symbols whose trimmed ink box is >= 40x24 px.
                    trimmed = trim_white_border(pil_img, pad=6)
                    tw, th = trimmed.size
                    tstat = ImageStat.Stat(trimmed.convert("RGB"))
                    if tw < 40 or th < 24 or max(tstat.stddev) < MIN_STDDEV:
                        skipped_images_stats["trimmed_too_small"] += 1
                        continue
                    if max(tw, th) > MAX_PNG_DIM:
                        ratio = MAX_PNG_DIM / max(tw, th)
                        trimmed = trimmed.resize(
                            (max(1, int(round(tw * ratio))), max(1, int(round(th * ratio)))),
                            Image.Resampling.LANCZOS,
                        )
                    buf = io.BytesIO()
                    trimmed.save(buf, format="PNG", compress_level=6)
                    png_bytes = buf.getvalue()
                    png_sha = sha256_bytes(png_bytes)

                    dedup_map = slide_fig_sha_to_meta if is_slide else exam_fig_sha_to_meta
                    is_small_option = (not is_slide) and (primary_rect.height > 0 and primary_rect.height <= 95 and primary_rect.width <= 320)
                    dtype = classify_diagram_type(clean_text, is_small_option=is_small_option)

                    if png_sha in dedup_map:
                        canon = dedup_map[png_sha]
                        canon["occurrences"].append({
                            "materialId": mid,
                            "page": pnum,
                            "xref": xref,
                            "rectPt": [round(v, 1) for v in primary_rect],
                        })
                        page_fig_records.append({
                            "figureId": canon["figureId"],
                            "file": canon["file"],
                            "reusedFrom": canon["materialId"],
                            "width": canon["width"],
                            "height": canon["height"],
                            "diagramType": dtype,
                            "rectPt": [round(v, 1) for v in primary_rect],
                        })
                        if not primary_rect.is_empty:
                            page_img_refs_for_radio.append((xref, primary_rect, canon["figureId"]))
                        skipped_images_stats["dedup_reused_existing_png"] += 1
                        continue

                    seq += 1
                    fig_id = f"it3120-fig-{short}-p{pnum:02d}-{seq:02d}"
                    dest = OUT_FIGURES / f"{fig_id}.png"
                    dest.write_bytes(png_bytes)
                    file_extracted_figs += 1

                    fig_meta = {
                        "figureId": fig_id,
                        "materialId": mid,
                        "filename": entry["filename"],
                        "folder": entry["folder"],
                        "semester": entry["semester"],
                        "page": pnum,
                        "seq": seq,
                        "xref": xref,
                        "extractionMethod": "page_rect_render_clean" if used_render else "embedded_pixmap_rgb",
                        "file": f"public/figures/it3120/{fig_id}.png",
                        "publicPath": f"/figures/it3120/{fig_id}.png",
                        "naturalPx": [nat_w, nat_h],
                        "width": trimmed.width,
                        "height": trimmed.height,
                        "sizeBytes": len(png_bytes),
                        "sha256": png_sha,
                        "rectPt": [round(v, 1) for v in primary_rect],
                        "diagramType": dtype,
                        "questionRefs": extract_question_refs(clean_text) if not is_slide else [],
                        "slideHeading": (clean_text.strip().splitlines()[0][:100] if is_slide and clean_text.strip() else None),
                        "occurrences": [{
                            "materialId": mid,
                            "page": pnum,
                            "xref": xref,
                            "rectPt": [round(v, 1) for v in primary_rect],
                        }],
                    }
                    dedup_map[png_sha] = fig_meta
                    extracted_figures_index.append(fig_meta)
                    page_fig_records.append({
                        "figureId": fig_id,
                        "file": fig_meta["file"],
                        "reusedFrom": None,
                        "width": trimmed.width,
                        "height": trimmed.height,
                        "diagramType": dtype,
                        "rectPt": [round(v, 1) for v in primary_rect],
                    })
                    if not primary_rect.is_empty:
                        page_img_refs_for_radio.append((xref, primary_rect, fig_id))

            # Collect visual answer markers for exam/quiz PDFs
            page_markers: list[dict[str, Any]] = []
            if not is_slide:
                page_markers = extract_pdf_page_markers(
                    pg, pnum, lines, drawings, page_img_refs_for_radio,
                    is_student_header_pdf=is_student_header_pdf,
                )
                file_markers.extend(page_markers)

            images_per_page[str(pnum)] = {
                "total": len(raw_imgs),
                "big": big_count,
                "extracted": len(page_fig_records),
                "vectorDrawings": drawings_count,
            }

            # Record exam/quiz pages (or extracted slide pages) containing UML diagrams / heavy vector drawings
            if (not is_slide and (big_count > 0 or drawings_count >= 25)) or (is_slide and page_fig_records):
                uml_pages.append({
                    "materialId": mid,
                    "filename": entry["filename"],
                    "folder": entry["folder"],
                    "semester": entry["semester"],
                    "contentType": entry["contentType"],
                    "page": pnum,
                    "totalImages": len(raw_imgs),
                    "bigImages": big_count,
                    "vectorDrawings": drawings_count,
                    "inferredDiagramType": classify_diagram_type(clean_text),
                    "questionRefs": extract_question_refs(clean_text) if not is_slide else [],
                    "figures": page_fig_records,
                    "note": (
                        "Near-duplicate of it3120-mat-022; figures not duplicated." if mid in ("it3120-mat-015", "it3120-mat-016", "it3120-mat-017")
                        else "p1-2 covered by clean it3120-mat-038; p3-14 are handwritten student PII photos (skipped)." if mid == "it3120-mat-019"
                        else "Full-page unreviewed image scan (see scanned-pages.json; not copied to public/figures)." if mid == "it3120-mat-020"
                        else "Full-page scanned exam page (OCR'd via Vision; not blindly copied to public/figures)." if (mid == "it3120-mat-023" and pnum in (10, 11, 21))
                        else "OCR-verified clean UML diagram page (no student header PII)." if (mid == "it3120-mat-035" and pnum == 9)
                        else None
                    ),
                })

            page_bufs.append({
                "page": pnum,
                "totalImages": len(raw_imgs),
                "bigImages": big_count,
                "vectorDrawings": drawings_count,
                "figures": [f["figureId"] for f in page_fig_records],
                "text": clean_text.rstrip(),
                "markers": page_markers,
                "ocrText": None,
                "ocrConfidence": None,
            })

        doc.close()

        if is_slide and scanned_pages_list:
            low_char_slide_summary.append({
                "materialId": mid,
                "filename": entry["filename"],
                "pageCount": pc,
                "lowCharPages": scanned_pages_list,
                "note": "Slide deck cover/divider/thank-you/diagram slides (<40 chars); NOT bulk-OCR'd per resource rule.",
            })

        # Determine effective answer presence combining inventory + discovered visual markers
        marker_counts = Counter(m["kind"] for m in file_markers)
        eff_ans = entry["inventoryAnswerPresence"]
        if eff_ans == "NONE":
            if marker_counts.get("vector_highlight", 0) >= 10 or marker_counts.get("red_text", 0) >= 5:
                eff_ans = "VISUAL_HIGHLIGHT_OR_COLOR_UNVERIFIED"
            elif marker_counts.get("pdf_annot_highlight", 0) >= 5 or marker_counts.get("pdf_annot_ink", 0) >= 5:
                eff_ans = "STUDENT_PDF_ANNOTATIONS"
            elif marker_counts.get("radio_selected_blue", 0) >= 5 or marker_counts.get("radio_selected_moodle", 0) >= 5:
                eff_ans = "SELECTED_RADIO_UNSCORED"

        entry.update({
            "pageCount": pc,
            "totalChars": total_chars,
            "scannedPages": scanned_pages_list,
            "scannedPageCount": len(scanned_pages_list),
            "imagesPerPage": images_per_page,
            "totalEmbeddedImages": total_embedded_images,
            "extractedFigureCount": file_extracted_figs,
            "visualMarkerCount": len(file_markers),
            "visualMarkerSummary": dict(marker_counts),
            "effectiveAnswerPresence": eff_ans,
            "piiRedactions": dict(file_pii_redactions),
            "textFile": f".work/it3120/texts/{slug}.txt",
        })
        if file_markers:
            all_answer_markers[mid] = file_markers
        pdf_page_buffers[mid] = page_bufs
        catalog_out.append(entry)

    # 3. Select up to args.max_ocr (default 35) highest-priority scanned final exam pages
    # Priority order:
    #   P1: it3120-mat-023 (cuối kì 20222) p10, p11, p21 (3 pages)
    #   P2: it3120-mat-035 (thi thử 20242) p9 (1 page)
    #   P3: it3120-mat-024 (cuối kì 20232) p9 (1 page, official solution UML labels)
    #   P4: it3120-mat-020 (cuối kì 20211) p1..p30 (30 pages — online final exam screenshots)
    #   Skip: it3120-mat-035 p7 (blank), it3120-mat-019 p3..p14 (handwritten student PII HOLD),
    #         it3120-mat-020 p31..p46 (deferred beyond 35-page budget)
    def ocr_priority(item: dict[str, Any]) -> tuple[int, int]:
        mid = item["materialId"]
        p = item["page"]
        cls = item["classification"]
        if cls == "blank_page":
            return (99, p)
        if mid == "it3120-mat-019" and p >= 3:
            return (90, p)  # PII-hold handwritten student answer photos
        if mid == "it3120-mat-023":
            return (1, p)
        if mid == "it3120-mat-035":
            return (2, p)
        if mid == "it3120-mat-024":
            return (3, p)
        if mid == "it3120-mat-020":
            return (4, p)
        return (50, p)

    eligible_for_ocr = sorted(scanned_exam_pages, key=ocr_priority)
    selected_ocr_tasks: list[dict[str, Any]] = []
    selected_ids: set[str] = set()
    for item in eligible_for_ocr:
        pr, _ = ocr_priority(item)
        if pr >= 90:
            item["ocrSkippedReason"] = (
                "blank_page_no_image" if item["classification"] == "blank_page"
                else "handwritten_student_solution_pii_hold"
            )
            continue
        if len(selected_ocr_tasks) < args.max_ocr:
            selected_ocr_tasks.append(item)
            selected_ids.add(item["id"])
        else:
            item["ocrSkippedReason"] = f"deferred_beyond_budget_{args.max_ocr}"

    ocr_cache_path = OUT_WORK / "ocr-cache.json"
    ocr_results: dict[str, dict[str, Any]] = {}
    if args.skip_ocr and ocr_cache_path.exists():
        ocr_results = json.loads(ocr_cache_path.read_text(encoding="utf-8"))
        print(f"[OCR] Loaded {len(ocr_results)} cached OCR results from {ocr_cache_path.name}")
    else:
        print(f"[OCR] Running single-process Swift Vision (vi-VT + en-US) on {len(selected_ocr_tasks)} pages...")
        ocr_results = run_swift_vision_ocr(selected_ocr_tasks)
        # Sanitize PII in OCR text before saving cache
        for tid, res in ocr_results.items():
            clean_ocr, red = sanitize_text(res.get("text", ""), is_student_header_pdf=True)
            res["text"] = clean_ocr
            res["piiRedactions"] = red
        ocr_cache_path.write_text(json.dumps(ocr_results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OCR] Completed {len(ocr_results)} pages.")

    # Apply OCR results to scanned_exam_pages & page_buffers
    ocr_by_mid_page: dict[tuple[str, int], dict[str, Any]] = {}
    for item in scanned_exam_pages:
        tid = item["id"]
        if tid in selected_ids and tid in ocr_results:
            res = ocr_results[tid]
            item["ocrPerformed"] = True
            item["ocrOk"] = res.get("ok", False)
            item["ocrCharCount"] = len(res.get("text", "").strip())
            item["ocrLineCount"] = res.get("lineCount", 0)
            item["ocrAvgConfidence"] = res.get("avgConfidence", 0.0)
            item["ocrPiiRedactions"] = res.get("piiRedactions", {})
            item["ocrPreview"] = re.sub(r"\s+", " ", res.get("text", "").strip())[:180]
            ocr_by_mid_page[(item["materialId"], item["page"])] = res

    # 4. Write all PDF text files
    for entry in catalog_out:
        if entry["type"] != "pdf":
            continue
        mid = entry["materialId"]
        slug = entry["slug"]
        bufs = pdf_page_buffers[mid]
        out_lines = [
            f"# FILE: {entry['filename']}",
            f"# MATERIAL_ID: {mid}",
            f"# NFC_PATH: {entry['nfcPath']}",
            f"# TYPE: pdf | PAGES: {entry['pageCount']} | SEMESTER: {entry['semester']} | CONTENT: {entry['contentType']}",
            f"# ANSWERS: inventory={entry['inventoryAnswerPresence']} | effective={entry['effectiveAnswerPresence']}",
        ]
        if entry.get("nearDuplicateNote"):
            out_lines.append(f"# NEAR_DUP_NOTE: {entry['nearDuplicateNote']}")
        out_lines.append("")

        ocr_added_chars = 0
        for pb in bufs:
            pnum = pb["page"]
            out_lines.append(f"=== PAGE {pnum} ===")
            out_lines.append(
                f"[IMAGES_ON_PAGE: {pb['totalImages']}] "
                f"(big>=100x60: {pb['bigImages']}, vector_drawings: {pb['vectorDrawings']})"
            )
            if pb["figures"]:
                out_lines.append(f"[FIGURES: {', '.join(pb['figures'])}]")
            if pb["text"]:
                out_lines.append(pb["text"])
            if (mid, pnum) in ocr_by_mid_page:
                ores = ocr_by_mid_page[(mid, pnum)]
                otxt = ores.get("text", "").strip()
                ocr_added_chars += len(otxt)
                out_lines.append(
                    f"[OCR_VISION_VI_EN confidence={ores.get('avgConfidence', 0.0):.3f} chars={len(otxt)}]"
                )
                out_lines.append(otxt)
                out_lines.append("[/OCR_VISION_VI_EN]")
            if pb["markers"]:
                out_lines.append("--- [VISUAL_ANSWER_MARKERS] ---")
                for mk in pb["markers"]:
                    col = f" color={mk['color']}" if mk.get("color") else ""
                    fig = f" fig={mk['figureId']}" if mk.get("figureId") else ""
                    out_lines.append(f"[MARKED:{mk['kind']}{col}{fig}] {mk['text']}")
            out_lines.append("")

        entry["ocrAddedChars"] = ocr_added_chars
        (OUT_TEXTS / f"{slug}.txt").write_text("\n".join(out_lines), encoding="utf-8")

    # 5. Cross-reference near-duplicate groups on mat-022 / mat-038
    now_iso = datetime.now(timezone.utc).isoformat()
    total_dup_aliases = sum(len(e["duplicateAliases"]) for e in catalog_out)
    catalog_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": now_iso,
        "subjectId": "it3120",
        "sourceRoot": SOURCE_ROOT,
        "summary": {
            "totalFilesDiscovered": total_files_discovered,
            "uniqueFilesBySha256": len(catalog_out),
            "exactDuplicateAliases": total_dup_aliases,
            "nearDuplicateGroupCount": len(nd_groups),
            "slideAndAdminFiles": sum(1 for e in catalog_out if e["isSlide"]),
            "examAndQuizFiles": sum(1 for e in catalog_out if not e["isSlide"]),
            "totalPdfPages": sum(e["pageCount"] for e in catalog_out if e["type"] == "pdf"),
            "totalExtractedCharsTextLayer": sum(e["totalChars"] for e in catalog_out),
            "totalOcrAddedChars": sum(e.get("ocrAddedChars", 0) for e in catalog_out),
            "totalScannedExamPagesUnder40Chars": sum(1 for s in scanned_exam_pages if s["rawCharCount"] < SCANNED_CHAR_THRESHOLD),
            "totalScannedExamEntriesCataloged": len(scanned_exam_pages),
            "ocrPerformedPages": sum(1 for s in scanned_exam_pages if s.get("ocrPerformed")),
            "extractedUniqueFiguresPng": len(extracted_figures_index),
            "extractedExamFiguresPng": sum(1 for f in extracted_figures_index if f["folder"] != "Slide"),
            "extractedSlideFiguresPng": sum(1 for f in extracted_figures_index if f["folder"] == "Slide"),
            "totalFiguresBytes": sum(f["sizeBytes"] for f in extracted_figures_index),
        },
        "nearDuplicateGroups": nd_groups,
        "files": catalog_out,
    }
    (OUT_WORK / "catalog.json").write_text(json.dumps(catalog_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    scanned_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": now_iso,
        "subjectId": "it3120",
        "thresholdCharsPerPage": SCANNED_CHAR_THRESHOLD,
        "ocrBudgetMax": args.max_ocr,
        "ocrEngine": "macOS Swift Vision VNRecognizeTextRequest (.accurate, vi-VT + en-US)",
        "summary": {
            "examPagesUnder40Chars": sum(1 for s in scanned_exam_pages if s["rawCharCount"] < SCANNED_CHAR_THRESHOLD),
            "extraScanOverlayPages": sum(1 for s in scanned_exam_pages if s["rawCharCount"] >= SCANNED_CHAR_THRESHOLD),
            "ocrPerformedCount": sum(1 for s in scanned_exam_pages if s.get("ocrPerformed")),
            "remainingUnocrdCount": sum(1 for s in scanned_exam_pages if not s.get("ocrPerformed")),
            "remainingBreakdown": dict(Counter(
                f"{s['materialId']}:{s['ocrSkippedReason']}"
                for s in scanned_exam_pages if not s.get("ocrPerformed")
            )),
            "lowCharSlidePagesNotOcrd": sum(len(x["lowCharPages"]) for x in low_char_slide_summary),
        },
        "examPages": [
            {k: v for k, v in s.items() if k != "rawPath"}
            for s in scanned_exam_pages
        ],
        "lowCharSlideDecks": low_char_slide_summary,
    }
    (OUT_WORK / "scanned-pages.json").write_text(json.dumps(scanned_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    markers_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": now_iso,
        "subjectId": "it3120",
        "note": (
            "Visual/XML/annotation answer indicators extracted directly from source PDFs/DOCX. "
            "IMPORTANT: Student highlights/ink circles/unscored blue radios are NOT official verified keys — "
            "verify against slides/official keys before setting VERIFIED vs PROVISIONAL vs CONFLICTING."
        ),
        "summaryByMaterial": {
            mid: {
                "filename": pdf_entry_by_id[mid]["filename"],
                "total": len(mks),
                "byKind": dict(Counter(m["kind"] for m in mks)),
            }
            for mid, mks in all_answer_markers.items()
        },
        "markersByMaterial": all_answer_markers,
    }
    (OUT_WORK / "answer-markers.json").write_text(json.dumps(markers_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    uml_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": now_iso,
        "subjectId": "it3120",
        "minPixelThreshold": [MIN_IMG_W, MIN_IMG_H],
        "skippedMaterialsPolicy": {
            "it3120-mat-015": "Near-duplicate of it3120-mat-022 p1-4 (oosad-pp2-1); reuse mat-022 figures.",
            "it3120-mat-016": "Near-duplicate of it3120-mat-022 p1-4 (oosad-pp2-1); reuse mat-022 figures.",
            "it3120-mat-017": "Near-duplicate of it3120-mat-022 p5-8 (oosad-pp2-2); reuse mat-022 figures.",
            "it3120-mat-019": "p1-2 covered by clean it3120-mat-038; p3-14 are handwritten student PII photos (HOLD_PRIVACY).",
            "it3120-mat-020": "46 full-page unreviewed image scans (cataloged in scanned-pages.json, not published raw).",
        },
        "summary": {
            "totalUniqueExtractedPngs": len(extracted_figures_index),
            "examUniquePngs": sum(1 for f in extracted_figures_index if f["folder"] != "Slide"),
            "slideUniquePngs": sum(1 for f in extracted_figures_index if f["folder"] == "Slide"),
            "totalSizeBytes": sum(f["sizeBytes"] for f in extracted_figures_index),
            "byDiagramType": dict(Counter(f["diagramType"] for f in extracted_figures_index).most_common()),
            "byMaterial": dict(Counter(f["materialId"] for f in extracted_figures_index)),
            "skippedImageCounts": dict(skipped_images_stats),
            "catalogedDiagramPages": len(uml_pages),
        },
        "figures": extracted_figures_index,
        "pagesWithDiagrams": uml_pages,
    }
    (OUT_WORK / "uml-and-figures.json").write_text(json.dumps(uml_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== EXTRACTION SUMMARY ===")
    print(json.dumps(catalog_doc["summary"], ensure_ascii=False, indent=2))
    print("Skipped image stats:", dict(skipped_images_stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
