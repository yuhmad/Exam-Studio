#!/opt/anaconda3/bin/python3
"""
Build verified IT3120 (Phân tích & Thiết kế Hệ thống / OOSAD) exam & question pack.
Outputs (strict ownership):
  - public/packs/it3120/contexts.json
  - public/packs/it3120/questions.json
  - public/packs/it3120/exams.json
  - public/packs/it3120/manifest.json
Additive wide UML symbol-strip PNGs (never overwrites existing 281 PNGs):
  - public/figures/it3120/it3120-fig-m<NN>-p<NN>-s<NN>.png

Single-threaded. Strictly read-only on PTTKHT IT3120/.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image, ImageChops, ImageStat

os.environ["OMP_NUM_THREADS"] = "1"

ROOT = Path.cwd()
PACK_DIR = ROOT / "public" / "packs" / "it3120"
FIG_DIR = ROOT / "public" / "figures" / "it3120"
WORK_DIR = ROOT / ".work" / "it3120"
OCR_DIR = ROOT / ".work" / "ocr"

VERIFIED_AT = "2026-12-08"
VERIFIED_BY = "it3120-extractor"
CONTENT_VERSION = "1.0.0"

# Exact Vietnamese kerning-glue fixes verified on mat-024 (20232) & mat-025 (20241)
VI_GLUE_FIXES: list[tuple[str, str]] = [
    ("vềthứtựgửi", "về thứ tự gửi"),
    ("đểhỗtrợcác", "để hỗ trợ các"),
    ("chủđểtiện", "chủ để tiện"),
    ("hệbộphận", "hệ bộ phận"),
    ("hệkếthừa", "hệ kế thừa"),
    ("hệphụthuộc", "hệ phụ thuộc"),
    ("kếhệthống", "kế hệ thống"),
    ("trảvềdanh", "trả về danh"),
    ("trữdữliệu", "trữ dữ liệu"),
    ("Bộphận", "Bộ phận"),
    ("bộphận", "bộ phận"),
    ("Hệthống", "Hệ thống"),
    ("hệthống", "hệ thống"),
    ("Kếthừa", "Kế thừa"),
    ("kếthừa", "kế thừa"),
    ("Mởrộng", "Mở rộng"),
    ("mởrộng", "mở rộng"),
    ("Phụthuộc", "Phụ thuộc"),
    ("phụthuộc", "phụ thuộc"),
    ("Từtrái", "Từ trái"),
    ("Từtrên", "Từ trên"),
    ("bịtính", "bị tính"),
    ("bộnhớ", "bộ nhớ"),
    ("chủnhư", "chủ như"),
    ("chủthành", "chủ thành"),
    ("cảcác", "cả các"),
    ("dữliệu", "dữ liệu"),
    ("rẽnhánh", "rẽ nhánh"),
    ("sửdụng", "sử dụng"),
    ("sựkiện", "sự kiện"),
    ("thẻhội", "thẻ hội"),
    ("thểlà", "thể là"),
    ("thểtạo", "thể tạo"),
    ("thểđược", "thể được"),
    ("trảhàng", "trả hàng"),
    ("trảvề", "trả về"),
    ("tảkhách", "tả khách"),
    ("tảmột", "tả một"),
    ("tảtrong", "tả trong"),
    ("tảtương", "tả tương"),
    ("tổchức", "tổ chức"),
    ("tửcủa", "tử của"),
    ("Đềbài", "Đề bài"),
    ("đềcập", "đề cập"),
    ("đểbiểu", "để biểu"),
    ("đểtrả", "để trả"),
    ("đểtiện", "để tiện"),
    ("đồgói", "đồ gói"),
    ("đồhoạt", "đồ hoạt"),
    ("đồlớp", "đồ lớp"),
    ("đồmáy", "đồ máy"),
    ("đồnào", "đồ nào"),
    ("đồthành", "đồ thành"),
    ("đồtriển", "đồ triển"),
    ("đồtuần", "đồ tuần"),
    ("đồca", "đồ ca"),
    ("ởtrên", "ở trên"),
    ("ởdưới", "ở dưới"),
    ("ởpha", "ở pha"),
    ("bảo vệvà", "bảo vệ và"),
    ("vệvà", "vệ và"),
    ("bởihai", "bởi hai"),
    ("của1", "của 1"),
    ("dựán", "dự án"),
    ("xửlý", "xử lý"),
    ("kếgiao", "kế giao"),
    ("vềmô", "về mô"),
    ("cơsở", "cơ sở"),
    ("giữa", "giữa"),
    ("chữnhật", "chữ nhật"),
    ("thểhiện", "thể hiện"),
    ("tựlà", "tự là"),
    ("Vụphụ", "Vụ phụ"),
    ("Vụcó", "Vụ có"),
    ("bốtrí", "bố trí"),
    ("hỗtrợ", "hỗ trợ"),
    ("cómặt", "có mặt"),
    ("cóthể", "có thể"),
    ("thứtự", "thứ tự"),
    ("Tựluận", "Tự luận"),
    ("Trảlời", "Trả lời"),
    ("đồđối", "đồ đối"),
    ("độcập", "độc lập"),
    ("đốitượng", "đối tượng"),
    ("Mô tả1", "Mô tả 1"),
    ("mô tả1", "mô tả 1"),
    ("vềsơ", "về sơ"),
    ("của sơ", "của sơ"),
    ("củahệ", "của hệ"),
    ("lệch", "lệch"),
    ("hợp lệ", "hợp lệ"),
    ("chỉdùng", "chỉ dùng"),
    ("chỉmột", "chỉ một"),
    ("chỉra", "chỉ ra"),
    ("mởđầu", "mở đầu"),
    ("mộtđối", "một đối"),
    ("vịtrí", "vị trí"),
    ("biểu đồmáy", "biểu đồ máy"),
    ("biểu đồlớp", "biểu đồ lớp"),
    ("biểu đồtuần", "biểu đồ tuần"),
    ("biểu đồca", "biểu đồ ca"),
    ("biểu đồhoạt", "biểu đồ hoạt"),
    ("biểu đồtriển", "biểu đồ triển"),
    ("biểu đồthành", "biểu đồ thành"),
    ("biểu đồgói", "biểu đồ gói"),
    ("biểu đồđối", "biểu đồ đối"),
    ("Giảsử", "Giả sử "),
    ("cụthể", "cụ thể"),
    ("khảnăng", "khả năng"),
    ("kếđểlưu", "kế để lưu"),
    ("kếđể", "kế để"),
    ("kếsau", "kế sau"),
    ("sốcác", "số các"),
    ("sốđiện", "số điện"),
    ("sốđầu", "số đầu"),
    ("thểviết", "thể viết"),
    ("vềkhách", "về khách"),
    ("dịch vụcó", "dịch vụ có"),
    ("vụcó", "vụ có"),
    ("vẽ(", "vẽ ("),
]


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_vi(s: str) -> str:
    s = nfc(s).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def clean_text(s: str, fix_glue: bool = False) -> str:
    s = nfc(s)
    # Remove invisible zero-width & FontAwesome PUA icons
    s = re.sub(r"[\u200b\u200c\u200d\ufeff\u00ad]", "", s)
    s = re.sub(r"[\ue000-\uf8ff]", "", s)
    s = s.replace("\u00a0", " ")
    if fix_glue:
        # Handle glued "bộnhớD. Các" before normal fixes
        s = re.sub(r"(bộnhớ)(D\.)", r"\1 \2", s)
        for bad, good in VI_GLUE_FIXES:
            if bad in s:
                s = s.replace(bad, good)
        # Also catch any residual space missing before standalone number after accented vowel (e.g. "mô tả1")
        s = re.sub(r"([àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹ])(\d)", r"\1 \2", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def norm_key(s: str) -> str:
    s = strip_vi(clean_text(s, fix_glue=True)).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def sanitize_no_pii(s: str) -> str:
    # Defensive scrub against accidental email/phone/MSSV/LMS query params
    s = re.sub(r"\b[A-Za-z0-9._%+-]+@(?:sis\.|soict\.)?hust\.edu\.vn\b", "[REDACTED]", s, flags=re.I)
    s = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[REDACTED]", s)
    s = re.sub(r"(?:https?://)?(?:bangoc\.bk|blearning\.hust\.edu\.vn|soict\.daotao\.ai)/\S+", "", s, flags=re.I)
    s = re.sub(r"\b20(?:1[5-9]|2[0-6])\d{4}\b", lambda m: "[REDACTED]" if "mssv" in s.lower() else m.group(0), s)
    return re.sub(r"[ \t]{2,}", " ", s).strip()


def needs_disable_shuffle(options: list[dict[str, Any]], stem: str, has_combined_strip: bool = False, qtype: str = "single_choice") -> bool:
    if qtype == "true_false" or has_combined_strip:
        return True
    pos_pats = (
        r"\btat ca\b",
        r"\bca\s+(?:hai|ba|bon|2|3|4)\b",
        r"\bca\s+[a-d]\s*(?:,|va|&)\s*[a-d]\b",
        r"\b[a-d]\s*(?:,|va)\s*[a-d]\s*(?:deu\s+)?(?:dung|sai)\b",
        r"\bdap an (?:tren|con lai|khac)\b",
        r"\bphuong an (?:tren|con lai|khac)\b",
        r"\bkhong co (?:dap an|phuong an|cau tra loi|y) nao\b",
        r"\bda duoc liet ke\b",
        r"\bduoc liet ke o tren\b",
        r"\bnhung (?:cau|y|muc) tren\b",
        r"\bcac (?:cau|y|muc) tren\b",
        r"\bhinh [a-d] trong so do\b",
        r"\ball of the above\b",
        r"\bnone of the above\b",
        r"\bboth [a-d] and [a-d]\b",
    )
    for o in options:
        nt = norm_key(o["text"])
        if any(re.search(p, nt) for p in pos_pats):
            return True
    return False


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def trim_white_border(img: Image.Image, pad: int = 6) -> Image.Image:
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg).point(lambda x: 255 if x > 10 else 0)
    bbox = diff.getbbox()
    if not bbox:
        return rgb
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(rgb.width, bbox[2] + pad)
    y1 = min(rgb.height, bbox[3] + pad)
    if (x1 - x0) < 16 or (y1 - y0) < 12:
        return rgb
    return rgb.crop((x0, y0, x1, y1))


def load_figure_registry(catalog_by_id: dict[str, dict[str, Any]]) -> dict[tuple[str, int], list[dict[str, Any]]]:
    """
    Build lookup (materialId, page) -> list of figure entries with rectPt, id, src, width, height, sha256, diagramType.
    Also extracts additive wide horizontal UML symbol strips / arrow options (<60px tall, nat_w >= 85, nat_h >= 18)
    as `it3120-fig-m<NN>-p<NN>-s<NN>.png` without modifying any of the 281 existing PNGs.
    """
    uml = json.loads((WORK_DIR / "uml-and-figures.json").read_text(encoding="utf-8"))
    by_mat_page: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    sha_to_existing: dict[str, dict[str, Any]] = {}

    for fig in uml["figures"]:
        meta = {
            "id": fig["figureId"],
            "src": fig["publicPath"],
            "width": fig["width"],
            "height": fig["height"],
            "sha256": fig["sha256"],
            "diagramType": fig.get("diagramType", "uml"),
            "isStrip": False,
        }
        sha_to_existing[fig["sha256"]] = meta
        for occ in fig.get("occurrences", []):
            key = (occ["materialId"], int(occ["page"]))
            by_mat_page[key].append({**meta, "rectPt": occ["rectPt"], "xref": occ.get("xref")})

    # Additive wide horizontal UML symbol strips / arrow options (nat_h < 60, skipped by >=100x60 initial pass)
    strip_targets = (
        "it3120-mat-024",
        "it3120-mat-025",
        "it3120-mat-026",
        "it3120-mat-036",
        "it3120-mat-022",
        "it3120-mat-032",
        "it3120-mat-034",
        "it3120-mat-035",
    )
    added_strips = 0
    for mid in strip_targets:
        short = f"m{int(mid.split('-')[-1]):02d}"
        doc = fitz.open(catalog_by_id[mid]["rawPath"])
        for pnum, pg in enumerate(doc, 1):
            existing_rects = [fitz.Rect(e["rectPt"]) for e in by_mat_page[(mid, pnum)]]
            seen_slots: set[tuple[int, int, int, int]] = set()
            seq = 0
            for im in pg.get_images(full=True):
                xref, smask, nw, nh = im[0], im[1], im[2], im[3]
                # Only capture missed strips/arrows: height < 60 (or width < 100), exclude tiny square UI avatars (97x96, 90x89)
                if nw >= 100 and nh >= 60:
                    continue
                if nw < 105 or nh < 18 or nh >= 60:
                    continue
                for r in pg.get_image_rects(xref):
                    if r.is_empty or r.width < 45 or r.height < 10:
                        continue
                    # Skip top/bottom headers/footers & Moodle avatars
                    if r.y1 < 35 and r.width < 120:
                        continue
                    slot = (int(round(r.x0)), int(round(r.y0)), int(round(r.x1)), int(round(r.y1)))
                    if slot in seen_slots:
                        continue
                    seen_slots.add(slot)
                    if any(not (r & er).is_empty and ((r & er).width * (r & er).height) / max(1.0, r.width * r.height) > 0.6 for er in existing_rects):
                        continue
                    scale = min(3.0, 1400.0 / max(1.0, r.width))
                    pix = pg.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=r, alpha=False, annots=False)
                    pil = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    trimmed = trim_white_border(pil, pad=6)
                    st = ImageStat.Stat(trimmed)
                    if max(st.stddev) < 4.0 or trimmed.width < 40 or trimmed.height < 14:
                        continue
                    buf = io.BytesIO()
                    trimmed.save(buf, format="PNG", compress_level=6)
                    raw = buf.getvalue()
                    fsha = sha256_bytes(raw)
                    is_wide_4opt = (r.width >= 340 and r.height <= 90)
                    if fsha in sha_to_existing:
                        ex = sha_to_existing[fsha]
                        by_mat_page[(mid, pnum)].append({
                            **ex,
                            "rectPt": [round(v, 1) for v in r],
                            "xref": xref,
                            "isStrip": is_wide_4opt,
                        })
                        continue
                    seq += 1
                    fig_id = f"it3120-fig-{short}-p{pnum:02d}-s{seq:02d}"
                    dest = FIG_DIR / f"{fig_id}.png"
                    dest.write_bytes(raw)
                    added_strips += 1
                    meta = {
                        "id": fig_id,
                        "src": f"/figures/it3120/{fig_id}.png",
                        "width": trimmed.width,
                        "height": trimmed.height,
                        "sha256": fsha,
                        "diagramType": "uml-strip" if is_wide_4opt else "uml-arrow-option",
                        "isStrip": is_wide_4opt,
                    }
                    sha_to_existing[fsha] = meta
                    by_mat_page[(mid, pnum)].append({
                        **meta,
                        "rectPt": [round(v, 1) for v in r],
                        "xref": xref,
                    })
        doc.close()

    # Sort each page's figures top-to-bottom, left-to-right
    for k in by_mat_page:
        by_mat_page[k].sort(key=lambda f: (f["rectPt"][1], f["rectPt"][0]))
    print(f"[FIGURES] Registry ready. Additive UML strip/arrow PNGs written: {added_strips}")
    return by_mat_page


def make_figure_ref(
    fig: dict[str, Any],
    material_id: str,
    page: int,
    qnum: str,
    role: str = "stem",
    opt_label: str | None = None,
) -> dict[str, Any]:
    dtype_vi = {
        "use-case": "biểu đồ ca sử dụng (Use Case)",
        "class": "biểu đồ lớp / đối tượng (Class/Object)",
        "sequence": "biểu đồ tuần tự (Sequence / SSD)",
        "communication": "biểu đồ giao tiếp (Communication)",
        "activity": "biểu đồ hoạt động (Activity)",
        "state": "biểu đồ máy trạng thái (State Machine)",
        "component": "biểu đồ thành phần (Component)",
        "deployment": "biểu đồ triển khai (Deployment)",
        "package": "biểu đồ gói (Package)",
        "erd-rdbms": "sơ đồ ánh xạ lớp sang CSDL quan hệ",
        "architecture": "sơ đồ kiến trúc hệ thống",
        "ui-wireframe": "sơ đồ giao diện / điều hướng người dùng",
        "uml-strip": "dãy hình phương án A, B, C, D ký pháp UML",
        "uml-arrow-option": "ký hiệu mũi tên / quan hệ UML",
        "uml-option": "hình minh họa ký pháp UML",
    }
    base_type = fig.get("diagramType", "").replace("-option", "")
    desc = dtype_vi.get(base_type, "sơ đồ / ký pháp UML gốc từ đề thi")
    if role == "option" and opt_label:
        alt = f"Hình minh họa phương án {opt_label} ({desc}) — Câu {qnum}"
        caption = f"Phương án minh họa ({desc})"
    elif role == "strip":
        alt = f"Dãy 4 hình lựa chọn A, B, C, D ({desc}) — Câu {qnum}"
        caption = f"Quan sát 4 hình A, B, C, D trong sơ đồ gốc (Câu {qnum})"
    else:
        alt = f"Hình đề bài ({desc}) — Câu {qnum}"
        caption = f"Sơ đồ đề bài gốc — Câu {qnum}"
    return {
        "id": fig["id"],
        "src": fig["src"],
        "alt": alt,
        "caption": caption,
        "kind": "UML_DIAGRAM" if base_type != "diagram-other" else "ORIGINAL_CROP",
        "isDerivative": False,
        "sourceRef": {
            "materialId": material_id,
            "pdfPage": page,
            "originalQuestionNumber": f"Câu {qnum}",
            "evidenceType": "DIAGRAM",
        },
        "hasOriginalAnswerMarkings": False,
        "width": int(fig["width"]),
        "height": int(fig["height"]),
    }


# ---------------------------------------------------------------------------
# Topic & Chapter Classification aligned 100% with public/packs/it3120/chapters.json
# ---------------------------------------------------------------------------

TOPIC_GUIDE: dict[str, dict[str, Any]] = {
    "it3120-tp-system-sdlc": {
        "chapterId": "it3120-ch-01",
        "slideRef": ("it3120-mat-002", 14, "Slide l01 — Tổng quan HTTT & SDLC"),
        "nameVi": "Hệ thống thông tin & Mô hình phát triển SDLC",
        "rule": "SDLC gồm các pha chính: Lập kế hoạch (Planning), Phân tích (Analysis), Thiết kế (Design) và Thực thi/Triển khai (Implementation). Waterfall phù hợp khi yêu cầu rõ ràng, ổn định; Prototyping/Iterative/Agile phù hợp khi yêu cầu thay đổi.",
        "pitfall": "Dễ nhầm đầu ra giữa pha Phân tích (đặc tả hệ thống/cần làm gì — WHAT) và pha Thiết kế (kiến trúc & chi tiết kỹ thuật/làm như thế nào — HOW).",
        "hint1": "Xác định câu hỏi thuộc nhóm khái niệm nền tảng về hệ thống thông tin hay mô hình vòng đời phát triển (SDLC).",
        "hint2": "Đối chiếu 4 pha cơ bản của SDLC (Lập kế hoạch → Phân tích → Thiết kế → Thực thi) và ưu/nhược điểm của Waterfall, Prototyping, V-model, Iterative (Slide l01).",
        "hint3": "Loại trừ các phương án gắn nhầm hoạt động/sản phẩm sang sai pha phát triển hoặc ngược đặc trưng mô hình.",
    },
    "it3120-tp-rup-uml-overview": {
        "chapterId": "it3120-ch-01",
        "slideRef": ("it3120-mat-002", 34, "Slide l01 — Tiến trình hợp nhất (UP/RUP) & UML 2.0"),
        "nameVi": "Tiến trình hợp nhất UP/RUP & Phân loại biểu đồ UML",
        "rule": "Tiến trình hợp nhất (UP/RUP) có 4 pha theo thời gian: Khởi đầu (Inception), Đặc tả/Tinh chế (Elaboration), Xây dựng/Thực thi (Construction), Chuyển giao (Transition); mỗi vòng lặp đều có thể thực hiện nhiều luồng công việc (Yêu cầu, Phân tích, Thiết kế, Thực thi, Kiểm thử). UML chia làm 2 nhóm chính: Cấu trúc (Class, Object, Package, Component, Deployment) và Hành vi (Use Case, Activity, State Machine, Sequence, Communication).",
        "pitfall": "Rất hay nhầm tên *luồng công việc* (Yêu cầu, Thiết kế, Kiểm thử) với tên *4 pha* của UP/RUP, hoặc nhầm biểu đồ Hành vi với biểu đồ Cấu trúc.",
        "hint1": "Phân biệt rõ tiến trình hợp nhất (UP/RUP: 4 pha, phát triển lặp & tăng dần, dẫn dắt bởi ca sử dụng, trọng tâm kiến trúc) và hai nhóm biểu đồ UML.",
        "hint2": "Nhớ 4 pha UP/RUP: Khởi đầu – Đặc tả – Xây dựng/Thực thi – Chuyển giao; nhóm Cấu trúc mô tả thành phần tĩnh, nhóm Hành vi mô tả luồng động/tương tác (Slide l01).",
        "hint3": "Loại trừ các tên luồng công việc (discipline) nếu đề hỏi tên pha, hoặc đối chiếu tính tĩnh/động của từng loại biểu đồ UML.",
    },
    "it3120-tp-feasibility-planning": {
        "chapterId": "it3120-ch-02",
        "slideRef": ("it3120-mat-003", 7, "Slide l02 — Phân tích khả thi & Lập kế hoạch"),
        "nameVi": "Phân tích khả thi (Kỹ thuật, Kinh tế, Tổ chức) & Lập kế hoạch",
        "rule": "Phân tích khả thi đánh giá 3 khía cạnh: Kỹ thuật (có xây dựng được không), Kinh tế (ROI, BEP, NPV, dòng tiền — có sinh lời không) và Tổ chức (người dùng/tổ chức có chấp nhận vận hành không).",
        "pitfall": "Dễ nhầm giữa yếu tố khả thi tổ chức/vận hành với khả thi kỹ thuật, hoặc nhầm cách xử lý rủi ro/nhân sự (định luật Brooks: thêm nhân sự trễ không rút ngắn tương ứng thời gian).",
        "hint1": "Xác định xem câu hỏi đang xét khía cạnh khả thi nào (kỹ thuật, kinh tế, tổ chức) hay hoạt động quản lý/lập kế hoạch dự án.",
        "hint2": "Ôn lại các chỉ số khả thi kinh tế (ROI, NPV, điểm hòa vốn BEP) và nhiệm vụ của pha Lập kế hoạch trong Slide l02.",
        "hint3": "Loại bỏ các phương án thuộc pha thiết kế chi tiết hoặc không trực tiếp giải quyết vấn đề khả thi/tiến độ được nêu.",
    },
    "it3120-tp-req-classification": {
        "chapterId": "it3120-ch-03",
        "slideRef": ("it3120-mat-004", 6, "Slide l03 — Phân loại yêu cầu (Chức năng, Phi chức năng, FURPS+)"),
        "nameVi": "Phân loại yêu cầu (Chức năng vs Phi chức năng / FURPS+ / BABOK)",
        "rule": "Yêu cầu chức năng (Functional) mô tả công việc/dịch vụ hệ thống PHẢI LÀM hỗ trợ tác nghiệp người dùng (lọc, tìm kiếm, đặt hàng, thanh toán). Yêu cầu phi chức năng (Non-functional — URPS trong FURPS+: Usability, Reliability, Performance, Supportability, bảo mật, sao lưu, giao diện, thiết bị) mô tả chất lượng/ràng buộc vận hành.",
        "pitfall": "Dễ nhầm ràng buộc giao diện/thiết bị/cỡ chữ/tốc độ/bảo mật là yêu cầu chức năng.",
        "hint1": "Tự hỏi từng phương án mô tả *hành vi nghiệp vụ hệ thống thực hiện* (chức năng) hay *thuộc tính chất lượng / ràng buộc* (phi chức năng).",
        "hint2": "Đối chiếu phân loại FURPS+ (Functionality, Usability, Reliability, Performance, Supportability) và BABOK 3.0 trong Slide l03.",
        "hint3": "Các tiêu chí như cỡ chữ, thiết bị di động, thời gian phản hồi, sao lưu, bảo mật là phi chức năng; các thao tác nghiệp vụ cụ thể là chức năng.",
    },
    "it3120-tp-req-engineering": {
        "chapterId": "it3120-ch-03",
        "slideRef": ("it3120-mat-004", 10, "Slide l03 — Kỹ nghệ yêu cầu (Thu thập, Phân tích, Đặc tả, Thẩm định)"),
        "nameVi": "Quy trình kỹ nghệ yêu cầu & Thu thập yêu cầu",
        "rule": "Kỹ nghệ yêu cầu gồm thu thập (phỏng vấn, JAD, bảng hỏi/khảo sát, quan sát, phân tích tài liệu), phân tích, đặc tả (SRS) và thẩm định (tính đúng đắn, nhất quán, đầy đủ, kiểm chứng được, khả thi).",
        "pitfall": "Nhầm ưu/nhược điểm giữa phỏng vấn (sâu, ít người), bảng hỏi (rộng, khó đào sâu) và quan sát (biết quy trình thực tế).",
        "hint1": "Xác định bước trong quy trình kỹ nghệ yêu cầu hoặc kỹ thuật thu thập yêu cầu phù hợp với ngữ cảnh đề bài.",
        "hint2": "Ôn lại các câu hỏi 5W1H khi tìm hiểu yêu cầu, đặc trưng các kỹ thuật thu thập và tiêu chuẩn chất lượng SRS trong Slide l03.",
        "hint3": "Loại trừ các phương án sai mục đích của kỹ thuật thu thập hoặc không thuộc phạm vi phân tích yêu cầu.",
    },
    "it3120-tp-activity-diagram": {
        "chapterId": "it3120-ch-04",
        "slideRef": ("it3120-mat-005", 13, "Slide l04 — Mô hình hóa nghiệp vụ & Biểu đồ hoạt động"),
        "nameVi": "Mô hình hóa nghiệp vụ & Biểu đồ hoạt động (Activity Diagram)",
        "rule": "Biểu đồ hoạt động (Activity) mô hình hóa luồng công việc/nghiệp vụ: nút bắt đầu (tròn đặc), kết thúc (tròn đặc có viền), hành động (chữ nhật bo góc), rẽ nhánh/hợp nhất (hình thoi Decision/Merge — có điều kiện guard), phân tách/đồng bộ song song (thanh đậm Fork/Join), phân làn trách nhiệm (Swimlane/Partition).",
        "pitfall": "Hay nhầm thanh Fork/Join (song song đồng thời) với hình thoi Decision/Merge (chọn 1 nhánh theo điều kiện), hoặc nhầm Activity Final với Flow Final.",
        "hint1": "Quan sát kỹ các nút điều khiển luồng (hành động, rẽ nhánh, song song, làn bơi) trên biểu đồ hoạt động.",
        "hint2": "Nhớ ký pháp UML Activity: hình thoi = rẽ nhánh/hợp nhất điều kiện; thanh ngang/dọc đậm = fork/join song song; swimlane = phân vai trách nhiệm (Slide l04).",
        "hint3": "Kiểm tra điều kiện guard, hướng mũi tên luồng điều khiển và vị trí kết thúc để loại trừ phát biểu sai.",
    },
    "it3120-tp-use-case": {
        "chapterId": "it3120-ch-04",
        "slideRef": ("it3120-mat-005", 24, "Slide l04 — Biểu đồ & Đặc tả ca sử dụng (Use Case)"),
        "nameVi": "Đặc tả & Biểu đồ ca sử dụng (Use Case Diagram)",
        "rule": "Ca sử dụng (hình oval) mang lại giá trị nghiệp vụ trọn vẹn cho Tác nhân (actor — hình người que hoặc `<<actor>>`, nằm NGOÀI ranh giới hệ thống). Ba quan hệ chuẩn giữa các UC: `<<include>>` (mũi tên nét đứt từ UC cơ sở → UC bắt buộc dùng chung), `<<extend>>` (mũi tên nét đứt từ UC mở rộng → UC cơ sở, tùy chọn/có điều kiện), và Generalization (kế thừa, mũi tên tam giác rỗng nét liền). Không có quan hệ Aggregation/Composition trong biểu đồ UC.",
        "pitfall": "Cực kỳ dễ đảo ngược chiều mũi tên `<<include>>` vs `<<extend>>`, hoặc chọn thao tác quá nhỏ (như 'nhập mật khẩu', 'nhập số lượng') làm một ca sử dụng độc lập.",
        "hint1": "Nhớ quy tắc cốt lõi của Use Case: tác nhân ở ngoài hệ thống, ca sử dụng (oval) phải đem lại giá trị nghiệp vụ hoàn chỉnh.",
        "hint2": "Kiểm tra chiều mũi tên: `base --<<include>>--> included` (bắt buộc) ngược chiều với `extension --<<extend>>--> base` (tùy chọn); kế thừa dùng mũi tên tam giác rỗng (Slide l04).",
        "hint3": "Loại bỏ các quan hệ chỉ thuộc biểu đồ lớp (kết tập/hợp thành) hoặc các bước nhập liệu quá vụn vặt không tạo giá trị trọn vẹn.",
    },
    "it3120-tp-oo-fundamentals": {
        "chapterId": "it3120-ch-05",
        "slideRef": ("it3120-mat-006", 5, "Slide l05 — Lớp, Đối tượng, Thuộc tính & Thao tác"),
        "nameVi": "Đối tượng, Lớp, Thuộc tính, Thao tác & Giao diện",
        "rule": "Lớp biểu diễn bằng hình chữ nhật 3 ngăn (Tên lớp / Thuộc tính / Thao tác). Đối tượng (bản thực) có tên `tenDoiTuong : TenLop` được gạch chân. Tầm vực (visibility): `+` public, `-` private, `#` protected, `~` package. Thuộc tính dẫn xuất có dấu `/`, lớp trừu tượng in nghiêng hoặc `<<abstract>>`. Thông điệp là cơ chế giao tiếp giữa đối tượng, KHÔNG phải đối tượng.",
        "pitfall": "Nhầm ký hiệu lớp/đối tượng (hình chữ nhật vuông góc) với trạng thái/hoạt động (chữ nhật bo góc), hoặc nhầm thiếu dấu gạch chân của đối tượng.",
        "hint1": "Kiểm tra các nguyên lý hướng đối tượng (đóng gói, trừu tượng, kế thừa, đa hình) và ký pháp chuẩn UML cho lớp/đối tượng.",
        "hint2": "Lớp = hình chữ nhật 3 ngăn; đối tượng = `tên : Lớp` gạch chân; visibility `+` public, `-` private, `#` protected, `~` package (Slide l05).",
        "hint3": "Chú ý phân biệt giá trị thuộc tính hợp lệ của bản thực (Object Diagram) với ràng buộc/bội số trên lớp (Class Diagram).",
    },
    "it3120-tp-class-relationships": {
        "chapterId": "it3120-ch-05",
        "slideRef": ("it3120-mat-006", 16, "Slide l05 — Các mối quan hệ giữa các lớp trong UML"),
        "nameVi": "Quan hệ lớp (Association, Aggregation, Composition, Generalization, Dependency)",
        "rule": "Liên kết (Association: nét liền); Kế thừa/Tổng quát hóa (Generalization: nét liền + tam giác rỗng chỉ về lớp cha); Thực thi giao diện (Realization: nét đứt + tam giác rỗng); Phụ thuộc (Dependency: nét đứt + mũi tên mở); Kết tập (Aggregation: hình thoi rỗng ở đầu tổng thể — phần tử có thể tồn tại độc lập); Hợp thành (Composition: hình thoi ĐẶC ở đầu tổng thể — phần tử thuộc duy nhất 1 tổng thể, cùng sinh cùng diệt). Bội số ghi sát đầu đối diện (1..*, 0..1, *).",
        "pitfall": "Hay đặt ngược đầu hình thoi (phải đặt ở phía *tổng thể*, không phải bộ phận), nhầm thoi rỗng (Aggregation) với thoi đặc (Composition), hoặc nhầm vị trí bội số.",
        "hint1": "Xác định bản chất ngữ nghĩa của quan hệ: 'là một' (is-a), 'có/chứa một phần' (part-of độc lập hay phụ thuộc sống còn), hay 'sử dụng tạm thời' (dependency).",
        "hint2": "Nhớ ký pháp: Kế thừa = tam giác rỗng nét liền; Phụ thuộc = mũi tên mở nét đứt; Aggregation = thoi rỗng; Composition = thoi đặc đặt ở phía lớp tổng thể (Slide l05).",
        "hint3": "Với bài bội số (multiplicity), đọc theo chiều '1 thể hiện bên trái liên kết với bao nhiêu thể hiện bên phải' và kiểm tra đúng vị trí đặt số.",
    },
    "it3120-tp-bce-analysis": {
        "chapterId": "it3120-ch-06",
        "slideRef": ("it3120-mat-007", 7, "Slide l06 — Phân tích cấu trúc UC: Mô hình BCE"),
        "nameVi": "Phân tích cấu trúc UC: Mô hình BCE (Boundary–Control–Entity)",
        "rule": "Mô hình BCE chia lớp phân tích thành 3 loại: `<<boundary>>` (lớp biên — giao tiếp với tác nhân/hệ thống ngoài), `<<control>>` (lớp điều khiển — điều phối luồng xử lý của UC), và `<<entity>>` (lớp thực thể — lưu trữ dữ liệu nghiệp vụ bền vững). Quy tắc giao tiếp chuẩn: Actor chỉ giao tiếp với Boundary; Entity không gọi trực tiếp Boundary.",
        "pitfall": "Nhầm lớp thực thể (`<<entity>>`) với lớp điều khiển (`<<control>>`), hoặc cho Actor tương tác thẳng vào Entity.",
        "hint1": "Phân loại vai trò của lớp trong phân tích ca sử dụng: giao tiếp bên ngoài, điều phối nghiệp vụ, hay lưu giữ dữ liệu lâu dài.",
        "hint2": "Nhớ 3 stereotype của BCE: Boundary (biên/giao diện), Control (điều khiển luồng), Entity (thực thể dữ liệu) cùng quy tắc Actor → Boundary → Control → Entity (Slide l06).",
        "hint3": "Loại trừ các lớp mang trách nhiệm lẫn lộn hoặc vi phạm luật tương tác chuẩn của mô hình BCE.",
    },
    "it3120-tp-interaction-diagrams": {
        "chapterId": "it3120-ch-06",
        "slideRef": ("it3120-mat-007", 29, "Slide l06 — Biểu đồ tuần tự (Sequence / SSD) & Giao tiếp (Communication)"),
        "nameVi": "Biểu đồ tuần tự (Sequence / SSD) & Giao tiếp (Communication)",
        "rule": "Sequence Diagram (và SSD — coi hệ thống là hộp đen) thể hiện thứ tự thời gian **từ trên xuống dưới**; thông điệp đồng bộ (nét liền, đầu đặc), bất đồng bộ (nét liền, đầu mở), trả về (nét đứt — không yêu cầu đối tượng nhận thực hiện thêm tác vụ), tạo (`<<create>>`), hủy (dấu `X` cuối lifeline). Khung kết hợp: `alt` (rẽ nhánh), `opt` (tùy chọn), `loop` (lặp), `par` (song song). Communication Diagram nhấn mạnh liên kết cấu trúc giữa các đối tượng và đánh số thứ tự thông điệp (`1:`, `1.1:`, `2:`).",
        "pitfall": "Nhầm thứ tự thời gian (từ trên xuống, KHÔNG phải trái sang phải), nhầm thông điệp trả về (nét đứt) với thông điệp gọi (nét liền), hoặc đưa ca sử dụng vào làm phần tử của Sequence Diagram.",
        "hint1": "Phân biệt biểu đồ tuần tự (Sequence/SSD: nhấn mạnh trục thời gian) với biểu đồ giao tiếp (Communication: nhấn mạnh liên kết & số thứ tự).",
        "hint2": "Kiểm tra trục thời gian (trên → dưới), ký pháp mũi tên thông điệp (đồng bộ / bất đồng bộ / trả về / dấu X hủy) và khung `alt`/`opt`/`loop`/`par` (Slide l06).",
        "hint3": "Trong SSD, hệ thống được coi là hộp đen — chỉ chứa Tác nhân, `:Hệ thống` và các thông điệp/hệ quả qua lại giữa chúng.",
    },
    "it3120-tp-state-machine": {
        "chapterId": "it3120-ch-06",
        "slideRef": ("it3120-mat-008", 4, "Slide l06.1 — Phân tích ứng xử & Biểu đồ máy trạng thái"),
        "nameVi": "Biểu đồ máy trạng thái (State Machine Diagram)",
        "rule": "Biểu đồ máy trạng thái mô tả vòng đời của 1 đối tượng qua các trạng thái (hình chữ nhật bo góc) và dịch chuyển (`event [guard] / action`). Phân loại sự kiện: ngoại (từ tác nhân ngoài), nội/trạng thái (phát sinh trong hệ thống như hết hàng), thời gian (`after`/`when`, ví dụ đến sinh nhật). Hành động nội tại: `entry/`, `do/`, `exit/`. Trạng thái kết hợp có thể chứa các vùng đồng thời (orthogonal regions).",
        "pitfall": "Nhầm sự kiện thời gian với sự kiện nội/ngoại, hoặc nhầm thứ tự `event [guard] / action` trên mũi tên chuyển trạng thái.",
        "hint1": "Xác định ký pháp trạng thái/dịch chuyển hoặc loại sự kiện kích hoạt (ngoại, nội, thời gian, gọi, tín hiệu).",
        "hint2": "Cú pháp nhãn chuyển trạng thái chuẩn UML: `sự_kiện [điều_kiện_bảo_vệ] / hành_động`; trạng thái là hình chữ nhật bo góc, điều kiện rẽ nhánh là hình thoi (Slide l06.1).",
        "hint3": "Lần theo trạng thái ban đầu (chấm tròn đặc) và kiểm tra từng điều kiện `[guard]` để loại bỏ nhận xét sai.",
    },
    "it3120-tp-arch-views-patterns": {
        "chapterId": "it3120-ch-07",
        "slideRef": ("it3120-mat-009", 8, "Slide l07 — Kiến trúc 4+1, Biểu đồ gói & Mẫu kiến trúc"),
        "nameVi": "Mô hình 4+1, Biểu đồ gói (Package) & Mẫu kiến trúc",
        "rule": "Kiến trúc 4+1 gồm: Góc nhìn Ca sử dụng (+1), Logic, Thực hiện (Implementation), Triển khai (Deployment) và Tiến trình (Process). Biểu đồ gói (hình thư mục) dùng mũi tên nét đứt biểu diễn phụ thuộc (`A ---> B`: A phụ thuộc B; nếu B đổi thì A có thể phải đổi). Kiến trúc phân tầng (Layered) giúp nới lỏng phụ thuộc (tầng nghiệp vụ phụ thuộc tầng nền tảng, ngược lại tầng nền tảng KHÔNG phụ thuộc tầng nghiệp vụ). Trong Client–Server (2/3/4-tier): trình diễn thường ở máy khách, lưu trữ dữ liệu ở máy chủ.",
        "pitfall": "Đảo ngược chiều phụ thuộc giữa hai gói/tầng (`A ---> B` không kéo theo `B ---> A`), hoặc nhầm 4+1 views với tên nhóm biểu đồ UML.",
        "hint1": "Liên hệ tới mô hình kiến trúc 4+1, ký pháp gói (package), chiều mũi tên phụ thuộc hoặc phân bổ thành phần Client–Server / phân tầng.",
        "hint2": "Nhớ: `A ---> B` nghĩa là A phụ thuộc vào B; tầng trình diễn nằm phía client, tầng lưu trữ dữ liệu thường tập trung ở server để bảo vệ & quản lý (Slide l07).",
        "hint3": "Kiểm tra tính ổn định và chiều phụ thuộc một chiều trong kiến trúc phân tầng để loại phương án ngược chiều.",
    },
    "it3120-tp-component-deployment": {
        "chapterId": "it3120-ch-07",
        "slideRef": ("it3120-mat-009", 28, "Slide l07 — Biểu đồ thành phần & Biểu đồ triển khai"),
        "nameVi": "Biểu đồ thành phần (Component) & Triển khai (Deployment)",
        "rule": "Biểu đồ thành phần (Component Diagram — góc nhìn thực hiện) dùng hình chữ nhật có biểu tượng component / `<<component>>`, giao diện cung cấp (lollipop — hình tròn) và yêu cầu (socket — bán nguyệt). Biểu đồ triển khai (Deployment Diagram — góc nhìn vật lý) dùng **hình hộp 3D (Node)** biểu diễn thiết bị tính toán (`<<device>>`) / môi trường thực thi (`<<executionEnvironment>>`) và liên kết truyền thông (HTTP/HTTPS/TCP).",
        "pitfall": "Nhầm ký hiệu Node (hình hộp 3D trong Deployment) với Package (hình thư mục) hoặc Component (hình chữ nhật có tab nhỏ).",
        "hint1": "Phân biệt rõ góc nhìn thực hiện (Component: phần mềm/module) và góc nhìn triển khai (Deployment: phần cứng/node 3D/giao thức mạng).",
        "hint2": "Node/thiết bị tính toán = hình khối hộp 3D; Component = hình chữ nhật có ký hiệu thành phần hoặc `<<component>>` (Slide l07).",
        "hint3": "Đối chiếu ký hiệu giao diện cung cấp (tròn) vs yêu cầu (bán nguyệt) và đường truyền kết nối giữa các node.",
    },
    "it3120-tp-design-principles": {
        "chapterId": "it3120-ch-08",
        "slideRef": ("it3120-mat-010", 14, "Slide l08 — Nguyên lý thiết kế (Cohesion, Coupling, SOLID)"),
        "nameVi": "Nguyên lý thiết kế (SOLID, Cohesion, Coupling)",
        "rule": "Thiết kế tốt hướng tới **High Cohesion** (gắn kết cao — tốt nhất là gắn kết chức năng *Functional Cohesion*, kém nhất là *Coincidental*) và **Low Coupling** (ghép nối lỏng). Nguyên lý SOLID: SRP (1 lớp chỉ có 1 trách nhiệm/lý do thay đổi), OCP (mở để mở rộng, đóng để sửa đổi), LSP (lớp con thay thế được lớp cha), ISP (tách giao diện nhỏ chuyên biệt), DIP (phụ thuộc vào trừu tượng). Mục tiêu dễ mở rộng thường đánh đổi với tối ưu bộ nhớ/tốc độ xử lý.",
        "pitfall": "Hay đảo ngược High Cohesion / Low Coupling, hoặc nhầm thứ bậc các mức Cohesion (Functional > Sequential > Communicational > Procedural > Temporal > Logical > Coincidental).",
        "hint1": "Nhớ kim chỉ nam của thiết kế phần mềm: High Cohesion, Low Coupling và 5 nguyên lý SOLID.",
        "hint2": "Kiểm tra xem lớp/phương thức trong đề có gánh nhiều trách nhiệm khác lĩnh vực (vi phạm SRP) hay đang hỏi mức gắn kết/đánh đổi thiết kế (Slide l08).",
        "hint3": "Loại trừ các phương án khuyến khích ghép nối chặt hoặc gom nhiều vai trò không liên quan vào một lớp.",
    },
    "it3120-tp-subsystem-patterns": {
        "chapterId": "it3120-ch-08",
        "slideRef": ("it3120-mat-010", 28, "Slide l08 — Hệ thống con & Mẫu thiết kế (GoF)"),
        "nameVi": "Hệ thống con (Subsystem) & Mẫu thiết kế (Design Patterns)",
        "rule": "Hệ thống con đóng gói một nhóm lớp qua giao diện rõ ràng. Các mẫu thiết kế GoF gồm 3 nhóm: Khởi tạo (Creational: Singleton, Factory), Cấu trúc (Structural: Adapter, Facade, Proxy, Decorator), Hành vi (Behavioral: Observer, Strategy, Command, State).",
        "pitfall": "Nhầm Proxy (kiểm soát truy cập cùng giao diện) với Adapter (chuyển đổi giao diện) hay Decorator (bổ sung trách nhiệm động).",
        "hint1": "Xác định bài toán thiết kế cần giải quyết: tạo đối tượng, tổ chức cấu trúc/giao diện, hay điều phối hành vi động.",
        "hint2": "Ôn vai trò của Subsystem (Proxy/Facade) và các mẫu GoF cơ bản trong Slide l08.",
        "hint3": "Đối chiếu mục đích cốt lõi của từng mẫu để loại phương án khác nhóm.",
    },
    "it3120-tp-ui-design": {
        "chapterId": "it3120-ch-09",
        "slideRef": ("it3120-mat-011", 9, "Slide l09 — Thiết kế giao diện người dùng (UI)"),
        "nameVi": "Thiết kế giao diện người dùng (UI), Nguyên mẫu & 8 nguyên tắc vàng",
        "rule": "8 nguyên tắc vàng của Shneiderman: nhất quán, phím tắt cho người dùng thành thạo, phản hồi thông tin, thiết kế hộp thoại khép kín, phòng/xử lý lỗi đơn giản, cho phép hoàn tác (undo), trao quyền kiểm soát cho người dùng, giảm tải trí nhớ ngắn hạn. Nguyên mẫu UI gồm sketch, wireframe, mockup, prototype và sơ đồ cấu trúc/điều hướng (Navigation Map — chú ý phân vùng hiển thị mặc định & chuyển hướng). Quy chuẩn giao diện giúp bảo đảm tính nhất quán và trải nghiệm quen thuộc.",
        "pitfall": "Dễ chọn phương án thiên về 'màu sắc rực rỡ' (sai chuẩn thẩm mỹ & dễ đọc) hoặc đọc sai ký hiệu vùng hiển thị độc quyền vs đồng thời trên sơ đồ cấu trúc giao diện.",
        "hint1": "Liên hệ 8 nguyên tắc vàng thiết kế UI, vai trò của quy chuẩn giao diện hoặc cách đọc sơ đồ điều hướng/cấu trúc màn hình.",
        "hint2": "Kiểm tra tính nhất quán, phản hồi, khả năng hoàn tác, tránh quá tải trí nhớ và đường mũi tên chuyển màn hình trong Slide l09.",
        "hint3": "Loại các lựa chọn gây rối mắt/thiếu nhất quán hoặc trái với luồng chuyển hướng vẽ trên sơ đồ.",
    },
    "it3120-tp-detailed-class-tiers": {
        "chapterId": "it3120-ch-10",
        "slideRef": ("it3120-mat-012", 6, "Slide l10 — Thiết kế chi tiết lớp, thuộc tính, thao tác & 3 tầng"),
        "nameVi": "Thiết kế chi tiết lớp, phương thức & 3 tầng ứng dụng",
        "rule": "Khi thiết kế chi tiết lớp: bổ sung **kiểu dữ liệu**, **giới hạn truy cập (visibility)**, giá trị mặc định, ràng buộc cho thuộc tính; với phương thức xác định chữ ký, **tiền điều kiện** (nếu KHÔNG đáp ứng, đối tượng có thể từ chối thực hiện thông điệp), **hậu điều kiện** và thuật toán. Thiết kế liên kết tinh chỉnh hướng điều hướng, bội số và phân rã liên kết nhiều-nhiều.",
        "pitfall": "Nhầm tiền điều kiện (precondition — kiểm tra trước khi chạy) với hậu điều kiện (postcondition — cam kết sau khi chạy).",
        "hint1": "Phân biệt mức *phân tích* (tập trung khái niệm miền) với mức *thiết kế chi tiết* (bổ sung kiểu dữ liệu, visibility, tiền/hậu điều kiện, hướng điều hướng).",
        "hint2": "Xem lại các chi tiết bổ sung cho thuộc tính & hợp đồng phương thức (precondition/postcondition) trong Slide l10.",
        "hint3": "Loại trừ các yếu tố không thuộc đặc tả chi tiết của thuộc tính/phương thức được hỏi.",
    },
    "it3120-tp-or-mapping": {
        "chapterId": "it3120-ch-10",
        "slideRef": ("it3120-mat-012", 37, "Slide l10 — Ánh xạ lớp HĐT sang CSDL quan hệ (O-R Mapping)"),
        "nameVi": "Ánh xạ lớp HĐT sang CSDL quan hệ (O-R Mapping) & Lưu trữ bền vững",
        "rule": "Dữ liệu trong RAM mất khi tắt máy nên cần lưu trữ bền vững (tệp/CSDL trên đĩa). Ánh xạ liên kết: 1–1 (gộp bảng hoặc đặt FK ở 1 bên), 1–n (đặt FK ở phía nhiều `n`), n–n (tạo **bảng trung gian** chứa 2 FK). **3 chiến lược ánh xạ kế thừa**: (1) *Single Table / 1 bảng cho cả cây* (dư NULL, nhanh truy vấn), (2) *Class Table / mỗi lớp 1 bảng* (cha + các con chứa thuộc tính riêng + FK tới cha), (3) *Concrete Table / mỗi lớp con đầy đủ 1 bảng* (lặp thuộc tính cha).",
        "pitfall": "Đặt nhầm khóa ngoại ở phía `1` thay vì phía `n` trong quan hệ 1–n, hoặc nhầm tên 3 chiến lược ánh xạ kế thừa.",
        "hint1": "Xác định quy tắc lưu trữ bền vững hoặc loại liên kết/kế thừa cần ánh xạ từ biểu đồ lớp sang bảng quan hệ.",
        "hint2": "Nhớ 3 quy tắc liên kết (1–1, 1–n FK bên nhiều, n–n bảng trung gian) và 3 chiến lược ánh xạ kế thừa trong Slide l10.",
        "hint3": "Kiểm tra cách xử lý thuộc tính riêng/chung của lớp con để phân biệt 1 bảng duy nhất, bảng theo từng lớp, hay lớp con đầy đủ.",
    },
}


def classify_topic(stem: str, options_text: str, fig_types: list[str]) -> str:
    combined = norm_key(f"{stem} {options_text}")
    rules: list[tuple[str, list[tuple[str, int]]]] = [
        ("it3120-tp-or-mapping", [
            (r"\bo r mapping\b|\banh xa.*(?:csdl|co so du lieu|bang|quan he|ke thua)", 8),
            (r"\blop con day du\b|\bsingle table\b|\bconcrete table\b|\bclass table\b|\b1 bang\b.*\bthuoc tinh rieng\b", 8),
            (r"\bkhoa ngoai\b|\bforeign key\b|\b3nf\b|\b2nf\b|\b1nf\b|\brdbms\b|\boodbms\b|\bnosql\b", 6),
            (r"\bluu tru co dinh\b|\bhe quan tri co so du lieu\b|\bluu tru trong tep\b|\bo dia cung\b|\bdu lieu trong ram\b|\bbang trung gian\b", 7),
            (r"\bco so du lieu\b|\bcsdl\b|\bluu tru du lieu\b|\bluu tru ben vung\b", 4),
        ]),
        ("it3120-tp-detailed-class-tiers", [
            (r"\bthiet ke chi tiet lop\b|\bthiet ke phuong thuc\b|\btien dieu kien\b|\bhau dieu kien\b", 6),
            (r"\bmeta class\b|\bfrozen\b|\breadonly\b|\bchangeable\b|\bgioi han truy cap\b.*\bkieu du lieu\b", 5),
            (r"\bthiet ke lop\b|\btu choi thuc hien.*thong diep\b|\bsinh ma\b", 4),
        ]),
        ("it3120-tp-ui-design", [
            (r"\bgiao dien\b|\bwireframe\b|\bmockup\b|\bstoryboard\b|\bnguyen mau\b|\bshneiderman\b", 5),
            (r"\bphan vung\b.*\bman hinh\b|\bdieu huong\b|\bnavigation\b|\bhop thoai\b|\bcon tro chuot\b|\bnut bam\b|\blien ket web\b", 5),
            (r"\bquy chuan giao dien\b|\bmau sac\b|\bco chu\b|\bhinh tuong thuc te\b", 4),
        ]),
        ("it3120-tp-design-principles", [
            (r"\bsolid\b|\bsrp\b|\bocp\b|\blsp\b|\bisp\b|\bdip\b|\bdry\b|\bkiss\b|\byagni\b", 6),
            (r"\bcohesion\b|\bcoupling\b|\bmuc thong nhat\b|\bgan ket\b|\bghep noi\b|\bket dinh\b", 6),
            (r"\bde mo rong\b.*\bthay doi\b|\b1 ly do de thay doi\b|\btrach nhiem\b.*\blinh vuc\b", 5),
        ]),
        ("it3120-tp-subsystem-patterns", [
            (r"\bdesign pattern\b|\bmau thiet ke\b|\bgof\b|\bsingleton\b|\bfactory\b|\bobserver\b|\bstrategy\b|\badapter\b|\bfacade\b|\bdecorator\b|\bproxy\b|\bhe thong con\b|\bsubsystem\b", 6),
        ]),
        ("it3120-tp-component-deployment", [
            (r"\btrien khai\b|\bdeployment\b|\bthiet bi tinh toan\b|\bmay chu ung dung\b|\bhttp\b.*\bhttps\b", 5),
            (r"\bbieu do thanh phan\b|\bso do thanh phan\b|\bcomponent\b|\blollipop\b|\bexecution environment\b|\bnode\b", 5),
        ]),
        ("it3120-tp-arch-views-patterns", [
            (r"\b4 1\b|\bgoc nhin\b|\bkhung nhin kien truc\b|\bkien truc\b|\bmvc\b|\bphan tang\b|\b5 tang\b|\b3 tang\b|\b2 day\b|\b3 day\b|\b4 day\b", 5),
            (r"\bmay khach\b|\bmay chu\b|\bclient server\b|\btrinh duyet web\b|\bnoi long phu thuoc\b", 4),
            (r"\bso do goi\b|\bbieu do goi\b|\bpackage\b|\bbieu dien goi\b|\ba phu thuoc vao b\b", 5),
        ]),
        ("it3120-tp-state-machine", [
            (r"\bmay trang thai\b|\bstate machine\b|\bstatechart\b|\bchuyen trang thai\b|\bdich chuyen\b", 6),
            (r"\bsu kien noi\b|\bsu kien ngoai\b|\bsu kien thoi gian\b|\bcall event\b|\bsignal event\b|\bguard\b|\bentry\b.*\bexit\b", 5),
            (r"\bbieu dien trang thai\b|\btrang thai\b.*\bdieu kien re nhanh\b", 4),
        ]),
        ("it3120-tp-interaction-diagrams", [
            (r"\btuan tu\b|\btrinh tu\b|\bsequence\b|\bssd\b|\blifeline\b|\bduong doi\b|\bhuy doi tuong\b", 6),
            (r"\bso do giao tiep\b|\bbieu do giao tiep\b|\bcommunication\b|\bcong tac\b|\bcollaboration\b", 6),
            (r"\bthong diep\b|\bdong bo\b|\bbat dong bo\b|\bkhong dong bo\b|\btra ve\b|\bhop den\b|\bcombined fragment\b|\balt\b.*\bopt\b", 5),
        ]),
        ("it3120-tp-bce-analysis", [
            (r"\bbce\b|\blop bien\b|\blop dieu khien\b|\blop thuc the\b|\bboundary\b|\bcontrol\b|\bentity\b|\bvopc\b|\bphan tich ca su dung\b", 6),
        ]),
        ("it3120-tp-use-case", [
            (r"\bca su dung\b|\buse case\b|\bcsd\b|\btac nhan\b|\bactor\b|\binclude\b|\bextend\b|\bbao gom\b.*\bmo rong\b", 6),
            (r"\bqua nho de coi nhu\b|\bmo hinh hoa chuc nang\b|\bkich ban\b|\bluu luong su kien\b|\bphong cach thiet yeu\b", 5),
        ]),
        ("it3120-tp-activity-diagram", [
            (r"\bhoat dong\b.*\b(?:so do|bieu do|uml|luong|song song|swimlane|lan)\b|\bactivity\b|\bfork\b|\bjoin\b|\bswimlane\b", 6),
            (r"\bmo hinh hoa nghiep vu\b|\bquy trinh nghiep vu\b", 4),
        ]),
        ("it3120-tp-class-relationships", [
            (r"\bke thua\b|\btong quat hoa\b|\bgeneralization\b|\baggregation\b|\bcomposition\b|\bket tap\b|\bhop thanh\b|\bbo phan tong the\b", 5),
            (r"\bassociation\b|\bdependency\b|\brealization\b|\bboi so\b|\bmultiplicity\b|\bquan he phu thuoc\b|\b1 phan cua\b", 5),
            (r"\bso do lop\b|\bbieu do lop\b|\bclass diagram\b|\bthanh phan thuoc ve duy nhat\b|\bcung ton tai\b|\bmo hinh hoa cau truc\b", 4),
        ]),
        ("it3120-tp-oo-fundamentals", [
            (r"\bbieu dien lop\b|\bbieu dien doi tuong\b|\bban thuc\b|\bobject diagram\b|\bdong goi\b|\bda hinh\b|\btruu tuong\b", 5),
            (r"\bdoi tuong nao o trang thai\b|\bkhong duoc bieu dien nhu 1 doi tuong\b|\bthuoc tinh\b|\bthao tac\b|\bgiao dien.*java\b|\bvisibility\b|\blob\b", 4),
            (r"\blop category\b|\bmo hinh linh vuc\b|\bphan tich va thiet ke huong doi tuong\b|\boosad\b", 3),
        ]),
        ("it3120-tp-req-classification", [
            (r"\byeu cau chuc nang\b|\byeu cau phi chuc nang\b|\bfurps\b|\bbabok\b|\bnhom yeu cau\b|\bphan loai yeu cau\b", 6),
        ]),
        ("it3120-tp-req-engineering", [
            (r"\bthu thap yeu cau\b|\bky nghe yeu cau\b|\btham dinh yeu cau\b|\bsrs\b|\bphong van\b|\bjad\b|\bbang hoi\b|\bai se su dung\b", 6),
        ]),
        ("it3120-tp-feasibility-planning", [
            (r"\bkha thi\b|\bfeasibility\b|\broi\b|\bnpv\b|\bbep\b|\bhoa von\b|\bke hoach du an\b|\bsystem request\b|\bphuong phap ucp\b|\buse case point\b|\bthoi gian phat trien he thong\b|\btang nhan su\b", 7),
        ]),
        ("it3120-tp-rup-uml-overview", [
            (r"\btien trinh hop nhat\b|\brup\b|\btrong up\b|\bkhoi dau\b.*\bdac ta\b|\bchuyen giao\b|\binception\b|\belaboration\b|\bconstruction\b|\btransition\b", 6),
            (r"\bnhom (?:mo hinh )?hanh vi\b|\bnhom (?:mo hinh )?cau truc\b|\b2 nhom\b.*\bcau truc\b|\bmuc tieu.*mo hinh hoa uml\b|\blap va tang dan\b", 5),
        ]),
        ("it3120-tp-system-sdlc", [
            (r"\bsdlc\b|\bthac nuoc\b|\bwaterfall\b|\bv model\b|\bxoan oc\b|\bspiral\b|\bagile\b|\brad\b|\bvong doi phat trien\b", 8),
            (r"\bhe thong thong tin\b|\bpha nao trong sdlc\b|\bpha phan tich\b|\bdau ra cua pha\b|\bphan ra.*mo dun\b", 5),
        ]),
    ]
    def _match_topic_score(text: str, mult: int) -> dict[str, int]:
        scores: dict[str, int] = defaultdict(int)
        for tp, pats in rules:
            for pat, wt in pats:
                if re.search(pat, text):
                    scores[tp] += wt * mult
        return scores

    # Explicit high-precision topic disambiguation when distractors mention UI/other chapters
    n_stem = norm_key(stem)
    if re.search(r"\blop circle\b", n_stem):
        return "it3120-tp-design-principles"
    if re.search(r"\bmo hinh hoa chuc nang\b", n_stem):
        return "it3120-tp-use-case"
    if re.search(r"\blop linh vuc\b", n_stem):
        return "it3120-tp-oo-fundamentals"
    if re.search(r"\bthiet ke luu tru co dinh\b|\bluu tru co dinh\b", n_stem):
        return "it3120-tp-or-mapping"

    best_tp = "it3120-tp-oo-fundamentals"
    best_sc = 0
    s_scores = _match_topic_score(n_stem, 2)
    o_scores = _match_topic_score(norm_key(options_text), 1)
    for tp, _ in rules:
        sc = s_scores[tp] + o_scores[tp]
        if sc > best_sc:
            best_sc = sc
            best_tp = tp
    if best_sc == 0 and fig_types:
        ft = fig_types[0].replace("-option", "")
        ft_map = {
            "use-case": "it3120-tp-use-case",
            "sequence": "it3120-tp-interaction-diagrams",
            "communication": "it3120-tp-interaction-diagrams",
            "activity": "it3120-tp-activity-diagram",
            "state": "it3120-tp-state-machine",
            "class": "it3120-tp-class-relationships",
            "package": "it3120-tp-arch-views-patterns",
            "architecture": "it3120-tp-arch-views-patterns",
            "deployment": "it3120-tp-component-deployment",
            "component": "it3120-tp-component-deployment",
            "ui-wireframe": "it3120-tp-ui-design",
            "erd-rdbms": "it3120-tp-or-mapping",
        }
        best_tp = ft_map.get(ft, best_tp)
    return best_tp


def infer_difficulty(q: dict[str, Any]) -> str:
    if q["questionType"] == "multiple_choice":
        return "STANDARD" if len(q["figureRefs"]) == 0 else "ADVANCED"
    if len(q["figureRefs"]) >= 2:
        return "STANDARD"
    st_len = len(q["stem"])
    low = norm_key(q["stem"])
    if any(k in low for k in ("khong hop le", "sai ve so do", "vi pham", "mau thuan", "ánh xạ", "anh xa", "tái cấu trúc")):
        return "ADVANCED"
    if st_len < 95 and any(k in low for k in ("ky hieu nao", "hinh nao", "loai so do nao", "ten 1 pha", "khong phai", "la gi", "thuoc nhom", "mui ten nao")):
        return "FOUNDATION"
    return "STANDARD"


def specific_concept_note(stem: str, opts_text: str, topic_id: str) -> str:
    """Return a concise question-focused UML/OOSAD diagnostic principle grounded in l01-l10."""
    ns = norm_key(stem)
    na = norm_key(f"{stem} {opts_text}")
    checks: list[tuple[str, str]] = [
        (r"\binclude\b|\bextend\b|\bbao gom\b.*\bmo rong\b", "Quan hệ `<<include>>` bắt buộc (mũi tên nét đứt từ UC cơ sở → UC dùng chung), còn `<<extend>>` tùy chọn theo điều kiện (từ UC mở rộng → UC cơ sở)."),
        (r"\btac nhan\b|\bactor\b", "Tác nhân (actor) nằm NGOÀI ranh giới hệ thống, đại diện vai trò người hoặc hệ thống ngoài tương tác qua hình người que hoặc `<<actor>>`."),
        (r"\bqua nho de coi nhu\b|\bca su dung\b.*\bmo ta\b|\bten ca su dung\b", "Một ca sử dụng chuẩn đặt tên theo cụm động từ–tân ngữ và mang lại giá trị nghiệp vụ hoàn chỉnh cho tác nhân, không phải thao tác nhập liệu vụn vặt."),
        (r"\bcomposition\b|\bhop thanh\b|\bduy nhat mot tong the\b|\bcung sinh\b", "Hợp thành (Composition, thoi đặc ở đầu tổng thể) biểu diễn vòng đời phụ thuộc sống còn: bộ phận thuộc tối đa 1 tổng thể và bị hủy theo tổng thể."),
        (r"\baggregation\b|\bket tap\b|\bbo phan tong the\b|\b1 phan cua\b", "Quan hệ bộ phận–tổng thể đặt hình thoi ở phía lớp tổng thể: thoi rỗng (Aggregation) cho phép bộ phận tồn tại độc lập, thoi đặc (Composition) gắn chặt vòng đời."),
        (r"\bke thua\b|\btong quat hoa\b|\bgeneralization\b", "Kế thừa (Generalization) dùng đường nét liền kết thúc bằng đầu mũi tên tam giác rỗng hướng về lớp cha/tổng quát."),
        (r"\bphu thuoc\b|\bdependency\b", "Quan hệ phụ thuộc (Dependency) biểu diễn bằng mũi tên mở nét đứt `A ---> B`: khi B thay đổi thì A có thể bị ảnh hưởng, chiều ngược lại không bắt buộc."),
        (r"\bboi so\b|\bco so\b|\bmultiplicity\b|\bvi tri [xyz]\b", "Đọc bội số (multiplicity) theo quy tắc: 1 đối tượng phía gần liên kết với số lượng đối tượng ghi ở đầu đối diện (`0..1`, `1`, `1..*`, `*`)."),
        (r"\blop linh vuc\b|\bmo hinh linh vuc\b", "Lớp lĩnh vực (domain class) biểu diễn các khái niệm/thực thể cốt lõi trong miền nghiệp vụ, loại trừ thành phần giao diện UI và chi tiết hạ tầng CSDL."),
        (r"\bdoi tuong nao o trang thai\b|\bban thuc\b|\bobject diagram\b", "Trên biểu đồ đối tượng (Object Diagram), mỗi bản thực `ten : Lop` (gạch chân) phải thỏa mãn đúng ràng buộc thuộc tính, kiểu dữ liệu và bội số liên kết của biểu đồ lớp."),
        (r"\bboundary\b|\bcontrol\b|\bentity\b|\blop bien\b|\blop dieu khien\b|\blop thuc the\b|\bcategory\b", "Theo mẫu BCE (Slide l06): Boundary giao tiếp tác nhân ngoài, Control điều phối luồng xử lý của ca sử dụng, Entity giữ dữ liệu nghiệp vụ bền vững."),
        (r"\bssd\b|\bhop den\b|\bmuc he thong\b", "Sơ đồ tuần tự mức hệ thống (SSD) xem toàn bộ hệ thống là một hộp đen duy nhất (`:Hệ thống`), chỉ ghi nhận tác nhân ngoài và thông điệp sự kiện trao đổi qua biên hệ thống."),
        (r"\bthu tu gui thong diep\b|\bthong diep tra ve\b|\bdong bo\b|\bbat dong bo\b|\bhuy doi tuong\b", "Trên Sequence Diagram, thời gian chạy từ trên xuống dưới; mũi tên trả về nét đứt không yêu cầu bên nhận làm thêm việc; dấu `X` đánh dấu thời điểm hủy đối tượng."),
        (r"\bso do giao tiep\b|\bbieu do giao tiep\b|\bcommunication\b|\bcong tac\b", "Communication Diagram tập trung vào mạng liên kết giữa các đối tượng và dùng số thứ tự phân cấp (`1:`, `1.1:`, `2:`) để thể hiện trình tự thông điệp."),
        (r"\bpar\b|\balt\b|\bopt\b|\bloop\b|\bdong thoi\b|\bkhung\b", "Trong combined fragment của Sequence Diagram: `alt` = rẽ nhánh chọn 1, `opt` = tùy chọn, `loop` = lặp, `par` = thực thi song song đồng thời."),
        (r"\bsu kien noi\b|\bsu kien ngoai\b|\bsu kien thoi gian\b", "Phân loại sự kiện: sự kiện ngoại do tác nhân bên ngoài khởi phát, sự kiện nội nảy sinh từ thay đổi trạng thái bên trong (vd. hết hàng), sự kiện thời gian kích hoạt khi tới mốc/chu kỳ (vd. sinh nhật)."),
        (r"\bmay trang thai\b|\bstate machine\b|\btrang thai\b", "Biểu đồ máy trạng thái mô tả vòng đời 1 đối tượng: trạng thái dùng hình chữ nhật bo góc, điều kiện rẽ nhánh dùng hình thoi, nhãn chuyển có dạng `event [guard] / action`."),
        (r"\bactivity\b|\bhoat dong\b|\bfork\b|\bjoin\b|\bswimlane\b", "Trong Activity Diagram: hình thoi rẽ nhánh/hợp nhất theo điều kiện, thanh đậm Fork/Join tách/đồng bộ luồng song song, Swimlane phân tách vai trò thực hiện."),
        (r"\btien trinh hop nhat\b|\btrong up\b|\brup\b|\bpha cua tien trinh\b", "4 pha chuẩn của UP/RUP là Khởi đầu (Inception), Đặc tả (Elaboration), Xây dựng/Thực thi (Construction) và Chuyển giao (Transition); mỗi vòng lặp đều có thể chạy song song nhiều luồng công việc."),
        (r"\bthac nuoc\b|\bwaterfall\b|\bxoan oc\b|\blap va tang dan\b|\bsdlc\b", "Mô hình thác nước phù hợp yêu cầu rõ ràng, ổn định nhưng thời gian tới lúc kiểm thử dài; khi yêu cầu chưa rõ/công nghệ mới cần mô hình lặp và tăng dần hoặc Agile/Prototype."),
        (r"\bnhom mo hinh\b|\bnhom hanh vi\b|\bnhom cau truc\b|\bkhia canh dong\b|\bkhia canh tinh\b", "UML phân tách mô hình Cấu trúc/tĩnh (Class, Object, Package, Component, Deployment) với mô hình Hành vi/động (Use Case, Activity, State Machine, Sequence, Communication)."),
        (r"\byeu cau chuc nang\b|\byeu cau phi chuc nang\b|\bfurps\b|\bbabok\b", "Yêu cầu chức năng mô tả tác vụ nghiệp vụ hệ thống phải cung cấp; yêu cầu phi chức năng (URPS: tính khả dụng, tin cậy, hiệu năng, bảo trì, bảo mật, thiết bị, cỡ chữ) mô tả chất lượng và ràng buộc."),
        (r"\b4 1\b|\bkhung nhin\b|\bgoc nhin\b", "Mô hình kiến trúc 4+1 gồm 4 góc nhìn (Logic, Thực hiện, Tiến trình, Triển khai) được kết nối bởi góc nhìn trung tâm Ca sử dụng (+1)."),
        (r"\bmay khach\b|\bmay chu\b|\bclient\b|\bphan tang\b|\b5 tang\b|\b3 day\b|\b2 day\b", "Kiến trúc phân tầng / Client–Server tách biệt trình diễn (thường phía client), xử lý nghiệp vụ và lưu trữ dữ liệu (tập trung phía server để bảo vệ, quản lý), nới lỏng phụ thuộc giữa các tầng."),
        (r"\btrien khai\b|\bdeployment\b|\bthiet bi tinh toan\b|\bhttp\b|\bhttps\b", "Deployment Diagram biểu diễn nút phần cứng/thiết bị tính toán bằng hình khối hộp 3D (`<<device>>`) và kết nối truyền thông (HTTP/HTTPS) giữa chúng."),
        (r"\bbieu do thanh phan\b|\bso do thanh phan\b|\bcomponent\b", "Component Diagram mô tả các thành phần phần mềm triển khai cùng giao diện cung cấp (lollipop) và giao diện yêu cầu (socket)."),
        (r"\bso do goi\b|\bbieu do goi\b|\bgoi trong\b|\bpackage\b", "Package Diagram dùng biểu tượng hình thư mục để gom nhóm lớp/mô-đun và mũi tên nét đứt chỉ chiều phụ thuộc giữa các gói."),
        (r"\bsolid\b|\bsrp\b|\bocp\b|\blsp\b|\bisp\b|\bdip\b|\bcircle\b|\bmuc thong nhat\b|\bcohesion\b|\bcoupling\b", "Thiết kế hướng tới High Cohesion (mỗi lớp/phương thức 1 trách nhiệm thống nhất, tốt nhất là chức năng) và Low Coupling; các nguyên lý SOLID hạn chế lan truyền sửa đổi."),
        (r"\badapter\b|\bbuilder\b|\bsingleton\b|\bproxy\b|\bfacade\b|\bobserver\b|\bham tao\b|\bmau thiet ke\b", "Áp dụng đúng mẫu thiết kế GoF: Builder thay thế quá nhiều constructor, Adapter chuyển đổi giao diện tương thích, Singleton giữ duy nhất 1 thể hiện, Proxy kiểm soát truy cập."),
        (r"\bphan vung\b|\bdieu huong\b|\bnavigation\b|\bman hinh\b", "Trên sơ đồ cấu trúc & điều hướng UI, chú ý phân vùng mặc định, quan hệ hiển thị độc quyền vs đồng thời và hướng mũi tên chuyển màn hình."),
        (r"\bgiao dien\b|\bquy chuan\b|\bshneiderman\b|\bnut bam\b|\bhop thoai\b|\bnguyen mau\b", "Thiết kế UI bám sát 8 nguyên tắc vàng của Shneiderman (nhất quán, phản hồi kịp thời, ẩn dụ quen thuộc, hoàn tác, giảm tải trí nhớ ngắn hạn) và dùng nguyên mẫu/quy chuẩn để kiểm chứng sớm."),
        (r"\btien dieu kien\b|\bhau dieu kien\b|\bkieu du lieu\b|\bgioi han truy cap\b", "Thiết kế chi tiết lớp bổ sung kiểu dữ liệu và visibility cho thuộc tính; phương thức dựa trên hợp đồng tiền điều kiện (không thỏa → có thể từ chối) và hậu điều kiện."),
        (r"\blop con day du\b|\banh xa\b|\bo r mapping\b|\bkhoa ngoai\b|\bbang trung gian\b", "O-R Mapping: 1–n đặt FK ở phía nhiều, n–n tách bảng trung gian; kế thừa dùng 1 bảng duy nhất (Single), mỗi lớp 1 bảng (Class), hoặc mỗi lớp con đầy đủ 1 bảng (Concrete)."),
        (r"\bluu tru co dinh\b|\bdu lieu trong ram\b|\bhe quan tri co so du lieu\b|\bo dia cung\b", "Dữ liệu trong RAM mất khi tắt máy nên cần lưu trữ bền vững trên đĩa; DBMS bảo đảm toàn vẹn, truy vấn hiệu quả, sao lưu và điều khiển đồng thời vượt trội so với tệp phẳng."),
        (r"\bucp\b|\bkha thi\b|\broi\b|\bnpv\b|\bbep\b|\btang nhan su\b", "Trong lập kế hoạch & ước lượng dự án (Slide l02), đánh giá khả thi kỹ thuật–kinh tế–tổ chức và quản lý nhân sự/ước lượng UCP trực tiếp quyết định tiến độ và chi phí."),
    ]
    for pat, note in checks:
        if re.search(pat, ns):
            return note
    for pat, note in checks:
        if re.search(pat, na):
            return note
    return TOPIC_GUIDE[topic_id]["rule"]


def build_pedagogy(
    q: dict[str, Any],
    topic_id: str,
    official_note: str | None = None,
) -> tuple[dict[str, Any], dict[str, str], list[dict[str, Any]]]:
    g = TOPIC_GUIDE[topic_id]
    opts = q["options"]
    cids = set(q["correctOptionIds"])
    status = q["verificationStatus"]
    has_fig = len(q["figureRefs"]) > 0
    slide_label = g["slideRef"][2]
    slide_page = g["slideRef"][1]

    stem_focus = q["stem"].strip()
    if len(stem_focus) > 105:
        stem_focus = stem_focus[:102].rstrip(" ,;:") + "..."

    correct_opts = [o for o in opts if o["id"] in cids]
    wrong_opts = [o for o in opts if o["id"] not in cids]

    def describe_opt(o: dict[str, Any], max_len: int = 115) -> str:
        t = o["text"]
        if len(t) > max_len:
            t = t[: max_len - 3].rstrip() + "..."
        return f"“{t}”"

    correct_desc = "; ".join(describe_opt(o) for o in correct_opts)
    concept_note = specific_concept_note(q["stem"], " ".join(o["text"] for o in opts), topic_id)
    non_img_correct = [o for o in correct_opts if o["text"] != "Phương án minh họa theo hình đính kèm"]
    non_img_wrong = [o for o in wrong_opts if o["text"] != "Phương án minh họa theo hình đính kèm"]

    if status == "VERIFIED":
        if q["questionType"] == "multiple_choice":
            summary = f"Các phương án đúng ({len(correct_opts)}/{len(opts)}): {correct_desc}."
        else:
            summary = f"Phương án đúng: {correct_desc}."
        reasoning_parts = []
        if official_note:
            reasoning_parts.append(f"Giải thích từ đáp án gốc: {official_note}")
        reasoning_parts.append(f"Với yêu cầu “{stem_focus}”, {concept_note[0].lower() + concept_note[1:]}")
        if non_img_correct:
            c_short = "; ".join(describe_opt(o, 85) for o in non_img_correct)
            reasoning_parts.append(f"Do đó phương án khớp trực tiếp là {c_short}.")
        elif has_fig:
            reasoning_parts.append(f"Đối chiếu trực tiếp trên {len(q['figureRefs'])} hình UML gốc đính kèm (kiểm tra ký hiệu khung, đầu mũi tên và hướng liên kết).")
        if non_img_wrong and len(non_img_wrong) <= 3:
            sample_w = describe_opt(non_img_wrong[0], 70)
            reasoning_parts.append(f"Các lựa chọn nhiễu (như {sample_w}) không thỏa mãn điều kiện bài toán (xem {slide_label}, tr. {slide_page}).")
        else:
            reasoning_parts.append(f"Tài liệu đối chiếu: {slide_label} (tr. {slide_page}).")
        correct_reasoning = " ".join(reasoning_parts)
        opt_expl: dict[str, str] = {}
        for o in opts:
            if o["id"] in cids:
                opt_expl[o["id"]] = f"Đúng: đáp ứng trực tiếp tiêu chí của câu hỏi theo {slide_label} (tr. {slide_page})."
            else:
                opt_expl[o["id"]] = f"Sai: không phù hợp với điều kiện/ký pháp được hỏi trong “{stem_focus[:65]}” (đối chiếu {slide_label})."
    elif status == "PROVISIONAL":
        summary = f"Đáp án tạm tính (chưa có barem chính thức): {correct_desc}. Không tính vào điểm chính thức khi thi thử."
        correct_reasoning = (
            f"Xét câu hỏi “{stem_focus}”: phương án tạm tính {correct_desc} lấy từ ghi chú sinh viên "
            f"({q['answerProvenance']['verificationNotes']}). Nguyên tắc kiểm chứng ({slide_label}, tr. {slide_page}): {concept_note}"
        )
        opt_expl = {}
        for o in opts:
            if o["id"] in cids:
                opt_expl[o["id"]] = f"Tạm tính đúng (PROVISIONAL): được đánh dấu trong bản đề nguồn; cần đối chiếu lại {slide_label}."
            else:
                opt_expl[o["id"]] = f"Chưa được chọn trong bản ghi chú nguồn; kiểm tra lại theo quy tắc {g['nameVi']}."
    elif status == "CONFLICTING":
        comp = q["answerProvenance"].get("competingAnswers") or []
        parts = []
        comp_opt_map: dict[str, list[str]] = defaultdict(list)
        for ca in comp:
            labels = []
            for oid in ca["optionIds"]:
                comp_opt_map[oid].append(ca["sourceLabel"])
                mo = next((x for x in opts if x["id"] == oid), None)
                if mo:
                    labels.append(describe_opt(mo))
            parts.append(f"{ca['sourceLabel']} chọn {', '.join(labels)}")
        summary = f"Các nguồn ghi chú mâu thuẫn ({' vs '.join(parts)}). Câu hỏi KHÔNG được chấm trừ điểm tự động."
        correct_reasoning = (
            f"Đối với câu “{stem_focus}”, nhiều bản đề có đánh dấu khác nhau và chưa có barem chính thức nên hệ thống giữ CONFLICTING. "
            f"Kiến thức đối chiếu ({slide_label}, tr. {slide_page}): {concept_note}"
        )
        opt_expl = {}
        for o in opts:
            if o["id"] in comp_opt_map:
                opt_expl[o["id"]] = f"Nguồn mâu thuẫn: được đánh dấu bởi {', '.join(comp_opt_map[o['id']])}. Tự kiểm chứng theo {slide_label}."
            else:
                opt_expl[o["id"]] = "Không nằm trong các phương án được đánh dấu ở các bản nguồn đối chiếu."
    else:  # UNVERIFIED
        summary = "Chưa có đáp án chính thức được xác nhận. Câu hỏi chỉ dùng để tự luyện và KHÔNG bị chấm trừ điểm."
        correct_reasoning = (
            f"Đề gốc cho câu “{stem_focus}” không kèm bảng đáp án. "
            f"Gợi ý tự kiểm chứng ({slide_label}, tr. {slide_page}): {concept_note}"
        )
        opt_expl = {
            o["id"]: f"Chưa xác minh: tự đối chiếu nội dung phương án với quy tắc {g['nameVi']} ({slide_label})."
            for o in opts
        }

    explanation: dict[str, Any] = {
        "summary": summary,
        "correctReasoning": correct_reasoning,
        "commonPitfalls": [g["pitfall"]],
        "keyTakeaway": concept_note,
    }

    # Strictly ascending, non-spoiling 3-level hints (NEVER reveals option letters!)
    h1 = g["hint1"] + (" Quan sát kỹ sơ đồ UML đính kèm trước khi đọc phương án." if has_fig else "")
    h2 = g["hint2"]
    h3 = (
        g["hint3"] + " Lưu ý: đây là câu chọn NHIỀU đáp án — kiểm tra độc lập từng mệnh đề."
        if q["questionType"] == "multiple_choice"
        else g["hint3"]
    )
    hints = [
        {"level": 1, "title": "Định hướng khái niệm", "content": h1},
        {"level": 2, "title": "Quy tắc & tài liệu đối chiếu", "content": h2},
        {"level": 3, "title": "Chiến lược loại trừ", "content": h3},
    ]
    return explanation, opt_expl, hints


# ---------------------------------------------------------------------------
# Helpers for geometry-based PDF line streams
# ---------------------------------------------------------------------------

def page_lines_sorted(page: fitz.Page, min_y: float = -1, max_y: float = 1e9, min_x: float = -1, max_x: float = 1e9) -> list[dict[str, Any]]:
    out = []
    d = page.get_text("dict")
    for b in d.get("blocks", []):
        if b.get("type") != 0:
            continue
        for l in b.get("lines", []):
            spans = l.get("spans", [])
            txt = "".join(s.get("text", "") for s in spans)
            if not txt.strip():
                continue
            r = fitz.Rect(l["bbox"])
            if r.y0 < min_y or r.y1 > max_y or r.x0 < min_x or r.x0 > max_x:
                continue
            out.append({"text": txt, "rect": r, "spans": spans})
    out.sort(key=lambda item: (round(item["rect"].y0, 1), round(item["rect"].x0, 1)))
    return out


def merge_same_row_lines(lines: list[dict[str, Any]], y_tol: float = 4.5) -> list[dict[str, Any]]:
    if not lines:
        return []
    merged: list[dict[str, Any]] = []
    for ln in lines:
        if merged and abs(ln["rect"].y0 - merged[-1]["rect"].y0) <= y_tol:
            gap = ln["rect"].x0 - merged[-1]["rect"].x1
            sep = " " if gap > 1.5 and not merged[-1]["text"].endswith(" ") and not ln["text"].startswith(" ") else ""
            merged[-1]["text"] += sep + ln["text"]
            merged[-1]["rect"] |= ln["rect"]
            merged[-1]["spans"].extend(ln["spans"])
        else:
            merged.append({
                "text": ln["text"],
                "rect": fitz.Rect(ln["rect"]),
                "spans": list(ln["spans"]),
            })
    return merged


def figs_in_range(
    fig_reg: dict[tuple[str, int], list[dict[str, Any]]],
    mid: str,
    p_start: int,
    y_start: float,
    p_end: int,
    y_end: float,
    y_pad: float = 6.0,
) -> list[tuple[int, dict[str, Any]]]:
    res = []
    for p in range(p_start, p_end + 1):
        for f in fig_reg.get((mid, p), []):
            r = f["rectPt"]
            cy = (r[1] + r[3]) / 2.0
            if p == p_start and cy < y_start - y_pad:
                continue
            if p == p_end and cy > y_end + y_pad:
                continue
            res.append((p, f))
    return res


def is_moodle_noise_line(t: str) -> bool:
    s = t.strip()
    if not s:
        return True
    if re.match(r"^\d+/\d+$", s):
        return True
    if re.match(r"^\d{1,2}/\d{1,2}/\d{2,4},\s+\d{1,2}:\d{2}\s*[AP]M", s):
        return True
    if any(k in s for k in (
        "BLEARNING HUST",
        "Attempt review |",
        "blearning.hust.edu.vn",
        "bangoc.bk/",
        "Dashboard / My courses",
        "it3120-ngocnb",
        "it3120-NgocNB",
        "ExamDemo / Preview",
        "Not yet answered",
        "Marked out of",
        "Flag question",
        "Remove flag",
        "Edit question",
        "v1 (latest)", "v2 (latest)", "v3 (latest)", "v4 (latest)", "v5 (latest)", "v6 (latest)",
        "Started on", "Completed on", "Time taken", "Finish review",
        "Đề thi Kíp", "◄", "►", "Quiz navigation",
    )):
        return True
    if s in ("Complete", "Correct", "Incorrect", "Partially correct", "Not answered", "Answer saved", "Finished", "Status", "Started", "Completed", "Duration", "Marks", "Grade", "State", "QUIZ", "Edit", "Question text"):
        return True
    if re.match(r"^Mark\s+[\d.]+\s+out\s+of\s+[\d.]+", s):
        return True
    if re.match(r"^(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+\d+", s):
        return True
    if re.match(r"^[\d.]+\s+out\s+of\s+[\d.]+\s*\(\d+%\)$", s):
        return True
    if re.match(r"^[\d.]+/[\d.]+$", s):
        return True
    if re.match(r"^\d+\s+mins?\s+\d+\s+secs?$", s):
        return True
    return False


# ---------------------------------------------------------------------------
# PARSER 1: mat-026 (20242 Kíp 3, Kíp 4, Kíp 5 — 3 × 20 MCQ + 3 essay)
# ---------------------------------------------------------------------------

def parse_mat026(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[tuple[str, str, int, int, list[dict[str, Any]]]]:
    mid = "it3120-mat-026"
    doc = fitz.open(raw_path)
    shifts = [
        ("it3120-exam-20242-kip3", "Đề thi cuối kỳ IT3120 — Kỳ 20242 (Kíp 3)", 1, 18),
        ("it3120-exam-20242-kip4", "Đề thi cuối kỳ IT3120 — Kỳ 20242 (Kíp 4)", 19, 36),
        ("it3120-exam-20242-kip5", "Đề thi cuối kỳ IT3120 — Kỳ 20242 (Kíp 5)", 37, 53),
    ]
    results = []
    for exam_id, title, ps, pe in shifts:
        # Build flat ordered stream of lines for shift pages
        stream: list[dict[str, Any]] = []
        for p in range(ps, pe + 1):
            pg = doc[p - 1]
            # Exclude browser print header/footer
            lns = merge_same_row_lines(page_lines_sorted(pg, min_y=28, max_y=pg.rect.height - 28))
            for ln in lns:
                ln["page"] = p
                stream.append(ln)

        # Find "Question N" anchors
        anchors: list[tuple[int, int, int, float]] = []  # (stream_idx, qnum, page, y0)
        for idx, ln in enumerate(stream):
            m = re.match(r"^Question\s+(\d+)\b", ln["text"].strip())
            if m and ln["rect"].x0 < 100:
                anchors.append((idx, int(m.group(1)), ln["page"], ln["rect"].y0))

        parsed_qs: list[dict[str, Any]] = []
        for ai, (s_idx, qnum, qp, qy) in enumerate(anchors):
            if qnum > 20:
                continue  # Q21-Q23 are essay/UML questions (logged in missingQuestionNotes)
            if ai + 1 < len(anchors):
                e_idx, _, ep, ey = anchors[ai + 1]
            else:
                e_idx, ep, ey = len(stream), pe, 9999.0
            seg = stream[s_idx + 1 : e_idx]

            # Split into body lines vs feedback lines ("Your answer is..." / "The correct answer...")
            fb_start = None
            for j, ln in enumerate(seg):
                st = ln["text"].strip()
                if st.startswith("Your answer is") or st.startswith("The correct answer"):
                    fb_start = j
                    break
            body_seg = seg[:fb_start] if fb_start is not None else seg
            fb_seg = seg[fb_start:] if fb_start is not None else []
            fb_page = seg[fb_start]["page"] if fb_start is not None else ep
            fb_y = seg[fb_start]["rect"].y0 if fb_start is not None else ey

            # Parse options a., b., c., d. (plus possible e.)
            opt_anchors: list[tuple[int, str, str, int, float]] = []
            for j, ln in enumerate(body_seg):
                st = clean_text(ln["text"])
                if is_moodle_noise_line(st):
                    continue
                m = re.match(r"^([a-f])\.\s*(.*)$", st)
                if m and 55 <= ln["rect"].x0 <= 110:
                    opt_anchors.append((j, m.group(1).upper(), m.group(2).strip(), ln["page"], ln["rect"].y0))

            if len(opt_anchors) < 2:
                continue

            stem_lines = []
            for j in range(0, opt_anchors[0][0]):
                st = clean_text(body_seg[j]["text"])
                if not is_moodle_noise_line(st) and not re.match(r"^(?:Select one|Clear my choice)", st):
                    stem_lines.append(st)
            stem = sanitize_no_pii(" ".join(stem_lines))

            first_opt_p, first_opt_y = opt_anchors[0][3], opt_anchors[0][4]
            # Collect figures strictly BEFORE feedback section (so we don't accidentally include feedback answer thumbnail!)
            q_figs = figs_in_range(fig_reg, mid, qp, qy, fb_page, fb_y - 4.0)
            stem_figs = []
            opt_fig_map: dict[str, tuple[int, dict[str, Any]]] = {}

            for fp, fg in q_figs:
                fcy = (fg["rectPt"][1] + fg["rectPt"][3]) / 2.0
                if (fp, fcy) < (first_opt_p, first_opt_y - 8.0):
                    stem_figs.append((fp, fg))
                else:
                    # Assign to option whose vertical span covers fcy (or nearest option above/equal)
                    chosen_lbl = None
                    for oi, (_, lbl, _, op, oy) in enumerate(opt_anchors):
                        np, ny = (opt_anchors[oi + 1][3], opt_anchors[oi + 1][4]) if oi + 1 < len(opt_anchors) else (fb_page, fb_y)
                        if (op, oy - 14.0) <= (fp, fcy) <= (np, ny - 4.0):
                            chosen_lbl = lbl
                            break
                    if chosen_lbl is None:
                        stem_figs.append((fp, fg))
                    elif chosen_lbl not in opt_fig_map:
                        opt_fig_map[chosen_lbl] = (fp, fg)

            options = []
            fig_refs = []
            seen_fid = set()
            for fp, fg in stem_figs:
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="stem"))

            for oi, (oj, lbl, first_txt, op, oy) in enumerate(opt_anchors):
                end_j = opt_anchors[oi + 1][0] if oi + 1 < len(opt_anchors) else len(body_seg)
                parts = [first_txt] if first_txt else []
                for k in range(oj + 1, end_j):
                    st = clean_text(body_seg[k]["text"])
                    if not is_moodle_noise_line(st):
                        parts.append(st)
                otext = sanitize_no_pii(" ".join(parts))
                oid = f"opt-{lbl.lower()}"
                opt_obj: dict[str, Any] = {"id": oid, "label": lbl, "text": otext or "Phương án minh họa theo hình đính kèm"}
                if lbl in opt_fig_map:
                    fp, fg = opt_fig_map[lbl]
                    opt_obj["figureId"] = fg["id"]
                    if fg["id"] not in seen_fid:
                        seen_fid.add(fg["id"])
                        fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="option", opt_label=lbl))
                options.append(opt_obj)

            # Parse Moodle feedback ("The correct answer is: ..." / "The correct answers are: ...")
            fb_text = " ".join(clean_text(ln["text"]) for ln in fb_seg if not is_moodle_noise_line(ln["text"]))
            is_multi = "The correct answers are:" in fb_text
            m_fb = re.search(r"The correct answers?\s+(?:is|are):\s*(.*)$", fb_text)
            ans_raw = m_fb.group(1).strip() if m_fb else ""
            # Match letter labels like "a. ..., d. ..." or "a. , b."
            letter_hits = re.findall(r"(?:^|,\s*)([a-f])\.(?:\s|$)", ans_raw)
            if not letter_hits:
                # Fallback: check exact text substring
                n_ans = norm_key(ans_raw)
                for o in options:
                    nt = norm_key(o["text"])
                    if nt and len(nt) >= 3 and nt in n_ans:
                        letter_hits.append(o["label"].lower())
            valid_labels = {o["label"].lower() for o in options}
            correct_ids = []
            for lh in letter_hits:
                if lh in valid_labels:
                    oid = f"opt-{lh}"
                    if oid not in correct_ids:
                        correct_ids.append(oid)

            qtype = "multiple_choice" if (is_multi or len(correct_ids) > 1) else "single_choice"
            parsed_qs.append({
                "materialId": mid,
                "semester": "20242",
                "examId": exam_id,
                "questionNumber": str(qnum),
                "pdfPage": qp,
                "sourceType": "ORIGINAL_FINAL_EXAM",
                "questionType": qtype,
                "stem": stem,
                "options": options,
                "correctOptionIds": correct_ids,
                "verificationStatus": "VERIFIED" if correct_ids else "UNVERIFIED",
                "basis": "EMBEDDED_LMS_KEY" if correct_ids else "NO_KEY_AVAILABLE",
                "verificationNotes": (
                    f"Đáp án chính thức từ phản hồi Moodle BLEARNING ({title}, 'The correct answer(s)...', tr. {fb_page})."
                    if correct_ids else "Không tách được phản hồi đáp án Moodle."
                ),
                "figureRefs": fig_refs,
                "hasCombinedStrip": False,
                "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
                "figTypes": [fg["diagramType"] for _, fg in q_figs],
                "keyPage": fb_page,
            })
        results.append((exam_id, title, ps, pe, parsed_qs))
    doc.close()
    return results


# ---------------------------------------------------------------------------
# PARSER 2: mat-036 (20242 Tổng ôn 1 — 20 MCQ with Moodle key + radio controls)
# ---------------------------------------------------------------------------

def parse_mat036(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    mid = "it3120-mat-036"
    doc = fitz.open(raw_path)
    # Pages 1..17 contain Question 1..20 (MCQ). Pages 18..23 contain essay Q1..Q3.
    stream: list[dict[str, Any]] = []
    controls_by_page: dict[int, list[float]] = defaultdict(list)
    for p in range(1, 18):
        pg = doc[p - 1]
        lns = merge_same_row_lines(page_lines_sorted(pg, min_y=28, max_y=pg.rect.height - 28))
        for ln in lns:
            ln["page"] = p
            stream.append(ln)
        # Collect unique vertical centers of radio/checkbox outer controls at x0 in [65, 86]
        ys = []
        for d in pg.get_drawings():
            r = d["rect"]
            if 7.0 <= r.width <= 13.5 and 7.0 <= r.height <= 13.5 and 65 <= r.x0 <= 86:
                cy = (r.y0 + r.y1) / 2.0
                if not any(abs(cy - ey) < 5.0 for ey in ys):
                    ys.append(cy)
        controls_by_page[p] = sorted(ys)

    anchors = []
    for idx, ln in enumerate(stream):
        m = re.match(r"^Question\s+(\d+)\b", ln["text"].strip())
        if m and ln["rect"].x0 < 95:
            anchors.append((idx, int(m.group(1)), ln["page"], ln["rect"].y0))

    parsed_qs = []
    for ai, (s_idx, qnum, qp, qy) in enumerate(anchors):
        e_idx, ep, ey = (anchors[ai + 1][0], anchors[ai + 1][2], anchors[ai + 1][3]) if ai + 1 < len(anchors) else (len(stream), 17, 9999.0)
        seg = stream[s_idx + 1 : e_idx]
        fb_start = None
        for j, ln in enumerate(seg):
            st = ln["text"].strip()
            if st.startswith("Your answer is") or st.startswith("The correct answer"):
                fb_start = j
                break
        body_seg = seg[:fb_start] if fb_start is not None else seg
        fb_seg = seg[fb_start:] if fb_start is not None else []
        fb_page = seg[fb_start]["page"] if fb_start is not None else ep
        fb_y = seg[fb_start]["rect"].y0 if fb_start is not None else ey

        # Gather option controls in range [(qp, qy), (fb_page, fb_y)]
        opt_ctrls: list[tuple[int, float]] = []
        for p in range(qp, fb_page + 1):
            for cy in controls_by_page.get(p, []):
                if p == qp and cy < qy:
                    continue
                if p == fb_page and cy > fb_y - 4.0:
                    continue
                opt_ctrls.append((p, cy))

        if len(opt_ctrls) < 2:
            continue

        fp0, fy0 = opt_ctrls[0]
        stem_lines = []
        opt_texts: list[list[str]] = [[] for _ in opt_ctrls]
        opt_check_ok: list[bool] = [False] * len(opt_ctrls)

        for ln in body_seg:
            raw_ln = ln["text"]
            has_check = ("\uf058" in raw_ln or "\uf00c" in raw_ln)
            st = clean_text(raw_ln)
            if is_moodle_noise_line(st) and not has_check:
                continue
            lp = ln["page"]
            lcy = (ln["rect"].y0 + ln["rect"].y1) / 2.0
            if (lp, lcy) < (fp0, fy0 - 12.0):
                if st:
                    stem_lines.append(st)
            else:
                # Assign to nearest control slot above/covering lcy
                oi = 0
                for ci, (cp, ccy) in enumerate(opt_ctrls):
                    np, ncy = opt_ctrls[ci + 1] if ci + 1 < len(opt_ctrls) else (fb_page, fb_y)
                    if (cp, ccy - 14.0) <= (lp, lcy) < (np, ncy - 12.0):
                        oi = ci
                        break
                    if (lp, lcy) >= (cp, ccy - 14.0):
                        oi = ci
                if has_check:
                    opt_check_ok[oi] = True
                if st and not is_moodle_noise_line(st):
                    opt_texts[oi].append(st)

        # Figures strictly before feedback
        q_figs = figs_in_range(fig_reg, mid, qp, qy, fb_page, fb_y - 4.0)
        fb_figs = figs_in_range(fig_reg, mid, fb_page, fb_y - 2.0, ep, ey - 4.0)
        stem_figs = []
        opt_fig_map: dict[int, tuple[int, dict[str, Any]]] = {}
        for fp, fg in q_figs:
            fcy = (fg["rectPt"][1] + fg["rectPt"][3]) / 2.0
            if (fp, fcy) < (fp0, fy0 - 14.0):
                stem_figs.append((fp, fg))
            else:
                best_ci = min(
                    range(len(opt_ctrls)),
                    key=lambda ci: (0 if opt_ctrls[ci][0] == fp else 10000) + abs(opt_ctrls[ci][1] - fcy),
                )
                if best_ci not in opt_fig_map:
                    opt_fig_map[best_ci] = (fp, fg)

        fig_refs = []
        seen_fid = set()
        for fp, fg in stem_figs:
            if fg["id"] not in seen_fid:
                seen_fid.add(fg["id"])
                fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="stem"))

        options = []
        for ci in range(len(opt_ctrls)):
            lbl = chr(ord("A") + ci)
            oid = f"opt-{lbl.lower()}"
            otxt = sanitize_no_pii(" ".join(opt_texts[ci]))
            otxt = re.sub(r"^[a-e]\.\s*", "", otxt).strip()
            obj: dict[str, Any] = {"id": oid, "label": lbl, "text": otxt or "Phương án minh họa theo hình đính kèm"}
            if ci in opt_fig_map:
                fp, fg = opt_fig_map[ci]
                obj["figureId"] = fg["id"]
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="option", opt_label=lbl))
            options.append(obj)

        fb_text = " ".join(clean_text(ln["text"]) for ln in fb_seg if not is_moodle_noise_line(ln["text"]))
        is_multi = "The correct answers are:" in fb_text
        m_fb = re.search(r"The correct answers?\s+(?:is|are):\s*(.*)$", fb_text)
        ans_raw = m_fb.group(1).strip() if m_fb else ""
        n_ans = norm_key(ans_raw)

        correct_ids: list[str] = []
        # 1. If feedback contains embedded answer image(s) (for image-only options!), match by SHA-256!
        if fb_figs and opt_fig_map:
            fb_shas = {fg["sha256"] for _, fg in fb_figs}
            for ci, (_, fg) in opt_fig_map.items():
                if fg["sha256"] in fb_shas:
                    oid = options[ci]["id"]
                    if oid not in correct_ids:
                        correct_ids.append(oid)
        # 2. Match by normalized text inside "The correct answer(s)..."
        if not correct_ids and n_ans:
            for o in options:
                nt = norm_key(o["text"])
                if nt and nt != norm_key("Phương án minh họa theo hình đính kèm"):
                    if nt in n_ans or (len(n_ans) >= 8 and n_ans == nt):
                        if o["id"] not in correct_ids:
                            correct_ids.append(o["id"])
        # 3. If single_choice still unmatched and FontAwesome green check icon matched on an option (on a "Your answer is correct" page!)
        if not correct_ids and any(opt_check_ok) and "Your answer is correct" in fb_text:
            for ci, ok in enumerate(opt_check_ok):
                if ok:
                    correct_ids.append(options[ci]["id"])
        # 4. Also check multi-line comma-split prefix match
        if not correct_ids and n_ans:
            best_o = None
            best_ov = 0.0
            a_toks = set(n_ans.split())
            for o in options:
                ot = set(norm_key(o["text"]).split())
                if not ot:
                    continue
                ov = len(a_toks & ot) / len(ot)
                if ov > best_ov and ov >= 0.7:
                    best_ov = ov
                    best_o = o["id"]
            if best_o:
                correct_ids.append(best_o)

        qtype = "multiple_choice" if (is_multi or len(correct_ids) > 1) else "single_choice"
        parsed_qs.append({
            "materialId": mid,
            "semester": "20242",
            "examId": "it3120-exam-20242-tongon1",
            "questionNumber": str(qnum),
            "pdfPage": qp,
            "sourceType": "ORIGINAL_QUIZ",
            "questionType": qtype,
            "stem": sanitize_no_pii(" ".join(stem_lines)),
            "options": options,
            "correctOptionIds": correct_ids,
            "verificationStatus": "VERIFIED" if correct_ids else "UNVERIFIED",
            "basis": "EMBEDDED_LMS_KEY" if correct_ids else "NO_KEY_AVAILABLE",
            "verificationNotes": (
                f"Đáp án chính thức từ phản hồi Moodle bài Tổng ôn 1 (27/05/2025, 17/20 điểm, tr. {fb_page})."
                if correct_ids else f"Không đối khớp tự động được phản hồi ảnh/text trên tr. {fb_page}."
            ),
            "figureRefs": fig_refs,
            "hasCombinedStrip": False,
            "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
            "figTypes": [fg["diagramType"] for _, fg in q_figs],
            "keyPage": fb_page,
        })
    doc.close()
    return parsed_qs


# ---------------------------------------------------------------------------
# PARSER 3: mat-027 (20251 Final — 11 MCQ scored 4.00/4.00 = 100%, 5 drag-drop)
# ---------------------------------------------------------------------------

def parse_mat027(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    mid = "it3120-mat-027"
    doc = fitz.open(raw_path)
    stream: list[dict[str, Any]] = []
    sel_dots_by_page: dict[int, list[fitz.Rect]] = defaultdict(list)

    for p in range(1, len(doc) + 1):
        pg = doc[p - 1]
        lns = merge_same_row_lines(page_lines_sorted(pg, min_y=25, max_y=pg.rect.height - 32))
        for ln in lns:
            ln["page"] = p
            stream.append(ln)
        for d in pg.get_drawings():
            fl = d.get("fill")
            r = d["rect"]
            if fl and len(fl) >= 3:
                if 3.0 <= r.width <= 8.5 and 3.0 <= r.height <= 8.5 and 0.38 <= fl[0] <= 0.54 and 0.38 <= fl[1] <= 0.54 and 0.38 <= fl[2] <= 0.54:
                    sel_dots_by_page[p].append(r)

    anchors = []
    for idx, ln in enumerate(stream):
        m = re.match(r"^Question\s+(\d+)\b", ln["text"].strip())
        if m and ln["rect"].x0 < 100:
            anchors.append((idx, int(m.group(1)), ln["page"], ln["rect"].y0))

    parsed_qs = []
    for ai, (s_idx, qnum, qp, qy) in enumerate(anchors):
        e_idx, ep, ey = (anchors[ai + 1][0], anchors[ai + 1][2], anchors[ai + 1][3]) if ai + 1 < len(anchors) else (len(stream), len(doc), 9999.0)
        seg = stream[s_idx + 1 : e_idx]
        opt_anchors = []
        for j, ln in enumerate(seg):
            st = clean_text(ln["text"])
            if is_moodle_noise_line(st):
                continue
            m = re.match(r"^([a-e])\.\s*(.*)$", st)
            if m and 75 <= ln["rect"].x0 <= 125:
                opt_anchors.append((j, m.group(1).upper(), m.group(2).strip(), ln["page"], ln["rect"].y0))
        if len(opt_anchors) < 2:
            # Drag-and-drop question (Q3, Q4, Q7, Q8, Q12) -> skipped cleanly and logged in missingQuestionNotes
            continue

        stem_lines = [clean_text(seg[j]["text"]) for j in range(0, opt_anchors[0][0]) if not is_moodle_noise_line(clean_text(seg[j]["text"]))]
        stem = sanitize_no_pii(" ".join(stem_lines))
        fp0, fy0 = opt_anchors[0][3], opt_anchors[0][4]
        q_figs = figs_in_range(fig_reg, mid, qp, qy, ep, ey - 4.0)
        stem_figs = []
        opt_fig_map: dict[str, tuple[int, dict[str, Any]]] = {}
        for fp, fg in q_figs:
            fcy = (fg["rectPt"][1] + fg["rectPt"][3]) / 2.0
            if (fp, fcy) < (fp0, fy0 - 10.0):
                stem_figs.append((fp, fg))
            else:
                best_lbl = min(
                    opt_anchors,
                    key=lambda oa: (0 if oa[3] == fp else 10000) + abs(oa[4] - fcy),
                )[1]
                if best_lbl not in opt_fig_map:
                    opt_fig_map[best_lbl] = (fp, fg)

        fig_refs = []
        seen_fid = set()
        for fp, fg in stem_figs:
            if fg["id"] not in seen_fid:
                seen_fid.add(fg["id"])
                fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="stem"))

        options = []
        for oi, (oj, lbl, first_txt, op, oy) in enumerate(opt_anchors):
            end_j = opt_anchors[oi + 1][0] if oi + 1 < len(opt_anchors) else len(seg)
            parts = [first_txt] if first_txt else []
            for k in range(oj + 1, end_j):
                st = clean_text(seg[k]["text"])
                if not is_moodle_noise_line(st):
                    parts.append(st)
            otxt = sanitize_no_pii(" ".join(parts))
            obj: dict[str, Any] = {"id": f"opt-{lbl.lower()}", "label": lbl, "text": otxt or "Phương án minh họa theo hình đính kèm"}
            if lbl in opt_fig_map:
                fp, fg = opt_fig_map[lbl]
                obj["figureId"] = fg["id"]
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="option", opt_label=lbl))
            options.append(obj)

        # Match selected grey radio dot (fill ~0.46) inside question range (4.00/4.00 = 100% score!)
        correct_ids = []
        for p in range(qp, ep + 1):
            for dr in sel_dots_by_page.get(p, []):
                dcy = (dr.y0 + dr.y1) / 2.0
                if p == qp and dcy < qy:
                    continue
                if p == ep and dcy > ey:
                    continue
                best_oa = min(opt_anchors, key=lambda oa: (0 if oa[3] == p else 10000) + abs((oa[4] + 6.0) - dcy))
                oid = f"opt-{best_oa[1].lower()}"
                if oid not in correct_ids:
                    correct_ids.append(oid)

        parsed_qs.append({
            "materialId": mid,
            "semester": "20251",
            "examId": "it3120-exam-20251-final",
            "questionNumber": str(qnum),
            "pdfPage": qp,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionType": "single_choice",
            "stem": stem,
            "options": options,
            "correctOptionIds": correct_ids,
            "verificationStatus": "VERIFIED" if len(correct_ids) == 1 else "UNVERIFIED",
            "basis": "EMBEDDED_LMS_KEY" if len(correct_ids) == 1 else "NO_KEY_AVAILABLE",
            "verificationNotes": (
                f"Xác minh vector nút radio đã chọn (#767676) trên bản review Moodle đạt 4.00/4.00 (100%, 0.25/0.25đ mỗi câu, ngày 30/01/2026, tr. {qp})."
            ),
            "figureRefs": fig_refs,
            "hasCombinedStrip": False,
            "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
            "figTypes": [fg["diagramType"] for _, fg in q_figs],
        })
    doc.close()
    return parsed_qs


# ---------------------------------------------------------------------------
# PARSER 4: mat-037 (20242 Tổng ôn 2 — 18 unanswered Moodle MCQs)
# ---------------------------------------------------------------------------

def parse_mat037(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    mid = "it3120-mat-037"
    doc = fitz.open(raw_path)
    stream: list[dict[str, Any]] = []
    for p in range(1, len(doc) + 1):
        pg = doc[p - 1]
        lns = merge_same_row_lines(page_lines_sorted(pg, min_y=22, max_y=pg.rect.height - 25))
        for ln in lns:
            ln["page"] = p
            stream.append(ln)

    anchors = []
    for idx, ln in enumerate(stream):
        m = re.match(r"^Question\s+(\d+)\b", ln["text"].strip())
        if m and ln["rect"].x0 < 85:
            anchors.append((idx, int(m.group(1)), ln["page"], ln["rect"].y0))

    parsed_qs = []
    for ai, (s_idx, qnum, qp, qy) in enumerate(anchors):
        e_idx, ep, ey = (anchors[ai + 1][0], anchors[ai + 1][2], anchors[ai + 1][3]) if ai + 1 < len(anchors) else (len(stream), len(doc), 9999.0)
        seg = stream[s_idx + 1 : e_idx]
        opt_anchors = []
        for j, ln in enumerate(seg):
            st = clean_text(ln["text"])
            if is_moodle_noise_line(st):
                continue
            m = re.match(r"^([a-e])\.\s*(.*)$", st)
            if m and 50 <= ln["rect"].x0 <= 105:
                opt_anchors.append((j, m.group(1).upper(), m.group(2).strip(), ln["page"], ln["rect"].y0))
        if len(opt_anchors) < 2:
            continue
        stem_lines = [clean_text(seg[j]["text"]) for j in range(0, opt_anchors[0][0]) if not is_moodle_noise_line(clean_text(seg[j]["text"]))]
        stem = sanitize_no_pii(" ".join(stem_lines))
        fp0, fy0 = opt_anchors[0][3], opt_anchors[0][4]
        q_figs = figs_in_range(fig_reg, mid, qp, qy, ep, ey - 4.0)
        stem_figs = []
        opt_fig_map: dict[str, tuple[int, dict[str, Any]]] = {}
        for fp, fg in q_figs:
            fcy = (fg["rectPt"][1] + fg["rectPt"][3]) / 2.0
            if (fp, fcy) < (fp0, fy0 - 8.0):
                stem_figs.append((fp, fg))
            else:
                best_lbl = min(opt_anchors, key=lambda oa: (0 if oa[3] == fp else 10000) + abs(oa[4] - fcy))[1]
                if best_lbl not in opt_fig_map:
                    opt_fig_map[best_lbl] = (fp, fg)
        fig_refs = []
        seen_fid = set()
        for fp, fg in stem_figs:
            if fg["id"] not in seen_fid:
                seen_fid.add(fg["id"])
                fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="stem"))
        options = []
        for oi, (oj, lbl, first_txt, op, oy) in enumerate(opt_anchors):
            end_j = opt_anchors[oi + 1][0] if oi + 1 < len(opt_anchors) else len(seg)
            parts = [first_txt] if first_txt else []
            for k in range(oj + 1, end_j):
                st = clean_text(seg[k]["text"])
                if not is_moodle_noise_line(st):
                    parts.append(st)
            otxt = sanitize_no_pii(" ".join(parts))
            obj: dict[str, Any] = {"id": f"opt-{lbl.lower()}", "label": lbl, "text": otxt or "Phương án minh họa theo hình đính kèm"}
            if lbl in opt_fig_map:
                fp, fg = opt_fig_map[lbl]
                obj["figureId"] = fg["id"]
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="option", opt_label=lbl))
            options.append(obj)

        # Detect checkboxes (multi) via square controls vs circles? Hint by wording
        is_multi = bool(re.search(r"chọn (?:các|tất cả|nhiều)|những .* nào\?", stem, re.I)) and any(w in stem.lower() for w in ("các phát biểu", "các yếu tố", "các chi tiết", "những thành phần", "chọn tất cả"))
        parsed_qs.append({
            "materialId": mid,
            "semester": "20242",
            "examId": "it3120-exam-20242-tongon2",
            "questionNumber": str(qnum),
            "pdfPage": qp,
            "sourceType": "ORIGINAL_QUIZ",
            "questionType": "multiple_choice" if is_multi else "single_choice",
            "stem": stem,
            "options": options,
            "correctOptionIds": [],
            "verificationStatus": "UNVERIFIED",
            "basis": "NO_KEY_AVAILABLE",
            "verificationNotes": f"Đề demo Tổng ôn 2 (27/02/2025, tr. {qp}) chưa có đáp án đi kèm.",
            "figureRefs": fig_refs,
            "hasCombinedStrip": False,
            "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
            "figTypes": [fg["diagramType"] for _, fg in q_figs],
        })
    doc.close()
    return parsed_qs


# ---------------------------------------------------------------------------
# PARSER 5: Word/Google Docs exam PDFs (mat-024, mat-025, mat-022, mat-032, mat-033, mat-034, mat-031)
# ---------------------------------------------------------------------------

def split_inline_options(line: str) -> list[tuple[str, str]]:
    """Split a line that may contain inline 'A. foo B. bar' or 'C. foo D. bar'."""
    parts = re.split(r"(?:^|\s{1,})([A-E])\.\s*", line.strip())
    if len(parts) < 3 or parts[0].strip():
        return []
    out = []
    for i in range(1, len(parts), 2):
        lbl = parts[i]
        txt = parts[i + 1].strip() if i + 1 < len(parts) else ""
        out.append((lbl, txt))
    return out


def extract_ink_choice_map(
    raw_path: str,
    page_start: int,
    page_end: int,
    q_spans: list[dict[str, Any]],
) -> dict[str, list[str]]:
    """Map PDF Ink annotation rectangles to the exact option label (A/B/C/D) inside each question's vertical band."""
    doc = fitz.open(raw_path)
    out: dict[str, list[str]] = defaultdict(list)
    for p in range(page_start, page_end + 1):
        pg = doc[p - 1]
        for a in (pg.annots() or []):
            if a.type[1] != "Ink":
                continue
            ar = a.rect
            if ar.width < 4 and ar.height < 4:
                continue
            # Ignore huge drawing underlines/boxes (>260pt wide)
            if ar.width > 260 or ar.height > 90:
                continue
            acy = (ar.y0 + ar.y1) / 2.0
            acx = (ar.x0 + ar.x1) / 2.0
            # Find enclosing question
            for qs in q_spans:
                if (qs["qp"], qs["qy"] - 6) <= (p, acy) <= (qs["ep"], qs["ey"] - 2):
                    # Try matching against explicit option text rects first
                    best_lbl = None
                    best_d = 45.0
                    for lbl, op, orect in qs["opt_rects"]:
                        if op != p:
                            continue
                        dx = max(orect.x0 - acx, 0.0, acx - orect.x1)
                        dy = max(orect.y0 - acy, 0.0, acy - orect.y1)
                        d = math.hypot(dx, dy)
                        if d < best_d:
                            best_d = d
                            best_lbl = lbl
                    # Fallback for 4-column horizontal image strip: divide strip width into A, B, C, D quarters!
                    if best_lbl is None and qs.get("strip_rect"):
                        sp, sr = qs["strip_rect"]
                        if sp == p and sr.y0 - 20 <= acy <= sr.y1 + 20 and sr.x0 - 15 <= acx <= sr.x1 + 15:
                            frac = max(0.0, min(0.999, (acx - sr.x0) / max(1.0, sr.width)))
                            best_lbl = chr(ord("A") + int(frac * 4))
                    # Fallback: direct text clip inside ink rect
                    if best_lbl is None:
                        inner = pg.get_text("text", clip=fitz.Rect(ar.x0 - 2, ar.y0 - 2, ar.x1 + 2, ar.y1 + 2)).strip()
                        m = re.match(r"^([A-D])\.?$", inner)
                        if m:
                            best_lbl = m.group(1)
                    if best_lbl and best_lbl not in out[qs["qnum"]]:
                        out[qs["qnum"]].append(best_lbl)
                    break
    doc.close()
    return dict(out)


def parse_word_exam_section(
    mid: str,
    raw_path: str,
    exam_id: str,
    semester: str,
    source_type: str,
    page_start: int,
    page_end: int,
    fig_reg: dict[tuple[str, int], list[dict[str, Any]]],
    stop_regex: str | None = None,
    q_header_regex: str = r"^Câu\s+(\d+)(?:[.:]\s*|\s*$)(.*)$",
    fix_glue: bool = False,
    official_keys: dict[str, list[str]] | None = None,
    official_notes: dict[str, str] | None = None,
    key_page: int | None = None,
    max_q: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    doc = fitz.open(raw_path)
    stream: list[dict[str, Any]] = []
    stopped = False
    for p in range(page_start, page_end + 1):
        if stopped:
            break
        pg = doc[p - 1]
        lns = merge_same_row_lines(page_lines_sorted(pg, min_y=15, max_y=pg.rect.height - 18), y_tol=4.0)
        for ln in lns:
            st = clean_text(ln["text"], fix_glue=fix_glue)
            if not st or re.match(r"^\d{1,2}$", st):
                continue
            if stop_regex and re.search(stop_regex, st, re.I):
                stopped = True
                # Keep sentinel for end position of last question
                stream.append({"page": p, "rect": ln["rect"], "text": "__STOP__", "spans": []})
                break
            ln["page"] = p
            ln["text"] = st
            stream.append(ln)
    doc.close()

    anchors = []
    stop_pos = (page_end, 9999.0)
    for idx, ln in enumerate(stream):
        if ln["text"] == "__STOP__":
            stop_pos = (ln["page"], ln["rect"].y0)
            break
        m = re.match(q_header_regex, ln["text"])
        if m:
            qn = int(m.group(1))
            if max_q and qn > max_q:
                continue
            rest = m.group(2).strip() if m.lastindex and m.lastindex >= 2 else ""
            anchors.append((idx, str(qn), rest, ln["page"], ln["rect"].y0))

    parsed_qs = []
    q_spans = []
    for ai, (s_idx, qnum, rest, qp, qy) in enumerate(anchors):
        if ai + 1 < len(anchors):
            e_idx = anchors[ai + 1][0]
            ep, ey = anchors[ai + 1][3], anchors[ai + 1][4]
        else:
            e_idx = len(stream) - (1 if stream and stream[-1]["text"] == "__STOP__" else 0)
            ep, ey = stop_pos

        seg = stream[s_idx + 1 : e_idx]
        stem_parts = [rest] if rest else []
        raw_opts: list[tuple[str, str, int, fitz.Rect]] = []
        in_opts = False

        for ln in seg:
            st = ln["text"]
            if st == "__STOP__":
                break
            # Check for inline multiple options on same row ("A. foo   B. bar")
            if re.match(r"^[A-E]\.\s*", st):
                in_opts = True
                inline = re.findall(r"(?:^|\s)([A-E])\.\s*(.*?)(?=(?:\s+[A-E]\.\s)|$)", st)
                if len(inline) >= 2:
                    # Estimate horizontal sub-rects for ink matching
                    total_w = ln["rect"].width
                    for ii, (olbl, otxt) in enumerate(inline):
                        sub_x0 = ln["rect"].x0 + (total_w * ii / len(inline))
                        sub_x1 = ln["rect"].x0 + (total_w * (ii + 1) / len(inline))
                        raw_opts.append((olbl, otxt.strip(), ln["page"], fitz.Rect(sub_x0, ln["rect"].y0, sub_x1, ln["rect"].y1)))
                else:
                    m_o = re.match(r"^([A-E])\.\s*(.*)$", st)
                    if m_o:
                        raw_opts.append((m_o.group(1), m_o.group(2).strip(), ln["page"], ln["rect"]))
            else:
                if in_opts and raw_opts:
                    # Continuation line of previous option
                    prev_l, prev_t, prev_p, prev_r = raw_opts[-1]
                    raw_opts[-1] = (prev_l, (prev_t + " " + st).strip(), prev_p, prev_r | ln["rect"])
                else:
                    stem_parts.append(st)

        stem = sanitize_no_pii(" ".join(p for p in stem_parts if p))
        q_figs = figs_in_range(fig_reg, mid, qp, qy, ep, ey - 3.0, y_pad=4.0)

        has_combined_strip = False
        strip_rect_info = None
        fig_refs = []
        seen_fid = set()
        options: list[dict[str, Any]] = []
        opt_rects_for_ink: list[tuple[str, int, fitz.Rect]] = []

        if len(raw_opts) >= 2:
            # Handle duplicate label typo (e.g. mat-032 Q1: A, B, C, C -> relabel A, B, C, D sequentially!)
            for oi, (_, otxt, op, orect) in enumerate(raw_opts):
                lbl = chr(ord("A") + oi)
                oid = f"opt-{lbl.lower()}"
                options.append({"id": oid, "label": lbl, "text": sanitize_no_pii(otxt) or f"Hình {lbl} trong sơ đồ câu hỏi"})
                opt_rects_for_ink.append((lbl, op, orect))
            # Assign figures: check if options are empty image options vs stem diagram(s)
            empty_opt_cnt = sum(1 for _, ot, _, _ in raw_opts if not ot.strip())
            if empty_opt_cnt >= 2 and len(q_figs) >= len(raw_opts):
                # Last len(raw_opts) figs map to options, preceding map to stem
                st_cnt = len(q_figs) - len(raw_opts)
                for fp, fg in q_figs[:st_cnt]:
                    if fg["id"] not in seen_fid:
                        seen_fid.add(fg["id"])
                        fig_refs.append(make_figure_ref(fg, mid, fp, qnum, role="stem"))
                for oi, (fp, fg) in enumerate(q_figs[st_cnt:]):
                    lbl = options[oi]["label"]
                    options[oi]["figureId"] = fg["id"]
                    options[oi]["text"] = "Phương án minh họa theo hình đính kèm"
                    if fg["id"] not in seen_fid:
                        seen_fid.add(fg["id"])
                        fig_refs.append(make_figure_ref(fg, mid, fp, qnum, role="option", opt_label=lbl))
            else:
                for fp, fg in q_figs:
                    if fg["id"] not in seen_fid:
                        seen_fid.add(fg["id"])
                        role = "strip" if (empty_opt_cnt >= 2 or fg.get("isStrip")) else "stem"
                        if role == "strip":
                            has_combined_strip = True
                            strip_rect_info = (fp, fitz.Rect(fg["rectPt"]))
                        fig_refs.append(make_figure_ref(fg, mid, fp, qnum, role=role))
        elif len(q_figs) >= 1:
            # Visual-only MCQ with 4 choices drawn inside a combined A|B|C|D strip image (e.g. mat-024 Q7/8/11/12/17/18, mat-025 Q3..11/14/15, mat-022!)
            has_combined_strip = True
            for fi, (fp, fg) in enumerate(q_figs):
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    is_last = (fi == len(q_figs) - 1)
                    fig_refs.append(make_figure_ref(fg, mid, fp, qnum, role="strip" if is_last else "stem"))
                    if is_last:
                        strip_rect_info = (fp, fitz.Rect(fg["rectPt"]))
            for oi in range(4):
                lbl = chr(ord("A") + oi)
                options.append({
                    "id": f"opt-{lbl.lower()}",
                    "label": lbl,
                    "text": f"Hình {lbl} trong sơ đồ câu hỏi",
                })
        else:
            continue  # Skip non-MCQ prompt with neither options nor visual choices

        q_spans.append({
            "qnum": qnum,
            "qp": qp,
            "qy": qy,
            "ep": ep,
            "ey": ey,
            "opt_rects": opt_rects_for_ink,
            "strip_rect": strip_rect_info,
        })

        correct_ids: list[str] = []
        status = "UNVERIFIED"
        basis = "NO_KEY_AVAILABLE"
        vnote = f"Đề gốc {exam_id} (tr. {qp}) không kèm bảng đáp án chính thức."
        if official_keys and qnum in official_keys:
            valid = {o["id"] for o in options}
            correct_ids = [f"opt-{lbl.lower()}" for lbl in official_keys[qnum] if f"opt-{lbl.lower()}" in valid]
            if correct_ids:
                status = "VERIFIED"
                basis = "OFFICIAL_KEY"
                vnote = f"Khớp bảng đáp án chính thức của giảng viên (tr. {key_page})."

        is_multi = (
            len(correct_ids) > 1
            or bool(re.search(r"\(chọn tất cả\)|\(chọn nhiều\)|chọn nhiều đáp án", stem, re.I))
        )
        parsed_qs.append({
            "materialId": mid,
            "semester": semester,
            "examId": exam_id,
            "questionNumber": qnum,
            "pdfPage": qp,
            "sourceType": source_type,
            "questionType": "multiple_choice" if is_multi else "single_choice",
            "stem": stem,
            "options": options,
            "correctOptionIds": correct_ids,
            "verificationStatus": status,
            "basis": basis,
            "verificationNotes": vnote,
            "officialNote": (official_notes or {}).get(qnum),
            "figureRefs": fig_refs,
            "hasCombinedStrip": has_combined_strip,
            "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
            "figTypes": [fg["diagramType"] for _, fg in q_figs],
            "keyPage": key_page if official_keys and qnum in official_keys else None,
        })

    return parsed_qs, q_spans


# ---------------------------------------------------------------------------
# PARSER 6: mat-023 (20222 Kíp 3 — 2 daotao.ai versions: p1-9 & p12-20, 47 unique MCQ)
# ---------------------------------------------------------------------------

def parse_mat023(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[tuple[str, str, int, int, list[dict[str, Any]]]]:
    mid = "it3120-mat-023"
    doc = fitz.open(raw_path)
    versions = [
        ("it3120-exam-20222-kip3-a", "Đề thi cuối kỳ IT3120 — Kỳ 20222 (Kíp 3 — Bản A)", 1, 9),
        ("it3120-exam-20222-kip3-b", "Đề thi cuối kỳ IT3120 — Kỳ 20222 (Kíp 3 — Bản B)", 12, 20),
    ]
    out_all = []
    for exam_id, title, ps, pe in versions:
        stream: list[dict[str, Any]] = []
        controls_by_page: dict[int, list[tuple[float, bool]]] = defaultdict(list)  # (cy, is_square)
        marks_by_page: dict[int, list[tuple[fitz.Rect, str]]] = defaultdict(list)

        for p in range(ps, pe + 1):
            pg = doc[p - 1]
            # Main pane starts at x0 >= 250; exclude top/bottom browser header/footer
            lns = merge_same_row_lines(page_lines_sorted(pg, min_y=28, max_y=pg.rect.height - 32, min_x=250), y_tol=4.5)
            for ln in lns:
                ln["page"] = p
                stream.append(ln)
            ys = []
            for d in pg.get_drawings():
                r = d["rect"]
                fl = d.get("fill")
                if 8.0 <= r.width <= 18.0 and 8.0 <= r.height <= 18.0 and 262 <= r.x0 <= 285:
                    cy = (r.y0 + r.y1) / 2.0
                    if not any(abs(cy - ey) < 8.0 for ey, _ in ys):
                        ys.append((cy, False))
                # Vector yellow highlight fill (1.0, 0.94, 0.4)
                if fl and len(fl) >= 3 and fl[0] >= 0.9 and fl[1] >= 0.85 and fl[2] <= 0.55 and r.x0 >= 250 and r.width >= 15 and 6 <= r.height <= 40:
                    marks_by_page[p].append((r, "vector_hl"))
            controls_by_page[p] = sorted(ys)
            for a in (pg.annots() or []):
                at = a.type[1]
                if at in ("Highlight", "Ink") and a.rect.x0 >= 250:
                    if at == "Ink" and (a.rect.width > 350 or (a.rect.width < 4 and a.rect.height < 4)):
                        continue
                    marks_by_page[p].append((a.rect, at.lower()))

        anchors = []
        for idx, ln in enumerate(stream):
            m = re.match(r"^Câu hỏi #([0-9a-f]+)\b", clean_text(ln["text"]), re.I)
            if m:
                anchors.append((idx, m.group(1).lower(), ln["page"], ln["rect"].y0))

        parsed_qs = []
        for ai, (s_idx, hex_id, qp, qy) in enumerate(anchors):
            e_idx, ep, ey = (anchors[ai + 1][0], anchors[ai + 1][2], anchors[ai + 1][3]) if ai + 1 < len(anchors) else (len(stream), pe, 9999.0)
            seg = stream[s_idx + 1 : e_idx]
            opt_ctrls: list[tuple[int, float]] = []
            for p in range(qp, ep + 1):
                for cy, _ in controls_by_page.get(p, []):
                    if p == qp and cy < qy:
                        continue
                    if p == ep and cy > ey - 4:
                        continue
                    opt_ctrls.append((p, cy))
            if len(opt_ctrls) < 2:
                continue

            fp0, fy0 = opt_ctrls[0]
            stem_lines = []
            opt_lines: list[list[tuple[str, int, fitz.Rect]]] = [[] for _ in opt_ctrls]
            is_multi = False
            for ln in seg:
                st = clean_text(ln["text"])
                if not st or re.match(r"^[\d.]+\s*điểm\s*\(", st) or st in ("Gửi", "Lưu", "Đặt lại", "Phần trắc nghiệm"):
                    continue
                if "bạn đang tham gia" in st.lower() or "đồng hồ ở bên phải" in st.lower() or "hiển thị rút gọn" in st.lower() or "kết thúc bài thi" in st.lower():
                    continue
                if "(chọn nhiều" in st.lower():
                    is_multi = True
                    continue
                if "(chọn một" in st.lower():
                    continue
                lp = ln["page"]
                lcy = (ln["rect"].y0 + ln["rect"].y1) / 2.0
                if (lp, lcy) < (fp0, fy0 - 12.0):
                    stem_lines.append(st)
                else:
                    oi = 0
                    for ci, (cp, ccy) in enumerate(opt_ctrls):
                        np, ncy = opt_ctrls[ci + 1] if ci + 1 < len(opt_ctrls) else (ep, ey)
                        if (cp, ccy - 14.0) <= (lp, lcy) < (np, ncy - 12.0):
                            oi = ci
                            break
                        if (lp, lcy) >= (cp, ccy - 14.0):
                            oi = ci
                    opt_lines[oi].append((st, lp, ln["rect"]))

            q_figs = figs_in_range(fig_reg, mid, qp, qy, ep, ey - 4.0)
            fig_refs = []
            seen_fid = set()
            for fp, fg in q_figs:
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, f"{ai+1} (#{hex_id})", role="stem"))

            options = []
            marked_opts: list[str] = []
            for ci in range(len(opt_ctrls)):
                otxt = sanitize_no_pii(" ".join(x[0] for x in opt_lines[ci]))
                # Skip stray empty decorative vector square controls (e.g. mat-023 p8 top divider box before real A-D options)
                if not otxt:
                    continue
                lbl = chr(ord("A") + len(options))
                oid = f"opt-{lbl.lower()}"
                options.append({"id": oid, "label": lbl, "text": otxt})
                # Check if student highlight/ink overlaps this option
                for _, lp, orect in opt_lines[ci]:
                    for mrect, _ in marks_by_page.get(lp, []):
                        inter = orect & fitz.Rect(mrect.x0 - 20, mrect.y0 - 4, mrect.x1 + 4, mrect.y1 + 4)
                        if not inter.is_empty and oid not in marked_opts:
                            marked_opts.append(oid)

            stem = sanitize_no_pii(" ".join(stem_lines))
            if not stem or len(options) < 2:
                continue

            # Student highlights/inks -> PROVISIONAL (if single mark for single_choice, or >=1 for multi); NEVER VERIFIED!
            if is_multi and marked_opts:
                status = "PROVISIONAL"
                cids = marked_opts
                basis = "COMMUNITY_OR_STUDENT_KEY"
                vnote = f"Ghi chú highlight/mực sinh viên trên đề daotao.ai CK 20222 (Câu hỏi #{hex_id}, tr. {qp}); chưa có đáp án chính thức."
            elif not is_multi and len(marked_opts) == 1:
                status = "PROVISIONAL"
                cids = marked_opts
                basis = "COMMUNITY_OR_STUDENT_KEY"
                vnote = f"1 phương án được sinh viên highlight/khoanh trên đề daotao.ai CK 20222 (Câu hỏi #{hex_id}, tr. {qp}); chưa có đáp án chính thức."
            else:
                status = "UNVERIFIED"
                cids = []
                basis = "NO_KEY_AVAILABLE"
                vnote = (
                    f"Có {len(marked_opts)} đánh dấu highlight/mực chồng chéo trên cùng câu đơn chọn (#{hex_id}, tr. {qp}) — giữ UNVERIFIED."
                    if len(marked_opts) > 1
                    else f"Đề daotao.ai CK 20222 (#{hex_id}, tr. {qp}) chưa có đáp án xác nhận."
                )

            parsed_qs.append({
                "materialId": mid,
                "semester": "20222",
                "examId": exam_id,
                "questionNumber": str(ai + 1),
                "hexId": hex_id,
                "pdfPage": qp,
                "sourceType": "ORIGINAL_FINAL_EXAM",
                "questionType": "multiple_choice" if is_multi else "single_choice",
                "stem": stem,
                "options": options,
                "correctOptionIds": cids,
                "verificationStatus": status,
                "basis": basis,
                "verificationNotes": vnote,
                "figureRefs": fig_refs,
                "hasCombinedStrip": False,
                "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
                "figTypes": [fg["diagramType"] for _, fg in q_figs],
            })
        out_all.append((exam_id, title, ps, pe, parsed_qs))
    doc.close()
    return out_all


# ---------------------------------------------------------------------------
# PARSER 7: mat-035 (20242 Thi thử Kíp 3 — 20 daotao.ai MCQs, p1..p22; p7 blank)
# ---------------------------------------------------------------------------

def parse_mat035(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    mid = "it3120-mat-035"
    doc = fitz.open(raw_path)
    # Pages 1..22 contain MCQ Câu 1..20 (p7 is blank, p9 is image continuation of p8 Câu 7!). Pages 23..26 are essay Câu 1..3.
    q_pages: dict[int, list[int]] = defaultdict(list)
    last_q = None
    for p in range(1, 24):
        pg = doc[p - 1]
        t = pg.get_text("text")
        m = re.search(r"Thử kíp 3 Trắc nghiệm\s*\n\s*Câu\s+(\d+)", t)
        if not m and "Tự luận" not in t:
            m = re.search(r"^Câu\s+(\d+)\s*\n\s*(?:Blank Common Problem|[\d.]+\s*điểm)", t, re.M)
        if m:
            last_q = int(m.group(1))
            q_pages[last_q].append(p)
        elif p == 9 and last_q is not None:
            # p9 has 2 clean UML generalization images continuing Câu 7!
            q_pages[last_q].append(p)
        elif len(t.strip()) > 30 and last_q is not None:
            q_pages[last_q].append(p)

    parsed_qs = []
    for qnum in sorted(q_pages.keys()):
        plist = q_pages[qnum]
        first_p = plist[0]
        # Gather content lines below the "1 điểm (...)" header on first page, and full page on continuation pages
        opt_ctrls: list[tuple[int, float, bool]] = []  # (page, cy, is_blue_selected)
        body_lines: list[dict[str, Any]] = []
        start_y_first = 480.0

        for pi, p in enumerate(plist):
            pg = doc[p - 1]
            lns = merge_same_row_lines(page_lines_sorted(pg, min_y=15, max_y=pg.rect.height - 20), y_tol=4.5)
            min_y = 20.0
            max_y = pg.rect.height - 20.0
            if pi == 0:
                for ln in lns:
                    if re.search(r"điểm\s*\(có tích lũy", ln["text"]):
                        min_y = ln["rect"].y1 + 2.0
                        start_y_first = min_y
                        break
                else:
                    min_y = 580.0
                    start_y_first = min_y
            for ln in lns:
                st = clean_text(ln["text"])
                if st in ("Gửi", "Câu trả lời đã được gửi.") and ln["rect"].y0 > min_y:
                    max_y = min(max_y, ln["rect"].y0 - 2.0)
            for ln in lns:
                if ln["rect"].y0 < min_y or ln["rect"].y0 >= max_y:
                    continue
                st = clean_text(ln["text"])
                if not st or "@" in st or re.match(r"^20\d{6}$", st):
                    continue
                if any(k in st for k in ("Kết Thúc Bài Thi", "Bạn đang tham gia", "Blank Common Problem", "Hiển thị rút gọn", "điều kiện tiên quyết")):
                    continue
                ln["page"] = p
                ln["text"] = st
                body_lines.append(ln)

            # Radio/checkbox controls + blue selected dots (fill ~ (0.0, 0.47, 0.83))
            outer_ys: list[float] = []
            blue_ys: list[float] = []
            for d in pg.get_drawings():
                r = d["rect"]
                fl = d.get("fill")
                if r.y0 < min_y - 4 or r.y0 >= max_y or r.x0 > 120:
                    continue
                if 7.0 <= r.width <= 18.0 and 7.0 <= r.height <= 18.0:
                    cy = (r.y0 + r.y1) / 2.0
                    if not any(abs(cy - ey) < 10.0 for ey in outer_ys):
                        outer_ys.append(cy)
                if fl and len(fl) >= 3 and fl[0] <= 0.12 and 0.35 <= fl[1] <= 0.58 and fl[2] >= 0.72 and 3.0 <= r.width <= 16.0:
                    blue_ys.append((r.y0 + r.y1) / 2.0)
            for cy in sorted(outer_ys):
                is_sel = any(abs(cy - by) < 10.0 for by in blue_ys)
                opt_ctrls.append((p, cy, is_sel))

        if len(opt_ctrls) < 2:
            continue

        fp0, fy0, _ = opt_ctrls[0]
        stem_lines = []
        opt_texts: list[list[str]] = [[] for _ in opt_ctrls]
        is_multi = False
        for ln in body_lines:
            st = ln["text"]
            if "(chọn nhiều" in st.lower():
                is_multi = True
                continue
            if "(chọn một" in st.lower():
                continue
            lp = ln["page"]
            lcy = (ln["rect"].y0 + ln["rect"].y1) / 2.0
            if (lp, lcy) < (fp0, fy0 - 16.0):
                stem_lines.append(st)
            else:
                best_ci = 0
                for ci, (cp, ccy, _) in enumerate(opt_ctrls):
                    np, ncy = (opt_ctrls[ci + 1][0], opt_ctrls[ci + 1][1]) if ci + 1 < len(opt_ctrls) else (plist[-1], 9999.0)
                    if (cp, ccy - 18.0) <= (lp, lcy) < (np, ncy - 16.0):
                        best_ci = ci
                        break
                    if (lp, lcy) >= (cp, ccy - 18.0):
                        best_ci = ci
                opt_texts[best_ci].append(st)

        # Figures
        q_figs = []
        for pi, p in enumerate(plist):
            for fg in fig_reg.get((mid, p), []):
                if pi == 0 and fg["rectPt"][3] < start_y_first - 8:
                    continue
                q_figs.append((p, fg))

        stem_figs = []
        opt_fig_map: dict[int, tuple[int, dict[str, Any]]] = {}
        for fp, fg in q_figs:
            fcy = (fg["rectPt"][1] + fg["rectPt"][3]) / 2.0
            if (fp, fcy) < (fp0, fy0 - 16.0):
                stem_figs.append((fp, fg))
            else:
                best_ci = min(range(len(opt_ctrls)), key=lambda ci: (0 if opt_ctrls[ci][0] == fp else 10000) + abs(opt_ctrls[ci][1] - fcy))
                if best_ci not in opt_fig_map:
                    opt_fig_map[best_ci] = (fp, fg)

        fig_refs = []
        seen_fid = set()
        for fp, fg in stem_figs:
            if fg["id"] not in seen_fid:
                seen_fid.add(fg["id"])
                fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="stem"))

        options = []
        sel_ids = []
        for ci, (_, _, is_sel) in enumerate(opt_ctrls):
            lbl = chr(ord("A") + ci)
            oid = f"opt-{lbl.lower()}"
            otxt = sanitize_no_pii(" ".join(opt_texts[ci]))
            obj: dict[str, Any] = {"id": oid, "label": lbl, "text": otxt or "Phương án minh họa theo hình đính kèm"}
            if ci in opt_fig_map:
                fp, fg = opt_fig_map[ci]
                obj["figureId"] = fg["id"]
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, str(qnum), role="option", opt_label=lbl))
            options.append(obj)
            if is_sel:
                sel_ids.append(oid)

        stem = sanitize_no_pii(" ".join(stem_lines))
        if not stem:
            continue
        if len(sel_ids) > 1:
            is_multi = True
        status = "PROVISIONAL" if sel_ids else "UNVERIFIED"
        basis = "COMMUNITY_OR_STUDENT_KEY" if sel_ids else "NO_KEY_AVAILABLE"
        vnote = (
            f"Phương án chọn bởi sinh viên (radio xanh #0077d4, bài thi thử chưa hiển thị điểm, tr. {first_p})."
            if sel_ids else f"Bài thi thử 20242 (tr. {first_p}) chưa có đáp án chính thức."
        )
        parsed_qs.append({
            "materialId": mid,
            "semester": "20242",
            "examId": "it3120-exam-20242-mock",
            "questionNumber": str(qnum),
            "pdfPage": first_p,
            "sourceType": "ORIGINAL_QUIZ",
            "questionType": "multiple_choice" if is_multi else "single_choice",
            "stem": stem,
            "options": options,
            "correctOptionIds": sel_ids,
            "verificationStatus": status,
            "basis": basis,
            "verificationNotes": vnote,
            "figureRefs": fig_refs,
            "hasCombinedStrip": False,
            "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
            "figTypes": [fg["diagramType"] for _, fg in q_figs],
        })
    doc.close()
    return parsed_qs


# ---------------------------------------------------------------------------
# PARSER 8: mat-020 (20211 Online Final OCR scan — clean text-only MCQs)
# ---------------------------------------------------------------------------

def parse_mat020_ocr() -> tuple[list[dict[str, Any]], list[int]]:
    mid = "it3120-mat-020"
    ocr_path = OCR_DIR / "it3120-mat-020.json"
    if not ocr_path.exists():
        return [], list(range(1, 47))
    data = json.loads(ocr_path.read_text(encoding="utf-8"))
    parsed_qs = []
    skipped_pages = []
    diagram_kw = ("hình vẽ sau", "hình về sau", "hình sau", "sơ đồ sau", "sơ đỗ sau", "biểu đồ sau", "biểu đò sau", "trong hình", "sơ đồ ca sử dụng sau", "sơ đồ lớp sau", "sơ đồ trình tự sau", "foobar")

    for pg in data.get("pages", []):
        pnum = int(pg["page"])
        txt = clean_text(pg.get("text", ""))
        conf = float(pg.get("avgConfidence", 0.0))
        low = txt.lower()
        if conf < 0.85 or any(k in low for k in diagram_kw):
            skipped_pages.append(pnum)
            continue
        # Strip noisy Moodle scan headers before stem
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        # Find "Select one" anchor separating stem and options a./b./c./d.
        sel_idx = None
        for i, ln in enumerate(lines):
            if re.search(r"select one", ln, re.I):
                sel_idx = i
                break
        if sel_idx is None:
            skipped_pages.append(pnum)
            continue
        # Extract stem lines after "out of" / "saved" / "Time left"
        start_i = 0
        for i in range(sel_idx):
            if re.search(r"out of|time left|answer saved|question\s+\d+|thiết kế hệ thống|tiet ke|moodle", lines[i], re.I):
                start_i = i + 1
        stem = sanitize_no_pii(" ".join(lines[start_i:sel_idx]))
        # Clean stray leading question junk
        stem = re.sub(r"^(?:\d+[\.,]?\d*\s*)+", "", stem).strip()
        if len(stem) < 25:
            skipped_pages.append(pnum)
            continue

        # Parse options after "Select one"
        opt_blob = "\n".join(lines[sel_idx + 1 :])
        # Stop at footer buttons ("Clear my choice", "Previous page", "Next page")
        opt_blob = re.split(r"(?:Clear my choice|Previous page|Next page|Finish attempt)", opt_blob, flags=re.I)[0]
        # Clean bullet glyphs before a. b. c. d.
        opt_blob = re.sub(r"[•○●oO0]\s*([a-d])\.", r"\n\1.", opt_blob)
        matches = list(re.finditer(r"(?:^|\n)\s*([a-d])\.\s*", opt_blob))
        if len(matches) < 4:
            skipped_pages.append(pnum)
            continue
        opts = []
        seen_l = set()
        for mi, m in enumerate(matches):
            lbl = m.group(1).upper()
            if lbl in seen_l:
                continue
            seen_l.add(lbl)
            st_i = m.end()
            en_i = matches[mi + 1].start() if mi + 1 < len(matches) else len(opt_blob)
            otxt = sanitize_no_pii(re.sub(r"\s+", " ", opt_blob[st_i:en_i]).strip())
            if otxt:
                opts.append({"id": f"opt-{lbl.lower()}", "label": lbl, "text": otxt})
        if len(opts) != 4:
            skipped_pages.append(pnum)
            continue
        # Ensure labels A, B, C, D sequential
        if [o["label"] for o in opts] != ["A", "B", "C", "D"]:
            skipped_pages.append(pnum)
            continue
        # Skip heavy garbled OCR
        if any(len(o["text"]) < 2 for o in opts):
            skipped_pages.append(pnum)
            continue

        parsed_qs.append({
            "materialId": mid,
            "semester": "20211",
            "examId": "it3120-exam-20211-final",
            "questionNumber": f"p{pnum}",
            "pdfPage": pnum,
            "sourceType": "ORIGINAL_FINAL_EXAM",
            "questionType": "single_choice",
            "stem": stem,
            "options": opts,
            "correctOptionIds": [],
            "verificationStatus": "UNVERIFIED",
            "basis": "NO_KEY_AVAILABLE",
            "verificationNotes": f"Trích từ OCR Vision trang ảnh scan Moodle CK 20211 (tr. {pnum}, conf={conf:.2f}); ảnh gốc không kèm điểm số chính thức.",
            "figureRefs": [],
            "hasCombinedStrip": False,
            "figShas": [],
            "figTypes": [],
            "fromOcr": True,
        })
    return parsed_qs, skipped_pages


# ---------------------------------------------------------------------------
# PARSER 9: mat-029 (20242 Giữa kỳ — supplementary pool, NO standalone exam!)
# ---------------------------------------------------------------------------

def parse_mat029_supplementary(raw_path: str, fig_reg: dict[tuple[str, int], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    mid = "it3120-mat-029"
    doc = fitz.open(raw_path)
    papers = [(1, 4, "d1"), (5, 8, "d2"), (9, 13, "d3"), (14, 16, "d4")]
    out = []
    for ps, pe, tag in papers:
        stream: list[dict[str, Any]] = []
        hl_by_page: dict[int, list[fitz.Rect]] = defaultdict(list)
        for p in range(ps, pe + 1):
            pg = doc[p - 1]
            # Handle 2-column layout? Wait earlier probe showed x0=[30, 190, 240] — single column or 2-col table! Check page width 595
            lns = merge_same_row_lines(page_lines_sorted(pg, min_y=15, max_y=pg.rect.height - 15), y_tol=3.8)
            for ln in lns:
                ln["page"] = p
                ln["hasRed"] = any(
                    ((s.get("color", 0) >> 16) & 0xFF) >= 180 and ((s.get("color", 0) >> 8) & 0xFF) <= 60
                    for s in ln["spans"] if s.get("text", "").strip()
                )
                stream.append(ln)
            for d in pg.get_drawings():
                fl = d.get("fill")
                r = d["rect"]
                if fl and len(fl) >= 3 and fl[0] >= 0.9 and fl[1] >= 0.9 and fl[2] <= 0.25 and r.width >= 15 and 6 <= r.height <= 30:
                    hl_by_page[p].append(r)

        anchors = []
        for idx, ln in enumerate(stream):
            m = re.match(r"^Q(\d+)\s*[:.]\s*(.*)$", clean_text(ln["text"]))
            if m:
                anchors.append((idx, int(m.group(1)), m.group(2).strip(), ln["page"], ln["rect"].y0))

        for ai, (s_idx, qnum, rest, qp, qy) in enumerate(anchors):
            e_idx, ep, ey = (anchors[ai + 1][0], anchors[ai + 1][3], anchors[ai + 1][4]) if ai + 1 < len(anchors) else (len(stream), pe, 9999.0)
            seg = stream[s_idx + 1 : e_idx]
            # Skip questions on pages that reference missing inline diagram if not unambiguous
            q_figs = figs_in_range(fig_reg, mid, qp, qy, ep, ey - 3.0)
            stem_parts = [rest] if rest else []
            opts_raw: list[dict[str, Any]] = []
            in_opts = False
            for ln in seg:
                st = clean_text(ln["text"])
                if not st or st.startswith("ĐỀ THI GIỮA KỲ") or st.startswith("NGÀY ") or st.startswith("LỚP ") or st.startswith("THỜI GIAN"):
                    continue
                is_hl = any(
                    not (ln["rect"] & hr).is_empty and ((ln["rect"] & hr).width * (ln["rect"] & hr).height) / max(1.0, ln["rect"].width * ln["rect"].height) >= 0.25
                    for hr in hl_by_page.get(ln["page"], [])
                )
                m_o = re.match(r"^([A-E])\.\s*(.+)$", st)
                if m_o:
                    in_opts = True
                    opts_raw.append({
                        "lbl": m_o.group(1),
                        "text": m_o.group(2).strip(),
                        "hl": is_hl,
                        "red": ln["hasRed"],
                        "page": ln["page"],
                    })
                elif in_opts and opts_raw:
                    opts_raw[-1]["text"] += " " + st
                    opts_raw[-1]["hl"] = opts_raw[-1]["hl"] or is_hl
                    opts_raw[-1]["red"] = opts_raw[-1]["red"] or ln["hasRed"]
                else:
                    stem_parts.append(st)

            if len(opts_raw) < 3 or len(opts_raw) > 5:
                continue
            stem = sanitize_no_pii(" ".join(p for p in stem_parts if p))
            if len(stem) < 20:
                continue
            # Keep only cleanly parsed questions (skip if diagram referenced in text but 0 figs found)
            if not q_figs and re.search(r"hình (?:vẽ )?(?:sau|dưới|bên)|sơ đồ (?:sau|dưới|bên)|biểu đồ (?:sau|dưới|bên)|đoạn mã sau", stem, re.I):
                continue

            options = []
            hl_ids = []
            red_ids = []
            for oi, ro in enumerate(opts_raw):
                lbl = chr(ord("A") + oi)
                oid = f"opt-{lbl.lower()}"
                options.append({"id": oid, "label": lbl, "text": sanitize_no_pii(ro["text"])})
                if ro["hl"]:
                    hl_ids.append(oid)
                if ro["red"]:
                    red_ids.append(oid)

            # Skip if entire question was printed in red (like Q21/Q33 highlight notice)
            if len(red_ids) == len(options):
                red_ids = []

            fig_refs = []
            seen_fid = set()
            for fp, fg in q_figs:
                if fg["id"] not in seen_fid:
                    seen_fid.add(fg["id"])
                    fig_refs.append(make_figure_ref(fg, mid, fp, f"{tag.upper()}-Q{qnum}", role="stem"))

            competing = None
            if len(hl_ids) == 1 and len(red_ids) == 1 and hl_ids != red_ids:
                status = "CONFLICTING"
                cids = []
                basis = "CONFLICTING_SOURCES"
                vnote = f"Trên đề giữa kỳ bổ trợ 20242 ({tag.upper()} Q{qnum}, tr. {qp}), tô vàng (#ffff00) và chữ đỏ (#ee0000) chỉ hai phương án khác nhau."
                competing = [
                    {
                        "optionIds": hl_ids,
                        "sourceLabel": f"Tô vàng (#ffff00) trong giữa kì 20242 ({tag.upper()} Q{qnum})",
                        "materialId": mid,
                        "pdfPage": qp,
                        "rationale": "Phương án được tô nền vàng trong bản PDF cộng đồng.",
                    },
                    {
                        "optionIds": red_ids,
                        "sourceLabel": f"Chữ đỏ (#ee0000) trong giữa kì 20242 ({tag.upper()} Q{qnum})",
                        "materialId": mid,
                        "pdfPage": qp,
                        "rationale": "Phương án được tô chữ màu đỏ trong cùng bản PDF.",
                    },
                ]
            elif len(hl_ids) == 1:
                status = "PROVISIONAL"
                cids = hl_ids
                basis = "COMMUNITY_OR_STUDENT_KEY"
                vnote = f"Đáp án tạm tính từ tô vàng (#ffff00) trên đề giữa kỳ bổ trợ 20242 ({tag.upper()} Q{qnum}, tr. {qp}); cần đối chiếu slide."
            elif len(red_ids) == 1 and not hl_ids:
                status = "PROVISIONAL"
                cids = red_ids
                basis = "COMMUNITY_OR_STUDENT_KEY"
                vnote = f"Đáp án tạm tính từ chữ đỏ (#ee0000) trên đề giữa kỳ bổ trợ 20242 ({tag.upper()} Q{qnum}, tr. {qp}); cần đối chiếu slide."
            else:
                continue  # For supplementary midterm pool, curate only clearly single-marked or conflicting items!

            out.append({
                "materialId": mid,
                "semester": "20242",
                "examId": None,  # NO standalone midterm exam!
                "questionNumber": f"{tag.upper()}-Q{qnum}",
                "pdfPage": qp,
                "sourceType": "ORIGINAL_OTHER_SOURCE",
                "questionType": "single_choice",
                "stem": stem,
                "options": options,
                "correctOptionIds": cids,
                "verificationStatus": status,
                "basis": basis,
                "verificationNotes": vnote,
                "competingAnswers": competing,
                "figureRefs": fig_refs,
                "hasCombinedStrip": False,
                "figShas": sorted(fg["sha256"][:12] for _, fg in q_figs),
                "figTypes": [fg["diagramType"] for _, fg in q_figs],
                "extraTags": ["midterm-supplementary"],
            })
    doc.close()
    return out


# ---------------------------------------------------------------------------
# Curated small slide-grounded GENERATED_PRACTICE ONLY for chapters with < 5 VERIFIED Qs
# (NEVER placed inside any OriginalExam.questionOrder!)
# ---------------------------------------------------------------------------

GENERATED_RESERVE: list[dict[str, Any]] = [
    {
        "id": "it3120-q-gen-001",
        "topicId": "it3120-tp-feasibility-planning",
        "stem": "Trong phân tích khả thi (Feasibility Analysis) của pha Lập kế hoạch (Slide l02), ba khía cạnh đánh giá chính bao gồm những gì?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Khả thi kỹ thuật, khả thi kinh tế và khả thi tổ chức"},
            {"id": "opt-b", "label": "B", "text": "Khả thi giao diện, khả thi thuật toán và khả thi phần cứng"},
            {"id": "opt-c", "label": "C", "text": "Khả thi bảo mật, khả thi kiểm thử và khả thi bảo trì"},
            {"id": "opt-d", "label": "D", "text": "Khả thi cơ sở dữ liệu, khả thi mạng và khả thi nhân sự"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 7,
        "materialId": "it3120-mat-003",
        "difficulty": "FOUNDATION",
        "note": "Slide l02-Planning.pdf tr. 7 định nghĩa 3 chiều đánh giá khả thi: Kỹ thuật (Technical), Kinh tế (Economic) và Tổ chức (Organizational).",
    },
    {
        "id": "it3120-q-gen-002",
        "topicId": "it3120-tp-feasibility-planning",
        "stem": "Một dự án hệ thống thông tin có tổng lợi ích hiện tại quy đổi (PV of Benefits) là $1200$ triệu đồng và tổng chi phí hiện tại quy đổi (PV of Costs) là $1000$ triệu đồng. Giá trị $\\text{ROI}$ (Return on Investment) của dự án bằng bao nhiêu?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "$16.7\\%$"},
            {"id": "opt-b", "label": "B", "text": "$20\\%$"},
            {"id": "opt-c", "label": "C", "text": "$83.3\\%$"},
            {"id": "opt-d", "label": "D", "text": "$120\\%$"},
        ],
        "correctOptionIds": ["opt-b"],
        "slidePage": 10,
        "materialId": "it3120-mat-003",
        "difficulty": "STANDARD",
        "note": "Theo Slide l02-Planning.pdf tr. 10: $\\text{NPV} = 1200 - 1000 = 200$ triệu; $\\text{ROI} = \\frac{1200 - 1000}{1000} \\times 100\\% = 20\\%$.",
    },
    {
        "id": "it3120-q-gen-003",
        "topicId": "it3120-tp-feasibility-planning",
        "stem": "Trong đánh giá khả thi kinh tế (Slide l02), một dự án có giá trị hiện tại ròng $\\text{NPV} = \\sum \\text{PV}(\\text{Benefits}) - \\sum \\text{PV}(\\text{Costs}) > 0$ cho biết điều gì?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Dự án sinh lợi về mặt tài chính sau khi đã chiết khấu theo giá trị thời gian của tiền"},
            {"id": "opt-b", "label": "B", "text": "Dự án không có rủi ro kỹ thuật khi triển khai"},
            {"id": "opt-c", "label": "C", "text": "Chi phí phát triển bằng đúng doanh thu năm đầu tiên"},
            {"id": "opt-d", "label": "D", "text": "Người dùng chắc chắn chấp nhận sử dụng hệ thống mới"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 10,
        "materialId": "it3120-mat-003",
        "difficulty": "FOUNDATION",
        "note": "Slide l02-Planning.pdf tr. 10: NPV > 0 thể hiện tổng lợi ích quy về hiện tại vượt tổng chi phí quy về hiện tại.",
    },
    {
        "id": "it3120-q-gen-004",
        "topicId": "it3120-tp-feasibility-planning",
        "stem": "Điểm hòa vốn (Break-Even Point — BEP) trong phân tích khả thi kinh tế đo lường đại lượng nào?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Số lượng lập trình viên tối thiểu cần thiết để hoàn thành dự án"},
            {"id": "opt-b", "label": "B", "text": "Thời điểm mà tổng lợi ích tích lũy bắt đầu bằng và vượt qua tổng chi phí tích lũy"},
            {"id": "opt-c", "label": "C", "text": "Tỷ lệ lỗi tối đa chấp nhận được trong kiểm thử hệ thống"},
            {"id": "opt-d", "label": "D", "text": "Chi phí bảo trì hằng năm sau khi chuyển giao phần mềm"},
        ],
        "correctOptionIds": ["opt-b"],
        "slidePage": 10,
        "materialId": "it3120-mat-003",
        "difficulty": "FOUNDATION",
        "note": "Slide l02-Planning.pdf tr. 10: điểm hòa vốn xác định số năm cần thiết để dự án hoàn vốn đầu tư.",
    },
    {
        "id": "it3120-q-gen-005",
        "topicId": "it3120-tp-feasibility-planning",
        "stem": "Yếu tố nào sau đây thuộc phạm vi đánh giá **khả thi tổ chức** (Organizational Feasibility) hơn là khả thi kỹ thuật hay kinh tế?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Độ quen thuộc của đội phát triển với framework và hệ quản trị CSDL"},
            {"id": "opt-b", "label": "B", "text": "Mức độ ủng hộ của ban lãnh đạo và khả năng chấp nhận thay đổi quy trình của nhân viên"},
            {"id": "opt-c", "label": "C", "text": "Tỷ suất hoàn vốn ROI và chi phí mua bản quyền máy chủ"},
            {"id": "opt-d", "label": "D", "text": "Băng thông đường truyền mạng và độ trễ truy vấn"},
        ],
        "correctOptionIds": ["opt-b"],
        "slidePage": 7,
        "materialId": "it3120-mat-003",
        "difficulty": "FOUNDATION",
        "note": "Slide l02-Planning.pdf tr. 7: khả thi tổ chức đánh giá sự phù hợp chiến lược, ủng hộ của lãnh đạo và mức độ chấp nhận của người dùng cuối.",
    },
    {
        "id": "it3120-q-gen-006",
        "topicId": "it3120-tp-design-principles",
        "stem": "Theo nguyên lý **OCP (Open–Closed Principle)** trong SOLID (Slide l08), một mô-đun/lớp được thiết kế tốt nên có đặc điểm nào?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Mở cho việc mở rộng hành vi, nhưng đóng đối với việc sửa đổi mã nguồn hiện có"},
            {"id": "opt-b", "label": "B", "text": "Đóng mọi khả năng kế thừa và mở công khai toàn bộ thuộc tính"},
            {"id": "opt-c", "label": "C", "text": "Chỉ cho phép sửa đổi trực tiếp mã nguồn cũ thay vì tạo lớp mới"},
            {"id": "opt-d", "label": "D", "text": "Gom toàn bộ giao diện người dùng và truy cập CSDL vào chung một lớp"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 17,
        "materialId": "it3120-mat-010",
        "difficulty": "FOUNDATION",
        "note": "Slide l08-Design.pdf tr. 17: OCP (Open–Closed Principle) yêu cầu mở cho mở rộng nhưng đóng cho thay đổi (sử dụng kế thừa/đa hình để mở rộng thay vì sửa lớp đã thiết kế).",
    },
    {
        "id": "it3120-q-gen-007",
        "topicId": "it3120-tp-design-principles",
        "stem": "Theo nguyên lý **LSP (Liskov Substitution Principle)** trong SOLID (Slide l08), điều kiện cần thiết của quan hệ kế thừa là gì?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Lớp con có thể thay thế lớp cha tại mọi nơi sử dụng lớp cha mà không làm sai lệch tính đúng đắn của chương trình"},
            {"id": "opt-b", "label": "B", "text": "Lớp con phải chứa ít nhất gấp đôi số phương thức của lớp cha"},
            {"id": "opt-c", "label": "C", "text": "Mọi phương thức của lớp cha đều phải để tầm vực private"},
            {"id": "opt-d", "label": "D", "text": "Lớp cha luôn phải phụ thuộc trực tiếp vào lớp con cụ thể"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 18,
        "materialId": "it3120-mat-010",
        "difficulty": "STANDARD",
        "note": "Slide l08-Design.pdf tr. 18: LSP bảo đảm tính thay thế tương thích giữa kiểu con và kiểu cha.",
    },
    {
        "id": "it3120-q-gen-008",
        "topicId": "it3120-tp-design-principles",
        "stem": "Theo nguyên lý **DIP (Dependency Inversion Principle)** trong SOLID (Slide l08), các mô-đun mức cao nên phụ thuộc vào đâu?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Phụ thuộc vào các thành phần trừu tượng (interface / abstract class) thay vì lớp cài đặt chi tiết mức thấp"},
            {"id": "opt-b", "label": "B", "text": "Phụ thuộc trực tiếp vào câu lệnh SQL và driver CSDL cụ thể"},
            {"id": "opt-c", "label": "C", "text": "Phụ thuộc vòng tròn lẫn nhau giữa mọi lớp trong hệ thống"},
            {"id": "opt-d", "label": "D", "text": "Không được phép định nghĩa bất kỳ interface nào"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 17,
        "materialId": "it3120-mat-010",
        "difficulty": "STANDARD",
        "note": "Slide l08-Design.pdf tr. 15–18: cả mô-đun mức cao và mức thấp đều nên phụ thuộc vào trừu tượng hóa.",
    },
    {
        "id": "it3120-q-gen-009",
        "topicId": "it3120-tp-design-principles",
        "stem": "Mục tiêu kết hợp chuẩn mực nhất khi đánh giá chất lượng phân rã mô-đun theo **Cohesion** và **Coupling** là gì?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Gắn kết nội bộ cao (High Cohesion) và ghép nối giữa các mô-đun thấp (Low Coupling)"},
            {"id": "opt-b", "label": "B", "text": "Gắn kết nội bộ thấp (Low Cohesion) và ghép nối giữa các mô-đun cao (High Coupling)"},
            {"id": "opt-c", "label": "C", "text": "Cả gắn kết nội bộ và ghép nối giữa các mô-đun đều ở mức cực đại"},
            {"id": "opt-d", "label": "D", "text": "Cả gắn kết nội bộ và ghép nối giữa các mô-đun đều bằng không"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 14,
        "materialId": "it3120-mat-010",
        "difficulty": "FOUNDATION",
        "note": "Slide l08-Design.pdf: High Cohesion + Low Coupling giúp hệ thống dễ hiểu, dễ tái sử dụng và giảm lan truyền thay đổi.",
    },
    {
        "id": "it3120-q-gen-010",
        "topicId": "it3120-tp-req-engineering",
        "stem": "Kỹ thuật thu thập yêu cầu nào phù hợp nhất khi cần tổng hợp nhanh ý kiến đồng thuận từ nhiều bên liên quan khác nhau thông qua các phiên họp có điều phối?",
        "options": [
            {"id": "opt-a", "label": "A", "text": "Phát triển ứng dụng chung — JAD (Joint Application Development)"},
            {"id": "opt-b", "label": "B", "text": "Dịch ngược mã máy của hệ thống đối thủ"},
            {"id": "opt-c", "label": "C", "text": "Sinh bảng CSDL ngẫu nhiên rồi thử nghiệm"},
            {"id": "opt-d", "label": "D", "text": "Bỏ qua người dùng cuối và chỉ đọc mã nguồn cũ"},
        ],
        "correctOptionIds": ["opt-a"],
        "slidePage": 13,
        "materialId": "it3120-mat-004",
        "difficulty": "FOUNDATION",
        "note": "Slide l03-Requirement.pdf tr. 13–14: JAD tổ chức buổi làm việc có điều phối viên giúp các bên liên quan nhanh chóng thống nhất yêu cầu.",
    },
]


def main() -> int:
    catalog = json.loads((WORK_DIR / "catalog.json").read_text(encoding="utf-8"))
    catalog_by_id = {f["materialId"]: f for f in catalog["files"]}

    materials = json.loads((PACK_DIR / "materials.json").read_text(encoding="utf-8"))
    mat_pages = {m["materialId"]: (m.get("pageCount") or 1) for m in materials}

    chapters_path = PACK_DIR / "chapters.json"
    if not chapters_path.exists():
        raise FileNotFoundError("public/packs/it3120/chapters.json not found!")
    chapters = json.loads(chapters_path.read_text(encoding="utf-8"))
    valid_topics: dict[str, tuple[str, list[str]]] = {}
    for ch in chapters:
        for tp in ch["topics"]:
            valid_topics[tp["id"]] = (ch["id"], list(tp.get("lessonIds", [])))

    lessons_path = PACK_DIR / "lessons.json"
    lessons = json.loads(lessons_path.read_text(encoding="utf-8")) if lessons_path.exists() else []
    existing_lesson_ids = {l["id"] for l in lessons}
    cheatsheets = json.loads((PACK_DIR / "cheatsheets.json").read_text(encoding="utf-8")) if (PACK_DIR / "cheatsheets.json").exists() else []
    flashcards = json.loads((PACK_DIR / "flashcards.json").read_text(encoding="utf-8")) if (PACK_DIR / "flashcards.json").exists() else []

    fig_reg = load_figure_registry(catalog_by_id)

    # ------------------------------------------------------------------
    # Extract all Tier 1 + Tier 2 exams + Tier 3 supplementary pool
    # ------------------------------------------------------------------
    raw_items: list[dict[str, Any]] = []
    exam_defs: list[dict[str, Any]] = []

    # TIER 1A: mat-026 (20242 Kíp 3, 4, 5)
    m26_shifts = parse_mat026(catalog_by_id["it3120-mat-026"]["rawPath"], fig_reg)
    for eid, title, ps, pe, qs in m26_shifts:
        print(f"[PARSE] {eid}: {len(qs)} MCQ (verified={sum(1 for q in qs if q['verificationStatus']=='VERIFIED')}, multi={sum(1 for q in qs if q['questionType']=='multiple_choice')})")
        raw_items.extend(qs)
        exam_defs.append({
            "id": eid,
            "title": title,
            "semester": "20242",
            "academicYear": "2024-2025",
            "examCode": eid.split("-")[-1].upper(),
            "completeness": "COMPLETE",
            "expectedQuestionCount": 20,
            "answerKeyStatus": "COMPLETE_OFFICIAL",
            "durationMinutes": 35,
            "durationIsEstimated": True,
            "gradingNote": "Phần trắc nghiệm Moodle BLEARNING chính thức (19/06/2025), 100% có phản hồi 'The correct answer(s)...'. Gồm cả câu đơn chọn và câu nhiều lựa chọn (chấm khớp chính xác tập đáp án). 3 câu tự luận UML (Q21–Q23) kèm rubric được tách khỏi bài chấm tự động.",
            "sourceMaterialId": "it3120-mat-026",
            "pdfPageStart": ps,
            "pdfPageEnd": pe,
            "missingQuestionNotes": [
                "Đã loại trừ có chủ đích 3 câu tự luận vẽ/nhận xét sơ đồ UML (Question 21–23, kèm barem chấm điểm trên PDF gốc) khỏi chế độ chấm trắc nghiệm tự động."
            ],
            "sourceType": "ORIGINAL_FINAL_EXAM",
        })

    # TIER 1B: mat-036 (20242 Tổng ôn 1)
    m36_qs = parse_mat036(catalog_by_id["it3120-mat-036"]["rawPath"], fig_reg)
    print(f"[PARSE] it3120-exam-20242-tongon1: {len(m36_qs)} MCQ (verified={sum(1 for q in m36_qs if q['verificationStatus']=='VERIFIED')}, multi={sum(1 for q in m36_qs if q['questionType']=='multiple_choice')})")
    raw_items.extend(m36_qs)
    exam_defs.append({
        "id": "it3120-exam-20242-tongon1",
        "title": "Đề tổng ôn 1 IT3120 — Kỳ 20242 (Moodle LMS)",
        "semester": "20242",
        "academicYear": "2024-2025",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 20,
        "answerKeyStatus": "COMPLETE_OFFICIAL" if all(q["verificationStatus"] == "VERIFIED" for q in m36_qs) else "PARTIAL_KEY",
        "durationMinutes": 30,
        "durationIsEstimated": True,
        "gradingNote": "Bài kiểm tra tổng ôn Moodle ngày 27/05/2025 (bài mẫu đạt 17/20), có đầy đủ phản hồi 'The correct answer(s)...' cho phần trắc nghiệm. 3 câu tự luận (tr. 18–23) tách khỏi chế độ tự động.",
        "sourceMaterialId": "it3120-mat-036",
        "pdfPageStart": 1,
        "pdfPageEnd": 17,
        "missingQuestionNotes": [
            "3 câu tự luận tham khảo lời giải của giảng viên (tr. 18–23) không thuộc phần trắc nghiệm chấm tự động."
        ],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 1C: mat-024 (20232 Official Final — 20 MCQ)
    m24_keys = {
        "1": ["A"], "2": ["C"], "3": ["C"], "4": ["A"], "5": ["C"],
        "6": ["A"], "7": ["A"], "8": ["D"], "9": ["B"], "10": ["D"],
        "11": ["A"], "12": ["B"], "13": ["B"], "14": ["C"], "15": ["D"],
        "16": ["D"], "17": ["A"], "18": ["C"], "19": ["B"], "20": ["A"],
    }
    m24_qs, _ = parse_word_exam_section(
        mid="it3120-mat-024",
        raw_path=catalog_by_id["it3120-mat-024"]["rawPath"],
        exam_id="it3120-exam-20232-final",
        semester="20232",
        source_type="ORIGINAL_FINAL_EXAM",
        page_start=1,
        page_end=3,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+I+\.\s*Tự\s*luận",
        fix_glue=True,
        official_keys=m24_keys,
        key_page=6,
        max_q=20,
    )
    print(f"[PARSE] it3120-exam-20232-final: {len(m24_qs)} MCQ (verified={sum(1 for q in m24_qs if q['verificationStatus']=='VERIFIED')}, withFigs={sum(1 for q in m24_qs if q['figureRefs'])})")
    raw_items.extend(m24_qs)
    exam_defs.append({
        "id": "it3120-exam-20232-final",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20232 (Đáp án chính thức)",
        "semester": "20232",
        "academicYear": "2023-2024",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 20,
        "answerKeyStatus": "COMPLETE_OFFICIAL",
        "durationMinutes": 30,
        "durationIsEstimated": True,
        "gradingNote": "Đủ 20/20 câu trắc nghiệm kèm bảng 'Lời giải tham chiếu' chính thức (tr. 6). Các câu ký hiệu UML (Câu 7, 8, 11, 12, 17, 18) khóa thứ tự phương án A–D khớp đúng hình dãy gốc.",
        "sourceMaterialId": "it3120-mat-024",
        "pdfPageStart": 1,
        "pdfPageEnd": 9,
        "missingQuestionNotes": [
            "Phần Tự luận (Câu 21–23, kịch bản hệ thống gửi xe máy + sơ đồ lời giải tham chiếu tr. 3–9) không thuộc phần chấm trắc nghiệm tự động."
        ],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })

    # TIER 1D: mat-025 (20241 Official Final — 16 MCQ, Vietnamese paper tagged IT3120E in inventory)
    m25_keys = {
        "1": ["B"], "2": ["C"], "3": ["A"], "4": ["C"], "5": ["A"], "6": ["A"], "7": ["B"], "8": ["C"],
        "9": ["C"], "10": ["A"], "11": ["D"], "12": ["C"], "13": ["C"], "14": ["B"], "15": ["D"], "16": ["D"],
    }
    m25_notes = {
        "5": "Hình chữ nhật bo góc (B) dùng cho hoạt động hoặc trạng thái (sai). Hình chữ nhật vuông góc (A) dùng để biểu diễn lớp, đối tượng hoặc bản thực.",
        "8": "Mũi tên nét liền (D) thể hiện liên kết có hướng hoặc thông điệp (sai). Quan hệ phụ thuộc (như trong sơ đồ gói) biểu diễn bằng mũi tên nét đứt (C).",
        "16": "A phụ thuộc B (A ---> B) nghĩa là B đổi thì A đổi, không ngược lại. Tầng Lĩnh vực nghiệp vụ phụ thuộc tầng Nền tảng, còn tầng Nền tảng không phụ thuộc tầng Lĩnh vực nghiệp vụ (D đúng). Kiến trúc vật lý (B) vẫn phụ thuộc hoạt động nghiệp vụ.",
    }
    m25_qs, _ = parse_word_exam_section(
        mid="it3120-mat-025",
        raw_path=catalog_by_id["it3120-mat-025"]["rawPath"],
        exam_id="it3120-exam-20241-final",
        semester="20241",
        source_type="ORIGINAL_FINAL_EXAM",
        page_start=1,
        page_end=3,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+II\.\s*Tự\s*luận",
        fix_glue=True,
        official_keys=m25_keys,
        official_notes=m25_notes,
        key_page=5,
        max_q=16,
    )
    print(f"[PARSE] it3120-exam-20241-final: {len(m25_qs)} MCQ (verified={sum(1 for q in m25_qs if q['verificationStatus']=='VERIFIED')}, withFigs={sum(1 for q in m25_qs if q['figureRefs'])})")
    raw_items.extend(m25_qs)
    exam_defs.append({
        "id": "it3120-exam-20241-final",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20241 (Đáp án chính thức)",
        "semester": "20241",
        "academicYear": "2024-2025",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 16,
        "answerKeyStatus": "COMPLETE_OFFICIAL",
        "durationMinutes": 25,
        "durationIsEstimated": True,
        "gradingNote": "Đủ 16/16 câu trắc nghiệm kèm bảng 'Đáp án' chính thức & ghi chú giải thích giảng viên cho Câu 5, 8, 16 (tr. 5). Các câu dãy hình UML (Câu 3–11, 14, 15) khóa thứ tự A–D khớp hình gốc.",
        "sourceMaterialId": "it3120-mat-025",
        "pdfPageStart": 1,
        "pdfPageEnd": 8,
        "missingQuestionNotes": [
            "Phần II Tự luận (hệ thống đặt phòng khách sạn + 5 sơ đồ SSD/lớp lời giải mẫu tr. 3–8) tách khỏi phần chấm trắc nghiệm tự động."
        ],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })

    # TIER 1E: mat-027 (20251 Final — 11 MCQ scored 4.00/4.00 = 100%, 5 drag-drop excluded)
    m27_qs = parse_mat027(catalog_by_id["it3120-mat-027"]["rawPath"], fig_reg)
    print(f"[PARSE] it3120-exam-20251-final: {len(m27_qs)} MCQ (verified={sum(1 for q in m27_qs if q['verificationStatus']=='VERIFIED')}, withFigs={sum(1 for q in m27_qs if q['figureRefs'])})")
    raw_items.extend(m27_qs)
    exam_defs.append({
        "id": "it3120-exam-20251-final",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20251 (Phần trắc nghiệm 4.00/4.00)",
        "semester": "20251",
        "academicYear": "2025-2026",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 16,
        "answerKeyStatus": "COMPLETE_OFFICIAL",
        "durationMinutes": 25,
        "durationIsEstimated": True,
        "gradingNote": "Bản review Moodle ngày 30/01/2026 đạt điểm tuyệt đối 4.00/4.00 (100%, 0.25đ/câu). Đã trích đủ 11/11 câu trắc nghiệm radio (gồm Câu 2 phương án ảnh UML); 5 câu kéo-thả/điền nhãn sơ đồ (Q3, Q4, Q7, Q8, Q12) không thuộc định dạng MCQ nên tách riêng (hình sạch lưu sẵn tại public/figures/it3120/it3120-fig-m27-*).",
        "sourceMaterialId": "it3120-mat-027",
        "pdfPageStart": 1,
        "pdfPageEnd": 11,
        "missingQuestionNotes": [
            "Question 3 (tr. 3): dạng kéo-thả/chọn thông điệp trên sơ đồ tuần tự mượn sách (hình: it3120-fig-m27-p03-01.png).",
            "Question 4 (tr. 4): dạng kéo-thả thành phần hoàn thiện sơ đồ UML (hình: it3120-fig-m27-p04-01.png).",
            "Question 7 (tr. 5): dạng kéo-thả thành phần hoàn thiện sơ đồ UML (hình: it3120-fig-m27-p05-01.png).",
            "Question 8 (tr. 6): dạng điền tên lớp hoàn thiện quan hệ kế thừa Khách hàng (hình: it3120-fig-m27-p06-01.png).",
            "Question 12 (tr. 9): dạng kéo-thả thành phần sơ đồ (hình: it3120-fig-m27-p09-01.png).",
        ],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })

    # TIER 2A: mat-023 (20222 Kíp 3 — Bản A & Bản B)
    m23_vers = parse_mat023(catalog_by_id["it3120-mat-023"]["rawPath"], fig_reg)
    for eid, title, ps, pe, qs in m23_vers:
        print(f"[PARSE] {eid}: {len(qs)} MCQ (prov={sum(1 for q in qs if q['verificationStatus']=='PROVISIONAL')}, unv={sum(1 for q in qs if q['verificationStatus']=='UNVERIFIED')})")
        raw_items.extend(qs)
        miss = (
            ["2 trang ảnh scan tự luận (tr. 10–11: Bài tự luận 1 & 2 quy trình khám chữa bệnh, đã OCR lưu tại .work/it3120/texts/) tách khỏi chế độ chấm trắc nghiệm."]
            if eid.endswith("-a")
            else ["1 trang ảnh scan tự luận (tr. 21: Mô hình hóa nghiệp vụ với biểu đồ hoạt động, đã OCR) tách khỏi chế độ chấm trắc nghiệm."]
        )
        exam_defs.append({
            "id": eid,
            "title": title,
            "semester": "20222",
            "academicYear": "2022-2023",
            "examCode": "KIP3-A" if eid.endswith("-a") else "KIP3-B",
            "completeness": "PARTIAL" if len(qs) < 24 else "COMPLETE",
            "expectedQuestionCount": 24,
            "answerKeyStatus": "COMMUNITY_KEY",
            "durationMinutes": 35,
            "durationIsEstimated": True,
            "gradingNote": "Đề MOOC daotao.ai ngày 28/07/2023 không có bảng đáp án chính thức; chỉ có highlight/mực khoanh của sinh viên (gắn PROVISIONAL/UNVERIFIED, KHÔNG trừ điểm chính thức).",
            "sourceMaterialId": "it3120-mat-023",
            "pdfPageStart": ps,
            "pdfPageEnd": pe + (2 if eid.endswith("-a") else 1),
            "missingQuestionNotes": miss + (["1/24 mục trắc nghiệm trên PDF gốc không có đủ nút radio/checkbox chuẩn (dạng nhập/ngắt trang), xem trực tiếp trong PDF nguồn."] if len(qs) < 24 else []),
            "sourceType": "ORIGINAL_FINAL_EXAM",
        })

    # TIER 2B: mat-022 (20221 Final — Đề Lẻ & Đề Chẵn + cross-check Ink against mat-015, mat-016, mat-017!)
    m22_le_qs, m22_le_spans = parse_word_exam_section(
        mid="it3120-mat-022",
        raw_path=catalog_by_id["it3120-mat-022"]["rawPath"],
        exam_id="it3120-exam-20221-le",
        semester="20221",
        source_type="ORIGINAL_FINAL_EXAM",
        page_start=1,
        page_end=4,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+II\.\s*Tự\s*luận",
        fix_glue=True,
        max_q=24,
    )
    ink_m22_le = extract_ink_choice_map(catalog_by_id["it3120-mat-022"]["rawPath"], 1, 4, m22_le_spans)
    ink_m16_le = extract_ink_choice_map(catalog_by_id["it3120-mat-016"]["rawPath"], 1, 4, m22_le_spans)
    ink_m15_le = extract_ink_choice_map(catalog_by_id["it3120-mat-015"]["rawPath"], 1, 4, m22_le_spans)

    for q in m22_le_qs:
        qn = q["questionNumber"]
        sources_picked: list[tuple[str, str, int, str]] = []  # (label_char, sourceLabel, matId, page)
        if len(ink_m22_le.get(qn, [])) == 1:
            sources_picked.append((ink_m22_le[qn][0], "Khoanh mực đỏ SV (cuối kì 20221.pdf)", "it3120-mat-022", q["pdfPage"]))
        if len(ink_m16_le.get(qn, [])) == 1:
            sources_picked.append((ink_m16_le[qn][0], "Khoanh mực xanh SV (oosad-pp2-1.pdf)", "it3120-mat-016", q["pdfPage"]))
        if len(ink_m15_le.get(qn, [])) == 1:
            sources_picked.append((ink_m15_le[qn][0], "Khoanh mực xanh/đen SV (oosad-pp2-1 (1).pdf)", "it3120-mat-015", q["pdfPage"]))
        valid_oids = {o["id"] for o in q["options"]}
        sources_picked = [sp for sp in sources_picked if f"opt-{sp[0].lower()}" in valid_oids]
        distinct_lbls = sorted(set(sp[0] for sp in sources_picked))
        if len(distinct_lbls) >= 2:
            q["verificationStatus"] = "CONFLICTING"
            q["correctOptionIds"] = []
            q["basis"] = "CONFLICTING_SOURCES"
            by_l: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
            for lch, slbl, smid, spg in sources_picked:
                by_l[lch].append((slbl, smid, spg))
            comp = []
            for lch in distinct_lbls:
                slbl, smid, spg = by_l[lch][0]
                all_lbls = " & ".join(x[0] for x in by_l[lch])
                comp.append({
                    "optionIds": [f"opt-{lch.lower()}"],
                    "sourceLabel": all_lbls,
                    "materialId": smid,
                    "pdfPage": spg,
                    "rationale": f"Bản đề có nét mực khoanh (PDF Ink annotation) vào phương án {lch} tại Câu {qn} Đề Lẻ 20221.",
                })
            q["competingAnswers"] = comp
            q["verificationNotes"] = f"Xung đột giữa các bản khoanh mực sinh viên cho Đề Lẻ 20221 Câu {qn}: {', '.join(f'{l} ({by_l[l][0][1]})' for l in distinct_lbls)}."
        elif len(distinct_lbls) == 1:
            q["verificationStatus"] = "PROVISIONAL"
            q["correctOptionIds"] = [f"opt-{distinct_lbls[0].lower()}"]
            q["basis"] = "COMMUNITY_OR_STUDENT_KEY"
            q["verificationNotes"] = f"Khoanh mực SV thống nhất trên {len(sources_picked)} bản ({', '.join(sp[2] for sp in sources_picked)}); chưa có đáp án chính thức."

    m22_ch_qs, m22_ch_spans = parse_word_exam_section(
        mid="it3120-mat-022",
        raw_path=catalog_by_id["it3120-mat-022"]["rawPath"],
        exam_id="it3120-exam-20221-chan",
        semester="20221",
        source_type="ORIGINAL_FINAL_EXAM",
        page_start=5,
        page_end=8,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+II\.\s*Tự\s*luận",
        fix_glue=True,
        max_q=24,
    )
    ink_m22_ch = extract_ink_choice_map(catalog_by_id["it3120-mat-022"]["rawPath"], 5, 8, m22_ch_spans)
    # Shift page numbers by -4 for standalone oosad-pp2-2.pdf (mat-017, pages 1..4)
    m17_spans = [
        {
            **s,
            "qp": s["qp"] - 4,
            "ep": s["ep"] - 4,
            "opt_rects": [(l, op - 4, r) for l, op, r in s["opt_rects"]],
            "strip_rect": (s["strip_rect"][0] - 4, s["strip_rect"][1]) if s["strip_rect"] else None,
        }
        for s in m22_ch_spans
    ]
    ink_m17_ch = extract_ink_choice_map(catalog_by_id["it3120-mat-017"]["rawPath"], 1, 4, m17_spans)
    for q in m22_ch_qs:
        qn = q["questionNumber"]
        sources_picked = []
        if len(ink_m22_ch.get(qn, [])) == 1:
            sources_picked.append((ink_m22_ch[qn][0], "Khoanh mực đỏ SV (cuối kì 20221.pdf)", "it3120-mat-022", q["pdfPage"]))
        if len(ink_m17_ch.get(qn, [])) == 1:
            sources_picked.append((ink_m17_ch[qn][0], "Khoanh mực xanh SV (oosad-pp2-2.pdf)", "it3120-mat-017", q["pdfPage"] - 4))
        valid_oids = {o["id"] for o in q["options"]}
        sources_picked = [sp for sp in sources_picked if f"opt-{sp[0].lower()}" in valid_oids]
        distinct_lbls = sorted(set(sp[0] for sp in sources_picked))
        if len(distinct_lbls) >= 2:
            q["verificationStatus"] = "CONFLICTING"
            q["correctOptionIds"] = []
            q["basis"] = "CONFLICTING_SOURCES"
            comp = [
                {
                    "optionIds": [f"opt-{lch.lower()}"],
                    "sourceLabel": slbl,
                    "materialId": smid,
                    "pdfPage": spg,
                    "rationale": f"Nét mực khoanh PDF Ink vào phương án {lch} tại Câu {qn} Đề Chẵn 20221.",
                }
                for lch, slbl, smid, spg in sources_picked
            ]
            q["competingAnswers"] = comp
            q["verificationNotes"] = f"Xung đột khoanh mực SV giữa mat-022 (mực đỏ) và mat-017 (mực xanh) tại Đề Chẵn 20221 Câu {qn}."
        elif len(distinct_lbls) == 1:
            q["verificationStatus"] = "PROVISIONAL"
            q["correctOptionIds"] = [f"opt-{distinct_lbls[0].lower()}"]
            q["basis"] = "COMMUNITY_OR_STUDENT_KEY"
            q["verificationNotes"] = f"Khoanh mực SV thống nhất trên {len(sources_picked)} bản ({', '.join(sp[2] for sp in sources_picked)}); chưa có đáp án chính thức."

    print(f"[PARSE] it3120-exam-20221-le: {len(m22_le_qs)} MCQ (prov={sum(1 for q in m22_le_qs if q['verificationStatus']=='PROVISIONAL')}, conf={sum(1 for q in m22_le_qs if q['verificationStatus']=='CONFLICTING')}, unv={sum(1 for q in m22_le_qs if q['verificationStatus']=='UNVERIFIED')})")
    print(f"[PARSE] it3120-exam-20221-chan: {len(m22_ch_qs)} MCQ (prov={sum(1 for q in m22_ch_qs if q['verificationStatus']=='PROVISIONAL')}, conf={sum(1 for q in m22_ch_qs if q['verificationStatus']=='CONFLICTING')}, unv={sum(1 for q in m22_ch_qs if q['verificationStatus']=='UNVERIFIED')})")
    raw_items.extend(m22_le_qs)
    raw_items.extend(m22_ch_qs)
    exam_defs.append({
        "id": "it3120-exam-20221-le",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20221 (Đề Lẻ)",
        "semester": "20221",
        "academicYear": "2022-2023",
        "examCode": "LE",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 24,
        "answerKeyStatus": "MIXED",
        "durationMinutes": 35,
        "durationIsEstimated": True,
        "gradingNote": "Bản gộp chuẩn it3120-mat-022 (tr. 1–4), đối chiếu chéo lớp mực khoanh SV với oosad-pp2-1.pdf (mat-016) & oosad-pp2-1 (1).pdf (mat-015). Câu khoanh khác nhau được gắn CONFLICTING; hình UML sạch đã loại bỏ nét mực khoanh.",
        "sourceMaterialId": "it3120-mat-022",
        "pdfPageStart": 1,
        "pdfPageEnd": 4,
        "missingQuestionNotes": ["Phần II Tự luận (2 câu vẽ sơ đồ UML/RDBMS, tr. 3–4) tách khỏi chế độ chấm trắc nghiệm tự động."],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })
    exam_defs.append({
        "id": "it3120-exam-20221-chan",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20221 (Đề Chẵn)",
        "semester": "20221",
        "academicYear": "2022-2023",
        "examCode": "CHAN",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 24,
        "answerKeyStatus": "MIXED",
        "durationMinutes": 35,
        "durationIsEstimated": True,
        "gradingNote": "Bản gộp chuẩn it3120-mat-022 (tr. 5–8), đối chiếu chéo lớp mực khoanh SV với oosad-pp2-2.pdf (mat-017). Câu khoanh khác nhau được gắn CONFLICTING; hình UML sạch đã loại bỏ nét mực khoanh.",
        "sourceMaterialId": "it3120-mat-022",
        "pdfPageStart": 5,
        "pdfPageEnd": 8,
        "missingQuestionNotes": ["Phần II Tự luận (2 câu vẽ sơ đồ UML/RDBMS, tr. 7–8) tách khỏi chế độ chấm trắc nghiệm tự động."],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })

    # TIER 2C: mat-037 (20242 Tổng ôn 2 — 18 MCQ)
    m37_qs = parse_mat037(catalog_by_id["it3120-mat-037"]["rawPath"], fig_reg)
    print(f"[PARSE] it3120-exam-20242-tongon2: {len(m37_qs)} MCQ")
    raw_items.extend(m37_qs)
    exam_defs.append({
        "id": "it3120-exam-20242-tongon2",
        "title": "Đề tổng ôn 2 (Demo) IT3120 — Kỳ 20242",
        "semester": "20242",
        "academicYear": "2024-2025",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 16,
        "answerKeyStatus": "PARTIAL_KEY",
        "durationMinutes": 25,
        "durationIsEstimated": True,
        "gradingNote": "Đề preview Moodle chưa trả lời (27/02/2025), gồm đủ 16 câu trắc nghiệm (Q1–Q16). Các câu trùng khớp chính xác với Tổng ôn 1 / CK 20232 / CK 20242 tự động kế thừa đáp án VERIFIED qua khử trùng lặp; các câu còn lại giữ UNVERIFIED.",
        "sourceMaterialId": "it3120-mat-037",
        "pdfPageStart": 1,
        "pdfPageEnd": 8,
        "missingQuestionNotes": [
            "Question 17 (tr. 7) và Question 18 (tr. 8) là 2 câu tự luận vẽ/thiết kế sơ đồ, tách khỏi phần trắc nghiệm chấm tự động."
        ],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2D: mat-035 (20242 Thi thử Kíp 3 — 20 MCQ)
    m35_qs = parse_mat035(catalog_by_id["it3120-mat-035"]["rawPath"], fig_reg)
    print(f"[PARSE] it3120-exam-20242-mock: {len(m35_qs)} MCQ (prov={sum(1 for q in m35_qs if q['verificationStatus']=='PROVISIONAL')}, withFigs={sum(1 for q in m35_qs if q['figureRefs'])})")
    raw_items.extend(m35_qs)
    exam_defs.append({
        "id": "it3120-exam-20242-mock",
        "title": "Đề thi thử IT3120 — Kỳ 20242 (Kíp 3 SEB)",
        "semester": "20242",
        "academicYear": "2024-2025",
        "completeness": "PARTIAL" if len(m35_qs) < 20 else "COMPLETE",
        "expectedQuestionCount": 20,
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 30,
        "durationIsEstimated": True,
        "gradingNote": "Bài thi thử daotao.ai chưa hiển thị điểm; nút radio xanh (#0077d4) là lựa chọn của sinh viên (gắn PROVISIONAL, trừ câu trùng khớp đề chính thức đã có key VERIFIED). Toàn bộ email/MSSV sinh viên đã được lọc bỏ.",
        "sourceMaterialId": "it3120-mat-035",
        "pdfPageStart": 1,
        "pdfPageEnd": 23,
        "missingQuestionNotes": [
            "3 câu (Câu 4 tr. 4, Câu 5 tr. 5, Câu 10 tr. 12–13) không có nút chọn radio chuẩn trong đồ họa PDF (dạng checkbox/kéo-thả đặc thù), tách khỏi bản trích MCQ tự động.",
            "Trang 7 của PDF gốc là trang trắng (0 ảnh, 0 văn bản).",
            "3 câu tự luận (tr. 23–26) tách khỏi chế độ chấm trắc nghiệm tự động.",
        ],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2E: mat-034 (20241 Thi thử — 16 MCQ)
    m34_qs, _ = parse_word_exam_section(
        mid="it3120-mat-034",
        raw_path=catalog_by_id["it3120-mat-034"]["rawPath"],
        exam_id="it3120-exam-20241-mock",
        semester="20241",
        source_type="ORIGINAL_QUIZ",
        page_start=1,
        page_end=3,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+II\.\s*Tự\s*luận",
        max_q=16,
    )
    print(f"[PARSE] it3120-exam-20241-mock: {len(m34_qs)} MCQ")
    raw_items.extend(m34_qs)
    exam_defs.append({
        "id": "it3120-exam-20241-mock",
        "title": "Đề thi thử IT3120 — Kỳ 20241",
        "semester": "20241",
        "academicYear": "2024-2025",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 16,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 25,
        "durationIsEstimated": True,
        "gradingNote": "Đề thi thử gốc không kèm bảng đáp án (các câu chưa trùng đề có key giữ UNVERIFIED, không trừ điểm).",
        "sourceMaterialId": "it3120-mat-034",
        "pdfPageStart": 1,
        "pdfPageEnd": 3,
        "missingQuestionNotes": ["Phần II Tự luận (2 câu sơ đồ tuần tự/lớp, tr. 2–3) tách khỏi phần chấm tự động."],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2F: mat-033 (20232 Thi thử — 5 MCQ EXCERPT)
    m33_qs, _ = parse_word_exam_section(
        mid="it3120-mat-033",
        raw_path=catalog_by_id["it3120-mat-033"]["rawPath"],
        exam_id="it3120-exam-20232-mock",
        semester="20232",
        source_type="ORIGINAL_QUIZ",
        page_start=1,
        page_end=2,
        fig_reg=fig_reg,
        stop_regex=r"^(?:Phần\s+II|Tự\s*luận|Bài\s+\d+|Mô hình hóa chứng từ)",
        q_header_regex=r"^(\d+)\.\s+(.*)$",
        max_q=10,
    )
    print(f"[PARSE] it3120-exam-20232-mock: {len(m33_qs)} MCQ")
    raw_items.extend(m33_qs)
    exam_defs.append({
        "id": "it3120-exam-20232-mock",
        "title": "Đề thi thử IT3120 — Kỳ 20232 (Trích mẫu 5 câu TN)",
        "semester": "20232",
        "academicYear": "2023-2024",
        "completeness": "EXCERPT",
        "expectedQuestionCount": 5,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 10,
        "durationIsEstimated": True,
        "gradingNote": "Tài liệu đề mẫu gồm 5 câu trắc nghiệm minh họa không kèm bảng đáp án.",
        "sourceMaterialId": "it3120-mat-033",
        "pdfPageStart": 1,
        "pdfPageEnd": 3,
        "missingQuestionNotes": ["Đề bài tự luận mô hình hóa chứng từ nghiệp vụ (tr. 2–3) tách khỏi chế độ chấm trắc nghiệm."],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2G: mat-032 (20221 Thi thử — 24 MCQ + red Ink!)
    m32_qs, m32_spans = parse_word_exam_section(
        mid="it3120-mat-032",
        raw_path=catalog_by_id["it3120-mat-032"]["rawPath"],
        exam_id="it3120-exam-20221-mock",
        semester="20221",
        source_type="ORIGINAL_QUIZ",
        page_start=1,
        page_end=4,
        fig_reg=fig_reg,
        stop_regex=r"^Phần\s+II\.\s*Tự\s*luận",
        fix_glue=True,
        max_q=24,
    )
    ink_m32 = extract_ink_choice_map(catalog_by_id["it3120-mat-032"]["rawPath"], 1, 4, m32_spans)
    for q in m32_qs:
        picks = ink_m32.get(q["questionNumber"], [])
        valid_oids = {o["id"] for o in q["options"]}
        picks = [p for p in picks if f"opt-{p.lower()}" in valid_oids]
        if len(picks) == 1:
            q["verificationStatus"] = "PROVISIONAL"
            q["correctOptionIds"] = [f"opt-{picks[0].lower()}"]
            q["basis"] = "COMMUNITY_OR_STUDENT_KEY"
            q["verificationNotes"] = f"Khoanh mực đỏ sinh viên (PDF Ink annotation) trên đề thi thử 20221 (tr. {q['pdfPage']}); chưa có đáp án chính thức."
    print(f"[PARSE] it3120-exam-20221-mock: {len(m32_qs)} MCQ (prov={sum(1 for q in m32_qs if q['verificationStatus']=='PROVISIONAL')})")
    raw_items.extend(m32_qs)
    exam_defs.append({
        "id": "it3120-exam-20221-mock",
        "title": "Đề thi thử IT3120 — Kỳ 20221",
        "semester": "20221",
        "academicYear": "2022-2023",
        "completeness": "COMPLETE",
        "expectedQuestionCount": 24,
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 35,
        "durationIsEstimated": True,
        "gradingNote": "Đủ 24 câu trắc nghiệm (đã chuẩn hóa lỗi in trùng nhãn 'C.' ở Câu 1 gốc thành C/D). Chỉ có nét khoanh mực đỏ của sinh viên (PROVISIONAL/UNVERIFIED, không trừ điểm chính thức).",
        "sourceMaterialId": "it3120-mat-032",
        "pdfPageStart": 1,
        "pdfPageEnd": 4,
        "missingQuestionNotes": ["Phần II Tự luận (biểu đồ lớp/đối tượng, tr. 3–4) tách khỏi chế độ chấm trắc nghiệm."],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2H: mat-031 (20212 Đề mẫu — EXCERPT 3 sample MCQ!)
    m31_qs, _ = parse_word_exam_section(
        mid="it3120-mat-031",
        raw_path=catalog_by_id["it3120-mat-031"]["rawPath"],
        exam_id="it3120-exam-20212-mock",
        semester="20212",
        source_type="ORIGINAL_QUIZ",
        page_start=1,
        page_end=2,
        fig_reg=fig_reg,
        stop_regex=r"^PHẦN\s+2\.\s*TỰ\s*LUẬN",
        max_q=20,
    )
    print(f"[PARSE] it3120-exam-20212-mock: {len(m31_qs)} MCQ (EXCERPT)")
    raw_items.extend(m31_qs)
    exam_defs.append({
        "id": "it3120-exam-20212-mock",
        "title": "Đề mẫu IT3120 — Kỳ 20212 (Trích 3 câu TN mẫu)",
        "semester": "20212",
        "academicYear": "2021-2022",
        "completeness": "EXCERPT",
        "expectedQuestionCount": 20,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 10,
        "durationIsEstimated": True,
        "gradingNote": "Tiêu đề đề mẫu ghi 'PHẦN 1. TRẮC NGHIỆM (4 điểm – 20 câu)' nhưng tệp PDF gốc chỉ in 3 câu minh họa (Câu 1–3) kèm 5 câu tự luận mẫu và phiếu trả lời trống, không có đáp án.",
        "sourceMaterialId": "it3120-mat-031",
        "pdfPageStart": 1,
        "pdfPageEnd": 4,
        "missingQuestionNotes": [
            "Tệp Đề mẫu gốc chỉ cung cấp 3/20 câu trắc nghiệm minh họa (Câu 4–20 không có trong PDF).",
            "Phần 2 Tự luận (5 câu mẫu + phiếu trả lời trống, tr. 2–4) tách khỏi chế độ chấm trắc nghiệm.",
        ],
        "sourceType": "SAMPLE_EXAM",
    })

    # TIER 2I: mat-020 (20211 Online Final OCR scan — clean text-only MCQs)
    m20_qs, m20_skipped = parse_mat020_ocr()
    print(f"[PARSE] it3120-exam-20211-final: {len(m20_qs)} clean text-only OCR MCQ (skipped {len(m20_skipped)} diagram/noisy scan pages)")
    raw_items.extend(m20_qs)
    exam_defs.append({
        "id": "it3120-exam-20211-final",
        "title": "Đề thi cuối kỳ IT3120 — Kỳ 20211 (OCR ảnh chụp Moodle — Một phần)",
        "semester": "20211",
        "academicYear": "2021-2022",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 46,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 30,
        "durationIsEstimated": True,
        "gradingNote": "Tệp gốc gồm 46 trang ảnh chụp màn hình Moodle (không có text layer, không có bảng điểm). Chỉ đưa vào các câu thuần chữ OCR rõ nét (>= 85% confidence, đủ 4 phương án A–D), giữ trạng thái UNVERIFIED trừ khi trùng đề có key chính thức.",
        "sourceMaterialId": "it3120-mat-020",
        "pdfPageStart": 1,
        "pdfPageEnd": 46,
        "missingQuestionNotes": [
            f"Đã bỏ qua {len(m20_skipped)}/46 trang ảnh scan chứa hình UML nhúng trong ảnh chụp hoặc OCR không đủ 4 phương án rõ nét (các trang: {', '.join(str(x) for x in m20_skipped)}). Xem trực tiếp trong Thư viện PDF gốc."
        ],
        "sourceType": "ORIGINAL_FINAL_EXAM",
    })

    # TIER 3: mat-029 (20242 Midterm supplementary pool — NO standalone exam!)
    m29_qs = parse_mat029_supplementary(catalog_by_id["it3120-mat-029"]["rawPath"], fig_reg)
    print(f"[PARSE] mat-029 supplementary pool: {len(m29_qs)} clean highlighted/conflicting MCQ (NO midterm exam created)")
    raw_items.extend(m29_qs)

    # ------------------------------------------------------------------
    # Deduplicate across exams on exact (norm_stem, sorted_norm_opts, figShas)
    # Prefer VERIFIED > CONFLICTING > PROVISIONAL > UNVERIFIED, and ORIGINAL_FINAL_EXAM > ORIGINAL_QUIZ > ORIGINAL_OTHER_SOURCE
    # ------------------------------------------------------------------
    status_rank = {"VERIFIED": 4, "CONFLICTING": 3, "PROVISIONAL": 2, "UNVERIFIED": 1}
    src_rank = {"ORIGINAL_FINAL_EXAM": 3, "ORIGINAL_QUIZ": 2, "ORIGINAL_OTHER_SOURCE": 1}

    def dedup_signature(item: dict[str, Any]) -> str:
        ns = norm_key(item["stem"])
        no = tuple(sorted(norm_key(o["text"]) for o in item["options"]))
        nf = tuple(item.get("figShas", []))
        return hashlib.sha256(json.dumps([ns, no, nf], ensure_ascii=False).encode("utf-8")).hexdigest()[:24]

    exam_source_short = {
        "it3120-exam-20242-kip3": "ck242k3",
        "it3120-exam-20242-kip4": "ck242k4",
        "it3120-exam-20242-kip5": "ck242k5",
        "it3120-exam-20242-tongon1": "to242a",
        "it3120-exam-20232-final": "ck232",
        "it3120-exam-20241-final": "ck241",
        "it3120-exam-20251-final": "ck251",
        "it3120-exam-20222-kip3-a": "ck222a",
        "it3120-exam-20222-kip3-b": "ck222b",
        "it3120-exam-20221-le": "ck221l",
        "it3120-exam-20221-chan": "ck221c",
        "it3120-exam-20242-tongon2": "to242b",
        "it3120-exam-20242-mock": "tt242",
        "it3120-exam-20241-mock": "tt241",
        "it3120-exam-20232-mock": "tt232",
        "it3120-exam-20221-mock": "tt221",
        "it3120-exam-20212-mock": "tt212",
        "it3120-exam-20211-final": "ck211",
    }

    clusters: dict[str, list[dict[str, Any]]] = {}
    cluster_order: list[str] = []
    for it in raw_items:
        sig = dedup_signature(it)
        if sig not in clusters:
            clusters[sig] = []
            cluster_order.append(sig)
        clusters[sig].append(it)

    questions_out: list[dict[str, Any]] = []
    exam_question_order: dict[str, list[str]] = defaultdict(list)
    exam_seen_qids: dict[str, set[str]] = defaultdict(set)
    seq_by_prefix: Counter[str] = Counter()
    multi_exam_dedup_count = 0

    for sig in cluster_order:
        members = clusters[sig]
        # Pick best canonical record
        canon = max(
            members,
            key=lambda m: (
                status_rank.get(m["verificationStatus"], 0),
                src_rank.get(m["sourceType"], 0),
                len(m.get("figureRefs", [])),
                0 if m.get("fromOcr") else 1,
                len(m["stem"]),
            ),
        )
        prefix = exam_source_short.get(canon["examId"], "gk242") if canon["examId"] else "gk242"
        seq_by_prefix[prefix] += 1
        qid = f"it3120-q-{prefix}-{seq_by_prefix[prefix]:03d}"
        # Keep retired duplicate ID unused so downstream stable IDs never shift (AGENTS.md §4)
        if qid == "it3120-q-ck222b-011":
            seq_by_prefix[prefix] += 1
            qid = f"it3120-q-{prefix}-{seq_by_prefix[prefix]:03d}"

        # Aggregate sourceRefs & originalExamRefs across all duplicates in cluster
        source_refs: list[dict[str, Any]] = []
        seen_sr: set[tuple[str, int, str]] = set()
        orig_exam_refs: list[dict[str, Any]] = []
        seen_er: set[tuple[str, str]] = set()
        extra_tags: set[str] = set()

        for m in members:
            mid = m["materialId"]
            pg = max(1, min(int(m["pdfPage"]), mat_pages.get(mid, 999)))
            oqn = f"Câu {m['questionNumber']}"
            if (mid, pg, oqn) not in seen_sr:
                seen_sr.add((mid, pg, oqn))
                source_refs.append({
                    "materialId": mid,
                    "pdfPage": pg,
                    "originalQuestionNumber": oqn,
                    "evidenceType": "EXAM_PAPER" if m["sourceType"] == "ORIGINAL_FINAL_EXAM" else "QUIZ",
                })
            if m.get("keyPage"):
                kpg = max(1, min(int(m["keyPage"]), mat_pages.get(mid, 999)))
                if (mid, kpg, f"Key-{oqn}") not in seen_sr:
                    seen_sr.add((mid, kpg, f"Key-{oqn}"))
                    source_refs.append({
                        "materialId": mid,
                        "pdfPage": kpg,
                        "originalQuestionNumber": oqn,
                        "evidenceType": "ANSWER_KEY",
                    })
            if m.get("examId"):
                ekey = (m["examId"], str(m["questionNumber"]))
                if ekey not in seen_er:
                    seen_er.add(ekey)
                    orig_exam_refs.append({"examId": m["examId"], "questionNumber": str(m["questionNumber"])})
                if qid not in exam_seen_qids[m["examId"]]:
                    exam_seen_qids[m["examId"]].add(qid)
                    exam_question_order[m["examId"]].append(qid)
            for tg in m.get("extraTags", []):
                extra_tags.add(tg)

        if len(orig_exam_refs) >= 2:
            multi_exam_dedup_count += 1

        # Also check cross-copy PROVISIONAL conflict when canon is NOT VERIFIED & NOT already CONFLICTING
        if canon["verificationStatus"] == "PROVISIONAL" and len(members) >= 2:
            # Map each member's picked option text onto canon's optionId
            canon_by_nt = {norm_key(o["text"]): o["id"] for o in canon["options"]}
            picks_by_oid: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for m in members:
                if m["verificationStatus"] == "PROVISIONAL" and len(m["correctOptionIds"]) == 1:
                    mo = next((x for x in m["options"] if x["id"] == m["correctOptionIds"][0]), None)
                    if mo:
                        mapped_id = canon_by_nt.get(norm_key(mo["text"]))
                        if mapped_id:
                            picks_by_oid[mapped_id].append(m)
            if len(picks_by_oid) >= 2:
                canon = dict(canon)
                canon["verificationStatus"] = "CONFLICTING"
                canon["correctOptionIds"] = []
                canon["basis"] = "CONFLICTING_SOURCES"
                canon["competingAnswers"] = [
                    {
                        "optionIds": [oid],
                        "sourceLabel": f"{ml[0]['materialId']} (Câu {ml[0]['questionNumber']}, tr. {ml[0]['pdfPage']})",
                        "materialId": ml[0]["materialId"],
                        "pdfPage": max(1, min(int(ml[0]["pdfPage"]), mat_pages.get(ml[0]["materialId"], 999))),
                        "rationale": ml[0]["verificationNotes"],
                    }
                    for oid, ml in sorted(picks_by_oid.items())
                ]
                canon["verificationNotes"] = "Nhiều bản đề cộng đồng trùng câu hỏi nhưng đánh dấu khác đáp án; giữ CONFLICTING để không chấm sai."

        # If canon is VERIFIED and a Tier 2 student attempt disagreed, note it cleanly without downgrading official key
        vnote = canon["verificationNotes"]
        if canon["verificationStatus"] == "VERIFIED" and len(members) >= 2:
            canon_c_texts = {norm_key(o["text"]) for o in canon["options"] if o["id"] in set(canon["correctOptionIds"])}
            disagreed = []
            for m in members:
                if m is not canon and m["verificationStatus"] == "PROVISIONAL" and m["correctOptionIds"]:
                    m_texts = {norm_key(o["text"]) for o in m["options"] if o["id"] in set(m["correctOptionIds"])}
                    if m_texts and m_texts != canon_c_texts:
                        disagreed.append(f"{m['materialId']} tr.{m['pdfPage']}")
            if disagreed:
                vnote += f" (Lưu ý: ghi chú sinh viên tại {', '.join(disagreed)} chọn khác nhưng ưu tiên đáp án chính thức/Moodle.)"

        opts_text = " ".join(o["text"] for o in canon["options"])
        topic_id = classify_topic(canon["stem"], opts_text, canon.get("figTypes", []))
        chapter_id, planned_lessons = valid_topics[topic_id]
        related_lessons = [lid for lid in planned_lessons if lid in existing_lesson_ids]

        # Ensure figureRefs page bounds valid and file exists on disk
        clean_fig_refs = []
        valid_fids = set()
        for fr in canon.get("figureRefs", []):
            disk_p = ROOT / "public" / fr["src"].lstrip("/")
            if not disk_p.exists():
                raise FileNotFoundError(f"Missing figure PNG on disk: {disk_p}")
            if fr.get("sourceRef"):
                sm = fr["sourceRef"]["materialId"]
                fr["sourceRef"]["pdfPage"] = max(1, min(int(fr["sourceRef"]["pdfPage"]), mat_pages.get(sm, 999)))
            clean_fig_refs.append(fr)
            valid_fids.add(fr["id"])

        clean_options = []
        for o in canon["options"]:
            oo = {"id": o["id"], "label": o["label"], "text": o["text"]}
            if o.get("figureId") and o["figureId"] in valid_fids:
                oo["figureId"] = o["figureId"]
            clean_options.append(oo)

        q_prov: dict[str, Any] = {
            "basis": canon["basis"],
            "primarySource": source_refs[0],
            "verificationNotes": vnote[:1950],
        }
        if canon["verificationStatus"] == "VERIFIED":
            q_prov["verifiedBy"] = VERIFIED_BY
            q_prov["verifiedAt"] = VERIFIED_AT
        if canon["verificationStatus"] == "CONFLICTING":
            q_prov["competingAnswers"] = canon["competingAnswers"]

        temp_q = {
            "questionType": canon["questionType"],
            "stem": canon["stem"],
            "options": clean_options,
            "correctOptionIds": canon["correctOptionIds"],
            "verificationStatus": canon["verificationStatus"],
            "answerProvenance": q_prov,
            "figureRefs": clean_fig_refs,
        }
        expl, opt_expl, hints = build_pedagogy(temp_q, topic_id, official_note=canon.get("officialNote"))

        tags = [topic_id.replace("it3120-tp-", "")]
        if canon["semester"]:
            tags.append(f"hk-{canon['semester']}")
        if clean_fig_refs:
            tags.append("uml-diagram")
        if canon["questionType"] == "multiple_choice":
            tags.append("multi-select")
        if len(orig_exam_refs) >= 2:
            tags.append("multi-exam-repeat")
        if canon.get("fromOcr"):
            tags.append("ocr-extracted")
        for tg in sorted(extra_tags):
            if tg not in tags:
                tags.append(tg)

        q_obj: dict[str, Any] = {
            "id": qid,
            "subjectId": "it3120",
            "chapterId": chapter_id,
            "topicId": topic_id,
            "questionType": canon["questionType"],
            "stem": canon["stem"],
            "options": clean_options,
            "correctOptionIds": canon["correctOptionIds"],
            "disableOptionShuffle": needs_disable_shuffle(
                clean_options, canon["stem"], canon.get("hasCombinedStrip", False), canon["questionType"]
            ),
            "verificationStatus": canon["verificationStatus"],
            "answerProvenance": q_prov,
            "explanation": expl,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": infer_difficulty(temp_q),
            "sourceType": canon["sourceType"],
            "sourceRefs": source_refs,
            "relatedLessonIds": related_lessons,
            "figureRefs": clean_fig_refs,
            "originalExamRefs": orig_exam_refs,
            "tags": tags,
            "contentVersion": CONTENT_VERSION,
            "answerContractVersion": 1,
        }
        questions_out.append(q_obj)

    # Check per-chapter VERIFIED counts; add tiny curated GENERATED_PRACTICE (<=10) ONLY for chapters with < 5 VERIFIED Qs
    ver_by_ch = Counter(q["chapterId"] for q in questions_out if q["verificationStatus"] == "VERIFIED")
    print("[CHAPTER VERIFIED BEFORE GEN]:", dict(sorted(ver_by_ch.items())))
    gen_added = 0
    for gr in GENERATED_RESERVE:
        tp = gr["topicId"]
        ch_id, planned_lessons = valid_topics[tp]
        if ver_by_ch[ch_id] >= 5:
            continue
        related_lessons = [lid for lid in planned_lessons if lid in existing_lesson_ids]
        g_sr = [{
            "materialId": gr["materialId"],
            "pdfPage": gr["slidePage"],
            "evidenceType": "SLIDE",
        }]
        prov = {
            "basis": "LECTURER_SLIDE_PROOF",
            "primarySource": g_sr[0],
            "verifiedBy": VERIFIED_BY,
            "verifiedAt": VERIFIED_AT,
            "verificationNotes": f"Câu tự biên soạn bám sát slide gốc IT3120 để bù chương có < 5 câu VERIFIED. {gr['note']}",
        }
        tmp = {
            "questionType": "single_choice",
            "stem": gr["stem"],
            "options": gr["options"],
            "correctOptionIds": gr["correctOptionIds"],
            "verificationStatus": "VERIFIED",
            "answerProvenance": prov,
            "figureRefs": [],
        }
        expl, opt_expl, hints = build_pedagogy(tmp, tp, official_note=gr["note"])
        questions_out.append({
            "id": gr["id"],
            "subjectId": "it3120",
            "chapterId": ch_id,
            "topicId": tp,
            "questionType": "single_choice",
            "stem": gr["stem"],
            "options": gr["options"],
            "correctOptionIds": gr["correctOptionIds"],
            "disableOptionShuffle": False,
            "verificationStatus": "VERIFIED",
            "answerProvenance": prov,
            "explanation": expl,
            "optionExplanations": opt_expl,
            "hints": hints,
            "difficulty": gr["difficulty"],
            "sourceType": "GENERATED_PRACTICE",
            "sourceRefs": g_sr,
            "relatedLessonIds": related_lessons,
            "figureRefs": [],
            "originalExamRefs": [],  # NEVER inside any OriginalExam!
            "tags": [tp.replace("it3120-tp-", ""), "slide-grounded-practice"],
            "contentVersion": CONTENT_VERSION,
            "answerContractVersion": 1,
        })
        ver_by_ch[ch_id] += 1
        gen_added += 1
    print(f"[GEN] Added {gen_added} slide-grounded GENERATED_PRACTICE Qs (outside all OriginalExams).")
    print("[CHAPTER VERIFIED AFTER GEN]:", dict(sorted(ver_by_ch.items())))

    # Finalize OriginalExams with exact questionOrder & answerKeyStatus accuracy
    q_by_id = {q["id"]: q for q in questions_out}
    exams_out: list[dict[str, Any]] = []
    for ed in exam_defs:
        qorder = exam_question_order.get(ed["id"], [])
        if not qorder:
            continue
        # Double-check anti-contamination: ZERO GENERATED_PRACTICE
        for qid in qorder:
            assert q_by_id[qid]["sourceType"] != "GENERATED_PRACTICE", f"Contamination in {ed['id']}: {qid}"
        v_cnt = sum(1 for qid in qorder if q_by_id[qid]["verificationStatus"] == "VERIFIED")
        p_cnt = sum(1 for qid in qorder if q_by_id[qid]["verificationStatus"] == "PROVISIONAL")
        c_cnt = sum(1 for qid in qorder if q_by_id[qid]["verificationStatus"] == "CONFLICTING")
        if v_cnt == len(qorder):
            aks = "COMPLETE_OFFICIAL"
        elif v_cnt > 0 and (p_cnt > 0 or c_cnt > 0):
            aks = "MIXED"
        elif v_cnt > 0:
            aks = "PARTIAL_KEY"
        elif c_cnt > 0:
            aks = "MIXED"
        elif p_cnt > 0:
            aks = "COMMUNITY_KEY"
        else:
            aks = "NO_KEY"
        ex_obj = {
            **ed,
            "subjectId": "it3120",
            "actualQuestionCount": len(qorder),
            "answerKeyStatus": aks,
            "questionOrder": qorder,
        }
        exams_out.append(ex_obj)

    # Sort exams newest semester first, official finals before mocks
    type_ord = {"ORIGINAL_FINAL_EXAM": 0, "SAMPLE_EXAM": 1, "ORIGINAL_QUIZ": 2}
    exams_out.sort(key=lambda e: (-int(e["semester"]) if e["semester"].isdigit() else 0, type_ord.get(e["sourceType"], 9), e["id"]))

    contexts_out: list[dict[str, Any]] = []

    # Build manifest.json matching exact counts across all 9 shards
    ver_counts = {k: 0 for k in ("VERIFIED", "PROVISIONAL", "CONFLICTING", "UNVERIFIED")}
    src_counts = {k: 0 for k in ("ORIGINAL_FINAL_EXAM", "ORIGINAL_QUIZ", "ORIGINAL_OTHER_SOURCE", "ADAPTED_SOURCE", "GENERATED_PRACTICE")}
    for q in questions_out:
        ver_counts[q["verificationStatus"]] += 1
        src_counts[q["sourceType"]] += 1

    # Realistic 20-question final exam blueprint proportional to chapter exam weights & verified availability
    quotas = {
        "it3120-ch-01": 2,
        "it3120-ch-02": 1,
        "it3120-ch-03": 2,
        "it3120-ch-04": 3,
        "it3120-ch-05": 3,
        "it3120-ch-06": 3,
        "it3120-ch-07": 2,
        "it3120-ch-08": 1,
        "it3120-ch-09": 1,
        "it3120-ch-10": 2,
    }
    # Clamp quotas to actual verified pool if needed
    total_topics = sum(len(ch["topics"]) for ch in chapters)
    manifest = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3120",
        "courseCode": "IT3120",
        "nameVi": "Phân tích & Thiết kế Hệ thống",
        "nameEn": "Systems Analysis & Design",
        "shortName": "PTTKHT",
        "description": "Gói ôn thi cuối kỳ học phần IT3120 (HUST SoICT): lý thuyết OOSAD & UML 2.0 theo slide l00–l10, 18 bộ đề thi thật/thi thử/tổng ôn (20211–20251) giữ nguyên sơ đồ UML gốc và phân tầng xác minh đáp án minh bạch.",
        "packVersion": "1.0.0",
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "examDate": None,
        "defaultMockBlueprint": {
            "questionCount": sum(quotas.values()),
            "durationMinutes": 35,
            "chapterQuotas": quotas,
        },
        "counts": {
            "chapters": len(chapters),
            "topics": total_topics,
            "lessons": len(lessons),
            "questions": len(questions_out),
            "questionsByVerification": ver_counts,
            "questionsBySourceType": src_counts,
            "exams": len(exams_out),
            "cheatsheets": len(cheatsheets),
            "flashcards": len(flashcards),
            "materials": len(materials),
            "contexts": len(contexts_out),
        },
        "shards": {
            "manifest": "/packs/it3120/manifest.json",
            "chapters": "/packs/it3120/chapters.json",
            "lessons": "/packs/it3120/lessons.json",
            "questions": "/packs/it3120/questions.json",
            "exams": "/packs/it3120/exams.json",
            "cheatsheets": "/packs/it3120/cheatsheets.json",
            "flashcards": "/packs/it3120/flashcards.json",
            "materials": "/packs/it3120/materials.json",
            "contexts": "/packs/it3120/contexts.json",
        },
    }

    (PACK_DIR / "contexts.json").write_text(json.dumps(contexts_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (PACK_DIR / "questions.json").write_text(json.dumps(questions_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (PACK_DIR / "exams.json").write_text(json.dumps(exams_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (PACK_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with_figs = sum(1 for q in questions_out if q["figureRefs"])
    multi_q = sum(1 for q in questions_out if q["questionType"] == "multiple_choice")
    print("\n=== BUILD SUMMARY (IT3120 EXAMS PACK) ===")
    print(f"Exams: {len(exams_out)}")
    print(f"Unique questions: {len(questions_out)} (from {len(raw_items)} raw + {gen_added} gen)")
    print(f"Multi-exam deduplicated questions: {multi_exam_dedup_count}")
    print(f"Questions with UML/diagram figures: {with_figs}")
    print(f"Multiple-choice questions: {multi_q}")
    print(f"By verification: {ver_counts}")
    print(f"By sourceType: {src_counts}")
    print(f"Theory shards synced: chapters={len(chapters)}, topics={total_topics}, lessons={len(lessons)}, cheatsheets={len(cheatsheets)}, flashcards={len(flashcards)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
