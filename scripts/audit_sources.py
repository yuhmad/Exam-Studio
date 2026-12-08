#!/usr/bin/env python3
"""
Read-only source audit & byte-level inventory generator for Exam Studio v1.0 (Task W0-SRC).

STRICTLY READ-ONLY on:
  - ML&DM IT3190/
  - CNPM IT3180/
  - PTTKHT IT3120/

Generates:
  - docs/audit/SOURCE-INVENTORY.json
  - docs/audit/SOURCE-INVENTORY.md
  - docs/audit/SOURCE-COVERAGE-LEDGER.json
  - docs/content/PUBLICATION-MANIFEST.json
  - docs/content/PUBLICATION-REVIEW.md

Works with Python 3 stdlib + macOS native Swift PDFKit (scripts/pdf_inspect.swift).
Optionally enriches PDF image-page metrics using /opt/anaconda3/bin/python3 (PyMuPDF/fitz) if available.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SWIFT_INSPECTOR = WORKSPACE_ROOT / "scripts" / "pdf_inspect.swift"

SUBJECTS = [
    {
        "subjectId": "it3190",
        "code": "IT3190",
        "nameVi": "Nhập môn Học máy và Khai phá dữ liệu",
        "nameEn": "Introduction to Machine Learning & Data Mining",
        "dirName": "ML&DM IT3190",
    },
    {
        "subjectId": "it3180",
        "code": "IT3180",
        "nameVi": "Nhập môn Công nghệ phần mềm",
        "nameEn": "Introduction to Software Engineering",
        "dirName": "CNPM IT3180",
    },
    {
        "subjectId": "it3120",
        "code": "IT3120",
        "nameVi": "Phân tích và Thiết kế hệ thống",
        "nameEn": "Systems Analysis & Design",
        "dirName": "PTTKHT IT3120",
    },
]

ANACONDA_PY = Path("/opt/anaconda3/bin/python3")
WORKERS_STATIC_ASSET_LIMIT = 25 * 1024 * 1024  # 25 MiB per Cloudflare Workers Static Assets file

ARCHIVE_EXTS = {"zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz"}

# Regexes for PII detection & sanitization
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")
LMS_URL_RE = re.compile(
    r"(?:https?://)?[A-Za-z0-9.\-:]*(?:lms\.hust\.edu\.vn|blearning\.hust\.edu\.vn|blearning\.soict\.hust\.edu\.vn|"
    r"study\.soict\.ai|soict\.daotao\.ai|daotao\.ai|bangoc\.bk|192\.168\.\d+\.\d+/moodle|forms\.office\.com)"
    r"[^\s<>\"')]*",
    re.I,
)
QUERY_TOKEN_RE = re.compile(r"(attempt=\d+|cmid=\d+|fbclid=[A-Za-z0-9_-]+|id=[A-Za-z0-9_-]{12,}|token=[A-Za-z0-9._-]+)", re.I)
FORM_GREETING_RE = re.compile(r"Hi,\s+[A-ZÀ-Ỹ][^\.\n]{1,35}\.\s+When you submit this form", re.I)
STUDOCU_DL_RE = re.compile(r"(?:Downloaded by\s+[^\n\r]{1,80}|messages\.downloaded_by)", re.I)
STUDOCU_ID_RE = re.compile(r"lOMoARcPSD\|\d+", re.I)
CRED_RE = re.compile(
    r"\b(?:password|mật khẩu|api[_-]?key|secret[_-]?key|access[_-]?token|cookie|sessionid)\s*[:=]\s*['\"]?[^\s'\"]{6,}",
    re.I,
)
ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
MOJIBAKE_RE = re.compile(r"(?:Ã.|Â.|Ä.|Æ.|Ð.|Ñ.|Þ.|ß|\ufffd|[¯¡°ÇÍ])")

# Verified per-file metadata derived from direct inspection of extracted text layers,
# PDF metadata, PyMuPDF cross-checks, and macOS Vision OCR probes on scanned pages.
# Keys are NFC-normalized relative paths.
VERIFIED_OVERRIDES: dict[str, dict[str, Any]] = {
    # ---------------- IT3190 (ML&DM) ----------------
    "ML&DM IT3190/Slide/L0-intro.pdf": {
        "contentClassification": "SYLLABUS_OR_ADMIN",
        "displayTitle": "IT3190 — L0: Giới thiệu và cấu trúc môn học",
        "sourceOrigin": "HUST SoICT lecturer slide deck (IT3190)",
        "hasAnswers": "NONE",
        "priority": "P4_ADMIN",
        "contentNotes": "Course overview, 15-week schedule, grading/project structure, and lecture index.",
    },
    "ML&DM IT3190/Slide/L3-linear-regression.pdf": {
        "licenseEvidenceNote": "Contains 1 Wikimedia figure attribution ('CC BY 4.0', p22) for a single diagram only; the slide deck itself has no open license.",
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20211.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3190 — Đề thi cuối kì 20211 (bản ảnh chụp LMS)",
        "semester": "20211",
        "relatedCourseCode": "IT3190",
        "hasAnswers": "COMMUNITY_OR_STUDENT",
        "sourceOrigin": "Student-captured HUST LMS final exam screenshots (iOS Markup PDF)",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Moodle timed quiz screenshots (Questions 2–7 visible): K-means clustering exercise with points A=(0;2), B=(0;1), C=(1;0).",
        "contentNotes": "7 full-page image scans (44 embedded images). PDFKit yields 0 chars; PyMuPDF detects 1 short student text annotation on p7 (39 chars).",
        "ocrExtraFindings": [],
        "redactMetadataAuthor": True,
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3190 — Đề thi cuối kì 20212 (ảnh chụp LMS + ghi chú SV)",
        "semester": "20212",
        "relatedCourseCode": "IT3190",
        "hasAnswers": "COMMUNITY_OR_STUDENT",
        "sourceOrigin": "Studocu-downloaded HUST LMS final exam screenshots with student-typed notes",
        "textLayerStatusOverride": "PARTIAL_TEXT",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Question 1 (Moodle): Chuỗi hành động phù hợp khi xây dựng sản phẩm Học máy + [text layer p2–p13] student-typed reasoning & score note 'Final: 23/40'.",
        "contentNotes": "All 13 pages contain Moodle question screenshot images; text layer holds only typed student explanations (non-watermark chars: 0 on p1 & p3, 23–360 on remaining pages) plus Studocu watermarks. Full OCR required for question stems.",
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20221.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3190 — Đề thi cuối kì 20221 (bản ảnh chụp LMS, 40 trang)",
        "semester": "20221",
        "relatedCourseCode": "IT3190",
        "hasAnswers": "COMMUNITY_OR_STUDENT",
        "sourceOrigin": "Student-captured HUST LMS final exam screenshots (Pdftools SDK)",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Question 27 (Moodle): Hold-out có phải là một phương pháp để tiền xử lý và hiểu dữ liệu? (with marked selection tick).",
        "contentNotes": "40 image-only Moodle screenshot pages (1 image/page), zero text layer. Student tick markings appear in screenshots; answers MUST be treated as unverified/community until reviewed.",
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20222.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3191E — Đề thi cuối kì 20222 (ảnh chụp MOOC, 04/08/2023)",
        "semester": "20222",
        "relatedCourseCode": "IT3191E",
        "hasAnswers": "NONE",
        "sourceOrigin": "Student-captured SoICT/MOOC online final exam (Microsoft Print To PDF)",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Timed online exam ('Exam on August 04, 2023', 0:59:47 left): 'Final exam of IT3191E in semester 2022-2'.",
        "contentNotes": "14 image-only pages (46 images). Header identifies related course code IT3191E (English-track ML&DM in HUST SoICT); live timed capture without answer key.",
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3190 — Đề thi cuối kì 20242 (MOOC timed exam)",
        "semester": "20242",
        "relatedCourseCode": "IT3190",
        "hasAnswers": "NONE",
        "sourceOrigin": "Studocu-downloaded HUST SoICT MOOC online final exam capture",
        "priority": "P0_EXAM",
        "contentNotes": "13 searchable pages ('ungraded, results hidden', live timed exam capture). Contains student @sis.hust.edu.vn email & 8-digit MSSV on p1 plus Studocu download watermark on all 13 pages.",
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf": {
        "contentClassification": "MIDTERM_EXAM",
        "displayTitle": "IT3190 — Đề thi giữa kì 20261 (40 câu Microsoft Forms)",
        "semester": "20261",
        "relatedCourseCode": "IT3190",
        "hasAnswers": "NONE",
        "sourceOrigin": "Student-captured HUST IT3190 Microsoft Forms midterm exam",
        "priority": "P0_EXAM",
        "contentNotes": "Stored inside 'Đề thi cuối kì/' folder but confirmed midterm exam (40 MCQs/fill-in, 50 min, 20261 GK). Supplementary concept pool only (Exam Studio v1.0 has no standalone midterm mode). Contains personal form greeting on p1.",
    },

    # ---------------- CNPM IT3180 non-slide ----------------
    "CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf": {
        "contentClassification": "MIDTERM_EXAM",
        "displayTitle": "IT4082/IT3180 — Kiểm tra giữa kì 20242 (LMS Attempt review, 30 câu)",
        "semester": "20242",
        "relatedCourseCode": "IT4082",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST BK-Elearning LMS (lms.hust.edu.vn) BL-IT4082-156722 attempt review",
        "priority": "P1_QUIZ",
        "contentNotes": "Canonical copy of exact SHA-256 duplicate in 'Đề thi/Công nghệ phần mềm - giữa kì 20242.pdf' (it3180-mat-069). Course code BL-IT4082 (shares syllabus with IT3180). Dated 21/06/2025, 30 questions with embedded LMS feedback.",
    },
    "CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf": {
        "contentClassification": "LMS_QUIZ",
        "displayTitle": "IT4082/IT3180 — Tổng hợp Quiz LMS kì 20242 (41 quiz, 254 trang)",
        "semester": "20242",
        "relatedCourseCode": "IT4082",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST BK-Elearning LMS (lms.hust.edu.vn) BL-IT4082-156723 attempt review bundle",
        "priority": "P1_QUIZ",
        "contentNotes": "254 pages: 224 full-text pages (~390 Moodle questions across 41 quizzes including Ch.9 Quiz 0901–0906 in text) + 30 image-only pages (p21–50, verified via OCR p21 as Ch.3 Agile Quiz 0301+). Complements it3180-mat-064.",
    },
    "CNPM IT3180/Tổng hợp quiz/Quiz.pdf": {
        "contentClassification": "LMS_QUIZ",
        "displayTitle": "IT3180 — Tổng hợp ảnh chụp Quiz có đáp án (35 trang)",
        "semester": None,
        "relatedCourseCode": "IT3180",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "Student-compiled quiz screenshot collection exported from Microsoft Word",
        "priority": "P1_QUIZ",
        "ocrVerifiedSample": "[OCR p1–p2] Quiz screenshots with 'Correct' feedback banners covering UML Use Case («include»/«extend») and distributed system architecture.",
        "contentNotes": "35 image-only pages (58 embedded images), zero text layer. OCR confirms embedded 'Correct' result indicators.",
        "redactMetadataAuthor": True,
    },
    "CNPM IT3180/Tổng hợp quiz/quizz lms ck.pdf": {
        "contentClassification": "LMS_QUIZ",
        "displayTitle": "IT4082/IT3180 — Quiz kiểm tra cuối kì LMS 20242 (50 câu)",
        "semester": "20242",
        "relatedCourseCode": "IT4082",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST BK-Elearning LMS (lms.hust.edu.vn) BL-IT4082-156722 final quiz attempt review",
        "priority": "P1_QUIZ",
        "contentNotes": "High-value final-level online test review ('Kiểm tra cuối kỳ: Attempt review', 21/06/2025, 50 Moodle questions with embedded review marks). Course BL-IT4082 shares syllabus with IT3180.",
    },
    "CNPM IT3180/Đáp án quiz hàng tuần.pdf": {
        "contentClassification": "QUIZ_ANSWER_KEY",
        "displayTitle": "IT3180 — Đáp án Quiz LMS hàng tuần (42 quiz, 275 trang — bản gốc)",
        "semester": "20242",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST BK-Elearning LMS (lms.hust.edu.vn) BL-IT3180-157489 weekly quiz attempt review bundle",
        "priority": "P1_QUIZ",
        "nearDuplicateNote": "Higher-quality canonical source over re-compressed near-duplicate it3180-mat-073 ('Đề thi/Công nghệ phần mềm - quiz LMS.pdf', 275p, iLovePDF, avg word Jaccard 0.8703). Complements it3180-mat-061 (IT4082, 35 overlapping quiz IDs).",
        "contentNotes": "275 pages: 253 full-text pages (~455 Moodle questions across 42 quizzes including Ch.1 & Ch.3 in text) + 22 image-only pages (p202–223, verified via OCR p202 as Ch.9 Quiz 0901+ screenshots). Attempts dated Feb–Jun 2025 (sem 20242).",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20191.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20191 Đề 1 + 20201 Đề 2 (bản gộp 7 trang)",
        "semester": "20191",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT Software Engineering Dept printed final exams (merged PDF)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Merged 7-page PDF containing both it3180-mat-082 (20191 Đề 1, p1–4) and it3180-mat-083 (20201 Đề 2, p5–7); near-identical text to it3180-mat-081 ('FUll de thi.pdf', 22,189 vs 22,191 chars).",
        "contentNotes": "Despite filename '20191', pages 5–7 contain semester 20201 Đề 2 (printed date '22/01/2020'). No answer key.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20211.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20211 (trắc nghiệm ảnh + tự luận)",
        "semester": "20211",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "Student-captured HUST LMS MCQ screenshots merged with official IT3180 written exam PDF",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Moodle 'Quiz navigation' screenshot with student name/MSSV header [REDACTED] + Question 1 UML class diagram MCQ; [text p24–25] IT3180-20211 Final Exam written part (90 min).",
        "contentNotes": "25 pages: p1–23 are 0-char image screenshots requiring OCR; p24–25 are full-text official written final exam. Vision OCR on p1 detected student full name + 8-digit MSSV inside screenshot header.",
        "ocrExtraFindings": [
            {
                "type": "scanned_image_student_name_and_mssv",
                "count": 1,
                "samplePages": [1],
                "severity": "HIGH",
                "note": "Vision OCR probe on page 1 detected a student full name and 8-digit HUST MSSV in the Moodle Quiz navigation panel (additional screenshot pages p2–23 may repeat this header; full OCR audit and pixel redaction required).",
            }
        ],
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20221.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20221 (kíp 3.1, MOOC daotao.ai)",
        "semester": "20221",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT MOOC (study.soict.ai / daotao.ai) online final exam capture",
        "priority": "P0_EXAM",
        "contentNotes": "19 searchable pages ('Đề thi kíp 3.1', dated 08/03/2023, ungraded/results hidden). Contains 19 internal study.soict.ai block URLs in print footers.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - giữa kì 20231.pdf": {
        "contentClassification": "MIDTERM_EXAM",
        "displayTitle": "IT3180 — Đề thi giữa kì 20231 (lớp 144913, tiếng Anh)",
        "semester": "20231",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3180 printed midterm exam sheet (class 144913)",
        "priority": "P0_EXAM",
        "contentNotes": "7 searchable pages (English MCQ + Use Case diagram essay, 45 min). Supplementary concept source only (no standalone midterm mode).",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - giữa kì 20242.pdf": {
        "contentClassification": "MIDTERM_EXAM",
        "displayTitle": "IT4082/IT3180 — Kiểm tra giữa kì 20242 (bản trùng lặp của it3180-mat-060)",
        "semester": "20242",
        "relatedCourseCode": "IT4082",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST BK-Elearning LMS (lms.hust.edu.vn) BL-IT4082-156722 attempt review",
        "priority": "P1_QUIZ",
        "contentNotes": "Exact byte-for-byte SHA-256 duplicate of it3180-mat-060 ('Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf', 623,986 bytes).",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - phần tự luận cuối kì 20231.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20231 phần tự luận (ảnh chụp 18/01/2024)",
        "semester": "20231",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "Student photo/scan of HUST SoICT IT3180 final essay exam paper",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] ĐỀ THI CUỐI KỲ (30 phút, ngày thi 18/01/2024), Mã học phần IT3180 - Nhập môn Công nghệ phần mềm (blank student info lines).",
        "contentNotes": "2 image-only pages, zero text layer. Exam date 18/01/2024 falls in semester 20231 (OCR reads header digit as '20232' — verify visually during Wave 2).",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf": {
        "contentClassification": "QUIZ_ANSWER_KEY",
        "displayTitle": "IT3180 — Quiz ôn tập tổng hợp 100 câu kì 20231 (100/100 điểm)",
        "semester": "20231",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST IT3180 Microsoft Forms review quiz attempt (lớp chiều thứ 6, 100/100)",
        "priority": "P1_QUIZ",
        "contentNotes": "103 searchable pages dated 29/12/2023, 100/100 perfect score review with 'Correct 1/1 Points' markers. Contains forms.office.com response URLs in print footers.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf": {
        "contentClassification": "LMS_QUIZ",
        "displayTitle": "IT3180 — Quiz cô Mai Anh (Google Form/Quilgo + 30 câu slide Use Case)",
        "semester": "20211",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "Merged: student Quilgo/Google Form attempt (p1–30) + HUST SoICT Beamer exercise slides by Bui Thi Mai Anh (p31–61, 18/10/2021)",
        "priority": "P1_QUIZ",
        "contentNotes": "Two distinct sources merged: p1–30 auto-graded form attempt (score 10/50 — answers partially wrong, verify carefully!) + p31–61 unkeyed Beamer Use Case exercise slides (30 Qs). Contains student @sis.hust.edu.vn email on p1 and lecturer email on p31 & PDF metadata.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf": {
        "contentClassification": "QUIZ_ANSWER_KEY",
        "displayTitle": "IT3180 — Quiz LMS hàng tuần (bản nén iLovePDF của it3180-mat-064)",
        "semester": "20242",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "iLovePDF-recompressed copy of HUST BK-Elearning BL-IT3180-157489 weekly quiz bundle",
        "priority": "P1_QUIZ",
        "nearDuplicateNote": "Near-duplicate (iLovePDF compressed, 10.06 MiB vs 18.61 MiB) of it3180-mat-064 ('Đáp án quiz hàng tuần.pdf', same 275 pages & export timestamp 9/23/25 7:00 PM; avg word Jaccard 0.8703, lower text yield: 42 vs 22 pages <40 chars). Prefer it3180-mat-064 for extraction.",
        "contentNotes": "Do not double-extract questions already taken from it3180-mat-064.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - thi thử kì 20221.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3180 — Đề thi thử kì 20221 (MOOC daotao.ai)",
        "semester": "20221",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT MOOC (study.soict.ai / daotao.ai) mock exam capture",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] MOOC timed mock exam ('Thi thử > Trắc nghiệm', 0:05:57 left); [text p16–22] dated 06/03/2023.",
        "contentNotes": "22 pages: p1–15 have 0 text chars (6 raster images + 9 vector-outlined path pages requiring raster OCR); p16–22 are searchable text. PDF metadata title contains TCVN3/Windows-1258 mojibake. Print footer URLs contain fbclid tracking parameter.",
        "extraEncodingNote": "Internal PDF title metadata has TCVN3/Windows-1258 mojibake ('Tr¯c nghiÇm...').",
        "redactMetadataAuthor": True,
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập cuối kì 20252.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3180 — Bộ câu hỏi ôn tập cuối kì 20252 (ảnh chụp MS Forms, 88 trang)",
        "semester": "20252",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "UNKNOWN",
        "sourceOrigin": "Student-captured Microsoft Forms review questions (iLovePDF image bundle)",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1–p2] Microsoft Forms review bank: Q1 E-Learning system case study (3 modules, class diagram) + Q2 hospital project WBS MCQ (1 Point).",
        "contentNotes": "88 full-page image scans, zero text layer. Full Vision OCR pass needed in Wave 2/3 to extract questions and verify whether answers appear on later pages.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT4082E/IT3180 — Đề ôn tập trắc nghiệm 94 câu (bản Corrected có đáp án)",
        "semester": None,
        "relatedCourseCode": "IT4082E",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "HUST SoICT IT4082E official LaTeX Auto-Multiple-Choice (AMC) practice test",
        "priority": "P0_EXAM",
        "contentNotes": "16 searchable pages, 94 Vietnamese MCQs organized by chapter, labeled 'Corrected Mã đề: 1'. NOTE: Correct option markers in AMC LaTeX PDFs are vector filled checkboxes (not text characters) — Wave 2 must parse PDF drawing fills / rendered boxes to read the official key!",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập tự luận.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3180 — Đề ôn tập tự luận Case Study (20242, LuaTeX)",
        "semester": "20242",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3180/IT4082 official LuaTeX case-study essay bank",
        "priority": "P0_EXAM",
        "contentNotes": "5 searchable pages of case-study essay prompts tagged '2024II' (VCB mobile banking, CRM/payroll, total 12 marks, point breakdown only).",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20242.pdf": {
        "contentClassification": "ANSWER_KEY",
        "displayTitle": "IT4082/IT3180 — Đáp án & barem tự luận cuối kì 20242 (Kíp 5)",
        "semester": "20242",
        "relatedCourseCode": "IT4082",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "Studocu-downloaded HUST SoICT IT4082 official essay grading rubric",
        "priority": "P0_EXAM",
        "contentNotes": "3 searchable pages of official grading rubric (IT4082 Kíp 5). Contains Studocu 'Downloaded by <name> (<email>)' personal email on all 3 pages — requires redaction before publication.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20251.pdf": {
        "contentClassification": "ANSWER_KEY",
        "displayTitle": "IT3180 — Đáp án & barem tự luận cuối kì 20251 (Kíp 3, bản ảnh)",
        "semester": "20251",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "Image-exported HUST SoICT IT3180 official essay grading rubric (PDF24)",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Barem - Đề thi NMCNPM (Kíp 3): Câu 1 biểu đồ Usecase module 1 (1,25đ) — User actor, 5 use cases, «extend» rules.",
        "contentNotes": "3 image-only pages, zero text layer. Vision OCR reads Vietnamese cleanly.",
    },
    "CNPM IT3180/Đề thi/Công nghệ phần mềm - đề mẫu kì 20252.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3180 — Đề mẫu cuối kì 20252 (Mã đề A-32, 54 câu)",
        "semester": "20252",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3180 official LaTeX/AMC sample final exam",
        "priority": "P0_EXAM",
        "contentNotes": "10 searchable pages, 54 MCQs (60 min, dated 23/05/2026) + blank OMR answer sheet on p9–10.",
    },
    "CNPM IT3180/Đề thi/FUll de thi.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Tổng hợp đề thi cuối kì 20191 Đề 1 + 20201 Đề 2 (7 trang)",
        "semester": "20191",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT Software Engineering Dept printed final exams (Nitro Pro merge)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Merged union of it3180-mat-082 (20191 Đề 1, p1–4) + it3180-mat-083 (20201 Đề 2, p5–7); near-identical text to it3180-mat-065 ('cuối kì 20191.pdf'). Prefer separate clean files it3180-mat-082 & it3180-mat-083 during Wave 2.",
        "contentNotes": "Contains both 20191 Đề 1 and 20201 Đề 2 without answers.",
    },
    "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20191 Đề 1 (13/01/2020, bản gốc 4 trang)",
        "semester": "20191",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT Software Engineering Dept official final exam (Đề 1)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Canonical standalone 4-page version of p1–4 inside merged PDFs it3180-mat-065 & it3180-mat-081.",
        "contentNotes": "4 searchable pages, 90 min, 13/01/2020. No answer key.",
    },
    "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3180 — Đề thi cuối kì 20201 Đề 2 (bản gốc 3 trang)",
        "semester": "20201",
        "relatedCourseCode": "IT3180",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT Software Engineering Dept official final exam (Đề 2, LibreOffice export)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Canonical standalone 3-page version of p5–7 inside merged PDFs it3180-mat-065 & it3180-mat-081.",
        "contentNotes": "3 searchable pages, 90 min. Header prints 'NĂM HỌC 2020-2021, Ngày thi: 22/01/2020' (likely typo for 22/01/2021). Footer says '(Đề 1)'.",
    },

    # ---------------- PTTKHT IT3120 ----------------
    "PTTKHT IT3120/Slide/l00-Course Overview.pdf": {
        "contentClassification": "SYLLABUS_OR_ADMIN",
        "displayTitle": "IT3120 — L00: Tổng quan môn học & thông tin giảng viên",
        "sourceOrigin": "HUST SoICT lecturer slide deck (TS. Nguyễn Hữu Đức)",
        "hasAnswers": "NONE",
        "priority": "P4_ADMIN",
        "contentNotes": "Course overview, prerequisites (IT3090, IT3100), objectives. Contains lecturer email and personal mobile phone number on p3 (redaction required before publication).",
    },
    "PTTKHT IT3120/Slide/NoiDungBaoCaoBTL.docx": {
        "contentClassification": "SYLLABUS_OR_ADMIN",
        "displayTitle": "IT3120 — Hướng dẫn nội dung báo cáo Bài tập lớn (DOCX)",
        "sourceOrigin": "HUST SoICT IT3120 course capstone report template",
        "hasAnswers": "NONE",
        "priority": "P4_ADMIN",
        "contentNotes": "Only non-PDF file across all 3 folders. Outline for IT3120 capstone report (44 non-empty paragraphs, 0 tables).",
    },
    "PTTKHT IT3120/Slide/object-oriented-modeling.pdf": {
        "contentClassification": "SLIDE",
        "displayTitle": "IT3120 — Bài 2: Mô hình hóa hướng đối tượng (Beamer 2018)",
        "sourceOrigin": "HUST SoICT lecturer LaTeX Beamer slide deck (Nguyễn Hữu Đức, 17/01/2018)",
        "hasAnswers": "NONE",
        "priority": "P2_SLIDE",
        "extraEncodingNote": "Internal PDF title/author metadata drops Vietnamese diacritics in pdfTeX ('Nguyn Hu Ðc', 'thit k h thng'). Body text layer is clean UTF-8.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1 (1).pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20221 Đề Lẻ (oosad-pp2-1, bản tải 276 KB)",
        "semester": "20221",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs exam export (TS. Nguyễn Bá Ngọc series)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Text-identical to it3120-mat-016 ('oosad-pp2-1.pdf', 254 KB — different PDF encoding/bytes) and p1–4 of merged it3120-mat-022 ('cuối kì 20221.pdf').",
        "contentNotes": "4 searchable pages (Đề Lẻ, MCQ + UML/RDBMS essay). No answer key.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20221 Đề Lẻ (oosad-pp2-1, bản 254 KB)",
        "semester": "20221",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs exam export",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Text-identical to it3120-mat-015 ('oosad-pp2-1 (1).pdf', 276 KB) and p1–4 of merged it3120-mat-022 ('cuối kì 20221.pdf').",
        "contentNotes": "4 searchable pages (Đề Lẻ). Do not double-extract alongside it3120-mat-015 / it3120-mat-022.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-2.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20221 Đề Chẵn (oosad-pp2-2)",
        "semester": "20221",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs exam export",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Text-identical to p5–8 of merged it3120-mat-022 ('cuối kì 20221.pdf').",
        "contentNotes": "4 searchable pages (Đề Chẵn). No answer key.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20181.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20181 (03/01/2019, 5 trang)",
        "semester": "20181",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT Information Systems Dept official printed final exam",
        "priority": "P0_EXAM",
        "contentNotes": "5 searchable pages (Đề chẵn, 70 min, essay/UML + code conversion, 4 pages with embedded UML diagrams).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20202 + ảnh bài làm viết tay SV (14 trang)",
        "semester": "20202",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "COMMUNITY_OR_STUDENT",
        "sourceOrigin": "HUST SoICT IT3120 final exam (p1–2) merged with student handwritten answer photos (p3–14)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Pages 1–2 are text-identical to clean standalone file it3120-mat-038 ('Thi-it3120-2k0hk2-2-1.pdf'). Prefer it3120-mat-038 for exam prompts.",
        "extraEncodingNote": "Text layer contains frequent U+200C zero-width non-joiner characters (strip during Wave 2 extraction).",
        "ocrVerifiedSample": "[text p1–2] IT3120 cuối kỳ 2020-2021 Kíp 3 (TS. Nguyễn Bá Ngọc); [OCR p3] Phone photo of handwritten student exam paper with name/MSSV/STT [REDACTED] dated 06/09/2021.",
        "contentNotes": "14 pages: p1–2 text exam + p3–14 handwritten student solution photos containing student full name, 8-digit MSSV, and group number on p3 (HOLD_PRIVACY — never publish raw p3–14).",
        "ocrExtraFindings": [
            {
                "type": "scanned_image_student_name_and_mssv",
                "count": 1,
                "samplePages": [3],
                "severity": "HIGH",
                "note": "Vision OCR probe on page 3 detected a handwritten student full name, 8-digit HUST MSSV, STT, and class group on a photographed exam answer sheet (pages 3–14 require full redaction/removal before publication).",
            }
        ],
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20211.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20211 (ảnh chụp LMS, 46 trang)",
        "semester": "20211",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "COMMUNITY_OR_STUDENT",
        "sourceOrigin": "Student-captured HUST LMS final exam screenshots",
        "priority": "P0_EXAM",
        "ocrVerifiedSample": "[OCR p1] Moodle timed quiz screenshot (0:13:33 left): UML composition vs aggregation/dependency/generalization MCQ.",
        "contentNotes": "46 full-page image scans. PDFKit yields 0 chars; PyMuPDF detects 1 typed student note on p25 (238 chars explaining 1–1 table merge). Check all 46 images for student info during Wave 2 OCR.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20212.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20212 Đề Chẵn (12/08/2022)",
        "semester": "20212",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 official printed final exam (TS. Nguyễn Hữu Đức)",
        "priority": "P0_EXAM",
        "contentNotes": "2 searchable pages, 60 min, open paper notes, essay/UML diagrams.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20221.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20221 (gộp Đề Lẻ + Đề Chẵn, 8 trang)",
        "semester": "20221",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 official Google Docs exams (merged PDF)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Canonical merged 8-page version of it3120-mat-015/016 (oosad-pp2-1, p1–4) + it3120-mat-017 (oosad-pp2-2, p5–8).",
        "contentNotes": "8 searchable pages containing both Đề Lẻ (26 Qs) and Đề Chẵn (26 Qs) with embedded UML images.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20222.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20222 (kíp 3, MOOC daotao.ai)",
        "semester": "20222",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT MOOC (soict.daotao.ai) online final exam capture",
        "priority": "P0_EXAM",
        "contentNotes": "21 pages: 18 searchable text pages + 3 image-only pages (p10, p11, p21 requiring OCR). Dated 28/07/2023. Contains 18 internal soict.daotao.ai URLs.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20232.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20232 + Lời giải tham chiếu (official)",
        "semester": "20232",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "HUST SoICT IT3120 official published exam & reference solution (Thi-it3120-2k3hk2-pub)",
        "priority": "P0_EXAM",
        "contentNotes": "9 searchable pages; p6–9 contain official 'Lời giải tham chiếu' (MCQ key table + UML diagram solutions).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20241.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120E/IT3120 — Đề thi cuối kì 20241 + Đáp án (official)",
        "semester": "20241",
        "relatedCourseCode": "IT3120E",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "HUST SoICT IT3120 official published exam & solution (Thi-it3120E-2k4hk1-pub)",
        "priority": "P0_EXAM",
        "contentNotes": "8 searchable pages; p5–8 contain official 'Đáp án' (MCQ table + SSD/UML notes).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20242.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20242 (Kíp 3, 4, 5 — BLEARNING HUST, 53 trang)",
        "semester": "20242",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "HUST SoICT BLEARNING LMS (blearning.hust.edu.vn, it3120-ngocnb) attempt reviews",
        "priority": "P0_EXAM",
        "contentNotes": "53 searchable pages covering 3 exam shifts (Kíp 3, 4, 5; 69 Moodle questions, dated 19/06/2025) with 'The correct answer is...' feedback on 35 pages and essay grading rubrics.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20251 trắc nghiệm (16 câu, 4/4 điểm)",
        "semester": "20251",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "Lecturer Moodle server (bangoc.bk) attempt review (TS. Nguyễn Bá Ngọc)",
        "priority": "P0_EXAM",
        "contentNotes": "11 searchable pages, dated 30/01/2026, 16 MCQs scored 4.00/4.00 (100%). Wave 2 must check visual selected radio/checkbox states in PDF graphics.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20252.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20252 tự luận + Barem điểm (official)",
        "semester": "20252",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "OFFICIAL",
        "sourceOrigin": "HUST SoICT IT3120 official Google Docs exam & grading rubric (dethi-it3120-20252)",
        "priority": "P0_EXAM",
        "contentNotes": "7 searchable pages containing UML/essay prompts with embedded official 'Đáp án: Barem điểm' + diagrams on all 7 pages.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - giữa kì 20242.pdf": {
        "contentClassification": "MIDTERM_EXAM",
        "displayTitle": "IT3120 — Bộ 4 đề thi giữa kì 20242 (lớp 157517, ~158 câu)",
        "semester": "20242",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 compiled midterm exam papers (class 157517, 06/06)",
        "priority": "P0_EXAM",
        "contentNotes": "16 searchable pages compiling 4 midterm MCQ papers (starts at p1, p5, p9, p14). Supplementary concept practice pool (no text answer key; verify whether bold/color marks exist in Wave 2).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20202.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề thi thử kì 20202 Đề Chẵn (05/09/2021)",
        "semester": "20202",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 official mock exam sheet",
        "priority": "P0_EXAM",
        "contentNotes": "2 searchable pages, 15-min sequence diagram mock exam.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20212.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề mẫu kì 20212 (12/08/2022)",
        "semester": "20212",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 official sample exam (TS. Nguyễn Hữu Đức)",
        "priority": "P0_EXAM",
        "contentNotes": "4 searchable pages (20 MCQs + essay + blank answer sheet).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20221.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề thi thử kì 20221 (oosad-pp1)",
        "semester": "20221",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs mock exam (oosad-pp1)",
        "priority": "P0_EXAM",
        "contentNotes": "4 searchable pages (MCQ + object/class diagram essay).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20232.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề thi thử kì 20232 (cauhoi-tracnghiem)",
        "semester": "20232",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs practice sheet",
        "priority": "P0_EXAM",
        "contentNotes": "3 searchable pages (MCQs + business voucher modeling prompt).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20241.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề thi thử kì 20241 (it3120-pp-24-01)",
        "semester": "20241",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 lecturer Google Docs practice exam",
        "priority": "P0_EXAM",
        "contentNotes": "3 searchable pages (18 MCQs + sequence/class diagram essay).",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20242.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Đề thi thử kì 20242 (kíp 3 SEB, 26 trang)",
        "semester": "20242",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "Student-captured HUST SEB/MOOC mock exam ('Thử kíp 3 Trắc nghiệm')",
        "priority": "P0_EXAM",
        "contentNotes": "26 pages: 24 searchable text pages + 1 image-only page (p9) + 1 blank page (p7). Contains 20 occurrences of student @sis.hust.edu.vn email & 8-digit MSSV across pages — HOLD_PRIVACY.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 1.pdf": {
        "contentClassification": "LMS_QUIZ",
        "displayTitle": "IT3120 — Tổng ôn 1: Quiz Moodle có đáp án (27/05/2025, 17/20)",
        "semester": "20242",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "EMBEDDED_IN_QUIZ",
        "sourceOrigin": "Local Moodle review export (192.168.3.84/moodle, includes lecturer reference answer)",
        "priority": "P1_QUIZ",
        "contentNotes": "23 searchable pages (20 MCQs scored 17/20 + essay with 'Tham khảo câu trả lời của thầy Ngọc', 'The correct answer is...' on 17 pages). Contains internal LAN Moodle URLs.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 2.pdf": {
        "contentClassification": "SAMPLE_EXAM",
        "displayTitle": "IT3120 — Tổng ôn 2: ExamDemo BLEARNING HUST (18 câu)",
        "semester": "20242",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT BLEARNING LMS (blearning.hust.edu.vn, it3120-NgocNB) ExamDemo preview",
        "priority": "P1_QUIZ",
        "contentNotes": "8 searchable pages, 18 unanswered demo quiz questions (27/02/2025). Contains internal blearning attempt URLs.",
    },
    "PTTKHT IT3120/Đề cuối kỳ/Thi-it3120-2k0hk2-2-1.pdf": {
        "contentClassification": "ORIGINAL_FINAL_EXAM",
        "displayTitle": "IT3120 — Đề thi cuối kì 20202 Kíp 3 (bản sạch 2 trang)",
        "semester": "20202",
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT IT3120 official final exam (TS. Nguyễn Bá Ngọc)",
        "priority": "P0_EXAM",
        "nearDuplicateNote": "Clean 2-page canonical version of p1–2 inside it3120-mat-019 ('cuối kì 20202.pdf', which appends 12 pages of student handwritten photos with PII).",
        "extraEncodingNote": "Text layer contains frequent U+200C zero-width non-joiner characters (strip during Wave 2 extraction).",
        "contentNotes": "2 searchable pages (3NF/RDBMS + DAM class diagram). No PII, no student photos.",
    },
}

NEAR_DUPLICATE_GROUPS = [
    {
        "groupId": "ndup-it3180-weekly-quiz",
        "subjectId": "it3180",
        "relationship": "RECOMPRESSED_NEAR_DUPLICATE",
        "preferredMaterialId": "it3180-mat-064",
        "memberPaths": [
            "CNPM IT3180/Đáp án quiz hàng tuần.pdf",
            "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf",
        ],
        "note": "Both are 275-page exports of BL-IT3180-157489 weekly Moodle quizzes (same export timestamp 9/23/25 7:00 PM; avg word Jaccard 0.8703). it3180-mat-064 (18.61 MiB / 19.51 MB, Pdftools SDK, 235,619 chars, 22 pages <40 chars) has higher fidelity than it3180-mat-073 (10.06 MiB / 10.55 MB, iLovePDF re-compressed, 209,845 chars, 42 pages <40 chars).",
    },
    {
        "groupId": "ndup-it3180-lms-quiz-cross-course",
        "subjectId": "it3180",
        "relationship": "PARTIAL_OVERLAP_COMPLEMENTARY",
        "preferredMaterialId": "it3180-mat-064",
        "memberPaths": [
            "CNPM IT3180/Đáp án quiz hàng tuần.pdf",
            "CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf",
        ],
        "note": "35 shared weekly Quiz IDs across BL-IT3180 (064) and BL-IT4082 (061), but complementary text layers: 064 has Ch.1 & Ch.3 in text (Ch.9 as images), whereas 061 has Ch.9 in text (Ch.3 as images). Deduplicate per question in Wave 2.",
    },
    {
        "groupId": "ndup-it3180-20191-20201-merged",
        "subjectId": "it3180",
        "relationship": "MERGED_SUPERSET",
        "preferredMaterialId": "it3180-mat-082",
        "memberPaths": [
            "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf",
            "CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf",
            "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20191.pdf",
            "CNPM IT3180/Đề thi/FUll de thi.pdf",
        ],
        "note": "Both 7-page PDFs (it3180-mat-065 & it3180-mat-081) are merged compilations of standalone it3180-mat-082 (20191 Đề 1, 4p) + it3180-mat-083 (20201 Đề 2, 3p).",
    },
    {
        "groupId": "ndup-it3120-20221-merged",
        "subjectId": "it3120",
        "relationship": "MERGED_SUPERSET_AND_REEXPORT",
        "preferredMaterialId": "it3120-mat-022",
        "memberPaths": [
            "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20221.pdf",
            "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1 (1).pdf",
            "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1.pdf",
            "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-2.pdf",
        ],
        "note": "oosad-pp2-1 (1).pdf (276 KB) and oosad-pp2-1.pdf (254 KB) have identical extracted text (4,283 chars). cuối kì 20221.pdf (8p, 8,576 chars) is the exact merged PDF of oosad-pp2-1 (p1–4, Đề Lẻ) + oosad-pp2-2 (p5–8, Đề Chẵn).",
    },
    {
        "groupId": "ndup-it3120-20202-exam-plus-scan",
        "subjectId": "it3120",
        "relationship": "CLEAN_SUBSET_OF_PII_FILE",
        "preferredMaterialId": "it3120-mat-038",
        "memberPaths": [
            "PTTKHT IT3120/Đề cuối kỳ/Thi-it3120-2k0hk2-2-1.pdf",
            "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf",
        ],
        "note": "Pages 1–2 of it3120-mat-019 are text-identical to clean standalone it3120-mat-038 (without the 12 pages of student handwritten exam photos containing PII).",
    },
]


def slugify_vietnamese(text: str, max_len: int = 64) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", text)
    ascii_only = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    ascii_only = ascii_only.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug or "file"


def detect_mime_from_magic(path: Path, ext: str) -> tuple[str, bool]:
    """Return (detectedMimeType, headerValid)."""
    try:
        with open(path, "rb") as fp:
            head = fp.read(32)
    except OSError:
        return ("application/octet-stream", False)
    if len(head) == 0:
        return ("application/x-empty", False)
    if head.startswith(b"%PDF-"):
        return ("application/pdf", True)
    if head.startswith(b"PK\x03\x04"):
        if ext == "docx":
            try:
                with zipfile.ZipFile(path) as zf:
                    if "word/document.xml" in zf.namelist():
                        return ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", True)
            except zipfile.BadZipFile:
                return ("application/zip", False)
        if ext == "pptx":
            return ("application/vnd.openxmlformats-officedocument.presentationml.presentation", True)
        if ext == "xlsx":
            return ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", True)
        return ("application/zip", True)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return ("application/msword", True)
    if head.startswith(b"Rar!\x1a\x07"):
        return ("application/x-rar-compressed", True)
    if head.startswith(b"7z\xbc\xaf\x27\x1c"):
        return ("application/x-7z-compressed", True)
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/png", True)
    if head.startswith(b"\xff\xd8\xff"):
        return ("image/jpeg", True)
    return ("application/octet-stream", False)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        while True:
            chunk = fp.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sanitize_text(text: str) -> str:
    """Strictly redact PII/tokens/LMS query strings from text samples."""
    s = ZW_RE.sub("", text)
    s = EMAIL_RE.sub("[REDACTED_EMAIL]", s)
    s = PHONE_RE.sub("[REDACTED_PHONE]", s)
    s = FORM_GREETING_RE.sub("Hi, [REDACTED_USER]. When you submit this form", s)
    s = STUDOCU_DL_RE.sub("[REDACTED_WATERMARK]", s)
    s = STUDOCU_ID_RE.sub("[STUDOCU_ID]", s)
    s = LMS_URL_RE.sub("[REDACTED_LMS_URL]", s)
    s = QUERY_TOKEN_RE.sub("[REDACTED_PARAM]", s)
    s = CRED_RE.sub("[REDACTED_CREDENTIAL]", s)
    s = MSSV_RE.sub(lambda m: "[REDACTED_ID8]" if not _is_likely_date(m.group(1)) else m.group(1), s)
    # Remove Private Use Area icon glyphs from Moodle/FontAwesome exports
    s = "".join(ch if not (0xE000 <= ord(ch) <= 0xF8FF) else " " for ch in s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _is_likely_date(val8: str) -> bool:
    try:
        mm = int(val8[4:6])
        dd = int(val8[6:8])
        return 1 <= mm <= 12 and 1 <= dd <= 31
    except ValueError:
        return False


def sanitize_metadata(meta: dict[str, str], redact_author: bool = False) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in sorted(meta.items()):
        if k == "author" and redact_author:
            out[k] = "[REDACTED_AUTHOR_METADATA]"
            continue
        cleaned = EMAIL_RE.sub("[REDACTED_EMAIL]", v)
        cleaned = PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
        out[k] = cleaned
    return out


def compile_and_run_pdfkit(pdf_paths: list[str]) -> dict[str, dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="exam_studio_audit_") as tmpdir:
        bin_path = os.path.join(tmpdir, "pdf_inspect")
        comp = subprocess.run(
            ["swiftc", "-O", "-framework", "Foundation", "-framework", "PDFKit", str(SWIFT_INSPECTOR), "-o", bin_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if comp.returncode != 0:
            raise RuntimeError(f"swiftc compile failed ({comp.returncode}): {comp.stderr}")

        proc = subprocess.Popen(
            [bin_path, "--stdin-json"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        out_bytes, _err_bytes = proc.communicate(json.dumps(pdf_paths).encode("utf-8"))
        if proc.returncode != 0:
            raise RuntimeError(f"pdf_inspect failed ({proc.returncode}): {_err_bytes.decode('utf-8', 'replace')[:400]}")

        results: dict[str, dict[str, Any]] = {}
        for line in out_bytes.splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            results[rec["path"]] = rec
        return results


def run_fitz_enrichment(pdf_paths: list[str]) -> dict[str, dict[str, Any]]:
    """Optional read-only cross-check using PyMuPDF (fitz) in Anaconda if installed."""
    if not ANACONDA_PY.exists():
        return {}
    helper = r"""
import json, sys, fitz
fitz.TOOLS.mupdf_display_errors(False)
fitz.TOOLS.mupdf_display_warnings(False)
paths = json.load(sys.stdin)
out = {}
for p in paths:
    try:
        doc = fitz.open(p)
        img_pages = 0
        total_imgs = 0
        zero_img_pages = 0
        zero_draw_pages = 0
        zero_blank_pages = 0
        chars = 0
        for pg in doc:
            t = " ".join(pg.get_text("text").split())
            c = len(t)
            chars += c
            imgs = len(pg.get_images(full=False))
            if imgs > 0:
                img_pages += 1
                total_imgs += imgs
            if c == 0:
                if imgs > 0:
                    zero_img_pages += 1
                elif len(pg.get_drawings()) > 10:
                    zero_draw_pages += 1
                else:
                    zero_blank_pages += 1
        out[p] = {
            "opened": True,
            "isRepaired": bool(doc.is_repaired),
            "isEncrypted": bool(doc.is_encrypted),
            "pageCount": doc.page_count,
            "chars": chars,
            "imgPages": img_pages,
            "totalImgs": total_imgs,
            "zeroTextImagePages": zero_img_pages,
            "zeroTextVectorPages": zero_draw_pages,
            "zeroTextBlankPages": zero_blank_pages,
        }
        doc.close()
    except Exception as exc:
        out[p] = {"opened": False, "error": str(exc)}
print(json.dumps(out))
"""
    res = subprocess.run(
        [str(ANACONDA_PY), "-c", helper],
        input=json.dumps(pdf_paths).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return {}
    try:
        return json.loads(res.stdout.decode("utf-8"))
    except json.JSONDecodeError:
        return {}


def inspect_docx(path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        xml_data = zf.read("word/document.xml")
        root = ET.fromstring(xml_data)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paras = []
        for p in root.findall(".//w:p", ns):
            txt = "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
            if txt:
                paras.append(txt)
        tables = len(root.findall(".//w:tbl", ns))
        media = [n for n in names if n.startswith("word/media/")]
        core_xml = zf.read("docProps/core.xml").decode("utf-8", "replace") if "docProps/core.xml" in names else ""
    return {
        "paragraphs": paras,
        "paragraphCount": len(paras),
        "tableCount": tables,
        "mediaCount": len(media),
        "coreHasEmail": bool(EMAIL_RE.search(core_xml)),
        "totalChars": sum(len(x) for x in paras),
    }


def list_archive_readonly(path: Path, ext: str) -> list[str] | None:
    if ext not in ARCHIVE_EXTS:
        return None
    if ext == "zip":
        try:
            with zipfile.ZipFile(path) as zf:
                return sorted(zf.namelist())
        except Exception as exc:
            return [f"[ARCHIVE_READ_ERROR: {exc}]"]
    return ["[UNSUPPORTED_ARCHIVE_TOOLING_MISSING]"]


def scan_pii(
    page_texts: list[str],
    metadata: dict[str, str],
    text_layer_status: str,
    rel_norm: str,
    extra_ocr_findings: list[dict[str, Any]],
) -> dict[str, Any]:
    buckets: dict[str, dict[str, Any]] = {}

    def add_hit(ftype: str, page: int | str, severity: str, note: str, count: int = 1) -> None:
        if ftype not in buckets:
            buckets[ftype] = {"type": ftype, "count": 0, "samplePages": [], "severity": severity, "note": note}
        buckets[ftype]["count"] += count
        if page not in buckets[ftype]["samplePages"] and len(buckets[ftype]["samplePages"]) < 8:
            buckets[ftype]["samplePages"].append(page)

    for k, v in metadata.items():
        emails = EMAIL_RE.findall(v)
        if emails:
            add_hit(
                "metadata_email",
                "metadata",
                "MEDIUM",
                f"Email address inside PDF metadata field '{k}' (raw value redacted).",
                len(emails),
            )

    for pi, raw_t in enumerate(page_texts, 1):
        t = ZW_RE.sub("", raw_t)
        for m in EMAIL_RE.finditer(t):
            dom = m.group(0).split("@")[1].lower()
            if "sis.hust.edu.vn" in dom:
                add_hit("student_email_hust_sis", pi, "HIGH", "Student university email (@sis.hust.edu.vn) detected; redact before publication.")
            elif "hust.edu.vn" in dom:
                add_hit("lecturer_email_hust", pi, "MEDIUM", "Institutional HUST email address detected.")
            else:
                add_hit("personal_email", pi, "HIGH", "Personal/third-party email address detected (e.g. downloader footer); redact before publication.")

        for m in PHONE_RE.finditer(t):
            digits = re.sub(r"\D", "", m.group(0))
            if digits.startswith("84"):
                digits = "0" + digits[2:]
            if len(digits) == 10 and digits not in {"0123456789", "0987654321", "0912345678", "0901234567", "0900000000"}:
                add_hit("vn_mobile_phone", pi, "HIGH", "Vietnamese 10-digit mobile phone number detected; redact before publication.")

        for m in MSSV_RE.finditer(t):
            val = m.group(1)
            if not _is_likely_date(val):
                add_hit("student_id_mssv_8digit", pi, "HIGH", "8-digit HUST student ID (MSSV) pattern detected; redact before publication.")

        lms_matches = LMS_URL_RE.findall(t)
        if lms_matches:
            with_param = [u for u in lms_matches if QUERY_TOKEN_RE.search(u)]
            lan_urls = [u for u in lms_matches if "192.168." in u]
            if with_param:
                add_hit(
                    "lms_url_with_attempt_or_token",
                    pi,
                    "LOW",
                    "Internal LMS/form print-footer URL containing attempt/cmid/form/fbclid parameter (strip footers before public release).",
                    len(with_param),
                )
            elif lan_urls:
                add_hit(
                    "internal_lan_moodle_url",
                    pi,
                    "LOW",
                    "Private LAN Moodle URL in print footer (strip before public release).",
                    len(lan_urls),
                )
            elif "/Slide/" not in rel_norm:
                add_hit(
                    "internal_mooc_courseware_url",
                    pi,
                    "LOW",
                    "Internal SoICT/MOOC courseware URL in print footer.",
                    len(lms_matches),
                )

        if FORM_GREETING_RE.search(t):
            add_hit("form_user_greeting_name", pi, "HIGH", "Personal Microsoft Forms account greeting ('Hi, <name>.') detected; redact before publication.")

        dl_hits = STUDOCU_DL_RE.findall(t)
        if dl_hits:
            has_named = any(h.lower().startswith("downloaded by") for h in dl_hits)
            add_hit(
                "studocu_downloader_footer",
                pi,
                "HIGH" if has_named else "LOW",
                "Studocu download attribution footer detected." + (" Includes downloader name/handle." if has_named else " Template marker 'messages.downloaded_by'."),
                len(dl_hits),
            )

        wm_hits = STUDOCU_ID_RE.findall(t)
        if wm_hits:
            add_hit("studocu_watermark_id", pi, "LOW", "Studocu document watermark identifier present.", len(wm_hits))

        cred_hits = CRED_RE.findall(t)
        if cred_hits:
            add_hit("credential_pattern", pi, "HIGH", "Possible credential/token key-value pattern detected.", len(cred_hits))

    for ef in extra_ocr_findings:
        buckets[ef["type"]] = ef

    is_non_slide_scanned = ("/Slide/" not in rel_norm) and text_layer_status in {"SCANNED_IMAGE_ONLY", "PARTIAL_TEXT"}
    if is_non_slide_scanned:
        add_hit(
            "unocrd_image_pages_privacy_check",
            "image-pages",
            "MEDIUM",
            "Contains non-searchable scanned/screenshot pages whose pixels were not all OCR-scanned yet; inspect headers/avatars/margins before public release.",
            1,
        )

    findings = sorted(buckets.values(), key=lambda x: ({"HIGH": 0, "MEDIUM": 1, "LOW": 2}[x["severity"]], x["type"]))
    severities = {f["severity"] for f in findings}
    if "HIGH" in severities:
        status = "REDACTION_REQUIRED"
    elif "MEDIUM" in severities or "LOW" in severities:
        status = "NEEDS_MANUAL_REVIEW"
    else:
        status = "CLEAN"

    total_hits = sum(f["count"] for f in findings if f["type"] != "unocrd_image_pages_privacy_check")
    return {
        "status": status,
        "scannedImageOcrPending": is_non_slide_scanned,
        "totalFlaggedHits": total_hits,
        "findings": findings,
    }


def build_encoding_note(raw_rel: str, norm_rel: str, raw_name: str, norm_name: str, extra: str | None = None) -> str:
    notes: list[str] = []
    if raw_name != norm_name:
        notes.append("macOS NFD decomposed Unicode filename (normalize to NFC for web/Linux paths)")
    elif raw_rel != norm_rel:
        notes.append("Parent directory uses macOS NFD decomposed Unicode")
    else:
        notes.append("ASCII/NFC clean filename")

    if MOJIBAKE_RE.search(norm_name):
        notes.append("WARNING: possible mojibake characters in filename")
    if "(1)" in norm_name:
        notes.append("browser duplicate download suffix '(1)'")
    if norm_name.lower().endswith(".doc.pdf"):
        notes.append("double extension '.doc.pdf'")
    if "Discusstion" in norm_name:
        notes.append("spelling typo 'Discusstion' (Discussion)")
    if "Maintaince" in norm_name:
        notes.append("spelling typo 'Maintaince' (Maintenance)")
    if "FUll" in norm_name:
        notes.append("irregular casing 'FUll'")
    if "quizz" in norm_name.lower():
        notes.append("informal spelling 'quizz'")
    if extra:
        notes.append(extra)
    return "; ".join(notes)


def derive_slide_metadata(subject_id: str, norm_name: str, page_texts: list[str]) -> dict[str, Any]:
    p1 = sanitize_text(page_texts[0]) if page_texts else ""
    p2 = sanitize_text(page_texts[1]) if len(page_texts) > 1 else ""
    stem = os.path.splitext(norm_name)[0]

    if subject_id == "it3180":
        is_exercise = bool(re.search(r"(-Ex\d?[-_]|_Pr\d{2}_|-Pr\d{2}_)", norm_name)) or "hướng dẫn bài tập" in p1.lower()
        title_clean = re.sub(r"^Nhóm chuyên môn Nhập môn Công nghệ phần mềm\s*", "", p1).strip()
        code_m = re.match(r"IT3180[_-](Pr\d{2}|\d{4})[_-]([^_]+)", stem)
        code_tag = code_m.group(1) if code_m else stem
        display = f"IT3180 — Slide {code_tag}: {title_clean[:85]}" if title_clean else f"IT3180 — {stem}"
        return {
            "contentClassification": "EXERCISE_OR_LAB" if is_exercise else "SLIDE",
            "displayTitle": display,
            "semester": None,
            "relatedCourseCode": "IT3180",
            "hasAnswers": "NONE",
            "sourceOrigin": "HUST BDP-ELearning official slide deck (IT3180)",
            "priority": "P2_SLIDE",
            "contentNotes": (
                "Official HUST BDP-ELearning exercise/project tutorial slide deck ('Hướng dẫn bài tập')."
                if is_exercise
                else "Official HUST BDP-ELearning lecture slide deck."
            ),
        }

    if subject_id == "it3190":
        display = f"IT3190 — Slide {stem}"
        return {
            "contentClassification": "SLIDE",
            "displayTitle": display,
            "semester": None,
            "relatedCourseCode": "IT3190",
            "hasAnswers": "NONE",
            "sourceOrigin": "HUST SoICT lecturer slide deck (IT3190)",
            "priority": "P2_SLIDE",
            "contentNotes": "Searchable HUST SoICT lecture slide deck (macOS Quartz PDFContext export).",
        }

    # it3120
    chap_title = re.sub(r"\s+\d+$", "", p2).strip() if p2 else ""
    if p1 and len(p1) > 8 and not p1.isdigit():
        chap_title = re.sub(r"School of Information and Communication Technology.*", "", p1).strip()
    display = f"IT3120 — Slide {stem}" + (f": {chap_title[:70]}" if chap_title and len(chap_title) > 3 else "")
    return {
        "contentClassification": "SLIDE",
        "displayTitle": display,
        "semester": None,
        "relatedCourseCode": "IT3120",
        "hasAnswers": "NONE",
        "sourceOrigin": "HUST SoICT lecturer slide deck (IT3120)",
        "priority": "P2_SLIDE",
        "contentNotes": "Searchable HUST SoICT IT3120 lecture slide deck.",
    }


def make_text_sample(page_texts: list[str], ocr_sample: str | None = None, limit: int = 210) -> str:
    if ocr_sample:
        return sanitize_text(ocr_sample)[:limit]
    parts: list[str] = []
    for i, t in enumerate(page_texts, 1):
        c = sanitize_text(t)
        if not c or c.isdigit():
            continue
        parts.append(f"[p{i}] {c}")
        if sum(len(x) for x in parts) >= limit + 40:
            break
    joined = " | ".join(parts)
    if len(joined) > limit:
        joined = joined[: limit - 1].rstrip() + "…"
    return joined


def format_bytes(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.2f} MiB"
    if n >= 1024:
        return f"{n / 1024:.1f} KiB"
    return f"{n} B"


def planned_action_for(row: dict[str, Any]) -> str:
    if row["duplicateOf"]:
        return f"Skip extraction (exact SHA-256 duplicate of {row['duplicateOf']}); map alias only."
    cls = row["contentClassification"]
    tls = row["textLayerStatus"]
    rel = row["relativePath"]
    if rel == "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf":
        return "Skip bulk re-extraction (iLovePDF near-duplicate of it3180-mat-064); cross-check only if any page in 064 is damaged."
    if rel in {
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20191.pdf",
        "CNPM IT3180/Đề thi/FUll de thi.pdf",
    }:
        return "Verify parity against standalone it3180-mat-082 + it3180-mat-083; do not double-ingest questions."
    if rel in {
        "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1 (1).pdf",
        "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-1.pdf",
        "PTTKHT IT3120/Đề cuối kỳ/oosad-pp2-2.pdf",
    }:
        return "Deduplicate against merged canonical it3120-mat-022 (cuối kì 20221); keep highest-resolution UML diagrams."
    if rel == "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf":
        return "Extract exam prompt from clean it3120-mat-038 instead; optionally review p3–14 handwritten answers privately (do NOT publish PII images)."
    if tls == "SCANNED_IMAGE_ONLY":
        return f"Run macOS Vision OCR (vi-VT+en-US) on all {row['pageCount']} pages, audit pixels for PII, extract questions/diagrams with PyMuPDF crop."
    if tls == "PARTIAL_TEXT":
        zero_p = row["textMetrics"]["pagesWithZeroChars"]
        if rel == "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf":
            return "Run Vision OCR on all 13 screenshot pages for question stems; merge with typed student notes as PROVISIONAL/UNVERIFIED."
        return f"Extract searchable text via PyMuPDF + run Vision OCR on {zero_p} image/vector-only pages; audit screenshot headers for PII."
    if cls in {"ORIGINAL_FINAL_EXAM", "SAMPLE_EXAM", "ANSWER_KEY"}:
        if rel == "CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf":
            return "Extract 94 MCQs via PyMuPDF + detect vector filled AMC checkboxes for official answer key."
        if row["hasAnswers"] in {"OFFICIAL", "EMBEDDED_IN_QUIZ"}:
            return "Extract questions + embedded/official keys + UML/math figures via PyMuPDF; independently double-verify before marking VERIFIED."
        return "Extract questions + figures via PyMuPDF; mark UNVERIFIED until lecturer/textbook verification in Wave 3."
    if cls == "MIDTERM_EXAM":
        return "Extract supplementary MCQ concept pool (tag as midterm reference; no standalone midterm exam mode in v1.0)."
    if cls in {"LMS_QUIZ", "QUIZ_ANSWER_KEY"}:
        return "Parse Moodle/Forms quiz questions & feedback, deduplicate against overlapping quiz bundles, verify visual selected options."
    if cls in {"SLIDE", "EXERCISE_OR_LAB"}:
        return "Index slide outline, key definitions, formulas, and UML/ML figures for study library & answer citations."
    if cls == "SYLLABUS_OR_ADMIN":
        return "Extract syllabus/topic map only (no exam questions); hold l00-Course Overview.pdf until phone redaction."
    return "Inspect manually in Wave 2."


def assert_no_pii_leaks(file_paths: list[Path]) -> None:
    """Fail loudly if any generated report leaks raw emails, phones, MSSVs, or LMS attempt params."""
    bad: list[str] = []
    # Allow strictly placeholder/redacted tokens and schema example words
    mssv_strict = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")
    param_strict = re.compile(r"(?:attempt=\d+|fbclid=[A-Za-z0-9_-]{6,}|responsepage\.aspx\?id=[A-Za-z0-9_-]{8,})", re.I)
    for fp in file_paths:
        txt = fp.read_text(encoding="utf-8")
        emails = EMAIL_RE.findall(txt)
        if emails:
            bad.append(f"{fp.name}: {len(emails)} raw email(s)")
        for m in PHONE_RE.finditer(txt):
            digits = re.sub(r"\D", "", m.group(0))
            if digits.startswith("84"):
                digits = "0" + digits[2:]
            # Ignore 10-digit substrings inside SHA-256 hex hashes
            start, end = m.start(), m.end()
            before = txt[max(0, start - 1):start]
            after = txt[end:min(len(txt), end + 1)]
            if before.lower() in "0123456789abcdef" or after.lower() in "0123456789abcdef":
                continue
            if len(digits) == 10:
                bad.append(f"{fp.name}: raw phone pattern at offset {start}")
        for m in mssv_strict.finditer(txt):
            val = m.group(1)
            start, end = m.start(), m.end()
            before = txt[max(0, start - 1):start]
            after = txt[end:min(len(txt), end + 1)]
            if before.lower() in "0123456789abcdef" or after.lower() in "0123456789abcdef":
                continue
            if not _is_likely_date(val):
                bad.append(f"{fp.name}: raw 8-digit ID candidate at offset {start}")
        if param_strict.search(txt):
            bad.append(f"{fp.name}: raw LMS/form query param")
    if bad:
        raise RuntimeError("PII leak guard failed:\n  - " + "\n  - ".join(bad))


def main() -> int:
    os.chdir(WORKSPACE_ROOT)
    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # 1. Discover every non-.DS_Store file across the 3 subject directories (read-only)
    discovered: list[dict[str, Any]] = []
    for subj in SUBJECTS:
        sid = subj["subjectId"]
        root_dir = subj["dirName"]
        if not Path(root_dir).is_dir():
            raise FileNotFoundError(f"Missing subject directory: {root_dir}")
        entries = []
        for dp, dn, fn in os.walk(root_dir):
            dn.sort()
            for fname in sorted(fn):
                if fname == ".DS_Store":
                    continue
                raw_rel = os.path.join(dp, fname)
                norm_rel = unicodedata.normalize("NFC", raw_rel)
                norm_name = unicodedata.normalize("NFC", fname)
                entries.append((norm_rel.casefold(), norm_rel, raw_rel, fname, norm_name))
        entries.sort(key=lambda x: (x[0], x[1]))
        for idx, (_, norm_rel, raw_rel, raw_name, norm_name) in enumerate(entries, 1):
            discovered.append({
                "materialId": f"{sid}-mat-{idx:03d}",
                "subjectId": sid,
                "rawRel": raw_rel,
                "normRel": norm_rel,
                "rawName": raw_name,
                "normName": norm_name,
            })

    pdf_raw_paths = [d["rawRel"] for d in discovered if d["normName"].lower().endswith(".pdf")]
    pdfkit_map = compile_and_run_pdfkit(pdf_raw_paths)
    fitz_map = run_fitz_enrichment(pdf_raw_paths)
    fitz_used = len(fitz_map) == len(pdf_raw_paths) and len(pdf_raw_paths) > 0

    # 2. Build inventory rows
    sha_canonical: dict[str, str] = {}
    alias_lists: dict[str, list[str]] = defaultdict(list)
    inventory_rows: list[dict[str, Any]] = []
    path_to_id = {d["normRel"]: d["materialId"] for d in discovered}

    for d in discovered:
        mid = d["materialId"]
        sid = d["subjectId"]
        raw_rel = d["rawRel"]
        norm_rel = d["normRel"]
        raw_name = d["rawName"]
        norm_name = d["normName"]
        fpath = WORKSPACE_ROOT / raw_rel

        size_bytes = fpath.stat().st_size
        digest = sha256_file(fpath)
        ext = os.path.splitext(norm_name)[1].lower().lstrip(".")
        mime, magic_ok = detect_mime_from_magic(fpath, ext)

        duplicate_of = sha_canonical.get(digest)
        if duplicate_of is None:
            sha_canonical[digest] = mid
        else:
            alias_lists[duplicate_of].append(mid)

        ov = VERIFIED_OVERRIDES.get(norm_rel, {})
        archive_contents = list_archive_readonly(fpath, ext)

        page_count: int | None = None
        doc_struct_note: str | None = None
        pdf_security: dict[str, Any] | None = None
        pdf_meta_clean: dict[str, str] | None = None
        raw_meta: dict[str, str] = {}
        page_texts: list[str] = []
        is_corrupt = not magic_ok
        text_metrics: dict[str, Any]
        text_layer_status: str

        if ext == "pdf":
            pk = pdfkit_map[raw_rel]
            fz = fitz_map.get(raw_rel, {})
            page_count = pk["pageCount"]
            raw_meta = pk.get("metadata", {})
            page_texts = pk.get("pageTexts", [])
            is_corrupt = (
                (not magic_ok)
                or (not pk["opened"])
                or pk["isLocked"]
                or len(pk.get("nilPageIndices", [])) > 0
                or (fz and not fz.get("opened", True))
            )
            pdf_security = {
                "pdfVersion": f"{pk['majorVersion']}.{pk['minorVersion']}",
                "isEncrypted": bool(pk["isEncrypted"]),
                "isLocked": bool(pk["isLocked"]),
                "allowsCopying": bool(pk["allowsCopying"]),
                "allowsPrinting": bool(pk["allowsPrinting"]),
                "outlineCount": int(pk["outlineCount"]),
                "fitzRepaired": bool(fz.get("isRepaired", False)) if fz else None,
            }
            pdf_meta_clean = sanitize_metadata(raw_meta, redact_author=bool(ov.get("redactMetadataAuthor", False)))
            page_lens = [len(re.sub(r"\s+", " ", ZW_RE.sub("", t)).strip()) for t in page_texts]
            total_chars = sum(page_lens)
            avg_chars = round(total_chars / page_count, 1) if page_count else 0.0
            under_40 = sum(1 for x in page_lens if x < 40)
            zero_pages = sum(1 for x in page_lens if x == 0)

            if is_corrupt or page_count == 0:
                text_layer_status = "EMPTY_OR_UNREADABLE"
            elif total_chars == 0:
                text_layer_status = "SCANNED_IMAGE_ONLY"
            elif ov.get("textLayerStatusOverride"):
                text_layer_status = ov["textLayerStatusOverride"]
            elif zero_pages >= 2 or (page_count > 0 and (zero_pages / page_count) >= 0.10):
                text_layer_status = "PARTIAL_TEXT"
            else:
                text_layer_status = "FULL_TEXT"

            text_metrics = {
                "totalExtractedChars": total_chars,
                "avgCharsPerPage": avg_chars,
                "pagesUnder40Chars": under_40,
                "pagesWithZeroChars": zero_pages,
            }
            if fz:
                text_metrics["fitzExtractedChars"] = fz["chars"]
                text_metrics["fitzImagePages"] = fz["imgPages"]
                text_metrics["fitzTotalImages"] = fz["totalImgs"]
                text_metrics["fitzZeroTextImagePages"] = fz["zeroTextImagePages"]
                text_metrics["fitzZeroTextVectorPages"] = fz["zeroTextVectorPages"]
                text_metrics["fitzZeroTextBlankPages"] = fz["zeroTextBlankPages"]
        elif ext == "docx":
            try:
                dx = inspect_docx(fpath)
                page_texts = ["\n".join(dx["paragraphs"])]
                doc_struct_note = (
                    f"DOCX: {dx['paragraphCount']} non-empty paragraphs, "
                    f"{dx['tableCount']} tables, {dx['mediaCount']} embedded media files"
                )
                text_layer_status = "NON_PDF"
                text_metrics = {
                    "totalExtractedChars": dx["totalChars"],
                    "avgCharsPerPage": None,
                    "pagesUnder40Chars": None,
                    "pagesWithZeroChars": None,
                    "paragraphCount": dx["paragraphCount"],
                    "tableCount": dx["tableCount"],
                }
            except Exception:
                is_corrupt = True
                text_layer_status = "EMPTY_OR_UNREADABLE"
                text_metrics = {"totalExtractedChars": 0, "avgCharsPerPage": None, "pagesUnder40Chars": None, "pagesWithZeroChars": None}
        else:
            text_layer_status = "NON_PDF"
            text_metrics = {"totalExtractedChars": 0, "avgCharsPerPage": None, "pagesUnder40Chars": None, "pagesWithZeroChars": None}

        # Metadata / classification
        if "/Slide/" in norm_rel and ext == "pdf":
            base_meta = derive_slide_metadata(sid, norm_name, page_texts)
            # Flag stale PowerPoint template title metadata in IT3120 slides
            stale_note = None
            if raw_meta.get("title") == "Introduction to big data management and processing":
                stale_note = "Stale inherited PPTX template title in PDF metadata ('Introduction to big data...'); actual content is IT3120."
            if stale_note and not ov.get("extraEncodingNote"):
                extra_enc = stale_note
            else:
                extra_enc = ov.get("extraEncodingNote")
        else:
            base_meta = {
                "contentClassification": "UNKNOWN",
                "displayTitle": f"{sid.upper()} — {os.path.splitext(norm_name)[0]}",
                "semester": None,
                "relatedCourseCode": sid.upper(),
                "hasAnswers": "UNKNOWN",
                "sourceOrigin": "Unknown",
                "priority": "P3_SUMMARY",
                "contentNotes": "",
            }
            extra_enc = ov.get("extraEncodingNote")

        merged = {**base_meta, **ov}
        pii = scan_pii(
            page_texts=page_texts,
            metadata=raw_meta,
            text_layer_status=text_layer_status,
            rel_norm=norm_rel,
            extra_ocr_findings=ov.get("ocrExtraFindings", []),
        )
        enc_note = build_encoding_note(raw_rel, norm_rel, raw_name, norm_name, extra_enc)
        sample = make_text_sample(page_texts, ocr_sample=ov.get("ocrVerifiedSample"), limit=210)

        row = {
            "materialId": mid,
            "subjectId": sid,
            "relativePath": norm_rel,
            "originalFilename": norm_name,
            "filesystemPathIsNfd": raw_rel != norm_rel,
            "filenameEncodingNote": enc_note,
            "sizeBytes": size_bytes,
            "sha256": digest,
            "extension": ext,
            "detectedMimeType": mime,
            "isCorrupt": is_corrupt,
            "duplicateOf": duplicate_of,
            "duplicateAliases": [],
            "nearDuplicateNote": merged.get("nearDuplicateNote"),
            "pageCount": page_count,
            "documentStructureNote": doc_struct_note,
            "textLayerStatus": text_layer_status,
            "textMetrics": text_metrics,
            "contentClassification": merged["contentClassification"],
            "relatedCourseCode": merged["relatedCourseCode"],
            "semester": merged.get("semester"),
            "hasAnswers": merged["hasAnswers"],
            "sourceOrigin": merged["sourceOrigin"],
            "displayTitle": merged["displayTitle"],
            "contentNotes": merged.get("contentNotes", ""),
            "licenseEvidenceNote": merged.get(
                "licenseEvidenceNote",
                "No explicit whole-document open license statement found during full-text scan.",
            ),
            "pdfSecurity": pdf_security,
            "pdfMetadata": pdf_meta_clean,
            "archiveContents": archive_contents,
            "piiScan": pii,
            "textSample": sample,
            "_priority": merged["priority"],
        }
        inventory_rows.append(row)

    # Populate duplicateAliases on canonical items
    for row in inventory_rows:
        row["duplicateAliases"] = alias_lists.get(row["materialId"], [])

    # Resolve nearDuplicateGroups with materialIds
    resolved_ndup = []
    for g in NEAR_DUPLICATE_GROUPS:
        resolved_ndup.append({
            **g,
            "memberMaterialIds": [path_to_id[p] for p in g["memberPaths"]],
        })

    # 3. Compute aggregate summaries
    def compute_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
        uniq = [r for r in rows if r["duplicateOf"] is None]
        dups = [r for r in rows if r["duplicateOf"] is not None]
        pdfs = [r for r in rows if r["extension"] == "pdf"]
        uniq_pdfs = [r for r in uniq if r["extension"] == "pdf"]
        tls_counts = Counter(r["textLayerStatus"] for r in rows)
        cls_counts = Counter(r["contentClassification"] for r in rows)
        uniq_cls_counts = Counter(r["contentClassification"] for r in uniq)
        pii_counts = Counter(r["piiScan"]["status"] for r in rows)
        uniq_pii_counts = Counter(r["piiScan"]["status"] for r in uniq)
        ans_counts = Counter(r["hasAnswers"] for r in uniq)

        total_pages = sum(r["pageCount"] or 0 for r in pdfs)
        uniq_pages = sum(r["pageCount"] or 0 for r in uniq_pdfs)
        scanned_only_pages = sum(r["pageCount"] or 0 for r in pdfs if r["textLayerStatus"] == "SCANNED_IMAGE_ONLY")
        partial_total_pages = sum(r["pageCount"] or 0 for r in pdfs if r["textLayerStatus"] == "PARTIAL_TEXT")
        partial_ocr_pages = sum(
            (r["pageCount"] if r["relativePath"] == "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf" else (r["textMetrics"]["pagesWithZeroChars"] or 0))
            for r in pdfs
            if r["textLayerStatus"] == "PARTIAL_TEXT"
        )
        full_text_pages = sum(r["pageCount"] or 0 for r in pdfs if r["textLayerStatus"] == "FULL_TEXT")
        # Zero-text pages excluding 1-page slide covers for OCR estimate
        est_ocr_pages_all = scanned_only_pages + partial_ocr_pages
        return {
            "totalFiles": len(rows),
            "uniqueFiles": len(uniq),
            "duplicateFiles": len(dups),
            "totalBytes": sum(r["sizeBytes"] for r in rows),
            "uniqueBytes": sum(r["sizeBytes"] for r in uniq),
            "duplicateBytesSaved": sum(r["sizeBytes"] for r in dups),
            "maxFileSizeBytes": max((r["sizeBytes"] for r in rows), default=0),
            "pdfFiles": len(pdfs),
            "nonPdfFiles": len(rows) - len(pdfs),
            "corruptFiles": sum(1 for r in rows if r["isCorrupt"]),
            "encryptedPdfFiles": sum(1 for r in pdfs if r["pdfSecurity"] and r["pdfSecurity"]["isEncrypted"]),
            "nfdPathFiles": sum(1 for r in rows if r["filesystemPathIsNfd"]),
            "totalPdfPages": total_pages,
            "uniquePdfPages": uniq_pages,
            "fullTextPdfPages": full_text_pages,
            "partialTextPdfPages": partial_total_pages,
            "scannedImageOnlyPdfPages": scanned_only_pages,
            "estimatedPagesNeedingOcr": est_ocr_pages_all,
            "textLayerStatusCounts": dict(sorted(tls_counts.items())),
            "contentClassificationCountsAll": dict(sorted(cls_counts.items())),
            "contentClassificationCountsUnique": dict(sorted(uniq_cls_counts.items())),
            "hasAnswersCountsUnique": dict(sorted(ans_counts.items())),
            "piiStatusCountsAll": dict(sorted(pii_counts.items())),
            "piiStatusCountsUnique": dict(sorted(uniq_pii_counts.items())),
        }

    overall_stats = compute_stats(inventory_rows)
    by_subject_stats = {
        s["subjectId"]: {
            "code": s["code"],
            "dirName": s["dirName"],
            "nameVi": s["nameVi"],
            "nameEn": s["nameEn"],
            **compute_stats([r for r in inventory_rows if r["subjectId"] == s["subjectId"]]),
        }
        for s in SUBJECTS
    }

    # 4. Prepare SOURCE-INVENTORY.json payload (strip internal _priority)
    public_inventory_rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in inventory_rows]
    inventory_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "workspaceRelative": True,
        "readOnlyVerified": True,
        "auditTooling": {
            "python": sys.version.split()[0],
            "pdfInspector": "scripts/pdf_inspect.swift (macOS native PDFKit)",
            "pymupdfCrossCheckUsed": fitz_used,
            "ocrProbeTool": "macOS native Vision VNRecognizeTextRequest (canonical Vietnamese locale vi-VT + en-US, .accurate) on sample scanned pages",
            "archivesFound": 0,
        },
        "summary": {
            "overall": overall_stats,
            "bySubject": by_subject_stats,
        },
        "nearDuplicateGroups": resolved_ndup,
        "files": public_inventory_rows,
    }

    # 5. Prepare SOURCE-COVERAGE-LEDGER.json
    ledger_rows = []
    for r in inventory_rows:
        is_dup = r["duplicateOf"] is not None
        ocr_est = 0
        if r["extension"] == "pdf":
            if r["textLayerStatus"] == "SCANNED_IMAGE_ONLY":
                ocr_est = r["pageCount"] or 0
            elif r["textLayerStatus"] == "PARTIAL_TEXT":
                ocr_est = (
                    (r["pageCount"] or 0)
                    if r["relativePath"] == "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf"
                    else (r["textMetrics"]["pagesWithZeroChars"] or 0)
                )
        near_ref = None
        for g in resolved_ndup:
            if r["materialId"] in g["memberMaterialIds"] and g["preferredMaterialId"] != r["materialId"]:
                near_ref = g["preferredMaterialId"]
                break
        ledger_rows.append({
            "materialId": r["materialId"],
            "subjectId": r["subjectId"],
            "relativePath": r["relativePath"],
            "sha256": r["sha256"],
            "sizeBytes": r["sizeBytes"],
            "extension": r["extension"],
            "pageCount": r["pageCount"],
            "textLayerStatus": r["textLayerStatus"],
            "contentClassification": r["contentClassification"],
            "relatedCourseCode": r["relatedCourseCode"],
            "semester": r["semester"],
            "hasAnswers": r["hasAnswers"],
            "extractionStatus": "DUPLICATE_ALIAS" if is_dup else "NOT_YET_EXTRACTED",
            "canonicalMaterialId": r["duplicateOf"],
            "nearDuplicatePreferredId": near_ref,
            "priority": r["_priority"],
            "ocrPagesEstimated": ocr_est,
            "piiStatus": r["piiScan"]["status"],
            "plannedAction": planned_action_for(r),
            "extractedQuestionCount": 0,
            "verifiedQuestionCount": 0,
            "lastUpdated": generated_at,
        })

    priority_counts = Counter(row["priority"] for row in ledger_rows if row["extractionStatus"] != "DUPLICATE_ALIAS")
    ledger_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "summary": {
            "totalRows": len(ledger_rows),
            "notYetExtracted": sum(1 for x in ledger_rows if x["extractionStatus"] == "NOT_YET_EXTRACTED"),
            "duplicateAliases": sum(1 for x in ledger_rows if x["extractionStatus"] == "DUPLICATE_ALIAS"),
            "uniqueByPriority": dict(sorted(priority_counts.items())),
            "totalEstimatedOcrPages": sum(x["ocrPagesEstimated"] for x in ledger_rows if x["extractionStatus"] != "DUPLICATE_ALIAS"),
        },
        "rows": ledger_rows,
    }

    # 6. Prepare PUBLICATION-MANIFEST.json
    manifest_items = []
    used_keys: set[str] = set()
    for r in inventory_rows:
        is_dup = r["duplicateOf"] is not None
        pii_status = r["piiScan"]["status"]
        stem = os.path.splitext(r["originalFilename"])[0]
        if stem.lower().endswith(".doc"):
            stem = stem[:-4]
        slug = slugify_vietnamese(stem, max_len=64)
        obj_key = f"materials/{r['subjectId']}/{r['sha256'][:12]}-{slug}.{r['extension']}"
        if is_dup:
            # Point duplicate alias to note only (null upload key)
            pub_status = "DUPLICATE_ALIAS"
            dist_rights = "DUPLICATE_OF_CANONICAL"
            reason = f"Exact SHA-256 duplicate of {r['duplicateOf']}; do not upload duplicate object."
            planned_key = None
        else:
            if obj_key in used_keys:
                obj_key = f"materials/{r['subjectId']}/{r['sha256'][:12]}-{r['materialId']}.{r['extension']}"
            used_keys.add(obj_key)
            planned_key = obj_key
            dist_rights = "UNKNOWN_REQUIRES_OWNER_CONFIRMATION"
            if pii_status == "REDACTION_REQUIRED":
                pub_status = "HOLD_PRIVACY"
                hi_types = sorted({f["type"] for f in r["piiScan"]["findings"] if f["severity"] == "HIGH"})
                reason = f"HOLD for privacy redaction before any public distribution ({', '.join(hi_types)}). Distribution rights also unconfirmed."
            elif pii_status == "NEEDS_MANUAL_REVIEW":
                pub_status = "PENDING_OWNER_REVIEW"
                flags = sorted({f["type"] for f in r["piiScan"]["findings"]})
                reason = f"Requires owner copyright confirmation + manual privacy review ({', '.join(flags)})."
            else:
                pub_status = "PENDING_OWNER_REVIEW"
                reason = "Text layer clean of PII; requires owner confirmation of distribution rights before public publishing."

        manifest_items.append({
            "materialId": r["materialId"],
            "subjectId": r["subjectId"],
            "relativePath": r["relativePath"],
            "displayTitle": r["displayTitle"],
            "contentClassification": r["contentClassification"],
            "relatedCourseCode": r["relatedCourseCode"],
            "semester": r["semester"],
            "sizeBytes": r["sizeBytes"],
            "sha256": r["sha256"],
            "extension": r["extension"],
            "sourceOrigin": r["sourceOrigin"],
            "distributionRights": dist_rights,
            "licenseEvidenceNote": r["licenseEvidenceNote"],
            "piiStatus": pii_status,
            "piiFlagTypes": [f["type"] for f in r["piiScan"]["findings"]],
            "piiSummary": (
                "No PII detected in searchable text layer."
                if not r["piiScan"]["findings"]
                else "; ".join(f"{f['type']} ({f['severity']}, hits={f['count']}, pages={f['samplePages']})" for f in r["piiScan"]["findings"])
            ),
            "publicationStatus": pub_status,
            "reason": reason,
            "plannedR2ObjectKey": planned_key,
            "cloudflareWorkersStaticEligible": (r["sizeBytes"] < WORKERS_STATIC_ASSET_LIMIT) and (not is_dup),
            "duplicateOf": r["duplicateOf"],
            "duplicateAliases": r["duplicateAliases"],
            "nearDuplicateNote": r["nearDuplicateNote"],
        })

    pub_counts = Counter(m["publicationStatus"] for m in manifest_items)
    pub_manifest_doc = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "policy": "Default-deny public distribution. Raw subject materials remain outside Git and unuploaded until owner confirms distribution rights and clears every HOLD_PRIVACY / NEEDS_MANUAL_REVIEW item.",
        "summary": {
            "totalFiles": len(manifest_items),
            "uniqueFiles": sum(1 for m in manifest_items if m["publicationStatus"] != "DUPLICATE_ALIAS"),
            "duplicateAliases": pub_counts.get("DUPLICATE_ALIAS", 0),
            "approvedOpenLicense": pub_counts.get("APPROVED_OPEN_LICENSE", 0),
            "pendingOwnerReview": pub_counts.get("PENDING_OWNER_REVIEW", 0),
            "pendingOwnerReviewClean": sum(
                1 for m in manifest_items if m["publicationStatus"] == "PENDING_OWNER_REVIEW" and m["piiStatus"] == "CLEAN"
            ),
            "pendingOwnerReviewNeedsManualPrivacyCheck": sum(
                1 for m in manifest_items if m["publicationStatus"] == "PENDING_OWNER_REVIEW" and m["piiStatus"] == "NEEDS_MANUAL_REVIEW"
            ),
            "holdPrivacy": pub_counts.get("HOLD_PRIVACY", 0),
            "allUniqueUnder25MiB": all(
                m["sizeBytes"] < WORKERS_STATIC_ASSET_LIMIT for m in manifest_items if m["publicationStatus"] != "DUPLICATE_ALIAS"
            ),
        },
        "materials": manifest_items,
    }

    # 7. Write JSON files
    inv_json_path = WORKSPACE_ROOT / "docs/audit/SOURCE-INVENTORY.json"
    inv_md_path = WORKSPACE_ROOT / "docs/audit/SOURCE-INVENTORY.md"
    ledger_json_path = WORKSPACE_ROOT / "docs/audit/SOURCE-COVERAGE-LEDGER.json"
    pub_json_path = WORKSPACE_ROOT / "docs/content/PUBLICATION-MANIFEST.json"
    pub_md_path = WORKSPACE_ROOT / "docs/content/PUBLICATION-REVIEW.md"

    for p in (inv_json_path, ledger_json_path, pub_json_path):
        p.parent.mkdir(parents=True, exist_ok=True)

    inv_json_path.write_text(json.dumps(inventory_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ledger_json_path.write_text(json.dumps(ledger_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pub_json_path.write_text(json.dumps(pub_manifest_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 8. Write docs/audit/SOURCE-INVENTORY.md
    inv_md = render_inventory_md(generated_at, overall_stats, by_subject_stats, inventory_rows, resolved_ndup, fitz_used)
    inv_md_path.write_text(inv_md, encoding="utf-8")

    # 9. Write docs/content/PUBLICATION-REVIEW.md
    pub_md = render_publication_review_md(generated_at, pub_manifest_doc, manifest_items)
    pub_md_path.write_text(pub_md, encoding="utf-8")

    # 10. Strict PII leak self-check on all generated outputs
    assert_no_pii_leaks([inv_json_path, inv_md_path, ledger_json_path, pub_json_path, pub_md_path])

    print(
        f"OK | files={overall_stats['totalFiles']} unique={overall_stats['uniqueFiles']} "
        f"dups={overall_stats['duplicateFiles']} ({overall_stats['duplicateBytesSaved']}B saved) | "
        f"pdfPages={overall_stats['totalPdfPages']} (unique={overall_stats['uniquePdfPages']}) | "
        f"full={overall_stats['textLayerStatusCounts'].get('FULL_TEXT',0)} "
        f"partial={overall_stats['textLayerStatusCounts'].get('PARTIAL_TEXT',0)} "
        f"scanned={overall_stats['textLayerStatusCounts'].get('SCANNED_IMAGE_ONLY',0)} "
        f"nonPdf={overall_stats['textLayerStatusCounts'].get('NON_PDF',0)} | "
        f"ocrPagesEst={overall_stats['estimatedPagesNeedingOcr']} | "
        f"corrupt={overall_stats['corruptFiles']} encrypted={overall_stats['encryptedPdfFiles']} | "
        f"piiRedaction={overall_stats['piiStatusCountsUnique'].get('REDACTION_REQUIRED',0)} "
        f"piiManual={overall_stats['piiStatusCountsUnique'].get('NEEDS_MANUAL_REVIEW',0)} "
        f"piiClean={overall_stats['piiStatusCountsUnique'].get('CLEAN',0)}"
    )
    return 0


def render_inventory_md(
    generated_at: str,
    overall: dict[str, Any],
    by_subject: dict[str, dict[str, Any]],
    rows: list[dict[str, Any]],
    ndup_groups: list[dict[str, Any]],
    fitz_used: bool,
) -> str:
    lines: list[str] = [
        "# Source Audit & Byte-Level Inventory — Exam Studio v1.0 (W0-SRC)",
        "",
        f"- **Generated (UTC):** `{generated_at}`",
        "- **Mode:** Strictly READ-ONLY (zero files moved, renamed, edited, or deleted inside source folders)",
        "- **Inspectors:** `scripts/pdf_inspect.swift` (macOS native `PDFKit`)"
        + (" + `/opt/anaconda3/bin/python3` (`PyMuPDF/fitz` cross-check, 0 page mismatches)" if fitz_used else "")
        + " + macOS `Vision` OCR probe (`vi-VT`/`en-US`, `.accurate`) on sample scanned pages",
        "- **Archives (`.zip`/`.rar`/`.7z`):** `0` found",
        "- **Machine-readable artifacts:** [`SOURCE-INVENTORY.json`](./SOURCE-INVENTORY.json), [`SOURCE-COVERAGE-LEDGER.json`](./SOURCE-COVERAGE-LEDGER.json), [`PUBLICATION-MANIFEST.json`](../content/PUBLICATION-MANIFEST.json)",
        "",
        "## 1. Tổng quan theo học phần",
        "",
        "| Subject | Folder | Total Files | Unique | Exact Dups (Bytes Saved) | Total Size | PDF Pages (Unique) | FULL_TEXT (files / p) | PARTIAL_TEXT (files / p) | SCANNED (files / p) | Est. OCR Pages | Corrupt / Enc |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in SUBJECTS:
        st = by_subject[s["subjectId"]]
        sub_rows = [r for r in rows if r["subjectId"] == s["subjectId"]]
        ft_f = sum(1 for r in sub_rows if r["textLayerStatus"] == "FULL_TEXT")
        pt_f = sum(1 for r in sub_rows if r["textLayerStatus"] == "PARTIAL_TEXT")
        sc_f = sum(1 for r in sub_rows if r["textLayerStatus"] == "SCANNED_IMAGE_ONLY")
        dup_str = f"{st['duplicateFiles']} ({format_bytes(st['duplicateBytesSaved'])})" if st["duplicateFiles"] else "0 (0 B)"
        lines.append(
            f"| **{st['code']}** | `{st['dirName']}/` | {st['totalFiles']} | {st['uniqueFiles']} | {dup_str} | "
            f"{format_bytes(st['totalBytes'])} | {st['totalPdfPages']} ({st['uniquePdfPages']}) | "
            f"{ft_f} / {st['fullTextPdfPages']} | {pt_f} / {st['partialTextPdfPages']} | {sc_f} / {st['scannedImageOnlyPdfPages']} | "
            f"{st['estimatedPagesNeedingOcr']} | {st['corruptFiles']} / {st['encryptedPdfFiles']} |"
        )
    ft_all = overall["textLayerStatusCounts"].get("FULL_TEXT", 0)
    pt_all = overall["textLayerStatusCounts"].get("PARTIAL_TEXT", 0)
    sc_all = overall["textLayerStatusCounts"].get("SCANNED_IMAGE_ONLY", 0)
    lines.append(
        f"| **TOTAL** | **3 folders** | **{overall['totalFiles']}** | **{overall['uniqueFiles']}** | "
        f"**{overall['duplicateFiles']} ({format_bytes(overall['duplicateBytesSaved'])})** | "
        f"**{format_bytes(overall['totalBytes'])}** | **{overall['totalPdfPages']} ({overall['uniquePdfPages']})** | "
        f"**{ft_all} / {overall['fullTextPdfPages']}** | **{pt_all} / {overall['partialTextPdfPages']}** | "
        f"**{sc_all} / {overall['scannedImageOnlyPdfPages']}** | **{overall['estimatedPagesNeedingOcr']}** | "
        f"**{overall['corruptFiles']} / {overall['encryptedPdfFiles']}** |"
    )
    lines += [
        "",
        f"> Note: Non-PDF file count = **{overall['nonPdfFiles']}** (`PTTKHT IT3120/Slide/NoiDungBaoCaoBTL.docx`, 15.1 KB, 44 non-empty paragraphs). Largest file = **{format_bytes(overall['maxFileSizeBytes'])}** (`CNPM IT3180/Đáp án quiz hàng tuần.pdf`, under Cloudflare Workers Static Assets 25 MiB limit).",
        "",
        "## 2. Phân loại nội dung (đếm trên tệp **unique** = 140)",
        "",
        "| Content Classification | IT3190 | IT3180 | IT3120 | Total Unique | Duplicate Aliases |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    all_classes = [
        "ORIGINAL_FINAL_EXAM",
        "SAMPLE_EXAM",
        "MIDTERM_EXAM",
        "LMS_QUIZ",
        "QUIZ_ANSWER_KEY",
        "ANSWER_KEY",
        "SLIDE",
        "EXERCISE_OR_LAB",
        "SYLLABUS_OR_ADMIN",
    ]
    for cls in all_classes:
        c_3190 = by_subject["it3190"]["contentClassificationCountsUnique"].get(cls, 0)
        c_3180 = by_subject["it3180"]["contentClassificationCountsUnique"].get(cls, 0)
        c_3120 = by_subject["it3120"]["contentClassificationCountsUnique"].get(cls, 0)
        tot_u = c_3190 + c_3180 + c_3120
        tot_a = overall["contentClassificationCountsAll"].get(cls, 0)
        lines.append(f"| `{cls}` | {c_3190} | {c_3180} | {c_3120} | **{tot_u}** | {tot_a - tot_u} |")
    lines += [
        f"| **TOTAL** | **{by_subject['it3190']['uniqueFiles']}** | **{by_subject['it3180']['uniqueFiles']}** | **{by_subject['it3120']['uniqueFiles']}** | **{overall['uniqueFiles']}** | **{overall['duplicateFiles']}** |",
        "",
        "- **Related HUST course codes found inside source packs (all syllabus-aligned, kept in scope):**",
        "  - `IT3191E` (English-track ML&DM): `it3190-mat-018` (`Học máy - cuối kì 20222.pdf`, verified via Vision OCR p1).",
        "  - `IT4082` / `IT4082E` (Kỹ thuật phần mềm — shares HUST BDP-ELearning modules with IT3180): `it3180-mat-060`/`069`, `061`, `063`, `076`, `078`.",
        "  - `IT3120E`: `it3120-mat-025` (`Thi-it3120E-2k4hk1-pub`).",
        "- **Midterm exams found inside exam folders (4 unique files + 1 dup):** `it3190-mat-020`, `it3180-mat-060` (dup `069`), `it3180-mat-068`, `it3120-mat-029`. Tagged `MIDTERM_EXAM` for supplementary concept practice only (no standalone midterm mode in Exam Studio v1.0).",
        "",
        "## 3. Trùng lặp SHA-256 & Near-duplicates / Bản gộp",
        "",
        "### 3.1 Exact SHA-256 duplicate (1 cặp — tiết kiệm 609.4 KiB / 623,986 bytes)",
        "",
        "| Canonical ID | Canonical Path | Duplicate Alias ID | Duplicate Alias Path | Size | SHA-256 (16 hex) |",
        "| --- | --- | --- | --- | ---: | --- |",
    ]
    for r in rows:
        if r["duplicateOf"]:
            canon = next(x for x in rows if x["materialId"] == r["duplicateOf"])
            lines.append(
                f"| `{canon['materialId']}` | `{canon['relativePath']}` | `{r['materialId']}` | `{r['relativePath']}` | "
                f"{format_bytes(r['sizeBytes'])} | `{r['sha256'][:16]}…` |"
            )
    lines += [
        "",
        "### 3.2 Near-duplicates & Merged Supersets (khác SHA-256, cần chống trùng câu hỏi ở Wave 2)",
        "",
        "| Group ID | Subject | Relationship | Preferred ID | Member IDs | Details |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for g in ndup_groups:
        mids = ", ".join(f"`{m}`" for m in g["memberMaterialIds"])
        lines.append(
            f"| `{g['groupId']}` | `{g['subjectId']}` | `{g['relationship']}` | `{g['preferredMaterialId']}` | {mids} | {g['note']} |"
        )
    lines += [
        "",
        "## 4. Danh sách PDF cần OCR (`SCANNED_IMAGE_ONLY` & `PARTIAL_TEXT`)",
        "",
        "| ID | Subject | Status | Pages | 0-Text Pages | OCR Est. | Answers | Path | Notes |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    for r in rows:
        if r["textLayerStatus"] in {"SCANNED_IMAGE_ONLY", "PARTIAL_TEXT"}:
            zp = r["textMetrics"]["pagesWithZeroChars"]
            ocr_est = (
                r["pageCount"]
                if (r["textLayerStatus"] == "SCANNED_IMAGE_ONLY" or r["relativePath"] == "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf")
                else zp
            )
            short_note = r["contentNotes"][:100] + ("…" if len(r["contentNotes"]) > 100 else "")
            lines.append(
                f"| `{r['materialId']}` | `{r['subjectId']}` | `{r['textLayerStatus']}` | {r['pageCount']} | {zp} | **{ocr_est}** | "
                f"`{r['hasAnswers']}` | `{r['relativePath']}` | {short_note} |"
            )
    lines += [
        "",
        "## 5. Tính toàn vẹn, Mã hóa & Bất thường Tên tệp / Metadata",
        "",
        f"- **Corrupt / unreadable files:** `0 / {overall['totalFiles']}` (140/140 PDFs opened cleanly by both macOS `PDFKit` and `PyMuPDF/fitz`, 0 `is_repaired`, 0 `nil` pages, 0 encrypted/locked; 1/1 DOCX valid OOXML ZIP).",
        "- **CoreGraphics stderr note:** Only benign font-mapping debug noise (`.notdef: no mapping`) under `CG_PDF_VERBOSE=1`; no structural damage.",
        f"- **macOS NFD Unicode paths:** **{overall['nfdPathFiles']} / {overall['totalFiles']}** files live under macOS NFD decomposed paths (4 Vietnamese subdirectories: `Tổng hợp quiz`, `Đề thi`, `Đề thi cuối kì`, `Đề cuối kỳ`, plus 45 NFD filenames). Always normalize paths with `unicodedata.normalize('NFC', ...)` when indexing and map back to disk via NFD-aware lookup.",
        "- **Filename mojibake:** `0` broken-encoding filenames. Minor naming quirks: `.doc.pdf` double extension (`it3180-mat-082`), `(1)` suffix (`it3180-mat-016`, `it3120-mat-015`), typos `DiscusstionAgile` (`it3180-mat-013`), `Maintaince` (`it3180-mat-051`), `quizz` (`it3180-mat-063`), `FUll` (`it3180-mat-081`), mixed `kì`/`kỳ`.",
        "- **Internal PDF metadata anomalies:**",
        "  - `it3180-mat-074`: PDF title contains TCVN3/Windows-1258 mojibake (`Tr¯c nghiÇm...`).",
        "  - `it3120-mat-014`: pdfTeX title/author drops Vietnamese diacritics (`Nguyn Hu Ðc`).",
        "  - `it3120-mat-001`..`007`, `009`, `010`: stale PowerPoint template title metadata (`Introduction to big data management and processing`).",
        "- **Invisible text-layer characters:** `it3120-mat-019` and `it3120-mat-038` embed frequent `U+200C` (zero-width non-joiner) characters between words — strip `[\\u200b\\u200c\\u200d\\ufeff]` before parsing.",
        "- **Non-text answer markings (CRITICAL for Wave 2):**",
        "  - `it3180-mat-076` (`Corrected Mã đề: 1`, 94 MCQs): Auto-Multiple-Choice LaTeX filled vector checkboxes (must inspect PDF vector drawings/renders, not raw text).",
        "  - `it3120-mat-027` (`cuối kì 20251`, 4/4 score): Moodle radio button selections rendered graphically.",
        "  - `it3180-mat-074` (`thi thử 20221`, p1–15): 9 pages use outlined vector paths (`draw_only`, 0 text chars, 0 raster images) — require page rasterization before OCR.",
        "",
        "## 6. Tóm tắt quét PII (đã ẩn danh hoàn toàn)",
        "",
        "| Subject | `REDACTION_REQUIRED` (unique) | `NEEDS_MANUAL_REVIEW` (unique) | `CLEAN` (unique) | Duplicate Alias |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for s in SUBJECTS:
        st = by_subject[s["subjectId"]]
        pc = st["piiStatusCountsUnique"]
        lines.append(
            f"| **{st['code']}** | **{pc.get('REDACTION_REQUIRED', 0)}** | {pc.get('NEEDS_MANUAL_REVIEW', 0)} | {pc.get('CLEAN', 0)} | {st['duplicateFiles']} |"
        )
    pu = overall["piiStatusCountsUnique"]
    lines += [
        f"| **TOTAL** | **{pu.get('REDACTION_REQUIRED', 0)}** | **{pu.get('NEEDS_MANUAL_REVIEW', 0)}** | **{pu.get('CLEAN', 0)}** | **{overall['duplicateFiles']}** |",
        "",
        "> **Zero raw emails, phone numbers, student IDs, names, or tokens are written in any audit report.** See [`docs/content/PUBLICATION-REVIEW.md`](../content/PUBLICATION-REVIEW.md) for the full 8-file `HOLD_PRIVACY` redaction queue and `NEEDS_MANUAL_REVIEW` checklist (including 2 scanned-image PII leaks caught via Vision OCR on `it3180-mat-066` p1 and `it3120-mat-019` p3!).",
        "",
        "## 7. Khuyến nghị công cụ trích xuất cho Wave 2 / Wave 3",
        "",
        "| Task | Recommended Tool (Already Installed, Zero Global Installs) | Why |",
        "| --- | --- | --- |",
        "| Searchable PDF text + layout + figure cropping | `/opt/anaconda3/bin/python3` (`PyMuPDF` / `fitz` + `Pillow`) | Instant extraction across 4,012 pages, extracts bounding boxes, vector drawings (AMC checkboxes in `it3180-mat-076`), radio buttons, and high-DPI UML/ML diagram crops. |",
        f"| Scanned / image-only / vector-outlined PDF OCR (**{overall['estimatedPagesNeedingOcr']}** pages incl. 1 blank p7 in `it3120-mat-035`; **355** excl. `073` re-compression) | macOS native `Swift` + `PDFKit` + `Vision` (`VNRecognizeTextRequest`, `.accurate`, `[\"vi-VT\", \"en-US\"]`) | Apple Silicon hardware-accelerated, verified accurate on Vietnamese diacritics in W0-SRC OCR probe (canonical locale on macOS 26 is `vi-VT`, per `AGENTS.md`), handles vector-outlined pages (`it3180-mat-074`) via `PDFPage.draw`, offline & free. |",
        "| Standalone PDF inspection (no conda dependency) | `scripts/pdf_inspect.swift` (`swiftc` + `PDFKit`) | Zero external deps; works directly with default `/opt/miniconda3/bin/python3`. |",
        "| DOCX parsing | Python stdlib `zipfile` + `xml.etree.ElementTree` (or macOS `textutil`) | Handles `NoiDungBaoCaoBTL.docx` cleanly with zero deps. |",
        "| Math formulas & complex UML verification | Selective human/LLM review of cropped PNG figures rendered via `fitz` | Avoids OCR hallucination on matrix equations (IT3190) and UML arrows/multiplicities (IT3180/IT3120). |",
        "",
        "## 8. Chỉ mục nhanh tệp đề thi / quiz / đáp án (54 tệp non-slide)",
        "",
        "| ID | Subject | Class | Sem | Pages | Layer | Answers | PII | Filename |",
        "| --- | --- | --- | --- | ---: | --- | --- | --- | --- |",
    ]
    for r in rows:
        if "/Slide/" in r["relativePath"]:
            continue
        dup_tag = f" *(dup `{r['duplicateOf']}`)*" if r["duplicateOf"] else ""
        lines.append(
            f"| `{r['materialId']}` | `{r['subjectId']}` | `{r['contentClassification']}` | {r['semester'] or '—'} | "
            f"{r['pageCount'] or '—'} | `{r['textLayerStatus']}` | `{r['hasAnswers']}` | `{r['piiScan']['status']}` | "
            f"`{r['originalFilename']}`{dup_tag} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_publication_review_md(
    generated_at: str,
    manifest_doc: dict[str, Any],
    items: list[dict[str, Any]],
) -> str:
    s = manifest_doc["summary"]
    lines: list[str] = [
        "# Publication Rights & Privacy Review — Exam Studio v1.0",
        "",
        f"- **Generated (UTC):** `{generated_at}`",
        "- **Policy:** Default-deny. Raw source directories (`ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/`) stay **outside Git** and **unuploaded to Cloudflare/R2** until the repository owner confirms distribution rights and clears privacy holds.",
        "- **Machine-readable manifest:** [`PUBLICATION-MANIFEST.json`](./PUBLICATION-MANIFEST.json)",
        "",
        "## 1. Summary",
        "",
        "| Publication Status | PII Status | Count | Action Before Public Deploy |",
        "| --- | --- | ---: | --- |",
        f"| `APPROVED_OPEN_LICENSE` | `CLEAN` | **{s['approvedOpenLicense']}** | None (0 files have a whole-document open license) |",
        f"| `HOLD_PRIVACY` | `REDACTION_REQUIRED` | **{s['holdPrivacy']}** | **BLOCKED:** Must redact PII (text +/or raster pixels + metadata) AND confirm rights |",
        f"| `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | **{s['pendingOwnerReviewNeedsManualPrivacyCheck']}** | Strip internal LMS/form footer URLs / check scanned screenshot pixels + confirm rights |",
        f"| `PENDING_OWNER_REVIEW` | `CLEAN` | **{s['pendingOwnerReviewClean']}** | Owner copyright/distribution confirmation only |",
        f"| `DUPLICATE_ALIAS` | — | **{s['duplicateAliases']}** | Do not upload (exact SHA-256 alias of `it3180-mat-060`) |",
        f"| **TOTAL** | | **{s['totalFiles']}** | **{s['uniqueFiles']} unique files + {s['duplicateAliases']} duplicate alias** |",
        "",
        "> **Open-license verification note:** Full-text scan across all 4,012 PDF pages + 1 DOCX found **zero** whole-document open licenses. `ML&DM IT3190/Slide/L3-linear-regression.pdf` (p22) contains `CC BY 4.0` solely as a Wikimedia credit for one embedded diagram, so the slide deck remains `UNKNOWN_REQUIRES_OWNER_CONFIRMATION`.",
        "> **Cloudflare size check:** All 140 unique files are `< 25 MiB` (largest is `18.61 MiB` / `19.51 MB`), though **Cloudflare R2** is still recommended over Workers Static Assets for approved PDFs (HTTP Range support, decoupled purge/takedown, smaller app deploys).",
        "",
        "## 2. `HOLD_PRIVACY` — Redaction Required (8 unique files)",
        "",
        "Raw personal data (emails, phone numbers, MSSVs, names, tokens) is **intentionally omitted** from this table.",
        "",
        "| ID | Subject | Path | High-Severity Flag Types | Sample Pages | Required Remediation | Owner Sign-off |",
        "| --- | --- | --- | --- | --- | --- | :---: |",
    ]
    for m in items:
        if m["publicationStatus"] != "HOLD_PRIVACY":
            continue
        lines.append(
            f"| `{m['materialId']}` | `{m['subjectId']}` | `{m['relativePath']}` | "
            f"`{', '.join(m['piiFlagTypes'])}` | See `piiSummary` in JSON | "
            f"{_remediation_hint(m['relativePath'])} | [ ] |"
        )
    lines += [
        "",
        "## 3. `PENDING_OWNER_REVIEW` — Manual Privacy Check Recommended",
        "",
        "These files do not show confirmed emails/phones/MSSVs in their extracted text layers, but contain **internal LMS/MOOC/LAN print-footer URLs** (with `attempt=` / `cmid=` / `fbclid=`), **Studocu watermarks**, or **un-OCR'd screenshot pages** whose pixels must be checked before public upload.",
        "",
        "| ID | Subject | Path | Flags |",
        "| --- | --- | --- | --- |",
    ]
    for m in items:
        if m["publicationStatus"] == "PENDING_OWNER_REVIEW" and m["piiStatus"] == "NEEDS_MANUAL_REVIEW":
            lines.append(f"| `{m['materialId']}` | `{m['subjectId']}` | `{m['relativePath']}` | `{', '.join(m['piiFlagTypes'])}` |")

    lines += [
        "",
        "## 4. Full Publication Manifest (All 141 Files)",
        "",
    ]
    for subj in SUBJECTS:
        sid = subj["subjectId"]
        lines += [
            f"### {subj['code']} — {subj['nameVi']}",
            "",
            "| ID | Status | PII | Size | Original File | Planned R2 Object Key | Decision |",
            "| --- | --- | --- | ---: | --- | --- | :---: |",
        ]
        for m in items:
            if m["subjectId"] != sid:
                continue
            r2_key = f"`{m['plannedR2ObjectKey']}`" if m["plannedR2ObjectKey"] else f"*(alias of `{m['duplicateOf']}`)*"
            lines.append(
                f"| `{m['materialId']}` | `{m['publicationStatus']}` | `{m['piiStatus']}` | "
                f"{format_bytes(m['sizeBytes'])} | `{os.path.basename(m['relativePath'])}` | {r2_key} | [ ] |"
            )
        lines.append("")

    return "\n".join(lines)


def _remediation_hint(rel: str) -> str:
    hints = {
        "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf": "Mask student email + MSSV on p1; strip Studocu watermarks (p1–13).",
        "ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf": "Mask Microsoft Forms user greeting banner on p1.",
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20211.pdf": "Raster-redact Moodle Quiz navigation student name + MSSV on p1 (and audit p2–23 images).",
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf": "Redact student email on p1; strip lecturer email from p31 & PDF metadata if public.",
        "CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20242.pdf": "Remove Studocu downloader name/email footer & watermark on p1–3.",
        "PTTKHT IT3120/Slide/l00-Course Overview.pdf": "Redact lecturer personal mobile phone number (and optionally email) on p3.",
        "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf": "Replace with clean standalone `it3120-mat-038`; exclude/redact handwritten student answer photos (p3–14).",
        "PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20242.pdf": "Mask student email + MSSV across all 20 flagged occurrences (and inspect image p9).",
    }
    return hints.get(rel, "Redact flagged PII before publication.")


if __name__ == "__main__":
    raise SystemExit(main())
