#!/usr/bin/env python3
"""
Build authoritative per-subject `public/packs/{it3190,it3180,it3120}/materials.json`
conforming strictly to `MaterialRecordSchema[]` in `src/core/schemas/content.schema.ts`.

Inputs (read-only):
  - docs/audit/SOURCE-INVENTORY.json
  - docs/content/PUBLICATION-MANIFEST.json
  - .work/ocr/vector-keys.json (optional enrichment for verified vector answer-key discovery)

Outputs:
  - public/packs/it3190/materials.json
  - public/packs/it3180/materials.json
  - public/packs/it3120/materials.json

Never embeds raw PII (emails, mobile numbers, student IDs, names, tokens).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
INV_PATH = WORKSPACE_ROOT / "docs" / "audit" / "SOURCE-INVENTORY.json"
PUB_PATH = WORKSPACE_ROOT / "docs" / "content" / "PUBLICATION-MANIFEST.json"
VKEY_PATH = WORKSPACE_ROOT / ".work" / "ocr" / "vector-keys.json"

SUBJECT_IDS = ("it3190", "it3180", "it3120")

ALLOWED_PUB_STATUS = {
    "APPROVED_PUBLIC",
    "APPROVED_OPEN_LICENSE",
    "PENDING_OWNER_REVIEW",
    "HOLD_PRIVACY",
    "REDACTION_REQUIRED",
    "DUPLICATE_ALIAS",
    "LOCAL_ONLY",
}
ALLOWED_CLASS = {
    "ORIGINAL_FINAL_EXAM",
    "SAMPLE_EXAM",
    "LMS_QUIZ",
    "QUIZ_ANSWER_KEY",
    "ANSWER_KEY",
    "SLIDE",
    "TEXTBOOK_OR_CHAPTER",
    "SUMMARY_NOTES",
    "EXERCISE_OR_LAB",
    "MIDTERM_EXAM",
    "SYLLABUS_OR_ADMIN",
    "LOCAL_USER_PDF",
}
ALLOWED_TLS = {"FULL_TEXT", "PARTIAL_TEXT", "SCANNED_IMAGE_ONLY", "NON_PDF"}
ALLOWED_ANS = {"NONE", "OFFICIAL", "EMBEDDED_IN_QUIZ", "COMMUNITY_OR_STUDENT", "UNKNOWN"}
ALLOWED_PII = {"CLEAN", "NEEDS_MANUAL_REVIEW", "REDACTION_REQUIRED"}

STABLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")


def nfc_clean(s: str, max_len: int) -> str:
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def assert_clean_pii(text: str, label: str) -> None:
    if EMAIL_RE.search(text):
        raise ValueError(f"Raw email detected in {label}")
    for m in PHONE_RE.finditer(text):
        start, end = m.start(), m.end()
        if (start > 0 and text[start - 1].lower() in "0123456789abcdef") or (
            end < len(text) and text[end].lower() in "0123456789abcdef"
        ):
            continue
        digits = re.sub(r"\D", "", m.group(0))
        if digits.startswith("84"):
            digits = "0" + digits[2:]
        if len(digits) == 10:
            raise ValueError(f"Raw phone detected in {label}")
    for m in MSSV_RE.finditer(text):
        start, end = m.start(), m.end()
        if (start > 0 and text[start - 1].lower() in "0123456789abcdef") or (
            end < len(text) and text[end].lower() in "0123456789abcdef"
        ):
            continue
        val = m.group(1)
        mm, dd = int(val[4:6]), int(val[6:8])
        if not (1 <= mm <= 12 and 1 <= dd <= 31):
            raise ValueError(f"Raw 8-digit ID detected in {label}")


def validate_record_locally(rec: dict[str, Any]) -> None:
    mid = rec["materialId"]
    assert STABLE_ID_RE.fullmatch(mid) and 2 <= len(mid) <= 120, f"Bad materialId: {mid}"
    assert rec["subjectId"] in SUBJECT_IDS, f"Bad subjectId: {rec['subjectId']}"
    assert 1 <= len(rec["displayTitle"]) <= 260
    assert 1 <= len(rec["originalFilename"]) <= 260
    if "relativePath" in rec:
        assert 1 <= len(rec["relativePath"]) <= 500
    assert 1 <= len(rec["extension"]) <= 20
    assert 1 <= len(rec["mimeType"]) <= 120
    assert isinstance(rec["sizeBytes"], int) and rec["sizeBytes"] >= 0
    assert SHA256_RE.fullmatch(rec["sha256"]), f"Bad sha256 on {mid}"
    if rec.get("duplicateOf") is not None:
        assert STABLE_ID_RE.fullmatch(rec["duplicateOf"])
    assert isinstance(rec["duplicateAliases"], list)
    assert rec["publicationStatus"] in ALLOWED_PUB_STATUS, f"Bad pubStatus on {mid}"
    assert rec["piiStatus"] in ALLOWED_PII, f"Bad piiStatus on {mid}"
    assert rec["pageCount"] is None or (isinstance(rec["pageCount"], int) and rec["pageCount"] >= 0)
    assert rec["textLayerStatus"] in ALLOWED_TLS, f"Bad textLayerStatus on {mid}: {rec['textLayerStatus']}"
    assert rec["contentClassification"] in ALLOWED_CLASS, f"Bad classification on {mid}"
    assert rec["hasAnswers"] in ALLOWED_ANS, f"Bad hasAnswers on {mid}"
    if "publicationNote" in rec:
        assert 1 <= len(rec["publicationNote"]) <= 800
    if "piiNote" in rec:
        assert 1 <= len(rec["piiNote"]) <= 500
    if rec.get("semester") is not None:
        assert 1 <= len(rec["semester"]) <= 40
    if "relatedCourseCode" in rec:
        assert 1 <= len(rec["relatedCourseCode"]) <= 40
    if "sourceOrigin" in rec:
        assert 1 <= len(rec["sourceOrigin"]) <= 260
    if "contentNotes" in rec:
        assert 1 <= len(rec["contentNotes"]) <= 1000
    if "licenseEvidenceNote" in rec:
        assert 1 <= len(rec["licenseEvidenceNote"]) <= 600


def main() -> int:
    inv = json.loads(INV_PATH.read_text("utf-8"))
    pub = json.loads(PUB_PATH.read_text("utf-8"))
    pub_map = {m["materialId"]: m for m in pub["materials"]}

    # Optional enrichment from vector-keys.json (e.g. it3180-mat-080 54/54 AMC filled boxes)
    vkey_map: dict[str, dict[str, Any]] = {}
    if VKEY_PATH.exists():
        vk = json.loads(VKEY_PATH.read_text("utf-8"))
        for m in vk.get("materials", []):
            vkey_map[m["materialId"]] = m

    # Map near-duplicate group id -> note context
    ndup_group_by_id: dict[str, str] = {}
    for g in inv.get("nearDuplicateGroups", []):
        for mid in g.get("memberMaterialIds", []):
            if mid not in ndup_group_by_id:
                ndup_group_by_id[mid] = f"[{g['groupId']}] "

    by_subject: dict[str, list[dict[str, Any]]] = {sid: [] for sid in SUBJECT_IDS}

    for row in inv["files"]:
        mid = row["materialId"]
        sid = row["subjectId"]
        pm = pub_map[mid]

        has_answers = row["hasAnswers"]
        content_notes = (row.get("contentNotes") or "").strip()

        # Enrich it3180-mat-080 if vector-keys verified exact inline + OMR AMC filled boxes
        vinfo = vkey_map.get(mid)
        if mid == "it3180-mat-080" and vinfo and vinfo.get("inlineAndOmrExactMatches", 0) >= 50:
            has_answers = "OFFICIAL"
            extra = (
                f" [Vector-key check: {vinfo['inlineAndOmrExactMatches']}/{vinfo['expectedQuestions']} "
                "solid-black AMC vector boxes matched between inline questions p1–8 and OMR sheet p9.]"
            )
            if "Vector-key check" not in content_notes:
                content_notes = (content_notes + extra).strip()
        elif mid == "it3180-mat-076" and vinfo and vinfo.get("inlineAndOmrExactMatches", 0) >= 90:
            extra = (
                f" [Vector-key check: {vinfo['inlineAndOmrExactMatches']}/{vinfo['expectedQuestions']} "
                "solid-black AMC vector boxes matched between inline p1–14 and OMR p15–16.]"
            )
            if "Vector-key check" not in content_notes:
                content_notes = (content_notes + extra).strip()
        elif mid in ("it3180-mat-082", "it3180-mat-083") and vinfo and vinfo.get("redLineCount", 0) >= 10:
            extra = (
                f" [Color-span check: {vinfo['redLineCount']} red-colored text lines detected; "
                "treat as unverified community/author markings until cross-checked.]"
            )
            if "Color-span check" not in content_notes:
                content_notes = (content_notes + extra).strip()
        elif mid == "it3120-mat-029" and vinfo and vinfo.get("redLineCount", 0) > 0:
            extra = f" [Color-span check: {vinfo['redLineCount']} partial red text lines detected; unverified.]"
            if "Color-span check" not in content_notes:
                content_notes = (content_notes + extra).strip()

        near_note = row.get("nearDuplicateNote")
        if near_note:
            prefix = ndup_group_by_id.get(mid, "")
            near_note = nfc_clean(f"{prefix}{near_note}", 800)

        rec: dict[str, Any] = {
            "materialId": mid,
            "subjectId": sid,
            "displayTitle": nfc_clean(row["displayTitle"], 260),
            "originalFilename": nfc_clean(row["originalFilename"], 260),
            "relativePath": nfc_clean(row["relativePath"], 500),
            "extension": row["extension"].lower(),
            "mimeType": row["detectedMimeType"],
            "sizeBytes": int(row["sizeBytes"]),
            "sha256": row["sha256"].lower(),
            "duplicateOf": row["duplicateOf"],
            "duplicateAliases": list(row.get("duplicateAliases") or []),
            "nearDuplicateNote": near_note,
            "r2ObjectKey": pm["plannedR2ObjectKey"],
            "publicationStatus": pm["publicationStatus"],
            "piiStatus": pm["piiStatus"],
            "pageCount": row["pageCount"],
            "textLayerStatus": row["textLayerStatus"],
            "contentClassification": row["contentClassification"],
            "hasAnswers": has_answers,
            "semester": row["semester"],
        }

        if pm.get("reason"):
            rec["publicationNote"] = nfc_clean(pm["reason"], 800)
        if pm.get("piiSummary"):
            rec["piiNote"] = nfc_clean(pm["piiSummary"], 500)
        if row.get("relatedCourseCode"):
            rec["relatedCourseCode"] = nfc_clean(row["relatedCourseCode"], 40)
        if row.get("sourceOrigin"):
            rec["sourceOrigin"] = nfc_clean(row["sourceOrigin"], 260)
        if content_notes:
            rec["contentNotes"] = nfc_clean(content_notes, 1000)
        if row.get("licenseEvidenceNote"):
            rec["licenseEvidenceNote"] = nfc_clean(row["licenseEvidenceNote"], 600)

        validate_record_locally(rec)
        by_subject[sid].append(rec)

    total = 0
    for sid in SUBJECT_IDS:
        out_path = WORKSPACE_ROOT / "public" / "packs" / sid / "materials.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(by_subject[sid], ensure_ascii=False, indent=2) + "\n"
        assert_clean_pii(serialized, str(out_path))
        out_path.write_text(serialized, encoding="utf-8")
        uniq = sum(1 for r in by_subject[sid] if r["duplicateOf"] is None)
        hold = sum(1 for r in by_subject[sid] if r["publicationStatus"] == "HOLD_PRIVACY")
        total += len(by_subject[sid])
        print(f"OK {out_path.relative_to(WORKSPACE_ROOT)} | records={len(by_subject[sid])} (unique={uniq}, holdPrivacy={hold})")

    print(f"TOTAL materials.json records: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
