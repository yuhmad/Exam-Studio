#!/opt/anaconda3/bin/python3
"""
Lossless read-only exam & quiz structured parser + cross-source deduplicator & conflict detector
for Exam Studio v1.0 (Task PARSE-OFFICIAL).

STRICTLY READ-ONLY on source PDFs (`ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/`).
Reads `.work/ocr/*.json` and `.work/ocr/vector-keys.json`.

Writes ONLY inside `.work/parsed/`:
  - it3180-mat-076.json
  - it3180-mat-080.json
  - it3180-mat-071.json
  - it3180-lms-quizzes.json
  - it3120-exams-structured.json
  - it3190-exams-structured.json
  - conflicts-detected.json
  - parse-summary.json

Run: /opt/anaconda3/bin/python3 scripts/parse_structured_exams.py
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

fitz.TOOLS.mupdf_display_errors(False)
fitz.TOOLS.mupdf_display_warnings(False)

WORKSPACE = Path(__file__).resolve().parent.parent
OCR_DIR = WORKSPACE / ".work" / "ocr"
OUT_DIR = WORKSPACE / ".work" / "parsed"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")
GREETING_RE = re.compile(r"Hi,\s+[^\.\n]{1,40}\.\s+When you submit this form", re.I)
STUDOCU_DL_RE = re.compile(r"(?:Downloaded by\s+[^\n]{1,80}|messages\.downloaded_by)", re.I)
STUDOCU_ID_RE = re.compile(r"lOMoARcPSD\|\d+", re.I)
LMS_URL_RE = re.compile(
    r"(?:https?://)?[A-Za-z0-9.\-:]*(?:lms\.hust\.edu\.vn|blearning\.hust\.edu\.vn|"
    r"study\.soict\.ai|soict\.daotao\.ai|daotao\.ai|bangoc\.bk|192\.168\.\d+\.\d+/moodle|"
    r"t?forms\.office\.com)[^\s<>\"')]*",
    re.I,
)
QUERY_TOKEN_RE = re.compile(r"(attempt=\d+|cmid=\d+|fbclid=[A-Za-z0-9_-]+|id=[A-Za-z0-9_-]{12,})", re.I)
ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
PUA_RE = re.compile(r"[\ue000-\uf8ff]")


def _is_date8(v: str) -> bool:
    return 1 <= int(v[4:6]) <= 12 and 1 <= int(v[6:8]) <= 31


def sanitize(text: str) -> str:
    """Clean zero-width/PUA artifacts and strictly redact any PII or LMS query tokens."""
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text)
    s = ZW_RE.sub("", s)
    s = PUA_RE.sub(" ", s)
    s = s.replace("\xa0", " ")
    s = EMAIL_RE.sub("[REDACTED_EMAIL]", s)
    s = GREETING_RE.sub("Hi, [REDACTED_USER]. When you submit this form", s)
    s = STUDOCU_DL_RE.sub("", s)
    s = STUDOCU_ID_RE.sub("", s)
    s = LMS_URL_RE.sub("", s)
    s = QUERY_TOKEN_RE.sub("", s)
    s = PHONE_RE.sub(
        lambda m: "[REDACTED_PHONE]" if _is_vn_phone(m.group(0)) else m.group(0),
        s,
    )
    s = MSSV_RE.sub(lambda m: m.group(1) if _is_date8(m.group(1)) else "[REDACTED_MSSV]", s)
    return s


def _is_vn_phone(raw: str) -> bool:
    d = re.sub(r"\D", "", raw)
    if d.startswith("84"):
        d = "0" + d[2:]
    return len(d) == 10 and d not in {"0123456789", "0987654321", "0912345678", "0901234567", "0900000000"}


def clean_inline(text: str) -> str:
    return re.sub(r"\s+", " ", sanitize(text)).strip()


def clean_multiline(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in sanitize(text).splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def fix_tex_glued_spaces(text: str) -> str:
    """Clean tiny spacing glitches occasionally emitted by pdfTeX extraction without altering wording."""
    s = re.sub(r"[ \t]+", " ", text).strip()
    return s


def norm_for_hash(text: str) -> str:
    """Normalize Vietnamese/English question stem for cross-source deduplication."""
    s = unicodedata.normalize("NFC", text).lower()
    s = s.replace("đ", "d")
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")
    s = re.sub(r"^(?:cau|question|bai|q-?)\s*\d+[\.\:\)]*\s*", "", s)
    s = re.sub(r"\(\s*\d+(?:[.,]\d+)?\s*(?:points?|diem|d)\s*\)", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def stem_hash(text: str) -> str:
    n = norm_for_hash(text)
    if len(n) < 18:
        return ""
    return hashlib.sha1(n.encode("utf-8")).hexdigest()[:16]


def build_disk_map() -> dict[str, str]:
    m: dict[str, str] = {}
    for root in ("ML&DM IT3190", "CNPM IT3180", "PTTKHT IT3120"):
        for dp, _, fn in os.walk(WORKSPACE / root):
            for f in fn:
                if f == ".DS_Store":
                    continue
                full = os.path.join(dp, f)
                rel = unicodedata.normalize("NFC", os.path.relpath(full, WORKSPACE))
                m[rel] = full
    return m


def load_ocr(material_id: str) -> dict[str, Any] | None:
    fp = OCR_DIR / f"{material_id}.json"
    if not fp.exists():
        return None
    return json.loads(fp.read_text("utf-8"))


def infer_question_type_hint(stem: str, options: list[dict[str, Any]], key_labels: list[str]) -> str:
    low = stem.lower()
    if len(key_labels) > 1:
        return "multiple_choice"
    if re.search(r"(select one or more|chọn tất cả|chọn nhiều|chọn các đáp án|chọn 2|chọn 3|choose all that apply|multiple answers)", low):
        return "multiple_choice"
    if len(options) == 2:
        ot = {norm_for_hash(o.get("text", "")) for o in options}
        if ot <= {"dung", "sai", "true", "false"}:
            return "true_false"
    return "single_choice"


def has_position_dependent_option(options: list[dict[str, Any]]) -> bool:
    pat = re.compile(r"(tất cả các (?:đáp án|lựa chọn|phương án|ý|câu trả lời)|cả [a-d] và [a-d]|all of the above|none of the above|both [a-d] and [a-d]|không có (?:đáp án|phương án) nào đúng|tất cả đều (?:đúng|sai))", re.I)
    return any(pat.search(o.get("text", "")) for o in options)


def round_rgb(col: tuple[float, ...] | None) -> tuple[float, ...] | None:
    if col is None:
        return None
    return tuple(round(float(x), 2) for x in col)


# =============================================================================
# 1. AMC LaTeX 2-column parser (`it3180-mat-076` & `it3180-mat-080`)
# =============================================================================

def parse_amc_exam(
    disk_path: str,
    material_id: str,
    rel_path: str,
    title: str,
    semester: str | None,
    course_code: str,
    question_page_end: int,
    expected_q: int,
    vkey_entry: dict[str, Any],
) -> dict[str, Any]:
    """
    Column-aware lossless parser for AMC LaTeX 2-column exams.
    Uses exact word-level coordinates & 8.6x8.6pt box rects to cleanly separate
    chapter headings, stems, code blocks, options (A/B/C/D even when horizontal),
    and embedded image/diagram rects.
    """
    doc = fitz.open(disk_path)
    vk_by_q = {int(c["questionNumber"]): c for c in vkey_entry["candidates"]}

    # Build linear reading-order stream of column slices: (page, col, x_min, x_max, lines, boxes, images)
    stream_items: list[dict[str, Any]] = []
    for pi in range(1, question_page_end + 1):
        pg = doc[pi - 1]
        pw, ph = pg.rect.width, pg.rect.height
        mid_x = pw * 0.492
        img_rects = []
        for info in pg.get_image_info(xrefs=True):
            ir = fitz.Rect(info["bbox"])
            if ir.width >= 20 and ir.height >= 20:
                img_rects.append(ir)

        # Collect AMC option boxes (8.6x8.6pt)
        page_boxes = []
        seen_box = set()
        for d in pg.get_drawings():
            r = d["rect"]
            if not (7.8 <= r.width <= 9.2 and 7.8 <= r.height <= 9.2 and abs(r.width - r.height) <= 0.8):
                continue
            if r.y0 < 75 or r.y0 > ph - 28:
                continue
            f = round_rgb(d.get("fill"))
            c = round_rgb(d.get("color"))
            if f not in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) or c != (0.0, 0.0, 0.0):
                continue
            bk = (round(r.x0, 1), round(r.y0, 1))
            if bk in seen_box:
                continue
            seen_box.add(bk)
            col = 0 if r.x0 < mid_x else 1
            page_boxes.append({"col": col, "rect": r, "filled": f == (0.0, 0.0, 0.0), "ym": (r.y0 + r.y1) / 2.0})

        # Extract text spans with font flags (detect monospace/code + bold chapter headers)
        raw_dict = pg.get_text("dict")
        # Group spans into column-split line segments
        col_lines: dict[int, list[dict[str, Any]]] = {0: [], 1: []}
        for blk in raw_dict["blocks"]:
            if blk["type"] != 0:
                continue
            for ln in blk["lines"]:
                lb = fitz.Rect(ln["bbox"])
                if lb.y0 < 62 or lb.y1 > ph - 22:
                    # Skip AMC header barcode markers / page footer
                    txt_h = "".join(sp["text"] for sp in ln["spans"]).strip()
                    if re.match(r"^[y\+\d/\s]+$", txt_h) or lb.y0 < 40 or lb.y1 > ph - 18:
                        continue
                # Split spans in case PyMuPDF merged left and right column on same y
                by_col: dict[int, list[dict[str, Any]]] = {0: [], 1: []}
                for sp in ln["spans"]:
                    if not sp["text"]:
                        continue
                    sx = sp["bbox"][0]
                    c_idx = 0 if sx < mid_x else 1
                    by_col[c_idx].append(sp)
                for c_idx, sps in by_col.items():
                    if not sps:
                        continue
                    sps.sort(key=lambda s: s["bbox"][0])
                    x0 = min(s["bbox"][0] for s in sps)
                    y0 = min(s["bbox"][1] for s in sps)
                    x1 = max(s["bbox"][2] for s in sps)
                    y1 = max(s["bbox"][3] for s in sps)
                    # Join with space if gap > 1.8pt to fix pdfTeX zero-space seams cleanly
                    parts: list[str] = []
                    prev_x1 = None
                    is_mono = False
                    is_bold = False
                    max_size = 0.0
                    for sp in sps:
                        t = sp["text"]
                        font_low = sp["font"].lower()
                        if any(k in font_low for k in ("tt", "mono", "courier", "consolas", "cmtt", "ectt", "lmtt")):
                            is_mono = True
                        if sp["flags"] & 16 or "bx" in font_low or "bold" in font_low:
                            is_bold = True
                        max_size = max(max_size, sp["size"])
                        if prev_x1 is not None and (sp["bbox"][0] - prev_x1) > 1.7 and parts and not parts[-1].endswith(" ") and not t.startswith(" "):
                            parts.append(" ")
                        parts.append(t)
                        prev_x1 = sp["bbox"][2]
                    txt = sanitize("".join(parts))
                    if not txt.strip():
                        continue
                    col_lines[c_idx].append({
                        "page": pi,
                        "col": c_idx,
                        "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                        "ym": (y0 + y1) / 2.0,
                        "text": txt.strip(),
                        "spans": sps,
                        "isMono": is_mono,
                        "isBold": is_bold,
                        "maxSize": max_size,
                    })

        for c_idx in (0, 1):
            # Cluster line fragments sharing the same visual baseline (within 2.6pt, fixes 0.1pt pdfTeX y-jitter like 'Câu 1:' 204.9 vs stem 204.8!)
            raw_cl = sorted(col_lines[c_idx], key=lambda l: (l["ym"], l["x0"]))
            merged_cl: list[dict[str, Any]] = []
            for ln in raw_cl:
                if merged_cl and abs(ln["ym"] - merged_cl[-1]["ym"]) <= 2.6:
                    prev = merged_cl[-1]
                    all_sps = sorted(prev["spans"] + ln["spans"], key=lambda s: s["bbox"][0])
                    parts_m: list[str] = []
                    px1 = None
                    for sp in all_sps:
                        t = sp["text"]
                        if px1 is not None and (sp["bbox"][0] - px1) > 1.7 and parts_m and not parts_m[-1].endswith(" ") and not t.startswith(" "):
                            parts_m.append(" ")
                        parts_m.append(t)
                        px1 = sp["bbox"][2]
                    prev["spans"] = all_sps
                    prev["x0"] = min(prev["x0"], ln["x0"])
                    prev["y0"] = min(prev["y0"], ln["y0"])
                    prev["x1"] = max(prev["x1"], ln["x1"])
                    prev["y1"] = max(prev["y1"], ln["y1"])
                    prev["ym"] = (prev["y0"] + prev["y1"]) / 2.0
                    prev["text"] = sanitize("".join(parts_m)).strip()
                    prev["isMono"] = prev["isMono"] or ln["isMono"]
                    prev["isBold"] = prev["isBold"] or ln["isBold"]
                    prev["maxSize"] = max(prev["maxSize"], ln["maxSize"])
                else:
                    merged_cl.append(dict(ln))
            # Guard: if an option box fragment somehow stayed merged with a new 'Câu N:' further down/right, keep clean
            c_lines = sorted(merged_cl, key=lambda l: (l["y0"], l["x0"]))
            c_boxes = sorted([b for b in page_boxes if b["col"] == c_idx], key=lambda b: (round(b["rect"].y0, 1), b["rect"].x0))
            c_imgs = [ir for ir in img_rects if (ir.x0 + ir.x1) / 2.0 < mid_x] if c_idx == 0 else [ir for ir in img_rects if (ir.x0 + ir.x1) / 2.0 >= mid_x]
            stream_items.append({
                "page": pi,
                "col": c_idx,
                "xMin": 0.0 if c_idx == 0 else mid_x,
                "xMax": mid_x if c_idx == 0 else pw,
                "lines": c_lines,
                "boxes": c_boxes,
                "images": c_imgs,
                "pageWidth": pw,
                "pageHeight": ph,
            })

    # Walk column stream, tracking Chapter headers and splitting by "Câu N:"
    current_chapter: str | None = None
    questions_raw: dict[int, dict[str, Any]] = {}
    cur_qn: int | None = None

    for sl in stream_items:
        pi = sl["page"]
        lines = sl["lines"]
        boxes = sl["boxes"]
        imgs = sl["images"]

        # Map each image rect in this column to the question above/containing it later
        q_starts_in_col: list[tuple[float, int]] = []
        # Skip exam title header block on page 1 col 0 before first chapter/Câu 1
        for ln in lines:
            txt = ln["text"]
            # Check Chapter heading e.g. "1 Chapter 1: Overview of Software Engineering"
            m_ch = re.match(r"^(?:\d+\s+)?(Chapter\s+\d+\s*:.+)$", txt)
            if m_ch and ln["isBold"] and ln["maxSize"] >= 10.5:
                current_chapter = clean_inline(m_ch.group(1))
                continue
            # Check standalone question start "Câu N:" (relax x0 slightly for indented AMC cols)
            m_q = re.match(r"^Câu\s+(\d+)\s*:\s*(.*)$", txt)
            if not m_q and re.search(r"\bCâu\s+(\d+)\s*:", txt):
                # Split if a line inside a column accidentally glued previous word + 'Câu N:'
                ms = re.search(r"\bCâu\s+(\d+)\s*:\s*(.*)$", txt)
                if ms and 1 <= int(ms.group(1)) <= expected_q and int(ms.group(1)) not in questions_raw:
                    # Only split if previous tail isn't referring to another question in prose ("xem Câu 3:")
                    before = txt[: ms.start()].strip()
                    if not re.search(r"(?:xem|từ|ở|của|như|theo|trong)\s*$", before, re.I):
                        if cur_qn is not None and before:
                            questions_raw[cur_qn]["rawSegments"].append({
                                "page": pi, "col": sl["col"], "x0": ln["x0"], "y0": ln["y0"], "ym": ln["ym"],
                                "text": before, "spans": [s for s in ln["spans"] if s["bbox"][0] < ln["x0"] + len(before) * 6],
                                "isMono": ln["isMono"], "isStart": False,
                            })
                        m_q = ms
            if m_q and (ln["isBold"] or ln["x0"] < sl["xMin"] + 160 or int(m_q.group(1)) == (cur_qn or 0) + 1):
                qn = int(m_q.group(1))
                if 1 <= qn <= expected_q:
                    cur_qn = qn
                    q_starts_in_col.append((ln["y0"], qn))
                    rest = m_q.group(2).strip()
                    qrec = questions_raw.setdefault(qn, {
                        "questionNumber": str(qn),
                        "pdfPage": pi,
                        "pages": [pi],
                        "chapterHeading": current_chapter,
                        "rawSegments": [],
                        "boxes": [],
                        "imageBboxes": [],
                        "hasCode": False,
                    })
                    if pi not in qrec["pages"]:
                        qrec["pages"].append(pi)
                    if rest:
                        qrec["rawSegments"].append({
                            "page": pi, "col": sl["col"], "x0": ln["x0"], "y0": ln["y0"], "ym": ln["ym"],
                            "text": rest, "spans": ln["spans"], "isMono": ln["isMono"], "isStart": True,
                        })
                    continue
            if cur_qn is None:
                continue
            qrec = questions_raw[cur_qn]
            if pi not in qrec["pages"]:
                qrec["pages"].append(pi)
            if ln["isMono"]:
                qrec["hasCode"] = True
            qrec["rawSegments"].append({
                "page": pi, "col": sl["col"], "x0": ln["x0"], "y0": ln["y0"], "ym": ln["ym"],
                "text": txt, "spans": ln["spans"], "isMono": ln["isMono"], "isStart": False,
            })

        # Assign AMC option boxes in this column to nearest preceding question
        for bx in boxes:
            r = bx["rect"]
            prev = [q for (qy, q) in q_starts_in_col if qy <= r.y0 + 3]
            target_q = prev[-1] if prev else (max(questions_raw.keys()) if questions_raw else None)
            if target_q is not None:
                # Use spans to read box letter accurately
                questions_raw[target_q]["boxes"].append({
                    "page": pi, "col": sl["col"],
                    "x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1, "ym": bx["ym"],
                    "filled": bx["filled"],
                })

        # Assign images in this column to nearest preceding question
        for ir in imgs:
            prev = [q for (qy, q) in q_starts_in_col if qy <= ir.y0 + 8]
            target_q = prev[-1] if prev else (max(questions_raw.keys()) if questions_raw else None)
            if target_q is not None:
                questions_raw[target_q]["imageBboxes"].append({
                    "page": pi,
                    "rectPt": [round(ir.x0, 1), round(ir.y0, 1), round(ir.x1, 1), round(ir.y1, 1)],
                    "bbox": {
                        "x": round(ir.x0 / sl["pageWidth"], 4),
                        "y": round(ir.y0 / sl["pageHeight"], 4),
                        "w": round(ir.width / sl["pageWidth"], 4),
                        "h": round(ir.height / sl["pageHeight"], 4),
                    },
                })

    # Reconstruct exact stem & options A/B/C/D for each question using box coordinates!
    parsed_questions = []
    for qn in range(1, expected_q + 1):
        qr = questions_raw.get(qn)
        vk = vk_by_q.get(qn)
        if not qr:
            parsed_questions.append({
                "questionNumber": str(qn),
                "parseWarning": "QUESTION_NOT_FOUND_IN_STREAM",
                "detectedKeyLabels": vk["selectedOptionLabels"] if vk else [],
            })
            continue

        segs = qr["rawSegments"]
        qboxes = sorted(qr["boxes"], key=lambda b: (b["page"], b["col"], round(b["ym"], 0), b["x0"]))
        # Determine stem segments (everything BEFORE first box in reading order)
        if qboxes:
            fb = qboxes[0]
            first_key = (fb["page"], fb["col"], fb["y0"] - 4.0)
        else:
            first_key = (9999, 9, 9999.0)

        stem_lines: list[str] = []
        code_lines: list[str] = []
        opt_segs: list[dict[str, Any]] = []
        for sg in segs:
            sk = (sg["page"], sg["col"], sg["ym"])
            if sk < first_key:
                if sg["isMono"]:
                    code_lines.append(sg["text"])
                stem_lines.append(sg["text"])
            else:
                opt_segs.append(sg)

        # Split horizontal options on the same line if 2+ boxes share same (page, col, ym ± 5pt)
        # Group option boxes into ordered slots (A, B, C, D)
        options_map: list[dict[str, Any]] = []
        for idx, b in enumerate(qboxes):
            # Extract text inside/after box until next box on same row
            same_row_right = [ob for ob in qboxes if ob["page"] == b["page"] and ob["col"] == b["col"] and abs(ob["ym"] - b["ym"]) <= 5.5 and ob["x0"] > b["x0"] + 2]
            x_limit = min(ob["x0"] - 2 for ob in same_row_right) if same_row_right else 9999.0
            # Find next box below in same sub-column for multi-line wrapped options
            below_boxes = [ob for ob in qboxes if ob["page"] == b["page"] and ob["col"] == b["col"] and ob["ym"] > b["ym"] + 5.5 and abs(ob["x0"] - b["x0"]) < 45]
            next_row_boxes = [ob for ob in qboxes if ob["page"] == b["page"] and ob["col"] == b["col"] and ob["ym"] > b["ym"] + 5.5]
            cand_below = below_boxes if (same_row_right and below_boxes) else next_row_boxes
            y_limit = min((ob["y0"] - 1.5 for ob in cand_below), default=9999.0)

            # Read exact label inside box & option text spans right of box
            label_found = None
            text_parts: list[str] = []
            for sg in opt_segs:
                if sg["page"] != b["page"] or sg["col"] != b["col"]:
                    continue
                if sg["ym"] < b["y0"] - 3.5 or sg["ym"] > y_limit:
                    continue
                # Extract individual spans belonging to [b.x0 - 2, x_limit]
                row_sps = []
                for sp in sg["spans"]:
                    sx0, sy0, sx1, sy1 = sp["bbox"]
                    sym = (sy0 + sy1) / 2.0
                    st = sanitize(sp["text"])
                    if not st:
                        continue
                    if sx0 >= b["x0"] - 3.5 and sx1 <= b["x1"] + 3.5 and abs(sym - b["ym"]) <= 5.5 and re.fullmatch(r"[A-F]", st.strip()):
                        label_found = st.strip()
                        continue
                    if sx0 >= b["x0"] - 1.0 and sx0 < x_limit:
                        # Exclude text belonging to a neighboring box left of x0 on wrapped lines
                        if same_row_right and sx0 >= x_limit:
                            continue
                        row_sps.append((sx0, sx1, st))
                if row_sps:
                    row_sps.sort(key=lambda t: t[0])
                    line_buf = []
                    px1 = None
                    for sx0, sx1, st in row_sps:
                        if px1 is not None and (sx0 - px1) > 1.7 and line_buf and not line_buf[-1].endswith(" ") and not st.startswith(" "):
                            line_buf.append(" ")
                        line_buf.append(st)
                        px1 = sx1
                    joined = "".join(line_buf).strip()
                    if joined:
                        text_parts.append(joined)

            # Fallback if an option starts at bottom of col/page and wraps into next col/page
            lbl = label_found or (chr(ord("A") + idx) if idx < 6 else f"OPT{idx+1}")
            opt_text = fix_tex_glued_spaces(" ".join(text_parts))
            # Strip leading duplicate label if it leaked outside box bbox
            opt_text = re.sub(rf"^{re.escape(lbl)}\s+(?=\S)", "", opt_text) if label_found is None else opt_text
            options_map.append({
                "id": f"opt-{lbl.lower()}",
                "label": lbl,
                "text": opt_text,
                "isFilledInlineBox": b["filled"],
            })

        # Ensure options ordered by label if A/B/C/D present cleanly
        key_labels = vk["selectedOptionLabels"] if vk else [o["label"] for o in options_map if o["isFilledInlineBox"]]
        inline_filled = [o["label"] for o in options_map if o["isFilledInlineBox"]]
        stem_txt = fix_tex_glued_spaces("\n".join(stem_lines) if qr["hasCode"] else " ".join(stem_lines))
        q_type = infer_question_type_hint(stem_txt, options_map, key_labels)

        parsed_questions.append({
            "questionNumber": str(qn),
            "pdfPage": qr["pdfPage"],
            "pdfPages": qr["pages"],
            "chapterHeading": qr["chapterHeading"],
            "stem": stem_txt,
            "stemHash": stem_hash(stem_txt),
            "questionTypeHint": q_type,
            "disableOptionShuffleHint": has_position_dependent_option(options_map),
            "options": [{"id": o["id"], "label": o["label"], "text": o["text"]} for o in options_map],
            "detectedKeyLabels": key_labels,
            "detectedKeyTexts": [o["text"] for o in options_map if o["label"] in key_labels],
            "inlineFilledLabels": inline_filled,
            "omrFilledLabels": vk["omrLabels"] if vk else [],
            "keyAgreement": vk["agreement"] if vk else "INLINE_ONLY",
            "keyProvenance": {
                "authority": "OFFICIAL_AMC_CORRECTED_VECTOR_BOX",
                "materialId": material_id,
                "pdfPage": qr["pdfPage"],
                "omrPage": vk["omrPage"] if vk else None,
                "confidence": vk["confidence"] if vk else 0.9,
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            },
            "hasCodeFormatting": qr["hasCode"],
            "codeLinesPreview": code_lines[:15] if code_lines else [],
            "hasFigure": len(qr["imageBboxes"]) > 0,
            "figureBboxes": qr["imageBboxes"],
            "parseWarnings": [
                w for w in (
                    "FEWER_THAN_4_OPTIONS" if len(options_map) < 4 else None,
                    "EMPTY_OPTION_TEXT" if any(not o["text"] for o in options_map) and not qr["imageBboxes"] else None,
                    "EMPTY_STEM" if len(stem_txt) < 8 else None,
                    "INLINE_KEY_DIFF" if set(inline_filled) != set(key_labels) else None,
                ) if w
            ],
        })

    doc.close()
    multi_cnt = sum(1 for q in parsed_questions if q.get("questionTypeHint") == "multiple_choice")
    tf_cnt = sum(1 for q in parsed_questions if q.get("questionTypeHint") == "true_false")
    fig_cnt = sum(1 for q in parsed_questions if q.get("hasFigure"))
    code_cnt = sum(1 for q in parsed_questions if q.get("hasCodeFormatting"))
    warn_cnt = sum(1 for q in parsed_questions if q.get("parseWarnings"))
    return {
        "schemaVersion": "1.0.0",
        "generatedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "materialId": material_id,
        "subjectId": "it3180",
        "relativePath": rel_path,
        "title": title,
        "semester": semester,
        "relatedCourseCode": course_code,
        "expectedQuestions": expected_q,
        "parsedCount": len(parsed_questions),
        "inlineAndOmrExactMatches": vkey_entry["inlineAndOmrExactMatches"],
        "counts": {
            "single_choice": len(parsed_questions) - multi_cnt - tf_cnt,
            "multiple_choice": multi_cnt,
            "true_false": tf_cnt,
            "withFigure": fig_cnt,
            "withCode": code_cnt,
            "withParseWarnings": warn_cnt,
        },
        "questions": parsed_questions,
    }


# =============================================================================
# 2. Microsoft Forms `it3180-mat-071` parser (Section A 100/100 + Section B 97/100)
# =============================================================================

def parse_msforms_071(disk_path: str) -> dict[str, Any]:
    """
    `it3180-mat-071` (103p) merges TWO Microsoft Forms attempts:
      - Section A (p1–p48): '20231 - IT3180 - NM CNPM Ôn tập tổng hợp (lớp chiều thứ 6)', Points: 100/100 (English UI)
      - Section B (p49–p103): 'Quiz nhập môn CNPM 1' (07/03/2023), Điểm: 97/100 (Vietnamese UI)
    Fixes Q59 (p27, 2x2 image grid where selected radio circle is at x=318.7).
    """
    doc = fitz.open(disk_path)

    def _parse_section_a() -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for pi in range(1, 49):
            pg = doc[pi - 1]
            pw, ph = pg.rect.width, pg.rect.height
            imgs = [fitz.Rect(i["bbox"]) for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 30 and fitz.Rect(i["bbox"]).height >= 30]
            words = pg.get_text("words")
            # Detect visual text lines (skip chrome print header y<28 and footer y>ph-28)
            by_y: dict[int, list[tuple[Any, ...]]] = defaultdict(list)
            for w in words:
                if w[1] < 28 or w[3] > ph - 26:
                    continue
                if re.fullmatch(r"\d+/\d+", w[4]) and w[1] > ph - 32:
                    continue
                by_y[round(w[1] / 3.0) * 3].append(w)
            raw_vlines = []
            for yk in sorted(by_y.keys()):
                ws = sorted(by_y[yk], key=lambda x: x[0])
                x0 = ws[0][0]
                y0 = ws[0][1]
                txt = clean_inline(" ".join(w[4] for w in ws))
                if not txt:
                    continue
                if pi == 1 and y0 < 235:
                    continue
                raw_vlines.append((y0, x0, txt, ws))
            # Merge split two-line verdict ('Correct' followed by '1/1 Points' on adjacent baseline)
            vi = 0
            while vi < len(raw_vlines):
                y0, x0, txt, ws = raw_vlines[vi]
                if re.match(r"^(?:Correct|Incorrect)\s+\d+/\d+\s+Points$", txt):
                    events.append({"page": pi, "y": y0, "x": x0, "kind": "verdict", "text": txt})
                    vi += 1
                elif txt in ("Correct", "Incorrect") and vi + 1 < len(raw_vlines) and re.match(r"^\d+/\d+\s+Points$", raw_vlines[vi + 1][2]):
                    events.append({"page": pi, "y": y0, "x": x0, "kind": "verdict", "text": f"{txt} {raw_vlines[vi + 1][2]}"})
                    vi += 2
                elif re.match(r"^\d+/\d+\s+Points$", txt) and vi + 1 < len(raw_vlines) and raw_vlines[vi + 1][2] in ("Correct", "Incorrect"):
                    events.append({"page": pi, "y": y0, "x": x0, "kind": "verdict", "text": f"{raw_vlines[vi + 1][2]} {txt}"})
                    vi += 2
                else:
                    events.append({"page": pi, "y": y0, "x": x0, "kind": "line", "text": txt, "words": ws})
                    vi += 1

            # Detect ALL filled gray option controls (0.74, 0.74, 0.74) ANYWHERE horizontally (fixes Q59 x=318.7!)
            seen_sel = set()
            for d in pg.get_drawings():
                r = d["rect"]
                f = round_rgb(d.get("fill"))
                if f == (0.74, 0.74, 0.74) and 11.0 <= r.width <= 19.0 and 11.0 <= r.height <= 19.0:
                    k = (round(r.x0, 0), round(r.y0, 0))
                    if k in seen_sel:
                        continue
                    seen_sel.add(k)
                    ym = (r.y0 + r.y1) / 2.0
                    # For 2-column grid (e.g. Q59 x=318.7), limit rightward text search to column width
                    x_max = (pw * 0.50) if r.x0 < pw * 0.45 and any(abs(w[1] - r.y0) < 12 and w[0] > pw * 0.48 and w[4].startswith("Option") for w in words) else (pw - 20)
                    near = sorted([w for w in words if abs(((w[1] + w[3]) / 2.0) - ym) <= 10.5 and w[0] >= r.x1 + 1 and w[0] <= x_max], key=lambda w: w[0])
                    opt_txt = clean_inline(" ".join(w[4] for w in near))
                    events.append({
                        "page": pi, "y": r.y0, "x": r.x0, "kind": "selected",
                        "text": opt_txt,
                        "isCheckbox": len(d.get("items", [])) <= 5,  # rect vs curves
                        "rectPt": [round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)],
                    })
            for ir in imgs:
                if ir.y0 >= 28 and ir.y1 <= ph - 26:
                    events.append({
                        "page": pi, "y": ir.y0, "x": ir.x0, "kind": "image",
                        "rectPt": [round(ir.x0, 1), round(ir.y0, 1), round(ir.x1, 1), round(ir.y1, 1)],
                    })

            # Also track unselected empty radio/checkbox outlines (white fill 15x15 or dark stroke 14..18pt)
            seen_opt = set()
            for d in pg.get_drawings():
                r = d["rect"]
                c = round_rgb(d.get("color"))
                f = round_rgb(d.get("fill"))
                if 13.0 <= r.width <= 19.0 and 13.0 <= r.height <= 19.0 and abs(r.width - r.height) <= 1.5:
                    if f in ((1.0, 1.0, 1.0), (0.74, 0.74, 0.74)) or (c and c != (1.0, 1.0, 1.0)):
                        k = (round(r.x0, 0), round(r.y0, 0))
                        if k in seen_opt:
                            continue
                        seen_opt.add(k)
                        ym = (r.y0 + r.y1) / 2.0
                        x_max = (pw * 0.50) if (r.x0 < pw * 0.45 and any(abs(((d2["rect"].y0+d2["rect"].y1)/2)-ym) < 10 and d2["rect"].x0 > pw*0.45 and 13<=d2["rect"].width<=19 for d2 in pg.get_drawings())) else (pw - 20)
                        near = sorted([w for w in words if abs(((w[1] + w[3]) / 2.0) - ym) <= 10.5 and w[0] >= r.x1 + 1 and w[0] <= x_max], key=lambda w: w[0])
                        opt_txt = clean_inline(" ".join(w[4] for w in near))
                        if opt_txt:
                            events.append({
                                "page": pi, "y": r.y0, "x": r.x0, "kind": "option_anchor",
                                "text": opt_txt,
                                "selected": f == (0.74, 0.74, 0.74),
                            })

        events.sort(key=lambda e: (e["page"], e["y"], e["x"]))
        # Split strictly by "verdict" blocks ("Correct 1/1 Points")
        blocks: list[list[dict[str, Any]]] = []
        cur: list[dict[str, Any]] = []
        for ev in events:
            if ev["kind"] == "verdict":
                if cur:
                    blocks.append(cur)
                cur = [ev]
            elif cur:
                cur.append(ev)
        if cur:
            blocks.append(cur)

        out: list[dict[str, Any]] = []
        for idx, blk in enumerate(blocks, 1):
            verdict = blk[0]["text"]
            start_page = blk[0]["page"]
            pages = sorted({e["page"] for e in blk})
            imgs = [e["rectPt"] for e in blk if e["kind"] == "image"]
            sel_evs = [e for e in blk if e["kind"] == "selected"]
            opt_anchors = [e for e in blk if e["kind"] == "option_anchor"]
            lines = [e for e in blk if e["kind"] == "line"]

            # Extract Q number from first line matching "^N$" or "^N <text>"
            qnum = str(idx)
            stem_parts: list[str] = []
            # Find y of first option anchor or first selected control
            first_opt_pos = min(((e["page"], e["y"] - 8) for e in (opt_anchors or sel_evs)), default=(9999, 9999))
            for li, ln in enumerate(lines):
                if li == 0 and re.fullmatch(r"\d{1,3}", ln["text"]):
                    qnum = ln["text"]
                    continue
                if li == 0 and re.match(r"^(\d{1,3})\s+(.+)$", ln["text"]):
                    m = re.match(r"^(\d{1,3})\s+(.+)$", ln["text"])
                    qnum = m.group(1)
                    if (ln["page"], ln["y"]) < first_opt_pos:
                        stem_parts.append(m.group(2))
                    continue
                # Skip Microsoft Forms boilerplate footers at end of section
                if any(bp in ln["text"] for bp in ("Microsoft Forms", "Keep the information", "Create my own form", "Privacy and cookies", "Không bao giờ cung cấp")):
                    continue
                if (ln["page"], ln["y"]) < first_opt_pos:
                    stem_parts.append(ln["text"])

            # Deduplicate option anchors preserving visual order (merge wrapped continuation lines)
            opts: list[dict[str, Any]] = []
            seen_ot: dict[str, int] = {}
            for oa in opt_anchors:
                ot = oa["text"]
                if ot in seen_ot:
                    if oa["selected"]:
                        opts[seen_ot[ot]]["selected"] = True
                    continue
                seen_ot[ot] = len(opts)
                opts.append({"text": ot, "selected": oa["selected"], "page": oa["page"], "y": oa["y"], "x": oa["x"]})

            # Attach wrapped option text lines between option anchors (single-column options only)
            is_grid = any(o["x"] > 250 for o in opts)
            if not is_grid and opts:
                for i_o, o in enumerate(opts):
                    nxt_pos = (opts[i_o + 1]["page"], opts[i_o + 1]["y"] - 4) if i_o + 1 < len(opts) else (9999, 9999)
                    extras = [
                        ln["text"] for ln in lines
                        if (ln["page"], ln["y"]) > (o["page"], o["y"] + 8)
                        and (ln["page"], ln["y"]) < nxt_pos
                        and not any(bp in ln["text"] for bp in ("Microsoft Forms", "This content is created", "Never give out", "Privacy"))
                        and ln["text"] not in o["text"]
                    ]
                    if extras:
                        o["text"] = clean_inline(o["text"] + " " + " ".join(extras))

            # Fallback if option anchors empty (e.g. text-only / image-only options like Q59)
            if not opts and sel_evs:
                for se in sel_evs:
                    opts.append({"text": se["text"] or "[IMAGE_OPTION]", "selected": True, "page": se["page"], "y": se["y"], "x": se["x"]})

            # Ensure every selected event marks its matching option
            sel_texts_raw = [se["text"] for se in sel_evs if se["text"]]
            for o in opts:
                if any(st and (st in o["text"] or o["text"].startswith(st[:25])) for st in sel_texts_raw):
                    o["selected"] = True

            # Label options A, B, C, D...
            labeled_opts = []
            key_labels = []
            key_texts = []
            for oi, o in enumerate(opts):
                lbl = chr(ord("A") + oi) if oi < 8 else f"O{oi+1}"
                labeled_opts.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": o["text"]})
                if o["selected"]:
                    key_labels.append(lbl)
                    key_texts.append(o["text"])

            # Special fallback when Q59 image option radio is selected at (318.7, 452.3)
            if not key_labels and sel_evs:
                key_texts = [se["text"] or f"[IMAGE_CONTROL@{se['rectPt']}]" for se in sel_evs]

            stem_txt = clean_inline(" ".join(stem_parts))
            # If Q59 stem wrapped below top Option 3/Option 4 label due to image-grid layout, grab non-Option line
            if not stem_txt:
                stem_txt = clean_inline(" ".join(
                    ln["text"] for ln in lines
                    if not re.fullmatch(r"Option\s*\d+", ln["text"]) and not re.fullmatch(r"\d{1,3}", ln["text"])
                ))

            out.append({
                "section": "A_20231_100_OF_100",
                "questionNumber": qnum,
                "pdfPage": start_page,
                "pdfPages": pages,
                "verdict": verdict,
                "stem": stem_txt,
                "stemHash": stem_hash(stem_txt),
                "questionTypeHint": infer_question_type_hint(stem_txt, labeled_opts, key_labels),
                "disableOptionShuffleHint": has_position_dependent_option(labeled_opts),
                "options": labeled_opts,
                "detectedKeyLabels": key_labels,
                "detectedKeyTexts": key_texts,
                "selectedRectsPt": [se["rectPt"] for se in sel_evs],
                "isOptionGrid": is_grid,
                "hasFigure": len(imgs) > 0,
                "figureCount": len(imgs),
                "keyProvenance": {
                    "authority": "EMBEDDED_MS_FORMS_100_OF_100",
                    "materialId": "it3180-mat-071",
                    "pdfPage": start_page,
                    "confidence": 0.94 if (key_labels and "Correct 1/1" in verdict) else 0.72,
                    "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
                },
            })
        return out

    def _parse_section_b() -> list[dict[str, Any]]:
        """
        Section B (p49–p103): 'Quiz nhập môn CNPM 1' (07/03/2023), Điểm: 97/100 (Vietnamese UI).
        Note: p49–103 is an OCR-embedded print-to-PDF (selected circles are rasterized inside images or drawings).
        Splits reliably by 'Đúng 1/1 Điểm' / 'Không chính xác 0/1 Điểm' / 'Sai 0/1 Điểm' markers.
        """
        raw_lines: list[tuple[int, float, str]] = []
        page_imgs: dict[int, int] = {}
        for pi in range(49, doc.page_count + 1):
            pg = doc[pi - 1]
            ph = pg.rect.height
            page_imgs[pi] = len(pg.get_images(full=False))
            for b in sorted(pg.get_text("blocks"), key=lambda x: (round(x[1], 1), x[0])):
                if b[1] < 26 or b[3] > ph - 26:
                    continue
                for ln in sanitize(b[4]).splitlines():
                    c = clean_inline(ln)
                    if not c:
                        continue
                    if pi == 49 and b[1] < 245:
                        continue
                    if any(bp in c for bp in ("Quiz nhập môn CNPM 1", "Không bao giờ cung cấp mật khẩu", "Điều khoản sử dụng", "Microsoft Forms")):
                        continue
                    raw_lines.append((pi, b[1], c))

        verdict_full_re = re.compile(r"^(?:[vV⁄/✓✔×x✗X\s\-•.,\\|]*)(Đúng|Không chính xác|Sai)\s+(\d+)\s*[⁄/]\s*(\d+)\s+Điểm", re.I)
        verdict_head_re = re.compile(r"^(?:[vV⁄/✓✔×x✗X\s\-•.,\\|]*)(Đúng|Không chính xác|Sai)\s*$", re.I)
        verdict_pts_re = re.compile(r"^(\d+)\s*[⁄/]\s*(\d+)\s+Điểm\b", re.I)
        chunks: list[dict[str, Any]] = []
        cur: dict[str, Any] | None = None
        ri = 0
        while ri < len(raw_lines):
            pi, y, txt = raw_lines[ri]
            mv = verdict_full_re.match(txt)
            mh = verdict_head_re.match(txt)
            if mv:
                if cur:
                    chunks.append(cur)
                is_right = mv.group(1).lower().startswith("đúng") and mv.group(2) == mv.group(3)
                cur = {"page": pi, "pages": {pi}, "verdict": f"{mv.group(1)} {mv.group(2)}/{mv.group(3)} Điểm", "isFullCredit": is_right, "lines": []}
                ri += 1
                continue
            if mh and ri + 1 < len(raw_lines) and verdict_pts_re.match(raw_lines[ri + 1][2]):
                mp = verdict_pts_re.match(raw_lines[ri + 1][2])
                if cur:
                    chunks.append(cur)
                is_right = mh.group(1).lower().startswith("đúng") and mp.group(1) == mp.group(2)
                cur = {"page": pi, "pages": {pi}, "verdict": f"{mh.group(1)} {mp.group(1)}/{mp.group(2)} Điểm", "isFullCredit": is_right, "lines": []}
                ri += 2
                continue
            if cur is not None:
                cur["pages"].add(pi)
                cur["lines"].append(txt)
            ri += 1
        if cur:
            chunks.append(cur)

        out: list[dict[str, Any]] = []
        for idx, ch in enumerate(chunks, 1):
            lns = ch["lines"]
            # Stem ends at first line containing '*' (required question asterisk in MS Forms) or first line
            stem_end = 0
            for i, l in enumerate(lns[:5]):
                if "*" in l or l.endswith("?") or l.endswith(":"):
                    stem_end = i
                    break
            stem = clean_inline(" ".join(lns[: stem_end + 1])).rstrip("*").strip()
            rem = lns[stem_end + 1 :]
            correct_note = None
            for i, l in enumerate(rem):
                if re.search(r"câu trả lời đúng|đáp án đúng", l, re.I):
                    correct_note = clean_inline(" ".join(rem[i : i + 2]))
                    rem = rem[:i]
                    break
            out.append({
                "section": "B_20222_QUIZ1_97_OF_100",
                "questionNumber": str(idx),
                "pdfPage": ch["page"],
                "pdfPages": sorted(ch["pages"]),
                "verdict": ch["verdict"],
                "isFullCredit": ch["isFullCredit"],
                "stem": stem,
                "stemHash": stem_hash(stem),
                "rawOptionLines": rem,
                "explicitCorrectAnswerText": correct_note,
                "note": "Section B (p49–103) is OCR-embedded scan of MS Forms (Điểm: 97/100); selected radio dots are inside page image — check visual mark before promoting key.",
                "pageEmbeddedImageCount": page_imgs.get(ch["page"], 0),
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            })
        return out

    sec_a = _parse_section_a()
    sec_b = _parse_section_b()
    doc.close()

    return {
        "schemaVersion": "1.0.0",
        "generatedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "materialId": "it3180-mat-071",
        "subjectId": "it3180",
        "relativePath": "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf",
        "totalPages": 103,
        "discoveryNote": "Contains TWO separate Microsoft Forms attempts: Section A (p1–48, 20231, Points: 100/100, vector radio controls) + Section B (p49–103, 07/03/2023, Điểm: 97/100, rasterized image controls).",
        "counts": {
            "sectionA_parsed": len(sec_a),
            "sectionA_withSelectedKey": sum(1 for q in sec_a if q["detectedKeyLabels"] or q["detectedKeyTexts"]),
            "sectionA_multipleChoice": sum(1 for q in sec_a if q["questionTypeHint"] == "multiple_choice"),
            "sectionA_withFigure": sum(1 for q in sec_a if q["hasFigure"]),
            "sectionB_parsed": len(sec_b),
            "sectionB_fullCredit": sum(1 for q in sec_b if q["isFullCredit"]),
            "sectionB_incorrect": sum(1 for q in sec_b if not q["isFullCredit"]),
        },
        "sectionA_questions": sec_a,
        "sectionB_questions": sec_b,
    }


# =============================================================================
# 3. Moodle LMS Attempt Review Parser (`064`, `061`, `063`, `060`, `it3120-026`, `027`, `036`, `037`)
# =============================================================================

def parse_moodle_pdf(
    disk_path: str,
    material_id: str,
    subject_id: str,
    rel_path: str,
    semester: str | None,
    course_code: str,
    key_authority: str,
    ocr_doc: dict[str, Any] | None = None,
    radio_vkey: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Coordinate-aware parser for Moodle 'Attempt review' / 'Preview' PDFs.
    Sorts blocks strictly by vertical y (handling 2-column Question sidebar vs body)
    and parses 'The correct answer is:' / 'The correct answers are:' feedback lines.
    Also merges OCR'd image-only pages from `.work/ocr/<materialId>.json` if present.
    """
    doc = fitz.open(disk_path)
    ocr_by_page = {p["page"]: p["text"] for p in (ocr_doc["pages"] if ocr_doc else [])}
    radio_by_q = {str(c["questionNumber"]): c for c in (radio_vkey["candidates"] if radio_vkey else [])}

    # Build normalized line stream across entire PDF with quiz title tracking
    events: list[dict[str, Any]] = []
    current_quiz_label = os.path.splitext(os.path.basename(rel_path))[0]

    for pi in range(1, doc.page_count + 1):
        pg = doc[pi - 1]
        pw, ph = pg.rect.width, pg.rect.height
        img_cnt = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 30 and fitz.Rect(i["bbox"]).height >= 30])
        raw_txt = pg.get_text("text").strip()

        if not raw_txt and pi in ocr_by_page:
            # Feed OCR lines from image-only page
            for li, ln in enumerate(ocr_by_page[pi].splitlines()):
                c = clean_inline(ln)
                if not c:
                    continue
                mq_lbl = re.search(r"(Quiz\s+\d{4}|Kiểm tra (?:giữa|cuối) kỳ|Đề thi [Kk]íp \d+)", c)
                if mq_lbl:
                    current_quiz_label = mq_lbl.group(1)
                if re.match(r"^Question\s+(\d+)\b", c):
                    m = re.match(r"^Question\s+(\d+)\b", c)
                    events.append({"page": pi, "y": float(li), "kind": "q_start", "qnum": m.group(1), "quizLabel": current_quiz_label, "fromOcr": True, "imgCnt": img_cnt})
                else:
                    events.append({"page": pi, "y": float(li), "kind": "text", "text": c, "quizLabel": current_quiz_label, "fromOcr": True, "imgCnt": img_cnt})
            continue

        # Header quiz label from top print strip
        header_txt = clean_inline(pg.get_text("text", clip=fitz.Rect(0, 0, pw, 28)))
        mh = re.search(r"(Quiz\s+\d{4}|Kiểm tra (?:giữa|cuối) kỳ|Đề thi [Kk]íp \d+|ExamDemo|Bài Thi Trắc nghiệm|Trắc nghiệm)", header_txt)
        if mh:
            current_quiz_label = mh.group(1)

        # Read blocks sorted top-to-bottom (ignoring chrome header/footer strips)
        blks = sorted(pg.get_text("blocks"), key=lambda b: (round(b[1] / 4.0) * 4, b[0]))
        for b in blks:
            if b[6] != 0:
                continue
            x0, y0, x1, y1, btxt = b[0], b[1], b[2], b[3], b[4]
            if y0 < 25 or y1 > ph - 22:
                continue
            for ln in sanitize(btxt).splitlines():
                c = clean_inline(ln)
                if not c:
                    continue
                # Skip Moodle global navigation chrome
                if any(sk in c for sk in (
                    "Home Courses Support News", "Hide sidebars", "Copyright © 2020 - Developed by BKElearning",
                    "Jump to...", "Started on ", "Completed on ", "Time taken ", "State Finished",
                    "Status Finished", "Duration ", "Flag question", "Edit question", "Finish review",
                )):
                    continue
                if re.match(r"^(?:Dashboard\s+My courses|BL-IT\d+-\d+|My courses\s*/|it3120-ngocnb\s*/|Marks\s+\d+\.\d+/\d+|Grade\s+\d+\.\d+\s+out of)", c):
                    continue
                # Notice left sidebar "Question N" anchor (x0 < 140)
                mq = re.fullmatch(r"Question\s+(\d+)", c)
                if mq and x0 < 150:
                    events.append({"page": pi, "y": y0, "kind": "q_start", "qnum": mq.group(1), "quizLabel": current_quiz_label, "fromOcr": False, "imgCnt": img_cnt})
                    continue
                # Left sidebar status lines (only when landscape 2-col x1 < 180 or exact status phrases)
                if re.fullmatch(r"(?:Correct|Incorrect|Partially correct|Complete|Not answered|Not yet answered|Answer saved|Marked out of [0-9.]+|Mark [0-9.]+ out of|out of [0-9.]+|[0-9.]+|v\d+ \(latest\))", c):
                    if re.match(r"^(?:Correct|Incorrect|Partially correct|Not answered|Not yet answered|Complete|Mark )", c):
                        events.append({"page": pi, "y": y0, "kind": "status", "text": c, "quizLabel": current_quiz_label, "fromOcr": False, "imgCnt": img_cnt})
                    continue
                events.append({"page": pi, "y": y0, "kind": "text", "text": c, "x0": x0, "quizLabel": current_quiz_label, "fromOcr": False, "imgCnt": img_cnt})

    doc.close()

    # Wait: in landscape Moodle PDF (w=842), PyMuPDF emits Question 1 (y=364) and its stem (y=364) at SAME y,
    # so sort within each page by (round(y/6)*6, kind_priority) where q_start comes before status/text!
    prio = {"q_start": 0, "status": 1, "text": 2}
    events.sort(key=lambda e: (e["page"], round(e["y"] / 6.0) * 6, prio[e["kind"]]))

    # Group into questions
    raw_qs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for ev in events:
        if ev["kind"] == "q_start":
            if cur:
                raw_qs.append(cur)
            cur = {
                "quizLabel": ev["quizLabel"],
                "questionNumber": ev["qnum"],
                "pdfPage": ev["page"],
                "pages": {ev["page"]},
                "fromOcr": ev["fromOcr"],
                "imgCnt": ev["imgCnt"],
                "statuses": [],
                "lines": [],
            }
        elif cur is not None:
            cur["pages"].add(ev["page"])
            cur["imgCnt"] = max(cur["imgCnt"], ev["imgCnt"])
            if ev["fromOcr"]:
                cur["fromOcr"] = True
            if ev["kind"] == "status":
                cur["statuses"].append(ev["text"])
            else:
                cur["lines"].append(ev["text"])
    if cur:
        raw_qs.append(cur)

    # Parse stem, options (a./b./c./d.), and 'The correct answer is:' for each Moodle question
    parsed: list[dict[str, Any]] = []
    opt_start_re = re.compile(r"^([a-fA-F])[\.\)]\s*(.*)$")
    fb_re = re.compile(r"^(?:The correct answers? (?:is|are)|Câu trả lời đúng(?: là)?)\s*[:：]\s*(.*)$", re.I)

    for rq in raw_qs:
        lns = rq["lines"]
        stem_parts: list[str] = []
        options: list[dict[str, Any]] = []
        feedback_parts: list[str] = []
        correct_ans_raw: str | None = None
        is_multi_cue = False
        state = "stem"

        for ln in lns:
            if re.match(r"^Select one or more\s*:?$", ln, re.I):
                is_multi_cue = True
                state = "options"
                continue
            if re.match(r"^Select one\s*:?$", ln, re.I):
                state = "options"
                continue
            if re.match(r"^(?:Your answer is (?:correct|incorrect|partially correct)|Feedback|The response history|Response history)", ln, re.I):
                state = "feedback"
                feedback_parts.append(ln)
                continue
            mfb = fb_re.match(ln)
            if mfb:
                state = "correct_key"
                correct_ans_raw = mfb.group(1).strip()
                continue
            if state == "correct_key":
                # Stop absorbing if trailing nav line appears
                if re.match(r"^(?:◄|►|◀|▶|Clear my choice|Previous page|Next page|Information|Comments)", ln):
                    state = "done"
                    continue
                correct_ans_raw = clean_inline((correct_ans_raw or "") + " " + ln)
                continue
            if state == "done":
                continue
            if state == "feedback":
                feedback_parts.append(ln)
                continue

            mo = opt_start_re.match(ln)
            if mo and (state == "options" or (mo.group(1).lower() in ("a", "b", "c", "d", "e", "f") and (mo.group(1).lower() == "a" or options))):
                state = "options"
                lbl = mo.group(1).upper()
                # Avoid duplicate starting 'a.' when wrapped line or feedback
                if options and options[-1]["label"] == lbl and not mo.group(2):
                    continue
                options.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": mo.group(2).strip()})
                continue

            if state == "options" and options:
                options[-1]["text"] = clean_inline(options[-1]["text"] + " " + ln)
            else:
                stem_parts.append(ln)

        stem_txt = clean_inline(" ".join(stem_parts))
        # Match correct_ans_raw back to option labels (either "a." or full option text)
        key_labels: list[str] = []
        key_texts: list[str] = []
        if correct_ans_raw:
            cr_clean = correct_ans_raw.strip()
            # Case 1: e.g. "a." or "a., c." or "'True'."
            m_short = re.fullmatch(r"([a-fA-F])\.?", cr_clean)
            if m_short:
                lbl = m_short.group(1).upper()
                key_labels = [lbl]
                key_texts = [o["text"] for o in options if o["label"] == lbl] or [cr_clean]
            else:
                norm_cr = norm_for_hash(cr_clean)
                for o in options:
                    no = norm_for_hash(o["text"])
                    if no and (no == norm_cr or (len(no) >= 8 and no in norm_cr)):
                        key_labels.append(o["label"])
                        key_texts.append(o["text"])
                if not key_texts:
                    key_texts = [cr_clean]
        elif rq["questionNumber"] in radio_by_q:
            rv = radio_by_q[rq["questionNumber"]]
            key_labels = list(rv["selectedOptionLabels"])
            key_texts = list(rv["selectedOptionTexts"])

        qtype = "multiple_choice" if (is_multi_cue or len(key_labels) > 1) else infer_question_type_hint(stem_txt, options, key_labels)
        if not stem_txt and not options:
            continue
        parsed.append({
            "materialId": material_id,
            "subjectId": subject_id,
            "semester": semester,
            "relatedCourseCode": course_code,
            "quizLabel": rq["quizLabel"],
            "questionNumber": rq["questionNumber"],
            "pdfPage": rq["pdfPage"],
            "pdfPages": sorted(rq["pages"]),
            "extractedFromOcr": rq["fromOcr"],
            "stem": stem_txt,
            "stemHash": stem_hash(stem_txt),
            "questionTypeHint": qtype,
            "disableOptionShuffleHint": has_position_dependent_option(options),
            "options": options,
            "detectedKeyLabels": key_labels,
            "detectedKeyTexts": key_texts,
            "rawCorrectAnswerFeedback": correct_ans_raw,
            "attemptStatuses": rq["statuses"][:3],
            "pageEmbeddedImageCount": rq["imgCnt"],
            "keyProvenance": {
                "authority": key_authority if (key_labels or key_texts) else "NO_KEY_AVAILABLE",
                "materialId": material_id,
                "pdfPage": rq["pdfPage"],
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            },
        })
    return parsed


# =============================================================================
# 4. Generic Numbered MCQ / Printed / Google Docs / MOOC / OCR Exam Parser
# =============================================================================

def parse_numbered_mcq_pdf(
    disk_path: str,
    material_id: str,
    subject_id: str,
    rel_path: str,
    semester: str | None,
    course_code: str,
    page_range: tuple[int, int] | None = None,
    official_key_map: dict[str, str] | None = None,
    key_authority: str = "NO_KEY_AVAILABLE",
    q_pattern: str = r"^(?:Câu|Q-?|Bài)\s*(\d+[a-z]?)\s*[\.\:\)]\s*(.*)$",
    ocr_doc: dict[str, Any] | None = None,
    stop_at_answer_key: bool = False,
    allow_numeric_paren_options: bool = False,
) -> list[dict[str, Any]]:
    doc = fitz.open(disk_path)
    p_start = page_range[0] if page_range else 1
    p_end = min(page_range[1], doc.page_count) if page_range else doc.page_count
    ocr_by_page = {p["page"]: p["text"] for p in (ocr_doc["pages"] if ocr_doc else [])}
    q_re = re.compile(q_pattern, re.I)
    opt_re = re.compile(r"^([A-Ea-e])[\.\)]\s*(.*)$")
    num_opt_re = re.compile(r"^([1-6])\)\s+(.+)$")
    inline_opt_re = re.compile(r"(?:^|\s)([A-E])[\.\)]\s+")

    lines_stream: list[tuple[int, str, int, bool]] = []
    for pi in range(p_start, p_end + 1):
        pg = doc[pi - 1]
        img_cnt = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 25 and fitz.Rect(i["bbox"]).height >= 25])
        raw = pg.get_text("text").strip()
        from_ocr = False
        if not raw and pi in ocr_by_page:
            raw = ocr_by_page[pi]
            from_ocr = True
        for ln in sanitize(raw).splitlines():
            c = clean_inline(ln)
            if c:
                lines_stream.append((pi, c, img_cnt, from_ocr))
    doc.close()

    blocks: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for pi, c, ic, from_ocr in lines_stream:
        # Stop before official answer-key appendix section (enabled explicitly for IT3120 20232 / 20241)
        if stop_at_answer_key and re.match(r"^(?:Lời giải tham chiếu|Đáp án\s*$|ĐÁP ÁN\s*$)", c):
            break
        mq = q_re.match(c)
        if mq:
            qn = mq.group(1)
            # Guard against false positive date/section headers
            if cur:
                blocks.append(cur)
            cur = {
                "questionNumber": qn,
                "pdfPage": pi,
                "pages": {pi},
                "imgCnt": ic,
                "fromOcr": from_ocr,
                "lines": [mq.group(2).strip()] if mq.group(2).strip() else [],
            }
        elif cur is not None:
            cur["pages"].add(pi)
            cur["imgCnt"] = max(cur["imgCnt"], ic)
            cur["fromOcr"] = cur["fromOcr"] or from_ocr
            cur["lines"].append(c)
    if cur:
        blocks.append(cur)

    out: list[dict[str, Any]] = []
    for blk in blocks:
        stem_parts: list[str] = []
        opts: list[dict[str, Any]] = []
        for ln in blk["lines"]:
            mo = opt_re.match(ln)
            mno = num_opt_re.match(ln) if allow_numeric_paren_options else None
            if mo and (mo.group(2) or mo.group(1).lower() in ("a", "b", "c", "d", "e")):
                lbl = mo.group(1).upper()
                opts.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": mo.group(2).strip()})
            elif mno:
                lbl = chr(ord("A") + int(mno.group(1)) - 1)
                opts.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": mno.group(2).strip()})
            elif len(inline_opt_re.findall(ln)) >= 2 and not opts:
                # Handle single-line "A. foo B. bar C. baz D. qux"
                parts = inline_opt_re.split(ln)
                if parts[0].strip():
                    stem_parts.append(parts[0].strip())
                for k in range(1, len(parts) - 1, 2):
                    lbl = parts[k].upper()
                    opts.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": parts[k + 1].strip()})
            elif opts:
                opts[-1]["text"] = clean_inline(opts[-1]["text"] + " " + ln)
            else:
                stem_parts.append(ln)

        stem_txt = clean_inline(" ".join(stem_parts))
        if len(stem_txt) < 5 and not opts:
            continue
        qn = blk["questionNumber"]
        key_labels: list[str] = []
        key_texts: list[str] = []
        if official_key_map and qn in official_key_map:
            kl = official_key_map[qn].upper()
            key_labels = [kl]
            key_texts = [o["text"] for o in opts if o["label"] == kl]
        is_mcq = len(opts) >= 2
        out.append({
            "materialId": material_id,
            "subjectId": subject_id,
            "semester": semester,
            "relatedCourseCode": course_code,
            "questionNumber": qn,
            "pdfPage": blk["pdfPage"],
            "pdfPages": sorted(blk["pages"]),
            "extractedFromOcr": blk["fromOcr"],
            "itemKind": "MCQ" if is_mcq else "ESSAY_OR_VISUAL",
            "stem": stem_txt,
            "stemHash": stem_hash(stem_txt),
            "questionTypeHint": infer_question_type_hint(stem_txt, opts, key_labels) if is_mcq else "essay_or_open",
            "disableOptionShuffleHint": has_position_dependent_option(opts) if is_mcq else False,
            "options": opts,
            "detectedKeyLabels": key_labels,
            "detectedKeyTexts": key_texts,
            "pageEmbeddedImageCount": blk["imgCnt"],
            "keyProvenance": {
                "authority": key_authority if key_labels else "NO_KEY_AVAILABLE",
                "materialId": material_id,
                "pdfPage": blk["pdfPage"],
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            },
        })
    return out


def parse_mooc_daotao_pdf(
    disk_path: str,
    material_id: str,
    subject_id: str,
    semester: str | None,
    course_code: str,
    ocr_doc: dict[str, Any] | None = None,
    ungraded_blue_vkey: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    Parse Open edX / SoICT MOOC (`daotao.ai` / `study.soict.ai`) exam captures:
      - `it3190-mat-019` (cuối kì 20242, ungraded)
      - `it3180-mat-067` (cuối kì 20221, ungraded)
      - `it3120-mat-023` (cuối kì 20222, ungraded)
      - `it3120-mat-035` (thi thử 20242, ungraded)
    Strictly tags any blue radio picks as `UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY`!
    """
    doc = fitz.open(disk_path)
    ocr_by_page = {p["page"]: p["text"] for p in (ocr_doc["pages"] if ocr_doc else [])}
    blue_by_page: dict[int, list[str]] = defaultdict(list)
    if ungraded_blue_vkey:
        for c in ungraded_blue_vkey.get("candidates", []):
            blue_by_page[c["page"]].append(c["selectedOptionText"])

    lines: list[tuple[int, str, int, bool]] = []
    for pi in range(1, doc.page_count + 1):
        pg = doc[pi - 1]
        ic = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 25 and fitz.Rect(i["bbox"]).height >= 25])
        raw = pg.get_text("text").strip()
        from_ocr = False
        if not raw and pi in ocr_by_page:
            raw = ocr_by_page[pi]
            from_ocr = True
        for ln in sanitize(raw).splitlines():
            c = clean_inline(ln)
            if not c:
                continue
            if any(sk in c for sk in (
                "End My Exam", "You are taking ", "The timer on the right", "To receive credit for problems",
                "Kết Thúc Bài Thi Của Tôi", "Bạn đang tham gia ", "Đồng hồ ở bên phải", "Để nhận được điểm",
                "Answer submitted.", "Show Less", "Show More", "Hiển thị rút gọn",
            )):
                continue
            lines.append((pi, c, ic, from_ocr))
    doc.close()

    # Open edX question separator: "1 point possible (ungraded, results hidden)" / "1 điểm có thể" / "Question #<hex>" / "#<hex6>"
    sep_re = re.compile(r"^(?:(?:Question|Lý thuyết|Trắc nghiệm|Câu hỏi)\s+#[0-9a-f]{4,8}|#[0-9a-f]{6}|\d+(?:\.\d+)?\s*(?:points?|điểm)\s*(?:possible|có thể)\b.*)$", re.I)
    chunks: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    last_hash_id = None
    for pi, c, ic, from_ocr in lines:
        mh = re.search(r"#([0-9a-f]{6})\b", c, re.I)
        if mh and len(c) < 40:
            last_hash_id = mh.group(1).lower()
            continue
        if re.match(r"^\d+(?:[.,]\d+)?\s*(?:points?|điểm)\s*(?:possible|có thể|\((?:có tích lũy|chưa chấm|không hiển thị|ungraded))", c, re.I):
            if cur and cur["lines"]:
                chunks.append(cur)
            cur = {"page": pi, "pages": {pi}, "blockTag": last_hash_id, "imgCnt": ic, "fromOcr": from_ocr, "lines": []}
            last_hash_id = None
            continue
        if c in ("Submit", "Gửi", "Save", "Lưu"):
            continue
        if cur is not None:
            cur["pages"].add(pi)
            cur["imgCnt"] = max(cur["imgCnt"], ic)
            cur["fromOcr"] = cur["fromOcr"] or from_ocr
            cur["lines"].append(c)
    if cur and cur["lines"]:
        chunks.append(cur)

    out: list[dict[str, Any]] = []
    for idx, ch in enumerate(chunks, 1):
        raw_text = "\n".join(ch["lines"])
        # Heuristic: first 1–2 lines up to '?' or ':' form stem preview; full raw lines preserved verbatim for extractor
        stem_preview = ch["lines"][0]
        for i, l in enumerate(ch["lines"][:5]):
            if "?" in l or l.endswith(":"):
                stem_preview = clean_inline(" ".join(ch["lines"][: i + 1]))
                break
        picks = []
        for pno in sorted(ch["pages"]):
            for bt in blue_by_page.get(pno, []):
                if bt and bt[:22].lower() in raw_text.lower() and bt not in picks:
                    picks.append(bt)
        rec: dict[str, Any] = {
            "materialId": material_id,
            "subjectId": subject_id,
            "semester": semester,
            "relatedCourseCode": course_code,
            "questionNumber": str(idx),
            "edxBlockHex": ch["blockTag"],
            "pdfPage": ch["page"],
            "pdfPages": sorted(ch["pages"]),
            "extractedFromOcr": ch["fromOcr"],
            "stemPreview": stem_preview,
            "stemHash": stem_hash(stem_preview),
            "rawLinesVerbatim": ch["lines"],
            "detectedKeyLabels": [],
            "detectedKeyTexts": [],
            "pageEmbeddedImageCount": ch["imgCnt"],
            "keyProvenance": {
                "authority": "NO_KEY_AVAILABLE",
                "materialId": material_id,
                "pdfPage": ch["page"],
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            },
        }
        if ungraded_blue_vkey is not None:
            rec["ungradedStudentSelectionWarning"] = "UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY"
            rec["ungradedStudentPickTexts"] = picks
        out.append(rec)
    return out


def parse_it3190_midterm_020(disk_path: str, blue_vkey: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse `it3190-mat-020` (MS Forms 20261 GK, 40 questions). Strictly tags student picks as UNGRADED!"""
    doc = fitz.open(disk_path)
    blue_by_page: dict[int, list[str]] = defaultdict(list)
    for c in blue_vkey.get("candidates", []):
        blue_by_page[c["page"]].append(c["selectedOptionText"])

    lines: list[tuple[int, float, str, int]] = []
    for pi in range(1, doc.page_count + 1):
        pg = doc[pi - 1]
        ph = pg.rect.height
        ic = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 25 and fitz.Rect(i["bbox"]).height >= 25])
        for b in sorted(pg.get_text("blocks"), key=lambda x: (round(x[1], 1), x[0])):
            if b[6] != 0 or b[1] < 20 or b[3] > ph - 20:
                continue
            for ln in sanitize(b[4]).splitlines():
                c = clean_inline(ln)
                if not c or any(sk in c for sk in ("Microsoft Forms", "Create my own form", "Privacy and cookies", "When you submit this form")):
                    continue
                lines.append((pi, b[1], c, ic))
    doc.close()

    qs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    expected_next = 1
    for pi, y, c, ic in lines:
        if pi == 1 and y < 145:
            continue
        m_num = re.fullmatch(r"(\d{1,2})", c)
        m_pref = re.match(r"^(\d{1,2})\s+(\S.*)$", c)
        matched_q = None
        rest = ""
        if m_num and int(m_num.group(1)) == expected_next:
            matched_q = int(m_num.group(1))
        elif m_pref and int(m_pref.group(1)) == expected_next and not re.match(r"^\d+\s+(?:Point|điểm)", c, re.I):
            matched_q = int(m_pref.group(1))
            rest = m_pref.group(2)
        if matched_q is not None and matched_q <= 40:
            if cur:
                qs.append(cur)
            cur = {"qnum": str(matched_q), "page": pi, "pages": {pi}, "imgCnt": ic, "lines": [rest] if rest else []}
            expected_next = matched_q + 1
        elif cur is not None:
            cur["pages"].add(pi)
            cur["imgCnt"] = max(cur["imgCnt"], ic)
            cur["lines"].append(c)
    if cur:
        qs.append(cur)

    out = []
    for q in qs:
        full_lns = q["lines"]
        stem_end = 0
        for i, l in enumerate(full_lns):
            if re.search(r"\(\d+\s*Points?\)", l, re.I):
                stem_end = i
                break
        stem = clean_inline(re.sub(r"\(\d+\s*Points?\)", "", " ".join(full_lns[: stem_end + 1]), flags=re.I))
        opt_lns = [l for l in full_lns[stem_end + 1 :] if l.lower() != "enter your answer"]
        is_fill = any("enter your answer" in l.lower() for l in full_lns) or len(opt_lns) == 0
        opts = [{"id": f"opt-{chr(97+i)}", "label": chr(65+i), "text": ot} for i, ot in enumerate(opt_lns[:8])] if not is_fill else []
        raw_join = " ".join(full_lns).lower()
        picks = []
        for pno in sorted(q["pages"]):
            for bt in blue_by_page.get(pno, []):
                if bt and bt[:20].lower() in raw_join and bt not in picks:
                    picks.append(bt)
        out.append({
            "materialId": "it3190-mat-020",
            "subjectId": "it3190",
            "semester": "20261",
            "relatedCourseCode": "IT3190",
            "questionNumber": q["qnum"],
            "pdfPage": q["page"],
            "pdfPages": sorted(q["pages"]),
            "itemKind": "FILL_IN" if is_fill else "MCQ",
            "stem": stem,
            "stemHash": stem_hash(stem),
            "questionTypeHint": "fill_in_blank" if is_fill else infer_question_type_hint(stem, opts, []),
            "options": opts,
            "detectedKeyLabels": [],
            "detectedKeyTexts": [],
            "ungradedStudentSelectionWarning": "UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY",
            "ungradedStudentPickTexts": picks,
            "pageEmbeddedImageCount": q["imgCnt"],
            "keyProvenance": {
                "authority": "NO_KEY_AVAILABLE",
                "materialId": "it3190-mat-020",
                "pdfPage": q["page"],
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            },
        })
    return out


def parse_ocr_exam_questions(ocr_doc: dict[str, Any], semester: str | None, course_code: str, note: str, extra_text_pdf_path: str | None = None) -> list[dict[str, Any]]:
    """Parse Moodle / Open edX questions from `.work/ocr/<materialId>.json`."""
    mid = ocr_doc["materialId"]
    sid = ocr_doc["subjectId"]
    student_notes_by_page: dict[int, str] = {}
    if extra_text_pdf_path:
        doc = fitz.open(extra_text_pdf_path)
        for pi, pg in enumerate(doc, 1):
            t = clean_multiline(pg.get_text("text"))
            if t:
                student_notes_by_page[pi] = t
        doc.close()

    q_head_re = re.compile(r"^(?:Question|Queston|Qvesicn|Câu|Bài)\s*(\d+)\b", re.I)
    items: list[dict[str, Any]] = []
    for pg in ocr_doc["pages"]:
        pno = pg["page"]
        lines = [clean_inline(l) for l in pg["text"].splitlines() if clean_inline(l)]
        # Find Question N occurrences on page
        q_nums = []
        for l in lines:
            m = q_head_re.match(l)
            if m and m.group(1) not in q_nums:
                q_nums.append(m.group(1))
        rec: dict[str, Any] = {
            "materialId": mid,
            "subjectId": sid,
            "semester": semester,
            "relatedCourseCode": course_code,
            "pdfPage": pno,
            "detectedQuestionNumbers": q_nums,
            "avgOcrConfidence": pg["avgConfidence"],
            "riskFlags": pg["riskFlags"],
            "extractedFromOcr": True,
            "ocrText": pg["text"],
            "detectedKeyLabels": [],
            "note": note,
            "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
        }
        if pno in student_notes_by_page:
            rec["studentAnnotationTextLayer"] = student_notes_by_page[pno]
            rec["studentAnnotationWarning"] = "COMMUNITY_OR_STUDENT_NOTE — DO NOT AUTO-VERIFY"
        items.append(rec)
    return items


def parse_it3120_official_key_table(disk_path: str, page_num: int, mode: str) -> dict[str, str]:
    doc = fitz.open(disk_path)
    txt = clean_inline(doc[page_num - 1].get_text("text"))
    doc.close()
    key_map: dict[str, str] = {}
    if mode == "20232":
        # "1 A 2 C 3 C ... 20 A" before "Câu 21"
        head = txt.split("Câu 21")[0]
        for qn, ans in re.findall(r"\b(\d{1,2})\s+([A-E])\b", head):
            if 1 <= int(qn) <= 25:
                key_map[qn] = ans.upper()
    elif mode == "20241":
        # "1 - B 2 - C ... 16 - D"
        for qn, ans in re.findall(r"\b(\d{1,2})\s*[-–]\s*([A-E])\b", txt):
            if 1 <= int(qn) <= 25:
                key_map[qn] = ans.upper()
    return key_map


def parse_it3180_072(disk_path: str, vkey_072: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse `it3180-mat-072`: p1–30 Google Form/Quilgo attempt (10/50) + p31–61 Beamer Use Case slides (30 Qs)."""
    doc = fitz.open(disk_path)
    vk_by_page: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for c in vkey_072["candidates"]:
        vk_by_page[c["page"]].append(c)

    out: list[dict[str, Any]] = []
    # Part 1: p1–30 numbered form Qs "1. <stem>"
    lines_p1: list[tuple[int, str, int]] = []
    for pi in range(1, min(31, doc.page_count + 1)):
        pg = doc[pi - 1]
        ic = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 25])
        for ln in sanitize(pg.get_text("text")).splitlines():
            c = clean_inline(ln)
            if c and "Quilgo Submission ID" not in c and "DO NOT EDIT this field" not in c:
                lines_p1.append((pi, c, ic))

    cur: dict[str, Any] | None = None
    for pi, c, ic in lines_p1:
        mq = re.match(r"^(\d{1,2})\.\s+(.+)$", c)
        if mq and 1 <= int(mq.group(1)) <= 50 and (cur is None or int(mq.group(1)) > int(cur["qnum"]) or int(mq.group(1)) == 1):
            if cur:
                out.append(_finalize_072(cur, vk_by_page))
            cur = {"part": "FORM_ATTEMPT_10_OF_50", "qnum": mq.group(1), "page": pi, "pages": {pi}, "imgCnt": ic, "lines": [mq.group(2)]}
        elif cur is not None:
            cur["pages"].add(pi)
            cur["imgCnt"] = max(cur["imgCnt"], ic)
            cur["lines"].append(c)
    if cur:
        out.append(_finalize_072(cur, vk_by_page))

    # Part 2: p31–61 Beamer Use Case Diagram Quiz (1 question per slide p32..61)
    for pi in range(32, doc.page_count + 1):
        pg = doc[pi - 1]
        ic = len([i for i in pg.get_image_info(xrefs=True) if fitz.Rect(i["bbox"]).width >= 25])
        t = clean_inline(pg.get_text("text"))
        mq = re.search(r"Question\s+(\d+)", t)
        qn = mq.group(1) if mq else str(pi - 31)
        out.append({
            "materialId": "it3180-mat-072",
            "subjectId": "it3180",
            "semester": "20211",
            "relatedCourseCode": "IT3180",
            "quizLabel": "Beamer Use Case Diagram Quiz (p31–61)",
            "questionNumber": f"UC-{qn}",
            "pdfPage": pi,
            "pdfPages": [pi],
            "extractedFromOcr": False,
            "stem": f"[UML Use Case diagram slide Question {qn}] " + t[:160],
            "stemHash": "",
            "questionTypeHint": "single_choice",
            "options": [],
            "detectedKeyLabels": [],
            "detectedKeyTexts": [],
            "pageEmbeddedImageCount": ic,
            "keyProvenance": {"authority": "NO_KEY_AVAILABLE", "materialId": "it3180-mat-072", "pdfPage": pi, "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK"},
        })
    doc.close()
    return out


def _finalize_072(cur: dict[str, Any], vk_by_page: dict[int, list[dict[str, Any]]]) -> dict[str, Any]:
    lns = cur["lines"]
    stem = lns[0] if lns else ""
    joined_low = " ".join(lns).lower()
    correct_picks = []
    wrong_picks = []
    for pno in sorted(cur["pages"]):
        for c in vk_by_page.get(pno, []):
            ot = c["selectedOptionText"]
            if ot and ot[:18].lower() in joined_low:
                if c["verdict"] == "SELECTED_CORRECT":
                    correct_picks.append(ot)
                elif c["verdict"] == "SELECTED_INCORRECT":
                    wrong_picks.append(ot)
    return {
        "materialId": "it3180-mat-072",
        "subjectId": "it3180",
        "semester": "20211",
        "relatedCourseCode": "IT3180",
        "quizLabel": "Google Form / Quilgo Attempt (10/50)",
        "questionNumber": cur["qnum"],
        "pdfPage": cur["page"],
        "pdfPages": sorted(cur["pages"]),
        "extractedFromOcr": False,
        "stem": stem,
        "stemHash": stem_hash(stem),
        "rawLines": lns[1:],
        "questionTypeHint": "single_choice",
        "options": [],
        "detectedKeyLabels": [],
        "detectedKeyTexts": correct_picks,
        "knownIncorrectStudentPicks": wrong_picks,
        "pageEmbeddedImageCount": cur["imgCnt"],
        "keyProvenance": {
            "authority": "EMBEDDED_AUTOGRADED_GREEN_CHECK" if correct_picks else "NO_KEY_AVAILABLE",
            "materialId": "it3180-mat-072",
            "pdfPage": cur["page"],
            "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
        },
    }


# =============================================================================
# 5. Cross-Source Deduplication & Conflict Detection
# =============================================================================

def detect_dedup_and_conflicts(records: list[dict[str, Any]], subject_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Group questions sharing identical normalized `stemHash` across sources.
    Flag a CONFLICT whenever >=2 keyed entries disagree on normalized answer text
    (note: compares option TEXT, not letter A/B/C/D, to avoid false conflicts from shuffled options!).
    """
    clusters: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        sh = r.get("stemHash") or ""
        if not sh:
            continue
        clusters[sh].append(r)

    dedup_list: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for sh, members in sorted(clusters.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        mat_set = sorted({m["materialId"] for m in members})
        appearances = []
        norm_answers: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for m in members:
            ktexts = [clean_inline(t) for t in (m.get("detectedKeyTexts") or []) if clean_inline(t)]
            klabels = m.get("detectedKeyLabels") or []
            auth = (m.get("keyProvenance") or {}).get("authority", "NO_KEY_AVAILABLE")
            app = {
                "materialId": m["materialId"],
                "pdfPage": m["pdfPage"],
                "quizLabel": m.get("quizLabel") or m.get("section"),
                "questionNumber": m["questionNumber"],
                "keyLabels": klabels,
                "keyTexts": ktexts,
                "keyAuthority": auth,
            }
            appearances.append(app)
            # Only compare meaningful answer texts (ignore pure letter-only 'a.' when options were images)
            meaningful = sorted({norm_for_hash(t) for t in ktexts if len(norm_for_hash(t)) >= 4})
            if meaningful and auth not in ("NO_KEY_AVAILABLE", "UNGRADED_STUDENT_SELECTION_NOT_A_KEY"):
                ans_sig = " || ".join(meaningful)
                norm_answers[ans_sig].append(app)

        # Collapse prefix/substring truncations (e.g. Forms wrapped line shorter than Moodle line)
        sigs = list(norm_answers.keys())
        merged_groups: list[tuple[str, list[dict[str, Any]]]] = []
        for sg in sorted(sigs, key=len, reverse=True):
            placed = False
            for idx, (rep, apps) in enumerate(merged_groups):
                if sg in rep or rep in sg or _token_jaccard(sg, rep) >= 0.72:
                    apps.extend(norm_answers[sg])
                    placed = True
                    break
            if not placed:
                merged_groups.append((sg, list(norm_answers[sg])))

        has_conflict = len(merged_groups) >= 2
        rep_stem = max((m.get("stem") or m.get("stemPreview") or "" for m in members), key=len)
        entry = {
            "stemHash": sh,
            "subjectId": subject_id,
            "canonicalStem": rep_stem[:320],
            "occurrenceCount": len(members),
            "uniqueMaterialCount": len(mat_set),
            "materialIds": mat_set,
            "hasAnswerConflict": has_conflict,
            "appearances": appearances,
        }
        dedup_list.append(entry)
        if has_conflict:
            # Distinguish true competing answer keys (same option set) from generic stems pointing to different figures/option sets
            generic_pat = re.compile(r"^(?:hình sau|trong hình|quan sát hình|hãy lựa chọn phát biểu đúng cho biểu đồ|đâu là phát biểu đúng\??$|chọn các yêu cầu chức năng\??$)", re.I)
            opt_sets = [
                {norm_for_hash(o.get("text", ""))[:40] for o in (m.get("options") or []) if norm_for_hash(o.get("text", ""))}
                for m in members
                if m.get("options")
            ]
            # Check max pairwise option Jaccard between competing answer groups
            is_generic_fig = bool(generic_pat.search(rep_stem.strip()))
            same_opt_pool = False
            if len(opt_sets) >= 2:
                for i in range(len(opt_sets)):
                    for j in range(i + 1, len(opt_sets)):
                        u = opt_sets[i] | opt_sets[j]
                        if u and (len(opt_sets[i] & opt_sets[j]) / len(u)) >= 0.45:
                            same_opt_pool = True
            ckind = "POTENTIAL_TRUE_ANSWER_CONFLICT" if (same_opt_pool and not is_generic_fig) else "GENERIC_STEM_DIFFERENT_FIGURE_OR_OPTIONS"
            conflicts.append({
                "stemHash": sh,
                "subjectId": subject_id,
                "conflictKind": ckind,
                "stem": rep_stem,
                "competingAnswerCount": len(merged_groups),
                "competingAnswers": [
                    {
                        "normalizedSignature": rep[:200],
                        "sampleText": apps[0]["keyTexts"],
                        "sources": [
                            {
                                "materialId": a["materialId"],
                                "pdfPage": a["pdfPage"],
                                "quizLabel": a["quizLabel"],
                                "questionNumber": a["questionNumber"],
                                "keyLabels": a["keyLabels"],
                                "keyAuthority": a["keyAuthority"],
                            }
                            for a in apps
                        ],
                    }
                    for rep, apps in merged_groups
                ],
                "actionRequired": (
                    "Review original slides/textbook. Mark CONFLICTING (never pick blindly!) unless one source has a different option wording."
                    if ckind == "POTENTIAL_TRUE_ANSWER_CONFLICT"
                    else "Do NOT merge these questions into one stemHash — generic stem refers to distinct diagrams or distinct option pools."
                ),
            })
    return dedup_list, conflicts


def _token_jaccard(a: str, b: str) -> float:
    sa = set(a.split())
    sb = set(b.split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def assert_no_pii_leaks(paths: list[Path]) -> None:
    leaks = []
    for fp in paths:
        raw = fp.read_text("utf-8")
        if EMAIL_RE.findall(raw):
            leaks.append(f"{fp.name}: email({len(EMAIL_RE.findall(raw))})")
        for m in PHONE_RE.finditer(raw):
            st, en = m.start(), m.end()
            if (st > 0 and raw[st - 1].lower() in "0123456789abcdef") or (en < len(raw) and raw[en].lower() in "0123456789abcdef"):
                continue
            if _is_vn_phone(m.group(0)):
                leaks.append(f"{fp.name}: phone@{st}")
        for m in MSSV_RE.finditer(raw):
            st, en = m.start(), m.end()
            if (st > 0 and raw[st - 1].lower() in "0123456789abcdef") or (en < len(raw) and raw[en].lower() in "0123456789abcdef"):
                continue
            if not _is_date8(m.group(1)):
                leaks.append(f"{fp.name}: mssv@{st}")
    if leaks:
        raise RuntimeError("PII leak guard failed: " + "; ".join(leaks[:10]))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# =============================================================================
# Main
# =============================================================================

def main() -> int:
    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    disk = build_disk_map()
    vk_all = json.loads((OCR_DIR / "vector-keys.json").read_text("utf-8"))
    vk_map = {m["materialId"]: m for m in vk_all["materials"]}

    # -------------------------------------------------------------------------
    # 1. it3180-mat-076 (94 AMC Corrected) & it3180-mat-080 (54 AMC A-32)
    # -------------------------------------------------------------------------
    p076 = parse_amc_exam(
        disk_path=disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf"],
        material_id="it3180-mat-076",
        rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf",
        title="IT4082E/IT3180 — Practice Test Corrected Mã đề 1 (94 MCQs)",
        semester=None,
        course_code="IT4082E",
        question_page_end=14,
        expected_q=94,
        vkey_entry=vk_map["it3180-mat-076"],
    )
    p080 = parse_amc_exam(
        disk_path=disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - đề mẫu kì 20252.pdf"],
        material_id="it3180-mat-080",
        rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - đề mẫu kì 20252.pdf",
        title="IT3180 — Đề mẫu cuối kì 20252 Mã đề A-32 (54 MCQs, 23/05/2026)",
        semester="20252",
        course_code="IT3180",
        question_page_end=8,
        expected_q=54,
        vkey_entry=vk_map["it3180-mat-080"],
    )

    # -------------------------------------------------------------------------
    # 2. it3180-mat-071 (Section A 100/100 + Section B 97/100)
    # -------------------------------------------------------------------------
    p071 = parse_msforms_071(disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf"])

    # -------------------------------------------------------------------------
    # 3. it3180 LMS quizzes & other exams (`064`, `061`, `063`, `060`, `072`, `065`, `081`, `082`, `083`, `067`, `068`)
    # -------------------------------------------------------------------------
    q_064 = parse_moodle_pdf(
        disk["CNPM IT3180/Đáp án quiz hàng tuần.pdf"], "it3180-mat-064", "it3180",
        "CNPM IT3180/Đáp án quiz hàng tuần.pdf", "20242", "IT3180",
        "EMBEDDED_MOODLE_KEY", ocr_doc=load_ocr("it3180-mat-064"),
    )
    q_061 = parse_moodle_pdf(
        disk["CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf"], "it3180-mat-061", "it3180",
        "CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf", "20242", "IT4082",
        "EMBEDDED_MOODLE_KEY", ocr_doc=load_ocr("it3180-mat-061"),
    )
    q_063 = parse_moodle_pdf(
        disk["CNPM IT3180/Tổng hợp quiz/quizz lms ck.pdf"], "it3180-mat-063", "it3180",
        "CNPM IT3180/Tổng hợp quiz/quizz lms ck.pdf", "20242", "IT4082",
        "EMBEDDED_MOODLE_KEY",
    )
    q_060 = parse_moodle_pdf(
        disk["CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf"], "it3180-mat-060", "it3180",
        "CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf", "20242", "IT4082",
        "EMBEDDED_MOODLE_KEY",
    )
    q_072 = parse_it3180_072(disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf"], vk_map["it3180-mat-072"])
    q_067 = parse_mooc_daotao_pdf(disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20221.pdf"], "it3180-mat-067", "it3180", "20221", "IT3180")
    q_068 = parse_numbered_mcq_pdf(
        disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - giữa kì 20231.pdf"], "it3180-mat-068", "it3180",
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - giữa kì 20231.pdf", "20231", "IT3180",
        q_pattern=r"^Q-(\d+)\.\s*(.*)$",
        allow_numeric_paren_options=True,
    )
    q_082 = parse_numbered_mcq_pdf(
        disk["CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf"], "it3180-mat-082", "it3180",
        "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf", "20191", "IT3180",
        q_pattern=r"^(\d{1,2})\.\s*(.*)$",
    )
    q_083 = parse_numbered_mcq_pdf(
        disk["CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf"], "it3180-mat-083", "it3180",
        "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf", "20201", "IT3180",
        q_pattern=r"^(\d{1,2})\.\s*(.*)$",
    )
    q_065 = parse_numbered_mcq_pdf(
        disk["CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20191.pdf"], "it3180-mat-065", "it3180",
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20191.pdf", "20191", "IT3180",
        q_pattern=r"^(\d{1,2})\.\s*(.*)$",
    )
    q_081 = parse_numbered_mcq_pdf(
        disk["CNPM IT3180/Đề thi/FUll de thi.pdf"], "it3180-mat-081", "it3180",
        "CNPM IT3180/Đề thi/FUll de thi.pdf", "20191", "IT3180",
        q_pattern=r"^(\d{1,2})\.\s*(.*)$",
    )

    it3180_sources_map = {
        "it3180-mat-064": {"note": "Canonical BL-IT3180 weekly LMS quizzes (253 text + 22 OCR pages). Near-dup it3180-mat-073 skipped.", "questions": q_064},
        "it3180-mat-061": {"note": "BL-IT4082 weekly LMS quizzes (224 text + 30 OCR pages). Complements 064 (Ch.9 in text, Ch.3 OCR).", "questions": q_061},
        "it3180-mat-063": {"note": "BL-IT4082 final online LMS quiz attempt review (50 Qs).", "questions": q_063},
        "it3180-mat-060": {"note": "BL-IT4082 midterm online LMS quiz (30 Qs; exact SHA-256 canonical of it3180-mat-069).", "questions": q_060},
        "it3180-mat-072": {"note": "Merged: p1–30 Google Form/Quilgo attempt (10/50) + p31–61 Beamer Use Case slides (30 Qs). HOLD_PRIVACY source (redacted).", "questions": q_072},
        "it3180-mat-067": {"note": "MOOC daotao.ai final exam 20221 kíp 3.1 (ungraded).", "questions": q_067},
        "it3180-mat-068": {"note": "Midterm exam 20231 class 144913 (English).", "questions": q_068},
        "it3180-mat-082": {"note": "Printed final exam 20191 Đề 1 (canonical standalone of p1–4 in 065/081; 19 red spans in vector-keys.json).", "questions": q_082},
        "it3180-mat-083": {"note": "Printed final exam 20201 Đề 2 (canonical standalone of p5–7 in 065/081; 111 red spans in vector-keys.json).", "questions": q_083},
        "it3180-mat-065": {"note": "Merged 7p superset of 082 (p1–4) + 083 (p5–7). Check dedup before ingesting.", "questions": q_065},
        "it3180-mat-081": {"note": "Merged 7p superset ('FUll de thi.pdf') of 082 + 083. Check dedup before ingesting.", "questions": q_081},
    }

    # Combine ALL IT3180 keyed/parsed questions for cross-source dedup + conflict detection
    it3180_all_for_dedup: list[dict[str, Any]] = []
    for q in p076["questions"]:
        it3180_all_for_dedup.append({**q, "materialId": "it3180-mat-076", "quizLabel": "AMC Practice Corrected"})
    for q in p080["questions"]:
        it3180_all_for_dedup.append({**q, "materialId": "it3180-mat-080", "quizLabel": "AMC Sample 20252 A-32"})
    for q in p071["sectionA_questions"]:
        it3180_all_for_dedup.append({**q, "materialId": "it3180-mat-071", "quizLabel": "MS Forms 100/100 Sec A"})
    for mid, info in it3180_sources_map.items():
        it3180_all_for_dedup.extend(info["questions"])

    it3180_dedup, it3180_conflicts = detect_dedup_and_conflicts(it3180_all_for_dedup, "it3180")

    it3180_lms_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "subjectId": "it3180",
        "skippedDuplicates": [
            {"materialId": "it3180-mat-069", "reason": "Exact SHA-256 duplicate of it3180-mat-060"},
            {"materialId": "it3180-mat-073", "reason": "iLovePDF-compressed near-duplicate of it3180-mat-064"},
        ],
        "countsBySource": {
            mid: {
                "parsed": len(info["questions"]),
                "withKey": sum(1 for q in info["questions"] if q.get("detectedKeyLabels") or q.get("detectedKeyTexts")),
                "multipleChoice": sum(1 for q in info["questions"] if q.get("questionTypeHint") == "multiple_choice"),
                "fromOcr": sum(1 for q in info["questions"] if q.get("extractedFromOcr")),
            }
            for mid, info in it3180_sources_map.items()
        },
        "deduplicationSummary": {
            "totalQuestionInstancesPooledWith076_080_071A": len(it3180_all_for_dedup),
            "uniqueStemClusters": len(it3180_dedup),
            "multiOccurrenceClusters": sum(1 for c in it3180_dedup if c["occurrenceCount"] > 1),
            "crossMaterialClusters": sum(1 for c in it3180_dedup if c["uniqueMaterialCount"] > 1),
            "conflictsDetected": len(it3180_conflicts),
        },
        "sources": it3180_sources_map,
        "dedupIndexCrossMaterial": [c for c in it3180_dedup if c["uniqueMaterialCount"] > 1],
    }

    # -------------------------------------------------------------------------
    # 4. IT3120 Structured Exams (`it3120-mat-014..038`)
    # -------------------------------------------------------------------------
    k_3120_232 = parse_it3120_official_key_table(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20232.pdf"], 6, "20232")
    k_3120_241 = parse_it3120_official_key_table(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20241.pdf"], 5, "20241")

    it3120_sources: dict[str, Any] = {
        "it3120-mat-014": {
            "classification": "SLIDE",
            "note": "Slide deck 'object-oriented-modeling.pdf' (25p Beamer lecture by Nguyễn Hữu Đức, 2018) — not an exam.",
            "questions": [],
        },
        "it3120-mat-015": {
            "note": "oosad-pp2-1 (1).pdf (Đề Lẻ 20221, 276 KB) — text-identical to 016 and p1–4 of merged 022.",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1 (1).pdf"], "it3120-mat-015", "it3120", "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1 (1).pdf", "20221", "IT3120"),
        },
        "it3120-mat-016": {
            "note": "oosad-pp2-1.pdf (Đề Lẻ 20221, 254 KB) — text-identical to 015 and p1–4 of merged 022.",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1.pdf"], "it3120-mat-016", "it3120", "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1.pdf", "20221", "IT3120"),
        },
        "it3120-mat-017": {
            "note": "oosad-pp2-2.pdf (Đề Chẵn 20221) — text-identical to p5–8 of merged 022.",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-2.pdf"], "it3120-mat-017", "it3120", "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-2.pdf", "20221", "IT3120"),
        },
        "it3120-mat-018": {
            "note": "Final exam 20181 (03/01/2019, essay/UML).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20181.pdf"], "it3120-mat-018", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20181.pdf", "20181", "IT3120"),
        },
        "it3120-mat-019": {
            "note": "HOLD_PRIVACY: p1–2 exam text matches clean it3120-mat-038; p3–14 are handwritten student photos (sanitized OCR in .work/ocr/it3120-mat-019.json).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf"], "it3120-mat-019", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf", "20202", "IT3120", page_range=(1, 2), q_pattern=r"^Câu\s+(\d+)\b[\.\:\)]*\s*(.*)$"),
        },
        "it3120-mat-020": {
            "note": "Scanned LMS final exam 20211 (46 OCR pages; 1 student note on p25 via fitz).",
            "ocrPages": parse_ocr_exam_questions(load_ocr("it3120-mat-020"), "20211", "IT3120", "46p Moodle screenshot scan — student markings unverified.", extra_text_pdf_path=disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20211.pdf"]),
            "questions": [],
        },
        "it3120-mat-021": {
            "note": "Final exam 20212 Đề Chẵn (12/08/2022, essay/UML).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20212.pdf"], "it3120-mat-021", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20212.pdf", "20212", "IT3120"),
        },
        "it3120-mat-022": {
            "note": "Canonical merged final exam 20221 (p1–4 Đề Lẻ + p5–8 Đề Chẵn).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20221.pdf"], "it3120-mat-022", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20221.pdf", "20221", "IT3120"),
        },
        "it3120-mat-023": {
            "note": "MOOC daotao.ai final exam 20222 kíp 3 (18 text + 3 OCR pages p10,11,21).",
            "questions": parse_mooc_daotao_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20222.pdf"], "it3120-mat-023", "it3120", "20222", "IT3120", ocr_doc=load_ocr("it3120-mat-023")),
        },
        "it3120-mat-024": {
            "note": f"Final exam 20232 official published ('Thi-it3120-2k3hk2-pub') with p6 key table ({len(k_3120_232)} keys parsed).",
            "officialKeyTable": k_3120_232,
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20232.pdf"], "it3120-mat-024", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20232.pdf", "20232", "IT3120", official_key_map=k_3120_232, key_authority="OFFICIAL_KEY", q_pattern=r"^Câu\s+(\d+)\b[\.\:\)]*\s*(.*)$", stop_at_answer_key=True),
        },
        "it3120-mat-025": {
            "note": f"Final exam 20241 official published ('Thi-it3120E-2k4hk1-pub') with p5 key table ({len(k_3120_241)} keys parsed).",
            "officialKeyTable": k_3120_241,
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20241.pdf"], "it3120-mat-025", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20241.pdf", "20241", "IT3120E", official_key_map=k_3120_241, key_authority="OFFICIAL_KEY", q_pattern=r"^Câu\s+(\d+)\b[\.\:\)]*\s*(.*)$", stop_at_answer_key=True),
        },
        "it3120-mat-026": {
            "note": "BLEARNING HUST final exam 20242 (Kíp 3, 4, 5 — 53p with embedded 'The correct answer is:' keys & essay rubrics).",
            "questions": parse_moodle_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20242.pdf"], "it3120-mat-026", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20242.pdf", "20242", "IT3120", "EMBEDDED_MOODLE_KEY"),
        },
        "it3120-mat-027": {
            "note": "Moodle bangoc.bk final exam 20251 (Grade 4.00/4.00 = 100%): 11 radio MCQ w/ filled-dot keys + 5 interactive drag-drop/diagram items (Q3,4,7,8,12).",
            "questions": parse_moodle_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf"], "it3120-mat-027", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf", "20251", "IT3120", "EMBEDDED_MOODLE_100_PERCENT_RADIO_DOT", radio_vkey=vk_map["it3120-mat-027"]),
        },
        "it3120-mat-028": {
            "note": "Final exam 20252 official essay/UML + Barem điểm ('dethi-it3120-20252').",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20252.pdf"], "it3120-mat-028", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20252.pdf", "20252", "IT3120", q_pattern=r"^Câu\s+(\d+[a-z]?)\b[\.\:\)]*\s*(.*)$"),
        },
        "it3120-mat-029": {
            "note": "4 midterm MCQ papers 20242 (class 157517, ~158 Qs). 16 partial red lines noted in vector-keys.json (unverified).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - giữa kì 20242.pdf"], "it3120-mat-029", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - giữa kì 20242.pdf", "20242", "IT3120", q_pattern=r"^Q(\d+)\s*[\.\:]\s*(.*)$"),
        },
        "it3120-mat-030": {
            "note": "Mock exam 20202 Đề Chẵn (sequence diagram).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20202.pdf"], "it3120-mat-030", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20202.pdf", "20202", "IT3120", q_pattern=r"^Câu\s+(\d+)\b[\.\:\)]*\s*(.*)$"),
        },
        "it3120-mat-031": {
            "note": "Sample exam 20212 (20 MCQs + essay).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20212.pdf"], "it3120-mat-031", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20212.pdf", "20212", "IT3120", q_pattern=r"^(?:Câu\s+)?(\d{1,2})\.\s+([A-ZÀ-Ỹ].*)$"),
        },
        "it3120-mat-032": {
            "note": "Mock exam 20221 (oosad-pp1).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20221.pdf"], "it3120-mat-032", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20221.pdf", "20221", "IT3120"),
        },
        "it3120-mat-033": {
            "note": "Practice sheet 20232 ('cauhoi-tracnghiem').",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20232.pdf"], "it3120-mat-033", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20232.pdf", "20232", "IT3120", q_pattern=r"^(\d{1,2})\.\s+([A-ZÀ-Ỹ].*)$"),
        },
        "it3120-mat-034": {
            "note": "Practice exam 20241 ('it3120-pp-24-01').",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20241.pdf"], "it3120-mat-034", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20241.pdf", "20241", "IT3120"),
        },
        "it3120-mat-035": {
            "note": "HOLD_PRIVACY: SEB mock exam 20242 kíp 3 (student email/MSSV sanitized; p7 blank, p9 image-only OCR'd).",
            "questions": parse_mooc_daotao_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20242.pdf"], "it3120-mat-035", "it3120", "20242", "IT3120", ocr_doc=load_ocr("it3120-mat-035")),
        },
        "it3120-mat-036": {
            "note": "Tổng ôn 1: Moodle review quiz (17/20, 'The correct answer is:' embedded + lecturer essay notes).",
            "questions": parse_moodle_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 1.pdf"], "it3120-mat-036", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 1.pdf", "20242", "IT3120", "EMBEDDED_MOODLE_KEY"),
        },
        "it3120-mat-037": {
            "note": "Tổng ôn 2: ExamDemo BLEARNING HUST (18 unanswered demo questions).",
            "questions": parse_moodle_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 2.pdf"], "it3120-mat-037", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 2.pdf", "20242", "IT3120", "NO_KEY_AVAILABLE"),
        },
        "it3120-mat-038": {
            "note": "Clean standalone final exam 20202 kíp 3 (2p, U+200C stripped; prefer over HOLD_PRIVACY it3120-mat-019).",
            "questions": parse_numbered_mcq_pdf(disk["PTTKHT IT3120/Đề cuối kỳ/Thi-it3120-2k0hk2-2-1.pdf"], "it3120-mat-038", "it3120", "PTTKHT IT3120/Đề cuối kỳ/Thi-it3120-2k0hk2-2-1.pdf", "20202", "IT3120", q_pattern=r"^Câu\s+(\d+)\b[\.\:\)]*\s*(.*)$"),
        },
    }

    it3120_all = [q for info in it3120_sources.values() for q in info.get("questions", [])]
    it3120_dedup, it3120_conflicts = detect_dedup_and_conflicts(it3120_all, "it3120")

    it3120_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "subjectId": "it3120",
        "countsBySource": {
            mid: {
                "parsed": len(info.get("questions", [])),
                "ocrPages": len(info.get("ocrPages", [])),
                "withKey": sum(1 for q in info.get("questions", []) if q.get("detectedKeyLabels") or q.get("detectedKeyTexts")),
                "multipleChoice": sum(1 for q in info.get("questions", []) if q.get("questionTypeHint") == "multiple_choice"),
                "withPageDiagrams": sum(1 for q in info.get("questions", []) if (q.get("pageEmbeddedImageCount") or 0) > 0),
            }
            for mid, info in it3120_sources.items()
        },
        "deduplicationSummary": {
            "totalParsedQuestions": len(it3120_all),
            "uniqueStemClusters": len(it3120_dedup),
            "crossMaterialClusters": sum(1 for c in it3120_dedup if c["uniqueMaterialCount"] > 1),
            "conflictsDetected": len(it3120_conflicts),
        },
        "sources": it3120_sources,
        "dedupIndexCrossMaterial": [c for c in it3120_dedup if c["uniqueMaterialCount"] > 1],
    }

    # -------------------------------------------------------------------------
    # 5. IT3190 Structured Exams (`it3190-mat-015..020`)
    # -------------------------------------------------------------------------
    q_3190_019 = parse_mooc_daotao_pdf(
        disk["ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf"],
        "it3190-mat-019", "it3190", "20242", "IT3190",
        ungraded_blue_vkey=vk_map["it3190-mat-019"],
    )
    q_3190_020 = parse_it3190_midterm_020(
        disk["ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf"],
        blue_vkey=vk_map["it3190-mat-020"],
    )
    it3190_sources: dict[str, Any] = {
        "it3190-mat-015": {
            "semester": "20211",
            "mode": "OCR_PAGES",
            "note": "Scanned Moodle final exam 20211 (7p OCR + 1 student text annotation on p7). NO official key.",
            "ocrPages": parse_ocr_exam_questions(load_ocr("it3190-mat-015"), "20211", "IT3190", "Moodle screenshot scan — check math formulas carefully.", extra_text_pdf_path=disk["ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20211.pdf"]),
            "questions": [],
        },
        "it3190-mat-016": {
            "semester": "20212",
            "mode": "OCR_PAGES_PLUS_STUDENT_NOTES",
            "note": "Scanned Moodle final exam 20212 (13p OCR question stems + student-typed explanation text layer, score 23/40). COMMUNITY_OR_STUDENT — DO NOT AUTO-VERIFY.",
            "ocrPages": parse_ocr_exam_questions(load_ocr("it3190-mat-016"), "20212", "IT3190", "Moodle screenshots + student notes ('Final: 23/40').", extra_text_pdf_path=disk["ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf"]),
            "questions": [],
        },
        "it3190-mat-017": {
            "semester": "20221",
            "mode": "OCR_PAGES",
            "note": "Scanned Moodle final exam 20221 (40p OCR). Student tick marks are unverified — DO NOT AUTO-VERIFY.",
            "ocrPages": parse_ocr_exam_questions(load_ocr("it3190-mat-017"), "20221", "IT3190", "40p Moodle screenshot scan — student ticks unverified."),
            "questions": [],
        },
        "it3190-mat-018": {
            "semester": "20222",
            "relatedCourseCode": "IT3191E",
            "mode": "OCR_PAGES",
            "note": "Scanned MOOC final exam 20222 (14p OCR, IT3191E English track, 04/08/2023). Live timed exam, NO key.",
            "ocrPages": parse_ocr_exam_questions(load_ocr("it3190-mat-018"), "20222", "IT3191E", "14p MOOC timed exam scan (IT3191E)."),
            "questions": [],
        },
        "it3190-mat-019": {
            "semester": "20242",
            "mode": "STRUCTURED_TEXT",
            "selectionWarning": "UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY",
            "note": "HOLD_PRIVACY (student email/MSSV sanitized). Open edX timed exam (ungraded, results hidden). Blue radio picks are UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY!",
            "questions": q_3190_019,
        },
        "it3190-mat-020": {
            "semester": "20261",
            "classification": "MIDTERM_EXAM",
            "mode": "STRUCTURED_TEXT",
            "selectionWarning": "UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY",
            "note": "HOLD_PRIVACY (form greeting sanitized). MS Forms midterm 20261 GK (40 questions, supplementary pool). Blue radio picks are UNGRADED_STUDENT_SELECTION — DO NOT AUTO-VERIFY!",
            "questions": q_3190_020,
        },
    }

    it3190_all = q_3190_019 + q_3190_020
    it3190_dedup, it3190_conflicts = detect_dedup_and_conflicts(it3190_all, "it3190")

    it3190_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "subjectId": "it3190",
        "countsBySource": {
            mid: {
                "parsed": len(info.get("questions", [])),
                "ocrPages": len(info.get("ocrPages", [])),
                "officialKeyCount": 0,
                "ungradedStudentPickCount": sum(1 for q in info.get("questions", []) if q.get("ungradedStudentPickTexts")),
                "multipleChoice": sum(1 for q in info.get("questions", []) if q.get("questionTypeHint") == "multiple_choice"),
            }
            for mid, info in it3190_sources.items()
        },
        "sources": it3190_sources,
        "dedupIndexCrossMaterial": [c for c in it3190_dedup if c["uniqueMaterialCount"] > 1],
    }

    # -------------------------------------------------------------------------
    # 6. Conflicts & Summary
    # -------------------------------------------------------------------------
    all_conflicts = it3180_conflicts + it3120_conflicts + it3190_conflicts
    conflicts_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "policy": "Comparison uses normalized answer OPTION TEXT (ignoring shuffled letter labels A/B/C/D) and token Jaccard < 0.72. Only authoritative/embedded key sources are compared; ungraded student picks are excluded. Entries are split into POTENTIAL_TRUE_ANSWER_CONFLICT (overlapping option pool) vs GENERIC_STEM_DIFFERENT_FIGURE_OR_OPTIONS.",
        "totalConflicts": len(all_conflicts),
        "potentialTrueConflicts": sum(1 for c in all_conflicts if c["conflictKind"] == "POTENTIAL_TRUE_ANSWER_CONFLICT"),
        "genericStemCollisions": sum(1 for c in all_conflicts if c["conflictKind"] != "POTENTIAL_TRUE_ANSWER_CONFLICT"),
        "bySubject": {
            "it3180": len(it3180_conflicts),
            "it3120": len(it3120_conflicts),
            "it3190": len(it3190_conflicts),
        },
        "conflicts": all_conflicts,
    }

    summary_payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "outputs": {
            "it3180-mat-076.json": {"parsed": p076["parsedCount"], "inlineOmrExactMatches": p076["inlineAndOmrExactMatches"], **p076["counts"]},
            "it3180-mat-080.json": {"parsed": p080["parsedCount"], "inlineOmrExactMatches": p080["inlineAndOmrExactMatches"], **p080["counts"]},
            "it3180-mat-071.json": p071["counts"],
            "it3180-lms-quizzes.json": {
                "countsBySource": it3180_lms_payload["countsBySource"],
                "dedup": it3180_lms_payload["deduplicationSummary"],
            },
            "it3120-exams-structured.json": {
                "countsBySource": it3120_payload["countsBySource"],
                "dedup": it3120_payload["deduplicationSummary"],
            },
            "it3190-exams-structured.json": {
                "countsBySource": it3190_payload["countsBySource"],
            },
            "conflicts-detected.json": {
                "totalConflicts": len(all_conflicts),
                "bySubject": conflicts_payload["bySubject"],
            },
        },
        "grandTotals": {
            "structuredQuestionsParsed": (
                p076["parsedCount"]
                + p080["parsedCount"]
                + p071["counts"]["sectionA_parsed"]
                + p071["counts"]["sectionB_parsed"]
                + sum(v["parsed"] for v in it3180_lms_payload["countsBySource"].values())
                + len(it3120_all)
                + len(it3190_all)
            ),
            "ocrExamPagesBundled": (
                sum(len(info.get("ocrPages", [])) for info in it3120_sources.values())
                + sum(len(info.get("ocrPages", [])) for info in it3190_sources.values())
            ),
            "multipleChoiceHintCount": (
                p076["counts"]["multiple_choice"]
                + p080["counts"]["multiple_choice"]
                + p071["counts"]["sectionA_multipleChoice"]
                + sum(v["multipleChoice"] for v in it3180_lms_payload["countsBySource"].values())
                + sum(v["multipleChoice"] for v in it3120_payload["countsBySource"].values())
                + sum(v["multipleChoice"] for v in it3190_payload["countsBySource"].values())
            ),
            "crossSourceConflicts": len(all_conflicts),
        },
    }

    written = [
        (OUT_DIR / "it3180-mat-076.json", p076),
        (OUT_DIR / "it3180-mat-080.json", p080),
        (OUT_DIR / "it3180-mat-071.json", p071),
        (OUT_DIR / "it3180-lms-quizzes.json", it3180_lms_payload),
        (OUT_DIR / "it3120-exams-structured.json", it3120_payload),
        (OUT_DIR / "it3190-exams-structured.json", it3190_payload),
        (OUT_DIR / "conflicts-detected.json", conflicts_payload),
        (OUT_DIR / "parse-summary.json", summary_payload),
    ]
    for fp, data in written:
        write_json(fp, data)

    assert_no_pii_leaks([fp for fp, _ in written])

    print("ALL_PARSED_OK | PII_CLEAN")
    print(json.dumps(summary_payload["grandTotals"], ensure_ascii=False))
    print("  076:", p076["parsedCount"], p076["counts"])
    print("  080:", p080["parsedCount"], p080["counts"])
    print("  071:", p071["counts"])
    print("  3180 lms/exams:", {k: v["parsed"] for k, v in it3180_lms_payload["countsBySource"].items()})
    print("  3180 dedup:", it3180_lms_payload["deduplicationSummary"])
    print("  3120:", {k: (v["parsed"] or f"{v['ocrPages']}p-ocr") for k, v in it3120_payload["countsBySource"].items()})
    print("  3120 dedup:", it3120_payload["deduplicationSummary"])
    print("  3190:", it3190_payload["countsBySource"])
    print("  conflicts:", conflicts_payload["bySubject"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
