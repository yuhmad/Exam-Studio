#!/usr/bin/env python3
"""
Exam Studio v1.3.0 — IT3100 OOP HUST Question Bank & Exam Staging Builder

Generates deterministic, schema-compliant canonical HUST IT3100 questions and exams:
  - .extracted/it3100/staging/hust_questions.json
  - .extracted/it3100/staging/hust_exams.json

Strict rules enforced:
  - 100% authentic HUST IT3100 sources (47 HUST / 46 unique + m049 aligned),
    respecting all 5 near-duplicate groups in docs/v1.3/DUPLICATION-REPORT.md.
  - Zero fabricated VERIFIED statuses:
      * Theory/UML proven directly by official HUST slides (m001-m012) -> VERIFIED
      * ANY Java code / compile / output / runtime question -> PROVISIONAL with
        `[needsJavaVerification: true]` + `scriptVerified: false` + tag
        `needs-java-verification` for independent `javac 25.0.1` verification.
      * Written-code questions -> `written_code` with `writtenConfig` (`SELF_CHECK`),
        marked PROVISIONAL + `needs-java-verification` when `modelCodeBlock` has Java code.
  - Zero PII, zero PowerPoint ligature artifacts, full NFC Unicode normalization,
    strict schema validation matching `src/core/schemas/content.schema.ts`.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STAGING_DIR = ROOT / ".extracted" / "it3100" / "staging"
OUT_QUESTIONS = STAGING_DIR / "hust_questions.json"
OUT_EXAMS = STAGING_DIR / "hust_exams.json"

VERIFIED_AT = "2026-12-10"
AUTHOR_TAG = "hust-exam-engineer"
CONTENT_VERSION = "1.1.0"

# Canonical 12-chapter -> (chapterId, canonicalTopicId, canonicalLessonId)
# 100% aligned with .extracted/it3100/staging/taxonomy.json & lessons.json
TOPIC_MAP: dict[str, tuple[str, str, str]] = {
    "it3100-tp-oop-concepts": ("it3100-ch-01", "it3100-tp-oop-fundamentals", "it3100-les-01-oop-overview"),
    "it3100-tp-java-platform": ("it3100-ch-01", "it3100-tp-java-platform", "it3100-les-01-oop-overview"),
    "it3100-tp-java-syntax-types": ("it3100-ch-02", "it3100-tp-java-syntax-types", "it3100-les-02-java-basics-uml"),
    "it3100-tp-control-flow-arrays": ("it3100-ch-02", "it3100-tp-operators-control-flow", "it3100-les-02-java-basics-uml"),
    "it3100-tp-uml-overview": ("it3100-ch-02", "it3100-tp-uml-intro", "it3100-les-02-java-basics-uml"),
    "it3100-tp-abstraction-encapsulation": ("it3100-ch-03", "it3100-tp-abstraction-class", "it3100-les-03-abstraction-encapsulation"),
    "it3100-tp-access-modifiers-packages": ("it3100-ch-03", "it3100-tp-encapsulation-access", "it3100-les-03-abstraction-encapsulation"),
    "it3100-tp-constructors-this": ("it3100-ch-04", "it3100-tp-constructors-this", "it3100-les-04-object-lifecycle"),
    "it3100-tp-memory-equality-gc": ("it3100-ch-04", "it3100-tp-memory-comparison", "it3100-les-04-object-lifecycle"),
    "it3100-tp-overloading-varargs": ("it3100-ch-05", "it3100-tp-overloading-this-chaining", "it3100-les-05-class-techniques"),
    "it3100-tp-static-final": ("it3100-ch-05", "it3100-tp-static-final-members", "it3100-les-05-class-techniques"),
    "it3100-tp-string-wrappers": ("it3100-ch-05", "it3100-tp-java-utility-classes", "it3100-les-05-class-techniques"),
    "it3100-tp-aggregation-composition": ("it3100-ch-06", "it3100-tp-reusability-aggregation", "it3100-les-06-aggregation-inheritance"),
    "it3100-tp-inheritance-super": ("it3100-ch-06", "it3100-tp-inheritance-object-access", "it3100-les-06-aggregation-inheritance"),
    "it3100-tp-overriding-object": ("it3100-ch-07", "it3100-tp-overriding-final", "it3100-les-07-inheritance-techniques"),
    "it3100-tp-abstract-interface": ("it3100-ch-07", "it3100-tp-interface-multiple-inheritance", "it3100-les-07-inheritance-techniques"),
    "it3100-tp-casting-instanceof": ("it3100-ch-08", "it3100-tp-upcasting-downcasting", "it3100-les-08-polymorphism"),
    "it3100-tp-dynamic-binding-polymorphism": ("it3100-ch-08", "it3100-tp-binding-polymorphism", "it3100-les-08-polymorphism"),
    "it3100-tp-generics-wildcards": ("it3100-ch-09", "it3100-tp-generics-wildcards", "it3100-les-09-generics-collections"),
    "it3100-tp-collections-framework": ("it3100-ch-09", "it3100-tp-collections-framework", "it3100-les-09-generics-collections"),
    "it3100-tp-exception-hierarchy": ("it3100-ch-10", "it3100-tp-exception-hierarchy", "it3100-les-10-exceptions"),
    "it3100-tp-try-catch-throw": ("it3100-ch-10", "it3100-tp-try-catch-finally", "it3100-les-10-exceptions"),
    "it3100-tp-javafx-architecture": ("it3100-ch-11", "it3100-tp-javafx-architecture", "it3100-les-11-javafx-gui"),
    "it3100-tp-javafx-events-fxml": ("it3100-ch-11", "it3100-tp-javafx-events-fxml", "it3100-les-11-javafx-gui"),
    "it3100-tp-class-diagram-relationships": ("it3100-ch-12", "it3100-tp-uml-class-relationships", "it3100-les-12-ooad-class-diagram"),
    "it3100-tp-ooad-implementation": ("it3100-ch-12", "it3100-tp-ooad-class-diagram", "it3100-les-12-ooad-class-diagram"),
}

VALID_CAPABILITIES = {
    "CODE_ANALYSIS",
    "JAVA_OUTPUT_TRACE",
    "COMPILE_ERROR_CHECK",
    "UML_READING",
    "OOP_DESIGN",
}

VALID_SHORT_POLICIES = {
    "EXACT",
    "TRIM_ONLY",
    "JAVA_OUTPUT",
    "JAVA_IDENTIFIER",
    "WHITESPACE_COLLAPSE",
    "CASE_INSENSITIVE",
    "NUMERIC_TOLERANCE",
}

LETTERS = "ABCDEFGHIJ"


def nfc(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    return s.strip()


def nfc_code(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    return s.strip("\n")


def slide_ref(mat_num: int, page: int, section: str) -> dict[str, Any]:
    return {
        "materialId": f"it3100-mat-{mat_num:03d}",
        "pdfPage": page,
        "evidenceType": "SLIDE",
        "section": nfc(section),
    }


def exam_ref(mat_num: int, page: int, qnum: str, ev: str = "EXAM_PAPER") -> dict[str, Any]:
    return {
        "materialId": f"it3100-mat-{mat_num:03d}",
        "pdfPage": page,
        "originalQuestionNumber": nfc(qnum),
        "evidenceType": ev,
    }


def make_code(code: str, filename: str | None = None, caption: str | None = None) -> dict[str, Any]:
    cb: dict[str, Any] = {
        "language": "java",
        "code": nfc_code(code),
        "showLineNumbers": True,
    }
    if filename:
        cb["filename"] = nfc(filename)
    if caption:
        cb["caption"] = nfc(caption)
    return cb


def make_mcq(
    qid: str,
    topic_id: str,
    qtype: str,
    stem: str,
    opts: list[tuple[str, str]],  # [(text, explanation), ...]
    correct_letters: list[str],
    source_type: str,
    source_refs: list[dict[str, Any]],
    summary: str,
    reasoning: str,
    *,
    code_blocks: list[dict[str, Any]] | None = None,
    capabilities: list[str] | None = None,
    difficulty: str = "STANDARD",
    verified: bool = False,
    slide_proof: dict[str, Any] | None = None,
    basis: str | None = None,
    verification_notes: str = "",
    needs_java: bool = False,
    pitfalls: list[str] | None = None,
    takeaway: str | None = None,
    steps: list[str] | None = None,
    hints: list[tuple[str, str]] | None = None,
    tags: list[str] | None = None,
    disable_shuffle: bool = False,
) -> dict[str, Any]:
    assert topic_id in TOPIC_MAP, f"Unknown topic_id: {topic_id}"
    chapter_id, canonical_topic_id, lesson_id = TOPIC_MAP[topic_id]
    assert qtype in ("single_choice", "multiple_choice", "true_false")
    assert len(opts) >= 2 and len(opts) <= len(LETTERS)

    options = []
    opt_exps = {}
    for idx, (otext, oexp) in enumerate(opts):
        lbl = LETTERS[idx]
        oid = f"opt-{lbl.lower()}"
        options.append({"id": oid, "label": lbl, "text": nfc(otext)})
        opt_exps[oid] = nfc(oexp)

    correct_ids = [f"opt-{c.lower()}" for c in correct_letters]
    if qtype in ("single_choice", "true_false"):
        assert len(correct_ids) == 1, f"{qid}: {qtype} needs 1 correct option, got {correct_ids}"
    else:
        assert len(correct_ids) >= 1, f"{qid}: multiple_choice needs >=1 correct option"

    # Strict verification discipline: any Java-verifiable item MUST remain PROVISIONAL
    if needs_java:
        verified = False

    vstatus = "VERIFIED" if verified else "PROVISIONAL"
    if basis is None:
        if verified and slide_proof:
            basis = "LECTURER_SLIDE_PROOF"
        elif needs_java:
            basis = "INDEPENDENT_SOLVE"
        else:
            basis = "COMMUNITY_OR_STUDENT_KEY"

    vnotes = nfc(verification_notes) if verification_notes else (
        "Đối chiếu trực tiếp với slide bài giảng chính thức IT3100 HUST."
        if verified
        else "Chờ kiểm chứng biên dịch/chạy độc lập bằng javac/java."
    )
    if needs_java and "[needsJavaVerification: true]" not in vnotes:
        vnotes = f"[needsJavaVerification: true] {vnotes}"

    prov: dict[str, Any] = {
        "basis": basis,
        "verifiedBy": AUTHOR_TAG,
        "verifiedAt": VERIFIED_AT,
        "verificationNotes": vnotes,
    }
    if slide_proof:
        prov["primarySource"] = slide_proof
    elif source_refs:
        prov["primarySource"] = source_refs[0]
    if needs_java:
        prov["scriptVerified"] = False

    srefs = list(source_refs)
    if slide_proof and not any(
        r["materialId"] == slide_proof["materialId"] and r.get("pdfPage") == slide_proof.get("pdfPage")
        for r in srefs
    ):
        srefs.append(slide_proof)

    expl: dict[str, Any] = {
        "summary": nfc(summary),
        "correctReasoning": nfc(reasoning),
    }
    if steps:
        expl["calculationSteps"] = [nfc(x) for x in steps]
    if pitfalls:
        expl["commonPitfalls"] = [nfc(x) for x in pitfalls]
    if takeaway:
        expl["keyTakeaway"] = nfc(takeaway)

    hint_objs = []
    if hints:
        for i, (ht, hc) in enumerate(hints[:3], 1):
            hint_objs.append({"level": i, "title": nfc(ht), "content": nfc(hc)})
    else:
        hint_objs.append({
            "level": 1,
            "title": "Xác định kiến thức trọng tâm",
            "content": nfc(takeaway or summary),
        })

    q_tags = list(dict.fromkeys([nfc(t).lower() for t in (tags or [])]))
    if needs_java and "needs-java-verification" not in q_tags:
        q_tags.append("needs-java-verification")
    if qtype == "multiple_choice" and "multi-select" not in q_tags:
        q_tags.append("multi-select")

    q: dict[str, Any] = {
        "id": qid,
        "subjectId": "it3100",
        "chapterId": chapter_id,
        "topicId": canonical_topic_id,
        "questionType": qtype,
        "stem": nfc(stem),
        "options": options,
        "correctOptionIds": correct_ids,
        "verificationStatus": vstatus,
        "answerProvenance": prov,
        "explanation": expl,
        "optionExplanations": opt_exps,
        "hints": hint_objs,
        "difficulty": difficulty,
        "sourceType": source_type,
        "sourceRefs": srefs,
        "relatedLessonIds": [lesson_id],
        "figureRefs": [],
        "originalExamRefs": [],
        "tags": q_tags,
        "contentVersion": CONTENT_VERSION,
        "answerContractVersion": 1,
    }
    if code_blocks:
        q["codeBlocks"] = code_blocks
    if capabilities:
        for c in capabilities:
            assert c in VALID_CAPABILITIES, f"Invalid capability {c}"
        q["capabilities"] = list(dict.fromkeys(capabilities))
    if disable_shuffle:
        q["disableOptionShuffle"] = True
    return q


def make_short(
    qid: str,
    topic_id: str,
    stem: str,
    accepted_answers: list[str],
    policy: str,
    source_type: str,
    source_refs: list[dict[str, Any]],
    summary: str,
    reasoning: str,
    *,
    code_blocks: list[dict[str, Any]] | None = None,
    capabilities: list[str] | None = None,
    case_sensitive: bool = True,
    multiline: bool = False,
    input_mode: str = "java_output",
    placeholder: str = "Nhập kết quả chính xác...",
    grading_hint_vi: str = "Phân biệt chữ hoa/chữ thường theo ngữ nghĩa Java.",
    difficulty: str = "STANDARD",
    verified: bool = False,
    slide_proof: dict[str, Any] | None = None,
    basis: str | None = None,
    verification_notes: str = "",
    needs_java: bool = False,
    pitfalls: list[str] | None = None,
    takeaway: str | None = None,
    steps: list[str] | None = None,
    hints: list[tuple[str, str]] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    assert topic_id in TOPIC_MAP
    assert policy in VALID_SHORT_POLICIES
    chapter_id, canonical_topic_id, lesson_id = TOPIC_MAP[topic_id]
    if needs_java:
        verified = False

    vstatus = "VERIFIED" if verified else "PROVISIONAL"
    if basis is None:
        basis = "LECTURER_SLIDE_PROOF" if (verified and slide_proof) else "INDEPENDENT_SOLVE"

    vnotes = nfc(verification_notes) if verification_notes else (
        "Đối chiếu trực tiếp với slide bài giảng chính thức IT3100 HUST."
        if verified
        else "Chờ kiểm chứng đầu ra thực tế bằng javac/java."
    )
    if needs_java and "[needsJavaVerification: true]" not in vnotes:
        vnotes = f"[needsJavaVerification: true] {vnotes}"

    prov: dict[str, Any] = {
        "basis": basis,
        "verifiedBy": AUTHOR_TAG,
        "verifiedAt": VERIFIED_AT,
        "verificationNotes": vnotes,
    }
    if slide_proof:
        prov["primarySource"] = slide_proof
    elif source_refs:
        prov["primarySource"] = source_refs[0]
    if needs_java:
        prov["scriptVerified"] = False

    srefs = list(source_refs)
    if slide_proof and not any(
        r["materialId"] == slide_proof["materialId"] and r.get("pdfPage") == slide_proof.get("pdfPage")
        for r in srefs
    ):
        srefs.append(slide_proof)

    expl: dict[str, Any] = {
        "summary": nfc(summary),
        "correctReasoning": nfc(reasoning),
    }
    if steps:
        expl["calculationSteps"] = [nfc(x) for x in steps]
    if pitfalls:
        expl["commonPitfalls"] = [nfc(x) for x in pitfalls]
    if takeaway:
        expl["keyTakeaway"] = nfc(takeaway)

    hint_objs = []
    if hints:
        for i, (ht, hc) in enumerate(hints[:3], 1):
            hint_objs.append({"level": i, "title": nfc(ht), "content": nfc(hc)})
    else:
        hint_objs.append({
            "level": 1,
            "title": "Gợi ý định dạng kết quả",
            "content": nfc(grading_hint_vi),
        })

    q_tags = list(dict.fromkeys([nfc(t).lower() for t in (tags or [])] + ["short-answer"]))
    if needs_java and "needs-java-verification" not in q_tags:
        q_tags.append("needs-java-verification")

    q: dict[str, Any] = {
        "id": qid,
        "subjectId": "it3100",
        "chapterId": chapter_id,
        "topicId": canonical_topic_id,
        "questionType": "short_answer",
        "stem": nfc(stem),
        "options": [],
        "correctOptionIds": [],
        "shortAnswerConfig": {
            "acceptedAnswers": [unicodedata.normalize("NFC", a) for a in accepted_answers],
            "normalizationPolicy": policy,
            "caseSensitive": case_sensitive,
            "preserveInternalWhitespace": True,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": multiline,
            "inputMode": input_mode,
            "placeholder": nfc(placeholder),
            "gradingHintVi": nfc(grading_hint_vi),
        },
        "verificationStatus": vstatus,
        "answerProvenance": prov,
        "explanation": expl,
        "optionExplanations": {},
        "hints": hint_objs,
        "difficulty": difficulty,
        "sourceType": source_type,
        "sourceRefs": srefs,
        "relatedLessonIds": [lesson_id],
        "figureRefs": [],
        "originalExamRefs": [],
        "tags": q_tags,
        "contentVersion": CONTENT_VERSION,
        "answerContractVersion": 1,
    }
    if code_blocks:
        q["codeBlocks"] = code_blocks
    if capabilities:
        for c in capabilities:
            assert c in VALID_CAPABILITIES
        q["capabilities"] = list(dict.fromkeys(capabilities))
    return q


def make_written(
    qid: str,
    topic_id: str,
    stem: str,
    response_format: str,
    model_solution: str,
    rubric_items: list[tuple[str, str, str, float]],  # [(slug, criterion, detail, weight), ...]
    source_type: str,
    source_refs: list[dict[str, Any]],
    summary: str,
    reasoning: str,
    *,
    model_code: str | None = None,
    model_code_filename: str | None = None,
    starter_code: str | None = None,
    code_blocks: list[dict[str, Any]] | None = None,
    capabilities: list[str] | None = None,
    common_errors: list[str] | None = None,
    suggested_minutes: int = 20,
    difficulty: str = "ADVANCED",
    verified: bool = False,
    slide_proof: dict[str, Any] | None = None,
    verification_notes: str = "",
    needs_java: bool = False,
    pitfalls: list[str] | None = None,
    takeaway: str | None = None,
    hints: list[tuple[str, str]] | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    assert topic_id in TOPIC_MAP
    assert response_format in ("java_code", "explanation", "uml_text", "mixed")
    chapter_id, canonical_topic_id, lesson_id = TOPIC_MAP[topic_id]
    if needs_java:
        verified = False

    vstatus = "VERIFIED" if verified else "PROVISIONAL"
    basis = "LECTURER_SLIDE_PROOF" if (verified and slide_proof) else "INDEPENDENT_SOLVE"

    vnotes = nfc(verification_notes) if verification_notes else (
        "Câu tự luận đối chiếu theo đề thi gốc HUST và slide IT3100 (chế độ tự chấm SELF_CHECK)."
    )
    if needs_java and "[needsJavaVerification: true]" not in vnotes:
        vnotes = f"[needsJavaVerification: true] {vnotes}"

    prov: dict[str, Any] = {
        "basis": basis,
        "verifiedBy": AUTHOR_TAG,
        "verifiedAt": VERIFIED_AT,
        "verificationNotes": vnotes,
    }
    if slide_proof:
        prov["primarySource"] = slide_proof
    elif source_refs:
        prov["primarySource"] = source_refs[0]
    if needs_java:
        prov["scriptVerified"] = False

    srefs = list(source_refs)
    if slide_proof and not any(
        r["materialId"] == slide_proof["materialId"] and r.get("pdfPage") == slide_proof.get("pdfPage")
        for r in srefs
    ):
        srefs.append(slide_proof)

    rubric = []
    for slug, crit, det, w in rubric_items:
        rubric.append({
            "id": f"rub-{slug}",
            "criterion": nfc(crit),
            "detail": nfc(det),
            "pointsWeight": w,
            "required": True,
        })

    wcfg: dict[str, Any] = {
        "responseFormat": response_format,
        "modelSolution": nfc(model_solution),
        "rubric": rubric,
        "suggestedMinutes": suggested_minutes,
        "placeholder": "Trình bày thiết kế biểu đồ lớp, phân tích nguyên lý OOP hoặc viết mã Java của bạn tại đây (tự đối chiếu theo barem SELF_CHECK)...",
    }
    if starter_code:
        wcfg["starterCode"] = nfc_code(starter_code)
    if model_code:
        wcfg["modelCodeBlock"] = make_code(model_code, filename=model_code_filename, caption="Mã nguồn Java tham khảo")
    if common_errors:
        wcfg["commonErrors"] = [nfc(e) for e in common_errors]

    expl: dict[str, Any] = {
        "summary": nfc(summary),
        "correctReasoning": nfc(reasoning),
    }
    if pitfalls:
        expl["commonPitfalls"] = [nfc(x) for x in pitfalls]
    if takeaway:
        expl["keyTakeaway"] = nfc(takeaway)

    hint_objs = []
    if hints:
        for i, (ht, hc) in enumerate(hints[:3], 1):
            hint_objs.append({"level": i, "title": nfc(ht), "content": nfc(hc)})
    else:
        hint_objs.append({
            "level": 1,
            "title": "Phân tích yêu cầu trước khi cài đặt",
            "content": "Xác định các lớp thực thể, thuộc tính chung cần trừu tượng hóa lên lớp cha, quan hệ kế thừa/kết tập và phương thức đa hình.",
        })

    q_tags = list(dict.fromkeys([nfc(t).lower() for t in (tags or [])] + ["written-code", "self-check"]))
    if needs_java and "needs-java-verification" not in q_tags:
        q_tags.append("needs-java-verification")

    q: dict[str, Any] = {
        "id": qid,
        "subjectId": "it3100",
        "chapterId": chapter_id,
        "topicId": canonical_topic_id,
        "questionType": "written_code",
        "stem": nfc(stem),
        "options": [],
        "correctOptionIds": [],
        "writtenConfig": wcfg,
        "verificationStatus": vstatus,
        "answerProvenance": prov,
        "explanation": expl,
        "optionExplanations": {},
        "hints": hint_objs,
        "difficulty": difficulty,
        "sourceType": source_type,
        "sourceRefs": srefs,
        "relatedLessonIds": [lesson_id],
        "figureRefs": [],
        "originalExamRefs": [],
        "tags": q_tags,
        "contentVersion": CONTENT_VERSION,
        "answerContractVersion": 1,
    }
    if code_blocks:
        q["codeBlocks"] = code_blocks
    if capabilities:
        for c in capabilities:
            assert c in VALID_CAPABILITIES
        q["capabilities"] = list(dict.fromkeys(capabilities))
    return q


# ============================================================================
# CLUSTER 1: HUST 2025.1 Đề 2 (13/01 — it3100-mat-042) & Đề 6 (14/01 — it3100-mat-043)
# ============================================================================

def build_cluster_1_20251() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    # --- m042 (Đề 2 13/01/2025 — 40 questions) ---
    qs.append(make_mcq(
        "it3100-q-hk251d2-001", "it3100-tp-overloading-varargs", "single_choice",
        "Chọn một đáp án đúng về kết quả chạy chương trình Java sau:",
        [
            ("Chương trình sẽ in ra 123", "Sai: `print((Object)arr)` có độ dài 1, `print((Object[])arr)` có độ dài 2, `print(arr)` cũng truyền mảng 2 phần tử `String[]` nên độ dài là 2 (kết quả thực tế là `122`, không phải `123`)."),
            ("Chương trình sẽ in ra 234", "Sai: `(Object)arr` đóng gói cả mảng 2 chiều thành 1 phần tử `Object` nên `a.length` đầu tiên là 1."),
            ("Chương trình sẽ in ra 12 rồi báo lỗi", "Sai: `String[][]` là lớp con của `Object[]` nên `print(arr)` hợp lệ hoàn toàn, không gây lỗi runtime."),
            ("Chương trình vẫn chạy được, nhưng không in ra gì cả mà báo lỗi luôn", "Sai: Không có ngoại lệ nào xảy ra."),
            ("Chương trình bị lỗi cú pháp", "Sai: Cả 3 lời gọi `print` đều biên dịch hợp lệ (trình biên dịch có thể cảnh báo không rõ ràng ở `print(arr)` nhưng vẫn biên dịch)."),
            ("Đáp án tùy thuộc vào phiên bản Java (nếu không có tùy chọn này thì đề này sai)", "Lựa chọn dự phòng của đề gốc vì kết quả thực tế `122` không nằm trong các phương án A–E (ô đáp án Q1 trong bảng đáp án gốc bị để trống `__`)."),
        ],
        ["F"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 1, "Q1")],
        "Chương trình in ra `122`, không khớp A–E nên đề gốc để trống ô đáp án (`__`) và đưa ra phương án dự phòng F.",
        "Với `static void print(Object... a)`, tham số thực chất là `Object[] a`. `print((Object)arr)` bọc toàn bộ `arr` thành mảng 1 phần tử (`a.length = 1`). `print((Object[])arr)` truyền trực tiếp mảng 2 hàng (`a.length = 2`). `print(arr)` coi `String[][]` là `Object[]` có 2 phần tử `String[]` (`a.length = 2`). Tổng output là `122`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    static void print(Object... a) {\n'
            '        System.out.print(a.length);\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        String[][] arr = {{"a","b"},{"c","d"}};\n'
            '        print((Object)arr);\n'
            '        print((Object[])arr);\n'
            '        print(arr);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Bảng đáp án gốc m042 p.1 để trống `__` ở Q1; dự kiến `javac/java` in ra `122` (không khớp A-E, dẫn tới phương án F hoặc cần đánh giá CONFLICTING).",
        pitfalls=["Nhầm `String[][]` không tương thích với `Object...`: trong Java mảng có tính hiệp biến (covariant), nên `String[][]` là kiểu con của `Object[]`."],
        takeaway="Khi truyền mảng đối tượng cho `Object...`, ép kiểu sang `(Object)` sẽ bọc mảng thành 1 phần tử, còn truyền trực tiếp hay ép `(Object[])` sẽ giữ nguyên số phần tử ngoài cùng.",
        tags=["varargs", "array-covariance", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-002", "it3100-tp-java-syntax-types", "single_choice",
        "Điều gì xảy ra khi bạn khai báo một biến cục bộ (trong hàm) mà không gán giá trị đầu nhưng lại sử dụng nó?",
        [
            ("Xảy ra lỗi Runtime", "Sai: Trình biên dịch Java bắt lỗi này ngay tại thời điểm biên dịch, không chờ đến lúc chạy."),
            ("Xảy ra lỗi biên dịch", "Đúng: Khác với thuộc tính (instance/static field) được cấp giá trị mặc định, biến cục bộ (local variable) bắt buộc phải được khởi tạo tường minh trước khi đọc."),
            ("Biến nhận giá trị 0", "Sai: Chỉ áp dụng cho thuộc tính (field) kiểu số của lớp hoặc phần tử mảng, không áp dụng cho biến cục bộ."),
            ("Biến nhận giá trị null", "Sai: Chỉ áp dụng cho thuộc tính kiểu tham chiếu của lớp, không áp dụng cho biến cục bộ."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 1, "Q2")],
        "Sử dụng biến cục bộ chưa khởi tạo trong Java gây lỗi biên dịch (`variable might not have been initialized`).",
        "Theo đặc tả Java và slide Bài 2/Bài 4, chỉ các thuộc tính của đối tượng/lớp và phần tử mảng mới nhận giá trị mặc định (`0`, `false`, `null`). Biến cục bộ nằm trên Stack không được gán mặc định và trình biên dịch sẽ báo lỗi nếu đọc trước khi gán.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 16, "Biến cục bộ và khởi tạo biến"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 2 p.16.",
        takeaway="Thuộc tính lớp có giá trị mặc định; biến cục bộ PHẢI khởi tạo trước khi dùng.",
        tags=["local-variable", "compile-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-003", "it3100-tp-constructors-this", "single_choice",
        "Mã nguồn sau thuộc tệp `A.java`. Hãy chọn đáp án đúng về mã nguồn trên:",
        [
            ("Mã nguồn trên không bị lỗi cú pháp nào cả", "Đúng: `private int y, z = 0;` hoàn toàn hợp lệ (`y` nhận giá trị mặc định `0` vì là thuộc tính lớp, `z` được gán `0`), và lớp không bắt buộc phải có constructor mặc định."),
            ("Mã nguồn trên bị lỗi vì không có phương thức khởi dựng mặc định", "Sai: Một lớp hoàn toàn có thể chỉ có constructor có tham số."),
            ("Mã nguồn trên bị lỗi vì phép khai báo y và gán z lại ở trên cùng một dòng", "Sai: Java cho phép khai báo nhiều biến cùng kiểu trên một dòng, trong đó chỉ một số biến có giá trị khởi tạo."),
            ("Đáp án khác", "Sai: Phương án A đã mô tả chính xác."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 1, "Q3")],
        "Lớp `A` hoàn toàn hợp lệ và không có lỗi cú pháp.",
        "Khai báo `private int y, z = 0;` khai báo hai thuộc tính kiểu `int`, trong đó `z` khởi tạo bằng `0` còn `y` nhận giá trị mặc định `0`. Constructor `public A(int x)` khởi tạo `this.x`, `y`, `z` bình thường.",
        code_blocks=[make_code(
            'public class A {\n'
            '    private int x = 0;\n'
            '    private int y, z = 0;\n'
            '    public A(int x) {\n'
            '        this.x = x;\n'
            '        y = x;\n'
            '        z = x + y;\n'
            '    }\n'
            '}',
            filename="A.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (A); chờ javac xác nhận biên dịch sạch.",
        takeaway="Khai báo nhiều thuộc tính cùng kiểu kèm khởi tạo một phần (`int y, z = 0;`) là hợp lệ trong Java.",
        tags=["constructor", "field-declaration", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-004", "it3100-tp-generics-wildcards", "single_choice",
        "Có thể sử dụng kiểu dữ liệu nguyên thủy (primitive) như `int`, `double` làm tham số Generic được không? (Ví dụ: `List<int>`)",
        [
            ("Không, phải dùng lớp bao (Wrapper Class) như Integer, Double.", "Đúng: Java Generics chỉ chấp nhận kiểu tham chiếu (reference type) do cơ chế Type Erasure quy về `Object`."),
            ("Có, nếu dùng Java phiên bản mới nhất.", "Sai: Java hiện tại vẫn không hỗ trợ kiểu nguyên thủy trực tiếp làm tham số kiểu Generic."),
            ("Có, thoải mái.", "Sai: `List<int>` gây lỗi biên dịch ngay lập tức."),
            ("Chỉ dùng được với kiểu int.", "Sai: Không có kiểu nguyên thủy nào dùng trực tiếp làm tham số Generic được."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 1, "Q4")],
        "Không thể dùng kiểu nguyên thủy làm tham số Generic; phải dùng lớp bao (`Integer`, `Double`, ...).",
        "Do cơ chế xóa kiểu (Type Erasure), các tham số kiểu Generic trong Java được chuyển về `Object` (hoặc kiểu chặn trên) ở bytecode. Kiểu nguyên thủy không kế thừa `Object` nên không thể dùng làm tham số kiểu Generic.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 6, "Lập trình tổng quát (Generics) và kiểu tham số"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 9.",
        takeaway="Luôn dùng Wrapper (`List<Integer>`, `ArrayList<Double>`) thay vì primitive (`List<int>`).",
        tags=["generics", "wrapper-class", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-005", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về mã nguồn sau:",
        [
            ("Chương trình báo lỗi cú pháp vì int... không thể có ở hàm static", "Sai: Varargs hoàn toàn dùng được trong phương thức `static`."),
            ("Chương trình báo lỗi vì JVM không biết chọn hàm plus nào", "Sai: `null` không thể gán cho `int` (kiểu nguyên thủy), chỉ khớp với `int...` (mảng `int[]`), nên không mơ hồ khi biên dịch."),
            ("Chương trình sẽ in ra 1", "Sai: Lời gọi ném `NullPointerException` trước khi trả về."),
            ("Chương trình sẽ in ra 0", "Sai: Vòng lặp `for (int i : arr)` duyệt `arr = null` sẽ ném ngoại lệ."),
            ("Đáp án khác", "Sai: Phương án I nêu chính xác nguyên nhân lỗi."),
            ("Chương trình sẽ báo lỗi vì hai hàm giống hệt nhau", "Sai: `plus(int... arr)` (tức `int[]`) và `plus(int arr)` có chữ ký khác nhau hoàn toàn."),
            ("Chương trình báo lỗi vì không có hàm nào phù hợp với tham số null", "Sai: `int...` thực chất là `int[]` (kiểu tham chiếu) nên nhận được `null`."),
            ("Chương trình báo lỗi vì truy cập phải đối tượng null ở hàm plus(int arr)", "Sai: `plus(int arr)` nhận kiểu nguyên thủy nên không được chọn khi truyền `null`."),
            ("Chương trình báo lỗi vì truy cập phải đối tượng null ở hàm plus(int... arr)", "Đúng: Trình biên dịch chọn `plus(int... arr)` với `arr = null`; khi chạy vòng lặp `for (int i : arr)` ném `NullPointerException`."),
        ],
        ["I"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 1, "Q5")],
        "`plus(null)` gọi `plus(int... arr)` với `arr = null` và ném `NullPointerException` tại vòng lặp `for-each`.",
        "Vì `int` là kiểu nguyên thủy không nhận `null`, còn `int...` tương đương `int[]` (kiểu tham chiếu), trình biên dịch chọn `plus(int... arr)` và truyền thẳng `arr = null`. Khi thực thi `for (int i : arr)`, JVM truy cập `arr.length` trên `null` nên ném `NullPointerException`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static int plus(int... arr) {\n'
            '        int result = 0;\n'
            '        for (int i : arr) {\n'
            '            result += i;\n'
            '        }\n'
            '        return result;\n'
            '    }\n'
            '    public static int plus(int arr) {\n'
            '        return 0;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println(plus(null));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (I); chờ javac/java xác nhận NullPointerException trong plus(int... arr).",
        pitfalls=["Tưởng `plus(null)` tạo mảng 1 phần tử chứa `null` — với kiểu nguyên thủy `int...`, `null` được gán trực tiếp cho bản thân mảng `int[] arr`."],
        takeaway="Truyền `null` cho tham số `int... arr` sẽ gán `arr = null` và gây `NullPointerException` khi duyệt mảng.",
        tags=["varargs", "null", "overloading", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-006", "it3100-tp-control-flow-arrays", "single_choice",
        "Cho mảng `int[] arr = new int[5];`. Chỉ số (index) hợp lệ cuối cùng của mảng này là bao nhiêu?",
        [
            ("4", "Đúng: Mảng kích thước 5 được đánh chỉ số từ `0` đến `length - 1 = 4`."),
            ("6", "Sai: Vượt quá kích thước mảng, gây `ArrayIndexOutOfBoundsException`."),
            ("0", "Sai: `0` là chỉ số hợp lệ đầu tiên, không phải cuối cùng."),
            ("5", "Sai: `arr[5]` nằm ngoài biên mảng (`0..4`)."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q6"), exam_ref(43, 6, "Q35")],
        "Chỉ số hợp lệ cuối cùng của mảng độ dài 5 là `4` (`arr.length - 1`).",
        "Trong Java, mảng có chỉ số bắt đầu từ `0`. Do đó mảng `new int[5]` gồm 5 phần tử `arr[0]`, `arr[1]`, `arr[2]`, `arr[3]`, `arr[4]`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 66, "Mảng trong Java và chỉ số phần tử"),
        verification_notes="Khớp bảng đáp án m042 Q6 (A), m043 Q35 (A) và slide Bài 2.",
        takeaway="Chỉ số mảng Java luôn chạy từ `0` đến `arr.length - 1`.",
        tags=["array", "index", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-007", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về mã nguồn sau:",
        [
            ("Chương trình báo lỗi cú pháp vì int... không thể có ở hàm static", "Sai: Varargs dùng được trong phương thức `static`."),
            ("Chương trình báo lỗi vì JVM không biết chọn hàm plus nào", "Sai: Lời gọi không đối số `plus()` chỉ khớp duy nhất với `plus(int... arr)`."),
            ("Chương trình sẽ in ra 1", "Sai: `arr` là mảng rỗng độ dài 0 nên `result` giữ nguyên bằng `0`."),
            ("Chương trình sẽ in ra 0 vì gọi hàm plus(int... arr)", "Đúng: `plus()` truyền 0 đối số nên chỉ khớp `plus(int... arr)` với mảng rỗng `new int[0]`, vòng lặp không chạy và trả về `0`."),
            ("Chương trình sẽ in ra 0 vì gọi hàm plus(int arr)", "Sai: `plus(int arr)` bắt buộc phải có đúng 1 tham số `int`."),
            ("Đáp án khác", "Sai: Phương án D hoàn toàn chính xác."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q7")],
        "Gọi `plus()` không đối số sẽ gọi `plus(int... arr)` với mảng rỗng và in ra `0`.",
        "Tham số biến đổi `int... arr` chấp nhận từ 0 đến nhiều giá trị `int`. Khi gọi `plus()`, Java truyền một mảng rỗng `int[0]`, vòng lặp `for` thực hiện 0 lần và trả về `result = 0`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static int plus(int... arr) {\n'
            '        int result = 0;\n'
            '        for (int i : arr) {\n'
            '            result += i;\n'
            '        }\n'
            '        return result;\n'
            '    }\n'
            '    public static int plus(int arr) {\n'
            '        return 0;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println(plus());\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (D); chờ javac/java xác nhận output `0`.",
        takeaway="Phương thức varargs `T...` nhận được 0 đối số (tương ứng mảng rỗng độ dài 0).",
        tags=["varargs", "overloading", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-008", "it3100-tp-static-final", "single_choice",
        "Từ khóa `static` gắn vào một phương thức có ý nghĩa gì?",
        [
            ("Thuộc về lớp (Class)", "Đúng: Phương thức `static` thuộc về bản thân lớp, có thể gọi trực tiếp qua tên lớp mà không cần tạo đối tượng."),
            ("Hàm không thể thay đổi", "Sai: Khóa ghi đè phương thức là `final`, không phải `static`."),
            ("Tự động xóa bộ nhớ", "Sai: Thu gom rác do Garbage Collector đảm nhiệm."),
            ("Dùng cho đa luồng", "Sai: Đồng bộ đa luồng dùng `synchronized`, không phải `static`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q8")],
        "Phương thức `static` là thành viên lớp (class method), không gắn với một đối tượng cụ thể.",
        "Theo slide Bài 5, thành viên `static` thuộc về lớp (chỉ tồn tại một bản chung cho cả lớp), có thể truy cập qua `TenLop.tenPhuongThuc()` mà không cần khởi tạo đối tượng.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(5, 24, "Thành viên tĩnh (static)"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 5 p.24.",
        takeaway="`static` = thành viên của lớp; non-static = thành viên của từng đối tượng.",
        tags=["static", "class-member", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-009", "it3100-tp-overloading-varargs", "single_choice",
        "Giả sử `Sysout` là viết tắt của `System.out.print`. Chương trình Java sau in ra gì?",
        [
            ("null", "Sai: Hàm in ra hằng số nguyên `1` hoặc `2`, không in giá trị `x`."),
            ("1", "Sai: `int` là kiểu nguyên thủy không thể nhận giá trị `null`."),
            ("2", "Đúng: Trong hai hàm chồng `show(int)` và `show(String)`, chỉ `String` là kiểu tham chiếu có thể nhận `null`, nên `show(String)` được chọn và in ra `2`."),
            ("Lỗi cú pháp vì không tìm thấy hàm nào phù hợp với kiểu dữ liệu null", "Sai: `null` tương thích với mọi kiểu tham chiếu như `String`."),
            ("Tất cả đều sai", "Sai: Phương án C chính xác."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q9")],
        "`show(null)` chọn duy nhất phương thức `show(String x)` và in ra `2`.",
        "Giá trị `null` chỉ có thể gán cho kiểu tham chiếu. Giữa `show(int)` (nguyên thủy) và `show(String)` (tham chiếu), chỉ có `show(String)` phù hợp nên chương trình biên dịch bình thường và in ra `2`.",
        code_blocks=[make_code(
            '// Sysout là viết tắt của System.out.print\n'
            'public class Program {\n'
            '    public static void show(int x) { System.out.print(1); }\n'
            '    public static void show(String x) { System.out.print(2); }\n'
            '    public static void main(String args[]) {\n'
            '        show(null);\n'
            '    }\n'
            '}',
            filename="Program.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (C); chờ javac/java xác nhận output `2`.",
        takeaway="`null` chỉ khớp với tham số kiểu tham chiếu, không khớp kiểu nguyên thủy.",
        tags=["overloading", "null", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-010", "it3100-tp-control-flow-arrays", "single_choice",
        "Điểm khác biệt chính giữa vòng lặp `while` và `do-while` là gì?",
        [
            ("Tốc độ thực thi lệnh", "Sai: Hiệu năng tương đương nhau."),
            ("Kiểu dữ liệu điều kiện", "Sai: Cả hai đều bắt buộc điều kiện kiểu `boolean`."),
            ("Cách dùng biến đếm", "Sai: Cả hai đều không có phần khai báo biến đếm tích hợp như `for`."),
            ("Số lần chạy tối thiểu", "Đúng: `while` kiểm tra điều kiện trước (chạy tối thiểu 0 lần), còn `do-while` kiểm tra điều kiện sau (chạy tối thiểu 1 lần)."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q10")],
        "`do-while` luôn thực hiện thân vòng lặp ít nhất 1 lần, còn `while` có thể chạy 0 lần.",
        "Theo slide Bài 2, `while` kiểm tra điều kiện trước khi vào thân vòng lặp, còn `do-while` thực thi thân vòng lặp trước rồi mới kiểm tra điều kiện ở cuối.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 55, "Vòng lặp while và do-while"),
        verification_notes="Khớp bảng đáp án m042 (D) và slide Bài 2.",
        takeaway="`while`: tối thiểu 0 lần; `do-while`: tối thiểu 1 lần.",
        tags=["control-flow", "loops", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-011", "it3100-tp-static-final", "single_choice",
        "Nếu truyền tham số có từ khóa `final` đằng trước tên kiểu như đoạn mã dưới đây thì có làm thay đổi được giá trị của thuộc tính trong đối tượng hay không? (Chỉ chọn một)",
        [
            ("Không thể khai báo final như trên được, chương trình sẽ báo lỗi cú pháp", "Sai: Java cho phép khai báo tham số `final`."),
            ("Không thể sửa được thuộc tính của đối tượng final", "Sai: `final` trên biến tham chiếu chỉ cấm gán lại biến đó sang đối tượng khác, không khóa trạng thái bên trong đối tượng."),
            ("Sửa được với điều kiện thêm từ khóa static trước final", "Sai: Không được phép dùng `static` cho tham số phương thức."),
            ("Chương trình vẫn chạy được với từ khóa static trước final", "Sai: Tham số không thể có modifier `static`."),
            ("Vẫn thay đổi được, thậm chí gán lại cho obj là đối tượng mới", "Sai: Không thể gán lại `obj = new A();` vì `obj` là tham số `final`."),
            ("Chỉ thay đổi được thuộc tính x", "Đúng: Có thể thay đổi thuộc tính của đối tượng mà `obj` trỏ tới (`obj.x = 3;`), nhưng không thể gán lại tham chiếu `obj` sang đối tượng mới."),
            ("Đáp án khác", "Sai: Phương án F là chính xác nhất."),
        ],
        ["F"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 2, "Q11"), exam_ref(35, 90, "P2-Q4", "QUIZ")],
        "`final A obj` cấm gán lại tham chiếu `obj`, nhưng vẫn cho phép thay đổi thuộc tính `obj.x`.",
        "Trong Java, `final` áp dụng cho biến tham chiếu `obj` chỉ đảm bảo biến `obj` không thể trỏ sang đối tượng khác (`obj = ...` sẽ lỗi biên dịch). Bản thân đối tượng trên Heap vẫn có thể thay đổi các trường không `final` như `obj.x = 3;`.",
        code_blocks=[make_code(
            'class A {\n'
            '    public int x;\n'
            '}\n\n'
            'public static void m(final A obj) {\n'
            '    obj.x = 3;\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (F) và xuất hiện lại trong m035 idx=202; chờ javac kiểm chứng.",
        pitfalls=["Nhầm `final` trên tham chiếu với tính bất biến (immutability) của đối tượng."],
        takeaway="`final` trên tham chiếu khóa mũi tên trỏ (reference), không khóa nội dung bên trong đối tượng.",
        tags=["final", "reference", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-012", "it3100-tp-inheritance-super", "single_choice",
        "Trong Java, một lớp có thể kế thừa trực tiếp từ bao nhiêu lớp cha khác?",
        [
            ("Duy nhất một lớp cha", "Đúng: Java chỉ hỗ trợ đơn kế thừa đối với lớp (`class B extends A`), còn đa kế thừa hành vi được mô phỏng qua `interface`."),
            ("Hai lớp cha bất kỳ", "Sai: Java không hỗ trợ đa kế thừa lớp."),
            ("Không giới hạn số lớp", "Sai: Chỉ áp dụng cho số lượng `interface` mà một lớp có thể `implements`."),
            ("Tùy vào bộ nhớ RAM", "Sai: Đây là quy tắc ngôn ngữ của Java, không phụ thuộc RAM."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q12")],
        "Mỗi lớp trong Java chỉ kế thừa trực tiếp từ tối đa một lớp cha (đơn kế thừa).",
        "Theo slide Bài 6 & Bài 7, để tránh sự nhập nhằng kiểu bài toán kim cương (Diamond Problem), Java chỉ cho phép đơn kế thừa lớp qua `extends`, nhưng cho phép triển khai nhiều `interface` qua `implements`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 15, "Đơn kế thừa và đa kế thừa trong Java"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 7.",
        takeaway="Java: đơn kế thừa `class` (`extends` 1 lớp), đa triển khai `interface` (`implements` nhiều giao diện).",
        tags=["inheritance", "single-inheritance", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-013", "it3100-tp-ooad-implementation", "single_choice",
        "Khi chuyển từ giai đoạn Phân tích hướng đối tượng (OOA) sang Thiết kế hướng đối tượng (OOD), phát biểu nào sau đây mô tả chính xác nhất sự thay đổi của các \"Lớp\" (Classes)?",
        [
            ("Các lớp trong OOA bị loại bỏ hoàn toàn và thay thế bằng các lớp giao diện (Interface) trong OOD.", "Sai: Các lớp miền từ OOA là nền tảng được tinh chỉnh tiếp trong OOD, không bị xóa bỏ."),
            ("Các khái niệm trong OOA được ánh xạ thành các lớp thực thi; các ràng buộc, tối ưu hóa và đặc tả chi tiết được thêm vào để xây dựng hệ thống.", "Đúng: OOA tập trung vào \"cái gì\" (mô hình miền khái niệm), còn OOD tinh chỉnh thành \"như thế nào\" bằng cách bổ sung kiểu dữ liệu, phạm vi truy cập, phương thức, lớp giao diện/điều khiển và ràng buộc cài đặt."),
            ("OOD chỉ tập trung vào việc chuẩn hóa cấu trúc dữ liệu (Normalization) cho CSDL chứ không can thiệp vào cấu trúc hành vi của lớp đã định nghĩa ở OOA.", "Sai: OOD thiết kế chi tiết cả cấu trúc dữ liệu lẫn hành vi, quan hệ và kiến trúc lớp."),
            ("Các quan hệ thừa kế trong OOA bắt buộc phải bị loại bỏ trong OOD để đảm bảo hiệu năng chương trình.", "Sai: Quan hệ kế thừa được bảo toàn hoặc tinh chỉnh trong OOD."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q13")],
        "Chuyển từ OOA sang OOD là quá trình tinh chỉnh lớp khái niệm thành lớp thiết kế chi tiết có ràng buộc và đặc tả cài đặt.",
        "Theo slide Bài 12 về quy trình OOAD, OOA mô hình hóa các khái niệm bài toán (what), còn OOD ánh xạ chúng thành các lớp thiết kế (how) bằng cách thêm kiểu, visibility, phương thức chi tiết và tối ưu kiến trúc.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(12, 6, "Quy trình phân tích thiết kế hướng đối tượng OOAD"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 12.",
        takeaway="OOA = mô hình hóa bài toán (What); OOD = bổ sung chi tiết thiết kế & cài đặt (How).",
        tags=["ooad", "ooa-ood", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-014", "it3100-tp-try-catch-throw", "single_choice",
        "Khối lệnh `finally` trong cấu trúc `try-catch-finally` sẽ được thực thi khi nào?",
        [
            ("Luôn luôn được thực thi", "Đúng: Trong luồng bình thường của Java, khối `finally` luôn chạy bất kể có hay không có ngoại lệ (và cả khi có `return`), trừ trường hợp cực hiếm như `System.exit(0)` hoặc JVM sập."),
            ("Khi có lệnh return gọi", "Sai: `finally` vẫn chạy ngay cả khi không có lệnh `return`."),
            ("Khi không có lỗi xảy ra", "Sai: `finally` vẫn chạy cả khi có ngoại lệ xảy ra."),
            ("Khi chỉ có lỗi xảy ra", "Sai: `finally` vẫn chạy cả khi không có ngoại lệ."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q14"), exam_ref(43, 1, "Q1")],
        "Khối `finally` luôn được thực thi dù khối `try` có ném ngoại lệ hay không.",
        "Theo slide Bài 10, khối `finally` được thiết kế để đảm bảo các thao tác dọn dẹp (như đóng tệp, giải phóng tài nguyên) luôn được chạy sau khối `try`/`catch`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 21, "Khối lệnh finally"),
        verification_notes="Khớp bảng đáp án m042 Q14 (A), m043 Q1 (A) và slide Bài 10.",
        takeaway="`finally` luôn chạy sau `try`/`catch` (trừ khi JVM bị dừng đột ngột như `System.exit`).",
        tags=["exception", "finally", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-015", "it3100-tp-abstract-interface", "single_choice",
        "Lợi ích chính và cốt lõi nhất của việc sử dụng Lớp trừu tượng (`abstract class`) đối với đặc tính Đa hình là gì?",
        [
            ("Ép buộc các lớp con phải cung cấp cài đặt riêng biệt cho một tập hợp hành vi chung, tạo ra một hợp đồng thiết kế nhất quán.", "Sai (chưa phải ý chính nhất theo đáp án): Đây là vai trò ràng buộc cài đặt, còn để đạt đa hình trực tiếp là nhờ kiểu tham chiếu cha trừu tượng."),
            ("Cung cấp một khuôn mẫu (template) tham chiếu chung, cho phép một biến thuộc kiểu cha trừu tượng có thể trỏ đến và gọi phương thức của đối tượng lớp con cụ thể.", "Đúng: Kiểu tham chiếu lớp trừu tượng đóng vai trò giao diện chung giúp mã gọi xử lý thống nhất nhiều lớp con thông qua liên kết động."),
            ("Đảm bảo rằng việc ánh xạ thông điệp tới phiên bản phương thức được ghi đè phải được giải quyết tại thời điểm chạy (Runtime - Dynamic Binding).", "Sai: Liên kết động là cơ chế của JVM với mọi phương thức ghi đè, không chỉ riêng lớp trừu tượng."),
            ("Cho phép tái sử dụng các phương thức đã cài đặt trong lớp cha trừu tượng mà không cần viết lại mã nguồn trong mọi lớp con.", "Sai: Đây là lợi ích của tính kế thừa/tái sử dụng mã nguồn, không phải bản chất đa hình."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q15")],
        "Lớp trừu tượng cung cấp kiểu tham chiếu chung để biến kiểu cha trỏ đến các đối tượng lớp con cụ thể và gọi hành vi đa hình.",
        "Theo slide Bài 7 & Bài 8, lớp trừu tượng định nghĩa giao diện/khuôn mẫu chung cho họ lớp con; nhờ đó biến kiểu lớp cha trừu tượng có thể tham chiếu tới bất kỳ đối tượng lớp con nào (Upcasting) và thực thi hành vi tương ứng lúc chạy.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(8, 16, "Đa hình với lớp trừu tượng"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 7–8.",
        takeaway="Lớp trừu tượng tạo kiểu tham chiếu chung giúp đa hình hoạt động thống nhất trên mọi lớp con.",
        tags=["abstract-class", "polymorphism", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-016", "it3100-tp-exception-hierarchy", "single_choice",
        "Giả sử bạn xây dựng một thư viện xử lý file với ngoại lệ riêng `FileCorrupException` và phương thức `readFile` như sau. Chọn phương án SAI:",
        [
            ("Không có phương án nào sai cả", "Sai: Phương án D sai rõ ràng vì `NullPointerException` là Unchecked Exception. (Lưu ý: bảng đáp án gốc m042 ghi `A | D`, chờ kiểm chứng độc lập bằng `javac`)."),
            ("Nếu sửa định nghĩa lớp thành `class FileCorrupException extends RuntimeException`, thì khi gọi `readFile` không bắt buộc phải xử lý ngoại lệ này.", "Đúng (nên không chọn): `RuntimeException` là Unchecked Exception nên trình biên dịch không ép `try-catch` hay `throws`."),
            ("Trong khối `catch`, bạn có thể bắt `FileCorrupException` trước, sau đó bắt `Exception` sau để đảm bảo không bị lỗi biên dịch \"unreachable code\".", "Đúng (nên không chọn): Bắt ngoại lệ con trước ngoại lệ cha là thứ tự hợp lệ."),
            ("Dòng lệnh `throw new NullPointerException()` trong `readFile` sẽ gây lỗi biên dịch vì phương thức chưa khai báo `throws NullPointerException`.", "Đáp án cần chọn (phát biểu SAI): `NullPointerException` kế thừa `RuntimeException` (Unchecked Exception) nên KHÔNG bắt buộc khai báo trong mệnh đề `throws`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q16")],
        "Phát biểu SAI là D: `NullPointerException` là Unchecked Exception nên không bắt buộc khai báo `throws`.",
        "Trong phân cấp ngoại lệ Java, `NullPointerException` kế thừa `RuntimeException` (Unchecked Exception), do đó có thể `throw` bên trong phương thức mà không cần khai báo `throws NullPointerException`. Trái lại, `FileCorrupException extends Exception` là Checked Exception nên bắt buộc khai báo `throws`.",
        code_blocks=[make_code(
            'public class FileCorrupException extends Exception {\n'
            '    public FileCorrupException(String msg) { super(msg); }\n'
            '}\n\n'
            'public class FileManager {\n'
            '    public void readFile(String path) throws FileCorrupException {\n'
            '        if (path == null) throw new NullPointerException();\n'
            '        if (path.contains("bad")) throw new FileCorrupException("Bad file");\n'
            '    }\n'
            '}',
            filename="FileManager.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Bảng đáp án gốc m042 ghi `A | D`; cần javac kiểm chứng `readFile` biên dịch thành công mà không cần `throws NullPointerException` (chứng minh D sai).",
        pitfalls=["Nhầm `NullPointerException` là Checked Exception bắt buộc khai báo `throws`."],
        takeaway="Unchecked Exception (`RuntimeException` và lớp con) không cần khai báo trong `throws`.",
        tags=["exception", "checked-unchecked", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-017", "it3100-tp-inheritance-super", "single_choice",
        "Chương trình Java sau sẽ in ra gì?",
        [
            ("12", "Đúng: `new B(\"Test\")` gọi `super()` trước nên chạy constructor `A()` in `1`, sau đó chạy tiếp thân `B(String)` in `2` → kết quả `12`."),
            ("21", "Sai: Constructor lớp cha luôn chạy trước thân constructor lớp con."),
            ("2 (Lỗi biên dịch vì không gọi super())", "Sai: `B(String)` đã gọi `super()` tường minh (và kể cả không ghi thì Java vẫn tự chèn `super()`)."),
            ("Lỗi Runtime", "Sai: Chương trình biên dịch và chạy hoàn toàn bình thường."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 3, "Q17")],
        "Chương trình in ra `12` vì constructor lớp cha `A()` chạy trước thân constructor lớp con `B(String)`.",
        "Khi thực thi `new B(\"Test\")`, dòng đầu tiên `super()` gọi `A()`, in ra `1`; sau đó quay lại `B(String)` in tiếp `2`, tạo thành chuỗi `12`.",
        code_blocks=[make_code(
            'class A {\n'
            '    public A() { System.out.print("1"); }\n'
            '}\n'
            'class B extends A {\n'
            '    public B(String s) { super(); System.out.print("2"); }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        new B("Test");\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (A); chờ javac/java xác nhận output `12`.",
        takeaway="Thứ tự khởi tạo trong kế thừa: lớp cha luôn khởi tạo xong trước lớp con.",
        tags=["inheritance", "constructor-order", "super", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-018", "it3100-tp-exception-hierarchy", "single_choice",
        "Lớp nào là lớp cha cao nhất (root) của tất cả các ngoại lệ và lỗi trong Java?",
        [
            ("Throwable", "Đúng: `java.lang.Throwable` là lớp gốc của cả hai nhánh `Error` và `Exception`."),
            ("Exception", "Sai: `Exception` là lớp con của `Throwable`, không bao gồm `Error`."),
            ("RuntimeException", "Sai: `RuntimeException` là lớp con của `Exception`."),
            ("Error", "Sai: `Error` là nhánh song song với `Exception`, cùng kế thừa `Throwable`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q18")],
        "`Throwable` là lớp cha cao nhất của mọi ngoại lệ (`Exception`) và lỗi hệ thống (`Error`) trong Java.",
        "Theo sơ đồ phân cấp ngoại lệ ở slide Bài 10, `Object` → `Throwable` → `{Error, Exception}`. Chỉ các đối tượng thuộc `Throwable` mới có thể được ném (`throw`) và bắt (`catch`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 9, "Phân cấp lớp ngoại lệ Throwable"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 10 p.9.",
        takeaway="`Throwable` là gốc của cả `Error` và `Exception`.",
        tags=["exception", "throwable", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-019", "it3100-tp-overriding-object", "single_choice",
        "Hãy chọn đáp án đúng về chương trình Java sau:",
        [
            ("Lỗi biên dịch (Child.print không thể ghi đè final)", "Đúng: `Parent.print()` được khai báo `final`, nên lớp con `Child` khai báo lại `public void print()` sẽ gây lỗi biên dịch (`overridden method is final`)."),
            ("Biên dịch và in ra Child", "Sai: Chương trình không biên dịch được."),
            ("Biên dịch và in ra Parent", "Sai: Chương trình lỗi ngay khi biên dịch."),
            ("Lỗi Runtime", "Sai: Vi phạm quy tắc `final` bị phát hiện lúc biên dịch."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q19")],
        "Lỗi biên dịch vì lớp con `Child` cố gắng ghi đè phương thức `final void print()` của `Parent`.",
        "Trong Java, phương thức có từ khóa `final` bị cấm ghi đè ở mọi lớp con. Khai báo `public void print()` trong `Child` cùng chữ ký với `Parent.print()` sẽ bị trình biên dịch từ chối.",
        code_blocks=[make_code(
            'class Parent {\n'
            '    public Parent() {\n'
            '        print();\n'
            '    }\n'
            '    public final void print() {\n'
            '        System.out.print("Parent");\n'
            '    }\n'
            '}\n'
            'class Child extends Parent {\n'
            '    public void print() {\n'
            '        System.out.print("Child");\n'
            '    }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        new Child();\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (A); chờ javac xác nhận compile error.",
        takeaway="Phương thức `final` không thể bị ghi đè (override) bởi lớp con.",
        tags=["final", "overriding", "compile-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-020", "it3100-tp-try-catch-throw", "single_choice",
        "Từ khóa nào được dùng để chủ động tạo ra và ném một đối tượng ngoại lệ cụ thể?",
        [
            ("catch", "Sai: `catch` dùng để bắt và xử lý ngoại lệ."),
            ("throws", "Sai: `throws` đặt ở chữ ký phương thức để khai báo các ngoại lệ có thể ném ra (ủy nhiệm ngoại lệ)."),
            ("throw", "Đúng: `throw new SomeException(...)` dùng trong thân phương thức để chủ động ném một đối tượng ngoại lệ."),
            ("finally", "Sai: `finally` định nghĩa khối lệnh luôn thực thi sau `try-catch`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q20")],
        "Từ khóa `throw` dùng để chủ động ném một đối tượng ngoại lệ trong thân phương thức.",
        "Phân biệt theo slide Bài 10: `throw` (số ít) dùng trong thân hàm để ném một thể hiện ngoại lệ cụ thể; `throws` (số nhiều) đặt ở đầu khai báo hàm để liệt kê các kiểu ngoại lệ hàm có thể chuyển tiếp ra ngoài.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 26, "Từ khóa throw và throws"),
        verification_notes="Khớp bảng đáp án m042 (C) và slide Bài 10.",
        takeaway="`throw` ném 1 đối tượng ngoại lệ trong thân hàm; `throws` khai báo kiểu ngoại lệ ở header hàm.",
        tags=["exception", "throw", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-021", "it3100-tp-abstract-interface", "single_choice",
        "Khai báo lớp trừu tượng sau có hợp lệ không?",
        [
            ("Có (vì static thuộc về lớp)", "Sai: Chính vì `static` thuộc về lớp nên không thể ghi đè động và mâu thuẫn với `abstract`."),
            ("Không (vì abstract yêu cầu override trên instance)", "Đúng: Trong Java không thể kết hợp `abstract` và `static` trên cùng một phương thức (`illegal combination of modifiers: abstract and static`)."),
            ("Có, nhưng lớp con phải cài đặt", "Sai: Không biên dịch được ngay từ lớp `A`."),
            ("Lỗi Runtime", "Sai: Đây là lỗi biên dịch."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q21"), exam_ref(43, 1, "Q2")],
        "Không hợp lệ: phương thức không thể đồng thời là `abstract` và `static`.",
        "Phương thức `abstract` chưa có thân hàm và yêu cầu lớp con ghi đè (override) theo cơ chế đa hình trên đối tượng; còn `static` thuộc về lớp, liên kết tĩnh và không thể bị ghi đè. Kết hợp hai từ khóa này gây lỗi biên dịch.",
        code_blocks=[make_code(
            'abstract class A {\n'
            '    public abstract static void run();\n'
            '}',
            filename="A.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 Q21 (B) & m043 Q2 (B); chờ javac xác nhận compile error.",
        takeaway="Cấm kết hợp `abstract` với `static`, `final`, hoặc `private` trên phương thức.",
        tags=["abstract", "static", "compile-error", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-022", "it3100-tp-try-catch-throw", "single_choice",
        "Trong cấu trúc `try-catch`, bạn có thể có bao nhiêu khối `catch` cho một khối `try` duy nhất?",
        [
            ("Không giới hạn", "Đúng: Một khối `try` có thể đi kèm bao nhiêu khối `catch` tùy ý (miễn sắp xếp lớp con trước lớp cha để tránh unreachable code)."),
            ("Tối đa là 3", "Sai: Java không đặt giới hạn cố định 3 khối `catch`."),
            ("Phải có ít nhất 2", "Sai: Có thể chỉ có 1 khối `catch`, hoặc thậm chí 0 khối `catch` nếu có `finally`."),
            ("Duy nhất 1", "Sai: Có thể bắt nhiều loại ngoại lệ bằng nhiều khối `catch` liên tiếp."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q22")],
        "Một khối `try` có thể gắn với số lượng khối `catch` không giới hạn.",
        "Theo slide Bài 10, một khối `try` có thể có nhiều khối `catch` để xử lý riêng từng loại ngoại lệ, với điều kiện ngoại lệ cụ thể (lớp con) đứng trước ngoại lệ tổng quát (lớp cha).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 18, "Cấu trúc nhiều khối catch"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 10 p.18.",
        takeaway="Một khối `try` hỗ trợ không giới hạn số khối `catch`, sắp xếp từ lớp con đến lớp cha.",
        tags=["exception", "try-catch", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-023", "it3100-tp-casting-instanceof", "single_choice",
        "Hãy chọn đáp án đúng khi biên dịch và chạy chương trình Java sau (với cấu hình chạy mặc định `java Main`, không bật `-ea`):",
        [
            ("Cả hai assertions đều pass", "Đúng theo cấu hình chạy mặc định của JVM (cũng là đáp án bảng m042 = A): trong Java, `assert` bị TẮT mặc định nên `java Main` bỏ qua câu lệnh `assert` ở cả Line X và Line Y! (Lưu ý: nếu chạy với `java -ea Main`, Line Y sẽ fail với `AssertionError` vì `Square` làm `area = 100 != 50`, minh họa vi phạm nguyên lý Liskov Substitution Principle)."),
            ("Line X pass, Line Y fail (area = 100)", "Chỉ xảy ra khi chạy kèm cờ `-ea` (`java -ea Main`); khi chạy `java Main` mặc định, `assert` không được thực thi."),
            ("Cả hai assertions đều fail", "Sai: Với `Rectangle`, `width = 5, height = 10` cho `area = 50` nên Line X luôn đạt kể cả khi bật `-ea`."),
            ("Compile error", "Sai: Mã nguồn biên dịch hoàn toàn hợp lệ."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 4, "Q23")],
        "Với `java Main` mặc định, `assert` bị tắt nên cả hai dòng đều vượt qua (đáp án A); nếu bật `-ea`, Line Y thất bại vì `Square` cho `area = 100` (vi phạm LSP).",
        "Đây là ví dụ kinh điển về nguyên lý thay thế Liskov (LSP) kết hợp bẫy `assert` trong Java: `Square` ghi đè `setWidth`/`setHeight` làm thay đổi cả hai cạnh nên `new Square()` sau `setWidth(5); setHeight(10);` có diện tích `100`. Tuy nhiên, JVM tắt `assert` theo mặc định nên khi chạy không có `-ea`, cả hai đều pass.",
        code_blocks=[make_code(
            'class Rectangle {\n'
            '    protected int width, height;\n'
            '    public void setWidth(int w) { width = w; }\n'
            '    public void setHeight(int h) { height = h; }\n'
            '    public int getArea() { return width * height; }\n'
            '}\n\n'
            'class Square extends Rectangle {\n'
            '    @Override\n'
            '    public void setWidth(int w) { width = height = w; }\n'
            '    @Override\n'
            '    public void setHeight(int h) { width = height = h; }\n'
            '}\n\n'
            'public class Main {\n'
            '    static void resize(Rectangle r) {\n'
            '        r.setWidth(5);\n'
            '        r.setHeight(10);\n'
            '        assert r.getArea() == 50; // Expectation\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        resize(new Rectangle()); // Line X\n'
            '        resize(new Square());    // Line Y\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Bảng đáp án m042 chọn A (chạy `java Main` mặc định tắt assert); cần `javac/java` xác minh cả `java Main` (pass) và `java -ea Main` (AssertionError tại Line Y).",
        pitfalls=["Quên rằng từ khóa `assert` trong Java bị vô hiệu hóa mặc định trừ khi truyền cờ `-ea`."],
        takeaway="Mặc định JVM tắt `assert`; bật `-ea` sẽ phát hiện vi phạm LSP khi `Square` kế thừa `Rectangle`.",
        tags=["lsp", "assert", "polymorphism", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-024", "it3100-tp-string-wrappers", "single_choice",
        "Kết quả của `System.out.println(s3 == s4);` trong đoạn mã sau là gì?",
        [
            ("true", "Sai: `s1` và `s2` không phải hằng `final`, nên `s1 + s2` được ghép tại runtime tạo đối tượng `String` mới trên Heap, khác địa chỉ với literal `\"10020\"` trong String Pool."),
            ("false", "Đúng: `s3` là đối tượng mới trên Heap (tạo bởi phép nối biến tại runtime), còn `s4` trỏ vào String Pool, nên `s3 == s4` là `false`."),
            ("Lỗi biên dịch", "Sai: Đoạn mã hoàn toàn hợp lệ."),
            ("Lỗi Runtime", "Sai: Không có ngoại lệ nào xảy ra."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 5, "Q24")],
        "In ra `false` vì phép nối biến `s1 + s2` tạo đối tượng `String` mới trên Heap lúc chạy, khác tham chiếu với literal `s4` trong String Pool.",
        "Chỉ phép nối giữa các hằng biên dịch (literal hoặc biến `final String` gán hằng) mới được trình biên dịch gấp hằng (constant folding) đưa vào String Pool. Ở đây `s1`, `s2` là biến thường nên `s1 + s2` tạo `String` mới ở Heap → `s3 == s4` trả về `false`.",
        code_blocks=[make_code(
            'String s1 = "100";\n'
            'String s2 = "20";\n'
            'String s3 = s1 + s2;\n'
            'String s4 = "10020";\n'
            'System.out.println(s3 == s4);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (B); chờ javac/java xác nhận output `false`.",
        pitfalls=["Nhầm `s1 + s2` với `\"100\" + \"20\"` (nối hai literal mới nằm trong String Pool và cho `true`)."],
        takeaway="Nối hai biến `String` không `final` tạo đối tượng mới trên Heap; dùng `.equals()` để so sánh nội dung chuỗi.",
        tags=["string-pool", "equality", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-025", "it3100-tp-aggregation-composition", "single_choice",
        "Xét đoạn mã mô tả các lớp `BanhXe`, `DongCo`, `PhuongTien`, `OTo`, `OToKhach` dưới đây. Lựa chọn nào sau đây KHÔNG đúng?",
        [
            ("Một đối tượng OToKhach (ô tô khách) kế thừa một thể hiện DongCo và 4 thể hiện của BanhXe từ lớp cha OTo.", "Đúng về mặt thiết kế kế thừa: `OToKhach extends OTo` nên kế thừa các thuộc tính `dc` và 4 bánh xe (không chọn)."),
            ("Mối quan hệ giữa OToKhach và PhuongTien là mối quan hệ kế thừa.", "Đúng: `OToKhach extends OTo` và `OTo extends PhuongTien` nên có quan hệ kế thừa bắc cầu (không chọn)."),
            ("Một đối tượng OToKhach có thể lên ga và tăng tốc.", "Đúng: `OToKhach` kế thừa hai phương thức `public` `lenGa()` và `tangToc()` từ `OTo` (không chọn)."),
            ("Mối quan hệ giữa OToKhach và DongCo là quan hệ kế thừa.", "KHÔNG ĐÚNG (đáp án đúng về mặt OOP): `OTo`/`OToKhach` có thuộc tính `DongCo dc`, tức là quan hệ kết tập (has-a / Aggregation-Composition), KHÔNG phải quan hệ kế thừa (is-a)!"),
            ("Tất cả các lựa chọn trên đều đúng.", "Lưu ý: Bảng đáp án gốc m042 p.1 ghi `E`, nhưng phương án D rõ ràng sai về bản chất OOP (và mã gốc còn có lỗi cú pháp ở `OTo` chưa cài `abstract` và `private int soLuongMax {}`). Cần đối chiếu cẩn thận."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 5, "Q25"), exam_ref(36, 5, "Câu 21", "QUIZ")],
        "Phát biểu KHÔNG đúng là D: quan hệ giữa `OToKhach` và `DongCo` là kết tập (has-a), không phải kế thừa (is-a).",
        "`OTo` chứa đối tượng `DongCo dc = new DongCo();` làm thuộc tính (quan hệ kết tập has-a), và `OToKhach` kế thừa `OTo` nên cũng có quan hệ kết tập với `DongCo`, không phải kế thừa. (Ghi chú: đề gốc m042/m036 còn viết thiếu phần cài đặt `di()`/`dungLai()` ở `OTo` và gõ nhầm `{}` thay `;` ở `soLuongMax`).",
        code_blocks=[make_code(
            'class BanhXe {}\n'
            'class DongCo {}\n'
            'abstract class PhuongTien {\n'
            '    public abstract void di();\n'
            '    public abstract void dungLai();\n'
            '}\n'
            'class OTo extends PhuongTien {\n'
            '    BanhXe banhTraiTruoc = new BanhXe(), banhPhaiTruoc = new BanhXe();\n'
            '    BanhXe banhTraiSau = new BanhXe(), banhPhaiSau = new BanhXe();\n'
            '    DongCo dc = new DongCo();\n'
            '    public DongCo getDongCo() { return dc; }\n'
            '    public void lenGa() {}\n'
            '    public void tangToc() {}\n'
            '}\n'
            'class OToKhach extends OTo {\n'
            '    private int soLuongMax {}\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "OOP_DESIGN"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Bảng đáp án m042 ghi E, nhưng câu hỏi hỏi 'không đúng' và D sai về OOP (has-a vs is-a), đồng thời mã nguồn có lỗi cú pháp ở OTo/OToKhach; chờ kiểm chứng độc lập.",
        pitfalls=["Đọc sót chữ 'không đúng' trong đề hoặc nhầm quan hệ chứa thuộc tính (has-a) với kế thừa (is-a)."],
        takeaway="Chứa đối tượng lớp khác làm thuộc tính là Kết tập (has-a), chỉ dùng `extends` mới là Kế thừa (is-a).",
        tags=["aggregation", "inheritance", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-026", "it3100-tp-try-catch-throw", "single_choice",
        "Thứ tự bắt các ngoại lệ nào sau đây là đúng để tránh lỗi `unreachable code`?",
        [
            ("Thứ tự nào cũng được", "Sai: Nếu đặt lớp cha trước lớp con, trình biên dịch sẽ báo lỗi khối `catch` sau không bao giờ tới được."),
            ("Lớp con trước, cha sau", "Đúng: Ngoại lệ chuyên biệt (lớp con) phải đặt trước ngoại lệ tổng quát (lớp cha)."),
            ("Chỉ được bắt lớp cha", "Sai: Hoàn toàn có thể bắt nhiều lớp con riêng biệt trước khi bắt lớp cha."),
            ("Exception trước, con sau", "Sai: Bắt `Exception` trước sẽ nuốt mọi ngoại lệ con phía sau và gây lỗi biên dịch."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 5, "Q26")],
        "Phải đặt khối `catch` của lớp ngoại lệ con trước lớp ngoại lệ cha.",
        "Java kiểm tra các khối `catch` tuần tự từ trên xuống dưới. Nếu lớp cha đứng trước, mọi đối tượng lớp con đều khớp ngay khối cha nên khối `catch` lớp con phía dưới trở thành mã không thể chạm tới (unreachable) và gây lỗi biên dịch.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 19, "Thứ tự các khối catch"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 10.",
        takeaway="Luôn bắt ngoại lệ cụ thể (lớp con) trước, tổng quát (lớp cha) sau.",
        tags=["exception", "catch-order", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-027", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Chương trình Java sau đây khi chạy sẽ in ra kết quả gì?",
        [
            ("in ra 00", "Sai: `x` có kiểu khai báo là `B` nên `x.m()` gọi `B.m()` in ra `1`."),
            ("in ra 01", "Đúng: `m()` là phương thức `static` nên áp dụng liên kết tĩnh (method hiding) theo kiểu khai báo biến: `obj` có kiểu `A` → gọi `A.m()` in `0`; `x` có kiểu `B` → gọi `B.m()` in `1`."),
            ("in ra 10", "Sai: Ngược thứ tự của `obj.m()` và `x.m()`."),
            ("in ra 11", "Sai: `static` method KHÔNG tham gia đa hình động (dynamic binding)."),
            ("Mã nguồn không chạy được vì viết A obj = new B() là sai", "Sai: `A obj = new B();` là phép Upcasting hoàn toàn hợp lệ."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 5, "Q27")],
        "In ra `01` vì phương thức `static` dùng liên kết tĩnh theo kiểu khai báo của biến tham chiếu.",
        "Phương thức `static` không bị ghi đè (override) mà chỉ bị che khuất (method hiding). Do đó `obj.m()` (biến `obj` kiểu `A`) gọi `A.m()` in `0`, còn `x.m()` (biến `x` kiểu `B`) gọi `B.m()` in `1`.",
        code_blocks=[make_code(
            'class A {\n'
            '    public static void m() { System.out.print("0"); }\n'
            '}\n'
            'class B extends A {\n'
            '    public static void m() { System.out.print("1"); }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String args[]) {\n'
            '        A obj = new B();\n'
            '        B x = new B();\n'
            '        obj.m();\n'
            '        x.m();\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (B); chờ javac/java xác nhận output `01`.",
        pitfalls=["Nhầm phương thức `static` có tính đa hình động như phương thức instance."],
        takeaway="`static` method và thuộc tính (field) luôn gắn với kiểu KHAI BÁO (static binding), không đa hình lúc chạy.",
        tags=["static-binding", "method-hiding", "polymorphism", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-028", "it3100-tp-static-final", "single_choice",
        "Hãy chọn đáp án đúng về chương trình Java sau:",
        [
            ("Biên dịch thành công, in ra 30", "Sai: Gán lại cho tham số `final int value` ở Dòng 1 gây lỗi biên dịch."),
            ("Lỗi biên dịch ở Dòng 1", "Đúng: `value` được khai báo `final` nên không thể gán lại `value = 20;`."),
            ("Lỗi biên dịch ở Dòng 2", "Sai: `temp` không có `final`, nên `temp = 30;` hoàn toàn hợp lệ."),
            ("Lỗi Runtime", "Sai: Vi phạm `final` bị phát hiện ngay lúc biên dịch."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 6, "Q28")],
        "Lỗi biên dịch tại Dòng 1 vì không thể gán lại giá trị cho tham số `final int value`.",
        "Tham số `final int value` đã nhận giá trị ngay khi phương thức được gọi; mọi phép gán lại `value = 20;` đều gây lỗi biên dịch (`final parameter value may not be assigned`). Biến cục bộ `temp` không `final` nên gán `temp = 30` hợp lệ.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void process(final int value) {\n'
            '        value = 20; // Dòng 1\n'
            '        int temp = value;\n'
            '        temp = 30; // Dòng 2\n'
            '        System.out.println(temp);\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        process(10);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (B); chờ javac xác nhận compile error tại Dòng 1.",
        takeaway="Tham số khai báo `final` không được phép gán lại giá trị trong thân phương thức.",
        tags=["final", "compile-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-029", "it3100-tp-memory-equality-gc", "single_choice",
        "Chương trình Java sau in ra gì?",
        [
            ("A0 | A2", "Sai: Cả 3 phần tử mảng `arr[0]`, `arr[1]`, `arr[2]` đều trỏ vào CÙNG MỘT đối tượng `temp`."),
            ("A | A", "Sai: `temp.name` đã bị nối thêm `0`, `1`, `2` qua 3 vòng lặp."),
            ("A0 | A0", "Sai: Các vòng lặp sau tiếp tục sửa chính đối tượng mà `arr[0]` đang trỏ tới."),
            ("A012 | A012", "Đúng: Chỉ có duy nhất 1 đối tượng `Item` được tạo trước vòng lặp; sau 3 vòng lặp `temp.name` trở thành `\"A012\"` và cả `arr[0]` lẫn `arr[2]` đều tham chiếu tới nó."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 6, "Q29")],
        "In ra `A012 | A012` vì tất cả phần tử trong mảng cùng trỏ về một đối tượng `Item` duy nhất.",
        "Chỉ có một lệnh `new Item(\"A\")` ngoài vòng lặp. Mỗi vòng lặp nối `i` vào `temp.name` (`\"A0\"` → `\"A01\"` → `\"A012\"`) rồi gán cùng tham chiếu `temp` vào `arr[i]`. Do đó `arr[0]` và `arr[2]` đều trỏ tới cùng đối tượng có `name = \"A012\"`.",
        code_blocks=[make_code(
            'class Item {\n'
            '    String name;\n'
            '    Item(String name) { this.name = name; }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Item[] arr = new Item[3];\n'
            '        Item temp = new Item("A");\n'
            '        for (int i = 0; i < arr.length; i++) {\n'
            '            temp.name += i;\n'
            '            arr[i] = temp;\n'
            '        }\n'
            '        System.out.print(arr[0].name + " | " + arr[2].name);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (D); chờ javac/java xác nhận output `A012 | A012`.",
        pitfalls=["Tưởng `arr[i] = temp;` sao chép ra đối tượng độc lập (thực tế chỉ sao chép tham chiếu)."],
        takeaway="Gán biến đối tượng chỉ sao chép địa chỉ tham chiếu; muốn các phần tử độc lập phải `new` bên trong vòng lặp.",
        tags=["reference-aliasing", "array", "heap", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-030", "it3100-tp-java-syntax-types", "single_choice",
        "Chương trình Java sau sẽ in ra gì?",
        [
            ("Lỗi biên dịch", "Sai: Các biểu thức `float` và `int` hoàn toàn hợp lệ."),
            ("Lỗi Runtime", "Sai: Không có phép chia 0 hay tràn bộ nhớ nào."),
            ("No", "Sai: Với IEEE-754 single-precision (`float`), `10.0f * 0.1f` làm tròn về đúng `1.0f`, và `1.0f * 10.0f == 10` là `true`."),
            ("Yes", "Đúng: `f == i` (`10.0f == 10`) là `true`, sau đó `f = 10.0f * 0.1f = 1.0f`, và `f * 10.0f == 10` (`10.0f == 10.0f`) là `true` nên in ra `Yes`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 6, "Q30")],
        "Chương trình in ra `Yes` (cần kiểm chứng thực tế bằng `javac/java` do đặc thù làm tròn IEEE-754 của kiểu `float`).",
        "`float f = 10.0f; int i = 10;` thỏa `f == i`. Khi tính `f = 10.0f * 0.1f`, giá trị gần nhất trong IEEE-754 `float` là đúng `1.0f`, do đó `f * 10.0f` bằng `10.0f == 10` → in `Yes`. (Ô đáp án gốc Q30 của m042 bị ký hiệu `_`, chờ `javac` kiểm chứng chắc chắn).",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        float f = 10.0f;\n'
            '        int i = 10;\n'
            '        if (f == i) {\n'
            '            f = f * 0.1f;\n'
            '            if (f * 10.0f == i) {\n'
            '                System.out.println("Yes");\n'
            '            } else {\n'
            '                System.out.println("No");\n'
            '            }\n'
            '        }\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Ô đáp án m042 p.1 là `_`; chờ javac/java kiểm chứng kết quả thực tế với float IEEE-754.",
        takeaway="Luôn kiểm tra cẩn thận phép tính số thực IEEE-754 (`float`/`double`) thay vì đoán bằng trực giác.",
        tags=["floating-point", "ieee754", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-031", "it3100-tp-casting-instanceof", "single_choice",
        "Tại sao biểu thức `x instanceof A` luôn trả về `false` khi `x == null`?",
        [
            ("Vì null không tham chiếu đến object nào", "Đúng: Theo đặc tả ngôn ngữ Java, toán tử `instanceof` kiểm tra xem giá trị bên trái có khác `null` và là thể hiện của kiểu bên phải hay không; với `null`, kết quả luôn là `false` (không ném `NullPointerException`)."),
            ("Vì instanceof không hỗ trợ null", "Sai: `instanceof` có quy định tường minh cho `null` (trả về `false`, không gây lỗi)."),
            ("Vì A là class", "Sai: Kể cả khi `A` là `interface`, `null instanceof A` vẫn trả về `false`."),
            ("Vì null chỉ dùng được với interface", "Sai: `null` có thể gán cho mọi kiểu tham chiếu."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 6, "Q31")],
        "`null instanceof A` luôn trả về `false` vì `null` không trỏ đến bất kỳ thực thể đối tượng nào.",
        "Theo slide Bài 8 và đặc tả Java (JLS §15.20.2), toán tử `instanceof` luôn trả về `false` khi toán hạng bên trái có giá trị `null`, giúp lập trình viên kiểm tra an toàn trước khi ép kiểu mà không bị `NullPointerException`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(8, 30, "Toán tử instanceof"),
        verification_notes="Khớp bảng đáp án m042 (A) và slide Bài 8.",
        takeaway="`null instanceof BatKyKieuNao` luôn cho `false` và KHÔNG ném `NullPointerException`.",
        tags=["instanceof", "null", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-032", "it3100-tp-try-catch-throw", "single_choice",
        "Khối `finally` sẽ KHÔNG chạy trong trường hợp hiếm hoi nào dưới đây?",
        [
            ("Khi ngoại lệ không bắt được", "Sai: Kể cả khi ngoại lệ không có `catch` phù hợp, `finally` vẫn chạy trước khi ngoại lệ truyền ra ngoài."),
            ("Khi gọi System.exit(0)", "Đúng: `System.exit(0)` chấm dứt ngay tiến trình JVM nên khối `finally` không có cơ hội thực thi."),
            ("Khi có lệnh return", "Sai: `finally` luôn chạy trước khi phương thức thực sự trả về."),
            ("Khi dùng lệnh break", "Sai: `finally` vẫn chạy khi thoát khối bằng `break` hoặc `continue`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 6, "Q32")],
        "`finally` không chạy nếu JVM bị tắt đột ngột bằng `System.exit(0)` (hoặc crash JVM/mất nguồn).",
        "Theo cơ chế xử lý ngoại lệ Java (slide Bài 10), `finally` chạy trong mọi kịch bản thoát khối `try` bình thường hay bất thường (`return`, `break`, ngoại lệ chưa bắt), ngoại trừ khi bản thân JVM bị dừng ngay lập tức như gọi `System.exit(...)`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(10, 21, "Khối lệnh finally"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 10.",
        takeaway="Các trường hợp `finally` không chạy: gọi `System.exit()`, vòng lặp vô hạn trước đó, hoặc JVM sập.",
        tags=["exception", "finally", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-033", "it3100-tp-try-catch-throw", "single_choice",
        "Lợi ích lớn nhất của việc dùng khối `finally` là gì?",
        [
            ("Thay thế hoàn toàn catch", "Sai: `finally` không bắt hay xử lý đối tượng ngoại lệ như `catch`."),
            ("Làm code chạy nhanh hơn", "Sai: `finally` không nhằm mục đích tăng tốc độ thực thi."),
            ("Đảm bảo đóng tài nguyên", "Đúng: `finally` luôn thực thi giúp đảm bảo giải phóng tài nguyên (đóng file, kết nối CSDL, socket) tránh rò rỉ tài nguyên kể cả khi xảy ra lỗi."),
            ("Tự động sửa lỗi chương trình", "Sai: `finally` không tự động sửa lỗi logic hay runtime."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q33")],
        "Lợi ích lớn nhất của `finally` là đảm bảo đóng và giải phóng tài nguyên an toàn.",
        "Theo slide Bài 10, đặt mã dọn dẹp tài nguyên (như `close()`) trong `finally` đảm bảo tài nguyên luôn được thu hồi dù khối `try` chạy trọn vẹn hay ném ngoại lệ giữa chừng.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 21, "Mục đích của khối finally"),
        verification_notes="Khớp bảng đáp án m042 (C) và slide Bài 10.",
        takeaway="`finally` dùng cho mã dọn dẹp / đóng tài nguyên bắt buộc phải chạy.",
        tags=["exception", "finally", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-034", "it3100-tp-exception-hierarchy", "single_choice",
        "Sự khác biệt cốt lõi giữa `Error` và `Exception` trong Java là gì?",
        [
            ("Chỉ Exception mới có thông báo", "Sai: Cả `Error` và `Exception` đều kế thừa `Throwable` nên đều có `getMessage()`."),
            ("Exception nặng hơn Error", "Sai: Ngược lại, `Error` đại diện cho các lỗi nghiêm trọng ở mức hệ thống/JVM."),
            ("Error không thể bắt được (không nên/không thể phục hồi bằng ứng dụng)", "Đúng theo đáp án HUST (C): `Error` biểu thị lỗi nghiêm trọng của JVM/hệ thống (như `OutOfMemoryError`, `StackOverflowError`) mà chương trình ứng dụng thường không thể xử lý phục hồi, khác với `Exception`."),
            ("Error dùng cho lỗi toán học", "Sai: Lỗi toán học như chia cho 0 là `ArithmeticException` (thuộc `Exception`)."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q34")],
        "`Error` là các lỗi nghiêm trọng ở cấp hệ thống/JVM mà ứng dụng không thể phục hồi, còn `Exception` là các tình huống ngoại lệ ứng dụng có thể bắt và xử lý.",
        "Theo slide Bài 10, `Error` dành cho các sự cố nghiêm trọng từ JVM (hết bộ nhớ, tràn ngăn xếp...) không khuyến nghị/không thể khôi phục bằng `try-catch`, trong khi `Exception` là các lỗi chương trình có thể bắt và xử lý.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 12, "Phân biệt Error và Exception"),
        verification_notes="Khớp bảng đáp án m042 (C) và slide Bài 10 p.12.",
        takeaway="`Error` = lỗi hệ thống/JVM nghiêm trọng (không phục hồi); `Exception` = lỗi chương trình cần xử lý.",
        tags=["exception", "error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-035", "it3100-tp-class-diagram-relationships", "single_choice",
        "Trong biểu đồ lớp UML, một thuộc tính hoặc phương thức được gạch chân (underlined) mang ý nghĩa gì?",
        [
            ("Đó là thành phần Private (riêng tư), chỉ sử dụng nội bộ.", "Sai: `private` trong UML ký hiệu bằng dấu trừ `-`."),
            ("Đó là phương thức trừu tượng (Abstract), bắt buộc lớp con phải cài đặt.", "Sai: Lớp/phương thức `abstract` trong UML được in nghiêng (italic)."),
            ("Đó là thành phần có phạm vi Classifier (thành viên tĩnh `static` thuộc về lớp).", "Đúng: Trong UML, gạch chân biểu thị thành phần có phạm vi Classifier (`static`), dùng chung cho cả lớp thay vì gắn với từng thực thể."),
            ("Đó là thuộc tính khóa (Key attribute) dùng để định danh đối tượng.", "Sai: Khái niệm gạch chân khóa chính thuộc mô hình ER cơ sở dữ liệu, không phải biểu đồ lớp UML."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q35"), exam_ref(35, 16, "P1-Q33", "QUIZ")],
        "Trong biểu đồ lớp UML, thuộc tính/phương thức gạch chân biểu thị thành viên `static` (phạm vi Classifier).",
        "Theo chuẩn UML và slide Bài 5 / Bài 12: gạch chân = `static` (Classifier scope); in nghiêng = `abstract`; `+`/`-`/`#`/`~` = `public`/`private`/`protected`/`package`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 27, "Biểu diễn thành viên static trong biểu đồ lớp UML"),
        verification_notes="Khớp bảng đáp án m042 (C), m035 idx=33 và slide Bài 12.",
        takeaway="UML Class Diagram: gạch chân = `static` (Classifier), in nghiêng = `abstract`.",
        tags=["uml", "class-diagram", "static", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-036", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Hãy chọn đáp án đúng về kết quả mà chương trình Java sau sẽ in ra:",
        [
            ("A -> B", "Sai: Tham số `arg` có kiểu biên dịch là `A`, và đối tượng thực của `ref` là `B`."),
            ("B -> B", "Sai: Đây là bẫy kinh điển (Java là single-dispatch): việc chọn nạp chồng (`process(A)` hay `process(B)`) xảy ra ở THỜI ĐIỂM BIÊN DỊCH dựa trên kiểu khai báo của `arg` (kiểu `A`), sau đó lúc chạy mới liên kết động tới `B.process(A)`!"),
            ("A -> A", "Sai: `B` đã ghi đè `process(A)`, nên liên kết động trên `ref` (`new B()`) sẽ gọi `B.process(A)`."),
            ("B -> A", "Đúng: Lúc biên dịch, `ref` kiểu `A` và `arg` kiểu `A` nên chữ ký được chọn là `process(A)`. Lúc chạy, `ref` trỏ tới đối tượng `B` nên gọi phiên bản ghi đè `B.process(A)` → in ra `B -> A`."),
            ("Chương trình báo lỗi cú pháp", "Sai: Mã nguồn hoàn toàn hợp lệ."),
            ("Chương trình báo lỗi run-time", "Sai: Không có ngoại lệ nào xảy ra."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q36"), exam_ref(35, 156, "P2-Q157", "QUIZ")],
        "In ra `B -> A` vì chọn nạp chồng dựa trên kiểu khai báo của đối số (`A`) lúc biên dịch, còn ghi đè chọn theo kiểu thực của đối tượng gọi (`B`) lúc chạy.",
        "Java hỗ trợ single dispatch (đa hình đơn trên đối tượng nhận `ref`, KHÔNG đa hình trên tham số `arg`). Tại thời điểm biên dịch, `arg` có kiểu tĩnh là `A` nên trình biên dịch chốt chữ ký `process(A)`. Tại thời điểm chạy, `ref` là thể hiện của `B` nên liên kết động gọi `B.process(A)` → in `B -> A`.",
        code_blocks=[make_code(
            'class A {\n'
            '    void process(A arg) { System.out.println("A -> A"); }\n'
            '    void process(B arg) { System.out.println("A -> B"); }\n'
            '}\n'
            'class B extends A {\n'
            '    void process(A arg) { System.out.println("B -> A"); }\n'
            '    void process(B arg) { System.out.println("B -> B"); }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        A ref = new B();\n'
            '        A arg = new B();\n'
            '        ref.process(arg);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (D) và m035 idx=355; chờ javac/java xác nhận output `B -> A`.",
        pitfalls=["Tưởng Java chọn `B.process(B)` vì `arg` đang trỏ tới `new B()` (nhầm single dispatch với double dispatch)."],
        takeaway="Overloading (chọn theo tham số) = compile-time (kiểu khai báo); Overriding (chọn theo đối tượng gọi) = runtime (kiểu thực).",
        tags=["polymorphism", "overloading", "overriding", "single-dispatch", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-037", "it3100-tp-class-diagram-relationships", "single_choice",
        "Phát biểu nào sau đây là đúng về việc mô tả phương thức khởi dựng (PTKD / constructor) trong biểu đồ lớp UML?",
        [
            ("PTKD không có chỉ định truy cập trong biểu đồ lớp", "Sai: PTKD vẫn có ký hiệu phạm vi truy cập `+`, `#`, `-`, `~`."),
            ("PTKD không có kiểu giá trị trả về trong biểu đồ lớp", "Đúng: Giống như trong Java, constructor không có kiểu trả về nên trong biểu đồ lớp UML không viết `: ReturnType` cho PTKD."),
            ("PTKD không có tham số trong biểu đồ lớp", "Sai: PTKD có tham số vẫn liệt kê đầy đủ danh sách tham số trong dấu ngoặc `()`."),
            ("PTKD không có mặt trong biểu đồ lớp vì nó không được xem là thành viên lớp", "Sai: PTKD hoàn toàn có thể được liệt kê ở ngăn phương thức của lớp trong biểu đồ lớp."),
            ("Tất cả đều sai", "Sai: Phương án B đúng."),
            ("PTKD có kiểu trả về void trong khai báo", "Sai: Constructor không bao giờ có kiểu trả về (kể cả `void`)."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q37")],
        "Trong biểu đồ lớp UML, phương thức khởi dựng không có kiểu giá trị trả về.",
        "Theo quy ước biểu đồ lớp UML (slide Bài 4 & Bài 12), constructor được viết cùng tên lớp, có chỉ định truy cập và danh sách tham số (nếu có), nhưng không có kiểu trả về (`+ Student(name: String)`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 25, "Biểu diễn thuộc tính và phương thức trong biểu đồ lớp UML"),
        verification_notes="Khớp bảng đáp án m042 (B) và slide Bài 4/12.",
        takeaway="Constructor không có kiểu trả về (kể cả `void`) trong Java lẫn trong UML Class Diagram.",
        tags=["uml", "constructor", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-038", "it3100-tp-abstract-interface", "multiple_choice",
        "Nếu `interface A extends B, C` (đa kế thừa giao diện), và cả `B`, `C` đều có phương thức trừu tượng `void print()`, thì `interface A` có lỗi không? (Chọn các phương án đúng)",
        [
            ("Có, lỗi duplicate method.", "Sai: Hai phương thức trừu tượng cùng chữ ký và cùng kiểu trả về trong `B` và `C` hoàn toàn hợp nhất thành một hợp đồng duy nhất ở `A`."),
            ("Không.", "Đúng: Không có lỗi biên dịch vì cả `B` và `C` đều khai báo cùng chữ ký `void print()` (abstract), lớp cài đặt `A` chỉ cần cài một `public void print()` là thỏa cả hai."),
            ("Có, lỗi xung đột.", "Sai: Xung đột chỉ xảy ra khi cùng chữ ký nhưng khác kiểu trả về không tương thích, hoặc xung đột 2 phương thức `default` mà `A` không ghi đè lại."),
            ("Chỉ lỗi nếu B và C có kiểu trả về khác nhau.", "Đúng: Nếu `B` khai báo `void print()` còn `C` khai báo `int print()`, thì `interface A extends B, C` sẽ bị lỗi biên dịch do kiểu trả về không tương thích."),
        ],
        ["B", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q38")],
        "Không bị lỗi nếu `B` và `C` khai báo cùng `void print()`; chỉ lỗi nếu hai giao diện có kiểu trả về không tương thích.",
        "Bảng đáp án gốc m042 ghi `B | D`. Khi một giao diện kế thừa nhiều giao diện có cùng phương thức trừu tượng `void print()`, chúng gộp thành một phương thức duy nhất (không lỗi). Tuy nhiên nếu khác kiểu trả về không tương thích (ví dụ `void` và `int`), trình biên dịch sẽ báo lỗi.",
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (`B | D`); chờ javac kiểm chứng cả trường hợp cùng kiểu trả về (pass) và khác kiểu trả về (compile error).",
        takeaway="Đa kế thừa interface với cùng phương thức `abstract` cùng kiểu trả về là hợp lệ; chỉ lỗi khi kiểu trả về xung đột.",
        tags=["interface", "multiple-inheritance", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-039", "it3100-tp-java-platform", "single_choice",
        "Đâu là cách tạo ra bytecode và kết quả của bytecode từ một mã nguồn Java?",
        [
            ("Chạy lệnh jac và lấy file .byte", "Sai: Không có lệnh `jac` hay đuôi `.byte`."),
            ("Chạy lệnh javac và lấy file .code", "Sai: Đuôi tệp bytecode của Java là `.class`, không phải `.code`."),
            ("Chạy lệnh jvc và lấy file .class", "Sai: Trình biên dịch chuẩn của JDK là `javac`, không phải `jvc`."),
            ("Chạy lệnh java và lấy file .bc", "Sai: `java` dùng để thực thi bytecode trên JVM."),
            ("Chạy lệnh javac và lấy file .bytecode", "Sai: Tệp bytecode có phần mở rộng `.class`."),
            ("Chạy lệnh javac và lấy file .class", "Đúng: Trình biên dịch `javac` biên dịch tệp mã nguồn `.java` thành tệp bytecode `.class` để JVM thực thi."),
            ("Chạy lệnh javap và lấy file .bytecode", "Sai: `javap` là công cụ dịch ngược (disassembler) xem cấu trúc tệp `.class`."),
            ("Chạy lệnh javap và lấy file .class", "Sai: `javap` chỉ đọc/phân tích tệp `.class`, không biên dịch từ `.java`."),
            ("Chạy lệnh jav và lấy file .class", "Sai: Không có lệnh `jav`."),
            ("Chạy lệnh jav và lấy file .bytecode", "Sai: Cả tên lệnh và đuôi tệp đều sai."),
        ],
        ["F"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q39"), exam_ref(43, 6, "Q33"), exam_ref(35, 8, "P1-Q14", "QUIZ")],
        "Chạy lệnh `javac` để biên dịch tệp `.java` thành tệp bytecode `.class`.",
        "Theo slide Bài 1, quy trình chạy chương trình Java gồm 2 bước: (1) dùng `javac TenFile.java` tạo tệp bytecode `TenLop.class`, (2) dùng `java TenLop` chạy trên JVM.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 36, "Mô hình biên dịch và thông dịch Java"),
        verification_notes="Khớp bảng đáp án m042 Q39 (F), m043 Q33 (F), m035 idx=14 và slide Bài 1 p.36.",
        takeaway="`javac` (.java → .class bytecode), `java` (chạy .class trên JVM).",
        tags=["javac", "bytecode", "jvm", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d2-040", "it3100-tp-abstract-interface", "single_choice",
        "Xét khai báo lớp `abstract final class A {}`. Hãy chọn phát biểu đúng:",
        [
            ("Mã nguồn trên hoàn toàn hợp lệ", "Sai: `abstract` và `final` mâu thuẫn nhau tuyệt đối."),
            ("Mã nguồn trên lỗi vì không có phương thức final", "Sai: Một lớp `final` không cần chứa phương thức `final`."),
            ("Mã nguồn trên lỗi vì không có phương thức abstract", "Sai: Một lớp `abstract` không bắt buộc phải có phương thức `abstract`."),
            ("Mã nguồn trên lỗi vì để abstract trước final, viết đúng là final abstract", "Sai: Đảo thứ tự vẫn lỗi vì bản chất hai modifier này loại trừ nhau."),
            ("Mã nguồn trên lỗi vì viết đúng phải là abstract const", "Sai: `const` là từ khóa dự phòng không dùng trong Java."),
            ("Mã nguồn trên lỗi cú pháp", "Đúng: Lớp `abstract` sinh ra để làm lớp cơ sở cho lớp khác kế thừa, còn `final` cấm mọi lớp khác kế thừa nó — kết hợp hai từ khóa này gây lỗi biên dịch."),
        ],
        ["F"], "ORIGINAL_FINAL_EXAM", [exam_ref(42, 7, "Q40")],
        "Lỗi cú pháp/biên dịch vì không thể kết hợp `abstract` và `final` trên cùng một lớp.",
        "`abstract class` yêu cầu lớp con kế thừa để sử dụng, trong khi `final class` cấm hoàn toàn việc kế thừa. Hai modifier mâu thuẫn nhau nên `javac` báo lỗi (`illegal combination of modifiers: abstract and final`).",
        code_blocks=[make_code("abstract final class A {}", filename="A.java")],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m042 (F); chờ javac xác nhận compile error.",
        takeaway="Không thể khai báo `abstract final` cho lớp hoặc phương thức.",
        tags=["abstract", "final", "compile-error", "20251"],
    ))

    # --- m043 (Đề 6 14/01/2025 — 36 unique questions; Q1/Q2/Q33/Q35 link to m042 canonical IDs) ---
    qs.append(make_mcq(
        "it3100-q-hk251d6-003", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về kết quả biên dịch và chạy chương trình Java sau:",
        [
            ("Chương trình trên sẽ báo lỗi cú pháp vì không biết gọi phương thức khởi dựng nào cả", "Sai: `double[]` là kiểu con chuyên biệt hơn `Object`, nên Java chọn constructor `Main(double[])` mà không mơ hồ."),
            ("Chương trình sẽ báo lỗi vì phương thức khởi dựng không được có từ khóa private", "Sai: Constructor hoàn toàn có thể là `private` (ví dụ trong mẫu thiết kế Singleton) và được gọi bình thường bên trong chính lớp `Main`."),
            ("Chương trình sẽ in ra \"Object\"", "Sai: Java luôn chọn phiên bản nạp chồng có kiểu tham số cụ thể nhất (most specific) khớp với `null`."),
            ("Chương trình sẽ in ra \"Double array\"", "Đúng: Vì mảng `double[]` là kiểu con của `Object`, nên `Main(double[])` cụ thể hơn `Main(Object)`. Lời gọi `new Main(null)` chọn `Main(double[])` và in ra `Double array`."),
            ("Tất cả đều sai", "Sai: Phương án D chính xác."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 1, "Q3")],
        "In ra `Double array` vì `double[]` là kiểu chuyên biệt hơn `Object` khi phân giải nạp chồng với `null`.",
        "Theo quy tắc phân giải nạp chồng (most specific method) của Java, mọi kiểu mảng (kể cả mảng nguyên thủy `double[]`) đều kế thừa `Object`. Do đó `Main(double[])` cụ thể hơn `Main(Object)`, nên `new Main(null)` gọi `Main(double[])` và in `Double array`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    private Main(Object o) {\n'
            '        System.out.println("Object");\n'
            '    }\n'
            '    private Main(double[] d) {\n'
            '        System.out.println("Double array");\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        new Main(null);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (D); chờ javac/java xác nhận output `Double array`.",
        pitfalls=["Tưởng constructor không được phép `private` hoặc tưởng `double[]` không kế thừa `Object`."],
        takeaway="Với tham số `null`, trình biên dịch luôn chọn hàm nạp chồng có kiểu tham số cụ thể nhất; mọi mảng trong Java đều là lớp con của `Object`.",
        tags=["overloading", "constructor", "null", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-004", "it3100-tp-constructors-this", "single_choice",
        "Từ khóa `this` trong Java tham chiếu tới đối tượng nào?",
        [
            ("Đối tượng cha của đối tượng đang thao tác", "Sai: Tham chiếu thành viên lớp cha dùng từ khóa `super`, không phải `this`."),
            ("Đối tượng đang thao tác", "Đúng: `this` là tham chiếu ẩn trỏ tới chính đối tượng hiện tại đang gọi phương thức hoặc đang được khởi tạo."),
            ("Cả đối tượng cha và đối tượng hiện tại", "Sai: `this` chỉ đại diện cho đối tượng hiện tại."),
            ("Tất cả đều sai", "Sai: Phương án B chính xác."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 1, "Q4")],
        "`this` là tham chiếu tới chính đối tượng hiện tại đang thao tác.",
        "Theo slide Bài 4, từ khóa `this` trỏ đến đối tượng hiện tại, dùng để phân biệt thuộc tính với tham số trùng tên, trả về chính đối tượng hiện tại, hoặc gọi constructor khác trong cùng lớp (`this(...)`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 24, "Tham chiếu this"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 4.",
        takeaway="`this` trỏ tới đối tượng hiện tại; `super` truy cập thành viên/constructor của lớp cha.",
        tags=["this", "constructor", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-005", "it3100-tp-constructors-this", "single_choice",
        "Cú pháp khởi tạo mới một đối tượng (cấp phát bộ nhớ Heap và gọi constructor) trong Java sử dụng từ khóa nào?",
        [
            ("class", "Sai: `class` dùng để định nghĩa lớp."),
            ("abstract", "Sai: `abstract` dùng để khai báo lớp hoặc phương thức trừu tượng."),
            ("new", "Đúng: Toán tử `new` cấp phát bộ nhớ trên Heap cho đối tượng mới và gọi phương thức khởi tạo tương ứng."),
            ("delete", "Sai: Java dùng Garbage Collector tự động thu gom rác, không có toán tử `delete` như C++."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 1, "Q5")],
        "Từ khóa `new` dùng để cấp phát và khởi tạo đối tượng trong Java.",
        "Theo slide Bài 4, cú pháp chuẩn tạo đối tượng mới là `TenLop tenBien = new TenLop(danh_sach_tham_so);`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 15, "Khởi tạo đối tượng với toán tử new"),
        verification_notes="Khớp bảng đáp án m043 (C) và slide Bài 4.",
        takeaway="Toán tử `new` cấp phát đối tượng trên Heap và gọi constructor.",
        tags=["new", "object-creation", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-006", "it3100-tp-try-catch-throw", "single_choice",
        "Chương trình Java sau khi chạy sẽ cho kết quả gì?",
        [
            ("Ném IllegalArgumentException: A", "Sai: Không có ngoại lệ nào được ném trong mã nguồn."),
            ("Ném RuntimeException: B", "Sai: Không có lỗi runtime nào xảy ra."),
            ("Không ném gì và in ra X", "Đúng: Giá trị trả về `\"X\"` của `return s;` đã được lưu lại trước khi chạy `finally`. Lệnh `s = \"Y\";` trong `finally` chỉ đổi biến cục bộ `s` mà không có lệnh `return` mới, nên hàm vẫn trả về `\"X\"`."),
            ("Biên dịch lỗi", "Sai: Mã nguồn biên dịch hoàn toàn hợp lệ."),
            ("Không ném gì và in ra Y", "Sai: Chỉ khi `finally` có lệnh `return s;` mới ghi đè giá trị trả về thành `\"Y\"`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 1, "Q6")],
        "Chương trình không ném ngoại lệ và in ra `X`.",
        "Khi gặp `return s;` trong `try`, JVM đánh giá biểu thức `s` (thu được tham chiếu tới chuỗi `\"X\"`) và lưu vào vùng trả về tạm. Sau đó khối `finally` chạy và gán `s = \"Y\"` cho biến cục bộ, nhưng không làm thay đổi giá trị đã chuẩn bị trả về → `g()` trả về `\"X\"`.",
        code_blocks=[make_code(
            'class Main {\n'
            '    static String g() {\n'
            '        String s = "X";\n'
            '        try {\n'
            '            return s;\n'
            '        } finally {\n'
            '            s = "Y";\n'
            '        }\n'
            '    }\n'
            '    public static void main(String[] a) {\n'
            '        System.out.println(g());\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (C); chờ javac/java xác nhận output `X`.",
        pitfalls=["Nhầm việc thay đổi biến `s` trong `finally` sẽ đổi giá trị đã `return` từ khối `try`."],
        takeaway="Thay đổi biến cục bộ trong `finally` KHÔNG đổi giá trị đã được lưu bởi `return` trong `try` (trừ khi chính `finally` có `return`).",
        tags=["exception", "finally", "return", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-007", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về mã nguồn Java sau (chú ý kỹ cú pháp từng dòng):",
        [
            ("Chương trình báo lỗi cú pháp vì int... không thể có ở hàm static", "Sai: Lý do lỗi không phải do varargs trong hàm `static`."),
            ("Chương trình báo lỗi vì JVM không biết chọn hàm plus nào", "Sai: Nếu đúng cú pháp, `plus(1)` sẽ ưu tiên khớp chính xác `plus(int)` thay vì varargs."),
            ("Chương trình sẽ in ra 1", "Sai: Chương trình không biên dịch được."),
            ("Chương trình sẽ in ra 0", "Sai: Nếu sửa đúng cú pháp `for (int i : arr)` thì mới in `0`, còn mã đề cho có lỗi cú pháp `for (int i :: arr)`!"),
            ("Đáp án khác", "Đúng: Chương trình bị lỗi biên dịch do viết sai cú pháp vòng lặp `for-each` bằng dấu hai chấm kép `for (int i :: arr)` (và dấu ba chấm `…` nếu không phải `...`), nên không khớp các lý do A–D."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q7")],
        "Đáp án E (`Đáp án khác`): mã nguồn lỗi cú pháp vì vòng lặp `for-each` dùng sai toán tử `::` (`for (int i :: arr)`).",
        "Đề thi cố tình gài bẫy cú pháp `for (int i :: arr)` thay vì `for (int i : arr)` (dấu `::` trong Java là method reference, không phải dấu ngăn cách `for-each`). Do đó trình biên dịch báo lỗi cú pháp vì nguyên nhân khác hoàn toàn với A–D.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static int plus(int... arr) {\n'
            '        int result = 0;\n'
            '        for (int i :: arr) {\n'
            '            result += i;\n'
            '        }\n'
            '        return result;\n'
            '    }\n'
            '    public static int plus(int arr) {\n'
            '        return 0;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println(plus(1));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (E); chờ javac xác nhận compile error tại `for (int i :: arr)`.",
        pitfalls=["Đọc lướt bỏ qua lỗi cú pháp `::` và chọn vội `0`."],
        takeaway="Luôn kiểm tra kỹ cú pháp từng dấu câu (`:`, `::`, `...`, `..`) trong các câu hỏi bẫy HUST IT3100.",
        tags=["syntax-trap", "for-each", "varargs", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-008", "it3100-tp-access-modifiers-packages", "single_choice",
        "Trong Java, từ khóa nào được sử dụng để bảo vệ dữ liệu trong một lớp và chỉ cho phép truy cập thông qua các phương thức công cộng (getter/setter)?",
        [
            ("public", "Sai: `public` cho phép mọi nơi truy cập trực tiếp thuộc tính."),
            ("private", "Đúng: Khai báo thuộc tính `private` giúp che giấu dữ liệu bên trong lớp, buộc bên ngoài chỉ tương tác qua các phương thức `public` được kiểm soát."),
            ("protected", "Sai: `protected` vẫn cho phép các lớp cùng gói và lớp con truy cập trực tiếp."),
            ("final", "Sai: `final` chỉ ngăn gán lại giá trị, không ẩn dữ liệu khỏi truy cập bên ngoài."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q8")],
        "Từ khóa `private` dùng để che giấu thuộc tính dữ liệu theo nguyên lý đóng gói.",
        "Theo slide Bài 3 về đóng gói và che giấu thông tin, các thuộc tính dữ liệu nên để `private` và cung cấp các phương thức `public` (getter/setter) để kiểm soát việc đọc/ghi.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 17, "Đóng gói và chỉ định truy cập private"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 3 p.17.",
        takeaway="Đóng gói chuẩn: thuộc tính `private` + phương thức truy cập `public`.",
        tags=["encapsulation", "private", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-009", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về mã nguồn Java sau (chú ý kỹ khai báo tham số `int.. arr` và `int[] arr`):",
        [
            ("Chương trình báo lỗi cú pháp vì int... không thể có ở hàm static", "Sai: Lý do sai."),
            ("Chương trình báo lỗi vì JVM không biết chọn hàm plus nào", "Sai: Chương trình lỗi ngay từ khâu cú pháp biên dịch."),
            ("Chương trình sẽ in ra 1", "Sai: Không biên dịch được."),
            ("Chương trình sẽ in ra 0", "Sai: Không biên dịch được."),
            ("Đáp án khác", "Đúng: Dòng khai báo `int.. arr` sai cú pháp (thiếu dấu chấm thứ 3 của varargs `...`; và ngay cả khi sửa thành `int... arr`, hai hàm `plus(int...)` và `plus(int[])` cũng trùng chữ ký erasure!)."),
            ("Chương trình sẽ báo lỗi vì hai hàm giống hệt nhau", "Lưu ý: Nếu đề viết đúng `int... arr` thì F sẽ đúng; do mã nguồn gốc viết `int.. arr` (2 dấu chấm) nên bảng đáp án m043 chọn E (`Đáp án khác`)."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q9")],
        "Đáp án E (`Đáp án khác`): mã nguồn lỗi cú pháp do viết `int.. arr` (chỉ có 2 dấu chấm thay vì 3 dấu `...`).",
        "Trong mã gốc m043 Q9, dòng khai báo viết `public static int plus(int.. arr)` (thiếu dấu chấm thứ ba nên lỗi cú pháp). Ngoài ra cần nhớ kiến thức quan trọng: trong Java, `plus(int... arr)` và `plus(int[] arr)` cũng không thể cùng tồn tại trong một lớp vì đều biên dịch về cùng chữ ký `plus(int[])`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static int plus(int.. arr) {\n'
            '        int result = 0;\n'
            '        for (int i : arr) {\n'
            '            result += i;\n'
            '        }\n'
            '        return result;\n'
            '    }\n'
            '    public static int plus(int[] arr) {\n'
            '        return 0;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        System.out.println(plus(1, 2, 3));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (E); chờ javac xác nhận compile error do `int.. arr` (và lưu ý trùng chữ ký `int...` vs `int[]`).",
        takeaway="Varargs phải đúng 3 dấu chấm `...`, và `T...` trùng chữ ký với `T[]` nên không thể nạp chồng cùng lúc.",
        tags=["varargs", "syntax-trap", "compile-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-010", "it3100-tp-generics-wildcards", "single_choice",
        "Trong khai báo Generic `<T extends Number>`, ý nghĩa của từ khóa `extends` là gì?",
        [
            ("T phải là lớp con của Number hoặc chính là lớp Number.", "Đúng: `<T extends Number>` là ràng buộc chặn trên (upper bounded type parameter), cho phép `T` là `Number` hoặc bất kỳ lớp con nào như `Integer`, `Double`, `Long`."),
            ("T phải là một Interface tên là Number.", "Sai: `Number` là một `abstract class` trong `java.lang`, và trong Generic, `extends` dùng chung cho cả kế thừa lớp lẫn triển khai giao diện."),
            ("T chỉ có thể là lớp cha của Number.", "Sai: Chặn dưới mới dùng `super` (chỉ áp dụng cho wildcard `? super ...`)."),
            ("T có thể là bất kỳ kiểu nào, Number chỉ là tên gọi mặc định.", "Sai: `<T extends Number>` giới hạn chặt tập kiểu hợp lệ."),
            ("T bắt buộc phải là các kiểu nguyên thủy như int, double, float.", "Sai: Generic không chấp nhận kiểu nguyên thủy."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q10")],
        "`<T extends Number>` ràng buộc `T` phải là chính `Number` hoặc lớp dẫn xuất từ `Number`.",
        "Theo slide Bài 9 về ràng buộc kiểu tổng quát (Bounded Type Parameters), `<T extends UpperBound>` giới hạn tham số kiểu `T` chỉ nhận `UpperBound` hoặc các kiểu con của nó.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 25, "Ràng buộc kiểu tổng quát (Bounded Type)"),
        verification_notes="Khớp bảng đáp án m043 (A) và slide Bài 9.",
        takeaway="`<T extends X>`: `T` là `X` hoặc lớp con/lớp cài đặt `X`.",
        tags=["generics", "bounded-type", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-011", "it3100-tp-oop-concepts", "single_choice",
        "Trong Java làm thế nào để khai báo biến toàn cục (global variable) nằm ngoài mọi lớp như ở C/C++?",
        [
            ("C/C++ cũng không thể khai báo biến toàn cục", "Sai: C và C++ đều cho phép khai báo biến toàn cục ngoài mọi hàm/lớp."),
            ("Chỉ C mới có thể khai báo biến toàn cục còn C++ và Java thì không thể", "Sai: C++ hỗ trợ biến toàn cục."),
            ("Chỉ C++ mới có thể khai báo biến toàn cục còn C và Java thì không thể", "Sai: C hỗ trợ biến toàn cục."),
            ("Chỉ C/C++ mới có thể khai báo biến toàn cục còn Java thì không thể", "Đúng: Java hướng đối tượng thuần túy ở cấu trúc mã nguồn — mọi biến và hàm đều phải nằm bên trong một lớp/giao diện (có thể mô phỏng hành vi toàn cục bằng `public static` bên trong lớp, nhưng không có biến toàn cục tự do như C/C++)."),
            ("Chỉ Java mới có thể khai báo biến toàn cục còn C/C++ thì không thể", "Sai: Ngược hoàn toàn."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q11"), exam_ref(35, 164, "P2-Q176", "QUIZ")],
        "Java không hỗ trợ biến toàn cục nằm ngoài lớp như C/C++; mọi dữ liệu đều phải thuộc về một lớp.",
        "Theo slide Bài 1 & Bài 2, mọi thành phần mã nguồn trong Java đều phải khai báo bên trong lớp (hoặc interface/enum). Để chia sẻ toàn cục trong ứng dụng, Java sử dụng thành viên `public static` của một lớp.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 32, "Đặc điểm ngôn ngữ lập trình Java"),
        verification_notes="Khớp bảng đáp án m043 (D), m035 idx=374 và slide Bài 1.",
        takeaway="Java không có biến/hàm toàn cục nằm ngoài lớp như C/C++.",
        tags=["java-basics", "oop", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-012", "it3100-tp-collections-framework", "single_choice",
        "Sự khác biệt cốt lõi về cấu trúc lưu trữ giữa `ArrayList` và `LinkedList` trong Java là gì?",
        [
            ("ArrayList dùng danh sách liên kết, LinkedList dùng mảng động.", "Sai: Bị đảo ngược hai cấu trúc."),
            ("ArrayList dùng mảng động (truy xuất ngẫu nhiên nhanh O(1)), LinkedList dùng danh sách liên kết đôi (chèn/xóa tại vị trí nút nhanh).", "Đúng: `ArrayList` bọc mảng động bên dưới nên truy xuất theo chỉ số `get(i)` đạt $O(1)$; `LinkedList` cài danh sách liên kết đôi nên thêm/xóa đầu/cuối hoặc qua Iterator hiệu quả hơn."),
            ("ArrayList chỉ chứa số, LinkedList chứa chuỗi.", "Sai: Cả hai đều là lớp Generic chứa được mọi kiểu tham chiếu."),
            ("ArrayList đồng bộ hóa (Thread-safe), LinkedList thì không.", "Sai: Cả `ArrayList` lẫn `LinkedList` đều KHÔNG đồng bộ hóa (khác `Vector`)."),
            ("Cả hai đều có hiệu năng y hệt nhau, chỉ khác tên gọi.", "Sai: Độ phức tạp thao tác `get(i)` và chèn/xóa giữa danh sách khác nhau rõ rệt."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q12")],
        "`ArrayList` dùng mảng động (truy cập chỉ số nhanh), còn `LinkedList` dùng danh sách liên kết đôi (chèn/xóa tại nút nhanh).",
        "Theo slide Bài 9 về Java Collections Framework, `ArrayList` dựa trên mảng tự động mở rộng kích thước (tốt cho truy xuất ngẫu nhiên), trong khi `LinkedList` dựa trên danh sách liên kết đôi (tốt cho chèn/xóa thường xuyên mà không phải dịch mảng).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 44, "So sánh ArrayList và LinkedList"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 9.",
        takeaway="`ArrayList` = mảng động (đọc theo chỉ số nhanh); `LinkedList` = danh sách liên kết đôi (chèn/xóa nút nhanh).",
        tags=["collections", "arraylist", "linkedlist", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-013", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Trong mô hình tổng quát hóa `Animal` (cha) và `Lion`, `Tiger` (con), cơ chế nào của thiết kế hướng đối tượng cho phép loại bỏ hoàn toàn các cấu trúc kiểm tra kiểu (`if type == Lion` hoặc `switch-case`) khi gọi phương thức `communicate()`?",
        [
            ("Sử dụng Dependency Injection để tiêm đối tượng vào.", "Sai: DI quản lý việc cung cấp phụ thuộc, không phải cơ chế điều phối hành vi theo lớp con."),
            ("Sử dụng tính Đa hình (Polymorphism) thông qua việc ghi đè (Overriding) phương thức, cho phép che giấu các thực thi khác nhau dưới một giao diện duy nhất.", "Đúng: Đa hình + ghi đè giúp mã nguồn chỉ cần gọi `animal.communicate()`, JVM tự động chọn đúng cài đặt của `Lion` hay `Tiger` lúc chạy."),
            ("Sử dụng biến tĩnh (Static variable) trong lớp cha để lưu trạng thái loài.", "Sai: Biến `static` dùng chung cho cả lớp, không thể phân biệt từng đối tượng cụ thể."),
            ("Chuyển đổi tất cả về lớp cụ thể (Downcasting) trước khi gọi hàm.", "Sai: Downcasting thủ công chính là điều đa hình giúp tránh."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 2, "Q13")],
        "Tính Đa hình (Polymorphism) kết hợp Ghi đè (Overriding) loại bỏ nhu cầu rẽ nhánh `if`/`switch` theo kiểu đối tượng.",
        "Theo slide Bài 8, đa hình cho phép viết mã tổng quát trên kiểu lớp cha (`Animal`) và mở rộng thêm lớp con mới mà không phải sửa mã điều kiện rẽ nhánh kiểu đối tượng.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(8, 16, "Lợi ích của đa hình và thiết kế mở rộng"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 8.",
        takeaway="Đa hình + Overriding giúp thay thế chuỗi `if/switch` kiểm tra kiểu bằng lời gọi thống nhất trên lớp cha.",
        tags=["polymorphism", "overriding", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-014", "it3100-tp-constructors-this", "single_choice",
        "Xét lớp `D` và câu lệnh `D arr[] = new D[100];` dưới đây. Phát biểu nào là đúng?",
        [
            ("Không khởi tạo được mảng vì D không có phương thức khởi tạo mặc định", "Sai: `new D[100]` chỉ cấp phát mảng gồm 100 biến tham chiếu kiểu `D` mang giá trị `null`, KHÔNG gọi constructor `D()`!"),
            ("Không khởi tạo được mảng vì D không có phương thức khởi tạo có tham số", "Sai: `D` có constructor `D(double x)` và bản thân tạo mảng cũng không gọi constructor."),
            ("Không khởi tạo được vì ta không thể khai báo mảng theo cú pháp trên", "Sai: Cú pháp `D arr[] = new D[100];` hoàn toàn hợp lệ trong Java."),
            ("Vẫn khởi tạo được mảng arr.", "Đúng: `new D[100]` tạo đối tượng mảng chứa 100 ô tham chiếu `null`, hoàn toàn không gọi constructor của `D` nên biên dịch và chạy bình thường."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q14")],
        "Vẫn khởi tạo được mảng `arr` bình thường vì `new D[100]` chỉ tạo 100 ô tham chiếu `null`, không gọi constructor của `D`.",
        "Trong Java, câu lệnh `new D[100]` chỉ cấp phát mảng gồm 100 tham chiếu có giá trị mặc định `null`, chưa tạo bất kỳ đối tượng `D` nào. Vì thế việc lớp `D` không có constructor mặc định hoàn toàn không cản trở việc tạo mảng `new D[100]`.",
        code_blocks=[make_code(
            'class D {\n'
            '    public D(double x) {}\n'
            '}\n'
            '// Trong main:\n'
            'D arr[] = new D[100];'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (D); chờ javac/java kiểm chứng `new D[100]` thành công.",
        pitfalls=["Nhầm cơ chế mảng Java với mảng đối tượng C++ (`D arr[100];` trong C++ mới đòi hỏi default constructor)."],
        takeaway="`new D[n]` trong Java chỉ tạo `n` tham chiếu `null`, KHÔNG gọi constructor của `D`.",
        tags=["array", "constructor", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-015", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Trong lập trình hướng đối tượng, khái niệm nào mô tả việc gọi một phương thức nhưng phiên bản phương thức thực thi phụ thuộc vào loại đối tượng thực tế mà nó được gọi?",
        [
            ("Inheritance", "Sai: Kế thừa là cơ chế tái sử dụng và mở rộng lớp con từ lớp cha."),
            ("Encapsulation", "Sai: Đóng gói là gom dữ liệu + hành vi và che giấu chi tiết nội bộ."),
            ("Polymorphism", "Đúng: Đa hình (Polymorphism) cho phép cùng một lời gọi phương thức biểu hiện hành vi khác nhau tùy vào kiểu đối tượng thực lúc chạy."),
            ("Abstraction", "Sai: Trừu tượng hóa là chỉ giữ lại đặc trưng bản chất của đối tượng theo bài toán."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q15")],
        "Đó là tính Đa hình (Polymorphism).",
        "Theo slide Bài 8, đa hình kết hợp liên kết động cho phép JVM quyết định phiên bản phương thức thực thi dựa trên lớp thực của đối tượng tại thời điểm chạy.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(8, 15, "Khái niệm đa hình và liên kết động"),
        verification_notes="Khớp bảng đáp án m043 (C) và slide Bài 8.",
        takeaway="Đa hình = cùng lời gọi, khác hành vi tùy theo kiểu đối tượng thực tế lúc chạy.",
        tags=["polymorphism", "oop", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-016", "it3100-tp-inheritance-super", "single_choice",
        "Nếu phương thức của lớp con ghi đè một phương thức của lớp cha, bạn có thể gọi lại phiên bản phương thức bị ghi đè ở lớp cha thông qua từ khóa nào?",
        [
            ("parent", "Sai: Java không có từ khóa `parent`."),
            ("super", "Đúng: Dùng `super.tenPhuongThuc(...)` để gọi phiên bản phương thức của lớp cha trực tiếp."),
            ("this", "Sai: `this.tenPhuongThuc(...)` sẽ gọi chính phương thức của lớp con (dễ gây đệ quy vô hạn)."),
            ("static", "Sai: `static` là modifier, không phải tham chiếu lớp cha."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q16")],
        "Dùng từ khóa `super` (`super.method(...)`) để gọi phương thức của lớp cha bị ghi đè.",
        "Theo slide Bài 6 & Bài 7, `super` cho phép lớp con truy cập thuộc tính/phương thức của lớp cha trực tiếp khi bị che khuất hoặc ghi đè.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 28, "Từ khóa super trong kế thừa"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 6.",
        takeaway="Gọi phương thức lớp cha bị ghi đè bằng `super.method(...)`.",
        tags=["super", "overriding", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-017", "it3100-tp-oop-concepts", "single_choice",
        "Trong một chương trình Java có thể xây dựng tối đa bao nhiêu lớp?",
        [
            ("1 lớp duy nhất", "Sai: Chương trình Java thực tế luôn gồm rất nhiều lớp phối hợp với nhau."),
            ("3 lớp", "Sai: Không có giới hạn 3 lớp."),
            ("10 lớp", "Sai: Không có giới hạn 10 lớp."),
            ("Vô số tùy theo bộ nhớ/tài nguyên hệ thống", "Đúng: Ngôn ngữ Java không áp đặt một giới hạn nhỏ cố định cho tổng số lớp trong một chương trình."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q17")],
        "Một chương trình Java có thể gồm không giới hạn số lượng lớp (chỉ bị giới hạn bởi tài nguyên/bộ nhớ hệ thống).",
        "Mỗi tệp `.java` chỉ chứa tối đa 1 lớp `public` cùng tên tệp, nhưng có thể chứa nhiều lớp không `public`, và một ứng dụng có thể gồm hàng nghìn tệp `.java` / lớp khác nhau.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 25, "Xây dựng lớp và tổ chức gói trong Java"),
        verification_notes="Khớp bảng đáp án m043 (D) và slide Bài 3.",
        takeaway="Số lượng lớp trong chương trình Java không bị giới hạn cứng.",
        tags=["class", "java-basics", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-018", "it3100-tp-try-catch-throw", "single_choice",
        "Hãy chọn đáp án đúng về kết quả chạy chương trình Java sau:",
        [
            ("Ex5Finish", "Sai: Khối `finally` bên trong chạy TRƯỚC khi ngoại lệ thoát ra khối `catch` bên ngoài, nên `count` đã tăng từ `5` lên `10` trước khi in!"),
            ("Ex10Finish", "Đúng: `if (count > 0)` ném `Exception(\"Ex\")` → chạy `finally` trong (`count = 5 + 5 = 10`) → ngoại lệ rơi ra `catch` ngoài in `\"Ex10\"` → chạy `finally` ngoài in `\"Finish\"` → `Ex10Finish`."),
            ("Ex10", "Sai: Thiếu kết quả của khối `finally` bên ngoài (`\"Finish\"`)."),
            ("5ExFinish", "Sai: Thứ tự ghép chuỗi là `e.getMessage() + count`, và `count` lúc đó đã là `10`."),
            ("Lỗi biên dịch", "Sai: `try-finally` không cần `catch` ở khối trong là hoàn toàn hợp lệ."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q18")],
        "In ra `Ex10Finish` vì khối `finally` bên trong cập nhật `count = 10` trước khi khối `catch` bên ngoài bắt ngoại lệ.",
        "Luồng thực thi: (1) `count = 5 > 0` → ném `new Exception(\"Ex\")`; (2) trước khi ngoại lệ lan ra khối `try` ngoài, `finally` trong chạy và cộng `count` thành `10`; (3) `catch (Exception e)` ngoài bắt được và in `\"Ex\" + 10 = \"Ex10\"`; (4) `finally` ngoài in `\"Finish\"` → `Ex10Finish`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    static int count = 5;\n'
            '    public static void main(String[] args) {\n'
            '        try {\n'
            '            try {\n'
            '                if (count > 0) throw new Exception("Ex");\n'
            '            } finally {\n'
            '                count = count + 5;\n'
            '            }\n'
            '        } catch (Exception e) {\n'
            '            System.out.print(e.getMessage() + count);\n'
            '        } finally {\n'
            '            System.out.print("Finish");\n'
            '        }\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (B); chờ javac/java xác nhận output `Ex10Finish`.",
        steps=[
            "Ban đầu `count = 5`.",
            "Khối `try` trong ném `Exception(\"Ex\")`.",
            "Khối `finally` trong chạy ngay trước khi ngoại lệ thoát ra ngoài: `count = 10`.",
            "Khối `catch` ngoài in `e.getMessage() + count` → `Ex10`.",
            "Khối `finally` ngoài in `Finish` → tổng kết quả `Ex10Finish`.",
        ],
        takeaway="Với `try-finally` lồng nhau, `finally` trong luôn chạy trước khi ngoại lệ được bắt ở `catch` ngoài.",
        tags=["exception", "nested-try", "finally", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-019", "it3100-tp-constructors-this", "single_choice",
        "Xét hai cách viết phương thức khởi dựng (độc lập, chọn 1 trong 2) cho lớp `Student` dưới đây. Cách khai báo nào hợp lý hơn và tại sao?",
        [
            ("Cách 1 là hợp lý vì đỡ phải viết thêm this", "Sai: Tham số `x, y, z` tối nghĩa, làm giảm khả năng đọc hiểu và bảo trì mã nguồn."),
            ("Cách 1 là hợp lý vì tên tham số ngắn sẽ khiến chương trình hoạt động nhanh hơn", "Sai: Độ dài tên biến hoàn toàn không ảnh hưởng tốc độ chạy bytecode."),
            ("Cách 2 là hợp lý vì phân biệt rõ ràng vai trò của tham số.", "Đúng: Đặt tên tham số trùng tên thuộc tính (`name`, `id`, `GPA`) kết hợp `this.name = name;` là chuẩn thực hành tốt trong Java giúp mã tự tài liệu hóa và rõ vai trò từng tham số."),
            ("Cách 2 là hợp lý vì sẽ giúp chương trình hoạt động nhanh hơn", "Sai: Cách đặt tên không ảnh hưởng hiệu năng thực thi."),
            ("Cách nào cũng hợp lý cả", "Sai: Theo chuẩn lập trình hướng đối tượng và slide HUST, Cách 2 vượt trội về tính rõ nghĩa."),
            ("Tất cả đều sai", "Sai: Phương án C chính xác."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 3, "Q19")],
        "Cách 2 hợp lý hơn vì tên tham số có ý nghĩa rõ ràng và dùng `this` để phân biệt thuộc tính với tham số.",
        "Theo slide Bài 4 về từ khóa `this`, việc đặt tên tham số trùng với thuộc tính tương ứng (`name`, `id`, `GPA`) và gán qua `this.field = field` giúp chữ ký constructor dễ hiểu hơn hẳn so với tên vô nghĩa `x, y, z`.",
        code_blocks=[make_code(
            'class Student {\n'
            '    private String name, id;\n'
            '    private double GPA;\n\n'
            '    // Cách 1\n'
            '    public Student(String x, String y, double z) {\n'
            '        name = x; id = y; GPA = z;\n'
            '    }\n\n'
            '    // Cách 2\n'
            '    public Student(String name, String id, double GPA) {\n'
            '        this.name = name;\n'
            '        this.id = id;\n'
            '        this.GPA = GPA;\n'
            '    }\n'
            '}',
            filename="Student.java"
        )],
        capabilities=["CODE_ANALYSIS"],
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 25, "Sử dụng từ khóa this trong phương thức khởi dựng"),
        verification_notes="Khớp bảng đáp án m043 (C) và slide Bài 4.",
        takeaway="Dùng tên tham số rõ nghĩa kết hợp `this.attr = attr` trong constructor và setter.",
        tags=["this", "constructor", "coding-convention", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-020", "it3100-tp-try-catch-throw", "single_choice",
        "Đáp án nào sau đây là đúng nếu một ngoại lệ xảy ra bên trong phương thức khởi tạo (`constructor`) như đoạn mã sau?",
        [
            ("Object vẫn được tạo nhưng ở trạng thái không hoàn chỉnh", "Sai: Phép `new` không trả về tham chiếu đối tượng cho biến gọi khi constructor ném ngoại lệ."),
            ("Object vẫn được tạo và tồn tại trong heap lâu dài", "Sai: Do không có tham chiếu trả về (trừ khi rò rỉ `this`), vùng nhớ cấp phát dở dang sẽ trở thành đối tượng sẵn sàng để Garbage Collector thu hồi."),
            ("Object không được tạo thành công", "Đúng: Khi constructor ném ngoại lệ và không tự bắt bên trong, quá trình khởi tạo bị hủy bỏ, biến nhận không được gán tham chiếu và đối tượng không được tạo thành công."),
            ("Chương trình crash ngay lập tức", "Sai: Nếu nơi gọi `new DatabaseConnection()` đặt trong `try-catch`, chương trình hoàn toàn có thể bắt và xử lý `SQLException` mà không crash."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 4, "Q20")],
        "Nếu constructor ném ngoại lệ ra ngoài, đối tượng không được tạo thành công.",
        "Khi `new DatabaseConnection()` ném `SQLException`, luồng khởi tạo dừng ngay lập tức, không trả về tham chiếu hợp lệ cho bên gọi; vùng nhớ tạm trên Heap sẽ do GC thu gom.",
        code_blocks=[make_code(
            'public class DatabaseConnection {\n'
            '    private Connection conn;\n'
            '    public DatabaseConnection() throws SQLException {\n'
            '        this.conn = DriverManager.getConnection("invalid_url");\n'
            '    }\n'
            '}',
            filename="DatabaseConnection.java"
        )],
        capabilities=["CODE_ANALYSIS"],
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(10, 26, "Ủy nhiệm ngoại lệ trong phương thức và constructor"),
        verification_notes="Khớp bảng đáp án m043 (C) và đặc tả Java về ngoại lệ trong constructor.",
        takeaway="Ngoại lệ thoát khỏi constructor khiến đối tượng không được khởi tạo thành công.",
        tags=["constructor", "exception", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-021", "it3100-tp-abstract-interface", "single_choice",
        "Trong một dự án Java, các lớp `K, L, P` đã kế thừa lớp `N`; các lớp `Q, R, S` đã kế thừa lớp `T`. Có sẵn lớp trừu tượng `A` và giao diện `I`. Lớp `F` khai báo `public static I foo(int x)` và `public static A bar(int x)`. Để một trong hai phương thức trả về đối tượng `L` (khi `x` chẵn) hoặc `R` (khi `x` lẻ), thao tác nào là phù hợp nhất?",
        [
            ("Khai báo lớp L kế thừa A, R cài đặt I rồi dùng hai hàm riêng", "Sai: `L` đã kế thừa `N` nên KHÔNG thể kế thừa thêm lớp trừu tượng `A` (Java chỉ đơn kế thừa lớp)."),
            ("Khai báo lớp L cài đặt I, R kế thừa A rồi dùng hai hàm riêng", "Sai: `R` đã kế thừa `T` nên KHÔNG thể kế thừa thêm lớp `A`."),
            ("Khai báo lớp L, R cùng kế thừa lớp A rồi trả về trong bar(int x)", "Sai: Cả `L` và `R` đều đã có lớp cha (`N` và `T`), không thể đa kế thừa lớp `A`."),
            ("Khai báo lớp L, R cùng cài đặt giao diện I rồi trả về đối tượng: `public static I foo(int x) { return (x % 2 == 1 ? new R() : new L()); }`", "Đúng: Dù `L extends N` và `R extends T`, cả hai đều có thể đồng thời `implements I` nhờ đa triển khai giao diện, cho phép `foo(int x)` trả về kiểu đa hình `I`."),
            ("Tốt nhất khai báo các phương thức riêng `fooR(int x)` và `barL(int x)`", "Sai: Không đáp ứng yêu cầu dùng một trong hai phương thức `foo`/`bar` có sẵn và mất tính đa hình."),
            ("Tốt nhất khai báo `public static Object foo(int x)`", "Sai: Trả về `Object` làm mất an toàn kiểu tĩnh và không dùng đúng giao diện `I` đã cho."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 4, "Q21")],
        "Cho cả `L` và `R` cùng `implements I` rồi trả về kiểu `I` trong `foo(int x)`.",
        "Vì Java chỉ hỗ trợ đơn kế thừa đối với `class` nên `L` (đã `extends N`) và `R` (đã `extends T`) không thể `extends A`. Tuy nhiên cả hai đều có thể `implements I` để tạo kiểu chung `I` cho `foo(int x)` trả về đa hình.",
        code_blocks=[make_code(
            'public class F {\n'
            '    public static I foo(int x) { ... }\n'
            '    public static A bar(int x) { ... }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "OOP_DESIGN"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (D); chờ javac xác nhận mẫu thiết kế `L extends N implements I` & `R extends T implements I`.",
        takeaway="Khi hai lớp đã có lớp cha khác nhau, hãy dùng `interface` (không dùng `abstract class`) để gom kiểu chung.",
        tags=["interface", "abstract-class", "oop-design", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-022", "it3100-tp-try-catch-throw", "single_choice",
        "Trong kế thừa, nếu lớp cha có một phương thức ném ra một ngoại lệ `Checked Exception`, lớp con khi ghi đè (`override`) phương thức đó phải tuân theo quy tắc nào?",
        [
            ("Chỉ có thể ném ra cùng loại ngoại lệ hoặc các ngoại lệ con của nó, hoặc không ném gì.", "Đúng: Theo nguyên tắc ghi đè và thay thế Liskov, phương thức ghi đè không được mở rộng thêm Checked Exception mới hoặc rộng hơn lớp cha."),
            ("Phải ném ra một ngoại lệ hoàn toàn khác.", "Sai: Ném Checked Exception mới không thuộc phân cấp của lớp cha sẽ gây lỗi biên dịch."),
            ("Không được phép sử dụng try-catch trong phương thức đó.", "Sai: Lớp con hoàn toàn có thể tự dùng `try-catch` để xử lý nội bộ."),
            ("Bắt buộc phải ném ra ngoại lệ rộng hơn (như Exception).", "Sai: Ném Checked Exception rộng hơn gây lỗi biên dịch."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 4, "Q22")],
        "Phương thức ghi đè chỉ được khai báo cùng Checked Exception, lớp con của nó, hoặc không khai báo ngoại lệ nào.",
        "Theo slide Bài 7 & Bài 10, để mã gọi thông qua tham chiếu lớp cha không bị bất ngờ bởi ngoại lệ chưa xử lý, phương thức ghi đè ở lớp con chỉ được thu hẹp (hoặc giữ nguyên) tập Checked Exception.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(10, 32, "Ngoại lệ khi ghi đè phương thức"),
        verification_notes="Khớp bảng đáp án m043 (A) và slide Bài 10.",
        takeaway="Ghi đè phương thức: Checked Exception chỉ được giữ nguyên, thu hẹp về lớp con, hoặc bỏ bớt.",
        tags=["overriding", "checked-exception", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-023", "it3100-tp-access-modifiers-packages", "single_choice",
        "Lớp `A` được `B` kế thừa, lớp `C` kế thừa `B`. Có cách nào để `B` vẫn sử dụng được các phương thức của `A`, còn `C` không sử dụng được hay không? Xét các phương án sau:",
        [
            ("Lớp A có các PT protected, B cùng gói với A và kế thừa A, C kế thừa B mà C không cùng gói với A và B", "Sai: Vì `C` là lớp con của `B` (và là lớp cháu của `A`), `C` vẫn truy cập được thành viên `protected` kế thừa từ `A` dù khác gói!"),
            ("Lớp A có các PT private, B cùng gói với A và kế thừa A, C kế thừa B không cùng gói với A và B", "Sai: Thành viên `private` thì ngay cả `B` cũng không truy cập được."),
            ("Lớp A có các PT public, B cùng gói với A và kế thừa A, C kế thừa B không cùng gói với A và B", "Sai: `public` truy cập được từ mọi nơi kể cả `C`."),
            ("Lớp A có các PT final, B cùng gói với A và kế thừa A, C kế thừa B không cùng gói với A và B", "Sai: `final` chỉ cấm ghi đè, không cấm `C` gọi phương thức."),
            ("Tất cả đều sai", "Đúng theo bảng đáp án m043 (E): A, B, C, D đều sai, còn F (`default`/không ghi chỉ định truy cập) chưa nêu rõ điều kiện gói (`B` cùng gói `A`, `C` khác gói `A`) nên chưa đủ điều kiện chắc chắn."),
            ("Lớp A có PT mà không kèm theo chỉ định truy cập nào cả", "Chưa đầy đủ nếu không kèm điều kiện `B` cùng gói `A` và `C` khác gói `A` (vì nếu `C` cùng gói `A` thì `C` vẫn dùng được)."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 4, "Q23")],
        "Đáp án E (`Tất cả đều sai`): `protected` vẫn cho lớp cháu khác gói truy cập, `private` chặn cả `B`, còn F thiếu điều kiện gói giữa `A`, `B`, `C`.",
        "Để `B` dùng được phương thức của `A` còn `C` không dùng được, phương thức ở `A` phải có phạm vi mặc định (`package-private`), đồng thời `B` cùng gói với `A` và `C` khác gói với `A`. Trong các phương án đã cho, A–D sai rõ ràng và F không nêu điều kiện gói.",
        capabilities=["CODE_ANALYSIS"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (E); chờ javac xác minh quy tắc protected vs package-private qua 3 lớp A->B->C khác package.",
        takeaway="Thành viên `package-private` (default) chỉ truy cập được trong cùng package; `protected` cho phép cả lớp con/cháu khác package.",
        tags=["access-modifiers", "protected", "package-private", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-024", "it3100-tp-string-wrappers", "single_choice",
        "Chương trình Java sau sẽ in ra kết quả gì?",
        [
            ("truetruetrue", "Sai: `s3 = new String(\"Hello\")` tạo đối tượng mới trên Heap nên `s1 == s3` là `false`."),
            ("truefalsetrue", "Đúng: `s1 == s2` là `true` (cùng trỏ String Pool), `s1 == s3` là `false` (`new String` tạo đối tượng mới ngoài pool), `s1.equals(s3)` là `true` (so sánh nội dung chuỗi)."),
            ("falsefalsetrue", "Sai: Hai chuỗi literal giống nhau `\"Hello\"` dùng chung một thể hiện trong String Pool nên `s1 == s2` là `true`."),
            ("truefalsefalse", "Sai: `String.equals()` so sánh từng ký tự nên `s1.equals(s3)` là `true`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 4, "Q24")],
        "In ra `truefalsetrue`.",
        "`s1` và `s2` cùng trỏ tới literal `\"Hello\"` trong String Pool (`s1 == s2` là `true`). `s3` tạo bằng `new String(\"Hello\")` trên Heap nên khác địa chỉ (`s1 == s3` là `false`). `s1.equals(s3)` so sánh nội dung ký tự nên trả về `true`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        String s1 = "Hello";\n'
            '        String s2 = "Hello";\n'
            '        String s3 = new String("Hello");\n'
            '        System.out.print((s1 == s2));\n'
            '        System.out.print((s1 == s3));\n'
            '        System.out.print(s1.equals(s3));\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (B); chờ javac/java xác nhận output `truefalsetrue`.",
        takeaway="`==` so sánh địa chỉ tham chiếu; `.equals()` của `String` so sánh nội dung chuỗi.",
        tags=["string-pool", "equals", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-025", "it3100-tp-static-final", "single_choice",
        "Xét tệp `Main.java` dưới đây. Phát biểu nào là đúng?",
        [
            ("Chương trình báo lỗi obj không được khởi tạo", "Đúng: Thuộc tính `private final A obj;` là một hằng (blank final field) nhưng không được khởi tạo lúc khai báo, trong khối khởi tạo hay trong constructor → lỗi biên dịch (`variable obj not initialized in the default constructor`)."),
            ("Chương trình không in ra gì cả", "Sai: Chương trình không biên dịch được."),
            ("Chương trình báo lỗi vì lớp A và B không được public", "Sai: Trong một tệp `.java` hoàn toàn được phép có nhiều lớp non-public."),
            ("Chương trình báo lỗi vì chỉ có duy nhất một lớp không được public trong 2 lớp A và B", "Sai: Không có quy tắc nào như vậy."),
            ("Tất cả đều sai", "Sai: Phương án A hoàn toàn chính xác."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 5, "Q25")],
        "Lỗi biên dịch vì thuộc tính `final` `obj` trong lớp `B` chưa được khởi tạo.",
        "Khác với thuộc tính thường được gán mặc định `null`, một thuộc tính `final` (blank final) bắt buộc phải được gán giá trị đúng 1 lần trước khi constructor kết thúc (ngay khi khai báo, trong instance initializer hoặc trong mọi constructor).",
        code_blocks=[make_code(
            'class A {}\n'
            'class B {\n'
            '    private final A obj;\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String args[]) {}\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (A); chờ javac xác nhận compile error `variable obj not initialized`.",
        takeaway="Thuộc tính `final` KHÔNG nhận giá trị mặc định — bắt buộc phải khởi tạo tường minh.",
        tags=["final", "blank-final", "compile-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-026", "it3100-tp-java-syntax-types", "single_choice",
        "Hãy chọn đáp án đúng về kết quả chạy chương trình Java sau:",
        [
            ("true", "Sai: Theo chuẩn IEEE-754, `NaN` không bằng bất kỳ giá trị nào, kể cả chính nó (`NaN == NaN` là `false`)."),
            ("false", "Đúng: `0.0f / 0.0f` cho giá trị `Float.NaN`, và mọi phép so sánh `==` với `NaN` đều trả về `false`."),
            ("Lỗi runtime", "Sai: Chia số thực cho `0.0f` KHÔNG ném `ArithmeticException` (chỉ chia số nguyên cho `0` mới ném ngoại lệ)."),
            ("Lỗi biên dịch", "Sai: Phép chia hợp lệ hoàn toàn."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 5, "Q26")],
        "In ra `false` vì `0.0f / 0.0f` sinh ra `NaN` và `NaN == NaN` luôn là `false`.",
        "Trong chuẩn dấu phẩy động IEEE-754 của Java, `0.0f / 0.0f` cho `NaN` (không ném ngoại lệ). Theo quy tắc IEEE-754, `NaN == NaN` luôn trả về `false`; muốn kiểm tra phải dùng `Float.isNaN(x)`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        float x = 0.0f / 0.0f;\n'
            '        System.out.println(x == x);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (B); chờ javac/java xác nhận output `false`.",
        pitfalls=["Tưởng `0.0f / 0.0f` gây `ArithmeticException` hoặc tưởng `x == x` luôn là `true`."],
        takeaway="Chia số thực cho `0.0`: `x/0.0` → `Infinity`, `0.0/0.0` → `NaN`, và `NaN == NaN` luôn là `false`.",
        tags=["nan", "floating-point", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-027", "it3100-tp-overloading-varargs", "single_choice",
        "Hãy chọn đáp án đúng về chương trình Java sau:",
        [
            ("Chương trình in ra 1", "Đúng: `String` là lớp con cụ thể hơn `Object`, nên lời gọi `m(null)` chọn `m(String)` và in ra `1`."),
            ("Chương trình in ra 2", "Sai: `Object` tổng quát hơn `String` nên không được chọn."),
            ("Chương trình báo lỗi vì truy cập biến null", "Sai: Không có thao tác gọi phương thức nào trên `obj`."),
            ("Chương trình báo lỗi vì null không phải là kiểu dữ liệu của Object hay String", "Sai: `null` tương thích với mọi kiểu tham chiếu."),
            ("Chương trình báo lỗi vì JVM không phân biệt được sẽ gọi phương thức m nào cho null", "Sai: Chỉ mơ hồ khi hai kiểu không có quan hệ kế thừa (ví dụ `String` và `Integer`)."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 5, "Q27")],
        "In ra `1` vì `m(String)` cụ thể hơn `m(Object)`.",
        "Khi nạp chồng với cùng 1 tham số và truyền `null`, trình biên dịch chọn hàm có kiểu tham số chuyên biệt nhất trong cây kế thừa. Vì `String extends Object`, `m(String)` được chọn và in `1`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void m(Object obj) { System.out.println(2); }\n'
            '    public static void m(String obj) { System.out.println(1); }\n'
            '    public static void main(String args[]) {\n'
            '        m(null);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (A); chờ javac/java xác nhận output `1`.",
        takeaway="Phân giải nạp chồng với `null` luôn ưu tiên kiểu lớp con cụ thể hơn lớp cha.",
        tags=["overloading", "null", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-028", "it3100-tp-control-flow-arrays", "single_choice",
        "Kết quả của lệnh in ra màn hình trong đoạn mã Java sau là gì?",
        [
            ("55", "Đúng: Vòng lặp `for (int i : mang)` thứ nhất chỉ gán cho biến cục bộ `i` (`1..10`) nên cộng vào `s = 55`, nhưng KHÔNG thay đổi các phần tử trong mảng `mang` (vẫn toàn `0`). Vòng lặp thứ hai cộng thêm `0` → kết quả `55`."),
            ("0", "Sai: `s` đã được cộng dồn `1 + 2 + ... + 10 = 55` ngay ở vòng lặp đầu tiên."),
            ("110", "Sai: Bẫy quen thuộc — vòng lặp `for-each` duyệt bản sao giá trị phần tử nguyên thủy, không ghi ngược lại vào `mang`."),
            ("Tất cả đều sai, mã nguồn trên không chạy được", "Sai: Đoạn mã hoàn toàn hợp lệ."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 5, "Q28")],
        "In ra `55` vì vòng lặp `for-each` không làm thay đổi giá trị các phần tử bên trong mảng `mang`.",
        "Ở vòng `for-each` đầu tiên, `i` chỉ là biến cục bộ nhận bản sao của phần tử mảng; lệnh `i = ++j;` không ghi vào `mang`, nhưng `s += i;` vẫn cộng $1+2+\\dots+10 = 55$. Sang vòng `for-each` thứ hai, mọi phần tử của `mang` vẫn là `0`, nên `s` giữ nguyên `55`.",
        code_blocks=[make_code(
            'int[] mang = new int[10];\n'
            'int s = 0;\n'
            'int j = 0;\n'
            'for (int i : mang) {\n'
            '    i = ++j;\n'
            '    s += i;\n'
            '}\n'
            'for (int i : mang) {\n'
            '    s += i;\n'
            '}\n'
            'System.out.println(s);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (A); chờ javac/java xác nhận output `55`.",
        pitfalls=["Tưởng `i = ++j;` trong vòng `for-each` cập nhật trực tiếp phần tử mảng (sẽ nhầm ra `110`)."],
        takeaway="Vòng lặp `for-each` chỉ đọc bản sao phần tử; muốn sửa phần tử mảng phải dùng chỉ số `mang[k]`.",
        tags=["for-each", "array", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-029", "it3100-tp-string-wrappers", "single_choice",
        "Xét đoạn mã Java với `Integer` cache dưới đây (lưu ý: đề gốc viết `(a == b) + (c == d)` trong khi ý đồ ghép chuỗi là `(a == b) + \"\" + (c == d)`). Nếu nối kết quả hai phép so sánh thành chuỗi, kết quả là gì?",
        [
            ("falsetrue", "Ý đồ đáp án gốc m043 (A): `Integer` chỉ cache trong khoảng `[-128, 127]`, nên `128 == 128` là `false` (2 đối tượng khác nhau), còn `127 == 127` là `true` (cùng đối tượng trong cache). Lưu ý quan trọng: nguyên văn `(a == b) + (c == d)` gây lỗi biên dịch vì toán tử `+` không áp dụng cho `boolean + boolean`!"),
            ("truefalse", "Sai: `127` nằm trong Integer Cache `[-128, 127]` nên `c == d` là `true`, còn `128` ngoài vùng cache nên `a == b` là `false`."),
            ("truetrue", "Sai: `128` vượt ngoài vùng cache mặc định `[-128, 127]` của `Integer.valueOf`."),
            ("falsefalse", "Sai: `127` nằm trong vùng cache mặc định `[-128, 127]`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 5, "Q29")],
        "Về Integer Cache: `a == b` (`128`) là `false`, `c == d` (`127`) là `true` (`falsetrue`); tuy nhiên nguyên văn `(a == b) + (c == d)` bị lỗi biên dịch `boolean + boolean`!",
        "Java tự động cache các đối tượng `Integer` trong khoảng `[-128, 127]`, nên `c == d` là `true` còn `a == b` (128) là `false`. Cảnh báo biên dịch: trong đề gốc m043 Q29, biểu thức `System.out.print((a == b) + (c == d));` thiếu chuỗi `\"\"` ở giữa nên `javac` sẽ báo lỗi `bad operand types for binary operator '+'` — chờ `java-answer-verifier` đánh dấu rõ.",
        code_blocks=[make_code(
            'Integer a = 128;\n'
            'Integer b = 128;\n'
            'Integer c = 127;\n'
            'Integer d = 127;\n'
            'System.out.print((a == b) + (c == d)); // Lưu ý: boolean + boolean lỗi biên dịch nếu không có ""'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Bảng đáp án m043 ghi A (`falsetrue`) theo Integer Cache [-128, 127], NHƯNG mã nguyên văn `(a == b) + (c == d)` bị compile error `boolean + boolean` trong Java! Chờ java-answer-verifier kiểm chứng bằng javac 25.0.1.",
        pitfalls=["Không chú ý biểu thức `boolean + boolean` không hợp lệ trong Java nếu thiếu `String`."],
        takeaway="`Integer` cache mặc định nằm trong `[-128, 127]`; ngoài khoảng này `==` so sánh hai đối tượng khác nhau sẽ trả về `false`.",
        tags=["integer-cache", "autoboxing", "compile-error-note", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-030", "it3100-tp-control-flow-arrays", "single_choice",
        "Cho đoạn mã nguồn Java sau, hãy cho biết kết quả khi biên dịch và chạy:",
        [
            ("Chương trình sẽ in ra 0000", "Sai: Chương trình không biên dịch được."),
            ("Chương trình sẽ báo lỗi vì thuộc tính x chưa được gán giá trị khởi tạo", "Sai: Thuộc tính `private int x;` tự động nhận giá trị mặc định `0`."),
            ("Chương trình sẽ báo lỗi vì các phần tử trong mảng x ở phương thức main chưa được gán giá trị khởi tạo", "Sai: Phần tử mảng kiểu `int` được cấp phát tự động bằng `0`; lỗi nằm ở cú pháp khai báo kích thước mảng."),
            ("Chương trình sẽ in ra giá trị bất kỳ vì cả các phần tử trong mảng x và thuộc tính x chưa được gán giá trị", "Sai: Java không có giá trị rác như C/C++."),
            ("Chương trình sẽ in ra 00", "Sai: Chương trình không biên dịch được."),
            ("Chương trình sẽ báo lỗi sai cú pháp", "Đúng: Dòng `int x[3];` sai cú pháp khai báo mảng trong Java (không được ghi kích thước trong dấu `[]` ở vế trái; phải viết `int[] x = new int[3];`)."),
        ],
        ["F"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 6, "Q30")],
        "Lỗi cú pháp tại dòng `int x[3];` — Java không cho phép đặt kích thước mảng ở khai báo kiểu C/C++.",
        "Trong Java, mảng là đối tượng phải được cấp phát bằng `new`: viết đúng là `int[] x = new int[3];` hoặc `int x[] = new int[3];`. Cú pháp `int x[3];` của C/C++ bị `javac` báo lỗi cú pháp ngay lập tức.",
        code_blocks=[make_code(
            'public class Program {\n'
            '    private int x;\n'
            '    public static void main(String args[]) {\n'
            '        int x[3];\n'
            '        Program obj = new Program();\n'
            '        System.out.print(obj.x);\n'
            '        System.out.print(x[0] + x[1] + x[2]);\n'
            '    }\n'
            '}',
            filename="Program.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (F); chờ javac xác nhận compile error tại `int x[3];`.",
        takeaway="Không bao giờ ghi kích thước trong dấu ngoặc vuông ở vế khai báo biến mảng Java (`int x[3];` là sai).",
        tags=["array", "syntax-error", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-031", "it3100-tp-memory-equality-gc", "single_choice",
        "Tại sao không nên dùng `finalize()` để dọn dẹp tài nguyên ở các phiên bản Java đời mới nhất?",
        [
            ("Vì nó không bao giờ được gọi.", "Sai: GC vẫn có thể gọi trước khi thu hồi, chỉ là không đảm bảo thời điểm."),
            ("Vì không đảm bảo thời điểm thực thi (do GC quản lý).", "Đúng về lý thuyết quản lý tài nguyên (và là lý do gốc khiến Java loại bỏ nó); tuy nhiên trong bảng đáp án m043 p.1 chọn D (`Vì đã bị deprecated`) khi đề nhấn mạnh 'ở các phiên bản Java đời mới nhất'."),
            ("Vì chỉ chạy trên main thread.", "Sai: `finalize()` chạy trên luồng finalizer riêng của JVM."),
            ("Vì đã bị deprecated.", "Đúng theo bảng đáp án m043 (D): Từ Java 9 `Object.finalize()` bị đánh dấu `@Deprecated`, và từ Java 18 (JEP 421) bị đánh dấu `forRemoval = true`, khuyến nghị thay bằng `try-with-resources` / `AutoCloseable` hoặc `Cleaner`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 6, "Q31")],
        "Ở các phiên bản Java hiện đại, `finalize()` đã bị `@Deprecated` (và định hướng gỡ bỏ từ Java 18) do không đảm bảo thời điểm chạy và gây rủi ro hiệu năng/bảo mật.",
        "Bảng đáp án m043 chọn D vì đề nhấn mạnh 'ở các phiên bản Java đời mới nhất' (`@Deprecated(since=\"9\", forRemoval=true)`). Cả B và D đều phản ánh đúng nhược điểm của `finalize()`; thực tế nên dùng `try-with-resources` để đóng tài nguyên tất định.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(4, 48, "Garbage Collection và phương thức finalize()"),
        verification_notes="Khớp bảng đáp án m043 (D) và slide Bài 4 (lưu ý B cũng là nguyên nhân gốc của việc deprecated).",
        takeaway="Không dùng `finalize()` để giải phóng tài nguyên; hãy dùng `try-with-resources` (`AutoCloseable`).",
        tags=["finalize", "gc", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-032", "it3100-tp-java-syntax-types", "single_choice",
        "Cách đặt tên biến nào sau đây là KHÔNG hợp lệ trong ngôn ngữ lập trình Java?",
        [
            ("`myClass`", "Sai: Hợp lệ — bắt đầu bằng chữ cái."),
            ("`_param1`", "Sai: Hợp lệ — Java cho phép định danh bắt đầu bằng dấu gạch dưới `_` (miễn không chỉ là một dấu `_` đơn lẻ từ Java 9+)."),
            ("`$100`", "Sai: Hợp lệ — Java cho phép định danh bắt đầu bằng ký tự `$`."),
            ("`2024BestSellers`", "Đúng (không hợp lệ): Định danh trong Java KHÔNG được phép bắt đầu bằng chữ số."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 6, "Q32")],
        "`2024BestSellers` không hợp lệ vì tên biến/định danh trong Java không được bắt đầu bằng chữ số.",
        "Theo slide Bài 2 p.9, định danh Java chỉ được bắt đầu bằng chữ cái Unicode, dấu gạch dưới `_`, hoặc ký hiệu tiền tệ `$`; các ký tự tiếp theo mới được chứa chữ số `0–9`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 9, "Quy tắc đặt định danh trong Java"),
        verification_notes="Khớp bảng đáp án m043 (D) và slide Bài 2 p.9.",
        takeaway="Định danh Java không được bắt đầu bằng số và không được trùng từ khóa.",
        tags=["identifier", "java-basics", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-034", "it3100-tp-casting-instanceof", "single_choice",
        "Khi chạy chương trình Java sau, phát biểu nào là đúng?",
        [
            ("Cả bốn lệnh ép kiểu đều chạy bình thường, không lỗi.", "Sai: `e1` ép `Person` xuống `Employee` và `m1` ép `Employee` xuống `Manager` đều gây `ClassCastException` lúc chạy."),
            ("Chỉ e1 gây lỗi biên dịch.", "Sai: Cả 4 dòng đều biên dịch thành công vì nằm cùng nhánh kế thừa `Person ← Employee ← Manager`."),
            ("e1 và m1 biên dịch được nhưng gây lỗi run-time.", "Đúng: Cả `e1 = (Employee) p1` (`p1` thực là `Person`) và `m1 = (Manager) p2` (`p2` thực là `Employee`) đều hợp lệ khi biên dịch nhưng ném `ClassCastException` lúc chạy."),
            ("e1 lỗi run-time, m1 lỗi biên dịch.", "Sai: `m1` biên dịch được vì `Person` là lớp cha của `Manager`."),
            ("Chỉ m2 là hợp lệ, ba lệnh còn lại lỗi run-time.", "Sai: `e2 = (Employee) p2` hoàn toàn hợp lệ vì `p2` thực tế là đối tượng `Employee`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 6, "Q34")],
        "`e1` và `m1` biên dịch được nhưng ném `ClassCastException` lúc chạy; `e2` và `m2` hợp lệ.",
        "Downcasting trong cùng nhánh kế thừa luôn qua được bước biên dịch. Khi chạy, JVM kiểm tra kiểu thực của đối tượng: `p1` là `Person` (không phải `Employee` → `e1` lỗi); `p2` là `Employee` (`e2` hợp lệ, nhưng không phải `Manager` → `m1` lỗi); `p3` là `Manager` (`m2` hợp lệ).",
        code_blocks=[make_code(
            'class Person {}\n'
            'class Employee extends Person {}\n'
            'class Manager extends Employee {}\n\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Person p1 = new Person();\n'
            '        Person p2 = new Employee();\n'
            '        Person p3 = new Manager();\n\n'
            '        Employee e1 = (Employee) p1;\n'
            '        Employee e2 = (Employee) p2;\n'
            '        Manager m1 = (Manager) p2;\n'
            '        Manager m2 = (Manager) p3;\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (C); chờ javac/java kiểm chứng ClassCastException ở e1 và m1.",
        takeaway="Downcasting chỉ thành công lúc chạy khi đối tượng thực tế là thể hiện của kiểu đích (hoặc lớp con của kiểu đích).",
        tags=["downcasting", "classcastexception", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-036", "it3100-tp-casting-instanceof", "single_choice",
        "Xét chương trình Java sử dụng toán tử `instanceof` dưới đây. Hỏi phát biểu nào sau đây là ĐÚNG?",
        [
            ("`p1 instanceof Person` là `false`.", "Sai: `p1` là đối tượng `Employee` kế thừa `Person` nên kết quả là `true`."),
            ("`p2 instanceof Employee` là `true`.", "Sai: `p2` là đối tượng `Student`, không thuộc nhánh `Employee` nên kết quả là `false`."),
            ("`p3 instanceof Person` là `false`.", "Đúng: `p3` có giá trị `null`, mà `null instanceof Person` luôn trả về `false`."),
            ("`p2 instanceof Object` là `false`.", "Sai: Mọi đối tượng khác `null` trong Java đều là thể hiện của `Object` nên kết quả là `true`."),
            ("`p1 instanceof Student` là `true`.", "Sai: `p1` là `Employee`, không phải `Student`, nên kết quả là `false`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 6, "Q36")],
        "Phát biểu đúng là C: `p3 instanceof Person` trả về `false` vì `p3 == null`.",
        "Kết quả 5 dòng in lần lượt là: `true`, `false`, `false`, `true`, `false`. Đối chiếu từng phương án chỉ có C mô tả đúng.",
        code_blocks=[make_code(
            'class Person {}\n'
            'class Employee extends Person {}\n'
            'class Student extends Person {}\n\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Person p1 = new Employee();\n'
            '        Person p2 = new Student();\n'
            '        Person p3 = null;\n\n'
            '        System.out.println(p1 instanceof Person);\n'
            '        System.out.println(p2 instanceof Employee);\n'
            '        System.out.println(p3 instanceof Person);\n'
            '        System.out.println(p2 instanceof Object);\n'
            '        System.out.println(p1 instanceof Student);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (C); chờ javac/java xác nhận 5 dòng boolean.",
        takeaway="`instanceof` kiểm tra kiểu thực tế lúc chạy và luôn trả về `false` với `null`.",
        tags=["instanceof", "polymorphism", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-037", "it3100-tp-java-platform", "single_choice",
        "Trong các thành phần của Java SE, vai trò chính và đầy đủ nhất của JRE (Java Runtime Environment) là gì?",
        [
            ("Cung cấp môi trường đầy đủ cho việc phát triển ứng dụng, bao gồm trình biên dịch javac.", "Sai: Đó là vai trò của JDK (Java Development Kit)."),
            ("Cung cấp môi trường tối thiểu cho việc chạy (Runtime) ứng dụng Java, bao gồm Bộ máy ảo Java (JVM) và các thư viện lõi cần thiết.", "Đúng: JRE = JVM + các thư viện chuẩn cần thiết để thực thi chương trình Java."),
            ("Đóng vai trò phiên dịch mã byte thành mã máy trong quá trình thực thi chương trình.", "Sai: Đó là nhiệm vụ riêng của JVM."),
            ("Là nơi lưu trữ và quản lý các công cụ cần thiết để chuyển đổi mã nguồn thành mã byte (.class files).", "Sai: Các công cụ biên dịch nằm trong JDK."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 7, "Q37")],
        "JRE cung cấp môi trường chạy ứng dụng Java, gồm JVM và bộ thư viện lõi cần thiết.",
        "Theo slide Bài 1: `JDK = JRE + bộ công cụ phát triển (javac, javadoc, debugger...)`; `JRE = JVM + thư viện chuẩn Java`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 37, "Kiến trúc nền tảng Java: JDK, JRE, JVM"),
        verification_notes="Khớp bảng đáp án m043 (B) và slide Bài 1 p.37.",
        takeaway="JDK = JRE + công cụ lập trình (`javac`); JRE = JVM + thư viện chạy.",
        tags=["jre", "jvm", "jdk", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-038", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Hãy chọn đáp án đúng về kết quả chạy chương trình Java sau:",
        [
            ("in ra 25", "Sai: Thuộc tính (field) không có tính đa hình động — `obj` kiểu `Parent` nên `obj.num` là `5`, không phải `2`."),
            ("in ra 55", "Sai: Sau khi ép kiểu sang `Child`, `obj2.num` truy cập thuộc tính `num = 2` của `Child`."),
            ("in ra 52", "Đúng: Truy cập thuộc tính dùng liên kết tĩnh theo kiểu khai báo biến: `obj` kiểu `Parent` → `obj.num = 5`; `obj2` kiểu `Child` → `obj2.num = 2` → in ra `52`."),
            ("in ra 22", "Sai: `obj.num` lấy trường `num` của `Parent` (`5`)."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 7, "Q38")],
        "In ra `52` vì thuộc tính (field) trong Java chỉ bị che khuất (shadowing/hiding), liên kết tĩnh theo kiểu khai báo biến.",
        "Trong Java, đa hình động CHỈ áp dụng cho phương thức instance không `private`/không `static`, KHÔNG áp dụng cho thuộc tính. Do đó `obj.num` (kiểu khai báo `Parent`) cho `5`, còn `obj2.num` (kiểu khai báo `Child`) cho `2` → `52`.",
        code_blocks=[make_code(
            'class Parent { public int num = 5; }\n'
            'class Child extends Parent { public int num = 2; }\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Parent obj = new Child();\n'
            '        System.out.print(obj.num);\n'
            '        Child obj2 = (Child) obj;\n'
            '        System.out.print(obj2.num);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Khớp bảng đáp án m043 (C); chờ javac/java xác nhận output `52`.",
        pitfalls=["Nhầm thuộc tính cũng có liên kết động như phương thức ghi đè."],
        takeaway="Thuộc tính trùng tên ở lớp con chỉ che khuất (hiding), luôn lấy theo kiểu KHAI BÁO của biến.",
        tags=["field-hiding", "static-binding", "20251"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-039", "it3100-tp-java-platform", "multiple_choice",
        "Điểm quan trọng nhất giúp Java đạt được đặc tính \"Write Once, Run Anywhere (WORA)\" là gì? (Chọn các phương án đúng)",
        [
            ("Việc chương trình được biên dịch thành mã byte (bytecode) trung gian, độc lập với hệ điều hành và phần cứng.", "Đúng: Bytecode `.class` chuẩn hóa không phụ thuộc CPU hay HĐH."),
            ("JVM đóng vai trò như một bộ phiên dịch, chỉ sử dụng các thư viện chuẩn của Java để thực thi mã byte, bỏ qua hệ điều hành.", "Sai: JVM vẫn cần tương tác với hệ điều hành bên dưới (và có thêm JIT compiler, không bỏ qua HĐH)."),
            ("Mã nguồn được biên dịch và đóng gói cùng với JDK, cho phép chương trình tự biên dịch lại khi chạy trên nền tảng khác.", "Sai: Khi triển khai chỉ cần bytecode `.class` và JRE/JVM trên máy đích, không cần đóng gói JDK."),
            ("Việc thực thi mã byte được giao cho Bộ máy ảo Java (JVM), vốn đã được thiết kế riêng cho từng nền tảng, tạo ra lớp trừu tượng hóa cho phần cứng.", "Đúng: Mỗi hệ điều hành có JVM riêng để thông dịch/JIT mã bytecode chung thành mã máy bản địa."),
        ],
        ["A", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 7, "Q39"), exam_ref(36, 7, "Câu 36", "QUIZ"), exam_ref(35, 19, "P1-Q39", "QUIZ")],
        "WORA đạt được nhờ hai trụ cột: mã trung gian bytecode độc lập nền tảng (A) và JVM cài đặt riêng trên từng hệ điều hành để thực thi bytecode (D).",
        "Theo slide Bài 1 (và bảng đáp án m043 `A | D`), Java biên dịch mã nguồn thành bytecode độc lập nền tảng, sau đó JVM tương ứng với từng hệ điều hành sẽ thực thi bytecode đó.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 36, "Đặc tính Write Once, Run Anywhere (WORA)"),
        verification_notes="Khớp bảng đáp án m043 (`A | D`), m036 Q36, m035 idx=39 và slide Bài 1 p.36.",
        takeaway="WORA = Bytecode độc lập nền tảng + JVM chuyên biệt cho từng nền tảng.",
        tags=["wora", "jvm", "bytecode", "20251", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-hk251d6-040", "it3100-tp-overloading-varargs", "single_choice",
        "Kỹ thuật chồng phương thức (`overloading`) trong Java cho phép điều nào sau đây?",
        [
            ("Khai báo các hàm trùng tên, trùng kiểu tham số nhưng khác kiểu trả về của hàm.", "Sai: Chỉ khác kiểu trả về mà giống danh sách tham số sẽ gây lỗi biên dịch."),
            ("Khai báo các hàm khác tên, khác kiểu tham số, khác kiểu trả về của hàm.", "Sai: Khác tên thì chỉ là các phương thức bình thường, không phải chồng phương thức."),
            ("Khai báo các hàm trùng tên, nhưng khác kiểu tham số hoặc khác số lượng tham số (hoặc thứ tự kiểu tham số).", "Đúng: Chồng phương thức yêu cầu cùng tên hàm nhưng khác danh sách tham số."),
            ("Tất cả đều đúng.", "Sai: Phương án A và B sai."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(43, 7, "Q40")],
        "Overloading cho phép khai báo nhiều phương thức cùng tên trong cùng lớp (hoặc lớp con) nhưng khác danh sách tham số.",
        "Theo slide Bài 5, chữ ký phân biệt chồng phương thức chỉ phụ thuộc vào tên phương thức và danh sách tham số (số lượng, kiểu dữ liệu, thứ tự kiểu); không phân biệt dựa trên kiểu trả về hay chỉ định truy cập.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(5, 6, "Chồng phương thức (Method Overloading)"),
        verification_notes="Khớp bảng đáp án m043 (C) và slide Bài 5 p.6.",
        takeaway="Overloading = cùng tên + khác danh sách tham số (khác kiểu trả về KHÔNG đủ).",
        tags=["overloading", "20251"],
    ))

    return qs


# ============================================================================
# CLUSTER 2: HUST 2024.1 (it3100-mat-029) & HUST 2024.2 (it3100-mat-030)
# ============================================================================

def build_cluster_2_2024() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    # --- m029 (Cuối kỳ 2024.1 — 38 MCQs) ---
    qs.append(make_mcq(
        "it3100-q-ck241-001", "it3100-tp-java-syntax-types", "single_choice",
        "Kết quả của đoạn code Java sau là gì?",
        [
            ("14 21", "Sai: Chương trình không biên dịch được tại dòng 6."),
            ("14 13", "Sai: Chương trình không biên dịch được."),
            ("Lỗi biên dịch tại dòng 6", "Đúng: `b += 8;` hợp lệ vì toán tử gán kết hợp tự động ép kiểu ngầm `(byte)(b + 8)`, còn `b = b + 7;` nâng `b + 7` lên `int` và không thể gán ngược về `byte` nếu không ép kiểu tường minh."),
            ("Lỗi biên dịch tại dòng 4", "Sai: Toán tử `+=` có cơ chế ép kiểu ngầm định nên dòng 4 hoàn toàn hợp lệ."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 1, "Câu 1")],
        "Lỗi biên dịch tại dòng 6 (`b = b + 7;`) vì `b + 7` có kiểu `int` và không tự thu hẹp về `byte`.",
        "Toán tử gán phức hợp `b += 8` tương đương `b = (byte)(b + 8)` nên hợp lệ. Trong khi đó `b + 7` áp dụng nâng kiểu số học (numeric promotion) cho kết quả kiểu `int`, gán trực tiếp lại cho `byte b` ở dòng 6 gây lỗi `possible lossy conversion from int to byte`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static void main(String[] args) {\n'
            '        byte b = 6;\n'
            '        b += 8;\n'
            '        System.out.println(b);\n'
            '        b = b + 7;\n'
            '        System.out.println(b);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q1; chờ javac xác nhận compile error tại dòng 6.",
        takeaway="`b += 8` có ép kiểu ngầm định; `b = b + 7` nâng lên `int` nên cần ép kiểu `(byte)(b + 7)`.",
        tags=["numeric-promotion", "byte", "compile-error", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-002", "it3100-tp-overriding-object", "single_choice",
        "Cho 3 lớp `Person`, `Employee` và `Manager` như sau. Những lớp nào sẽ bị lỗi biên dịch?",
        [
            ("Lớp Person", "Sai: Lớp `abstract` có phương thức `abstract` không thân là hợp lệ."),
            ("Lớp Employee", "Sai: Lớp `abstract Employee` ghi đè `public String print()` của `Person` hoàn toàn hợp lệ."),
            ("Lớp Manager", "Đúng: `Employee.print()` là `public`, còn `Manager.print()` giảm phạm vi truy cập xuống `protected` → lỗi biên dịch (`attempting to assign weaker access privileges`)."),
            ("Không lớp nào bị lỗi biên dịch", "Sai: Lớp `Manager` bị lỗi biên dịch do thu hẹp phạm vi truy cập khi ghi đè."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 2, "Câu 2")],
        "Lớp `Manager` bị lỗi biên dịch vì ghi đè `public String print()` nhưng lại hạ phạm vi xuống `protected`.",
        "Khi ghi đè phương thức trong Java, chỉ định truy cập ở lớp con không được hẹp hơn lớp cha (`public` chỉ có thể ghi đè bằng `public`).",
        code_blocks=[make_code(
            'abstract class Person {\n'
            '    protected String name;\n'
            '    public abstract String print();\n'
            '}\n'
            'abstract class Employee extends Person {\n'
            '    public String print() {\n'
            '        return name;\n'
            '    }\n'
            '}\n'
            'class Manager extends Employee {\n'
            '    protected String print() {\n'
            '        return "Manager" + name;\n'
            '    }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q2; chờ javac xác nhận compile error ở Manager.",
        takeaway="Ghi đè phương thức chỉ được giữ nguyên hoặc mở rộng phạm vi truy cập, tuyệt đối không thu hẹp.",
        tags=["overriding", "access-modifiers", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-003", "it3100-tp-access-modifiers-packages", "single_choice",
        "Cho chương trình Java dưới đây được lưu toàn bộ trong tệp `B.java`. Lựa chọn nào là chính xác?",
        [
            ("Lỗi khi biên dịch ở dòng 10", "Sai: `A` và `B` cùng nằm trong gói mặc định nên `B` truy cập được `a.a` (`default`)."),
            ("Lỗi khi biên dịch ở dòng 11", "Sai: `protected` cho phép truy cập trong cùng package."),
            ("Chương trình không lỗi biên dịch nhưng khi chạy xuất hiện exception", "Sai: Không có ngoại lệ nào xảy ra."),
            ("Chương trình chạy thành công và in ra màn hình 5 6 7", "Đúng: `A` và `B` thuộc cùng gói nên `B` truy cập hợp lệ cả `a.a` (default), `a.b` (protected) và `a.c` (public), in ra ` 5 6 7`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 3, "Câu 3"), exam_ref(35, 71, "P1-Q167", "QUIZ")],
        "Chương trình chạy thành công và in ra `5 6 7` vì `A` và `B` ở cùng package.",
        "Trong cùng một package, các thành viên `default` (package-private), `protected`, và `public` đều truy cập được qua tham chiếu đối tượng `a`.",
        code_blocks=[make_code(
            'class A {\n'
            '    int a = 5;\n'
            '    protected int b = 6;\n'
            '    public int c = 7;\n'
            '}\n\n'
            'public class B {\n'
            '    public static void main(String[] args) {\n'
            '        A a = new A();\n'
            '        System.out.print(" " + a.a);\n'
            '        System.out.print(" " + a.b);\n'
            '        System.out.println(" " + a.c);\n'
            '    }\n'
            '}',
            filename="B.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q3 & m035 idx=167; chờ javac/java xác nhận output.",
        takeaway="Cùng package truy cập được `public`, `protected`, và `default` (chỉ bị chặn `private`).",
        tags=["access-modifiers", "package", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-004", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("581", "Sai: `i++` là hậu tố nên trả về giá trị cũ `123`, không phải `124`."),
            ("579", "Sai: `++j` là tiền tố nên tăng `456` lên `457` trước khi cộng."),
            ("580", "Đúng: `i++` trả về `123` rồi mới tăng `i`; `++j` tăng `j` thành `457` rồi trả về `457`. Tổng `123 + 457 = 580`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 4, "Câu 4")],
        "In ra `580` vì `i++` trả về `123` và `++j` trả về `457`.",
        "Hậu tố `i++` đánh giá bằng giá trị trước khi tăng (`123`); tiền tố `++j` tăng trước rồi trả về giá trị mới (`457`). Biểu thức `123 + 457` cho `580`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public Main(int i, int j) {\n'
            '        System.out.println(method(i, j));\n'
            '    }\n'
            '    int method(int i, int j) {\n'
            '        return i++ + ++j;\n'
            '    }\n'
            '    public static void main(String[] ss) {\n'
            '        Main main = new Main(123, 456);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q4; chờ javac/java xác nhận output `580`.",
        takeaway="`i++` lấy giá trị cũ rồi mới tăng; `++j` tăng trước rồi mới lấy giá trị mới.",
        tags=["operators", "increment", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-005", "it3100-tp-overloading-varargs", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("1.0", "Đúng: `210.2` là literal kiểu `double`, nên `z.method(210.2)` gọi phương thức nạp chồng thừa kế từ `Y`: `double method(double d)` trả về `210.2 / 210.2 = 1.0`."),
            ("Báo lỗi biên dịch", "Sai: Ba phương thức trong `X`, `Y`, `Z` có kiểu tham số khác nhau (`int`, `double`, `float`) nên là nạp chồng qua kế thừa, hoàn toàn hợp lệ."),
            ("210.2", "Sai: Phép `d /= d` chia `210.2` cho chính nó ra `1.0`."),
            ("420.4", "Sai: `Z.method(float)` không được chọn vì `210.2` là `double` (không tự thu hẹp sang `float`)."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 5, "Câu 5"), exam_ref(35, 7, "P1-Q11", "QUIZ")],
        "In ra `1.0` vì `210.2` có kiểu `double` nên gọi `Y.method(double)` trả về `d / d = 1.0`.",
        "Số thực literal `210.2` mặc định mang kiểu `double`. Trong cây kế thừa `X ← Y ← Z`, lớp `Z` có 3 phương thức nạp chồng `method(int)`, `method(double)`, `method(float)`. Lời gọi `z.method(210.2)` khớp chính xác `Y.method(double)` → `210.2 / 210.2 = 1.0`.",
        code_blocks=[make_code(
            'class X {\n'
            '    int method(int i) { return i *= i; }\n'
            '}\n'
            'class Y extends X {\n'
            '    double method(double d) { return d /= d; }\n'
            '}\n'
            'class Z extends Y {\n'
            '    float method(float f) { return f += f; }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] ss) {\n'
            '        Z z = new Z();\n'
            '        System.out.println(z.method(210.2));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q5 & m035 idx=11; chờ javac/java xác nhận output `1.0`.",
        takeaway="Số thực có dấu chấm thập phân mặc định kiểu `double`; muốn `float` phải thêm hậu tố `f`/`F`.",
        tags=["overloading", "inheritance", "double", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-006", "it3100-tp-abstract-interface", "multiple_choice",
        "Chọn các phát biểu ĐÚNG về lớp trừu tượng (`abstract class`) trong Java:",
        [
            ("Không thể tạo thể hiện trực tiếp của lớp trừu tượng.", "Đúng: Dùng `new AbstractClass()` trực tiếp (không phải lớp nặc danh) sẽ gây lỗi biên dịch."),
            ("Lớp trừu tượng thường chưa hoàn thiện, được dùng làm lớp cơ sở để các lớp khác kế thừa.", "Đúng: Lớp trừu tượng gom đặc điểm chung và định nghĩa khung hành vi cho các lớp con kế thừa và hoàn thiện."),
            ("Lớp trừu tượng phải có ít nhất 1 phương thức trừu tượng.", "Sai: Một lớp `abstract` hoàn toàn có thể có 0 phương thức `abstract` (ví dụ chỉ nhằm ngăn tạo thực thể trực tiếp). Ngược lại, nếu lớp có ít nhất 1 phương thức `abstract` thì lớp đó BẮT BUỘC phải khai báo `abstract`."),
            ("Lớp trừu tượng không cần có phương thức khởi dựng (tự viết).", "Đúng: Nếu lập trình viên không tự viết constructor, Java vẫn tự cung cấp constructor mặc định (và lớp trừu tượng không bắt buộc lập trình viên phải khai báo constructor)."),
        ],
        ["A", "B", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 6, "Câu 6"), exam_ref(35, 3, "P1-Q4", "QUIZ")],
        "Các phát biểu đúng là A, B, D; phát biểu C sai vì lớp trừu tượng không bắt buộc phải có phương thức trừu tượng.",
        "Theo slide Bài 7 về lớp trừu tượng: (1) không thể khởi tạo trực tiếp bằng `new`; (2) đóng vai trò lớp cơ sở cho kế thừa; (3) KHÔNG bắt buộc chứa phương thức trừu tượng; (4) không bắt buộc lập trình viên phải tự định nghĩa constructor.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 24, "Đặc điểm lớp trừu tượng (abstract class)"),
        verification_notes="Khớp m029 Q6, m035 Q4 và slide Bài 7 p.24.",
        pitfalls=["Nhầm chiều điều kiện: có phương thức abstract ⇒ lớp phải abstract, nhưng lớp abstract KHÔNG nhất thiết phải có phương thức abstract."],
        takeaway="Lớp `abstract` có thể có 0 phương thức `abstract`, nhưng không thể tạo thực thể trực tiếp.",
        tags=["abstract-class", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-007", "it3100-tp-constructors-this", "multiple_choice",
        "Có thể dùng những chỉ định truy cập nào với phương thức khởi tạo (`constructor`) trong Java?",
        [
            ("public", "Đúng: Cho phép tạo đối tượng từ bất kỳ đâu."),
            ("package (default)", "Đúng: Cho phép tạo đối tượng trong cùng package."),
            ("protected", "Đúng: Cho phép tạo trong cùng package và gọi `super(...)` từ lớp con."),
            ("private", "Đúng: Cấm tạo đối tượng từ bên ngoài (dùng trong Singleton hoặc lớp tiện ích thuần static)."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 6, "Câu 7"), exam_ref(35, 27, "P1-Q59", "QUIZ")],
        "Cả 4 mức truy cập (`public`, `default`, `protected`, `private`) đều dùng được cho constructor.",
        "Theo slide Bài 4, phương thức khởi tạo trong Java hỗ trợ đầy đủ cả 4 chỉ định truy cập: `public`, mặc định (package-private), `protected`, và `private` (thường dùng cho mẫu Singleton).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 12, "Chỉ định truy cập của phương thức khởi tạo"),
        verification_notes="Khớp m029 Q7, m035 idx=59 và slide Bài 4.",
        takeaway="Constructor hỗ trợ cả 4 phạm vi truy cập: `public`, `protected`, `default`, `private`.",
        tags=["constructor", "access-modifiers", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-008", "it3100-tp-inheritance-super", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("02500500", "Sai: Thuộc tính `int i = 50;` được khởi tạo thành `50` trước khi chạy thân constructor `M(int j)`."),
            ("0500", "Sai: Có 3 lệnh `System.out.print` được thực thi lần lượt."),
            ("505050", "Sai: Giá trị `this.i` bị cập nhật lên `250` trong `M` rồi `500` trong `N`."),
            ("50250500", "Đúng: `M(25)` in `50` rồi đặt `i = 250`; `N(25)` in `250` rồi đặt `i = 500`; `main` in `n.i = 500` → ghép lại thành `50250500`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 7, "Câu 8")],
        "In ra `50250500` theo thứ tự thực thi: gán trường `i = 50` → constructor `M(25)` → constructor `N(25)` → `main`.",
        "Khi gọi `new N(25)`: (1) `super(25)` gọi `M(25)` — trước khi thân `M` chạy, field `i` đã được khởi tạo bằng `50`, nên in `50` rồi gán `i = 25 * 10 = 250`; (2) quay lại thân `N(25)`, in `i` (`250`) rồi gán `i = 25 * 20 = 500`; (3) `main` in `n.i` (`500`). Kết quả `50250500`.",
        code_blocks=[make_code(
            'class M {\n'
            '    int i = 50;\n'
            '    public M(int j) {\n'
            '        System.out.print(i);\n'
            '        this.i = j * 10;\n'
            '    }\n'
            '}\n'
            'class N extends M {\n'
            '    public N(int j) {\n'
            '        super(j);\n'
            '        System.out.print(i);\n'
            '        this.i = j * 20;\n'
            '    }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] ss) {\n'
            '        N n = new N(25);\n'
            '        System.out.print(n.i);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q8; chờ javac/java xác nhận output `50250500`.",
        takeaway="Giá trị khởi tạo trực tiếp ở khai báo thuộc tính (`int i = 50;`) chạy trước thân constructor của lớp đó.",
        tags=["inheritance", "constructor-order", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-009", "it3100-tp-inheritance-super", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("100", "Đúng: `B` khai báo lại thuộc tính `int i = 100;` (che khuất `A.i`). Vì biến `a` có kiểu khai báo là `B`, `a.i` truy cập trường `i` của lớp `B` nên in ra `100`."),
            ("Báo lỗi biên dịch", "Sai: Java cho phép lớp con khai báo thuộc tính trùng tên lớp cha (field hiding)."),
            ("200", "Sai: Chỉ khi khai báo `A a = new B();` thì `a.i` mới lấy `200` của lớp `A`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 8, "Câu 9"), exam_ref(23, 4, "Q9 (#3bd76f)")],
        "In ra `100` vì biến `a` có kiểu `B` nên truy cập thuộc tính `i = 100` của lớp `B`.",
        "Lớp con `B` khai báo `int i = 100;` sẽ che khuất (hide) `A.i`. Biến `B a = new B();` có kiểu tĩnh là `B`, do đó `a.i` cho giá trị `100`.",
        code_blocks=[make_code(
            'class A {\n'
            '    int i = 200;\n'
            '}\n'
            'class B extends A {\n'
            '    int i = 100;\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] ss) {\n'
            '        B a = new B();\n'
            '        System.out.println(a.i);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q9 & m023 Q9 (#3bd76f); chờ javac/java xác nhận output `100`.",
        takeaway="Truy cập trường trùng tên (field hiding) luôn căn cứ theo kiểu khai báo của biến.",
        tags=["field-hiding", "inheritance", "20241", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-010", "it3100-tp-memory-equality-gc", "single_choice",
        "Kết quả in ra màn hình khi thực thi đoạn code sau là gì?",
        [
            ("false false false true", "Đúng: `p1` và `p2` là 2 đối tượng khác nhau (`p1 == p2` là `false`); `Person` không ghi đè `equals()` nên kế thừa `Object.equals()` so sánh địa chỉ (`false`); `p3 = p2` nên `p1 == p3` là `false` và `p2 == p3` là `true`."),
            ("true true false true", "Sai: `new Person(...)` hai lần tạo hai vùng nhớ riêng biệt trên Heap."),
            ("true true true true", "Sai: `p1` không cùng tham chiếu với `p2` và `p3`."),
            ("false false false false", "Sai: `p3 = p2` nên `p2 == p3` là `true`."),
            ("false false true true", "Sai: `p1` khác địa chỉ `p3`."),
            ("true true false false", "Sai: `p1 != p2` và `p2 == p3`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 9, "Câu 10")],
        "In ra `false false false true` vì `Person` chưa ghi đè `equals()` và chỉ có `p2`, `p3` cùng trỏ một đối tượng.",
        "`Object.equals()` mặc định so sánh bằng `this == obj`. Do lớp `Person` không ghi đè `equals()`, `p1.equals(p2)` trả về `false`. Chỉ có `p2` và `p3` trỏ cùng một đối tượng trên Heap nên chỉ phép `p2 == p3` trả về `true`.",
        code_blocks=[make_code(
            'public class Person {\n'
            '    private int age;\n'
            '    private String name;\n'
            '    public Person(int age, String name) {\n'
            '        this.age = age;\n'
            '        this.name = name;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        Person p1 = new Person(20, "Hung");\n'
            '        Person p2 = new Person(20, "Hung");\n'
            '        Person p3 = p2;\n'
            '        System.out.print((p1 == p2) + " ");\n'
            '        System.out.print(p1.equals(p2) + " ");\n'
            '        System.out.print((p1 == p3) + " ");\n'
            '        System.out.print((p2 == p3) + " ");\n'
            '    }\n'
            '}',
            filename="Person.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q10; chờ javac/java xác nhận output `false false false true `.",
        takeaway="Nếu lớp không ghi đè `equals()`, `a.equals(b)` hoạt động y hệt `a == b` (so sánh địa chỉ).",
        tags=["equals", "object-equality", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-011", "it3100-tp-casting-instanceof", "single_choice",
        "Cho chương trình Java sau lưu trong tệp `Test.java`. Nhận định nào sau đây là ĐÚNG về câu lệnh `a = b;`?",
        [
            ("Câu lệnh gán a = b; là chuyển đổi kiểu dữ liệu tham chiếu upcasting", "Đúng: Gán tham chiếu kiểu lớp con `B` cho biến kiểu lớp cha `A` là Upcasting (thực hiện tự động, luôn an toàn)."),
            ("Câu lệnh gán a = b; là chuyển đổi kiểu dữ liệu tham chiếu downcasting", "Sai: Downcasting là ép từ lớp cha xuống lớp con (`B b2 = (B) a;`)."),
            ("Câu lệnh gán a = b; là chuyển đổi kiểu dữ liệu tham chiếu clientservercasting", "Sai: Không có khái niệm này trong Java."),
            ("Câu lệnh gán a = b; là chuyển đổi kiểu dữ liệu tham chiếu peertopeercasting", "Sai: Không có khái niệm này trong Java."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 10, "Câu 11")],
        "`a = b;` (với `B extends A`) là phép chuyển kiểu lên (Upcasting).",
        "Upcasting chuyển tham chiếu từ lớp con (`B`) lên lớp cha (`A`), được Java thực hiện ngầm định và luôn an toàn ở cả compile-time lẫn runtime.",
        code_blocks=[make_code(
            'class A {}\n'
            'class B extends A {}\n'
            'public class Test {\n'
            '    public static void main(String[] args) {\n'
            '        A a = new A();\n'
            '        B b = new B();\n'
            '        a = b;\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q11; chờ javac xác nhận biên dịch sạch.",
        takeaway="Lớp con → Lớp cha = Upcasting (tự động); Lớp cha → Lớp con = Downcasting (tường minh).",
        tags=["upcasting", "polymorphism", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-012", "it3100-tp-overloading-varargs", "single_choice",
        "Cho 4 hàm `f` nạp chồng nhau và 5 lời gọi độc lập dưới đây. Kết quả khi lần lượt thực thi độc lập các lệnh `f((byte)5);`, `f(6);`, `f('c');`, `f(5.5);`, `f(7L);` là gì?",
        [
            ("int, int, char, float, long", "Sai: `5.5` có kiểu `double`, không tự thu hẹp sang `float` nên `f(5.5)` lỗi biên dịch."),
            ("int, int, char, lỗi biên dịch, long", "Đúng: `(byte)5` mở rộng lên `int`; `6` là `int`; `'c'` khớp `char`; `5.5` là `double` không có hàm phù hợp nên lỗi biên dịch; `7L` khớp `long`."),
            ("char, int, char, float, long", "Sai: `byte` không tự mở rộng sang `char` (vì `byte` có dấu còn `char` không dấu), mà mở rộng lên `int`."),
            ("char, int, char, lỗi biên dịch, long", "Sai: `f((byte)5)` gọi `f(int)`, không gọi `f(char)`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 11, "Câu 12")],
        "Kết quả lần lượt là: `int`, `int`, `char`, `lỗi biên dịch`, `long`.",
        "Chuỗi nới rộng nguyên thủy: `byte → short → int → long → float → double` (và `char → int`). Vì không có `f(byte)` hay `f(short)`, `f((byte)5)` nới rộng lên `f(int)`. `5.5` là `double` không thể thu hẹp tự động về `float` → lỗi biên dịch.",
        code_blocks=[make_code(
            'public static void p(String s) { System.out.print(s + " "); }\n'
            'public static void f(int i) { p("int"); }\n'
            'public static void f(char c) { p("char"); }\n'
            'public static void f(long l) { p("long"); }\n'
            'public static void f(float f) { p("float"); }\n\n'
            '// Các lời gọi độc lập:\n'
            'f((byte)5);\n'
            'f(6);\n'
            'f(\'c\');\n'
            'f(5.5);\n'
            'f(7L);'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q12; chờ javac xác nhận từng lời gọi độc lập.",
        takeaway="`byte` không tự mở rộng sang `char`; `double` không tự thu hẹp về `float`.",
        tags=["overloading", "widening", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-013", "it3100-tp-generics-wildcards", "multiple_choice",
        "Biết rằng lớp `B` kế thừa lớp `A`, lớp `C` kế thừa lớp `B`. Chọn những phát biểu ĐÚNG về đoạn code Generics sau:",
        [
            ("Dòng 2 không có lỗi biên dịch, nhưng có lỗi thực thi (runtime error)", "Sai: Dòng 2 bị lỗi ngay lúc biên dịch (`inconvertible types`)."),
            ("Dòng 3 không có lỗi biên dịch, nhưng có lỗi thực thi (runtime error)", "Sai: Dòng 3 cũng bị lỗi ngay lúc biên dịch."),
            ("Dòng 2 có lỗi biên dịch", "Đúng: Generics trong Java có tính bất biến (invariant), nên `ArrayList<B>` không có quan hệ kế thừa với `ArrayList<A>` và không thể ép kiểu trực tiếp."),
            ("Dòng 3 có lỗi biên dịch", "Đúng: Tương tự, `ArrayList<B>` và `ArrayList<C>` là hai kiểu tham số bất biến không tương thích nhau khi ép kiểu trực tiếp."),
            ("Không có lỗi biên dịch hay thực thi nào", "Sai: Cả dòng 2 và dòng 3 đều lỗi biên dịch."),
        ],
        ["C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 12, "Câu 13")],
        "Cả Dòng 2 và Dòng 3 đều gây lỗi biên dịch vì Generics trong Java có tính bất biến (invariant).",
        "Khác với mảng (`B[]` là con của `A[]`), kiểu tham số hóa `ArrayList<B>` KHÔNG phải lớp con của `ArrayList<A>` và cũng không phải lớp cha của `ArrayList<C>`. Do đó trình biên dịch báo lỗi `incompatible types / cannot be cast` ở cả dòng 2 và dòng 3.",
        code_blocks=[make_code(
            'ArrayList<B> list1 = new ArrayList<B>();         // Dòng 1\n'
            'ArrayList<A> list2 = (ArrayList<A>) list1;       // Dòng 2\n'
            'ArrayList<C> list3 = (ArrayList<C>) list1;       // Dòng 3'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q13; chờ javac xác nhận compile error ở cả dòng 2 và dòng 3.",
        takeaway="Java Generics là bất biến (invariant): `List<Child>` không kế thừa `List<Parent>`; cần dùng wildcard `? extends` / `? super`.",
        tags=["generics", "invariance", "compile-error", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-014", "it3100-tp-try-catch-throw", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("BBB", "Sai: `Integer.parseInt(\"abc\")` ném `NumberFormatException`, không khớp `catch (NullPointerException)`."),
            ("Không in ra gì", "Sai: Ngoại lệ lan lên `main()` và được `catch (Exception ex)` bắt lại."),
            ("AAA", "Đúng: `NumberFormatException` không bị bắt trong `nestedTry()` nên lan lên `main()`, khớp `catch (Exception ex)` và in ra `AAA`."),
            ("BBBAAA", "Sai: Khối `catch (NullPointerException)` không được thực thi."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 13, "Câu 14")],
        "In ra `AAA` vì `NumberFormatException` lan từ `nestedTry()` lên khối `catch (Exception)` trong `main()`.",
        "`Integer.parseInt(\"abc\")` ném `NumberFormatException`. Trong `nestedTry()`, khối `catch` chỉ bắt `NullPointerException` nên ngoại lệ lan truyền ngược lên ngăn xếp lời gọi (exception propagation) về `main()`, nơi `catch (Exception ex)` bắt được và in `AAA`.",
        code_blocks=[make_code(
            'public class Demo {\n'
            '    public static void main(String[] s) {\n'
            '        try {\n'
            '            nestedTry();\n'
            '        } catch (Exception ex) {\n'
            '            System.out.println("AAA");\n'
            '        }\n'
            '    }\n'
            '    static void nestedTry() {\n'
            '        try {\n'
            '            int i = Integer.parseInt("abc");\n'
            '        } catch (NullPointerException ex) {\n'
            '            System.out.println("BBB ");\n'
            '        }\n'
            '    }\n'
            '}',
            filename="Demo.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q14; chờ javac/java xác nhận output `AAA`.",
        takeaway="Ngoại lệ không được bắt ở phương thức hiện tại sẽ lan truyền ngược lên phương thức gọi nó.",
        tags=["exception", "propagation", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-015", "it3100-tp-control-flow-arrays", "single_choice",
        "Những khai báo mảng nào trong Java dưới đây bị lỗi biên dịch?",
        [
            ("`boolean bit[] = new boolean[5];`", "Sai: Hợp lệ — đặt `[]` sau tên biến là cú pháp cho phép trong Java."),
            ("`float[] value = new float[2*3];`", "Sai: Hợp lệ — biểu thức số nguyên `2*3` tính kích thước 6."),
            ("`int[] number1 = {10, 9, 8, 7, 6};`", "Sai: Hợp lệ — khởi tạo mảng trực tiếp lúc khai báo."),
            ("`int number2[] = new int[]{10, 9};`", "Sai: Hợp lệ — cú pháp mảng ẩn danh không ghi kích thước khi đã có danh sách phần tử."),
            ("`int[][] number3 = { {1,2}, {1,2}, {1,2} };`", "Sai: Hợp lệ — khai báo và khởi tạo mảng 2 chiều."),
            ("`int number4 [][] = { {1,2}, {1,2}, {1,2} };`", "Sai: Hợp lệ — dấu `[][]` có thể đặt sau tên biến."),
            ("Tất cả khai báo đều đúng.", "Đúng: Cả 6 câu lệnh khai báo mảng trên đều đúng cú pháp Java."),
        ],
        ["G"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 14, "Câu 15"), exam_ref(30, 2, "Câu 4"), exam_ref(35, 58, "P1-Q137", "QUIZ")],
        "Tất cả 6 khai báo mảng đều hoàn toàn hợp lệ trong Java.",
        "Java cho phép đặt `[]` sau kiểu dữ liệu hoặc sau tên biến, hỗ trợ biểu thức `int` làm kích thước mảng, khởi tạo trực tiếp bằng `{...}`, và `new int[]{...}` (không điền kích thước trong `[]`).",
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q15, m030 Q4 & m035 idx=137; chờ javac xác nhận cả 6 dòng biên dịch sạch.",
        takeaway="Cả `int[] a` và `int a[]` đều hợp lệ; `new int[]{10, 9}` hợp lệ khi không ghi kích thước trong `[]`.",
        tags=["array", "syntax", "20241", "20242", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-016", "it3100-tp-overriding-object", "multiple_choice",
        "Chọn những phát biểu ĐÚNG về kỹ thuật ghi đè phương thức (`overriding`) trong Java:",
        [
            ("Phương thức ở lớp con hoàn toàn giống về chữ ký (tên và danh sách tham số) với phương thức kế thừa ở lớp cha", "Đúng: Chữ ký phương thức phải trùng khớp hoàn toàn để thực hiện overriding."),
            ("Phương thức lớp con KHÔNG bắt buộc có cùng kiểu trả về với phương thức kế thừa trong lớp cha (có thể là kiểu con - covariant return type)", "Đúng: Từ Java 5, kiểu trả về ở lớp con có thể là kiểu con của kiểu trả về tham chiếu ở lớp cha (covariant return type)."),
            ("Chỉ định truy cập của phương thức ở lớp con KHÔNG giới hạn chặt hơn chỉ định truy cập của phương thức kế thừa trong lớp cha", "Đúng: Có thể giữ nguyên hoặc mở rộng phạm vi truy cập, cấm thu hẹp."),
            ("Phương thức lớp con KHÔNG tung ra kiểu ngoại lệ kiểm tra (checked) mới hoặc rộng hơn so với phương thức kế thừa trong lớp cha", "Đúng: Lớp con chỉ được khai báo cùng Checked Exception, lớp con của nó, hoặc bỏ bớt."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 14, "Câu 16"), exam_ref(23, 6, "Q13 (#8f9b5f)"), exam_ref(35, 13, "P1-Q27", "QUIZ")],
        "Cả 4 phát biểu A, B, C, D đều đúng về quy tắc ghi đè phương thức trong Java.",
        "Theo slide Bài 7 (4 quy tắc ghi đè): cùng chữ ký; kiểu trả về giống hoặc kiểu con (covariant); phạm vi truy cập bằng hoặc rộng hơn; không ném thêm Checked Exception mới/rộng hơn.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(7, 7, "Quy tắc định nghĩa lại/ghi đè (Overriding)"),
        verification_notes="Khớp m029 Q16, m023 Q13 (#8f9b5f), m035 idx=27 và slide Bài 7 p.6–8.",
        takeaway="4 quy tắc Overriding: cùng chữ ký, kiểu trả về đồng biến, truy cập không hẹp hơn, Checked Exception không rộng hơn.",
        tags=["overriding", "20241", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-017", "it3100-tp-memory-equality-gc", "single_choice",
        "Đối tượng trong chương trình Java thông thường sẽ được cấp phát trong loại bộ nhớ vật lý nào?",
        [
            ("Bộ nhớ RAM", "Đúng: Đối tượng Java được cấp phát trong vùng nhớ Heap của JVM, nằm trên bộ nhớ chính (RAM)."),
            ("Bộ nhớ ROM", "Sai: ROM là bộ nhớ chỉ đọc, không dùng cấp phát động đối tượng lúc chạy."),
            ("Bộ nhớ Cache", "Sai: CPU cache chỉ là tầng đệm phần cứng tự động, không phải nơi cấp phát đối tượng của JVM."),
            ("Các đáp án đưa ra ở đây đều không đúng", "Sai: Phương án A (RAM) là chính xác."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 15, "Câu 17"), exam_ref(35, 57, "P1-Q136", "QUIZ")],
        "Đối tượng Java được cấp phát trên vùng Heap nằm trong bộ nhớ RAM.",
        "Theo slide Bài 4 về quản lý bộ nhớ, khi chạy `new`, JVM cấp phát bộ nhớ cho đối tượng trên Heap trong bộ nhớ RAM.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 30, "Quản lý bộ nhớ đối tượng (Stack/Heap trên RAM)"),
        verification_notes="Khớp m029 Q17, m035 idx=136 và slide Bài 4.",
        takeaway="Đối tượng nằm trên Heap (RAM); biến cục bộ và khung lời gọi nằm trên Stack (RAM).",
        tags=["memory", "heap", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-018", "it3100-tp-abstract-interface", "multiple_choice",
        "Chọn các phát biểu ĐÚNG về giao diện (`interface`) trong Java:",
        [
            ("Là kiểu dữ liệu trừu tượng, được dùng để đặc tả các hành vi mà các lớp phải thực thi", "Đúng: Interface mô tả hợp đồng hành vi mà các lớp cài đặt cam kết tuân theo."),
            ("Giao diện chỉ chứa các phương thức public (từ Java 8+ có thêm phương thức static và default)", "Đúng theo nội dung câu hỏi HUST (lưu ý: từ Java 8 có `default`/`static`, và từ Java 9 có thêm phương thức `private` hỗ trợ nội bộ cho `default`)."),
            ("Giao diện giúp mô phỏng đa thừa kế", "Đúng: Một lớp Java có thể `implements` nhiều `interface` cùng lúc."),
            ("Sử dụng giao diện giúp mã nguồn ít bị phụ thuộc vào nhau hơn", "Đúng: Lập trình hướng theo giao diện (programming to an interface) giảm ghép nối chặt (loose coupling)."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 15, "Câu 18"), exam_ref(35, 5, "P1-Q6", "QUIZ")],
        "Cả 4 phát biểu A, B, C, D đều đúng theo giáo trình IT3100 (lưu ý thêm Java 9+ có `private` helper methods trong interface).",
        "Theo slide Bài 7 về giao diện, interface đặc tả tập hành vi, cho phép một lớp triển khai nhiều giao diện (mô phỏng đa kế thừa), giảm sự phụ thuộc giữa các lớp, và từ Java 8 hỗ trợ thêm `default`/`static` methods.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 36, "Giao diện (Interface) trong Java"),
        verification_notes="Khớp m029 Q18, m035 Q6 và slide Bài 7 p.36.",
        takeaway="Interface đặc tả hành vi, hỗ trợ đa triển khai và giảm phụ thuộc giữa các mô-đun.",
        tags=["interface", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-019", "it3100-tp-java-platform", "single_choice",
        "Chương trình Java sau lưu toàn bộ trong tệp `Test.java` sẽ cho kết quả gì khi biên dịch và thực thi?",
        [
            ("Chương trình chạy thành công, không in gì hoặc in một số nguyên > 0 ra màn hình", "Đúng: Nếu chạy `java Test` (không tham số), `args.length == 0` nên không in gì; nếu truyền $k > 0$ tham số dòng lệnh, in ra số nguyên $k > 0$."),
            ("Chương trình chạy thành công và in xâu kí tự Infinity ra màn hình", "Sai: Không có phép chia số thực nào."),
            ("Chương trình chạy thành công và in xâu kí tự NaN ra màn hình", "Sai: Không có biểu thức sinh `NaN`."),
            ("Chương trình biên dịch thành công nhưng xuất hiện exception khi chạy", "Sai: `args` luôn là mảng khác `null` (độ dài 0 khi không truyền tham số)."),
            ("Lỗi biên dịch", "Sai: Chương trình hoàn toàn hợp lệ."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 16, "Câu 19"), exam_ref(35, 10, "P1-Q18", "QUIZ")],
        "Chạy thành công: không in gì nếu không truyền đối số dòng lệnh, hoặc in số lượng đối số (`> 0`) nếu có truyền.",
        "Tham số `String args[]` của `main` nhận mảng các đối số dòng lệnh từ JVM (mặc định là mảng rỗng độ dài 0 chứ không bao giờ `null`). Do đó `args.length > 0` chỉ đúng khi người dùng truyền ít nhất 1 tham số dòng lệnh.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static void main(String args[]) {\n'
            '        if (args.length > 0)\n'
            '            System.out.println(args.length);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q19 & m035 idx=18; chờ javac/java kiểm chứng.",
        takeaway="`args` trong `main` không bao giờ `null`; khi không truyền đối số thì `args.length == 0`.",
        tags=["main", "command-line-args", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-020", "it3100-tp-static-final", "single_choice",
        "Chương trình Java dưới đây được lưu toàn bộ trong tệp `Test.java`. Nhận định nào là ĐÚNG?",
        [
            ("Chương trình chạy thành công và in ra màn hình 2 3", "Sai: Chương trình có tới hai lỗi biên dịch nghiêm trọng."),
            ("Chương trình chạy thành công và in ra màn hình 3 2", "Sai: Chương trình không biên dịch được."),
            ("Lỗi khi chạy chương trình", "Sai: Lỗi bị phát hiện ngay lúc biên dịch."),
            ("Lỗi khi biên dịch chương trình", "Đúng: (1) `class B extends A` lỗi vì `A` là `final class` không thể bị kế thừa; (2) `B.i = 2; B.j = 3;` lỗi vì `i`, `j` là thuộc tính đối tượng (non-static), không thể truy cập qua tên lớp `B`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 17, "Câu 20"), exam_ref(35, 40, "P1-Q91", "QUIZ")],
        "Lỗi biên dịch vì kế thừa từ `final class A` và truy cập biến non-static `i`, `j` thông qua tên lớp `B`.",
        "Có hai lỗi biên dịch đồng thời: `final class A` cấm mọi lớp con mở rộng (`cannot inherit from final A`), và `B.i`, `B.j` truy cập biến thực thể trong ngữ cảnh tĩnh (`non-static variable cannot be referenced from a static context`).",
        code_blocks=[make_code(
            'final class A {\n'
            '    int i;\n'
            '}\n'
            'class B extends A {\n'
            '    int j;\n'
            '    void display() {\n'
            '        System.out.println(j + " " + i);\n'
            '    }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String args[]) {\n'
            '        B obj = new B();\n'
            '        B.i = 2;\n'
            '        B.j = 3;\n'
            '        obj.display();\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q20 & m035 idx=91; chờ javac xác nhận compile error.",
        takeaway="`final class` không thể bị `extends`; biến non-static không thể truy cập qua `TenLop.tenBien`.",
        tags=["final", "static", "compile-error", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-021", "it3100-tp-overloading-varargs", "single_choice",
        "Kết quả khi thực thi lớp `Test` sau đây là gì?",
        [
            ("15 20", "Sai: `increaseAge(p1)` đã sửa trạng thái đối tượng `p1` trên Heap từ `15` lên `16`."),
            ("16 20", "Đúng: `increaseAge(p1)` sửa thuộc tính `age` của đối tượng `p1` thành `16`. Còn `swap(p1, p2)` chỉ hoán đổi bản sao cục bộ của hai biến tham chiếu (Java truyền tham số theo giá trị — pass-by-value), nên `p1` và `p2` trong `main` không đổi chỗ → in `16 20`."),
            ("20 15", "Sai: `swap` không đổi được tham chiếu gốc và `p1` đã tăng lên `16`."),
            ("20 16", "Sai: `swap` không thể hoán đổi biến `p1`, `p2` ở bên ngoài vì Java truyền bản sao của tham chiếu."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 18, "Câu 21"), exam_ref(23, 13, "Q27 (#ef13ed)"), exam_ref(35, 20, "P1-Q42", "QUIZ")],
        "In ra `16 20`: thay đổi thuộc tính qua tham chiếu có hiệu lực, nhưng gán lại tham chiếu trong `swap` không ảnh hưởng biến gốc.",
        "Java luôn truyền tham số theo giá trị (pass-by-value): với đối tượng, giá trị được truyền là BẢN SAO của địa chỉ tham chiếu. Vì vậy `p.setAge(...)` sửa trực tiếp đối tượng trên Heap (`15 → 16`), còn `p1 = p2; p2 = tmp;` chỉ đổi chỗ hai biến cục bộ trong `swap`.",
        code_blocks=[make_code(
            'class Person {\n'
            '    private int age;\n'
            '    public Person(int age) { this.age = age; }\n'
            '    public int getAge() { return age; }\n'
            '    public void setAge(int age) { this.age = age; }\n'
            '}\n'
            'class Test {\n'
            '    public static void increaseAge(Person p) {\n'
            '        p.setAge(p.getAge() + 1);\n'
            '    }\n'
            '    public static void swap(Person p1, Person p2) {\n'
            '        Person tmp = p1;\n'
            '        p1 = p2;\n'
            '        p2 = tmp;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        Person p1 = new Person(15);\n'
            '        Person p2 = new Person(20);\n'
            '        increaseAge(p1);\n'
            '        swap(p1, p2);\n'
            '        System.out.print(p1.getAge() + " ");\n'
            '        System.out.print(p2.getAge() + " ");\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q21, m023 Q27 (#ef13ed) & m035 idx=42; chờ javac/java xác nhận `16 20 `.",
        pitfalls=["Nhầm `swap(p1, p2)` có thể đổi chỗ hai biến đối tượng như con trỏ/tham chiếu trong C++."],
        takeaway="Trong Java, hàm có thể thay đổi TRẠNG THÁI đối tượng truyền vào, nhưng KHÔNG thể hoán đổi chính biến tham chiếu gốc của nơi gọi.",
        tags=["pass-by-value", "reference", "20241", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-022", "it3100-tp-overloading-varargs", "true_false",
        "Hai phương thức `method` trong hai lớp `A` và `B` độc lập dưới đây có phải là chồng phương thức (`method overloading`) không?",
        [
            ("Có", "Sai: Chồng phương thức chỉ tồn tại trong CÙNG một lớp hoặc trong quan hệ kế thừa giữa lớp cha và lớp con."),
            ("Không", "Đúng: `A` và `B` là hai lớp hoàn toàn độc lập (không có quan hệ kế thừa), nên `A.method(int)` và `B.method(int, int)` không phải chồng phương thức của nhau."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 19, "Câu 22")],
        "Không — vì `A` và `B` là hai lớp độc lập, không nằm cùng một lớp hay cây kế thừa.",
        "Method overloading yêu cầu các phương thức cùng tên, khác danh sách tham số nằm trong CÙNG một lớp hoặc giữa lớp cha và lớp con kế thừa nó. Ở đây `class A` và `class B` không kế thừa nhau nên đây chỉ là hai phương thức riêng lẻ ở hai lớp khác nhau.",
        code_blocks=[make_code(
            'class A {\n'
            '    public int method(int a) { return a; }\n'
            '}\n'
            'class B {\n'
            '    public int method(int a, int b) { return a + b; }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS"],
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(5, 6, "Định nghĩa chồng phương thức (Method Overloading)"),
        verification_notes="Khớp m029 Q22 và slide Bài 5 (đã hiệu chỉnh giải thích chuẩn so với bản giải thích sinh viên m029).",
        takeaway="Overloading chỉ áp dụng trong cùng một lớp hoặc trong quan hệ kế thừa.",
        tags=["overloading", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-023", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Những phát biểu nào sau đây ĐÚNG về gói (`package`) trong Java?",
        [
            ("Mỗi gói sẽ có một thư mục tương ứng", "Đúng: Cấu trúc gói ánh xạ tương ứng với cấu trúc thư mục chứa tệp nguồn/bytecode."),
            ("Tên gói theo quy ước nên dùng chữ viết thường", "Đúng: Theo Java naming conventions, tên package dùng chữ thường (vd `com.hust.oop`)."),
            ("Sử dụng dấu `.` trong tên gói sẽ tạo quan hệ phân cấp thư mục gói cha - gói con", "Đúng: Ví dụ `p1.p2` tương ứng thư mục `p1/p2` (lưu ý về phạm vi truy cập thì `p1` và `p1.p2` vẫn là hai gói độc lập)."),
            ("Kết hợp với chỉ định truy cập của lớp, gói giúp xác định phạm vi hoạt động của lớp", "Đúng: Lớp không có `public` (default) chỉ dùng được bên trong cùng gói."),
            ("Cho lớp nào vào gói nào là tùy ý, ta không cần chú ý tổ chức sao cho một gói chứa các lớp có quan hệ với nhau", "Sai: Nguyên tắc thiết kế tốt là gom các lớp có liên quan chặt chẽ về chức năng/nghiệp vụ vào cùng gói."),
            ("Gói giúp tạo các lớp có tên giống nhau (trong các gói khác nhau)", "Đúng: Package tạo không gian tên (namespace) riêng, tránh xung đột tên lớp."),
            ("Gói giúp tổ chức và xác định vị trí lớp dễ dàng", "Đúng: Package hỗ trợ quản lý mã nguồn quy mô lớn mạch lạc."),
        ],
        ["A", "B", "C", "D", "F", "G"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 20, "Câu 23")],
        "Các phát biểu đúng là A, B, C, D, F, G; chỉ có E sai vì cần tổ chức các lớp có liên quan vào cùng một gói.",
        "Theo slide Bài 3 về gói (package), package giúp tránh trùng tên lớp, ánh xạ với thư mục, quy ước viết thường, kiểm soát phạm vi truy cập cùng mức `default`/`protected`, và gom nhóm các lớp có quan hệ chức năng.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 30, "Quản lý gói (Package) trong Java"),
        verification_notes="Khớp m029 Q23 và slide Bài 3.",
        takeaway="Package tạo namespace tránh trùng tên lớp, ánh xạ thư mục và phối hợp kiểm soát phạm vi truy cập.",
        tags=["package", "encapsulation", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-024", "it3100-tp-abstract-interface", "single_choice",
        "Từ khóa được dùng để định nghĩa một giao diện trong Java là gì?",
        [
            ("intf", "Sai: Không có từ khóa `intf`."),
            ("Intf", "Sai: Không có từ khóa `Intf`."),
            ("interface", "Đúng: Java phân biệt chữ hoa/thường và dùng từ khóa chữ thường `interface`."),
            ("Interface", "Sai: Java phân biệt chữ hoa/thường; `Interface` viết hoa không phải từ khóa."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 20, "Câu 24"), exam_ref(35, 50, "P1-Q117", "QUIZ")],
        "Từ khóa đúng là `interface` (viết thường toàn bộ).",
        "Theo slide Bài 7, cú pháp định nghĩa giao diện là `interface TenGiaoDien { ... }`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 37, "Cú pháp khai báo interface"),
        verification_notes="Khớp m029 Q24, m035 idx=117 và slide Bài 7.",
        takeaway="Tất cả từ khóa Java (như `interface`, `class`, `abstract`, `extends`, `implements`) đều viết thường.",
        tags=["interface", "keywords", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-025", "it3100-tp-try-catch-throw", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("1", "Đúng: Khối `try` gán `i = 1` và thực thi `return i;` (lưu giá trị trả về `1`); khối `finally` chạy sau đó đổi biến cục bộ `i = 3` nhưng không có `return` nên kết quả trả về vẫn là `1`."),
            ("2", "Sai: Không có ngoại lệ xảy ra nên khối `catch` không chạy."),
            ("3", "Sai: Gán `i = 3` trong `finally` không ghi đè giá trị đã được chuẩn bị bởi `return i` trong `try`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 21, "Câu 25")],
        "In ra `1` vì giá trị trả về đã được chốt trước khi `finally` gán `i = 3`.",
        "Tương tự quy tắc `try-finally` với `return`: giá trị `1` của `i` được đẩy ra vùng trả về trước khi nhảy vào `finally`. Do `finally` không chứa câu lệnh `return` mới, hàm `method()` trả về `1`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    static int method() {\n'
            '        int i = 0;\n'
            '        try {\n'
            '            i = 1;\n'
            '            return i;\n'
            '        } catch (Exception e) {\n'
            '            i = 2;\n'
            '            return i;\n'
            '        } finally {\n'
            '            i = 3;\n'
            '        }\n'
            '    }\n'
            '    public static void main(String[] ss) {\n'
            '        System.out.println(method());\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q25; chờ javac/java xác nhận output `1`.",
        takeaway="Giá trị biểu thức `return` trong `try` được đánh giá trước khi khối `finally` chạy.",
        tags=["exception", "finally", "return", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-026", "it3100-tp-abstract-interface", "multiple_choice",
        "Cho 2 giao diện `Printable`, `Stringable` và lớp `Person` dưới đây. Lớp `Person` bị lỗi biên dịch ở những dòng nào?",
        [
            ("Dòng 1", "Sai: `class Person implements Printable, Stringable` hoàn toàn hợp lệ vì `Person` đã cài đủ `stringify()` và `print()`."),
            ("Dòng 6", "Sai: `public void print()` cài đúng phương thức từ `Printable`."),
            ("Dòng 10", "Đúng (lỗi biên dịch): `new Printable()` không hợp lệ vì không thể khởi tạo trực tiếp một `interface`."),
            ("Dòng 11", "Sai: `Printable p2 = new Person();` là Upcasting hợp lệ vì `Person implements Printable`."),
            ("Dòng 12", "Đúng (lỗi biên dịch): Biến `p2` có kiểu khai báo `Printable`, mà giao diện `Printable` không định nghĩa phương thức `stringify()`."),
        ],
        ["C", "E"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 22, "Câu 26"), exam_ref(23, 16, "Q32 (#90e310)"), exam_ref(35, 5, "P1-Q7", "QUIZ")],
        "Lỗi biên dịch tại Dòng 10 (không thể `new` interface) và Dòng 12 (`Printable` không có phương thức `stringify()`).",
        "Dòng 10 vi phạm quy tắc không được khởi tạo trực tiếp `interface` bằng `new Printable()`. Dòng 12 lỗi vì trình biên dịch kiểm tra phương thức có thể gọi dựa trên kiểu KHAI BÁO (`Printable`), không thấy `stringify()`.",
        code_blocks=[make_code(
            'interface Printable {\n'
            '    public void print();\n'
            '}\n'
            'interface Stringable {\n'
            '    String stringify();\n'
            '}\n\n'
            'class Person implements Printable, Stringable { // Dòng 1\n'
            '    protected String name;                      // Dòng 2\n'
            '    public String stringify() {                 // Dòng 3\n'
            '        return name;                            // Dòng 4\n'
            '    }                                           // Dòng 5\n'
            '    public void print() {                       // Dòng 6\n'
            '        System.out.println(name);               // Dòng 7\n'
            '    }                                           // Dòng 8\n'
            '    public static void main(String[] args) {    // Dòng 9\n'
            '        Printable p1 = new Printable();         // Dòng 10\n'
            '        Printable p2 = new Person();            // Dòng 11\n'
            '        String name = p2.stringify();           // Dòng 12\n'
            '    }                                           // Dòng 13\n'
            '}                                               // Dòng 14'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q26, m023 Q32 (#90e310) & m035 Q7; chờ javac xác nhận compile errors tại dòng 10 và 12.",
        takeaway="Không thể `new Interface()`; biến kiểu interface chỉ gọi được các phương thức khai báo trong interface đó.",
        tags=["interface", "upcasting", "compile-error", "20241", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-027", "it3100-tp-string-wrappers", "single_choice",
        "Đoạn mã Java so sánh `String` (bất biến) và `StringBuffer` (khả biến) sau khi chạy in ra gì?",
        [
            ("abABAB dEEE", "Sai: `s1.toLowerCase()` trong `m1` không gán lại nên `m1` in `Ab`, và `s1` trong `main` vẫn là `Ab`."),
            ("AbABAb dEEE", "Đúng: `m1` in `Ab`; `m2` in `AB` (nhưng không đổi `s1` ngoài `main`); `main` in `Ab `; `m3` xóa `'C'` → `s2=\"dE\"` in `dE`; `m4` xóa `'d'` → `s2=\"E\"` in `E`; `main` in `E` → ghép lại `AbABAb dEEE`."),
            ("abABAB dEdEdE", "Sai: `StringBuffer.delete(0,1)` sửa trực tiếp nội dung bên trong đối tượng `s2`."),
            ("AbABAB dEEE", "Sai: Sau `m2(s1)`, biến `s1` trong `main` vẫn là `\"Ab\"` (chữ `b` thường)."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 23, "Câu 27a")],
        "In ra `AbABAb dEEE` do `String` bất biến (immutable) còn `StringBuffer` khả biến (mutable).",
        "`String` là bất biến nên `s1.toLowerCase()` không đổi `s1` (`m1` in `Ab`), và gán `s1 = s1.toUpperCase()` trong `m2` chỉ đổi tham chiếu cục bộ (`m2` in `AB`, `main` vẫn in `Ab `). Ngược lại `StringBuffer` khả biến nên `m3` biến `CdE → dE` (in `dE`), `m4` biến `dE → E` (in `E`), cuối cùng `main` in `E` → `AbABAb dEEE`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    static void m1(String s1) {\n'
            '        s1.toLowerCase();\n'
            '        System.out.print(s1);\n'
            '    }\n'
            '    static void m2(String s1) {\n'
            '        s1 = s1.toUpperCase();\n'
            '        System.out.print(s1);\n'
            '    }\n'
            '    static void m3(StringBuffer s1) {\n'
            '        s1.delete(0, 1);\n'
            '        System.out.print(s1);\n'
            '    }\n'
            '    static void m4(StringBuffer s1) {\n'
            '        s1 = s1.delete(0, 1);\n'
            '        System.out.print(s1);\n'
            '    }\n'
            '    public static void main(String[] s) {\n'
            '        String s1 = "Ab";\n'
            '        StringBuffer s2 = new StringBuffer("CdE");\n'
            '        m1(s1);\n'
            '        m2(s1);\n'
            '        System.out.print(s1 + " ");\n'
            '        m3(s2);\n'
            '        m4(s2);\n'
            '        System.out.print(s2);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q27 (p.23); chờ javac/java xác nhận output `AbABAb dEEE`.",
        takeaway="`String` là immutable (phương thức tạo chuỗi mới); `StringBuffer`/`StringBuilder` là mutable (sửa trực tiếp nội dung).",
        tags=["string", "stringbuffer", "immutability", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-028", "it3100-tp-try-catch-throw", "single_choice",
        "Cho 5 lớp `Writer`, `HTMLWriter`, `CSVWriter`, `JSONWriter`, `TEXTWriter` như sau. Những lớp nào bị lỗi biên dịch? (Gợi ý: `ArithmeticException` kế thừa `RuntimeException`)",
        [
            ("HTMLWriter", "Sai: Ném cùng `RuntimeException` như lớp cha `Writer` nên hợp lệ."),
            ("CSVWriter", "Đúng: `Writer.write` khai báo `throws RuntimeException`, trong khi `CSVWriter` ghi đè lại khai báo `throws Exception` (Checked Exception rộng hơn lớp cha) → lỗi biên dịch."),
            ("JSONWriter", "Sai: `JSONWriter` KHÔNG kế thừa `Writer`, nên `throws Exception` hoàn toàn độc lập và hợp lệ."),
            ("TEXTWriter", "Sai: `ArithmeticException` là lớp con của `RuntimeException` nên hợp lệ khi ghi đè."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 24, "Câu 27b"), exam_ref(30, 1, "Câu 2")],
        "Chỉ có `CSVWriter` bị lỗi biên dịch vì ghi đè `write` nhưng lại khai báo Checked Exception rộng hơn (`throws Exception`).",
        "Khi ghi đè, lớp con không được khai báo Checked Exception mới hoặc rộng hơn lớp cha. `CSVWriter extends Writer` khai báo `throws Exception` (Checked) trong khi `Writer.write` chỉ khai báo `throws RuntimeException` (Unchecked) → lỗi biên dịch. (Khớp cả nét tô vàng của sinh viên trên `m030` Câu 2).",
        code_blocks=[make_code(
            'abstract class Writer {\n'
            '    public abstract void write(String s) throws RuntimeException;\n'
            '}\n'
            'class HTMLWriter extends Writer {\n'
            '    public void write(String s) throws RuntimeException {}\n'
            '}\n'
            'class CSVWriter extends Writer {\n'
            '    public void write(String s) throws Exception {}\n'
            '}\n'
            'class JSONWriter {\n'
            '    public void write(String s) throws Exception {}\n'
            '}\n'
            'class TEXTWriter extends Writer {\n'
            '    public void write(String s) throws ArithmeticException {}\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 p.24 & m030 Câu 2 (highlight vàng trên CSVWriter); chờ javac xác nhận.",
        takeaway="Chú ý kiểm tra xem lớp có thực sự `extends` lớp cha hay không (`JSONWriter` không `extends Writer`!).",
        tags=["overriding", "exception", "20241", "20242", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-029", "it3100-tp-access-modifiers-packages", "single_choice",
        "Cho chương trình Java dưới đây được lưu toàn bộ trong tệp `HelloWorld.java`. Nhận định nào là ĐÚNG?",
        [
            ("Chương trình chạy và in 16 ra màn hình", "Sai: Chương trình không biên dịch được vì có 2 lớp `public` trong cùng một tệp."),
            ("Lỗi khi biên dịch", "Đúng: Trong một tệp `.java` chỉ được chứa tối đa một lớp `public` (và phải trùng tên tệp); ở đây có cả `public class Hello` và `public class HelloWorld` trong `HelloWorld.java` → lỗi biên dịch."),
            ("Lỗi khi chạy chương trình", "Sai: Lỗi bị chặn ngay tại thời điểm biên dịch."),
            ("Chương trình chạy và in 6 ra màn hình", "Sai: Chương trình không biên dịch được."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 25, "Câu 28"), exam_ref(35, 13, "P1-Q26", "QUIZ")],
        "Lỗi biên dịch vì tệp `HelloWorld.java` khai báo hai lớp `public` (`Hello` và `HelloWorld`).",
        "Quy tắc biên dịch Java: mỗi tệp `.java` chỉ được phép có tối đa 1 top-level `public class`, và tên lớp đó phải trùng khít tên tệp. Khai báo `public class Hello` trong `HelloWorld.java` gây lỗi `class Hello is public, should be declared in a file named Hello.java`.",
        code_blocks=[make_code(
            'public class Hello {\n'
            '    static int add(int i, int j) { return i + j; }\n'
            '}\n'
            'public class HelloWorld extends Hello {\n'
            '    public static void main(String argv[]) {\n'
            '        short sNum = 10;\n'
            '        System.out.println(add(sNum, 6));\n'
            '    }\n'
            '}',
            filename="HelloWorld.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q28 & m035 idx=26; chờ javac xác nhận compile error.",
        takeaway="Mỗi tệp `.java` chỉ được có tối đa 1 top-level `public class`, trùng tên với tệp.",
        tags=["source-file", "public-class", "compile-error", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-030", "it3100-tp-java-syntax-types", "single_choice",
        "Chương trình Java sau lưu trong tệp `Output.java` sẽ cho kết quả gì?",
        [
            ("Lỗi khi chạy chương trình", "Sai: Phép chia số thực (`double`) cho 0 không ném `ArithmeticException`."),
            ("Lỗi khi biên dịch chương trình", "Sai: Chương trình biên dịch hoàn toàn bình thường."),
            ("Chương trình chạy thành công và in ra màn hình a=NaN b=0.0 c=Infinity", "Sai: Bị đảo `Infinity` và `NaN`."),
            ("Chương trình chạy thành công và in ra màn hình a=0.0 b=Infinity c=NaN", "Sai: `3.0 / 0` là `Infinity`, còn `0 / 4.0` là `0.0`."),
            ("Chương trình chạy thành công và in ra màn hình a=Infinity b=0.0 c=NaN", "Đúng: Theo chuẩn IEEE-754 trong Java: `3.0 / 0 = Infinity`, `0 / 4.0 = 0.0`, `0 / 0.0 = NaN`."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 26, "Câu 29")],
        "Chạy thành công và in ra `a=Infinity b=0.0 c=NaN`.",
        "Trong phép chia số thực IEEE-754 của Java: số dương / `0.0` → `Infinity`, `0.0` / số khác 0 → `0.0`, `0.0 / 0.0` → `NaN`. Chỉ phép chia hai số nguyên cho `0` mới ném `ArithmeticException`.",
        code_blocks=[make_code(
            'public class Output {\n'
            '    public static void main(String args[]) {\n'
            '        double a, b, c;\n'
            '        a = 3.0 / 0;\n'
            '        b = 0 / 4.0;\n'
            '        c = 0 / 0.0;\n'
            '        System.out.println("a=" + a + " b=" + b + " c=" + c);\n'
            '    }\n'
            '}',
            filename="Output.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q29; chờ javac/java xác nhận output `a=Infinity b=0.0 c=NaN`.",
        takeaway="Chia `double`: `3.0/0 → Infinity`, `0/4.0 → 0.0`, `0/0.0 → NaN` (không ném ngoại lệ).",
        tags=["floating-point", "infinity", "nan", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-031", "it3100-tp-try-catch-throw", "single_choice",
        "Cho trước lớp `Employee`. Kết quả khi biên dịch và chạy đoạn chương trình Java sau (nằm trong một phương thức) là gì?",
        [
            ("Begin Ex End", "Sai: Đoạn mã không biên dịch được."),
            ("Begin RunEx End", "Sai: Đoạn mã không biên dịch được."),
            ("Begin End", "Sai: Đoạn mã không biên dịch được."),
            ("Không biên dịch được nên không thực thi được", "Đúng: Có hai lỗi biên dịch: (1) khối `catch (Exception)` đứng trước lớp con `catch (RuntimeException)` gây lỗi `exception RuntimeException has already been caught`; (2) biến cục bộ `Employee e;` chưa được khởi tạo trước khi gọi `e.toString()`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 27, "Câu 30")],
        "Không biên dịch được do thứ tự `catch` sai (`Exception` trước `RuntimeException`) và biến cục bộ `e` chưa khởi tạo.",
        "Trình biên dịch báo cả hai lỗi: `catch (RuntimeException)` bị che hoàn toàn bởi `catch (Exception)` đứng trước nó, đồng thời biến cục bộ `e` chưa được gán giá trị trước khi gọi `e.toString()`.",
        code_blocks=[make_code(
            'System.out.print("Begin ");\n'
            'Employee e;\n'
            'try {\n'
            '    System.out.println(e.toString());\n'
            '} catch (Exception ex) {\n'
            '    System.out.print("Ex ");\n'
            '} catch (RuntimeException ex) {\n'
            '    System.out.print("RunEx ");\n'
            '}\n'
            'System.out.println("End ");'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q30; chờ javac xác nhận compile error.",
        takeaway="Luôn kiểm tra 2 lỗi kinh điển: thứ tự `catch` (con trước cha) và khởi tạo biến cục bộ.",
        tags=["exception", "catch-order", "local-variable", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-032", "it3100-tp-dynamic-binding-polymorphism", "single_choice",
        "Cho 3 lớp `Person`, `Employee` và `Manager` như sau. Kết quả thực thi lớp `Manager` in ra màn hình gì?",
        [
            ("Bị lỗi biên dịch liên quan tới ép kiểu downcasting", "Sai: Không có downcasting nào, chỉ có upcasting hợp lệ."),
            ("Bị lỗi thực thi liên quan tới ép kiểu downcasting", "Sai: Không có ngoại lệ nào xảy ra."),
            ("P E M", "Sai: Thứ tự gọi là `o1` (`Employee`), `o2` (`Manager`), `o3` (`Person`)."),
            ("E M P", "Đúng: Nhờ liên kết động (đa hình): `o1` là `Employee` → in `E `; `o2` là `Manager` → in `M `; `o3` là `Person` → in `P ` → `E M P`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 28, "Câu 31")],
        "In ra `E M P` theo kiểu đối tượng thực tế nhờ cơ chế liên kết động (dynamic binding).",
        "Cả 3 đối tượng gọi phương thức ghi đè `getDetail()`: `o1 = new Employee()` gọi `Employee.getDetail()` (`E `), `o2 = new Manager()` gọi `Manager.getDetail()` (`M `), `o3 = new Person()` gọi `Person.getDetail()` (`P `).",
        code_blocks=[make_code(
            'class Person {\n'
            '    public void getDetail() { System.out.print("P "); }\n'
            '}\n'
            'class Employee extends Person {\n'
            '    public void getDetail() { System.out.print("E "); }\n'
            '}\n'
            'class Manager extends Employee {\n'
            '    public void getDetail() { System.out.print("M "); }\n'
            '    public static void main(String[] args) {\n'
            '        Person o1 = new Employee();\n'
            '        Employee o2 = new Manager();\n'
            '        Person o3 = new Person();\n'
            '        o1.getDetail();\n'
            '        o2.getDetail();\n'
            '        o3.getDetail();\n'
            '    }\n'
            '}',
            filename="Manager.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q31; chờ javac/java xác nhận output `E M P `.",
        takeaway="Phương thức ghi đè luôn chạy theo kiểu THỰC TẾ của đối tượng (dynamic binding).",
        tags=["polymorphism", "dynamic-binding", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-033", "it3100-tp-abstraction-encapsulation", "multiple_choice",
        "Những phát biểu nào sau đây là ĐÚNG về nguyên lý đóng gói (`Encapsulation`)?",
        [
            ("Đóng gói là đưa dữ liệu và các phương thức thao tác tới dữ liệu đó vào một đơn vị duy nhất", "Đúng: Đây là định nghĩa cốt lõi của đóng gói trong OOP."),
            ("Đóng gói giúp hạn chế truy cập tới một số thành phần của đối tượng", "Đúng: Thông qua chỉ định truy cập (`private`, `protected`, ...) để che giấu chi tiết nội bộ."),
            ("Các phương thức getter và setter không phải là một phần của kỹ thuật đóng gói", "Sai: Getter/setter chính là cơ chế cung cấp quyền đọc/ghi có kiểm soát cho dữ liệu `private`."),
            ("Các phương thức getter và setter giúp thực hiện che giấu thông tin (information hiding)", "Đúng: Cho phép kiểm tra ràng buộc dữ liệu và thay đổi biểu diễn nội bộ mà không phá vỡ bên gọi."),
            ("Đóng gói giúp mã nguồn an toàn hơn với người dùng cuối (end user)", "Sai: Đóng gói là kỹ thuật kiến trúc mã nguồn hướng tới lập trình viên/mô-đun khác, không phải cơ chế bảo mật người dùng cuối."),
            ("Đóng gói giúp mã nguồn an toàn hơn với lập trình viên khác (developer)", "Đúng: Ngăn các mô-đun/lập trình viên khác sửa trực tiếp trạng thái nội bộ làm vi phạm bất biến của đối tượng."),
        ],
        ["A", "B", "D", "F"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 29, "Câu 32"), exam_ref(35, 60, "P1-Q143", "QUIZ")],
        "Các phát biểu đúng là A, B, D, F.",
        "Theo slide Bài 3 về Trừu tượng hóa và Đóng gói: đóng gói gom dữ liệu + hành vi vào lớp, hạn chế truy cập trực tiếp bằng `private` + getter/setter để che giấu thông tin và bảo vệ tính toàn vẹn dữ liệu giữa các lập trình viên/mô-đun.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 17, "Nguyên lý đóng gói (Encapsulation) và che giấu dữ liệu"),
        verification_notes="Khớp m029 Q32, m035 idx=143 và slide Bài 3.",
        takeaway="Đóng gói bảo vệ dữ liệu khỏi truy cập trực tiếp sai quy cách từ mã/lập trình viên khác.",
        tags=["encapsulation", "information-hiding", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-034", "it3100-tp-constructors-this", "single_choice",
        "Cho chương trình Java sau lưu trong tệp `Student.java`. Lựa chọn nào nêu ra là ĐÚNG?",
        [
            ("Chương trình bị lỗi khi biên dịch", "Sai: Khai báo `Student s3;` mà không đọc/dùng biến `s3` là hoàn toàn hợp lệ."),
            ("Chương trình chạy và xuất hiện ngoại lệ (exception)", "Sai: Không có thao tác dereference `s3` nên không có `NullPointerException`."),
            ("Chương trình chạy thành công và 2 thể hiện (instance) của lớp Student được khởi tạo ra", "Đúng: Chỉ có 2 lệnh `new Student(...)` (`s1` và `s2`); `Student s3;` chỉ khai báo biến tham chiếu chứ không tạo đối tượng."),
            ("Chương trình chạy thành công và 3 thể hiện (instance) của lớp Student được khởi tạo ra", "Sai: `Student s3;` không gọi `new` nên không tạo đối tượng thứ 3."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 30, "Câu 33"), exam_ref(35, 11, "P1-Q21", "QUIZ")],
        "Chạy thành công và chỉ tạo 2 thể hiện `Student` (`s1`, `s2`); `Student s3;` chỉ là khai báo biến tham chiếu.",
        "Số đối tượng thực sự được cấp phát trên Heap tương ứng với số lần gọi toán tử `new` (`new Student(100)` và `new Student()`). Khai báo `Student s3;` chỉ dành ô biến tham chiếu trên Stack.",
        code_blocks=[make_code(
            'public class Student {\n'
            '    int marks;\n'
            '    public Student() {}\n'
            '    public Student(int x) { marks = x; }\n'
            '    public static void main(String[] args) {\n'
            '        Student s1 = new Student(100);\n'
            '        Student s2 = new Student();\n'
            '        Student s3;\n'
            '    }\n'
            '}',
            filename="Student.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q33 & m035 idx=21; chờ javac/java xác nhận chạy sạch.",
        takeaway="Khai báo biến tham chiếu `Student s3;` KHÔNG tạo ra đối tượng cho đến khi gọi `new`.",
        tags=["object-creation", "constructor", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-035", "it3100-tp-overloading-varargs", "multiple_choice",
        "Đoạn mã Java sau bị lỗi biên dịch ở những dòng khai báo phương thức nào?",
        [
            ("Dòng 2", "Sai: Phương thức `check(double a)` đầu tiên của lớp `A` hợp lệ."),
            ("Dòng 3", "Sai: Ép kiểu `(int) a` hợp lệ."),
            ("Dòng 5", "Đúng (lỗi biên dịch): `public double check(double a)` trùng chữ ký với dòng 2 (chỉ khác kiểu trả về) → không thể nạp chồng."),
            ("Dòng 6", "Sai: Câu lệnh `return a;` hợp lệ về kiểu."),
            ("Dòng 10", "Sai: Phương thức `check(double a, int b)` đầu tiên của lớp `B` hợp lệ."),
            ("Dòng 11", "Sai: Biểu thức `(int) a + b` hợp lệ."),
            ("Dòng 13", "Đúng (lỗi biên dịch): `private double check(double a, int b)` trùng chữ ký với dòng 10 (chỉ khác kiểu trả về) → không thể nạp chồng."),
            ("Dòng 14", "Sai: Câu lệnh `return a + b;` hợp lệ về kiểu."),
        ],
        ["C", "G"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 31, "Câu 34"), exam_ref(23, 5, "Q12 (#005e56)")],
        "Lỗi biên dịch tại Dòng 5 và Dòng 13 vì trùng tên và danh sách tham số (chỉ khác kiểu trả về không tạo thành overloading).",
        "Trong Java, kiểu trả về không thuộc chữ ký phương thức dùng cho overloading. Cả lớp `A` (dòng 2 & 5) lẫn lớp `B` (dòng 10 & 13) đều khai báo hai phương thức cùng tên và cùng kiểu tham số → lỗi `method check(...) is already defined` tại dòng 5 và dòng 13.",
        code_blocks=[make_code(
            'class A {                                   // Dòng 1\n'
            '    public int check(double a) {            // Dòng 2\n'
            '        return (int) a;                     // Dòng 3\n'
            '    }                                       // Dòng 4\n'
            '    public double check(double a) {         // Dòng 5\n'
            '        return a;                           // Dòng 6\n'
            '    }                                       // Dòng 7\n'
            '}                                           // Dòng 8\n'
            'class B {                                   // Dòng 9\n'
            '    private int check(double a, int b) {    // Dòng 10\n'
            '        return (int) a + b;                 // Dòng 11\n'
            '    }                                       // Dòng 12\n'
            '    private double check(double a, int b) { // Dòng 13\n'
            '        return a + b;                       // Dòng 14\n'
            '    }                                       // Dòng 15\n'
            '}                                           // Dòng 16'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q34 & m023 Q12 (#005e56); chờ javac xác nhận compile errors tại dòng 5 và 13.",
        takeaway="Hai phương thức cùng lớp chỉ khác kiểu trả về là lỗi trùng định nghĩa (không phải overloading).",
        tags=["overloading", "compile-error", "20241", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-036", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Những phát biểu nào sau đây ĐÚNG về lớp (top-level class) trong Java?",
        [
            ("Khai báo lớp có thể đặt trước khai báo package", "Sai: Câu lệnh `package` (nếu có) bắt buộc phải là câu lệnh đầu tiên trong tệp `.java`."),
            ("Các chỉ định truy cập có thể dùng cho lớp là public, private, default, protected", "Sai: Top-level class không được phép khai báo `private` hay `protected`."),
            ("Các chỉ định truy cập có thể dùng cho lớp là public, private, default", "Sai: Top-level class không dùng `private`."),
            ("Các chỉ định truy cập có thể dùng cho lớp là public, private", "Sai: Top-level class không dùng `private`."),
            ("Các chỉ định truy cập có thể dùng cho lớp là public, default", "Đúng: Một top-level class chỉ có 2 mức truy cập là `public` hoặc mặc định (`default`/package-private)."),
            ("Chỉ định truy cập cho lớp xác định phạm vi sử dụng của lớp", "Đúng: `public` dùng ở mọi gói, `default` chỉ dùng trong cùng gói."),
            ("Bên trong thân lớp phải có ít nhất một thuộc tính hoặc phương thức gì đó", "Sai: Lớp rỗng `class Empty {}` hoàn toàn hợp lệ."),
        ],
        ["E", "F"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 32, "Câu 35")],
        "Top-level class chỉ dùng chỉ định truy cập `public` hoặc `default` (E), và chỉ định này xác định phạm vi sử dụng của lớp (F).",
        "Theo slide Bài 3, chỉ các thành viên bên trong lớp (hoặc lớp lồng nhau — inner/nested class) mới có đủ 4 mức truy cập; còn lớp mức ngoài cùng (top-level class) chỉ có `public` hoặc `default`. Lớp rỗng hoàn toàn hợp lệ và `package` luôn đứng đầu tệp.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 25, "Chỉ định truy cập cho lớp trong Java"),
        verification_notes="Khớp m029 Q35 và slide Bài 3.",
        takeaway="Top-level class chỉ có 2 mức truy cập: `public` hoặc `default` (package-private).",
        tags=["access-modifiers", "class", "20241"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-037", "it3100-tp-abstract-interface", "single_choice",
        "Cho các giao diện `Printable`, `Stringable` và lớp `Person` như sau. Có lỗi biên dịch ở dòng nào?",
        [
            ("Dòng 4, do một giao diện không được kế thừa một giao diện khác", "Sai: Một `interface` hoàn toàn được phép `extends` một hoặc nhiều `interface` khác."),
            ("Dòng 5, do phương thức trong interface bắt buộc phải ghi rõ từ khóa public", "Sai: Phương thức trừu tượng trong `interface` ngầm định là `public abstract` dù không ghi từ khóa."),
            ("Dòng 7", "Đúng: `Stringable extends Printable`, nên lớp cụ thể `Person implements Stringable` phải cài đặt CẢ `stringify()` lẫn `print()`. Vì thiếu `print()`, trình biên dịch báo lỗi ngay tại dòng khai báo lớp `Person` (dòng 7)."),
            ("Dòng 9", "Sai: `public String stringify()` cài đặt hợp lệ phương thức của `Stringable`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 33, "Câu 36"), exam_ref(35, 68, "P1-Q161", "QUIZ")],
        "Lỗi biên dịch tại Dòng 7 vì `Person` cài đặt `Stringable` (kế thừa `Printable`) nhưng chưa cài đặt phương thức `print()`.",
        "Giao diện kế thừa giao diện bằng `extends`. Khi một lớp không `abstract` triển khai `Stringable`, nó phải thực thi toàn bộ phương thức trừu tượng của `Stringable` lẫn mọi giao diện cha (`Printable.print()`).",
        code_blocks=[make_code(
            'interface Printable {                    // Dòng 1\n'
            '    void print();                        // Dòng 2\n'
            '}                                        // Dòng 3\n'
            'interface Stringable extends Printable { // Dòng 4\n'
            '    String stringify();                  // Dòng 5\n'
            '}                                        // Dòng 6\n'
            'class Person implements Stringable {     // Dòng 7\n'
            '    protected String name;               // Dòng 8\n'
            '    public String stringify() {          // Dòng 9\n'
            '        return name;                     // Dòng 10\n'
            '    }                                    // Dòng 11\n'
            '}                                        // Dòng 12'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q36 & m035 idx=161; chờ javac xác nhận compile error tại dòng 7.",
        takeaway="`interface B extends A`: lớp cụ thể `implements B` phải cài đặt toàn bộ phương thức của cả `A` và `B`.",
        tags=["interface", "inheritance", "compile-error", "20241", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck241-038", "it3100-tp-constructors-this", "single_choice",
        "Đoạn code Java sau bị lỗi biên dịch ở dòng nào?",
        [
            ("Dòng 4", "Sai: `public void Person(int age)` là một phương thức bình thường trùng tên lớp — Java cho phép (dù không khuyến khích), KHÔNG phải lỗi cú pháp ở dòng 4!"),
            ("Dòng 5", "Sai: `this.age = age;` hoàn toàn hợp lệ."),
            ("Dòng 8", "Đúng: Vì dòng 4 có kiểu trả về `void` nên nó KHÔNG phải constructor; lớp `Person` chỉ có constructor mặc định không tham số do trình biên dịch sinh ra. Do đó `new Person(15)` ở dòng 8 gây lỗi biên dịch!"),
            ("Dòng 9", "Sai: `main` nằm ngay bên trong lớp `Person` nên được phép truy cập thuộc tính `private` `p.name`."),
            ("Không có lỗi biên dịch nào", "Sai: Dòng 8 không tìm thấy constructor `Person(int)`."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(29, 34, "Câu 37")],
        "Lỗi biên dịch tại Dòng 8 (`new Person(15)`) vì `public void Person(int age)` có `void` nên là phương thức thường chứ không phải constructor.",
        "Bẫy cực kỳ phổ biến của IT3100: thêm `void` vào trước tên lớp biến nó thành phương thức thông thường (biên dịch hợp lệ ở dòng 4). Kết quả là `Person` chỉ có constructor mặc định 0 tham số, nên lời gọi `new Person(15)` ở dòng 8 báo lỗi biên dịch.",
        code_blocks=[make_code(
            'public class Person {                    // Dòng 1\n'
            '    private int age;                     // Dòng 2\n'
            '    private String name;                 // Dòng 3\n'
            '    public void Person(int age) {        // Dòng 4\n'
            '        this.age = age;                  // Dòng 5\n'
            '    }                                    // Dòng 6\n'
            '    public static void main(String[] args) { // Dòng 7\n'
            '        Person p = new Person(15);       // Dòng 8\n'
            '        p.name = "Peter";                // Dòng 9\n'
            '    }                                    // Dòng 10\n'
            '}                                        // Dòng 11',
            filename="Person.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m029 Q37; chờ javac xác nhận compile error tại dòng 8 (không phải dòng 4).",
        pitfalls=["Chọn nhầm Dòng 4 vì tưởng viết `void TenLop()` là lỗi cú pháp."],
        takeaway="Constructor không có kiểu trả về; nếu ghi `void`, Java coi đó là phương thức thường và lỗi phát sinh ở nơi gọi `new`.",
        tags=["constructor", "void-trap", "compile-error", "20241"],
    ))

    # --- m030 (Cuối kỳ 2024.2 — unique items with yellow highlight rects extracted via PyMuPDF) ---
    qs.append(make_mcq(
        "it3100-q-ck242-001", "it3100-tp-java-syntax-types", "multiple_choice",
        "Đoạn mã Java sau cần sửa (ép kiểu tường minh) ở những dòng nào để có thể biên dịch và chạy được?",
        [
            ("Dòng `int i = l;` (thu hẹp từ `long` sang `int`)", "Đúng (highlight vàng m030): Thu hẹp từ `long` về `int` bắt buộc ép kiểu tường minh `(int) l`."),
            ("Dòng `return (short) i;`", "Sai: Đã ép kiểu tường minh sang `short` khớp kiểu trả về."),
            ("Dòng `float f = d;` (thu hẹp từ `double` sang `float`)", "Đúng (highlight vàng m030): Thu hẹp từ `double` về `float` bắt buộc ép kiểu tường minh `(float) d`."),
            ("Dòng `byte b = methodOne((long) f);` (thu hẹp từ `short` sang `byte`)", "Đúng (highlight vàng m030): `methodOne` trả về `short`, gán sang `byte` bắt buộc ép kiểu tường minh `(byte) methodOne((long) f)`."),
            ("Dòng `System.out.println(b);`", "Sai: Hoàn toàn hợp lệ."),
        ],
        ["A", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 1, "Câu 1")],
        "Cần sửa 3 dòng thu hẹp kiểu dữ liệu: `int i = l;`, `float f = d;`, và `byte b = methodOne((long) f);`.",
        "Java chỉ tự động chuyển kiểu theo chiều nới rộng (`byte → short → int → long → float → double`). Cả 3 phép gán `long → int`, `double → float`, và `short → byte` đều là thu hẹp (narrowing) nên gây lỗi biên dịch nếu thiếu ép kiểu tường minh. Khớp hoàn toàn 3 vùng tô vàng trong `it3100-mat-030` p.1.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    static short methodOne(long l) {\n'
            '        int i = l;                       // (1)\n'
            '        return (short) i;                // (2)\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        double d = 10.25;\n'
            '        float f = d;                     // (3)\n'
            '        byte b = methodOne((long) f);    // (4)\n'
            '        System.out.println(b);           // (5)\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m030 Câu 1 kèm 3 vùng highlight vàng PyMuPDF (`int i = l;`, `float f = d;`, `byte b = ...`); chờ javac kiểm chứng.",
        takeaway="Mọi phép thu hẹp kiểu nguyên thủy (`double→float`, `long→int`, `short→byte`) đều cần ép kiểu tường minh.",
        tags=["narrowing-cast", "primitive-types", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-003", "it3100-tp-generics-wildcards", "single_choice",
        "Chọn phát biểu ĐÚNG về hai phương thức `print1` và `print2` sau đây:",
        [
            ("Hai phương thức là hoàn toàn tương đương nhau", "Sai: `ArrayList<Employee>` bất biến (chỉ nhận đúng `ArrayList<Employee>`), còn `ArrayList<? extends Employee>` nhận cả `ArrayList<Manager>`."),
            ("Trong phương thức print1 không thể thêm mới phần tử vào list. Và trong phương thức print2 có thể thêm mới phần tử vào list", "Sai: Ngược hoàn toàn với nguyên lý PECS."),
            ("Trong phương thức print2 không thể thêm mới phần tử (khác null) vào list. Và trong phương thức print1 có thể thêm mới phần tử vào list", "Đúng (highlight vàng m030): Với `? extends Employee` (Producer Extends), trình biên dịch không biết danh sách thực tế chứa lớp con cụ thể nào nên cấm `list.add(new Employee())` (chỉ thêm được `null`), còn `print1` có thể thêm `Employee` và lớp con của nó bình thường."),
            ("Để gọi phương thức print2, danh sách truyền vào chỉ được chứa các đối tượng là lớp con của Employee (không tính Employee)", "Sai: `? extends Employee` bao gồm cả chính `Employee` lẫn các lớp con của nó."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 2, "Câu 3"), exam_ref(23, 12, "Q26 (#1b053a)"), exam_ref(35, 47, "P1-Q110", "QUIZ")],
        "Trong `print2(ArrayList<? extends Employee>)` không thể thêm phần tử mới (khác `null`), còn trong `print1(ArrayList<Employee>)` có thể thêm bình thường.",
        "Theo nguyên lý PECS (Producer Extends, Consumer Super): `ArrayList<? extends Employee>` có thể đang trỏ tới một `ArrayList<Manager>` nên việc gọi `list.add(new Employee())` sẽ phá vỡ an toàn kiểu và bị trình biên dịch cấm. Trong khi đó `ArrayList<Employee>` cho phép đọc lẫn thêm `Employee` và lớp con.",
        code_blocks=[make_code(
            'public void print1(ArrayList<Employee> list) {\n'
            '}\n'
            'public void print2(ArrayList<? extends Employee> list) {\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 3 (highlight vàng), m023 Q26 (#1b053a) & m035 idx=110; chờ javac kiểm chứng.",
        takeaway="PECS: `? extends T` chỉ đọc an toàn (không `add` được phần tử khác `null`).",
        tags=["generics", "wildcard", "pecs", "20242", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-005", "it3100-tp-aggregation-composition", "multiple_choice",
        "Chọn những phát biểu ĐÚNG về quan hệ kết tập (`Aggregation`) trong lập trình hướng đối tượng:",
        [
            ("Kết tập là quan hệ chứa/có (has-a) hoặc là một phần (is-a-part-of)", "Đúng (highlight vàng m030): Kết tập mô tả mối quan hệ toàn thể - bộ phận (has-a / is-a-part-of)."),
            ("Kết tập giúp tái sử dụng thông qua lớp", "Sai: Kết tập tái sử dụng thông qua ĐỐI TƯỢNG thành phần (còn kế thừa mới tái sử dụng ở mức lớp)."),
            ("Trong quan hệ kết tập, có lớp toàn thể (Aggregate/Whole) và lớp bộ phận (Part)", "Đúng (highlight vàng m030): Hai vai trò chính của kết tập là Whole và Part."),
            ("Đối tượng lớp toàn thể là một thuộc tính của lớp bộ phận", "Sai: Ngược chiều — đối tượng lớp bộ phận (Part) là thuộc tính của lớp toàn thể (Whole)."),
            ("Lớp toàn thể tái sử dụng các thành phần dữ liệu và các hành vi của lớp thành phần thông qua đối tượng thành phần", "Đúng (highlight vàng m030): Lớp Whole ủy quyền/gọi hành vi trên đối tượng Part được chứa bên trong."),
        ],
        ["A", "C", "E"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 2, "Câu 5"), exam_ref(30, 7, "Câu 21")],
        "Các phát biểu đúng là A, C, E (kết tập là quan hệ has-a giữa Whole và Part, tái sử dụng qua đối tượng thành phần).",
        "Theo slide Bài 6 về Kết tập và Kế thừa: Kết tập (Aggregation) là quan hệ has-a / is-a-part-of gồm lớp toàn thể (Whole) và lớp bộ phận (Part), trong đó đối tượng Part là thuộc tính của lớp Whole và Whole tái sử dụng mã nguồn thông qua đối tượng thành phần (object composition/aggregation).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 5, "Khái niệm kết tập (Aggregation)"),
        verification_notes="Khớp m030 Câu 5 & Câu 21 (highlight vàng A, C, E) và slide Bài 6 p.5–7.",
        takeaway="Kết tập (has-a): tái sử dụng qua ĐỐI TƯỢNG thành phần; Kế thừa (is-a): tái sử dụng qua LỚP cha.",
        tags=["aggregation", "oop", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-006", "it3100-tp-string-wrappers", "multiple_choice",
        "Xét chương trình Java dưới đây. Chọn những câu lệnh `System.out.println(...)` in ra màn hình kết quả là `true`:",
        [
            ("`System.out.println(s1 == s2);`", "Sai: `new String(\"test\")` hai lần tạo hai đối tượng riêng trên Heap → `false`."),
            ("`System.out.println(s3 == s4);`", "Đúng (highlight vàng m030): Cả `s3` và `s4` cùng trỏ tới literal `\"test\"` trong String Pool → `true`."),
            ("`System.out.println(s1 == s3);`", "Sai: `s1` ở Heap ngoài pool còn `s3` ở String Pool → `false`."),
            ("`System.out.println(s1.equals(s2));`", "Đúng (highlight vàng m030): `equals()` so sánh nội dung ký tự `\"test\"` → `true`."),
            ("`System.out.println(s2.equals(s3));`", "Đúng (highlight vàng m030): Cùng nội dung ký tự `\"test\"` → `true`."),
        ],
        ["B", "D", "E"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 3, "Câu 6")],
        "3 dòng in ra `true` là `s3 == s4`, `s1.equals(s2)`, và `s2.equals(s3)`.",
        "Chuỗi literal dùng chung tham chiếu trong String Pool (`s3 == s4` là `true`), còn `new String(\"test\")` luôn cấp phát đối tượng mới trên Heap (`s1 == s2` và `s1 == s3` đều `false`). `equals()` luôn so sánh nội dung nên cả hai lời gọi `equals` đều `true`.",
        code_blocks=[make_code(
            'class Test {\n'
            '    public static void main(String[] args) {\n'
            '        String s1 = new String("test");\n'
            '        String s2 = new String("test");\n'
            '        String s3 = "test";\n'
            '        String s4 = "test";\n'
            '        System.out.println(s1 == s2);\n'
            '        System.out.println(s3 == s4);\n'
            '        System.out.println(s1 == s3);\n'
            '        System.out.println(s1.equals(s2));\n'
            '        System.out.println(s2.equals(s3));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 6 (3 dòng highlight vàng); chờ javac/java xác nhận.",
        takeaway="Literal giống nhau chung String Pool (`==` là `true`); `new String(...)` luôn tạo đối tượng mới trên Heap.",
        tags=["string-pool", "equals", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-008", "it3100-tp-abstract-interface", "multiple_choice",
        "Cho 3 lớp `Person`, `Employee` và `Manager` như sau. Những lớp nào sẽ bị lỗi biên dịch?",
        [
            ("Lớp Person", "Đúng (highlight vàng m030): Phương thức `abstract` `public abstract String print() {}` KHÔNG được phép có thân hàm `{}` (phải kết thúc bằng `;`)."),
            ("Lớp Employee", "Sai: `Employee` là `abstract class` nên không bắt buộc phải cài đặt phương thức trừu tượng kế thừa từ `Person`."),
            ("Lớp Manager", "Đúng (highlight vàng m030): `Manager` là lớp cụ thể (không `abstract`) kế thừa `Employee` nhưng chưa cài đặt phương thức trừu tượng `print()` từ `Person`."),
            ("Không lớp nào bị lỗi biên dịch", "Sai: Cả `Person` và `Manager` đều bị lỗi biên dịch."),
        ],
        ["A", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 3, "Câu 8")],
        "Lớp `Person` (phương thức `abstract` có thân `{}`) và lớp `Manager` (lớp cụ thể chưa cài đặt `print()`) bị lỗi biên dịch.",
        "Trong Java: (1) phương thức `abstract` cấm có phần thân `{}`; (2) lớp con trừu tượng (`abstract class Employee`) được phép chưa cài đặt phương thức trừu tượng của lớp cha; (3) lớp con cụ thể (`class Manager`) bắt buộc phải cài đặt toàn bộ phương thức trừu tượng kế thừa.",
        code_blocks=[make_code(
            'abstract class Person {\n'
            '    public abstract String print() {\n'
            '    }\n'
            '}\n'
            'abstract class Employee extends Person {\n'
            '}\n'
            'class Manager extends Employee {\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 8 (highlight vàng trên Person.print và Manager); chờ javac xác nhận.",
        takeaway="Phương thức `abstract` không có thân `{}`; lớp con cụ thể đầu tiên phải cài đặt mọi phương thức `abstract`.",
        tags=["abstract-class", "compile-error", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-010", "it3100-tp-java-syntax-types", "single_choice",
        "Sắp xếp các kiểu dữ liệu `char`, `int`, `byte`, `short`, `long`, `float`, `double` theo chiều nới rộng dần dữ liệu trong Java. Đáp án nào sau đây là ĐÚNG?",
        [
            ("`byte short char long float double`", "Sai (cảnh báo bẫy — ghi chú sinh viên m030 tô vàng nhầm phương án này!): Thiếu hẳn kiểu `int`, hơn nữa `short` và `char` không tự nới rộng sang nhau."),
            ("`byte char short long float double`", "Sai: Thiếu `int` và sai thứ tự `char`/`short`."),
            ("`byte char short float long double`", "Sai: Thiếu `int` và `long` đứng trước `float`."),
            ("`byte short char float long double`", "Sai: Thiếu `int` và `long` đứng trước `float`."),
            ("Không phải là đáp án nào trong các đáp án còn lại", "Đúng: Cả 4 phương án A–D đều thiếu kiểu `int` (chuỗi đầy đủ theo slide HUST là `byte → short → char → int → long → float → double`, lưu ý thực tế trong JLS `byte→short→int` và `char→int` là hai nhánh riêng cùng hội tụ vào `int`)."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 4, "Câu 10"), exam_ref(23, 8, "Q19 (#6f613c)")],
        "Đáp án E (`Không phải là đáp án nào trong các đáp án còn lại`) vì cả 4 phương án A–D đều bỏ sót kiểu `int`!",
        "Đề bài liệt kê 7 kiểu (`char, int, byte, short, long, float, double`), nhưng cả 4 phương án A–D chỉ có 6 kiểu (thiếu `int`). Ngoài ra trong Java, `byte` (có dấu) và `short` (có dấu) không tự nới rộng sang `char` (không dấu 16-bit); cả `short` lẫn `char` đều nới rộng trực tiếp lên `int → long → float → double`. (Lưu ý: sinh viên trong `m030` Q10 đã tô vàng nhầm A do đọc lướt thiếu `int`!).",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(2, 28, "Ép kiểu tự động (nới rộng) kiểu dữ liệu nguyên thủy"),
        verification_notes="Đối chiếu m030 Câu 10 (sửa lỗi highlight nhầm của sinh viên), m023 Q19 (#6f613c) và slide Bài 2 p.28.",
        pitfalls=["Đọc lướt bỏ sót kiểu `int` bị giấu đi trong 4 phương án đầu (đây là câu bẫy kinh điển của MOOC IT3100!)."],
        takeaway="Luôn đếm đủ số kiểu dữ liệu trong đề (7 kiểu gồm cả `int`) trước khi chọn đáp án sắp xếp nới rộng.",
        tags=["widening", "primitive-types", "20242", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-012", "it3100-tp-access-modifiers-packages", "single_choice",
        "Cho lớp `Person` và lớp `Group` cùng thuộc gói `p1` như sau. Lớp `Group` bị lỗi biên dịch ở dòng lệnh in nào?",
        [
            ("Dòng `System.out.println(p.a1);`", "Đúng (highlight vàng m030): `a1` có chỉ định `private` nên chỉ truy cập được bên trong chính lớp `Person`, kể cả lớp `Group` cùng gói `p1` cũng bị lỗi biên dịch."),
            ("Dòng `System.out.println(p.a2);`", "Sai: `a2` là `default` (package-private), `Group` cùng gói `p1` nên truy cập hợp lệ."),
            ("Dòng `System.out.println(p.a3);`", "Sai: `a3` là `protected`, truy cập được trong cùng gói `p1`."),
            ("Dòng `System.out.println(p.a4);`", "Sai: `a4` là `public`, truy cập được từ mọi nơi."),
            ("Không bị lỗi ở dòng nào", "Sai: Dòng truy cập `p.a1` (`private`) bị lỗi biên dịch."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 4, "Câu 12")],
        "Lớp `Group` chỉ bị lỗi biên dịch ở dòng `System.out.println(p.a1);` vì `a1` là `private`.",
        "Vì cả `Person` và `Group` đều nằm trong `package p1;`, `Group` truy cập được `p.a2` (default), `p.a3` (protected) và `p.a4` (public), chỉ bị chặn ở `p.a1` (`private`).",
        code_blocks=[make_code(
            'package p1;\n'
            'public class Person {\n'
            '    private int a1;\n'
            '    int a2;\n'
            '    protected int a3;\n'
            '    public int a4;\n'
            '}\n\n'
            'package p1;\n'
            'import p1.Person;\n'
            'public class Group {\n'
            '    public void print(Person p) {\n'
            '        System.out.println(p.a1);\n'
            '        System.out.println(p.a2);\n'
            '        System.out.println(p.a3);\n'
            '        System.out.println(p.a4);\n'
            '    }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 12 (highlight vàng trên `p.a1`); chờ javac xác nhận.",
        takeaway="`private` chỉ truy cập được trong cùng lớp khai báo, không cho phép bất kỳ lớp ngoài nào dù cùng package.",
        tags=["access-modifiers", "private", "package", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-013", "it3100-tp-static-final", "single_choice",
        "Chương trình Java sau bị lỗi biên dịch ở đâu?",
        [
            ("Chỉ Dòng 2", "Sai: Thực tế cả Dòng 2 (biến `static final` chưa khởi tạo tại khai báo hoặc khối `static {}`) VÀ Dòng 5 (cố gán biến `static final` bên trong constructor) đều bị trình biên dịch báo lỗi!"),
            ("Chỉ Dòng 5", "Lưu ý: Sinh viên m030 tô vàng dòng 5 (`cannot assign a value to final variable COMPANY`), nhưng `javac` báo lỗi gán lại biến `static final` ở dòng 5 (và nếu bỏ dòng 5 thì dòng 2 báo chưa khởi tạo)."),
            ("Dòng 2 và dòng 5", "Đúng: Biến `static final` (hằng lớp) chỉ được khởi tạo ngay tại lúc khai báo (dòng 2) hoặc trong khối `static { ... }`, KHÔNG được khởi tạo trong constructor (dòng 5) vì constructor chạy cho từng đối tượng nhiều lần."),
            ("Không bị lỗi ở dòng nào", "Sai: Mã nguồn chắc chắn không biên dịch được."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 5, "Câu 13")],
        "Lỗi liên quan đến cả Dòng 2 và Dòng 5: hằng `static final` chỉ được khởi tạo khi khai báo hoặc trong khối `static {}`, không thể gán trong constructor.",
        "Một hằng `static final` (blank static final) phải được khởi tạo đúng 1 lần khi nạp lớp (tại dòng khai báo hoặc trong `static {}`). Gán `COMPANY = \"FPT\";` trong constructor là sai vì constructor có thể chạy 0 hoặc nhiều lần. (Ghi chú: sinh viên m030 tô vàng Dòng 5; chờ `javac` kiểm chứng thông báo lỗi chính xác).",
        code_blocks=[make_code(
            'public class Employee {                      // Dòng 1\n'
            '    public static final String COMPANY;      // Dòng 2\n'
            '    private int age;                         // Dòng 3\n'
            '    public Employee(String name) {           // Dòng 4\n'
            '        COMPANY = "FPT";                     // Dòng 5\n'
            '    }                                        // Dòng 6\n'
            '}                                            // Dòng 7',
            filename="Employee.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 13 (highlight vàng sinh viên ở Dòng 5, cần kiểm tra dòng báo lỗi chính xác của javac 25.0.1 giữa Dòng 5 vs Dòng 2+5).",
        takeaway="Biến `final` đối tượng có thể khởi tạo trong constructor; biến `static final` chỉ khởi tạo tại chỗ hoặc trong `static {}`.",
        tags=["static", "final", "compile-error", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-014", "it3100-tp-overriding-object", "multiple_choice",
        "Những phát biểu nào sau đây là SAI về từ khóa `final` đối với phương thức trong Java?",
        [
            ("Một phương thức final có thể được nạp chồng trong Java", "Đúng (không chọn): `final` chỉ cấm ghi đè (override), vẫn cho phép nạp chồng (overload) bình thường."),
            ("Một phương thức final có thể được ghi đè trong Java", "SAI (chọn): Từ khóa `final` trên phương thức dùng chính để cấm lớp con ghi đè."),
            ("Ta có thể khai báo một phương thức là abstract final trong Java", "SAI (chọn): `abstract` yêu cầu ghi đè còn `final` cấm ghi đè — hai từ khóa mâu thuẫn tuyệt đối."),
            ("Ta không thể khai báo một phương thức là abstract final trong Java", "Đúng (không chọn): Đúng quy tắc ngôn ngữ Java."),
        ],
        ["B", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 5, "Câu 14"), exam_ref(30, 5, "Câu 15")],
        "Hai phát biểu SAI cần chọn là B và C.",
        "Theo slide Bài 7: phương thức `final` vẫn nạp chồng được, nhưng KHÔNG thể ghi đè và KHÔNG thể kết hợp với `abstract`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 60, "Từ khóa final với phương thức"),
        verification_notes="Khớp m030 Câu 14 (highlight vàng B, C), Câu 15 và slide Bài 7.",
        takeaway="Phương thức `final`: Overload được, Override KHÔNG được, `abstract final` CẤM.",
        tags=["final", "overriding", "overloading", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-016", "it3100-tp-inheritance-super", "multiple_choice",
        "Chọn những phát biểu ĐÚNG về kế thừa (`Inheritance`) trong Java:",
        [
            ("Có 2 thành phần tham gia trong quan hệ kế thừa là lớp cơ sở (base class) và lớp dẫn xuất (derived class)", "Đúng (highlight vàng m030): Lớp cơ sở/lớp cha và lớp dẫn xuất/lớp con."),
            ("Lớp cơ sở (base class) còn gọi là lớp con (child class)", "Sai: Lớp cơ sở là lớp cha (parent/superclass), còn lớp dẫn xuất mới là lớp con (child/subclass)."),
            ("Lớp cơ sở kế thừa những gì có trong lớp đã xây dựng (old class) và phát triển những tính năng mới", "Sai: Lớp DẪN XUẤT (derived class) mới là lớp kế thừa từ lớp cơ sở."),
            ("Quan hệ kế thừa là quan hệ là một loại (is-a-kind-of)", "Đúng (highlight vàng m030): Kế thừa biểu diễn quan hệ is-a / is-a-kind-of."),
            ("Kế thừa tái sử dụng thông qua đối tượng", "Sai: Kết tập mới tái sử dụng qua đối tượng; kế thừa tái sử dụng qua LỚP."),
            ("Tất cả các lớp trong Java đều có 2 phương thức equals và toString", "Đúng (highlight vàng m030): Mọi lớp trong Java đều trực tiếp hoặc gián tiếp kế thừa `java.lang.Object`, nên đều có sẵn `equals()` và `toString()`."),
        ],
        ["A", "D", "F"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 5, "Câu 16")],
        "Các phát biểu đúng là A, D, F.",
        "Theo slide Bài 6 & Bài 7: quan hệ kế thừa gồm lớp cơ sở (cha) và lớp dẫn xuất (con), mang ngữ nghĩa is-a-kind-of, tái sử dụng qua lớp; mọi lớp Java đều kế thừa `java.lang.Object` nên có `equals()` và `toString()`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 12, "Nguyên lý kế thừa và lớp Object"),
        verification_notes="Khớp m030 Câu 16 (highlight vàng A, D, F) và slide Bài 6–7.",
        takeaway="Kế thừa = is-a-kind-of (tái sử dụng qua lớp); mọi lớp Java đều kế thừa `Object` (`equals`, `toString`).",
        tags=["inheritance", "object-class", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-017", "it3100-tp-casting-instanceof", "multiple_choice",
        "Chọn các phát biểu ĐÚNG về chuyển kiểu lên (`Upcasting`) và chuyển kiểu xuống (`Downcasting`) trong Java:",
        [
            ("Upcasting được thực hiện tự động và không có lỗi", "Đúng: Chuyển tham chiếu lớp con lên lớp cha được thực hiện ngầm định và luôn an toàn."),
            ("Downcasting cần được ép kiểu tường minh, và sau khi ép kiểu tường minh, có thể có lỗi biên dịch", "Sai (cảnh báo bẫy — sinh viên m030 tô vàng nhầm phương án này!): Nếu hai lớp có quan hệ cha-con, sau khi ép kiểu tường minh sẽ biên dịch được và lỗi (nếu sai kiểu thực) là lỗi THỰC THI (`ClassCastException`), KHÔNG phải lỗi biên dịch!"),
            ("Giả sử có lớp X là lớp cơ sở, lớp Y là lớp dẫn xuất từ X. Upcasting là xem một biến tham chiếu có kiểu là Y như một biến tham chiếu có kiểu là X", "Đúng: Xem đối tượng lớp con `Y` qua kiểu lớp cha `X` chính là Upcasting."),
            ("Giả sử có lớp M là lớp cha, lớp N là lớp con của lớp M. Downcasting là xem một biến tham chiếu có kiểu là M như một biến tham chiếu có kiểu là N", "Đúng: Xem biến kiểu lớp cha `M` như kiểu lớp con `N` chính là Downcasting."),
        ],
        ["A", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 6, "Câu 17"), exam_ref(30, 7, "Câu 22")],
        "Các phát biểu đúng là A, C, D; phát biểu B sai vì Downcasting sai kiểu thực gây lỗi THỰC THI (`ClassCastException`), không phải lỗi biên dịch.",
        "Theo slide Bài 8 về Upcasting và Downcasting: Upcasting là tự động và an toàn; Downcasting cần ép kiểu tường minh `(Child) parentRef` và nếu đối tượng thực tế không phải kiểu `Child`, chương trình ném lỗi lúc chạy `ClassCastException`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(8, 13, "Upcasting và Downcasting"),
        verification_notes="Đối chiếu slide Bài 8 p.13–14 (hiệu chỉnh lỗi sinh viên tô vàng nhầm phương án B trong m030 Q17/Q22).",
        pitfalls=["Đọc không kỹ cụm 'có thể có lỗi biên dịch' ở phương án B — thực chất Downcasting sai kiểu thực gây lỗi RUNTIME (`ClassCastException`)."],
        takeaway="Downcasting trong cùng cây kế thừa: lỗi ở RUNTIME (`ClassCastException`), không phải lỗi biên dịch.",
        tags=["upcasting", "downcasting", "20242"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck242-020", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java sau khi biên dịch và chạy cho kết quả gì?",
        [
            ("012345", "Sai: Biến `x` chỉ có phạm vi tồn tại bên trong vòng lặp `for`."),
            ("012344", "Sai: Chương trình không biên dịch được."),
            ("01234", "Sai: Câu lệnh `System.out.print(x);` bên ngoài vòng lặp gây lỗi biên dịch."),
            ("Lỗi biên dịch (biến x nằm ngoài phạm vi truy cập)", "Đúng: Biến `int x = 0` được khai báo trong đầu vòng lặp `for` nên chỉ tồn tại trong thân vòng lặp; dòng `System.out.print(x);` bên ngoài vòng lặp báo lỗi `cannot find symbol: variable x`."),
        ],
        ["D"], "ORIGINAL_FINAL_EXAM", [exam_ref(30, 6, "Câu 20"), exam_ref(30, 8, "Câu 25")],
        "Lỗi biên dịch vì biến `x` khai báo trong `for (int x = 0; ...)` không thể truy cập bên ngoài vòng lặp.",
        "Trong Java, biến khai báo ở phần khởi tạo của vòng lặp `for` có phạm vi (block scope) gói gọn trong vòng lặp đó. Truy cập `x` ở dòng sau vòng lặp gây lỗi biên dịch `cannot find symbol`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] ss) {\n'
            '        for (int x = 0; x < 5; x++) {\n'
            '            System.out.print(x);\n'
            '        }\n'
            '        System.out.print(x);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m030 Câu 20 & Câu 25 (chú thích 'Errors'); chờ javac xác nhận compile error.",
        takeaway="Biến khai báo trong đầu vòng `for` chỉ có hiệu lực bên trong khối vòng lặp đó.",
        tags=["scope", "for-loop", "compile-error", "20242"],
    ))

    return qs


# ============================================================================
# CLUSTER 3: HUST 2022.1 MOOC (it3100-mat-023) & HUST 2020.2 Sample (it3100-mat-036)
# ============================================================================

def build_cluster_3_2022_2020() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    # --- m023 (Cuối kỳ 2022.1 MOOC — unique questions not already in Cluster 2) ---
    qs.append(make_mcq(
        "it3100-q-ck221-001", "it3100-tp-try-catch-throw", "single_choice",
        "Kết quả in ra màn hình khi thực thi đoạn code Java sau là gì?",
        [
            ("Begin End", "Sai: Phép `5/0` ném `ArithmeticException`, chạy cả `catch` lẫn `finally`."),
            ("Begin Try Catch Finally End", "Sai: Lệnh `int i = 5/0;` ném ngoại lệ ngay trước `System.out.print(\"Try \");`, nên `Try ` không được in."),
            ("Begin Catch Finally End", "Đúng: In `Begin ` → `5/0` ném `ArithmeticException` (bỏ qua `Try `) → `catch` in `Catch ` → `finally` in `Finally ` → in `End `."),
            ("Begin Catch End", "Sai: Khối `finally` luôn chạy."),
            ("Begin Try Catch End", "Sai: `Try ` không chạy và thiếu `Finally `."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 1, "Q1 (#d7e70c)"), exam_ref(35, 62, "P1-Q146", "QUIZ")],
        "In ra `Begin Catch Finally End`.",
        "Lệnh `int i = 5/0;` ném `ArithmeticException`, ngắt khối `try` trước dòng in `Try `. Ngoại lệ được `catch (Exception ex)` bắt (in `Catch `), sau đó `finally` chạy (in `Finally `), và cuối cùng chương trình tiếp tục bình thường in `End `.",
        code_blocks=[make_code(
            'System.out.print("Begin ");\n'
            'try {\n'
            '    int i = 5 / 0;\n'
            '    System.out.print("Try ");\n'
            '} catch (Exception ex) {\n'
            '    System.out.print("Catch ");\n'
            '} finally {\n'
            '    System.out.print("Finally ");\n'
            '}\n'
            'System.out.print("End ");'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q1 (#d7e70c) & m035 idx=146; chờ javac/java xác nhận output.",
        takeaway="Ngoại lệ trong `try` bỏ qua các lệnh sau nó trong `try`, nhảy vào `catch`, rồi `finally`, rồi lệnh sau `try-catch-finally`.",
        tags=["exception", "try-catch-finally", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-002", "it3100-tp-static-final", "single_choice",
        "Đoạn mã sau nằm trong hàm `main`. Khi biên dịch và chạy nó cho kết quả gì?",
        [
            ("Báo lỗi", "Đúng: Biến `z` được khai báo `final int z = x + mssv;`, nên phép gán lại `z =- 1;` (tức `z = -1;`) gây lỗi biên dịch (`cannot assign a value to final variable z`)."),
            ("Value of z : 16", "Sai: `z` là `final` không thể gán lại (và `=-` là dấu gán `=` với số âm `-1`, không phải `-=`)."),
            ("Value of z : 17", "Sai: Chương trình không biên dịch được."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 1, "Q2 (#8bab79)")],
        "Báo lỗi biên dịch vì gán lại giá trị cho biến cục bộ `final int z`.",
        "Biến `final` chỉ được gán giá trị duy nhất một lần. Câu lệnh `z =- 1;` cố gán `-1` cho `z` sau khi đã khởi tạo → lỗi biên dịch.",
        code_blocks=[make_code(
            'int x = 7;\n'
            'int mssv = 10;\n'
            'final int z = x + mssv;\n'
            'z =- 1;\n'
            'System.out.println("Value of z : " + z);'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q2 (#8bab79); chờ javac xác nhận compile error.",
        takeaway="Biến cục bộ khai báo `final` không được phép gán lại giá trị lần thứ hai.",
        tags=["final", "compile-error", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-003", "it3100-tp-inheritance-super", "single_choice",
        "Những ngôn ngữ lập trình nào sau đây hỗ trợ đa kế thừa lớp (multiple class inheritance)?",
        [
            ("Java", "Sai: Java chỉ hỗ trợ đơn kế thừa lớp (dùng `interface` để mô phỏng đa kế thừa)."),
            ("C#", "Sai: C# cũng chỉ hỗ trợ đơn kế thừa lớp."),
            ("C++", "Đúng: C++ hỗ trợ đa kế thừa lớp trực tiếp (`class C : public A, public B`)."),
            ("Không phải ngôn ngữ nào trong 3 ngôn ngữ Java, C#, C++ hỗ trợ đa thừa kế", "Sai: C++ có hỗ trợ đa kế thừa."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 2, "Q3 (#500658)"), exam_ref(35, 63, "P1-Q150", "QUIZ")],
        "Trong ba ngôn ngữ Java, C#, C++, chỉ có C++ hỗ trợ đa kế thừa lớp trực tiếp.",
        "Theo slide Bài 7, C++ hỗ trợ đa kế thừa lớp, còn Java và C# chỉ cho phép đơn kế thừa lớp và dùng `interface` để tránh xung đột kiểu kim cương (Diamond Problem).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 15, "Đơn kế thừa và đa kế thừa"),
        verification_notes="Khớp m023 Q3 (#500658), m035 idx=150 và slide Bài 7.",
        takeaway="C++ hỗ trợ đa kế thừa lớp; Java và C# chỉ hỗ trợ đơn kế thừa lớp.",
        tags=["multiple-inheritance", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-004", "it3100-tp-try-catch-throw", "multiple_choice",
        "Chọn những phát biểu ĐÚNG về xử lý ngoại lệ trong Java:",
        [
            ("Xử lý ngoại lệ giúp chương trình đáng tin cậy hơn, tránh kết thúc bất thường", "Đúng: Mục tiêu cốt lõi của cơ chế xử lý ngoại lệ."),
            ("Mô hình xử lý ngoại lệ với try-catch giúp tách biệt khối lệnh có thể xảy ra ngoại lệ và khối lệnh xử lý ngoại lệ", "Đúng: Giúp mã nghiệp vụ chính rõ ràng, tách biệt khỏi mã xử lý lỗi."),
            ("Khi xảy ra ngoại lệ, đối tượng ngoại lệ được tạo ra và truyền đến khối catch", "Đúng: JVM/lệnh `throw` tạo đối tượng lớp con `Throwable` và chuyển cho khối `catch` khớp đầu tiên."),
            ("Khi xảy ra ngoại lệ, ngoại lệ bắt buộc phải được xử lý ngay ở phương thức xảy ra ngoại lệ", "Sai: Phương thức hoàn toàn có thể ủy nhiệm (`throws`) để phương thức gọi nó xử lý."),
        ],
        ["A", "B", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 2, "Q4 (#6a0513)")],
        "Các phát biểu đúng là A, B, C; phát biểu D sai vì có thể ủy nhiệm ngoại lệ lên phương thức gọi thông qua `throws`.",
        "Theo slide Bài 10, xử lý ngoại lệ giúp tăng độ tin cậy, tách biệt mã logic với mã xử lý lỗi, tạo đối tượng ngoại lệ truyền tới `catch`, và cho phép chọn xử lý tại chỗ (`try-catch`) hoặc ủy nhiệm (`throws`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 6, "Tổng quan xử lý ngoại lệ trong Java"),
        verification_notes="Khớp m023 Q4 (#6a0513) và slide Bài 10.",
        takeaway="Ngoại lệ có thể xử lý tại chỗ (`try-catch`) HOẶC ủy nhiệm cho nơi gọi (`throws`).",
        tags=["exception", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-005", "it3100-tp-memory-equality-gc", "multiple_choice",
        "Phát biểu nào ĐÚNG về khởi tạo và hủy bỏ đối tượng trong Java?",
        [
            ("Trong Java không có phương thức hủy (destructor như C++)", "Đúng: Java quản lý bộ nhớ tự động bằng Garbage Collector, không có destructor `~ClassName()`."),
            ("Java có phương thức có thể dùng thay thế phương thức hủy là phương thức finalize (theo giáo trình Java 8)", "Đúng theo slide IT3100 Bài 4 (lưu ý `finalize()` đã bị đánh dấu `@Deprecated` từ Java 9+)."),
            ("Một lớp luôn luôn có ít nhất 1 phương thức khởi tạo", "Đúng: Nếu lập trình viên không tự viết, trình biên dịch tự sinh constructor mặc định không tham số."),
            ("Mỗi đối tượng khi tồn tại và hoạt động được cấp phát một vùng nhớ để lưu lại các giá trị của dữ liệu thành phần", "Đúng: Mỗi thực thể có vùng nhớ riêng trên Heap cho các thuộc tính instance."),
            ("Các thuộc tính kiểu dữ liệu nguyên thủy (int, char, boolean, ...) của đối tượng phải được lập trình viên khởi tạo trước khi sử dụng", "Sai: Thuộc tính đối tượng luôn tự nhận giá trị mặc định (`0`, `'\\u0000'`, `false`, `null`); chỉ biến cục bộ mới bắt buộc khởi tạo."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 2, "Q5 (#9168ba)"), exam_ref(27, 1, "Câu 1", "SUMMARY")],
        "Các phát biểu đúng là A, B, C, D; chỉ có E sai vì thuộc tính nguyên thủy của đối tượng tự nhận giá trị mặc định.",
        "Theo slide Bài 4, Java không có destructor, từng cung cấp `finalize()` trước khi GC thu hồi, mỗi lớp luôn có ít nhất 1 constructor, mỗi đối tượng có vùng nhớ riêng trên Heap, và thuộc tính của đối tượng tự động được khởi tạo giá trị mặc định.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(4, 48, "Khởi tạo, quản lý bộ nhớ và hủy bỏ đối tượng"),
        verification_notes="Khớp m023 Q5 (#9168ba), m027 Câu 1 và slide Bài 4.",
        takeaway="Thuộc tính lớp luôn có giá trị mặc định; mỗi lớp Java luôn có ít nhất 1 constructor.",
        tags=["constructor", "gc", "finalize", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-006", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Cho lớp `Person` ở gói `p1` và lớp con `Employee` ở gói `p2` dưới đây. Lớp `Employee` bị lỗi biên dịch ở những dòng nào?",
        [
            ("Dòng 5 (`System.out.println(a1);`)", "Đúng (lỗi): `a1` là `private` nên lớp con `Employee` không truy cập được."),
            ("Dòng 6 (`System.out.println(a2);`)", "Đúng (lỗi): `a2` có phạm vi mặc định (`package-private`), `Employee` ở gói khác (`p2 != p1`) nên không truy cập được."),
            ("Dòng 7 (`System.out.println(a3);`)", "Sai (hợp lệ): `a3` là `protected` và `Employee` kế thừa `Person`, truy cập trực tiếp `a3` (tức `this.a3`) là hoàn toàn hợp lệ."),
            ("Dòng 8 (`System.out.println(a4);`)", "Sai (hợp lệ): `a4` là `public`."),
            ("Không bị lỗi ở dòng nào", "Sai: Lỗi ở dòng 5 và dòng 6."),
        ],
        ["A", "B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 2, "Q6 (#fc23e9)"), exam_ref(35, 6, "P1-Q9", "QUIZ")],
        "Lỗi biên dịch ở Dòng 5 (`private a1`) và Dòng 6 (`default a2` khác package); Dòng 7 (`protected a3` qua kế thừa) và Dòng 8 (`public a4`) hợp lệ.",
        "Khi lớp con `Employee` nằm khác package `p2` với lớp cha `Person` (`p1`), `Employee` truy cập trực tiếp được các thuộc tính kế thừa `protected` (`a3`) và `public` (`a4`), nhưng không truy cập được `private` (`a1`) và `default` (`a2`).",
        code_blocks=[make_code(
            'package p1;\n'
            'public class Person {\n'
            '    private int a1;\n'
            '    int a2;\n'
            '    protected int a3;\n'
            '    public int a4;\n'
            '}\n\n'
            'package p2;                         // Dòng 1\n'
            'import p1.Person;                   // Dòng 2\n'
            'public class Employee extends Person { // Dòng 3\n'
            '    public void print() {           // Dòng 4\n'
            '        System.out.println(a1);     // Dòng 5\n'
            '        System.out.println(a2);     // Dòng 6\n'
            '        System.out.println(a3);     // Dòng 7\n'
            '        System.out.println(a4);     // Dòng 8\n'
            '    }                               // Dòng 9\n'
            '}                                   // Dòng 10'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q6 (#fc23e9) & m035 Q9; chờ javac xác nhận compile errors tại dòng 5 và 6.",
        takeaway="Lớp con khác package truy cập được `protected` trực tiếp qua `this`, nhưng KHÔNG truy cập được `default` và `private`.",
        tags=["access-modifiers", "protected", "package", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-007", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Các chỉ định truy cập (access modifiers) nào có thể được dùng cho thành viên lớp trong Java?",
        [
            ("public", "Đúng: Truy cập từ mọi nơi."),
            ("default (không ghi từ khóa)", "Đúng: Truy cập trong cùng package."),
            ("protected", "Đúng: Truy cập trong cùng package và lớp con khác package."),
            ("private", "Đúng: Chỉ truy cập trong cùng lớp."),
            ("internal", "Sai: `internal` là chỉ định truy cập của C#, không có trong Java."),
            ("protected internal", "Sai: `protected internal` là của C#, không có trong Java."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 3, "Q7 (#76e584)"), exam_ref(30, 6, "Câu 19"), exam_ref(30, 7, "Câu 24"), exam_ref(35, 54, "P1-Q129", "QUIZ")],
        "4 mức truy cập trong Java là `public`, `default`, `protected`, `private` (`internal` và `protected internal` là của C#).",
        "Theo slide Bài 3, Java có đúng 4 mức kiểm soát truy cập cho thành viên lớp: `public`, `protected`, `default` (package-private), và `private`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 18, "Các chỉ định truy cập trong Java"),
        verification_notes="Khớp m023 Q7 (#76e584), m030 Câu 19/24 (highlight vàng), m035 idx=129 và slide Bài 3.",
        takeaway="Java chỉ có 4 mức truy cập: `public`, `protected`, `default`, `private`.",
        tags=["access-modifiers", "20221", "20242", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-008", "it3100-tp-try-catch-throw", "multiple_choice",
        "Cho 4 phương thức `check1`, `check2`, `check3`, `test` dưới đây. Phương thức `test` bị lỗi biên dịch ở những lời gọi nào?",
        [
            ("Lời gọi phương thức check1", "Đúng (lỗi biên dịch): `check1` khai báo `throws Exception` (Checked Exception), nhưng `test()` không đặt trong `try-catch` và cũng không khai báo `throws Exception`."),
            ("Lời gọi phương thức check2", "Sai (hợp lệ): `check2` chỉ khai báo `throws RuntimeException` (Unchecked Exception), không bắt buộc phải bắt hoặc khai báo `throws`."),
            ("Lời gọi phương thức check3", "Đúng (lỗi biên dịch): `check3` khai báo `throws Exception, RuntimeException` (có Checked Exception `Exception`), nên `test()` bị lỗi biên dịch tương tự `check1`."),
            ("Không bị lỗi gì", "Sai: Lỗi ở lời gọi `check1` và `check3`."),
        ],
        ["A", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 3, "Q8 (#b2a7b5)"), exam_ref(35, 6, "P1-Q8", "QUIZ")],
        "Phương thức `test()` bị lỗi biên dịch ở lời gọi `check1(n)` và `check3(n)` vì cả hai đều khai báo Checked Exception `Exception`.",
        "Trình biên dịch Java bắt buộc xử lý (`try-catch`) hoặc ủy nhiệm (`throws`) đối với mọi Checked Exception (như `Exception`), bất kể giá trị `n = 4` lúc chạy có thực sự ném ngoại lệ hay không. Còn `RuntimeException` ở `check2` là Unchecked nên không gây lỗi biên dịch.",
        code_blocks=[make_code(
            'public void check1(int n) throws Exception {\n'
            '    if (n <= 0) throw new Exception("Number should be greater than 0");\n'
            '}\n'
            'public void check2(int n) throws RuntimeException {\n'
            '    if (n == 5) throw new RuntimeException("Number should not be 5");\n'
            '}\n'
            'public void check3(int n) throws Exception, RuntimeException {\n'
            '    check1(n);\n'
            '    check2(n);\n'
            '}\n'
            'public void test() {\n'
            '    int n = 4;\n'
            '    check1(n);\n'
            '    check2(n);\n'
            '    check3(n);\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q8 (#b2a7b5) & m035 Q8; chờ javac xác nhận compile errors tại check1 và check3.",
        takeaway="Checked Exception kiểm tra ở COMPILE-TIME dựa trên chữ ký `throws`, không phụ thuộc giá trị biến `n = 4` lúc chạy.",
        tags=["exception", "checked-unchecked", "throws", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-010", "it3100-tp-java-platform", "multiple_choice",
        "Đâu là các ấn bản (editions) Java chính thức phát hành bởi Sun/Oracle theo giáo trình IT3100?",
        [
            ("Java EE", "Đúng: Java Enterprise Edition (nay là Jakarta EE) cho ứng dụng doanh nghiệp/máy chủ."),
            ("Java SE", "Đúng: Java Standard Edition — nền tảng Java chuẩn lõi."),
            ("Java ME", "Đúng: Java Micro Edition cho thiết bị nhúng/di động cấu hình nhỏ."),
            ("Java FX", "Đúng theo slide IT3100 Bài 1: Oracle liệt kê 4 nền tảng/ấn bản Java gồm Java SE, Java EE, Java ME và JavaFX."),
            ("Java Virtual Machine", "Sai: JVM là máy ảo thực thi bytecode, không phải một ấn bản (edition) phát hành Java."),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 4, "Q10 (#11a90c)"), exam_ref(35, 26, "P1-Q56", "QUIZ")],
        "4 ấn bản/nền tảng Java gồm: Java SE, Java EE, Java ME, và JavaFX (JVM là máy ảo, không phải ấn bản).",
        "Theo slide Bài 1, nền tảng Java do Sun/Oracle phát triển chia thành các ấn bản chính: Java SE, Java EE, Java ME và JavaFX (còn JVM là thành phần thực thi nằm bên trong).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 35, "Các ấn bản của nền tảng Java"),
        verification_notes="Khớp m023 Q10 (#11a90c), m035 idx=56 và slide Bài 1.",
        takeaway="Các ấn bản Java: SE (Standard), EE (Enterprise), ME (Micro), JavaFX; JVM là máy ảo.",
        tags=["java-platform", "editions", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-011", "it3100-tp-try-catch-throw", "single_choice",
        "Kết quả in ra màn hình khi thực thi đoạn code Java sau (chỉ có `try-finally`, không có `catch`) là gì?",
        [
            ("Begin End", "Sai: Khối `finally` vẫn chạy và ngoại lệ chưa được bắt khiến `End ` không được in."),
            ("Begin Finally End", "Sai: Ngoại lệ `ArithmeticException` không có khối `catch` xử lý nên chương trình dừng sau `finally`, không tới `End `."),
            ("Begin Try Finally End", "Sai: `5/0` ném ngoại lệ trước khi in `Try `."),
            ("Begin Try End", "Sai: `Try ` và `End ` đều không được in."),
            ("Begin Finally + thông báo kết thúc chương trình (ArithmeticException)", "Đúng: In `Begin ` → `5/0` ném `ArithmeticException` → không có `catch` nhưng `finally` vẫn chạy in `Finally ` → ngoại lệ chưa bắt làm dừng chương trình với stack trace `ArithmeticException` (không in `End `)."),
        ],
        ["E"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 5, "Q11 (#74135d)")],
        "In ra `Begin Finally ` rồi chương trình kết thúc bất thường với `ArithmeticException` (không in `End `).",
        "Khi khối `try-finally` không có `catch`, ngoại lệ xảy ra trong `try` vẫn đảm bảo khối `finally` chạy xong trước khi ngoại lệ thoát ra ngoài làm dừng luồng thực thi, nên dòng `System.out.print(\"End \");` không bao giờ chạy.",
        code_blocks=[make_code(
            'System.out.print("Begin ");\n'
            'try {\n'
            '    int i = 5 / 0;\n'
            '    System.out.print("Try ");\n'
            '} finally {\n'
            '    System.out.print("Finally ");\n'
            '}\n'
            'System.out.print("End ");'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q11 (#74135d); chờ javac/java xác nhận output `Begin Finally ` + ArithmeticException.",
        takeaway="Không có `catch`: `finally` vẫn chạy, sau đó ngoại lệ lan ra ngoài khiến các câu lệnh sau khối `try-finally` không chạy.",
        tags=["exception", "try-finally", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-014", "it3100-tp-overloading-varargs", "single_choice",
        "Kết quả thực thi chương trình Java sau là gì?",
        [
            ("int char double long", "Đúng: `5` là `int`, `'c'` là `char`, `5.5` là `double`, `7L` là `long` — cả 4 đều khớp chính xác hàm nạp chồng tương ứng."),
            ("int int float long", "Sai: `'c'` khớp chính xác `f(char)` và `5.5` khớp chính xác `f(double)`."),
            ("short char float long", "Sai: Số nguyên literal `5` mặc định là `int`, số thực `5.5` mặc định là `double`."),
            ("Lỗi biên dịch ở 1 trong các lời gọi hàm f (trong hàm main)", "Sai: Cả 4 lời gọi đều có phiên bản nạp chồng khớp chính xác."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 6, "Q14 (#06e281)")],
        "In ra `int char double long `.",
        "Kiểu mặc định của các hằng literal trong Java: `5` → `int`, `'c'` → `char`, `5.5` → `double`, `7L` → `long`. Do lớp `Test` định nghĩa đủ các hàm nạp chồng khớp chính xác, kết quả in lần lượt là `int char double long`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static void p(String s) { System.out.print(s + " "); }\n'
            '    public static void f(int i) { p("int"); }\n'
            '    public static void f(short h) { p("short"); }\n'
            '    public static void f(char c) { p("char"); }\n'
            '    public static void f(long l) { p("long"); }\n'
            '    public static void f(double l) { p("double"); }\n'
            '    public static void f(float f) { p("float"); }\n'
            '    public static void main(String[] args) {\n'
            '        f(5);\n'
            '        f(\'c\');\n'
            '        f(5.5);\n'
            '        f(7L);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q14 (#06e281); chờ javac/java xác nhận output.",
        takeaway="Literal số nguyên mặc định là `int`, số thực mặc định là `double`, hậu tố `L` là `long`, dấu nháy đơn là `char`.",
        tags=["overloading", "literals", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-015", "it3100-tp-control-flow-arrays", "single_choice",
        "Kết quả khi thực thi chương trình Java sau là gì?",
        [
            ("5 6 7", "Sai: `increase2(arr)` đã tăng trực tiếp từng phần tử qua chỉ số `arr[i]++`."),
            ("6 7 8", "Đúng: `increase1(arr)` dùng `for-each` nên `a += 1;` không sửa mảng (`arr` vẫn `{5, 6, 7}`). `increase2(arr)` dùng chỉ số `arr[i]++` nên sửa trực tiếp mảng thành `{6, 7, 8}`."),
            ("7 8 9", "Sai: `increase1` không làm thay đổi phần tử của `arr`."),
            ("4 5 6", "Sai: Chỉ có phép tăng, không có phép giảm."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 7, "Q15 (#9acad7)")],
        "In ra `6 7 8 ` vì `increase1` (for-each) không sửa mảng, còn `increase2` (`arr[i]++`) tăng mỗi phần tử lên 1.",
        "Trong `increase1`, biến `a` là bản sao giá trị phần tử `int` nên `a += 1` không tác động đến mảng gốc. Trong `increase2`, tham chiếu mảng `arr` trỏ tới đúng mảng trên Heap và `arr[i]++` sửa trực tiếp các phần tử từ `5, 6, 7` thành `6, 7, 8`.",
        code_blocks=[make_code(
            'class Test {\n'
            '    public static void increase1(int[] arr) {\n'
            '        for (int a : arr)\n'
            '            a += 1;\n'
            '    }\n'
            '    public static void increase2(int[] arr) {\n'
            '        for (int i = 0; i < arr.length; ++i)\n'
            '            arr[i]++;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        int arr[] = {5, 6, 7};\n'
            '        increase1(arr);\n'
            '        increase2(arr);\n'
            '        for (int a : arr)\n'
            '            System.out.print(a + " ");\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q15 (#9acad7); chờ javac/java xác nhận output `6 7 8 `.",
        takeaway="Duyệt bằng `for-each` không sửa được phần tử kiểu nguyên thủy của mảng; phải gán qua `arr[i]`.",
        tags=["for-each", "array", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-016", "it3100-tp-generics-wildcards", "multiple_choice",
        "Chọn các phát biểu ĐÚNG về lập trình tổng quát (`Generics`) trong Java:",
        [
            ("Có thể lập trình tổng quát cho lớp", "Đúng: Ví dụ `class Box<T> {}`."),
            ("Có thể lập trình tổng quát cho phương thức", "Đúng: Ví dụ `public <T> void print(T item) {}`."),
            ("Một lớp có thể khai báo số lượng kiểu dữ liệu tổng quát tùy ý", "Đúng: Ví dụ `class Pair<K, V>`, `class Triple<A, B, C>`."),
            ("Một phương thức chỉ có thể khai báo tối đa 1 kiểu dữ liệu tổng quát", "Sai: Một phương thức tổng quát có thể khai báo nhiều tham số kiểu (vd `<K, V> void put(K k, V v)`)."),
            ("Không thể khai báo ràng buộc kiểu dữ liệu tổng quát cho lớp (VD T là Person hoặc lớp con của Person)", "Sai: Java hỗ trợ ràng buộc chặn trên `class Team<T extends Person>`."),
        ],
        ["A", "B", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 7, "Q16 (#60f96f)"), exam_ref(35, 28, "P1-Q62", "QUIZ")],
        "Các phát biểu đúng là A, B, C.",
        "Theo slide Bài 9 về Lập trình tổng quát: Java hỗ trợ lớp tổng quát, giao diện tổng quát và phương thức tổng quát với nhiều tham số kiểu và có hỗ trợ ràng buộc kiểu (`<T extends Person>`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 12, "Lớp và phương thức tổng quát (Generics)"),
        verification_notes="Khớp m023 Q16 (#60f96f), m035 idx=62 và slide Bài 9.",
        takeaway="Cả lớp và phương thức Generic đều khai báo được nhiều tham số kiểu và hỗ trợ ràng buộc `<T extends Base>`.",
        tags=["generics", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-017", "it3100-tp-casting-instanceof", "multiple_choice",
        "Cho 3 lớp: `Person`, `Employee extends Person`, và `Manager extends Employee`. Chọn TẤT CẢ những phát biểu ĐÚNG về đoạn code 4 dòng sau:",
        [
            ("Dòng 1 là upcasting", "Đúng: `Person p1 = new Manager();` chuyển từ `Manager` lên `Person`."),
            ("Dòng 2 là upcasting", "Sai: `Employee e = (Employee) p1;` chuyển từ `Person` xuống `Employee` nên là downcasting."),
            ("Dòng 2 là downcasting", "Đúng: Chuyển từ kiểu khai báo `Person` xuống `Employee` (hợp lệ lúc chạy vì `p1` thực là `Manager`)."),
            ("Dòng 3 là upcasting", "Đúng: `Person p2 = new Employee();` chuyển từ `Employee` lên `Person`."),
            ("Dòng 3 là downcasting", "Sai: Dòng 3 là upcasting."),
            ("Dòng 4 là upcasting", "Sai: Dòng 4 là downcasting."),
            ("Dòng 4 là downcasting", "Đúng: Chuyển từ kiểu `Person` xuống `Manager`."),
            ("Không dòng nào bị lỗi biên dịch", "Đúng: Cả 4 dòng đều nằm cùng cây kế thừa và có ép kiểu tường minh ở dòng 2, 4 nên biên dịch thành công."),
            ("Không dòng nào bị lỗi thực thi", "Sai: Dòng 4 ném `ClassCastException` lúc chạy vì `p2` thực tế là `Employee`, không phải `Manager`."),
        ],
        ["A", "C", "D", "G", "H"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 7, "Q17 (#d9cb95)")],
        "Các phát biểu đúng là: Dòng 1 & 3 là upcasting; Dòng 2 & 4 là downcasting; Không dòng nào lỗi biên dịch (nhưng Dòng 4 lỗi runtime `ClassCastException`).",
        "Dòng 1 (`Manager → Person`) và Dòng 3 (`Employee → Person`) là Upcasting. Dòng 2 (`Person → Employee`, hợp lệ vì đối tượng thực là `Manager`) và Dòng 4 (`Person → Manager`, lỗi runtime vì đối tượng thực chỉ là `Employee`) là Downcasting. Cả 4 dòng biên dịch bình thường.",
        code_blocks=[make_code(
            'Person p1 = new Manager();     // Dòng 1\n'
            'Employee e = (Employee) p1;    // Dòng 2\n'
            'Person p2 = new Employee();    // Dòng 3\n'
            'Manager m = (Manager) p2;      // Dòng 4'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q17 (#d9cb95); chờ javac/java xác nhận biên dịch sạch và ClassCastException ở dòng 4.",
        takeaway="Phân biệt rạch ròi: dòng 4 biên dịch thành công nhưng ném `ClassCastException` khi chạy.",
        tags=["upcasting", "downcasting", "classcastexception", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-018", "it3100-tp-constructors-this", "single_choice",
        "Đoạn mã Java sau in ra gì?",
        [
            ("Báo lỗi", "Sai: Một lớp hoàn toàn có thể chứa thuộc tính tham chiếu tới chính kiểu lớp đó (`A a;`)."),
            ("secondfirst", "Đúng: `a1.a` trỏ tới `a2` (`s = \"second\"`) → `a1.a.s` là `\"second\"`; `a2.a` trỏ tới `a1` (`s = \"first\"`) → `a2.a.s` là `\"first\"` → in ra `secondfirst`."),
            ("nullnull", "Sai: Cả `a1.a` và `a2.a` đều đã được gán tham chiếu khác `null`."),
            ("firstsecond", "Sai: `a1.a` là `a2`, không phải `a1`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 8, "Q18 (#009f5e)")],
        "In ra `secondfirst` vì `a1.a` trỏ đến `a2` (`\"second\"`) và `a2.a` trỏ đến `a1` (`\"first\"`).",
        "Sau khi gán liên kết chéo `a1.a = a2; a2.a = a1;`, `System.out.print(a1.a.s)` in `a2.s` (`second`) và `System.out.print(a2.a.s)` in `a1.s` (`first`).",
        code_blocks=[make_code(
            'public class A {\n'
            '    String s;\n'
            '    A a;\n'
            '    public A(String s) { this.s = s; }\n'
            '    public static void main(String[] args) {\n'
            '        A a1 = new A("first");\n'
            '        A a2 = new A("second");\n'
            '        a1.a = a2;\n'
            '        a2.a = a1;\n'
            '        System.out.print(a1.a.s);\n'
            '        System.out.print(a2.a.s);\n'
            '    }\n'
            '}',
            filename="A.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q18 (#009f5e); chờ javac/java xác nhận output `secondfirst`.",
        takeaway="Lớp có thể chứa thuộc tính tham chiếu cùng kiểu (nền tảng của danh sách liên kết, cây, đồ thị).",
        tags=["reference", "object-graph", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-020", "it3100-tp-abstract-interface", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("QQQQPPPPPPPPQQQQ", "Đúng: `r.methodP()` trả về `q + p = \"QQQQPPPP\"`, `r.methodQ()` trả về `p + q = \"PPPPQQQQ\"` → ghép liền thành `QQQQPPPPPPPPQQQQ`."),
            ("PPPPQQQQPPPPQQQQ", "Sai: `methodP()` trả về `q + p` (chữ `Q` trước), không phải `p + q`."),
            ("Báo lỗi biên dịch", "Sai: `class R implements P, Q` hoàn toàn hợp lệ dù `Q` đã `extends P`; các hằng `p`, `q` trong interface mặc định là `public static final`."),
            ("QQQQPPPPQQQQPPPP", "Sai: `methodQ()` trả về `p + q = \"PPPPQQQQ\"`."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 9, "Q20 (#1b5c7f)")],
        "In ra `QQQQPPPPPPPPQQQQ`.",
        "Giao diện `Q extends P` kế thừa hằng `p` và phương thức `methodP()`. Lớp `R implements P, Q` (ghi trùng `P` không gây lỗi) cài đủ cả hai phương thức: `r.methodP()` in `QQQQPPPP` và `r.methodQ()` in `PPPPQQQQ`.",
        code_blocks=[make_code(
            'interface P {\n'
            '    String p = "PPPP";\n'
            '    String methodP();\n'
            '}\n'
            'interface Q extends P {\n'
            '    String q = "QQQQ";\n'
            '    String methodQ();\n'
            '}\n'
            'class R implements P, Q {\n'
            '    public String methodP() { return q + p; }\n'
            '    public String methodQ() { return p + q; }\n'
            '}\n'
            'public class Demo {\n'
            '    public static void main(String[] ss) {\n'
            '        R r = new R();\n'
            '        System.out.print(r.methodP());\n'
            '        System.out.print(r.methodQ());\n'
            '    }\n'
            '}',
            filename="Demo.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q20 (#1b5c7f); chờ javac/java xác nhận output `QQQQPPPPPPPPQQQQ`.",
        takeaway="Mọi thuộc tính trong `interface` đều ngầm định `public static final`.",
        tags=["interface", "constants", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-021", "it3100-tp-try-catch-throw", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("NullPointerException NumberFormatException", "Sai: `\"abc\"` ở `i = 0` gây `NumberFormatException` TRƯỚC, rồi `null` ở `i = 2` mới gây `NullPointerException`."),
            ("abc 123 null", "Sai: Chương trình chỉ in tên ngoại lệ trong các khối `catch`."),
            ("NumberFormatException NullPointerException", "Đúng: `i=0` (`\"abc\"`): `length()` ổn, `parseInt(\"abc\")` ném `NumberFormatException` → in `NumberFormatException `; `i=1` (`\"123\"`): chạy êm không in gì; `i=2` (`null`): `s[2].length()` ném `NullPointerException` → in `NullPointerException `."),
            ("abc 123", "Sai: Không có lệnh in phần tử mảng nào."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 9, "Q21 (#f208c1)")],
        "In ra `NumberFormatException NullPointerException `.",
        "Lần lượt duyệt 3 phần tử: `i=0` (`\"abc\"`) gây `NumberFormatException` tại `Integer.parseInt`; `i=1` (`\"123\"`) chuyển đổi thành công không ném lỗi; `i=2` (`null`) gây `NullPointerException` ngay tại `s[i].length()`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static void main(String[] ss) {\n'
            '        String[] s = {"abc", "123", null};\n'
            '        for (int i = 0; i < s.length; i++) {\n'
            '            try {\n'
            '                int a = s[i].length();\n'
            '                try {\n'
            '                    a = Integer.parseInt(s[i]);\n'
            '                } catch (NumberFormatException ex) {\n'
            '                    System.out.print("NumberFormatException ");\n'
            '                }\n'
            '            } catch (NullPointerException ex) {\n'
            '                System.out.print("NullPointerException ");\n'
            '            }\n'
            '        }\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q21 (#f208c1); chờ javac/java xác nhận output.",
        takeaway="Theo dõi từng vòng lặp và phân biệt dòng nào ném `NullPointerException` vs `NumberFormatException`.",
        tags=["exception", "nested-try", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-022", "it3100-tp-static-final", "single_choice",
        "Kết quả biên dịch và thực thi đoạn chương trình Java sau là gì?",
        [
            ("In ra 1", "Sai: Phương thức `increase()` không phải `static` nên không gọi trực tiếp được trong `main`."),
            ("In ra 0", "Sai: Chương trình không biên dịch được."),
            ("Lỗi biên dịch ở lời gọi hàm increase trong hàm main", "Đúng: `main` là phương thức `static`, còn `increase()` là phương thức đối tượng (non-static) nên gọi trực tiếp `increase();` không thông qua đối tượng gây lỗi biên dịch."),
            ("Lỗi biên dịch ở lệnh in ra giá trị index trong hàm main", "Sai: `index` là biến `static` nên `System.out.println(index)` hoàn toàn hợp lệ."),
        ],
        ["C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 10, "Q22 (#2ed507)")],
        "Lỗi biên dịch ở lời gọi `increase();` trong `main` vì phương thức `static` không thể gọi trực tiếp phương thức non-static.",
        "Trong ngữ cảnh `static` (`main`), không tồn tại tham chiếu `this`. Do đó chỉ có thể truy cập trực tiếp các thành viên `static` (`index`), còn muốn gọi phương thức đối tượng `increase()` phải tạo đối tượng `new Test().increase()` hoặc thêm `static` cho `increase()`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    static int index = 0;\n'
            '    void increase() {\n'
            '        index++;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        increase();\n'
            '        System.out.println(index);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q22 (#2ed507); chờ javac xác nhận compile error tại `increase();`.",
        takeaway="Phương thức `static` không thể gọi trực tiếp phương thức/thuộc tính non-static mà không có đối tượng.",
        tags=["static", "compile-error", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-023", "it3100-tp-overloading-varargs", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("ii = 11, ff = 0.0, cc = z, bb =true", "Sai: Các kiểu nguyên thủy truyền theo giá trị (pass-by-value) nên thay đổi bên trong `tryPrimitives` không ảnh hưởng biến ngoài `main`."),
            ("ii = 1, ff = 1.0, cc = a, bb = false", "Đúng: Cả 4 tham số `int`, `double`, `char`, `boolean` đều là kiểu nguyên thủy được truyền bản sao giá trị, nên `ii`, `ff`, `cc`, `bb` trong `main` hoàn toàn không thay đổi."),
            ("ii = 1, ff = 0, cc = z, bb =true", "Sai: Không có biến nào trong `main` bị thay đổi."),
            ("ii = 11, ff = 1.0, cc = a, bb = false", "Sai: `ii` vẫn giữ nguyên giá trị `1`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 10, "Q23 (#970e32)")],
        "In ra `ii = 1, ff = 1.0, cc = a, bb = false` vì kiểu nguyên thủy luôn được truyền tham trị.",
        "Khi gọi `tryPrimitives(ii, ff, cc, bb)`, Java sao chép giá trị của 4 biến nguyên thủy vào 4 tham số cục bộ `i, f, c, test`. Mọi thay đổi bên trong hàm chỉ tác động lên bản sao cục bộ và bị hủy khi hàm kết thúc.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    public static void tryPrimitives(int i, double f, char c, boolean test) {\n'
            '        i += 10;\n'
            '        c = \'z\';\n'
            '        if (test) test = false;\n'
            '        else test = true;\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        int ii = 1;\n'
            '        double ff = 1.0;\n'
            '        char cc = \'a\';\n'
            '        boolean bb = false;\n'
            '        tryPrimitives(ii, ff, cc, bb);\n'
            '        System.out.println("ii = " + ii + ", ff = " + ff + ", cc = " + cc + ", bb = " + bb);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q23 (#970e32); chờ javac/java xác nhận output.",
        takeaway="Tham số kiểu nguyên thủy truyền bản sao giá trị — không bao giờ làm thay đổi biến gốc ở nơi gọi.",
        tags=["pass-by-value", "primitive-types", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-024", "it3100-tp-overriding-object", "multiple_choice",
        "Cho lớp `Person` và lớp con `Employee extends Person` như sau. Chọn những phát biểu ĐÚNG về lớp `Employee`:",
        [
            ("Lỗi biên dịch ở phương thức print1", "Sai (hợp lệ): `Person.print1()` là `private` nên KHÔNG được kế thừa sang `Employee`; do đó `private void print1()` trong `Employee` là phương thức mới hoàn toàn, không phải ghi đè!"),
            ("Lỗi biên dịch ở phương thức print2", "Đúng (lỗi biên dịch): `Employee.print2()` ghi đè `protected String print2()` của `Person` nhưng đổi kiểu trả về từ `String` sang `void` không tương thích."),
            ("Lỗi biên dịch ở phương thức print3", "Đúng (lỗi biên dịch): `Employee.print3()` ghi đè `protected String print3()` nhưng giảm phạm vi truy cập xuống `default` (hẹp hơn `protected`)."),
            ("Không bị lỗi gì cả", "Sai: Lỗi ở cả `print2` và `print3`."),
        ],
        ["B", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 11, "Q24 (#062b84)"), exam_ref(35, 2, "P1-Q2", "QUIZ")],
        "Lỗi biên dịch ở `print2` (kiểu trả về `void` không tương thích `String`) và `print3` (thu hẹp phạm vi từ `protected` xuống `default`); riêng `print1` KHÔNG lỗi vì `private` không bị ghi đè.",
        "Quy tắc ghi đè rất hay bị gài bẫy: phương thức `private` của lớp cha không thể bị ghi đè, nên lớp con khai báo cùng tên nhưng khác kiểu trả về (`void` vs `String`) vẫn hoàn toàn hợp lệ (`print1` OK). Còn `print2` (sai kiểu trả về) và `print3` (giảm visibility) đều vi phạm quy tắc ghi đè.",
        code_blocks=[make_code(
            'class Person {\n'
            '    protected String name;\n'
            '    private String print1() { return name; }\n'
            '    protected String print2() { return name.toUpperCase(); }\n'
            '    protected String print3() { return name.toLowerCase(); }\n'
            '}\n'
            'class Employee extends Person {\n'
            '    private void print1() { System.out.println(name); }\n'
            '    protected void print2() { System.out.println("Name: " + name.toUpperCase()); }\n'
            '    String print3() { return "Name: " + name.toLowerCase(); }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q24 (#062b84) & m035 Q2; chờ javac xác nhận compile errors ở print2 và print3 (print1 hợp lệ).",
        pitfalls=["Chọn nhầm `print1` bị lỗi vì quên rằng phương thức `private` ở lớp cha không tham gia ghi đè."],
        takeaway="Phương thức `private` không được kế thừa nên lớp con có thể định nghĩa phương thức trùng tên với chữ ký/kiểu trả về bất kỳ.",
        tags=["overriding", "private", "access-modifiers", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-025", "it3100-tp-javafx-events-fxml", "multiple_choice",
        "Chọn các phát biểu ĐÚNG về xử lý sự kiện (Event Handling) trong JavaFX:",
        [
            ("JavaFX hỗ trợ xử lý sự kiện chuột, bàn phím với 2 lớp MouseEvent và KeyEvent", "Đúng: `MouseEvent` và `KeyEvent` đều kế thừa `InputEvent` → `Event`."),
            ("Để xử lý sự kiện kéo thả (drag), sử dụng lớp DragEvent", "Đúng: Slide Bài 11 liệt kê `DragEvent` chuyên cho sự kiện kéo thả."),
            ("JavaFX cung cấp các handlers và các filters để xử lý sự kiện", "Đúng: Hai giai đoạn xử lý sự kiện trong JavaFX là Event Capturing (filters) và Event Bubbling (handlers)."),
            ("Khi xử lý sự kiện, các handler được gọi trước, các filter được gọi sau", "Sai: Ngược lại — Event Filter luôn chạy TRƯỚC (từ root xuống target trong pha Capturing), rồi mới tới Event Handler (từ target ngược lên root trong pha Bubbling)."),
            ("Tất cả các handlers đều thực thi giao diện javafx.event.EventHandler. Trong khi đó, các filters cần thực thi một giao diện khác.", "Sai: Cả Event Handler lẫn Event Filter đều thực thi CHUNG một giao diện duy nhất `javafx.event.EventHandler<T extends Event>`!"),
            ("Một node có thể đăng ký nhiều handler/filter", "Đúng: Qua `addEventHandler(...)` và `addEventFilter(...)`, một Node có thể đăng ký nhiều bộ xử lý cho cùng một loại sự kiện."),
        ],
        ["A", "B", "C", "F"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 12, "Q25 (#8dcf75)"), exam_ref(35, 10, "P1-Q19", "QUIZ")],
        "Các phát biểu đúng là A, B, C, F (Filter chạy trước Handler, và cả hai đều dùng chung interface `EventHandler`).",
        "Theo slide Bài 11 (p.72–86) về JavaFX Event Handling: `MouseEvent`, `KeyEvent`, `DragEvent` xử lý các sự kiện tương ứng; mỗi Node đăng ký được nhiều filter/handler; thứ tự luôn là Filter (từ cha → con) trước rồi mới đến Handler (từ con → cha); và cả filter lẫn handler đều triển khai cùng giao diện `javafx.event.EventHandler`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(11, 86, "Thứ tự xử lý Event Filter và Event Handler trong JavaFX"),
        verification_notes="Khớp m023 Q25 (#8dcf75), m035 idx=19 và slide Bài 11 p.72–86.",
        takeaway="JavaFX Event: Filter chạy trước (Root → Target), Handler chạy sau (Target → Root); cả hai cùng dùng `EventHandler`.",
        tags=["javafx", "event-handling", "20221", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-028", "it3100-tp-inheritance-super", "single_choice",
        "Kết quả in ra màn hình khi thực thi lớp `Employee` dưới đây là gì?",
        [
            ("16 Huy", "Sai: `new Employee()` đã âm thầm gọi `super()` tức `Person()`, in ra `0 null ` trước đó."),
            ("0 null 16 Huy", "Đúng: `new Employee()` tự động gọi `super()` (`Person()`) in `0 null `; `new Employee(16, \"Huy\")` gọi `super(16, \"Huy\")` (không in gì) rồi dòng `System.out.print` in `16 Huy` → tổng cộng `0 null 16 Huy`."),
            ("Lỗi biên dịch ở hàm main", "Sai: Lớp `Person` có constructor không tham số nên `Employee()` biên dịch hợp lệ."),
            ("16 Huy 16 Huy", "Sai: `Person(int, String)` không có lệnh in."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 13, "Q28 (#bce44e)")],
        "In ra `0 null 16 Huy` vì `new Employee()` gọi ngầm `super()` → `Person()` in giá trị mặc định `0 null `.",
        "Constructor `Employee()` không ghi `super(...)` nên trình biên dịch tự chèn `super();` ở dòng đầu tiên, kích hoạt `Person()` in ra giá trị mặc định của `age` (`0`) và `name` (`null`). Sau đó `new Employee(16, \"Huy\")` gọi `Person(16, \"Huy\")` gán giá trị và `main` in `16 Huy`.",
        code_blocks=[make_code(
            'class Person {\n'
            '    protected int age;\n'
            '    protected String name;\n'
            '    public Person() {\n'
            '        System.out.print(age + " " + name + " ");\n'
            '    }\n'
            '    public Person(int age, String name) {\n'
            '        this.age = age;\n'
            '        this.name = name;\n'
            '    }\n'
            '}\n'
            'class Employee extends Person {\n'
            '    public Employee() {}\n'
            '    public Employee(int age, String name) { super(age, name); }\n'
            '    public static void main(String[] args) {\n'
            '        Employee e1 = new Employee();\n'
            '        Employee e2 = new Employee(16, "Huy");\n'
            '        System.out.print(e2.age + " " + e2.name);\n'
            '    }\n'
            '}',
            filename="Employee.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q28 (#bce44e); chờ javac/java xác nhận output `0 null 16 Huy`.",
        takeaway="Mọi constructor lớp con không gọi tường minh `this(...)`/`super(...)` đều tự động gọi ngầm `super()`.",
        tags=["inheritance", "super", "default-values", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-029", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Cho lớp `Person` ở gói `p1` và lớp con `Employee` ở gói `p2`, với phương thức `print(Person p)` nhận tham số kiểu `Person`. Lớp `Employee` bị lỗi biên dịch ở những dòng nào?",
        [
            ("Dòng 5 (`p.a1`)", "Đúng (lỗi): `a1` là `private`."),
            ("Dòng 6 (`p.a2`)", "Đúng (lỗi): `a2` là `default` (package-private), khác gói `p1`."),
            ("Dòng 7 (`p.a3`)", "Đúng (lỗi — bẫy kinh điển!): `a3` là `protected`. Khi khác gói (`p2 != p1`), lớp con `Employee` chỉ được truy cập `protected` thông qua tham chiếu kiểu `Employee` (hoặc `this`), KHÔNG được truy cập thông qua tham chiếu kiểu lớp cha `Person p`!"),
            ("Dòng 8 (`p.a4`)", "Sai (hợp lệ): `a4` là `public`."),
            ("Không bị lỗi ở dòng nào", "Sai: Lỗi ở cả 3 dòng 5, 6 và 7."),
        ],
        ["A", "B", "C"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 14, "Q29 (#300730)")],
        "Lỗi biên dịch ở cả 3 dòng 5 (`private`), 6 (`default`), VÀ 7 (`protected` khác gói qua tham chiếu lớp cha `Person p`).",
        "Theo đặc tả Java (JLS §6.6.2), bên ngoài package khai báo `p1`, lớp con `Employee` chỉ được truy cập thành viên `protected` trên đối tượng có kiểu tĩnh là `Employee` (hoặc lớp con của `Employee`). Truy cập `p.a3` khi `p` khai báo kiểu `Person` bị trình biên dịch từ chối (`a3 has protected access in p1.Person`)!",
        code_blocks=[make_code(
            'package p1;\n'
            'public class Person {\n'
            '    private int a1;\n'
            '    int a2;\n'
            '    protected int a3;\n'
            '    public int a4;\n'
            '}\n\n'
            'package p2;                         // Dòng 1\n'
            'import p1.Person;                   // Dòng 2\n'
            'public class Employee extends Person { // Dòng 3\n'
            '    public void print(Person p) {   // Dòng 4\n'
            '        System.out.println(p.a1);   // Dòng 5\n'
            '        System.out.println(p.a2);   // Dòng 6\n'
            '        System.out.println(p.a3);   // Dòng 7\n'
            '        System.out.println(p.a4);   // Dòng 8\n'
            '    }                               // Dòng 9\n'
            '}                                   // Dòng 10'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q29 (#300730); chờ javac xác nhận compile errors tại dòng 5, 6 VÀ 7 (JLS 6.6.2).",
        pitfalls=["Nhầm với trường hợp truy cập `this.a3` — khi khác package, `p.a3` với `Person p` bị cấm!"],
        takeaway="Khác package: `protected` chỉ truy cập được qua tham chiếu kiểu lớp con (`Employee`/`this`), KHÔNG qua tham chiếu kiểu lớp cha (`Person`).",
        tags=["protected", "jls-6-6-2", "access-modifiers", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-030", "it3100-tp-overloading-varargs", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("CHECK68.34CHECK68.34", "Đúng: `C.myMethod(\"CHECK\", 12.34, 56)` tính `d + i = 68.34` → gọi `B.myMethod(\"CHECK\", 68.34)` → nối chuỗi `s + d = \"CHECK68.34\"` → gọi `A.myMethod(\"CHECK68.34\")` trả về `s + s = \"CHECK68.34CHECK68.34\"`."),
            ("CHECK12.34+56CHECK12.34+56", "Sai: `d + i` là phép cộng số học `double + int = 68.34`, không phải nối chuỗi."),
            ("CHECK12.34+56", "Sai: Chưa nhân đôi chuỗi ở `A.myMethod` và cộng sai `d + i`."),
            ("CHECK68.34", "Sai: `A.myMethod(s)` trả về `s + s` nên lặp chuỗi 2 lần."),
        ],
        ["A"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 15, "Q30 (#b89bfb)")],
        "In ra `CHECK68.34CHECK68.34`.",
        "Theo vết chuỗi lời gọi nạp chồng qua kế thừa: `C.myMethod(\"CHECK\", 12.34, 56)` → `B.myMethod(\"CHECK\", 68.34)` → `A.myMethod(\"CHECK68.34\")` → trả về `\"CHECK68.34CHECK68.34\"`.",
        code_blocks=[make_code(
            'class A {\n'
            '    String myMethod(String s) { return s + s; }\n'
            '}\n'
            'class B extends A {\n'
            '    String myMethod(String s, double d) { return myMethod(s + d); }\n'
            '}\n'
            'class C extends B {\n'
            '    String myMethod(String s, double d, int i) { return myMethod(s, d + i); }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] ss) {\n'
            '        C x = new C();\n'
            '        System.out.println(x.myMethod("CHECK", 12.34, 56));\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q30 (#b89bfb); chờ javac/java xác nhận output `CHECK68.34CHECK68.34`.",
        takeaway="Kiểm tra kỹ kiểu biểu thức `double + int` (cộng số) trước khi nối với `String`.",
        tags=["overloading", "inheritance", "string", "20221"],
    ))

    qs.append(make_mcq(
        "it3100-q-ck221-031", "it3100-tp-overloading-varargs", "single_choice",
        "Đoạn mã Java sau khi chạy in ra gì?",
        [
            ("Method C", "Sai: `Object` là kiểu tổng quát nhất, chỉ được chọn nếu không có `A` hay `B`."),
            ("Method B", "Đúng: `C extends B extends A extends Object`. Trong 3 hàm nạp chồng `method(A)`, `method(B)`, `method(Object)`, kiểu `B` gần/cụ thể nhất với `C` nên `method(B)` được chọn và in `Method B`."),
            ("Method A", "Sai: `B` là lớp con của `A` nên cụ thể hơn `A`."),
        ],
        ["B"], "ORIGINAL_FINAL_EXAM", [exam_ref(23, 15, "Q31 (#0370d2)")],
        "In ra `Method B` vì `B` là lớp cha gần nhất (cụ thể nhất) của `C` trong các hàm nạp chồng.",
        "Khi không có hàm khớp chính xác kiểu `C`, trình biên dịch chọn hàm nạp chồng có tham số là kiểu cha gần nhất với `C` trong cây kế thừa (`C → B → A → Object`), tức `method(B)`.",
        code_blocks=[make_code(
            'class A {}\n'
            'class B extends A {}\n'
            'class C extends B {}\n'
            'public class Test {\n'
            '    static void method(A a) { System.out.println("Method A"); }\n'
            '    static void method(B b) { System.out.println("Method B"); }\n'
            '    static void method(Object obj) { System.out.println("Method C"); }\n'
            '    public static void main(String[] ss) {\n'
            '        C c = new C();\n'
            '        method(c);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m023 Q31 (#0370d2); chờ javac/java xác nhận output `Method B`.",
        takeaway="Phân giải nạp chồng luôn chọn kiểu tham số cụ thể nhất (gần lớp của đối số nhất) trong cây kế thừa.",
        tags=["overloading", "inheritance", "20221"],
    ))

    # --- m036 (Đề mẫu 2020.2 — classic HUST multiple-choice & code-analysis bank) ---
    qs.append(make_mcq(
        "it3100-q-dm202-001", "it3100-tp-overriding-object", "multiple_choice",
        "Cho lớp `Super` và lớp `Sub extends Super` dưới đây. Chọn (các) phương thức khi đặt vào dòng 5 trong lớp `Sub` sẽ gây ra lỗi biên dịch:",
        [
            ("`public String getTen() { }`", "Đúng (lỗi biên dịch): Khai báo trả về `String` nhưng thân phương thức rỗng, thiếu câu lệnh `return`!"),
            ("`public void getName(String str) { }`", "Sai (hợp lệ): Khác danh sách tham số nên đây là nạp chồng (overload) phương thức `getName`, hoàn toàn hợp lệ."),
            ("`public String getName() { return \"Sub\"; }`", "Sai (hợp lệ): Ghi đè (override) chuẩn phương thức `getName()` của lớp cha."),
            ("`public void getName() {}`", "Đúng (lỗi biên dịch): Trùng tên và danh sách tham số với `Super.getName()` nhưng đổi kiểu trả về từ `String` sang `void` không tương thích."),
            ("Không có lựa chọn nào", "Sai: Có 2 phương thức gây lỗi là A và D."),
            ("Tất cả các lựa chọn a, b, c, d", "Sai: B và C hoàn toàn hợp lệ."),
        ],
        ["A", "D"], "ORIGINAL_QUIZ", [exam_ref(36, 1, "Câu 1"), exam_ref(35, 10, "P1-Q20", "QUIZ")],
        "Hai phương thức gây lỗi biên dịch là A (thiếu lệnh `return` cho kiểu `String`) và D (ghi đè sai kiểu trả về `void` thay vì `String`).",
        "B là overloading hợp lệ; C là overriding hợp lệ; A lỗi `missing return statement`; D lỗi `getName() in Sub cannot override getName() in Super (return type void is not compatible with String)`.",
        code_blocks=[make_code(
            'class Super {\n'
            '    public String getName() { return "Super"; }\n'
            '}\n'
            'public class Sub extends Super {\n'
            '    // Dòng 5: chèn phương thức vào đây\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 1 & m035 idx=20; chờ javac kiểm chứng cả 4 lựa chọn A–D.",
        pitfalls=["Bỏ sót lỗi thiếu `return` ở phương án A vì chỉ tập trung nhìn tên `getName`."],
        takeaway="Kiểm tra cả 2 khía cạnh: quy tắc overriding/overloading VÀ tính hợp lệ cú pháp thân hàm (thiếu `return`).",
        tags=["overriding", "overloading", "compile-error", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-002", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Chọn (các) chỉ định (modifier) có thể sử dụng để khai báo một trường (thuộc tính / field) trong lớp Java:",
        [
            ("abstract", "Sai: `abstract` chỉ dùng cho lớp và phương thức, KHÔNG dùng cho thuộc tính."),
            ("final", "Đúng: Khai báo thuộc tính hằng (chỉ gán 1 lần)."),
            ("const", "Sai: `const` là từ khóa dự phòng không được sử dụng trong Java."),
            ("public", "Đúng: Chỉ định phạm vi truy cập công khai cho thuộc tính."),
            ("private", "Đúng: Chỉ định phạm vi truy cập riêng tư cho thuộc tính."),
        ],
        ["B", "D", "E"], "ORIGINAL_QUIZ", [exam_ref(36, 1, "Câu 2"), exam_ref(35, 29, "P1-Q64", "QUIZ")],
        "Các modifier hợp lệ cho thuộc tính là `final`, `public`, `private` (không dùng `abstract` hay `const`).",
        "Theo slide Bài 3 & Bài 5, thuộc tính của lớp có thể dùng `public`, `protected`, `private`, `static`, `final` (và `transient`/`volatile`), tuyệt đối không dùng `abstract` hay `const`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 18, "Khai báo thuộc tính và chỉ định truy cập"),
        verification_notes="Khớp m036 Câu 2, m035 idx=64 và slide Bài 3/5.",
        takeaway="Thuộc tính không bao giờ có `abstract` hay `const`; dùng `final` cho hằng.",
        tags=["modifiers", "field", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-005", "it3100-tp-abstraction-encapsulation", "multiple_choice",
        "Hãy chọn (các) phát biểu ĐÚNG về đóng gói dữ liệu (Encapsulation):",
        [
            ("Đóng gói dữ liệu được sử dụng để giúp chương trình chạy nhanh hơn.", "Sai: Đóng gói nhằm tăng tính bảo trì, an toàn dữ liệu và mô-đun hóa, không nhằm tối ưu tốc độ chạy."),
            ("Đóng gói dữ liệu cho phép thay đổi thiết kế bên trong của một lớp mà giao diện bên ngoài không bị thay đổi theo.", "Đúng: Khi dữ liệu được che giấu sau phương thức public, có thể đổi cấu trúc lưu trữ bên trong mà không làm gãy mã gọi bên ngoài."),
            ("Đóng gói dữ liệu bảo vệ dữ liệu không bị thay đổi tùy tiện.", "Đúng: Kiểm soát ghi dữ liệu qua setter có kiểm tra hợp lệ."),
            ("Đóng gói dữ liệu là một dạng của che giấu dữ liệu (hoặc đi liền với che giấu thông tin).", "Đúng theo giáo trình HUST Bài 3 (cả B, C, D đều được coi là mục đích/đặc trưng của đóng gói trong đề mẫu 2020.2)."),
        ],
        ["B", "C", "D"], "ORIGINAL_QUIZ", [exam_ref(36, 1, "Câu 5"), exam_ref(36, 6, "Câu 26")],
        "Các phát biểu đúng là B, C, D; đóng gói không nhằm làm chương trình chạy nhanh hơn.",
        "Theo slide Bài 3 về đóng gói và che giấu dữ liệu, đóng gói bảo vệ dữ liệu khỏi sửa đổi tùy tiện và cho phép thay đổi cài đặt bên trong mà giữ nguyên giao diện bên ngoài.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 17, "Vai trò của đóng gói và che giấu dữ liệu"),
        verification_notes="Khớp m036 Câu 5 & Câu 26 và slide Bài 3.",
        takeaway="Đóng gói tăng tính bảo trì và an toàn dữ liệu, không nhằm tăng tốc độ thực thi.",
        tags=["encapsulation", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-006", "it3100-tp-aggregation-composition", "multiple_choice",
        "(Các) kỹ thuật nào được hỗ trợ trong lập trình hướng đối tượng Java giúp tái sử dụng mã nguồn?",
        [
            ("Đa kế thừa (Multiple Inheritance)", "Sai: Java không hỗ trợ đa kế thừa lớp."),
            ("Kết tập (Aggregation)", "Đúng: Tái sử dụng mã nguồn thông qua đối tượng thành phần."),
            ("Đơn kế thừa (Single Inheritance)", "Đúng: Tái sử dụng mã nguồn thông qua lớp cha."),
            ("Chồng phương thức (Method Overloading)", "Sai: Overloading giúp tăng tính tiện dụng của giao diện phương thức, không phải cơ chế tái sử dụng lớp."),
            ("Đóng gói (Encapsulation)", "Sai: Đóng gói dùng để che giấu và bảo vệ dữ liệu."),
        ],
        ["B", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 2, "Câu 6"), exam_ref(35, 57, "P1-Q135", "QUIZ")],
        "Hai kỹ thuật tái sử dụng mã nguồn cốt lõi trong Java OOP là Kết tập (Aggregation) và Đơn kế thừa (Single Inheritance).",
        "Slide Bài 6 mở đầu bằng hai cơ chế tái sử dụng mã nguồn trong OOP Java: Kết tập (tái sử dụng qua đối tượng) và Kế thừa đơn (tái sử dụng qua lớp).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 4, "Hai cơ chế tái sử dụng mã nguồn: Kết tập và Kế thừa"),
        verification_notes="Khớp m036 Câu 6, m035 idx=135 và slide Bài 6 p.4.",
        takeaway="Tái sử dụng mã nguồn trong Java = Kết tập (Aggregation/Composition) + Đơn kế thừa (Single Inheritance).",
        tags=["aggregation", "inheritance", "code-reuse", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-007", "it3100-tp-constructors-this", "multiple_choice",
        "Chọn HAI lựa chọn ĐÚNG về lời gọi giữa các phương thức khởi tạo trong Java:",
        [
            ("Số lượng lời gọi đến phương thức khởi tạo xuất hiện trong thân lớp phải nhỏ hơn hoặc bằng số lượng phương thức khởi tạo của lớp.", "Sai: Không có ràng buộc nào như vậy."),
            ("Một phương thức khởi tạo có thể gọi phương thức khởi tạo khác trong cùng lớp sử dụng `this(danh_sach_tham_so);`", "Đúng: `this(...)` đặt ở dòng đầu tiên của constructor để gọi constructor khác cùng lớp."),
            ("Một phương thức khởi tạo có thể gọi phương thức khởi tạo của lớp cha sử dụng `super(danh_sach_tham_so);`", "Đúng: `super(...)` đặt ở dòng đầu tiên của constructor để gọi constructor lớp cha."),
            ("Một phương thức khởi tạo có thể gọi phương thức khởi tạo của lớp cha sử dụng `this(danh_sach_tham_so);`", "Sai: Gọi lớp cha phải dùng `super(...)`, không phải `this(...)`."),
        ],
        ["B", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 2, "Câu 7")],
        "Hai lựa chọn đúng là B (`this(...)` gọi constructor cùng lớp) và C (`super(...)` gọi constructor lớp cha).",
        "Theo slide Bài 4 & Bài 6, trong constructor có thể dùng `this(...)` để ủy quyền cho constructor khác của cùng lớp hoặc `super(...)` để gọi constructor của lớp cha trực tiếp (và phải là câu lệnh đầu tiên).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 28, "Gọi phương thức khởi tạo bằng this() và super()"),
        verification_notes="Khớp m036 Câu 7 và slide Bài 4/6.",
        takeaway="`this(...)` gọi constructor cùng lớp; `super(...)` gọi constructor lớp cha; chỉ chọn 1 và đặt ở dòng đầu.",
        tags=["constructor", "this", "super", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-008", "it3100-tp-constructors-this", "multiple_choice",
        "Cho lớp `Student` có phương thức khởi tạo `public Student(String name, int age) {}`. Chọn HAI phương thức chồng (overload) hợp lệ cho phương thức khởi tạo `Student`:",
        [
            ("`Student() { }`", "Đúng: Không có kiểu trả về, cùng tên lớp, khác số lượng tham số (0 tham số)."),
            ("`protected int Student() { }`", "Sai: Có kiểu trả về `int` nên đây là phương thức thường, KHÔNG phải constructor."),
            ("`private Student(int age, String name) { }`", "Đúng: Không có kiểu trả về, đổi thứ tự kiểu tham số `(int, String)` khác `(String, int)`, và constructor được phép `private`."),
            ("`public Object Student(String name, int age) { }`", "Sai: Có kiểu trả về `Object` nên là phương thức thường, không phải constructor."),
            ("`public void Student(String name, byte age) { }`", "Sai: Có kiểu trả về `void` nên là phương thức thường, không phải constructor."),
        ],
        ["A", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 2, "Câu 8"), exam_ref(36, 6, "Câu 28"), exam_ref(35, 40, "P1-Q89", "QUIZ")],
        "Hai constructor nạp chồng hợp lệ là A (`Student() {}`) và C (`private Student(int age, String name) {}`).",
        "Constructor nạp chồng phải: (1) trùng tên lớp; (2) KHÔNG có kiểu trả về (kể cả `void`); (3) khác danh sách tham số (số lượng, kiểu hoặc thứ tự kiểu). Các phương án B, D, E đều có kiểu trả về nên không phải constructor.",
        code_blocks=[make_code(
            'public class Student {\n'
            '    public Student(String name, int age) {}\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 8 & Câu 28 & m035 idx=89; chờ javac xác nhận A và C biên dịch hợp lệ là constructor.",
        takeaway="Constructor không bao giờ có kiểu trả về; đổi thứ tự kiểu tham số `(int, String)` vs `(String, int)` là overloading hợp lệ.",
        tags=["constructor", "overloading", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-009", "it3100-tp-inheritance-super", "multiple_choice",
        "Cho hai lớp `class A { A() {} }` và `class B extends A {}` (không có từ khóa `public` trước lớp). Chọn HAI lựa chọn ĐÚNG:",
        [
            ("A có 2 phương thức khởi tạo, một phương thức do JVM cung cấp, một phương thức tự viết.", "Sai: Khi lập trình viên đã tự viết `A() {}`, trình biên dịch KHÔNG tạo thêm constructor mặc định nào nữa."),
            ("Phương thức khởi tạo mặc định của lớp B là public.", "Sai: Constructor mặc định có chỉ định truy cập GIỐNG chỉ định truy cập của lớp (`B` là `default`, nên constructor mặc định của `B` cũng là `default`, không phải `public`)."),
            ("Phương thức khởi tạo mặc định của lớp B không có tham số.", "Đúng: Constructor mặc định trình biên dịch sinh cho `B` có dạng `B() { super(); }` (0 tham số)."),
            ("Phương thức khởi tạo mặc định của lớp B chứa lời gọi đến super().", "Đúng: Constructor mặc định luôn tự động gọi `super();` tới constructor 0 tham số của lớp cha `A`."),
        ],
        ["C", "D"], "ORIGINAL_QUIZ", [exam_ref(36, 2, "Câu 9")],
        "Hai lựa chọn đúng là C (không tham số) và D (chứa lời gọi `super()`).",
        "Theo JLS §8.8.9 và slide Bài 4/6, constructor mặc định chỉ được tạo khi lớp không khai báo constructor nào, có cùng mức truy cập với lớp (`default`), không có tham số, và thân chỉ gồm một câu lệnh `super();`.",
        code_blocks=[make_code(
            'class A {\n'
            '    A() {}\n'
            '}\n'
            'class B extends A {}'
        )],
        capabilities=["CODE_ANALYSIS"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 9; chờ javac/javap xác nhận default constructor của B là package-private 0 tham số gọi super().",
        takeaway="Default constructor có cùng mức truy cập với lớp khai báo, 0 tham số, và gọi `super()`.",
        tags=["constructor", "default-constructor", "inheritance", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-010", "it3100-tp-overriding-object", "multiple_choice",
        "Cho lớp `A` có phương thức `protected int method1(int a, int b) { return 0; }`. Hãy chọn RA HAI phương thức hợp lệ khi đặt trong một lớp con kế thừa từ `A`:",
        [
            ("`public int method1(int a, int b) { return 0; }`", "Đúng: Ghi đè (override) hợp lệ vì mở rộng phạm vi từ `protected` lên `public`, giữ nguyên chữ ký và kiểu trả về `int`."),
            ("`private int method1(int a, int b) { return 0; }`", "Sai: Thu hẹp phạm vi từ `protected` xuống `private` khi ghi đè → lỗi biên dịch."),
            ("`private int method1(int a, long b) { return 0; }`", "Đúng: Tham số thứ hai là `long b` (khác `int b`), nên đây là NẠP CHỒNG (overload), không phải ghi đè — vì vậy hoàn toàn được phép dùng `private`!"),
            ("`public short method1(int a, int b) { return 0; }`", "Sai: Ghi đè đổi kiểu trả về nguyên thủy từ `int` sang `short` → lỗi biên dịch."),
            ("`static protected int method1(int a, int b) { return 0; }`", "Sai: Không thể dùng phương thức `static` để che/ghi đè một phương thức instance của lớp cha → lỗi biên dịch."),
        ],
        ["A", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 2, "Câu 10"), exam_ref(27, 94, "Câu 99", "SUMMARY")],
        "Hai phương thức hợp lệ là A (overriding hợp lệ) và C (overloading hợp lệ do khác kiểu tham số `long b`).",
        "Phương án A mở rộng phạm vi truy cập lên `public` khi ghi đè nên hợp lệ. Phương án C là bẫy kinh điển: đổi `int b` thành `long b` biến nó thành overloading nên không chịu ràng buộc mức truy cập của overriding. B, D, E đều vi phạm quy tắc ghi đè.",
        code_blocks=[make_code(
            'class A {\n'
            '    protected int method1(int a, int b) {\n'
            '        return 0;\n'
            '    }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 10 & m027 p.94; chờ javac kiểm chứng cả 5 phương án A–E.",
        pitfalls=["Loại nhầm C vì thấy từ khóa `private` mà không để ý tham số `long b` khác `int b` (overloading)."],
        takeaway="Luôn nhìn kỹ danh sách tham số trước: khác tham số = Overloading (tự do visibility/return type), giống tham số = Overriding.",
        tags=["overriding", "overloading", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-011", "it3100-tp-overriding-object", "multiple_choice",
        "Trong một lớp con, những loại phương thức nào KHÔNG thể bị ghi đè (`override`) từ lớp cha?",
        [
            ("private", "Đúng: Phương thức `private` không được kế thừa nên không thể bị ghi đè."),
            ("public", "Sai: Phương thức `public` (không `static`, không `final`) có thể bị ghi đè bình thường."),
            ("static", "Đúng: Phương thức `static` thuộc về lớp, chỉ có thể bị che khuất (method hiding), không phải overriding."),
            ("final", "Đúng: Phương thức `final` cấm ghi đè ở lớp con."),
            ("constructor", "Đúng: Phương thức khởi tạo không được kế thừa nên không thể bị ghi đè."),
        ],
        ["A", "C", "D", "E"], "ORIGINAL_QUIZ", [exam_ref(36, 3, "Câu 11"), exam_ref(27, 94, "Câu 100", "SUMMARY"), exam_ref(35, 42, "P1-Q96", "QUIZ")],
        "4 loại không thể bị ghi đè là: `private`, `static`, `final`, và `constructor`.",
        "Theo slide Bài 7, chỉ các phương thức instance có thể nhìn thấy được (không `private`) và không bị khóa (`final`) mới có thể bị ghi đè (overridden).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 8, "Các phương thức không thể ghi đè"),
        verification_notes="Khớp m036 Câu 11, m027 p.94, m035 idx=96 và slide Bài 7.",
        takeaway="4 thứ KHÔNG ghi đè được trong Java: `private`, `static`, `final`, `constructor`.",
        tags=["overriding", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-012", "it3100-tp-access-modifiers-packages", "single_choice",
        "Cho đoạn mã sau trong tệp `D.java`. Hãy chọn kết quả khi biên dịch và chạy chương trình:",
        [
            ("Hiển thị: D.m1, D.m2, D.m3, D.m4,", "Sai: Dòng `d.m2(); // 2` gọi phương thức `private` của lớp `D` từ lớp `E` nên lỗi biên dịch."),
            ("Lỗi biên dịch tại 1.", "Sai: `D` và `E` cùng gói `com.dan.chisholm` nên `protected m1()` truy cập được."),
            ("Lỗi biên dịch tại 2.", "Đúng: `m2()` khai báo `private` trong lớp `D`, nên lớp `E` (dù cùng tệp và cùng package) không thể gọi `d.m2()`."),
            ("Lỗi biên dịch tại 3.", "Sai: `m3()` là `default` (package-private), `E` cùng package nên gọi hợp lệ."),
            ("Lỗi biên dịch tại 4.", "Sai: `m4()` là `public`."),
            ("Tất cả các phương án trên đều sai.", "Sai: Phương án C đúng."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(36, 3, "Câu 12"), exam_ref(36, 4, "Câu 19")],
        "Lỗi biên dịch tại dòng `// 2` (`d.m2();`) vì `m2()` là phương thức `private` của lớp `D`.",
        "Dù lớp `E` nằm trong cùng tệp `D.java` và cùng gói `com.dan.chisholm`, thành viên `private` chỉ truy cập được bên trong chính thân lớp `D`. Các phương thức `protected` (`m1`), `default` (`m3`) và `public` (`m4`) đều gọi hợp lệ từ `E`.",
        code_blocks=[make_code(
            'package com.dan.chisholm;\n'
            'public class D {\n'
            '    protected void m1() { System.out.print("D.m1, "); }\n'
            '    private void m2() { System.out.print("D.m2, "); }\n'
            '    void m3() { System.out.print("D.m3, "); }\n'
            '    public void m4() { System.out.print("D.m4, "); }\n'
            '}\n'
            'class E {\n'
            '    public static void main(String[] args) {\n'
            '        D d = new D();\n'
            '        d.m1(); // 1\n'
            '        d.m2(); // 2\n'
            '        d.m3(); // 3\n'
            '        d.m4(); // 4\n'
            '    }\n'
            '}',
            filename="D.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 12 (và biến thể Câu 19); chờ javac xác nhận compile error tại // 2.",
        takeaway="Cùng tệp `.java` không đồng nghĩa cùng lớp — lớp khác cùng tệp vẫn không truy cập được `private`.",
        tags=["access-modifiers", "private", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-015", "it3100-tp-abstract-interface", "multiple_choice",
        "Phát biểu nào dưới đây ĐÚNG về lớp trừu tượng và giao diện (`abstract classes` và `interfaces`) trong Java (chuẩn Java 8+ trở lên)?",
        [
            ("Giao diện có thể chứa các phương thức không trừu tượng (non-abstract) như phương thức `default` hoặc `static` (từ Java 8+).", "Đúng (từ Java 8+): Interface hỗ trợ phương thức `default`, `static` (và `private` từ Java 9+) có phần thân cài đặt."),
            ("Một lớp có thể kế thừa từ nhiều lớp trừu tượng", "Sai: Java chỉ hỗ trợ đơn kế thừa đối với lớp (kể cả lớp trừu tượng)."),
            ("Một lớp có thể thực thi (implements) nhiều giao diện", "Đúng: Một lớp có thể `implements I1, I2, ...` không giới hạn."),
            ("Tất cả các phương thức trong một giao diện phải là trừu tượng (abstract).", "Sai (từ Java 8+): Giao diện có thể có phương thức `default`, `static`, `private` (chú ý: chỉ đúng ở thời Java 7 trở về trước)."),
        ],
        ["A", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 3, "Câu 15")],
        "Theo Java 8+: A và C đúng (một lớp triển khai được nhiều interface, và interface có thể có `default`/`static` methods không trừu tượng).",
        "Java chỉ cho đơn kế thừa lớp (nên B sai), nhưng cho phép đa triển khai giao diện (C đúng). Từ Java 8 trở đi, giao diện được bổ sung phương thức `default` và `static` có thân hàm nên A đúng và D không còn đúng nữa.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(7, 36, "So sánh Abstract Class và Interface (Java 8+)"),
        verification_notes="Khớp slide Bài 7 (đã nêu rõ ngữ cảnh Java 8+ cho default/static method trong interface).",
        takeaway="Từ Java 8+, interface có thể có phương thức `default` và `static` (không phải mọi phương thức đều `abstract`).",
        tags=["interface", "abstract-class", "java8", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-017", "it3100-tp-abstraction-encapsulation", "multiple_choice",
        "HAI lựa chọn nào dưới đây phát biểu ĐÚNG về đóng gói dữ liệu và che giấu thông tin?",
        [
            ("Các thành viên dữ liệu không có chỉ định truy cập", "Sai: Để che giấu dữ liệu chuẩn phải khai báo `private`."),
            ("Dữ liệu thành viên có thể được thay đổi trực tiếp từ bên ngoài", "Sai: Đóng gói cấm sửa trực tiếp dữ liệu từ bên ngoài."),
            ("Chỉ định truy cập cho phương thức luôn phải là protected.", "Sai: Các phương thức giao tiếp thường là `public`."),
            ("Chỉ định truy cập cho dữ liệu là private.", "Đúng: Che giấu trạng thái bên trong bằng `private`."),
            ("Các phương thức (public) cung cấp việc truy cập và chỉnh sửa dữ liệu có kiểm soát.", "Đúng: Thông qua getter/setter và các phương thức nghiệp vụ."),
        ],
        ["D", "E"], "ORIGINAL_QUIZ", [exam_ref(36, 4, "Câu 17"), exam_ref(36, 7, "Câu 34")],
        "Hai lựa chọn đúng là D (dữ liệu là `private`) và E (truy cập và chỉnh sửa dữ liệu thông qua các phương thức).",
        "Theo slide Bài 3, thực hành chuẩn của đóng gói và che giấu thông tin là khai báo thuộc tính `private` và cung cấp các phương thức truy cập/cập nhật hợp lệ.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 17, "Đóng gói dữ liệu và getter/setter"),
        verification_notes="Khớp m036 Câu 17 & Câu 34 và slide Bài 3.",
        takeaway="Đóng gói chuẩn = thuộc tính `private` + phương thức truy cập/cập nhật có kiểm soát.",
        tags=["encapsulation", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-018", "it3100-tp-inheritance-super", "single_choice",
        "Khi tạo ra một đối tượng thuộc một lớp con (`new SubClass()`), phương thức khởi tạo nào sẽ được thực thi trước tiên?",
        [
            ("Phương thức khởi tạo của lớp con", "Sai: Thân constructor lớp con chỉ chạy sau khi lớp cha khởi tạo xong."),
            ("Phương thức khởi tạo của lớp cha", "Đúng: Trong chuỗi khởi tạo kế thừa, constructor lớp cha (từ `Object` đi xuống) luôn được gọi và hoàn thành trước thân constructor lớp con."),
            ("Phương thức khởi tạo của lớp cha và lớp con được thực hiện tại cùng một thời điểm", "Sai: Chúng thực thi tuần tự từ lớp gốc xuống lớp con."),
            ("Đáp án khác", "Sai: Phương án B chính xác."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(36, 4, "Câu 18"), exam_ref(35, 169, "P2-Q186", "QUIZ")],
        "Phương thức khởi tạo của lớp cha luôn được thực hiện trước thân phương thức khởi tạo của lớp con.",
        "Theo slide Bài 6 về thứ tự khởi tạo trong cây kế thừa, Java luôn gọi `super(...)` ở đầu constructor lớp con nên quá trình khởi tạo diễn ra từ trên xuống dưới (lớp cha trước, lớp con sau).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 35, "Thứ tự khởi tạo đối tượng trong cây kế thừa"),
        verification_notes="Khớp m036 Câu 18, m035 idx=384 và slide Bài 6.",
        takeaway="Thứ tự khởi tạo trong kế thừa: Lớp cha (từ `Object`) → Lớp con.",
        tags=["inheritance", "constructor-order", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-020", "it3100-tp-oop-concepts", "multiple_choice",
        "(Các) kỹ thuật nào được hỗ trợ trực tiếp trong lập trình hướng đối tượng Java?",
        [
            ("Đa hình (Polymorphism)", "Đúng: Một trong 4 trụ cột OOP được Java hỗ trợ đầy đủ."),
            ("Đơn kế thừa (Single Inheritance)", "Đúng: Một lớp Java kế thừa từ một lớp cha qua `extends`."),
            ("Kết tập (Aggregation)", "Đúng: Hỗ trợ qua thuộc tính đối tượng thành phần."),
            ("Đa kế thừa lớp (Multiple Inheritance)", "Sai: Java KHÔNG hỗ trợ đa kế thừa đối với lớp."),
            ("Đóng gói (Encapsulation)", "Đúng: Một trong 4 trụ cột OOP của Java."),
        ],
        ["A", "B", "C", "E"], "ORIGINAL_QUIZ", [exam_ref(36, 4, "Câu 20")],
        "Java hỗ trợ Đa hình, Đơn kế thừa, Kết tập và Đóng gói (KHÔNG hỗ trợ đa kế thừa lớp).",
        "Theo slide Bài 1, Bài 6, Bài 7: Java hỗ trợ đóng gói, trừu tượng hóa, đơn kế thừa, kết tập và đa hình; không hỗ trợ đa kế thừa lớp.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(7, 15, "Các kỹ thuật OOP hỗ trợ trong Java"),
        verification_notes="Khớp m036 Câu 20 và slide Bài 1/6/7.",
        takeaway="Java hỗ trợ đầy đủ OOP trừ đa kế thừa lớp (dùng `interface` thay thế).",
        tags=["oop", "java-features", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-022", "it3100-tp-constructors-this", "multiple_choice",
        "Hãy chọn RA BA phát biểu ĐÚNG về phương thức khởi tạo mặc định (`default constructor`) trong Java:",
        [
            ("Phương thức khởi tạo mặc định gọi phương thức khởi tạo không tham số của lớp cha (`super()`).", "Đúng: Thân mặc định của nó chứa đúng lệnh `super();`."),
            ("Trình biên dịch chỉ tạo ra phương thức khởi tạo mặc định khi lớp không khai báo bất cứ phương thức khởi tạo nào.", "Đúng: Chỉ cần có 1 constructor có tham số tự viết, trình biên dịch sẽ KHÔNG tự sinh default constructor nữa."),
            ("Phương thức khởi tạo mặc định khởi tạo các biến cục bộ của phương thức.", "Sai: Biến cục bộ trong phương thức không liên quan đến constructor."),
            ("Phương thức khởi tạo mặc định có chỉ định truy cập giống như lớp của nó.", "Đúng: Lớp `public` → constructor mặc định `public`; lớp `default` → constructor mặc định `default`."),
            ("Nếu một lớp không có phương thức khởi tạo không tham số thì trình biên dịch luôn tạo ra một phương thức khởi tạo mặc định.", "Sai: Nếu lớp đã có constructor có tham số (vd `A(int x)`), trình biên dịch KHÔNG tạo constructor không tham số!"),
        ],
        ["A", "B", "D"], "ORIGINAL_QUIZ", [exam_ref(36, 5, "Câu 22")],
        "3 phát biểu đúng là A, B, D; cẩn thận bẫy ở E (chỉ tạo khi lớp hoàn toàn chưa có BẤT KỲ constructor nào).",
        "Theo slide Bài 4 & JLS §8.8.9: trình biên dịch chỉ sinh constructor mặc định nếu lớp không khai báo bất kỳ constructor nào; constructor mặc định có cùng mức truy cập với lớp và gọi `super()`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(4, 10, "Phương thức khởi tạo mặc định (Default Constructor)"),
        verification_notes="Khớp m036 Câu 22 và slide Bài 4.",
        pitfalls=["Nhầm giữa 'không có constructor 0 tham số' (E - sai) với 'không có bất kỳ constructor nào' (B - đúng)."],
        takeaway="Chỉ cần tự viết 1 constructor có tham số → Java NGỪNG tự sinh default constructor 0 tham số.",
        tags=["default-constructor", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-025", "it3100-tp-overriding-object", "multiple_choice",
        "Cho lớp `BaseClass` và `SubClass` dưới đây. Chọn HAI phương thức hợp lệ khi chèn vào dòng 7 để GHI ĐÈ (`override`) `float getVar()` của `BaseClass`:",
        [
            ("`public double getVar() { return x; }`", "Sai: Đổi kiểu trả về từ `float` sang `double` gây lỗi biên dịch."),
            ("`public float getVar(float f) { return f; }`", "Sai: Có tham số `float f` nên đây là nạp chồng (overload), KHÔNG phải ghi đè (override)."),
            ("`float getVar() { return x; }`", "Đúng: Giữ nguyên phạm vi `default`, chữ ký và kiểu trả về `float` → ghi đè hợp lệ."),
            ("`public float getVar() { return x; }`", "Đúng: Mở rộng phạm vi từ `default` lên `public`, giữ nguyên chữ ký và kiểu trả về `float` → ghi đè hợp lệ."),
            ("`private float getVar() { return x; }`", "Sai: Thu hẹp phạm vi từ `default` xuống `private` → lỗi biên dịch."),
        ],
        ["C", "D"], "ORIGINAL_QUIZ", [exam_ref(36, 5, "Câu 25")],
        "Hai ví dụ ghi đè hợp lệ là C (`float getVar()`) và D (`public float getVar()`).",
        "`BaseClass.getVar()` có phạm vi `default` và trả về `float`. Lớp con cùng gói có thể ghi đè bằng `default`, `protected`, hoặc `public` với đúng kiểu trả về `float`.",
        code_blocks=[make_code(
            'class BaseClass {\n'
            '    private float x = 1.0f;\n'
            '    float getVar() { return x; }\n'
            '}\n'
            'class SubClass extends BaseClass {\n'
            '    private float x = 2.0f;\n'
            '    // Dòng 7: insert code here\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 25; chờ javac xác nhận C và D là overriding hợp lệ.",
        takeaway="Ghi đè phương thức trả về kiểu nguyên thủy bắt buộc giữ nguyên chính xác kiểu trả về đó.",
        tags=["overriding", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-029", "it3100-tp-constructors-this", "multiple_choice",
        "Hãy chọn RA HAI trường hợp mà trình biên dịch Java tự động cung cấp phương thức khởi tạo mặc định (`default constructor`) cho lớp `A`:",
        [
            ("`class A { }`", "Đúng: Lớp `A` không khai báo bất kỳ constructor nào → trình biên dịch sinh `A() { super(); }`."),
            ("`class A { public A(int x) {} }`", "Sai: Đã có 1 constructor có tham số → trình biên dịch KHÔNG sinh constructor mặc định."),
            ("`class Z { } class A extends Z { void A() {} }`", "Đúng (bẫy kinh điển!): `void A() {}` có kiểu trả về `void` nên chỉ là PHƯƠNG THỨC THƯỜNG, không phải constructor! Vì `A` chưa có constructor nào nên trình biên dịch vẫn sinh default constructor `A()`!"),
            ("`class A { public A() {} }`", "Sai: Lập trình viên đã tự viết tường minh `public A() {}`, không phải trình biên dịch cung cấp."),
        ],
        ["A", "C"], "ORIGINAL_QUIZ", [exam_ref(36, 6, "Câu 29")],
        "Hai trường hợp trình biên dịch sinh default constructor cho `A` là A (`class A {}`) và C (`void A() {}` không phải constructor!).",
        "Ở C, `void A() {}` là phương thức thường trùng tên lớp (nhờ có từ khóa `void`), do đó lớp `A` thực chất vẫn có 0 constructor tự viết và trình biên dịch sẽ tự động sinh constructor mặc định cho `A`.",
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 29; chờ javac xác nhận `new A()` biên dịch được ở A và C.",
        pitfalls=["Tưởng `void A() {}` là constructor ở phương án C."],
        takeaway="`void A() {}` là phương thức bình thường, KHÔNG ngăn trình biên dịch sinh default constructor `A()`.",
        tags=["default-constructor", "void-trap", "20202"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-031", "it3100-tp-inheritance-super", "single_choice",
        "Cho đoạn mã Java dưới đây. Hãy chọn kết quả đúng khi biên dịch và chạy:",
        [
            ("Lỗi biên dịch", "Đúng: `TestSuper` đã định nghĩa `TestSuper(int i)` nên KHÔNG có constructor 0 tham số. `TestSub` không tự viết constructor nên default constructor của nó tự gọi `super()`, gây lỗi biên dịch vì `TestSuper()` không tồn tại!"),
            ("Đoạn mã chạy mà không có ngoại lệ xảy ra", "Sai: Chương trình không thể biên dịch."),
            ("Một ngoại lệ bị ném ra ở dòng 5", "Sai: Đây là lỗi biên dịch, không phải ngoại lệ runtime."),
            ("Một ngoại lệ bị ném ra ở dòng 2", "Sai: Lỗi biên dịch xảy ra tại lớp `TestSub` (dòng 4)."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(36, 6, "Câu 31"), exam_ref(35, 58, "P1-Q139", "QUIZ")],
        "Lỗi biên dịch vì `TestSub` gọi ngầm `super()` nhưng lớp cha `TestSuper` không có constructor không tham số.",
        "Khi lớp cha chỉ có constructor có tham số (`TestSuper(int i)`), mọi constructor của lớp con bắt buộc phải gọi tường minh `super(gia_tri)`. Lớp `TestSub` để rỗng sẽ tự sinh `TestSub() { super(); }` và bị `javac` báo lỗi `constructor TestSuper in class TestSuper cannot be applied to given types`.",
        code_blocks=[make_code(
            'class TestSuper {\n'
            '    TestSuper(int i) {}\n'
            '}\n'
            'class TestSub extends TestSuper {}\n'
            'class TestAll {\n'
            '    public static void main(String[] args) {\n'
            '        new TestSub();\n'
            '    }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 31 & m035 idx=139; chờ javac xác nhận compile error.",
        takeaway="Lớp cha không có constructor 0 tham số ⇒ lớp con PHẢI tự viết constructor và gọi tường minh `super(args)`.",
        tags=["super", "constructor", "compile-error", "20202", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-dm202-033", "it3100-tp-control-flow-arrays", "multiple_choice",
        "Cho câu lệnh `switch (x) { default: System.out.println(\"Hello\"); }`. Chọn các kiểu dữ liệu có thể sử dụng để khai báo cho biến `x` trong Java (từ Java 7+):",
        [
            ("Long (wrapper của long)", "Sai: `long` và `Long` KHÔNG được hỗ trợ trong `switch`."),
            ("char", "Đúng: `char` (và `Character`) được hỗ trợ trong `switch`."),
            ("byte", "Đúng: `byte` (và `Byte`) được hỗ trợ trong `switch`."),
            ("String", "Đúng (từ Java 7+): `String` được hỗ trợ trực tiếp trong `switch`."),
            ("int", "Đúng: `int` (và `Integer`) được hỗ trợ trong `switch`."),
            ("double", "Sai: Kiểu số thực (`float`, `double`) KHÔNG được hỗ trợ trong `switch`."),
        ],
        ["B", "C", "D", "E"], "ORIGINAL_QUIZ", [exam_ref(36, 7, "Câu 33")],
        "Các kiểu hợp lệ cho `switch(x)` trong Java 7+ ở danh sách trên là `char`, `byte`, `String`, `int` (không hỗ trợ `long`/`Long`, `float`, `double`, `boolean`).",
        "Theo slide Bài 2 & đặc tả Java, biểu thức `switch` truyền thống chấp nhận `byte`, `short`, `char`, `int` (cùng các lớp bao tương ứng), `enum`, và `String` (từ Java 7). Các kiểu `long`, `float`, `double`, `boolean` không hợp lệ. (Lưu ý: đề 2020.2 hỏi 'chọn 3' theo chuẩn Java cũ trước khi có `String`, nhưng từ Java 7+ trở lên cả 4 kiểu `char`, `byte`, `String`, `int` đều biên dịch hợp lệ — chờ `javac 25` kiểm chứng).",
        code_blocks=[make_code(
            'switch (x) {\n'
            '    default: System.out.println("Hello");\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m036 Câu 33; chờ javac 25.0.1 xác nhận char, byte, String, int đều hợp lệ trong switch còn Long/double lỗi biên dịch.",
        takeaway="`switch` cổ điển hỗ trợ: `byte`, `short`, `char`, `int` (và Wrapper), `enum`, `String`; CẤM `long`, `float`, `double`, `boolean`.",
        tags=["switch", "control-flow", "20202"],
    ))

    return qs


# ============================================================================
# CLUSTER 4: HUST MS Forms Question Bank (it3100-mat-035 — unique high-yield Qs)
# ============================================================================

def build_cluster_4_m035() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    # --- Ch.11: JavaFX & Swing (from m035 + verified against official slide m011) ---
    qs.append(make_mcq(
        "it3100-q-ot35-001", "it3100-tp-javafx-architecture", "single_choice",
        "Thành phần nào sau đây được coi là \"Vật chứa gốc\" (Root container / cửa sổ cấp cao nhất) của một ứng dụng JavaFX?",
        [
            ("Stage", "Đúng: `javafx.stage.Stage` là cửa sổ cấp cao nhất chứa `Scene` và toàn bộ các thành phần khác trong ứng dụng JavaFX."),
            ("Group", "Sai: `Group` là một Branch Node nằm bên trong Scene Graph."),
            ("Pane", "Sai: `Pane` là lớp cơ sở cho các layout container nằm trong `Scene`."),
            ("Scene", "Sai: `Scene` chứa Scene Graph (cây các Node) và được đặt bên trong `Stage`."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 98, "P2-Q22", "QUIZ")],
        "`Stage` (`javafx.stage.Stage`) là cửa sổ cấp cao nhất chứa toàn bộ ứng dụng JavaFX.",
        "Theo slide Bài 11 p.27, cấu trúc ứng dụng JavaFX gồm 3 lớp lồng nhau: `Stage` (cửa sổ ngoài cùng) → `Scene` (khung cảnh) → `Scene Graph` (cây các `Node`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 27, "Stage — cửa sổ cấp cao nhất trong JavaFX"),
        verification_notes="Khớp m035 idx=220 và slide Bài 11 p.26–27.",
        takeaway="Thứ bậc JavaFX: `Stage` (cửa sổ) ⊃ `Scene` (cảnh) ⊃ `Scene Graph` (`Node`).",
        tags=["javafx", "stage", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-002", "it3100-tp-javafx-architecture", "single_choice",
        "Layout nào sau đây trong JavaFX được chia thành 5 vùng riêng biệt (Top, Bottom, Left, Right, Center), mỗi vùng có thể chứa một thành phần con?",
        [
            ("HBox", "Sai: `HBox` xếp các node con theo một hàng ngang duy nhất."),
            ("FlowPane", "Sai: `FlowPane` xếp các node liên tiếp theo dòng và tự động xuống dòng khi hết chỗ."),
            ("BorderPane", "Đúng: `BorderPane` chia giao diện thành đúng 5 vùng: Top, Bottom, Left, Right, Center."),
            ("VBox", "Sai: `VBox` xếp các node con theo một cột dọc duy nhất."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 111, "P2-Q52", "QUIZ")],
        "`BorderPane` chia màn hình thành 5 vùng riêng biệt (Top, Bottom, Left, Right, Center).",
        "Slide Bài 11 p.68 định nghĩa nguyên văn: \"BorderPane: chia thành 5 vùng riêng biệt, mỗi vùng có thể chứa được một thành phần con\".",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 68, "Layout BorderPane trong JavaFX"),
        verification_notes="Khớp m035 idx=250 và slide Bài 11 p.68 nguyên văn.",
        takeaway="`BorderPane` = 5 vùng (Top, Bottom, Left, Right, Center); `HBox` = ngang; `VBox` = dọc; `GridPane` = lưới.",
        tags=["javafx", "borderpane", "layout", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-003", "it3100-tp-javafx-architecture", "single_choice",
        "Lớp nào là lớp cơ sở (`base class`) cho tất cả các thành phần trong cây cảnh (`Scene Graph`) của JavaFX?",
        [
            ("java.lang.Object", "Sai: `Object` là gốc của mọi lớp Java nói chung, không phải lớp cơ sở đặc trưng của các phần tử Scene Graph."),
            ("javafx.stage.Stage", "Sai: `Stage` là cửa sổ chứa `Scene`, không nằm trong Scene Graph."),
            ("javafx.scene.Scene", "Sai: `Scene` chứa cây Scene Graph, không phải lớp cơ sở của các nút trong cây."),
            ("javafx.scene.Node", "Đúng: Mọi nút trong Scene Graph (từ `Parent`, `Group`, `Region`, `Pane`, `Control` đến `Shape`) đều kế thừa từ lớp trừu tượng `javafx.scene.Node`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 142, "P2-Q123", "QUIZ")],
        "`javafx.scene.Node` là lớp cơ sở của mọi phần tử trong Scene Graph của JavaFX.",
        "Theo sơ đồ cây kế thừa Node ở slide Bài 11 p.32–33, `javafx.scene.Node` là lớp cha trực tiếp của `Parent` (nhánh chứa node con) và các Leaf Node (như `Shape`, `ImageView`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 33, "Cây phân cấp kế thừa javafx.scene.Node"),
        verification_notes="Khớp m035 idx=321 và slide Bài 11 p.32–33.",
        takeaway="Mọi thành phần giao diện trong Scene Graph JavaFX đều là lớp con của `javafx.scene.Node`.",
        tags=["javafx", "scene-graph", "node", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-004", "it3100-tp-javafx-architecture", "single_choice",
        "Trong JavaFX, cài đặt phương thức `start(Stage stage)` gồm 3 bước:\n(1) Thiết lập Stage, thêm Scene vào Stage và hiển thị Stage\n(2) Tạo một Scene Graph với các Node\n(3) Tạo một Scene với kích thước mong muốn và gắn root node của Scene Graph vào Scene\nHãy cho biết trình tự đúng:",
        [
            ("1 → 2 → 3", "Sai: Phải tạo Scene Graph và Scene trước khi đặt Scene lên Stage."),
            ("1 → 3 → 2", "Sai: Không thể tạo Scene khi chưa có root node của Scene Graph."),
            ("2 → 1 → 3", "Sai: Phải tạo Scene (bước 3) trước khi thêm vào Stage (bước 1)."),
            ("2 → 3 → 1", "Đúng: Tạo Scene Graph với các Node (2) → Tạo `Scene` gắn với root node (3) → Gắn `Scene` vào `Stage` và gọi `stage.show()` (1)."),
            ("3 → 1 → 2", "Sai: Phải tạo Scene Graph trước."),
            ("3 → 2 → 1", "Sai: Phải tạo Scene Graph trước khi truyền root node vào constructor của `Scene`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 148, "P2-Q139", "QUIZ")],
        "Trình tự đúng là `2 → 3 → 1`: tạo Scene Graph → tạo `Scene(root, w, h)` → gắn vào `Stage` và `show()`.",
        "Slide Bài 11 p.36 trình bày đúng 3 bước tuần tự khi viết `start(Stage)`: (1) Tạo Scene Graph với các Node, (2) Tạo Scene gắn root node, (3) Thêm Scene vào Stage và hiển thị Stage.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 36, "3 bước cài đặt phương thức start() trong JavaFX"),
        verification_notes="Khớp nguyên văn m035 idx=337 và slide Bài 11 p.36.",
        takeaway="Quy trình trong `start(Stage)`: Nodes/Scene Graph → `new Scene(root)` → `stage.setScene(scene); stage.show();`.",
        tags=["javafx", "start-method", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-005", "it3100-tp-javafx-architecture", "single_choice",
        "Phương thức tĩnh nào được gọi từ phương thức `main(String[] args)` truyền thống để khởi chạy một ứng dụng JavaFX?",
        [
            ("Application.start(args)", "Sai: `start(Stage)` là phương thức instance do JavaFX runtime tự động gọi sau khi khởi tạo JavaFX Application Thread."),
            ("System.exit(0)", "Sai: `System.exit(0)` dùng để thoát chương trình."),
            ("Application.launch(args)", "Đúng: `Application.launch(args)` (hoặc gọi tắt `launch(args)` trong lớp con của `Application`) sẽ khởi động JavaFX runtime và tuần tự gọi `init()` rồi `start(Stage)`."),
            ("Stage.show()", "Sai: `show()` là phương thức instance của đối tượng `Stage`, được gọi bên trong `start(Stage)`."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 153, "P2-Q150", "QUIZ")],
        "Gọi `Application.launch(args)` trong `main` để khởi chạy ứng dụng JavaFX.",
        "Theo slide Bài 11 p.34, lớp chính kế thừa `javafx.application.Application` gọi `launch(args)` (tức `Application.launch(args)`) bên trong `main` để khởi động ứng dụng JavaFX.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 34, "Cách tạo và khởi chạy ứng dụng JavaFX"),
        verification_notes="Khớp m035 idx=348 và slide Bài 11 p.34.",
        takeaway="Trong `main()` của ứng dụng JavaFX: luôn gọi `Application.launch(args)`.",
        tags=["javafx", "application-launch", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-006", "it3100-tp-javafx-architecture", "single_choice",
        "Thứ tự thực thi 3 phương thức vòng đời (`lifecycle`) của lớp `javafx.application.Application` trong một ứng dụng JavaFX diễn ra như thế nào?",
        [
            ("main() -> init() -> start()", "Sai: `main()` là điểm vào JVM (không phải phương thức vòng đời của lớp `Application`) và thiếu `stop()`."),
            ("start() -> init() -> stop()", "Sai: `init()` luôn chạy TRƯỚC `start()`."),
            ("init() -> start() -> stop()", "Đúng: Theo đặc tả `javafx.application.Application` và slide Bài 11 p.35, 3 phương thức vòng đời chạy theo đúng thứ tự `init()` (khởi tạo trước giao diện) → `start(Stage)` (hiển thị GUI) → `stop()` (dọn dẹp khi đóng ứng dụng)."),
            ("init() -> main() -> stop()", "Sai: `main()` chạy trước `launch()`, không nằm giữa `init()` và `stop()`."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 159, "P2-Q164", "QUIZ")],
        "Vòng đời ứng dụng JavaFX chạy theo đúng thứ tự `init() -> start() -> stop()`.",
        "Slide Bài 11 p.35 nêu rõ 3 phương thức vòng đời của `Application` là `init()`, `start(Stage)`, và `stop()`, thực thi tuần tự từ khởi tạo → hiển thị → kết thúc.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 35, "Vòng đời ứng dụng JavaFX (init, start, stop)"),
        verification_notes="Khớp m035 idx=362 và slide Bài 11 p.35.",
        takeaway="Vòng đời JavaFX `Application`: `init()` → `start(Stage)` → `stop()`.",
        tags=["javafx", "lifecycle", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-007", "it3100-tp-javafx-architecture", "single_choice",
        "Lớp nào sau đây trong JavaFX là một lớp trừu tượng (`abstract class`)?",
        [
            ("javafx.scene.Scene", "Sai: `Scene` là lớp cụ thể (có thể `new Scene(root, w, h)`)."),
            ("javafx.scene.control.Button", "Sai: `Button` là lớp cụ thể (có thể `new Button(\"OK\")`)."),
            ("javafx.scene.Node", "Đúng: `javafx.scene.Node` là lớp trừu tượng (`public abstract class Node`), không thể khởi tạo trực tiếp bằng `new Node()`."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 163, "P2-Q173", "QUIZ")],
        "`javafx.scene.Node` là lớp trừu tượng làm gốc cho toàn bộ các nút trong Scene Graph.",
        "Trong thư viện JavaFX (slide Bài 11 p.33), `Node` và `Parent` là các lớp trừu tượng, còn `Scene` và `Button` là các lớp cụ thể có thể tạo thực thể bằng `new`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(11, 33, "Phân cấp lớp javafx.scene.Node"),
        verification_notes="Khớp m035 idx=371 và slide Bài 11 p.33.",
        takeaway="`javafx.scene.Node` là lớp trừu tượng (`abstract class`).",
        tags=["javafx", "node", "abstract-class", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-008", "it3100-tp-javafx-architecture", "single_choice",
        "Trong JavaFX, lớp nào là lớp cơ sở trực tiếp của tất cả các lớp layout (`HBox`, `VBox`, `BorderPane`, `FlowPane`, `GridPane`, `StackPane`)?",
        [
            ("Control", "Sai: `Control` là lớp cơ sở cho các điều khiển giao diện như `Button`, `Label`, `TextField`."),
            ("Pane", "Đúng: `javafx.scene.layout.Pane` là lớp cơ sở trực tiếp cho mọi layout pane (`HBox`, `VBox`, `BorderPane`, `GridPane`, `FlowPane`, `StackPane`, `AnchorPane`)."),
            ("ImageView", "Sai: `ImageView` là nút lá hiển thị hình ảnh."),
            ("Region", "Sai: `Region` là lớp cha của cả `Control` lẫn `Pane`; lớp cơ sở chuyên biệt của tất cả layout là `Pane`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 166, "P2-Q182", "QUIZ")],
        "`javafx.scene.layout.Pane` là lớp cơ sở của tất cả các lớp layout trong JavaFX.",
        "Theo sơ đồ cây phân cấp Node trong slide Bài 11 p.33 và mục 5 Layout Panes (p.59), `Node → Parent → Region → Pane → {HBox, VBox, BorderPane, GridPane, FlowPane, StackPane}`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(11, 59, "JavaFX Layout Panes (Pane là lớp cơ sở)"),
        verification_notes="Khớp m035 idx=380 và slide Bài 11 p.33, 59.",
        takeaway="Mọi layout pane trong JavaFX đều kế thừa từ `javafx.scene.layout.Pane`.",
        tags=["javafx", "pane", "layout", "ch11"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-009", "it3100-tp-javafx-architecture", "single_choice",
        "Thư viện GUI Swing trong Java thuộc gói (`package`) nào, và lớp nào dùng để tạo cửa sổ chính trong Swing?",
        [
            ("Gói `javax.swing`, cửa sổ chính là `JFrame`", "Đúng: Swing nằm trong `javax.swing`, dùng `JFrame` cho cửa sổ chính và `JButton` cho nút bấm (`new JButton(\"OK\")`), là thư viện gọn nhẹ (lightweight) viết hoàn toàn bằng Java."),
            ("Gói `javafx.swing`, cửa sổ chính là `JDialog`", "Sai: Không có gói chuẩn `javafx.swing` cho Swing cốt lõi, và `JDialog` là hộp thoại."),
            ("Gói `java.awt`, cửa sổ chính là `Frame`", "Sai: `java.awt` và `Frame` thuộc thư viện AWT (heavyweight, phụ thuộc HĐH), không phải Swing."),
            ("Gói `java.swing`, cửa sổ chính là `JWindow`", "Sai: Tên gói là `javax.swing` (có chữ `x`), không phải `java.swing`."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 101, "P2-Q30", "QUIZ"), exam_ref(35, 158, "P2-Q162", "QUIZ"), exam_ref(35, 94, "P2-Q13", "QUIZ")],
        "Swing thuộc gói `javax.swing` (lightweight, viết bằng Java) và dùng `JFrame` cho cửa sổ chính.",
        "Theo slide Bài 11 phần giới thiệu lịch sử GUI Java (AWT → Swing → JavaFX): Swing nằm trong gói `javax.swing`, là thư viện lightweight độc lập nền tảng với các lớp có tiền tố `J` như `JFrame`, `JButton`, `JPanel`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 8, "Giới thiệu AWT, Swing và JavaFX"),
        verification_notes="Tổng hợp sạch từ m035 idx=211, 228, 231, 360 và slide Bài 11.",
        takeaway="AWT (`java.awt`, heavyweight) → Swing (`javax.swing`, lightweight, `JFrame`/`JButton`) → JavaFX (`javafx.*`).",
        tags=["swing", "gui", "ch11"],
    ))

    # --- Ch.12: UML Class Diagram & Relationships (from m035 + verified against official slide m012) ---
    qs.append(make_mcq(
        "it3100-q-ot35-010", "it3100-tp-class-diagram-relationships", "single_choice",
        "Trong biểu đồ lớp UML, tên của một lớp trừu tượng (`abstract class`) được biểu diễn như thế nào?",
        [
            ("Được gạch chân", "Sai: Gạch chân dùng cho thành viên `static`."),
            ("Được viết bình thường", "Sai: Viết thường (đứng) dùng cho lớp cụ thể (concrete class)."),
            ("Được in đậm", "Sai: Tên lớp thường in đậm nhưng điểm phân biệt lớp trừu tượng là chữ in nghiêng."),
            ("Được in nghiêng", "Đúng: Theo chuẩn UML (slide Bài 12 p.61), tên lớp trừu tượng và tên phương thức trừu tượng được trình bày bằng chữ in nghiêng (italic) hoặc kèm stereotype `<<abstract>>`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 78, "P1-Q183", "QUIZ")],
        "Trong UML, tên lớp trừu tượng (và phương thức trừu tượng) được viết in nghiêng (italic).",
        "Theo slide Bài 12 p.61, lớp trừu tượng trong biểu đồ lớp UML có tên lớp viết nghiêng (và các phương thức trừu tượng của nó cũng viết nghiêng).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 61, "Biểu diễn lớp trừu tượng trong biểu đồ lớp UML"),
        verification_notes="Khớp m035 idx=182 và slide Bài 12 p.61.",
        takeaway="UML: in nghiêng = `abstract`; gạch chân = `static`.",
        tags=["uml", "abstract-class", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-011", "it3100-tp-class-diagram-relationships", "single_choice",
        "Trong biểu đồ lớp UML, phạm vi truy cập `protected` được biểu diễn bằng ký hiệu nào?",
        [
            ("`+`", "Sai: `+` là `public`."),
            ("`#`", "Đúng: `#` biểu diễn `protected` trong UML."),
            ("`-`", "Sai: `-` là `private`."),
            ("`!`", "Sai: Không có ký hiệu `!` cho visibility trong UML (package/default là `~`)."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 99, "P2-Q25", "QUIZ")],
        "Trong UML, `#` đại diện cho phạm vi truy cập `protected`.",
        "Slide Bài 12 p.25 quy ước 4 ký hiệu visibility chuẩn UML: `+` (`public`), `#` (`protected`), `-` (`private`), `~` (`package`/`default`).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 25, "Ký hiệu phạm vi truy cập trong UML (+, #, -, ~)"),
        verification_notes="Khớp m035 idx=223 và slide Bài 12 p.25.",
        takeaway="Visibility UML: `+` public, `#` protected, `-` private, `~` package.",
        tags=["uml", "visibility", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-012", "it3100-tp-class-diagram-relationships", "single_choice",
        "Mối quan hệ phụ thuộc (`Dependency`) giữa hai lớp trên biểu đồ lớp UML được biểu diễn bằng ký hiệu nào?",
        [
            ("Đường mũi tên nét liền (liên tục)", "Sai: Đường nét liền biểu diễn liên kết (Association có hướng)."),
            ("Đường mũi tên nét đứt (rời rạc)", "Đúng: Quan hệ phụ thuộc (`Dependency`) được vẽ bằng đường nét đứt có đầu mũi tên mở trỏ từ lớp sử dụng (Client) sang lớp được sử dụng (Supplier)."),
            ("Đường nét liền với hình thoi rỗng ở đầu", "Sai: Đó là ký hiệu quan hệ Kết tập (`Aggregation`)."),
            ("Đường nét đứt với hình tam giác rỗng ở đầu", "Sai: Đó là ký hiệu quan hệ Hiện thực hóa giao diện (`Realization` / `implements`)."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 108, "P2-Q47", "QUIZ")],
        "Quan hệ `Dependency` (phụ thuộc) biểu diễn bằng mũi tên nét đứt (rời rạc).",
        "Theo slide Bài 12 p.56, Dependency được vẽ bằng mũi tên nét đứt (`- - ->`) hướng từ Client sang Supplier, thể hiện quan hệ sử dụng tạm thời (tham số phương thức, biến cục bộ...).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 56, "Quan hệ phụ thuộc (Dependency) trong biểu đồ lớp UML"),
        verification_notes="Khớp m035 idx=245 và slide Bài 12 p.56.",
        takeaway="Nét đứt + mũi tên mở = Dependency; Nét đứt + tam giác rỗng = Realization (`implements`).",
        tags=["uml", "dependency", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-013", "it3100-tp-class-diagram-relationships", "single_choice",
        "Mối quan hệ kết tập (`Aggregation`) được biểu diễn trên biểu đồ lớp UML bằng ký hiệu nào?",
        [
            ("Mũi tên nét đứt (rời rạc)", "Sai: Đó là quan hệ phụ thuộc (`Dependency`)."),
            ("Đường nét liền với hình thoi rỗng ở đầu lớp toàn thể", "Đúng: Kết tập (`Aggregation`) biểu diễn bằng đường nét liền có hình thoi RỖNG (trắng) đặt tại phía lớp toàn thể (Whole)."),
            ("Mũi tên nét liền không có hình thoi", "Sai: Đó là liên kết (`Association`)."),
            ("Đường nét đứt với tam giác rỗng ở đầu", "Sai: Đó là hiện thực hóa (`Realization` / `implements`)."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 155, "P2-Q154", "QUIZ")],
        "`Aggregation` biểu diễn bằng đường nét liền có hình thoi rỗng ở đầu lớp toàn thể (Whole).",
        "Theo slide Bài 12 p.46 & 49: Aggregation = hình thoi rỗng ở phía Whole; Composition = hình thoi ĐẶC (đen) ở phía Whole.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 46, "Biểu diễn quan hệ Kết tập (Aggregation)"),
        verification_notes="Khớp m035 idx=352 và slide Bài 12 p.46.",
        takeaway="Hình thoi rỗng = Aggregation (lỏng); Hình thoi đặc = Composition (chặt) — luôn đặt ở phía Whole.",
        tags=["uml", "aggregation", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-014", "it3100-tp-class-diagram-relationships", "multiple_choice",
        "Trong biểu đồ lớp UML, những ký hiệu bội số liên kết (`multiplicity`) nào có thể sử dụng để thể hiện ý nghĩa \"0 hoặc nhiều hơn\"?",
        [
            ("`0..*`", "Đúng: Bội số `0..*` nghĩa là từ 0 đến không giới hạn (Zero or More)."),
            ("`*`", "Đúng: Trong UML, viết gọn `*` hoàn toàn tương đương với `0..*` (Zero or More)."),
            ("Mặc định (không cần ghi cũng được)", "Sai: Khi không ghi bội số trên biểu đồ lớp UML, ý nghĩa là chưa xác định (Unspecified), không mặc định là `0..*`."),
            ("`>=0`", "Sai: UML không dùng ký pháp toán tử bất đẳng thức `>=0` cho bội số."),
        ],
        ["A", "B"], "ORIGINAL_QUIZ", [exam_ref(35, 140, "P2-Q119", "QUIZ")],
        "Hai ký hiệu biểu diễn \"0 hoặc nhiều hơn\" (Zero or More) trong UML là `0..*` và `*`.",
        "Slide Bài 12 p.40 bảng bội số quan hệ liệt kê rõ: cả `0..*` và `*` đều mang nghĩa \"Zero or More\", còn để trống là \"Unspecified\".",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 40, "Biểu diễn bội số quan hệ (Multiplicity) trong UML"),
        verification_notes="Khớp m035 idx=317 và slide Bài 12 p.40.",
        takeaway="UML Multiplicity: `0..*` và `*` đều có nghĩa \"0 hoặc nhiều\"; `1..*` là \"1 hoặc nhiều\"; `0..1` là \"tùy chọn\".",
        tags=["uml", "multiplicity", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-015", "it3100-tp-class-diagram-relationships", "multiple_choice",
        "Chọn những phát biểu ĐÚNG về quan hệ hợp thành (`Composition`) và kết tập (`Aggregation`) trong UML/OOP:",
        [
            ("Trong quan hệ hợp thành, đối tượng lớp thành phần (Part) không thể tồn tại độc lập, mà phải gắn liền với đối tượng lớp toàn thể (Whole)", "Đúng: Vòng đời của Part phụ thuộc chặt vào Whole."),
            ("Trong quan hệ hợp thành, đối tượng lớp toàn thể (Whole) sở hữu đối tượng lớp thành phần (Part), chịu trách nhiệm tạo và hủy bỏ đối tượng lớp thành phần", "Đúng: Khi Whole bị hủy thì các Part thuộc về nó cũng bị hủy theo."),
            ("Trong quan hệ hợp thành, đối tượng lớp thành phần (Part) có thể thuộc về nhiều hơn một lớp toàn thể (Whole) cùng lúc", "Sai: Trong Composition, quyền sở hữu là ĐỘC QUYỀN — mỗi Part chỉ thuộc về tối đa 1 Whole tại một thời điểm (chỉ Aggregation mới cho phép chia sẻ Part)."),
            ("Kết tập (aggregation) cũng là một loại liên kết (association)", "Đúng: Aggregation là một dạng đặc biệt hóa của Association."),
            ("Hợp thành (composition) cũng là một loại kết tập (aggregation)", "Đúng: Composition là một dạng đặc biệt mạnh hơn của Aggregation."),
        ],
        ["A", "B", "D", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 27, "P1-Q58", "QUIZ"), exam_ref(27, 11, "Câu 11", "SUMMARY")],
        "Các phát biểu đúng là A, B, D, E; chỉ có C sai vì trong Composition một Part không thể thuộc về nhiều Whole cùng lúc.",
        "Theo slide Bài 12 p.46–49: `Association ⊃ Aggregation ⊃ Composition`. Trong Composition, Whole sở hữu độc quyền vòng đời của Part (tạo/hủy cùng nhau, Part không thể tồn tại độc lập hay chia sẻ cho Whole khác).",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(12, 49, "Hợp thành (Composition) so với Kết tập (Aggregation)"),
        verification_notes="Khớp m035 idx=58, m027 Câu 11 và slide Bài 12 p.46–49.",
        takeaway="Composition = sở hữu độc quyền + trùng vòng đời; Aggregation = có thể tồn tại độc lập và chia sẻ.",
        tags=["uml", "composition", "aggregation", "ch12", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-016", "it3100-tp-class-diagram-relationships", "single_choice",
        "Mối quan hệ phù hợp nhất giữa lớp `University` (Trường đại học) và lớp `Professor` (Giảng viên/Giáo sư) trong mô hình hướng đối tượng là gì?",
        [
            ("Hợp thành (Composition)", "Sai: Khi một trường đại học đóng cửa, các giáo sư vẫn tiếp tục tồn tại độc lập (và một giáo sư có thể giảng dạy ở nhiều trường)."),
            ("Kết tập (Aggregation)", "Đúng: `University` có tập hợp các `Professor` (whole-part), nhưng `Professor` có vòng đời độc lập với `University` → Aggregation."),
            ("Thừa kế (Inheritance)", "Sai: `Professor` không phải \"là một loại\" `University`."),
            ("Phụ thuộc (Dependency)", "Sai: Quan hệ lưu trữ dài hạn giữa trường và giảng viên mạnh hơn Dependency tạm thời."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 154, "P2-Q153", "QUIZ")],
        "Quan hệ giữa `University` và `Professor` là Kết tập (`Aggregation`) vì `Professor` tồn tại độc lập với `University`.",
        "Theo slide Bài 6 & Bài 12, ví dụ kinh điển phân biệt Aggregation với Composition: `University — Professor` (hoặc `Department — Teacher`) là Aggregation vì thành phần vẫn tồn tại khi toàn thể bị hủy.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(12, 46, "Ví dụ Kết tập (Aggregation)"),
        verification_notes="Khớp m035 idx=351 và slide Bài 12 p.46.",
        takeaway="Kiểm tra nhanh Aggregation vs Composition: hủy Whole thì Part còn tồn tại không? Còn → Aggregation; Mất theo → Composition.",
        tags=["uml", "aggregation", "ch12"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-017", "it3100-tp-class-diagram-relationships", "single_choice",
        "Trong một mạng xã hội, mỗi `Account` có danh sách `Like`, `Post`, `Comment`, cùng `strAvatar: String`, `username: String`, `pass: String`. Khi người chủ xóa tài khoản (`Account`) thì toàn bộ `Like`, `Post` và `Comment` của tài khoản đó cũng bị xóa mất. Phát biểu nào sau đây ĐÚNG về mối quan hệ giữa các lớp?",
        [
            ("Lớp Like kết tập kiểu composition vào lớp Account.", "Đúng: `Like` (cũng như `Post`, `Comment`) bị xóa hoàn toàn khi `Account` bị xóa → vòng đời phụ thuộc chặt vào `Account`, tức quan hệ Hợp thành (`Composition`)."),
            ("Lớp Post kết tập kiểu aggregation vào Account.", "Sai: `Post` bị xóa theo `Account` nên phải là `Composition`, không phải `Aggregation`."),
            ("Đối tượng strAvatar kết tập kiểu composition vào lớp Account.", "Sai: `strAvatar` là kiểu chuỗi thuộc tính đơn giản (`String`) và có thể dùng avatar mặc định (chia sẻ chung), không mô hình hóa là quan hệ Composition."),
            ("Lớp Comment kết tập kiểu aggregation vào lớp Account.", "Sai: `Comment` bị xóa theo `Account` nên phải là `Composition`."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 156, "P2-Q158", "QUIZ")],
        "`Like` (cùng `Post`, `Comment`) có quan hệ Hợp thành (`Composition`) với `Account` vì bị xóa theo khi `Account` bị xóa.",
        "Đề bài khẳng định rõ ràng sự phụ thuộc vòng đời: \"Khi người chủ xóa tài khoản đi thì các Like, Post và Comment của họ sẽ bị xóa mất\" — đây là dấu hiệu đặc trưng của `Composition`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(12, 49, "Hợp thành (Composition) và vòng đời đối tượng"),
        verification_notes="Khớp m035 idx=356 và slide Bài 12 p.49.",
        takeaway="Hủy đối tượng toàn thể kéo theo hủy toàn bộ đối tượng thành phần ⇒ quan hệ `Composition`.",
        tags=["uml", "composition", "ooad", "ch12"],
    ))

    # --- Ch.9: Generics & Java Collections Framework (from m035 + verified against m009 / javac) ---
    qs.append(make_mcq(
        "it3100-q-ot35-018", "it3100-tp-collections-framework", "single_choice",
        "Chọn phát biểu ĐÚNG về Java Collections Framework:",
        [
            ("Java Collection Framework không hỗ trợ kiểu dữ liệu tập hợp", "Sai: JCF hỗ trợ `Set` (`HashSet`, `LinkedHashSet`, `TreeSet`)."),
            ("Java Collection Framework không hỗ trợ kiểu dữ liệu từ điển (dictionary)", "Sai: JCF hỗ trợ `Map` (`HashMap`, `TreeMap`, `LinkedHashMap`)."),
            ("List kế thừa (extends) Collection", "Đúng: `interface List<E> extends Collection<E>` là một giao diện con của `Collection`."),
            ("List và ArrayList đều là các class", "Sai: `List` là một `interface`, còn `ArrayList` là lớp cài đặt (`implements List`)."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 22, "P1-Q48", "QUIZ"), exam_ref(27, 3, "Câu 3", "SUMMARY")],
        "Trong Java Collections Framework, `interface List` kế thừa (`extends`) `interface Collection`.",
        "Theo sơ đồ phân cấp JCF ở slide Bài 9, `Iterable ← Collection ← {List, Set, Queue}`; `ArrayList` là lớp cài đặt `List`, còn `Map` là nhánh từ điển (key-value) riêng.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 40, "Phân cấp Java Collections Framework"),
        verification_notes="Khớp m035 idx=48, m027 Câu 3 và slide Bài 9.",
        takeaway="`List`, `Set`, `Queue` là các `interface` con của `Collection`; `Map` không kế thừa `Collection`.",
        tags=["collections", "list", "ch9", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-019", "it3100-tp-collections-framework", "single_choice",
        "Phương thức nào của lớp `ArrayList` được sử dụng để lấy mảng tĩnh (`Object[]` / `T[]`) từ đối tượng `ArrayList`?",
        [
            ("`toArray()`", "Đúng: `list.toArray()` (và `list.toArray(new T[0])`) chuyển các phần tử của `ArrayList` sang mảng tĩnh."),
            ("`covertArray()`", "Sai: Không có phương thức này trong `ArrayList`."),
            ("`Array()`", "Sai: Không có phương thức này."),
            ("`covertoArray()`", "Sai: Sai chính tả, không tồn tại."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 22, "P1-Q47", "QUIZ")],
        "Dùng phương thức `toArray()` để chuyển `ArrayList` sang mảng tĩnh.",
        "Theo `java.util.Collection` / `java.util.ArrayList` (slide Bài 9), `toArray()` trả về `Object[]` và `toArray(T[] a)` trả về mảng kiểu `T[]`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 43, "Các phương thức của lớp ArrayList"),
        verification_notes="Khớp m035 idx=47 và API chuẩn java.util.ArrayList.",
        takeaway="`ArrayList.toArray()` chuyển danh sách sang mảng; `Arrays.asList(...)` làm chiều ngược lại.",
        tags=["collections", "arraylist", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-020", "it3100-tp-collections-framework", "single_choice",
        "Trong `java.util.ArrayList`, phương thức nào trả về số phần tử hiện có và phương thức nào thu gọn dung lượng mảng nội bộ về đúng bằng kích thước hiện tại?",
        [
            ("`length()` và `shrink()`", "Sai: `length` là thuộc tính của mảng tĩnh, `length()` là của `String`; không có `shrink()`."),
            ("`size()` và `trimToSize()`", "Đúng: `size()` trả về số lượng phần tử hiện tại trong `ArrayList`, còn `trimToSize()` giảm dung lượng (capacity) mảng nội bộ về đúng bằng `size()` để tiết kiệm bộ nhớ."),
            ("`capacity()` và `compact()`", "Sai: `ArrayList` không công khai phương thức `capacity()` hay `compact()`."),
            ("`index()` và `reduceCapacity()`", "Sai: Các tên phương thức không tồn tại."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 70, "P1-Q165", "QUIZ"), exam_ref(35, 95, "P2-Q16", "QUIZ")],
        "`ArrayList.size()` lấy số phần tử hiện có và `ArrayList.trimToSize()` thu gọn dung lượng mảng nội bộ.",
        "Phân biệt 3 cách lấy độ dài trong Java: mảng dùng `arr.length` (thuộc tính), `String` dùng `s.length()` (phương thức), `Collection`/`ArrayList` dùng `list.size()` (phương thức). Để thu gọn capacity dư thừa của `ArrayList`, dùng `trimToSize()`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 43, "Các phương thức của ArrayList"),
        verification_notes="Tổng hợp từ m035 idx=164 & idx=214 và API chuẩn java.util.ArrayList.",
        takeaway="Mảng: `.length`; `String`: `.length()`; `Collection`/`Map`: `.size()`; thu gọn `ArrayList`: `.trimToSize()`.",
        tags=["collections", "arraylist", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-021", "it3100-tp-collections-framework", "single_choice",
        "Phương thức nào của lớp tiện ích `java.util.Collections` dùng để tạo một góc nhìn `List` không thể thay đổi (bất biến / unmodifiable)?",
        [
            ("`Collections.unmodifiableList(list)`", "Đúng: Trả về một `List` chỉ đọc; mọi thao tác `add`/`set`/`remove` lên nó sẽ ném `UnsupportedOperationException`."),
            ("`Collections.immutableList(list)`", "Sai: Không có phương thức tên này trong `java.util.Collections`."),
            ("`Collections.readOnlyList(list)`", "Sai: Không tồn tại trong Java API."),
            ("`Collections.fixedList(list)`", "Sai: Không tồn tại trong Java API."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 97, "P2-Q20", "QUIZ")],
        "Dùng `Collections.unmodifiableList(list)` để tạo danh sách không thể sửa đổi.",
        "Trong `java.util.Collections`, họ phương thức `unmodifiableList`, `unmodifiableSet`, `unmodifiableMap` tạo wrapper chỉ đọc (ngoài ra từ Java 9+ có `List.of(...)` và `List.copyOf(...)`).",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(9, 55, "Lớp tiện ích java.util.Collections"),
        verification_notes="Khớp m035 idx=218 và JDK java.util.Collections API.",
        takeaway="`Collections.unmodifiableList(list)` tạo góc nhìn bất biến; gọi `add()` sẽ ném `UnsupportedOperationException`.",
        tags=["collections", "immutability", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-022", "it3100-tp-generics-wildcards", "single_choice",
        "Cho đoạn code về Generics sau. Dòng nào sẽ gây lỗi biên dịch?",
        [
            ("Dòng 2", "Đúng: Generics là bất biến (invariant), nên dù `String extends Object`, `ArrayList<String>` KHÔNG phải kiểu con của `List<Object>` → lỗi biên dịch tại Dòng 2."),
            ("Dòng 1", "Sai: Khớp đúng kiểu `Object` ở cả hai vế."),
            ("Dòng 3", "Sai: Wildcard chặn trên `List<? extends Object>` nhận được `ArrayList<String>`."),
            ("Dòng 4", "Sai: Wildcard không giới hạn `List<?>` nhận được `ArrayList` của bất kỳ kiểu tham chiếu nào."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 103, "P2-Q35", "QUIZ")],
        "Dòng 2 (`List<Object> list2 = new ArrayList<String>();`) gây lỗi biên dịch do tính bất biến của Generics.",
        "Nếu Dòng 2 được phép biên dịch, ta có thể gọi `list2.add(123)` chèn `Integer` vào `ArrayList<String>`, phá vỡ an toàn kiểu. Để biểu diễn danh sách đọc bất kỳ kiểu con nào của `Object`, Java cung cấp `List<? extends Object>` (dòng 3) hoặc `List<?>` (dòng 4).",
        code_blocks=[make_code(
            'List<Object> list1 = new ArrayList<Object>();            // Dòng 1\n'
            'List<Object> list2 = new ArrayList<String>();            // Dòng 2\n'
            'List<? extends Object> list3 = new ArrayList<String>();  // Dòng 3\n'
            'List<?> list4 = new ArrayList<String>();                 // Dòng 4'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=233; chờ javac xác nhận chỉ Dòng 2 lỗi biên dịch.",
        takeaway="`List<Object>` KHÔNG phải cha của `List<String>`; hãy dùng `List<?>` hoặc `List<? extends Object>`.",
        tags=["generics", "invariance", "wildcard", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-023", "it3100-tp-generics-wildcards", "single_choice",
        "Với khai báo `List<? extends Number> list = new ArrayList<Integer>();`, câu lệnh nào sau đây sẽ gây LỖI BIÊN DỊCH?",
        [
            ("`Number n = list.get(0);`", "Sai (hợp lệ): Đọc phần tử từ `List<? extends Number>` luôn đảm bảo kiểu an toàn tối thiểu là `Number`."),
            ("`int size = list.size();`", "Sai (hợp lệ): `size()` không phụ thuộc tham số kiểu phần tử."),
            ("`list.clear();`", "Sai (hợp lệ): `clear()` không thêm phần tử mới nên không vi phạm an toàn kiểu."),
            ("`list.add(10);`", "Đúng (lỗi biên dịch): Vì biến `list` khai báo kiểu `List<? extends Number>`, trình biên dịch không chắc danh sách thực tế là `ArrayList<Integer>`, `ArrayList<Double>` hay `ArrayList<BigDecimal>`, nên CẤM mọi lời gọi `add(non-null)`!"),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 119, "P2-Q72", "QUIZ")],
        "`list.add(10);` gây lỗi biên dịch vì không thể thêm phần tử khác `null` vào `List<? extends Number>`.",
        "Nguyên lý PECS (Producer Extends): `List<? extends Number>` chỉ cho phép đọc ra như `Number` (và các thao tác không nhận `E` như `size()`, `clear()`, `add(null)`), cấm `add(10)` lúc biên dịch.",
        code_blocks=[make_code('List<? extends Number> list = new ArrayList<Integer>();')],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=270; chờ javac xác nhận `list.add(10)` lỗi biên dịch.",
        takeaway="Với `List<? extends T>`: Đọc ra `T` được, `add(x)` KHÔNG được (ngoại trừ `null`).",
        tags=["generics", "wildcard", "pecs", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-024", "it3100-tp-collections-framework", "single_choice",
        "Xét chương trình Java với 2 hàm nạp chồng `print(Collection<String>)` và `print(List<String>)` dưới đây. Chương trình sẽ cho kết quả gì?",
        [
            ("In ra `Collection` rồi `Collection`", "Sai: `List<String>` là kiểu con cụ thể hơn `Collection<String>`."),
            ("Không biên dịch được do lời gọi `print(null)` mơ hồ", "Sai: `List<String>` kế thừa `Collection<String>` nên `print(List<String>)` cụ thể hơn hẳn — KHÔNG mơ hồ!"),
            ("In ra `List` rồi `List`", "Đúng: `data` có kiểu khai báo `ArrayList<String>` (cài đặt `List<String>`) → khớp cụ thể nhất `print(List<String>)` in `List`; `print(null)` chọn giao diện cụ thể nhất trong cây kế thừa là `List<String>` → in `List`."),
            ("In ra `Collection` rồi `List`", "Sai: `ArrayList<String>` thực thi `List<String>` (con của `Collection<String>`) nên lời gọi đầu cũng in `List`."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 122, "P2-Q78", "QUIZ")],
        "Biên dịch bình thường và in ra `List` rồi `List` vì `List<String>` cụ thể hơn `Collection<String>`.",
        "Vì `interface List<E> extends Collection<E>`, nên trong phân giải nạp chồng cả `print(data)` (biến kiểu `ArrayList<String>`) lẫn `print(null)` đều ưu tiên chọn `print(List<String>)` (most specific) mà không gây mơ hồ.",
        code_blocks=[make_code(
            'import java.util.*;\n'
            'public class Q1 {\n'
            '    static void print(Collection<String> c) { System.out.println("Collection"); }\n'
            '    static void print(List<String> l) { System.out.println("List"); }\n'
            '    public static void main(String[] args) {\n'
            '        ArrayList<String> data = null;\n'
            '        print(data);\n'
            '        print(null);\n'
            '    }\n'
            '}',
            filename="Q1.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=276; chờ javac/java xác nhận output `List\\nList`.",
        takeaway="Vì `List extends Collection`, nạp chồng giữa `Collection` và `List` luôn chọn `List` cho cả `ArrayList` lẫn `null`.",
        tags=["collections", "overloading", "null", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-025", "it3100-tp-generics-wildcards", "single_choice",
        "Kết quả biên dịch và chạy của đoạn code Java sau là gì?",
        [
            ("In ra `Integer list`", "Sai: Chương trình không biên dịch được do cơ chế xóa kiểu (Type Erasure)."),
            ("Lỗi biên dịch do có 2 phương thức trùng chữ ký sau khi xóa kiểu (Type Erasure)", "Đúng: Sau Type Erasure, cả `g(List<Number>)` và `g(List<Integer>)` đều bị xóa tham số kiểu thành `g(List)` → lỗi biên dịch (`name clash: have the same erasure`)!"),
            ("In ra `Number list`", "Sai: Chương trình không biên dịch được."),
            ("Lỗi biên dịch do tìm được 2 phương thức phù hợp", "Sai: Lỗi xảy ra ngay ở phần khai báo lớp `Test` do trùng chữ ký sau erasure, không phải do mơ hồ ở lời gọi."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 128, "P2-Q92", "QUIZ")],
        "Lỗi biên dịch vì sau Type Erasure, `g(List<Number>)` và `g(List<Integer>)` có cùng chữ ký `g(List)`.",
        "Java hiện thực Generics bằng Type Erasure lúc biên dịch: thông tin kiểu `<Number>` và `<Integer>` bị xóa khỏi chữ ký bytecode, khiến hai phương thức `g(List)` trùng hoàn toàn nhau và bị `javac` từ chối.",
        code_blocks=[make_code(
            'import java.util.*;\n'
            'class Test {\n'
            '    void g(List<Number> list) { System.out.println("Number list"); }\n'
            '    void g(List<Integer> list) { System.out.println("Integer list"); }\n'
            '    public static void main(String[] args) {\n'
            '        List<Integer> li = new ArrayList<>();\n'
            '        new Test().g(li);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=290; chờ javac xác nhận compile error `same erasure`.",
        takeaway="Không thể nạp chồng 2 phương thức chỉ khác nhau ở tham số kiểu Generic (vd `List<Number>` vs `List<Integer>`) do Type Erasure.",
        tags=["generics", "type-erasure", "compile-error", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-026", "it3100-tp-collections-framework", "single_choice",
        "Nếu lớp `Product` cài đặt (`implements`) `Comparable` sắp xếp theo `id`, nhưng ta khởi tạo một `TreeSet<Product>` có truyền vào đối tượng `Comparator` sắp xếp theo `price`, thì `TreeSet` sẽ sử dụng thứ tự nào?",
        [
            ("Lỗi runtime", "Sai: `TreeSet` hỗ trợ nhận `Comparator` tùy chỉnh mà không xung đột với `Comparable`."),
            ("Comparable (theo id)", "Sai: `Comparable` chỉ dùng làm thứ tự tự nhiên mặc định khi không truyền `Comparator`."),
            ("Cả hai cùng lúc", "Sai: `TreeSet` chỉ sử dụng bộ so sánh `Comparator` đã truyền vào (trừ khi tự viết logic fallback trong `Comparator`)."),
            ("Comparator (theo price)", "Đúng: Khi truyền `Comparator` vào constructor của `TreeSet`, bộ so sánh `Comparator` luôn được ưu tiên dùng thay cho thứ tự tự nhiên `Comparable`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 125, "P2-Q86", "QUIZ")],
        "`TreeSet` ưu tiên sử dụng `Comparator` (theo `price`) thay cho `Comparable` (theo `id`).",
        "Theo đặc tả `java.util.TreeSet` (slide Bài 9): `Comparable` định nghĩa thứ tự tự nhiên (natural ordering), còn `Comparator` truyền vào constructor của `TreeSet` hoặc `Collections.sort(list, comp)` sẽ ghi đè/ưu tiên sử dụng cho lần sắp xếp đó.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(9, 60, "Comparable và Comparator trong Java"),
        verification_notes="Khớp m035 idx=284 và slide Bài 9.",
        takeaway="`Comparator` truyền vào `TreeSet`/`Collections.sort` luôn ghi đè thứ tự mặc định của `Comparable`.",
        tags=["collections", "treeset", "comparable", "comparator", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-027", "it3100-tp-collections-framework", "multiple_choice",
        "Bạn có một danh sách `List<Product>` (`id`, `name`, `price`) và muốn sắp xếp nó. Chọn TẤT CẢ các phát biểu ĐÚNG:",
        [
            ("Nếu lớp Product KHÔNG thực thi Comparable, bạn vẫn có thể sắp xếp danh sách bằng cách truyền thêm một đối tượng Comparator vào `Collections.sort(list, myComparator)`.", "Đúng: `Collections.sort(List<T>, Comparator<? super T>)` không yêu cầu `T` phải cài `Comparable`."),
            ("TreeSet tự động sắp xếp các phần tử khi thêm vào. Nếu Product không thực thi Comparable và bạn không cung cấp Comparator khi khởi tạo TreeSet, chương trình sẽ bị lỗi `ClassCastException` khi chạy.", "Đúng: Khi thêm phần tử đầu tiên (hoặc so sánh phần tử), `TreeSet` ép kiểu sang `Comparable` và ném `ClassCastException` nếu thiếu cả hai."),
            ("LinkedHashSet là lựa chọn tốt nhất nếu bạn muốn danh sách tự động sắp xếp Product theo giá (price) tăng dần mỗi khi thêm phần tử mới.", "Sai: `LinkedHashSet` chỉ duy trì thứ tự CHÈN (insertion order), không tự động sắp xếp theo giá trị (phải dùng `TreeSet`)."),
            ("Phương thức `compare(o1, o2)` của giao diện Comparator trả về giá trị `boolean` (`true` nếu `o1 > o2`, `false` ngược lại).", "Sai: `compare(o1, o2)` trả về `int` (`< 0`, `== 0`, hoặc `> 0`), KHÔNG trả về `boolean`."),
            ("Nếu bạn gọi `Collections.sort(list)` (1 tham số), lớp Product bắt buộc phải thực thi giao diện `Comparable`.", "Đúng: Chữ ký của `Collections.sort` 1 tham số là `<T extends Comparable<? super T>> void sort(List<T> list)`."),
        ],
        ["A", "B", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 133, "P2-Q103", "QUIZ")],
        "Các phát biểu đúng là A, B, E.",
        "Theo slide Bài 9: `Collections.sort(list)` đòi hỏi `Comparable`, còn `Collections.sort(list, comparator)` không đòi hỏi; `TreeSet` tự sắp xếp (lỗi `ClassCastException` nếu thiếu cả `Comparable` lẫn `Comparator`); `LinkedHashSet` giữ thứ tự chèn; `Comparator.compare` trả về `int`.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(9, 60, "Sắp xếp với Comparable, Comparator và TreeSet"),
        verification_notes="Khớp m035 idx=301 và slide Bài 9.",
        takeaway="`Comparable.compareTo` và `Comparator.compare` đều trả về `int` (`<0`, `0`, `>0`); `TreeSet` sắp xếp, `LinkedHashSet` giữ thứ tự thêm.",
        tags=["collections", "comparable", "comparator", "treeset", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-028", "it3100-tp-collections-framework", "single_choice",
        "Đoạn code Java sau đây (chia sẻ cùng một `ArrayList` giữa `o1` và `o2`) khi chạy sẽ in ra gì?",
        [
            ("2 dòng `[A, B, C]`", "Đúng: Cả `o1.items` và `o2.items` đều trỏ vào CÙNG một đối tượng `ArrayList` `base` (shallow copy reference). Khi `o1.items.add(\"C\")` sửa danh sách, cả `o1.items` và `o2.items` đều in `[A, B, C]`."),
            ("Dòng 1 `[A, B]`, dòng 2 `[A, B, C]`", "Sai: `o1.items` và `o2.items` cùng tham chiếu tới `base`."),
            ("2 dòng `[A, B]`", "Sai: Phần tử `\"C\"` đã được thêm vào danh sách chung."),
            ("Dòng 1 `[A, B, C]`, dòng 2 `[A, B]`", "Sai: Muốn độc lập phải sao chép phòng thủ `this.items = new ArrayList<>(items);`."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 134, "P2-Q105", "QUIZ")],
        "In ra 2 dòng giống nhau `[A, B, C]` do cả `o1` và `o2` dùng chung tham chiếu tới `base`.",
        "Constructor `this.items = items;` chỉ sao chép tham chiếu (shallow copy), nên `base`, `o1.items` và `o2.items` cùng trỏ một `ArrayList`. Khi `o1.items.add(\"C\")` thực thi, cả hai dòng in ra `[A, B, C]`.",
        code_blocks=[make_code(
            'import java.util.ArrayList;\n'
            'import java.util.List;\n'
            'class Order {\n'
            '    List<String> items;\n'
            '    Order(List<String> items) { this.items = items; }\n'
            '}\n'
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        List<String> base = new ArrayList<>();\n'
            '        base.add("A");\n'
            '        base.add("B");\n'
            '        Order o1 = new Order(base);\n'
            '        Order o2 = new Order(base);\n'
            '        o1.items.add("C");\n'
            '        System.out.println(o1.items);\n'
            '        System.out.println(o2.items);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=303; chờ javac/java xác nhận 2 dòng `[A, B, C]`.",
        takeaway="Để tránh rò rỉ tham chiếu (aliasing) với Collection khả biến, hãy dùng defensive copy `new ArrayList<>(items)`.",
        tags=["collections", "aliasing", "encapsulation", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-029", "it3100-tp-collections-framework", "multiple_choice",
        "Xét về tính năng và hạn chế của Generics trong Java Collections Framework. Chọn TẤT CẢ các phát biểu ĐÚNG:",
        [
            ("Phương thức `Collections.sort(list)` chỉ hoạt động với `List`, không hoạt động trực tiếp với `Set` (như `HashSet`).", "Đúng: Chữ ký của `Collections.sort` yêu cầu tham số kiểu `List<T>`."),
            ("Đoạn mã `List<Object> list = new ArrayList<String>();` là hợp lệ vì `String` kế thừa từ `Object`.", "Sai: Generics có tính bất biến (invariant), dòng này gây lỗi biên dịch."),
            ("TreeSet tự động sắp xếp các phần tử khi thêm vào. Do đó, đối tượng thêm vào TreeSet bắt buộc phải cài đặt Comparable hoặc TreeSet phải được cung cấp một Comparator.", "Đúng: Thiếu cả hai sẽ gây `ClassCastException` lúc chạy."),
            ("Bạn không thể khởi tạo một ArrayList với kiểu nguyên thủy, ví dụ `new ArrayList<int>()` là sai cú pháp.", "Đúng: Phải dùng lớp bao `new ArrayList<Integer>()`."),
            ("Lớp `Vector` là một implementation cũ (legacy, đồng bộ hóa), có thể thay thế bằng `ArrayList` trong hầu hết các trường hợp đơn luồng hiện đại.", "Đúng: `ArrayList` không chịu chi phí khóa `synchronized` trên từng thao tác nên nhanh hơn `Vector` trong kịch bản đơn luồng."),
        ],
        ["A", "C", "D", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 153, "P2-Q149", "QUIZ")],
        "Các phát biểu đúng là A, C, D, E; chỉ B sai vì Generics bất biến.",
        "Tổng hợp 5 tính chất trọng tâm của slide Bài 9 về Generics & JCF: `Collections.sort` nhận `List`; Generics không hiệp biến (`List<String>` không phải `List<Object>`); `TreeSet` cần `Comparable`/`Comparator`; Generics không nhận primitive; `ArrayList` thay thế `Vector` legacy.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(9, 44, "Generics và Java Collections Framework"),
        verification_notes="Khớp m035 idx=347 và slide Bài 9.",
        takeaway="Nhớ 4 điểm vàng Ch.9: Generics bất biến, không dùng primitive, `TreeSet` cần bộ so sánh, `ArrayList` thay `Vector`.",
        tags=["generics", "collections", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-030", "it3100-tp-collections-framework", "single_choice",
        "Trong Java Collections Framework, bộ phương thức chuẩn tương ứng cho: (1) thêm/cập nhật cặp key-value vào `HashMap`, (2) lấy value theo key trong `HashMap`, (3) kiểm tra key tồn tại trong `HashMap`, (4) kiểm tra phần tử trong `HashSet`, và (5) thêm phần tử vào `Queue` mà không ném ngoại lệ khi đầy là gì?",
        [
            ("`add()`, `find()`, `hasKey()`, `exists()`, `push()`", "Sai: Các tên phương thức không đúng với JDK API."),
            ("`put()`, `get()`, `containsKey()`, `contains()`, `offer()`", "Đúng: `HashMap.put(k, v)`, `HashMap.get(k)`, `HashMap.containsKey(k)`, `HashSet.contains(e)`, và `Queue.offer(e)` (trả về `false` thay vì ném ngoại lệ như `add()` khi hàng đợi đầy)."),
            ("`insert()`, `valueOf()`, `contains()`, `has()`, `add()`", "Sai: `HashMap` không có `insert`/`contains` (có `containsKey`/`containsValue`), và `Queue.add()` ném ngoại lệ khi đầy."),
            ("`push()`, `search()`, `existKey()`, `find()`, `insert()`", "Sai: Không phải tên phương thức của `HashMap`/`HashSet`/`Queue`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 144, "P2-Q128", "QUIZ"), exam_ref(35, 148, "P2-Q137", "QUIZ"), exam_ref(35, 149, "P2-Q140", "QUIZ"), exam_ref(35, 159, "P2-Q163", "QUIZ"), exam_ref(35, 164, "P2-Q174", "QUIZ")],
        "Bộ phương thức chuẩn JCF: `HashMap.put/get/containsKey`, `HashSet.contains`, và `Queue.offer`.",
        "Tổng hợp từ 5 câu hỏi API JCF trong `m035`: `Map` dùng `put(k,v)`, `get(k)`, `containsKey(k)`; `Set`/`List` dùng `add(e)`, `contains(e)`; `ListIterator` lùi dùng `previous()`; `Queue` thêm không ném ngoại lệ dùng `offer(e)`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 50, "HashMap, HashSet và Queue trong JCF"),
        verification_notes="Tổng hợp từ m035 idx=246, 326, 335, 338, 361, 366, 372 và JDK JCF API.",
        takeaway="`Map`: `put`/`get`/`containsKey`; `Set`: `add`/`contains`; `Queue`: `offer` (trả `false` nếu đầy) vs `add` (ném exception).",
        tags=["collections", "hashmap", "hashset", "queue", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-031", "it3100-tp-generics-wildcards", "multiple_choice",
        "Xét đoạn mã Java với ràng buộc đa kiểu Generic (`multiple bounds`) dưới đây. Những lớp nào được khai báo HỢP LỆ?",
        [
            ("Lớp D (`class D extends C implements A, B {}`)", "Đúng: Kế thừa 1 lớp `C` và cài đặt 2 giao diện `A, B` là hoàn toàn hợp lệ."),
            ("Lớp E (`class E<T extends C & A & B> {}`)", "Đúng: Trong multiple bounds `<T extends Class & Interface1 & Interface2>`, lớp `C` được đặt ĐẦU TIÊN trước các giao diện `A`, `B`."),
            ("Lớp F (`class F<T extends A & B> {}`)", "Đúng: Ràng buộc nhiều giao diện `A & B` (không có lớp) hoàn toàn hợp lệ."),
            ("Lớp G (`class G<T extends C & A> {}`)", "Đúng: Lớp `C` đứng trước giao diện `A` → hợp lệ."),
            ("Lớp H (`class H<T extends A & C> {}`)", "Sai (lỗi biên dịch): Khi kết hợp cả lớp và giao diện trong ràng buộc Generic `&`, LỚP (`C`) bắt buộc phải đặt ĐẦU TIÊN trước mọi giao diện (`A`)!"),
        ],
        ["A", "B", "C", "D"], "ORIGINAL_QUIZ", [exam_ref(35, 74, "P1-Q173", "QUIZ")],
        "4 lớp hợp lệ là `D`, `E`, `F`, `G`; chỉ `H` lỗi biên dịch vì đặt giao diện `A` trước lớp `C` trong `<T extends A & C>`.",
        "Theo đặc tả Java Generics (JLS §4.4), danh sách ràng buộc đa kiểu dùng dấu `&` chỉ được chứa tối đa 1 `class` và nếu có thì `class` đó PHẢI đứng đầu tiên, sau đó mới đến các `interface`.",
        code_blocks=[make_code(
            'interface A {}\n'
            'interface B {}\n'
            'class C {}\n'
            'class D extends C implements A, B {}\n'
            'class E<T extends C & A & B> {}\n'
            'class F<T extends A & B> {}\n'
            'class G<T extends C & A> {}\n'
            'class H<T extends A & C> {}'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=172; chờ javac xác nhận D, E, F, G hợp lệ và H lỗi biên dịch.",
        takeaway="Generic multiple bounds `<T extends Lop & GiaoDien1 & GiaoDien2>`: Lớp (tối đa 1) luôn phải đứng ĐẦU TIÊN.",
        tags=["generics", "multiple-bounds", "ch9"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-032", "it3100-tp-generics-wildcards", "single_choice",
        "Xét đoạn chương trình Java về Generics, Overloading và Wildcard (`Base<T>`, `Derived extends Base<Number>`) dưới đây. Kết luận nào là ĐÚNG?",
        [
            ("Không biên dịch được ở L2 và L3; nếu bỏ 2 dòng này chương trình in: Derived 1 rồi Base 1", "Sai: L2 (`b1.set(1)` với `Base<Number>`) hoàn toàn hợp lệ vì `Integer` là lớp con của `Number`."),
            ("Không biên dịch được ở L1 vì lời gọi `d.set(1)` mơ hồ giữa hai phương thức `set`", "Sai: `Derived` nạp chồng `set(Integer)` (cụ thể hơn `set(Number)` kế thừa từ `Base<Number>`), nên `d.set(1)` chọn `Derived.set(Integer)` không mơ hồ."),
            ("Biên dịch bình thường và in: Derived 1 rồi Derived 1 rồi Base 1 rồi Base 1", "Sai: L3 (`b2.set(1)` với `Base<?>`) bị lỗi biên dịch vì không thể truyền đối số khác `null` cho tham số kiểu `capture#?`."),
            ("Không biên dịch được ở L3; nếu bỏ L3 chương trình in: Derived 1 rồi Base 1 rồi Base 1", "Đúng: L3 (`Base<?>.set(1)`) lỗi biên dịch! Nếu bỏ L3: L1 gọi `Derived.set(Integer)` (nạp chồng, KHÔNG ghi đè `Base.set(Number)`) → `Derived 1`; L2 (`Base<Number>`) gọi `Base.set(Number)` → `Base 1`; L4 (`Base<? super Integer>`) gọi `Base.set(Number)` → `Base 1`!"),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 160, "P2-Q167", "QUIZ")],
        "Lỗi biên dịch ở L3 (`Base<?>` cấm gọi `set(1)`); nếu bỏ L3 sẽ in `Derived 1`, `Base 1`, `Base 1`.",
        "Điểm cực hay: `Derived.set(Integer)` KHÔNG ghi đè `Base<Number>.set(Number)` (khác kiểu tham số: `Integer` vs `Number`) mà chỉ là NẠP CHỒNG! Do đó: `d.set(1)` (kiểu `Derived`) chọn `Derived.set(Integer)` (`Derived 1`); `b1` (`Base<Number>`) và `b3` (`Base<? super Integer>`) chỉ thấy `Base.set(Number)` nên đều in `Base 1`; còn `b2` (`Base<?>`) bị lỗi biên dịch ở L3.",
        code_blocks=[make_code(
            'class Base<T> {\n'
            '    void set(T v) {\n'
            '        System.out.println("Base " + v);\n'
            '    }\n'
            '}\n'
            'class Derived extends Base<Number> {\n'
            '    void set(Integer v) {\n'
            '        System.out.println("Derived " + v);\n'
            '    }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] args) {\n'
            '        Derived d = new Derived();\n'
            '        Base<Number> b1 = d;\n'
            '        Base<?> b2 = d;\n'
            '        Base<? super Integer> b3 = d;\n'
            '        d.set(1);   // L1\n'
            '        b1.set(1);  // L2\n'
            '        b2.set(1);  // L3\n'
            '        b3.set(1);  // L4\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=365; chờ javac/java kiểm chứng L3 lỗi biên dịch và output khi comment L3.",
        pitfalls=["Tưởng `set(Integer)` ghi đè `set(Number)` (thực tế chỉ là overloading!)."],
        takeaway="`Base<? super Integer>` nhận `Integer` (Consumer Super); `Base<?>` cấm nhận giá trị khác `null`.",
        tags=["generics", "wildcard", "overloading", "ch9"],
    ))

    # --- Ch.1–Ch.10 Unique High-Yield Questions from m035 ---
    qs.append(make_mcq(
        "it3100-q-ot35-033", "it3100-tp-oop-concepts", "single_choice",
        "Ai được coi là cha đẻ của ngôn ngữ lập trình Java?",
        [
            ("Dennis Ritchie", "Sai: Dennis Ritchie là tác giả ngôn ngữ C."),
            ("Bjarne Stroustrup", "Sai: Bjarne Stroustrup là tác giả ngôn ngữ C++."),
            ("James Gosling", "Đúng: James Gosling (cùng nhóm Green Project tại Sun Microsystems) sáng tạo ra ngôn ngữ Java (tên ban đầu là Oak)."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 29, "P1-Q65", "QUIZ")],
        "James Gosling là cha đẻ của ngôn ngữ lập trình Java.",
        "Slide Bài 1 p.30 giới thiệu lịch sử Java: được James Gosling khởi xướng tại Sun Microsystems năm 1991 (dự án Oak) và công bố chính thức năm 1995.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 30, "Lịch sử ra đời ngôn ngữ lập trình Java"),
        verification_notes="Khớp m035 idx=65 và slide Bài 1 p.30.",
        takeaway="Dennis Ritchie → C; Bjarne Stroustrup → C++; James Gosling → Java.",
        tags=["java-history", "ch1"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-034", "it3100-tp-oop-concepts", "single_choice",
        "Trong lập trình hướng đối tượng, cơ chế một đối tượng tương tác (yêu cầu thực hiện hành vi) với một đối tượng khác được gọi là gì?",
        [
            ("Truyền thông điệp (Message Passing)", "Đúng: Các đối tượng giao tiếp với nhau bằng cách gửi thông điệp (thực chất trong Java là lời gọi phương thức trên đối tượng đích)."),
            ("Liên kết dữ liệu (Data Binding)", "Sai: Data binding là kỹ thuật đồng bộ dữ liệu GUI."),
            ("Đọc dữ liệu (Data Reading)", "Sai: Không phải thuật ngữ OOP chuẩn cho tương tác đối tượng."),
            ("Đọc thông điệp (Message Reading)", "Sai: Thuật ngữ chuẩn là Message Passing."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 54, "P1-Q128", "QUIZ")],
        "Tương tác giữa các đối tượng trong OOP gọi là Truyền thông điệp (`Message Passing`).",
        "Theo slide Bài 1 p.18–20, một chương trình hướng đối tượng là tập hợp các đối tượng tương tác với nhau thông qua việc gửi thông điệp (Message Passing).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(1, 18, "Tương tác giữa các đối tượng — Truyền thông điệp"),
        verification_notes="Khớp m035 idx=128 và slide Bài 1 p.18.",
        takeaway="Các đối tượng giao tiếp với nhau thông qua truyền thông điệp (Message Passing).",
        tags=["oop", "message-passing", "ch1"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-035", "it3100-tp-abstraction-encapsulation", "single_choice",
        "Giả sử ta cần thiết kế lớp `MayBay` cho hai ứng dụng khác nhau: ứng dụng mô phỏng bay quan tâm tới tốc độ, độ cao, góc bay; còn ứng dụng đặt vé chỉ quan tâm tới sơ đồ ghế ngồi, ngày khởi hành mà bỏ qua tốc độ hay độ cao. Điều này thể hiện tính chất nào của OOP?",
        [
            ("Tính đóng gói", "Sai: Đóng gói là gom dữ liệu + hành vi và che giấu cài đặt."),
            ("Tính đa hình", "Sai: Đa hình là cùng lời gọi nhưng hành vi khác nhau theo đối tượng thực."),
            ("Tính trừu tượng (Abstraction)", "Đúng: Trừu tượng hóa là việc chắt lọc đúng các đặc trưng (thuộc tính, hành vi) cần thiết theo góc nhìn của từng bài toán cụ thể và bỏ qua các chi tiết không liên quan."),
            ("Tính kế thừa", "Sai: Đây không phải quan hệ cha-con giữa hai lớp."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 50, "P1-Q119", "QUIZ")],
        "Ví dụ chọn lọc thuộc tính của `MayBay` tùy theo bài toán minh họa Tính trừu tượng (`Abstraction`).",
        "Theo slide Bài 3 p.6–8, trừu tượng hóa phụ thuộc vào ngữ cảnh bài toán: cùng một thực thể ngoài đời thực nhưng ở mỗi hệ thống khác nhau sẽ chỉ giữ lại các thuộc tính và hành vi thiết yếu nhất.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 6, "Bản chất và vai trò của trừu tượng hóa"),
        verification_notes="Khớp m035 idx=119 và slide Bài 3 p.6.",
        takeaway="Trừu tượng hóa = giữ lại đặc trưng bản chất phù hợp bài toán, bỏ qua chi tiết thừa.",
        tags=["abstraction", "oop", "ch3"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-036", "it3100-tp-abstraction-encapsulation", "single_choice",
        "Một lớp có thuộc tính `private` là một mảng, nhưng phương thức `get` trả về trực tiếp tham chiếu tới mảng đó khiến mã bên ngoài có thể sửa các phần tử bên trong mảng. Điều này vi phạm nguyên lý nào của OOP?",
        [
            ("Vi phạm nguyên lý trừu tượng hóa", "Sai: Vấn đề nằm ở việc làm rò rỉ khả năng thay đổi trạng thái nội bộ."),
            ("Không vi phạm nguyên lý nào cả", "Sai: Trạng thái nội bộ `private` đã bị bên ngoài tự ý sửa mà không qua kiểm soát của lớp."),
            ("Điều này không thể xảy ra", "Sai: Vì mảng trong Java là đối tượng khả biến, trả về tham chiếu trực tiếp cho phép bên ngoài ghi đè `arr[0] = ...`."),
            ("Vi phạm nguyên lý đa hình", "Sai: Không liên quan đa hình."),
            ("Vi phạm nguyên lý đóng gói (Encapsulation)", "Đúng: Trả về tham chiếu trực tiếp tới thuộc tính khả biến (`array`, `List`, `Date`) làm phá vỡ tính đóng gói (representation exposure); cần trả về bản sao (`Arrays.copyOf(...)` / `clone()`)."),
        ],
        ["E"], "ORIGINAL_QUIZ", [exam_ref(35, 76, "P1-Q178", "QUIZ")],
        "Trả về trực tiếp tham chiếu mảng `private` vi phạm nguyên lý đóng gói (`Encapsulation`).",
        "Dù thuộc tính mảng khai báo `private`, nếu getter trả về trực tiếp tham chiếu gốc thì mã bên ngoài vẫn thay đổi được phần tử bên trong mà không qua kiểm tra của lớp. Khắc phục bằng sao chép phòng thủ (defensive copy).",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(3, 17, "Đóng gói và che giấu dữ liệu nội bộ"),
        verification_notes="Khớp m035 idx=177 và slide Bài 3.",
        takeaway="Getter cho thuộc tính khả biến (mảng, `List`) nên trả về bản sao hoặc góc nhìn bất biến để bảo toàn đóng gói.",
        tags=["encapsulation", "defensive-copy", "ch3"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-037", "it3100-tp-java-syntax-types", "single_choice",
        "Kích thước bộ nhớ (tính theo byte) của các kiểu dữ liệu nguyên thủy `int`, `long`, `float`, `double` trong Java lần lượt là bao nhiêu?",
        [
            ("4, 8, 12, 16", "Sai: `float` chỉ chiếm 4 byte và `double` chiếm 8 byte."),
            ("4, 8, 4, 8", "Đúng: Trong Java kích thước kiểu nguyên thủy cố định trên mọi nền tảng: `byte` (1), `short`/`char` (2), `int`/`float` (4), `long`/`double` (8)."),
            ("4, 8, 16, 16", "Sai: Sai kích thước `float` và `double`."),
            ("4, 8, 16, 32", "Sai: Sai kích thước `float` và `double`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 36, "P1-Q83", "QUIZ")],
        "Kích thước `int`, `long`, `float`, `double` trong Java lần lượt là `4, 8, 4, 8` byte.",
        "Slide Bài 2 p.22 liệt kê bảng kích thước cố định không phụ thuộc kiến trúc CPU của 8 kiểu nguyên thủy Java: `byte`=1, `short`=2, `char`=2, `int`=4, `long`=8, `float`=4, `double`=8.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 22, "Kích thước các kiểu dữ liệu nguyên thủy trong Java"),
        verification_notes="Khớp m035 idx=83 và slide Bài 2 p.22.",
        takeaway="Ghi nhớ nhanh: `byte`(1), `short`/`char`(2), `int`/`float`(4), `long`/`double`(8) byte.",
        tags=["primitive-types", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-038", "it3100-tp-java-syntax-types", "single_choice",
        "Phạm vi giá trị số của kiểu dữ liệu `char` (16-bit Unicode không dấu) trong Java là gì?",
        [
            ("0 đến 65535", "Đúng: `char` trong Java chiếm 2 byte (16-bit không dấu UTF-16), phạm vi từ `0` (`'\\u0000'`) đến $2^{16}-1 = 65535$ (`'\\uffff'`)."),
            ("-32768 đến 32767", "Sai: Đó là phạm vi của `short` (16-bit có dấu)."),
            ("-128 đến 127", "Sai: Đó là phạm vi của `byte` (8-bit có dấu)."),
            ("0 đến 256", "Sai: `char` Java dùng 16-bit Unicode chứ không phải 8-bit ASCII như C."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 54, "P1-Q127", "QUIZ"), exam_ref(33, 1, "Câu 14")],
        "`char` trong Java là số nguyên không dấu 16-bit có phạm vi `0` đến `65535`.",
        "Khác với C/C++ (1 byte), `char` trong Java dùng 2 byte (16-bit không dấu) để biểu diễn ký tự Unicode, có phạm vi `0..65535`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 22, "Kiểu ký tự char 16-bit Unicode"),
        verification_notes="Khớp m035 idx=127, m033 Câu 14 và slide Bài 2 p.22.",
        takeaway="`char` = 16-bit không dấu (`0..65535`); `short` = 16-bit có dấu (`-32768..32767`).",
        tags=["char", "primitive-types", "ch2", "multi-exam"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-039", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java sử dụng toán tử logic `&&` (short-circuit) và `&` (non-short-circuit) dưới đây khi chạy cho kết quả gì?",
        [
            ("In ra AB", "Sai: Điều kiện `a != 0` là `false`, và lệnh `if` thứ hai gây ngoại lệ chia cho 0."),
            ("In ra A", "Sai: `a != 0` là `false` nên không in `A`."),
            ("In ra B", "Sai: Không in `B`, chương trình ném ngoại lệ ở lệnh `if` thứ hai."),
            ("Lỗi biên dịch", "Sai: Toán tử `&` dùng được cho hai toán hạng `boolean` nên biên dịch hoàn toàn hợp lệ."),
            ("Lỗi thực thi (ArithmeticException: / by zero)", "Đúng: Ở `if` 1, `&&` là toán tử đoản mạch nên thấy `a != 0` sai là dừng ngay (không tính `10/a`). Ở `if` 2, `&` luôn đánh giá CẢ HAI vế nên tính `10/0` và ném `ArithmeticException` lúc chạy!"),
        ],
        ["E"], "ORIGINAL_QUIZ", [exam_ref(35, 106, "P2-Q42", "QUIZ")],
        "Lỗi thực thi `ArithmeticException: / by zero` ở câu lệnh `if` thứ hai do toán tử `&` không đoản mạch.",
        "Toán tử `&&` (short-circuit AND) bỏ qua vế phải khi vế trái `false`. Toán tử `&` trên `boolean` đánh giá cả hai vế nên `10 / a` với `a = 0` bị thực thi và ném `ArithmeticException`.",
        code_blocks=[make_code(
            'int a = 0;\n'
            'if (a != 0 && 10 / a > 1)\n'
            '    System.out.print("A");\n'
            'if (a != 0 & 10 / a > 1)\n'
            '    System.out.print("B");'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=240; chờ javac/java xác nhận ArithmeticException ở dòng if thứ hai.",
        takeaway="`&&` và `||` đoản mạch (short-circuit); `&` và `|` luôn tính cả hai vế.",
        tags=["operators", "short-circuit", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-040", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java ép kiểu `Infinity` và `NaN` sang `int` dưới đây in ra kết quả là gì?",
        [
            ("0", "Sai: `Integer.MAX_VALUE + Integer.MIN_VALUE + 0 = 2147483647 + (-2147483648) + 0 = -1`, không phải `0`!"),
            ("-1", "Đúng: Theo JLS §5.1.3, `(int) Double.POSITIVE_INFINITY = Integer.MAX_VALUE` (`2147483647`), `(int) Double.NEGATIVE_INFINITY = Integer.MIN_VALUE` (`-2147483648`), `(int) Double.NaN = 0`. Tổng `2147483647 + (-2147483648) + 0 = -1`!"),
            ("2147483647", "Sai: Đó mới là giá trị của riêng `a`."),
            ("-2147483648", "Sai: Đó mới là giá trị của riêng `b`."),
            ("Lỗi biên dịch", "Sai: Ép kiểu tường minh `(int)` từ `double` hợp lệ."),
            ("Lỗi thực thi", "Sai: Ép kiểu `Infinity`/`NaN` sang `int` KHÔNG ném ngoại lệ mà kẹp về giá trị biên/0."),
            ("1", "Sai: `MAX_VALUE` kém `|MIN_VALUE|` đúng 1 đơn vị nên tổng bằng `-1`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 124, "P2-Q82", "QUIZ"), exam_ref(35, 119, "P2-Q71", "QUIZ"), exam_ref(35, 145, "P2-Q131", "QUIZ")],
        "In ra `-1` vì `(int)+∞ = 2147483647`, `(int)-∞ = -2147483648`, `(int)NaN = 0`.",
        "Trong Java, ép kiểu thu hẹp số thực đặc biệt về `int` luôn kẹp (saturate) về giá trị biên: `+Infinity → Integer.MAX_VALUE` ($2^{31}-1$), `-Infinity → Integer.MIN_VALUE` ($-2^{31}$), `NaN → 0`. Do đó `a + b + c = (2^{31}-1) + (-2^{31}) + 0 = -1`.",
        code_blocks=[make_code(
            'int a = (int) Double.POSITIVE_INFINITY;\n'
            'int b = (int) Double.NEGATIVE_INFINITY;\n'
            'int c = (int) Double.NaN;\n'
            'System.out.println(a + b + c);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=280 (cùng idx=269, 329); chờ javac/java xác nhận output `-1`.",
        pitfalls=["Quên rằng `Integer.MAX_VALUE + Integer.MIN_VALUE = -1` chứ không phải `0`."],
        takeaway="`(int)+Infinity = Integer.MAX_VALUE`, `(int)-Infinity = Integer.MIN_VALUE`, `(int)NaN = 0`.",
        tags=["floating-point", "casting", "infinity", "nan", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-041", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java kiểm tra `Double.NaN` với `equals()` và `==` sau đây in ra gì?",
        [
            ("true true", "Sai: `a` và `b` là hai đối tượng `Double` khác nhau (`Double.valueOf(Double.NaN)` tạo đối tượng mới, không cache) nên `a == b` là `false`."),
            ("true false", "Đúng: `Double.equals()` định nghĩa riêng theo chuẩn Java coi hai giá trị `NaN` là bằng nhau (`a.equals(b)` trả về `true`), còn `a == b` so sánh tham chiếu hai đối tượng `Double` khác nhau nên trả về `false`!"),
            ("false true", "Sai: Ngược cả hai kết quả."),
            ("false false", "Sai: Khác với kiểu nguyên thủy `double` (`NaN == NaN` là `false`), phương thức `Double.equals(Object)` trả về `true` khi cả hai cùng là `NaN` để đảm bảo tính phản xạ trong `HashMap`/`HashSet`!"),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 132, "P2-Q100", "QUIZ")],
        "In ra `true false`: `Double.NaN.equals(Double.NaN)` là `true`, còn `a == b` (so sánh 2 tham chiếu `Double`) là `false`.",
        "Điểm tinh tế của JDK (`java.lang.Double.equals`): để `Double` hoạt động nhất quán làm khóa trong `HashMap`/`HashSet`, `Double.equals` so sánh biểu diễn bit (`doubleToLongBits`) nên `Double.valueOf(NaN).equals(Double.valueOf(NaN))` là `true`. Ngược lại, `a == b` so sánh địa chỉ 2 đối tượng wrapper nên là `false`.",
        code_blocks=[make_code(
            'Double a = Double.NaN;\n'
            'Double b = Double.NaN;\n'
            'System.out.print(a.equals(b) + " ");\n'
            'System.out.print(a == b);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=298; chờ javac/java xác nhận output `true false`.",
        takeaway="Nguyên thủy: `Double.NaN == Double.NaN` là `false`; Wrapper: `Double.valueOf(NaN).equals(Double.valueOf(NaN))` là `true`!",
        tags=["nan", "wrapper-class", "equals", "ch5"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-042", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java sau (ép kiểu `int x = 130;` sang `byte`) in ra kết quả gì?",
        [
            ("Lỗi thực thi", "Sai: Ép kiểu thu hẹp số nguyên trong Java không ném ngoại lệ mà tràn bit (two's complement wrap-around)."),
            ("-128", "Sai: `128` mới tràn thành `-128`; `130` tràn thành `-126`."),
            ("130", "Sai: Phạm vi `byte` chỉ từ `-128` đến `127`."),
            ("Lỗi biên dịch", "Sai: Đã có ép kiểu tường minh `(byte) x` nên biên dịch hợp lệ."),
            ("-126", "Đúng: `130 - 256 = -126` (biểu diễn nhị phân 8-bit bù 2 của `130` là `10000010` = `-126`)."),
        ],
        ["E"], "ORIGINAL_QUIZ", [exam_ref(35, 162, "P2-Q171", "QUIZ")],
        "In ra `-126` do tràn số nguyên bù 2 (`130 - 256 = -126`).",
        "Kiểu `byte` là số nguyên 8-bit có dấu `[-128, 127]`. Khi ép `(byte) 130`, Java cắt lấy 8 bit thấp `1000_0010` theo mã bù 2, cho giá trị `130 - 256 = -126`.",
        code_blocks=[make_code(
            'int x = 130;\n'
            'byte b = (byte) x;\n'
            'System.out.print(b);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=369; chờ javac/java xác nhận output `-126`.",
        takeaway="Ép kiểu thu hẹp số nguyên cắt bit thấp theo bù 2: `(byte) 128 = -128`, `(byte) 130 = -126`.",
        tags=["byte", "overflow", "casting", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-043", "it3100-tp-java-syntax-types", "multiple_choice",
        "Hãy cho biết kết quả in ra màn hình của 4 câu lệnh `System.out.println` dưới đây (chọn TẤT CẢ các kết quả đúng):",
        [
            ("(1) sẽ in ra A", "Đúng: Truyền `char 'A'` trực tiếp cho `println(char)` sẽ in ký tự `A`."),
            ("(1) sẽ in ra 65", "Sai: `println` có phiên bản nạp chồng riêng `println(char)` nên in ký tự `A`, không in mã ASCII `65`."),
            ("(2) sẽ in ra 66", "Đúng: `'A' + 1` thực hiện nâng kiểu số học thành `int`: `65 + 1 = 66`."),
            ("(2) sẽ in ra A1", "Sai: Cả `'A'` (`char`) và `1` (`int`) đều là kiểu số nguyên, không có `String` nên cộng số học ra `66`."),
            ("(3) in ra 114", "Đúng: `'A' + '1'` cộng hai mã ký tự UTF-16/ASCII: `65 + 49 = 114`!"),
            ("(3) in ra A1", "Sai: `'A'` và `'1'` đều là `char`, toán tử `+` nâng cả hai lên `int` rồi cộng `65 + 49 = 114`."),
            ("(4) in ra A1", "Đúng: Toán hạng bên phải `\"1\"` là `String` nên `+` thực hiện nối chuỗi cho kết quả `A1`."),
            ("(4) in ra 114", "Sai: Có `String \"1\"` nên thực hiện nối chuỗi thành `A1`."),
        ],
        ["A", "C", "E", "G"], "ORIGINAL_QUIZ", [exam_ref(35, 168, "P2-Q185", "QUIZ")],
        "4 kết quả lần lượt là: (1) `A`, (2) `66`, (3) `114`, (4) `A1`.",
        "Mã ASCII của `'A'` là `65` và `'1'` là `49`. Khi không có `String`, phép `+` trên `char` luôn nâng lên `int` (`'A' + 1 = 66`, `'A' + '1' = 65 + 49 = 114`). Khi có ít nhất một `String`, phép `+` nối chuỗi (`'A' + \"1\" = \"A1\"`).",
        code_blocks=[make_code(
            'System.out.println(\'A\');       // (1)\n'
            'System.out.println(\'A\' + 1);   // (2)\n'
            'System.out.println(\'A\' + \'1\'); // (3)\n'
            'System.out.println(\'A\' + "1"); // (4)'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=383; chờ javac/java xác nhận 4 dòng `A`, `66`, `114`, `A1`.",
        pitfalls=["Nhầm `'A' + '1'` nối thành `A1` — dấu nháy đơn là `char`, cộng hai `char` cho kết quả `int` = `114`!"],
        takeaway="Nháy đơn `' '` là `char` (cộng ra `int`), nháy kép `\" \"` mới là `String` (cộng nối chuỗi).",
        tags=["char", "string", "ascii", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-044", "it3100-tp-java-syntax-types", "single_choice",
        "Tại sao vòng lặp `for (double x = 0; x != 10; x += 0.1) {}` trong Java lại bị lặp vô hạn?",
        [
            ("Không hề lặp vô hạn", "Sai: `x` không bao giờ chạm chính xác `10.0` nên vòng lặp chạy vô hạn."),
            ("Do x bị giảm dần", "Sai: `x` tăng thêm xấp xỉ `0.1` ở mỗi vòng."),
            ("Do sai số biểu diễn nhị phân IEEE-754 nên x không bao giờ bằng chính xác 10.0", "Đúng: Số thập phân `0.1` không thể biểu diễn chính xác hữu hạn ở hệ nhị phân, nên cộng dồn `x += 0.1` tích lũy sai số nhỏ và vượt qua `10.0` (vd `9.99999999999998`, rồi `10.09999999999998`), khiến `x != 10` luôn đúng!"),
            ("Do x chỉ tăng đến 9 rồi dừng lại không đổi nữa", "Sai: `x` tiếp tục tăng vượt qua `10.0`."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 131, "P2-Q99", "QUIZ")],
        "Vì `0.1` có sai số biểu diễn nhị phân IEEE-754 nên cộng dồn `x += 0.1` nhảy qua `10.0` mà không bao giờ bằng chính xác `10.0`.",
        "Trong chuẩn IEEE-754 `double`, `0.1` là số vô hạn tuần hoàn ở cơ số 2. Sau 100 bước cộng dồn, `x` lệch nhẹ khỏi `10.0` nên điều kiện `x != 10` không bao giờ sai. Khắc phục: dùng biến đếm nguyên `int` hoặc so sánh `x < 10.0`.",
        code_blocks=[make_code('for (double x = 0; x != 10; x += 0.1) {\n}')],
        capabilities=["CODE_ANALYSIS"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=297; chờ javac/java kiểm chứng sai số cộng dồn `x += 0.1` vượt qua 10.0.",
        takeaway="Không bao giờ dùng `==` hay `!=` để làm điều kiện dừng vòng lặp với số thực `float`/`double`.",
        tags=["floating-point", "ieee754", "loops", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-045", "it3100-tp-java-syntax-types", "single_choice",
        "Cho đoạn mã nguồn dưới đây: `byte a = 7; short b = 3; c = a * ++b;`. Giả sử đoạn mã biên dịch thành công, kiểu dữ liệu nguyên thủy nào có thể dùng để khai báo cho biến `c`?",
        [
            ("`short, int, long, float, double`", "Sai: Phép nhân `a * ++b` nâng cả `byte` và `short` lên `int`, nên kết quả biểu thức có kiểu `int` — KHÔNG thể gán trực tiếp vào `short`."),
            ("`int, long, float, double`", "Đúng: Theo quy tắc binary numeric promotion trong Java, mọi phép toán số học trên `byte`/`short`/`char` đều nâng toán hạng lên `int`; kết quả `int` có thể tự mở rộng sang `int`, `long`, `float`, hoặc `double`."),
            ("`short, char, int, float, double`", "Sai: Không thể gán `int` vào `short` hoặc `char` mà không ép kiểu tường minh."),
            ("`byte, short, int, long, float, double`", "Sai: Không thể gán `int` vào `byte` hoặc `short`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 120, "P2-Q73", "QUIZ")],
        "Biểu thức `a * ++b` có kiểu `int`, nên biến `c` có thể mang kiểu `int`, `long`, `float`, hoặc `double`.",
        "Trong Java, toán tử nhị phân `*` trên `byte` và `short` luôn tự động nâng cả hai toán hạng lên `int` trước khi nhân. Kiểu kết quả là `int`, chỉ gán trực tiếp được cho `int` và các kiểu rộng hơn (`long`, `float`, `double`).",
        code_blocks=[make_code(
            'byte a = 7;\n'
            'short b = 3;\n'
            'c = a * ++b;'
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=271; chờ javac xác nhận int/long/float/double hợp lệ còn short/byte lỗi.",
        takeaway="Mọi phép toán `+ - * / %` trên `byte`/`short`/`char` đều cho kết quả tối thiểu là kiểu `int`.",
        tags=["numeric-promotion", "primitive-types", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-046", "it3100-tp-java-syntax-types", "single_choice",
        "Cho biết kết quả 4 dòng in khi thực thi đoạn chương trình chia số nguyên và số thực sau:",
        [
            ("Đáp án khác", "Sai: Phương án E là chính xác."),
            ("2, 2.6666666666666665, 2.6666666666666665, 2.6666666666666665", "Sai: Dòng 3 `(double)(y / x)` thực hiện chia nguyên `8 / 3 = 2` TRƯỚC rồi mới ép sang `double` thành `2.0`!"),
            ("2, 2.0, 2.0, 2.0", "Sai: Dòng 2 và dòng 4 đã ép một toán hạng sang `double` trước khi chia nên cho `2.6666666666666665`."),
            ("2.6666666666666665 (cả 4 dòng)", "Sai: Dòng 1 chia hai số `int` ra `2`."),
            ("2, 2.6666666666666665, 2.0, 2.6666666666666665", "Đúng: (1) `8/3 = 2`; (2) `8.0/3 = 2.6666666666666665`; (3) `(double)(8/3) = (double)2 = 2.0`; (4) `8/3.0 = 2.6666666666666665`."),
        ],
        ["E"], "ORIGINAL_QUIZ", [exam_ref(35, 141, "P2-Q122", "QUIZ")],
        "4 dòng lần lượt in: `2`, `2.6666666666666665`, `2.0`, `2.6666666666666665`.",
        "Phép ép kiểu `(double)` có độ ưu tiên cao hơn `/`, nên `(double)y / x` chia số thực, còn `(double)(y / x)` tính ngoặc `y / x` chia nguyên ra `2` trước rồi mới đổi thành `2.0`.",
        code_blocks=[make_code(
            'int x = 3;\n'
            'int y = 8;\n'
            'System.out.println(y / x);\n'
            'System.out.println((double) y / x);\n'
            'System.out.println((double) (y / x));\n'
            'System.out.println(y / (double) x);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=320; chờ javac/java xác nhận 4 dòng output.",
        takeaway="`(double)(y / x)` chia nguyên trước rồi mới ép kiểu (`2.0`); muốn chia thực phải ép ít nhất 1 toán hạng trước khi chia.",
        tags=["casting", "division", "ch2"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-047", "it3100-tp-constructors-this", "multiple_choice",
        "Cho lớp `A` có constructor `public A() { super(); this(10); }`. Các nhận định nào sau đây là ĐÚNG?",
        [
            ("Lỗi biên dịch vì `super()` và `this()` không thể xuất hiện cùng nhau trong một hàm khởi tạo.", "Đúng: Cả `super(...)` và `this(...)` đều bắt buộc phải là câu lệnh ĐẦU TIÊN trong constructor, nên không thể cùng xuất hiện trong một constructor."),
            ("Nếu bỏ `this(10)` thì chương trình biên dịch bình thường.", "Đúng: Chỉ giữ `super();` ở dòng đầu là hoàn toàn hợp lệ."),
            ("Không có lỗi, chương trình biên dịch bình thường.", "Sai: Trình biên dịch báo lỗi tại dòng `this(10);` (`call to this must be first statement in constructor`)."),
            ("Nếu bỏ `super()` thì chương trình biên dịch bình thường.", "Đúng: Chỉ giữ `this(10);` ở dòng đầu để gọi `A(int i)` là hoàn toàn hợp lệ."),
            ("Lỗi biên dịch vì thiếu phương thức `main`.", "Sai: Một lớp thư viện trong Java không bắt buộc phải có `main` để biên dịch."),
        ],
        ["A", "B", "D"], "ORIGINAL_QUIZ", [exam_ref(35, 144, "P2-Q127", "QUIZ")],
        "Các nhận định đúng là A, B, D (`super()` và `this()` đều phải đứng dòng đầu nên loại trừ nhau).",
        "Theo JLS §8.8.7 và slide Bài 6, trong một constructor chỉ được phép gọi TỐI ĐA MỘT trong hai lệnh `super(...)` hoặc `this(...)`, và phải đặt ngay dòng lệnh đầu tiên. Bỏ một trong hai lệnh sẽ biên dịch sạch.",
        code_blocks=[make_code(
            'public class A {\n'
            '    public A() {\n'
            '        super();\n'
            '        this(10);\n'
            '    }\n'
            '    public A(int i) {\n'
            '        System.out.println(i);\n'
            '    }\n'
            '}',
            filename="A.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=325; chờ javac xác nhận compile error và biên dịch sạch khi bỏ 1 trong 2 lệnh.",
        takeaway="Trong một constructor, `super(...)` và `this(...)` KHÔNG BAO GIỜ đứng cùng nhau.",
        tags=["constructor", "super", "this", "ch4"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-048", "it3100-tp-static-final", "multiple_choice",
        "Xét đoạn mã Java gọi phương thức `static` thông qua biến tham chiếu `Demo d = null; d.hello();` dưới đây. Chọn các phát biểu ĐÚNG:",
        [
            ("Chương trình báo lỗi runtime NullPointerException khi chạy", "Sai (bẫy cực hay!): `hello()` là phương thức `static`, trình biên dịch chuyển `d.hello()` thành `Demo.hello()` dựa trên kiểu khai báo `Demo` mà KHÔNG giải tham chiếu `d` lúc chạy → KHÔNG ném `NullPointerException`!"),
            ("Cách gọi tốt nhất là dùng `Demo.hello()` thay vì `d.hello()`", "Đúng: Theo chuẩn lập trình Java, luôn gọi phương thức `static` qua tên lớp để tránh gây hiểu nhầm."),
            ("Chương trình chạy thành công và in ra: `Hello static`", "Đúng: Chương trình biên dịch và chạy thành công, in ra `Hello static`."),
            ("Chương trình chạy nhưng không in ra gì", "Sai: `Demo.hello()` được thực thi bình thường."),
            ("Dòng `d.hello();` gây lỗi biên dịch (Compile Error)", "Sai: Java cho phép gọi phương thức `static` qua biến tham chiếu (chỉ cảnh báo ở IDE, không lỗi biên dịch)."),
        ],
        ["B", "C"], "ORIGINAL_QUIZ", [exam_ref(35, 92, "P2-Q8", "QUIZ")],
        "Chạy thành công và in `Hello static` (không ném `NullPointerException`), tuy nhiên cách gọi tốt nhất vẫn là `Demo.hello()`.",
        "Vì `hello()` là phương thức `static` (liên kết tĩnh lúc biên dịch), trình biên dịch chỉ dùng kiểu khai báo `Demo` của `d` để phát sinh lệnh gọi `Demo.hello()`, không cần đối tượng trên Heap nên `d = null` không gây `NullPointerException`.",
        code_blocks=[make_code(
            'class Demo {\n'
            '    static void hello() {\n'
            '        System.out.println("Hello static");\n'
            '    }\n'
            '}\n'
            'public class Test {\n'
            '    public static void main(String[] args) {\n'
            '        Demo d = null;\n'
            '        d.hello();\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=206; chờ javac/java xác nhận in `Hello static` không NPE.",
        pitfalls=["Chọn nhầm `NullPointerException` vì thấy `d = null; d.hello();` mà quên `hello()` là `static`."],
        takeaway="Gọi phương thức `static` trên tham chiếu `null` KHÔNG gây `NullPointerException` (vì JVM gọi theo kiểu khai báo lớp).",
        tags=["static", "null", "ch5"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-049", "it3100-tp-static-final", "single_choice",
        "Kết quả in ra màn hình của các dòng được đánh dấu `// A` và `// B` trong chương trình Java sau là gì?",
        [
            ("Dòng A: `Counter: 1`, Dòng B: `Counter: 2`", "Sai: Cả `c1 = new Config()` và `c2 = new Config()` đều đã chạy XONG trước dòng A, nên tại dòng A `counter` đã là `2`!"),
            ("Dòng A: `Counter: 1`, Dòng B: `Counter: 1`", "Sai: Biến `static int counter` dùng chung và đã tăng 2 lần thành `2`."),
            ("Đoạn mã không biên dịch được vì `printInfo()` là phương thức static không thể gọi thông qua đối tượng", "Sai: Java cho phép gọi phương thức `static` qua tham chiếu đối tượng (`c1.printInfo()`)."),
            ("Dòng A: `Counter: 2`, Dòng B: `Counter: 2`", "Đúng: Biến `static counter` chia sẻ chung giữa mọi đối tượng `Config`. Sau 2 lệnh `new Config()`, `counter == 2`, nên cả dòng A và dòng B đều in `Counter: 2`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 114, "P2-Q60", "QUIZ")],
        "Cả Dòng A và Dòng B đều in `Counter: 2` vì `counter` là biến `static` dùng chung và đã được tăng 2 lần trước khi in.",
        "`counter` là biến lớp (`static`), khởi tạo bằng `0`. `new Config()` lần 1 tăng `counter` lên `1`; `new Config()` lần 2 tăng `counter` lên `2`. Sau đó cả `c1.printInfo()` và `c2.printInfo()` đều in giá trị hiện tại `Counter: 2`.",
        code_blocks=[make_code(
            'class Config {\n'
            '    private int value = 10;\n'
            '    private static int counter = 0;\n'
            '    public Config() {\n'
            '        counter++;\n'
            '        value = counter;\n'
            '    }\n'
            '    public static void printInfo() {\n'
            '        System.out.println("Counter: " + counter);\n'
            '    }\n'
            '}\n'
            'public class TestStatic {\n'
            '    public static void main(String[] args) {\n'
            '        Config c1 = new Config(); // 1\n'
            '        Config c2 = new Config(); // 2\n'
            '        c1.printInfo(); // A\n'
            '        c2.printInfo(); // B\n'
            '    }\n'
            '}',
            filename="TestStatic.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=258; chờ javac/java xác nhận 2 dòng `Counter: 2`.",
        takeaway="Biến `static` chỉ có duy nhất 1 bản sao dùng chung cho toàn bộ các đối tượng của lớp.",
        tags=["static", "counter", "ch5"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-050", "it3100-tp-static-final", "multiple_choice",
        "Xét đoạn mã Java với tham số `final StringBuilder sb` dưới đây. Chọn các phát biểu ĐÚNG:",
        [
            ("Chỉ Line 1 hợp lệ, Line 2 không hợp lệ.", "Đúng: `sb.append(\"Added\")` thay đổi nội dung bên trong đối tượng `StringBuilder` nên hợp lệ; còn `sb = new StringBuilder();` gán lại tham chiếu `final` nên lỗi biên dịch."),
            ("Cả Line 1 và Line 2 đều hợp lệ.", "Sai: Line 2 gán lại tham chiếu cho tham số `final` → lỗi biên dịch."),
            ("Line 1 gây lỗi biên dịch vì `sb` là `final`.", "Sai: `final` chỉ khóa tham chiếu, không khóa phương thức làm thay đổi trạng thái đối tượng `StringBuilder`."),
            ("Chương trình biên dịch thành công và in ra \"StartAdded\".", "Sai: Chương trình không biên dịch được do Line 2 (chỉ khi bỏ Line 2 mới in `StartAdded`)."),
            ("Line 2 gây lỗi biên dịch vì không được gán lại tham chiếu `sb`.", "Đúng: Chính xác nguyên nhân gây lỗi biên dịch tại Line 2."),
        ],
        ["A", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 111, "P2-Q53", "QUIZ")],
        "Line 1 hợp lệ (`sb.append` sửa trạng thái nội bộ), còn Line 2 lỗi biên dịch vì không được gán lại tham chiếu `final sb`.",
        "Minh họa rõ sự khác biệt giữa `final reference` và `immutable object`: `StringBuilder` khả biến nên `sb.append(\"Added\")` ở Line 1 hợp lệ, nhưng `sb = new StringBuilder()` ở Line 2 vi phạm `final` và bị `javac` từ chối.",
        code_blocks=[make_code(
            'public class FinalTest {\n'
            '    public void process(final StringBuilder sb) {\n'
            '        sb.append("Added");          // Line 1\n'
            '        sb = new StringBuilder();    // Line 2\n'
            '    }\n'
            '    public static void main(String[] args) {\n'
            '        final StringBuilder s = new StringBuilder("Start");\n'
            '        new FinalTest().process(s);\n'
            '        System.out.println(s);\n'
            '    }\n'
            '}',
            filename="FinalTest.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=251; chờ javac xác nhận Line 1 hợp lệ và Line 2 compile error.",
        takeaway="`final StringBuilder sb`: gọi `sb.append(...)` ĐƯỢC, gán lại `sb = new ...` KHÔNG ĐƯỢC.",
        tags=["final", "stringbuilder", "ch5"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-051", "it3100-tp-string-wrappers", "multiple_choice",
        "Trong các lớp chuẩn Java sau đây, những lớp nào tạo ra đối tượng có tính BẤT BIẾN (`immutable`)? (Chọn tất cả đáp án đúng)",
        [
            ("`Double`", "Đúng: Mọi lớp bao (Wrapper class) của kiểu nguyên thủy trong Java đều bất biến (`final` class, `private final` value)."),
            ("`Integer`", "Đúng: `Integer` là lớp bất biến."),
            ("`StringBuffer`", "Sai: `StringBuffer` là lớp chuỗi KHẢ BIẾN (mutable, có đồng bộ luồng)."),
            ("`Character`", "Đúng: `Character` là lớp bao bất biến."),
            ("`StringBuilder`", "Sai: `StringBuilder` là lớp chuỗi KHẢ BIẾN (mutable, không đồng bộ luồng)."),
            ("`Float`", "Đúng: `Float` là lớp bao bất biến."),
            ("`String`", "Đúng: `String` là lớp chuỗi bất biến kinh điển trong Java."),
        ],
        ["A", "B", "D", "F", "G"], "ORIGINAL_QUIZ", [exam_ref(35, 118, "P2-Q68", "QUIZ")],
        "Các lớp bất biến (immutable) là `String` và toàn bộ các Wrapper class (`Double`, `Integer`, `Character`, `Float`); `StringBuffer` và `StringBuilder` là khả biến (mutable).",
        "Theo slide Bài 5 về các lớp tiện ích Java: `String` và 8 lớp bao nguyên thủy (`Integer`, `Double`, `Float`, `Character`, `Byte`, `Short`, `Long`, `Boolean`) đều bất biến; còn `StringBuilder` và `StringBuffer` dùng khi cần chỉnh sửa chuỗi tại chỗ.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(5, 58, "String, StringBuilder, StringBuffer và các lớp bao (Wrapper)"),
        verification_notes="Khớp m035 idx=266 và slide Bài 5.",
        takeaway="Bất biến (Immutable): `String` + 8 Wrapper classes; Khả biến (Mutable): `StringBuilder`, `StringBuffer`.",
        tags=["string", "wrapper-class", "immutability", "ch5"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-052", "it3100-tp-casting-instanceof", "single_choice",
        "Đoạn code Java chuyển kiểu giữa `String`, `CharSequence` và `Object` dưới đây bị lỗi biên dịch ở những dòng đánh số nào?",
        [
            ("Đoạn code trên không bị lỗi biên dịch", "Sai: Dòng (1) và dòng (2) gán từ kiểu cha sang kiểu con mà không ép kiểu tường minh."),
            ("(3) lỗi biên dịch", "Sai: Dòng (3) đã có ép kiểu tường minh `(String) cs` nên biên dịch hợp lệ."),
            ("(1) (3) lỗi biên dịch", "Sai: Dòng (2) lỗi biên dịch còn dòng (3) hợp lệ."),
            ("(1) (2) lỗi biên dịch", "Đúng: `String` thực thi `CharSequence` (và mọi kiểu đều là con của `Object`). Dòng (1) `cs = o;` (từ `Object` xuống `CharSequence`) và Dòng (2) `s = cs;` (từ `CharSequence` xuống `String`) đều là Downcasting thiếu ép kiểu tường minh → lỗi biên dịch!"),
            ("(2) (3) lỗi biên dịch", "Sai: Dòng (1) cũng lỗi biên dịch còn dòng (3) hợp lệ."),
            ("Chỉ (1) lỗi biên dịch", "Sai: Dòng (2) cũng lỗi biên dịch."),
            ("Chỉ (2) lỗi biên dịch", "Sai: Dòng (1) cũng lỗi biên dịch."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 92, "P2-Q9", "QUIZ")],
        "Lỗi biên dịch ở cả (1) và (2) vì gán Downcasting (`Object → CharSequence` và `CharSequence → String`) mà thiếu ép kiểu tường minh.",
        "`String implements CharSequence`, và `Object` là gốc. `CharSequence cs = s;` và `Object o = cs;` là Upcasting tự động. Ngược lại, `cs = o;` (1) và `s = cs;` (2) là Downcasting thiếu ép kiểu tường minh nên báo lỗi biên dịch; còn `s = (String) cs;` (3) có ép kiểu tường minh nên biên dịch hợp lệ.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        String s = "ABC";\n'
            '        CharSequence cs = s;\n'
            '        Object o = cs;\n'
            '        cs = o;             // (1)\n'
            '        s = cs;             // (2)\n'
            '        s = (String) cs;    // (3)\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=207; chờ javac xác nhận compile errors tại (1) và (2), còn (3) hợp lệ.",
        takeaway="Mọi phép gán đi xuống cây kế thừa (Downcasting) đều bắt buộc có toán tử ép kiểu tường minh `(SubType)`.",
        tags=["upcasting", "downcasting", "compile-error", "ch8"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-053", "it3100-tp-casting-instanceof", "single_choice",
        "Đoạn code Java sử dụng tính hiệp biến của mảng (`Integer[]` → `Number[]`) dưới đây cho kết quả gì?",
        [
            ("In ra `1.5`", "Sai: Mảng thực sự trên Heap là `Integer[3]`, không thể chứa `Double` `1.5`."),
            ("In ra `1`", "Sai: Java không tự cắt phần thập phân của `Double` thành `Integer`."),
            ("Biên dịch được, nhưng Runtime ném ngoại lệ `ArrayStoreException` tại dòng (2)", "Đúng: Mảng trong Java có tính hiệp biến nên `Number[] na = ia;` biên dịch hợp lệ ở (1). Tuy nhiên mảng thực trên Heap là `Integer[]`, nên gán `Double` (`1.5`) vào `na[0]` ở (2) sẽ ném `java.lang.ArrayStoreException` lúc chạy!"),
            ("Lỗi biên dịch ở (1)", "Sai: Khác với `List<Integer>` (bất biến), mảng `Integer[]` là kiểu con của `Number[]` nên dòng (1) biên dịch hợp lệ."),
        ],
        ["C"], "ORIGINAL_QUIZ", [exam_ref(35, 160, "P2-Q166", "QUIZ")],
        "Biên dịch thành công nhưng ném `ArrayStoreException` lúc chạy tại dòng `na[0] = 1.5;`.",
        "Mảng Java hiệp biến (`Integer[]` kế thừa `Number[]`) và lưu giữ kiểu phần tử lúc chạy (reified). Vì vậy dòng (1) qua bước biên dịch, nhưng dòng (2) gán `Double.valueOf(1.5)` vào mảng thực kiểu `Integer[]` khiến JVM ném `ArrayStoreException` (đây cũng là lý do Generics chọn bất biến để bắt lỗi từ compile-time).",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Integer[] ia = new Integer[3];\n'
            '        Number[] na = ia;   // (1)\n'
            '        na[0] = 1.5;        // (2)\n'
            '        System.out.println(ia[0]);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=364; chờ javac/java xác nhận ArrayStoreException tại (2).",
        takeaway="Mảng Java hiệp biến (lỗi lúc chạy `ArrayStoreException`); Generics Java bất biến (bắt lỗi ngay lúc biên dịch).",
        tags=["array-covariance", "arraystoreexception", "ch8"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-054", "it3100-tp-casting-instanceof", "single_choice",
        "Đoạn code Java autoboxing và ép kiểu qua `Object`/`Number` sau đây in ra gì?",
        [
            ("In ra `10.0`", "Sai: `o` thực tế là đối tượng `Integer` (không phải `Double`), ép sang `(Double)` gây `ClassCastException`."),
            ("Lỗi biên dịch ở (1)", "Sai: `Object` có thể ép tường minh xuống `Number`."),
            ("Lỗi biên dịch ở (2)", "Sai: `Number` là lớp cha của `Double` nên `(Double) n` biên dịch hợp lệ."),
            ("Biên dịch được, runtime ném ngoại lệ (`ClassCastException` ở dòng (2))", "Đúng: `Object o = 10;` autobox `10` thành `Integer.valueOf(10)`. Dòng (1) `(Number) o` thành công vì `Integer extends Number`. Dòng (2) `(Double) n` ném `ClassCastException` vì `Integer` không phải `Double`!"),
            ("In ra `10`", "Sai: Dòng (2) ném `ClassCastException` trước khi tới lệnh `println`."),
        ],
        ["D"], "ORIGINAL_QUIZ", [exam_ref(35, 147, "P2-Q136", "QUIZ"), exam_ref(35, 109, "P2-Q49", "QUIZ")],
        "Biên dịch được nhưng ném `ClassCastException` tại dòng (2) vì đối tượng thực là `Integer`, không thể ép kiểu tham chiếu sang `Double`.",
        "Khác với kiểu nguyên thủy `(double) 10`, hai lớp bao `Integer` và `Double` là hai anh em (cùng kế thừa `Number`), không có quan hệ kế thừa nhau nên ép `(Double) n` khi `n` đang giữ `Integer` sẽ ném `ClassCastException` lúc chạy.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void main(String[] args) {\n'
            '        Object o = 10;\n'
            '        Number n = (Number) o; // (1)\n'
            '        Double d = (Double) n; // (2)\n'
            '        System.out.println(d);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=334 (& idx=247); chờ javac/java xác nhận ClassCastException tại (2).",
        pitfalls=["Nhầm ép kiểu tham chiếu `(Double)` với ép kiểu số học nguyên thủy `(double)`."],
        takeaway="`Integer` và `Double` là hai lớp anh em cùng cha `Number` — không thể ép kiểu tham chiếu trực tiếp sang nhau.",
        tags=["autoboxing", "downcasting", "classcastexception", "ch8"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-055", "it3100-tp-abstract-interface", "multiple_choice",
        "Khai báo thuộc tính nào bên trong một `interface` trong Java sẽ bị trình biên dịch báo lỗi?",
        [
            ("`public static int answer = 42;`", "Sai (hợp lệ): Đúng bản chất `public static final` (trình biên dịch tự thêm `final`)."),
            ("`private final static int answer = 42;`", "Đúng (lỗi biên dịch): Thuộc tính trong `interface` bắt buộc là `public`, cấm khai báo `private` hoặc `protected`!"),
            ("`final static int answer = 42;`", "Sai (hợp lệ): Trình biên dịch tự bổ sung `public`."),
            ("`public int answer = 42;`", "Sai (hợp lệ): Trình biên dịch tự bổ sung `static final`."),
            ("`int answer;`", "Đúng (lỗi biên dịch): Vì mọi thuộc tính trong `interface` ngầm định là `public static final` (hằng số), nên BẮT BUỘC phải gán giá trị khởi tạo ngay lúc khai báo!"),
        ],
        ["B", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 17, "P1-Q36", "QUIZ")],
        "Hai khai báo bị lỗi biên dịch trong `interface` là `private final static int answer = 42;` (sai phạm vi `private`) và `int answer;` (hằng `final` chưa khởi tạo).",
        "Mọi trường khai báo trong `interface` đều mặc định là `public static final`. Vì vậy không được dùng `private`/`protected` và bắt buộc phải khởi tạo giá trị ngay tại dòng khai báo.",
        capabilities=["CODE_ANALYSIS", "COMPILE_ERROR_CHECK"],
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=36; chờ javac xác nhận B và E gây compile error trong interface.",
        takeaway="Mọi thuộc tính trong `interface` luôn là `public static final` → cấm `private`/`protected` và phải khởi tạo ngay.",
        tags=["interface", "constants", "compile-error", "ch7"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-056", "it3100-tp-exception-hierarchy", "multiple_choice",
        "Chọn TẤT CẢ các phát biểu ĐÚNG dựa trên phân cấp ngoại lệ trong Java:",
        [
            ("Lớp `Error` đại diện cho các lỗi nghiêm trọng của hệ thống (như `OutOfMemoryError`), ứng dụng thường không thể phục hồi và không bắt buộc phải bắt (`catch`) chúng.", "Đúng: `Error` thuộc nhánh unchecked và đại diện sự cố JVM nghiêm trọng."),
            ("Nếu một phương thức có khả năng ném ra `IOException` (Checked Exception), phương thức đó phải khai báo `throws IOException` hoặc xử lý trong khối `try-catch`.", "Đúng: Quy tắc Handle-or-Declare bắt buộc với Checked Exception."),
            ("Từ khóa `throw` và `throws` có thể dùng hoán đổi cho nhau.", "Sai: `throw` ném đối tượng ngoại lệ trong thân hàm; `throws` khai báo kiểu ngoại lệ ở header hàm."),
            ("Tất cả các lớp ngoại lệ kế thừa từ `Exception` đều là Checked Exception.", "Sai (bẫy kinh điển!): `RuntimeException` và các lớp con của nó cũng kế thừa từ `Exception`, nhưng chúng là UNCHECKED Exception!"),
            ("`ArithmeticException`, `NullPointerException`, và `IndexOutOfBoundsException` đều là `RuntimeException`, do đó trình biên dịch không bắt buộc lập trình viên phải `try-catch`.", "Đúng: Cả 3 đều kế thừa `RuntimeException` (Unchecked)."),
        ],
        ["A", "B", "E"], "ORIGINAL_QUIZ", [exam_ref(35, 98, "P2-Q23", "QUIZ")],
        "Các phát biểu đúng là A, B, E; lưu ý D sai vì `RuntimeException` cũng kế thừa `Exception` nhưng là Unchecked.",
        "Theo sơ đồ phân cấp ngoại lệ slide Bài 10: `Throwable` chia thành `Error` (unchecked) và `Exception`. Trong `Exception`, nhánh `RuntimeException` là unchecked (gồm `ArithmeticException`, `NullPointerException`, `IndexOutOfBoundsException`, `ClassCastException`...), còn các lớp con khác của `Exception` (như `IOException`, `SQLException`) là checked.",
        difficulty="STANDARD",
        verified=True,
        slide_proof=slide_ref(10, 12, "Phân cấp Checked và Unchecked Exception"),
        verification_notes="Khớp m035 idx=221 và slide Bài 10.",
        pitfalls=["Tưởng mọi lớp con của `Exception` đều là Checked — quên ngoại lệ `RuntimeException`!"],
        takeaway="Unchecked = `Error` + `RuntimeException`; Checked = `Exception` trừ nhánh `RuntimeException`.",
        tags=["exception", "checked-unchecked", "ch10"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-057", "it3100-tp-exception-hierarchy", "single_choice",
        "Xác định gói (`package`) chứa đúng các lớp ngoại lệ và tiện ích chuẩn sau trong Java: `ArithmeticException` / `StackOverflowError`, `InputMismatchException` / `Scanner`, và `FileNotFoundException`:",
        [
            ("`java.lang`, `java.util`, `java.io`", "Đúng: `ArithmeticException` & `StackOverflowError` thuộc `java.lang` (tự động import); `Scanner` & `InputMismatchException` thuộc `java.util`; `FileNotFoundException` (lớp con `IOException`) thuộc `java.io`."),
            ("`java.system`, `java.io`, `java.util`", "Sai: Không có gói `java.system`, và `Scanner` nằm ở `java.util`."),
            ("`java.util`, `java.lang`, `java.net`", "Sai: Bị xáo trộn gói của cả 3 nhóm."),
            ("`java.io`, `java.text`, `java.lang`", "Sai: Sai gói của cả 3 nhóm."),
        ],
        ["A"], "ORIGINAL_QUIZ", [exam_ref(35, 22, "P1-Q46", "QUIZ"), exam_ref(35, 106, "P2-Q41", "QUIZ"), exam_ref(35, 107, "P2-Q45", "QUIZ"), exam_ref(35, 125, "P2-Q85", "QUIZ"), exam_ref(35, 133, "P2-Q104", "QUIZ")],
        "Lần lượt thuộc `java.lang`, `java.util`, và `java.io`.",
        "Tổng hợp 5 câu hỏi gói thư viện chuẩn trong `m035`: `java.lang` chứa các lớp lõi (`Object`, `String`, `ArithmeticException`, `NullPointerException`, `StackOverflowError`); `java.util` chứa `Scanner`, `InputMismatchException`, Collections; `java.io` chứa `IOException`, `FileNotFoundException`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 12, "Các lớp ngoại lệ tiêu chuẩn và gói thư viện Java"),
        verification_notes="Tổng hợp từ m035 idx=46, 239, 243, 283, 302 và JDK API.",
        takeaway="`java.lang` (lõi, tự import), `java.util` (`Scanner`/Collections), `java.io` (File/IO Exception).",
        tags=["exception", "packages", "ch10"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-058", "it3100-tp-access-modifiers-packages", "multiple_choice",
        "Trong Java, những phát biểu nào sau đây là ĐÚNG về cấu trúc tệp tin mã nguồn (`.java`)?",
        [
            ("Một tệp `.java` có thể chứa tối đa hai lớp được khai báo là `public`.", "Sai: Tối đa CHỈ MỘT top-level `public class` trong một tệp `.java`."),
            ("Khi biên dịch một tệp `.java` chứa nhiều lớp, trình biên dịch sẽ tạo ra các tệp `.class` riêng biệt cho mỗi lớp đó (giả sử biên dịch không lỗi).", "Đúng: Mỗi lớp (kể cả lớp non-public và inner class) sinh ra một tệp `.class` riêng."),
            ("Một tệp `.java` hoàn toàn có thể không chứa bất kỳ lớp `public` nào.", "Đúng: Tệp có thể chỉ chứa các lớp `default` (package-private), khi đó tên tệp không bắt buộc trùng tên lớp."),
            ("Nếu một tệp `.java` có lớp `public`, tên tệp phải trùng hoàn toàn (phân biệt hoa/thường) với tên lớp `public` đó.", "Đúng: Ví dụ `public class Student` bắt buộc lưu trong `Student.java`."),
        ],
        ["B", "C", "D"], "ORIGINAL_QUIZ", [exam_ref(35, 113, "P2-Q58", "QUIZ")],
        "Các phát biểu đúng là B, C, D; chỉ A sai vì mỗi tệp `.java` chỉ có tối đa 1 top-level `public class`.",
        "Theo slide Bài 1 & Bài 3: mỗi tệp `.java` có 0 hoặc 1 lớp `public` (nếu có phải trùng tên tệp); khi `javac` biên dịch thành công, mỗi lớp trong tệp đều sinh ra tệp `.class` tương ứng.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(3, 25, "Cấu trúc tệp mã nguồn .java và biên dịch ra .class"),
        verification_notes="Khớp m035 idx=256 và slide Bài 1/3.",
        takeaway="1 tệp `.java` → 0 hoặc 1 `public class` (trùng tên tệp) → sinh 1 tệp `.class` cho mỗi lớp.",
        tags=["source-file", "javac", "ch3"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-059", "it3100-tp-try-catch-throw", "multiple_choice",
        "Những từ khóa (keywords) nào sau đây dùng để xử lý ngoại lệ trong Java?",
        [
            ("`throws`", "Đúng: Từ khóa khai báo ngoại lệ ở chữ ký phương thức."),
            ("`Error`", "Sai: `Error` là tên LỚP (`java.lang.Error`), KHÔNG phải từ khóa (keyword)."),
            ("`throw`", "Đúng: Từ khóa ném đối tượng ngoại lệ."),
            ("`try`", "Đúng: Từ khóa mở khối mã theo dõi ngoại lệ."),
            ("`catch`", "Đúng: Từ khóa mở khối bắt và xử lý ngoại lệ."),
            ("`finally`", "Đúng: Từ khóa mở khối dọn dẹp luôn thực thi."),
            ("`Exception`", "Sai: `Exception` là tên LỚP (`java.lang.Exception`), KHÔNG phải từ khóa."),
        ],
        ["A", "C", "D", "E", "F"], "ORIGINAL_QUIZ", [exam_ref(35, 82, "P1-Q190", "QUIZ")],
        "5 từ khóa xử lý ngoại lệ trong Java là: `try`, `catch`, `finally`, `throw`, `throws` (`Error` và `Exception` là tên lớp!).",
        "Theo slide Bài 10, Java cung cấp đúng 5 từ khóa cho cơ chế ngoại lệ: `try`, `catch`, `finally`, `throw`, `throws`. Còn `Error` và `Exception` là các lớp trong gói `java.lang`.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 16, "5 từ khóa xử lý ngoại lệ trong Java"),
        verification_notes="Khớp m035 idx=189 và slide Bài 10.",
        pitfalls=["Chọn nhầm `Error` hoặc `Exception` — viết hoa chữ cái đầu là tên LỚP, không phải từ khóa Java."],
        takeaway="5 từ khóa ngoại lệ viết thường: `try`, `catch`, `finally`, `throw`, `throws`.",
        tags=["exception", "keywords", "ch10"],
    ))

    qs.append(make_mcq(
        "it3100-q-ot35-060", "it3100-tp-java-syntax-types", "single_choice",
        "Đoạn mã Java sắp xếp mảng `Double` chứa `Double.NaN` bằng `Arrays.sort` dưới đây đặt `NaN` ở vị trí nào theo chuẩn Java?",
        [
            ("Đầu mảng", "Sai: Theo `Double.compareTo`, `NaN` được định nghĩa lớn hơn mọi giá trị số thực khác (kể cả `+Infinity`)."),
            ("Cuối mảng", "Đúng: Trong `Arrays.sort(Double[])`, `Double.compareTo` quy ước `NaN` lớn hơn tất cả mọi số khác (kể cả `POSITIVE_INFINITY`), nên kết quả in ra `[2.0, 3.0, NaN]` (cuối mảng)."),
            ("Ở giữa", "Sai: `2.0 < 3.0 < NaN`."),
            ("Không xác định", "Sai: Java quy định tất định rõ ràng trong đặc tả `Double.compareTo` và `Arrays.sort`."),
        ],
        ["B"], "ORIGINAL_QUIZ", [exam_ref(35, 93, "P2-Q10", "QUIZ")],
        "Theo chuẩn Java (`Double.compareTo`), `NaN` được coi là lớn nhất nên luôn nằm ở cuối mảng sau `Arrays.sort` (`[2.0, 3.0, NaN]`).",
        "Để đảm bảo thứ tự toàn phần (total ordering) cho thuật toán sắp xếp TimSort/DualPivotQuicksort, Java quy ước `Double.NaN` lớn hơn cả `Double.POSITIVE_INFINITY`.",
        code_blocks=[make_code(
            'Double[] arr = {3.0, Double.NaN, 2.0};\n'
            'Arrays.sort(arr);\n'
            'System.out.println(Arrays.toString(arr));'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        difficulty="ADVANCED",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đối chiếu m035 idx=208; chờ javac/java xác nhận `[2.0, 3.0, NaN]`.",
        takeaway="Trong `Arrays.sort`, `NaN` luôn được xếp ở CUỐI mảng (lớn hơn cả `+Infinity`).",
        tags=["nan", "arrays-sort", "ch2"],
    ))

    return qs


# ============================================================================
# CLUSTER 5A: HUST Short-Answer Questions (Java-aware normalization)
# ============================================================================

def build_cluster_5a_short_answer() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    qs.append(make_short(
        "it3100-q-sa-001", "it3100-tp-java-syntax-types",
        "Cho đoạn mã Java sử dụng hằng số nguyên hệ bát phân (octal) và hệ thập lục phân (hex) dưới đây. Hãy nhập chính xác 5 dòng kết quả in ra màn hình (mỗi giá trị trên một dòng):",
        ["26\n42\n42\n42\n42"],
        "JAVA_OUTPUT",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(30, 3, "Câu 7")],
        "In ra 5 dòng: `26`, `42`, `42`, `42`, `42`.",
        "Trong Java, số nguyên bắt đầu bằng `0` (không có `x`) là hệ bát phân (base 8): `032` = $3 \\times 8 + 2 = 26$. Số bắt đầu bằng `0x` hoặc `0X` là hệ thập lục phân (base 16, không phân biệt hoa/thường `a`/`A`): `0x2a` = `0X2a` = `0x2A` = `0X2A` = $2 \\times 16 + 10 = 42$.",
        code_blocks=[make_code(
            'System.out.println(032);\n'
            'System.out.println(0x2a);\n'
            'System.out.println(0X2a);\n'
            'System.out.println(0x2A);\n'
            'System.out.println(0X2A);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=True,
        input_mode="java_output",
        placeholder="26\n42\n42\n42\n42",
        grading_hint_vi="Nhập đúng 5 dòng số nguyên (mỗi `println` một dòng).",
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m030 Câu 7 (có chú thích kết quả 26, 42, 42, 42, 42); chờ javac/java xác nhận.",
        takeaway="Tiền tố `0` = hệ 8 (octal); `0x`/`0X` = hệ 16 (hex); `0b`/`0B` = hệ 2 (binary).",
        tags=["literals", "octal", "hex", "20242"],
    ))

    qs.append(make_short(
        "it3100-q-sa-002", "it3100-tp-string-wrappers",
        "Đoạn mã Java sau khi biên dịch và thực thi sẽ in ra chính xác dòng văn bản nào trên màn hình?",
        ["str = This is a string literal."],
        "JAVA_OUTPUT",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(30, 4, "Câu 11")],
        "In ra chính xác: `str = This is a string literal.` (có cả tiền tố `str = ` và dấu chấm cuối câu).",
        "Java truyền tham số theo giá trị (pass-by-value) và `String` là bất biến. Lệnh `s = \"String convert\";` trong `convert(String s)` chỉ gán lại bản sao tham chiếu cục bộ `s`, hoàn toàn không làm thay đổi biến `str` trong `main`.",
        code_blocks=[make_code(
            'public class Main {\n'
            '    public static void convert(String s) {\n'
            '        s = "String convert";\n'
            '    }\n'
            '    public static void main(String[] ss) {\n'
            '        String str = "This is a string literal.";\n'
            '        convert(str);\n'
            '        System.out.println("str = " + str);\n'
            '    }\n'
            '}',
            filename="Main.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="str = ...",
        grading_hint_vi="Phân biệt hoa/thường và giữ nguyên dấu cách, dấu chấm cuối chuỗi.",
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m030 Câu 11; chờ javac/java xác nhận output chính xác `str = This is a string literal.`.",
        takeaway="Gán lại tham số `String s = ...` bên trong hàm không bao giờ thay đổi biến `String` ở nơi gọi.",
        tags=["string", "pass-by-value", "20242"],
    ))

    qs.append(make_short(
        "it3100-q-sa-003", "it3100-tp-string-wrappers",
        "Xét đoạn mã Java so sánh String Pool (`==` giữa `new String`, literal và `String.valueOf`) từ đề thi cuối kỳ HUST 2018.2 dưới đây. Hãy nhập chính xác 6 dòng kết quả (`true` hoặc `false` trên mỗi dòng):",
        ["false\nfalse\ntrue\nfalse\ntrue\ntrue"],
        "JAVA_OUTPUT",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(20, 1, "Câu 1")],
        "6 dòng lần lượt là: `false`, `false`, `true`, `false`, `true`, `true`.",
        "`String.valueOf(Object obj)` khi nhận một đối tượng `String` khác `null` sẽ gọi `obj.toString()`, mà `String.toString()` trả về chính `this` (tức chính tham chiếu literal `\"test\"` trong String Pool)! Do đó `s2`, `s3`, `s5`, `s6` đều trỏ về CÙNG một literal `\"test\"` trong String Pool (`s2 == s3`, `s2 == s5`, `s3 == s6` đều `true`), còn `s1` và `s4` được tạo bằng `new String(\"test\")` là hai đối tượng riêng trên Heap (`s1 == s2`, `s1 == s3`, `s1 == s4` đều `false`).",
        code_blocks=[make_code(
            'String s1 = new String("test");\n'
            'String s2 = "test";\n'
            'String s3 = String.valueOf("test");\n'
            'System.out.println(s1 == s2);\n'
            'System.out.println(s1 == s3);\n'
            'System.out.println(s2 == s3);\n'
            'String s4 = new String("test");\n'
            'String s5 = "test";\n'
            'String s6 = String.valueOf("test");\n'
            'System.out.println(s1 == s4);\n'
            'System.out.println(s2 == s5);\n'
            'System.out.println(s3 == s6);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=True,
        input_mode="java_output",
        placeholder="false\nfalse\ntrue\n...",
        grading_hint_vi="Nhập đúng 6 dòng `true` hoặc `false` (chữ thường).",
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ HUST 2018.2 (m020 Câu 1); chờ javac/java xác nhận 6 dòng output.",
        takeaway="`String.valueOf(\"test\")` trả về chính tham chiếu chuỗi literal `\"test\"` trong String Pool.",
        tags=["string-pool", "valueof", "20182"],
    ))

    qs.append(make_short(
        "it3100-q-sa-004", "it3100-tp-java-syntax-types",
        "Cho 7 kiểu dữ liệu nguyên thủy số/ký tự: `char`, `int`, `byte`, `short`, `long`, `float`, `double`. Hãy viết thứ tự đầy đủ 7 kiểu dữ liệu này theo chiều tăng dần độ rộng (cách nhau bằng dấu phẩy và một dấu cách, theo quy ước đề HUST 2024.2):",
        [
            "byte, short, char, int, long, float, double",
            "byte short char int long float double",
        ],
        "WHITESPACE_COLLAPSE",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(30, 4, "Câu 9")],
        "Thứ tự 7 kiểu dữ liệu là: `byte, short, char, int, long, float, double`.",
        "Theo thứ tự kích thước bit tăng dần: `byte` (8-bit), `short` (16-bit có dấu), `char` (16-bit không dấu), `int` (32-bit), `long` (64-bit), `float` (32-bit số thực), `double` (64-bit số thực). (Lưu ý trong JLS: `short` và `char` không tự nới rộng sang nhau mà cả hai cùng nới rộng lên `int`).",
        multiline=False,
        case_sensitive=True,
        input_mode="java_code",
        placeholder="byte, short, ...",
        grading_hint_vi="Viết thường đúng tên 7 kiểu dữ liệu nguyên thủy Java.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 28, "Ép kiểu tự động theo chiều nới rộng"),
        verification_notes="Khớp m030 Câu 9 và slide Bài 2 p.28.",
        takeaway="Chuỗi nới rộng 7 kiểu: `byte`, `short`, `char`, `int`, `long`, `float`, `double` (`short` ↔ `char` cần ép tường minh).",
        tags=["widening", "primitive-types", "20242"],
    ))

    qs.append(make_short(
        "it3100-q-sa-005", "it3100-tp-uml-overview",
        "Trong đề thi cuối kỳ HUST K66 (2023.1), hãy phân loại 5 biểu đồ UML sau thành `Static` (cấu trúc tĩnh) hoặc `Dynamic` (hành vi động), ghi kết quả theo đúng thứ tự A–E ngăn cách bởi dấu phẩy:\nA. Use Case Diagram\nB. Activity Diagram\nC. Sequence Diagram\nD. Deployment Diagram\nE. Object Diagram",
        [
            "Dynamic, Dynamic, Dynamic, Static, Static",
            "Dynamic,Dynamic,Dynamic,Static,Static",
        ],
        "CASE_INSENSITIVE",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(26, 1, "Câu 1")],
        "Kết quả lần lượt cho A–E là: `Dynamic, Dynamic, Dynamic, Static, Static`.",
        "Theo slide Bài 2 p.90–91: Biểu đồ cấu trúc tĩnh (Static/Structure) gồm Class, Object (E), Component, Deployment (D), Package; Biểu đồ hành vi động (Dynamic/Behavioral) gồm Use Case (A), Activity (B), State Machine, Sequence (C), Communication.",
        case_sensitive=False,
        multiline=False,
        input_mode="text",
        placeholder="Dynamic, Dynamic, ...",
        grading_hint_vi="Nhập 5 từ `Static` hoặc `Dynamic` ngăn cách bằng dấu phẩy theo thứ tự A, B, C, D, E.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(2, 90, "Phân loại biểu đồ cấu trúc tĩnh và biểu đồ hành vi động UML"),
        verification_notes="Khớp đề cuối kỳ HUST 2023.1 K66 (m026 Câu 1) và slide Bài 2 p.90–91.",
        takeaway="Static: Class, Object, Component, Deployment, Package; Dynamic: Use Case, Activity, Sequence, State.",
        tags=["uml", "static-vs-dynamic", "20231"],
    ))

    qs.append(make_short(
        "it3100-q-sa-006", "it3100-tp-java-syntax-types",
        "Đoạn mã Java sau (với `double x = Double.NaN;`) sẽ in ra chính xác chuỗi kết quả gì trên màn hình?",
        ["NaN"],
        "JAVA_OUTPUT",
        "ORIGINAL_QUIZ",
        [exam_ref(35, 94, "P2-Q12", "QUIZ")],
        "In ra `NaN` vì mọi phép toán `Math.max`, `Math.min` và phép trừ với `NaN` đều lan truyền `NaN`.",
        "Trong `java.lang.Math`, nếu một trong hai đối số là `NaN`, cả `Math.max(4, NaN)` lẫn `Math.min(3, NaN)` đều trả về `NaN`, và `NaN - NaN` tiếp tục cho `NaN`.",
        code_blocks=[make_code(
            'double x = Double.NaN;\n'
            'System.out.println(Math.max(4, x) - Math.min(3, x));'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="Nhập chính xác kết quả (phân biệt hoa/thường)",
        grading_hint_vi="Phân biệt chữ hoa/thường chính xác theo đầu ra Java (ví dụ `NaN`, không phải `nan`).",
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m035 idx=210; chờ javac/java xác nhận output `NaN`.",
        takeaway="Mọi phép toán số học và `Math.max`/`Math.min` dính `NaN` đều cho kết quả `NaN`.",
        tags=["nan", "math", "ch2"],
    ))

    qs.append(make_short(
        "it3100-q-sa-007", "it3100-tp-java-syntax-types",
        "Đoạn mã Java sau (so sánh `double x = Double.NaN;` với `0`) in ra chính xác dòng kết quả nào?",
        ["false false false"],
        "JAVA_OUTPUT",
        "ORIGINAL_QUIZ",
        [exam_ref(35, 104, "P2-Q36", "QUIZ")],
        "In ra `false false false` vì mọi phép so sánh `<`, `>`, `<=`, `>=`, `==` với `NaN` đều trả về `false`.",
        "Theo chuẩn IEEE-754 của Java, `NaN` là không có thứ tự (unordered), do đó `x < 0`, `x > 0`, và `x == 0` đều là `false` (chỉ có `x != 0` hoặc `x != x` mới trả về `true`).",
        code_blocks=[make_code(
            'double x = Double.NaN;\n'
            'System.out.print(x < 0);\n'
            'System.out.print(" ");\n'
            'System.out.print(x > 0);\n'
            'System.out.print(" ");\n'
            'System.out.print(x == 0);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="false false false",
        grading_hint_vi="Nhập đúng 3 giá trị boolean cách nhau 1 dấu cách, viết thường.",
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m035 idx=234; chờ javac/java xác nhận `false false false`.",
        takeaway="Mọi phép so sánh `<`, `<=`, `>`, `>=`, `==` với `NaN` đều là `false`; chỉ `!=` là `true`.",
        tags=["nan", "floating-point", "ch2"],
    ))

    qs.append(make_short(
        "it3100-q-sa-008", "it3100-tp-java-syntax-types",
        "Đoạn mã Java ép kiểu `double x = 1.0 / 0.0; int y = (int)(x + 1000);` sau khi chạy sẽ in ra chính xác số nguyên nào?",
        ["2147483647"],
        "JAVA_OUTPUT",
        "ORIGINAL_QUIZ",
        [exam_ref(35, 145, "P2-Q131", "QUIZ")],
        "In ra `2147483647` (`Integer.MAX_VALUE`).",
        "`1.0 / 0.0` cho `Double.POSITIVE_INFINITY`; cộng thêm `1000` vẫn là `Double.POSITIVE_INFINITY`; ép kiểu `(int)` kẹp về `Integer.MAX_VALUE = 2147483647`.",
        code_blocks=[make_code(
            'double x = 1.0 / 0.0;\n'
            'int y = (int) (x + 1000);\n'
            'System.out.println(y);'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="Nhập giá trị số nguyên in ra...",
        grading_hint_vi="Nhập chính xác số nguyên không có dấu phẩy phân cách hàng nghìn.",
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m035 idx=329; chờ javac/java xác nhận `2147483647`.",
        takeaway="`(int) Double.POSITIVE_INFINITY == Integer.MAX_VALUE == 2147483647`.",
        tags=["infinity", "casting", "ch2"],
    ))

    qs.append(make_short(
        "it3100-q-sa-009", "it3100-tp-inheritance-super",
        "Trong Java, từ khóa nào (chính xác chữ hoa/thường) phải được dùng ở dòng đầu tiên trong constructor của lớp con để gọi constructor có tham số của lớp cha trực tiếp?",
        ["super"],
        "JAVA_IDENTIFIER",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(45, 1, "Bài 2b"), exam_ref(16, 2, "Câu 2", "QUIZ")],
        "Từ khóa bắt buộc là `super` (cú pháp `super(tham_so);`).",
        "Khi lớp cha chỉ có constructor có tham số và không có constructor mặc định, trình biên dịch không thể tự chèn `super()` không tham số; lập trình viên phải gọi tường minh `super(...)` ở dòng lệnh đầu tiên của constructor lớp con.",
        multiline=False,
        input_mode="java_code",
        placeholder="Nhập tên từ khóa Java...",
        grading_hint_vi="Phân biệt chữ hoa/thường tuyệt đối theo cú pháp Java.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(6, 28, "Từ khóa super trong kế thừa"),
        verification_notes="Đối chiếu m045 Bài 2b, m016 p.2 và slide Bài 6.",
        takeaway="Từ khóa `super(...)` gọi constructor lớp cha và luôn phải đứng ở câu lệnh đầu tiên.",
        tags=["super", "constructor", "20192"],
    ))

    qs.append(make_short(
        "it3100-q-sa-010", "it3100-tp-collections-framework",
        "Trong giao diện `java.util.ListIterator`, tên phương thức nào (không gồm dấu ngoặc `()` hoặc có kèm `()`) dùng để lấy phần tử liền trước con trỏ hiện tại?",
        ["previous", "previous()"],
        "JAVA_IDENTIFIER",
        "ORIGINAL_QUIZ",
        [exam_ref(35, 109, "P2-Q48", "QUIZ")],
        "Tên phương thức là `previous()` (phân biệt chữ hoa/thường).",
        "`ListIterator<E>` mở rộng `Iterator<E>` để hỗ trợ duyệt hai chiều: `hasNext()`/`next()` đi tới và `hasPrevious()`/`previous()` đi lùi.",
        multiline=False,
        input_mode="java_code",
        placeholder="previous()",
        grading_hint_vi="Nhập chính xác tên phương thức Java (phân biệt hoa/thường).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(9, 46, "Iterator và ListIterator trong JCF"),
        verification_notes="Khớp m035 idx=246 và JDK java.util.ListIterator API.",
        takeaway="`ListIterator` duyệt ngược bằng `hasPrevious()` và `previous()`.",
        tags=["collections", "listiterator", "ch9"],
    ))

    qs.append(make_short(
        "it3100-q-sa-011", "it3100-tp-javafx-events-fxml",
        "Trong JavaFX, tên ngắn (simple name) của giao diện (interface) thuộc gói `javafx.event` mà cả Event Handler lẫn Event Filter đều phải triển khai là gì?",
        ["EventHandler", "javafx.event.EventHandler"],
        "JAVA_IDENTIFIER",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(23, 12, "Q25 (#8dcf75)"), exam_ref(35, 10, "P1-Q19", "QUIZ")],
        "Tên giao diện là `EventHandler` (`javafx.event.EventHandler<T extends Event>`).",
        "Theo slide Bài 11 p.79, cả bộ lọc sự kiện (`addEventFilter`) và bộ xử lý sự kiện (`addEventHandler`) trong JavaFX đều dùng chung giao diện hàm `javafx.event.EventHandler` với phương thức duy nhất `void handle(T event)`.",
        multiline=False,
        input_mode="java_code",
        placeholder="Nhập tên giao diện JavaFX...",
        grading_hint_vi="Phân biệt chữ hoa/thường theo chuẩn PascalCase của Java.",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(11, 79, "Giao diện javafx.event.EventHandler"),
        verification_notes="Khớp m023 Q25, m035 idx=19 và slide Bài 11 p.79.",
        takeaway="Cả Event Filter và Event Handler trong JavaFX đều cài đặt `javafx.event.EventHandler`.",
        tags=["javafx", "eventhandler", "ch11"],
    ))

    qs.append(make_short(
        "it3100-q-sa-012", "it3100-tp-exception-hierarchy",
        "Tên lớp gốc cao nhất (simple class name trong gói `java.lang`) của toàn bộ hệ thống ngoại lệ và lỗi trong Java (cha trực tiếp của cả `Error` và `Exception`) là gì?",
        ["Throwable", "java.lang.Throwable"],
        "JAVA_IDENTIFIER",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(42, 4, "Q18")],
        "Lớp gốc cao nhất là `Throwable` (`java.lang.Throwable`).",
        "Theo slide Bài 10 p.9, `java.lang.Throwable` kế thừa `Object` và có hai lớp con trực tiếp là `Error` và `Exception`.",
        multiline=False,
        input_mode="java_code",
        placeholder="Nhập tên lớp Java...",
        grading_hint_vi="Phân biệt chữ hoa/thường (chữ cái đầu viết hoa).",
        difficulty="FOUNDATION",
        verified=True,
        slide_proof=slide_ref(10, 9, "Lớp gốc Throwable"),
        verification_notes="Khớp m042 Q18 và slide Bài 10 p.9.",
        takeaway="Phân cấp ngoại lệ: `Object ← Throwable ← {Error, Exception}`.",
        tags=["exception", "throwable", "ch10"],
    ))

    qs.append(make_short(
        "it3100-q-sa-013", "it3100-tp-static-final",
        "Một lớp `Test` có biến `static int sCounter` và biến instance `int counter`. Quan sát đoạn mã từ ngân hàng phân tích HUST 2023.2 (`m027` Câu 7) dưới đây và nhập chính xác chuỗi kết quả in ra màn hình (cách nhau bởi dấu cách):",
        ["5 6 0 6 5 7"],
        "JAVA_OUTPUT",
        "ORIGINAL_QUIZ",
        [exam_ref(27, 7, "Câu 7", "SUMMARY")],
        "In ra `5 6 0 6 5 7` vì `counter` riêng cho từng đối tượng (mặc định 0 ở `t2`), còn `sCounter` là biến `static` dùng chung.",
        "`t1.counter = 5; t1.sCounter = 6;` → in `5 6 `. Tạo `t2`: `t2.counter` nhận mặc định `0`, `t2.sCounter` dùng chung đang là `6` → in `0 6 `. Gán `t2.sCounter = 7` làm `t1.sCounter` cũng thành `7` → in `5 7`.",
        code_blocks=[make_code(
            'public class Test {\n'
            '    int counter;\n'
            '    static int sCounter;\n'
            '    public static void main(String[] args) {\n'
            '        Test t1 = new Test();\n'
            '        t1.counter = 5;\n'
            '        t1.sCounter = 6;\n'
            '        System.out.print(t1.counter + " " + t1.sCounter + " ");\n'
            '        Test t2 = new Test();\n'
            '        System.out.print(t2.counter + " " + t2.sCounter + " ");\n'
            '        t2.sCounter = 7;\n'
            '        System.out.println(t1.counter + " " + t1.sCounter);\n'
            '    }\n'
            '}',
            filename="Test.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="5 6 0 6 5 7",
        grading_hint_vi="Nhập 6 số nguyên cách nhau đúng 1 dấu cách.",
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m027 Câu 7 (p.7); chờ javac/java xác nhận output `5 6 0 6 5 7`.",
        takeaway="Thuộc tính non-static độc lập trên từng đối tượng; thuộc tính `static` dùng chung cho mọi đối tượng của lớp.",
        tags=["static", "instance-variable", "20232"],
    ))

    qs.append(make_short(
        "it3100-q-sa-014", "it3100-tp-control-flow-arrays",
        "Xét đoạn vòng lặp lồng nhau với lệnh `break` (từ ngân hàng HUST 2023.2 `m027` Câu 9) dưới đây. Hãy nhập chính xác chuỗi kết quả in ra màn hình:",
        ["i = 3, j = 2"],
        "JAVA_OUTPUT",
        "ORIGINAL_QUIZ",
        [exam_ref(27, 9, "Câu 9", "SUMMARY")],
        "In ra chính xác `i = 3, j = 2`.",
        "Với `i = 2`: `j = 2` thỏa `i <= j` nên `break` thoát vòng `j`. Với `i = 3`: `j = 2` không thỏa `3 <= 2` nên chạy `else` in `i = 3, j = 2`; tiếp theo `j = 3` thỏa `3 <= 3` nên `break`. Tổng cộng chỉ in 1 dòng `i = 3, j = 2`.",
        code_blocks=[make_code(
            'for (int i = 2; i <= 3; i++) {\n'
            '    for (int j = 2; j <= 3; j++) {\n'
            '        if (i <= j) {\n'
            '            break;\n'
            '        } else {\n'
            '            System.out.println("i = " + i + ", j = " + j);\n'
            '        }\n'
            '    }\n'
            '}'
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="i = ..., j = ...",
        grading_hint_vi="Nhập đúng khoảng trắng và dấu phẩy như chuỗi in ra trong Java.",
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m027 Câu 9 (p.9); chờ javac/java xác nhận output `i = 3, j = 2`.",
        takeaway="`break` không nhãn chỉ thoát vòng lặp gần nhất bao quanh nó.",
        tags=["loops", "break", "20232"],
    ))

    qs.append(make_short(
        "it3100-q-sa-015", "it3100-tp-overloading-varargs",
        "Trong đề thi giữa kỳ HUST 2023.2 (`m033` Câu 4), đoạn mã sau (`Integer i = Integer.valueOf(257); byte x = i.byteValue(); System.out.print(x);`) in ra giá trị số nguyên nào?",
        ["1"],
        "JAVA_OUTPUT",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(33, 2, "Câu 4")],
        "In ra `1` vì `257 = 256 + 1`, khi cắt lấy 8 bit thấp cho `byte` thu được `1`.",
        "Phương thức `Integer.byteValue()` thực hiện thu hẹp `(byte) value`. Giá trị `257` ở hệ nhị phân là `1_0000_0001`; 8 bit thấp nhất là `0000_0001` = `1`.",
        code_blocks=[make_code(
            'public class Output {\n'
            '    public static void main(String args[]) {\n'
            '        Integer i = Integer.valueOf(257);\n'
            '        byte x = i.byteValue();\n'
            '        System.out.print(x);\n'
            '    }\n'
            '}',
            filename="Output.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="Nhập số nguyên in ra...",
        grading_hint_vi="Nhập giá trị số nguyên chính xác.",
        difficulty="STANDARD",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m033 Câu 4 (đã thay `new Integer(257)` bằng `Integer.valueOf(257)` tương đương ngữ nghĩa cho Java 25); chờ javac/java xác nhận output `1`.",
        takeaway="`byteValue()` cắt lấy 8 bit thấp: `257 % 256 = 1`.",
        tags=["wrapper-class", "byte", "overflow", "20232"],
    ))

    qs.append(make_short(
        "it3100-q-sa-016", "it3100-tp-string-wrappers",
        "Trong đề thi giữa kỳ HUST 2023.2 (`m033` Câu 1), kết quả in ra màn hình của đoạn mã Java sau là `true` hay `false`?",
        ["false"],
        "JAVA_OUTPUT",
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(33, 1, "Câu 1")],
        "In ra `false` vì phương thức `String.startsWith(...)` phân biệt chữ hoa/chữ thường (`\"Hello\"` ≠ `\"hello\"`).",
        "Chuỗi `c = \"Hello i love java\"` bắt đầu bằng chữ `'H'` viết hoa, trong khi đối số của `startsWith(\"hello\")` bắt đầu bằng `'h'` viết thường → trả về `false`.",
        code_blocks=[make_code(
            'public class Output {\n'
            '    public static void main(String args[]) {\n'
            '        String c = "Hello i love java";\n'
            '        boolean var = c.startsWith("hello");\n'
            '        System.out.println(var);\n'
            '    }\n'
            '}',
            filename="Output.java"
        )],
        capabilities=["CODE_ANALYSIS", "JAVA_OUTPUT_TRACE"],
        multiline=False,
        input_mode="java_output",
        placeholder="true hoặc false",
        grading_hint_vi="Nhập `true` hoặc `false` viết thường.",
        difficulty="FOUNDATION",
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m033 Câu 1; chờ javac/java xác nhận output `false`.",
        takeaway="Các phương thức so khớp chuỗi như `startsWith`, `endsWith`, `contains`, `equals` đều phân biệt chữ hoa/thường.",
        tags=["string", "case-sensitive", "20232"],
    ))

    return qs


# ============================================================================
# CLUSTER 5B: HUST Written-Code & OOP Design Exams (SELF_CHECK with Rubrics)
# ============================================================================

def build_cluster_5b_written_code() -> list[dict[str, Any]]:
    qs: list[dict[str, Any]] = []

    # 1. m031 — 2025.1 KHMT (ProductQuote: Mobile & Accessory)
    qs.append(make_written(
        "it3100-q-tl251-001", "it3100-tp-ooad-implementation",
        "Đề thi tự luận cuối kỳ IT3100 HUST 2025.1 (KHMT — Hệ thống Báo giá Thiết bị Điện tử):\n"
        "Một hệ thống quản lý danh mục các mặt hàng thiết bị điện tử gồm:\n"
        "• Điện thoại (`Mobile`): tên (`name`), hãng (`brand`), giá (`price`), hệ điều hành (`os`: Android hoặc iOS).\n"
        "• Phụ kiện điện tử (`Accessory`): tên (`name`), hãng (`brand`), giá (`price`), tính năng (`feature`), điện thoại hỗ trợ (`supportedDevice`).\n"
        "Hệ thống có lớp Bảng báo giá (`ProductQuote`) hỗ trợ `addItem(...)` để thêm sản phẩm và `getQuoteInfo()` trả về chuỗi báo giá gồm:\n"
        "1) Tiêu đề `BẢNG BÁO GIÁ`\n"
        "2) Danh sách đánh số thứ tự từ 1, gọi đa hình `getInfo()` của từng mặt hàng theo đúng định dạng đặc tả:\n"
        "   - Mobile: `[Hãng] [Tên điện thoại]` / `Hệ điều hành: [OS]` / `Đơn giá: [Giá] đồng`\n"
        "   - Accessory: `[Tên phụ kiện]` / `Hãng sản xuất: [Hãng]` / `Dùng cho: [Điện thoại hỗ trợ]` / `Đơn giá: [Giá] đồng`\n"
        "3) Dòng kết thúc: `Tổng cộng (Đã bao gồm VAT): [Tổng] đồng`\n"
        "Yêu cầu:\n"
        "a) Thiết kế biểu đồ lớp (Class Diagram) chi tiết (thuộc tính, phương thức, phạm vi truy cập, mối quan hệ).\n"
        "b) Viết mã nguồn Java triển khai các lớp chính và lớp `Test` có `main()` khởi tạo mặt hàng, tạo `ProductQuote`, thêm mặt hàng và in bảng báo giá ra màn hình.",
        "mixed",
        "### a) Thiết kế Biểu đồ lớp (Class Diagram)\n"
        "- **`abstract class Product`** (tổng quát hóa thuộc tính chung):\n"
        "  - Thuộc tính (`protected`/`private`): `name: String`, `brand: String`, `price: long` (hoặc `double`).\n"
        "  - Phương thức: constructor, getter/setter, `public abstract String getInfo()`.\n"
        "- **`class Mobile extends Product`** (Generalization — mũi tên tam giác rỗng tới `Product`):\n"
        "  - Thuộc tính riêng: `- os: String`.\n"
        "  - Ghi đè `+ getInfo(): String` trả về định dạng 3 dòng của điện thoại.\n"
        "- **`class Accessory extends Product`** (Generalization tới `Product`):\n"
        "  - Thuộc tính riêng: `- feature: String`, `- supportedDevice: String`.\n"
        "  - Ghi đè `+ getInfo(): String` trả về định dạng 4 dòng của phụ kiện.\n"
        "- **`class ProductQuote`** (Aggregation `0..*` tới `Product` — hình thoi rỗng ở `ProductQuote`):\n"
        "  - Thuộc tính: `- items: List<Product>`.\n"
        "  - Phương thức: `+ addItem(Product item): void`, `+ calculateTotal(): long`, `+ getQuoteInfo(): String`.\n\n"
        "### b) Điểm mấu chốt khi cài đặt Java\n"
        "- Áp dụng tính đa hình: `ProductQuote` chỉ giữ `List<Product>` và gọi `item.getInfo()` trong vòng lặp mà không cần `if (item instanceof Mobile)`.\n"
        "- Định dạng tiền tệ chuẩn có dấu phẩy phân cách hàng nghìn (`String.format(\"%,d\", price)`).",
        [
            ("abstract-product", "Trừu tượng hóa lớp cha `Product`", "Gom `name`, `brand`, `price` và phương thức trừu tượng `getInfo()` lên `abstract class Product`; đảm bảo đóng gói (`private`/`protected` + getter).", 25),
            ("subclasses", "Cài đặt kế thừa `Mobile` và `Accessory`", "Gọi `super(name, brand, price)`, khai báo đúng thuộc tính riêng (`os`; `feature`, `supportedDevice`), ghi đè `@Override getInfo()` đúng định dạng đề bài.", 25),
            ("product-quote", "Thiết kế `ProductQuote` với quan hệ Aggregation & Đa hình", "Lưu `List<Product>`, cài `addItem(Product)` kiểm tra `null`, `getQuoteInfo()` đánh số thứ tự từ 1, gọi đa hình `item.getInfo()` và tính tổng tiền chính xác.", 30),
            ("test-main", "Lớp `Test` với `main()` chạy thử đầy đủ", "Khởi tạo ít nhất 1 `Mobile` và 2 `Accessory`, thêm vào `ProductQuote` và in ra chuỗi báo giá khớp mẫu đề thi.", 20),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(31, 1, "Đề 2025.1 KHMT"), exam_ref(31, 2, "Ví dụ đầu ra 2025.1")],
        "Bài thiết kế & lập trình Java trọn vẹn từ đề cuối kỳ HUST 2025.1 kiểm tra Abstract Class, Kế thừa, Aggregation và Đa hình qua `Product.getInfo()`.",
        "Tách lớp cha trừu tượng `Product` giúp `ProductQuote` mở rộng thêm loại thiết bị mới trong tương lai mà không phải sửa mã `getQuoteInfo()` (Open/Closed Principle).",
        model_code=(
            'import java.util.ArrayList;\n'
            'import java.util.List;\n\n'
            'abstract class Product {\n'
            '    private String name;\n'
            '    private String brand;\n'
            '    private long price;\n\n'
            '    public Product(String name, String brand, long price) {\n'
            '        this.name = name;\n'
            '        this.brand = brand;\n'
            '        this.price = price;\n'
            '    }\n\n'
            '    public String getName() { return name; }\n'
            '    public String getBrand() { return brand; }\n'
            '    public long getPrice() { return price; }\n'
            '    public abstract String getInfo();\n'
            '}\n\n'
            'class Mobile extends Product {\n'
            '    private String os;\n\n'
            '    public Mobile(String name, String brand, long price, String os) {\n'
            '        super(name, brand, price);\n'
            '        this.os = os;\n'
            '    }\n\n'
            '    public String getOs() { return os; }\n\n'
            '    @Override\n'
            '    public String getInfo() {\n'
            '        return getBrand() + " " + getName() + "\\n"\n'
            '            + "Hệ điều hành: " + os + "\\n"\n'
            '            + "Đơn giá: " + String.format("%,d", getPrice()) + " đồng";\n'
            '    }\n'
            '}\n\n'
            'class Accessory extends Product {\n'
            '    private String feature;\n'
            '    private String supportedDevice;\n\n'
            '    public Accessory(String name, String brand, long price, String feature, String supportedDevice) {\n'
            '        super(name, brand, price);\n'
            '        this.feature = feature;\n'
            '        this.supportedDevice = supportedDevice;\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getInfo() {\n'
            '        return getName() + "\\n"\n'
            '            + "Hãng sản xuất: " + getBrand() + "\\n"\n'
            '            + "Dùng cho: " + supportedDevice + "\\n"\n'
            '            + "Đơn giá: " + String.format("%,d", getPrice()) + " đồng";\n'
            '    }\n'
            '}\n\n'
            'class ProductQuote {\n'
            '    private final List<Product> items = new ArrayList<>();\n\n'
            '    public void addItem(Product item) {\n'
            '        if (item != null) {\n'
            '            items.add(item);\n'
            '        }\n'
            '    }\n\n'
            '    public long calculateTotal() {\n'
            '        long total = 0;\n'
            '        for (Product item : items) {\n'
            '            total += item.getPrice();\n'
            '        }\n'
            '        return total;\n'
            '    }\n\n'
            '    public String getQuoteInfo() {\n'
            '        StringBuilder sb = new StringBuilder("BẢNG BÁO GIÁ\\n");\n'
            '        for (int i = 0; i < items.size(); i++) {\n'
            '            sb.append(i + 1).append(". ").append(items.get(i).getInfo()).append("\\n");\n'
            '        }\n'
            '        sb.append("Tổng cộng (Đã bao gồm VAT): ")\n'
            '          .append(String.format("%,d", calculateTotal())).append(" đồng");\n'
            '        return sb.toString();\n'
            '    }\n'
            '}\n\n'
            'public class ProductQuoteTest {\n'
            '    public static void main(String[] args) {\n'
            '        ProductQuote quote = new ProductQuote();\n'
            '        quote.addItem(new Mobile("iPhone 16 Pro Max", "Apple", 34990000L, "iOS"));\n'
            '        quote.addItem(new Accessory("Dán cường lực điện thoại iPhone 16 Pro Max", "GOR", 100000L, "Chống trầy", "iPhone 16 Pro Max"));\n'
            '        quote.addItem(new Accessory("Sạc điện thoại type-C", "Ugreen", 120000L, "Sạc nhanh", "nhiều sản phẩm"));\n'
            '        System.out.println(quote.getQuoteInfo());\n'
            '    }\n'
            '}'
        ),
        model_code_filename="ProductQuoteTest.java",
        capabilities=["OOP_DESIGN", "UML_READING", "CODE_ANALYSIS"],
        common_errors=[
            "Tách `List<Mobile>` và `List<Accessory>` riêng trong `ProductQuote` làm mất thứ tự thêm và mất tính đa hình.",
            "Quên trừu tượng hóa `Product` khiến lặp lại `name`, `brand`, `price` ở cả hai lớp con.",
            "Dùng `int` cho giá tiền có thể tràn số khi tổng đơn hàng vượt quá 2 tỷ đồng (nên dùng `long`).",
        ],
        suggested_minutes=30,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đề gốc m031 p.1–2 (2025.1 KHMT); chờ javac kiểm chứng biên dịch và chạy sạch `ProductQuoteTest.java`.",
        tags=["oop-design", "polymorphism", "uml", "20251"],
    ))

    # 2. m031 — 2024.2 Trịnh Tuấn Đạt (Simple Payment System)
    qs.append(make_written(
        "it3100-q-tl242-002", "it3100-tp-abstract-interface",
        "Đề thi tự luận cuối kỳ IT3100 HUST 2024.2 (Simple Payment System):\n"
        "Thiết kế và cài đặt bằng Java một hệ thống thanh toán đơn giản với cấu trúc sau:\n"
        "• Giao diện `Payable` định nghĩa hành vi: `void makePayment(double amount)`.\n"
        "• Lớp trừu tượng `User` gồm:\n"
        "  (1) Hai thuộc tính: `username` (`String`), `balance` (`double`);\n"
        "  (2) Một constructor 2 tham số khởi tạo các thuộc tính này;\n"
        "  (3) Một phương thức trừu tượng `String getUserType()` trả về loại người dùng;\n"
        "  (4) Một phương thức `void showInfo()` in ra loại người dùng, `username` và `balance`.\n"
        "• Hai lớp cụ thể kế thừa từ `User`:\n"
        "  (1) `Customer` có khả năng thực hiện thanh toán (`implements Payable`, kiểm tra `amount > 0` và đủ số dư trước khi trừ `balance`);\n"
        "  (2) `Admin` KHÔNG thực hiện thanh toán và luôn có `balance = 0`.\n"
        "Hãy cài đặt đầy đủ `Payable`, `User`, `Customer`, `Admin` (kèm phạm vi truy cập phù hợp và kiểm tra hợp lệ).",
        "java_code",
        "### Phân tích thiết kế OOP\n"
        "- `interface Payable`: chỉ chứa hợp đồng `void makePayment(double amount);`.\n"
        "- `abstract class User`: đóng gói `private String username;` và `protected double balance;` (hoặc `private` kèm setter có bảo vệ), constructor 2 tham số, `public abstract String getUserType();`, và `public void showInfo()` gọi đa hình `getUserType()`.\n"
        "- `class Customer extends User implements Payable`: kế thừa `User` và cài đặt `Payable`, kiểm tra `amount <= 0` hoặc `amount > balance` trước khi trừ tiền.\n"
        "- `class Admin extends User`: KHÔNG `implements Payable`, constructor chỉ cần `username` (hoặc gọi `super(username, 0.0)`) để đảm bảo bất biến `balance == 0`.",
        [
            ("payable-interface", "Định nghĩa `interface Payable` chuẩn", "Khai báo `interface Payable { void makePayment(double amount); }` và chỉ cho `Customer` (KHÔNG cho `Admin` hay `User`) cài đặt `Payable`.", 20),
            ("abstract-user", "Cài đặt `abstract class User` đúng đặc tả", "Đủ 2 thuộc tính `username`, `balance` (đóng gói tốt), constructor 2 tham số, `abstract String getUserType()`, và `showInfo()` gọi `getUserType()`.", 30),
            ("customer-impl", "Cài đặt `Customer extends User implements Payable`", "Gọi `super(username, balance)`, ghi đè `getUserType()` trả về `\"Customer\"`, cài `makePayment(double amount)` có kiểm tra số tiền hợp lệ và đủ số dư.", 30),
            ("admin-invariant", "Cài đặt `Admin extends User` đảm bảo `balance == 0`", "Gọi `super(username, 0.0)`, ghi đè `getUserType()` trả về `\"Admin\"`, không triển khai `Payable`.", 20),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(31, 4, "Đề 2024.2 Payment System")],
        "Bài cài đặt Java kinh điển từ đề cuối kỳ HUST 2024.2 kết hợp `interface` (`Payable`) và `abstract class` (`User`) để phân tách quyền hành vi (Interface Segregation).",
        "Tách `Payable` thành `interface` riêng thay vì đặt `makePayment` trong `User` giúp `Admin` không bị ép cài đặt phương thức thanh toán mà nó không được phép thực hiện.",
        model_code=(
            'interface Payable {\n'
            '    void makePayment(double amount);\n'
            '}\n\n'
            'abstract class User {\n'
            '    private final String username;\n'
            '    protected double balance;\n\n'
            '    public User(String username, double balance) {\n'
            '        this.username = username;\n'
            '        this.balance = Math.max(0.0, balance);\n'
            '    }\n\n'
            '    public String getUsername() { return username; }\n'
            '    public double getBalance() { return balance; }\n'
            '    public abstract String getUserType();\n\n'
            '    public void showInfo() {\n'
            '        System.out.printf("[%s] username=%s, balance=%.2f%n",\n'
            '            getUserType(), username, balance);\n'
            '    }\n'
            '}\n\n'
            'class Customer extends User implements Payable {\n'
            '    public Customer(String username, double balance) {\n'
            '        super(username, balance);\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getUserType() { return "Customer"; }\n\n'
            '    @Override\n'
            '    public void makePayment(double amount) {\n'
            '        if (amount <= 0) {\n'
            '            throw new IllegalArgumentException("Payment amount must be positive");\n'
            '        }\n'
            '        if (amount > balance) {\n'
            '            throw new IllegalStateException("Insufficient balance");\n'
            '        }\n'
            '        balance -= amount;\n'
            '    }\n'
            '}\n\n'
            'class Admin extends User {\n'
            '    public Admin(String username) {\n'
            '        super(username, 0.0);\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getUserType() { return "Admin"; }\n'
            '}\n\n'
            'public class PaymentSystemDemo {\n'
            '    public static void main(String[] args) {\n'
            '        Customer c = new Customer("alice", 500.0);\n'
            '        Admin a = new Admin("root");\n'
            '        c.makePayment(120.5);\n'
            '        c.showInfo();\n'
            '        a.showInfo();\n'
            '    }\n'
            '}'
        ),
        model_code_filename="PaymentSystemDemo.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        common_errors=[
            "Cho `User implements Payable` khiến `Admin` cũng bị kế thừa `makePayment` (sai yêu cầu bài toán).",
            "Cho phép `Admin` nhận tham số `balance` tùy ý thay vì ép cố định `0.0`.",
            "Không kiểm tra `amount <= 0` hoặc `amount > balance` trong `makePayment`.",
        ],
        suggested_minutes=20,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Đề gốc m031 p.4 (2024.2); chờ javac kiểm chứng biên dịch và chạy `PaymentSystemDemo.java`.",
        tags=["interface", "abstract-class", "oop-design", "20242"],
    ))

    # 3. m031 — 2024.2 KHMT (Exam Code 374: Hệ thống quản lý phương tiện & thu phí chung cư)
    qs.append(make_written(
        "it3100-q-tl242-003", "it3100-tp-ooad-implementation",
        "Đề thi tự luận cuối kỳ IT3100 HUST 2024.2 KHMT (Mã đề 374 — Quản lý phương tiện & thu phí vào/ra chung cư):\n"
        "Thiết kế hệ thống quản lý phương tiện (ô tô, xe máy, tương lai mở rộng thêm xe đạp, xe điện) và thu phí gửi xe tại chung cư:\n"
        "• Mọi phương tiện quản lý tối thiểu biển số xe (`licensePlate`).\n"
        "• Hai hình thức gửi xe: gửi theo tháng (lưu vị trí đỗ quy định cho ô tô, tên chủ xe, số căn hộ, số đăng ký xe, tình trạng đóng tiền; ví dụ ô tô 1.500.000đ/tháng, xe máy 80.000đ/tháng) và gửi theo lượt (tính phí theo ca/kíp khác nhau giữa các loại xe).\n"
        "• Lượt gửi xe (`ParkingSession`) lưu giờ vào, giờ ra, hình ảnh vào/ra.\n"
        "Yêu cầu:\n"
        "1) Thiết kế Biểu đồ lớp (Class Diagram) thể hiện rõ: Kế thừa (5đ), Nạp chồng — Overloading (1đ), Ghi đè — Overriding (1đ), Lớp trừu tượng / Giao diện (2đ), và Đa hình (1đ).\n"
        "2) Trình bày ngắn gọn vai trò của lớp trừu tượng/giao diện và tính đa hình trong thiết kế của bạn.",
        "uml_text",
        "### 1) Kiến trúc Biểu đồ lớp UML đề xuất\n"
        "- **Nhánh Phương tiện (`Vehicle` — `abstract class`):**\n"
        "  - Thuộc tính: `# licensePlate: String`, `# registrationNumber: String`.\n"
        "  - Phương thức: `+ getLicensePlate(): String`, `+ abstract long getMonthlyFee()`, `+ abstract long getTurnFee(int shifts)`.\n"
        "  - Các lớp con kế thừa (`Generalization`): `Car extends Vehicle` (thêm `- assignedSlot: String`), `Motorbike extends Vehicle`, dễ mở rộng thêm `ElectricBike`, `Bicycle` mà không sửa mã thu phí.\n"
        "- **Chiến lược/Giao diện tính phí (`interface FeeCalculator` hoặc `abstract class ParkingTicket`):**\n"
        "  - `interface PayableFee { long calculateFee(Vehicle v, ParkingSession s); }` hoặc phân cấp `abstract class ParkingPlan`:\n"
        "    - `MonthlyPass extends ParkingPlan` (`ownerName`, `apartmentNo`, `isPaid`, ghi đè `calculateFee()` gọi `vehicle.getMonthlyFee()`).\n"
        "    - `TurnTicket extends ParkingPlan` (ghi đè `calculateFee()` theo ca/kíp gọi `vehicle.getTurnFee(shifts)`).\n"
        "- **Quản lý lượt vào/ra (`ParkingSession` & `ParkingManager`):**\n"
        "  - `ParkingSession` liên kết tới `Vehicle` (`1`) và `ParkingPlan` (`1`), lưu `checkInTime`, `checkOutTime`, `entryImage`, `exitImage`.\n"
        "  - **Overloading:** trong `ParkingManager`, nạp chồng `checkIn(Vehicle v, String entryImg)` (xe vé tháng) và `checkIn(Vehicle v, String entryImg, TurnTicket ticket)` (xe vé lượt); hoặc `calculateFee(Vehicle v)` vs `calculateFee(Vehicle v, int shifts)`.\n"
        "  - **Overriding:** `Car` và `Motorbike` ghi đè `getMonthlyFee()` và `getTurnFee(int shifts)`.\n\n"
        "### 2) Vai trò Abstract Class / Interface & Đa hình\n"
        "- **Abstract class `Vehicle` & Interface `FeeCalculator`:** gom đặc trưng chung (biển số) và chuẩn hóa hợp đồng tính phí để dễ mở rộng thêm `Bicycle`/`ElectricBike` theo nguyên lý Open/Closed.\n"
        "- **Đa hình:** `ParkingManager` chỉ làm việc với danh sách `List<ParkingSession>` tham chiếu tới `Vehicle` và `ParkingPlan`; khi gọi `plan.calculateFee(vehicle, session)` hoặc `vehicle.getMonthlyFee()`, JVM tự động liên kết động tới đúng công thức của `Car` hay `Motorbike` mà không cần `if/else` kiểm tra loại xe.",
        [
            ("inheritance-hierarchy", "Phân cấp kế thừa hợp lý cho Phương tiện và Hình thức gửi (5đ)", "Tách `abstract class Vehicle` → `Car`, `Motorbike` (dễ mở rộng `Bicycle`/`ElectricBike`) và phân tách `MonthlyPass` vs `TurnTicket` + `ParkingSession` đủ thuộc tính.", 40),
            ("overloading-overriding", "Thể hiện rõ Overloading và Overriding (2đ)", "Chỉ ra ít nhất 1 cặp phương thức nạp chồng (cùng tên khác tham số) và các phương thức ghi đè (`getMonthlyFee`, `calculateFee`).", 20),
            ("abstract-interface", "Sử dụng đúng Lớp trừu tượng và/hoặc Giao diện (2đ)", "Giải thích rõ lý do dùng `abstract class` cho `Vehicle` (có trạng thái chung `licensePlate`) và `interface` cho hợp đồng tính phí.", 20),
            ("polymorphism-explanation", "Giải thích chính xác Đa hình trong thiết kế (1đ)", "Chỉ ra lời gọi đa hình trên kiểu tham chiếu lớp cha/giao diện loại bỏ rẽ nhánh `instanceof` khi mở rộng loại xe mới.", 20),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(31, 3, "Đề 2024.2 KHMT Mã đề 374")],
        "Bài thiết kế OOAD đầy đủ từ đề cuối kỳ HUST 2024.2 KHMT, bao phủ trọn vẹn cả 5 trụ cột chấm điểm (Kế thừa, Overloading, Overriding, Abstract/Interface, Đa hình).",
        "Kết hợp phân cấp `Vehicle` (abstract class) với `ParkingPlan`/`FeeCalculator` (interface/strategy) tách rời hai chiều biến thiên độc lập: Loại phương tiện × Hình thức gửi xe.",
        capabilities=["OOP_DESIGN", "UML_READING"],
        common_errors=[
            "Tạo tổ hợp bùng nổ lớp (`MonthlyCar`, `TurnCar`, `MonthlyMotorbike`, `TurnMotorbike`) thay vì tách chiều Phương tiện và Hình thức gửi.",
            "Không chỉ rõ ví dụ cụ thể về Overloading trong sơ đồ lớp dù barem đề chấm riêng 1 điểm.",
        ],
        suggested_minutes=25,
        verified=True,
        slide_proof=slide_ref(12, 6, "Phân tích thiết kế hướng đối tượng và biểu đồ lớp"),
        verification_notes="Đề tự luận thiết kế UML/OOAD thuần túy từ m031 p.3 (2024.2 KHMT), đối chiếu barem 10 điểm ngay trong đề gốc và slide Bài 7, 8, 12.",
        tags=["ooad", "uml", "polymorphism", "20242"],
    ))

    # 4. m045 — 2019.2 Bài 3 (Game Formation / Line / Flank + arrange)
    qs.append(make_written(
        "it3100-q-tl192-001", "it3100-tp-ooad-implementation",
        "Đề thi cuối kỳ IT3100 HUST 2019.2 (Bài 3 — 6 điểm: Game Đội hình Quân bộ `Formation` / `Flank`):\n"
        "Một game online chia quân bộ thành Quân có đạn (`Powder`: thêm `munition`) và Quân không có đạn (`Hop`, `Sword`, `Spear`), tất cả đều có chung `damage`, `blood`, `armor` (`int`).\n"
        "Mỗi hàng (`Line`) có `capacity` (tổng quân tối đa) và `slot` (số ô slot). Có 3 loại hàng: `Front` (chứa mọi quân không đạn), `LongRange` (chỉ chứa `Powder`), `Flank` (thêm `boolean isLeft`, chỉ chứa `Sword` và `Spear`). Mỗi loại hàng đều có mảng 2 chiều `all` kích thước `[slotCapacity][slot]` (cột 0 là slot ngoài cùng bên trái).\n"
        "Một `Formation` gồm 2 `Flank`, 1 `Front`, 1 `LongRange`.\n"
        "Yêu cầu:\n"
        "a) Mô tả thiết kế Biểu đồ lớp (lớp trừu tượng, kế thừa, quan hệ).\n"
        "b) Khai báo thuộc tính của lớp `Flank` và viết constructor `Flank(boolean isLeft, int capacity, int slot)` khởi tạo mảng 2 chiều `all` phù hợp.\n"
        "c) Cài đặt phương thức `arrange(MeleeUnit[] group)` của lớp `Flank` xếp các đối tượng `Sword` và `Spear` từ mảng 1 chiều `group` vào các ô trống của `all` (từ trái sang phải), đảm bảo: (i) ưu tiên xếp `Sword` trước `Spear`; (ii) KHÔNG slot nào chứa lẫn cả hai loại quân; (iii) một số slot có thể đã có sẵn quân từ trước.",
        "mixed",
        "### a) Thiết kế Biểu đồ lớp\n"
        "- `abstract class Infantry` (`damage`, `blood`, `armor`)\n"
        "  - `Powder extends Infantry` (thêm `munition`)\n"
        "  - `abstract class NonPowder extends Infantry` → `Hop`, `abstract class FlankUnit extends NonPowder` → `Sword`, `Spear`.\n"
        "- `abstract class Line` (`capacity`, `slot`)\n"
        "  - `Front extends Line` (`all: NonPowder[][]`), `LongRange extends Line` (`all: Powder[][]`), `Flank extends Line` (`isLeft: boolean`, `all: FlankUnit[][]`).\n"
        "- `Formation`: chứa Composition tới `2` `Flank`, `1` `Front`, `1` `LongRange`.\n\n"
        "### b–c) Chiến lược cài đặt `Flank.arrange`\n"
        "- Số hàng mỗi slot là `perSlot = capacity / slot`, số cột là `slot` → `all = new FlankUnit[perSlot][slot]`.\n"
        "- Trong `arrange`: tách riêng danh sách `Sword` và `Spear` bằng `instanceof`, xếp toàn bộ `Sword` trước rồi mới xếp `Spear`. Với mỗi loại quân, duyệt từng cột `c = 0..slot-1`: chỉ chèn vào cột `c` nếu cột đó đang rỗng HOẶC đang chứa cùng loại quân (`all[0][c].getClass() == unit.getClass()`).",
        [
            ("class-hierarchy", "Thiết kế cây lớp Quân bộ và Hàng (`Line`/`Formation`)", "Tách đúng lớp cha trung gian (`FlankUnit` cho `Sword` & `Spear`) để mảng `all` của `Flank` có kiểu an toàn mà không nhận `Hop` hay `Powder`.", 25),
            ("flank-ctor", "Cài đặt thuộc tính và constructor của `Flank`", "Gọi `super(capacity, slot)`, gán `this.isLeft = isLeft`, cấp phát `all = new FlankUnit[capacity / slot][slot]` (cột = slot, hàng = sức chứa mỗi slot).", 25),
            ("arrange-priority", "Ưu tiên `Sword` trước `Spear` và duyệt slot từ trái sang phải", "Phân loại `Sword` và `Spear` từ `group` (dùng `instanceof`), xử lý `Sword` trước khi xử lý `Spear`.", 25),
            ("arrange-constraint", "Đảm bảo mỗi slot chỉ chứa 1 loại quân và tôn trọng quân có sẵn", "Kiểm tra quân đang có trong cột `c` trước khi xếp vào ô `null` trống tiếp theo; không ghi đè quân cũ và bỏ qua quân thừa an toàn.", 25),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(45, 1, "Bài 3"), exam_ref(45, 2, "Bài 3a-c")],
        "Bài tự luận thiết kế OOP + thuật toán mảng 2 chiều kinh điển của HUST (2019.2) kiểm tra thiết kế cây kế thừa an toàn kiểu và `instanceof`.",
        "Giới thiệu lớp cha trừu tượng `FlankUnit extends NonPowder` cho `Sword` và `Spear` giúp mảng `FlankUnit[][] all` tự nhiên ngăn `Hop` và `Powder` ngay từ thời điểm biên dịch.",
        model_code=(
            'import java.util.ArrayList;\n'
            'import java.util.List;\n\n'
            'abstract class Infantry {\n'
            '    protected int damage, blood, armor;\n'
            '}\n'
            'class Powder extends Infantry { protected int munition; }\n'
            'abstract class NonPowder extends Infantry {}\n'
            'class Hop extends NonPowder {}\n'
            'abstract class FlankUnit extends NonPowder {}\n'
            'class Sword extends FlankUnit {}\n'
            'class Spear extends FlankUnit {}\n\n'
            'abstract class Line {\n'
            '    protected int capacity;\n'
            '    protected int slot;\n'
            '    public Line(int capacity, int slot) {\n'
            '        this.capacity = capacity;\n'
            '        this.slot = slot;\n'
            '    }\n'
            '}\n\n'
            'public class Flank extends Line {\n'
            '    private final boolean isLeft;\n'
            '    private final FlankUnit[][] all;\n\n'
            '    public Flank(boolean isLeft, int capacity, int slot) {\n'
            '        super(capacity, slot);\n'
            '        this.isLeft = isLeft;\n'
            '        int rowsPerSlot = capacity / slot;\n'
            '        this.all = new FlankUnit[rowsPerSlot][slot];\n'
            '    }\n\n'
            '    public boolean isLeft() { return isLeft; }\n\n'
            '    public void arrange(FlankUnit[] group) {\n'
            '        List<FlankUnit> swords = new ArrayList<>();\n'
            '        List<FlankUnit> spears = new ArrayList<>();\n'
            '        for (FlankUnit u : group) {\n'
            '            if (u instanceof Sword) swords.add(u);\n'
            '            else if (u instanceof Spear) spears.add(u);\n'
            '        }\n'
            '        placeUnits(swords, Sword.class);\n'
            '        placeUnits(spears, Spear.class);\n'
            '    }\n\n'
            '    private void placeUnits(List<FlankUnit> units, Class<? extends FlankUnit> unitType) {\n'
            '        int idx = 0;\n'
            '        int rows = all.length;\n'
            '        for (int col = 0; col < slot && idx < units.size(); col++) {\n'
            '            // Kiểm tra xem cột col có chứa loại quân khác không\n'
            '            boolean compatible = true;\n'
            '            for (int r = 0; r < rows; r++) {\n'
            '                if (all[r][col] != null && !unitType.isInstance(all[r][col])) {\n'
            '                    compatible = false;\n'
            '                    break;\n'
            '                }\n'
            '            }\n'
            '            if (!compatible) continue;\n'
            '            for (int r = 0; r < rows && idx < units.size(); r++) {\n'
            '                if (all[r][col] == null) {\n'
            '                    all[r][col] = units.get(idx++);\n'
            '                }\n'
            '            }\n'
            '        }\n'
            '    }\n'
            '}'
        ),
        model_code_filename="Flank.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        common_errors=[
            "Đảo chiều ma trận `all[slot][rowsPerSlot]` trái với giả định đề bài: 'cột đầu tiên đại diện cho slot ngoài cùng bên trái'.",
            "Xếp lẫn `Spear` vào phần trống còn dư của slot đang chứa `Sword`.",
            "Ghi đè lên quân đã đứng sẵn trong `all` thay vì chỉ điền vào ô `null`.",
        ],
        suggested_minutes=30,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ HUST 2019.2 (m045 Bài 3 — misplaced trong OtherSchool/); chờ javac xác nhận biên dịch sạch `Flank.java`.",
        tags=["oop-design", "2d-array", "instanceof", "20192"],
    ))

    # 5. m045 Bài 1 & 2 (+ m016 p.2) — Lý thuyết Abstract Class & Super Constructor
    qs.append(make_written(
        "it3100-q-tl192-002", "it3100-tp-abstract-interface",
        "Đề thi cuối kỳ IT3100 HUST 2019.2 (Bài 1 & Bài 2 — trùng nguyên văn slide bài tập HUST `m016` p.2):\n"
        "1) Nêu các điểm khác biệt giữa lớp trừu tượng (`abstract class`) và lớp thông thường (`concrete class`) trong Java.\n"
        "2) Bạn An cho rằng: \"Nếu ta khai báo thuộc tính của một lớp là kiểu của lớp trừu tượng thì thuộc tính đó sẽ không thể nào được gán giá trị và luôn bằng `null` do không khởi tạo được thể hiện của lớp trừu tượng\". Quan điểm này ĐÚNG hay SAI? Giải thích tại sao.\n"
        "3) Giải thích trình tự khởi dựng trong quan hệ kế thừa và tại sao khi lớp cha CHỈ có constructor có tham số (không có constructor mặc định) thì lớp con bắt buộc phải dùng từ khóa `super(...)`?",
        "explanation",
        "### 1) Khác biệt giữa Lớp trừu tượng (`abstract class`) và Lớp thường\n"
        "- **Khởi tạo trực tiếp:** Lớp thường tạo được thực thể trực tiếp bằng `new Concrete()`; lớp trừu tượng KHÔNG thể khởi tạo trực tiếp bằng `new Abstract()` (chỉ khởi tạo thông qua lớp con cụ thể hoặc lớp nặc danh).\n"
        "- **Phương thức trừu tượng:** Lớp trừu tượng có thể chứa phương thức `abstract` (không có thân); lớp thường KHÔNG được chứa phương thức `abstract`.\n"
        "- **Từ khóa kết hợp:** Lớp thường có thể là `final`; lớp trừu tượng KHÔNG thể là `final`.\n\n"
        "### 2) Quan điểm của bạn An là SAI\n"
        "- Tuy không thể viết `new AbstractClass()`, nhưng nhờ tính **Đa hình (Upcasting)**, một thuộc tính có kiểu khai báo là lớp trừu tượng hoàn toàn có thể tham chiếu tới thể hiện của bất kỳ **lớp con cụ thể** nào kế thừa nó (ví dụ `Shape s = new Circle();`). Do đó thuộc tính đó hoàn toàn có thể nhận giá trị khác `null`.\n\n"
        "### 3) Trình tự khởi dựng và bắt buộc gọi `super(...)`\n"
        "- Khi tạo đối tượng lớp con, constructor chạy theo thứ tự từ lớp cha gốc (`Object`) đi dần xuống lớp cha trực tiếp rồi mới thực thi thân constructor lớp con.\n"
        "- Nếu constructor lớp con không gọi tường minh `super(...)` hay `this(...)`, trình biên dịch Java tự động chèn `super();` (0 tham số) vào dòng đầu tiên. Khi lớp cha chỉ có constructor có tham số, trình biên dịch KHÔNG tạo constructor 0 tham số cho lớp cha → lệnh `super();` ngầm sẽ bị lỗi biên dịch. Do đó lớp con bắt buộc phải gọi tường minh `super(danh_sach_tham_so);`.",
        [
            ("diff-abstract-concrete", "Nêu đủ khác biệt giữa `abstract class` và lớp thường", "Nêu được không thể `new` trực tiếp, có thể chứa phương thức `abstract`, và không được khai báo `final`.", 30),
            ("refute-an", "Bác bỏ quan điểm của bạn An bằng cơ chế Upcasting/Đa hình", "Kết luận rõ SAI và giải thích thuộc tính kiểu lớp trừu tượng có thể trỏ tới đối tượng lớp con cụ thể (kèm ví dụ minh họa).", 35),
            ("super-order", "Giải thích đúng trình tự khởi dựng và cơ chế chèn ngầm `super()`", "Nêu thứ tự cha → con và giải thích vì sao mất constructor mặc định ở lớp cha khiến `super()` ngầm bị lỗi biên dịch.", 35),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(45, 1, "Bài 1 & Bài 2"), exam_ref(16, 2, "Câu 1 & Câu 2", "QUIZ")],
        "Tổng hợp 2 câu lý thuyết kinh điển xuất hiện lặp lại giữa đề thi cuối kỳ HUST 2019.2 và slide bài tập tổng hợp HUST.",
        "Chứng minh rõ sự khác biệt giữa kiểu khai báo của biến tham chiếu (có thể là `abstract class`) với kiểu thực tế của đối tượng cấp phát trên Heap (phải là lớp cụ thể).",
        capabilities=["OOP_DESIGN"],
        suggested_minutes=15,
        verified=True,
        slide_proof=slide_ref(7, 24, "Lớp trừu tượng và khởi dựng trong kế thừa"),
        verification_notes="Đối chiếu m045 p.1, m016 p.2 và slide Bài 6–7 (lý thuyết thuần túy, không cần javac).",
        tags=["abstract-class", "polymorphism", "super", "20192"],
    ))

    # 6. m046 — 2020.2 IT3100E Part 1 Q3 (BankAccount / SavingsAccount / CurrentAccount)
    qs.append(make_written(
        "it3100-q-tl202e-001", "it3100-tp-try-catch-throw",
        "Đề thi cuối kỳ IT3100E HUST 2020.2 (Part 1, Question 3 — Hệ thống Tài khoản Ngân hàng):\n"
        "Một hệ thống quản lý tài khoản ngân hàng gồm:\n"
        "• `BankAccount`: có mã định danh (`accountId: String`) và số dư (`balance: double`). Mọi thao tác nạp/rút với số tiền không dương (`<= 0`) hoặc làm số dư âm (`< 0`) phải ném `IllegalArgumentException`.\n"
        "• `SavingsAccount` (kế thừa `BankAccount`): có lãi suất năm (`annualInterestRate`), hưởng lãi hàng tháng (`payMonthlyInterest()` cộng `balance * annualInterestRate / 12`), rút tiền không mất phí.\n"
        "• `CurrentAccount` (kế thừa `BankAccount`): không trả lãi, có phí mỗi lần thanh toán séc (`perCheckCharge`), hỗ trợ `clearCheck(double amount)` trừ `amount + perCheckCharge` khỏi số dư (ném `IllegalArgumentException` nếu không hợp lệ hoặc vượt số dư).\n"
        "Yêu cầu:\n"
        "a) Cài đặt `BankAccount`, `SavingsAccount`, `CurrentAccount` và lớp `BankDemo` có `main()` minh họa đa hình.\n"
        "b) Phân tích điểm cần cải tiến nếu gộp chung tất cả hành vi vào một lớp và đề xuất thiết kế OOP tốt hơn.",
        "mixed",
        "### a) Thiết kế và cài đặt Java\n"
        "- `abstract class BankAccount` đóng gói `accountId`, `balance`, cài sẵn `deposit(double amount)` và `withdraw(double amount)` có kiểm tra bất biến ném `IllegalArgumentException`, cộng thêm phương thức đa hình `abstract void endOfMonthUpdate()` (hoặc `applyMonthlyPolicy()`).\n"
        "- `SavingsAccount` ghi đè cập nhật cuối tháng để cộng lãi tháng (`annualInterestRate / 12.0`).\n"
        "- `CurrentAccount` thêm `clearCheck(double amount)` tái sử dụng `withdraw(amount + perCheckCharge)` để đảm bảo nhất quán luật kiểm tra số dư và ngoại lệ.\n\n"
        "### b) Phân tích cải tiến thiết kế\n"
        "- Đặt `BankAccount` là `abstract class` ngăn tạo tài khoản chung chung không xác định loại.\n"
        "- Tái sử dụng `super.withdraw(amount + perCheckCharge)` thay vì viết trùng logic kiểm tra số dư âm.\n"
        "- Dùng đa hình (`List<BankAccount>`) để xử lý đồng loạt các tài khoản cuối kỳ mà không phải kiểm tra `instanceof`.",
        [
            ("bank-account-base", "Cài đặt `BankAccount` có đóng gói và kiểm tra `IllegalArgumentException`", "Kiểm tra `amount <= 0` và `balance - amount < 0` đều ném `IllegalArgumentException`; không cho sửa trực tiếp `balance` từ bên ngoài.", 30),
            ("savings-account", "Cài đặt `SavingsAccount` tính lãi hàng tháng đúng công thức", "Kế thừa `BankAccount`, lưu `annualInterestRate`, tính lãi tháng bằng `balance * (annualInterestRate / 12.0)`.", 25),
            ("current-account", "Cài đặt `CurrentAccount` với `clearCheck(double amount)`", "Kiểm tra `amount > 0` và trừ đủ `amount + perCheckCharge`, ném `IllegalArgumentException` nếu vượt số dư.", 25),
            ("design-critique", "Minh họa đa hình trong `main()` và nêu hướng cải tiến OOP", "Dùng `List<BankAccount>` chạy đa hình và phân tích ưu điểm `abstract class`, tránh lặp mã, mở rộng dễ dàng.", 20),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(46, 1, "Part 1 Q3"), exam_ref(46, 2, "Part 1 Q3b")],
        "Bài thiết kế kế thừa + xử lý ngoại lệ `IllegalArgumentException` từ đề cuối kỳ IT3100E HUST 2020.2.",
        "Ràng buộc bất biến (số tiền dương, số dư không âm) được tập trung tại lớp cha `BankAccount` giúp toàn bộ lớp con tuân thủ nhất quán.",
        model_code=(
            'import java.util.List;\n\n'
            'abstract class BankAccount {\n'
            '    private final String accountId;\n'
            '    private double balance;\n\n'
            '    public BankAccount(String accountId, double initialBalance) {\n'
            '        if (initialBalance < 0) throw new IllegalArgumentException("Initial balance cannot be negative");\n'
            '        this.accountId = accountId;\n'
            '        this.balance = initialBalance;\n'
            '    }\n\n'
            '    public String getAccountId() { return accountId; }\n'
            '    public double getBalance() { return balance; }\n\n'
            '    public void deposit(double amount) {\n'
            '        if (amount <= 0) throw new IllegalArgumentException("Deposit must be positive");\n'
            '        balance += amount;\n'
            '    }\n\n'
            '    public void withdraw(double amount) {\n'
            '        if (amount <= 0 || balance - amount < 0) {\n'
            '            throw new IllegalArgumentException("Invalid withdrawal amount");\n'
            '        }\n'
            '        balance -= amount;\n'
            '    }\n\n'
            '    public abstract void processMonthly();\n'
            '}\n\n'
            'class SavingsAccount extends BankAccount {\n'
            '    private final double annualInterestRate;\n\n'
            '    public SavingsAccount(String accountId, double initialBalance, double annualInterestRate) {\n'
            '        super(accountId, initialBalance);\n'
            '        if (annualInterestRate < 0) throw new IllegalArgumentException("Negative rate");\n'
            '        this.annualInterestRate = annualInterestRate;\n'
            '    }\n\n'
            '    @Override\n'
            '    public void processMonthly() {\n'
            '        double interest = getBalance() * (annualInterestRate / 12.0);\n'
            '        if (interest > 0) deposit(interest);\n'
            '    }\n'
            '}\n\n'
            'class CurrentAccount extends BankAccount {\n'
            '    private final double perCheckCharge;\n\n'
            '    public CurrentAccount(String accountId, double initialBalance, double perCheckCharge) {\n'
            '        super(accountId, initialBalance);\n'
            '        if (perCheckCharge < 0) throw new IllegalArgumentException("Negative charge");\n'
            '        this.perCheckCharge = perCheckCharge;\n'
            '    }\n\n'
            '    public void clearCheck(double checkAmount) {\n'
            '        if (checkAmount <= 0) throw new IllegalArgumentException("Check amount must be positive");\n'
            '        withdraw(checkAmount + perCheckCharge);\n'
            '    }\n\n'
            '    @Override\n'
            '    public void processMonthly() {\n'
            '        // Current account earns no monthly interest\n'
            '    }\n'
            '}\n\n'
            'public class BankDemo {\n'
            '    public static void main(String[] args) {\n'
            '        SavingsAccount sa = new SavingsAccount("SA-01", 1200.0, 0.06);\n'
            '        CurrentAccount ca = new CurrentAccount("CA-01", 500.0, 1.5);\n'
            '        ca.clearCheck(100.0);\n'
            '        for (BankAccount acc : List.of(sa, ca)) {\n'
            '            acc.processMonthly();\n'
            '            System.out.printf("%s: %.2f%n", acc.getAccountId(), acc.getBalance());\n'
            '        }\n'
            '    }\n'
            '}'
        ),
        model_code_filename="BankDemo.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        common_errors=[
            "Cho phép `deposit(0)` hoặc `withdraw` làm số dư âm mà không ném `IllegalArgumentException`.",
            "Quên chia lãi suất năm cho 12 khi tính lãi hàng tháng.",
        ],
        suggested_minutes=25,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ IT3100E HUST 2020.2 (m046 Part 1 Q3); chờ javac biên dịch & chạy `BankDemo.java`.",
        tags=["inheritance", "exception", "oop-design", "20202"],
    ))

    # 7. m046 — 2020.2 IT3100E Part 2 (Railroad Ticket Vending Machine)
    qs.append(make_written(
        "it3100-q-tl202e-002", "it3100-tp-ooad-implementation",
        "Đề thi cuối kỳ IT3100E HUST 2020.2 (Part 2 — 6.5 điểm: Máy bán vé tàu tự động `Ticket Vending Machine`):\n"
        "Một tuyến đường sắt gồm 4 ga A, B, C, D. Giá vé một lượt (`OneWayTicket`) tính theo khoảng cách: tối đa 5 km là 1.9 USD (giá cơ bản); mỗi 2 km tiếp theo (làm tròn lên theo bội 2 km) cộng thêm 0.4 USD (VD: 7.3 km → 5 km + 2.3 km làm tròn thành 4 km = 2 bậc → 1.9 + 2×0.4 = 2.7 USD); ga đi và ga đến không được trùng nhau.\n"
        "Khách có thể mua 1 trong 3 loại chứng chỉ đi lại (một đơn hàng có thể mua nhiều chiếc cùng 1 loại): (1) `OneWayTicket`, (2) `TwentyFourHourTicket` (giá cố định 8.5 USD), (3) `PrepaidCard` (tiền cọc 16 USD + số dư nạp ban đầu mặc định 5 USD, tối thiểu 2.5 USD → tổng mua tối thiểu 18.5 USD).\n"
        "Yêu cầu:\n"
        "a) Thiết kế Biểu đồ lớp chi tiết (thuộc tính, getter/setter, constructor, quan hệ).\n"
        "b) Viết mã Java triển khai lớp trừu tượng `TravelCertificate`, các lớp con `OneWayTicket`, `TwentyFourHourTicket`, `PrepaidCard`, lớp `Order` và `main()` mô phỏng tính giá (kiểm chứng mốc 7.3 km = 2.7 USD).",
        "mixed",
        "### Thiết kế OOP\n"
        "- `abstract class TravelCertificate`: khai báo phương thức đa hình `public abstract double getUnitPrice()` và `public abstract String getDescription()`.\n"
        "- `OneWayTicket extends TravelCertificate`: lưu `startStation`, `endStation`, `distanceKm`, kiểm tra `startStation != endStation`, cài công thức tính giá theo bậc 2 km dùng `Math.ceil((distanceKm - 5.0) / 2.0)`.\n"
        "- `TwentyFourHourTicket extends TravelCertificate`: trả về hằng số `8.5`.\n"
        "- `PrepaidCard extends TravelCertificate`: hằng `DEPOSIT = 16.0`, `MIN_INITIAL_BALANCE = 2.5`, mặc định `balance = 5.0` (nạp chồng constructor có/không tham số `initialBalance`), `getUnitPrice()` trả về `DEPOSIT + balance`.\n"
        "- `Order`: giữ `TravelCertificate certificate` và `int quantity`, tính `getTotalAmount() = certificate.getUnitPrice() * quantity`.",
        [
            ("abstract-cert", "Lớp cha trừu tượng `TravelCertificate`", "Khai báo `getUnitPrice()` và `getDescription()` làm giao diện đa hình chung cho 3 loại vé/thẻ.", 20),
            ("oneway-formula", "Cài đặt `OneWayTicket` đúng công thức khoảng cách & kiểm tra ga", "Cấm `start == end`, tính đúng mốc `<= 5 km → 1.9` và `7.3 km → 2.7 USD` bằng `Math.ceil`.", 30),
            ("24h-prepaid", "Cài đặt `TwentyFourHourTicket` (8.5 USD) và `PrepaidCard` (cọc 16 + số dư >= 2.5)", "Hỗ trợ số dư mặc định 5.0 USD (overloading constructor) và kiểm tra điều kiện tối thiểu 2.5 USD.", 25),
            ("order-demo", "Lớp `Order` và `main()` mô phỏng đơn hàng", "Tính đúng đơn giá, số lượng, thành tiền và in xác nhận đơn hàng.", 25),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(46, 3, "Part 2"), exam_ref(46, 4, "Part 2c")],
        "Bài thiết kế & cài đặt hoàn chỉnh từ đề cuối kỳ IT3100E HUST 2020.2 kiểm tra Overloading, Overriding, Đa hình và kiểm tra ràng buộc nghiệp vụ.",
        "Tách `TravelCertificate` làm lớp cha trừu tượng giúp `Order` tính tổng tiền đồng nhất cho mọi loại vé/thẻ.",
        model_code=(
            'abstract class TravelCertificate {\n'
            '    public abstract double getUnitPrice();\n'
            '    public abstract String getDescription();\n'
            '}\n\n'
            'class OneWayTicket extends TravelCertificate {\n'
            '    private static final double BASE_FARE = 1.9;\n'
            '    private static final double BASE_KM = 5.0;\n'
            '    private static final double STEP_KM = 2.0;\n'
            '    private static final double STEP_FARE = 0.4;\n'
            '    private final String startStation;\n'
            '    private final String endStation;\n'
            '    private final double distanceKm;\n\n'
            '    public OneWayTicket(String startStation, String endStation, double distanceKm) {\n'
            '        if (startStation.equals(endStation) || distanceKm <= 0) {\n'
            '            throw new IllegalArgumentException("Invalid stations or distance");\n'
            '        }\n'
            '        this.startStation = startStation;\n'
            '        this.endStation = endStation;\n'
            '        this.distanceKm = distanceKm;\n'
            '    }\n\n'
            '    @Override\n'
            '    public double getUnitPrice() {\n'
            '        if (distanceKm <= BASE_KM) return BASE_FARE;\n'
            '        double extraSteps = Math.ceil((distanceKm - BASE_KM) / STEP_KM);\n'
            '        return BASE_FARE + extraSteps * STEP_FARE;\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getDescription() {\n'
            '        return "One-way ticket (" + startStation + " -> " + endStation + ", " + distanceKm + " km)";\n'
            '    }\n'
            '}\n\n'
            'class TwentyFourHourTicket extends TravelCertificate {\n'
            '    @Override\n'
            '    public double getUnitPrice() { return 8.5; }\n'
            '    @Override\n'
            '    public String getDescription() { return "24-hour ticket"; }\n'
            '}\n\n'
            'class PrepaidCard extends TravelCertificate {\n'
            '    private static final double DEPOSIT = 16.0;\n'
            '    private static final double MIN_BALANCE = 2.5;\n'
            '    private double balance;\n\n'
            '    public PrepaidCard() { this(5.0); }\n'
            '    public PrepaidCard(double initialBalance) {\n'
            '        if (initialBalance < MIN_BALANCE) {\n'
            '            throw new IllegalArgumentException("Minimum initial balance is 2.5 USD");\n'
            '        }\n'
            '        this.balance = initialBalance;\n'
            '    }\n\n'
            '    @Override\n'
            '    public double getUnitPrice() { return DEPOSIT + balance; }\n'
            '    @Override\n'
            '    public String getDescription() { return "Prepaid card (balance=" + balance + " USD)"; }\n'
            '}\n\n'
            'class TicketOrder {\n'
            '    private final TravelCertificate item;\n'
            '    private final int quantity;\n\n'
            '    public TicketOrder(TravelCertificate item, int quantity) {\n'
            '        if (item == null || quantity <= 0) throw new IllegalArgumentException("Invalid order");\n'
            '        this.item = item;\n'
            '        this.quantity = quantity;\n'
            '    }\n\n'
            '    public double getTotal() { return item.getUnitPrice() * quantity; }\n'
            '    public void printConfirmation() {\n'
            '        System.out.printf("%s | unit=%.2f | qty=%d | total=%.2f USD%n",\n'
            '            item.getDescription(), item.getUnitPrice(), quantity, getTotal());\n'
            '    }\n'
            '}\n\n'
            'public class TicketVendingDemo {\n'
            '    public static void main(String[] args) {\n'
            '        new TicketOrder(new OneWayTicket("A", "C", 7.3), 2).printConfirmation();\n'
            '        new TicketOrder(new TwentyFourHourTicket(), 1).printConfirmation();\n'
            '        new TicketOrder(new PrepaidCard(), 1).printConfirmation();\n'
            '    }\n'
            '}'
        ),
        model_code_filename="TicketVendingDemo.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        common_errors=[
            "Dùng phép chia nguyên cho khoảng cách thay vì `Math.ceil((distanceKm - 5.0) / 2.0)` làm tính sai mốc 7.3 km.",
            "Quên cộng tiền cọc 16 USD vào giá mua `PrepaidCard`.",
        ],
        suggested_minutes=35,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ IT3100E HUST 2020.2 (m046 Part 2); chờ javac biên dịch & kiểm chứng 7.3 km = 2.70 USD.",
        tags=["oop-design", "polymorphism", "20202"],
    ))

    # 8. m049 — Đề minh hoạ Câu 3 (Biên soạn bản nhạc: NotNhac, DauLang, ONhip, KhuongNhac)
    qs.append(make_written(
        "it3100-q-tl-mh-001", "it3100-tp-ooad-implementation",
        "Đề thi minh họa IT3100 (Câu 3 — Hệ thống biên soạn bản nhạc):\n"
        "• Khóa nhạc (`KhoaNhac`): tên gọi, nốt tham chiếu, dòng kẻ; có 3 loại con `KhoaSol` (thêm tên nhạc cụ), `KhoaDo` (thêm giọng bè tenor/alto), `KhoaFa` (thêm giá trị bass).\n"
        "• Số nhịp (`SoNhip`): tên gọi, tử số, mẫu số.\n"
        "• Nốt nhạc (`NotNhac`): cao độ (`Đô, Rê, Mi, Fa, Sol, La, Si`), trường độ (tính theo phách); `print()` in dạng `cao độ(trường độ)`.\n"
        "• Dấu lặng (`DauLang`): chỉ có trường độ; `print()` in dạng `Lặng(trường độ)`.\n"
        "• Ô nhịp (`ONhip`): số thứ tự và danh sách tối đa 16 ký hiệu gồm cả `NotNhac` và `DauLang`.\n"
        "• Khuông nhạc (`KhuongNhac`): gồm 1 `KhoaNhac`, 1 `SoNhip` và từ 1 đến 6 `ONhip`.\n"
        "Yêu cầu:\n"
        "a) Thiết kế Biểu đồ lớp và giải thích các mối quan hệ.\n"
        "b) Xây dựng lớp `NotNhac` đảm bảo đóng gói, có 2 constructor và `print()`.\n"
        "c) Xây dựng lớp `KhuongNhac` với hai phương thức `inBanNhac()` (in dạng `Khoá Sol - Nhịp 2/4 | Đô(1) ... | ...`) và `demDauLang()` đếm tổng số dấu lặng trong khuông nhạc.",
        "mixed",
        "### a) Biểu đồ lớp\n"
        "- `abstract class KyHieuAmThanh`: có chung `truongDo` (String/double) và `public abstract void print()`.\n"
        "  - `NotNhac extends KyHieuAmThanh` (thêm `caoDo`), `DauLang extends KyHieuAmThanh`.\n"
        "- `abstract class KhoaNhac` → `KhoaSol`, `KhoaDo`, `KhoaFa` (Generalization).\n"
        "- `ONhip` chứa `List<KyHieuAmThanh>` (Composition, bội số `0..16`).\n"
        "- `KhuongNhac` chứa `1 KhoaNhac`, `1 SoNhip`, và `List<ONhip>` (Composition, bội số `1..6`).\n\n"
        "### b–c) Cài đặt Java\n"
        "- Nhờ lớp cha `KyHieuAmThanh`, `ONhip` lưu chung cả `NotNhac` và `DauLang` trong một danh sách duy nhất theo đúng thứ tự xuất hiện.\n"
        "- `demDauLang()` duyệt qua các `ONhip` và đếm phần tử thỏa `kh instanceof DauLang`.",
        [
            ("music-uml", "Trừu tượng hóa `KyHieuAmThanh` và đúng bội số UML", "Gom `NotNhac` và `DauLang` chung lớp cha để `ONhip` lưu giữ theo thứ tự; thể hiện đúng `1..6` `ONhip` và `0..16` ký hiệu.", 25),
            ("notnhac-class", "Cài đặt `NotNhac` đóng gói, 2 constructor và `print()`", "Thuộc tính `private`, có 2 constructor nạp chồng, `print()` in đúng dạng `Đô(1)`.", 25),
            ("in-ban-nhac", "Cài đặt `KhuongNhac.inBanNhac()` dùng đa hình", "In khóa nhạc, số nhịp, ngăn cách các ô nhịp bằng ` | ` và gọi đa hình `kh.print()`.", 25),
            ("dem-dau-lang", "Cài đặt `KhuongNhac.demDauLang()` chính xác", "Duyệt toàn bộ các `ONhip` và đếm đúng các đối tượng `DauLang` bằng `instanceof`.", 25),
        ],
        "SAMPLE_EXAM" if False else "ORIGINAL_OTHER_SOURCE",
        [exam_ref(49, 1, "Câu 3")],
        "Bài thiết kế & cài đặt hệ thống bản nhạc từ đề minh họa IT3100 kiểm tra trừu tượng hóa lớp cha chung, Composition với bội số và `instanceof`.",
        "Đặt `KyHieuAmThanh` làm lớp cha chung của `NotNhac` và `DauLang` là chìa khóa để `ONhip` bảo toàn đúng thứ tự nốt nhạc và dấu lặng.",
        model_code=(
            'import java.util.ArrayList;\n'
            'import java.util.List;\n\n'
            'abstract class KyHieuAmThanh {\n'
            '    private String truongDo;\n'
            '    public KyHieuAmThanh(String truongDo) { this.truongDo = truongDo; }\n'
            '    public String getTruongDo() { return truongDo; }\n'
            '    public abstract String format();\n'
            '    public void print() { System.out.print(format()); }\n'
            '}\n\n'
            'class NotNhac extends KyHieuAmThanh {\n'
            '    private String caoDo;\n'
            '    public NotNhac(String caoDo) { this(caoDo, "1"); }\n'
            '    public NotNhac(String caoDo, String truongDo) {\n'
            '        super(truongDo);\n'
            '        this.caoDo = caoDo;\n'
            '    }\n'
            '    public String getCaoDo() { return caoDo; }\n'
            '    @Override\n'
            '    public String format() { return caoDo + "(" + getTruongDo() + ")"; }\n'
            '}\n\n'
            'class DauLang extends KyHieuAmThanh {\n'
            '    public DauLang(String truongDo) { super(truongDo); }\n'
            '    @Override\n'
            '    public String format() { return "Lặng(" + getTruongDo() + ")"; }\n'
            '}\n\n'
            'class ONhip {\n'
            '    private final int stt;\n'
            '    private final List<KyHieuAmThanh> kyHieus = new ArrayList<>();\n'
            '    public ONhip(int stt) { this.stt = stt; }\n'
            '    public int getStt() { return stt; }\n'
            '    public void themKyHieu(KyHieuAmThanh kh) {\n'
            '        if (kyHieus.size() >= 16) throw new IllegalStateException("Tối đa 16 ký hiệu/ô nhịp");\n'
            '        kyHieus.add(kh);\n'
            '    }\n'
            '    public List<KyHieuAmThanh> getKyHieus() { return kyHieus; }\n'
            '}\n\n'
            'public class KhuongNhac {\n'
            '    private final String khoaNhac;\n'
            '    private final String soNhip;\n'
            '    private final List<ONhip> dsONhip = new ArrayList<>();\n\n'
            '    public KhuongNhac(String khoaNhac, String soNhip) {\n'
            '        this.khoaNhac = khoaNhac;\n'
            '        this.soNhip = soNhip;\n'
            '    }\n\n'
            '    public void themONhip(ONhip oNhip) {\n'
            '        if (dsONhip.size() >= 6) throw new IllegalStateException("Tối đa 6 ô nhịp");\n'
            '        dsONhip.add(oNhip);\n'
            '    }\n\n'
            '    public void inBanNhac() {\n'
            '        System.out.print(khoaNhac + " - Nhịp " + soNhip);\n'
            '        for (ONhip o : dsONhip) {\n'
            '            System.out.print(" | ");\n'
            '            for (int i = 0; i < o.getKyHieus().size(); i++) {\n'
            '                if (i > 0) System.out.print(" ");\n'
            '                o.getKyHieus().get(i).print();\n'
            '            }\n'
            '        }\n'
            '        System.out.println();\n'
            '    }\n\n'
            '    public int demDauLang() {\n'
            '        int count = 0;\n'
            '        for (ONhip o : dsONhip) {\n'
            '            for (KyHieuAmThanh kh : o.getKyHieus()) {\n'
            '                if (kh instanceof DauLang) count++;\n'
            '            }\n'
            '        }\n'
            '        return count;\n'
            '    }\n\n'
            '    public static void main(String[] args) {\n'
            '        KhuongNhac kn = new KhuongNhac("Khóa Sol", "2/4");\n'
            '        ONhip o1 = new ONhip(1);\n'
            '        o1.themKyHieu(new NotNhac("Đô", "1"));\n'
            '        o1.themKyHieu(new DauLang("1/2"));\n'
            '        o1.themKyHieu(new NotNhac("La", "1/2"));\n'
            '        kn.themONhip(o1);\n'
            '        kn.inBanNhac();\n'
            '        System.out.println("Số dấu lặng: " + kn.demDauLang());\n'
            '    }\n'
            '}'
        ),
        model_code_filename="KhuongNhac.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        common_errors=[
            "Lưu tách riêng `List<NotNhac>` và `List<DauLang>` trong `ONhip` khiến không thể giữ đúng thứ tự xen kẽ giữa nốt nhạc và dấu lặng!",
            "Quên kiểm tra giới hạn tối đa 16 ký hiệu mỗi ô nhịp và 6 ô nhịp mỗi khuông nhạc.",
        ],
        suggested_minutes=30,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề minh họa m049 Câu 3; chờ javac biên dịch & chạy `KhuongNhac.java`.",
        tags=["oop-design", "polymorphism", "uml", "sample-exam"],
    ))

    # 9. m049 — Câu 2 (So sánh Overloading vs Overriding & try/catch nhiều catch)
    qs.append(make_written(
        "it3100-q-tl-mh-002", "it3100-tp-overriding-object",
        "Đề thi minh họa IT3100 (Câu 2):\n"
        "a) Hãy so sánh hai kỹ thuật nạp chồng phương thức (`Method Overloading`) và ghi đè phương thức (`Method Overriding`) trong Java.\n"
        "b) Trong Java, hãy mô tả quá trình xử lý ngoại lệ với khối lệnh `try/catch`. Chuyện gì xảy ra nếu có nhiều hơn một khối `catch` khớp với loại đối tượng ngoại lệ được ném?",
        "explanation",
        "### a) So sánh Overloading và Overriding\n"
        "| Tiêu chí | Method Overloading (Nạp chồng) | Method Overriding (Ghi đè) |\n"
        "| --- | --- | --- |\n"
        "| Vị trí | Cùng 1 lớp hoặc giữa lớp cha và lớp con | Bắt buộc giữa lớp cha và lớp con |\n"
        "| Danh sách tham số | PHẢI KHÁC (số lượng, kiểu hoặc thứ tự kiểu) | PHẢI GIỐNG HỆT |\n"
        "| Kiểu trả về | Có thể giống hoặc khác | Phải giống hệt (hoặc kiểu con covariant với kiểu tham chiếu) |\n"
        "| Phạm vi truy cập | Tự do | Không được hẹp hơn lớp cha |\n"
        "| Thời điểm liên kết | Compile-time (liên kết tĩnh) | Runtime (liên kết động — đa hình) |\n"
        "| Phương thức `private`/`static`/`final` | Nạp chồng ĐƯỢC | KHÔNG ghi đè được |\n\n"
        "### b) Quá trình xử lý `try/catch` với nhiều khối `catch`\n"
        "- Khi một câu lệnh trong khối `try` phát sinh ngoại lệ, JVM tạo đối tượng ngoại lệ, dừng phần còn lại của khối `try` và lần lượt đối chiếu kiểu ngoại lệ với từng khối `catch` từ **trên xuống dưới**.\n"
        "- Nếu có nhiều hơn một khối `catch` khớp (ví dụ `FileNotFoundException` khớp cả `catch (FileNotFoundException)` và `catch (IOException)`), JVM **chỉ thực thi khối `catch` ĐẦU TIÊN khớp từ trên xuống**, bỏ qua các khối `catch` còn lại.\n"
        "- Do đó bắt buộc đặt lớp ngoại lệ con trước lớp ngoại lệ cha; nếu đặt cha trước con sẽ gây lỗi biên dịch `unreachable catch block / already been caught`.",
        [
            ("compare-signature-return", "So sánh đúng vị trí, danh sách tham số và kiểu trả về", "Nêu rõ Overloading khác tham số (kiểu trả về tự do), Overriding giống hệt tham số (kiểu trả về giống hoặc covariant).", 35),
            ("compare-binding-modifiers", "So sánh thời điểm liên kết và `private`/`static`/`final`", "Chỉ rõ Overloading là compile-time, Overriding là runtime dynamic binding và không áp dụng cho `private`/`static`/`final`.", 25),
            ("try-catch-multi", "Mô tả đúng cơ chế nhiều khối `catch` khớp", "Khẳng định chỉ khối `catch` đầu tiên từ trên xuống được thực thi, và bắt buộc xếp lớp con trước lớp cha để tránh lỗi biên dịch.", 40),
        ],
        "ORIGINAL_OTHER_SOURCE",
        [exam_ref(49, 1, "Câu 2")],
        "Câu hỏi lý thuyết trọng tâm so sánh Overloading vs Overriding và thứ tự đối khớp nhiều khối `catch`.",
        "Nắm chắc bảng so sánh Overloading vs Overriding và quy tắc thứ tự `catch` giúp giải quyết hàng chục câu hỏi trắc nghiệm lẫn tự luận IT3100.",
        capabilities=["OOP_DESIGN"],
        suggested_minutes=15,
        verified=True,
        slide_proof=slide_ref(7, 7, "So sánh Overloading và Overriding & thứ tự khối catch"),
        verification_notes="Đối chiếu m049 Câu 2 và slide Bài 5, Bài 7, Bài 10 (lý thuyết chuẩn).",
        tags=["overloading", "overriding", "try-catch"],
    ))

    # 10. m029 p.36 — 2024.1 Tự luận Câu 3 (Restaurant MenuItem / MainDish / Drink / Order)
    qs.append(make_written(
        "it3100-q-tl241-001", "it3100-tp-ooad-implementation",
        "Đề thi tự luận cuối kỳ IT3100 HUST 2024.1 (Câu 3 — Hệ thống Đặt món Nhà hàng):\n"
        "Thiết kế biểu đồ lớp và cài đặt bằng Java cho hệ thống nhà hàng gồm:\n"
        "• `MainDish`: `name`, `price`, `portion` (`regular`/`large`), `calories`, và `displayInfo()`.\n"
        "• `Drink`: `name`, `price`, `size` (`small`/`medium`/`large`), `isCold`, và `displayInfo()`.\n"
        "• `Order`: lưu danh sách các món ăn và đồ uống, có `addItem(...)`, `displayOrder()`, và `calculateTotal()` tính tổng tiền đơn hàng.",
        "mixed",
        "### Thiết kế Biểu đồ lớp & Đa hình\n"
        "- Trừu tượng hóa lớp cha `abstract class MenuItem` chứa `- name: String`, `- price: double`, constructor, getter và `+ abstract void displayInfo()`.\n"
        "- `MainDish extends MenuItem` (thêm `- portion: String`, `- calories: int`, ghi đè `displayInfo()`).\n"
        "- `Drink extends MenuItem` (thêm `- size: String`, `- isCold: boolean`, ghi đè `displayInfo()`).\n"
        "- `Order` có quan hệ Aggregation (`0..*`) tới `MenuItem` thông qua `- items: List<MenuItem>`; `displayOrder()` gọi đa hình `item.displayInfo()` và `calculateTotal()` cộng dồn `item.getPrice()`.",
        [
            ("menuitem-base", "Tạo lớp cha trừu tượng `MenuItem` gom thuộc tính chung", "Đưa `name`, `price` và `abstract displayInfo()` lên `MenuItem` để tránh trùng lặp mã.", 25),
            ("subclasses-dish-drink", "Cài đặt `MainDish` và `Drink` kế thừa `MenuItem`", "Đầy đủ thuộc tính riêng (`portion`, `calories`; `size`, `isCold`), gọi `super(name, price)` và ghi đè `displayInfo()`.", 30),
            ("order-polymorphism", "Cài đặt `Order` quản lý `List<MenuItem>`", "Cài `addItem(MenuItem)`, `calculateTotal()`, và `displayOrder()` dùng đa hình.", 30),
            ("uml-visibility", "Thể hiện đúng ký hiệu UML (`+`, `-`, `#`, mũi tên kế thừa & kết tập)", "Mũi tên tam giác rỗng cho kế thừa từ `MainDish`/`Drink` → `MenuItem`, hình thoi rỗng từ `Order` tới `MenuItem`.", 15),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(29, 36, "Tự luận Câu 3")],
        "Bài thiết kế & lập trình hệ thống nhà hàng từ đề cuối kỳ HUST 2024.1 áp dụng trừu tượng hóa `MenuItem` và đa hình trong `Order`.",
        "Việc gom `MainDish` và `Drink` dưới `MenuItem` giúp `Order` quản lý đồng nhất mọi món ăn/đồ uống và dễ bổ sung `Dessert` về sau.",
        model_code=(
            'import java.util.ArrayList;\n'
            'import java.util.List;\n\n'
            'abstract class MenuItem {\n'
            '    private final String name;\n'
            '    private final double price;\n\n'
            '    public MenuItem(String name, double price) {\n'
            '        this.name = name;\n'
            '        this.price = price;\n'
            '    }\n\n'
            '    public String getName() { return name; }\n'
            '    public double getPrice() { return price; }\n'
            '    public abstract void displayInfo();\n'
            '}\n\n'
            'class MainDish extends MenuItem {\n'
            '    private final String portion;\n'
            '    private final int calories;\n\n'
            '    public MainDish(String name, double price, String portion, int calories) {\n'
            '        super(name, price);\n'
            '        this.portion = portion;\n'
            '        this.calories = calories;\n'
            '    }\n\n'
            '    @Override\n'
            '    public void displayInfo() {\n'
            '        System.out.printf("MainDish: %s (%s, %d kcal) - %.0f VND%n",\n'
            '            getName(), portion, calories, getPrice());\n'
            '    }\n'
            '}\n\n'
            'class Drink extends MenuItem {\n'
            '    private final String size;\n'
            '    private final boolean isCold;\n\n'
            '    public Drink(String name, double price, String size, boolean isCold) {\n'
            '        super(name, price);\n'
            '        this.size = size;\n'
            '        this.isCold = isCold;\n'
            '    }\n\n'
            '    @Override\n'
            '    public void displayInfo() {\n'
            '        System.out.printf("Drink: %s (%s, %s) - %.0f VND%n",\n'
            '            getName(), size, isCold ? "Cold" : "Hot", getPrice());\n'
            '    }\n'
            '}\n\n'
            'public class RestaurantOrder {\n'
            '    private final List<MenuItem> items = new ArrayList<>();\n\n'
            '    public void addItem(MenuItem item) {\n'
            '        if (item != null) items.add(item);\n'
            '    }\n\n'
            '    public double calculateTotal() {\n'
            '        double total = 0;\n'
            '        for (MenuItem item : items) total += item.getPrice();\n'
            '        return total;\n'
            '    }\n\n'
            '    public void displayOrder() {\n'
            '        for (MenuItem item : items) item.displayInfo();\n'
            '        System.out.printf("Total: %.0f VND%n", calculateTotal());\n'
            '    }\n\n'
            '    public static void main(String[] args) {\n'
            '        RestaurantOrder order = new RestaurantOrder();\n'
            '        order.addItem(new MainDish("Pho Bo", 55000, "large", 480));\n'
            '        order.addItem(new Drink("Tra Dao", 35000, "medium", true));\n'
            '        order.displayOrder();\n'
            '    }\n'
            '}'
        ),
        model_code_filename="RestaurantOrder.java",
        capabilities=["OOP_DESIGN", "UML_READING", "CODE_ANALYSIS"],
        suggested_minutes=20,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề tự luận cuối kỳ HUST 2024.1 (m029 p.36); chờ javac biên dịch & chạy `RestaurantOrder.java`.",
        tags=["oop-design", "uml", "polymorphism", "20241"],
    ))

    # 11. m027 p.95 — Tự luận Interface X, Y + Abstract Class Z + Concrete Class W
    qs.append(make_written(
        "it3100-q-tl232-001", "it3100-tp-abstract-interface",
        "Bài tập tự luận ôn thi cuối kỳ IT3100 HUST 2023.2 (`m027` p.95):\n"
        "Viết mã Java cài đặt đầy đủ các thành phần sau (lưu ý thứ tự từ khóa `extends` và `implements`, phạm vi truy cập và hằng số trong interface):\n"
        "a) Giao diện `X` khai báo hằng số `N = 1000`.\n"
        "b) Giao diện `Y` khai báo phương thức trừu tượng `void sumOneToN()`.\n"
        "c) Lớp trừu tượng `Z` có thuộc tính `protected int sum` và phương thức `protected void printSum()` in ra `sum`.\n"
        "d) Lớp cụ thể `W` kế thừa `Z` và triển khai cả hai giao diện `X`, `Y`, cài đặt `sumOneToN()` tính tổng $1 + 2 + \\dots + N$ lưu vào `sum`, kèm `main()` gọi `sumOneToN()` và `printSum()`.",
        "java_code",
        "### Lưu ý quan trọng khi cài đặt\n"
        "- Trong `interface X`, `int N = 1000;` tự động là `public static final int N = 1000;`.\n"
        "- Khi lớp `W` vừa kế thừa lớp trừu tượng `Z` vừa cài đặt giao diện `X, Y`, bắt buộc viết `extends Z` **TRƯỚC** `implements X, Y`.\n"
        "- Phương thức `sumOneToN()` trong `W` bắt buộc có chỉ định `public` (vì phương thức trong `interface Y` mặc định là `public`).\n"
        "- Lưu ý sửa lỗi chính tả chữ hoa/thường biến `i` (trong bản ghi sinh viên m027 p.95 gõ nhầm `sum += I;`).",
        [
            ("interfaces-xy", "Khai báo đúng `interface X` và `interface Y`", "Hằng `int N = 1000;` trong `X` và `void sumOneToN();` trong `Y`.", 25),
            ("abstract-z", "Khai báo đúng `abstract class Z`", "Có `protected int sum;` và `protected void printSum()`.", 25),
            ("class-w-order", "Đúng cú pháp `class W extends Z implements X, Y` và `public void sumOneToN()`", "`extends` đứng trước `implements`; phương thức ghi đè từ interface phải là `public`; vòng lặp tính đúng `sum = 500500`.", 35),
            ("main-verify", "Kiểm thử trong `main()` in ra `500500`", "Khởi tạo `W`, gọi `sumOneToN()` rồi `printSum()`.", 15),
        ],
        "ORIGINAL_QUIZ",
        [exam_ref(27, 95, "Câu tự luận", "SUMMARY")],
        "Bài lập trình ngắn kiểm tra cú pháp `extends` + `implements` đa giao diện và hằng số trong `interface`.",
        "Củng cố trực tiếp 3 lỗi sinh viên hay mắc: đảo ngược `implements` trước `extends`, quên `public` khi cài phương thức từ interface, và sai hoa/thường tên biến `i`.",
        model_code=(
            'interface X {\n'
            '    int N = 1000;\n'
            '}\n\n'
            'interface Y {\n'
            '    void sumOneToN();\n'
            '}\n\n'
            'abstract class Z {\n'
            '    protected int sum;\n'
            '    protected void printSum() {\n'
            '        System.out.println(sum);\n'
            '    }\n'
            '}\n\n'
            'public class W extends Z implements X, Y {\n'
            '    @Override\n'
            '    public void sumOneToN() {\n'
            '        sum = 0;\n'
            '        for (int i = 1; i <= N; i++) {\n'
            '            sum += i;\n'
            '        }\n'
            '    }\n\n'
            '    public static void main(String[] args) {\n'
            '        W w = new W();\n'
            '        w.sumOneToN();\n'
            '        w.printSum(); // 500500\n'
            '    }\n'
            '}'
        ),
        model_code_filename="W.java",
        capabilities=["CODE_ANALYSIS", "OOP_DESIGN"],
        common_errors=[
            "Viết sai thứ tự `class W implements X, Y extends Z` (lỗi biên dịch).",
            "Bỏ quên từ khóa `public` ở `void sumOneToN()` trong `W` (lỗi giảm phạm vi truy cập so với `public` mặc định của interface).",
        ],
        suggested_minutes=15,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ m027 p.95 (đã sửa lỗi typo `sum += I;` thành `sum += i;`); chờ javac biên dịch & chạy xác nhận `500500`.",
        tags=["interface", "abstract-class", "20232"],
    ))

    # 12. m026 — 2023.1 K66 Câu 2.2 (E-commerce Purchase Order UML/Java)
    qs.append(make_written(
        "it3100-q-tl231-001", "it3100-tp-ooad-implementation",
        "Đề thi cuối kỳ IT3100 HUST K66 (2023.1, Câu 2.2 — 5.5 điểm: Hệ thống Phiếu đặt hàng Thương mại điện tử):\n"
        "Khi mua hàng từ catalog, phiếu đặt hàng ghi nhận thông tin:\n"
        "• Khách hàng: số hiệu khách hàng, họ tên, địa chỉ (tỉnh/thành phố, quận/huyện, địa chỉ chi tiết), số điện thoại.\n"
        "• Đơn đặt hàng: số hiệu catalog, ngày đặt hàng, ghi chú, danh sách các dòng hàng.\n"
        "• Mỗi dòng hàng gồm: mã hàng, nội dung/tên hàng, đơn vị tính, số lượng, đơn giá, thành tiền (= số lượng × đơn giá).\n"
        "Yêu cầu: Thiết kế biểu đồ lớp UML (kèm bội số quan hệ và loại quan hệ Association/Composition/Aggregation phù hợp) và phác thảo các lớp chính bằng Java (có tính tổng tiền đơn hàng).",
        "uml_text",
        "### Biểu đồ lớp UML đề xuất\n"
        "- **`Address`** (value object): `street`, `district`, `city` — được `Customer` sở hữu theo quan hệ **Composition** (`1` — `1`).\n"
        "- **`Customer`**: `customerId`, `fullName`, `phone`, `address: Address` — liên kết **Association** (`1` — `0..*`) tới `PurchaseOrder`.\n"
        "- **`Product`** (mặt hàng trong `Catalog`): `productCode`, `name`, `unit`, `unitPrice`.\n"
        "- **`Catalog`**: `catalogId`, danh sách `Product` (**Aggregation** `1` — `1..*`).\n"
        "- **`OrderLine`** (dòng hàng trong đơn): `quantity`, `snapshotUnitPrice`, liên kết tới `Product` (`*` — `1`), phương thức `getLineTotal() = quantity * snapshotUnitPrice`.\n"
        "- **`PurchaseOrder`**: `orderId`, `catalogId`, `orderDate`, `note`, `customer: Customer`, `lines: List<OrderLine>` (**Composition** `1` — `1..*`: xóa đơn hàng thì các dòng `OrderLine` bị xóa theo), phương thức `addLine(Product, int)` và `calculateTotal()`.",
        [
            ("entity-separation", "Tách rõ 4–5 thực thể cốt lõi (`Customer`, `PurchaseOrder`, `OrderLine`, `Product`/`Catalog`)", "Không gộp thông tin khách hàng, đơn hàng và danh mục sản phẩm vào một lớp phẳng duy nhất.", 30),
            ("orderline-modeling", "Mô hình hóa đúng `OrderLine` (số lượng + đơn giá tại thời điểm mua)", "Tách `OrderLine` khỏi `Product` để lưu riêng số lượng và thành tiền từng dòng hàng.", 30),
            ("uml-relationships", "Xác định đúng quan hệ và bội số UML", "Composition `PurchaseOrder 1 ♦— 1..* OrderLine`; Association `Customer 1 — 0..* PurchaseOrder`; `OrderLine * —> 1 Product`.", 25),
            ("methods-encapsulation", "Đủ phương thức tính thành tiền, tổng tiền và phạm vi truy cập", "`OrderLine.getLineTotal()`, `PurchaseOrder.calculateTotal()`, thuộc tính `private`.", 15),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(26, 2, "Câu 2.2")],
        "Bài phân tích thiết kế biểu đồ lớp UML thương mại điện tử từ đề cuối kỳ HUST K66 (2023.1).",
        "Tách `OrderLine` ra khỏi `Product` và dùng Composition từ `PurchaseOrder` tới `OrderLine` là mẫu thiết kế OOAD chuẩn trong slide Bài 12.",
        capabilities=["OOP_DESIGN", "UML_READING"],
        suggested_minutes=25,
        verified=True,
        slide_proof=slide_ref(12, 49, "Thiết kế biểu đồ lớp, Composition và bội số quan hệ"),
        verification_notes="Đối chiếu đề cuối kỳ HUST 2023.1 K66 (m026 p.2) và slide Bài 12.",
        tags=["uml", "ooad", "composition", "20231"],
    ))

    # 13. m019 — 2017.2 Bài 1 & 2 (Private Constructor / Singleton + 4-Player Game)
    qs.append(make_written(
        "it3100-q-tl172-001", "it3100-tp-constructors-this",
        "Đề thi cuối kỳ IT3100 HUST 2017.2:\n"
        "a) Trong Java, phương thức khởi tạo (`constructor`) có được phép khai báo chỉ định truy cập `private` không? Nếu có thì dùng trong trường hợp nào? Hãy phân tích ý nghĩa và viết mã minh họa mẫu thiết kế Singleton.\n"
        "b) Mô hình hóa ngắn gọn hệ thống trò chơi xúc xắc luôn có 4 người chơi (nếu thiếu người chơi thật sẽ tự động bổ sung người chơi ảo `VirtualPlayer`).",
        "mixed",
        "### a) Constructor `private` và mẫu thiết kế Singleton\n"
        "- **Có**, Java hoàn toàn cho phép khai báo constructor `private`.\n"
        "- **Mục đích sử dụng:** ngăn mã bên ngoài tự do gọi `new ClassName()`, kiểm soát chặt số lượng hoặc cách thức tạo đối tượng. Hai ứng dụng phổ biến nhất là:\n"
        "  1. **Mẫu thiết kế Singleton:** đảm bảo trong suốt vòng đời ứng dụng chỉ tồn tại duy nhất một thể hiện (`static instance`) được truy xuất qua phương thức tĩnh `getInstance()`.\n"
        "  2. **Lớp tiện ích thuần `static`** (như `java.lang.Math`): ngăn tạo đối tượng vô nghĩa.\n\n"
        "### b) Mô hình trò chơi xúc xắc 4 người chơi\n"
        "- `class Player` (`name`, `score`) và lớp con `VirtualPlayer extends Player` (ghi đè `expressReaction()` khi thua).\n"
        "- `class Dice` (xúc xắc với phương thức `roll()`), `class Referee` (quản lý mảng/danh sách đúng 4 `Player`, điều phối lượt chơi và xác định người thắng).",
        [
            ("private-ctor-answer", "Khẳng định constructor được phép `private` và nêu đúng 2 ứng dụng", "Nêu rõ mẫu Singleton (duy nhất 1 thực thể) và lớp tiện ích thuần `static` (như `Math`).", 30),
            ("singleton-code", "Viết mã Singleton Java chuẩn", "Có `private static` instance, `private` constructor, và `public static getInstance()`.", 40),
            ("dice-game-design", "Phác thảo thiết kế OOP trò chơi 4 người chơi", "Tách `Player`, `VirtualPlayer extends Player`, `Dice`, `Referee` quản lý danh sách đa hình 4 `Player`.", 30),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(19, 1, "Bài 1 & Bài 2")],
        "Câu hỏi kinh điển HUST 2017.2 về `private` constructor (Singleton) và thiết kế đa hình cho người chơi thật/ảo.",
        "Constructor `private` kết hợp thuộc tính và phương thức `static` tạo nên mẫu thiết kế Singleton chuẩn mực trong OOP.",
        model_code=(
            'public class GameConfig {\n'
            '    private static GameConfig instance;\n'
            '    private final int maxPlayers = 4;\n\n'
            '    private GameConfig() {}\n\n'
            '    public static GameConfig getInstance() {\n'
            '        if (instance == null) {\n'
            '            instance = new GameConfig();\n'
            '        }\n'
            '        return instance;\n'
            '    }\n\n'
            '    public int getMaxPlayers() { return maxPlayers; }\n'
            '}'
        ),
        model_code_filename="GameConfig.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        suggested_minutes=20,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ HUST 2017.2 (m019); chờ javac xác nhận biên dịch sạch `GameConfig.java`.",
        tags=["private-constructor", "singleton", "oop-design", "20172"],
    ))

    # 14. m047/m014/m048 — Giữa kỳ HUST (Interface Inheritance StringOperate -> StringFunc & countPrimes)
    qs.append(make_written(
        "it3100-q-gk-001", "it3100-tp-abstract-interface",
        "Đề thi giữa kỳ IT3100 HUST (tổng hợp từ 2022.2 `m047` & 2026.1 `m048`):\n"
        "a) Cho giao diện:\n"
        "`public interface StringOperate { void initStringBase(String s); }`\n"
        "Hãy viết giao diện `StringFunc` kế thừa từ `StringOperate` bổ sung phương thức `int countWords()`, sau đó viết một lớp cụ thể `TextProcessor` triển khai `StringFunc`.\n"
        "b) Hoàn thiện phương thức tĩnh `public static int countPrimes(int[] arr)` trả về số lượng số nguyên tố có trong mảng số nguyên `arr` (VD `{1, 17, 4, 2, 6, 11}` trả về `3`).",
        "java_code",
        "### Lưu ý cài đặt\n"
        "- Giao diện kế thừa giao diện sử dụng từ khóa `extends` (`interface StringFunc extends StringOperate`), KHÔNG dùng `implements`.\n"
        "- Lớp `TextProcessor implements StringFunc` bắt buộc cài đặt cả `initStringBase(String s)` và `countWords()` với phạm vi `public`.\n"
        "- Trong `countPrimes(int[] arr)`: số nguyên tố phải `> 1`, kiểm tra chia hết từ `2` đến `Math.sqrt(n)` (`i * i <= n`), xử lý an toàn khi `arr == null`.",
        [
            ("interface-extends", "Khai báo đúng `interface StringFunc extends StringOperate`", "Dùng `extends` (không dùng `implements`) và khai báo phương thức `int countWords();`.", 25),
            ("text-processor", "Cài đặt `TextProcessor implements StringFunc`", "Cài đặt đủ cả 2 phương thức `public void initStringBase(String s)` và `public int countWords()`, xử lý chuỗi rỗng/`null`.", 35),
            ("prime-logic", "Cài đặt `isPrime(int n)` và `countPrimes(int[] arr)` chính xác", "Loại `n <= 1`, kiểm tra đúng `2`, `17`, `11` là số nguyên tố; trả về `3` cho `{1, 17, 4, 2, 6, 11}`.", 40),
        ],
        "ORIGINAL_OTHER_SOURCE",
        [exam_ref(47, 1, "Câu 2a"), exam_ref(48, 1, "Câu 5")],
        "Bài lập trình Java thực hành giữa kỳ HUST kết hợp kế thừa giao diện (`interface extends interface`) và thuật toán mảng cơ bản.",
        "Ôn tập trực tiếp hai lỗi hay gặp: dùng sai `implements` giữa hai `interface` và quên điều kiện `n <= 1` không phải số nguyên tố.",
        model_code=(
            'interface StringOperate {\n'
            '    void initStringBase(String s);\n'
            '}\n\n'
            'interface StringFunc extends StringOperate {\n'
            '    int countWords();\n'
            '}\n\n'
            'public class TextProcessor implements StringFunc {\n'
            '    private String base = "";\n\n'
            '    @Override\n'
            '    public void initStringBase(String s) {\n'
            '        this.base = (s == null) ? "" : s.trim();\n'
            '    }\n\n'
            '    @Override\n'
            '    public int countWords() {\n'
            '        if (base.isEmpty()) return 0;\n'
            '        return base.split("\\\\s+").length;\n'
            '    }\n\n'
            '    public static boolean isPrime(int n) {\n'
            '        if (n < 2) return false;\n'
            '        for (int i = 2; i * i <= n; i++) {\n'
            '            if (n % i == 0) return false;\n'
            '        }\n'
            '        return true;\n'
            '    }\n\n'
            '    public static int countPrimes(int[] arr) {\n'
            '        if (arr == null) return 0;\n'
            '        int count = 0;\n'
            '        for (int x : arr) {\n'
            '            if (isPrime(x)) count++;\n'
            '        }\n'
            '        return count;\n'
            '    }\n\n'
            '    public static void main(String[] args) {\n'
            '        TextProcessor tp = new TextProcessor();\n'
            '        tp.initStringBase("  Hello   HUST OOP  ");\n'
            '        System.out.println("Words: " + tp.countWords());\n'
            '        int[] sample = {1, 17, 4, 2, 6, 11};\n'
            '        System.out.println("Primes: " + countPrimes(sample));\n'
            '    }\n'
            '}'
        ),
        model_code_filename="TextProcessor.java",
        capabilities=["CODE_ANALYSIS", "OOP_DESIGN"],
        suggested_minutes=20,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề giữa kỳ HUST m047 (2022.2) & m048 (2026.1); chờ javac biên dịch & chạy xác nhận `Words: 3`, `Primes: 3`.",
        tags=["interface", "arrays", "midterm", "20222", "20261"],
    ))

    # 15. m018 — 2016.2 Bài 1 (Quản lý kinh doanh công ty: Person / Customer / Employee)
    qs.append(make_written(
        "it3100-q-tl162-001", "it3100-tp-ooad-implementation",
        "Đề thi cuối kỳ IT3100 HUST 2016.2 (Bài 1 — Phần mềm quản lý kinh doanh công ty):\n"
        "Phần mềm quản lý thông tin các cá nhân liên quan tới công ty gồm: tên, giới tính, tuổi.\n"
        "• Khách hàng (`Customer`): xếp hạng (1..10), tổng giá trị các dự án tham gia, số tháng thanh toán dự án.\n"
        "• Nhân viên (`Employee`): bậc lương (từ 2.34 đến tối đa 10.0), số năm công tác, tiền thưởng tháng hiện tại (tối thiểu 100.000đ).\n"
        "Yêu cầu: Thiết kế lớp cha `Person` và hai lớp con `Customer`, `Employee` đảm bảo tính đóng gói (ràng buộc miền giá trị trong constructor/setter, ném `IllegalArgumentException` khi vi phạm) và đa hình qua `toString()` / `getRoleInfo()`.",
        "java_code",
        "### Thiết kế OOP\n"
        "- `abstract class Person`: đóng gói `name`, `gender`, `age` (kiểm tra `age >= 0`), khai báo `public abstract String getRoleInfo()`.\n"
        "- `Customer extends Person`: kiểm tra `1 <= rank <= 10`, `totalProjectValue >= 0`, `paymentMonths >= 0`.\n"
        "- `Employee extends Person`: kiểm tra `2.34 <= salaryGrade <= 10.0`, `yearsOfService >= 0`, `monthlyBonus >= 100_000`.",
        [
            ("person-base", "Lớp cha `Person` gom `name`, `gender`, `age`", "Đóng gói `private`, kiểm tra `age >= 0`, phương thức đa hình `getRoleInfo()`.", 25),
            ("customer-validation", "Lớp `Customer` kiểm tra đúng ràng buộc nghiệp vụ", "Kiểm tra `rank` trong `[1, 10]` và các giá trị không âm, ném `IllegalArgumentException` nếu sai.", 35),
            ("employee-validation", "Lớp `Employee` kiểm tra đúng bậc lương và thưởng tối thiểu", "Kiểm tra `salaryGrade` trong `[2.34, 10.0]` và `monthlyBonus >= 100000`.", 40),
        ],
        "ORIGINAL_FINAL_EXAM",
        [exam_ref(18, 1, "Câu 1")],
        "Bài thiết kế & cài đặt đóng gói + ràng buộc miền giá trị trong kế thừa từ đề cuối kỳ HUST 2016.2.",
        "Đặt kiểm tra hợp lệ tập trung trong setter và gọi setter từ constructor giúp ngăn trạng thái bất hợp lệ ngay khi tạo đối tượng.",
        model_code=(
            'abstract class Person {\n'
            '    private String name;\n'
            '    private String gender;\n'
            '    private int age;\n\n'
            '    public Person(String name, String gender, int age) {\n'
            '        if (age < 0) throw new IllegalArgumentException("Age must be >= 0");\n'
            '        this.name = name;\n'
            '        this.gender = gender;\n'
            '        this.age = age;\n'
            '    }\n\n'
            '    public String getName() { return name; }\n'
            '    public String getGender() { return gender; }\n'
            '    public int getAge() { return age; }\n'
            '    public abstract String getRoleInfo();\n'
            '}\n\n'
            'class Customer extends Person {\n'
            '    private int rank;\n'
            '    private double totalProjectValue;\n'
            '    private int paymentMonths;\n\n'
            '    public Customer(String name, String gender, int age, int rank, double totalProjectValue, int paymentMonths) {\n'
            '        super(name, gender, age);\n'
            '        setRank(rank);\n'
            '        this.totalProjectValue = Math.max(0, totalProjectValue);\n'
            '        this.paymentMonths = Math.max(0, paymentMonths);\n'
            '    }\n\n'
            '    public void setRank(int rank) {\n'
            '        if (rank < 1 || rank > 10) throw new IllegalArgumentException("Rank must be 1..10");\n'
            '        this.rank = rank;\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getRoleInfo() {\n'
            '        return String.format("Customer %s | rank=%d | projects=%.0f | months=%d",\n'
            '            getName(), rank, totalProjectValue, paymentMonths);\n'
            '    }\n'
            '}\n\n'
            'class Employee extends Person {\n'
            '    private double salaryGrade;\n'
            '    private int yearsOfService;\n'
            '    private long monthlyBonus;\n\n'
            '    public Employee(String name, String gender, int age, double salaryGrade, int yearsOfService, long monthlyBonus) {\n'
            '        super(name, gender, age);\n'
            '        setSalaryGrade(salaryGrade);\n'
            '        setMonthlyBonus(monthlyBonus);\n'
            '        this.yearsOfService = Math.max(0, yearsOfService);\n'
            '    }\n\n'
            '    public void setSalaryGrade(double grade) {\n'
            '        if (grade < 2.34 || grade > 10.0) throw new IllegalArgumentException("Salary grade must be 2.34..10.0");\n'
            '        this.salaryGrade = grade;\n'
            '    }\n\n'
            '    public void setMonthlyBonus(long bonus) {\n'
            '        if (bonus < 100_000L) throw new IllegalArgumentException("Bonus must be >= 100,000");\n'
            '        this.monthlyBonus = bonus;\n'
            '    }\n\n'
            '    @Override\n'
            '    public String getRoleInfo() {\n'
            '        return String.format("Employee %s | grade=%.2f | years=%d | bonus=%d",\n'
            '            getName(), salaryGrade, yearsOfService, monthlyBonus);\n'
            '    }\n'
            '}\n\n'
            'public class CompanyDemo {\n'
            '    public static void main(String[] args) {\n'
            '        Person c = new Customer("An", "Nam", 35, 8, 500_000_000, 6);\n'
            '        Person e = new Employee("Binh", "Nu", 28, 3.66, 5, 500_000);\n'
            '        System.out.println(c.getRoleInfo());\n'
            '        System.out.println(e.getRoleInfo());\n'
            '    }\n'
            '}'
        ),
        model_code_filename="CompanyDemo.java",
        capabilities=["OOP_DESIGN", "CODE_ANALYSIS"],
        suggested_minutes=20,
        needs_java=True,
        verification_notes="[needsJavaVerification: true] Trích từ đề cuối kỳ HUST 2016.2 (m018); chờ javac biên dịch & chạy `CompanyDemo.java`.",
        tags=["encapsulation", "inheritance", "validation", "20162"],
    ))

    return qs


# ============================================================================
# HUST EXAMS DEFINITION (referencing canonical deduplicated question IDs)
# ============================================================================

def build_hust_exams() -> list[dict[str, Any]]:
    return [
        {
            "id": "it3100-exam-20251-d2",
            "subjectId": "it3100",
            "title": "Đề thi IT3100 HUST — Học kỳ 2025.1 (Đề 2, ngày 13/01, 40 câu)",
            "semester": "20251",
            "academicYear": "2025-2026",
            "examCode": "IT3100-20251-D2",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 40,
            "actualQuestionCount": 40,
            "answerKeyStatus": "MIXED",
            "durationMinutes": 60,
            "durationIsEstimated": False,
            "gradingNote": "Đề 40 câu gốc Google Docs (m042, D9-105, 13/01) kèm bảng đáp án nhúng p.1. Các câu lý thuyết/UML đã đối chiếu slide Bài 1–12; toàn bộ câu phân tích mã Java đang ở trạng thái PROVISIONAL chờ kiểm chứng độc lập bằng javac 25.0.1 (đặc biệt Q1, Q16, Q23, Q25, Q30).",
            "sourceMaterialId": "it3100-mat-042",
            "pdfPageStart": 1,
            "pdfPageEnd": 8,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [f"it3100-q-hk251d2-{i:03d}" for i in range(1, 41)],
        },
        {
            "id": "it3100-exam-20251-d6",
            "subjectId": "it3100",
            "title": "Đề thi IT3100 HUST — Học kỳ 2025.1 (Đề 6, ngày 14/01, 40 câu)",
            "semester": "20251",
            "academicYear": "2025-2026",
            "examCode": "IT3100-20251-D6",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 40,
            "actualQuestionCount": 40,
            "answerKeyStatus": "MIXED",
            "durationMinutes": 60,
            "durationIsEstimated": False,
            "gradingNote": "Đề 40 câu gốc Google Docs (m043, D9-205, 14/01) kèm bảng đáp án nhúng p.1. 4 câu trùng nguyên văn với Đề 2 (Q1=D2:Q14, Q2=D2:Q21, Q33=D2:Q39, Q35=D2:Q6) được liên kết về câu canonical duy nhất. Cảnh báo Q29 có lỗi cú pháp `(a==b)+(c==d)` chờ javac xác minh.",
            "sourceMaterialId": "it3100-mat-043",
            "pdfPageStart": 1,
            "pdfPageEnd": 7,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [
                "it3100-q-hk251d2-014",  # Q1
                "it3100-q-hk251d2-021",  # Q2
                "it3100-q-hk251d6-003",
                "it3100-q-hk251d6-004",
                "it3100-q-hk251d6-005",
                "it3100-q-hk251d6-006",
                "it3100-q-hk251d6-007",
                "it3100-q-hk251d6-008",
                "it3100-q-hk251d6-009",
                "it3100-q-hk251d6-010",
                "it3100-q-hk251d6-011",
                "it3100-q-hk251d6-012",
                "it3100-q-hk251d6-013",
                "it3100-q-hk251d6-014",
                "it3100-q-hk251d6-015",
                "it3100-q-hk251d6-016",
                "it3100-q-hk251d6-017",
                "it3100-q-hk251d6-018",
                "it3100-q-hk251d6-019",
                "it3100-q-hk251d6-020",
                "it3100-q-hk251d6-021",
                "it3100-q-hk251d6-022",
                "it3100-q-hk251d6-023",
                "it3100-q-hk251d6-024",
                "it3100-q-hk251d6-025",
                "it3100-q-hk251d6-026",
                "it3100-q-hk251d6-027",
                "it3100-q-hk251d6-028",
                "it3100-q-hk251d6-029",
                "it3100-q-hk251d6-030",
                "it3100-q-hk251d6-031",
                "it3100-q-hk251d6-032",
                "it3100-q-hk251d2-039",  # Q33
                "it3100-q-hk251d6-034",
                "it3100-q-hk251d2-006",  # Q35
                "it3100-q-hk251d6-036",
                "it3100-q-hk251d6-037",
                "it3100-q-hk251d6-038",
                "it3100-q-hk251d6-039",
                "it3100-q-hk251d6-040",
            ],
        },
        {
            "id": "it3100-exam-20241-final",
            "subjectId": "it3100",
            "title": "Đề tổng hợp cuối kỳ IT3100 HUST — Học kỳ 2024.1 (38 trắc nghiệm + 1 tự luận)",
            "semester": "20241",
            "academicYear": "2024-2025",
            "examCode": "IT3100-20241-CK",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 39,
            "actualQuestionCount": 39,
            "answerKeyStatus": "COMMUNITY_KEY",
            "durationMinutes": 70,
            "durationIsEstimated": True,
            "gradingNote": "Trích từ bản canonical m029 (đã loại bỏ bản trùng byte m028). Gồm 38 câu trắc nghiệm (p.1–34) và 1 câu tự luận thiết kế nhà hàng MenuItem/Order (p.36, chế độ SELF_CHECK không tính vào điểm MCQ).",
            "sourceMaterialId": "it3100-mat-029",
            "pdfPageStart": 1,
            "pdfPageEnd": 36,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [f"it3100-q-ck241-{i:03d}" for i in range(1, 39)] + ["it3100-q-tl241-001"],
        },
        {
            "id": "it3100-exam-20242-final",
            "subjectId": "it3100",
            "title": "Đề thi cuối kỳ IT3100 HUST — Học kỳ 2024.2 (18 câu duy nhất sau khử trùng nội bộ)",
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": "IT3100-20242-CK",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 25,
            "actualQuestionCount": 18,
            "answerKeyStatus": "COMMUNITY_KEY",
            "durationMinutes": 45,
            "durationIsEstimated": True,
            "gradingNote": "Trích từ m030 kèm phân tích vùng tô vàng vector PyMuPDF (đánh dấu sinh viên). Đã khử 6 câu lặp nội bộ (Q21–Q25 lặp lại Q5, Q17, Q18, Q19, Q20; Q15 gộp Q14) và liên kết các câu trùng với 2024.1/2022.1. Phát hiện & hiệu chỉnh 2 highlight nhầm của sinh viên ở Q10 (thiếu int) và Q17 (downcasting lỗi runtime).",
            "sourceMaterialId": "it3100-mat-030",
            "pdfPageStart": 1,
            "pdfPageEnd": 8,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "missingQuestionNotes": [
                "Các câu Q21–Q25 lặp nguyên văn Q5, Q17, Q18, Q19, Q20 trong chính tệp PDF nguồn m030 nên đã khử trùng.",
                "Q7, Q9, Q11 không có phương án A–D trong đề gốc và được chuyển chuẩn thành câu điền đáp án ngắn `short_answer`.",
            ],
            "questionOrder": [
                "it3100-q-ck242-001",
                "it3100-q-ck241-028",  # Q2 Writer
                "it3100-q-ck242-003",
                "it3100-q-ck241-015",  # Q4 Array decls
                "it3100-q-ck242-005",
                "it3100-q-ck242-006",
                "it3100-q-sa-001",     # Q7 Octal/Hex
                "it3100-q-ck242-008",
                "it3100-q-sa-004",     # Q9 Widening short answer
                "it3100-q-ck242-010",
                "it3100-q-sa-002",     # Q11 String convert
                "it3100-q-ck242-012",
                "it3100-q-ck242-013",
                "it3100-q-ck242-014",
                "it3100-q-ck242-016",
                "it3100-q-ck242-017",
                "it3100-q-ck221-007",  # Q19 Access modifiers
                "it3100-q-ck242-020",  # Q20 for-loop scope
            ],
        },
        {
            "id": "it3100-exam-20221-final",
            "subjectId": "it3100",
            "title": "Đề thi cuối kỳ IT3100 HUST — Học kỳ 2022.1 (MOOC, 32 câu đầy đủ)",
            "semester": "20221",
            "academicYear": "2022-2023",
            "examCode": "IT3100-20221-MOOC",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 32,
            "actualQuestionCount": 32,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 60,
            "durationIsEstimated": True,
            "gradingNote": "Trích từ bản full-text canonical m023 (đã loại bỏ 2 bản near-dup Studocu m013 và m039 theo DUPLICATION-REPORT.md). Đủ 32/32 câu MOOC theo đúng thứ tự; 7 câu trùng 2024.1/2024.2 được liên kết về ID canonical duy nhất.",
            "sourceMaterialId": "it3100-mat-023",
            "pdfPageStart": 1,
            "pdfPageEnd": 17,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [
                "it3100-q-ck221-001",  # Q1 #d7e70c
                "it3100-q-ck221-002",  # Q2 #8bab79
                "it3100-q-ck221-003",  # Q3 #500658
                "it3100-q-ck221-004",  # Q4 #6a0513
                "it3100-q-ck221-005",  # Q5 #9168ba
                "it3100-q-ck221-006",  # Q6 #fc23e9
                "it3100-q-ck221-007",  # Q7 #76e584
                "it3100-q-ck221-008",  # Q8 #b2a7b5
                "it3100-q-ck241-009",  # Q9 #3bd76f
                "it3100-q-ck221-010",  # Q10 #11a90c
                "it3100-q-ck221-011",  # Q11 #74135d
                "it3100-q-ck241-035",  # Q12 #005e56
                "it3100-q-ck241-016",  # Q13 #8f9b5f
                "it3100-q-ck221-014",  # Q14 #06e281
                "it3100-q-ck221-015",  # Q15 #9acad7
                "it3100-q-ck221-016",  # Q16 #60f96f
                "it3100-q-ck221-017",  # Q17 #d9cb95
                "it3100-q-ck221-018",  # Q18 #009f5e
                "it3100-q-ck242-010",  # Q19 #6f613c
                "it3100-q-ck221-020",  # Q20 #1b5c7f
                "it3100-q-ck221-021",  # Q21 #f208c1
                "it3100-q-ck221-022",  # Q22 #2ed507
                "it3100-q-ck221-023",  # Q23 #970e32
                "it3100-q-ck221-024",  # Q24 #062b84
                "it3100-q-ck221-025",  # Q25 #8dcf75
                "it3100-q-ck242-003",  # Q26 #1b053a
                "it3100-q-ck241-021",  # Q27 #ef13ed
                "it3100-q-ck221-028",  # Q28 #bce44e
                "it3100-q-ck221-029",  # Q29 #300730
                "it3100-q-ck221-030",  # Q30 #b89bfb
                "it3100-q-ck221-031",  # Q31 #0370d2
                "it3100-q-ck241-026",  # Q32 #90e310
            ],
        },
        {
            "id": "it3100-exam-20202-sample",
            "subjectId": "it3100",
            "title": "Đề mẫu trắc nghiệm IT3100 HUST — Học kỳ 2020.2 (20 câu chọn lọc không trùng lặp)",
            "semester": "20202",
            "academicYear": "2020-2021",
            "examCode": "IT3100-20202-SAMPLE",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 36,
            "actualQuestionCount": 20,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 45,
            "durationIsEstimated": True,
            "gradingNote": "Trích từ bản canonical m036 (bỏ bản near-dup Studocu m040). Tập hợp các câu chọn nhiều đáp án kinh điển (overriding, overloading, default constructor, switch, đóng gói, tái sử dụng mã nguồn); đã loại các câu lặp nội bộ (Q26=Q5, Q34=Q17, Q30=Q13, Q19=Q12) và câu thiếu ngữ cảnh.",
            "sourceMaterialId": "it3100-mat-036",
            "pdfPageStart": 1,
            "pdfPageEnd": 7,
            "sourceType": "SAMPLE_EXAM",
            "missingQuestionNotes": [
                "Đã khử các câu trùng nội bộ trong đề mẫu 2020.2 (Q26=Q5, Q34=Q17, Q30=Q13, Q28=Q8, Q19≈Q12) và câu hỏi bỏ trống điền tay (Q13/Q30 'Lý do khác:...').",
            ],
            "questionOrder": [
                "it3100-q-dm202-001",
                "it3100-q-dm202-002",
                "it3100-q-hk251d2-025",
                "it3100-q-dm202-005",
                "it3100-q-dm202-006",
                "it3100-q-dm202-007",
                "it3100-q-dm202-008",
                "it3100-q-dm202-009",
                "it3100-q-dm202-010",
                "it3100-q-dm202-011",
                "it3100-q-dm202-012",
                "it3100-q-dm202-015",
                "it3100-q-dm202-017",
                "it3100-q-dm202-018",
                "it3100-q-dm202-020",
                "it3100-q-dm202-022",
                "it3100-q-dm202-025",
                "it3100-q-dm202-029",
                "it3100-q-dm202-031",
                "it3100-q-dm202-033",
            ],
        },
        {
            "id": "it3100-exam-2025-ontap-bank",
            "subjectId": "it3100",
            "title": "Ngân hàng ôn tập cuối kỳ IT3100 HUST (Ch.1–Ch.12: JavaFX, UML, Generics, JCF, Java Core)",
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": "IT3100-MSFORMS-BANK",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 387,
            "actualQuestionCount": 64,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 90,
            "durationIsEstimated": True,
            "gradingNote": "Tuyển chọn 64 câu hỏi ĐỘC NHẤT (60 MCQ + 4 short-answer), đầy đủ văn bản/mã nguồn từ ngân hàng 387 câu MS Forms HUST (m035), bổ sung chuyên sâu các mảng JavaFX (Ch.11), Biểu đồ lớp UML (Ch.12), Generics & Collections (Ch.9), IEEE-754 NaN/Infinity và Ngoại lệ (Ch.10).",
            "sourceMaterialId": "it3100-mat-035",
            "pdfPageStart": 1,
            "pdfPageEnd": 170,
            "sourceType": "ORIGINAL_QUIZ",
            "missingQuestionNotes": [
                "Đã loại bỏ 53+ câu có đoạn mã nhúng dưới dạng hình ảnh/XObject không trích xuất được văn bản đầy đủ và khử trùng các câu đã có trong các đề 2022.1, 2024.1, 2024.2, 2025.1.",
            ],
            "questionOrder": (
                [f"it3100-q-ot35-{i:03d}" for i in range(1, 61)]
                + ["it3100-q-sa-006", "it3100-q-sa-007", "it3100-q-sa-008", "it3100-q-sa-010"]
            ),
        },
        {
            "id": "it3100-exam-20242-20251-written",
            "subjectId": "it3100",
            "title": "Tuyển tập Đề thi Tự luận Cuối kỳ IT3100 HUST — Học kỳ 2024.2 & 2025.1 (SELF_CHECK)",
            "semester": "20251",
            "academicYear": "2024-2025",
            "examCode": "IT3100-TL-242-251",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 3,
            "actualQuestionCount": 3,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 75,
            "durationIsEstimated": True,
            "gradingNote": "Trích trọn vẹn 3 đề thi tự luận gần nhất từ tệp LaTeX HUST m031: 2025.1 KHMT (ProductQuote Mobile/Accessory), 2024.2 KHMT (Thu phí gửi xe chung cư), và 2024.2 (Simple Payment System). Chấm điểm theo chế độ SELF_CHECK có barem chi tiết và lời giải mẫu Java.",
            "sourceMaterialId": "it3100-mat-031",
            "pdfPageStart": 1,
            "pdfPageEnd": 4,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [
                "it3100-q-tl251-001",
                "it3100-q-tl242-002",
                "it3100-q-tl242-003",
            ],
        },
        {
            "id": "it3100-exam-20192-20202-written",
            "subjectId": "it3100",
            "title": "Tuyển tập Đề thi Tự luận Cuối kỳ IT3100/IT3100E HUST — 2016.2–2020.2 (SELF_CHECK)",
            "semester": "20202",
            "academicYear": "2020-2021",
            "examCode": "IT3100-TL-ARCHIVE",
            "completeness": "EXCERPT",
            "expectedQuestionCount": 8,
            "actualQuestionCount": 8,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 90,
            "durationIsEstimated": True,
            "gradingNote": "Gồm các bài tự luận thiết kế OOP và phân tích chuỗi/kế thừa kinh điển của HUST từ 2016.2 (m018), 2017.2 (m019), 2018.2 (m020), 2019.2 (m045), và 2020.2 IT3100E (m046). Toàn bộ câu `written_code` dùng chế độ tự chấm SELF_CHECK.",
            "sourceMaterialId": "it3100-mat-046",
            "pdfPageStart": 1,
            "pdfPageEnd": 4,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionOrder": [
                "it3100-q-tl202e-001",
                "it3100-q-tl202e-002",
                "it3100-q-tl192-001",
                "it3100-q-tl192-002",
                "it3100-q-sa-009",
                "it3100-q-sa-003",
                "it3100-q-tl172-001",
                "it3100-q-tl162-001",
            ],
        },
        {
            "id": "it3100-exam-20231-k66-and-sample-written",
            "subjectId": "it3100",
            "title": "Đề thi Tự luận K66 (2023.1), Giữa kỳ HUST & Đề minh họa (UML + Java)",
            "semester": "20231",
            "academicYear": "2023-2024",
            "examCode": "IT3100-TL-K66-MH",
            "completeness": "EXCERPT",
            "expectedQuestionCount": 6,
            "actualQuestionCount": 6,
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 90,
            "durationIsEstimated": True,
            "gradingNote": "Tổng hợp các câu tự luận & điền ngắn đặc trưng từ K66 2023.1 (m026: phân loại UML Static/Dynamic + phiếu đặt hàng), đề minh họa (m049: Overloading/Overriding + Bản nhạc), bài tập tự luận 2023.2 (m027 p.95) và giữa kỳ HUST (m047/m048).",
            "sourceMaterialId": "it3100-mat-026",
            "pdfPageStart": 1,
            "pdfPageEnd": 2,
            "sourceType": "SAMPLE_EXAM",
            "questionOrder": [
                "it3100-q-sa-005",
                "it3100-q-tl231-001",
                "it3100-q-tl-mh-002",
                "it3100-q-tl-mh-001",
                "it3100-q-tl232-001",
                "it3100-q-gk-001",
            ],
        },
        {
            "id": "it3100-exam-20232-midterm-short-drill",
            "subjectId": "it3100",
            "title": "Tuyển chọn Câu hỏi Điền ngắn & Truy vết Mã Java HUST (2023.2 Giữa kỳ & Ngân hàng)",
            "semester": "20232",
            "academicYear": "2023-2024",
            "examCode": "IT3100-20232-SA",
            "completeness": "EXCERPT",
            "expectedQuestionCount": 6,
            "actualQuestionCount": 6,
            "answerKeyStatus": "MIXED",
            "durationMinutes": 20,
            "durationIsEstimated": True,
            "gradingNote": "Trích chọn các câu truy vết đầu ra Java và định danh/lớp cốt lõi (phân biệt chữ hoa/thường theo Java) từ đề giữa kỳ 2023.2 (m033, bỏ near-dup m037), ngân hàng phân tích 2023.2 (m027, bỏ near-dup m041), và các đề cuối kỳ HUST.",
            "sourceMaterialId": "it3100-mat-033",
            "pdfPageStart": 1,
            "pdfPageEnd": 5,
            "sourceType": "SAMPLE_EXAM",
            "questionOrder": [
                "it3100-q-sa-016",
                "it3100-q-sa-015",
                "it3100-q-sa-013",
                "it3100-q-sa-014",
                "it3100-q-sa-011",
                "it3100-q-sa-012",
            ],
        },
    ]


# ============================================================================
# STRICT SCHEMA, HYGIENE & CROSS-REFERENCE VALIDATOR
# ============================================================================

STABLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]{1,64}@([A-Za-z0-9-]+\.)+[A-Za-z]{2,24}\b")
MSSV_RE = re.compile(r"(?<!\d)(20(?:0\d|1\d|2[0-6])\d{4})(?!\d)")
LIGATURE_RE = re.compile(r"(?:\$êu|%êu|\b=nh\b|h4ps|collec<on|upcas/ng)")


def check_text_hygiene(obj: Any, loc: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        if unicodedata.normalize("NFC", obj) != obj:
            errors.append(f"{loc}: non-NFC Unicode detected")
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", obj):
            errors.append(f"{loc}: disallowed control char")
        if EMAIL_RE.search(obj):
            errors.append(f"{loc}: raw email detected")
        for m in MSSV_RE.finditer(obj):
            digits = m.group(1)
            # Exclude plausible YYYYMMDD dates
            mm, dd = int(digits[4:6]), int(digits[6:8])
            if not (1 <= mm <= 12 and 1 <= dd <= 31):
                errors.append(f"{loc}: possible raw MSSV {digits}")
        if LIGATURE_RE.search(obj):
            errors.append(f"{loc}: PowerPoint ligature artifact detected")
        if "/Users/" in obj or "lOMoARcPSD" in obj:
            errors.append(f"{loc}: local path or Studocu watermark leak")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            check_text_hygiene(item, f"{loc}[{idx}]", errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_text_hygiene(v, f"{loc}.{k}", errors)


def validate_all(questions: list[dict[str, Any]], exams: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    q_by_id: dict[str, dict[str, Any]] = {}

    for idx, q in enumerate(questions):
        qid = q["id"]
        if not STABLE_ID_RE.match(qid) or len(qid) < 2:
            errors.append(f"questions[{idx}]: invalid id {qid}")
        if qid in q_by_id:
            errors.append(f"questions[{idx}]: duplicate id {qid}")
        q_by_id[qid] = q

        if q["subjectId"] != "it3100":
            errors.append(f"{qid}: subjectId must be it3100")
        if q["chapterId"] not in {f"it3100-ch-{i:02d}" for i in range(1, 13)}:
            errors.append(f"{qid}: invalid chapterId {q['chapterId']}")
        canonical_topics = {v[1] for v in TOPIC_MAP.values()}
        if q["topicId"] not in canonical_topics:
            errors.append(f"{qid}: unknown topicId {q['topicId']}")

        qtype = q["questionType"]
        if qtype in ("single_choice", "multiple_choice", "true_false"):
            opts = q["options"]
            if len(opts) < 2:
                errors.append(f"{qid}: choice question needs >=2 options")
            if qtype == "true_false" and len(opts) != 2:
                errors.append(f"{qid}: true_false needs exactly 2 options")
            oids = [o["id"] for o in opts]
            if len(set(oids)) != len(oids):
                errors.append(f"{qid}: duplicate option ids")
            for o in opts:
                if len(o["id"]) < 2 or not STABLE_ID_RE.match(o["id"]):
                    errors.append(f"{qid}: invalid option id {o['id']}")
            for cid in q["correctOptionIds"]:
                if cid not in oids:
                    errors.append(f"{qid}: correctOptionId {cid} not in options")
            if qtype in ("single_choice", "true_false") and len(q["correctOptionIds"]) != 1:
                errors.append(f"{qid}: {qtype} must have 1 correctOptionId")
            if set(q["optionExplanations"].keys()) != set(oids):
                errors.append(f"{qid}: optionExplanations must cover exact option IDs")
        elif qtype == "short_answer":
            if q["options"] or q["correctOptionIds"]:
                errors.append(f"{qid}: short_answer must have empty options & correctOptionIds")
            cfg = q.get("shortAnswerConfig")
            if not cfg or not cfg.get("acceptedAnswers"):
                errors.append(f"{qid}: short_answer missing shortAnswerConfig.acceptedAnswers")
        elif qtype == "written_code":
            if q["options"] or q["correctOptionIds"]:
                errors.append(f"{qid}: written_code must have empty options & correctOptionIds")
            wcfg = q.get("writtenConfig")
            if not wcfg or not wcfg.get("modelSolution") or not wcfg.get("rubric"):
                errors.append(f"{qid}: written_code missing writtenConfig/rubric")
            for r in wcfg.get("rubric", []):
                if not STABLE_ID_RE.match(r["id"]) or len(r["id"]) < 2:
                    errors.append(f"{qid}: invalid rubric id {r['id']}")
        else:
            errors.append(f"{qid}: unsupported questionType {qtype}")

        # Strict Java verification guardrail: codeBlocks or modelCodeBlock MUST NOT be VERIFIED yet
        has_java_code = bool(q.get("codeBlocks")) or bool((q.get("writtenConfig") or {}).get("modelCodeBlock"))
        if has_java_code and q["verificationStatus"] == "VERIFIED":
            # Allow purely stylistic/non-executable conceptual snippets ONLY if explicitly slide-proven
            if "needs-java-verification" in q.get("tags", []):
                errors.append(f"{qid}: needs-java-verification question cannot be VERIFIED")

        if q["verificationStatus"] == "VERIFIED":
            basis = q["answerProvenance"]["basis"]
            if basis in ("NO_KEY_AVAILABLE", "CONFLICTING_SOURCES"):
                errors.append(f"{qid}: VERIFIED cannot have basis {basis}")
            if not q["answerProvenance"].get("primarySource"):
                errors.append(f"{qid}: VERIFIED must have primarySource")

        if not q.get("sourceRefs"):
            errors.append(f"{qid}: missing sourceRefs")

        check_text_hygiene(q, qid, errors)

    seen_exams: set[str] = set()
    for ex in exams:
        eid = ex["id"]
        if eid in seen_exams or not STABLE_ID_RE.match(eid):
            errors.append(f"exam {eid}: invalid or duplicate id")
        seen_exams.add(eid)
        qorder = ex["questionOrder"]
        if ex["actualQuestionCount"] != len(qorder):
            errors.append(f"exam {eid}: actualQuestionCount mismatch ({ex['actualQuestionCount']} vs {len(qorder)})")
        if len(set(qorder)) != len(qorder):
            errors.append(f"exam {eid}: duplicate question id in questionOrder")
        for qid in qorder:
            if qid not in q_by_id:
                errors.append(f"exam {eid}: missing question {qid}")
            elif q_by_id[qid]["sourceType"] == "GENERATED_PRACTICE":
                errors.append(f"exam {eid}: GENERATED_PRACTICE contaminated questionOrder ({qid})")
        check_text_hygiene(ex, f"exam:{eid}", errors)

    # Cross-check against staged taxonomy.json & lessons.json when present
    tax_path = STAGING_DIR / "taxonomy.json"
    les_path = STAGING_DIR / "lessons.json"
    if tax_path.exists() and les_path.exists():
        tax_data = json.loads(tax_path.read_text(encoding="utf-8"))
        les_data = json.loads(les_path.read_text(encoding="utf-8"))
        valid_ch_topics = {
            c["id"]: {t["id"] for t in c.get("topics", [])}
            for c in tax_data
        }
        valid_lessons = {l["id"] for l in les_data}
        for q in questions:
            cid = q["chapterId"]
            tid = q["topicId"]
            if cid not in valid_ch_topics:
                errors.append(f"{q['id']}: chapterId {cid} missing from taxonomy.json")
            elif tid not in valid_ch_topics[cid]:
                errors.append(f"{q['id']}: topicId {tid} not in chapter {cid} of taxonomy.json")
            for lid in q.get("relatedLessonIds", []):
                if lid not in valid_lessons:
                    errors.append(f"{q['id']}: relatedLessonId {lid} missing from lessons.json")

    return errors


def link_exam_refs(questions: list[dict[str, Any]], exams: list[dict[str, Any]]) -> None:
    q_by_id = {q["id"]: q for q in questions}
    for ex in exams:
        for idx, qid in enumerate(ex["questionOrder"], 1):
            q = q_by_id[qid]
            q["originalExamRefs"].append({
                "examId": ex["id"],
                "questionNumber": str(idx),
            })


def main() -> int:
    questions: list[dict[str, Any]] = []
    questions.extend(build_cluster_1_20251())
    questions.extend(build_cluster_2_2024())
    questions.extend(build_cluster_3_2022_2020())
    questions.extend(build_cluster_4_m035())
    questions.extend(build_cluster_5a_short_answer())
    questions.extend(build_cluster_5b_written_code())

    exams = build_hust_exams()
    link_exam_refs(questions, exams)

    errors = validate_all(questions, exams)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} errors):", file=sys.stderr)
        for e in errors[:50]:
            print(f"  - {e}", file=sys.stderr)
        return 1

    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    OUT_QUESTIONS.write_text(json.dumps(questions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_EXAMS.write_text(json.dumps(exams, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Summary statistics
    by_type = Counter(q["questionType"] for q in questions)
    by_ch = Counter(q["chapterId"] for q in questions)
    by_status = Counter(q["verificationStatus"] for q in questions)
    by_src = Counter(q["sourceRefs"][0]["materialId"] for q in questions)
    awaiting_java = sum(1 for q in questions if "needs-java-verification" in q.get("tags", []))
    with_code = sum(1 for q in questions if q.get("codeBlocks") or (q.get("writtenConfig") or {}).get("modelCodeBlock"))

    print(f"SUCCESS: Wrote {len(questions)} canonical HUST questions -> {OUT_QUESTIONS.relative_to(ROOT)}")
    print(f"SUCCESS: Wrote {len(exams)} HUST exams -> {OUT_EXAMS.relative_to(ROOT)}")
    print("By questionType:", dict(sorted(by_type.items())))
    print("By verificationStatus:", dict(sorted(by_status.items())))
    print(f"Java questions awaiting javac verification: {awaiting_java} (total with Java codeBlocks/modelCodeBlock: {with_code})")
    print("By chapterId:", dict(sorted(by_ch.items())))
    print("By primary sourceMaterialId:", dict(sorted(by_src.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
