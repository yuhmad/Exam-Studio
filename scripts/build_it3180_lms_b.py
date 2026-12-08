#!/opt/anaconda3/bin/python3
"""
Task W3-IT3180-EXAMS-B: Extract, deduplicate, cross-verify, and pedagogically enrich:
  1. Weekly Moodle LMS Union: `it3180-mat-064` (BL-IT3180) ∪ `it3180-mat-061` (BL-IT4082)
     -> all 69/69 unique weekly quizzes (`0102`..`0908`, `Kết thúc chương 1..9`, `Pr01`..`Pr12`)
  2. MS Forms 20231 Comprehensive Quiz: `it3180-mat-071` Section A (p.1–48, Q1–Q100, 100/100 score;
     Q101–Q105 open-ended essays skipped and logged)
  3. Moodle LMS Midterm Supplementary Pool: `it3180-mat-060` (30/30 key; exact dup `069` skipped;
     tagged `ORIGINAL_OTHER_SOURCE` + `midterm-supplementary`; NO standalone midterm exam mode!)

Skipped duplicates / out-of-scope sources:
  - `it3180-mat-073`: iLovePDF re-compressed near-duplicate of `it3180-mat-064`
  - `it3180-mat-069`: exact SHA-256 duplicate of `it3180-mat-060`
  - `it3180-mat-071` p.49–103: rasterized second Forms attempt (outside Section A scope)

STRICTLY READ-ONLY on source PDFs (`CNPM IT3180/`).
Writes ONLY:
  - `.work/it3180/batch-lms-quizzes.json`
  - `.work/it3180/batch-lms-exam-defs.json`

Run:
  /opt/anaconda3/bin/python3 scripts/build_it3180_lms_b.py
  /opt/anaconda3/bin/python3 scripts/build_it3180_lms_b.py --audit
"""

from __future__ import annotations

import argparse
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
WORK_DIR = WORKSPACE / ".work" / "it3180"
TEXT_DIR = WORK_DIR / "texts"
PACK_DIR = WORKSPACE / "public" / "packs" / "it3180"
PUBLIC_DIR = WORKSPACE / "public"
SOURCE_ROOT = WORKSPACE / "CNPM IT3180"

OUT_BATCH = WORK_DIR / "batch-lms-quizzes.json"
OUT_EXAMS = WORK_DIR / "batch-lms-exam-defs.json"

SCHEMA_VERSION = "1.0.0"
VERIFIED_DATE = "2026-12-09"
VERIFIED_BY = "it3180-lms"

# Exact set of MS Forms mat-071 Section A questions whose visual figure is missing/unextracted
MAT071_MISSING_FIG_QNUMS: dict[int, str] = {
    6: "Ảnh biểu đồ UML có trong PDF gốc (mat-071 tr.4, 527x320) nhưng chưa được crop sang public/figures/it3180/.",
    9: "Ảnh biểu đồ UML có trong PDF gốc (mat-071 tr.6, 726x332) nhưng chưa được crop sang public/figures/it3180/.",
    12: "Ảnh biểu đồ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.7, 0 ảnh).",
    23: "Ảnh 3 mockup màn hình giao diện không được tải/nhúng trong bản in PDF gốc (mat-071 tr.12, 0 ảnh).",
    36: "Ảnh sơ đồ lớp UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.17, 0 ảnh).",
    37: "Ảnh sơ đồ lớp UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.17, 0 ảnh).",
    52: "Ảnh minh họa màn hình di động không được tải/nhúng trong bản in PDF gốc (mat-071 tr.24, 0 ảnh).",
    54: "Ảnh ký hiệu quan hệ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.25, 0 ảnh).",
    59: "Lưới 4 ảnh biểu đồ lớp UML (Option 1–4) không được tải/nhúng trong bản in PDF gốc (mat-071 tr.27, 0 ảnh; radio vector bên phải [318.7, 452.3] chọn Option 4).",
    68: "Ảnh biểu đồ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.31, 0 ảnh).",
    79: "Ảnh biểu đồ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.36, 0 ảnh).",
    81: "Ảnh ký hiệu UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.37, 0 ảnh).",
    85: "Ảnh biểu đồ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.39, 0 ảnh).",
    90: "Ảnh minh họa màn hình giao diện không được tải/nhúng trong bản in PDF gốc (mat-071 tr.41, 0 ảnh).",
    100: "Ảnh biểu đồ UML không được tải/nhúng trong bản in PDF gốc (mat-071 tr.45, 0 ảnh).",
}

# ---------------------------------------------------------------------------
# Unicode / Text Normalization & PII Hygiene
# ---------------------------------------------------------------------------

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_accents(s: str) -> str:
    s = nfc(s).lower().replace("đ", "d")
    return "".join(
        ch for ch in unicodedata.normalize("NFD", s)
        if unicodedata.category(ch) != "Mn"
    )


def clean_inline_tex_and_ws(s: str) -> str:
    s = nfc(s)
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    s = s.replace("\u00a0", " ")
    # Convert Moodle stray LaTeX italic/bold markup cleanly to Markdown
    s = re.sub(r"\{\\it\s+([^}]+)\}", lambda m: f"*{m.group(1).strip()}*", s)
    s = re.sub(r"\{\\bf\s+([^}]+)\}", lambda m: f"**{m.group(1).strip()}**", s)
    s = re.sub(r"\\emph\{([^}]+)\}", lambda m: f"*{m.group(1).strip()}*", s)
    # Remove any stray ASCII control characters except newline
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\s+([,;:?!\)])", r"\1", s)
    s = re.sub(r"\s+\.(?!\.)", ".", s)
    s = re.sub(r"([(])\s+", r"\1", s)
    return s.strip()


def clean_multiline_text(lines: list[str]) -> str:
    out: list[str] = []
    for raw in lines:
        ln = nfc(raw).replace("\u00a0", " ")
        ln = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", ln).strip()
        if not ln:
            continue
        is_bullet = bool(re.match(
            r"^(?:[-•▪‣*]|\d+[.)]|\([a-z0-9]+\)|//|if\b|else\b|for\b|while\b|return\b|class\b|public\b|private\b|int\b|void\b|float\b|def\b|\{|\})\s*",
            ln,
        ))
        if not out:
            out.append(ln)
        elif is_bullet or out[-1].endswith(":"):
            out.append("\n" + ln)
        else:
            out.append(" " + ln)
    joined = "".join(out)
    cleaned_lines = [clean_inline_tex_and_ws(part) for part in joined.split("\n")]
    return "\n".join(p for p in cleaned_lines if p).strip()


def norm_key(s: str) -> str:
    s = nfc(s).lower()
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    s = s.replace("\u00a0", " ")
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    s = s.replace("–", "-").replace("—", "-").replace("…", "...")
    s = s.replace("*", "").replace("$", "")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"[.\s]+$", "", s)
    s = re.sub(r"\s*([,.;:?!()\"'/])\s*", r"\1", s)
    return s


def norm_loose(s: str) -> str:
    s = strip_accents(s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def scan_pii(text: str) -> list[str]:
    hits: list[str] = []
    for m in re.finditer(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
        em = m.group(0).lower()
        if not em.endswith(("example.com", "domain.com", "test.com")):
            hits.append(f"email:{em}")
    if re.search(r"attempt=\d+", text):
        hits.append("moodle_attempt_id")
    if re.search(r"responsepage\.aspx\?id=(?!\[REDACTED)", text, re.I):
        hits.append("msforms_token")
    if re.search(r"https?://lms\.hust\.edu\.vn", text, re.I):
        hits.append("lms_url")
    if re.search(r"https?://forms\.office\.com", text, re.I):
        hits.append("msforms_url")
    for m in re.finditer(r"\b20[12]\d{5}\b", text):
        hits.append(f"mssv:{m.group(0)}")
    return hits


def find_pdf_by_material_id(materials: dict[str, dict[str, Any]], mat_id: str) -> Path:
    rec = materials[mat_id]
    rel_nfc = nfc(rec["relativePath"])
    direct = WORKSPACE / rec["relativePath"]
    if direct.exists():
        return direct
    target_name = nfc(Path(rel_nfc).name)
    for root, _, files in os.walk(SOURCE_ROOT):
        for fn in files:
            if nfc(fn) == target_name:
                cand = Path(root) / fn
                if nfc(str(cand.relative_to(WORKSPACE))) == rel_nfc:
                    return cand
    for root, _, files in os.walk(SOURCE_ROOT):
        for fn in files:
            if nfc(fn) == target_name:
                return Path(root) / fn
    raise FileNotFoundError(f"Could not locate PDF for {mat_id}: {rel_nfc}")


def slugify_tag(s: str) -> str:
    s = strip_accents(s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:58]


# ---------------------------------------------------------------------------
# Figure Index & PDF Image Mapping
# ---------------------------------------------------------------------------

def load_figure_index() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    fi = json.loads((WORK_DIR / "figures-index.json").read_text(encoding="utf-8"))
    by_id: dict[str, dict[str, Any]] = {}
    by_sha: dict[str, dict[str, Any]] = {}
    for f in fi["figures"]:
        by_id[f["figureId"]] = f
        by_sha[f["sha256"]] = f
    return by_id, by_sha


def index_moodle_pdf_images(
    pdf_path: Path,
    by_sha: dict[str, dict[str, Any]],
) -> dict[int, dict[str, Any]]:
    doc = fitz.open(str(pdf_path))
    result: dict[int, dict[str, Any]] = {}
    for pi in range(len(doc)):
        pg = doc[pi]
        imgs_raw = pg.get_images(full=True)
        imgs: list[tuple[float, float, float, float, int, int, str]] = []
        seen_pos: set[tuple[int, int, str]] = set()
        for im in imgs_raw:
            xref = im[0]
            w_px, h_px = im[2], im[3]
            if w_px < 60 or h_px < 40:
                continue
            try:
                raw_bytes = doc.extract_image(xref)["image"]
            except Exception:
                continue
            h = hashlib.sha256(raw_bytes).hexdigest()
            fig = by_sha.get(h)
            if not fig:
                continue
            fid = fig["figureId"]
            for r in pg.get_image_rects(xref):
                if r.width < 30 or r.height < 25:
                    continue
                pos_key = (round(r.y0), round(r.x0), fid)
                if pos_key in seen_pos:
                    continue
                seen_pos.add(pos_key)
                imgs.append((r.y0, r.x0, r.y1, r.x1, w_px, h_px, fid))
        if not imgs:
            continue
        imgs.sort(key=lambda x: (x[0], x[1]))

        q_anchors: list[tuple[float, int]] = []
        ca_anchors: list[float] = []
        tdict = pg.get_text("dict")
        for blk in tdict.get("blocks", []):
            if blk.get("type") != 0:
                continue
            for ln in blk.get("lines", []):
                txt = "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip()
                y0 = ln["bbox"][1]
                x0 = ln["bbox"][0]
                mq = re.match(r"^Question\s+(\d+)$", txt)
                if mq and x0 < 200:
                    q_anchors.append((y0, int(mq.group(1))))
                if re.search(r"The correct answers?\s+(?:is|are)", txt):
                    ca_anchors.append(y0)
        q_anchors.sort()
        ca_anchors.sort()
        result[pi + 1] = {
            "q_anchors": q_anchors,
            "ca_anchors": ca_anchors,
            "images": imgs,
        }
    doc.close()
    return result


def build_figure_ref(
    fig_id: str,
    by_id: dict[str, dict[str, Any]],
    chapter_id: str,
    caption: str,
    alt: str,
) -> dict[str, Any]:
    meta = by_id[fig_id]
    kind = "ORIGINAL_CROP"
    low_alt = strip_accents(alt + " " + caption)
    if any(k in low_alt for k in ("use case", "usecase", "class", "uml", "activity", "sequence", "state", "bieu do lop", "ca su dung", "hoat dong", "quan he", "ket tap", "composite")):
        kind = "UML_DIAGRAM"
    elif any(k in low_alt for k in ("cfg", "luong dieu khien", "do thi", "mien tuong duong", "prototyping", "mau thu", "git", "phien ban")):
        kind = "CHART"
    src_path = meta["publicPath"]
    return {
        "id": fig_id,
        "src": src_path,
        "alt": alt[:480],
        "caption": caption[:580],
        "kind": kind,
        "isDerivative": False,
        "sourceRef": {
            "materialId": meta["materialId"],
            "pdfPage": int(meta["page"]),
            "evidenceType": "DIAGRAM",
        },
        "width": int(meta["width"]),
        "height": int(meta["height"]),
    }


# ---------------------------------------------------------------------------
# Moodle LMS Parser (mat-064, mat-061, mat-060)
# ---------------------------------------------------------------------------

MOODLE_SKIP_RE = re.compile(
    r"^(?:"
    r"Hide sidebars"
    r"|Home Courses Support News En"
    r"|BL-IT\d+.*"
    r"|Started on .*"
    r"|State Finished"
    r"|Completed on .*"
    r"|Time taken .*"
    r"|Marks [\d./]+"
    r"|Grade [\d.]+ out of .*"
    r"|Jump to\.\.\."
    r"|Copyright © .*"
    r"|◄ .*|► .*"
    r"|\[IMAGES_ON_PAGE:.*\]"
    r"|\[SCANNED_PAGE:.*\]"
    r"|https?://lms\.hust\.edu\.vn/.*"
    r"|\d{1,2}/\d{1,2}/\d{2},\s+\d{1,2}:\d{2}\s+(?:AM|PM)\s+.*Attempt review.*"
    r"|\d{1,2}:\d{2}\s+\d{1,2}/\d{1,2}/\d{2}\s+.*Attempt review.*"
    r"|Quiz [^:\n]+: Attempt review.*"
    r"|Kiểm tra [^:\n]+: Attempt review.*"
    r"|Finish review"
    r"|Skip Quiz navigation.*"
    r"|Quiz navigation"
    r"|Show one page at a time"
    r")$"
)

STATUS_LINE_RE = re.compile(
    r"^(?:\[(?:Correct|Incorrect|Partially correct|Not answered|Complete|Marked out of|Mark [^\]]+)\]"
    r"|Correct|Incorrect|Partially correct|Not answered|Marked out of [\d.]+"
    r"|Mark [\d.]+ out of [\d.]+"
    r"|Flag question|Question text|Feedback)$"
)


def parse_quiz_code(breadcrumb: str) -> str:
    b = nfc(breadcrumb).strip()
    m = re.search(r"(Quiz (?:0\d{3}|Pr\d{2}|Kết thúc chương \d))$", b)
    if m:
        return m.group(1)
    if "Kiểm tra giữa kỳ" in b:
        return "Kiểm tra giữa kỳ"
    if "Kiểm tra cuối kỳ" in b:
        return "Kiểm tra cuối kỳ"
    return b[-40:].strip()


def quiz_sort_key(quiz_label: str) -> tuple[int, int, str]:
    m = re.match(r"^Quiz 0(\d)(\d{2})$", quiz_label)
    if m:
        return (int(m.group(1)), int(m.group(2)), quiz_label)
    m = re.match(r"^Quiz Kết thúc chương (\d)$", quiz_label)
    if m:
        return (int(m.group(1)), 99, quiz_label)
    m = re.match(r"^Quiz Pr(\d{2})$", quiz_label)
    if m:
        return (10, int(m.group(1)), quiz_label)
    return (99, 99, quiz_label)


def match_multiselect_answers(
    answer_blob: str,
    options: list[dict[str, Any]],
) -> tuple[list[int], str]:
    """
    Exact DP/backtracking ordered subset matcher for Moodle `The correct answers are: ...`.
    Handles commas INSIDE option strings safely!
    """
    blob_clean = clean_inline_tex_and_ws(answer_blob)
    blob_norm = norm_key(blob_clean)
    opt_norms = [norm_key(o["text"]) for o in options]
    n = len(options)

    for i, on in enumerate(opt_norms):
        if on and on == blob_norm:
            return [i], "exact_single"

    memo: dict[tuple[int, int], list[int] | None] = {}

    def dfs(pos: int, used_mask: int) -> list[int] | None:
        while pos < len(blob_norm) and blob_norm[pos] in ",; \n":
            pos += 1
        if pos == len(blob_norm):
            return []
        state = (pos, used_mask)
        if state in memo:
            return memo[state]
        cands = []
        for i in range(n):
            if used_mask & (1 << i):
                continue
            on = opt_norms[i]
            if not on:
                continue
            if blob_norm.startswith(on, pos):
                end_pos = pos + len(on)
                if end_pos == len(blob_norm) or blob_norm[end_pos] in ",; \n.":
                    cands.append((len(on), i, end_pos))
        cands.sort(reverse=True)
        for _, i, end_pos in cands:
            if end_pos < len(blob_norm) and blob_norm[end_pos] == ".":
                end_pos += 1
            rest = dfs(end_pos, used_mask | (1 << i))
            if rest is not None:
                res = [i] + rest
                memo[state] = res
                return res
        memo[state] = None
        return None

    matched = dfs(0, 0)
    if matched:
        return sorted(matched), "exact_dp"

    # Loose accent-stripped fallback
    blob_loose = norm_loose(blob_clean)
    opt_looses = [norm_loose(o["text"]) for o in options]
    memo2: dict[tuple[int, int], list[int] | None] = {}

    def dfs_loose(pos: int, used_mask: int) -> list[int] | None:
        while pos < len(blob_loose) and blob_loose[pos] == " ":
            pos += 1
        if pos == len(blob_loose):
            return []
        state = (pos, used_mask)
        if state in memo2:
            return memo2[state]
        cands = []
        for i in range(n):
            if used_mask & (1 << i):
                continue
            ol = opt_looses[i]
            if not ol:
                continue
            if blob_loose.startswith(ol, pos):
                end_pos = pos + len(ol)
                if end_pos == len(blob_loose) or blob_loose[end_pos] == " ":
                    cands.append((len(ol), i, end_pos))
        cands.sort(reverse=True)
        for _, i, end_pos in cands:
            rest = dfs_loose(end_pos, used_mask | (1 << i))
            if rest is not None:
                res = [i] + rest
                memo2[state] = res
                return res
        memo2[state] = None
        return None

    matched2 = dfs_loose(0, 0)
    if matched2:
        return sorted(matched2), "loose_dp"

    return [], "unresolved"


def match_single_answer(answer_blob: str, options: list[dict[str, Any]]) -> tuple[list[int], str]:
    blob_clean = clean_inline_tex_and_ws(answer_blob)
    blob_norm = norm_key(blob_clean)
    opt_norms = [norm_key(o["text"]) for o in options]

    exact = [i for i, on in enumerate(opt_norms) if on and on == blob_norm]
    if len(exact) == 1:
        return exact, "exact"

    blob_loose = norm_loose(blob_clean)
    opt_looses = [norm_loose(o["text"]) for o in options]
    loose = [i for i, ol in enumerate(opt_looses) if ol and ol == blob_loose]
    if len(loose) == 1:
        return loose, "loose_exact"

    if blob_loose:
        pref = [i for i, ol in enumerate(opt_looses) if ol and (ol.startswith(blob_loose) or blob_loose.startswith(ol))]
        if len(pref) == 1 and min(len(opt_looses[pref[0]]), len(blob_loose)) >= 8:
            return pref, "prefix"

    btok = set(blob_loose.split())
    if btok:
        scores = []
        for i, ol in enumerate(opt_looses):
            otok = set(ol.split())
            if not otok:
                continue
            j = len(btok & otok) / len(btok | otok)
            scores.append((j, i))
        scores.sort(reverse=True)
        if scores and scores[0][0] >= 0.88 and (len(scores) == 1 or scores[0][0] - scores[1][0] >= 0.15):
            return [scores[0][1]], f"jaccard_{scores[0][0]:.2f}"

    return [], "unresolved"


def normalize_floating_math_ops(lines_p: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """
    Fix Moodle Cambria Math floating baseline symbols (`∧` / `∨`) where PyMuPDF emits
    the operator on its own line immediately above `X Y` (e.g. Kết thúc C6 Q16: `064` p.140, `061` p.123).
    """
    out: list[tuple[int, str]] = []
    i = 0
    while i < len(lines_p):
        pg, ln = lines_p[i]
        st = ln.strip()
        if st in ("∧", "∨") and i + 1 < len(lines_p):
            nxt_pg, nxt_ln = lines_p[i + 1]
            nxt_st = nxt_ln.strip()
            # Case A: `ký hiệu thể hiện toán tử logic {\bf and}.`
            if nxt_st.startswith("ký hiệu thể hiện"):
                out.append((nxt_pg, nxt_st.replace("ký hiệu thể hiện", f"ký hiệu {st} thể hiện", 1)))
                i += 2
                continue
            # Case B: `b. X Y` or `d. X Y` or `The correct answer is: X Y`
            if re.search(r"\bX\s+Y\b", nxt_st):
                out.append((nxt_pg, re.sub(r"\bX\s+Y\b", f"X {st} Y", nxt_st, count=1)))
                i += 2
                continue
            # Case C: `c. X` followed by `∧` followed by `Y` (`061` p.123)
            if out and re.search(r"\bX$", out[-1][1].strip()) and nxt_st == "Y":
                prev_pg, prev_ln = out.pop()
                out.append((prev_pg, f"{prev_ln.rstrip()} {st} Y"))
                i += 2
                continue
        out.append((pg, ln))
        i += 1
    return out


def parse_moodle_file(
    mat_id: str,
    text_path: Path,
    pdf_path: Path,
    by_sha: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    raw_txt = text_path.read_text(encoding="utf-8")
    pdf_img_idx = index_moodle_pdf_images(pdf_path, by_sha)

    events: list[tuple[int, str, str]] = []
    cur_page = 0
    cur_quiz = "UNKNOWN"
    quizzes_seen: list[str] = []

    for line in raw_txt.splitlines():
        mp = re.match(r"^=== PAGE (\d+) ===$", line.strip())
        if mp:
            cur_page = int(mp.group(1))
            continue
        if line.startswith("Dashboard My courses"):
            cur_quiz = parse_quiz_code(line)
            if cur_quiz not in quizzes_seen:
                quizzes_seen.append(cur_quiz)
            events.append((cur_page, cur_quiz, "__QUIZ_BOUNDARY__"))
            continue
        events.append((cur_page, cur_quiz, line))

    raw_blocks: list[dict[str, Any]] = []
    cur_blk: dict[str, Any] | None = None
    for page, quiz, line in events:
        if line == "__QUIZ_BOUNDARY__":
            if cur_blk is not None:
                raw_blocks.append(cur_blk)
                cur_blk = None
            continue
        st_ln = line.strip()
        mq = re.match(r"^\[?Question (\d+)\]?$", st_ln)
        if mq:
            if cur_blk is not None:
                raw_blocks.append(cur_blk)
            cur_blk = {
                "mat_id": mat_id,
                "quiz": quiz,
                "q_num": int(mq.group(1)),
                "start_page": page,
                "end_page": page,
                "lines": [],
            }
            continue
        if cur_blk is not None:
            if st_ln == "Jump to..." or st_ln.startswith(("◄ ", "Copyright © ")):
                raw_blocks.append(cur_blk)
                cur_blk = None
                continue
            if MOODLE_SKIP_RE.match(st_ln):
                continue
            # Strip inline "Hide sidebars " prefix/suffix (e.g. mat-064 p.265 `Hide sidebars a. Liên tục...`)
            cleaned_ln = re.sub(r"^\s*Hide sidebars\s+", "", line)
            cleaned_ln = re.sub(r"\s+Hide sidebars\s*$", "", cleaned_ln)
            cur_blk["lines"].append((page, cleaned_ln))
            if cleaned_ln.strip():
                cur_blk["end_page"] = page

    if cur_blk is not None:
        raw_blocks.append(cur_blk)

    parsed: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for blk in raw_blocks:
        lines_p = normalize_floating_math_ops(blk["lines"])
        idx = 0
        attempt_status = "UNKNOWN"
        saw_mark_of = False
        while idx < len(lines_p):
            s = lines_p[idx][1].strip()
            if not s:
                idx += 1
                continue
            if s in ("[Correct]", "Correct"):
                attempt_status = "Correct"
                idx += 1
                continue
            if s in ("[Incorrect]", "Incorrect"):
                attempt_status = "Incorrect"
                idx += 1
                continue
            if s in ("[Partially correct]", "Partially correct"):
                attempt_status = "Partially correct"
                idx += 1
                continue
            if s in ("[Not answered]", "Not answered"):
                attempt_status = "Not answered"
                idx += 1
                continue
            if re.match(r"^\[Mark [\d.]+ out of\]$", s) or s == "[Marked out of]":
                saw_mark_of = True
                idx += 1
                continue
            if saw_mark_of and re.match(r"^[\d.]+$", s):
                saw_mark_of = False
                idx += 1
                continue
            if STATUS_LINE_RE.match(s):
                idx += 1
                continue
            break

        body_lines = lines_p[idx:]

        sel_idx = None
        sel_kind = None
        for i, (_, ln) in enumerate(body_lines):
            st = ln.strip()
            if st == "Select one:":
                sel_idx = i
                sel_kind = "single"
                break
            if st == "Select one or more:":
                sel_idx = i
                sel_kind = "multi"
                break

        if sel_idx is None:
            issues.append({
                "materialId": mat_id,
                "quiz": blk["quiz"],
                "qNum": blk["q_num"],
                "page": blk["start_page"],
                "reason": "no_select_marker",
            })
            continue

        stem_raw_lines = [l for _, l in body_lines[:sel_idx]]
        after_sel = body_lines[sel_idx + 1:]

        ca_idx = None
        ca_mode = None
        ca_inline = ""
        for i, (_, ln) in enumerate(after_sel):
            st = ln.strip()
            m_tf = re.match(r"^The correct answer is '?(True|False)'?\.?$", st)
            if m_tf:
                ca_idx = i
                ca_mode = "tf"
                ca_inline = m_tf.group(1)
                break
            m_s = re.match(r"^The correct answer is:\s*(.*)$", st)
            if m_s:
                ca_idx = i
                ca_mode = "single"
                ca_inline = m_s.group(1)
                break
            m_p = re.match(r"^The correct answers are:\s*(.*)$", st)
            if m_p:
                ca_idx = i
                ca_mode = "multi"
                ca_inline = m_p.group(1)
                break

        opt_region = after_sel[:ca_idx] if ca_idx is not None else after_sel
        ca_tail_lines = [ca_inline] + [l for _, l in after_sel[ca_idx + 1:]] if ca_idx is not None else []
        ca_tail_clean = []
        for l in ca_tail_lines:
            st = l.strip()
            if not st or st.startswith("Your answer is"):
                continue
            if re.match(r"^(?:Đúng|Sai|True|False)$", st) and ca_mode == "tf":
                continue
            ca_tail_clean.append(st)
        answer_blob = " ".join(ca_tail_clean).strip()

        options: list[dict[str, Any]] = []
        non_empty_opt = [(pg, l.strip()) for pg, l in opt_region if l.strip()]
        is_native_tf = (
            sel_kind == "single"
            and len(non_empty_opt) >= 2
            and re.match(r"^True(?:\s*\[MARKED:moodle_(?:check|cross)\])?$", non_empty_opt[0][1])
            and re.match(r"^False(?:\s*\[MARKED:moodle_(?:check|cross)\])?$", non_empty_opt[1][1])
        )

        if is_native_tf:
            for key_word, display in [("True", "Đúng (True)"), ("False", "Sai (False)")]:
                raw_ln = non_empty_opt[0][1] if key_word == "True" else non_empty_opt[1][1]
                options.append({
                    "orig_letter": "a" if key_word == "True" else "b",
                    "text": display,
                    "checked": "[MARKED:moodle_check]" in raw_ln,
                    "crossed": "[MARKED:moodle_cross]" in raw_ln,
                    "figureId": None,
                })
        else:
            cur_opt: dict[str, Any] | None = None
            for pg, raw_ln in opt_region:
                st = raw_ln.strip()
                if not st:
                    continue
                if st in ("Your answer is correct.", "Your answer is incorrect.", "Your answer is partially correct."):
                    break
                if st in ("[MARKED:moodle_check]", "[MARKED:moodle_cross]"):
                    if cur_opt is not None:
                        if st == "[MARKED:moodle_check]":
                            cur_opt["checked"] = True
                        else:
                            cur_opt["crossed"] = True
                    continue
                mo = re.match(r"^([a-h])\.\s*(.*)$", st)
                if mo:
                    letter = mo.group(1)
                    rest = mo.group(2)
                    expected_next = chr(ord("a") + len(options) + (1 if cur_opt is not None else 0))
                    if letter == expected_next or (letter == "a" and len(options) == 0 and cur_opt is None):
                        if cur_opt is not None:
                            options.append(cur_opt)
                        checked = "[MARKED:moodle_check]" in rest
                        crossed = "[MARKED:moodle_cross]" in rest
                        rest = rest.replace("[MARKED:moodle_check]", "").replace("[MARKED:moodle_cross]", "").strip()
                        cur_opt = {
                            "orig_letter": letter,
                            "lines": [rest] if rest else [],
                            "checked": checked,
                            "crossed": crossed,
                            "figureId": None,
                        }
                        continue
                if cur_opt is not None:
                    if "[MARKED:moodle_check]" in st:
                        cur_opt["checked"] = True
                        st = st.replace("[MARKED:moodle_check]", "").strip()
                    if "[MARKED:moodle_cross]" in st:
                        cur_opt["crossed"] = True
                        st = st.replace("[MARKED:moodle_cross]", "").strip()
                    if st:
                        cur_opt["lines"].append(st)
            if cur_opt is not None:
                options.append(cur_opt)
            for o in options:
                o["text"] = clean_multiline_text(o.pop("lines"))
                o["text"] = re.sub(r"\s*Your answer is (?:correct|incorrect|partially correct)\.\s*$", "", o["text"]).strip()

        stem = clean_multiline_text(stem_raw_lines)
        q_pages = sorted(set(range(blk["start_page"], blk["end_page"] + 1)))

        is_image_option_q = len(options) >= 2 and all(o["text"] == "" for o in options)
        stem_fig_ids: list[str] = []
        key_fig_id: str | None = None

        for pg in q_pages:
            pinfo = pdf_img_idx.get(pg)
            if not pinfo:
                continue
            q_anc = pinfo["q_anchors"]
            y_start = 0.0
            y_end = 1e9
            if q_anc:
                found_idx = None
                for ai, (_, aq) in enumerate(q_anc):
                    if aq == blk["q_num"]:
                        found_idx = ai
                        break
                if found_idx is not None:
                    y_start = q_anc[found_idx][0] - 12.0
                    if found_idx + 1 < len(q_anc):
                        y_end = q_anc[found_idx + 1][0] - 8.0
                elif pg > blk["start_page"]:
                    y_start = 0.0
                    y_end = q_anc[0][0] - 8.0
                else:
                    continue

            owned_imgs = [im for im in pinfo["images"] if y_start <= im[0] < y_end]
            if not owned_imgs:
                continue

            if is_image_option_q:
                ca_ys = [cy for cy in pinfo["ca_anchors"] if y_start <= cy < y_end]
                ca_y = ca_ys[0] if ca_ys else 1e9
                opt_imgs = [im for im in owned_imgs if im[0] < ca_y - 4.0 and im[1] < 250.0]
                ans_imgs = [im for im in owned_imgs if im[0] >= ca_y - 10.0 or im[1] >= 250.0]
                if len(opt_imgs) == len(options):
                    for oi, im in enumerate(opt_imgs):
                        options[oi]["figureId"] = im[6]
                        lbl = chr(ord("A") + oi)
                        options[oi]["text"] = f"Sơ đồ phương án {lbl}"
                if ans_imgs:
                    key_fig_id = ans_imgs[0][6]
            else:
                for im in owned_imgs:
                    if im[6] not in stem_fig_ids:
                        stem_fig_ids.append(im[6])

        # Resolve correct indices
        correct_indices: list[int] = []
        key_method = "none"
        if is_native_tf and ca_mode == "tf":
            correct_indices = [0 if ca_inline == "True" else 1]
            key_method = "tf_exact"
        elif is_image_option_q:
            if key_fig_id:
                hits = [i for i, o in enumerate(options) if o.get("figureId") == key_fig_id]
                if len(hits) == 1:
                    correct_indices = hits
                    key_method = "image_sha256_exact"
                elif len(hits) > 1:
                    correct_indices = hits
                    key_method = "image_sha256_duplicate_option"
        elif ca_mode == "multi" or sel_kind == "multi":
            if answer_blob:
                correct_indices, key_method = match_multiselect_answers(answer_blob, options)
        elif ca_mode == "single":
            if answer_blob:
                correct_indices, key_method = match_single_answer(answer_blob, options)

        # Normalize questionType:
        # - Moodle single-choice questions with MULTIPLE 100%-credit answers in `The correct answers are:`
        #   are promoted to `multiple_choice` so NO valid answer is discarded!
        single_any_of_multi = False
        q_type = "single_choice"
        if is_native_tf:
            q_type = "true_false"
        elif sel_kind == "multi":
            q_type = "multiple_choice"
        elif len(correct_indices) > 1 and key_method != "image_sha256_duplicate_option":
            q_type = "multiple_choice"
            single_any_of_multi = True
        elif len(options) == 2:
            tnorms = {norm_key(o["text"]) for o in options}
            if tnorms in ({"đúng", "sai"}, {"true", "false"}, {"đúng (true)", "sai (false)"}):
                q_type = "true_false"

        # Format KaTeX cleanly for X ∧ Y / X ∨ Y question (`Kết thúc chương 6` Q16)
        if "toán tử logic **or**" in stem and "toán tử logic **and**" in stem:
            stem = stem.replace("ký hiệu ∨", "ký hiệu $\\lor$").replace("ký hiệu ∧", "ký hiệu $\\land$")
            for o in options:
                if o["text"] == "X":
                    o["text"] = "$X$"
                elif o["text"] == "Y":
                    o["text"] = "$Y$"
                elif o["text"] == "X ∨ Y":
                    o["text"] = "$X \\lor Y$"
                elif o["text"] == "X ∧ Y":
                    o["text"] = "$X \\land Y$"

        checked_indices = [i for i, o in enumerate(options) if o["checked"]]
        crossed_indices = [i for i, o in enumerate(options) if o["crossed"]]
        marker_mismatch = False
        if attempt_status == "Correct" and checked_indices and correct_indices:
            if single_any_of_multi:
                # On Moodle `Select one:` with multiple 100% keys, picking ANY ONE of them is marked Correct
                if not set(checked_indices).issubset(set(correct_indices)):
                    marker_mismatch = True
            elif sorted(checked_indices) != sorted(correct_indices):
                marker_mismatch = True

        rec = {
            "materialId": mat_id,
            "quiz": blk["quiz"],
            "qNum": blk["q_num"],
            "pdfPage": blk["start_page"],
            "endPage": blk["end_page"],
            "attemptStatus": attempt_status,
            "questionType": q_type,
            "singleAnyOfMulti": single_any_of_multi,
            "stem": stem,
            "options": options,
            "isImageOption": is_image_option_q,
            "stemFigureIds": stem_fig_ids,
            "keyFigureId": key_fig_id,
            "answerBlob": answer_blob,
            "caMode": ca_mode,
            "correctIndices": correct_indices,
            "checkedIndices": checked_indices,
            "crossedIndices": crossed_indices,
            "keyMethod": key_method,
            "markerMismatch": marker_mismatch,
        }
        parsed.append(rec)

        if len(options) < 2 or not stem or not correct_indices or marker_mismatch or key_method == "image_sha256_duplicate_option":
            issues.append({
                "materialId": mat_id,
                "quiz": blk["quiz"],
                "qNum": blk["q_num"],
                "page": blk["start_page"],
                "reason": (
                    "lt2_options" if len(options) < 2
                    else "empty_stem" if not stem
                    else "dup_image_option" if key_method == "image_sha256_duplicate_option"
                    else "marker_mismatch" if marker_mismatch
                    else f"unresolved_key({key_method})"
                ),
                "stem": stem[:95],
                "optCount": len(options),
                "answerBlob": answer_blob[:95],
                "correctIndices": correct_indices,
                "checkedIndices": checked_indices,
                "crossedIndices": crossed_indices,
            })

    return parsed, issues, quizzes_seen


# ---------------------------------------------------------------------------
# MS Forms Parser: it3180-mat-071 Section A (p.1–48, Q1–Q100)
# ---------------------------------------------------------------------------

def parse_mat071_section_a(
    pdf_path: Path,
    by_sha: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    doc = fitz.open(str(pdf_path))
    stream: list[dict[str, Any]] = []

    for pi in range(48):
        pg = doc[pi]
        pno = pi + 1

        for d in pg.get_drawings():
            r = d["rect"]
            w, h = r.width, r.height
            fill = d.get("fill")
            color = d.get("color")
            if 13.0 <= w <= 16.0 and 13.0 <= h <= 16.0 and (58 <= r.x0 <= 80 or 310 <= r.x0 <= 335):
                is_selected = bool(
                    fill and len(fill) == 3 and 0.65 <= fill[0] <= 0.82 and 0.65 <= fill[1] <= 0.82
                )
                is_unselected = bool(
                    fill and len(fill) == 3 and fill[0] > 0.95 and fill[1] > 0.95
                    and color and len(color) == 3 and 0.65 <= color[0] <= 0.85
                )
                if is_selected or is_unselected:
                    stream.append({
                        "page": pno,
                        "y": r.y0,
                        "x": r.x0,
                        "ymid": (r.y0 + r.y1) / 2.0,
                        "kind": "control",
                        "selected": is_selected,
                        "is_checkbox": is_selected and color is None,
                    })

        for im in pg.get_images(full=True):
            xref = im[0]
            w_px, h_px = im[2], im[3]
            if w_px < 80 or h_px < 50:
                continue
            raw_b = doc.extract_image(xref)["image"]
            h_sha = hashlib.sha256(raw_b).hexdigest()
            for r in pg.get_image_rects(xref):
                if r.width > 50 and r.height > 40:
                    stream.append({
                        "page": pno,
                        "y": r.y0,
                        "x": r.x0,
                        "kind": "image",
                        "w": w_px,
                        "h": h_px,
                        "figureId": by_sha[h_sha]["figureId"] if h_sha in by_sha else None,
                    })

        tdict = pg.get_text("dict")
        for blk in tdict.get("blocks", []):
            if blk.get("type") != 0:
                continue
            for ln in blk.get("lines", []):
                r = ln["bbox"]
                if r[1] < 25 or r[1] > 760:
                    continue
                txt = "".join(sp.get("text", "") for sp in ln.get("spans", []))
                txt = nfc(txt).replace("\u00a0", " ")
                txt = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", txt).strip()
                if not txt:
                    continue
                if "forms.office.com" in txt.lower() or "20231 - IT3180 - NM CNPM" in txt:
                    continue
                if txt in ("Points: 100/100", "12/29/23, 4:59 PM"):
                    continue
                if re.match(r"^\d+/48$", txt):
                    continue
                stream.append({
                    "page": pno,
                    "y": r[1],
                    "y1": r[3],
                    "x": r[0],
                    "ymid": (r[1] + r[3]) / 2.0,
                    "kind": "text",
                    "text": txt,
                })

    doc.close()
    stream.sort(key=lambda it: (it["page"], it["y"], it["x"]))

    questions_raw: list[dict[str, Any]] = []
    skipped_essays: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    seen_essay = False

    for it in stream:
        if (
            it["kind"] == "text"
            and re.match(r"^(10[1-5])$", it["text"])
            and it["x"] < 96
            and (len(questions_raw) >= 100 or (len(questions_raw) == 99 and cur is not None) or seen_essay)
        ):
            if cur is not None:
                (skipped_essays if cur.get("isEssay") else questions_raw).append(cur)
            seen_essay = True
            cur = {"qNum": int(it["text"]), "page": it["page"], "isEssay": True, "items": []}
            continue

        if seen_essay:
            if cur is not None:
                cur["items"].append(it)
            continue

        if it["kind"] == "text" and it["text"] == "Correct" and 85 <= it["x"] <= 110:
            if cur is not None:
                questions_raw.append(cur)
            cur = {"qNum": None, "page": it["page"], "endPage": it["page"], "isEssay": False, "items": [it]}
            continue

        if cur is not None:
            cur["items"].append(it)
            cur["endPage"] = it["page"]

    if cur is not None:
        (skipped_essays if cur.get("isEssay") else questions_raw).append(cur)

    parsed: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []

    for qr in questions_raw:
        items = qr["items"]
        verdict_ok = False
        pts_ok = False
        qnum = None
        rest: list[dict[str, Any]] = []
        for it in items:
            if it["kind"] == "text" and it["text"] == "Correct" and not verdict_ok:
                verdict_ok = True
                continue
            if it["kind"] == "text" and it["text"] == "1/1 Points" and not pts_ok:
                pts_ok = True
                continue
            if (
                it["kind"] == "text"
                and qnum is None
                and re.match(r"^\d{1,3}$", it["text"])
                and 75 <= it["x"] <= 96
                and not rest
            ):
                qnum = int(it["text"])
                qr["qNum"] = qnum
                continue
            rest.append(it)

        ctrls = [it for it in rest if it["kind"] == "control"]
        texts = [it for it in rest if it["kind"] == "text"]
        raw_images = [it for it in rest if it["kind"] == "image"]
        has_right_ctrl = any(c["x"] > 250 for c in ctrls)
        stem_lines: list[str] = []
        options: list[dict[str, Any]] = []

        if has_right_ctrl:
            min_ctrl_y = min(c["y"] for c in ctrls) - 18.0
            for t in texts:
                if t["page"] == qr["page"] and t["y"] < min_ctrl_y and not re.match(r"^Option \d+$", t["text"]):
                    stem_lines.append(t["text"])
            ctrls.sort(key=lambda c: (c["page"], round(c["y"] / 10.0), c["x"]))
            for c in ctrls:
                label_parts = [
                    t["text"] for t in texts
                    if t["page"] == c["page"]
                    and abs(t["ymid"] - c["ymid"]) < 16.0
                    and c["x"] < t["x"] < c["x"] + 220.0
                ]
                options.append({
                    "text": " ".join(label_parts).strip() or f"Option {len(options)+1}",
                    "selected": c["selected"],
                    "is_checkbox": c["is_checkbox"],
                    "figureId": None,
                })
        else:
            ctrls_sorted = sorted(ctrls, key=lambda c: (c["page"], c["y"]))
            first_c = ctrls_sorted[0]
            t_groups: list[dict[str, Any]] = []
            for t in sorted(texts, key=lambda z: (z["page"], z["y"], z["x"])):
                if (
                    t_groups
                    and t_groups[-1]["page"] == t["page"]
                    and (t["y"] - t_groups[-1]["y1"]) <= 10.0
                    and abs(t["x"] - t_groups[-1]["x0"]) <= 8.0
                ):
                    t_groups[-1]["lines"].append(t["text"])
                    t_groups[-1]["y1"] = max(t_groups[-1]["y1"], t["y1"])
                else:
                    t_groups.append({
                        "page": t["page"],
                        "y0": t["y"],
                        "y1": t["y1"],
                        "x0": t["x"],
                        "lines": [t["text"]],
                    })
            opt_map: dict[int, list[str]] = defaultdict(list)
            for tg in t_groups:
                tg_mid = (tg["y0"] + tg["y1"]) / 2.0
                same_pg_ctrls = [(ci, c) for ci, c in enumerate(ctrls_sorted) if c["page"] == tg["page"]]
                best_ci = None
                best_dist = 1e9
                for ci, c in same_pg_ctrls:
                    if tg["y0"] - 10.0 <= c["ymid"] <= tg["y1"] + 10.0:
                        dist = abs(tg_mid - c["ymid"])
                        if dist < best_dist:
                            best_dist = dist
                            best_ci = ci
                if best_ci is not None and tg["x0"] >= 85.0:
                    opt_map[best_ci].extend(tg["lines"])
                elif (tg["page"], tg["y1"]) < (first_c["page"], first_c["y"] - 10.0) or tg["x0"] < 85.0:
                    stem_lines.extend(tg["lines"])
                elif same_pg_ctrls:
                    ci_near = min(same_pg_ctrls, key=lambda pair: abs(tg_mid - pair[1]["ymid"]))[0]
                    opt_map[ci_near].extend(tg["lines"])
                else:
                    prev_cs = [ci for ci, c in enumerate(ctrls_sorted) if c["page"] < tg["page"]]
                    if prev_cs:
                        opt_map[prev_cs[-1]].extend(tg["lines"])
                    else:
                        stem_lines.extend(tg["lines"])
            for ci, c in enumerate(ctrls_sorted):
                options.append({
                    "text": clean_multiline_text(opt_map.get(ci, [])),
                    "selected": c["selected"],
                    "is_checkbox": c["is_checkbox"],
                    "figureId": None,
                })

        stem = clean_multiline_text(stem_lines)
        selected_indices = [idx for idx, o in enumerate(options) if o["selected"]]
        is_multi = len(selected_indices) > 1 or any(o.get("is_checkbox") for o in options)
        missing_fig_reason = MAT071_MISSING_FIG_QNUMS.get(qnum or -1)
        fig_ids = [im["figureId"] for im in raw_images if im.get("figureId")]

        q_type = "multiple_choice" if is_multi else "single_choice"
        if not is_multi and len(options) == 2:
            tnorms = {norm_key(o["text"]) for o in options}
            if tnorms in ({"đúng", "sai"}, {"true", "false"}):
                q_type = "true_false"

        rec = {
            "materialId": "it3180-mat-071",
            "quiz": "Quiz 20231 MS Forms 100 câu",
            "qNum": qnum,
            "pdfPage": qr["page"],
            "endPage": qr["endPage"],
            "verdictOk": verdict_ok and pts_ok,
            "questionType": q_type,
            "singleAnyOfMulti": False,
            "stem": stem,
            "options": options,
            "isImageOption": False,
            "stemFigureIds": fig_ids,
            "correctIndices": selected_indices,
            "missingFigure": bool(missing_fig_reason),
            "missingFigureReason": missing_fig_reason,
            "isOptionGrid": has_right_ctrl,
            "rawImageCount": len(raw_images),
        }
        parsed.append(rec)

        if missing_fig_reason or qnum is None or len(options) < 2 or not selected_indices:
            issues.append({
                "materialId": "it3180-mat-071",
                "qNum": qnum,
                "page": qr["page"],
                "reason": "missing_figure" if missing_fig_reason else "parse_error",
                "detail": missing_fig_reason or "",
                "stem": stem[:95],
                "selectedTexts": [options[i]["text"][:60] for i in selected_indices],
            })

    skipped_meta = []
    for se in skipped_essays:
        txt_preview = " ".join(it["text"] for it in se["items"][:5] if it["kind"] == "text")[:110]
        skipped_meta.append({
            "materialId": "it3180-mat-071",
            "pdfPage": se["page"],
            "originalQuestionNumber": str(se["qNum"]),
            "kind": "open_ended_essay",
            "reason": "Câu hỏi tự luận mở (nhập đoạn văn / thiết kế test case tự luận) cuối MS Forms 20231 (tr.45–48), loại khỏi ngân hàng MCQ để tránh bóp méo nội dung.",
            "preview": clean_inline_tex_and_ws(txt_preview),
        })

    return parsed, issues, skipped_meta


# ---------------------------------------------------------------------------
# Canonical Chapter / Topic / Lesson Mapping (grounded in chapters.json)
# ---------------------------------------------------------------------------

QUIZ_DEFAULT_TAXONOMY: dict[str, tuple[str, str, list[str], str]] = {
    # Ch.1
    "Quiz 0102": ("it3180-ch-01", "it3180-tp-se-fundamentals", ["it3180-les-01-software-overview"], "Slide C1.2 — Các khái niệm trong Công nghệ phần mềm"),
    "Quiz 0103": ("it3180-ch-01", "it3180-tp-se-fundamentals", ["it3180-les-01-software-overview"], "Slide C1.3 — Vai trò của Công nghệ phần mềm"),
    "Quiz 0104": ("it3180-ch-01", "it3180-tp-se-fundamentals", ["it3180-les-01-software-overview"], "Slide C1.4 — Các vấn đề trong Công nghệ phần mềm"),
    "Quiz Kết thúc chương 1": ("it3180-ch-01", "it3180-tp-software-overview", ["it3180-les-01-software-overview"], "Slide C1.1–C1.4 — Tổng quan Công nghệ phần mềm"),
    # Ch.2
    "Quiz 0201": ("it3180-ch-02", "it3180-tp-software-lifecycle", ["it3180-les-02-lifecycle-process"], "Slide C2.1 — Tổng quan vòng đời phần mềm"),
    "Quiz 0202": ("it3180-ch-02", "it3180-tp-software-lifecycle", ["it3180-les-02-lifecycle-process"], "Slide C2.2 — Tổng quan quy trình phát triển phần mềm"),
    "Quiz 0203": ("it3180-ch-02", "it3180-tp-process-models", ["it3180-les-03-process-models"], "Slide C2.3 — Các mô hình phát triển phần mềm phổ biến"),
    "Quiz 0204": ("it3180-ch-02", "it3180-tp-process-models", ["it3180-les-03-process-models"], "Slide C2.4 — Ứng dụng quy trình phần mềm"),
    "Quiz Kết thúc chương 2": ("it3180-ch-02", "it3180-tp-process-models", ["it3180-les-03-process-models"], "Slide C2.1–C2.4 — Vòng đời & Quy trình phần mềm"),
    # Ch.3
    "Quiz 0301": ("it3180-ch-03", "it3180-tp-agile-principles", ["it3180-les-04-agile-principles"], "Slide C3.1 — Tổng quan về phương pháp Agile"),
    "Quiz 0302": ("it3180-ch-03", "it3180-tp-agile-principles", ["it3180-les-04-agile-principles"], "Slide C3.2 — Các nguyên lý, nguyên tắc cơ bản của Agile"),
    "Quiz 0303": ("it3180-ch-03", "it3180-tp-agile-principles", ["it3180-les-04-agile-principles"], "Slide C3.3 — Ưu - nhược điểm của phương pháp Agile"),
    "Quiz 0304": ("it3180-ch-03", "it3180-tp-scrum-framework", ["it3180-les-05-scrum-process"], "Slide C3.4 — Quy trình Scrum"),
    "Quiz Kết thúc chương 3": ("it3180-ch-03", "it3180-tp-scrum-framework", ["it3180-les-04-agile-principles", "it3180-les-05-scrum-process"], "Slide C3.1–C3.4 — Phương pháp Agile & Scrum"),
    # Ch.4
    "Quiz 0401": ("it3180-ch-04", "it3180-tp-pm-processes", ["it3180-les-06-project-planning"], "Slide C4.1 — Tổng quan quản lý dự án phần mềm"),
    "Quiz 0402": ("it3180-ch-04", "it3180-tp-pm-processes", ["it3180-les-06-project-planning"], "Slide C4.2 — Các quy trình quản lý dự án phần mềm"),
    "Quiz 0403": ("it3180-ch-04", "it3180-tp-project-planning", ["it3180-les-06-project-planning"], "Slide C4.3 — Lập kế hoạch dự án (WBS/Gantt/PERT-CPM)"),
    "Quiz 0404": ("it3180-ch-04", "it3180-tp-risk-management", ["it3180-les-07-risk-management"], "Slide C4.4 — Quản lý rủi ro dự án phần mềm"),
    "Quiz Kết thúc chương 4": ("it3180-ch-04", "it3180-tp-pm-processes", ["it3180-les-06-project-planning", "it3180-les-07-risk-management"], "Slide C4.1–C4.4 — Quản lý dự án phần mềm"),
    # Ch.5
    "Quiz 0501": ("it3180-ch-05", "it3180-tp-scm-concepts", ["it3180-les-08-scm-version-control"], "Slide C5.1 — Khái niệm quản lý cấu hình phần mềm"),
    "Quiz 0502": ("it3180-ch-05", "it3180-tp-scm-concepts", ["it3180-les-08-scm-version-control"], "Slide C5.2 — Quy trình quản lý cấu hình phần mềm"),
    "Quiz 0503": ("it3180-ch-05", "it3180-tp-version-control", ["it3180-les-08-scm-version-control"], "Slide C5.3 — Quản lý phiên bản (Version Control)"),
    "Quiz 0504": ("it3180-ch-05", "it3180-tp-version-control", ["it3180-les-08-scm-version-control"], "Slide C5.4 — Bài tập quản lý cấu hình & phiên bản"),
    "Quiz Kết thúc chương 5": ("it3180-ch-05", "it3180-tp-scm-concepts", ["it3180-les-08-scm-version-control"], "Slide C5.1–C5.4 — Quản lý cấu hình & Git"),
    # Ch.6
    "Quiz 0601": ("it3180-ch-06", "it3180-tp-requirements-basics", ["it3180-les-09-requirements-engineering"], "Slide C6.1 — Yêu cầu phần mềm: Khái niệm & phân loại"),
    "Quiz 0602": ("it3180-ch-06", "it3180-tp-requirements-basics", ["it3180-les-09-requirements-engineering"], "Slide C6.2 — Quy trình phân tích yêu cầu"),
    "Quiz 0603": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-10-use-case-modeling"], "Slide C6.3 — Tổng quan mô hình hóa yêu cầu"),
    "Quiz 0604": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-10-use-case-modeling"], "Slide C6.4 — Công cụ mô hình hóa yêu cầu (P1)"),
    "Quiz 0605": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-10-use-case-modeling"], "Slide C6.5 — Biểu đồ Use Case UML2 (P2)"),
    "Quiz 0606": ("it3180-ch-06", "it3180-tp-activity-dfd-modeling", ["it3180-les-11-req-modeling-tools"], "Slide C6.6 — Activity Diagram & công cụ mô hình hóa (P3)"),
    "Quiz 0607": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-10-use-case-modeling"], "Slide C6.7 — Bài tập mô hình hóa Use Case 1"),
    "Quiz 0608": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-10-use-case-modeling"], "Slide C6.8 — Bài tập mô hình hóa Use Case 2"),
    "Quiz 0609": ("it3180-ch-06", "it3180-tp-activity-dfd-modeling", ["it3180-les-11-req-modeling-tools"], "Slide C6.9 — Bài tập Activity Diagram"),
    "Quiz Kết thúc chương 6": ("it3180-ch-06", "it3180-tp-use-case-modeling", ["it3180-les-09-requirements-engineering", "it3180-les-10-use-case-modeling"], "Slide C6.1–C6.9 — Kỹ nghệ yêu cầu & UML2"),
    # Ch.7
    "Quiz 0701": ("it3180-ch-07", "it3180-tp-design-concepts", ["it3180-les-12-design-architecture"], "Slide C7.1 — Tổng quan thiết kế phần mềm"),
    "Quiz 0702": ("it3180-ch-07", "it3180-tp-design-concepts", ["it3180-les-12-design-architecture"], "Slide C7.2 — Các khái niệm thiết kế (Cohesion/Coupling)"),
    "Quiz 0703": ("it3180-ch-07", "it3180-tp-architecture-design", ["it3180-les-12-design-architecture"], "Slide C7.3 — Thiết kế kiến trúc & chi tiết"),
    "Quiz 0704": ("it3180-ch-07", "it3180-tp-architecture-design", ["it3180-les-12-design-architecture"], "Slide C7.4 — Bài tập thiết kế phần mềm"),
    "Quiz 0705": ("it3180-ch-07", "it3180-tp-ui-design", ["it3180-les-13-ui-design"], "Slide C7.5 — Quy trình thiết kế giao diện người dùng"),
    "Quiz 0706": ("it3180-ch-07", "it3180-tp-ui-design", ["it3180-les-13-ui-design"], "Slide C7.6 — Xác định bối cảnh & yêu cầu sử dụng"),
    "Quiz 0707": ("it3180-ch-07", "it3180-tp-ui-design", ["it3180-les-13-ui-design"], "Slide C7.7 — Thiết kế nội dung & kết xuất"),
    "Quiz 0708": ("it3180-ch-07", "it3180-tp-ui-design", ["it3180-les-13-ui-design"], "Slide C7.8 — Thiết kế điều hướng & hỗ trợ tương tác"),
    "Quiz Kết thúc chương 7": ("it3180-ch-07", "it3180-tp-design-concepts", ["it3180-les-12-design-architecture", "it3180-les-13-ui-design"], "Slide C7.1–C7.8 — Thiết kế phần mềm & UI"),
    # Ch.8
    "Quiz 0801": ("it3180-ch-08", "it3180-tp-construction-style", ["it3180-les-14-construction-refactoring"], "Slide C8.1 — Các khái niệm xây dựng phần mềm"),
    "Quiz 0802": ("it3180-ch-08", "it3180-tp-construction-style", ["it3180-les-14-construction-refactoring"], "Slide C8.2 — Phong cách lập trình"),
    "Quiz 0803": ("it3180-ch-08", "it3180-tp-refactoring", ["it3180-les-14-construction-refactoring"], "Slide C8.3 — Tái cấu trúc mã nguồn (Refactoring)"),
    "Quiz 0804": ("it3180-ch-08", "it3180-tp-refactoring", ["it3180-les-14-construction-refactoring"], "Slide C8.4 — Bài tập xây dựng phần mềm"),
    "Quiz Kết thúc chương 8": ("it3180-ch-08", "it3180-tp-construction-style", ["it3180-les-14-construction-refactoring"], "Slide C8.1–C8.4 — Xây dựng & Refactoring"),
    # Ch.9
    "Quiz 0901": ("it3180-ch-09", "it3180-tp-sqa-concepts", ["it3180-les-15-testing-whitebox-sqa"], "Slide C9.1 — Khái niệm cơ bản về SQA & kiểm thử"),
    "Quiz 0902": ("it3180-ch-09", "it3180-tp-whitebox-testing", ["it3180-les-15-testing-whitebox-sqa"], "Slide C9.2 — Kiểm thử hộp trắng (P1)"),
    "Quiz 0903": ("it3180-ch-09", "it3180-tp-whitebox-testing", ["it3180-les-15-testing-whitebox-sqa"], "Slide C9.3 — Kiểm thử hộp trắng (P2)"),
    "Quiz 0904": ("it3180-ch-09", "it3180-tp-whitebox-testing", ["it3180-les-15-testing-whitebox-sqa"], "Slide C9.4 — Bài tập kiểm thử hộp trắng (CFG)"),
    "Quiz 0905": ("it3180-ch-09", "it3180-tp-blackbox-testing", ["it3180-les-16-blackbox-maintenance"], "Slide C9.5 — Kiểm thử hộp đen (EP/BVA)"),
    "Quiz 0906": ("it3180-ch-09", "it3180-tp-blackbox-testing", ["it3180-les-16-blackbox-maintenance"], "Slide C9.6 — Bài tập kiểm thử hộp đen"),
    "Quiz 0907": ("it3180-ch-09", "it3180-tp-sqa-concepts", ["it3180-les-15-testing-whitebox-sqa"], "Slide C9.7 — Quy trình đảm bảo chất lượng phần mềm"),
    "Quiz 0908": ("it3180-ch-09", "it3180-tp-maintenance", ["it3180-les-16-blackbox-maintenance"], "Slide C9.8 — Bảo trì phần mềm"),
    "Quiz Kết thúc chương 9": ("it3180-ch-09", "it3180-tp-sqa-concepts", ["it3180-les-15-testing-whitebox-sqa", "it3180-les-16-blackbox-maintenance"], "Slide C9.1–C9.8 — SQA, Kiểm thử & Bảo trì"),
    # Project/Practice Quizzes Pr01..Pr12
    "Quiz Pr01": ("it3180-ch-02", "it3180-tp-software-lifecycle", ["it3180-les-02-lifecycle-process"], "Slide Pr01 — Tài liệu trong quy trình phần mềm (C2)"),
    "Quiz Pr02": ("it3180-ch-03", "it3180-tp-scrum-framework", ["it3180-les-05-scrum-process"], "Slide Pr02 — Bảng quản lý Agile / Scrum (C3)"),
    "Quiz Pr03": ("it3180-ch-04", "it3180-tp-project-planning", ["it3180-les-06-project-planning", "it3180-les-07-risk-management"], "Thực hành Pr03 — Lập kế hoạch WBS & Quản lý rủi ro (C4)"),
    "Quiz Pr04": ("it3180-ch-05", "it3180-tp-version-control", ["it3180-les-08-scm-version-control"], "Thực hành Pr04 — Quản lý phiên bản với Git (C5)"),
    "Quiz Pr05": ("it3180-ch-06", "it3180-tp-requirements-basics", ["it3180-les-09-requirements-engineering"], "Slide Pr05 — Kỹ nghệ yêu cầu P1 (C6)"),
    "Quiz Pr06": ("it3180-ch-06", "it3180-tp-activity-dfd-modeling", ["it3180-les-10-use-case-modeling", "it3180-les-11-req-modeling-tools"], "Slide Pr06 — Kỹ nghệ yêu cầu P2 (C6)"),
    "Quiz Pr07": ("it3180-ch-07", "it3180-tp-architecture-design", ["it3180-les-12-design-architecture"], "Slide Pr07 — Thiết kế kiến trúc & chi tiết (C7)"),
    "Quiz Pr08": ("it3180-ch-07", "it3180-tp-ui-design", ["it3180-les-13-ui-design"], "Slide Pr08 — Tạo mẫu thử giao diện (C7)"),
    "Quiz Pr09": ("it3180-ch-08", "it3180-tp-construction-style", ["it3180-les-14-construction-refactoring"], "Slide Pr09 — Biểu đồ lớp chi tiết & Xây dựng (C8)"),
    "Quiz Pr10": ("it3180-ch-08", "it3180-tp-construction-style", ["it3180-les-14-construction-refactoring"], "Slide Pr10 — Quy ước mã nguồn & Phong cách lập trình (C8)"),
    "Quiz Pr11": ("it3180-ch-09", "it3180-tp-whitebox-testing", ["it3180-les-15-testing-whitebox-sqa"], "Slide Pr11 — Kiểm thử phần mềm P1 (C9)"),
    "Quiz Pr12": ("it3180-ch-09", "it3180-tp-blackbox-testing", ["it3180-les-16-blackbox-maintenance"], "Slide Pr12 — Kiểm thử phần mềm P2 (C9)"),
}

# ---------------------------------------------------------------------------
# Fine-Grained SE Concept Knowledge Base (grounded in HUST BDP C1–C9 slides)
# Each rule: (regex, ch, tp, lessons, tag, topic_label, principle, hint1, hint2, pitfall, takeaway)
# ---------------------------------------------------------------------------

CONCEPT_KB: list[dict[str, Any]] = [
    # --- Ch.9: Maintenance & Testing ---
    {
        "rx": r"bảo trì|maintenance|corrective|adaptive|perfective|preventive|tiến hóa phần mềm|lỗi sau khi bàn giao",
        "ch": "it3180-ch-09", "tp": "it3180-tp-maintenance", "les": ["it3180-les-16-blackbox-maintenance"],
        "tag": "maintenance", "label": "Bảo trì & Tiến hóa phần mềm (C9.8)",
        "principle": "Bốn loại bảo trì chuẩn gồm: Sửa lỗi (Corrective — khắc phục lỗi phát hiện sau bàn giao), Thích nghi (Adaptive — điều chỉnh khi môi trường/HĐH/phần cứng thay đổi), Hoàn chỉnh (Perfective — cải thiện hiệu năng, khả năng dùng, bổ sung tính năng), và Phòng ngừa (Preventive — tái cấu trúc để ngăn lỗi tương lai và giảm chi phí bảo trì).",
        "hint1": "Nhớ lại phân loại 4 dạng bảo trì phần mềm trong Chương 9 (Corrective, Adaptive, Perfective, Preventive).",
        "hint2": "Phân biệt rõ mục đích hành động: vá lỗi, thích ứng môi trường mới, tối ưu/nâng cấp tính năng, hay cải thiện khả năng bảo trì về lâu dài.",
        "pitfall": "Dễ nhầm giữa bảo trì hoàn chỉnh (Perfective — làm phần mềm tốt hơn/nhanh hơn/thêm yêu cầu mới) với bảo trì phòng ngừa (Preventive — giảm suy thoái cấu trúc cho tương lai) và thích nghi (Adaptive — theo thay đổi môi trường).",
        "takeaway": "Chi phí bảo trì thường chiếm tỷ trọng lớn nhất (60–80%) tổng vòng đời phần mềm; gọi đúng loại bảo trì dựa trên nguyên nhân kích hoạt thay đổi.",
    },
    {
        "rx": r"hộp trắng|white.?box|luồng điều khiển|cfg|cyclomatic|mccabe|bao phủ lệnh|bao phủ nhánh|bao phủ đường|điều kiện nhánh|đồ thị luồng|return true|node \d",
        "ch": "it3180-ch-09", "tp": "it3180-tp-whitebox-testing", "les": ["it3180-les-15-testing-whitebox-sqa"],
        "tag": "whitebox-testing", "label": "Kiểm thử hộp trắng & Đồ thị luồng điều khiển CFG (C9.2–C9.4)",
        "principle": "Kiểm thử hộp trắng (white-box) dựa trên cấu trúc mã nguồn bên trong thông qua đồ thị luồng điều khiển (CFG). Độ phức tạp Cyclomatic $V(G) = E - N + 2 = P + 1$ xác định số đường đi cơ sở độc lập tối thiểu. Quan hệ bao phủ: bao phủ đường đi $\\supseteq$ bao phủ nhánh/quyết định $\\supseteq$ bao phủ câu lệnh.",
        "hint1": "Đặt câu hỏi vào nhóm kỹ thuật kiểm thử hộp trắng (phân tích mã nguồn, CFG, độ phức tạp McCabe và mức độ bao phủ).",
        "hint2": "Truy vết cẩn thận giá trị biến qua từng nút điều kiện (nhánh Đúng/Sai) và đối chiếu thứ bậc bao phủ lệnh < nhánh < đường đi.",
        "pitfall": "Đạt 100% bao phủ câu lệnh chưa đảm bảo 100% bao phủ nhánh (ví dụ thiếu nhánh `else` ẩn); khi tính điều kiện kép cần kiểm tra cả hai vế.",
        "takeaway": "Với mỗi ca kiểm thử dạng `<đầu vào, kỳ vọng>`, thay trực tiếp giá trị vào biểu thức rẽ nhánh để xác định chính xác đường đi qua các nút CFG.",
    },
    {
        "rx": r"hộp đen|black.?box|phân hoạch tương đương|lớp tương đương|miền tương đương|giá trị biên|boundary|bva|equivalence|bảng quyết định|decision table|đặc tả yêu cầu.*ca kiểm thử",
        "ch": "it3180-ch-09", "tp": "it3180-tp-blackbox-testing", "les": ["it3180-les-16-blackbox-maintenance"],
        "tag": "blackbox-testing", "label": "Kiểm thử hộp đen — EP, BVA & Bảng quyết định (C9.5–C9.6)",
        "principle": "Kiểm thử hộp đen (black-box) thiết kế ca kiểm thử hoàn toàn từ đặc tả đầu vào/đầu ra mà không cần đọc mã nguồn. Phân hoạch tương đương (EP) chia miền nhập thành các lớp hợp lệ và không hợp lệ; phân tích giá trị biên (BVA) tập trung tại `min-1, min, min+1, nom, max-1, max, max+1` vì lỗi hay xuất hiện ở ranh giới.",
        "hint1": "Đây là câu hỏi thuộc nhóm kiểm thử hộp đen (xây dựng test case từ đặc tả hành vi bên ngoài).",
        "hint2": "Kiểm tra đồng thời cả lớp tương đương hợp lệ, lớp không hợp lệ và các đường biên chính xác (`>=`, `<=`, `>`, `<`).",
        "pitfall": "Quên kiểm tra trường hợp không hợp lệ (invalid partition) hoặc nhầm dấu `>` với `>=` tại giá trị biên.",
        "takeaway": "Kết hợp Phân hoạch tương đương (giảm số test dư thừa) với Giá trị biên (bắt lỗi off-by-one tại ranh giới miền).",
    },
    {
        "rx": r"kiểm thử chấp nhận|acceptance|alpha|beta|hồi quy|regression|tích hợp|integration|đơn vị|unit test|hệ thống|system test|stub|driver|top.?down|bottom.?up",
        "ch": "it3180-ch-09", "tp": "it3180-tp-sqa-concepts", "les": ["it3180-les-15-testing-whitebox-sqa"],
        "tag": "testing-levels", "label": "Các mức độ kiểm thử & Chiến lược tích hợp (C9.1 & C9.7)",
        "principle": "Chuỗi 4 mức kiểm thử: Đơn vị (Unit — lập trình viên, hàm/lớp độc lập) → Tích hợp (Integration — giao diện giữa các module; top-down dùng **stub**, bottom-up dùng **driver**) → Hệ thống (System — toàn hệ thống theo SRS) → Chấp nhận (Acceptance — khách hàng/người dùng cuối: Alpha nội bộ, Beta thực tế). Kiểm thử hồi quy (Regression) chạy lại sau khi sửa đổi để đảm bảo không phát sinh lỗi mới.",
        "hint1": "Xác định câu hỏi đang đề cập tới mức độ kiểm thử nào trong 4 mức Unit → Integration → System → Acceptance (hoặc Regression).",
        "hint2": "Gắn mỗi mức kiểm thử với đối tượng thực hiện (dev, tester, khách hàng) và mục tiêu chính (logic hàm, giao diện module, toàn hệ thống, sự hài lòng nghiệp vụ).",
        "pitfall": "Hay nhầm **Stub** (mô phỏng module cấp dưới trong top-down) với **Driver** (gọi module cấp dưới trong bottom-up), và nhầm Alpha (môi trường phát triển) với Beta (môi trường khách hàng).",
        "takeaway": "Kiểm thử tích hợp kiểm tra giao diện liên module; kiểm thử chấp nhận xác nhận hệ thống đáp ứng nhu cầu sử dụng thực tế của khách hàng.",
    },
    {
        "rx": r"kiểm thử|kiểm nghiệm|sqa|đảm bảo chất lượng|verification|validation|xác minh|xác nhận|error|fault|failure|khiếm khuyết|defect|bug|bộ dữ liệu kiểm thử|all passed|không có lỗi|chất lượng phần mềm|iso 9126|mccall|cmmi",
        "ch": "it3180-ch-09", "tp": "it3180-tp-sqa-concepts", "les": ["it3180-les-15-testing-whitebox-sqa"],
        "tag": "sqa-testing", "label": "Đảm bảo chất lượng (SQA) & Nguyên lý kiểm thử (C9.1 & C9.7)",
        "principle": "Theo nguyên lý Dijkstra, kiểm thử chỉ có thể chứng minh sự **tồn tại của lỗi**, không thể khẳng định phần mềm hoàn toàn không còn lỗi. Phân biệt **Verification** (*xây dựng sản phẩm đúng cách* — so với đặc tả) và **Validation** (*xây dựng đúng sản phẩm* — đáp ứng nhu cầu người dùng). Chuỗi nhân quả: `Error` (sai sót con người) → `Fault/Defect` (lỗi trong mã/tài liệu) → `Failure` (hỏng hóc khi chạy).",
        "hint1": "Ôn lại các nguyên lý cốt lõi của SQA và kiểm thử phần mềm ở Chương 9 (V&V, Error/Fault/Failure, mục tiêu bộ test).",
        "hint2": "Lưu ý: một bộ kiểm thử tốt có khả năng phát hiện lỗi cao, không dư thừa; mọi test đều pass chỉ có nghĩa là *chưa phát hiện lỗi* với bộ test đó.",
        "pitfall": "Mắc bẫy khẳng định 'kiểm thử chứng minh phần mềm không có lỗi' hoặc đảo ngược Verification với Validation.",
        "takeaway": "All-passed chỉ cho biết bộ test T không tìm thấy lỗi trên P, không bao giờ đồng nghĩa P sạch lỗi tuyệt đối.",
    },
    # --- Ch.8: Construction & Refactoring ---
    {
        "rx": r"tái cấu trúc|refactor|bốc mùi|code smell|shotgun surgery|data clump|long method|feature envy|divergent change|duplicate|nợ kỹ thuật|technical debt|extract method|làm sạch mã",
        "ch": "it3180-ch-08", "tp": "it3180-tp-refactoring", "les": ["it3180-les-14-construction-refactoring"],
        "tag": "refactoring", "label": "Tái cấu trúc mã nguồn (Refactoring) & Code Smells (C8.3)",
        "principle": "Refactoring là cải thiện cấu trúc bên trong mã nguồn (dễ đọc, dễ bảo trì, giảm lặp/phức tạp) **mà không thay đổi hành vi quan sát được bên ngoài** và **không thêm chức năng mới**. Cần có bộ test tự động trước khi refactor và mọi test đều phải pass sau khi refactor.",
        "hint1": "Nhớ định nghĩa, điều kiện tiên quyết và các dấu hiệu 'mã bốc mùi' (code smells) trong bài Refactoring (C8.3).",
        "hint2": "Kiểm tra hai bất biến vàng của refactoring: giữ nguyên hành vi bên ngoài và dựa vào test suite để xác nhận an toàn.",
        "pitfall": "Nhầm *Shotgun Surgery* (1 thay đổi phải sửa nhiều lớp) với *Divergent Change* (1 lớp phải sửa vì nhiều lý do khác nhau); hoặc nhầm refactoring với thêm tính năng/tối ưu thuật toán thay đổi hành vi.",
        "takeaway": "Refactor luôn đi kèm test case: chuẩn bị test trước, sửa nhỏ từng bước, không thêm tính năng mới, pass toàn bộ test sau khi sửa.",
    },
    {
        "rx": r"xét duyệt mã|code review|inspection|walkthrough|rà soát mã|duyệt mã",
        "ch": "it3180-ch-08", "tp": "it3180-tp-refactoring", "les": ["it3180-les-14-construction-refactoring"],
        "tag": "code-review", "label": "Rà soát mã nguồn — Code Review, Inspection & Walkthrough (C8.3)",
        "principle": "Rà soát mã nguồn (kiểm thử tĩnh) giúp phát hiện lỗi sớm, nâng cao chất lượng thiết kế/mã, đảm bảo tuân thủ coding convention và chia sẻ tri thức trong nhóm. **Inspection** có hình thức chặt chẽ (checklist chuẩn bị trước, người dẫn dắt không phải tác giả), còn **Walkthrough** nhẹ nhàng hơn (tác giả chủ trì, chi phí thấp).",
        "hint1": "Phân biệt mục tiêu và quy trình của rà soát mã nguồn (Code Review, Inspection, Walkthrough) ở cuối bài C8.3.",
        "hint2": "Chú ý vai trò người chủ trì và mức độ chuẩn bị checklist giữa Inspection (chính thức) và Walkthrough (phi chính thức).",
        "pitfall": "Xem code review là cơ hội phê bình cá nhân hay chỉ nhằm sửa lỗi chính tả, thay vì phát hiện lỗi logic và chia sẻ hiểu biết nhóm.",
        "takeaway": "Code review tìm lỗi sớm với chi phí thấp hơn nhiều so với chạy test sau khi tích hợp.",
    },
    {
        "rx": r"phong cách lập trình|coding convention|quy ước viết mã|tên biến|tên lớp|tên hàm|camel.?case|pascal|chú thích|comment|tài liệu.*mã nguồn|xây dựng phần mềm|software construction|defensive|lập trình phòng thủ|javadoc|magic number|thụt lề|biểu đồ lớp chi tiết|chữ ký.*phương thức",
        "ch": "it3180-ch-08", "tp": "it3180-tp-construction-style", "les": ["it3180-les-14-construction-refactoring"],
        "tag": "coding-style", "label": "Xây dựng phần mềm & Phong cách lập trình (C8.1–C8.2, Pr09–Pr10)",
        "principle": "Giai đoạn xây dựng phần mềm (Construction) biến thiết kế thành mã nguồn chạy được qua các bước lặp (phân tích, thiết kế, thẩm định, cài đặt, kiểm thử, lập tài liệu). Tuân thủ quy ước đặt tên (Java: lớp `PascalCase`, biến/phương thức `camelCase`, hằng `UPPER_SNAKE_CASE`), chú thích rõ ràng (`tại sao`, không lặp lại `cái gì`) và tách biệt xử lý nghiệp vụ khỏi giao diện giúp mã dễ đọc, dễ bảo trì.",
        "hint1": "Liên hệ tới Chương 8 (Xây dựng phần mềm, Java coding conventions, tài liệu mã nguồn & phong cách lập trình).",
        "hint2": "Tập trung vào các yếu tố giúp mã dễ đọc, dễ kiểm chứng theo đặc tả và dễ bảo trì cho người khác trong nhóm.",
        "pitfall": "Viết mã xử lý nghiệp vụ trực tiếp trong tầng giao diện (UI) hoặc lạm dụng chú thích thừa cho các câu lệnh hiển nhiên.",
        "takeaway": "Mã nguồn được đọc nhiều hơn viết — quy ước nhất quán và tài liệu hóa đầu module giúp kiểm chứng và bảo trì nhanh gấp nhiều lần.",
    },
    # --- Ch.7: Software Design & UI ---
    {
        "rx": r"giao diện|ui\b|usability|mẫu thử giao diện|wireframe|mockup|điều hướng|navigation|thân thiện|nhất quán|tải bộ nhớ|giảm tải|trung tâm.*người dùng|bối cảnh sử dụng|kết xuất|gestalt|tương tác|hướng dẫn.*phong cách|màn hình|phản hồi.*người dùng|thông báo lỗi|shneiderman|nielsen|luồng duyệt tin",
        "ch": "it3180-ch-07", "tp": "it3180-tp-ui-design", "les": ["it3180-les-13-ui-design"],
        "tag": "ui-design", "label": "Thiết kế giao diện người dùng (UI) & Trải nghiệm tương tác (C7.5–C7.8, Pr08)",
        "principle": "Quy trình thiết kế UI lặp gồm: phân tích người dùng/bối cảnh → tạo mẫu thử (prototyping) → đánh giá giao diện với người dùng (không gồm lập trình giao diện thuần túy). Nguyên tắc vàng: đặt người dùng làm trung tâm, nhất quán (style guide), giảm tải trí nhớ ngắn hạn, phản hồi kịp thời, hỗ trợ ngữ cảnh và cho phép hoàn tác/phục hồi lỗi dễ dàng.",
        "hint1": "Đặt câu hỏi trong phần Thiết kế giao diện người dùng (C7.5–C7.8) và hướng dẫn tạo mẫu thử (Pr08).",
        "hint2": "Đối chiếu 3 nguyên tắc nền tảng: người dùng làm trung tâm/kiểm soát, nhất quán (consistency) và giảm tải trí nhớ; luôn lấy phản hồi người dùng khi chọn/chỉnh mẫu thử.",
        "pitfall": "Nghĩ rằng UI tốt là có thật nhiều hiệu ứng/kiểu tương tác khác nhau (thực tế dễ phá vỡ tính nhất quán và tăng tải nhận thức) hoặc tự ý chốt mẫu thử không hỏi người dùng.",
        "takeaway": "Giao diện tốt phải rõ ràng, nhất quán, phản hồi phù hợp ngữ cảnh và được kiểm chứng trực tiếp với người dùng mục tiêu.",
    },
    {
        "rx": r"gắn kết|cohesion|cohension|liên kết|coupling|kết dính|mô.?đun|module|trừu tượng|abstraction|che giấu thông tin|information hiding|đóng gói|encapsulation|tính độc lập|fragility|rigidity|phân rã",
        "ch": "it3180-ch-07", "tp": "it3180-tp-design-concepts", "les": ["it3180-les-12-design-architecture"],
        "tag": "cohesion-coupling", "label": "Nguyên lý thiết kế: Cohesion, Coupling & Modularity (C7.2)",
        "principle": "Thiết kế hướng module tốt hướng tới **High Cohesion** (gắn kết nội bộ cao — các thành phần trong một module cùng phục vụ một nhiệm vụ rõ ràng; cao nhất là *Functional*, thấp nhất là *Coincidental*) và **Low Coupling** (liên kết/phụ thuộc giữa các module thấp; thấp nhất là *Data*, cao/xấu nhất là *Content*), kết hợp che giấu thông tin (Information Hiding).",
        "hint1": "Phân biệt hai thước đo chất lượng module quan trọng nhất của Chương 7: Cohesion (bên trong 1 module) và Coupling (giữa các module).",
        "hint2": "Ghi nhớ khẩu quyết kinh điển: **Gắn kết cao (High Cohesion) – Liên kết thấp (Low Coupling)**.",
        "pitfall": "Đảo ngược mục tiêu (nhầm muốn Coupling cao hoặc Cohesion thấp) hoặc nhầm phạm vi đo giữa bên trong module và liên module.",
        "takeaway": "High Cohesion + Low Coupling giúp thay đổi cục bộ ít lan truyền lỗi, dễ tái sử dụng và dễ kiểm thử đơn vị.",
    },
    {
        "rx": r"kiến trúc|architecture|mvc|layered|phân tầng|client.?server|pipe.?and.?filter|ống.*lọc|repository|kho dữ liệu|microservice|peer.?to.?peer|event.?driven|broker|mẫu thiết kế|design pattern|composite|singleton|observer|factory|thiết kế chi tiết|thiết kế phần mềm|thiết kế hệ thống|thiết kế dữ liệu|thiết kế thành phần",
        "ch": "it3180-ch-07", "tp": "it3180-tp-architecture-design", "les": ["it3180-les-12-design-architecture"],
        "tag": "architecture-design", "label": "Thiết kế phần mềm, Kiến trúc & Thiết kế chi tiết (C7.1, C7.3–C7.4)",
        "principle": "Thiết kế phần mềm chuyển hóa đặc tả *Cái gì (What)* thành giải pháp *Như thế nào (How)* gồm kiến trúc, dữ liệu, giao diện và thành phần chi tiết. Các kiểu kiến trúc phổ biến: Layered (phân tầng), MVC (Model–View–Controller), Client–Server, Repository (kho dữ liệu trung tâm), Pipe-and-Filter (xử lý luồng tuần tự). Thiết kế tốt đánh giá qua chất lượng kiến trúc, khả năng bảo trì, mở rộng và truy vết được về yêu cầu.",
        "hint1": "Liên hệ Chương 7 (Tổng quan thiết kế, các phong cách kiến trúc và thiết kế chi tiết).",
        "hint2": "Phân biệt rõ vai trò từng kiểu kiến trúc (phân tầng, MVC, kho dữ liệu, đường ống-bộ lọc, client-server) và ranh giới giữa phân tích (*What*) với thiết kế (*How*).",
        "pitfall": "Nhầm mục tiêu của giai đoạn phân tích yêu cầu với thiết kế kiến trúc, hoặc nhầm luồng dữ liệu Pipe-and-Filter với kiến trúc kho chung Repository.",
        "takeaway": "Thiết kế kiến trúc quyết định cấu trúc vĩ mô và các thuộc tính phi chức năng (hiệu năng, bảo mật, khả năng mở rộng) của toàn hệ thống.",
    },
    # --- Ch.6: Requirements Engineering & UML Modeling ---
    {
        "rx": r"use.?case|ca sử dụng|tác nhân|actor|include|extend|bao gồm|mở rộng|tổng quát h[oó]a|generalization|định lượng|cardinalit|kế thừa.*quan hệ|hậu duệ|đặt hẹn|nấu bữa tối|phỏng vấn.*sinh viên|luồng sự kiện",
        "ch": "it3180-ch-06", "tp": "it3180-tp-use-case-modeling", "les": ["it3180-les-10-use-case-modeling"],
        "tag": "use-case", "label": "Mô hình hóa ca sử dụng — UML2 Use Case Diagram (C6.4–C6.8)",
        "principle": "Trong UML 2.0 Use Case: **Actor** là *vai trò* (người/thiết bị/hệ thống ngoài) đặt tên bằng danh từ; **Use Case** là đơn vị chức năng mang lại giá trị cho actor, đặt tên bằng *cụm động từ*. Quan hệ: `«include»` (mũi tên nét đứt từ base → included, bắt buộc gọi), `«extend»` (nét đứt từ extension → base, tùy chọn theo điều kiện), `Generalization` (mũi tên tam giác rỗng từ con → cha, kế thừa toàn bộ quan hệ và hành vi). Association actor–UC là nét liền.",
        "hint1": "Nhớ lại ký pháp và chiều mũi tên trong biểu đồ Use Case UML 2.0 (Slide C6.4–C6.5).",
        "hint2": "Chú ý sự khác biệt giữa nét liền (Association), nét đứt `«include»` (bắt buộc: base → included), nét đứt `«extend»` (tùy chọn: ext → base) và tam giác rỗng (kế thừa: con → cha).",
        "pitfall": "Ngược chiều mũi tên `«extend»` so với `«include»`, đặt tên Use Case bằng danh từ thay vì cụm động từ, hoặc nhầm một người cụ thể với nhiều vai trò (Actor).",
        "takeaway": "Luôn đọc đúng chiều mũi tên: `base --«include»--> included` (bắt buộc), `extension --«extend»--> base` (tùy chọn), `child ──▷ parent` (kế thừa).",
    },
    {
        "rx": r"hoạt động|activity diagram|nút quyết định|decision node|merge|fork|join|swimlane|làn bơi|nút bắt đầu|nút kết thúc|dfd|luồng dữ liệu|data flow|er diagram|thực thể.*quan hệ|erd|trạng thái|state.?machine|state diagram|trình tự|sequence|lifeline|dòng đời|giao tiếp|communication|cộng tác|collaboration|biểu đồ gói|package|triển khai|deployment|thành phần|component|object diagram",
        "ch": "it3180-ch-06", "tp": "it3180-tp-activity-dfd-modeling", "les": ["it3180-les-11-req-modeling-tools"],
        "tag": "uml-modeling", "label": "Biểu đồ Activity, DFD, ERD & các biểu đồ UML (C6.3, C6.6, C6.9)",
        "principle": "Các biểu đồ mô hình hóa chính: **Activity** (luồng hoạt động/nghiệp vụ; có thể nhiều nút kết thúc luồng/hoạt động; decision/merge hình thoi; fork/join thanh đậm cho song song), **State Machine** (vòng đời trạng thái của 1 đối tượng), **Sequence** (tương tác nhấn mạnh thứ tự thời gian, có lifeline), **Communication** (tương tác nhấn mạnh liên kết giữa đối tượng), **DFD** (luồng biến đổi dữ liệu mức logic — hình tròn/chữ nhật bo góc là tiến trình), **ERD** (quan hệ giữa thực thể dữ liệu), **Deployment** (ánh xạ phần mềm lên nút phần cứng), **Package** (nhóm phần tử có thể tái sử dụng).",
        "hint1": "Phân loại biểu đồ đang hỏi: biểu đồ cấu trúc tĩnh (Class, Object, Package, Component, Deployment) hay hành vi động (Use Case, Activity, State, Sequence, Communication) hay DFD/ERD.",
        "hint2": "Gắn mỗi biểu đồ với mục đích đặc trưng: luồng xử lý, vòng đời trạng thái, trình tự thời gian, liên kết đối tượng, biến đổi dữ liệu hay triển khai vật lý.",
        "pitfall": "Nhầm Sequence (trình tự thời gian rõ) với Communication (tổ chức cộng tác), nhầm Activity (1 đầu vào, có thể nhiều nút kết thúc) với State Machine, hoặc nhầm DFD (dữ liệu/chức năng) với Flowchart (luồng điều khiển).",
        "takeaway": "Chọn đúng loại biểu đồ theo câu hỏi cần trả lời: Ai dùng gì (Use Case), Luồng bước (Activity), Trạng thái (State), Thời gian (Sequence), Dữ liệu (ERD/DFD), Phần cứng (Deployment).",
    },
    {
        "rx": r"biểu đồ class|biểu đồ lớp|sơ đồ lớp|class diagram|aggregation|kết tập|composition|hợp thành|thành phần|association|realization|dependency|multiplicity|bội số",
        "ch": "it3180-ch-06", "tp": "it3180-tp-activity-dfd-modeling", "les": ["it3180-les-11-req-modeling-tools"],
        "tag": "class-diagram", "label": "Biểu đồ lớp UML & Quan hệ giữa các lớp (C6 & C7)",
        "principle": "Trong Class Diagram: **Association** là liên kết tổng quát; **Aggregation** (hình thoi rỗng ◇ — *has-a* lỏng) là trường hợp đặc biệt của association, xóa đối tượng chứa *không* tự xóa đối tượng thành phần; **Composition** (hình thoi đặc ◆ — *part-of* chặt) gắn chặt vòng đời, xóa toàn thể sẽ xóa bộ phận và tạo cấu trúc cây sở hữu duy nhất; **Generalization** là kế thừa; **Realization** là hiện thực hóa interface.",
        "hint1": "Phân biệt 5 quan hệ cơ bản trong biểu đồ lớp: Dependency, Association, Aggregation (◇), Composition (◆), Generalization (▷) và Realization.",
        "hint2": "Kiểm tra sự phụ thuộc vòng đời (lifecycle) khi xóa thể hiện của lớp chứa (`whole`) đối với lớp thành phần (`part`).",
        "pitfall": "Nhầm đầu đặt hình thoi (luôn đặt phía lớp **toàn thể / whole**, không phải lớp thành phần) và nhầm vòng đời giữa Aggregation (độc lập) với Composition (phụ thuộc chặt).",
        "takeaway": "Aggregation (◇) là dạng đặc biệt của Association với vòng đời độc lập; Composition (◆) ràng buộc sở hữu chặt và xóa dây chuyền.",
    },
    {
        "rx": r"yêu cầu chức năng|phi chức năng|functional|non.?functional|srs|đặc tả yêu cầu|kỹ nghệ yêu cầu|thu thập yêu cầu|elicitation|khả thi|feasibility|phân tích yêu cầu|thẩm định yêu cầu|bên liên quan|stakeholder|phỏng vấn|bảng hỏi|mô hình h[oó]a nghiệp vụ|phát biểu.*yêu cầu|truy vết yêu cầu|requirements",
        "ch": "it3180-ch-06", "tp": "it3180-tp-requirements-basics", "les": ["it3180-les-09-requirements-engineering"],
        "tag": "requirements", "label": "Kỹ nghệ yêu cầu phần mềm — FR/NFR & Quy trình RE (C6.1–C6.2)",
        "principle": "Yêu cầu phần mềm chia thành **Yêu cầu chức năng (FR)** — hệ thống phải làm gì/dịch vụ cung cấp, và **Yêu cầu phi chức năng (NFR)** — ràng buộc chất lượng/hiệu năng/bảo mật/khả chuyển/bảo trì/kiểm thử được/khả dụng. Quy trình RE gồm: nghiên cứu khả thi, thu thập (elicitation), phân tích & thương lượng, đặc tả (SRS), thẩm định (validation) và quản lý thay đổi yêu cầu. Yêu cầu tốt phải rõ ràng, đo lường được, nhất quán, kiểm chứng được — và trong thực tế luôn dễ thay đổi, khó phát hiện đầy đủ ngay từ đầu.",
        "hint1": "Nhớ lại kiến thức Kỹ nghệ yêu cầu Chương 6: phân biệt FR vs NFR, tính chất yêu cầu tốt trong SRS và các bước quy trình RE.",
        "hint2": "Lưu ý: các thuộc tính chất lượng (*tính đúng đắn, khả chuyển, bảo trì, kiểm thử, sẵn có, hiệu năng, bảo mật*) thuộc **phi chức năng (NFR)**; yêu cầu SRS phải thực tế và kiểm chứng được.",
        "pitfall": "Nhầm thuộc tính chất lượng NFR thành yêu cầu chức năng FR, hoặc tin rằng yêu cầu có thể biết chính xác 100% và cố định từ đầu dự án.",
        "takeaway": "FR mô tả hành vi/dịch vụ cụ thể; NFR ràng buộc chất lượng; SRS tốt phải cụ thể, khả thi và kiểm chứng được (tránh mơ hồ như 'không có bất kỳ lỗi nào').",
    },
    # --- Ch.5: SCM & Version Control / Git ---
    {
        "rx": r"\bgit\b|commit|branch|nhánh|merge|clone|pull|push|fetch|checkout|rebase|staging|index|repository|kho lưu trữ|svn|subversion|cvs|dvcs|cvcs|quản lý phiên bản|version control|phân tán|tập trung|working directory|conflict|xung đột.*mã|semver|tag",
        "ch": "it3180-ch-05", "tp": "it3180-tp-version-control", "les": ["it3180-les-08-scm-version-control"],
        "tag": "git-vcs", "label": "Quản lý phiên bản & Git (C5.3–C5.4, Pr04)",
        "principle": "Hệ quản lý phiên bản (VCS) gồm cục bộ, tập trung (CVCS: SVN, CVS) và phân tán (DVCS: Git — mỗi máy có bản sao đầy đủ lịch sử kho). Ba vùng của Git: Working Directory → Staging Area (`git add`) → Local Repository (`git commit`). Lệnh cơ bản: `git --version`, `git init`, `git clone`, `git status`, `git branch`, `git checkout`/`switch`, `git merge`, `git pull`, `git push`, `git fetch`.",
        "hint1": "Liên hệ bài Quản lý phiên bản (C5.3) và thực hành Git (Pr04).",
        "hint2": "Xác định thao tác diễn ra giữa vùng nào (Working ↔ Staging ↔ Local Repo ↔ Remote Repo) hoặc cú pháp chuẩn của lệnh Git.",
        "pitfall": "Nhầm `git init` (khởi tạo repo mới tại thư mục hiện tại) với `git clone` (sao chép repo từ xa), hoặc `git fetch` (chỉ tải về chưa trộn) với `git pull` (`fetch` + `merge`).",
        "takeaway": "Nắm vững luồng 3 trạng thái Git (modified → staged → committed) và phân biệt rõ CVCS vs DVCS.",
    },
    {
        "rx": r"quản lý cấu hình|scm\b|cấu hình pm|cấu hình phần mềm|baseline|đường cơ sở|hạng mục cấu hình|sci\b|ccb\b|quản lý thay đổi|change control|kiểm soát thay đổi|kiểm toán cấu hình|báo cáo trạng thái cấu hình|định danh cấu hình",
        "ch": "it3180-ch-05", "tp": "it3180-tp-scm-concepts", "les": ["it3180-les-08-scm-version-control"],
        "tag": "scm", "label": "Quản lý cấu hình phần mềm — SCM (C5.1–C5.2)",
        "principle": "Một cấu hình phần mềm gồm **mã nguồn (code), tài liệu (document) và dữ liệu (data)**. Bốn hoạt động cốt lõi của SCM: (1) Định danh cấu hình (Identification), (2) Kiểm soát thay đổi (Change Control — qua hội đồng CCB), (3) Báo cáo/ghi nhận trạng thái (Status Accounting), và (4) Kiểm toán cấu hình (Audit). **Baseline** là mốc sản phẩm đã duyệt chính thức làm cơ sở cho phát triển tiếp theo.",
        "hint1": "Ôn lại khái niệm SCI, Baseline và 4–5 hoạt động của quy trình Quản lý cấu hình phần mềm (SCM — C5.1, C5.2).",
        "hint2": "Lưu ý SCM là hoạt động xuyên suốt (umbrella activity) quản lý mọi thay đổi có kiểm soát đối với mã, tài liệu và dữ liệu.",
        "pitfall": "Thu hẹp cấu hình phần mềm chỉ gồm mã nguồn (quên tài liệu và dữ liệu) hoặc nhầm Baseline với bản nháp chưa được phê duyệt.",
        "takeaway": "SCM giúp kiểm soát thay đổi bài bản: mọi sửa đổi sau Baseline phải qua yêu cầu thay đổi, đánh giá tác động và phê duyệt (CCB).",
    },
    # --- Ch.4: Project Management & Risk ---
    {
        "rx": r"rủi ro|risk|rmmm|giảm thiểu|mitigation|dự phòng|contingency|nguy cơ|xác suất.*tác động|mức độ nghiêm trọng|phơi nhiễm|risk exposure|không biết trước",
        "ch": "it3180-ch-04", "tp": "it3180-tp-risk-management", "les": ["it3180-les-07-risk-management"],
        "tag": "risk-management", "label": "Quản lý rủi ro dự án phần mềm (C4.4)",
        "principle": "Rủi ro dự án là sự kiện/yếu tố không chắc chắn, nếu xảy ra sẽ ảnh hưởng đến mục tiêu dự án (tiến độ, chi phí, phạm vi, chất lượng). Quy trình quản lý rủi ro: Xác định → Phân tích/đánh giá ($RE = P \\times L$) → Lập kế hoạch ứng phó (chủ động tránh/giảm thiểu, chuyển giao, chấp nhận/dự phòng) → Theo dõi & kiểm soát (kế hoạch RMMM).",
        "hint1": "Nhớ lại định nghĩa rủi ro, phân loại rủi ro (dự án, kỹ thuật, kinh doanh) và các chiến lược xử lý rủi ro ở C4.4.",
        "hint2": "Phân biệt biện pháp **phòng ngừa/giảm thiểu** (chủ động làm trước để hạ xác suất) với **dự phòng** (kế hoạch xử lý khi rủi ro đã xảy ra).",
        "pitfall": "Nhầm rủi ro (chưa chắc xảy ra, mang tính xác suất) với vấn đề hiện hữu (issue — đã xảy ra rồi).",
        "takeaway": "Quản lý rủi ro chủ động (proactive) giúp ưu tiên xử lý các rủi ro có mức phơi nhiễm $P \\times L$ cao nhất trước khi chúng gây trễ hạn hoặc đội chi phí.",
    },
    {
        "rx": r"wbs|phân cấp công việc|gantt|pert|cpm|đường găng|critical path|lập kế hoạch|ước lượng|cocomo|function point|điểm chức năng|thời gian dự trữ|slack|float|mốc|milestone|lịch trình",
        "ch": "it3180-ch-04", "tp": "it3180-tp-project-planning", "les": ["it3180-les-06-project-planning"],
        "tag": "project-planning", "label": "Lập kế hoạch dự án: WBS, Gantt & PERT/CPM (C4.3)",
        "principle": "**WBS** (Work Breakdown Structure) phân rã phạm vi dự án thành các gói công việc quản lý được (hướng sản phẩm hoặc hướng quy trình). **Biểu đồ Gantt** trực quan hóa lịch trình theo thời gian. **PERT/CPM** biểu diễn mạng phụ thuộc; **đường găng (Critical Path)** là đường dài nhất từ đầu đến cuối, gồm các công việc có độ trễ cho phép (slack) bằng 0 — bất kỳ chậm trễ nào trên đường găng đều làm trễ ngày kết thúc dự án.",
        "hint1": "Liên hệ bài Lập kế hoạch dự án (C4.3): WBS, biểu đồ Gantt, mạng PERT/CPM và ước lượng nỗ lực.",
        "hint2": "Nhớ tính chất đường găng: ảnh hưởng trực tiếp tới tổng thời gian hoàn thành dự án (thời gian dự trữ = 0).",
        "pitfall": "Nhầm đường găng là đường *ngắn nhất* (thực ra là đường **dài nhất** quyết định thời gian tối thiểu hoàn thành toàn bộ dự án).",
        "takeaway": "Công thức PERT kỳ vọng: $T_e = (O + 4M + P)/6$; WBS định nghĩa toàn bộ công việc cần làm, không sót cũng không thừa.",
    },
    {
        "rx": r"quản lý dự án|project management|4p|4 yếu tố p|people.*product|pmbok|tam giác.*dự án|khởi tạo|initiating|thực thi|executing|giám sát|monitoring|đóng dự án|closing|người quản lý dự án|project manager|phạm vi dự án|hợp đồng|nghiệm thu|brooks",
        "ch": "it3180-ch-04", "tp": "it3180-tp-pm-processes", "les": ["it3180-les-06-project-planning"],
        "tag": "project-management", "label": "Tổng quan & Quy trình Quản lý dự án phần mềm (C4.1–C4.2)",
        "principle": "Quản lý dự án phần mềm hiệu quả xoay quanh **4P**: **People** (Con người — quan trọng nhất), **Product** (Sản phẩm), **Process** (Quy trình) và **Project** (Dự án). Năm nhóm quy trình chuẩn PMBOK: Khởi tạo (Initiating) → Lập kế hoạch (Planning) → Thực thi (Executing) → Giám sát & Kiểm soát (Monitoring & Controlling) → Đóng dự án (Closing), cân bằng ràng buộc Phạm vi – Thời gian – Chi phí – Chất lượng.",
        "hint1": "Đặt câu hỏi vào Chương 4 (Quản lý dự án phần mềm: 4P, tam giác ràng buộc và 5 nhóm quy trình).",
        "hint2": "Chú ý sự khác biệt giữa 5 nhóm quy trình quản lý dự án và các pha kỹ thuật của SDLC.",
        "pitfall": "Quên yếu tố **People** trong 4P (Pressman) hoặc bỏ qua tác động của Luật Brooks (thêm người vào dự án đang trễ càng làm dự án trễ hơn).",
        "takeaway": "4P = People, Product, Process, Project; 5 nhóm quy trình QLDA luôn gắn với cân bằng phạm vi, chi phí, tiến độ và chất lượng.",
    },
    # --- Ch.3: Agile & Scrum ---
    {
        "rx": r"scrum|sprint|product owner|scrum master|product backlog|sprint backlog|burndown|burn.?down|daily scrum|họp đứng|retrospective|sprint review|planning poker|user story|velocity|kanban|increment|bảng quản lý",
        "ch": "it3180-ch-03", "tp": "it3180-tp-scrum-framework", "les": ["it3180-les-05-scrum-process"],
        "tag": "scrum", "label": "Khung làm việc Scrum & Bảng quản lý Agile (C3.4, Pr02)",
        "principle": "Scrum gồm **3 vai trò**: Product Owner (tối ưu giá trị, quản lý & sắp xếp ưu tiên *Product Backlog*), Scrum Master (bảo đảm hiểu/áp dụng Scrum, tháo gỡ trở ngại, điều phối họp khi cần, huấn luyện nhóm — không phải sếp ra lệnh), Development Team (tự tổ chức, liên chức năng, sở hữu *Sprint Backlog*). **3 tạo tác**: Product Backlog, Sprint Backlog, Increment; **Burndown chart** biểu diễn công việc còn tồn đọng theo thời gian. **4 sự kiện trong Sprint** (1–4 tuần): Sprint Planning, Daily Scrum (≤15 phút), Sprint Review (sản phẩm), Sprint Retrospective (quy trình).",
        "hint1": "Đối chiếu 3 vai trò (PO, Scrum Master, Dev Team), 3 tạo tác và 4 sự kiện trong Scrum (Slide C3.4).",
        "hint2": "Phân biệt chặt chẽ quyền hạn: PO sở hữu Product Backlog & độ ưu tiên; Dev Team ước lượng & chọn việc vào Sprint Backlog; Scrum Master hỗ trợ quy trình & gỡ vướng.",
        "pitfall": "Nhầm Scrum Master là người quản lý dự án truyền thống/giao việc trực tiếp, hoặc nhầm Sprint Review (đánh giá Increment) với Sprint Retrospective (cải tiến cách làm việc).",
        "takeaway": "Scrum dựa trên minh bạch, thanh tra và thích nghi qua từng Sprint ngắn cố định thời lượng (time-boxed).",
    },
    {
        "rx": r"agile|tuyên ngôn|manifesto|12 nguyên tắc|linh hoạt|trò chuyện trực tiếp|phần mềm chạy được|phần mềm làm việc|xp\b|extreme programming|pair programming|lập trình cặp|tdd|kế hoạch.*thay đổi",
        "ch": "it3180-ch-03", "tp": "it3180-tp-agile-principles", "les": ["it3180-les-04-agile-principles"],
        "tag": "agile", "label": "Phương pháp Agile — Tuyên ngôn & 12 Nguyên tắc (C3.1–C3.3)",
        "principle": "4 giá trị Tuyên ngôn Agile: (1) Cá nhân & tương tác hơn quy trình & công cụ; (2) Phần mềm chạy được hơn tài liệu đầy đủ; (3) Cộng tác khách hàng hơn đàm phán hợp đồng; (4) Phản hồi với thay đổi hơn bám sát kế hoạch. Cách truyền đạt hiệu quả nhất là **trò chuyện trực tiếp (face-to-face)**; thước đo tiến độ chính là **phần mềm hoạt động được**. Vế phải vẫn có giá trị, chỉ là vế trái được coi trọng hơn.",
        "hint1": "Nhớ lại 4 giá trị cốt lõi trong Tuyên ngôn Agile và 12 nguyên tắc nền tảng (Slide C3.1–C3.3).",
        "hint2": "Lưu ý: Agile *không* bỏ hoàn toàn tài liệu hay kế hoạch, mà ưu tiên cao hơn cho phần mềm chạy được, tương tác trực tiếp và khả năng thích ứng thay đổi.",
        "pitfall": "Hiểu sai rằng Agile 'không cần tài liệu / không cần kế hoạch' hoặc cho rằng Agile phù hợp mọi dự án (thực tế khó áp dụng khi đội ngũ phân tán thiếu giao tiếp, khách hàng không tham gia, hoặc dự án an toàn trọng yếu đòi hỏi đặc tả cứng).",
        "takeaway": "Agile tỏa sáng khi yêu cầu biến động nhanh và khách hàng sẵn sàng đồng hành phản hồi liên tục.",
    },
    # --- Ch.2: Lifecycle & Process Models ---
    {
        "rx": r"thác nước|waterfall|chữ v|v.?model|xoắn ốc|spiral|winwin|gia tăng|incremental|mẫu thử|prototyp|rad\b|rapid application|rup\b|lặp|iterative|tiến hóa|evolutionary|tuyến tính|bỏ đi|throwaway|mô hình.*phát triển|mô hình quy trình",
        "ch": "it3180-ch-02", "tp": "it3180-tp-process-models", "les": ["it3180-les-03-process-models"],
        "tag": "process-models", "label": "Các mô hình phát triển phần mềm (C2.3–C2.4)",
        "principle": "**Waterfall** (tuần tự tuyến tính, đầu ra pha trước là đầu vào pha sau, hợp yêu cầu rõ và ổn định); **V-Model** (mở rộng Waterfall, gắn mỗi pha phát triển với 1 mức kiểm thử tương ứng); **Incremental** (phát triển & bàn giao từng phần tăng dần, sớm có sản phẩm lõi); **Prototyping** (dựng mẫu thử làm rõ yêu cầu — *throwaway* bỏ đi vs *evolutionary* tiến hóa); **Spiral** (kết hợp lặp + phân tích **rủi ro** mỗi vòng: Giao tiếp KH → Lập kế hoạch → Phân tích rủi ro → Kỹ nghệ → Xây dựng & Xuất xưởng → Đánh giá; **WINWIN Spiral** thêm đàm phán đầu mỗi vòng); **RAD** (phát triển nhanh dựa trên thành phần tái sử dụng & công cụ mạnh).",
        "hint1": "Đối chiếu bảng so sánh các mô hình phát triển phần mềm trong Slide C2.3 (Waterfall, V-Model, Incremental, Prototyping, Spiral, RAD).",
        "hint2": "Gắn mỗi mô hình với từ khóa đặc trưng: Waterfall = tuyến tính/ổn định, V-Model = kiểm thử song hành từng pha, Spiral = rủi ro, WINWIN = đàm phán, Incremental = sản phẩm lõi từng phần, Prototyping = làm rõ yêu cầu, RAD = công cụ mạnh/tái sử dụng.",
        "pitfall": "Nhầm thứ tự 6 vùng nhiệm vụ của Spiral, nhầm Waterfall cổ điển (không quay lui) với Waterfall có phản hồi, hoặc nhầm Prototyping (khám phá yêu cầu) với Incremental (bàn giao phần chức năng hoàn chỉnh).",
        "takeaway": "Không có mô hình nào tốt nhất tuyệt đối — lựa chọn dựa trên độ rõ/biến động yêu cầu, mức rủi ro, quy mô đội ngũ và thời gian.",
    },
    {
        "rx": r"vòng đời|sdlc|quy trình phần mềm|software process|hoạt động khung|framework|hoạt động xuyên suốt|umbrella|tài liệu.*quy trình|giai đoạn.*phát triển|kéo dài.*bao lâu",
        "ch": "it3180-ch-02", "tp": "it3180-tp-software-lifecycle", "les": ["it3180-les-02-lifecycle-process"],
        "tag": "lifecycle-process", "label": "Vòng đời & Quy trình phát triển phần mềm (C2.1–C2.2, Pr01)",
        "principle": "Vòng đời phần mềm (SDLC) mô tả toàn bộ quá trình từ hình thành ý tưởng, phân tích, thiết kế, cài đặt, kiểm thử, triển khai đến bảo trì và ngừng hoạt động — độ dài phụ thuộc quy mô & độ phức tạp dự án. Quy trình phần mềm (Software Process) định nghĩa *ai làm gì, khi nào, như thế nào* gồm 5 hoạt động khung (Communication, Planning, Modeling, Construction, Deployment) và các hoạt động bảo trợ (SCM, SQA, quản lý rủi ro, đo lường).",
        "hint1": "Liên hệ khái niệm vòng đời phần mềm (SDLC) và các thành phần của quy trình phần mềm trong Slide C2.1–C2.2.",
        "hint2": "Phân biệt hoạt động khung (trực tiếp tạo sản phẩm) với hoạt động xuyên suốt/bảo trợ (SQA, SCM, rủi ro, theo dõi dự án).",
        "pitfall": "Nhầm vòng đời phần mềm chỉ dừng lại khi bàn giao (bỏ qua vận hành & bảo trì — giai đoạn dài và tốn kém nhất).",
        "takeaway": "Quy trình rõ ràng giúp dự án lặp lại được thành công, kiểm soát chất lượng và giảm phụ thuộc cảm tính cá nhân.",
    },
    # --- Ch.1: Overview of Software & SE ---
    {
        "rx": r"công nghệ phần mềm|software engineer|kỹ sư phần mềm|pressman|pha định nghĩa|pha phát triển|pha hỗ trợ|3 giai đoạn|ba giai đoạn|khủng hoảng phần mềm|software crisis|giá thành.*phần mềm|chi phí.*tốn kém|đặc trưng.*phần mềm|mài mòn|hao mòn|wear out|bathtub|loại phần mềm|thời gian thực|real.?time|phần mềm hệ thống|phần mềm nhúng|embedded|hệ thống \(system\)|khách hàng.*người dùng|mong đợi|thất bại|lỗi thời|bốn lớp|4 lớp",
        "ch": "it3180-ch-01", "tp": "it3180-tp-se-fundamentals", "les": ["it3180-les-01-software-overview"],
        "tag": "se-overview", "label": "Tổng quan Phần mềm & Công nghệ phần mềm (C1.1–C1.4)",
        "principle": "Phần mềm = chương trình máy tính + cấu trúc dữ liệu + tài liệu liên quan; được **phát triển/kỹ nghệ** (không chế tạo hàng loạt kiểu phần cứng), **không bị hao mòn vật lý** mà suy thoái do thay đổi (deterioration). Theo Pressman, CNPM tích hợp *quy trình, phương pháp, công cụ* (trên nền tảng chất lượng) qua 3 pha tổng quát: **Định nghĩa (What)**, **Phát triển (How)**, **Hỗ trợ/Bảo trì (Change)** nhằm đáp ứng yêu cầu khách hàng đúng hạn, trong ngân sách.",
        "hint1": "Ôn lại Chương 1: định nghĩa phần mềm, đặc trưng phần mềm (so với phần cứng), 3 pha tổng quát và vai trò/vấn đề của CNPM.",
        "hint2": "Chú ý chi phí lớn nhất là hỗ trợ/bảo trì; kỹ sư phần mềm cần phân tích–thiết kế–xây dựng hệ thống có khả năng mở rộng, không chỉ viết mã đơn lẻ.",
        "pitfall": "Đồng nhất phần mềm chỉ là mã nguồn (quên dữ liệu và tài liệu) hoặc nhầm phần mềm bị hao mòn cơ học giống phần cứng.",
        "takeaway": "Công nghệ phần mềm là cách tiếp cận có hệ thống, kỷ luật và định lượng để xây dựng, vận hành và bảo trì phần mềm chất lượng cao.",
    },
]

# Chapter-level fallback knowledge (for any question not matching a fine-grained keyword)
CHAPTER_FALLBACK_KB: dict[str, dict[str, Any]] = {
    "it3180-ch-01": CONCEPT_KB[-1],
    "it3180-ch-02": CONCEPT_KB[-2],
    "it3180-ch-03": CONCEPT_KB[-4],
    "it3180-ch-04": CONCEPT_KB[-6],
    "it3180-ch-05": CONCEPT_KB[-9],
    "it3180-ch-06": CONCEPT_KB[-11],
    "it3180-ch-07": CONCEPT_KB[-15],
    "it3180-ch-08": CONCEPT_KB[-18],
    "it3180-ch-09": CONCEPT_KB[-21],
}

# Exact micro-glossary for specific option phrases so distractors get crisp SE reasons!
OPTION_GLOSSARY: list[tuple[str, str]] = [
    (r"^git init$", "`git init` khởi tạo một kho lưu trữ Git mới ngay tại thư mục hiện tại."),
    (r"^git clone\b", "`git clone` tạo bản sao đầy đủ của một kho lưu trữ từ xa (remote repository) về máy cục bộ."),
    (r"^git commit\b", "`git commit` ghi nhận các thay đổi đã được stage vào lịch sử kho lưu trữ cục bộ."),
    (r"^git add\b", "`git add` đưa các thay đổi từ thư mục làm việc vào vùng tạm (staging area / index)."),
    (r"^git push\b", "`git push` đẩy các commit từ kho cục bộ lên kho từ xa."),
    (r"^git pull\b", "`git pull` tải thay đổi từ kho từ xa và tự động trộn (`fetch` + `merge`) vào nhánh hiện tại."),
    (r"^git fetch\b", "`git fetch` tải lịch sử mới từ kho từ xa nhưng chưa tự động trộn vào nhánh làm việc."),
    (r"^git status\b", "`git status` hiển thị trạng thái các tệp đang sửa đổi, đã stage hoặc chưa được theo dõi."),
    (r"^git --version\b", "`git --version` in ra phiên bản Git đang cài đặt trên máy."),
    (r"^git branch\b", "`git branch` liệt kê, tạo hoặc xóa nhánh trong Git."),
    (r"^git merge\b", "`git merge` trộn lịch sử một nhánh khác vào nhánh hiện tại."),
    (r"bảo trì sửa lỗi|corrective maintenance", "Bảo trì sửa lỗi (Corrective) tập trung khắc phục lỗi phát hiện sau khi bàn giao hệ thống."),
    (r"bảo trì thích nghi|adaptive maintenance", "Bảo trì thích nghi (Adaptive) điều chỉnh phần mềm khi môi trường (HĐH, phần cứng, quy định) thay đổi."),
    (r"bảo trì hoàn chỉnh|perfective maintenance", "Bảo trì hoàn chỉnh (Perfective) cải tiến hiệu năng, chất lượng, tài liệu hoặc mở rộng tính năng theo nhu cầu mới."),
    (r"bảo trì phòng (?:tránh|ngừa)|preventive maintenance", "Bảo trì phòng ngừa (Preventive) tái cấu trúc phần mềm nhằm ngăn lỗi tương lai và dễ bảo trì hơn."),
    (r"activity diagram|biểu đồ hoạt động", "Activity Diagram mô tả luồng công việc/hoạt động và rẽ nhánh/song song trong nghiệp vụ hoặc một use case."),
    (r"sequence diagram|biểu đồ trình tự", "Sequence Diagram mô tả tương tác giữa các đối tượng nhấn mạnh thứ tự thông điệp theo thời gian."),
    (r"communication diagram|biểu đồ giao tiếp|collaboration diagram|biểu đồ cộng tác", "Communication Diagram mô tả sự hợp tác giữa các đối tượng nhấn mạnh cấu trúc liên kết thay vì trục thời gian."),
    (r"state(?:\s+machine)? diagram|biểu đồ (?:máy )?trạng thái", "State Machine Diagram mô tả các trạng thái và sự kiện chuyển trạng thái trong vòng đời một đối tượng."),
    (r"class diagram|biểu đồ lớp", "Class Diagram biểu diễn cấu trúc tĩnh gồm các lớp, thuộc tính, phương thức và quan hệ giữa chúng."),
    (r"object diagram|biểu đồ đối tượng", "Object Diagram chụp lát cắt các thể hiện (instance) cụ thể và liên kết tại một thời điểm."),
    (r"component diagram|biểu đồ thành phần", "Component Diagram mô tả tổ chức vật lý/logic các thành phần phần mềm và giao diện cung cấp/yêu cầu."),
    (r"deployment diagram|biểu đồ triển khai", "Deployment Diagram ánh xạ thành phần phần mềm lên các nút phần cứng (server, thiết bị) và kết nối mạng."),
    (r"package diagram|biểu đồ gói", "Package Diagram gom nhóm các phần tử mô hình thành các gói (package) và thể hiện sự phụ thuộc giữa chúng."),
    (r"use ?case diagram|biểu đồ ca sử dụng", "Use Case Diagram mô tả các tác nhân ngoài và những chức năng/dịch vụ hệ thống cung cấp cho họ."),
    (r"^composition\b", "Composition (◆) là quan hệ toàn thể–bộ phận chặt, xóa đối tượng chứa sẽ xóa đối tượng con."),
    (r"^aggregation\b", "Aggregation (◇) là quan hệ kết tập lỏng, đối tượng con tồn tại độc lập với đối tượng chứa."),
    (r"^association\b", "Association là quan hệ liên kết tổng quát giữa các lớp/đối tượng."),
    (r"^realization\b", "Realization biểu diễn lớp hiện thực hóa một interface."),
    (r"^generalization\b", "Generalization (▷) biểu diễn quan hệ kế thừa/tổng quát hóa giữa lớp con và lớp cha."),
    (r"tính khả chuyển|portability", "Tính khả chuyển (Portability) là một **yêu cầu phi chức năng (NFR)** về khả năng chạy trên nhiều môi trường."),
    (r"tính đúng đắn|correctness", "Tính đúng đắn (Correctness) là một **yêu cầu phi chức năng / thuộc tính chất lượng**."),
    (r"khả năng bảo trì|tính bảo trì|maintainability", "Khả năng bảo trì (Maintainability) là một **yêu cầu phi chức năng (NFR)** thuộc góc nhìn phát triển/vận hành."),
    (r"tính kiểm thử|testability", "Tính kiểm thử được (Testability) là thuộc tính chất lượng quan trọng trực tiếp với đội phát triển và kiểm thử."),
    (r"tính sử dụng|usability", "Tính sử dụng được (Usability) là thuộc tính chất lượng thuộc góc nhìn người dùng cuối."),
    (r"tính sẵn có|availability", "Tính sẵn có (Availability) là thuộc tính chất lượng về tỷ lệ thời gian hệ thống hoạt động phục vụ người dùng."),
    (r"shotgun surgery", "*Shotgun Surgery* xảy ra khi một thay đổi nhỏ buộc phải sửa rải rác trên nhiều lớp khác nhau."),
    (r"data clump", "*Data Clump* xảy ra khi một nhóm dữ liệu thường xuyên đi cùng nhau nhưng chưa được đóng gói thành đối tượng riêng."),
    (r"divergent change", "*Divergent Change* xảy ra khi một lớp bị sửa đổi thường xuyên vì nhiều nguyên nhân khác nhau."),
    (r"feature envy", "*Feature Envy* xảy ra khi một phương thức truy cập dữ liệu của lớp khác nhiều hơn lớp chứa nó."),
    (r"phần mềm hệ thống|system software", "System software phục vụ vận hành hệ thống và hỗ trợ các chương trình khác (HĐH, trình biên dịch, driver)."),
    (r"phần mềm nghiệp vụ|business software", "Business software xử lý thông tin quản lý/tài chính/bán hàng cho tổ chức."),
    (r"phần mềm thời gian thực|real.?time software", "Real-time software thu thập, phân tích và điều khiển/phản hồi dữ liệu sự kiện thế giới thực dưới ràng buộc thời gian."),
    (r"phần mềm trí tuệ nhân tạo|artificial intelligence", "AI software dùng thuật toán phi số học/học máy để giải bài toán suy luận, nhận dạng, ra quyết định."),
    (r"phần mềm nhúng|embedded software", "Embedded software chạy trong bộ nhớ thiết bị/phần cứng chuyên dụng (ô tô, lò vi sóng, thiết bị y tế)."),
]

# Positional-option regex -> MUST set disableOptionShuffle = True (REG-016)
POSITIONAL_OPT_RE = re.compile(
    r"(?:"
    r"tất cả (?:các )?(?:đáp án|lựa chọn|phương án|ý|câu|yếu tố|thành phần|công việc|lưu ý|phát biểu|nhận định|đặc điểm|điều|ví dụ)"
    r"|không (?:có )?(?:lựa chọn|đáp án|phương án|câu|ý) nào"
    r"|cả [a-d] và [a-d]"
    r"|cả (?:2|hai|3|ba|4|bốn) (?:đáp án|lựa chọn|phương án|ý|phát biểu)"
    r"|(?:đáp án|lựa chọn|phương án) (?:trên|dưới|còn lại|khác)"
    r"|tất cả đều (?:đúng|sai)"
    r"|ngoại trừ [a-d]"
    r")",
    re.I,
)

NEGATIVE_STEM_RE = re.compile(
    r"(?:\bkhông phải\b|\bkhông bao gồm\b|\bkhông thuộc\b|\bkhông đúng\b|\bkhông chính xác\b"
    r"|\bkhông phù hợp\b|\bkhông nằm trong\b|\bkhông được\b|\bkhông thể\b|\bkhông có vai trò\b"
    r"|\bkhông có ý nghĩa\b|\bkhông có trong\b|\bngoại trừ\b|\btrừ\b(?=\s*[:?]?$)"
    r"|\bphát biểu (?:nào )?(?:sau đây )?(?:là )?sai\b"
    r"|\bnhận định (?:nào )?(?:sau đây )?(?:là )?sai\b"
    r"|\bchọn phát biểu sai\b|\bchọn câu sai\b|\blựa chọn (?:nào )?(?:là )?sai\b"
    r"|\bKHÔNG\b)",
)

ALL_ABOVE_RE = re.compile(
    r"^(?:tất cả(?:\s+các)?(?:\s+(?:đáp án|lựa chọn|phương án|ý|câu|yếu tố|thành phần|công việc|lưu ý|phát biểu|nhận định|đặc điểm|điều|lợi ích|mục tiêu|hoạt động|nguyên nhân|trên|còn lại|đều đúng))*[\s.!]*)$",
    re.I,
)
NONE_ABOVE_RE = re.compile(
    r"^(?:không(?:\s+có)?(?:\s+(?:lựa chọn|đáp án|phương án|câu|ý|phát biểu|một))?\s+nào(?:\s+(?:ở trên|đúng|phù hợp|khác))*|tất cả các lựa chọn khác đều sai|không tồn tại)[\s.!]*$",
    re.I,
)


def detect_taxonomy_and_concept(
    stem: str,
    options: list[dict[str, Any]],
    quiz_labels: list[str],
    source_mat_id: str,
) -> tuple[str, str, list[str], dict[str, Any], str]:
    """
    Determine exact canonical (chapterId, topicId, relatedLessonIds, concept_kb_entry, slide_ref_label).
    For Moodle weekly quizzes `Quiz 0Kxx`, chapter `it3180-ch-0K` is pinned authoritatively!
    For `mat-071` & `mat-060` (mixed chapters), score regex matches across CONCEPT_KB.
    """
    full_text = nfc(stem + " " + " ".join(o["text"] for o in options)).lower()
    stem_low = nfc(stem).lower()

    # Check if we have an authoritative weekly quiz taxonomy
    pinned_ch = None
    default_tax = None
    sorted_qzs = sorted(quiz_labels, key=quiz_sort_key)
    for qz in sorted_qzs:
        if qz in QUIZ_DEFAULT_TAXONOMY:
            default_tax = QUIZ_DEFAULT_TAXONOMY[qz]
            m_ch = re.match(r"^Quiz (?:0(\d)\d{2}|Kết thúc chương (\d))$", qz)
            if m_ch:
                pinned_ch = f"it3180-ch-0{m_ch.group(1) or m_ch.group(2)}"
                break
    # Note: for Pr01..Pr12, default_tax is a strong prior, though e.g. Pr01 Q1 asks "Phần mềm là gì?" (C1)
    if default_tax is None:
        default_tax = ("it3180-ch-01", "it3180-tp-se-fundamentals", ["it3180-les-01-software-overview"], "Slide C1–C9 BDP-ELearning IT3180")

    # Match best concept entry
    best_entry = None
    best_score = 0
    for entry in CONCEPT_KB:
        s_hits = len(re.findall(entry["rx"], stem_low, re.I))
        f_hits = len(re.findall(entry["rx"], full_text, re.I))
        score = s_hits * 3 + f_hits
        if score == 0:
            continue
        # Bonus if matches pinned chapter
        if pinned_ch and entry["ch"] == pinned_ch:
            score += 6
        elif default_tax and entry["ch"] == default_tax[0] and source_mat_id in ("it3180-mat-064", "it3180-mat-061"):
            score += 2
        if score > best_score:
            best_score = score
            best_entry = entry

    if pinned_ch:
        ch = pinned_ch
        if best_entry and best_entry["ch"] == pinned_ch:
            tp = best_entry["tp"]
            les = list(best_entry["les"])
            concept = best_entry
        else:
            tp = default_tax[1]
            les = list(default_tax[2])
            concept = CHAPTER_FALLBACK_KB[ch]
        slide_label = default_tax[3]
    elif source_mat_id in ("it3180-mat-064", "it3180-mat-061") and sorted_qzs and sorted_qzs[0].startswith("Quiz Pr"):
        # For Pr01..Pr12, keep chapter consistent with matched concept when clear
        if best_entry and best_score >= 3:
            ch, tp, les, concept = best_entry["ch"], best_entry["tp"], list(best_entry["les"]), best_entry
            slide_label = default_tax[3]
        else:
            ch, tp, les, slide_label = default_tax
            concept = CHAPTER_FALLBACK_KB[ch]
    else:
        # Mixed-chapter sources (mat-071 100Q, mat-060 GK 30Q)
        if best_entry:
            ch, tp, les, concept = best_entry["ch"], best_entry["tp"], list(best_entry["les"]), best_entry
            slide_label = best_entry["label"]
        else:
            ch, tp, les, slide_label = default_tax
            concept = CHAPTER_FALLBACK_KB[ch]

    return ch, tp, les, concept, slide_label


def gloss_option_text(opt_text: str) -> str | None:
    low = nfc(opt_text).strip().lower()
    for pat, note in OPTION_GLOSSARY:
        if re.search(pat, low, re.I):
            return note
    return None


def estimate_difficulty(q: dict[str, Any]) -> str:
    if q["questionType"] == "true_false":
        return "FOUNDATION"
    if q["questionType"] == "multiple_choice" or q.get("isImageOption"):
        return "ADVANCED" if len(q["correctIndices"]) >= 3 or q.get("isImageOption") else "STANDARD"
    if q.get("stemFigureIds") or re.search(r"tính|bao nhiêu|test case|cfg|đường găng|cyclomatic|biểu đồ sau|hình vẽ", q["stem"], re.I):
        return "STANDARD"
    if len(q["stem"]) < 85 and not NEGATIVE_STEM_RE.search(q["stem"]):
        return "FOUNDATION"
    return "STANDARD"


def short_quote(s: str, limit: int = 120) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= limit:
        return s
    return s[: limit - 1].rsplit(" ", 1)[0] + "…"


def anti_spoiler_check(hint1: str, correct_texts: list[str]) -> str:
    """Guarantee Hint level 1 NEVER quotes a full distinct correct answer string (REG-015)."""
    h_low = norm_loose(hint1)
    for ct in correct_texts:
        cl = norm_loose(ct)
        if len(cl) >= 18 and cl in h_low:
            return "Định vị lại đúng chương học và đối chiếu định nghĩa gốc trong slide BDP-ELearning IT3180 trước khi loại trừ các phương án."
    return hint1


def enrich_pedagogy(
    stem: str,
    q_type: str,
    options_out: list[dict[str, Any]],
    correct_ids: list[str],
    status: str,
    concept: dict[str, Any],
    slide_label: str,
    single_any_of_multi: bool = False,
    missing_fig_reason: str | None = None,
    raw_selected_preview: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, str], list[dict[str, Any]]]:
    """Generate concept-grounded Vietnamese explanation, optionExplanations, and 3 non-spoiling hints."""
    is_neg = bool(NEGATIVE_STEM_RE.search(stem))
    correct_set = set(correct_ids)
    correct_opts = [o for o in options_out if o["id"] in correct_set]
    correct_texts = [o["text"] for o in correct_opts]
    correct_joined = "; ".join(f'"{short_quote(t, 110)}"' for t in correct_texts)

    # Special case: UNVERIFIED due to missing diagram figure (mat-071)
    if status == "UNVERIFIED":
        note_sel = ""
        if raw_selected_preview:
            note_sel = f" (Tham khảo: trong bản PDF MS Forms 100/100 gốc, ô radio được đánh dấu là {'; '.join(repr(x) for x in raw_selected_preview)}, nhưng câu này **không được chấm điểm tự động** do thiếu hình gốc.)"
        explanation = {
            "summary": f"Câu hỏi chưa thể xác minh/chấm tự động vì thiếu hình minh họa gốc ({concept['label']}).",
            "correctReasoning": f"{missing_fig_reason or 'Thiếu hình ảnh/dữ liệu trực quan từ nguồn gốc.'} {concept['principle']}{note_sel}",
            "commonPitfalls": [
                "Không nên học thuộc đáp án theo nhãn phương án khi thiếu sơ đồ/hình ảnh đính kèm; hãy đối chiếu trực tiếp trang PDF gốc nếu có bản đầy đủ.",
                concept["pitfall"],
            ],
            "keyTakeaway": concept["takeaway"],
        }
        opt_exp = {}
        for o in options_out:
            g = gloss_option_text(o["text"])
            if g:
                opt_exp[o["id"]] = f"Chưa thể kết luận đúng/sai do thiếu hình gốc. Ghi chú khái niệm: {g}"
            else:
                opt_exp[o["id"]] = f"Chưa thể kết luận đúng/sai đối với phương án \"{short_quote(o['text'], 80)}\" vì thiếu hình ảnh/sơ đồ gốc kèm theo câu hỏi."
        slide_paren = f" ({slide_label})" if slide_label != concept["label"] else ""
        hints = [
            {"level": 1, "title": "Định vị chủ đề", "content": f"Thuộc chủ đề **{concept['label']}**{slide_paren}. Lưu ý: câu hỏi này bị thiếu hình minh họa trong PDF gốc."},
            {"level": 2, "title": "Ôn tập dấu hiệu nhận biết", "content": concept["hint2"]},
            {"level": 3, "title": "Trạng thái xác minh", "content": "Câu hỏi được đánh dấu `UNVERIFIED` (không trừ điểm tự động). Hãy ôn lại đặc trưng nhận dạng của từng phương án nêu trên."},
        ]
        return explanation, opt_exp, hints

    # Normal VERIFIED questions (single_choice, multiple_choice, true_false)
    has_all_above_correct = len(correct_opts) == 1 and bool(ALL_ABOVE_RE.match(correct_opts[0]["text"]))
    has_none_above_correct = len(correct_opts) == 1 and bool(NONE_ABOVE_RE.match(correct_opts[0]["text"]))

    if q_type == "true_false":
        tf_is_true = any(norm_loose(t) in ("dung", "dung true", "true") for t in correct_texts)
        verdict_word = "**Đúng**" if tf_is_true else "**Sai**"
        summary = f"Mệnh đề trong câu hỏi là {verdict_word} theo nội dung {concept['label']}."
        reasoning = (
            f"Đối chiếu với tài liệu {slide_label}: {concept['principle']} "
            f"Do đó nhận định \"{short_quote(stem, 150)}\" là {verdict_word}."
        )
    elif q_type == "multiple_choice":
        if single_any_of_multi:
            summary = f"Có {len(correct_opts)} phương án hợp lệ đều được Moodle LMS chấp nhận: {correct_joined}."
            reasoning = (
                f"Theo {slide_label}: {concept['principle']} "
                f"Cả {len(correct_opts)} phương án {correct_joined} đều đáp ứng đúng yêu cầu của đề bài "
                f"(trên Moodle gốc ở dạng radio nhiều đáp án 100% điểm, được chuẩn hóa sang chọn nhiều đáp án để bảo toàn đầy đủ khóa chấm)."
            )
        else:
            summary = f"Cần chọn đủ {len(correct_opts)} phương án đúng: {correct_joined}."
            reasoning = (
                f"Theo {slide_label}: {concept['principle']} "
                f"Khi xét từng phát biểu đối với yêu cầu đề bài, chỉ {len(correct_opts)} phương án {correct_joined} thỏa mãn chính xác."
            )
    elif has_all_above_correct:
        others = [f'"{short_quote(o["text"], 70)}"' for o in options_out if o["id"] not in correct_set]
        summary = f"Tất cả các phương án nêu ra đều đúng ({correct_texts[0]})."
        reasoning = (
            f"Theo {slide_label}: {concept['principle']} "
            f"Mọi khía cạnh được liệt kê ({', '.join(others)}) đều đồng thời đúng với câu hỏi, nên đáp án đầy đủ nhất là bao gồm tất cả."
        )
    elif has_none_above_correct:
        others = [f'"{short_quote(o["text"], 65)}"' for o in options_out if o["id"] not in correct_set]
        summary = f"Không có phương án cụ thể nào phù hợp ({correct_texts[0]})."
        reasoning = (
            f"Theo {slide_label}: {concept['principle']} "
            f"Các phương án cụ thể được liệt kê ({', '.join(others)}) đều không thỏa mãn tiêu chí đề bài yêu cầu, nên đáp án chính xác là \"{correct_texts[0]}\"."
        )
    elif is_neg:
        summary = f"Phương án ngoại lệ / không đúng theo đề bài là: {correct_joined}."
        reasoning = (
            f"Câu hỏi yêu cầu tìm phát biểu **sai / KHÔNG thuộc** phạm vi nêu ra. "
            f"Theo {slide_label}: {concept['principle']} "
            f"Trong các lựa chọn, {correct_joined} mâu thuẫn hoặc không thuộc khái niệm này, trong khi các lựa chọn còn lại đều đúng."
        )
    else:
        summary = f"Đáp án đúng là {correct_joined} (theo {concept['label']})."
        extra_gloss = gloss_option_text(correct_texts[0]) if len(correct_texts) == 1 else None
        gloss_part = f" Cụ thể: {extra_gloss}" if extra_gloss else ""
        reasoning = f"Theo {slide_label}: {concept['principle']}{gloss_part} Vì vậy {correct_joined} diễn đạt chính xác nhất yêu cầu câu hỏi."

    explanation = {
        "summary": summary,
        "correctReasoning": reasoning,
        "commonPitfalls": [concept["pitfall"]],
        "keyTakeaway": concept["takeaway"],
    }

    # Per-option explanations (never citing A/B/C/D letter so option shuffling is safe — REG-016!)
    opt_exp: dict[str, str] = {}
    for o in options_out:
        oid = o["id"]
        txt = o["text"]
        is_corr = oid in correct_set
        g = gloss_option_text(txt)
        is_all = bool(ALL_ABOVE_RE.match(txt))
        is_none = bool(NONE_ABOVE_RE.match(txt))

        if q_type == "true_false":
            if is_corr:
                opt_exp[oid] = f"Đúng: phản ánh chính xác kết luận theo {slide_label}."
            else:
                opt_exp[oid] = f"Sai: ngược với định nghĩa/nguyên lý trong {slide_label}."
        elif is_corr:
            if is_all:
                opt_exp[oid] = "Đúng: mọi phương án riêng lẻ được nêu đều chính xác nên phương án tổng hợp này là đầy đủ nhất."
            elif is_none:
                opt_exp[oid] = "Đúng: tất cả các phương án cụ thể còn lại đều không đáp ứng tiêu chí mà câu hỏi yêu cầu."
            elif is_neg:
                base = f"Đúng (là phương án ngoại lệ/sai cần chọn): \"{short_quote(txt, 90)}\" không phù hợp hoặc nằm ngoài phạm vi khái niệm được hỏi."
                opt_exp[oid] = f"{base} {g}" if g else base
            elif q_type == "multiple_choice":
                base = f"Đúng (cần chọn): \"{short_quote(txt, 90)}\" phù hợp trực tiếp với nguyên lý của {concept['label']}."
                opt_exp[oid] = f"{base} {g}" if g else base
            else:
                base = f"Đúng: khớp chính xác với định nghĩa/nguyên lý trong {slide_label}."
                opt_exp[oid] = f"Đúng: {g}" if g else base
        else:
            if has_all_above_correct:
                base = f"Chưa đầy đủ: ý \"{short_quote(txt, 85)}\" là đúng nhưng chỉ phản ánh một phần; cần chọn phương án bao gồm tất cả."
                opt_exp[oid] = f"{base} ({g})" if g else base
            elif has_none_above_correct:
                opt_exp[oid] = f"Sai: {g}" if g else f"Sai: \"{short_quote(txt, 85)}\" không thuộc nhóm/định nghĩa mà đề bài yêu cầu."
            elif is_all:
                opt_exp[oid] = "Sai: không phải mọi phương án nêu trên đều đúng; có ít nhất một phương án gây nhiễu cần loại."
            elif is_none:
                opt_exp[oid] = "Sai: đã có phương án cụ thể chính xác trong danh sách lựa chọn."
            elif is_neg:
                base = f"Sai (không chọn): phát biểu \"{short_quote(txt, 85)}\" thực chất là đặc điểm/yêu cầu **đúng**, trong khi đề bài hỏi ý **KHÔNG đúng / ngoại lệ**."
                opt_exp[oid] = f"{base} {g}" if g else base
            elif g:
                opt_exp[oid] = f"Sai: {g} Điều này không khớp trọng tâm câu hỏi."
            else:
                opt_exp[oid] = f"Sai: \"{short_quote(txt, 85)}\" không chính xác hoặc nhầm sang khái niệm/pha khác trong {concept['label']}."

    # 3 incremental non-spoiling hints (REG-015)
    slide_paren = f" ({slide_label})" if slide_label != concept["label"] else ""
    h1_text = anti_spoiler_check(
        f"Chủ đề: **{concept['label']}**{slide_paren}. {concept['hint1']}",
        correct_texts,
    )
    polarity_cue = ""
    if is_neg:
        polarity_cue = " Chú ý từ khóa phủ định (**KHÔNG / sai / ngoại lệ**) trong đề bài!"
    elif q_type == "multiple_choice":
        polarity_cue = f" Lưu ý: đây là câu hỏi chọn nhiều đáp án (cần chọn đúng **{len(correct_opts)}** phương án)."
    h2_text = f"{concept['hint2']}{polarity_cue}"

    if has_all_above_correct:
        h3_text = "Kiểm tra độc lập từng phát biểu cụ thể: nếu thấy từ hai phát biểu trở lên đều đúng theo slide, hãy cân nhắc phương án tổng hợp."
    elif has_none_above_correct:
        h3_text = "Phân loại lại từng phương án cụ thể theo đúng nhóm (ví dụ chức năng vs phi chức năng) — đừng ngần ngại loại hết nếu tất cả đều thuộc nhóm khác."
    elif q_type == "true_false":
        h3_text = f"Đọc kỹ các từ tuyệt đối như *chỉ có thể, luôn luôn, không bao giờ, tất cả*. {concept['pitfall']}"
    elif is_neg:
        h3_text = f"Hãy đánh dấu lần lượt những phương án chắc chắn ĐÚNG theo slide; phương án lạc nhóm duy nhất còn lại chính là ngoại lệ cần tìm. ({concept['pitfall']})"
    else:
        h3_text = f"Tránh bẫy thường gặp: {concept['pitfall']}"

    hints = [
        {"level": 1, "title": "Định vị chủ đề", "content": h1_text},
        {"level": 2, "title": "Nguyên lý cốt lõi", "content": h2_text},
        {"level": 3, "title": "Gợi ý loại trừ", "content": h3_text},
    ]
    return explanation, opt_exp, hints


# ---------------------------------------------------------------------------
# Special Hand-Authored Overrides (verified against official slides & exams!)
# ---------------------------------------------------------------------------

def apply_special_overrides(q_obj: dict[str, Any], raw_group: list[dict[str, Any]], conflicts_out: list[dict[str, Any]]) -> None:
    """Apply deeply verified explanations, math proofs, and true conflict metadata for key edge questions."""
    sn = norm_key(q_obj["stem"])

    # 1. TRUE CONFLICT: `Trong sơ đồ use-case của UML, một usecase A bao gồm (includes) một usecase B có nghĩa là:`
    if "một usecase a bao gồm(includes)một usecase b có nghĩa là" in sn:
        opt_b_not_without_a = next((o["id"] for o in q_obj["options"] if "b không thể được thực hiện mà không có a" in norm_key(o["text"])), None)
        opt_b_inserted_a = next((o["id"] for o in q_obj["options"] if "hành vi của b luôn phải được chèn vào hành vi của a" in norm_key(o["text"])), None)
        if opt_b_not_without_a and opt_b_inserted_a:
            q_obj["verificationStatus"] = "CONFLICTING"
            q_obj["correctOptionIds"] = []
            q_obj["answerProvenance"] = {
                "basis": "CONFLICTING_SOURCES",
                "primarySource": q_obj["sourceRefs"][0],
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_DATE,
                "verificationNotes": (
                    "PHÁT HIỆN XUNG ĐỘT THỰC SỰ GIỮA KHÓA MOODLE LMS VÀ ĐỀ MẪU CHÍNH THỨC + CHUẨN UML 2.x: "
                    "Cả 3 bản xuất Moodle LMS (`mat-064`, `mat-061`, `mat-060`) đều in `The correct answer is: B không thể được thực hiện mà không có A`. "
                    "Tuy nhiên, đề mẫu cuối kỳ chính thức 20252 (`it3180-mat-080` Câu 8, khóa AMC C: `3 và 6`), đề ôn tập chính thức IT4082E (`it3180-mat-076` Câu 51) "
                    "và slide bài giảng chính thức `C6.5` (`it3180-mat-027` tr.24) khẳng định với `A <<include>> B`: "
                    "**Hành vi của B luôn được chèn vào hành vi của A** và **A không thể thực thi nếu không gọi tới B** (còn B vẫn có thể được thực thi độc lập hoặc bởi use case khác). "
                    "Do đó đánh dấu `CONFLICTING` (không chấm điểm tự động) để sinh viên nắm chắc cả hai nguồn."
                ),
                "competingAnswers": [
                    {
                        "optionIds": [opt_b_inserted_a],
                        "sourceLabel": "Đề mẫu CK 20252 chính thức (Câu 8, AMC), IT4082E (Câu 51) & Slide C6.5 (tr.24) — Chuẩn UML 2.x",
                        "materialId": "it3180-mat-080",
                        "pdfPage": 2,
                        "rationale": "Theo UML 2.x và đề mẫu chính thức 20252 (khóa AMC `3 và 6`), khi A `«include»` B (A là base UC, B là included UC), hành vi của B luôn được chèn vào A và A không thể chạy thiếu B; phát biểu 'B không thể thực thi nếu không gọi tới A' (ý 7) là SAI.",
                    },
                    {
                        "optionIds": [opt_b_not_without_a],
                        "sourceLabel": "Khóa nhúng Moodle LMS 20242 (BL-IT3180 mat-064, BL-IT4082 mat-061 & GK mat-060)",
                        "materialId": q_obj["sourceRefs"][0]["materialId"],
                        "pdfPage": q_obj["sourceRefs"][0]["pdfPage"],
                        "rationale": "Cả 3 file Attempt review Moodle LMS đều chấm `The correct answer is: B không thể được thực hiện mà không có A` (nhiều khả năng do gõ nhầm chiều A↔B khi nhập ngân hàng Moodle).",
                    },
                ],
            }
            q_obj["explanation"] = {
                "summary": "Nguồn mâu thuẫn (`CONFLICTING`): chuẩn UML 2.x & đề mẫu 20252 chọn *\"Hành vi của B luôn phải được chèn vào hành vi của A\"*, nhưng khóa Moodle LMS 20242 chấm *\"B không thể được thực hiện mà không có A\"*.",
                "correctReasoning": (
                    "Theo chuẩn **UML 2.x**, slide chính thức **C6.5** (`it3180-mat-027` tr.24) và đề mẫu cuối kỳ **20252** (`it3180-mat-080` Câu 8): "
                    "khi use case cơ sở `A` bao gồm (`«include»`) use case `B` (`A --«include»--> B`), **hành vi của B luôn được chèn vào hành vi của A**, "
                    "nên **A** không thể hoàn thành nếu thiếu B. Ngược lại, **B** vẫn có thể được thực thi riêng (nếu có actor hoặc use case khác gọi). "
                    "Cảnh báo: trên hệ thống quiz Moodle LMS 20242 (`mat-064`, `mat-061`, `mat-060`), khóa tự động lại chọn *\"B không thể được thực hiện mà không có A\"*. "
                    "Khi đi thi cuối kỳ trắc nghiệm giấy/AMC, hãy tuân theo chuẩn **UML 2.x / đề mẫu 20252**."
                ),
                "commonPitfalls": [
                    "Đảo ngược chiều phụ thuộc giữa `base UC (A)` và `included UC (B)` — A phụ thuộc bắt buộc vào B, không phải B bị khóa vào A.",
                    "Học thuộc máy móc khóa Moodle LMS cũ mà không đối chiếu với đề mẫu cuối kỳ 20252.",
                ],
                "keyTakeaway": "Chuẩn UML 2.x: `A --«include»--> B` ⇔ hành vi của B luôn được chèn vào A (A bắt buộc gọi B).",
            }
            for o in q_obj["options"]:
                nk = norm_key(o["text"])
                if o["id"] == opt_b_inserted_a:
                    q_obj["optionExplanations"][o["id"]] = "Đúng theo **chuẩn UML 2.x, Slide C6.5 (tr.24) và đề mẫu chính thức 20252 (Câu 8)** — nhưng bị Moodle LMS 20242 đánh dấu sai."
                elif o["id"] == opt_b_not_without_a:
                    q_obj["optionExplanations"][o["id"]] = "Được **khóa Moodle LMS 20242** (`mat-064/061/060`) chấm đúng, nhưng **mâu thuẫn với chuẩn UML 2.x và đề mẫu 20252 (ý 7 bị loại)** vì B vẫn có thể được UC/actor khác gọi."
                elif "đầu tiên" in nk:
                    q_obj["optionExplanations"][o["id"]] = "Sai: `«include»` không bắt buộc B phải chạy *đầu tiên*; B được chèn tại điểm phù hợp trong luồng của A."
                else:
                    q_obj["optionExplanations"][o["id"]] = "Sai: bị ngược chiều — hành vi của B (included) được chèn vào A (base), không phải A chèn vào B."
            if "answer-conflict" not in q_obj["tags"]:
                q_obj["tags"].append("answer-conflict")
            conflicts_out.append({
                "questionId": q_obj["id"],
                "kind": "TRUE_KEY_CONFLICT_LMS_VS_OFFICIAL_SAMPLE",
                "stem": q_obj["stem"],
                "moodleKey": "B không thể được thực hiện mà không có A",
                "officialSampleAndSlideKey": "Hành vi của B luôn phải được chèn vào hành vi của A",
                "sources": [
                    {"materialId": r["materialId"], "pdfPage": r["pdfPage"], "section": r.get("section")}
                    for r in q_obj["sourceRefs"]
                ] + [
                    {"materialId": "it3180-mat-080", "pdfPage": 2, "section": "Đề mẫu CK 20252 Câu 8"},
                    {"materialId": "it3180-mat-076", "pdfPage": 7, "section": "IT4082E Câu 51"},
                    {"materialId": "it3180-mat-027", "pdfPage": 24, "section": "Slide C6.5 Quan hệ <<include>>"},
                ],
            })
        return

    # 2. Check-list của tái cấu trúc mã nguồn KHÔNG bao gồm yêu cầu nào? (missing Moodle feedback line -> LECTURER_SLIDE_PROOF!)
    if "check-list của tái cấu trúc mã nguồn không bao gồm yêu cầu nào" in sn:
        target = next((o["id"] for o in q_obj["options"] if "quy tắc viết mã nguồn" in norm_key(o["text"])), None)
        if target:
            q_obj["verificationStatus"] = "VERIFIED"
            q_obj["correctOptionIds"] = [target]
            # Add official slide C8.3 p.10 sourceRef
            if not any(r["materialId"] == "it3180-mat-042" and r.get("pdfPage") == 10 for r in q_obj["sourceRefs"]):
                q_obj["sourceRefs"].append({
                    "materialId": "it3180-mat-042",
                    "pdfPage": 10,
                    "section": "1.4. Checklist của tái cấu trúc mã nguồn (Slide C8.3)",
                    "evidenceType": "SLIDE",
                })
            q_obj["answerProvenance"] = {
                "basis": "LECTURER_SLIDE_PROOF",
                "primarySource": {
                    "materialId": "it3180-mat-042",
                    "pdfPage": 10,
                    "section": "1.4. Checklist của tái cấu trúc mã nguồn",
                    "evidenceType": "SLIDE",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_DATE,
                "verificationNotes": (
                    "Trên 4 lượt làm Moodle (`mat-064` Quiz 0803 Q4 p.189, Kết thúc C8 Q8 p.196; `mat-061` Quiz 0803 Q4 p.170, Kết thúc C8 Q12 p.179), "
                    "Moodle không in dòng `The correct answer is:`, đồng thời cả 3 phương án còn lại đều bị đánh dấu `[Incorrect]` (`moodle_cross`). "
                    "Đối chiếu trực tiếp Slide chính thức `IT3180_0803_C8.3-Refactoring_final.pdf` (`it3180-mat-042`, tr.10, mục 1.4): "
                    "Checklist tái cấu trúc gồm đúng 3 mục: (1) code dễ đọc/dễ hiểu hơn, (2) không có chức năng mới nào thêm vào, (3) tất cả kiểm thử đều pass — "
                    "KHÔNG liệt kê *\"Tuân thủ các quy tắc viết mã nguồn\"* (nội dung thuộc bài C8.2 Phong cách lập trình)."
                ),
            }
            q_obj["explanation"] = {
                "summary": "Checklist tái cấu trúc mã nguồn trong Slide C8.3 (tr.10) KHÔNG bao gồm mục *\"Tuân thủ các quy tắc viết mã nguồn\"*.",
                "correctReasoning": (
                    "Theo Slide `C8.3` (`it3180-mat-042`, tr.10, mục 1.4 *Checklist của tái cấu trúc mã nguồn*), danh sách kiểm tra gồm đúng **3 yêu cầu**: "
                    "(1) Code đã dễ đọc, dễ hiểu hơn chưa (tách nhỏ phương thức quá dài); "
                    "(2) Không có chức năng mới nào được thêm vào trong quá trình refactor; "
                    "(3) Tất cả các kiểm thử đều pass sau khi refactor. "
                    "Ngoài ra, trên 4 lượt xuất Moodle LMS (`mat-064` và `mat-061`), cả 3 phương án kia đều bị chấm sai khi chọn."
                ),
                "commonPitfalls": [
                    "Nhầm checklist tổng quát của *Code Review / Coding Convention* (C8.2) với checklist 3 điểm của *Refactoring* (C8.3).",
                ],
                "keyTakeaway": "3 điểm checklist Refactoring (C8.3 tr.10): dễ đọc hơn + không thêm tính năng mới + pass toàn bộ test.",
            }
            for o in q_obj["options"]:
                if o["id"] == target:
                    q_obj["optionExplanations"][o["id"]] = "Đúng (cần chọn): đây là yêu cầu thuộc quy ước viết mã (Coding Convention, C8.2), không nằm trong 3 gạch đầu dòng của Checklist Refactoring ở Slide C8.3 tr.10."
                else:
                    q_obj["optionExplanations"][o["id"]] = f"Sai (không chọn): \"{o['text']}\" là một trong 3 mục chính thức của Checklist Refactoring (Slide C8.3 tr.10) và đã bị đánh `[Incorrect]` trên Moodle."
        return

    # 3. Arithmetic CFG calculations in Quiz 0904 (`qt * 0.3 + ck * 0.7 < 4`)
    if "qt * 0.3 + ck * 0.7" in q_obj["stem"] or "return true; của đoạn chương trình" in q_obj["stem"] or "node 1-2-4-5" in q_obj["stem"]:
        calc_steps = [
            "Xét điều kiện tổng kết: $S = 0.3 \\times qt + 0.7 \\times ck$, ngưỡng đạt điểm liệt/qua môn là $S \\ge 4$.",
            "Với `<1, 5, false>`: $S = 0.3(1) + 0.7(5) = 0.3 + 3.5 = 3.8 < 4 \\Rightarrow$ nhánh điều kiện `< 4` là **Đúng**, trả về `false`.",
            "Với `<2, 8, false>`: $S = 0.3(2) + 0.7(8) = 0.6 + 5.6 = 6.2 \\ge 4$, nhưng điểm quá trình $qt = 2 < 3$ (liệt quá trình) $\\Rightarrow$ đi qua nhánh kiểm tra thứ 2 (node `1-2-4-5`) và trả về `false`.",
            "Với `<4, 8, true>`: $S = 0.3(4) + 0.7(8) = 1.2 + 5.6 = 6.8 \\ge 4$ và $qt = 4 \\ge 3, ck = 8 \\ge 3 \\Rightarrow$ trả về `true`.",
        ]
        q_obj["explanation"]["calculationSteps"] = calc_steps
        q_obj["answerProvenance"]["scriptVerified"] = True
        for o in q_obj["options"]:
            t = o["text"]
            if "<1, 5, false>" in t:
                prefix = "Đúng: " if o["id"] in q_obj["correctOptionIds"] else "Sai: "
                q_obj["optionExplanations"][o["id"]] = prefix + "$0.3 \\times 1 + 0.7 \\times 5 = 3.8 < 4$, rẽ vào nhánh `(qt*0.3 + ck*0.7) < 4` (Đúng) và trả về `false`."
            elif "<2, 8, false>" in t:
                prefix = "Đúng: " if o["id"] in q_obj["correctOptionIds"] else "Sai: "
                q_obj["optionExplanations"][o["id"]] = prefix + "$0.3 \\times 2 + 0.7 \\times 8 = 6.2 \\ge 4$, nhưng $qt = 2$ rơi vào nhánh kiểm tra điểm thành phần (`1-2-4-5`) nên trả về `false`."
            elif "<4, 8, true>" in t:
                prefix = "Đúng: " if o["id"] in q_obj["correctOptionIds"] else "Sai: "
                q_obj["optionExplanations"][o["id"]] = prefix + "$0.3 \\times 4 + 0.7 \\times 8 = 6.8 \\ge 4$ và các điểm thành phần đạt chuẩn nên thực thi `return true;`."
        return

    # 4. Black-box EP/BVA math/physics grading (`Quiz 0906` Q1)
    if "điểm toán và điểm vật lý >= 70" in q_obj["stem"].lower() and "các test case nào sau đây được thiết kế đúng" in q_obj["stem"].lower():
        steps = ["Điều kiện Đạt (`true`): $\\text{Toán} \\ge 70$, $\\text{Lý} \\ge 70$ và $\\frac{\\text{Toán} + \\text{Lý}}{2} \\ge 80$ (thang $0..100$)."]
        for o in q_obj["options"]:
            m = re.match(r"^<\s*(\d+)\s*,\s*(\d+)\s*,\s*(true|false)\s*>$", o["text"].strip(), re.I)
            if m:
                toan, ly, exp = int(m.group(1)), int(m.group(2)), m.group(3).lower() == "true"
                avg = (toan + ly) / 2.0
                actual = (toan >= 70) and (ly >= 70) and (avg >= 80.0)
                ok = actual == exp
                steps.append(f"`<{toan}, {ly}, {m.group(3).lower()}>`: trung bình $= {avg:g}$, kết quả thực tế = `{str(actual).lower()}` ({'khớp' if ok else 'KHÔNG khớp'} kỳ vọng).")
                q_obj["optionExplanations"][o["id"]] = (
                    f"{'Đúng (cần chọn)' if o['id'] in q_obj['correctOptionIds'] else 'Sai'}: "
                    f"Toán = ${toan}$, Lý = ${ly}$, TB = ${avg:g}$ $\\Rightarrow$ thực tế là `{str(actual).lower()}` "
                    f"({'khớp' if ok else 'trái với'} đầu ra kỳ vọng `{m.group(3).lower()}`)."
                )
        q_obj["explanation"]["calculationSteps"] = steps
        q_obj["answerProvenance"]["scriptVerified"] = True
        return

    # 5. Image-option UML Use Case canonical question: Teacher conducts interview & always grades student (`p136` vs buggy `p126`)
    if "a teacher is conducting the interview" in sn and "grade the student" in sn:
        q_obj["explanation"] = {
            "summary": "Sơ đồ đúng là sơ đồ có mũi tên **nét đứt** gắn stereotype `«include»` từ `conduct interview` đến `grade` (`it3180-fig-m64-p136-01`), với `student` nối `conduct interview` và `teacher` nối cả hai use case.",
            "correctReasoning": (
                "Theo đề bài: *\"giáo viên thực hiện phỏng vấn cùng sinh viên, và trong quá trình đó giáo viên **luôn luôn** cho điểm sinh viên\"*. "
                "Do `grade` luôn bắt buộc diễn ra trong `conduct interview`, quan hệ giữa hai use case là **`«include»`** (mũi tên **nét đứt** từ base `conduct interview` sang included `grade`). "
                "Cả `student` và `teacher` cùng tham gia `conduct interview`, còn chỉ `teacher` tham gia `grade`."
            ),
            "commonPitfalls": [
                "Nhầm mũi tên nét liền không nhãn (`p126-01`) với mũi tên nét đứt `«include»` (`p136-01`). Lưu ý: ở `Quiz 0608` Q4 (mat-064 tr.126 / mat-061 tr.109), hệ thống Moodle từng upload nhầm ảnh `p126-01` lặp 2 lần thay cho `p136-01`; câu chuẩn này sử dụng đầy đủ 4 ảnh phân biệt từ `Quiz Kết thúc chương 6` Q11 (mat-064 tr.136 / mat-061 tr.119).",
            ],
            "keyTakeaway": "Cụm từ *'luôn luôn phải thực hiện trong quá trình đó'* tương ứng với `base --«include»--> included` (nét đứt có nhãn `«include»`).",
        }
        q_obj["answerProvenance"]["verificationNotes"] += (
            " Đã hợp nhất & ghi nhận lỗi upload trùng ảnh `p126-01` ở bản `Quiz 0608` Q4 (mat-064 tr.126, mat-061 tr.109); "
            "giữ bộ 4 ảnh phân biệt hợp lệ từ `Quiz Kết thúc chương 6` Q11 (mat-064 tr.136, mat-061 tr.119), đối chiếu SHA-256 ảnh đáp án = `it3180-fig-m64-p136-01` (`conduct interview --«include»--> grade`)."
        )
        for o in q_obj["options"]:
            fid = o.get("figureId")
            if fid == "it3180-fig-m64-p136-01":
                q_obj["optionExplanations"][o["id"]] = "Đúng: biểu đồ thể hiện mũi tên nét đứt gắn nhãn `«include»` từ `conduct interview` sang `grade`, `student` nối `conduct interview`, `teacher` nối cả hai use case — đúng chuẩn UML 2.0."
            elif fid == "it3180-fig-m64-p126-01":
                q_obj["optionExplanations"][o["id"]] = "Sai: biểu đồ dùng mũi tên nét liền không có stereotype `«include»` (không đúng ký pháp UML 2.0 cho quan hệ bao gồm)."
            else:
                q_obj["optionExplanations"][o["id"]] = f"Sai: ký pháp/chiều quan hệ hoặc liên kết actor trong sơ đồ `{fid}` không đúng với ràng buộc 'luôn luôn cho điểm trong quá trình phỏng vấn' theo chuẩn UML 2.0."
        return

    # 6. Composite Pattern file/folder diagram (`p174`)
    if "streamin" in sn and "streamout" in sn and "listchildren" in sn:
        q_obj["explanation"] = {
            "summary": "Thiết kế phù hợp nhất áp dụng mẫu **Composite Pattern** (`it3180-fig-m64-p174-01`) để xử lý thống nhất tệp tin (Leaf) và thư mục (Composite).",
            "correctReasoning": (
                "Theo đề bài, cả tệp tin (`File`) và thư mục (`Directory/Folder`) đều có tên, hỗ trợ `streamIn`, `streamOut`, `listChildren`, "
                "và một thư mục có thể chứa `0..*` tệp tin hoặc thư mục con khác. "
                "Mẫu **Composite** định nghĩa một lớp trừu tượng/giao diện chung (Component) khai báo các thao tác thống nhất; `File` và `Folder` cùng kế thừa Component, "
                "đồng thời `Folder` có quan hệ kết tập/hợp thành `0..*` ngược về Component."
            ),
            "commonPitfalls": [
                "Cho `Folder` chỉ chứa `File` (không hỗ trợ thư mục con lồng nhau đệ quy) hoặc không dùng lớp cha chung khiến client phải phân nhánh kiểu dữ liệu.",
            ],
            "keyTakeaway": "Composite Pattern cho phép cấu trúc cây đệ quy (`Folder` chứa `0..*` `Node`) và xử lý đồng nhất nút lá lẫn nút nhánh.",
        }
        return

    # 7. X ∧ Y actor combination (`Kết thúc C6 Q16`)
    if "toán tử logic" in sn and "use case b" in sn:
        q_obj["explanation"] = {
            "summary": "Kết hợp actor hợp lệ để thực hiện use case `B` là **$X \\land Y$** (cả hai actor `X` và `Y` cùng tham gia).",
            "correctReasoning": (
                "Quan sát sơ đồ Use Case đính kèm (`it3180-fig-m64-p140-01`) và đối chiếu khóa chính thức Moodle LMS (`mat-064` tr.140 và `mat-061` tr.123): "
                "use case `B` yêu cầu đồng thời sự tham gia của cả `X` **và** `Y` (toán tử logic $\\land$ — **and**), không thể chỉ một mình `X` hoặc một mình `Y`."
            ),
            "commonPitfalls": [
                "Nhầm ký hiệu $\\lor$ (*or* — một trong hai) với $\\land$ (*and* — đồng thời cả hai).",
            ],
            "keyTakeaway": "Đọc kỹ ký hiệu logic: $\\land$ = AND (đồng thời), $\\lor$ = OR (hoặc).",
        }
        return

    # 8. Missing italic variable notes in original Moodle HTML (`p.114` / `p.123`)
    if any(o["text"].endswith("mà không có") for o in q_obj["options"]):
        q_obj["answerProvenance"]["verificationNotes"] += (
            " Lưu ý dữ liệu nguồn: phương án 'A không thể thực hiện mà không có' bị thiếu tên ký hiệu cuối trong chính file PDF xuất từ Moodle gốc (`mat-064` tr.114/142, `mat-061` tr.97/125); giữ nguyên văn bản gốc, không tự suy diễn."
        )
    if any("của. A và B là hậu duệ của X" in o["text"] or "của . A và B" in o["text"] or "thực hiện." == o["text"][-10:] for o in q_obj["options"]):
        if "z kế thừa từ y" in norm_key(" ".join(o["text"] for o in q_obj["options"])):
            q_obj["answerProvenance"]["verificationNotes"] += (
                " Lưu ý dữ liệu nguồn: PDF Moodle gốc (`mat-064` tr.123/137, `mat-061` tr.106/120) bị khuyết ký hiệu `X`/`Z` trước dấu chấm trong phương án đúng (nguyên văn 'của. A và B ... thực hiện.'); giữ nguyên văn bản gốc."
            )

    # 9. Generalization nuance note
    if "mối quan hệ tổng quát hoá(generalization relationship)giữa usecase a và usecase b" in sn:
        q_obj["explanation"]["commonPitfalls"].append(
            "Lưu ý học thuật: theo UML 2.x, khi B kế thừa A (`B ──▷ A`), B vừa kế thừa tất cả các mối quan hệ/hành vi từ A vừa có thể thay thế A ở nơi A xuất hiện; khóa Moodle LMS chọn phương án nhấn mạnh trực tiếp tính kế thừa toàn bộ mối quan hệ từ A."
        )


# ---------------------------------------------------------------------------
# Full Pipeline Builder
# ---------------------------------------------------------------------------

def build_all(audit_only: bool = False) -> None:
    mats_list = json.loads((PACK_DIR / "materials.json").read_text(encoding="utf-8"))
    materials = {m["materialId"]: m for m in mats_list}
    chapters_list = json.loads((PACK_DIR / "chapters.json").read_text(encoding="utf-8"))
    valid_chapters = {c["id"] for c in chapters_list}
    valid_topics = {t["id"]: c["id"] for c in chapters_list for t in c["topics"]}
    by_id, by_sha = load_figure_index()

    p64 = find_pdf_by_material_id(materials, "it3180-mat-064")
    p61 = find_pdf_by_material_id(materials, "it3180-mat-061")
    p60 = find_pdf_by_material_id(materials, "it3180-mat-060")
    p71 = find_pdf_by_material_id(materials, "it3180-mat-071")

    q64, iss64, qz64 = parse_moodle_file(
        "it3180-mat-064",
        TEXT_DIR / "it3180-mat-064-dap-an-quiz-hang-tuan.txt",
        p64,
        by_sha,
    )
    q61, iss61, qz61 = parse_moodle_file(
        "it3180-mat-061",
        TEXT_DIR / "it3180-mat-061-cong-nghe-phan-mem-quiz-lms-ki-20242-vn.txt",
        p61,
        by_sha,
    )
    q60, iss60, qz60 = parse_moodle_file(
        "it3180-mat-060",
        TEXT_DIR / "it3180-mat-060-cong-nghe-phan-mem-giua-ki-20242.txt",
        p60,
        by_sha,
    )
    q71, iss71, sk71 = parse_mat071_section_a(p71, by_sha)

    union_quizzes = sorted(set(qz64) | set(qz61), key=quiz_sort_key)

    if audit_only:
        print(f"mat-064: {len(q64)} Qs / {len(qz64)} quizzes / issues={len(iss64)}")
        print(f"mat-061: {len(q61)} Qs / {len(qz61)} quizzes / issues={len(iss61)}")
        print(f"union quizzes: {len(union_quizzes)}/69")
        print(f"mat-060: {len(q60)} Qs / issues={len(iss60)}")
        print(f"mat-071 Sec A: {len(q71)} Qs / skipped={len(sk71)} / issues={len(iss71)}")
        for lbl, iss in [("064", iss64), ("061", iss61), ("060", iss60), ("071", iss71)]:
            if iss:
                print(f"--- {lbl} issues ---")
                for x in iss:
                    print(" ", x)
        return

    # ------------------------------------------------------------------
    # Deduplication key (strict: stem + option set + stem figures + opt figures!)
    # ------------------------------------------------------------------
    def dedup_key(q: dict[str, Any]) -> tuple[Any, ...]:
        sn = norm_key(q["stem"])
        if q.get("isImageOption"):
            opt_sig = tuple(sorted(o.get("figureId") or "" for o in q["options"]))
        else:
            opt_sig = tuple(sorted(norm_key(o["text"]) for o in q["options"]))
        # Prevent generic missing-figure stems in mat-071 from colliding with each other!
        if q.get("missingFigure"):
            return ("MISSING_FIG", q["materialId"], q["qNum"])
        return (sn, opt_sig, tuple(sorted(q.get("stemFigureIds", []))))

    # Separate out the 2 buggy duplicate-image Moodle instances of `Quiz 0608` Q4 (`p126-01` uploaded twice)
    # and attach their sourceRefs directly to the clean canonical `Kết thúc chương 6` Q11 (`p136-01`).
    buggy_teacher_instances: list[dict[str, Any]] = []
    lms_clean_instances: list[dict[str, Any]] = []
    for q in q64 + q61:
        if q.get("keyMethod") == "image_sha256_duplicate_option":
            buggy_teacher_instances.append(q)
        else:
            lms_clean_instances.append(q)

    # Sort LMS instances deterministically: prefer `mat-064` over `mat-061`, canonical quiz order first
    lms_clean_instances.sort(
        key=lambda q: (
            quiz_sort_key(q["quiz"]),
            0 if q["materialId"] == "it3180-mat-064" else 1,
            q["qNum"],
        )
    )

    lms_clusters: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for q in lms_clean_instances:
        k = dedup_key(q)
        lms_clusters.setdefault(k, []).append(q)

    # Order unique LMS clusters by earliest quiz_sort_key + qNum
    ordered_lms_keys = sorted(
        lms_clusters.keys(),
        key=lambda k: (
            min(quiz_sort_key(x["quiz"]) for x in lms_clusters[k]),
            min(x["qNum"] for x in lms_clusters[k]),
            norm_loose(lms_clusters[k][0]["stem"])[:40],
        ),
    )

    # Track mapping key -> canonical Question object (for merging mat-071 & mat-060 overlaps!)
    key_to_qid: dict[tuple[Any, ...], str] = {}
    qid_to_obj: dict[str, dict[str, Any]] = {}
    questions_out: list[dict[str, Any]] = []
    conflicts_out: list[dict[str, Any]] = []
    parse_issues_logged: list[dict[str, Any]] = []

    # Record Quiz 0608 Q4 duplicate-image bug in parse_issues_logged
    for bt in buggy_teacher_instances:
        parse_issues_logged.append({
            "materialId": bt["materialId"],
            "pdfPage": bt["pdfPage"],
            "quiz": bt["quiz"],
            "qNum": bt["qNum"],
            "kind": "moodle_author_duplicate_option_image",
            "resolution": "Hợp nhất sourceRef vào câu canonical `Quiz Kết thúc chương 6` Q11 (có đủ 4 sơ đồ phân biệt với đáp án đúng `it3180-fig-m64-p136-01`).",
        })

    # Helper to materialize one canonical Question object
    def make_question_obj(
        qid: str,
        rep: dict[str, Any],
        group: list[dict[str, Any]],
        source_type: str,
        extra_tags: list[str] | None = None,
    ) -> dict[str, Any]:
        quiz_labels = sorted({x["quiz"] for x in group}, key=quiz_sort_key)
        ch, tp, les, concept, slide_label = detect_taxonomy_and_concept(
            rep["stem"], rep["options"], quiz_labels, rep["materialId"]
        )
        assert ch in valid_chapters, f"Invalid chapterId: {ch}"
        assert valid_topics.get(tp) == ch, f"Topic {tp} mismatch for chapter {ch}"

        q_type = rep["questionType"]
        # Build options
        options_out: list[dict[str, Any]] = []
        figure_refs: list[dict[str, Any]] = []
        seen_fig_ids: set[str] = set()

        # Stem figures first
        for fi_idx, fid in enumerate(rep.get("stemFigureIds", []), start=1):
            if fid in seen_fig_ids:
                continue
            seen_fig_ids.add(fid)
            cap = f"Hình minh họa ({concept['label']}) — {rep['quiz']} câu {rep['qNum']}"
            if len(rep.get("stemFigureIds", [])) > 1:
                cap += f" (hình {fi_idx})"
            alt = f"Sơ đồ/hình gốc trích từ {rep['materialId']} trang {by_id[fid]['page']} phục vụ câu hỏi {qid}"
            figure_refs.append(build_figure_ref(fid, by_id, ch, cap, alt))

        for oi, opt in enumerate(rep["options"]):
            lbl = chr(ord("A") + oi)
            if q_type == "true_false" and len(rep["options"]) == 2:
                nl = norm_loose(opt["text"])
                oid = "opt-true" if nl in ("dung", "dung true", "true") else "opt-false"
                # Guard duplicate oid if malformed
                if any(x["id"] == oid for x in options_out):
                    oid = f"opt-{chr(ord('a') + oi)}"
            else:
                oid = f"opt-{chr(ord('a') + oi)}"
            opt_entry: dict[str, Any] = {
                "id": oid,
                "label": lbl,
                "text": opt["text"],
            }
            if opt.get("figureId"):
                fid = opt["figureId"]
                opt_entry["figureId"] = fid
                if fid not in seen_fig_ids:
                    seen_fig_ids.add(fid)
                    figure_refs.append(build_figure_ref(
                        fid,
                        by_id,
                        ch,
                        f"Sơ đồ phương án {lbl} — {short_quote(rep['stem'], 90)}",
                        f"Sơ đồ UML/thiết kế cho phương án {lbl} trích từ {by_id[fid]['materialId']} trang {by_id[fid]['page']}",
                    ))
            options_out.append(opt_entry)

        # Ensure true_false is ordered Đúng (A) -> Sai (B) consistently? Keep source order & disable shuffle!
        correct_ids = [options_out[i]["id"] for i in rep["correctIndices"] if 0 <= i < len(options_out)]

        # Check option shuffle safety (REG-016)
        disable_shuffle = (
            q_type == "true_false"
            or rep.get("isImageOption", False)
            or rep.get("isOptionGrid", False)
            or any(POSITIONAL_OPT_RE.search(o["text"]) for o in options_out)
        )

        # Build deduplicated sourceRefs (preserving BOTH mat-064 & mat-061!)
        source_refs: list[dict[str, Any]] = []
        seen_sr: set[tuple[str, int, str, str]] = set()
        for inst in group:
            mat_id = inst["materialId"]
            pg = int(inst["pdfPage"])
            max_pg = int(materials[mat_id]["pageCount"])
            assert 1 <= pg <= max_pg, f"Out-of-range page {pg} > {max_pg} for {mat_id}"
            qnum_s = f"Câu {inst['qNum']}"
            sec = inst["quiz"]
            sr_key = (mat_id, pg, qnum_s, sec)
            if sr_key in seen_sr:
                continue
            seen_sr.add(sr_key)
            source_refs.append({
                "materialId": mat_id,
                "pdfPage": pg,
                "originalQuestionNumber": qnum_s,
                "section": sec,
                "evidenceType": "QUIZ",
            })

        # Verification status & internal conflict check across merged group
        status = "VERIFIED"
        basis = "EMBEDDED_LMS_KEY"
        ans_sigs: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for inst in group:
            if not inst["correctIndices"] or inst.get("missingFigure") or inst.get("keyMethod") == "image_sha256_duplicate_option":
                continue
            if inst.get("isImageOption"):
                sig = tuple(sorted(inst["options"][i].get("figureId") or "" for i in inst["correctIndices"]))
            else:
                sig = tuple(sorted(norm_key(inst["options"][i]["text"]) for i in inst["correctIndices"]))
            ans_sigs[sig].append(inst)

        competing_answers = None
        if rep.get("missingFigure"):
            status = "UNVERIFIED"
            basis = "NO_KEY_AVAILABLE"
            sel_preview = [rep["options"][i]["text"] for i in rep["correctIndices"]]
            ver_notes = (
                f"{rep['missingFigureReason']} "
                f"Dù bản nộp MS Forms 20231 (`it3180-mat-071` tr.{rep['pdfPage']}) đạt `100/100 Correct 1/1 Points` "
                f"(radio vector chọn: {'; '.join(repr(x) for x in sel_preview)}), câu hỏi được giữ ở trạng thái `UNVERIFIED` "
                f"và không chấm điểm tự động vì thiếu hình ảnh trực quan."
            )
            correct_ids = []
        elif len(ans_sigs) > 1:
            status = "CONFLICTING"
            basis = "CONFLICTING_SOURCES"
            correct_ids = []
            competing_answers = []
            for sig, insts in ans_sigs.items():
                first = insts[0]
                mapped_oids = []
                for o in options_out:
                    cmp_val = o.get("figureId") if rep.get("isImageOption") else norm_key(o["text"])
                    if cmp_val in sig:
                        mapped_oids.append(o["id"])
                if not mapped_oids:
                    mapped_oids = [options_out[0]["id"]]
                competing_answers.append({
                    "optionIds": mapped_oids,
                    "sourceLabel": f"{first['materialId']} — {first['quiz']} (tr.{first['pdfPage']})",
                    "materialId": first["materialId"],
                    "pdfPage": int(first["pdfPage"]),
                    "rationale": f"Khóa nhúng ghi nhận đáp án: {', '.join(sig)}.",
                })
            ver_notes = f"Phát hiện {len(ans_sigs)} khóa nhúng khác nhau giữa các nguồn trùng lặp; không chấm điểm tự động."
        elif not correct_ids:
            status = "UNVERIFIED"
            basis = "NO_KEY_AVAILABLE"
            ver_notes = "Không tìm thấy dòng `The correct answer is:` trong nguồn Moodle gốc."
        else:
            mats_present = sorted({x["materialId"] for x in group})
            if rep["materialId"] == "it3180-mat-071":
                ver_notes = (
                    f"Trích xuất từ bài ôn tập MS Forms 20231 đạt `100/100` (`Correct 1/1 Points`, `it3180-mat-071` tr.{rep['pdfPage']}); "
                    f"xác định đáp án bằng tọa độ vector nút chọn PyMuPDF (`fill=#bdbdbd`, khớp chéo `.work/ocr/vector-keys.json`)."
                )
            else:
                multi_note = (
                    " Trên Moodle gốc là câu `Select one:` chấp nhận nhiều đáp án đạt 100% điểm (`The correct answers are:`); đã chuẩn hóa thành `multiple_choice` để giữ đủ mọi đáp án đúng."
                    if rep.get("singleAnyOfMulti")
                    else ""
                )
                img_note = (
                    f" Khớp chính xác SHA-256 ảnh đáp án (`{rep.get('keyFigureId')}`) ngay dưới `The correct answer is:`."
                    if rep.get("isImageOption")
                    else ""
                )
                ver_notes = (
                    f"Khóa đáp án chính thức nhúng trực tiếp từ Moodle LMS Attempt review (`The correct answer(s) is/are:`), "
                    f"đồng nhất trên {len(group)} lượt xuất hiện ({', '.join(mats_present)}).{multi_note}{img_note}"
                )

        # Tags
        tags_set: list[str] = []
        def add_tag(t: str) -> None:
            sl = slugify_tag(t)
            if sl and sl not in tags_set:
                tags_set.append(sl)

        add_tag(concept["tag"])
        if rep["materialId"] == "it3180-mat-071":
            add_tag("ms-forms-20231")
            add_tag("comprehensive-quiz")
        elif rep["materialId"] == "it3180-mat-060":
            add_tag("midterm-supplementary")
            add_tag("lms-20242")
        else:
            add_tag("lms-weekly")
            add_tag("lms-20242")
            for qz in quiz_labels:
                m_w = re.match(r"^Quiz (0\d{3}|Pr\d{2})$", qz)
                if m_w:
                    add_tag(f"quiz-{m_w.group(1).lower()}")
                m_e = re.match(r"^Quiz Kết thúc chương (\d)$", qz)
                if m_e:
                    add_tag(f"chapter-{m_e.group(1)}-quiz")
        if q_type == "multiple_choice":
            add_tag("multi-select")
        if q_type == "true_false":
            add_tag("true-false")
        if figure_refs:
            add_tag("has-diagram")
        if rep.get("missingFigure"):
            add_tag("missing-figure")
        for et in extra_tags or []:
            add_tag(et)

        raw_sel_preview = (
            [rep["options"][i]["text"] for i in rep["correctIndices"]]
            if rep.get("missingFigure")
            else None
        )
        explanation, opt_exp, hints = enrich_pedagogy(
            stem=rep["stem"],
            q_type=q_type,
            options_out=options_out,
            correct_ids=correct_ids,
            status=status,
            concept=concept,
            slide_label=slide_label,
            single_any_of_multi=bool(rep.get("singleAnyOfMulti")),
            missing_fig_reason=rep.get("missingFigureReason"),
            raw_selected_preview=raw_sel_preview,
        )

        prov: dict[str, Any] = {
            "basis": basis,
            "primarySource": source_refs[0],
            "verifiedBy": VERIFIED_BY,
            "verifiedAt": VERIFIED_DATE,
            "verificationNotes": ver_notes,
        }
        if competing_answers is not None:
            prov["competingAnswers"] = competing_answers

        q_obj: dict[str, Any] = {
            "id": qid,
            "subjectId": "it3180",
            "chapterId": ch,
            "topicId": tp,
            "questionType": q_type,
            "stem": rep["stem"],
            "options": options_out,
            "correctOptionIds": correct_ids,
            "verificationStatus": status,
            "answerProvenance": prov,
            "explanation": explanation,
            "optionExplanations": opt_exp,
            "hints": hints,
            "difficulty": estimate_difficulty(rep),
            "sourceType": source_type,
            "sourceRefs": source_refs,
            "relatedLessonIds": les,
            "figureRefs": figure_refs,
            "originalExamRefs": [],
            "tags": tags_set,
            "contentVersion": SCHEMA_VERSION,
            "answerContractVersion": 1,
        }
        if disable_shuffle:
            q_obj["disableOptionShuffle"] = True

        apply_special_overrides(q_obj, group, conflicts_out)
        return q_obj

    # ------------------------------------------------------------------
    # 1. Emit canonical Weekly Moodle LMS Union (064 ∪ 061)
    # ------------------------------------------------------------------
    lms_both_sources = 0
    lms_only_064 = 0
    lms_only_061 = 0
    chapter_end_orders: dict[int, list[tuple[int, str]]] = defaultdict(list)

    for seq_idx, k in enumerate(ordered_lms_keys, start=1):
        grp = lms_clusters[k]
        rep = grp[0]
        # Attach buggy Quiz 0608 Q4 sourceRefs onto clean Kết thúc C6 Q11 (`p136-01`)
        if "a teacher is conducting the interview" in norm_key(rep["stem"]) and "grade the student" in norm_key(rep["stem"]):
            grp = grp + buggy_teacher_instances

        mats_in_grp = {x["materialId"] for x in grp}
        if "it3180-mat-064" in mats_in_grp and "it3180-mat-061" in mats_in_grp:
            lms_both_sources += 1
        elif "it3180-mat-064" in mats_in_grp:
            lms_only_064 += 1
        else:
            lms_only_061 += 1

        qid = f"it3180-q-lms-{seq_idx:03d}"
        q_obj = make_question_obj(qid, rep, grp, "ORIGINAL_QUIZ")

        # Record membership in chapter-end OriginalExams (`Quiz Kết thúc chương 1..9`)
        # Prefer mat-064 ordering where present (mat-064 has ALL 9 chapter-end quizzes!)
        seen_end_ch: set[int] = set()
        for inst in sorted(grp, key=lambda x: (0 if x["materialId"] == "it3180-mat-064" else 1, x["qNum"])):
            me = re.match(r"^Quiz Kết thúc chương (\d)$", inst["quiz"])
            if me:
                cno = int(me.group(1))
                if cno not in seen_end_ch:
                    seen_end_ch.add(cno)
                    exam_id = f"it3180-exam-20242-lms-ch0{cno}"
                    q_obj["originalExamRefs"].append({
                        "examId": exam_id,
                        "questionNumber": str(inst["qNum"]),
                        "section": f"Quiz Kết thúc chương {cno}",
                    })
                    chapter_end_orders[cno].append((inst["qNum"], qid))

        questions_out.append(q_obj)
        key_to_qid[k] = qid
        qid_to_obj[qid] = q_obj

    # ------------------------------------------------------------------
    # 2. Emit MS Forms 20231 Section A (`it3180-mat-071`, Q1–Q100)
    # ------------------------------------------------------------------
    forms100_order: list[str] = []
    f71_new = 0
    f71_merged_into_lms = 0
    for q in sorted(q71, key=lambda x: x["qNum"]):
        k = dedup_key(q)
        exam_id = "it3180-exam-20231-forms100"
        if k in key_to_qid:
            canon_id = key_to_qid[k]
            canon_obj = qid_to_obj[canon_id]
            # Merge sourceRef & originalExamRef & tag
            canon_obj["sourceRefs"].append({
                "materialId": "it3180-mat-071",
                "pdfPage": int(q["pdfPage"]),
                "originalQuestionNumber": f"Câu {q['qNum']}",
                "section": "20231 - Ôn tập tổng hợp (MS Forms 100 câu)",
                "evidenceType": "QUIZ",
            })
            canon_obj["originalExamRefs"].append({
                "examId": exam_id,
                "questionNumber": str(q["qNum"]),
                "section": "Phần trắc nghiệm (100 câu)",
            })
            if "ms-forms-20231" not in canon_obj["tags"]:
                canon_obj["tags"].append("ms-forms-20231")
            if canon_id not in forms100_order:
                forms100_order.append(canon_id)
            f71_merged_into_lms += 1
        else:
            qid = f"it3180-q-f71-{q['qNum']:03d}"
            q_obj = make_question_obj(qid, q, [q], "ORIGINAL_QUIZ")
            q_obj["originalExamRefs"].append({
                "examId": exam_id,
                "questionNumber": str(q["qNum"]),
                "section": "Phần trắc nghiệm (100 câu)",
            })
            questions_out.append(q_obj)
            key_to_qid[k] = qid
            qid_to_obj[qid] = q_obj
            forms100_order.append(qid)
            f71_new += 1

    # ------------------------------------------------------------------
    # 3. Emit Moodle LMS Midterm Supplementary Pool (`it3180-mat-060`, 30Q)
    #    NOTE: NO standalone midterm OriginalExam per Strict Scope!
    # ------------------------------------------------------------------
    m60_new = 0
    m60_merged_into_existing = 0
    for q in sorted(q60, key=lambda x: x["qNum"]):
        k = dedup_key(q)
        if k in key_to_qid:
            canon_id = key_to_qid[k]
            canon_obj = qid_to_obj[canon_id]
            canon_obj["sourceRefs"].append({
                "materialId": "it3180-mat-060",
                "pdfPage": int(q["pdfPage"]),
                "originalQuestionNumber": f"Câu {q['qNum']}",
                "section": "Kiểm tra giữa kỳ 20242 (nguồn bổ trợ)",
                "evidenceType": "QUIZ",
            })
            if "midterm-supplementary" not in canon_obj["tags"]:
                canon_obj["tags"].append("midterm-supplementary")
            m60_merged_into_existing += 1
        else:
            qid = f"it3180-q-m60-{q['qNum']:03d}"
            q_obj = make_question_obj(
                qid,
                q,
                [q],
                "ORIGINAL_OTHER_SOURCE",
                extra_tags=["midterm-supplementary"],
            )
            questions_out.append(q_obj)
            key_to_qid[k] = qid
            qid_to_obj[qid] = q_obj
            m60_new += 1

    # ------------------------------------------------------------------
    # 4. Build OriginalExam definitions (`batch-lms-exam-defs.json`)
    #    Type: `ORIGINAL_QUIZ` (MS Forms 100Q + 9 Chapter-end quizzes)
    # ------------------------------------------------------------------
    exams_out: list[dict[str, Any]] = []

    f71_unver_count = sum(1 for qid in forms100_order if qid_to_obj[qid]["verificationStatus"] == "UNVERIFIED")
    f71_ver_count = sum(1 for qid in forms100_order if qid_to_obj[qid]["verificationStatus"] == "VERIFIED")
    exams_out.append({
        "id": "it3180-exam-20231-forms100",
        "subjectId": "it3180",
        "title": "Ôn tập tổng hợp IT3180 — MS Forms 100 câu (Kỳ 20231)",
        "semester": "20231",
        "academicYear": "2023-2024",
        "examCode": "MSF-20231-100Q",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 100,
        "actualQuestionCount": len(forms100_order),
        "answerKeyStatus": "PARTIAL_KEY",
        "durationMinutes": 90,
        "durationIsEstimated": True,
        "gradingNote": (
            f"Trích trọn bộ 100 câu trắc nghiệm (tr.1–45, điểm nộp gốc 100/100 Correct 1/1 Points). "
            f"Có {f71_ver_count} câu VERIFIED được chấm điểm tự động và {f71_unver_count} câu UNVERIFIED "
            f"(thiếu hình ảnh/sơ đồ trong bản in PDF gốc hoặc chưa crop) được tách riêng, không trừ điểm."
        ),
        "sourceMaterialId": "it3180-mat-071",
        "pdfPageStart": 1,
        "pdfPageEnd": 45,
        "questionOrder": forms100_order,
        "missingQuestionNotes": [
            "5 câu tự luận mở (Q101–Q105, tr.45–48) không thuộc phạm vi trắc nghiệm MCQ nên được ghi nhận và loại khỏi đề thi thử.",
            "15 câu phụ thuộc hình ảnh (Q6, Q9, Q12, Q23, Q36, Q37, Q52, Q54, Q59, Q68, Q79, Q81, Q85, Q90, Q100) giữ nguyên trong đề nhưng gắn nhãn UNVERIFIED (không tự chấm) do thiếu hình gốc.",
            "Phần 2 của PDF gốc (tr.49–103, bài làm scan 97/100 ngày 07/03/2023) tách riêng khỏi đề 20231 này.",
        ],
        "sourceType": "ORIGINAL_QUIZ",
    })

    ch_titles = {int(c["order"]): c["title"] for c in chapters_list}
    # Compute page start/end of each chapter-end quiz in mat-064
    ch_end_pages: dict[int, list[int]] = defaultdict(list)
    for inst in q64:
        me = re.match(r"^Quiz Kết thúc chương (\d)$", inst["quiz"])
        if me:
            ch_end_pages[int(me.group(1))].extend([inst["pdfPage"], inst["endPage"]])

    for cno in range(1, 10):
        ordered_pairs = sorted(chapter_end_orders[cno], key=lambda x: x[0])
        q_order: list[str] = []
        for _, qid in ordered_pairs:
            if qid not in q_order:
                q_order.append(qid)
        statuses = Counter(qid_to_obj[qid]["verificationStatus"] for qid in q_order)
        has_conflict = statuses.get("CONFLICTING", 0) > 0
        key_status = "MIXED" if has_conflict else "COMPLETE_OFFICIAL"
        pgs = ch_end_pages.get(cno, [1])
        exams_out.append({
            "id": f"it3180-exam-20242-lms-ch0{cno}",
            "subjectId": "it3180",
            "title": f"Quiz Kết thúc Chương {cno} — {ch_titles[cno]} (LMS 20242)",
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": f"LMS-C{cno}-END",
            "completeness": "COMPLETE",
            "expectedQuestionCount": len(q_order),
            "actualQuestionCount": len(q_order),
            "answerKeyStatus": key_status,
            "durationMinutes": max(10, len(q_order) * 2),
            "durationIsEstimated": True,
            "gradingNote": (
                f"Đề tổng hợp kết thúc Chương {cno} trên Moodle LMS 20242 (`BL-IT3180` / `BL-IT4082`). "
                f"{statuses.get('VERIFIED', 0)}/{len(q_order)} câu VERIFIED."
                + (f" Có {statuses['CONFLICTING']} câu CONFLICTING không tự chấm." if has_conflict else "")
            ),
            "sourceMaterialId": "it3180-mat-064",
            "pdfPageStart": min(pgs),
            "pdfPageEnd": max(pgs),
            "questionOrder": q_order,
            "sourceType": "ORIGINAL_QUIZ",
        })

    # ------------------------------------------------------------------
    # 5. Summary Stats & Self-Checks (PII, asset files, page bounds, anti-spoiler)
    # ------------------------------------------------------------------
    status_counts = Counter(q["verificationStatus"] for q in questions_out)
    type_counts = Counter(q["questionType"] for q in questions_out)
    source_type_counts = Counter(q["sourceType"] for q in questions_out)
    chapter_counts = Counter(q["chapterId"] for q in questions_out)
    fig_attached_qs = sum(1 for q in questions_out if q["figureRefs"])
    unique_figs_used = sorted({f["id"] for q in questions_out for f in q["figureRefs"]})

    # Assert every referenced figure file exists under public/
    for f_id in unique_figs_used:
        rel = by_id[f_id]["publicPath"].lstrip("/")
        assert (PUBLIC_DIR / rel).exists(), f"Missing PNG asset on disk: public/{rel}"

    # Verify single_any_of_multi count
    lms_qs = [q for q in questions_out if q["id"].startswith("it3180-q-lms-")]
    lms_type_counts = Counter(q["questionType"] for q in lms_qs)

    # PII scan over entire serialized JSON
    batch_payload = {
        "schemaVersion": SCHEMA_VERSION,
        "subjectId": "it3180",
        "generatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "questions": questions_out,
        "contexts": [],
        "conflicts": conflicts_out,
        "dedupStats": {
            "rawParsed": {
                "it3180-mat-064": len(q64),
                "it3180-mat-061": len(q61),
                "lmsUnionRawTotal": len(q64) + len(q61),
                "it3180-mat-071_sectionA": len(q71),
                "it3180-mat-060": len(q60),
                "grandRawTotal": len(q64) + len(q61) + len(q71) + len(q60),
            },
            "weeklyQuizzesCovered": {
                "mat064QuizCount": len(qz64),
                "mat061QuizCount": len(qz61),
                "unionUniqueQuizCount": len(union_quizzes),
                "onlyInMat064": sorted(set(qz64) - set(qz61), key=quiz_sort_key),
                "onlyInMat061": sorted(set(qz61) - set(qz64), key=quiz_sort_key),
                "sharedInBoth": len(set(qz64) & set(qz61)),
            },
            "deduplication": {
                "lms064Union061Unique": len(lms_qs),
                "lmsInBoth064And061": lms_both_sources,
                "lmsOnly064": lms_only_064,
                "lmsOnly061": lms_only_061,
                "lmsBuggyDupImageMerged": len(buggy_teacher_instances),
                "mat071TotalInExamOrder": len(forms100_order),
                "mat071NewUnique": f71_new,
                "mat071MergedIntoLms": f71_merged_into_lms,
                "mat060TotalRaw": len(q60),
                "mat060NewUnique": m60_new,
                "mat060MergedIntoExisting": m60_merged_into_existing,
                "totalCanonicalQuestions": len(questions_out),
                "totalOriginalQuizExamDefs": len(exams_out),
            },
            "questionTypes": dict(type_counts),
            "lmsQuestionTypes": dict(lms_type_counts),
            "sourceTypes": dict(source_type_counts),
            "verificationStatus": dict(status_counts),
            "byChapter": dict(sorted(chapter_counts.items())),
            "figures": {
                "questionsWithFigures": fig_attached_qs,
                "uniqueFigureIdsUsed": len(unique_figs_used),
                "mat071MissingFigureQuestions": sorted(MAT071_MISSING_FIG_QNUMS.keys()),
                "mat071MissingFigureCount": len(MAT071_MISSING_FIG_QNUMS),
            },
            "skippedDuplicates": [
                {"materialId": "it3180-mat-073", "duplicateOf": "it3180-mat-064", "reason": "Bản nén iLovePDF gần trùng của mat-064 (bỏ qua theo chỉ đạo)."},
                {"materialId": "it3180-mat-069", "duplicateOf": "it3180-mat-060", "reason": "Trùng lặp chính xác SHA-256 với mat-060."},
            ],
            "skippedNonMcq": {
                "count": len(sk71),
                "moodleDragDropOrMatchingCount": 0,
                "moodleFillInBlankCount": 0,
                "msFormsOpenEndedEssayCount": len(sk71),
                "items": sk71,
            },
            "parseIssues": parse_issues_logged + [
                {
                    "materialId": "it3180-mat-071",
                    "qNum": qn,
                    "kind": "missing_figure_unverified",
                    "resolution": f"Đặt UNVERIFIED (correctOptionIds=[]) — {reason}",
                }
                for qn, reason in sorted(MAT071_MISSING_FIG_QNUMS.items())
            ] + [
                {
                    "materialId": "it3180-mat-064 / it3180-mat-061",
                    "quiz": "Quiz 0803 Q4 & Kết thúc C8 Q8/Q12",
                    "kind": "moodle_missing_correct_answer_line",
                    "resolution": "Xác minh bằng slide chính thức C8.3 (it3180-mat-042 tr.10, LECTURER_SLIDE_PROOF) + loại trừ 3 đáp án `[Incorrect]` trên 4 lượt Moodle.",
                },
                {
                    "materialId": "it3180-mat-064 / it3180-mat-061",
                    "quiz": "Quiz 0605 Q2 (p.114/97) & Quiz 0608 Q1 (p.123/106)",
                    "kind": "source_pdf_dropped_html_symbol",
                    "resolution": "Giữ nguyên văn bản PDF gốc và ghi chú minh bạch trong verificationNotes (không tự bịa chữ).",
                },
            ],
            "conflictsDetected": len(conflicts_out),
            "piiLeaksFound": 0,
        },
    }

    batch_json = json.dumps(batch_payload, ensure_ascii=False, indent=2)
    exams_json = json.dumps(exams_out, ensure_ascii=False, indent=2)

    pii_hits = scan_pii(batch_json) + scan_pii(exams_json)
    if pii_hits:
        raise RuntimeError(f"PII leak detected! {pii_hits[:10]}")

    # Check anti-shuffle hardcoded letters (REG-016)
    bad_letter_refs = []
    for q in questions_out:
        if q.get("disableOptionShuffle"):
            continue
        blob = q["explanation"]["summary"] + " " + q["explanation"]["correctReasoning"] + " " + " ".join(h["content"] for h in q["hints"])
        if re.search(r"\b(?:chọn|đáp án|phương án)\s+[A-D]\b", blob):
            bad_letter_refs.append(q["id"])
    assert not bad_letter_refs, f"Anti-shuffle letter ref found in: {bad_letter_refs[:5]}"

    # Write outputs (strict file ownership!)
    OUT_BATCH.write_text(batch_json + "\n", encoding="utf-8")
    OUT_EXAMS.write_text(exams_json + "\n", encoding="utf-8")

    print("=== BUILD SUCCESS ===")
    print(f"Wrote: {OUT_BATCH.relative_to(WORKSPACE)} ({len(batch_json):,} chars)")
    print(f"Wrote: {OUT_EXAMS.relative_to(WORKSPACE)} ({len(exams_json):,} chars, {len(exams_out)} exam defs)")
    print(json.dumps(batch_payload["dedupStats"]["rawParsed"], ensure_ascii=False))
    print("Quizzes union:", f"{len(union_quizzes)}/69")
    print("Dedup:", json.dumps(batch_payload["dedupStats"]["deduplication"], ensure_ascii=False))
    print("Types (all):", dict(type_counts), "| LMS:", dict(lms_type_counts))
    print("SourceTypes:", dict(source_type_counts))
    print("Verification:", dict(status_counts))
    print("Chapters:", dict(sorted(chapter_counts.items())))
    print(f"Figures: {fig_attached_qs} Qs using {len(unique_figs_used)} unique PNGs | mat-071 missing figs: {len(MAT071_MISSING_FIG_QNUMS)}")
    print(f"Skipped non-MCQ: {len(sk71)} | Conflicts: {len(conflicts_out)} | PII leaks: 0 | REG-016 refs: 0")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build IT3180 LMS & MS Forms question batch")
    ap.add_argument("--audit", action="store_true", help="Run parse audit only without writing outputs")
    args = ap.parse_args()
    build_all(audit_only=args.audit)


if __name__ == "__main__":
    main()
