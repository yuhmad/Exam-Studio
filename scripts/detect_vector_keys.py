#!/opt/anaconda3/bin/python3
"""
Vector-box, graphical radio-button, checkmark, and color-highlight answer-key detector
for Exam Studio v1.0 (Task OCR-MAT).

STRICTLY READ-ONLY on source PDF directories.
Outputs sanitized machine-extracted candidates to `.work/ocr/vector-keys.json`.
Every candidate is tagged `REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK` — never auto-promote
without independent verification per AGENTS.md §5.

Run with: /opt/anaconda3/bin/python3 scripts/detect_vector_keys.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

fitz.TOOLS.mupdf_display_errors(False)
fitz.TOOLS.mupdf_display_warnings(False)

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = WORKSPACE_ROOT / ".work" / "ocr" / "vector-keys.json"

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)")
MSSV_RE = re.compile(r"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)")
ZW_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def _is_date8(v: str) -> bool:
    return 1 <= int(v[4:6]) <= 12 and 1 <= int(v[6:8]) <= 31


def sanitize(s: str, max_len: int = 180) -> str:
    s = ZW_RE.sub("", s)
    s = EMAIL_RE.sub("[REDACTED_EMAIL]", s)
    s = PHONE_RE.sub("[REDACTED_PHONE]", s)
    s = MSSV_RE.sub(lambda m: m.group(1) if _is_date8(m.group(1)) else "[REDACTED_MSSV]", s)
    s = "".join(ch if not (0xE000 <= ord(ch) <= 0xF8FF) else " " for ch in s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:max_len]


def build_disk_map() -> dict[str, str]:
    m: dict[str, str] = {}
    for root in ("ML&DM IT3190", "CNPM IT3180", "PTTKHT IT3120"):
        for dp, _, fn in os.walk(WORKSPACE_ROOT / root):
            for f in fn:
                if f == ".DS_Store":
                    continue
                full = os.path.join(dp, f)
                rel = os.path.relpath(full, WORKSPACE_ROOT)
                m[unicodedata.normalize("NFC", rel)] = full
    return m


def norm_bbox(r: fitz.Rect, pg: fitz.Page) -> dict[str, float]:
    pw = max(pg.rect.width, 1.0)
    ph = max(pg.rect.height, 1.0)
    return {
        "x": round(max(0.0, min(1.0, r.x0 / pw)), 4),
        "y": round(max(0.0, min(1.0, r.y0 / ph)), 4),
        "w": round(max(0.0, min(1.0, r.width / pw)), 4),
        "h": round(max(0.0, min(1.0, r.height / ph)), 4),
    }


def round_rgb(col: tuple[float, ...] | None) -> tuple[float, ...] | None:
    if col is None:
        return None
    return tuple(round(float(x), 2) for x in col)


def line_text_near(words: list[tuple[Any, ...]], y_mid: float, x_min: float, x_max: float, y_tol: float = 6.5) -> str:
    hits = [w for w in words if abs(((w[1] + w[3]) / 2.0) - y_mid) <= y_tol and w[0] >= x_min and w[0] <= x_max]
    hits.sort(key=lambda w: w[0])
    return " ".join(w[4] for w in hits)


def extract_amc_pdf(
    disk_path: str,
    material_id: str,
    subject_id: str,
    rel_path: str,
    expected_questions: int,
    question_page_end: int,
    omr_pages: list[int],
    source_note: str,
) -> dict[str, Any]:
    """
    Extract Auto-Multiple-Choice (AMC LaTeX) 8.6x8.6pt solid-black filled checkboxes
    from both inline question columns AND separate OMR answer sheet, then cross-check.
    """
    doc = fitz.open(disk_path)
    mid_x = doc[0].rect.width / 2.0

    # --- 1. Inline boxes on question pages ---
    inline_q_boxes: dict[int, list[dict[str, Any]]] = defaultdict(list)
    inline_q_page: dict[int, int] = {}

    for pi in range(1, question_page_end + 1):
        pg = doc[pi - 1]
        pw = pg.rect.width
        words = pg.get_text("words")
        # Locate "Câu <N>:" anchors on this page (column-aware: 2-column landscape/A4 layout)
        q_anchors: list[tuple[int, float, int]] = []  # (col, y_top, qnum)
        # Reconstruct words sorted by (block, line, word)
        for i, w in enumerate(words):
            if w[4] == "Câu" and i + 1 < len(words):
                nxt = words[i + 1]
                if abs(nxt[1] - w[1]) < 5:
                    m = re.match(r"^(\d+)[:.]?$", nxt[4])
                    if m:
                        col = 0 if w[0] < pw * 0.48 else 1
                        q_anchors.append((col, w[1], int(m.group(1))))
        q_anchors.sort(key=lambda t: (t[0], t[1]))

        # Find all 8.0..9.0pt square drawings (both black and white AMC option boxes)
        for d in pg.get_drawings():
            r = d["rect"]
            if not (7.8 <= r.width <= 9.2 and 7.8 <= r.height <= 9.2 and abs(r.width - r.height) <= 0.8):
                continue
            f = round_rgb(d.get("fill"))
            c = round_rgb(d.get("color"))
            if f not in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) or c != (0.0, 0.0, 0.0):
                continue
            # Ignore top AMC binary page-ID header boxes (y < 75)
            if r.y0 < 75:
                continue
            is_filled = f == (0.0, 0.0, 0.0)
            col = 0 if r.x0 < pw * 0.48 else 1
            y_mid = (r.y0 + r.y1) / 2.0
            # Extract letter inside box (A/B/C/D)
            inside = [
                w[4] for w in words
                if w[0] >= r.x0 - 3 and w[2] <= r.x1 + 4 and abs(((w[1] + w[3]) / 2.0) - y_mid) <= 5.5
                and re.fullmatch(r"[A-F]", w[4])
            ]
            label = inside[0] if inside else None
            # Assign to nearest preceding question anchor in same column (or last question from prev col/page)
            prev_anchors = [a for a in q_anchors if a[0] == col and a[1] <= r.y0 + 3]
            if prev_anchors:
                qnum = prev_anchors[-1][2]
            elif col == 1 and any(a[0] == 0 for a in q_anchors):
                qnum = [a for a in q_anchors if a[0] == 0][-1][2]
            elif inline_q_page:
                qnum = max(inline_q_page.keys())
            else:
                continue

            col_xmax = (pw * 0.495) if col == 0 else (pw - 20)
            opt_text = sanitize(line_text_near(words, y_mid, r.x1 + 1, col_xmax, y_tol=5.5), 140)
            inline_q_page.setdefault(qnum, pi)
            inline_q_boxes[qnum].append({
                "page": pi,
                "label": label,
                "filled": is_filled,
                "x0": round(r.x0, 2),
                "y0": round(r.y0, 2),
                "rectPt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                "bbox": norm_bbox(r, pg),
                "text": opt_text,
            })

    # Deduplicate overlapping drawings at identical coords if any, assign fallback A/B/C/D order
    inline_keys: dict[int, dict[str, Any]] = {}
    for qnum, boxes in sorted(inline_q_boxes.items()):
        seen_xy: dict[tuple[int, float, float], dict[str, Any]] = {}
        for b in boxes:
            k = (b["page"], round(b["x0"], 1), round(b["y0"], 1))
            if k not in seen_xy or b["filled"]:
                seen_xy[k] = b
        ordered = sorted(seen_xy.values(), key=lambda b: (b["page"], round(b["y0"], 0), b["x0"]))
        for idx, b in enumerate(ordered):
            if not b["label"]:
                b["label"] = chr(ord("A") + idx) if idx < 6 else f"OPT{idx+1}"
        filled = [b for b in ordered if b["filled"]]
        inline_keys[qnum] = {
            "page": inline_q_page[qnum],
            "totalBoxes": len(ordered),
            "labels": [b["label"] for b in filled],
            "filledBoxes": filled,
        }

    # --- 2. OMR separate answer sheet boxes ---
    omr_keys: dict[int, dict[str, Any]] = {}
    for pi in omr_pages:
        pg = doc[pi - 1]
        words = pg.get_text("words")
        # Locate "<N>:" labels on OMR sheet
        row_labels = []
        for w in words:
            m = re.fullmatch(r"(\d+):", w[4])
            if m:
                row_labels.append((int(m.group(1)), w[0], w[2], (w[1] + w[3]) / 2.0))
        row_labels.sort(key=lambda t: (t[0]))

        # Collect AMC option squares on this OMR page (width ~7.8..10.5pt)
        sq = []
        for d in pg.get_drawings():
            r = d["rect"]
            if not (7.5 <= r.width <= 11.0 and 7.5 <= r.height <= 11.0 and abs(r.width - r.height) <= 1.0):
                continue
            f = round_rgb(d.get("fill"))
            c = round_rgb(d.get("color"))
            if f not in ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) or c != (0.0, 0.0, 0.0):
                continue
            if r.y0 < 75:
                continue
            sq.append((r, f == (0.0, 0.0, 0.0), (r.y0 + r.y1) / 2.0))

        for qnum, lx0, lx1, ly_mid in row_labels:
            if qnum < 1 or qnum > expected_questions + 5:
                continue
            # Boxes to the right of "<N>:" within ~95pt horizontally and ~6pt vertically
            near_sq = [item for item in sq if abs(item[2] - ly_mid) <= 6.0 and lx1 - 2 <= item[0].x0 <= lx1 + 100]
            # Deduplicate by x0
            by_x: dict[float, tuple[fitz.Rect, bool, float]] = {}
            for item in near_sq:
                kx = round(item[0].x0, 1)
                if kx not in by_x or item[1]:
                    by_x[kx] = item
            ordered = [by_x[k] for k in sorted(by_x.keys())]
            if not ordered:
                continue
            filled_labels = []
            filled_rects = []
            for idx, (r, is_f, ym) in enumerate(ordered):
                if is_f:
                    inside = [
                        w[4] for w in words
                        if w[0] >= r.x0 - 3 and w[2] <= r.x1 + 4 and abs(((w[1] + w[3]) / 2.0) - ym) <= 5.5
                        and re.fullmatch(r"[A-F]", w[4])
                    ]
                    filled_labels.append(inside[0] if inside else chr(ord("A") + idx))
                    filled_rects.append([round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)])
            omr_keys[qnum] = {
                "page": pi,
                "totalBoxes": len(ordered),
                "labels": filled_labels,
                "filledRectsPt": filled_rects,
            }

    # --- 3. Combine & cross-check ---
    all_qnums = sorted(set(range(1, expected_questions + 1)) | set(inline_keys.keys()) | set(omr_keys.keys()))
    candidates = []
    exact_cross_matches = 0
    mismatches = []
    missing = []
    for qn in all_qnums:
        ik = inline_keys.get(qn)
        ok = omr_keys.get(qn)
        il = ik["labels"] if ik else []
        ol = ok["labels"] if ok else []
        if ik and ok and il == ol and len(il) >= 1:
            agreement = "INLINE_AND_OMR_MATCH"
            conf = 0.99
            exact_cross_matches += 1
            chosen = il
        elif ik and not ok and len(il) >= 1:
            agreement = "INLINE_ONLY"
            conf = 0.92
            chosen = il
        elif ok and not ik and len(ol) >= 1:
            agreement = "OMR_ONLY"
            conf = 0.90
            chosen = ol
        elif il != ol:
            agreement = "INLINE_OMR_MISMATCH"
            conf = 0.40
            chosen = ol if ol else il
            mismatches.append({"q": qn, "inline": il, "omr": ol})
        else:
            agreement = "NO_FILLED_BOX_FOUND"
            conf = 0.0
            chosen = []
            missing.append(qn)

        first_fb = ik["filledBoxes"][0] if (ik and ik["filledBoxes"]) else None
        candidates.append({
            "questionNumber": str(qn),
            "page": ik["page"] if ik else (ok["page"] if ok else None),
            "omrPage": ok["page"] if ok else None,
            "selectedOptionLabels": chosen,
            "inlineLabels": il,
            "omrLabels": ol,
            "selectedOptionTexts": [b["text"] for b in (ik["filledBoxes"] if ik else [])],
            "inlineTotalBoxes": ik["totalBoxes"] if ik else 0,
            "omrTotalBoxes": ok["totalBoxes"] if ok else 0,
            "rectPt": first_fb["rectPt"] if first_fb else (ok["filledRectsPt"][0] if (ok and ok["filledRectsPt"]) else None),
            "bbox": first_fb["bbox"] if first_fb else None,
            "agreement": agreement,
            "confidence": conf,
            "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
        })

    doc.close()
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "AMC_LATEX_FILLED_VECTOR_BOX",
        "keyAuthorityHint": "OFFICIAL_AMC_CORRECTED_SHEET",
        "isKeyAuthoritativeCandidate": True,
        "sourceNote": source_note,
        "expectedQuestions": expected_questions,
        "extractedWithSelectionCount": sum(1 for c in candidates if c["selectedOptionLabels"]),
        "inlineAndOmrExactMatches": exact_cross_matches,
        "mismatches": mismatches,
        "missingQuestionNumbers": missing,
        "candidates": candidates,
    }


def extract_moodle_radio_pdf(disk_path: str, material_id: str, subject_id: str, rel_path: str) -> dict[str, Any]:
    """
    Extract graphical filled radio dots (5.6x5.6pt, rgb=(0.46,0.46,0.46)) or checkboxes
    in Moodle attempt review PDF (`it3120-mat-027`, Grade 4.00/4.00 = 100%).
    """
    doc = fitz.open(disk_path)
    candidates = []
    current_q: str | None = None
    current_mark: str | None = None

    for pi, pg in enumerate(doc, 1):
        words = pg.get_text("words")
        # Find "Question <N>" anchors with y coords
        q_anchors: list[tuple[float, str]] = []
        for i, w in enumerate(words):
            if w[4] == "Question" and i + 1 < len(words) and re.fullmatch(r"\d+", words[i + 1][4]) and abs(words[i + 1][1] - w[1]) < 5:
                q_anchors.append((w[1], words[i + 1][4]))
        q_anchors.sort()

        # Also check "Mark X out of Y" on page
        pg_txt = " ".join(pg.get_text("text").split())
        mark_map = dict(re.findall(r"Question\s+(\d+)\b.*?(Mark\s+[0-9.]+\s+out\s+of\s+[0-9.]+)", pg_txt))

        # Collect inner filled radio dots (4.2..6.8pt, dark gray fill ~0.46 or blue fill)
        dots = []
        for d in pg.get_drawings():
            r = d["rect"]
            f = round_rgb(d.get("fill"))
            if not f:
                continue
            is_radio_dot = (4.0 <= r.width <= 7.0 and 4.0 <= r.height <= 7.0 and abs(r.width - r.height) <= 0.8 and f in ((0.46, 0.46, 0.46), (0.0, 0.46, 1.0), (0.06, 0.44, 0.98)))
            is_checkbox_fill = (8.0 <= r.width <= 12.0 and 8.0 <= r.height <= 12.0 and f == (0.46, 0.46, 0.46))
            if is_radio_dot or is_checkbox_fill:
                dots.append((r, "checkbox" if is_checkbox_fill else "radio", f))

        # Deduplicate dots
        seen = {}
        for r, kind, f in dots:
            k = (round(r.x0, 1), round(r.y0, 1))
            seen[k] = (r, kind, f)

        for r, kind, f in sorted(seen.values(), key=lambda x: x[0].y0):
            y_mid = (r.y0 + r.y1) / 2.0
            prev = [q for (qy, q) in q_anchors if qy <= r.y0 + 10]
            qnum = prev[-1] if prev else current_q
            if qnum:
                current_q = qnum
            txt = sanitize(line_text_near(words, y_mid, r.x1 + 1, pg.rect.width - 15, y_tol=8.0), 170)
            # Include wrapped second line immediately below if short
            m_lbl = re.match(r"^([a-fA-F])[\.\)]\s*(.*)$", txt)
            lbl = m_lbl.group(1).upper() if m_lbl else None
            candidates.append({
                "questionNumber": qnum or "UNKNOWN",
                "page": pi,
                "markNote": mark_map.get(qnum or "", current_mark),
                "controlKind": kind,
                "selectedOptionLabels": [lbl] if lbl else [],
                "selectedOptionText": txt,
                "rectPt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                "bbox": norm_bbox(r, pg),
                "confidence": 0.96 if (qnum and lbl) else 0.75,
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            })
        if q_anchors:
            current_q = q_anchors[-1][1]

    # Merge multi-select items sharing same questionNumber
    merged: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for c in candidates:
        qn = c["questionNumber"]
        if qn not in merged:
            merged[qn] = {
                "questionNumber": qn,
                "page": c["page"],
                "markNote": c["markNote"],
                "controlKind": c["controlKind"],
                "selectedOptionLabels": list(c["selectedOptionLabels"]),
                "selectedOptionTexts": [c["selectedOptionText"]],
                "rectPt": c["rectPt"],
                "bbox": c["bbox"],
                "confidence": c["confidence"],
                "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
            }
            order.append(qn)
        else:
            merged[qn]["selectedOptionLabels"].extend(c["selectedOptionLabels"])
            merged[qn]["selectedOptionTexts"].append(c["selectedOptionText"])

    doc.close()
    items = [merged[k] for k in order]
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "MOODLE_GRAPHICAL_RADIO_DOT",
        "keyAuthorityHint": "EMBEDDED_LMS_ATTEMPT_100_PERCENT",
        "isKeyAuthoritativeCandidate": True,
        "sourceNote": "Moodle attempt review scored Grade 4.00 out of 4.00 (100%, 16 questions x 0.25). All 11 standard radio-button MCQs (Q1,2,5,6,9,10,11,13,14,15,16) extracted via 5.6x5.6pt filled dot; the other 5 questions (Q3, Q4, Q7, Q8, Q12) are interactive drag-and-drop / diagram-labeling questions embedded as images.",
        "expectedQuestions": 16,
        "expectedRadioQuestions": 11,
        "nonRadioInteractiveQuestions": ["3", "4", "7", "8", "12"],
        "extractedWithSelectionCount": len(items),
        "candidates": items,
    }


def extract_msforms_quiz100(disk_path: str, material_id: str, subject_id: str, rel_path: str) -> dict[str, Any]:
    """
    Extract selected option controls in `it3180-mat-071` (Microsoft Forms 100/100 score, 103p).
    Selected radio/checkbox uses gray filled circle/square ~15x15pt rgb=(0.74,0.74,0.74) or inner dot.
    """
    doc = fitz.open(disk_path)
    events: list[dict[str, Any]] = []
    for pi, pg in enumerate(doc, 1):
        words = pg.get_text("words")
        # Group words into visual lines to find question start "<N> <Stem...>" right after "Correct 1/1 Points"
        lines_by_y: dict[int, list[tuple[Any, ...]]] = defaultdict(list)
        for w in words:
            lines_by_y[round(w[1] / 3) * 3].append(w)
        sorted_lines = []
        for yk in sorted(lines_by_y.keys()):
            ws = sorted(lines_by_y[yk], key=lambda w: w[0])
            sorted_lines.append((ws[0][1], ws[0][0], " ".join(w[4] for w in ws)))

        for i, (ly, lx, ltxt) in enumerate(sorted_lines):
            if "Correct" in ltxt and "Points" in ltxt:
                events.append({"page": pi, "y": ly, "kind": "verdict", "text": sanitize(ltxt, 60)})
            elif re.match(r"^(\d{1,3})\s+\S", ltxt) and lx < 120:
                qn = int(re.match(r"^(\d{1,3})\s+", ltxt).group(1))
                if 1 <= qn <= 105 and not re.search(r"^\d+/\d+", ltxt):
                    events.append({"page": pi, "y": ly, "kind": "qnum", "qnum": qn, "text": sanitize(ltxt, 140)})
            elif re.fullmatch(r"\d{1,3}", ltxt.strip()) and lx < 120:
                qn = int(ltxt.strip())
                if 1 <= qn <= 105:
                    events.append({"page": pi, "y": ly, "kind": "qnum", "qnum": qn, "text": f"{qn}"})

        # Detect filled radio/checkbox drawings:
        # In MS Forms print-to-PDF, selected option has (0.74, 0.74, 0.74) ~12..18pt square/circle at x ~ 55..85
        # or inner dot or green check inside option row
        seen_sel = set()
        for d in pg.get_drawings():
            r = d["rect"]
            f = round_rgb(d.get("fill"))
            if not f:
                continue
            if r.x0 < 40 or r.x0 > 120:
                continue
            is_ms_gray = (10.0 <= r.width <= 19.0 and 10.0 <= r.height <= 19.0 and f == (0.74, 0.74, 0.74))
            is_ms_inner = (4.0 <= r.width <= 9.0 and 4.0 <= r.height <= 9.0 and f in ((0.46, 0.46, 0.46), (0.02, 0.22, 0.44), (0.07, 0.63, 0.05)))
            if is_ms_gray or is_ms_inner:
                yk = round(r.y0, 0)
                if (pi, yk) in seen_sel:
                    continue
                seen_sel.add((pi, yk))
                y_mid = (r.y0 + r.y1) / 2.0
                opt_txt = sanitize(line_text_near(words, y_mid, r.x1 + 2, pg.rect.width - 20, y_tol=10.0), 170)
                if not opt_txt or "Correct" in opt_txt and "Points" in opt_txt:
                    continue
                events.append({
                    "page": pi,
                    "y": r.y0,
                    "kind": "selected",
                    "text": opt_txt,
                    "rectPt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                    "bbox": norm_bbox(r, pg),
                })

    events.sort(key=lambda e: (e["page"], e["y"]))
    # Pair verdicts + qnums + selected options sequentially
    cur_q: int | None = None
    cur_verdict: str | None = None
    by_q: dict[int, dict[str, Any]] = {}
    last_seen_q = 0
    for ev in events:
        if ev["kind"] == "verdict":
            cur_verdict = ev["text"]
        elif ev["kind"] == "qnum":
            qn = ev["qnum"]
            # Guard against stray numbers inside option text: accept right after verdict, or exact next qnum
            if cur_verdict is not None or cur_q is None or qn == last_seen_q + 1 or (qn == 1 and last_seen_q >= 90):
                key = qn if qn not in by_q else (qn + 1000 if last_seen_q >= 90 and qn <= 30 else qn)
                cur_q = key
                if key <= 105:
                    last_seen_q = max(last_seen_q, key)
                by_q.setdefault(key, {
                    "questionNumber": str(qn),
                    "page": ev["page"],
                    "verdict": cur_verdict,
                    "stemPreview": ev["text"][:100],
                    "selectedOptionTexts": [],
                    "rectsPt": [],
                    "bboxes": [],
                    "confidence": 0.92 if cur_verdict else 0.85,
                    "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
                })
                cur_verdict = None
        elif ev["kind"] == "selected" and cur_q is not None:
            rec = by_q[cur_q]
            if ev["text"] not in rec["selectedOptionTexts"]:
                rec["selectedOptionTexts"].append(ev["text"])
                rec["rectsPt"].append(ev["rectPt"])
                rec["bboxes"].append(ev["bbox"])

    doc.close()
    items = [by_q[k] for k in sorted(by_q.keys())]
    with_sel = sum(1 for x in items if x["selectedOptionTexts"])
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "MS_FORMS_FILLED_OPTION_CONTROL",
        "keyAuthorityHint": "EMBEDDED_FORMS_100_OF_100_SCORE",
        "isKeyAuthoritativeCandidate": True,
        "sourceNote": "Microsoft Forms review quiz print-to-PDF (Points: 100/100, 103 pages). Note PDF merges multiple print sections (check p65–103 if Q numbering resets).",
        "expectedQuestions": 100,
        "questionsTracked": len(items),
        "extractedWithSelectionCount": with_sel,
        "candidates": items,
    }


def extract_quiz_mai_anh(disk_path: str, material_id: str, subject_id: str, rel_path: str) -> dict[str, Any]:
    """
    Extract selected options + green-check (\uf116, 0x8000) vs red-X (\uf129) glyphs
    from p1–p30 of `it3180-mat-072` (Google Form/Quilgo attempt, score 10/50!).
    """
    doc = fitz.open(disk_path)
    items = []
    for pi in range(1, min(31, doc.page_count + 1)):
        pg = doc[pi - 1]
        words = pg.get_text("words")
        spans = [
            sp
            for b in pg.get_text("dict")["blocks"]
            for l in b.get("lines", [])
            for sp in l.get("spans", [])
            if sp["text"].strip()
        ]
        # Find filled radio/checkbox (0.46, 0.46, 0.46) ~7..10pt
        seen = set()
        for d in pg.get_drawings():
            r = d["rect"]
            f = round_rgb(d.get("fill"))
            if f == (0.46, 0.46, 0.46) and 6.0 <= r.width <= 11.0 and 6.0 <= r.height <= 11.0:
                k = (round(r.x0, 1), round(r.y0, 1))
                if k in seen:
                    continue
                seen.add(k)
                ym = (r.y0 + r.y1) / 2.0
                row_spans = [sp for sp in spans if abs(((sp["bbox"][1] + sp["bbox"][3]) / 2.0) - ym) <= 10.0 and sp["bbox"][0] >= r.x1 - 2]
                has_green_check = any("\uf116" in sp["text"] or sp["color"] == 0x8000 for sp in row_spans)
                has_red_x = any("\uf129" in sp["text"] or (sp["color"] >> 16) > 0x90 and ((sp["color"] >> 8) & 0xFF) < 0x30 for sp in row_spans)
                verdict = "SELECTED_CORRECT" if has_green_check else ("SELECTED_INCORRECT" if has_red_x else "SELECTED_UNMARKED")
                txt = sanitize(line_text_near(words, ym, r.x1 + 2, pg.rect.width - 20, y_tol=9.0), 160)
                items.append({
                    "page": pi,
                    "verdict": verdict,
                    "selectedOptionText": txt,
                    "rectPt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                    "bbox": norm_bbox(r, pg),
                    "confidence": 0.90 if verdict != "SELECTED_UNMARKED" else 0.65,
                    "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
                })
    doc.close()
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "MS_GOOGLE_FORM_RADIO_PLUS_GLYPH",
        "keyAuthorityHint": "PARTIAL_ATTEMPT_10_OF_50",
        "isKeyAuthoritativeCandidate": False,
        "sourceNote": "Student attempt scored 10/50 on p1–30 (p31–61 are unkeyed Beamer Use Case slides). ONLY items with verdict='SELECTED_CORRECT' (green glyph 0x8000) indicate auto-graded right answers; SELECTED_INCORRECT items rule out distractors.",
        "totalSelectionsFound": len(items),
        "selectedCorrectCount": sum(1 for x in items if x["verdict"] == "SELECTED_CORRECT"),
        "selectedIncorrectCount": sum(1 for x in items if x["verdict"] == "SELECTED_INCORRECT"),
        "candidates": items,
    }


def extract_red_text_highlights(disk_path: str, material_id: str, subject_id: str, rel_path: str, note: str) -> dict[str, Any]:
    """Extract red-colored text spans (potential student/community answer markings)."""
    doc = fitz.open(disk_path)
    items = []
    for pi, pg in enumerate(doc, 1):
        for b in pg.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                red_parts = []
                bbox_l = None
                for sp in l.get("spans", []):
                    col = sp["color"]
                    r_ch = (col >> 16) & 0xFF
                    g_ch = (col >> 8) & 0xFF
                    b_ch = col & 0xFF
                    if r_ch >= 0xB0 and g_ch <= 0x35 and b_ch <= 0x35:
                        t = sanitize(sp["text"], 160)
                        if t:
                            red_parts.append(t)
                            if bbox_l is None:
                                bbox_l = fitz.Rect(sp["bbox"])
                            else:
                                bbox_l |= fitz.Rect(sp["bbox"])
                if red_parts and bbox_l is not None:
                    joined = " ".join(red_parts)
                    if len(joined) >= 1:
                        items.append({
                            "page": pi,
                            "redText": sanitize(joined, 180),
                            "rectPt": [round(bbox_l.x0, 2), round(bbox_l.y0, 2), round(bbox_l.x1, 2), round(bbox_l.y1, 2)],
                            "bbox": norm_bbox(bbox_l, pg),
                            "confidence": 0.55,
                            "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
                        })
    doc.close()
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "RED_TEXT_COLOR_SPAN",
        "keyAuthorityHint": "COMMUNITY_OR_STUDENT_COLOR_MARKING",
        "isKeyAuthoritativeCandidate": False,
        "sourceNote": note,
        "redLineCount": len(items),
        "candidates": items,
    }


def extract_live_exam_blue_selections(disk_path: str, material_id: str, subject_id: str, rel_path: str, note: str) -> dict[str, Any]:
    """Extract blue radio-dot selections from ungraded live timed exam captures (NOT authoritative keys!)."""
    doc = fitz.open(disk_path)
    items = []
    for pi, pg in enumerate(doc, 1):
        words = pg.get_text("words")
        seen = set()
        for d in pg.get_drawings():
            r = d["rect"]
            f = round_rgb(d.get("fill"))
            if not f or len(f) != 3:
                continue
            is_blue = f[2] >= 0.40 and f[0] <= 0.25
            if is_blue and 3.0 <= r.width <= 15.0 and 3.0 <= r.height <= 15.0 and abs(r.width - r.height) <= 2.0:
                k = (round(r.x0, 1), round(r.y0, 1))
                if k in seen:
                    continue
                seen.add(k)
                ym = (r.y0 + r.y1) / 2.0
                txt = sanitize(line_text_near(words, ym, r.x1 + 2, pg.rect.width - 15, y_tol=9.0), 160)
                if txt:
                    items.append({
                        "page": pi,
                        "fillRgb": list(f),
                        "selectedOptionText": txt,
                        "rectPt": [round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)],
                        "bbox": norm_bbox(r, pg),
                        "confidence": 0.50,
                        "verificationGate": "REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK",
                    })
    doc.close()
    return {
        "materialId": material_id,
        "subjectId": subject_id,
        "relativePath": rel_path,
        "detectorKind": "LIVE_EXAM_BLUE_RADIO_SELECTION",
        "keyAuthorityHint": "UNGRADED_STUDENT_SELECTION_NOT_A_KEY",
        "isKeyAuthoritativeCandidate": False,
        "sourceNote": note,
        "selectionCount": len(items),
        "candidates": items,
    }


def main() -> int:
    disk_map = build_disk_map()
    generated_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    materials_out = [
        extract_amc_pdf(
            disk_path=disk_map["CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf"],
            material_id="it3180-mat-076",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập trắc nghiệm.pdf",
            expected_questions=94,
            question_page_end=14,
            omr_pages=[15, 16],
            source_note="AMC LaTeX 'Corrected Mã đề: 1' IT4082E practice test (94 Vietnamese MCQs). Inline 8.6x8.6pt solid-black boxes cross-checked against p15–16 OMR table.",
        ),
        extract_amc_pdf(
            disk_path=disk_map["CNPM IT3180/Đề thi/Công nghệ phần mềm - đề mẫu kì 20252.pdf"],
            material_id="it3180-mat-080",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - đề mẫu kì 20252.pdf",
            expected_questions=54,
            question_page_end=8,
            omr_pages=[9],
            source_note="NEW DISCOVERY: AMC LaTeX 'Mã đề: A-32' (54 MCQs, 23/05/2026) contains 54 inline solid-black filled boxes (p1–8) + 54 matching filled boxes on the p9 OMR sheet!",
        ),
        extract_moodle_radio_pdf(
            disk_path=disk_map["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf"],
            material_id="it3120-mat-027",
            subject_id="it3120",
            rel_path="PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf",
        ),
        extract_msforms_quiz100(
            disk_path=disk_map["CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf"],
            material_id="it3180-mat-071",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf",
        ),
        extract_quiz_mai_anh(
            disk_path=disk_map["CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf"],
            material_id="it3180-mat-072",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf",
        ),
        extract_red_text_highlights(
            disk_path=disk_map["PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - giữa kì 20242.pdf"],
            material_id="it3120-mat-029",
            subject_id="it3120",
            rel_path="PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - giữa kì 20242.pdf",
            note="Partial red (0xee0000) text lines in 4-paper midterm compilation. May reflect student emphasis or draft answers — treat as unverified until cross-checked.",
        ),
        extract_red_text_highlights(
            disk_path=disk_map["CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf"],
            material_id="it3180-mat-082",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-1-20191.doc.pdf",
            note="Red (0xff0000) text spans detected in De-1-20191. Inspect whether student-marked answers or exam header highlights — NEVER auto-mark VERIFIED.",
        ),
        extract_red_text_highlights(
            disk_path=disk_map["CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf"],
            material_id="it3180-mat-083",
            subject_id="it3180",
            rel_path="CNPM IT3180/Đề thi/IT3180-NM-CNPM-De-2-20201.pdf",
            note="Red (0xff0000) text spans detected in De-2-20201 (options/text colored red). Treat as unverified community markings until cross-checked with slides.",
        ),
        extract_live_exam_blue_selections(
            disk_path=disk_map["ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf"],
            material_id="it3190-mat-019",
            subject_id="it3190",
            rel_path="ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf",
            note="Ungraded live MOOC exam ('results hidden'). Blue radio dots are ONLY a student's submitted picks, NOT verified answers!",
        ),
        extract_live_exam_blue_selections(
            disk_path=disk_map["ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf"],
            material_id="it3190-mat-020",
            subject_id="it3190",
            rel_path="ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf",
            note="Ungraded live MS Forms midterm capture. Blue radio controls are ONLY a student's picks, NOT verified answers!",
        ),
    ]

    summary = {
        "totalMaterialsInspected": len(materials_out),
        "authoritativeCandidateMaterials": [
            {
                "materialId": m["materialId"],
                "kind": m["detectorKind"],
                "extracted": m.get("extractedWithSelectionCount", 0),
                "expected": m.get("expectedQuestions"),
                "inlineOmrExactMatches": m.get("inlineAndOmrExactMatches"),
                "mismatchCount": len(m.get("mismatches", [])),
            }
            for m in materials_out
            if m["isKeyAuthoritativeCandidate"]
        ],
        "supplementaryNonAuthoritativeMaterials": [
            {
                "materialId": m["materialId"],
                "kind": m["detectorKind"],
                "hint": m["keyAuthorityHint"],
                "count": m.get("totalSelectionsFound", m.get("redLineCount", m.get("selectionCount", 0))),
                "selectedCorrectCount": m.get("selectedCorrectCount"),
            }
            for m in materials_out
            if not m["isKeyAuthoritativeCandidate"]
        ],
    }

    payload = {
        "schemaVersion": "1.0.0",
        "generatedAt": generated_at,
        "verificationPolicy": "Every extracted entry is marked REQUIRES_VISUAL_OR_LOGIC_CROSSCHECK. Only authoritative candidates (AMC Corrected sheets, 100%-scored Moodle/Forms attempts) may feed VERIFIED status after independent logic/slide review.",
        "summary": summary,
        "materials": materials_out,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Quick leak guard
    raw_out = OUT_PATH.read_text("utf-8")
    assert not EMAIL_RE.findall(raw_out), f"Raw email leaked in {OUT_PATH}"

    print("OK wrote", OUT_PATH)
    for m in summary["authoritativeCandidateMaterials"]:
        print("  AUTH:", m)
    for m in summary["supplementaryNonAuthoritativeMaterials"]:
        print("  SUPP:", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
