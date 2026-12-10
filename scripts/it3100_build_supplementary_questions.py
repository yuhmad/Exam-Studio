#!/opt/anaconda3/bin/python3
"""
Exam Studio v1.3.0 — IT3100 Supplementary Question & Exam Staging Builder

Extracts and curates Java OOP supplementary questions from:
  1. External University Java Materials (clearly tagged `external_university`):
     - PTIT INT1332 (`it3100-mat-044`, 100q with answer key)
     - TDTU (`it3100-mat-051`, 40q raw -> 31 unique Java OOP questions; 3 C++ & 3 dup excluded)
     - UET-VNU INT2204 (`it3100-mat-053`, `054`, `055`, `056`, 4 exam papers)
     - HCMUT / BKHCM (`it3100-mat-050`, 5 readable OCR sample pages)
  2. HUST Java Exercise Deck (clearly tagged `slide_exercise` / `HUST-Exercises`,
     distinct from HUST past exams):
     - `it3100-mat-016` (58p HUST SoICT lecturer practice & review slide deck)

STRICT EXCLUSIONS:
  - `it3100-mat-052` (UIT VNU-HCM C++ material) is COMPLETELY EXCLUDED.
  - C++ questions inside `it3100-mat-051` (Q24, Q35, Q36) are COMPLETELY EXCLUDED.
  - Raw PII (emails, Studocu downloaders, MSSV) is strictly forbidden and checked.

Outputs (staging):
  - `.extracted/it3100/staging/supplementary_questions.json`
  - `.extracted/it3100/staging/supplementary_exams.json`
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EXTRACTED_DIR = ROOT / ".extracted" / "it3100"
STAGING_DIR = EXTRACTED_DIR / "staging"
OUT_QUESTIONS = STAGING_DIR / "supplementary_questions.json"
OUT_EXAMS = STAGING_DIR / "supplementary_exams.json"

VERIFIED_AT = "2026-12-10"
VERIFIED_BY = "supp-content-engineer"
CONTENT_VERSION = "1.3.0-staging"

EXCLUDED_MATERIAL_IDS = {"it3100-mat-052"}

VALID_CHAPTERS = {f"it3100-ch-{i:02d}" for i in range(1, 13)}
STABLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PII_PATTERNS = [
    re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.(?:com|org|edu))[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"Downloaded by", re.IGNORECASE),
    re.compile(r"lOMoARcPSD", re.IGNORECASE),
    re.compile(r"REDACTED_STUDOCU", re.IGNORECASE),
]

# Chapter -> default HUST official slide materialId
CHAPTER_SLIDE_MAP = {f"it3100-ch-{i:02d}": f"it3100-mat-{i:03d}" for i in range(1, 13)}

# Canonical topicId mapping aligned 1-to-1 with `.extracted/it3100/staging/taxonomy.json`
CANONICAL_TOPIC_MAP = {
    "it3100-tp-oop-overview": "it3100-tp-oop-fundamentals",
    "it3100-tp-class-object-interaction": "it3100-tp-oop-fundamentals",
    "it3100-tp-java-platform-jvm": "it3100-tp-java-platform",
    "it3100-tp-java-syntax-identifiers": "it3100-tp-java-syntax-types",
    "it3100-tp-operators-casting-control": "it3100-tp-operators-control-flow",
    "it3100-tp-uml-basics": "it3100-tp-uml-intro",
    "it3100-tp-abstraction-encapsulation": "it3100-tp-abstraction-class",
    "it3100-tp-access-modifiers-packages": "it3100-tp-encapsulation-access",
    "it3100-tp-constructors-this": "it3100-tp-constructors-this",
    "it3100-tp-memory-equals-gc": "it3100-tp-memory-comparison",
    "it3100-tp-method-overloading": "it3100-tp-overloading-this-chaining",
    "it3100-tp-static-final-members": "it3100-tp-static-final-members",
    "it3100-tp-parameter-passing-utilities": "it3100-tp-java-utility-classes",
    "it3100-tp-aggregation-composition": "it3100-tp-reusability-aggregation",
    "it3100-tp-inheritance-super": "it3100-tp-inheritance-object-access",
    "it3100-tp-method-overriding-final": "it3100-tp-overriding-final",
    "it3100-tp-abstract-class-interface": "it3100-tp-abstract-class",
    "it3100-tp-upcasting-downcasting": "it3100-tp-upcasting-downcasting",
    "it3100-tp-dynamic-binding-polymorphism": "it3100-tp-binding-polymorphism",
    "it3100-tp-generics-wildcards": "it3100-tp-generics-wildcards",
    "it3100-tp-collections-framework": "it3100-tp-collections-framework",
    "it3100-tp-exception-hierarchy": "it3100-tp-exception-hierarchy",
    "it3100-tp-try-catch-finally-throws": "it3100-tp-try-catch-finally",
    "it3100-tp-ooad-class-diagram": "it3100-tp-ooad-class-diagram",
}

CHAPTER_DEFAULT_LESSON = {
    "it3100-ch-01": "it3100-les-01-oop-overview",
    "it3100-ch-02": "it3100-les-02-java-basics-uml",
    "it3100-ch-03": "it3100-les-03-abstraction-encapsulation",
    "it3100-ch-04": "it3100-les-04-object-lifecycle",
    "it3100-ch-05": "it3100-les-05-class-techniques",
    "it3100-ch-06": "it3100-les-06-aggregation-inheritance",
    "it3100-ch-07": "it3100-les-07-inheritance-techniques",
    "it3100-ch-08": "it3100-les-08-polymorphism",
    "it3100-ch-09": "it3100-les-09-generics-collections",
    "it3100-ch-10": "it3100-les-10-exceptions",
    "it3100-ch-11": "it3100-les-11-javafx-gui",
    "it3100-ch-12": "it3100-les-12-ooad-class-diagram",
}


def resolve_canonical_topic(raw_topic: str, stem_text: str = "") -> str:
    lower = stem_text.lower()
    if raw_topic == "it3100-tp-abstract-class-interface":
        if any(k in lower for k in ("interface", "giao diện", "implements", "runnable", "max_conn")):
            return "it3100-tp-interface-multiple-inheritance"
        return "it3100-tp-abstract-class"
    if raw_topic == "it3100-tp-inheritance-super":
        if any(k in lower for k in ("super(", "constructor", "khởi tạo", "this(")):
            return "it3100-tp-constructor-chaining-super"
        return "it3100-tp-inheritance-object-access"
    if raw_topic == "it3100-tp-try-catch-finally-throws":
        if any(k in lower for k in ("throw ", "throws", "tùy chỉnh", "tự định nghĩa", "myexception")):
            return "it3100-tp-throw-throws-custom"
        return "it3100-tp-try-catch-finally"
    if raw_topic == "it3100-tp-parameter-passing-utilities":
        if any(k in lower for k in ("tham số", "tham chiếu", "varargs")):
            return "it3100-tp-parameter-passing-varargs"
        return "it3100-tp-java-utility-classes"
    if raw_topic == "it3100-tp-ooad-class-diagram":
        if any(k in lower for k in ("thoi", "aggregation", "composition", "association", "dependency", "quan hệ")):
            return "it3100-tp-uml-class-relationships"
        return "it3100-tp-ooad-class-diagram"
    if raw_topic == "it3100-tp-abstraction-encapsulation":
        if any(k in lower for k in ("đóng gói", "encapsulation", "che giấu")):
            return "it3100-tp-encapsulation-access"
        return "it3100-tp-abstraction-class"
    return CANONICAL_TOPIC_MAP.get(raw_topic, raw_topic)


def opt_id(letter: str) -> str:
    return f"opt-{letter.lower()}"


def make_options(pairs: list[tuple[str, str]]) -> list[dict[str, str]]:
    return [{"id": opt_id(lbl), "label": lbl.upper(), "text": txt.strip()} for lbl, txt in pairs]


def make_code_block(code: str, filename: str | None = None, caption: str | None = None,
                    highlight_lines: list[int] | None = None) -> dict[str, Any]:
    cb: dict[str, Any] = {
        "language": "java",
        "code": code.strip("\n"),
        "showLineNumbers": True,
    }
    if filename:
        cb["filename"] = filename
    if caption:
        cb["caption"] = caption
    if highlight_lines:
        cb["highlightLines"] = highlight_lines
    return cb


def make_question(
    *,
    qid: str,
    chapter_id: str,
    topic_id: str,
    extra_topic_ids: list[str] | None = None,
    question_type: str,
    stem: str,
    options: list[dict[str, str]],
    correct_option_ids: list[str],
    verification_status: str,
    answer_basis: str,
    verification_notes: str,
    source_institution: str,
    supplementary_source_type: str,
    material_id: str,
    pdf_page: int,
    orig_qnum: str,
    evidence_type: str = "EXAM_PAPER",
    hust_slide_ref: tuple[str, int, str] | None = None,
    extra_source_refs: list[dict[str, Any]] | None = None,
    explanation_summary: str,
    correct_reasoning: str,
    calculation_steps: list[str] | None = None,
    common_pitfalls: list[str] | None = None,
    key_takeaway: str | None = None,
    option_explanations: dict[str, str] | None = None,
    hints: list[tuple[int, str, str]] | None = None,
    difficulty: str = "STANDARD",
    code_blocks: list[dict[str, Any]] | None = None,
    capabilities: list[str] | None = None,
    short_answer_config: dict[str, Any] | None = None,
    written_config: dict[str, Any] | None = None,
    competing_answers: list[dict[str, Any]] | None = None,
    exam_ref: tuple[str, str] | None = None,
    extra_tags: list[str] | None = None,
    needs_java_verification: bool = False,
    disable_option_shuffle: bool = False,
) -> dict[str, Any]:
    assert material_id not in EXCLUDED_MATERIAL_IDS, f"Forbidden material {material_id}"
    assert chapter_id in VALID_CHAPTERS, f"Invalid chapter {chapter_id}"

    source_refs: list[dict[str, Any]] = [
        {
            "materialId": material_id,
            "pdfPage": pdf_page,
            "originalQuestionNumber": orig_qnum,
            "evidenceType": evidence_type,
        }
    ]
    primary_source: dict[str, Any] = source_refs[0]

    if hust_slide_ref is not None:
        s_mid, s_page, s_sec = hust_slide_ref
        slide_ref = {
            "materialId": s_mid,
            "pdfPage": s_page,
            "section": s_sec,
            "evidenceType": "SLIDE",
        }
        source_refs.append(slide_ref)
        if verification_status == "VERIFIED":
            primary_source = slide_ref

    if extra_source_refs:
        source_refs.extend(extra_source_refs)

    provenance: dict[str, Any] = {
        "basis": answer_basis,
        "primarySource": primary_source,
        "verifiedBy": VERIFIED_BY,
        "verifiedAt": VERIFIED_AT,
        "verificationNotes": verification_notes,
        "scriptVerified": False,
    }
    if competing_answers:
        provenance["competingAnswers"] = competing_answers

    explanation: dict[str, Any] = {
        "summary": explanation_summary.strip(),
        "correctReasoning": correct_reasoning.strip(),
    }
    if calculation_steps:
        explanation["calculationSteps"] = [s.strip() for s in calculation_steps]
    if common_pitfalls:
        explanation["commonPitfalls"] = [s.strip() for s in common_pitfalls]
    if key_takeaway:
        explanation["keyTakeaway"] = key_takeaway.strip()

    hint_objs = [
        {"level": lvl, "title": title.strip(), "content": content.strip()}
        for (lvl, title, content) in (hints or [])
    ]

    inst_slug = source_institution.lower().replace("_", "-")
    tags = [
        "external-university" if supplementary_source_type == "external_university" else "slide-exercise",
        f"institution:{inst_slug}",
    ]
    if supplementary_source_type == "slide_exercise":
        tags.append("hust-exercise-deck")
    if code_blocks:
        tags.append("java-code")
    if needs_java_verification:
        tags.append("needs-javac-verification")
    if extra_tags:
        for t in extra_tags:
            if t not in tags:
                tags.append(t)

    canon_topic = resolve_canonical_topic(topic_id, stem)
    canon_extras = [resolve_canonical_topic(t, stem) for t in (extra_topic_ids or [])]
    topic_ids = [canon_topic] + [t for t in canon_extras if t != canon_topic]

    related_lessons = [CHAPTER_DEFAULT_LESSON[chapter_id]]
    if code_blocks or needs_java_verification:
        related_lessons.append("it3100-les-13-java-traps")

    q: dict[str, Any] = {
        "id": qid,
        "subjectId": "it3100",
        "chapterId": chapter_id,
        "topicId": canon_topic,
        "topicIds": topic_ids,
        "questionType": question_type,
        "stem": stem.strip(),
        "options": options,
        "correctOptionIds": correct_option_ids,
        "verificationStatus": verification_status,
        "answerProvenance": provenance,
        "explanation": explanation,
        "optionExplanations": option_explanations or {},
        "hints": hint_objs,
        "difficulty": difficulty,
        "sourceType": "ORIGINAL_OTHER_SOURCE",
        "supplementarySourceType": supplementary_source_type,
        "sourceInstitution": source_institution,
        "needsJavaVerification": needs_java_verification,
        "sourceRefs": source_refs,
        "relatedLessonIds": related_lessons,
        "figureRefs": [],
        "originalExamRefs": (
            [{"examId": exam_ref[0], "questionNumber": exam_ref[1]}] if exam_ref else []
        ),
        "tags": tags,
        "contentVersion": CONTENT_VERSION,
        "answerContractVersion": 1,
    }

    if code_blocks:
        q["codeBlocks"] = code_blocks
        q["codeBlock"] = code_blocks[0]
    if capabilities:
        q["capabilities"] = capabilities
    if short_answer_config:
        q["shortAnswerConfig"] = short_answer_config
    if written_config:
        q["writtenConfig"] = written_config
    if disable_option_shuffle:
        q["disableOptionShuffle"] = True

    return q


# =============================================================================
# 1. PTIT INT1332 (`it3100-mat-044`, 100 Java OOP MCQ with complete 1-100 key)
# =============================================================================

# Curated metadata for every PTIT question 1..100:
# (chapter, topic, difficulty, hust_slide_ref_or_None, is_java_code, summary, reasoning, takeaway)
PTIT_CURATION: dict[int, dict[str, Any]] = {
    1: {
        "ch": "it3100-ch-01", "tp": "it3100-tp-oop-overview", "diff": "FOUNDATION",
        "slide": ("it3100-mat-001", 6, "Lập trình hướng cấu trúc vs Hướng đối tượng"),
        "sum": "Thiết kế Top-down (phân rã bài toán lớn thành các hàm/bài toán con) là đặc trưng của Lập trình Hướng cấu trúc.",
        "rea": "Lập trình hướng cấu trúc (Structured/Procedural Programming) tiếp cận từ trên xuống theo chức năng (hàm), tách rời dữ liệu và xử lý; ngược lại OOP mô hình hóa theo các đối tượng kết hợp trạng thái và hành vi.",
        "tip": "Nhớ cặp đối lập: Top-down theo chức năng = Hướng cấu trúc; mô hình hóa thực thể/đối tượng = OOP.",
    },
    2: {
        "ch": "it3100-ch-01", "tp": "it3100-tp-oop-overview", "diff": "FOUNDATION",
        "slide": ("it3100-mat-001", 6, "Lập trình hướng cấu trúc"),
        "sum": "Công thức 'Chương trình = Cấu trúc dữ liệu + Giải thuật' (Niklaus Wirth) mô tả Lập trình Hướng cấu trúc.",
        "rea": "Trong lập trình hướng cấu trúc, dữ liệu và hàm xử lý được thiết kế tách biệt nhau. Trong OOP, chương trình là tập các đối tượng tương tác với nhau qua thông điệp.",
        "tip": "Hướng cấu trúc tách rời Data + Algorithm; OOP đóng gói Data + Method trong Object.",
    },
    3: {
        "ch": "it3100-ch-01", "tp": "it3100-tp-oop-overview", "diff": "FOUNDATION",
        "slide": ("it3100-mat-001", 7, "Hạn chế lập trình hướng cấu trúc"),
        "sum": "Nhược điểm lớn nhất của Lập trình Hướng cấu trúc ở quy mô lớn là khó tái sử dụng mã nguồn và khó bảo trì.",
        "rea": "Khi cấu trúc dữ liệu thay đổi, nhiều hàm phụ thuộc trực tiếp vào dữ liệu đó phải sửa theo (khớp nối chặt), làm tăng chi phí bảo trì và giảm khả năng tái sử dụng.",
        "tip": "OOP khắc phục bằng Đóng gói, Kế thừa và Đa hình giúp tăng tái sử dụng và dễ bảo trì.",
    },
    4: {
        "ch": "it3100-ch-01", "tp": "it3100-tp-java-platform-jvm", "diff": "FOUNDATION",
        "slide": ("it3100-mat-001", 34, "Máy ảo Java (JVM)"),
        "sum": "JVM vừa cung cấp môi trường thực thi bytecode đa nền tảng vừa quản lý bộ nhớ và thu gom rác tự động (Cả B và C).",
        "rea": "Trình biên dịch `javac` dịch `.java` thành bytecode `.class`; JVM đảm nhận thực thi bytecode đó trên từng hệ điều hành (Write Once, Run Anywhere) đồng thời quản lý Heap và Garbage Collector.",
        "tip": "Phân biệt rõ: `javac` biên dịch `.java` -> `.class`; JVM thực thi `.class` và chạy Garbage Collector.",
    },
    5: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": ("it3100-mat-002", 22, "Kiểu dữ liệu nguyên thủy trong Java"),
        "sum": "`String` KHÔNG phải kiểu nguyên thủy mà là một lớp (reference type) thuộc gói `java.lang`.",
        "rea": "Java có đúng 8 kiểu nguyên thủy (primitive): `byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean`. `String` viết hoa chữ cái đầu và là kiểu tham chiếu đối tượng.",
        "tip": "Ghi nhớ 8 kiểu nguyên thủy đều viết thường; `String` là class (kiểu tham chiếu).",
    },
    6: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": ("it3100-mat-002", 9, "Quy ước đặt tên định danh và lớp"),
        "sum": "Tên lớp trong Java theo quy ước chuẩn PascalCase (viết hoa chữ cái đầu mỗi từ, ví dụ `StudentManager`).",
        "rea": "Quy ước đặt tên Java: lớp/interface dùng PascalCase (`MyClass`), biến/phương thức dùng camelCase (`getName`), hằng số dùng `UPPER_SNAKE_CASE`. Định danh không được bắt đầu bằng chữ số.",
        "tip": "Class = PascalCase; method/variable = camelCase; constant = UPPER_SNAKE_CASE.",
    },
    7: {
        "ch": "it3100-ch-01", "tp": "it3100-tp-class-object-interaction", "diff": "FOUNDATION",
        "slide": ("it3100-mat-001", 13, "Khái niệm đối tượng"),
        "sum": "Ba yếu tố xác định một đối tượng là Định danh (Identity), Trạng thái (State) và Hành vi (Behavior).",
        "rea": "Mỗi đối tượng có một định danh duy nhất phân biệt với các đối tượng khác, trạng thái được lưu trong các thuộc tính (fields) và hành vi được cài đặt bởi các phương thức (methods).",
        "tip": "3 đặc trưng kinh điển của Object: Identity – State – Behavior.",
    },
    8: {
        "ch": "it3100-ch-03", "tp": "it3100-tp-abstraction-encapsulation", "diff": "FOUNDATION",
        "slide": ("it3100-mat-003", 35, "Đóng gói (Encapsulation) và Che giấu dữ liệu"),
        "sum": "Che giấu chi tiết cài đặt bên trong và chỉ cung cấp giao diện công khai để tương tác là Đóng gói (Encapsulation) & Che giấu thông tin.",
        "rea": "Đóng gói gom dữ liệu và phương thức vào cùng một lớp, ẩn thuộc tính bằng `private` và kiểm soát truy cập thông qua các phương thức công khai (`getter`/`setter`).",
        "tip": "Che giấu chi tiết cài đặt = Encapsulation; lọc bỏ chi tiết ít quan trọng để mô hình hóa = Abstraction.",
    },
    9: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-constructors-this", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 6, "Phương thức khởi tạo (Constructor)"),
        "sum": "Constructor (phương thức xây dựng) là phương thức đặc biệt tự động được gọi khi khởi tạo đối tượng bằng toán tử `new`.",
        "rea": "Constructor có tên trùng tên lớp, không có kiểu trả về (kể cả `void`), dùng để thiết lập trạng thái ban đầu cho thuộc tính của đối tượng mới tạo.",
        "tip": "Luôn nhớ constructor không khai báo kiểu trả về và chạy ngay khi `new ClassName(...)`.",
    },
    10: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 27, "Sử dụng biến tham chiếu null"),
        "sum": "Gọi phương thức trên biến tham chiếu đang mang giá trị `null` sẽ ném ra `NullPointerException` lúc chạy (runtime).",
        "rea": "Trình biên dịch chỉ kiểm tra kiểu khai báo của biến nên không báo lỗi biên dịch; khi chạy, JVM không tìm thấy đối tượng nào trên Heap để gửi thông điệp nên ném `NullPointerException`.",
        "tip": "Luôn kiểm tra `obj != null` trước khi gọi phương thức đối tượng nếu tham chiếu có thể là `null`.",
    },
    11: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-constructors-this", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 29, "Tự tham chiếu this"),
        "sum": "Từ khóa `this` trong phương thức thể hiện (instance method) hoặc constructor tham chiếu tới chính đối tượng hiện tại.",
        "rea": "`this` giúp phân biệt thuộc tính đối tượng với tham số trùng tên (`this.x = x`), gọi constructor khác cùng lớp (`this(...)`), hoặc truyền chính đối tượng hiện tại làm đối số.",
        "tip": "`this` trỏ về đối tượng hiện tại; không thể dùng `this` trong ngữ cảnh `static`.",
    },
    12: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-constructors-this", "diff": "STANDARD",
        "slide": ("it3100-mat-004", 29, "Bẫy trùng tên tham số thiếu this"),
        "java": True,
        "code": """public class Car {
    String model;

    public Car(String model) {
        model = model; // Tham số tự gán cho chính nó!
    }

    public static void main(String[] args) {
        Car myCar = new Car("Ford");
        System.out.println(myCar.model);
    }
}""",
        "sum": "Chương trình in ra `null` vì `model = model;` chỉ gán tham số cục bộ cho chính nó, thuộc tính `this.model` vẫn giữ giá trị mặc định `null`.",
        "rea": "Do tham số `model` che khuất (shadowing) thuộc tính `String model` của lớp, lệnh `model = model;` không cập nhật thuộc tính đối tượng. Thuộc tính kiểu tham chiếu `String` được khởi tạo mặc định là `null`.",
        "tip": "Khi tham số trùng tên thuộc tính, bắt buộc phải viết `this.model = model;`.",
    },
    13: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-constructors-this", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 29, "Tự tham chiếu this"),
        "java": True,
        "stem_override": "Xét đoạn mã Java bị lỗi che khuất biến (variable shadowing) sau đây. Để sửa dòng `model = model;` sao cho `myCar.model` nhận đúng giá trị `\"Ford\"`, ta nên viết như thế nào?",
        "code": """public class Car {
    String model;

    public Car(String model) {
        model = model; // Cần sửa dòng này
    }
}""",
        "sum": "Sửa thành `this.model = model;` để gán giá trị tham số `model` cho thuộc tính `model` của đối tượng hiện tại.",
        "rea": "`this.model` trỏ tới thuộc tính thể hiện (instance field) của đối tượng `Car`, còn `model` bên vế phải là tham số truyền vào constructor.",
        "tip": "`super.model` dùng cho lớp cha, `Car.model` chỉ hợp lệ nếu `model` là biến `static`.",
    },
    14: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 44, "Bộ thu gom rác (Garbage Collector)"),
        "sum": "Garbage Collector tự động giải phóng bộ nhớ của những đối tượng không còn bất kỳ biến tham chiếu nào trỏ tới (unreachable).",
        "rea": "Một biến gán `null` chỉ làm giảm một tham chiếu; đối tượng chỉ đủ điều kiện thu gom rác khi KHÔNG còn biến tham chiếu sống nào trỏ tới nó nữa.",
        "tip": "Điều kiện để GC thu hồi đối tượng: không còn đường tham chiếu nào từ chương trình tới đối tượng trên Heap.",
    },
    15: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-constructors-this", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 13, "Constructor mặc định"),
        "sum": "Nếu lớp không định nghĩa bất kỳ constructor nào, trình biên dịch Java tự động cung cấp một constructor mặc định không tham số.",
        "rea": "Constructor mặc định khởi tạo các thuộc tính về giá trị mặc định (`0`, `false`, `null`). Lưu ý: ngay khi bạn tự khai báo ít nhất 1 constructor có tham số, trình biên dịch sẽ KHÔNG tạo constructor mặc định nữa.",
        "tip": "Chỉ khi lớp KHÔNG có constructor nào do lập trình viên viết thì Java mới tự sinh default constructor.",
    },
    16: {
        "ch": "it3100-ch-06", "tp": "it3100-tp-inheritance-super", "diff": "FOUNDATION",
        "slide": ("it3100-mat-006", 25, "So sánh Kế thừa (IS-A) và Kết tập (HAS-A)"),
        "sum": "Quan hệ 'IS-A' (là một loại của) thể hiện tính Kế thừa (Inheritance).",
        "rea": "Ví dụ: `Dog extends Animal` nghĩa là Dog IS-A Animal. Quan hệ kế thừa biểu diễn sự tổng quát hóa / chuyên biệt hóa giữa lớp cha và lớp con.",
        "tip": "IS-A = Kế thừa (`extends`); HAS-A = Kết tập (Aggregation/Composition).",
    },
    17: {
        "ch": "it3100-ch-06", "tp": "it3100-tp-aggregation-composition", "diff": "FOUNDATION",
        "slide": ("it3100-mat-006", 11, "Bản chất của Kết tập (HAS-A)"),
        "sum": "Quan hệ 'HAS-A' (có một / chứa một) thể hiện mối quan hệ Kết hợp (Association) / Kết tập / Hợp thành (Composition).",
        "rea": "Khi lớp A chứa thuộc tính là đối tượng của lớp B (ví dụ `Car` có `Engine`), đó là quan hệ HAS-A — tái sử dụng mã thông qua đối tượng thay vì kế thừa lớp.",
        "tip": "Phân biệt: HAS-A là chứa đối tượng thành phần; IS-A là kế thừa lớp.",
    },
    18: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-method-overriding-final", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 12, "Sử dụng từ khóa super gọi phương thức lớp cha"),
        "sum": "Trong lớp con, dùng `super.display()` để gọi phiên bản `display()` của lớp cha đã bị ghi đè.",
        "rea": "`this.display()` hoặc `display()` sẽ gọi phiên bản của chính lớp con (gây đệ quy vô hạn nếu gọi trong `display()`). Java không có từ khóa `parent`.",
        "tip": "Dùng `super.methodName(...)` để gọi tường minh phương thức của lớp cha trực tiếp.",
    },
    19: {
        "ch": "it3100-ch-03", "tp": "it3100-tp-access-modifiers-packages", "diff": "STANDARD",
        "slide": ("it3100-mat-003", 29, "Chỉ định truy cập protected"),
        "sum": "`protected` cho phép thành viên được truy cập trong cùng package và bởi các lớp con (kể cả khác package), nhưng chặn các lớp không phải lớp con ở ngoài package.",
        "rea": "So với `default` (chặn cả lớp con khác package) và `private` (chặn tất cả bên ngoài lớp), `protected` được thiết kế riêng cho quan hệ kế thừa mà vẫn hạn chế truy cập từ bên ngoài package.",
        "tip": "Bảng quyền truy cập tăng dần: `private` < `default` < `protected` < `public`.",
    },
    20: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-method-overloading", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 6, "Chồng phương thức (Method Overloading)"),
        "sum": "Các phương thức cùng tên nhưng khác danh sách tham số trong cùng một lớp là Nạp chồng phương thức (Method Overloading).",
        "rea": "Overloading yêu cầu khác nhau về số lượng, kiểu dữ liệu hoặc thứ tự kiểu của tham số; chỉ khác kiểu trả về KHÔNG tạo nên overloading hợp lệ.",
        "tip": "Overloading = cùng lớp, cùng tên, khác tham số (compile-time). Overriding = lớp cha/con, giống chữ ký (runtime).",
    },
    21: {
        "ch": "it3100-ch-08", "tp": "it3100-tp-dynamic-binding-polymorphism", "diff": "FOUNDATION",
        "slide": ("it3100-mat-008", 20, "Liên kết động và Đa hình"),
        "java": True,
        "code": """class A {
    public void print() { System.out.println("A"); }
}

class B extends A {
    public void print() { System.out.println("B"); }
}

public class Test {
    public static void main(String[] args) {
        A obj = new B();
        obj.print();
    }
}""",
        "sum": "Kết quả in ra là `B` nhờ cơ chế liên kết động (dynamic binding) khi phương thức `print()` được ghi đè ở lớp con `B`.",
        "rea": "Biến `obj` có kiểu khai báo `A` (upcasting) nhưng trỏ tới đối tượng thực tế kiểu `B` trên Heap. Lúc chạy, JVM gọi phương thức `print()` của lớp thực tế `B`.",
        "tip": "Phương thức thể hiện bị override luôn gọi theo kiểu đối tượng thực tế lúc runtime (`new B()`).",
    },
    22: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "STANDARD",
        "slide": ("it3100-mat-007", 27, "Lớp trừu tượng (abstract class)"),
        "sum": "Phát biểu SAI là 'Một lớp trừu tượng không thể có constructor' — thực tế lớp trừu tượng VẪN có thể có constructor.",
        "rea": "Tuy không thể `new AbstractClass()` trực tiếp, lớp trừu tượng vẫn có constructor để khởi tạo các thuộc tính chung khi lớp con gọi `super(...)` trong chuỗi khởi tạo.",
        "tip": "Bẫy kinh điển: `abstract class` CÓ constructor (gọi qua `super()` từ lớp con), chỉ `interface` mới không có constructor.",
    },
    23: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 38, "Đơn kế thừa lớp và đa thực thi giao diện"),
        "qtype": "true_false",
        "sum": "Đúng: Trong Java, mỗi lớp chỉ có thể `extends` tối đa 1 lớp cha (đơn kế thừa) nhưng có thể `implements` nhiều `interface`.",
        "rea": "Java không cho phép đa kế thừa lớp để tránh bài toán hình thoi (Diamond Problem), nhưng cho phép cài đặt nhiều interface để đạt đa hình đa chiều.",
        "tip": "Quy tắc Java: `class C extends P implements I1, I2, ...`.",
    },
    24: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 47, "Thuộc tính trong Interface"),
        "sum": "Mọi thuộc tính khai báo trong `interface` đều mặc định là `public static final` (hằng số công khai của giao diện).",
        "rea": "Dù lập trình viên chỉ viết `int X = 10;` trong interface, trình biên dịch tự hiểu là `public static final int X = 10;` và bắt buộc phải khởi tạo giá trị ngay.",
        "tip": "Interface chỉ chứa hằng số (`public static final`), không chứa instance field có thể thay đổi.",
    },
    25: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 47, "Phương thức trong Interface"),
        "sum": "Trước Java 8, mọi phương thức trong `interface` đều mặc định là `public abstract`.",
        "rea": "Lớp triển khai (`implements`) khi ghi đè phương thức từ interface phải giữ mức truy cập `public` (không được thu hẹp xuống `default`/`protected`/`private`). Từ Java 8 có thêm `default` và `static` method.",
        "tip": "Khi implement phương thức interface trong lớp con, luôn nhớ ghi từ khóa `public`.",
    },
    26: {
        "ch": "it3100-ch-08", "tp": "it3100-tp-upcasting-downcasting", "diff": "FOUNDATION",
        "slide": ("it3100-mat-008", 14, "Toán tử instanceof"),
        "sum": "Toán tử `instanceof` kiểm tra xem một đối tượng tại thời điểm chạy có phải là thể hiện của một lớp/lớp con hoặc cài đặt một interface cụ thể hay không.",
        "rea": "`obj instanceof SubClass` trả về `true` hoặc `false` (trả về `false` nếu `obj == null`), thường dùng trước khi ép kiểu xuống (downcasting) để tránh `ClassCastException`.",
        "tip": "Luôn kiểm tra `if (a instanceof B)` trước khi viết `(B) a`.",
    },
    27: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-method-overloading", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 6, "Ví dụ Chồng phương thức"),
        "java": True,
        "code": """public class Test {
    void display(int a) { System.out.println("Got an int"); }
    void display(String a) { System.out.println("Got a String"); }

    public static void main(String[] args) {
        Test t = new Test();
        t.display(10);
    }
}""",
        "sum": "Đoạn mã minh họa Nạp chồng phương thức (Method Overloading) vì có hai phương thức cùng tên `display` nhưng khác kiểu tham số (`int` và `String`).",
        "rea": "Hai phương thức nằm trong cùng một lớp `Test`, không có quan hệ kế thừa lớp cha-con nên đây là Overloading (được chọn ngay lúc biên dịch: `t.display(10)` gọi `display(int)`).",
        "tip": "Cùng lớp + cùng tên + khác kiểu tham số = Overloading.",
    },
    28: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-method-overriding-final", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 17, "Hạn chế ghi đè bằng từ khóa final"),
        "sum": "Phương thức khai báo `final` KHÔNG thể bị ghi đè (override) ở các lớp con.",
        "rea": "Từ khóa `final` trên phương thức cố định cài đặt của phương thức trong toàn bộ cây kế thừa, nhưng phương thức `final` vẫn có thể bị nạp chồng (overload) với danh sách tham số khác.",
        "tip": "`final class` = cấm kế thừa; `final method` = cấm override; `final variable` = cấm gán lại.",
    },
    29: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-static-final-members", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 29, "Instance member vs Class member"),
        "sum": "Biến `static` còn được gọi là biến lớp (class variable), dùng chung cho mọi đối tượng thuộc lớp đó.",
        "rea": "Biến `static` chỉ được cấp phát một bản sao duy nhất gắn với lớp khi lớp được nạp, truy cập trực tiếp qua `TenLop.tenBien` mà không cần tạo đối tượng.",
        "tip": "Biến `static` = class variable; biến không `static` trong lớp = instance variable.",
    },
    30: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-static-final-members", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 24, "Quy tắc thành viên static"),
        "sum": "Không: phương thức `static` thuộc về lớp nên không thể gọi trực tiếp phương thức non-static (thuộc về từng đối tượng) nếu không có tham chiếu đối tượng.",
        "rea": "Khi phương thức `static` chạy, có thể chưa có đối tượng nào của lớp tồn tại (không có con trỏ `this`). Muốn gọi phương thức non-static, phải tạo/nhận một đối tượng cụ thể rồi gọi qua nó.",
        "tip": "Static -> chỉ gọi trực tiếp static khác; Non-static -> gọi được cả static và non-static.",
    },
    31: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 40, "ArrayList trong Java Collections"),
        "sum": "`ArrayList` có kích thước động (tự động mở rộng/thu hẹp khi thêm/xóa phần tử), lưu các đối tượng có thứ tự chỉ số.",
        "rea": "Khác với mảng thông thường có kích thước cố định, `ArrayList` quản lý mảng nội bộ tự giãn nở và chỉ lưu kiểu đối tượng (dùng wrapper như `Integer` thay cho `int`).",
        "tip": "`ArrayList` = kích thước động, có thứ tự, cho phép trùng lặp, không lưu trực tiếp primitive.",
    },
    32: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 30, "Giao diện Collection và List"),
        "sum": "Dùng phương thức `add()` (ví dụ `list.add(e)` hoặc `list.add(index, e)`) để thêm phần tử vào `ArrayList`.",
        "rea": "`add()` được định nghĩa trong giao diện `Collection`/`List`. `put()` thuộc `Map`, còn `push()` thuộc `Stack`/`Deque`.",
        "tip": "List/Set dùng `add()`; Map dùng `put()`.",
    },
    33: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 36, "Giao diện Map"),
        "sum": "Phương thức `get(key)` dùng để truy xuất giá trị tương ứng với khóa `key` trong `HashMap`.",
        "rea": "`Map<K, V>` cung cấp `put(k, v)` để thêm/cập nhật và `get(k)` để lấy giá trị (trả về `null` nếu không tồn tại khóa hoặc giá trị là `null`).",
        "tip": "Các phương thức cốt lõi của `Map`: `put()`, `get()`, `containsKey()`, `keySet()`, `remove()`.",
    },
    34: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 34, "SortedSet/TreeSet và SortedMap/TreeMap"),
        "sum": "`TreeMap` và `TreeSet` (dựa trên cây đỏ-đen) duy trì phần tử/khóa theo thứ tự tăng dần tự nhiên (hoặc theo `Comparator`).",
        "rea": "`HashMap` và `HashSet` dùng bảng băm nên không đảm bảo thứ tự sắp xếp; `ArrayList` giữ thứ tự chèn vào chứ không tự sắp xếp.",
        "tip": "Thấy tiền tố `Tree` (`TreeSet`, `TreeMap`) -> tự động sắp xếp tăng dần.",
    },
    35: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "STANDARD",
        "slide": ("it3100-mat-009", 35, "Thao tác chèn theo chỉ số trong List"),
        "java": True,
        "code": """import java.util.ArrayList;
import java.util.List;

public class TestList {
    public static void main(String[] args) {
        List<String> list = new ArrayList<>();
        list.add("A");
        list.add(0, "B");
        list.add("C");
        System.out.println(list);
    }
}""",
        "sum": "Kết quả in ra là `[B, A, C]` vì `list.add(0, \"B\")` chèn `\"B\"` vào đầu danh sách, đẩy `\"A\"` sang chỉ số 1.",
        "rea": "Bước 1: `add(\"A\")` -> `[A]`. Bước 2: `add(0, \"B\")` chèn vào vị trí 0 -> `[B, A]`. Bước 3: `add(\"C\")` thêm vào cuối -> `[B, A, C]`.",
        "tip": "`list.add(index, elem)` chèn và dịch các phần tử từ `index` trở đi sang phải, không ghi đè như `set()`.",
    },
    36: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 37, "Duyệt Map bằng keySet()"),
        "sum": "Phương thức `keySet()` trả về `Set<K>` chứa toàn bộ khóa của `HashMap` để duyệt qua từng phần tử.",
        "rea": "Trong `java.util.Map`, `keySet()` trả về tập khóa, `values()` trả về tập giá trị, và `entrySet()` trả về tập cặp `Map.Entry<K, V>`.",
        "tip": "Ba góc nhìn duyệt `Map`: `keySet()`, `values()`, `entrySet()`.",
    },
    37: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 25, "Interfaces trong Java Collections Framework"),
        "sum": "`Collection` là một giao diện (`interface`) gốc cho `List`, `Set`, `Queue` trong gói `java.util`.",
        "rea": "Cần phân biệt rõ: `Collection` (không có 's') là `interface`, còn `Collections` (có 's') là lớp tiện ích (`class`) chứa các phương thức `static` như `Collections.sort()`.",
        "tip": "`Collection` = interface; `Collections` = utility class.",
    },
    38: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "STANDARD",
        "slide": ("it3100-mat-009", 40, "So sánh ArrayList và LinkedList"),
        "sum": "`ArrayList` dùng mảng động nên truy xuất ngẫu nhiên theo chỉ số `O(1)` nhanh; `LinkedList` dùng danh sách liên kết đôi nên thêm/xóa đầu-giữa (khi có node) hiệu quả hơn.",
        "rea": "Cả `ArrayList` và `LinkedList` đều cài đặt `List`, đều giữ thứ tự chèn, cho phép phần tử `null` và lưu được mọi kiểu đối tượng tổng quát `<T>`.",
        "tip": "Đọc nhiều theo index -> `ArrayList`; thêm/xóa nhiều ở hai đầu -> `LinkedList`.",
    },
    39: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 47, "Giao diện Iterator"),
        "sum": "`Iterator` là đối tượng cho phép duyệt tuần tự qua các phần tử của tập hợp (`hasNext()`, `next()`, `remove()`) mà không cần biết cấu trúc lưu trữ bên trong.",
        "rea": "`Iterator` tách rời thuật toán duyệt khỏi cấu trúc dữ liệu (List, Set...) và cho phép xóa phần tử an toàn trong lúc duyệt bằng `it.remove()`.",
        "tip": "3 phương thức cơ bản của `Iterator`: `hasNext()`, `next()`, `remove()`.",
    },
    40: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 33, "Giao diện Set không chứa phần tử trùng lặp"),
        "java": True,
        "code": """import java.util.HashSet;

public class TestSet {
    public static void main(String[] args) {
        HashSet<String> set = new HashSet<>();
        set.add("Apple");
        set.add("Banana");
        set.add("Apple"); // Trùng lặp
        System.out.println(set.size());
    }
}""",
        "sum": "Kết quả in ra là `2` vì `HashSet` không lưu phần tử trùng lặp (phần tử `\"Apple\"` thứ hai bị bỏ qua).",
        "rea": "`Set` đảm bảo tính duy nhất dựa trên `hashCode()` và `equals()`. Vì `\"Apple\".equals(\"Apple\") == true`, lần `add(\"Apple\")` thứ hai trả về `false` và kích thước tập giữ nguyên là `2`.",
        "tip": "`Set` không cho phép phần tử trùng lặp; `List` cho phép.",
    },
    41: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 41, "Từ khóa throw và throws"),
        "sum": "Từ khóa `throw` được dùng bên trong thân phương thức để ném ra một đối tượng ngoại lệ một cách tường minh.",
        "rea": "Phân biệt: `throw new MyException();` thực sự ném một thể hiện ngoại lệ; còn `throws MyException` đặt trên khai báo phương thức để ủy nhiệm trách nhiệm xử lý cho nơi gọi.",
        "tip": "`throw` (số ít) = ném 1 đối tượng ngoại lệ; `throws` (số nhiều) = khai báo danh sách ngoại lệ ở chữ ký phương thức.",
    },
    42: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 41, "Ủy nhiệm ngoại lệ bằng throws"),
        "sum": "Từ khóa `throws` được đặt trên dòng khai báo (chữ ký) của một phương thức, sau danh sách tham số.",
        "rea": "Ví dụ: `public void readFile() throws IOException`. Nó báo cho trình biên dịch và người gọi biết phương thức có thể phát sinh ngoại lệ này.",
        "tip": "`throws` luôn nằm trên header của phương thức/constructor, trước dấu `{`.",
    },
    43: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-exception-hierarchy", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 26, "Checked vs Unchecked Exception"),
        "sum": "`RuntimeException` và các lớp con của nó thuộc nhóm Unchecked Exception (không bắt buộc phải `try/catch` hay khai báo `throws`).",
        "rea": "Trong Java, `Error` và `RuntimeException` (cùng các lớp con như `NullPointerException`, `ArithmeticException`, `IndexOutOfBoundsException`) là Unchecked; các lớp con khác của `Exception` (như `IOException`) là Checked.",
        "tip": "`RuntimeException` = Unchecked (thường do lỗi logic lập trình); `IOException` = Checked.",
    },
    44: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "STANDARD",
        "slide": ("it3100-mat-010", 35, "Khối finally luôn chạy trước khi return"),
        "java": True,
        "code": """public class TestFinally {
    public static int test() {
        try {
            return 1;
        } finally {
            System.out.println("Finally block");
        }
    }

    public static void main(String[] args) {
        System.out.println(test());
    }
}""",
        "sum": "Chương trình in `Finally block` trước rồi mới in `1` (trên 2 dòng) vì khối `finally` luôn chạy trước khi phương thức `test()` thực sự trả giá trị `1` về cho `main()`.",
        "rea": "Khi gặp `return 1;` trong `try`, JVM lưu tạm giá trị trả về `1`, chạy toàn bộ khối `finally` (in `Finally block`), rồi mới trả `1` cho `System.out.println(test())` in ra `1`.",
        "tip": "`finally` thực thi TRƯỚC khi `return` hoàn tất việc thoát khỏi phương thức.",
    },
    45: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 30, "Nhiều khối catch"),
        "sum": "Một khối `try` có thể đi kèm với một hoặc nhiều khối `catch` để xử lý riêng từng loại ngoại lệ khác nhau.",
        "rea": "Ngoài ra, `try` có thể không có `catch` nếu đi kèm `finally` (`try-finally`), nhưng trong ngữ cảnh bắt ngoại lệ với `catch` thì có thể có 1 hoặc nhiều khối `catch` nối tiếp nhau.",
        "tip": "Một `try` có thể có nhiều `catch` xếp từ lớp con cụ thể đến lớp cha tổng quát.",
    },
    46: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 30, "Thứ tự các khối catch"),
        "sum": "Khi có nhiều khối `catch`, bắt buộc phải sắp xếp từ ngoại lệ cụ thể nhất (lớp con) đến tổng quát nhất (lớp cha).",
        "rea": "Nếu đặt `catch (Exception e)` trước `catch (IOException e)`, khối sau sẽ không bao giờ đạt tới được (unreachable) và trình biên dịch Java sẽ báo lỗi biên dịch ngay.",
        "tip": "Thứ tự `catch`: Lớp con trước -> Lớp cha sau (ví dụ `FileNotFoundException` -> `IOException` -> `Exception`).",
    },
    47: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 55, "Tạo ngoại lệ tự định nghĩa"),
        "sum": "Tạo lớp ngoại lệ tùy chỉnh (user-defined exception) nhằm mô tả và xử lý rõ ràng các tình huống lỗi nghiệp vụ đặc thù của ứng dụng.",
        "rea": "Bằng cách kế thừa `Exception` (checked) hoặc `RuntimeException` (unchecked), ta có thể truyền thêm thông điệp/mã lỗi riêng của miền bài toán (ví dụ `InsufficientBalanceException`).",
        "tip": "Tạo custom exception bằng `class MyException extends Exception { ... }`.",
    },
    48: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 49, "Lan truyền ngoại lệ trong call stack"),
        "sum": "Nếu không có khối `catch` nào bắt ngoại lệ trong toàn bộ call stack, JVM sẽ chấm dứt luồng/chương trình và in ra stack trace của ngoại lệ.",
        "rea": "Ngoại lệ lan truyền ngược từ phương thức phát sinh lên các phương thức gọi nó cho tới `main()`; nếu vẫn không được xử lý, trình xử lý mặc định của JVM dừng chương trình và in vết ngăn xếp.",
        "tip": "Uncaught exception lan hết call stack -> chương trình dừng + in stack trace.",
    },
    49: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 23, "Các phương thức của lớp Throwable"),
        "sum": "`e.getMessage()` trả về chuỗi thông báo mô tả chi tiết nguyên nhân lỗi của đối tượng ngoại lệ.",
        "rea": "Phân biệt các phương thức của `Throwable`: `getMessage()` trả về thông điệp lỗi, `toString()` trả về tên lớp + thông điệp, `printStackTrace()` in toàn bộ ngăn xếp lời gọi.",
        "tip": "`getMessage()` = chuỗi mô tả lỗi; `printStackTrace()` = in toàn bộ vết ngăn xếp.",
    },
    50: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "STANDARD",
        "slide": ("it3100-mat-010", 35, "Ngoại lệ thực thi của khối finally"),
        "sum": "Không: `System.exit(0)` yêu cầu JVM dừng tiến trình ngay lập tức nên khối `finally` sẽ KHÔNG được thực thi.",
        "rea": "Đây là ngoại lệ nổi tiếng nhất đối với quy tắc 'finally luôn chạy'. Khi JVM tắt bằng `System.exit(...)` hoặc tiến trình bị crash đột ngột, `finally` không kịp chạy.",
        "tip": "`return` vẫn chạy `finally`, nhưng `System.exit(0)` tắt JVM ngay nên KHÔNG chạy `finally`.",
    },
    # Q51-Q60: Java I/O (External PTIT syllabus, beyond core HUST slides m001-m012 -> PROVISIONAL)
    51: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": None,
        "sum": "Trong Java I/O, luồng (Stream) là một dòng dữ liệu tuần tự dùng để đọc dữ liệu vào hoặc ghi dữ liệu ra.",
        "rea": "Gói `java.io` trừu tượng hóa các thiết bị vào/ra (tệp, bàn phím, mạng) thành luồng nhập (Input Stream) và luồng xuất (Output Stream).",
        "tip": "Stream trong `java.io` là dòng dữ liệu vào/ra (khác với `Thread` là luồng thực thi).",
    },
    52: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": None,
        "sum": "Để đọc/ghi dữ liệu nhị phân (ảnh, âm thanh, video), ta dùng Luồng byte (`InputStream`/`OutputStream`).",
        "rea": "Character Stream (`Reader`/`Writer`) xử lý ký tự Unicode theo bảng mã văn bản nên có thể làm hỏng dữ liệu nhị phân; Byte Stream đọc/ghi nguyên vẹn từng byte (8-bit).",
        "tip": "Văn bản -> `Reader`/`Writer`; Nhị phân -> `InputStream`/`OutputStream`.",
    },
    53: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": None,
        "sum": "Các lớp `BufferedStream` (`BufferedReader`, `BufferedInputStream`, `BufferedWriter`...) bọc luồng khác để dùng bộ đệm tăng hiệu năng đọc/ghi.",
        "rea": "Thay vì gọi hệ điều hành đọc/ghi từng byte hoặc ký tự một, bộ đệm gom nhiều dữ liệu thành khối lớn rồi mới thao tác I/O vật lý (mẫu Decorator).",
        "tip": "Cần đọc/ghi hiệu năng cao -> bọc luồng cơ sở bằng `Buffered*`.",
    },
    54: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "STANDARD",
        "slide": None,
        "sum": "Để tuần tự hóa (serialize) và ghi một đối tượng Java ra file qua `ObjectOutputStream`, lớp đó phải cài đặt marker interface `java.io.Serializable`.",
        "rea": "Nếu lớp không `implements Serializable`, lời gọi `writeObject()` sẽ ném ra `NotSerializableException` lúc chạy.",
        "tip": "`Serializable` là marker interface (không có phương thức nào) đánh dấu đối tượng có thể tuần tự hóa.",
    },
    55: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": None,
        "sum": "Lớp `java.io.File` đại diện cho một đường dẫn trừu tượng (path) tới tệp hoặc thư mục trên hệ thống tệp, không chứa nội dung tệp.",
        "rea": "`File` dùng để kiểm tra tồn tại (`exists()`), tạo thư mục (`mkdir()`), xóa/đổi tên tệp; việc đọc/ghi nội dung phải dùng các lớp Stream/Reader/Writer.",
        "tip": "`new File(\"a.txt\")` chỉ tạo đối tượng đường dẫn trong bộ nhớ, chưa tự tạo file thật trên đĩa.",
    },
    56: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": None,
        "sum": "`BufferedReader.readLine()` trả về `null` khi đã đọc hết tới cuối luồng/tệp (EOF).",
        "rea": "Trong khi `InputStream.read()` trả về `-1` ở cuối tệp, `BufferedReader.readLine()` trả về `String` cho từng dòng và trả về `null` tại EOF (còn dòng trống trả về `\"\"`).",
        "tip": "Vòng lặp đọc file văn bản chuẩn: `while ((line = br.readLine()) != null)`.",
    },
    57: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": None,
        "sum": "`System.out` là một biến thành viên `public static final` kiểu `java.io.PrintStream`.",
        "rea": "`PrintStream` kế thừa `FilterOutputStream` và cung cấp các phương thức quen thuộc `print()`, `println()`, `printf()`.",
        "tip": "`System.out` và `System.err` đều có kiểu `PrintStream`; `System.in` có kiểu `InputStream`.",
    },
    58: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": None,
        "sum": "`java.util.Scanner` tiện lợi nhất để tách và đọc dữ liệu có định dạng (`nextInt()`, `nextDouble()`, `nextLine()`...) từ bàn phím, tệp hoặc chuỗi.",
        "rea": "`FileReader`/`FileInputStream` chỉ đọc thô ký tự/byte, còn `Scanner` tự phân tích token sang các kiểu dữ liệu cơ bản.",
        "tip": "Dùng `Scanner` cho đọc nhập xuất có định dạng; dùng `BufferedReader` khi cần tốc độ đọc rất lớn.",
    },
    59: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-exception-hierarchy", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 28, "Ngoại lệ FileNotFoundException / IOException"),
        "sum": "Khi cố gắng mở một tệp không tồn tại để đọc, Java ném ra `FileNotFoundException` (lớp con cụ thể của `IOException`).",
        "rea": "`FileNotFoundException` là Checked Exception con của `IOException`, chuyên biểu thị lỗi không tìm thấy đường dẫn tệp hoặc không thể mở tệp.",
        "tip": "`FileNotFoundException` cụ thể hơn `IOException` nên nếu bắt cả hai phải đặt `FileNotFoundException` trước.",
    },
    60: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "STANDARD",
        "slide": None,
        "sum": "`try-with-resources` (Java 7+) vừa giúp mã nguồn gọn hơn vừa tự động gọi `close()` cho các tài nguyên cài đặt `AutoCloseable` khi rời khối `try` (Cả A và B).",
        "rea": "Cú pháp này loại bỏ boilerplate `finally { if (br != null) br.close(); }` và ngăn rò rỉ tài nguyên ngay cả khi có ngoại lệ phát sinh.",
        "tip": "Tài nguyên dùng trong `try (...)` phải cài đặt giao diện `AutoCloseable` (hoặc `Closeable`).",
    },
    61: {
        "ch": "it3100-ch-12", "tp": "it3100-tp-ooad-class-diagram", "diff": "ADVANCED",
        "slide": ("it3100-mat-012", 45, "Các mối quan hệ trong biểu đồ lớp UML"),
        "conflicting": True,
        "sum": "Câu hỏi có mâu thuẫn giữa đáp án tài liệu PTIT (`B. Aggregation`) và chuẩn UML (`D. Dependency` là quan hệ yếu nhất).",
        "rea": "Theo thứ tự độ gắn kết từ yếu đến mạnh trong UML: `Dependency` (phụ thuộc tạm thời) < `Association` < `Aggregation` (tập hợp yếu) < `Composition` (hợp thành chặt) < `Inheritance` (kế thừa). Tài liệu PTIT chấm `B. Aggregation` (thường so với Composition/Inheritance), trong khi xét đủ 4 phương án thì `D. Dependency` mới là quan hệ yếu nhất.",
        "tip": "Trong UML: Dependency là quan hệ khớp nối yếu nhất; giữa Aggregation và Composition thì Aggregation yếu hơn (phần tử tồn tại độc lập).",
        "competing": [
            {
                "optionIds": ["opt-b"],
                "sourceLabel": "Bảng đáp án tài liệu PTIT INT1332 (tr. 21)",
                "materialId": "it3100-mat-044",
                "pdfPage": 21,
                "rationale": "Bảng đáp án gốc của bộ 100 câu PTIT chọn B (Aggregation), nhấn mạnh đối tượng thành phần tồn tại độc lập với đối tượng chứa so với Composition.",
            },
            {
                "optionIds": ["opt-d"],
                "sourceLabel": "Đặc tả biểu đồ lớp UML 2.x & Slide IT3100 Ch.12",
                "materialId": "it3100-mat-012",
                "pdfPage": 45,
                "rationale": "Trong UML, Phụ thuộc (Dependency — mũi tên nét đứt) có mức độ gắn kết yếu nhất so với Aggregation, Composition và Inheritance.",
            },
        ],
    },
    62: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "STANDARD",
        "slide": ("it3100-mat-005", 62, "String Pool và so sánh == trên String"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        String s1 = "hello";
        String s2 = "hello";
        String s3 = new String("hello");
        System.out.println(s1 == s2);
        System.out.println(s1 == s3);
    }
}""",
        "sum": "Kết quả là `true`, sau đó `false`: `s1` và `s2` cùng trỏ tới một literal trong String Pool, còn `new String(\"hello\")` ép tạo đối tượng mới trên Heap.",
        "rea": "Toán tử `==` so sánh địa chỉ tham chiếu. Hai chuỗi hằng giống hệt nhau `\"hello\"` được tái sử dụng chung trong String Pool (`s1 == s2` là `true`), còn `new String(...)` luôn cấp phát đối tượng riêng biệt (`s1 == s3` là `false`).",
        "tip": "So sánh nội dung chuỗi trong Java luôn dùng `s1.equals(s3)`, không dùng `==`.",
    },
    63: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 36, "So sánh đối tượng == và equals()"),
        "sum": "Dùng phương thức `equals()` (hoặc `equalsIgnoreCase()`) để so sánh nội dung ký tự của hai đối tượng `String`.",
        "rea": "Lớp `String` đã ghi đè phương thức `equals()` từ `Object` để so sánh từng ký tự; toán tử `==` chỉ so sánh tham chiếu địa chỉ ô nhớ.",
        "tip": "Nhớ dùng `\"const\".equals(str)` để đồng thời tránh `NullPointerException`.",
    },
    64: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 46, "Kết hợp extends và implements"),
        "sum": "Có: một lớp có thể vừa kế thừa 1 lớp cha vừa cài đặt một hoặc nhiều interface với thứ tự bắt buộc `extends` trước `implements`.",
        "rea": "Cú pháp chuẩn trong Java là `class A extends B implements C, D`. Đảo ngược thành `implements` trước `extends` sẽ gây lỗi biên dịch.",
        "tip": "Thứ tự khai báo chuẩn: `class Con extends Cha implements GiaoDien1, GiaoDien2`.",
    },
    65: {
        "ch": "it3100-ch-06", "tp": "it3100-tp-inheritance-super", "diff": "FOUNDATION",
        "slide": ("it3100-mat-006", 45, "Vị trí lệnh super() và this()"),
        "sum": "Trong constructor, lời gọi `super(...)` hoặc `this(...)` bắt buộc phải nằm ở câu lệnh đầu tiên (dòng đầu tiên).",
        "rea": "Vì cả hai đều yêu cầu đứng đầu tiên nên trong một constructor không thể đồng thời gọi cả `super(...)` và `this(...)`.",
        "tip": "Câu lệnh đầu tiên của constructor: hoặc `super(...)`, hoặc `this(...)`, không bao giờ cả hai.",
    },
    66: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-operators-casting-control", "diff": "FOUNDATION",
        "slide": ("it3100-mat-002", 34, "Ép kiểu ngầm định và tường minh"),
        "sum": "Ép kiểu từ kiểu có miền giá trị lớn hơn sang kiểu nhỏ hơn (như `double` -> `int`) là ép kiểu tường minh (Narrowing conversion).",
        "rea": "Narrowing có nguy cơ mất độ chính xác hoặc tràn số nên trình biên dịch yêu cầu lập trình viên ghi rõ toán tử ép kiểu, ví dụ `(int) 3.9`.",
        "tip": "Nhỏ -> Lớn = Widening (tự động); Lớn -> Nhỏ = Narrowing (tường minh).",
    },
    67: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": ("it3100-mat-002", 12, "Phương thức main()"),
        "sum": "`public static void main(String[] args)` là điểm khởi đầu (entry point) tiêu chuẩn mà JVM tìm để chạy ứng dụng Java.",
        "rea": "`public` để JVM gọi được từ ngoài, `static` để gọi không cần tạo đối tượng, `void` vì không trả giá trị cho JVM, `String[] args` nhận tham số dòng lệnh.",
        "tip": "Nhớ đúng chữ ký: `public static void main(String[] args)`.",
    },
    68: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": ("it3100-mat-002", 12, "Tham số dòng lệnh String[] args"),
        "sum": "Mảng `String[] args` lưu trữ các đối số dòng lệnh được truyền vào khi khởi chạy chương trình Java (`java Main arg1 arg2`).",
        "rea": "Nếu không truyền tham số nào, `args` là một mảng rỗng (`args.length == 0`, không phải `null`).",
        "tip": "Khác với C/C++, `args[0]` trong Java là đối số đầu tiên, KHÔNG phải tên chương trình.",
    },
    69: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "STANDARD",
        "slide": ("it3100-mat-009", 35, "Bẫy overload List.remove(int) vs remove(Object)"),
        "java": True,
        "code": """import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> list = new ArrayList<>();
        list.add(1);
        list.add(2);
        list.remove(1); // Gọi remove(int index), xóa phần tử ở chỉ số 1!
        System.out.println(list);
    }
}""",
        "sum": "Kết quả in ra là `[1]` vì `list.remove(1)` gọi phiên bản `remove(int index)` xóa phần tử tại chỉ số `1` (tức giá trị `2`).",
        "rea": "`List<Integer>` có hai phương thức nạp chồng `remove(int index)` và `remove(Object o)`. Khi truyền literal `1` (kiểu `int`), Java ưu tiên khớp chính xác `remove(int)` thay vì autobox sang `Integer`.",
        "tip": "Muốn xóa giá trị `1` trong `List<Integer>`, phải viết `list.remove(Integer.valueOf(1))`!",
    },
    70: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 66, "Lớp StringBuilder / StringBuffer"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        StringBuilder sb = new StringBuilder("Hello");
        sb.append(" World");
        System.out.println(sb);
    }
}""",
        "sum": "Kết quả in ra là `Hello World` vì `StringBuilder` là lớp chuỗi có thể thay đổi trực tiếp (mutable).",
        "rea": "Khác với `String` bất biến, lời gọi `sb.append(\" World\")` trực tiếp nối thêm chuỗi vào chính đối tượng `sb` hiện tại mà không cần gán lại biến.",
        "tip": "`String` bất biến (`str = str.concat(...)`); `StringBuilder` khả biến (`sb.append(...)`).",
    },
    71: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 66, "Hiệu năng StringBuilder vs String"),
        "sum": "Nên dùng `StringBuilder` khi nối chuỗi trong vòng lặp vì nó thay đổi bộ đệm tại chỗ, tạo ra ít đối tượng rác hơn và hiệu năng tốt hơn hẳn toán tử `+` trên `String`.",
        "rea": "Vì `String` bất biến, mỗi lần nối `s = s + x` trong vòng lặp cấp phát đối tượng `String` mới và sao chép toàn bộ ký tự cũ (`O(n^2)`), tạo nhiều rác cho Garbage Collector. Lưu ý `StringBuilder` KHÔNG thread-safe (`StringBuffer` mới thread-safe).",
        "tip": "Đơn luồng + nối nhiều -> `StringBuilder`; Đa luồng -> `StringBuffer`.",
    },
    72: {
        "ch": "it3100-ch-03", "tp": "it3100-tp-access-modifiers-packages", "diff": "FOUNDATION",
        "slide": ("it3100-mat-003", 21, "Gói mặc định java.lang"),
        "sum": "Gói `java.lang` được trình biên dịch Java tự động import vào mọi tệp mã nguồn.",
        "rea": "Đó là lý do các lớp cốt lõi như `Object`, `String`, `System`, `Math`, `Integer`, `Exception` dùng được ngay mà không cần viết `import java.lang.*;`.",
        "tip": "`java.lang` tự động import; còn `java.util` (`ArrayList`, `Scanner`) phải import tường minh.",
    },
    73: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 73, "Lớp tiện ích java.lang.Math"),
        "sum": "Tất cả các phương thức và hằng số của lớp `java.lang.Math` đều là `static` (gọi trực tiếp như `Math.sqrt()`, `Math.PI`).",
        "rea": "`Math` thuộc gói `java.lang`, là lớp `final` có constructor `private` nên không thể tạo đối tượng bằng `new Math()`.",
        "tip": "Không viết `new Math()` — luôn gọi trực tiếp `Math.abs()`, `Math.pow()`, `Math.random()`.",
    },
    74: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "STANDARD",
        "slide": ("it3100-mat-005", 74, "Phương thức Math.round"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        System.out.println(Math.round(2.5));
    }
}""",
        "sum": "`Math.round(2.5)` trả về giá trị số nguyên `3` (kiểu `long`, vì `2.5` là `double`).",
        "rea": "Trong Java, `Math.round(double a)` tính `floor(a + 0.5)` và trả về kiểu `long` (in ra `3`, không có `.0`). Với `2.5`: `floor(3.0) = 3L`.",
        "tip": "`Math.round(double)` -> `long`; `Math.round(float)` -> `int`; không trả về số thực `.0`.",
    },
    75: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 35, "Giao diện List"),
        "sum": "`List` là kiểu tập hợp cho phép lưu phần tử trùng lặp và duy trì thứ tự chèn vào (truy cập theo chỉ số `0..n-1`).",
        "rea": "`Set` không cho trùng lặp; `Map` lưu cặp khóa-giá trị (khóa không trùng); `Queue` chuyên cho hàng đợi xử lý FIFO/ưu tiên.",
        "tip": "Trùng lặp + theo chỉ số = `List`; Duy nhất = `Set`; Cặp Key-Value = `Map`.",
    },
    76: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": None,
        "sum": "LIFO (Last-In, First-Out — vào sau ra trước) là nguyên tắc hoạt động của Ngăn xếp (`Stack`).",
        "rea": "Phần tử được đẩy vào sau cùng (`push`) sẽ được lấy ra đầu tiên (`pop`), tương tự chồng đĩa.",
        "tip": "Stack = LIFO; Queue = FIFO.",
    },
    77: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": None,
        "sum": "FIFO (First-In, First-Out — vào trước ra trước) là nguyên tắc hoạt động của Hàng đợi (`Queue`).",
        "rea": "Phần tử đưa vào trước (`offer`/`add`) được phục vụ và lấy ra trước (`poll`/`remove`).",
        "tip": "Queue = FIFO; Stack = LIFO.",
    },
    78: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "FOUNDATION",
        "slide": ("it3100-mat-004", 36, "So sánh == và equals()"),
        "sum": "Với biến tham chiếu đối tượng, `==` so sánh địa chỉ ô nhớ (có cùng trỏ một đối tượng hay không), còn `.equals()` so sánh nội dung nếu lớp đã ghi đè nó.",
        "rea": "Lưu ý bẫy: nếu lớp tự viết KHÔNG ghi đè `equals()`, phương thức kế thừa từ `Object.equals()` mặc định cũng chỉ so sánh tham chiếu `this == obj`!",
        "tip": "Muốn so sánh nội dung đối tượng tự định nghĩa -> phải `@Override` cả `equals()` và `hashCode()`.",
    },
    79: {
        "ch": "it3100-ch-02", "tp": "it3100-tp-java-syntax-identifiers", "diff": "FOUNDATION",
        "slide": None,
        "sum": "`enum` trong Java là một loại lớp đặc biệt (ngầm định kế thừa `java.lang.Enum`) dùng để định nghĩa tập hữu hạn các hằng số có kiểu an toàn.",
        "rea": "Enum trong Java mạnh hơn C/C++: nó có thể có thuộc tính, constructor (private) và phương thức riêng như một lớp thực thụ.",
        "tip": "`enum` là một `class` đặc biệt (kiểu tham chiếu), không phải kiểu nguyên thủy hay interface.",
    },
    80: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 36, "Luồng thực thi try-catch-finally"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        try {
            System.out.print("A");
            throw new Exception();
        } catch (Exception e) {
            System.out.print("B");
        } finally {
            System.out.print("C");
        }
    }
}""",
        "sum": "Kết quả in ra là `ABC`: khối `try` in `A` rồi ném ngoại lệ, khối `catch` bắt và in `B`, khối `finally` luôn chạy cuối cùng in `C`.",
        "rea": "Cả 3 lệnh đều dùng `System.out.print` (không xuống dòng) nên đầu ra liền nhau là `ABC`.",
        "tip": "Theo dõi từng bước: in A -> ném Exception -> nhảy vào catch in B -> chạy finally in C.",
    },
    81: {
        "ch": "it3100-ch-06", "tp": "it3100-tp-inheritance-super", "diff": "FOUNDATION",
        "slide": ("it3100-mat-006", 30, "Lớp gốc java.lang.Object"),
        "sum": "`java.lang.Object` là lớp cha gốc ngầm định của tất cả mọi lớp trong Java.",
        "rea": "Nếu một lớp không viết `extends ...`, trình biên dịch mặc định xem nó là `extends Object`, nhờ đó mọi đối tượng đều có `toString()`, `equals()`, `hashCode()`, `getClass()`.",
        "tip": "Cây kế thừa Java là một cây đơn gốc với đỉnh duy nhất là `Object`.",
    },
    82: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-method-overriding-final", "diff": "FOUNDATION",
        "slide": ("it3100-mat-006", 31, "Các phương thức mặc định của lớp Object"),
        "sum": "`Object.toString()` mặc định trả về chuỗi dạng `<TênLớpĐầyĐủ>@<mãHashHex>` (tên lớp và mã băm của đối tượng).",
        "rea": "Cài đặt gốc trong JDK là `getClass().getName() + \"@\" + Integer.toHexString(hashCode())`. Thường ta ghi đè `toString()` để in thông tin thuộc tính dễ đọc hơn.",
        "tip": "Nếu in đối tượng ra dạng `Student@1b6d3586`, nghĩa là lớp đó chưa ghi đè `toString()`.",
    },
    83: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "STANDARD",
        "slide": ("it3100-mat-004", 40, "Ghi đè equals() cho lớp tự viết"),
        "sum": "Cần ghi đè `equals()` và `hashCode()` khi muốn định nghĩa logic so sánh bằng nhau dựa trên nội dung/trạng thái của đối tượng (và đảm bảo đúng hợp đồng với `HashSet`/`HashMap`).",
        "rea": "Hợp đồng Java yêu cầu: nếu `a.equals(b) == true` thì bắt buộc `a.hashCode() == b.hashCode()`. Nếu chỉ ghi đè `equals()` mà quên `hashCode()`, `HashSet`/`HashMap` sẽ hoạt động sai.",
        "tip": "Quy tắc vàng: đã ghi đè `equals()` thì luôn ghi đè kèm `hashCode()`.",
    },
    84: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 70, "Lớp Wrapper, Autoboxing và Unboxing"),
        "sum": "Autoboxing là cơ chế trình biên dịch tự động chuyển đổi giá trị kiểu nguyên thủy (như `int`) thành đối tượng lớp bao tương ứng (`Integer`).",
        "rea": "Ví dụ `Integer x = 10;` hoặc `list.add(5);` được trình biên dịch tự chuyển thành `Integer.valueOf(10)`.",
        "tip": "Autoboxing = primitive -> Wrapper; Unboxing = Wrapper -> primitive.",
    },
    85: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 70, "Lớp Wrapper, Autoboxing và Unboxing"),
        "sum": "Unboxing là quá trình ngược lại của Autoboxing: tự động chuyển đối tượng lớp bao (`Integer`, `Double`...) về kiểu nguyên thủy (`int`, `double`...).",
        "rea": "Ví dụ `int y = x;` (với `Integer x`) được chuyển thành `x.intValue()`. Chú ý: nếu `x == null`, unboxing sẽ ném `NullPointerException`!",
        "tip": "Cẩn thận bẫy `NullPointerException` khi unbox một biến `Integer` đang bằng `null`.",
    },
    86: {
        "ch": "it3100-ch-04", "tp": "it3100-tp-memory-equals-gc", "diff": "ADVANCED",
        "slide": ("it3100-mat-004", 39, "Ví dụ == và equals trên lớp Integer (Integer Cache)"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        Integer a = 127;
        Integer b = 127;
        System.out.println(a == b);

        Integer c = 128;
        Integer d = 128;
        System.out.println(c == d);
    }
}""",
        "sum": "Kết quả là `true`, sau đó `false` do cơ chế `IntegerCache` của Java chỉ lưu sẵn (cache) các đối tượng `Integer` trong đoạn `[-128, 127]`.",
        "rea": "Khi autoboxing gọi `Integer.valueOf(127)`, cả `a` và `b` nhận cùng một tham chiếu từ cache (`a == b` là `true`). Với `128` nằm ngoài vùng cache mặc định, `valueOf(128)` tạo hai đối tượng `Integer` riêng biệt trên Heap nên `c == d` là `false`.",
        "tip": "Bẫy kinh điển trong đề thi OOP Java: luôn so sánh hai `Integer` bằng `.equals()`, KHÔNG dùng `==`!",
    },
    87: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-abstract-class-interface", "diff": "FOUNDATION",
        "slide": None,
        "sum": "`implements Runnable` cho biết đối tượng của `MyClass` đóng gói một tác vụ (`run()`) có thể được thực thi trong một luồng (`Thread`) riêng.",
        "rea": "Giao diện `java.lang.Runnable` khai báo phương thức duy nhất `void run()`, dùng để truyền vào `new Thread(new MyClass()).start()`.",
        "tip": "`Runnable` = đa luồng; `Comparable` = so sánh; `Serializable` = tuần tự hóa; `Cloneable` = sao chép.",
    },
    88: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "STANDARD",
        "slide": ("it3100-mat-009", 50, "So sánh Comparable và Comparator"),
        "sum": "`Comparable` định nghĩa thứ tự sắp xếp tự nhiên ngay bên trong lớp (`compareTo(T o)`), còn `Comparator` định nghĩa tiêu chí sắp xếp ở bên ngoài lớp (`compare(T o1, T o2)`).",
        "rea": "Một lớp chỉ có một cách cài đặt `Comparable`, nhưng ta có thể viết nhiều `Comparator` khác nhau (ví dụ sắp theo tên, sắp theo GPA) mà không cần sửa mã nguồn lớp gốc.",
        "tip": "`Comparable` (`java.lang`, `compareTo`) = nội tại; `Comparator` (`java.util`, `compare`) = bên ngoài.",
    },
    89: {
        "ch": "it3100-ch-12", "tp": "it3100-tp-ooad-class-diagram", "diff": "FOUNDATION",
        "slide": ("it3100-mat-012", 46, "Ký hiệu UML của Aggregation"),
        "sum": "Đường thẳng có hình thoi RỖNG ở đầu lớp tổng thể biểu thị mối quan hệ Tập hợp / Kết tập yếu (Aggregation).",
        "rea": "Trong Aggregation, các đối tượng thành phần có thể tồn tại độc lập ngay cả khi đối tượng tổng thể bị hủy (ví dụ `Department` và `Teacher`).",
        "tip": "Thoi rỗng = Aggregation (tồn tại độc lập); Thoi đặc = Composition (cùng vòng đời).",
    },
    90: {
        "ch": "it3100-ch-12", "tp": "it3100-tp-ooad-class-diagram", "diff": "FOUNDATION",
        "slide": ("it3100-mat-012", 49, "Ký hiệu UML của Composition"),
        "sum": "Đường thẳng có hình thoi ĐẶC (tô đen) ở đầu lớp tổng thể biểu thị mối quan hệ Hợp thành / Cấu thành (Composition).",
        "rea": "Composition thể hiện quyền sở hữu chặt: vòng đời của đối tượng thành phần gắn liền với đối tượng tổng thể (hủy tổng thể thì thành phần cũng bị hủy, ví dụ `House` và `Room`).",
        "tip": "Thoi đặc = Composition (chặt); Thoi rỗng = Aggregation (lỏng); Tam giác rỗng = Kế thừa.",
    },
    91: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 35, "Phân biệt final, finally và finalize"),
        "sum": "Không liên quan: `final` là từ khóa bổ từ (hằng số/cấm override/cấm kế thừa), còn `finally` là khối lệnh dọn dẹp trong xử lý ngoại lệ `try-catch-finally`.",
        "rea": "Ba từ dễ nhầm tên trong Java hoàn toàn khác chức năng: `final` (modifier), `finally` (khối lệnh ngoại lệ), và `finalize()` (phương thức cũ của `Object` trước khi GC thu hồi).",
        "tip": "Nhớ bộ 3 hay ra thi: `final` (khóa thay đổi) != `finally` (khối dọn dẹp) != `finalize()` (GC hook).",
    },
    92: {
        "ch": "it3100-ch-10", "tp": "it3100-tp-try-catch-finally-throws", "diff": "FOUNDATION",
        "slide": ("it3100-mat-010", 35, "Khối finally với lệnh return trong catch"),
        "sum": "Có: ngay cả khi có lệnh `return;` trong khối `try` hoặc `catch`, khối `finally` vẫn được thực thi trước khi phương thức kết thúc.",
        "rea": "Đó là cơ chế bảo đảm tài nguyên luôn được giải phóng trong mọi nhánh thoát bình thường của khối `try-catch` (trừ khi gọi `System.exit()`).",
        "tip": "`return` trong `try` hay `catch` đều phải đi qua `finally` rồi mới thoát hàm.",
    },
    93: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 63, "Tính bất biến (Immutability) của lớp String"),
        "java": True,
        "code": """public class Main {
    public static void main(String[] args) {
        String str = "Hello";
        str.concat(" World");
        System.out.println(str);
    }
}""",
        "sum": "Kết quả in ra vẫn là `Hello` vì `String` trong Java là bất biến (immutable): `str.concat(\" World\")` tạo chuỗi mới nhưng không gán lại cho `str`.",
        "rea": "Mọi phương thức biến đổi của `String` (`concat`, `toUpperCase`, `replace`, `trim`) đều trả về đối tượng `String` mới và giữ nguyên chuỗi gốc.",
        "tip": "Bẫy kinh điển về String bất biến: gọi `str.concat(...)` mà không hứng giá trị trả về thì `str` không đổi!",
    },
    94: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-parameter-passing-utilities", "diff": "FOUNDATION",
        "slide": ("it3100-mat-005", 63, "Gán lại kết quả sau khi gọi phương thức của String"),
        "java": True,
        "stem_override": "Xét đoạn mã Java sau (hiện chỉ in ra `Hello` do `String` bất biến). Để chương trình in ra `Hello World` với biến `String str`, ta cần sửa dòng thứ 2 như thế nào?",
        "code": """String str = "Hello";
str.concat(" World"); // Cần sửa dòng này
System.out.println(str);""",
        "sum": "Cần gán lại tham chiếu mới: `str = str.concat(\" World\");` để `str` trỏ tới đối tượng `String` kết quả.",
        "rea": "`String` không có phương thức `append()` (của `StringBuilder`). Vì `str.concat(...)` trả về chuỗi mới `\"Hello World\"`, chỉ cần gán kết quả lại cho `str`.",
        "tip": "Với `String`, luôn gán lại: `s = s.concat(...)`, `s = s.trim()`, `s = s.replace(...)`.",
    },
    95: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "STANDARD",
        "slide": None,
        "sum": "`Vector` và `Hashtable` là các lớp đồng bộ hóa (synchronized / thread-safe) trong Java, trong khi `ArrayList`, `HashMap`, `StringBuilder` không thread-safe.",
        "rea": "Các phương thức của `Vector` và `Hashtable` được gắn từ khóa `synchronized` nên an toàn đa luồng cơ bản nhưng có chi phí khóa cao hơn các lớp hiện đại (`ArrayList`, `HashMap`, `ConcurrentHashMap`).",
        "tip": "Cặp legacy đồng bộ: `Vector` vs `ArrayList`; `Hashtable` vs `HashMap`; `StringBuffer` vs `StringBuilder`.",
    },
    96: {
        "ch": "it3100-ch-08", "tp": "it3100-tp-upcasting-downcasting", "diff": "FOUNDATION",
        "slide": ("it3100-mat-008", 12, "Downcasting và ClassCastException"),
        "sum": "Ép kiểu xuống `(Dog) animal` sẽ ném ra ngoại lệ `ClassCastException` lúc chạy nếu đối tượng thực tế của `animal` không phải là `Dog` (hoặc lớp con của `Dog`).",
        "rea": "`ClassCastException` là Unchecked Exception xảy ra khi downcasting sai kiểu thực tế. Để phòng tránh, luôn kiểm tra bằng `animal instanceof Dog` trước khi ép kiểu.",
        "tip": "Downcasting sai kiểu thực tế -> `ClassCastException` lúc runtime.",
    },
    97: {
        "ch": "it3100-ch-06", "tp": "it3100-tp-inheritance-super", "diff": "STANDARD",
        "slide": None,
        "sum": "Các phương thức `wait()`, `notify()`, `notifyAll()` (định nghĩa trong lớp `Object`) được dùng cho giao tiếp và đồng bộ hóa giữa các luồng (`Thread`).",
        "rea": "Chúng cho phép một luồng tạm nhả khóa monitor chờ điều kiện (`wait()`) và luồng khác đánh thức (`notify()`/`notifyAll()`) bên trong khối `synchronized`.",
        "tip": "`wait()`/`notify()` thuộc `java.lang.Object` vì mỗi đối tượng Java đều có một monitor lock riêng.",
    },
    98: {
        "ch": "it3100-ch-07", "tp": "it3100-tp-method-overriding-final", "diff": "FOUNDATION",
        "slide": ("it3100-mat-007", 14, "Quy định trong ghi đè phương thức"),
        "sum": "Không: phương thức `private` không được kế thừa sang lớp con nên không thể bị ghi đè (override).",
        "rea": "Nếu lớp con khai báo một phương thức trùng tên và tham số với phương thức `private` của lớp cha, đó chỉ là một phương thức hoàn toàn mới của lớp con (không có liên kết động; gắn `@Override` sẽ báo lỗi biên dịch).",
        "tip": "3 loại phương thức KHÔNG thể override trong Java: `private`, `static`, và `final`.",
    },
    99: {
        "ch": "it3100-ch-05", "tp": "it3100-tp-static-final-members", "diff": "STANDARD",
        "slide": ("it3100-mat-005", 20, "Khối khởi tạo static chạy trước main()"),
        "java": True,
        "code": """public class Test {
    static {
        System.out.print("A");
    }

    public static void main(String[] args) {
        System.out.print("B");
    }

    static {
        System.out.print("C");
    }
}""",
        "sum": "Kết quả in ra là `ACB` vì tất cả các khối `static { ... }` được thực thi theo đúng thứ tự xuất hiện khi lớp được nạp, TRƯỚC khi phương thức `main()` chạy.",
        "rea": "Khi JVM nạp lớp `Test`, khối `static` thứ nhất in `A`, khối `static` thứ hai in `C`, sau đó JVM mới gọi `main()` in `B` -> tổng đầu ra `ACB`.",
        "tip": "Thứ tự thực thi trong Java: các khối `static` (từ trên xuống) -> `main()`.",
    },
    100: {
        "ch": "it3100-ch-09", "tp": "it3100-tp-collections-framework", "diff": "FOUNDATION",
        "slide": ("it3100-mat-009", 47, "Sắp xếp danh sách bằng Collections.sort()"),
        "sum": "Dùng phương thức tĩnh `Collections.sort(list)` của lớp tiện ích `java.util.Collections` để sắp xếp `ArrayList` theo thứ tự tăng dần.",
        "rea": "`Arrays.sort()` dùng cho mảng thông thường; `List.sort(Comparator)` (từ Java 8) là phương thức thể hiện (instance method), không phải phương thức tĩnh; `ArrayList.sort()` không phải phương thức tĩnh.",
        "tip": "Mảng dùng `Arrays.sort(arr)`; List dùng `Collections.sort(list)` (tĩnh) hoặc `list.sort(...)` (đối tượng).",
    },
}


def build_ptit_questions() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = (EXTRACTED_DIR / "text" / "it3100-mat-044.txt").read_text(encoding="utf-8")
    pages = re.split(r"=== PAGE (\d+) ===\n", raw)
    lines_with_page: list[tuple[int, str]] = []
    for i in range(1, len(pages), 2):
        pnum = int(pages[i])
        for ln in pages[i + 1].splitlines():
            lines_with_page.append((pnum, ln))

    # Parse answer key on page 21
    ans_tokens: list[str] = []
    for p, ln in lines_with_page:
        if p == 21:
            s = ln.strip()
            if not s or s.startswith("Câu") or s.startswith("Đáp án"):
                continue
            ans_tokens.extend(s.split())
    ans_map: dict[int, str] = {}
    i = 0
    while i + 1 < len(ans_tokens):
        if ans_tokens[i].isdigit() and ans_tokens[i + 1] in ("A", "B", "C", "D"):
            ans_map[int(ans_tokens[i])] = ans_tokens[i + 1]
            i += 2
        else:
            i += 1
    assert len(ans_map) == 100, f"Expected 100 PTIT keys, got {len(ans_map)}"

    # Parse question blocks
    q_blocks: dict[int, tuple[int, list[str]]] = {}
    cur_q: int | None = None
    for p, ln in lines_with_page:
        if p == 21:
            break
        m = re.match(r"^Câu\s+(\d+):\s*(.*)$", ln.strip())
        if m:
            cur_q = int(m.group(1))
            q_blocks[cur_q] = (p, [m.group(2)])
        elif cur_q is not None:
            if not re.match(r"^(Chương\s+\d+|Câu hỏi tổng hợp)", ln.strip()):
                q_blocks[cur_q][1].append(ln)
    assert len(q_blocks) == 100, f"Expected 100 PTIT questions, got {len(q_blocks)}"

    exam_id = "it3100-exam-ext-ptit-int1332"
    questions: list[dict[str, Any]] = []
    q_order: list[str] = []

    for qn in range(1, 101):
        pdf_page, raw_lines = q_blocks[qn]
        meta = PTIT_CURATION[qn]

        # Split stem lines vs option lines
        stem_lines: list[str] = []
        raw_opts: list[tuple[str, str]] = []
        in_opts = False
        for ln in raw_lines:
            stripped = ln.strip()
            if not stripped:
                continue
            om = re.match(r"^([a-d])\.\s+(.*)$", stripped)
            if om:
                in_opts = True
                raw_opts.append((om.group(1).upper(), om.group(2).strip()))
            elif in_opts:
                # continuation line of previous option
                lbl, prev = raw_opts[-1]
                raw_opts[-1] = (lbl, f"{prev} {stripped}")
            else:
                stem_lines.append(stripped)

        is_java = bool(meta.get("java"))
        code_blocks = None
        capabilities = None
        if is_java:
            code_blocks = [make_code_block(meta["code"])]
            capabilities = ["java_code_analysis", "JAVA_OUTPUT_TRACE"]
            if "stem_override" in meta:
                stem_text = meta["stem_override"]
            else:
                # Keep only Vietnamese prompt lines, excluding the inline code
                kept = []
                for sl in stem_lines:
                    if sl in ("Java",) or any(
                        sl.startswith(prefix)
                        for prefix in (
                            "public ", "class ", "import ", "String ", "Integer ", "List<",
                            "HashSet<", "StringBuilder ", "try {", "catch ", "finally {",
                            "System.out", "Car ", "list.", "set.", "sb.", "str.", "model ",
                            "void ", "A obj", "obj.", "Test ", "t.", "}", "{", "static ",
                            "return ", "throw ", "int ",
                        )
                    ):
                        continue
                    kept.append(sl)
                stem_text = " ".join(kept).strip()
                if not stem_text or stem_text.endswith(":"):
                    stem_text = (stem_text + " Chọn đáp án đúng nhất cho đoạn mã Java sau:").strip()
        else:
            stem_text = re.sub(r"\s+", " ", " ".join(stem_lines)).strip()

        # Clean Q44 option C display ("Finally block 1" -> "Finally block (xuống dòng) 1")
        if qn == 44:
            raw_opts = [
                ("A", "1"),
                ("B", "Finally block"),
                ("C", "Finally block\\n1 (in Finally block trước rồi mới in 1)"),
                ("D", "1\\nFinally block (in 1 trước rồi mới in Finally block)"),
            ]

        options = make_options(raw_opts)
        correct_letter = ans_map[qn]
        correct_id = opt_id(correct_letter)
        qtype = meta.get("qtype", "single_choice")

        # Verification status rules:
        # - Conflicting (Q61) -> CONFLICTING
        # - Java code questions -> PROVISIONAL + needsJavaVerification=True
        # - Theory with official HUST slide proof -> VERIFIED
        # - Theory outside HUST core slides -> PROVISIONAL
        if meta.get("conflicting"):
            v_status = "CONFLICTING"
            basis = "CONFLICTING_SOURCES"
            v_notes = (
                f"Đề tham khảo trường ngoài PTIT INT1332 (Câu {qn}, tr. {pdf_page}, bảng đáp án tr. 21 chọn {correct_letter}). "
                "Mâu thuẫn giữa đáp án tài liệu PTIT (Aggregation) và đặc tả UML (Dependency là quan hệ yếu nhất). "
                "Đánh dấu CONFLICTING để không chấm trừ điểm tự động."
            )
            correct_ids: list[str] = []
        elif is_java:
            v_status = "PROVISIONAL"
            basis = "COMMUNITY_OR_STUDENT_KEY"
            v_notes = (
                f"Đề tham khảo trường ngoài PTIT INT1332 (Câu {qn}, tr. {pdf_page}; bảng đáp án tr. 21: {correct_letter}). "
                "Câu hỏi phân tích mã Java — gắn PROVISIONAL và chờ java-answer-verifier kiểm chứng bằng javac 25.0.1."
            )
            correct_ids = [correct_id]
        elif meta["slide"] is not None:
            s_mid, s_page, s_sec = meta["slide"]
            v_status = "VERIFIED"
            basis = "LECTURER_SLIDE_PROOF"
            v_notes = (
                f"Đề tham khảo trường ngoài PTIT INT1332 (Câu {qn}, tr. {pdf_page}; bảng đáp án tr. 21: {correct_letter}). "
                f"Lý thuyết thuần đã đối chiếu khớp trực tiếp với slide bài giảng chính thức HUST IT3100 ({s_mid} tr. {s_page}: {s_sec})."
            )
            correct_ids = [correct_id]
        else:
            v_status = "PROVISIONAL"
            basis = "COMMUNITY_OR_STUDENT_KEY"
            v_notes = (
                f"Đề tham khảo trường ngoài PTIT INT1332 (Câu {qn}, tr. {pdf_page}; bảng đáp án tr. 21: {correct_letter}). "
                "Nội dung Java bổ sung ngoài phạm vi 12 slide cốt lõi HUST IT3100 -> giữ trạng thái PROVISIONAL."
            )
            correct_ids = [correct_id]

        # Build clear per-option explanations
        opt_exps: dict[str, str] = {}
        for o in options:
            if meta.get("conflicting"):
                if o["id"] == "opt-b":
                    opt_exps[o["id"]] = "Đáp án theo bảng đáp án tài liệu PTIT (xét mức yếu giữa Tập hợp và Hợp thành/Kế thừa)."
                elif o["id"] == "opt-d":
                    opt_exps[o["id"]] = "Đáp án đúng theo đặc tả chuẩn UML: Phụ thuộc (Dependency) có mức gắn kết yếu nhất."
                else:
                    opt_exps[o["id"]] = f"Sai: {o['text']} là mối quan hệ gắn kết chặt hơn Aggregation và Dependency."
            elif o["id"] == correct_id:
                opt_exps[o["id"]] = f"Đúng: {meta['sum']}"
            else:
                opt_exps[o["id"]] = f"Sai: phương án '{o['text']}' không phù hợp với đặc tả Java/OOP trong tình huống này."

        hints = [
            (1, "Xác định chủ đề trọng tâm", f"Câu hỏi thuộc chuyên đề {meta['tp'].replace('it3100-tp-', '').replace('-', ' ')}."),
            (2, "Điểm chốt cần nhớ", meta["tip"]),
        ]

        qid = f"it3100-q-ext-ptit-{qn:03d}"
        q_order.append(qid)
        questions.append(
            make_question(
                qid=qid,
                chapter_id=meta["ch"],
                topic_id=meta["tp"],
                question_type=qtype,
                stem=stem_text,
                options=options,
                correct_option_ids=correct_ids,
                verification_status=v_status,
                answer_basis=basis,
                verification_notes=v_notes,
                source_institution="PTIT",
                supplementary_source_type="external_university",
                material_id="it3100-mat-044",
                pdf_page=pdf_page,
                orig_qnum=f"Câu {qn}",
                hust_slide_ref=meta["slide"],
                explanation_summary=meta["sum"],
                correct_reasoning=meta["rea"],
                key_takeaway=meta["tip"],
                option_explanations=opt_exps,
                hints=hints,
                difficulty=meta["diff"],
                code_blocks=code_blocks,
                capabilities=capabilities,
                competing_answers=meta.get("competing"),
                exam_ref=(exam_id, str(qn)),
                needs_java_verification=is_java,
            )
        )

    exam = {
        "id": exam_id,
        "subjectId": "it3100",
        "title": "Đề tham khảo trường ngoài (PTIT INT1332) — 100 câu trắc nghiệm OOP Java",
        "semester": "external-ptit",
        "examCode": "EXT-PTIT-INT1332-100Q",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 100,
        "actualQuestionCount": len(q_order),
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 90,
        "durationIsEstimated": True,
        "gradingNote": (
            "Tài liệu tham khảo trường ngoài (PTIT — môn INT1332, nguồn it3100-mat-044), KHÔNG phải đề thi chính thức của HUST. "
            "Bao gồm trọn bộ 100 câu Java OOP (có 10 câu mở rộng Java I/O ở Câu 51–60 ngoài 12 slide cốt lõi HUST). "
            "Các câu phân tích mã Java được đánh dấu PROVISIONAL chờ xác minh javac 25.0.1; Câu 61 (Aggregation vs Dependency) gắn CONFLICTING và không tự động trừ điểm."
        ),
        "sourceMaterialId": "it3100-mat-044",
        "pdfPageStart": 1,
        "pdfPageEnd": 21,
        "questionOrder": q_order,
        "missingQuestionNotes": [
            "Câu 61 gắn CONFLICTING do mâu thuẫn giữa bảng đáp án PTIT (Aggregation) và đặc tả UML chuẩn (Dependency là quan hệ yếu nhất)."
        ],
        "sourceType": "SAMPLE_EXAM",
        "sourceInstitution": "PTIT",
        "supplementarySourceType": "external_university",
    }
    return questions, exam


# =============================================================================
# 2. TDTU (`it3100-mat-051`, 31 unique curated Java OOP questions)
#    Excludes C++ Q24, Q35, Q36; duplicates Q19, 2nd Q29, Q39; low-quality Q9, Q16, Q17.
# =============================================================================

def build_tdtu_questions() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    exam_id = "it3100-exam-ext-tdtu-oop"
    items: list[dict[str, Any]] = [
        # (orig_q, page, ch, tp, qtype, diff, stem, opts, correct, slide, java, code, caps, conflict, sum, rea, tip, opt_exp_map, competing)
        dict(
            orig="Câu 1", page=2, ch="it3100-ch-06", tp="it3100-tp-aggregation-composition",
            qtype="true_false", diff="FOUNDATION",
            stem="Phát biểu sau Đúng hay Sai: 'Mối quan hệ HAS-A dựa trên sự kế thừa hơn là sự kết tập/sử dụng đối tượng thành phần.'",
            opts=[("A", "True (Đúng)"), ("B", "False (Sai)")], correct=["opt-b"],
            slide=("it3100-mat-006", 25, "Phân biệt Kế thừa (IS-A) và Kết tập (HAS-A)"),
            sum="Sai (False): quan hệ HAS-A dựa trên kết tập (Aggregation/Composition), còn kế thừa thể hiện quan hệ IS-A.",
            rea="Trong OOP, kế thừa (Inheritance) mô hình hóa quan hệ IS-A ('là một loại'), trong khi HAS-A ('có một') được cài đặt bằng cách chứa tham chiếu tới đối tượng của lớp khác.",
            tip="IS-A = kế thừa (`extends`); HAS-A = kết tập (chứa đối tượng thành phần).",
        ),
        dict(
            orig="Câu 2", page=2, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="true_false", diff="FOUNDATION",
            stem="Phát biểu sau Đúng hay Sai: 'Một mảng hoặc tập hợp các tham chiếu kiểu lớp cha (superclass) có thể được sử dụng để lưu trữ và truy cập hỗn hợp các đối tượng thuộc lớp cha và các lớp con.'",
            opts=[("A", "True (Đúng)"), ("B", "False (Sai)")], correct=["opt-a"],
            slide=("it3100-mat-008", 25, "Đa hình với mảng/tập hợp tham chiếu lớp cha"),
            sum="Đúng (True): nhờ Upcasting và Đa hình, một mảng kiểu lớp cha (ví dụ `Shape[]`) có thể chứa các thể hiện của chính `Shape` lẫn các lớp con như `Circle`, `Rectangle`.",
            rea="Mọi đối tượng lớp con đều thỏa quan hệ IS-A với lớp cha nên có thể gán tự động vào phần tử kiểu tham chiếu lớp cha và gọi phương thức ghi đè đa hình lúc chạy.",
            tip="Upcasting tự động cho phép quản lý tập hợp dị loại cùng chung lớp cha hoặc interface.",
        ),
        dict(
            orig="Câu 3", page=3, ch="it3100-ch-12", tp="it3100-tp-ooad-class-diagram",
            qtype="true_false", diff="FOUNDATION",
            stem="Phát biểu sau Đúng hay Sai: 'Trong UML, mối quan hệ Kết tập (Aggregation) là một hình thức đặc biệt của mối quan hệ Liên kết (Association).'",
            opts=[("A", "True (Đúng)"), ("B", "False (Sai)")], correct=["opt-a"],
            slide=("it3100-mat-012", 46, "Kết tập (Aggregation) là dạng đặc biệt của Liên kết"),
            sum="Đúng (True): Aggregation là dạng đặc biệt của Association dùng để mô tả quan hệ tổng thể – bộ phận (whole-part) lỏng.",
            rea="Slide Ch.12 HUST định nghĩa rõ: Kết tập (Aggregation) là một dạng đặc biệt của liên kết (Association) biểu diễn quan hệ 'has-a', và Hợp thành (Composition) lại là dạng mạnh hơn của Kết tập.",
            tip="Thứ bậc đặc biệt hóa trong UML: Association -> Aggregation -> Composition.",
        ),
        dict(
            orig="Câu 4", page=3, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="true_false", diff="ADVANCED",
            stem="Phát biểu sau Đúng hay Sai: 'Trong Java, một giao diện (interface) không thể chứa lớp bên trong (inner/nested class).'",
            opts=[("A", "True (Đúng)"), ("B", "False (Sai)")], correct=["opt-b"],
            slide=None, java=True,
            code="""interface OuterInterface {
    class NestedHelper {
        void ping() {
            System.out.println("Nested inside interface");
        }
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Sai (False): trong Java, một `interface` hoàn toàn có thể khai báo lớp lồng bên trong (mặc định là `public static`).",
            rea="Đặc tả ngôn ngữ Java (JLS) cho phép khai báo nested class/interface/enum bên trong một `interface`; các kiểu thành viên này mặc định là `public static`.",
            tip="Interface có thể chứa nested class (`public static` ngầm định), hằng số, phương thức abstract/default/static.",
        ),
        dict(
            orig="Câu 5", page=3, ch="it3100-ch-05", tp="it3100-tp-method-overloading",
            qtype="single_choice", diff="FOUNDATION",
            stem="Việc xác định lời gọi phương thức trong Nạp chồng phương thức (Method Overloading) được thực hiện ở giai đoạn nào?",
            opts=[("A", "Runtime (thời gian chạy)"), ("B", "Dynamic binding (liên kết động)"), ("C", "Program compilation (thời gian biên dịch)"), ("D", "Late binding (liên kết muộn)")],
            correct=["opt-c"],
            slide=("it3100-mat-008", 18, "Liên kết tĩnh (Compile-time) với Overloading"),
            sum="Nạp chồng phương thức (Overloading) được phân giải tại thời điểm biên dịch (compile-time / static binding).",
            rea="Trình biên dịch dựa trên kiểu khai báo của đối số để chọn đúng phiên bản phương thức nạp chồng ngay khi biên dịch, không chờ đến lúc chạy như Overriding.",
            tip="Overloading = Compile-time (Static/Early binding); Overriding = Runtime (Dynamic/Late binding).",
        ),
        dict(
            orig="Câu 6", page=3, ch="it3100-ch-05", tp="it3100-tp-method-overloading",
            qtype="single_choice", diff="STANDARD",
            stem="Tính đa hình ad-hoc (Ad-hoc polymorphism / đa hình biên dịch) trong Java tương ứng với kỹ thuật nào sau đây?",
            opts=[("A", "Nạp chồng phương thức (Method Overloading)"), ("B", "Ghi đè phương thức (Method Overriding)"), ("C", "Đa hình phân lớp (Subtype polymorphism)"), ("D", "Liên kết động (Dynamic binding)")],
            correct=["opt-a"],
            slide=("it3100-mat-005", 6, "Chồng phương thức"),
            sum="Đa hình ad-hoc (tùy ứng / biên dịch) tương ứng với Nạp chồng phương thức (Method Overloading).",
            rea="Method Overloading cho phép dùng cùng một tên phương thức cho các tập tham số khác nhau, được phân giải tĩnh lúc biên dịch; còn Overriding/Dynamic binding thuộc đa hình kiểu con (subtype polymorphism).",
            tip="3 nhóm đa hình thường gặp: Ad-hoc (Overloading), Subtype (Overriding/Inheritance), Parametric (Generics).",
        ),
        dict(
            orig="Câu 7", page=3, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="true_false", diff="FOUNDATION",
            stem="Phát biểu sau Đúng hay Sai: 'Lớp kế thừa (lớp con) không thể ghi đè định nghĩa của các phương thức hiện có của lớp cha bằng cách cung cấp cài đặt riêng của nó.'",
            opts=[("A", "Đúng"), ("B", "Sai")], correct=["opt-b"],
            slide=("it3100-mat-007", 6, "Định nghĩa lại / ghi đè phương thức (Overriding)"),
            sum="Sai: lớp con hoàn toàn có thể ghi đè (override) các phương thức thể hiện (không phải `private`, `static`, `final`) của lớp cha để cung cấp hành vi chuyên biệt.",
            rea="Ghi đè phương thức là cơ chế nền tảng để đạt tính đa hình lúc chạy trong kế thừa OOP.",
            tip="Lớp con được quyền override các phương thức non-private, non-static, non-final của lớp cha.",
        ),
        dict(
            orig="Câu 8", page=4, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="multiple_choice", diff="FOUNDATION",
            stem="Hai lý do phổ biến nhất để sử dụng tính Kế thừa (Inheritance) trong OOP là gì? (Chọn tất cả đáp án đúng)",
            opts=[
                ("A", "Thúc đẩy việc tái sử dụng mã nguồn (code reuse)"),
                ("B", "Thay thế hoàn toàn tính đóng gói dữ liệu"),
                ("C", "Chỉ để khai báo giao diện (interface)"),
                ("D", "Hỗ trợ tính đa hình (polymorphism)"),
            ],
            correct=["opt-a", "opt-d"],
            slide=("it3100-mat-006", 22, "Mục đích của kế thừa: tái sử dụng mã và đa hình"),
            sum="Hai mục đích cốt lõi nhất của kế thừa là tái sử dụng mã nguồn (A) và xây dựng hệ thống phân cấp phục vụ tính đa hình (D).",
            rea="Kế thừa cho phép lớp con dùng lại thuộc tính/phương thức chung từ lớp cha và cho phép đối tượng lớp con được xử lý đa hình qua tham chiếu lớp cha.",
            tip="Hai lợi ích vàng của kế thừa: Code Reuse + Polymorphism.",
        ),
        dict(
            orig="Câu 10", page=4, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="multiple_choice", diff="ADVANCED",
            stem="Xét đoạn mã Java sau (hiện đang có lỗi biên dịch tại dòng `hotel.book(2);`). Những cách sửa nào dưới đây giúp chương trình biên dịch thành công? (Chọn tất cả cách đúng)",
            opts=[
                ("A", "Thêm tham số `int size` vào phương thức `book()` ở dòng 3 của lớp `Hotel`"),
                ("B", "Bỏ đối số `2` trong lời gọi `hotel.book(2);` ở dòng 18 thành `hotel.book();`"),
                ("C", "Khởi tạo `SuperHotel hotel = new SuperHotel();` ở dòng 17 và gọi `hotel.book(2);` ở dòng 18"),
                ("D", "Không cần sửa gì, chương trình biên dịch bình thường"),
            ],
            correct=[],
            slide=None, java=True, conflict=True,
            code="""class Hotel {
    public int bookings;
    public void book() {
        bookings++;
    }
}

public class SuperHotel extends Hotel {
    public void book() {
        bookings--;
    }

    public void book(int size) {
        book();
        super.book();
        bookings += size;
    }

    public static void main(String[] args) {
        Hotel hotel = new Hotel();
        hotel.book(2);
        System.out.print(hotel.bookings);
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Câu hỏi có mâu thuẫn giữa đáp án tài liệu TDTU (chọn A) và đặc tả Java (B và C biên dịch được, còn A lại gây lỗi biên dịch mới ở dòng `super.book();`).",
            rea="Nếu làm theo A (sửa `Hotel.book()` thành `Hotel.book(int size)`), lệnh `super.book();` (không tham số) bên trong `SuperHotel.book(int)` sẽ lập tức lỗi biên dịch! Ngược lại, cách B (gọi `hotel.book();`) và cách C (đổi kiểu tham chiếu và đối tượng thành `SuperHotel`) đều giúp chương trình biên dịch và chạy hợp lệ.",
            tip="Khi sửa chữ ký phương thức ở lớp cha, luôn kiểm tra mọi lời gọi `super.method()` ở lớp con!",
            competing=[
                {
                    "optionIds": ["opt-a"],
                    "sourceLabel": "Đáp án sinh viên trong tài liệu TDTU (tr. 4)",
                    "materialId": "it3100-mat-051",
                    "pdfPage": 4,
                    "rationale": "Tài liệu TDTU ghi Ans: A (thêm `int size` vào `Hotel.book()`), nhưng bỏ sót dòng `super.book();` trong `SuperHotel.book(int)` sẽ bị hỏng khi biên dịch.",
                },
                {
                    "optionIds": ["opt-b", "opt-c"],
                    "sourceLabel": "Phân tích đặc tả Java (chờ xác minh javac 25.0.1)",
                    "materialId": "it3100-mat-051",
                    "pdfPage": 4,
                    "rationale": "Cách B gọi đúng `Hotel.book()` không tham số; cách C dùng biến kiểu `SuperHotel` có sẵn phương thức `book(int size)`. Cả B và C đều biên dịch sạch.",
                },
            ],
        ),
        dict(
            orig="Câu 11", page=4, ch="it3100-ch-01", tp="it3100-tp-class-object-interaction",
            qtype="single_choice", diff="FOUNDATION",
            stem="Trong thời gian chạy (runtime), một chương trình Java hướng đối tượng về bản chất là sự tương tác ('nói chuyện' / gửi thông điệp) giữa các đối tượng với thành phần nào?",
            opts=[("A", "Các đối tượng khác (Other objects)"), ("B", "Các phương thức khác (Other methods)"), ("C", "Các lớp khác (Other classes)"), ("D", "Các trình liên kết khác (Other binders)")],
            correct=["opt-a"],
            slide=("it3100-mat-001", 19, "Tương tác giữa các đối tượng thông qua thông điệp"),
            sum="Tại runtime, chương trình OOP vận hành bằng cách các đối tượng gửi thông điệp (gọi phương thức) tương tác với các đối tượng khác.",
            rea="Slide Ch.1 HUST nhấn mạnh mô hình tính toán hướng đối tượng là mạng lưới các đối tượng cộng tác với nhau thông qua lời gọi phương thức trên giao diện công khai.",
            tip="Chương trình OOP lúc chạy = tập các đối tượng giao tiếp với nhau qua thông điệp.",
        ),
        dict(
            orig="Câu 12", page=5, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="true_false", diff="FOUNDATION",
            stem="Phát biểu sau Đúng hay Sai: 'Nếu không có quyền sửa mã nguồn của một lớp (không phải `final`), ta vẫn có thể thay đổi hành vi của một phương thức (không phải `final`/`private`/`static`) bằng cách tạo lớp con kế thừa lớp đó và ghi đè (override) phương thức tương ứng.'",
            opts=[("A", "Đúng"), ("B", "Sai")], correct=["opt-a"],
            slide=("it3100-mat-007", 6, "Ghi đè phương thức để mở rộng/thay đổi hành vi"),
            sum="Đúng: kế thừa kết hợp ghi đè phương thức cho phép tùy chỉnh hành vi lớp cha mà không cần sửa mã nguồn gốc (tuân thủ nguyên lý Mở/Đóng).",
            rea="Miễn lớp cha và phương thức đó không bị khóa bởi `final` (và truy cập được từ lớp con), lớp con có thể `@Override` cài đặt mới.",
            tip="Đó chính là tinh thần mở rộng không cần sửa mã cũ (Open/Closed Principle).",
        ),
        dict(
            orig="Câu 13", page=5, ch="it3100-ch-12", tp="it3100-tp-ooad-class-diagram",
            qtype="single_choice", diff="FOUNDATION",
            stem="Mối quan hệ giữa `Xe (Car)` và `Chủ sở hữu (Owner)`, hoặc giữa `Tài khoản ngân hàng (BankAccount)` và `Khách hàng (Customer)` là ví dụ tiêu biểu của quan hệ nào trong UML?",
            opts=[("A", "Aggregation (Tập hợp tổng thể - bộ phận)"), ("B", "Composition (Hợp thành chặt)"), ("C", "Association (Liên kết)"), ("D", "Không thuộc loại nào")],
            correct=["opt-c"],
            slide=("it3100-mat-012", 36, "Liên kết (Association) giữa hai lớp độc lập"),
            sum="Đây là mối quan hệ Liên kết (Association) vì hai thực thể ngang hàng, có ý nghĩa nghiệp vụ liên kết nhau nhưng không phải quan hệ tổng thể – bộ phận và tồn tại độc lập.",
            rea="Khách hàng và Tài khoản, hay Chủ xe và Xe không phải mối quan hệ 'bộ phận cấu thành nên tổng thể' như Bánh xe – Ô tô (Aggregation) hay Phòng – Tòa nhà (Composition).",
            tip="Hai thực thể ngang hàng liên kết nhau -> Association; Tổng thể – bộ phận -> Aggregation/Composition.",
        ),
        dict(
            orig="Câu 14", page=5, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="true_false", diff="STANDARD",
            stem="Phát biểu sau Đúng hay Sai: 'Chỉ duy nhất đa hình phân lớp (subclass polymorphism) mới được xem là đa hình trong ngôn ngữ lập trình hướng đối tượng.'",
            opts=[("A", "Đúng"), ("B", "Sai")], correct=["opt-b"],
            slide=("it3100-mat-008", 24, "Đa hình trong lập trình hướng đối tượng"),
            sum="Sai: đa hình trong Java còn bao gồm đa hình tham số (Generics) và đa hình ad-hoc (Method Overloading), không chỉ riêng đa hình kế thừa lớp con.",
            rea="Dù đa hình kế thừa/liên kết động là trọng tâm ở runtime, khái niệm đa hình rộng hơn bao trùm cả overloading và lập trình tổng quát (generics).",
            tip="Đa hình trong Java có nhiều hình thức: Overloading, Overriding (Subtype), và Generics (Parametric).",
        ),
        dict(
            orig="Câu 15", page=5, ch="it3100-ch-05", tp="it3100-tp-method-overloading",
            qtype="single_choice", diff="ADVANCED",
            stem="Xét đoạn mã Java sau và chọn kết quả đúng khi biên dịch và thực thi:",
            opts=[("A", "int a"), ("B", "long b"), ("C", "Long a"), ("D", "Lỗi biên dịch / ngoại lệ")],
            correct=[],
            slide=None, java=True, conflict=True,
            code="""public class Main {
    public int a;
    public long b;

    public void test(long b) {
        System.out.println("long b");
    }

    public void test(int a) {
        System.out.println("int a");
    }

    public static void main(String[] args) {
        Main e = new Main();
        e.test(9 * 1000000000);
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Câu hỏi có mâu thuẫn nghiêm trọng: đáp án tài liệu TDTU ghi sai là C (`Long a`, thậm chí không xuất hiện trong mã nguồn!), còn thực tế Java thực hiện phép nhân `int * int` bị tràn số (overflow) thành giá trị `int` rồi gọi `test(int)` in ra `int a`!",
            rea="Trong Java, cả `9` và `1000000000` đều là literal kiểu `int`. Phép nhân `9 * 1000000000` được tính bằng số học 32-bit `int` (tràn âm/dương thành `410065408`, KHÔNG tự động nâng lên `long` trừ khi viết `9L * 1000000000`). Do đó biểu thức có kiểu `int` và trình biên dịch chọn `test(int a)` in ra `int a`.",
            tip="Bẫy tràn số kinh điển trong Java: `int * int` LUÔN trả về `int` kể cả khi vượt quá `Integer.MAX_VALUE`!",
            competing=[
                {
                    "optionIds": ["opt-c"],
                    "sourceLabel": "Đáp án sinh viên trong tài liệu TDTU (tr. 5)",
                    "materialId": "it3100-mat-051",
                    "pdfPage": 5,
                    "rationale": "Tài liệu TDTU ghi nhầm `Ans: C` và suy luận sai rằng giá trị vượt `int` sẽ tự biến thành `long`.",
                },
                {
                    "optionIds": ["opt-a"],
                    "sourceLabel": "Đặc tả ngôn ngữ Java JLS §15.17.1 (chờ xác minh javac 25.0.1)",
                    "materialId": "it3100-mat-051",
                    "pdfPage": 5,
                    "rationale": "Hai toán hạng đều là `int` nên `9 * 1000000000` có kiểu tĩnh `int` (bị tràn số 32-bit), khớp chính xác `test(int a)` và in ra `int a`.",
                },
            ],
        ),
        dict(
            orig="Câu 18", page=6, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="single_choice", diff="FOUNDATION",
            stem="Xét đoạn mã Java sau và chọn phát biểu đúng về quan hệ kế thừa:",
            opts=[
                ("A", "Lớp `PlayerPiece` kế thừa phương thức `movePiece()` từ lớp cha"),
                ("B", "Lớp `PlayerPiece` kế thừa phương thức công khai `displayShape()` từ `GameShape`"),
                ("C", "Lớp `GameShape` kế thừa phương thức `displayShape()` từ `PlayerPiece`"),
                ("D", "Lớp `GameShape` kế thừa phương thức `movePiece()` từ `PlayerPiece`"),
            ],
            correct=["opt-b"],
            slide=("it3100-mat-006", 36, "Cú pháp kế thừa extends trong Java"),
            java=True,
            code="""class GameShape {
    public void displayShape() {
        System.out.println("displaying shape");
    }
}

class PlayerPiece extends GameShape {
    public void movePiece() {
        System.out.println("moving game piece");
    }
}

public class TestShapes {
    public static void main(String[] args) {
        PlayerPiece shape = new PlayerPiece();
        shape.displayShape();
        shape.movePiece();
    }
}""",
            caps=["java_code_analysis"],
            sum="Lớp con `PlayerPiece` kế thừa phương thức `public void displayShape()` từ lớp cha `GameShape`, nên `shape.displayShape()` hợp lệ.",
            rea="Kế thừa có tính một chiều: lớp con (`PlayerPiece`) kế thừa thành viên không-private của lớp cha (`GameShape`), chiều ngược lại không đúng.",
            tip="`class Sub extends Super`: chỉ `Sub` kế thừa từ `Super`.",
        ),
        dict(
            orig="Câu 20", page=6, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="multiple_choice", diff="FOUNDATION",
            stem="Những khái niệm nào sau đây phù hợp để mô hình hóa thành Lớp (Class) trong thiết kế hướng đối tượng? (Chọn 3 đáp án)",
            opts=[("A", "Trắng (màu sắc)"), ("B", "Chiều dài (thuộc tính đo)"), ("C", "Lớp học (Classroom)"), ("D", "Ô tô (Car)"), ("E", "Người (Person)")],
            correct=["opt-c", "opt-d", "opt-e"],
            slide=("it3100-mat-003", 12, "Xác định Lớp vs Thuộc tính"),
            sum="`Lớp học`, `Ô tô`, và `Người` là các danh từ đại diện cho thực thể/lớp; còn `Trắng` (giá trị màu) và `Chiều dài` (thuộc tính) là thuộc tính của đối tượng.",
            rea="Khi phân tích hướng đối tượng, thực thể độc lập có trạng thái và hành vi được mô hình thành Class; tính chất/giá trị như màu trắng hay chiều dài là attribute.",
            tip="Thực thể có nhiều thuộc tính & hành vi -> Class; đơn trị như màu sắc, chiều dài -> Attribute.",
        ),
        dict(
            orig="Câu 21", page=7, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="single_choice", diff="STANDARD",
            stem="Theo tài liệu ôn tập OOP TDTU, khái niệm 'IS-A' cơ bản dựa trên cơ chế nào sau đây?",
            opts=[("A", "Kế thừa lớp (Class inheritance)"), ("B", "Triển khai giao diện (Interface implementation)"), ("C", "Cả hai (Kế thừa lớp và triển khai giao diện)"), ("D", "Không có phương án nào")],
            correct=["opt-c"],
            slide=None,
            # Note: TDTU student key said A, while in Java/OOP spec both `extends` and `implements` satisfy IS-A (`instanceof`)!
            conflict=True,
            sum="Câu hỏi có điểm tranh luận: đáp án TDTU chọn A (Kế thừa lớp), trong khi theo đặc tả Java OOP hiện đại cả `extends` lẫn `implements` đều tạo quan hệ kiểu con IS-A (C).",
            rea="Trong Java, nếu `Dog extends Animal` và `Dog implements Pet`, thì `dog instanceof Animal` và `dog instanceof Pet` đều là `true` — tức cả hai đều biểu diễn quan hệ IS-A (lớp con / thực thi giao diện).",
            tip="Trong Java, cả `extends` (lớp cha) và `implements` (interface) đều tạo quan hệ kiểu con `IS-A`.",
            competing=[
                {
                    "optionIds": ["opt-a"],
                    "sourceLabel": "Đáp án tài liệu TDTU (tr. 7)",
                    "materialId": "it3100-mat-051",
                    "pdfPage": 7,
                    "rationale": "Tài liệu TDTU chọn A theo nghĩa hẹp rằng IS-A gắn với kế thừa lớp.",
                },
                {
                    "optionIds": ["opt-c"],
                    "sourceLabel": "Đặc tả ngôn ngữ Java & chuẩn SCJP/OCP (Head First / Kathy Sierra)",
                    "materialId": "it3100-mat-007",
                    "pdfPage": 41,
                    "rationale": "Trong Java, quan hệ IS-A được thể hiện qua cả `extends` (kế thừa lớp) lẫn `implements` (triển khai giao diện).",
                },
            ],
        ),
        dict(
            orig="Câu 22", page=7, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đóng gói (Encapsulation) là quá trình gom dữ liệu (thuộc tính) và các phương thức thao tác trên dữ liệu đó vào trong một đơn vị duy nhất được gọi là gì?",
            opts=[("A", "Biến số (Variable)"), ("B", "Hàm (Function)"), ("C", "Lớp (Class)"), ("D", "Hộp (Box)")],
            correct=["opt-c"],
            slide=("it3100-mat-003", 35, "Đóng gói dữ liệu và phương thức trong Lớp"),
            sum="Lớp (Class) là đơn vị đóng gói dữ liệu (thuộc tính) và hành vi (phương thức) lại với nhau trong OOP.",
            rea="Trong Java, mọi thuộc tính và phương thức đều phải được khai báo bên trong một lớp (Class).",
            tip="Lớp là đơn vị đóng gói cơ bản nhất trong lập trình hướng đối tượng.",
        ),
        dict(
            orig="Câu 23", page=7, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đặc điểm nào của lập trình hướng đối tượng cho phép dẫn xuất (tạo ra) một lớp mới từ một lớp đã tồn tại?",
            opts=[("A", "Thừa kế (Inheritance)"), ("B", "Ẩn dữ liệu (Data hiding)"), ("C", "Đóng gói (Encapsulation)"), ("D", "Tính đa hình (Polymorphism)")],
            correct=["opt-a"],
            slide=("it3100-mat-006", 22, "Bản chất của Kế thừa"),
            sum="Tính Kế thừa (Inheritance) cho phép tạo lớp dẫn xuất (subclass) kế thừa các thành viên từ lớp cơ sở (superclass).",
            rea="Trong Java, từ khóa `extends` hiện thực tính kế thừa giữa hai lớp.",
            tip="Dẫn xuất lớp mới từ lớp cũ = Inheritance (`extends`).",
        ),
        dict(
            orig="Câu 25", page=7, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="single_choice", diff="FOUNDATION",
            stem="Khái niệm OOP nào sau đây gắn kết mã nguồn (phương thức) và dữ liệu (thuộc tính) lại với nhau, đồng thời bảo vệ dữ liệu khỏi sự truy cập tùy tiện từ bên ngoài?",
            opts=[("A", "Tính đa hình (Polymorphism)"), ("B", "Thừa kế (Inheritance)"), ("C", "Trừu tượng hóa (Abstraction)"), ("D", "Đóng gói (Encapsulation)")],
            correct=["opt-d"],
            slide=("it3100-mat-003", 35, "Đóng gói và bảo vệ dữ liệu"),
            sum="Đóng gói (Encapsulation) kết hợp dữ liệu và mã xử lý, đồng thời che giấu và bảo vệ dữ liệu bằng các chỉ định truy cập (`private`, getter/setter).",
            rea="Cơ chế này đảm bảo dữ liệu chỉ bị thay đổi thông qua các phương thức hợp lệ được kiểm soát bởi chính lớp đó.",
            tip="Gắn kết data + code và bảo vệ khỏi can thiệp ngoài = Encapsulation.",
        ),
        dict(
            orig="Câu 26", page=8, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="single_choice", diff="STANDARD",
            stem="Dự đoán kết quả biên dịch và thực thi của chương trình Java sau (lưu ý `foo()` là `public` ở lớp `Base` và `private` ở lớp `Derived`):",
            opts=[("A", "Base"), ("B", "Derived"), ("C", "Lỗi biên dịch (Compiler Error)"), ("D", "Lỗi thời gian chạy (Runtime Error)")],
            correct=["opt-c"],
            slide=("it3100-mat-007", 14, "Quy tắc phạm vi truy cập khi ghi đè"),
            java=True,
            code="""class Base {
    public void foo() {
        System.out.println("Base");
    }
}

class Derived extends Base {
    private void foo() {
        System.out.println("Derived");
    }
}

public class Main {
    public static void main(String[] args) {
        Base b = new Derived();
        b.foo();
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch (Compiler Error) vì phương thức ghi đè trong lớp con không được phép thu hẹp phạm vi truy cập so với lớp cha (`private` hẹp hơn `public`).",
            rea="Theo quy tắc Overriding của Java, chỉ định truy cập của phương thức ghi đè phải rộng bằng hoặc rộng hơn lớp cha (`public` -> chỉ được giữ `public`).",
            tip="Quy tắc ghi đè: KHÔNG bao giờ được thu hẹp access modifier (`public` -> `protected`/`default`/`private` đều lỗi biên dịch!).",
        ),
        dict(
            orig="Câu 27", page=8, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đầu ra của chương trình Java sau là gì?",
            opts=[("A", "Derived::show() called"), ("B", "Base::show() called"), ("C", "Lỗi biên dịch"), ("D", "Lỗi thời gian chạy")],
            correct=["opt-a"],
            slide=("it3100-mat-008", 20, "Liên kết động trong Java"),
            java=True,
            code="""class Base {
    public void show() {
        System.out.println("Base::show() called");
    }
}

class Derived extends Base {
    public void show() {
        System.out.println("Derived::show() called");
    }
}

public class Main {
    public static void main(String[] args) {
        Base b = new Derived();
        b.show();
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Chương trình in ra `Derived::show() called` do cơ chế liên kết động (dynamic binding) gọi phương thức của đối tượng thực tế `Derived`.",
            rea="Trong Java, tất cả phương thức thể hiện không phải `final`/`private`/`static` đều mặc định được liên kết động lúc chạy dựa trên kiểu đối tượng thực tế (`new Derived()`).",
            tip="Trong Java không cần từ khóa `virtual` như C++: phương thức instance mặc định hỗ trợ đa hình động.",
        ),
        dict(
            orig="Câu 28", page=9, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="single_choice", diff="FOUNDATION",
            stem="Cho chương trình Java sau (phương thức `show()` trong lớp `Base` được khai báo `final`). Kết quả là gì?",
            opts=[("A", "Base::show() called"), ("B", "Derived::show() called"), ("C", "Lỗi biên dịch (Compiler Error)"), ("D", "Lỗi thời gian chạy (Runtime Error)")],
            correct=["opt-c"],
            slide=("it3100-mat-007", 17, "Phương thức final không thể bị ghi đè"),
            java=True,
            code="""class Base {
    final public void show() {
        System.out.println("Base::show() called");
    }
}

class Derived extends Base {
    public void show() {
        System.out.println("Derived::show() called");
    }
}

public class Main {
    public static void main(String[] args) {
        Base b = new Derived();
        b.show();
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch (Compiler Error) vì phương thức `final` trong lớp cha `Base` không thể bị ghi đè ở lớp con `Derived`.",
            rea="Trình biên dịch báo lỗi `overridden method is final` ngay tại khai báo `show()` trong `Derived`.",
            tip="Thấy `final` trên phương thức lớp cha mà lớp con định nghĩa lại cùng chữ ký -> chắc chắn Lỗi biên dịch!",
        ),
        dict(
            orig="Câu 29", page=9, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đầu ra của chương trình Java sau (với lớp ngoại lệ tự định nghĩa `Test extends Exception`) là gì?",
            opts=[
                ("A", "Got the Test Exception\\nInside finally block"),
                ("B", "Got the Test Exception"),
                ("C", "Inside finally block"),
                ("D", "Lỗi biên dịch (Compiler Error)"),
            ],
            correct=["opt-a"],
            slide=("it3100-mat-010", 55, "Ngoại lệ tự định nghĩa và khối finally"),
            java=True,
            code="""class Test extends Exception { }

public class Main {
    public static void main(String[] args) {
        try {
            throw new Test();
        } catch (Test t) {
            System.out.println("Got the Test Exception");
        } finally {
            System.out.println("Inside finally block");
        }
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Chương trình in cả hai dòng: `Got the Test Exception` (từ khối `catch`) rồi đến `Inside finally block` (từ khối `finally`).",
            rea="Khối `try` ném `new Test()`, khối `catch(Test t)` bắt được ngoại lệ và in dòng 1, sau đó khối `finally` luôn chạy để in dòng 2.",
            tip="`try` ném ngoại lệ -> nhảy vào `catch` khớp kiểu -> luôn chạy `finally`.",
        ),
        dict(
            orig="Câu 30", page=10, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="single_choice", diff="STANDARD",
            stem="Cho đoạn chương trình Java sau (đặt `catch (Exception e)` trước `catch (ArrayIndexOutOfBoundsException e)`). Kết quả biên dịch/thực thi là gì?",
            opts=[
                ("A", "Lỗi biên dịch (Compiler Error)"),
                ("B", "Lỗi thời gian chạy (Runtime Error)"),
                ("C", "In ra ArrayIndexOutOfBoundsException"),
                ("D", "In ra error = ..."),
                ("E", "In ra toàn bộ mảng"),
            ],
            correct=["opt-a"],
            slide=("it3100-mat-010", 30, "Thứ tự các khối catch"),
            java=True,
            code="""public class Test {
    public static void main(String[] args) {
        try {
            int a[] = {1, 2, 3, 4};
            for (int i = 1; i <= 4; i++) {
                System.out.println("a[" + i + "]=" + a[i]);
            }
        } catch (Exception e) {
            System.out.println("error = " + e);
        } catch (ArrayIndexOutOfBoundsException e) {
            System.out.println("ArrayIndexOutOfBoundsException");
        }
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch (Compiler Error): `ArrayIndexOutOfBoundsException` đã bị bắt bởi lớp cha `Exception` ở khối `catch` phía trên.",
            rea="Trình biên dịch Java phát hiện khối `catch` sau không bao giờ được thực thi (`exception ArrayIndexOutOfBoundsException has already been caught`) và báo lỗi ngay lúc biên dịch.",
            tip="Luôn kiểm tra thứ tự khối `catch` trước khi trace vòng lặp: lớp cha đứng trước lớp con -> Lỗi biên dịch!",
        ),
        dict(
            orig="Câu 31", page=10, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đầu ra của chương trình Java sau khi thực hiện phép chia cho 0 là gì?",
            opts=[
                ("A", "Lỗi biên dịch"),
                ("B", "Divide by zero error"),
                ("C", "a = 0\\nDivide by zero error\\ninside the finally block"),
                ("D", "a = 0"),
                ("E", "inside the finally block"),
            ],
            correct=["opt-c"],
            slide=("it3100-mat-010", 21, "Ví dụ chia cho 0 với ArithmeticException và finally"),
            java=True,
            code="""public class Test {
    public static void main(String[] args) {
        try {
            int a = 0;
            System.out.println("a = " + a);
            int b = 20 / a;
            System.out.println("b = " + b);
        } catch (ArithmeticException e) {
            System.out.println("Divide by zero error");
        } finally {
            System.out.println("inside the finally block");
        }
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Chương trình in lần lượt 3 dòng: `a = 0`, `Divide by zero error`, và `inside the finally block`.",
            rea="Lệnh `System.out.println(\"a = \" + a)` chạy trước khi phép chia `20 / 0` ném `ArithmeticException`. Lệnh in `b` bị bỏ qua, luồng nhảy vào `catch(ArithmeticException)` rồi cuối cùng chạy `finally`.",
            tip="Các lệnh nằm SAU dòng gây ngoại lệ trong khối `try` sẽ không chạy.",
        ),
        dict(
            orig="Câu 32", page=11, ch="it3100-ch-10", tp="it3100-tp-exception-hierarchy",
            qtype="single_choice", diff="FOUNDATION",
            stem="Lớp cơ sở gốc có sẵn trong Java làm cha của tất cả các lỗi (`Error`) và ngoại lệ (`Exception`) là lớp nào?",
            opts=[("A", "Raise"), ("B", "Exception"), ("C", "Error"), ("D", "Throwable")],
            correct=["opt-d"],
            slide=("it3100-mat-010", 23, "Lớp gốc Throwable"),
            sum="`java.lang.Throwable` là lớp cha gốc của cả `Error` và `Exception` trong Java.",
            rea="Chỉ các đối tượng thuộc phân cấp `Throwable` mới có thể được ném bằng `throw` và bắt bằng `catch`.",
            tip="Cây phân cấp ngoại lệ: `Object` -> `Throwable` -> (`Error`, `Exception` -> `RuntimeException`).",
        ),
        dict(
            orig="Câu 33", page=11, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="single_choice", diff="STANDARD",
            stem="Cho đoạn chương trình Java sau với hai lớp ngoại lệ `Derived extends Base`. Kết quả biên dịch/thực thi là gì?",
            opts=[
                ("A", "Caught base class exception"),
                ("B", "Caught derived class exception"),
                ("C", "Lỗi biên dịch vì lớp dẫn xuất không thể ném được"),
                ("D", "Lỗi biên dịch vì ngoại lệ lớp cơ sở `Base` bị bắt trước lớp dẫn xuất `Derived`"),
            ],
            correct=["opt-d"],
            slide=("it3100-mat-010", 30, "Thứ tự catch với ngoại lệ kế thừa"),
            java=True,
            code="""class Base extends Exception {}
class Derived extends Base {}

public class Main {
    public static void main(String[] args) {
        try {
            throw new Derived();
        } catch (Base b) {
            System.out.println("Caught base class exception");
        } catch (Derived d) {
            System.out.println("Caught derived class exception");
        }
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch vì `catch (Base b)` đứng trước đã bao trùm luôn cả lớp con `Derived`, khiến khối `catch (Derived d)` không bao giờ đạt tới được.",
            rea="Để sửa lỗi biên dịch này, phải đảo khối `catch (Derived d)` lên trước `catch (Base b)`.",
            tip="Cả ngoại lệ chuẩn lẫn ngoại lệ tự định nghĩa đều tuân quy tắc: `catch` lớp con trước, lớp cha sau.",
        ),
        dict(
            orig="Câu 34", page=12, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="single_choice", diff="FOUNDATION",
            stem="Phát biểu nào sau đây về lớp trừu tượng (`abstract class`) trong Java là ĐÚNG?\n(I) Lớp trừu tượng không thể được dùng để khởi tạo trực tiếp đối tượng bằng `new`.\n(II) Một lớp trừu tượng được thiết kế để đóng vai trò lớp cơ sở cho các lớp con kế thừa và hoàn thiện.",
            opts=[("A", "Chỉ (I)"), ("B", "Chỉ (II)"), ("C", "Cả (I) và (II) đều sai"), ("D", "Cả (I) và (II) đều đúng")],
            correct=["opt-d"],
            slide=("it3100-mat-007", 25, "Đặc điểm của lớp trừu tượng"),
            sum="Cả (I) và (II) đều đúng: `abstract class` không thể tạo thể hiện trực tiếp và đóng vai trò lớp cha trừu tượng cho các lớp con kế thừa.",
            rea="Lớp trừu tượng có thể chứa cả phương thức trừu tượng (không thân) lẫn phương thức cụ thể, nhưng luôn phải thông qua lớp con cụ thể mới khởi tạo đối tượng được.",
            tip="Abstract class = không `new` trực tiếp được, dùng làm khuôn mẫu cha cho lớp con.",
        ),
        dict(
            orig="Câu 37", page=12, ch="it3100-ch-05", tp="it3100-tp-static-final-members",
            qtype="single_choice", diff="STANDARD",
            stem="Đầu ra của chương trình Java sau (khai báo biến cục bộ `final int i;` chưa khởi tạo ngay, sau đó gán `i = 20;`) là gì?",
            opts=[("A", "20"), ("B", "Lỗi biên dịch"), ("C", "0"), ("D", "Giá trị rác")],
            correct=["opt-a"],
            slide=("it3100-mat-005", 27, "Thành viên và biến hằng final"),
            java=True,
            code="""public class Main {
    public static void main(String[] args) {
        final int i;
        i = 20;
        System.out.println(i);
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Chương trình biên dịch thành công và in ra `20`: Java cho phép khai báo biến `final` trống (blank final) rồi gán giá trị ĐÚNG MỘT LẦN trước khi sử dụng.",
            rea="Biến cục bộ `final int i;` được phép tách rời khai báo và lần gán duy nhất `i = 20;`. Chỉ khi gán lần thứ hai mới phát sinh lỗi biên dịch.",
            tip="Blank `final` hợp lệ miễn được gán đúng 1 lần trước khi đọc.",
        ),
        dict(
            orig="Câu 38", page=12, ch="it3100-ch-05", tp="it3100-tp-static-final-members",
            qtype="single_choice", diff="FOUNDATION",
            stem="Đầu ra của chương trình Java sau khi gán giá trị hai lần cho biến `final int i;` là gì?",
            opts=[("A", "30"), ("B", "Lỗi biên dịch"), ("C", "Giá trị rác"), ("D", "0")],
            correct=["opt-b"],
            slide=("it3100-mat-005", 27, "Biến final chỉ được gán một lần"),
            java=True,
            code="""public class Main {
    public static void main(String[] args) {
        final int i;
        i = 20;
        i = 30;
        System.out.println(i);
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch (`variable i might already have been assigned`) vì biến `final` không được phép gán lại sau khi đã nhận giá trị đầu tiên.",
            rea="Lệnh `i = 20;` là lần gán hợp lệ duy nhất; lệnh `i = 30;` vi phạm tính hằng của biến `final`.",
            tip="Biến `final` chỉ được gán tối đa 1 lần.",
        ),
        dict(
            orig="Câu 40", page=13, ch="it3100-ch-03", tp="it3100-tp-access-modifiers-packages",
            qtype="single_choice", diff="FOUNDATION",
            stem="Điều nào sau đây là lợi ích của gói (`package`) trong Java?",
            opts=[
                ("A", "Tránh xung đột tên giữa các lớp thuộc các mô-đun khác nhau"),
                ("B", "Cho phép giới hạn phạm vi truy cập mức gói (`package-private` / `default`) cho thành viên lớp"),
                ("C", "Cho phép ẩn các lớp phụ trợ chỉ dùng nội bộ bên trong gói (không khai báo `public`)"),
                ("D", "Tất cả các phương án trên"),
            ],
            correct=["opt-d"],
            slide=("it3100-mat-003", 20, "Package – gói trong Java"),
            sum="Tất cả các phương án trên (D) đều là vai trò chính của `package` trong Java: quản lý không gian tên, tổ chức mô-đun và kiểm soát phạm vi truy cập mức gói.",
            rea="Hai lớp cùng tên (ví dụ `java.util.Date` và `java.sql.Date`) cùng tồn tại không xung đột nhờ thuộc hai package khác nhau; ngoài ra các lớp/thành viên không ghi access modifier chỉ hiển thị bên trong cùng package.",
            tip="Package giải quyết 3 bài toán: tổ chức mã, tránh trùng tên lớp, và kiểm soát truy cập mức gói.",
        ),
    ]

    questions: list[dict[str, Any]] = []
    q_order: list[str] = []
    for idx, it in enumerate(items, start=1):
        qid = f"it3100-q-ext-tdtu-{idx:03d}"
        q_order.append(qid)
        options = make_options(it["opts"])
        is_java = bool(it.get("java"))
        is_conflict = bool(it.get("conflict"))
        code_blocks = [make_code_block(it["code"])] if it.get("code") else None

        if is_conflict:
            v_status = "CONFLICTING"
            basis = "CONFLICTING_SOURCES"
            v_notes = (
                f"Đề tham khảo trường ngoài TDTU ({it['orig']}, tr. {it['page']}). "
                "Mâu thuẫn giữa đáp án sinh viên TDTU và đặc tả Java — gắn CONFLICTING"
                + (" (chờ javac 25.0.1 xác minh thực thi)." if is_java else ".")
            )
        elif is_java:
            v_status = "PROVISIONAL"
            basis = "COMMUNITY_OR_STUDENT_KEY"
            v_notes = (
                f"Đề tham khảo trường ngoài TDTU ({it['orig']}, tr. {it['page']}). "
                "Câu hỏi phân tích mã Java — gắn PROVISIONAL, chờ java-answer-verifier kiểm chứng bằng javac 25.0.1."
            )
        elif it.get("slide") is not None:
            s_mid, s_page, s_sec = it["slide"]
            v_status = "VERIFIED"
            basis = "LECTURER_SLIDE_PROOF"
            v_notes = (
                f"Đề tham khảo trường ngoài TDTU ({it['orig']}, tr. {it['page']}). "
                f"Lý thuyết khớp trực tiếp với slide bài giảng HUST IT3100 ({s_mid} tr. {s_page}: {s_sec})."
            )
        else:
            v_status = "PROVISIONAL"
            basis = "COMMUNITY_OR_STUDENT_KEY"
            v_notes = f"Đề tham khảo trường ngoài TDTU ({it['orig']}, tr. {it['page']}). Chờ đối chiếu bổ sung."

        opt_exps: dict[str, str] = {}
        correct_set = set(it["correct"])
        for o in options:
            if is_conflict:
                opt_exps[o["id"]] = f"Xem đối chiếu các nguồn mâu thuẫn trong phần giải thích cho phương án '{o['text']}'."
            elif o["id"] in correct_set:
                opt_exps[o["id"]] = f"Đúng: {it['sum']}"
            else:
                opt_exps[o["id"]] = f"Sai: phương án '{o['text']}' không đúng theo quy tắc OOP/Java."

        questions.append(
            make_question(
                qid=qid,
                chapter_id=it["ch"],
                topic_id=it["tp"],
                question_type=it["qtype"],
                stem=it["stem"],
                options=options,
                correct_option_ids=it["correct"],
                verification_status=v_status,
                answer_basis=basis,
                verification_notes=v_notes,
                source_institution="TDTU",
                supplementary_source_type="external_university",
                material_id="it3100-mat-051",
                pdf_page=it["page"],
                orig_qnum=it["orig"],
                hust_slide_ref=it.get("slide"),
                explanation_summary=it["sum"],
                correct_reasoning=it["rea"],
                key_takeaway=it["tip"],
                option_explanations=opt_exps,
                hints=[
                    (1, "Định hướng phân tích", f"Tập trung vào kiến thức chương {it['ch'][-2:]} về {it['tp'].replace('it3100-tp-', '').replace('-', ' ')}."),
                    (2, "Gợi ý chốt đáp án", it["tip"]),
                ],
                difficulty=it["diff"],
                code_blocks=code_blocks,
                capabilities=it.get("caps"),
                competing_answers=it.get("competing"),
                exam_ref=(exam_id, it["orig"].replace("Câu ", "")),
                needs_java_verification=is_java,
            )
        )

    exam = {
        "id": exam_id,
        "subjectId": "it3100",
        "title": "Đề tham khảo trường ngoài (TDTU) — Trắc nghiệm ôn tập OOP Java",
        "semester": "external-tdtu",
        "examCode": "EXT-TDTU-OOP-JAVA",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 40,
        "actualQuestionCount": len(q_order),
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 45,
        "durationIsEstimated": True,
        "gradingNote": (
            "Tài liệu tham khảo trường ngoài (Đại học Tôn Đức Thắng, nguồn it3100-mat-051), KHÔNG phải đề thi HUST. "
            "Đã lọc bỏ 3 câu C++ (Câu 24, 35, 36), 3 câu trùng lặp nội bộ (Câu 19, câu 29 lặp, Câu 39) và 3 câu dịch máy mơ hồ (Câu 9, 16, 17). "
            "Câu 10, 15, 21 gắn CONFLICTING do phát hiện lỗi trong đáp án sinh viên TDTU; các câu mã Java chờ xác minh javac 25.0.1."
        ),
        "sourceMaterialId": "it3100-mat-051",
        "pdfPageStart": 2,
        "pdfPageEnd": 13,
        "questionOrder": q_order,
        "missingQuestionNotes": [
            "Loại bỏ 3 câu C++ không thuộc phạm vi Java IT3100: Câu 24 (đa hình C++), Câu 35 và Câu 36 (hàm ảo thuần túy `= 0` C++).",
            "Loại bỏ 3 câu trùng lặp nguyên văn trong chính file PDF: Câu 19 (= Câu 18), bản lặp Câu 29, Câu 39 (= Câu 28).",
            "Loại bỏ 3 câu dịch máy tối nghĩa hoặc thiếu khách quan: Câu 9, Câu 16, Câu 17.",
        ],
        "sourceType": "SAMPLE_EXAM",
        "sourceInstitution": "TDTU",
        "supplementarySourceType": "external_university",
    }
    return questions, exam


# =============================================================================
# 3. UET-VNU INT2204 (`it3100-mat-053`, `054`, `055`, `056`)
#    Rich multiple-choice, true/false, short_answer, and written_code problems!
#    Note: UET PDFs have NO official key (only unverified handwritten student ticks,
#    several of which are demonstrably wrong), so ALL UET items stay PROVISIONAL
#    (and Java code / written Java solutions flagged needsJavaVerification=True).
# =============================================================================

def build_uet_questions() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ex_d1 = "it3100-exam-ext-uet-final-d1"
    ex_2223 = "it3100-exam-ext-uet-final-2223"
    ex_mid = "it3100-exam-ext-uet-midterm-2021"

    questions: list[dict[str, Any]] = []
    order_d1: list[str] = []
    order_2223: list[str] = []
    order_mid: list[str] = []
    seq = 0

    def add_uet(exam_target: str, orig_num: str, **kwargs: Any) -> str:
        nonlocal seq
        seq += 1
        qid = f"it3100-q-ext-uet-{seq:03d}"
        if exam_target == ex_d1:
            order_d1.append(qid)
        elif exam_target == ex_2223:
            order_2223.append(qid)
        elif exam_target == ex_mid:
            order_mid.append(qid)
        questions.append(
            make_question(
                qid=qid,
                source_institution="UET-VNU",
                supplementary_source_type="external_university",
                exam_ref=(exam_target, orig_num),
                **kwargs,
            )
        )
        return qid

    # --- A. UET-VNU Đề 1 Cuối kỳ (`it3100-mat-053`) ---
    d1_mcqs = [
        dict(
            num="1.1", page=2, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu đúng về từ khóa `final` trong Java:",
            opts=[
                ("A", "Phương thức được khai báo là `final` thì không thể bị ghi đè (overridden)"),
                ("B", "Lớp được khai báo là `final` thì không thể có lớp con"),
                ("C", "Một lớp là `final` thì không thể là lớp con của các lớp khác"),
                ("D", "Không thể thay đổi (gán lại) giá trị của biến `final` sau khi đã khởi tạo"),
            ],
            correct=["opt-a", "opt-b", "opt-d"],
            slide=("it3100-mat-007", 17, "Từ khóa final với lớp, phương thức, biến"),
            sum="Các phát biểu đúng là A, B và D. Phát biểu C sai vì một lớp `final` vẫn có thể kế thừa từ lớp cha khác (ví dụ `String` là `final` nhưng vẫn kế thừa `Object`).",
            rea="`final` ngăn việc mở rộng xuống dưới (lớp con kế thừa hoặc ghi đè), chứ không cấm lớp đó kế thừa từ lớp trên nó.",
            tip="Lớp `final` CÓ THỂ có lớp cha (như `Object`), chỉ KHÔNG THỂ có lớp con.",
        ),
        dict(
            num="1.2", page=2, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="multiple_choice", diff="STANDARD",
            stem="Trong các phát biểu sau, những phát biểu nào đúng về một lớp có chứa phương thức trừu tượng trong Java?",
            opts=[
                ("A", "Không thể khai báo phương thức khởi tạo (constructor) trong lớp này"),
                ("B", "Lớp này bắt buộc phải khai báo với từ khóa `abstract`"),
                ("C", "Không thể khai báo bất kỳ biến thực thể (instance variable) nào trong lớp này"),
                ("D", "Không thể khởi tạo trực tiếp đối tượng từ chính lớp này"),
            ],
            correct=["opt-b", "opt-d"],
            slide=("it3100-mat-007", 27, "Quy tắc lớp trừu tượng"),
            sum="Đúng là B và D: lớp chứa ít nhất 1 phương thức `abstract` bắt buộc phải là `abstract class` và không thể `new` trực tiếp, nhưng vẫn có thể khai báo constructor và biến thực thể bình thường.",
            rea="A và C sai vì `abstract class` vẫn có thể có thuộc tính (cả `private`/`protected`/`public`) và constructor để lớp con gọi qua `super(...)`.",
            tip="Chứa abstract method => lớp PHẢI `abstract`; ngược lại lớp `abstract` có thể không chứa abstract method nào.",
        ),
        dict(
            num="1.3", page=2, ch="it3100-ch-04", tp="it3100-tp-constructors-this",
            qtype="multiple_choice", diff="ADVANCED",
            stem="Phát biểu nào đúng về phương thức khởi tạo được khai báo `private` (private constructor) trong Java?",
            opts=[
                ("A", "Lớp chỉ chứa các constructor `private` không thể được kế thừa bởi lớp bên ngoài khác"),
                ("B", "Private constructor tự động ngăn mọi thay đổi lên tất cả thành viên của lớp từ bên ngoài"),
                ("C", "Phương thức khởi tạo không được phép khai báo `private`"),
                ("D", "Lớp có constructor `private` không cho phép gọi `new` tạo thể hiện từ bên ngoài lớp"),
            ],
            correct=["opt-a", "opt-d"],
            slide=("it3100-mat-004", 12, "Phạm vi truy cập của constructor"),
            sum="Đúng là A và D: constructor `private` chặn cả việc gọi `new` từ bên ngoài lẫn việc lớp ngoài gọi `super(...)` để kế thừa (thường dùng cho lớp tiện ích `Math` hoặc Singleton).",
            rea="Trong Java, constructor hoàn toàn được phép khai báo `private` (nên C sai). Khi mọi constructor đều `private`, lớp con bên ngoài không thể gọi `super()` nên không thể kế thừa. B sai vì các thuộc tính `public` (nếu có) vẫn thay đổi được.",
            tip="Constructor `private` = không `new` từ ngoài + lớp ngoài không `extends` được.",
        ),
        dict(
            num="1.4", page=2, ch="it3100-ch-10", tp="it3100-tp-exception-hierarchy",
            qtype="multiple_choice", diff="FOUNDATION",
            stem="Nhận định nào đúng về `RuntimeException` và các lớp con của lớp đó trong Java?",
            opts=[
                ("A", "`IOException` là lớp con của `RuntimeException`"),
                ("B", "Người lập trình bắt buộc phải sử dụng khối `try/catch` cho `RuntimeException`"),
                ("C", "Nếu một phương thức ném `RuntimeException`, việc sử dụng khối `try/catch` là không bắt buộc"),
                ("D", "Không thể bắt được `RuntimeException` bằng khối `try/catch`"),
            ],
            correct=["opt-c"],
            slide=("it3100-mat-010", 26, "RuntimeException là Unchecked Exception"),
            sum="Chỉ có C đúng: `RuntimeException` là Unchecked Exception nên trình biên dịch không bắt buộc dùng `try/catch` hay `throws`, nhưng ta vẫn có thể bắt nó bằng `try/catch` nếu muốn.",
            rea="`IOException` là Checked Exception (kế thừa trực tiếp `Exception`, không phải `RuntimeException`). B sai vì không bắt buộc; D sai vì vẫn bắt được bình thường.",
            tip="Unchecked Exception = không bắt buộc bắt, NHƯNG vẫn bắt được bằng `try/catch`.",
        ),
        dict(
            num="1.5", page=2, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="multiple_choice", diff="STANDARD",
            stem="Xét một lớp `C` khai báo cài đặt giao diện `IFace` (`class C implements IFace`). Phát biểu nào đúng?",
            opts=[
                ("A", "Nếu lớp `C` không cài đặt hết các phương thức trừu tượng trong `IFace`, lớp `C` bắt buộc phải khai báo là lớp trừu tượng (`abstract`)"),
                ("B", "Mọi lớp cài đặt `IFace` (kể cả lớp trừu tượng) đều bắt buộc cài đặt mọi phương thức của `IFace`"),
                ("C", "Lớp cụ thể `C` chỉ cần cài đặt ít nhất một phương thức trong `IFace`"),
                ("D", "Lớp `C` chỉ được phép chứa các phương thức đã khai báo trong `IFace`"),
            ],
            correct=["opt-a"],
            slide=("it3100-mat-007", 48, "Cài đặt giao diện trong lớp cụ thể và lớp trừu tượng"),
            sum="Chỉ có A đúng: lớp không cài đặt hết các phương thức trừu tượng của `IFace` phải là `abstract class`; lớp cụ thể mới phải cài đặt toàn bộ và có thể bổ sung thêm phương thức riêng.",
            rea="B sai vì `abstract class` cài đặt `IFace` có thể để lại một số phương thức cho lớp con; C sai với lớp cụ thể; D sai vì lớp `C` tự do thêm thuộc tính/phương thức riêng.",
            tip="Cài đặt thiếu phương thức interface => lớp phải gắn `abstract`.",
        ),
        dict(
            num="1.6", page=2, ch="it3100-ch-08", tp="it3100-tp-upcasting-downcasting",
            qtype="multiple_choice", diff="STANDARD",
            stem="Nếu lớp `C` kế thừa từ lớp `B` và lớp `B` kế thừa từ lớp `A` (`C extends B`, `B extends A`) thì phát biểu nào đúng về một đối tượng thực sự được tạo từ lớp `B` (`new B()`)?",
            opts=[
                ("A", "Đối tượng lớp `B` có thể được chuyển kiểu lên (upcasting) thành kiểu `A` hoặc chuyển kiểu xuống (downcasting) thành công sang kiểu `C`"),
                ("B", "Đối tượng lớp `B` có thể chuyển kiểu xuống `A` hoặc chuyển kiểu lên `C`"),
                ("C", "Đối tượng lớp `B` có thể chuyển kiểu xuống thành đối tượng lớp `A`"),
                ("D", "Đối tượng lớp `B` có thể được chuyển kiểu lên (upcasting) thành kiểu lớp `A`"),
            ],
            correct=["opt-d"],
            slide=("it3100-mat-008", 8, "Upcasting và Downcasting"),
            sum="Chỉ D đúng: một đối tượng thực tế `new B()` luôn chuyển kiểu lên (upcasting) được sang lớp cha `A`, nhưng KHÔNG thể downcast thành công xuống lớp con `C` (sẽ ném `ClassCastException`).",
            rea="Lên cha (`B -> A`) là Upcasting; xuống con (`B -> C`) là Downcasting và chỉ thành công nếu đối tượng thực tế vốn được khởi tạo là `C` (hoặc lớp con của `C`).",
            tip="Upcasting (con -> cha) luôn an toàn; Downcasting `new B()` sang `C` gây `ClassCastException`.",
        ),
        dict(
            num="1.7", page=3, ch="it3100-ch-01", tp="it3100-tp-java-platform-jvm",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu đúng về Máy ảo Java (Java Virtual Machine — JVM):",
            opts=[
                ("A", "Biên dịch các tệp mã nguồn `*.java` thành `*.class`"),
                ("B", "Thực thi các tệp bytecode Java `*.class`"),
                ("C", "Có thể cài đặt/chạy đồng thời nhiều máy ảo Java trên một máy tính"),
                ("D", "Đóng vai trò lớp trung gian giữa chương trình Java đang thực thi và hệ điều hành"),
            ],
            correct=["opt-b", "opt-c", "opt-d"],
            slide=("it3100-mat-001", 34, "Kiến trúc nền tảng Java và JVM"),
            sum="B, C và D đúng. A sai vì trình biên dịch `javac` mới là công cụ dịch `*.java` thành bytecode `*.class`.",
            rea="Mỗi ứng dụng Java đang chạy sinh ra một tiến trình JVM riêng làm trung gian giữa bytecode và hệ điều hành.",
            tip="Nhớ tách vai trò: `javac` dịch `.java` -> `.class`; JVM thực thi `.class`.",
        ),
        dict(
            num="1.8", page=3, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="multiple_choice", diff="STANDARD",
            stem="Lớp cụ thể `B` kế thừa từ lớp cụ thể `A`. Sau câu lệnh `A obj = new B();`, những phát biểu nào đúng?",
            opts=[
                ("A", "Thông qua `obj` có thể gọi trực tiếp mọi phương thức `public` chỉ được định nghĩa riêng trong `B`"),
                ("B", "Thông qua `obj` có thể gọi mọi phương thức `public` được khai báo trong `A`"),
                ("C", "Nếu cả `A` và `B` cùng định nghĩa phương thức thực thể `m()` (ghi đè), `obj.m()` sẽ thực thi phiên bản trong `A`"),
                ("D", "Nếu cả `A` và `B` cùng định nghĩa phương thức thực thể `m()` (ghi đè), `obj.m()` sẽ thực thi phiên bản trong `B`"),
            ],
            correct=["opt-b", "opt-d"],
            slide=("it3100-mat-008", 20, "Kiểu khai báo vs Kiểu thực tế trong liên kết động"),
            java=True,
            code="""class A {
    public void m() { System.out.println("A.m"); }
}
class B extends A {
    @Override
    public void m() { System.out.println("B.m"); }
    public void onlyB() { System.out.println("onlyB"); }
}
// A obj = new B();
// obj.m(); // gọi B.m()""",
            caps=["java_code_analysis"],
            sum="Đúng là B và D: trình biên dịch kiểm tra danh sách phương thức được phép gọi theo kiểu khai báo `A`, còn lúc chạy liên kết động gọi cài đặt ghi đè trong kiểu thực tế `B`.",
            rea="Muốn gọi phương thức riêng của `B` như `onlyB()`, phải ép kiểu xuống `((B) obj).onlyB()` nên A sai. C sai với phương thức instance bị override.",
            tip="Kiểu khai báo (`A`) quyết định GỌI ĐƯỢC GÌ lúc biên dịch; Kiểu thực tế (`B`) quyết định CHẠY PHIÊN BẢN NÀO lúc runtime!",
        ),
        dict(
            num="1.9", page=3, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="multiple_choice", diff="STANDARD",
            stem="Lớp cụ thể `B` kế thừa từ lớp trừu tượng `A`. Khi thực thi câu lệnh `A obj = new B();`, những phát biểu nào sau đây đúng?",
            opts=[
                ("A", "Phương thức khởi tạo của cả lớp `A` và lớp `B` đều được gọi"),
                ("B", "Chỉ có phương thức khởi tạo của lớp `B` được gọi"),
                ("C", "Chỉ có phương thức khởi tạo của lớp `A` được gọi"),
                ("D", "Phương thức khởi tạo của lớp `A` thực hiện xong trước thân phương thức khởi tạo của lớp `B`"),
            ],
            correct=["opt-a", "opt-d"],
            slide=("it3100-mat-006", 44, "Thứ tự gọi constructor trong cây kế thừa"),
            java=True,
            code="""abstract class A {
    A() { System.out.println("A constructor"); }
}
class B extends A {
    B() { System.out.println("B constructor"); }
}
// A obj = new B(); -> in "A constructor" rồi "B constructor" """,
            caps=["java_code_analysis"],
            sum="Đúng là A và D: constructor của lớp cha trừu tượng `A` luôn được gọi và hoàn tất trước thân constructor của lớp con `B`.",
            rea="Ngay cả khi `A` là `abstract`, phần trạng thái kế thừa từ `A` vẫn phải được khởi tạo trước thông qua lời gọi `super()` ngầm định hoặc tường minh ở đầu constructor `B`.",
            tip="Chuỗi khởi tạo luôn chạy từ lớp cha trên cùng xuống lớp con cuối cùng.",
        ),
        dict(
            num="1.10", page=3, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="multiple_choice", diff="STANDARD",
            stem="Trong lớp con, từ khóa `super` có thể được sử dụng để làm gì? (Chọn phát biểu đúng nhất)",
            opts=[
                ("A", "Gọi tất cả các phương thức (kể cả `private`) của lớp cha"),
                ("B", "Gọi các phương thức không phải là `private` (và phù hợp phạm vi gói) và phương thức khởi tạo của lớp cha"),
                ("C", "Chỉ gọi được các phương thức `public` của lớp cha"),
                ("D", "Chỉ gọi được các phương thức khởi tạo của lớp cha"),
            ],
            correct=["opt-b"],
            slide=("it3100-mat-007", 13, "Từ khóa super trong lớp con"),
            sum="Đúng là B: `super` gọi được constructor lớp cha (`super(...)`) và các phương thức/thuộc tính không phải `private` được kế thừa (như `public`, `protected`, hoặc `default` nếu cùng gói).",
            rea="A sai vì thành viên `private` không thể truy cập từ lớp con; C sai vì `protected` cũng gọi được qua `super`; D sai vì còn dùng `super.method()` và `super.field`.",
            tip="`super(...)` gọi constructor cha; `super.member` truy cập thành viên non-private của lớp cha.",
        ),
    ]
    for it in d1_mcqs:
        is_java = bool(it.get("java"))
        options = make_options(it["opts"])
        cset = set(it["correct"])
        opt_exps = {
            o["id"]: (f"Đúng: {it['sum']}" if o["id"] in cset else f"Sai: phương án '{o['text']}' không đúng theo đặc tả Java.")
            for o in options
        }
        add_uet(
            ex_d1, it["num"],
            chapter_id=it["ch"], topic_id=it["tp"], question_type=it["qtype"],
            stem=it["stem"], options=options, correct_option_ids=it["correct"],
            verification_status="PROVISIONAL",
            answer_basis="INDEPENDENT_SOLVE",
            verification_notes=(
                f"Đề tham khảo trường ngoài UET-VNU INT2204 Đề 1 (Câu {it['num']}, it3100-mat-053 tr. {it['page']}). "
                "Đề gốc không có đáp án chính thức (chỉ có nét bút sinh viên chưa kiểm chứng) -> giữ PROVISIONAL"
                + (", chờ javac 25.0.1 xác minh." if is_java else " với đối chiếu slide HUST IT3100.")
            ),
            material_id="it3100-mat-053", pdf_page=it["page"], orig_qnum=f"Câu {it['num']}",
            hust_slide_ref=it.get("slide"),
            explanation_summary=it["sum"], correct_reasoning=it["rea"], key_takeaway=it["tip"],
            option_explanations=opt_exps,
            hints=[
                (1, "Lưu ý dạng chọn nhiều đáp án", "Đọc kỹ từng phát biểu độc lập; có thể có 1 hoặc nhiều phương án đúng."),
                (2, "Gợi ý chốt", it["tip"]),
            ],
            difficulty=it["diff"],
            code_blocks=[make_code_block(it["code"])] if it.get("code") else None,
            capabilities=it.get("caps"),
            needs_java_verification=is_java,
        )

    # UET Đề 1 Written problems (Câu 2, Câu 3, Câu 4a)
    add_uet(
        ex_d1, "2",
        chapter_id="it3100-ch-08", topic_id="it3100-tp-dynamic-binding-polymorphism",
        extra_topic_ids=["it3100-tp-exception-hierarchy", "it3100-tp-upcasting-downcasting"],
        question_type="written_code",
        stem=(
            "[Tự luận OOP Java — UET-VNU Đề 1, Câu 2]\n"
            "a) Cho ví dụ mã Java minh họa sự khác nhau giữa liên kết tĩnh (static binding) và liên kết động (dynamic binding) kèm giải thích.\n"
            "b) Phân biệt ngoại lệ được kiểm tra (Checked Exception) và không được kiểm tra (Unchecked Exception), kèm ví dụ.\n"
            "c) Cho ví dụ mã Java minh họa một trường hợp chuyển kiểu xuống (downcasting) không thành công gây `ClassCastException`."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận UET-VNU INT2204 Đề 1 (it3100-mat-053 tr. 3). Chế độ SELF_CHECK có rubric và mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-053", pdf_page=3, orig_qnum="Câu 2",
        hust_slide_ref=("it3100-mat-008", 18, "Liên kết tĩnh, liên kết động và Downcasting"),
        explanation_summary="Liên kết tĩnh gắn lời gọi hàm lúc biên dịch (private/static/final/overload), liên kết động gắn lúc chạy (override); Checked Exception phải xử lý/khai báo lúc biên dịch; Downcasting sai kiểu thực tế gây ClassCastException.",
        correct_reasoning="Ba ý của Câu 2 kiểm tra trực tiếp 3 trụ cột thực hành Java OOP thường gặp ở cả đề thi cuối kỳ HUST và UET: binding, phân loại ngoại lệ và an toàn ép kiểu.",
        key_takeaway="Phân biệt rõ lúc biên dịch (static binding, checked exception) vs lúc chạy (dynamic binding, unchecked exception, ClassCastException).",
        hints=[
            (1, "Ý a (Binding)", "So sánh phương thức `static` (hoặc overloading) với phương thức instance bị `@Override` khi gọi qua biến kiểu lớp cha `Parent p = new Child();`."),
            (2, "Ý b & c", "Checked: `IOException` (bắt buộc `try/catch` hoặc `throws`); Unchecked: `ArithmeticException`/`NullPointerException`. Downcasting lỗi: `Animal a = new Cat(); Dog d = (Dog) a;`."),
        ],
        difficulty="STANDARD",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "mixed",
            "starterCode": """class Animal {
    static void info() { System.out.println("Static Animal"); }
    void sound() { System.out.println("Animal sound"); }
}
// Hoàn thiện Dog, Cat và các ví dụ a, b, c""",
            "modelSolution": """import java.io.IOException;

class Animal {
    static void info() { System.out.println("Static Animal"); }
    void sound() { System.out.println("Animal sound"); }
}

class Dog extends Animal {
    static void info() { System.out.println("Static Dog"); }
    @Override
    void sound() { System.out.println("Woof"); }
}

class Cat extends Animal {}

public class BindingAndCastDemo {
    static void checkedDemo() throws IOException {
        throw new IOException("Checked: bắt buộc khai báo throws hoặc try/catch");
    }

    public static void main(String[] args) {
        // (a) Static binding vs Dynamic binding
        Animal a = new Dog();
        a.info();   // Liên kết tĩnh (static): in "Static Animal"
        a.sound();  // Liên kết động (override): in "Woof"

        // (b) Unchecked Exception không bắt buộc try/catch
        try {
            int x = 10 / 0; // ArithmeticException (Unchecked)
        } catch (ArithmeticException e) {
            System.out.println("Unchecked: " + e.getClass().getSimpleName());
        }

        // (c) Downcasting thất bại -> ClassCastException
        Animal pet = new Cat();
        try {
            Dog wrong = (Dog) pet; // Lỗi runtime!
        } catch (ClassCastException e) {
            System.out.println("Downcast fail: " + e.getClass().getSimpleName());
        }
    }
}""",
            "modelCodeBlock": make_code_block("""import java.io.IOException;

class Animal {
    static void info() { System.out.println("Static Animal"); }
    void sound() { System.out.println("Animal sound"); }
}

class Dog extends Animal {
    static void info() { System.out.println("Static Dog"); }
    @Override
    void sound() { System.out.println("Woof"); }
}

class Cat extends Animal {}

public class BindingAndCastDemo {
    static void checkedDemo() throws IOException {
        throw new IOException("Checked exception");
    }

    public static void main(String[] args) {
        Animal a = new Dog();
        a.info();   // Static binding -> Static Animal
        a.sound();  // Dynamic binding -> Woof

        Animal pet = new Cat();
        // Dog d = (Dog) pet; // Ném ClassCastException lúc chạy
    }
}""", filename="BindingAndCastDemo.java"),
            "rubric": [
                {"id": "rub-binding", "criterion": "Minh họa đúng liên kết tĩnh (`static`/`private`/`final`/overload) vs liên kết động (override qua tham chiếu cha)", "pointsWeight": 40, "required": True},
                {"id": "rub-exception", "criterion": "Phân biệt chính xác Checked (`IOException`, kiểm tra lúc biên dịch) vs Unchecked (`RuntimeException`, lúc chạy) kèm ví dụ", "pointsWeight": 35, "required": True},
                {"id": "rub-downcast", "criterion": "Viết đúng ví dụ Downcasting thất bại ném `ClassCastException` và nêu cách phòng tránh bằng `instanceof`", "pointsWeight": 25, "required": True},
            ],
            "commonErrors": [
                "Nhầm phương thức `static` có thể bị override đa hình như phương thức thể hiện.",
                "Lấy nhầm `NullPointerException` làm ví dụ Checked Exception.",
            ],
            "suggestedMinutes": 15,
            "placeholder": "Trình bày giải thích ngắn gọn và mã Java minh họa cho cả 3 ý a, b, c...",
        },
    )

    add_uet(
        ex_d1, "3",
        chapter_id="it3100-ch-12", topic_id="it3100-tp-ooad-class-diagram",
        extra_topic_ids=["it3100-tp-abstract-class-interface", "it3100-tp-dynamic-binding-polymorphism"],
        question_type="written_code",
        stem=(
            "[Thiết kế OOP & Cài đặt Java — UET-VNU Đề 1 & Đề 2, Câu 3]\n"
            "Mô phỏng hệ thống lưu trữ `FS` gồm nhiều đĩa (`Disk`). Mỗi `Disk` có tên (`name`), dung lượng tổng (`capacity`, KB) và chứa danh sách các phần tử gồm `Folder`, `File` và `Shortcut`.\n"
            "- `Folder` có tên và chứa danh sách `File`, `Shortcut` và các `Folder` con.\n"
            "- `File` có tên, kích thước (`size`, KB) và loại tệp (`binary` hoặc `text`).\n"
            "- `Shortcut` có tên, kích thước cố định `1` KB và tham chiếu tới phần tử nguồn (`Folder` hoặc `File`).\n\n"
            "Yêu cầu:\n"
            "a) Thiết kế phân cấp lớp/giao diện (`FSItem`, `File`, `Folder`, `Shortcut`, `Disk`, `FS`) áp dụng tính đa hình (mẫu Composite).\n"
            "b) Cài đặt phương thức `getSize()` cho từng phần tử và `getFreeSpace()` trong `Disk` để tính dung lượng trống còn lại của đĩa."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận thiết kế lớp xuất hiện ở cả UET-VNU Đề 1 (it3100-mat-053 tr. 4) và Đề 2 (it3100-mat-056 tr. 3-4). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-053", pdf_page=4, orig_qnum="Câu 3",
        extra_source_refs=[{"materialId": "it3100-mat-056", "pdfPage": 3, "originalQuestionNumber": "Câu 3", "evidenceType": "EXAM_PAPER"}],
        hust_slide_ref=("it3100-mat-012", 61, "Thiết kế lớp trừu tượng và đa hình từ bài toán thực tế"),
        explanation_summary="Tạo lớp trừu tượng chung `FSItem` (có `name` và phương thức trừu tượng `getSize()`), cho `File`, `Folder`, `Shortcut` cùng kế thừa để `Folder` và `Disk` tính tổng dung lượng đệ quy đa hình mà không cần `instanceof`.",
        correct_reasoning="Khi `Folder` giữ `List<FSItem>`, lời gọi `item.getSize()` tự động cộng kích thước tệp, 1 KB của shortcut, và đệ quy vào toàn bộ thư mục con. `Disk.getFreeSpace()` chỉ cần lấy `capacity - usedSpace`.",
        key_takeaway="Dùng lớp cha trừu tượng chung (mẫu Composite) để duyệt cây thư mục đệ quy sạch bằng đa hình.",
        hints=[
            (1, "Lớp cha trừu tượng chung", "Đặt `abstract class FSItem { protected String name; public abstract long getSize(); }` làm gốc chung cho `File`, `Folder`, `Shortcut`."),
            (2, "Tính `getFreeSpace()`", "Trong `Disk`, cộng `item.getSize()` của mọi `FSItem` ở gốc đĩa rồi trả về `capacity - used`."),
        ],
        difficulty="ADVANCED",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """import java.util.*;

abstract class FSItem {
    protected String name;
    public FSItem(String name) { this.name = name; }
    public String getName() { return name; }
    public abstract long getSize();
}

// Hãy cài đặt FileItem, Shortcut, Folder, Disk và FS""",
            "modelSolution": """import java.util.ArrayList;
import java.util.List;

abstract class FSItem {
    protected String name;

    public FSItem(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }

    public abstract long getSize();
}

class FileItem extends FSItem {
    private long size;
    private String type; // "binary" or "text"

    public FileItem(String name, long size, String type) {
        super(name);
        this.size = size;
        this.type = type;
    }

    public String getType() {
        return type;
    }

    @Override
    public long getSize() {
        return size;
    }
}

class Shortcut extends FSItem {
    private FSItem target; // FileItem hoặc Folder

    public Shortcut(String name, FSItem target) {
        super(name);
        this.target = target;
    }

    public FSItem getTarget() {
        return target;
    }

    @Override
    public long getSize() {
        return 1L; // Quy ước 1KB
    }
}

class Folder extends FSItem {
    private List<FSItem> items = new ArrayList<>();

    public Folder(String name) {
        super(name);
    }

    public void addItem(FSItem item) {
        items.add(item);
    }

    @Override
    public long getSize() {
        long total = 0;
        for (FSItem item : items) {
            total += item.getSize();
        }
        return total;
    }
}

class Disk {
    private String name;
    private long capacity; // KB
    private List<FSItem> rootItems = new ArrayList<>();

    public Disk(String name, long capacity) {
        this.name = name;
        this.capacity = capacity;
    }

    public void addItem(FSItem item) {
        rootItems.add(item);
    }

    public long getUsedSpace() {
        long used = 0;
        for (FSItem item : rootItems) {
            used += item.getSize();
        }
        return used;
    }

    public long getFreeSpace() {
        return capacity - getUsedSpace();
    }
}

class FS {
    private List<Disk> disks = new ArrayList<>();
    public void addDisk(Disk d) { disks.add(d); }
    public List<Disk> getDisks() { return disks; }
}""",
            "modelCodeBlock": make_code_block("""import java.util.ArrayList;
import java.util.List;

abstract class FSItem {
    protected String name;
    public FSItem(String name) { this.name = name; }
    public abstract long getSize();
}

class FileItem extends FSItem {
    private long size;
    private String type;
    public FileItem(String name, long size, String type) {
        super(name);
        this.size = size;
        this.type = type;
    }
    @Override public long getSize() { return size; }
}

class Shortcut extends FSItem {
    private FSItem target;
    public Shortcut(String name, FSItem target) {
        super(name);
        this.target = target;
    }
    @Override public long getSize() { return 1L; }
}

class Folder extends FSItem {
    private List<FSItem> items = new ArrayList<>();
    public Folder(String name) { super(name); }
    public void addItem(FSItem item) { items.add(item); }
    @Override
    public long getSize() {
        long total = 0;
        for (FSItem item : items) total += item.getSize();
        return total;
    }
}

class Disk {
    private String name;
    private long capacity;
    private List<FSItem> rootItems = new ArrayList<>();
    public Disk(String name, long capacity) {
        this.name = name;
        this.capacity = capacity;
    }
    public void addItem(FSItem item) { rootItems.add(item); }
    public long getFreeSpace() {
        long used = 0;
        for (FSItem item : rootItems) used += item.getSize();
        return capacity - used;
    }
}""", filename="FileSystemDesign.java"),
            "rubric": [
                {"id": "rub-hierarchy", "criterion": "Thiết kế lớp trừu tượng/giao diện chung (`FSItem`) với phương thức đa hình `getSize()` cho `File`, `Folder`, `Shortcut`", "pointsWeight": 30, "required": True},
                {"id": "rub-shortcut-file", "criterion": "`File` lưu `size` & `type`; `Shortcut` tham chiếu `target` (`File`/`Folder`) và trả về kích thước cố định `1` KB", "pointsWeight": 20, "required": True},
                {"id": "rub-folder-recursive", "criterion": "`Folder` chứa `List<FSItem>` và tính `getSize()` đệ quy qua đa hình (không lạm dụng `instanceof`)", "pointsWeight": 25, "required": True},
                {"id": "rub-disk-freespace", "criterion": "`Disk` quản lý `capacity` và cài đặt đúng `getFreeSpace() = capacity - usedSpace`", "pointsWeight": 25, "required": True},
            ],
            "commonErrors": [
                "Cộng nhầm kích thước đối tượng đích của `Shortcut` thay vì lấy cố định 1 KB.",
                "Tách 3 danh sách riêng `List<File>`, `List<Folder>`, `List<Shortcut>` làm mất tính mở rộng đa hình.",
            ],
            "suggestedMinutes": 20,
            "placeholder": "Viết thiết kế lớp và cài đặt Java cho hệ thống lưu trữ FS...",
        },
    )

    add_uet(
        ex_d1, "4a",
        chapter_id="it3100-ch-09", topic_id="it3100-tp-generics-wildcards",
        question_type="written_code",
        stem=(
            "[Lập trình tổng quát Java — UET-VNU Đề 1, Câu 4a]\n"
            "Hãy cài đặt lớp tổng quát `Group<T>` có ba thuộc tính `d1`, `d2`, `d3` cùng kiểu tổng quát `T` (so sánh được). "
            "Viết phương thức `getMax()` (hoặc phương thức tĩnh tổng quát `getMax(Group<T> g)`) trả về phần tử lớn nhất trong ba thuộc tính nêu trên."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận Generics UET-VNU INT2204 Đề 1 (it3100-mat-053 tr. 4). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-053", pdf_page=4, orig_qnum="Câu 4a",
        hust_slide_ref=("it3100-mat-009", 18, "Giới hạn kiểu dữ liệu tổng quát (Bounded Type Parameter)"),
        explanation_summary="Ràng buộc tham số kiểu `T extends Comparable<T>` (hoặc `Comparable<? super T>`) để so sánh bằng `compareTo()` trong phương thức tổng quát `getMax()`.",
        correct_reasoning="Nếu không ràng buộc `extends Comparable<T>`, trình biên dịch không thể gọi `compareTo()` trên biến kiểu `T`. Lưu ý phương thức `static` không dùng trực tiếp tham số kiểu `T` của lớp mà phải khai báo `<E extends Comparable<E>>` riêng trên phương thức tĩnh.",
        key_takeaway="Dùng bounded type `<T extends Comparable<T>>` khi cần so sánh phần tử tổng quát; phương thức `static` phải khai báo tham số kiểu riêng trước kiểu trả về.",
        hints=[
            (1, "Ràng buộc kiểu", "Để so sánh hai đối tượng `T`, cần khai báo `<T extends Comparable<T>>`."),
            (2, "Bẫy `static` với Generics", "Phương thức `static` không được dùng trực tiếp `T` của lớp ngoài mà phải viết `public static <T extends Comparable<T>> T getMax(Group<T> g)`."),
        ],
        difficulty="STANDARD",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """public class Group<T extends Comparable<T>> {
    private T d1, d2, d3;
    // Hoàn thiện constructor và getMax()
}""",
            "modelSolution": """public class Group<T extends Comparable<T>> {
    private T d1;
    private T d2;
    private T d3;

    public Group(T d1, T d2, T d3) {
        this.d1 = d1;
        this.d2 = d2;
        this.d3 = d3;
    }

    public T getMax() {
        return getMax(this);
    }

    public static <E extends Comparable<E>> E getMax(Group<E> g) {
        E max = g.d1;
        if (g.d2.compareTo(max) > 0) {
            max = g.d2;
        }
        if (g.d3.compareTo(max) > 0) {
            max = g.d3;
        }
        return max;
    }
}""",
            "modelCodeBlock": make_code_block("""public class Group<T extends Comparable<T>> {
    private T d1, d2, d3;

    public Group(T d1, T d2, T d3) {
        this.d1 = d1;
        this.d2 = d2;
        this.d3 = d3;
    }

    public static <E extends Comparable<E>> E getMax(Group<E> g) {
        E max = g.d1;
        if (g.d2.compareTo(max) > 0) max = g.d2;
        if (g.d3.compareTo(max) > 0) max = g.d3;
        return max;
    }
}""", filename="Group.java"),
            "rubric": [
                {"id": "rub-bounded", "criterion": "Khai báo đúng lớp tổng quát có ràng buộc `<T extends Comparable<T>>` (hoặc `Comparable<? super T>`)", "pointsWeight": 35, "required": True},
                {"id": "rub-static-gen", "criterion": "Khai báo tham số kiểu riêng trên phương thức tĩnh `public static <E extends Comparable<E>> E getMax(...)`", "pointsWeight": 35, "required": True},
                {"id": "rub-compare", "criterion": "So sánh đúng bằng `compareTo() > 0` và trả về phần tử lớn nhất trong 3 thuộc tính `d1, d2, d3`", "pointsWeight": 30, "required": True},
            ],
            "commonErrors": [
                "Dùng toán tử `>` trực tiếp trên đối tượng kiểu `T` (lỗi biên dịch trong Java).",
                "Dùng `T` của lớp trong phương thức `static` mà không khai báo `<T>` riêng (lỗi `non-static type variable T cannot be referenced from a static context`).",
            ],
            "suggestedMinutes": 10,
            "placeholder": "Viết mã Java cho lớp tổng quát Group<T>...",
        },
    )

    # --- B. UET-VNU 2022-2023 Final (`it3100-mat-054` Đề 4 & `it3100-mat-056` Đề 2) ---
    d4_items = [
        dict(
            mat="it3100-mat-054", num="D4-1.1", page=2, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu đúng trong Java:",
            opts=[
                ("A", "Đa hình nghĩa là đối tượng thuộc lớp con có thể được đối xử như đối tượng thuộc lớp cha"),
                ("B", "Biến cục bộ (local variable) kiểu `boolean` tự động nhận giá trị mặc định là `false`"),
                ("C", "Mọi đối tượng được tạo ra đều tồn tại vĩnh viễn trong bộ nhớ Heap cho đến khi chương trình kết thúc"),
                ("D", "Một đối tượng thuộc lớp cài đặt một `interface` có thể được coi như một đối tượng thuộc kiểu `interface` đó"),
            ],
            correct=["opt-a", "opt-d"],
            slide=("it3100-mat-008", 24, "Đa hình với lớp cha và giao diện"),
            sum="Đúng là A và D. B sai vì biến cục bộ trong Java KHÔNG có giá trị mặc định (phải khởi tạo trước khi dùng); C sai vì Garbage Collector sẽ thu hồi đối tượng không còn tham chiếu trước khi chương trình kết thúc.",
            rea="Cả lớp cha và giao diện đều là siêu kiểu cho phép xử lý đa hình. Chỉ thuộc tính đối tượng/lớp (fields) mới có giá trị mặc định, biến cục bộ thì không.",
            tip="Biến cục bộ KHÔNG có giá trị mặc định; chỉ field của lớp mới có giá trị mặc định.",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.2", page=2, ch="it3100-ch-04", tp="it3100-tp-constructors-this",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu SAI về phương thức khởi tạo (constructor) trong Java:",
            opts=[
                ("A", "Khi khởi tạo đối tượng lớp con, hàm khởi tạo của lớp cha luôn bắt buộc phải được gọi tường minh bằng `super(...)`"),
                ("B", "Nếu một lớp đã khai báo các hàm khởi tạo, trình biên dịch sẽ không tự sinh hàm khởi tạo mặc định không tham số cho lớp đó"),
                ("C", "Có thể dùng từ khóa `static` cho hàm khởi tạo (constructor)"),
                ("D", "Một khối khởi tạo `static { ... }` chạy trước khi hàm khởi tạo của lớp được chạy"),
            ],
            correct=["opt-a", "opt-c"],
            slide=("it3100-mat-006", 44, "Tự động gọi super() và quy tắc constructor"),
            sum="Các phát biểu SAI là A và C. B và D là các phát biểu đúng.",
            rea="A sai vì nếu lớp cha có constructor không tham số, Java tự động chèn `super()` ngầm định (không bắt buộc viết tường minh). C sai vì constructor không bao giờ được khai báo `static`, `final` hay `abstract`.",
            tip="Constructor cấm dùng `static`, `final`, `abstract`.",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.3", page=2, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu đúng về từ khóa `super` trong Java:",
            opts=[
                ("A", "Có thể dùng để gọi các phương thức `protected` hoặc `public` của lớp cha trực tiếp"),
                ("B", "Có thể dùng lệnh `super.super.m()` để gọi phương thức của lớp ông (cha của lớp cha)"),
                ("C", "Chỉ dùng để gọi phương thức khởi tạo của lớp cha"),
                ("D", "Chỉ dùng để gọi phương thức `private` của lớp cha"),
            ],
            correct=["opt-a"],
            slide=("it3100-mat-007", 13, "Sử dụng từ khóa super"),
            sum="Chỉ có A đúng. Cú pháp `super.super.m()` là KHÔNG HỢP LỆ trong Java (lỗi biên dịch) để bảo vệ tính đóng gói phân cấp!",
            rea="Lưu ý trên bản scan UET có dấu tick viết tay của sinh viên ở ý B là SAI: trình biên dịch Java cấm hoàn toàn `super.super`.",
            tip="Java KHÔNG có cú pháp `super.super`: `super` chỉ truy cập lớp cha trực tiếp.",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.4", page=2, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="multiple_choice", diff="FOUNDATION",
            stem="Chọn CÁC phát biểu đúng về khối `catch` trong xử lý ngoại lệ Java:",
            opts=[
                ("A", "Khối `catch` có thể không có tham số (viết `catch ()`)"),
                ("B", "Có thể có nhiều khối `catch` tương ứng với một khối `try`"),
                ("C", "Thứ tự các khối `catch` không quan trọng"),
                ("D", "Có thể tạo và ném một ngoại lệ mới (`throw`) ngay bên trong khối `catch`"),
            ],
            correct=["opt-b", "opt-d"],
            slide=("it3100-mat-010", 30, "Quy tắc khối catch"),
            sum="Đúng là B và D. A sai vì `catch` bắt buộc khai báo kiểu và tên tham số ngoại lệ; C sai vì phải đặt ngoại lệ lớp con trước lớp cha.",
            rea="Trong `catch`, ta hoàn toàn có thể bọc hoặc ném lại ngoại lệ mới (`throw new CustomException(e);`) để chuyển tiếp lên tầng trên.",
            tip="`catch` luôn cần tham số kiểu `Throwable` và phải xếp từ cụ thể đến tổng quát.",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.5", page=2, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="single_choice", diff="FOUNDATION",
            stem="Lớp `B` kế thừa từ lớp `A`. Lớp `A` định nghĩa `public final void m()`. Lớp `B` định nghĩa `public void m()`. Điều gì sẽ xảy ra?",
            opts=[
                ("A", "Lỗi khi biên dịch"),
                ("B", "Đây là một ví dụ hợp lệ về ghi đè (overriding)"),
                ("C", "Đây là một ví dụ về nạp chồng (overloading)"),
                ("D", "Biên dịch thành công nhưng `m()` trong `B` tự động thành `final`"),
            ],
            correct=["opt-a"],
            slide=("it3100-mat-007", 17, "Từ khóa final cấm ghi đè"),
            java=True,
            code="""class A {
    public final void m() {}
}
class B extends A {
    public void m() {} // Có biên dịch được không?
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi khi biên dịch vì phương thức `final` ở lớp `A` bị cấm ghi đè ở lớp con `B`.",
            rea="Do cùng chữ ký `m()` (không khác tham số), đây là nỗ lực ghi đè phương thức `final` nên trình biên dịch từ chối ngay.",
            tip="Phương thức `final` không thể bị override (nhưng vẫn có thể bị overload với tham số khác).",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.7", page=3, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="single_choice", diff="FOUNDATION",
            stem="Cho khai báo giao diện Java dưới đây. Phát biểu nào đầy đủ và chính xác nhất về thuộc tính `MAX_CONN`?",
            opts=[
                ("A", "Chỉ là `static final` (phạm vi gói)"),
                ("B", "Chỉ là `final`"),
                ("C", "Mặc định là `public static final`"),
                ("D", "Không có ràng buộc bổ từ truy cập nào"),
            ],
            correct=["opt-c"],
            slide=("it3100-mat-007", 47, "Hằng số trong Interface"),
            java=True,
            code="""interface Config {
    int MAX_CONN = 20;
}""",
            caps=["java_code_analysis"],
            sum="Mọi thuộc tính trong `interface` đều ngầm định là `public static final`.",
            rea="Do đó ta có thể truy cập `Config.MAX_CONN` từ mọi gói và không thể gán lại giá trị cho nó.",
            tip="Trong interface: mọi field = `public static final`.",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.8", page=3, ch="it3100-ch-09", tp="it3100-tp-generics-wildcards",
            qtype="multiple_choice", diff="ADVANCED",
            stem="Cho lớp tổng quát `Pair<T>` và hai lớp `Person`, `Student` với `Student extends Person`. Chọn CÁC phát biểu đúng trong Java:",
            opts=[
                ("A", "`Pair<Person>` là lớp cha của `Pair<Student>`"),
                ("B", "`Pair<Person>` và `Pair<Student>` KHÔNG có quan hệ kế thừa với nhau"),
                ("C", "Có thể khai báo `Pair<? extends Person> p = new Pair<Student>();`"),
                ("D", "Tất cả các phát biểu trên đều sai"),
            ],
            correct=["opt-b", "opt-c"],
            slide=("it3100-mat-009", 58, "Tính bất biến (Invariance) của Generics và Upper-bounded Wildcard"),
            java=True,
            code="""class Person {}
class Student extends Person {}
class Pair<T> {}

// Kiểm tra:
// Pair<Person> p1 = new Pair<Student>();           // Lỗi biên dịch!
// Pair<? extends Person> p2 = new Pair<Student>(); // Hợp lệ!""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Đúng là B và C: Generics trong Java có tính bất biến (invariant) nên `Pair<Student>` KHÔNG kế thừa `Pair<Person>`, phải dùng wildcard `? extends Person` để đạt tính đồng biến (covariant).",
            rea="Nếu `Pair<Student>` là con của `Pair<Person>`, ta có thể nhét một `Teacher` vào danh sách sinh viên gây vỡ an toàn kiểu. Vì vậy Java thiết kế Generics bất biến và cung cấp `<? extends Person>`.",
            tip="Bẫy Generics cực hay ra thi: `List<Student>` KHÔNG phải lớp con của `List<Person>`; phải dùng `List<? extends Person>`!",
        ),
        dict(
            mat="it3100-mat-054", num="D4-1.10", page=4, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface",
            qtype="multiple_choice", diff="STANDARD",
            stem="Chọn CÁC phát biểu đúng trong Java:",
            opts=[
                ("A", "Các lời gọi phương thức thực thể (không phải `final`/`private`/`static`) trong Java đều sử dụng liên kết động"),
                ("B", "Phương thức thực thể (instance method) có thể truy xuất các thuộc tính lớp (`static`)"),
                ("C", "Phương thức khởi tạo (constructor) không thể được khai báo với từ khóa `private`"),
                ("D", "Một lớp trừu tượng (`abstract class`) bắt buộc phải chứa ít nhất một phương thức trừu tượng"),
            ],
            correct=["opt-a", "opt-b"],
            slide=("it3100-mat-008", 20, "Liên kết động, thành viên static và lớp trừu tượng"),
            sum="Đúng là A và B. C sai vì constructor có thể là `private` (ví dụ Singleton); D sai vì `abstract class` có thể có 0 phương thức trừu tượng (vẫn dùng `abstract` để cấm khởi tạo trực tiếp).",
            rea="Phương thức đối tượng luôn nhìn thấy các biến `static` dùng chung của lớp; chiều ngược lại (static gọi non-static trực tiếp) mới bị cấm.",
            tip="Lớp trừu tượng KHÔNG bắt buộc phải có phương thức trừu tượng; constructor CÓ THỂ là `private`.",
        ),
        # From UET Đề 2 2022-2023 (`it3100-mat-056`)
        dict(
            mat="it3100-mat-056", num="D2-1.1", page=2, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final",
            qtype="single_choice", diff="FOUNDATION",
            stem="Không thể tạo lớp dẫn xuất (lớp con kế thừa) từ loại lớp nào sau đây trong Java?",
            opts=[("A", "`abstract`"), ("B", "`public`"), ("C", "`static` (nested class)"), ("D", "`final`")],
            correct=["opt-d"],
            slide=("it3100-mat-007", 17, "Lớp final không thể có lớp con"),
            sum="Lớp khai báo `final` (ví dụ `String`, `Math`, `Integer`) không thể bị kế thừa bởi bất kỳ lớp nào khác.",
            rea="`abstract` sinh ra để được kế thừa; `public` và `static` nested class vẫn có thể kế thừa được nếu không gắn `final`.",
            tip="Gắn `final` trước `class` để cấm hoàn toàn việc `extends`.",
        ),
        dict(
            mat="it3100-mat-056", num="D2-1.2", page=2, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="single_choice", diff="FOUNDATION",
            stem="Có 5 lớp: `E` kế thừa `D`, `D` kế thừa `C`, `C` kế thừa `B` và `B` kế thừa `A`. Hàm khởi tạo của lớp nào sẽ được thực thi đầu tiên khi tạo một đối tượng thuộc lớp `E` hoặc `D`?",
            opts=[("A", "Lớp `A`"), ("B", "Lớp `B`"), ("C", "Lớp `C`"), ("D", "Lớp `E` hoặc `D`")],
            correct=["opt-a"],
            slide=("it3100-mat-006", 44, "Thứ tự gọi constructor từ gốc cây kế thừa"),
            sum="Constructor của lớp gốc `A` (sau `Object`) luôn hoàn tất thực thi đầu tiên theo thứ tự `A -> B -> C -> D (-> E)`.",
            rea="Mỗi constructor lớp con đều gọi `super()` lên cha trước khi chạy thân của chính mình, nên chuỗi gọi đi từ dưới lên rồi thực thi từ trên xuống (`A` đầu tiên).",
            tip="Tạo con luôn khởi tạo tổ tiên trước: `Object -> A -> B -> C -> D -> E`.",
        ),
        dict(
            mat="it3100-mat-056", num="D2-1.3", page=2, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="single_choice", diff="STANDARD",
            stem="Lớp `B` kế thừa từ lớp `A`. Câu lệnh `A a = new B();` cho kết quả nào sau đây?",
            opts=[
                ("A", "Tham chiếu `a` có thể gọi mọi phương thức khai báo riêng của lớp `B`"),
                ("B", "Tham chiếu `a` chỉ luôn thực thi hành vi gốc của lớp `A` kể cả khi `B` ghi đè"),
                ("C", "Tham chiếu `a` gọi được giao diện của `A`, nhưng thực thi hành vi ghi đè của `B` đối với các phương thức mà `B` định nghĩa lại từ `A`"),
                ("D", "Tham chiếu `a` có mọi hành vi của cả hai lớp `A` và `B` mà không cần ép kiểu"),
            ],
            correct=["opt-c"],
            extra_refs=[{"materialId": "it3100-mat-055", "pdfPage": 3, "originalQuestionNumber": "Câu 3.5", "evidenceType": "EXAM_PAPER"}],
            slide=("it3100-mat-008", 20, "Đa hình động với A a = new B()"),
            sum="Đáp án C: `a` chỉ gọi được các phương thức đã khai báo ở `A`, nhưng khi chạy sẽ gọi phiên bản đã được `B` ghi đè nhờ liên kết động.",
            rea="Các phương thức mới chỉ có ở `B` không thể gọi trực tiếp qua `a` (phải downcast sang `B`).",
            tip="Giao diện biên dịch theo `A`; hành vi runtime theo `B` (với phương thức override).",
        ),
        dict(
            mat="it3100-mat-056", num="D2-1.4", page=2, ch="it3100-ch-05", tp="it3100-tp-static-final-members",
            qtype="single_choice", diff="FOUNDATION",
            stem="Chọn phát biểu đúng nhất về phạm vi truy cập của phương thức `static` trong Java:",
            opts=[
                ("A", "Phương thức `static` bắt buộc phải khai báo là `public`"),
                ("B", "Phương thức `static` không được phép khai báo là `private`"),
                ("C", "Phạm vi truy cập của phương thức `static` được khai báo giống như phương thức không phải `static` (có thể là `public`, `protected`, `default`, hoặc `private`)"),
                ("D", "Không có phương án nào đúng"),
            ],
            correct=["opt-c"],
            extra_refs=[{"materialId": "it3100-mat-055", "pdfPage": 3, "originalQuestionNumber": "Câu 3.4", "evidenceType": "EXAM_PAPER"}],
            slide=("it3100-mat-005", 20, "Thành viên static và phạm vi truy cập"),
            sum="Đúng là C: `static` là bổ từ gắn với lớp, độc lập với chỉ định truy cập nên phương thức `static` dùng được cả 4 mức `public`, `protected`, `default`, `private`.",
            rea="Trong thực tế ta rất hay viết các hàm tiện ích nội bộ `private static` để chia nhỏ logic bên trong lớp.",
            tip="`static` không hạn chế lựa chọn access modifier (`private static` hoàn toàn hợp lệ!).",
        ),
        dict(
            mat="it3100-mat-056", num="D2-1.7", page=3, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism",
            qtype="single_choice", diff="FOUNDATION",
            stem="Các trường đại học (UET, UEB, ULIS) đều có cùng hành vi 'in giấy báo nhập học' cho sinh viên trúng tuyển, nhưng mỗi trường có cấu trúc, nội dung và hình thức riêng. Đây là ví dụ minh họa rõ nhất cho tính chất nào của OOP?",
            opts=[("A", "Tính đóng gói"), ("B", "Tính đa hình"), ("C", "Tính kế thừa"), ("D", "Tính trừu tượng")],
            correct=["opt-b"],
            slide=("it3100-mat-001", 28, "Đa hình: một giao diện chung, nhiều hình thức thể hiện"),
            sum="Tính đa hình (Polymorphism — 'one interface, many forms'): cùng một thông điệp/hành vi chung nhưng từng đối tượng thực thi theo cách riêng của nó.",
            rea="Các đối tượng trường khác nhau phản hồi cùng lời gọi `inGiayBao()` bằng cài đặt chuyên biệt khác nhau.",
            tip="Cùng tên hành vi / thông điệp nhưng mỗi loại đối tượng thực hiện khác nhau = Đa hình.",
        ),
        dict(
            mat="it3100-mat-056", num="D2-1.10", page=3, ch="it3100-ch-02", tp="it3100-tp-java-syntax-identifiers",
            qtype="single_choice", diff="STANDARD",
            stem="Để chạy được một chương trình Java từ lớp `A` (`java A`), phát biểu nào sau đây đúng nhất?",
            opts=[
                ("A", "Nếu `A` không tự khai báo `public static void main(String[] args)`, `A` vẫn chạy được nếu kế thừa phương thức này từ lớp cha"),
                ("B", "`A` chỉ cần có bất kỳ 1 phương thức `public static` nào là được"),
                ("C", "`A` bắt buộc phải tự viết trực tiếp phương thức `main()` bên trong thân lớp `A`"),
                ("D", "Không có câu nào đúng"),
            ],
            correct=["opt-a"],
            slide=None, java=True,
            code="""class Parent {
    public static void main(String[] args) {
        System.out.println("Inherited main works!");
    }
}
public class Child extends Parent {
    // Chạy `java Child` vẫn hợp lệ vì Child kế thừa phương thức static main()!
}""",
            caps=["java_code_analysis"],
            sum="Đáp án A: trong Java, nếu lớp `Child extends Parent` mà `Parent` có `public static void main(String[] args)`, ta vẫn chạy được `java Child` nhờ kế thừa phương thức `main`.",
            rea="Nhiều người nhầm tưởng chọn C, nhưng JVM tìm `public static void main(String[])` trên lớp `A` bao gồm cả phương thức kế thừa từ lớp cha.",
            tip="Bẫy tinh tế: lớp con kế thừa `public static void main(String[] args)` của lớp cha vẫn chạy được trực tiếp bằng `java SubClass`!",
        ),
    ]
    for it in d4_items:
        is_java = bool(it.get("java"))
        options = make_options(it["opts"])
        cset = set(it["correct"])
        opt_exps = {
            o["id"]: (f"Đúng: {it['sum']}" if o["id"] in cset else f"Sai: phương án '{o['text']}' không phù hợp với đặc tả Java.")
            for o in options
        }
        add_uet(
            ex_2223, it["num"],
            chapter_id=it["ch"], topic_id=it["tp"], question_type=it["qtype"],
            stem=it["stem"], options=options, correct_option_ids=it["correct"],
            verification_status="PROVISIONAL",
            answer_basis="INDEPENDENT_SOLVE",
            verification_notes=(
                f"Đề tham khảo trường ngoài UET-VNU INT2204 ({it['mat']} tr. {it['page']}, {it['num']}). "
                "Đề gốc không có đáp án chính thức (dấu bút sinh viên có chỗ sai, vd super.super) -> gắn PROVISIONAL"
                + (" + chờ javac 25.0.1 kiểm chứng." if is_java else ".")
            ),
            material_id=it["mat"], pdf_page=it["page"], orig_qnum=it["num"],
            hust_slide_ref=it.get("slide"), extra_source_refs=it.get("extra_refs"),
            explanation_summary=it["sum"], correct_reasoning=it["rea"], key_takeaway=it["tip"],
            option_explanations=opt_exps,
            hints=[
                (1, "Gợi ý đọc đề", "Chú ý câu hỏi yêu cầu chọn phát biểu ĐÚNG hay SAI và có thể có nhiều đáp án."),
                (2, "Chốt kiến thức", it["tip"]),
            ],
            difficulty=it["diff"],
            code_blocks=[make_code_block(it["code"])] if it.get("code") else None,
            capabilities=it.get("caps"),
            needs_java_verification=is_java,
        )

    # UET Đề 4 Q1.9 — Authentic SHORT_ANSWER Java output trace!
    add_uet(
        ex_2223, "D4-1.9",
        chapter_id="it3100-ch-08", topic_id="it3100-tp-dynamic-binding-polymorphism",
        question_type="short_answer",
        stem="Viết chính xác kết quả được in ra màn hình khi chạy chương trình Java sau (lưu ý từng ký tự dấu chấm):",
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Câu trả lời ngắn trực tiếp từ đề UET-VNU 2022-2023 Đề 4 (Câu 1.9, it3100-mat-054 tr. 3). Gắn PROVISIONAL chờ java-answer-verifier kiểm chứng bằng javac 25.0.1.",
        material_id="it3100-mat-054", pdf_page=3, orig_qnum="Câu 1.9",
        hust_slide_ref=("it3100-mat-008", 20, "Liên kết động trong Java"),
        explanation_summary="Chương trình in ra `Dog..` (2 dòng `Dog..` nếu có thêm `Dog d = new Dog(); d.foo();`, ở biến thể 1 lời gọi `a.foo()` in ra `Dog..`).",
        correct_reasoning="Biến `a` khai báo kiểu `Animal` nhưng trỏ tới đối tượng `new Dog()`. Nhờ liên kết động (dynamic binding), `a.foo()` gọi phương thức `foo()` đã ghi đè trong lớp `Dog`, in ra chính xác chuỗi `Dog..`.",
        key_takeaway="Kiểm tra thật kỹ số lượng dấu chấm trong chuỗi in ra (`Dog..` chỉ có 2 dấu chấm, không phải 3!).",
        hints=[
            (1, "Xác định phiên bản `foo()`", "`a` trỏ tới đối tượng thực tế nào trên Heap?"),
            (2, "Chú ý chính tả đầu ra", "Đếm kỹ số dấu chấm trong lệnh `System.out.println(\"Dog..\");`."),
        ],
        difficulty="FOUNDATION",
        code_blocks=[make_code_block("""class Animal {
    public void foo() {
        System.out.println("Animal...");
    }
}

class Dog extends Animal {
    @Override
    public void foo() {
        System.out.println("Dog..");
    }
}

public class Test {
    public static void main(String[] args) {
        Animal a = new Dog();
        a.foo();
    }
}""", filename="Test.java")],
        capabilities=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
        needs_java_verification=True,
        short_answer_config={
            "acceptedAnswers": ["Dog.."],
            "normalizationPolicy": "JAVA_OUTPUT",
            "caseSensitive": True,
            "preserveInternalWhitespace": True,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": False,
            "inputMode": "java_output",
            "placeholder": "Nhập đúng kết quả stdout...",
            "gradingHintVi": "Phân biệt chữ hoa/thường và đếm đúng số dấu chấm trong chuỗi output.",
        },
    )

    # UET Đề 4 Written Q3 (Payroll system) & Q4.2 (Generic sort) & Đề 2 Q2c (Custom Exception)
    add_uet(
        ex_2223, "D4-3",
        chapter_id="it3100-ch-07", topic_id="it3100-tp-abstract-class-interface",
        extra_topic_ids=["it3100-tp-ooad-class-diagram", "it3100-tp-dynamic-binding-polymorphism"],
        question_type="written_code",
        stem=(
            "[Thiết kế OOP & Cài đặt Java — UET-VNU Đề 4 (2022–2023), Câu 3: Hệ thống Payroll]\n"
            "Công ty A cần tính khoản chi trả hàng tháng cho cả Hóa đơn (`Invoice`, gồm danh sách `Goods` có `productName`, `quantity`, `price`) và Nhân viên (`Employee`, gồm `name`, `address`). "
            "Cả hai đều có hành vi chung `getPaymentAmount()`.\n"
            "Nhân viên gồm 3 loại cụ thể:\n"
            "- `SalariedEmployee`: nhận lương cố định `weeklySalary`.\n"
            "- `HourlyEmployee`: nhận `hours * hourSalary`.\n"
            "- `CommissionEmployee`: nhận `commissionRate * grossSales`.\n\n"
            "Yêu cầu: Sử dụng `interface Payable` và `abstract class Employee` một cách hợp lý, viết mã cài đặt đầy đủ các lớp cụ thể."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận thiết kế lớp Payroll từ UET-VNU Đề 4 (it3100-mat-054 tr. 4). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-054", pdf_page=4, orig_qnum="Câu 3",
        hust_slide_ref=("it3100-mat-007", 54, "Kết hợp Lớp trừu tượng và Giao diện"),
        explanation_summary="Dùng `interface Payable { double getPaymentAmount(); }` cho hai thực thể khác bản chất (`Invoice` và `Employee`), đồng thời dùng `abstract class Employee implements Payable` để chia sẻ `name`, `address` cho 3 lớp nhân viên cụ thể.",
        correct_reasoning="`Invoice` và `Employee` không có quan hệ IS-A cùng bản chất nên phải kết nối qua `interface Payable`, trong khi 3 loại nhân viên cùng bản chất nên kế thừa `abstract class Employee`.",
        key_takeaway="Khác bản chất nhưng chung hành vi -> `interface`; Cùng bản chất & chung thuộc tính -> `abstract class`.",
        hints=[
            (1, "Khi nào dùng Interface vs Abstract Class?", "`Invoice` KHÔNG phải là `Employee`, nhưng cả hai đều 'có thể thanh toán' (`Payable`)."),
            (2, "Cấu trúc `Employee`", "`abstract class Employee implements Payable` không cần cài đặt `getPaymentAmount()` ngay mà để 3 lớp con cụ thể ghi đè."),
        ],
        difficulty="STANDARD",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """interface Payable {
    double getPaymentAmount();
}
// Cài đặt Goods, Invoice, abstract Employee và 3 lớp con""",
            "modelSolution": """import java.util.ArrayList;
import java.util.List;

interface Payable {
    double getPaymentAmount();
}

class Goods {
    private String name;
    private int quantity;
    private double price;

    public Goods(String name, int quantity, double price) {
        this.name = name;
        this.quantity = quantity;
        this.price = price;
    }

    public double getSubtotal() {
        return quantity * price;
    }
}

class Invoice implements Payable {
    private List<Goods> goodsList = new ArrayList<>();

    public void addGoods(Goods g) {
        goodsList.add(g);
    }

    @Override
    public double getPaymentAmount() {
        double total = 0;
        for (Goods g : goodsList) {
            total += g.getSubtotal();
        }
        return total;
    }
}

abstract class Employee implements Payable {
    protected String name;
    protected String address;

    public Employee(String name, String address) {
        this.name = name;
        this.address = address;
    }
}

class SalariedEmployee extends Employee {
    private double weeklySalary;

    public SalariedEmployee(String name, String address, double weeklySalary) {
        super(name, address);
        this.weeklySalary = weeklySalary;
    }

    @Override
    public double getPaymentAmount() {
        return weeklySalary;
    }
}

class HourlyEmployee extends Employee {
    private double hours;
    private double hourSalary;

    public HourlyEmployee(String name, String address, double hours, double hourSalary) {
        super(name, address);
        this.hours = hours;
        this.hourSalary = hourSalary;
    }

    @Override
    public double getPaymentAmount() {
        return hours * hourSalary;
    }
}

class CommissionEmployee extends Employee {
    private double commissionRate;
    private double grossSales;

    public CommissionEmployee(String name, String address, double commissionRate, double grossSales) {
        super(name, address);
        this.commissionRate = commissionRate;
        this.grossSales = grossSales;
    }

    @Override
    public double getPaymentAmount() {
        return commissionRate * grossSales;
    }
}""",
            "modelCodeBlock": make_code_block("""import java.util.*;

interface Payable {
    double getPaymentAmount();
}

class Goods {
    private String name;
    private int quantity;
    private double price;
    public Goods(String name, int quantity, double price) {
        this.name = name; this.quantity = quantity; this.price = price;
    }
    public double getSubtotal() { return quantity * price; }
}

class Invoice implements Payable {
    private List<Goods> goodsList = new ArrayList<>();
    public void addGoods(Goods g) { goodsList.add(g); }
    @Override public double getPaymentAmount() {
        double total = 0;
        for (Goods g : goodsList) total += g.getSubtotal();
        return total;
    }
}

abstract class Employee implements Payable {
    protected String name, address;
    public Employee(String name, String address) {
        this.name = name; this.address = address;
    }
}

class SalariedEmployee extends Employee {
    private double weeklySalary;
    public SalariedEmployee(String n, String a, double w) { super(n, a); this.weeklySalary = w; }
    @Override public double getPaymentAmount() { return weeklySalary; }
}

class HourlyEmployee extends Employee {
    private double hours, hourSalary;
    public HourlyEmployee(String n, String a, double h, double s) { super(n, a); this.hours = h; this.hourSalary = s; }
    @Override public double getPaymentAmount() { return hours * hourSalary; }
}

class CommissionEmployee extends Employee {
    private double commissionRate, grossSales;
    public CommissionEmployee(String n, String a, double r, double g) { super(n, a); this.commissionRate = r; this.grossSales = g; }
    @Override public double getPaymentAmount() { return commissionRate * grossSales; }
}""", filename="PayrollSystem.java"),
            "rubric": [
                {"id": "rub-payable", "criterion": "Định nghĩa `interface Payable` chứa `double getPaymentAmount()` để gắn kết `Invoice` và `Employee`", "pointsWeight": 25, "required": True},
                {"id": "rub-invoice", "criterion": "Cài đặt đúng `Goods` và `Invoice implements Payable` tính tổng `quantity * price`", "pointsWeight": 25, "required": True},
                {"id": "rub-emp-abs", "criterion": "Cài đặt `abstract class Employee implements Payable` chứa `name`, `address` và constructor", "pointsWeight": 20, "required": True},
                {"id": "rub-emp-sub", "criterion": "Cài đặt đúng 3 lớp con `SalariedEmployee`, `HourlyEmployee`, `CommissionEmployee` với công thức tính lương chính xác", "pointsWeight": 30, "required": True},
            ],
            "commonErrors": [
                "Cho `Invoice extends Employee` (vi phạm hoàn toàn quan hệ IS-A!).",
                "Quên khai báo `public` cho `getPaymentAmount()` khi cài đặt phương thức từ `interface`.",
            ],
            "suggestedMinutes": 20,
            "placeholder": "Viết mã Java cho hệ thống Payroll với Payable, Invoice và phân cấp Employee...",
        },
    )

    add_uet(
        ex_2223, "D4-4.2",
        chapter_id="it3100-ch-09", topic_id="it3100-tp-generics-wildcards",
        question_type="written_code",
        stem=(
            "[Phương thức tổng quát Java — UET-VNU Đề 4, Câu 4.2]\n"
            "Viết một phương thức tổng quát `sort` nhận vào một mảng các phần tử thuộc kiểu tổng quát `T` (so sánh được), "
            "sắp xếp mảng theo thứ tự tăng dần và trả về mảng đã sắp xếp."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận Generic method từ UET-VNU Đề 4 (it3100-mat-054 tr. 4). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-054", pdf_page=4, orig_qnum="Câu 4.2",
        hust_slide_ref=("it3100-mat-009", 15, "Phương thức tổng quát và Bounded Type"),
        explanation_summary="Khai báo `public static <T extends Comparable<? super T>> T[] sort(T[] arr)` và so sánh bằng `compareTo()` (hoặc gọi `Arrays.sort(arr)`).",
        correct_reasoning="Ràng buộc `<T extends Comparable<? super T>>` đảm bảo mọi phần tử kiểu `T` đều có phương thức `compareTo` để sắp xếp tăng dần an toàn kiểu.",
        key_takeaway="Cú pháp generic method đặt `<T extends Comparable<T>>` ngay trước kiểu trả về `T[]`.",
        hints=[
            (1, "Vị trí `<T>`", "Trong generic method, khai báo `<T extends Comparable<T>>` đứng trước kiểu trả về `T[]`."),
            (2, "Thuật toán sắp xếp", "Có thể tự cài đặt Selection/Insertion Sort dùng `arr[j].compareTo(arr[i]) < 0` hoặc `Arrays.sort(arr)`."),
        ],
        difficulty="STANDARD",
        capabilities=["java_code_analysis"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """public class GenericSort {
    // Viết phương thức tĩnh tổng quát sort(T[] arr)
}""",
            "modelSolution": """public class GenericSort {
    public static <T extends Comparable<? super T>> T[] sort(T[] arr) {
        if (arr == null || arr.length <= 1) {
            return arr;
        }
        for (int i = 0; i < arr.length - 1; i++) {
            int minIdx = i;
            for (int j = i + 1; j < arr.length; j++) {
                if (arr[j].compareTo(arr[minIdx]) < 0) {
                    minIdx = j;
                }
            }
            T tmp = arr[i];
            arr[i] = arr[minIdx];
            arr[minIdx] = tmp;
        }
        return arr;
    }
}""",
            "modelCodeBlock": make_code_block("""public class GenericSort {
    public static <T extends Comparable<? super T>> T[] sort(T[] arr) {
        if (arr == null || arr.length <= 1) return arr;
        for (int i = 0; i < arr.length - 1; i++) {
            int minIdx = i;
            for (int j = i + 1; j < arr.length; j++) {
                if (arr[j].compareTo(arr[minIdx]) < 0) {
                    minIdx = j;
                }
            }
            T tmp = arr[i];
            arr[i] = arr[minIdx];
            arr[minIdx] = tmp;
        }
        return arr;
    }
}""", filename="GenericSort.java"),
            "rubric": [
                {"id": "rub-sig", "criterion": "Chữ ký đúng chuẩn generic method: `<T extends Comparable<T>>` (hoặc `Comparable<? super T>`) đặt trước kiểu trả về `T[]`", "pointsWeight": 40, "required": True},
                {"id": "rub-logic", "criterion": "Cài đặt đúng thuật toán sắp xếp tăng dần dùng `compareTo()` và xử lý an toàn mảng rỗng/`null`", "pointsWeight": 40, "required": True},
                {"id": "rub-ret", "criterion": "Trả về mảng `arr` đã được sắp xếp", "pointsWeight": 20, "required": True},
            ],
            "commonErrors": [
                "Quên ràng buộc `extends Comparable<T>` nên không gọi được `compareTo()`.",
                "Đặt `<T>` sau kiểu trả về `T[]` (sai cú pháp Java).",
            ],
            "suggestedMinutes": 10,
            "placeholder": "Viết phương thức tổng quát sort(T[] arr) bằng Java...",
        },
    )

    add_uet(
        ex_2223, "D2-2c",
        chapter_id="it3100-ch-10", topic_id="it3100-tp-try-catch-finally-throws",
        question_type="written_code",
        stem=(
            "[Ngoại lệ tự định nghĩa — UET-VNU Đề 2 (2022–2023), Câu 2c]\n"
            "Hãy định nghĩa một lớp ngoại lệ mới `MyException` (kế thừa `Exception`) có constructor nhận chuỗi thông báo lỗi, "
            "và viết ví dụ một phương thức ném (`throw` / `throws`) cũng như xử lý (`try/catch`) ngoại lệ đó trong `main()`."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận Custom Exception từ UET-VNU Đề 2 (it3100-mat-056 tr. 3). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-056", pdf_page=3, orig_qnum="Câu 2c",
        hust_slide_ref=("it3100-mat-010", 55, "Tạo và sử dụng ngoại lệ tự định nghĩa"),
        explanation_summary="Tạo `class MyException extends Exception` gọi `super(message)` trong constructor; phương thức ném khai báo `throws MyException` và dùng `throw new MyException(...)`; nơi gọi bắt bằng `try/catch (MyException e)`.",
        correct_reasoning="Vì `MyException` kế thừa `Exception` (không phải `RuntimeException`), nó là Checked Exception nên bắt buộc phải khai báo `throws` hoặc bắt bằng `try/catch`.",
        key_takeaway="Custom Checked Exception: `extends Exception` + `super(message)` + `throws` ở chữ ký + `throw new` trong thân.",
        hints=[
            (1, "Kế thừa lớp nào?", "Kế thừa `Exception` và gọi `super(message)` để `e.getMessage()` hoạt động đúng."),
            (2, "Phân biệt `throw` và `throws`", "Dùng `throws MyException` trên khai báo hàm kiểm tra và `throw new MyException(\"...\")` khi điều kiện lỗi xảy ra."),
        ],
        difficulty="FOUNDATION",
        capabilities=["java_code_analysis"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """class MyException extends Exception {
    // Hoàn thiện constructor và ví dụ sử dụng
}""",
            "modelSolution": """class MyException extends Exception {
    public MyException(String message) {
        super(message);
    }
}

public class CustomExceptionDemo {
    public static void checkAge(int age) throws MyException {
        if (age < 0) {
            throw new MyException("Tuổi không được âm: " + age);
        }
        System.out.println("Tuổi hợp lệ: " + age);
    }

    public static void main(String[] args) {
        try {
            checkAge(-5);
        } catch (MyException e) {
            System.out.println("Đã bắt ngoại lệ: " + e.getMessage());
        }
    }
}""",
            "modelCodeBlock": make_code_block("""class MyException extends Exception {
    public MyException(String message) {
        super(message);
    }
}

public class CustomExceptionDemo {
    public static void checkAge(int age) throws MyException {
        if (age < 0) {
            throw new MyException("Tuổi không được âm: " + age);
        }
    }

    public static void main(String[] args) {
        try {
            checkAge(-5);
        } catch (MyException e) {
            System.out.println("Đã bắt ngoại lệ: " + e.getMessage());
        }
    }
}""", filename="CustomExceptionDemo.java"),
            "rubric": [
                {"id": "rub-class", "criterion": "Định nghĩa đúng `class MyException extends Exception` và constructor gọi `super(message)`", "pointsWeight": 35, "required": True},
                {"id": "rub-throw", "criterion": "Phương thức khai báo `throws MyException` và dùng `throw new MyException(...)`", "pointsWeight": 35, "required": True},
                {"id": "rub-catch", "criterion": "Bắt và xử lý đúng trong `try/catch (MyException e)` (gọi `e.getMessage()`)", "pointsWeight": 30, "required": True},
            ],
            "commonErrors": [
                "Quên khai báo `throws MyException` ở phương thức ném Checked Exception.",
                "Viết nhầm `throw MyException` (thiếu từ khóa `new`).",
            ],
            "suggestedMinutes": 8,
            "placeholder": "Viết lớp MyException và chương trình minh họa...",
        },
    )

    # --- C. UET-VNU Giữa kỳ 2020-2021 (`it3100-mat-055`): 15 T/F + 1 MCQ + 1 Written Debug + 1 Short Answer ---
    mid_tf = [
        ("1.1", "it3100-ch-07", "it3100-tp-abstract-class-interface", "Giao diện (`interface`) trong Java bắt buộc phải khai báo ít nhất một phương thức.", False, ("it3100-mat-007", 41, "Giao diện rỗng (Marker interface)"), "Sai: Java cho phép giao diện rỗng không chứa phương thức nào (gọi là Marker Interface, ví dụ `Serializable`, `Cloneable`)."),
        ("1.2", "it3100-ch-07", "it3100-tp-method-overriding-final", "Mọi lớp trong Java đều luôn có thể tạo ra lớp con kế thừa (`extends`) nó.", False, ("it3100-mat-007", 17, "Lớp final không thể kế thừa"), "Sai: các lớp khai báo `final` (như `String`, `Math`) hoặc chỉ có constructor `private` không thể bị lớp bên ngoài kế thừa."),
        ("1.4", "it3100-ch-04", "it3100-tp-constructors-this", "Nếu lớp `A` không định nghĩa bất cứ phương thức khởi tạo nào, trình biên dịch Java sẽ tự động cung cấp cho `A` một phương thức khởi tạo mặc định không tham số.", True, ("it3100-mat-004", 13, "Constructor mặc định"), "Đúng: trình biên dịch tự sinh default constructor không tham số khi và chỉ khi lớp chưa có bất kỳ constructor nào."),
        ("1.6", "it3100-ch-04", "it3100-tp-constructors-this", "Phương thức khởi tạo (constructor) trong Java không thể được khai báo với từ khóa `private`.", False, ("it3100-mat-004", 12, "Phạm vi truy cập constructor"), "Sai: constructor hoàn toàn được phép khai báo `private` (thường dùng trong mẫu Singleton hoặc lớp tiện ích như `java.lang.Math`)."),
        ("1.7", "it3100-ch-07", "it3100-tp-abstract-class-interface", "Một giao diện (`interface`) có thể được kế thừa (`extends`) bởi các giao diện khác.", True, ("it3100-mat-007", 48, "Kế thừa giữa các giao diện"), "Đúng: một `interface` có thể `extends` một hoặc nhiều `interface` khác (đa kế thừa giao diện)."),
        ("1.8", "it3100-ch-07", "it3100-tp-abstract-class-interface", "Nếu lớp `A` cài đặt giao diện `IFace` nhưng không cài đặt hết các phương thức trừu tượng của `IFace`, lớp `A` bắt buộc phải khai báo là lớp trừu tượng (`abstract`).", True, ("it3100-mat-007", 48, "Cài đặt một phần interface"), "Đúng: bất kỳ lớp nào còn phương thức trừu tượng chưa được cài đặt (kể cả từ interface) đều bắt buộc gắn từ khóa `abstract`."),
        ("1.9", "it3100-ch-07", "it3100-tp-abstract-class-interface", "Trong Java, một lớp có thể kế thừa trực tiếp nhiều lớp cha (`extends A, B`) và có nhiều lớp con.", False, ("it3100-mat-007", 37, "Đơn kế thừa lớp trong Java"), "Sai: Java chỉ hỗ trợ ĐƠN kế thừa đối với lớp (một lớp chỉ có tối đa 1 lớp cha trực tiếp), mặc dù một lớp có thể có nhiều lớp con và `implements` nhiều interface."),
        ("1.10", "it3100-ch-07", "it3100-tp-method-overriding-final", "Khi ghi đè phương thức (overriding), phạm vi truy cập của phương thức ở lớp con phải hẹp hơn phạm vi truy cập ở lớp cha.", False, ("it3100-mat-007", 14, "Quy tắc phạm vi truy cập khi ghi đè"), "Sai (ngược quy tắc!): phạm vi truy cập ở lớp con phải RỘNG BẰNG hoặc RỘNG HƠN lớp cha (không bao giờ được thu hẹp hơn)."),
        ("1.13", "it3100-ch-07", "it3100-tp-abstract-class-interface", "Một lớp khai báo `abstract` thì bắt buộc phải chứa ít nhất một phương thức trừu tượng (`abstract method`).", False, ("it3100-mat-007", 27, "Lớp trừu tượng không nhất thiết có phương thức trừu tượng"), "Sai: lớp `abstract` có thể không chứa phương thức trừu tượng nào (chỉ dùng từ khóa `abstract` để ngăn khởi tạo trực tiếp). Chiều ngược lại mới bắt buộc."),
        ("1.14", "it3100-ch-06", "it3100-tp-inheritance-super", "Phương thức khởi tạo (constructor) của lớp cha được kế thừa trực tiếp thành constructor của lớp con.", False, ("it3100-mat-006", 43, "Constructor không được kế thừa"), "Sai: constructor KHÔNG được kế thừa trong Java; lớp con chỉ có thể gọi constructor của lớp cha thông qua `super(...)`."),
        ("1.16", "it3100-ch-05", "it3100-tp-static-final-members", "Phương thức của đối tượng (instance method) có thể được gọi trực tiếp không cần tham chiếu đối tượng từ bên trong một phương thức `static` cùng lớp.", False, ("it3100-mat-005", 24, "Quy tắc gọi thành viên từ static"), "Sai: phương thức `static` không có con trỏ `this` nên không thể gọi trực tiếp instance method nếu không thông qua một tham chiếu đối tượng cụ thể."),
        ("1.18", "it3100-ch-06", "it3100-tp-aggregation-composition", "Quan hệ 'has-a' trong OOP được cài đặt bằng cơ chế kế thừa (`extends`).", False, ("it3100-mat-006", 25, "HAS-A (Kết tập) vs IS-A (Kế thừa)"), "Sai: quan hệ 'has-a' được cài đặt bằng Kết tập (Aggregation/Composition — chứa thuộc tính là đối tượng lớp khác), còn kế thừa cài đặt quan hệ 'is-a'."),
        ("1.19", "it3100-ch-08", "it3100-tp-dynamic-binding-polymorphism", "Java luôn luôn thực hiện cơ chế liên kết động (dynamic binding) cho mọi lời gọi phương thức.", False, ("it3100-mat-008", 18, "Liên kết tĩnh với private, static, final"), "Sai: các phương thức `private`, `static`, `final` (và các lời gọi nạp chồng phương thức) được gắn bằng liên kết tĩnh (static/early binding) lúc biên dịch."),
        ("1.20", "it3100-ch-05", "it3100-tp-parameter-passing-utilities", "Khi tham số của phương thức là một tham chiếu đến đối tượng (khả biến), phương thức không thể làm thay đổi trạng thái (nội dung thuộc tính) của đối tượng đó.", False, ("it3100-mat-005", 34, "Truyền tham số kiểu tham chiếu"), "Sai: Java truyền bản sao của tham chiếu (pass-by-value of reference), nên bản sao đó vẫn trỏ tới cùng đối tượng trên Heap và có thể thay đổi các thuộc tính của đối tượng qua setter/trường truy cập được."),
        ("1.24", "it3100-ch-05", "it3100-tp-static-final-members", "Từ khóa `this` không được phép sử dụng bên trong phương thức tĩnh (`static`).", True, ("it3100-mat-005", 24, "Cấm dùng this trong phương thức static"), "Đúng: phương thức `static` gắn với lớp chứ không gắn với đối tượng cụ thể nào nên không tồn tại tham chiếu `this` (và cũng không dùng được `super`)."),
    ]
    for num, ch, tp, stmt, is_true, slide_ref, exp in mid_tf:
        options = make_options([("A", "Đúng"), ("B", "Sai")])
        cid = "opt-a" if is_true else "opt-b"
        opt_exps = {
            "opt-a": exp if is_true else f"Sai: {exp}",
            "opt-b": f"Sai: {exp}" if is_true else exp,
        }
        add_uet(
            ex_mid, num,
            chapter_id=ch, topic_id=tp, question_type="true_false",
            stem=f"Phát biểu sau trong Java Đúng hay Sai?\n\"{stmt}\"",
            options=options, correct_option_ids=[cid],
            verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
            verification_notes=f"Đề kiểm tra giữa kỳ UET-VNU INT2204 2020–2021 (Câu {num}, it3100-mat-055 tr. 2). Không có đáp án chính thức kèm PDF -> gắn PROVISIONAL với đối chiếu slide HUST IT3100.",
            material_id="it3100-mat-055", pdf_page=2, orig_qnum=f"Câu {num}",
            hust_slide_ref=slide_ref,
            explanation_summary=exp, correct_reasoning=exp, key_takeaway=exp,
            option_explanations=opt_exps,
            hints=[
                (1, "Kiểm tra ngoại lệ/phản ví dụ", "Hãy thử tìm một phản ví dụ Java cụ thể (như `final`, `private`, `static`, `Serializable`) trước khi kết luận Đúng hay Sai."),
                (2, "Đối chiếu quy tắc Java", exp),
            ],
            difficulty="STANDARD",
            needs_java_verification=False,
        )

    # UET Midterm Q3.1 (`A a = new B()` vs `A a = (A) new B()`)
    add_uet(
        ex_mid, "3.1",
        chapter_id="it3100-ch-08", topic_id="it3100-tp-upcasting-downcasting",
        question_type="single_choice",
        stem="Lớp `B` kế thừa từ lớp `A`. Hành vi của tham chiếu đối tượng `a` trong hai câu lệnh `(i) A a = new B();` và `(ii) A a = (A) new B();` có gì khác nhau không?",
        options=make_options([
            ("A", "Khác nhau: `a` của (i) có hành vi hoàn toàn của `A`, còn (ii) có hành vi của `B`"),
            ("B", "Khác nhau: `a` của (i) gọi được mọi phương thức của `B`, còn (ii) chỉ gọi được của `A`"),
            ("C", "Hoàn toàn giống nhau (ép kiểu tường minh `(A)` chỉ lặp lại thao tác upcasting ngầm định)"),
        ]),
        correct_option_ids=["opt-c"],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Đề giữa kỳ UET-VNU 2020-2021 (Câu 3.1, it3100-mat-055 tr. 2). Gắn PROVISIONAL chờ javac 25.0.1 xác minh.",
        material_id="it3100-mat-055", pdf_page=2, orig_qnum="Câu 3.1",
        hust_slide_ref=("it3100-mat-008", 8, "Upcasting ngầm định và tường minh"),
        explanation_summary="Hoàn toàn giống nhau: ở cả (i) và (ii), kiểu khai báo của `a` đều là `A` và đối tượng thực tế trên Heap đều là `new B()`.",
        correct_reasoning="Upcasting từ lớp con `B` lên lớp cha `A` được Java tự động thực hiện; viết thêm `(A)` chỉ là thừa nhưng hoàn toàn tương đương cả về kiểu tĩnh lẫn liên kết động lúc chạy.",
        key_takeaway="Ép kiểu không làm thay đổi kiểu thực tế của đối tượng trên Heap — `A a = new B()` và `A a = (A) new B()` hoàn toàn tương đương.",
        option_explanations={
            "opt-a": "Sai: cả hai đều có kiểu khai báo `A` và đối tượng thực tế `B`, hành vi liên kết động hoàn toàn như nhau.",
            "opt-b": "Sai: trong cả hai trường hợp, biến kiểu `A` đều chỉ nhìn thấy giao diện của `A` lúc biên dịch.",
            "opt-c": "Đúng: ép kiểu `(A)` khi upcasting là dư thừa và cho kết quả giống hệt nhau.",
        },
        hints=[
            (1, "Phân biệt kiểu khai báo và đối tượng thực", "Toán tử ép kiểu `(A)` có tạo đối tượng mới thuộc lớp `A` hay không?"),
            (2, "Kết luận", "Không: cả hai đều là biến kiểu `A` trỏ tới cùng một đối tượng `new B()`."),
        ],
        difficulty="STANDARD",
        code_blocks=[make_code_block("""class A { void f() { System.out.println("A"); } }
class B extends A { @Override void f() { System.out.println("B"); } }
// (i)  A a1 = new B();     // a1.f() -> "B"
// (ii) A a2 = (A) new B(); // a2.f() -> "B" """)],
        capabilities=["java_code_analysis"],
        needs_java_verification=True,
    )

    # UET Midterm Q4a — Written Debugging (Constructor chaining + super placement + field hiding)
    add_uet(
        ex_mid, "4a",
        chapter_id="it3100-ch-06", topic_id="it3100-tp-inheritance-super",
        extra_topic_ids=["it3100-tp-constructors-this", "it3100-tp-method-overriding-final"],
        question_type="written_code",
        stem=(
            "[Phân tích & Sửa lỗi mã Java — UET-VNU Giữa kỳ 2020–2021, Câu 4a]\n"
            "Đoạn mã Java sau chứa nhiều lỗi biên dịch về constructor, thứ tự gọi `super(...)` và khởi tạo lớp con (chú ý: PHẢI giữ nguyên khai báo `String name;` trong lớp `Manager`). "
            "Hãy chỉ rõ từng lỗi và viết lại chương trình đã sửa lỗi biên dịch sạch."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Bài tự luận sửa lỗi mã Java từ UET-VNU giữa kỳ 2020-2021 (it3100-mat-055 tr. 3). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng biên dịch javac 25.0.1.",
        material_id="it3100-mat-055", pdf_page=3, orig_qnum="Câu 4a",
        hust_slide_ref=("it3100-mat-006", 45, "Gọi super(...) trong constructor lớp con"),
        explanation_summary="Có 5 lỗi chính: (1) `public void Person(String s_name)` thừa `void` nên trở thành method chứ không phải constructor; (2) lỗi cú pháp chuỗi `\"My name is +\"name`; (3) `super(n);` phải đặt ở dòng ĐẦU TIÊN trong `Employee(String n, String sid)`; (4) `Employee(String sid)` và `Manager(String n, double a)` thiếu lời gọi `super(...)` vì lớp cha không có constructor mặc định; (5) `new Employee()` trong `main` sai vì `Employee` không có constructor không tham số.",
        correct_reasoning="Khi sửa `Person(String s_name)` bỏ `void`, `Person` mất constructor mặc định -> mọi constructor của `Employee` phải gọi `super(...)` ở dòng đầu tiên, và `Manager` phải gọi `super(...)` phù hợp với `Employee` (đồng thời giữ nguyên biến che khuất `String name;` trong `Manager`).",
        key_takeaway="Kiểm tra 4 bẫy kinh điển khi sửa lỗi kế thừa: thừa `void` ở constructor, `super(...)` không đứng dòng đầu, mất default constructor của cha, và field hiding.",
        hints=[
            (1, "Kiểm tra constructor của `Person`", "Constructor có được phép viết kiểu trả về `void` không?"),
            (2, "Kiểm tra `super(...)` ở `Employee` và `Manager`", "Vị trí `super(n);` trong `Employee(String, String)` đang đứng dòng mấy? `Manager` đang ngầm gọi `super()` nào của `Employee`?"),
        ],
        difficulty="ADVANCED",
        code_blocks=[make_code_block("""abstract class Person {
    String name;
    public void Person(String s_name) { // Lỗi 1: thừa void
        name = s_name;
    }
    public void introduce() {
        System.out.println("My name is +"name); // Lỗi 2: sai dấu ngoặc kép
    }
}

class Employee extends Person {
    String id;
    public Employee(String sid) { // Lỗi 3: thiếu super(...) khi Person mất default ctor
        name = "";
        id = sid;
    }
    public Employee(String n, String sid) {
        id = sid;
        super(n); // Lỗi 4: super(n) phải là câu lệnh đầu tiên!
    }
}

class Manager extends Employee {
    String name; // Lưu ý: GIỮ NGUYÊN khai báo này (field hiding)
    double allowance;
    public Manager(String n, double a) { // Lỗi 5: Employee không có constructor mặc định!
        name = n;
        allowance = a;
    }
}

public class Test {
    public static void main(String[] args) {
        Person p = new Employee(); // Lỗi 6: không có Employee() không tham số
        p.introduce();
    }
}""", filename="BrokenHierarchy.java", highlight_lines=[3, 7, 13, 19, 26, 34])],
        capabilities=["java_code_analysis", "COMPILE_ERROR_CHECK"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": "// Chỉ ra các lỗi biên dịch và viết lại phiên bản biên dịch được (giữ nguyên `String name;` trong Manager)",
            "modelSolution": """abstract class Person {
    String name;

    public Person(String s_name) { // Bỏ void
        this.name = s_name;
    }

    public void introduce() {
        System.out.println("My name is " + name); // Sửa nối chuỗi
    }
}

class Employee extends Person {
    String id;

    public Employee(String sid) {
        super(""); // Gọi tường minh constructor cha
        this.id = sid;
    }

    public Employee(String n, String sid) {
        super(n); // Đặt super(n) lên dòng đầu tiên
        this.id = sid;
    }
}

class Manager extends Employee {
    String name; // Giữ nguyên theo yêu cầu đề (field hiding)
    double allowance;

    public Manager(String n, double a) {
        super(""); // Gọi Employee(String sid) (hoặc thêm Employee() mặc định)
        this.name = n;
        this.allowance = a;
    }
}

public class Test {
    public static void main(String[] args) {
        Person p = new Employee("E001"); // Truyền đối số đúng constructor
        p.introduce();
    }
}""",
            "modelCodeBlock": make_code_block("""abstract class Person {
    String name;
    public Person(String s_name) { this.name = s_name; }
    public void introduce() { System.out.println("My name is " + name); }
}

class Employee extends Person {
    String id;
    public Employee(String sid) { super(""); this.id = sid; }
    public Employee(String n, String sid) { super(n); this.id = sid; }
}

class Manager extends Employee {
    String name; // Giữ nguyên (field hiding!)
    double allowance;
    public Manager(String n, double a) {
        super("");
        this.name = n;
        this.allowance = a;
    }
}

public class Test {
    public static void main(String[] args) {
        Person p = new Employee("E001");
        p.introduce();
    }
}""", filename="FixedHierarchy.java"),
            "rubric": [
                {"id": "rub-void-ctor", "criterion": "Phát hiện và bỏ `void` khỏi `public void Person(String s_name)` và sửa lỗi chuỗi `\"My name is \" + name`", "pointsWeight": 25, "required": True},
                {"id": "rub-super-first", "criterion": "Đưa `super(n);` lên dòng đầu tiên của `Employee(String n, String sid)`", "pointsWeight": 25, "required": True},
                {"id": "rub-super-chain", "criterion": "Bổ sung lời gọi `super(...)` hợp lệ trong `Employee(String sid)` và `Manager(String n, double a)` (giữ nguyên `String name;` trong `Manager`)", "pointsWeight": 30, "required": True},
                {"id": "rub-main-call", "criterion": "Sửa lệnh `new Employee()` trong `main` cho khớp constructor hiện có (hoặc thêm constructor không tham số)", "pointsWeight": 20, "required": True},
            ],
            "commonErrors": [
                "Xóa mất `String name;` trong lớp `Manager` trái với ghi chú bắt buộc giữ nguyên của đề bài.",
                "Quên sửa `Employee(String sid)` sau khi bỏ `void` ở `Person(String s_name)` (khiến `Person` không còn default constructor).",
            ],
            "suggestedMinutes": 15,
            "placeholder": "Liệt kê các lỗi biên dịch và viết mã Java đã sửa...",
        },
    )

    # UET Midterm Q4b — Authentic SHORT_ANSWER Field Hiding Output Trace!
    add_uet(
        ex_mid, "4b",
        chapter_id="it3100-ch-06", topic_id="it3100-tp-inheritance-super",
        extra_topic_ids=["it3100-tp-dynamic-binding-polymorphism"],
        question_type="short_answer",
        stem="Sau khi sửa lỗi biên dịch ở hệ thống lớp `Person` / `Employee` / `Manager` (vẫn giữ nguyên thuộc tính che khuất `String name;` trong `Manager`), đoạn mã sau in ra 2 dòng nào trên màn hình?",
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Câu dự đoán đầu ra bẫy Field Hiding từ UET-VNU giữa kỳ 2020-2021 (Câu 4b, it3100-mat-055 tr. 3). Gắn PROVISIONAL chờ javac 25.0.1 xác minh.",
        material_id="it3100-mat-055", pdf_page=3, orig_qnum="Câu 4b",
        hust_slide_ref=("it3100-mat-006", 36, "Che khuất thuộc tính (Field Hiding) trong kế thừa"),
        explanation_summary="Dòng 1 in `My name is Terry`, dòng 2 chỉ in `My name is` (với `Person.name` là chuỗi rỗng `\"\"` vì `Manager.name = \"John\"` chỉ gán vào biến bị che khuất của `Manager`, không phải `Person.name`!).",
        correct_reasoning="Trong Java, thuộc tính KHÔNG có tính đa hình (không bị ghi đè mà chỉ bị che khuất — field hiding). Phương thức `introduce()` được định nghĩa trong `Person` nên luôn đọc `Person.name` (bằng `\"\"` do `super(\"\")`), trong khi constructor của `Manager` chỉ gán `\"John\"` vào `Manager.name`!",
        key_takeaway="Field trong Java dùng liên kết tĩnh theo lớp định nghĩa phương thức (Field Hiding), KHÔNG đa hình như Method Overriding!",
        hints=[
            (1, "Cảnh giác bẫy Field Hiding", "`Manager` khai báo lại `String name;`. Khi `m2.introduce()` chạy, phương thức này nằm ở lớp nào?"),
            (2, "Truy vết `Person.name` của `m2`", "`Manager` gọi `super(\"\")` nên `Person.name` bằng `\"\"`, còn `this.name = \"John\"` chỉ gán cho `Manager.name`!"),
        ],
        difficulty="ADVANCED",
        code_blocks=[make_code_block("""abstract class Person {
    String name;
    public Person(String s_name) { this.name = s_name; }
    public void introduce() { System.out.println("My name is " + name); }
}

class Employee extends Person {
    String id;
    public Employee(String sid) { super(""); this.id = sid; }
    public Employee(String n, String sid) { super(n); this.id = sid; }
}

class Manager extends Employee {
    String name; // Field hiding!
    double allowance;
    public Manager(String n, double a) {
        super("");
        this.name = n;
        this.allowance = a;
    }
}

public class Main {
    public static void main(String[] args) {
        Employee m1 = new Employee("Terry", "cn2246");
        m1.introduce();
        Manager m2 = new Manager("John", 0.5);
        m2.introduce();
    }
}""", filename="FieldHidingTrap.java", highlight_lines=[14, 17, 18])],
        capabilities=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
        needs_java_verification=True,
        short_answer_config={
            "acceptedAnswers": [
                "My name is Terry\nMy name is",
                "My name is Terry\nMy name is ",
            ],
            "normalizationPolicy": "JAVA_OUTPUT",
            "caseSensitive": True,
            "preserveInternalWhitespace": True,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": True,
            "inputMode": "java_output",
            "placeholder": "Nhập đúng 2 dòng output...",
            "gradingHintVi": "Gồm 2 dòng (chú ý dòng 2 không in chữ John do field hiding!).",
        },
    )

    exams = [
        {
            "id": ex_d1,
            "subjectId": "it3100",
            "title": "Đề tham khảo trường ngoài (UET-VNU INT2204) — Đề thi cuối kỳ Đề 1",
            "semester": "external-uet",
            "examCode": "EXT-UET-INT2204-D1",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 13,
            "actualQuestionCount": len(order_d1),
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 90,
            "durationIsEstimated": False,
            "gradingNote": (
                "Tài liệu tham khảo trường ngoài (UET — ĐH Công nghệ, ĐHQG Hà Nội, môn INT2204, nguồn it3100-mat-053), KHÔNG phải đề thi HUST. "
                "Gồm 10 câu trắc nghiệm chọn nhiều đáp án và 3 bài tự luận Java (`SELF_CHECK`). "
                "Đề gốc không có đáp án chính thức (chỉ có ghi chú sinh viên không đáng tin) -> toàn bộ câu giữ trạng thái PROVISIONAL; câu mã Java chờ xác minh javac 25.0.1."
            ),
            "sourceMaterialId": "it3100-mat-053",
            "pdfPageStart": 2,
            "pdfPageEnd": 4,
            "questionOrder": order_d1,
            "missingQuestionNotes": [
                "Câu 4b (trình bày 2 mẫu thiết kế Design Patterns tổng quát) được lược giản vì nằm ngoài trọng tâm 12 chương cốt lõi IT3100 HUST."
            ],
            "sourceType": "SAMPLE_EXAM",
            "sourceInstitution": "UET-VNU",
            "supplementarySourceType": "external_university",
        },
        {
            "id": ex_2223,
            "subjectId": "it3100",
            "title": "Đề tham khảo trường ngoài (UET-VNU INT2204) — Tuyển chọn cuối kỳ 2022–2023 (Đề 2 & Đề 4)",
            "semester": "2022-2023",
            "examCode": "EXT-UET-INT2204-2223",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 18,
            "actualQuestionCount": len(order_2223),
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 90,
            "durationIsEstimated": False,
            "gradingNote": (
                "Tài liệu tham khảo trường ngoài (UET-VNU INT2204, tổng hợp Đề 4 HK1 2022–2023 it3100-mat-054 và Đề 2 HK2 2022–2023 it3100-mat-056), KHÔNG phải đề thi HUST. "
                "Đã loại trùng với Đề 1 (bài hệ thống lưu trữ FS) và lọc câu thuần Design Patterns ngoài syllabus HUST. "
                "Bao gồm trắc nghiệm 1/nhiều đáp án, trả lời ngắn Java output và tự luận Java (`SELF_CHECK`); tất cả gắn PROVISIONAL."
            ),
            "sourceMaterialId": "it3100-mat-054",
            "pdfPageStart": 2,
            "pdfPageEnd": 4,
            "questionOrder": order_2223,
            "missingQuestionNotes": [
                "Các câu trùng nội dung với Đề 1 (FS/Disk) và Giữa kỳ 2020–2021 được gộp về câu chuẩn hóa duy nhất và ghi nhận đủ trong `sourceRefs`."
            ],
            "sourceType": "SAMPLE_EXAM",
            "sourceInstitution": "UET-VNU",
            "supplementarySourceType": "external_university",
        },
        {
            "id": ex_mid,
            "subjectId": "it3100",
            "title": "Đề tham khảo trường ngoài (UET-VNU INT2204) — Đề giữa kỳ 2020–2021 (Đúng/Sai & Sửa lỗi Java)",
            "semester": "2020-2021-HK1",
            "examCode": "EXT-UET-INT2204-MID2021",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 18,
            "actualQuestionCount": len(order_mid),
            "answerKeyStatus": "NO_KEY",
            "durationMinutes": 60,
            "durationIsEstimated": True,
            "gradingNote": (
                "Tài liệu tham khảo trường ngoài (UET-VNU giữa kỳ 2020–2021, nguồn it3100-mat-055), KHÔNG phải đề thi HUST. "
                "Đã lọc bỏ các mục OCR bị mờ/nhiễu nặng trên bản scan (ý 1.3, 1.11, 1.12) và gộp 3 câu trùng với Đề 2 cuối kỳ. "
                "Nổi bật với 15 câu Đúng/Sai kiểm tra bẫy lý thuyết và Câu 4a/4b sửa lỗi constructor & field hiding."
            ),
            "sourceMaterialId": "it3100-mat-055",
            "pdfPageStart": 2,
            "pdfPageEnd": 3,
            "questionOrder": order_mid,
            "missingQuestionNotes": [
                "Các dòng mờ/nhiễu scan trên trang 2 (1.3, 1.11, 1.12) bị bỏ qua để đảm bảo độ chính xác đề bài."
            ],
            "sourceType": "SAMPLE_EXAM",
            "sourceInstitution": "UET-VNU",
            "supplementarySourceType": "external_university",
        },
    ]
    return questions, exams


# =============================================================================
# 4. HCMUT / BKHCM (`it3100-mat-050`, 5 readable OCR pages: p.2, 3, 4, 30, 60)
#    No official key in PDF -> ALL marked PROVISIONAL (+ needsJavaVerification for Java code).
# =============================================================================

def build_hcmut_questions() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    exam_id = "it3100-exam-ext-hcmut-outline"
    items = [
        dict(orig="Câu 1", page=2, ch="it3100-ch-01", tp="it3100-tp-java-platform-jvm", diff="FOUNDATION",
             stem="Tệp mã nguồn (source code) của Java có phần mở rộng là gì?",
             opts=[("A", ".class"), ("B", ".java"), ("C", ".com"), ("D", "Tất cả đều sai")],
             correct=["opt-b"], slide=("it3100-mat-001", 33, "Quy trình biên dịch tệp .java thành .class"),
             sum="Tệp mã nguồn Java có đuôi `.java`; sau khi biên dịch bằng `javac` mới tạo ra tệp bytecode `.class`.",
             rea="Mỗi lớp `public` phải được lưu trong tệp có tên trùng tên lớp kèm phần mở rộng `.java`.",
             tip="Source code = `.java`; Bytecode = `.class`."),
        dict(orig="Câu 2", page=2, ch="it3100-ch-01", tp="it3100-tp-oop-overview", diff="FOUNDATION",
             stem="Đặc điểm nào sau đây mô tả đúng về Lập trình hướng đối tượng (OOP)?",
             opts=[("A", "Diễn đạt thiếu tự nhiên"), ("B", "Chương trình là sự tương tác và hoạt động của các đối tượng"), ("C", "Khó mô tả những quan hệ phức tạp"), ("D", "Bảo mật kém")],
             correct=["opt-b"], slide=("it3100-mat-001", 9, "Đặc điểm công nghệ hướng đối tượng"),
             sum="Trong OOP, chương trình được cấu trúc như một tập các đối tượng mang trạng thái và hành vi tương tác với nhau.",
             rea="Các phương án A, C, D thực chất là nhược điểm của lập trình hướng thủ tục/cấu trúc truyền thống.",
             tip="OOP mô phỏng thế giới thực qua các đối tượng tương tác."),
        dict(orig="Câu 3", page=2, ch="it3100-ch-01", tp="it3100-tp-oop-overview", diff="FOUNDATION",
             stem="Ưu điểm của Lập trình hướng đối tượng (OOP) là gì?",
             opts=[("A", "Dễ mô tả các quan hệ phân cấp trong thế giới thực"), ("B", "Tăng tính bảo mật / đóng gói dữ liệu"), ("C", "Cả A và B đều đúng"), ("D", "Cả A và B đều sai")],
             correct=["opt-c"], slide=("it3100-mat-001", 10, "Ưu điểm của OOP"),
             sum="Cả A và B đều là ưu điểm cốt lõi của OOP (kế thừa mô tả phân cấp thực tế, đóng gói bảo vệ dữ liệu).",
             rea="Tính đóng gói ẩn dữ liệu nội bộ còn tính kế thừa mô tả tự nhiên các quan hệ tổng quát hóa/chuyên biệt hóa.",
             tip="OOP mạnh ở mô hình hóa phân cấp (Inheritance) và bảo vệ dữ liệu (Encapsulation)."),
        dict(orig="Câu 4", page=2, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control", diff="FOUNDATION",
             stem="Cho biết kết quả in ra của đoạn mã Java sau:",
             opts=[("A", "6"), ("B", "0"), ("C", "5"), ("D", "Lỗi cú pháp")],
             correct=["opt-a"], slide=("it3100-mat-002", 42, "Thứ tự ưu tiên toán tử số học"),
             java=True,
             code="""public class Demo {
    public static void main(String[] args) {
        int x = 5, y = 2;
        System.out.println(x + x % y);
    }
}""",
             caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
             sum="Kết quả in ra là `6`: phép chia lấy dư `%` có độ ưu tiên cao hơn phép cộng `+`, nên `5 % 2 = 1`, rồi `5 + 1 = 6`.",
             rea="Trong Java, `*`, `/`, `%` có cùng độ ưu tiên và cao hơn `+`, `-`.",
             tip="Tính `x % y` trước (`5 % 2 = 1`), sau đó mới cộng `x` (`5 + 1 = 6`)."),
        dict(orig="Câu 5", page=3, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control", diff="STANDARD",
             stem="Cho biết kết quả biên dịch và thực thi của đoạn mã Java sau:",
             opts=[
                 ("A", "Lỗi biên dịch (không thể chuyển ngầm định từ `double` sang `int`)"),
                 ("B", "Xuất ra số ngẫu nhiên từ 1 đến 10"),
                 ("C", "Xuất ra số ngẫu nhiên từ 0 đến 1"),
                 ("D", "Lỗi khi chạy chương trình"),
             ],
             correct=["opt-a"], slide=("it3100-mat-002", 34, "Ép kiểu thu hẹp double sang int"),
             java=True,
             code="""public class Rand {
    public static void main(String[] args) {
        int iRand;
        iRand = Math.random();
        System.out.println(iRand);
    }
}""",
             caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
             sum="Lỗi biên dịch (`possible lossy conversion from double to int`): `Math.random()` trả về kiểu `double`, không thể gán trực tiếp cho biến `int` nếu không ép kiểu tường minh.",
             rea="Chuyển từ `double` sang `int` là narrowing conversion nên Java bắt buộc viết `(int) Math.random()` (và lưu ý `(int) Math.random()` luôn bằng `0` vì `0.0 <= Math.random() < 1.0`).",
             tip="`Math.random()` trả về `double` trong `[0.0, 1.0)` -> gán thẳng vào `int` là Lỗi biên dịch!"),
        dict(orig="Câu 6", page=3, ch="it3100-ch-01", tp="it3100-tp-oop-overview", diff="FOUNDATION",
             stem="Ngôn ngữ lập trình nào sau đây hỗ trợ lập trình hướng đối tượng (OOP)?",
             opts=[("A", "Ngôn ngữ C++"), ("B", "Ngôn ngữ C#"), ("C", "Cả A và B đều đúng"), ("D", "Ngôn ngữ C")],
             correct=["opt-c"], slide=("it3100-mat-001", 30, "Các ngôn ngữ lập trình hướng đối tượng"),
             sum="Cả C++ và C# đều hỗ trợ OOP; ngôn ngữ C thuần là ngôn ngữ hướng thủ tục.",
             rea="Bên cạnh Java, các ngôn ngữ OOP phổ biến gồm C++, C#, Python, Ruby...",
             tip="C là hướng thủ tục; C++, C#, Java hỗ trợ OOP."),
        dict(orig="Câu 7", page=3, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control", diff="FOUNDATION",
             stem="Cho biết kết quả in ra của đoạn mã Java sau:",
             opts=[("A", "true false"), ("B", "true"), ("C", "false"), ("D", "Lỗi cú pháp")],
             correct=["opt-c"], slide=("it3100-mat-002", 42, "Toán tử logic &&"),
             java=True,
             code="""public class Demo {
    public static void main(String[] args) {
        boolean x = true, y = false;
        System.out.println(x && y);
    }
}""",
             caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
             sum="Kết quả in ra là `false` vì phép AND logic `true && false` cho giá trị `false`.",
             rea="Toán tử `&&` chỉ trả về `true` khi cả hai toán hạng đều `true`.",
             tip="`true && false == false`; `true || false == true`."),
        dict(orig="Câu 8", page=3, ch="it3100-ch-02", tp="it3100-tp-java-syntax-identifiers", diff="FOUNDATION",
             stem="Quy tắc đặt định danh (identifier) hợp lệ trong Java là gì?",
             opts=[
                 ("A", "Bắt đầu bằng chữ cái, dấu gạch dưới `_` hoặc ký tự `$`"),
                 ("B", "Các ký tự tiếp theo là chữ cái, chữ số, `_` hoặc `$` (không chứa khoảng trắng hay ký hiệu phép toán)"),
                 ("C", "Từ khóa và định danh phân biệt chữ hoa/chữ thường (case-sensitive)"),
                 ("D", "Tất cả đều đúng"),
             ],
             correct=["opt-d"], slide=("it3100-mat-002", 9, "Quy tắc đặt định danh trong Java"),
             sum="Tất cả các quy tắc A, B, C đều đúng theo đặc tả định danh Java (ngoài ra định danh không được trùng từ khóa Java).",
             rea="Java phân biệt chữ hoa/thường (`count` khác `Count`), không cho bắt đầu bằng chữ số và không cho dùng ký tự đặc biệt ngoài `_` và `$`.",
             tip="Định danh hợp lệ: bắt đầu bởi `[A-Za-z_$]`, không trùng keyword, phân biệt hoa/thường."),
        dict(orig="Câu 9", page=4, ch="it3100-ch-04", tp="it3100-tp-memory-equals-gc", diff="FOUNDATION",
             stem="Biến đối tượng (reference variable) trong Java có bản chất là gì?",
             opts=[
                 ("A", "Thường được gọi tắt là đối tượng trong giao tiếp hằng ngày"),
                 ("B", "Là bản thân vùng nhớ chứa các thuộc tính trên Heap"),
                 ("C", "Về bản chất kỹ thuật, là biến lưu địa chỉ tham chiếu đến một đối tượng thực thể của lớp trên Heap"),
                 ("D", "Cả A và C đều đúng"),
             ],
             correct=["opt-d"], slide=("it3100-mat-004", 33, "Biến tham chiếu trên Stack và đối tượng trên Heap"),
             sum="Cả A và C đều đúng: về kỹ thuật biến đối tượng lưu tham chiếu (địa chỉ) trên Stack trỏ tới đối tượng thật trên Heap, và trong thực hành hay được gọi gọn là đối tượng.",
             rea="Hiểu đúng sự tách biệt giữa biến tham chiếu (Stack) và đối tượng (Heap) giúp lý giải toán tử `==`, gán tham chiếu và Garbage Collection.",
             tip="Biến đối tượng giữ tham chiếu (Stack) trỏ tới thực thể (Heap)."),
        dict(orig="Câu 10", page=4, ch="it3100-ch-01", tp="it3100-tp-oop-overview", diff="FOUNDATION",
             stem="Đâu là các nhược điểm thường gặp của Lập trình hướng thủ tục (POP) khi dự án phình to?",
             opts=[("A", "Diễn đạt bài toán thực tế kém tự nhiên"), ("B", "Khó mô tả các quan hệ phức tạp và mở rộng"), ("C", "Dữ liệu toàn cục dễ bị truy cập/sửa đổi thiếu kiểm soát"), ("D", "Tất cả các câu đều đúng")],
             correct=["opt-d"], slide=("it3100-mat-001", 7, "Hạn chế lập trình hướng thủ tục"),
             sum="Tất cả A, B, C đều là hạn chế của mô hình hướng thủ tục khi xây dựng phần mềm lớn.",
             rea="OOP ra đời để khắc phục chính 3 vấn đề này nhờ đóng gói, trừu tượng hóa, kế thừa và đa hình.",
             tip="3 hạn chế chính của POP: dữ liệu ít bảo vệ, khó mô tả thực tế phức tạp, khó bảo trì mở rộng."),
        dict(orig="Câu 11", page=4, ch="it3100-ch-01", tp="it3100-tp-java-platform-jvm", diff="FOUNDATION",
             stem="Bộ công cụ phát triển Java (JDK — Java Development Kit) bao gồm những thành phần chính nào?",
             opts=[
                 ("A", "Thư viện lớp (Classes), Trình biên dịch (`javac`), Công cụ gỡ lỗi (Debugger), và Môi trường chạy JRE"),
                 ("B", "Chỉ gồm Thư viện lớp, Trình biên dịch và Debugger (không có JRE)"),
                 ("C", "Chỉ gồm Thư viện lớp và JRE (không có công cụ phát triển)"),
                 ("D", "Chỉ gồm trình gỡ lỗi và JRE"),
             ],
             correct=["opt-a"], slide=("it3100-mat-001", 34, "Quan hệ JDK, JRE và JVM"),
             sum="JDK bao trọn JRE (JVM + thư viện lớp chuẩn) cùng các công cụ phát triển như trình biên dịch `javac`, debugger (`jdb`), `javadoc`...",
             rea="Mối quan hệ bao hàm chuẩn: `JDK ⊃ JRE ⊃ JVM`.",
             tip="Nhớ bao hàm: `JDK = JRE + công cụ phát triển (javac, debugger, ...)`; `JRE = JVM + thư viện chuẩn`."),
        dict(orig="Câu 12", page=4, ch="it3100-ch-01", tp="it3100-tp-oop-overview", diff="FOUNDATION",
             stem="OOP là viết tắt của cụm từ tiếng Anh nào?",
             opts=[("A", "Object Online Programming"), ("B", "Object Of a Program"), ("C", "Object-Oriented Programming"), ("D", "Tất cả đều đúng")],
             correct=["opt-c"], slide=("it3100-mat-001", 4, "Khái niệm Object-Oriented Programming"),
             sum="OOP là viết tắt của Object-Oriented Programming (Lập trình hướng đối tượng).",
             rea="Đây là thuật ngữ chuẩn quốc tế của môn học IT3100.",
             tip="OOP = Object-Oriented Programming."),
        dict(orig="Câu 13", page=4, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control", diff="FOUNDATION",
             stem="Các từ khóa cấu trúc rẽ nhánh hợp lệ trong Java gồm những từ nào?",
             opts=[
                 ("A", "`if`, `else`, `switch`, `case`, `default`, `break`"),
                 ("B", "`IF`, `ELSE`, `SWITCH`, `CASE`, `DEFAULT`, `BREAK`"),
                 ("C", "Cả hai phương án A và B đều đúng"),
                 ("D", "Cả hai phương án A và B đều sai"),
             ],
             correct=["opt-a"], slide=("it3100-mat-002", 50, "Cấu trúc rẽ nhánh if-else và switch-case"),
             sum="Đáp án A: mọi từ khóa trong Java đều viết chữ thường toàn bộ và phân biệt chữ hoa/thường.",
             rea="Viết hoa `IF`, `ELSE` sẽ bị trình biên dịch xem là định danh thông thường chứ không phải từ khóa.",
             tip="Tất cả từ khóa Java đều viết thường (`lowercase`)."),
        dict(orig="Câu 18", page=30, ch="it3100-ch-08", tp="it3100-tp-dynamic-binding-polymorphism", diff="FOUNDATION",
             stem="Cho biết kết quả in ra của đoạn mã Java sau:",
             opts=[("A", "my father"), ("B", "my son"), ("C", "null"), ("D", "Tất cả đều sai")],
             correct=["opt-b"], slide=("it3100-mat-008", 20, "Liên kết động trong Java"),
             java=True,
             code="""class Father {
    void out() {
        System.out.println("my father");
    }
}

class Son extends Father {
    @Override
    void out() {
        System.out.println("my son");
    }
}

public class Demo {
    public static void main(String[] args) {
        Father f = new Son();
        f.out();
    }
}""",
             caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
             sum="Kết quả in ra là `my son` nhờ cơ chế liên kết động (dynamic binding) gọi phương thức `out()` đã ghi đè của đối tượng thực tế `Son`.",
             rea="`Father f = new Son();` là upcasting; phương thức `out()` có phạm vi mặc định cùng gói và được ghi đè ở `Son`, nên lúc chạy gọi `Son.out()`.",
             tip="Tham chiếu kiểu cha trỏ đối tượng con -> gọi phương thức override của con."),
        dict(orig="Câu 19", page=30, ch="it3100-ch-06", tp="it3100-tp-inheritance-super", diff="FOUNDATION",
             stem="Ưu điểm của tính kế thừa (Inheritance) trong OOP là gì?",
             opts=[("A", "Giúp tái sử dụng mã nguồn"), ("B", "Tiết kiệm công sức lập trình"), ("C", "Giảm lặp mã giúp tiết kiệm công sức kiểm thử/bảo trì phần chung"), ("D", "Tất cả đều đúng")],
             correct=["opt-d"], slide=("it3100-mat-006", 8, "Ưu điểm của tái sử dụng mã nguồn"),
             sum="Tất cả các phương án A, B, C đều là lợi ích của tái sử dụng mã nguồn thông qua kế thừa.",
             rea="Đặt logic chung tại lớp cha giúp tránh sao chép mã và chỉ cần kiểm thử/sửa lỗi phần chung ở một chỗ.",
             tip="Tái sử dụng mã -> giảm lặp, tiết kiệm công sức viết và bảo trì."),
        dict(orig="Câu 20", page=60, ch="it3100-ch-03", tp="it3100-tp-access-modifiers-packages", diff="FOUNDATION",
             stem="Cú pháp nào hợp lệ để nhập (import) các lớp từ một gói (`package`) trong Java?",
             opts=[
                 ("A", "`import PackageName.*;` và `import PackageName.ClassName;`"),
                 ("B", "`import PackageCha.PackageCon.*;` và `import PackageCha.PackageCon.ClassName;`"),
                 ("C", "Cả A và B đều đúng"),
                 ("D", "Cả A và B đều sai"),
             ],
             correct=["opt-c"], slide=("it3100-mat-005", 46, "Cú pháp import package trong Java"),
             sum="Cả A và B đều là cú pháp `import` hợp lệ (nhập từng lớp cụ thể hoặc nhập tất cả lớp trực tiếp trong gói/gói con bằng `*`).",
             rea="Lưu ý `import pkg.*;` chỉ nhập các lớp ngay trong `pkg`, KHÔNG tự động nhập đệ quy các gói con bên trong `pkg`.",
             tip="`import a.b.*;` chỉ nhập lớp của `a.b`, không nhập gói con `a.b.c`."),
        dict(orig="Câu 21", page=60, ch="it3100-ch-03", tp="it3100-tp-access-modifiers-packages", diff="FOUNDATION",
             stem="Trong một tệp mã nguồn `.java`, thứ tự khai báo đúng của `package`, `import`, và `class` là gì?",
             opts=[("A", "`package`, `import`, `class`"), ("B", "`class`, `import`, `package`"), ("C", "`import`, `package`, `class`"), ("D", "`package`, `class`, `import`")],
             correct=["opt-a"], slide=("it3100-mat-003", 20, "Cấu trúc tệp mã nguồn Java"),
             sum="Thứ tự bắt buộc trong tệp `.java`: `package` (nếu có, tối đa 1) -> `import` (0 hoặc nhiều) -> khai báo `class`/`interface`.",
             rea="Đặt `import` trước `package` hoặc đặt `package` sau `class` đều gây lỗi biên dịch ngay lập tức.",
             tip="Ghi nhớ chuỗi PIC: `Package -> Import -> Class`."),
        dict(orig="Câu 22", page=60, ch="it3100-ch-02", tp="it3100-tp-java-syntax-identifiers", diff="FOUNDATION",
             stem="Từ nào sau đây là một từ khóa (keyword) hợp lệ trong Java?",
             opts=[("A", "`implements`"), ("B", "`malloc`"), ("C", "`calloc`"), ("D", "`FALSE`")],
             correct=["opt-a"], slide=("it3100-mat-002", 9, "Từ khóa trong Java"),
             sum="`implements` là từ khóa Java dùng để lớp cài đặt giao diện. `malloc`/`calloc` là hàm cấp phát bộ nhớ của C, còn `FALSE` viết hoa không phải từ khóa hay literal boolean (`false` viết thường mới đúng).",
             rea="Java tự quản lý bộ nhớ bằng `new` và Garbage Collector, không có `malloc`/`calloc`.",
             tip="Từ khóa Java luôn viết thường; `implements` là từ khóa chuẩn."),
        dict(orig="Câu 23", page=60, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface", diff="FOUNDATION",
             stem="Dùng từ khóa nào sau đây trong Java để một lớp hiện thực một Giao diện (`interface`)?",
             opts=[("A", "`implement`"), ("B", "`implements`"), ("C", "`Implement`"), ("D", "`Implements`")],
             correct=["opt-b"], slide=("it3100-mat-007", 45, "Cú pháp implements giao diện"),
             sum="Từ khóa chuẩn là `implements` (viết thường toàn bộ và có chữ `s` ở cuối).",
             rea="Cả `extends` và `implements` trong Java đều có chữ `s` ở cuối và viết thường.",
             tip="Nhớ cả hai từ khóa đều có `s` và viết thường: `extends`, `implements`."),
    ]

    questions: list[dict[str, Any]] = []
    q_order: list[str] = []
    for idx, it in enumerate(items, start=1):
        qid = f"it3100-q-ext-hcmut-{idx:03d}"
        q_order.append(qid)
        options = make_options(it["opts"])
        is_java = bool(it.get("java"))
        cid = it["correct"][0]
        opt_exps = {
            o["id"]: (f"Đúng: {it['sum']}" if o["id"] == cid else f"Sai: phương án '{o['text']}' không phù hợp với đặc tả Java/OOP.")
            for o in options
        }
        questions.append(
            make_question(
                qid=qid,
                chapter_id=it["ch"],
                topic_id=it["tp"],
                question_type="single_choice",
                stem=it["stem"],
                options=options,
                correct_option_ids=it["correct"],
                verification_status="PROVISIONAL",
                answer_basis="INDEPENDENT_SOLVE",
                verification_notes=(
                    f"Đề cương tham khảo trường ngoài HCMUT/BKHCM ({it['orig']}, it3100-mat-050 tr. {it['page']} từ OCR mẫu). "
                    "PDF gốc không kèm bảng đáp án -> gắn PROVISIONAL"
                    + (" + chờ javac 25.0.1 xác minh thực thi." if is_java else " kèm đối chiếu slide HUST IT3100.")
                ),
                source_institution="HCMUT",
                supplementary_source_type="external_university",
                material_id="it3100-mat-050",
                pdf_page=it["page"],
                orig_qnum=it["orig"],
                hust_slide_ref=it.get("slide"),
                explanation_summary=it["sum"],
                correct_reasoning=it["rea"],
                key_takeaway=it["tip"],
                option_explanations=opt_exps,
                hints=[
                    (1, "Xác định kiến thức", f"Liên hệ kiến thức chương {it['ch'][-2:]} về {it['tp'].replace('it3100-tp-', '').replace('-', ' ')}."),
                    (2, "Điểm chốt", it["tip"]),
                ],
                difficulty=it["diff"],
                code_blocks=[make_code_block(it["code"])] if it.get("code") else None,
                capabilities=it.get("caps"),
                exam_ref=(exam_id, it["orig"].replace("Câu ", "")),
                needs_java_verification=is_java,
            )
        )

    exam = {
        "id": exam_id,
        "subjectId": "it3100",
        "title": "Đề tham khảo trường ngoài (HCMUT/BKHCM) — Đề cương trắc nghiệm OOP Java (mẫu OCR đọc rõ)",
        "semester": "external-hcmut",
        "examCode": "EXT-HCMUT-OOP-EXCERPT",
        "completeness": "EXCERPT",
        "expectedQuestionCount": 19,
        "actualQuestionCount": len(q_order),
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 25,
        "durationIsEstimated": True,
        "gradingNote": (
            "Tài liệu tham khảo trường ngoài (ĐH Bách khoa TP.HCM — HCMUT, nguồn it3100-mat-050), KHÔNG phải đề thi HUST. "
            "Trích tuyển 19 câu đọc rõ từ 5 trang mẫu OCR (tr. 2, 3, 4, 30, 60) của bản scan 60 trang không kèm đáp án gốc. "
            "Tất cả các câu gắn PROVISIONAL; 4 câu phân tích mã Java chờ xác minh javac 25.0.1."
        ),
        "sourceMaterialId": "it3100-mat-050",
        "pdfPageStart": 2,
        "pdfPageEnd": 60,
        "questionOrder": q_order,
        "missingQuestionNotes": [
            "Chỉ trích xuất các trang đã chạy Apple Vision OCR với độ tin cậy cao (tr. 2, 3, 4, 30, 60); các trang scan còn lại chưa OCR đầy đủ."
        ],
        "sourceType": "SAMPLE_EXAM",
        "sourceInstitution": "HCMUT",
        "supplementarySourceType": "external_university",
    }
    return questions, exam


# =============================================================================
# 5. HUST Java Exercise Deck (`it3100-mat-016`, 58p SoICT lecturer practice deck)
#    Clearly tagged `HUST-Exercises` / `slide_exercise` — distinct from past exams!
# =============================================================================

def build_hust_ex16_questions() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    exam_id = "it3100-exam-hust-ex16-deck"
    questions: list[dict[str, Any]] = []
    q_order: list[str] = []
    seq = 0

    def add_ex16(orig_num: str, **kwargs: Any) -> None:
        nonlocal seq
        seq += 1
        qid = f"it3100-q-ex16-{seq:03d}"
        q_order.append(qid)
        questions.append(
            make_question(
                qid=qid,
                source_institution="HUST-Exercises",
                supplementary_source_type="slide_exercise",
                material_id="it3100-mat-016",
                evidence_type="SLIDE",
                orig_qnum=orig_num,
                exam_ref=(exam_id, orig_num),
                **kwargs,
            )
        )

    # --- A. Choice & Code Analysis exercises from m016 pages 17-21, 27-31, 36, 39 ---
    ex16_choices = [
        dict(
            orig="TN-1", page=17, ch="it3100-ch-02", tp="it3100-tp-java-syntax-identifiers",
            qtype="multiple_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] Lựa chọn nào sau đây là tên biến (identifier) KHÔNG hợp lệ trong Java? (Chọn tất cả đáp án đúng)",
            opts=[("A", "`$char`"), ("B", "`1MyNumber`"), ("C", "`case`"), ("D", "`_int`")],
            correct=["opt-b", "opt-c"],
            slide=("it3100-mat-002", 9, "Quy tắc đặt định danh trong Java"),
            java=True,
            code="""public class IdentifierCheck {
    public static void main(String[] args) {
        int $char = 1;  // Hợp lệ: bắt đầu bằng '$'
        int _int = 2;   // Hợp lệ: bắt đầu bằng '_'
        // int 1MyNumber = 3; // LỖI: bắt đầu bằng chữ số
        // int case = 4;      // LỖI: trùng từ khóa Java
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="`1MyNumber` (bắt đầu bằng chữ số) và `case` (trùng từ khóa Java) đều là tên biến KHÔNG hợp lệ. `$char` và `_int` hợp lệ vì bắt đầu bằng `$` và `_` và không trùng từ khóa.",
            rea="Định danh Java được phép bắt đầu bằng chữ cái, `_` hoặc `$`, không được bắt đầu bằng số và không được trùng từ khóa (`case` là từ khóa trong `switch-case`).",
            tip="Bẫy rất hay gặp: `_int` và `$char` HỢP LỆ (không trùng từ khóa `int`/`char`); `1MyNumber` và `case` KHÔNG hợp lệ!",
        ),
        dict(
            orig="TN-2", page=18, ch="it3100-ch-02", tp="it3100-tp-java-syntax-identifiers",
            qtype="single_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] Câu lệnh khai báo biến kiểu `char` nào dưới đây KHÔNG sinh ra lỗi biên dịch trong Java?",
            opts=[("A", "`char my_char = 'c';`"), ("B", "`char your_char = 'int';`"), ("C", "`char what = 'Hello';`"), ("D", "`char what_char = \"L\";`")],
            correct=["opt-a"],
            slide=("it3100-mat-002", 26, "Kiểu dữ liệu ký tự char"),
            java=True,
            code="""public class CharCheck {
    public static void main(String[] args) {
        char my_char = 'c'; // Hợp lệ: 1 ký tự đơn trong dấu nháy đơn
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Chỉ `char my_char = 'c';` hợp lệ vì literal kiểu `char` chứa đúng 1 ký tự đặt trong dấu nháy đơn `'...'`.",
            rea="B và C đặt nhiều ký tự trong dấu nháy đơn (lỗi biên dịch); D đặt trong dấu nháy kép `\"L\"` là kiểu `String`, không gán được cho `char`.",
            tip="`char` dùng nháy đơn `'c'` cho ĐÚNG 1 ký tự; `\"L\"` là `String`.",
        ),
        dict(
            orig="TN-3", page=19, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control",
            qtype="single_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] Kết quả nhận được khi thực thi đoạn mã Java dưới đây là gì?",
            opts=[("A", "`y= 48` và `b= 48`"), ("B", "`y= 42` và `b= 48`"), ("C", "`y= 48` và `b= 42`"), ("D", "`y= 42` và `b= 42`")],
            correct=["opt-b"],
            slide=("it3100-mat-002", 41, "Toán tử tăng tiền tố ++a và hậu tố x++"),
            java=True,
            code="""public class Unary {
    public static void main(String[] args) {
        int x = 7;
        int y = 6 * x++;
        System.out.println(" y= " + y);
        int a = 7;
        int b = 6 * ++a;
        System.out.println(" b=  " + b);
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Kết quả là `y= 42` và `b= 48`: `x++` (hậu tố) dùng giá trị `7` trước (`6 * 7 = 42`) rồi mới tăng `x` lên `8`; `++a` (tiền tố) tăng `a` lên `8` trước rồi mới nhân (`6 * 8 = 48`).",
            rea="Phân biệt rõ tiền tố `++a` (tăng trước, lấy giá trị mới) và hậu tố `x++` (lấy giá trị cũ, tăng sau).",
            tip="`x++` = dùng trước tăng sau; `++a` = tăng trước dùng sau.",
        ),
        dict(
            orig="TN-4", page=20, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control",
            qtype="single_choice", diff="STANDARD",
            stem="[Slide Luyện tập HUST] Giả sử đoạn mã Java dưới đây biên dịch và chạy chính xác, hãy cho biết tập các kiểu dữ liệu nguyên thủy CÓ THỂ khai báo cho biến `c`?",
            opts=[
                ("A", "`short`, `int`, `long`, `float`, `double`"),
                ("B", "`short`, `char`, `int`, `float`, `double`"),
                ("C", "`byte`, `short`, `int`, `long`, `float`, `double`"),
                ("D", "`int`, `long`, `float`, `double`"),
            ],
            correct=["opt-d"],
            slide=("it3100-mat-002", 34, "Nâng kiểu số học (Numeric Promotion) trong Java"),
            java=True,
            code="""public class PromotionTest {
    public static void main(String[] args) {
        byte a = 7;
        short b = 3;
        int c = a * ++b; // Biểu thức (byte * short) tự nâng lên kiểu int!
        System.out.println(c);
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Tập kiểu hợp lệ cho `c` là `int`, `long`, `float`, `double` (D): phép nhân `a * ++b` trên `byte` và `short` tự động nâng kiểu lên `int`.",
            rea="Trong Java, mọi toán tử số học hai ngôi trên các kiểu nhỏ hơn `int` (`byte`, `short`, `char`) đều tự động nâng lên `int` trước khi tính toán. Do đó gán cho `byte`, `short` hay `char` mà không ép kiểu tường minh đều lỗi biên dịch.",
            tip="Quy tắc nâng kiểu Java: `byte`/`short`/`char` tham gia phép toán `+ - * /` luôn cho kết quả tối thiểu là `int`!",
        ),
        dict(
            orig="TN-5", page=21, ch="it3100-ch-02", tp="it3100-tp-operators-casting-control",
            qtype="single_choice", diff="STANDARD",
            stem="[Slide Luyện tập HUST] Kết quả nhận được khi thực thi đoạn mã Java dùng toán tử chia lấy dư `%` với số chia âm sau đây là gì?",
            opts=[("A", "`output: -1`"), ("B", "`output: 1`"), ("C", "`output: 4.5`"), ("D", "`output: 4`")],
            correct=["opt-b"],
            slide=("it3100-mat-002", 40, "Toán tử chia lấy dư % trong Java"),
            java=True,
            code="""public class RemainderTest {
    public static void main(String[] args) {
        int x = 9;
        int y = -2;
        System.out.println("output: " + x % y);
    }
}""",
            caps=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
            sum="Kết quả là `output: 1` vì trong Java dấu của phép dư `x % y` luôn lấy theo dấu của SỐ BỊ CHIA (`x = 9 > 0`), thỏa `x == (x / y) * y + (x % y)`.",
            rea="Ta có `9 / (-2) = -4` (chia nguyên cắt phần thập phân về 0), nên `9 % (-2) = 9 - (-4) * (-2) = 9 - 8 = 1`.",
            tip="Trong Java, dấu của `a % b` phụ thuộc vào `a` (số bị chia), KHÔNG phụ thuộc dấu của `b`!",
        ),
        dict(
            orig="TN-11", page=27, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="single_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] 'Chú trọng đến các tính chất quan trọng trong khi bỏ qua các chi tiết ít quan trọng trong ngữ cảnh bài toán' được gọi là gì?",
            opts=[("A", "Trừu tượng hóa (Abstraction)"), ("B", "Đa hình (Polymorphism)"), ("C", "Đóng gói (Encapsulation)"), ("D", "Che giấu thông tin (Information hiding)")],
            correct=["opt-a"],
            slide=("it3100-mat-003", 6, "Khái niệm Trừu tượng hóa"),
            java=False,
            sum="Đây là định nghĩa chuẩn của Trừu tượng hóa (Abstraction) trong slide IT3100 Ch.1 và Ch.3.",
            rea="Trừu tượng hóa lọc bỏ chi tiết thứ yếu để chỉ giữ lại thuộc tính/hành vi bản chất phục vụ bài toán; còn đóng gói/che giấu thông tin là ẩn chi tiết cài đặt bên trong.",
            tip="Lọc chi tiết quan trọng = Abstraction; Ẩn cài đặt bên trong = Encapsulation.",
        ),
        dict(
            orig="TN-12", page=28, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="single_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] 'Che đi các chi tiết cài đặt bên trong và chỉ cho thấy giao diện công khai của mô-đun' là đặc điểm của khái niệm nào?",
            opts=[("A", "Trừu tượng hóa"), ("B", "Đa hình"), ("C", "Đóng gói (Encapsulation)"), ("D", "Tái sử dụng")],
            correct=["opt-c"],
            slide=("it3100-mat-003", 35, "Đóng gói – Encapsulation"),
            java=False,
            sum="Đây là đặc trưng cốt lõi của Đóng gói (Encapsulation) kết hợp che giấu dữ liệu.",
            rea="Bên ngoài chỉ tương tác qua giao diện phương thức `public` mà không cần biết và không được phép can thiệp trực tiếp vào cài đặt bên trong.",
            tip="Che cài đặt + chỉ lộ giao diện = Đóng gói (Encapsulation).",
        ),
        dict(
            orig="TN-13", page=29, ch="it3100-ch-03", tp="it3100-tp-abstraction-encapsulation",
            qtype="single_choice", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] Phương án nào sau đây là khai báo phương thức hợp lệ trong Java?",
            opts=[
                ("A", "`void method1 { /* ... */ }`"),
                ("B", "`void method2() { /* ... */ }`"),
                ("C", "`void method3(void) { /* ... */ }`"),
                ("D", "`method4() { /* ... */ }`"),
                ("E", "`method5(void) { /* ... */ }`"),
            ],
            correct=["opt-b"],
            slide=("it3100-mat-003", 23, "Cú pháp khai báo phương thức trong Java"),
            java=True,
            code="""public class MethodDecl {
    void method2() { /* Hợp lệ trong Java */ }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Chỉ `void method2() { /* ... */ }` hợp lệ. Java yêu cầu đầy đủ kiểu trả về và cặp ngoặc đơn `()` (không viết `void` bên trong dấu ngoặc như C!).",
            rea="A thiếu `()`; C và E viết `(void)` (chỉ hợp lệ ở C/C++, lỗi cú pháp trong Java); D và E thiếu kiểu trả về.",
            tip="Trong Java: phương thức không tham số viết `()`, TUYỆT ĐỐI không viết `(void)` như C!",
        ),
        dict(
            orig="TN-15", page=31, ch="it3100-ch-03", tp="it3100-tp-access-modifiers-packages",
            qtype="true_false", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST] Đoạn mã Java sau có biên dịch thành công không?",
            opts=[("A", "Có — biên dịch thành công"), ("B", "Không — sinh lỗi biên dịch")],
            correct=["opt-b"],
            slide=("it3100-mat-003", 20, "Thứ tự câu lệnh package và import"),
            java=True,
            code="""import java.util.*;
package com.cnpm.hust;

public class Test {
    public static void main(String[] args) {
        System.out.println("Hello world");
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Không — sinh lỗi biên dịch vì câu lệnh `package` bắt buộc phải đặt ở dòng khai báo đầu tiên trong tệp mã nguồn (trước mọi lệnh `import`).",
            rea="Đáp án trực tiếp trên slide HUST tr. 31 xác nhận: 'Đoạn mã có lỗi biên dịch. Câu lệnh khai báo package phải để trên đầu tiên trong file mã nguồn.'",
            tip="Nhớ thứ tự cứng: `package` -> `import` -> `class`.",
        ),
        dict(
            orig="BT-2", page=36, ch="it3100-ch-06", tp="it3100-tp-inheritance-super",
            qtype="single_choice", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Bài 2] Đoạn mã Java sau (gọi cả `super();` và `this(10);` trong cùng một constructor) có lỗi gì không?",
            opts=[
                ("A", "Không có lỗi, in ra `10` khi gọi `new A()`"),
                ("B", "Lỗi biên dịch: không thể gọi đồng thời cả `super()` và `this(...)` trong cùng một constructor"),
                ("C", "Lỗi thời gian chạy `StackOverflowError`"),
                ("D", "Lỗi biên dịch vì lớp `A` không khai báo `extends`"),
            ],
            correct=["opt-b"],
            slide=("it3100-mat-006", 45, "Quy tắc super() và this() ở đầu constructor"),
            java=True,
            code="""public class A {
    public A() {
        super();
        this(10);
    }

    public A(int i) {
        System.out.println(i);
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch (`call to this must be first statement in constructor`): cả `super()` và `this(...)` đều bắt buộc là câu lệnh đầu tiên nên không thể cùng xuất hiện trong một constructor.",
            rea="Dù `A` ngầm kế thừa `Object` (nên `super()` riêng lẻ hợp lệ), việc viết `this(10)` ở dòng thứ 2 vi phạm quy tắc `this(...)` phải ở dòng đầu tiên.",
            tip="Một constructor chỉ được gọi tối đa 1 trong 2: `super(...)` HOẶC `this(...)` ở dòng đầu tiên!",
        ),
        dict(
            orig="BT-5", page=39, ch="it3100-ch-10", tp="it3100-tp-try-catch-finally-throws",
            qtype="single_choice", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Bài 5] Cho biết kết quả biên dịch và thực thi của đoạn mã xử lý ngoại lệ sau:",
            opts=[
                ("A", "In ra `Caught base class exception`"),
                ("B", "In ra `Caught derived class exception`"),
                ("C", "Lỗi biên dịch vì `catch (Derived d)` đứng sau lớp cha `catch (Base b)` không bao giờ đạt tới được"),
                ("D", "Ném ngoại lệ ra ngoài `main()` không bắt được"),
            ],
            correct=["opt-c"],
            slide=("it3100-mat-010", 30, "Thứ tự các khối catch"),
            java=True,
            code="""class Base extends Exception {}
class Derived extends Base {}

public class Main {
    public static void main(String args[]) {
        try {
            throw new Derived();
        } catch (Base b) {
            System.out.println("Caught base class exception");
        } catch (Derived d) {
            System.out.println("Caught derived class exception");
        }
    }
}""",
            caps=["java_code_analysis", "COMPILE_ERROR_CHECK"],
            sum="Lỗi biên dịch: `Derived` là lớp con của `Base` nên đã bị khối `catch (Base b)` ở trên bắt hết, khiến `catch (Derived d)` trở thành mã không thể vươn tới.",
            rea="Trình biên dịch Java báo lỗi `exception Derived has already been caught`. Muốn sửa phải đổi thứ tự đưa `catch (Derived d)` lên trước.",
            tip="Trong danh sách `catch`, lớp con LUÔN phải đứng trước lớp cha!",
        ),
    ]

    for it in ex16_choices:
        is_java = bool(it.get("java"))
        options = make_options(it["opts"])
        cset = set(it["correct"])
        opt_exps = {
            o["id"]: (f"Đúng: {it['sum']}" if o["id"] in cset else f"Sai: phương án '{o['text']}' không đúng trong Java.")
            for o in options
        }
        v_status = "PROVISIONAL" if is_java else "VERIFIED"
        basis = "LECTURER_SLIDE_PROOF"
        v_notes = (
            f"Slide Luyện tập tổng hợp HUST IT3100 ({it['orig']}, it3100-mat-016 tr. {it['page']}). "
            + ("Câu mã Java gắn PROVISIONAL chờ kiểm chứng biên dịch/chạy bằng javac 25.0.1." if is_java else f"Lý thuyết xác minh trực tiếp theo slide chính thức HUST ({it['slide'][0]} tr. {it['slide'][1]}).")
        )
        add_ex16(
            it["orig"],
            chapter_id=it["ch"], topic_id=it["tp"], question_type=it["qtype"],
            stem=it["stem"], options=options, correct_option_ids=it["correct"],
            verification_status=v_status, answer_basis=basis, verification_notes=v_notes,
            pdf_page=it["page"], hust_slide_ref=it.get("slide"),
            explanation_summary=it["sum"], correct_reasoning=it["rea"], key_takeaway=it["tip"],
            option_explanations=opt_exps,
            hints=[
                (1, "Gợi ý phân tích", f"Đối chiếu kiến thức chương {it['ch'][-2:]} về {it['tp'].replace('it3100-tp-', '').replace('-', ' ')}."),
                (2, "Chốt nhanh", it["tip"]),
            ],
            difficulty=it["diff"],
            code_blocks=[make_code_block(it["code"])] if it.get("code") else None,
            capabilities=it.get("caps"),
            needs_java_verification=is_java,
        )

    # --- B. Authentic Java-aware SHORT_ANSWER exercises from m016 (p.30, p.37, p.38) ---
    add_ex16(
        "TN-14",
        chapter_id="it3100-ch-03", topic_id="it3100-tp-access-modifiers-packages",
        question_type="short_answer",
        stem="[Slide Luyện tập HUST — Câu 14] Cho định nghĩa lớp `MyClass` trong gói `my.project` dưới đây. Nhập đúng TÊN THUỘC TÍNH duy nhất có thể truy cập trực tiếp từ một lớp bất kỳ bên ngoài gói `my.project`:",
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="LECTURER_SLIDE_PROOF",
        verification_notes="Slide Luyện tập HUST IT3100 (Câu 14, it3100-mat-016 tr. 30, đáp án slide: Biến j). Gắn PROVISIONAL chờ javac kiểm chứng truy cập khác gói.",
        pdf_page=30,
        hust_slide_ref=("it3100-mat-003", 28, "Chỉ định truy cập cho thành viên của lớp"),
        explanation_summary="Chỉ thuộc tính `j` (khai báo `public`) có thể truy cập trực tiếp từ bất kỳ lớp nào bên ngoài gói `my.project`.",
        correct_reasoning="Thuộc tính `i` có mức mặc định (`default` / package-private) nên chỉ truy cập được trong cùng gói `my.project`; `l` là `private` nên chỉ dùng trong `MyClass`; chỉ `j` là `public` truy cập được từ mọi gói.",
        key_takeaway="Ngoài package (không phải lớp con): chỉ truy cập được thành viên `public`.",
        hints=[
            (1, "Kiểm tra mức truy cập từng biến", "`i` không ghi modifier -> `default`; `j` -> `public`; `l` -> `private`."),
            (2, "Kết luận", "Nhập đúng tên định danh của biến `public` (1 chữ cái thường)."),
        ],
        difficulty="FOUNDATION",
        code_blocks=[make_code_block("""package my.project;

public class MyClass {
    int i;
    public int j;
    private int l;
}""", filename="MyClass.java")],
        capabilities=["java_code_analysis"],
        needs_java_verification=True,
        short_answer_config={
            "acceptedAnswers": ["j", "Biến j"],
            "normalizationPolicy": "JAVA_IDENTIFIER",
            "caseSensitive": True,
            "preserveInternalWhitespace": False,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": False,
            "inputMode": "java_code",
            "placeholder": "Nhập tên thuộc tính (ví dụ: j)",
            "gradingHintVi": "Phân biệt chữ hoa/thường theo đúng định danh Java.",
        },
    )

    add_ex16(
        "BT-3",
        chapter_id="it3100-ch-06", topic_id="it3100-tp-inheritance-super",
        extra_topic_ids=["it3100-tp-operators-casting-control"],
        question_type="short_answer",
        stem="[Slide Luyện tập HUST — Bài 3] Nhập chính xác kết quả được in ra màn hình khi thực thi chương trình Java sau:",
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Slide Luyện tập HUST IT3100 (Bài 3, it3100-mat-016 tr. 37). Bẫy `super(++i)` vs `this.i = i--` -> gắn PROVISIONAL chờ javac 25.0.1 xác minh thực thi.",
        pdf_page=37,
        hust_slide_ref=("it3100-mat-006", 48, "Truyền tham số qua super(...) và pass-by-value"),
        explanation_summary="Kết quả in ra là `27`: tham số `i` trong `N(int i)` tăng từ `26` lên `27` nhờ `++i` trước khi truyền vào `super(27)`; phép `i--` bên trong `M(int i)` chỉ giảm bản sao tham số của `M`, KHÔNG ảnh hưởng tới biến cục bộ `i` của `N`!",
        correct_reasoning="Bước 1: `new N(26)` gọi `N(i=26)`. Bước 2: `super(++i)` tăng `i` của `N` thành `27` rồi truyền giá trị `27` sang `M(int i)`. Bước 3: trong `M`, `this.i = i--` gán `this.i = 27` rồi giảm tham số cục bộ `i` của `M` thành `26`. Bước 4: quay lại `N`, `System.out.println(i)` in tham số `i` của `N` (vẫn là `27`)!",
        key_takeaway="Java truyền kiểu nguyên thủy theo giá trị (pass-by-value) và biến tham số `i` của `N` che khuất `this.i` (cả hai đều bằng `27` ở đây!).",
        hints=[
            (1, "Truy vết `super(++i)`", "Biến `i` của `N` ban đầu là `26`. Sau `++i`, `i` có giá trị bao nhiêu?"),
            (2, "Phạm vi biến `i` trong `M` và `N`", "Lệnh `i--` trong `M` có làm thay đổi tham số `i` của `N` không?"),
        ],
        difficulty="STANDARD",
        code_blocks=[make_code_block("""class M {
    int i;

    public M(int i) {
        this.i = i--;
    }
}

class N extends M {
    public N(int i) {
        super(++i);
        System.out.println(i);
    }
}

public class MainClass {
    public static void main(String[] args) {
        N n = new N(26);
    }
}""", filename="MainClass.java")],
        capabilities=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
        needs_java_verification=True,
        short_answer_config={
            "acceptedAnswers": ["27"],
            "normalizationPolicy": "JAVA_OUTPUT",
            "caseSensitive": True,
            "preserveInternalWhitespace": True,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": False,
            "inputMode": "java_output",
            "placeholder": "Nhập số nguyên được in ra...",
            "gradingHintVi": "Nhập đúng giá trị số nguyên in ra stdout.",
        },
    )

    add_ex16(
        "BT-4",
        chapter_id="it3100-ch-06", topic_id="it3100-tp-inheritance-super",
        extra_topic_ids=["it3100-tp-constructors-this"],
        question_type="short_answer",
        stem="[Slide Luyện tập HUST — Bài 4] Nhập chính xác kết quả (gồm 2 dòng) được in ra màn hình khi thực thi đoạn mã constructor chaining dưới đây:",
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="INDEPENDENT_SOLVE",
        verification_notes="Slide Luyện tập HUST IT3100 (Bài 4, it3100-mat-016 tr. 38). Constructor chaining `B(String)` -> ngầm `super()` -> `A()` -> `A(s,t)` -> `A(s)` -> gắn PROVISIONAL chờ javac 25.0.1 xác minh.",
        pdf_page=38,
        hust_slide_ref=("it3100-mat-006", 44, "Tự động gọi constructor mặc định của lớp cha và constructor chaining"),
        explanation_summary="Kết quả in ra 2 dòng:\n`12`\n`Test`",
        correct_reasoning="1) `new B(\"Test\")` vào `B(String s)`. 2) Vì `B(String s)` không gọi `super(...)` hay `this(...)`, trình biên dịch tự chèn `super();` ở dòng đầu -> gọi `A()`. 3) `A()` gọi `this(\"1\", \"2\")` -> `A(String s, String t)` gọi `this(\"1\" + \"2\")` = `this(\"12\")` -> `A(String s)` in dòng 1: `12`. 4) Quay về thân `B(String s)` in dòng 2: `Test`.",
        key_takeaway="Luôn kiểm tra lời gọi `super();` ngầm định ở đầu constructor lớp con trước khi chạy thân của chính nó!",
        hints=[
            (1, "Lời gọi ẩn ở đầu `B(String s)`", "Vì `B(String s)` không có `super(...)` hay `this(...)`, Java tự chèn lệnh gì lên dòng đầu tiên?"),
            (2, "Truy vết chuỗi `this(...)` trong `A`", "`A()` -> `A(\"1\", \"2\")` -> `A(\"12\")` in ra gì trước khi quay lại `B(\"Test\")`?"),
        ],
        difficulty="STANDARD",
        code_blocks=[make_code_block("""public class MyClass {
    public static void main(String[] args) {
        B b = new B("Test");
    }
}

class A {
    A() { this("1", "2"); }
    A(String s, String t) { this(s + t); }
    A(String s) { System.out.println(s); }
}

class B extends A {
    B(String s) { System.out.println(s); }
    B(String s, String t) { this(t + s + "3"); }
    B() { super("4"); }
}""", filename="MyClass.java")],
        capabilities=["java_code_analysis", "JAVA_OUTPUT_TRACE"],
        needs_java_verification=True,
        short_answer_config={
            "acceptedAnswers": ["12\nTest"],
            "normalizationPolicy": "JAVA_OUTPUT",
            "caseSensitive": True,
            "preserveInternalWhitespace": True,
            "trimLineEnds": True,
            "normalizeLineEndings": True,
            "multiline": True,
            "inputMode": "java_output",
            "placeholder": "Nhập đúng 2 dòng output (phân biệt hoa/thường)...",
            "gradingHintVi": "Kết quả gồm 2 dòng tách biệt theo đúng thứ tự `System.out.println`.",
        },
    )

    # --- C. Written Theory & Full Java Design/Code exercises from m016 (p.5-15 & p.40-58) ---
    ex16_theory_written = [
        dict(
            orig="LT-2", page=5, ch="it3100-ch-06", tp="it3100-tp-inheritance-super", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 2] Nếu lớp cha chỉ có constructor mặc định thì lớp con không cần viết `super()` tường minh. Tại sao nếu lớp cha chỉ có một constructor có tham số (và không có constructor không tham số) thì trong constructor của lớp con bắt buộc phải dùng `super(...)`?",
            slide=("it3100-mat-006", 45, "Gọi trực tiếp constructor của lớp cha"),
            sum="Khi khởi tạo đối tượng lớp con, phần dữ liệu lớp cha phải được khởi tạo trước qua câu lệnh `super(...)` ở đầu constructor con. Nếu lớp cha không có constructor không tham số, lời gọi `super()` ngầm định sẽ không tìm thấy constructor khớp và gây lỗi biên dịch, nên lập trình viên bắt buộc phải gọi `super(tham_số)` tường minh.",
            rea="Đáp án chính thức trên slide HUST tr. 5 giải thích rõ 2 trường hợp: có default constructor (Java tự chèn `super()`) vs chỉ có constructor có tham số (lập trình viên phải viết `super(...)` tường minh).",
            tip="Lớp cha mất default constructor => MỌI constructor lớp con phải gọi tường minh `super(...)` (hoặc `this(...)` dẫn tới một constructor có gọi `super(...)`).",
            model="""Trong quá trình khởi tạo đối tượng lớp con, phần trạng thái của lớp cha luôn phải được khởi tạo trước phần của lớp con, thông qua lời gọi `super(...)` ở câu lệnh đầu tiên trong constructor lớp con:
1. Khi lớp cha có constructor mặc định (không tham số): nếu lập trình viên không viết `super(...)`, trình biên dịch Java tự động chèn `super();` vào dòng đầu constructor lớp con.
2. Khi lớp cha chỉ khai báo constructor có tham số (không tự viết constructor không tham số): trình biên dịch không còn tự sinh constructor mặc định cho lớp cha nữa. Do đó lời gọi ngầm `super();` sẽ báo lỗi biên dịch, buộc lập trình viên phải gọi tường minh `super(danh_sách_tham_số);` ở dòng đầu constructor lớp con.""",
            rubric=[
                {"id": "rub-order", "criterion": "Nêu được nguyên lý khởi tạo phần dữ liệu lớp cha trước lớp con qua câu lệnh đầu tiên `super(...)`", "pointsWeight": 35, "required": True},
                {"id": "rub-auto", "criterion": "Giải thích đúng cơ chế Java tự động bổ sung `super();` khi lớp cha có constructor không tham số", "pointsWeight": 30, "required": True},
                {"id": "rub-explicit", "criterion": "Giải thích đúng lý do lỗi biên dịch khi lớp cha chỉ có constructor có tham số và yêu cầu gọi `super(args)` tường minh", "pointsWeight": 35, "required": True},
            ],
            verified=True,
        ),
        dict(
            orig="LT-3", page=6, ch="it3100-ch-06", tp="it3100-tp-aggregation-composition", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 3] Đặc tính tái sử dụng mã nguồn được thể hiện ở hai nguyên lý nào của OOP? Hãy phân tích sự khác nhau giữa hai nguyên lý đó (bản chất, quan hệ, từ khóa Java, ký hiệu UML) và nêu ví dụ minh họa.",
            slide=("it3100-mat-006", 25, "So sánh Kết tập và Kế thừa"),
            sum="Hai nguyên lý tái sử dụng mã nguồn là Kết tập (Aggregation/Composition — tái sử dụng qua đối tượng, quan hệ HAS-A / is-a-part-of) và Kế thừa (Inheritance — tái sử dụng qua lớp, quan hệ IS-A / is-a-kind-of).",
            rea="Slide HUST tr. 6 đối chiếu đầy đủ 6 tiêu chí: đối tượng vs lớp, is-a-part-of vs is-a-kind-of, không dùng từ khóa vs `extends`, hình thoi vs mũi tên tam giác rỗng trong UML, và ví dụ Ô tô–Bánh xe vs Ô tô–Phương tiện.",
            tip="Nhớ bảng so sánh 5 dòng: Kết tập (HAS-A, đối tượng, hình thoi) vs Kế thừa (IS-A, lớp, `extends`, tam giác rỗng).",
            model="""Hai nguyên lý tái sử dụng mã nguồn trong OOP là **Kết tập (Aggregation/Composition)** và **Kế thừa (Inheritance)**:
1. **Cách tái sử dụng**: Kết tập tái sử dụng thông qua đối tượng (lớp tổng thể chứa thuộc tính là đối tượng các lớp thành phần); Kế thừa tái sử dụng thông qua lớp (lớp con phát triển từ lớp cha).
2. **Quan hệ ngữ nghĩa**: Kết tập là quan hệ `HAS-A` ("là một phần" — VD: Bánh xe là một phần của Ô tô); Kế thừa là quan hệ `IS-A` ("là một loại" — VD: Ô tô là một loại Phương tiện).
3. **Cú pháp Java**: Kết tập không cần từ khóa đặc biệt (chỉ khai báo trường tham chiếu); Kế thừa dùng từ khóa `extends`.
4. **Ký hiệu UML**: Kết tập dùng đoạn thẳng có hình thoi (rỗng/đặc) gắn về phía lớp tổng thể kèm bội số; Kế thừa dùng mũi tên đầu tam giác rỗng hướng về phía lớp cha.""",
            rubric=[
                {"id": "rub-two", "criterion": "Nêu đúng 2 nguyên lý: Kết tập (Aggregation/Composition) và Kế thừa (Inheritance)", "pointsWeight": 25, "required": True},
                {"id": "rub-rel", "criterion": "Phân biệt đúng cơ chế (đối tượng vs lớp), quan hệ (HAS-A vs IS-A) và từ khóa Java (không từ khóa vs `extends`)", "pointsWeight": 35, "required": True},
                {"id": "rub-uml", "criterion": "Mô tả đúng ký hiệu UML (hình thoi vs mũi tên tam giác rỗng) và cho ví dụ minh họa đúng", "pointsWeight": 40, "required": True},
            ],
            verified=True,
        ),
        dict(
            orig="LT-5", page=8, ch="it3100-ch-06", tp="it3100-tp-inheritance-super", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 5] So sánh điểm khác biệt giữa `this()` và `super()` trong Java và viết ví dụ mã nguồn Java minh họa cho từng trường hợp.",
            slide=("it3100-mat-007", 20, "So sánh this() và super()"),
            sum="`this(...)` gọi constructor nạp chồng khác trong cùng một lớp, còn `super(...)` gọi constructor của lớp cha trực tiếp; cả hai đều phải đặt ở dòng đầu tiên của constructor và không thể dùng đồng thời.",
            rea="Slide HUST tr. 8 minh họa bằng cặp lớp `Ship` (dùng `this(name);`) và `Moto extends Vehicle` (dùng `super(name, count);` — lưu ý trong slide gốc có lỗi đánh máy `protect` -> phải viết chuẩn `protected`).",
            tip="`this(...)` = constructor cùng lớp; `super(...)` = constructor lớp cha trực tiếp.",
            model="""- `this(...)`: gọi đến một constructor khác trong CÙNG lớp (constructor chaining nội bộ để tránh lặp mã khởi tạo).
- `super(...)`: gọi đến một constructor của LỚP CHA trực tiếp (dùng trong constructor của lớp con để khởi tạo phần thuộc tính kế thừa).
- Điểm chung: cả hai đều bắt buộc nằm ở câu lệnh đầu tiên của constructor nên không thể đồng thời gọi cả `this(...)` và `super(...)` trong cùng một constructor.

```java
class Ship {
    private double x = 0.0, y = 0.0;
    public String name;
    public Ship(String name) { this.name = name; }
    public Ship(String name, double x, double y) {
        this(name); // gọi constructor 1 tham số của Ship
        this.x = x; this.y = y;
    }
}

class Vehicle {
    protected String name;
    protected int count;
    public Vehicle(String name, int count) { this.name = name; this.count = count; }
}

class Moto extends Vehicle {
    private String type;
    public Moto(String name, int count, String type) {
        super(name, count); // gọi constructor lớp cha Vehicle
        this.type = type;
    }
}
```""",
            rubric=[
                {"id": "rub-diff", "criterion": "Phân biệt đúng `this(...)` (gọi constructor cùng lớp) và `super(...)` (gọi constructor lớp cha)", "pointsWeight": 40, "required": True},
                {"id": "rub-rule", "criterion": "Nêu đúng quy tắc phải đứng ở dòng đầu tiên của constructor và không gọi đồng thời cả hai", "pointsWeight": 25, "required": True},
                {"id": "rub-code", "criterion": "Viết ví dụ Java đúng cú pháp cho cả `this(...)` và `super(...)`", "pointsWeight": 35, "required": True},
            ],
            verified=False,  # Contains Java code -> let verifier verify snippet too
            java=True,
        ),
        dict(
            orig="LT-7", page=10, ch="it3100-ch-07", tp="it3100-tp-method-overriding-final", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 7] So sánh Chồng phương thức (Method Overloading) và Ghi đè phương thức (Method Overriding) trong Java theo phạm vi, chữ ký, kiểu trả về, thời điểm liên kết và các ràng buộc đặc biệt.",
            slide=("it3100-mat-007", 14, "So sánh Overloading và Overriding"),
            sum="Overloading xảy ra trong cùng lớp (cùng tên, khác danh sách tham số, liên kết tĩnh lúc biên dịch); Overriding xảy ra giữa lớp cha và lớp con (giống chữ ký, phạm vi truy cập không hẹp hơn, liên kết động lúc chạy, không áp dụng cho `static`/`private`/`final`).",
            rea="Đây là bảng so sánh xuất hiện rất thường xuyên trong cả câu trắc nghiệm và tự luận IT3100.",
            tip="Overloading = cùng lớp + khác tham số + compile-time; Overriding = cha/con + giống chữ ký + runtime.",
            model="""1. **Phạm vi**: Overloading trong cùng một lớp (hoặc kế thừa bổ sung tham số khác); Overriding giữa lớp cha và lớp con.
2. **Chữ ký (Signature)**: Overloading trùng tên nhưng BẮT BUỘC khác danh sách tham số (số lượng, kiểu hoặc thứ tự kiểu); Overriding giống hệt tên và danh sách tham số.
3. **Kiểu trả về**: Overloading có thể khác kiểu trả về (nhưng chỉ khác kiểu trả về mà giống tham số thì không hợp lệ); Overriding phải cùng kiểu trả về (hoặc kiểu con — covariant return type).
4. **Phạm vi truy cập & Ngoại lệ**: Overriding không được thu hẹp access modifier và không ném thêm Checked Exception mới rộng hơn lớp cha; không thể ghi đè phương thức `static`, `private`, `final`.
5. **Liên kết**: Overloading là liên kết tĩnh (compile-time); Overriding là liên kết động (runtime).""",
            rubric=[
                {"id": "rub-scope", "criterion": "Phân biệt đúng phạm vi (cùng lớp vs cha–con) và chữ ký tham số (khác tham số vs giống hệt)", "pointsWeight": 35, "required": True},
                {"id": "rub-return", "criterion": "Nêu đúng quy tắc kiểu trả về và phạm vi truy cập/ngoại lệ của Overriding", "pointsWeight": 35, "required": True},
                {"id": "rub-bind", "criterion": "Nêu đúng không override được `static`/`private`/`final` và phân biệt compile-time vs runtime binding", "pointsWeight": 30, "required": True},
            ],
            verified=True,
        ),
        dict(
            orig="LT-9", page=12, ch="it3100-ch-08", tp="it3100-tp-upcasting-downcasting", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 9] So sánh Upcasting và Downcasting trong Java (chiều chuyển kiểu, cú pháp ép kiểu, rủi ro lỗi biên dịch/runtime) và nêu cách kiểm tra an toàn trước khi Downcasting.",
            slide=("it3100-mat-008", 6, "Upcasting, Downcasting và toán tử instanceof"),
            sum="Upcasting (con -> cha) thực hiện tự động và luôn an toàn; Downcasting (cha -> con) yêu cầu ép kiểu tường minh, có nguy cơ ném `ClassCastException` lúc chạy nên cần kiểm tra bằng toán tử `instanceof` trước khi ép.",
            rea="Slide HUST tr. 12 trình bày rõ bảng đối chiếu giữa Upcasting (dùng như kiểu tổng quát) và Downcasting (truy cập hành vi đặc thù của lớp con, bắt buộc kiểm tra `instanceof`).",
            tip="Luôn bảo vệ Downcasting bằng `if (obj instanceof SubClass) { SubClass s = (SubClass) obj; }`.",
            model="""- **Upcasting** (lớp con -> lớp cha, VD `Animal a = new Dog();`):
  - Tự động chuyển kiểu (không cần ép kiểu tường minh).
  - Luôn an toàn lúc chạy; giúp xử lý đa hình tổng quát qua kiểu lớp cha.
  - Chỉ gọi được các phương thức đã khai báo ở lớp cha.
- **Downcasting** (tham chiếu lớp cha -> lớp con, VD `Dog d = (Dog) a;`):
  - Bắt buộc ép kiểu tường minh; dùng khi cần truy cập thành viên riêng của lớp con.
  - Nếu đối tượng thực tế trên Heap không phải kiểu lớp con (hoặc con của nó), chương trình ném lỗi lúc chạy `ClassCastException`.
- **Kiểm tra an toàn**: luôn kiểm tra `if (a instanceof Dog)` trước khi ép kiểu xuống `(Dog) a`.""",
            rubric=[
                {"id": "rub-up", "criterion": "Nêu đúng Upcasting: chiều con -> cha, chuyển tự động, mục đích đa hình", "pointsWeight": 35, "required": True},
                {"id": "rub-down", "criterion": "Nêu đúng Downcasting: chiều cha -> con, phải ép kiểu tường minh, rủi ro `ClassCastException` lúc chạy", "pointsWeight": 35, "required": True},
                {"id": "rub-inst", "criterion": "Nêu đúng cách dùng toán tử `instanceof` để kiểm tra an toàn trước khi Downcasting", "pointsWeight": 30, "required": True},
            ],
            verified=True,
        ),
        dict(
            orig="LT-10", page=13, ch="it3100-ch-07", tp="it3100-tp-abstract-class-interface", diff="STANDARD",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 10] Trình bày điểm giống nhau và khác nhau giữa Lớp trừu tượng (`abstract class`) và Giao diện (`interface`) trong Java.",
            slide=("it3100-mat-007", 54, "So sánh Lớp trừu tượng và Giao diện"),
            sum="Cả hai đều có thể chứa phương thức trừu tượng và không thể `new` trực tiếp. Khác biệt chính: `abstract class` dùng đơn kế thừa (`extends`), có thể có constructor, instance fields và mọi access modifier (cùng bản chất); `interface` hỗ trợ đa thực thi (`implements`), chỉ có hằng `public static final`, không có constructor (cùng hành vi, có thể khác bản chất).",
            rea="Slide HUST tr. 13–14 (và Ch.7 tr. 54–57) tổng hợp đầy đủ các tiêu chí so sánh kèm mở rộng `default`/`static` method từ Java 8.",
            tip="Cùng bản chất & chia sẻ trạng thái/code -> `abstract class`; Khác bản chất nhưng chung hợp đồng hành vi -> `interface`.",
            model="""**Giống nhau**: Đều hỗ trợ trừu tượng hóa, có thể khai báo phương thức trừu tượng (chưa có cài đặt) và không thể tạo thể hiện trực tiếp bằng `new`.

**Khác nhau**:
1. **Bản chất thiết kế**: `abstract class` là khuôn mẫu cho các lớp CÙNG bản chất (IS-A); `interface` là hợp đồng hành vi cho các lớp có thể KHÁC bản chất.
2. **Kế thừa**: Một lớp chỉ `extends` tối đa 1 `abstract class` (đơn kế thừa), nhưng có thể `implements` nhiều `interface` (đa kế thừa hành vi).
3. **Thuộc tính & Constructor**: `abstract class` có constructor và thuộc tính thường (`private`/`protected`/`public`, `final` hoặc non-final); `interface` KHÔNG có constructor và mọi thuộc tính mặc định là hằng `public static final`.
4. **Phương thức**: `abstract class` có cả phương thức cụ thể và trừu tượng với mọi mức truy cập; `interface` mặc định phương thức là `public abstract` (từ Java 8 bổ sung `default` và `static` method).""",
            rubric=[
                {"id": "rub-same", "criterion": "Nêu đúng điểm giống: đều không khởi tạo trực tiếp được và đều chứa phương thức trừu tượng", "pointsWeight": 20, "required": True},
                {"id": "rub-inh", "criterion": "Phân biệt đúng đơn kế thừa (`extends`) vs đa thực thi (`implements`) và ý nghĩa thiết kế (cùng bản chất vs khác bản chất)", "pointsWeight": 30, "required": True},
                {"id": "rub-member", "criterion": "Phân biệt đúng thuộc tính (thường vs `public static final`), constructor (có vs không) và access modifier phương thức", "pointsWeight": 50, "required": True},
            ],
            verified=True,
        ),
        dict(
            orig="LT-11", page=15, ch="it3100-ch-08", tp="it3100-tp-upcasting-downcasting", diff="FOUNDATION",
            stem="[Slide Luyện tập HUST — Câu hỏi lý thuyết 11] Nêu điều kiện cần và đủ để câu lệnh `A obj = new B();` biên dịch và thực thi hợp lệ trong Java.",
            slide=("it3100-mat-008", 8, "Điều kiện Upcasting A obj = new B()"),
            sum="Ba điều kiện: (1) `B` là lớp con kế thừa `A` (`B extends A`) hoặc `B` cài đặt giao diện `A` (`B implements A`); (2) `B` là lớp cụ thể (không phải `abstract` hay `interface`); (3) `B` có phương thức khởi tạo không tham số (mặc định hoặc tự khai báo) truy cập được tại vị trí gọi.",
            rea="Slide HUST tr. 15 nhấn mạnh hai ý cốt lõi: `B` là lớp con của `A` (mở rộng thêm `B implements A` nếu `A` là interface) và `B` có constructor mặc định (cùng điều kiện `B` không phải abstract).",
            tip="Kiểm tra đủ 3 điều kiện cho `A obj = new B();`: `B` là kiểu con của `A`, `B` không abstract, và `B()` truy cập được!",
            model="""Để câu lệnh `A obj = new B();` hợp lệ trong Java cần thỏa mãn đồng thời:
1. **Quan hệ kiểu con (IS-A)**: `B` là lớp con kế thừa `A` (`B extends A`, trực tiếp hoặc gián tiếp) HOẶC `B` cài đặt giao diện `A` (`B implements A`).
2. **Lớp cụ thể**: `B` phải là lớp cụ thể (không phải `abstract class` hay `interface`) để có thể dùng toán tử `new`.
3. **Constructor không tham số hợp lệ**: `B` phải có constructor không tham số (do trình biên dịch tự sinh hoặc lập trình viên định nghĩa) và constructor đó có phạm vi truy cập hợp lệ tại nơi gọi `new B()`.""",
            rubric=[
                {"id": "rub-isa", "criterion": "Nêu được `B` kế thừa `A` (`extends`) hoặc cài đặt giao diện `A` (`implements`)", "pointsWeight": 40, "required": True},
                {"id": "rub-ctor", "criterion": "Nêu được `B` có phương thức khởi tạo không tham số (mặc định) truy cập được", "pointsWeight": 35, "required": True},
                {"id": "rub-concrete", "criterion": "Nêu được `B` phải là lớp cụ thể (không phải lớp trừu tượng / giao diện)", "pointsWeight": 25, "required": True},
            ],
            verified=True,
        ),
    ]

    for it in ex16_theory_written:
        is_java = bool(it.get("java"))
        add_ex16(
            it["orig"],
            chapter_id=it["ch"], topic_id=it["tp"], question_type="written_code",
            stem=it["stem"], options=[], correct_option_ids=[],
            verification_status="VERIFIED" if it["verified"] else "PROVISIONAL",
            answer_basis="LECTURER_SLIDE_PROOF",
            verification_notes=(
                f"Slide Luyện tập tổng hợp HUST IT3100 ({it['orig']}, it3100-mat-016 tr. {it['page']}) có lời giải trực tiếp của giảng viên HUST."
                + (" Chờ javac 25.0.1 kiểm chứng mã ví dụ." if is_java else "")
            ),
            pdf_page=it["page"], hust_slide_ref=it["slide"],
            explanation_summary=it["sum"], correct_reasoning=it["rea"], key_takeaway=it["tip"],
            hints=[
                (1, "Cấu trúc trả lời", "Trình bày theo từng tiêu chí rõ ràng (định nghĩa, quy tắc Java, ví dụ/ngoại lệ)."),
                (2, "Ý cốt lõi", it["tip"]),
            ],
            difficulty=it["diff"],
            capabilities=["OOP_DESIGN"] + (["java_code_analysis"] if is_java else []),
            needs_java_verification=is_java,
            written_config={
                "responseFormat": "mixed" if is_java else "explanation",
                "modelSolution": it["model"],
                "rubric": it["rubric"],
                "suggestedMinutes": 8,
                "placeholder": "Trình bày lời giải theo các ý chính và đối chiếu với rubric tự chấm...",
            },
        )

    # --- D. Full HUST OOP Design & Java Coding Exercises from m016 (Bài 6, Bài 7, Bài 8) ---
    add_ex16(
        "BT-6",
        chapter_id="it3100-ch-12", topic_id="it3100-tp-ooad-class-diagram",
        extra_topic_ids=["it3100-tp-abstract-class-interface", "it3100-tp-dynamic-binding-polymorphism"],
        question_type="written_code",
        stem=(
            "[Bài tập Thiết kế & Cài đặt Java IT3100 — Slide HUST Bài 6: Trò chơi gieo 4 quân súc sắc]\n"
            "Xây dựng trò chơi trên 1 máy tính với các yêu cầu:\n"
            "- Luôn có đúng `4` người chơi (`MAX_PLAYER = 4`). Nếu số người chơi thật `< 4`, máy tự bổ sung người chơi ảo (`AVirtualPlayer` với 4 lớp con `VirtualPlayer1..4` có biểu lộ thất bại riêng `bieuLoThatBai()`).\n"
            "- Có `4` quân súc sắc (`interface ISucSac { int gieo(); }`): quân `k` (`k=1..4`) có xác suất ra mặt `k` là `20%`, 5 mặt còn lại mỗi mặt `16%`.\n"
            "- Lớp `TrongTai` quản lý danh sách người chơi, danh sách súc sắc, điều khiển lượt chơi (`nextPlayer()`): mỗi lượt bốc ngẫu nhiên 1 súc sắc gieo, cộng điểm; nếu đúng `21` -> thắng & kết thúc (các người chơi ảo thua gọi `bieuLoThatBai()`); nếu `> 21` -> điểm về `0`.\n\n"
            "Yêu cầu: Viết mã Java hoàn chỉnh cho giao diện `ISucSac` (và cài đặt súc sắc thiên vị), lớp `Player`, lớp trừu tượng `AVirtualPlayer` (+ lớp con) và phương thức `nextPlayer()` của `TrongTai`."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="LECTURER_SLIDE_PROOF",
        verification_notes="Bài tập lớn chuẩn thiết kế lớp từ Slide Luyện tập HUST IT3100 (Bài 6, it3100-mat-016 tr. 40–48). Chế độ SELF_CHECK; mã mẫu Java (đã sửa lỗi tên hằng `Game.MAX` -> `Game.MAX_PLAYER` từ slide) chờ kiểm chứng javac 25.0.1.",
        pdf_page=40,
        hust_slide_ref=("it3100-mat-012", 61, "Chuyển đổi bài toán thực tế sang biểu đồ lớp và Java"),
        explanation_summary="Thiết kế chuẩn dùng `interface ISucSac` (đa hình cho 4 quân súc sắc thiên vị), `Player` + `abstract class AVirtualPlayer extends Player` (cho phép `TrongTai` quản lý chung trong `List<Player>` và gọi đa hình `bieuLoThatBai()` khi thua).",
        correct_reasoning="Chú ý trên slide gốc tr. 43 & 47 có lỗi đánh máy nhỏ (`Game.MAX` thay vì `Game.MAX_PLAYER` và `setCurrentPoint` thay vì `setPoint`); bản mã mẫu chuẩn hóa tên nhất quán để biên dịch sạch.",
        key_takeaway="Kết hợp `interface` (`ISucSac`) + `abstract class` (`AVirtualPlayer extends Player`) giúp `TrongTai` không phụ thuộc vào lớp cụ thể.",
        hints=[
            (1, "Cài đặt xác suất 20% / 16%", "Sinh `double r = Math.random();`: nếu `r < 0.20` trả về mặt thiên vị `biasFace`, ngược lại chia đều `0.80` thành 5 khoảng `0.16` cho 5 mặt còn lại."),
            (2, "Luật tính điểm `nextPlayer()`", "`int diemMoi = diemGieo + p.getCurrentPoint(); p.setCurrentPoint(diemMoi <= 21 ? diemMoi : 0);` và nếu `== 21` thì đặt `isGameOver = true`."),
        ],
        difficulty="ADVANCED",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """import java.util.*;

interface ISucSac {
    int gieo();
}
// Cài đặt SucSacThienVi, Player, AVirtualPlayer, VirtualPlayer1 và TrongTai""",
            "modelSolution": """import java.util.ArrayList;
import java.util.List;
import java.util.Random;

interface ISucSac {
    int gieo();
}

class BiasedDice implements ISucSac {
    private final int favoredFace; // 1..4
    private final Random random = new Random();

    public BiasedDice(int favoredFace) {
        this.favoredFace = favoredFace;
    }

    @Override
    public int gieo() {
        double p = random.nextDouble();
        if (p < 0.20) {
            return favoredFace;
        }
        int offset = (int) ((p - 0.20) / 0.16);
        if (offset > 4) offset = 4;
        int[] others = new int[5];
        int idx = 0;
        for (int face = 1; face <= 6; face++) {
            if (face != favoredFace) {
                others[idx++] = face;
            }
        }
        return others[offset];
    }
}

class Player {
    private int currentPoint;
    protected String name;

    public Player(String name) {
        this.name = name;
        this.currentPoint = 0;
    }

    public int getCurrentPoint() { return currentPoint; }
    public String getName() { return name; }
    public void setCurrentPoint(int point) { this.currentPoint = point; }
}

abstract class AVirtualPlayer extends Player {
    public AVirtualPlayer(String name) {
        super(name);
    }

    public abstract void bieuLoThatBai();
}

class VirtualPlayer1 extends AVirtualPlayer {
    public VirtualPlayer1() { super("VirtualPlayer1"); }
    @Override public void bieuLoThatBai() { System.out.println(name + ": Hic, thua roi 1!"); }
}

class TrongTai {
    public static final int MAX_PLAYER = 4;
    public static final int MAX_SUCSAC = 4;
    private final List<Player> lstPlayer = new ArrayList<>();
    private final List<ISucSac> lstSucSac = new ArrayList<>();
    private final Random random = new Random();
    private int turn = 0;
    private boolean isGameOver = false;
    private Player winner = null;

    public TrongTai(List<String> realNames) {
        for (int face = 1; face <= MAX_SUCSAC; face++) {
            lstSucSac.add(new BiasedDice(face));
        }
        for (String n : realNames) {
            if (lstPlayer.size() < MAX_PLAYER) {
                lstPlayer.add(new Player(n));
            }
        }
        int virtualIdx = 1;
        while (lstPlayer.size() < MAX_PLAYER) {
            final int id = virtualIdx++;
            lstPlayer.add(new AVirtualPlayer("VirtualPlayer" + id) {
                @Override
                public void bieuLoThatBai() {
                    System.out.println(name + ": Hic, thua roi " + id + "!");
                }
            });
        }
    }

    public void nextPlayer() {
        if (turn >= MAX_PLAYER) turn = 0;
        Player p = lstPlayer.get(turn);
        int diemGieo = lstSucSac.get(random.nextInt(MAX_SUCSAC)).gieo();
        int diemMoi = p.getCurrentPoint() + diemGieo;
        p.setCurrentPoint(diemMoi <= 21 ? diemMoi : 0);
        if (p.getCurrentPoint() == 21) {
            isGameOver = true;
            winner = p;
            return;
        }
        turn++;
    }

    public void gameOver() {
        System.out.println("Winner: " + (winner != null ? winner.getName() : "None"));
        for (Player p : lstPlayer) {
            if (p != winner && p instanceof AVirtualPlayer) {
                ((AVirtualPlayer) p).bieuLoThatBai();
            }
        }
    }
}""",
            "modelCodeBlock": make_code_block("""import java.util.*;

interface ISucSac { int gieo(); }

class BiasedDice implements ISucSac {
    private final int favoredFace;
    private final Random random = new Random();
    public BiasedDice(int favoredFace) { this.favoredFace = favoredFace; }
    @Override
    public int gieo() {
        double p = random.nextDouble();
        if (p < 0.20) return favoredFace;
        int offset = Math.min(4, (int) ((p - 0.20) / 0.16));
        int idx = 0;
        for (int f = 1; f <= 6; f++) {
            if (f != favoredFace && idx++ == offset) return f;
        }
        return favoredFace;
    }
}

class Player {
    private int currentPoint;
    protected String name;
    public Player(String name) { this.name = name; }
    public int getCurrentPoint() { return currentPoint; }
    public String getName() { return name; }
    public void setCurrentPoint(int point) { this.currentPoint = point; }
}

abstract class AVirtualPlayer extends Player {
    public AVirtualPlayer(String name) { super(name); }
    public abstract void bieuLoThatBai();
}""", filename="DiceGame.java"),
            "rubric": [
                {"id": "rub-dice", "criterion": "Định nghĩa `interface ISucSac` và cài đặt đúng phân phối xác suất `20%` cho mặt thiên vị, `16%` cho 5 mặt còn lại", "pointsWeight": 25, "required": True},
                {"id": "rub-player", "criterion": "Thiết kế `Player` và `abstract class AVirtualPlayer extends Player` với phương thức trừu tượng `bieuLoThatBai()`", "pointsWeight": 25, "required": True},
                {"id": "rub-fill4", "criterion": "`TrongTai` tự bổ sung đủ `4` người chơi khi số người chơi thật `< 4`", "pointsWeight": 20, "required": True},
                {"id": "rub-score", "criterion": "`nextPlayer()` bốc ngẫu nhiên súc sắc, áp dụng đúng luật `== 21` thắng / `> 21` về `0`, và gọi `bieuLoThatBai()` cho người chơi ảo thua cuộc", "pointsWeight": 30, "required": True},
            ],
            "commonErrors": [
                "Quên đặt điểm về `0` khi tổng điểm vượt `21`.",
                "Gọi `bieuLoThatBai()` cho cả người chơi ảo thắng cuộc thay vì chỉ những người chơi ảo thua.",
            ],
            "suggestedMinutes": 25,
            "placeholder": "Viết mã thiết kế lớp Java cho trò chơi 4 quân súc sắc...",
        },
    )

    add_ex16(
        "BT-7",
        chapter_id="it3100-ch-12", topic_id="it3100-tp-ooad-class-diagram",
        extra_topic_ids=["it3100-tp-abstract-class-interface", "it3100-tp-collections-framework"],
        question_type="written_code",
        stem=(
            "[Bài tập Thiết kế & Cài đặt Java IT3100 — Slide HUST Bài 7: Máy làm bánh Pizza tự động]\n"
            "Xây dựng hệ thống máy làm bánh Pizza tự động:\n"
            "- `Pizza` có 3 thuộc tính: `dough` (bột), `sauce` (nước sốt), `flavour` (hương vị).\n"
            "- Có 5 loại bánh (`Hawai`, `NewYork`, `Berlin`, `London`, `Hanoi`), mỗi loại ứng với một thùng chế biến (`abstract class PizzaBuilder`) cung cấp các bước `createNewPizzaProduct()`, `buildDough(String)`, `buildFlavour(String)`, `buildSauce(String)` và `getPizza()` (trả bánh và đặt lại `pizza = null`).\n"
            "- Máy `Machine` lắp tối đa `4` thùng chế biến (`MAX_BUILDER = 4`), cho phép gắn/tháo thùng (`attachBuilder`, `removeBuilder`), nhận hàng đợi yêu cầu liên tiếp (`Queue<Request>`) và xử lý bằng `processRequest()`.\n\n"
            "Yêu cầu: Viết mã Java cho `Pizza`, `Request`, `abstract class PizzaBuilder` (kèm 1 lớp con mẫu như `HanoiPizzaBuilder`) và lớp `Machine`."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="LECTURER_SLIDE_PROOF",
        verification_notes="Bài tập thiết kế mẫu Builder từ Slide Luyện tập HUST IT3100 (Bài 7, it3100-mat-016 tr. 49–54). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng javac 25.0.1.",
        pdf_page=49,
        hust_slide_ref=("it3100-mat-012", 61, "Thiết kế hệ thống OOP theo mẫu Builder"),
        explanation_summary="Áp dụng mẫu Builder: `Pizza` là sản phẩm, `abstract class PizzaBuilder` định nghĩa quy trình 3 bước tạo bột/hương vị/sốt, còn `Machine` đóng vai trò Director quản lý tối đa 4 builder và hàng đợi `Queue<Request>`.",
        correct_reasoning="Khi `getPizza()` trả về bánh hoàn chỉnh và đặt lại `pizza = null`, thùng chế biến sẵn sàng nhận yêu cầu kế tiếp mà không tạo thêm lớp sản phẩm dư thừa cho từng thành phố.",
        key_takeaway="Tách quy trình chế biến (`PizzaBuilder`) khỏi máy điều phối (`Machine`) giúp gắn/tháo tối đa 4 khay chế biến linh hoạt.",
        hints=[
            (1, "Trạng thái trong `PizzaBuilder`", "Nhớ đặt lại `this.pizza = null;` bên trong `getPizza()` trước khi trả về kết quả."),
            (2, "Hàng đợi yêu cầu", "Dùng `Queue<Request>` (`LinkedList<>`) trong `Machine` để xử lý các đơn đặt bánh liên tiếp theo FIFO."),
        ],
        difficulty="ADVANCED",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """import java.util.*;

class Pizza {
    private String dough, sauce, flavour;
    // Hoàn thiện Pizza, Request, PizzaBuilder, HanoiPizzaBuilder và Machine
}""",
            "modelSolution": """import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;
import java.util.Queue;

class Pizza {
    private String dough;
    private String sauce;
    private String flavour;

    public void setDough(String dough) { this.dough = dough; }
    public void setSauce(String sauce) { this.sauce = sauce; }
    public void setFlavour(String flavour) { this.flavour = flavour; }

    @Override
    public String toString() {
        return "Pizza{dough='" + dough + "', flavour='" + flavour + "', sauce='" + sauce + "'}";
    }
}

class Request {
    private final String pizzaType;
    private final String dough;
    private final String flavour;
    private final String sauce;

    public Request(String pizzaType, String dough, String flavour, String sauce) {
        this.pizzaType = pizzaType;
        this.dough = dough;
        this.flavour = flavour;
        this.sauce = sauce;
    }

    public String getPizzaType() { return pizzaType; }
    public String getDough() { return dough; }
    public String getFlavour() { return flavour; }
    public String getSauce() { return sauce; }
}

abstract class PizzaBuilder {
    protected Pizza pizza;
    protected String pizzaType;

    public String getPizzaType() { return pizzaType; }

    public void createNewPizzaProduct() {
        this.pizza = new Pizza();
    }

    public abstract void buildDough(String dough);
    public abstract void buildFlavour(String flavour);
    public abstract void buildSauce(String sauce);

    public Pizza getPizza() {
        Pizza ready = this.pizza;
        this.pizza = null;
        return ready;
    }
}

class HanoiPizzaBuilder extends PizzaBuilder {
    public HanoiPizzaBuilder() {
        this.pizzaType = "Hanoi";
    }

    @Override public void buildDough(String dough) { pizza.setDough("Hanoi-" + dough); }
    @Override public void buildFlavour(String flavour) { pizza.setFlavour("Hanoi-" + flavour); }
    @Override public void buildSauce(String sauce) { pizza.setSauce("Hanoi-" + sauce); }
}

class Machine {
    public static final int MAX_BUILDER = 4;
    private final PizzaBuilder[] slots = new PizzaBuilder[MAX_BUILDER];
    private final Queue<Request> requestQueue = new LinkedList<>();
    private final List<Pizza> outputTray = new ArrayList<>();

    public boolean attachBuilder(PizzaBuilder builder, int slot) {
        if (slot < 0 || slot >= MAX_BUILDER) return false;
        slots[slot] = builder;
        return true;
    }

    public void removeBuilder(int slot) {
        if (slot >= 0 && slot < MAX_BUILDER) slots[slot] = null;
    }

    public void addRequest(String type, String dough, String flavour, String sauce) {
        requestQueue.offer(new Request(type, dough, flavour, sauce));
    }

    public void processRequest() {
        while (!requestQueue.isEmpty()) {
            Request req = requestQueue.poll();
            PizzaBuilder matched = findBuilder(req.getPizzaType());
            if (matched != null) {
                matched.createNewPizzaProduct();
                matched.buildDough(req.getDough());
                matched.buildFlavour(req.getFlavour());
                matched.buildSauce(req.getSauce());
                outputTray.add(matched.getPizza());
            }
        }
    }

    private PizzaBuilder findBuilder(String type) {
        for (PizzaBuilder b : slots) {
            if (b != null && b.getPizzaType().equals(type)) return b;
        }
        return null;
    }

    public Pizza takePizza() {
        return outputTray.isEmpty() ? null : outputTray.remove(0);
    }
}""",
            "modelCodeBlock": make_code_block("""import java.util.*;

class Pizza {
    private String dough, sauce, flavour;
    public void setDough(String d) { this.dough = d; }
    public void setSauce(String s) { this.sauce = s; }
    public void setFlavour(String f) { this.flavour = f; }
}

abstract class PizzaBuilder {
    protected Pizza pizza;
    protected String pizzaType;
    public String getPizzaType() { return pizzaType; }
    public void createNewPizzaProduct() { this.pizza = new Pizza(); }
    public abstract void buildDough(String dough);
    public abstract void buildFlavour(String flavour);
    public abstract void buildSauce(String sauce);
    public Pizza getPizza() {
        Pizza ready = this.pizza;
        this.pizza = null;
        return ready;
    }
}""", filename="PizzaMachine.java"),
            "rubric": [
                {"id": "rub-pizza", "criterion": "Đóng gói đúng lớp `Pizza` (`dough`, `sauce`, `flavour`) và lớp `Request`", "pointsWeight": 20, "required": True},
                {"id": "rub-builder", "criterion": "Thiết kế `abstract class PizzaBuilder` có `createNewPizzaProduct()`, 3 bước build và `getPizza()` reset `pizza = null`", "pointsWeight": 30, "required": True},
                {"id": "rub-slots", "criterion": "`Machine` giới hạn tối đa `MAX_BUILDER = 4` khay và cho phép `attachBuilder` / `removeBuilder`", "pointsWeight": 25, "required": True},
                {"id": "rub-queue", "criterion": "`Machine` dùng hàng đợi (`Queue<Request>`) nhận nhiều yêu cầu liên tiếp và gọi đúng 3 bước chế biến theo đúng loại bánh", "pointsWeight": 25, "required": True},
            ],
            "commonErrors": [
                "Quên đặt lại `pizza = null` trong `getPizza()`.",
                "Không kiểm tra giới hạn 4 khay hoặc không tìm thấy builder tương ứng với loại bánh đặt.",
            ],
            "suggestedMinutes": 25,
            "placeholder": "Viết thiết kế lớp và mã Java cho hệ thống máy làm bánh Pizza...",
        },
    )

    add_ex16(
        "BT-8",
        chapter_id="it3100-ch-12", topic_id="it3100-tp-ooad-class-diagram",
        extra_topic_ids=["it3100-tp-abstract-class-interface", "it3100-tp-dynamic-binding-polymorphism"],
        question_type="written_code",
        stem=(
            "[Bài tập Thiết kế & Cài đặt Java IT3100 — Slide HUST Bài 8: Hệ thống Điều hòa nhiệt độ tòa nhà 10 tầng]\n"
            "Một tòa nhà có 1 hệ thống điều hòa tổng (`BuildingAirCondition`) và 10 điều hòa phòng đặc biệt (`RoomAirCondition`).\n"
            "- Cả hai đều có các chức năng chung (`abstract class AAirCondition`): bật/tắt (`onStatus`), tăng/giảm nhiệt độ (`18..30°C`), tốc độ quạt (`0..3000`), chế độ tuyết (`snowStatus`), và dự toán tiền điện (`calculateTotalMoney()`).\n"
            "- `RoomAirCondition` có thêm trạng thái khóa (`lock`) và cửa chắn thông gió (`windowStatus`): khi bị khóa mọi thao tác bị từ chối và cửa chắn mở (`windowStatus = true`); khi mở khóa thì cửa chắn tự đóng (`windowStatus = false`).\n"
            "- Công thức dự toán tiền điện (nghìn VNĐ): điều hòa tổng `= Σ (30 - T) * Δt * 1000`; điều hòa riêng `= Σ (30 - T) * Δt * 20` (với `Δt` là số giờ duy trì nhiệt độ `T`).\n\n"
            "Yêu cầu: Viết mã Java cho `AAirCondition`, `BuildingAirCondition`, `RoomAirCondition` và phương thức dự toán tổng tiền điện của toàn bộ tòa nhà trong `AirConditionSystem`."
        ),
        options=[], correct_option_ids=[],
        verification_status="PROVISIONAL", answer_basis="LECTURER_SLIDE_PROOF",
        verification_notes="Bài tập lớn thiết kế OOP từ Slide Luyện tập HUST IT3100 (Bài 8, it3100-mat-016 tr. 55–58). Chế độ SELF_CHECK; mã mẫu Java chờ kiểm chứng javac 25.0.1.",
        pdf_page=55,
        hust_slide_ref=("it3100-mat-012", 65, "Tổng quát hóa và thực thi đa hình trong biểu đồ lớp"),
        explanation_summary="Tách trạng thái & hành vi chung vào `abstract class AAirCondition` (với đơn giá trừu tượng hoặc `calculateTotalMoney()` trừu tượng); `BuildingAirCondition` dùng hệ số `1000`, `RoomAirCondition` dùng hệ số `20` kèm kiểm tra `lock` và đồng bộ `windowStatus = lock`; `AirConditionSystem` cộng tổng tiền điện đa hình.",
        correct_reasoning="Mỗi khi đổi nhiệt độ hoặc tắt máy (hoặc khi chốt sổ cuối tháng), cập nhật cộng dồn `(30 - currentTemperature) * deltaHours * rate` rồi cập nhật lại mốc thời gian `lastTempChangeMs`.",
        key_takeaway="Dùng phương thức trừu tượng `getUnitRate()` (hoặc `@Override calculateTotalMoney()`) giúp tránh lặp công thức tính tiền giữa điều hòa tổng và điều hòa phòng.",
        hints=[
            (1, "Cập nhật tiền điện khi đổi nhiệt độ", "Trước khi thay đổi `currentTemperature` hoặc tắt máy, phải cộng tiền điện của khoảng thời gian `Δt` vừa trôi qua với nhiệt độ cũ!"),
            (2, "Đồng bộ khóa và cửa chắn thông gió", "Trong `RoomAirCondition.setLock(boolean locked)`: gán `this.lock = locked; this.windowStatus = locked;`."),
        ],
        difficulty="ADVANCED",
        capabilities=["java_code_analysis", "OOP_DESIGN"],
        needs_java_verification=True,
        written_config={
            "responseFormat": "java_code",
            "starterCode": """import java.util.*;

abstract class AAirCondition {
    public static final int MAX_TEMP = 30;
    public static final int MIN_TEMP = 18;
    // Hoàn thiện AAirCondition, BuildingAirCondition, RoomAirCondition và AirConditionSystem
}""",
            "modelSolution": """import java.util.ArrayList;
import java.util.List;

abstract class AAirCondition {
    public static final byte MAX_TEMP = 30;
    public static final byte MIN_TEMP = 18;
    public static final int MAX_SPEED = 3000;
    public static final int MIN_SPEED = 0;

    protected byte currentTemperature = 25;
    protected boolean onStatus = false;
    protected boolean snowStatus = false;
    protected int fanSpeed = 1000;
    protected double totalMoney = 0.0;
    protected long lastChangeMillis = System.currentTimeMillis();

    protected abstract double getUnitRate(); // 1000 cho tổng, 20 cho phòng

    protected void accumulateCost(long nowMillis) {
        if (onStatus && nowMillis > lastChangeMillis) {
            double deltaHours = (nowMillis - lastChangeMillis) / 3_600_000.0;
            totalMoney += (MAX_TEMP - currentTemperature) * deltaHours * getUnitRate();
        }
        lastChangeMillis = nowMillis;
    }

    public boolean switchOnStatus() {
        accumulateCost(System.currentTimeMillis());
        onStatus = !onStatus;
        return onStatus;
    }

    public boolean changeTemperature(byte newTemp) {
        if (!onStatus || newTemp < MIN_TEMP || newTemp > MAX_TEMP) {
            return false;
        }
        accumulateCost(System.currentTimeMillis());
        currentTemperature = newTemp;
        return true;
    }

    public boolean changeFanSpeed(int speed) {
        if (!onStatus || speed < MIN_SPEED || speed > MAX_SPEED) return false;
        fanSpeed = speed;
        return true;
    }

    public boolean switchSnowStatus() {
        if (!onStatus) return false;
        snowStatus = !snowStatus;
        return true;
    }

    public double calculateTotalMoney() {
        accumulateCost(System.currentTimeMillis());
        return totalMoney;
    }

    public void resetTotalMoney() {
        totalMoney = 0.0;
        lastChangeMillis = System.currentTimeMillis();
    }
}

class BuildingAirCondition extends AAirCondition {
    @Override
    protected double getUnitRate() {
        return 1000.0; // nghìn VNĐ / (độ * giờ)
    }
}

class RoomAirCondition extends AAirCondition {
    private boolean lock = true;
    private boolean windowStatus = true; // true = mở thông gió tổng khi bị khóa

    public void setLock(boolean locked) {
        if (locked && onStatus) {
            switchOnStatus(); // Tắt máy phòng khi bị khóa
        }
        this.lock = locked;
        this.windowStatus = locked; // Khóa -> mở cửa chắn; Mở khóa -> đóng cửa chắn
    }

    public boolean isLocked() { return lock; }
    public boolean isWindowOpen() { return windowStatus; }

    @Override
    public boolean switchOnStatus() {
        if (lock) {
            System.out.println("Điều hòa phòng đang bị khóa!");
            return false;
        }
        return super.switchOnStatus();
    }

    @Override
    public boolean changeTemperature(byte newTemp) {
        if (lock) {
            System.out.println("Điều hòa phòng đang bị khóa!");
            return false;
        }
        return super.changeTemperature(newTemp);
    }

    @Override
    protected double getUnitRate() {
        return 20.0; // nghìn VNĐ / (độ * giờ)
    }
}

class AirConditionSystem {
    private final BuildingAirCondition buildingAC = new BuildingAirCondition();
    private final List<RoomAirCondition> roomACs = new ArrayList<>();

    public AirConditionSystem(int specialRoomCount) {
        for (int i = 0; i < specialRoomCount; i++) {
            roomACs.add(new RoomAirCondition());
        }
    }

    public void lockRoom(boolean locked, int roomIndex) {
        if (roomIndex >= 0 && roomIndex < roomACs.size()) {
            roomACs.get(roomIndex).setLock(locked);
        }
    }

    public double calculateTotalSystemMoney() {
        double total = buildingAC.calculateTotalMoney();
        for (RoomAirCondition r : roomACs) {
            total += r.calculateTotalMoney();
        }
        return total;
    }
}""",
            "modelCodeBlock": make_code_block("""abstract class AAirCondition {
    public static final byte MAX_TEMP = 30, MIN_TEMP = 18;
    protected byte currentTemperature = 25;
    protected boolean onStatus = false;
    protected double totalMoney = 0.0;
    protected long lastChangeMillis = System.currentTimeMillis();

    protected abstract double getUnitRate();

    protected void accumulateCost(long now) {
        if (onStatus && now > lastChangeMillis) {
            double deltaHours = (now - lastChangeMillis) / 3_600_000.0;
            totalMoney += (MAX_TEMP - currentTemperature) * deltaHours * getUnitRate();
        }
        lastChangeMillis = now;
    }

    public double calculateTotalMoney() {
        accumulateCost(System.currentTimeMillis());
        return totalMoney;
    }
}

class BuildingAirCondition extends AAirCondition {
    @Override protected double getUnitRate() { return 1000.0; }
}

class RoomAirCondition extends AAirCondition {
    private boolean lock = true, windowStatus = true;
    public void setLock(boolean locked) {
        this.lock = locked;
        this.windowStatus = locked;
    }
    @Override protected double getUnitRate() { return 20.0; }
}""", filename="AirConditionSystem.java"),
            "rubric": [
                {"id": "rub-abs", "criterion": "Thiết kế `abstract class AAirCondition` đóng gói nhiệt độ (`18..30`), trạng thái bật/tắt, quạt, tuyết và tính tiền điện", "pointsWeight": 30, "required": True},
                {"id": "rub-sub", "criterion": "Tách đúng `BuildingAirCondition` (hệ số `1000`) và `RoomAirCondition` (hệ số `20`)", "pointsWeight": 25, "required": True},
                {"id": "rub-lock", "criterion": "`RoomAirCondition` chặn mọi thao tác khi bị `lock` và tự động đóng/mở `windowStatus` ngược trạng thái mở khóa", "pointsWeight": 25, "required": True},
                {"id": "rub-sys", "criterion": "`AirConditionSystem` tính tổng dự toán tiền điện của điều hòa tổng + 10 điều hòa phòng theo đúng công thức `(30 - T) * Δt * rate`", "pointsWeight": 20, "required": True},
            ],
            "commonErrors": [
                "Quên cộng dồn tiền điện của giai đoạn cũ TRƯỚC khi cập nhật nhiệt độ mới `currentTemperature = newTemp`.",
                "Đảo ngược logic `windowStatus`: khi điều hòa phòng mở khóa (`lock == false`) thì cửa chắn thông gió phải ĐÓNG.",
            ],
            "suggestedMinutes": 25,
            "placeholder": "Viết thiết kế lớp và mã Java cho hệ thống điều hòa tòa nhà...",
        },
    )

    exam = {
        "id": exam_id,
        "subjectId": "it3100",
        "title": "Bài tập Java IT3100 (HUST Exercise Deck — Slide Luyện tập tổng hợp)",
        "semester": "hust-exercises",
        "examCode": "HUST-IT3100-EX16-DECK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 27,
        "actualQuestionCount": len(q_order),
        "answerKeyStatus": "PARTIAL_KEY",
        "durationMinutes": 75,
        "durationIsEstimated": True,
        "gradingNote": (
            "Slide Luyện tập / Bài tập tổng hợp của giảng viên SoICT — HUST (nguồn it3100-mat-016, 58 trang), "
            "được tách biệt rõ khỏi bộ đề thi thật các học kỳ trước. "
            "Gồm câu hỏi trắc nghiệm Java cơ bản, câu trả lời ngắn dự đoán đầu ra (`short_answer`), câu hỏi lý thuyết so sánh có lời giải slide HUST, và 3 bài tập lớn thiết kế OOP Java (`SELF_CHECK`). "
            "Các câu phân tích/cài đặt mã Java gắn PROVISIONAL chờ xác minh javac 25.0.1."
        ),
        "sourceMaterialId": "it3100-mat-016",
        "pdfPageStart": 2,
        "pdfPageEnd": 58,
        "questionOrder": q_order,
        "missingQuestionNotes": [
            "Bỏ qua 4 slide bài tập có đề bài nằm hoàn toàn trong ảnh chưa trích xuất code văn bản (Câu 6 tr.22, Câu 7 tr.23, Câu 8-10 tr.24-26, Câu 16 tr.32, Bài 1 tr.34-35) để không suy đoán sai mã nguồn."
        ],
        "sourceType": "SAMPLE_EXAM",
        "sourceInstitution": "HUST-Exercises",
        "supplementarySourceType": "slide_exercise",
    }
    return questions, exam


# =============================================================================
# VALIDATION & OUTPUT
# =============================================================================

def validate_all(questions: list[dict[str, Any]], exams: list[dict[str, Any]]) -> None:
    seen_qids: set[str] = set()
    q_by_id: dict[str, dict[str, Any]] = {}

    # Cross-check against canonical staging taxonomy.json & lessons.json if present
    tax_path = STAGING_DIR / "taxonomy.json"
    les_path = STAGING_DIR / "lessons.json"
    valid_topic_by_ch: dict[str, set[str]] = {}
    all_valid_topics: set[str] = set()
    if tax_path.exists():
        tax = json.loads(tax_path.read_text(encoding="utf-8"))
        chapters = tax if isinstance(tax, list) else tax.get("chapters", [])
        for ch in chapters:
            tids = {t["id"] for t in ch.get("topics", [])}
            valid_topic_by_ch[ch["id"]] = tids
            all_valid_topics.update(tids)
    valid_lessons: set[str] = set()
    if les_path.exists():
        valid_lessons = {l["id"] for l in json.loads(les_path.read_text(encoding="utf-8"))}

    for q in questions:
        qid = q["id"]
        assert STABLE_ID_RE.match(qid) and 2 <= len(qid) <= 120, f"Invalid qid: {qid}"
        assert qid not in seen_qids, f"Duplicate qid: {qid}"
        seen_qids.add(qid)
        q_by_id[qid] = q

        assert q["subjectId"] == "it3100"
        assert q["chapterId"] in VALID_CHAPTERS, f"{qid}: bad chapter {q['chapterId']}"
        assert STABLE_ID_RE.match(q["topicId"]), f"{qid}: bad topicId {q['topicId']}"
        if valid_topic_by_ch:
            assert q["topicId"] in valid_topic_by_ch[q["chapterId"]], (
                f"{qid}: topicId {q['topicId']} does not belong to {q['chapterId']}!"
            )
            for tid in q.get("topicIds", []):
                assert tid in all_valid_topics, f"{qid}: unknown topicIds entry {tid}"
        if valid_lessons:
            for lid in q.get("relatedLessonIds", []):
                assert lid in valid_lessons, f"{qid}: unknown relatedLessonId {lid}"
        assert q["sourceInstitution"] in {"PTIT", "TDTU", "UET-VNU", "HCMUT", "HUST-Exercises"}
        assert q["supplementarySourceType"] in {"external_university", "slide_exercise"}
        assert q["sourceType"] == "ORIGINAL_OTHER_SOURCE"
        assert len(q["sourceRefs"]) >= 1

        # Strictly exclude m052 (UIT C++)
        for sr in q["sourceRefs"]:
            assert sr["materialId"] not in EXCLUDED_MATERIAL_IDS, f"EXCLUDED m052 leaked into {qid}!"
            assert sr["pdfPage"] >= 1
        ps = q["answerProvenance"].get("primarySource")
        if ps:
            assert ps["materialId"] not in EXCLUDED_MATERIAL_IDS

        # Option checks
        qtype = q["questionType"]
        opt_ids = [o["id"] for o in q["options"]]
        opt_labels = [o["label"] for o in q["options"]]
        assert len(opt_ids) == len(set(opt_ids)), f"{qid}: dup opt ids"
        assert len(opt_labels) == len(set(opt_labels)), f"{qid}: dup opt labels"
        for oid in opt_ids:
            assert len(oid) >= 2 and STABLE_ID_RE.match(oid), f"{qid}: bad opt id {oid}"
        for lbl in opt_labels:
            assert re.match(r"^[A-Z]$", lbl), f"{qid}: bad opt label {lbl}"

        if qtype in ("single_choice", "multiple_choice", "true_false"):
            assert len(q["options"]) >= 2, f"{qid}: <2 options"
            if qtype == "true_false":
                assert len(q["options"]) == 2, f"{qid}: true_false != 2 options"
            for cid in q["correctOptionIds"]:
                assert cid in opt_ids, f"{qid}: bad correctOptionId {cid}"
            for k in q["optionExplanations"]:
                assert k in opt_ids, f"{qid}: bad optionExplanation key {k}"
        else:
            assert q["options"] == [], f"{qid}: non-choice should have empty options"
            assert q["correctOptionIds"] == [], f"{qid}: non-choice should have empty correctOptionIds"
            assert q["optionExplanations"] == {}, f"{qid}: non-choice should have empty optionExplanations"
            if qtype == "short_answer":
                sac = q.get("shortAnswerConfig")
                assert sac and len(sac["acceptedAnswers"]) >= 1, f"{qid}: bad shortAnswerConfig"
            elif qtype == "written_code":
                wc = q.get("writtenConfig")
                assert wc and wc["modelSolution"].strip() and len(wc["rubric"]) >= 1, f"{qid}: bad writtenConfig"
                for r in wc["rubric"]:
                    assert len(r["id"]) >= 2 and STABLE_ID_RE.match(r["id"]), f"{qid}: bad rubric id {r['id']}"

        # Verification status invariants
        vs = q["verificationStatus"]
        if vs == "VERIFIED":
            assert q["answerProvenance"]["basis"] not in ("NO_KEY_AVAILABLE", "CONFLICTING_SOURCES")
            if qtype in ("single_choice", "true_false"):
                assert len(q["correctOptionIds"]) == 1, f"{qid}: VERIFIED {qtype} needs 1 answer"
            elif qtype == "multiple_choice":
                assert len(q["correctOptionIds"]) >= 1
            assert not q["needsJavaVerification"], f"{qid}: VERIFIED cannot need Java verification!"
        elif vs == "PROVISIONAL":
            if qtype in ("single_choice", "true_false"):
                assert len(q["correctOptionIds"]) == 1, f"{qid}: PROVISIONAL {qtype} needs 1 answer"
            elif qtype == "multiple_choice":
                assert len(q["correctOptionIds"]) >= 1
        elif vs == "CONFLICTING":
            ca = q["answerProvenance"].get("competingAnswers", [])
            assert len(ca) >= 2, f"{qid}: CONFLICTING needs >=2 competingAnswers"
            for c in ca:
                for oid in c["optionIds"]:
                    assert oid in opt_ids, f"{qid}: competingAnswer opt {oid} missing"

        # Hints strictly ascending
        prev_lvl = 0
        for h in q["hints"]:
            assert h["level"] > prev_lvl, f"{qid}: hints not ascending"
            prev_lvl = h["level"]

        # PII check on serialized question
        raw_q = json.dumps(q, ensure_ascii=False)
        for pat in PII_PATTERNS:
            assert not pat.search(raw_q), f"PII pattern {pat.pattern} matched in {qid}!"

    # Validate exams
    seen_eids: set[str] = set()
    for ex in exams:
        eid = ex["id"]
        assert STABLE_ID_RE.match(eid) and eid not in seen_eids
        seen_eids.add(eid)
        assert ex["subjectId"] == "it3100"
        assert ex["sourceMaterialId"] not in EXCLUDED_MATERIAL_IDS
        assert ex["actualQuestionCount"] == len(ex["questionOrder"])
        assert len(ex["questionOrder"]) == len(set(ex["questionOrder"])), f"Dup in {eid}"
        for qid in ex["questionOrder"]:
            assert qid in q_by_id, f"Exam {eid} references missing question {qid}"
        raw_ex = json.dumps(ex, ensure_ascii=False)
        for pat in PII_PATTERNS:
            assert not pat.search(raw_ex), f"PII pattern matched in exam {eid}!"


def main() -> int:
    STAGING_DIR.mkdir(parents=True, exist_ok=True)

    ptit_qs, ptit_ex = build_ptit_questions()
    tdtu_qs, tdtu_ex = build_tdtu_questions()
    uet_qs, uet_exs = build_uet_questions()
    hcmut_qs, hcmut_ex = build_hcmut_questions()
    ex16_qs, ex16_ex = build_hust_ex16_questions()

    all_questions = ptit_qs + tdtu_qs + uet_qs + hcmut_qs + ex16_qs
    all_exams = [ptit_ex, tdtu_ex, *uet_exs, hcmut_ex, ex16_ex]

    validate_all(all_questions, all_exams)

    OUT_QUESTIONS.write_text(json.dumps(all_questions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_EXAMS.write_text(json.dumps(all_exams, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Summary stats
    by_inst = Counter(q["sourceInstitution"] for q in all_questions)
    by_stype = Counter(q["supplementarySourceType"] for q in all_questions)
    by_qtype = Counter(q["questionType"] for q in all_questions)
    by_ch = Counter(q["chapterId"] for q in all_questions)
    by_ver = Counter(q["verificationStatus"] for q in all_questions)
    java_ver_count = sum(1 for q in all_questions if q.get("needsJavaVerification"))
    code_block_count = sum(1 for q in all_questions if q.get("codeBlocks"))

    print("=== IT3100 SUPPLEMENTARY STAGING BUILD SUCCESS ===")
    print(f"Total questions: {len(all_questions)}")
    print(f"Total supplementary exams: {len(all_exams)}")
    print(f"By institution: {dict(sorted(by_inst.items()))}")
    print(f"By source category: {dict(sorted(by_stype.items()))}")
    print(f"By questionType: {dict(sorted(by_qtype.items()))}")
    print(f"By verificationStatus: {dict(sorted(by_ver.items()))}")
    print(f"By chapter: {dict(sorted(by_ch.items()))}")
    print(f"With codeBlocks: {code_block_count}")
    print(f"Awaiting javac 25.0.1 verification (needsJavaVerification=true): {java_ver_count}")
    print(f"Output questions: {OUT_QUESTIONS.relative_to(ROOT)}")
    print(f"Output exams: {OUT_EXAMS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
