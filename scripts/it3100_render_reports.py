#!/opt/anaconda3/bin/python3
"""
Render all 5 Phase O1 Markdown deliverables directly from docs/v1.3/MATERIAL-INVENTORY.json
and assert zero raw PII across every generated file.

Outputs:
  - docs/v1.3/MATERIAL-INVENTORY.md
  - docs/v1.3/SOURCE-COVERAGE-REPORT.md
  - docs/v1.3/DUPLICATION-REPORT.md
  - docs/v1.3/PUBLICATION-REVIEW.md
  - docs/v1.3/EXTRACTION-ISSUES.md
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
INV_PATH = WORKSPACE_ROOT / "docs" / "v1.3" / "MATERIAL-INVENTORY.json"
RAW_SCAN_PATH = WORKSPACE_ROOT / ".extracted" / "it3100" / "raw_scan.json"
OUT_DIR = WORKSPACE_ROOT / "docs" / "v1.3"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(?:20(?:1[2-9]|2[0-6])\d{4}|(?:19|20|21|22|23|24)52\d{4})(?!\d)")
STUDOCU_ID_RE = re.compile(r"lOMoARcPSD\|\d+", re.I)

CAT_LABELS = {
    "1_OFFICIAL_LECTURE_SLIDES": "1. Official lecture slides",
    "2_HUST_PAST_EXAMS": "2. HUST past exams",
    "3_HUST_MOCK_EXAMS": "3. HUST mock exams",
    "4_QUESTION_BANKS": "4. Question banks",
    "5_THEORY_SUMMARIES": "5. Theory summaries",
    "6_JAVA_EXERCISES": "6. Java exercises",
    "7_WRITTEN_ANSWER_EXAMS": "7. Written-answer exams",
    "8_EXTERNAL_UNIVERSITY_MATERIALS": "8. External university materials",
    "9_UNCLASSIFIED": "9. Unclassified",
}


def assert_zero_raw_pii(text: str, name: str) -> None:
    if EMAIL_RE.search(text):
        raise ValueError(f"Raw email in {name}: {EMAIL_RE.search(text).group(0)}")
    for m in PHONE_RE.finditer(text):
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (e < len(text) and text[e].lower() in "0123456789abcdef"):
            continue
        digits = re.sub(r"\D", "", m.group(0))
        if digits.startswith("84"):
            digits = "0" + digits[2:]
        if len(digits) == 10:
            raise ValueError(f"Raw phone in {name}")
    for m in MSSV_RE.finditer(text):
        s, e = m.start(), m.end()
        if (s > 0 and text[s - 1].lower() in "0123456789abcdef") or (e < len(text) and text[e].lower() in "0123456789abcdef"):
            continue
        val = m.group(0)
        mm, dd = int(val[4:6]), int(val[6:8])
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            continue
        if int(val[4:]) == int(val[:4]) + 1:
            continue
        raise ValueError(f"Raw 8-digit ID in {name}: {val}")
    if STUDOCU_ID_RE.search(text):
        raise ValueError(f"Raw Studocu ID in {name}")


def write_checked(path: Path, content: str) -> None:
    assert_zero_raw_pii(content, path.name)
    path.write_text(content, encoding="utf-8")
    print(f"WROTE {path.relative_to(WORKSPACE_ROOT)} ({len(content)} chars) — PII OK")


def render_material_inventory_md(inv: dict[str, Any]) -> str:
    s = inv["summary"]
    mats = inv["materials"]
    lines: list[str] = []
    lines.append("# Material Inventory — IT3100 Lập trình hướng đối tượng (Phase O1)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generatedAt']}`")
    lines.append("- **Subject:** `it3100` — **IT3100** Lập trình hướng đối tượng (*Object-Oriented Programming*)")
    lines.append("- **Source Folder (STRICTLY READ-ONLY, outside Git):** `Subjects/OOP IT3100/` (located in main workspace `Exam Web/Subjects/OOP IT3100/`; zero original files moved, renamed, edited, or deleted)")
    lines.append("- **Extracted Text & OCR Cache (gitignored):** `.extracted/it3100/` (`text/` + `ocr/` + `raw_scan.json`, ignored via `.gitignore` line 58)")
    lines.append("- **Machine-Readable Inventory:** [`MATERIAL-INVENTORY.json`](./MATERIAL-INVENTORY.json)")
    lines.append("- **Inspection Tools:** `/opt/anaconda3/bin/python3` (`PyMuPDF/fitz` + `Pillow`) + macOS native `Swift` (`PDFKit` + `Vision` `VNRecognizeTextRequest` `.accurate`, `vi-VT` + `en-US`, single sequential process on 20 scanned/image files / 97 pages)")
    lines.append("")
    lines.append("## 1. Executive Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | ---: |")
    lines.append(f"| Total non-junk files | **{s['totalFiles']}** (`{s['pdfFiles']}` PDF + `{s['imageFiles']}` JPG; 3 `.DS_Store` ignored) |")
    lines.append(f"| Unique files (post SHA-256 dedup) | **{s['uniqueFiles']}** (`{s['exactDuplicateAliases']}` exact duplicate alias: `it3100-mat-028` → `it3100-mat-029`) |")
    lines.append(f"| Total size (all / unique) | **{s['totalMiB']} MiB** (`{s['totalBytes']:,}` B) / **{s['uniqueMiB']} MiB** (`{s['uniqueBytes']:,}` B) |")
    lines.append(f"| Total pages (all / unique) | **{s['totalPages']:,}** / **{s['uniquePages']:,}** |")
    lines.append(f"| Corrupt / encrypted PDFs | **{s['corruptFiles']} / {s['encryptedFiles']}** (all 56 files opened cleanly) |")
    lines.append(f"| Files exceeding Cloudflare 25 MiB limit | **{len(s['filesExceeding25MiB'])}** (`it3100-mat-002` 46.92 MiB, `it3100-mat-011` 44.65 MiB, `it3100-mat-038` 53.69 MiB) |")
    lines.append(f"| macOS NFD Unicode paths | **{s['nfdPathFiles']} / {s['totalFiles']}** |")
    lines.append(f"| Verified institution breakdown (all / unique) | **HUST:** `{s['byInstitutionGroupedAll']['HUST']}` (`{s['byInstitutionGroupedUnique']['HUST']}` unique), **External Univ:** `{s['byInstitutionGroupedAll']['EXTERNAL_UNIVERSITY']}`, **Unknown (likely HUST):** `{s['byInstitutionGroupedAll']['UNKNOWN_LIKELY_HUST']}` |")
    lines.append(f"| Official lecture chapters verified | **{s['chaptersVerified']} / 12** (all 12 slides `Bai 01`–`Bai 12` present and readable) |")
    lines.append(f"| Publication status (default-deny) | `APPROVED_PUBLIC: 0`, `PENDING_OWNER_REVIEW: {s['byPublicationStatusAll']['PENDING_OWNER_REVIEW']}`, `HOLD_PRIVACY: {s['byPublicationStatusAll']['HOLD_PRIVACY']}`, `LOCAL_ONLY: {s['byPublicationStatusAll']['LOCAL_ONLY']}`, `DUPLICATE_ALIAS: {s['byPublicationStatusAll']['DUPLICATE_ALIAS']}` |")
    lines.append(f"| PII status | `CLEAN: {s['byPiiStatusAll']['CLEAN']}`, `NEEDS_MANUAL_REVIEW: {s['byPiiStatusAll']['NEEDS_MANUAL_REVIEW']}`, `REDACTION_REQUIRED: {s['byPiiStatusAll']['REDACTION_REQUIRED']}` |")
    lines.append("")

    lines.append("## 2. Breakdown by Document Category (9-Category OOP Taxonomy)")
    lines.append("")
    lines.append("| Category | All Files | Unique Files | Repo `contentClassification` Mapping |")
    lines.append("| --- | ---: | ---: | --- |")
    cat_to_cls: dict[str, set[str]] = {}
    for m in mats:
        cat_to_cls.setdefault(m["documentCategory"], set()).add(m["contentClassification"])
    for ck in sorted(CAT_LABELS.keys()):
        all_c = s["byDocumentCategoryAll"].get(ck, 0)
        uniq_c = s["byDocumentCategoryUnique"].get(ck, 0)
        mapped = ", ".join(f"`{c}`" for c in sorted(cat_to_cls.get(ck, set()))) or "—"
        lines.append(f"| {CAT_LABELS[ck]} (`{ck}`) | {all_c} | {uniq_c} | {mapped} |")
    lines.append(f"| **TOTAL** | **{s['totalFiles']}** | **{s['uniqueFiles']}** | |")
    lines.append("")

    lines.append("## 3. Breakdown by Source Institution (Verified Content vs. Folder Placement)")
    lines.append("")
    lines.append("> **Important audit finding:** `exams/OtherSchool/` contains **13 files**, of which **4 files (`it3100-mat-045`, `046`, `047`, `048`) are verified HUST exams** misplaced in that folder, **1 file (`it3100-mat-049`)** has no explicit school header but closely matches HUST format, and **8 files (`it3100-mat-044`, `050`–`056`)** are confirmed external universities (PTIT, HCMUT, TDTU, UIT VNU-HCM, UET VNU-Hanoi).")
    lines.append("")
    lines.append("| Verified Institution | Code | Files (All) | Files (Unique) | Programming Lang | Material IDs |")
    lines.append("| --- | --- | ---: | ---: | --- | --- |")
    inst_groups: dict[str, list[dict[str, Any]]] = {}
    for m in mats:
        inst_groups.setdefault(m["sourceInstitution"], []).append(m)
    inst_names = {
        "HUST": "ĐH Bách khoa Hà Nội (HUST / SoICT)",
        "UNKNOWN_LIKELY_HUST": "Chưa rõ tiêu đề trường (tương đồng cao HUST)",
        "EXTERNAL_UET_VNU": "ĐH Công nghệ — ĐHQG Hà Nội (UET-VNU)",
        "EXTERNAL_PTIT": "Học viện CNBCVT (PTIT — INT1332)",
        "EXTERNAL_HCMUT": "ĐH Bách khoa — ĐHQG TP.HCM (HCMUT)",
        "EXTERNAL_TDTU": "ĐH Tôn Đức Thắng (TDTU)",
        "EXTERNAL_UIT_VNUHCM": "ĐH CNTT — ĐHQG TP.HCM (UIT-VNUHCM)",
    }
    for ik in ["HUST", "UNKNOWN_LIKELY_HUST", "EXTERNAL_UET_VNU", "EXTERNAL_PTIT", "EXTERNAL_HCMUT", "EXTERNAL_TDTU", "EXTERNAL_UIT_VNUHCM"]:
        grp = inst_groups.get(ik, [])
        uniq = [m for m in grp if m["duplicateOf"] is None]
        langs = ", ".join(sorted({m["programmingLanguage"] for m in grp}))
        ids = ", ".join(f"`{m['materialId'].replace('it3100-mat-', 'm')}`" for m in grp[:8])
        if len(grp) > 8:
            ids += f", … (+{len(grp) - 8})"
        lines.append(f"| {inst_names[ik]} | `{ik}` | {len(grp)} | {len(uniq)} | {langs} | {ids} |")
    lines.append("")

    lines.append("## 4. Full 56-File Inventory Table")
    lines.append("")
    lines.append("| ID | Relative Path | MIME / Size | Pages | Lang / Prog | Institution | Sem | Category / Class | Text Layer | Answers | Dup Group | PII / Pub Status |")
    lines.append("| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- |")
    for m in mats:
        sz = f"{m['sizeMiB']:.2f} MiB" + (" ⚠️>25M" if m["exceeds25MiB"] else "")
        mime_short = "PDF" if m["mimeType"] == "application/pdf" else "JPG"
        sem = m["semester"] or "—"
        cat_num = m["documentCategory"].split("_")[0]
        dup_col = f"`{m['duplicateGroupId']}`" if m["duplicateGroupId"] else "—"
        if m["duplicateOf"]:
            dup_col = f"EXACT→`{m['duplicateOf']}`"
        elif m["preferredCanonicalId"] and m["preferredCanonicalId"] != m["materialId"]:
            dup_col += f" (pref `{m['preferredCanonicalId'].replace('it3100-mat-', 'm')}`)"
        lines.append(
            f"| `{m['materialId']}` | `{m['relativePath']}` | {mime_short} · {sz} | {m['pageCount']} | "
            f"{m['language']} / {m['programmingLanguage']} | `{m['sourceInstitution']}` | {sem} | "
            f"Cat.{cat_num} / `{m['contentClassification']}` | `{m['textLayerStatus']}` | `{m['hasAnswers']}` | "
            f"{dup_col} | `{m['piiStatus']}` / `{m['publicationStatus']}` |"
        )
    lines.append("")
    lines.append("## 5. SHA-256 Digest Registry (First 16 Hex — Full 64-Char in JSON)")
    lines.append("")
    lines.append("| Material ID | Original Filename | Size (Bytes) | SHA-256 (16 hex) | Extraction Method |")
    lines.append("| --- | --- | ---: | --- | --- |")
    for m in mats:
        lines.append(f"| `{m['materialId']}` | `{m['originalFilename']}` | {m['sizeBytes']:,} | `{m['sha256'][:16]}…` | `{m['extractionMethod']}` |")
    lines.append("")
    return "\n".join(lines)


def render_source_coverage_md(inv: dict[str, Any]) -> str:
    s = inv["summary"]
    mats = inv["materials"]
    lines: list[str] = []
    lines.append("# Source Coverage & 12-Chapter Verification Report — IT3100 (Phase O1)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generatedAt']}`")
    lines.append("- **Scope:** Official HUST `IT3100` (Lập trình hướng đối tượng — Java) syllabus verification, exam semester coverage, HUST vs. external material boundary, and Phase O2–O4 readiness.")
    lines.append("")
    lines.append("## 1. 12-Chapter Verification Against Actual Official Lecture Slides")
    lines.append("")
    lines.append("All **12 / 12** expected chapters exist as dedicated HUST SoICT lecture slide PDFs (`Slide/Bai 01` through `Slide/Bai 12`, total **794 slide pages**, **245.06 MiB**). Every slide deck's cover title (page 2) and objectives/outline (page 3) were directly extracted and verified:")
    lines.append("")
    lines.append("| # | Chapter ID | Material ID | Expected Title | Actual Slide Cover Title | Match | Pages | Size (MiB) | Core Topics Verified |")
    lines.append("| ---: | --- | --- | --- | --- | --- | ---: | ---: | --- |")
    for ch in inv["chapterVerification"]:
        topics = "; ".join(ch["keyTopicsFromSlide"])
        sz_flag = f"**{ch['sizeMiB']:.2f} ⚠️**" if ch["exceeds25MiB"] else f"{ch['sizeMiB']:.2f}"
        lines.append(
            f"| {ch['chapterNumber']} | `{ch['chapterId']}` | `{ch['materialId']}` | {ch['expectedTitle']} | "
            f"{ch['actualSlideTitle']} | `{ch['matchStatus']}` | {ch['pageCount']} | {sz_flag} | {topics} |"
        )
    lines.append("")
    lines.append("### Verification Notes on Chapter Titles")
    lines.append("- **8 exact title matches:** Chapters 3, 4, 5, 6, 7, 8, 9, 10 match expected Vietnamese titles verbatim.")
    lines.append("- **3 expanded official slide titles:** Chapter 1 (`Bài 1: Tổng quan về lập trình hướng đối tượng`), Chapter 11 (`Bài 11: Lập trình giao diện GUI với JavaFX`), and Chapter 12 (`Bài 12. Phân tích thiết kế hướng đối tượng và biểu đồ lớp`).")
    lines.append("- **1 short cover title with full topic alignment:** Chapter 2's cover page reads `Bài 2: Cú pháp Java cơ bản`, while its filename (`Bai 02 - Co ban ve Java va UML.pdf`) and page 3 objectives explicitly include UML (`Hiểu được ý nghĩa ngôn ngữ mô hình hóa thống nhất UML, biết các loại biểu đồ thông dụng`). Recommend displaying `Cơ bản về Java và UML` in the Learning Path while noting the slide cover title.")
    lines.append("- **Secondary confirmation:** HUST student theory summary `it3100-mat-015` (`LiThuyetTongHop1.pdf`, 30p) independently mirrors the exact same 12-chapter sequence (`Bài 1`–`Bài 12`).")
    lines.append("")

    lines.append("## 2. HUST Exam Semester & Format Coverage (20161 – 20261)")
    lines.append("")
    lines.append("| Semester | Final Exams (MCQ/MOOC) | Final Exams (Written/Paper) | Mock / Sample Exams | Midterms (Supplementary) | Canonical Sources | Answer Key Status |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    sem_rows = [
        ("`20161`", "—", "`m017` (JPG, mixed MCQ+written)", "—", "`m032` (JPG)", "`m017`, `m032`", "`NONE` (requires compiler/slide verification)"),
        ("`20162`", "—", "`m018` (JPG)", "—", "—", "`m018`", "`NONE` (written rubric authoring)"),
        ("`20172`", "—", "`m019` (JPG, HOLD_PRIVACY)", "—", "—", "`m019`", "`NONE` (written rubric authoring)"),
        ("`20182`", "—", "`m020` (JPG)", "—", "—", "`m020`", "`NONE` (String code-trace + written)"),
        ("`20192`", "—", "`m045` *(in OtherSchool, verified HUST)*", "—", "—", "`m045`", "`NONE` (written rubric authoring)"),
        ("`20201`", "—", "`m021` (JPG)", "—", "—", "`m021`", "`NONE` (code-trace + Narita UML)"),
        ("`20202`", "—", "`m046` *(IT3100E, in OtherSchool, verified HUST)*", "`m036` (36 MCQ; dup `m040`)", "—", "`m036`, `m046`", "`NONE` (36 MCQ + English written)"),
        ("`20211`", "`m022` (21p Moodle scan)", "—", "—", "—", "`m022`", "`NONE` (21 Moodle code-trace MCQs)"),
        ("`20221`", "`m023` (32 MOOC MCQ; dups `m013`, `m039`)", "—", "—", "—", "`m023`", "`NONE` (clean full-text MOOC exam)"),
        ("`20222`", "`m024` (~66 MOOC MCQ; dups `m025`, `m038`)", "—", "`m034` (~43 MOOC MCQ scan)", "`m047` *(JPG, in OtherSchool, verified HUST)*", "`m024`, `m034`, `m047`", "`NONE` (~109 MOOC MCQ + written midterm)"),
        ("`20231`", "—", "`m026` (2p K66 scan, HOLD_PRIVACY)", "—", "`m014` (rumor w/ student sol)", "`m026`, `m014`", "`NONE` (final) / `COMMUNITY_OR_STUDENT` (midterm)"),
        ("`20232`", "—", "—", "`m027` (~100 MOOC analysis + 1 written; dup `m041`)", "`m033` (25 MCQ; dup `m037`)", "`m027`, `m033`", "`COMMUNITY_OR_STUDENT` (`m027`) / `NONE` (`m033`)"),
        ("`20241`", "`m029` (38 MCQ + 1 written; exact dup `m028`)", "—", "—", "—", "`m029`", "`COMMUNITY_OR_STUDENT` (with explanations)"),
        ("`20242`", "`m030` (25 MCQ, yellow highlights)", "`m031` (2 exams: KHMT + TTĐ)", "—", "—", "`m030`, `m031`", "`COMMUNITY_OR_STUDENT` (vector highlight in `m030`)"),
        ("`20251`", "`m042` (40 MCQ, D9-105), `m043` (40 MCQ, IT3100-162252)", "`m031` (K69 KHMT Mobile/Quote)", "—", "—", "`m042`, `m043`, `m031`", "`EMBEDDED_IN_QUIZ` (40+40 answer grids — verify via `javac`)"),
        ("`20261`", "—", "—", "—", "`m048` *(2p Kíp 2, in OtherSchool, verified HUST)*", "`m048`", "`NONE` (written + blurry p.2 MCQ)"),
        ("Undated", "—", "`m049` *(likely HUST sample, 90m)*", "`m035` (387 MS Forms P1+P2)", "—", "`m035`, `m015`, `m016`, `m049`", "`NONE` (`m035`, `m016`, `m049`) / `COMMUNITY_OR_STUDENT` (`m015`)"),
    ]
    for row in sem_rows:
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    lines.append("## 3. HUST vs. External University Segregation Policy")
    lines.append("")
    lines.append("1. **Primary HUST IT3100 Pool (46 unique files: 47 all − 1 exact dup; plus 1 likely-HUST `m049`):**")
    lines.append("   - Includes the **4 misplaced HUST files** discovered inside `exams/OtherSchool/` (`it3100-mat-045` 20192 written, `it3100-mat-046` 20202 SE Dept English track, `it3100-mat-047` 20222 midterm, `it3100-mat-048` 20261 Kíp 2 midterm). Provenance must cite both original relative path and verified HUST origin.")
    lines.append("   - Yields an estimated **~550–650 unique raw HUST MCQ items** (after deduplicating `m035` against `20221`/`20222`/`20202`/`20232` and removing duplicate wrappers) plus **~15 distinct written Java/UML final-exam tasks** (`m017`–`m021`, `m026`, `m027` p.95, `m029` p.36, `m031`, `m045`, `m046`, `m049`).")
    lines.append("   - **Midterm rule (AGENTS.md Section 1):** The 7 midterm files (`m014`, `m032`, `m033`/`037`, `m047`, `m048`, `m055`) are tagged `MIDTERM_EXAM` for supplementary topic practice ONLY — never build a standalone midterm exam mode.")
    lines.append("2. **External University Pool (8 unique files: `m044`, `m050`–`m056`) — Strict Separation:**")
    lines.append("   - **Java-compatible external practice (`7` files):** PTIT `INT1332` (`m044`, 100q w/ key), HCMUT (`m050`, ~180q scan), TDTU (`m051`, 40q w/ key), UET-VNU `INT2204` (`m053`–`m056`, 4 exams). May ONLY be used as clearly badged *External Supplementary Practice* if needed — **NEVER** included in HUST Official Past Exam sets or default HUST Mock Exam pool.")
    lines.append("   - **Out-of-language EXCLUDE (`1` file — CRITICAL):** `it3100-mat-052` (`ÔnCkiDHQG_HCM.pdf`, UIT VNU-HCM, 123 pages) is written in **C++** (`578` C++ markers vs `1` Java mention: pointers, destructors, `virtual`, `cout`). **DO NOT** extract C++ syntax questions into IT3100 (Java)!")
    lines.append("")

    lines.append("## 4. Readiness & Coverage Gaps for Phase O2–O4")
    lines.append("")
    lines.append("- **Strongest source coverage:** Chapters 1–10 and Chapter 12 (Java syntax, encapsulation, constructors/memory, `static`/`final`/overloading, inheritance/composition, abstract class/interface/overriding, polymorphism/casting, generics/collections, exceptions, UML class diagrams) are heavily represented across both slides and HUST past exams (`20202`–`20251`).")
    lines.append("- **Lighter past-exam coverage (needs targeted slide-derived questions in Phase O3):** **Chapter 11 (JavaFX)** has a rich 101-page official slide deck (`it3100-mat-011`) but fewer MCQs in older paper exams; Phase O3 should ensure balanced Chapter 11 coverage grounded directly in `it3100-mat-011`.")
    lines.append("- **Answer verification priority:** Only `2` unique HUST files (`it3100-mat-042`, `it3100-mat-043`) have embedded answer-key grids, and `7` unique HUST files have student/community answers (`m014`, `m015`, `m027`, `m029`, `m030`). **Every single Java code-tracing and theory MCQ promoted to `VERIFIED` in Phase O3 MUST be independently compiled/executed with `javac`/`java` (when code-based) and/or proven against official slides `it3100-mat-001`..`012`.**")
    lines.append("- **Written-answer & rubric richness:** `it3100-mat-031` (3 recent 2024.2–2025.1 written exams), `it3100-mat-045` (20192), `it3100-mat-046` (20202 IT3100E), `it3100-mat-026` (20231 K66), and `it3100-mat-029` p.36 provide authentic HUST `written_code` (`SELF_CHECK` + rubric + model Java solution) items.")
    lines.append("")
    return "\n".join(lines)


def render_duplication_md(inv: dict[str, Any]) -> str:
    s = inv["summary"]
    mats = {m["materialId"]: m for m in inv["materials"]}
    lines: list[str] = []
    lines.append("# Duplication & Near-Duplicate Analysis Report — IT3100 (Phase O1)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generatedAt']}`")
    lines.append("- **Methods:** Exact byte-level SHA-256 hashing across all 56 files + cross-modal 4-shingle/5-shingle Jaccard & containment analysis (combining PyMuPDF extracted text AND Apple Vision OCR text) + exact page-text digest comparison.")
    lines.append("")
    lines.append("## 1. Summary of Deduplication Impact")
    lines.append("")
    lines.append("| Deduplication Tier | Groups | Redundant Files | Bytes Avoidable | Impact |")
    lines.append("| --- | ---: | ---: | ---: | --- |")
    lines.append(f"| Tier 1: Exact SHA-256 duplicate | 1 | 1 (`it3100-mat-028`) | {s['exactDuplicateBytesSaved']:,} B (0.29 MiB) | Mark `DUPLICATE_ALIAS`, skip extraction & upload |")
    lines.append(f"| Tier 2: Document-level near-duplicates (wrappers / re-exports / re-scans) | 5 | 7 (`m013`, `m025`, `m037`, `m038`, `m039`, `m040`, `m041`) | {s['nearDuplicateRedundantBytes']:,} B (76.52 MiB) | Eliminates `53.69 MiB` oversized `oop.pdf` + 4 Studocu PII wrappers + prevents ~300+ duplicate question extractions |")
    lines.append("| Tier 3: Partial question-bank overlaps / supersets | 3 | 0 (keep canonicals, dedup per question) | 0 B | Phase O3 stem-level dedup with multi-source `sourceRefs` |")
    lines.append(f"| **TOTAL REDUNDANT DOCUMENT FOOTPRINT** | **9** | **8 files** | **{s['exactDuplicateBytesSaved'] + s['nearDuplicateRedundantBytes']:,} B (76.81 MiB)** | **48 non-redundant unique source documents** |")
    lines.append("")

    lines.append("## 2. Exact SHA-256 Duplicate (1 Pair)")
    lines.append("")
    lines.append("| Group ID | Canonical ID & Path | Duplicate Alias ID & Path | Size | SHA-256 (16 hex) |")
    lines.append("| --- | --- | --- | ---: | --- |")
    g0 = inv["duplicateGroups"][0]
    c0, a0 = mats["it3100-mat-029"], mats["it3100-mat-028"]
    lines.append(f"| `{g0['groupId']}` | `{c0['materialId']}` (`{c0['relativePath']}`) | `{a0['materialId']}` (`{a0['relativePath']}`) | {c0['sizeBytes']:,} B | `{c0['sha256'][:16]}…` |")
    lines.append("")

    lines.append("## 3. Document-Level Near-Duplicates (5 Groups — 7 Redundant Copies)")
    lines.append("")
    lines.append("| Group ID | Relationship | Preferred Canonical | Redundant Member(s) | Redundant Size | Quantitative Evidence & Rule |")
    lines.append("| --- | --- | --- | --- | ---: | --- |")
    for g in inv["duplicateGroups"][1:6]:
        pref = g["preferredCanonicalId"]
        reds = [m for m in g["memberMaterialIds"] if m != pref]
        red_str = ", ".join(f"`{r}` (`{mats[r]['originalFilename']}`)" for r in reds)
        pref_str = f"`{pref}` (`{mats[pref]['originalFilename']}`)"
        mb = g["bytesSavedIfDeduplicated"] / (1024 * 1024)
        lines.append(f"| `{g['groupId']}` | `{g['type']}` | {pref_str} | {red_str} | {mb:.2f} MiB | {g['evidence']} **Rule:** {g['action']} |")
    lines.append("")

    lines.append("## 4. Partial Question-Bank Overlaps & Supersets (3 Groups — Phase O3 Stem Dedup)")
    lines.append("")
    lines.append("| Group ID | Relationship | Primary Anchor | Overlapping Sources | Quantitative Evidence & Phase O3 Guidance |")
    lines.append("| --- | --- | --- | --- | --- |")
    for g in inv["duplicateGroups"][6:]:
        pref = g["preferredCanonicalId"]
        others = [m for m in g["memberMaterialIds"] if m != pref]
        oth_str = ", ".join(f"`{r}` (`{mats[r]['originalFilename']}`)" for r in others)
        lines.append(f"| `{g['groupId']}` | `{g['type']}` | `{pref}` (`{mats[pref]['originalFilename']}`) | {oth_str} | {g['evidence']} **Rule:** {g['action']} |")
    lines.append("")

    lines.append("## 5. Canonical Extraction Allowlist Rule for Phase O3")
    lines.append("")
    lines.append("To guarantee zero duplicated questions and minimal PII exposure during Phase O3 ingestion:")
    lines.append("- **SKIP completely (8 redundant copies):** `it3100-mat-028` (exact dup), `it3100-mat-013` & `it3100-mat-039` (use `m023`), `it3100-mat-025` & `it3100-mat-038` (use `m024`; consult `m025` pixels only when `m024` OCR garbles a code line), `it3100-mat-037` (use `m033`), `it3100-mat-040` (use `m036`), `it3100-mat-041` (use `m027`).")
    lines.append("- **DEDUPLICATE BY NORMALIZED STEM + CODE AST:** When ingesting `it3100-mat-035` (387 MS Forms items), match normalized question stems and Java code blocks against `m023`, `m024`, `m027`, `m029`, `m030`, `m034`, `m036`, `m042`, `m043` and attach all matching `materialId` + `page` citations to the single canonical question record.")
    lines.append("")
    return "\n".join(lines)


def render_publication_review_md(inv: dict[str, Any]) -> str:
    s = inv["summary"]
    mats = inv["materials"]
    lines: list[str] = []
    lines.append("# Publication Rights, Privacy & Staging Review — IT3100 (Phase O1)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generatedAt']}`")
    lines.append("- **Policy:** **Default-deny** (aligned with `docs/content/PUBLICATION-REVIEW.md` and `scripts/stage-static-materials.mjs`). Zero `IT3100` files are auto-approved (`APPROVED_PUBLIC = 0`, `APPROVED_OPEN_LICENSE = 0`). Raw source directory `Subjects/OOP IT3100/` stays **strictly read-only, outside Git, and unuploaded** until explicit Product Owner authorization and privacy remediation.")
    lines.append("- **Zero Raw PII Guarantee:** All emails, 8-digit student IDs (HUST & UIT), handwritten names, Studocu downloader IDs, and URL query tokens are strictly omitted from this report and from `MATERIAL-INVENTORY.json`.")
    lines.append("")

    lines.append("## 1. Summary Matrix")
    lines.append("")
    lines.append("| Publication Status | PII Status | Count | Total Size (MiB) | Required Action Before Public Deploy |")
    lines.append("| --- | --- | ---: | ---: | --- |")
    combos = Counter((m["publicationStatus"], m["piiStatus"]) for m in mats)
    combo_bytes: dict[tuple[str, str], int] = Counter()
    for m in mats:
        combo_bytes[(m["publicationStatus"], m["piiStatus"])] += m["sizeBytes"]
    action_map = {
        ("HOLD_PRIVACY", "REDACTION_REQUIRED"): "**BLOCKED:** Redact PII (Studocu footers / handwritten header / PDF metadata MSSV / UIT cover) + confirm rights (or supersede with clean canonical / keep `LOCAL_ONLY`)",
        ("PENDING_OWNER_REVIEW", "NEEDS_MANUAL_REVIEW"): "Strip PDF author metadata / internal MOOC URLs / audit screenshot pixels + confirm rights",
        ("PENDING_OWNER_REVIEW", "CLEAN"): "Confirm owner distribution rights (+ compress 2 slides `>25 MiB` + convert JPG→PDF if hosted)",
        ("LOCAL_ONLY", "NEEDS_MANUAL_REVIEW"): "**DO NOT DEPLOY:** Oversized `53.69 MiB` (>25 MiB limit) + near-duplicate of `it3100-mat-024`",
        ("DUPLICATE_ALIAS", "REDACTION_REQUIRED"): "**DO NOT DEPLOY:** Exact SHA-256 duplicate alias of `it3100-mat-029`",
    }
    for key in [
        ("HOLD_PRIVACY", "REDACTION_REQUIRED"),
        ("PENDING_OWNER_REVIEW", "NEEDS_MANUAL_REVIEW"),
        ("PENDING_OWNER_REVIEW", "CLEAN"),
        ("LOCAL_ONLY", "NEEDS_MANUAL_REVIEW"),
        ("DUPLICATE_ALIAS", "REDACTION_REQUIRED"),
    ]:
        c = combos.get(key, 0)
        mb = combo_bytes.get(key, 0) / (1024 * 1024)
        lines.append(f"| `{key[0]}` | `{key[1]}` | **{c}** | {mb:.2f} | {action_map[key]} |")
    lines.append(f"| **TOTAL** | | **{s['totalFiles']}** | **{s['totalMiB']:.2f}** | **0 auto-approved; 0 whole-document open licenses found** |")
    lines.append("")

    lines.append("## 2. Cloudflare Workers Static Assets Constraints (25 MiB Limit & Format)")
    lines.append("")
    lines.append("Existing `scripts/stage-static-materials.mjs` enforces `<= 25 MiB` (`26,214,400` bytes) and `%PDF-` magic header per publicly hosted file:")
    lines.append("")
    lines.append("- **3 PDFs EXCEED 25 MiB (CRITICAL staging blocker unless remediated):**")
    lines.append("  1. `it3100-mat-002` (`Bai 02 - Co ban ve Java va UML.pdf`, **46.92 MiB**, 98p) — official Chapter 2 slide deck. **Action:** Generate an image-downsampled PDF derivative under `.sanitized-materials/` (`<= 20 MiB`) if approved for public hosting.")
    lines.append("  2. `it3100-mat-011` (`Bai 11 - JavaFX.pdf`, **44.65 MiB**, 101p) — official Chapter 11 slide deck. **Action:** Generate an image-downsampled PDF derivative under `.sanitized-materials/` (`<= 20 MiB`) if approved for public hosting.")
    lines.append("  3. `it3100-mat-038` (`oop.pdf`, **53.69 MiB**, 117p) — bloated Print-to-PDF duplicate of `it3100-mat-024` (`14.28 MiB`). **Action:** Permanently `LOCAL_ONLY` — never stage or upload.")
    lines.append("- **7 Non-PDF Image Files (`.jpg`):** `it3100-mat-017`, `018`, `019` (`HOLD_PRIVACY`), `020`, `021`, `032`, `047`. Require lossless JPG→PDF wrapper derivative under `.sanitized-materials/` (and raster redaction for `m019`) if approved for Original Exam Viewer.")
    lines.append("- **Estimated Clean Staging Footprint (if HUST canonicals are later approved):** ~31–34 unique HUST PDFs (excluding 8 redundant copies + 8 external university files), estimated `~190–215 MiB` after compressing `m002` & `m011` below `20 MiB` each — well within Cloudflare Free Tier 20,000-file cap (`+~34` files = `< 0.2%` of quota).")
    lines.append("")

    lines.append("## 3. `HOLD_PRIVACY` Queue — Redaction Required (17 Unique Files + 1 Duplicate Alias)")
    lines.append("")
    lines.append("| ID | Institution | Path | Size | PII Flag Types (Redacted) | Recommended Disposition |")
    lines.append("| --- | --- | --- | ---: | --- | --- |")
    for m in mats:
        if m["publicationStatus"] == "HOLD_PRIVACY" or m["piiStatus"] == "REDACTION_REQUIRED":
            flags = ", ".join(f"`{f}`" for f in m["piiFlagTypes"])
            lines.append(f"| `{m['materialId']}` | `{m['sourceInstitution']}` | `{m['relativePath']}` | {m['sizeMiB']:.2f} MiB | {flags} | {m['remediationAction']} |")
    lines.append("")

    lines.append("## 4. `PENDING_OWNER_REVIEW` — Manual Privacy/Metadata Check (10 Files) & Clean (27 Files)")
    lines.append("")
    lines.append("### 4.1 `NEEDS_MANUAL_REVIEW` (10 files + 1 `LOCAL_ONLY` `m038`)")
    lines.append("")
    lines.append("| ID | Institution | Path | Flags | Required Action |")
    lines.append("| --- | --- | --- | --- | --- |")
    for m in mats:
        if m["piiStatus"] == "NEEDS_MANUAL_REVIEW":
            flags = ", ".join(f"`{f}`" for f in m["piiFlagTypes"]) or "`manual_check`"
            lines.append(f"| `{m['materialId']}` | `{m['sourceInstitution']}` | `{m['relativePath']}` | {flags} | {m['remediationAction']} |")
    lines.append("")

    lines.append("### 4.2 Commercial Platform & External Copyright Risk Summary")
    lines.append("- **Studocu downloads (`13` files):** `m013`, `014`, `015`, `039`, `040`, `041`, `050`, `051`, `052`, `053`, `054`, `055`, `056` — all carry Studocu cover pages, `lOMoARcPSD|...` watermark IDs, and personal downloader emails on every page. **Strong recommendation:** For the 4 HUST near-duplicates (`m013`, `m039`, `m040`, `m041`), keep `LOCAL_ONLY` and use the clean non-Studocu canonicals (`m023`, `m036`, `m027`) instead; for the 7 external Studocu files (`m050`–`m056`), keep `LOCAL_ONLY` due to third-party university copyright + Studocu ToS.")
    lines.append("- **Scribd download (`1` file):** `it3100-mat-044` (`932205579-Bộ-100-Cau-Hỏi...pdf`, PTIT `INT1332`) — recommend `LOCAL_ONLY` (external university + Scribd origin).")
    lines.append("- **TailieuVNU.com watermark (`4` files):** `it3100-mat-053`..`056` (UET-VNU) — third-party watermarked scans; recommend `LOCAL_ONLY`.")
    lines.append("")

    lines.append("## 5. Full 56-File Owner Review Checklist")
    lines.append("")
    lines.append("| ID | Status | PII | Size | Institution | Original File | Planned Object Key | Owner Sign-off |")
    lines.append("| --- | --- | --- | ---: | --- | --- | --- | :---: |")
    for m in mats:
        lines.append(
            f"| `{m['materialId']}` | `{m['publicationStatus']}` | `{m['piiStatus']}` | {m['sizeMiB']:.2f} MiB | "
            f"`{m['sourceInstitution']}` | `{m['originalFilename']}` | `{m['plannedObjectKey']}` | [ ] |"
        )
    lines.append("")
    return "\n".join(lines)


def render_extraction_issues_md(inv: dict[str, Any], raw: dict[str, Any]) -> str:
    mats = inv["materials"]
    lines: list[str] = []
    lines.append("# Extraction Issues, OCR Quality & Ingestion Guardrails — IT3100 (Phase O1)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generatedAt']}`")
    lines.append("- **Extracted Cache Location (gitignored):**")
    lines.append("  - Text layer exports (49 PDFs, PII-redacted): `.extracted/it3100/text/it3100-mat-XXX.txt`")
    lines.append("  - Apple Vision OCR exports (20 files / 97 pages, `vi-VT` + `en-US` `.accurate`, PII-redacted): `.extracted/it3100/ocr/it3100-mat-XXX.json`")
    lines.append("  - Raw technical scan telemetry: `.extracted/it3100/raw_scan.json`")
    lines.append("")

    lines.append("## 1. Critical Extraction Issues Ranked by Impact")
    lines.append("")
    lines.append("### Issue 1 (HIGH): PowerPoint ToUnicode Ligature Corruption in All 12 Official Lecture Slides (`m001`–`m012`)")
    lines.append("- **Observation:** Direct PyMuPDF extraction on all 12 official HUST slide decks (`Slide/Bai 01`–`Bai 12`) reveals systematic PowerPoint Calibri/Arial ligature CMap errors where `ti`, `tt`, `fi`, `st` sequences decode into symbols such as `$`, `%`, `/`, `=`, `<`, `(`, `,`, `4`, `E`:")
    lines.append("  - Examples verified: `Mục tiêu` → `Mục $êu` (`m007`) / `Mục %êu` (`m008`, `m010`); `tĩnh` → `=nh` (`m008`); `upcasting` → `upcas/ng` (`m008`); `collection` → `collec<on` (`m009`); `tiện ích` → `Eện ích` (`m005`); `https` → `h4ps` (`m011`); `Phân tích` → `Phân ,ch` / `Phân (ch` (`m012`).")
    lines.append("- **Mitigation for Phase O2/O3:** Never copy raw slide text verbatim into lessons, flashcards, or cheat sheets without running a ligature normalization + Vietnamese spellcheck pass (and spot-checking Java code/UML diagrams visually against rendered slide pages).")
    lines.append("")

    lines.append("### Issue 2 (HIGH): Hidden Vector-Highlight Answer Encoding in `it3100-mat-030` (`OOP - cuối kì 20242.pdf`)")
    lines.append("- **Observation:** `it3100-mat-030` (8 pages, Obsidian PDF export, 25 final exam questions) contains **no** text-layer answer markers (`A/B/C/D` letters are omitted; options are plain text lines), yet PyMuPDF `page.get_drawings()` reveals **yellow highlight rectangles** (`fill RGB ≈ (1.0, 0.94, 0.4)`) overlaid behind selected options.")
    lines.append("- **Mitigation for Phase O3:** Extract candidate answer rects via `page.get_drawings()` bbox intersection with option text spans — AND independently verify every Java snippet via `javac`/`java` because highlight markings are student-authored (`COMMUNITY_OR_STUDENT`).")
    lines.append("")

    lines.append("### Issue 3 (HIGH): Oversized PDFs Exceeding 25 MiB Cloudflare Static Asset Cap (`m002`, `m011`, `m038`)")
    lines.append("- **Observation:** 3 PDFs exceed the hard `25 MiB` (`26,214,400` B) Cloudflare Workers Static Assets per-file limit:")
    lines.append("  - `it3100-mat-002` (`Bai 02 - Co ban ve Java va UML.pdf`, **46.92 MiB**) — high-res embedded slide bitmaps.")
    lines.append("  - `it3100-mat-011` (`Bai 11 - JavaFX.pdf`, **44.65 MiB**) — 16+ full-slide GUI/Scene Builder screenshots.")
    lines.append("  - `it3100-mat-038` (`oop.pdf`, **53.69 MiB**) — bloated Print-to-PDF duplicate of `it3100-mat-024` (`14.28 MiB`).")
    lines.append("- **Mitigation:** Keep `m038` permanently `LOCAL_ONLY`. For `m002` and `m011`, create image-compressed PDF derivatives (`<= 20 MiB`) in `.sanitized-materials/` if approved for public Original Material Viewer staging.")
    lines.append("")

    lines.append("### Issue 4 (HIGH): C++ Language Mismatch in `it3100-mat-052` (`ÔnCkiDHQG_HCM.pdf`)")
    lines.append("- **Observation:** `it3100-mat-052` (123 pages, UIT VNU-HCM) uses **C++** (`578` C++ syntax hits: `#include`, `std::`, `cout`, `virtual`, `delete`, pointers vs `1` Java hit).")
    lines.append("- **Mitigation:** Strictly exclude C++-specific syntax/memory/destructor questions from `IT3100` (Java).")
    lines.append("")

    lines.append("### Issue 5 (MEDIUM): Unrevealed Answers in 387-Question MS Forms Bank (`it3100-mat-035`) & No-Key MOOC Exams (`m022`, `m023`, `m024`, `m034`)")
    lines.append("- **Observation:** `it3100-mat-035` (`OOP - ôn tập.pdf`, 170 pages) concatenates `P1` (`198` questions) + `P2` (`189` questions) = **387 questions**, submitted blank (`Điểm: 0/198` and `0/189`) with **no** green answer checkmarks (`hasAnswers: NONE`). Similarly, `m022` (20211), `m023` (20221), `m024` (20222), and `m034` (20222 mock) are timed exam captures with results hidden.")
    lines.append("- **Mitigation:** In Phase O3, use `javac`/`java` execution verification for all Java code-output/compilation questions and official HUST slide citations (`m001`–`m012`) for theory questions; mark any ambiguous/missing-code item as `PROVISIONAL` or `UNVERIFIED` (never fabricate `VERIFIED`).")
    lines.append("")

    lines.append("### Issue 6 (MEDIUM): Low-Resolution / Blurry Scans & Camera-Photo OCR Noise")
    lines.append("| Material ID | Filename | Issue | Vision OCR Conf | Required Action in Phase O3 |")
    lines.append("| --- | --- | --- | ---: | --- |")
    lines.append("| `it3100-mat-017` | `OOP - cuối kì 20161.jpg` | Low-res (80 KB) paper photo; Java code badly garbled by OCR | 0.889 | Visual inspection before transcribing |")
    lines.append("| `it3100-mat-021` | `OOP - cuối kì 20201.jpg` | Very small (55 KB) low-contrast photo; Java identifiers noisy | 0.921 | Visual verification of Bài 1 code & Bài 2 spec |")
    lines.append("| `it3100-mat-024` | `OOP - cuối kì 20222-đã nén.pdf` | Camera photos of laptop screens; embedded OCR misses operators (`==`, `;`, `{}`) + 4 image-only pages | embedded | Cross-check code snippets against `m024`/`m025` rendered images + `m035` clean text |")
    lines.append("| `it3100-mat-032` | `OOP - giữa kì 20161.jpg` | Slightly skewed/blurry midterm code-trace photo | 0.908 | Visual verification if included as supplementary |")
    lines.append("| `it3100-mat-034` | `OOP - thi thử kì 20222.pdf` | Dense MOOC browser UI + tiny monospace code font across 18 pages | **0.736** | Re-render code regions at 300 DPI or cross-match against clean text in `m035` |")
    lines.append("| `it3100-mat-048` | `OOP - giữa kì 20261.pdf` | Page 1 clean written exam, Page 2 blurry MCQ photo (heavy Vietnamese garbling) | 0.814 | Usable for p.1 written; visual verification needed for p.2 MCQs |")
    lines.append("| `it3100-mat-050` | `TNo_ĐềCuongBKHCM.pdf` | 59 image-only pages (5 sampled in O1, 54 un-OCR'd); External HCMUT | 0.906 (5p) | Only OCR remaining 54p if external supplementary pool is explicitly requested |")
    lines.append("")

    lines.append("### Issue 7 (LOW–MEDIUM): PDF Structural Warnings, Grid Typos, Misplaced Folder, & macOS NFD Paths")
    lines.append("- **MuPDF structural warnings (3 files — all still open and extract cleanly):**")
    lines.append("  - `it3100-mat-055` (`ĐềThiUET3.pdf`): 61 `format error: cannot find object in xref` warnings (PDFKit + Vision OCR succeeded cleanly, conf `0.987`).")
    lines.append("  - `it3100-mat-030` (`OOP - cuối kì 20242.pdf`): 5 `premature end of data in flate filter` warnings (full text + vector highlights extracted cleanly).")
    lines.append("  - `it3100-mat-037` (`OOP-thầy-Thành.pdf`): 2 `premature end of data in flate filter` warnings (superseded by clean `it3100-mat-033`).")
    lines.append("- **Answer-key grid formatting quirks (`it3100-mat-042` & `it3100-mat-043`):** Page 1 of `m042` (`Đề 2 13_01 kem dap an.pdf`) contains minor cell typos/multi-select separators (`__`, `I`, `A | D`, `D F F`, `_`) and prints header `ĐỀ THI GIỮA KỲ` despite the `13/01`–`14/01` final-exam dates. Phase O3 MUST independently verify all 80 questions via `javac` + slides rather than blindly trusting the table.")
    lines.append("- **Folder misplacement (`4` files):** `it3100-mat-045`, `046`, `047`, `048` live inside `exams/OtherSchool/` on disk, even though content proves they are **HUST** exams. Keep original disk paths untouched (READ-ONLY) and use verified `sourceInstitution: \"HUST\"` from `MATERIAL-INVENTORY.json`.")
    lines.append("- **macOS NFD Unicode paths (`25 / 56` files):** Filenames with Vietnamese diacritics (`cuối kì`, `giữa kì`, `đề mẫu`, `ôn tập`, `ĐềThiUET...`) are stored in NFD on APFS. All scripts MUST resolve paths via NFC/NFD-agnostic lookup and emit NFC strings into JSON packs.")
    lines.append("")

    lines.append("## 2. Complete Scan / OCR Status Table (All 20 Image & Scanned Files Processed in Phase O1)")
    lines.append("")
    lines.append("| Material ID | Filename | Type | Total Pages | OCR Pages (O1) | OCR Chars | Avg Conf | Remaining Un-OCR'd Pages |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for m in mats:
        if m["ocrPagesProcessed"]:
            rem = max(0, (m["pageCount"] or 0) - len(m["ocrPagesProcessed"]) - (1 if "STUDOCU_COVER" in m["imageScanStatus"] else 0))
            lines.append(
                f"| `{m['materialId']}` | `{m['originalFilename']}` | `{m['extension'].upper()}` | "
                f"{m['pageCount']} | {len(m['ocrPagesProcessed'])} | {m['ocrChars']:,} | "
                f"{m['ocrAvgConfidence']:.3f} | {rem} |"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    inv = json.loads(INV_PATH.read_text("utf-8"))
    raw = json.loads(RAW_SCAN_PATH.read_text("utf-8"))

    write_checked(OUT_DIR / "MATERIAL-INVENTORY.md", render_material_inventory_md(inv))
    write_checked(OUT_DIR / "SOURCE-COVERAGE-REPORT.md", render_source_coverage_md(inv))
    write_checked(OUT_DIR / "DUPLICATION-REPORT.md", render_duplication_md(inv))
    write_checked(OUT_DIR / "PUBLICATION-REVIEW.md", render_publication_review_md(inv))
    write_checked(OUT_DIR / "EXTRACTION-ISSUES.md", render_extraction_issues_md(inv, raw))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
