#!/opt/anaconda3/bin/python3
"""
Deterministic, single-threaded, read-only extractor for ML&DM IT3190/ (20 PDFs).

Strictly read-only on `ML&DM IT3190/`.
Writes ONLY to:
  - .work/it3190/
  - public/figures/it3190/

Usage:
  /opt/anaconda3/bin/python3 scripts/extract_it3190.py [--skip-ocr] [--ocr-only] [--dpi 160]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image

# Ensure single-threaded BLAS/MuPDF behavior on 16GB M1 Pro
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

WORKSPACE_ROOT = Path.cwd()
SOURCE_DIR_NAME = "ML&DM IT3190"
INVENTORY_PATH = WORKSPACE_ROOT / "docs" / "audit" / "SOURCE-INVENTORY.json"
WORK_DIR = WORKSPACE_ROOT / ".work" / "it3190"
TEXTS_DIR = WORK_DIR / "texts"
OCR_DIR = WORK_DIR / "ocr"
RENDERS_DIR = WORK_DIR / "renders"
FIGURES_DIR = WORKSPACE_ROOT / "public" / "figures" / "it3190"

IGNORED_FILENAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SCANNED_CHAR_THRESHOLD = 40

# Stable slug and metadata hints mapped by NFC relativePath
FILE_HINTS: dict[str, dict[str, Any]] = {
    "ML&DM IT3190/Slide/L0-intro.pdf": {
        "slug": "l0-intro",
        "category": "syllabus",
        "chapter": "it3190-ch-00",
        "topics": ["course-overview", "syllabus", "schedule"],
    },
    "ML&DM IT3190/Slide/L1-introduction.pdf": {
        "slug": "l1-introduction",
        "category": "slide",
        "chapter": "it3190-ch-01",
        "topics": ["ml-introduction", "supervised-learning", "unsupervised-learning", "ml-workflow"],
    },
    "ML&DM IT3190/Slide/L1.2-data-mining.pdf": {
        "slug": "l1-2-data-mining",
        "category": "slide",
        "chapter": "it3190-ch-01",
        "topics": ["data-mining", "kdd", "data-information-knowledge", "descriptive-predictive-tasks", "outlier-detection"],
    },
    "ML&DM IT3190/Slide/L2-preprocess.pdf": {
        "slug": "l2-preprocess",
        "category": "slide",
        "chapter": "it3190-ch-02",
        "topics": ["data-preprocessing", "data-cleaning", "missing-values", "noise-smoothing", "integration-normalization", "dimension-reduction", "discretization"],
    },
    "ML&DM IT3190/Slide/L3-linear-regression.pdf": {
        "slug": "l3-linear-regression",
        "category": "slide",
        "chapter": "it3190-ch-03",
        "topics": ["linear-regression", "loss-function", "ols", "regularization", "ridge", "lasso"],
    },
    "ML&DM IT3190/Slide/L4-5-clustering.pdf": {
        "slug": "l4-5-clustering",
        "category": "slide",
        "chapter": "it3190-ch-04",
        "topics": ["unsupervised-learning", "clustering", "k-means", "online-k-means", "distance-metrics", "outliers"],
    },
    "ML&DM IT3190/Slide/L6-model-assessment.pdf": {
        "slug": "l6-model-assessment",
        "category": "slide",
        "chapter": "it3190-ch-05",
        "topics": ["model-assessment", "hold-out", "stratified-sampling", "cross-validation", "loocv", "bootstrap", "model-selection", "accuracy", "confusion-matrix", "precision-recall", "f1"],
    },
    "ML&DM IT3190/Slide/L7-KNN.pdf": {
        "slug": "l7-knn",
        "category": "slide",
        "chapter": "it3190-ch-06",
        "topics": ["knn", "instance-based-learning", "distance-metrics", "normalization", "weighted-knn"],
    },
    "ML&DM IT3190/Slide/L8-random-forests.pdf": {
        "slug": "l8-random-forests",
        "category": "slide",
        "chapter": "it3190-ch-07",
        "topics": ["decision-trees", "id3", "entropy", "information-gain", "gain-ratio", "pruning", "regression-trees", "bagging", "random-forests"],
    },
    "ML&DM IT3190/Slide/L9-prob-model.pdf": {
        "slug": "l9-prob-model",
        "category": "slide",
        "chapter": "it3190-ch-08",
        "topics": ["probabilistic-models", "bayes-theorem", "gaussian-distribution", "gmm", "mle", "map", "gaussian-naive-bayes", "multinomial-naive-bayes"],
    },
    "ML&DM IT3190/Slide/L9.1-pro-models-em.pdf": {
        "slug": "l9-1-prob-models-em",
        "category": "slide",
        "chapter": "it3190-ch-08",
        "topics": ["em-algorithm", "gmm", "lower-bound", "latent-variables", "expectation-maximization"],
    },
    "ML&DM IT3190/Slide/L10-neural-network.pdf": {
        "slug": "l10-neural-network",
        "category": "slide",
        "chapter": "it3190-ch-09",
        "topics": ["neural-networks", "activation-functions", "sigmoid", "tanh", "relu", "perceptron", "gradient-descent", "mlp", "backpropagation", "momentum"],
    },
    "ML&DM IT3190/Slide/L11-SVM.pdf": {
        "slug": "l11-svm",
        "category": "slide",
        "chapter": "it3190-ch-10",
        "topics": ["svm", "maximum-margin", "lagrange-duality", "kkt", "soft-margin", "slack-variables", "nonlinear-svm", "kernel-trick"],
    },
    "ML&DM IT3190/Slide/L12-assoc-rules.pdf": {
        "slug": "l12-assoc-rules",
        "category": "slide",
        "chapter": "it3190-ch-11",
        "topics": ["association-rules", "support", "confidence", "frequent-itemsets", "apriori", "class-association-rules"],
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20211.pdf": {
        "slug": "ck-20211",
        "category": "final_exam",
        "semester": "20211",
        "courseCode": "IT3190",
        "ocrLangs": ["vi-VT", "en-US"],
        "ocrAllImagePages": True,
        "ocrNativeImages": True,  # 6-7 wide (~1500px) screenshots/page; OCR native images for crisp text
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf": {
        "slug": "ck-20212",
        "category": "final_exam",
        "semester": "20212",
        "courseCode": "IT3190",
        "ocrLangs": ["vi-VT", "en-US"],
        "ocrAllImagePages": True,  # PARTIAL_TEXT: question stems live inside screenshots!
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20221.pdf": {
        "slug": "ck-20221",
        "category": "final_exam",
        "semester": "20221",
        "courseCode": "IT3190",
        "ocrLangs": ["vi-VT", "en-US"],
        "ocrAllImagePages": True,
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20222.pdf": {
        "slug": "ck-20222",
        "category": "final_exam",
        "semester": "20222",
        "courseCode": "IT3191E",
        "ocrLangs": ["en-US", "vi-VT"],
        "ocrAllImagePages": True,
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf": {
        "slug": "ck-20242",
        "category": "final_exam",
        "semester": "20242",
        "courseCode": "IT3190",
        "ocrLangs": ["vi-VT", "en-US"],
        "ocrAllImagePages": False,
    },
    "ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf": {
        "slug": "gk-20261",
        "category": "midterm_exam",
        "semester": "20261",
        "courseCode": "IT3190",
        "ocrLangs": ["vi-VT", "en-US"],
        "ocrAllImagePages": False,
    },
}

SWIFT_OCR_SOURCE = r"""
import Foundation
import Vision
import AppKit

struct OcrLine: Encodable {
    let text: String
    let confidence: Float
    let x: Double
    let y: Double
    let w: Double
    let h: Double
}

struct OcrPageOutput: Encodable {
    let imagePath: String
    let page: Int
    let width: Int
    let height: Int
    let languages: [String]
    let lineCount: Int
    let meanConfidence: Double
    let minConfidence: Double
    let lowConfLineCount: Int
    let lines: [OcrLine]
    let error: String?
}

struct JobItem: Decodable {
    let imagePath: String
    let page: Int
    let languages: [String]
}

func recognizeImage(path: String, page: Int, languages: [String]) -> OcrPageOutput {
    guard let nsImage = NSImage(contentsOfFile: path),
          let tiff = nsImage.tiffRepresentation,
          let rep = NSBitmapImageRep(data: tiff),
          let cgImage = rep.cgImage else {
        return OcrPageOutput(
            imagePath: path, page: page, width: 0, height: 0,
            languages: languages, lineCount: 0, meanConfidence: 0,
            minConfidence: 0, lowConfLineCount: 0, lines: [],
            error: "Failed to load image"
        )
    }

    var collected: [OcrLine] = []
    var reqError: String? = nil

    let request = VNRecognizeTextRequest { req, err in
        if let err = err {
            reqError = err.localizedDescription
            return
        }
        guard let obsList = req.results as? [VNRecognizedTextObservation] else { return }
        for obs in obsList {
            guard let top = obs.topCandidates(1).first else { continue }
            let box = obs.boundingBox
            // Convert Vision bottom-left normalized coords to top-left normalized coords
            let topY = 1.0 - Double(box.origin.y + box.size.height)
            collected.append(OcrLine(
                text: top.string,
                confidence: top.confidence,
                x: Double(box.origin.x),
                y: topY,
                w: Double(box.size.width),
                h: Double(box.size.height)
            ))
        }
    }
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = languages
    request.minimumTextHeight = 0.004

    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    do {
        try handler.perform([request])
    } catch {
        reqError = error.localizedDescription
    }

    // Reading-order sort: cluster lines whose vertical centers are close
    collected.sort { a, b in
        let ay = a.y + a.h * 0.5
        let by = b.y + b.h * 0.5
        let tol = max(min(a.h, b.h) * 0.55, 0.006)
        if abs(ay - by) <= tol {
            return a.x < b.x
        }
        return ay < by
    }

    let confs = collected.map { Double($0.confidence) }
    let meanC = confs.isEmpty ? 0.0 : confs.reduce(0.0, +) / Double(confs.count)
    let minC = confs.min() ?? 0.0
    let lowCount = confs.filter { $0 < 0.65 }.count

    return OcrPageOutput(
        imagePath: path,
        page: page,
        width: cgImage.width,
        height: cgImage.height,
        languages: languages,
        lineCount: collected.count,
        meanConfidence: (meanC * 1000.0).rounded() / 1000.0,
        minConfidence: (minC * 1000.0).rounded() / 1000.0,
        lowConfLineCount: lowCount,
        lines: collected,
        error: reqError
    )
}

guard CommandLine.arguments.count == 3 else {
    fputs("Usage: ocr_tool <jobs.json> <output.json>\n", stderr)
    exit(2)
}

let jobsUrl = URL(fileURLWithPath: CommandLine.arguments[1])
let outUrl = URL(fileURLWithPath: CommandLine.arguments[2])

do {
    let data = try Data(contentsOf: jobsUrl)
    let jobs = try JSONDecoder().decode([JobItem].self, from: data)
    var results: [OcrPageOutput] = []
    results.reserveCapacity(jobs.count)
    for (idx, job) in jobs.enumerated() {
        autoreleasepool {
            let res = recognizeImage(path: job.imagePath, page: job.page, languages: job.languages)
            results.append(res)
            if (idx + 1) % 10 == 0 || idx + 1 == jobs.count {
                fputs("[OCR] \(idx + 1)/\(jobs.count) done: p\(job.page) lines=\(res.lineCount) mean=\(res.meanConfidence)\n", stderr)
            }
        }
    }
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.prettyPrinted]
    let outData = try encoder.encode(results)
    try outData.write(to: outUrl)
} catch {
    fputs("Fatal OCR error: \(error)\n", stderr)
    exit(1)
}
"""

# Regexes for PII, LMS URLs & watermark redaction in extracted text
RE_STUDOCU_LINE = re.compile(
    r"(?im)^.*(?:messages\.\s*downloaded_by|Downloaded by .*?\(.*?\)|lOMoARcPSD\|\d+|This document is available (?:free of charge )?on\s*studocu|Studocu is not sponsored).*$"
)
RE_STUDOCU_ID = re.compile(r"lOMoARcPSD\|\d+")
RE_SIS_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@sis\.hust\.edu\.vn\b", re.IGNORECASE)
RE_PERSONAL_EMAIL_EXAM = re.compile(r"\b[A-Za-z0-9._%+-]+@(?:gmail|yahoo|outlook|hotmail|icloud|live)\.[A-Za-z]{2,}\b", re.IGNORECASE)
RE_MSSV_8DIGIT = re.compile(r"\b(20(?:1[5-9]|2[0-6])\d{4})\b")
RE_FORMS_GREETING = re.compile(r"(Hi,\s+)([^.\n]{2,60})(\.)")
RE_EXAM_SIGNED_IN = re.compile(r"(?im)^(Signed in as|Account|User|Sinh viên|Họ tên|MSSV)\s*[:：]\s*(.+)$")
RE_LMS_COURSEWARE_URL = re.compile(
    r"https?://(?:soict\.daotao\.ai|lms\.hust\.edu\.vn|courses\.soict\.hust\.edu\.vn|elearning\.hust\.edu\.vn)\S*",
    re.IGNORECASE,
)

# Curated standalone exam figures/tables to export into public/figures/it3190/
EXAM_FIGURE_SPECS: list[dict[str, Any]] = [
    {
        "figureId": "it3190-fig-ck242-p10-01",
        "slug": "ck-20242",
        "pdfPage": 10,
        "xref": 2076,
        "mode": "embedded_xref",
        "questionRef": "CK 20242 — ID3 Decision Tree root attribute",
        "caption": "Bảng tập huấn luyện phân loại mua máy tính (Age, Income, Buy a computer) dùng cho thuật toán ID3 — Đề CK 20242.",
        "category": "table_dataset",
        "upscaleForOcr": 2,
    },
    {
        "figureId": "it3190-fig-gk261-p11-01",
        "slug": "gk-20261",
        "pdfPage": 11,
        "xref": 110,
        "mode": "embedded_xref",
        "questionRef": "GK 20261 — Câu 28 (Confusion matrix accuracy)",
        "caption": "Ma trận nhầm lẫn (Confusion Matrix) bài toán phân loại Buy_computer=yes/no (10.000 mẫu) — Đề GK 20261.",
        "category": "confusion_matrix",
        "upscaleForOcr": 2,
    },
    {
        "figureId": "it3190-fig-ck222-p08-01",
        "slug": "ck-20222",
        "pdfPage": 8,
        "xref": 107,
        "mode": "embedded_xref",
        "questionRef": "CK 20222 (IT3191E) — k-NN Euclidean k=7 at (1, 1)",
        "caption": "Bảng tập dữ liệu huấn luyện k-NN (X1, X2, Class) dùng với khoảng cách Euclid và k=7 — Đề CK 20222 (IT3191E).",
        "category": "table_dataset",
        "upscaleForOcr": 3,
    },
    {
        "figureId": "it3190-fig-ck222-p14-01",
        "slug": "ck-20222",
        "pdfPage": 14,
        "xref": 195,
        "mode": "embedded_xref",
        "questionRef": "CK 20222 (IT3191E) — Association rules 6 transactions",
        "caption": "Bảng 6 giao dịch (Transaction ID, Bought items) cho bài toán khai phá luật kết hợp — Đề CK 20222 (IT3191E).",
        "category": "table_transactions",
        "upscaleForOcr": 3,
    },
    {
        "figureId": "it3190-fig-ck211-p03-01",
        "slug": "ck-20211",
        "pdfPage": 3,
        "xref": 26,
        "mode": "embedded_xref",
        "cropLeftFrac": 0.0,  # preserve full question stem; sidebar starts at x=0 without PII
        "questionRef": "CK 20211 — Question 18 (training dataset x1, x2 -> c1/c2)",
        "caption": "Đề bài & bảng dữ liệu huấn luyện Question 18 (x1, x2, nhãn c1/c2) — Đề CK 20211 (nguồn ảnh chụp Moodle).",
        "category": "table_dataset",
        "upscaleForOcr": 1,
    },
    {
        "figureId": "it3190-fig-ck211-p06-01",
        "slug": "ck-20211",
        "pdfPage": 6,
        "xref": 47,
        "mode": "embedded_xref",
        "cropLeftFrac": 0.0,
        "questionRef": "CK 20211 — Question 33 (Apriori 2-itemsets & support count)",
        "caption": "Đề bài & bảng tập mục kích thước 2 (2-itemsets) cùng support count Question 33 — Đề CK 20211.",
        "category": "table_itemsets",
        "upscaleForOcr": 1,
    },
    {
        "figureId": "it3190-fig-ck212-p06-01",
        "slug": "ck-20212",
        "pdfPage": 6,
        "xref": 205,
        "mode": "embedded_xref",
        "cropLeftFrac": 0.145,
        "questionRef": "CK 20212 — Question 17 (training dataset x1, x2 -> c1/c2)",
        "caption": "Đề bài & bảng dữ liệu huấn luyện Question 17 (x1, x2, nhãn c1/c2) — Đề CK 20212.",
        "category": "table_dataset",
        "upscaleForOcr": 1,
    },
    {
        "figureId": "it3190-fig-ck212-p07-01",
        "slug": "ck-20212",
        "pdfPage": 7,
        "xref": 249,
        "mode": "embedded_xref",
        "cropLeftFrac": 0.145,
        "questionRef": "CK 20212 — Question 20 (training dataset x1, x2 -> c1/c2)",
        "caption": "Đề bài & bảng dữ liệu huấn luyện Question 20 (x1, x2, nhãn c1/c2) — Đề CK 20212.",
        "category": "table_dataset",
        "upscaleForOcr": 1,
    },
    {
        "figureId": "it3190-fig-ck221-p16-01",
        "slug": "ck-20221",
        "pdfPage": 16,
        "xref": None,  # single page image
        "mode": "first_page_image",
        "cropTopFrac": 0.03,  # trim only top Moodle timer edge
        "cropLeftFrac": 0.0,
        "questionRef": "CK 20221 — Question 2 (ID3 Buy a computer training table)",
        "caption": "Ảnh chụp đề bài & bảng dữ liệu huấn luyện ID3 (Buy a computer) Question 2 — Đề CK 20221.",
        "category": "table_dataset",
        "upscaleForOcr": 1,
    },
    {
        "figureId": "it3190-fig-ck221-p33-01",
        "slug": "ck-20221",
        "pdfPage": 33,
        "xref": None,
        "mode": "first_page_image",
        "cropTopFrac": 0.08,
        "cropLeftFrac": 0.13,
        "questionRef": "CK 20221 — Question 22 (Confusion matrix Buy_computer)",
        "caption": "Ảnh chụp đề bài & ma trận nhầm lẫn Question 22 (Buy_computer) — Đề CK 20221.",
        "category": "confusion_matrix",
        "upscaleForOcr": 1,
    },
]

# Math / diagram detection flags for OCR verification
RE_MATH_TOKENS = re.compile(
    r"(?:[=<>≤≥≠±×÷∑∏√∫∞∈∉⊂∪∩αβγδεθλμπρσφωσΣΘΛΠΩ]|"
    r"\b(?:log|ln|exp|argmax|argmin|softmax|sigmoid|relu|tanh|cov|var|mse|rmse|mae|r2|f1|auc|roc|tpr|fpr|gini|entropy)\b|"
    r"\b[Ppqhfwxy]\([^)\n]{1,25}\)|"
    r"\^[-+]?\d|\b\d+/\d+\b|"
    r"\(\s*-?\d+(?:[.,]\d+)?\s*[;,]\s*-?\d+(?:[.,]\d+)?\s*\))"
)
RE_DIAGRAM_HINT = re.compile(
    r"(?i)(?:hình\s*(?:vẽ|bên|dưới|sau|trên)?|đồ\s*thị|biểu\s*đồ|bảng\s*(?:sau|dưới|dữ\s*liệu|trên)?|"
    r"sơ\s*đồ|cây\s*quyết\s*định|dendrogram|ma\s*trận\s*nhầm\s*lẫn|confusion\s*matrix|"
    r"\bfigure\b|\bplot\b|\bgraph\b|\bdiagram\b|\bchart\b|\btable\b|\bscatter\b|\bshown below\b|\bhyperplane\b)"
)
RE_MATRIX_OR_TABLE = re.compile(r"(?:\[\s*-?\d+(?:\s+-?\d+)+\s*\]|TP|FP|TN|FN|Actual|Predicted|Dự đoán|Thực tế)")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def compute_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def fallback_slug(rel_nfc: str) -> str:
    stem = Path(rel_nfc).stem.lower()
    decomposed = unicodedata.normalize("NFKD", stem)
    ascii_only = decomposed.replace("đ", "d").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")


def strip_watermarks_for_count(text: str) -> str:
    cleaned = RE_STUDOCU_LINE.sub("", text)
    cleaned = RE_STUDOCU_ID.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def redact_text(text: str, is_exam: bool) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}

    def _sub(pattern: re.Pattern[str], repl: Any, key: str, s: str) -> str:
        new_s, n = pattern.subn(repl, s)
        if n > 0:
            counts[key] = counts.get(key, 0) + n
        return new_s

    out = text
    out = _sub(RE_SIS_EMAIL, "[REDACTED_SIS_EMAIL]", "sis_email", out)
    out = _sub(RE_STUDOCU_ID, "[STUDOCU_WATERMARK_ID]", "studocu_id", out)
    if is_exam:
        out = _sub(RE_PERSONAL_EMAIL_EXAM, "[REDACTED_EMAIL]", "personal_email", out)
        out = _sub(
            RE_STUDOCU_LINE,
            "[REDACTED_STUDOCU_FOOTER]",
            "studocu_footer",
            out,
        )
        out = _sub(RE_FORMS_GREETING, r"\1[REDACTED_USER]\3", "forms_greeting_name", out)
        out = _sub(RE_MSSV_8DIGIT, "[REDACTED_MSSV]", "mssv_8digit", out)
        out = _sub(RE_LMS_COURSEWARE_URL, "[REDACTED_LMS_URL]", "lms_courseware_url", out)
    return out, counts


def load_inventory() -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    by_sha: dict[str, list[dict[str, Any]]] = {}
    if not INVENTORY_PATH.exists():
        return by_pair, by_sha
    inv = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    for item in inv.get("files", []):
        if item.get("subjectId") != "it3190":
            continue
        sha = item.get("sha256", "")
        rel = nfc(item.get("relativePath", ""))
        by_pair[(sha, rel)] = item
        by_sha.setdefault(sha, []).append(item)
    return by_pair, by_sha


def walk_source_files() -> tuple[list[tuple[str, str]], list[str]]:
    raw_root = SOURCE_DIR_NAME
    if not os.path.isdir(raw_root):
        raise FileNotFoundError(f"Source directory not found: {raw_root}")
    found: list[tuple[str, str]] = []
    ignored: list[str] = []
    for root, dirs, files in os.walk(raw_root):
        dirs.sort(key=lambda d: nfc(d))
        for fn in sorted(files, key=lambda x: nfc(x)):
            raw_path = os.path.join(root, fn)
            rel_nfc = nfc(raw_path).replace(os.sep, "/")
            if fn in IGNORED_FILENAMES or fn.startswith("._"):
                ignored.append(rel_nfc)
                continue
            found.append((raw_path, rel_nfc))
    return found, ignored


def detect_ocr_flags(lines: list[dict[str, Any]], mean_conf: float, low_conf_count: int) -> list[str]:
    joined = "\n".join(l["text"] for l in lines)
    flags: list[str] = []
    if low_conf_count >= 5 or (len(lines) > 0 and mean_conf < 0.78):
        flags.append("LOW_CONFIDENCE_REVIEW")
    math_hits = RE_MATH_TOKENS.findall(joined)
    if len(math_hits) >= 3:
        flags.append(f"MATH_FORMULAS_VERIFY({len(math_hits)})")
    if "/" in joined or "^" in joined or "√" in joined or "∑" in joined:
        if "FRACTION_OR_EXPONENT_VERIFY" not in flags:
            flags.append("FRACTION_OR_EXPONENT_VERIFY")
    if RE_MATRIX_OR_TABLE.search(joined):
        flags.append("MATRIX_OR_TABLE_VERIFY")
    if RE_DIAGRAM_HINT.search(joined):
        flags.append("POSSIBLE_FIGURE_OR_TABLE")
    return flags


def format_ocr_lines(lines: list[dict[str, Any]]) -> str:
    """Group horizontally adjacent Vision lines on the same visual row with ' | '."""
    if not lines:
        return "[NO TEXT RECOGNIZED]"
    rows: list[list[dict[str, Any]]] = []
    for ln in lines:
        cy = ln["y"] + ln["h"] * 0.5
        if not rows:
            rows.append([ln])
            continue
        prev = rows[-1][-1]
        pcy = prev["y"] + prev["h"] * 0.5
        tol = max(min(ln["h"], prev["h"]) * 0.45, 0.005)
        if abs(cy - pcy) <= tol and ln["x"] >= (prev["x"] + prev["w"] - 0.01):
            rows[-1].append(ln)
        else:
            rows.append([ln])

    out_lines: list[str] = []
    for row in rows:
        row.sort(key=lambda item: item["x"])
        parts: list[str] = []
        for idx, item in enumerate(row):
            txt = item["text"].strip()
            if not txt:
                continue
            if item["confidence"] < 0.50:
                txt = f"{txt} [?conf={item['confidence']:.2f}]"
            if idx > 0:
                gap = item["x"] - (row[idx - 1]["x"] + row[idx - 1]["w"])
                sep = "    " if gap > 0.04 else " "
                parts.append(sep + txt)
            else:
                parts.append(txt)
        line_str = "".join(parts).strip()
        if line_str:
            out_lines.append(line_str)
    return "\n".join(out_lines)


def ensure_swift_ocr_binary() -> Path:
    swift_src = WORK_DIR / "_vision_ocr.swift"
    swift_bin = WORK_DIR / "_vision_ocr_bin"
    need_compile = True
    if swift_src.exists() and swift_bin.exists():
        if swift_src.read_text(encoding="utf-8") == SWIFT_OCR_SOURCE:
            need_compile = False
    if need_compile:
        swift_src.write_text(SWIFT_OCR_SOURCE, encoding="utf-8")
        print("[INFO] Compiling macOS Vision OCR helper (single-process)...", flush=True)
        cmd = [
            "swiftc",
            "-O",
            "-framework", "Foundation",
            "-framework", "Vision",
            "-framework", "AppKit",
            str(swift_src),
            "-o", str(swift_bin),
        ]
        subprocess.run(cmd, check=True)
        print(f"[INFO] Compiled OCR helper -> {swift_bin}", flush=True)
    return swift_bin


def run_native_image_ocr_for_slug(
    raw_path: str,
    entry: dict[str, Any],
    langs: list[str],
    swift_bin: Path,
    dpi_note: int,
) -> dict[str, Any]:
    """OCR embedded high-resolution images directly when dense multi-strip pages blur at 160 DPI."""
    slug = entry["slug"]
    tmp_dir = WORK_DIR / f"_tmp_native_{slug}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(raw_path)
    jobs: list[dict[str, Any]] = []
    job_meta: list[dict[str, Any]] = []
    img_counter = 0
    for pi, pg in enumerate(doc, 1):
        placed: list[tuple[float, float, int, int, int]] = []
        seen_xref_on_page: set[int] = set()
        for im in pg.get_images(full=True):
            xref, w, h = im[0], im[2], im[3]
            if xref in seen_xref_on_page or w < 100 or h < 40:
                continue
            seen_xref_on_page.add(xref)
            rects = pg.get_image_rects(xref)
            y0 = float(rects[0].y0) if rects else 0.0
            x0 = float(rects[0].x0) if rects else 0.0
            placed.append((y0, x0, xref, w, h))
        placed.sort(key=lambda t: (t[0], t[1]))
        for idx_in_page, (_, _, xref, w, h) in enumerate(placed, 1):
            img_counter += 1
            base = doc.extract_image(xref)
            ext = base.get("ext", "png")
            out_img = tmp_dir / f"p{pi:03d}_i{idx_in_page:02d}_x{xref}.{ext}"
            out_img.write_bytes(base["image"])
            jobs.append({
                "imagePath": str(out_img),
                "page": img_counter,
                "languages": langs,
            })
            job_meta.append({
                "pdfPage": pi,
                "indexInPage": idx_in_page,
                "pageImageTotal": len(placed),
                "xref": xref,
                "width": w,
                "height": h,
            })
    doc.close()

    jobs_file = WORK_DIR / f"_jobs_native_{slug}.json"
    raw_tmp_out = WORK_DIR / f"_raw_native_{slug}.json"
    jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    t_ocr = time.time()
    print(f"[INFO] Running native-image Vision OCR on {slug} ({len(jobs)} embedded images across {entry['pageCount']} pages)...", flush=True)
    subprocess.run([str(swift_bin), str(jobs_file), str(raw_tmp_out)], check=True)
    elapsed_ocr = round(time.time() - t_ocr, 2)

    raw_results = json.loads(raw_tmp_out.read_text(encoding="utf-8"))
    jobs_file.unlink(missing_ok=True)
    raw_tmp_out.unlink(missing_ok=True)
    shutil.rmtree(tmp_dir, ignore_errors=True)

    by_page: dict[int, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
    for meta, res in zip(job_meta, raw_results):
        by_page.setdefault(meta["pdfPage"], []).append((meta, res))

    ocr_redactions: dict[str, int] = {}
    all_means: list[float] = []
    flagged_math_pages: list[int] = []
    flagged_fig_pages: list[int] = []
    flagged_low_conf_pages: list[int] = []
    total_lines = 0
    structured_pages: list[dict[str, Any]] = []
    page_blocks: list[str] = []

    for pnum in range(1, entry["pageCount"] + 1):
        items = by_page.get(pnum, [])
        p_lines: list[dict[str, Any]] = []
        p_confs: list[float] = []
        p_low = 0
        sub_blocks: list[str] = []
        sub_json: list[dict[str, Any]] = []
        for meta, res in items:
            lines = res.get("lines", [])
            for ln in lines:
                ln["text"], rc = redact_text(ln["text"], is_exam=True)
                for k, v in rc.items():
                    ocr_redactions[k] = ocr_redactions.get(k, 0) + v
                p_confs.append(float(ln["confidence"]))
                if float(ln["confidence"]) < 0.65:
                    p_low += 1
            p_lines.extend(lines)
            formatted = format_ocr_lines(lines)
            formatted, _ = redact_text(formatted, is_exam=True)
            sub_blocks.append(
                f"--- [IMG {meta['indexInPage']}/{meta['pageImageTotal']} | xref={meta['xref']} | {meta['width']}x{meta['height']} | meanConf={res.get('meanConfidence', 0):.3f}] ---\n"
                f"{formatted}"
            )
            sub_json.append({
                "indexInPage": meta["indexInPage"],
                "xref": meta["xref"],
                "width": meta["width"],
                "height": meta["height"],
                "meanConfidence": res.get("meanConfidence", 0.0),
                "minConfidence": res.get("minConfidence", 0.0),
                "lineCount": len(lines),
                "lines": lines,
            })

        total_lines += len(p_lines)
        mean_c = round(sum(p_confs) / len(p_confs), 3) if p_confs else 0.0
        min_c = round(min(p_confs), 3) if p_confs else 0.0
        all_means.append(mean_c)
        flags = detect_ocr_flags(p_lines, mean_c, p_low)
        if any(f.startswith("MATH_FORMULAS") or f == "FRACTION_OR_EXPONENT_VERIFY" or f == "MATRIX_OR_TABLE_VERIFY" for f in flags):
            flagged_math_pages.append(pnum)
        if "POSSIBLE_FIGURE_OR_TABLE" in flags:
            flagged_fig_pages.append(pnum)
        if "LOW_CONFIDENCE_REVIEW" in flags:
            flagged_low_conf_pages.append(pnum)

        flag_str = ", ".join(flags) if flags else "NONE"
        page_blocks.append(
            f"=== PAGE {pnum} ===\n"
            f"[OCR meta: mode=native_embedded_images | images={len(items)} | lines={len(p_lines)} | meanConf={mean_c:.3f} | minConf={min_c:.3f} | lowConf(<0.65)={p_low} | flags={flag_str}]\n"
            + "\n\n".join(sub_blocks)
            + "\n"
        )
        structured_pages.append({
            "page": pnum,
            "mode": "native_embedded_images",
            "languages": langs,
            "imageCount": len(items),
            "lineCount": len(p_lines),
            "meanConfidence": mean_c,
            "minConfidence": min_c,
            "lowConfLineCount": p_low,
            "flags": flags,
            "images": sub_json,
        })

    header = (
        f"# Vision OCR Output (single-process VNRecognizeTextRequest, level=accurate, mode=native_embedded_images)\n"
        f"# materialId: {entry.get('materialId') or 'UNMATCHED'}\n"
        f"# slug: {slug}\n"
        f"# relativePath: {entry['relativePath']}\n"
        f"# sha256: {entry['sha256']}\n"
        f"# pageCount: {entry['pageCount']} (native embedded images OCR'd: {len(jobs)}; 160 DPI page renders kept at .work/it3190/renders/{slug})\n"
        f"# languages: {', '.join(langs)}\n"
        f"# renderDpi: {dpi_note} (page renders) / native image resolution (OCR input)\n"
        f"# NOTE: Math symbols, superscripts/subscripts, fractions, matrices, negative signs,\n"
        f"#       and Moodle student tick selections MUST be verified against rendered PNGs.\n\n"
    )
    (OCR_DIR / f"{slug}.txt").write_text(header + "\n".join(page_blocks), encoding="utf-8")
    (OCR_DIR / f"{slug}.json").write_text(json.dumps(structured_pages, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "mode": "native_embedded_images",
        "pagesProcessed": entry["pageCount"],
        "imagesProcessed": len(jobs),
        "totalLines": total_lines,
        "overallMeanConfidence": round(sum(all_means) / len(all_means), 3) if all_means else 0.0,
        "elapsedSeconds": elapsed_ocr,
        "flaggedMathPages": flagged_math_pages,
        "flaggedFigureOrTablePages": flagged_fig_pages,
        "flaggedLowConfidencePages": flagged_low_conf_pages,
        "ocrPiiRedactions": ocr_redactions,
        "ocrJsonPath": f".work/it3190/ocr/{slug}.json",
    }


def extract_exam_figures(
    raw_by_slug: dict[str, str],
    entry_by_slug: dict[str, dict[str, Any]],
    run_ocr_check: bool = True,
) -> dict[str, Any]:
    """Export curated standalone exam table/matrix figures to public/figures/it3190/."""
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    ocr_tmp_dir = WORK_DIR / "_tmp_fig_ocr"
    if ocr_tmp_dir.exists():
        shutil.rmtree(ocr_tmp_dir)
    if run_ocr_check:
        ocr_tmp_dir.mkdir(parents=True, exist_ok=True)
    ocr_jobs: list[dict[str, Any]] = []

    for idx, spec in enumerate(EXAM_FIGURE_SPECS, 1):
        slug = spec["slug"]
        raw_path = raw_by_slug.get(slug)
        entry = entry_by_slug.get(slug)
        if not raw_path or not entry:
            continue
        fig_id = spec["figureId"]
        pnum = spec["pdfPage"]
        doc = fitz.open(raw_path)
        pg = doc[pnum - 1]
        if spec["mode"] == "embedded_xref":
            xref = int(spec["xref"])
        else:
            imgs = pg.get_images(full=True)
            if not imgs:
                doc.close()
                continue
            xref = int(imgs[0][0])

        base = doc.extract_image(xref)
        doc.close()

        im = Image.open(BytesIO(base["image"]))
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            conv = im.convert("RGBA")
            bg.paste(conv, mask=conv.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")

        orig_w, orig_h = im.size
        left_f = float(spec.get("cropLeftFrac", 0.0))
        top_f = float(spec.get("cropTopFrac", 0.0))
        right_f = float(spec.get("cropRightFrac", 1.0))
        bottom_f = float(spec.get("cropBottomFrac", 1.0))
        if (left_f, top_f, right_f, bottom_f) != (0.0, 0.0, 1.0, 1.0):
            box = (
                int(round(orig_w * left_f)),
                int(round(orig_h * top_f)),
                int(round(orig_w * right_f)),
                int(round(orig_h * bottom_f)),
            )
            im = im.crop(box)

        # Keep web-friendly max width (<= 1100px) without blurring small tables
        if im.width > 1100:
            new_h = int(round(im.height * (1100.0 / im.width)))
            im = im.resize((1100, new_h), Image.Resampling.LANCZOS)

        out_path = FIGURES_DIR / f"{fig_id}.png"
        im.save(str(out_path), format="PNG", optimize=True, compress_level=9)
        fig_sha = compute_sha256(str(out_path))
        size_bytes = out_path.stat().st_size

        if run_ocr_check:
            scale = int(spec.get("upscaleForOcr", 1))
            if scale > 1:
                up = im.resize((im.width * scale, im.height * scale), Image.Resampling.BICUBIC)
                tmp_png = ocr_tmp_dir / f"{fig_id}.png"
                up.save(str(tmp_png), format="PNG")
                ocr_target = str(tmp_png)
            else:
                ocr_target = str(out_path)
            ocr_jobs.append({
                "imagePath": ocr_target,
                "page": idx,
                "languages": ["en-US", "vi-VT"] if slug == "ck-20222" else ["vi-VT", "en-US"],
            })

        records.append({
            "figureId": fig_id,
            "materialId": entry.get("materialId"),
            "sourceSlug": slug,
            "relativePath": entry["relativePath"],
            "sha256": entry["sha256"],
            "figurePath": f"public/figures/it3190/{fig_id}.png",
            "publicUrl": f"/figures/it3190/{fig_id}.png",
            "figureSha256": fig_sha,
            "pdfPage": pnum,
            "sourceXref": xref,
            "originalSizePx": [orig_w, orig_h],
            "width": im.width,
            "height": im.height,
            "sizeBytes": size_bytes,
            "cropNormalized": [left_f, top_f, right_f, bottom_f],
            "category": spec["category"],
            "questionRef": spec["questionRef"],
            "caption": spec["caption"],
            "containsStudentMarkingsWarning": slug in {"ck-20211", "ck-20212", "ck-20221"},
            "ocrPreview": None,
            "piiCheck": "CLEAN_NO_EMAIL_OR_MSSV",
        })
        im.close()

    if run_ocr_check and ocr_jobs:
        swift_bin = ensure_swift_ocr_binary()
        jf = WORK_DIR / "_jobs_figs.json"
        of = WORK_DIR / "_raw_figs.json"
        jf.write_text(json.dumps(ocr_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run([str(swift_bin), str(jf), str(of)], check=True)
        fig_ocr_res = json.loads(of.read_text(encoding="utf-8"))
        jf.unlink(missing_ok=True)
        of.unlink(missing_ok=True)
        shutil.rmtree(ocr_tmp_dir, ignore_errors=True)
        for rec, res in zip(records, fig_ocr_res):
            txt = format_ocr_lines(res.get("lines", []))
            redacted, rc = redact_text(txt, is_exam=True)
            rec["ocrPreview"] = redacted
            rec["ocrMeanConfidence"] = res.get("meanConfidence", 0.0)
            if rc:
                rec["piiCheck"] = f"REVIEW_REDACTION_TRIGGERED:{rc}"

    index_obj = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3190",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totalFigures": len(records),
        "totalSizeBytes": sum(r["sizeBytes"] for r in records),
        "notes": (
            "Includes pure embedded exam tables/matrices (ck-20242, gk-20261, ck-20222) and "
            "cropped Moodle question-table screenshots (ck-20211, ck-20212, ck-20221). "
            "Microsoft Forms logo on gk-20261 p15 and repeated Open edX Submit buttons on ck-20222 excluded."
        ),
        "figures": records,
    }
    (WORK_DIR / "figures-index.json").write_text(
        json.dumps(index_obj, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[FIGURES] Exported {len(records)} optimized PNGs ({index_obj['totalSizeBytes']:,} bytes) -> public/figures/it3190/", flush=True)
    return index_obj


def emit_visual_sorted_exam_texts(
    raw_by_slug: dict[str, str],
    entry_by_slug: dict[str, dict[str, Any]],
) -> None:
    """Emit visually top-to-bottom sorted text for web print-to-PDF exams (Open edX / MS Forms)."""
    for slug in ("ck-20242", "gk-20261"):
        raw_path = raw_by_slug.get(slug)
        entry = entry_by_slug.get(slug)
        if not raw_path or not entry:
            continue
        doc = fitz.open(raw_path)
        chunks: list[str] = []
        redactions: dict[str, int] = {}
        for idx, page in enumerate(doc, 1):
            raw_txt = page.get_text("text", sort=True) or ""
            collapsed = "\n".join(
                re.sub(r" {3,}", "  ", ln.strip()) for ln in raw_txt.splitlines() if ln.strip()
            )
            redacted, rc = redact_text(collapsed, is_exam=True)
            for k, v in rc.items():
                redactions[k] = redactions.get(k, 0) + v
            chunks.append(f"=== PAGE {idx} ===\n{redacted}\n")
        doc.close()
        header = (
            f"# Visually sorted text (PyMuPDF sort=True, collapsed whitespace) for print-to-PDF reading order\n"
            f"# materialId: {entry.get('materialId') or 'UNMATCHED'}\n"
            f"# slug: {slug}\n"
            f"# relativePath: {entry['relativePath']}\n"
            f"# sha256: {entry['sha256']}\n"
            f"# pageCount: {entry['pageCount']}\n"
            f"# piiRedactions: {json.dumps(redactions, ensure_ascii=False)}\n\n"
        )
        out_path = TEXTS_DIR / f"{slug}-visual.txt"
        out_path.write_text(header + "\n".join(chunks), encoding="utf-8")
        entry["visualTextOutputPath"] = f".work/it3190/texts/{slug}-visual.txt"
        print(f"  [VISUAL-TEXT] {slug}-visual.txt written (redactions={sum(redactions.values())})", flush=True)


def run_extraction(
    dpi: int,
    skip_ocr: bool,
    ocr_only: bool,
    figures_only: bool = False,
    only_slugs: set[str] | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    TEXTS_DIR.mkdir(parents=True, exist_ok=True)
    OCR_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    inv_by_pair, inv_by_sha = load_inventory()
    raw_files, ignored_files = walk_source_files()
    print(f"[INFO] Discovered {len(raw_files)} source files (+ {len(ignored_files)} ignored OS metadata files)", flush=True)

    raw_by_slug: dict[str, str] = {}
    for rp, rnfc in raw_files:
        h = FILE_HINTS.get(rnfc, {})
        raw_by_slug[h.get("slug") or fallback_slug(rnfc)] = rp

    if figures_only:
        cat_loaded = json.loads((WORK_DIR / "catalog.json").read_text(encoding="utf-8"))
        entry_by_slug = {e["slug"]: e for e in cat_loaded["files"]}
        emit_visual_sorted_exam_texts(raw_by_slug, entry_by_slug)
        extract_exam_figures(raw_by_slug, entry_by_slug, run_ocr_check=True)
        (WORK_DIR / "catalog.json").write_text(
            json.dumps(cat_loaded, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return cat_loaded

    seen_sha: dict[str, str] = {}
    catalog_entries: list[dict[str, Any]] = []
    scanned_report: dict[str, Any] = {
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scannedCharThreshold": SCANNED_CHAR_THRESHOLD,
        "renderDpi": dpi,
        "slidesSkippedFromOcr": [],
        "examPagesQueuedForOcr": [],
        "totals": {},
    }

    ocr_jobs_by_slug: dict[str, list[dict[str, Any]]] = {}
    entry_by_slug: dict[str, dict[str, Any]] = {}

    if not ocr_only:
        for raw_path, rel_nfc in raw_files:
            sha = compute_sha256(raw_path)
            size_bytes = os.path.getsize(raw_path)
            filename_nfc = nfc(os.path.basename(raw_path))
            is_nfd = raw_path != rel_nfc
            ext = Path(filename_nfc).suffix.lstrip(".").lower()

            # Inventory lookup
            inv_item = inv_by_pair.get((sha, rel_nfc))
            match_mode = "sha256+relativePath"
            if inv_item is None and sha in inv_by_sha:
                inv_item = inv_by_sha[sha][0]
                match_mode = "sha256_fallback"
            elif inv_item is None:
                match_mode = "none"

            material_id = inv_item.get("materialId") if inv_item else None
            hint = FILE_HINTS.get(rel_nfc, {})
            slug = hint.get("slug") or fallback_slug(rel_nfc)
            category = hint.get("category", "slide" if "/Slide/" in rel_nfc else "final_exam")
            is_exam = category in {"final_exam", "midterm_exam", "quiz", "sample"}
            semester = hint.get("semester") or (inv_item.get("semester") if inv_item else None)
            course_code = hint.get("courseCode") or (inv_item.get("relatedCourseCode") if inv_item else "IT3190")
            has_answers = inv_item.get("hasAnswers", "NONE") if inv_item else "NONE"
            content_classification = inv_item.get("contentClassification") if inv_item else category.upper()

            if sha in seen_sha:
                dedup_status = "EXACT_DUPLICATE"
                duplicate_of = seen_sha[sha]
            else:
                seen_sha[sha] = material_id or rel_nfc
                dedup_status = "UNIQUE"
                duplicate_of = None

            doc = fitz.open(raw_path)
            page_count = len(doc)
            total_raw_chars = 0
            total_clean_chars = 0
            total_images = 0
            image_pages = 0
            scanned_pages: list[int] = []
            ocr_pages: list[int] = []
            page_metrics: list[dict[str, Any]] = []
            text_chunks: list[str] = []
            total_redactions: dict[str, int] = {}

            for idx, page in enumerate(doc):
                pnum = idx + 1
                raw_txt = page.get_text("text") or ""
                clean_txt_count = len(strip_watermarks_for_count(raw_txt))
                raw_len = len(raw_txt.strip())
                imgs = page.get_images(full=True)
                n_imgs = len(imgs)
                total_raw_chars += raw_len
                total_clean_chars += clean_txt_count
                total_images += n_imgs
                if n_imgs > 0:
                    image_pages += 1

                is_under_40 = clean_txt_count < SCANNED_CHAR_THRESHOLD
                if is_under_40:
                    scanned_pages.append(pnum)

                # Decide OCR eligibility: ONLY exam/quiz pages (<40 chars OR partial-text screenshot exams)
                needs_ocr = False
                if is_exam and (is_under_40 or (hint.get("ocrAllImagePages") and n_imgs > 0)):
                    needs_ocr = True
                    ocr_pages.append(pnum)

                redacted_page, r_counts = redact_text(raw_txt, is_exam=is_exam)
                for k, v in r_counts.items():
                    total_redactions[k] = total_redactions.get(k, 0) + v

                text_chunks.append(f"=== PAGE {pnum} ===\n{redacted_page.rstrip()}\n")
                page_metrics.append({
                    "page": pnum,
                    "rawChars": raw_len,
                    "nonWatermarkChars": clean_txt_count,
                    "imageCount": n_imgs,
                    "widthPt": round(float(page.rect.width), 1),
                    "heightPt": round(float(page.rect.height), 1),
                    "under40Chars": is_under_40,
                    "queuedForOcr": needs_ocr,
                })

            # Text layer status
            if inv_item and inv_item.get("textLayerStatus"):
                text_layer_status = inv_item["textLayerStatus"]
            elif total_clean_chars == 0 or len(scanned_pages) == page_count:
                text_layer_status = "SCANNED_IMAGE_ONLY"
            elif hint.get("ocrAllImagePages"):
                text_layer_status = "PARTIAL_TEXT"
            else:
                text_layer_status = "FULL_TEXT"

            # Save text extraction file for searchable & partial-text PDFs (plus annotation stub if >0 chars)
            text_out_rel: str | None = None
            if total_raw_chars > 0:
                header = (
                    f"# materialId: {material_id or 'UNMATCHED'}\n"
                    f"# slug: {slug}\n"
                    f"# relativePath: {rel_nfc}\n"
                    f"# sha256: {sha}\n"
                    f"# pageCount: {page_count}\n"
                    f"# textLayerStatus: {text_layer_status}\n"
                    f"# piiRedactions: {json.dumps(total_redactions, ensure_ascii=False)}\n\n"
                )
                txt_path = TEXTS_DIR / f"{slug}.txt"
                txt_path.write_text(header + "\n".join(text_chunks), encoding="utf-8")
                text_out_rel = f".work/it3190/texts/{slug}.txt"

            # Render ONLY queued exam OCR pages at requested DPI
            renders_dir_rel: str | None = None
            if ocr_pages:
                file_render_dir = RENDERS_DIR / slug
                file_render_dir.mkdir(parents=True, exist_ok=True)
                renders_dir_rel = f".work/it3190/renders/{slug}"
                zoom = dpi / 72.0
                mat = fitz.Matrix(zoom, zoom)
                langs = hint.get("ocrLangs", ["vi-VT", "en-US"])
                jobs: list[dict[str, Any]] = []
                for pnum in ocr_pages:
                    out_png = file_render_dir / f"p{pnum:03d}.png"
                    if not out_png.exists():
                        pg = doc[pnum - 1]
                        pix = pg.get_pixmap(matrix=mat, alpha=False)
                        pix.save(str(out_png))
                        del pix
                    jobs.append({
                        "imagePath": str(out_png),
                        "page": pnum,
                        "languages": langs,
                    })
                ocr_jobs_by_slug[slug] = jobs
                scanned_report["examPagesQueuedForOcr"].append({
                    "materialId": material_id,
                    "slug": slug,
                    "relativePath": rel_nfc,
                    "sha256": sha,
                    "textLayerStatus": text_layer_status,
                    "pageCount": page_count,
                    "under40CharPages": scanned_pages,
                    "queuedOcrPages": ocr_pages,
                    "reason": (
                        "SCANNED_IMAGE_ONLY (<40 chars/page)"
                        if text_layer_status == "SCANNED_IMAGE_ONLY"
                        else "PARTIAL_TEXT (question stems embedded in Moodle screenshots; text layer has only student notes/watermarks)"
                    ),
                    "ocrLanguages": langs,
                    "renderDpi": dpi,
                    "rendersDir": renders_dir_rel,
                })
            elif scanned_pages:
                scanned_report["slidesSkippedFromOcr"].append({
                    "materialId": material_id,
                    "slug": slug,
                    "relativePath": rel_nfc,
                    "category": category,
                    "under40CharPages": scanned_pages,
                    "note": "Slide deck title/section/blank/divider pages (<40 chars); skipped from OCR per policy.",
                })

            doc.close()

            entry: dict[str, Any] = {
                "materialId": material_id,
                "inventoryMatchMode": match_mode,
                "slug": slug,
                "originalFilename": filename_nfc,
                "relativePath": rel_nfc,
                "filesystemPathIsNfd": is_nfd,
                "sha256": sha,
                "sizeBytes": size_bytes,
                "dedupStatus": dedup_status,
                "duplicateOf": duplicate_of,
                "type": ext,
                "pageCount": page_count,
                "totalChars": total_raw_chars,
                "totalNonWatermarkChars": total_clean_chars,
                "avgCharsPerPage": round(total_clean_chars / page_count, 1) if page_count else 0.0,
                "imagePages": image_pages,
                "totalImages": total_images,
                "textLayerStatus": text_layer_status,
                "scannedPages": scanned_pages,
                "scannedPageCount": len(scanned_pages),
                "ocrPages": ocr_pages,
                "ocrPageCount": len(ocr_pages),
                "category": category,
                "contentClassification": content_classification,
                "relatedCourseCode": course_code,
                "semester": semester,
                "hasAnswers": has_answers,
                "chapterMapping": hint.get("chapter"),
                "topicTags": hint.get("topics", []),
                "displayTitle": inv_item.get("displayTitle") if inv_item else filename_nfc,
                "sourceOrigin": inv_item.get("sourceOrigin") if inv_item else None,
                "piiRedactionsApplied": total_redactions,
                "textOutputPath": text_out_rel,
                "ocrOutputPath": f".work/it3190/ocr/{slug}.txt" if ocr_pages else None,
                "ocrStats": None,
                "rendersDir": renders_dir_rel,
                "pageMetrics": page_metrics,
            }
            catalog_entries.append(entry)
            entry_by_slug[slug] = entry
            print(
                f"  [TEXT] {material_id or '???'} {slug:<22} p={page_count:>3} chars={total_clean_chars:>6} "
                f"<40={len(scanned_pages):>2} ocr={len(ocr_pages):>2} redactions={sum(total_redactions.values())}",
                flush=True,
            )

        scanned_report["totals"] = {
            "totalFiles": len(catalog_entries),
            "slideFilesWithUnder40Pages": len(scanned_report["slidesSkippedFromOcr"]),
            "slideUnder40PagesSkipped": sum(len(x["under40CharPages"]) for x in scanned_report["slidesSkippedFromOcr"]),
            "examFilesQueuedForOcr": len(scanned_report["examPagesQueuedForOcr"]),
            "examUnder40CharPages": sum(len(x["under40CharPages"]) for x in scanned_report["examPagesQueuedForOcr"]),
            "examTotalPagesQueuedForOcr": sum(len(x["queuedOcrPages"]) for x in scanned_report["examPagesQueuedForOcr"]),
        }
        (WORK_DIR / "scanned-pages.json").write_text(
            json.dumps(scanned_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        cat_loaded = json.loads((WORK_DIR / "catalog.json").read_text(encoding="utf-8"))
        catalog_entries = cat_loaded["files"]
        entry_by_slug = {e["slug"]: e for e in catalog_entries}
        scanned_report = json.loads((WORK_DIR / "scanned-pages.json").read_text(encoding="utf-8"))
        for item in scanned_report["examPagesQueuedForOcr"]:
            slug = item["slug"]
            rdir = WORKSPACE_ROOT / item["rendersDir"]
            ocr_jobs_by_slug[slug] = [
                {
                    "imagePath": str(rdir / f"p{p:03d}.png"),
                    "page": p,
                    "languages": item["ocrLanguages"],
                }
                for p in item["queuedOcrPages"]
            ]

    # Step 2: Single-process macOS Vision OCR on queued exam pages
    if not skip_ocr and ocr_jobs_by_slug:
        swift_bin = ensure_swift_ocr_binary()
        for slug, jobs in ocr_jobs_by_slug.items():
            if only_slugs and slug not in only_slugs:
                continue
            entry = entry_by_slug[slug]
            hint = FILE_HINTS.get(entry["relativePath"], {})
            if hint.get("ocrNativeImages") and slug in raw_by_slug:
                stats = run_native_image_ocr_for_slug(
                    raw_path=raw_by_slug[slug],
                    entry=entry,
                    langs=jobs[0]["languages"],
                    swift_bin=swift_bin,
                    dpi_note=dpi,
                )
                entry["ocrStats"] = stats
                print(
                    f"  [OCR-NATIVE] {slug}: {stats['imagesProcessed']} imgs across {stats['pagesProcessed']}p, "
                    f"{stats['totalLines']} lines, meanConf={stats['overallMeanConfidence']}, {stats['elapsedSeconds']}s",
                    flush=True,
                )
                continue
            jobs_file = WORK_DIR / f"_jobs_{slug}.json"
            raw_out_file = OCR_DIR / f"{slug}.json"
            txt_out_file = OCR_DIR / f"{slug}.txt"

            print(f"[INFO] Running Vision OCR on {slug} ({len(jobs)} pages, langs={jobs[0]['languages']})...", flush=True)
            jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
            t_ocr = time.time()
            subprocess.run([str(swift_bin), str(jobs_file), str(raw_out_file)], check=True)
            elapsed_ocr = round(time.time() - t_ocr, 2)
            jobs_file.unlink(missing_ok=True)

            pages_data = json.loads(raw_out_file.read_text(encoding="utf-8"))
            ocr_redactions: dict[str, int] = {}
            all_means: list[float] = []
            flagged_math_pages: list[int] = []
            flagged_fig_pages: list[int] = []
            flagged_low_conf_pages: list[int] = []
            total_lines = 0

            header = (
                f"# Vision OCR Output (single-process VNRecognizeTextRequest, level=accurate)\n"
                f"# materialId: {entry.get('materialId') or 'UNMATCHED'}\n"
                f"# slug: {slug}\n"
                f"# relativePath: {entry['relativePath']}\n"
                f"# sha256: {entry['sha256']}\n"
                f"# pageCount: {entry['pageCount']} (OCR pages: {len(pages_data)})\n"
                f"# languages: {', '.join(jobs[0]['languages'])}\n"
                f"# renderDpi: {dpi}\n"
                f"# NOTE: Math symbols, superscripts/subscripts, fractions, matrices, negative signs,\n"
                f"#       and Moodle student tick selections MUST be verified against rendered PNGs.\n\n"
            )
            page_blocks: list[str] = []
            for pdata in pages_data:
                pnum = pdata["page"]
                lines = pdata.get("lines", [])
                total_lines += len(lines)
                mean_c = pdata.get("meanConfidence", 0.0)
                min_c = pdata.get("minConfidence", 0.0)
                low_c = pdata.get("lowConfLineCount", 0)
                all_means.append(mean_c)

                flags = detect_ocr_flags(lines, mean_c, low_c)
                if any(f.startswith("MATH_FORMULAS") or f == "FRACTION_OR_EXPONENT_VERIFY" or f == "MATRIX_OR_TABLE_VERIFY" for f in flags):
                    flagged_math_pages.append(pnum)
                if "POSSIBLE_FIGURE_OR_TABLE" in flags:
                    flagged_fig_pages.append(pnum)
                if "LOW_CONFIDENCE_REVIEW" in flags:
                    flagged_low_conf_pages.append(pnum)

                formatted = format_ocr_lines(lines)
                redacted_ocr, rc = redact_text(formatted, is_exam=True)
                for k, v in rc.items():
                    ocr_redactions[k] = ocr_redactions.get(k, 0) + v

                # Also redact inside stored json lines so no raw PII persists in .json
                for ln in lines:
                    ln["text"], _ = redact_text(ln["text"], is_exam=True)
                pdata["flags"] = flags

                flag_str = ", ".join(flags) if flags else "NONE"
                page_blocks.append(
                    f"=== PAGE {pnum} ===\n"
                    f"[OCR meta: lines={len(lines)} | meanConf={mean_c:.3f} | minConf={min_c:.3f} | lowConf(<0.65)={low_c} | flags={flag_str}]\n"
                    f"{redacted_ocr}\n"
                )

            raw_out_file.write_text(json.dumps(pages_data, ensure_ascii=False, indent=2), encoding="utf-8")
            txt_out_file.write_text(header + "\n".join(page_blocks), encoding="utf-8")

            entry["ocrStats"] = {
                "pagesProcessed": len(pages_data),
                "totalLines": total_lines,
                "overallMeanConfidence": round(sum(all_means) / len(all_means), 3) if all_means else 0.0,
                "elapsedSeconds": elapsed_ocr,
                "flaggedMathPages": flagged_math_pages,
                "flaggedFigureOrTablePages": flagged_fig_pages,
                "flaggedLowConfidencePages": flagged_low_conf_pages,
                "ocrPiiRedactions": ocr_redactions,
                "ocrJsonPath": f".work/it3190/ocr/{slug}.json",
            }
            print(
                f"  [OCR] {slug}: {len(pages_data)}p, {total_lines} lines, "
                f"meanConf={entry['ocrStats']['overallMeanConfidence']}, {elapsed_ocr}s, "
                f"mathPages={len(flagged_math_pages)}, figPages={len(flagged_fig_pages)}",
                flush=True,
            )

    # Step 3: Emit visual-sorted exam companion texts & extract curated figures
    if not ocr_only and not only_slugs:
        emit_visual_sorted_exam_texts(raw_by_slug, entry_by_slug)
        extract_exam_figures(raw_by_slug, entry_by_slug, run_ocr_check=not skip_ocr)

    # Summary + write catalog.json
    total_pages = sum(e["pageCount"] for e in catalog_entries)
    slide_entries = [e for e in catalog_entries if e["category"] in {"slide", "syllabus"}]
    exam_entries = [e for e in catalog_entries if e["category"] in {"final_exam", "midterm_exam", "quiz", "sample"}]
    catalog = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3190",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sourceRoot": SOURCE_DIR_NAME,
        "inventoryLinked": INVENTORY_PATH.exists(),
        "ignoredOsFiles": ignored_files,
        "summary": {
            "totalFiles": len(catalog_entries),
            "uniqueFilesBySha256": len({e["sha256"] for e in catalog_entries}),
            "exactDuplicates": sum(1 for e in catalog_entries if e["dedupStatus"] == "EXACT_DUPLICATE"),
            "slideAndSyllabusFiles": len(slide_entries),
            "slideAndSyllabusPages": sum(e["pageCount"] for e in slide_entries),
            "finalExamFiles": sum(1 for e in exam_entries if e["category"] == "final_exam"),
            "midtermExamFiles": sum(1 for e in exam_entries if e["category"] == "midterm_exam"),
            "examTotalPages": sum(e["pageCount"] for e in exam_entries),
            "totalPages": total_pages,
            "totalNonWatermarkChars": sum(e["totalNonWatermarkChars"] for e in catalog_entries),
            "totalOcrPagesQueued": sum(e["ocrPageCount"] for e in catalog_entries),
            "ocrCompleted": not skip_ocr,
            "elapsedSeconds": round(time.time() - t0, 2),
        },
        "files": catalog_entries,
    }
    (WORK_DIR / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[DONE] Wrote .work/it3190/catalog.json ({len(catalog_entries)} files, {total_pages} pages) in {catalog['summary']['elapsedSeconds']}s", flush=True)
    return catalog


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract text & OCR scanned exam pages from ML&DM IT3190/")
    parser.add_argument("--dpi", type=int, default=160, help="Render DPI for scanned exam pages (default: 160)")
    parser.add_argument("--skip-ocr", action="store_true", help="Skip macOS Vision OCR step")
    parser.add_argument("--ocr-only", action="store_true", help="Run only Vision OCR using existing renders/catalog")
    parser.add_argument("--figures-only", action="store_true", help="Extract/refresh only public/figures/it3190/ and figures-index.json")
    parser.add_argument("--only-slug", action="append", default=[], help="Restrict --ocr-only to specific slug(s)")
    args = parser.parse_args()

    if args.skip_ocr and args.ocr_only:
        print("Cannot pass both --skip-ocr and --ocr-only", file=sys.stderr)
        return 2

    only_slugs = set(args.only_slug) if args.only_slug else None
    run_extraction(
        dpi=args.dpi,
        skip_ocr=args.skip_ocr,
        ocr_only=args.ocr_only,
        figures_only=args.figures_only,
        only_slugs=only_slugs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
