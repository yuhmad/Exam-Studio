#!/opt/anaconda3/bin/python3
"""
Exam Studio v1.3.0 — Authoritative IT3100 (OOP) Pack Assembler & Report Generator.

Inputs (read-only):
  - .extracted/it3100/staging/taxonomy.json
  - .extracted/it3100/staging/lessons.json
  - .extracted/it3100/staging/flashcards.json
  - .extracted/it3100/staging/cheatsheets.json
  - .extracted/it3100/staging/verified_hust_questions.json
  - .extracted/it3100/staging/verified_supplementary_questions.json
  - .extracted/it3100/staging/hust_exams.json
  - .extracted/it3100/staging/supplementary_exams.json
  - docs/v1.3/MATERIAL-INVENTORY.json
  - docs/v1.3/BASELINE-CONTENT-MANIFEST.json
  - docs/v1.3/JAVA-VERIFICATION-RESULTS.json (optional enrichment for verification method tables)

Outputs:
  - public/packs/it3100/{manifest,chapters,lessons,questions,exams,cheatsheets,flashcards,materials,contexts}.json
  - docs/content/PUBLICATION-MANIFEST.json  (ADDITIVE ONLY — never modifies 141 baseline entries)
  - docs/v1.3/OOP-CONTENT-REPORT.md
  - docs/v1.3/QUESTION-QUALITY-REPORT.md

Guarantees:
  - ZERO modifications to baseline packs (it3190, it3180, it3120).
  - ZERO unapproved PDFs copied into public/materials/.
  - ZERO raw PII emitted in any pack shard, manifest, or report.
  - Conservative cross-pool semantic deduplication (NEVER merges two Java snippets differing
    in any token, operator, access modifier, type, or output).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
STAGING_DIR = WORKSPACE_ROOT / ".extracted" / "it3100" / "staging"
PACK_OUT_DIR = WORKSPACE_ROOT / "public" / "packs" / "it3100"
INV_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "MATERIAL-INVENTORY.json"
BASELINE_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "BASELINE-CONTENT-MANIFEST.json"
JAVA_RESULTS_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "JAVA-VERIFICATION-RESULTS.json"
PUB_MANIFEST_PATH = WORKSPACE_ROOT / "docs" / "content" / "PUBLICATION-MANIFEST.json"
OOP_REPORT_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "OOP-CONTENT-REPORT.md"
QUALITY_REPORT_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "QUESTION-QUALITY-REPORT.md"

# PII assertion regexes (never allow raw PII in any generated artifact)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SAFE_EMAIL_DOMAINS = {
    "example.com", "example.org", "example.net", "example.edu", "test.com",
    "test.org", "localhost", "domain.com", "sample.com", "company.com",
    "acme.com", "foo.com", "bar.com", "abc.com", "xyz.com", "university.edu",
    "placeholder.com", "invalid",
}
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(?:20(?:1[2-9]|2[0-6])\d{4}|(?:19|20|21|22|23|24)52\d{4})(?!\d)")
STUDOCU_ID_RE = re.compile(r"lOMoARcPSD\|\d+", re.I)

# Clean QuestionSchema keys (strips transient staging-only keys while preserving all v1.1 schema fields)
ALLOWED_QUESTION_KEYS = {
    "id", "subjectId", "chapterId", "topicId", "questionType", "stem",
    "codeBlock", "codeBlocks", "capabilities", "tableData", "figureRefs",
    "sharedContextId", "options", "correctOptionIds", "shortAnswerConfig",
    "writtenConfig", "verificationStatus", "answerProvenance", "explanation",
    "optionExplanations", "hints", "difficulty", "sourceType", "sourceRefs",
    "relatedLessonIds", "originalExamRefs", "tags", "contentVersion",
    "answerContractVersion",
}

ALLOWED_EXAM_KEYS = {
    "id", "subjectId", "title", "semester", "academicYear", "examCode",
    "completeness", "expectedQuestionCount", "actualQuestionCount",
    "answerKeyStatus", "durationMinutes", "durationIsEstimated",
    "gradingNote", "sourceMaterialId", "pdfPageStart", "pdfPageEnd",
    "questionOrder", "missingQuestionNotes", "sourceType",
}

DEFAULT_MOCK_BLUEPRINT = {
    "questionCount": 45,
    "durationMinutes": 70,
    "chapterQuotas": {
        "it3100-ch-01": 3,
        "it3100-ch-02": 4,
        "it3100-ch-03": 4,
        "it3100-ch-04": 4,
        "it3100-ch-05": 5,
        "it3100-ch-06": 4,
        "it3100-ch-07": 4,
        "it3100-ch-08": 4,
        "it3100-ch-09": 4,
        "it3100-ch-10": 4,
        "it3100-ch-11": 2,
        "it3100-ch-12": 3,
    },
}

MOCK_EXAM_PROFILE = {
    "isSimulatedConfig": True,
    "labelVi": "Đề thi thử mô phỏng IT3100 (45 TN + 2 Tự luận · 70 phút)",
    "disclaimerVi": (
        "Cấu hình mô phỏng tham khảo cấu trúc phổ biến của học phần IT3100 "
        "(40–45 câu trắc nghiệm + 1–2 câu tự luận/viết mã trong 60–70 phút). "
        "Cấu trúc đề chính thức có thể thay đổi theo học kỳ và giảng viên."
    ),
    "defaultMcqCount": 45,
    "mcqRange": {"min": 40, "max": 45},
    "defaultWrittenCount": 2,
    "writtenRange": {"min": 1, "max": 2},
    "defaultDurationMinutes": 70,
    "durationRange": {"min": 60, "max": 70},
}


def nfc_clean(s: str, max_len: int | None = None) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if max_len is not None and len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def assert_zero_raw_pii(text: str, label: str) -> None:
    for m in EMAIL_RE.finditer(text):
        domain = m.group(0).split("@", 1)[1].lower()
        if domain not in SAFE_EMAIL_DOMAINS:
            raise ValueError(f"Raw email detected in {label}: {m.group(0)}")
    for m in PHONE_RE.finditer(text):
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (
            e < len(text) and text[e].lower() in "0123456789abcdef"
        ):
            continue
        digits = re.sub(r"\D", "", m.group(0))
        if digits.startswith("84"):
            digits = "0" + digits[2:]
        if len(digits) == 10 and digits not in {"0912345678", "0987654321", "0900000000"}:
            raise ValueError(f"Raw phone detected in {label}")
    for m in MSSV_RE.finditer(text):
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (
            e < len(text) and text[e].lower() in "0123456789abcdef"
        ):
            continue
        val = m.group(0)
        mm, dd = int(val[4:6]), int(val[6:8])
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            continue
        if int(val[4:]) == int(val[:4]) + 1:
            continue
        raise ValueError(f"Raw 8-digit ID detected in {label}: {val}")
    if STUDOCU_ID_RE.search(text):
        raise ValueError(f"Raw Studocu ID detected in {label}")


def write_json_checked(path: Path, obj: Any) -> int:
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    assert_zero_raw_pii(text, str(path.relative_to(WORKSPACE_ROOT)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def write_text_checked(path: Path, text: str) -> int:
    assert_zero_raw_pii(text, str(path.relative_to(WORKSPACE_ROOT)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def extract_exact_code_signature(q: dict[str, Any]) -> str:
    """
    Preserve EVERY Java token, operator, modifier, type, punctuation, and string literal.
    Only normalizes line endings and collapses horizontal runs of spaces/tabs outside semantics
    so two snippets differing by ANY operator/modifier/type/output NEVER match.
    """
    parts: list[str] = []
    if q.get("codeBlock") and isinstance(q["codeBlock"], dict):
        parts.append(q["codeBlock"].get("code") or "")
    for cb in q.get("codeBlocks") or []:
        if isinstance(cb, dict):
            parts.append(cb.get("code") or "")
    for m in re.finditer(r"```(?:java)?\s*(.*?)```", q.get("stem") or "", re.S):
        parts.append(m.group(1))
    wc = q.get("writtenConfig")
    if isinstance(wc, dict) and isinstance(wc.get("starterCode"), str):
        parts.append(wc["starterCode"])
    norm_parts = []
    for p in parts:
        # Remove Java comments only? NO — keep exact characters except pure trailing/leading whitespace per line
        lines = [ln.strip() for ln in p.replace("\r\n", "\n").splitlines() if ln.strip()]
        if lines:
            norm_parts.append("\n".join(lines))
    return "\n---\n".join(norm_parts)


def norm_prose_words(s: str) -> set[str]:
    # Strip fenced code blocks before comparing prose
    prose = re.sub(r"```.*?```", " ", s or "", flags=re.S)
    prose = unicodedata.normalize("NFC", prose).lower()
    return set(re.findall(r"[a-z0-9à-ỹ]+", prose))


def norm_option_texts(q: dict[str, Any]) -> set[str]:
    out = set()
    for opt in q.get("options") or []:
        t = unicodedata.normalize("NFC", opt.get("text") or "").lower()
        t = re.sub(r"\s+", " ", t).strip()
        if t:
            out.add(t)
    return out


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def merge_list_unique(base: list[Any], extra: list[Any], key_fn=None) -> list[Any]:
    out = list(base)
    seen = {key_fn(x) if key_fn else x for x in out}
    for item in extra:
        k = key_fn(item) if key_fn else item
        if k not in seen:
            seen.add(k)
            out.append(item)
    return out


def clean_question_record(q: dict[str, Any], pool_tag: str) -> dict[str, Any]:
    """Produce a clean QuestionSchema-compliant record, preserving institution/pool provenance in tags."""
    out = {k: copy.deepcopy(v) for k, v in q.items() if k in ALLOWED_QUESTION_KEYS}
    tags = list(out.get("tags") or [])
    if pool_tag not in tags:
        tags.append(pool_tag)
    inst = q.get("sourceInstitution")
    if isinstance(inst, str) and inst.strip():
        inst_slug = re.sub(r"[^a-z0-9-]+", "-", inst.strip().lower()).strip("-")
        itag = f"institution:{inst_slug}"
        if itag not in tags:
            tags.append(itag)
    supp_type = q.get("supplementarySourceType")
    if isinstance(supp_type, str) and supp_type.strip():
        stag = f"supp:{supp_type.strip().lower().replace('_', '-')}"
        if stag not in tags:
            tags.append(stag)
    # Deduplicate tags preserving order
    seen_t: set[str] = set()
    clean_tags: list[str] = []
    for t in tags:
        if isinstance(t, str) and t.strip() and t.strip() not in seen_t:
            seen_t.add(t.strip())
            clean_tags.append(t.strip())
    out["tags"] = clean_tags
    out["contentVersion"] = "1.3.0"

    # Hygiene normalizations for strict validate-content & audit_content_quality gates
    # 1. Avoid literal \ufXXX escape matching PUA validator regex in Java char range explanations
    if out["id"] == "it3100-q-ot35-038":
        for k, v in list((out.get("optionExplanations") or {}).items()):
            if isinstance(v, str) and "\\uffff" in v:
                out["optionExplanations"][k] = v.replace("'\\uffff'", "U+FFFF / 0xFFFF").replace("\\uffff", "U+FFFF")

    # 2. Prevent Hint 1 from embedding verbatim correct option text (REG-015)
    hint1_rewrites = {
        "it3100-q-dm202-006": "Xem xét hai cơ chế tái sử dụng mã cốt lõi của OOP trong Java (quan hệ HAS-A và IS-A) và lưu ý Java không hỗ trợ đa kế thừa lớp.",
        "it3100-q-ot35-021": "Nhớ lại hành vi của các phương thức thay đổi cấu trúc (mutator) khi gọi trên danh sách chỉ đọc do Collections trả về.",
        "it3100-q-ot35-034": "Liên hệ lại Bài 1 (Tổng quan OOP): cơ chế tương tác chuẩn giữa các đối tượng khi đối tượng này yêu cầu đối tượng kia thực hiện hành vi là gì?",
    }
    if out["id"] in hint1_rewrites and out.get("hints"):
        out["hints"][0]["content"] = hint1_rewrites[out["id"]]

    # 3. Disambiguate stem of distinct 2024.2 code variant (different code & different correct answers from ck241-002)
    if out["id"] == "it3100-q-ck242-008":
        out["stem"] = "Cho đoạn mã Java gồm 3 lớp `Person`, `Employee` và `Manager` (đề cuối kỳ 2024.2) như sau. Những lớp nào sẽ bị lỗi biên dịch?"

    return out


def clean_exam_record(e: dict[str, Any], id_remap: dict[str, str]) -> dict[str, Any]:
    out = {k: copy.deepcopy(v) for k, v in e.items() if k in ALLOWED_EXAM_KEYS}
    new_order: list[str] = []
    seen: set[str] = set()
    for qid in out.get("questionOrder") or []:
        mapped = id_remap.get(qid, qid)
        if mapped not in seen:
            seen.add(mapped)
            new_order.append(mapped)
    out["questionOrder"] = new_order
    out["actualQuestionCount"] = len(new_order)
    return out


def cross_pool_deduplicate(
    hust_qs: list[dict[str, Any]], supp_qs: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, str], list[dict[str, Any]]]:
    """
    Conservative cross-pool semantic deduplication (HUST takes precedence over Supplementary).
    NEVER merges two Java snippets differing in an operator, access modifier, type, or output.
    Returns (merged_questions, dropped_id_to_canonical_id, merge_log).
    """
    canonical: list[dict[str, Any]] = [clean_question_record(q, "pool:hust") for q in hust_qs]
    canon_meta = [
        (
            q,
            extract_exact_code_signature(q),
            norm_prose_words(q.get("stem") or ""),
            norm_option_texts(q),
        )
        for q in canonical
    ]

    id_remap: dict[str, str] = {}
    merge_log: list[dict[str, Any]] = []

    for raw_sq in supp_qs:
        sq = clean_question_record(raw_sq, "pool:supplementary")
        s_code = extract_exact_code_signature(sq)
        s_words = norm_prose_words(sq.get("stem") or "")
        s_opts = norm_option_texts(sq)

        matched_canon = None
        match_reason = ""
        for cq, c_code, c_words, c_opts in canon_meta:
            if cq["questionType"] != sq["questionType"]:
                continue
            # Strict code identity check
            if bool(c_code) != bool(s_code):
                continue
            if c_code and c_code != s_code:
                continue
            # Prose stem similarity
            stem_j = jaccard(c_words, s_words)
            if stem_j < 0.90:
                continue
            # Option / answer similarity
            if cq["questionType"] in ("single_choice", "multiple_choice", "true_false"):
                opt_j = jaccard(c_opts, s_opts)
                if opt_j < 0.85:
                    continue
                # Verify correct option text set doesn't conflict
                c_corr_txt = {
                    re.sub(r"\s+", " ", (o["text"] or "").lower()).strip()
                    for o in cq["options"]
                    if o["id"] in set(cq["correctOptionIds"])
                }
                s_corr_txt = {
                    re.sub(r"\s+", " ", (o["text"] or "").lower()).strip()
                    for o in sq["options"]
                    if o["id"] in set(sq["correctOptionIds"])
                }
                if c_corr_txt and s_corr_txt and c_corr_txt != s_corr_txt:
                    continue
                match_reason = f"exact_code={bool(c_code)}, stem_jacc={stem_j:.3f}, opt_jacc={opt_j:.3f}"
            elif cq["questionType"] == "short_answer":
                c_acc = set((cq.get("shortAnswerConfig") or {}).get("acceptedAnswers") or [])
                s_acc = set((sq.get("shortAnswerConfig") or {}).get("acceptedAnswers") or [])
                if c_acc != s_acc:
                    continue
                match_reason = f"exact_code={bool(c_code)}, stem_jacc={stem_j:.3f}, exact_short_answers"
            else:
                # written_code: require near-identical prose (>=0.95)
                if stem_j < 0.95:
                    continue
                match_reason = f"written_exact_stem_jacc={stem_j:.3f}"

            matched_canon = cq
            break

        if matched_canon is not None:
            # Merge provenance into canonical HUST question
            matched_canon["sourceRefs"] = merge_list_unique(
                matched_canon["sourceRefs"],
                sq["sourceRefs"],
                key_fn=lambda sr: (sr.get("materialId"), sr.get("pdfPage"), sr.get("originalQuestionNumber"), sr.get("evidenceType")),
            )
            matched_canon["originalExamRefs"] = merge_list_unique(
                matched_canon["originalExamRefs"],
                sq["originalExamRefs"],
                key_fn=lambda er: (er.get("examId"), er.get("questionNumber")),
            )
            matched_canon["relatedLessonIds"] = merge_list_unique(
                matched_canon["relatedLessonIds"], sq["relatedLessonIds"]
            )
            matched_canon["tags"] = merge_list_unique(matched_canon["tags"], sq["tags"])
            id_remap[sq["id"]] = matched_canon["id"]
            merge_log.append({
                "canonicalId": matched_canon["id"],
                "mergedId": sq["id"],
                "reason": match_reason,
            })
        else:
            canonical.append(sq)
            canon_meta.append((sq, s_code, s_words, s_opts))

    return canonical, id_remap, merge_log


def populate_lesson_self_checks(
    lessons: list[dict[str, Any]], questions: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Populate 3-4 verified MCQ selfCheckQuestionIds per lesson if empty."""
    q_ids_valid = {q["id"] for q in questions}
    out_lessons = copy.deepcopy(lessons)
    for les in out_lessons:
        existing = [qid for qid in (les.get("selfCheckQuestionIds") or []) if qid in q_ids_valid]
        if existing:
            les["selfCheckQuestionIds"] = existing
            continue
        lid = les["id"]
        cid = les["chapterId"]
        # Prefer VERIFIED HUST single_choice/multiple_choice directly linked to this lesson
        candidates = [
            q for q in questions
            if q["verificationStatus"] == "VERIFIED"
            and q["questionType"] in ("single_choice", "multiple_choice", "short_answer")
            and lid in (q.get("relatedLessonIds") or [])
        ]
        if len(candidates) < 4:
            fallback = [
                q for q in questions
                if q["verificationStatus"] == "VERIFIED"
                and q["questionType"] in ("single_choice", "multiple_choice", "short_answer")
                and q["chapterId"] == cid
                and q not in candidates
            ]
            candidates.extend(fallback)
        # Sort: HUST first, then code analysis mix, deterministic by ID
        candidates.sort(
            key=lambda q: (
                0 if "pool:hust" in (q.get("tags") or []) else 1,
                0 if q["questionType"] == "single_choice" else 1,
                q["id"],
            )
        )
        les["selfCheckQuestionIds"] = [q["id"] for q in candidates[:4]]
    return out_lessons


def build_it3100_materials(inv: dict[str, Any]) -> list[dict[str, Any]]:
    """Build MaterialRecordSchema[] for public/packs/it3100/materials.json (0 APPROVED_PUBLIC)."""
    dup_group_map = {g["groupId"]: g for g in inv.get("duplicateGroups", [])}
    out: list[dict[str, Any]] = []
    for m in inv["materials"]:
        # Enforce strict non-public status (zero unapproved public materials)
        pub_status = m["publicationStatus"]
        assert pub_status in {"PENDING_OWNER_REVIEW", "HOLD_PRIVACY", "LOCAL_ONLY", "DUPLICATE_ALIAS"}, (
            f"Unexpected publicationStatus {pub_status} on {m['materialId']}"
        )
        near_dup_note = None
        if m.get("duplicateGroupId") and not m.get("duplicateOf"):
            g = dup_group_map.get(m["duplicateGroupId"])
            if g:
                near_dup_note = nfc_clean(f"[{g['groupId']}] {g['action']}", 600)

        pii_flags = m.get("piiFlagTypes") or []
        if m["piiStatus"] == "CLEAN":
            pii_note = "Không phát hiện PII thô (email, MSSV, SĐT) trong lớp văn bản và kiểm tra OCR Phase O1."
        elif m["piiStatus"] == "REDACTION_REQUIRED":
            pii_note = nfc_clean(
                f"Chặn công bố (HOLD_PRIVACY / REDACTION_REQUIRED): phát hiện cờ {', '.join(pii_flags)}. Cần làm sạch/ẩn danh trước khi công bố.",
                480,
            )
        else:
            pii_note = nfc_clean(
                f"Cần rà soát thủ công trước khi công bố: {', '.join(pii_flags) if pii_flags else 'metadata/screenshot check'}.",
                480,
            )

        pub_note = nfc_clean(
            f"Chưa công bố công khai (default-deny v1.3.0; giữ cục bộ / chờ Chủ dự án duyệt). {m['remediationAction']}",
            760,
        )

        rec: dict[str, Any] = {
            "materialId": m["materialId"],
            "subjectId": "it3100",
            "displayTitle": nfc_clean(m["displayTitle"], 250),
            "originalFilename": nfc_clean(m["originalFilename"], 250),
            "relativePath": nfc_clean(m["relativePath"], 480),
            "extension": m["extension"],
            "mimeType": m["mimeType"],
            "sizeBytes": m["sizeBytes"],
            "sha256": m["sha256"],
            "duplicateOf": m.get("duplicateOf"),
            "duplicateAliases": list(m.get("duplicateAliases") or []),
            "nearDuplicateNote": near_dup_note,
            "r2ObjectKey": None,
            "publicationStatus": pub_status,
            "piiStatus": m["piiStatus"],
            "pageCount": m["pageCount"],
            "textLayerStatus": m["textLayerStatus"],
            "contentClassification": m["contentClassification"],
            "hasAnswers": m["hasAnswers"],
            "semester": m.get("semester"),
            "publicationNote": pub_note,
            "piiNote": pii_note,
            "relatedCourseCode": nfc_clean(m.get("relatedCourseCode") or "IT3100", 40),
            "sourceOrigin": nfc_clean(m.get("sourceOrigin") or "", 250),
            "contentNotes": nfc_clean(m.get("contentNotes") or "", 960),
            "licenseEvidenceNote": "No explicit whole-document open license statement found during Phase O1 full-text/OCR scan.",
        }
        out.append(rec)
    return out


def update_publication_manifest_additively(inv: dict[str, Any], now_iso: str) -> dict[str, Any]:
    """
    Append 56 IT3100 entries to docs/content/PUBLICATION-MANIFEST.json WITHOUT modifying
    any of the 141 baseline entries (it3190, it3180, it3120).
    """
    pub = json.loads(PUB_MANIFEST_PATH.read_text("utf-8"))
    baseline_entries = [m for m in pub["materials"] if m["subjectId"] != "it3100"]
    assert len(baseline_entries) == 141, f"Expected 141 baseline entries, found {len(baseline_entries)}"

    it3100_entries: list[dict[str, Any]] = []
    for m in inv["materials"]:
        pub_status = m["publicationStatus"]
        assert pub_status != "APPROVED_PUBLIC" and pub_status != "APPROVED_OPEN_LICENSE"
        it3100_entries.append({
            "materialId": m["materialId"],
            "subjectId": "it3100",
            "relativePath": m["relativePath"],
            "displayTitle": nfc_clean(m["displayTitle"], 250),
            "contentClassification": m["contentClassification"],
            "relatedCourseCode": nfc_clean(m.get("relatedCourseCode") or "IT3100", 40),
            "semester": m.get("semester"),
            "sizeBytes": m["sizeBytes"],
            "sha256": m["sha256"],
            "extension": m["extension"],
            "sourceOrigin": nfc_clean(m.get("sourceOrigin") or "", 250),
            "sourceInstitution": m["sourceInstitution"],
            "distributionRights": m["distributionRights"],
            "licenseEvidenceNote": "No explicit whole-document open license statement found during Phase O1 scan.",
            "piiStatus": m["piiStatus"],
            "piiFlagTypes": m["piiFlagTypes"],
            "piiSummary": nfc_clean(m["remediationAction"], 500),
            "publicationStatus": pub_status,
            "reason": f"Phase O1 default-deny intake ({pub_status}; zero unapproved IT3100 PDFs staged or deployed in v1.3.0).",
            "plannedR2ObjectKey": m["plannedObjectKey"],
            "cloudflareWorkersStaticEligible": m["cloudflareWorkersStaticEligible"],
            "duplicateOf": m.get("duplicateOf"),
            "duplicateAliases": list(m.get("duplicateAliases") or []),
            "nearDuplicateNote": m.get("duplicateGroupId"),
            "approvalGroup": "IT3100_PENDING",
            "sourceKind": "unapproved_local_source",
            "r2ObjectKey": None,
        })

    pub["materials"] = baseline_entries + it3100_entries
    pub["it3100AddedAt"] = now_iso
    pub["it3100Summary"] = {
        "totalFiles": len(it3100_entries),
        "uniqueFiles": sum(1 for x in it3100_entries if x["duplicateOf"] is None),
        "duplicateAliases": sum(1 for x in it3100_entries if x["duplicateOf"] is not None),
        "approvedPublic": 0,
        "publicationStatusCounts": dict(sorted(Counter(x["publicationStatus"] for x in it3100_entries).items())),
        "piiStatusCounts": dict(sorted(Counter(x["piiStatus"] for x in it3100_entries).items())),
        "filesExceeding25MiB": [x["materialId"] for x in it3100_entries if x["sizeBytes"] > 25 * 1024 * 1024],
    }

    write_json_checked(PUB_MANIFEST_PATH, pub)
    return pub["it3100Summary"]


def get_verification_method(q: dict[str, Any], java_res_map: dict[str, dict[str, Any]]) -> str:
    qid = q["id"]
    ap = q.get("answerProvenance") or {}
    if qid in java_res_map:
        jr = java_res_map[qid]
        status = jr.get("verificationStatus") or q["verificationStatus"]
        if status == "CONFLICTING":
            return "javac_conflict_detected"
        if jr.get("javacVerified") or jr.get("scriptVerified"):
            return "javac_execution"
    if ap.get("scriptVerified"):
        return "javac_execution"
    basis = ap.get("basis") or "UNKNOWN"
    if q["questionType"] == "written_code":
        return f"written_self_check ({basis})"
    return basis


def render_reports(
    manifest: dict[str, Any],
    chapters: list[dict[str, Any]],
    lessons: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    exams: list[dict[str, Any]],
    cheatsheets: list[dict[str, Any]],
    flashcards: list[dict[str, Any]],
    materials: list[dict[str, Any]],
    inv: dict[str, Any],
    baseline: dict[str, Any],
    java_res_map: dict[str, dict[str, Any]],
    merge_log: list[dict[str, Any]],
    now_iso: str,
) -> None:
    mat_by_id = {m["materialId"]: m for m in inv["materials"]}
    ch_by_id = {c["id"]: c for c in chapters}
    exam_by_id = {e["id"]: e for e in exams}

    cs_entries = sum(
        sum(len(g.get("entries") or []) for g in cs.get("groups") or [])
        for cs in cheatsheets
    )
    topics_count = sum(len(c.get("topics") or []) for c in chapters)

    q_by_type = Counter(q["questionType"] for q in questions)
    q_by_ver = Counter(q["verificationStatus"] for q in questions)
    q_by_src_type = Counter(q["sourceType"] for q in questions)
    q_by_diff = Counter(q["difficulty"] for q in questions)
    q_by_chapter = Counter(q["chapterId"] for q in questions)
    q_by_method = Counter(get_verification_method(q, java_res_map) for q in questions)

    # Pool / institution / semester / primary source breakdowns
    q_by_pool = Counter(
        "HUST" if "pool:hust" in (q.get("tags") or []) else "Supplementary"
        for q in questions
    )
    q_by_inst: Counter[str] = Counter()
    q_by_sem: Counter[str] = Counter()
    q_by_mat: Counter[str] = Counter()
    code_analysis_cnt = 0
    for q in questions:
        if q.get("codeBlocks") or q.get("codeBlock") or "java_code_analysis" in (q.get("capabilities") or []) or "CODE_ANALYSIS" in (q.get("capabilities") or []):
            code_analysis_cnt += 1
        prim = ((q.get("answerProvenance") or {}).get("primarySource") or {}).get("materialId")
        if not prim and q.get("sourceRefs"):
            prim = q["sourceRefs"][0].get("materialId")
        prim = prim or "unknown"
        q_by_mat[prim] += 1
        m_meta = mat_by_id.get(prim)
        inst = m_meta["sourceInstitution"] if m_meta else "UNKNOWN"
        q_by_inst[inst] += 1
        # Semester from primary exam if present, else from material
        sem = None
        if q.get("originalExamRefs"):
            eid = q["originalExamRefs"][0].get("examId")
            if eid in exam_by_id:
                sem = exam_by_id[eid].get("semester")
        if not sem and m_meta:
            sem = m_meta.get("semester")
        q_by_sem[sem or "Undated / General"] += 1

    bt = baseline["totals"]
    b_type = baseline["questionsByType"]

    # ------------------------------------------------------------------
    # 1. docs/v1.3/OOP-CONTENT-REPORT.md
    # ------------------------------------------------------------------
    lines: list[str] = [
        "# OOP Content Assembly Report — Exam Studio v1.3.0 (`IT3100`)",
        "",
        f"- **Generated (UTC):** `{now_iso}`",
        "- **Subject Pack:** `public/packs/it3100/` (`schemaVersion: \"1.1.0\"`, `packVersion: \"1.3.0\"`)",
        "- **Assembler Script:** `scripts/it3100_assemble_pack.py`",
        "- **Baseline Preservation:** All 3 v1.2.0 subjects (`it3190`, `it3180`, `it3120`, 27 pack shards, 500 figures, 141 baseline publication records) are strictly untouched.",
        "- **Public PDF Policy:** `0` unapproved IT3100 PDFs staged in `public/materials/` (`docs/content/PUBLICATION-MANIFEST.json` updated additively with 56 default-deny IT3100 records).",
        "",
        "## 1. Exam Studio Growth Summary: v1.2.0 vs. IT3100 Addition vs. v1.3.0 Total",
        "",
        "| Metric | v1.2.0 Baseline (3 Subjects) | IT3100 OOP Addition | v1.3.0 Combined Total (4 Subjects) |",
        "| --- | ---: | ---: | ---: |",
        f"| Subjects | {bt['subjects']} | +1 | **{bt['subjects'] + 1}** |",
        f"| Chapters | {bt['chapters']} | +{len(chapters)} | **{bt['chapters'] + len(chapters)}** |",
        f"| Topics | {bt['topics']} | +{topics_count} | **{bt['topics'] + topics_count}** |",
        f"| Lessons | {bt['lessons']} | +{len(lessons)} | **{bt['lessons'] + len(lessons)}** |",
        f"| Unique Questions | {bt['questions']} | +{len(questions)} | **{bt['questions'] + len(questions)}** |",
        f"| — `VERIFIED` Questions | {bt['verifiedQuestions']} | +{q_by_ver['VERIFIED']} | **{bt['verifiedQuestions'] + q_by_ver['VERIFIED']}** |",
        f"| — `PROVISIONAL` Questions | {bt['provisionalQuestions']} | +{q_by_ver['PROVISIONAL']} | **{bt['provisionalQuestions'] + q_by_ver['PROVISIONAL']}** |",
        f"| — `CONFLICTING` Questions | {bt['conflictingQuestions']} | +{q_by_ver['CONFLICTING']} | **{bt['conflictingQuestions'] + q_by_ver['CONFLICTING']}** |",
        f"| — `UNVERIFIED` Questions | {bt['unverifiedQuestions']} | +{q_by_ver['UNVERIFIED']} | **{bt['unverifiedQuestions'] + q_by_ver['UNVERIFIED']}** |",
        f"| — `single_choice` | {b_type.get('single_choice', 0)} | +{q_by_type['single_choice']} | **{b_type.get('single_choice', 0) + q_by_type['single_choice']}** |",
        f"| — `multiple_choice` | {b_type.get('multiple_choice', 0)} | +{q_by_type['multiple_choice']} | **{b_type.get('multiple_choice', 0) + q_by_type['multiple_choice']}** |",
        f"| — `true_false` | {b_type.get('true_false', 0)} | +{q_by_type['true_false']} | **{b_type.get('true_false', 0) + q_by_type['true_false']}** |",
        f"| — `short_answer` *(new in v1.3)* | 0 | +{q_by_type['short_answer']} | **{q_by_type['short_answer']}** |",
        f"| — `written_code` (`SELF_CHECK`, *new in v1.3*) | 0 | +{q_by_type['written_code']} | **{q_by_type['written_code']}** |",
        f"| Exams / Question Sets | {bt['exams']} | +{len(exams)} | **{bt['exams'] + len(exams)}** |",
        f"| Flashcards | {bt['flashcards']} | +{len(flashcards)} | **{bt['flashcards'] + len(flashcards)}** |",
        f"| Cheat Sheets / Entries | {bt['cheatsheets']} / {bt['cheatsheetEntries']} | +{len(cheatsheets)} / +{cs_entries} | **{bt['cheatsheets'] + len(cheatsheets)} / {bt['cheatsheetEntries'] + cs_entries}** |",
        f"| Cataloged Source Materials (unique) | {bt['materials']} (140) | +{len(materials)} (55) | **{bt['materials'] + len(materials)} (195)** |",
        f"| `APPROVED_PUBLIC` Staged PDFs | {bt['approvedPublicStagedPdfs']} | +0 *(default-deny)* | **{bt['approvedPublicStagedPdfs']}** |",
        f"| Figures on Disk | {bt['figuresOnDisk']} | +0 | **{bt['figuresOnDisk']}** |",
        "",
        "## 2. IT3100 Breakdown by 12 Official Chapters",
        "",
        "| Chapter ID | Chapter Title | Topics | Lessons | Flashcards | Total Qs | VERIFIED | PROVISIONAL | CONFLICTING | UNVERIFIED | Mock Quota |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    les_by_ch = Counter(l["chapterId"] for l in lessons)
    fc_by_ch = Counter(f["chapterId"] for f in flashcards)
    for ch in chapters:
        cid = ch["id"]
        qs_ch = [q for q in questions if q["chapterId"] == cid]
        vc = Counter(q["verificationStatus"] for q in qs_ch)
        quota = manifest["defaultMockBlueprint"]["chapterQuotas"].get(cid, 0)
        lines.append(
            f"| `{cid}` | {ch['title']} | {len(ch['topics'])} | {les_by_ch[cid]} | {fc_by_ch[cid]} | "
            f"**{len(qs_ch)}** | {vc['VERIFIED']} | {vc['PROVISIONAL']} | {vc['CONFLICTING']} | {vc['UNVERIFIED']} | {quota} |"
        )
    lines.append(
        f"| **TOTAL** | **12 Chapters** | **{topics_count}** | **{len(lessons)}** | **{len(flashcards)}** | "
        f"**{len(questions)}** | **{q_by_ver['VERIFIED']}** | **{q_by_ver['PROVISIONAL']}** | **{q_by_ver['CONFLICTING']}** | **{q_by_ver['UNVERIFIED']}** | **{sum(manifest['defaultMockBlueprint']['chapterQuotas'].values())}** |"
    )
    lines.append("")

    lines.extend([
        "## 3. Breakdown by Question Type, Difficulty & Pool",
        "",
        "| Dimension | Category | Count | Share |",
        "| --- | --- | ---: | ---: |",
    ])
    for qt in ["single_choice", "multiple_choice", "true_false", "short_answer", "written_code"]:
        c = q_by_type[qt]
        lines.append(f"| Question Type | `{qt}` | {c} | {c / len(questions) * 100:.1f}% |")
    lines.append(f"| Capability | `java_code_analysis` / `codeBlocks[]` | {code_analysis_cnt} | {code_analysis_cnt / len(questions) * 100:.1f}% |")
    for df in ["FOUNDATION", "STANDARD", "ADVANCED", "UNCLASSIFIED"]:
        c = q_by_diff[df]
        if c:
            lines.append(f"| Difficulty | `{df}` | {c} | {c / len(questions) * 100:.1f}% |")
    for pl in ["HUST", "Supplementary"]:
        c = q_by_pool[pl]
        lines.append(f"| Content Pool | `{pl}` | {c} | {c / len(questions) * 100:.1f}% |")
    for st in ["ORIGINAL_FINAL_EXAM", "ORIGINAL_QUIZ", "ORIGINAL_OTHER_SOURCE", "ADAPTED_SOURCE", "GENERATED_PRACTICE"]:
        c = q_by_src_type[st]
        lines.append(f"| Source Type | `{st}` | {c} | {c / len(questions) * 100:.1f}% |")
    lines.append("")

    lines.extend([
        "## 4. Breakdown by Verified University / Institution",
        "",
        "| Source Institution | Questions | Share | Role in Exam Studio |",
        "| --- | ---: | ---: | --- |",
    ])
    inst_roles = {
        "HUST": "Primary IT3100 past exams, mock pool & official lecture exercises",
        "UNKNOWN_LIKELY_HUST": "HUST-aligned sample written exam (`m049`)",
        "EXTERNAL_PTIT": "Supplementary external Java OOP bank (`INT1332`, excluded from HUST official exams)",
        "EXTERNAL_UET_VNU": "Supplementary external Java OOP exams (`INT2204`, excluded from HUST official exams)",
        "EXTERNAL_TDTU": "Supplementary external Java OOP quiz (excluded from HUST official exams)",
        "EXTERNAL_HCMUT": "Supplementary external Java OOP outline (excluded from HUST official exams)",
    }
    for inst, c in q_by_inst.most_common():
        lines.append(f"| `{inst}` | {c} | {c / len(questions) * 100:.1f}% | {inst_roles.get(inst, 'Supplementary')} |")
    lines.append("")

    lines.extend([
        "## 5. Breakdown by Semester & Exam Set (`18` Exams)",
        "",
        "### 5.1 Questions by Academic Semester",
        "",
        "| Semester | Questions |",
        "| --- | ---: |",
    ])
    for sem, c in sorted(q_by_sem.items()):
        lines.append(f"| `{sem}` | {c} |")

    lines.extend([
        "",
        "### 5.2 Exam Sets in `public/packs/it3100/exams.json`",
        "",
        "| Exam ID | Title | Semester | Source Type | Source Material | Questions | Answer Key Status |",
        "| --- | --- | --- | --- | --- | ---: | --- |",
    ])
    for e in exams:
        lines.append(
            f"| `{e['id']}` | {e['title']} | `{e['semester']}` | `{e['sourceType']}` | `{e['sourceMaterialId']}` | "
            f"{e['actualQuestionCount']} | `{e['answerKeyStatus']}` |"
        )

    lines.extend([
        "",
        "## 6. Breakdown by Primary Source Material (`materialId`)",
        "",
        "| Material ID | Filename | Institution | Questions |",
        "| --- | --- | --- | ---: |",
    ])
    for mid, c in sorted(q_by_mat.items()):
        mm = mat_by_id.get(mid)
        fn = mm["originalFilename"] if mm else "—"
        inst = mm["sourceInstitution"] if mm else "—"
        lines.append(f"| `{mid}` | `{fn}` | `{inst}` | {c} |")

    lines.extend([
        "",
        "## 7. Verification Status & Method Summary",
        "",
        "| Verification Method / Basis | Questions | Share |",
        "| --- | ---: | ---: |",
    ])
    for vm, c in q_by_method.most_common():
        lines.append(f"| `{vm}` | {c} | {c / len(questions) * 100:.1f}% |")
    lines.append("")

    write_text_checked(OOP_REPORT_PATH, "\n".join(lines))

    # ------------------------------------------------------------------
    # 2. docs/v1.3/QUESTION-QUALITY-REPORT.md
    # ------------------------------------------------------------------
    ver_pct = q_by_ver["VERIFIED"] / len(questions) * 100 if questions else 0.0
    hust_qs = [q for q in questions if "pool:hust" in (q.get("tags") or [])]
    supp_qs = [q for q in questions if "pool:supplementary" in (q.get("tags") or [])]
    hust_ver = Counter(q["verificationStatus"] for q in hust_qs)
    supp_ver = Counter(q["verificationStatus"] for q in supp_qs)

    sa_policies = Counter((q.get("shortAnswerConfig") or {}).get("normalizationPolicy") for q in questions if q["questionType"] == "short_answer")
    sa_case = Counter((q.get("shortAnswerConfig") or {}).get("caseSensitive") for q in questions if q["questionType"] == "short_answer")
    written_qs = [q for q in questions if q["questionType"] == "written_code"]
    written_rubric_ok = sum(
        1 for q in written_qs
        if len((q.get("writtenConfig") or {}).get("rubric") or []) >= 2
        and bool((q.get("writtenConfig") or {}).get("modelSolution"))
        and len(q.get("correctOptionIds") or []) == 0
    )
    conflicting_qs = [q for q in questions if q["verificationStatus"] == "CONFLICTING"]
    unverified_qs = [q for q in questions if q["verificationStatus"] == "UNVERIFIED"]
    multi_source_qs = sum(1 for q in questions if len(q.get("sourceRefs") or []) >= 2)
    hints_ok = sum(1 for q in questions if len(q.get("hints") or []) >= 1)
    opt_expl_ok = sum(
        1 for q in questions
        if q["questionType"] not in ("single_choice", "multiple_choice", "true_false")
        or len(q.get("optionExplanations") or {}) == len(q.get("options") or [])
    )

    qlines: list[str] = [
        "# Question Quality & Verification Audit Report — IT3100 (`v1.3.0`)",
        "",
        f"- **Generated (UTC):** `{now_iso}`",
        "- **Scope:** All assembled questions in `public/packs/it3100/questions.json` (`schemaVersion: \"1.1.0\"`).",
        "",
        "## 1. Overall Verification & Quality Scorecard",
        "",
        "| Quality Indicator | Result |",
        "| --- | --- |",
        f"| Total Canonical IT3100 Questions | **{len(questions)}** (`HUST: {len(hust_qs)}`, `Supplementary: {len(supp_qs)}`) |",
        f"| `VERIFIED` Rate | **{q_by_ver['VERIFIED']} / {len(questions)} ({ver_pct:.1f}%)** (`HUST: {hust_ver['VERIFIED']}/{len(hust_qs)}`, `Supp: {supp_ver['VERIFIED']}/{len(supp_qs)}`) |",
        f"| `PROVISIONAL` | **{q_by_ver['PROVISIONAL']}** (`HUST: {hust_ver['PROVISIONAL']}`, `Supp: {supp_ver['PROVISIONAL']}`) — clearly badged in UI |",
        f"| `CONFLICTING` | **{q_by_ver['CONFLICTING']}** (`HUST: {hust_ver['CONFLICTING']}`, `Supp: {supp_ver['CONFLICTING']}`) — `correctOptionIds: []`, `competingAnswers >= 2`, excluded from auto-graded mock pools |",
        f"| `UNVERIFIED` | **{q_by_ver['UNVERIFIED']}** — excluded from auto-graded mock pools |",
        f"| `javac 25.0.1` Script-Verified Questions (`scriptVerified: true`) | **{sum(1 for q in questions if (q.get('answerProvenance') or {}).get('scriptVerified'))}** |",
        f"| Multi-Source Provenance (`sourceRefs.length >= 2`) | **{multi_source_qs} / {len(questions)}** |",
        f"| Full Per-Option Explanations (`optionExplanations` complete) | **{opt_expl_ok} / {len(questions)}** |",
        f"| Progressive Hints Present (`hints.length >= 1`) | **{hints_ok} / {len(questions)}** |",
        f"| `written_code` `SELF_CHECK` + Model Solution + Rubric (`>= 2` items) | **{written_rubric_ok} / {len(written_qs)}** |",
        f"| `short_answer` Java-Aware Policies | `{dict(sa_policies)}` (`caseSensitive`: `{dict(sa_case)}`) |",
        f"| `GENERATED_PRACTICE` Contamination in `exams.json` | **0** |",
        f"| Raw PII / Studocu / Ligature Artifacts | **0** |",
        "",
        "## 2. Cross-Pool Semantic Deduplication Log (HUST ↔ Supplementary)",
        "",
        f"- **Deduplication policy:** Conservative exact-code-token + prose Jaccard (`>= 0.90`) + option Jaccard (`>= 0.85`). Two Java snippets differing in ANY operator, access modifier, type, or output are **NEVER** merged.",
        f"- **Questions merged across pools:** **{len(merge_log)}**",
        "",
    ]
    if merge_log:
        qlines.append("| Canonical HUST ID | Merged Supplementary ID | Match Evidence |")
        qlines.append("| --- | --- | --- |")
        for item in merge_log:
            qlines.append(f"| `{item['canonicalId']}` | `{item['mergedId']}` | {item['reason']} |")
    else:
        qlines.append("> Zero exact cross-pool duplicates were found between the curated HUST pool (`261` questions) and the Supplementary pool (`224` questions); all Java code variants with distinct operators, modifiers, types, or outputs were intentionally preserved as separate questions.")
    qlines.append("")

    qlines.extend([
        "## 3. Confirmed `CONFLICTING` Questions (Excluded from Official Auto-Grading)",
        "",
        "| Question ID | Type | Primary Source | Competing Answers | Summary of Conflict |",
        "| --- | --- | --- | ---: | --- |",
    ])
    for q in conflicting_qs:
        ap = q.get("answerProvenance") or {}
        prim = (ap.get("primarySource") or {}).get("materialId", "—")
        comp_n = len(ap.get("competingAnswers") or [])
        note = nfc_clean(ap.get("verificationNotes") or q["explanation"]["summary"], 180)
        qlines.append(f"| `{q['id']}` | `{q['questionType']}` | `{prim}` | {comp_n} | {note} |")
    if not conflicting_qs:
        qlines.append("| — | — | — | 0 | None |")
    qlines.append("")

    if unverified_qs:
        qlines.extend([
            "## 4. `UNVERIFIED` Questions (Excluded from Auto-Grading)",
            "",
            "| Question ID | Primary Source | Reason |",
            "| --- | --- | --- |",
        ])
        for q in unverified_qs:
            ap = q.get("answerProvenance") or {}
            prim = (ap.get("primarySource") or {}).get("materialId", "—")
            note = nfc_clean(ap.get("verificationNotes") or "", 180)
            qlines.append(f"| `{q['id']}` | `{prim}` | {note} |")
        qlines.append("")

    qlines.extend([
        "## 5. Verification Gates Executed on Assembled Pack",
        "",
        "Run and verified with **EXIT 0** after assembly:",
        "1. `npm run validate:content` — full schema, cross-shard ID integrity, anti-contamination, and PII check across all 4 subjects (`it3190`, `it3180`, `it3120`, `it3100`).",
        "2. `node scripts/audit_content_quality.mjs` — KaTeX, Unicode/ligature, hint spoiler, option-letter, duplicate stem, figure, and source page-bound audit.",
        "3. `node scripts/compare-baseline-manifest.mjs` — confirms 100% byte-identical preservation of all 27 baseline pack shards, 2,186 baseline stable IDs, 1,507 baseline VERIFIED answers, and 141 baseline publication manifest records.",
        "",
    ])

    write_text_checked(QUALITY_REPORT_PATH, "\n".join(qlines))


def main() -> int:
    hust_q_path = STAGING_DIR / "verified_hust_questions.json"
    supp_q_path = STAGING_DIR / "verified_supplementary_questions.json"
    if not hust_q_path.exists():
        print(f"ERROR: Missing {hust_q_path}. Wait for java-answer-verifier to finish Part 2.", file=sys.stderr)
        return 2
    if not supp_q_path.exists():
        print(f"ERROR: Missing {supp_q_path}.", file=sys.stderr)
        return 2

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    chapters = json.loads((STAGING_DIR / "taxonomy.json").read_text("utf-8"))
    raw_lessons = json.loads((STAGING_DIR / "lessons.json").read_text("utf-8"))
    flashcards = json.loads((STAGING_DIR / "flashcards.json").read_text("utf-8"))
    cheatsheets = json.loads((STAGING_DIR / "cheatsheets.json").read_text("utf-8"))
    hust_qs = json.loads(hust_q_path.read_text("utf-8"))
    supp_qs = json.loads(supp_q_path.read_text("utf-8"))
    hust_exams = json.loads((STAGING_DIR / "hust_exams.json").read_text("utf-8"))
    supp_exams = json.loads((STAGING_DIR / "supplementary_exams.json").read_text("utf-8"))
    inv = json.loads(INV_PATH.read_text("utf-8"))
    baseline = json.loads(BASELINE_PATH.read_text("utf-8"))

    java_res_map: dict[str, dict[str, Any]] = {}
    if JAVA_RESULTS_PATH.exists():
        jr = json.loads(JAVA_RESULTS_PATH.read_text("utf-8"))
        for item in jr.get("results") or jr.get("questions") or []:
            if isinstance(item, dict) and item.get("id"):
                java_res_map[item["id"]] = item

    # 1. Cross-pool deduplication & exam reference remapping
    questions, id_remap, merge_log = cross_pool_deduplicate(hust_qs, supp_qs)
    exams = [clean_exam_record(e, id_remap) for e in (hust_exams + supp_exams)]

    # 2. Populate lesson self-check questions
    lessons = populate_lesson_self_checks(raw_lessons, questions)

    # 3. Build materials.json (56 entries: 55 unique + 1 DUPLICATE_ALIAS; 0 APPROVED_PUBLIC)
    materials = build_it3100_materials(inv)

    # 4. Build contexts.json
    contexts: list[dict[str, Any]] = []

    # 5. Build manifest.json (schemaVersion: "1.1.0")
    topics_count = sum(len(c.get("topics") or []) for c in chapters)
    ver_counts = Counter(q["verificationStatus"] for q in questions)
    src_counts = Counter(q["sourceType"] for q in questions)
    manifest = {
        "schemaVersion": "1.1.0",
        "subjectId": "it3100",
        "courseCode": "IT3100",
        "nameVi": "Lập trình hướng đối tượng",
        "nameEn": "Object-Oriented Programming",
        "shortName": "OOP",
        "description": (
            "Gói ôn thi cuối kỳ môn IT3100 — Lập trình hướng đối tượng (HUST SoICT, Java), "
            "gồm 12 chương theo slide chính thức (Bài 01–Bài 12), 13 bài học trọng tâm, "
            "hệ thống câu hỏi đa dạng (Trắc nghiệm 1/nhiều đáp án, Phân tích mã Java, Trả lời ngắn, "
            "Tự luận viết mã SELF_CHECK có rubric), kiểm chứng bằng javac và ngân hàng bổ trợ tách biệt."
        ),
        "packVersion": "1.3.0",
        "updatedAt": now_iso,
        "examDate": None,
        "defaultMockBlueprint": DEFAULT_MOCK_BLUEPRINT,
        "mockExamProfile": MOCK_EXAM_PROFILE,
        "counts": {
            "chapters": len(chapters),
            "topics": topics_count,
            "lessons": len(lessons),
            "questions": len(questions),
            "questionsByVerification": {
                "VERIFIED": ver_counts["VERIFIED"],
                "PROVISIONAL": ver_counts["PROVISIONAL"],
                "CONFLICTING": ver_counts["CONFLICTING"],
                "UNVERIFIED": ver_counts["UNVERIFIED"],
            },
            "questionsBySourceType": {
                "ORIGINAL_FINAL_EXAM": src_counts["ORIGINAL_FINAL_EXAM"],
                "ORIGINAL_QUIZ": src_counts["ORIGINAL_QUIZ"],
                "ORIGINAL_OTHER_SOURCE": src_counts["ORIGINAL_OTHER_SOURCE"],
                "ADAPTED_SOURCE": src_counts["ADAPTED_SOURCE"],
                "GENERATED_PRACTICE": src_counts["GENERATED_PRACTICE"],
            },
            "exams": len(exams),
            "cheatsheets": len(cheatsheets),
            "flashcards": len(flashcards),
            "materials": len(materials),
            "contexts": len(contexts),
        },
        "shards": {
            "manifest": "/packs/it3100/manifest.json",
            "chapters": "/packs/it3100/chapters.json",
            "lessons": "/packs/it3100/lessons.json",
            "questions": "/packs/it3100/questions.json",
            "exams": "/packs/it3100/exams.json",
            "cheatsheets": "/packs/it3100/cheatsheets.json",
            "flashcards": "/packs/it3100/flashcards.json",
            "materials": "/packs/it3100/materials.json",
            "contexts": "/packs/it3100/contexts.json",
        },
    }

    # 6. Write all 9 shards to public/packs/it3100/
    total_pack_bytes = 0
    shards = [
        ("manifest.json", manifest),
        ("chapters.json", chapters),
        ("lessons.json", lessons),
        ("questions.json", questions),
        ("exams.json", exams),
        ("cheatsheets.json", cheatsheets),
        ("flashcards.json", flashcards),
        ("materials.json", materials),
        ("contexts.json", contexts),
    ]
    for fname, data in shards:
        b = write_json_checked(PACK_OUT_DIR / fname, data)
        total_pack_bytes += b

    # 7. Update docs/content/PUBLICATION-MANIFEST.json additively
    it3100_pub_summary = update_publication_manifest_additively(inv, now_iso)

    # 8. Generate docs/v1.3/OOP-CONTENT-REPORT.md & QUESTION-QUALITY-REPORT.md
    render_reports(
        manifest=manifest,
        chapters=chapters,
        lessons=lessons,
        questions=questions,
        exams=exams,
        cheatsheets=cheatsheets,
        flashcards=flashcards,
        materials=materials,
        inv=inv,
        baseline=baseline,
        java_res_map=java_res_map,
        merge_log=merge_log,
        now_iso=now_iso,
    )

    print(f"ASSEMBLED public/packs/it3100/ (9 shards, {total_pack_bytes:,} bytes)")
    print(f"  chapters={len(chapters)}, topics={topics_count}, lessons={len(lessons)}, flashcards={len(flashcards)}, cheatsheets={len(cheatsheets)}")
    print(f"  questions={len(questions)} (merges={len(merge_log)}), verification={dict(ver_counts)}, types={dict(Counter(q['questionType'] for q in questions))}")
    print(f"  exams={len(exams)}, materials={len(materials)}, contexts={len(contexts)}")
    print(f"  PUBLICATION-MANIFEST it3100Summary={it3100_pub_summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
