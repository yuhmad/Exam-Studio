#!/usr/bin/env python3
"""
build_it3180_exams_a.py — Task W3-IT3180-EXAMS-A

Read-only deterministic extraction, cross-verification, figure attachment, and
Vietnamese pedagogical authoring for the 7 official sample / LMS final / real
past final exams of IT3180 (Nhập môn Công nghệ phần mềm, HUST SOICT):

  1. it3180-exam-20252-sample      (it3180-mat-080, AMC A-32, 54 MCQ, OFFICIAL_KEY)
  2. it3180-exam-it4082e-review    (it3180-mat-076, AMC Corrected #1, 94 MCQ, OFFICIAL_KEY)
  3. it3180-exam-lms-final         (it3180-mat-063, Moodle LMS Final 20242, 50 slots -> 42 unique, EMBEDDED_LMS_KEY)
  4. it3180-exam-20191-final       (it3180-mat-082, Đề 1 20191, 20 MCQ + essay note)
  5. it3180-exam-20201-final       (it3180-mat-083, Đề 2 20201, 20 MCQ shuffled == m82 + essay note)
  6. it3180-exam-20221-kip31-final (it3180-mat-067, MOOC Kíp 3.1 20221, 45 slots -> 44 unique)
  7. it3180-exam-20221-mock        (it3180-mat-074, MOOC Thi thử 20221, 20 text p.16-22 + 4 unique OCR p.1-15)

Outputs (STRICT FILE OWNERSHIP):
  - .work/it3180/batch-official-exams.json
  - .work/it3180/batch-official-exam-defs.json

NEVER mutates CNPM IT3180/ or any file outside ownership.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF 1.28.0

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "CNPM IT3180"
WORK_IT3180 = ROOT / ".work" / "it3180"
WORK_PARSED = ROOT / ".work" / "parsed"
WORK_OCR = ROOT / ".work" / "ocr"
PACK_DIR = ROOT / "public" / "packs" / "it3180"
PUBLIC_DIR = ROOT / "public"

OUT_BATCH = WORK_IT3180 / "batch-official-exams.json"
OUT_EXAMS = WORK_IT3180 / "batch-official-exam-defs.json"

VERIFIED_AT = "2026-12-09"
VERIFIED_BY = "ui-ux (W3-IT3180-EXAMS-A)"

# ---------------------------------------------------------------------------
# Unicode, Sanitization & Normalization Helpers
# ---------------------------------------------------------------------------

PUA_REPLACEMENTS = {
    "\uf0e0": " → ",
    "\uf0ae": " → ",
    "\uf0de": " ⇒ ",
    "\uf0b7": "• ",
    "\uf0a7": "• ",
    "\uf0d8": "▸ ",
    "\uf0fc": "",
    "\uf0fb": "",
    "\uf05a": "",
    "\uf06c": "",
    "\uf0a1": "",
    "\uf071": "",
}

PII_PATTERNS = [
    re.compile(r"[a-zA-Z0-9._%+-]+@(?:sis\.)?hust\.edu\.vn", re.I),
    re.compile(r"\?attempt=\d+", re.I),
    re.compile(r"\b20[12]\d{5}\b"),  # 8-digit HUST MSSV
]

POSITION_DEPENDENT_RE = re.compile(
    r"(tất cả\s+(các\s+)?(đáp án|phương án|mục|câu|ý|lựa chọn|những|điều|yếu tố|vấn đề)?\s*(trên|nêu trên|liệt kê|ở đây|đều đúng|đều sai|còn lại)"
    r"|không\s+(có\s+)?(đáp án|phương án|lựa chọn|câu)\s+nào(\s+(đúng|sai|ở trên))?"
    r"|cả\s+[a-d]\s*(,|và|&)\s*[a-d]"
    r"|all of the above|none of the above|both [a-d] and [a-d]"
    r"|tất cả đều đúng|tất cả các phương án|không lựa chọn nào đúng|không có đáp án nào sai)",
    re.I,
)

GENERIC_DIAGRAM_STEM_RE = re.compile(
    r"(hinh ve sau|bieu do sau|hinh anh sau|quan sat hinh|bieu do lop sau|so do use case sau|bieu do uml duoi day|so do duoi day|given the uml)",
    re.I,
)


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    s = unicodedata.normalize("NFC", raw)
    for k, v in PUA_REPLACEMENTS.items():
        s = s.replace(k, v)
    # Remove any remaining private-use glyphs, zero-width spaces, BOM, control chars
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u200c\u200d\ufeff\ue000-\uf8ff]", "", s)
    # Convert inline LaTeX italics {\it ...} -> *...*
    s = re.sub(r"\{\\it\s+([^}]+)\}", lambda m: f"*{m.group(1).strip()}*", s)
    # Normalize curly whitespace / non-breaking spaces
    s = s.replace("\u00a0", " ")
    # Collapse excess spaces inside lines while keeping intentional newlines
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in s.splitlines()]
    s = "\n".join(ln for ln in lines if ln != "")
    return s.strip()


def clean_inline(raw: str) -> str:
    s = clean_text(raw)
    s = re.sub(r"\s*\n\s*", " ", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def fix_word_viet_splits(s: str) -> str:
    """Fix 3 known Word->PDF kerning splits in mat-082 red-marked prefixes."""
    fixes = {
        "Tấ t cả": "Tất cả",
        "Tậ p hợp": "Tập hợp",
        "Cấ u hình": "Cấu hình",
        "lâp trình": "lập trình",
        "nhiệm cụ": "nhiệm vụ",
        "ngừoi": "người",
        "phiển bản": "phiên bản",
        "taọ ra": "tạo ra",
        "cuả": "của",
    }
    for bad, good in fixes.items():
        s = s.replace(bad, good)
    # Fix isolated "sử dụng" etc.
    s = re.sub(r"\s+([,.;:?!])", r"\1", s)
    return s.strip()


def fold_vi(s: str) -> str:
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFC", s or ""))
    s = re.sub(r"[\u0300-\u036f]", "", s).replace("đ", "d").replace("Đ", "d").lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def find_source_pdf(nfc_substring: str) -> str:
    """Locate PDF under read-only CNPM IT3180/ preserving raw macOS APFS NFD path bytes."""
    for root, _, files in os.walk(str(SOURCE_DIR)):
        for fname in files:
            if nfc_substring in unicodedata.normalize("NFC", fname):
                return os.path.join(root, fname)
    raise FileNotFoundError(f"Could not locate PDF matching {nfc_substring!r} in {SOURCE_DIR}")


def check_no_pii(text: str, context: str) -> None:
    for pat in PII_PATTERNS:
        m = pat.search(text)
        if m:
            # Allow exam dates/years or course numbers; reject 8-digit student IDs/emails/attempts
            val = m.group(0)
            if pat.pattern.startswith(r"\b20[12]"):
                # Exclude legitimate exam timestamps/codes if any
                raise ValueError(f"Potential 8-digit MSSV {val!r} detected in {context}")
            raise ValueError(f"Potential PII {val!r} detected in {context}")


def is_position_dependent(options: list[dict[str, Any]], qtype: str) -> bool:
    if qtype == "true_false":
        return True
    if any(o.get("figureId") for o in options):
        return True
    for o in options:
        if POSITION_DEPENDENT_RE.search(o["text"]):
            return True
    return False


# ---------------------------------------------------------------------------
# Load Authoritative Metadata (materials, chapters, lessons, figures, parsed keys)
# ---------------------------------------------------------------------------

def load_materials_map() -> dict[str, dict[str, Any]]:
    mats = json.loads((PACK_DIR / "materials.json").read_text(encoding="utf-8"))
    return {m["materialId"]: m for m in mats}


def load_chapters_and_topics() -> tuple[set[str], dict[str, str]]:
    chs = json.loads((PACK_DIR / "chapters.json").read_text(encoding="utf-8"))
    chapter_ids = {c["id"] for c in chs}
    topic_to_chapter: dict[str, str] = {}
    for c in chs:
        for t in c.get("topics", []):
            topic_to_chapter[t["id"]] = c["id"]
    return chapter_ids, topic_to_chapter


def load_lessons_by_topic() -> dict[str, list[str]]:
    lp = PACK_DIR / "lessons.json"
    if not lp.exists():
        return {}
    lessons = json.loads(lp.read_text(encoding="utf-8"))
    valid_ids = {les["id"] for les in lessons}
    by_topic: dict[str, list[str]] = {}
    for les in lessons:
        by_topic.setdefault(les["topicId"], []).append(les["id"])
    # Map companion topics that share a combined official lesson in lessons.json
    companion = {
        "it3180-tp-software-overview": "it3180-les-01-software-overview",
        "it3180-tp-pm-processes": "it3180-les-06-project-planning",
        "it3180-tp-scm-concepts": "it3180-les-08-scm-version-control",
        "it3180-tp-design-concepts": "it3180-les-12-design-architecture",
        "it3180-tp-construction-style": "it3180-les-14-construction-refactoring",
        "it3180-tp-sqa-concepts": "it3180-les-15-testing-whitebox-sqa",
        "it3180-tp-maintenance": "it3180-les-16-blackbox-maintenance",
    }
    for tp, lid in companion.items():
        if tp not in by_topic and lid in valid_ids:
            by_topic[tp] = [lid]
    return by_topic


def load_figures_map() -> dict[str, dict[str, Any]]:
    data = json.loads((WORK_IT3180 / "figures-index.json").read_text(encoding="utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for f in data["figures"]:
        fid = f["figureId"]
        repo_path = ROOT / f["repoPath"]
        if not repo_path.exists() or repo_path.stat().st_size == 0:
            raise FileNotFoundError(f"Missing figure file: {repo_path}")
        hdr = repo_path.read_bytes()[:8]
        if hdr != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"Invalid PNG header on {repo_path}")
        out[fid] = f
    return out


def make_figure_ref(
    figs_map: dict[str, dict[str, Any]],
    fid: str,
    alt: str,
    caption: str,
    kind: str,
    material_id: str,
    pdf_page: int,
    qnum: str,
) -> dict[str, Any]:
    f = figs_map[fid]
    return {
        "id": fid,
        "src": f["publicPath"],
        "alt": alt,
        "caption": caption,
        "kind": kind,
        "isDerivative": False,
        "width": int(f["width"]),
        "height": int(f["height"]),
        "sourceRef": {
            "materialId": material_id,
            "pdfPage": int(pdf_page),
            "originalQuestionNumber": f"Câu {qnum}",
            "evidenceType": "DIAGRAM",
        },
    }


# ---------------------------------------------------------------------------
# Concept Knowledge Bank (IT3180 C1–C9) — Grounded Vietnamese SE Pedagogy
# ---------------------------------------------------------------------------

CONCEPTS: list[dict[str, Any]] = [
    # --- CH 1: Overview of Software Engineering ---
    {
        "key": "c1-se-components",
        "ch": "it3180-ch-01",
        "tp": "it3180-tp-se-fundamentals",
        "slide": ("it3180-mat-004", 6),
        "title": "Thành phần cốt lõi & định nghĩa CNPM",
        "patterns": [
            r"ba thành phần chính của công nghệ phần mềm",
            r"pressman",
            r"định nghĩa của công nghệ phần mềm",
            r"công nghệ phần mềm được hiểu là một lĩnh vực",
            r"primary goal of software engineering",
            r"biggest challenges in modern software",
            r"vấn đề lớn nhất trong công nghệ phần mềm",
            r"quy mô lớn.*bản chất",
            r"nhóm phát triển phần mềm cần phải hiểu",
        ],
        "principle": "Theo Pressman và giáo trình IT3180 Chương 1, Công nghệ phần mềm (Software Engineering) tích hợp có hệ thống ba trụ cột: con người (people), quy trình (process) và phương pháp/công cụ (methods & tools) nhằm xây dựng phần mềm chất lượng cao, đúng tiến độ và trong phạm vi ngân sách cho phép.",
        "h1": "Ôn lại Chương 1 (C1.2–C1.4): khái niệm, mục tiêu và ba yếu tố cấu thành Công nghệ phần mềm.",
        "h2": "CNPM không chỉ là viết mã mà là cách tiếp cận có kỹ thuật để cân bằng chất lượng, thời gian và chi phí khi hệ thống ngày càng phức tạp.",
        "h3": "Loại các phương án chỉ nhắc tới phần cứng, một công đoạn đơn lẻ (chỉ UI/chỉ mã nguồn) hoặc bỏ qua yếu tố con người/quy trình.",
        "pitfalls": [
            "Nhầm lẫn thành phần của CNPM (quy trình, công cụ, con người) với thành phần hệ thống máy tính (phần mềm, phần cứng, CSDL).",
            "Chỉ tập trung vào hiệu năng/giao diện mà quên bộ ba ràng buộc chất lượng – tiến độ – ngân sách.",
        ],
        "takeaway": "CNPM là sự kết hợp của con người, quy trình và công cụ/phương pháp để tạo ra phần mềm tin cậy, đúng hạn và tối ưu chi phí.",
        "tags": ["tong-quan-cnpm", "c1"],
    },
    {
        "key": "c1-software-char",
        "ch": "it3180-ch-01",
        "tp": "it3180-tp-software-overview",
        "slide": ("it3180-mat-003", 9),
        "title": "Đặc trưng & phân loại phần mềm",
        "patterns": [
            r"đặc trưng của sản phẩm phần mềm",
            r"ứng dụng hệ thống",
            r"phân loại.*hệ thống phần mềm hiện đại",
            r"phần mềm nhúng",
            r"hàng hóa vô hình",
            r"thoái hoá như phần cứng",
        ],
        "principle": "Theo slide C1.1 (tr. 9), phần mềm là sản phẩm vô hình được phát triển/kỹ nghệ hóa (không sản xuất hàng loạt như phần cứng), không bị hao mòn vật lý theo thời gian (nhưng bị suy giảm chất lượng do thay đổi), và luôn chịu áp lực biến đổi liên tục. Phần mềm hệ thống (hệ điều hành, trình biên dịch, trình điều khiển) hỗ trợ trực tiếp phần cứng và các chương trình khác.",
        "h1": "Xem lại Chương 1 (C1.1): các đặc trưng cố hữu và cách phân loại phần mềm.",
        "h2": "So sánh phần mềm với phần cứng (vô hình, không mòn vật lý, dễ thay đổi) và phân biệt phần mềm hệ thống với phần mềm ứng dụng/nhúng/đám mây.",
        "h3": "Kiểm tra xem phát biểu nào phản ánh sai đặc trưng kỹ thuật hoặc lẫn phần mềm ứng dụng người dùng cuối vào nhóm phần mềm hệ thống.",
        "pitfalls": [
            "Nhầm trình duyệt/bộ soạn thảo văn bản/ERP (ứng dụng) với hệ điều hành/trình biên dịch (hệ thống).",
            "Đánh đồng mọi phần mềm đều có chi phí phát triển rất cao (thực tế phụ thuộc quy mô và phạm vi).",
        ],
        "takeaway": "Phần mềm là sản phẩm vô hình, không hao mòn vật lý, thường xuyên thay đổi và được phân loại theo môi trường/mục đích thực thi.",
        "tags": ["phan-mem", "dac-trung-phan-mem", "c1"],
    },
    # --- CH 2: Software Lifecycle & Process Models ---
    {
        "key": "c2-waterfall",
        "ch": "it3180-ch-02",
        "tp": "it3180-tp-process-models",
        "slide": ("it3180-mat-009", 6),
        "title": "Mô hình thác nước (Waterfall)",
        "patterns": [
            r"waterfall",
            r"thác nước",
        ],
        "principle": "Mô hình thác nước (Waterfall) tổ chức các pha phát triển tuần tự tuyến tính (yêu cầu → thiết kế → cài đặt → kiểm thử → vận hành/bảo trì); đầu ra pha trước là đầu vào pha sau. Nó phù hợp nhất khi yêu cầu rõ ràng, ổn định, ít thay đổi; nhược điểm lớn nhất là khó thích ứng khi yêu cầu thay đổi giữa chừng và kiểm thử diễn ra muộn.",
        "h1": "Nhớ lại đặc điểm tuần tự của mô hình thác nước (Waterfall) trong Chương 2 (C2.3).",
        "h2": "Xét mức độ ổn định của yêu cầu khách hàng và thứ tự chuyển tiếp giữa các giai đoạn (có dễ quay lại pha trước hay không).",
        "h3": "Phân biệt Waterfall cổ điển (tuyến tính, yêu cầu cố định, kiểm thử muộn) với Waterfall cải tiến (cho phép phản hồi pha liền kề) và Agile (yêu cầu biến động).",
        "pitfalls": [
            "Chọn Waterfall cho dự án có yêu cầu thay đổi liên tục hoặc cần phản hồi người dùng sớm.",
            "Nhầm giai đoạn kiểm thử diễn ra song song từ đầu (đó là đặc trưng của Agile/iterative).",
        ],
        "takeaway": "Waterfall tối ưu cho dự án yêu cầu rõ ràng, ít biến động; nhược điểm lớn nhất là cứng nhắc trước thay đổi.",
        "tags": ["waterfall", "mo-hinh-quy-trinh", "c2"],
    },
    {
        "key": "c2-spiral",
        "ch": "it3180-ch-02",
        "tp": "it3180-tp-process-models",
        "slide": ("it3180-mat-009", 17),
        "title": "Mô hình xoắn ốc (Spiral)",
        "patterns": [
            r"spiral",
            r"xoắn ốc",
            r"xoáy ốc",
        ],
        "principle": "Mô hình xoắn ốc (Boehm, slide C2.3 tr. 17) kết hợp phát triển lặp với phân tích rủi ro có hệ thống ở mỗi vòng xoắn (lập kế hoạch → đánh giá rủi ro → kỹ nghệ/kiểm thử → đánh giá khách hàng). Số vòng xoắn phụ thuộc mức độ rủi ro của dự án; nhược điểm lớn là chi phí cao, phức tạp và đòi hỏi chuyên gia đánh giá rủi ro.",
        "h1": "Liên hệ Chương 2 (C2.3): điểm khác biệt cốt lõi làm nên tên tuổi của mô hình xoắn ốc (Spiral).",
        "h2": "Mỗi vòng lặp trong Spiral đều có pha nhận diện & phân tích rủi ro, sau đó mới triển khai, kiểm thử và lấy phản hồi.",
        "h3": "So sánh Spiral (chú trọng rủi ro, tốn kém chuyên môn) với Incremental (chia nhỏ giao tăng dần, không đặt rủi ro làm trục điều khiển chính).",
        "pitfalls": [
            "Nhầm số vòng xoắn cố định theo số lượng yêu cầu thay vì mức độ rủi ro.",
            "Quên rằng quản lý rủi ro chuyên sâu làm tăng chi phí và không phù hợp dự án nhỏ.",
        ],
        "takeaway": "Spiral hướng rủi ro (risk-driven): mỗi vòng xoắn đánh giá rủi ro kỹ lưỡng nhưng tốn kém và phức tạp cho dự án nhỏ.",
        "tags": ["spiral", "quan-ly-rui-ro", "mo-hinh-quy-trinh", "c2"],
    },
    {
        "key": "c2-rad",
        "ch": "it3180-ch-02",
        "tp": "it3180-tp-process-models",
        "slide": ("it3180-mat-009", 19),
        "title": "Mô hình RAD (Rapid Application Development)",
        "patterns": [
            r"\brad\b",
            r"rapid application development",
            r"phát triển ứng dụng nhanh",
        ],
        "principle": "RAD (Rapid Application Development) đẩy nhanh tốc độ xây dựng phần mềm bằng cách tận dụng nguyên mẫu nhanh, công cụ trực quan, tái sử dụng thành phần và các nhóm phát triển song song. Ưu điểm là nhanh và linh hoạt, nhưng nhược điểm ở dự án lớn là dễ thiếu tài liệu chi tiết và phụ thuộc mạnh vào đội ngũ kỹ năng cao + phản hồi khách hàng liên tục.",
        "h1": "Xem lại Chương 2 (C2.3): ưu và nhược điểm của mô hình phát triển ứng dụng nhanh RAD.",
        "h2": "RAD rút ngắn lịch trình nhờ phát triển song song các module và tái sử dụng thành phần, nhưng đánh đổi bằng điều gì?",
        "h3": "Loại các phát biểu cực đoan như RAD bỏ qua kiểm thử hay cấm phát triển song song.",
        "pitfalls": [
            "Nhầm rằng RAD không có hoạt động kiểm thử (RAD vẫn kiểm thử sau khi tích hợp các thành phần).",
            "Nghĩ RAD luôn tạo tài liệu đặc tả đầy đủ như Waterfall.",
        ],
        "takeaway": "RAD nổi bật về tốc độ và tính linh hoạt nhờ phát triển song song/nguyên mẫu, nhưng dễ thiếu tài liệu chi tiết ở dự án lớn.",
        "tags": ["rad", "mo-hinh-quy-trinh", "c2"],
    },
    {
        "key": "c2-incremental-prototype",
        "ch": "it3180-ch-02",
        "tp": "it3180-tp-process-models",
        "slide": ("it3180-mat-009", 12),
        "title": "Mô hình tăng trưởng (Incremental) & Chế thử (Prototyping)",
        "patterns": [
            r"incremental",
            r"tăng dần",
            r"tăng trưởng",
            r"chế thử",
            r"nguyên mẫu",
            r"throwaway",
            r"evolutionary",
            r"vòng đời phần mềm chia dự án thành các phần nhỏ",
            r"từng chức năng.*mỗi phiên bản mới",
            r"chưa cần xác định đầy đủ",
            r"đội phát triển có.*kinh nghiệm",
            r"v-model",
            r"mô hình chữ v",
            r"hoạt động chính trong quy trình",
        ],
        "principle": "Mô hình tăng trưởng (Incremental) chia hệ thống thành các phần (increments) phát triển, kiểm thử và bàn giao dần dần — giúp dễ kiểm thử/sửa lỗi và sớm đưa sản phẩm ra thị trường. Mô hình chế thử (Prototyping) gồm Throwaway/Rapid Prototyping (làm mẫu để chốt yêu cầu rồi bỏ đi xây mới) và Evolutionary Prototyping (tinh chỉnh dần mẫu thành sản phẩm cuối).",
        "h1": "Ôn lại Chương 2 (C2.2–C2.3): mô hình tăng trưởng (Incremental) và các dạng chế thử (Throwaway vs Evolutionary).",
        "h2": "Phân biệt: bản mẫu bị bỏ đi sau khi làm rõ yêu cầu (Throwaway) khác với bản mẫu được tiến hóa liên tục thành sản phẩm thật (Evolutionary).",
        "h3": "Nếu câu hỏi nhắc đến chia hệ thống thành các phần nhỏ bàn giao tuần tự, đối chiếu với định nghĩa Incremental; nếu yêu cầu chưa rõ ngay từ đầu, ưu tiên Prototyping/Spiral/Agile.",
        "pitfalls": [
            "Nhầm Throwaway Prototype (bỏ mẫu, xây lại đúng kiến trúc) với Evolutionary Prototype (giữ mẫu để phát triển tiếp).",
            "Lẫn lộn giữa phát triển từng phần bàn giao dần (Incremental) với tuần tự toàn bộ 1 lần (Waterfall).",
        ],
        "takeaway": "Incremental bàn giao giá trị theo từng phần nhỏ; Throwaway Prototype giúp chốt yêu cầu rồi bỏ, Evolutionary Prototype tinh chỉnh dần thành sản phẩm.",
        "tags": ["incremental", "prototyping", "mo-hinh-quy-trinh", "c2"],
    },
    # --- CH 3: Agile & Scrum ---
    {
        "key": "c3-agile-manifesto",
        "ch": "it3180-ch-03",
        "tp": "it3180-tp-agile-principles",
        "slide": ("it3180-mat-012", 5),
        "title": "Tuyên ngôn Agile & 12 nguyên tắc",
        "patterns": [
            r"agile manifesto",
            r"tuyên ngôn.*agile",
            r"giá trị.*agile",
            r"tinh thần của agile",
            r"agile là gì",
            r"agile dựa trên",
            r"mô tả nào phù hợp nhất với mô hình agile",
            r"agile is best suited",
            r"agile lifecycle",
            r"agile tasks",
            r"12 nguyên tắc|agile principle",
            r"cho phép phát triển và kiểm thử đồng thời",
            r"với agile|trong agile",
        ],
        "principle": "Agile phát triển dựa trên sự kết hợp lặp và tăng trưởng (Iterative & Incremental). 4 giá trị cốt lõi của Tuyên ngôn Agile: (1) Cá nhân & tương tác hơn quy trình & công cụ; (2) Phần mềm chạy được hơn tài liệu đầy đủ; (3) Hợp tác khách hàng hơn đàm phán hợp đồng; (4) Phản hồi trước thay đổi hơn bám sát kế hoạch cứng nhắc.",
        "h1": "Nhớ lại 4 giá trị cốt lõi của Tuyên ngôn Agile (Agile Manifesto) trong Chương 3 (C3.1–C3.2).",
        "h2": "Agile luôn ưu tiên vế linh hoạt (phản hồi thay đổi, phần mềm chạy được, hợp tác khách hàng, tương tác con người) trên nền tảng lặp & tăng trưởng.",
        "h3": "Cẩn thận với các câu hỏi phủ định ('KHÔNG nằm trong...'): phương án bị đảo ngược vế (vd: kế hoạch chi tiết hơn phản hồi thay đổi) chính là bẫy.",
        "pitfalls": [
            "Hiểu sai rằng Agile 'không cần tài liệu hay kế hoạch' — thực tế vẫn có nhưng ưu tiên phần mềm hoạt động và khả năng thích ứng hơn.",
            "Đảo ngược hai vế trong 4 giá trị Tuyên ngôn Agile.",
        ],
        "takeaway": "Agile = Iterative + Incremental, đặt trọng tâm vào con người, phần mềm chạy được, hợp tác khách hàng và phản hồi thay đổi.",
        "tags": ["agile", "tuyen-ngon-agile", "c3"],
    },
    {
        "key": "c3-scrum",
        "ch": "it3180-ch-03",
        "tp": "it3180-tp-scrum-framework",
        "slide": ("it3180-mat-014", 7),
        "title": "Quy trình Scrum, vai trò & công cụ",
        "patterns": [
            r"scrum",
            r"sprint",
            r"product owner",
            r"product backlog",
            r"burndown",
            r"definition of done",
            r"user story",
            r"daily stand",
            r"retrospective",
            r"velocity",
            r"kanban",
        ],
        "principle": "Scrum gồm đúng 3 vai trò (Product Owner quản lý Product Backlog & tối ưu giá trị, Scrum Master hỗ trợ quy trình & gỡ bỏ trở ngại, Development Team tự tổ chức & liên chức năng — không tách vai trò Project Manager hay Tester riêng theo Scrum Guide). Cuối mỗi Sprint (1–4 tuần) bàn giao một Increment đạt Definition of Done (DoD). Burndown Chart theo dõi lượng công việc còn lại theo thời gian.",
        "h1": "Ôn lại khung làm việc Scrum trong Chương 3 (C3.4): 3 vai trò, 3 tạo tác (artifacts) và các sự kiện Sprint.",
        "h2": "Phân biệt rõ trách nhiệm: Product Owner (ưu tiên Backlog/giá trị), Scrum Master (bảo vệ quy trình, gỡ trở ngại), Developers (tự ước lượng & xây dựng Increment).",
        "h3": "Kiểm tra chức năng từng công cụ: Burndown Chart biểu diễn công việc *còn lại* giảm dần theo thời gian; Sprint Planning cho phép thương lượng giảm phạm vi với PO nếu quá tải.",
        "pitfalls": [
            "Nhầm Scrum Master là 'sếp' / Project Manager giao việc cho từng lập trình viên.",
            "Nhầm Burndown Chart (công việc *còn lại*) với Burnup Chart (công việc *đã hoàn thành*).",
            "Cho rằng quá tải Sprint thì cứ làm thêm giờ hoặc thêm người ngay lập tức thay vì trao đổi với Product Owner.",
        ],
        "takeaway": "Scrum có 3 vai trò (PO, SM, Dev Team), bàn giao Increment đạt DoD sau mỗi Sprint và dùng Burndown Chart theo dõi việc còn lại.",
        "tags": ["scrum", "sprint", "agile", "c3"],
    },
    # --- CH 4: Project Management ---
    {
        "key": "c4-pm-processes",
        "ch": "it3180-ch-04",
        "tp": "it3180-tp-pm-processes",
        "slide": ("it3180-mat-015", 5),
        "title": "Khái niệm dự án & 5 nhóm quy trình QLDA",
        "patterns": [
            r"phát biểu đúng nhất về dự án",
            r"đặc trưng.*dự án phần mềm",
            r"nhóm quy trình",
            r"quản trị dự án|quản lý dự án|project management",
            r"ràng buộc của một dự án",
            r"giám sát.*kiểm soát|monitoring.*controlling",
            r"stakeholder|bên liên quan",
            r"iron triangle|tam giác",
            r"project charter|tuyên bố dự án",
            r"picture shades",
        ],
        "principle": "Theo PMBOK & slide C4.1–C4.2, dự án là nỗ lực có thời hạn nhằm tạo ra sản phẩm/dịch vụ/kết quả duy nhất trong các ràng buộc phạm vi – thời gian – chi phí – chất lượng. QLDA gồm 5 nhóm quy trình: Khởi tạo (Initiating), Lập kế hoạch (Planning), Thực thi (Executing), Giám sát & Kiểm soát (Monitoring & Controlling — theo dõi tiến độ, so sánh với kế hoạch, xử lý sai lệch) và Kết thúc (Closing).",
        "h1": "Ôn lại Chương 4 (C4.1–C4.2): định nghĩa dự án (tạm thời + duy nhất), các ràng buộc và 5 nhóm quy trình PMBOK.",
        "h2": "Gắn động từ hành động trong đề với đúng nhóm quy trình: khởi tạo mục tiêu → lập kế hoạch → triển khai → đo lường/so sánh/kiểm soát → bàn giao đóng dự án.",
        "h3": "Chú ý dự án phần mềm có tính phức tạp cao và sản phẩm vô hình; phạm vi QLDA bao trùm lập kế hoạch, quản lý phạm vi, chất lượng, rủi ro, tiến độ và chi phí.",
        "pitfalls": [
            "Nhầm nhóm Thực thi (Executing) với Giám sát & Kiểm soát (Monitoring & Controlling).",
            "Cho rằng dự án luôn đảm bảo thành công hoặc kéo dài vô thời hạn (đó là vận hành thường xuyên — operations).",
        ],
        "takeaway": "Dự án có tính thời hạn và tạo kết quả duy nhất; 5 nhóm quy trình QLDA gồm Khởi tạo, Lập kế hoạch, Thực thi, Giám sát-Kiểm soát và Kết thúc.",
        "tags": ["quan-ly-du-an", "pmbok", "c4"],
    },
    {
        "key": "c4-planning-cpm",
        "ch": "it3180-ch-04",
        "tp": "it3180-tp-project-planning",
        "slide": ("it3180-mat-017", 23),
        "title": "Lập kế hoạch, WBS, Gantt & PERT/CPM",
        "patterns": [
            r"\bwbs\b|cấu trúc phân cấp công việc|work breakdown",
            r"đường găng|đường trọng yếu|critical path|\bcpm\b|\bpert\b",
            r"forward pass|backward pass",
            r"\blft\b|\blst\b|\best\b|\beft\b|thời gian muộn nhất|bắt đầu sớm",
            r"gantt",
            r"trì hoãn \d+ ngày|thời lượng của hoạt động",
            r"slack|float|dự trữ thời gian",
            r"work package|gói công việc",
            r"ước lượng|cocomo|function point|effort",
        ],
        "principle": "WBS phân rã phạm vi dự án thành các sản phẩm bàn giao; cấp chi tiết thấp nhất là Work Package (gói công việc). Trong PERT/CPM (slide C4.3 tr. 23), cần đồ thị mạng (Network diagram) và ước lượng thời lượng công việc: duyệt xuôi (Forward Pass) tính EST/EFT, duyệt ngược (Backward Pass) tính LST/LFT; đường găng (Critical Path) là đường có tổng thời lượng dài nhất (slack = 0) quyết định thời gian tối thiểu hoàn thành dự án.",
        "h1": "Ôn lại Chương 4 (C4.3): WBS và phương pháp đường găng PERT/CPM.",
        "h2": "Ghi nhớ: Forward Pass → EST/EFT; Backward Pass → LST/LFT (LFT = Latest Finish Time = thời điểm kết thúc muộn nhất không làm trễ dự án); đường găng có tổng thời lượng dài nhất.",
        "h3": "Khi một công việc bị trễ $d$ ngày, hãy so sánh $d$ với thời gian dự trữ (float/slack = $LST - EST = LFT - EFT$) của đường đi qua nó so với đường găng.",
        "pitfalls": [
            "Nhầm đường găng là đường *ngắn nhất* (thực tế là đường *dài nhất* từ đầu đến cuối mạng).",
            "Nhầm LST (Latest Start) với LFT (Latest Finish), hoặc Forward Pass với Backward Pass.",
        ],
        "takeaway": "WBS dừng ở Work Package; CPM dùng Forward Pass (EST/EFT) và Backward Pass (LST/LFT) để tìm đường găng (dài nhất, slack = 0).",
        "tags": ["wbs", "pert-cpm", "duong-gang", "c4"],
    },
    {
        "key": "c4-risk",
        "ch": "it3180-ch-04",
        "tp": "it3180-tp-risk-management",
        "slide": ("it3180-mat-018", 5),
        "title": "Quản lý rủi ro dự án phần mềm",
        "patterns": [
            r"rủi ro|risk",
            r"mitigat|giảm thiểu|dự phòng|contingency",
        ],
        "principle": "Theo slide C4.4, rủi ro phần mềm là sự kiện/điều kiện bất định có thể xảy ra và tác động tiêu cực tới tiến độ, chi phí hoặc chất lượng dự án — không thể loại bỏ hoàn toàn nhưng **có thể nhận diện, đánh giá và quản lý/giảm thiểu** (Risk Identification → Analysis/Prioritization → Planning/Mitigation → Monitoring).",
        "h1": "Xem lại Chương 4 (C4.4): bản chất và quy trình quản lý rủi ro phần mềm.",
        "h2": "Rủi ro được đánh giá qua hai chiều: xác suất xảy ra (probability) và mức độ tác động (impact), nhằm lập phương án phòng ngừa/ứng phó.",
        "h3": "Cảnh giác với phương án khẳng định rủi ro 'có thể loại bỏ hoàn toàn' — trong QLDA ta quản lý/giảm thiểu/chuyển giao/chấp nhận rủi ro.",
        "pitfalls": [
            "Nhầm 'có thể quản lý được' với 'có thể loại bỏ hoàn toàn 100%'.",
            "Bỏ qua rủi ro khi không có phản hồi từ khách hàng (dễ dẫn tới sai yêu cầu nghiêm trọng).",
        ],
        "takeaway": "Rủi ro là yếu tố bất định ảnh hưởng dự án; không thể triệt tiêu tuyệt đối nhưng quản lý được qua nhận diện, phân tích, lập kế hoạch và giám sát.",
        "tags": ["rui-ro", "quan-ly-du-an", "c4"],
    },
    # --- CH 5: SCM & Version Control ---
    {
        "key": "c5-git-version",
        "ch": "it3180-ch-05",
        "tp": "it3180-tp-version-control",
        "slide": ("it3180-mat-022", 16),
        "title": "Quản lý phiên bản, Git & SemVer",
        "patterns": [
            r"\bgit\b",
            r"\.gitignore",
            r"branch|nhánh",
            r"commit|merge|rebase|checkout|pull|push|fetch|clone|staging|stash|diff",
            r"major\.minor|semver|đánh số phiên bản|versioning",
            r"quản lý phiên bản|version control",
            r"ci/cd|continuous integration",
            r"xây dựng hệ thống|system building",
            r"new-email",
            r"không tồn tại thì tạo nhánh mới",
        ],
        "principle": "Quản lý phiên bản (Version Control, slide C5.3–C5.4) ghi nhận lịch sử thay đổi các tệp/tạo tác cấu hình. Quy trình Git cơ bản: `git add` (staging) → `git commit` (lưu vào local repo) → `git push` (đẩy lên remote); `git pull = git fetch + git merge`; `git checkout -b <branch>` tạo và chuyển nhánh mới; `git log -p` xem lịch sử kèm patch diff; `git status` kiểm tra trạng thái working tree/staging; `.gitignore` loại trừ tệp build/tạm/log. Quy ước `major.minor.build.revision` tăng `major` khi có thay đổi lớn/phá vỡ tương thích API.",
        "h1": "Ôn lại Chương 5 (C5.3–C5.4): các lệnh Git cốt lõi, mô hình nhánh và quy ước đánh số phiên bản.",
        "h2": "Phân biệt rõ vùng làm việc trong Git (Working Directory → Staging Area → Local Repo → Remote Repo) và tác dụng cờ lệnh (`-p`, `-b`, `status`, `pull`).",
        "h3": "Loại các lệnh sai cú pháp (như `-new`, `git branch -move`) hoặc đảo ngược thứ tự `add → commit → push`.",
        "pitfalls": [
            "Nhầm `git pull` (`fetch + merge`) với `git fetch` (chỉ tải dữ liệu chưa trộn) hoặc `add + commit`.",
            "Nhầm `git branch <name>` (chỉ tạo nhánh) với `git checkout -b <name>` (tạo và chuyển sang nhánh mới).",
            "Nghĩ `.gitignore` lưu mật khẩu hoặc tự động sửa lỗi cú pháp.",
        ],
        "takeaway": "Nắm vững luồng Git (`add → commit → push`, `pull = fetch + merge`, `checkout -b`, `log -p`, `status`, `.gitignore`) và quy ước phiên bản `major.minor`.",
        "tags": ["git", "version-control", "scm", "c5"],
    },
    {
        "key": "c5-scm-concepts",
        "ch": "it3180-ch-05",
        "tp": "it3180-tp-scm-concepts",
        "slide": ("it3180-mat-019", 8),
        "title": "Khái niệm & Quy trình Quản lý cấu hình (SCM)",
        "patterns": [
            r"quản lý cấu hình|ql cấu hình|\bscm\b|configuration management",
            r"baseline|cấu hình cơ bản|đường cơ sở",
            r"cấu hình pm|thành phần cấu hình|mục cấu hình|configuration item|\bsci",
            r"kiểm soát thay đổi|change control|quản lý thay đổi|kiểm toán cấu hình|configuration audit",
            r"ccb|change control board",
        ],
        "principle": "Quản lý cấu hình phần mềm (SCM, slide C5.1–C5.2) theo dõi và kiểm soát mọi thay đổi của sản phẩm phần mềm xuyên suốt vòng đời. Một cấu hình PM gồm mã nguồn, tài liệu và dữ liệu. 4 hoạt động chính: Nhận dạng cấu hình (CI identification), Kiểm soát thay đổi (Change control — duyệt và ưu tiên thay đổi có kiểm soát qua CCB), Báo cáo trạng thái (Status accounting) và Kiểm toán cấu hình (Audit). Baseline là mốc chuẩn đã được rà soát/phê duyệt làm nền tảng phát triển tiếp và chỉ thay đổi qua quy trình kiểm soát chính thức.",
        "h1": "Ôn lại Chương 5 (C5.1–C5.2): mục tiêu, các mục cấu hình (CI), Baseline và quy trình kiểm soát thay đổi SCM.",
        "h2": "Phân biệt 4 hoạt động SCM (nhận dạng, kiểm soát thay đổi, báo cáo trạng thái, kiểm toán) và tách bạch SCM với quản lý rủi ro/nhân sự (thuộc Chương 4).",
        "h3": "Baseline KHÔNG cho phép tự ý sửa trực tiếp mà phải thông qua rà soát và phê duyệt chính thức.",
        "pitfalls": [
            "Nhầm Quản lý rủi ro là nhiệm vụ cốt lõi của SCM (thực chất thuộc Quản lý dự án C4).",
            "Cho rằng chỉ mã nguồn mới là mục cấu hình — thực tế còn gồm tài liệu yêu cầu, thiết kế, kịch bản kiểm thử và dữ liệu.",
        ],
        "takeaway": "SCM kiểm soát thay đổi và phiên bản của mọi mục cấu hình (mã, tài liệu, dữ liệu) dựa trên Baseline và quy trình phê duyệt chính thức.",
        "tags": ["scm", "baseline", "change-control", "c5"],
    },
    # --- CH 6: Requirements Engineering & Modeling ---
    {
        "key": "c6-use-case",
        "ch": "it3180-ch-06",
        "tp": "it3180-tp-use-case-modeling",
        "slide": ("it3180-mat-026", 10),
        "title": "Biểu đồ Use Case (UML 2.0)",
        "patterns": [
            r"use\s*case|ca sử dụng|usecase",
            r"«include»|“include”|\"include\"|<<include>>",
            r"«extend»|“extend”|\"extend\"|<<extend>>",
            r"mother cooks dinner",
            r"actor|tác nhân",
            r"kế thừa.*(ca sử dụng|use\s*case|từ\s*b)",
            r"quan hệ giao tiếp với [xyz]",
            r"mở rộng [xyz]",
            r"mô tả chính xác về biểu đồ uml|biểu đồ uml dưới đây.*giao tiếp|biểu đồ uml dưới đây.*kế thừa|given the uml use case|given the uml diagram",
        ],
        "principle": "Theo chuẩn UML 2.0 (slide C6.4–C6.8): Use Case mô tả tập kịch bản chức năng hệ thống dưới góc nhìn của Actor. Quan hệ `A «include» B` (mũi tên nét đứt từ A→B): hành vi của B **luôn luôn** được chèn vào A; A **không thể** hoàn tất nếu thiếu B. Quan hệ `Z «extend» X` (mũi tên từ Z→X): Z là hành vi **tùy chọn/có điều kiện**, có thể được chèn hoặc không vào X tại extension point. Kế thừa (`C ▷ B` hoặc `Y ▷ X`): actor con C thừa hưởng mọi quan hệ giao tiếp của actor cha B; use case con Y thừa hưởng quan hệ giao tiếp/hành vi của use case cha X (chiều ngược lại KHÔNG đúng!).",
        "h1": "Ôn lại chuẩn UML 2.0 cho Use Case trong Chương 6 (C6.4–C6.8): chiều mũi tên `«include»`, `«extend»` và kế thừa (Generalization).",
        "h2": "Kiểm tra hướng mũi tên cẩn thận: `A --«include»--> B` nghĩa là A bắt buộc gọi B; `Z --«extend»--> X` nghĩa là Z tùy chọn mở rộng X; `Con ──▷ Cha` nghĩa là Con kế thừa mọi liên kết của Cha (Cha không kế thừa của Con).",
        "h3": "Với câu tổ hợp phát biểu (1, 2, 3...), kiểm tra từng mệnh đề độc lập: gạch bỏ ngay mệnh đề đảo chiều kế thừa hoặc nhầm 'luôn gọi' (include) với 'có thể gọi' (extend).",
        "pitfalls": [
            "Đảo chiều mũi tên `«extend»` (mũi tên hướng từ use case *mở rộng* về use case *cơ sở*, ngược chiều với `«include»`).",
            "Suy luận sai chiều kế thừa: từ `B` là cha của `C`, `C` dùng được use case của `B`, nhưng `B` KHÔNG tự động dùng được use case riêng của `C`.",
            "Nhầm bội số/tính đồng thời giữa các actor khi giao tiếp với một use case.",
        ],
        "takeaway": "UML2 Use Case: `A «include» B` = bắt buộc chèn B vào A; `Z «extend» X` = tùy chọn chèn Z vào X; kế thừa truyền liên kết từ Cha xuống Con.",
        "tags": ["use-case", "uml2", "include-extend", "c6"],
    },
    {
        "key": "c6-activity-dfd-erd-class",
        "ch": "it3180-ch-06",
        "tp": "it3180-tp-activity-dfd-modeling",
        "slide": ("it3180-mat-027", 8),
        "title": "Mô hình hóa: DFD, ERD, Activity, Sequence & Class",
        "patterns": [
            r"\bdfd\b|luồng dữ liệu",
            r"\berd\b|entity-relationship|thực thể.*liên kết",
            r"sơ đồ hoạt động|activity diagram|fork|join|hành động đồng thời",
            r"sequence diagram|biểu đồ tuần tự|trình tự",
            r"biểu đồ giao tiếp|communication diagram",
            r"state.*diagram|máy trạng thái|\bfsm\b|petri",
            r"kho dữ liệu|data store",
            r"đặc tả hình thức",
            r"aggregation|composition|kết tập|thành phần",
            r"author và computer|bức tranh bao gồm nhiều hình|leasing contract|thể hiện của lớp b|hệ thống đặt hàng.*mua sắm",
            r"mối quan hệ giữa các lớp",
        ],
        "principle": "Trong mô hình hóa hệ thống (C6.4–C6.6): DFD mô tả luồng dữ liệu qua 4 thành phần (tác nhân ngoài, tiến trình, kho dữ liệu, luồng dữ liệu) và *không* mô tả thứ tự đồng bộ/điều khiển chi tiết. Activity Diagram dùng thanh Fork/Join cho luồng song song. Sequence Diagram nhấn mạnh *thứ tự thời gian* gửi thông điệp; Communication Diagram nhấn mạnh *cấu trúc liên kết* giữa đối tượng. Trong Class Diagram, Aggregation (◇ rỗng — whole-part lỏng, phần tử sống độc lập) khác Composition (◆ đặc — vòng đời phần tử gắn chặt với toàn thể).",
        "h1": "Xác định đúng loại mô hình đang hỏi (DFD, ERD, Activity, Sequence/Communication hay Class Diagram) trong Chương 6.",
        "h2": "Nhớ ký hiệu & bản chất: DFD (dữ liệu, không thể hiện đồng bộ); Fork/Join (song song); Aggregation ◇ (sống độc lập) vs Composition ◆ (xóa cha xóa con); bội số `1..*` đọc từ lớp nguồn sang lớp đích.",
        "h3": "Đối chiếu từng ký hiệu đầu mũi tên (hình thoi rỗng/đặc, tam giác rỗng tổng quát hóa, mũi tên điều hướng) với ngữ cảnh thực tế của đề bài.",
        "pitfalls": [
            "Nhầm Aggregation (hình thoi trắng — quan hệ yếu) với Composition (hình thoi đen — ràng buộc vòng đời mạnh).",
            "Đọc ngược bội số (multiplicity) trên cạnh liên kết giữa hai lớp.",
            "Cho rằng DFD mô tả được đồng bộ hóa/luồng điều khiển rẽ nhánh phức tạp (vai trò đó thuộc Activity/State/Sequence).",
        ],
        "takeaway": "Mỗi biểu đồ phục vụ một góc nhìn: DFD (luồng dữ liệu), Activity (luồng công việc/song song), Sequence (thời gian thông điệp), Class (cấu trúc & Aggregation/Composition).",
        "tags": ["uml", "dfd", "class-diagram", "activity-diagram", "c6"],
    },
    {
        "key": "c6-requirements-basics",
        "ch": "it3180-ch-06",
        "tp": "it3180-tp-requirements-basics",
        "slide": ("it3180-mat-023", 10),
        "title": "Kỹ nghệ yêu cầu: FR, NFR & Quy trình RE",
        "patterns": [
            r"yêu cầu chức năng|functional requirement",
            r"yêu cầu phi chức năng|non-functional requirement",
            r"kỹ nghệ yêu cầu|requirements engineering",
            r"phân tích yêu cầu|phát hiện yêu cầu|elicitation|khám phá yêu cầu",
            r"đặc tả yêu cầu|\bsrs\b",
            r"quản lý thay đổi yêu cầu",
            r"yêu cầu phần mềm",
            r"độ trễ và thông lượng|hiệu suất trong giờ cao điểm",
            r"quan điểm của người phát triển",
            r"tính sẵn có.*độ tin cậy|tính khả chuyển",
            r"requirement activity",
        ],
        "principle": "Theo slide C6.1–C6.2, yêu cầu phần mềm gồm Yêu cầu chức năng (FR — hệ thống *làm gì*) và Yêu cầu phi chức năng (NFR — hệ thống *tốt/ràng buộc ra sao*: hiệu năng/độ trễ/thông lượng, bảo mật, độ tin cậy, khả dụng, khả năng bảo trì, khả chuyển). Quy trình RE gồm: Nghiên cứu khả thi / Khám phá (Elicitation) → Phân tích & thương lượng (Analysis) → Đặc tả (Specification) → Thẩm định (Validation) → Quản lý yêu cầu (Management). Thiết kế (Design) thuộc pha sau, *không* nằm trong RE.",
        "h1": "Ôn lại Chương 6 (C6.1–C6.2): phân biệt yêu cầu chức năng (FR) vs phi chức năng (NFR) và các bước của quy trình RE.",
        "h2": "Mọi thuộc tính chất lượng như bảo trì, khả chuyển, tin cậy, độ trễ, thông lượng, sẵn sàng đều là NFR (không phải FR).",
        "h3": "Tách rõ hoạt động của pha yêu cầu (tìm hiểu *hệ thống cần làm gì*, vấn đề hiện tại) khỏi pha thiết kế/lập trình (*làm như thế nào*).",
        "pitfalls": [
            "Nhầm tính khả chuyển, khả năng bảo trì, tính đúng đắn là yêu cầu chức năng (thực chất là NFR).",
            "Xếp Thiết kế (Design) hoặc lập trình vào nội dung của kỹ nghệ yêu cầu.",
        ],
        "takeaway": "FR mô tả chức năng (What); NFR mô tả chất lượng & ràng buộc (How well). Quy trình RE: Elicitation → Analysis → Specification → Validation → Management.",
        "tags": ["yeu-cau-phan-mem", "fr-nfr", "c6"],
    },
    # --- CH 7: Software Design & UI Design ---
    {
        "key": "c7-ui-design",
        "ch": "it3180-ch-07",
        "tp": "it3180-tp-ui-design",
        "slide": ("it3180-mat-036", 8),
        "title": "Thiết kế giao diện người dùng (UI) & Mẫu thử",
        "patterns": [
            r"giao diện người dùng|user interface|\bui\b|\bux\b",
            r"lỗi giao diện",
            r"mẫu thử giao diện|vẽ tay trên giấy|wireframe|prototype.*banking|màn hình tĩnh",
            r"bối cảnh sử dụng|context of use|quan sát người dùng",
            r"phân tích nhiệm vụ|task analysis",
            r"ít gây bất ngờ|least surprise|nhất quán|consistency|nhạy cảm với ngữ cảnh",
            r"tính dùng được|usability",
            r"điều hướng|navigation",
            r"độ tin cậy cao|độ tin cậy thấp|low-fidelity|high-fidelity",
        ],
        "principle": "Quy trình thiết kế UI (slide C7.5–C7.8): Xác định bối cảnh sử dụng (quan sát môi trường/người dùng) → Phân tích nhiệm vụ → Thiết kế nội dung/bố cục & điều hướng → Tạo mẫu thử (Low-fidelity/vẽ tay giấy để thử ý tưởng nhanh; High-fidelity gần sản phẩm thật) → Đánh giá lặp. Các nguyên tắc UI quan trọng: ít gây bất ngờ (biểu tượng/hành vi khớp kỳ vọng quen thuộc), nhất quán, nhạy cảm ngữ cảnh, phản hồi kịp thời và phục hồi lỗi.",
        "h1": "Ôn lại Chương 7 (C7.5–C7.8): quy trình thiết kế UI, phân loại mẫu thử (low/high-fidelity) và các nguyên tắc thiết kế giao diện.",
        "h2": "Đối chiếu tình huống: quan sát thực địa → bối cảnh sử dụng; tổng hợp việc người dùng cần làm → phân tích nhiệm vụ; phác thảo giấy → low-fidelity; màn hình tĩnh duyệt bố cục → mẫu thử giao diện.",
        "h3": "Với lỗi giao diện, phân biệt 'ít gây bất ngờ' (dùng sai ẩn dụ quen thuộc, vd: icon loa cho ngữ pháp), 'nhất quán' (kiểu dáng/nhãn đồng nhất) và 'nhạy cảm ngữ cảnh' (thông báo phù hợp người dùng/tình huống).",
        "pitfalls": [
            "Nhầm mẫu thử vẽ tay (low-fidelity, chi phí thấp, kiểm chứng nhanh luồng) với mẫu thử tương tác độ trung thực cao (high-fidelity).",
            "Lẫn lộn giữa thiếu phản hồi (feedback), thiếu khả năng gợi ý thao tác (affordance) và vi phạm nguyên tắc ít gây bất ngờ.",
        ],
        "takeaway": "Thiết kế UI xuất phát từ bối cảnh sử dụng & phân tích nhiệm vụ, kiểm chứng sớm bằng mẫu thử (low→high fidelity) và tuân thủ nhất quán, ít bất ngờ, phản hồi rõ.",
        "tags": ["thiet-ke-ui", "prototype", "usability", "c7"],
    },
    {
        "key": "c7-architecture",
        "ch": "it3180-ch-07",
        "tp": "it3180-tp-architecture-design",
        "slide": ("it3180-mat-034", 7),
        "title": "Thiết kế kiến trúc & Thiết kế chi tiết",
        "patterns": [
            r"kiến trúc|architectur",
            r"\bmvc\b|model-view-controller|client-server|phân lớp|layered|đường ống|pipe.*filter|repository|dữ liệu làm trung tâm|gọi và trả về|microservices|event-driven",
            r"thiết kế chi tiết|detailed design",
            r"thiết kế cấu trúc|structured design|biểu đồ cấu trúc|structure chart",
            r"thiết kế hướng đối tượng|object-oriented design|trao đổi thông báo",
            r"bức tranh hoàn chỉnh của phần mềm",
            r"khái niệm về thiết kế phần mềm|giai đoạn thiết kế phần mềm|thiết kế phần mềm là",
        ],
        "principle": "Thiết kế phần mềm (slide C7.1, C7.3) chuyển hóa đặc tả yêu cầu thành giải pháp/mô hình kỹ thuật gồm kiến trúc, dữ liệu, giao diện và thiết kế chi tiết thành phần. Các kiểu kiến trúc kinh điển: Lấy dữ liệu làm trung tâm / Repository (nhiều module độc lập dùng chung 1 kho dữ liệu), Phân lớp / Layered (như hệ điều hành), Luồng dữ liệu / Pipe-and-Filter (xử lý tuần tự qua các bộ lọc), Gọi và trả về (Call-and-Return), MVC.",
        "h1": "Ôn lại Chương 7 (C7.1 & C7.3): vai trò của thiết kế kiến trúc/chi tiết và các kiểu kiến trúc phần mềm phổ biến.",
        "h2": "Nhận diện dấu hiệu kiểu kiến trúc: chia sẻ 1 kho dữ liệu → Data-centered/Repository; xếp tầng dịch vụ → Layered; biến đổi luồng qua các bước nối tiếp → Pipe-and-Filter.",
        "h3": "Phân biệt thiết kế hướng cấu trúc (phân rã hàm/thủ tục, Structure Chart) với thiết kế hướng đối tượng (đóng gói lớp/đối tượng, giao tiếp bằng trao đổi thông điệp).",
        "pitfalls": [
            "Nhầm giai đoạn thiết kế (xây dựng *giải pháp*) với phân tích yêu cầu (tìm *vấn đề*) hay kiểm thử (*thẩm định*).",
            "Nhầm kiến trúc Pipe-and-Filter với kiến trúc phân lớp (Layered).",
        ],
        "takeaway": "Kiến trúc quyết định cấu trúc tổng thể (Repository, Layered, Pipe-and-Filter, MVC...); thiết kế chi tiết đặc tả lớp, thuật toán, CSDL và giao diện.",
        "tags": ["kien-truc-phan-mem", "thiet-ke", "c7"],
    },
    {
        "key": "c7-design-concepts",
        "ch": "it3180-ch-07",
        "tp": "it3180-tp-design-concepts",
        "slide": ("it3180-mat-033", 6),
        "title": "Nguyên lý thiết kế: Cohesion, Coupling, SOLID & Smells",
        "patterns": [
            r"cohesion|coupling|gắn kết|kết dính|liên kết|phụ thuộc",
            r"separation of concerns|phân tách mối quan tâm",
            r"tính dễ vỡ|fragility|tính cứng nhắc|rigidity|tính bất động|immobility",
            r"solid|nguyên lý mở-đóng|\bocp\b|\bsrp\b|\blsp\b|\bisp\b|\bdip\b|open-closed|single responsibility|liskov|interface segregation|dependency inversion",
            r"modularity|mô-đun hóa|trừu tượng|abstraction|information hiding|che giấu thông tin|encapsulation|đóng gói",
            r"bluemoon",
            r"design pattern|mẫu thiết kế|singleton|factory|observer|strategy|adapter",
        ],
        "principle": "Thiết kế tốt hướng tới **High Cohesion** (gắn kết nội bộ cao — mỗi module tập trung 1 trách nhiệm) và **Low Coupling** (liên kết giữa các module thấp — giảm phụ thuộc chéo), áp dụng Separation of Concerns, trừu tượng hóa, che giấu thông tin và SOLID (OCP: mở cho mở rộng, đóng cho sửa đổi). Thiết kế kém biểu hiện qua: Cứng nhắc (Rigidity — khó sửa), Dễ vỡ (Fragility — sửa 1 chỗ gây lỗi chỗ không liên quan), Bất động (Immobility — khó tái sử dụng).",
        "h1": "Ôn lại Chương 7 (C7.2): Cohesion vs Coupling, Separation of Concerns, SOLID và dấu hiệu thiết kế xấu (Rigidity, Fragility, Immobility).",
        "h2": "Mục tiêu vàng luôn là Cohesion CAO + Coupling THẤP. Sửa 1 nơi làm hỏng nơi khác → Tính dễ vỡ (Fragility); không tách dùng lại được → Tính bất động (Immobility).",
        "h3": "Phân biệt nhanh 5 nguyên lý SOLID: SRP (1 lý do thay đổi), OCP (mở rộng không sửa mã cũ), LSP (lớp con thay thế lớp cha), ISP (tách giao diện nhỏ), DIP (phụ thuộc trừu tượng).",
        "pitfalls": [
            "Đảo ngược mục tiêu: chọn Low Cohesion / High Coupling (SAI — luôn phải High Cohesion, Low Coupling).",
            "Nhầm Fragility (sửa gây lỗi dây chuyền) với Immobility (không tái sử dụng được).",
        ],
        "takeaway": "Thiết kế bền vững = High Cohesion + Low Coupling + Separation of Concerns + SOLID (tránh Rigidity, Fragility, Immobility).",
        "tags": ["cohesion-coupling", "solid", "nguyen-ly-thiet-ke", "c7"],
    },
    # --- CH 8: Software Construction & Refactoring ---
    {
        "key": "c8-refactoring",
        "ch": "it3180-ch-08",
        "tp": "it3180-tp-refactoring",
        "slide": ("it3180-mat-042", 5),
        "title": "Tái cấu trúc mã nguồn (Refactoring) & Code Review",
        "patterns": [
            r"refactor|tái cấu trúc",
            r"cải thiện mã nguồn mà không.*thêm chức năng|không.*hành vi bên ngoài",
            r"code smell|mùi mã|duplicate code|long method|technical debt|nợ kỹ thuật",
            r"rá soát mã|rà soát mã|code review|xem xét lại bởi một người",
        ],
        "principle": "Tái cấu trúc mã nguồn (Refactoring, slide C8.3) là quá trình cải thiện cấu trúc bên trong của mã (dễ đọc, giảm trùng lặp, dễ bảo trì) **mà KHÔNG làm thay đổi hành vi chức năng bên ngoài** của phần mềm (được bảo chứng bằng bộ kiểm thử tự động). Rà soát mã nguồn (Code Review) là hoạt động kiểm tra mã/thiết kế bởi người khác (không phải tác giả) nhằm phát hiện sớm lỗi và nâng chất lượng mã.",
        "h1": "Ôn lại Chương 8 (C8.3): định nghĩa Refactoring và mục tiêu của rà soát mã nguồn (Code Review).",
        "h2": "Tiêu chí bất biến của Refactoring: thay đổi *cấu trúc bên trong*, giữ nguyên *hành vi bên ngoài* (không thêm tính năng mới).",
        "h3": "Loại ngay các phương án khẳng định Refactoring dùng để thay đổi/bổ sung chức năng người dùng hoặc thay thế hoàn toàn kiểm thử.",
        "pitfalls": [
            "Nhầm Refactoring với thêm tính năng mới hoặc viết lại toàn bộ hành vi chương trình.",
            "Nhầm Code Review (kiểm tra tĩnh do người khác thực hiện) với Unit Testing hay Debugging.",
        ],
        "takeaway": "Refactoring cải thiện cấu trúc nội bộ mà giữ nguyên hành vi bên ngoài; Code Review giúp phát hiện lỗi sớm qua đánh giá chéo.",
        "tags": ["refactoring", "code-review", "c8"],
    },
    {
        "key": "c8-construction-style",
        "ch": "it3180-ch-08",
        "tp": "it3180-tp-construction-style",
        "slide": ("it3180-mat-041", 5),
        "title": "Xây dựng phần mềm & Phong cách lập trình",
        "patterns": [
            r"phong cách lập trình|coding style|coding convention|quy ước mã|programming style",
            r"tài liệu nội bộ|chú thích|comment",
            r"đặt tên|naming|indent|thụt lề",
            r"xây dựng phần mềm|software construction|defensive programming|lập trình phòng thủ",
            r"debug|gỡ lỗi",
            r"magic number|biến toàn cục|global variable|hard-cod",
        ],
        "principle": "Xây dựng phần mềm & phong cách lập trình tốt (slide C8.1–C8.2) giúp mã dễ đọc, dễ hiểu, dễ gỡ lỗi và bảo trì nhờ đặt tên gợi nhớ nhất quán, thụt lề rõ ràng, tách hàm đơn nhiệm, hạn chế số ma thuật/biến toàn cục và viết chú thích giải thích *tại sao* (không chú thích thừa cho từng dòng lệnh hiển nhiên). Tài liệu nội bộ gồm chính mã nguồn sạch và các chú thích bên trong mã.",
        "h1": "Xem lại Chương 8 (C8.1–C8.2): quy tắc phong cách lập trình sạch và tài liệu nội bộ mã nguồn.",
        "h2": "Mục tiêu chính của coding style là khả năng đọc hiểu & bảo trì cho cả nhóm, không phải viết chú thích máy móc cho mọi dòng code.",
        "h3": "Phân biệt tài liệu nội bộ (comments/docstrings ngay trong mã) với tài liệu bên ngoài (SRS, SDD, hướng dẫn sử dụng).",
        "pitfalls": [
            "Nghĩ viết chú thích cho *từng dòng lệnh* là tốt (thực tế gây nhiễu và dễ lỗi thời khi sửa mã).",
            "Cho rằng phong cách lập trình giúp CPU chạy nhanh hơn (chủ yếu giúp *con người* đọc và bảo trì dễ hơn).",
        ],
        "takeaway": "Coding style tốt giúp mã dễ đọc/debug/bảo trì: đặt tên rõ nghĩa, hàm gọn đơn nhiệm, chú thích có chọn lọc giải thích lý do.",
        "tags": ["coding-style", "xay-dung-phan-mem", "c8"],
    },
    # --- CH 9: SQA, Testing & Maintenance ---
    {
        "key": "c9-whitebox",
        "ch": "it3180-ch-09",
        "tp": "it3180-tp-whitebox-testing",
        "slide": ("it3180-mat-045", 6),
        "title": "Kiểm thử hộp trắng (White-box, CFG & Bao phủ)",
        "patterns": [
            r"hộp trắng|white[\s-]?box",
            r"\bcfg\b|đồ thị luồng điều khiển|control flow",
            r"cyclomatic|độ phức tạp chu trình|mccabe|v\(g\)",
            r"bao phủ|coverage|statement coverage|branch coverage|path coverage|bao phủ câu lệnh|bao phủ nhánh|bao phủ đường dẫn",
            r"xác thực mã nguồn",
            r"đoạn mã|if\s*\(|while\s*\(",
        ],
        "principle": "Kiểm thử hộp trắng (White-box, slide C9.2–C9.4) thiết kế ca kiểm thử dựa trên cấu trúc bên trong của mã nguồn. Quy trình luồng điều khiển: (1) Vẽ đồ thị CFG → (2) Tính độ phức tạp Cyclomatic $V(G) = E - N + 2 = P + 1$ → (3) Xác định các đường dẫn độc lập / tiêu chí bao phủ (câu lệnh ⊂ nhánh/quyết định ⊂ đường dẫn) → (4) Sinh dữ liệu kiểm thử.",
        "h1": "Ôn lại Chương 9 (C9.2–C9.4): kiểm thử hộp trắng, đồ thị luồng điều khiển CFG và mức độ bao phủ.",
        "h2": "Nhớ hệ phân cấp bao phủ: Bao phủ câu lệnh (yếu nhất) → Bao phủ nhánh/quyết định → Bao phủ điều kiện → Bao phủ đường dẫn (mạnh nhất), và công thức $V(G) = E - N + 2 = P + 1$.",
        "h3": "Luôn bắt đầu bài toán luồng điều khiển bằng việc chuyển mã nguồn thành CFG trước khi chọn đường đi và sinh test case.",
        "pitfalls": [
            "Nhầm kiểm thử hộp trắng (dựa vào mã nguồn) với kiểm thử hộp đen (dựa vào đặc tả đầu vào/đầu ra).",
            "Cho rằng 100% bao phủ câu lệnh đảm bảo phát hiện mọi lỗi nhánh hoặc lỗi thiếu logic (hoặc không thể đi qua mã chết/unreachable code).",
        ],
        "takeaway": "White-box kiểm tra dựa trên mã nguồn: vẽ CFG → xác định $V(G)$ / tiêu chí bao phủ (statement → branch → path) → tạo bộ test case.",
        "tags": ["white-box", "cfg", "kiem-thu", "c9"],
    },
    {
        "key": "c9-blackbox",
        "ch": "it3180-ch-09",
        "tp": "it3180-tp-blackbox-testing",
        "slide": ("it3180-mat-048", 5),
        "title": "Kiểm thử hộp đen (Black-box, EP & BVA)",
        "patterns": [
            r"hộp đen|black[\s-]?box",
            r"phân vùng tương đương|phân hoạch tương đương|equivalence partition",
            r"giá trị biên|boundary value|\bbva\b",
            r"bảng quyết định|decision table",
            r"chuyển đổi trạng thái|state transition",
            r"hộp xám|gray[\s-]?box",
        ],
        "principle": "Kiểm thử hộp đen (Black-box, slide C9.5–C9.6) đánh giá chức năng phần mềm qua giao diện đầu vào/đầu ra dựa trên đặc tả yêu cầu mà *không* cần đọc mã nguồn. Các kỹ thuật chính: Phân hoạch tương đương (EP — chia miền nhập thành lớp hợp lệ/không hợp lệ), Phân tích giá trị biên (BVA — tập trung sát ranh giới `min-1, min, min+1, max-1, max, max+1` nơi lỗi hay xảy ra nhất), Bảng quyết định (Decision Table) và Chuyển trạng thái.",
        "h1": "Ôn lại Chương 9 (C9.5): các kỹ thuật kiểm thử hộp đen không phụ thuộc mã nguồn.",
        "h2": "EP chọn đại diện cho mỗi lớp tương đương; BVA kiểm tra ngay tại và sát hai đầu biên hợp lệ/không hợp lệ; Decision Table xử lý tổ hợp điều kiện.",
        "h3": "Loại các kỹ thuật cần truy cập mã nguồn (CFG, bao phủ câu lệnh/nhánh — thuộc hộp trắng).",
        "pitfalls": [
            "Quên kiểm tra cả phân vùng *không hợp lệ* khi áp dụng EP.",
            "Nhầm BVA với EP hoặc quên giá trị ngoài biên (`min-1`, `max+1`).",
        ],
        "takeaway": "Black-box kiểm thử theo đặc tả input/output với EP (lớp tương đương), BVA (giá trị biên) và Decision Table.",
        "tags": ["black-box", "ep-bva", "kiem-thu", "c9"],
    },
    {
        "key": "c9-maintenance",
        "ch": "it3180-ch-09",
        "tp": "it3180-tp-maintenance",
        "slide": ("it3180-mat-051", 6),
        "title": "Bảo trì & Tiến hóa phần mềm",
        "patterns": [
            r"bảo trì|maintenance|tiến hóa phần mềm|software evolution",
            r"corrective|adaptive|perfective|preventive|hiệu chỉnh|thích ứng|hoàn thiện|phòng ngừa",
            r"legacy|di sản|luật lehman",
        ],
        "principle": "Theo slide C9.8, bảo trì phần mềm (thường chiếm tỷ trọng chi phí lớn nhất trong vòng đời) gồm 4 loại chính: Sửa lỗi (Corrective — khắc phục lỗi phát sinh sau bàn giao), Thích ứng (Adaptive — cập nhật theo môi trường/HĐH/phần cứng mới), Hoàn thiện (Perfective — bổ sung/cải tiến chức năng & hiệu năng theo yêu cầu mới) và Phòng ngừa (Preventive — tái cấu trúc để ngăn lỗi tương lai & dễ bảo trì hơn).",
        "h1": "Ôn lại Chương 9 (C9.8): 4 loại hình bảo trì phần mềm.",
        "h2": "Khớp mục đích thay đổi: sửa bug → Corrective; đổi môi trường/HĐH → Adaptive; thêm/tối ưu tính năng → Perfective; ngăn lỗi & giảm nợ kỹ thuật → Preventive.",
        "h3": "Chú ý phân biệt giữa Adaptive (thay đổi *môi trường bên ngoài*) và Perfective (thay đổi *nhu cầu tính năng/hiệu năng người dùng*).",
        "pitfalls": [
            "Nhầm Adaptive (chuyển HĐH/nền tảng) với Perfective (nâng cấp chức năng theo yêu cầu khách hàng).",
            "Đánh giá thấp tỷ trọng chi phí bảo trì so với phát triển ban đầu.",
        ],
        "takeaway": "4 loại bảo trì: Corrective (sửa lỗi), Adaptive (thích ứng môi trường), Perfective (hoàn thiện tính năng), Preventive (phòng ngừa).",
        "tags": ["bao-tri", "maintenance", "c9"],
    },
    {
        "key": "c9-sqa-vv-levels",
        "ch": "it3180-ch-09",
        "tp": "it3180-tp-sqa-concepts",
        "slide": ("it3180-mat-044", 7),
        "title": "SQA, Verification vs Validation & Mức độ kiểm thử",
        "patterns": [
            r"verification|validation|xác minh|kiểm chứng|thẩm định",
            r"kiểm thử hồi quy|regression",
            r"alpha|beta|kiểm thử chấp nhận|acceptance",
            r"thứ tự kiểm thử|mức độ kiểm thử|kiểm thử đơn vị|unit test|tích hợp|integration|system test|kiểm thử hệ thống",
            r"\bsqa\b|đảm bảo chất lượng|quality assurance",
            r"\bbug\b|defect|fault|failure|error|mức độ ưu tiên|priority|severity|nghiêm trọng",
            r"stub|driver|top-down|bottom-up|big bang",
            r"kiểm thử|testing|test case|người kiểm thử",
        ],
        "principle": "Theo slide C9.1 & C9.7: **Verification** (Xác minh) hỏi *'Ta có xây sản phẩm đúng quy cách/kỹ thuật không?'* (`Are we building the product right?`); **Validation** (Kiểm chứng) là quá trình động hỏi *'Ta có xây đúng sản phẩm đáp ứng nhu cầu khách hàng không?'* (`Are we building the right product?`). Thứ tự mức kiểm thử: **Đơn vị (Unit) → Tích hợp (Integration) → Hệ thống (System) → Chấp nhận (Acceptance: Alpha tại phía phát triển, Beta tại môi trường khách hàng)**. Kiểm thử hồi quy (Regression) chạy lại kiểm thử sau khi sửa/thêm mã để đảm bảo không gây lỗi mới. Priority quyết định *sửa bug nào trước*; Severity đo *mức độ ảnh hưởng*.",
        "h1": "Ôn lại Chương 9 (C9.1 & C9.7): Verification vs Validation, 4 mức kiểm thử, Alpha/Beta và Regression Testing.",
        "h2": "Ghi nhớ: Unit → Integration → System → Acceptance (Alpha nội bộ, Beta phía khách hàng); Regression kiểm tra lại sau thay đổi; Priority = thứ tự sửa bug trước/sau.",
        "h3": "Phân biệt câu định nghĩa Verification (sản phẩm đúng quy trình/thiết kế) với Validation (đáp ứng yêu cầu thực tế của khách hàng, quá trình động).",
        "pitfalls": [
            "Nhầm Verification với Validation (đọc kỹ xem đề có nhắc 'tuân thủ yêu cầu khách hàng / dynamic process' hay không).",
            "Nhầm Alpha (môi trường nhà phát triển) với Beta (môi trường thực của khách hàng).",
            "Nhầm Severity (mức nghiêm trọng kỹ thuật) với Priority (mức ưu tiên thứ tự xử lý).",
        ],
        "takeaway": "Verification = đúng cách; Validation = đúng sản phẩm khách cần. Thứ tự: Unit → Integration → System → Acceptance (Alpha/Beta); Regression sau mọi thay đổi.",
        "tags": ["sqa", "verification-validation", "kiem-thu", "c9"],
    },
]

CONCEPT_BY_KEY = {c["key"]: c for c in CONCEPTS}

CHAPTER_DEFAULT_CONCEPT = {
    1: "c1-se-components",
    2: "c2-incremental-prototype",
    3: "c3-agile-manifesto",
    4: "c4-pm-processes",
    5: "c5-scm-concepts",
    6: "c6-requirements-basics",
    7: "c7-design-concepts",
    8: "c8-construction-style",
    9: "c9-sqa-vv-levels",
}

# Distractor keyword clues for tailored per-option explanations (never hardcodes A/B/C/D!)
DISTRACTOR_CLUES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bwaterfall\b|thác nước", re.I), "Mô hình thác nước (Waterfall) phát triển tuần tự tuyến tính, phù hợp yêu cầu ổn định và kém linh hoạt khi thay đổi."),
    (re.compile(r"\bspiral\b|xoắn ốc|xoáy ốc", re.I), "Mô hình xoắn ốc (Spiral) xoay quanh đánh giá rủi ro lặp lại ở từng vòng xoắn."),
    (re.compile(r"\brad\b|rapid application", re.I), "Mô hình RAD tối ưu tốc độ nhờ nguyên mẫu & phát triển song song, nhưng dễ thiếu tài liệu chi tiết."),
    (re.compile(r"\bincremental\b|tăng dần|tăng trưởng", re.I), "Mô hình tăng trưởng (Incremental) chia hệ thống thành các phần nhỏ phát triển và bàn giao dần."),
    (re.compile(r"\bthrowaway\b", re.I), "Throwaway Prototype tạo bản mẫu nhanh để làm rõ yêu cầu rồi loại bỏ, xây lại hệ thống chính thức."),
    (re.compile(r"\bevolutionary\b", re.I), "Evolutionary Prototype tiến hóa liên tục bản mẫu ban đầu thành sản phẩm cuối cùng."),
    (re.compile(r"\bproject manager\b", re.I), "Scrum Guide chính thức chỉ có 3 vai trò (Product Owner, Scrum Master, Development Team), không có vai trò Project Manager."),
    (re.compile(r"\bproduct owner\b", re.I), "Product Owner chịu trách nhiệm tối đa hóa giá trị sản phẩm và quản lý thứ tự ưu tiên Product Backlog."),
    (re.compile(r"\bscrum master\b", re.I), "Scrum Master bảo đảm nhóm hiểu/áp dụng đúng Scrum và gỡ bỏ trở ngại, không ra lệnh trực tiếp như PM truyền thống."),
    (re.compile(r"\bverification\b|xác minh", re.I), "Verification (Xác minh) kiểm tra xem sản phẩm có được xây dựng đúng đặc tả/thiết kế kỹ thuật hay không."),
    (re.compile(r"\bvalidation\b|kiểm chứng", re.I), "Validation (Kiểm chứng) là quá trình động đánh giá xem sản phẩm có đáp ứng đúng nhu cầu thực tế của khách hàng hay không."),
    (re.compile(r"hộp trắng|white[\s-]?box", re.I), "Kiểm thử hộp trắng dựa vào cấu trúc bên trong của mã nguồn (CFG, câu lệnh, nhánh, đường dẫn)."),
    (re.compile(r"hộp đen|black[\s-]?box", re.I), "Kiểm thử hộp đen chỉ dựa trên đặc tả đầu vào/đầu ra, không nhìn vào mã nguồn bên trong."),
    (re.compile(r"hồi quy|regression", re.I), "Kiểm thử hồi quy chạy lại các kiểm thử sau thay đổi mã để phát hiện tác dụng phụ ngoài ý muốn."),
    (re.compile(r"\balpha\b", re.I), "Kiểm thử Alpha thực hiện tại môi trường kiểm soát của nhà phát triển trước khi phát hành Beta."),
    (re.compile(r"\bbeta\b", re.I), "Kiểm thử Beta thực hiện bởi người dùng cuối ngay tại môi trường làm việc thực tế của khách hàng."),
    (re.compile(r"mức độ nghiêm trọng|severity", re.I), "Mức độ nghiêm trọng (Severity) phản ánh tác động kỹ thuật/nghiệp vụ của lỗi, không phải thứ tự ưu tiên sửa (Priority)."),
    (re.compile(r"backward pass", re.I), "Backward Pass duyệt ngược từ nút cuối về nút đầu để tính LST và LFT (không phải EST/EFT)."),
    (re.compile(r"\best\b", re.I), "EST (Earliest Start Time) là thời điểm bắt đầu sớm nhất có thể của hoạt động."),
    (re.compile(r"\beft\b", re.I), "EFT (Earliest Finish Time) là thời điểm kết thúc sớm nhất có thể ($EFT = EST + D$)."),
    (re.compile(r"\blst\b", re.I), "LST (Latest Start Time) là thời điểm bắt đầu muộn nhất không làm trễ dự án ($LST = LFT - D$)."),
    (re.compile(r"\blft\b", re.I), "LFT (Latest Finish Time) là thời điểm kết thúc muộn nhất không làm trễ tiến độ chung."),
    (re.compile(r"kiến trúc phân lớp|layered", re.I), "Kiến trúc phân lớp (Layered) tổ chức hệ thống thành các tầng dịch vụ kế tiếp nhau (tầng trên gọi tầng dưới)."),
    (re.compile(r"luồng dữ liệu|đường ống|pipe", re.I), "Kiến trúc luồng dữ liệu (Pipe-and-Filter) xử lý dữ liệu nối tiếp qua các bộ lọc độc lập."),
    (re.compile(r"gọi và trả về|call.?and.?return", re.I), "Kiến trúc gọi và trả về phân rã điều khiển theo phân cấp chương trình chính – chương trình con/đối tượng."),
    (re.compile(r"dữ liệu làm trung tâm|repository", re.I), "Kiến trúc lấy dữ liệu làm trung tâm cho phép nhiều module độc lập truy cập/cập nhật chung một kho dữ liệu."),
    (re.compile(r"tính bất động|immobility", re.I), "Tính bất động (Immobility) mô tả việc khó tách module ra tái sử dụng ở hệ thống khác do phụ thuộc chéo."),
    (re.compile(r"tính cứng nhắc|rigidity", re.I), "Tính cứng nhắc (Rigidity) mô tả việc một thay đổi nhỏ buộc phải sửa dây chuyền rất nhiều nơi."),
    (re.compile(r"coupling quá thấp", re.I), "Trong thiết kế phần mềm, Coupling thấp là mục tiêu *tích cực* (giảm phụ thuộc giữa các module), không phải nguyên nhân gây lỗi lan truyền."),
    (re.compile(r"cohesion quá cao", re.I), "Cohesion cao là mục tiêu *tích cực* (mỗi module tập trung 1 nhiệm vụ rõ ràng), không gom chức năng rời rạc."),
    (re.compile(r"giao diện con cụ thể", re.I), "Phát biểu này mô tả nguyên lý phân tách giao diện (ISP — Interface Segregation Principle), không phải OCP."),
    (re.compile(r"thay thế được các lớp cha", re.I), "Phát biểu này mô tả nguyên lý thay thế Liskov (LSP — Liskov Substitution Principle), không phải OCP."),
    (re.compile(r"không được tái sử dụng cùng nhau", re.I), "Phát biểu này liên quan đến nguyên lý đóng gói tái sử dụng chung (CRP — Common Reuse Principle), không phải OCP."),
    (re.compile(r"quản lý thay đổi|change control", re.I), "Quản lý/kiểm soát thay đổi tập trung đánh giá, phê duyệt và ưu tiên các yêu cầu thay đổi đối với baseline."),
    (re.compile(r"nhận dạng.*cấu hình", re.I), "Nhận dạng mục cấu hình là bước đặt tên, đánh số và xác định các tạo tác đưa vào quản lý cấu hình."),
    (re.compile(r"kiểm toán cấu hình|audit", re.I), "Kiểm toán cấu hình kiểm tra tính đầy đủ, nhất quán của sản phẩm so với baseline và tài liệu."),
    (re.compile(r"quản lý rủi ro", re.I), "Quản lý rủi ro thuộc nhóm kiến thức Quản lý dự án (Chương 4), không phải nhiệm vụ cốt lõi của SCM (Chương 5)."),
    (re.compile(r"git branch ", re.I), "Lệnh `git branch <tên>` chỉ tạo/quản lý tên nhánh chứ không tự động chuyển working tree sang nhánh đó."),
    (re.compile(r"add và commit", re.I), "`git add` và `git commit` dùng để lưu thay đổi cục bộ vào repository, không phải kéo dữ liệu từ remote."),
    (re.compile(r"branch và checkout", re.I), "`branch` và `checkout` dùng để tạo/chuyển nhánh (tương đương `git checkout -b`), không phải `git pull`."),
    (re.compile(r"biến dùng chung|trạng thái hệ thống tập trung", re.I), "Thiết kế hướng đối tượng đóng gói trạng thái bên trong từng đối tượng và tránh chia sẻ biến toàn cục trực tiếp."),
    (re.compile(r"không liên lạc", re.I), "Các đối tượng phải cộng tác với nhau thông qua gửi/nhận thông điệp (message passing) để thực hiện nghiệp vụ."),
    (re.compile(r"chú thích cho từng dòng", re.I), "Chú thích máy móc cho từng dòng lệnh hiển nhiên làm rối mã và khó đồng bộ khi bảo trì."),
    (re.compile(r"làm thêm giờ", re.I), "Agile khuyến khích nhịp độ làm việc bền vững (sustainable pace), không giải quyết quá tải Sprint bằng ép làm thêm giờ."),
    (re.compile(r"phân bố thêm nhiều thành viên", re.I), "Thêm người đột ngột giữa/đầu Sprint tăng chi phí giao tiếp (định luật Brooks) thay vì điều chỉnh phạm vi hợp lý."),
    (re.compile(r"mã nguồn chương trình", re.I), "Chuyển yêu cầu/thiết kế thành mã nguồn là nhiệm vụ của giai đoạn xây dựng/lập trình (Construction), không phải phân tích yêu cầu."),
    (re.compile(r"thẩm định lại tính đúng đắn", re.I), "Thẩm định tính đúng đắn theo yêu cầu ban đầu là vai trò của kiểm thử/thẩm định (V&V), không phải thiết kế."),
    (re.compile(r"nhận biết vấn đề.*yêu cầu", re.I), "Nhận biết vấn đề và nhu cầu người dùng thuộc giai đoạn phân tích yêu cầu (Requirements Engineering)."),
    (re.compile(r"khả năng bảo trì|tính khả chuyển|tính đúng đắn", re.I), "Đây là thuộc tính chất lượng — thuộc nhóm yêu cầu *phi chức năng* (NFR), không phải yêu cầu chức năng (FR)."),
    (re.compile(r"loại bỏ hoàn toàn|không bao giờ có lỗi|thay thế hoàn toàn|luôn thành công", re.I), "Phát biểu mang tính tuyệt đối hóa không thực tế trong kỹ nghệ phần mềm."),
    (re.compile(r"tài liệu đầy đủ|kế hoạch chi tiết hơn", re.I), "Phát biểu này đi ngược lại ưu tiên cốt lõi của Agile Manifesto."),
]


def classify_concept(stem: str, options: list[dict[str, Any]], forced_ch_num: int | None = None) -> dict[str, Any]:
    blob = f"{stem} " + " ".join(o["text"] for o in options)
    # First check patterns inside forced chapter (when mat-076 gives explicit official Chapter heading!)
    if forced_ch_num is not None:
        target_ch = f"it3180-ch-{forced_ch_num:02d}"
        for c in CONCEPTS:
            if c["ch"] != target_ch:
                continue
            for pat in c["patterns"]:
                if re.search(pat, blob, re.I):
                    return c
        return CONCEPT_BY_KEY[CHAPTER_DEFAULT_CONCEPT[forced_ch_num]]

    # Score stem higher than options so distractor words in options don't misclassify
    for c in CONCEPTS:
        for pat in c["patterns"]:
            if re.search(pat, stem, re.I):
                return c
    for c in CONCEPTS:
        for pat in c["patterns"]:
            if re.search(pat, blob, re.I):
                return c
    return CONCEPT_BY_KEY["c1-se-components"]


def estimate_difficulty(stem: str, options: list[dict[str, Any]], qtype: str, has_figure: bool) -> str:
    if qtype == "multiple_choice":
        return "ADVANCED"
    if has_figure and (re.search(r"(?:^|\n)\s*(?:1\.|\[1\])", stem) or len(options) >= 5):
        return "ADVANCED"
    if has_figure or len(stem) >= 220 or re.search(r"tình huống|bluemoon|công ty|trì hoãn|thời lượng|case study|1\..*2\..*3\.", stem, re.I):
        return "STANDARD"
    if re.search(r"là gì|khái niệm|định nghĩa|gồm|ba thành phần|thứ tự|viết tắt|what is|which type|lệnh git (status|checkout|pull)", stem, re.I):
        return "FOUNDATION"
    return "STANDARD"


def sanitize_hint_no_spoiler(hint_text: str, correct_texts: list[str]) -> str:
    """Ensure Hint 1 never leaks a long verbatim correct option text or 'đáp án là X'."""
    out = hint_text
    for ct in correct_texts:
        ct_clean = ct.strip()
        if len(ct_clean) >= 18 and ct_clean.lower() in out.lower():
            return "Đọc kỹ câu hỏi và xác định khái niệm cốt lõi thuộc chuyên đề đang xét trước khi đối chiếu các phương án."
    return out


def describe_distractor(opt_text: str, concept: dict[str, Any], is_neg_stem: bool) -> str:
    short = opt_text if len(opt_text) <= 95 else opt_text[:92].rstrip() + "…"
    for pat, clue in DISTRACTOR_CLUES:
        if pat.search(opt_text):
            return f"Chưa đúng: {clue}"
    if is_neg_stem:
        return f"Không chọn: “{short}” thực sự là đặc điểm/nội dung phù hợp trong chủ đề {concept['title']}, trong khi câu hỏi yêu cầu tìm phát biểu KHÔNG đúng/ngoại lệ."
    if re.match(r"^(\d+(\s*(,|và|and)\s*\d+)*)$", opt_text.strip(), re.I):
        return f"Chưa đúng: tổ hợp mệnh đề ({opt_text.strip()}) chứa ít nhất một nhận định sai hoặc bỏ sót nhận định đúng khi đối chiếu chuẩn {concept['title']}."
    if POSITION_DEPENDENT_RE.search(opt_text):
        return f"Chưa đúng: không phải toàn bộ các phát biểu còn lại đều thỏa mãn (hoặc vẫn có một phương án đúng cụ thể) theo định nghĩa {concept['title']}."
    return f"Chưa đúng: “{short}” không khớp chính xác với định nghĩa hoặc điều kiện nêu trong câu hỏi về {concept['title']}."


def build_pedagogy(
    stem: str,
    options: list[dict[str, Any]],
    correct_ids: list[str],
    status: str,
    concept: dict[str, Any],
    provenance_label: str,
    has_figure: bool,
    competing_notes: str | None = None,
) -> tuple[dict[str, Any], dict[str, str], list[dict[str, Any]]]:
    is_neg = bool(re.search(r"\b(không phải|không đúng|không thuộc|không nằm|không đại diện|không là|ngoại trừ|not |except|sai)\b", stem, re.I))
    correct_opts = [o for o in options if o["id"] in correct_ids]
    correct_texts = [o["text"] for o in correct_opts]
    opt_by_id = {o["id"]: o for o in options}
    slide_mid, slide_pg = concept["slide"]

    # 3 incremental non-spoiling Vietnamese hints (NEVER use letter labels A/B/C/D!)
    h1_content = sanitize_hint_no_spoiler(concept["h1"], correct_texts)
    h2_content = concept["h2"]
    if has_figure:
        h2_content = f"Quan sát kỹ hình minh họa (hướng mũi tên, ký hiệu đầu cạnh, bội số/tầng hoặc chi tiết giao diện). {h2_content}"
    h3_content = concept["h3"]
    if is_neg:
        h3_content = f"Chú ý từ khóa phủ định trong đề bài (tìm điểm KHÔNG đúng/KHÔNG thuộc). {h3_content}"
    elif len(correct_ids) >= 2:
        h3_content = f"Đây là câu chọn nhiều đáp án (multi-select): kiểm tra độc lập từng lựa chọn thay vì dừng ở phương án đúng đầu tiên. {h3_content}"

    hints = [
        {"level": 1, "title": f"Định hướng chủ đề ({concept['title']})", "content": h1_content},
        {"level": 2, "title": "Tiêu chí phân biệt cốt lõi", "content": h2_content},
        {"level": 3, "title": "Cách loại trừ phương án nhiễu", "content": h3_content},
    ]

    option_explanations: dict[str, str] = {}

    if status == "CONFLICTING":
        summary = f"Câu hỏi thuộc chủ đề {concept['title']} có nguồn đáp án mâu thuẫn — không chấm điểm trừ tự động."
        reasoning = (
            f"{concept['principle']} "
            f"Ghi nhận đối chiếu nguồn: {competing_notes or provenance_label} "
            f"Hãy so sánh trực tiếp hai quan điểm trong mục đối chiếu và kiểm tra lại slide tham chiếu ({slide_mid}, tr. {slide_pg})."
        )
        for o in options:
            option_explanations[o["id"]] = (
                f"Cần đối chiếu nguồn: xem phân tích các nguồn mâu thuẫn và đối chiếu với nguyên lý {concept['title']} ({slide_mid}, tr. {slide_pg})."
            )
    elif status == "UNVERIFIED":
        summary = f"Câu hỏi thuộc chủ đề {concept['title']} chưa có đáp án chính thức — chỉ dùng để tự rà soát, không chấm điểm trừ."
        extra_fig = (
            " Với câu có sơ đồ/hình ảnh, hãy đọc trực tiếp ký hiệu UML2 (bội số, hướng mũi tên `«include»`/`«extend»`, kế thừa, Composition ◆ vs Aggregation ◇) trên hình phóng to để tự kiểm chứng."
            if has_figure
            else ""
        )
        reasoning = (
            f"Nguồn gốc ({provenance_label}) không công bố khóa chấm chính thức và câu hỏi chưa có bản khớp nguyên văn trong ngân hàng LMS/AMC có đáp án. "
            f"Cơ sở lý thuyết tham khảo: {concept['principle']}{extra_fig}"
        )
        for o in options:
            if o.get("figureId"):
                option_explanations[o["id"]] = (
                    "Chưa xác minh tự động: phóng to sơ đồ phương án này và kiểm tra tác nhân tham gia, chiều mũi tên `«include»`/`«extend»` theo chuẩn UML 2.0."
                )
            else:
                option_explanations[o["id"]] = (
                    f"Chưa có khóa xác minh chính thức; tự đối chiếu phát biểu này với slide {concept['title']} ({slide_mid}, tr. {slide_pg})."
                )
    else:
        # VERIFIED or PROVISIONAL
        joined_ans = "; ".join(f"“{t}”" for t in correct_texts)
        prefix = "Phương án tạm thời (tham khảo)" if status == "PROVISIONAL" else "Kết luận đúng"
        if len(correct_texts) == 1:
            short_ans = correct_texts[0] if len(correct_texts[0]) <= 140 else correct_texts[0][:137].rstrip() + "…"
            summary = f"{prefix}: “{short_ans}” — phản ánh chính xác nội dung {concept['title']}."
        else:
            summary = f"{prefix} ({len(correct_texts)} lựa chọn): {joined_ans}."

        prov_sentence = (
            f"Nguồn tham khảo tạm tính: {provenance_label} (cần đối chiếu thêm với giảng viên/slide chính thức {slide_mid}, tr. {slide_pg})."
            if status == "PROVISIONAL"
            else f"Đối chiếu xác minh: {provenance_label}; tham khảo thêm slide {slide_mid}, tr. {slide_pg}."
        )
        neg_note = " Vì đề hỏi ngoại lệ/phát biểu sai, phương án được chọn là điểm mâu thuẫn với nguyên lý chuẩn." if is_neg else ""
        reasoning = f"{concept['principle']}{neg_note} Do đó, phương án phù hợp là {joined_ans}. {prov_sentence}"

        for o in options:
            oid = o["id"]
            if oid in correct_ids:
                lbl_tag = "Tạm tính là đúng" if status == "PROVISIONAL" else "Đúng"
                if is_neg:
                    option_explanations[oid] = (
                        f"{lbl_tag}: phát biểu này là điểm ngoại lệ/không đúng theo đề bài khi đối chiếu nguyên lý {concept['title']}."
                    )
                elif re.match(r"^(\d+(\s*(,|và|and)\s*\d+)*)$", o["text"].strip(), re.I):
                    option_explanations[oid] = (
                        f"{lbl_tag}: tập hợp các mệnh đề ({o['text'].strip()}) khớp chính xác với biểu đồ và quy tắc {concept['title']}."
                    )
                else:
                    matched_clue = None
                    for pat, clue in DISTRACTOR_CLUES:
                        if pat.search(o["text"]):
                            matched_clue = clue
                            break
                    if matched_clue and status == "VERIFIED":
                        option_explanations[oid] = f"{lbl_tag}: {matched_clue} Khớp trực tiếp với yêu cầu của câu hỏi."
                    else:
                        option_explanations[oid] = (
                            f"{lbl_tag}: nội dung này đáp ứng chính xác định nghĩa và tiêu chí của {concept['title']}."
                        )
            else:
                option_explanations[oid] = describe_distractor(o["text"], concept, is_neg)

    # Guarantee exact key alignment with options
    assert set(option_explanations.keys()) == set(opt_by_id.keys())

    explanation: dict[str, Any] = {
        "summary": summary,
        "correctReasoning": reasoning,
        "commonPitfalls": list(concept["pitfalls"]),
        "keyTakeaway": concept["takeaway"],
    }
    return explanation, option_explanations, hints


# ---------------------------------------------------------------------------
# 1 & 2. AMC LaTeX Official PDFs (it3180-mat-080 & it3180-mat-076)
# ---------------------------------------------------------------------------

def extract_amc_pdf(pdf_path: str, max_page: int, parsed_ref_path: Path) -> list[dict[str, Any]]:
    """
    Geometric 2-column AMC LaTeX extractor using rawdict character gap ratio >= 0.22
    to fix pdfTeX Vietnamese missing-space kerning artifacts with 0 intra-word splits,
    triple-checked against .work/parsed OMR bubble sheet arrays.
    """
    doc = fitz.open(pdf_path)
    col_chunks: list[dict[str, Any]] = []

    for pno in range(max_page):
        page = doc[pno]
        pw, ph = page.rect.width, page.rect.height
        mid_x = pw / 2.0

        # Detect all AMC option squares (stroke + solid black fill)
        boxes: list[dict[str, Any]] = []
        for d in page.get_drawings():
            r = d.get("rect")
            if not r:
                continue
            w, h = r.width, r.height
            if 5.0 <= w <= 13.5 and 5.0 <= h <= 13.5 and abs(w - h) <= 2.2:
                if r.y0 < 40 or r.y1 > ph - 30:
                    continue
                fill = d.get("fill")
                is_filled = fill is not None and len(fill) >= 3 and all(v < 0.25 for v in fill[:3])
                boxes.append({
                    "x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1,
                    "yc": (r.y0 + r.y1) / 2.0, "filled": is_filled,
                    "col": 0 if r.x0 < mid_x - 8 else 1,
                })
        uniq_boxes: list[dict[str, Any]] = []
        for bx in boxes:
            merged = False
            for ub in uniq_boxes:
                if abs(bx["x0"] - ub["x0"]) < 2.5 and abs(bx["y0"] - ub["y0"]) < 2.5:
                    ub["filled"] = ub["filled"] or bx["filled"]
                    merged = True
                    break
            if not merged:
                uniq_boxes.append(bx)

        rd = page.get_text("rawdict")
        raw_lines: list[dict[str, Any]] = []
        for b in rd["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                lx0, ly0, lx1, ly1 = l["bbox"]
                if ly1 < 36 or ly0 > ph - 26:
                    continue
                chars = []
                for s in l["spans"]:
                    sz = float(s.get("size", 9.0))
                    font = str(s.get("font", ""))
                    for c in s["chars"]:
                        chars.append((c, sz, font))
                if not chars:
                    continue
                raw_joined = clean_text("".join(c["c"] for c, _, _ in chars))
                if not raw_joined:
                    continue
                if re.match(r"^\+\d+/\d+/\d+\+$", raw_joined):
                    continue
                if raw_joined in ("y", "Corrected") and (ly0 < 72 or ly1 > ph - 55 or lx0 < 80):
                    continue
                if pno == 0 and ly0 < 179 and lx0 < mid_x:
                    continue
                col = 0 if lx0 < mid_x - 8 else 1
                raw_lines.append({
                    "col": col, "y0": ly0, "y1": ly1,
                    "yc": (ly0 + ly1) / 2.0, "x0": lx0, "x1": lx1, "chars": chars,
                })

        raw_lines.sort(key=lambda r: (r["col"], r["yc"], r["x0"]))
        merged_rows: list[dict[str, Any]] = []
        for rl in raw_lines:
            if merged_rows and merged_rows[-1]["col"] == rl["col"] and abs(merged_rows[-1]["yc"] - rl["yc"]) < 2.8:
                merged_rows[-1]["chars"].extend(rl["chars"])
                merged_rows[-1]["chars"].sort(key=lambda t: t[0]["bbox"][0])
                merged_rows[-1]["x0"] = min(merged_rows[-1]["x0"], rl["x0"])
                merged_rows[-1]["x1"] = max(merged_rows[-1]["x1"], rl["x1"])
                merged_rows[-1]["y0"] = min(merged_rows[-1]["y0"], rl["y0"])
            else:
                merged_rows.append(dict(rl))

        for mr in merged_rows:
            yc = mr["yc"]
            col = mr["col"]
            row_boxes = sorted(
                [bx for bx in uniq_boxes if bx["col"] == col and abs(bx["yc"] - yc) < 5.5],
                key=lambda bx: bx["x0"],
            )
            chars = mr["chars"]
            parts: list[str] = []
            used_boxes: set[int] = set()
            for i, (c, sz, _font) in enumerate(chars):
                ch = c["c"]
                cx0, _, cx1, _ = c["bbox"]
                cxc = (cx0 + cx1) / 2.0
                matched_box = None
                if ch in "ABCDEFGH":
                    for bi, bx in enumerate(row_boxes):
                        if bi in used_boxes:
                            continue
                        if bx["x0"] - 2.0 <= cxc <= bx["x1"] + 2.0:
                            matched_box = (bi, bx)
                            break
                if matched_box is not None:
                    bi, bx = matched_box
                    used_boxes.add(bi)
                    parts.append(f" <<OPT:{ch}:{1 if bx['filled'] else 0}>> ")
                    continue
                if i > 0:
                    pc, psz, _ = chars[i - 1]
                    if not pc["c"].isspace() and not ch.isspace():
                        gap = cx0 - pc["bbox"][2]
                        if gap >= max(psz, 6.0) * 0.22:
                            parts.append(" ")
                parts.append(ch)
            line_str = clean_inline("".join(parts))
            if not line_str or line_str == "y":
                continue
            col_chunks.append({
                "page": pno + 1, "col": col, "y0": mr["y0"], "x0": mr["x0"], "text": line_str,
            })
    doc.close()

    # Split into questions by "Câu N:"
    questions: list[dict[str, Any]] = []
    cur_ch_num: int | None = None
    cur_ch_heading: str | None = None
    cur: dict[str, Any] | None = None

    for ch in col_chunks:
        t = ch["text"]
        hm = re.match(r"^(\d)\s+(Chapter\s+(\d+)\s*:.*)$", t)
        if hm:
            cur_ch_num = int(hm.group(3))
            cur_ch_heading = hm.group(2).strip()
            continue
        qm = re.match(r"^Câu\s+(\d+)\s*:\s*(.*)$", t)
        if qm:
            if cur is not None:
                questions.append(cur)
            cur = {
                "qnum": int(qm.group(1)),
                "page": ch["page"],
                "pages": [ch["page"]],
                "chapterNum": cur_ch_num,
                "chapterHeading": cur_ch_heading,
                "lines": [qm.group(2).strip()] if qm.group(2).strip() else [],
            }
            continue
        if cur is not None:
            if ch["page"] not in cur["pages"]:
                cur["pages"].append(ch["page"])
            cur["lines"].append(t)
    if cur is not None:
        questions.append(cur)

    # Cross-check keys against OMR bubble sheet from .work/parsed/
    ref_data = json.loads(parsed_ref_path.read_text(encoding="utf-8"))
    ref_map = {int(r["questionNumber"]): r for r in ref_data["questions"]}

    parsed: list[dict[str, Any]] = []
    for q in questions:
        full = "\n".join(q["lines"])
        tokens = re.split(r"<<OPT:([A-H]):([01])>>", full)
        stem_raw = tokens[0].strip()

        # Tidy wrapped prose lines inside stem while preserving numbered statement lists (1. / [1])
        stem_lines_out: list[str] = []
        for ln in stem_raw.splitlines():
            ln = ln.strip()
            if not ln:
                continue
            if not stem_lines_out:
                stem_lines_out.append(ln)
            elif re.match(r"^(?:\d+\.|\[?\d+\]|•|-|\*|\(Given|What |Which |In the |Hoạt động|Choose|Câu nào|Định nghĩa|Điều nào|Agile |Công cụ|A case )", ln):
                stem_lines_out.append(ln)
            else:
                stem_lines_out[-1] = stem_lines_out[-1] + " " + ln
        stem_clean = clean_text("\n".join(stem_lines_out))

        typo_note = None
        if "mộtaaaaa" in stem_clean:
            stem_clean = re.sub(r"mộta{5,}", "một", stem_clean)
            typo_note = "Đã chuẩn hóa lỗi đánh máy lặp ký tự ('mộtaaa…' → 'một') có trong bản PDF gốc."

        opts_raw: list[dict[str, Any]] = []
        correct_labels: list[str] = []
        i = 1
        while i + 2 < len(tokens):
            lbl = tokens[i]
            filled = tokens[i + 1] == "1"
            ot = clean_inline(tokens[i + 2])
            opts_raw.append({"label": lbl, "text": ot, "filled": filled})
            if filled:
                correct_labels.append(lbl)
            i += 3
        opts_raw.sort(key=lambda o: o["label"])
        correct_labels = sorted(set(correct_labels))

        # Check OMR bubble sheet agreement
        ref = ref_map[q["qnum"]]
        omr = sorted(ref.get("omrFilledLabels", []))
        if correct_labels != omr:
            raise AssertionError(
                f"{parsed_ref_path.name} Q{q['qnum']} key mismatch: inline={correct_labels} vs OMR={omr}"
            )
        if not stem_clean:
            raise AssertionError(f"{parsed_ref_path.name} Q{q['qnum']} has empty stem")
        if len(opts_raw) < 2 or any(not o["text"] for o in opts_raw):
            raise AssertionError(f"{parsed_ref_path.name} Q{q['qnum']} invalid options: {opts_raw}")

        parsed.append({
            "qnum": q["qnum"],
            "page": q["page"],
            "chapterNum": q["chapterNum"],
            "chapterHeading": q["chapterHeading"],
            "stem": stem_clean,
            "options": [
                {"id": f"opt-{o['label'].lower()}", "label": o["label"], "text": o["text"]}
                for o in opts_raw
            ],
            "correctOptionIds": [f"opt-{lbl.lower()}" for lbl in correct_labels],
            "typoNote": typo_note,
        })

    return parsed


# Explicit pixel/bbox-verified figure maps for mat-080 (11/11) and mat-076 (9 figure Qs)
M80_FIGURES: dict[int, tuple[str, str, str, str]] = {
    2: ("it3180-fig-m80-p01-01", "Sơ đồ Use Case UML2 gồm các actor A, B, C và use case X, Y, Z (Câu 2)", "Hình minh họa Câu 2 — Sơ đồ Use Case UML2 (Đề mẫu 20252, tr. 1).", "UML_DIAGRAM"),
    6: ("it3180-fig-m80-p01-02", "Biểu đồ Use Case UML2 gồm các actor A, B, C và use case X, Y, Z (Câu 6)", "Hình minh họa Câu 6 — Biểu đồ Use Case UML2 (Đề mẫu 20252, tr. 1).", "UML_DIAGRAM"),
    8: ("it3180-fig-m80-p02-01", "Sơ đồ quan hệ include giữa hai use case A và B trong UML2 (Câu 8)", "Hình minh họa Câu 8 — Quan hệ «include» UML2 (Đề mẫu 20252, tr. 2).", "UML_DIAGRAM"),
    12: ("it3180-fig-m80-p02-02", "Sơ đồ quan hệ kế thừa giữa hai use case A và B trong UML2 (Câu 12)", "Hình minh họa Câu 12 — Kế thừa Use Case UML2 (Đề mẫu 20252, tr. 2).", "UML_DIAGRAM"),
    18: ("it3180-fig-m80-p03-01", "Sơ đồ Use Case UML2 cho Câu 18", "Hình minh họa Câu 18 — Sơ đồ Use Case UML2 (Đề mẫu 20252, tr. 3).", "UML_DIAGRAM"),
    20: ("it3180-fig-m80-p03-02", "Sơ đồ lớp UML thể hiện quan hệ liên kết và bội số giữa Author và Computer", "Hình minh họa Câu 20 — Quan hệ lớp Author – Computer (Đề mẫu 20252, tr. 3).", "UML_DIAGRAM"),
    22: ("it3180-fig-m80-p04-02", "Sơ đồ Use Case UML2 xác định use case giao tiếp với Actor C", "Hình minh họa Câu 22 — Sơ đồ Use Case Actor C (Đề mẫu 20252, tr. 4).", "UML_DIAGRAM"),
    26: ("it3180-fig-m80-p04-03", "Biểu đồ Use Case UML2 với hai actor A và B", "Hình minh họa Câu 26 — Biểu đồ Use Case UML2 (Đề mẫu 20252, tr. 4).", "UML_DIAGRAM"),
    28: ("it3180-fig-m80-p04-01", "Sơ đồ các module hệ thống quản lý thư viện truy cập chung nguồn dữ liệu", "Hình minh họa Câu 28 — Kiến trúc hệ thống quản lý thư viện (Đề mẫu 20252, tr. 4).", "ORIGINAL_CROP"),
    35: ("it3180-fig-m80-p05-01", "Sơ đồ lớp hệ thống đặt hàng với các quan hệ A, B, C, D", "Hình minh họa Câu 35 — Sơ đồ lớp hệ thống đặt hàng (Đề mẫu 20252, tr. 5).", "UML_DIAGRAM"),
    38: ("it3180-fig-m80-p06-01", "Sơ đồ lớp UML bài toán bức tranh và các đối tượng hình học", "Hình minh họa Câu 38 — Sơ đồ lớp Picture/Shape (Đề mẫu 20252, tr. 6).", "UML_DIAGRAM"),
}

M76_FIGURES: dict[int, tuple[str, str, str, str]] = {
    28: ("it3180-fig-m76-p03-01", "Sơ đồ mạng công việc PERT/CPM cho Câu 28 (kiểm tra trễ hoạt động D 3 ngày)", "Hình minh họa Câu 28 — Sơ đồ mạng dự án PERT/CPM (Ôn tập IT4082E, tr. 3).", "CHART"),
    30: ("it3180-fig-m76-p03-01", "Sơ đồ mạng công việc PERT/CPM cho Câu 30", "Hình minh họa Câu 30 — Sơ đồ mạng dự án PERT/CPM (Ôn tập IT4082E, tr. 4).", "CHART"),
    51: ("it3180-fig-m80-p02-01", "Sơ đồ quan hệ «include» giữa hai use case A và B trong UML2", "Hình minh họa Câu 51 — Quan hệ «include» UML2 (Ôn tập IT4082E, tr. 7).", "UML_DIAGRAM"),
    52: ("it3180-fig-m76-p07-01", "Sơ đồ quan hệ kế thừa giữa hai use case A và B trong UML2", "Hình minh họa Câu 52 — Quan hệ kế thừa Use Case UML2 (Ôn tập IT4082E, tr. 7).", "UML_DIAGRAM"),
    53: ("it3180-fig-m80-p04-03", "Biểu đồ Use Case UML2 gồm actor A, B (Câu 53)", "Hình minh họa Câu 53 — Biểu đồ Use Case UML2 (Ôn tập IT4082E, tr. 8).", "UML_DIAGRAM"),
    54: ("it3180-fig-m80-p01-02", "Biểu đồ Use Case UML2 gồm actor A, B, C và use case X, Y, Z (Câu 54)", "Hình minh họa Câu 54 — Biểu đồ Use Case UML2 (Ôn tập IT4082E, tr. 8).", "UML_DIAGRAM"),
    55: ("it3180-fig-m76-p09-01", "Biểu đồ Use Case UML2 xác định use case giao tiếp với actor C", "Hình minh họa Câu 55 — Biểu đồ Use Case Actor C (Ôn tập IT4082E, tr. 9).", "UML_DIAGRAM"),
    56: ("it3180-fig-m76-p09-02", "Mẫu thử giao diện vẽ tay trên giấy (paper prototype)", "Hình minh họa Câu 56 — Mẫu thử vẽ tay trên giấy (Ôn tập IT4082E, tr. 9).", "ORIGINAL_CROP"),
    57: ("it3180-fig-m76-p09-03", "Mẫu thử giao diện ứng dụng mobile banking", "Hình minh họa Câu 57 — Mẫu thử ứng dụng ngân hàng di động (Ôn tập IT4082E, tr. 9).", "ORIGINAL_CROP"),
}

M63_FIGURES: dict[int, tuple[str, str, str, str]] = {
    16: ("it3180-fig-m63-p06-01", "Sơ đồ kiểu kiến trúc luồng dữ liệu (Pipe-and-Filter)", "Hình minh họa Câu 16 — Sơ đồ kiến trúc hệ thống (LMS Final 20242, tr. 6).", "ORIGINAL_CROP"),
    18: ("it3180-fig-m63-p07-01", "Ảnh chụp mẫu giao diện minh họa lỗi thiết kế UI (Câu 18)", "Hình minh họa Câu 18 — Lỗi giao diện người dùng (LMS Final 20242, tr. 7).", "ORIGINAL_CROP"),
    19: ("it3180-fig-m67-p11-01", "Sơ đồ kiến trúc đơn giản của hệ điều hành dạng phân lớp", "Hình minh họa Câu 19 — Kiến trúc hệ điều hành (LMS Final 20242, tr. 8).", "ORIGINAL_CROP"),
    30: ("it3180-fig-m63-p12-01", "Ảnh chụp mẫu giao diện minh họa lỗi thiết kế UI (Câu 30)", "Hình minh họa Câu 30 — Lỗi giao diện người dùng (LMS Final 20242, tr. 12).", "ORIGINAL_CROP"),
    34: ("it3180-fig-m63-p14-01", "Sơ đồ quy trình mô hình chế thử (Câu 34)", "Hình minh họa Câu 34 — Mô hình chế thử phần mềm (LMS Final 20242, tr. 14).", "ORIGINAL_CROP"),
}


# ---------------------------------------------------------------------------
# 3. Moodle LMS Final (it3180-mat-063, 50 slots) — Exact Parser
# ---------------------------------------------------------------------------

def extract_m63() -> list[dict[str, Any]]:
    raw = (WORK_IT3180 / "texts" / "it3180-mat-063-quizz-lms-ck.txt").read_text(encoding="utf-8")
    page = 1
    lines: list[tuple[int, str]] = []
    for ln in raw.splitlines():
        s = ln.strip()
        pm = re.match(r"^=== PAGE (\d+) ===$", s)
        if pm:
            page = int(pm.group(1))
            continue
        if not s:
            continue
        if s.startswith("https://lms.hust.edu.vn") or s.startswith("[IMAGES_ON_PAGE:"):
            continue
        if re.match(r"^00:22 21/6/25 Kiểm tra cuối kỳ", s) or s == "Hide sidebars":
            continue
        lines.append((page, s))

    blocks: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for pg, s in lines:
        qm = re.match(r"^\[Question (\d+)\]$", s)
        if qm:
            if cur:
                blocks.append(cur)
            cur = {"qnum": int(qm.group(1)), "page": pg, "lines": []}
            continue
        if cur is not None:
            cur["lines"].append((pg, s))
    if cur:
        blocks.append(cur)

    assert len(blocks) == 50, f"Expected 50 questions in m63, got {len(blocks)}"

    out: list[dict[str, Any]] = []
    for blk in blocks:
        # Skip [Correct], [Mark 4.00 out of], 4.00
        body = []
        skip_mark_num = False
        for _, s in blk["lines"]:
            if s in ("[Correct]", "[Incorrect]", "[Partially correct]"):
                continue
            if s.startswith("[Mark "):
                skip_mark_num = True
                continue
            if skip_mark_num and re.match(r"^\d+(\.\d+)?$", s):
                skip_mark_num = False
                continue
            skip_mark_num = False
            body.append(s)

        is_multi = False
        stem_parts: list[str] = []
        opts: list[dict[str, Any]] = []
        cur_opt: dict[str, Any] | None = None
        in_opts = False
        for s in body:
            if s.startswith("The correct answer is:") or s.startswith("The correct answers are:"):
                break
            if s == "Select one:":
                in_opts = True
                is_multi = False
                continue
            if s == "Select one or more:":
                in_opts = True
                is_multi = True
                continue
            if not in_opts:
                stem_parts.append(s)
            else:
                has_check = "[MARKED:moodle_check]" in s
                s_clean = s.replace("[MARKED:moodle_check]", "").replace("[MARKED:moodle_cross]", "").strip()
                om = re.match(r"^([a-f])\.\s*(.*)$", s_clean)
                expected_lbl = "abcdef"[len(opts)] if len(opts) < 6 else None
                if om and om.group(1) == expected_lbl:
                    cur_opt = {
                        "label": om.group(1).upper(),
                        "parts": [om.group(2)] if om.group(2) else [],
                        "checked": has_check,
                    }
                    opts.append(cur_opt)
                elif cur_opt is not None:
                    if s_clean:
                        cur_opt["parts"].append(s_clean)
                    if has_check:
                        cur_opt["checked"] = True

        stem = fix_word_viet_splits(clean_inline(" ".join(stem_parts)))
        clean_opts = [
            {
                "id": f"opt-{o['label'].lower()}",
                "label": o["label"],
                "text": fix_word_viet_splits(clean_inline(" ".join(o["parts"]))),
                "checked": o["checked"],
            }
            for o in opts
        ]
        correct_ids = [o["id"] for o in clean_opts if o["checked"]]
        assert len(clean_opts) >= 2, f"m63 Q{blk['qnum']} < 2 opts"
        assert len(correct_ids) >= 1, f"m63 Q{blk['qnum']} missing moodle_check"
        if not is_multi:
            assert len(correct_ids) == 1, f"m63 Q{blk['qnum']} single_choice got {correct_ids}"
        else:
            assert len(correct_ids) >= 2, f"m63 Q{blk['qnum']} multi_choice got {correct_ids}"

        qtype = "multiple_choice" if is_multi else (
            "true_false" if len(clean_opts) == 2 and {fold_vi(o["text"]) for o in clean_opts} <= {"dung", "sai", "true", "false"} else "single_choice"
        )
        out.append({
            "qnum": blk["qnum"],
            "page": blk["page"],
            "qtype": qtype,
            "stem": stem,
            "options": [{"id": o["id"], "label": o["label"], "text": o["text"]} for o in clean_opts],
            "correctOptionIds": correct_ids,
        })
    return out


# ---------------------------------------------------------------------------
# 4 & 5. Real Past Final Exams 20191 Đề 1 (m82) & 20201 Đề 2 (m83)
# ---------------------------------------------------------------------------

def extract_word_20(pdf_path: str) -> list[dict[str, Any]]:
    doc = fitz.open(pdf_path)
    lines: list[dict[str, Any]] = []
    for pno in range(len(doc)):
        page = doc[pno]
        ph = page.rect.height
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                lx0, ly0, _lx1, ly1 = l["bbox"]
                if ly1 > ph - 32:
                    tchk = clean_inline("".join(s["text"] for s in l["spans"]))
                    if re.search(r"\(Đề\s*\d\)\s*-\s*Trang\s*\d", tchk):
                        continue
                parts = []
                nl_red = 0
                for s in l["spans"]:
                    t = unicodedata.normalize("NFC", s["text"] or "")
                    for pk, pv in PUA_REPLACEMENTS.items():
                        t = t.replace(pk, pv)
                    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u200c\u200d\ufeff\ue000-\uf8ff]", "", t)
                    if not t:
                        continue
                    col = s["color"]
                    r, g, b_ = (col >> 16) & 255, (col >> 8) & 255, col & 255
                    is_red = r > 170 and g < 85 and b_ < 85
                    st = t.strip()
                    if is_red and st and not re.match(r"^[a-d]\.$", st, re.I):
                        nl_red += len(st)
                    parts.append(t)
                full = clean_inline("".join(parts))
                if not full:
                    continue
                # Drop repeated exam cover/bubble-sheet lines inside p1/p2
                if re.search(r"\(Đề\s*\d\)\s*-\s*Trang\s*\d", full):
                    full = re.sub(r"\(Đề\s*\d\)\s*-\s*Trang\s*\d.*$", "", full).strip()
                    if not full:
                        continue
                if any(k in full for k in ("BỘ MÔN", "ĐỀ THI HỌC KỲ", "Họ và tên sinh viên", "Mã số sinh viên", "Cán bộ coi thi", "Điền đầy đủ thông tin", "Mã học phần:", "Thời gian: 90 phút")):
                    continue
                if re.match(r"^[⚪●\s]+$", full):
                    continue
                lines.append({"page": pno + 1, "text": full, "nl_red": nl_red})
    doc.close()

    in_mcq = False
    mcq_lines = []
    for ln in lines:
        t = ln["text"]
        if re.match(r"^Phần\s*2\b", t, re.I):
            break
        if re.match(r"^1\.\s*", t) and (len(t) <= 3 or "Lựa chọn" in t or "Mô tả" in t):
            in_mcq = True
        if in_mcq:
            mcq_lines.append(ln)

    qs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    cur_opt: dict[str, Any] | None = None
    for ln in mcq_lines:
        t = ln["text"]
        # Skip bubble table stray single digits / letters between p1 Q6 and p2 Q7
        if re.match(r"^(?:[1-9]|1\d|20|[A-D])$", t) and cur and len(cur["opts"]) == 4:
            continue
        if t in ("CÔNG NGHỆ", "PHẦN MỀM", "Đề 1", "Đề 2"):
            continue
        qm = re.match(r"^(\d{1,2})\.\s*(.*)$", t)
        if qm and 1 <= int(qm.group(1)) <= 20:
            qn = int(qm.group(1))
            if (cur is None and qn == 1) or (cur is not None and qn == cur["qnum"] + 1):
                if cur:
                    qs.append(cur)
                cur = {"qnum": qn, "page": ln["page"], "stem_parts": [qm.group(2)] if qm.group(2) else [], "opts": []}
                cur_opt = None
                continue
        om = re.match(r"^([a-d])\.\s*(.*)$", t)
        if om and cur is not None:
            lbl = om.group(1).upper()
            expected = "ABCD"[len(cur["opts"])] if len(cur["opts"]) < 4 else None
            if lbl == expected:
                cur_opt = {"label": lbl, "parts": [om.group(2)] if om.group(2) else [], "red": ln["nl_red"] > 0}
                cur["opts"].append(cur_opt)
                continue
        if cur_opt is not None:
            cur_opt["parts"].append(t)
            if ln["nl_red"] > 0:
                cur_opt["red"] = True
        elif cur is not None:
            cur["stem_parts"].append(t)
    if cur:
        qs.append(cur)

    assert len(qs) == 20, f"Expected 20 MCQ in {pdf_path}, got {len(qs)}"
    out = []
    for q in qs:
        stem = fix_word_viet_splits(clean_inline(" ".join(q["stem_parts"])))
        opts = []
        reds = []
        for o in q["opts"]:
            ot = fix_word_viet_splits(clean_inline(" ".join(o["parts"])))
            # Strip any accidental trailing answer-table text if glued on p.1
            ot = re.sub(r"\s*\(Đề\s*\d\)\s*-\s*Trang.*$", "", ot).strip()
            oid = f"opt-{o['label'].lower()}"
            opts.append({"id": oid, "label": o["label"], "text": ot})
            if o["red"]:
                reds.append(oid)
        assert len(opts) == 4, f"{pdf_path} Q{q['qnum']} has {len(opts)} opts"
        # Clean Q2/Q20 testing order arrows where m82 lost Wingdings symbol into spaces or merged words
        if "thứ tự kiểm thử" in stem.lower():
            for o in opts:
                o["text"] = re.sub(r"(đơn vị|tích hợp|hệ thống)\s*(Kiểm thử)", r"\1 → \2", o["text"])
                o["text"] = re.sub(r"\s*→\s*", " → ", o["text"]).strip()
        out.append({"qnum": q["qnum"], "page": q["page"], "stem": stem, "options": opts, "redIds": reds})
    return out


# Explicit scholarly verification table for canonical m82 Q1..Q20 (shared with m83!)
# Format: m82_qnum -> (status, basis, slide_mid, slide_page, target_answer_substring_or_None, note)
M82_VERIFICATION: dict[int, tuple[str, str, str | None, int | None, str | None, str]] = {
    1: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-009", 6, "theo thứ tự các pha", "Khớp đánh dấu đỏ ở cả Đề 1 (20191) và Đề 2 (20201) và định nghĩa mô hình Waterfall cổ điển trong slide C2.3 (tr. 6)."),
    2: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-050", 8, "đơn vị → kiểm thử tích hợp → kiểm thử hệ thống", "Khớp cả 2 bản đề và thứ tự mức kiểm thử chuẩn (Unit → Integration → System) trong slide C9.1/C9.7."),
    3: ("CONFLICTING", "CONFLICTING_SOURCES", "it3180-mat-032", 5, None, "Hai bản đề tô đỏ của sinh viên mâu thuẫn: bản 20191 (mat-082, Câu 3) tô nhầm 'Thẩm định lại tính đúng đắn…' (là kiểm thử), còn bản 20201 (mat-083, Câu 7) và slide C7.1 (tr. 5) / C2.1 (tr. 12) xác định thiết kế là 'Xây dựng giải pháp cho vấn đề'."),
    4: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-011", 6, "dễ dàng thích nghi", "Khớp cả 2 bản đề và nguyên lý cốt lõi của Agile trong slide C3.1 (tr. 6)."),
    5: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-009", 14, "tất cả các phương án", "Tạm thời theo đánh dấu đỏ sinh viên khớp nhau ở cả mat-082 (Câu 5) và mat-083 (Câu 16); lưu ý ý 'làm bản kiểm thử sau này' mang sắc thái tùy ngữ cảnh (throwaway vs evolutionary)."),
    6: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-032", 12, "trao đổi thông báo", "Khớp cả 2 bản đề và nguyên lý hướng đối tượng chuẩn (các đối tượng cộng tác qua trao đổi thông điệp / message passing, không dùng biến chung toàn cục)."),
    7: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-003", 9, "phức tạp và sản phẩm ít hữu hình", "Khớp cả 2 bản đề và đặc trưng phần mềm vô hình/phức tạp trong slide C1.1 (tr. 9) & C4.1."),
    8: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-026", 10, "tập hợp các kịch bản", "Khớp cả 2 bản đề và định nghĩa Use Case trong slide C6.4 (mô tả các kịch bản sử dụng dưới góc nhìn tác nhân)."),
    9: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-009", 17, "đánh giá những rủi ro", "Khớp cả 2 bản đề và đặc trưng hướng rủi ro ở mỗi vòng xoắn của mô hình Spiral trong slide C2.3 (tr. 17)."),
    10: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-019", 12, "baseline", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 10) và mat-083 (Câu 3); chưa có khóa chấm chính thức của bộ môn (lưu ý dễ nhầm với Scope of Software trong kế hoạch SCM)."),
    11: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-033", 10, "thuận tiện cho việc mở rộng nhưng nên đóng", "Khớp cả 2 bản đề và định nghĩa chuẩn nguyên lý Open-Closed (OCP, Bertrand Meyer / Robert C. Martin): mở cho mở rộng, đóng cho hiệu chỉnh."),
    12: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-021", 5, "quản lý phiên bản", "Khớp cả 2 bản đề và định nghĩa Quản lý phiên bản (Version Control) trong slide C5.3."),
    13: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-019", 8, "quản lý rủi ro", "Khớp cả 2 bản đề: Quản lý rủi ro thuộc Chương 4 (QLDA), không thuộc phạm vi nhiệm vụ của Quản lý cấu hình (C5.1–C5.2)."),
    14: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-020", 8, "xây dựng hệ thống", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 14) và mat-083 (Câu 13); khớp khái niệm System Building (Sommerville)."),
    15: ("CONFLICTING", "CONFLICTING_SOURCES", "it3180-mat-032", 10, None, "Hai bản đề tô đỏ của sinh viên mâu thuẫn trực tiếp: mat-082 (Câu 15) chọn 'Ưu điểm là biểu diễn được luồng dữ liệu' là sai, còn mat-083 (Câu 15) chọn 'Không có đáp án nào sai'."),
    16: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-032", 10, "biểu đồ cấu trúc hiển thị phân cấp gọi", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 16) và mat-083 (Câu 18); chưa có khóa chấm chính thức."),
    17: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-032", 12, "thủ tục trong thiết kế cấu trúc được phân rã", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 17) và mat-083 (Câu 2); chưa có khóa chấm chính thức (cần thận trọng khi phân biệt với phương án kết hợp phương pháp)."),
    18: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-032", 5, "tất cả những đáp án trên", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 18) và mat-083 (Câu 8); thiếu khóa chấm chính thức."),
    19: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-023", 10, "tất cả các đáp án trên", "Bản 20191 (mat-082, Câu 19) không tô đỏ; tạm tính theo bản 20201 (mat-083, Câu 4) chọn 'Tất cả các đáp án trên' (các thuộc tính chất lượng NFR: sẵn có, tin cậy, khả dụng)."),
    20: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-023", 12, "khả chuyển và khả năng bảo trì", "Tạm thời theo đánh dấu đỏ sinh viên ở cả mat-082 (Câu 20) và mat-083 (Câu 10): khả chuyển (portability) và bảo trì (maintainability) là mối quan tâm nội bộ phía người phát triển."),
}


# ---------------------------------------------------------------------------
# 6 & 7. MOOC daotao.ai PDFs (it3180-mat-067 & it3180-mat-074)
# ---------------------------------------------------------------------------

def extract_edx_pdf(pdf_path: str, start_page_1b: int, end_page_1b: int) -> list[dict[str, Any]]:
    doc = fitz.open(pdf_path)
    stream: list[dict[str, Any]] = []
    for pno in range(start_page_1b - 1, end_page_1b):
        page = doc[pno]
        ph = page.rect.height
        radios: list[dict[str, Any]] = []
        for d in page.get_drawings():
            r = d.get("rect")
            if not r:
                continue
            w, h = r.width, r.height
            if r.x0 < 95 and 3.0 <= w <= 18.0 and 3.0 <= h <= 18.0 and abs(w - h) <= 3.0:
                fill = d.get("fill")
                is_blue = fill is not None and len(fill) >= 3 and fill[2] > 0.65 and fill[0] < 0.35
                yc = (r.y0 + r.y1) / 2.0
                xc = (r.x0 + r.x1) / 2.0
                merged = False
                for ex in radios:
                    if abs(ex["yc"] - yc) < 4.5 and abs(ex["xc"] - xc) < 5.0:
                        ex["selected"] = ex["selected"] or is_blue
                        merged = True
                        break
                if not merged:
                    radios.append({"xc": xc, "yc": yc, "y0": r.y0, "y1": r.y1, "selected": is_blue})

        ink_ys: list[tuple[float, float]] = []
        for annot in (page.annots() or []):
            ar = annot.rect
            if ar.height < 60:
                ink_ys.append((ar.y0, ar.y1))

        lines: list[dict[str, Any]] = []
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                lx0, ly0, _lx1, ly1 = l["bbox"]
                if ly0 < 24 or ly1 > ph - 20:
                    continue
                txt = clean_inline("".join(s["text"] for s in l["spans"]))
                if not txt:
                    continue
                if txt.startswith("http") or re.match(r"^\d+/\d+$", txt):
                    continue
                if any(txt.startswith(p) for p in (
                    "3/8/23,", "16:40 06/03/2023", "Lý thuyết |", "Trắc nghiệm |",
                    "End My Exam", "You are taking", "Kết Thúc Bài Thi",
                    "Bạn đang tham gia", "còn lại trong bài thi", "câu hỏi trước khi bạn",
                    "Khóa học", "Tổng kết và ôn tập",
                )):
                    continue
                if txt in (
                    "Course", "Thi cuối kỳ 2022-1", "Đề thi kíp 3.1", "Lý thuyết",
                    "Thi thử", "Trắc nghiệm", "Submit", "Answer submitted.",
                    "Gửi", "Câu trả lời đã được gửi.", "Show More", "Hiển thị rút gọn", "Lưu",
                ):
                    continue
                if re.match(r"^\d:\d\d:\d\d$", txt):
                    continue
                yc = (ly0 + ly1) / 2.0
                hit_r = None
                for rd_item in radios:
                    if abs(rd_item["yc"] - yc) < 7.0 and lx0 > rd_item["xc"]:
                        hit_r = rd_item
                        break
                has_ink = any(y0 - 3 <= yc <= y1 + 3 for y0, y1 in ink_ys)
                lines.append({"page": pno + 1, "x0": lx0, "y0": ly0, "yc": yc, "text": txt, "radio": hit_r, "ink": has_ink})

        for rd_item in radios:
            if rd_item["xc"] > 75:
                continue
            near_txt = any(abs(ln["yc"] - rd_item["yc"]) < 9.0 for ln in lines)
            if not near_txt and rd_item["y0"] > 90 and rd_item["y1"] < ph - 40:
                has_ink = any(y0 - 15 <= rd_item["yc"] <= y1 + 15 for y0, y1 in ink_ys)
                lines.append({"page": pno + 1, "x0": rd_item["xc"] + 12, "y0": rd_item["y0"], "yc": rd_item["yc"], "text": "__IMAGE_OPTION__", "radio": rd_item, "ink": has_ink})

        lines.sort(key=lambda it: (round(it["y0"], 1), it["x0"]))
        stream.extend(lines)
    doc.close()

    qs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    cur_opt: dict[str, Any] | None = None
    for ln in stream:
        t = ln["text"]
        hm = re.match(r"^#([0-9a-f]{1,6})$", t, re.I)
        if hm:
            if cur:
                qs.append(cur)
            cur = {"qnum": len(qs) + 1, "code": hm.group(1).lower(), "page": ln["page"], "stem_parts": [], "opts": []}
            cur_opt = None
            continue
        if cur is None:
            continue
        if "point possible" in t.lower() or "không tích lũy" in t.lower() or re.match(r"^1[\.,]0?\s*điểm", t):
            continue
        if ln["radio"] is not None:
            if cur_opt is not None and cur_opt["_rid"] == id(ln["radio"]):
                cur_opt["parts"].append(t)
                cur_opt["ink"] = cur_opt["ink"] or ln["ink"]
            else:
                lbl = "ABCDEFGH"[len(cur["opts"])]
                cur_opt = {"label": lbl, "parts": [t], "blue": ln["radio"]["selected"], "ink": ln["ink"], "_rid": id(ln["radio"])}
                cur["opts"].append(cur_opt)
        elif cur_opt is not None:
            cur_opt["parts"].append(t)
            cur_opt["ink"] = cur_opt["ink"] or ln["ink"]
        else:
            cur["stem_parts"].append(t)
    if cur:
        qs.append(cur)

    out = []
    for q in qs:
        stem = fix_word_viet_splits(clean_inline(" ".join(q["stem_parts"])))
        opts = []
        for idx, o in enumerate(q["opts"], 1):
            raw_ot = clean_inline(" ".join(o["parts"]))
            if raw_ot == "__IMAGE_OPTION__":
                raw_ot = f"Sơ đồ phương án {o['label']} (xem hình minh họa)"
            else:
                raw_ot = fix_word_viet_splits(raw_ot)
            opts.append({
                "id": f"opt-{o['label'].lower()}",
                "label": o["label"],
                "text": raw_ot,
                "blue": o["blue"],
                "ink": o["ink"],
            })
        out.append({"qnum": q["qnum"], "code": q["code"], "page": q["page"], "stem": stem, "options": opts})
    return out


# Official Moodle LMS key index (built cleanly from mat-063 exact + mat-064/061/060 raw texts)
def build_lms_official_index(m63_exact: list[dict[str, Any]]) -> list[dict[str, Any]]:
    idx: list[dict[str, Any]] = []
    for q in m63_exact:
        if GENERIC_DIAGRAM_STEM_RE.search(fold_vi(q["stem"])):
            continue
        ans = [o["text"] for o in q["options"] if o["id"] in q["correctOptionIds"]]
        idx.append({"mid": "it3180-mat-063", "page": q["page"], "fstem": fold_vi(q["stem"]), "ans": ans, "fans": [fold_vi(a) for a in ans]})

    lq = json.loads((WORK_PARSED / "it3180-lms-quizzes.json").read_text(encoding="utf-8"))
    for mid in ("it3180-mat-064", "it3180-mat-061", "it3180-mat-060"):
        for q in lq["sources"][mid]["questions"]:
            st = q.get("stem") or ""
            if not st or GENERIC_DIAGRAM_STEM_RE.search(fold_vi(st)):
                continue
            kt = q.get("detectedKeyTexts") or []
            if not kt:
                continue
            # Also reconstruct single full answer if Moodle had comma inside an option
            opts = q.get("options") or []
            if len(kt) > 1 and q.get("questionTypeHint") == "single_choice":
                # Keep the longest matching option text
                kt = [max(kt, key=len)]
            idx.append({"mid": mid, "page": int(q.get("pdfPage") or 1), "fstem": fold_vi(st), "ans": kt, "fans": [fold_vi(a) for a in kt], "opts": [fold_vi(o.get("text","")) for o in opts]})
    return idx


def find_exact_lms_key(
    lms_idx: list[dict[str, Any]], stem: str, options: list[dict[str, Any]]
) -> tuple[list[str], str, int, float] | None:
    fs = fold_vi(stem)
    if len(fs) < 16 or GENERIC_DIAGRAM_STEM_RE.search(fs):
        return None
    toks = set(fs.split())
    best_item = None
    best_j = 0.0
    for it in lms_idx:
        if it["fstem"] == fs:
            best_item = it
            best_j = 1.0
            break
        itoks = set(it["fstem"].split())
        if not itoks:
            continue
        j = len(toks & itoks) / len(toks | itoks)
        if j > best_j and j >= 0.85:
            best_j = j
            best_item = it
    if best_item is None:
        return None

    # Require EXACT folded option match first (prevents substring false multi-select!)
    exact_hits = [o["id"] for o in options if fold_vi(o["text"]) in best_item["fans"]]
    if len(exact_hits) == 1:
        return (exact_hits, best_item["mid"], best_item["page"], best_j)
    # Handle Moodle multi-answer where all answers exist exactly
    if len(exact_hits) >= 2 and len(exact_hits) == len(best_item["fans"]):
        # Double-check none is a substring of another (like m67 Q32 comma-split bug)
        hit_texts = [fold_vi(o["text"]) for o in options if o["id"] in exact_hits]
        longest = max(hit_texts, key=len)
        if all(ht in longest for ht in hit_texts):
            top = [o["id"] for o in options if fold_vi(o["text"]) == longest]
            return (top, best_item["mid"], best_item["page"], best_j)
        return (exact_hits, best_item["mid"], best_item["page"], best_j)
    return None


def find_opt_by_sub(options: list[dict[str, Any]], sub: str) -> str:
    fsub = fold_vi(sub)
    exact = [o["id"] for o in options if fold_vi(o["text"]) == fsub]
    if len(exact) == 1:
        return exact[0]
    matches = [o["id"] for o in options if fsub in fold_vi(o["text"])]
    assert len(matches) == 1, f"Expected 1 match for {sub!r}, got {matches} in {[o['text'] for o in options]}"
    return matches[0]


# ---------------------------------------------------------------------------
# Main Builder
# ---------------------------------------------------------------------------

def main() -> int:
    mats_map = load_materials_map()
    chapter_ids, topic_to_chapter = load_chapters_and_topics()
    lessons_by_topic = load_lessons_by_topic()
    figs_map = load_figures_map()

    all_questions: list[dict[str, Any]] = []
    # Cross-exam dedup map: key = (folded_stem, sorted_folded_option_texts, sorted_fig_shas) -> question dict
    dedup_index: dict[tuple[str, tuple[str, ...], tuple[str, ...]], dict[str, Any]] = {}
    dedup_merges: list[tuple[str, str, str]] = []

    def assert_source_ref_valid(sr: dict[str, Any]) -> None:
        mid = sr["materialId"]
        assert mid in mats_map, f"Unknown materialId {mid}"
        pg = sr.get("pdfPage")
        if pg is not None:
            pc = int(mats_map[mid]["pageCount"])
            assert 1 <= pg <= pc, f"{mid} pdfPage {pg} out of 1..{pc}"

    def make_dedup_key(stem: str, options: list[dict[str, Any]], fig_refs: list[dict[str, Any]]) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        fs = fold_vi(stem)
        fopts = tuple(sorted(fold_vi(o["text"]) for o in options))
        fshas = tuple(sorted(figs_map[fr["id"]]["sha256"] for fr in fig_refs))
        return (fs, fopts, fshas)

    def register_question(q: dict[str, Any], exam_id: str, qnum_str: str, section: str | None = None, allow_cross_merge: bool = True) -> str:
        # Validate chapter & topic against live chapters.json
        assert q["chapterId"] in chapter_ids, f"Invalid chapterId {q['chapterId']}"
        assert topic_to_chapter.get(q["topicId"]) == q["chapterId"], (
            f"topicId {q['topicId']} not in {q['chapterId']}"
        )
        for sr in q["sourceRefs"]:
            assert_source_ref_valid(sr)
        for fr in q["figureRefs"]:
            if fr.get("sourceRef"):
                assert_source_ref_valid(fr["sourceRef"])

        # Check PII across all string fields
        check_no_pii(q["stem"] + " " + " ".join(o["text"] for o in q["options"]), q["id"])

        dk = make_dedup_key(q["stem"], q["options"], q["figureRefs"])
        is_generic = bool(GENERIC_DIAGRAM_STEM_RE.search(dk[0]))
        can_merge = allow_cross_merge and (not is_generic or len(dk[2]) > 0)

        if can_merge and dk in dedup_index:
            canon = dedup_index[dk]
            # Merge originalExamRefs without duplicate (examId, questionNumber)
            exam_ref: dict[str, Any] = {"examId": exam_id, "questionNumber": qnum_str}
            if section:
                exam_ref["section"] = section
            if not any(r["examId"] == exam_id and r["questionNumber"] == qnum_str for r in canon["originalExamRefs"]):
                canon["originalExamRefs"].append(exam_ref)
            # Merge sourceRefs without duplicate (materialId, pdfPage, originalQuestionNumber)
            for sr in q["sourceRefs"]:
                if not any(
                    r["materialId"] == sr["materialId"]
                    and r.get("pdfPage") == sr.get("pdfPage")
                    and r.get("originalQuestionNumber") == sr.get("originalQuestionNumber")
                    for r in canon["sourceRefs"]
                ):
                    canon["sourceRefs"].append(sr)
            # Promote sourceType if a real final exam also contains this question
            if q["sourceType"] == "ORIGINAL_FINAL_EXAM" and canon["sourceType"] != "ORIGINAL_FINAL_EXAM":
                canon["sourceType"] = "ORIGINAL_FINAL_EXAM"
            dedup_merges.append((q["id"], canon["id"], f"{exam_id}#Q{qnum_str}"))
            return canon["id"]

        exam_ref = {"examId": exam_id, "questionNumber": qnum_str}
        if section:
            exam_ref["section"] = section
        q["originalExamRefs"] = [exam_ref]
        all_questions.append(q)
        dedup_index[dk] = q
        return q["id"]

    # =========================================================================
    # EXAM 1: it3180-exam-20252-sample (it3180-mat-080, 54 MCQ, AMC A-32)
    # =========================================================================
    raw_m80 = extract_amc_pdf(
        find_source_pdf("đề mẫu kì 20252.pdf"),
        max_page=8,
        parsed_ref_path=WORK_PARSED / "it3180-mat-080.json",
    )
    assert len(raw_m80) == 54
    order_m80: list[str] = []
    for item in raw_m80:
        qn = item["qnum"]
        fig_refs = []
        if qn in M80_FIGURES:
            fid, alt, cap, kind = M80_FIGURES[qn]
            fig_refs.append(make_figure_ref(figs_map, fid, alt, cap, kind, "it3180-mat-080", item["page"], str(qn)))
        concept = classify_concept(item["stem"], item["options"])
        qtype = "multiple_choice" if len(item["correctOptionIds"]) >= 2 else "single_choice"
        prov_label = f"Khóa đáp án AMC chính thức (Đề mẫu IT3180 20252 Mã đề A-32, it3180-mat-080, tr. {item['page']}, khớp 100% ô tô đậm & phiếu OMR)"
        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], item["options"], item["correctOptionIds"], "VERIFIED", concept, prov_label, bool(fig_refs)
        )
        src_ref = {
            "materialId": "it3180-mat-080",
            "pdfPage": item["page"],
            "originalQuestionNumber": f"Câu {qn}",
            "evidenceType": "EXAM_PAPER",
        }
        q_obj: dict[str, Any] = {
            "id": f"it3180-q-m80-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": qtype,
            "stem": item["stem"],
            "options": item["options"],
            "correctOptionIds": item["correctOptionIds"],
            "verificationStatus": "VERIFIED",
            "answerProvenance": {
                "basis": "OFFICIAL_KEY",
                "primarySource": {
                    "materialId": "it3180-mat-080",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn}",
                    "evidenceType": "ANSWER_KEY",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": (
                    "Đáp án trích từ ô vuông tô đen AMC LaTeX nội tuyến và đối chiếu khớp 54/54 (0 sai lệch) "
                    "với bảng tô đáp án OMR cuối đề (it3180-mat-080, tr. 9–10)."
                ),
                "scriptVerified": True,
            },
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], item["options"], qtype, bool(fig_refs)),
            "sourceType": "ORIGINAL_OTHER_SOURCE",
            "sourceRefs": [src_ref],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": fig_refs,
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["de-mau-20252", "amc-official"])),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(item["options"], qtype):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-20252-sample", str(qn))
        order_m80.append(cid)

    # =========================================================================
    # EXAM 2: it3180-exam-it4082e-review (it3180-mat-076, 94 MCQ, AMC Corrected #1)
    # =========================================================================
    raw_m76 = extract_amc_pdf(
        find_source_pdf("ôn tập trắc nghiệm.pdf"),
        max_page=14,
        parsed_ref_path=WORK_PARSED / "it3180-mat-076.json",
    )
    assert len(raw_m76) == 94
    order_m76: list[str] = []
    for item in raw_m76:
        qn = item["qnum"]
        fig_refs = []
        if qn in M76_FIGURES:
            fid, alt, cap, kind = M76_FIGURES[qn]
            fig_refs.append(make_figure_ref(figs_map, fid, alt, cap, kind, "it3180-mat-076", item["page"], str(qn)))
        concept = classify_concept(item["stem"], item["options"], forced_ch_num=item["chapterNum"])
        qtype = "multiple_choice" if len(item["correctOptionIds"]) >= 2 else "single_choice"
        prov_label = f"Khóa đáp án AMC bản Corrected chính thức (IT4082E/IT3180, it3180-mat-076, tr. {item['page']}, khớp 94/94 OMR)"
        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], item["options"], item["correctOptionIds"], "VERIFIED", concept, prov_label, bool(fig_refs)
        )
        vnotes = (
            "Đáp án từ bản AMC 'Corrected' (Mã đề 1, học phần IT4082E song ngữ cùng đề cương C1–C9 với IT3180), "
            "đối chiếu khớp 94/94 (0 sai lệch) giữa ô tô đen nội tuyến và phiếu OMR (tr. 15–16)."
        )
        if item.get("typoNote"):
            vnotes += " " + item["typoNote"]
        src_ref = {
            "materialId": "it3180-mat-076",
            "pdfPage": item["page"],
            "originalQuestionNumber": f"Câu {qn}",
            "evidenceType": "EXAM_PAPER",
        }
        if item.get("chapterHeading"):
            src_ref["section"] = item["chapterHeading"]
        q_obj = {
            "id": f"it3180-q-m76-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": qtype,
            "stem": item["stem"],
            "options": item["options"],
            "correctOptionIds": item["correctOptionIds"],
            "verificationStatus": "VERIFIED",
            "answerProvenance": {
                "basis": "OFFICIAL_KEY",
                "primarySource": {
                    "materialId": "it3180-mat-076",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn}",
                    "evidenceType": "ANSWER_KEY",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": vnotes,
                "scriptVerified": True,
            },
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], item["options"], qtype, bool(fig_refs)),
            "sourceType": "ORIGINAL_OTHER_SOURCE",
            "sourceRefs": [src_ref],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": fig_refs,
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["it4082e-bilingual", "amc-official"])),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(item["options"], qtype):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-it4082e-review", str(qn), section=item.get("chapterHeading"))
        if cid not in order_m76:
            order_m76.append(cid)

    # =========================================================================
    # EXAM 3: it3180-exam-lms-final (it3180-mat-063, 50 raw slots -> unique)
    # =========================================================================
    raw_m63 = extract_m63()
    order_m63: list[str] = []
    m63_repeat_notes: list[str] = []
    m63_seen_in_exam: dict[str, int] = {}
    for item in raw_m63:
        qn = item["qnum"]
        fig_refs = []
        if qn in M63_FIGURES:
            fid, alt, cap, kind = M63_FIGURES[qn]
            fig_refs.append(make_figure_ref(figs_map, fid, alt, cap, kind, "it3180-mat-063", item["page"], str(qn)))
        concept = classify_concept(item["stem"], item["options"])
        qtype = item["qtype"]
        prov_label = f"Khóa phản hồi chính thức Moodle LMS ('The correct answer(s)', 200/200 điểm, it3180-mat-063, tr. {item['page']})"
        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], item["options"], item["correctOptionIds"], "VERIFIED", concept, prov_label, bool(fig_refs)
        )
        src_ref = {
            "materialId": "it3180-mat-063",
            "pdfPage": item["page"],
            "originalQuestionNumber": f"Câu {qn}",
            "evidenceType": "QUIZ",
        }
        q_obj = {
            "id": f"it3180-q-m63-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": qtype,
            "stem": item["stem"],
            "options": item["options"],
            "correctOptionIds": item["correctOptionIds"],
            "verificationStatus": "VERIFIED",
            "answerProvenance": {
                "basis": "EMBEDDED_LMS_KEY",
                "primarySource": {
                    "materialId": "it3180-mat-063",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn}",
                    "evidenceType": "ANSWER_KEY",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": (
                    "Xác minh từ phản hồi chấm điểm chính thức 10.00/10.00 (200/200) trên Moodle LMS HUST "
                    "(BL-IT4082-156722, kì 20242, dấu tick xanh và dòng 'The correct answer is/are')."
                ),
                "scriptVerified": True,
            },
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], item["options"], qtype, bool(fig_refs)),
            "sourceType": "ORIGINAL_QUIZ",
            "sourceRefs": [src_ref],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": fig_refs,
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["lms-final-20242", "moodle-key"] + (["multi-select"] if qtype == "multiple_choice" else []))),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(item["options"], qtype):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-lms-final", str(qn))
        if cid in m63_seen_in_exam:
            m63_repeat_notes.append(f"Câu {qn} trùng nguyên văn với Câu {m63_seen_in_exam[cid]}")
        else:
            m63_seen_in_exam[cid] = qn
            order_m63.append(cid)

    # Build authoritative LMS key index for verifying m67 & m74
    lms_official_idx = build_lms_official_index(raw_m63)

    # =========================================================================
    # EXAMS 4 & 5: it3180-exam-20191-final (m82) & it3180-exam-20201-final (m83)
    # =========================================================================
    raw_m82 = extract_word_20(find_source_pdf("De-1-20191.doc.pdf"))
    raw_m83 = extract_word_20(find_source_pdf("De-2-20201.pdf"))

    # Match m83 questions 1-to-1 with m82 by folded stem
    m82_by_fstem = {fold_vi(q["stem"]): q for q in raw_m82}
    m83_match_by_m82_qnum: dict[int, dict[str, Any]] = {}
    for q83 in raw_m83:
        m82_item = m82_by_fstem.get(fold_vi(q83["stem"]))
        assert m82_item is not None, f"m83 Q{q83['qnum']} did not match m82 stem: {q83['stem']}"
        m83_match_by_m82_qnum[m82_item["qnum"]] = q83
    assert len(m83_match_by_m82_qnum) == 20

    order_m82: list[str] = []
    m82_qnum_to_canon_id: dict[int, str] = {}
    for item in raw_m82:
        qn = item["qnum"]
        q83 = m83_match_by_m82_qnum[qn]
        status, basis, slide_mid, slide_pg, ans_sub, vnote = M82_VERIFICATION[qn]
        concept = classify_concept(item["stem"], item["options"])

        correct_ids: list[str] = []
        competing: list[dict[str, Any]] | None = None
        competing_notes: str | None = None

        if status == "CONFLICTING":
            # Map both red-marked texts onto m82's option IDs
            m82_red_text = next((o["text"] for o in item["options"] if o["id"] in item["redIds"]), "")
            m83_red_text = next((o["text"] for o in q83["options"] if o["id"] in q83["redIds"]), "")
            opt_id_82 = item["redIds"][0]
            opt_id_83 = next(o["id"] for o in item["options"] if fold_vi(o["text"]) == fold_vi(m83_red_text))
            assert opt_id_82 != opt_id_83
            if qn == 3:
                competing = [
                    {
                        "optionIds": [opt_id_83],
                        "sourceLabel": f"Đề 2 20201 (it3180-mat-083, Câu {q83['qnum']}, tô đỏ) + Slide C7.1 (it3180-mat-032, tr. 5)",
                        "materialId": "it3180-mat-083",
                        "pdfPage": q83["page"],
                        "rationale": f"Chọn “{m83_red_text}”: phù hợp với định nghĩa giai đoạn thiết kế phần mềm trong slide C7.1 (tr. 5) và C2.1 (tr. 12).",
                    },
                    {
                        "optionIds": [opt_id_82],
                        "sourceLabel": f"Đề 1 20191 (it3180-mat-082, Câu {qn}, tô đỏ sinh viên)",
                        "materialId": "it3180-mat-082",
                        "pdfPage": item["page"],
                        "rationale": f"Bản sinh viên tô đỏ “{m82_red_text}” — nhiều khả năng nhầm lẫn với vai trò của giai đoạn kiểm thử/thẩm định (Validation/Verification).",
                    },
                ]
            else:  # qn == 15
                competing = [
                    {
                        "optionIds": [opt_id_82],
                        "sourceLabel": f"Đề 1 20191 (it3180-mat-082, Câu {qn}, tô đỏ sinh viên)",
                        "materialId": "it3180-mat-082",
                        "pdfPage": item["page"],
                        "rationale": f"Bản sinh viên tô đỏ “{m82_red_text}” (cho rằng biểu diễn luồng dữ liệu là đặc trưng của pha phân tích DFD hơn là riêng thiết kế cấu trúc).",
                    },
                    {
                        "optionIds": [opt_id_83],
                        "sourceLabel": f"Đề 2 20201 (it3180-mat-083, Câu {q83['qnum']}, tô đỏ sinh viên)",
                        "materialId": "it3180-mat-083",
                        "pdfPage": q83["page"],
                        "rationale": f"Bản sinh viên tô đỏ “{m83_red_text}” (vì biểu đồ cấu trúc cũng thể hiện phân rã thủ tục kèm luồng dữ liệu truyền giữa các thủ tục).",
                    },
                ]
            competing_notes = vnote
        else:
            assert ans_sub is not None
            correct_ids = [find_opt_by_sub(item["options"], ans_sub)]

        prov_label = (
            f"Slide {slide_mid} tr. {slide_pg} & khớp đánh dấu đỏ mat-082/083"
            if status == "VERIFIED" and slide_mid
            else f"Đánh dấu đỏ cộng đồng sinh viên trên mat-082 (tr. {item['page']}) / mat-083 (tr. {q83['page']})"
        )
        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], item["options"], correct_ids, status, concept, prov_label, False, competing_notes
        )

        prov_obj: dict[str, Any] = {
            "basis": basis,
            "verifiedBy": VERIFIED_BY,
            "verifiedAt": VERIFIED_AT,
            "verificationNotes": vnote,
            "scriptVerified": False,
        }
        if status == "VERIFIED" and slide_mid and slide_pg:
            prov_obj["primarySource"] = {
                "materialId": slide_mid,
                "pdfPage": slide_pg,
                "evidenceType": "SLIDE",
            }
        elif status == "PROVISIONAL":
            prov_obj["primarySource"] = {
                "materialId": "it3180-mat-083" if not item["redIds"] else "it3180-mat-082",
                "pdfPage": q83["page"] if not item["redIds"] else item["page"],
                "originalQuestionNumber": f"Câu {q83['qnum'] if not item['redIds'] else qn}",
                "evidenceType": "EXAM_PAPER",
            }
        if competing:
            prov_obj["competingAnswers"] = competing

        q_obj = {
            "id": f"it3180-q-m82-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": "single_choice",
            "stem": item["stem"],
            "options": item["options"],
            "correctOptionIds": correct_ids,
            "verificationStatus": status,
            "answerProvenance": prov_obj,
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], item["options"], "single_choice", False),
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "sourceRefs": [
                {
                    "materialId": "it3180-mat-082",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn}",
                    "section": "Phần 1: Trắc nghiệm (4 điểm)",
                    "evidenceType": "EXAM_PAPER",
                },
                {
                    "materialId": "it3180-mat-083",
                    "pdfPage": q83["page"],
                    "originalQuestionNumber": f"Câu {q83['qnum']}",
                    "section": "Phần 1: Trắc nghiệm (4 điểm)",
                    "evidenceType": "EXAM_PAPER",
                },
            ],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": [],
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["de-thi-that-20191", "de-thi-that-20201"])),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(item["options"], "single_choice"):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-20191-final", str(qn), section="Phần 1: Trắc nghiệm (4 điểm)")
        order_m82.append(cid)
        m82_qnum_to_canon_id[qn] = cid

    # Wire Exam 5 (20201 Đề 2, it3180-mat-083) in its exact 1..20 shuffled order pointing to canonical IDs
    order_m83: list[str] = []
    q_by_id = {q["id"]: q for q in all_questions}
    for q83 in raw_m83:
        m82_item = m82_by_fstem[fold_vi(q83["stem"])]
        cid = m82_qnum_to_canon_id[m82_item["qnum"]]
        canon = q_by_id[cid]
        if not any(r["examId"] == "it3180-exam-20201-final" and r["questionNumber"] == str(q83["qnum"]) for r in canon["originalExamRefs"]):
            canon["originalExamRefs"].append({
                "examId": "it3180-exam-20201-final",
                "questionNumber": str(q83["qnum"]),
                "section": "Phần 1: Trắc nghiệm (4 điểm)",
            })
        order_m83.append(cid)

    # =========================================================================
    # EXAM 6: it3180-exam-20221-kip31-final (it3180-mat-067, 45 slots -> 44 unique)
    # =========================================================================
    raw_m67 = extract_edx_pdf(find_source_pdf("cuối kì 20221.pdf"), 1, 19)
    assert len(raw_m67) == 45

    M67_MANUAL: dict[int, tuple[str, str, str | None, int | None, str | None, str]] = {
        5: ("CONFLICTING", "CONFLICTING_SOURCES", "it3180-mat-015", 5, None, "Bài nộp MOOC chưa chấm (kết quả ẩn): nút chọn xanh chọn phương án có 'ràng buộc chất lượng, thời hạn, kinh phí', trong khi khoanh mực đỏ tay chọn định nghĩa PMBOK ngắn gọn ('có thời hạn… duy nhất', slide C4.1 tr. 5)."),
        6: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Câu sơ đồ lớp Tenant/Flat/Leasing Contract trong đề MOOC 20221 chưa công bố đáp án chính thức (nút xanh chỉ là lựa chọn chưa chấm của sinh viên)."),
        7: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-034", 1, "tất cả các mục trên", "Cả lựa chọn xanh và khoanh đỏ trên đề MOOC 20221 đều chọn 'Tất cả các mục trên', phù hợp vai trò thiết kế chi tiết trong slide C7.3; chưa có khóa chính thức."),
        8: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-010", 9, "incremental & iterative", "Khớp slide C2.4 (tr. 9) & C3.1: Agile kết hợp hai mô hình tăng trưởng (Incremental) và lặp (Iterative)."),
        11: ("CONFLICTING", "CONFLICTING_SOURCES", "it3180-mat-014", 7, None, "Theo Scrum Guide chuẩn (C3.4), Scrum không định nghĩa chức danh riêng 'Kỹ sư kiểm thử (Tester)' (chỉ có PO, Scrum Master, Developers); tuy nhiên bài làm sinh viên trên MOOC lại chọn 'Tìm lỗi của thành phần phát triển trong sprint hiện tại'."),
        13: ("PROVISIONAL", "COMMUNITY_OR_STUDENT_KEY", "it3180-mat-019", 12, "baseline là cơ sở để phát triển hệ thống", "Tạm thời theo lựa chọn xanh & khoanh đỏ của sinh viên (chỉ 3 phương án trong PDF gốc); chưa có khóa MOOC chính thức."),
        19: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-050", 12, "mức độ ưu tiên của bug", "Định nghĩa chuẩn SQA/ISTQB: Priority (mức ưu tiên) quyết định bug nào cần sửa trước; Severity đo mức độ ảnh hưởng kỹ thuật."),
        23: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Đề MOOC 20221 không công bố đáp án chính thức; giữa 'Thiết kế chương trình, dữ liệu và giao diện' và 'xây dựng mô hình vật lý…' cần khóa gốc của bộ môn để phân định."),
        25: ("VERIFIED", "EMBEDDED_LMS_KEY", "it3180-mat-064", 56, "evolutionary prototype", "Ảnh sơ đồ it3180-fig-m67-p10-01 trùng khớp từng pixel (MAE = 0.00) với it3180-fig-m64-p56-01; đáp án Moodle LMS chính thức là 'Evolutionary Prototype' (lưu ý nút xanh sinh viên trên mat-067 chọn sai 'Incremental Prototype')."),
        27: ("VERIFIED", "EMBEDDED_LMS_KEY", "it3180-mat-063", 8, "kiến trúc phân lớp", "Ảnh sơ đồ trùng khớp SHA-256 tuyệt đối với it3180-mat-063 tr. 8 (Câu 19); đáp án Moodle LMS chính thức là 'Kiến trúc phân lớp'."),
        29: ("CONFLICTING", "CONFLICTING_SOURCES", "it3180-mat-014", 7, None, "Trùng nguyên văn với Câu 11 (#bc259d) trong cùng đề MOOC 20221."),
        31: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-017", 23, "forward pass", "Định nghĩa toán học chuẩn PERT/CPM: Forward Pass duyệt xuôi từ nút đầu đến nút cuối để tính EST và EFT."),
        34: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Câu sơ đồ lớp A/A1/A2/B trong đề MOOC 20221 chưa công bố đáp án chính thức và không có bản trùng khớp trong ngân hàng LMS có khóa."),
        35: ("VERIFIED", "EMBEDDED_LMS_KEY", "it3180-mat-063", 14, "throwaway prototype", "Ảnh sơ đồ it3180-fig-m67-p14-02 trùng khớp từng pixel (MAE = 0.00) với it3180-fig-m63-p14-01 (và SHA-256 mat-064 tr. 57); đáp án Moodle LMS chính thức là 'Throwaway Prototype' (lưu ý nút xanh sinh viên chọn sai 'Requirement Prototype')."),
        36: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Câu 4 phương án ảnh UML Use Case ('mother cooks dinner'): cả hai bản xuất LMS (mat-064 tr. 125 và mat-061) đều là lượt trả lời sai (0/1) với dòng đáp án dạng ảnh bị khuyết, nên giữ trạng thái UNVERIFIED."),
        40: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Đề MOOC 20221 ẩn kết quả chấm; chưa có khóa LMS/slide khớp nguyên văn giữa kiểm soát mọi pha vòng đời và ngăn xung đột thay đổi."),
        43: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-022", 18, "git checkout new-email", "Khớp trực tiếp slide C5.4 (it3180-mat-022, tr. 18): lệnh chuyển nhánh là `git checkout [branch]`."),
        45: ("VERIFIED", "EMBEDDED_LMS_KEY", "it3180-mat-064", 84, "quản lý thay đổi", "Khớp nguyên văn thân câu hỏi với Moodle LMS (it3180-mat-064, tr. 84: 'Kiểm soát thay đổi (Change control)'); lưu ý nút xanh sinh viên trên mat-067 chọn sai 'Nhận dạng mục cấu hình'."),
    }

    M67_SINGLE_FIG: dict[int, tuple[str, str, str, str]] = {
        6: ("it3180-fig-m67-p03-01", "Biểu đồ lớp UML gồm Tenant, Flat và Leasing Contract", "Hình minh họa Câu 6 — Biểu đồ lớp Leasing Contract (Đề CK 20221, tr. 3).", "UML_DIAGRAM"),
        25: ("it3180-fig-m67-p10-01", "Sơ đồ mô hình chế thử tiến hóa (Câu 25)", "Hình minh họa Câu 25 — Mô hình chế thử (Đề CK 20221, tr. 10).", "ORIGINAL_CROP"),
        27: ("it3180-fig-m67-p11-01", "Sơ đồ kiến trúc đơn giản của một hệ điều hành", "Hình minh họa Câu 27 — Kiến trúc hệ điều hành (Đề CK 20221, tr. 11).", "ORIGINAL_CROP"),
        34: ("it3180-fig-m67-p14-01", "Biểu đồ lớp UML gồm các lớp A, A1, A2 và B", "Hình minh họa Câu 34 — Biểu đồ lớp A/A1/A2/B (Đề CK 20221, tr. 14).", "UML_DIAGRAM"),
        35: ("it3180-fig-m67-p14-02", "Sơ đồ mô hình chế thử bỏ đi (Câu 35)", "Hình minh họa Câu 35 — Mô hình chế thử (Đề CK 20221, tr. 14).", "ORIGINAL_CROP"),
    }

    order_m67: list[str] = []
    m67_seen_in_exam: dict[str, int] = {}
    m67_repeat_notes: list[str] = []

    for item in raw_m67:
        qn = item["qnum"]
        opts = [{"id": o["id"], "label": o["label"], "text": o["text"]} for o in item["options"]]
        fig_refs: list[dict[str, Any]] = []
        if qn in M67_SINGLE_FIG:
            fid, alt, cap, kind = M67_SINGLE_FIG[qn]
            fig_pg = 14 if qn == 34 else item["page"]
            fig_refs.append(make_figure_ref(figs_map, fid, alt, cap, kind, "it3180-mat-067", fig_pg, str(qn)))
        elif qn == 36:
            # 4 option-level UML Use Case images on page 15
            for idx_opt, lbl in enumerate(("A", "B", "C", "D"), 1):
                fid = f"it3180-fig-m67-p15-0{idx_opt}"
                opts[idx_opt - 1]["figureId"] = fid
                fig_refs.append(make_figure_ref(
                    figs_map, fid,
                    f"Sơ đồ Use Case UML 2.0 phương án {lbl} (tình huống mẹ và con gái nấu bữa tối)",
                    f"Phương án {lbl} — Sơ đồ Use Case UML 2.0 (Đề CK 20221, tr. 15).",
                    "UML_DIAGRAM", "it3180-mat-067", 15, str(qn),
                ))

        concept = classify_concept(item["stem"], opts)
        blue_ids = [o["id"] for o in item["options"] if o["blue"]]
        ink_ids = [o["id"] for o in item["options"] if o["ink"]]

        competing = None
        competing_notes = None
        if qn in M67_MANUAL:
            status, basis, ref_mid, ref_pg, ans_sub, vnote = M67_MANUAL[qn]
            if status == "CONFLICTING":
                correct_ids = []
                if qn == 5:
                    oid_a = next(
                        o["id"] for o in opts
                        if "thời hạn" in o["text"].lower() and "luôn thành công" not in o["text"].lower()
                    )
                    oid_d = find_opt_by_sub(opts, "ràng buộc về chất lượng")
                    competing = [
                        {
                            "optionIds": [oid_a],
                            "sourceLabel": "Khoanh mực đỏ trên đề + Slide C4.1 (it3180-mat-015, tr. 5)",
                            "materialId": "it3180-mat-015",
                            "pdfPage": 5,
                            "rationale": "Định nghĩa chuẩn PMBOK trong slide C4.1: dự án là nỗ lực/tập công việc có thời hạn nhằm tạo ra sản phẩm, dịch vụ hay kết quả duy nhất.",
                        },
                        {
                            "optionIds": [oid_d],
                            "sourceLabel": "Nút chọn xanh chưa chấm của sinh viên (it3180-mat-067, tr. 3)",
                            "materialId": "it3180-mat-067",
                            "pdfPage": 3,
                            "rationale": "Nhấn mạnh thêm bộ ba ràng buộc chất lượng – thời hạn – kinh phí, nhưng không nêu rõ cụm 'có thời hạn' ở đầu câu như PMBOK.",
                        },
                    ]
                else:  # qn 11 / 29
                    oid_no_role = find_opt_by_sub(opts, "không có vai trò kĩ sư kiểm thử")
                    oid_find_bug = find_opt_by_sub(opts, "tìm lỗi của thành phần phát triển")
                    competing = [
                        {
                            "optionIds": [oid_no_role],
                            "sourceLabel": "Scrum Guide & Slide C3.4 (it3180-mat-014, tr. 7)",
                            "materialId": "it3180-mat-014",
                            "pdfPage": 7,
                            "rationale": "Scrum chỉ quy định 3 vai trò chính thức (Product Owner, Scrum Master, Development Team liên chức năng), không tách riêng vai trò Tester.",
                        },
                        {
                            "optionIds": [oid_find_bug],
                            "sourceLabel": f"Lựa chọn chưa chấm của sinh viên (it3180-mat-067, tr. {item['page']})",
                            "materialId": "it3180-mat-067",
                            "pdfPage": item["page"],
                            "rationale": "Diễn giải theo công việc thực tế của thành viên đảm nhận kiểm thử trong Sprint (tìm lỗi sản phẩm gia tăng hiện tại).",
                        },
                    ]
                competing_notes = vnote
            elif status == "UNVERIFIED":
                correct_ids = []
            else:
                assert ans_sub is not None
                correct_ids = [find_opt_by_sub(opts, ans_sub)]
            prov_obj: dict[str, Any] = {
                "basis": basis,
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": vnote,
                "scriptVerified": basis == "EMBEDDED_LMS_KEY",
            }
            if ref_mid and ref_pg and status != "UNVERIFIED":
                prov_obj["primarySource"] = {
                    "materialId": ref_mid,
                    "pdfPage": ref_pg,
                    "evidenceType": "ANSWER_KEY" if basis == "EMBEDDED_LMS_KEY" else "SLIDE",
                }
            if competing:
                prov_obj["competingAnswers"] = competing
            prov_label = f"{ref_mid} tr. {ref_pg}" if ref_mid else f"it3180-mat-067 tr. {item['page']} (MOOC ungraded)"
        else:
            hit = find_exact_lms_key(lms_official_idx, item["stem"], opts)
            assert hit is not None, f"m67 Q{qn} #{item['code']} expected official LMS match: {item['stem']}"
            correct_ids, ref_mid, ref_pg, j_score = hit
            status = "VERIFIED"
            disagree_note = (
                " (Lưu ý: nút chọn xanh chưa chấm của sinh viên trên PDF gốc khác với khóa LMS chính thức.)"
                if blue_ids and sorted(blue_ids) != sorted(correct_ids)
                else ""
            )
            prov_obj = {
                "basis": "EMBEDDED_LMS_KEY",
                "primarySource": {
                    "materialId": ref_mid,
                    "pdfPage": ref_pg,
                    "evidenceType": "ANSWER_KEY",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": (
                    f"Đề MOOC 20221 ẩn đáp án, nhưng thân câu hỏi và phương án khớp chính xác (Jaccard={j_score:.2f}) "
                    f"với câu có phản hồi Moodle LMS chính thức tại {ref_mid} (tr. {ref_pg}).{disagree_note}"
                ),
                "scriptVerified": True,
            }
            prov_label = f"Khóa Moodle LMS chính thức ({ref_mid}, tr. {ref_pg})"

        qtype = "multiple_choice" if len(correct_ids) >= 2 else "single_choice"
        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], opts, correct_ids, status, concept, prov_label, bool(fig_refs), competing_notes
        )
        q_obj = {
            "id": f"it3180-q-m67-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": qtype,
            "stem": item["stem"],
            "options": opts,
            "correctOptionIds": correct_ids,
            "verificationStatus": status,
            "answerProvenance": prov_obj,
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], opts, qtype, bool(fig_refs)),
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "sourceRefs": [
                {
                    "materialId": "it3180-mat-067",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn} (#{item['code']})",
                    "evidenceType": "EXAM_PAPER",
                }
            ],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": fig_refs,
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["de-thi-that-20221", "kip-3-1", "mooc"])),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(opts, qtype):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-20221-kip31-final", f"{qn} (#{item['code']})")
        if cid in m67_seen_in_exam:
            m67_repeat_notes.append(f"Câu {qn} (#{item['code']}) trùng nguyên văn với Câu {m67_seen_in_exam[cid]}")
        else:
            m67_seen_in_exam[cid] = qn
            order_m67.append(cid)

    # =========================================================================
    # EXAM 7: it3180-exam-20221-mock (it3180-mat-074: 20 text p.16-22 + 4 unique OCR p.1-15)
    # =========================================================================
    raw_m74_text = extract_edx_pdf(find_source_pdf("thi thử kì 20221.pdf"), 16, 22)
    assert len(raw_m74_text) == 20

    # Verify the 4 clean unique OCR items from .work/ocr/it3180-mat-074.json (p.2, p.9, p.12, p.14)
    ocr74 = json.loads((WORK_OCR / "it3180-mat-074.json").read_text(encoding="utf-8"))
    ocr74_text_by_page = {int(p["page"]): p["text"] for p in ocr74["pages"]}
    assert "68efcc" in ocr74_text_by_page[2].lower()
    assert "411655" in ocr74_text_by_page[9].lower()
    assert "ead9e2" in ocr74_text_by_page[12].lower()
    assert "cd5ae0" in ocr74_text_by_page[14].lower()

    extra_m74_ocr: list[dict[str, Any]] = [
        {
            "qnum": 21, "code": "68efcc", "page": 2, "from_ocr": True,
            "stem": "Lựa chọn nào là quá trình mà mã nguồn (và cả thiết kế) được xem xét lại bởi một người (hoặc một nhóm người) khác thay vì chính tác giả?",
            "options": [
                {"id": "opt-a", "label": "A", "text": "Kiểm thử đơn vị", "blue": False, "ink": False},
                {"id": "opt-b", "label": "B", "text": "Tái cấu trúc mã nguồn", "blue": False, "ink": False},
                {"id": "opt-c", "label": "C", "text": "Gỡ lỗi mã nguồn", "blue": False, "ink": False},
                {"id": "opt-d", "label": "D", "text": "Đánh giá mã nguồn", "blue": False, "ink": False},
            ],
        },
        {
            "qnum": 22, "code": "411655", "page": 9, "from_ocr": True,
            "stem": "Mục tiêu của bước phân tích yêu cầu trong quy trình xây dựng phần mềm là:",
            "options": [
                {"id": "opt-a", "label": "A", "text": "Kiểm tra độ chính xác của chương trình so với yêu cầu", "blue": False, "ink": False},
                {"id": "opt-b", "label": "B", "text": "Chuyển các yêu cầu của hệ thống thành mã nguồn chương trình", "blue": False, "ink": False},
                {"id": "opt-c", "label": "C", "text": "Xác định xem hệ thống hiện tại đã làm được những gì, làm như thế nào, còn tồn tại các vấn đề gì", "blue": False, "ink": False},
                {"id": "opt-d", "label": "D", "text": "Trực quan hóa các module chương trình", "blue": False, "ink": False},
            ],
        },
        {
            "qnum": 23, "code": "ead9e2", "page": 12, "from_ocr": True,
            "stem": "Kiểm thử chấp nhận được thực hiện ở phía khách hàng, tại môi trường làm việc của khách hàng được gọi là:",
            "options": [
                {"id": "opt-a", "label": "A", "text": "Kiểm thử beta", "blue": False, "ink": False},
                {"id": "opt-b", "label": "B", "text": "Kiểm thử hộp xám", "blue": False, "ink": False},
                {"id": "opt-c", "label": "C", "text": "Kiểm thử hồi quy", "blue": False, "ink": False},
                {"id": "opt-d", "label": "D", "text": "Kiểm thử hộp trắng", "blue": False, "ink": False},
            ],
        },
        {
            "qnum": 24, "code": "cd5ae0", "page": 14, "from_ocr": True,
            "stem": "Lựa chọn nào sau đây không phải là một quy tắc cơ bản của phong cách lập trình tốt?",
            "options": [
                {"id": "opt-a", "label": "A", "text": "Chú thích cho từng dòng lệnh trong mã nguồn", "blue": False, "ink": False},
                {"id": "opt-b", "label": "B", "text": "Mỗi function/method phải có một nhiệm vụ rõ ràng", "blue": False, "ink": False},
                {"id": "opt-c", "label": "C", "text": "Tuân thủ quy tắc đặt tên nhất quán, gợi nhớ, có tính miêu tả", "blue": False, "ink": False},
                {"id": "opt-d", "label": "D", "text": "Cấu trúc chương trình rõ ràng, dễ hiểu, khúc triết", "blue": False, "ink": False},
            ],
        },
    ]

    M74_MANUAL: dict[int, tuple[str, str, str | None, int | None, str | None, str]] = {
        2: ("PROVISIONAL", "INDEPENDENT_SOLVE", "it3180-mat-003", 9, "chi phí phát triển rất cao", "Slide C1.1 (tr. 9) xác nhận 3 đặc trưng còn lại (vô hình, không thoái hóa vật lý như phần cứng, thường xuyên thay đổi); chi phí phát triển không cố định là 'rất cao' với mọi phần mềm. Giữ PROVISIONAL do đề thi thử MOOC không công bố đáp án."),
        4: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-017", 23, "lft", "Định nghĩa chuẩn PERT/CPM: LFT (Latest Finish Time) là thời điểm hoàn thành muộn nhất không làm chậm tiến độ dự án."),
        5: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-014", 10, "thành phần gia tăng", "Khớp Scrum Guide & slide C3.4: sản phẩm bàn giao cuối mỗi Sprint là một Increment (thành phần gia tăng có khả năng phát hành của phần mềm)."),
        7: ("VERIFIED", "TEXTBOOK_OR_MATH_PROOF", "it3180-mat-022", 16, "fetch và merge", "Định nghĩa chính thức của Git (slide C5.4 tr. 16): `git pull` mặc định kết hợp `git fetch` và `git merge`."),
        8: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-017", 23, "ước lượng thời gian hoàn thành các công việc và đồ thị mạng", "Khớp slide C4.3 (tr. 23): phương pháp đường găng (CPM) cần đồ thị mạng quan hệ phụ thuộc và thời lượng ước lượng của từng công việc."),
        10: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Đề thi thử MOOC 20221 ẩn kết quả chấm và chưa có bản khớp nguyên văn trong ngân hàng LMS có khóa."),
        11: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-010", 9, "incremental & iterative", "Khớp slide C2.4 (tr. 9) & C3.1: Agile kết hợp mô hình tăng trưởng (Incremental) và mô hình lặp (Iterative)."),
        12: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Câu Đúng/Sai trên đề thi thử MOOC không công bố khóa gốc; cần phân biệt giữa định nghĩa bao phủ 100% câu lệnh khả đạt và trường hợp tồn tại câu lệnh chết (unreachable code) trong chương trình."),
        13: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-019", 8, "phiên bản của hệ thống", "Khớp slide C5.1 (tr. 8): SCM quản lý các phiên bản/cấu hình của hệ thống (không phải quản lý nhân sự hay chi phí dự án)."),
        14: ("UNVERIFIED", "NO_KEY_AVAILABLE", None, None, None, "Đề thi thử MOOC 20221 không công bố khóa chấm; các phương án về đánh giá UI lặp/theo giai đoạn rất sát nghĩa nên giữ UNVERIFIED."),
        20: ("VERIFIED", "LECTURER_SLIDE_PROOF", "it3180-mat-022", 18, "-b", "Khớp trực tiếp slide C5.4 (it3180-mat-022, tr. 18): `git checkout -b [new_branch]` tạo và chuyển sang nhánh mới."),
        21: ("VERIFIED", "EMBEDDED_LMS_KEY", "it3180-mat-063", 4, "đánh giá mã nguồn", "Trích từ Apple Vision OCR trang 2 (vector-outlined, #68efcc, cũng gặp ở #53313b tr. 13); khớp với câu kiểm tra rà soát/đánh giá mã nguồn (Code Review) trong Moodle LMS."),
    }

    order_m74: list[str] = []
    for item in raw_m74_text + extra_m74_ocr:
        qn = item["qnum"]
        opts = [{"id": o["id"], "label": o["label"], "text": o["text"]} for o in item["options"]]
        concept = classify_concept(item["stem"], opts)
        is_tf = len(opts) == 2 and {fold_vi(o["text"]) for o in opts} <= {"dung", "sai"}
        qtype = "true_false" if is_tf else "single_choice"
        from_ocr = bool(item.get("from_ocr"))

        if qn in M74_MANUAL:
            status, basis, ref_mid, ref_pg, ans_sub, vnote = M74_MANUAL[qn]
            correct_ids = [] if status == "UNVERIFIED" else [find_opt_by_sub(opts, ans_sub or "")]
            prov_obj = {
                "basis": basis,
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": vnote,
                "scriptVerified": basis == "EMBEDDED_LMS_KEY",
            }
            if ref_mid and ref_pg and status != "UNVERIFIED":
                prov_obj["primarySource"] = {
                    "materialId": ref_mid,
                    "pdfPage": ref_pg,
                    "evidenceType": "ANSWER_KEY" if basis == "EMBEDDED_LMS_KEY" else "SLIDE",
                }
            prov_label = f"{ref_mid} tr. {ref_pg}" if ref_mid else f"it3180-mat-074 tr. {item['page']}"
        else:
            hit = find_exact_lms_key(lms_official_idx, item["stem"], opts)
            assert hit is not None, f"m74 Q{qn} #{item['code']} missing LMS match: {item['stem']}"
            correct_ids, ref_mid, ref_pg, j_score = hit
            status = "VERIFIED"
            ocr_note = " (Trích qua Apple Vision OCR trang vector-outlined p.1–15, đối chiếu khớp nguyên văn bản text.)" if from_ocr else ""
            prov_obj = {
                "basis": "EMBEDDED_LMS_KEY",
                "primarySource": {
                    "materialId": ref_mid,
                    "pdfPage": ref_pg,
                    "evidenceType": "ANSWER_KEY",
                },
                "verifiedBy": VERIFIED_BY,
                "verifiedAt": VERIFIED_AT,
                "verificationNotes": f"Khớp chính xác (Jaccard={j_score:.2f}) với khóa Moodle LMS chính thức tại {ref_mid} (tr. {ref_pg}).{ocr_note}",
                "scriptVerified": True,
            }
            prov_label = f"Khóa Moodle LMS chính thức ({ref_mid}, tr. {ref_pg})"

        explanation, opt_expl, hints = build_pedagogy(
            item["stem"], opts, correct_ids, status, concept, prov_label, False
        )
        section_lbl = "Lượt OCR p.1–15 (bổ sung câu không trùng)" if from_ocr else "Lượt Full-text p.16–22"
        q_obj = {
            "id": f"it3180-q-m74-{qn:03d}",
            "subjectId": "it3180",
            "chapterId": concept["ch"],
            "topicId": concept["tp"],
            "questionType": qtype,
            "stem": item["stem"],
            "options": opts,
            "correctOptionIds": correct_ids,
            "verificationStatus": status,
            "answerProvenance": prov_obj,
            "explanation": explanation,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": estimate_difficulty(item["stem"], opts, qtype, False),
            "sourceType": "ORIGINAL_OTHER_SOURCE",
            "sourceRefs": [
                {
                    "materialId": "it3180-mat-074",
                    "pdfPage": item["page"],
                    "originalQuestionNumber": f"Câu {qn} (#{item['code']})",
                    "section": section_lbl,
                    "evidenceType": "EXAM_PAPER",
                }
            ],
            "relatedLessonIds": lessons_by_topic.get(concept["tp"], []),
            "figureRefs": [],
            "originalExamRefs": [],
            "tags": sorted(set(concept["tags"] + ["thi-thu-20221", "mooc"] + (["ocr-verified"] if from_ocr else []))),
            "contentVersion": "1.0.0",
            "answerContractVersion": 1,
        }
        if is_position_dependent(opts, qtype):
            q_obj["disableOptionShuffle"] = True
        cid = register_question(q_obj, "it3180-exam-20221-mock", f"{qn} (#{item['code']})", section=section_lbl)
        if cid not in order_m74:
            order_m74.append(cid)

    # =========================================================================
    # Build 7 OriginalExam Definitions (matching OriginalExamSchema strictly)
    # =========================================================================
    exam_defs: list[dict[str, Any]] = [
        {
            "id": "it3180-exam-20252-sample",
            "subjectId": "it3180",
            "title": "Đề mẫu thi cuối kỳ IT3180 — Kỳ 20252 (Mã đề A-32)",
            "semester": "20252",
            "academicYear": "2025-2026",
            "examCode": "A-32",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 54,
            "actualQuestionCount": len(order_m80),
            "answerKeyStatus": "COMPLETE_OFFICIAL",
            "durationMinutes": 60,
            "durationIsEstimated": False,
            "gradingNote": "54/54 câu trắc nghiệm chọn 1 đáp án đúng nhất, xác minh khớp 100% giữa ô tô đen AMC LaTeX nội tuyến và phiếu OMR (tr. 9–10). Thời lượng gốc ghi trên đề: 60 phút, không sử dụng tài liệu.",
            "sourceMaterialId": "it3180-mat-080",
            "pdfPageStart": 1,
            "pdfPageEnd": 10,
            "questionOrder": order_m80,
            "sourceType": "SAMPLE_EXAM",
        },
        {
            "id": "it3180-exam-it4082e-review",
            "subjectId": "it3180",
            "title": "Đề ôn tập trắc nghiệm song ngữ IT4082E / IT3180 (94 câu — Bản Corrected)",
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": "Mã đề 1 (Corrected)",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 94,
            "actualQuestionCount": len(order_m76),
            "answerKeyStatus": "COMPLETE_OFFICIAL",
            "durationMinutes": 90,
            "durationIsEstimated": True,
            "gradingNote": "Bộ đề ôn tập AMC song ngữ Việt–Anh của học phần IT4082E (cùng đề cương 9 chương C1–C9 với IT3180). 94/94 câu xác minh khớp 100% giữa ô tô đen nội tuyến và phiếu OMR (tr. 15–16). Đề gốc ghi 'xx phút', 90 phút là ước lượng luyện tập.",
            "sourceMaterialId": "it3180-mat-076",
            "pdfPageStart": 1,
            "pdfPageEnd": 16,
            "questionOrder": order_m76,
            "sourceType": "SAMPLE_EXAM",
        },
        {
            "id": "it3180-exam-lms-final",
            "subjectId": "it3180",
            "title": "Bài kiểm tra cuối kỳ Moodle LMS — BL-IT4082/IT3180 (Kỳ 20242)",
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": "BL-IT4082-156722",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 50,
            "actualQuestionCount": len(order_m63),
            "answerKeyStatus": "COMPLETE_OFFICIAL",
            "durationMinutes": 45,
            "durationIsEstimated": True,
            "gradingNote": "Đề xuất từ lượt thi đạt 10.00/10.00 (200/200) trên Moodle LMS HUST có sẵn dòng phản hồi 'The correct answer(s)'. Gồm 41 câu chọn 1 đáp án và 1 câu chọn nhiều đáp án (Câu 8). 8 vị trí trùng nguyên văn do Moodle rút ngẫu nhiên đã được gộp về 42 câu duy nhất.",
            "sourceMaterialId": "it3180-mat-063",
            "pdfPageStart": 1,
            "pdfPageEnd": 20,
            "questionOrder": order_m63,
            "missingQuestionNotes": [
                f"Đề LMS 50 câu gốc do Moodle rút ngẫu nhiên có {len(m63_repeat_notes)} vị trí trùng nguyên văn trong cùng lượt thi (đã giữ đủ số thứ tự trong originalExamRefs): " + "; ".join(m63_repeat_notes) + "."
            ],
            "sourceType": "ORIGINAL_QUIZ",
        },
        {
            "id": "it3180-exam-20191-final",
            "subjectId": "it3180",
            "title": "Đề thi cuối kỳ IT3180 — Kỳ 20191 (Đề 1 — Phần trắc nghiệm)",
            "semester": "20191",
            "academicYear": "2019-2020",
            "examCode": "Đề 1 (13/01/2020)",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 20,
            "actualQuestionCount": len(order_m82),
            "answerKeyStatus": "MIXED",
            "durationMinutes": 35,
            "durationIsEstimated": True,
            "gradingNote": "Đề thi thật gồm Phần 1: 20 câu trắc nghiệm (4 điểm, đã số hóa đủ 20/20) + Phần 2: Tự luận tình huống (6 điểm, ngoài phạm vi tự chấm). Lưu ý: đánh dấu chữ đỏ trong PDF là bài tô của sinh viên — chỉ những câu chứng minh rõ từ slide/giáo trình được gắn VERIFIED; 2 câu mâu thuẫn với bản 20201 (Câu 3 & Câu 15) gắn CONFLICTING và không auto-grade. Tổng thời gian cả đề gốc (gồm tự luận) là 90 phút.",
            "sourceMaterialId": "it3180-mat-082",
            "pdfPageStart": 1,
            "pdfPageEnd": 4,
            "questionOrder": order_m82,
            "missingQuestionNotes": [
                "Đã số hóa đầy đủ 20/20 câu Phần 1 (Trắc nghiệm, 4/10 điểm).",
                "Phần 2 (Tự luận tình huống, 6/10 điểm, tr. 3–4) không đưa vào chế độ tự chấm trắc nghiệm theo phạm vi sản phẩm; xem trực tiếp trong PDF gốc.",
            ],
            "sourceType": "ORIGINAL_FINAL_EXAM",
        },
        {
            "id": "it3180-exam-20201-final",
            "subjectId": "it3180",
            "title": "Đề thi cuối kỳ IT3180 — Kỳ 20201 (Đề 2 — Phần trắc nghiệm)",
            "semester": "20201",
            "academicYear": "2020-2021",
            "examCode": "Đề 2",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 20,
            "actualQuestionCount": len(order_m83),
            "answerKeyStatus": "MIXED",
            "durationMinutes": 35,
            "durationIsEstimated": True,
            "gradingNote": "Phần trắc nghiệm (4 điểm) dùng lại đúng 20 câu của Đề 1 20191 (it3180-mat-082) theo thứ tự câu & phương án đã đảo (liên kết chung ID canonical, không tính trùng trong ngân hàng câu hỏi). Đã đối chiếu với bản gộp it3180-mat-081. Phần tự luận (6 điểm) xem trực tiếp trên PDF gốc.",
            "sourceMaterialId": "it3180-mat-083",
            "pdfPageStart": 1,
            "pdfPageEnd": 3,
            "questionOrder": order_m83,
            "missingQuestionNotes": [
                "20/20 câu trắc nghiệm trùng nội dung với Đề 1 20191 (khác thứ tự câu/phương án); lưu chung câu canonical và giữ đúng thứ tự đề 20201 trong questionOrder.",
                "Phần 2 (Tự luận tình huống, 6/10 điểm, tr. 2–3) không auto-grade; xem trực tiếp trong PDF gốc.",
                "Ghi chú tài liệu gốc: tiêu đề PDF ghi 'Học kỳ 1 năm học 2020-2021' nhưng dòng ngày thi ghi '22/01/2020' và chân trang ghi '(Đề 1)'.",
            ],
            "sourceType": "ORIGINAL_FINAL_EXAM",
        },
        {
            "id": "it3180-exam-20221-kip31-final",
            "subjectId": "it3180",
            "title": "Đề thi cuối kỳ IT3180 — Kỳ 20221 (Kíp 3.1, MOOC daotao.ai)",
            "semester": "20221",
            "academicYear": "2022-2023",
            "examCode": "Kíp 3.1",
            "completeness": "COMPLETE",
            "expectedQuestionCount": 45,
            "actualQuestionCount": len(order_m67),
            "answerKeyStatus": "PARTIAL_KEY",
            "durationMinutes": 60,
            "durationIsEstimated": True,
            "gradingNote": "PDF gốc là bài làm sinh viên ở trạng thái 'ungraded, results hidden' (đã phát hiện 12+ câu nút chọn xanh của sinh viên sai so với khóa LMS!). Tuyệt đối không tin mù nút xanh: chỉ các câu khớp nguyên văn/ảnh pixel-identical với khóa Moodle LMS hoặc chứng minh rõ từ slide/định nghĩa chuẩn mới gắn VERIFIED; các câu còn lại giữ PROVISIONAL, CONFLICTING hoặc UNVERIFIED (không tính điểm trừ).",
            "sourceMaterialId": "it3180-mat-067",
            "pdfPageStart": 1,
            "pdfPageEnd": 19,
            "questionOrder": order_m67,
            "missingQuestionNotes": (
                ["Đề MOOC 45 câu gốc có 1 cặp trùng nguyên văn: " + "; ".join(m67_repeat_notes) + "."]
                if m67_repeat_notes else []
            ) + [
                "5 câu chưa có khóa xác minh (gồm 3 câu sơ đồ UML/lớp: Câu 6 Leasing Contract, Câu 34 lớp A/A1/A2/B, Câu 36 'mother cooks dinner' và Câu 23, Câu 40) được giữ UNVERIFIED (không chấm điểm trừ).",
            ],
            "sourceType": "ORIGINAL_FINAL_EXAM",
        },
        {
            "id": "it3180-exam-20221-mock",
            "subjectId": "it3180",
            "title": "Đề thi thử cuối kỳ IT3180 — Kỳ 20221 (MOOC daotao.ai)",
            "semester": "20221",
            "academicYear": "2022-2023",
            "examCode": "Thi thử MOOC",
            "completeness": "PARTIAL",
            "expectedQuestionCount": 25,
            "actualQuestionCount": len(order_m74),
            "answerKeyStatus": "PARTIAL_KEY",
            "durationMinutes": 30,
            "durationIsEstimated": True,
            "gradingNote": "PDF gốc ghép 3 lượt thi thử MOOC không hiển thị kết quả: p.16–22 có lớp văn bản đầy đủ (20/20 câu) và p.1–15 là văn bản vector-outlined (OCR Apple Vision bổ sung 4 câu sạch không trùng lặp). Đáp án chỉ gắn VERIFIED khi khớp khóa Moodle LMS hoặc chứng minh rõ từ slide/PERT-CPM/Git; câu không chắc giữ PROVISIONAL/UNVERIFIED.",
            "sourceMaterialId": "it3180-mat-074",
            "pdfPageStart": 1,
            "pdfPageEnd": 22,
            "questionOrder": order_m74,
            "missingQuestionNotes": [
                "Đã trích đầy đủ 20/20 câu full-text (tr. 16–22) và bổ sung 4 câu OCR sạch không trùng từ tr. 1–15 (#68efcc tr. 2, #411655 tr. 9, #ead9e2 tr. 12, #cd5ae0 tr. 14).",
                "1 câu biểu đồ Use Case dạng vector-outlined (#f28ddf tr. 4 / #496bf2 tr. 10) chưa có ảnh crop riêng nên chưa đưa vào để tránh câu hỏi thiếu hình.",
            ],
            "sourceType": "SAMPLE_EXAM",
        },
    ]

    # =========================================================================
    # Self-audit stats & invariants
    # =========================================================================
    q_ids = [q["id"] for q in all_questions]
    assert len(q_ids) == len(set(q_ids)), "Duplicate canonical question IDs!"
    q_map = {q["id"]: q for q in all_questions}
    for ex in exam_defs:
        assert ex["actualQuestionCount"] == len(ex["questionOrder"])
        assert len(ex["questionOrder"]) == len(set(ex["questionOrder"])), f"Dup in {ex['id']}"
        for qid in ex["questionOrder"]:
            assert qid in q_map, f"Missing qid {qid} in {ex['id']}"
            assert q_map[qid]["sourceType"] != "GENERATED_PRACTICE"

    # Check anti-glyph, anti-control-char, and Hint-1 spoiler hygiene across every question
    spoiler_re = re.compile(r"(đáp án\s+(đúng\s+)?là\s+[a-d]|chọn\s+(đáp án\s+)?[a-d]\b|\bopt-[a-h]\b)", re.I)
    for q in all_questions:
        blob = json.dumps(q, ensure_ascii=False)
        assert not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\u200c\u200d\ufeff\ue000-\uf8ff]", blob), (
            f"Bad control/PUA/zero-width char in {q['id']}"
        )
        assert len(q["hints"]) == 3 and [h["level"] for h in q["hints"]] == [1, 2, 3]
        assert not spoiler_re.search(q["hints"][0]["content"]), f"Spoiler in hint 1 of {q['id']}"
        assert not spoiler_re.search(q["explanation"]["correctReasoning"]), f"Hardcoded letter in {q['id']}"
        assert len(q["explanation"]["correctReasoning"]) >= 40, f"Short explanation in {q['id']}"
        assert set(q["optionExplanations"].keys()) == {o["id"] for o in q["options"]}
        # Check no duplicate option text inside same question
        ofolds = [fold_vi(o["text"]) for o in q["options"]]
        assert len(ofolds) == len(set(ofolds)), f"Duplicate option text in {q['id']}: {q['options']}"

    status_counts = Counter(q["verificationStatus"] for q in all_questions)
    type_counts = Counter(q["questionType"] for q in all_questions)
    source_type_counts = Counter(q["sourceType"] for q in all_questions)
    chapter_counts = Counter(q["chapterId"] for q in all_questions)
    basis_counts = Counter(q["answerProvenance"]["basis"] for q in all_questions)
    with_fig_count = sum(1 for q in all_questions if q["figureRefs"])
    total_fig_refs = sum(len(q["figureRefs"]) for q in all_questions)

    per_exam_summary = {}
    for ex in exam_defs:
        eqs = [q_map[qid] for qid in ex["questionOrder"]]
        per_exam_summary[ex["id"]] = {
            "sourceMaterialId": ex["sourceMaterialId"],
            "actualQuestionCount": ex["actualQuestionCount"],
            "expectedQuestionCount": ex.get("expectedQuestionCount"),
            "completeness": ex["completeness"],
            "answerKeyStatus": ex["answerKeyStatus"],
            "byStatus": dict(Counter(q["verificationStatus"] for q in eqs)),
            "byType": dict(Counter(q["questionType"] for q in eqs)),
            "withFigure": sum(1 for q in eqs if q["figureRefs"]),
        }

    batch_payload = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3180",
        "batchName": "W3-IT3180-EXAMS-A (official-sample-and-final-exams)",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {
            "totalUniqueQuestions": len(all_questions),
            "totalExamDefinitions": len(exam_defs),
            "totalExamSlotsReferenced": sum(ex["actualQuestionCount"] for ex in exam_defs),
            "crossAndInternalDedupMerges": len(dedup_merges),
            "withFigureQuestions": with_fig_count,
            "totalFigureRefLinks": total_fig_refs,
            "byVerificationStatus": dict(status_counts),
            "byQuestionType": dict(type_counts),
            "bySourceType": dict(source_type_counts),
            "byAnswerBasis": dict(basis_counts),
            "byChapter": dict(sorted(chapter_counts.items())),
            "perExam": per_exam_summary,
        },
        "contexts": [],
        "questions": all_questions,
    }

    OUT_BATCH.write_text(json.dumps(batch_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_EXAMS.write_text(json.dumps(exam_defs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(batch_payload["stats"], ensure_ascii=False, indent=2))
    print(f"Wrote {OUT_BATCH} ({OUT_BATCH.stat().st_size:,} bytes)")
    print(f"Wrote {OUT_EXAMS} ({OUT_EXAMS.stat().st_size:,} bytes)")
    print(f"Dedup merges ({len(dedup_merges)}): {dedup_merges[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
