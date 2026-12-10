#!/opt/anaconda3/bin/python3
"""
Exam Studio v1.3.0 — IT3100 OOP Learning Content Builder (Phase O4)

Builds strictly syllabus-aligned, provenance-backed learning artifacts for
IT3100 (Lập trình hướng đối tượng — HUST) from the 12 official lecture slides
(it3100-mat-001..012), Ch.1-12 summary (it3100-mat-015), and exercise deck
(it3100-mat-016):
  - .extracted/it3100/staging/taxonomy.json    (ChapterSchema[] — 12 chapters, 36 topics)
  - .extracted/it3100/staging/lessons.json     (LessonSchema[] — 12 chapter lessons + Java Trap Library)
  - .extracted/it3100/staging/flashcards.json  (FlashcardSchema[] — SM-2 high-discrimination deck)
  - .extracted/it3100/staging/cheatsheets.json (CheatSheetSchema[] — 3 print-ready sheets)

Usage:
  /opt/anaconda3/bin/python3 scripts/it3100_build_learning_content.py
  /opt/anaconda3/bin/python3 scripts/it3100_build_learning_content.py --verify-java
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent.parent
STAGING_DIR = WORKSPACE / ".extracted" / "it3100" / "staging"
INVENTORY_PATH = WORKSPACE / "docs" / "v1.3" / "MATERIAL-INVENTORY.json"
SUBJECT_ID = "it3100"
CONTENT_VERSION = "1.1.0"
UPDATED_AT = "2026-12-10T02:00:00Z"

# Known PowerPoint ToUnicode ligature corruption repairs observed across m001-m012
LIGATURE_REPLACEMENTS: list[tuple[str, str]] = [
    (r"Mục\s+[$%]êu", "Mục tiêu"),
    (r"h[4\"/]ps://", "https://"),
    (r"h\"p://", "http://"),
    (r"upcas[/(0)&+,-]ng", "upcasting"),
    (r"Upcas[/(0)&+,-]ng", "Upcasting"),
    (r"downcas[/(0)&+,-]ng", "downcasting"),
    (r"Downcas[/(0)&+,-]ng", "Downcasting"),
    (r"collec[<2,]on", "collection"),
    (r"Collec[<2,]on", "Collection"),
    (r"Excep[&*1O]on", "Exception"),
    (r"excep[=1]on", "exception"),
    (r"sta[@63,/]c", "static"),
    (r"Sta[@63,/]c", "Static"),
    (r"Phân\s+[,(]ch", "Phân tích"),
    (r"thuộc\s+[+04578'DC]nh", "thuộc tính"),
    (r"Thuộc\s+[+04578'DC]nh", "Thuộc tính"),
    (r"liên\s+kết\s+[,=-]nh", "liên kết tĩnh"),
    (r"Associa['/.\)]on", "Association"),
    (r"Aggrega[,(\+]on", "Aggregation"),
    (r"Composi[2')+]on", "Composition"),
    (r"Generaliza[4]on", "Generalization"),
    (r"Mul[0,R]ple", "Multiple"),
    (r"Eện ích", "tiện ích"),
]


def clean_slide_text(text: str) -> str:
    """Normalize NFC and repair PowerPoint ToUnicode ligature artifacts."""
    out = unicodedata.normalize("NFC", text)
    for pattern, repl in LIGATURE_REPLACEMENTS:
        out = re.sub(pattern, repl, out)
    return out


def nfc_deep(obj: Any) -> Any:
    if isinstance(obj, str):
        return unicodedata.normalize("NFC", obj)
    if isinstance(obj, list):
        return [nfc_deep(x) for x in obj]
    if isinstance(obj, dict):
        return {k: nfc_deep(v) for k, v in obj.items()}
    return obj


def sref(
    mat_num: int,
    page: int,
    section: str,
    evidence: str = "SLIDE",
) -> dict[str, Any]:
    return {
        "materialId": f"it3100-mat-{mat_num:03d}",
        "pdfPage": page,
        "section": section,
        "evidenceType": evidence,
    }


def jcode(
    code: str,
    caption: str,
    filename: str | None = None,
    highlight_lines: list[int] | None = None,
) -> dict[str, Any]:
    block: dict[str, Any] = {
        "language": "java",
        "code": code.strip("\n"),
        "caption": caption,
        "showLineNumbers": True,
    }
    if filename:
        block["filename"] = filename
    if highlight_lines:
        block["highlightLines"] = highlight_lines
    return block


# ============================================================================
# 1. TAXONOMY (12 Official HUST IT3100 Chapters + 36 Fine-Grained Topics)
# ============================================================================


def build_taxonomy() -> list[dict[str, Any]]:
    chapters: list[dict[str, Any]] = [
        {
            "id": "it3100-ch-01",
            "subjectId": SUBJECT_ID,
            "order": 1,
            "code": "CH1",
            "title": "Tổng quan về lập trình hướng đối tượng",
            "summary": "Công nghệ hướng đối tượng (OOT), đối tượng và lớp, thông điệp vs phương thức, so sánh hướng cấu trúc và hướng đối tượng, 4 nguyên lý cơ bản OOP và nền tảng Java (JDK/JRE/JVM, Bytecode).",
            "examWeightPercent": 6,
            "estimatedMinutes": 35,
            "topics": [
                {
                    "id": "it3100-tp-oop-fundamentals",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-01",
                    "order": 1,
                    "title": "Công nghệ OOP, Đối tượng, Lớp & Thông điệp",
                    "summary": "Khái niệm đối tượng (trạng thái, hành vi), lớp (blueprint), gửi thông điệp vs gọi hàm, 5 đặc tính Alan Kay và so sánh lập trình hướng cấu trúc vs hướng đối tượng.",
                    "examPriority": "CORE",
                    "keywords": ["object", "class", "state", "behavior", "message", "method", "alan kay"],
                    "lessonIds": ["it3100-les-01-oop-overview"],
                    "sourceRefs": [
                        sref(1, 12, "Bài 1: Đối tượng, Trạng thái & Hành vi"),
                        sref(1, 16, "Bài 1: Lớp và Đối tượng"),
                        sref(1, 19, "Bài 1: Gọi hàm vs Gửi thông điệp"),
                        sref(1, 21, "Bài 1: 5 đặc tính OOP (Alan Kay) & Cấu trúc vs HĐT"),
                    ],
                },
                {
                    "id": "it3100-tp-oop-four-pillars",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-01",
                    "order": 2,
                    "title": "4 nguyên lý cốt lõi của lập trình hướng đối tượng",
                    "summary": "Tổng quan Trừu tượng hóa (Abstraction), Đóng gói (Encapsulation), Kế thừa (Inheritance) và Đa hình (Polymorphism — one name, many forms).",
                    "examPriority": "CORE",
                    "keywords": ["abstraction", "encapsulation", "inheritance", "polymorphism"],
                    "lessonIds": ["it3100-les-01-oop-overview"],
                    "sourceRefs": [
                        sref(1, 24, "Bài 1: 3.1 Trừu tượng hóa"),
                        sref(1, 26, "Bài 1: 3.2 Đóng gói"),
                        sref(1, 27, "Bài 1: 3.3 Thừa kế"),
                        sref(1, 28, "Bài 1: 3.4 Đa hình"),
                    ],
                },
                {
                    "id": "it3100-tp-java-platform",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-01",
                    "order": 3,
                    "title": "Ngôn ngữ Java, JVM/JRE/JDK & Mô hình biên dịch",
                    "summary": "Các ấn bản Java (SE/EE/ME), mô hình dịch nguồn .java -> Bytecode .class qua javac và thực thi trên JVM (Write Once, Run Anywhere), các tính năng nổi bật của Java.",
                    "examPriority": "IMPORTANT",
                    "keywords": ["java", "jvm", "jre", "jdk", "bytecode", "javac", "portable"],
                    "lessonIds": ["it3100-les-01-oop-overview"],
                    "sourceRefs": [
                        sref(1, 31, "Bài 1: Nền tảng Java & Các ấn bản"),
                        sref(1, 35, "Bài 1: Mô hình biên dịch và thông dịch Bytecode"),
                        sref(1, 37, "Bài 1: Tính năng của Java"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(1, 2, "Bài 1: Tổng quan về lập trình hướng đối tượng"),
                sref(15, 4, "Tổng hợp Bài 1: Tổng quan OOP", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-02",
            "subjectId": SUBJECT_ID,
            "order": 2,
            "code": "CH2",
            "title": "Cơ bản về Java và UML",
            "summary": "Định danh, từ khóa, biến và phạm vi, 8 kiểu dữ liệu nguyên thủy, hằng (literal), chuyển đổi kiểu (widening/narrowing), toán tử và ưu tiên, cấu trúc điều khiển, mảng 1D/2D và giới thiệu UML.",
            "examWeightPercent": 10,
            "estimatedMinutes": 55,
            "topics": [
                {
                    "id": "it3100-tp-java-syntax-types",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-02",
                    "order": 1,
                    "title": "Định danh, Biến, 8 kiểu nguyên thủy & Ép kiểu",
                    "summary": "Quy tắc định danh hợp lệ, naming convention, kích thước & miền giá trị 8 kiểu primitive, hằng hệ 8/16/float/long, ép kiểu ngầm định (widening) vs tường minh (narrowing) và numeric promotion.",
                    "examPriority": "CORE",
                    "keywords": ["identifier", "primitive", "byte", "short", "int", "long", "float", "double", "char", "boolean", "casting"],
                    "lessonIds": ["it3100-les-02-java-basics-uml"],
                    "sourceRefs": [
                        sref(2, 9, "Bài 2: Định danh, từ khóa, câu lệnh, chú thích"),
                        sref(2, 22, "Bài 2: 8 kiểu dữ liệu nguyên thủy & Literal"),
                        sref(2, 32, "Bài 2: Chuyển đổi kiểu dữ liệu (Casting)"),
                    ],
                },
                {
                    "id": "it3100-tp-operators-control-flow",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-02",
                    "order": 2,
                    "title": "Toán tử, Thứ tự ưu tiên & Cấu trúc điều khiển",
                    "summary": "Toán tử số học, chia nguyên vs chia thực, tiền tố/hậu tố (++i vs i++), logic đoản mạch (&&, ||), if-else, switch-case (fall-through), while/do-while/for, break và continue.",
                    "examPriority": "CORE",
                    "keywords": ["operators", "precedence", "increment", "short-circuit", "switch", "fall-through", "loop", "break", "continue"],
                    "lessonIds": ["it3100-les-02-java-basics-uml"],
                    "sourceRefs": [
                        sref(2, 37, "Bài 2: Toán tử và thứ tự ưu tiên"),
                        sref(2, 45, "Bài 2: Cấu trúc rẽ nhánh if-else và switch-case"),
                        sref(2, 56, "Bài 2: Vòng lặp while, do-while, for, break, continue"),
                    ],
                },
                {
                    "id": "it3100-tp-java-arrays",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-02",
                    "order": 3,
                    "title": "Mảng 1 chiều và mảng đa chiều trong Java",
                    "summary": "Khai báo, cấp phát bằng new, giá trị mặc định phần tử mảng, thuộc tính length (không có dấu ngoặc), chỉ số 0..length-1, và mảng 2 chiều (mảng của mảng / jagged array).",
                    "examPriority": "IMPORTANT",
                    "keywords": ["array", "length", "2d array", "jagged array", "ArrayIndexOutOfBoundsException"],
                    "lessonIds": ["it3100-les-02-java-basics-uml"],
                    "sourceRefs": [
                        sref(2, 66, "Bài 2: Khái niệm, khai báo và khởi tạo mảng"),
                        sref(2, 71, "Bài 2: Làm việc với mảng (.length) & Mảng 2 chiều"),
                    ],
                },
                {
                    "id": "it3100-tp-uml-intro",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-02",
                    "order": 4,
                    "title": "Giới thiệu UML & Phân loại biểu đồ",
                    "summary": "Khái niệm Unified Modeling Language, vai trò phân tích thiết kế, phân biệt Biểu đồ cấu trúc tĩnh (Class, Object, Package, Component, Deployment) và Biểu đồ hành vi (Use Case, Activity, State, Sequence, Communication).",
                    "examPriority": "IMPORTANT",
                    "keywords": ["uml", "structural diagram", "behavioral diagram", "use case", "class diagram", "sequence diagram"],
                    "lessonIds": ["it3100-les-02-java-basics-uml"],
                    "sourceRefs": [
                        sref(2, 83, "Bài 2: Khái niệm & Lịch sử UML"),
                        sref(2, 89, "Bài 2: Biểu đồ cấu trúc vs Biểu đồ hành vi"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(2, 2, "Bài 2: Cú pháp Java cơ bản và UML"),
                sref(15, 5, "Tổng hợp Bài 2: Cơ bản về Java và UML", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-03",
            "subjectId": SUBJECT_ID,
            "order": 3,
            "code": "CH3",
            "title": "Trừu tượng hóa và Đóng gói",
            "summary": "Trừu tượng hóa điều khiển & dữ liệu, phân biệt Lớp và Đối tượng, khai báo lớp/thuộc tính/phương thức, chữ ký phương thức, đóng gói và che giấu dữ liệu, 4 chỉ định truy cập, getter/setter và biểu diễn UML.",
            "examWeightPercent": 8,
            "estimatedMinutes": 40,
            "topics": [
                {
                    "id": "it3100-tp-abstraction-class",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-03",
                    "order": 1,
                    "title": "Trừu tượng hóa, Khai báo Lớp, Chữ ký phương thức & Package",
                    "summary": "Trừu tượng hóa dữ liệu vs điều khiển, sự phụ thuộc góc nhìn, thành phần lớp, chữ ký phương thức (tên + danh sách kiểu tham số, không gồm kiểu trả về), lệnh return và quản lý package.",
                    "examPriority": "CORE",
                    "keywords": ["abstraction", "data abstraction", "method signature", "return", "package"],
                    "lessonIds": ["it3100-les-03-abstraction-encapsulation"],
                    "sourceRefs": [
                        sref(3, 7, "Bài 3: Trừu tượng hóa điều khiển & dữ liệu"),
                        sref(3, 18, "Bài 3: Thành phần lớp, cú pháp khai báo & Package"),
                        sref(3, 24, "Bài 3: Chữ ký phương thức và lệnh return"),
                    ],
                },
                {
                    "id": "it3100-tp-encapsulation-access",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-03",
                    "order": 2,
                    "title": "Đóng gói, Che giấu dữ liệu, Chỉ định truy cập & Getter/Setter",
                    "summary": "Hai khung nhìn bên trong/bên ngoài sau đóng gói, che giấu thuộc tính private, phạm vi của public / protected / default (package) / private, vai trò kiểm soát tính hợp lệ của getter/setter.",
                    "examPriority": "CORE",
                    "keywords": ["encapsulation", "information hiding", "public", "protected", "default", "private", "getter", "setter"],
                    "lessonIds": ["it3100-les-03-abstraction-encapsulation"],
                    "sourceRefs": [
                        sref(3, 28, "Bài 3: Chỉ định truy cập cho thành viên lớp"),
                        sref(3, 35, "Bài 3: Đóng gói và Che giấu dữ liệu"),
                        sref(3, 40, "Bài 3: Phương thức Get và Set"),
                    ],
                },
                {
                    "id": "it3100-tp-uml-class-object-pkg",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-03",
                    "order": 3,
                    "title": "Biểu diễn Lớp, Đối tượng & Gói trong UML",
                    "summary": "Hình chữ nhật 3 ngăn của Class, cú pháp Object (tenDoiTuong:TenLop kèm giá trị thuộc tính, gạch chân) và ký hiệu Package trong UML.",
                    "examPriority": "IMPORTANT",
                    "keywords": ["uml class", "uml object", "uml package", "visibility"],
                    "lessonIds": ["it3100-les-03-abstraction-encapsulation"],
                    "sourceRefs": [
                        sref(3, 31, "Bài 3: Biểu diễn Lớp, Đối tượng và Gói trong UML"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(3, 2, "Bài 3: Trừu tượng hóa và Đóng gói"),
                sref(15, 6, "Tổng hợp Bài 3: Trừu tượng hóa & Đóng gói", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-04",
            "subjectId": SUBJECT_ID,
            "order": 4,
            "code": "CH4",
            "title": "Khởi tạo và sử dụng đối tượng",
            "summary": "Phương thức khởi tạo (mặc định vs có tham số), cấp phát đối tượng với new, mảng đối tượng, từ khóa this, bộ nhớ Stack/Heap, so sánh đối tượng (== vs equals), Garbage Collector và finalize().",
            "examWeightPercent": 9,
            "estimatedMinutes": 45,
            "topics": [
                {
                    "id": "it3100-tp-constructors-this",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-04",
                    "order": 1,
                    "title": "Constructor, Khởi tạo đối tượng, Mảng đối tượng & Từ khóa this",
                    "summary": "Đặc điểm constructor (trùng tên lớp, không kiểu trả về, không abstract/static/final), quy tắc sinh default constructor tự động của trình biên dịch, toán tử new, mảng đối tượng mặc định null và tự tham chiếu this.",
                    "examPriority": "CORE",
                    "keywords": ["constructor", "default constructor", "new", "object array", "this", "null"],
                    "lessonIds": ["it3100-les-04-object-lifecycle"],
                    "sourceRefs": [
                        sref(4, 8, "Bài 4: Phương thức khởi tạo & Quy tắc"),
                        sref(4, 13, "Bài 4: Default Constructor & Parameterized Constructor"),
                        sref(4, 21, "Bài 4: Mảng đối tượng & Từ khóa this"),
                    ],
                },
                {
                    "id": "it3100-tp-memory-comparison",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-04",
                    "order": 2,
                    "title": "Bộ nhớ Stack/Heap, So sánh (== vs equals) & Garbage Collection",
                    "summary": "Cơ chế lưu biến nguyên thủy/tham chiếu trên Stack và đối tượng trên Heap, phân biệt == (so sánh địa chỉ tham chiếu) với equals() (so sánh nội dung nếu được ghi đè), cơ chế thu gom rác GC và finalize().",
                    "examPriority": "CORE",
                    "keywords": ["stack", "heap", "reference", "equals", "==", "garbage collector", "finalize"],
                    "lessonIds": ["it3100-les-04-object-lifecycle"],
                    "sourceRefs": [
                        sref(4, 33, "Bài 4: Bộ nhớ Heap và Stack"),
                        sref(4, 36, "Bài 4: So sánh đối tượng == vs equals()"),
                        sref(4, 43, "Bài 4: finalize() và Garbage Collector"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(4, 2, "Bài 4: Khởi tạo và sử dụng đối tượng"),
                sref(15, 8, "Tổng hợp Bài 4+5: Đối tượng và Lớp", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-05",
            "subjectId": SUBJECT_ID,
            "order": 5,
            "code": "CH5",
            "title": "Các kỹ thuật xây dựng lớp và sử dụng đối tượng",
            "summary": "Chồng phương thức (Method Overloading), chồng constructor và this(...), thành viên static & final, truyền tham số pass-by-value & varargs, Package, Wrapper classes, String (Pool/immutability), StringBuffer/StringBuilder, Math và System.",
            "examWeightPercent": 10,
            "estimatedMinutes": 55,
            "topics": [
                {
                    "id": "it3100-tp-overloading-this-chaining",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-05",
                    "order": 1,
                    "title": "Chồng phương thức (Overloading) & Constructor Chaining với this()",
                    "summary": "Quy tắc phân biệt chữ ký khi chồng phương thức (không dựa vào kiểu trả về), nhập nhằng khi chuyển kiểu tự động (ambiguous call), chồng constructor và dùng this(...) ở câu lệnh đầu tiên.",
                    "examPriority": "CORE",
                    "keywords": ["overloading", "method signature", "constructor overloading", "this()", "ambiguity"],
                    "lessonIds": ["it3100-les-05-class-techniques"],
                    "sourceRefs": [
                        sref(5, 6, "Bài 5: 1.1 Chồng phương thức & Chú ý"),
                        sref(5, 14, "Bài 5: 1.2 Chồng constructor & 1.3 Từ khóa this()"),
                    ],
                },
                {
                    "id": "it3100-tp-static-final-members",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-05",
                    "order": 2,
                    "title": "Thành viên lớp (static), Thành viên hằng (final) & Instance vs Class",
                    "summary": "Biến/phương thức static dùng chung cho mọi thể hiện, ràng buộc phương thức static không truy cập trực tiếp non-static/this, hằng số static final và so sánh Instance member vs Class member.",
                    "examPriority": "CORE",
                    "keywords": ["static", "final", "constant", "class member", "instance member"],
                    "lessonIds": ["it3100-les-05-class-techniques"],
                    "sourceRefs": [
                        sref(5, 20, "Bài 5: 2.1 Thành viên static"),
                        sref(5, 27, "Bài 5: 2.2 Thành viên hằng final & Instance vs Class member"),
                    ],
                },
                {
                    "id": "it3100-tp-parameter-passing-varargs",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-05",
                    "order": 3,
                    "title": "Truyền tham số (Pass-by-value) & Varargs",
                    "summary": "Java luôn truyền tham trị (pass-by-value): truyền bản sao giá trị với kiểu nguyên thủy và bản sao tham chiếu với đối tượng; cú pháp và quy tắc tham số tùy ý varargs (...).",
                    "examPriority": "CORE",
                    "keywords": ["pass-by-value", "reference copy", "swap", "varargs"],
                    "lessonIds": ["it3100-les-05-class-techniques"],
                    "sourceRefs": [
                        sref(5, 32, "Bài 5: 3.1-3.2 Truyền tham số nguyên thủy & tham chiếu"),
                        sref(5, 41, "Bài 5: 3.3 Truyền số lượng tham số tùy ý (varargs)"),
                    ],
                },
                {
                    "id": "it3100-tp-java-utility-classes",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-05",
                    "order": 4,
                    "title": "Package, Wrapper Class, String, StringBuffer, Math & System",
                    "summary": "Tổ chức package & import, lớp bao Wrapper & parse/toString, String Pool vs new String(), tính bất biến của String, tính khả biến của StringBuffer/StringBuilder, lớp tiện ích Math và System.",
                    "examPriority": "CORE",
                    "keywords": ["package", "wrapper", "String", "string pool", "immutable", "StringBuffer", "StringBuilder", "Math", "System"],
                    "lessonIds": ["it3100-les-05-class-techniques"],
                    "sourceRefs": [
                        sref(5, 46, "Bài 5: 4.1 Package & 4.2 Wrapper class"),
                        sref(5, 58, "Bài 5: 4.3 String & String Pool"),
                        sref(5, 66, "Bài 5: 4.4 StringBuffer, 4.5 Math & 4.6 System"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(5, 2, "Bài 5: Các kỹ thuật xây dựng lớp và sử dụng đối tượng"),
                sref(15, 9, "Tổng hợp Bài 5: Overloading, static, final, String", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-06",
            "subjectId": SUBJECT_ID,
            "order": 6,
            "code": "CH6",
            "title": "Kết tập và kế thừa",
            "summary": "Tái sử dụng mã nguồn, Kết tập (Aggregation — has-a), Kế thừa (Inheritance — is-a), cây phân cấp và lớp gốc Object, phạm vi protected và ma trận truy cập kế thừa, thứ tự khởi tạo & hủy bỏ với super().",
            "examWeightPercent": 9,
            "estimatedMinutes": 45,
            "topics": [
                {
                    "id": "it3100-tp-reusability-aggregation",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-06",
                    "order": 1,
                    "title": "Tái sử dụng mã nguồn & Kết tập (Aggregation)",
                    "summary": "So sánh hai cơ chế tái sử dụng mã nguồn (Kết tập qua đối tượng has-a vs Kế thừa qua lớp is-a), biểu diễn hình thoi UML, cài đặt lớp toàn thể chứa đối tượng bộ phận và thứ tự khởi tạo thuộc tính.",
                    "examPriority": "CORE",
                    "keywords": ["reusability", "aggregation", "has-a", "whole-part", "uml diamond"],
                    "lessonIds": ["it3100-les-06-aggregation-inheritance"],
                    "sourceRefs": [
                        sref(6, 6, "Bài 6: 1. Tái sử dụng mã nguồn"),
                        sref(6, 11, "Bài 6: 2. Kết tập (Aggregation) & UML"),
                        sref(6, 26, "Bài 6: Phân biệt Kế thừa và Kết tập"),
                    ],
                },
                {
                    "id": "it3100-tp-inheritance-object-access",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-06",
                    "order": 2,
                    "title": "Nguyên lý Kế thừa, Lớp Object & Ma trận truy cập protected",
                    "summary": "Cú pháp extends, cây phân cấp kế thừa, lớp gốc java.lang.Object (toString, equals), phạm vi truy cập protected (cùng lớp, cùng gói, lớp con khác gói) và những gì KHÔNG được kế thừa (constructor, private).",
                    "examPriority": "CORE",
                    "keywords": ["inheritance", "extends", "is-a", "Object", "protected", "access matrix"],
                    "lessonIds": ["it3100-les-06-aggregation-inheritance"],
                    "sourceRefs": [
                        sref(6, 22, "Bài 6: 3.1 Bản chất kế thừa & UML tam giác rỗng"),
                        sref(6, 30, "Bài 6: Lớp Object"),
                        sref(6, 32, "Bài 6: 3.2 Nguyên lý kế thừa & protected"),
                    ],
                },
                {
                    "id": "it3100-tp-constructor-chaining-super",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-06",
                    "order": 3,
                    "title": "Khởi tạo & Hủy bỏ trong kế thừa, gọi super(...) tự động và tường minh",
                    "summary": "Thứ tự khởi tạo từ lớp cha xuống lớp con (hủy ngược lại), cơ chế JVM tự chèn super() khi lớp cha có default constructor, bắt buộc gọi super(args) ở dòng đầu tiên khi lớp cha chỉ có constructor có tham số.",
                    "examPriority": "CORE",
                    "keywords": ["super()", "constructor chaining", "initialization order", "implicit super"],
                    "lessonIds": ["it3100-les-06-aggregation-inheritance"],
                    "sourceRefs": [
                        sref(6, 43, "Bài 6: 3.4 Khởi tạo và hủy bỏ đối tượng"),
                        sref(6, 45, "Bài 6: Gọi trực tiếp constructor lớp cha bằng super()"),
                        sref(16, 5, "Bài tập: Quy tắc super() khi lớp cha không có default constructor", "SUMMARY"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(6, 2, "Bài 6: Kết tập và kế thừa"),
                sref(15, 12, "Tổng hợp Bài 6: Kết tập và Kế thừa", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-07",
            "subjectId": SUBJECT_ID,
            "order": 7,
            "code": "CH7",
            "title": "Một số kỹ thuật trong kế thừa",
            "summary": "Ghi đè phương thức (Overriding), quy tắc truy cập & hạn chế ghi đè với final, lớp trừu tượng (abstract class), đơn kế thừa vs đa kế thừa (Diamond Problem), giao diện (interface) và phương thức default/static từ Java 8.",
            "examWeightPercent": 11,
            "estimatedMinutes": 55,
            "topics": [
                {
                    "id": "it3100-tp-overriding-final",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-07",
                    "order": 1,
                    "title": "Ghi đè phương thức (Overriding), super & Từ khóa final",
                    "summary": "Điều kiện ghi đè (cùng chữ ký, cùng kiểu trả về / covariant, mức truy cập không hẹp hơn), những phương thức không thể ghi đè (static, private, final), phân biệt this vs super và khóa kế thừa/ghi đè bằng final.",
                    "examPriority": "CORE",
                    "keywords": ["overriding", "@Override", "super", "final method", "final class", "access widening"],
                    "lessonIds": ["it3100-les-07-inheritance-techniques"],
                    "sourceRefs": [
                        sref(7, 7, "Bài 7: 1. Định nghĩa lại / Ghi đè (Overriding)"),
                        sref(7, 14, "Bài 7: Quy định trong ghi đè & Không được ghi đè"),
                        sref(7, 17, "Bài 7: Hạn chế ghi đè – Từ khóa final & this vs super"),
                    ],
                },
                {
                    "id": "it3100-tp-abstract-class",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-07",
                    "order": 2,
                    "title": "Lớp trừu tượng (Abstract Class) & Phương thức trừu tượng",
                    "summary": "Đặc điểm lớp abstract (không khởi tạo trực tiếp, có thể có constructor & phương thức thường), tổ hợp từ khóa hợp lệ/cấm (abstract private/static/final bị cấm), nghĩa vụ lớp con và ký hiệu chữ nghiêng trong UML.",
                    "examPriority": "CORE",
                    "keywords": ["abstract class", "abstract method", "concrete class", "uml italic"],
                    "lessonIds": ["it3100-les-07-inheritance-techniques"],
                    "sourceRefs": [
                        sref(7, 25, "Bài 7: 2. Lớp trừu tượng & Phương thức trừu tượng"),
                        sref(7, 29, "Bài 7: Quy tắc kết hợp abstract & Biểu diễn UML"),
                    ],
                },
                {
                    "id": "it3100-tp-interface-multiple-inheritance",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-07",
                    "order": 3,
                    "title": "Đơn/Đa kế thừa, Giao diện (Interface) & Java 8 default/static",
                    "summary": "Bài toán hình thoi (Diamond Problem) trong đa kế thừa, định nghĩa và thực thi interface (implements), thuộc tính ngầm định public static final, so sánh Abstract Class vs Interface và mở rộng Java 8 (default/static methods).",
                    "examPriority": "CORE",
                    "keywords": ["interface", "implements", "multiple inheritance", "diamond problem", "default method", "static method"],
                    "lessonIds": ["it3100-les-07-inheritance-techniques"],
                    "sourceRefs": [
                        sref(7, 38, "Bài 7: 3. Đơn kế thừa, Đa kế thừa & Diamond Problem"),
                        sref(7, 41, "Bài 7: 4. Giao diện (Interface) & So sánh Abstract Class"),
                        sref(7, 56, "Bài 7: Mở rộng Java 8 — default và static methods"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(7, 2, "Bài 7: Một số kỹ thuật trong kế thừa"),
                sref(15, 15, "Tổng hợp Bài 7: Overriding, Abstract, Interface", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-08",
            "subjectId": SUBJECT_ID,
            "order": 8,
            "code": "CH8",
            "title": "Đa hình",
            "summary": "Chuyển kiểu lên (Upcasting), chuyển kiểu xuống (Downcasting) và toán tử instanceof, liên kết tĩnh (Early/Static Binding) vs liên kết động (Late/Dynamic Binding), field/static hiding và thiết kế đa hình trong Java.",
            "examWeightPercent": 10,
            "estimatedMinutes": 45,
            "topics": [
                {
                    "id": "it3100-tp-upcasting-downcasting",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-08",
                    "order": 1,
                    "title": "Upcasting, Downcasting & Toán tử instanceof",
                    "summary": "Chuyển kiểu lên tự động và an toàn, chuyển kiểu xuống tường minh có nguy cơ ClassCastException tại runtime, kiểm tra an toàn với instanceof (trả false nếu null).",
                    "examPriority": "CORE",
                    "keywords": ["upcasting", "downcasting", "instanceof", "ClassCastException"],
                    "lessonIds": ["it3100-les-08-polymorphism"],
                    "sourceRefs": [
                        sref(8, 8, "Bài 8: 1.1 Upcasting"),
                        sref(8, 12, "Bài 8: 1.2 Downcasting & Toán tử instanceof"),
                    ],
                },
                {
                    "id": "it3100-tp-binding-polymorphism",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-08",
                    "order": 2,
                    "title": "Liên kết tĩnh, Liên kết động & Đa hình đối tượng",
                    "summary": "Phân biệt Static/Early Binding (static, private, final, thuộc tính, overloaded methods) với Dynamic/Late Binding (phương thức instance bị ghi đè — mặc định trong Java) và ứng dụng mảng đa hình.",
                    "examPriority": "CORE",
                    "keywords": ["static binding", "dynamic binding", "early binding", "late binding", "polymorphism", "field hiding"],
                    "lessonIds": ["it3100-les-08-polymorphism"],
                    "sourceRefs": [
                        sref(8, 18, "Bài 8: 2.1 Liên kết tĩnh (ví dụ static walk)"),
                        sref(8, 20, "Bài 8: 2.2 Liên kết động & 3. Đa hình"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(8, 2, "Bài 8: Đa hình"),
                sref(15, 18, "Tổng hợp Bài 8: Upcasting, Downcasting, Đa hình", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-09",
            "subjectId": SUBJECT_ID,
            "order": 9,
            "code": "CH9",
            "title": "Lập trình tổng quát",
            "summary": "Lập trình tổng quát (Generics từ Java 1.5), lớp và phương thức tổng quát, giới hạn kiểu (Bounded Type), Java Collections Framework (List, Set, Map, Iterator, Comparable/Comparator), và ký tự đại diện Wildcard (?, ? extends, ? super).",
            "examWeightPercent": 9,
            "estimatedMinutes": 55,
            "topics": [
                {
                    "id": "it3100-tp-generics-basics",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-09",
                    "order": 1,
                    "title": "Generics, Lớp/Phương thức tổng quát, Bounded Types & Type Erasure",
                    "summary": "Lợi ích an toàn kiểu tại compile-time so với dùng Object trước Java 5, quy ước đặt tên E/K/V/T/N, khai báo Generic Class & Generic Method, giới hạn kiểu <T extends ...> và cơ chế xóa kiểu (Type Erasure).",
                    "examPriority": "CORE",
                    "keywords": ["generics", "generic class", "generic method", "bounded type", "type erasure"],
                    "lessonIds": ["it3100-les-09-generics-collections"],
                    "sourceRefs": [
                        sref(9, 6, "Bài 9: 1. Giới thiệu lập trình tổng quát"),
                        sref(9, 12, "Bài 9: 2. Lớp & Phương thức tổng quát, Giới hạn kiểu"),
                    ],
                },
                {
                    "id": "it3100-tp-collections-framework",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-09",
                    "order": 2,
                    "title": "Java Collections Framework, Iterator & Comparator",
                    "summary": "So sánh Collection vs Array, hệ thống giao diện Collection (List, Set, SortedSet) và Map (SortedMap), các lớp thực thi ArrayList, LinkedList, HashSet, LinkedHashSet, TreeSet, HashMap, TreeMap, duyệt bằng Iterator và sắp xếp với Comparable/Comparator.",
                    "examPriority": "CORE",
                    "keywords": ["collections", "List", "Set", "Map", "ArrayList", "LinkedList", "HashSet", "HashMap", "Iterator", "Comparator", "Comparable"],
                    "lessonIds": ["it3100-les-09-generics-collections"],
                    "sourceRefs": [
                        sref(9, 24, "Bài 9: 3. Java Collections Framework & So sánh Array"),
                        sref(9, 33, "Bài 9: Set, List, Map & Các lớp thực thi"),
                        sref(9, 48, "Bài 9: Iterator và Comparator"),
                    ],
                },
                {
                    "id": "it3100-tp-generics-wildcards",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-09",
                    "order": 3,
                    "title": "Tính bất biến của Generics & Ký tự đại diện Wildcard",
                    "summary": "Tại sao ArrayList<Child> không là lớp con của ArrayList<Parent>, giải pháp Wildcard (?), hạn chế không thêm phần tử vào List<?>, Upper Bounded (? extends T) và Lower Bounded (? super T).",
                    "examPriority": "CORE",
                    "keywords": ["wildcard", "invariance", "? extends", "? super", "PECS"],
                    "lessonIds": ["it3100-les-09-generics-collections"],
                    "sourceRefs": [
                        sref(9, 57, "Bài 9: 4. Ký tự đại diện (Wildcard) & Bất biến"),
                        sref(9, 62, "Bài 9: Quy tắc ?, ? extends Type và ? super Type"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(9, 2, "Bài 9: Lập trình tổng quát"),
                sref(15, 20, "Tổng hợp Bài 9: Generics & Collections", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-10",
            "subjectId": SUBJECT_ID,
            "order": 10,
            "code": "CH10",
            "title": "Ngoại lệ và xử lý ngoại lệ",
            "summary": "Khái niệm ngoại lệ, cây phân cấp Throwable (Error, Checked Exception, Unchecked RuntimeException), khối try/catch/finally, quy tắc thứ tự nhiều catch, ủy nhiệm throws, tung ngoại lệ throw, ghi đè với ngoại lệ và ngoại lệ tự định nghĩa.",
            "examWeightPercent": 8,
            "estimatedMinutes": 45,
            "topics": [
                {
                    "id": "it3100-tp-exception-hierarchy",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-10",
                    "order": 1,
                    "title": "Khái niệm Ngoại lệ & Cây phân cấp Throwable",
                    "summary": "Phân biệt lỗi truyền thống và xử lý ngoại lệ hướng đối tượng, hệ thống kế thừa Object -> Throwable -> Error / Exception -> RuntimeException, Checked vs Unchecked Exception và các ngoại lệ Java hay gặp.",
                    "examPriority": "CORE",
                    "keywords": ["Throwable", "Error", "Exception", "RuntimeException", "checked exception", "unchecked exception"],
                    "lessonIds": ["it3100-les-10-exceptions"],
                    "sourceRefs": [
                        sref(10, 6, "Bài 10: 1. Ngoại lệ & 2.1 Mục đích"),
                        sref(10, 22, "Bài 10: 2.3.2 Cây phân cấp ngoại lệ (Throwable, Error, Exception)"),
                    ],
                },
                {
                    "id": "it3100-tp-try-catch-finally",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-10",
                    "order": 2,
                    "title": "Khối try / catch / finally & Thứ tự bắt ngoại lệ",
                    "summary": "Cú pháp try-catch lồng nhau, nhiều khối catch bắt buộc lớp con đặt trước lớp cha (tránh lỗi biên dịch unreachable catch), vai trò khối finally luôn thực thi và cơ chế lan truyền trên call stack.",
                    "examPriority": "CORE",
                    "keywords": ["try", "catch", "finally", "multiple catch", "propagation"],
                    "lessonIds": ["it3100-les-10-exceptions"],
                    "sourceRefs": [
                        sref(10, 18, "Bài 10: 2.3.1 Khối try/catch"),
                        sref(10, 30, "Bài 10: 2.3.4 Nhiều khối catch & 2.3.5 Khối finally"),
                    ],
                },
                {
                    "id": "it3100-tp-throw-throws-custom",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-10",
                    "order": 3,
                    "title": "Ủy nhiệm throws, Ném throw, Kế thừa ngoại lệ & Custom Exception",
                    "summary": "Phân biệt throw (ném đối tượng ngoại lệ) và throws (khai báo ủy nhiệm), quy tắc ghi đè phương thức không được ủy nhiệm ngoại lệ checked rộng hơn lớp cha, và tạo lớp ngoại lệ tự định nghĩa kế thừa Exception.",
                    "examPriority": "CORE",
                    "keywords": ["throw", "throws", "exception delegation", "override exception", "custom exception"],
                    "lessonIds": ["it3100-les-10-exceptions"],
                    "sourceRefs": [
                        sref(10, 41, "Bài 10: 3.1-3.2 Ủy nhiệm và lan truyền ngoại lệ"),
                        sref(10, 51, "Bài 10: 3.3 Kế thừa và ủy nhiệm ngoại lệ"),
                        sref(10, 55, "Bài 10: 4. Tạo ngoại lệ tự định nghĩa"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(10, 2, "Bài 10: Ngoại lệ và xử lý ngoại lệ"),
                sref(15, 25, "Tổng hợp Bài 10: Ngoại lệ và xử lý ngoại lệ", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-11",
            "subjectId": SUBJECT_ID,
            "order": 11,
            "code": "CH11",
            "title": "Lập trình giao diện GUI với JavaFX",
            "summary": "Lịch sử AWT/Swing/JavaFX, kiến trúc 3 thành phần (Stage, Scene, Scene Graph/Nodes), vòng đời Application (init/start/stop), UI Controls & Layout Panes, mô hình xử lý sự kiện 4 bước (Capturing Filter & Bubbling Handler) và FXML/SceneBuilder.",
            "examWeightPercent": 4,
            "estimatedMinutes": 40,
            "topics": [
                {
                    "id": "it3100-tp-javafx-architecture",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-11",
                    "order": 1,
                    "title": "Kiến trúc JavaFX (Stage, Scene, Scene Graph) & Vòng đời Application",
                    "summary": "So sánh AWT/Swing/JavaFX, cấu trúc Stage (cửa sổ) -> Scene -> Scene Graph (Root, Branch, Leaf Nodes), kế thừa javafx.application.Application, gọi launch() và 3 phương thức vòng đời init(), start(Stage), stop().",
                    "examPriority": "IMPORTANT",
                    "keywords": ["JavaFX", "Application", "Stage", "Scene", "Scene Graph", "Node", "init", "start", "stop"],
                    "lessonIds": ["it3100-les-11-javafx-gui"],
                    "sourceRefs": [
                        sref(11, 8, "Bài 11: Java APIs cho đồ họa (AWT, Swing, JavaFX)"),
                        sref(11, 26, "Bài 11: 3. Stage, Scene, Scene Graph và Nodes"),
                        sref(11, 34, "Bài 11: Vòng đời ứng dụng JavaFX & start()"),
                    ],
                },
                {
                    "id": "it3100-tp-javafx-layouts-controls",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-11",
                    "order": 2,
                    "title": "UI Controls & Layout Panes trong JavaFX",
                    "summary": "Nhóm thành phần giao diện (Layout, UI Controls, Shapes/Text) và đặc điểm từng Layout Pane: HBox, VBox, Group, FlowPane, GridPane và BorderPane (5 vùng Top/Bottom/Left/Right/Center).",
                    "examPriority": "SUPPORTING",
                    "keywords": ["HBox", "VBox", "FlowPane", "GridPane", "BorderPane", "Group", "UI Controls"],
                    "lessonIds": ["it3100-les-11-javafx-gui"],
                    "sourceRefs": [
                        sref(11, 50, "Bài 11: 4. JavaFX UI Controls"),
                        sref(11, 59, "Bài 11: 5. Layout Panes (HBox, Group, FlowPane, GridPane, BorderPane)"),
                    ],
                },
                {
                    "id": "it3100-tp-javafx-events-fxml",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-11",
                    "order": 3,
                    "title": "Mô hình Xử lý sự kiện 4 bước, FXML & SceneBuilder",
                    "summary": "Foreground vs Background events, lớp cơ sở Event, 4 bước xử lý (Target Selection -> Route Construction -> Event Capturing với Filter top-down -> Event Bubbling với Handler bottom-up), consume(), tách giao diện FXML và Controller (fx:controller, @FXML).",
                    "examPriority": "IMPORTANT",
                    "keywords": ["EventHandler", "EventFilter", "capturing", "bubbling", "consume", "FXML", "SceneBuilder", "fx:controller"],
                    "lessonIds": ["it3100-les-11-javafx-gui"],
                    "sourceRefs": [
                        sref(11, 71, "Bài 11: 6. Mô hình xử lý sự kiện & 4 bước"),
                        sref(11, 78, "Bài 11: Event Capturing (Filter) vs Event Bubbling (Handler)"),
                        sref(11, 91, "Bài 11: 7. SceneBuilder, FXML và Controller"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(11, 2, "Bài 11: Lập trình giao diện GUI với JavaFX"),
                sref(15, 27, "Tổng hợp Bài 11: JavaFX", "SUMMARY"),
            ],
        },
        {
            "id": "it3100-ch-12",
            "subjectId": SUBJECT_ID,
            "order": 12,
            "code": "CH12",
            "title": "Phân tích thiết kế hướng đối tượng và biểu đồ lớp",
            "summary": "Quy trình OOAD (OOA vs OOD, CRC Card, 5 bước thiết kế lớp), biểu diễn lớp chi tiết (visibility, classifier scope), các mối quan hệ giữa các lớp (Association, Aggregation, Composition, Dependency, Generalization, Realization), bội số (Multiplicity), ánh xạ UML sang Java và Thư viện Bẫy Java tổng hợp.",
            "examWeightPercent": 6,
            "estimatedMinutes": 55,
            "topics": [
                {
                    "id": "it3100-tp-ooad-class-diagram",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-12",
                    "order": 1,
                    "title": "Quy trình OOAD, CRC Card & Cấu trúc Lớp trong Biểu đồ lớp",
                    "summary": "Phân biệt OOA (What) vs OOD (How), thẻ CRC (Class-Responsibility-Collaborator), 5 bước thiết kế lớp, ký hiệu phạm vi truy cập (+ public, - private, # protected, ~ package) và phạm vi Classifier (gạch chân = static).",
                    "examPriority": "IMPORTANT",
                    "keywords": ["OOAD", "OOA", "OOD", "CRC card", "class diagram", "visibility", "classifier scope"],
                    "lessonIds": ["it3100-les-12-ooad-class-diagram"],
                    "sourceRefs": [
                        sref(12, 8, "Bài 12: Phương pháp OOAD (OOA vs OOD) & CRC Card"),
                        sref(12, 21, "Bài 12: Biểu diễn Lớp, Visibility & Classifier Scope"),
                    ],
                },
                {
                    "id": "it3100-tp-uml-class-relationships",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-12",
                    "order": 2,
                    "title": "Quan hệ Biểu đồ lớp, Bội số (Multiplicity) & Ánh xạ Java",
                    "summary": "Phân biệt Association (use-a), Aggregation (thoi rỗng — has-a độc lập vòng đời), Composition (thoi đặc — đồng nhất vòng đời), Dependency (nét đứt — tham số/biến cục bộ), Generalization (tam giác rỗng) và Realization; đọc bội số 1, 0..1, 0..*, 1..* và chuyển sang mã Java.",
                    "examPriority": "CORE",
                    "keywords": ["association", "aggregation", "composition", "dependency", "generalization", "realization", "multiplicity"],
                    "lessonIds": ["it3100-les-12-ooad-class-diagram"],
                    "sourceRefs": [
                        sref(12, 35, "Bài 12: Class Relationships & Multiplicity"),
                        sref(12, 45, "Bài 12: Association, Aggregation vs Composition (Java)"),
                        sref(12, 56, "Bài 12: Dependency & Generalization"),
                    ],
                },
                {
                    "id": "it3100-tp-java-traps-synthesis",
                    "subjectId": SUBJECT_ID,
                    "chapterId": "it3100-ch-12",
                    "order": 3,
                    "title": "Thư viện Bẫy Java & OOP cuối kỳ (Java Trap Library)",
                    "summary": "Tổng hợp hệ thống 17 nhóm bẫy Java/OOP thường xuất hiện trong đề thi cuối kỳ HUST IT3100: từ == vs equals, String Pool, static, constructor chaining, field hiding, dynamic dispatch đến generics erasure, exception catch order, JavaFX events và UML.",
                    "examPriority": "CORE",
                    "keywords": ["java traps", "compile error", "runtime exception", "output prediction", "exam review"],
                    "lessonIds": ["it3100-les-13-java-traps"],
                    "sourceRefs": [
                        sref(16, 34, "Bài tập luyện tập: Các bài bẫy Java kinh điển", "SUMMARY"),
                        sref(15, 2, "Tổng hợp lý thuyết cuối kỳ 12 bài IT3100", "SUMMARY"),
                    ],
                },
            ],
            "sourceRefs": [
                sref(12, 2, "Bài 12: Phân tích thiết kế hướng đối tượng và biểu đồ lớp"),
                sref(15, 29, "Tổng hợp Bài 12: Quan hệ giữa các lớp & Multiplicity", "SUMMARY"),
            ],
        },
    ]
    return chapters


# ============================================================================
# 2. LESSONS (12 Chapter Lessons + Lesson 13 Java Trap Library)
# ============================================================================


def build_lessons_part1() -> list[dict[str, Any]]:
    """Lessons 1 to 4 (CH1 - CH4)."""
    return [
        # ---------------- LESSON 1 ----------------
        {
            "id": "it3100-les-01-oop-overview",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-01",
            "topicId": "it3100-tp-oop-fundamentals",
            "order": 1,
            "title": "Bài 1: Tổng quan về Lập trình hướng đối tượng & Nền tảng Java",
            "summary": "Nắm vững bản chất công nghệ hướng đối tượng (OOT), phân biệt Đối tượng và Lớp, Gửi thông điệp và Gọi hàm, 5 đặc tính Alan Kay, 4 nguyên lý cốt lõi OOP và cơ chế biên dịch – thông dịch Bytecode trên JVM.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt chính xác **Đối tượng** (*Object*: trạng thái + hành vi) và **Lớp** (*Class*: bản thiết kế/khuôn mẫu sinh ra các đối tượng).",
                "So sánh được lập trình **hướng cấu trúc** (`Data Structures + Algorithms = Program`) với lập trình **hướng đối tượng** (`Objects + Messages = Program`).",
                "Giải thích sự khác nhau giữa **gửi thông điệp** (*message passing*) và **gọi hàm** (*function call*) cũng như **thông điệp** vs **phương thức**.",
                "Nêu đúng khái niệm và ví dụ của **4 nguyên lý cốt lõi OOP**: Trừu tượng hóa, Đóng gói, Kế thừa và Đa hình.",
                "Trình bày mô hình dịch hai giai đoạn của Java (`.java` → `javac` → `.class` Bytecode → `JVM`) và phân biệt `JDK`, `JRE`, `JVM`.",
            ],
            "foundations": [
                "Theo `Bài 1` (tr. 12–16), mọi thực thể trong thế giới thực đều có **trạng thái** (*state* — tập giá trị thuộc tính tại một thời điểm) và **hành vi** (*behavior* — cách đáp trả thông điệp từ bên ngoài).",
                "Alan Kay tổng kết **5 đặc tính** của lập trình hướng đối tượng (tr. 21): (1) Tất cả đều là đối tượng; (2) Chương trình là tập hợp các đối tượng tương tác với nhau; (3) Mỗi đối tượng có bộ nhớ riêng cho dữ liệu độc lập của mình; (4) Mọi đối tượng đều thuộc một lớp đặc trưng; (5) Mọi đối tượng cùng một lớp chia sẻ tập hành vi giống nhau.",
                "Ngôn ngữ Java (Sun Microsystems, 1995; nay thuộc Oracle) kết hợp **biên dịch** mã nguồn `.java` sang mã trung gian **Bytecode** (`.class`) và **thông dịch/JIT** trên **Máy ảo Java (JVM)** giúp đạt tính kiến trúc trung lập (*Write Once, Run Anywhere* — tr. 34–36).",
            ],
            "definitions": [
                {
                    "term": "Đối tượng (Object)",
                    "definition": "Một thực thể cụ thể (instance) được tạo ra từ một lớp, chiếm vùng nhớ riêng để lưu **trạng thái** (các biến thể hiện) và cung cấp **hành vi** (các phương thức đáp trả thông điệp).",
                    "note": "Trong thế giới thực: chiếc xe đạp cụ thể đang chạy ở số 3, tốc độ 18 km/h (`Bài 1`, tr. 12–16).",
                },
                {
                    "term": "Lớp (Class)",
                    "definition": "Bản thiết kế (*blueprint*) hay khuôn mẫu (*prototype*) mô tả chung các thuộc tính và phương thức cho tập hợp các đối tượng cùng loại.",
                    "note": "Lớp không phải đối tượng cụ thể; từ một lớp `Bike` có thể khởi tạo vô số đối tượng xe đạp khác nhau.",
                },
                {
                    "term": "Thông điệp (Message) vs Phương thức (Method)",
                    "definition": "**Thông điệp** là yêu cầu dịch vụ gửi từ đối tượng này đến đối tượng khác (không chứa mã thực thi). **Phương thức** là đoạn mã cụ thể cài đặt bên trong lớp nhận để đáp ứng thông điệp đó.",
                    "note": "Cùng một thông điệp gửi tới hai đối tượng thuộc các lớp khác nhau có thể kích hoạt hai phương thức cài đặt khác nhau (`Bài 1`, tr. 19–20).",
                },
                {
                    "term": "4 nguyên lý cốt lõi OOP",
                    "definition": "(1) **Trừu tượng hóa** (*Abstraction*): giữ lại đặc trưng thiết yếu theo góc nhìn bài toán; (2) **Đóng gói** (*Encapsulation*): gom dữ liệu & hành vi, che giấu chi tiết cài đặt; (3) **Kế thừa** (*Inheritance*): phân cấp lớp cha–con để tái sử dụng; (4) **Đa hình** (*Polymorphism*): một tên gọi, nhiều hình thức thực thi.",
                },
                {
                    "term": "JDK, JRE và JVM",
                    "definition": "**JVM** (*Java Virtual Machine*): máy ảo thực thi Bytecode `.class` phụ thuộc hệ điều hành; **JRE** (*Java Runtime Environment*): `JVM` + thư viện lớp chuẩn để chạy ứng dụng Java; **JDK** (*Java Development Kit*): `JRE` + công cụ phát triển (`javac`, `javadoc`, debugger).",
                    "note": "Quan hệ bao hàm: `JVM ⊂ JRE ⊂ JDK` (`Bài 1`, tr. 31–36).",
                },
                {
                    "term": "Bytecode (.class)",
                    "definition": "Mã trung gian độc lập kiến trúc phần cứng do trình biên dịch `javac` tạo ra từ tệp mã nguồn `.java`, được JVM thông dịch hoặc biên dịch JIT tại thời điểm chạy.",
                },
            ],
            "keyPoints": [
                "Lập trình hướng cấu trúc tách rời dữ liệu và hàm (`Data structures + Algorithms = Program`); OOP gắn kết dữ liệu với hành vi thành đối tượng (`Objects + Messages = Program`).",
                "Khác với lời gọi hàm truyền thống (1 tên gắn cố định 1 đoạn mã), gửi thông điệp cho phép đối tượng nhận tự quyết định cách thực thi phù hợp (nền tảng của đa hình).",
                "3 ấn bản Java kinh điển theo slide (tr. 32): **Java SE** (Standard Edition — nền tảng desktop/core), **Java EE** (Enterprise Edition — web/doanh nghiệp), **Java ME** (Micro Edition — thiết bị nhúng/di động nhỏ).",
                "Java loại bỏ con trỏ tường minh (pointer arithmetic) và tự động thu gom rác (**Garbage Collection**) để tăng độ mạnh mẽ (*Robust*) và bảo mật (*Secure* — tr. 38–39).",
                "Mỗi tệp `.java` chứa lớp `public` phải có tên tệp **trùng khớp chính xác** (phân biệt hoa/thường) với tên lớp `public` đó; điểm bắt đầu chương trình là `public static void main(String[] args)`.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Khai báo lớp Bike và khởi tạo hai đối tượng độc lập",
                    "context": "Minh họa sự khác biệt giữa bản thiết kế lớp `Bike` và hai đối tượng thể hiện có trạng thái riêng (`Bài 1`, tr. 16–17).",
                    "analysis": "`bike1` và `bike2` chia sẻ cùng cấu trúc lớp `Bike`, nhưng mỗi đối tượng sở hữu giá trị `speed` và `gear` độc lập trong bộ nhớ Heap. Thay đổi tốc độ của `bike1` không ảnh hưởng `bike2`.",
                    "takeaway": "Lớp là khuôn mẫu chung; đối tượng là thể hiện cụ thể có trạng thái riêng.",
                    "codeBlock": jcode(
                        """
public class Bike {
    private int speed = 0;
    private int gear = 1;

    public void changeGear(int newGear) {
        gear = newGear;
    }

    public void speedUp(int increment) {
        speed += increment;
    }

    public void printStates() {
        System.out.println("speed=" + speed + ", gear=" + gear);
    }

    public static void main(String[] args) {
        Bike bike1 = new Bike();
        Bike bike2 = new Bike();
        bike1.changeGear(2);
        bike1.speedUp(15);
        bike2.changeGear(3);
        bike2.speedUp(25);
        bike1.printStates(); // speed=15, gear=2
        bike2.printStates(); // speed=25, gear=3
    }
}
                        """,
                        "Minh họa Lớp Bike và 2 Đối tượng có trạng thái độc lập",
                        "Bike.java",
                    ),
                },
                {
                    "title": "Quy trình biên dịch và chạy HelloWorld trong Java",
                    "context": "Tệp nguồn `HelloWorld.java` được biên dịch thành Bytecode bằng `javac` và chạy trên JVM bằng `java` (`Bài 1`, tr. 35, 46).",
                    "analysis": "Bước 1: `javac HelloWorld.java` sinh ra tệp `HelloWorld.class` chứa Bytecode độc lập phần cứng. Bước 2: `java HelloWorld` khởi chạy JVM (chú ý KHÔNG viết đuôi `.class` khi chạy lệnh `java`).",
                    "takeaway": "JVM không chạy trực tiếp tệp `.java`; mã nguồn phải được `javac` biên dịch sang Bytecode `.class` trước.",
                    "codeBlock": jcode(
                        """
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chao IT3100 OOP!");
    }
}
// Bien dich: javac HelloWorld.java  -> tao HelloWorld.class (Bytecode)
// Thuc thi:  java HelloWorld        -> JVM nap va chay main()
                        """,
                        "Chương trình Java đầu tiên và luồng biên dịch Bytecode",
                        "HelloWorld.java",
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết vòng đời thực thi tệp Java trên nhiều hệ điều hành",
                    "problem": "Một sinh viên viết tệp `App.java` trên Windows, biên dịch thành `App.class` rồi gửi tệp `.class` sang máy macOS có cài JRE. Chương trình có chạy được không? Cần bước nào?",
                    "steps": [
                        "Trên Windows, `javac App.java` biên dịch mã nguồn thành Bytecode chuẩn JVM lưu trong `App.class` (không phải mã máy x86).",
                        "Tệp `App.class` có định dạng độc lập nền tảng (*architecture-neutral*).",
                        "Trên macOS, JRE cung cấp JVM phiên bản macOS để nạp và thông dịch/JIT tệp `App.class` sang lệnh máy tương ứng.",
                        "Không cần biên dịch lại từ `App.java`, nhưng **bắt buộc** máy đích phải cài JRE/JVM tương thích phiên bản.",
                    ],
                    "result": "**Chạy được trực tiếp** bằng lệnh `java App` mà không cần biên dịch lại (nguyên lý *Write Once, Run Anywhere*).",
                    "note": "Bẫy thi: **JVM** là thành phần *phụ thuộc hệ điều hành* (JVM cho Windows khác JVM cho macOS), còn **Bytecode** mới là thứ *độc lập hệ điều hành*!",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Lập trình hướng cấu trúc và Lập trình hướng đối tượng (Bài 1, tr. 22)",
                    "headers": ["Tiêu chí", "Hướng cấu trúc (Structured)", "Hướng đối tượng (OOP)"],
                    "rows": [
                        ["Công thức tư duy", "Data Structures + Algorithms = Program", "Objects + Messages = Program"],
                        ["Đơn vị tổ chức chính", "Hàm / Thủ tục (Functions/Procedures)", "Lớp và Đối tượng (Classes & Objects)"],
                        ["Quan hệ dữ liệu – hàm", "Tách rời; dữ liệu toàn cục dễ bị thay đổi ngoài ý muốn", "Gắn kết và đóng gói chặt trong đối tượng"],
                        ["Tái sử dụng & mở rộng", "Tái sử dụng mức hàm; khó mở rộng hệ thống lớn", "Kế thừa, Kết tập, Đa hình giúp mở rộng linh hoạt"],
                    ],
                },
                {
                    "title": "So sánh JDK, JRE và JVM",
                    "headers": ["Thành phần", "Vai trò chính", "Bao gồm những gì?"],
                    "rows": [
                        ["JVM", "Thực thi Bytecode (.class) trên OS đích", "ClassLoader, Bytecode Verifier, Execution Engine, GC"],
                        ["JRE", "Môi trường chạy ứng dụng Java cho người dùng cuối", "JVM + Thư viện lớp chuẩn (Java API)"],
                        ["JDK", "Bộ công cụ phát triển cho lập trình viên", "JRE + Trình biên dịch `javac`, `javadoc`, `jdb`"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nhầm lẫn cho rằng **JVM** độc lập nền tảng — thực tế **Bytecode** mới độc lập nền tảng, còn mỗi hệ điều hành cần bộ cài **JVM** riêng.",
                "Cho rằng Java là ngôn ngữ *thuần biên dịch* giống C/C++ hoặc *thuần thông dịch* — chính xác Java dùng **cả biên dịch** (sang Bytecode) **và thông dịch/JIT** (trên JVM).",
                "Đánh đồng **Lớp** với **Đối tượng** — Lớp chỉ là bản thiết kế (không chiếm bộ nhớ cho trạng thái từng thể hiện cho đến khi dùng `new`).",
                "Gọi lệnh `java HelloWorld.class` (có đuôi `.class`) gây lỗi `ClassNotFoundException` — lệnh đúng là `java HelloWorld`.",
            ],
            "mcqTraps": [
                "**Bẫy Java là OOP thuần túy?** Java có 8 kiểu nguyên thủy (`int`, `double`, `boolean`, ...) không phải đối tượng, nên Java là ngôn ngữ OOP mạnh nhưng **không thuần đối tượng 100%** (khác Smalltalk).",
                "**Bẫy Thông điệp vs Phương thức:** Thông điệp là *yêu cầu dịch vụ* (không chứa mã), còn phương thức là *đoạn mã thực thi* đáp ứng yêu cầu đó.",
                "**Bẫy Alan Kay:** Đề hay hỏi phát biểu nào KHÔNG thuộc 5 đặc tính OOP của Alan Kay — chú ý mỗi đối tượng có **bộ nhớ dữ liệu độc lập riêng**, không dùng chung dữ liệu instance.",
                "**Bẫy tên file public class:** Một file `.java` có thể chứa nhiều lớp không phải `public`, nhưng tối đa chỉ có **1 lớp `public`** và tên file phải trùng tên lớp `public` đó.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(1, 12, "Bài 1: Đối tượng, trạng thái và hành vi"),
                sref(1, 19, "Bài 1: Gọi hàm vs Gửi thông điệp"),
                sref(1, 21, "Bài 1: Đặc tính OOP & Cấu trúc vs HĐT"),
                sref(1, 24, "Bài 1: 4 nguyên lý cơ bản OOP"),
                sref(1, 31, "Bài 1: Nền tảng Java & Mô hình dịch"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-01", "topicId": "it3100-tp-oop-fundamentals"},
            "estimatedMinutes": 35,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 2 ----------------
        {
            "id": "it3100-les-02-java-basics-uml",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-02",
            "topicId": "it3100-tp-java-syntax-types",
            "order": 2,
            "title": "Bài 2: Cú pháp Java cơ bản, Mảng và Giới thiệu UML",
            "summary": "Thành thạo quy tắc định danh, 8 kiểu dữ liệu nguyên thủy và miền giá trị, chuyển đổi kiểu & nâng bậc số học, toán tử (chia nguyên, ++i/i++, đoản mạch), cấu trúc điều khiển, mảng 1D/2D và phân loại biểu đồ UML.",
            "examPriority": "CORE",
            "objectives": [
                "Xác định đúng định danh hợp lệ/không hợp lệ và quy ước đặt tên chuẩn Java (*CamelCase*, `UPPER_SNAKE_CASE`).",
                "Nắm vững kích thước, giá trị mặc định và miền giá trị của **8 kiểu dữ liệu nguyên thủy** (`byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean`).",
                "Phân biệt chuyển đổi kiểu tự động (**widening**) vs ép kiểu tường minh (**narrowing**) và phát hiện lỗi **numeric promotion** (`short + short → int`).",
                "Dự đoán chính xác kết quả các biểu thức chứa chia nguyên `/`, tiền tố/hậu tố `++`/`--`, logic đoản mạch `&&`/`||` và lệnh `switch` thiếu `break`.",
                "Khai báo, khởi tạo và truy cập an toàn mảng 1 chiều và mảng 2 chiều (mảng lởm chởm / *jagged array*).",
                "Phân biệt **Biểu đồ cấu trúc** (*Structural*) và **Biểu đồ hành vi** (*Behavioral*) trong UML.",
            ],
            "foundations": [
                "Java là ngôn ngữ **định kiểu chặt** (*strongly typed*): mọi biến phải khai báo kiểu trước khi dùng; không thể dùng số nguyên `int` (như `0`/`1` trong C) thay cho `boolean` trong điều kiện `if`/`while` (`Bài 2`, tr. 26, 32).",
                "Định danh Java chỉ gồm chữ cái Unicode, chữ số `0–9`, dấu gạch dưới `_` và ký hiệu `$`, **không được bắt đầu bằng chữ số**, phân biệt hoa/thường và không trùng từ khóa Java (`Bài 2`, tr. 9–11).",
                "Hằng số nguyên mặc định có kiểu `int` (cần hậu tố `L` cho `long`), hằng số thực mặc định có kiểu `double` (cần hậu tố `f`/`F` cho `float`); số bắt đầu bằng `0` là hệ bát phân (**Octal**, ví dụ `032` = $3\\times 8 + 2 = 26_{10}$), bắt đầu bằng `0x` là hệ thập lục phân (**Hex** — tr. 28–29).",
                "Mọi biểu thức số học trên `byte`, `short`, `char` đều tự động được **nâng kiểu lên `int`** trước khi tính toán (`Bài 2`, tr. 35).",
                "UML (*Unified Modeling Language*, hợp nhất từ Booch, Rumbaugh OMT, Jacobson OOSE năm 1994–1997) là ngôn ngữ mô hình hóa trực quan độc lập ngôn ngữ lập trình, chia biểu đồ thành 2 nhóm lớn: **Cấu trúc tĩnh** và **Hành vi động** (`Bài 2`, tr. 83–91).",
            ],
            "definitions": [
                {
                    "term": "8 kiểu dữ liệu nguyên thủy (Primitive Types)",
                    "definition": "Gồm 4 kiểu số nguyên có dấu (`byte` 8-bit, `short` 16-bit, `int` 32-bit, `long` 64-bit), 2 kiểu dấu phẩy động (`float` 32-bit, `double` 64-bit), 1 kiểu ký tự Unicode không dấu (`char` 16-bit: `0..65535`) và 1 kiểu logic (`boolean`: chỉ `true`/`false`).",
                    "note": "`String` KHÔNG phải kiểu nguyên thủy — `String` là một **lớp** (kiểu tham chiếu).",
                },
                {
                    "term": "Widening vs Narrowing Casting",
                    "definition": "**Widening** (tự động, không mất dữ liệu): `byte → short → int → long → float → double` (và `char → int`). **Narrowing** (bắt buộc ép kiểu tường minh `(type)`): chiều ngược lại, có thể làm mất phần thập phân hoặc tràn bit.",
                    "note": "Lưu ý `char` (không dấu `0..65535`) và `short` (có dấu `-32768..32767`) KHÔNG tự động chuyển đổi cho nhau!",
                },
                {
                    "term": "Toán tử logic đoản mạch (&&, ||)",
                    "definition": "`A && B` dừng ngay và trả về `false` nếu `A` sai (không đánh giá `B`). `A || B` dừng ngay và trả về `true` nếu `A` đúng (không đánh giá `B`). Khác với `&` và `|` luôn đánh giá cả hai vế.",
                },
                {
                    "term": "Mảng trong Java (Array)",
                    "definition": "Đối tượng lưu tập hữu hạn các phần tử cùng kiểu liền kề nhau, **kích thước cố định** sau khi cấp phát bằng `new`, chỉ số từ `0` đến `arr.length - 1`. Mảng 2 chiều thực chất là **mảng của các mảng** (các hàng có thể khác độ dài).",
                    "note": "Lấy độ dài mảng dùng thuộc tính `arr.length` (KHÔNG có `()`), khác `str.length()` của `String` và `list.size()` của `Collection`.",
                },
                {
                    "term": "Biểu đồ cấu trúc vs Biểu đồ hành vi (UML)",
                    "definition": "**Biểu đồ cấu trúc** mô tả thành phần tĩnh, bền vững của hệ thống (*Class, Object, Package, Component, Deployment*). **Biểu đồ hành vi** mô tả tương tác và luồng thực thi động (*Use Case, Activity, State Machine, Sequence, Communication*).",
                },
            ],
            "keyPoints": [
                "Phép chia hai số nguyên (`10 / 3`) trong Java luôn cho kết quả số nguyên (`3`), dù sau đó gán vào `double` (`double d = 10 / 3;` → `3.0`). Muốn chia thực phải ép ít nhất 1 toán hạng: `10.0 / 3` hoặc `(double) 10 / 3` (`Bài 2`, tr. 40).",
                "Lỗi biên dịch kinh điển: `short i = 6, j = 7; i = i + j;` **KHÔNG biên dịch được** vì `i + j` bị nâng lên kiểu `int`! Phải viết `i = (short)(i + j);` hoặc dùng toán tử gán kép `i += j;` (tự ép kiểu ngầm định).",
                "Tương tự, `float f = 3.14;` gây **lỗi biên dịch** vì `3.14` là hằng `double`; phải viết `float f = 3.14f;`.",
                "Biến cục bộ (*local variable*) bên trong phương thức **không có giá trị mặc định** — phải khởi tạo trước khi đọc, nếu không trình biên dịch báo lỗi. Ngược lại, thuộc tính lớp và phần tử mảng được JVM khởi tạo mặc định (`0`, `0.0`, `false`, `'\\u0000'`, `null`).",
                "Trong `switch-case`, nếu một nhánh `case` thiếu `break`, luồng điều khiển sẽ **trượt xuống (fall-through)** thực thi liên tiếp các nhánh bên dưới cho tới khi gặp `break` hoặc hết khối `switch`.",
                "`switch` trong Java hỗ trợ `byte`, `short`, `char`, `int`, `enum`, `String` (từ Java 7) — **KHÔNG** hỗ trợ `long`, `float`, `double`, `boolean`.",
                "Toán tử gán `=` trả về giá trị vừa gán (`System.out.println(i = 5);` in ra `5`), còn `==` là so sánh bằng.",
            ],
            "formulas": [
                {
                    "name": "Miền giá trị số nguyên có dấu n-bit (bù hai)",
                    "latex": "\\left[-2^{n-1},\\; 2^{n-1} - 1\\right]",
                    "variables": [
                        {"symbol": "n", "meaning": "Số bit của kiểu số nguyên (`byte`: 8, `short`: 16, `int`: 32, `long`: 64)"},
                    ],
                    "conditions": "Ví dụ `byte` ($n=8$): $[-128, 127]$; `short` ($n=16$): $[-32768, 32767]$ (`Bài 2`, tr. 23).",
                }
            ],
            "examples": [
                {
                    "title": "Bẫy Numeric Promotion, chia nguyên và ép kiểu",
                    "context": "Tổng hợp các biểu thức số học dễ gây lỗi biên dịch hoặc sai kết quả trong đề thi IT3100 (`Bài 2`, tr. 34–35, 40).",
                    "analysis": "Dòng `short c = (short) (a + b)` bắt buộc phải ép kiểu vì `a + b` sinh ra `int`, trong khi `a += b` hợp lệ do toán tử gán kép tự ép kiểu ngầm. `10 / 3` thực hiện phép chia nguyên ra `3` trước khi gán thành `3.0`.",
                    "takeaway": "Luôn kiểm tra kiểu biểu thức vế phải TRƯỚC khi xét kiểu biến nhận ở vế trái.",
                    "codeBlock": jcode(
                        """
public class CastingAndOperatorsDemo {
    public static void main(String[] args) {
        short a = 6, b = 7;
        // short bad = a + b; // LOI BIEN DICH: int khong tu ep ve short!
        short c = (short) (a + b); // 13
        a += b;                    // hop le: tu dong ep kieu ngam dinh -> a = 13

        double d1 = 10 / 3;        // 3.0 (chia nguyen truoc, widening sau)
        double d2 = (double) 10 / 3; // 3.3333333333333335

        int oct = 032;             // He 8: 3*8 + 2 = 26
        System.out.println("c=" + c + ", a=" + a + ", d1=" + d1 + ", oct=" + oct);
    }
}
                        """,
                        "Minh họa Numeric Promotion, chia nguyên và hằng hệ 8",
                        "CastingAndOperatorsDemo.java",
                        [4, 5, 8],
                    ),
                },
                {
                    "title": "Mảng 2 chiều lởm chởm (Jagged Array) và thuộc tính .length",
                    "context": "Trong Java, mảng 2 chiều được tổ chức như mảng gồm các tham chiếu tới các mảng hàng độc lập (`Bài 2`, tr. 71–74).",
                    "analysis": "`grid.length` trả về số hàng (`2`), còn `grid[r].length` trả về độ dài riêng của từng hàng (`3` và `2`). Khởi tạo mảng con khác kích thước hoàn toàn hợp lệ.",
                    "takeaway": "Duyệt mảng 2 chiều an toàn luôn dùng `grid[i].length` cho vòng lặp trong.",
                    "codeBlock": jcode(
                        """
public class JaggedArrayDemo {
    public static void main(String[] args) {
        int[][] grid = new int[2][];
        grid[0] = new int[] { 10, 20, 30 };
        grid[1] = new int[] { 40, 50 };

        for (int i = 0; i < grid.length; i++) {
            for (int j = 0; j < grid[i].length; j++) {
                System.out.print(grid[i][j] + " ");
            }
            System.out.println();
        }
    }
}
                        """,
                        "Mảng 2 chiều có số cột mỗi hàng khác nhau (Jagged Array)",
                        "JaggedArrayDemo.java",
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết biểu thức tiền tố/hậu tố và đoản mạch logic",
                    "problem": "Cho `int x = 5, y = 10; boolean res = (x++ > 5) && (++y > 10);`. Xác định giá trị của `x`, `y` và `res` sau lệnh trên.",
                    "steps": [
                        "Đánh giá vế trái `(x++ > 5)`: toán tử hậu tố `x++` lấy giá trị hiện tại `5` để so sánh `5 > 5` → `false`, sau đó mới tăng `x` từ `5` lên `6`.",
                        "Vì toán tử `&&` là logic đoản mạch (*short-circuit*) và vế trái đã là `false`, Java **bỏ qua hoàn toàn** vế phải `(++y > 10)`.",
                        "Do vế phải không chạy, `++y` không được thực thi nên `y` giữ nguyên giá trị `10`.",
                        "Biến `res` nhận kết quả `false`.",
                    ],
                    "result": "`x = 6`, `y = 10`, `res = false`.",
                    "note": "Nếu thay `&&` bằng `&` (không đoản mạch), vế phải vẫn chạy và `y` sẽ tăng thành `11`!",
                }
            ],
            "comparisonTables": [
                {
                    "title": "Bảng tóm tắt 8 kiểu dữ liệu nguyên thủy trong Java (Bài 2, tr. 22–26)",
                    "headers": ["Kiểu", "Kích thước", "Giá trị mặc định (field)", "Miền giá trị / Lưu ý"],
                    "rows": [
                        ["`byte`", "8 bit (1 byte)", "`0`", "`-128` đến `127`"],
                        ["`short`", "16 bit (2 byte)", "`0`", "`-32,768` đến `32,767`"],
                        ["`int`", "32 bit (4 byte)", "`0`", "`-2^31` đến `2^31 - 1` (kiểu hằng nguyên mặc định)"],
                        ["`long`", "64 bit (8 byte)", "`0L`", "`-2^63` đến `2^63 - 1` (dùng hậu tố `L`)"],
                        ["`float`", "32 bit (4 byte)", "`0.0f`", "IEEE 754 đơn (bắt buộc hậu tố `f`/`F`)"],
                        ["`double`", "64 bit (8 byte)", "`0.0d`", "IEEE 754 kép (kiểu hằng thực mặc định)"],
                        ["`char`", "16 bit (2 byte)", "`'\\u0000'`", "Unicode không dấu `0` đến `65,535`"],
                        ["`boolean`", "JVM-dependent", "`false`", "Chỉ `true` hoặc `false` (không ép sang `int`)"],
                    ],
                },
                {
                    "title": "Phân loại các biểu đồ UML cơ bản (Bài 2, tr. 89–97)",
                    "headers": ["Nhóm biểu đồ", "Mục đích", "Các biểu đồ tiêu biểu"],
                    "rows": [
                        ["Biểu đồ cấu trúc (Structural)", "Mô tả kiến trúc tĩnh, các thực thể và quan hệ bền vững", "Class Diagram, Object Diagram, Package, Component, Deployment"],
                        ["Biểu đồ hành vi (Behavioral)", "Mô tả luồng xử lý, trạng thái và tương tác theo thời gian", "Use Case, Activity, State Machine, Sequence, Communication"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Viết `float x = 2.5;` mà quên hậu tố `f` → lỗi biên dịch `possible lossy conversion from double to float`.",
                "Viết `byte b = 7; b = b + 1;` → lỗi biên dịch vì `b + 1` là `int` (nhưng `b += 1;` hoặc `b++;` lại hợp lệ!).",
                "Đặt điều kiện `if (x = 5)` hoặc `if (1)` như trong C/C++ → lỗi biên dịch vì Java chỉ chấp nhận biểu thức kiểu `boolean`.",
                "Nhầm `arr.length` (thuộc tính của mảng) thành `arr.length()` (phương thức của `String`).",
                "Quên `break;` trong `switch-case` khiến chương trình chạy xuyên qua các nhánh `case` kế tiếp.",
            ],
            "mcqTraps": [
                "**Bẫy định danh hợp lệ:** `$abc`, `_123`, `a_b$1` đều **HỢP LỆ** trong Java; `1abc`, `my-var`, `class`, `goto`, `const` (từ khóa dự trữ) là **KHÔNG hợp lệ**.",
                "**Bẫy hằng hệ 8 (Octal):** `int x = 010;` có giá trị là **`8`** (không phải `10`); `int y = 08;` gây **lỗi biên dịch** vì chữ số `8` không tồn tại trong hệ bát phân!",
                "**Bẫy `boolean` với `=`:** `boolean b = false; if (b = true)` **BIÊN DỊCH ĐƯỢC** và nhánh `if` chạy vì phép gán `b = true` trả về giá trị `boolean` là `true`!",
                "**Bẫy `char` arithmetic:** `'a' + 1` có kiểu `int` (giá trị `98`), còn `System.out.println(\"\" + 'a' + 1)` in ra `\"a1\"` do nối chuỗi từ trái sang phải.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(2, 9, "Bài 2: Định danh, từ khóa, chú thích"),
                sref(2, 22, "Bài 2: 8 kiểu nguyên thủy, literal & casting"),
                sref(2, 37, "Bài 2: Toán tử & Cấu trúc điều khiển"),
                sref(2, 66, "Bài 2: Mảng 1 chiều & 2 chiều"),
                sref(2, 83, "Bài 2: Giới thiệu UML & Phân loại biểu đồ"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-02", "topicId": "it3100-tp-java-syntax-types"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 3 ----------------
        {
            "id": "it3100-les-03-abstraction-encapsulation",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-03",
            "topicId": "it3100-tp-abstraction-class",
            "order": 3,
            "title": "Bài 3: Trừu tượng hóa và Đóng gói",
            "summary": "Hiểu sâu bản chất trừu tượng hóa dữ liệu/điều khiển, cách thiết kế lớp và chữ ký phương thức, nguyên lý đóng gói và che giấu dữ liệu với 4 chỉ định truy cập, vai trò kiểm chứng của getter/setter và cách vẽ lớp/đối tượng/gói trong UML.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt **trừu tượng hóa điều khiển** (ẩn chi tiết thuật toán trong hàm/phương thức) và **trừu tượng hóa dữ liệu** (mô hình hóa đặc trưng thiết yếu của thực thể thành lớp).",
                "Xác định đúng **chữ ký phương thức** (*method signature*) và quy tắc lệnh `return` trong Java.",
                "Giải thích cơ chế **đóng gói** (*Encapsulation*) với 2 khung nhìn (bên trong vs bên ngoài) và kỹ thuật **che giấu dữ liệu** (*information hiding*).",
                "Áp dụng chính xác phạm vi truy cập của `public`, `protected`, `default` (không ghi từ khóa) và `private` cho lớp và thành viên.",
                "Viết phương thức `getter`/`setter` chuẩn có kiểm tra tính hợp lệ dữ liệu đầu vào và biểu diễn đúng Class, Object, Package trong UML.",
            ],
            "foundations": [
                "Trừu tượng hóa phụ thuộc mạnh vào **góc nhìn bài toán** (`Bài 3`, tr. 9–11): cùng một chiếc điện thoại, ứng dụng bán hàng quan tâm giá bán, hãng sản xuất, bảo hành; còn ứng dụng sửa chữa quan tâm mã linh kiện, lịch sử lỗi.",
                "Mỗi phương thức trong lớp có một **chữ ký (signature)** gồm **tên phương thức + danh sách số lượng và kiểu các tham số** (`Bài 3`, tr. 24). Kiểu trả về và chỉ định truy cập **KHÔNG** thuộc chữ ký phương thức.",
                "Sau khi đóng gói (`Bài 3`, tr. 37–38), đối tượng cung cấp hai khung nhìn: **khung nhìn bên ngoài** (giao diện các dịch vụ công khai `public` mà client gọi) và **khung nhìn bên trong** (dữ liệu `private` và chi tiết cài đặt được che giấu).",
                "Phương thức `get` (truy vấn) không nên làm thay đổi trạng thái đối tượng; phương thức `set` (thiết lập) giúp **kiểm soát tính hợp lệ** (*validation*) trước khi gán vào thuộc tính `private` (`Bài 3`, tr. 40–41).",
            ],
            "definitions": [
                {
                    "term": "Trừu tượng hóa dữ liệu (Data Abstraction)",
                    "definition": "Cách nhìn nhận và biểu diễn thực thể bằng việc giữ lại các thuộc tính và hành vi thiết yếu liên quan tới bài toán, loại bỏ các chi tiết không cần thiết.",
                },
                {
                    "term": "Chữ ký phương thức (Method Signature)",
                    "definition": "Gồm **tên phương thức** và **danh sách kiểu (cùng thứ tự, số lượng) các tham số**. Trình biên dịch dùng chữ ký để phân biệt các phương thức trong cùng lớp.",
                    "note": "Kiểu trả về (`int`, `void`, ...) và tên biến tham số KHÔNG nằm trong chữ ký phương thức.",
                },
                {
                    "term": "Đóng gói (Encapsulation) & Che giấu dữ liệu",
                    "definition": "Gom thuộc tính (dữ liệu) và phương thức (hành vi) vào một đơn vị duy nhất là lớp, đồng thời ẩn dữ liệu bằng `private` và chỉ cho phép tương tác qua giao diện `public` (`getter`/`setter`).",
                },
                {
                    "term": "4 Chỉ định truy cập (Access Modifiers)",
                    "definition": "`public` (mọi nơi), `protected` (cùng lớp, cùng gói, lớp con khác gói), `default`/không ghi (chỉ cùng lớp & cùng gói), `private` (chỉ trong chính lớp khai báo).",
                    "note": "Lớp ngoài cùng (*top-level class*) chỉ được dùng `public` hoặc `default` — KHÔNG được khai báo `private` hay `protected`!",
                },
                {
                    "term": "Package (Gói)",
                    "definition": "Cơ chế gom nhóm các lớp có liên quan thành không gian tên (tương ứng cấu trúc thư mục), tránh xung đột tên lớp và hỗ trợ kiểm soát truy cập mức gói (`default`/`protected`).",
                },
            ],
            "keyPoints": [
                "Một lớp khai báo `public` phải đặt trong file cùng tên; dòng `package ...;` (nếu có) phải là **câu lệnh không phải chú thích đầu tiên** của file, đứng trước mọi câu lệnh `import`.",
                "Gói `java.lang` (chứa `String`, `Object`, `Math`, `System`, Wrapper) được Java **tự động import ngầm** vào mọi chương trình.",
                "Trong phương thức có kiểu trả về khác `void`, mọi nhánh thực thi đều phải kết thúc bằng lệnh `return` có giá trị tương thích; trong phương thức `void`, có thể dùng `return;` không giá trị để thoát sớm.",
                "Biểu diễn UML (`Bài 3`, tr. 31–33): Lớp là hình chữ nhật 3 ngăn (Tên lớp / Thuộc tính / Phương thức); Đối tượng ghi `tenDoiTuong:TenLop` (hoặc `:TenLop` nếu ẩn danh) kèm giá trị thuộc tính cụ thể.",
                "Bẫy đóng gói quan trọng: nếu `getter` trả trực tiếp tham chiếu tới một thuộc tính khả biến (như mảng hoặc `Date`) mà không sao chép phòng thủ, bên ngoài vẫn có thể sửa đổi trạng thái bên trong đối tượng!",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đóng gói lớp BankAccount với thuộc tính private và kiểm soát hợp lệ",
                    "context": "Cài đặt lớp `BankAccount` chuẩn đóng gói (`Bài 3`, tr. 27, 38–43) ngăn việc gán số dư âm trực tiếp từ bên ngoài.",
                    "analysis": "Các thuộc tính `owner` và `balance` được đặt `private`. Mọi thao tác nạp/rút đều đi qua `deposit`/`withdraw` để kiểm tra ràng buộc nghiệp vụ (`amount > 0` và đủ số dư), bảo vệ tính toàn vẹn dữ liệu.",
                    "takeaway": "Đóng gói không chỉ là tạo getter/setter máy móc mà nhằm bảo vệ bất biến (invariant) của đối tượng.",
                    "codeBlock": jcode(
                        """
package bank.model;

public class BankAccount {
    private String owner;
    private double balance;

    public BankAccount(String owner, double initialBalance) {
        this.owner = (owner != null && !owner.isBlank()) ? owner : "Unknown";
        this.balance = Math.max(0.0, initialBalance);
    }

    public String getOwner() {
        return owner;
    }

    public double getBalance() {
        return balance;
    }

    public boolean deposit(double amount) {
        if (amount <= 0) {
            return false;
        }
        balance += amount;
        return true;
    }

    public boolean withdraw(double amount) {
        if (amount <= 0 || amount > balance) {
            return false;
        }
        balance -= amount;
        return true;
    }
}
                        """,
                        "Lớp BankAccount áp dụng đóng gói và kiểm soát hợp lệ dữ liệu",
                        "BankAccount.java",
                        [4, 5, 20, 28],
                    ),
                }
            ],
            "workedCalculations": [
                {
                    "title": "Kiểm tra quyền truy cập thành viên khác gói trong bài thi trắc nghiệm",
                    "problem": "Lớp `A` nằm trong gói `my.project` có 4 thuộc tính: `public int p1; protected int p2; int p3; private int p4;`. Một lớp `B` nằm ở gói `other.pkg` (KHÔNG kế thừa `A`) tạo đối tượng `A obj = new A();`. Những thuộc tính nào truy cập hợp lệ qua `obj`?",
                    "steps": [
                        "Xác định vị trí lớp gọi `B`: nằm **khác gói** với `A` và **không phải lớp con** của `A`.",
                        "Kiểm tra `p1` (`public`): truy cập được từ mọi nơi → **Hợp lệ**.",
                        "Kiểm tra `p2` (`protected`): khác gói chỉ cho phép lớp con truy cập qua kế thừa; `B` không kế thừa `A` → **Lỗi biên dịch**.",
                        "Kiểm tra `p3` (`default`): chỉ cho phép trong cùng gói `my.project` → **Lỗi biên dịch**.",
                        "Kiểm tra `p4` (`private`): chỉ cho phép bên trong chính lớp `A` → **Lỗi biên dịch**.",
                    ],
                    "result": "Chỉ duy nhất **`obj.p1`** truy cập hợp lệ (`m016`, câu 14 tr. 30).",
                    "note": "Nếu `B extends A` (khác gói), `B` truy cập được `p1` và `p2` trên đối tượng `B`/`this`, nhưng vẫn KHÔNG truy cập được `p3` và `p4`.",
                }
            ],
            "comparisonTables": [
                {
                    "title": "Ma trận phạm vi truy cập 4 Access Modifiers trong Java (Bài 3, tr. 28–30 & Bài 6, tr. 33)",
                    "headers": ["Chỉ định truy cập", "Cùng lớp", "Cùng gói (Package)", "Lớp con khác gói", "Lớp thường khác gói"],
                    "rows": [
                        ["`public` (`+`)", "Có", "Có", "Có", "Có"],
                        ["`protected` (`#`)", "Có", "Có", "Có (qua kế thừa)", "Không"],
                        ["`default` / không ghi (`~`)", "Có", "Có", "Không", "Không"],
                        ["`private` (`-`)", "Có", "Không", "Không", "Không"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng `default` (không ghi từ khóa) tương đương `private` hoặc `protected` — thực chất `default` là **package-private** (mọi lớp cùng gói đều truy cập được, kể cả không kế thừa).",
                "Khai báo lớp ngoài cùng là `private class Foo {}` → **lỗi biên dịch** (chỉ inner/nested class mới được `private`/`protected`).",
                "Đặt câu lệnh `import` phía trên dòng `package` → **lỗi biên dịch**.",
                "Nghĩ rằng hai phương thức `int f(int x)` và `double f(int x)` khác chữ ký — chúng có **cùng chữ ký** `f(int)` nên gây lỗi trùng khai báo!",
            ],
            "mcqTraps": [
                "**Bẫy Trừu tượng hóa vs Đóng gói (`m016`, câu 11–12):** *\"Chú trọng tính chất quan trọng, bỏ qua chi tiết ít quan trọng\"* là **Trừu tượng hóa**; *\"Che giấu chi tiết cài đặt và chỉ lộ giao diện mô-đun\"* là **Đóng gói**.",
                "**Bẫy `protected` trong cùng gói:** Trong Java, `protected` **rộng hơn `default`** — mọi lớp **cùng gói** (kể cả KHÔNG kế thừa) đều truy cập được thành viên `protected`!",
                "**Bẫy UML Object vs Class:** Trong UML, tên đối tượng có dấu hai chấm (`sv2:Student` hoặc `:Student`) và thường được gạch chân; tên lớp chỉ ghi `Student`.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(3, 7, "Bài 3: Trừu tượng hóa điều khiển & dữ liệu"),
                sref(3, 24, "Bài 3: Chữ ký phương thức và return"),
                sref(3, 28, "Bài 3: Chỉ định truy cập"),
                sref(3, 31, "Bài 3: Biểu diễn UML Class/Object/Package"),
                sref(3, 35, "Bài 3: Đóng gói, Che giấu dữ liệu & Getter/Setter"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-03", "topicId": "it3100-tp-encapsulation-access"},
            "estimatedMinutes": 40,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 4 ----------------
        {
            "id": "it3100-les-04-object-lifecycle",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-04",
            "topicId": "it3100-tp-constructors-this",
            "order": 4,
            "title": "Bài 4: Khởi tạo, Quản lý bộ nhớ và Sử dụng đối tượng",
            "summary": "Hiểu rõ cơ chế hoạt động của Constructor, quy tắc sinh default constructor, mảng đối tượng, từ khóa this, kiến trúc bộ nhớ Stack vs Heap, bẫy so sánh == vs equals() và vòng đời thu gom rác (Garbage Collector).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt phương thức khởi tạo (*Constructor*) với phương thức thông thường (tên, kiểu trả về, từ khóa bị cấm, không được kế thừa).",
                "Giải thích chính xác khi nào trình biên dịch Java tự động sinh **default constructor** và khi nào **không sinh**.",
                "Mô tả được cách cấp phát biến nguyên thủy, biến tham chiếu trên **Stack** và đối tượng trên **Heap** khi dùng toán tử `new`.",
                "Phân biệt rạch ròi toán tử `==` và phương thức `equals()` cho kiểu nguyên thủy, đối tượng chuẩn (`String`, `Integer`) và lớp tự định nghĩa.",
                "Giải thích vai trò của **Garbage Collector** và điều kiện một đối tượng trở thành đối tượng sẵn sàng thu gom rác.",
            ],
            "foundations": [
                "Mỗi lớp trong Java đều có ít nhất một constructor (`Bài 4`, tr. 8–10): tên constructor **trùng hệt tên lớp**, **không có kiểu trả về** (kể cả `void`), và **không thể** khai báo `abstract`, `static`, `final`, `native`, `synchronized`. Constructor không được xem là thành viên của lớp nên không được kế thừa.",
                "Khi lập trình viên **không viết bất kỳ constructor nào**, trình biên dịch tự động chèn một default constructor không tham số có mức truy cập giống lớp. Ngay khi bạn tự viết **bất kỳ constructor nào** (ví dụ có tham số), trình biên dịch sẽ **KHÔNG sinh default constructor nữa** (`Bài 4`, tr. 14).",
                "Mảng các đối tượng (ví dụ `Student[] arr = new Student[5];`) chỉ tạo mảng gồm 5 **biến tham chiếu** đều có giá trị mặc định là `null` — chưa có đối tượng `Student` nào được tạo cho đến khi cấp phát từng phần tử bằng `new Student(...)` (`Bài 4`, tr. 21).",
                "Trên bộ nhớ (`Bài 4`, tr. 33–35): **Stack** lưu biến cục bộ nguyên thủy và địa chỉ tham chiếu; **Heap** lưu bản thân các đối tượng cấp phát bằng `new`. Khi gán `b = a;`, hai biến tham chiếu cùng trỏ vào **1 đối tượng duy nhất** trên Heap.",
            ],
            "definitions": [
                {
                    "term": "Phương thức khởi tạo (Constructor)",
                    "definition": "Phương thức đặc biệt được gọi tự động bởi toán tử `new` để khởi tạo trạng thái ban đầu cho đối tượng mới. Trùng tên lớp, không có kiểu trả về.",
                    "note": "Nếu vô tình thêm `void` (ví dụ `public void BankAccount()`), Java coi đó là **phương thức thông thường**, KHÔNG còn là constructor!",
                },
                {
                    "term": "Từ khóa this",
                    "definition": "Tham chiếu ngầm tới **đối tượng hiện tại** đang thực thi phương thức/constructor. Dùng để phân biệt thuộc tính lớp với tham số trùng tên, trả về đối tượng hiện tại hoặc gọi constructor khác (`this(...)`).",
                    "note": "KHÔNG thể sử dụng `this` bên trong phương thức hoặc khối `static` (`Bài 4`, tr. 29).",
                },
                {
                    "term": "Toán tử == vs Phương thức equals()",
                    "definition": "Với kiểu nguyên thủy, `==` so sánh **giá trị** (không có `equals()`). Với đối tượng, `==` so sánh **địa chỉ tham chiếu** (hai biến có trỏ cùng 1 đối tượng trên Heap không), còn `equals()` so sánh **nội dung** nếu lớp đó đã ghi đè `Object.equals()`.",
                    "note": "Cài đặt mặc định của `Object.equals(Object o)` thực chất chính là `return (this == o);` (`Bài 4`, tr. 40)!",
                },
                {
                    "term": "Garbage Collector (GC)",
                    "definition": "Tiến trình chạy ngầm của JVM tự động giải phóng vùng nhớ Heap của các đối tượng không còn bất kỳ tham chiếu hợp lệ nào trỏ tới. Thời điểm GC chạy do JVM quyết định; `System.gc()` chỉ mang tính gợi ý.",
                },
            ],
            "keyPoints": [
                "Constructor có thể dùng các chỉ định truy cập `public`, `protected`, `default` hoặc **`private`** (dùng `private` để chặn tạo đối tượng từ bên ngoài, ví dụ lớp tiện ích hoặc mẫu Singleton).",
                "Với lớp tự viết `class Value { int i; }` mà **chưa ghi đè `equals()`**, biểu thức `v1.equals(v2)` với hai đối tượng khác nhau vẫn trả về **`false`** vì nó kế thừa `Object.equals()` (dùng `==`) (`Bài 4`, tr. 40)!",
                "Truy cập thành viên trên tham chiếu `null` (như phần tử mảng đối tượng chưa `new`) sẽ ném `NullPointerException` tại runtime.",
                "Phương thức `finalize()` được nhắc trong slide cũ (`Bài 4`, tr. 43) là cơ chế dọn dẹp trước khi GC thu hồi (nhưng không đảm bảo thời điểm chạy và đã bị deprecated từ Java 9 — cần biết cả kiến thức slide lẫn lưu ý thực tế).",
                "Phép gán `obj2 = obj1;` không sao chép đối tượng; nó chỉ sao chép **địa chỉ tham chiếu** (aliasing). Thay đổi trạng thái qua `obj2` làm thay đổi luôn đối tượng mà `obj1` nhìn thấy.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Bẫy == vs equals() với lớp tự định nghĩa chưa ghi đè equals()",
                    "context": "Ví dụ kinh điển trong `Bài 4` (tr. 39–40) phân biệt `==` và `equals()` trên `Integer` (đã override `equals`) so với lớp `Value` tự viết (chưa override `equals`).",
                    "analysis": "`n1 == n2` là `false` (hai đối tượng khác nhau), nhưng `n1.equals(n2)` là `true` vì `Integer` đã ghi đè `equals()` so sánh giá trị `47`. Ngược lại, `v1.equals(v2)` trả `false` vì lớp `Value` kế thừa nguyên bản `Object.equals()` so sánh `this == obj`!",
                    "takeaway": "Muốn so sánh nội dung hai đối tượng của lớp tự viết, bắt buộc phải tự `@Override public boolean equals(Object o)`.",
                    "codeBlock": jcode(
                        """
class Value {
    int i;
    Value(int i) {
        this.i = i;
    }
}

public class EquivalenceDemo {
    public static void main(String[] args) {
        Integer n1 = Integer.valueOf(200);
        Integer n2 = Integer.valueOf(200);
        System.out.println(n1 == n2);       // false (ngoai vung cache -128..127)
        System.out.println(n1.equals(n2));  // true  (Integer da override equals)

        Value v1 = new Value(100);
        Value v2 = new Value(100);
        System.out.println(v1 == v2);       // false (2 dia chi khac nhau)
        System.out.println(v1.equals(v2));  // false (chua override Object.equals!)
    }
}
                        """,
                        "Phân biệt == và equals() giữa Integer và lớp tự định nghĩa Value",
                        "EquivalenceDemo.java",
                        [12, 13, 17, 18],
                    ),
                },
                {
                    "title": "Mảng đối tượng và lỗi NullPointerException khi quên cấp phát phần tử",
                    "context": "Khởi tạo mảng `Student[] list = new Student[3]` chỉ cấp phát mảng 3 ô tham chiếu `null` (`Bài 4`, tr. 21).",
                    "analysis": "Sau dòng `new Student[3]`, `list[0]` mang giá trị `null`. Gọi `list[0].name` ngay lập tức sẽ ném `NullPointerException`; phải khởi tạo từng phần tử `list[0] = new Student(\"An\")` trước.",
                    "takeaway": "Cấp phát mảng đối tượng là quá trình 2 bước: (1) cấp phát mảng tham chiếu, (2) cấp phát từng đối tượng phần tử.",
                    "codeBlock": jcode(
                        """
class StudentItem {
    String name;
    StudentItem(String name) {
        this.name = name;
    }
}

public class ObjectArrayDemo {
    public static void main(String[] args) {
        StudentItem[] list = new StudentItem[2];
        // list[0] dang la null -> goi list[0].name se nem NullPointerException
        System.out.println("Truoc khi new phan tu: " + list[0]); // null
        list[0] = new StudentItem("Lan");
        list[1] = new StudentItem("Minh");
        System.out.println("Sau khi new: " + list[0].name + ", " + list[1].name);
    }
}
                        """,
                        "Khởi tạo mảng đối tượng 2 bước tránh NullPointerException",
                        "ObjectArrayDemo.java",
                        [10, 13, 14],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết bộ nhớ Stack/Heap và số đối tượng sẵn sàng thu gom rác (GC)",
                    "problem": "Xét đoạn mã: `String s1 = new String(\"A\"); String s2 = new String(\"B\"); s1 = s2; s2 = null;`. Tại thời điểm cuối, có bao nhiêu đối tượng trên Heap (tạo bởi `new`) đủ điều kiện bị Garbage Collector thu hồi?",
                    "steps": [
                        "`s1 = new String(\"A\")`: tạo đối tượng `ObjA` trên Heap; `s1` trên Stack trỏ tới `ObjA`.",
                        "`s2 = new String(\"B\")`: tạo đối tượng `ObjB` trên Heap; `s2` trên Stack trỏ tới `ObjB`.",
                        "`s1 = s2;`: `s1` chuyển sang trỏ `ObjB`. Lúc này không còn biến nào trỏ tới `ObjA` → `ObjA` đủ điều kiện bị GC thu hồi.",
                        "`s2 = null;`: `s2` không trỏ tới `ObjB` nữa, nhưng `s1` **vẫn đang trỏ tới `ObjB`** nên `ObjB` vẫn còn sống.",
                    ],
                    "result": "Có đúng **1 đối tượng** (`ObjA`) đủ điều kiện thu gom rác; `ObjB` vẫn còn tham chiếu `s1`.",
                    "note": "Đối tượng chỉ đủ điều kiện thu gom rác khi KHÔNG còn đường tham chiếu nào từ gốc (*GC roots* trên Stack/static).",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Phương thức khởi tạo (Constructor) và Phương thức thông thường (m016, tr. 7)",
                    "headers": ["Tiêu chí", "Constructor", "Phương thức thông thường (Method)"],
                    "rows": [
                        ["Tên gọi", "Bắt buộc trùng chính xác tên lớp", "Đặt tự do theo quy ước động từ (camelCase)"],
                        ["Kiểu trả về", "Không có (kể cả `void`)", "Bắt buộc có kiểu trả về hoặc `void`"],
                        ["Cách gọi", "Tự động gọi khi dùng `new` (hoặc `this()`/`super()`)", "Gọi tường minh qua đối tượng hoặc tên lớp (`static`)"],
                        ["Kế thừa", "Không được kế thừa sang lớp con", "Được kế thừa (nếu không phải `private`)"],
                        ["Từ khóa bị cấm", "`abstract`, `static`, `final`, `synchronized`", "Được phép dùng `abstract`, `static`, `final`"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Viết một constructor có tham số `public Box(int w)` rồi ở `main` gọi `new Box()` mà không định nghĩa constructor không tham số → **lỗi biên dịch**.",
                "Thêm `void` trước constructor (`public void Student()`) làm biến nó thành phương thức thường, khiến Java vẫn sinh default constructor rỗng và logic khởi tạo không chạy!",
                "Quên dùng `this.name = name;` mà viết `name = name;` (tự gán tham số cho chính nó, thuộc tính `this.name` vẫn giữ giá trị `null`).",
                "Cho rằng `System.gc()` đảm bảo giải phóng bộ nhớ ngay lập tức — thực chất JVM toàn quyền quyết định thời điểm chạy GC.",
            ],
            "mcqTraps": [
                "**Bẫy `Integer` cache `-128..127`:** `Integer a = 100, b = 100; a == b` là **`true`** (autoboxing dùng `Integer.valueOf` cache), nhưng `Integer c = 200, d = 200; c == d` là **`false`**!",
                "**Bẫy `equals()` chưa ghi đè:** Lớp tự định nghĩa không override `equals()` thì `a.equals(b)` cho kết quả giống hệt `a == b` (`false` với 2 đối tượng khác nhau dù cùng dữ liệu).",
                "**Bẫy `this` trong `static`:** Mọi câu hỏi có `this.x` bên trong `public static void main(...)` hoặc phương thức `static` đều là **lỗi biên dịch**.",
                "**Bẫy tạo đối tượng bằng mảng:** `Dog[] d = new Dog[10];` tạo ra **0 đối tượng `Dog`** (chỉ tạo 1 đối tượng mảng chứa 10 tham chiếu `null`).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(4, 8, "Bài 4: Đặc điểm & phân loại Constructor"),
                sref(4, 21, "Bài 4: Mảng đối tượng & Từ khóa this"),
                sref(4, 33, "Bài 4: Quản lý bộ nhớ Stack/Heap"),
                sref(4, 36, "Bài 4: So sánh == và equals()"),
                sref(4, 43, "Bài 4: finalize() và Garbage Collector"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-04", "topicId": "it3100-tp-constructors-this"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
    ]


def build_lessons_part2() -> list[dict[str, Any]]:
    """Lessons 5 to 8 (CH5 - CH8)."""
    return [
        # ---------------- LESSON 5 ----------------
        {
            "id": "it3100-les-05-class-techniques",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-05",
            "topicId": "it3100-tp-overloading-this-chaining",
            "order": 5,
            "title": "Bài 5: Các kỹ thuật xây dựng lớp và sử dụng đối tượng",
            "summary": "Làm chủ Method Overloading, constructor chaining bằng this(...), thành viên static và final, cơ chế truyền tham số pass-by-value & varargs, cùng hệ sinh thái lớp tiện ích Wrapper, String (String Pool/bất biến), StringBuffer/StringBuilder, Math và System.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt khai báo **chồng phương thức** (*Method Overloading*) hợp lệ vs không hợp lệ (trùng chữ ký chỉ khác kiểu trả về hoặc gây gọi nhập nhằng).",
                "Sử dụng `this(...)` đúng quy tắc (câu lệnh đầu tiên, không đệ quy vòng lặp) để tái sử dụng mã khi chồng constructor.",
                "Phân biệt rạch ròi **thành viên lớp** (`static`), **thành viên đối tượng** (instance) và **thành viên hằng** (`final` / `static final`).",
                "Giải thích chính xác cơ chế **truyền tham trị (pass-by-value)** trong Java cho cả kiểu nguyên thủy lẫn kiểu tham chiếu, và quy tắc `varargs`.",
                "So sánh cơ chế **String Pool** (`\"Hello\"` vs `new String(\"Hello\")`), tính bất biến của `String` và tính khả biến của `StringBuffer` / `StringBuilder`.",
            ],
            "foundations": [
                "**Chồng phương thức (Method Overloading)** cho phép cùng một lớp có nhiều phương thức trùng tên nhưng **khác nhau về số lượng, kiểu hoặc thứ tự kiểu tham số** (`Bài 5`, tr. 6–9). Chỉ thay đổi kiểu trả về hoặc chỉ định truy cập KHÔNG tạo ra overloading mà gây lỗi biên dịch.",
                "Thành viên `static` thuộc về **bản thân lớp** (tồn tại duy nhất một bản sao dùng chung cho mọi đối tượng, gọi được trực tiếp qua `TenLop.thanhVien`). Phương thức `static` **chỉ** truy cập trực tiếp được các thành viên `static` khác và **không** có `this`/`super` (`Bài 5`, tr. 20–29).",
                "**Java LUÔN truyền tham số theo giá trị (pass-by-value)** (`Bài 5`, tr. 32–40): với kiểu nguyên thủy, phương thức nhận bản sao giá trị; với kiểu đối tượng, phương thức nhận **bản sao địa chỉ tham chiếu**. Do đó bên trong phương thức có thể **sửa trạng thái đối tượng** qua bản sao tham chiếu, nhưng **gán lại tham số** (`p = new Point(...)` hay `swap(a, b)`) KHÔNG làm thay đổi biến gốc bên ngoài!",
                "`String` trong Java là lớp **bất biến (immutable)**: mọi thao tác như `concat()`, `replace()`, `toUpperCase()`, `+` đều tạo ra đối tượng `String` mới mà không thay đổi chuỗi gốc (`Bài 5`, tr. 63–66). Khi ghép chuỗi nhiều lần trong vòng lặp, dùng `StringBuilder` (nhanh, không đồng bộ) hoặc `StringBuffer` (thread-safe, đồng bộ) để tránh tạo hàng loạt rác trên Heap (`Bài 5`, tr. 68–70).",
            ],
            "definitions": [
                {
                    "term": "Chồng phương thức (Method Overloading)",
                    "definition": "Kỹ thuật định nghĩa nhiều phương thức cùng tên trong cùng một lớp (hoặc lớp con bổ sung phiên bản khác tham số), phân biệt nhau qua danh sách tham số và được trình biên dịch phân giải tại **thời điểm biên dịch**.",
                },
                {
                    "term": "Thành viên lớp (static) vs Thành viên đối tượng (instance)",
                    "definition": "Thành viên `static` dùng chung một vùng nhớ cho cả lớp, tồn tại ngay cả khi chưa tạo đối tượng nào. Thành viên instance gắn với từng đối tượng cụ thể, mỗi đối tượng có bản sao riêng.",
                },
                {
                    "term": "Tham số tùy ý (Varargs)",
                    "definition": "Cú pháp `Type... name` cho phép truyền $0, 1$ hoặc nhiều đối số cùng kiểu (bên trong phương thức xử lý như mảng `Type[]`). Quy tắc cứng: mỗi phương thức có **tối đa 1 varargs** và nó **phải nằm ở vị trí cuối cùng** (`Bài 5`, tr. 41).",
                },
                {
                    "term": "Lớp bao (Wrapper Class)",
                    "definition": "8 lớp đóng gói kiểu nguyên thủy thành đối tượng (`Byte`, `Short`, `Integer`, `Long`, `Float`, `Double`, `Character`, `Boolean` trong `java.lang`), cung cấp hằng `MIN_VALUE`/`MAX_VALUE` và phương thức chuyển đổi (`Integer.parseInt`, `valueOf`, `toString`).",
                },
                {
                    "term": "String Pool & Immutability",
                    "definition": "Chuỗi literal (`String s1 = \"Hello\";`) được lưu trong vùng nhớ dùng chung **String Pool** để tái sử dụng; `new String(\"Hello\")` luôn ép cấp phát đối tượng mới trên Heap. Đối tượng `String` không thể sửa nội dung sau khi tạo.",
                },
            ],
            "keyPoints": [
                "Khi chồng phương thức kết hợp nâng kiểu tự động: nếu lớp có `m(int, long)` và `m(long, int)` mà gọi `m(1, 2)` (hai `int`), trình biên dịch báo lỗi **ambiguous method call** vì cả hai đều khớp với 1 bước widening (`Bài 5`, tr. 13).",
                "Dùng `this(args)` gọi constructor khác trong cùng lớp: bắt buộc là **câu lệnh đầu tiên** trong constructor và không được tạo vòng gọi vô hạn (`A() -> this(1) -> this()`).",
                "Thành viên `static` bị thay đổi từ bất kỳ đối tượng nào đều ảnh hưởng ngay tới mọi đối tượng khác của lớp đó (`Bài 5`, tr. 24–25).",
                "Biến hằng `final`: chỉ được gán giá trị **đúng một lần** (khi khai báo hoặc trong mọi constructor với instance `final`). Với hằng kiểu tham chiếu (`final List<String> list = ...`), không thể gán lại biến sang đối tượng khác nhưng vẫn có thể thay đổi nội dung bên trong đối tượng đó!",
                "So sánh chuỗi: `s1 == s2` với hai chuỗi literal giống nhau (`\"Hello\"`) trả về **`true`** (cùng trỏ String Pool), nhưng `s1 == new String(\"Hello\")` trả về **`false`**; muốn so sánh nội dung luôn dùng `s1.equals(s2)` (`Bài 5`, tr. 61–65).",
                "Các phương thức của `java.lang.Math` (`abs`, `pow`, `sqrt`, `max`, `min`, `random`) và `java.lang.System` (`out`, `in`, `currentTimeMillis()`, `arraycopy()`) đều là thành viên `static` (`Bài 5`, tr. 71–74).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Truyền tham trị (Pass-by-value) với tham chiếu đối tượng: swap thất bại vs mutate thành công",
                    "context": "Ví dụ trọng tâm `Bài 5` (tr. 35–40) phân biệt việc gán lại tham số tham chiếu với việc thay đổi thuộc tính của đối tượng qua tham chiếu.",
                    "analysis": "Hàm `swap(Point a, Point b)` chỉ tráo đổi hai biến tham số cục bộ trên khung Stack của `swap`, không chạm tới `p1`, `p2` của `main`. Ngược lại, `move(Point p)` dùng bản sao địa chỉ để thay đổi trực tiếp `p.x` của đối tượng trên Heap nên `p1.x` đổi thành `99`.",
                    "takeaway": "Java KHÔNG có pass-by-reference! Thay đổi trạng thái đối tượng được giữ lại, còn gán lại biến tham số thì KHÔNG.",
                    "codeBlock": jcode(
                        """
class Point2D {
    int x, y;
    Point2D(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

public class PassByValueDemo {
    static void swap(Point2D a, Point2D b) {
        Point2D tmp = a;
        a = b;
        b = tmp; // Chi doi ban sao tham chieu cuc bo!
    }

    static void move(Point2D p) {
        p.x = 99; // Doi truc tiep trang thai doi tuong tren Heap
    }

    public static void main(String[] args) {
        Point2D p1 = new Point2D(1, 2);
        Point2D p2 = new Point2D(10, 20);
        swap(p1, p2);
        System.out.println("Sau swap: p1.x=" + p1.x + ", p2.x=" + p2.x); // 1, 10
        move(p1);
        System.out.println("Sau move: p1.x=" + p1.x); // 99
    }
}
                        """,
                        "Phân biệt gán lại tham số tham chiếu và thay đổi thuộc tính đối tượng",
                        "PassByValueDemo.java",
                        [11, 12, 13, 17],
                    ),
                },
                {
                    "title": "String Pool, tính bất biến của String và tính khả biến của StringBuilder",
                    "context": "Minh họa `Bài 5` (tr. 62–70) về khác biệt giữa chuỗi literal, `new String()`, lệnh `concat()` không gán lại và `StringBuilder.append()`.",
                    "analysis": "`s1 == s2` là `true` do dùng chung literal trong String Pool; `s1 == s3` là `false` vì `s3` tạo mới trên Heap. Dòng `s1.concat(\" Java\")` tạo chuỗi mới nhưng không gán vào biến nào nên `s1` vẫn là `\"Hello\"`. Ngược lại `sb.append(\" Java\")` biến đổi trực tiếp bộ đệm của `sb`.",
                    "takeaway": "Với `String`, quên gán lại kết quả (`s = s.concat(...)`) là bẫy output cực kỳ phổ biến!",
                    "codeBlock": jcode(
                        """
public class StringVsBuilderDemo {
    public static void main(String[] args) {
        String s1 = "Hello";
        String s2 = "Hello";
        String s3 = new String("Hello");

        System.out.println(s1 == s2);      // true  (cung String Pool)
        System.out.println(s1 == s3);      // false (s3 la object moi tren Heap)
        System.out.println(s1.equals(s3)); // true  (cung noi dung)

        s1.concat(" World");               // Bi bo qua vi khong gan lai!
        System.out.println(s1);            // Hello

        StringBuilder sb = new StringBuilder("Hello");
        sb.append(" World");               // Bien doi truc tiep
        System.out.println(sb.toString()); // Hello World
    }
}
                        """,
                        "String Pool, String immutability và StringBuilder mutability",
                        "StringVsBuilderDemo.java",
                        [7, 8, 11, 15],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết biến static kết hợp constructor overloading",
                    "problem": "Cho lớp `Counter { static int count = 0; int id; Counter() { this(1); } Counter(int step) { count += step; id = count; } }`. Khi chạy `Counter a = new Counter(); Counter b = new Counter(5);`, xác định `a.id`, `b.id` và `Counter.count`.",
                    "steps": [
                        "`new Counter()` gọi `this(1)` ở câu lệnh đầu tiên → thực thi `Counter(1)`.",
                        "Trong `Counter(1)`: `count` tăng từ `0` lên `1`; `a.id` được gán `1`.",
                        "`new Counter(5)` thực thi `Counter(5)`: vì `count` là `static` (dùng chung), `count` tăng từ `1` lên `1 + 5 = 6`; `b.id` được gán `6`.",
                        "Thuộc tính instance `a.id` vẫn giữ nguyên `1`, trong khi `Counter.count` (và `a.count`, `b.count`) đều là `6`.",
                    ],
                    "result": "`a.id = 1`, `b.id = 6`, `Counter.count = 6`.",
                    "note": "Mỗi đối tượng có `id` riêng, nhưng mọi đối tượng nhìn chung một ô nhớ `count` duy nhất.",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh String, StringBuffer và StringBuilder (Bài 5, tr. 58–70)",
                    "headers": ["Tiêu chí", "String", "StringBuffer", "StringBuilder"],
                    "rows": [
                        ["Tính biến đổi", "Bất biến (Immutable)", "Khả biến (Mutable)", "Khả biến (Mutable)"],
                        ["Vùng nhớ", "String Pool (literal) / Heap (`new`)", "Heap", "Heap"],
                        ["An toàn đa luồng", "Có (nhờ bất biến)", "Có (`synchronized`)", "Không (nhanh hơn trong đơn luồng)"],
                        ["Hiệu năng ghép chuỗi lặp", "Kém (tạo nhiều đối tượng trung gian)", "Tốt", "Tốt nhất"],
                    ],
                },
                {
                    "title": "Instance Member vs Class Member (static) (Bài 5, tr. 29)",
                    "headers": ["Tiêu chí", "Thành viên đối tượng (Instance)", "Thành viên lớp (static)"],
                    "rows": [
                        ["Từ khóa", "Không có `static`", "Có từ khóa `static`"],
                        ["Bản sao trong bộ nhớ", "Mỗi đối tượng 1 bản sao riêng", "Duy nhất 1 bản sao cho cả lớp"],
                        ["Cách truy cập chuẩn", "Qua tham chiếu đối tượng (`obj.x`)", "Qua tên lớp (`ClassName.x`)"],
                        ["Dùng `this` bên trong?", "Có", "Không (lỗi biên dịch)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Khai báo hai phương thức chỉ khác kiểu trả về (`int sum(int a)` và `double sum(int a)`) và nghĩ đó là overloading → **lỗi biên dịch**.",
                "Đặt varargs không ở vị trí cuối (`void f(int... a, String b)`) hoặc có 2 tham số varargs → **lỗi biên dịch**.",
                "Gọi trực tiếp biến/phương thức non-static bên trong `public static void main(String[] args)` mà không tạo đối tượng → **lỗi biên dịch** `non-static ... cannot be referenced from a static context`.",
                "So sánh hai chuỗi nhập từ `Scanner` bằng `==` thay vì `equals()` dẫn đến luôn trả về `false` dù nội dung giống hệt nhau.",
            ],
            "mcqTraps": [
                "**Bẫy `s1 + s2` vs hằng biên dịch:** `String a = \"He\" + \"llo\";` được trình biên dịch gộp ngay thành literal `\"Hello\"` nên `a == \"Hello\"` là **`true`**! Nhưng `String x = \"He\"; String b = x + \"llo\";` nối ở runtime tạo đối tượng mới trên Heap nên `b == \"Hello\"` là **`false`**!",
                "**Bẫy `this(...)` sau lệnh khác:** Đặt bất kỳ lệnh nào (kể cả `System.out.println`) trước `this(...)` trong constructor đều gây **lỗi biên dịch**.",
                "**Bẫy thứ tự chọn Overload:** Java ưu tiên **khớp chính xác → widening nguyên thủy → autoboxing → varargs** (ví dụ `f(int)` luôn thắng `f(Integer)` và `f(int...)` khi gọi `f(5)`).",
                "**Bẫy `String.equals()` vs `StringBuffer.equals()`:** `String` có override `equals()` so sánh nội dung, nhưng **`StringBuffer`/`StringBuilder` KHÔNG override `equals()`** — hai đối tượng `StringBuilder` cùng nội dung gọi `.equals()` vẫn trả về **`false`**!",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(5, 6, "Bài 5: Chồng phương thức & Chồng constructor"),
                sref(5, 20, "Bài 5: Thành viên static và final"),
                sref(5, 32, "Bài 5: Truyền tham số pass-by-value & varargs"),
                sref(5, 52, "Bài 5: Package, Wrapper, String, StringBuffer, Math, System"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-05", "topicId": "it3100-tp-overloading-this-chaining"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 6 ----------------
        {
            "id": "it3100-les-06-aggregation-inheritance",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-06",
            "topicId": "it3100-tp-reusability-aggregation",
            "order": 6,
            "title": "Bài 6: Kết tập và Kế thừa",
            "summary": "Phân biệt hai cơ chế tái sử dụng mã nguồn là Kết tập (Aggregation — has-a) và Kế thừa (Inheritance — is-a), hiểu cây phân cấp kế thừa với lớp gốc Object, quyền truy cập protected và cơ chế constructor chaining với super(...).",
            "examPriority": "CORE",
            "objectives": [
                "So sánh bản chất, mục đích sử dụng và ký hiệu UML giữa **Kết tập** (*Aggregation*, `has-a`, hình thoi) và **Kế thừa** (*Inheritance*, `is-a`, tam giác rỗng).",
                "Xác định chính xác những thành viên lớp con **được kế thừa** (`public`, `protected`, và `default` nếu cùng gói) và **không được kế thừa** (`private`, constructor).",
                "Giải thích vai trò lớp gốc `java.lang.Object` và các phương thức kế thừa mặc định (`toString()`, `equals()`, `hashCode()`, `getClass()`).",
                "Truy vết chính xác **thứ tự thực thi constructor** trong cây kế thừa và quy tắc gọi `super()` ngầm định vs `super(args)` tường minh.",
            ],
            "foundations": [
                "OOP cung cấp **2 cơ chế chính để tái sử dụng mã nguồn** (`Bài 6`, tr. 7, 26; `m016`, tr. 6): **Kết tập** (*tái sử dụng thông qua đối tượng*, lớp toàn thể chứa tham chiếu tới đối tượng bộ phận — `has-a`) và **Kế thừa** (*tái sử dụng thông qua lớp*, lớp con mở rộng lớp cha bằng `extends` — `is-a`).",
                "Mọi lớp trong Java nếu không khai báo `extends` một lớp khác đều mặc định kế thừa trực tiếp từ **`java.lang.Object`** — gốc của mọi cây phân cấp kế thừa (`Bài 6`, tr. 30–31).",
                "Thành viên `private` của lớp cha vẫn tồn tại trong vùng nhớ của đối tượng lớp con nhưng **không được kế thừa trực tiếp** (lớp con phải tương tác qua getter/setter hoặc phương thức `protected`/`public` của lớp cha). Constructor cũng **không được kế thừa** (`Bài 6`, tr. 32–35).",
                "Khi tạo một đối tượng lớp con, **phần dữ liệu của lớp cha luôn được khởi tạo trước phần của lớp con** (`Bài 6`, tr. 43–48). Câu lệnh đầu tiên của mọi constructor lớp con (nếu không gọi `this(...)`) luôn là lời gọi constructor lớp cha: Java tự chèn `super()` nếu lớp cha có default constructor, còn nếu lớp cha **chỉ có constructor có tham số** thì lớp con **bắt buộc** gọi tường minh `super(args)` ở dòng đầu tiên!",
            ],
            "definitions": [
                {
                    "term": "Kết tập (Aggregation)",
                    "definition": "Kỹ thuật xây dựng lớp mới (*toàn thể — whole*) bằng cách chứa các thuộc tính là đối tượng của những lớp đã có (*bộ phận — part*), thể hiện quan hệ **has-a / is-a-part-of** (ví dụ `TuGiac` chứa 4 đối tượng `Diem`).",
                    "note": "Trong UML, vẽ **hình thoi** ở phía đầu lớp toàn thể (`Bài 6`, tr. 13).",
                },
                {
                    "term": "Kế thừa (Inheritance)",
                    "definition": "Kỹ thuật tạo lớp mới (*lớp con / subclass / derived class*) kế thừa dữ liệu và hành vi từ lớp đã có (*lớp cha / superclass / base class*) bằng từ khóa `extends`, thể hiện quan hệ **is-a-kind-of**.",
                    "note": "Trong UML, vẽ đường nối có **mũi tên tam giác rỗng** hướng về phía lớp cha (`Bài 6`, tr. 24).",
                },
                {
                    "term": "Từ khóa super(...)",
                    "definition": "Lời gọi tường minh tới phương thức khởi tạo của lớp cha trực tiếp. Phải đặt ở **dòng lệnh đầu tiên** trong constructor của lớp con và **không thể xuất hiện đồng thời** với `this(...)` trong cùng một constructor.",
                },
                {
                    "term": "Lớp java.lang.Object",
                    "definition": "Lớp gốc tối cao của toàn bộ hệ thống lớp Java; cung cấp các phương thức cơ bản như `toString()`, `equals(Object)`, `hashCode()`, `getClass()`, `clone()`, `finalize()`.",
                },
            ],
            "keyPoints": [
                "Thứ tự khởi tạo trong **Kết tập**: các thuộc tính đối tượng thành phần được khởi tạo (hoặc cấp phát trong constructor) để tạo nên đối tượng toàn thể hoàn chỉnh (`Bài 6`, tr. 19).",
                "Thứ tự khởi tạo trong **Kế thừa**: từ lớp tổ tiên cao nhất (`Object`) → lớp cha → lớp con; thứ tự hủy bỏ (theo lý thuyết OOP) diễn ra theo chiều **ngược lại** (con trước, cha sau — `Bài 6`, tr. 43).",
                "Kế thừa trong Java là **đơn kế thừa lớp** (`class B extends A` chỉ có duy nhất 1 lớp cha trực tiếp), nhưng có thể kế thừa nhiều tầng (A → B → C).",
                "Lớp con **cùng gói** với lớp cha kế thừa được `public`, `protected` và `default`; lớp con **khác gói** chỉ kế thừa được `public` và `protected` (`Bài 6`, tr. 32–33).",
                "Lớp con có thể có constructor **không tham số** dù lớp cha **chỉ có constructor có tham số**, miễn là bên trong constructor không tham số của lớp con có gọi `super(giaTriMacDinh...)` ở dòng đầu tiên (`Bài 6`, tr. 47)!",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Kết tập (Aggregation): Lớp TuGiac chứa 4 đối tượng Diem",
                    "context": "Ví dụ chính thức trong `Bài 6` (tr. 15–17) minh họa tái sử dụng qua đối tượng (`has-a`).",
                    "analysis": "`TuGiac` không kế thừa `Diem` (tứ giác không phải là một điểm), mà **chứa** 4 đối tượng `Diem` làm thuộc tính. Đây là thiết kế chuẩn `has-a`.",
                    "takeaway": "Chỉ dùng kế thừa khi mối quan hệ thỏa mãn đúng nghĩa `is-a`; nếu là `has-a`, hãy dùng kết tập.",
                    "codeBlock": jcode(
                        """
class Diem {
    private int x, y;
    public Diem(int x, int y) {
        this.x = x;
        this.y = y;
    }
    @Override
    public String toString() {
        return "(" + x + ", " + y + ")";
    }
}

public class TuGiac {
    protected Diem d1, d2, d3, d4;

    public TuGiac(Diem d1, Diem d2, Diem d3, Diem d4) {
        this.d1 = d1;
        this.d2 = d2;
        this.d3 = d3;
        this.d4 = d4;
    }

    public void printInfo() {
        System.out.println("Tu giac: " + d1 + ", " + d2 + ", " + d3 + ", " + d4);
    }
}
                        """,
                        "Minh họa quan hệ Kết tập (Aggregation) giữa TuGiac và Diem",
                        "TuGiac.java",
                    ),
                },
                {
                    "title": "Constructor Chaining với super(...) ngầm định và tường minh",
                    "context": "Minh họa `Bài 6` (tr. 44–48) và `m016` (tr. 36–38) về quy tắc gọi `super(...)` khi lớp cha chỉ có constructor có tham số.",
                    "analysis": "Vì `ParentBox` chỉ định nghĩa `ParentBox(String name)` (không có constructor mặc định), nên `ChildBox` **bắt buộc** gọi `super(...)` ở dòng đầu tiên trong constructor của nó. Nếu bỏ dòng `super(...)`, trình biên dịch sẽ tự chèn `super()` và báo lỗi ngay.",
                    "takeaway": "Bẫy số 1 của kế thừa: lớp cha viết constructor có tham số làm mất default constructor → mọi lớp con quên gọi `super(args)` đều lỗi biên dịch!",
                    "codeBlock": jcode(
                        """
class ParentBox {
    protected String name;
    public ParentBox(String name) {
        this.name = name;
        System.out.println("1. ParentBox(" + name + ")");
    }
}

public class ChildBox extends ParentBox {
    private int size;

    public ChildBox() {
        super("Default"); // Bat buoc vi ParentBox khong co constructor khong tham so!
        this.size = 10;
        System.out.println("2. ChildBox() size=" + size);
    }

    public static void main(String[] args) {
        new ChildBox();
    }
}
                        """,
                        "Thứ tự khởi tạo cha -> con và gọi super(...) tường minh",
                        "ChildBox.java",
                        [13],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết chuỗi Constructor Chaining kinh điển (m016, Bài 4 tr. 38)",
                    "problem": "Cho `class A { A() { this(\"1\", \"2\"); } A(String s, String t) { this(s + t); } A(String s) { System.out.println(s); } }` và `class B extends A { B(String s) { System.out.println(s); } B(String s, String t) { this(t + s + \"3\"); } B() { super(\"4\"); } }`. Khi chạy `new B(\"Test\");`, màn hình in gì?",
                    "steps": [
                        "`new B(\"Test\")` đi vào constructor `B(String s)` với `s = \"Test\"`.",
                        "Dòng đầu của `B(String s)` không gọi `this(...)` hay `super(...)` tường minh → trình biên dịch **tự động chèn `super();`** gọi `A()`.",
                        "`A()` gọi `this(\"1\", \"2\")` → đi vào `A(String s, String t)` với `s=\"1\", t=\"2\"`.",
                        "`A(\"1\", \"2\")` gọi `this(\"1\" + \"2\")` tức `this(\"12\")` → đi vào `A(String s)` và in dòng đầu tiên: **`12`**.",
                        "Hoàn tất constructor của `A`, quay về thân của `B(String s)` và in dòng thứ hai: **`Test`**.",
                    ],
                    "result": "Màn hình in ra 2 dòng:\n`12`\n`Test`",
                    "note": "Chú ý `B()` (có `super(\"4\")`) KHÔNG hề được gọi vì `new B(\"Test\")` gọi thẳng `B(String)`!",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Kết tập (Aggregation) và Kế thừa (Inheritance) (Bài 6, tr. 26 & m016, tr. 6)",
                    "headers": ["Tiêu chí", "Kết tập (Aggregation)", "Kế thừa (Inheritance)"],
                    "rows": [
                        ["Mối quan hệ ngữ nghĩa", "**has-a** / *is-a-part-of* (Toàn thể – Bộ phận)", "**is-a** / *is-a-kind-of* (Cha – Con)"],
                        ["Cơ chế tái sử dụng", "Tái sử dụng thông qua **đối tượng** (chứa thuộc tính)", "Tái sử dụng thông qua **lớp** (`extends`)"],
                        ["Tính đóng gói", "Tốt hơn (hộp đen — chỉ thấy giao diện `public` của bộ phận)", "Yếu hơn (hộp trắng — lộ thành viên `protected` của cha)"],
                        ["Ký hiệu UML", "Đường nối + **hình thoi** ở đầu lớp toàn thể", "Đường nối + **tam giác rỗng** ở đầu lớp cha"],
                        ["Ví dụ điển hình", "`TuGiac` chứa 4 `Diem`, `Car` có `Engine`", "`HinhVuong extends TuGiac`, `Manager extends Employee`"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Viết cả `super();` và `this(10);` trong cùng một constructor (`m016`, tr. 36) → **lỗi biên dịch** vì cả hai đều đòi hỏi phải là câu lệnh đầu tiên!",
                "Quên rằng lớp cha chỉ có constructor có tham số sẽ khiến mọi lớp con không khai báo constructor (hoặc không gọi `super(...)`) bị **lỗi biên dịch**.",
                "Nghĩ rằng lớp con có thể truy cập trực tiếp thuộc tính `private` của lớp cha bằng `super.x` → **lỗi biên dịch**.",
                "Lạm dụng kế thừa khi hai lớp chỉ có quan hệ `has-a` (ví dụ cho `Stack extends ArrayList` thay vì `Stack` chứa `ArrayList`).",
            ],
            "mcqTraps": [
                "**Bẫy `super(++i)` với hậu tố `i--` (`m016`, tr. 37):** Trong `M(int i) { this.i = i--; }` và `N(int i) { super(++i); System.out.println(i); }`, gọi `new N(26)` tăng tham số `i` của `N` lên `27` TRƯỚC khi truyền sang `M(27)`. Trong `M`, `this.i = i--` gán `27` rồi mới giảm tham số cục bộ của `M` thành `26` → kết quả in ra **`27`**!",
                "**Bẫy `super()` trong lớp không có `extends`:** Mọi lớp vẫn có `super()` ngầm gọi `Object()`, nên viết `super();` trong lớp bình thường hoàn toàn hợp lệ.",
                "**Bẫy điều kiện `A obj = new B();` (`m016`, tr. 15):** Điều kiện cần và đủ để `A obj = new B();` biên dịch được là: (1) `B` kế thừa `A` (hoặc thực thi interface `A`), (2) `B` không phải lớp `abstract` và có constructor không tham số truy cập được.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(6, 11, "Bài 6: Kết tập (Aggregation) & UML"),
                sref(6, 22, "Bài 6: Kế thừa, Cây phân cấp & Lớp Object"),
                sref(6, 32, "Bài 6: Nguyên lý kế thừa & protected"),
                sref(6, 43, "Bài 6: Thứ tự khởi tạo & super()"),
                sref(16, 36, "Bài tập: Bẫy Constructor Chaining", "SUMMARY"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-06", "topicId": "it3100-tp-constructor-chaining-super"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 7 ----------------
        {
            "id": "it3100-les-07-inheritance-techniques",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-07",
            "topicId": "it3100-tp-overriding-final",
            "order": 7,
            "title": "Bài 7: Ghi đè, Lớp trừu tượng, Giao diện (Interface) & Từ khóa final",
            "summary": "Nắm vững toàn bộ quy tắc Method Overriding, vai trò khóa kế thừa/ghi đè của final, thiết kế lớp trừu tượng (abstract class), giải quyết bài toán đa kế thừa (Diamond Problem) bằng Interface và mở rộng default/static method từ Java 8.",
            "examPriority": "CORE",
            "objectives": [
                "Áp dụng đúng **4 quy tắc ghi đè phương thức (Overriding)**: danh sách tham số, kiểu trả về (cùng kiểu hoặc kiểu con — covariant), chỉ định truy cập không hẹp hơn và không ném thêm checked exception rộng hơn.",
                "Liệt kê 3 loại phương thức **không thể ghi đè** (`static`, `private`, `final`) và 3 công dụng của từ khóa `final` (biến hằng, cấm override phương thức, cấm kế thừa lớp).",
                "Phân biệt lớp thường, **lớp trừu tượng** (`abstract class`) và **giao diện** (`interface`), bao gồm các tổ hợp từ khóa bị cấm (`abstract private/static/final`).",
                "Giải thích **vấn đề hình thoi (Diamond Problem)** trong đa kế thừa lớp và cách Java xử lý bằng `interface` (kể cả Java 8 `default` & `static` methods).",
            ],
            "foundations": [
                "**Ghi đè (Overriding)** xảy ra giữa lớp cha và lớp con khi phương thức ở lớp con có **cùng tên, cùng danh sách tham số và cùng kiểu trả về** (hoặc kiểu con — *covariant return type*) với phương thức lớp cha (`Bài 7`, tr. 7–14). Chỉ định truy cập của phương thức ghi đè **không được chặt hơn** lớp cha (`protected` → `protected` hoặc `public`, không được hạ xuống `default`/`private`).",
                "**3 loại phương thức KHÔNG thể ghi đè** (`Bài 7`, tr. 16): `static` (chỉ là *method hiding*, không phải overriding), `private` (không kế thừa xuống lớp con), và `final` (bị cấm ghi đè tại compile-time). Một lớp khai báo `final` (như `String`, `Math`, `Integer`) **không thể có lớp con** (`Bài 7`, tr. 19).",
                "**Lớp trừu tượng (`abstract class`)** không thể khởi tạo trực tiếp bằng `new`, có thể chứa cả phương thức trừu tượng (không có thân `{}`) lẫn phương thức thường, thuộc tính và constructor (`Bài 7`, tr. 25–29). Nếu một lớp có ít nhất 1 phương thức `abstract`, bản thân lớp đó **bắt buộc** phải khai báo `abstract` (nhưng chiều ngược lại: lớp `abstract` có thể có **0** phương thức `abstract`!).",
                "**Giao diện (`interface`)** giải quyết bài toán đa kế thừa hành vi mà không vướng *Diamond Problem* về trạng thái (`Bài 7`, tr. 38–48): một lớp có thể `extends` tối đa 1 lớp và `implements` nhiều `interface`; một `interface` có thể `extends` nhiều `interface` khác. Mọi thuộc tính trong interface ngầm định là **`public static final`** (bắt buộc khởi tạo); mọi phương thức trừu tượng ngầm định là **`public abstract`**.",
                "Từ **Java 8** (`Bài 7`, tr. 56–65), `interface` được phép chứa phương thức `default` (có phần thân để mở rộng tương thích ngược; nếu một lớp thực thi 2 interface có cùng chữ ký `default`, lớp đó **bắt buộc override** để giải quyết xung đột) và phương thức `static` (gọi qua `TenInterface.phuongThuc()`, không kế thừa sang lớp thực thi).",
            ],
            "definitions": [
                {
                    "term": "Ghi đè phương thức (Method Overriding)",
                    "definition": "Lớp con định nghĩa lại cài đặt cho một phương thức instance đã kế thừa từ lớp cha với cùng chữ ký, kiểu trả về tương thích và mức truy cập bằng hoặc rộng hơn.",
                },
                {
                    "term": "Lớp trừu tượng (Abstract Class)",
                    "definition": "Lớp khai báo bằng từ khóa `abstract`, biểu diễn khái niệm chung chưa hoàn thiện nên **không thể tạo đối tượng trực tiếp**; đóng vai trò lớp cơ sở cho các lớp cụ thể kế thừa và hoàn thiện các phương thức `abstract`.",
                    "note": "Trong UML, tên lớp trừu tượng và phương thức trừu tượng được viết **chữ nghiêng** (*italic*) (`Bài 7`, tr. 34).",
                },
                {
                    "term": "Giao diện (Interface)",
                    "definition": "Kiểu dữ liệu trừu tượng đặc tả **hợp đồng hành vi** (*can-do*) mà các lớp thực thi (`implements`) cam kết cài đặt, dù các lớp đó không cùng bản chất kế thừa.",
                    "note": "Các lớp thực thi phương thức của interface bắt buộc phải khai báo **`public`** (vì phương thức trong interface ngầm định là `public`)!",
                },
                {
                    "term": "Vấn đề hình thoi (Diamond Problem)",
                    "definition": "Xung đột tên/trạng thái xảy ra khi một lớp đa kế thừa hai lớp cha cùng kế thừa một lớp ông chung (A ← B, A ← C, B & C ← D), khiến việc xác định bản sao thuộc tính/phương thức từ A trở nên nhập nhằng (`Bài 7`, tr. 39).",
                },
            ],
            "keyPoints": [
                "Các tổ hợp từ khóa **HỢP LỆ** với `abstract`: `abstract public`, `abstract protected`, `abstract` (default). Các tổ hợp **BỊ CẤM** (lỗi biên dịch): `abstract private`, `abstract static`, `abstract final` (`Bài 7`, tr. 29)!",
                "Lớp trừu tượng **vẫn có constructor** (dùng để khởi tạo các thuộc tính chung khi lớp con gọi `super(...)`). Ngược lại, `interface` **không có constructor**.",
                "Khai báo hợp lệ trong `interface` (`Bài 7`, tr. 52): `int X = 42;` (tự động thành `public static final int X = 42;`). Khai báo `int X;` (không gán giá trị) hoặc `private int X = 1;` là **lỗi biên dịch**!",
                "Nếu lớp con kế thừa lớp `abstract` (hoặc `implements` một `interface`) mà **không cài đặt đầy đủ** tất cả các phương thức `abstract`, lớp con đó bắt buộc cũng phải khai báo `abstract`.",
                "Khi nào chọn gì (`Bài 7`, tr. 54–55): chọn **Abstract Class** khi các lớp con **cùng bản chất** (`is-a`) và cần chia sẻ mã cài đặt / thuộc tính trạng thái chung; chọn **Interface** khi chỉ cần đặc tả **khả năng/vai trò chung** (`Comparable`, `Flyable`, `ActionListener`) cho các lớp khác bản chất hoặc cần đa kế thừa kiểu.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Kết hợp Abstract Class Shape và Interface Drawable",
                    "context": "Minh họa `Bài 7` (tr. 28, 45–46): `Circle` kế thừa `abstract class Shape` (chia sẻ trạng thái `name` và constructor) đồng thời thực thi `interface Drawable` (đặc tả hành vi vẽ).",
                    "analysis": "`Shape` không thể `new Shape(\"X\")` nhưng vẫn có constructor để `Circle` gọi `super(name)`. Trong `Circle`, phương thức `draw()` bắt buộc phải khai báo **`public`** (nếu bỏ `public` thành default sẽ lỗi biên dịch vì thu hẹp phạm vi của `interface`).",
                    "takeaway": "Một lớp Java vừa có thể `extends` 1 lớp (thường hoặc `abstract`) vừa `implements` nhiều `interface` (`extends` luôn viết TRƯỚC `implements`).",
                    "codeBlock": jcode(
                        """
interface Drawable {
    String COLOR_DEFAULT = "Black"; // Ngam dinh: public static final
    void draw();                    // Ngam dinh: public abstract
}

abstract class Shape {
    protected String name;
    public Shape(String name) {
        this.name = name;
    }
    public abstract double area();
}

public class Circle extends Shape implements Drawable {
    private double radius;

    public Circle(String name, double radius) {
        super(name);
        this.radius = radius;
    }

    @Override
    public double area() {
        return Math.PI * radius * radius;
    }

    @Override
    public void draw() { // Bat buoc public!
        System.out.println("Draw " + name + " (" + COLOR_DEFAULT + "), area=" + String.format("%.2f", area()));
    }

    public static void main(String[] args) {
        Drawable d = new Circle("C1", 2.0);
        d.draw();
    }
}
                        """,
                        "Kết hợp Abstract Class Shape và Interface Drawable",
                        "Circle.java",
                        [2, 3, 28, 33],
                    ),
                },
                {
                    "title": "Java 8 Interface: Giải quyết xung đột default method & gọi static method",
                    "context": "Minh họa `Bài 7` (tr. 57–65): lớp `HybridPrinter` cài đặt hai interface có trùng chữ ký `default void log()`.",
                    "analysis": "Nếu `HybridPrinter` không ghi đè `log()`, trình biên dịch báo lỗi Diamond Conflict. Trong bản ghi đè, có thể chỉ định rõ phiên bản muốn gọi bằng cú pháp `InterfaceA.super.log()`. Phương thức `static` trong interface chỉ gọi qua `InterfaceA.info()`.",
                    "takeaway": "Xung đột `default` method trong đa kế thừa interface được giải quyết tường minh bằng `@Override` + `InterfaceName.super.method()`.",
                    "codeBlock": jcode(
                        """
interface InterfaceA {
    default void log() { System.out.println("A.log"); }
    static void info() { System.out.println("InterfaceA static"); }
}

interface InterfaceB {
    default void log() { System.out.println("B.log"); }
}

public class HybridPrinter implements InterfaceA, InterfaceB {
    @Override
    public void log() {
        InterfaceA.super.log();
        InterfaceB.super.log();
    }

    public static void main(String[] args) {
        HybridPrinter hp = new HybridPrinter();
        hp.log();
        InterfaceA.info(); // Goi static method qua ten Interface
    }
}
                        """,
                        "Xử lý xung đột default method và gọi static method trong Java 8 Interface",
                        "HybridPrinter.java",
                        [13, 14, 20],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Kiểm tra tính hợp lệ các dòng khai báo trong Interface (Bài 7, Bài tập 4 tr. 52)",
                    "problem": "Trong một `interface`, xét 4 khai báo sau: (a) `public static int answer = 42;` (b) `int answer = 42;` (c) `final static int answer = 42;` (d) `protected int answer = 42;`. Khai báo nào hợp lệ, khai báo nào gây lỗi biên dịch?",
                    "steps": [
                        "Nhắc quy tắc: mọi trường trong `interface` đều ngầm định `public static final` và phải được khởi tạo ngay.",
                        "Xét (a) `public static int answer = 42;`: tự bổ sung `final`, có giá trị `42` → **Hợp lệ**.",
                        "Xét (b) `int answer = 42;`: tự bổ sung `public static final`, có giá trị `42` → **Hợp lệ**.",
                        "Xét (c) `final static int answer = 42;`: tự bổ sung `public`, có giá trị `42` → **Hợp lệ**.",
                        "Xét (d) `protected int answer = 42;`: dùng `protected` mâu thuẫn với `public` bắt buộc của interface → **Lỗi biên dịch**!",
                    ],
                    "result": "**(a), (b), (c) hợp lệ**; **(d) lỗi biên dịch** (`modifier protected not allowed here`).",
                    "note": "Tương tự, `private int x = 1;` hoặc `int x;` (không gán giá trị) trong `interface` đều gây lỗi biên dịch.",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Method Overloading và Method Overriding (m016, tr. 10)",
                    "headers": ["Tiêu chí", "Chồng phương thức (Overloading)", "Ghi đè phương thức (Overriding)"],
                    "rows": [
                        ["Phạm vi", "Trong cùng một lớp (hoặc lớp con thêm chữ ký mới)", "Giữa lớp cha và lớp con (kế thừa)"],
                        ["Chữ ký phương thức", "Cùng tên, **khác danh sách tham số**", "Cùng tên, **giống hệt danh sách tham số**"],
                        ["Kiểu trả về", "Có thể khác hoặc giống (không dùng để phân biệt)", "Phải giống hoặc kiểu con (*covariant*)"],
                        ["Chỉ định truy cập", "Tự do", "Không được chặt hơn lớp cha"],
                        ["Thời điểm liên kết", "Biên dịch (Compile-time / Static)", "Thực thi (Runtime / Dynamic Dispatch)"],
                        ["Áp dụng cho `static`/`private`/`final`?", "Có thể overload", "**KHÔNG** thể override"],
                    ],
                },
                {
                    "title": "So sánh Abstract Class và Interface (Bài 7, tr. 50–56 & m016, tr. 13–14)",
                    "headers": ["Tiêu chí", "Lớp trừu tượng (`abstract class`)", "Giao diện (`interface`)"],
                    "rows": [
                        ["Bản chất quan hệ", "`is-a` (cùng bản chất, khuôn mẫu lớp)", "`can-do` (đặc tả hành vi, có thể khác bản chất)"],
                        ["Số lượng kế thừa", "Đơn kế thừa (`extends` tối đa 1 lớp)", "Đa thực thi (`implements` nhiều interface)"],
                        ["Thuộc tính", "Mọi loại (`private`/`protected`/`public`, non-final)", "Chỉ hằng `public static final`"],
                        ["Phương thức", "Cả `abstract` và concrete (mọi modifier trừ `abstract private/static/final`)", "`public abstract`; từ Java 8 có thêm `default` & `static` (Java 9 có `private` helper)"],
                        ["Constructor", "**Có** (gọi qua `super()` từ lớp con)", "**Không có**"],
                        ["Ký hiệu UML", "Tên lớp/phương thức **in nghiêng**; kế thừa mũi tên nét liền tam giác rỗng", "Stereotype `<<interface>>`; thực thi mũi tên **nét đứt** tam giác rỗng"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Thu hẹp mức truy cập khi ghi đè (ví dụ lớp cha là `public void show()`, lớp con viết `void show()` không ghi `public`) → **lỗi biên dịch** `attempting to assign weaker access privileges`.",
                "Viết phương thức `abstract` nhưng lại có cặp ngoặc nhọn rỗng `public abstract void draw() {}` → **lỗi biên dịch** (phương thức `abstract` kết thúc bằng dấu `;`).",
                "Khai báo `interface C implements A` thay vì `interface C extends A` → **lỗi biên dịch** (`interface` kế thừa `interface` dùng `extends`!).",
                "Nhầm lẫn ghi đè `static` method của lớp cha là overriding — thực ra đó là **method hiding** và không có đa hình runtime.",
            ],
            "mcqTraps": [
                "**Bẫy lớp `abstract` không có phương thức `abstract`:** `abstract class Foo { void ok() {} }` **HOÀN TOÀN HỢP LỆ** và biên dịch được (nhưng vẫn không thể `new Foo()`).",
                "**Bẫy thiếu `public` khi implements interface:** Trong `interface I { void run(); }`, `run()` ngầm định là `public`. Lớp `class A implements I { void run() {} }` sẽ **LỖI BIÊN DỊCH** vì `void run()` có mức `default` hẹp hơn `public`!",
                "**Bẫy `@Override` khi đổi tham số:** Nếu lớp cha có `equals(Object o)` mà lớp con viết `equals(Student o)` (khác kiểu tham số), đó là **Overloading** chứ không phải Overriding (nếu gắn `@Override` trình biên dịch sẽ báo lỗi ngay).",
                "**Bẫy `final` trên lớp vs phương thức:** Lớp `final` cấm kế thừa, phương thức `final` cấm ghi đè, nhưng **vẫn có thể overload** phương thức `final`!",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(7, 7, "Bài 7: Ghi đè phương thức (Overriding) & Quy định"),
                sref(7, 17, "Bài 7: Từ khóa final & this vs super"),
                sref(7, 25, "Bài 7: Lớp trừu tượng & Tổ hợp từ khóa"),
                sref(7, 38, "Bài 7: Đơn/Đa kế thừa & Giao diện (Interface)"),
                sref(7, 56, "Bài 7: Java 8 default & static methods"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-07", "topicId": "it3100-tp-overriding-final"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 8 ----------------
        {
            "id": "it3100-les-08-polymorphism",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-08",
            "topicId": "it3100-tp-upcasting-downcasting",
            "order": 8,
            "title": "Bài 8: Đa hình, Chuyển kiểu đối tượng & Cơ chế Liên kết",
            "summary": "Thành thạo Upcasting, Downcasting và kiểm tra an toàn với instanceof; phân biệt tuyệt đối Liên kết tĩnh (Early Binding — static, private, final, thuộc tính) với Liên kết động (Late Binding — đa hình runtime trên phương thức ghi đè).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt **Upcasting** (tự động, luôn an toàn) và **Downcasting** (tường minh, có thể ném `ClassCastException` tại runtime).",
                "Sử dụng đúng toán tử **`instanceof`** để kiểm tra kiểu thực tế trước khi downcasting (nhớ rằng `null instanceof AnyClass` luôn trả `false`).",
                "Phân biệt **Liên kết tĩnh (Static / Early Binding)** tại compile-time và **Liên kết động (Dynamic / Late Binding)** tại runtime.",
                "Dự đoán chính xác kết quả khi gọi phương thức ghi đè, phương thức `static`, phương thức overload và truy cập **thuộc tính trùng tên (Field Hiding)** qua biến tham chiếu lớp cha.",
            ],
            "foundations": [
                "**Upcasting** (`Person p = new Employee();`) là nhìn nhận đối tượng lớp con qua biến tham chiếu lớp cha: Java tự động thực hiện và luôn an toàn (`Bài 8`, tr. 8–11). Nhờ upcasting, ta có thể đưa `Person`, `Employee`, `Manager` vào chung một mảng `Person[]`.",
                "Sau khi upcasting, biến tham chiếu lớp cha `p` chỉ nhìn thấy các thành viên khai báo ở kiểu **lớp cha** tại thời điểm biên dịch. Muốn gọi phương thức riêng chỉ có ở lớp con `Employee`, bắt buộc phải **Downcasting** tường minh `((Employee) p).getSalary()` sau khi kiểm tra `if (p instanceof Employee)` (`Bài 8`, tr. 12–14).",
                "**Liên kết tĩnh (Static / Early Binding)** quyết định lời gọi ngay tại **thời điểm biên dịch** dựa trên **kiểu khai báo của biến tham chiếu**: áp dụng cho phương thức `static`, `private`, `final`, các phiên bản overload và **tất cả các thuộc tính (Field Hiding)** (`Bài 8`, tr. 18–19).",
                "**Liên kết động (Dynamic / Late Binding)** quyết định lời gọi tại **thời điểm chạy (runtime)** dựa trên **kiểu thực tế của đối tượng trên Heap**: đây là cơ chế mặc định của Java cho mọi phương thức instance bị ghi đè, tạo nên sức mạnh của **Đa hình (Polymorphism)** (`Bài 8`, tr. 20–28).",
            ],
            "definitions": [
                {
                    "term": "Upcasting & Downcasting",
                    "definition": "**Upcasting**: chuyển tham chiếu từ lớp con lên lớp cha (tự động, an toàn). **Downcasting**: ép tham chiếu từ lớp cha xuống lớp con bằng `(SubClass) ref` (chỉ thành công tại runtime nếu đối tượng thực sự là thể hiện của `SubClass` hoặc con của nó).",
                },
                {
                    "term": "Toán tử instanceof",
                    "definition": "Kiểm tra đối tượng tại runtime có phải là thể hiện của một lớp/interface cụ thể (hoặc lớp con của nó) hay không. Trả về `boolean`; nếu vế trái là `null` thì luôn trả `false` (không ném `NullPointerException`).",
                },
                {
                    "term": "Liên kết tĩnh (Static / Early Binding)",
                    "definition": "Gắn lời gọi với mã thực thi ngay lúc biên dịch dựa theo **kiểu khai báo** của biến tham chiếu. Xảy ra với `static`, `private`, `final` method và thuộc tính (*field hiding*).",
                },
                {
                    "term": "Liên kết động (Dynamic / Late Binding / Dynamic Dispatch)",
                    "definition": "Trì hoãn quyết định phiên bản phương thức cho tới lúc chạy (runtime) dựa theo **kiểu thực sự của đối tượng**. Là nền tảng của đa hình đối tượng trong Java.",
                },
                {
                    "term": "Che khuất thuộc tính (Field Hiding)",
                    "definition": "Khi lớp con khai báo thuộc tính trùng tên với lớp cha, thuộc tính KHÔNG bị ghi đè đa hình; truy cập `ref.field` luôn lấy thuộc tính theo **kiểu khai báo của `ref`**!",
                },
            ],
            "keyPoints": [
                "Quy tắc vàng dự đoán output với `Parent ref = new Child();`:\n  - `ref.overriddenMethod()` → gọi bản của **`Child`** (Dynamic Binding).\n  - `ref.staticMethod()` → gọi bản của **`Parent`** (Static Binding — ví dụ `Human obj1 = new Boy(); obj1.walk();` in `\"Human walks\"`, `Bài 8`, tr. 19!).\n  - `ref.field` → lấy biến của **`Parent`** (Field Hiding — không đa hình!).\n  - `ref.childOnlyMethod()` → **Lỗi biên dịch** (vì kiểu khai báo `Parent` không có phương thức này).",
                "Downcasting sai kiểu (ví dụ `Person p = new Person(); Employee e = (Employee) p;` hoặc ép `Student` sang `Employee` qua biến `Person`): **biên dịch thành công**, nhưng **ném `ClassCastException` lúc chạy**!",
                "Ép kiểu giữa hai lớp **không có quan hệ kế thừa** (ví dụ `(String) new Integer(1)`) bị trình biên dịch phát hiện ngay thành **lỗi biên dịch** (*incompatible types*).",
                "Khi dùng `if / else if` với `instanceof` trong cây nhiều tầng (`Manager extends Employee extends Person`), phải đặt **lớp con (`Manager`) trước lớp cha (`Employee`)**, vì một `Manager` cũng là `instanceof Employee`!",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Tương phản trực tiếp: Dynamic Dispatch vs Static Method Hiding vs Field Hiding",
                    "context": "Mở rộng ví dụ `Human`/`Boy` trong `Bài 8` (tr. 19–21) để thấy rõ cả 3 cơ chế trong cùng một đoạn chương trình.",
                    "analysis": "Biến `h` có kiểu khai báo `Human` nhưng trỏ tới đối tượng thực `Boy`. Khi gọi `h.speak()` (instance method ghi đè), JVM dùng liên kết động → `Boy speaks`. Khi gọi `h.walk()` (`static`) và đọc `h.role` (field), trình biên dịch gắn cứng vào kiểu khai báo `Human` → `Human walks` và `Human`!",
                    "takeaway": "Trong Java, CHỈ phương thức instance (non-static, non-private, non-final) mới có đa hình runtime!",
                    "codeBlock": jcode(
                        """
class Human {
    String role = "Human";
    public static void walk() {
        System.out.println("Human walks");
    }
    public void speak() {
        System.out.println("Human speaks");
    }
}

public class Boy extends Human {
    String role = "Boy"; // Field hiding (KHONG phai overriding)
    public static void walk() { // Static method hiding
        System.out.println("Boy walks");
    }
    @Override
    public void speak() { // Overriding -> Dynamic Dispatch
        System.out.println("Boy speaks");
    }

    public static void main(String[] args) {
        Human h = new Boy(); // Upcasting
        h.speak();                  // Boy speaks  (Dynamic Binding)
        h.walk();                   // Human walks (Static Binding!)
        System.out.println(h.role); // Human       (Field Hiding!)
    }
}
                        """,
                        "So sánh Dynamic Dispatch, Static Binding và Field Hiding trên cùng biến upcast",
                        "Boy.java",
                        [22, 23, 24, 25],
                    ),
                },
                {
                    "title": "Đa hình qua mảng lớp cha và kiểm tra instanceof an toàn trước Downcasting",
                    "context": "Ví dụ kinh điển `Person / Employee / Manager` trong `Bài 8` (tr. 14, 21, 30).",
                    "analysis": "Vòng lặp gọi `p.getDetail()` tự động kích hoạt phiên bản đúng cho từng đối tượng (đa hình). Trước khi ép xuống `Manager` để gọi `getTeamSize()`, ta kiểm tra `p instanceof Manager` để tránh `ClassCastException`.",
                    "takeaway": "Luôn bọc downcast trong `if (obj instanceof TargetType)` — và sắp xếp nhánh `instanceof` từ lớp con cụ thể nhất lên lớp cha.",
                    "codeBlock": jcode(
                        """
class PersonRole {
    public String getDetail() { return "Person"; }
}
class EmployeeRole extends PersonRole {
    @Override
    public String getDetail() { return "Employee"; }
}
class ManagerRole extends EmployeeRole {
    @Override
    public String getDetail() { return "Manager"; }
    public int getTeamSize() { return 5; }
}

public class PolymorphismArrayDemo {
    public static void main(String[] args) {
        PersonRole[] arr = { new PersonRole(), new EmployeeRole(), new ManagerRole() };
        for (PersonRole p : arr) {
            System.out.print(p.getDetail());
            if (p instanceof ManagerRole) {
                ManagerRole m = (ManagerRole) p; // Downcasting an toan
                System.out.print(" (team=" + m.getTeamSize() + ")");
            }
            System.out.println();
        }
    }
}
                        """,
                        "Mảng đa hình PersonRole[] kết hợp instanceof và Downcasting an toàn",
                        "PolymorphismArrayDemo.java",
                        [18, 19, 20],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Phân biệt Lỗi biên dịch vs ClassCastException khi ép kiểu (Bài 8, Bài tập 1 tr. 22)",
                    "problem": "Cho `class Sandwich {}` và `class Sub extends Sandwich {}`. Xét 4 lệnh:\n(1) `Sandwich x = new Sandwich(); Sub y = new Sub();`\n(2) `x = y;`\n(3) `y = (Sub) x;`\n(4) `Sandwich s = new Sandwich(); Sub z = (Sub) s;`\nPhân tích kết quả biên dịch và chạy của từng lệnh.",
                    "steps": [
                        "Lệnh (2) `x = y;`: gán tham chiếu lớp con `Sub` cho biến lớp cha `Sandwich` → **Upcasting tự động, thành công** (lúc này `x` đang trỏ tới đối tượng thực là `Sub`).",
                        "Lệnh (3) `y = (Sub) x;`: Downcasting tường minh; tại runtime `x` đang thực sự trỏ tới một đối tượng `Sub` (từ bước 2) → **Biên dịch & chạy thành công**!",
                        "Lệnh (4) `Sub z = (Sub) s;`: Downcasting tường minh nên trình biên dịch chấp nhận (biên dịch thành công), nhưng tại runtime `s` đang trỏ tới đối tượng thuần `Sandwich` (không phải `Sub`) → **Ném `ClassCastException` lúc chạy**!",
                    ],
                    "result": "(2) & (3) **Chạy thành công**; (4) **Biên dịch được nhưng ném `ClassCastException` tại runtime**.",
                    "note": "Nếu viết `y = x;` mà KHÔNG có `(Sub)` sẽ bị **lỗi biên dịch** ngay cả khi `x` đang trỏ tới `Sub`!",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Liên kết tĩnh (Static Binding) và Liên kết động (Dynamic Binding) (Bài 8, tr. 18–20)",
                    "headers": ["Tiêu chí", "Liên kết tĩnh (Static / Early Binding)", "Liên kết động (Dynamic / Late Binding)"],
                    "rows": [
                        ["Thời điểm quyết định", "Lúc biên dịch (Compile-time)", "Lúc chạy chương trình (Run-time)"],
                        ["Dựa trên kiểu nào?", "Kiểu **khai báo** của biến tham chiếu", "Kiểu **thực tế** của đối tượng trên Heap"],
                        ["Áp dụng cho", "`static`, `private`, `final` methods; Overloading; Thuộc tính (Fields)", "Phương thức instance bị ghi đè (Overriding — mặc định trong Java)"],
                        ["Hiệu năng", "Nhanh hơn", "Chậm hơn một chút (tra bảng vtable), nhưng linh hoạt và mở rộng tốt"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng `Human h = new Boy(); h.walk();` (với `walk()` là `static`) sẽ gọi `Boy.walk()` — sai, `static` dùng liên kết tĩnh nên gọi `Human.walk()`!",
                "Nghĩ rằng thuộc tính cũng đa hình như phương thức — sai, Java **không có đa hình cho thuộc tính** (Field Hiding dùng kiểu khai báo).",
                "Ép kiểu xuống lớp con mà quên kiểm tra `instanceof`, dẫn đến `ClassCastException` khi gặp đối tượng thuộc nhánh anh em hoặc lớp cha thuần.",
                "Đặt nhánh `if (p instanceof Person)` trước `else if (p instanceof Employee)` làm nhánh `Employee` không bao giờ chạy được.",
            ],
            "mcqTraps": [
                "**Bẫy `null instanceof String`:** Biểu thức `String s = null; System.out.println(s instanceof String);` KHÔNG ném `NullPointerException` mà trả về **`false`** (`Bài 8`, tr. 14)!",
                "**Bẫy gọi phương thức bị ghi đè trong constructor lớp cha:** Khi constructor lớp cha gọi một phương thức instance đã bị lớp con override, Java vẫn dùng **Dynamic Dispatch** gọi bản của lớp con TRƯỚC khi thuộc tính của lớp con kịp khởi tạo (nên thuộc tính `int` của lớp con lúc đó là `0`, tham chiếu là `null`)!",
                "**Bẫy overload chọn theo kiểu khai báo:** Nếu lớp `Test` có `void f(Animal a)` và `void f(Dog d)`, thì với `Animal a = new Dog(); test.f(a);` sẽ gọi **`f(Animal)`** vì overloading phân giải ở compile-time theo kiểu khai báo của `a`!",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(8, 8, "Bài 8: Upcasting, Downcasting & instanceof"),
                sref(8, 18, "Bài 8: Liên kết tĩnh (ví dụ Human/Boy static)"),
                sref(8, 20, "Bài 8: Liên kết động & Đa hình"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-08", "topicId": "it3100-tp-binding-polymorphism"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
    ]


def build_lessons_part3() -> list[dict[str, Any]]:
    """Lessons 9 to 12 (CH9 - CH12)."""
    return [
        # ---------------- LESSON 9 ----------------
        {
            "id": "it3100-les-09-generics-collections",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-09",
            "topicId": "it3100-tp-generics-basics",
            "order": 9,
            "title": "Bài 9: Lập trình tổng quát (Generics) & Java Collections Framework",
            "summary": "Làm chủ Generics (lớp/phương thức tổng quát, giới hạn kiểu, Type Erasure), kiến trúc Java Collections Framework (List, Set, Map, Iterator, Comparable/Comparator), tính bất biến của Generics và ký tự đại diện Wildcard (?, ? extends, ? super).",
            "examPriority": "CORE",
            "objectives": [
                "Giải thích ưu điểm của **Generics** (từ Java 1.5) so với dùng `Object` thô: kiểm tra kiểu tại compile-time, loại bỏ ép kiểu thủ công, tránh `ClassCastException` lúc chạy.",
                "Viết được **lớp tổng quát** (`class Box<T>`), **phương thức tổng quát** (`<T> void print(T[] arr)`) và **giới hạn kiểu** (`<T extends Number & Comparable<T>>`).",
                "Phân biệt các giao diện cốt lõi trong **Java Collections Framework**: `List`, `Set` (`SortedSet`), `Map` (`SortedMap`) và chọn đúng lớp cài đặt (`ArrayList`, `LinkedList`, `HashSet`, `TreeSet`, `HashMap`, `TreeMap`).",
                "Sử dụng `Iterator` để duyệt/xóa an toàn và phân biệt `Comparable` (`compareTo`) với `Comparator` (`compare`).",
                "Giải thích **tính bất biến (invariance)** của Generics và vận dụng đúng **Wildcard** (`<?>`, `<? extends T>`, `<? super T>`).",
            ],
            "foundations": [
                "Trước Java 1.5, cấu trúc dữ liệu dùng `Object` nên lỗi sai kiểu chỉ lộ ra khi chạy dưới dạng `ClassCastException`. **Generics** tham số hóa kiểu dữ liệu bằng tham số kiểu (`T`, `E`, `K`, `V`, `N`), giúp trình biên dịch kiểm tra an toàn kiểu ngay lúc biên dịch (`Bài 9`, tr. 9–14).",
                "Trong Java, **Generics KHÔNG chấp nhận kiểu nguyên thủy** (`ArrayList<int>` là lỗi biên dịch → phải dùng lớp bao `ArrayList<Integer>`) và thực thi theo cơ chế **Type Erasure** (xóa thông tin kiểu tổng quát khi biên dịch thành Bytecode, thay `T` bằng `Object` hoặc cận trên `extends`).",
                "**Java Collections Framework** gồm 2 nhánh giao diện gốc tách biệt: `Collection<E>` (cha của `List<E>`, `Set<E>`, `Queue<E>`) và **`Map<K, V>`** (**KHÔNG** kế thừa `Collection`! — `Bài 9`, tr. 26–37).",
                "**Tính bất biến của Generics (`Bài 9`, tr. 57–63):** Dù `Dog extends Animal`, **`ArrayList<Dog>` KHÔNG phải lớp con của `ArrayList<Animal>`**! Viết `ArrayList<Animal> list = new ArrayList<Dog>();` là **lỗi biên dịch**. Giải pháp là dùng **Wildcard**: `List<?>` (kiểu bất kỳ), `List<? extends Animal>` (đọc ra kiểu `Animal`), `List<? super Dog>` (ghi vào kiểu `Dog`).",
            ],
            "definitions": [
                {
                    "term": "Lớp tổng quát & Phương thức tổng quát",
                    "definition": "**Lớp tổng quát** khai báo tham số kiểu ở tên lớp (`class Stack<E>`). **Phương thức tổng quát** khai báo tham số kiểu `<T>` đặt **ngay trước kiểu trả về** (ví dụ `public static <T> void printArray(T[] a)`), có thể nằm trong cả lớp thường lẫn lớp tổng quát.",
                },
                {
                    "term": "Giới hạn kiểu (Bounded Type Parameter)",
                    "definition": "Cú pháp `<T extends SuperClass & Interface1 & Interface2>` giới hạn `T` phải là lớp con của `SuperClass` và thực thi các interface chỉ định. Lưu ý: kể cả với `interface`, vẫn dùng từ khóa **`extends`** (KHÔNG dùng `implements`) và tên lớp (nếu có) phải đặt **đầu tiên** (`Bài 9`, tr. 18).",
                },
                {
                    "term": "List vs Set vs Map",
                    "definition": "**List**: có thứ tự chỉ số, **cho phép trùng lặp** (`ArrayList`, `LinkedList`). **Set**: **không cho phép phần tử trùng lặp** (`HashSet`, `LinkedHashSet`, `TreeSet`). **Map**: lưu cặp **khóa – giá trị** (`K -> V`), khóa duy nhất (`HashMap`, `LinkedHashMap`, `TreeMap`), KHÔNG kế thừa `Collection`.",
                },
                {
                    "term": "Comparable vs Comparator",
                    "definition": "`Comparable<T>` (gói `java.lang`) định nghĩa thứ tự tự nhiên **bên trong lớp** qua `int compareTo(T other)`. `Comparator<T>` (gói `java.util`) định nghĩa bộ so sánh **bên ngoài** qua `int compare(T o1, T o2)`, cho phép tạo nhiều tiêu chí sắp xếp khác nhau (`Bài 9`, tr. 51–55).",
                },
                {
                    "term": "Wildcard (?, ? extends T, ? super T)",
                    "definition": "`?` khớp mọi kiểu (không thể `add` ngoại trừ `null`); `? extends T` (*upper bounded*) chấp nhận `T` và lớp con của `T` (chỉ đọc an toàn kiểu `T`); `? super T` (*lower bounded*) chấp nhận `T` và lớp cha của `T` (ghi an toàn kiểu `T`).",
                },
            ],
            "keyPoints": [
                "Quy ước đặt tên tham số kiểu (`Bài 9`, tr. 14): `E` (Element), `K` (Key), `V` (Value), `T` (Type), `N` (Number).",
                "So sánh `Array` vs `Collection` (`Bài 9`, tr. 27): `Array` có kích thước cố định, chứa được cả nguyên thủy và đối tượng; `Collection` tự động co giãn kích thước, chỉ chứa **đối tượng** (dùng Wrapper cho số nguyên thủy).",
                "Bẫy `List<?>` (`Bài 9`, tr. 62): `ArrayList<?> list = new ArrayList<String>(); list.add(\"a1\");` → **LỖI BIÊN DỊCH**! Vì trình biên dịch không biết kiểu phần tử thật của `list` là gì nên cấm `add(...)` (chỉ duy nhất `list.add(null)` hợp lệ).",
                "Hệ quả của **Type Erasure**: KHÔNG thể viết `new T()`, `new T[10]`, `obj instanceof List<String>`, hoặc tạo hai phương thức overload chỉ khác tham số kiểu như `void f(List<String> a)` và `void f(List<Integer> a)` (cả hai đều bị xóa thành `f(List)` → lỗi biên dịch!).",
                "`HashSet`/`HashMap` không đảm bảo thứ tự; `LinkedHashSet`/`LinkedHashMap` giữ thứ tự chèn; `TreeSet`/`TreeMap` tự động sắp xếp tăng dần (theo `Comparable` hoặc `Comparator`) và không chấp nhận khóa `null`.",
                "Xóa phần tử trong lúc đang duyệt bằng vòng `for-each` sẽ ném `ConcurrentModificationException` — phải dùng `Iterator.remove()` (`Bài 9`, tr. 48–50).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Phương thức tổng quát, Giới hạn kiểu và Wildcard ? extends",
                    "context": "Tổng hợp `Bài 9` (tr. 16, 18–19, 61–65): so sánh cách viết phương thức tổng quát nhận mọi kiểu `Number` với Wildcard `List<? extends Number>`.",
                    "analysis": "`sumList(List<? extends Number> list)` chấp nhận cả `List<Integer>` lẫn `List<Double>` (điều mà `List<Number>` không làm được do tính bất biến của Generics). Tuy nhiên bên trong `sumList`, ta chỉ có thể **đọc** phần tử ra dưới dạng `Number`, không thể gọi `list.add(10)`.",
                    "takeaway": "Ghi nhớ nguyên tắc **PECS** (*Producer Extends, Consumer Super*): chỉ đọc → `? extends T`; chỉ ghi → `? super T`.",
                    "codeBlock": jcode(
                        """
import java.util.Arrays;
import java.util.List;

public class GenericsWildcardDemo {
    public static <T extends Comparable<T>> T maxOf(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    public static double sumNumbers(List<? extends Number> list) {
        double total = 0.0;
        for (Number n : list) {
            total += n.doubleValue();
        }
        // list.add(10); // LOI BIEN DICH: khong duoc add vao ? extends Number
        return total;
    }

    public static void main(String[] args) {
        List<Integer> ints = Arrays.asList(1, 2, 3);
        List<Double> dbls = Arrays.asList(1.5, 2.5);
        System.out.println("max=" + maxOf("Java", "OOP"));
        System.out.println("sumInts=" + sumNumbers(ints));
        System.out.println("sumDbls=" + sumNumbers(dbls));
    }
}
                        """,
                        "Bounded Generic Method và Upper-Bounded Wildcard (? extends Number)",
                        "GenericsWildcardDemo.java",
                        [5, 9, 14],
                    ),
                },
                {
                    "title": "Duyệt Collection với Iterator và sắp xếp với Comparator",
                    "context": "Ví dụ chuẩn trong `Bài 9` (tr. 50–55) về xóa an toàn bằng `Iterator` và sắp xếp danh sách đối tượng `Person` theo tuổi bằng `Comparator`.",
                    "analysis": "`Collections.sort(people, new AgeComparator())` sắp xếp linh hoạt theo tuổi mà không cần sửa mã lớp `Person`. Dùng `Iterator.remove()` xóa phần tử thỏa điều kiện mà không gây `ConcurrentModificationException`.",
                    "takeaway": "`Comparator` cho phép định nghĩa nhiều tiêu chí sắp xếp tách rời khỏi lớp dữ liệu.",
                    "codeBlock": jcode(
                        """
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;

class Member {
    String name;
    int age;
    Member(String name, int age) {
        this.name = name;
        this.age = age;
    }
    @Override
    public String toString() {
        return name + "(" + age + ")";
    }
}

public class CollectionComparatorDemo {
    public static void main(String[] args) {
        List<Member> list = new ArrayList<>();
        list.add(new Member("An", 22));
        list.add(new Member("Binh", 19));
        list.add(new Member("Chi", 20));

        Collections.sort(list, new Comparator<Member>() {
            @Override
            public int compare(Member a, Member b) {
                return Integer.compare(a.age, b.age);
            }
        });

        Iterator<Member> it = list.iterator();
        while (it.hasNext()) {
            if (it.next().age < 20) {
                it.remove(); // Xoa an toan bang Iterator
            }
        }
        System.out.println(list); // [Chi(20), An(22)]
    }
}
                        """,
                        "Sắp xếp với Comparator và xóa phần tử an toàn với Iterator",
                        "CollectionComparatorDemo.java",
                        [27, 34, 37],
                    ),
                },
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết thao tác trên ArrayList (Bài 9, Bài tập 1 tr. 46)",
                    "problem": "Khởi tạo `ArrayList<String> names = new ArrayList<>();` rồi thực hiện lần lượt:\n1. `names.add(\"A\"); names.add(\"B\"); names.add(\"C\");`\n2. `names.add(1, \"D\");`\n3. `names.set(2, \"E\");`\n4. `names.remove(0);`\nXác định nội dung cuối cùng của `names`.",
                    "steps": [
                        "Sau bước 1: `[\"A\", \"B\", \"C\"]` (chỉ số 0, 1, 2).",
                        "Bước 2 `add(1, \"D\")`: chèn `\"D\"` vào vị trí 1 và dịch phải các phần tử từ vị trí 1 → `[\"A\", \"D\", \"B\", \"C\"]`.",
                        "Bước 3 `set(2, \"E\")`: **ghi đè** phần tử tại vị trí 2 (`\"B\"` → `\"E\"`), không đổi kích thước → `[\"A\", \"D\", \"E\", \"C\"]`.",
                        "Bước 4 `remove(0)`: xóa phần tử ở vị trí 0 (`\"A\"`) và dịch trái phần còn lại → `[\"D\", \"E\", \"C\"]`.",
                    ],
                    "result": "`names` chứa **`[\"D\", \"E\", \"C\"]`** (kích thước `size() = 3`).",
                    "note": "Phân biệt `add(idx, val)` (chèn, tăng size) với `set(idx, val)` (thay thế, giữ nguyên size)!",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh các lớp cài đặt tiêu biểu trong Java Collections Framework (Bài 9, tr. 39–43)",
                    "headers": ["Lớp cài đặt", "Giao diện", "Trùng lặp?", "Thứ tự phần tử", "Lưu ý hiệu năng / `null`"],
                    "rows": [
                        ["`ArrayList`", "`List`", "Cho phép", "Theo chỉ số chèn", "Truy cập ngẫu nhiên $O(1)$; chèn/xóa giữa $O(n)$"],
                        ["`LinkedList`", "`List`, `Deque`", "Cho phép", "Theo thứ tự chèn", "Chèn/xóa đầu-cuối $O(1)$; truy cập theo chỉ số $O(n)$"],
                        ["`HashSet`", "`Set`", "Không", "Không đảm bảo", "Tìm/thêm/xóa TB $O(1)$; cho phép 1 `null`"],
                        ["`LinkedHashSet`", "`Set`", "Không", "Giữ thứ tự chèn", "Bảng băm + danh sách liên kết kép"],
                        ["`TreeSet`", "`SortedSet`", "Không", "Tăng dần (cây đỏ-đen)", "Thao tác $O(\\log n)$; không chứa `null`"],
                        ["`HashMap`", "`Map`", "Key duy nhất", "Không đảm bảo", "Cho phép 1 key `null`, nhiều value `null`"],
                        ["`TreeMap`", "`SortedMap`", "Key duy nhất", "Sắp xếp theo Key", "Không cho phép key `null`"],
                    ],
                },
                {
                    "title": "So sánh Wildcard: <?> vs <? extends T> vs <? super T> (Bài 9, tr. 60–65)",
                    "headers": ["Cú pháp", "Chấp nhận kiểu đối số", "Đọc phần tử ra kiểu", "Có thể `add(new T())`?"],
                    "rows": [
                        ["`List<T>`", "Chỉ đúng `List<T>` (bất biến)", "`T`", "Có"],
                        ["`List<?>`", "Mọi `List<...>`", "`Object`", "Không (chỉ `add(null)`)"],
                        ["`List<? extends T>`", "`List<T>` và `List<SubT>`", "`T`", "Không (chỉ `add(null)`)"],
                        ["`List<? super T>`", "`List<T>` và `List<SuperT>`", "`Object`", "Có (thêm được `T` và `SubT`)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Viết `ArrayList<Parent> list = new ArrayList<Child>();` tưởng rằng Generics có tính hiệp biến như mảng (`Parent[] a = new Child[3]`) → **lỗi biên dịch**!",
                "Viết `ArrayList<int>` dùng kiểu nguyên thủy thay cho `ArrayList<Integer>` → **lỗi biên dịch**.",
                "Nghĩ rằng `Map` kế thừa giao diện `Collection` — thực tế `Map` là nhánh giao diện **độc lập**, không có phương thức `add()`, mà dùng `put(key, value)`.",
                "Cố gọi `list.add(\"abc\")` trên biến `List<?>` hoặc `List<? extends Object>` → **lỗi biên dịch**.",
            ],
            "mcqTraps": [
                "**Bẫy `ArrayList.remove(int)` vs `remove(Object)`:** Với `List<Integer> list = new ArrayList<>(List.of(10, 20, 1));`, gọi `list.remove(1)` sẽ xóa **chỉ số 1** (phần tử `20`), KHÔNG phải xóa giá trị `1`! Muốn xóa giá trị `1` phải gọi `list.remove(Integer.valueOf(1))`!",
                "**Bẫy `Map.put` trùng khóa:** Gọi `map.put(\"k\", 1); map.put(\"k\", 2);` KHÔNG ném ngoại lệ mà **ghi đè** giá trị cũ bằng `2` và trả về giá trị cũ `1`.",
                "**Bẫy Type Erasure trong `catch` / `instanceof`:** Không thể kiểm tra `if (x instanceof ArrayList<String>)` (phải viết `instanceof ArrayList<?>`) và lớp tổng quát không được kế thừa `Throwable`/`Exception`.",
                "**Bẫy `Set.add()` với lớp tự định nghĩa:** `HashSet` kiểm tra trùng lặp dựa trên `hashCode()` và `equals()`; nếu lớp tự định nghĩa không override cả hai, hai đối tượng cùng nội dung vẫn bị coi là khác nhau!",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(9, 6, "Bài 9: Khái niệm Generics, Lớp & Phương thức tổng quát"),
                sref(9, 18, "Bài 9: Giới hạn kiểu dữ liệu tổng quát"),
                sref(9, 24, "Bài 9: Java Collections Framework (List, Set, Map)"),
                sref(9, 48, "Bài 9: Iterator & Comparator"),
                sref(9, 57, "Bài 9: Bất biến Generics & Wildcard"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-09", "topicId": "it3100-tp-generics-wildcards"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 10 ----------------
        {
            "id": "it3100-les-10-exceptions",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-10",
            "topicId": "it3100-tp-exception-hierarchy",
            "order": 10,
            "title": "Bài 10: Ngoại lệ và Xử lý ngoại lệ",
            "summary": "Nắm chắc cây phân cấp Throwable (Error, Checked Exception, Unchecked RuntimeException), cơ chế try/catch/finally, quy tắc thứ tự bắt ngoại lệ, phân biệt throw vs throws, quy tắc ngoại lệ khi ghi đè và cách tạo Custom Exception.",
            "examPriority": "CORE",
            "objectives": [
                "Vẽ đúng cây phân cấp ngoại lệ Java: `Object → Throwable → {Error, Exception → RuntimeException}` và phân loại chính xác **Checked** vs **Unchecked Exception**.",
                "Trình bày luồng thực thi của `try / catch / finally` (kể cả khi có hoặc không có ngoại lệ, hoặc khi có `return` bên trong `try`/`catch`).",
                "Áp dụng quy tắc **thứ tự các khối `catch`**: lớp con phải đặt trước lớp cha để tránh lỗi biên dịch.",
                "Phân biệt chính xác từ khóa **`throw`** (tung đối tượng ngoại lệ) và **`throws`** (ủy nhiệm khai báo ở đầu phương thức).",
                "Áp dụng quy tắc **ủy nhiệm ngoại lệ khi ghi đè phương thức** và viết đúng lớp **ngoại lệ tự định nghĩa (Custom Exception)**.",
            ],
            "foundations": [
                "**Ngoại lệ (Exception)** là sự kiện bất thường xảy ra lúc chạy làm phá vỡ luồng bình thường của chương trình (`Bài 10`, tr. 6). Mọi đối tượng ngoại lệ trong Java đều kế thừa từ **`java.lang.Throwable`** (`Bài 10`, tr. 16, 22).",
                "Cây phân cấp chia thành 2 nhóm hành vi biên dịch (`Bài 10`, tr. 22–27):\n  - **Unchecked (không bắt buộc xử lý lúc biên dịch):** gồm `Error` (lỗi hệ thống nghiêm trọng như `OutOfMemoryError`, `StackOverflowError`) và `RuntimeException` cùng các lớp con (`NullPointerException`, `ArithmeticException`, `ArrayIndexOutOfBoundsException`, `ClassCastException`, `NumberFormatException`).\n  - **Checked (BẮT BUỘC `try-catch` hoặc khai báo `throws`):** mọi lớp con khác của `Exception` không thuộc `RuntimeException` (như `IOException`, `FileNotFoundException`, `SQLException`, `ClassNotFoundException`).",
                "Với nhiều khối `catch` (`Bài 10`, tr. 30–32), `ExceptionType1` **phải là lớp con hoặc ngang hàng** với `ExceptionType2`. Đặt `catch (Exception e)` trước `catch (NumberFormatException e)` là **lỗi biên dịch** (*exception has already been caught*)!",
                "Khối **`finally`** luôn được thực thi bất kể khối `try` có ném ngoại lệ hay không, thậm chí kể cả khi trong `try` hoặc `catch` có lệnh `return` (`Bài 10`, tr. 35–38). Trường hợp duy nhất `finally` không chạy là khi JVM bị tắt đột ngột (ví dụ `System.exit(0)`).",
            ],
            "definitions": [
                {
                    "term": "Checked Exception vs Unchecked Exception",
                    "definition": "**Checked Exception** bị trình biên dịch kiểm tra gắt gao: phải bắt bằng `try-catch` hoặc ủy nhiệm bằng `throws`. **Unchecked Exception** (`RuntimeException` và `Error`) không bắt buộc khai báo/bắt lúc biên dịch (thường do lỗi logic lập trình hoặc lỗi hệ thống).",
                },
                {
                    "term": "throw vs throws",
                    "definition": "`throw` đặt **trong thân phương thức** để trực tiếp ném ra một **đối tượng** ngoại lệ (`throw new IllegalArgumentException(\"...\");`). `throws` đặt **ở phần khai báo (header) phương thức** để ủy nhiệm một hoặc nhiều **tên lớp** ngoại lệ cho nơi gọi xử lý (`void read() throws IOException, SQLException`).",
                },
                {
                    "term": "Ủy nhiệm & Lan truyền ngoại lệ (Propagation)",
                    "definition": "Nếu phương thức `C()` phát sinh ngoại lệ mà không bắt, ngoại lệ sẽ tự động lan truyền ngược lên chuỗi lời gọi `C() → B() → A() → main()` cho đến khi gặp khối `catch` khớp hoặc làm dừng chương trình kèm stack trace (`Bài 10`, tr. 49–50).",
                },
                {
                    "term": "Ngoại lệ tự định nghĩa (Custom Exception)",
                    "definition": "Lớp ngoại lệ do lập trình viên tự tạo bằng cách kế thừa `Exception` (tạo Checked Exception — khuyến nghị theo `Bài 10`, tr. 26, 55) hoặc `RuntimeException`, thường cung cấp constructor truyền thông điệp qua `super(message)`.",
                },
            ],
            "keyPoints": [
                "Các phương thức quan trọng của `Throwable` (`Bài 10`, tr. 23): `getMessage()` (lấy chuỗi thông điệp lỗi) và `printStackTrace()` (in tên lớp ngoại lệ, thông điệp và vết ngăn xếp lời gọi).",
                "**Quy tắc kế thừa & ủy nhiệm ngoại lệ khi Overriding (`Bài 10`, tr. 51–52):** Phương thức ghi đè ở lớp con **CHỈ được ủy nhiệm các Checked Exception cùng loại hoặc là lớp con** của các ngoại lệ mà phương thức lớp cha khai báo `throws` (hoặc không `throws` gì cả). Nếu lớp cha không `throws` checked exception nào, lớp con **không được phép** `throws` checked exception mới (nhưng vẫn được `throws` `RuntimeException`)!",
                "Khối `try` không thể đứng một mình — bắt buộc đi kèm ít nhất 1 khối `catch` **hoặc** 1 khối `finally` (`try-finally` không có `catch` vẫn hợp lệ!).",
                "Nếu cả `try` (hoặc `catch`) và `finally` đều có lệnh `return`, giá trị trả về từ `finally` sẽ **ghi đè** giá trị trả về trước đó (một bẫy output nổi tiếng!).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Thứ tự nhiều khối catch, khối finally và Custom Exception",
                    "context": "Minh họa `Bài 10` (tr. 30–37, 55–57) cách đặt lớp con trước lớp cha và định nghĩa ngoại lệ kiểm tra nghiệp vụ `InvalidScoreException`.",
                    "analysis": "`InvalidScoreException` kế thừa `Exception` nên là Checked Exception: `validateScore` bắt buộc khai báo `throws InvalidScoreException`. Trong `main`, khối `catch (InvalidScoreException e)` đặt trước `catch (Exception e)` nên biên dịch sạch; khối `finally` luôn chạy cuối cùng.",
                    "takeaway": "Luôn sắp xếp các khối `catch` từ cụ thể nhất (lớp con) đến tổng quát nhất (lớp cha).",
                    "codeBlock": jcode(
                        """
class InvalidScoreException extends Exception {
    public InvalidScoreException(String message) {
        super(message);
    }
}

public class ExceptionFlowDemo {
    static void validateScore(int score) throws InvalidScoreException {
        if (score < 0 || score > 10) {
            throw new InvalidScoreException("Diem khong hop le: " + score);
        }
        System.out.println("Diem hop le: " + score);
    }

    public static void main(String[] args) {
        try {
            validateScore(12);
            System.out.println("Khong bao gio in dong nay");
        } catch (InvalidScoreException e) {
            System.out.println("Bat loi cu the: " + e.getMessage());
        } catch (Exception e) {
            System.out.println("Bat loi tong quat");
        } finally {
            System.out.println("Finally luon chay!");
        }
    }
}
                        """,
                        "Custom Checked Exception, thứ tự catch đúng và khối finally",
                        "ExceptionFlowDemo.java",
                        [8, 10, 19, 23],
                    ),
                }
            ],
            "workedCalculations": [
                {
                    "title": "Bẫy thứ tự catch lớp cha trước lớp con (m016, Bài 5 tr. 39)",
                    "problem": "Cho `class Base extends Exception {}` và `class Derived extends Base {}`. Trong `main`: `try { throw new Derived(); } catch (Base b) { System.out.println(\"Base\"); } catch (Derived d) { System.out.println(\"Derived\"); }`. Kết quả biên dịch và chạy là gì?",
                    "steps": [
                        "Kiểm tra quan hệ kế thừa: `Derived` là **lớp con** của `Base`.",
                        "Khối `catch (Base b)` đứng **trước** `catch (Derived d)`.",
                        "Mọi đối tượng `Derived` đều đã bị bắt bởi `catch (Base b)` ở trên, khiến khối `catch (Derived d)` trở nên **không bao giờ chạm tới được** (*unreachable*).",
                        "Trình biên dịch Java coi đây là lỗi nghiêm trọng ngay lúc biên dịch.",
                    ],
                    "result": "**LỖI BIÊN DỊCH** (`error: exception Derived has already been caught`). Muốn chạy đúng phải đảo `catch (Derived d)` lên trước `catch (Base b)`.",
                    "note": "Đây là câu hỏi kinh điển xuất hiện lặp lại cả trong slide `Bài 10` tr. 31 lẫn `m016` tr. 39!",
                },
                {
                    "title": "Truy vết return bên trong try kết hợp finally",
                    "problem": "Cho phương thức:\n```java\nstatic int compute() {\n    try { return 1; }\n    finally { System.out.print(\"F-\"); }\n}\n```\nKhi chạy `System.out.println(compute());`, màn hình in gì?",
                    "steps": [
                        "Khối `try` đánh giá biểu thức `return 1;` và chuẩn bị trả về giá trị `1`.",
                        "Trước khi thực sự thoát khỏi phương thức `compute()`, JVM **bắt buộc chạy khối `finally`** → in ra `F-`.",
                        "Hoàn tất `finally`, phương thức trả về giá trị `1` cho `main`, `System.out.println` in tiếp `1`.",
                    ],
                    "result": "Màn hình in ra: **`F-1`**.",
                    "note": "Nếu khối `finally` cũng có `return 2;`, kết quả trả về sẽ bị ghi đè thành **`2`** (in `F-2`)!",
                },
            ],
            "comparisonTables": [
                {
                    "title": "Phân loại 3 nhánh chính trong cây Throwable (Bài 10, tr. 22–27)",
                    "headers": ["Nhánh", "Checked / Unchecked", "Bắt buộc xử lý lúc compile?", "Ví dụ điển hình"],
                    "rows": [
                        ["`Error`", "Unchecked", "Không (lỗi hệ thống không phục hồi)", "`OutOfMemoryError`, `StackOverflowError`, `VirtualMachineError`"],
                        ["`RuntimeException`", "Unchecked", "Không (lỗi logic lập trình)", "`NullPointerException`, `ArithmeticException`, `ClassCastException`, `ArrayIndexOutOfBoundsException`, `NumberFormatException`"],
                        ["`Exception` khác", "**Checked**", "**Có** (`try-catch` hoặc `throws`)", "`IOException`, `FileNotFoundException`, `SQLException`, `ClassNotFoundException`"],
                    ],
                },
                {
                    "title": "So sánh throw và throws (Bài 10, tr. 41–48)",
                    "headers": ["Tiêu chí", "`throw`", "`throws`"],
                    "rows": [
                        ["Vị trí đặt", "Bên trong thân phương thức / khối lệnh", "Ngay sau danh sách tham số ở header phương thức"],
                        ["Theo sau bởi", "Một **đối tượng** thể hiện (`new MyException()`)", "Một hoặc nhiều **tên lớp** ngoại lệ cách nhau bằng dấu `,`"],
                        ["Tác dụng", "Thực sự phát sinh (tung) ngoại lệ ngay lập tức", "Khai báo ủy nhiệm ngoại lệ cho bên gọi xử lý"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Đặt khối `catch (Exception e)` phía trên các khối `catch` con như `IOException`, `ArithmeticException` → **lỗi biên dịch**.",
                "Nghĩ rằng `RuntimeException` là Checked Exception (nhầm vì nó kế thừa `Exception`) — nhớ rằng `RuntimeException` và mọi con của nó là **Unchecked**!",
                "Viết phương thức lớp con ghi đè có `throws IOException` khi phương thức lớp cha không khai báo `throws IOException` → **lỗi biên dịch**.",
                "Nhầm lẫn dùng `throw IOException;` thay vì `throw new IOException();`.",
            ],
            "mcqTraps": [
                "**Bẫy `NumberFormatException`:** `NumberFormatException` kế thừa `IllegalArgumentException → RuntimeException` nên là **Unchecked** (không bắt buộc `try-catch`).",
                "**Bẫy `try-finally` không có `catch`:** Đoạn mã `try { ... } finally { ... }` **BIÊN DỊCH HỢP LỆ** hoàn toàn (không bắt buộc có `catch`).",
                "**Bẫy `finally` với `System.exit(0)`:** Nếu trong `try` gọi `System.exit(0)`, JVM tắt ngay lập tức và khối `finally` **KHÔNG** chạy!",
                "**Bẫy lớp con bỏ `throws`:** Nếu lớp cha khai báo `void read() throws IOException`, lớp con ghi đè `void read()` (**không** khai báo `throws` gì) là **HOÀN TOÀN HỢP LỆ** (thu hẹp tập ngoại lệ được phép).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(10, 16, "Bài 10: Xử lý ngoại lệ & 5 từ khóa"),
                sref(10, 22, "Bài 10: Cây phân cấp Throwable"),
                sref(10, 30, "Bài 10: Nhiều khối catch & khối finally"),
                sref(10, 41, "Bài 10: Ủy nhiệm throws & Kế thừa ngoại lệ"),
                sref(10, 55, "Bài 10: Tạo ngoại lệ tự định nghĩa"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-10", "topicId": "it3100-tp-try-catch-finally"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 11 ----------------
        {
            "id": "it3100-les-11-javafx-gui",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-11",
            "topicId": "it3100-tp-javafx-architecture",
            "order": 11,
            "title": "Bài 11: Lập trình giao diện đồ họa GUI với JavaFX",
            "summary": "Hiểu kiến trúc 3 tầng của ứng dụng JavaFX (Stage, Scene, Scene Graph & Nodes), vòng đời Application (init, start, stop), các Layout Panes chính, quy trình xử lý sự kiện 4 bước (Capturing Filter & Bubbling Handler) và tách biệt giao diện FXML với Controller qua SceneBuilder.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Phân biệt 3 thành phần cấu trúc chính của ứng dụng JavaFX: **`Stage`** (cửa sổ), **`Scene`** (nội dung hiển thị) và **`Scene Graph / Nodes`** (cây phân cấp nút gốc, nút nhánh, nút lá).",
                "Trình bày đúng **vòng đời ứng dụng JavaFX** (`launch()` → `init()` → `start(Stage)` → `stop()`) và 3 bước cài đặt bên trong `start(Stage)`.",
                "Nhận diện đặc điểm bố cục của 6 Layout Panes cơ bản: `HBox`, `VBox`, `FlowPane`, `GridPane`, `BorderPane` (5 vùng) và `Group`.",
                "Mô tả chính xác **4 bước xử lý sự kiện trong JavaFX** (Target Selection → Route Construction → Event Capturing với Filter từ trên xuống → Event Bubbling với Handler từ dưới lên) và tác dụng của `event.consume()`.",
                "Giải thích kiến trúc tách biệt giao diện **FXML** và lớp xử lý **Controller** (`fx:controller`, `@FXML`, `FXMLLoader`).",
            ],
            "foundations": [
                "JavaFX là thư viện đồ họa hiện đại thay thế AWT và Swing trong Java (`Bài 11`, tr. 8–9). Mọi ứng dụng JavaFX đều kế thừa lớp trừu tượng **`javafx.application.Application`**, ghi đè phương thức trừu tượng **`start(Stage primaryStage)`** và khởi chạy bằng `launch(args)` trong `main()` (`Bài 11`, tr. 34–36).",
                "Kiến trúc 3 tầng (`Bài 11`, tr. 26–33): **`Stage`** đại diện cửa sổ ứng dụng (Primary Stage do nền tảng tạo và truyền vào `start()`); **`Scene`** chứa toàn bộ nội dung của một màn hình (bắt buộc truyền 1 Root Node khi khởi tạo `new Scene(root, w, h)`); **`Scene Graph`** là cấu trúc cây gồm 3 loại `Node`: *Root node* (duy nhất 1 gốc, không có cha), *Branch/Parent node* (`Group`, `Region`, `Pane` — chứa node con) và *Leaf node* (không có con, ví dụ `Button`, `Text`, `Circle`).",
                "Mô hình xử lý sự kiện JavaFX (`Bài 11`, tr. 71–89) gồm **4 bước tuần tự**: (1) **Target Selection** (xác định node đích bị tác động); (2) **Route Construction** (xây chuỗi `Event Dispatch Chain` từ `Stage → Scene → Root → ... → Target`); (3) **Event Capturing** (đi **từ trên xuống dưới** — gọi các **Event Filter** đăng ký bằng `addEventFilter`); (4) **Event Bubbling** (đi **từ dưới lên trên** — gọi các **Event Handler** đăng ký bằng `addEventHandler`).",
                "Khi bất kỳ Filter hay Handler nào gọi **`event.consume()`**, luồng truyền sự kiện **dừng ngay lập tức** và không tiếp tục truyền sang các node kế tiếp (`Bài 11`, tr. 78–79, 88–89).",
                "Với **SceneBuilder & FXML** (`Bài 11`, tr. 91–99), giao diện được khai báo tách biệt trong tệp XML (`.fxml`), còn logic xử lý nằm ở lớp Java Controller (thường cài đặt `Initializable`), gắn kết nhau qua thuộc tính **`fx:controller=\"full.package.MyController\"`** ở thẻ gốc FXML và chú thích **`@FXML`** trên biến/phương thức trong Controller.",
            ],
            "definitions": [
                {
                    "term": "Stage, Scene và Scene Graph",
                    "definition": "**Stage**: cửa sổ cấp cao nhất (`Window`). **Scene**: khung chứa nội dung đặt bên trong Stage (`stage.setScene(scene)`). **Scene Graph**: cây phân cấp các đối tượng `Node` (`Root`, `Branch`, `Leaf`) tạo nên giao diện.",
                },
                {
                    "term": "Vòng đời ứng dụng JavaFX (Application Lifecycle)",
                    "definition": "Gồm 3 phương thức: `init()` (khởi tạo tài nguyên nền trước khi hiển thị, có cài đặt rỗng mặc định), **`start(Stage)`** (phương thức `abstract` bắt buộc override để dựng giao diện và gọi `stage.show()`), và `stop()` (dọn dẹp khi đóng ứng dụng).",
                },
                {
                    "term": "Event Filter vs Event Handler",
                    "definition": "Cả hai đều thực thi giao diện `javafx.event.EventHandler<T>` (`handle(T event)`). **Event Filter** (`addEventFilter`) chạy trong pha **Capturing** (Root → Target — chặn trước khi đến đích); **Event Handler** (`addEventHandler`) chạy trong pha **Bubbling** (Target → Root — xử lý sau khi tới đích).",
                },
                {
                    "term": "FXML & Controller (MVC trong JavaFX)",
                    "definition": "Tệp `.fxml` mô tả tầng **View** (cây Scene Graph dạng XML); lớp Controller chứa logic điều khiển và xử lý sự kiện (gắn qua `fx:controller` và `@FXML`, nạp bằng `FXMLLoader.load(...)`).",
                },
            ],
            "keyPoints": [
                "3 bước bắt buộc bên trong `start(Stage primaryStage)` (`Bài 11`, tr. 36–39): (1) Tạo Scene Graph (Root node + các node con); (2) Tạo `Scene` gắn Root node (`new Scene(root, width, height)`); (3) Gắn Scene vào Stage (`primaryStage.setScene(scene)`) và gọi `primaryStage.show()`.",
                "Khác biệt `Group` vs các `Pane` (`Bài 11`, tr. 65): `Group` **không tự sắp xếp bố cục** (các node con mặc định chồng tại tọa độ `(0, 0)` trừ khi đặt tọa độ thủ công); các lớp con của `Pane` (`HBox`, `VBox`, `FlowPane`, `GridPane`, `BorderPane`) tự động quản lý vị trí và kích thước con.",
                "Phân biệt 2 loại sự kiện (`Bài 11`, tr. 71): **Foreground Events** (người dùng tương tác trực tiếp: click chuột, gõ phím, cuộn trang) và **Background Events** (không cần người dùng tương tác trực tiếp: hết giờ, hệ điều hành, hoàn tất tác vụ nền).",
                "Một `Node` chỉ có thể xuất hiện **duy nhất 1 lần** trong cùng một Scene Graph (thêm cùng 1 đối tượng `Button` vào 2 container cùng lúc sẽ ném `IllegalArgumentException`).",
                "Trong JavaFX Properties & Binding (kiến thức mở rộng gắn với Controls/MVC): thuộc tính quan sát được (`StringProperty`, `IntegerProperty`) cho phép giao diện tự động cập nhật khi dữ liệu thay đổi thông qua cơ chế `bind()` / `ChangeListener`.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Khung chuẩn ứng dụng JavaFX kế thừa Application và gắn EventFilter / EventHandler",
                    "context": "Tổng hợp `Bài 11` (tr. 29, 34–40, 81–85): cấu trúc `start(Stage)` 3 bước kết hợp minh họa thứ tự chạy của Filter (Capturing) và Handler (Bubbling).",
                    "analysis": "Khi người dùng click vào `btn` nằm trong `VBox root`, sự kiện đi xuống qua Filter của `root` trước (`1. Root Filter`), tới `btn` (`2. Button Handler`), rồi nổi bọt ngược lên Handler của `root` (`3. Root Handler`). Nếu `Root Filter` gọi `e.consume()`, bước 2 và 3 sẽ bị chặn hoàn toàn!",
                    "takeaway": "Nhớ câu thần chú: **Filter đi XUỐNG (Root → Target), Handler đi LÊN (Target → Root)**.",
                    "codeBlock": jcode(
                        """
import javafx.application.Application;
import javafx.scene.Scene;
import javafx.scene.control.Button;
import javafx.scene.input.MouseEvent;
import javafx.scene.layout.VBox;
import javafx.stage.Stage;

public class JavaFxEventFlowApp extends Application {
    @Override
    public void start(Stage primaryStage) {
        Button btn = new Button("Click me");
        VBox root = new VBox(10, btn);

        // Pha 3: Capturing (Top -> Bottom)
        root.addEventFilter(MouseEvent.MOUSE_CLICKED, e -> {
            System.out.println("1. Root Filter (Capturing)");
            // Neu goi e.consume(); o day, btn va Root Handler se KHONG chay!
        });

        // Pha 4: Bubbling (Bottom -> Top)
        btn.addEventHandler(MouseEvent.MOUSE_CLICKED, e ->
            System.out.println("2. Button Handler (Target)")
        );
        root.addEventHandler(MouseEvent.MOUSE_CLICKED, e ->
            System.out.println("3. Root Handler (Bubbling)")
        );

        Scene scene = new Scene(root, 300, 200);
        primaryStage.setTitle("JavaFX Event Flow");
        primaryStage.setScene(scene);
        primaryStage.show();
    }

    public static void main(String[] args) {
        launch(args);
    }
}
                        """,
                        "Cấu trúc Application JavaFX và luồng Event Capturing vs Bubbling",
                        "JavaFxEventFlowApp.java",
                        [8, 10, 15, 21, 24],
                    ),
                }
            ],
            "workedCalculations": [
                {
                    "title": "Truy vết thứ tự xử lý sự kiện khi có event.consume() (Bài 11, tr. 86–89)",
                    "problem": "Cây Scene Graph có `Stage → Scene → FlowPane → Circle`. Cả `FlowPane` và `Circle` đều đăng ký một `EventFilter` và một `EventHandler` cho `MouseEvent.MOUSE_CLICKED`. Giả sử `FlowPane`'s Filter gọi `event.consume()`. Khi click chuột vào `Circle`, những bộ lắng nghe nào được thực thi?",
                    "steps": [
                        "Bước 1 (Target Selection): xác định target node là `Circle`.",
                        "Bước 2 (Route Construction): xây chuỗi `Stage → Scene → FlowPane → Circle`.",
                        "Bước 3 (Event Capturing — từ trên xuống): sự kiện đi từ `Stage → Scene → FlowPane` và chạy **`FlowPane`'s Filter**.",
                        "`FlowPane`'s Filter gọi `event.consume()` → **ngắt ngay chuỗi sự kiện**! Sự kiện KHÔNG đi xuống `Circle`'s Filter và KHÔNG vào pha Bubbling (`Circle`'s Handler, `FlowPane`'s Handler đều không chạy).",
                    ],
                    "result": "Chỉ duy nhất **`FlowPane`'s Filter** được thực thi; mọi filter/handler phía sau đều bị hủy bỏ.",
                    "note": "Nếu không gọi `consume()`, thứ tự đầy đủ là: `FlowPane Filter → Circle Filter → Circle Handler → FlowPane Handler`.",
                }
            ],
            "comparisonTables": [
                {
                    "title": "Bảng tóm tắt các Layout Panes thông dụng trong JavaFX (Bài 11, tr. 61–69)",
                    "headers": ["Layout Pane", "Cách bố trí các Node con", "Ghi chú đặc trưng"],
                    "rows": [
                        ["`HBox`", "Xếp thẳng hàng ngang (1 hàng)", "Hỗ trợ `spacing` và `alignment`"],
                        ["`VBox`", "Xếp thẳng cột dọc (1 cột)", "Thường dùng dựng form dọc, menu"],
                        ["`FlowPane`", "Xếp liên tiếp và tự động xuống dòng/cột khi hết chỗ", "Linh hoạt theo kích thước cửa sổ"],
                        ["`GridPane`", "Chia lưới hàng–cột (`add(node, col, row)`)", "Chú ý thứ tự tham số: **cột trước, hàng sau**!"],
                        ["`BorderPane`", "Chia 5 vùng cố định: `Top`, `Bottom`, `Left`, `Right`, `Center`", "Mỗi vùng chứa tối đa 1 node con; vùng trống không chiếm diện tích"],
                        ["`Group`", "Không tự bố trí (mọi con ở `(0, 0)` trừ khi đặt tọa độ)", "Thường dùng gom nhóm các đối tượng đồ họa `Shape`"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Quên gọi `primaryStage.show();` ở cuối `start()` khiến chương trình chạy ngầm nhưng không hiện cửa sổ.",
                "Nhầm chiều Capturing và Bubbling: nhớ **Filter = Capturing (Cha → Con)**, **Handler = Bubbling (Con → Cha)**.",
                "Trong `SayHello.fxml`, ghi `fx:controller=\"MyController\"` thiếu tên gói đầy đủ (phải ghi `fx:controller=\"oop.hust.MyController\"` — `Bài 11`, tr. 98).",
                "Nhầm thứ tự đối số của `GridPane.add(node, columnIndex, rowIndex)` thành `(row, col)`.",
            ],
            "mcqTraps": [
                "**Bẫy phương thức bắt buộc của `Application`:** Trong 3 phương thức vòng đời (`init()`, `start(Stage)`, `stop()`), CHỈ duy nhất **`start(Stage)`** là phương thức `abstract` bắt buộc lớp con phải ghi đè!",
                "**Bẫy số lượng Scene trong Stage:** Tại một thời điểm, một `Stage` chỉ hiển thị **1 `Scene`** (nhưng có thể đổi sang `Scene` khác bằng `setScene()`), và một `Scene` chỉ có **1 Root Node** duy nhất.",
                "**Bẫy giao diện của Event Filter:** Cả Event Filter lẫn Event Handler đều cài đặt cùng một giao diện là **`javafx.event.EventHandler<T>`** (KHÔNG có interface nào tên là `EventFilter`!).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(11, 26, "Bài 11: Stage, Scene, Scene Graph & Nodes"),
                sref(11, 34, "Bài 11: Vòng đời Application & start()"),
                sref(11, 59, "Bài 11: Layout Panes (HBox, Group, FlowPane, GridPane, BorderPane)"),
                sref(11, 75, "Bài 11: 4 bước xử lý sự kiện (Capturing & Bubbling)"),
                sref(11, 91, "Bài 11: SceneBuilder, FXML & Controller"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-11", "topicId": "it3100-tp-javafx-architecture"},
            "estimatedMinutes": 40,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 12 ----------------
        {
            "id": "it3100-les-12-ooad-class-diagram",
            "subjectId": SUBJECT_ID,
            "chapterId": "it3100-ch-12",
            "topicId": "it3100-tp-ooad-class-diagram",
            "order": 12,
            "title": "Bài 12: Phân tích thiết kế hướng đối tượng (OOAD) & Biểu đồ lớp UML",
            "summary": "Nắm vững quy trình OOAD (OOA vs OOD, thẻ CRC), cấu trúc chi tiết Biểu đồ lớp (visibility + - # ~, classifier scope gạch chân), phân biệt chính xác 6 mối quan hệ UML (Association, Aggregation, Composition, Dependency, Generalization, Realization), đọc bội số (Multiplicity) và ánh xạ sang mã nguồn Java.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt hai giai đoạn **OOA** (Phân tích — *làm cái gì / What*) và **OOD** (Thiết kế — *làm như thế nào / How*), cùng vai trò của **CRC Card** (*Class – Responsibility – Collaborator*).",
                "Đọc và viết đúng ký pháp lớp trong Biểu đồ lớp UML: 3 ngăn, chỉ định truy cập (`+`, `-`, `#`, `~`), kiểu dữ liệu/giá trị mặc định, chữ gạch chân (`static`) và chữ in nghiêng (`abstract`).",
                "Phân biệt rạch ròi 6 mối quan hệ giữa các lớp: **Association**, **Aggregation**, **Composition**, **Dependency**, **Generalization** và **Realization**.",
                "Đọc đúng **bội số quan hệ (Multiplicity)** ở hai đầu liên kết (`1`, `0..1`, `0..*`, `*`, `1..*`, `2..4`) và ánh xạ chuẩn từ Biểu đồ lớp sang mã nguồn Java.",
            ],
            "foundations": [
                "**OOAD** gồm 2 giai đoạn nối tiếp (`Bài 12`, tr. 8–13): **OOA** (*Object-Oriented Analysis*) tập trung nắm bắt yêu cầu nghiệp vụ và mô hình hóa các khái niệm miền bài toán (*What*); **OOD** (*Object-Oriented Design*) chuyển hóa mô hình khái niệm thành thiết kế phần mềm chi tiết (lớp, thuộc tính, phương thức, quan hệ, kiến trúc — *How*).",
                "**Biểu đồ lớp (Class Diagram)** biểu diễn **khung nhìn tĩnh (static view)** của hệ thống: các lớp, cấu trúc nội tại và mối quan hệ giữa chúng, **không** thể hiện trình tự thời gian hay luồng tạm thời (`Bài 12`, tr. 28–29).",
                "Ký hiệu phạm vi và tính chất thành viên trên Biểu đồ lớp (`Bài 12`, tr. 22–27):\n  - Visibility: `+` (`public`), `-` (`private`), `#` (`protected`), `~` (`package/default`).\n  - **Classifier scope (`static`)**: tên thuộc tính/phương thức được **gạch chân (underlined)**.\n  - **Abstract**: tên lớp hoặc phương thức trừu tượng được **in nghiêng (italic)**.",
                "Bậc chặt chẽ của quan hệ cấu trúc giữa hai lớp (`Bài 12`, tr. 45–57): **Dependency** (yếu nhất — chỉ dùng tạm qua tham số hoặc biến cục bộ, mũi tên nét đứt) → **Association** (có thuộc tính tham chiếu `use-a`, nét liền) → **Aggregation** (toàn thể – bộ phận `has-a`, hình thoi **rỗng**, vòng đời độc lập) → **Composition** (hợp thành mạnh, hình thoi **đặc**, **đồng nhất vòng đời** — hủy Whole là hủy luôn Part).",
            ],
            "definitions": [
                {
                    "term": "Association (Liên kết)",
                    "definition": "Quan hệ cấu trúc ngữ nghĩa giữa hai lớp cho biết đối tượng lớp này giữ tham chiếu kết nối tới đối tượng lớp kia (`use-a`), thường cài đặt thành **thuộc tính (field)** trong Java (`Bài 12`, tr. 36, 43).",
                },
                {
                    "term": "Aggregation (Kết tập)",
                    "definition": "Dạng đặc biệt của Association biểu diễn quan hệ toàn thể–bộ phận (`has-a`) nhưng **bộ phận có thể tồn tại độc lập** khi toàn thể bị hủy (và có thể thuộc nhiều toàn thể). Vẽ **hình thoi rỗng** ở đầu Whole. Ví dụ: `Department ◇── Professor` (`Bài 12`, tr. 46–50).",
                },
                {
                    "term": "Composition (Hợp thành / Cấu thành)",
                    "definition": "Dạng kết tập mạnh với **quyền sở hữu duy nhất và trùng khớp vòng đời**: Whole tự tạo và hủy Part; Part không thể tồn tại nếu không có Whole. Vẽ **hình thoi đặc (đen)** ở đầu Whole. Ví dụ: `University ◆── Department`, `House ◆── Room` (`Bài 12`, tr. 49–55).",
                },
                {
                    "term": "Dependency (Phụ thuộc)",
                    "definition": "Quan hệ sử dụng tạm thời (mũi tên **nét đứt** hướng về lớp Supplier): `Client` chỉ biết tới `Supplier` qua **tham số phương thức** hoặc **biến cục bộ** (KHÔNG lưu thành thuộc tính lâu dài) (`Bài 12`, tr. 56–59).",
                },
                {
                    "term": "Generalization & Realization",
                    "definition": "**Generalization** (Kế thừa `extends`): đường **nét liền** + tam giác rỗng hướng về lớp cha. **Realization** (Thực thi `implements` interface): đường **nét đứt** + tam giác rỗng hướng về `<<interface>>`.",
                },
                {
                    "term": "Multiplicity (Bội số quan hệ)",
                    "definition": "Số lượng thể hiện của lớp ở đầu này có thể liên kết với **MỘT** thể hiện của lớp ở đầu kia (`1`: đúng 1; `0..1`: 0 hoặc 1; `0..*` hoặc `*`: 0 hoặc nhiều; `1..*`: ít nhất 1; `2..4`: từ 2 đến 4) (`Bài 12`, tr. 39–42).",
                },
            ],
            "keyPoints": [
                "**CRC Card** (`Bài 12`, tr. 15) gồm 3 mục: **Class** (tên lớp), **Responsibility** (trách nhiệm — biết gì và làm gì), **Collaborators** (các lớp cộng tác để hoàn thành trách nhiệm).",
                "Ví dụ kinh điển phân biệt **Composition vs Aggregation** trong slide (`Bài 12`, tr. 50): `University` ◆── `Department` (**Composition** — giải thể trường thì các khoa biến mất, 1 khoa chỉ thuộc 1 trường) vs `Department` ◇── `Professor` (**Aggregation** — giải thể khoa thì giảng viên vẫn tồn tại, 1 giảng viên có thể giảng dạy ở nhiều khoa).",
                "Ánh xạ sang mã Java (`Bài 12`, tr. 48, 52–59):\n  - **Aggregation**: đối tượng bộ phận thường được tạo bên ngoài và **truyền vào qua constructor/setter** (`Car(Engine e) { this.engine = e; }`).\n  - **Composition**: đối tượng bộ phận được **khởi tạo trực tiếp bên trong constructor** của lớp toàn thể (`House() { this.room = new Room(); }`) và thường khai báo `private final`.\n  - **Dependency**: chỉ xuất hiện ở kiểu **tham số** (`void op(ClassB b)`) hoặc **biến cục bộ** trong thân phương thức.",
                "Cách đọc Multiplicity đúng chiều (`Bài 12`, tr. 39): `Professor (0..1) ─── (0..*) CourseOffering` nghĩa là **1 `Professor` dạy `0..*` `CourseOffering`**, và **1 `CourseOffering` có `0..1` `Professor`** (đọc số nằm ở đầu ĐỐI DIỆN!).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Ánh xạ Composition, Aggregation và Dependency sang mã nguồn Java",
                    "context": "Tổng hợp trực tiếp các mẫu mã Java chuẩn trong `Bài 12` (tr. 48, 52–59) để nhận diện nhanh quan hệ UML từ mã nguồn.",
                    "analysis": "`House` tự `new Room()` bên trong constructor (Composition — vòng đời `Room` gắn chặt `House`). `Department` nhận `Professor` tạo sẵn từ bên ngoài (Aggregation — `Professor` sống độc lập). `ReportPrinter.print(House h)` chỉ nhận `House` làm tham số cục bộ (Dependency).",
                    "takeaway": "Nhìn vị trí `new` và nơi lưu biến để phân biệt Composition (tạo trong lớp, field) vs Aggregation (truyền từ ngoài, field) vs Dependency (chỉ là tham số/biến cục bộ).",
                    "codeBlock": jcode(
                        """
import java.util.ArrayList;
import java.util.List;

class Room {
    private final String label;
    Room(String label) { this.label = label; }
    public String getLabel() { return label; }
}

// Composition: House so huu va tu khoi tao Room (dong nhat vong doi)
class House {
    private final Room mainRoom;
    public House() {
        this.mainRoom = new Room("Living Room");
    }
    public Room getMainRoom() { return mainRoom; }
}

class Professor {
    private final String name;
    public Professor(String name) { this.name = name; }
    public String getName() { return name; }
}

// Aggregation: Department chua danh sach Professor duoc tao doc lap ben ngoai
class Department {
    private final List<Professor> professors = new ArrayList<>();
    public void addProfessor(Professor p) {
        professors.add(p);
    }
    public int count() { return professors.size(); }
}

// Dependency: ReportPrinter chi dung House tam thoi qua tham so phuong thuc
public class UmlRelationshipsDemo {
    public static void printHouseRoom(House h) {
        System.out.println("Room: " + h.getMainRoom().getLabel());
    }

    public static void main(String[] args) {
        House h = new House();
        printHouseRoom(h);
        Professor prof = new Professor("Dr. Hung");
        Department dept = new Department();
        dept.addProfessor(prof);
        System.out.println("Dept professors: " + dept.count());
    }
}
                        """,
                        "Phân biệt Composition, Aggregation và Dependency trong mã nguồn Java",
                        "UmlRelationshipsDemo.java",
                        [11, 14, 26, 36],
                    ),
                }
            ],
            "workedCalculations": [
                {
                    "title": "Đọc đúng Bội số (Multiplicity) từ bài toán quản lý xe buýt (Bài 12, tr. 70)",
                    "problem": "Đề bài: *\"Một xe buýt (`Bus`) chạy được tối đa 30 chuyến/ngày (`Trip`). Mỗi chuyến do đúng 1 xe buýt thực hiện và chở tối đa 80 hành khách (`Passenger`). Một hành khách có thể đi nhiều chuyến hoặc chưa đi chuyến nào.\"* Xác định Multiplicity cho hai cặp quan hệ `Bus — Trip` và `Trip — Passenger`.",
                    "steps": [
                        "Xét cặp `Bus — Trip`: đứng ở 1 `Bus` nhìn sang `Trip` → có từ 0 đến 30 chuyến (`0..30`, đặt ở đầu `Trip`).",
                        "Đứng ở 1 `Trip` nhìn sang `Bus` → do đúng 1 xe buýt thực hiện (`1`, đặt ở đầu `Bus`).",
                        "Xét cặp `Trip — Passenger`: đứng ở 1 `Trip` nhìn sang `Passenger` → chở từ 0 đến 80 khách (`0..80`, đặt ở đầu `Passenger`).",
                        "Đứng ở 1 `Passenger` nhìn sang `Trip` → đi 0 hoặc nhiều chuyến (`0..*`, đặt ở đầu `Trip`).",
                    ],
                    "result": "`Bus [1] ─── [0..30] Trip` và `Trip [0..*] ─── [0..80] Passenger`.",
                    "note": "Luôn kiểm tra lại theo 2 chiều: *\"1 đối tượng bên trái nối với bao nhiêu đối tượng bên phải?\"* (ghi số ở đầu bên phải).",
                }
            ],
            "comparisonTables": [
                {
                    "title": "Bảng tra cứu 6 Mối quan hệ Biểu đồ lớp UML & Ánh xạ Java (Bài 12, tr. 35–65)",
                    "headers": ["Quan hệ", "Ký hiệu mũi tên UML", "Ngữ nghĩa", "Ánh xạ trong Java"],
                    "rows": [
                        ["**Dependency**", "Đường **nét đứt**, mũi tên mở (`- - ->`)", "Sử dụng tạm thời", "Tham số phương thức hoặc biến cục bộ"],
                        ["**Association**", "Đường **nét liền** (có thể có mũi tên điều hướng)", "`use-a` (kết nối cấu trúc)", "Thuộc tính (field) tham chiếu đối tượng"],
                        ["**Aggregation**", "Nét liền + **hình thoi rỗng** ở đầu Whole (`◇──`)", "`has-a` (vòng đời độc lập)", "Field nhận đối tượng truyền từ ngoài (constructor/setter)"],
                        ["**Composition**", "Nét liền + **hình thoi đặc** ở đầu Whole (`◆──`)", "`part-of` (đồng nhất vòng đời)", "Field do Whole tự `new` bên trong và sở hữu độc quyền"],
                        ["**Generalization**", "Nét liền + **tam giác rỗng** ở đầu Cha (`──▷`)", "`is-a` (kế thừa lớp)", "`class Sub extends Super`"],
                        ["**Realization**", "Nét đứt + **tam giác rỗng** ở đầu Interface (`- -▷`)", "`can-do` (thực thi hợp đồng)", "`class Impl implements MyInterface`"],
                    ],
                },
                {
                    "title": "Ký hiệu Visibility & Scope trong Biểu đồ lớp UML (Bài 12, tr. 24–27)",
                    "headers": ["Ký hiệu UML", "Tương ứng trong Java", "Ý nghĩa"],
                    "rows": [
                        ["`+`", "`public`", "Truy cập công khai từ mọi nơi"],
                        ["`-`", "`private`", "Chỉ truy cập bên trong lớp"],
                        ["`#`", "`protected`", "Cùng lớp, cùng gói và lớp con"],
                        ["`~`", "`default` (package)", "Chỉ truy cập trong cùng package"],
                        ["Gạch chân (`underline`)", "`static`", "Thành viên mức lớp (*classifier scope*)"],
                        ["Chữ nghiêng (`italic`)", "`abstract`", "Lớp hoặc phương thức trừu tượng"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Vẽ ngược vị trí hình thoi (đặt hình thoi ở phía Part thay vì phía Whole) hoặc nhầm hình thoi rỗng (Aggregation) với hình thoi đặc (Composition).",
                "Vẽ ngược mũi tên kế thừa (chỉ từ Cha sang Con thay vì từ Con sang Cha).",
                "Đọc ngược đầu bội số (Multiplicity): số đứng sát cạnh lớp B cho biết có bao nhiêu thể hiện B ứng với 1 thể hiện A.",
                "Dùng `Association` thay cho `Dependency` khi lớp A chỉ nhận lớp B làm tham số phương thức mà không giữ thuộc tính tham chiếu.",
            ],
            "mcqTraps": [
                "**Bẫy Gạch chân trong UML Class Diagram:** Gạch chân trên tên **thành viên** (thuộc tính/phương thức) trong Biểu đồ lớp nghĩa là **`static`** (*classifier scope*), còn gạch chân trên tên **hình chữ nhật `obj:Class`** nghĩa là **Đối tượng** (Object Diagram)!",
                "**Bẫy Realization vs Generalization:** Kế thừa giữa 2 lớp (`extends`) dùng **nét liền + tam giác rỗng**; thực thi `interface` (`implements`) dùng **nét đứt + tam giác rỗng**.",
                "**Bẫy Biểu đồ lớp là tĩnh hay động?** Biểu đồ lớp là **biểu đồ cấu trúc tĩnh** — câu chọn có cụm *\"thể hiện trình tự trao đổi thông điệp theo thời gian\"* là sai (đó là Biểu đồ tuần tự — Sequence Diagram).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(12, 8, "Bài 12: OOAD (OOA vs OOD) & CRC Card"),
                sref(12, 21, "Bài 12: Cấu trúc Lớp, Visibility & Classifier Scope"),
                sref(12, 35, "Bài 12: Association & Multiplicity"),
                sref(12, 45, "Bài 12: Aggregation vs Composition (Java)"),
                sref(12, 56, "Bài 12: Dependency & Generalization"),
            ],
            "practiceTopicFilter": {"chapterId": "it3100-ch-12", "topicId": "it3100-tp-uml-class-relationships"},
            "estimatedMinutes": 50,
            "contentVersion": CONTENT_VERSION,
        },
    ]


def build_lesson_13_java_traps() -> dict[str, Any]:
    """Dedicated Lesson 13: Java Trap Library covering all 17 IT3100 syllabus traps."""
    return {
        "id": "it3100-les-13-java-traps",
        "subjectId": SUBJECT_ID,
        "chapterId": "it3100-ch-12",
        "topicId": "it3100-tp-java-traps-synthesis",
        "order": 13,
        "title": "Bài 13 (Chuyên đề): Thư viện 17 Bẫy Java & OOP cuối kỳ IT3100",
        "summary": "Chuyên đề tổng ôn 17 nhóm bẫy Java và OOP kinh điển xuất hiện dày đặc trong đề thi cuối kỳ HUST IT3100: từ == vs equals, String Pool, pass-by-value, static, constructor chaining, field hiding, dynamic dispatch đến generics erasure, exception catch order, JavaFX events và UML.",
        "examPriority": "CORE",
        "objectives": [
            "Phân biệt ngay **Lỗi biên dịch (Compile-time Error)**, **Ngoại lệ lúc chạy (Runtime Exception)** và **Output bẫy** trên mọi câu phân tích mã Java IT3100.",
            "Làm chủ trọn bộ **17 nhóm bẫy Java/OOP** trải đều toàn bộ 12 chương giáo trình HUST.",
            "Áp dụng quy trình 4 bước đọc mã đề thi (Kiểm tra cú pháp/kiểu & truy cập → Truy vết constructor chaining → Xác định Static vs Dynamic Binding → Theo dõi Heap/Exception).",
        ],
        "foundations": [
            "Đề thi cuối kỳ IT3100 HUST thường dành **50–65% số câu hỏi** cho bài toán phân tích đoạn mã Java ngắn (dự đoán output, tìm dòng lỗi biên dịch, nhận diện `ClassCastException`/`NullPointerException`) và đối chiếu ký pháp UML.",
            "Thư viện dưới đây hệ thống hóa chính xác **17 nhóm bẫy trọng tâm** bám sát 12 bài giảng chính thức (`m001`–`m012`) và tập bài tập luyện tập (`m016`), không thêm kiến thức ngoài đề cương.",
        ],
        "definitions": [
            {
                "term": "Bẫy 1: == vs equals() & Integer Cache",
                "definition": "`==` so sánh giá trị (primitive) hoặc **địa chỉ tham chiếu** (object). `equals()` chỉ so sánh nội dung khi lớp đã **override `Object.equals()`** (`String`, Wrapper); với lớp tự định nghĩa hoặc `StringBuilder`, `equals()` mặc định vẫn là `==`. Ngoài ra, `Integer.valueOf` cache `[-128, 127]` nên `Integer a=100, b=100; a==b` là `true`, còn `200` là `false` (`Bài 4`, tr. 36–40).",
            },
            {
                "term": "Bẫy 2: Primitive vs Reference & Pass-by-Value",
                "definition": "Biểu thức trên `byte`/`short`/`char` tự nâng lên `int` (`short c = a + b` lỗi biên dịch; `a += b` hợp lệ). Truyền tham số trong Java **luôn là pass-by-value**: sửa thuộc tính đối tượng bên trong hàm được giữ lại, nhưng gán lại biến tham chiếu (`a = new Obj()`) hay `swap(a, b)` KHÔNG đổi biến gốc bên ngoài (`Bài 2`, tr. 35; `Bài 5`, tr. 32–40).",
            },
            {
                "term": "Bẫy 3: String Immutability & String Pool",
                "definition": "Chuỗi literal dùng chung trong String Pool (`\"Hi\" == \"Hi\"` → `true`), còn `new String(\"Hi\")` hoặc phép nối biến tại runtime (`x + \"i\"`) tạo đối tượng mới trên Heap (`==` → `false`). Mọi phương thức `concat`/`replace`/`toUpperCase` trên `String` đều trả chuỗi mới; nếu không gán lại biến, chuỗi gốc giữ nguyên (`Bài 5`, tr. 58–70).",
            },
            {
                "term": "Bẫy 4: static vs Instance Members",
                "definition": "Biến `static` dùng chung một vùng nhớ cho cả lớp. Phương thức `static` **không thể** truy cập trực tiếp biến/phương thức non-static và **cấm dùng `this`/`super`**. Phương thức `static` không thể override (chỉ bị ẩn — *method hiding*) (`Bài 5`, tr. 20–29; `Bài 8`, tr. 19).",
            },
            {
                "term": "Bẫy 5: Constructor Chaining",
                "definition": "Tự viết constructor có tham số sẽ làm mất default constructor tự sinh. Trong constructor lớp con, dòng đầu tiên ngầm gọi `super()` nếu không viết `this(...)`/`super(...)`. **Cấm** đặt cả `super()` và `this(...)` trong cùng constructor; lỗi kinh điển nhất là lớp cha không có constructor không tham số nhưng lớp con quên gọi `super(args)` (`Bài 6`, tr. 43–48; `m016`, tr. 36–38).",
            },
            {
                "term": "Bẫy 6: this vs super",
                "definition": "`this` trỏ đối tượng hiện tại, `super` trỏ phần kế thừa của lớp cha trực tiếp. `this(...)` gọi constructor khác cùng lớp, `super(...)` gọi constructor lớp cha — cả hai đều phải là câu lệnh đầu tiên và không dùng được trong ngữ cảnh `static` (`Bài 7`, tr. 20; `m016`, tr. 8).",
            },
            {
                "term": "Bẫy 7: Access Modifiers (public / protected / default / private)",
                "definition": "`default` (không ghi) là **package-private** (mọi lớp cùng gói đều thấy). `protected` rộng hơn `default`: cho phép cả lớp cùng gói lẫn lớp con khác gói. Top-level class chỉ được `public` hoặc `default` (`Bài 3`, tr. 28–30; `Bài 6`, tr. 32–33).",
            },
            {
                "term": "Bẫy 8: Overloading vs Overriding",
                "definition": "Overloading yêu cầu khác danh sách tham số (đổi mỗi kiểu trả về là **lỗi biên dịch**), phân giải tại **compile-time** theo kiểu khai báo (ưu tiên: khớp chính xác → widening → boxing → varargs). Overriding yêu cầu cùng chữ ký, kiểu trả về tương thích, quyền truy cập **không hẹp hơn** và phân giải tại **runtime** (`Bài 5`, tr. 6–13; `Bài 7`, tr. 7–16).",
            },
            {
                "term": "Bẫy 9: Field Hiding & Static Method Hiding",
                "definition": "Trong `Parent ref = new Child();`, truy cập `ref.field` và `ref.staticMethod()` LUÔN phụ thuộc **kiểu khai báo `Parent`** tại compile-time — **KHÔNG** có đa hình runtime (`Bài 8`, tr. 18–19).",
            },
            {
                "term": "Bẫy 10: Dynamic Dispatch (Đa hình runtime)",
                "definition": "`Parent ref = new Child(); ref.overridden()` luôn gọi phiên bản của `Child` tại runtime, kể cả khi lời gọi đó nằm bên trong một phương thức (hoặc constructor!) của `Parent`. Tuy nhiên `ref` không thể gọi phương thức chỉ có ở `Child` nếu chưa downcast (`Bài 8`, tr. 20–28).",
            },
            {
                "term": "Bẫy 11: Abstract Class vs Interface",
                "definition": "Không thể `new` cả hai. Tổ hợp bị cấm: `abstract private`, `abstract static`, `abstract final`. Trong `interface`, trường ngầm định là `public static final` (bắt buộc khởi tạo), phương thức trừu tượng ngầm định là `public abstract` → lớp `implements` quên ghi `public` sẽ **lỗi biên dịch**. Trùng `default` method giữa 2 interface buộc lớp con phải `@Override` (`Bài 7`, tr. 25–65).",
            },
            {
                "term": "Bẫy 12: Upcasting vs Downcasting & instanceof",
                "definition": "Upcasting tự động, luôn an toàn. Downcasting thiếu `(Sub)` gây **lỗi biên dịch**; có `(Sub)` nhưng đối tượng thật không phải `Sub` gây **`ClassCastException` lúc chạy**. Ép giữa 2 lớp không cùng nhánh kế thừa là **lỗi biên dịch**. `null instanceof X` luôn trả **`false`** (`Bài 8`, tr. 8–14, 22).",
            },
            {
                "term": "Bẫy 13: Từ khóa final",
                "definition": "Biến `final` chỉ gán 1 lần (với tham chiếu `final`, vẫn sửa được nội dung bên trong đối tượng!). Phương thức `final` không thể override (nhưng vẫn overload được). Lớp `final` (`String`, `Math`, Wrapper) không thể `extends` (`Bài 5`, tr. 27–28; `Bài 7`, tr. 17–19).",
            },
            {
                "term": "Bẫy 14: Exception Handling",
                "definition": "Đặt `catch` lớp cha trước lớp con gây **lỗi biên dịch**. `RuntimeException` (kể cả `NumberFormatException`) và `Error` là Unchecked; các `Exception` khác (`IOException`, `SQLException`) là Checked bắt buộc `try-catch` hoặc `throws`. `finally` luôn chạy kể cả khi `try` có `return` (trừ `System.exit`). Phương thức override không được `throws` checked exception rộng hơn lớp cha (`Bài 10`, tr. 22–52; `m016`, tr. 39).",
            },
            {
                "term": "Bẫy 15: Generics & Type Erasure",
                "definition": "Generics bất biến (`ArrayList<Dog>` KHÔNG gán được cho `ArrayList<Animal>`), không nhận kiểu nguyên thủy (`List<int>` lỗi), `List<?>` và `List<? extends T>` không thể `add(...)` ngoại trừ `null`. Do Type Erasure, cấm `new T()`, `instanceof List<String>`, và overload hai phương thức chỉ khác tham số kiểu (`Bài 9`, tr. 18, 57–65).",
            },
            {
                "term": "Bẫy 16: JavaFX Lifecycle, Events & Properties",
                "definition": "Vòng đời `launch() → init() → start(Stage) → stop()`; chỉ `start(Stage)` là `abstract` bắt buộc override. Sự kiện đi 4 bước: **Filter** chạy trong pha **Capturing** (Root → Target), **Handler** chạy trong pha **Bubbling** (Target → Root); `event.consume()` dừng ngay lập tức. `fx:controller` phải ghi đầy đủ tên gói; JavaFX Observable Properties đồng bộ UI tự động qua `bind()` (`Bài 11`, tr. 34–39, 75–98).",
            },
            {
                "term": "Bẫy 17: UML Class Diagram Relationships",
                "definition": "Hình thoi **rỗng** = Aggregation (vòng đời độc lập, `Department ◇── Professor`), hình thoi **đặc** = Composition (đồng nhất vòng đời, `University ◆── Department`). Nét liền tam giác rỗng = Generalization (`extends`); nét đứt tam giác rỗng = Realization (`implements`); nét đứt mũi tên mở = Dependency. Gạch chân thành viên = `static`, chữ nghiêng = `abstract`, đọc Multiplicity ở đầu đối diện (`Bài 12`, tr. 24–61).",
            },
        ],
        "keyPoints": [
            "**Checklist 5 giây tìm lỗi biên dịch (Compile Error):** (1) `short/byte + short/byte` chưa ép kiểu hoặc `float` thiếu `f`; (2) `this`/`super` trong `static` hoặc đứng sau lệnh khác / cùng xuất hiện trong 1 constructor; (3) lớp cha mất default constructor mà lớp con không gọi `super(args)`; (4) thu hẹp access modifier khi override hoặc thiếu `public` khi `implements`; (5) `catch` lớp cha trước lớp con; (6) `List<Parent> = new ArrayList<Child>()` hoặc `listWildcard.add(x)`.",
            "**Checklist 5 giây tìm lỗi Runtime Exception:** (1) Phần tử mảng đối tượng chưa `new` → `NullPointerException`; (2) Downcasting sai kiểu thực tế → `ClassCastException`; (3) Chỉ số mảng/List sai → `IndexOutOfBoundsException`; (4) Chia nguyên cho 0 → `ArithmeticException`; (5) Sửa Collection trong vòng `for-each` → `ConcurrentModificationException`.",
            "**Checklist 5 giây dự đoán Output đa hình:** Phương thức instance ghi đè → nhìn **bên phải `new Child()`**; Thuộc tính, phương thức `static`, và phương thức overloaded → nhìn **bên trái `Parent ref`**!",
        ],
        "formulas": [],
        "examples": [
            {
                "title": "Tổ hợp bẫy: Constructor Chaining + Field Hiding + Dynamic Dispatch + Overload",
                "context": "Một đoạn mã tổng hợp 4 bẫy OOP xuất hiện nhiều nhất trong phần đọc hiểu mã Java cuối kỳ IT3100.",
                "analysis": "(1) `new SubTrap()` chạy constructor `BaseTrap()` trước rồi `SubTrap()` → in `Base-Sub`. (2) `ref.val` đọc theo kiểu khai báo `BaseTrap` → `10` (Field Hiding). (3) `ref.tag()` là `static` → `BaseTag` (Static Binding). (4) `ref.who()` là instance overridden → `SubWho` (Dynamic Dispatch). (5) `accept(ref)` chọn overload theo kiểu khai báo `BaseTrap` → `AcceptBase`!",
                "takeaway": "Luôn tách rõ: **Kiểu khai báo (bên trái)** chi phối Field, Static, Overload; **Kiểu thực tế (bên phải `new`)** chi phối Overriding!",
                "codeBlock": jcode(
                    """
class BaseTrap {
    int val = 10;
    BaseTrap() { System.out.print("Base-"); }
    static String tag() { return "BaseTag"; }
    String who() { return "BaseWho"; }
}

class SubTrap extends BaseTrap {
    int val = 20;
    SubTrap() { System.out.println("Sub"); }
    static String tag() { return "SubTag"; }
    @Override
    String who() { return "SubWho"; }
}

public class MasterJavaTrapDemo {
    static String accept(BaseTrap b) { return "AcceptBase"; }
    static String accept(SubTrap s) { return "AcceptSub"; }

    public static void main(String[] args) {
        BaseTrap ref = new SubTrap(); // In: Base-Sub
        System.out.println("field=" + ref.val);      // 10 (Field Hiding)
        System.out.println("static=" + ref.tag());   // BaseTag (Static Binding)
        System.out.println("override=" + ref.who()); // SubWho (Dynamic Dispatch)
        System.out.println("overload=" + accept(ref)); // AcceptBase (Compile-time)
    }
}
                    """,
                    "Bốn cơ chế liên kết trong Java trên cùng một tham chiếu BaseTrap ref = new SubTrap()",
                    "MasterJavaTrapDemo.java",
                    [21, 22, 23, 24, 25],
                ),
            },
            {
                "title": "Bẫy tinh vi: final tham chiếu khả biến, StringBuilder.equals và finally return",
                "context": "Ba bẫy ngắn nhưng tỷ lệ làm sai trên 60% ở sinh viên mới ôn thi IT3100.",
                "analysis": "(1) `final StringBuilder sb` cấm gán `sb = new ...` nhưng **vẫn cho phép** `sb.append(...)`. (2) `sb1.equals(sb2)` trả `false` vì `StringBuilder` không override `Object.equals()`. (3) `try { return 10; } finally { ... }` luôn chạy `finally` trước khi trả kết quả.",
                "takeaway": "Không mặc định mọi lớp chuẩn Java đều override `equals()` như `String` và `Integer`!",
                "codeBlock": jcode(
                    """
public class SubtleTrapsDemo {
    static int trapReturn() {
        int x = 10;
        try {
            return x; // Luu gia tri tra ve 10 truoc khi chay finally
        } finally {
            x = 99;   // Doi bien cuc bo x KHONG doi gia tri 10 da luu!
            System.out.print("finally-");
        }
    }

    public static void main(String[] args) {
        final StringBuilder sb1 = new StringBuilder("OOP");
        sb1.append("3100"); // Hop le du sb1 la final!
        StringBuilder sb2 = new StringBuilder("OOP3100");

        System.out.println(sb1.equals(sb2)); // false! StringBuilder khong override equals
        System.out.println(sb1.toString().equals(sb2.toString())); // true
        System.out.println(trapReturn());    // finally-10
    }
}
                    """,
                    "Minh họa final mutable object, StringBuilder.equals() và try-finally return",
                    "SubtleTrapsDemo.java",
                    [5, 7, 14, 17],
                ),
            },
        ],
        "workedCalculations": [
            {
                "title": "Chẩn đoán 6 đoạn mã bẫy một dòng (Compile Error vs Runtime Exception vs Output)",
                "problem": "Phân loại nhanh 6 biểu thức sau: (1) `Integer a = 127, b = 127; a == b` (2) `Integer c = 128, d = 128; c == d` (3) `short s = 1; s = s + 1;` (4) `ArrayList<Object> l = new ArrayList<String>();` (5) `Object o = \"Hi\"; Integer i = (Integer) o;` (6) `String s = null; s instanceof String`.",
                "steps": [
                    "(1) `127` nằm trong `Integer` cache `[-128, 127]` → **`true`**.",
                    "(2) `128` nằm ngoài cache → 2 đối tượng `Integer` riêng biệt → **`false`**.",
                    "(3) `s + 1` được nâng lên `int`, gán vào `short` không ép kiểu → **Compile Error**.",
                    "(4) Generics bất biến (`ArrayList<String>` không phải con `ArrayList<Object>`) → **Compile Error**.",
                    "(5) Ép kiểu xuống từ `Object` sang `Integer` hợp lệ lúc biên dịch, nhưng `o` thực tế là `String` → **Runtime `ClassCastException`**.",
                    "(6) `instanceof` trên `null` không ném NPE mà trả về **`false`**.",
                ],
                "result": "(1) `true`; (2) `false`; (3) Compile Error; (4) Compile Error; (5) `ClassCastException`; (6) `false`.",
            }
        ],
        "comparisonTables": [
            {
                "title": "Bản đồ phân loại nhanh 17 Bẫy Java IT3100 theo loại kết quả",
                "headers": ["Loại kết quả", "Nhóm bẫy tiêu biểu cần nhận diện ngay"],
                "rows": [
                    ["**Lỗi biên dịch (Compile Error)**", "`short+short` thiếu cast; `float` thiếu `f`; `this`/`super` sai vị trí hoặc trong `static`; thiếu `super(args)`; `this()` + `super()` cùng lúc; override thu hẹp access / thiếu `public` cho interface; `abstract private/static/final`; `catch` cha trước con; `List<Parent> = new ArrayList<Child>()`; `List<?>.add(x)`; override `throws` checked rộng hơn"],
                    ["**Ngoại lệ lúc chạy (Runtime Exception)**", "Downcast sai kiểu thật (`ClassCastException`); phần tử mảng đối tượng `null` (`NullPointerException`); chia nguyên cho 0 (`ArithmeticException`); xóa khi `for-each` (`ConcurrentModificationException`); chỉ số mảng/chuỗi vượt biên (`IndexOutOfBoundsException`)"],
                    ["**Output bất ngờ (Tricky Output)**", "`==` vs `equals()` (`Integer` 127 vs 128, `Value`/`StringBuilder` chưa override); `String.concat` quên gán; `swap(a, b)` không đổi biến gốc; Field Hiding & Static Method Hiding dùng kiểu khai báo; Overload chọn theo kiểu khai báo; `finally` chạy trước `return`; `event.consume()` ngắt Capturing/Bubbling"],
                ],
            }
        ],
        "diagrams": [],
        "commonMistakes": [
            "Đoán cảm tính output thay vì kiểm tra **compile-time validity** trước — nhiều câu đề thi IT3100 cố tình đặt 1 lỗi biên dịch ẩn (như thiếu `public`, `catch` ngược, mất default constructor) và đáp án đúng là *\"Lỗi biên dịch\"*!",
            "Nhầm lẫn giữa `Runtime Exception` và `Compile Error` khi gặp Downcasting sai kiểu (`(Sub) new Super()` biên dịch được nhưng lỗi lúc chạy!).",
        ],
        "mcqTraps": [
            "**Mẹo tối thượng khi gặp phương án \"Lỗi biên dịch\":** Luôn kiểm tra 6 chốt chặn theo đúng thứ tự: (1) Kiểu & Ép kiểu, (2) Access modifier & `final`/`abstract`, (3) Constructor `super()`/`this()`, (4) `static` context, (5) `catch` order & Checked Exception, (6) Generics invariance / wildcard `add`.",
        ],
        "selfCheckQuestionIds": [],
        "sourceRefs": [
            sref(4, 36, "Bài 4: == vs equals() & Stack/Heap"),
            sref(5, 32, "Bài 5: Pass-by-value, static, String Pool"),
            sref(6, 43, "Bài 6: Constructor chaining & super()"),
            sref(7, 14, "Bài 7: Overriding, abstract, interface, final"),
            sref(8, 18, "Bài 8: Static vs Dynamic Binding & Downcasting"),
            sref(9, 57, "Bài 9: Generics invariance & Wildcard"),
            sref(10, 30, "Bài 10: Exception hierarchy, catch order & finally"),
            sref(11, 75, "Bài 11: JavaFX lifecycle & Event Capturing/Bubbling"),
            sref(12, 45, "Bài 12: UML Relationships & Multiplicity"),
            sref(16, 36, "Bài tập luyện tập: Các bài bẫy Java kinh điển", "SUMMARY"),
        ],
        "practiceTopicFilter": {"chapterId": "it3100-ch-12", "topicId": "it3100-tp-java-traps-synthesis"},
        "estimatedMinutes": 60,
        "contentVersion": CONTENT_VERSION,
    }


# ============================================================================
# 3. FLASHCARDS (SM-2 High-Discrimination Deck across CH1 - CH12)
# ============================================================================


def build_flashcards() -> list[dict[str, Any]]:
    raw_cards: list[tuple[int, str, str, str, str, str, tuple[int, int, str], list[str], str]] = [
        # ---- CH01 (10 cards) ----
        (1, "it3100-tp-oop-fundamentals", "CONFUSABLE",
         "Phân biệt **Lớp (Class)** và **Đối tượng (Object)** trong OOP?",
         "**Lớp** là bản thiết kế (*blueprint* / khuôn mẫu) định nghĩa thuộc tính và phương thức chung. **Đối tượng** là một thể hiện cụ thể (*instance*) được cấp phát bộ nhớ riêng từ lớp, có **trạng thái** (*state*) và **hành vi** (*behavior*) cụ thể.",
         "Nhớ ví dụ bản vẽ xe đạp vs chiếc xe đạp đang chạy.", (1, 16, "SLIDE"), ["class", "object"], "FOUNDATION"),
        (1, "it3100-tp-oop-fundamentals", "CONFUSABLE",
         "Sự khác biệt cốt lõi giữa **Thông điệp (Message)** và **Phương thức (Method)**?",
         "**Thông điệp** là yêu cầu dịch vụ gửi tới đối tượng (không chứa mã thực thi). **Phương thức** là đoạn mã cài đặt cụ thể bên trong lớp nhận để đáp ứng thông điệp đó.",
         "Một thông điệp có thể được các đối tượng khác nhau đáp trả bằng các phương thức khác nhau.", (1, 20, "SLIDE"), ["message", "method"], "STANDARD"),
        (1, "it3100-tp-oop-fundamentals", "CONFUSABLE",
         "So sánh công thức tư duy giữa **Lập trình hướng cấu trúc** và **Lập trình hướng đối tượng**?",
         "Hướng cấu trúc: `Data Structures + Algorithms = Program` (dữ liệu tách rời hàm). Hướng đối tượng: `Objects + Messages = Program` (dữ liệu và hành vi gắn kết trong đối tượng).",
         "Slide Bài 1 tr. 22.", (1, 22, "SLIDE"), ["structured", "oop"], "FOUNDATION"),
        (1, "it3100-tp-oop-fundamentals", "CONCEPT",
         "Liệt kê **5 đặc tính** của lập trình hướng đối tượng theo Alan Kay?",
         "1) Tất cả đều là đối tượng; 2) Chương trình là tập các đối tượng tương tác với nhau; 3) Mỗi đối tượng có bộ nhớ dữ liệu độc lập riêng; 4) Mỗi đối tượng thuộc một lớp đặc trưng; 5) Mọi đối tượng cùng lớp có hành vi giống nhau.",
         "Chú ý ý (3): dữ liệu thể hiện là độc lập, không dùng chung.", (1, 21, "SLIDE"), ["alan-kay", "oop"], "STANDARD"),
        (1, "it3100-tp-oop-four-pillars", "CONCEPT",
         "Nêu ngắn gọn **4 nguyên lý cơ bản** của lập trình hướng đối tượng?",
         "1) **Trừu tượng hóa** (*Abstraction*): giữ đặc điểm thiết yếu theo góc nhìn; 2) **Đóng gói** (*Encapsulation*): gom dữ liệu-hành vi & che giấu cài đặt; 3) **Kế thừa** (*Inheritance*): phân cấp cha–con tái sử dụng; 4) **Đa hình** (*Polymorphism*): một tên gọi, nhiều cách thực thi.",
         "4 trụ cột xuyên suốt IT3100.", (1, 24, "SLIDE"), ["4-pillars", "oop"], "FOUNDATION"),
        (1, "it3100-tp-java-platform", "CONFUSABLE",
         "Phân biệt **JVM**, **JRE** và **JDK**?",
         "**JVM**: máy ảo chạy Bytecode (`.class`); **JRE** = `JVM` + thư viện chuẩn (môi trường chạy); **JDK** = `JRE` + công cụ phát triển (`javac`, debugger). Quan hệ bao hàm: `JVM ⊂ JRE ⊂ JDK`.",
         "Người dùng cuối cần JRE; lập trình viên cần JDK.", (1, 31, "SLIDE"), ["jvm", "jre", "jdk"], "FOUNDATION"),
        (1, "it3100-tp-java-platform", "CONFUSABLE",
         "Trong Java, thành phần nào **độc lập nền tảng** và thành phần nào **phụ thuộc hệ điều hành**?",
         "**Bytecode (`.class`)** là thành phần **độc lập nền tảng** (*architecture-neutral*). **JVM** là thành phần **phụ thuộc hệ điều hành** (Windows, macOS, Linux có bộ cài JVM riêng).",
         "Bẫy trắc nghiệm rất hay đảo hai vế này!", (1, 35, "SLIDE"), ["bytecode", "jvm", "trap"], "STANDARD"),
        (1, "it3100-tp-java-platform", "CONCEPT",
         "Mô hình dịch của Java là thuần biên dịch hay thuần thông dịch?",
         "**Kết hợp cả hai:** Trình biên dịch `javac` biên dịch mã nguồn `.java` sang mã trung gian **Bytecode** (`.class`), sau đó **JVM** thông dịch (và biên dịch JIT) Bytecode sang mã máy lúc chạy.",
         "Write Once, Run Anywhere.", (1, 35, "SLIDE"), ["compilation", "bytecode"], "FOUNDATION"),
        (1, "it3100-tp-java-platform", "TERM",
         "Java có phải là ngôn ngữ hướng đối tượng **thuần túy 100%** không? Tại sao?",
         "**Không.** Java vẫn giữ **8 kiểu dữ liệu nguyên thủy** (`byte`, `short`, `int`, `long`, `float`, `double`, `char`, `boolean`) không phải đối tượng (nhằm tối ưu hiệu năng).",
         "Khác với Smalltalk nơi mọi thứ kể cả số nguyên đều là đối tượng.", (1, 37, "SLIDE"), ["java", "primitive"], "STANDARD"),
        (1, "it3100-tp-java-platform", "TERM",
         "Quy tắc đặt tên tệp `.java` khi chứa một lớp `public`?",
         "Một tệp `.java` chứa tối đa **1 lớp `public`**, và tên tệp (phân biệt hoa/thường) phải **trùng chính xác** với tên lớp `public` đó. Khi chạy bằng lệnh `java`, KHÔNG kèm đuôi `.class`.",
         "Ví dụ: `public class Bike` bắt buộc lưu trong `Bike.java`.", (1, 46, "SLIDE"), ["syntax", "javac"], "FOUNDATION"),

        # ---- CH02 (12 cards) ----
        (2, "it3100-tp-java-syntax-types", "CONCEPT",
         "Quy tắc đặt **định danh (identifier)** hợp lệ trong Java?",
         "Chỉ gồm chữ cái, chữ số `0–9`, dấu `_` và `$`; **không bắt đầu bằng chữ số**; không chứa khoảng trắng hay ký tự đặc biệt khác (`-`, `@`, `#`); không trùng từ khóa Java (`class`, `goto`, `const`, ...); phân biệt hoa/thường.",
         "`$abc` và `_1` đều HỢP LỆ!", (2, 9, "SLIDE"), ["identifier", "syntax"], "FOUNDATION"),
        (2, "it3100-tp-java-syntax-types", "FORMULA",
         "Kích thước và miền giá trị của 4 kiểu số nguyên có dấu trong Java?",
         "`byte` (8-bit: $[-128, 127]$), `short` (16-bit: $[-32768, 32767]$), `int` (32-bit: $[-2^{31}, 2^{31}-1]$), `long` (64-bit: $[-2^{63}, 2^{63}-1]$). Công thức chung $n$-bit: $[-2^{n-1}, 2^{n-1}-1]$.",
         "Nhớ `char` là 16-bit KHÔNG dấu `[0, 65535]`.", (2, 23, "SLIDE"), ["primitive", "range"], "FOUNDATION"),
        (2, "it3100-tp-java-syntax-types", "CONFUSABLE",
         "Tại sao dòng `short a = 6, b = 7; short c = a + b;` gây **lỗi biên dịch**, nhưng `a += b;` lại **hợp lệ**?",
         "Trong Java, toán tử số học trên `byte`/`short`/`char` tự động **nâng bậc lên `int`** nên `a + b` có kiểu `int`, không tự ép về `short`. Còn toán tử gán kép `a += b` tự động chèn ép kiểu ngầm `a = (short)(a + b)`.",
         "Bẫy kinh điển Bài 2 tr. 35 & m016 câu 4!", (2, 35, "SLIDE"), ["casting", "numeric-promotion", "trap"], "STANDARD"),
        (2, "it3100-tp-java-syntax-types", "CONFUSABLE",
         "Giá trị của `int x = 032;` trong Java là bao nhiêu? Còn `int y = 08;` thì sao?",
         "Số nguyên bắt đầu bằng chữ số `0` là **hệ bát phân (Octal)**: `032` = $3\\times 8 + 2 = 26$. Còn `08` gây **lỗi biên dịch** vì hệ bát phân chỉ có các chữ số `0..7`.",
         "Cẩn thận số `0` đứng đầu literal!", (2, 28, "SLIDE"), ["literal", "octal", "trap"], "STANDARD"),
        (2, "it3100-tp-java-syntax-types", "CONFUSABLE",
         "Khai báo `float f = 3.14;` có biên dịch được không?",
         "**Không (lỗi biên dịch).** Mọi hằng số thực trong Java mặc định có kiểu `double` (64-bit), không tự thu hẹp về `float` (32-bit). Phải viết `float f = 3.14f;` hoặc `(float) 3.14`.",
         "Tương tự, hằng `long` vượt quá `int` cần hậu tố `L`.", (2, 29, "SLIDE"), ["float", "literal", "trap"], "FOUNDATION"),
        (2, "it3100-tp-java-syntax-types", "CONFUSABLE",
         "Thứ tự ép kiểu tự động (**widening**) của kiểu số nguyên thủy là gì? `short` và `char` có tự chuyển đổi cho nhau không?",
         "`byte → short → int → long → float → double` (và `char → int`). **`short` và `char` KHÔNG tự chuyển đổi cho nhau** vì `short` có dấu còn `char` không dấu (`0..65535`).",
         "Phải ép kiểu tường minh giữa `short` và `char`.", (2, 33, "SLIDE"), ["widening", "casting"], "STANDARD"),
        (2, "it3100-tp-operators-control-flow", "CONCEPT",
         "Kết quả của `double d = 10 / 3;` là `3.333...` hay `3.0`?",
         "**`3.0`.** Vì cả `10` và `3` đều là `int`, phép chia nguyên thực hiện trước ra `3`, sau đó mới widening sang `double` thành `3.0`. Muốn chia thực phải viết `10.0 / 3` hoặc `(double) 10 / 3`.",
         "Kiểu của phép toán phụ thuộc toán hạng, không phụ thuộc biến nhận bên trái.", (2, 40, "SLIDE"), ["division", "operators"], "FOUNDATION"),
        (2, "it3100-tp-operators-control-flow", "CONFUSABLE",
         "Dự đoán giá trị `x`, `y` sau: `int x = 5, y = 10; boolean b = (x++ > 5) && (++y > 10);`?",
         "`x = 6`, `y = 10`, `b = false`. `x++ > 5` so sánh `5 > 5` (`false`) rồi tăng `x` lên `6`; do `&&` **đoản mạch (short-circuit)**, vế phải `++y > 10` không chạy nên `y` giữ nguyên `10`.",
         "Nếu dùng `&` (không đoản mạch), `y` sẽ thành `11`.", (2, 50, "SLIDE"), ["short-circuit", "output-trace"], "STANDARD"),
        (2, "it3100-tp-operators-control-flow", "CONCEPT",
         "Trong Java, câu lệnh `switch` KHÔNG hỗ trợ những kiểu nguyên thủy nào? Hiện tượng gì xảy ra nếu quên `break;`?",
         "`switch` **KHÔNG** hỗ trợ `long`, `float`, `double`, `boolean` (chỉ hỗ trợ `byte`, `short`, `char`, `int`, `enum`, `String`). Quên `break;` gây **fall-through**: chạy trượt liên tiếp qua các nhánh `case` bên dưới.",
         "Rất hay gặp trong câu hỏi output của `switch`.", (2, 52, "SLIDE"), ["switch", "fall-through"], "STANDARD"),
        (2, "it3100-tp-java-arrays", "CONFUSABLE",
         "Phân biệt cách lấy kích thước của **Mảng**, **String** và **Collection** trong Java?",
         "- Mảng: `arr.length` (**thuộc tính**, không có `()`)\n- `String`: `str.length()` (**phương thức**)\n- `Collection`/`List`/`Map`: `list.size()` (**phương thức**)",
         "Lỗi cú pháp cực hay bị bẫy trong trắc nghiệm.", (2, 71, "SLIDE"), ["array", "length", "syntax"], "FOUNDATION"),
        (2, "it3100-tp-java-arrays", "CONCEPT",
         "Khai báo mảng 2 chiều `int[][] a = new int[3][];` có hợp lệ trong Java không?",
         "**Hoàn toàn hợp lệ.** Mảng 2 chiều trong Java là *mảng của các mảng* (*jagged array*): chỉ cần biết kích thước chiều đầu tiên (`3` hàng), từng hàng `a[i]` có thể cấp phát độ dài khác nhau sau đó.",
         "Còn `new int[][3]` thì LỖI BIÊN DỊCH!", (2, 73, "SLIDE"), ["2d-array", "jagged-array"], "STANDARD"),
        (2, "it3100-tp-uml-intro", "DIAGRAM",
         "Phân loại các biểu đồ UML sau thành nhóm **Cấu trúc** vs **Hành vi**: Class, Use Case, Activity, Object, Sequence, Package?",
         "- **Cấu trúc (Structural — tĩnh):** Class, Object, Package (cùng Component, Deployment).\n- **Hành vi (Behavioral — động):** Use Case, Activity, Sequence (cùng State Machine, Communication).",
         "Use Case là biểu đồ HÀNH VI, không phải cấu trúc!", (2, 89, "SLIDE"), ["uml", "diagrams"], "FOUNDATION"),

        # ---- CH03 (9 cards) ----
        (3, "it3100-tp-abstraction-class", "CONFUSABLE",
         "Phân biệt nhanh **Trừu tượng hóa (Abstraction)** và **Đóng gói (Encapsulation)** qua câu chữ đề thi?",
         "**Trừu tượng hóa**: chú trọng đặc trưng quan trọng theo góc nhìn bài toán, bỏ qua chi tiết ít quan trọng (*What*). **Đóng gói**: gom dữ liệu + hành vi vào lớp và **che giấu chi tiết cài đặt**, chỉ lộ giao diện công khai (*How*).",
         "Đề m016 câu 11 và câu 12.", (3, 7, "SLIDE"), ["abstraction", "encapsulation"], "FOUNDATION"),
        (3, "it3100-tp-abstraction-class", "CONCEPT",
         "**Chữ ký phương thức (Method Signature)** trong Java gồm những thành phần nào?",
         "Chỉ gồm **tên phương thức** và **danh sách kiểu (cùng số lượng, thứ tự) các tham số**. Kiểu trả về, tên biến tham số, access modifier và `throws` **KHÔNG** thuộc chữ ký phương thức.",
         "Nền tảng để hiểu Overloading và Overriding.", (3, 24, "SLIDE"), ["signature", "method"], "FOUNDATION"),
        (3, "it3100-tp-abstraction-class", "TERM",
         "Gói nào trong Java được trình biên dịch **tự động `import`** vào mọi tệp nguồn?",
         "Gói **`java.lang`** (chứa `Object`, `String`, `Math`, `System`, các lớp Wrapper, `Exception`, `RuntimeException`, ...).",
         "Các lớp như `Scanner` hay `ArrayList` thuộc `java.util` nên vẫn phải tự import.", (3, 21, "SLIDE"), ["package", "java.lang"], "FOUNDATION"),
        (3, "it3100-tp-encapsulation-access", "CONCEPT",
         "Xếp hạng 4 chỉ định truy cập từ **chặt nhất đến rộng nhất** và nêu phạm vi của từng mức?",
         "`private` (chỉ cùng lớp) < `default`/không ghi (cùng lớp + cùng gói) < `protected` (cùng lớp + cùng gói + lớp con khác gói) < `public` (mọi nơi).",
         "Chú ý: `protected` rộng hơn `default`!", (3, 28, "SLIDE"), ["access-modifiers", "encapsulation"], "FOUNDATION"),
        (3, "it3100-tp-encapsulation-access", "CONFUSABLE",
         "Một lớp ở **cùng gói** nhưng **không kế thừa** có truy cập được thành viên `protected` không? Còn lớp ở **khác gói không kế thừa** thì sao?",
         "- **Cùng gói, không kế thừa:** **CÓ** truy cập được `protected`.\n- **Khác gói, không kế thừa:** **KHÔNG** (chỉ truy cập được `public`).",
         "Bẫy cực phổ biến về `protected` trong Java!", (3, 28, "SLIDE"), ["protected", "access-modifiers", "trap"], "STANDARD"),
        (3, "it3100-tp-encapsulation-access", "CONFUSABLE",
         "Một lớp ngoài cùng (*top-level class*) có thể dùng những chỉ định truy cập nào?",
         "Chỉ được dùng **`public`** hoặc **`default`** (không ghi). Khai báo `private class A {}` hoặc `protected class A {}` ở cấp ngoài cùng gây **lỗi biên dịch**.",
         "Chỉ lớp lồng nhau (nested/inner class) mới dùng được `private`/`protected`.", (3, 19, "SLIDE"), ["class", "access-modifiers"], "STANDARD"),
        (3, "it3100-tp-encapsulation-access", "CONCEPT",
         "Hai vai trò chính của cặp phương thức **Getter** và **Setter** trong đóng gói là gì?",
         "- **Getter** (truy vấn): đọc giá trị thuộc tính `private` mà **không làm thay đổi trạng thái** đối tượng.\n- **Setter** (thiết lập): thay đổi thuộc tính kèm **kiểm soát tính hợp lệ** (*validation*) dữ liệu đầu vào.",
         "Slide Bài 3 tr. 40–41.", (3, 40, "SLIDE"), ["getter", "setter", "encapsulation"], "FOUNDATION"),
        (3, "it3100-tp-uml-class-object-pkg", "DIAGRAM",
         "Trong UML, hình chữ nhật biểu diễn **Lớp** có mấy ngăn và phân biệt thế nào với biểu diễn **Đối tượng**?",
         "Lớp có **3 ngăn**: Tên lớp / Thuộc tính / Phương thức. Đối tượng ghi dạng **`tenDoiTuong:TenLop`** (hoặc `:TenLop` nếu ẩn danh, thường gạch chân) kèm giá trị cụ thể của từng thuộc tính (`name = \"An\"`).",
         "Slide Bài 3 tr. 31–32.", (3, 31, "SLIDE"), ["uml", "class", "object"], "FOUNDATION"),
        (3, "it3100-tp-abstraction-class", "TERM",
         "Thứ tự bắt buộc của `package`, `import` và khai báo `class` trong một tệp `.java`?",
         "1) Dòng `package ...;` (nếu có, tối đa 1 dòng, phải là lệnh đầu tiên);\n2) Các dòng `import ...;` (0 hoặc nhiều);\n3) Các khai báo `class` / `interface`.",
         "Đặt `import` trên `package` là lỗi biên dịch.", (3, 20, "SLIDE"), ["package", "import", "syntax"], "FOUNDATION"),

        # ---- CH04 (10 cards) ----
        (4, "it3100-tp-constructors-this", "CONCEPT",
         "Khi nào trình biên dịch Java tự động tạo **default constructor** và khi nào thì **KHÔNG**?",
         "Chỉ tự tạo default constructor không tham số khi lập trình viên **không viết bất kỳ constructor nào** trong lớp. Ngay khi tự viết dù chỉ 1 constructor (có tham số), trình biên dịch **ngừng** tự sinh default constructor.",
         "Gây lỗi khi gọi `new MyClass()` hoặc lớp con gọi ngầm `super()`.", (4, 14, "SLIDE"), ["constructor", "default-constructor"], "FOUNDATION"),
        (4, "it3100-tp-constructors-this", "CONFUSABLE",
         "Điều gì xảy ra nếu vô tình viết `public void Student() { ... }` trong lớp `Student`?",
         "Biên dịch vẫn thành công, nhưng Java coi đó là một **phương thức thông thường** có tên trùng tên lớp (KHÔNG phải constructor!). Do đó lệnh `new Student()` sẽ gọi default constructor rỗng tự sinh, không chạy mã trong `void Student()`.",
         "Constructor tuyệt đối không có kiểu trả về, kể cả `void`.", (4, 9, "SLIDE"), ["constructor", "trap"], "STANDARD"),
        (4, "it3100-tp-constructors-this", "TERM",
         "Những từ khóa nào **KHÔNG được phép** dùng cho Constructor?",
         "`abstract`, `static`, `final`, `native`, `synchronized`. (Ngược lại, constructor **được phép** dùng cả 4 access modifier: `public`, `protected`, `default`, `private`).",
         "Slide Bài 4 tr. 10.", (4, 10, "SLIDE"), ["constructor", "modifiers"], "STANDARD"),
        (4, "it3100-tp-constructors-this", "CONFUSABLE",
         "Lệnh `Employee[] arr = new Employee[10];` tạo ra bao nhiêu đối tượng `Employee` và `arr[0]` có giá trị gì?",
         "Tạo ra **0 đối tượng `Employee`** (chỉ cấp phát 1 mảng gồm 10 tham chiếu). Mọi phần tử `arr[0]..arr[9]` đều mặc định là **`null`** — truy cập `arr[0].getName()` ngay sẽ ném **`NullPointerException`**.",
         "Phải `new Employee(...)` cho từng phần tử.", (4, 21, "SLIDE"), ["array", "null", "trap"], "STANDARD"),
        (4, "it3100-tp-constructors-this", "CONCEPT",
         "Nêu 3 công dụng chính của từ khóa `this` và ngữ cảnh nơi `this` bị cấm?",
         "1) Phân biệt thuộc tính với tham số trùng tên (`this.x = x`); 2) Gọi constructor khác cùng lớp (`this(...)`); 3) Trả về hoặc truyền tham chiếu đối tượng hiện tại. **Bị cấm** dùng trong phương thức/khối `static`.",
         "Slide Bài 4 tr. 29.", (4, 29, "SLIDE"), ["this", "static"], "FOUNDATION"),
        (4, "it3100-tp-memory-comparison", "CONCEPT",
         "Phân biệt dữ liệu lưu trên **Stack** và trên **Heap** trong JVM?",
         "**Stack**: lưu biến cục bộ kiểu nguyên thủy và biến tham chiếu (chứa địa chỉ trỏ sang Heap) theo từng khung lời gọi hàm. **Heap**: lưu tất cả các đối tượng (và mảng) được tạo bằng toán tử `new`.",
         "Slide Bài 4 tr. 33–35.", (4, 33, "SLIDE"), ["stack", "heap", "memory"], "FOUNDATION"),
        (4, "it3100-tp-memory-comparison", "CONFUSABLE",
         "Cho `class Value { int i; }` (không ghi đè `equals`). Với `v1.i = 100; v2.i = 100;` (2 đối tượng `new Value()`), `v1.equals(v2)` trả về gì?",
         "**`false`!** Vì `Value` không ghi đè `equals()`, nó kế thừa cài đặt mặc định từ `java.lang.Object` là `return (this == obj);` — so sánh địa chỉ tham chiếu!",
         "Ví dụ trực tiếp trong Slide Bài 4 tr. 40.", (4, 40, "SLIDE"), ["equals", "==", "trap"], "STANDARD"),
        (4, "it3100-tp-memory-comparison", "CONFUSABLE",
         "Dự đoán kết quả: `Integer a = 100, b = 100; Integer c = 200, d = 200; System.out.print((a == b) + \" \" + (c == d));`?",
         "**`true false`!** Autoboxing gọi `Integer.valueOf()`, vốn cache sẵn các giá trị trong đoạn **`[-128, 127]`** nên `a` và `b` cùng trỏ 1 đối tượng, còn `200` tạo 2 đối tượng khác nhau trên Heap.",
         "So sánh giá trị Wrapper luôn dùng `.equals()`!", (4, 39, "SLIDE"), ["integer-cache", "==", "output-trace"], "ADVANCED"),
        (4, "it3100-tp-memory-comparison", "CONCEPT",
         "Khi nào một đối tượng trên Heap đủ điều kiện bị **Garbage Collector (GC)** thu hồi? Gọi `System.gc()` có chắc chắn thu hồi ngay không?",
         "Khi **không còn bất kỳ tham chiếu hợp lệ nào** trỏ tới đối tượng đó (ví dụ gán biến sang đối tượng khác, gán `null`, hoặc biến cục bộ ra khỏi phạm vi). Gọi `System.gc()` chỉ mang tính **gợi ý** — JVM toàn quyền quyết định thời điểm chạy GC.",
         "Slide Bài 4 tr. 44–45.", (4, 44, "SLIDE"), ["gc", "memory"], "FOUNDATION"),
        (4, "it3100-tp-constructors-this", "CONFUSABLE",
         "Phân biệt giá trị mặc định của **thuộc tính lớp (field)** và **biến cục bộ (local variable)** trong Java?",
         "**Thuộc tính lớp** (và phần tử mảng) tự động nhận giá trị mặc định (`0`, `0.0`, `false`, `'\\u0000'`, `null`). **Biến cục bộ** bên trong phương thức **KHÔNG** có giá trị mặc định — đọc trước khi gán gây **lỗi biên dịch**.",
         "Rất hay xuất hiện trong câu hỏi tìm lỗi biên dịch.", (4, 18, "SLIDE"), ["default-value", "local-variable"], "FOUNDATION"),

        # ---- CH05 (12 cards) ----
        (5, "it3100-tp-overloading-this-chaining", "CONFUSABLE",
         "Hai phương thức `int f(int a)` và `double f(int a)` trong cùng một lớp có phải là **Method Overloading** hợp lệ không?",
         "**Không — Lỗi biên dịch!** Chồng phương thức bắt buộc khác nhau về **danh sách tham số** (số lượng, kiểu hoặc thứ tự kiểu). Chỉ khác kiểu trả về vẫn trùng chữ ký `f(int)`.",
         "Slide Bài 5 tr. 9.", (5, 9, "SLIDE"), ["overloading", "signature", "trap"], "FOUNDATION"),
        (5, "it3100-tp-overloading-this-chaining", "CONFUSABLE",
         "Lớp có hai phương thức `void m(int a, long b)` và `void m(long a, int b)`. Gọi `m(1, 2)` cho kết quả gì?",
         "**Lỗi biên dịch (ambiguous method call)!** Cả hai tham số đều là `int` nên cả hai phương thức đều cần đúng 1 bước widening (`int → long`), trình biên dịch không thể chọn cái nào ưu tiên hơn.",
         "Slide Bài 5 tr. 13.", (5, 13, "SLIDE"), ["overloading", "ambiguity", "trap"], "ADVANCED"),
        (5, "it3100-tp-overloading-this-chaining", "CONCEPT",
         "Thứ tự ưu tiên khớp tham số khi Java phân giải **Overloading**?",
         "1) **Khớp chính xác** (*exact match*)\n2) **Nâng kiểu nguyên thủy** (*widening*, vd `int → long`)\n3) **Autoboxing** (`int → Integer`)\n4) **Varargs** (`int...`).",
         "Varargs luôn có độ ưu tiên thấp nhất.", (5, 13, "SLIDE"), ["overloading", "resolution"], "ADVANCED"),
        (5, "it3100-tp-static-final-members", "CONFUSABLE",
         "Một phương thức `static` có thể truy cập trực tiếp biến instance hoặc gọi `this` không? Ngược lại, phương thức instance có truy cập được biến `static` không?",
         "- Từ `static` → non-static / `this`: **KHÔNG (lỗi biên dịch)** (phải tạo đối tượng mới truy cập được).\n- Từ instance → `static`: **CÓ** (hoàn toàn hợp lệ).",
         "Slide Bài 5 tr. 20–29.", (5, 20, "SLIDE"), ["static", "instance", "trap"], "FOUNDATION"),
        (5, "it3100-tp-static-final-members", "CONFUSABLE",
         "Với `final StringBuilder sb = new StringBuilder(\"Hi\");`, lệnh `sb.append(\"!\");` và lệnh `sb = new StringBuilder(\"Bye\");` cái nào hợp lệ?",
         "- `sb.append(\"!\");`: **HỢP LỆ** (thay đổi nội dung bên trong đối tượng).\n- `sb = new StringBuilder(\"Bye\");`: **LỖI BIÊN DỊCH** (`final` khóa tham chiếu không cho trỏ sang đối tượng khác).",
         "Bẫy `final` với đối tượng khả biến!", (5, 27, "SLIDE"), ["final", "reference", "trap"], "STANDARD"),
        (5, "it3100-tp-parameter-passing-varargs", "CONCEPT",
         "Cơ chế truyền tham số của Java là **pass-by-value** hay **pass-by-reference**? Giải thích với hàm `swap(Point a, Point b)`?",
         "Java **LUÔN truyền theo giá trị (pass-by-value)**. Với đối tượng, Java truyền **bản sao địa chỉ tham chiếu**: sửa thuộc tính `a.x = 5` làm đổi đối tượng gốc, nhưng tráo `a` và `b` trong `swap()` chỉ đổi bản sao cục bộ → biến gốc bên ngoài **không đổi**.",
         "Slide Bài 5 tr. 32–40.", (5, 32, "SLIDE"), ["pass-by-value", "swap", "trap"], "STANDARD"),
        (5, "it3100-tp-parameter-passing-varargs", "TERM",
         "Hai quy tắc cú pháp bắt buộc của tham số tùy ý **varargs (`Type... args`)** trong Java?",
         "1) Mỗi phương thức chỉ được có **tối đa 1** tham số varargs;\n2) Tham số varargs **bắt buộc đứng ở vị trí cuối cùng** trong danh sách tham số (bên trong thân xử lý như mảng `Type[]`).",
         "`void f(int... a, String b)` là lỗi biên dịch.", (5, 41, "SLIDE"), ["varargs", "syntax"], "FOUNDATION"),
        (5, "it3100-tp-java-utility-classes", "CONFUSABLE",
         "Dự đoán output:\n```java\nString s1 = \"Java\";\nString s2 = \"Java\";\nString s3 = new String(\"Java\");\nSystem.out.print((s1 == s2) + \" \" + (s1 == s3) + \" \" + s1.equals(s3));\n```",
         "**`true false true`**. `s1` và `s2` dùng chung literal trong **String Pool** (`==` là `true`); `s3` tạo đối tượng mới trên Heap (`==` là `false`); `equals()` so sánh nội dung (`true`).",
         "Slide Bài 5 tr. 62–65.", (5, 64, "SLIDE"), ["string-pool", "==", "output-trace"], "FOUNDATION"),
        (5, "it3100-tp-java-utility-classes", "CONFUSABLE",
         "Dự đoán output:\n```java\nString s = \"HUST\";\ns.concat(\" OOP\");\nSystem.out.println(s);\n```",
         "**`HUST`** (không phải `HUST OOP`!). Vì `String` **bất biến (immutable)**, `s.concat(\" OOP\")` tạo đối tượng mới nhưng không được gán lại cho `s` nên bị bỏ qua.",
         "Muốn đổi phải viết `s = s.concat(\" OOP\");`.", (5, 66, "SLIDE"), ["string", "immutable", "output-trace"], "FOUNDATION"),
        (5, "it3100-tp-java-utility-classes", "CONFUSABLE",
         "So sánh nhanh **`String`**, **`StringBuffer`** và **`StringBuilder`**?",
         "- `String`: **bất biến**, lưu ở String Pool/Heap, chậm khi nối chuỗi trong vòng lặp.\n- `StringBuffer`: **khả biến**, **đồng bộ (thread-safe)**.\n- `StringBuilder`: **khả biến**, không đồng bộ (nhanh nhất trong đơn luồng).",
         "Slide Bài 5 tr. 66–70.", (5, 68, "SLIDE"), ["string", "stringbuffer", "stringbuilder"], "FOUNDATION"),
        (5, "it3100-tp-java-utility-classes", "CONFUSABLE",
         "Dự đoán kết quả: `new StringBuilder(\"Hi\").equals(new StringBuilder(\"Hi\"))`?",
         "**`false`!** Khác với `String`, cả `StringBuffer` và `StringBuilder` đều **KHÔNG ghi đè `Object.equals()`**, nên `.equals()` chỉ so sánh địa chỉ tham chiếu (`==`).",
         "Muốn so sánh nội dung phải chuyển sang `.toString().equals(...)`.", (5, 68, "SLIDE"), ["stringbuilder", "equals", "trap"], "ADVANCED"),
        (5, "it3100-tp-java-utility-classes", "CONFUSABLE",
         "Dự đoán kết quả: `String a = \"He\" + \"llo\"; String x = \"He\"; String b = x + \"llo\";` → `a == \"Hello\"` và `b == \"Hello\"` lần lượt là gì?",
         "`a == \"Hello\"` là **`true`** (nối 2 hằng literal được gộp ngay lúc biên dịch trong String Pool); `b == \"Hello\"` là **`false`** (nối có biến `x` diễn ra ở runtime tạo đối tượng mới trên Heap).",
         "Bẫy String Pool nâng cao hay gặp trong đề HUST!", (5, 64, "SLIDE"), ["string-pool", "trap", "output-trace"], "ADVANCED"),

        # ---- CH06 (10 cards) ----
        (6, "it3100-tp-reusability-aggregation", "CONFUSABLE",
         "Phân biệt hai cơ chế tái sử dụng mã nguồn: **Kết tập (Aggregation)** và **Kế thừa (Inheritance)**?",
         "- **Kết tập**: tái sử dụng qua **đối tượng** (quan hệ **`has-a`**, lớp toàn thể chứa thuộc tính là đối tượng lớp bộ phận; UML vẽ **hình thoi**).\n- **Kế thừa**: tái sử dụng qua **lớp** (quan hệ **`is-a`**, `extends`; UML vẽ **tam giác rỗng**).",
         "Slide Bài 6 tr. 26 & m016 câu 3.", (6, 26, "SLIDE"), ["aggregation", "inheritance"], "FOUNDATION"),
        (6, "it3100-tp-inheritance-object-access", "CONCEPT",
         "Lớp nào là lớp gốc tối cao của mọi cây phân cấp kế thừa trong Java? Nó cung cấp những phương thức tiêu biểu nào?",
         "**`java.lang.Object`**. Mọi lớp không có `extends` đều mặc định kế thừa trực tiếp `Object`. Các phương thức tiêu biểu: `toString()`, `equals(Object)`, `hashCode()`, `getClass()`, `clone()`, `finalize()`.",
         "Slide Bài 6 tr. 30–31.", (6, 30, "SLIDE"), ["object", "inheritance"], "FOUNDATION"),
        (6, "it3100-tp-inheritance-object-access", "CONCEPT",
         "Lớp con **kế thừa được** những thành viên nào và **KHÔNG kế thừa được** những gì từ lớp cha?",
         "- **Kế thừa được:** `public`, `protected`, và `default` (chỉ khi lớp con **cùng gói** lớp cha).\n- **KHÔNG kế thừa được:** thành viên **`private`** và **Constructor** (lớp con chỉ gọi constructor cha qua `super(...)`).",
         "Slide Bài 6 tr. 32–35.", (6, 32, "SLIDE"), ["inheritance", "private", "constructor"], "FOUNDATION"),
        (6, "it3100-tp-constructor-chaining-super", "CONCEPT",
         "Thứ tự **khởi tạo** và **hủy bỏ** đối tượng trong cây kế thừa diễn ra như thế nào?",
         "- **Khởi tạo:** từ trên xuống dưới — **Lớp tổ tiên (`Object`) → Lớp cha → Lớp con**.\n- **Hủy bỏ:** ngược lại — **Lớp con trước, lớp cha sau**.",
         "Slide Bài 6 tr. 43.", (6, 43, "SLIDE"), ["initialization-order", "inheritance"], "FOUNDATION"),
        (6, "it3100-tp-constructor-chaining-super", "CONFUSABLE",
         "Tại sao khi lớp cha **chỉ có constructor có tham số** (không có default constructor), lớp con **bắt buộc** phải viết `super(args)` tường minh?",
         "Vì trình biên dịch tự chèn `super();` (không tham số) ở dòng đầu constructor lớp con nếu không có lời gọi `super(...)`/`this(...)` nào. Khi lớp cha không có constructor không tham số, lệnh `super();` ngầm định đó sẽ gây **lỗi biên dịch**!",
         "Câu hỏi lý thuyết kinh điển trong m016 tr. 5.", (6, 45, "SLIDE"), ["super", "constructor-chaining", "trap"], "STANDARD"),
        (6, "it3100-tp-constructor-chaining-super", "CONFUSABLE",
         "Đoạn mã constructor sau có biên dịch được không?\n```java\npublic A() {\n    super();\n    this(10);\n}\n```",
         "**KHÔNG — Lỗi biên dịch!** Cả `super(...)` và `this(...)` đều bắt buộc là **câu lệnh đầu tiên** trong constructor, nên không bao giờ được cùng xuất hiện trong một constructor.",
         "Đề m016 Bài 2 tr. 36.", (16, 36, "SUMMARY"), ["super", "this", "compile-error"], "STANDARD"),
        (6, "it3100-tp-constructor-chaining-super", "CONFUSABLE",
         "Dự đoán output (m016 tr. 37):\n```java\nclass M { int i; M(int i) { this.i = i--; } }\nclass N extends M { N(int i) { super(++i); System.out.println(i); } }\n// main: new N(26);\n```",
         "**`27`**! `++i` tăng tham số cục bộ `i` của `N` từ `26` lên `27` TRƯỚC khi truyền sang `M(27)`. Trong `M`, `i--` chỉ giảm tham số cục bộ của `M` sau khi gán `this.i = 27`, không ảnh hưởng `i` của `N`.",
         "Truy vết cẩn thận tiền tố `++i` và pass-by-value!", (16, 37, "SUMMARY"), ["constructor-chaining", "output-trace"], "ADVANCED"),
        (6, "it3100-tp-constructor-chaining-super", "CONFUSABLE",
         "So sánh **`this()`** và **`super()`** trong constructor?",
         "- `this(...)`: gọi **constructor khác trong cùng lớp** hiện tại.\n- `super(...)`: gọi **constructor của lớp cha trực tiếp**.\nGiống nhau: đều chỉ dùng trong constructor, bắt buộc ở **dòng đầu tiên**, và loại trừ lẫn nhau.",
         "Đề m016 Câu 5 tr. 8.", (16, 8, "SUMMARY"), ["this", "super"], "FOUNDATION"),
        (6, "it3100-tp-constructor-chaining-super", "CONCEPT",
         "Lớp cha chỉ có `Parent(int x)` (không có default constructor). Lớp con `Child extends Parent` có thể có constructor **không tham số `Child()`** không?",
         "**CÓ**, miễn là câu lệnh đầu tiên trong `Child()` gọi tường minh `super(giaTriMacDinh);` (ví dụ `super(0);`).",
         "Slide Bài 6 tr. 47.", (6, 47, "SLIDE"), ["super", "constructor"], "STANDARD"),
        (6, "it3100-tp-constructor-chaining-super", "CONCEPT",
         "Điều kiện cần và đủ để câu lệnh `A obj = new B();` biên dịch thành công (m016 Câu 11)?",
         "1) `B` là lớp con của `A` (`B extends A`) hoặc thực thi giao diện `A` (`B implements A`);\n2) `B` là lớp cụ thể (không `abstract`) và có constructor không tham số có thể truy cập được tại vị trí gọi.",
         "Slide m016 tr. 15.", (16, 15, "SUMMARY"), ["upcasting", "constructor"], "STANDARD"),

        # ---- CH07 (13 cards) ----
        (7, "it3100-tp-overriding-final", "CONCEPT",
         "Liệt kê **4 quy tắc bắt buộc** khi **Ghi đè phương thức (Method Overriding)** trong Java?",
         "1) **Cùng tên & giống hệt danh sách tham số**;\n2) **Cùng kiểu trả về** (hoặc kiểu con — *covariant return*);\n3) **Chỉ định truy cập không chặt hơn** lớp cha (`protected` → `protected`/`public`);\n4) **Không `throws` thêm Checked Exception rộng hơn** lớp cha.",
         "Slide Bài 7 tr. 14 & Bài 10 tr. 51.", (7, 14, "SLIDE"), ["overriding", "rules"], "FOUNDATION"),
        (7, "it3100-tp-overriding-final", "CONCEPT",
         "3 loại phương thức nào trong lớp cha **KHÔNG được phép ghi đè (override)**?",
         "1) **`static`** (chỉ là *method hiding*, không có đa hình);\n2) **`private`** (không kế thừa xuống lớp con);\n3) **`final`** (trình biên dịch cấm ghi đè).",
         "Slide Bài 7 tr. 16.", (7, 16, "SLIDE"), ["overriding", "static", "private", "final"], "FOUNDATION"),
        (7, "it3100-tp-overriding-final", "CONFUSABLE",
         "So sánh nhanh **Method Overloading** và **Method Overriding** về phạm vi, tham số và thời điểm liên kết?",
         "- **Overloading**: cùng lớp, **khác danh sách tham số**, liên kết **tĩnh (compile-time)**, áp dụng được cho `static`/`private`/`final`.\n- **Overriding**: cha–con, **giống hệt tham số**, liên kết **động (runtime)**, không áp dụng cho `static`/`private`/`final`.",
         "Slide m016 Câu 7 tr. 10.", (16, 10, "SUMMARY"), ["overloading", "overriding"], "FOUNDATION"),
        (7, "it3100-tp-overriding-final", "CONCEPT",
         "Nêu **3 công dụng** của từ khóa **`final`** khi gắn lên biến, phương thức và lớp?",
         "- **`final` biến**: hằng số (chỉ gán 1 lần);\n- **`final` phương thức**: cấm lớp con ghi đè (vẫn overload được);\n- **`final` lớp**: cấm tạo lớp con kế thừa (vd `String`, `Math`, `Integer`).",
         "Slide Bài 7 tr. 17–19.", (7, 19, "SLIDE"), ["final"], "FOUNDATION"),
        (7, "it3100-tp-abstract-class", "CONFUSABLE",
         "Những tổ hợp từ khóa nào đi với **`abstract`** là **BỊ CẤM (lỗi biên dịch)** trong Java?",
         "**`abstract private`**, **`abstract static`**, **`abstract final`** đều bị cấm vì mâu thuẫn với yêu cầu bắt buộc lớp con phải kế thừa và ghi đè phương thức trừu tượng! (Hợp lệ: `abstract public`, `abstract protected`, `abstract` default).",
         "Slide Bài 7 tr. 29.", (7, 29, "SLIDE"), ["abstract", "modifiers", "trap"], "STANDARD"),
        (7, "it3100-tp-abstract-class", "CONFUSABLE",
         "Một lớp `abstract` có bắt buộc phải chứa ít nhất 1 phương thức `abstract` không? Và nó có **constructor** không?",
         "- **Không bắt buộc** (một lớp `abstract` có thể có **0** phương thức `abstract`, nhưng vẫn không thể `new` trực tiếp).\n- **CÓ constructor** (được lớp con gọi thông qua `super(...)`). Ngược lại, có ≥1 phương thức `abstract` thì lớp **bắt buộc** phải `abstract`.",
         "Bẫy đảo chiều điều kiện cần và đủ!", (7, 29, "SLIDE"), ["abstract-class", "constructor", "trap"], "STANDARD"),
        (7, "it3100-tp-abstract-class", "DIAGRAM",
         "Trong Biểu đồ lớp UML, **lớp trừu tượng** và **phương thức trừu tượng** được ký hiệu như thế nào?",
         "Tên lớp trừu tượng và tên phương thức trừu tượng được viết bằng **chữ nghiêng (*italic*)** (hoặc kèm `{abstract}`).",
         "Slide Bài 7 tr. 34 & Bài 12 tr. 61.", (7, 34, "SLIDE"), ["uml", "abstract"], "FOUNDATION"),
        (7, "it3100-tp-interface-multiple-inheritance", "CONCEPT",
         "**Vấn đề hình thoi (Diamond Problem)** trong đa kế thừa là gì và Java giải quyết thế nào?",
         "Khi lớp D kế thừa cả B và C, mà B và C cùng kế thừa A, sẽ xảy ra xung đột tên và nhập nhằng bản sao thuộc tính/phương thức của A. Java giải quyết bằng cách chỉ cho **đơn kế thừa lớp (`extends`)** và dùng **`interface` (`implements`)** để đạt đa kế thừa hành vi.",
         "Slide Bài 7 tr. 38–39.", (7, 39, "SLIDE"), ["diamond-problem", "interface"], "FOUNDATION"),
        (7, "it3100-tp-interface-multiple-inheritance", "CONCEPT",
         "Các chỉ định ngầm định của **thuộc tính** và **phương thức trừu tượng** trong `interface` là gì?",
         "- Thuộc tính trong `interface`: ngầm định **`public static final`** (bắt buộc gán giá trị khởi tạo; cấm `private`/`protected`).\n- Phương thức trừu tượng trong `interface`: ngầm định **`public abstract`**.",
         "Slide Bài 7 tr. 48, 52.", (7, 48, "SLIDE"), ["interface", "modifiers"], "FOUNDATION"),
        (7, "it3100-tp-interface-multiple-inheritance", "CONFUSABLE",
         "Tại sao đoạn mã sau bị **lỗi biên dịch**?\n```java\ninterface Flyable { void fly(); }\nclass Bird implements Flyable {\n    void fly() { System.out.println(\"Fly\"); }\n}\n```",
         "Vì `fly()` trong `Flyable` ngầm định là **`public`**! Lớp `Bird` viết `void fly()` (mức `default`) đã **thu hẹp phạm vi truy cập** so với `public` → lỗi biên dịch. Phải sửa thành `public void fly()`.",
         "Một trong 3 bẫy interface hay ra thi nhất!", (7, 48, "SLIDE"), ["interface", "overriding", "compile-error"], "STANDARD"),
        (7, "it3100-tp-interface-multiple-inheritance", "CONFUSABLE",
         "So sánh khi nào nên dùng **Abstract Class** vs **Interface**?",
         "- **Abstract Class**: các lớp con **cùng bản chất (`is-a`)**, cần chia sẻ thuộc tính trạng thái, constructor và mã cài đặt chung.\n- **Interface**: đặc tả **vai trò/hành vi (`can-do`)** cho các lớp có thể khác bản chất, hoặc cần thực thi nhiều hợp đồng cùng lúc.",
         "Slide Bài 7 tr. 54–55 & m016 tr. 13–14.", (7, 54, "SLIDE"), ["abstract-class", "interface"], "STANDARD"),
        (7, "it3100-tp-interface-multiple-inheritance", "CONCEPT",
         "Từ **Java 8**, `interface` được bổ sung thêm 2 loại phương thức có phần thân nào? Nếu 1 lớp implements 2 interface trùng chữ ký `default` thì sao?",
         "Bổ sung phương thức **`default`** (có thể override ở lớp cài đặt) và **`static`** (chỉ gọi qua `TenInterface.phuongThuc()`, không kế thừa). Nếu trùng chữ ký `default` giữa 2 interface, lớp cài đặt **bắt buộc `@Override`** (có thể gọi `InterfaceA.super.m()`).",
         "Slide Bài 7 tr. 56–65.", (7, 58, "SLIDE"), ["interface", "java8", "default-method"], "STANDARD"),
        (7, "it3100-tp-interface-multiple-inheritance", "TERM",
         "Quan hệ kế thừa giữa **hai `interface`** dùng từ khóa `extends` hay `implements`? Một `interface` kế thừa được mấy `interface` khác?",
         "Dùng từ khóa **`extends`** (KHÔNG dùng `implements`), và một `interface` có thể `extends` **nhiều `interface` cùng lúc** (`interface C extends A, B`).",
         "Còn một lớp thì `extends` tối đa 1 lớp, `implements` nhiều interface.", (7, 42, "SLIDE"), ["interface", "extends"], "FOUNDATION"),

        # ---- CH08 (10 cards) ----
        (8, "it3100-tp-upcasting-downcasting", "CONFUSABLE",
         "Phân biệt **Upcasting** và **Downcasting** về cú pháp ép kiểu và rủi ro lúc chạy?",
         "- **Upcasting** (con → cha): **tự động**, luôn an toàn.\n- **Downcasting** (cha → con): **bắt buộc ép kiểu tường minh** `(SubClass) ref`, có nguy cơ ném **`ClassCastException` lúc chạy** nếu đối tượng thực tế không phải `SubClass`.",
         "Slide Bài 8 tr. 8–13.", (8, 8, "SLIDE"), ["upcasting", "downcasting"], "FOUNDATION"),
        (8, "it3100-tp-upcasting-downcasting", "CONFUSABLE",
         "Cho `class Sub extends Sandwich {}`. Lệnh `Sandwich s = new Sandwich(); Sub x = (Sub) s;` bị **lỗi biên dịch** hay **lỗi lúc chạy**?",
         "**Biên dịch thành công**, nhưng ném **`ClassCastException` lúc chạy**! Vì `Sub` là con của `Sandwich` nên ép kiểu hợp lệ ở compile-time, nhưng đối tượng thật trên Heap là `Sandwich` chứ không phải `Sub`.",
         "Slide Bài 8 Bài tập 1 tr. 22.", (8, 22, "SLIDE"), ["downcasting", "ClassCastException", "trap"], "STANDARD"),
        (8, "it3100-tp-upcasting-downcasting", "CONFUSABLE",
         "Biểu thức `Person p = null; System.out.println(p instanceof Person);` ném `NullPointerException` hay in gì?",
         "In ra **`false`** (KHÔNG ném `NullPointerException`)! Quy tắc của Java: `null instanceof AnyType` luôn trả về `false`.",
         "Slide Bài 8 tr. 14.", (8, 14, "SLIDE"), ["instanceof", "null", "trap"], "STANDARD"),
        (8, "it3100-tp-binding-polymorphism", "CONFUSABLE",
         "Phân biệt **Liên kết tĩnh (Static/Early Binding)** và **Liên kết động (Dynamic/Late Binding)** trong Java?",
         "- **Liên kết tĩnh (compile-time)**: dựa trên **kiểu khai báo** của biến tham chiếu; áp dụng cho `static`, `private`, `final`, Overloading và **thuộc tính (fields)**.\n- **Liên kết động (runtime)**: dựa trên **kiểu thực tế của đối tượng**; mặc định trong Java cho phương thức instance ghi đè.",
         "Slide Bài 8 tr. 18–20.", (8, 18, "SLIDE"), ["static-binding", "dynamic-binding"], "FOUNDATION"),
        (8, "it3100-tp-binding-polymorphism", "CONFUSABLE",
         "Dự đoán output (Slide Bài 8 tr. 19):\n```java\nclass Human { public static void walk() { System.out.println(\"Human\"); } }\nclass Boy extends Human { public static void walk() { System.out.println(\"Boy\"); } }\n// main: Human obj = new Boy(); obj.walk();\n```",
         "**`Human`**! Vì `walk()` là phương thức **`static`**, Java áp dụng **liên kết tĩnh** dựa trên kiểu khai báo `Human` của `obj`, không phụ thuộc `new Boy()`.",
         "Phương thức `static` chỉ bị che khuất (*hiding*), không bị ghi đè đa hình!", (8, 19, "SLIDE"), ["static-binding", "output-trace", "trap"], "STANDARD"),
        (8, "it3100-tp-binding-polymorphism", "CONFUSABLE",
         "Dự đoán output (**Field Hiding**):\n```java\nclass A { int x = 10; }\nclass B extends A { int x = 20; }\n// main: A a = new B(); System.out.println(a.x);\n```",
         "**`10`**! Thuộc tính trong Java **KHÔNG có đa hình** — truy cập `a.x` luôn lấy thuộc tính theo **kiểu khai báo `A`** của tham chiếu `a`.",
         "Muốn lấy `20` phải downcast `((B) a).x` hoặc truy cập qua phương thức ghi đè `getX()`.", (8, 18, "SLIDE"), ["field-hiding", "output-trace", "trap"], "STANDARD"),
        (8, "it3100-tp-binding-polymorphism", "CONFUSABLE",
         "Với `Animal a = new Dog();` và lớp `Test` có 2 hàm overload `void f(Animal x)` và `void f(Dog x)`, lời gọi `test.f(a)` sẽ chọn hàm nào?",
         "Chọn **`f(Animal x)`**! Vì **Overloading** được phân giải tại **thời điểm biên dịch** dựa trên **kiểu khai báo** của đối số `a` (là `Animal`), không phải kiểu thực tế `Dog`.",
         "Overloading = compile-time; Overriding = runtime!", (8, 18, "SLIDE"), ["overloading", "static-binding", "trap"], "ADVANCED"),
        (8, "it3100-tp-binding-polymorphism", "CONCEPT",
         "Sau lệnh upcast `Person p = new Manager();`, có thể gọi trực tiếp `p.getTeamSize()` (phương thức riêng của `Manager`) không?",
         "**Không — Lỗi biên dịch!** Tại compile-time, trình biên dịch chỉ cho phép gọi các phương thức khai báo trong kiểu tham chiếu `Person`. Phải kiểm tra `instanceof Manager` rồi downcast `((Manager) p).getTeamSize()`.",
         "Slide Bài 8 tr. 10–13.", (8, 10, "SLIDE"), ["upcasting", "downcasting", "compile-error"], "FOUNDATION"),
        (8, "it3100-tp-upcasting-downcasting", "CONFUSABLE",
         "Khi viết chuỗi `if / else if` dùng `instanceof` cho cây `Manager extends Employee extends Person`, thứ tự kiểm tra nào là đúng?",
         "Phải đặt **lớp con cụ thể nhất lên trước**: `if (p instanceof Manager) ... else if (p instanceof Employee) ... else if (p instanceof Person)`. Nếu đặt `Person` trước, mọi `Manager` đều lọt vào nhánh `Person`!",
         "Tương tự quy tắc sắp xếp khối `catch` trong Exception!", (8, 14, "SLIDE"), ["instanceof", "inheritance"], "STANDARD"),
        (8, "it3100-tp-binding-polymorphism", "CONFUSABLE",
         "Bẫy nâng cao: Điều gì xảy ra nếu **constructor lớp cha** gọi một phương thức instance đã bị **lớp con ghi đè**?",
         "Do **Dynamic Dispatch**, phiên bản của **lớp con** sẽ chạy ngay trong lúc lớp cha đang khởi tạo — **TRƯỚC** khi các thuộc tính của lớp con được gán giá trị khởi tạo (nên thuộc tính `int` của lớp con lúc đó có giá trị `0`, tham chiếu là `null`)!",
         "Vì thế trong Java không nên gọi phương thức non-final/overridable bên trong constructor.", (8, 20, "SLIDE"), ["dynamic-binding", "constructor", "trap"], "ADVANCED"),

        # ---- CH09 (12 cards) ----
        (9, "it3100-tp-generics-basics", "CONCEPT",
         "Lợi ích cốt lõi của **Generics** (Java 1.5) so với dùng `Object` trong Collection là gì?",
         "1) **An toàn kiểu lúc biên dịch** (*compile-time type safety*): phát hiện lỗi sai kiểu ngay khi biên dịch thay vì `ClassCastException` lúc chạy;\n2) **Loại bỏ ép kiểu thủ công** khi lấy phần tử ra;\n3) Tái sử dụng mã thuật toán cho nhiều kiểu dữ liệu.",
         "Slide Bài 9 tr. 9–10.", (9, 10, "SLIDE"), ["generics", "type-safety"], "FOUNDATION"),
        (9, "it3100-tp-generics-basics", "TERM",
         "Cú pháp khai báo **phương thức tổng quát** (`generic method`) đặt `<T>` ở đâu? Có thể khai báo `ArrayList<int>` không?",
         "- Đặt `<T>` **ngay trước kiểu trả về** (ví dụ `public static <T> void print(T[] a)`).\n- **KHÔNG** thể dùng kiểu nguyên thủy (`ArrayList<int>` là lỗi biên dịch) → phải dùng Wrapper `ArrayList<Integer>`.",
         "Slide Bài 9 tr. 15–16.", (9, 15, "SLIDE"), ["generic-method", "syntax"], "FOUNDATION"),
        (9, "it3100-tp-generics-basics", "CONFUSABLE",
         "Khi giới hạn kiểu tổng quát bởi một **interface** (vd `Comparable`), dùng `<T implements Comparable<T>>` hay `<T extends Comparable<T>>`?",
         "Luôn dùng từ khóa **`extends`**: **`<T extends Comparable<T>>`** (dù là lớp hay interface!). Nếu kết hợp cả lớp và nhiều interface, tên lớp phải đứng đầu: `<T extends BaseClass & Interface1 & Interface2>`.",
         "Slide Bài 9 tr. 18.", (9, 18, "SLIDE"), ["bounded-type", "generics", "trap"], "STANDARD"),
        (9, "it3100-tp-generics-basics", "CONCEPT",
         "**Type Erasure** trong Java Generics là gì và kéo theo những hạn chế nào?",
         "Khi biên dịch sang Bytecode, Java xóa bỏ tham số kiểu tổng quát (thay `T` bằng `Object` hoặc cận trên). Do đó **cấm**: `new T()`, `new T[10]`, `x instanceof List<String>`, `class MyEx<T> extends Exception`, và overload 2 hàm chỉ khác tham số kiểu (`f(List<String>)` vs `f(List<Integer>)`).",
         "Rất hay xuất hiện ở câu hỏi tìm lỗi biên dịch Generics.", (9, 12, "SLIDE"), ["type-erasure", "generics", "trap"], "ADVANCED"),
        (9, "it3100-tp-collections-framework", "CONFUSABLE",
         "Giao diện **`Map<K, V>`** có kế thừa giao diện **`Collection<E>`** không?",
         "**KHÔNG!** `Map` là một nhánh giao diện gốc độc lập trong Java Collections Framework (lưu cặp khóa–giá trị bằng `put(k, v)` thay vì `add(e)`).",
         "Slide Bài 9 tr. 26, 36.", (9, 26, "SLIDE"), ["map", "collection", "trap"], "FOUNDATION"),
        (9, "it3100-tp-collections-framework", "CONFUSABLE",
         "So sánh 3 giao diện **`List`**, **`Set`** và **`Map`** về thứ tự và cho phép trùng lặp?",
         "- **`List`**: giữ thứ tự chỉ số, **cho phép trùng lặp**.\n- **`Set`**: **KHÔNG cho phép phần tử trùng lặp**.\n- **`Map`**: cặp `Key → Value`, **Key duy nhất** (put trùng key sẽ ghi đè value cũ), Value có thể trùng.",
         "Slide Bài 9 tr. 25, 33–37.", (9, 25, "SLIDE"), ["list", "set", "map"], "FOUNDATION"),
        (9, "it3100-tp-collections-framework", "CONFUSABLE",
         "Phân biệt **`HashSet`**, **`LinkedHashSet`** và **`TreeSet`**?",
         "- `HashSet`: bảng băm, **không đảm bảo thứ tự**, TB $O(1)$, cho phép 1 `null`.\n- `LinkedHashSet`: giữ **thứ tự chèn**.\n- `TreeSet`: cây đỏ-đen, tự **sắp xếp tăng dần**, $O(\\log n)$, **không** cho phép `null`.",
         "Slide Bài 9 tr. 41–42.", (9, 41, "SLIDE"), ["hashset", "linkedhashset", "treeset"], "STANDARD"),
        (9, "it3100-tp-collections-framework", "CONFUSABLE",
         "So sánh **`Comparable<T>`** và **`Comparator<T>`** trong Java?",
         "- `Comparable<T>` (`java.lang`): cài đặt ngay trong lớp dữ liệu với `int compareTo(T other)` → 1 thứ tự tự nhiên duy nhất.\n- `Comparator<T>` (`java.util`): cài đặt ở lớp riêng với `int compare(T o1, T o2)` → tạo được nhiều tiêu chí sắp xếp khác nhau mà không sửa lớp gốc.",
         "Slide Bài 9 tr. 51–55.", (9, 51, "SLIDE"), ["comparable", "comparator"], "STANDARD"),
        (9, "it3100-tp-collections-framework", "CONFUSABLE",
         "Với `List<Integer> list = new ArrayList<>(Arrays.asList(10, 20, 1));`, gọi `list.remove(1);` sẽ xóa phần tử nào?",
         "Xóa phần tử ở **chỉ số `1` (tức là số `20`)**, còn lại `[10, 1]`! Vì `1` là `int` nên khớp chính xác `remove(int index)` thay vì `remove(Object o)`. Muốn xóa giá trị `1` phải gọi `list.remove(Integer.valueOf(1))`.",
         "Bẫy Overloading kinh điển của `ArrayList<Integer>`!", (9, 35, "SLIDE"), ["arraylist", "overloading", "output-trace"], "ADVANCED"),
        (9, "it3100-tp-generics-wildcards", "CONFUSABLE",
         "Cho `class Child extends Parent {}`. Lệnh `ArrayList<Parent> list = new ArrayList<Child>();` có biên dịch được không?",
         "**KHÔNG — Lỗi biên dịch!** Generics trong Java có tính **bất biến (invariant)**: quan hệ kế thừa giữa `Child` và `Parent` KHÔNG kéo theo `ArrayList<Child>` là con của `ArrayList<Parent>`.",
         "Slide Bài 9 tr. 57–58.", (9, 58, "SLIDE"), ["generics", "invariance", "compile-error"], "STANDARD"),
        (9, "it3100-tp-generics-wildcards", "CONFUSABLE",
         "Đoạn mã sau có lỗi gì? (Slide Bài 9 tr. 62)\n```java\nArrayList<?> list = new ArrayList<String>();\nlist.add(\"a1\");\n```",
         "**Lỗi biên dịch ở dòng `list.add(\"a1\")`!** Vì trình biên dịch không biết kiểu phần tử thực sự của `list` là gì nên cấm thêm mọi phần tử vào `List<?>` (kể cả `new Object()`), chỉ duy nhất **`list.add(null)`** là hợp lệ.",
         "Slide Bài 9 tr. 62.", (9, 62, "SLIDE"), ["wildcard", "compile-error", "trap"], "STANDARD"),
        (9, "it3100-tp-generics-wildcards", "CONFUSABLE",
         "Phân biệt **`? extends T`** và **`? super T`** (quy tắc PECS)?",
         "- **`? extends T`** (*Upper Bounded — Producer*): nhận `T` và lớp con của `T`; **đọc** an toàn dưới kiểu `T`, **không thể `add`** (trừ `null`).\n- **`? super T`** (*Lower Bounded — Consumer*): nhận `T` và lớp cha của `T`; **ghi (`add`)** an toàn đối tượng kiểu `T` (và con `T`), đọc ra chỉ là `Object`.",
         "PECS = Producer Extends, Consumer Super (Slide Bài 9 tr. 63).", (9, 63, "SLIDE"), ["wildcard", "extends", "super"], "ADVANCED"),

        # ---- CH10 (10 cards) ----
        (10, "it3100-tp-exception-hierarchy", "CONCEPT",
         "Vẽ cây phân cấp ngoại lệ gốc trong Java và chỉ rõ nhánh nào là **Checked**, nhánh nào là **Unchecked**?",
         "`Object → Throwable → { Error (Unchecked), Exception → { RuntimeException (Unchecked), các Exception khác (Checked) } }`.",
         "Chỉ có `Exception` (trừ nhánh `RuntimeException`) là Checked!", (10, 22, "SLIDE"), ["throwable", "checked", "unchecked"], "FOUNDATION"),
        (10, "it3100-tp-exception-hierarchy", "CONFUSABLE",
         "Phân loại **Checked** vs **Unchecked** cho 6 ngoại lệ sau: `IOException`, `NullPointerException`, `SQLException`, `NumberFormatException`, `OutOfMemoryError`, `ClassCastException`?",
         "- **Checked:** `IOException`, `SQLException`.\n- **Unchecked:** `NullPointerException`, `NumberFormatException` (con của `IllegalArgumentException → RuntimeException`), `ClassCastException`, `OutOfMemoryError` (con của `Error`).",
         "Slide Bài 10 tr. 25–27.", (10, 27, "SLIDE"), ["checked", "unchecked", "exceptions"], "STANDARD"),
        (10, "it3100-tp-try-catch-finally", "CONFUSABLE",
         "Quy tắc thứ tự khi viết **nhiều khối `catch`** cho cùng một khối `try` là gì? Vi phạm sẽ bị lỗi gì?",
         "Ngoại lệ **lớp con (cụ thể hơn) BẮT BUỘC đặt TRƯỚC lớp cha (tổng quát hơn)** (hoặc các lớp ngang hàng). Đặt `catch (Exception e)` trước `catch (IOException e)` gây **lỗi biên dịch** (*exception has already been caught*).",
         "Slide Bài 10 tr. 30–31 & m016 Bài 5 tr. 39.", (10, 31, "SLIDE"), ["catch-order", "compile-error", "trap"], "FOUNDATION"),
        (10, "it3100-tp-try-catch-finally", "CONFUSABLE",
         "Khối `finally` có chạy khi trong `try` có câu lệnh `return` không? Trường hợp nào `finally` KHÔNG chạy?",
         "- **CÓ!** `finally` luôn chạy trước khi phương thức thực sự trả về (và nếu `finally` cũng có `return`, nó sẽ ghi đè giá trị trả về của `try`!).\n- `finally` chỉ KHÔNG chạy khi JVM dừng đột ngột (ví dụ gọi `System.exit(0)`).",
         "Slide Bài 10 tr. 35–38.", (10, 35, "SLIDE"), ["finally", "return", "trap"], "STANDARD"),
        (10, "it3100-tp-try-catch-finally", "CONFUSABLE",
         "Khối `try { ... } finally { ... }` (không có khối `catch` nào) có biên dịch được không?",
         "**CÓ, hoàn toàn hợp lệ!** Một khối `try` phải đi kèm ít nhất 1 khối `catch` **hoặc** 1 khối `finally` (hoặc cả hai).",
         "Chỉ đứng một mình `try { ... }` mới là lỗi biên dịch.", (10, 36, "SLIDE"), ["try-finally", "syntax"], "FOUNDATION"),
        (10, "it3100-tp-throw-throws-custom", "CONFUSABLE",
         "Phân biệt hai từ khóa **`throw`** và **`throws`**?",
         "- **`throw`**: đặt **trong thân phương thức**, theo sau bởi **1 đối tượng ngoại lệ** (`throw new IOException();`) để trực tiếp phát sinh ngoại lệ.\n- **`throws`**: đặt **ở header phương thức**, theo sau bởi **danh sách tên lớp ngoại lệ** (`throws IOException, SQLException`) để ủy nhiệm cho bên gọi xử lý.",
         "Slide Bài 10 tr. 41–48.", (10, 41, "SLIDE"), ["throw", "throws"], "FOUNDATION"),
        (10, "it3100-tp-throw-throws-custom", "CONFUSABLE",
         "Quy tắc ủy nhiệm ngoại lệ (`throws`) khi **ghi đè phương thức (Overriding)**?",
         "Phương thức ghi đè ở lớp con **chỉ được `throws` các Checked Exception giống hoặc là lớp con** của ngoại lệ mà phương thức lớp cha khai báo (hoặc không `throws` gì cả). Không được `throws` Checked Exception mới/rộng hơn! (Với Unchecked `RuntimeException` thì tự do).",
         "Slide Bài 10 tr. 51–52.", (10, 51, "SLIDE"), ["overriding", "throws", "trap"], "STANDARD"),
        (10, "it3100-tp-throw-throws-custom", "CONCEPT",
         "Để tạo một **Checked Exception tự định nghĩa (Custom Exception)**, ta cần kế thừa lớp nào?",
         "Kế thừa **`java.lang.Exception`** (ví dụ `class InvalidAgeException extends Exception`) và cung cấp constructor gọi `super(message)`. (Slide Bài 10 tr. 26 khuyên không nên kế thừa `RuntimeException` cho ngoại lệ nghiệp vụ cần bắt buộc xử lý).",
         "Slide Bài 10 tr. 26, 55.", (10, 55, "SLIDE"), ["custom-exception"], "FOUNDATION"),
        (10, "it3100-tp-try-catch-finally", "CONFUSABLE",
         "Dự đoán output:\n```java\ntry { int a = 1 / 0; System.out.print(\"A\"); }\ncatch (ArithmeticException e) { System.out.print(\"B\"); }\nfinally { System.out.print(\"C\"); }\nSystem.out.print(\"D\");\n```",
         "**`BCD`**. `1 / 0` ném `ArithmeticException` nên bỏ qua `\"A\"`, nhảy vào `catch` in `\"B\"`, chạy `finally` in `\"C\"`, sau đó chương trình tiếp tục bình thường in `\"D\"`.",
         "Nếu ngoại lệ KHÔNG bị bắt, `finally` vẫn in `\"C\"` nhưng `\"D\"` không chạy!", (10, 21, "SLIDE"), ["exception", "output-trace"], "FOUNDATION"),
        (10, "it3100-tp-exception-hierarchy", "TERM",
         "Hai phương thức quan trọng của lớp `Throwable` dùng để lấy thông báo và in vết lỗi là gì?",
         "`String getMessage()` (trả về chuỗi thông tin chi tiết về ngoại lệ) và `void printStackTrace()` (in tên lớp ngoại lệ, thông điệp và chuỗi lời gọi dẫn tới lỗi).",
         "Slide Bài 10 tr. 23.", (10, 23, "SLIDE"), ["throwable", "methods"], "FOUNDATION"),

        # ---- CH11 (8 cards) ----
        (11, "it3100-tp-javafx-architecture", "CONCEPT",
         "3 thành phần kiến trúc cốt lõi của một ứng dụng **JavaFX** là gì?",
         "1) **`Stage`**: cửa sổ ứng dụng cấp cao nhất (`Window`);\n2) **`Scene`**: khung chứa nội dung hiển thị trong Stage;\n3) **`Scene Graph` (gồm các `Node`)**: cấu trúc cây gồm Root Node, Branch/Parent Nodes (`Pane`, `Group`) và Leaf Nodes (`Button`, `Text`, `Circle`).",
         "Slide Bài 11 tr. 26–32.", (11, 26, "SLIDE"), ["javafx", "stage", "scene"], "FOUNDATION"),
        (11, "it3100-tp-javafx-architecture", "CONCEPT",
         "Vòng đời ứng dụng JavaFX (`javafx.application.Application`) gồm 3 phương thức nào? Phương thức nào **bắt buộc phải ghi đè**?",
         "Thứ tự gọi: `launch(args)` → `init()` → **`start(Stage primaryStage)`** → `stop()`. Chỉ duy nhất **`start(Stage)`** là phương thức `abstract` bắt buộc lớp con phải override (bên trong dựng Scene Graph, tạo `Scene`, gọi `primaryStage.setScene(scene)` và `primaryStage.show()`).",
         "Slide Bài 11 tr. 34–36.", (11, 35, "SLIDE"), ["javafx", "lifecycle"], "FOUNDATION"),
        (11, "it3100-tp-javafx-layouts-controls", "CONFUSABLE",
         "Phân biệt các JavaFX Layout Panes: **`HBox`**, **`VBox`**, **`FlowPane`**, **`GridPane`**, **`BorderPane`** và **`Group`**?",
         "- `HBox`/`VBox`: xếp 1 hàng ngang / 1 cột dọc;\n- `FlowPane`: xếp liên tiếp tự xuống dòng;\n- `GridPane`: lưới cột–hàng (`add(node, col, row)`);\n- `BorderPane`: 5 vùng (`Top`, `Bottom`, `Left`, `Right`, `Center`);\n- `Group`: không tự sắp xếp (mọi con ở `(0, 0)` nếu không đặt tọa độ).",
         "Slide Bài 11 tr. 61–69.", (11, 66, "SLIDE"), ["javafx", "layout-panes"], "FOUNDATION"),
        (11, "it3100-tp-javafx-events-fxml", "CONCEPT",
         "Liệt kê đúng thứ tự **4 bước xử lý sự kiện** trong JavaFX?",
         "1) **Target Selection** (xác định node đích);\n2) **Route Construction** (tạo Event Dispatch Chain từ Stage → Target);\n3) **Event Capturing** (truyền từ trên xuống — gọi **Event Filters**);\n4) **Event Bubbling** (truyền từ dưới lên — gọi **Event Handlers**).",
         "Slide Bài 11 tr. 75–79.", (11, 75, "SLIDE"), ["javafx", "events"], "STANDARD"),
        (11, "it3100-tp-javafx-events-fxml", "CONFUSABLE",
         "So sánh **Event Filter** và **Event Handler** trong JavaFX về pha chạy, chiều truyền và tác dụng của `event.consume()`?",
         "- **Event Filter** (`addEventFilter`): chạy ở pha **Capturing** (Root → Target — từ trên xuống).\n- **Event Handler** (`addEventHandler`): chạy ở pha **Bubbling** (Target → Root — từ dưới lên).\nCả hai đều thực thi `javafx.event.EventHandler<T>`. Nếu bất kỳ bộ nào gọi **`event.consume()`**, chuỗi sự kiện **dừng ngay lập tức**!",
         "Filter đi xuống, Handler đi lên (Slide Bài 11 tr. 78–89).", (11, 78, "SLIDE"), ["event-filter", "event-handler", "consume"], "STANDARD"),
        (11, "it3100-tp-javafx-events-fxml", "TERM",
         "Phân biệt **Foreground Events** và **Background Events** trong JavaFX?",
         "- **Foreground Events**: cần tương tác trực tiếp của người dùng (click chuột, gõ phím, cuộn trang).\n- **Background Events**: không cần tương tác trực tiếp của người dùng (tác vụ hoàn thành, hết giờ, sự kiện hệ điều hành).",
         "Slide Bài 11 tr. 71.", (11, 71, "SLIDE"), ["javafx", "events"], "FOUNDATION"),
        (11, "it3100-tp-javafx-events-fxml", "CONCEPT",
         "Trong kiến trúc **FXML + SceneBuilder**, thuộc tính nào kết nối tệp `.fxml` với lớp Java Controller, và chú thích nào liên kết thành phần FXML với biến/hàm Controller?",
         "Thuộc tính **`fx:controller=\"ten.goi.TenController\"`** (phải ghi đầy đủ tên gói) đặt ở thẻ gốc `.fxml`; chú thích **`@FXML`** đặt trên biến (`fx:id`) và phương thức xử lý sự kiện (`onAction=\"#tenHam\"`) trong lớp Controller.",
         "Slide Bài 11 tr. 94–99.", (11, 98, "SLIDE"), ["fxml", "controller", "scenebuilder"], "STANDARD"),
        (11, "it3100-tp-javafx-architecture", "CONFUSABLE",
         "Một đối tượng `Stage` có thể hiển thị đồng thời nhiều `Scene` không? Một đối tượng `Button` có thể thêm vào cả 2 `VBox` cùng lúc không?",
         "- **Không**: tại 1 thời điểm một `Stage` chỉ hiển thị **1 `Scene`** (nhưng có thể đổi Scene qua `setScene()`).\n- **Không**: mỗi `Node` chỉ được xuất hiện **duy nhất 1 lần** trong Scene Graph (thêm trùng ném `IllegalArgumentException`).",
         "Cấu trúc cây (Tree) không cho phép 1 nút có 2 cha!", (11, 30, "SLIDE"), ["javafx", "scene-graph", "trap"], "STANDARD"),

        # ---- CH12 (10 cards) ----
        (12, "it3100-tp-ooad-class-diagram", "CONFUSABLE",
         "Phân biệt hai giai đoạn **OOA** và **OOD** trong quy trình OOAD, và nêu 3 thành phần của thẻ **CRC**?",
         "- **OOA** (Phân tích): xác định yêu cầu & mô hình hóa khái niệm miền bài toán (*What*).\n- **OOD** (Thiết kế): cụ thể hóa kiến trúc, lớp, thuộc tính, phương thức và quan hệ sẵn sàng lập trình (*How*).\n- **CRC Card**: **Class** (Lớp) – **Responsibility** (Trách nhiệm) – **Collaborator** (Cộng tác).",
         "Slide Bài 12 tr. 8–15.", (12, 8, "SLIDE"), ["ooad", "ooa", "ood", "crc"], "FOUNDATION"),
        (12, "it3100-tp-ooad-class-diagram", "DIAGRAM",
         "Giải mã 4 ký hiệu phạm vi truy cập (`+`, `-`, `#`, `~`), chữ **gạch chân** và chữ **in nghiêng** trong Biểu đồ lớp UML?",
         "`+` = `public`; `-` = `private`; `#` = `protected`; `~` = `default` (package). **Gạch chân** thành viên = `static` (*classifier scope*); **in nghiêng** tên lớp/phương thức = `abstract`.",
         "Slide Bài 12 tr. 24–27, 61.", (12, 25, "SLIDE"), ["uml", "visibility", "static"], "FOUNDATION"),
        (12, "it3100-tp-uml-class-relationships", "DIAGRAM",
         "Phân biệt **Aggregation** và **Composition** về ký hiệu UML, vòng đời đối tượng và cách cài đặt trong Java?",
         "- **Aggregation** (`◇──` **hình thoi rỗng**): `has-a` yếu, **vòng đời độc lập** (Part tạo bên ngoài, truyền vào qua constructor/setter). VD: `Department ◇── Professor`.\n- **Composition** (`◆──` **hình thoi đặc**): sở hữu mạnh, **đồng nhất vòng đời** (Whole tự `new` và hủy Part). VD: `University ◆── Department`.",
         "Slide Bài 12 tr. 46–55.", (12, 50, "SLIDE"), ["uml", "aggregation", "composition"], "FOUNDATION"),
        (12, "it3100-tp-uml-class-relationships", "DIAGRAM",
         "Phân biệt **Association** và **Dependency** trong Biểu đồ lớp UML và trong mã nguồn Java?",
         "- **Association** (đường **nét liền**): kết nối lâu dài — lớp này giữ **thuộc tính (field)** tham chiếu tới lớp kia.\n- **Dependency** (mũi tên **nét đứt** `- - ->`): sử dụng tạm thời — chỉ xuất hiện qua **tham số phương thức** hoặc **biến cục bộ**.",
         "Slide Bài 12 tr. 56–59.", (12, 57, "SLIDE"), ["uml", "association", "dependency"], "STANDARD"),
        (12, "it3100-tp-uml-class-relationships", "DIAGRAM",
         "Phân biệt ký hiệu UML của **Generalization (`extends`)** và **Realization (`implements`)**?",
         "- **Generalization** (kế thừa lớp): đường **nét liền** + **tam giác rỗng** hướng về lớp cha (`──▷`).\n- **Realization** (thực thi interface): đường **nét đứt** + **tam giác rỗng** hướng về `<<interface>>` (`- -▷`).",
         "Cả hai đều có đầu tam giác rỗng; chỉ khác nét liền vs nét đứt!", (12, 60, "SLIDE"), ["uml", "generalization", "realization"], "FOUNDATION"),
        (12, "it3100-tp-uml-class-relationships", "DIAGRAM",
         "Đọc đúng ý nghĩa của liên kết UML: `Professor [0..1] ─── [0..*] CourseOffering`?",
         "Đọc bội số ở **đầu đối diện**:\n- 1 `Professor` có thể dạy **`0..*`** (0 hoặc nhiều) `CourseOffering`.\n- 1 `CourseOffering` được dạy bởi **`0..1`** (0 hoặc tối đa 1) `Professor`.",
         "Slide Bài 12 tr. 39.", (12, 39, "SLIDE"), ["uml", "multiplicity"], "FOUNDATION"),
        (12, "it3100-tp-uml-class-relationships", "TERM",
         "Giải thích các ký hiệu **Multiplicity** chuẩn trong UML: `1`, `0..1`, `0..*` (hoặc `*`), `1..*`, `2..4`?",
         "- `1`: đúng 1;\n- `0..1`: tùy chọn (0 hoặc 1);\n- `0..*` / `*`: 0 hoặc nhiều;\n- `1..*`: ít nhất 1;\n- `2..4`: từ 2 đến 4 thể hiện.",
         "Slide Bài 12 tr. 40.", (12, 40, "SLIDE"), ["uml", "multiplicity"], "FOUNDATION"),
        (12, "it3100-tp-ooad-class-diagram", "CONFUSABLE",
         "Biểu đồ lớp (Class Diagram) có thể hiện **trình tự thời gian trao đổi thông điệp** giữa các đối tượng không?",
         "**KHÔNG!** Biểu đồ lớp mô tả **khung nhìn cấu trúc tĩnh** của hệ thống (lớp, thành viên, quan hệ). Trình tự thời gian trao đổi thông điệp thuộc về **Biểu đồ tuần tự (Sequence Diagram)**.",
         "Slide Bài 12 tr. 28–29.", (12, 28, "SLIDE"), ["uml", "class-diagram"], "FOUNDATION"),
        (12, "it3100-tp-java-traps-synthesis", "CONFUSABLE",
         "Với `Parent ref = new Child();`, 3 loại truy cập nào dùng **kiểu khai báo `Parent`** (Static) và loại nào dùng **kiểu thực tế `Child`** (Dynamic)?",
         "- Dùng **`Parent`** (Compile-time): (1) Thuộc tính (`ref.field` — Field Hiding); (2) Phương thức `static` (`ref.staticM()`); (3) Chọn phiên bản Overloading (`f(ref)`).\n- Dùng **`Child`** (Runtime): Phương thức instance bị ghi đè (`ref.overriddenM()`).",
         "Quy tắc vàng giải quyết 80% câu output OOP!", (8, 18, "SLIDE"), ["java-traps", "binding", "polymorphism"], "STANDARD"),
        (12, "it3100-tp-java-traps-synthesis", "CONFUSABLE",
         "Tóm tắt **6 chốt chặn kiểm tra Lỗi biên dịch** nhanh nhất cho câu hỏi phân tích mã Java IT3100?",
         "1) Ép kiểu (`short+short`, `float` thiếu `f`);\n2) Access & `final`/`abstract` (thiếu `public` khi implements, `abstract private/static/final`);\n3) Constructor (`super(args)` bị thiếu, `this()`+`super()` cùng lúc);\n4) `static` gọi non-static/`this`;\n5) `catch` cha trước con / thiếu xử lý Checked Exception;\n6) Generics (`List<Parent>=new ArrayList<Child>()`, `List<?>.add()`).",
         "Chạy checklist 6 bước này trước khi tính output!", (16, 36, "SUMMARY"), ["java-traps", "compile-error"], "STANDARD"),
    ]

    seq_by_ch: dict[int, int] = {}
    cards: list[dict[str, Any]] = []
    for ch_num, topic_id, kind, front, back, hint, (m_num, page, ev), tags, diff in raw_cards:
        seq = seq_by_ch.get(ch_num, 0) + 1
        seq_by_ch[ch_num] = seq
        cards.append(
            {
                "id": f"it3100-fc-{ch_num:02d}-{seq:03d}",
                "subjectId": SUBJECT_ID,
                "chapterId": f"it3100-ch-{ch_num:02d}",
                "topicId": topic_id,
                "kind": kind,
                "front": front,
                "back": back,
                "hint": hint,
                "sourceRef": {
                    "materialId": f"it3100-mat-{m_num:03d}",
                    "pdfPage": page,
                    "evidenceType": ev,
                },
                "tags": tags,
                "difficulty": diff,
            }
        )
    return cards


# ============================================================================
# 4. CHEAT SHEETS (3 Focused, Print-Ready Sheets)
# ============================================================================


def cs_entry(
    eid: str,
    kind: str,
    title: str,
    body: str,
    ref: dict[str, Any],
    tags: list[str],
    high_yield: bool = False,
    table_data: dict[str, Any] | None = None,
    code_block: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": eid,
        "kind": kind,
        "title": title,
        "body": body,
        "sourceRef": ref,
        "tags": tags,
    }
    if high_yield:
        out["highYield"] = True
    if table_data:
        out["tableData"] = table_data
    if code_block:
        out["codeBlock"] = code_block
    return out


def build_cheatsheets() -> list[dict[str, Any]]:
    # Sheet 1: Master 12-Chapter Reference
    master_groups = [
        {
            "id": "it3100-csg-ch01",
            "topicId": "it3100-tp-oop-fundamentals",
            "title": "CH1. Tổng quan OOP & Nền tảng Java",
            "order": 1,
            "entries": [
                cs_entry(
                    "it3100-cse-m-01",
                    "DEFINITION",
                    "4 nguyên lý OOP & Công thức tư duy",
                    "- **Trừu tượng hóa** (*What* — giữ đặc trưng chính), **Đóng gói** (*How* — che giấu cài đặt), **Kế thừa** (*is-a* — tái sử dụng lớp), **Đa hình** (*one name, many forms*).\n- Hướng cấu trúc: `Data + Algorithms = Program` vs OOP: `Objects + Messages = Program`.",
                    sref(1, 22, "Bài 1: 4 nguyên lý OOP"),
                    ["ch1", "oop"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-02",
                    "TERM",
                    "JDK / JRE / JVM & Luồng biên dịch Bytecode",
                    "- `JVM ⊂ JRE ⊂ JDK`: `.java` → `javac` → **Bytecode `.class`** (độc lập OS) → **JVM** (phụ thuộc OS) thông dịch/JIT.\n- Tệp `.java` có tối đa **1 lớp `public`** trùng tên tệp; chạy bằng `java TenLop` (không ghi `.class`).",
                    sref(1, 35, "Bài 1: Mô hình dịch Java"),
                    ["ch1", "jvm", "bytecode"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch02",
            "topicId": "it3100-tp-java-syntax-types",
            "title": "CH2. Cú pháp Java cơ bản, Mảng & Giới thiệu UML",
            "order": 2,
            "entries": [
                cs_entry(
                    "it3100-cse-m-03",
                    "DEFINITION",
                    "8 kiểu nguyên thủy, Literal & Numeric Promotion",
                    "- `byte`(8), `short`(16), `int`(32), `long`(64, `L`), `float`(32, `f`), `double`(64), `char`(16, không dấu `0..65535`), `boolean` (`true`/`false`).\n- `byte`/`short`/`char` tính toán tự nâng lên `int` (`short c = a+b;` lỗi; `a += b;` hợp lệ). Hằng `032` = hệ 8 ($26_{10}$); `10/3 = 3`.",
                    sref(2, 23, "Bài 2: Primitive & Casting"),
                    ["ch2", "primitive", "casting"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-04",
                    "TIP",
                    "Điều khiển, Mảng & Nhóm biểu đồ UML",
                    "- `switch` cấm `long`/`float`/`double`/`boolean`; thiếu `break` gây **fall-through**.\n- Kích thước: `arr.length` (mảng), `str.length()` (String), `list.size()` (Collection); mảng 2D có thể lởm chởm (`new int[3][]`).\n- **UML Cấu trúc (tĩnh):** Class, Object, Package, Component, Deployment. **Hành vi (động):** Use Case, Activity, State, Sequence, Communication.",
                    sref(2, 71, "Bài 2: Mảng & UML"),
                    ["ch2", "array", "uml"],
                ),
            ],
        },
        {
            "id": "it3100-csg-ch03",
            "topicId": "it3100-tp-encapsulation-access",
            "title": "CH3. Trừu tượng hóa, Đóng gói & Access Modifiers",
            "order": 3,
            "entries": [
                cs_entry(
                    "it3100-cse-m-05",
                    "DEFINITION",
                    "Chữ ký phương thức, Package & Getter/Setter",
                    "- **Chữ ký phương thức** = `tên + danh sách kiểu tham số` (KHÔNG gồm kiểu trả về).\n- Thứ tự file: `package` → `import` → `class`; `java.lang` tự động import.\n- Đóng gói: thuộc tính `private` + `getter` (không đổi trạng thái) + `setter` (kiểm tra tính hợp lệ).",
                    sref(3, 24, "Bài 3: Signature & Encapsulation"),
                    ["ch3", "encapsulation", "signature"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-06",
                    "PITFALL",
                    "Phạm vi 4 Access Modifiers & Top-level Class",
                    "- `private` < `default` (cùng gói) < `protected` (cùng gói + lớp con khác gói) < `public`.\n- Lớp ngoài cùng chỉ được `public` hoặc `default` (cấm `private`/`protected`).",
                    sref(3, 28, "Bài 3: Access Modifiers"),
                    ["ch3", "access-modifiers"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch04",
            "topicId": "it3100-tp-constructors-this",
            "title": "CH4. Constructor, Bộ nhớ Stack/Heap & So sánh",
            "order": 4,
            "entries": [
                cs_entry(
                    "it3100-cse-m-07",
                    "DEFINITION",
                    "Quy tắc Constructor, Mảng đối tượng & this",
                    "- Trùng tên lớp, **không kiểu trả về** (thêm `void` thành method thường!), cấm `abstract/static/final`, không kế thừa.\n- Tự viết constructor bất kỳ → **mất default constructor tự sinh**.\n- `new Student[5]` tạo **0 đối tượng `Student`** (5 tham chiếu `null`). Cấm `this` trong `static`.",
                    sref(4, 14, "Bài 4: Constructor & Object Array"),
                    ["ch4", "constructor", "this"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-08",
                    "PITFALL",
                    "Stack/Heap, == vs equals() & Garbage Collector",
                    "- Stack lưu biến cục bộ nguyên thủy & địa chỉ; Heap lưu đối tượng `new`.\n- `==` so sánh địa chỉ tham chiếu; `equals()` mặc định trong `Object` cũng là `==` nếu lớp chưa ghi đè! `Integer` autoboxing cache `[-128, 127]`.\n- GC thu hồi đối tượng không còn tham chiếu; `System.gc()` chỉ gợi ý.",
                    sref(4, 36, "Bài 4: Stack/Heap & == vs equals"),
                    ["ch4", "equals", "gc"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch05",
            "topicId": "it3100-tp-java-utility-classes",
            "title": "CH5. Overloading, static/final, Pass-by-value & String",
            "order": 5,
            "entries": [
                cs_entry(
                    "it3100-cse-m-09",
                    "DEFINITION",
                    "Overloading, static, final & Pass-by-Value",
                    "- Overloading ưu tiên: **Exact → Widening → Boxing → Varargs** (`Type...` tối đa 1 và ở cuối).\n- `static` dùng chung cả lớp; `static` method không gọi trực tiếp non-static/`this`.\n- Java **LUÔN pass-by-value**: sửa thuộc tính đối tượng giữ nguyên, nhưng `swap(a, b)` không đổi biến gốc!",
                    sref(5, 32, "Bài 5: Overloading, static, Pass-by-value"),
                    ["ch5", "overloading", "static", "pass-by-value"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-10",
                    "PITFALL",
                    "String Pool, Bất biến & StringBuffer/StringBuilder",
                    "- Literal dùng chung **String Pool** (`\"Hi\" == \"Hi\"` → `true`); `new String(\"Hi\")` hoặc nối biến lúc chạy tạo đối tượng Heap mới (`==` → `false`).\n- `String` bất biến (`s.concat(\"x\")` quên gán lại bị mất!). `StringBuilder`/`StringBuffer` khả biến nhưng **không override `equals()`**!",
                    sref(5, 64, "Bài 5: String vs StringBuffer"),
                    ["ch5", "string", "string-pool"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch06",
            "topicId": "it3100-tp-constructor-chaining-super",
            "title": "CH6. Kết tập, Kế thừa & Constructor Chaining",
            "order": 6,
            "entries": [
                cs_entry(
                    "it3100-cse-m-11",
                    "DEFINITION",
                    "Kết tập (has-a) vs Kế thừa (is-a) & Lớp Object",
                    "- Kết tập tái sử dụng qua **đối tượng** (UML hình thoi); Kế thừa tái sử dụng qua **lớp `extends`** (UML tam giác rỗng).\n- Mọi lớp mặc định kế thừa `java.lang.Object`. Lớp con **không kế thừa `private` và constructor**.",
                    sref(6, 26, "Bài 6: Kết tập & Kế thừa"),
                    ["ch6", "aggregation", "inheritance"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-12",
                    "ALGORITHM",
                    "Thứ tự khởi tạo & Quy tắc super() / this()",
                    "- Khởi tạo: **Object → Cha → Con** (hủy ngược lại).\n- Dòng đầu constructor lớp con ngầm gọi `super()`. Nếu lớp cha **chỉ có constructor có tham số**, lớp con **bắt buộc** gọi `super(args)` ở dòng đầu.\n- **Cấm** dùng đồng thời cả `this(...)` và `super(...)` trong cùng 1 constructor!",
                    sref(6, 43, "Bài 6: Constructor Chaining"),
                    ["ch6", "super", "constructor-chaining"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch07",
            "topicId": "it3100-tp-overriding-final",
            "title": "CH7. Ghi đè, Abstract Class, Interface & final",
            "order": 7,
            "entries": [
                cs_entry(
                    "it3100-cse-m-13",
                    "DEFINITION",
                    "Quy tắc Overriding & 3 công dụng của final",
                    "- Overriding: cùng tên & tham số, kiểu trả về giống/con (*covariant*), access **không chặt hơn**, `throws` checked **không rộng hơn**.\n- Cấm override: `static`, `private`, `final`. `final` khóa biến (1 lần gán), khóa method (cấm override), khóa class (cấm `extends`).",
                    sref(7, 14, "Bài 7: Overriding & final"),
                    ["ch7", "overriding", "final"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-14",
                    "PITFALL",
                    "Abstract Class vs Interface & Java 8 default/static",
                    "- Cấm `abstract private`, `abstract static`, `abstract final`. Abstract class có constructor, có thể có 0 method abstract.\n- Interface: field ngầm định `public static final`, method trừu tượng ngầm định `public abstract` → lớp `implements` quên `public` sẽ **lỗi biên dịch**!\n- Java 8: `default` (trùng ở 2 interface buộc `@Override` + `I.super.m()`) và `static` (gọi qua `I.m()`).",
                    sref(7, 29, "Bài 7: Abstract & Interface"),
                    ["ch7", "abstract", "interface", "java8"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch08",
            "topicId": "it3100-tp-binding-polymorphism",
            "title": "CH8. Đa hình, Chuyển kiểu & Liên kết Tĩnh/Động",
            "order": 8,
            "entries": [
                cs_entry(
                    "it3100-cse-m-15",
                    "ALGORITHM",
                    "Quy tắc vàng dự đoán với Parent ref = new Child()",
                    "- `ref.overridden()` → **`Child`** (Dynamic Binding — runtime).\n- `ref.staticMethod()`, `ref.field` (Field Hiding), `overload(ref)` → **`Parent`** (Static Binding — compile-time)!\n- `ref.childOnly()` → **Lỗi biên dịch** (cần kiểm tra `instanceof` rồi downcast `(Child) ref`).",
                    sref(8, 18, "Bài 8: Static vs Dynamic Binding"),
                    ["ch8", "polymorphism", "binding"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-16",
                    "PITFALL",
                    "Upcasting, Downcasting & instanceof",
                    "- Upcasting tự động, an toàn. Downcasting sai kiểu thực tế (`(Sub) new Super()`) biên dịch được nhưng ném **`ClassCastException` lúc chạy**.\n- `null instanceof AnyClass` luôn trả **`false`** (không ném NPE). Xếp nhánh `instanceof` từ lớp con lên lớp cha.",
                    sref(8, 12, "Bài 8: Downcasting & instanceof"),
                    ["ch8", "downcasting", "instanceof"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch09",
            "topicId": "it3100-tp-generics-wildcards",
            "title": "CH9. Generics, Collections Framework & Wildcards",
            "order": 9,
            "entries": [
                cs_entry(
                    "it3100-cse-m-17",
                    "DEFINITION",
                    "Generics, Bounded Type, Type Erasure & Wildcards",
                    "- Cấm kiểu nguyên thủy (`List<int>` lỗi); giới hạn kiểu luôn dùng `extends` (`<T extends Base & I1>`).\n- **Bất biến:** `ArrayList<Parent> = new ArrayList<Child>()` → **lỗi biên dịch**.\n- **Wildcard (PECS):** `List<?>` & `List<? extends T>` chỉ đọc (cấm `add` trừ `null`); `List<? super T>` ghi được `T`. Erasure cấm `new T()`, `instanceof List<String>`.",
                    sref(9, 57, "Bài 9: Generics & Wildcards"),
                    ["ch9", "generics", "wildcard"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-18",
                    "TIP",
                    "Collections Framework, Iterator & Comparable/Comparator",
                    "- `Map` **KHÔNG** kế thừa `Collection` (dùng `put`, khóa duy nhất).\n- `List` có chỉ số & cho trùng (`ArrayList`, `LinkedList`); `Set` không trùng (`HashSet`, `LinkedHashSet`, `TreeSet`).\n- Xóa khi duyệt dùng `Iterator.remove()`. `Comparable.compareTo(o)` (nội tại) vs `Comparator.compare(a, b)` (bên ngoài).",
                    sref(9, 25, "Bài 9: Collections & Comparator"),
                    ["ch9", "collections", "comparator"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch10",
            "topicId": "it3100-tp-try-catch-finally",
            "title": "CH10. Ngoại lệ & Xử lý ngoại lệ",
            "order": 10,
            "entries": [
                cs_entry(
                    "it3100-cse-m-19",
                    "DEFINITION",
                    "Cây Throwable: Checked vs Unchecked Exception",
                    "- `Object → Throwable → { Error (Unchecked), Exception → { RuntimeException (Unchecked), Checked Exceptions } }`.\n- **Checked** (bắt buộc `try-catch`/`throws`): `IOException`, `SQLException`, `ClassNotFoundException`.\n- **Unchecked**: `NullPointerException`, `ArithmeticException`, `ClassCastException`, `NumberFormatException`, `ArrayIndexOutOfBoundsException`, `Error`.",
                    sref(10, 22, "Bài 10: Cây Throwable"),
                    ["ch10", "exception", "checked"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-20",
                    "PITFALL",
                    "catch order, finally, throw/throws & Override",
                    "- Nhiều `catch`: **lớp con PHẢI đứng trước lớp cha** (ngược lại = lỗi biên dịch).\n- `finally` luôn chạy (kể cả có `return` trong `try`, trừ `System.exit(0)`). `try-finally` không cần `catch` vẫn hợp lệ.\n- Override không được `throws` Checked Exception rộng hơn lớp cha.",
                    sref(10, 30, "Bài 10: catch, finally, throws"),
                    ["ch10", "catch-order", "finally", "throws"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch11",
            "topicId": "it3100-tp-javafx-events-fxml",
            "title": "CH11. Giao diện GUI với JavaFX",
            "order": 11,
            "entries": [
                cs_entry(
                    "it3100-cse-m-21",
                    "DEFINITION",
                    "Kiến trúc JavaFX, Vòng đời & Layout Panes",
                    "- `Stage` (cửa sổ) → `Scene` (1 Root Node) → `Scene Graph` (`Root`, `Branch`, `Leaf`).\n- Vòng đời: `launch()` → `init()` → **`start(Stage)`** (duy nhất `abstract` bắt buộc override + `show()`) → `stop()`.\n- Layouts: `HBox`, `VBox`, `FlowPane`, `GridPane(col, row)`, `BorderPane` (5 vùng), `Group` (tọa độ `(0,0)`).",
                    sref(11, 26, "Bài 11: Stage, Scene & Layouts"),
                    ["ch11", "javafx", "lifecycle"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-22",
                    "ALGORITHM",
                    "4 bước xử lý sự kiện JavaFX & FXML/Controller",
                    "- 1) Target Selection → 2) Route Construction → 3) **Event Capturing** (Root → Target: gọi **Event Filter** `addEventFilter`) → 4) **Event Bubbling** (Target → Root: gọi **Event Handler** `addEventHandler`).\n- `event.consume()` dừng truyền ngay lập tức! FXML nối Controller qua `fx:controller=\"pkg.MyController\"` và `@FXML`.",
                    sref(11, 75, "Bài 11: Events & FXML"),
                    ["ch11", "event-filter", "fxml"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-ch12",
            "topicId": "it3100-tp-uml-class-relationships",
            "title": "CH12. OOAD & Biểu đồ lớp UML",
            "order": 12,
            "entries": [
                cs_entry(
                    "it3100-cse-m-23",
                    "DEFINITION",
                    "OOA vs OOD, CRC Card & Ký hiệu lớp UML",
                    "- **OOA** (*What* — phân tích yêu cầu) → **OOD** (*How* — thiết kế lớp). **CRC**: Class – Responsibility – Collaborator.\n- Visibility: `+` `public`, `-` `private`, `#` `protected`, `~` `default`. **Gạch chân** = `static`; **in nghiêng** = `abstract`.",
                    sref(12, 25, "Bài 12: OOAD & Visibility"),
                    ["ch12", "ooad", "uml"],
                    True,
                ),
                cs_entry(
                    "it3100-cse-m-24",
                    "TIP",
                    "6 Quan hệ Biểu đồ lớp & Multiplicity",
                    "- `Dependency` (`- - ->` tham số/cục bộ) < `Association` (`───` field) < `Aggregation` (`◇──` thoi rỗng, sống độc lập) < `Composition` (`◆──` thoi đặc, sống-chết cùng Whole).\n- `Generalization` (`──▷` `extends`) vs `Realization` (`- -▷` `implements`). Đọc Multiplicity (`1`, `0..1`, `0..*`, `1..*`) ở **đầu đối diện**!",
                    sref(12, 45, "Bài 12: Class Relationships"),
                    ["ch12", "uml", "composition", "aggregation"],
                    True,
                ),
            ],
        },
    ]

    # Sheet 2: High-Yield Comparison Tables & Matrices
    matrix_groups = [
        {
            "id": "it3100-csg-mat-01",
            "topicId": "it3100-tp-encapsulation-access",
            "title": "1. Ma trận Access Modifiers & So sánh this / super",
            "order": 1,
            "entries": [
                cs_entry(
                    "it3100-cse-mat-01",
                    "COMPARISON",
                    "Ma trận 4 Chỉ định truy cập trong Java",
                    "Ghi nhớ: **`protected` rộng hơn `default`** vì cho phép thêm lớp con ở khác gói!",
                    sref(6, 33, "Bài 3 & Bài 6: Ma trận truy cập"),
                    ["access-modifiers", "matrix"],
                    True,
                    table_data={
                        "headers": ["Modifier (UML)", "Cùng lớp", "Cùng gói", "Lớp con khác gói", "Khác gói thường"],
                        "rows": [
                            ["`public` (`+`)", "Có", "Có", "Có", "Có"],
                            ["`protected` (`#`)", "Có", "Có", "Có", "Không"],
                            ["`default` (`~`)", "Có", "Có", "Không", "Không"],
                            ["`private` (`-`)", "Có", "Không", "Không", "Không"],
                        ],
                    },
                ),
                cs_entry(
                    "it3100-cse-mat-02",
                    "COMPARISON",
                    "So sánh this / this() và super / super()",
                    "Cả `this(...)` và `super(...)` đều phải là dòng đầu tiên trong constructor và KHÔNG dùng cùng lúc.",
                    sref(16, 8, "m016: So sánh this() và super()", "SUMMARY"),
                    ["this", "super", "constructor"],
                    True,
                    table_data={
                        "headers": ["Biểu thức", "Đối tượng đích", "Nơi dùng hợp lệ"],
                        "rows": [
                            ["`this.x` / `this.m()`", "Thành viên lớp hiện tại", "Constructor & phương thức non-static"],
                            ["`super.x` / `super.m()`", "Thành viên lớp cha trực tiếp", "Constructor & phương thức non-static lớp con"],
                            ["`this(args)`", "Constructor khác cùng lớp", "Dòng đầu tiên của constructor"],
                            ["`super(args)`", "Constructor lớp cha trực tiếp", "Dòng đầu tiên của constructor lớp con"],
                        ],
                    },
                ),
            ],
        },
        {
            "id": "it3100-csg-mat-02",
            "topicId": "it3100-tp-overriding-final",
            "title": "2. Overloading vs Overriding & Abstract Class vs Interface",
            "order": 2,
            "entries": [
                cs_entry(
                    "it3100-cse-mat-03",
                    "COMPARISON",
                    "Chồng phương thức (Overloading) vs Ghi đè (Overriding)",
                    "Overloading quyết định lúc **biên dịch**; Overriding quyết định lúc **chạy**.",
                    sref(16, 10, "m016: Overloading vs Overriding", "SUMMARY"),
                    ["overloading", "overriding"],
                    True,
                    table_data={
                        "headers": ["Tiêu chí", "Overloading", "Overriding"],
                        "rows": [
                            ["Phạm vi", "Cùng lớp", "Lớp cha – Lớp con"],
                            ["Danh sách tham số", "**Bắt buộc khác**", "**Bắt buộc giống hệt**"],
                            ["Kiểu trả về", "Tự do (không phân biệt)", "Giống hoặc kiểu con (*covariant*)"],
                            ["Access modifier", "Tự do", "Không chặt hơn lớp cha"],
                            ["Liên kết", "Tĩnh (Compile-time)", "Động (Runtime)"],
                            ["`static`/`private`/`final`", "Overload được", "**Không** override được"],
                        ],
                    },
                ),
                cs_entry(
                    "it3100-cse-mat-04",
                    "COMPARISON",
                    "Lớp trừu tượng (Abstract Class) vs Giao diện (Interface)",
                    "Chọn `abstract class` cho `is-a` cùng bản chất; chọn `interface` cho `can-do` đa kế thừa hành vi.",
                    sref(7, 54, "Bài 7: Abstract Class vs Interface"),
                    ["abstract-class", "interface"],
                    True,
                    table_data={
                        "headers": ["Tiêu chí", "Abstract Class", "Interface"],
                        "rows": [
                            ["Kế thừa", "Đơn kế thừa (`extends` 1)", "Đa thực thi (`implements` nhiều)"],
                            ["Thuộc tính", "Mọi modifier, có trạng thái", "Chỉ `public static final` (hằng)"],
                            ["Constructor", "Có", "Không có"],
                            ["Phương thức", "Abstract + Concrete", "`public abstract` + Java 8 `default`/`static`"],
                            ["UML", "Chữ *nghiêng*, `──▷`", "`<<interface>>`, `- -▷`"],
                        ],
                    },
                ),
            ],
        },
        {
            "id": "it3100-csg-mat-03",
            "topicId": "it3100-tp-memory-comparison",
            "title": "3. == vs equals(), String vs Buffer/Builder & Static vs Dynamic Binding",
            "order": 3,
            "entries": [
                cs_entry(
                    "it3100-cse-mat-05",
                    "COMPARISON",
                    "So sánh == vs equals() & String vs StringBuffer vs StringBuilder",
                    "Lưu ý: `StringBuilder`/`StringBuffer` và lớp tự định nghĩa chưa override sẽ kế thừa `Object.equals()` (= `==`)!",
                    sref(5, 68, "Bài 4 & Bài 5: == vs equals & String"),
                    ["equals", "string", "stringbuilder"],
                    True,
                    table_data={
                        "headers": ["Kiểu / Phép so sánh", "Hành vi chính xác", "Bẫy hay gặp"],
                        "rows": [
                            ["`==` (nguyên thủy)", "So sánh giá trị trực tiếp", "`10 == 10.0` là `true`"],
                            ["`==` (đối tượng)", "So sánh địa chỉ tham chiếu", "`Integer` 127 (`true`) vs 128 (`false`); Pool vs `new String`"],
                            ["`equals()`", "So sánh nội dung (nếu đã override)", "Lớp tự viết & `StringBuilder` mặc định là `==`!"],
                            ["`String`", "Bất biến, an toàn luồng", "`s.concat()` quên gán không đổi `s`"],
                            ["`StringBuffer` / `Builder`", "Khả biến (`append` tại chỗ)", "`Buffer` đồng bộ; `Builder` nhanh hơn đơn luồng"],
                        ],
                    },
                ),
                cs_entry(
                    "it3100-cse-mat-06",
                    "COMPARISON",
                    "Static (Early) Binding vs Dynamic (Late) Binding",
                    "Với `Parent ref = new Child();`, luôn xác định lời gọi thuộc nhóm nào trước khi đoán output!",
                    sref(8, 18, "Bài 8: Liên kết tĩnh vs động"),
                    ["static-binding", "dynamic-binding"],
                    True,
                    table_data={
                        "headers": ["Tiêu chí", "Static Binding (Early)", "Dynamic Binding (Late)"],
                        "rows": [
                            ["Thời điểm", "Compile-time", "Run-time"],
                            ["Phụ thuộc vào", "Kiểu **khai báo** biến tham chiếu", "Kiểu **thực tế** đối tượng trên Heap"],
                            ["Áp dụng cho", "`static`, `private`, `final`, Overload, **Fields**", "Phương thức instance ghi đè (Overriding)"],
                        ],
                    },
                ),
            ],
        },
        {
            "id": "it3100-csg-mat-04",
            "topicId": "it3100-tp-generics-wildcards",
            "title": "4. Collections, Generics Wildcards & Exception Hierarchy",
            "order": 4,
            "entries": [
                cs_entry(
                    "it3100-cse-mat-07",
                    "COMPARISON",
                    "Collections & Generics Wildcards (PECS)",
                    "`Map` không kế thừa `Collection`; `List<Child>` không phải con `List<Parent>`.",
                    sref(9, 63, "Bài 9: Collections & Wildcards"),
                    ["collections", "wildcards"],
                    True,
                    table_data={
                        "headers": ["Cấu trúc / Wildcard", "Đặc tính chính", "Ghi chú thi"],
                        "rows": [
                            ["`ArrayList` / `LinkedList`", "`List`: có chỉ số, cho trùng", "`ArrayList` get $O(1)$; `LinkedList` add đầu-cuối $O(1)$"],
                            ["`HashSet` / `TreeSet`", "`Set`: không trùng", "`TreeSet` tự sắp xếp, cấm `null`"],
                            ["`HashMap` / `TreeMap`", "`Map`: `K → V`, key duy nhất", "Không kế thừa `Collection`; dùng `put()`"],
                            ["`List<?>`", "Mọi kiểu `List`", "Đọc `Object`; **cấm `add`** (trừ `null`)"],
                            ["`List<? extends T>`", "`T` và con của `T` (Producer)", "Đọc ra `T`; **cấm `add`** (trừ `null`)"],
                            ["`List<? super T>`", "`T` và cha của `T` (Consumer)", "Ghi được `T` & con `T`; đọc ra `Object`"],
                        ],
                    },
                ),
                cs_entry(
                    "it3100-cse-mat-08",
                    "COMPARISON",
                    "Checked vs Unchecked Exception & Error",
                    "Chỉ nhánh `Exception` (ngoại trừ `RuntimeException`) là Checked bắt buộc `try-catch` hoặc `throws`.",
                    sref(10, 22, "Bài 10: Phân cấp Exception"),
                    ["exceptions", "checked", "unchecked"],
                    True,
                    table_data={
                        "headers": ["Loại", "Kiểm tra lúc compile?", "Ví dụ điển hình"],
                        "rows": [
                            ["`Error` (Unchecked)", "Không", "`OutOfMemoryError`, `StackOverflowError`"],
                            ["`RuntimeException` (Unchecked)", "Không", "`NullPointerException`, `ArithmeticException`, `ClassCastException`, `NumberFormatException`"],
                            ["Checked `Exception`", "**Bắt buộc** (`try-catch`/`throws`)", "`IOException`, `FileNotFoundException`, `SQLException`, `ClassNotFoundException`"],
                        ],
                    },
                ),
            ],
        },
        {
            "id": "it3100-csg-mat-05",
            "topicId": "it3100-tp-uml-class-relationships",
            "title": "5. Bảng tra UML Class Relationships & JavaFX Essentials",
            "order": 5,
            "entries": [
                cs_entry(
                    "it3100-cse-mat-09",
                    "COMPARISON",
                    "6 Mối quan hệ Biểu đồ lớp UML → Mã Java",
                    "Đầu thoi/tam giác luôn gắn ở phía **Whole** hoặc **Superclass/Interface**.",
                    sref(12, 45, "Bài 12: 6 Quan hệ UML"),
                    ["uml", "relationships"],
                    True,
                    table_data={
                        "headers": ["Quan hệ", "Mũi tên UML", "Vòng đời / Ngữ nghĩa", "Mã Java đặc trưng"],
                        "rows": [
                            ["Dependency", "Nét đứt, mũi tên mở (`- - ->`)", "Dùng tạm thời", "Tham số phương thức / biến cục bộ"],
                            ["Association", "Nét liền (`───`)", "`use-a` kết nối lâu dài", "Thuộc tính (field) tham chiếu"],
                            ["Aggregation", "Nét liền + **thoi rỗng** (`◇──`)", "`has-a`, Part sống độc lập", "Field truyền từ ngoài qua constructor/setter"],
                            ["Composition", "Nét liền + **thoi đặc** (`◆──`)", "Đồng nhất vòng đời", "Whole tự `new Part()` trong constructor"],
                            ["Generalization", "Nét liền + **tam giác rỗng** (`──▷`)", "`is-a` kế thừa lớp", "`extends`"],
                            ["Realization", "Nét đứt + **tam giác rỗng** (`- -▷`)", "`can-do` thực thi hợp đồng", "`implements`"],
                        ],
                    },
                ),
                cs_entry(
                    "it3100-cse-mat-10",
                    "COMPARISON",
                    "JavaFX Event Filter vs Event Handler & Layout Panes",
                    "Cả Filter và Handler đều dùng giao diện `javafx.event.EventHandler<T>`.",
                    sref(11, 78, "Bài 11: JavaFX Events & Layouts"),
                    ["javafx", "events"],
                    True,
                    table_data={
                        "headers": ["Thành phần JavaFX", "Pha / Chiều / Chức năng", "Lưu ý thi"],
                        "rows": [
                            ["`EventFilter` (`addEventFilter`)", "Pha **Capturing** (Root → Target)", "Chạy trước; `consume()` chặn toàn bộ phía sau"],
                            ["`EventHandler` (`addEventHandler`)", "Pha **Bubbling** (Target → Root)", "Chạy sau khi tới target node"],
                            ["`HBox` / `VBox` / `FlowPane`", "1 hàng / 1 cột / tự xuống dòng", "Tự động quản lý vị trí con"],
                            ["`GridPane` / `BorderPane` / `Group`", "Lưới `(col, row)` / 5 vùng / tự đặt tọa độ", "`Group` chồng tại `(0,0)` nếu không chỉnh tọa độ"],
                        ],
                    },
                ),
            ],
        },
    ]

    # Sheet 3: 17 Java Trap Quick-Check Sheet
    trap_groups = [
        {
            "id": "it3100-csg-trap-01",
            "topicId": "it3100-tp-java-traps-synthesis",
            "title": "Nhóm A — Bẫy Kiểu dữ liệu, Chuỗi, Bộ nhớ & static (Bẫy 1–4)",
            "order": 1,
            "entries": [
                cs_entry(
                    "it3100-cse-tr-01",
                    "PITFALL",
                    "Bẫy 1–2: == vs equals, Integer Cache & Numeric Promotion",
                    "- `Integer 127 == 127` (`true`) vs `128 == 128` (`false`); lớp tự viết không override `equals()` → `v1.equals(v2)` là `false`.\n- `short a = 6, b = 7; short c = a + b;` → **Compile Error** (phải `(short)(a+b)` hoặc `a += b`). `swap(a, b)` không đổi biến gốc!",
                    sref(4, 40, "Bài 4 & Bài 5: Bẫy 1-2"),
                    ["trap", "equals", "casting"],
                    True,
                    code_block=jcode(
                        """
short a = 6, b = 7;
// short c = a + b;      // COMPILE ERROR (int -> short)
a += b;                  // OK -> a = 13
Integer x = 128, y = 128;
System.out.println(x == y);      // false (ngoai cache -128..127)
System.out.println(x.equals(y)); // true
                        """,
                        "Bẫy Numeric Promotion & Integer Cache",
                    ),
                ),
                cs_entry(
                    "it3100-cse-tr-02",
                    "PITFALL",
                    "Bẫy 3–4: String Pool, Immutability & static Context",
                    "- `\"Hi\" == \"Hi\"` (`true`), `\"Hi\" == new String(\"Hi\")` (`false`), `s.concat(\"!\")` quên gán không đổi `s`.\n- `StringBuilder.equals()` là `==` (`false`!). Phương thức `static` cấm `this`, `super` và cấm truy cập trực tiếp biến non-static.",
                    sref(5, 64, "Bài 5: Bẫy String & static"),
                    ["trap", "string", "static"],
                    True,
                    code_block=jcode(
                        """
String s = "OOP";
s.concat("3100");                 // Bi bo qua!
System.out.println(s);            // OOP
StringBuilder b1 = new StringBuilder("A");
StringBuilder b2 = new StringBuilder("A");
System.out.println(b1.equals(b2)); // false!
                        """,
                        "Bẫy String bất biến & StringBuilder.equals()",
                    ),
                ),
            ],
        },
        {
            "id": "it3100-csg-trap-02",
            "topicId": "it3100-tp-java-traps-synthesis",
            "title": "Nhóm B — Bẫy Constructor, Kế thừa, Đa hình & Interface (Bẫy 5–13)",
            "order": 2,
            "entries": [
                cs_entry(
                    "it3100-cse-tr-03",
                    "PITFALL",
                    "Bẫy 5–7: Constructor Chaining, this/super & Access Modifiers",
                    "- Lớp cha có constructor tham số (mất default) → lớp con quên `super(args)` = **Compile Error**.\n- Cấm đặt cả `super()` và `this(...)` trong cùng constructor. `protected` thấy được cả ở **lớp cùng gói không kế thừa**.",
                    sref(16, 36, "m016: Bẫy Constructor Chaining", "SUMMARY"),
                    ["trap", "constructor", "super"],
                    True,
                    code_block=jcode(
                        """
class P { P(int x) {} }
class C extends P {
    // C() {}            // COMPILE ERROR: P() khong ton tai!
    C() { super(0); }    // OK: goi tuong minh o dong dau tien
    // C(int a) { super(a); this(); } // COMPILE ERROR: khong dung ca 2!
}
                        """,
                        "Bẫy thiếu super(args) và trùng super()/this()",
                    ),
                ),
                cs_entry(
                    "it3100-cse-tr-04",
                    "PITFALL",
                    "Bẫy 8–10: Overloading, Field/Static Hiding & Dynamic Dispatch",
                    "Với `Parent ref = new Child();`: `ref.field` và `ref.staticM()` và `overload(ref)` đều theo **`Parent`** (compile-time); chỉ `ref.overridden()` chạy **`Child`** (runtime)!",
                    sref(8, 19, "Bài 8: Bẫy Static vs Dynamic Binding"),
                    ["trap", "field-hiding", "polymorphism"],
                    True,
                    code_block=jcode(
                        """
class A { int v = 1; static String s() { return "A"; } String m() { return "A"; } }
class B extends A { int v = 2; static String s() { return "B"; } String m() { return "B"; } }
// A ref = new B();
// ref.v -> 1 | ref.s() -> "A" | ref.m() -> "B"
                        """,
                        "Phân biệt 3 kết quả trên cùng tham chiếu A ref = new B()",
                    ),
                ),
                cs_entry(
                    "it3100-cse-tr-05",
                    "PITFALL",
                    "Bẫy 11–13: Abstract/Interface, Downcasting & final",
                    "- Cấm `abstract private/static/final`; `implements` quên `public` = **Compile Error**.\n- `(Sub) new Super()` → **ClassCastException lúc chạy**; `null instanceof X` → **`false`**.\n- `final` reference vẫn sửa được nội dung object bên trong; `final` method vẫn overload được.",
                    sref(7, 29, "Bài 7 & Bài 8: Abstract, Downcast, final"),
                    ["trap", "interface", "downcasting", "final"],
                    True,
                ),
            ],
        },
        {
            "id": "it3100-csg-trap-03",
            "topicId": "it3100-tp-java-traps-synthesis",
            "title": "Nhóm C — Bẫy Exception, Generics, JavaFX & UML (Bẫy 14–17)",
            "order": 3,
            "entries": [
                cs_entry(
                    "it3100-cse-tr-06",
                    "PITFALL",
                    "Bẫy 14–15: Exception Catch Order, finally & Generics Erasure",
                    "- `catch (Base)` trước `catch (Derived)` = **Compile Error**; `finally` luôn chạy trước `return` (trừ `System.exit`).\n- `ArrayList<Parent> = new ArrayList<Child>()` và `List<?>.add(\"x\")` đều = **Compile Error**; `listInt.remove(1)` xóa **index 1**, không phải giá trị `1`!",
                    sref(16, 39, "Bài 9, Bài 10 & m016: Exception & Generics", "SUMMARY"),
                    ["trap", "exception", "generics"],
                    True,
                    code_block=jcode(
                        """
// try { throw new Derived(); }
// catch (Base b) {} catch (Derived d) {} // COMPILE ERROR: da bi bat o tren!

// ArrayList<Object> l = new ArrayList<String>(); // COMPILE ERROR (bat bien)
// ArrayList<?> w = new ArrayList<String>();
// w.add("hi"); // COMPILE ERROR (chi cho w.add(null))
                        """,
                        "Bẫy thứ tự catch và tính bất biến của Generics",
                    ),
                ),
                cs_entry(
                    "it3100-cse-tr-07",
                    "PITFALL",
                    "Bẫy 16–17: JavaFX Event Routing & UML Class Relationships",
                    "- JavaFX: chỉ `start(Stage)` bắt buộc override; **Filter** chạy **Capturing** (Root → Target), **Handler** chạy **Bubbling** (Target → Root); `consume()` dừng ngay.\n- UML: `◇──` Aggregation (độc lập) vs `◆──` Composition (cùng vòng đời); `──▷` extends vs `- -▷` implements; gạch chân = `static`, nghiêng = `abstract`.",
                    sref(11, 78, "Bài 11 & Bài 12: JavaFX & UML"),
                    ["trap", "javafx", "uml"],
                    True,
                ),
            ],
        },
    ]

    return [
        {
            "id": "it3100-cs-master-12ch",
            "subjectId": SUBJECT_ID,
            "title": "IT3100 — Tờ tổng hợp toàn diện 12 Chương ôn thi cuối kỳ",
            "subtitle": "Tóm tắt mật độ cao bám sát 12 bài giảng chính thức HUST IT3100 (Bài 1–Bài 12) + bộ bài tập m016",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 4,
            "updatedAt": UPDATED_AT,
            "groups": master_groups,
        },
        {
            "id": "it3100-cs-comparisons-matrices",
            "subjectId": SUBJECT_ID,
            "title": "IT3100 — Bảng so sánh & Ma trận tra nhanh (High-Yield Tables)",
            "subtitle": "Toàn bộ ma trận Access Modifiers, Overloading vs Overriding, Abstract vs Interface, Binding, Collections, Wildcards, Exceptions, JavaFX và UML",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 4,
            "updatedAt": UPDATED_AT,
            "groups": matrix_groups,
        },
        {
            "id": "it3100-cs-java-trap-checklist",
            "subjectId": SUBJECT_ID,
            "title": "IT3100 — Sổ tay 17 Bẫy Java & Dự đoán Output (Quick-Check)",
            "subtitle": "Tra nhanh Compile Error, Runtime Exception và Output bẫy trước giờ thi cuối kỳ",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 2,
            "updatedAt": UPDATED_AT,
            "groups": trap_groups,
        },
    ]


# ============================================================================
# 5. VALIDATION & JAVA COMPILATION / EXECUTION VERIFIER
# ============================================================================

STABLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PII_PATTERNS = [
    re.compile(r"(?<!\d)(20(?:0\d|1\d|2[0-6])\d{4})(?!\d)"),
    re.compile(r"\blOMoARcPSD\b", re.IGNORECASE),
    re.compile(r"/Users/|/home/|OOP IT3100/"),
]
CORRUPT_LIGATURE_PATTERNS = [
    re.compile(r"Mục\s+[$%]êu"),
    re.compile(r"h4ps://"),
    re.compile(r"upcas[/(&]ng", re.IGNORECASE),
    re.compile(r"collec[<2]on", re.IGNORECASE),
    re.compile(r"thuộc\s+[+04578'DC]nh", re.IGNORECASE),
]


def load_material_page_bounds() -> dict[str, int]:
    with INVENTORY_PATH.open("r", encoding="utf-8") as f:
        inv = json.load(f)
    bounds: dict[str, int] = {}
    for rec in inv.get("files", inv.get("materials", [])):
        mid = rec.get("materialId")
        pc = rec.get("pageCount")
        if mid and isinstance(pc, int):
            bounds[mid] = pc
    # Fallback from chapterVerification if needed
    for ch in inv.get("chapterVerification", []):
        mid = ch.get("materialId")
        pc = ch.get("pageCount")
        if mid and isinstance(pc, int) and mid not in bounds:
            bounds[mid] = pc
    # Known page counts for m015 (30p) and m016 (58p)
    bounds.setdefault("it3100-mat-015", 30)
    bounds.setdefault("it3100-mat-016", 58)
    return bounds


def walk_strings(obj: Any, path: str = "") -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if isinstance(obj, str):
        out.append((path, obj))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            out.extend(walk_strings(item, f"{path}[{i}]"))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(walk_strings(v, f"{path}.{k}" if path else k))
    return out


def validate_all(
    taxonomy: list[dict[str, Any]],
    lessons: list[dict[str, Any]],
    flashcards: list[dict[str, Any]],
    cheatsheets: list[dict[str, Any]],
) -> list[str]:
    errors: list[str] = []
    mat_bounds = load_material_page_bounds()

    def check_sref(ref: dict[str, Any], loc: str) -> None:
        mid = ref.get("materialId", "")
        page = ref.get("pdfPage")
        if mid not in mat_bounds:
            errors.append(f"{loc}: unknown materialId '{mid}'")
        elif page is not None and (not isinstance(page, int) or page < 1 or page > mat_bounds[mid]):
            errors.append(f"{loc}: pdfPage {page} out of bounds 1..{mat_bounds[mid]} for {mid}")

    # 1. Chapters & Topics
    if len(taxonomy) != 12:
        errors.append(f"taxonomy: expected 12 chapters, got {len(taxonomy)}")
    ch_ids: set[str] = set()
    tp_to_ch: dict[str, str] = {}
    weight_sum = 0
    for idx, ch in enumerate(taxonomy, start=1):
        cid = ch["id"]
        if cid != f"it3100-ch-{idx:02d}":
            errors.append(f"taxonomy[{idx-1}]: expected id it3100-ch-{idx:02d}, got {cid}")
        if not STABLE_ID_RE.match(cid):
            errors.append(f"taxonomy: invalid chapter id {cid}")
        ch_ids.add(cid)
        weight_sum += ch.get("examWeightPercent", 0)
        if len(ch["summary"]) > 800:
            errors.append(f"{cid}: summary exceeds 800 chars ({len(ch['summary'])})")
        for ref in ch["sourceRefs"]:
            check_sref(ref, f"{cid}.sourceRefs")
        for tp in ch["topics"]:
            tid = tp["id"]
            if not tid.startswith("it3100-tp-") or not STABLE_ID_RE.match(tid):
                errors.append(f"topic: invalid id {tid}")
            if tid in tp_to_ch:
                errors.append(f"topic: duplicate id {tid}")
            if tp["chapterId"] != cid:
                errors.append(f"topic {tid}: chapterId mismatch {tp['chapterId']} != {cid}")
            if len(tp["summary"]) > 600:
                errors.append(f"topic {tid}: summary > 600 chars")
            tp_to_ch[tid] = cid
            for ref in tp["sourceRefs"]:
                check_sref(ref, f"{tid}.sourceRefs")
    if weight_sum != 100:
        errors.append(f"taxonomy: examWeightPercent sum is {weight_sum}, expected 100")

    # 2. Lessons
    if len(lessons) != 13:
        errors.append(f"lessons: expected 13 lessons, got {len(lessons)}")
    les_ids: set[str] = set()
    for les in lessons:
        lid = les["id"]
        if not lid.startswith("it3100-les-") or not STABLE_ID_RE.match(lid):
            errors.append(f"lesson: invalid id {lid}")
        if lid in les_ids:
            errors.append(f"lesson: duplicate id {lid}")
        les_ids.add(lid)
        if les["chapterId"] not in ch_ids:
            errors.append(f"lesson {lid}: unknown chapterId {les['chapterId']}")
        if tp_to_ch.get(les["topicId"]) != les["chapterId"]:
            errors.append(f"lesson {lid}: topicId {les['topicId']} not in {les['chapterId']}")
        if len(les["title"]) > 240 or len(les["summary"]) > 800:
            errors.append(f"lesson {lid}: title/summary length exceeded")
        for ref in les["sourceRefs"]:
            check_sref(ref, f"{lid}.sourceRefs")
        for df in les["definitions"]:
            if len(df["term"]) > 160:
                errors.append(f"lesson {lid}: definition term > 160 chars: {df['term']}")
            if "note" in df and len(df["note"]) > 400:
                errors.append(f"lesson {lid}: definition note > 400 chars")
        for ex in les["examples"]:
            if len(ex["title"]) > 200:
                errors.append(f"lesson {lid}: example title > 200 chars")
            if "takeaway" in ex and len(ex["takeaway"]) > 400:
                errors.append(f"lesson {lid}: example takeaway > 400 chars")
        for tbl in les["comparisonTables"]:
            ncols = len(tbl["headers"])
            for r_i, row in enumerate(tbl["rows"]):
                if len(row) != ncols:
                    errors.append(f"lesson {lid}: table '{tbl['title']}' row {r_i} has {len(row)} cols != {ncols}")

    # Verify every topic.lessonIds points to valid lesson
    for ch in taxonomy:
        for tp in ch["topics"]:
            for lid in tp["lessonIds"]:
                if lid not in les_ids:
                    errors.append(f"topic {tp['id']}: dangling lessonId {lid}")

    # 3. Flashcards
    fc_ids: set[str] = set()
    fc_fronts: set[str] = set()
    for fc in flashcards:
        fid = fc["id"]
        if not re.match(r"^it3100-fc-\d{2}-\d{3}$", fid):
            errors.append(f"flashcard: invalid id format {fid}")
        if fid in fc_ids:
            errors.append(f"flashcard: duplicate id {fid}")
        fc_ids.add(fid)
        norm_front = re.sub(r"\s+", " ", fc["front"].strip().lower())
        if norm_front in fc_fronts:
            errors.append(f"flashcard {fid}: duplicate front text")
        fc_fronts.add(norm_front)
        if fc["chapterId"] not in ch_ids or tp_to_ch.get(fc["topicId"]) != fc["chapterId"]:
            errors.append(f"flashcard {fid}: invalid chapterId/topicId ({fc['chapterId']}/{fc['topicId']})")
        if "sourceRef" in fc:
            check_sref(fc["sourceRef"], f"{fid}.sourceRef")

    # 4. Cheat Sheets
    cs_ids: set[str] = set()
    entry_ids: set[str] = set()
    for cs in cheatsheets:
        sid = cs["id"]
        if not sid.startswith("it3100-cs-") or not STABLE_ID_RE.match(sid):
            errors.append(f"cheatsheet: invalid id {sid}")
        if sid in cs_ids:
            errors.append(f"cheatsheet: duplicate id {sid}")
        cs_ids.add(sid)
        for grp in cs["groups"]:
            if grp.get("topicId") and grp["topicId"] not in tp_to_ch:
                errors.append(f"cheatsheet {sid} group {grp['id']}: unknown topicId {grp['topicId']}")
            for ent in grp["entries"]:
                eid = ent["id"]
                if eid in entry_ids or not STABLE_ID_RE.match(eid):
                    errors.append(f"cheatsheet entry: invalid/duplicate id {eid}")
                entry_ids.add(eid)
                if "sourceRef" in ent:
                    check_sref(ent["sourceRef"], f"{eid}.sourceRef")
                if "tableData" in ent:
                    ncols = len(ent["tableData"]["headers"])
                    for r_i, row in enumerate(ent["tableData"]["rows"]):
                        if len(row) != ncols:
                            errors.append(f"cheatsheet {eid}: table row {r_i} has {len(row)} cols != {ncols}")

    # 5. Global PII, Ligature Corruption & NFC Check
    for label, payload in [
        ("taxonomy", taxonomy),
        ("lessons", lessons),
        ("flashcards", flashcards),
        ("cheatsheets", cheatsheets),
    ]:
        for loc, text in walk_strings(payload, label):
            if text != unicodedata.normalize("NFC", text):
                errors.append(f"NON_NFC at {loc}")
            for pat in PII_PATTERNS:
                if pat.search(text):
                    errors.append(f"PII_OR_PATH_LEAK at {loc}: matched {pat.pattern}")
            for pat in CORRUPT_LIGATURE_PATTERNS:
                if pat.search(text):
                    errors.append(f"LIGATURE_ARTIFACT at {loc}: matched {pat.pattern}")

    return errors


def verify_java_examples(lessons: list[dict[str, Any]]) -> tuple[int, int, list[str]]:
    """Compile and run all non-JavaFX standalone lesson codeBlocks with javac/java."""
    compiled = 0
    executed = 0
    failures: list[str] = []
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        return 0, 0, ["javac/java not found in PATH"]

    for les in lessons:
        for ex in les.get("examples", []):
            cb = ex.get("codeBlock")
            if not cb or cb.get("language") != "java":
                continue
            code = cb["code"]
            filename = cb.get("filename")
            if not filename or "import javafx." in code:
                # Skip JavaFX (external module not bundled in standard JDK 25)
                continue
            with tempfile.TemporaryDirectory(prefix="it3100_verify_") as tmp:
                tmp_path = Path(tmp)
                src = tmp_path / filename
                src.write_text(code, encoding="utf-8")
                # Handle package declarations cleanly with -d
                res_c = subprocess.run(
                    [javac, "-d", str(tmp_path), str(src)],
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                if res_c.returncode != 0:
                    failures.append(f"{les['id']}/{filename} COMPILE FAIL: {res_c.stderr.strip()}")
                    continue
                compiled += 1
                if "public static void main(" in code:
                    pkg_m = re.search(r"^\s*package\s+([\w.]+);", code, re.MULTILINE)
                    cls_name = filename[:-5]
                    fqcn = f"{pkg_m.group(1)}.{cls_name}" if pkg_m else cls_name
                    res_r = subprocess.run(
                        [java, "-cp", str(tmp_path), fqcn],
                        capture_output=True,
                        text=True,
                        timeout=20,
                    )
                    if res_r.returncode != 0:
                        failures.append(f"{les['id']}/{filename} RUN FAIL: {res_r.stderr.strip()}")
                    else:
                        executed += 1
    return compiled, executed, failures


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(nfc_deep(data), f, ensure_ascii=False, indent=2)
        f.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build IT3100 OOP Learning Content staging files.")
    parser.add_argument("--verify-java", action="store_true", help="Compile and run lesson Java examples with javac/java.")
    args = parser.parse_args()

    taxonomy = nfc_deep(build_taxonomy())
    lessons = nfc_deep(
        build_lessons_part1()
        + build_lessons_part2()
        + build_lessons_part3()
        + [build_lesson_13_java_traps()]
    )
    flashcards = nfc_deep(build_flashcards())
    cheatsheets = nfc_deep(build_cheatsheets())

    errors = validate_all(taxonomy, lessons, flashcards, cheatsheets)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} errors):")
        for e in errors:
            print(f"  - {e}")
        return 1

    write_json(STAGING_DIR / "taxonomy.json", taxonomy)
    write_json(STAGING_DIR / "lessons.json", lessons)
    write_json(STAGING_DIR / "flashcards.json", flashcards)
    write_json(STAGING_DIR / "cheatsheets.json", cheatsheets)

    topic_count = sum(len(ch["topics"]) for ch in taxonomy)
    cs_group_count = sum(len(cs["groups"]) for cs in cheatsheets)
    cs_entry_count = sum(len(g["entries"]) for cs in cheatsheets for g in cs["groups"])
    trap_count = len(lessons[-1]["definitions"])
    example_code_count = sum(1 for l in lessons for ex in l["examples"] if ex.get("codeBlock"))

    print("IT3100 Learning Content generated & validated cleanly:")
    print(f"  Chapters:          {len(taxonomy)}")
    print(f"  Topics:            {topic_count}")
    print(f"  Lessons:           {len(lessons)} (12 chapter lessons + 1 Java Trap Library)")
    print(f"  Java Traps:        {trap_count}")
    print(f"  Lesson Java Demos: {example_code_count}")
    print(f"  Flashcards:        {len(flashcards)}")
    print(f"  Cheat Sheets:      {len(cheatsheets)} ({cs_group_count} groups, {cs_entry_count} entries)")

    if args.verify_java:
        compiled, executed, jfails = verify_java_examples(lessons)
        print(f"  Java Verification: compiled={compiled}, executed={executed}, failures={len(jfails)}")
        if jfails:
            for jf in jfails:
                print(f"    ! {jf}")
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
