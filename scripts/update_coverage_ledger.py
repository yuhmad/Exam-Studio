#!/opt/anaconda3/bin/python3
"""
Cross-reference `docs/audit/SOURCE-INVENTORY.json` against built subject packs
(`public/packs/{it3190,it3180,it3120}/*.json`) to produce an honest, evidence-backed
`docs/audit/SOURCE-COVERAGE-LEDGER.json` and `docs/audit/COVERAGE-LEDGER-SUMMARY.md`.

STRICTLY READ-ONLY on source folders and `public/packs/*`.
Use `--dry-run` to inspect coverage without modifying `docs/audit/*`.

Usage:
  /opt/anaconda3/bin/python3 scripts/update_coverage_ledger.py --allow-partial --dry-run
  /opt/anaconda3/bin/python3 scripts/update_coverage_ledger.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parent.parent
INV_PATH = WORKSPACE / "docs" / "audit" / "SOURCE-INVENTORY.json"
LEDGER_PATH = WORKSPACE / "docs" / "audit" / "SOURCE-COVERAGE-LEDGER.json"
SUMMARY_MD_PATH = WORKSPACE / "docs" / "audit" / "COVERAGE-LEDGER-SUMMARY.md"
OCR_SUMMARY_PATH = WORKSPACE / ".work" / "ocr" / "summary.json"
PARSE_SUMMARY_PATH = WORKSPACE / ".work" / "parsed" / "parse-summary.json"
PACKS_DIR = WORKSPACE / "public" / "packs"

SUBJECT_IDS = ("it3190", "it3180", "it3120")
PACK_SHARDS = ("questions", "lessons", "exams", "cheatsheets", "flashcards", "materials", "contexts")

# Near-duplicate / merged-superset files intentionally superseded by canonical files
SUPERSEDED_NEAR_DUPLICATES: dict[str, tuple[str, str]] = {
    "it3180-mat-073": ("it3180-mat-064", "iLovePDF-recompressed 275p copy of canonical it3180-mat-064"),
    "it3180-mat-065": ("it3180-mat-082", "Merged 7p superset of standalone it3180-mat-082 (20191) + it3180-mat-083 (20201)"),
    "it3180-mat-081": ("it3180-mat-082", "Merged 7p superset ('FUll de thi.pdf') of it3180-mat-082 + it3180-mat-083"),
    "it3120-mat-015": ("it3120-mat-022", "Standalone Đề Lẻ (276 KiB) identical to p1–4 of merged canonical it3120-mat-022"),
    "it3120-mat-016": ("it3120-mat-022", "Standalone Đề Lẻ (254 KiB) identical to p1–4 of merged canonical it3120-mat-022"),
    "it3120-mat-017": ("it3120-mat-022", "Standalone Đề Chẵn identical to p5–8 of merged canonical it3120-mat-022"),
    "it3120-mat-019": ("it3120-mat-038", "p1–2 identical to clean it3120-mat-038; p3–14 are HOLD_PRIVACY handwritten student photos"),
}

# Pure essay / written rubric materials (Exam Studio v1.0 excludes standalone essay mode; used as reference only)
ESSAY_OR_RUBRIC_IDS: set[str] = {
    "it3180-mat-070",  # final essay 20231 (2p scan)
    "it3180-mat-077",  # LuaTeX case-study essay bank 2024II
    "it3180-mat-078",  # official essay grading rubric 20242 (Kíp 5)
    "it3180-mat-079",  # official essay grading rubric 20251 (Kíp 3)
    "it3120-mat-018",  # essay/UML final 20181
    "it3120-mat-021",  # essay/UML final 20212
    "it3120-mat-028",  # official essay/UML + barem 20252
    "it3120-mat-030",  # sequence diagram mock 20202
    "it3120-mat-038",  # 3NF/RDBMS + DAM essay final 20202
}

VALID_STATUSES = (
    "EXTRACTED",
    "PARTIALLY_EXTRACTED",
    "ESSAY_OR_RUBRIC_REFERENCE",
    "NEAR_DUPLICATE_SKIPPED",
    "DUPLICATE_ALIAS",
    "ADMIN_OR_SYLLABUS",
    "UNREADABLE_SCANNED",
    "NOT_YET_EXTRACTED",
)


def load_json_optional(path: Path) -> Any | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def collect_source_refs(obj: Any, bucket_ids: set[str], bucket_pages: dict[str, set[int]]) -> None:
    if isinstance(obj, dict):
        mid = obj.get("materialId")
        if isinstance(mid, str) and "-mat-" in mid:
            bucket_ids.add(mid)
            pg = obj.get("pdfPage")
            if isinstance(pg, int) and pg >= 1:
                bucket_pages[mid].add(pg)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                collect_source_refs(v, bucket_ids, bucket_pages)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                collect_source_refs(item, bucket_ids, bucket_pages)


def load_expected_mcq_counts() -> dict[str, int]:
    """Read optional baseline expected counts from `.work/parsed/parse-summary.json`."""
    ps = load_json_optional(PARSE_SUMMARY_PATH)
    if not ps:
        return {}
    out: dict[str, int] = {}
    outputs = ps.get("outputs", {})
    if "it3180-mat-076.json" in outputs:
        out["it3180-mat-076"] = int(outputs["it3180-mat-076.json"].get("parsed", 0))
    if "it3180-mat-080.json" in outputs:
        out["it3180-mat-080"] = int(outputs["it3180-mat-080.json"].get("parsed", 0))
    if "it3180-mat-071.json" in outputs:
        out["it3180-mat-071"] = int(outputs["it3180-mat-071.json"].get("sectionA_parsed", 0))
    for key in ("it3180-lms-quizzes.json", "it3120-exams-structured.json", "it3190-exams-structured.json"):
        cbs = outputs.get(key, {}).get("countsBySource", {})
        for mid, info in cbs.items():
            cnt = int(info.get("parsed", 0))
            if cnt > 0:
                out[mid] = cnt
    return out


def compute_ledger(allow_partial: bool) -> tuple[dict[str, Any], list[str]]:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    prev_ledger = load_json_optional(LEDGER_PATH) or {}
    prev_rows = {r["materialId"]: r for r in prev_ledger.get("rows", [])}
    ocr_summary = load_json_optional(OCR_SUMMARY_PATH) or {}
    ocr_by_id = {d["materialId"]: d for d in ocr_summary.get("documents", [])}
    expected_mcq = load_expected_mcq_counts()

    missing_shards: list[str] = []
    subject_has_authored_content: dict[str, bool] = {}

    # Aggregate linkages per materialId across all pack shards
    q_ids: dict[str, set[str]] = defaultdict(set)
    q_verif: dict[str, Counter[str]] = defaultdict(Counter)
    lesson_ids: dict[str, set[str]] = defaultdict(set)
    exam_ids: dict[str, set[str]] = defaultdict(set)
    exam_completeness: dict[str, list[str]] = defaultdict(list)
    exam_q_counts: dict[str, int] = defaultdict(int)
    cs_entries: dict[str, int] = defaultdict(int)
    fc_ids: dict[str, set[str]] = defaultdict(set)
    ctx_ids: dict[str, set[str]] = defaultdict(set)
    ref_pages: dict[str, set[int]] = defaultdict(set)
    shard_presence: dict[str, dict[str, bool]] = {}

    for sid in SUBJECT_IDS:
        sdir = PACKS_DIR / sid
        presence: dict[str, bool] = {}
        loaded: dict[str, list[Any]] = {}
        for shard in PACK_SHARDS:
            sp = sdir / f"{shard}.json"
            data = load_json_optional(sp)
            presence[shard] = data is not None
            if data is None:
                missing_shards.append(f"public/packs/{sid}/{shard}.json")
                loaded[shard] = []
            else:
                loaded[shard] = data if isinstance(data, list) else []
        shard_presence[sid] = presence
        subject_has_authored_content[sid] = (len(loaded["questions"]) + len(loaded["lessons"])) > 0

        for q in loaded["questions"]:
            qid = q.get("id", "")
            vs = q.get("verificationStatus", "UNVERIFIED")
            mids: set[str] = set()
            collect_source_refs(q.get("sourceRefs"), mids, ref_pages)
            collect_source_refs(q.get("figureRefs"), mids, ref_pages)
            collect_source_refs(q.get("answerProvenance"), mids, ref_pages)
            for mid in mids:
                if qid and qid not in q_ids[mid]:
                    q_ids[mid].add(qid)
                    q_verif[mid][vs] += 1

        for les in loaded["lessons"]:
            lid = les.get("id", "")
            mids = set()
            collect_source_refs(les.get("sourceRefs"), mids, ref_pages)
            collect_source_refs(les.get("diagrams"), mids, ref_pages)
            for mid in mids:
                if lid:
                    lesson_ids[mid].add(lid)

        for ex in loaded["exams"]:
            eid = ex.get("id", "")
            smid = ex.get("sourceMaterialId")
            if isinstance(smid, str) and eid:
                exam_ids[smid].add(eid)
                exam_completeness[smid].append(str(ex.get("completeness", "PARTIAL")))
                exam_q_counts[smid] += int(ex.get("actualQuestionCount", len(ex.get("questionOrder", []))))
                p_start = ex.get("pdfPageStart")
                p_end = ex.get("pdfPageEnd")
                if isinstance(p_start, int) and p_start >= 1:
                    ref_pages[smid].add(p_start)
                if isinstance(p_end, int) and p_end >= 1:
                    ref_pages[smid].add(p_end)

        for cs in loaded["cheatsheets"]:
            for grp in cs.get("groups", []):
                for ent in grp.get("entries", []):
                    mids = set()
                    collect_source_refs(ent.get("sourceRef"), mids, ref_pages)
                    collect_source_refs(ent.get("figureRef"), mids, ref_pages)
                    for mid in mids:
                        cs_entries[mid] += 1

        for fc in loaded["flashcards"]:
            fid = fc.get("id", "")
            mids = set()
            collect_source_refs(fc.get("sourceRef"), mids, ref_pages)
            collect_source_refs(fc.get("figureRef"), mids, ref_pages)
            for mid in mids:
                if fid:
                    fc_ids[mid].add(fid)

        for ctx in loaded["contexts"]:
            cid = ctx.get("id", "")
            mids = set()
            collect_source_refs(ctx.get("sourceRef"), mids, ref_pages)
            collect_source_refs(ctx.get("figureRefs"), mids, ref_pages)
            for mid in mids:
                if cid:
                    ctx_ids[mid].add(cid)

    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    updated_rows: list[dict[str, Any]] = []

    for f in inv["files"]:
        mid = f["materialId"]
        sid = f["subjectId"]
        prev = prev_rows.get(mid, {})
        cls = f["contentClassification"]
        tls = f["textLayerStatus"]
        dup_of = f["duplicateOf"]
        is_corrupt = bool(f.get("isCorrupt", False))
        authored_exists = subject_has_authored_content[sid]

        nq = len(q_ids[mid])
        nv = q_verif[mid].get("VERIFIED", 0)
        np_ = q_verif[mid].get("PROVISIONAL", 0)
        nc = q_verif[mid].get("CONFLICTING", 0)
        nu = q_verif[mid].get("UNVERIFIED", 0)
        nl = len(lesson_ids[mid])
        ne = len(exam_ids[mid])
        ncs = cs_entries[mid]
        nfc = len(fc_ids[mid])
        nctx = len(ctx_ids[mid])
        total_refs = nq + nl + ne + ncs + nfc + nctx
        covered_pages = sorted(ref_pages[mid])

        ocr_info = ocr_by_id.get(mid)
        ocr_done = int(ocr_info["ocrPageCount"]) if ocr_info else 0
        exp_q = expected_mcq.get(mid)

        canonical_ref = dup_of
        status_note = ""

        if dup_of is not None:
            status = "DUPLICATE_ALIAS"
            status_note = f"Exact SHA-256 duplicate alias of {dup_of}."
        elif is_corrupt or tls == "EMPTY_OR_UNREADABLE":
            status = "UNREADABLE_SCANNED"
            status_note = "File is corrupt or has no readable pages."
        elif cls == "SYLLABUS_OR_ADMIN":
            status = "ADMIN_OR_SYLLABUS"
            status_note = (
                f"Course overview / administrative template (linked in {total_refs} pack ref(s))."
                if total_refs > 0
                else "Course overview / administrative template; excluded from exam question extraction."
            )
        elif mid in SUPERSEDED_NEAR_DUPLICATES and nq == 0 and ne == 0:
            canon_id, why = SUPERSEDED_NEAR_DUPLICATES[mid]
            canonical_ref = canon_id
            canon_has_refs = (len(q_ids[canon_id]) + len(exam_ids[canon_id])) > 0
            status = "NEAR_DUPLICATE_SKIPPED"
            status_note = f"{why}. Canonical {canon_id} status: {'has extracted refs' if canon_has_refs else 'still pending extraction'}."
        elif mid in ESSAY_OR_RUBRIC_IDS and authored_exists:
            status = "ESSAY_OR_RUBRIC_REFERENCE"
            status_note = (
                f"Written essay/UML exam or grading rubric (no standalone essay mode in v1.0); referenced by {total_refs} pack item(s)."
            )
        elif mid in ESSAY_OR_RUBRIC_IDS and not authored_exists:
            status = "NOT_YET_EXTRACTED"
            status_note = "Essay/rubric file; awaiting subject pack authoring before marking ESSAY_OR_RUBRIC_REFERENCE."
        elif cls in ("SLIDE", "EXERCISE_OR_LAB"):
            if nl >= 1 or (total_refs >= 3):
                status = "EXTRACTED"
                status_note = f"Indexed across {nl} lesson(s), {ncs} cheat-sheet entry(s), {nfc} flashcard(s), {nq} question citation(s)."
            elif total_refs > 0:
                status = "PARTIALLY_EXTRACTED"
                status_note = f"Lightly cited ({total_refs} ref(s), 0 direct lesson links); expand lesson/theory references."
            else:
                status = "NOT_YET_EXTRACTED"
                status_note = "No citations in public/packs yet."
        else:
            # Exam / Sample / Midterm / Quiz / Quiz Answer Key
            if total_refs == 0:
                status = "NOT_YET_EXTRACTED"
                if ocr_done > 0:
                    status_note = f"Intermediate Vision OCR completed ({ocr_done}p in .work/ocr/{mid}.json), but 0 items published in public/packs yet."
                else:
                    status_note = "Not yet extracted into public/packs."
            else:
                has_complete_exam = any(c == "COMPLETE" for c in exam_completeness[mid])
                ratio_ok = (exp_q is not None and exp_q > 0 and (nq / exp_q) >= 0.80)
                if has_complete_exam or ratio_ok or (exp_q is None and nq >= 12 and not any(c in ("PARTIAL", "EXCERPT") for c in exam_completeness[mid])):
                    status = "EXTRACTED"
                    status_note = f"{nq} question(s) ({nv} VERIFIED, {np_} PROVISIONAL, {nc} CONFLICTING, {nu} UNVERIFIED), {ne} exam def(s)."
                else:
                    status = "PARTIALLY_EXTRACTED"
                    exp_part = f" vs ~{exp_q} parsed candidates" if exp_q else ""
                    comp_part = f", exam completeness={sorted(set(exam_completeness[mid]))}" if exam_completeness[mid] else ""
                    status_note = f"{nq} question(s) linked{exp_part}{comp_part}; verify remaining items."

        assert status in VALID_STATUSES, f"Invalid status: {status}"

        row = {
            "materialId": mid,
            "subjectId": sid,
            "relativePath": f["relativePath"],
            "sha256": f["sha256"],
            "sizeBytes": f["sizeBytes"],
            "extension": f["extension"],
            "pageCount": f["pageCount"],
            "textLayerStatus": tls,
            "contentClassification": cls,
            "relatedCourseCode": f.get("relatedCourseCode"),
            "semester": f.get("semester"),
            "hasAnswers": f.get("hasAnswers"),
            "extractionStatus": status,
            "statusNote": status_note,
            "canonicalMaterialId": canonical_ref,
            "nearDuplicatePreferredId": prev.get("nearDuplicatePreferredId") or (SUPERSEDED_NEAR_DUPLICATES[mid][0] if mid in SUPERSEDED_NEAR_DUPLICATES else None),
            "priority": prev.get("priority", "P2_SLIDE" if cls in ("SLIDE", "EXERCISE_OR_LAB") else "P0_EXAM"),
            "ocrPagesEstimated": prev.get("ocrPagesEstimated", 0),
            "ocrPagesCompletedInWorkDir": ocr_done,
            "piiStatus": f["piiScan"]["status"],
            "plannedAction": prev.get("plannedAction", ""),
            "expectedCandidateQuestions": exp_q,
            "extractedQuestionCount": nq,
            "verifiedQuestionCount": nv,
            "provisionalQuestionCount": np_,
            "conflictingQuestionCount": nc,
            "unverifiedQuestionCount": nu,
            "linkedLessonCount": nl,
            "linkedExamCount": ne,
            "linkedCheatSheetEntryCount": ncs,
            "linkedFlashcardCount": nfc,
            "linkedContextCount": nctx,
            "coveredPdfPageCount": len(covered_pages),
            "coveredPdfPagesSample": covered_pages[:20],
            "lastUpdated": generated_at,
        }
        updated_rows.append(row)

    def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
        counts = Counter(r["extractionStatus"] for r in rows)
        actionable = [
            r for r in rows
            if r["extractionStatus"] not in ("DUPLICATE_ALIAS", "NEAR_DUPLICATE_SKIPPED", "ADMIN_OR_SYLLABUS")
        ]
        fully_accounted = [
            r for r in actionable
            if r["extractionStatus"] in ("EXTRACTED", "ESSAY_OR_RUBRIC_REFERENCE")
        ]
        touched = [
            r for r in actionable
            if r["extractionStatus"] in ("EXTRACTED", "PARTIALLY_EXTRACTED", "ESSAY_OR_RUBRIC_REFERENCE")
        ]
        n_act = len(actionable)
        unprocessed = counts.get("NOT_YET_EXTRACTED", 0) + counts.get("PARTIALLY_EXTRACTED", 0) + counts.get("UNREADABLE_SCANNED", 0)
        # Never round up to 100.0% while any file remains unprocessed!
        raw_full_pct = (len(fully_accounted) * 100.0 / n_act) if n_act else 0.0
        if unprocessed > 0 and raw_full_pct >= 99.95:
            raw_full_pct = 99.9
        raw_touch_pct = (len(touched) * 100.0 / n_act) if n_act else 0.0
        if counts.get("NOT_YET_EXTRACTED", 0) > 0 and raw_touch_pct >= 99.95:
            raw_touch_pct = 99.9
        return {
            "totalFiles": len(rows),
            "actionableUniqueFiles": n_act,
            "statusCounts": {k: counts.get(k, 0) for k in VALID_STATUSES},
            "unprocessedOrPartialCount": unprocessed,
            "fullCoveragePercent": round(raw_full_pct, 1),
            "touchedCoveragePercent": round(raw_touch_pct, 1),
            "isComplete": unprocessed == 0 and len(missing_shards) == 0,
            "totalQuestionLinks": sum(r["extractedQuestionCount"] for r in rows),
            "totalLessonLinks": sum(r["linkedLessonCount"] for r in rows),
            "totalExamLinks": sum(r["linkedExamCount"] for r in rows),
            "totalCheatSheetLinks": sum(r["linkedCheatSheetEntryCount"] for r in rows),
            "totalFlashcardLinks": sum(r["linkedFlashcardCount"] for r in rows),
            "totalOcrPagesDoneInWorkDir": sum(r["ocrPagesCompletedInWorkDir"] for r in rows),
        }

    overall = summarize(updated_rows)
    by_subj = {sid: summarize([r for r in updated_rows if r["subjectId"] == sid]) for sid in SUBJECT_IDS}

    payload = {
        "schemaVersion": "1.1.0",
        "generatedAt": generated_at,
        "allowPartialMode": allow_partial,
        "missingPackShards": missing_shards,
        "shardPresence": shard_presence,
        "summary": {
            "totalRows": len(updated_rows),
            "overall": overall,
            "bySubject": by_subj,
            "honestyNotice": (
                "COMPLETE: every actionable source file accounted for across all 3 subjects."
                if overall["isComplete"]
                else f"INCOMPLETE: {overall['statusCounts']['NOT_YET_EXTRACTED']} NOT_YET_EXTRACTED, "
                     f"{overall['statusCounts']['PARTIALLY_EXTRACTED']} PARTIALLY_EXTRACTED, "
                     f"{len(missing_shards)} missing pack shard(s). Do NOT claim 100% coverage."
            ),
        },
        "rows": updated_rows,
    }
    return payload, missing_shards


def render_summary_md(ledger: dict[str, Any]) -> str:
    ov = ledger["summary"]["overall"]
    lines = [
        "# Source Coverage Ledger Summary — Exam Studio v1.0",
        "",
        f"- **Generated (UTC):** `{ledger['generatedAt']}`",
        f"- **Status:** {ledger['summary']['honestyNotice']}",
        f"- **Missing Pack Shards:** `{len(ledger['missingPackShards'])}`",
        "- **Machine-readable ledger:** [`SOURCE-COVERAGE-LEDGER.json`](./SOURCE-COVERAGE-LEDGER.json)",
        "",
        "## 1. Coverage by Subject (141 total source files)",
        "",
        "| Subject | Total | Actionable | `EXTRACTED` | `PARTIAL` | `ESSAY/RUBRIC` | `NEAR_DUP_SKIP` | `DUP_ALIAS` | `ADMIN` | `UNREADABLE` | `NOT_YET` | Full % | Touched % |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for sid in SUBJECT_IDS:
        st = ledger["summary"]["bySubject"][sid]
        c = st["statusCounts"]
        lines.append(
            f"| **{sid.upper()}** | {st['totalFiles']} | {st['actionableUniqueFiles']} | "
            f"{c['EXTRACTED']} | {c['PARTIALLY_EXTRACTED']} | {c['ESSAY_OR_RUBRIC_REFERENCE']} | "
            f"{c['NEAR_DUPLICATE_SKIPPED']} | {c['DUPLICATE_ALIAS']} | {c['ADMIN_OR_SYLLABUS']} | "
            f"{c['UNREADABLE_SCANNED']} | {c['NOT_YET_EXTRACTED']} | **{st['fullCoveragePercent']}%** | {st['touchedCoveragePercent']}% |"
        )
    c = ov["statusCounts"]
    lines.append(
        f"| **TOTAL** | **{ov['totalFiles']}** | **{ov['actionableUniqueFiles']}** | "
        f"**{c['EXTRACTED']}** | **{c['PARTIALLY_EXTRACTED']}** | **{c['ESSAY_OR_RUBRIC_REFERENCE']}** | "
        f"**{c['NEAR_DUPLICATE_SKIPPED']}** | **{c['DUPLICATE_ALIAS']}** | **{c['ADMIN_OR_SYLLABUS']}** | "
        f"**{c['UNREADABLE_SCANNED']}** | **{c['NOT_YET_EXTRACTED']}** | **{ov['fullCoveragePercent']}%** | **{ov['touchedCoveragePercent']}%** |"
    )

    unproc = [r for r in ledger["rows"] if r["extractionStatus"] in ("NOT_YET_EXTRACTED", "PARTIALLY_EXTRACTED", "UNREADABLE_SCANNED")]
    lines += ["", f"## 2. Remaining Unprocessed / Partial Files ({len(unproc)})", ""]
    if not unproc:
        lines.append("None — all actionable files are accounted for.")
    else:
        lines += [
            "| ID | Subject | Priority | Status | Class | Pages | Q Links | Lesson Links | Note |",
            "| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
        for r in unproc:
            lines.append(
                f"| `{r['materialId']}` | `{r['subjectId']}` | `{r['priority']}` | `{r['extractionStatus']}` | "
                f"`{r['contentClassification']}` | {r['pageCount'] if r['pageCount'] is not None else '—'} | "
                f"{r['extractedQuestionCount']} | {r['linkedLessonCount']} | {r['statusNote']} |"
            )

    lines += ["", "## 3. Per-File Linkage Table (All 141 Files)", ""]
    lines += [
        "| ID | Subject | Status | Class | Q (V/P/C/U) | Lessons | Exams | CS | FC | Covered Pages |",
        "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in ledger["rows"]:
        qv = f"{r['extractedQuestionCount']} ({r['verifiedQuestionCount']}/{r['provisionalQuestionCount']}/{r['conflictingQuestionCount']}/{r['unverifiedQuestionCount']})"
        lines.append(
            f"| `{r['materialId']}` | `{r['subjectId']}` | `{r['extractionStatus']}` | `{r['contentClassification']}` | "
            f"{qv} | {r['linkedLessonCount']} | {r['linkedExamCount']} | {r['linkedCheatSheetEntryCount']} | "
            f"{r['linkedFlashcardCount']} | {r['coveredPdfPageCount']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Cross-reference SOURCE-INVENTORY.json against public/packs/*.json.")
    ap.add_argument("--dry-run", action="store_true", help="Print report without writing ledger files.")
    ap.add_argument("--allow-partial", action="store_true", help="Exit 0 even if pack shards are missing or files remain unprocessed.")
    ap.add_argument("--json", action="store_true", help="Print machine-readable summary JSON to stdout.")
    ap.add_argument("--subject", choices=SUBJECT_IDS, default=None, help="Filter stdout display to one subject.")
    args = ap.parse_args()

    ledger, missing_shards = compute_ledger(allow_partial=args.allow_partial)

    if not args.dry_run:
        LEDGER_PATH.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        SUMMARY_MD_PATH.write_text(render_summary_md(ledger), encoding="utf-8")

    if args.json:
        out = ledger["summary"]["bySubject"][args.subject] if args.subject else ledger["summary"]
        print(json.dumps({"dryRun": args.dry_run, "missingPackShards": missing_shards, "summary": out}, ensure_ascii=False, indent=2))
    else:
        mode_tag = "DRY-RUN (no files written)" if args.dry_run else f"WRITTEN ({LEDGER_PATH.name} + {SUMMARY_MD_PATH.name})"
        print(f"=== Coverage Ledger [{mode_tag}] ===")
        print(ledger["summary"]["honestyNotice"])
        targets = (args.subject,) if args.subject else SUBJECT_IDS
        for sid in targets:
            st = ledger["summary"]["bySubject"][sid]
            sc = st["statusCounts"]
            print(
                f"  {sid}: total={st['totalFiles']} act={st['actionableUniqueFiles']} | "
                f"EXTRACTED={sc['EXTRACTED']} PARTIAL={sc['PARTIALLY_EXTRACTED']} ESSAY={sc['ESSAY_OR_RUBRIC_REFERENCE']} "
                f"NEAR_DUP={sc['NEAR_DUPLICATE_SKIPPED']} DUP={sc['DUPLICATE_ALIAS']} ADMIN={sc['ADMIN_OR_SYLLABUS']} "
                f"NOT_YET={sc['NOT_YET_EXTRACTED']} | full={st['fullCoveragePercent']}% touched={st['touchedCoveragePercent']}% "
                f"| ocrWorkPages={st['totalOcrPagesDoneInWorkDir']}"
            )
        ov = ledger["summary"]["overall"]
        print(
            f"  TOTAL: {ov['totalFiles']} files ({ov['actionableUniqueFiles']} actionable) | "
            f"full={ov['fullCoveragePercent']}% touched={ov['touchedCoveragePercent']}% | "
            f"missingShards={len(missing_shards)}"
        )

    if not args.allow_partial and (missing_shards or not ledger["summary"]["overall"]["isComplete"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
