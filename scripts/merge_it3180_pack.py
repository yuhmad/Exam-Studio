#!/opt/anaconda3/bin/python3
"""Exam Studio v1.0.0 — IT3180 (CNPM) Subject Pack Smart Merger.

Pure Python standard library (`/opt/anaconda3/bin/python3`).
Merges IT3180 official-exam and LMS-quiz question/exam batches into
schema-compliant `contexts.json`, `questions.json`, `exams.json`, and
`manifest.json` matching `src/core/schemas/content.schema.ts`, while keeping
existing `chapters.json`, `lessons.json`, `cheatsheets.json`, `flashcards.json`,
and `materials.json` strictly READ-ONLY.

Key Guarantees:
  - Smart dedup key = (normalizedStem, sortedNormalizedOptionTexts, tuple(figureBasenames))
    (extended with normalized codeBlock / tableData / context figure signature when present)
    so generic stems sharing different figures or option sets are NEVER collapsed.
  - Canonical winner priority:
      OFFICIAL_KEY > EMBEDDED_LMS_KEY > LECTURER_SLIDE_PROOF (= TEXTBOOK_OR_MATH_PROOF)
      > COMMUNITY_OR_STUDENT_KEY > INDEPENDENT_SOLVE > CONFLICTING_SOURCES > NO_KEY_AVAILABLE
    tie-broken by verificationStatus, sourceType, and richer `explanation.correctReasoning`.
  - Remaps merged duplicate question IDs inside ALL `OriginalExam.questionOrder` arrays
    preserving exact order, and rejects ANY `GENERATED_PRACTICE` inside original exams.
  - Auto-downgrades cross-batch key disagreements (comparing normalized option TEXT sets,
    invariant to shuffled option labels/IDs) to `verificationStatus: "CONFLICTING"`,
    `answerProvenance.basis: "CONFLICTING_SOURCES"`, with `competingAnswers` (>= 2),
    and logs details to `.work/it3180/merge-conflicts.json`.
  - Safely strips stray zero-width chars (U+200C, U+200B, U+FEFF) and repairs known
    pdfTeX Vietnamese missing-space kerning artifacts while preserving URLs, fenced/inline
    code blocks, KaTeX math (`$...$` / `$$...$$`), loanwords, and English terms.

Usage:
  /opt/anaconda3/bin/python3 scripts/merge_it3180_pack.py --self-test
  /opt/anaconda3/bin/python3 scripts/merge_it3180_pack.py --dry-run
  /opt/anaconda3/bin/python3 scripts/merge_it3180_pack.py \\
    --official .work/it3180/batch-official-exams.json \\
    --official-exams .work/it3180/batch-official-exam-defs.json \\
    --lms .work/it3180/batch-lms-quizzes.json \\
    --lms-exams .work/it3180/batch-lms-exam-defs.json \\
    --out-dir public/packs/it3180
"""

from __future__ import annotations

import argparse
import copy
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
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SUBJECT_ID = "it3180"
COURSE_CODE = "IT3180"
SCHEMA_VERSION = "1.0.0"

STABLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\ufeff\u00ad]")
WS_RE = re.compile(r"\s+")

# Canonical winner ranking
BASIS_PRIORITY: Dict[str, int] = {
    "OFFICIAL_KEY": 6,
    "EMBEDDED_LMS_KEY": 5,
    "LECTURER_SLIDE_PROOF": 4,
    "TEXTBOOK_OR_MATH_PROOF": 4,
    "COMMUNITY_OR_STUDENT_KEY": 3,
    "INDEPENDENT_SOLVE": 2,
    "CONFLICTING_SOURCES": 1,
    "NO_KEY_AVAILABLE": 0,
}
VERIFICATION_PRIORITY: Dict[str, int] = {
    "VERIFIED": 3,
    "PROVISIONAL": 2,
    "CONFLICTING": 1,
    "UNVERIFIED": 0,
}
SOURCE_TYPE_PRIORITY: Dict[str, int] = {
    "ORIGINAL_FINAL_EXAM": 4,
    "ORIGINAL_QUIZ": 3,
    "ORIGINAL_OTHER_SOURCE": 2,
    "ADAPTED_SOURCE": 1,
    "GENERATED_PRACTICE": 0,
}

ALL_VERIFICATION_STATUSES = ("VERIFIED", "PROVISIONAL", "CONFLICTING", "UNVERIFIED")
ALL_SOURCE_TYPES = (
    "ORIGINAL_FINAL_EXAM",
    "ORIGINAL_QUIZ",
    "ORIGINAL_OTHER_SOURCE",
    "ADAPTED_SOURCE",
    "GENERATED_PRACTICE",
)

# ---------------------------------------------------------------------------
# Safe Vietnamese pdfTeX Kerning & Zero-Width Text Cleaner
# ---------------------------------------------------------------------------

# Protected markdown/URL/math segments that must NEVER be touched by kerning fixes
PROTECTED_SPAN_RE = re.compile(
    r"(```[\s\S]*?```"        # fenced code block
    r"|`[^`\n]+`"             # inline code span
    r"|\$\$[\s\S]*?\$\$"      # display KaTeX
    r"|\$(?!\s*\d[\d,.]*(?:\s|$))[^$\n]+?\$"  # inline KaTeX (skip bare $10 currency)
    r"|https?://[^\s)\]>\"']+"  # URLs
    r"|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})"  # emails (if placeholder)
)

# Explicit curated closed-syllable & multi-syllable broken pairs from pdfTeX T5 dumps
KNOWN_BROKEN_PAIRS: List[Tuple[str, str]] = [
    # High-frequency exact broken pairs observed in IT3180 AMC/LaTeX PDFs (076/080)
    ("công nghệphần mềm", "công nghệ phần mềm"),
    ("một sốloại", "một số loại"),
    ("một sốlượng", "một số lượng"),
    ("mộtsố", "một số"),
    ("sởdữliệu", "sở dữ liệu"),
    ("dữliệu", "dữ liệu"),
    ("sửdụng", "sử dụng"),
    ("hệthống", "hệ thống"),
    ("hệđiều hành", "hệ điều hành"),
    ("hệđiều", "hệ điều"),
    ("kếthừa", "kế thừa"),
    ("xửlý", "xử lý"),
    ("kỹthuật", "kỹ thuật"),
    ("khảnăng", "khả năng"),
    ("mởrộng", "mở rộng"),
    ("sốlượng", "số lượng"),
    ("bộphận", "bộ phận"),
    ("nghệphần", "nghệ phần"),
    ("phầnmềm", "phần mềm"),
    ("côngnghệ", "công nghệ"),
    ("chươngtrình", "chương trình"),
    ("thửnghiệm", "thử nghiệm"),
    ("tựđộng", "tự động"),
    ("bổsung", "bổ sung"),
    ("ngữpháp", "ngữ pháp"),
    ("ngữnghĩa", "ngữ nghĩa"),
    ("ngữlập", "ngữ lập"),
    ("phụthuộc", "phụ thuộc"),
    ("cụthể", "cụ thể"),
    ("thứtự", "thứ tự"),
    ("đồthị", "đồ thị"),
    ("đồlớp", "đồ lớp"),
    ("đồtrình", "đồ trình"),
    ("biểuđồ", "biểu đồ"),
    ("chỗtrống", "chỗ trống"),
    ("giữnguyên", "giữ nguyên"),
    ("trảlời", "trả lời"),
    ("hỗtrợ", "hỗ trợ"),
    ("thủcông", "thủ công"),
    ("phổbiến", "phổ biến"),
    ("cốđịnh", "cố định"),
    ("dễđọc", "dễ đọc"),
    ("dễbảo", "dễ bảo"),
    ("dễquản", "dễ quản"),
    ("độtin", "độ tin"),
    ("độrủi", "độ rủi"),
    ("độphức", "độ phức"),
    ("độchi", "độ chi"),
    ("thếnào", "thế nào"),
    ("tốnào", "tố nào"),
    ("kếnào", "kế nào"),
    ("độnào", "độ nào"),
    ("trịnào", "trị nào"),
    ("trịđầu", "trị đầu"),
    ("trịtrung", "trị trung"),
    ("trịcốt", "trị cốt"),
    ("bịchậm", "bị chậm"),
    ("bịxóa", "bị xóa"),
    ("bịxoá", "bị xoá"),
    ("bịhuỷ", "bị huỷ"),
    ("bịhủy", "bị hủy"),
    ("bịchuyển", "bị chuyển"),
    ("bịtrì", "bị trì"),
    ("bịkhác", "bị khác"),
    ("bịvi", "bị vi"),
    ("thụhưởng", "thụ hưởng"),
    ("tảnguyên", "tả nguyên"),
    ("tảchi", "tả chi"),
    ("tảđiều", "tả điều"),
    ("tảchính", "tả chính"),
    ("thểgiao", "thể giao"),
    ("thểđược", "thể được"),
    ("thểthực", "thể thực"),
    ("thểsử", "thể sử"),
    ("thểcùng", "thể cùng"),
    ("thểghi", "thể ghi"),
    ("thểthao", "thể thao"),
    ("thểgiải", "thể giải"),
    ("thểcó", "thể có"),
    ("thểtrong", "thể trong"),
    ("thểsau", "thể sau"),
    ("thểkhông", "thể không"),
    ("thểthiếu", "thể thiếu"),
    ("thểthường", "thể thường"),
    ("thểcủa", "thể của"),
    ("thửgiao", "thử giao"),
    ("thửtương", "thử tương"),
    ("thửtừng", "thử từng"),
    ("thửliên", "thử liên"),
    ("thửcần", "thử cần"),
    ("thửnày", "thử này"),
    ("thửvà", "thử và"),
    ("thửthủ", "thử thủ"),
    ("thửtất", "thử tất"),
    ("thửtính", "thử tính"),
    ("thửtự", "thử tự"),
    ("sẽthực", "sẽ thực"),
    ("sẽđược", "sẽ được"),
    ("sẽtham", "sẽ tham"),
    ("sẽtự", "sẽ tự"),
    ("đểthực", "để thực"),
    ("đểmô", "để mô"),
    ("đểlàm", "để làm"),
    ("đểnhận", "để nhận"),
    ("đểgiải", "để giải"),
    ("đểtruy", "để truy"),
    ("đểđánh", "để đánh"),
    ("đểquản", "để quản"),
    ("đểtrả", "để trả"),
    ("đểtự", "để tự"),
    ("đểdễ", "để dễ"),
    ("cảcác", "cả các"),
    ("bỏcác", "bỏ các"),
    ("từcác", "từ các"),
    ("kếcác", "kế các"),
    ("tựcác", "tự các"),
    ("từkhách", "từ khách"),
    ("từđầu", "từ đầu"),
    ("từsơ", "từ sơ"),
    ("tựvẽ", "tự vẽ"),
    ("vẽđồ", "vẽ đồ"),
    ("vẽtheo", "vẽ theo"),
    ("vẽthông", "vẽ thông"),
    ("sựtham", "sự tham"),
    ("sựkhác", "sự khác"),
    ("sựtương", "sự tương"),
    ("sựhỗ", "sự hỗ"),
    ("sựphụ", "sự phụ"),
    ("chếsự", "chế sự"),
    ("chẽkhiến", "chẽ khiến"),
    ("chỉcần", "chỉ cần"),
    ("chỉsử", "chỉ sử"),
    ("vụliên", "vụ liên"),
    ("vụcủa", "vụ của"),
    ("vụlà", "vụ là"),
    ("hệgiao", "hệ giao"),
    ("hệtoàn", "hệ toàn"),
    ("hệgiữa", "hệ giữa"),
    ("hệtừ", "hệ từ"),
    ("bộhệ", "bộ hệ"),
    ("kếgiao", "kế giao"),
    ("kếphần", "kế phần"),
    ("kếchương", "kế chương"),
    ("kếvà", "kế và"),
    ("cụphát", "cụ phát"),
    ("cụphổ", "cụ phổ"),
    ("khảđiều", "khả điều"),
    ("sốđối", "số đối"),
    ("sốloại", "số loại"),
    ("đềlớn", "đề lớn"),
    ("đềvề", "đề về"),
    ("vềđộ", "về độ"),
    ("ởcấp", "ở cấp"),
    ("đồdưới", "đồ dưới"),
    ("đồtrường", "đồ trường"),
    ("nghệmới", "nghệ mới"),
    ("trợtừ", "trợ từ"),
    ("tựthực", "tự thực"),
    ("tựtrao", "tự trao"),
    ("tựlệnh", "tự lệnh"),
    ("hệAggregation", "hệ Aggregation"),
    ("đồUML", "đồ UML"),
    ("thịCFG", "thị CFG"),
    ("từremote", "từ remote"),
    ("bịmobile", "bị mobile"),
    ("chỉproduct", "chỉ product"),
    ("sửcommit", "sử commit"),
    ("thểcheck", "thể check"),
    ("Đểcompiler", "Để compiler"),
    ("đểcompiler", "để compiler"),
    ("từX", "từ X"),
    ("từA", "từ A"),
    ("từB", "từ B"),
    ("từW", "từ W"),
]

# Precompile combined single-pass replacement regexes (longest first, ~50x faster on 4+ MB packs)
def _build_pair_lookup(
    pairs: Sequence[Tuple[str, str]]
) -> Tuple[Optional[re.Pattern[str]], Dict[str, str], Optional[re.Pattern[str]], Dict[str, str]]:
    cs_map: Dict[str, str] = {}
    ci_map: Dict[str, str] = {}
    for bad, good in sorted(pairs, key=lambda kv: -len(kv[0])):
        if any(ch.isupper() for ch in bad):
            cs_map.setdefault(bad, good)
        else:
            ci_map.setdefault(bad.lower(), good)
    cs_pat = (
        re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(cs_map, key=len, reverse=True)) + r")(?!\w)")
        if cs_map
        else None
    )
    ci_pat = (
        re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(ci_map, key=len, reverse=True)) + r")", re.IGNORECASE)
        if ci_map
        else None
    )
    return cs_pat, cs_map, ci_pat, ci_map


CS_PAIR_RE, CS_PAIR_MAP, CI_PAIR_RE, CI_PAIR_MAP = _build_pair_lookup(KNOWN_BROKEN_PAIRS)

# Extra safe pass ONLY for curated Vietnamese open toned syllables concatenated
# directly before an UPPERCASE ASCII identifier (e.g. `sơ đồERD`, `hệMVC`, `mãASCII`).
# IMPORTANT: MUST stay case-sensitive so `[A-Z]` NEVER matches lowercase Vietnamese codas (`sống`, `chỉnh`)!
_VN_OPEN_PREFIXES = (
    "đồ", "hệ", "thị", "mã", "từ", "bộ", "để", "sử", "xử", "về", "vẽ",
    "chỉ", "cụ", "dữ", "kế", "bị", "số", "độ", "thể", "thử", "vụ", "tả",
    "ngữ", "phụ", "tự", "kỹ",
)
_VN_OPEN_ALT = "|".join(
    sorted(
        {p for p in _VN_OPEN_PREFIXES} | {p[0].upper() + p[1:] for p in _VN_OPEN_PREFIXES},
        key=len,
        reverse=True,
    )
)
VN_OPEN_BEFORE_UPPER_RE = re.compile(
    rf"(?<!\w)({_VN_OPEN_ALT})(?=[A-Z]{{2,}}\b|[A-Z][a-z]{{2,}}\b)"
)


def _match_case_replacement(matched: str, replacement: str) -> str:
    if any(ch.isupper() for ch in replacement):
        return replacement
    if matched.isupper():
        return replacement.upper()
    if matched and matched[0].isupper():
        return replacement[0].upper() + replacement[1:]
    return replacement


def clean_plain_segment(segment: str) -> Tuple[str, int]:
    """Fix zero-width characters & known pdfTeX Vietnamese missing-space pairs in plain text."""
    fixes = 0
    s, zw_count = ZERO_WIDTH_RE.subn("", segment)
    fixes += zw_count

    # Up to 3 passes so chained pairs like `sởdữliệu` or `thểsửdụng` resolve completely
    for _ in range(3):
        prev = s
        if CS_PAIR_RE is not None:
            s, n = CS_PAIR_RE.subn(lambda m: CS_PAIR_MAP[m.group(1)], s)
            fixes += n
        if CI_PAIR_RE is not None:
            s, n = CI_PAIR_RE.subn(
                lambda m: _match_case_replacement(m.group(1), CI_PAIR_MAP[m.group(1).lower()]),
                s,
            )
            fixes += n
        s, nu = VN_OPEN_BEFORE_UPPER_RE.subn(r"\1 ", s)
        fixes += nu
        if s == prev:
            break
    return s, fixes


def clean_text(text: str) -> Tuple[str, int]:
    """Normalize NFC, strip zero-width chars, fix known pdfTeX pairs outside code/URLs/KaTeX."""
    if not isinstance(text, str) or not text:
        return text, 0
    nfc = unicodedata.normalize("NFC", text)
    parts = PROTECTED_SPAN_RE.split(nfc)
    total_fixes = 0
    for i in range(0, len(parts), 2):
        cleaned, n = clean_plain_segment(parts[i])
        parts[i] = cleaned
        total_fixes += n
    # Also strip invisible zero-width inside non-fenced parts if stray BOM sneaked in
    for i in range(1, len(parts), 2):
        if parts[i].startswith("\ufeff"):
            parts[i] = parts[i].lstrip("\ufeff")
            total_fixes += 1
    return "".join(parts), total_fixes


def clean_question_text_fields(q: Dict[str, Any]) -> int:
    """Clean text fields of a question in-place; returns count of replacements applied."""
    fixes = 0
    if isinstance(q.get("stem"), str):
        q["stem"], n = clean_text(q["stem"])
        fixes += n
    for opt in q.get("options", []):
        if isinstance(opt, dict) and isinstance(opt.get("text"), str):
            opt["text"], n = clean_text(opt["text"])
            fixes += n
    exp = q.get("explanation")
    if isinstance(exp, dict):
        for k in ("summary", "correctReasoning", "keyTakeaway"):
            if isinstance(exp.get(k), str):
                exp[k], n = clean_text(exp[k])
                fixes += n
        for k in ("calculationSteps", "commonPitfalls"):
            if isinstance(exp.get(k), list):
                cleaned_list = []
                for item in exp[k]:
                    if isinstance(item, str):
                        ci, n = clean_text(item)
                        fixes += n
                        cleaned_list.append(ci)
                    else:
                        cleaned_list.append(item)
                exp[k] = cleaned_list
    opt_exp = q.get("optionExplanations")
    if isinstance(opt_exp, dict):
        for ok, ov in list(opt_exp.items()):
            if isinstance(ov, str):
                opt_exp[ok], n = clean_text(ov)
                fixes += n
    for hint in q.get("hints", []):
        if isinstance(hint, dict):
            for hk in ("title", "content"):
                if isinstance(hint.get(hk), str):
                    hint[hk], n = clean_text(hint[hk])
                    fixes += n
    prov = q.get("answerProvenance")
    if isinstance(prov, dict):
        if isinstance(prov.get("verificationNotes"), str):
            prov["verificationNotes"], n = clean_text(prov["verificationNotes"])
            fixes += n
        for ca in prov.get("competingAnswers") or []:
            if isinstance(ca, dict) and isinstance(ca.get("rationale"), str):
                ca["rationale"], n = clean_text(ca["rationale"])
                fixes += n
    return fixes


# ---------------------------------------------------------------------------
# Normalization & Smart Dedup Keys
# ---------------------------------------------------------------------------

PUNCT_NORM_RE = re.compile(r"[^\w\s]", re.UNICODE)

# Safe Vietnamese old/new tone-placement & common source-typo normalization (comparison key ONLY)
VN_DEDUP_ORTHO_MAP: Dict[str, str] = {
    "taọ": "tạo",
    "hoà": "hòa",
    "hoá": "hóa",
    "khoá": "khóa",
    "xoá": "xóa",
    "toà": "tòa",
    "toàn": "toàn",
    "thuỷ": "thủy",
    "huỷ": "hủy",
    "tuỳ": "tùy",
    "kĩ": "kỹ",
    "lí": "lý",
    "mĩ": "mỹ",
    "tỉ": "tỷ",
    "qui": "quy",
}
VN_DEDUP_ORTHO_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in VN_DEDUP_ORTHO_MAP) + r")\b"
)


def normalize_for_dedup(text: str) -> str:
    """Normalize text for semantic-identical dedup comparison (keeps Vietnamese diacritics!)."""
    s, _ = clean_text(text or "")
    s = s.lower().strip()
    # Collapse leading question/option numbering boilerplate like "Câu 12:" if accidentally present
    s = re.sub(r"^(?:câu|question)\s+\d+\s*[:.)\-]\s*", "", s)
    s = PUNCT_NORM_RE.sub(" ", s)
    s = VN_DEDUP_ORTHO_RE.sub(lambda m: VN_DEDUP_ORTHO_MAP[m.group(1)], s)
    s = WS_RE.sub(" ", s).strip()
    return s


def figure_basename(fig: Dict[str, Any]) -> str:
    """Extract normalized lowercase basename of figureRef.src."""
    src = str(fig.get("src", "") or "").split("?", 1)[0].split("#", 1)[0].strip()
    return os.path.basename(src).lower() if src else ""


def extract_figure_signature(
    q: Dict[str, Any], context_map: Dict[str, Dict[str, Any]]
) -> Tuple[str, ...]:
    """Sorted tuple of figure basenames on question (+ linked sharedContext if any)."""
    names: List[str] = []
    for fg in q.get("figureRefs") or []:
        if isinstance(fg, dict):
            bn = figure_basename(fg)
            if bn:
                names.append(bn)
    ctx_id = q.get("sharedContextId")
    if ctx_id and ctx_id in context_map:
        ctx = context_map[ctx_id]
        for fg in ctx.get("figureRefs") or []:
            if isinstance(fg, dict):
                bn = figure_basename(fg)
                if bn:
                    names.append(f"ctx:{bn}")
        # If shared context has distinct body text without figure, include normalized title+body
        if not ctx.get("figureRefs"):
            ctx_sig = normalize_for_dedup(f"{ctx.get('title', '')} {ctx.get('body', '')}")
            if ctx_sig:
                names.append(f"ctxtext:{ctx_sig[:120]}")
    # Include codeBlock / tableData signatures so generic stems referencing different code/tables never collide
    cb = q.get("codeBlock")
    if isinstance(cb, dict) and cb.get("code"):
        names.append("code:" + WS_RE.sub(" ", str(cb["code"]).strip()))
    td = q.get("tableData")
    if isinstance(td, dict) and td.get("rows") is not None:
        names.append("table:" + json.dumps([td.get("headers", []), td.get("rows", [])], ensure_ascii=False))
    return tuple(sorted(names))


def compute_dedup_key(
    q: Dict[str, Any], context_map: Dict[str, Dict[str, Any]]
) -> Tuple[str, Tuple[str, ...], Tuple[str, ...]]:
    """Smart dedup key = (normalizedStem, sortedNormalizedOptionTexts, tuple(figureBasenames))."""
    norm_stem = normalize_for_dedup(str(q.get("stem", "")))
    opt_texts = tuple(
        sorted(normalize_for_dedup(str(o.get("text", ""))) for o in (q.get("options") or []) if isinstance(o, dict))
    )
    fig_sig = extract_figure_signature(q, context_map)
    return (norm_stem, opt_texts, fig_sig)


def winner_rank_key(q: Dict[str, Any], order_index: int) -> Tuple[int, int, int, int, int, int, int]:
    """Higher tuple wins canonical selection."""
    prov = q.get("answerProvenance") or {}
    basis = str(prov.get("basis", "NO_KEY_AVAILABLE"))
    vstat = str(q.get("verificationStatus", "UNVERIFIED"))
    stype = str(q.get("sourceType", "GENERATED_PRACTICE"))
    exp = q.get("explanation") or {}
    reasoning_len = len(str(exp.get("correctReasoning", "")).strip())
    opt_exp = q.get("optionExplanations") or {}
    non_empty_opt_exp = sum(1 for v in opt_exp.values() if isinstance(v, str) and v.strip())
    hints_count = len(q.get("hints") or [])
    return (
        BASIS_PRIORITY.get(basis, 0),
        VERIFICATION_PRIORITY.get(vstat, 0),
        SOURCE_TYPE_PRIORITY.get(stype, 0),
        reasoning_len,
        non_empty_opt_exp,
        hints_count,
        -order_index,
    )


def option_text_by_id(q: Dict[str, Any]) -> Dict[str, str]:
    return {
        str(o["id"]): normalize_for_dedup(str(o.get("text", "")))
        for o in (q.get("options") or [])
        if isinstance(o, dict) and "id" in o
    }


def option_id_by_text(q: Dict[str, Any]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    for o in q.get("options") or []:
        if isinstance(o, dict) and "id" in o:
            nt = normalize_for_dedup(str(o.get("text", "")))
            mapping.setdefault(nt, str(o["id"]))
    return mapping


def normalized_answer_text_set(q: Dict[str, Any]) -> Tuple[str, ...]:
    id_to_txt = option_text_by_id(q)
    return tuple(sorted(id_to_txt[cid] for cid in (q.get("correctOptionIds") or []) if cid in id_to_txt))


def build_source_label(q: Dict[str, Any], batch_tag: str) -> str:
    prov = q.get("answerProvenance") or {}
    basis = prov.get("basis", "UNKNOWN")
    srefs = q.get("sourceRefs") or []
    if srefs and isinstance(srefs[0], dict):
        sr = srefs[0]
        parts = [str(sr.get("materialId", batch_tag))]
        if sr.get("pdfPage") is not None:
            parts.append(f"p.{sr['pdfPage']}")
        if sr.get("originalQuestionNumber"):
            parts.append(f"Q{sr['originalQuestionNumber']}")
        return f"{' '.join(parts)} ({basis})"
    return f"{batch_tag}:{q.get('id', 'unknown')} ({basis})"


def primary_source_tuple(q: Dict[str, Any]) -> Tuple[Optional[str], Optional[int]]:
    prov = q.get("answerProvenance") or {}
    ps = prov.get("primarySource")
    if isinstance(ps, dict) and ps.get("materialId"):
        return str(ps["materialId"]), ps.get("pdfPage")
    srefs = q.get("sourceRefs") or []
    if srefs and isinstance(srefs[0], dict) and srefs[0].get("materialId"):
        return str(srefs[0]["materialId"]), srefs[0].get("pdfPage")
    return None, None


def merge_question_cluster(
    cluster: List[Tuple[int, str, Dict[str, Any]]]
) -> Tuple[Dict[str, Any], List[str], Optional[Dict[str, Any]]]:
    """Merge a cluster of identical-key questions into one canonical record.

    Returns (canonical_question, merged_duplicate_ids, conflict_log_entry_or_none).
    """
    if len(cluster) == 1:
        _, _, only_q = cluster[0]
        return copy.deepcopy(only_q), [], None

    ranked = sorted(cluster, key=lambda item: winner_rank_key(item[2], item[0]), reverse=True)
    _, win_batch, win_raw = ranked[0]
    winner = copy.deepcopy(win_raw)
    win_id = str(winner["id"])
    win_txt_to_id = option_id_by_text(winner)
    merged_ids = [str(q["id"]) for _, _, q in ranked[1:]]

    # 1. Union sourceRefs deduped by (materialId, pdfPage, originalQuestionNumber)
    seen_srefs: Set[Tuple[Any, Any, Any]] = set()
    merged_srefs: List[Dict[str, Any]] = []
    for _, _, q in ranked:
        for sr in q.get("sourceRefs") or []:
            if not isinstance(sr, dict):
                continue
            skey = (sr.get("materialId"), sr.get("pdfPage"), sr.get("originalQuestionNumber"))
            if skey not in seen_srefs:
                seen_srefs.add(skey)
                merged_srefs.append(copy.deepcopy(sr))
    winner["sourceRefs"] = merged_srefs

    # 2. Union originalExamRefs deduped by (examId, questionNumber)
    seen_erefs: Set[Tuple[Any, Any]] = set()
    merged_erefs: List[Dict[str, Any]] = []
    for _, _, q in ranked:
        for er in q.get("originalExamRefs") or []:
            if not isinstance(er, dict):
                continue
            ekey = (er.get("examId"), str(er.get("questionNumber", "")))
            if ekey not in seen_erefs:
                seen_erefs.add(ekey)
                merged_erefs.append(copy.deepcopy(er))
    winner["originalExamRefs"] = merged_erefs

    # 3. Union tags & relatedLessonIds preserving order
    seen_tags: Set[str] = set()
    merged_tags: List[str] = []
    seen_lessons: Set[str] = set()
    merged_lessons: List[str] = []
    for _, _, q in ranked:
        for tg in q.get("tags") or []:
            if isinstance(tg, str) and tg.strip() and tg not in seen_tags:
                seen_tags.add(tg)
                merged_tags.append(tg)
        for lid in q.get("relatedLessonIds") or []:
            if isinstance(lid, str) and lid.strip() and lid not in seen_lessons:
                seen_lessons.add(lid)
                merged_lessons.append(lid)
    winner["tags"] = merged_tags
    winner["relatedLessonIds"] = merged_lessons

    # 4. Merge non-empty optionExplanations (mapped via normalized option text!)
    win_opt_exp: Dict[str, str] = dict(winner.get("optionExplanations") or {})
    for _, _, q in ranked[1:]:
        q_id_to_txt = option_text_by_id(q)
        for oid, exp_txt in (q.get("optionExplanations") or {}).items():
            if not isinstance(exp_txt, str) or not exp_txt.strip():
                continue
            nt = q_id_to_txt.get(str(oid))
            if nt is None or nt not in win_txt_to_id:
                continue
            target_oid = win_txt_to_id[nt]
            existing = win_opt_exp.get(target_oid, "")
            if not existing.strip() or len(exp_txt.strip()) > len(existing.strip()):
                win_opt_exp[target_oid] = exp_txt.strip()
    winner["optionExplanations"] = win_opt_exp

    # 5. Merge hints if winner has fewer hints
    for _, _, q in ranked[1:]:
        if len(q.get("hints") or []) > len(winner.get("hints") or []):
            winner["hints"] = copy.deepcopy(q["hints"])

    # 6. Upgrade sourceType to ORIGINAL_FINAL_EXAM if any merged instance came from a final exam
    best_st = max(
        (str(q.get("sourceType", "GENERATED_PRACTICE")) for _, _, q in ranked),
        key=lambda st: SOURCE_TYPE_PRIORITY.get(st, 0),
    )
    winner["sourceType"] = best_st

    # 7. Cross-instance answer conflict detection (compare normalized option TEXT sets!)
    keyed_positions: Dict[Tuple[str, ...], Dict[str, Any]] = {}
    existing_competing_present = False

    def _register_position(
        norm_texts: Tuple[str, ...],
        source_label: str,
        mat_id: Optional[str],
        pdf_page: Optional[int],
        rationale: str,
        origin_qid: str,
        batch_tag: str,
    ) -> None:
        if not norm_texts:
            return
        mapped_ids = [win_txt_to_id[nt] for nt in norm_texts if nt in win_txt_to_id]
        if not mapped_ids:
            return
        mapped_ids = list(dict.fromkeys(mapped_ids))
        if norm_texts not in keyed_positions:
            entry: Dict[str, Any] = {
                "optionIds": mapped_ids,
                "sourceLabel": source_label[:200],
                "rationale": (rationale.strip() or f"Đáp án ghi nhận từ {source_label}.")[:1500],
                "_originQids": [origin_qid],
                "_batches": [batch_tag],
            }
            if mat_id:
                entry["materialId"] = mat_id
            if isinstance(pdf_page, int) and pdf_page >= 1:
                entry["pdfPage"] = pdf_page
            keyed_positions[norm_texts] = entry
        else:
            prev = keyed_positions[norm_texts]
            if origin_qid not in prev["_originQids"]:
                prev["_originQids"].append(origin_qid)
            if batch_tag not in prev["_batches"]:
                prev["_batches"].append(batch_tag)
            if source_label not in prev["sourceLabel"] and len(prev["sourceLabel"]) + len(source_label) + 3 <= 200:
                prev["sourceLabel"] = f"{prev['sourceLabel']}; {source_label}"
            if len(rationale.strip()) > len(prev["rationale"]):
                prev["rationale"] = rationale.strip()[:1500]

    for _, btag, q in ranked:
        vstat = str(q.get("verificationStatus", "UNVERIFIED"))
        prov = q.get("answerProvenance") or {}
        if vstat in ("VERIFIED", "PROVISIONAL") and (q.get("correctOptionIds") or []):
            ans_txts = normalized_answer_text_set(q)
            mat_id, pdf_page = primary_source_tuple(q)
            notes = str(prov.get("verificationNotes", "")).strip()
            reason = str((q.get("explanation") or {}).get("correctReasoning", "")).strip()
            rationale = f"{notes} — {reason}" if (notes and reason and notes not in reason) else (reason or notes)
            _register_position(
                ans_txts,
                build_source_label(q, btag),
                mat_id,
                pdf_page,
                rationale,
                str(q["id"]),
                btag,
            )
        elif vstat == "CONFLICTING" and isinstance(prov.get("competingAnswers"), list):
            existing_competing_present = True
            q_id_to_txt = option_text_by_id(q)
            for ca in prov["competingAnswers"]:
                if not isinstance(ca, dict):
                    continue
                ca_txts = tuple(sorted(q_id_to_txt[oid] for oid in (ca.get("optionIds") or []) if oid in q_id_to_txt))
                _register_position(
                    ca_txts,
                    str(ca.get("sourceLabel") or build_source_label(q, btag)),
                    ca.get("materialId"),
                    ca.get("pdfPage"),
                    str(ca.get("rationale") or ""),
                    str(q["id"]),
                    btag,
                )

    conflict_log: Optional[Dict[str, Any]] = None
    if len(keyed_positions) >= 2:
        competing_clean: List[Dict[str, Any]] = []
        for pos in keyed_positions.values():
            rec: Dict[str, Any] = {
                "optionIds": pos["optionIds"],
                "sourceLabel": pos["sourceLabel"],
                "rationale": pos["rationale"],
            }
            if "materialId" in pos:
                rec["materialId"] = pos["materialId"]
            if "pdfPage" in pos:
                rec["pdfPage"] = pos["pdfPage"]
            competing_clean.append(rec)

        winner["verificationStatus"] = "CONFLICTING"
        winner["correctOptionIds"] = []
        win_prov = dict(winner.get("answerProvenance") or {})
        win_prov["basis"] = "CONFLICTING_SOURCES"
        win_prov["competingAnswers"] = competing_clean
        win_prov["verificationNotes"] = (
            f"Auto-downgraded during IT3180 pack merge: {len(competing_clean)} competing answer "
            f"key sets detected across merged records ({', '.join([win_id] + merged_ids)})."
        )[:2000]
        winner["answerProvenance"] = win_prov

        conflict_log = {
            "canonicalQuestionId": win_id,
            "mergedQuestionIds": merged_ids,
            "stemPreview": str(winner.get("stem", ""))[:180],
            "previouslyConflicting": existing_competing_present,
            "competingAnswers": competing_clean,
        }

    return winner, merged_ids, conflict_log


# ---------------------------------------------------------------------------
# Loading & Merging Helpers
# ---------------------------------------------------------------------------

def load_json_required(path: Path, label: str) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Missing required {label}: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_json_optional(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def unpack_questions_batch(data: Any, label: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Accept either a bare JSON list of questions or `{"questions": [...], "contexts": [...]}`."""
    if isinstance(data, list):
        return data, []
    if isinstance(data, dict) and isinstance(data.get("questions"), list):
        ctxs = data.get("contexts") if isinstance(data.get("contexts"), list) else []
        return data["questions"], ctxs
    raise ValueError(f"{label} must be a JSON array of questions or object with 'questions' array.")


def unpack_exams_batch(data: Any, label: str) -> List[Dict[str, Any]]:
    """Accept either a bare JSON list of OriginalExams or `{"exams": [...]}`."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("exams"), list):
        return data["exams"]
    raise ValueError(f"{label} must be a JSON array of exams or object with 'exams' array.")


def merge_contexts(
    raw_contexts: Sequence[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Dict[str, str], int]:
    """Deduplicate SharedContext items by ID or normalized (title, body, figureBasenames)."""
    merged: List[Dict[str, Any]] = []
    by_id: Dict[str, Dict[str, Any]] = {}
    by_sig: Dict[Tuple[str, str, Tuple[str, ...]], str] = {}
    id_remap: Dict[str, str] = {}
    text_fixes = 0

    for raw in raw_contexts:
        ctx = copy.deepcopy(raw)
        cid = str(ctx["id"])
        for field in ("title", "body"):
            if isinstance(ctx.get(field), str):
                ctx[field], n = clean_text(ctx[field])
                text_fixes += n
        figs = tuple(sorted(figure_basename(f) for f in (ctx.get("figureRefs") or []) if isinstance(f, dict)))
        sig = (normalize_for_dedup(str(ctx.get("title", ""))), normalize_for_dedup(str(ctx.get("body", ""))), figs)
        if cid in by_id:
            id_remap[cid] = cid
            continue
        if sig in by_sig:
            id_remap[cid] = by_sig[sig]
            continue
        by_id[cid] = ctx
        by_sig[sig] = cid
        id_remap[cid] = cid
        merged.append(ctx)

    return merged, id_remap, text_fixes


def build_chapter_quotas(
    chapters: Sequence[Dict[str, Any]],
    questions: Sequence[Dict[str, Any]],
    target_total: int,
) -> Dict[str, int]:
    """Compute proportional chapterQuotas summing cleanly to target_total (capped by total questions)."""
    if not chapters:
        return {}
    q_by_ch = Counter(str(q.get("chapterId", "")) for q in questions)
    total_q = sum(q_by_ch.get(str(c["id"]), 0) for c in chapters)
    effective_total = min(target_total, total_q) if total_q > 0 else target_total

    weights: List[Tuple[str, float]] = []
    has_explicit_weights = any(isinstance(c.get("examWeightPercent"), (int, float)) and c["examWeightPercent"] > 0 for c in chapters)
    for ch in chapters:
        cid = str(ch["id"])
        if has_explicit_weights:
            w = float(ch.get("examWeightPercent") or 0.0)
        else:
            w = float(q_by_ch.get(cid, 0))
        weights.append((cid, w))

    w_sum = sum(w for _, w in weights)
    if w_sum <= 0:
        # Even spread across chapters
        quotas = {str(c["id"]): 0 for c in chapters}
        for i in range(effective_total):
            cid = str(chapters[i % len(chapters)]["id"])
            quotas[cid] += 1
        return quotas

    raw_alloc = [(cid, (w / w_sum) * effective_total) for cid, w in weights]
    quotas = {cid: int(val) for cid, val in raw_alloc}
    remainder = effective_total - sum(quotas.values())
    for cid, _ in sorted(raw_alloc, key=lambda kv: -(kv[1] - int(kv[1]))):
        if remainder <= 0:
            break
        quotas[cid] += 1
        remainder -= 1
    return quotas


def suggest_lesson_self_checks(
    lessons: Sequence[Dict[str, Any]],
    questions: Sequence[Dict[str, Any]],
    per_lesson: int = 3,
) -> Dict[str, List[str]]:
    """Suggest up to `per_lesson` VERIFIED (fallback PROVISIONAL) question IDs per lesson (read-only)."""
    by_topic: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_chapter: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for q in questions:
        by_topic[str(q.get("topicId", ""))].append(q)
        by_chapter[str(q.get("chapterId", ""))].append(q)

    def _score(q: Dict[str, Any]) -> Tuple[int, int, str]:
        vp = VERIFICATION_PRIORITY.get(str(q.get("verificationStatus", "")), 0)
        sp = SOURCE_TYPE_PRIORITY.get(str(q.get("sourceType", "")), 0)
        return (-vp, -sp, str(q.get("id", "")))

    suggestions: Dict[str, List[str]] = {}
    for les in lessons:
        lid = str(les["id"])
        existing = list(les.get("selfCheckQuestionIds") or [])
        pool = sorted(by_topic.get(str(les.get("topicId", "")), []), key=_score)
        if len(pool) < per_lesson:
            pool_ids = {str(q["id"]) for q in pool}
            extra = sorted(
                [q for q in by_chapter.get(str(les.get("chapterId", "")), []) if str(q["id"]) not in pool_ids],
                key=_score,
            )
            pool.extend(extra)
        picked = [str(q["id"]) for q in pool if str(q.get("verificationStatus")) in ("VERIFIED", "PROVISIONAL")][:per_lesson]
        if not picked:
            picked = [str(q["id"]) for q in pool[:per_lesson]]
        suggestions[lid] = existing if existing else picked
    return suggestions


# Wave 4 verified normalization overrides (VERIFICATION-REPORT-IT3180.md P1-1 & P1-2)
# Kept inside the merger so every deterministic re-run preserves audited corrections.
VERIFIED_SINGLE_CHOICE_IDS: Set[str] = {
    "it3180-q-lms-293",  # mat-061 p193: singular "The correct answer is: <1, 5, false>"
    "it3180-q-lms-294",  # mat-061 p194: singular "The correct answer is: <4, 8, true>"
    "it3180-q-lms-296",  # mat-061 p196: singular "The correct answer is: <2, 8, false>"
}

M67_005_OPT_D_RATIONALE = (
    "Phương án mở rộng định nghĩa lõi của dự án với mệnh đề bộ ba ràng buộc "
    "(chất lượng, thời hạn và kinh phí) ở cuối câu — vẫn bao gồm yếu tố 'thời hạn' "
    "nhưng đặt trong cụm ràng buộc thay vì dùng cụm 'có thời hạn' ngay sau "
    "'tập công việc' như định nghĩa PMBOK ngắn gọn trong slide C4.1 (tr. 5)."
)


def apply_verified_overrides(questions: Sequence[Dict[str, Any]]) -> List[str]:
    """Apply deterministic Wave 4 audited normalization overrides without fabricating keys."""
    applied: List[str] = []
    for q in questions:
        qid = str(q.get("id", ""))
        if qid in VERIFIED_SINGLE_CHOICE_IDS:
            if q.get("questionType") != "single_choice" and len(q.get("correctOptionIds") or []) == 1:
                q["questionType"] = "single_choice"
                applied.append(f"{qid}:questionType->single_choice")
        elif qid == "it3180-q-m67-005":
            prov = q.get("answerProvenance")
            if isinstance(prov, dict):
                comp = prov.get("competingAnswers")
                if isinstance(comp, list) and len(comp) >= 2 and isinstance(comp[1], dict):
                    if comp[1].get("optionIds") == ["opt-d"]:
                        comp[1]["rationale"] = M67_005_OPT_D_RATIONALE
                        applied.append("it3180-q-m67-005:competingAnswers[1].rationale")
                vnotes = prov.get("verificationNotes")
                if isinstance(vnotes, str) and "chọn phương án có " in vnotes:
                    prov["verificationNotes"] = vnotes.replace(
                        "chọn phương án có ", "chọn phương án nêu "
                    )
                    applied.append("it3180-q-m67-005:verificationNotes")
            exp = q.get("explanation")
            if isinstance(exp, dict):
                reasoning = exp.get("correctReasoning")
                if isinstance(reasoning, str) and "chọn phương án có " in reasoning:
                    exp["correctReasoning"] = reasoning.replace(
                        "chọn phương án có ", "chọn phương án nêu "
                    )
                    applied.append("it3180-q-m67-005:explanation.correctReasoning")
    return applied


def merge_it3180_pack(
    official_path: Path,
    official_exams_path: Path,
    lms_path: Path,
    lms_exams_path: Path,
    out_dir: Path,
    conflicts_out: Path,
    official_contexts_path: Optional[Path] = None,
    lms_contexts_path: Optional[Path] = None,
    dry_run: bool = False,
    strict_refs: bool = False,
    report_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute full IT3180 pack merge and return structured statistics."""
    # Read-only reference shards from out_dir
    chapters: List[Dict[str, Any]] = load_json_optional(out_dir / "chapters.json", [])
    lessons: List[Dict[str, Any]] = load_json_optional(out_dir / "lessons.json", [])
    cheatsheets: List[Dict[str, Any]] = load_json_optional(out_dir / "cheatsheets.json", [])
    flashcards: List[Dict[str, Any]] = load_json_optional(out_dir / "flashcards.json", [])
    materials: List[Dict[str, Any]] = load_json_optional(out_dir / "materials.json", [])
    existing_manifest: Optional[Dict[str, Any]] = load_json_optional(out_dir / "manifest.json", None)

    chapter_ids = {str(c["id"]) for c in chapters if isinstance(c, dict) and "id" in c}
    topic_to_chapter: Dict[str, str] = {}
    for ch in chapters:
        for tp in ch.get("topics") or []:
            if isinstance(tp, dict) and "id" in tp:
                topic_to_chapter[str(tp["id"])] = str(ch["id"])
    lesson_ids = {str(l["id"]) for l in lessons if isinstance(l, dict) and "id" in l}
    material_pages: Dict[str, Optional[int]] = {
        str(m["materialId"]): m.get("pageCount")
        for m in materials
        if isinstance(m, dict) and "materialId" in m
    }

    # Load input batches
    off_qs, off_ctxs = unpack_questions_batch(load_json_required(official_path, "official questions"), "official")
    lms_qs, lms_ctxs = unpack_questions_batch(load_json_required(lms_path, "LMS questions"), "lms")
    off_exams = unpack_exams_batch(load_json_required(official_exams_path, "official exams"), "official-exams")
    lms_exams = unpack_exams_batch(load_json_required(lms_exams_path, "LMS exams"), "lms-exams")

    if official_contexts_path and official_contexts_path.exists():
        off_ctxs = list(off_ctxs) + load_json_required(official_contexts_path, "official contexts")
    if lms_contexts_path and lms_contexts_path.exists():
        lms_ctxs = list(lms_ctxs) + load_json_required(lms_contexts_path, "LMS contexts")

    # Merge SharedContexts first
    merged_contexts, ctx_id_remap, ctx_text_fixes = merge_contexts(list(off_ctxs) + list(lms_ctxs))
    context_map = {str(c["id"]): c for c in merged_contexts}

    # Clean text fields & remap sharedContextId on copies
    tagged_inputs: List[Tuple[int, str, Dict[str, Any]]] = []
    q_text_fixes = 0
    idx_counter = 0
    for btag, batch in (("official", off_qs), ("lms", lms_qs)):
        for raw_q in batch:
            qc = copy.deepcopy(raw_q)
            q_text_fixes += clean_question_text_fields(qc)
            if qc.get("sharedContextId") in ctx_id_remap:
                qc["sharedContextId"] = ctx_id_remap[qc["sharedContextId"]]
            tagged_inputs.append((idx_counter, btag, qc))
            idx_counter += 1

    # Group by smart dedup key: (normalizedStem, sortedNormalizedOptionTexts, tuple(figureBasenames+...))
    clusters: Dict[Tuple[str, Tuple[str, ...], Tuple[str, ...]], List[Tuple[int, str, Dict[str, Any]]]] = {}
    stem_to_keys: Dict[str, Set[Tuple[str, Tuple[str, ...], Tuple[str, ...]]]] = defaultdict(set)

    for item in tagged_inputs:
        dkey = compute_dedup_key(item[2], context_map)
        clusters.setdefault(dkey, []).append(item)
        stem_to_keys[dkey[0]].add(dkey)

    generic_stem_groups = [
        {"normalizedStem": stem[:140], "distinctVariants": len(keys)}
        for stem, keys in stem_to_keys.items()
        if stem and len(keys) >= 2
    ]
    generic_stem_preserved_questions = sum(g["distinctVariants"] for g in generic_stem_groups)

    # Merge each cluster & build old_id -> canonical_id map
    merged_questions: List[Dict[str, Any]] = []
    qid_remap: Dict[str, str] = {}
    conflicts: List[Dict[str, Any]] = []
    duplicate_records_collapsed = 0

    for dkey, cluster in clusters.items():
        canonical, dropped_ids, conflict_entry = merge_question_cluster(cluster)
        cid = str(canonical["id"])
        qid_remap[cid] = cid
        for old_id in dropped_ids:
            qid_remap[old_id] = cid
        duplicate_records_collapsed += len(dropped_ids)
        if conflict_entry:
            conflicts.append(conflict_entry)
        merged_questions.append(canonical)

    # Ensure unique canonical IDs (defensive check if two different keys accidentally reused the same ID)
    seen_canonical_ids: Set[str] = set()
    for q in merged_questions:
        qid = str(q["id"])
        if not STABLE_ID_RE.match(qid):
            raise ValueError(f"Invalid stable question ID: {qid!r}")
        if qid in seen_canonical_ids:
            raise ValueError(f"Collision: distinct dedup keys share identical question ID {qid!r}")
        seen_canonical_ids.add(qid)

    q_by_id = {str(q["id"]): q for q in merged_questions}

    # Merge exams & remap every questionOrder ID to canonical winner ID
    merged_exams: List[Dict[str, Any]] = []
    seen_exam_ids: Set[str] = set()
    remapped_exam_refs_count = 0
    warnings: List[str] = []
    ref_errors: List[str] = []

    for raw_ex in list(off_exams) + list(lms_exams):
        ex = copy.deepcopy(raw_ex)
        eid = str(ex["id"])
        if not STABLE_ID_RE.match(eid):
            raise ValueError(f"Invalid stable exam ID: {eid!r}")
        if eid in seen_exam_ids:
            raise ValueError(f"Duplicate exam ID across batches: {eid!r}")
        seen_exam_ids.add(eid)

        if isinstance(ex.get("title"), str):
            ex["title"], n = clean_text(ex["title"])
            q_text_fixes += n
        if isinstance(ex.get("gradingNote"), str):
            ex["gradingNote"], n = clean_text(ex["gradingNote"])
            q_text_fixes += n

        new_order: List[str] = []
        seen_in_exam: Set[str] = set()
        for q_idx, old_qid in enumerate(ex.get("questionOrder") or []):
            old_s = str(old_qid)
            mapped_qid = qid_remap.get(old_s, old_s)
            if mapped_qid != old_s:
                remapped_exam_refs_count += 1
            target_q = q_by_id.get(mapped_qid)
            if target_q is None:
                raise ValueError(
                    f"OriginalExam {eid!r} questionOrder[{q_idx}] references unknown question ID {old_s!r}."
                )
            # STRICT ANTI-CONTAMINATION CHECK
            if target_q.get("sourceType") == "GENERATED_PRACTICE":
                raise ValueError(
                    f"Anti-contamination violation: OriginalExam {eid!r} includes GENERATED_PRACTICE question {mapped_qid!r}!"
                )
            if mapped_qid in seen_in_exam:
                warnings.append(
                    f"Exam {eid}: duplicate canonical question {mapped_qid} (from {old_s}) collapsed within same exam."
                )
                continue
            seen_in_exam.add(mapped_qid)
            new_order.append(mapped_qid)

            # Ensure canonical question's originalExamRefs contains backlink to this exam
            ex_refs = target_q.setdefault("originalExamRefs", [])
            if not any(isinstance(r, dict) and r.get("examId") == eid for r in ex_refs):
                ex_refs.append({"examId": eid, "questionNumber": str(q_idx + 1)})

        ex["questionOrder"] = new_order
        ex["actualQuestionCount"] = len(new_order)

        # Verify sourceMaterialId against materials.json (if loaded)
        smat = str(ex.get("sourceMaterialId", ""))
        if material_pages and smat not in material_pages:
            ref_errors.append(f"Exam {eid}: unknown sourceMaterialId {smat!r}")
        merged_exams.append(ex)

    # Cross-reference checks against read-only chapters.json, lessons.json, materials.json
    for q in merged_questions:
        qid = str(q["id"])
        cid = str(q.get("chapterId", ""))
        tid = str(q.get("topicId", ""))
        if chapter_ids and cid not in chapter_ids:
            ref_errors.append(f"Question {qid}: chapterId {cid!r} not in chapters.json")
        if topic_to_chapter:
            if tid not in topic_to_chapter:
                ref_errors.append(f"Question {qid}: topicId {tid!r} not in chapters.json topics")
            elif topic_to_chapter[tid] != cid:
                ref_errors.append(
                    f"Question {qid}: topicId {tid!r} belongs to chapter {topic_to_chapter[tid]!r}, not {cid!r}"
                )
        if lesson_ids:
            valid_lids: List[str] = []
            for lid in q.get("relatedLessonIds") or []:
                if str(lid) in lesson_ids:
                    valid_lids.append(str(lid))
                else:
                    msg = f"Question {qid}: relatedLessonId {lid!r} not found in lessons.json"
                    if strict_refs:
                        ref_errors.append(msg)
                    else:
                        warnings.append(msg + " (pruned)")
            if not strict_refs:
                q["relatedLessonIds"] = valid_lids
        if material_pages:
            for s_idx, sr in enumerate(q.get("sourceRefs") or []):
                mid = str(sr.get("materialId", ""))
                if mid not in material_pages:
                    ref_errors.append(f"Question {qid} sourceRefs[{s_idx}]: unknown materialId {mid!r}")
                else:
                    pcount = material_pages[mid]
                    pp = sr.get("pdfPage")
                    if isinstance(pp, int) and isinstance(pcount, int) and pcount > 0 and (pp < 1 or pp > pcount):
                        ref_errors.append(
                            f"Question {qid} sourceRefs[{s_idx}]: pdfPage {pp} out of range 1..{pcount} for {mid}"
                        )
        # Keep originalExamRefs limited to known merged exams (warn on dangling refs)
        for er in q.get("originalExamRefs") or []:
            if isinstance(er, dict) and str(er.get("examId", "")) not in seen_exam_ids:
                warnings.append(f"Question {qid}: originalExamRef points to unknown examId {er.get('examId')!r}")

    if ref_errors and strict_refs:
        raise ValueError("Reference validation failed:\n  - " + "\n  - ".join(ref_errors[:25]))

    # Apply Wave 4 audited normalization overrides (P1-1 single_choice, P1-2 m67-005 rationale)
    overrides_applied = apply_verified_overrides(merged_questions)

    # Compute exact manifest counts matching SubjectManifestSchema (content.schema.ts)
    v_counts = {k: 0 for k in ALL_VERIFICATION_STATUSES}
    s_counts = {k: 0 for k in ALL_SOURCE_TYPES}
    qt_counts: Dict[str, int] = {"single_choice": 0, "multiple_choice": 0, "true_false": 0}
    for q in merged_questions:
        vs = str(q.get("verificationStatus", "UNVERIFIED"))
        st = str(q.get("sourceType", "ORIGINAL_OTHER_SOURCE"))
        qt = str(q.get("questionType", "single_choice"))
        if vs in v_counts:
            v_counts[vs] += 1
        if st in s_counts:
            s_counts[st] += 1
        qt_counts[qt] = qt_counts.get(qt, 0) + 1

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    default_q_count = min(40, len(merged_questions)) if merged_questions else 40
    existing_bp = (existing_manifest or {}).get("defaultMockBlueprint")
    if (
        isinstance(existing_bp, dict)
        and isinstance(existing_bp.get("chapterQuotas"), dict)
        and chapter_ids
        and set(existing_bp["chapterQuotas"].keys()).issubset(chapter_ids)
    ):
        blueprint = existing_bp
    else:
        blueprint = {
            "questionCount": max(1, default_q_count),
            "durationMinutes": 60,
            "chapterQuotas": build_chapter_quotas(chapters, merged_questions, max(1, default_q_count)),
        }

    manifest: Dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "subjectId": SUBJECT_ID,
        "courseCode": COURSE_CODE,
        "nameVi": (existing_manifest or {}).get("nameVi", "Nhập môn Công nghệ phần mềm"),
        "nameEn": (existing_manifest or {}).get("nameEn", "Software Engineering"),
        "shortName": (existing_manifest or {}).get("shortName", "CNPM"),
        "description": (existing_manifest or {}).get(
            "description",
            "Ngân hàng câu hỏi, đề thi cuối kỳ gốc, quiz LMS, bài học lý thuyết, cheat sheet và flashcards môn Nhập môn Công nghệ phần mềm (IT3180 — HUST SoICT).",
        ),
        "packVersion": (existing_manifest or {}).get("packVersion", "1.0.0"),
        "updatedAt": now_iso,
        "examDate": (existing_manifest or {}).get("examDate", None),
        "defaultMockBlueprint": blueprint,
        "counts": {
            "chapters": len(chapters),
            "topics": len(topic_to_chapter),
            "lessons": len(lessons),
            "questions": len(merged_questions),
            "questionsByVerification": v_counts,
            "questionsBySourceType": s_counts,
            "exams": len(merged_exams),
            "cheatsheets": len(cheatsheets),
            "flashcards": len(flashcards),
            "materials": len(materials),
            "contexts": len(merged_contexts),
        },
        "shards": {
            "manifest": "manifest.json",
            "chapters": "chapters.json",
            "lessons": "lessons.json",
            "questions": "questions.json",
            "exams": "exams.json",
            "cheatsheets": "cheatsheets.json",
            "flashcards": "flashcards.json",
            "materials": "materials.json",
            "contexts": "contexts.json",
        },
    }

    suggested_self_checks = suggest_lesson_self_checks(lessons, merged_questions) if lessons else {}

    stats: Dict[str, Any] = {
        "dryRun": dry_run,
        "inputOfficialQuestions": len(off_qs),
        "inputLmsQuestions": len(lms_qs),
        "inputTotalQuestions": len(off_qs) + len(lms_qs),
        "inputOfficialExams": len(off_exams),
        "inputLmsExams": len(lms_exams),
        "inputContexts": len(off_ctxs) + len(lms_ctxs),
        "outputUniqueQuestions": len(merged_questions),
        "duplicateRecordsCollapsed": duplicate_records_collapsed,
        "genericStemGroupsPreserved": len(generic_stem_groups),
        "genericStemVariantQuestionsPreserved": generic_stem_preserved_questions,
        "crossBatchConflictsAutoDowngraded": len(conflicts),
        "examQuestionOrderIdsRemapped": remapped_exam_refs_count,
        "outputExams": len(merged_exams),
        "outputContexts": len(merged_contexts),
        "kerningAndZeroWidthFixes": q_text_fixes + ctx_text_fixes,
        "countsByVerification": v_counts,
        "countsBySourceType": s_counts,
        "countsByQuestionType": qt_counts,
        "overridesApplied": overrides_applied,
        "readonlyShardCounts": {
            "chapters": len(chapters),
            "topics": len(topic_to_chapter),
            "lessons": len(lessons),
            "cheatsheets": len(cheatsheets),
            "flashcards": len(flashcards),
            "materials": len(materials),
        },
        "refErrorsCount": len(ref_errors),
        "refErrorsSample": ref_errors[:20],
        "warningsCount": len(warnings),
        "warningsSample": warnings[:20],
        "genericStemGroups": generic_stem_groups[:25],
    }

    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        for fname, payload in (
            ("contexts.json", merged_contexts),
            ("questions.json", merged_questions),
            ("exams.json", merged_exams),
            ("manifest.json", manifest),
        ):
            serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
            target_file = out_dir / fname
            if target_file.exists() and target_file.read_text(encoding="utf-8") == serialized:
                continue
            target_file.write_text(serialized, encoding="utf-8")
        if conflicts_out is not None:
            existing_cf = load_json_optional(conflicts_out, None)
            if not (
                isinstance(existing_cf, dict)
                and existing_cf.get("conflictCount") == len(conflicts)
                and existing_cf.get("conflicts") == conflicts
            ):
                conflicts_out.parent.mkdir(parents=True, exist_ok=True)
                conflicts_out.write_text(
                    json.dumps(
                        {
                            "schemaVersion": "1.0.0",
                            "generatedAt": now_iso,
                            "subjectId": SUBJECT_ID,
                            "conflictCount": len(conflicts),
                            "conflicts": conflicts,
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                    + "\n",
                    encoding="utf-8",
                )
        if report_path is not None:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(
                json.dumps(
                    {
                        "generatedAt": now_iso,
                        "stats": stats,
                        "suggestedLessonSelfCheckQuestionIds": suggested_self_checks,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
    elif report_path is not None:
        stats["suggestedLessonSelfCheckQuestionIds"] = suggested_self_checks

    return stats


def print_stats(stats: Dict[str, Any]) -> None:
    mode = "DRY RUN" if stats["dryRun"] else "WRITTEN"
    print(f"=== IT3180 Pack Merge Summary [{mode}] ===")
    print(
        f"Input questions   : {stats['inputTotalQuestions']} "
        f"(official={stats['inputOfficialQuestions']}, lms={stats['inputLmsQuestions']})"
    )
    print(f"Output unique Qs  : {stats['outputUniqueQuestions']}")
    print(f"Merged duplicates : {stats['duplicateRecordsCollapsed']}")
    print(
        f"Generic stems kept: {stats['genericStemGroupsPreserved']} group(s) "
        f"({stats['genericStemVariantQuestionsPreserved']} distinct questions preserved)"
    )
    print(f"Auto-conflicts    : {stats['crossBatchConflictsAutoDowngraded']}")
    print(
        f"Exams merged      : {stats['outputExams']} "
        f"(official={stats['inputOfficialExams']}, lms={stats['inputLmsExams']}, "
        f"questionOrder IDs remapped={stats['examQuestionOrderIdsRemapped']})"
    )
    print(f"Contexts merged   : {stats['outputContexts']} (from {stats['inputContexts']})")
    print(f"Text/kerning fixes: {stats['kerningAndZeroWidthFixes']}")
    print(f"By verification   : {stats['countsByVerification']}")
    print(f"By sourceType     : {stats['countsBySourceType']}")
    print(f"By questionType   : {stats.get('countsByQuestionType')}")
    if stats.get("overridesApplied"):
        print(f"Overrides applied : {len(stats['overridesApplied'])} -> {stats['overridesApplied']}")
    print(f"Read-only shards  : {stats['readonlyShardCounts']}")
    print(f"Warnings / RefErr : {stats['warningsCount']} / {stats['refErrorsCount']}")
    for w in stats["warningsSample"][:10]:
        print(f"  [WARN] {w}")
    for e in stats["refErrorsSample"][:10]:
        print(f"  [REF]  {e}")


# ---------------------------------------------------------------------------
# Isolated Self-Test Suite
# ---------------------------------------------------------------------------

def run_self_test() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    validator_js = repo_root / "scripts" / "validate-content.mjs"

    # A. Text & pdfTeX kerning cleaning safety assertions
    dirty = (
        "Môn công nghệ\u200cphần mềm\u200b sửdụng hệthống cơ sởdữliệu và VẽđồthịCFG "
        "(kết thúc sống chỉnh sửa résumé) xem https://example.com/sửdụng "
        "`hệthống()` và $x_{dữliệu} = 10$."
    )
    cleaned, n_fixes = clean_text(dirty)
    assert "\u200c" not in cleaned and "\u200b" not in cleaned, cleaned
    assert "công nghệ phần mềm" in cleaned, cleaned
    assert "sử dụng hệ thống" in cleaned, cleaned
    assert "sở dữ liệu" in cleaned, cleaned
    assert "Vẽ đồ thị CFG" in cleaned, cleaned
    assert "kết thúc sống chỉnh sửa résumé" in cleaned, f"Corrupted valid word: {cleaned}"
    assert "https://example.com/sửdụng" in cleaned, f"Corrupted URL: {cleaned}"
    assert "`hệthống()`" in cleaned, f"Corrupted inline code: {cleaned}"
    assert "$x_{dữliệu} = 10$" in cleaned, f"Corrupted KaTeX: {cleaned}"
    assert n_fixes >= 5

    # Fenced code block protection
    fenced = "Xem hệthống:\n```python\nx = 'sửdụng'\n```\nvà dữliệu."
    fcleaned, _ = clean_text(fenced)
    assert "x = 'sửdụng'" in fcleaned, fcleaned
    assert "Xem hệ thống:" in fcleaned and "và dữ liệu." in fcleaned, fcleaned

    with tempfile.TemporaryDirectory(prefix="it3180-merge-test-") as tmp:
        root = Path(tmp)
        work = root / "work"
        pub = root / "public"
        out_dir = pub / "packs" / "it3180"
        fig_dir = pub / "figures" / "it3180"
        work.mkdir(parents=True)
        out_dir.mkdir(parents=True)
        fig_dir.mkdir(parents=True)
        (fig_dir / "uml-a.png").write_bytes(b"\x89PNG\r\n\x1a\nA")
        (fig_dir / "uml-b.png").write_bytes(b"\x89PNG\r\n\x1a\nB")

        sha = "b" * 64
        materials = [
            {
                "materialId": "it3180-mat-076",
                "subjectId": "it3180",
                "displayTitle": "CK 20231 Official",
                "originalFilename": "076.pdf",
                "extension": "pdf",
                "mimeType": "application/pdf",
                "sizeBytes": 1000,
                "sha256": sha,
                "duplicateOf": None,
                "duplicateAliases": [],
                "publicationStatus": "PENDING_OWNER_REVIEW",
                "piiStatus": "CLEAN",
                "pageCount": 20,
                "textLayerStatus": "FULL_TEXT",
                "contentClassification": "ORIGINAL_FINAL_EXAM",
                "hasAnswers": "OFFICIAL",
            },
            {
                "materialId": "it3180-mat-064",
                "subjectId": "it3180",
                "displayTitle": "LMS Bank 20242",
                "originalFilename": "064.pdf",
                "extension": "pdf",
                "mimeType": "application/pdf",
                "sizeBytes": 2000,
                "sha256": "c" * 64,
                "duplicateOf": None,
                "duplicateAliases": [],
                "publicationStatus": "PENDING_OWNER_REVIEW",
                "piiStatus": "CLEAN",
                "pageCount": 200,
                "textLayerStatus": "FULL_TEXT",
                "contentClassification": "LMS_QUIZ",
                "hasAnswers": "EMBEDDED",
            },
        ]
        chapters = [
            {
                "id": "it3180-ch-01",
                "subjectId": "it3180",
                "order": 1,
                "title": "Tổng quan CNPM",
                "summary": "Giới thiệu",
                "examWeightPercent": 100,
                "sourceRefs": [{"materialId": "it3180-mat-076", "pdfPage": 1, "evidenceType": "EXAM_PAPER"}],
                "topics": [
                    {
                        "id": "it3180-tp-uml",
                        "subjectId": "it3180",
                        "chapterId": "it3180-ch-01",
                        "order": 1,
                        "title": "UML",
                        "summary": "Biểu đồ UML",
                        "examPriority": "CORE",
                        "keywords": ["uml"],
                        "lessonIds": ["it3180-les-01-uml"],
                        "sourceRefs": [],
                    }
                ],
            }
        ]
        lessons = [
            {
                "id": "it3180-les-01-uml",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "order": 1,
                "title": "Bài 1 UML",
                "summary": "Tóm tắt",
                "objectives": ["Hiểu UML"],
                "foundations": [],
                "definitions": [],
                "keyPoints": ["Use case"],
                "formulas": [],
                "examples": [],
                "workedCalculations": [],
                "comparisonTables": [],
                "diagrams": [],
                "commonMistakes": [],
                "mcqTraps": [],
                "selfCheckQuestionIds": [],
                "sourceRefs": [{"materialId": "it3180-mat-076", "pdfPage": 1, "evidenceType": "SLIDE"}],
                "practiceTopicFilter": {"chapterId": "it3180-ch-01"},
                "estimatedMinutes": 15,
                "contentVersion": "1.0.0",
            }
        ]
        lessons_bytes = (json.dumps(lessons, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        (out_dir / "materials.json").write_text(json.dumps(materials, indent=2), encoding="utf-8")
        (out_dir / "chapters.json").write_text(json.dumps(chapters, indent=2), encoding="utf-8")
        (out_dir / "lessons.json").write_bytes(lessons_bytes)
        (out_dir / "cheatsheets.json").write_text("[]\n", encoding="utf-8")
        (out_dir / "flashcards.json").write_text("[]\n", encoding="utf-8")

        # Batch 1: Official exams
        off_qs = [
            # Q1: Clean match with LMS Q1 (shuffled options!), OFFICIAL_KEY must win
            {
                "id": "it3180-q-off-001",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Hệthống công nghệphần mềm sửdụng gì?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Quy trình kỹthuật"},
                    {"id": "opt-b", "label": "B", "text": "Ngẫu hứng"},
                ],
                "correctOptionIds": ["opt-a"],
                "verificationStatus": "VERIFIED",
                "answerProvenance": {"basis": "OFFICIAL_KEY", "verificationNotes": "AMC 076 Q1"},
                "explanation": {"summary": "Đúng", "correctReasoning": "CNPM áp dụng quy trình kỹ thuật."},
                "optionExplanations": {"opt-a": "Chính xác theo slide."},
                "hints": [{"level": 1, "title": "Gợi ý", "content": "Nhớ định nghĩa IEEE."}],
                "difficulty": "FOUNDATION",
                "sourceType": "ORIGINAL_FINAL_EXAM",
                "sourceRefs": [{"materialId": "it3180-mat-076", "pdfPage": 2, "originalQuestionNumber": "1", "evidenceType": "EXAM_PAPER"}],
                "relatedLessonIds": ["it3180-les-01-uml"],
                "figureRefs": [],
                "originalExamRefs": [{"examId": "it3180-exam-20231-final", "questionNumber": "1"}],
                "tags": ["intro"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
            # Q2: Generic stem with uml-a.png (MUST NOT merge with LMS generic stem uml-b.png!)
            {
                "id": "it3180-q-off-002",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Biểu đồ sau thuộc loại nào?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Class diagram"},
                    {"id": "opt-b", "label": "B", "text": "Sequence diagram"},
                ],
                "correctOptionIds": ["opt-a"],
                "verificationStatus": "VERIFIED",
                "answerProvenance": {"basis": "OFFICIAL_KEY", "verificationNotes": "AMC 076 Q2"},
                "explanation": {"summary": "Class", "correctReasoning": "Có các hộp lớp và quan hệ kế thừa."},
                "optionExplanations": {},
                "hints": [],
                "difficulty": "STANDARD",
                "sourceType": "ORIGINAL_FINAL_EXAM",
                "sourceRefs": [{"materialId": "it3180-mat-076", "pdfPage": 3, "originalQuestionNumber": "2", "evidenceType": "EXAM_PAPER"}],
                "relatedLessonIds": [],
                "figureRefs": [
                    {"id": "it3180-fig-a", "src": "/figures/it3180/uml-a.png", "alt": "UML A", "kind": "UML_DIAGRAM", "isDerivative": False}
                ],
                "originalExamRefs": [{"examId": "it3180-exam-20231-final", "questionNumber": "2"}],
                "tags": ["uml"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
            # Q3: Conflict test (matches LMS Q3 textually, but keys DISAGREE!)
            {
                "id": "it3180-q-off-003",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Đâu là phát biểu đúng về association giữa actor và use case?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Có thể gắn định lượng (cardinalities)"},
                    {"id": "opt-b", "label": "B", "text": "Tất cả các phương án còn lại"},
                ],
                "correctOptionIds": ["opt-a"],
                "verificationStatus": "VERIFIED",
                "answerProvenance": {"basis": "EMBEDDED_LMS_KEY", "verificationNotes": "Nguồn 064 p114 chọn A"},
                "explanation": {"summary": "A", "correctReasoning": "Bản 064 p114 chọn định lượng."},
                "optionExplanations": {},
                "hints": [],
                "difficulty": "STANDARD",
                "sourceType": "ORIGINAL_FINAL_EXAM",
                "sourceRefs": [{"materialId": "it3180-mat-064", "pdfPage": 114, "originalQuestionNumber": "12", "evidenceType": "QUIZ"}],
                "relatedLessonIds": [],
                "figureRefs": [],
                "originalExamRefs": [{"examId": "it3180-exam-20231-final", "questionNumber": "3"}],
                "tags": ["usecase"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
        ]
        off_exams = [
            {
                "id": "it3180-exam-20231-final",
                "subjectId": "it3180",
                "title": "Đề CK 20231",
                "semester": "20231",
                "completeness": "PARTIAL",
                "expectedQuestionCount": 3,
                "actualQuestionCount": 3,
                "answerKeyStatus": "COMPLETE_OFFICIAL",
                "durationMinutes": 60,
                "gradingNote": "AMC key",
                "sourceMaterialId": "it3180-mat-076",
                "pdfPageStart": 1,
                "pdfPageEnd": 5,
                "questionOrder": ["it3180-q-off-001", "it3180-q-off-002", "it3180-q-off-003"],
                "sourceType": "ORIGINAL_FINAL_EXAM",
            }
        ]

        # Batch 2: LMS quizzes
        lms_qs = [
            # Matches Q1 with SHUFFLED option order (opt-b is the correct text!)
            {
                "id": "it3180-q-lms-001",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Hệ thống công nghệ phần mềm sử dụng gì?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Ngẫu hứng"},
                    {"id": "opt-b", "label": "B", "text": "Quy trình kỹ thuật"},
                ],
                "correctOptionIds": ["opt-b"],
                "verificationStatus": "VERIFIED",
                "answerProvenance": {"basis": "EMBEDDED_LMS_KEY", "verificationNotes": "LMS key"},
                "explanation": {"summary": "Đúng", "correctReasoning": "Theo LMS."},
                "optionExplanations": {"opt-a": "Ngẫu hứng gây rủi ro cao."},
                "hints": [],
                "difficulty": "FOUNDATION",
                "sourceType": "ORIGINAL_QUIZ",
                "sourceRefs": [{"materialId": "it3180-mat-064", "pdfPage": 10, "originalQuestionNumber": "5", "evidenceType": "QUIZ"}],
                "relatedLessonIds": [],
                "figureRefs": [],
                "originalExamRefs": [{"examId": "it3180-exam-20242-lms", "questionNumber": "1"}],
                "tags": ["lms"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
            # Same generic stem as Q2, DIFFERENT figure uml-b.png -> MUST remain separate!
            {
                "id": "it3180-q-lms-002",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Biểu đồ sau thuộc loại nào?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Class diagram"},
                    {"id": "opt-b", "label": "B", "text": "Sequence diagram"},
                ],
                "correctOptionIds": ["opt-b"],
                "verificationStatus": "VERIFIED",
                "answerProvenance": {"basis": "EMBEDDED_LMS_KEY", "verificationNotes": "LMS Q2"},
                "explanation": {"summary": "Seq", "correctReasoning": "Có lifeline và thông điệp tuần tự."},
                "optionExplanations": {},
                "hints": [],
                "difficulty": "STANDARD",
                "sourceType": "ORIGINAL_QUIZ",
                "sourceRefs": [{"materialId": "it3180-mat-064", "pdfPage": 20, "originalQuestionNumber": "6", "evidenceType": "QUIZ"}],
                "relatedLessonIds": [],
                "figureRefs": [
                    {"id": "it3180-fig-b", "src": "/figures/it3180/uml-b.png", "alt": "UML B", "kind": "UML_DIAGRAM", "isDerivative": False}
                ],
                "originalExamRefs": [{"examId": "it3180-exam-20242-lms", "questionNumber": "2"}],
                "tags": ["uml"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
            # Conflicts with Q3! (disagreeing normalized answer text)
            {
                "id": "it3180-q-lms-003",
                "subjectId": "it3180",
                "chapterId": "it3180-ch-01",
                "topicId": "it3180-tp-uml",
                "questionType": "single_choice",
                "stem": "Đâu là phát biểu đúng về association giữa actor và use case?",
                "options": [
                    {"id": "opt-a", "label": "A", "text": "Tất cả các phương án còn lại"},
                    {"id": "opt-b", "label": "B", "text": "Có thể gắn định lượng (cardinalities)"},
                ],
                "correctOptionIds": ["opt-a"],
                "verificationStatus": "PROVISIONAL",
                "answerProvenance": {"basis": "COMMUNITY_OR_STUDENT_KEY", "verificationNotes": "Nguồn 061 p125 chọn Tất cả"},
                "explanation": {"summary": "All", "correctReasoning": "Bản 061 p125 chọn tất cả."},
                "optionExplanations": {},
                "hints": [],
                "difficulty": "STANDARD",
                "sourceType": "ORIGINAL_QUIZ",
                "sourceRefs": [{"materialId": "it3180-mat-064", "pdfPage": 125, "originalQuestionNumber": "9", "evidenceType": "QUIZ"}],
                "relatedLessonIds": [],
                "figureRefs": [],
                "originalExamRefs": [{"examId": "it3180-exam-20242-lms", "questionNumber": "3"}],
                "tags": ["usecase", "conflict"],
                "contentVersion": "1.0.0",
                "answerContractVersion": 1,
            },
        ]
        lms_exams = [
            {
                "id": "it3180-exam-20242-lms",
                "subjectId": "it3180",
                "title": "Quiz LMS 20242",
                "semester": "20242",
                "completeness": "PARTIAL",
                "expectedQuestionCount": 3,
                "actualQuestionCount": 3,
                "answerKeyStatus": "MIXED",
                "durationMinutes": 30,
                "gradingNote": "LMS bank",
                "sourceMaterialId": "it3180-mat-064",
                "questionOrder": ["it3180-q-lms-001", "it3180-q-lms-002", "it3180-q-lms-003"],
                "sourceType": "ORIGINAL_QUIZ",
            }
        ]

        p_off = work / "off.json"
        p_off_ex = work / "off-ex.json"
        p_lms = work / "lms.json"
        p_lms_ex = work / "lms-ex.json"
        p_conf = work / "merge-conflicts.json"
        p_rep = work / "report.json"
        p_off.write_text(json.dumps(off_qs, ensure_ascii=False), encoding="utf-8")
        p_off_ex.write_text(json.dumps(off_exams, ensure_ascii=False), encoding="utf-8")
        p_lms.write_text(json.dumps(lms_qs, ensure_ascii=False), encoding="utf-8")
        p_lms_ex.write_text(json.dumps(lms_exams, ensure_ascii=False), encoding="utf-8")

        stats = merge_it3180_pack(
            official_path=p_off,
            official_exams_path=p_off_ex,
            lms_path=p_lms,
            lms_exams_path=p_lms_ex,
            out_dir=out_dir,
            conflicts_out=p_conf,
            dry_run=False,
            strict_refs=True,
            report_path=p_rep,
        )

        # Assertions
        assert stats["inputTotalQuestions"] == 6, stats
        assert stats["outputUniqueQuestions"] == 4, stats  # Q1 merged, Q2a/Q2b KEPT SEPARATE, Q3 merged+conflicting
        assert stats["duplicateRecordsCollapsed"] == 2, stats
        assert stats["genericStemGroupsPreserved"] == 1, stats
        assert stats["genericStemVariantQuestionsPreserved"] == 2, stats
        assert stats["crossBatchConflictsAutoDowngraded"] == 1, stats
        assert stats["examQuestionOrderIdsRemapped"] == 2, stats  # lms-001->off-001, lms-003->off-003

        out_qs = {q["id"]: q for q in json.loads((out_dir / "questions.json").read_text(encoding="utf-8"))}
        out_ex = {e["id"]: e for e in json.loads((out_dir / "exams.json").read_text(encoding="utf-8"))}
        out_mf = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        out_cf = json.loads(p_conf.read_text(encoding="utf-8"))

        # Q1 merged cleanly with shuffled options & kerning fixed!
        q1 = out_qs["it3180-q-off-001"]
        assert q1["verificationStatus"] == "VERIFIED", q1
        assert q1["correctOptionIds"] == ["opt-a"], q1
        assert q1["stem"] == "Hệ thống công nghệ phần mềm sử dụng gì?", q1["stem"]
        assert len(q1["sourceRefs"]) == 2
        assert len(q1["originalExamRefs"]) == 2
        assert set(q1["tags"]) == {"intro", "lms"}
        assert "opt-b" in q1["optionExplanations"] and "rủi ro" in q1["optionExplanations"]["opt-b"], q1["optionExplanations"]

        # Q2a and Q2b BOTH kept separate!
        assert "it3180-q-off-002" in out_qs and "it3180-q-lms-002" in out_qs

        # Q3 auto-downgraded to CONFLICTING with 2 mapped competingAnswers (opt-a vs opt-b on canonical winner!)
        q3 = out_qs["it3180-q-off-003"]
        assert q3["verificationStatus"] == "CONFLICTING", q3
        assert q3["answerProvenance"]["basis"] == "CONFLICTING_SOURCES", q3
        assert q3["correctOptionIds"] == [], q3
        ca_sets = {tuple(c["optionIds"]) for c in q3["answerProvenance"]["competingAnswers"]}
        assert ca_sets == {("opt-a",), ("opt-b",)}, f"Expected mapped opt-a vs opt-b, got {ca_sets}"
        assert out_cf["conflictCount"] == 1

        # LMS exam questionOrder remapped preserving exact order!
        assert out_ex["it3180-exam-20242-lms"]["questionOrder"] == [
            "it3180-q-off-001",
            "it3180-q-lms-002",
            "it3180-q-off-003",
        ]

        # lessons.json remained STRICTLY READ-ONLY byte-for-byte
        assert (out_dir / "lessons.json").read_bytes() == lessons_bytes
        rep_doc = json.loads(p_rep.read_text(encoding="utf-8"))
        assert "it3180-les-01-uml" in rep_doc["suggestedLessonSelfCheckQuestionIds"]
        assert out_mf["counts"]["questions"] == 4
        assert out_mf["counts"]["questionsByVerification"] == {
            "VERIFIED": 3,
            "PROVISIONAL": 0,
            "CONFLICTING": 1,
            "UNVERIFIED": 0,
        }

        # End-to-end check with real scripts/validate-content.mjs if available!
        if validator_js.exists():
            res = subprocess.run(
                [
                    "node",
                    str(validator_js),
                    "--subject",
                    "it3180",
                    "--packs-dir",
                    str(pub / "packs"),
                    "--public-dir",
                    str(pub),
                ],
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                raise AssertionError(f"validate-content.mjs failed on merged output:\n{res.stdout}\n{res.stderr}")

        # B. Anti-contamination test: GENERATED_PRACTICE inside OriginalExam MUST raise ValueError!
        bad_q = copy.deepcopy(lms_qs[1])
        bad_q["id"] = "it3180-q-gen-999"
        bad_q["stem"] = "Câu tự biên soạn"
        bad_q["sourceType"] = "GENERATED_PRACTICE"
        bad_q["sourceRefs"] = []
        p_lms.write_text(json.dumps(lms_qs + [bad_q], ensure_ascii=False), encoding="utf-8")
        bad_ex = copy.deepcopy(lms_exams)
        bad_ex[0]["questionOrder"].append("it3180-q-gen-999")
        bad_ex[0]["actualQuestionCount"] = 4
        p_lms_ex.write_text(json.dumps(bad_ex, ensure_ascii=False), encoding="utf-8")

        raised = False
        try:
            merge_it3180_pack(
                official_path=p_off,
                official_exams_path=p_off_ex,
                lms_path=p_lms,
                lms_exams_path=p_lms_ex,
                out_dir=out_dir,
                conflicts_out=p_conf,
                dry_run=True,
            )
        except ValueError as exc:
            if "Anti-contamination" in str(exc):
                raised = True
            else:
                raise
        assert raised, "Expected Anti-contamination ValueError for GENERATED_PRACTICE in OriginalExam!"

    print(
        "merge_it3180_pack.py --self-test: ALL ASSERTIONS PASSED "
        "(kerning/code/URL/KaTeX safety, shuffled-option dedup, generic-stem different-figure preservation, "
        "conflict auto-downgrade + competingAnswers remap, exam questionOrder remap, read-only lessons.json, "
        "validate-content.mjs integration, GENERATED_PRACTICE anti-contamination guard)."
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Merge IT3180 official-exam and LMS-quiz batches into public/packs/it3180/.")
    parser.add_argument("--official", default=".work/it3180/batch-official-exams.json", help="Official exams question batch JSON.")
    parser.add_argument("--official-exams", default=".work/it3180/batch-official-exam-defs.json", help="Official exam definitions JSON.")
    parser.add_argument("--lms", default=".work/it3180/batch-lms-quizzes.json", help="LMS quizzes question batch JSON.")
    parser.add_argument("--lms-exams", default=".work/it3180/batch-lms-exam-defs.json", help="LMS exam definitions JSON.")
    parser.add_argument("--official-contexts", default=None, help="Optional official SharedContexts JSON.")
    parser.add_argument("--lms-contexts", default=None, help="Optional LMS SharedContexts JSON.")
    parser.add_argument("--out-dir", default="public/packs/it3180", help="Target subject pack directory.")
    parser.add_argument("--conflicts-out", default=".work/it3180/merge-conflicts.json", help="Conflict log JSON output path.")
    parser.add_argument("--report", default=None, help="Optional JSON report path incl. suggested lesson selfCheckQuestionIds.")
    parser.add_argument("--strict-refs", action="store_true", help="Fail non-zero on missing topicId/lessonId/materialId references.")
    parser.add_argument("--dry-run", action="store_true", help="Compute merge and print stats without writing any files.")
    parser.add_argument("--json", action="store_true", help="Print stats as JSON.")
    parser.add_argument("--self-test", action="store_true", help="Run isolated self-test suite in a temp directory.")
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    try:
        stats = merge_it3180_pack(
            official_path=Path(args.official),
            official_exams_path=Path(args.official_exams),
            lms_path=Path(args.lms),
            lms_exams_path=Path(args.lms_exams),
            out_dir=Path(args.out_dir),
            conflicts_out=Path(args.conflicts_out),
            official_contexts_path=Path(args.official_contexts) if args.official_contexts else None,
            lms_contexts_path=Path(args.lms_contexts) if args.lms_contexts else None,
            dry_run=args.dry_run,
            strict_refs=args.strict_refs,
            report_path=Path(args.report) if args.report else None,
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    else:
        print_stats(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
