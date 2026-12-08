#!/opt/anaconda3/bin/python3
"""Authoritative Vietnamese theory pack generator for IT3180 (Software Engineering).

Generates strictly within assigned ownership:
  - public/packs/it3180/lessons.json      (16 lessons covering C1–C9 + Pr01–Pr12)
  - public/packs/it3180/cheatsheets.json  (3 printable high-density exam cheat sheets)
  - public/packs/it3180/flashcards.json   (81 cards across all 9 chapters & 5 kinds)

All facts, page references, definitions, and worked calculations are grounded in the
59 official HUST BDP-ELearning slide decks in CNPM IT3180/Slide/ (extracted under
.work/it3180/texts/) and verified numeric assertions below.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path.cwd()
PACK_DIR = ROOT / "public" / "packs" / "it3180"
FIG_INDEX_PATH = ROOT / ".work" / "it3180" / "figures-index.json"
MAT_PATH = PACK_DIR / "materials.json"
CHAP_PATH = PACK_DIR / "chapters.json"

UPDATED_DATE = "2026-12-09"

# Load figure dimensions & provenance directly from extraction index
_FIG_MAP: dict[str, dict[str, Any]] = {
    f["figureId"]: f
    for f in json.loads(FIG_INDEX_PATH.read_text(encoding="utf-8"))["figures"]
}

_MAT_PAGES: dict[str, int] = {
    m["materialId"]: m["pageCount"]
    for m in json.loads(MAT_PATH.read_text(encoding="utf-8"))
}


def sref(
    mat_id: str,
    page: int,
    section: str,
    evidence: str = "SLIDE",
    quote: str | None = None,
) -> dict[str, Any]:
    max_p = _MAT_PAGES.get(mat_id)
    assert max_p is not None, f"Unknown materialId: {mat_id}"
    assert 1 <= page <= max_p, f"pdfPage {page} out of range 1..{max_p} for {mat_id}"
    out: dict[str, Any] = {
        "materialId": mat_id,
        "pdfPage": page,
        "section": section,
        "evidenceType": evidence,
    }
    if quote:
        out["quote"] = quote
    return out


def figref(
    fig_id: str,
    alt: str,
    caption: str,
    kind: str = "UML_DIAGRAM",
) -> dict[str, Any]:
    info = _FIG_MAP[fig_id]
    disk_path = ROOT / "public" / info["publicPath"].lstrip("/")
    assert disk_path.exists(), f"Missing figure on disk: {disk_path}"
    return {
        "id": fig_id,
        "src": info["publicPath"],
        "alt": alt,
        "caption": caption,
        "kind": kind,
        "isDerivative": False,
        "hasOriginalAnswerMarkings": False,
        "width": int(info["width"]),
        "height": int(info["height"]),
        "sourceRef": sref(
            info["materialId"],
            int(info["page"]),
            f"Minh họa từ {info['sourceFilename']}",
            evidence="DIAGRAM",
        ),
    }


def verify_numeric_examples() -> None:
    """Programmatically verify every calculation cited in lessons & cheat sheets."""
    # 1. C4.3 p.20 effort formula: total = (0.5 + 1 + 2 + 1 + 2 + 1) * C / P = 7.5 * C / P
    c_val, p_val = 4, 2
    phases = [0.5, 1.0, 2.0, 1.0, 2.0, 1.0]
    assert sum(phases) == 7.5
    assert sum(w * c_val / p_val for w in phases) == 15.0

    # 2. C4.3 p.23-24 CPM network (1-based days matching exact slide table: H=5 in table, also note diagram H=6)
    tasks = {
        "A": (12, []),
        "B": (7, ["A"]),
        "C": (6, ["A"]),
        "D": (12, ["B"]),
        "E": (10, ["C"]),
        "F": (7, ["C"]),
        "G": (9, ["F"]),
        "H": (5, ["D", "E"]),
        "I": (4, ["H"]),
        "J": (5, ["G", "D", "E"]),
    }
    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    for t in ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]:
        dur, preds = tasks[t]
        es[t] = 1 if not preds else max(ef[p] for p in preds) + 1
        ef[t] = es[t] + dur - 1
    assert ef["A"] == 12 and (es["B"], ef["B"]) == (13, 19) and (es["C"], ef["C"]) == (13, 18)
    assert (es["D"], ef["D"]) == (20, 31) and (es["E"], ef["E"]) == (19, 28)
    assert (es["F"], ef["F"]) == (19, 25) and (es["G"], ef["G"]) == (26, 34)
    assert (es["H"], ef["H"]) == (32, 36) and (es["I"], ef["I"]) == (37, 40)
    assert (es["J"], ef["J"]) == (35, 39)
    proj_dur = max(ef.values())
    assert proj_dur == 40
    # Backward pass
    succs: dict[str, list[str]] = {t: [] for t in tasks}
    for t, (_, preds) in tasks.items():
        for p in preds:
            succs[p].append(t)
    lf: dict[str, int] = {}
    ls: dict[str, int] = {}
    for t in reversed(["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]):
        dur, _ = tasks[t]
        lf[t] = proj_dur if not succs[t] else min(ls[s] for s in succs[t]) - 1
        ls[t] = lf[t] - dur + 1
    slack = {t: ls[t] - es[t] for t in tasks}
    crit = [t for t in tasks if slack[t] == 0]
    assert crit == ["A", "B", "D", "H", "I"]
    assert slack["G"] == 1 and slack["J"] == 1 and slack["E"] == 3

    # Also check alternate diagram label H=6 -> duration 41, same critical path A-B-D-H-I
    assert 12 + 7 + 12 + 6 + 4 == 41

    # 3. PERT 3-point estimation example: O=4, M=7, P=16 -> E = (4 + 28 + 16)/6 = 8, SD = (16-4)/6 = 2
    assert (4 + 4 * 7 + 16) / 6 == 8.0
    assert (16 - 4) / 6 == 2.0

    # 4. Risk Exposure RE = P * I
    assert round(0.30 * 200 + 0.15 * 500 + 0.50 * 40, 2) == 155.0

    # 5. White-box Cyclomatic Complexity V(G) = E - N + 2 = P + 1 = R
    # foo(a,b) in C9.2 p.12-14: N=7, E=9, P=3 -> V(G)=9-7+2=4=3+1
    assert 9 - 7 + 2 == 4 and 3 + 1 == 4
    # 10 independent sequential if statements -> 2^10 = 1024 paths (C9.2 p.11)
    assert 2 ** 10 == 1024
    # giamgia(thanh_vien, ma_km) in C9.4 p.10-15
    def giamgia(tv: bool, km: bool) -> int:
        kq = 10 if tv else 7
        kq += 5 if km else 3
        return kq
    assert giamgia(True, True) == 15
    assert giamgia(True, False) == 13
    assert giamgia(False, True) == 12
    assert giamgia(False, False) == 10
    # kq(qt, ck) in C9.4 p.18-22
    def kq_sv(qt: float, ck: float) -> bool:
        if qt * 0.3 + ck * 0.7 < 4:
            return False
        if qt < 3 or ck < 3:
            return False
        return True
    assert kq_sv(2, 3) is False  # 0.6 + 2.1 = 2.7 < 4
    assert round(2 * 0.3 + 8 * 0.7, 2) == 6.2 and kq_sv(2, 8) is False  # >=4 but qt<3
    assert round(7 * 0.3 + 6 * 0.7, 2) == 6.3 and kq_sv(7, 6) is True

    # 6. Black-box BVA counts: standard 4n+1, robust 6n+1
    assert 4 * 2 + 1 == 9 and 6 * 2 + 1 == 13
    # Math & Physics exam C9.6 p.13-14: m>=70, p>=70, (m+p)/2>=80
    def pass_mp(m: float, p: float) -> bool:
        return m >= 70 and p >= 70 and (m + p) / 2 >= 80
    assert pass_mp(85, 85) is True
    assert pass_mp(70, 90) is True
    assert pass_mp(72, 75) is False
    assert pass_mp(65, 98) is False


def build_lessons_part1() -> list[dict[str, Any]]:
    """Lessons 01–08 covering Chapters C1–C5."""
    return [
        # ==================== LESSON 01 (C1) ====================
        {
            "id": "it3180-les-01-software-overview",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-01",
            "topicId": "it3180-tp-se-fundamentals",
            "order": 1,
            "title": "Tổng quan về Phần mềm & Công nghệ phần mềm",
            "summary": "Nắm vững định nghĩa 3 thành phần của phần mềm, đặc trưng cốt lõi khác biệt với phần cứng, 4 lớp cấu trúc (Chất lượng – Quy trình – Phương pháp – Công cụ), 3 pha chính của Công nghệ phần mềm (SE), vai trò và các thách thức/khủng hoảng phần mềm theo slide C1.1–C1.4.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt đúng 3 thành phần cấu thành phần mềm: chương trình máy tính, cấu trúc dữ liệu và tài liệu liên quan.",
                "Giải thích được đặc trưng của phần mềm (được phát triển chứ không sản xuất hàng loạt, không hao mòn vật lý nhưng thoái hóa do thay đổi, tính vô hình và phức tạp).",
                "Phân loại phần mềm theo mô hình kinh doanh (Generic vs Custom) và 7 nhóm ứng dụng chính.",
                "Trình bày được 4 lớp của Công nghệ phần mềm (Quality Focus, Process, Methods, Tools) và 3 pha (Definition, Development, Support).",
                "Nhận diện 4 nhóm vấn đề/thách thức chính của SE: xác định đối tượng/yêu cầu, cân bằng tính năng–chi phí–thời gian, rủi ro dự án và kế thừa/bảo trì."
            ],
            "foundations": [
                "Phần mềm không chỉ là mã nguồn (source code) mà bao gồm cả dữ liệu cấu hình/cơ sở dữ liệu và tài liệu kỹ thuật lẫn hướng dẫn người dùng (slide C1.1, tr. 5–8).",
                "Công nghệ phần mềm (Software Engineering — SE) là cách tiếp cận có hệ thống, có kỷ luật và định lượng được để phát triển, vận hành và bảo trì phần mềm nhằm đạt chất lượng mong muốn đúng hạn và trong ngân sách.",
                "Khác với Khoa học máy tính (tập trung lý thuyết, thuật toán nền tảng), SE tập trung giải quyết bài toán kỹ thuật thực tế: xây dựng phần mềm quy mô lớn, nhiều phiên bản, do nhiều người cùng làm việc."
            ],
            "definitions": [
                {
                    "term": "Phần mềm (Software)",
                    "definition": "Tập hợp gồm (1) các chỉ thị/chương trình máy tính cung cấp chức năng và hiệu năng khi thực thi, (2) các cấu trúc dữ liệu cho phép chương trình thao tác thông tin, và (3) các tài liệu mô tả hoạt động, thiết kế và cách sử dụng chương trình.",
                    "note": "Trắc nghiệm hay bẫy phương án chỉ nêu 'chương trình máy tính' mà thiếu dữ liệu và tài liệu."
                },
                {
                    "term": "Công nghệ phần mềm (Software Engineering)",
                    "definition": "Lĩnh vực khoa học về các phương pháp luận, kỹ thuật và công cụ tích hợp trong quy trình sản xuất và vận hành phần mềm nhằm tạo ra phần mềm chất lượng, đúng tiến độ và trong giới hạn chi phí (IEEE / Pressman / Sommerville).",
                    "note": "Khái niệm nhấn mạnh tính hệ thống, kỷ luật và định lượng."
                },
                {
                    "term": "Sản phẩm dùng chung (Generic Product)",
                    "definition": "Phần mềm độc lập do tổ chức phát triển tạo ra và bán rộng rãi cho mọi khách hàng trên thị trường mở (ví dụ: MS Office, Photoshop, hệ quản trị CSDL); nhà phát triển kiểm soát đặc tả yêu cầu."
                },
                {
                    "term": "Sản phẩm đặt hàng (Customized / Bespoke Product)",
                    "definition": "Phần mềm được đặt làm riêng cho một khách hàng hoặc tổ chức cụ thể theo yêu cầu nghiệp vụ riêng (ví dụ: hệ thống điều khiển không lưu, ERP riêng); khách hàng kiểm soát đặc tả yêu cầu."
                },
                {
                    "term": "Mô hình phân lớp SE (Layered Technology)",
                    "definition": "Gồm 4 lớp theo thứ tự từ nền đến đỉnh: Nền tảng định hướng chất lượng (A Quality Focus) → Quy trình (Process) → Phương pháp (Methods) → Công cụ (Tools).",
                    "note": "Slide C1.2 tr. 11: mọi lớp đều hướng tới chất lượng phần mềm."
                },
                {
                    "term": "Ba pha của SE (Generic Phases)",
                    "definition": "Pha định nghĩa (Definition — xác định 'Cái gì / What'), Pha phát triển (Development — thiết kế & lập trình/kiểm thử 'Như thế nào / How'), và Pha hỗ trợ (Support — bảo trì, thích nghi, hoàn thiện và phòng ngừa khi thay đổi)."
                }
            ],
            "keyPoints": [
                "Phần mềm **không bị hao mòn vật lý** (wear out) theo thời gian như phần cứng, nhưng **bị thoái hóa** (deteriorate) vì các thay đổi/vá lỗi tích lũy làm xuất hiện lỗi mới (các gai tăng đột biến trên đường cong tỷ lệ lỗi).",
                "4 lớp công nghệ phần mềm: `Quality Focus` (lớp nền tảng, cam kết tổ chức về chất lượng), `Process` (chất keo gắn kết các lớp, khung tiến độ & bàn giao), `Methods` (kỹ thuật thực hiện: phân tích, thiết kế, code, test), `Tools` (CASE/IDE/Git tự động hóa quy trình & phương pháp).",
                "3 pha tổng quát: **Định nghĩa (What)** → **Phát triển (How)** → **Hỗ trợ (Change)** — lưu ý pha Hỗ trợ/Bảo trì thường chiếm tỷ trọng chi phí lớn nhất trong toàn bộ vòng đời (thường $> 60\\%$).",
                "4 thuộc tính cốt yếu của phần mềm tốt (Sommerville): Khả năng bảo trì (*Maintainability*), Độ tin cậy & an ninh (*Dependability & Security*), Hiệu quả tài nguyên (*Efficiency*), Tính chấp nhận được (*Acceptability*).",
                "Các nhóm ứng dụng phần mềm: phần mềm hệ thống, phần mềm ứng dụng, phần mềm khoa học–kỹ thuật, phần mềm nhúng (*Embedded*), phần mềm dòng sản phẩm, ứng dụng Web/Cloud và phần mềm AI.",
                "Ba thách thức kinh điển của SE: tính không đồng nhất (nhiều nền tảng/thiết bị), thay đổi kinh doanh & xã hội nhanh chóng, yêu cầu an ninh & lòng tin ngày càng cao."
            ],
            "formulas": [
                {
                    "name": "Quan hệ cân bằng ràng buộc dự án (Iron Triangle)",
                    "latex": "\\text{Quality} = f(\\text{Scope},\\; \\text{Cost},\\; \\text{Time})",
                    "variables": [
                        { "symbol": "\\text{Scope}", "meaning": "Phạm vi tính năng và yêu cầu sản phẩm" },
                        { "symbol": "\\text{Cost}", "meaning": "Ngân sách và nguồn lực (nhân sự, hạ tầng)" },
                        { "symbol": "\\text{Time}", "meaning": "Thời hạn bàn giao (tiến độ)" }
                    ],
                    "conditions": "Slide C1.4 tr. 10: thay đổi một cạnh (ví dụ tăng tính năng) buộc phải điều chỉnh ít nhất một cạnh còn lại hoặc chấp nhận giảm chất lượng."
                }
            ],
            "examples": [
                {
                    "title": "Đường cong hỏng hóc phần mềm khi cập nhật tính năng",
                    "context": "Một ứng dụng ngân hàng số hoạt động ổn định sau 6 tháng ra mắt, nhưng sau 4 bản cập nhật gấp liên tiếp tỷ lệ lỗi (crash rate) tăng vọt trở lại.",
                    "analysis": "Hiện tượng này không phải hao mòn cơ học (do mã nguồn không rỉ sét), mà là thoái hóa phần mềm (*software deterioration*): mỗi thay đổi vội vàng làm phát sinh lỗi phụ và tăng độ phức tạp kiến trúc, đẩy đường cong thực tế lệch cao hơn đường cong lý tưởng.",
                    "takeaway": "Cần kiểm soát thay đổi (SCM), refactoring và kiểm thử hồi quy để kìm hãm thoái hóa."
                },
                {
                    "title": "Phân biệt Generic vs Customized trong thực tế",
                    "context": "So sánh Microsoft Word với phần mềm quản lý đào tạo thiết kế riêng cho Đại học Bách khoa Hà Nội.",
                    "analysis": "MS Word là sản phẩm dùng chung (*Generic*): Microsoft tự quyết định bộ tính năng dựa trên khảo sát thị trường. Phần mềm quản lý đào tạo đặt làm riêng là *Customized*: nhà trường quyết định đặc tả yêu cầu và lịch triển khai.",
                    "takeaway": "Sự khác biệt mấu chốt là **ai sở hữu và kiểm soát đặc tả yêu cầu**."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh Phần mềm (Software) và Phần cứng (Hardware)",
                    "headers": ["Tiêu chí", "Phần cứng (Hardware)", "Phần mềm (Software)"],
                    "rows": [
                        ["Bản chất", "Vật lý, hữu hình", "Logic, vô hình (chương trình + dữ liệu + tài liệu)"],
                        ["Cách tạo ra", "Thiết kế rồi sản xuất hàng loạt (chi phí nằm ở chế tạo)", "Phát triển/kỹ nghệ (chi phí tập trung vào phân tích, thiết kế, bảo trì)"],
                        ["Đường cong lỗi", "Hình bồn tắm (Bathtub): tăng mạnh về cuối do hao mòn vật lý", "Giảm sau sửa lỗi ban đầu, nhưng có các 'gai' thoái hóa mỗi khi thay đổi"],
                        ["Sửa chữa / thay thế", "Thay linh kiện dự phòng (spare parts) giống hệt", "Không có linh kiện thay thế vật lý; phải sửa lỗi logic thiết kế/mã nguồn"],
                        ["Tái sử dụng", "Lắp ráp từ linh kiện chuẩn hóa cao", "Phức tạp hơn (thư viện, framework, API, thành phần)"]
                    ]
                },
                {
                    "title": "So sánh Khoa học máy tính (CS) và Công nghệ phần mềm (SE)",
                    "headers": ["Khía cạnh", "Khoa học máy tính (CS)", "Công nghệ phần mềm (SE)"],
                    "rows": [
                        ["Trọng tâm", "Lý thuyết nền tảng, thuật toán, độ phức tạp tính toán", "Quy trình, phương pháp, công cụ phát triển sản phẩm thực tế"],
                        ["Mục tiêu chính", "Chứng minh tính đúng đắn, tối ưu hóa lý thuyết", "Giao phần mềm chất lượng, đúng hạn, đúng ngân sách, dễ bảo trì"],
                        ["Quan hệ với người dùng", "Ít ràng buộc trực tiếp về ngân sách/con người", "Chịu ràng buộc chặt bởi khách hàng, tổ chức, nhóm nhiều người"]
                    ]
                },
                {
                    "title": "Ba pha tổng quát của Công nghệ phần mềm (Slide C1.2 tr. 16–18)",
                    "headers": ["Pha", "Câu hỏi trọng tâm", "Hoạt động điển hình"],
                    "rows": [
                        ["Định nghĩa (Definition)", "What — Cái gì?", "Phân tích hệ thống, lập kế hoạch dự án, phân tích & đặc tả yêu cầu"],
                        ["Phát triển (Development)", "How — Như thế nào?", "Thiết kế kiến trúc/chi tiết, lập trình (tạo mã), kiểm thử phần mềm"],
                        ["Hỗ trợ (Support)", "Change — Thay đổi gì?", "Bảo trì sửa lỗi, thích nghi, hoàn thiện, phòng ngừa & hỗ trợ vận hành"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Đồng nhất phần mềm với mã nguồn/file thực thi, bỏ quên cấu trúc dữ liệu và tài liệu.",
                "Nghĩ rằng phần mềm bị 'hao mòn' vật lý theo thời gian sử dụng như ổ cứng hoặc động cơ.",
                "Nhầm lẫn thứ tự 4 lớp SE: đặt `Process` hoặc `Tools` làm nền tảng thay vì `Quality Focus`.",
                "Cho rằng thêm nhiều lập trình viên vào một dự án đang trễ sẽ giúp hoàn thành nhanh hơn (Định luật Brooks: thực tế thường làm dự án trễ thêm do chi phí giao tiếp tăng theo $n(n-1)/2$)."
            ],
            "mcqTraps": [
                "Đề hỏi 'Đâu **không phải** định nghĩa của Công nghệ phần mềm?' → Đáp án bẫy là định nghĩa **chỉ nói về tạo chương trình máy tính, dữ liệu và tài liệu** (đó là định nghĩa *phần mềm*, không phải *công nghệ phần mềm* — xuất hiện trong `Quiz 0102`!).",
                "Đề hỏi 3 thành phần chính của CNPM → nhớ phân biệt `Quy trình – Phương pháp – Công cụ` (4 lớp thêm nền `Chất lượng`) và `Quy trình – Công cụ – Con người` (3 trụ cột tổ chức trong `IT4082E` Q1).",
                "Câu hỏi về 3 pha CNPM: đúng là `Định nghĩa – Phát triển – Hỗ trợ`, không phải 'Thực hiện – Đánh giá – Nâng cấp' hay 'Bắt đầu – Thực hiện – Kết thúc'.",
                "Trong câu nhiều lựa chọn (`multiple_choice`): kiểm tra kỹ cả đặc trưng 'không hao mòn vật lý' **lẫn** 'suy giảm chất lượng do thay đổi liên tục' — cả hai đều đúng."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-003", 5, "C1.1: Định nghĩa phần mềm"),
                sref("it3180-mat-003", 9, "C1.1: Đặc trưng của phần mềm"),
                sref("it3180-mat-003", 11, "C1.1: Phân loại phần mềm"),
                sref("it3180-mat-004", 11, "C1.2: 4 lớp Công nghệ phần mềm"),
                sref("it3180-mat-004", 16, "C1.2: Các giai đoạn trong CNPM"),
                sref("it3180-mat-005", 10, "C1.3: Vai trò của CNPM"),
                sref("it3180-mat-006", 10, "C1.4: Cân bằng tính năng – chi phí – thời gian")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-01" },
            "estimatedMinutes": 30,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 02 (C2 - Lifecycle & Process) ====================
        {
            "id": "it3180-les-02-lifecycle-process",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-02",
            "topicId": "it3180-tp-software-lifecycle",
            "order": 2,
            "title": "Vòng đời, Quy trình & Tài liệu phát triển phần mềm",
            "summary": "Hiểu rõ vòng đời phần mềm (SDLC), sự khác biệt giữa quy trình định hướng kế hoạch (Plan-driven) và linh hoạt (Agile), 4 hoạt động quy trình cốt lõi, hoạt động bảo trợ (Umbrella) cùng bộ tài liệu chuẩn đầu ra trong từng pha (theo C2.1, C2.2 & Pr01).",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Trình bày được các giai đoạn của vòng đời phần mềm (SDLC) từ nghiên cứu khả thi đến vận hành, bảo trì và loại bỏ.",
                "Phân biệt được 4 hoạt động cốt lõi của quy trình phần mềm (Specification, Development, Validation, Evolution) và các hoạt động bảo trợ (Umbrella).",
                "Phân biệt quy trình định hướng kế hoạch (Plan-driven) và quy trình linh hoạt (Agile).",
                "Xác định đúng tên, mục đích và thời điểm lập các tài liệu dự án phần mềm (Feasibility Report, Project Plan, SRS, SDD, Test Plan, User Manual) từ slide Pr01."
            ],
            "foundations": [
                "Vòng đời phần mềm (*Software Development Life Cycle — SDLC*) mô tả chuỗi trạng thái từ lúc hình thành ý tưởng đến khi phần mềm ngừng sử dụng (*retirement*).",
                "Quy trình phần mềm (*Software Process*) là tập hợp có cấu trúc các hoạt động, vai trò, sản phẩm trung gian và điều kiện tiên quyết/hậu kiện nhằm sản xuất phần mềm (C2.1 tr. 5–8; C2.2 tr. 10–18).",
                "Không có một quy trình duy nhất 'tốt nhất cho mọi dự án' — mọi quy trình thực tế đều cần được tinh chỉnh (*process tailoring*) theo đặc thù độ phức tạp, mức ổn định yêu cầu, ràng buộc an toàn và năng lực đội ngũ."
            ],
            "definitions": [
                {
                    "term": "Nghiên cứu khả thi (Feasibility Study)",
                    "definition": "Đánh giá nhanh ở đầu dự án xem giải pháp đề xuất có đáng đầu tư không trên các phương diện: kỹ thuật, kinh tế/chi phí–lợi ích, vận hành, pháp lý và tiến độ (C2.1 tr. 10)."
                },
                {
                    "term": "Hoạt động khung (Framework Activities)",
                    "definition": "Các hoạt động trực tiếp tạo ra sản phẩm: (1) Đặc tả (*Specification*), (2) Thiết kế & cài đặt (*Development*), (3) Kiểm định (*Validation*), (4) Tiến hóa (*Evolution*) — hoặc 5 hoạt động Pressman: Giao tiếp, Lập kế hoạch, Mô hình hóa, Xây dựng, Triển khai."
                },
                {
                    "term": "Hoạt động bảo trợ (Umbrella Activities)",
                    "definition": "Các hoạt động xuyên suốt toàn bộ quy trình nhằm kiểm soát chất lượng và tiến độ: theo dõi dự án, quản lý rủi ro, đảm bảo chất lượng (SQA), quản lý cấu hình (SCM), đo lường, rà soát kỹ thuật và quản lý tái sử dụng."
                },
                {
                    "term": "SRS (Software Requirements Specification)",
                    "definition": "Tài liệu đặc tả yêu cầu phần mềm — mô tả đầy đủ, nhất quán các yêu cầu chức năng, phi chức năng và giao diện của hệ thống cần xây dựng (Pr01)."
                },
                {
                    "term": "SDD (Software Design Description)",
                    "definition": "Tài liệu mô tả thiết kế kiến trúc, thành phần, dữ liệu và giao diện chi tiết làm cơ sở cho lập trình viên cài đặt."
                }
            ],
            "keyPoints": [
                "Chi phí sửa một lỗi **tăng theo cấp số nhân** qua từng giai đoạn: lỗi phát hiện ở pha yêu cầu rẻ nhất; lỗi lọt sang giai đoạn vận hành có thể đắt gấp hàng chục lần so với sửa ở pha phân tích.",
                "Một quy trình được mô tả đầy đủ qua: các hoạt động (*Activities*), sản phẩm đầu vào/đầu ra (*Products/Artifacts*), vai trò (*Roles*), và điều kiện tiền/hậu (*Pre-/Post-conditions*) (C2.2 tr. 17–18).",
                "Tiêu chuẩn đánh giá chất lượng sản phẩm được tham chiếu trong slide C2.2 tr. 10 gồm mô hình **ISO/IEC 9126** (6 đặc tính: Functionality, Reliability, Usability, Efficiency, Maintainability, Portability — sau mở rộng thành ISO/IEC 25010).",
                "Tài liệu dự án giúp giao tiếp giữa các bên liên quan, làm căn cứ kiểm thử/nghiệm thu và giảm phụ thuộc vào trí nhớ cá nhân khi bảo trì."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Truy vết lỗi từ vận hành ngược về đặc tả",
                    "context": "Hệ thống bán vé cho phép đặt số ghế âm sau khi lên production do thiếu kiểm tra ràng buộc trong SRS.",
                    "analysis": "Phải cập nhật lại SRS, sửa thiết kế validation, sửa code backend/frontend, viết lại test case, chạy kiểm thử hồi quy và triển khai vá nóng — tốn công sức gấp nhiều lần so với ghi rõ điều kiện `so_ghe >= 1` ngay ở pha đặc tả.",
                    "takeaway": "Kiểm tra & rà soát sớm ở pha Định nghĩa tiết kiệm chi phí lớn nhất."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Bản đồ Tài liệu chính theo giai đoạn SDLC (C2.1 & Pr01)",
                    "headers": ["Giai đoạn SDLC", "Tài liệu đầu ra chính", "Mục đích cốt lõi"],
                    "rows": [
                        ["Khởi tạo & Khảo sát", "Proposal / Project Charter, Feasibility Report", "Xác định bài toán, mục tiêu và tính khả thi"],
                        ["Lập kế hoạch", "Software Project Management Plan (SPMP)", "Phạm vi (WBS), tiến độ, ngân sách, nhân lực, rủi ro"],
                        ["Phân tích yêu cầu", "SRS (Đặc tả yêu cầu phần mềm), Use Case Spec", "Hợp đồng kỹ thuật về 'Cái gì' hệ thống phải làm"],
                        ["Thiết kế", "SDD (Tài liệu thiết kế kiến trúc & chi tiết), UI Mockup", "Định nghĩa 'Như thế nào': kiến trúc, lớp, CSDL, giao diện"],
                        ["Xây dựng", "Mã nguồn, Coding Convention, Build/Release Note", "Hiện thực hóa thiết kế thành phần mềm chạy được"],
                        ["Kiểm thử", "Test Plan, Test Cases, Test Report, Bug Log", "Chứng minh phần mềm đáp ứng SRS và tìm khiếm khuyết"],
                        ["Triển khai & Bảo trì", "User Manual, Installation Guide, Change Log", "Hướng dẫn vận hành và ghi nhận mọi thay đổi bảo trì"]
                    ]
                },
                {
                    "title": "Quy trình Định hướng kế hoạch (Plan-driven) vs Linh hoạt (Agile)",
                    "headers": ["Tiêu chí", "Plan-driven", "Agile"],
                    "rows": [
                        ["Lập kế hoạch", "Lên kế hoạch chi tiết trước cho toàn bộ dự án", "Lập kế hoạch tăng trưởng, thích nghi từng vòng lặp ngắn"],
                        ["Đo lường tiến độ", "So sánh với đường cơ sở kế hoạch ban đầu & tài liệu", "Phần mềm chạy được bàn giao sau mỗi sprint"],
                        ["Yêu cầu thay đổi", "Kiểm soát chặt qua quy trình thay đổi chính thức (CCB)", "Đón nhận thay đổi qua cập nhật Product Backlog"],
                        ["Hệ thống phù hợp", "Yêu cầu ổn định, an toàn nghiêm ngặt (y tế, hàng không)", "Yêu cầu biến động nhanh, sản phẩm thương mại/web"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nhầm lẫn **SDLC** (toàn bộ vòng đời sản phẩm kể cả bảo trì/loại bỏ) với chỉ giai đoạn lập trình.",
                "Xếp `Quản lý cấu hình (SCM)` hoặc `Quản lý rủi ro` thành một pha đơn lẻ sau lập trình thay vì là **hoạt động bảo trợ xuyên suốt**.",
                "Nhầm **SRS** (đặc tả *yêu cầu* — What) với **SDD** (đặc tả *thiết kế* — How)."
            ],
            "mcqTraps": [
                "Câu hỏi chọn 6 đặc tính chất lượng ISO 9126: *Functionality, Reliability, Usability, Efficiency, Maintainability, Portability* — cẩn thận phương án bẫy chen 'Chi phí thấp' (*Low cost*) hoặc 'Tốc độ lập trình'.",
                "Câu hỏi 'Chi phí sửa lỗi cao nhất ở giai đoạn nào?' → **Vận hành / Bảo trì** (cao hơn kiểm thử hệ thống, thiết kế và yêu cầu)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-007", 5, "C2.1: Khái niệm vòng đời & quy trình"),
                sref("it3180-mat-007", 10, "C2.1: Nghiên cứu khả thi & các giai đoạn"),
                sref("it3180-mat-008", 10, "C2.2: Quy trình trong thực tế & ISO 9126"),
                sref("it3180-mat-008", 17, "C2.2: Cách mô tả quy trình phần mềm"),
                sref("it3180-mat-001", 5, "Pr01: Tài liệu trong quy trình phần mềm")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-02", "topicId": "it3180-tp-software-lifecycle" },
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 03 (C2 - Process Models) ====================
        {
            "id": "it3180-les-03-process-models",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-02",
            "topicId": "it3180-tp-process-models",
            "order": 3,
            "title": "Các mô hình phát triển phần mềm phổ biến",
            "summary": "Phân tích chi tiết cơ chế, ưu/nhược điểm và điều kiện lựa chọn các mô hình trong slide C2.3–C2.4: Thác nước (Waterfall & sửa đổi), Mẫu thử (Throwaway & Evolutionary Prototyping), Tăng trưởng/Gia tăng (Incremental), RAD, Xoắn ốc (Spiral) và V-Model.",
            "examPriority": "CORE",
            "objectives": [
                "Mô tả đúng cơ chế thực hiện của 6 mô hình cốt lõi trong slide C2.3: Waterfall, Prototyping, Incremental/Iterative, RAD, Spiral và liên hệ với V-Model.",
                "Phân biệt chính xác Chế thử bỏ đi (Throwaway Prototyping) với Chế thử tiến hóa (Evolutionary Prototyping).",
                "Nắm vững 4 vùng/nhóm hoạt động của mô hình Xoắn ốc (Boehm) và lý do đây là mô hình **hướng rủi ro** (*risk-driven*).",
                "Chọn đúng mô hình tối ưu cho từng tình huống đề thi cuối kỳ dựa trên độ rõ yêu cầu, thời hạn, quy mô và mức độ rủi ro."
            ],
            "foundations": [
                "Mô hình thác nước (*Waterfall*) do Winston Royce đề xuất năm 1970 là mô hình tuần tự cổ điển lâu đời nhất: đầu ra của pha trước là đầu vào của pha sau (C2.3 tr. 6).",
                "Do hạn chế cứng nhắc khi yêu cầu thay đổi, các mô hình tiến hóa (*Prototyping*, *Incremental*, *Spiral*) và phát triển nhanh (*RAD*) ra đời để thu phản hồi sớm và giảm rủi ro.",
                "Trong thực tế (và câu hỏi tình huống C2.4), có thể **kết hợp** nhiều mô hình (ví dụ: dùng *Throwaway Prototyping* ở pha đầu để chốt yêu cầu, sau đó phát triển bằng *Incremental* hoặc *Waterfall*)."
            ],
            "definitions": [
                {
                    "term": "Mô hình Thác nước (Waterfall Model)",
                    "definition": "Các pha (yêu cầu → thiết kế → cài đặt → kiểm thử → vận hành) thực hiện **tuần tự**, bản cổ điển không quay lui; bản thác nước sửa đổi cho phép phản hồi ngược về pha liền trước."
                },
                {
                    "term": "Chế thử bỏ đi (Throwaway / Rapid Prototyping)",
                    "definition": "Xây dựng nhanh bản mẫu để **hiểu rõ và làm rõ yêu cầu** chưa chắc chắn cùng khách hàng, sau đó **hủy bỏ bản mẫu** và xây dựng hệ thống chính thức từ đầu theo quy trình chuẩn."
                },
                {
                    "term": "Chế thử tiến hóa (Evolutionary Prototyping)",
                    "definition": "Xây dựng bản mẫu ban đầu cho các yêu cầu đã hiểu rõ, sau đó **liên tục tinh chỉnh và mở rộng trực tiếp trên bản mẫu đó** cho đến khi trở thành hệ thống sản phẩm cuối cùng."
                },
                {
                    "term": "Mô hình Gia tăng (Incremental Model)",
                    "definition": "Chia hệ thống thành nhiều phần tăng trưởng (*increments*); mỗi increment trải qua đầy đủ phân tích–thiết kế–lập trình–kiểm thử để sớm bàn giao **sản phẩm lõi chạy được** cho khách hàng."
                },
                {
                    "term": "RAD (Rapid Application Development)",
                    "definition": "Mô hình phát triển tuần tự tốc độ cao (thường 60–90 ngày), tận dụng mạnh **tái sử dụng thành phần có sẵn** và công cụ sinh mã/tạo giao diện song song nhiều nhóm; có nhược điểm dễ thiếu tài liệu chi tiết và khó áp dụng cho dự án kỹ thuật phức tạp/rủi ro cao."
                },
                {
                    "term": "Mô hình Xoắn ốc (Spiral Model — Boehm)",
                    "definition": "Kết hợp tính lặp của Prototyping với tính có hệ thống của Waterfall, bổ sung **phân tích rủi ro tường minh** ở mỗi vòng xoắn (bán kính biểu thị chi phí tích lũy, góc quay biểu thị tiến độ qua các vùng hoạt động)."
                }
            ],
            "keyPoints": [
                "**Waterfall** chỉ thích hợp khi **yêu cầu rõ ràng, đầy đủ, ít thay đổi** ngay từ đầu (ví dụ: hệ thống tuân thủ quy định ổn định, câu 1 đề mẫu `20252`!). Nhược điểm lớn: khách hàng chỉ thấy phần mềm chạy được ở **rất muộn** (gần cuối dự án).",
                "**V-Model** là biến thể nhấn mạnh kiểm thử của Waterfall: mỗi pha phát triển (nhánh trái) gắn cặp với một cấp độ kiểm thử tương ứng (nhánh phải): Yêu cầu ↔ Acceptance Test, Thiết kế kiến trúc ↔ System Test, Thiết kế chi tiết ↔ Integration Test, Cài đặt ↔ Unit Test.",
                "**Spiral (Boehm)** gồm 4 góc phần tư kinh điển (hoặc 6 vùng Pressman trong C2.3 tr. 18): (1) Xác định mục tiêu/phương án/ràng buộc (giao tiếp & lập kế hoạch), (2) **Đánh giá & giải quyết rủi ro**, (3) Phát triển & kiểm định bản mẫu/sản phẩm, (4) Đánh giá khách hàng & lập kế hoạch vòng tiếp theo.",
                "Khi bắt đầu **mỗi vòng xoắn ốc**, nhóm xác định mục tiêu, ràng buộc và đàm phán/lập kế hoạch tài nguyên, mốc thời gian cho vòng đó (`C2.3` tr. 18).",
                "**Throwaway Prototyping** KHÔNG nên biến vội thành sản phẩm thật nếu mã viết cẩu thả (thiếu kiến trúc, hiệu năng, bảo mật) vì sẽ gây chi phí bảo trì khổng lồ.",
                "**Incremental** ưu tiên bàn giao các chức năng giá trị cao nhất ở `Increment 1` (sản phẩm lõi), giảm rủi ro thất bại toàn bộ dự án."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Chọn mô hình cho 3 tình huống đề thi điển hình",
                    "context": "(a) Hệ thống tính thuế theo thông tư cố định của Bộ Tài chính; (b) Ứng dụng đặt đồ ăn startup cần ra mắt bản MVP sau 6 tuần và khách hàng chưa rõ giao diện; (c) Hệ thống điều khiển vệ tinh quy mô lớn, công nghệ mới, rủi ro cực cao.",
                    "analysis": "(a) **Waterfall / V-Model** vì yêu cầu rõ, ổn định, cần tài liệu kiểm chứng chặt. (b) **Prototyping + Incremental / Agile** để làm rõ UI và tung bản lõi sớm. (c) **Spiral** vì quy mô lớn và bắt buộc phân tích rủi ro chuyên sâu ở từng vòng lặp.",
                    "takeaway": "Luôn đọc 3 từ khóa: *ổn định yêu cầu*, *tốc độ ra sản phẩm lõi*, *mức độ rủi ro*."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh 6 mô hình phát triển phần mềm trọng tâm (C2.3)",
                    "headers": ["Mô hình", "Đặc trưng cốt lõi", "Ưu điểm chính", "Nhược điểm chính", "Khi nào chọn?"],
                    "rows": [
                        ["Waterfall", "Tuần tự từng pha, hoàn tất pha trước mới sang pha sau", "Đơn giản, dễ quản lý mốc & tài liệu đầy đủ", "Khó quay lui khi đổi yêu cầu; thấy sản phẩm muộn", "Yêu cầu rõ ràng, ổn định, ít thay đổi"],
                        ["V-Model", "Gắn cặp từng pha phát triển với cấp độ kiểm thử", "Lập kế hoạch kiểm thử sớm, phát hiện sai sót sớm", "Vẫn cứng nhắc như Waterfall khi yêu cầu đổi", "Hệ thống cần độ tin cậy/kiểm định cao, yêu cầu rõ"],
                        ["Prototyping", "Tạo bản mẫu nhanh để lấy phản hồi khách hàng", "Làm rõ yêu cầu mơ hồ, giảm sai lệch giao diện", "Dễ bỏ qua chất lượng/tài liệu nếu giao bản mẫu thô", "Khách hàng chưa rõ yêu cầu, giao diện phức tạp"],
                        ["Incremental", "Chia nhỏ và bàn giao nhiều phần tăng trưởng", "Có sản phẩm chạy sớm, giảm rủi ro thất bại toàn cục", "Cần kiến trúc mở từ đầu; dễ chồng chéo khi tích hợp", "Cần ra sản phẩm lõi sớm, ưu tiên tính năng theo đợt"],
                        ["RAD", "Xây dựng nhanh dựa trên thành phần tái sử dụng", "Rút ngắn thời gian bàn giao (60–90 ngày)", "Khó mở rộng dự án lớn/rủi ro kỹ thuật cao; dễ thiếu tài liệu", "Hệ thống nghiệp vụ mô-đun hóa tốt, gấp tiến độ"],
                        ["Spiral", "Lặp xoắn ốc + phân tích rủi ro ở mỗi vòng", "Kiểm soát rủi ro xuất sắc cho dự án lớn, phức tạp", "Tốn kém, đòi hỏi chuyên gia đánh giá rủi ro giỏi", "Dự án lớn, ngân sách cao, rủi ro kỹ thuật/nghiệp vụ cao"]
                    ]
                },
                {
                    "title": "Phân biệt Throwaway vs Evolutionary Prototyping",
                    "headers": ["Tiêu chí", "Throwaway Prototyping", "Evolutionary Prototyping"],
                    "rows": [
                        ["Mục tiêu chính", "Khám phá các yêu cầu **chưa hiểu rõ**", "Xây dựng dần từ các yêu cầu **đã hiểu rõ**"],
                        ["Số phận bản mẫu", "Loại bỏ sau khi chốt đặc tả SRS", "Tiếp tục phát triển thành sản phẩm cuối cùng"],
                        ["Yêu cầu chất lượng mã mẫu", "Ưu tiên tốc độ, có thể bỏ qua phi chức năng", "Phải giữ cấu trúc, chất lượng và khả năng bảo trì tốt"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m64-p56-01",
                    "Sơ đồ mô hình chế thử bỏ đi (Throwaway Prototyping) trong quiz LMS IT3180",
                    "Hình minh họa quy trình chế thử (đối chiếu đường nhánh xây dựng bản mẫu vs phát triển hệ thống chính thức — `it3180-mat-064`, tr. 56).",
                    kind="ILLUSTRATION"
                ),
                figref(
                    "it3180-fig-m63-p14-01",
                    "Sơ đồ mô hình chế thử tiến hóa (Evolutionary Prototyping)",
                    "Hình minh họa vòng lặp tinh chỉnh bản mẫu trong bài kiểm tra LMS (`it3180-mat-063`, tr. 14).",
                    kind="ILLUSTRATION"
                )
            ],
            "commonMistakes": [
                "Nhầm hình vẽ **Throwaway Prototyping** (bản mẫu kết thúc bằng đặc tả rồi mới sang thiết kế/cài đặt mới) với **Evolutionary Prototyping** (bản mẫu nối thẳng ra sản phẩm bàn giao).",
                "Nghĩ rằng Spiral phù hợp cho dự án nhỏ, ít tiền (sai: chi phí đánh giá rủi ro lớn chỉ hiệu quả với dự án quy mô vừa/lớn).",
                "Nhầm **Incremental** (giao từng mảnh *hoàn chỉnh* nối tiếp) với **Iterative** (lặp lại tinh chỉnh *toàn bộ* hệ thống từ thô đến mịn)."
            ],
            "mcqTraps": [
                "Trong đề `20191 Đề 1` câu 1: mô tả *'làm theo thứ tự các pha, không quay trở lại công việc ở pha trước'* → **Waterfall cổ điển**.",
                "Trong đề mẫu `20252`: nhược điểm nổi bật của **RAD** là phát triển nhanh nhưng **có thể thiếu tài liệu chi tiết** (và cần nhân lực/thành phần tái sử dụng sẵn).",
                "Cẩn thận câu hỏi về **Spiral**: đặc trưng phân biệt nhất so với mọi mô hình khác là **phân tích rủi ro rõ ràng** (*explicit risk analysis*)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-009", 6, "C2.3: Mô hình thác nước (Royce 1970)"),
                sref("it3180-mat-009", 10, "C2.3: Mô hình mẫu thử (Prototyping)"),
                sref("it3180-mat-009", 14, "C2.3: Mô hình gia tăng (Incremental)"),
                sref("it3180-mat-009", 16, "C2.3: Mô hình RAD"),
                sref("it3180-mat-009", 18, "C2.3: Mô hình xoắn ốc (Spiral)"),
                sref("it3180-mat-010", 5, "C2.4: Ứng dụng quy trình trong thực tế")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-02", "topicId": "it3180-tp-process-models" },
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 04 (C3 - Agile Principles) ====================
        {
            "id": "it3180-les-04-agile-principles",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-03",
            "topicId": "it3180-tp-agile-principles",
            "order": 4,
            "title": "Phương pháp Agile: Tuyên ngôn, 12 nguyên tắc & Đánh giá",
            "summary": "Hiểu bản chất tư duy Agile (không phải một phương pháp đơn lẻ), thuộc lòng 4 giá trị cốt lõi của Tuyên ngôn Agile (2001), 12 nguyên tắc, các phương pháp họ Agile (Scrum, XP, Kanban), cùng ưu/nhược điểm và điều kiện áp dụng (slide C3.1–C3.3).",
            "examPriority": "CORE",
            "objectives": [
                "Phát biểu chính xác 4 giá trị cốt lõi của Tuyên ngôn Agile (Agile Manifesto, 2001) và lưu ý vế phải vẫn có giá trị.",
                "Tóm tắt và áp dụng được 12 nguyên tắc Agile vào câu hỏi tình huống trắc nghiệm.",
                "Nêu được các đặc trưng của Agile: lặp và tăng trưởng, tự tổ chức, giao tiếp trực tiếp, thích nghi thay đổi.",
                "Phân tích ưu điểm, nhược điểm và những hiểu lầm phổ biến về Agile (C3.3)."
            ],
            "foundations": [
                "Agile **không định nghĩa một quy trình/kỹ thuật cứng nhắc duy nhất**, mà là một tập hợp giá trị và nguyên tắc (tư duy phát triển linh hoạt — slide C3.2 tr. 5).",
                "Nhiều khung làm việc tuân theo Agile: **Scrum**, **Extreme Programming (XP)** (pair programming, TDD, CI, refactoring), **Kanban** (trực quan hóa luồng & giới hạn WIP), Crystal, DSDM, FDD.",
                "Tuyên ngôn Agile được công bố năm 2001 bởi 17 chuyên gia phần mềm nhằm khắc phục sự cồng kềnh, nặng tài liệu và chậm phản hồi của các mô hình kế hoạch truyền thống."
            ],
            "definitions": [
                {
                    "term": "4 giá trị cốt lõi Agile Manifesto",
                    "definition": "(1) **Cá nhân và sự tương tác** hơn quy trình và công cụ; (2) **Phần mềm chạy được** hơn tài liệu đầy đủ; (3) **Cộng tác với khách hàng** hơn đàm phán hợp đồng; (4) **Phản hồi với sự thay đổi** hơn bám sát kế hoạch.",
                    "note": "Vế bên phải VẪN có giá trị, nhưng Agile coi trọng vế bên trái hơn — không phải 'bỏ sạch tài liệu' hay 'không lập kế hoạch'!"
                },
                {
                    "term": "Extreme Programming (XP)",
                    "definition": "Phương pháp Agile tập trung mạnh vào kỹ thuật lập trình chất lượng cao: lập trình cặp (*Pair Programming*), phát triển hướng kiểm thử (*TDD*), tích hợp liên tục (*CI*), phát hành nhỏ, thiết kế đơn giản và sở hữu mã tập thể."
                },
                {
                    "term": "Kanban",
                    "definition": "Phương pháp quản lý luồng công việc trực quan (bảng cột *To Do / Doing / Done*) với quy tắc **giới hạn công việc đang làm (*WIP limit*)** và dòng chảy liên tục (không bắt buộc sprint độ dài cố định như Scrum)."
                }
            ],
            "keyPoints": [
                "Bốn cột trụ cốt lõi trong **12 nguyên tắc Agile**: (a) Ưu tiên cao nhất là làm hài lòng khách hàng qua giao phần mềm sớm & liên tục; (b) Chào đón thay đổi yêu cầu **kể cả giai đoạn muộn**; (c) Giao phần mềm chạy được thường xuyên (vài tuần đến vài tháng, ưu tiên ngắn hơn); (d) **Phần mềm chạy được là thước đo chính của tiến độ**.",
                "Giao tiếp hiệu quả nhất trong nhóm phát triển là **trò chuyện mặt đối mặt** (*face-to-face conversation*).",
                "Phát triển bền vững (*sustainable pace*): nhà tài trợ, lập trình viên và người dùng duy trì nhịp độ ổn định lâu dài (tránh OT kiệt sức).",
                "Nhóm **tự tổ chức** (*self-organizing team*) cho ra kiến trúc, yêu cầu và thiết kế tốt nhất.",
                "**Đơn giản hóa** (*Simplicity*): nghệ thuật tối đa hóa lượng công việc **chưa cần làm** (chỉ làm đúng thứ mang lại giá trị).",
                "Nhược điểm/thách thức của Agile (C3.3): đòi hỏi **khách hàng tham gia liên tục**; khó áp dụng với dự án quá lớn nhiều nhóm phân tán; khó cố định chi phí/phạm vi hợp đồng trọn gói từ đầu; dễ thiếu tài liệu khi thay đổi nhân sự; phụ thuộc cao vào kỹ năng và kỷ luật của đội ngũ."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Hiểu lầm 'Agile = Không viết tài liệu & không lập kế hoạch'",
                    "context": "Một nhóm sinh viên tuyên bố áp dụng Agile nên không viết đặc tả, không thiết kế kiến trúc và code tự do không theo kế hoạch.",
                    "analysis": "Đây là hiểu lầm kinh điển (C3.3). Agile **vẫn viết tài liệu vừa đủ** (*barely sufficient documentation*) và **lập kế hoạch liên tục** (Sprint Planning, Release Planning), chỉ tránh viết tài liệu đồ sộ sớm rồi lỗi thời.",
                    "takeaway": "Agile coi trọng phần mềm chạy được *hơn* tài liệu quá chi tiết, KHÔNG loại bỏ tài liệu hay kỷ luật."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "4 Giá trị Agile Manifesto: Ưu tiên vs Vẫn cần duy trì",
                    "headers": ["#", "Ưu tiên cao hơn (Vế trái)", "Vẫn có giá trị (Vế phải)", "Bẫy trắc nghiệm thường gặp"],
                    "rows": [
                        ["1", "Cá nhân & sự tương tác", "Quy trình & công cụ", "Đảo ngược thành 'quy trình hơn cá nhân'"],
                        ["2", "Phần mềm chạy được", "Tài liệu đầy đủ", "Nói 'cấm viết tài liệu' (SAI)"],
                        ["3", "Cộng tác với khách hàng", "Đàm phán hợp đồng", "Nói 'không cần hợp đồng' (SAI)"],
                        ["4", "Phản hồi với sự thay đổi", "Bám sát kế hoạch", "Nói 'không cần lập kế hoạch' (SAI)"]
                    ]
                },
                {
                    "title": "So sánh Agile và Waterfall",
                    "headers": ["Tiêu chí", "Waterfall", "Agile"],
                    "rows": [
                        ["Yêu cầu", "Cố định sớm, ít thay đổi", "Linh hoạt, đón nhận thay đổi kể cả giai đoạn muộn"],
                        ["Bàn giao", "Một lần ở cuối dự án", "Liên tục qua từng vòng lặp/sprint (1–4 tuần)"],
                        ["Vai trò khách hàng", "Chủ yếu ở đầu (yêu cầu) và cuối (nghiệm thu)", "Tham gia cộng tác xuyên suốt mỗi vòng lặp"],
                        ["Thước đo tiến độ", "Hoàn thành pha & tài liệu mốc", "Phần mềm chạy được (*working software*)"],
                        ["Đội ngũ", "Phân vai cứng, điều phối từ trên xuống", "Liên chức năng, tự tổ chức (*cross-functional*)"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ Agile là một mô hình cụ thể ngang hàng với Scrum (thực ra **Scrum là một khung làm việc thuộc họ Agile**).",
                "Chọn sai thước đo tiến độ chính của Agile (đáp án đúng là **phần mềm chạy được**, không phải số dòng code, số giờ làm việc hay số trang tài liệu).",
                "Tin rằng Agile phù hợp với **mọi** dự án kể cả khi khách hàng không thể tham gia phản hồi."
            ],
            "mcqTraps": [
                "Bẫy phủ định: 'Đâu **không phải** giá trị trong Tuyên ngôn Agile?' — chú ý các từ bị tráo đổi như *'Đàm phán hợp đồng hơn cộng tác khách hàng'* hoặc *'Tài liệu chi tiết hơn phần mềm chạy được'*.",
                "Nguyên tắc 'Đơn giản' trong Agile nghĩa là *tối đa hóa lượng công việc không phải làm* (làm đúng thứ cần thiết), KHÔNG phải 'chỉ làm dự án nhỏ/dễ'."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-011", 5, "C3.1: Tổng quan phương pháp Agile"),
                sref("it3180-mat-012", 5, "C3.2: Cách tiếp cận của Agile"),
                sref("it3180-mat-012", 10, "C3.2: Đặc trưng & 12 nguyên tắc Agile"),
                sref("it3180-mat-013", 5, "C3.3: Ưu – nhược điểm & thảo luận Agile")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-03", "topicId": "it3180-tp-agile-principles" },
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 05 (C3 - Scrum) ====================
        {
            "id": "it3180-les-05-scrum-process",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-03",
            "topicId": "it3180-tp-scrum-framework",
            "order": 5,
            "title": "Quy trình Scrum & Bảng quản lý Agile",
            "summary": "Nắm trọn cấu trúc 3–3–5 của Scrum: 3 trụ cột thực nghiệm (Minh bạch – Thanh tra – Thích nghi), 3 vai trò (PO, SM, Dev Team), 3 tạo tác (Product Backlog, Sprint Backlog, Increment), 5 sự kiện (Sprint, Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective), User Story, Burndown Chart và Scrum Board (C3.4 & Pr02).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt rạch ròi trách nhiệm của Product Owner (PO), Scrum Master (SM) và Development Team (Developers).",
                "Phân biệt chính xác Product Backlog vs Sprint Backlog vs Increment (và Definition of Done — DoD).",
                "Phân biệt Sprint Review (xem xét **sản phẩm**) với Sprint Retrospective (cải tiến **quy trình & cách làm việc**).",
                "Viết được User Story chuẩn (`As a... I want... So that...`) và đọc biểu đồ Burndown Chart / ước lượng Velocity."
            ],
            "foundations": [
                "Scrum dựa trên lý thuyết kiểm soát quy trình thực nghiệm với 3 trụ cột: **Minh bạch (*Transparency*)**, **Thanh tra (*Inspection*)** và **Thích nghi (*Adaptation*)**.",
                "Mọi công việc trong Scrum diễn ra trong các **Sprint** có khung thời gian cố định (*time-boxed*), thường dài **1–4 tuần** (tối đa 1 tháng), nối tiếp nhau liên tục không khoảng trống (C3.4 tr. 6–18)."
            ],
            "definitions": [
                {
                    "term": "Product Owner (PO)",
                    "definition": "Một cá nhân duy nhất chịu trách nhiệm **tối đa hóa giá trị sản phẩm** và quản lý, sắp xếp độ ưu tiên cho **Product Backlog** (đại diện tiếng nói khách hàng/nghiệp vụ — C3.4 tr. 12)."
                },
                {
                    "term": "Scrum Master (SM)",
                    "definition": "Người phục vụ–dẫn dắt (*servant leader*), đảm bảo cả nhóm hiểu & tuân thủ đúng quy trình Scrum, **gỡ bỏ trở ngại (*impediments*)** và bảo vệ nhóm khỏi nhiễu bên ngoài — **KHÔNG phải** sếp/PM giao việc kiểu mệnh lệnh."
                },
                {
                    "term": "Development Team (Developers)",
                    "definition": "Nhóm **tự tổ chức, liên chức năng** (thường 3–9 người), trực tiếp thiết kế, lập trình, kiểm thử để biến Sprint Backlog thành Increment đạt chuẩn *Done* mỗi Sprint."
                },
                {
                    "term": "Product Backlog",
                    "definition": "Danh sách duy nhất, được **sắp xếp theo thứ tự ưu tiên** và tiến hóa liên tục, chứa mọi tính năng, yêu cầu, cải tiến và sửa lỗi cần cho sản phẩm (do **PO** sở hữu)."
                },
                {
                    "term": "Sprint Backlog",
                    "definition": "Tập hợp các hạng mục được chọn từ Product Backlog cho Sprint hiện tại + **kế hoạch hành động chi tiết** để hoàn thành mục tiêu Sprint (do **Dev Team** sở hữu)."
                },
                {
                    "term": "User Story & Story Point",
                    "definition": "Mô tả ngắn gọn yêu cầu từ góc nhìn người dùng: *'Là một [vai trò], tôi muốn [chức năng] để [lợi ích]'*; tiêu chí **INVEST** (Independent, Negotiable, Valuable, Estimable, Small, Testable). Story Point đo độ phức tạp/nỗ lực **tương đối** (thường dùng dãy Fibonacci: 1, 2, 3, 5, 8, 13...)."
                }
            ],
            "keyPoints": [
                "**Sprint Planning**: họp đầu Sprint để trả lời *Why* (Sprint Goal), *What* (chọn item từ Product Backlog) và *How* (chia nhỏ task vào Sprint Backlog). Tối đa ~8 giờ cho Sprint 1 tháng.",
                "**Daily Scrum (Daily Stand-up)**: họp ngắn cố định **15 phút** mỗi ngày cho **Dev Team** đồng bộ kế hoạch 24 giờ tới (3 câu kinh điển: hôm qua làm gì, hôm nay làm gì, có trở ngại gì?). Không phải buổi báo cáo tiến độ cho sếp!",
                "**Sprint Review**: cuối Sprint (≤ 4 giờ/Sprint 1 tháng), **demo Increment chạy được** cho stakeholders & PO để thu phản hồi và điều chỉnh Product Backlog (tập trung vào **Sản phẩm**).",
                "**Sprint Retrospective**: sau Review và trước Sprint Planning kế tiếp (≤ 3 giờ/Sprint 1 tháng), nội bộ Scrum Team nhìn lại **con người, quy trình, công cụ** để đề xuất cải tiến (tập trung vào **Quy trình**).",
                "**Definition of Done (DoD)**: tiêu chuẩn chất lượng chung minh bạch xác định khi nào một Increment thực sự hoàn tất (đã code, review, test pass, tài liệu cần thiết...).",
                "**Burndown Chart** (Pr02): trục hoành là **thời gian (ngày trong Sprint)**, trục tung là **khối lượng công việc còn lại** (Story Points hoặc giờ). Đường thực tế **nằm trên** đường lý tưởng → đang **chậm tiến độ**; **nằm dưới** → đang **vượt tiến độ**."
            ],
            "formulas": [
                {
                    "name": "Số Sprint dự kiến theo Velocity trung bình",
                    "latex": "N_{\\text{sprint}} = \\left\\lceil \\frac{\\text{Total Remaining Story Points}}{V_{\\text{avg}}} \\right\\rceil",
                    "variables": [
                        { "symbol": "\\text{Total Remaining Story Points}", "meaning": "Tổng điểm Story Points còn lại trong Product Backlog" },
                        { "symbol": "V_{\\text{avg}}", "meaning": "Vận tốc trung bình (số Story Points hoàn thành đạt DoD mỗi Sprint)" }
                    ],
                    "conditions": "Chỉ tính Story Points của các hạng mục **đạt đủ Definition of Done** trong Sprint (không tính công việc dang dở)."
                }
            ],
            "examples": [
                {
                    "title": "Xử lý yêu cầu khẩn cấp giữa Sprint",
                    "context": "Đang ở ngày thứ 6 của Sprint 2 tuần, một bên liên quan yêu cầu trực tiếp lập trình viên thêm ngay tính năng mới không có trong Sprint Backlog.",
                    "analysis": "Lập trình viên KHÔNG tự ý chèn việc. Yêu cầu phải chuyển cho **Product Owner** đánh giá và đưa vào **Product Backlog** cho Sprint sau. Nếu thực sự làm Sprint Goal lỗi thời, **chỉ duy nhất Product Owner** có quyền hủy Sprint.",
                    "takeaway": "Scrum Master bảo vệ nhóm; chỉ PO có quyền sắp xếp Product Backlog và hủy Sprint."
                }
            ],
            "workedCalculations": [
                {
                    "title": "Tính Velocity và dự báo số Sprint còn lại",
                    "problem": "Một nhóm Scrum hoàn thành đạt DoD lần lượt 22, 26 và 24 Story Points trong 3 Sprint đầu (bỏ qua 1 story 5 điểm mới xong 80% ở Sprint 3). Product Backlog còn lại 110 Story Points. Dự kiến cần thêm bao nhiêu Sprint?",
                    "steps": [
                        "Không cộng story 5 điểm dang dở (chưa đạt DoD).",
                        "Tính Velocity trung bình: $V_{\\text{avg}} = \\frac{22 + 26 + 24}{3} = \\frac{72}{3} = 24$ điểm/Sprint.",
                        "Tính số Sprint cần thêm: $\\frac{110}{24} \\approx 4.58 \\Rightarrow \\lceil 4.58 \\rceil = 5$ Sprint."
                    ],
                    "result": "$V_{\\text{avg}} = 24$ SP/Sprint; cần thêm **$5$ Sprint**.",
                    "note": "Trong thực tế, velocity chỉ có ý nghĩa nội bộ cho từng nhóm, không dùng để so sánh hai nhóm khác nhau."
                }
            ],
            "comparisonTables": [
                {
                    "title": "3 Vai trò trong Scrum Team (C3.4 tr. 12)",
                    "headers": ["Vai trò", "Sở hữu tạo tác", "Trách nhiệm cốt lõi", "KHÔNG làm gì?"],
                    "rows": [
                        ["Product Owner (1 người)", "Product Backlog", "Tối đa hóa giá trị, viết & sắp xếp ưu tiên backlog, chốt nghiệm thu", "Không ép cách làm kỹ thuật hay phân task từng ngày cho Dev"],
                        ["Scrum Master (1 người)", "Không sở hữu backlog", "Huấn luyện Scrum, gỡ bỏ trở ngại (*impediments*), điều phối sự kiện", "Không phải Project Manager giao việc/đánh giá thưởng phạt"],
                        ["Development Team (3–9 người)", "Sprint Backlog & Increment", "Tự tổ chức thiết kế, lập trình, kiểm thử, ước lượng effort", "Không tự ý thay đổi Sprint Goal hay nhận việc ngoài backlog"]
                    ]
                },
                {
                    "title": "Phân biệt 5 Sự kiện (Events) trong Scrum",
                    "headers": ["Sự kiện", "Thời lượng (Sprint 1 tháng)", "Người tham gia chính", "Mục tiêu trọng tâm"],
                    "rows": [
                        ["Sprint", "1–4 tuần (cố định)", "Cả Scrum Team", "Vật chứa (*container*) tạo ra ≥ 1 Increment đạt *Done*"],
                        ["Sprint Planning", "Tối đa 8 giờ", "Cả Scrum Team", "Xác định Sprint Goal, chọn item & lập kế hoạch thực hiện"],
                        ["Daily Scrum", "Tối đa 15 phút/ngày", "Development Team (SM/PO tùy chọn)", "Đồng bộ tiến độ & phát hiện trở ngại trong 24h tới"],
                        ["Sprint Review", "Tối đa 4 giờ", "Scrum Team + Stakeholders", "Thanh tra **Increment (sản phẩm)** & cập nhật Product Backlog"],
                        ["Sprint Retrospective", "Tối đa 3 giờ", "Nội bộ Scrum Team", "Thanh tra **quy trình, con người, công cụ** để cải tiến Sprint sau"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nhầm **Sprint Review** (kiểm tra sản phẩm với khách hàng) với **Sprint Retrospective** (nhìn lại quy trình nội bộ nhóm).",
                "Nhầm **Scrum Master** là người sắp xếp Product Backlog (sai — đó là **Product Owner**!).",
                "Đọc ngược **Burndown Chart**: tưởng đường thực tế *cao hơn* đường lý tưởng là làm nhanh hơn (sai — trục tung là việc **còn lại**, càng cao càng chậm!)."
            ],
            "mcqTraps": [
                "Thời lượng cố định của **Daily Scrum** luôn là **15 phút**, bất kể Sprint dài 1, 2 hay 4 tuần!",
                "Ai sở hữu **Sprint Backlog**? → **Development Team** (còn **Product Backlog** thuộc **Product Owner**).",
                "Câu hỏi về vai trò duy nhất được quyền **hủy Sprint** (Cancel Sprint) → **Product Owner**.",
                "Câu hỏi về Story Point: đo độ phức tạp/rủi ro/nỗ lực *tương đối*, KHÔNG phải số giờ tuyệt đối."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-014", 6, "C3.4: Khái niệm & nguyên tắc Scrum"),
                sref("it3180-mat-014", 12, "C3.4: 3 vai trò trong Scrum"),
                sref("it3180-mat-014", 18, "C3.4: Các sự kiện trong Scrum"),
                sref("it3180-mat-002", 5, "Pr02: Lập bảng quản lý theo mô hình Agile")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-03", "topicId": "it3180-tp-scrum-framework" },
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 06 (C4 - PM Processes & Planning/CPM) ====================
        {
            "id": "it3180-les-06-project-planning",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-04",
            "topicId": "it3180-tp-project-planning",
            "order": 6,
            "title": "Quản lý dự án, Lập kế hoạch, WBS & Mạng PERT/CPM",
            "summary": "Hệ thống hóa 5 nhóm quy trình quản lý dự án (PMBOK), cấu trúc phân rã công việc (WBS), kỹ thuật ước lượng nỗ lực/chi phí, biểu đồ Gantt và thuật toán tìm đường găng (Critical Path Method — CPM) kèm bài giải đầy đủ theo đúng ví dụ mạng 10 nhiệm vụ trên slide C4.3 tr. 20–24.",
            "examPriority": "CORE",
            "objectives": [
                "Phân loại đúng hoạt động vào 5 nhóm quy trình PMBOK: Khởi tạo, Lập kế hoạch, Thực thi, Giám sát & Kiểm soát, Đóng dự án.",
                "Thiết kế và nhận diện đúng cấu trúc phân rã công việc WBS (Work Breakdown Structure) và gói công việc (*Work Package*).",
                "Áp dụng công thức ước lượng ngày công theo độ phức tạp/năng suất (slide C4.3 tr. 20) và ước lượng 3 điểm PERT.",
                "Thực hiện thành thạo lượt xuôi (ES, EF) và lượt ngược (LS, LF) trên mạng CPM để tính độ dự trữ (Slack/Float) và xác định **đường găng (Critical Path)**."
            ],
            "foundations": [
                "Dự án là một nỗ lực **tạm thời** (có ngày bắt đầu và kết thúc xác định) nhằm tạo ra một sản phẩm, dịch vụ hoặc kết quả **duy nhất** (C4.1).",
                "Quản lý dự án phần mềm tập trung vào 4P: *People* (Con người — quan trọng nhất), *Product* (Sản phẩm), *Process* (Quy trình), *Project* (Dự án).",
                "Lịch trình dự án phụ thuộc vào độ dài **đường dài nhất** trên mạng công việc — chính là **đường găng (Critical Path)**; trễ bất kỳ tác vụ nào trên đường găng sẽ làm trễ toàn bộ dự án!"
            ],
            "definitions": [
                {
                    "term": "WBS (Work Breakdown Structure)",
                    "definition": "Cấu trúc phân cấp phân rã toàn bộ phạm vi dự án thành các phần nhỏ hơn, quản lý được; mức **lá (thấp nhất)** của WBS gọi là **gói công việc (*Work Package*)** dùng để ước lượng chi phí và thời gian."
                },
                {
                    "term": "Đường găng (Critical Path)",
                    "definition": "Đường đi có **tổng thời lượng dài nhất** từ điểm bắt đầu đến điểm kết thúc trong mạng công việc CPM/PERT, quyết định **thời gian tối thiểu** để hoàn thành dự án. Mọi tác vụ trên đường găng có độ dự trữ $Slack = 0$."
                },
                {
                    "term": "Độ dự trữ / Độ trễ cho phép (Slack / Total Float)",
                    "definition": "Khoảng thời gian tối đa một tác vụ có thể bị trì hoãn mà **không làm trễ ngày hoàn thành toàn dự án**: $Slack = LS - ES = LF - EF$."
                },
                {
                    "term": "4 kiểu phụ thuộc tác vụ",
                    "definition": "**FS** (*Finish-to-Start*, phổ biến nhất: A xong → B bắt đầu), **SS** (*Start-to-Start*), **FF** (*Finish-to-Finish*), **SF** (*Start-to-Finish*)."
                },
                {
                    "term": "Biểu đồ Gantt (Gantt Chart)",
                    "definition": "Biểu đồ thanh ngang hiển thị lịch trình tác vụ theo trục thời gian (ngày bắt đầu, độ dài, tiến độ, mốc *milestone*), trực quan cho theo dõi nhưng kém rõ phụ thuộc mạng phức tạp hơn PERT/CPM."
                }
            ],
            "keyPoints": [
                "5 nhóm quy trình PMBOK (C4.2): (1) **Initiating** (khởi tạo, lập *Project Charter*), (2) **Planning** (WBS, lịch trình, ngân sách, rủi ro), (3) **Executing** (triển khai, điều phối nhóm), (4) **Monitoring & Controlling** (theo dõi tiến độ, **kiểm soát thay đổi**, đo lường sai lệch — câu hỏi hay ra ở đề mẫu `20252`!), (5) **Closing** (nghiệm thu, bàn giao, *lessons learned*).",
                "5 nhóm quy trình **KHÔNG phải** 5 pha tuần tự một lần rồi xong — đặc biệt *Monitoring & Controlling* chạy **chồng lấn xuyên suốt** dự án.",
                "Mạng CPM có thể có **nhiều hơn một đường găng** (nếu hai đường có cùng tổng độ dài cực đại).",
                "Muốn **rút ngắn thời gian hoàn thành dự án**, PHẢI rút ngắn tác vụ nằm trên **tất cả các đường găng** (chú ý sau khi rút ngắn, một đường khác có thể trở thành đường găng mới!). Rút ngắn tác vụ ngoài đường găng ($Slack > 0$) **không** giảm tổng thời gian dự án!",
                "Hai kỹ thuật nén lịch trình: **Crashing** (thêm tài nguyên/chi phí vào tác vụ găng) và **Fast-tracking** (chạy song song các tác vụ vốn tuần tự — tăng rủi ro làm lại)."
            ],
            "formulas": [
                {
                    "name": "Ước lượng ngày công theo chức năng (Slide C4.3 tr. 20)",
                    "latex": "E_{\\text{total}} = (0.5 + 1 + 2 + 1 + 2 + 1) \\cdot \\frac{C}{P} = 7.5 \\cdot \\frac{C}{P}",
                    "variables": [
                        { "symbol": "C", "meaning": "Độ phức tạp của chức năng" },
                        { "symbol": "P", "meaning": "Năng suất nhóm/lập trình viên" },
                        { "symbol": "E_{\\text{total}}", "meaning": "Tổng số ngày công (Phân tích 0.5, Thiết kế 1, Code FE 2, Test FE 1, Code BE 2, Test BE 1)", "unit": "man-day" }
                    ],
                    "conditions": "Hệ số minh họa trực tiếp từ bảng ước lượng trong slide C4.3 tr. 20 (`it3180-mat-017`)."
                },
                {
                    "name": "Lượt xuôi – Lượt ngược & Độ dự trữ CPM (đánh số ngày từ 1)",
                    "latex": "EF = ES + d - 1,\\quad LS = LF - d + 1,\\quad \\text{Slack} = LS - ES = LF - EF",
                    "variables": [
                        { "symbol": "ES, EF", "meaning": "Bắt đầu sớm nhất (*Earliest Start*), Kết thúc sớm nhất (*Earliest Finish*)" },
                        { "symbol": "LS, LF", "meaning": "Bắt đầu muộn nhất (*Latest Start*), Kết thúc muộn nhất (*Latest Finish*)" },
                        { "symbol": "d", "meaning": "Thời lượng (*duration*) của tác vụ" }
                    ],
                    "conditions": "Nếu đánh số mốc từ $0$ (dạng chuẩn PERT quốc tế) thì $EF = ES + d$, $LS = LF - d$; công thức $\\text{Slack} = LS - ES$ **không đổi** ở cả hai quy ước!"
                },
                {
                    "name": "Ước lượng 3 điểm PERT (tham khảo bài tập ước lượng)",
                    "latex": "t_E = \\frac{O + 4M + P}{6},\\qquad \\sigma = \\frac{P - O}{6}",
                    "variables": [
                        { "symbol": "O", "meaning": "Thời gian lạc quan nhất (*Optimistic*)" },
                        { "symbol": "M", "meaning": "Thời gian khả dĩ nhất (*Most likely*)" },
                        { "symbol": "P", "meaning": "Thời gian bi quan nhất (*Pessimistic*)" }
                    ],
                    "conditions": "Phân phối Beta; công thức kỳ vọng $t_E$ đặt trọng số $4$ cho giá trị khả dĩ nhất $M$."
                }
            ],
            "examples": [
                {
                    "title": "Bẫy rút ngắn tác vụ trên mạng PERT/CPM",
                    "context": "Dự án có 2 nhánh song song: nhánh 1 dài 20 ngày, nhánh 2 dài 18 ngày. Nếu rút ngắn 5 ngày ở một tác vụ thuộc nhánh 1 thì tổng thời gian dự án giảm bao nhiêu ngày?",
                    "analysis": "Nhánh 1 giảm từ $20 \\to 15$ ngày, nhưng nhánh 2 vẫn dài $18$ ngày và trở thành **đường găng mới**! Do đó tổng thời gian chỉ giảm từ $20 \\to 18$, tức **giảm 2 ngày** (chứ không phải 5 ngày!).",
                    "takeaway": "Dạng câu hỏi rất hay gặp trong `quiz cô Mai Anh` (p.13) và đề `20252` (`m80-p05-01`). Luôn tính lại MỌI đường đi sau khi rút ngắn!"
                }
            ],
            "workedCalculations": [
                {
                    "title": "Giải mạng CPM 10 nhiệm vụ đúng theo Slide C4.3 tr. 23–24",
                    "problem": "Cho bảng mạng CPM (đơn vị ngày, đánh số ngày từ 1): `A(12, -)`, `B(7, A)`, `C(6, A)`, `D(12, B)`, `E(10, C)`, `F(7, C)`, `G(9, F)`, `H(5, D&E)`, `I(4, H)`, `J(5, G&D&E)`. Xác định $ES, EF, LS, LF$, Slack và đường găng.",
                    "steps": [
                        "Lượt xuôi ($ES = \\max(EF_{\\text{trước}}) + 1,\\; EF = ES + d - 1$): `A:[1,12]`, `B:[13,19]`, `C:[13,18]`, `D:[20,31]`, `E:[19,28]`, `F:[19,25]`, `G:[26,34]`.",
                        "Tiếp tục lượt xuôi: `H` sau `D(31), E(28)` $\\Rightarrow ES_H = 32, EF_H = 36$; `I` sau `H(36)` $\\Rightarrow [37, 40]$; `J` sau `G(34), D(31), E(28)` $\\Rightarrow ES_J = 35, EF_J = 39$.",
                        "Tổng thời gian dự án = $\\max(EF_I, EF_J) = \\max(40, 39) = 40$ ngày.",
                        "Lượt ngược ($LF = \\min(LS_{\\text{sau}}) - 1,\\; LS = LF - d + 1$): `I:[37,40] (Slack=0)`, `J:[36,40] (Slack=1)`, `H:[32,36] (Slack=0)`, `G:[27,35] (Slack=1)`, `F:[20,26] (Slack=1)`, `E:[22,31] (Slack=3)`, `D:[20,31] (Slack=0)`, `C:[14,19] (Slack=1)`, `B:[13,19] (Slack=0)`, `A:[1,12] (Slack=0)`."
                    ],
                    "result": "Thời gian hoàn thành tối thiểu **$40$ ngày**; Đường găng: **$A \\to B \\to D \\to H \\to I$** (các tác vụ có $\\text{Slack} = 0$).",
                    "note": "Lưu ý: trên hình vẽ slide C4.3 tr. 23 ô H ghi `6` trong khi bảng ghi `5`. Nếu dùng $H=6$ thì tổng thời gian là $12+7+12+6+4 = 41$ ngày, đường găng vẫn là $A \\to B \\to D \\to H \\to I$. Đã kiểm chứng bằng Python."
                },
                {
                    "title": "Tính nhanh ngày công chức năng (Slide C4.3 tr. 20) & PERT 3 điểm",
                    "problem": "(a) Một chức năng có độ phức tạp $C = 4$, năng suất $P = 2$. Tính tổng ngày công theo bảng C4.3. (b) Một tác vụ có $O=4, M=7, P=16$ ngày. Tính $t_E$ và $\\sigma$.",
                    "steps": [
                        "(a) Phân tích $= 0.5 \\times 4/2 = 1$; Thiết kế $= 2$; Code FE $= 4$; Test FE $= 2$; Code BE $= 4$; Test BE $= 2$.",
                        "(a) Tổng ngày công $E_{\\text{total}} = 1 + 2 + 4 + 2 + 4 + 2 = 15$ man-days ($= 7.5 \\times 4/2$).",
                        "(b) $t_E = \\frac{4 + 4(7) + 16}{6} = \\frac{48}{6} = 8$ ngày; $\\sigma = \\frac{16 - 4}{6} = 2$ ngày."
                    ],
                    "result": "(a) **$15$ ngày công**; (b) **$t_E = 8$ ngày, $\\sigma = 2$ ngày**."
                }
            ],
            "comparisonTables": [
                {
                    "title": "5 Nhóm quy trình quản lý dự án (Slide C4.2)",
                    "headers": ["Nhóm quy trình", "Mục đích chính", "Đầu ra / Hoạt động tiêu biểu"],
                    "rows": [
                        ["Khởi tạo (Initiating)", "Xác nhận và cấp phép chính thức cho dự án/pha", "Project Charter, xác định Stakeholders"],
                        ["Lập kế hoạch (Planning)", "Định nghĩa phạm vi, mục tiêu và kế hoạch hành động", "WBS, ước lượng, Gantt/CPM, ngân sách, kế hoạch rủi ro"],
                        ["Thực thi (Executing)", "Điều phối nhân lực và tài nguyên để thực hiện kế hoạch", "Sản phẩm bàn giao, quản lý nhóm, đảm bảo chất lượng"],
                        ["Giám sát & Kiểm soát (Monitoring & Controlling)", "Theo dõi, rà soát tiến độ và quản lý thay đổi", "Báo cáo sai lệch, kiểm soát phạm vi/chi phí/lịch trình"],
                        ["Đóng dự án (Closing)", "Hoàn tất chính thức hợp đồng và lưu trữ tri thức", "Nghiệm thu, bàn giao, tổng kết bài học (*lessons learned*)"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m80-p05-01",
                    "Mạng công việc PERT/CPM trong đề mẫu IT3180 kỳ 20252",
                    "Ví dụ sơ đồ mạng công việc tính đường găng từ đề mẫu `20252` (`it3180-mat-080`, tr. 5).",
                    kind="CHART"
                ),
                figref(
                    "it3180-fig-m76-p03-01",
                    "Sơ đồ WBS / mạng công việc trong đề ôn tập IT4082E",
                    "Minh họa cấu trúc/mạng lập kế hoạch dự án (`it3180-mat-076`, tr. 3).",
                    kind="CHART"
                )
            ],
            "commonMistakes": [
                "Tưởng đường găng là đường **ngắn nhất** (SAI — đường găng là đường **dài nhất**, quyết định thời gian *tối thiểu* để xong tất cả tác vụ!).",
                "Lẫn lộn quy ước đánh số ngày từ 1 ($EF = ES + d - 1$) với mốc từ 0 ($EF = ES + d$), làm lệch 1 ngày khi làm bài tính tay.",
                "Nhầm mức **Work Package** nằm ở đỉnh WBS (sai — nó nằm ở **mức thấp nhất / Lowest level**!)."
            ],
            "mcqTraps": [
                "Đề hỏi *'Work Package nằm ở mức nào của WBS?'* → **Mức thấp nhất (*Lowest*)** (`it3180-mat-076` tr. 3).",
                "Đề hỏi *'Theo dõi sai lệch tiến độ và kiểm soát thay đổi thuộc nhóm quy trình nào?'* → **Giám sát & Kiểm soát (*Monitoring & Controlling*)** (đề mẫu `20252` tr. 2!).",
                "Nếu đề tăng độ dài 1 tác vụ ngoài đường găng thêm $\\Delta t \\le \\text{Slack}$ → tổng thời gian dự án **KHÔNG đổi**."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-015", 5, "C4.1: Tổng quan quản lý dự án"),
                sref("it3180-mat-016", 12, "C4.2: 5 nhóm quy trình quản lý dự án"),
                sref("it3180-mat-017", 17, "C4.3: Ước lượng dự án"),
                sref("it3180-mat-017", 20, "C4.3: Bảng ước lượng ngày công"),
                sref("it3180-mat-017", 23, "C4.3: Ví dụ mạng CPM (10 nhiệm vụ)")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-04", "topicId": "it3180-tp-project-planning" },
            "estimatedMinutes": 40,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 07 (C4 - Risk Management) ====================
        {
            "id": "it3180-les-07-risk-management",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-04",
            "topicId": "it3180-tp-risk-management",
            "order": 7,
            "title": "Quản lý rủi ro dự án phần mềm",
            "summary": "Nắm vững bản chất rủi ro (bất định + tổn thất), phân loại rủi ro, quy trình quản lý rủi ro 5 bước, đánh giá mức độ phơi nhiễm (Risk Exposure) và 4 chiến lược ứng phó chuẩn trên slide C4.4 (Avoid – Transfer – Mitigate – Accept).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt được rủi ro (*Risk* — có xác suất xảy ra trong tương lai) với vấn đề/sự cố (*Issue* — đã xảy ra).",
                "Phân loại rủi ro phần mềm: Dự án, Sản phẩm/Kỹ thuật, Kinh doanh, An toàn & Bảo mật.",
                "Trình bày đúng trình tự quy trình quản lý rủi ro trên slide C4.4 tr. 10.",
                "Tính được mức phơi nhiễm rủi ro $RE = P \\times I$ để xếp hạng ưu tiên và chọn đúng chiến lược ứng phó (Tránh, Chuyển, Giảm thiểu, Chấp nhận)."
            ],
            "foundations": [
                "**Không thể loại trừ 100% rủi ro** trong dự án phần mềm; mục tiêu của quản lý rủi ro là **chủ động** nhận diện, ưu tiên và kiểm soát thiệt hại trước khi sự cố xảy ra (C4.4 tr. 6).",
                "Quản lý rủi ro gồm 2 đặc tính định nghĩa: **tính bất định (*uncertainty*)** ($0 < P < 1$) và **tổn thất (*loss*)** nếu rủi ro xảy ra."
            ],
            "definitions": [
                {
                    "term": "Rủi ro (Risk)",
                    "definition": "Một sự kiện hoặc điều kiện không chắc chắn; nếu xảy ra sẽ ảnh hưởng (thường là tiêu cực) tới ít nhất một mục tiêu của dự án (phạm vi, tiến độ, chi phí, chất lượng)."
                },
                {
                    "term": "Mức phơi nhiễm rủi ro (Risk Exposure — RE)",
                    "definition": "Giá trị kỳ vọng của tổn thất do rủi ro gây ra, bằng tích giữa xác suất xảy ra ($P$) và mức độ tác động ($I$): $RE = P \\times I$."
                },
                {
                    "term": "Kế hoạch dự phòng (Contingency Plan)",
                    "definition": "Phương án hành động chuẩn bị sẵn để kích hoạt **KHI rủi ro thực sự xảy ra** (khác với *Mitigation* thực hiện *TRƯỚC* khi rủi ro xảy ra để giảm $P$ hoặc $I$)."
                }
            ],
            "keyPoints": [
                "Quy trình quản lý rủi ro 5 bước (C4.4 tr. 10): (1) Lập kế hoạch quản lý rủi ro → (2) **Xác định rủi ro** (*Identification*) → (3) **Phân tích ảnh hưởng rủi ro** (định tính & định lượng: xác suất, tác động, thời điểm, phân loại) → (4) **Lập kế hoạch ứng phó rủi ro** (*Response Planning*) → (5) **Theo dõi và giám sát rủi ro** (*Monitoring*).",
                "4 kiểu ứng phó rủi ro tiêu cực chuẩn (C4.4 tr. 17–18): **Tránh (*Avoid*)**, **Chuyển (*Transfer*)**, **Giảm thiểu (*Mitigate*)**, **Chấp nhận (*Accept*)**.",
                "Ví dụ trực tiếp từ slide C4.4 tr. 18 với rủi ro kỹ thuật: *Tránh* = thay đổi yêu cầu, chỉ dùng nền tảng/ngôn ngữ đã quen thuộc; *Chuyển* = mua mô-đun/công cụ có sẵn (hoặc thuê ngoài/bảo hiểm); *Giảm thiểu* = đào tạo nhân sự, làm prototype sớm; *Chấp nhận* = trích quỹ dự phòng và theo dõi.",
                "Phân loại 3 nhóm kinh điển (Sommerville): **Rủi ro dự án** (ảnh hưởng lịch trình/nguồn lực — vd. mất nhân sự chủ chốt), **Rủi ro sản phẩm** (ảnh hưởng chất lượng/hiệu năng phần mềm — vd. lỗi thư viện), **Rủi ro kinh doanh** (ảnh hưởng tổ chức — vd. đối thủ tung sản phẩm trước)."
            ],
            "formulas": [
                {
                    "name": "Mức phơi nhiễm rủi ro (Risk Exposure)",
                    "latex": "RE = P \\times I",
                    "variables": [
                        { "symbol": "P", "meaning": "Xác suất xảy ra rủi ro ($0 \\le P \\le 1$)" },
                        { "symbol": "I", "meaning": "Mức độ tác động/thiệt hại nếu xảy ra", "unit": "triệu VNĐ / ngày công / điểm" },
                        { "symbol": "RE", "meaning": "Giá trị tổn thất kỳ vọng dùng để xếp hạng ưu tiên rủi ro" }
                    ],
                    "conditions": "Tổng quỹ dự phòng rủi ro kỳ vọng cho $k$ rủi ro độc lập: $\\sum_{i=1}^k P_i \\cdot I_i$."
                }
            ],
            "examples": [
                {
                    "title": "Phân biệt Mitigation vs Transfer vs Avoid",
                    "context": "Nhóm chưa có kinh nghiệm với công nghệ thanh toán trực tuyến tự xây dựng (rủi ro bảo mật cao).",
                    "analysis": "• Bỏ hẳn tính năng thanh toán online → **Avoid** (loại bỏ nguyên nhân).\n• Tích hợp cổng thanh toán uy tín bên thứ 3 (VNPay/Stripe) → **Transfer** (chuyển rủi ro sang đối tác/mua sẵn).\n• Thuê chuyên gia audit bảo mật & đào tạo nhóm → **Mitigate** (giảm xác suất/tác động).\n• Giữ nguyên kế hoạch và lập quỹ xử lý sự cố → **Accept**.",
                    "takeaway": "Nhận diện động từ: *loại bỏ/đổi phạm vi* = Avoid; *mua/thuê ngoài/bảo hiểm* = Transfer; *giảm P hoặc I* = Mitigate; *dự phòng/không đổi* = Accept."
                }
            ],
            "workedCalculations": [
                {
                    "title": "Xếp hạng rủi ro & tính quỹ dự phòng theo Risk Exposure",
                    "problem": "Dự án nhận diện 3 rủi ro: R1 (mất lập trình viên chính): $P=0.30, I=200$ triệu; R2 (thay đổi API đối tác): $P=0.15, I=500$ triệu; R3 (chậm máy chủ test): $P=0.50, I=40$ triệu. Xếp thứ tự ưu tiên và tính tổng $RE$.",
                    "steps": [
                        "$RE_1 = 0.30 \\times 200 = 60$ triệu.",
                        "$RE_2 = 0.15 \\times 500 = 75$ triệu.",
                        "$RE_3 = 0.50 \\times 40 = 20$ triệu.",
                        "Tổng mức phơi nhiễm kỳ vọng: $RE_{\\text{total}} = 60 + 75 + 20 = 155$ triệu."
                    ],
                    "result": "Thứ tự ưu tiên giảm dần: **$R_2 (75) > R_1 (60) > R_3 (20)$**; tổng dự phòng kỳ vọng **$155$ triệu**.",
                    "note": "R3 có xác suất cao nhất ($0.50$) nhưng ưu tiên THẤP nhất vì tác động nhỏ — luôn nhân $P \\times I$!"
                }
            ],
            "comparisonTables": [
                {
                    "title": "4 Chiến lược ứng phó rủi ro (Slide C4.4 tr. 17–18)",
                    "headers": ["Chiến lược", "Cơ chế", "Ví dụ điển hình trong dự án CNPM"],
                    "rows": [
                        ["Tránh (Avoid)", "Loại bỏ hoàn toàn nguyên nhân / giảm $P \\to 0$", "Thay đổi yêu cầu, chọn ngôn ngữ/nền tảng đã quen thuộc"],
                        ["Chuyển (Transfer)", "Chuyển gánh nặng/hậu quả cho bên thứ ba", "Mua thành phần/dịch vụ có sẵn, thuê ngoài, mua bảo hiểm"],
                        ["Giảm thiểu (Mitigate)", "Hành động chủ động giảm xác suất $P$ hoặc tác động $I$", "Đào tạo nhóm, lập prototype, pair programming, backup định kỳ"],
                        ["Chấp nhận (Accept)", "Không thay đổi kế hoạch; chủ động lập dự phòng nếu cần", "Rủi ro tác động thấp hoặc chi phí phòng ngừa > thiệt hại"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Xếp hạng rủi ro chỉ dựa theo xác suất $P$ (quên nhân mức tác động $I$).",
                "Nhầm **Avoid** (xóa bỏ nguồn rủi ro) với **Mitigate** (chỉ làm giảm xác suất/thiệt hại, rủi ro vẫn tồn tại).",
                "Nghĩ quản lý rủi ro chỉ làm một lần ở pha lập kế hoạch (sai — phải **theo dõi & cập nhật liên tục** suốt dự án)."
            ],
            "mcqTraps": [
                "Một sự kiện có xác suất xảy ra $P = 1.0$ (100% chắc chắn) hoặc đã xảy ra **không còn là rủi ro** mà là **vấn đề (*Issue*)** hoặc ràng buộc.",
                "Câu hỏi chọn ví dụ **Chuyển rủi ro (Transfer)**: tìm từ khóa *mua công cụ có sẵn / thuê ngoài / bảo hiểm / hợp đồng cố định giá* (slide C4.4 tr. 18)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-018", 6, "C4.4: Khái niệm & ví dụ rủi ro"),
                sref("it3180-mat-018", 10, "C4.4: Quy trình quản lý rủi ro 5 bước"),
                sref("it3180-mat-018", 14, "C4.4: Phân tích rủi ro (P, I, bảng định tính)"),
                sref("it3180-mat-018", 17, "C4.4: 4 chiến lược ứng phó rủi ro")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-04", "topicId": "it3180-tp-risk-management" },
            "estimatedMinutes": 20,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 08 (C5 - SCM & Version Control / Git) ====================
        {
            "id": "it3180-les-08-scm-version-control",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-05",
            "topicId": "it3180-tp-version-control",
            "order": 8,
            "title": "Quản lý cấu hình phần mềm (SCM), Phiên bản & Git",
            "summary": "Tổng hợp toàn bộ Chương 5 (C5.1–C5.4): Hạng mục cấu hình (SCI), Đường cơ sở (Baseline), Kho SCM, Hội đồng kiểm soát thay đổi (CCB), 4 hoạt động SCM, phân loại VCS (Local/CVCS/DVCS), Revision vs Variant, Semantic Versioning (MAJOR.MINOR.PATCH), `.gitignore`, CI/CD và các lệnh Git cốt lõi.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt chính xác SCI (Configuration Item), Baseline, Version (Revision vs Variant), Release và Repository.",
                "Mô tả 4 nhiệm vụ cốt lõi của quy trình SCM và vai trò của CCB (Change Control Board).",
                "So sánh hệ thống kiểm soát phiên bản cục bộ (Local), tập trung (CVCS — SVN) và phân tán (DVCS — Git).",
                "Áp dụng quy tắc đánh số phiên bản (SemVer `MAJOR.MINOR.PATCH`) và giải thích đúng tác dụng của các lệnh Git thường thi (`init`, `clone`, `status`, `add`, `commit`, `log -p`, `branch`, `checkout/switch`, `merge`, `fetch`, `pull`, `push`, `.gitignore`)."
            ],
            "foundations": [
                "Thay đổi trong phần mềm là **tất yếu** (do yêu cầu mới, lỗi phát hiện, thay đổi phần cứng/môi trường). **SCM** là hoạt động bảo trợ nhằm nhận diện, tổ chức và kiểm soát có kỷ luật mọi thay đổi đó (C5.1 tr. 5–14).",
                "Hạng mục cấu hình (**SCI**) **không chỉ là mã nguồn**, mà bao gồm cả tài liệu SRS/SDD, kịch bản test, dữ liệu test, script build, thư viện và công cụ hỗ trợ (C5.1 tr. 16)."
            ],
            "definitions": [
                {
                    "term": "Hạng mục cấu hình (SCI / CI)",
                    "definition": "Một thực thể phần cứng, phần mềm hoặc tài liệu được chỉ định để quản lý cấu hình và coi như một đơn vị duy nhất (có mã định danh & lịch sử phiên bản riêng — C5.1 tr. 16)."
                },
                {
                    "term": "Đường cơ sở (Baseline)",
                    "definition": "Một đặc tả hoặc sản phẩm (tập các SCI ở phiên bản xác định) đã được **rà soát và phê duyệt chính thức**, làm mốc tham chiếu ổn định cho phát triển tiếp theo và **chỉ được thay đổi thông qua quy trình kiểm soát thay đổi chính thức** (C5.1 tr. 20)."
                },
                {
                    "term": "CCB (Change Control Board)",
                    "definition": "Hội đồng kiểm soát thay đổi — đánh giá tác động kỹ thuật/chi phí/lịch trình của yêu cầu thay đổi (*Change Request*) để quyết định phê duyệt, từ chối hoặc trì hoãn."
                },
                {
                    "term": "Revision vs Variant",
                    "definition": "**Revision** (bản sửa đổi): phiên bản mới tạo ra **tuần tự theo thời gian** để thay thế bản cũ (vd. `1.2 → 1.3`). **Variant** (biến thể): các phiên bản **tồn tại song song** phục vụ môi trường/cấu hình khác nhau (vd. bản Windows vs macOS, bản Free vs Pro)."
                },
                {
                    "term": "Branching & Merging",
                    "definition": "**Branching** (phân nhánh): tách luồng phát triển độc lập từ một phiên bản (vd. từ `1.2` tách `1.3` và `2.0` — `it3180-fig-m64-p99-01`). **Merging** (hợp nhất): gộp thay đổi từ nhánh này sang nhánh khác (có thể phát sinh *merge conflict* nếu cùng sửa một dòng)."
                },
                {
                    "term": "HEAD (trong Git)",
                    "definition": "Con trỏ cho biết vị trí commit/nhánh hiện tại đang làm việc trong working tree (C5.4 tr. 19)."
                }
            ],
            "keyPoints": [
                "4 nhiệm vụ/hoạt động cốt lõi của SCM (C5.2): (1) **Nhận diện cấu hình** (*Identification*), (2) **Kiểm soát thay đổi & phiên bản** (*Change & Version Control*), (3) **Báo cáo trạng thái cấu hình** (*Status Accounting*), (4) **Kiểm toán cấu hình** (*Configuration Audit* — kiểm tra thay đổi có đúng phê duyệt & đầy đủ không).",
                "3 vùng/trạng thái của Git (C5.4): **Working Directory** (modified) $\\xrightarrow{\\texttt{git add}}$ **Staging Area / Index** (staged) $\\xrightarrow{\\texttt{git commit}}$ **Local Repository** (committed) $\\xrightarrow{\\texttt{git push}}$ **Remote Repository**.",
                "File **`.gitignore`** khai báo các file/thư mục **không nên được Git theo dõi** (vd. file build, `node_modules/`, `.env` chứa bí mật — xuất hiện trực tiếp trong đề mẫu `20252` tr. 2!).",
                "**Semantic Versioning (`MAJOR.MINOR.PATCH`)** (C5.3 tr. 22 & đề mẫu `20252` tr. 2): tăng **MAJOR** khi thay đổi lớn về chức năng/API **làm mất tương thích ngược** (*breaking changes*); tăng **MINOR** khi thêm tính năng mới **vẫn tương thích ngược**; tăng **PATCH** khi **sửa lỗi nhỏ** tương thích ngược.",
                "**CI/CD** (*Continuous Integration / Continuous Delivery-Deployment*): tự động hóa việc tích hợp mã, build, kiểm thử và triển khai phần mềm nhằm phát hiện lỗi tích hợp sớm (đề mẫu `20252` tr. 2!).",
                "`git log -p` hiển thị chi tiết từng lần commit **kèm theo các thay đổi cụ thể (diff/patch)** (đề mẫu `20252` tr. 1!)."
            ],
            "formulas": [
                {
                    "name": "Quy chuẩn đánh số phiên bản (SemVer / Slide C5.3 tr. 22)",
                    "latex": "\\text{Version} = \\text{MAJOR}.\\text{MINOR}.\\text{PATCH}",
                    "variables": [
                        { "symbol": "\\text{MAJOR}", "meaning": "Thay đổi lớn, **không tương thích ngược** (reset MINOR & PATCH về 0)" },
                        { "symbol": "\\text{MINOR}", "meaning": "Thêm tính năng mới, **tương thích ngược** (reset PATCH về 0)" },
                        { "symbol": "\\text{PATCH}", "meaning": "Sửa lỗi (*bug fix*), **tương thích ngược**" }
                    ],
                    "conditions": "Slide C5.3 tr. 22 cũng nêu biến thể mở rộng: `major.minor.[build[.revision]]`."
                }
            ],
            "examples": [
                {
                    "title": "Xác định số phiên bản SemVer sau 3 đợt cập nhật",
                    "context": "Thư viện đang ở bản `2.4.1`. Đợt 1: vá lỗi rò rỉ bộ nhớ. Đợt 2: thêm hàm xuất CSV mới (giữ nguyên API cũ). Đợt 3: đổi chữ ký tham số bắt buộc của API đăng nhập.",
                    "analysis": "Đợt 1 → `2.4.2` (sửa lỗi → tăng PATCH). Đợt 2 → `2.5.0` (tính năng mới tương thích ngược → tăng MINOR, reset PATCH=0). Đợt 3 → `3.0.0` (phá vỡ tương thích ngược → tăng MAJOR, reset MINOR=0, PATCH=0).",
                    "takeaway": "Luôn nhớ reset các số bên phải về `0` khi tăng `MAJOR` hoặc `MINOR`."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh 3 kiến trúc Hệ thống kiểm soát phiên bản (VCS — Slide C5.3)",
                    "headers": ["Tiêu chí", "Local VCS (RCS)", "Centralized VCS (CVCS: SVN, CVS)", "Distributed VCS (DVCS: Git, Mercurial)"],
                    "rows": [
                        ["Nơi lưu lịch sử", "Chỉ trên máy cá nhân", "Một máy chủ trung tâm duy nhất", "Mỗi máy lập trình viên có **bản sao đầy đủ** kho + lịch sử"],
                        ["Làm việc offline", "Có (nhưng không cộng tác)", "Hạn chế (cần mạng để commit/xem lịch sử)", "Hoàn toàn (commit, branch, log offline)"],
                        ["Điểm lỗi đơn (SPOF)", "Mất máy = mất hết", "Hỏng server trung tâm = ngừng cộng tác / rủi ro mất lịch sử", "An toàn cao: có thể khôi phục từ bất kỳ bản clone nào"],
                        ["Tốc độ branch/merge", "Kém", "Chậm hơn, thao tác qua server", "Rất nhanh (cục bộ)"]
                    ]
                },
                {
                    "title": "Bảng lệnh Git cốt lõi hay gặp trong đề thi IT3180",
                    "headers": ["Lệnh Git", "Chức năng chính", "Lưu ý hay bẫy"],
                    "rows": [
                        ["`git init` / `git clone <url>`", "Khởi tạo repo mới / sao chép repo từ xa (kèm toàn bộ lịch sử)", "`clone` tạo cả working tree lẫn remote `origin`"],
                        ["`git add <file>`", "Đưa file vào **Staging Area** (đánh dấu `tracked`/staged)", "Chưa tạo commit mới"],
                        ["`git commit -m \"...\"`", "Lưu snapshot từ Staging Area vào **Local Repo**", "Chưa đẩy lên remote server"],
                        ["`git status`", "Xem trạng thái file (untracked, modified, staged)", "Không thay đổi dữ liệu"],
                        ["`git log` / `git log -p`", "Xem lịch sử commit / kèm **diff chi tiết từng commit**", "Đề mẫu `20252` hỏi trực tiếp `git log -p`"],
                        ["`git fetch` vs `git pull`", "`fetch`: chỉ tải về remote-tracking branch; `pull` = `fetch` + `merge`", "`fetch` **không** tự sửa code nhánh đang làm việc"],
                        ["`git branch` / `git merge`", "Tạo/liệt kê nhánh / hợp nhất nhánh khác vào nhánh hiện tại", "Conflict xảy ra khi 2 nhánh sửa cùng vùng dòng"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m64-p97-01",
                    "Minh họa kiến trúc hệ thống quản lý phiên bản trong quiz C5",
                    "Sơ đồ phân biệt kiến trúc hệ thống quản lý phiên bản (`it3180-mat-064`, tr. 97).",
                    kind="ILLUSTRATION"
                ),
                figref(
                    "it3180-fig-m64-p99-01",
                    "Cây phiên bản phân nhánh từ 1.2 thành 1.3 và 2.0",
                    "Minh họa thao tác phân nhánh (*branching*) và tiến hóa phiên bản (`it3180-mat-064`, tr. 99).",
                    kind="ILLUSTRATION"
                )
            ],
            "commonMistakes": [
                "Nhầm **`git fetch`** (chỉ tải dữ liệu mới từ remote, KHÔNG gộp) với **`git pull`** (`fetch` + `merge` ngay vào nhánh hiện tại).",
                "Nghĩ `.gitignore` sẽ tự xóa các file **đã từng được commit** trước đó (sai — chỉ bỏ qua *untracked files*; file đã track cần `git rm --cached`).",
                "Cho rằng `Baseline` là bất biến tuyệt đối không bao giờ được sửa (sai — được phép sửa **nhưng phải qua quy trình kiểm soát thay đổi / CCB phê duyệt**)."
            ],
            "mcqTraps": [
                "Câu hỏi về `git commit`: chỉ lưu vào **local repository**, cần `git push` để đưa lên remote!",
                "Trong `SemVer`, đổi từ `1.4.3` khi thêm tính năng tương thích ngược phải thành **`1.5.0`** (bẫy hay ghi `1.5.3`!).",
                "Phân biệt **Locking (Pessimistic)** trong CVCS cũ (chặn người khác sửa) với **Branch/Merge (Optimistic)** trong Git (sửa song song rồi gộp)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-019", 16, "C5.1: Hạng mục cấu hình (SCI)"),
                sref("it3180-mat-019", 20, "C5.1: Đường cơ sở (Baseline)"),
                sref("it3180-mat-019", 23, "C5.1: Kho lưu trữ SCM Repository"),
                sref("it3180-mat-020", 9, "C5.2: Các nhiệm vụ quy trình SCM"),
                sref("it3180-mat-021", 12, "C5.3: Hệ thống kiểm soát phiên bản"),
                sref("it3180-mat-021", 22, "C5.3: Quy tắc đánh số phiên bản"),
                sref("it3180-mat-022", 16, "C5.4: Các lệnh thao tác Git")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-05" },
            "estimatedMinutes": 40,
            "contentVersion": "1.0.0"
        },
    ]


def build_lessons_part2() -> list[dict[str, Any]]:
    """Lessons 09–16 covering Chapters C6–C9."""
    return [
        # ==================== LESSON 09 (C6 - RE Intro & Process) ====================
        {
            "id": "it3180-les-09-requirements-engineering",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-06",
            "topicId": "it3180-tp-requirements-basics",
            "order": 9,
            "title": "Kỹ nghệ yêu cầu: Phân loại, Quy trình & Đặc tả SRS",
            "summary": "Nắm chắc định nghĩa và thách thức của Kỹ nghệ yêu cầu (RE), phân biệt chính xác yêu cầu người dùng vs hệ thống, yêu cầu chức năng (FR) vs phi chức năng (NFR — sản phẩm/tổ chức/bên ngoài), 5 bước quy trình RE, kỹ thuật thu thập và tiêu chuẩn chất lượng tài liệu SRS (slide C6.1, C6.2 & Pr05).",
            "examPriority": "CORE",
            "objectives": [
                "Giải thích được 3 thách thức cố hữu của yêu cầu phần mềm: khó phát hiện, dễ thay đổi, và thường mâu thuẫn giữa các bên liên quan.",
                "Phân biệt chính xác Yêu cầu chức năng (Functional) và Yêu cầu phi chức năng (Non-Functional: sản phẩm, tổ chức, bên ngoài).",
                "Phân biệt Yêu cầu người dùng (User Requirements) với Yêu cầu hệ thống (System Requirements).",
                "Trình bày đúng quy trình RE, các kỹ thuật thu thập (phỏng vấn, bảng hỏi, quan sát/ethnography, kịch bản, prototyping) và tiêu chí thẩm định SRS (đầy đủ, nhất quán, kiểm chứng được, truy vết được)."
            ],
            "foundations": [
                "Kỹ nghệ yêu cầu (*Requirements Engineering — RE*) là quá trình khám phá, phân tích, đặc tả, thẩm định và quản lý các dịch vụ hệ thống phải cung cấp cùng ràng buộc vận hành (C6.1 tr. 5–8).",
                "Theo thực tế dự án (C6.1 tr. 10–16), yêu cầu **KHÔNG bao giờ luôn thống nhất hay được biết chính xác hoàn toàn ngay từ đầu** — đây là nguồn gốc lớn nhất gây lỗi và đội chi phí dự án."
            ],
            "definitions": [
                {
                    "term": "Yêu cầu chức năng (Functional Requirement — FR)",
                    "definition": "Mô tả **hệ thống phải làm gì**: dịch vụ, chức năng cụ thể, cách phản ứng với đầu vào và hành vi trong tình huống đặc biệt (vd. 'Cho phép khách hàng tìm kiếm sản phẩm theo tên và lọc theo khoảng giá')."
                },
                {
                    "term": "Yêu cầu phi chức năng (Non-Functional Requirement — NFR)",
                    "definition": "Mô tả **ràng buộc và mức chất lượng** của hệ thống/dịch vụ: hiệu năng, thời gian phản hồi, độ tin cậy, khả năng bảo trì, tính khả chuyển, bảo mật, tiêu chuẩn pháp lý, giao diện (vd. 'Thời gian phản hồi tìm kiếm $\\le 2$ giây với 1000 người dùng đồng thời').",
                    "note": "Thường quan trọng **hơn** từng FR đơn lẻ vì vi phạm NFR (vd. chậm, sập, mất an toàn) có thể làm cả hệ thống không dùng được!"
                },
                {
                    "term": "3 nhóm NFR (Sommerville)",
                    "definition": "(1) **Sản phẩm (*Product*)**: hiệu năng, độ tin cậy, bảo mật, tính dùng được, tính khả chuyển; (2) **Tổ chức (*Organizational*)**: quy trình, ngôn ngữ lập trình, chuẩn bàn giao; (3) **Bên ngoài (*External*)**: luật pháp, đạo đức, tương tác hệ thống ngoài."
                },
                {
                    "term": "Yêu cầu người dùng vs Yêu cầu hệ thống",
                    "definition": "**User Req**: viết bằng ngôn ngữ tự nhiên + biểu đồ đơn giản cho khách hàng/quản lý. **System Req**: mô tả chi tiết, chặt chẽ (trong SRS) làm hợp đồng kỹ thuật cho đội thiết kế & lập trình."
                },
                {
                    "term": "Thẩm định yêu cầu (Requirements Validation)",
                    "definition": "Kiểm tra xem bộ yêu cầu có phản ánh đúng hệ thống mà khách hàng **thực sự muốn** hay không (kiểm tra tính hợp lệ, nhất quán, đầy đủ, thực tế và **kiểm chứng được — verifiability**)."
                },
                {
                    "term": "Khả năng truy vết (Traceability)",
                    "definition": "Khả năng lần theo nguồn gốc của mỗi yêu cầu (ai đề xuất) và liên kết xuôi–ngược từ yêu cầu $\\leftrightarrow$ thiết kế $\\leftrightarrow$ mã nguồn $\\leftrightarrow$ ca kiểm thử (qua *Traceability Matrix*)."
                }
            ],
            "keyPoints": [
                "Quy trình RE gồm 5 hoạt động lặp lại (C6.2): (1) Nghiên cứu khả thi (*Feasibility*), (2) Khảo sát/thu thập (*Elicitation*), (3) Phân tích & thương lượng (*Analysis & Negotiation*), (4) Đặc tả (*Specification* → SRS), (5) Thẩm định (*Validation*) — song song với **Quản lý yêu cầu** (*Requirements Management*).",
                "NFR phải viết **đo lường được / kiểm chứng được** (*quantifiable*): tránh nói mơ hồ *'Hệ thống phải dễ dùng và nhanh'*; hãy viết *'Người dùng mới hoàn thành đặt hàng trong $\\le 3$ phút với tỷ lệ lỗi $< 5\\%$'*.",
                "Dân tộc học / Quan sát thực địa (*Ethnography*) cực hiệu quả để phát hiện **yêu cầu ngầm ẩn (*tacit/social requirements*)** mà người dùng quên hoặc khó diễn đạt khi phỏng vấn.",
                "Một tài liệu **SRS chuẩn (IEEE 830)** cần đạt: Đúng đắn (*Correct*), Không mơ hồ (*Unambiguous*), Đầy đủ (*Complete*), Nhất quán (*Consistent*), Xếp hạng ưu tiên, Kiểm chứng được (*Verifiable*), Dễ sửa đổi (*Modifiable*), Truy vết được (*Traceable*)."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Phân loại nhanh FR vs NFR trong đề cuối kỳ 20221 (`it3180-mat-067`)",
                    "context": "Cho 4 phương án: (a) Khả năng bảo trì được; (b) Tính khả chuyển của hệ thống; (c) Tính đúng đắn của hệ thống; (d) Không lựa chọn nào đúng. Đâu là yêu cầu **chức năng**?",
                    "analysis": "Cả bảo trì (*maintainability*), khả chuyển (*portability*) và đúng đắn (*correctness*) đều là **thuộc tính chất lượng (yêu cầu phi chức năng — NFR)**! Không có phương án nào mô tả dịch vụ/chức năng cụ thể.",
                    "takeaway": "Đáp án đúng là **Không lựa chọn nào đúng** — bẫy kinh điển của `IT3180`!"
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh Yêu cầu chức năng (FR) và Phi chức năng (NFR)",
                    "headers": ["Tiêu chí", "Yêu cầu chức năng (FR)", "Yêu cầu phi chức năng (NFR)"],
                    "rows": [
                        ["Câu hỏi cốt lõi", "Hệ thống **làm gì**? (What)", "Hệ thống làm **tốt đến mức nào / chịu ràng buộc gì**? (How well)"],
                        ["Phạm vi tác động", "Thường ánh xạ tới từng tính năng / mô-đun cụ thể", "Thường tác động **toàn cục** lên kiến trúc hệ thống"],
                        ["Ví dụ", "Đăng nhập bằng email/OTP, xuất hóa đơn PDF, tính tiền giỏ hàng", "Uptime $\\ge 99.9\\%$, mã hóa AES-256, tuân thủ GDPR, chạy trên iOS/Android"],
                        ["Hậu quả nếu thiếu", "Thiếu một tính năng; các tính năng khác vẫn dùng được", "Có thể khiến **toàn bộ hệ thống** không thể đưa vào sử dụng"]
                    ]
                },
                {
                    "title": "So sánh các kỹ thuật thu thập yêu cầu (Elicitation)",
                    "headers": ["Kỹ thuật", "Điểm mạnh", "Hạn chế chính"],
                    "rows": [
                        ["Phỏng vấn (mở / đóng)", "Khám phá sâu quan điểm stakeholder & ngoại lệ", "Tốn thời gian; dễ bỏ sót quy trình ngầm ẩn"],
                        ["Quan sát / Ethnography", "Phát hiện công việc thực tế & yếu tố xã hội/tổ chức", "Không phát hiện được tính năng hoàn toàn mới chưa tồn tại"],
                        ["Kịch bản / Use Case / Story", "Trực quan, dễ giao tiếp với người dùng không chuyên", "Dễ thiếu NFR và ràng buộc toàn hệ thống"],
                        ["Prototyping", "Giảm hiểu nhầm về UI và yêu cầu mơ hồ rất nhanh", "Dễ gây kỳ vọng sai rằng sản phẩm sắp xong"],
                        ["Bảng hỏi / Khảo sát", "Thu ý kiến nhanh từ số lượng lớn người dùng phân tán", "Ít chiều sâu, phụ thuộc chất lượng câu hỏi"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Xếp *'mã hóa đơn hàng bằng TLS/HTTPS'* hoặc *'tính bảo mật/hiệu năng/bảo trì'* vào yêu cầu chức năng (sai — là NFR!).",
                "Viết NFR bằng tính từ cảm tính (*nhanh, đẹp, thân thiện, bảo mật cao*) không có chỉ số kiểm chứng.",
                "Nhầm **Requirements Verification** (đúng chuẩn tài liệu SRS?) với **Requirements Validation** (đúng ý khách hàng thực sự cần?)."
            ],
            "mcqTraps": [
                "Câu hỏi `quiz 100 câu` (`071` p.2): *'Phát biểu nào KHÔNG đúng về kỹ nghệ yêu cầu?'* → Cẩn thận 2 phát biểu sai thường gặp: *'Yêu cầu luôn thống nhất'* và *'Yêu cầu luôn được biết chính xác từ đầu'*!",
                "Phân biệt câu hỏi **bước đầu tiên** của phân tích/RE (khảo sát/nghiên cứu khả thi & thu thập yêu cầu) với bước cuối (thẩm định & quản lý thay đổi).",
                "Trong câu nhiều lựa chọn về NFR: chú ý kiểm tra **yêu cầu tuân thủ pháp luật** (NFR bên ngoài) và **chuẩn ngôn ngữ lập trình công ty** (NFR tổ chức) — cả hai ĐỀU là NFR!"
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-023", 5, "C6.1: Khái niệm kỹ nghệ yêu cầu"),
                sref("it3180-mat-023", 10, "C6.1: Thách thức trong xác định YCPM"),
                sref("it3180-mat-023", 18, "C6.1: Phân loại yêu cầu (FR vs NFR)"),
                sref("it3180-mat-024", 9, "C6.2: Quy trình phân tích & thu thập YCPM"),
                sref("it3180-mat-024", 20, "C6.2: Tài liệu đặc tả SRS"),
                sref("it3180-mat-052", 5, "Pr05: Thực hành kỹ nghệ yêu cầu P1")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-06", "topicId": "it3180-tp-requirements-basics" },
            "estimatedMinutes": 30,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 10 (C6 - UML2 Use Case Modeling) ====================
        {
            "id": "it3180-les-10-use-case-modeling",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-06",
            "topicId": "it3180-tp-use-case-modeling",
            "order": 10,
            "title": "Mô hình hóa & Biểu đồ Use Case chuẩn UML2 (Trọng tâm thi!)",
            "summary": "Chuyên đề có mật độ câu hỏi CAO NHẤT trong mọi đề thi cuối kỳ IT3180 (`20252`, `20221`, `20231`, `quiz cô Mai Anh`, `LMS C6`): quy tắc UML2 chính xác về Actor, Use Case, System Boundary, chiều mũi tên & ngữ nghĩa `<<include>>`, `<<extend>>`, Generalization (kế thừa Actor và kế thừa Use Case), và cách suy luận 'Actor nào giao tiếp với Use Case nào?' (C6.3, C6.5, C6.7–6.8, Pr06).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt đúng 4 thành phần: Actor (chính/phụ, người/hệ thống ngoài/thiết bị), Use Case (động từ + danh từ), System Boundary (hình chữ nhật) và các đường quan hệ.",
                "Xác định **không bao giờ nhầm** chiều mũi tên và ngữ nghĩa bắt buộc/tùy chọn của `<<include>>` vs `<<extend>>` theo chuẩn **UML2**.",
                "Suy luận chính xác tập Use Case mà một Actor có thể giao tiếp khi có **Actor Generalization** ($C \\triangleright B$) và **Use Case Generalization** ($Y \\triangleright X$).",
                "Đọc đúng bài toán tổ hợp Actor với toán tử logic (`{xor}`, `and`, multiplicity) hay ra trong quiz `BL-IT3180` và đề mẫu `20252`."
            ],
            "foundations": [
                "Use Case diagram mô hình hóa **góc nhìn chức năng bên ngoài** (*black-box functional view*): ai tương tác với hệ thống và hệ thống cung cấp dịch vụ gì — **KHÔNG** mô tả thứ tự thời gian hay thuật toán bên trong!",
                "Theo chuẩn **UML2** (giáo trình/đề thi HUST IT3180 & `C6.5`), mọi câu phát biểu đúng/sai về sơ đồ Use Case đều kiểm tra **4 quy tắc suy diễn cực chặt** về `<<include>>`, `<<extend>>`, kế thừa Actor và kế thừa Use Case."
            ],
            "definitions": [
                {
                    "term": "Actor (Tác nhân)",
                    "definition": "Một **vai trò** (con người, tổ chức, hệ thống bên ngoài hoặc cảm biến/đồng hồ) nằm **NGOÀI** biên hệ thống và tương tác trực tiếp với hệ thống qua các Use Case. Một người thực có thể đóng nhiều vai trò (nhiều Actor)."
                },
                {
                    "term": "Use Case (Ca sử dụng)",
                    "definition": "Một đơn vị chức năng hoàn chỉnh do hệ thống cung cấp mang lại giá trị quan sát được cho Actor (vẽ hình **ellipse** bên **TRONG** *system boundary*, đặt tên dạng **động từ + bổ ngữ**, vd. *Đặt hàng*, *Thanh toán* — C6.5 tr. 15)."
                },
                {
                    "term": "Quan hệ `<<include>>` (Bao gồm)",
                    "definition": "Đường **nét đứt, mũi tên mở** đi từ **Base UC $\\dashrightarrow$ Included UC** (`A --<<include>>--> B`). Nghĩa là: **mỗi khi** thực hiện `A`, hành vi của `B` **BẮT BUỘC** được gọi/chèn vào (C6.5 tr. 24: `Place order --<<include>>--> Pay order`). `A` phụ thuộc vào `B`; `B` không cần biết `A`."
                },
                {
                    "term": "Quan hệ `<<extend>>` (Mở rộng)",
                    "definition": "Đường **nét đứt, mũi tên mở** đi từ **Extending UC $\\dashrightarrow$ Base UC** (`Z --<<extend>>--> X`, ngược chiều `<<include>>`!). Nghĩa là: khi thực hiện `X`, hành vi của `Z` **CÓ THỂ được chèn thêm (tùy chọn, theo điều kiện)** tại *extension point* của `X`, hoặc **KHÔNG** được gọi. `X` vẫn hoàn chỉnh khi đứng một mình!"
                },
                {
                    "term": "Generalization (Kế thừa — tam giác rỗng nét liền)",
                    "definition": "Mũi tên **nét liền, đầu tam giác rỗng** hướng từ **con $\\longrightarrow$ cha** (`Child —▷ Parent`). **Actor con** kế thừa **TẤT CẢ** quan hệ giao tiếp của Actor cha (nhưng cha KHÔNG kế thừa của con!). **Use Case con** (`Y —▷ X`) kế thừa hành vi & quan hệ giao tiếp với Actor của Use Case cha `X` (có thể ghi đè/chuyên biệt hóa)."
                }
            ],
            "keyPoints": [
                "**QUY TẮC VÀNG 1 — Kế thừa Actor (`C —▷ B`):** Nếu `B` nối với Use Case `Y`, thì **`C` cũng giao tiếp được với `Y`** (độc lập với `B`!). Chiều ngược lại **SAI**: nếu `C` nối với `Z`, `B` **KHÔNG** giao tiếp được với `Z`.",
                "**QUY TẮC VÀNG 2 — Kế thừa Use Case (`Y —▷ X`):** Nếu Actor `A` nối với `X` (cha), thì **`A` cũng có thể giao tiếp với `Y` (con)** (vì mọi `Y` là một dạng chuyên biệt của `X` — kiểm chứng ngay câu 2 đề mẫu `20252`!). Chiều ngược lại **SAI**: nếu `A` chỉ nối với `Y`, `A` **KHÔNG** tự động giao tiếp với `X`.",
                "**QUY TẮC VÀNG 3 — Actor và `<<include>>` (`A --<<include>>--> B`):** Khi `Actor` kích hoạt `A`, `B` được thực thi **bên trong** `A`. Việc có một `Actor2` nối với `B` nghĩa là `B` tương tác với `Actor2` khi `B` chạy; **KHÔNG** có nghĩa là `Actor` phải gọi riêng `B` nếu không có association trực tiếp (và nếu `B` là abstract/không có association, người dùng không tự kích hoạt `B` độc lập!).",
                "**QUY TẮC VÀNG 4 — Actor và `<<extend>>` (`Z --<<extend>>--> X`):** Khi thực hiện `X`, `Z` **có thể được gọi hoặc không được gọi**. Nếu `C` chỉ nối với `Z`, thì trong quá trình thực hiện `X`, `C` **có thể tham gia (nếu `Z` kích hoạt) hoặc không** — và `C` **KHÔNG** tự động kích hoạt `X` độc lập!",
                "**Mẹo nhớ chiều mũi tên không bao giờ sai:** Mũi tên nét đứt **LUÔN chỉ về phía mà bên đuôi biết đến / phụ thuộc vào** (*dependency*): trong `include`, **Base** cần biết **Included** (`Base --> Included`); trong `extend`, **Extending** biết chỗ chèn vào **Base** (`Extending --> Base`, Base *không hề biết* có Extending!).",
                "**Ký hiệu trừu tượng (*Abstract*):** Tên Actor hoặc Use Case viết *in nghiêng* (hoặc `{abstract}`) → không thể thể hiện/khởi chạy trực tiếp, phải thông qua con cụ thể."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Giải chuẩn câu UML2 dạng `Đề mẫu 20252` (`Câu 2`, `it3180-fig-m80-p01-01`)",
                    "context": "Cho `Z --<<extend>>--> X`, `C` giao tiếp với `Z`, `B` giao tiếp với `Y`, `C —▷ B` (C kế thừa B), `Y —▷ X` (Y kế thừa X), `A` giao tiếp với `X`.",
                    "analysis": "• Kiểm tra `B — Y` và `C —▷ B`: `C` kế thừa từ `B` nên `C` giao tiếp được với `Y` (**ĐÚNG** — `B` hoặc `C` giao tiếp với `Y` độc lập).\n• Kiểm tra `A — X` và `Y —▷ X`: `Y` là con của `X` nên `A` giao tiếp được với `Y` (**ĐÚNG**).\n• Kiểm tra `Z --<<extend>>--> X`: khi chạy `X`, `Z` có thể gọi hoặc không; `C` chỉ nối `Z` nên **KHÔNG** kết luận 'C giao tiếp trực tiếp với X' khi X không mở rộng sang Z.",
                    "takeaway": "Với mọi câu hỏi tổ hợp `1, 2, 3...`, tách từng mệnh đề và đối chiếu đúng 4 Quy tắc vàng UML2!"
                }
            ],
            "workedCalculations": [
                {
                    "title": "Thuật toán 4 bước tìm tập Use Case mà Actor `T` có thể kích hoạt",
                    "problem": "Giả sử `T` kế thừa từ `S` (`T —▷ S`); `S` có association tới `J` và `K`; `M` kế thừa từ `K` (`M —▷ K`); `N --<<extend>>--> J`; `P` chỉ nối với `U` (`U —▷ T`). Tìm các Use Case `T` trực tiếp/gián tiếp giao tiếp được.",
                    "steps": [
                        "**Bước 1 (Tổ tiên Actor):** Tìm `T` và mọi cha/ông của `T`: $\\{T, S\\}$. (KHÔNG lấy con `U`!).",
                        "**Bước 2 (Association trực tiếp):** Lấy mọi UC nối trực tiếp với $\\{T, S\\}$: $\\{J, K\\}$.",
                        "**Bước 3 (Kế thừa UC — lấy CON/CHÁU):** `M —▷ K` nên thêm `M` (nếu có UC nào là *cha* của `K` thì KHÔNG lấy!). Tập lúc này: $\\{J, K, M\\}$.",
                        "**Bước 4 (Kiểm tra `include`/`extend`):** `J` có thể mở rộng bởi `N` (tùy chọn khi chạy `J`), không phải UC gốc riêng mà `T` gọi độc lập; `P` thuộc con `U` nên `T` **không** được gọi."
                    ],
                    "result": "Actor `T` có thể thực hiện **`J`, `K`, `M`** (và tùy chọn nhánh mở rộng `N` trong khi chạy `J`); **KHÔNG** thực hiện `P`.",
                    "note": "Quy tắc bất biến: **Actor đi LÊN (lấy cha), Use Case đi XUỐNG (lấy con)**!"
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh 3 quan hệ giữa Use Case – Use Case theo chuẩn UML2",
                    "headers": ["Quan hệ", "Ký hiệu mũi tên", "Chiều mũi tên", "Tính bắt buộc", "Ví dụ (Slide C6.5)"],
                    "rows": [
                        ["`<<include>>`", "Nét đứt, mũi tên mở", "**Base $\\dashrightarrow$ Included**", "**BẮT BUỘC** (luôn thực hiện mỗi khi Base chạy)", "`Place order` $\\dashrightarrow$ `Pay order`"],
                        ["`<<extend>>`", "Nét đứt, mũi tên mở", "**Extending $\\dashrightarrow$ Base**", "**TÙY CHỌN** (chỉ chạy khi thỏa điều kiện tại *extension point*)", "`Apply voucher` $\\dashrightarrow$ `Checkout`"],
                        ["Generalization", "Nét liền, đầu tam giác rỗng", "**Child (con) $\\longrightarrow$ Parent (cha)**", "Chuyên biệt hóa (*is-a*), kế thừa hành vi & association của cha", "`Pay by Card` $\\longrightarrow$ `Pay order`"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m68-p01-01",
                    "Sơ đồ quan hệ <<include>> chuẩn UML2",
                    "Ví dụ quan hệ `<<include>>` chuẩn UML2 (`it3180-mat-068`, tr. 1).",
                    kind="UML_DIAGRAM"
                ),
                figref(
                    "it3180-fig-m68-p02-01",
                    "Sơ đồ quan hệ <<extend>> chuẩn UML2",
                    "Ví dụ quan hệ `<<extend>>` chuẩn UML2 (`it3180-mat-068`, tr. 2).",
                    kind="UML_DIAGRAM"
                ),
                figref(
                    "it3180-fig-m80-p01-01",
                    "Sơ đồ Use Case tổng hợp trong đề mẫu 20252 câu 2",
                    "Bài toán kết hợp `<<extend>>`, kế thừa Actor và kế thừa Use Case (`it3180-mat-080`, tr. 1).",
                    kind="UML_DIAGRAM"
                ),
                figref(
                    "it3180-fig-m64-p141-01",
                    "Bài tập xác định Use Case của Actor T trong quiz LMS C6",
                    "Ví dụ bài tập suy luận tập Use Case mà Actor thực hiện được (`it3180-mat-064`, tr. 141).",
                    kind="UML_DIAGRAM"
                )
            ],
            "commonMistakes": [
                "Vẽ **ngược chiều** mũi tên `<<extend>>` (nhầm vẽ từ Base sang Extending giống `<<include>>`!).",
                "Đặt mũi tên **Generalization** hướng từ Cha sang Con (sai — tam giác rỗng luôn chỉ vào **CHA**!).",
                "Nghĩ Actor cha kế thừa quyền của Actor con (sai — **Actor con** mới kế thừa quyền của Actor cha!).",
                "Vẽ Association nối trực tiếp giữa hai Actor với nhau (sai — giữa Actor chỉ dùng **Generalization**!) hoặc đặt Actor **bên trong** hình chữ nhật System Boundary (sai — Actor luôn ở **ngoài**!)."
            ],
            "mcqTraps": [
                "**SIÊU BẪY UML2:** Đề cho `B --<<extend>>--> A` rồi viết *'B là ca sử dụng phụ kế thừa hành vi của A'* → **SAI!** `<<extend>>` **KHÔNG** phải kế thừa (`Generalization`), mà là chèn hành vi tùy chọn tại *extension point* (`it3180-mat-076` tr. 7).",
                "**Bẫy `{xor}` giữa hai Actor nối cùng một Use Case:** nghĩa là mỗi lần thực hiện UC chỉ do **hoặc** Actor A **hoặc** Actor B tham gia, **không đồng thời cả hai** (`it3180-mat-064` tr. 116, 140)!",
                "**Bẫy `secretary` / quyền hạn (quiz C6 & cô Mai Anh):** 'Thư ký được tạo cuộc hẹn nhưng không được xóa; giám đốc làm được cả hai' → **Giám đốc kế thừa từ Thư ký** (`Director —▷ Secretary`), KHÔNG phải ngược lại!"
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-025", 19, "C6.3: Tổng quan UML"),
                sref("it3180-mat-027", 6, "C6.5: Mục đích biểu đồ Use Case"),
                sref("it3180-mat-027", 15, "C6.5: Khái niệm Ca sử dụng (Use Case)"),
                sref("it3180-mat-027", 24, "C6.5: Quan hệ <<include>>, <<extend>>, Generalization"),
                sref("it3180-mat-029", 5, "C6.7: Bài tập mô hình hóa UC1"),
                sref("it3180-mat-030", 5, "C6.8: Bài tập mô hình hóa UC2"),
                sref("it3180-mat-053", 5, "Pr06: Thực hành kỹ nghệ yêu cầu P2")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-06", "topicId": "it3180-tp-use-case-modeling" },
            "estimatedMinutes": 40,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 11 (C6 - DFD, FSM, ERD, Activity) ====================
        {
            "id": "it3180-les-11-req-modeling-tools",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-06",
            "topicId": "it3180-tp-activity-dfd-modeling",
            "order": 11,
            "title": "Công cụ mô hình hóa yêu cầu: DFD, FSM, ERD & Activity Diagram",
            "summary": "Tổng hợp đầy đủ các công cụ mô hình hóa bổ sung cho Use Case trong slide C6.4, C6.6 và C6.9: Biểu đồ luồng dữ liệu (DFD), Máy hữu hạn trạng thái (FSM), Biểu đồ thực thể liên kết (ERD) và Biểu đồ hoạt động UML2 (Activity Diagram — Decision/Merge, Fork/Join, Swimlane).",
            "examPriority": "CORE",
            "objectives": [
                "Nhận diện đúng 4 ký hiệu và các quy tắc hợp lệ/cấm của Biểu đồ luồng dữ liệu (DFD — External Entity, Process, Data Store, Data Flow).",
                "Giải thích được thành phần của Biểu đồ máy hữu hạn trạng thái (FSM / State Machine): State, Transition, Event, Guard, Action.",
                "Nắm vai trò và ký hiệu cơ bản của ERD trong mô hình hóa dữ liệu yêu cầu.",
                "Đọc và phân biệt đúng mọi nút của **Activity Diagram**: Initial/Final/Flow Final, Action, Decision vs Merge, **Fork vs Join** (song song), và Swimlane (phân làn trách nhiệm)."
            ],
            "foundations": [
                "Một hệ thống phức tạp cần được mô hình hóa từ nhiều góc nhìn bổ trợ (C6.3–C6.6): **Chức năng/luồng dữ liệu** (Use Case, DFD), **Dữ liệu tĩnh** (ERD, Class Diagram), và **Hành vi/luồng điều khiển** (Activity Diagram, FSM/State Machine, Sequence Diagram).",
                "Trong slide `C6.4` (`it3180-mat-026`), ba công cụ cổ điển được giảng là **DFD** (tr. 7–10), **FSM** (tr. 12–18) và **ERD** (tr. 20–23); slide `C6.6` (`it3180-mat-028`) giảng chuyên sâu **Activity Diagram**."
            ],
            "definitions": [
                {
                    "term": "Biểu đồ luồng dữ liệu (DFD — Data Flow Diagram)",
                    "definition": "Mô hình hướng cấu trúc biểu diễn **dòng di chuyển và biến đổi dữ liệu** trong hệ thống bằng 4 ký hiệu: **Thực thể ngoài (*External Entity*)**, **Tiến trình xử lý (*Process*)**, **Kho dữ liệu (*Data Store*)**, và **Luồng dữ liệu (*Data Flow* — mũi tên có nhãn)** (C6.4 tr. 7–10)."
                },
                {
                    "term": "Máy hữu hạn trạng thái (FSM / State Machine)",
                    "definition": "Mô hình hành vi biểu diễn các **trạng thái (*states*)** hữu hạn của một đối tượng/hệ thống và các **chuyển trạng thái (*transitions*)** khi có **sự kiện (*event*)**, điều kiện bảo vệ (`[guard]`) và hành động (`/action`) (C6.4 tr. 12–18)."
                },
                {
                    "term": "ERD (Entity-Relationship Diagram)",
                    "definition": "Mô hình dữ liệu khái niệm biểu diễn các **tập thực thể (*Entity*)**, **thuộc tính (*Attribute*)** và **mối quan hệ (*Relationship*)** kèm bản số (`1:1`, `1:N`, `M:N`) (C6.4 tr. 20–23)."
                },
                {
                    "term": "Activity Diagram (Biểu đồ hoạt động)",
                    "definition": "Biểu đồ hành vi UML mô tả **luồng công việc (*workflow*)**, trình tự các hành động, rẽ nhánh điều kiện và **xử lý song song** trong một Use Case hoặc quy trình nghiệp vụ (C6.6 tr. 6–18)."
                },
                {
                    "term": "Decision / Merge vs Fork / Join",
                    "definition": "**Decision / Merge** (hình **thoi**): rẽ nhánh/hội tụ **có điều kiện** (chỉ **1** nhánh chạy). **Fork / Join** (**thanh đậm** ngang/dọc): tách/đồng bộ **nhiều luồng chạy SONG SONG** đồng thời (tất cả nhánh cùng chạy; *Join* đợi **tất cả** luồng vào hoàn tất mới đi tiếp!)."
                },
                {
                    "term": "Swimlane (Activity Partition)",
                    "definition": "Các làn/cột chia Activity Diagram theo **vai trò, bộ phận hoặc thành phần hệ thống** chịu trách nhiệm thực hiện từng hành động (vd. *Khách hàng | Hệ thống | Kho hàng*)."
                }
            ],
            "keyPoints": [
                "**3 LUẬT CẤM KINH ĐIỂN CỦA DFD** (rất hay hỏi trong đề cuối kỳ `20221` & thi thử `20221`!): mọi **Data Flow** đều PHẢI nối với **ít nhất một Process**! Do đó **CẤM**: (1) `External Entity → External Entity`, (2) `Data Store → Data Store`, (3) `External Entity ↔ Data Store` trực tiếp không qua `Process`!",
                "Trong DFD, **tương tác/dữ liệu giữa người dùng và hệ thống** được biểu thị bằng **mũi tên (*Data Flow*)** (`it3180-mat-074` tr. 16); **Kho dữ liệu (*Data Store*)** là nơi **lưu trữ dữ liệu tạm thời hoặc lâu dài** để các tiến trình đọc/ghi (KHÔNG tự xử lý hay biến đổi dữ liệu!).",
                "DFD **KHÔNG** biểu diễn **luồng điều khiển** (vòng lặp `for/while`, điều kiện `if/else`, thứ tự thời gian chặt) — ưu điểm của nó là biểu diễn trực quan **luồng dữ liệu** (`20191 Đề 1`).",
                "Trong **Activity Diagram** (ví dụ *Xử lý đơn hàng*, slide C6.6 tr. 18): *'gửi xác nhận đơn hàng **đồng thời** tạo hóa đơn'* → dùng **Fork** (1 vào, nhiều ra) rồi **Join** (nhiều vào, 1 ra) để đồng bộ!",
                "Phân biệt **Activity Final** (vòng tròn tâm đặc — kết thúc **toàn bộ** biểu đồ hoạt động) với **Flow Final** (vòng tròn dấu `X` — chỉ kết thúc **1 luồng/nhánh** hiện tại, các luồng song song khác vẫn chạy!).",
                "UML 2 có 2 nhóm lớn: **Structural (cấu trúc tĩnh)** (Class, Object, Component, Deployment, Package...) và **Behavioral (hành vi động)** (Use Case, Activity, State Machine, Sequence, Communication...)."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Xử lý đơn hàng bằng Activity Diagram (Slide C6.6 tr. 18)",
                    "context": "1. Nhận đơn hàng mới → 2. Gửi xác nhận đơn hàng **đồng thời** tạo hóa đơn → 3. Khi cả hai hoàn tất, chuyển sang đóng gói & giao hàng.",
                    "analysis": "Bước 2 chạy song song nên dùng **Fork node** (thanh đậm) tách ra 2 nhánh `Gửi xác nhận` và `Tạo hóa đơn`, sau đó ghép lại bằng **Join node** (thanh đậm) trước khi vào `Đóng gói & giao hàng`. Nếu có kiểm tra *'Còn hàng không?'* thì dùng **Decision node** (hình thoi) với nhãn `[còn hàng]` / `[hết hàng]`.",
                    "takeaway": "Thấy từ khóa *'đồng thời / song song'* → **Fork/Join**; thấy *'nếu... thì... ngược lại'* → **Decision/Merge**."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh nhanh 4 công cụ mô hình hóa yêu cầu (C6.4–C6.6)",
                    "headers": ["Biểu đồ", "Góc nhìn", "Thành phần cốt lõi", "KHÔNG dùng để mô tả"],
                    "rows": [
                        ["Use Case (UML)", "Chức năng (góc nhìn ngoài)", "Actor, Use Case, Boundary, `include`/`extend`", "Thứ tự bước chi tiết hay thuật toán"],
                        ["DFD (Cấu trúc)", "Luồng biến đổi dữ liệu", "External Entity, Process, Data Store, Data Flow", "Luồng điều khiển, điều kiện rẽ nhánh, vòng lặp"],
                        ["Activity (UML)", "Luồng công việc & điều khiển", "Action, Decision/Merge, Fork/Join, Swimlane", "Cấu trúc lưu trữ CSDL / thuộc tính lớp"],
                        ["FSM / State (UML)", "Trạng thái & sự kiện", "State, Transition, Event `[guard] / action`", "Tương tác nhiều actor/luồng dữ liệu lớn"],
                        ["ERD", "Cấu trúc dữ liệu tĩnh", "Entity, Attribute, Relationship, Cardinality", "Hành vi động, quy trình xử lý theo thời gian"]
                    ]
                },
                {
                    "title": "Ký hiệu DFD & Lỗi cấu trúc hay thi",
                    "headers": ["Thành phần DFD", "Ký hiệu phổ biến", "Lỗi sai kinh điển cần loại"],
                    "rows": [
                        ["Process (Tiến trình)", "Hình tròn / chữ nhật bo góc", "**Black hole** (chỉ có vào, không có ra); **Miracle** (chỉ có ra, không có vào)"],
                        ["Data Store (Kho dữ liệu)", "Hai đường thẳng song song / hộp hở phải", "Nối trực tiếp 2 Data Store hoặc nối trực tiếp với External Entity"],
                        ["External Entity (Tác nhân ngoài)", "Hình chữ nhật", "Nối trực tiếp 2 External Entity không qua Process"],
                        ["Data Flow (Luồng dữ liệu)", "Mũi tên có tên danh từ", "Mũi tên không ghi nhãn dữ liệu hoặc vẽ hai chiều mơ hồ"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Dùng **hình thoi (Decision)** để mô tả 2 hoạt động chạy song song thay vì **thanh đậm (Fork)**.",
                "Dùng **Merge** (chỉ cần 1 luồng tới là đi tiếp) để đồng bộ 2 nhánh song song thay vì **Join** (đợi **tất cả** luồng tới).",
                "Nghĩ Data Store trong DFD có thể tự gửi dữ liệu thẳng cho người dùng bên ngoài mà không qua Process."
            ],
            "mcqTraps": [
                "Trong đề `20221` (`it3180-mat-067` tr. 1): hỏi phát biểu đúng về **Kho dữ liệu (Data Store)** trong DFD → chỉ lưu trữ dữ liệu, dữ liệu vào/ra phải đi qua **tiến trình (Process)**.",
                "Trong **DFD mức ngữ cảnh (Level 0 / Context Diagram)**: có **duy nhất 1 Process** đại diện cho toàn bộ hệ thống và **KHÔNG vẽ Data Store nội bộ**!"
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-026", 7, "C6.4: Biểu đồ luồng dữ liệu (DFD)"),
                sref("it3180-mat-026", 12, "C6.4: Máy hữu hạn trạng thái (FSM)"),
                sref("it3180-mat-026", 20, "C6.4: Biểu đồ thực thể liên kết (ERD)"),
                sref("it3180-mat-028", 6, "C6.6: Phạm vi ứng dụng Activity Diagram"),
                sref("it3180-mat-028", 12, "C6.6: Các thành phần Activity Diagram"),
                sref("it3180-mat-028", 18, "C6.6: Ví dụ Xử lý đơn hàng"),
                sref("it3180-mat-031", 5, "C6.9: Bài tập Activity Diagram")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-06", "topicId": "it3180-tp-activity-dfd-modeling" },
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 12 (C7 - Design Concepts & Architecture) ====================
        {
            "id": "it3180-les-12-design-architecture",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-07",
            "topicId": "it3180-tp-architecture-design",
            "order": 12,
            "title": "Nguyên lý Thiết kế, Kiến trúc & Thiết kế chi tiết phần mềm",
            "summary": "Toàn bộ lý thuyết thiết kế phần mềm (C7.1–C7.4 & Pr07): trừu tượng hóa, mô-đun hóa & số mô-đun tối ưu, che giấu thông tin, **Cohesion cao – Coupling thấp**, 4 dấu hiệu thiết kế xấu (Rigidity, Fragility, Immobility, Viscosity), quan hệ lớp UML (Association/Aggregation/Composition/Inheritance), các kiểu kiến trúc (Repository, Client-Server, Layered, MVC, Data-Flow/Pipe-and-Filter, Microservices) và thiết kế chi tiết.",
            "examPriority": "CORE",
            "objectives": [
                "Giải thích được mục tiêu của mô-đun hóa, che giấu thông tin (*information hiding*) và nguyên tắc vàng **High Cohesion – Low Coupling**.",
                "Sắp xếp được thứ tự các mức Cohesion (từ kém nhất đến tốt nhất) và Coupling (từ tốt nhất đến kém nhất).",
                "Phân biệt 4 dấu hiệu thiết kế kém (*Design Smells*): Rigidity, Fragility, Immobility, Viscosity (xuất hiện trực tiếp trong đề mẫu `20252`!).",
                "Phân biệt chính xác các quan hệ hướng đối tượng trong biểu đồ Class: Association, **Aggregation (hình thoi rỗng)** vs **Composition (hình thoi đặc)**, Inheritance, Realization, Dependency.",
                "Nhận diện và so sánh các phong cách kiến trúc cốt lõi trong slide C7.3 (Data-Flow, Call-and-Return, Layered, Repository, Client-Server, MVC, Object-Oriented, Microservices)."
            ],
            "foundations": [
                "Thiết kế phần mềm chuyển hóa đặc tả **'Cái gì' (SRS)** thành bản vẽ kỹ thuật **'Như thế nào' (SDD)** — đây là khâu quyết định chủ yếu **chất lượng** và khả năng bảo trì của phần mềm (C7.1; C9.1 tr. 14).",
                "**Độc lập chức năng** (*Functional Independence* — C7.2 tr. 18–19) đạt được khi mỗi mô-đun thực hiện một nhiệm vụ rõ ràng (**Cohesion cao**) và ít phụ thuộc vào bên trong mô-đun khác (**Coupling thấp**).",
                "**Thiết kế kiến trúc** xác định các hệ thống con (*subsystems*) tạo nên hệ tổng thể và các quan hệ/giao tiếp giữa chúng (`quiz 100 câu` p.50; C7.3 tr. 6)."
            ],
            "definitions": [
                {
                    "term": "Tính gắn kết (Cohesion)",
                    "definition": "Mức độ liên quan chặt chẽ giữa các thành phần **bên trong CÙNG một mô-đun**. **Càng CAO càng tốt** (lý tưởng: *Functional Cohesion* — mọi phần tử cùng phục vụ đúng một chức năng duy nhất)."
                },
                {
                    "term": "Tính kết nối / phụ thuộc (Coupling)",
                    "definition": "Mức độ phụ thuộc lẫn nhau **GIỮA các mô-đun khác nhau**. **Càng THẤP càng tốt** (lý tưởng: *Data/Message Coupling* — chỉ truyền dữ liệu cần thiết qua giao diện/tham số rõ ràng)."
                },
                {
                    "term": "Che giấu thông tin (Information Hiding — Parnas)",
                    "definition": "Ẩn giấu chi tiết cấu trúc dữ liệu và thuật toán bên trong mô-đun, chỉ công khai giao diện (*interface*) tối thiểu để thay đổi nội bộ không lan truyền lỗi ra ngoài (C7.2 tr. 15–16)."
                },
                {
                    "term": "4 dấu hiệu thiết kế xấu (Robert C. Martin)",
                    "definition": "• **Rigidity (Tính cứng nhắc):** khó thay đổi vì 1 sửa nhỏ kéo theo dây chuyền sửa nhiều nơi.\n• **Fragility (Tính dễ vỡ):** thay đổi ở một nơi **gây ra lỗi không mong muốn ở nơi khác** (đề mẫu `20252` tr. 2!).\n• **Immobility (Tính bất động):** khó tách mô-đun để tái sử dụng ở dự án khác.\n• **Viscosity (Tính nhớt):** làm đúng thiết kế khó hơn làm tắt/vá víu (*hack*)."
                },
                {
                    "term": "Aggregation vs Composition (UML Class)",
                    "definition": "Cả hai biểu diễn quan hệ *whole-part (has-a)*, hình thoi đặt ở phía **TOÀN THỂ (Whole)**!\n• **Aggregation (thoi rỗng ◇):** sở hữu yếu — khi Whole bị xóa, **Part VẪN tồn tại độc lập** (vd. `Team ◇— Player`, `Department ◇— Teacher`).\n• **Composition (thoi đặc ◆):** sở hữu mạnh (vòng đời ràng buộc) — khi Whole bị xóa, **Part BỊ XÓA THEO** (vd. `Order ◆— OrderItem`, `House ◆— Room`)."
                },
                {
                    "term": "Design Pattern: Composite",
                    "definition": "Mẫu cấu trúc tổ chức đối tượng theo **cấu trúc cây** (tập tin & thư mục; bức tranh gồm nhiều hình/nhóm hình — `m64-p174`, `m80-p06-01`!), cho phép xử lý đối tượng đơn (*Leaf*) và nhóm đối tượng (*Composite*) một cách **thống nhất** qua một giao diện chung."
                }
            ],
            "keyPoints": [
                "**Số mô-đun tối ưu (C7.2 tr. 14):** Chia quá ít mô-đun → chi phí phát triển từng mô-đun rất lớn; chia quá nhiều mô-đun nhỏ vụn → chi phí **tích hợp & giao tiếp** tăng vọt! Tổng chi phí nhỏ nhất nằm ở **vùng số mô-đun tối ưu $M$ ở giữa**.",
                "**7 mức Cohesion** (từ **tốt nhất $\\to$ kém nhất**): `Functional` (tốt nhất) > `Sequential` > `Communicational` > `Procedural` > `Temporal` > `Logical` > `Coincidental` (kém nhất — gom ngẫu nhiên).",
                "**Các mức Coupling** (từ **tốt nhất/thấp nhất $\\to$ kém nhất/cao nhất**): `Data` (tốt nhất — chỉ truyền tham số đơn giản) < `Stamp` (truyền cả struct dư thừa) < `Control` (truyền cờ điều khiển logic) < `External` < `Common` (dùng **biến toàn cục chung**) < `Content` (kém nhất — can thiệp thẳng vào dữ liệu/code bên trong mô-đun khác).",
                "**5 nguyên lý SOLID:** **S**RP (Single Responsibility), **O**CP (Open for extension, Closed for modification), **L**SP (Liskov Substitution), **I**SP (Interface Segregation), **D**IP (Dependency Inversion — phụ thuộc vào abstraction, không phụ thuộc concrete).",
                "**So sánh thiết kế hướng cấu trúc vs hướng đối tượng (`20201 Đề 2`):** thiết kế hướng cấu trúc phân rã theo **hàm/thủ tục và luồng dữ liệu** (KHÔNG phân rã thành lớp và đối tượng — đó là hướng đối tượng!)."
            ],
            "formulas": [
                {
                    "name": "Hàm tổng chi phí mô-đun hóa (Định tính — Slide C7.2 tr. 14)",
                    "latex": "C_{\\text{total}}(m) = C_{\\text{dev}}(m) + C_{\\text{int}}(m)",
                    "variables": [
                        { "symbol": "m", "meaning": "Số lượng mô-đun chia tách" },
                        { "symbol": "C_{\\text{dev}}(m)", "meaning": "Chi phí phát triển từng mô-đun (giảm khi $m$ tăng)" },
                        { "symbol": "C_{\\text{int}}(m)", "meaning": "Chi phí tích hợp & giao tiếp giữa các mô-đun (tăng khi $m$ tăng)" }
                    ],
                    "conditions": "Tồn tại vùng tối ưu $m^*$ nơi $C_{\\text{total}}(m)$ đạt cực tiểu — chia nhỏ quá mức làm tổng chi phí **tăng** thay vì giảm!"
                }
            ],
            "examples": [
                {
                    "title": "Đọc đúng chiều Composition `A ◆— B` (`it3180-mat-060` tr. 3 & `quiz cô Mai Anh` tr. 15)",
                    "context": "Biểu đồ lớp vẽ `A` gắn đầu **hình thoi đặc (`◆`)** nối tới `B` (`1` ở phía `A`, `0..*` ở phía `B`).",
                    "analysis": "Đầu thoi đặc nằm ở `A` $\\Rightarrow$ **`A` là toàn thể (Whole), `B` là thành phần (Part)** thuộc `A`. Khi một thể hiện của `A` bị xóa, các thể hiện `B` liên kết với `A` **cũng bị xóa theo**; một `B` chỉ thuộc về tối đa 1 `A` tại một thời điểm.",
                    "takeaway": "Luôn đọc câu: *'[Phía KHÔNG có thoi] là một phần của [Phía CÓ thoi]'*!"
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh các kiểu Kiến trúc phần mềm phổ biến (Slide C7.3 tr. 10–14)",
                    "headers": ["Kiểu kiến trúc", "Cơ chế tổ chức", "Ưu điểm chính", "Nhược điểm chính"],
                    "rows": [
                        ["Phân lớp (Layered)", "Tổ chức thành các tầng (Presentation → Business → Data); tầng trên chỉ gọi tầng liền dưới", "Tách biệt mối quan tâm, dễ thay thế từng tầng, bảo trì tốt", "Hiệu năng có thể giảm do đi qua nhiều tầng trung gian"],
                        ["MVC (Model–View–Controller)", "Tách dữ liệu/nghiệp vụ (*Model*), hiển thị (*View*) và điều phối tương tác (*Controller*)", "Nhiều View cùng dùng 1 Model; phát triển UI & logic song song", "Phức tạp hơn với ứng dụng quá nhỏ"],
                        ["Kho dữ liệu (Repository)", "Mọi thành phần dùng chung **một CSDL trung tâm**", "Chia sẻ dữ liệu lớn hiệu quả, dễ sao lưu/nhất quán", "Điểm lỗi đơn (SPOF); khó đổi schema vì ảnh hưởng mọi thành phần"],
                        ["Client–Server", "Server cung cấp dịch vụ; Client gửi yêu cầu qua mạng", "Phân tán rõ, dễ mở rộng server/thêm dịch vụ mới", "Phụ thuộc mạng; server có thể quá tải"],
                        ["Luồng dữ liệu (Pipe-and-Filter)", "Dữ liệu đi tuần tự qua các bộ lọc (*Filter*) độc lập nối bởi đường ống (*Pipe*)", "Dễ tái sử dụng/ghép bộ lọc, hỗ trợ xử lý song song (vd. compiler)", "Kém phù hợp với ứng dụng tương tác UI phức tạp"],
                        ["Microservices", "Nhiều dịch vụ nhỏ độc lập, triển khai riêng, giao tiếp qua API/message", "Triển khai/mở rộng linh hoạt từng dịch vụ, độc lập công nghệ", "Phức tạp vận hành, mạng, dữ liệu phân tán & kiểm thử tích hợp"]
                    ]
                },
                {
                    "title": "Phân biệt các quan hệ trong Biểu đồ lớp (UML Class Diagram)",
                    "headers": ["Quan hệ", "Ký hiệu", "Mức ràng buộc", "Ví dụ"],
                    "rows": [
                        ["Dependency (`uses`)", "Nét đứt, mũi tên mở (`A ⇢ B`)", "Yếu nhất (tạm thời qua tham số/biến cục bộ)", "`ReportService ⇢ Printer`"],
                        ["Association", "Nét liền (`A — B`)", "Liên kết cấu trúc lâu dài", "`Student — Course`"],
                        ["Aggregation (`has-a` yếu)", "Nét liền, **thoi rỗng** (`Whole ◇— Part`)", "Part sống độc lập khi Whole bị hủy", "`Library ◇— Book`"],
                        ["Composition (`part-of` mạnh)", "Nét liền, **thoi đặc** (`Whole ◆— Part`)", "Part bị hủy theo Whole (multiplicity đầu thoi $\\le 1$)", "`Invoice ◆— LineItem`"],
                        ["Generalization (`is-a`)", "Nét liền, **tam giác rỗng** (`Child —▷ Parent`)", "Kế thừa lớp (thuộc tính + phương thức)", "`SavingAccount —▷ Account`"],
                        ["Realization", "Nét đứt, **tam giác rỗng** (`Class ⇢▷ Interface`)", "Thực thi giao diện (interface)", "`StripePay ⇢▷ PaymentGateway`"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m63-p06-01",
                    "Minh họa kiểu kiến trúc hệ thống trong bài kiểm tra cuối kỳ LMS",
                    "Ví dụ sơ đồ nhận diện phong cách kiến trúc (`it3180-mat-063`, tr. 6).",
                    kind="ILLUSTRATION"
                ),
                figref(
                    "it3180-fig-m78-p02-01",
                    "Sơ đồ Component Diagram đáp án chính thức cuối kỳ 20242",
                    "Minh họa Component & giao diện API (`BankService`, `InterbankTransfer`) từ đáp án `20242` (`it3180-mat-078`, tr. 2).",
                    kind="UML_DIAGRAM"
                ),
                figref(
                    "it3180-fig-m60-p03-01",
                    "Minh họa quan hệ Aggregation/Composition giữa lớp A và B",
                    "Ví dụ đọc đầu hình thoi trong biểu đồ lớp (`it3180-mat-060`, tr. 3).",
                    kind="UML_DIAGRAM"
                )
            ],
            "commonMistakes": [
                "Đảo ngược nguyên tắc vàng thành 'Low Cohesion – High Coupling' (ĐÚNG phải là **High Cohesion – Low Coupling**!).",
                "Đặt hình thoi của Aggregation/Composition ở phía **Part** thay vì phía **Whole**.",
                "Nhầm **Rigidity** (khó sửa, phải sửa dây chuyền nhiều nơi) với **Fragility** (sửa một chỗ làm **vỡ/lỗi** chỗ khác không liên quan)."
            ],
            "mcqTraps": [
                "Mức Cohesion **tốt nhất** = **Functional Cohesion**; **tệ nhất** = **Coincidental Cohesion**.",
                "Mức Coupling **tệ nhất** = **Content Coupling** (tiếp theo là `Common Coupling` — biến toàn cục); **tốt nhất** = **Data Coupling** (hoặc *No/Message Coupling*).",
                "Phân biệt **MVC**: `Controller` nhận yêu cầu/input người dùng và điều phối; `Model` giữ dữ liệu & logic nghiệp vụ; `View` chỉ hiển thị!"
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-032", 5, "C7.1: Tổng quan thiết kế phần mềm"),
                sref("it3180-mat-033", 6, "C7.2: Trừu tượng hóa"),
                sref("it3180-mat-033", 14, "C7.2: Mô-đun hóa & số mô-đun tối ưu"),
                sref("it3180-mat-033", 15, "C7.2: Che giấu thông tin"),
                sref("it3180-mat-033", 18, "C7.2: Độc lập chức năng — Cohesion & Coupling"),
                sref("it3180-mat-034", 10, "C7.3: Các kiểu kiến trúc phần mềm"),
                sref("it3180-mat-034", 18, "C7.3: Thiết kế chi tiết phần mềm"),
                sref("it3180-mat-054", 5, "Pr07: Thực hành thiết kế kiến trúc & chi tiết")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-07", "topicId": "it3180-tp-architecture-design" },
            "estimatedMinutes": 45,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 13 (C7 - UI Design & Prototyping) ====================
        {
            "id": "it3180-les-13-ui-design",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-07",
            "topicId": "it3180-tp-ui-design",
            "order": 13,
            "title": "Thiết kế Giao diện người dùng (UI) & Tạo mẫu thử",
            "summary": "Tổng hợp 4 slide UI chuyên sâu (`C7.5–C7.8`) + `Pr08`: tính dùng được (Usability), 3 quy tắc vàng thiết kế UI, quy trình UCD 4 bước, phân loại nội dung & kết xuất (Gestalt, tương phản, diễn đạt), luồng duyệt mắt (vùng dễ/khó thấy), điều hướng, hỗ trợ tương tác và phân biệt Sketch – Wireframe – Mockup – Prototype.",
            "examPriority": "CORE",
            "objectives": [
                "Trình bày đúng 3 thành phần của tính dùng được (*Usability* — ISO 9241): hiệu quả (*effectiveness*), năng suất (*efficiency*), và sự hài lòng (*satisfaction*) (C7.5 tr. 6).",
                "Áp dụng 3 quy tắc vàng thiết kế UI (Theo Mandel/Pressman): **Đặt người dùng làm trung tâm/kiểm soát**, **Giảm tải trí nhớ người dùng**, và **Giao diện nhất quán**.",
                "Nhận diện các lỗi thiết kế giao diện trên màn hình thực tế (thiếu nhất quán, nhóm thông tin sai nguyên lý Gestalt, tương phản kém, thông báo lỗi mơ hồ, thiếu phản hồi).",
                "Phân biệt chính xác Sketch, Wireframe, Mockup và Prototype (Low-fidelity vs High-fidelity)."
            ],
            "foundations": [
                "Giao diện người dùng (UI) là phần duy nhất người dùng cuối nhìn thấy và tương tác trực tiếp — UI kém khiến phần mềm có thuật toán tốt vẫn bị từ chối.",
                "Quy trình thiết kế UI lấy người dùng làm trung tâm (**User-Centered Design**, slide C7.5 tr. 14–20) lặp qua 4 bước: (1) Hiểu & xác định bối cảnh sử dụng → (2) Xác định yêu cầu người dùng → (3) Thiết kế giải pháp & tạo mẫu thử → (4) **Đánh giá** tính dùng được."
            ],
            "definitions": [
                {
                    "term": "Tính dùng được (Usability)",
                    "definition": "Mức độ mà người dùng cụ thể có thể sử dụng sản phẩm để đạt mục tiêu với **năng suất, hiệu quả và sự hài lòng** trong một bối cảnh sử dụng xác định (slide C7.5 tr. 6)."
                },
                {
                    "term": "3 Quy tắc vàng thiết kế UI (Mandel)",
                    "definition": "(1) **Đặt người dùng vào vị trí kiểm soát** (*Place the user in control* — cho phép undo, hủy, không ép chế độ cứng); (2) **Giảm tải bộ nhớ người dùng** (*Reduce user's memory load* — nhận diện thay vì ghi nhớ, giá trị mặc định hợp lý); (3) **Làm giao diện nhất quán** (*Make the interface consistent* — màu sắc, vị trí nút, thuật ngữ, phím tắt)."
                },
                {
                    "term": "Nguyên lý Gestalt trong bố cục",
                    "definition": "Quy luật thị giác giúp nhóm nội dung trực quan: **Gần gũi (*Proximity*)** (đặt gần nhau = cùng nhóm), **Tương đồng (*Similarity*)** (cùng màu/kiểu = cùng loại), **Bao bọc (*Closure / Common Region*)**, **Liên tục (*Continuity*)**."
                },
                {
                    "term": "Nội dung tương tác vs Nội dung thông tin (C7.7)",
                    "definition": "**Nội dung thông tin:** văn bản, hình ảnh, biểu đồ, âm thanh truyền đạt tri thức. **Nội dung tương tác:** liên kết, thực đơn (*menu*), nút bấm, biểu mẫu nhập liệu (*form*) cho phép người dùng hành động (C7.7 tr. 6)."
                },
                {
                    "term": "Hỗ trợ tương tác (Interaction Support — C7.8)",
                    "definition": "Các cơ chế trợ giúp người dùng hoàn thành tác vụ suôn sẻ: **trợ giúp theo ngữ cảnh** (*contextual help*, tooltip), **phản hồi trạng thái** (*loading, toast*), **ngăn ngừa & xử lý lỗi** (validation inline, thông báo lỗi rõ nguyên nhân + cách sửa), **Undo/Redo**, xác nhận thao tác nguy hiểm."
                }
            ],
            "keyPoints": [
                "**Câu hỏi kinh điển (`quiz 100 câu` p.2):** Đâu **KHÔNG phải** quy tắc vàng khi thiết kế UI? → *'Cung cấp khả năng tương tác đa dạng cho người dùng'* (3 quy tắc đúng là: **nhất quán**, **đặt người dùng làm trung tâm/kiểm soát**, **giảm tải bộ nhớ**!).",
                "**Luồng duyệt mắt trên màn hình (C7.8 tr. 6 & `m64-p168-01`):** Với ngôn ngữ đọc trái→phải, trên→dưới (mẫu chữ **F** / chữ **Z**): vùng **góc trên bên trái** là nơi **dễ nhìn thấy nhất** (đặt logo, tiêu đề, thông tin chính); vùng **góc dưới bên phải** (hoặc góc khuất rìa dưới) dễ bị bỏ qua nhất.",
                "**Nguyên tắc diễn đạt văn bản (C7.7 tr. 14):** rõ ràng, ngắn gọn, dùng ngôn ngữ quen thuộc với người dùng (tránh mã lỗi kỹ thuật khó hiểu như `ERR_0x8004`), nội dung phi văn bản phải có mô tả thay thế (*alt text*).",
                "**Thông báo lỗi tốt** phải: (1) Nói rõ **chuyện gì sai** bằng ngôn ngữ lịch sự (không đổ lỗi cho người dùng!), (2) Nêu rõ **cách khắc phục** cụ thể.",
                "**Low-fidelity prototype** (vẽ tay trên giấy — *paper prototype*, wireframe): rẻ, tạo rất nhanh, dễ chỉnh sửa ý tưởng bố cục ở đầu dự án; **High-fidelity prototype** (Figma/HTML tương tác): giống sản phẩm thật, dùng để test chi tiết tương tác & duyệt thẩm mỹ."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đánh giá mẫu thử giao diện 3 màn hình (`it3180-fig-m64-p175-01`)",
                    "context": "3 màn hình trong cùng một ứng dụng nhưng màn 1 đặt nút `Lưu` bên trái màu xanh, màn 2 đặt bên phải màu xám, màn 3 đổi nhãn thành `Ghi nhận`.",
                    "analysis": "Vi phạm nghiêm trọng nguyên tắc **tính nhất quán (*consistency*)** về vị trí, màu sắc và thuật ngữ — buộc người dùng phải đọc lại và suy nghĩ ở mỗi màn hình, dễ bấm nhầm.",
                    "takeaway": "Nhất quán về *vị trí*, *màu sắc/trạng thái*, và *từ vựng* giúp giảm tải nhận thức."
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Phân biệt Sketch – Wireframe – Mockup – Prototype (Slide C7.7–7.8 & Pr08)",
                    "headers": ["Loại mẫu thử", "Độ chi tiết hình ảnh", "Có tương tác click?", "Mục đích sử dụng chính"],
                    "rows": [
                        ["Sketch (Phác thảo giấy)", "Rất thấp (vẽ tay nhanh)", "Không", "Khám phá nhiều ý tưởng sơ khai trong vài phút"],
                        ["Wireframe (Khung dây)", "Thấp (đen trắng/xám, khối hộp)", "Không (hoặc rất cơ bản)", "Chốt **bố cục**, phân cấp thông tin, nhãn, vị trí nút"],
                        ["Mockup (Mẫu tĩnh)", "Cao (đủ màu sắc, font, ảnh)", "**Không** (ảnh tĩnh)", "Duyệt **thẩm mỹ trực quan** & nhận diện thương hiệu"],
                        ["Prototype (Mẫu tương tác)", "Trung bình đến rất cao", "**Có** (chuyển màn, mô phỏng)", "Kiểm thử **trải nghiệm luồng thao tác & tính dùng được**"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m64-p168-01",
                    "Sơ đồ các vùng nhìn trên bố cục màn hình UI",
                    "Minh họa câu hỏi vùng dễ tìm thấy thông tin nhất / dễ bỏ qua nhất trên màn hình (`it3180-mat-064`, tr. 168).",
                    kind="ILLUSTRATION"
                ),
                figref(
                    "it3180-fig-m64-p175-01",
                    "Minh họa 3 màn hình mockup mắc lỗi thiết kế giao diện",
                    "Ví dụ phát hiện lỗi thiết kế UI trên 3 màn hình (`it3180-mat-064`, tr. 175).",
                    kind="ILLUSTRATION"
                )
            ],
            "commonMistakes": [
                "Nhầm **Mockup** (mẫu **tĩnh** thể hiện bố cục, màu sắc, nhãn, nút bấm) với **Prototype** (có thể **tương tác/nhấn chuyển màn**!).",
                "Đặt màu đỏ cho nút xác nhận tích cực hoặc dùng **chỉ màu sắc** (không kèm icon/text) để báo lỗi (vi phạm khả năng tiếp cận cho người mù màu).",
                "Dùng quá nhiều font chữ, màu sặc sỡ hoặc hiệu ứng rối mắt làm phân tán sự chú ý khỏi tác vụ chính."
            ],
            "mcqTraps": [
                "Trong đề mẫu `20252` tr. 1: *'hình ảnh tĩnh thể hiện bố cục, nhãn, nút bấm để các bên duyệt phương án'* → **Mẫu thử giao diện / Mockup**.",
                "Trong `it3180-mat-064` tr. 162–163: nhận diện nguyên lý **Gestalt (Proximity / Similarity / Common Region)** trên ảnh giao diện thật (`dantri.com.vn`, form đăng ký Google)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-036", 6, "C7.5: Tính dùng được (Usability)"),
                sref("it3180-mat-036", 14, "C7.5: Quy trình thiết kế UI"),
                sref("it3180-mat-036", 20, "C7.5: Đánh giá tính dùng được"),
                sref("it3180-mat-037", 5, "C7.6: Bối cảnh & yêu cầu sử dụng"),
                sref("it3180-mat-038", 6, "C7.7: Nội dung tương tác & kết xuất"),
                sref("it3180-mat-038", 14, "C7.7: Cách diễn đạt văn bản UI"),
                sref("it3180-mat-039", 6, "C7.8: Luồng duyệt tin & điều hướng"),
                sref("it3180-mat-039", 14, "C7.8: Trợ giúp theo ngữ cảnh"),
                sref("it3180-mat-055", 5, "Pr08: Tạo mẫu thử giao diện")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-07", "topicId": "it3180-tp-ui-design" },
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 14 (C8 - Construction & Refactoring) ====================
        {
            "id": "it3180-les-14-construction-refactoring",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-08",
            "topicId": "it3180-tp-refactoring",
            "order": 14,
            "title": "Xây dựng phần mềm, Phong cách lập trình & Refactoring",
            "summary": "Tổng hợp Chương 8 (`C8.1–C8.4`, `Pr09–Pr10`): nguyên tắc xây dựng phần mềm (tối thiểu độ phức tạp, lường trước thay đổi, xây dựng để kiểm chứng), quy ước đặt tên/định dạng/chú thích, biểu đồ lớp chi tiết, **Refactoring** (cải thiện cấu trúc trong, **không đổi hành vi ngoài**), **Code Smells** (Martin Fowler), nợ kỹ thuật và **Rà soát mã nguồn (Code Review)**.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Nêu được 4 nguyên tắc cốt lõi của Xây dựng phần mềm (*Software Construction*).",
                "Áp dụng đúng các quy ước phong cách lập trình (*coding conventions*): đặt tên, thụt lề (*indentation*), chú thích giải thích *tại sao* thay vì lặp lại *cái gì*, tránh *magic numbers* và tránh lỗi *dangling else* (C8.2 tr. 14).",
                "Phát biểu chính xác định nghĩa **Refactoring** và phân biệt với sửa lỗi (*bug fixing*) / thêm tính năng mới.",
                "Nhận diện các **Code Smells** kinh điển (Duplicated Code, Long Method, Large Class, Long Parameter List, Dead Code, Feature Envy, Magic Numbers) và chọn kỹ thuật Refactoring tương ứng."
            ],
            "foundations": [
                "Mã nguồn được **đọc nhiều hơn viết** rất nhiều lần (trong review, debug và bảo trì). Tuân thủ *coding style* nhất quán giúp giảm lỗi tiềm ẩn và hạ chi phí bảo trì toàn nhóm (C8.2 tr. 6).",
                "**Refactoring** (Martin Fowler, slide C8.3 tr. 6–12) biến *dirty code* thành *clean code* bằng cách **thay đổi cấu trúc bên trong mã nguồn MÀ KHÔNG làm thay đổi hành vi quan sát được bên ngoài**."
            ],
            "definitions": [
                {
                    "term": "Phong cách lập trình (Coding Style / Convention)",
                    "definition": "Tập hợp quy tắc/hướng dẫn thống nhất về đặt tên, cách lề, khoảng trắng, tổ chức tệp, chú thích và xử lý lỗi nhằm tăng tính dễ đọc và nhất quán (C8.2 tr. 6)."
                },
                {
                    "term": "Tái cấu trúc mã nguồn (Refactoring)",
                    "definition": "Quá trình chỉnh sửa cấu trúc nội tại của mã nguồn để dễ hiểu, dễ bảo trì và ít lỗi hơn **mà KHÔNG thay đổi hành vi/chức năng bên ngoài** (và KHÔNG thêm tính năng mới)."
                },
                {
                    "term": "Mã nguồn 'bốc mùi' (Code Smell)",
                    "definition": "Dấu hiệu bề mặt trong mã nguồn cho thấy có thể tồn tại vấn đề thiết kế sâu bên trong (*không phải lỗi biên dịch/runtime*, chương trình vẫn chạy đúng nhưng khó bảo trì — Martin Fowler, C8.3 tr. 12)."
                },
                {
                    "term": "Nợ kỹ thuật (Technical Debt)",
                    "definition": "Chi phí làm lại/bảo trì phát sinh trong tương lai do chọn giải pháp lập trình nhanh, chắp vá ở hiện tại thay vì thiết kế sạch."
                },
                {
                    "term": "Rà soát mã nguồn (Code Review)",
                    "definition": "Quá trình mã nguồn (và có thể cả thiết kế) được **một người/nhóm khác tác giả** kiểm tra thủ công (hoặc qua Pull Request) để phát hiện lỗi sớm, kiểm tra tuân thủ chuẩn và chia sẻ tri thức (C8.3 tr. 18)."
                }
            ],
            "keyPoints": [
                "4 nguyên tắc cơ bản của Software Construction (SWEBOK / C8.1): (1) **Tối thiểu hóa độ phức tạp**, (2) **Dự liệu sự thay đổi** (*Anticipating change*), (3) **Xây dựng để kiểm chứng** (*Constructing for verification*), (4) **Tái sử dụng** & **Áp dụng tiêu chuẩn**.",
                "Ví dụ **lỗi thụt lề / `dangling else`** (slide C8.2 tr. 14): thiếu dấu ngoặc nhọn `{ }` khiến `else` gắn nhầm vào `if` gần nhất thay vì `if` ngoài như thụt lề đánh lừa mắt người đọc!",
                "**Nguyên tắc viết comment tốt:** giải thích **tại sao (*Why*)** / ý định nghiệp vụ / ràng buộc đặc biệt; **KHÔNG** viết comment thừa lặp lại từng dòng code hiển nhiên (vd. `i++; // tăng i lên 1`) và **KHÔNG** dùng comment để che đậy code đặt tên xấu (hãy đổi tên hàm/biến!).",
                "**Điều kiện an toàn trước và sau khi Refactoring:** PHẢI có **bộ kiểm thử tự động (Unit Tests)** chạy xanh (*pass*) trước và sau từng bước refactoring nhỏ để đảm bảo hành vi ngoài không bị phá vỡ!",
                "Các nguyên tắc lập trình sạch hay thi: **DRY** (*Don't Repeat Yourself* — chống trùng lặp code), **KISS** (*Keep It Simple, Stupid*), **YAGNI** (*You Aren't Gonna Need It* — không viết sẵn thứ chưa cần)."
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Xử lý Magic Number & Long Method bằng Refactoring",
                    "context": "Đoạn code ghi `if (score >= 4 && qt >= 3 && ck >= 3)` lặp lại ở 5 controller khác nhau và nằm trong một hàm dài 180 dòng.",
                    "analysis": "Mắc 2 Code Smells: *Duplicated Code*, *Long Method*, và *Magic Numbers* (`4`, `3`). Refactor: trích hằng số `PASS_AVG = 4.0`, `MIN_COMPONENT_SCORE = 3.0`, tách hàm `isCoursePassed(qt, ck)` (*Extract Method*) và chạy lại unit test để xác nhận kết quả không đổi.",
                    "takeaway": "Khi quy chế đổi ngưỡng điểm liệt từ `3` lên `3.5`, chỉ cần sửa đúng **1 chỗ** duy nhất!"
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Ánh xạ Code Smells phổ biến → Kỹ thuật Refactoring (Slide C8.3)",
                    "headers": ["Code Smell", "Dấu hiệu nhận biết", "Kỹ thuật Refactoring chính"],
                    "rows": [
                        ["Duplicated Code (Mã trùng lặp)", "Cùng một đoạn logic sao chép ở nhiều nơi", "*Extract Method / Extract Class / Pull Up Method*"],
                        ["Long Method (Hàm quá dài)", "Một hàm làm quá nhiều việc, lồng nhiều tầng `if/for`", "*Extract Method*, *Decompose Conditional*"],
                        ["Large Class / God Class", "Một lớp ôm đồm quá nhiều thuộc tính & trách nhiệm", "*Extract Class / Extract Subclass* (tuân thủ SRP)"],
                        ["Long Parameter List", "Hàm nhận 5–10 tham số rời rạc khó nhớ thứ tự", "*Introduce Parameter Object / Preserve Whole Object*"],
                        ["Feature Envy", "Phương thức lớp A truy cập dữ liệu của lớp B nhiều hơn chính A", "*Move Method* sang lớp B"],
                        ["Dead Code (Mã chết)", "Biến, hàm, nhánh `if` không bao giờ được gọi/thực thi", "Xóa bỏ trực tiếp (lịch sử đã có Git lưu!)"],
                        ["Magic Number", "Hằng số trần (`0.08`, `86400`) không rõ ý nghĩa", "*Replace Magic Number with Symbolic Constant*"]
                    ]
                },
                {
                    "title": "Phân biệt Refactoring vs Bug Fixing vs Adding Feature vs Optimization",
                    "headers": ["Hoạt động", "Thay đổi cấu trúc bên trong?", "Thay đổi hành vi ngoài?", "Thay đổi hiệu năng?"],
                    "rows": [
                        ["**Refactoring**", "**Có** (sạch hơn, rõ hơn)", "**KHÔNG**", "Không phải mục tiêu chính"],
                        ["Bug Fixing", "Có thể", "**Có** (sửa kết quả sai → đúng)", "Không bắt buộc"],
                        ["Adding Feature", "Có", "**Có** (thêm chức năng mới)", "Không bắt buộc"],
                        ["Optimization", "Có (đôi khi phức tạp hơn)", "**KHÔNG**", "**Có** (mục tiêu chính: nhanh hơn / ít RAM hơn)"]
                    ]
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ Refactoring là *thêm tính năng mới* hoặc *sửa lỗi chức năng* (SAI — refactoring **bảo toàn hành vi bên ngoài**!).",
                "Nghĩ *Code Smell* là *lỗi cú pháp* khiến chương trình không biên dịch được (sai — code smell vẫn chạy bình thường!).",
                "Vừa Refactoring vừa thêm tính năng lớn trong cùng một commit mà không chạy unit test."
            ],
            "mcqTraps": [
                "Đề hỏi *'Ai thực hiện Code Review?'* → **Người/nhóm KHÁC tác giả viết mã** (slide C8.3 tr. 18 — KHÔNG chỉ tự tác giả xem lại!).",
                "Câu hỏi *'Mục đích chính của Refactoring là gì?'* → Cải thiện cấu trúc nội tại / tính dễ đọc / dễ bảo trì **mà không làm thay đổi hành vi bên ngoài**.",
                "Nên giữ code cũ bằng cách comment lại (`// old code...`) hay xóa đi? → **Xóa đi** vì **VCS/Git** đã lưu đầy đủ lịch sử; giữ lại là *Dead Code* gây nhiễu."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-040", 5, "C8.1: Khái niệm xây dựng phần mềm"),
                sref("it3180-mat-041", 6, "C8.2: Phong cách lập trình"),
                sref("it3180-mat-041", 14, "C8.2: Cách lề & cấu trúc mã nguồn"),
                sref("it3180-mat-042", 6, "C8.3: Mục tiêu Refactoring (Dirty → Clean)"),
                sref("it3180-mat-042", 12, "C8.3: Code Smell (Martin Fowler)"),
                sref("it3180-mat-042", 18, "C8.3: Rà soát mã nguồn (Code Review)"),
                sref("it3180-mat-056", 5, "Pr09: Biểu đồ lớp chi tiết"),
                sref("it3180-mat-057", 5, "Pr10: Quy ước mã nguồn & coding style")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-08" },
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 15 (C9 - SQA, V&V & White-box Testing) ====================
        {
            "id": "it3180-les-15-testing-whitebox-sqa",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-09",
            "topicId": "it3180-tp-whitebox-testing",
            "order": 15,
            "title": "SQA, V&V, Các cấp kiểm thử & Kiểm thử hộp trắng (CFG)",
            "summary": "Chuyên đề tính toán & lý thuyết trọng tâm Chương 9 (`C9.1–C9.4`, `C9.7`, `Pr11`): chất lượng IEEE, **Verification vs Validation**, chuỗi **Error → Fault → Failure**, Testing vs Debugging, các cấp độ kiểm thử (Unit, Integration với **Stub & Driver**, System, Acceptance — **Alpha & Beta**, Regression), **Đồ thị dòng điều khiển (CFG)**, **Độ phức tạp Cyclomatic (McCabe)** và 3 tiêu chí bao phủ (Lệnh, Nhánh, Đường dẫn) giải chi tiết đúng 3 hàm trên slide!",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt rạch ròi **Verification** (*xây dựng sản phẩm đúng cách*) với **Validation** (*xây dựng đúng sản phẩm*).",
                "Phân biệt **Error/Mistake – Fault/Defect/Bug – Failure**, **Testing vs Debugging**, **QA vs QC**, **Static vs Dynamic testing**.",
                "Phân biệt 4 cấp độ kiểm thử trên mô hình chữ V, **Stub (Top-down)** vs **Driver (Bottom-up)**, **Alpha vs Beta**, và **Regression Testing**.",
                "Vẽ CFG, tính **Cyclomatic Complexity** $V(G) = E - N + 2 = P + 1 = R$, và thiết kế tập test case tối thiểu cho **bao phủ lệnh (C0)**, **bao phủ nhánh (C1)** và **bao phủ đường dẫn (Path)**."
            ],
            "foundations": [
                "**Nguyên lý Dijkstra:** Kiểm thử chỉ có thể chứng minh **sự tồn tại** của lỗi, **KHÔNG thể chứng minh phần mềm hoàn toàn không có lỗi**!",
                "**Chất lượng phần mềm do khâu thiết kế quyết định là chủ yếu**, không phải khâu kiểm thử; kiểm thử độc lập (người test khác người code) phát hiện lỗi khách quan hơn (slide C9.1 tr. 14).",
                "Kiểm thử hộp trắng (*White-box / Glass-box / Structural Testing*) nhìn vào **cấu trúc mã nguồn bên trong**, thực hiện chủ yếu ở mức **Unit Test** và **Integration Test** (slide C9.2 tr. 6)."
            ],
            "definitions": [
                {
                    "term": "Verification vs Validation (Boehm — C9.1 tr. 8)",
                    "definition": "• **Verification (Xác minh):** *'Are we building the product right?'* — Kiểm tra sản phẩm tuân thủ **đặc tả/tiêu chuẩn kỹ thuật** đầu vào của pha.\n• **Validation (Thẩm định):** *'Are we building the right product?'* — Kiểm tra sản phẩm đáp ứng **nhu cầu thực tế của khách hàng/người dùng**."
                },
                {
                    "term": "Error → Fault → Failure",
                    "definition": "• **Error (Mistake):** sai lầm của **con người** (lập trình viên hiểu nhầm/gõ sai).\n• **Fault (Defect / Bug):** khiếm khuyết **nằm trong mã nguồn/tài liệu** do Error tạo ra.\n• **Failure (Sự cố):** hành vi sai lệch **quan sát được khi chạy** phần mềm do kích hoạt Fault."
                },
                {
                    "term": "Stub vs Driver (Integration Testing)",
                    "definition": "• **Stub (cuống/mô-đun giả cấp dưới):** dùng trong tích hợp **Top-down**, thay thế các mô-đun con **chưa viết** được gọi bởi mô-đun cha.\n• **Driver (mô-đun điều khiển giả cấp trên):** dùng trong tích hợp **Bottom-up**, giả lập mô-đun cha để **gọi & truyền dữ liệu test** xuống mô-đun con."
                },
                {
                    "term": "Kiểm thử hồi quy (Regression Testing)",
                    "definition": "Chạy lại các test case trước đó **sau khi sửa lỗi, thay đổi yêu cầu hoặc refactoring** để đảm bảo thay đổi mới **không phá hỏng** các chức năng cũ vốn đang chạy đúng."
                },
                {
                    "term": "Alpha Testing vs Beta Testing",
                    "definition": "• **Alpha:** kiểm thử chấp nhận thực hiện bởi người dùng/tester **tại môi trường của nhà phát triển** (có giám sát, kiểm soát).\n• **Beta:** phát hành thử cho **người dùng thật tại môi trường thực tế của khách hàng** (không có nhà phát triển đứng cạnh giám sát)."
                },
                {
                    "term": "Đồ thị luồng điều khiển (CFG — Control Flow Graph)",
                    "definition": "Đồ thị có hướng gồm **đỉnh (*nodes*, $N$)** đại diện cho câu lệnh/khối lệnh/điểm quyết định và **cạnh (*edges*, $E$)** đại diện cho luồng chuyển điều khiển."
                },
                {
                    "term": "3 tiêu chí bao phủ hộp trắng (C9.2–C9.3)",
                    "definition": "• **Bao phủ lệnh (Statement / C0):** mọi **đỉnh** (câu lệnh) thực thi $\\ge 1$ lần.\n• **Bao phủ nhánh (Branch / Decision / C1):** mọi **cạnh** (cả nhánh `True` và `False` của mỗi điểm quyết định) thực thi $\\ge 1$ lần.\n• **Bao phủ đường dẫn (Path):** duyệt tất cả (hoặc tập cơ sở) đường đi từ nút bắt đầu đến kết thúc."
                }
            ],
            "keyPoints": [
                "**Quan hệ bao hàm độ mạnh:** `Bao phủ đường dẫn (Path)` $\\supseteq$ `Bao phủ nhánh (Branch / C1)` $\\supseteq$ `Bao phủ lệnh (Statement / C0)`! Đạt 100% bao phủ nhánh **tự động** đạt 100% bao phủ lệnh, nhưng **ngược lại KHÔNG đúng** (ví dụ câu `if (x > 0) y = 1;` không có `else`: 1 test `x = 1` phủ 100% **lệnh** nhưng mới phủ 50% **nhánh** vì bỏ sót nhánh `False`!).",
                "**Bùng nổ tổ hợp đường dẫn (Slide C9.2 tr. 11):** $k$ lệnh `if` nối tiếp độc lập tạo ra tối đa **$2^k$ đường dẫn** (vd. $k = 10 \\Rightarrow 2^{10} = 1024$ đường dẫn; nếu có vòng lặp không giới hạn $\\Rightarrow$ vô hạn đường dẫn!).",
                "Độ phức tạp **Cyclomatic $V(G)$** cho biết **cận trên số đường dẫn độc lập tuyến tính** (cần thiết cho *Basis Path Testing*) và là **thước đo độ phức tạp logic** của hàm ($V(G) \\le 10$ là dễ bảo trì).",
                "**QA vs QC:** **QA** (*Quality Assurance*) hướng **quy trình** và **phòng ngừa** lỗi (*proactive*); **QC** (*Quality Control*, gồm Testing) hướng **sản phẩm** và **phát hiện** lỗi (*reactive*).",
                "**Testing vs Debugging:** **Testing** nhằm *phát hiện* sự tồn tại của lỗi (có thể làm bởi tester độc lập); **Debugging** nhằm *định vị nguyên nhân gốc và sửa lỗi* trong mã (làm bởi developer).",
                "Trong slide `C9.7` tr. 13: **Quản lý cấu hình phần mềm (SCM) là bắt buộc** trong quy trình SQA để kiểm soát phiên bản mã, môi trường và kết quả kiểm thử."
            ],
            "formulas": [
                {
                    "name": "Độ phức tạp Cyclomatic (McCabe)",
                    "latex": "V(G) = E - N + 2 = P + 1 = R",
                    "variables": [
                        { "symbol": "E", "meaning": "Số cạnh (*edges*) của đồ thị CFG (1 thành phần liên thông)" },
                        { "symbol": "N", "meaning": "Số đỉnh (*nodes*) của đồ thị CFG" },
                        { "symbol": "P", "meaning": "Số đỉnh quyết định (*predicate nodes*, bậc ra $= 2$; chú ý `if (A && B)` có 2 điều kiện đơn khi tách nhánh!)" },
                        { "symbol": "R", "meaning": "Số miền (*regions*) của đồ thị phẳng CFG (tính cả miền vô hạn bên ngoài!)" }
                    ],
                    "conditions": "Áp dụng cho đồ thị 1 điểm vào, 1 điểm ra liên thông. Nếu điều kiện phức `A && B` hoặc `A || B` được vẽ thành 1 nút duy nhất, $P_{\\text{nút}} + 1$ nhỏ hơn khi tách từng điều kiện đơn."
                },
                {
                    "name": "Số đường dẫn tối đa với $k$ lệnh rẽ nhánh nối tiếp (Slide C9.2 tr. 11)",
                    "latex": "N_{\\text{paths}} = 2^k",
                    "variables": [
                        { "symbol": "k", "meaning": "Số lệnh `if` độc lập đặt nối tiếp nhau" }
                    ],
                    "conditions": "Ví dụ slide C9.2 tr. 11: $k = 10 \\Rightarrow 2^{10} = 1024$ test case nếu phủ toàn bộ đường dẫn."
                },
                {
                    "name": "Tỷ lệ bao phủ câu lệnh & bao phủ nhánh",
                    "latex": "\\text{Cov}_{\\text{stmt}} = \\frac{S_{\\text{exec}}}{S_{\\text{total}}} \\times 100\\%,\\qquad \\text{Cov}_{\\text{branch}} = \\frac{B_{\\text{exec}}}{B_{\\text{total}}} \\times 100\\%",
                    "variables": [
                        { "symbol": "S_{\\text{exec}}, S_{\\text{total}}", "meaning": "Số câu lệnh đã thực thi / tổng số câu lệnh thực thi được" },
                        { "symbol": "B_{\\text{exec}}, B_{\\text{total}}", "meaning": "Số nhánh quyết định (`True`/`False`) đã đi qua / tổng số nhánh" }
                    ]
                }
            ],
            "examples": [
                {
                    "title": "Hàm `if` khuyết `else`: 100% Statement ≠ 100% Branch",
                    "context": "Cho đoạn mã: `if (x > 0) { x = x * 2; } return x;`",
                    "analysis": "• Chỉ cần **1 test case** `x = 3` là đi qua mọi câu lệnh → $\\text{Cov}_{\\text{stmt}} = 100\\%$, nhưng nhánh `False` của `x > 0` chưa chạy → $\\text{Cov}_{\\text{branch}} = 50\\%$.\n• Để đạt **100% bao phủ nhánh**, cần **2 test case**: `x = 3` (True) và `x = -1` (False).",
                    "takeaway": "Luôn kiểm tra nhánh `False` ẩn của câu lệnh `if` không có `else`!"
                }
            ],
            "workedCalculations": [
                {
                    "title": "Ví dụ 1 — Hàm `giamgia(thanh_vien, ma_km)` (Slide C9.4 tr. 10–15)",
                    "problem": "Cho `int giamgia(bool thanh_vien, bool ma_km) { int kq; if (thanh_vien) kq = 10; else kq = 7; if (ma_km) kq += 5; else kq += 3; return kq; }`. So sánh số test case tối thiểu cho phủ lệnh, phủ nhánh và phủ đường dẫn.",
                    "steps": [
                        "Có 2 lệnh `if-else` nối tiếp độc lập ($k = 2$).",
                        "**Bao phủ lệnh (C0) & Bao phủ nhánh (C1):** chỉ cần **2 test case** đối lập nhau để đi qua cả 4 nhánh (`kq=10`, `kq=7`, `kq+=5`, `kq+=3`): `TC1 = <T, T> → 15` và `TC2 = <F, F> → 10` (đã phủ 100% đỉnh và 100% cạnh!).",
                        "**Bao phủ đường dẫn (Path):** cần $2^2 = \\mathbf{4}$ test case: `<T, T> → 15`, `<T, F> → 13`, `<F, T> → 12`, `<F, F> → 10`."
                    ],
                    "result": "Phủ lệnh: **2 TC** | Phủ nhánh: **2 TC** | Phủ đường dẫn: **4 TC** (khớp slide C9.3 tr. 17–20 & C9.4 tr. 15; đã kiểm chứng Python)."
                },
                {
                    "title": "Ví dụ 2 — Hàm `kq(qt, ck)` & `foo(a, b)` (Slide C9.4 tr. 18–22 & C9.2 tr. 12–14)",
                    "problem": "(a) Cho `bool kq(float qt, float ck)`: nếu `qt*0.3 + ck*0.7 < 4` trả `false`; ngược lại nếu `qt < 3 || ck < 3` trả `false`; ngược lại trả `true`. Thiết kế bộ test case phủ nhánh. (b) Tính $V(G)$ cho `foo(a, b)` (CFG 7 đỉnh, 9 cạnh, 3 nút quyết định `a==0`, `b<5`, `b<0` — slide C9.2 tr. 14).",
                    "steps": [
                        "(a) Nhánh 1 (`(qt*0.3+ck*0.7) < 4` = **True**): chọn `TC1 = <2, 3>` $\\Rightarrow 2(0.3)+3(0.7) = 2.7 < 4 \\Rightarrow \\texttt{false}$.",
                        "(a) Nhánh 2 (điều kiện 1 **False**, `qt<3 || ck<3` = **True**): chọn `TC2 = <2, 8>` (đúng slide C9.4 tr. 22!) $\\Rightarrow 2(0.3)+8(0.7) = 6.2 \\ge 4$, nhưng `qt = 2 < 3` $\\Rightarrow \\texttt{false}$.",
                        "(a) Nhánh 3 (cả hai **False**): chọn `TC3 = <7, 6>` $\\Rightarrow 7(0.3)+6(0.7) = 6.3 \\ge 4$, `qt, ck >= 3` $\\Rightarrow \\texttt{true}$.",
                        "(b) Với `foo(a, b)` (`N=7, E=9, P=3`): $V(G) = E - N + 2 = 9 - 7 + 2 = 4$; kiểm tra chéo: $P + 1 = 3 + 1 = 4$ (khớp đúng 4 đường dẫn trên slide C9.2 tr. 14: `1-2-3-5-7`, `1-2-3-6-7`, `1-2-4-5-7`, `1-2-4-6-7`!)."
                    ],
                    "result": "(a) **3 test case** (`<2,3>→false`, `<2,8>→false`, `<7,6>→true`); (b) **$V(G) = 4$**."
                }
            ],
            "comparisonTables": [
                {
                    "title": "4 Cấp độ kiểm thử theo Mô hình chữ V (Slide C9.1 tr. 8)",
                    "headers": ["Cấp độ kiểm thử", "Đối tượng kiểm thử", "Đối chiếu với pha", "Người thực hiện chính", "Kỹ thuật chủ yếu"],
                    "rows": [
                        ["1. Unit Testing (Đơn vị)", "Hàm, phương thức, lớp đơn lẻ", "Lập trình / Thiết kế chi tiết", "Lập trình viên (Dev)", "White-box (JUnit, Pytest, Vitest)"],
                        ["2. Integration Testing (Tích hợp)", "Giao tiếp/API giữa các mô-đun", "Thiết kế kiến trúc / chi tiết", "Dev / Tester", "Top-down (**Stub**), Bottom-up (**Driver**), Sandwich, Big-Bang"],
                        ["3. System Testing (Hệ thống)", "Toàn bộ hệ thống hoàn chỉnh (FR + NFR)", "Đặc tả yêu cầu (SRS)", "Đội kiểm thử độc lập (QA/QC)", "Black-box, hiệu năng, bảo mật, tải"],
                        ["4. Acceptance Testing (Chấp nhận)", "Mức đáp ứng nghiệp vụ & nhu cầu thực", "Yêu cầu người dùng", "Khách hàng / Người dùng cuối", "**Alpha** (tại hãng) & **Beta** (tại khách hàng)"]
                    ]
                },
                {
                    "title": "Verification vs Validation & QA vs QC & Testing vs Debugging",
                    "headers": ["Cặp khái niệm", "Vế trái", "Vế phải"],
                    "rows": [
                        ["Verification vs Validation", "Đúng **quy cách/đặc tả** (*building the product right*) — review, inspection, unit test", "Đúng **nhu cầu người dùng** (*building the right product*) — acceptance/beta test"],
                        ["Static vs Dynamic Testing", "**Không chạy code** (review, walkthrough, inspection, static analysis)", "**Thực thi code** với dữ liệu đầu vào (unit, integration, system test)"],
                        ["QA vs QC", "Hướng **quy trình**, **phòng ngừa** lỗi (*proactive*)", "Hướng **sản phẩm**, **phát hiện** lỗi (*reactive*)"],
                        ["Testing vs Debugging", "**Phát hiện** lỗi (bắt đầu từ điều kiện đã biết)", "**Tìm nguyên nhân gốc & sửa** lỗi (không đoán trước thời gian)"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m61-p192-01",
                    "Đồ thị luồng điều khiển (CFG) xác định nút điều kiện kiểm tra",
                    "Sơ đồ CFG trong quiz `BL-IT4082` Chương 9 (`it3180-mat-061`, tr. 192).",
                    kind="CHART"
                ),
                figref(
                    "it3180-fig-m61-p193-01",
                    "Đồ thị luồng điều khiển của hàm xét đạt môn kq(qt, ck)",
                    "CFG cho nhánh `(qt * 0.3 + ck * 0.7) < 4` khớp slide C9.4 tr. 18 (`it3180-mat-061`, tr. 193).",
                    kind="CHART"
                )
            ],
            "commonMistakes": [
                "Quên cộng **miền vô hạn bên ngoài** khi đếm số miền $R$ trong $V(G) = R$.",
                "Đảo ngược **Stub** (dùng cho *Top-down*, giả lập con) và **Driver** (dùng cho *Bottom-up*, giả lập cha)!",
                "Quên rằng trong hàm `kq(qt, ck)`, nếu viết test cho nhánh `qt < 3 || ck < 3` (True) mà chọn `qt = 1, ck = 2` thì bị **chặn ngay ở `if` đầu tiên** (`1.7 < 4`) — KHÔNG đi tới `if` thứ hai! Phải chọn vd. `qt = 2, ck = 8` (`6.2 >= 4`)!"
            ],
            "mcqTraps": [
                "**Siêu bẫy `20191 Đề 1`:** Kiểm thử từng mô-đun/hàm riêng lẻ là **Kiểm thử đơn vị (*Unit Testing*)**, KHÔNG phải *Integration Testing*.",
                "**Bẫy Big-Bang Integration:** ghép toàn bộ mô-đun một lúc → khó cô lập vị trí lỗi (tránh chọn 'dễ định vị lỗi'!).",
                "**Bẫy multi-select CFG (`061` tr. 192):** Khi đề hỏi *'Các node nào là điểm điều kiện?'*, chỉ chọn **nút có $\\ge 2$ cạnh đi ra** (bỏ qua nút nhập, nút gán, nút return!)."
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-044", 6, "C9.1: Định nghĩa chất lượng IEEE"),
                sref("it3180-mat-044", 8, "C9.1: Mô hình chữ V — Verification vs Validation"),
                sref("it3180-mat-044", 14, "C9.1: Nguyên tắc kiểm thử phần mềm"),
                sref("it3180-mat-045", 11, "C9.2: Kiểm thử luồng điều khiển & 2^10 đường dẫn"),
                sref("it3180-mat-045", 14, "C9.2: Ví dụ CFG foo(a, b)"),
                sref("it3180-mat-046", 5, "C9.3: Bao phủ lệnh & bao phủ nhánh"),
                sref("it3180-mat-046", 17, "C9.3: So sánh các tiêu chí bao phủ"),
                sref("it3180-mat-047", 10, "C9.4: Bài tập giamgia(thanh_vien, ma_km)"),
                sref("it3180-mat-047", 18, "C9.4: Bài tập kq(qt, ck)"),
                sref("it3180-mat-050", 13, "C9.7: Quy trình SQA & vai trò SCM"),
                sref("it3180-mat-058", 5, "Pr11: Thực hành kiểm thử P1")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-09", "topicId": "it3180-tp-whitebox-testing" },
            "estimatedMinutes": 50,
            "contentVersion": "1.0.0"
        },

        # ==================== LESSON 16 (C9 - Black-box Testing & Maintenance) ====================
        {
            "id": "it3180-les-16-blackbox-maintenance",
            "subjectId": "it3180",
            "chapterId": "it3180-ch-09",
            "topicId": "it3180-tp-blackbox-testing",
            "order": 16,
            "title": "Kiểm thử hộp đen (EP, BVA) & Bảo trì phần mềm",
            "summary": "Hoàn tất Chương 9 (`C9.5`, `C9.6`, `C9.8`, `Pr12`): thiết kế ca kiểm thử hộp đen không nhìn mã nguồn qua **Phân lớp tương đương (Equivalence Partitioning)**, **Phân tích giá trị biên (BVA — 4n+1 / 6n+1)** và **Bảng quyết định** (giải chi tiết bài mật khẩu 6–10 ký tự, vé xe buýt 5:00–22:00 và điểm Toán–Vật lý trên slide!), cùng **4 hình thái bảo trì phần mềm** & quy trình bảo trì.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt mục tiêu, ưu/nhược điểm của kiểm thử hộp đen (*Black-box*) so với kiểm thử hộp trắng (*White-box*).",
                "Phân hoạch chính xác các **lớp tương đương hợp lệ và không hợp lệ** cho cả bài toán 1 biến và 2 biến (vd. mật khẩu `6–10`, vé xe buýt, bảo hiểm, Toán–Lý).",
                "Áp dụng công thức **Phân tích giá trị biên (BVA)**: chuẩn $4n + 1$ và mạnh/vững chắc (*Robust*) $6n + 1$.",
                "Phân loại chính xác **4 hình thái bảo trì** trên slide C9.8 tr. 7–10: Khắc phục (*Corrective*), Thích nghi (*Adaptive*), Hoàn thiện (*Perfective*), Phòng ngừa (*Preventive*)."
            ],
            "foundations": [
                "Kiểm thử hộp đen (*Black-box / Specification-based / Functional Testing*) coi phần mềm như chiếc hộp kín: **chỉ dựa vào đặc tả đầu vào – đầu ra**, không quan tâm cấu trúc mã nguồn bên trong; dùng chủ yếu ở **System Testing** và **Acceptance Testing** (C9.5 tr. 5–8).",
                "Bảo trì phần mềm (*Software Maintenance*) bắt đầu sau khi bàn giao sản phẩm và thường chiếm **60%–80% tổng chi phí vòng đời**, chủ yếu do **yêu cầu mới / hoàn thiện (*Perfective*)** chứ không chỉ do sửa lỗi (*Corrective*)!"
            ],
            "definitions": [
                {
                    "term": "Phân lớp tương đương (Equivalence Partitioning — EP)",
                    "definition": "Chia miền dữ liệu (đầu vào hoặc đầu ra) thành các **lớp rời nhau** sao cho mọi giá trị trong cùng một lớp được kỳ vọng gây ra **hành vi tương đương** của hệ thống — chỉ cần chọn **1 giá trị đại diện** cho mỗi lớp (slide C9.5 tr. 10)."
                },
                {
                    "term": "Phân tích giá trị biên (Boundary Value Analysis — BVA)",
                    "definition": "Kỹ thuật bổ trợ EP tập trung kiểm thử **tại và ngay sát các ranh giới** của phân lớp tương đương (`min-`, `min`, `min+`, `nom`, `max-`, `max`, `max+`), vì lỗi lập trình (`<` nhầm `<=`, *off-by-one*) xuất hiện **dày đặc nhất ở biên**!"
                },
                {
                    "term": "Bảng quyết định (Decision Table)",
                    "definition": "Kỹ thuật hộp đen mô tả các **tổ hợp điều kiện phức tạp** và hành động tương ứng (với $k$ điều kiện nhị phân có tối đa $2^k$ luật/cột)."
                },
                {
                    "term": "Bảo trì khắc phục (Corrective Maintenance — C9.8 tr. 7)",
                    "definition": "Sửa chữa các **lỗi/khiếm khuyết** được phát hiện sau khi phần mềm đi vào vận hành."
                },
                {
                    "term": "Bảo trì thích nghi (Adaptive Maintenance — C9.8 tr. 8)",
                    "definition": "Điều chỉnh phần mềm để hoạt động đúng khi **môi trường bên ngoài thay đổi** (nâng cấp hệ điều hành, phần cứng, phiên bản CSDL, trình duyệt, quy định pháp luật mới)."
                },
                {
                    "term": "Bảo trì hoàn thiện (Perfective Maintenance — C9.8 tr. 9)",
                    "definition": "Cải tiến, **bổ sung tính năng mới theo yêu cầu người dùng** hoặc **nâng cao hiệu năng / khả năng dùng được** (chiếm tỷ trọng **lớn nhất**, thường $> 50\\%$ chi phí bảo trì!)."
                },
                {
                    "term": "Bảo trì phòng ngừa (Preventive Maintenance — C9.8 tr. 10)",
                    "definition": "Chỉnh sửa, tái cấu trúc mã/thiết kế để **dễ mở rộng, giảm nguy cơ phát sinh lỗi và giảm chi phí bảo trì trong tương lai** (vd. refactoring, cập nhật tài liệu, xóa mã cũ rủi ro)."
                }
            ],
            "keyPoints": [
                "**Nguyên tắc vàng của EP (C9.5 tr. 10–20):** Giảm mạnh số ca kiểm thử mà vẫn đảm bảo mọi miền dữ liệu đều được kiểm tra; **KHÔNG gộp nhiều giá trị không hợp lệ vào cùng 1 test case** (vì 1 lỗi vào trước có thể che khuất không test được lỗi còn lại!).",
                "Nếu đề có $m$ lớp hợp lệ và $k$ lớp không hợp lệ (1 biến): cần tối thiểu **$m + k$ test case** (mỗi lớp ít nhất 1 đại diện).",
                "Trong **slide C9.8 tr. 13**, quy trình bảo trì gồm 2 loại thao tác: **Loại 1 — Tu chỉnh cái đã có**, **Loại 2 — Thêm cái mới**.",
                "Sau **MỌI** thay đổi bảo trì, bắt buộc cập nhật **tài liệu liên quan**, kiểm soát qua **SCM** và chạy **kiểm thử hồi quy (Regression Testing)**.",
                "**Tái kỹ nghệ (Software Reengineering):** phân tích (*reverse engineering*), tái cấu trúc và xây dựng lại (*forward engineering*) hệ thống cũ (*legacy system*) để dễ bảo trì hơn mà vẫn giữ chức năng cốt lõi."
            ],
            "formulas": [
                {
                    "name": "Số ca kiểm thử Phân tích giá trị biên (BVA) cho $n$ biến độc lập",
                    "latex": "T_{\\text{BVA}} = 4n + 1,\\qquad T_{\\text{Robust}} = 6n + 1",
                    "variables": [
                        { "symbol": "n", "meaning": "Số biến đầu vào độc lập có miền $[\\min_i, \\max_i]$" },
                        { "symbol": "T_{\\text{BVA}}", "meaning": "BVA chuẩn: giữ $n-1$ biến ở mức `nom`, biến còn lại thử `min, min+, max-, max` + 1 ca tất cả `nom`" },
                        { "symbol": "T_{\\text{Robust}}", "meaning": "Robust BVA: bổ sung thêm 2 giá trị **ngoài biên** `min-, max+` cho mỗi biến" }
                    ],
                    "conditions": "Giả định *single-fault* (chỉ 1 biến lệch khỏi `nom` mỗi ca). Dạng *Worst-case*: $5^n$ (chuẩn) và $7^n$ (robust)."
                }
            ],
            "examples": [
                {
                    "title": "Phân lớp tương đương mật khẩu `6–10` ký tự (Slide C9.5 tr. 14)",
                    "context": "Trường mật khẩu chấp nhận độ dài từ $6$ đến $10$ ký tự (kiểu số nguyên $\\ge 0$).",
                    "analysis": "• **3 phân lớp:** Lớp không hợp lệ 1 (`0–5` ký tự, vd. `3`) → Từ chối; Lớp hợp lệ (`6–10` ký tự, vd. `8`) → Chấp nhận; Lớp không hợp lệ 2 (`\\ge 11` ký tự, vd. `12`) → Từ chối.\n• Nếu kết hợp **Robust BVA** ($n=1 \\Rightarrow 6(1)+1 = 7$ giá trị): **`5, 6, 7, 8, 9, 10, 11`** (giá trị biên `5, 6, 10, 11` bắt lỗi `<` vs `<=`!).",
                    "takeaway": "EP chia miền; BVA đánh thẳng vào mép ranh giới giữa hai miền!"
                },
                {
                    "title": "Bài toán vé xe buýt `5:00–22:00` (Slide C9.6 tr. 9)",
                    "context": "Xe buýt chạy `5:00–22:00`. Vé thường vào giờ cao điểm `5:00–9:30` và `16:00–19:30`. Vé tiết kiệm sau `9:30` đến trước `16:00` và sau `19:30` đến `22:00`.",
                    "analysis": "Các phân lớp tương đương theo thời gian trong ngày: **Không hợp lệ** (`0:00–4:59`, `22:01–23:59`), **Vé thường** (`[5:00, 9:30]`, `[16:00, 19:30]`), **Vé tiết kiệm** (`(9:30, 16:00)`, `(19:30, 22:00]`). Chú ý kiểm tra chính xác biên `9:30`, `9:31`, `15:59`, `16:00`, `19:30`, `19:31`!",
                    "takeaway": "Đọc kỹ từ *'từ... đến'* (ngoặc vuông `[]`) vs *'sau... đến trước'* (ngoặc tròn `()`)."
                }
            ],
            "workedCalculations": [
                {
                    "title": "Bài toán 2 biến — Xét đạt kỳ thi Toán & Vật lý (Slide C9.6 tr. 13–14 & `m61-p201-01`)",
                    "problem": "Đầu vào: điểm Toán ($M$) và Vật lý ($P$) trong $[0, 100]$. Sinh viên **Đạt** nếu: (1) $M \\ge 70$ **và** $P \\ge 70$, **và** (2) $(M + P)/2 \\ge 80$. Phân chia miền tương đương hợp lệ và chọn test case đại diện (cùng BVA cho $n=2$).",
                    "steps": [
                        "Các đường ranh giới trong $[0, 100]^2$: $M = 70$, $P = 70$, $M = 100$, $P = 100$ và đường chéo $M + P = 160$.",
                        "**Miền Đạt (Pass):** ngũ giác giới hạn bởi $M \\in [70,100],\\; P \\in [70,100],\\; M+P \\ge 160$ → đại diện `(85, 85)` ($TB=85$) và điểm biên `(70, 90)` ($TB=80 \\Rightarrow$ Đạt!).",
                        "**Miền Không đạt — tam giác sát biên:** $M \\ge 70, P \\ge 70$ nhưng $M+P < 160$ → đại diện `(72, 75)` ($TB = 73.5 < 80 \\Rightarrow$ Không đạt).",
                        "**Miền Không đạt — dưới điểm sàn:** $M < 70$ (vd. `(65, 98)`: chú ý $TB = 81.5 \\ge 80$ nhưng **vẫn trượt** vì $M < 70$!), $P < 70$ (vd. `(95, 65)`), cả hai $< 70$ (vd. `(50, 50)`).",
                        "**Miền ngoài hợp lệ (Invalid):** $M < 0$, $M > 100$, $P < 0$, $P > 100$ (mỗi lần chỉ cho **1 biến** ra ngoài miền!).",
                        "Số test case **BVA độc lập** cho 2 biến ($n=2$): chuẩn $4(2)+1 = 9$ TC; mạnh (*Robust*) $6(2)+1 = 13$ TC."
                    ],
                    "result": "Khớp trọn vẹn đồ thị miền Toán–Lý trên slide C9.6 tr. 14 & hình `it3180-fig-m61-p201-01`; BVA $n=2$: **$9$ (chuẩn) / $13$ (robust)**.",
                    "note": "Đừng bỏ sót ca `(65, 98)` — bẫy cực hay kiểm tra xem code có quên điều kiện sàn `>= 70` không!"
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Kiểm thử Hộp trắng (White-box) vs Hộp đen (Black-box)",
                    "headers": ["Tiêu chí", "Kiểm thử hộp trắng (White-box)", "Kiểm thử hộp đen (Black-box)"],
                    "rows": [
                        ["Cần xem mã nguồn?", "**Có** (biết rõ cấu trúc, nhánh, vòng lặp)", "**Không** (chỉ dựa vào đặc tả SRS / I/O)"],
                        ["Tên gọi khác", "Glass-box, Clear-box, Structural", "Functional, Specification-based, Behavioral"],
                        ["Kỹ thuật tiêu biểu", "CFG, Cyclomatic, phủ lệnh/nhánh/điều kiện/đường dẫn", "Phân lớp tương đương (EP), Giá trị biên (BVA), bảng quyết định"],
                        ["Cấp độ thường dùng", "Unit Testing, Integration Testing", "System Testing, Acceptance Testing"],
                        ["Điểm mù chính", "Khó phát hiện **chức năng bị thiếu** so với SRS", "Khó phát hiện **mã chết / nhánh ẩn / cửa hậu**"]
                    ]
                },
                {
                    "title": "4 Hình thái Bảo trì phần mềm (Slide C9.8 tr. 7–10)",
                    "headers": ["Loại bảo trì", "Mục đích", "Ví dụ điển hình", "Tỷ trọng thực tế"],
                    "rows": [
                        ["**Corrective** (Khắc phục / Sửa lỗi)", "Sửa lỗi, khiếm khuyết phát sinh khi chạy", "Sửa bug tính sai thuế VAT, vá crash màn hình thanh toán", "~17–21%"],
                        ["**Adaptive** (Thích nghi)", "Thích ứng với thay đổi **môi trường ngoài**", "Nâng cấp để chạy trên iOS 19 / Windows 12 / PostgreSQL mới", "~18–25%"],
                        ["**Perfective** (Hoàn thiện)", "Thêm tính năng mới, **tối ưu hiệu năng/UI**", "Thêm thanh toán QR, tối ưu chỉ mục truy vấn cho nhanh hơn", "**~50–65% (lớn nhất!)**"],
                        ["**Preventive** (Phòng ngừa)", "Cải thiện khả năng bảo trì, tránh lỗi **tương lai**", "Refactoring module cũ, cập nhật tài liệu, xử lý lỗi năm 2038", "~4–5%"]
                    ]
                }
            ],
            "diagrams": [
                figref(
                    "it3180-fig-m61-p201-01",
                    "Biểu đồ phân miền tương đương bài toán điểm Toán và Vật lý",
                    "Sơ đồ 2 chiều phân lớp tương đương điểm Toán & Vật lý từ quiz Chương 9 (`it3180-mat-061`, tr. 201).",
                    kind="CHART"
                )
            ],
            "commonMistakes": [
                "Nghĩ bảo trì **Corrective (sửa lỗi)** chiếm chi phí lớn nhất (SAI — **Perfective (hoàn thiện/thêm yêu cầu mới)** chiếm tỷ trọng lớn nhất!).",
                "Nhầm **Adaptive** (đổi để chạy trên **OS/phần cứng/CSDL mới**) với **Perfective** (cải thiện hiệu năng / thêm tính năng người dùng muốn).",
                "Gộp 2 đầu vào sai vào 1 test case EP duy nhất (vd. `M = -5, P = 120` — làm lỗi `M` che lỗi `P`!)."
            ],
            "mcqTraps": [
                "Đề hỏi *'Chuyển hệ thống từ MySQL sang PostgreSQL / nâng cấp lên Windows mới là loại bảo trì nào?'* → **Adaptive (thích nghi)**.",
                "Đề hỏi *'Tối ưu truy vấn dữ liệu để tăng tốc độ phản hồi là loại bảo trì nào?'* → **Perfective (hoàn thiện)** (khớp đúng slide C9.8 tr. 9: *'muốn nâng cao hiệu suất nên cải tiến phương thức truy cập'*!).",
                "Đề hỏi *'Refactoring mã nguồn cũ nhằm giảm rủi ro lỗi và dễ mở rộng về sau?'* → **Preventive (phòng ngừa)**.",
                "Kiểm thử hộp đen **không thể** thay thế hoàn toàn hộp trắng và ngược lại — hai kỹ thuật **bổ trợ** cho nhau!"
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref("it3180-mat-048", 5, "C9.5: Khái niệm kiểm thử hộp đen"),
                sref("it3180-mat-048", 10, "C9.5: Kỹ thuật phân lớp tương đương (EP)"),
                sref("it3180-mat-048", 14, "C9.5: Ví dụ mật khẩu 6–10 ký tự"),
                sref("it3180-mat-048", 18, "C9.5: Ví dụ hồ sơ bảo hiểm (Nam 80 / Nữ 85)"),
                sref("it3180-mat-049", 9, "C9.6: Bài tập vé xe buýt 5:00–22:00"),
                sref("it3180-mat-049", 13, "C9.6: Bài tập điểm Toán & Vật lý"),
                sref("it3180-mat-051", 7, "C9.8: 4 hình thái bảo trì phần mềm"),
                sref("it3180-mat-051", 13, "C9.8: Quy trình & 2 loại thao tác bảo trì"),
                sref("it3180-mat-059", 5, "Pr12: Thực hành kiểm thử P2")
            ],
            "practiceTopicFilter": { "chapterId": "it3180-ch-09", "topicId": "it3180-tp-blackbox-testing" },
            "estimatedMinutes": 45,
            "contentVersion": "1.0.0"
        },
    ]


def build_cheatsheets() -> list[dict[str, Any]]:
    """Build 3 printable, high-density IT3180 exam cheat sheets."""
    return [
        # ---- SHEET 1: MASTER 9-CHAPTER FINAL EXAM CHEAT SHEET ----
        {
            "id": "it3180-cs-final",
            "subjectId": "it3180",
            "title": "Tổng ôn Cuối kỳ IT3180 — Toàn bộ 9 Chương (C1–C9)",
            "subtitle": "Bản in 2 cột mật độ cao theo đúng 59 slide BDP-ELearning HUST: định nghĩa chuẩn, bảng so sánh, công thức, quy trình và bẫy trắc nghiệm.",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 4,
            "updatedAt": UPDATED_DATE,
            "groups": [
                {
                    "id": "it3180-csg-c1",
                    "topicId": "it3180-tp-se-fundamentals",
                    "title": "Chương 1 — Tổng quan Công nghệ phần mềm",
                    "order": 1,
                    "entries": [
                        {
                            "id": "it3180-cse-c1-01",
                            "kind": "DEFINITION",
                            "title": "3 thành phần Phần mềm & Đặc trưng cốt lõi",
                            "body": "**Phần mềm** = Chương trình máy tính + Cấu trúc dữ liệu + Tài liệu liên quan.\n- **Không hao mòn vật lý** (*wear out*), nhưng **thoái hóa** (*deteriorate*) do thay đổi/vá lỗi tích lũy.\n- Được **phát triển** (kỹ nghệ), không phải chế tạo hàng loạt như phần cứng.\n- **Generic** (nhà SX kiểm soát SRS) vs **Customized** (khách hàng kiểm soát SRS).",
                            "sourceRef": sref("it3180-mat-003", 5, "C1.1 Software"),
                            "tags": ["c1", "software"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c1-02",
                            "kind": "TERM",
                            "title": "4 lớp CNPM & 3 pha tổng quát",
                            "body": "**4 lớp (từ nền → đỉnh):** `Quality Focus` (nền tảng) → `Process` → `Methods` → `Tools`.\n**3 pha:** (1) **Định nghĩa (*What*)** → (2) **Phát triển (*How*)** → (3) **Hỗ trợ (*Change* — bảo trì, tốn >60% chi phí)**.",
                            "sourceRef": sref("it3180-mat-004", 11, "C1.2 Software Engineering"),
                            "tags": ["c1", "4-layers", "3-phases"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c1-03",
                            "kind": "PITFALL",
                            "title": "Bẫy định nghĩa CNPM vs Phần mềm",
                            "body": "Đề hỏi *'Đâu KHÔNG phải định nghĩa của CNPM?'* → chọn câu chỉ nói *'tạo ra chương trình máy tính, dữ liệu và tài liệu liên quan'* (đó là định nghĩa **phần mềm**).",
                            "sourceRef": sref("it3180-mat-004", 5, "C1.2 Definitions"),
                            "tags": ["c1", "trap"]
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c2",
                    "topicId": "it3180-tp-process-models",
                    "title": "Chương 2 — Vòng đời & Mô hình phát triển phần mềm",
                    "order": 2,
                    "entries": [
                        {
                            "id": "it3180-cse-c2-01",
                            "kind": "COMPARISON",
                            "title": "Chọn nhanh Mô hình Quy trình theo từ khóa đề thi",
                            "body": "Đối chiếu 3 tiêu chí: độ ổn định yêu cầu, tốc độ giao bản lõi và mức rủi ro.",
                            "tableData": {
                                "headers": ["Mô hình", "Từ khóa nhận diện / Khi chọn", "Hạn chế chính"],
                                "rows": [
                                    ["Waterfall", "Yêu cầu **rõ, ổn định, ít đổi**; tuần tự", "Khó quay lui; thấy sản phẩm muộn"],
                                    ["V-Model", "Gắn mỗi pha dev ↔ 1 cấp độ test", "Vẫn cứng nhắc khi yêu cầu đổi"],
                                    ["Prototyping", "Yêu cầu **mơ hồ**, làm rõ UI với khách", "Throwaway (bỏ) vs Evolutionary (tiếp tục)"],
                                    ["Incremental", "Cần **sản phẩm lõi chạy sớm**, giao theo đợt", "Cần kiến trúc mở từ đầu"],
                                    ["RAD", "Nhanh **60–90 ngày**, tái sử dụng thành phần", "Dễ **thiếu tài liệu chi tiết**"],
                                    ["Spiral (Boehm)", "Dự án **lớn, hướng rủi ro** (*risk-driven*)", "Tốn kém, cần chuyên gia rủi ro"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-009", 6, "C2.3 Process Models"),
                            "tags": ["c2", "models"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c2-02",
                            "kind": "TIP",
                            "title": "Chi phí sửa lỗi & 6 đặc tính ISO/IEC 9126",
                            "body": "- Chi phí sửa lỗi tăng mạnh: **Yêu cầu < Thiết kế < Code < Test << Vận hành/Bảo trì**.\n- **ISO 9126 (6 đặc tính):** *Functionality, Reliability, Usability, Efficiency, Maintainability, Portability* (KHÔNG có 'chi phí thấp').\n- **Tài liệu chính (Pr01):** `SRS` (yêu cầu — What), `SDD` (thiết kế — How), `SPMP` (kế hoạch), `Test Plan`.",
                            "sourceRef": sref("it3180-mat-008", 10, "C2.2 ISO 9126"),
                            "tags": ["c2", "iso9126", "docs"]
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c3",
                    "topicId": "it3180-tp-scrum-framework",
                    "title": "Chương 3 — Phương pháp Agile & Scrum",
                    "order": 3,
                    "entries": [
                        {
                            "id": "it3180-cse-c3-01",
                            "kind": "DEFINITION",
                            "title": "4 Giá trị Agile Manifesto (2001)",
                            "body": "1. **Cá nhân & tương tác** > quy trình & công cụ\n2. **Phần mềm chạy được** > tài liệu đầy đủ *(thước đo tiến độ chính!)*\n3. **Cộng tác khách hàng** > đàm phán hợp đồng\n4. **Phản hồi với thay đổi** > bám sát kế hoạch\n*Lưu ý:* Vế phải **VẪN có giá trị** — Agile không cấm viết tài liệu hay lập kế hoạch!",
                            "sourceRef": sref("it3180-mat-012", 5, "C3.2 Agile Principles"),
                            "tags": ["c3", "agile"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c3-02",
                            "kind": "COMPARISON",
                            "title": "Khung Scrum 3–3–5 chuẩn (Slide C3.4)",
                            "body": "3 trụ cột: **Minh bạch – Thanh tra – Thích nghi**. Sprint cố định **1–4 tuần**.",
                            "tableData": {
                                "headers": ["Nhóm", "Thành phần & Trọng tâm"],
                                "rows": [
                                    ["3 Vai trò", "**PO** (1 người, tối đa giá trị, sở hữu Product Backlog, *duy nhất hủy Sprint*); **SM** (phục vụ, gỡ trở ngại, bảo vệ nhóm); **Dev Team** (3–9 người, tự tổ chức, sở hữu Sprint Backlog)"],
                                    ["3 Tạo tác", "**Product Backlog** (ưu tiên bởi PO); **Sprint Backlog** (Dev); **Increment** (đạt *Definition of Done*)"],
                                    ["5 Sự kiện", "**Sprint** (1–4w); **Planning** (≤8h); **Daily Scrum** (**15 phút**/ngày); **Review** (≤4h — **Sản phẩm**); **Retrospective** (≤3h — **Quy trình**)"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-014", 12, "C3.4 Scrum Process"),
                            "tags": ["c3", "scrum"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c3-03",
                            "kind": "TIP",
                            "title": "User Story (INVEST) & Burndown Chart",
                            "body": "- Mẫu: *Là một [vai trò], tôi muốn [chức năng] để [lợi ích]*; tiêu chí **INVEST**.\n- **Burndown Chart:** trục Y = **việc còn lại** (Story Points). Đường thực tế **trên** đường lý tưởng = **chậm tiến độ**; **dưới** = **vượt tiến độ**.",
                            "sourceRef": sref("it3180-mat-002", 5, "Pr02 Agile Board"),
                            "tags": ["c3", "burndown"]
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c4",
                    "topicId": "it3180-tp-project-planning",
                    "title": "Chương 4 — Quản lý dự án & Rủi ro",
                    "order": 4,
                    "entries": [
                        {
                            "id": "it3180-cse-c4-01",
                            "kind": "TERM",
                            "title": "5 nhóm quy trình PMBOK & WBS",
                            "body": "**5 nhóm:** Initiating → Planning → Executing → **Monitoring & Controlling** *(xuyên suốt, kiểm soát thay đổi & sai lệch)* → Closing.\n**WBS:** *Work Package* nằm ở **mức thấp nhất (Lowest level)**.",
                            "sourceRef": sref("it3180-mat-016", 12, "C4.2 PM Processes"),
                            "tags": ["c4", "pmbok", "wbs"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c4-02",
                            "kind": "FORMULA",
                            "title": "CPM (Đường găng) & PERT 3 điểm",
                            "body": "Đường găng (**Critical Path**) là đường **DÀI NHẤT** (tổng thời gian tối thiểu dự án), mọi nút trên đường găng có $\\text{Slack} = 0$. Đánh số ngày từ 1 (slide C4.3): $EF = ES + d - 1$; mốc từ 0: $EF = ES + d$.",
                            "latex": "\\text{Slack} = LS - ES = LF - EF, \\qquad t_E = \\frac{O + 4M + P}{6}",
                            "sourceRef": sref("it3180-mat-017", 23, "C4.3 CPM"),
                            "tags": ["c4", "cpm", "pert"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c4-03",
                            "kind": "FORMULA",
                            "title": "Mức phơi nhiễm rủi ro & 4 kiểu ứng phó",
                            "body": "**Quy trình 5 bước:** Lập KH → Xác định → Phân tích → Lập KH ứng phó → Giám sát.\n**4 ứng phó (C4.4 tr. 17–18):** **Avoid** (bỏ/đổi yêu cầu, dùng công nghệ quen), **Transfer** (mua sẵn, thuê ngoài, bảo hiểm), **Mitigate** (đào tạo, prototype để giảm $P/I$), **Accept** (lập quỹ dự phòng).",
                            "latex": "RE = P \\times I",
                            "sourceRef": sref("it3180-mat-018", 17, "C4.4 Risk Response"),
                            "tags": ["c4", "risk"],
                            "highYield": True
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c5",
                    "topicId": "it3180-tp-version-control",
                    "title": "Chương 5 — Quản lý cấu hình (SCM) & Git",
                    "order": 5,
                    "entries": [
                        {
                            "id": "it3180-cse-c5-01",
                            "kind": "DEFINITION",
                            "title": "SCI, Baseline, CCB & 4 hoạt động SCM",
                            "body": "- **SCI:** mã nguồn + tài liệu SRS/SDD + test + script build (không chỉ code!).\n- **Baseline:** mốc đã rà soát & phê duyệt chính thức; đổi phải qua **CCB**.\n- **4 nhiệm vụ:** Nhận diện → Kiểm soát thay đổi/phiên bản → Báo cáo trạng thái → Kiểm toán cấu hình.\n- **Revision** (tuần tự theo thời gian) vs **Variant** (song song nhiều môi trường).",
                            "sourceRef": sref("it3180-mat-019", 16, "C5.1 SCM Concepts"),
                            "tags": ["c5", "scm", "baseline"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c5-02",
                            "kind": "FORMULA",
                            "title": "SemVer, CVCS vs DVCS & CI/CD",
                            "body": "- **MAJOR:** thay đổi lớn **mất tương thích ngược**; **MINOR:** thêm tính năng **tương thích ngược**; **PATCH:** sửa lỗi (nhớ reset số bên phải về 0!).\n- **DVCS (Git):** mỗi máy có toàn bộ lịch sử, làm offline, không SPOF (vs **CVCS/SVN** server trung tâm).\n- **CI/CD:** tự động hóa tích hợp, kiểm thử và triển khai.",
                            "latex": "\\text{MAJOR}.\\text{MINOR}.\\text{PATCH}",
                            "sourceRef": sref("it3180-mat-021", 22, "C5.3 Versioning"),
                            "tags": ["c5", "semver", "git"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c5-03",
                            "kind": "TIP",
                            "title": "Lệnh Git thiết yếu & `.gitignore`",
                            "body": "`Working` $\\xrightarrow{\\texttt{git add}}$ `Staging` $\\xrightarrow{\\texttt{git commit}}$ `Local Repo` $\\xrightarrow{\\texttt{git push}}$ `Remote`.",
                            "codeBlock": {
                                "language": "bash",
                                "code": "git status        # xem untracked/modified/staged\ngit log -p        # lịch sử commit KÈM diff chi tiết\ngit fetch         # tải remote về, KHÔNG tự merge\ngit pull          # = git fetch + git merge\n# .gitignore: khai báo file/thư mục KHÔNG để Git theo dõi"
                            },
                            "sourceRef": sref("it3180-mat-022", 16, "C5.4 Git Commands"),
                            "tags": ["c5", "git"]
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c6",
                    "topicId": "it3180-tp-use-case-modeling",
                    "title": "Chương 6 — Kỹ nghệ yêu cầu & Mô hình hóa UML2",
                    "order": 6,
                    "entries": [
                        {
                            "id": "it3180-cse-c6-01",
                            "kind": "DEFINITION",
                            "title": "FR vs NFR & Quy trình RE",
                            "body": "- **FR:** hệ thống **làm gì** (chức năng/dịch vụ). **NFR:** làm **tốt thế nào / ràng buộc** (hiệu năng, bảo mật, bảo trì, khả chuyển, pháp lý — chia 3 nhóm: *Product / Organizational / External*). NFR phải **đo lường được**.\n- **5 bước RE:** Khả thi → Thu thập (*Elicitation*) → Phân tích & thương lượng → Đặc tả (**SRS**) → Thẩm định (*Validation*) + Quản lý yêu cầu.",
                            "sourceRef": sref("it3180-mat-023", 18, "C6.1 RE Classification"),
                            "tags": ["c6", "fr-nfr", "srs"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c6-02",
                            "kind": "COMPARISON",
                            "title": "4 Quy tắc vàng Biểu đồ Use Case UML2 (SIÊU TRỌNG TÂM!)",
                            "body": "Mẹo tìm tập UC của Actor `T`: **Actor đi LÊN (lấy cha), Use Case đi XUỐNG (lấy con)**!",
                            "tableData": {
                                "headers": ["Quan hệ", "Chiều mũi tên", "Ngữ nghĩa UML2 chuẩn"],
                                "rows": [
                                    ["`<<include>>`", "**Base $\\dashrightarrow$ Included**", "**BẮT BUỘC** gọi Included mỗi khi Base chạy"],
                                    ["`<<extend>>`", "**Extending $\\dashrightarrow$ Base**", "**TÙY CHỌN** chèn vào Base tại *extension point* (KHÔNG phải kế thừa!)"],
                                    ["Actor `C —▷ B`", "Con $\\longrightarrow$ Cha (△ rỗng)", "`C` kế thừa mọi association của `B` (**B KHÔNG kế thừa C!**)"],
                                    ["UC `Y —▷ X`", "Con $\\longrightarrow$ Cha (△ rỗng)", "Actor nối `X` giao tiếp được với `Y` (chuyên biệt hóa)"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-027", 24, "C6.5 Use Case UML2"),
                            "tags": ["c6", "uml2", "use-case"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c6-03",
                            "kind": "PITFALL",
                            "title": "3 luật cấm DFD & Fork/Join trong Activity Diagram",
                            "body": "- **DFD:** mọi mũi tên (*Data Flow*) **phải chạm ≥ 1 Process**! CẤM: `Entity→Entity`, `Store→Store`, `Entity↔Store` trực tiếp. *Data Store* chỉ lưu trữ, không tự xử lý. Không biểu diễn vòng lặp/rẽ nhánh!\n- **Activity Diagram:** **Hình thoi** = `Decision/Merge` (1 nhánh điều kiện); **Thanh đậm** = `Fork/Join` (**chạy song song đồng thời**, Join đợi đủ tất cả nhánh); **Swimlane** = phân làn trách nhiệm.",
                            "sourceRef": sref("it3180-mat-026", 7, "C6.4 DFD & C6.6 Activity"),
                            "tags": ["c6", "dfd", "activity"],
                            "highYield": True
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c7",
                    "topicId": "it3180-tp-architecture-design",
                    "title": "Chương 7 — Thiết kế phần mềm, Kiến trúc & Giao diện UI",
                    "order": 7,
                    "entries": [
                        {
                            "id": "it3180-cse-c7-01",
                            "kind": "DEFINITION",
                            "title": "High Cohesion – Low Coupling & 4 dấu hiệu thiết kế xấu",
                            "body": "- **Cohesion (TRONG mô-đun — càng CAO càng tốt):** `Functional` *(tốt nhất)* > `Sequential` > `Communicational` > `Procedural` > `Temporal` > `Logical` > `Coincidental` *(tệ nhất)*.\n- **Coupling (GIỮA mô-đun — càng THẤP càng tốt):** `Data` *(tốt nhất)* < `Stamp` < `Control` < `External` < `Common` *(biến toàn cục)* < `Content` *(tệ nhất)*.\n- **4 Design Smells:** **Rigidity** (khó sửa dây chuyền), **Fragility** (sửa 1 nơi **vỡ/lỗi nơi khác**), **Immobility** (khó tái sử dụng), **Viscosity** (làm đúng khó hơn làm tắt).",
                            "sourceRef": sref("it3180-mat-033", 18, "C7.2 Cohesion & Coupling"),
                            "tags": ["c7", "cohesion", "coupling"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c7-02",
                            "kind": "COMPARISON",
                            "title": "UML Class Relations & Kiến trúc phần mềm",
                            "body": "Đầu hình thoi đặt ở phía **TOÀN THỂ (Whole)**: `Whole ◇— Part` (**Aggregation**, Part sống độc lập) vs `Whole ◆— Part` (**Composition**, Whole chết → Part chết theo!).",
                            "tableData": {
                                "headers": ["Kiểu kiến trúc", "Đặc điểm nhận diện nhanh"],
                                "rows": [
                                    ["Layered", "Tầng trên chỉ gọi tầng liền dưới; dễ bảo trì từng tầng"],
                                    ["MVC", "Model (dữ liệu/logic) – View (hiển thị) – Controller (điều phối input)"],
                                    ["Repository", "1 CSDL trung tâm dùng chung (SPOF, khó đổi schema)"],
                                    ["Pipe-and-Filter", "Luồng dữ liệu qua các Filter độc lập (compiler, batch)"],
                                    ["Client–Server", "Phân tán dịch vụ qua mạng; server dễ quá tải"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-034", 10, "C7.3 Architecture"),
                            "tags": ["c7", "architecture", "uml-class"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c7-03",
                            "kind": "TIP",
                            "title": "3 Quy tắc vàng UI & Phân biệt Mẫu thử",
                            "body": "- **3 quy tắc vàng:** (1) Đặt người dùng làm trung tâm/kiểm soát, (2) Giảm tải bộ nhớ người dùng, (3) Giao diện **nhất quán** *(Bẫy: 'tương tác đa dạng' KHÔNG phải!).*\n- **Usability:** hiệu quả + năng suất + sự hài lòng.\n- **Vùng mắt dễ thấy nhất:** góc **trên–trái** (mẫu F/Z). **Gestalt:** *Proximity, Similarity, Closure*.\n- **Wireframe** (khung dây, bố cục) → **Mockup** (tĩnh, đủ màu/nhãn) → **Prototype** (**có tương tác**).",
                            "sourceRef": sref("it3180-mat-036", 6, "C7.5 UI Design"),
                            "tags": ["c7", "ui", "prototype"],
                            "highYield": True
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c8",
                    "topicId": "it3180-tp-refactoring",
                    "title": "Chương 8 — Xây dựng phần mềm & Refactoring",
                    "order": 8,
                    "entries": [
                        {
                            "id": "it3180-cse-c8-01",
                            "kind": "DEFINITION",
                            "title": "Coding Style, DRY/KISS/YAGNI & Refactoring",
                            "body": "- **Comment tốt:** giải thích **Tại sao (*Why*)**, không lặp lại code hiển nhiên.\n- **DRY** (không lặp code), **KISS** (đơn giản), **YAGNI** (không code thứ chưa cần).\n- **Refactoring:** cải thiện **cấu trúc bên trong**, **KHÔNG đổi hành vi bên ngoài** (bắt buộc chạy Unit Test trước & sau!).\n- **Code Review:** do **người/nhóm KHÁC tác giả** thực hiện.",
                            "sourceRef": sref("it3180-mat-042", 6, "C8.3 Refactoring"),
                            "tags": ["c8", "refactoring", "code-review"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c8-02",
                            "kind": "TERM",
                            "title": "Code Smells hay thi (Martin Fowler)",
                            "body": "*Duplicated Code* → Extract Method; *Long Method* → Extract Method; *Large Class* → Extract Class; *Long Parameter List* → Parameter Object; *Feature Envy* → Move Method; *Dead Code* → xóa bỏ (Git đã lưu); *Magic Number* → Symbolic Constant.",
                            "sourceRef": sref("it3180-mat-042", 12, "C8.3 Code Smells"),
                            "tags": ["c8", "code-smell"]
                        }
                    ]
                },
                {
                    "id": "it3180-csg-c9",
                    "topicId": "it3180-tp-whitebox-testing",
                    "title": "Chương 9 — SQA, Kiểm thử (Trắng/Đen) & Bảo trì",
                    "order": 9,
                    "entries": [
                        {
                            "id": "it3180-cse-c9-01",
                            "kind": "COMPARISON",
                            "title": "V&V, Error/Fault/Failure, Cấp độ test, Stub vs Driver",
                            "body": "**Nguyên lý Dijkstra:** Test chỉ chứng minh **có lỗi**, không chứng minh **hết lỗi**!",
                            "tableData": {
                                "headers": ["Cặp / Khái niệm", "Tóm tắt chính xác"],
                                "rows": [
                                    ["Verification vs Validation", "**Verification:** đúng đặc tả (*product right*); **Validation:** đúng nhu cầu khách (*right product*)"],
                                    ["Error → Fault → Failure", "**Error** (sai lầm người) → **Fault/Bug** (lỗi trong mã) → **Failure** (sai lệch khi chạy)"],
                                    ["Integration: Stub vs Driver", "**Top-down** dùng **Stub** (giả con); **Bottom-up** dùng **Driver** (giả cha)"],
                                    ["Alpha vs Beta", "**Alpha:** tại hãng phát triển (có giám sát); **Beta:** tại môi trường khách hàng thật"],
                                    ["Regression Testing", "Chạy lại test cũ **sau khi sửa/nâng cấp** để đảm bảo không hỏng tính năng cũ"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-044", 8, "C9.1 V-Model & SQA"),
                            "tags": ["c9", "vv", "levels"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c9-02",
                            "kind": "FORMULA",
                            "title": "Hộp trắng: McCabe Cyclomatic & Quan hệ bao phủ",
                            "body": "Độ mạnh: **Path** $\\supseteq$ **Branch (C1)** $\\supseteq$ **Statement (C0)** (`100%` Branch ⇒ `100%` Statement, chiều ngược **SAI** khi `if` khuyết `else`!). $k$ lệnh `if` nối tiếp ⇒ tối đa $2^k$ đường dẫn.",
                            "latex": "V(G) = E - N + 2 = P + 1 = R",
                            "sourceRef": sref("it3180-mat-045", 11, "C9.2–C9.3 Whitebox"),
                            "tags": ["c9", "whitebox", "cyclomatic"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c9-03",
                            "kind": "FORMULA",
                            "title": "Hộp đen: EP & BVA (4n+1 / 6n+1)",
                            "body": "- **EP:** chia miền hợp lệ & không hợp lệ; mỗi test không hợp lệ chỉ thử **1 biến sai** (tránh che lỗi).\n- **BVA:** test `min-, min, min+, nom, max-, max, max+` bắt lỗi `<` vs `<=`.",
                            "latex": "T_{\\text{BVA}} = 4n + 1, \\qquad T_{\\text{Robust}} = 6n + 1",
                            "sourceRef": sref("it3180-mat-048", 10, "C9.5 Blackbox EP/BVA"),
                            "tags": ["c9", "blackbox", "ep", "bva"],
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-c9-04",
                            "kind": "TERM",
                            "title": "4 Hình thái Bảo trì phần mềm (Slide C9.8 tr. 7–10)",
                            "body": "1. **Corrective** (sửa lỗi bug)\n2. **Adaptive** (thích nghi OS/phần cứng/CSDL/luật mới)\n3. **Perfective** (thêm tính năng, tối ưu hiệu năng — **tốn nhiều chi phí nhất ~50–65%!**)\n4. **Preventive** (tái cấu trúc, tránh lỗi tương lai).",
                            "sourceRef": sref("it3180-mat-051", 7, "C9.8 Maintenance"),
                            "tags": ["c9", "maintenance"],
                            "highYield": True
                        }
                    ]
                }
            ]
        },

        # ---- SHEET 2: FORMULAS, CALCULATIONS & DIAGRAM READING ----
        {
            "id": "it3180-cs-formulas-diagrams",
            "subjectId": "it3180",
            "title": "Sổ tay Công thức, Bài toán CPM/CFG/BVA & Đọc sơ đồ UML2",
            "subtitle": "Tổng hợp toàn bộ công thức tính tay, mẫu mã kiểm thử trên slide và hình minh họa thực tế hay ra thi cuối kỳ IT3180.",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 2,
            "updatedAt": UPDATED_DATE,
            "groups": [
                {
                    "id": "it3180-csg-math-pm",
                    "topicId": "it3180-tp-project-planning",
                    "title": "1. Công thức Quản lý dự án & Rủi ro (C4)",
                    "order": 1,
                    "entries": [
                        {
                            "id": "it3180-cse-m-01",
                            "kind": "FORMULA",
                            "title": "Ước lượng ngày công chức năng (Slide C4.3 tr. 20)",
                            "body": "Hệ số 6 khâu: PT (`0.5`) + TK (`1`) + Code FE (`2`) + Test FE (`1`) + Code BE (`2`) + Test BE (`1`) = **`7.5`**. Ví dụ: $C=4, P=2 \\Rightarrow 15$ man-days.",
                            "latex": "E_{\\text{total}} = 7.5 \\cdot \\frac{C}{P}",
                            "sourceRef": sref("it3180-mat-017", 20, "C4.3 Effort Table"),
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-m-02",
                            "kind": "ALGORITHM",
                            "title": "Quy trình 3 bước tính CPM & Rút ngắn lịch trình",
                            "body": "1. **Lượt xuôi:** $ES = \\max(EF_{\\text{trước}}) + 1$ *(ngày từ 1)* hoặc $\\max(EF_{\\text{trước}})$ *(mốc từ 0)*.\n2. **Lượt ngược:** $LF = \\min(LS_{\\text{sau}}) - 1$ *(hoặc $\\min(LS_{\\text{sau}})$)*.\n3. **Đường găng:** nối các nút có $\\text{Slack} = LS - ES = 0$. Khi rút ngắn 1 tác vụ găng, **phải tính lại TẤT CẢ nhánh** phòng nhánh phụ trở thành đường găng mới!",
                            "figureRef": figref(
                                "it3180-fig-m80-p05-01",
                                "Mạng PERT/CPM đề mẫu 20252",
                                "Mẫu mạng PERT/CPM trong đề mẫu 20252 (`it3180-mat-080`, tr. 5).",
                                kind="CHART"
                            ),
                            "sourceRef": sref("it3180-mat-017", 23, "C4.3 CPM"),
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-m-03",
                            "kind": "FORMULA",
                            "title": "Kỳ vọng PERT, Độ lệch chuẩn & Risk Exposure",
                            "body": "Xếp hạng rủi ro theo tích $RE = P \\times I$, **không** xếp theo riêng $P$ hay riêng $I$.",
                            "latex": "t_E = \\frac{O + 4M + P}{6},\\quad \\sigma = \\frac{P - O}{6},\\quad RE = P \\times I",
                            "sourceRef": sref("it3180-mat-018", 14, "C4.4 Risk Analysis")
                        }
                    ]
                },
                {
                    "id": "it3180-csg-math-test",
                    "topicId": "it3180-tp-whitebox-testing",
                    "title": "2. Công thức Kiểm thử Hộp trắng & Hộp đen (C9)",
                    "order": 2,
                    "entries": [
                        {
                            "id": "it3180-cse-t-01",
                            "kind": "FORMULA",
                            "title": "3 cách tính nhanh McCabe Cyclomatic Complexity",
                            "body": "- Đếm cạnh/đỉnh: $E - N + 2$\n- Đếm nút điều kiện nhị phân: $P + 1$\n- Đếm miền kín + **1 miền ngoài**: $R$\n- Hàm `giamgia(tv, km)`: Stmt = **2**, Branch = **2**, Path = **4** ($2^2$).",
                            "latex": "V(G) = E - N + 2 = P + 1 = R",
                            "figureRef": figref(
                                "it3180-fig-m61-p193-01",
                                "CFG hàm kq(qt, ck)",
                                "CFG mẫu hàm xét đạt môn (`it3180-mat-061`, tr. 193).",
                                kind="CHART"
                            ),
                            "sourceRef": sref("it3180-mat-047", 18, "C9.4 kq(qt, ck)"),
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-t-02",
                            "kind": "FORMULA",
                            "title": "Tỷ lệ bao phủ & Số ca BVA / Worst-case",
                            "body": "Ví dụ $n = 2$ biến: BVA chuẩn $= 9$, Robust $= 13$, Worst-case $= 25$.",
                            "latex": "T_{\\text{BVA}} = 4n+1,\\; T_{\\text{Robust}} = 6n+1,\\; T_{\\text{WC}} = 5^n,\\; N_{\\text{paths}} = 2^k",
                            "sourceRef": sref("it3180-mat-048", 14, "C9.5–C9.6 Blackbox"),
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-t-03",
                            "kind": "ALGORITHM",
                            "title": "Checklist thiết kế test `kq(qt, ck)` tránh bị chặn nhánh sớm",
                            "body": "Với `if` lồng nhau (`else if`), test nhánh sâu phải làm **tất cả điều kiện phía trên sai (`False`)**!",
                            "codeBlock": {
                                "language": "c",
                                "code": "bool kq(float qt, float ck) {\n  if ((qt * 0.3 + ck * 0.7) < 4) return false; // TC1: <2, 3> -> 2.7 < 4\n  else if (qt < 3 || ck < 3)     return false; // TC2: <2, 8> -> 6.2>=4, qt<3!\n  else                           return true;  // TC3: <7, 6> -> 6.3>=4\n}"
                            },
                            "sourceRef": sref("it3180-mat-047", 18, "C9.4 Ex1")
                        }
                    ]
                },
                {
                    "id": "it3180-csg-uml-rules",
                    "topicId": "it3180-tp-use-case-modeling",
                    "title": "3. Sơ đồ mũi tên UML2 (Use Case & Class)",
                    "order": 3,
                    "entries": [
                        {
                            "id": "it3180-cse-u-01",
                            "kind": "DIAGRAM",
                            "title": "So sánh trực quan `<<include>>` vs `<<extend>>`",
                            "body": "- `A --<<include>>--> B`: chạy `A` **bắt buộc** chạy `B`.\n- `Z --<<extend>>--> X`: chạy `X` **có thể** chạy `Z` (mũi tên hướng về **Base `X`**!).",
                            "figureRef": figref(
                                "it3180-fig-m80-p01-01",
                                "Sơ đồ Use Case UML2 đề mẫu 20252",
                                "Kiểm tra: Actor con kế thừa cha (`C —▷ B`); Actor nối UC cha gọi được UC con (`Y —▷ X`).",
                                kind="UML_DIAGRAM"
                            ),
                            "sourceRef": sref("it3180-mat-027", 24, "C6.5 Use Case"),
                            "highYield": True
                        },
                        {
                            "id": "it3180-cse-u-02",
                            "kind": "DIAGRAM",
                            "title": "Quy tắc đọc đầu hình thoi Class Diagram",
                            "body": "`Whole ◇— Part` (Aggregation: sống độc lập) vs `Whole ◆— Part` (Composition: xóa Whole → xóa Part). Luôn đặt `◇`/`◆` ở phía **Whole**!",
                            "figureRef": figref(
                                "it3180-fig-m60-p03-01",
                                "Biểu đồ lớp A và B",
                                "Đọc đúng vai trò Whole–Part (`it3180-mat-060`, tr. 3).",
                                kind="UML_DIAGRAM"
                            ),
                            "sourceRef": sref("it3180-mat-033", 22, "C7.2 OO Design")
                        }
                    ]
                },
                {
                    "id": "it3180-csg-brooks-semver",
                    "topicId": "it3180-tp-version-control",
                    "title": "4. Kênh giao tiếp nhóm & SemVer",
                    "order": 4,
                    "entries": [
                        {
                            "id": "it3180-cse-b-01",
                            "kind": "FORMULA",
                            "title": "Số kênh giao tiếp (Định luật Brooks)",
                            "body": "Nhóm $n$ người tăng từ $5 \\to 10$ người làm số kênh giao tiếp vọt từ $10 \\to 45$ (**tăng 4.5 lần**!).",
                            "latex": "K = \\frac{n(n - 1)}{2}",
                            "sourceRef": sref("it3180-mat-015", 5, "C4.1 Team Communication")
                        },
                        {
                            "id": "it3180-cse-b-02",
                            "kind": "TIP",
                            "title": "Đổi số phiên bản SemVer `2.4.1`",
                            "body": "• Vá lỗi → `2.4.2` (`PATCH+1`)\n• Thêm API mới tương thích ngược → `2.5.0` (`MINOR+1, PATCH=0`)\n• Đổi/xóa API mất tương thích ngược → `3.0.0` (`MAJOR+1, MINOR=0, PATCH=0`).",
                            "sourceRef": sref("it3180-mat-021", 22, "C5.3 Versioning")
                        }
                    ]
                }
            ]
        },

        # ---- SHEET 3: CONFUSABLE PAIRS & MULTI-SELECT TRAPS ----
        {
            "id": "it3180-cs-confusables-traps",
            "subjectId": "it3180",
            "title": "20 Cặp khái niệm dễ nhầm & Bẫy trắc nghiệm IT3180",
            "subtitle": "Ôn cấp tốc 15 phút trước giờ thi — tập trung đúng các câu học sinh hay mất điểm nhất trong đề cuối kỳ & quiz nhiều lựa chọn.",
            "printColumnsDefault": 1,
            "estimatedPrintPages": 2,
            "updatedAt": UPDATED_DATE,
            "groups": [
                {
                    "id": "it3180-csg-conf-1",
                    "topicId": "it3180-tp-process-models",
                    "title": "Phần 1 — Quy trình, Agile/Scrum, PM & SCM (C1–C5)",
                    "order": 1,
                    "entries": [
                        {
                            "id": "it3180-cse-cf-01",
                            "kind": "COMPARISON",
                            "title": "10 cặp dễ nhầm nhất Chương 1–5",
                            "body": "Đọc kỹ 1 từ khóa phân biệt ở giữa mỗi cặp!",
                            "tableData": {
                                "headers": ["#", "Khái niệm A", "Khái niệm B", "Điểm phân biệt chí mạng"],
                                "rows": [
                                    ["1", "Hao mòn vật lý (Wear out)", "Thoái hóa (Deteriorate)", "Phần mềm **KHÔNG** hao mòn vật lý, chỉ **thoái hóa** do thay đổi"],
                                    ["2", "Generic Product", "Customized Product", "**Ai kiểm soát SRS:** Nhà SX (*Generic*) vs Khách hàng (*Customized*)"],
                                    ["3", "Throwaway Prototype", "Evolutionary Prototype", "Khám phá yêu cầu mơ hồ rồi **bỏ** vs **nâng cấp trực tiếp** thành sản phẩm"],
                                    ["4", "Incremental", "Iterative", "Giao từng **mảnh hoàn chỉnh** nối tiếp vs tinh chỉnh **toàn bộ** nhiều vòng"],
                                    ["5", "Product Owner", "Scrum Master", "PO quản **Product Backlog** & hủy Sprint; SM gỡ trở ngại & huấn luyện"],
                                    ["6", "Sprint Review", "Sprint Retrospective", "Review xem **Sản phẩm** (với khách); Retro cải tiến **Quy trình** (nội bộ)"],
                                    ["7", "Risk (Rủi ro)", "Issue (Vấn đề)", "Risk: **chưa xảy ra** ($0<P<1$); Issue: **đã xảy ra** ($P=1$)"],
                                    ["8", "Avoid vs Transfer", "Mitigate vs Accept", "Avoid=bỏ hẳn; Transfer=mua/thuê ngoài; Mitigate=giảm $P/I$; Accept=dự phòng"],
                                    ["9", "Revision", "Variant", "Revision: **tuần tự** thay thế; Variant: **song song** nhiều môi trường"],
                                    ["10", "`git fetch`", "`git pull`", "`fetch` chỉ tải về, **không merge**; `pull` = `fetch` + `merge`"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-009", 10, "C1–C5 Synthesis"),
                            "highYield": True
                        }
                    ]
                },
                {
                    "id": "it3180-csg-conf-2",
                    "topicId": "it3180-tp-sqa-concepts",
                    "title": "Phần 2 — Yêu cầu, UML2, Thiết kế, Refactoring & Kiểm thử (C6–C9)",
                    "order": 2,
                    "entries": [
                        {
                            "id": "it3180-cse-cf-02",
                            "kind": "COMPARISON",
                            "title": "10 cặp dễ nhầm nhất Chương 6–9",
                            "body": "Mọi đề cuối kỳ IT3180 (`20191`, `20201`, `20221`, `20252`) đều ra ít nhất 4–6 cặp trong bảng này.",
                            "tableData": {
                                "headers": ["#", "Khái niệm A", "Khái niệm B", "Điểm phân biệt chí mạng"],
                                "rows": [
                                    ["11", "Functional Req (FR)", "Non-Functional Req (NFR)", "FR = **làm gì**; NFR = bảo mật, hiệu năng, bảo trì, khả chuyển, luật"],
                                    ["12", "`<<include>>`", "`<<extend>>`", "`include`: **Base→Inc (bắt buộc)**; `extend`: **Ext→Base (tùy chọn)**"],
                                    ["13", "Decision / Merge (◇)", "Fork / Join (▬)", "◇ = rẽ **1 nhánh điều kiện**; ▬ = chạy **song song đồng thời**"],
                                    ["14", "Cohesion", "Coupling", "Cohesion (**trong** 1 module, muốn **CAO**); Coupling (**giữa** module, muốn **THẤP**)"],
                                    ["15", "Aggregation (◇)", "Composition (◆)", "◇ = Part **sống độc lập**; ◆ = Whole bị xóa → **Part bị xóa theo**"],
                                    ["16", "Rigidity", "Fragility", "Rigidity = **khó sửa** (dây chuyền); Fragility = sửa 1 chỗ **vỡ/lỗi chỗ khác**"],
                                    ["17", "Mockup", "Prototype", "Mockup = **ảnh tĩnh**; Prototype = **có tương tác**"],
                                    ["18", "Verification", "Validation", "Verification = đúng **đặc tả**; Validation = đúng **nhu cầu khách**"],
                                    ["19", "Stub (Top-down)", "Driver (Bottom-up)", "Stub = **giả con**; Driver = **giả cha** gọi xuống con"],
                                    ["20", "Adaptive Maint.", "Perfective Maint.", "Adaptive = đổi **môi trường ngoài** (OS/DB); Perfective = thêm tính năng / **tối ưu tốc độ**"]
                                ]
                            },
                            "sourceRef": sref("it3180-mat-044", 8, "C6–C9 Synthesis"),
                            "highYield": True
                        }
                    ]
                },
                {
                    "id": "it3180-csg-traps-multi",
                    "topicId": "it3180-tp-use-case-modeling",
                    "title": "Phần 3 — Chiến thuật tránh bẫy câu Nhiều lựa chọn & Phủ định",
                    "order": 3,
                    "entries": [
                        {
                            "id": "it3180-cse-tr-01",
                            "kind": "PITFALL",
                            "title": "5 từ khóa cảnh báo trong đề IT3180",
                            "body": "1. **Từ phủ định:** *'KHÔNG phải', 'NGOẠI TRỪ', 'SAI'* → gạch chân ngay trước khi đọc đáp án.\n2. **Từ tuyệt đối:** *'luôn luôn', 'tất cả', 'không bao giờ', 'loại bỏ hoàn toàn'* (vd. *'yêu cầu luôn thống nhất'*, *'loại bỏ hoàn toàn rủi ro'*, *'kiểm thử chứng minh hết lỗi'*, *'Agile bỏ sạch tài liệu'*) → **90% là SAI**!\n3. **Câu tổ hợp `1, 2, 3, 4, 5` (đề mẫu `20252`):** đánh dấu `Đ/S` cho **từng mệnh đề** rồi mới đối chiếu tổ hợp `A/B/C/D`.\n4. **Câu `multiple_choice` (quiz LMS):** chấm khớp **chính xác toàn bộ tập đáp án** — kiểm tra từng phương án độc lập như một câu Đúng/Sai.\n5. **Câu UML2 quyền hạn:** người có **NHIỀU quyền hơn** kế thừa từ người có **ÍT quyền hơn** (`Admin —▷ User`, `Director —▷ Secretary`).",
                            "sourceRef": sref("it3180-mat-027", 24, "Exam Strategy"),
                            "highYield": True
                        }
                    ]
                }
            ]
        }
    ]


def build_flashcards() -> list[dict[str, Any]]:
    """Build 81 high-yield flashcards (9 per chapter × 9 chapters) across all 5 kinds."""
    raw: list[tuple[str, str, str, str, str, str | None, dict[str, Any], list[str], str, dict[str, Any] | None]] = [
        # ---- CH 1 (9 cards) ----
        ("it3180-ch-01", "it3180-tp-software-overview", "DEFINITION_FIX",
         "Phần mềm (Software) gồm 3 thành phần nào?",
         "1. Chương trình máy tính (mã lệnh thực thi)\n2. Cấu trúc dữ liệu\n3. Tài liệu liên quan (kỹ thuật & hướng dẫn sử dụng).",
         "Không chỉ là source code!", sref("it3180-mat-003", 5, "C1.1"), ["c1", "software"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-software-overview", "CONFUSABLE",
         "Phân biệt đường cong hỏng hóc của Phần cứng vs Phần mềm?",
         "**Phần cứng:** hình bồn tắm (*bathtub*), tăng về cuối do **hao mòn vật lý**.\n**Phần mềm:** **không hao mòn vật lý**, nhưng **thoái hóa** (*deteriorate*) vì các thay đổi/vá lỗi làm phát sinh gai lỗi mới.",
         "Từ khóa: wear out vs deteriorate.", sref("it3180-mat-003", 9, "C1.1"), ["c1", "bathtub"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-software-overview", "CONFUSABLE",
         "Generic Product khác Customized Product ở điểm cốt lõi nào?",
         "**Ai kiểm soát đặc tả yêu cầu (SRS):**\n- *Generic* (bán đại trà): **nhà phát triển** kiểm soát.\n- *Customized* (đặt hàng riêng): **khách hàng** kiểm soát.",
         "So sánh MS Word vs ERP đặt làm riêng.", sref("it3180-mat-003", 11, "C1.1"), ["c1", "generic"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "CONCEPT",
         "Kể tên 4 lớp của Công nghệ phần mềm từ nền tảng lên đỉnh (Pressman / Slide C1.2)?",
         "1. **Nền tảng chất lượng (*Quality Focus*)**\n2. **Quy trình (*Process*)**\n3. **Phương pháp (*Methods*)**\n4. **Công cụ (*Tools*)**.",
         "Lớp đáy là gì?", sref("it3180-mat-004", 11, "C1.2"), ["c1", "4-layers"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "TERM",
         "3 pha tổng quát của Công nghệ phần mềm và câu hỏi tương ứng là gì?",
         "1. **Định nghĩa (*Definition*)** — *What?*\n2. **Phát triển (*Development*)** — *How?*\n3. **Hỗ trợ (*Support*)** — *Change?* (bảo trì).",
         "W – H – C.", sref("it3180-mat-004", 16, "C1.2"), ["c1", "phases"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "CONCEPT",
         "4 thuộc tính cốt yếu của một phần mềm tốt theo Sommerville?",
         "1. Khả năng bảo trì (*Maintainability*)\n2. Độ tin cậy & an ninh (*Dependability & Security*)\n3. Hiệu quả (*Efficiency*)\n4. Tính chấp nhận được (*Acceptability*).",
         "M – D – E – A.", sref("it3180-mat-004", 12, "C1.2"), ["c1", "quality"], "STANDARD", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "CONFUSABLE",
         "Khoa học máy tính (CS) khác Công nghệ phần mềm (SE) thế nào?",
         "**CS** tập trung vào **lý thuyết, thuật toán và cơ sở toán học**.\n**SE** tập trung vào **quy trình, phương pháp, công cụ** để tạo phần mềm chất lượng, đúng hạn và trong ngân sách.",
         "Lý thuyết vs Thực tiễn kỹ nghệ.", sref("it3180-mat-004", 6, "C1.2"), ["c1", "cs-vs-se"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "CONCEPT",
         "Trong 3 thành phần ràng buộc dự án (Slide C1.4), tăng tính năng (Scope) mà giữ nguyên chi phí & thời gian sẽ dẫn tới điều gì?",
         "Sẽ làm **suy giảm chất lượng phần mềm** (hoặc trễ tiến độ / vượt ngân sách nếu cố giữ chất lượng).",
         "Tam giác sắt: Scope – Time – Cost.", sref("it3180-mat-006", 10, "C1.4"), ["c1", "iron-triangle"], "FOUNDATION", None),
        ("it3180-ch-01", "it3180-tp-se-fundamentals", "TERM",
         "Định luật Brooks phát biểu điều gì về dự án phần mềm đang trễ hạn?",
         "*'Thêm nhân lực vào một dự án phần mềm đang bị trễ sẽ làm nó **càng trễ hơn**'* — do chi phí đào tạo người mới và số kênh giao tiếp tăng theo $n(n-1)/2$.",
         "Đề hay bẫy 'thêm dev sẽ nhanh gấp đôi'.", sref("it3180-mat-006", 12, "C1.4"), ["c1", "brooks"], "STANDARD", None),

        # ---- CH 2 (9 cards) ----
        ("it3180-ch-02", "it3180-tp-software-lifecycle", "CONCEPT",
         "4 hoạt động cơ bản của mọi quy trình phần mềm (Sommerville)?",
         "1. Đặc tả (*Specification*)\n2. Phát triển — thiết kế & lập trình (*Development*)\n3. Kiểm định (*Validation*)\n4. Tiến hóa (*Evolution*).",
         "S – D – V – E.", sref("it3180-mat-007", 11, "C2.1"), ["c2", "process"], "FOUNDATION", None),
        ("it3180-ch-02", "it3180-tp-software-lifecycle", "TERM",
         "6 đặc tính chất lượng phần mềm theo chuẩn ISO/IEC 9126 (Slide C2.2 tr. 10)?",
         "1. *Functionality* (Chức năng)\n2. *Reliability* (Tin cậy)\n3. *Usability* (Dùng được)\n4. *Efficiency* (Hiệu quả)\n5. *Maintainability* (Bảo trì)\n6. *Portability* (Khả chuyển).",
         "Mẹo nhớ: **F-R-U-E-M-P**.", sref("it3180-mat-008", 10, "C2.2"), ["c2", "iso9126"], "STANDARD", None),
        ("it3180-ch-02", "it3180-tp-software-lifecycle", "CONFUSABLE",
         "Phân biệt tài liệu SRS và SDD?",
         "**SRS** (*Software Requirements Specification*): đặc tả **yêu cầu** (*What* — pha phân tích).\n**SDD** (*Software Design Description*): mô tả **thiết kế** kiến trúc & chi tiết (*How* — pha thiết kế).",
         "R = Requirements, D = Design.", sref("it3180-mat-001", 5, "Pr01"), ["c2", "srs", "sdd"], "FOUNDATION", None),
        ("it3180-ch-02", "it3180-tp-process-models", "CONCEPT",
         "Khi nào nên chọn mô hình Waterfall thay vì Agile?",
         "Khi dự án có **yêu cầu rõ ràng, đầy đủ, ít thay đổi** ngay từ đầu (Winston Royce, 1970).",
         "Trùng câu 1 đề mẫu `20252`!", sref("it3180-mat-009", 6, "C2.3"), ["c2", "waterfall"], "FOUNDATION", None),
        ("it3180-ch-02", "it3180-tp-process-models", "CONFUSABLE",
         "Phân biệt Throwaway Prototyping và Evolutionary Prototyping?",
         "- **Throwaway:** xây nhanh để làm rõ yêu cầu **mơ hồ**, sau đó **bỏ đi** và code lại từ đầu.\n- **Evolutionary:** xây từ yêu cầu **đã rõ**, **tinh chỉnh trực tiếp** thành sản phẩm cuối.",
         "Số phận của bản mẫu là gì?", sref("it3180-mat-009", 10, "C2.3"), ["c2", "prototyping"], "STANDARD", None),
        ("it3180-ch-02", "it3180-tp-process-models", "DIAGRAM",
         "Quan sát sơ đồ quy trình chế thử sau — đây là kiểu chế thử nào và dấu hiệu nhận biết là gì?",
         "**Throwaway Prototyping (Chế thử bỏ đi)** — bản mẫu được dùng để kiểm chứng/chốt đặc tả yêu cầu (`SRS`), sau đó tách sang quy trình phát triển hệ thống chính thức thay vì bàn giao thẳng bản mẫu.",
         "Nhìn điểm kết thúc của nhánh bản mẫu.", sref("it3180-mat-064", 56, "Quiz C2", "DIAGRAM"), ["c2", "diagram", "prototyping"], "STANDARD",
         figref("it3180-fig-m64-p56-01", "Sơ đồ chế thử Throwaway Prototyping", "Đối chiếu đường đi từ bản mẫu tới hệ thống cuối (`it3180-mat-064`, tr. 56).", "ILLUSTRATION")),
        ("it3180-ch-02", "it3180-tp-process-models", "CONCEPT",
         "Ưu điểm lớn nhất và hạn chế chính của mô hình RAD (Rapid Application Development)?",
         "**Ưu điểm:** phát triển rất nhanh (60–90 ngày) nhờ **tái sử dụng thành phần**.\n**Hạn chế:** dễ **thiếu tài liệu chi tiết**, khó dùng cho dự án lớn/rủi ro kỹ thuật cao hoặc thiếu nhân lực chuyên môn.",
         "Gặp trực tiếp trong đề mẫu `20252` tr. 1.", sref("it3180-mat-009", 16, "C2.3"), ["c2", "rad"], "STANDARD", None),
        ("it3180-ch-02", "it3180-tp-process-models", "CONCEPT",
         "Đặc trưng phân biệt nhất của mô hình Xoắn ốc (Spiral — Boehm) là gì?",
         "Mô hình **hướng rủi ro (*risk-driven*)**: kết hợp lặp + Waterfall và có bước **đánh giá, phân tích rủi ro tường minh** ở mỗi vòng xoắn (bán kính = chi phí tích lũy).",
         "Phù hợp dự án lớn, rủi ro cao.", sref("it3180-mat-009", 18, "C2.3"), ["c2", "spiral"], "FOUNDATION", None),
        ("it3180-ch-02", "it3180-tp-process-models", "CONFUSABLE",
         "Phân biệt Incremental (Gia tăng) và V-Model?",
         "**Incremental:** chia nhỏ sản phẩm thành nhiều **phần tăng trưởng** để sớm bàn giao **sản phẩm lõi chạy được**.\n**V-Model:** biến thể tuần tự của Waterfall, ghép cặp **mỗi pha phát triển với 1 cấp độ kiểm thử** tương ứng.",
         "Một bên giao sớm từng phần; một bên nhấn mạnh kiểm thử theo cặp.", sref("it3180-mat-009", 14, "C2.3"), ["c2", "incremental", "v-model"], "STANDARD", None),

        # ---- CH 3 (9 cards) ----
        ("it3180-ch-03", "it3180-tp-agile-principles", "CONCEPT",
         "Nêu đủ 4 giá trị cốt lõi của Tuyên ngôn Agile (2001)?",
         "1. **Cá nhân & tương tác** > quy trình & công cụ\n2. **Phần mềm chạy được** > tài liệu đầy đủ\n3. **Cộng tác khách hàng** > đàm phán hợp đồng\n4. **Phản hồi thay đổi** > bám sát kế hoạch.",
         "Nhớ vế phải vẫn có giá trị!", sref("it3180-mat-012", 5, "C3.2"), ["c3", "manifesto"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-agile-principles", "TERM",
         "Theo 12 nguyên tắc Agile, thước đo chính của tiến độ và cách giao tiếp hiệu quả nhất là gì?",
         "- **Thước đo tiến độ chính:** **Phần mềm chạy được** (*working software*).\n- **Giao tiếp hiệu quả nhất:** **Trò chuyện mặt đối mặt** (*face-to-face*).",
         "Không phải số dòng code hay báo cáo dài.", sref("it3180-mat-012", 10, "C3.2"), ["c3", "principles"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-agile-principles", "CONCEPT",
         "Nguyên tắc 'Đơn giản' (Simplicity) trong Agile có nghĩa là gì?",
         "Là nghệ thuật **tối đa hóa lượng công việc CHƯA CẦN LÀM** — chỉ tập trung xây dựng đúng thứ mang lại giá trị thực cho khách hàng.",
         "Không phải 'chỉ làm bài toán dễ'.", sref("it3180-mat-012", 12, "C3.2"), ["c3", "simplicity"], "STANDARD", None),
        ("it3180-ch-03", "it3180-tp-agile-principles", "CONFUSABLE",
         "Phân biệt nhanh Scrum, XP và Kanban (cùng thuộc họ Agile)?",
         "- **Scrum:** khung quản lý theo **Sprint cố định** (1–4w), 3 vai trò, 3 tạo tác.\n- **XP:** nhấn mạnh **kỹ thuật code** (Pair Programming, TDD, CI, Refactoring).\n- **Kanban:** **luồng liên tục** trực quan + giới hạn **WIP**.",
         "Quản lý Sprint vs Kỹ thuật code vs Giới hạn WIP.", sref("it3180-mat-012", 5, "C3.2"), ["c3", "xp", "kanban"], "STANDARD", None),
        ("it3180-ch-03", "it3180-tp-scrum-framework", "CONFUSABLE",
         "Phân biệt vai trò Product Owner (PO) và Scrum Master (SM)?",
         "- **PO:** tối đa hóa **giá trị sản phẩm**, quản lý & ưu tiên **Product Backlog**, người **duy nhất có quyền hủy Sprint**.\n- **SM:** **servant leader**, huấn luyện Scrum, **gỡ bỏ trở ngại (*impediments*)**, bảo vệ nhóm.",
         "Sản phẩm (PO) vs Quy trình (SM).", sref("it3180-mat-014", 12, "C3.4"), ["c3", "po", "sm"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-scrum-framework", "CONFUSABLE",
         "Phân biệt Product Backlog và Sprint Backlog?",
         "- **Product Backlog:** toàn bộ yêu cầu sản phẩm, xếp theo ưu tiên, **PO sở hữu**.\n- **Sprint Backlog:** các item chọn cho Sprint hiện tại + kế hoạch task chi tiết, **Dev Team sở hữu**.",
         "Ai sở hữu từng backlog?", sref("it3180-mat-014", 15, "C3.4"), ["c3", "backlog"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-scrum-framework", "CONFUSABLE",
         "Phân biệt Sprint Review và Sprint Retrospective?",
         "- **Sprint Review** (≤4h): demo **Increment (sản phẩm)** với Stakeholders để thu phản hồi.\n- **Sprint Retrospective** (≤3h): nội bộ Scrum Team cải tiến **quy trình & cách làm việc** cho Sprint sau.",
         "Review = Product; Retro = Process.", sref("it3180-mat-014", 18, "C3.4"), ["c3", "events"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-scrum-framework", "TERM",
         "Thời lượng tối đa của Daily Scrum là bao lâu và dành cho ai?",
         "Cố định tối đa **15 phút mỗi ngày** (bất kể độ dài Sprint), dành cho **Development Team** đồng bộ kế hoạch 24h tới và phát hiện trở ngại.",
         "Không phải cuộc họp báo cáo cho sếp.", sref("it3180-mat-014", 18, "C3.4"), ["c3", "daily-scrum"], "FOUNDATION", None),
        ("it3180-ch-03", "it3180-tp-scrum-framework", "FORMULA",
         "Cách đọc Sprint Burndown Chart & công thức ước lượng số Sprint còn lại?",
         "- Trục Y = **khối lượng việc còn lại**. Đường thực tế **nằm trên** đường lý tưởng ⇒ **chậm tiến độ**.\n- Số Sprint còn lại: $$N_{\\text{sprint}} = \\left\\lceil \\frac{\\text{Remaining SP}}{V_{\\text{avg}}} \\right\\rceil$$ (chỉ tính SP đạt *DoD*).",
         "Đường càng cao = càng nhiều việc chưa xong.", sref("it3180-mat-002", 5, "Pr02"), ["c3", "burndown", "velocity"], "STANDARD", None),

        # ---- CH 4 (9 cards) ----
        ("it3180-ch-04", "it3180-tp-pm-processes", "TERM",
         "Kể tên 5 nhóm quy trình quản lý dự án (PMBOK / Slide C4.2)?",
         "1. Khởi tạo (*Initiating*)\n2. Lập kế hoạch (*Planning*)\n3. Thực thi (*Executing*)\n4. **Giám sát & Kiểm soát (*Monitoring & Controlling*)**\n5. Đóng dự án (*Closing*).",
         "Nhóm số 4 chạy xuyên suốt dự án.", sref("it3180-mat-016", 12, "C4.2"), ["c4", "pmbok"], "FOUNDATION", None),
        ("it3180-ch-04", "it3180-tp-pm-processes", "TERM",
         "4P trong quản lý dự án phần mềm là gì? Yếu tố nào quan trọng nhất?",
         "**People** (Con người — **quan trọng nhất!**), **Product** (Sản phẩm), **Process** (Quy trình), **Project** (Dự án).",
         "Bắt đầu bằng 4 chữ P.", sref("it3180-mat-015", 6, "C4.1"), ["c4", "4p"], "FOUNDATION", None),
        ("it3180-ch-04", "it3180-tp-project-planning", "TERM",
         "Work Package (gói công việc) nằm ở mức nào trong cây WBS?",
         "Nằm ở **mức thấp nhất (Lowest level / nút lá)** của WBS — dùng để ước lượng chi phí, thời gian và giao trách nhiệm.",
         "Câu hỏi trực tiếp trong `IT4082E` tr. 3.", sref("it3180-mat-017", 14, "C4.3"), ["c4", "wbs"], "FOUNDATION", None),
        ("it3180-ch-04", "it3180-tp-project-planning", "FORMULA",
         "Công thức độ dự trữ (Slack / Total Float) trong mạng CPM?",
         "$$\\text{Slack} = LS - ES = LF - EF$$\nMọi tác vụ trên **đường găng (Critical Path)** đều có $\\text{Slack} = 0$. Đường găng là đường **DÀI NHẤT** trong mạng!",
         "Ngược trực giác: đường dài nhất = thời gian tối thiểu.", sref("it3180-mat-017", 23, "C4.3"), ["c4", "cpm", "slack"], "FOUNDATION", None),
        ("it3180-ch-04", "it3180-tp-project-planning", "FORMULA",
         "Công thức ước lượng 3 điểm PERT ($t_E$ và $\\sigma$)?",
         "$$t_E = \\frac{O + 4M + P}{6}, \\qquad \\sigma = \\frac{P - O}{6}$$\n($O$: lạc quan, $M$: khả dĩ nhất, $P$: bi quan).",
         "Trọng số của $M$ là $4$, tổng trọng số $1+4+1=6$.", sref("it3180-mat-017", 18, "C4.3"), ["c4", "pert"], "STANDARD", None),
        ("it3180-ch-04", "it3180-tp-project-planning", "FORMULA",
         "Công thức tổng ngày công chức năng theo slide C4.3 tr. 20?",
         "$$E_{\\text{total}} = (0.5 + 1 + 2 + 1 + 2 + 1)\\frac{C}{P} = 7.5\\frac{C}{P}$$\n($C$: độ phức tạp, $P$: năng suất).",
         "PT 0.5, TK 1, FE 2+1, BE 2+1.", sref("it3180-mat-017", 20, "C4.3"), ["c4", "estimation"], "STANDARD", None),
        ("it3180-ch-04", "it3180-tp-project-planning", "DIAGRAM",
         "Khi rút ngắn 1 tác vụ trên đường găng của mạng PERT/CPM, điều gì có thể ngăn tổng thời gian giảm đúng bằng mức rút?",
         "Một **nhánh song song khác** có thể trở thành **đường găng mới**! Ví dụ nhánh 1 = 20 ngày, nhánh 2 = 18 ngày: rút nhánh 1 đi 5 ngày (còn 15) thì tổng thời gian vẫn là **18 ngày** (chỉ giảm **2** ngày).",
         "Luôn tính lại TẤT CẢ các đường đi sau khi rút ngắn!", sref("it3180-mat-080", 5, "Đề mẫu 20252", "DIAGRAM"), ["c4", "diagram", "cpm"], "ADVANCED",
         figref("it3180-fig-m80-p05-01", "Sơ đồ mạng công việc PERT/CPM", "Minh họa mạng công việc từ đề mẫu `20252` (`it3180-mat-080`, tr. 5).", "CHART")),
        ("it3180-ch-04", "it3180-tp-risk-management", "FORMULA",
         "Công thức Mức phơi nhiễm rủi ro (Risk Exposure) là gì?",
         "$$RE = P \\times I$$\n($P \\in [0, 1]$: xác suất xảy ra, $I$: mức tác động/thiệt hại). Dùng $RE$ để **xếp hạng ưu tiên** rủi ro và tính quỹ dự phòng.",
         "Không xếp hạng chỉ bằng xác suất $P$!", sref("it3180-mat-018", 14, "C4.4"), ["c4", "risk"], "FOUNDATION", None),
        ("it3180-ch-04", "it3180-tp-risk-management", "CONFUSABLE",
         "Phân biệt 4 chiến lược ứng phó rủi ro trên slide C4.4 tr. 17–18?",
         "- **Avoid (Tránh):** bỏ/đổi yêu cầu, dùng công nghệ quen ($P\\to 0$).\n- **Transfer (Chuyển):** mua mô-đun có sẵn, thuê ngoài, bảo hiểm.\n- **Mitigate (Giảm thiểu):** đào tạo, làm prototype giảm $P$ hoặc $I$.\n- **Accept (Chấp nhận):** không đổi kế hoạch, lập dự phòng.",
         "A – T – M – A.", sref("it3180-mat-018", 17, "C4.4"), ["c4", "risk-response"], "STANDARD", None),

        # ---- CH 5 (9 cards) ----
        ("it3180-ch-05", "it3180-tp-scm-concepts", "TERM",
         "Hạng mục cấu hình phần mềm (SCI) bao gồm những gì?",
         "Bất kỳ thực thể nào được đưa vào quản lý cấu hình: **mã nguồn, tài liệu (SRS, SDD, kế hoạch), test case, dữ liệu test, script build, thư viện** — **KHÔNG chỉ mã nguồn!**",
         "Slide C5.1 tr. 16.", sref("it3180-mat-019", 16, "C5.1"), ["c5", "sci"], "FOUNDATION", None),
        ("it3180-ch-05", "it3180-tp-scm-concepts", "CONCEPT",
         "Đường cơ sở (Baseline) trong SCM là gì? Có được thay đổi không?",
         "Là một mốc đặc tả/sản phẩm đã được **rà soát và phê duyệt chính thức**. **CÓ thể thay đổi**, nhưng **CHỈ thông qua quy trình kiểm soát thay đổi chính thức (CCB)**.",
         "Không phải 'bất biến vĩnh viễn'.", sref("it3180-mat-019", 20, "C5.1"), ["c5", "baseline"], "FOUNDATION", None),
        ("it3180-ch-05", "it3180-tp-scm-concepts", "TERM",
         "4 nhiệm vụ cốt lõi của quy trình Quản lý cấu hình (SCM)?",
         "1. Nhận diện cấu hình (*Identification*)\n2. Kiểm soát thay đổi & phiên bản (*Change/Version Control*)\n3. Báo cáo trạng thái (*Status Accounting*)\n4. Kiểm toán cấu hình (*Audit*).",
         "I – C – S – A.", sref("it3180-mat-020", 9, "C5.2"), ["c5", "scm-process"], "STANDARD", None),
        ("it3180-ch-05", "it3180-tp-scm-concepts", "TERM",
         "Vai trò của CCB (Change Control Board) là gì?",
         "Hội đồng đánh giá tác động kỹ thuật, chi phí, tiến độ của yêu cầu thay đổi (*Change Request*) để quyết định **phê duyệt, từ chối hoặc trì hoãn**.",
         "Cửa gác kiểm soát Baseline.", sref("it3180-mat-020", 15, "C5.2"), ["c5", "ccb"], "FOUNDATION", None),
        ("it3180-ch-05", "it3180-tp-version-control", "CONFUSABLE",
         "Phân biệt Revision và Variant trong quản lý phiên bản?",
         "- **Revision:** bản sửa đổi nối tiếp **theo thời gian**, thay thế bản cũ (`1.2 → 1.3`).\n- **Variant:** các biến thể tồn tại **song song** cho nền tảng/cấu hình khác nhau (Windows vs macOS).",
         "Tuần tự vs Song song.", sref("it3180-mat-021", 6, "C5.3"), ["c5", "revision", "variant"], "STANDARD", None),
        ("it3180-ch-05", "it3180-tp-version-control", "DIAGRAM",
         "Quan sát sơ đồ phiên bản từ `1.2` tách ra `1.3` và `2.0` — thao tác này gọi là gì?",
         "**Phân nhánh (Branching)** — tạo dòng phát triển song song độc lập (ví dụ nhánh bảo trì `1.3` và nhánh tính năng lớn `2.0`). Khi gộp lại gọi là **Merging**.",
         "Nhìn 1 nút cha rẽ ra 2 nhánh.", sref("it3180-mat-064", 99, "Quiz C5", "DIAGRAM"), ["c5", "diagram", "branch"], "FOUNDATION",
         figref("it3180-fig-m64-p99-01", "Cây phiên bản phân nhánh 1.2 -> 1.3 và 2.0", "Minh họa phân nhánh phiên bản (`it3180-mat-064`, tr. 99).", "ILLUSTRATION")),
        ("it3180-ch-05", "it3180-tp-version-control", "CONFUSABLE",
         "So sánh CVCS (SVN) và DVCS (Git)?",
         "- **CVCS:** 1 server trung tâm lưu lịch sử (**SPOF**, cần mạng khi commit).\n- **DVCS (Git):** **mỗi máy** chứa bản sao đầy đủ lịch sử, commit/branch **offline cực nhanh**, dễ khôi phục.",
         "Centralized vs Distributed.", sref("it3180-mat-021", 12, "C5.3"), ["c5", "cvcs", "dvcs"], "FOUNDATION", None),
        ("it3180-ch-05", "it3180-tp-version-control", "FORMULA",
         "Quy tắc Semantic Versioning (`MAJOR.MINOR.PATCH`): khi nào tăng `MAJOR`?",
         "Tăng **`MAJOR`** (và reset `MINOR = 0, PATCH = 0`) khi có thay đổi lớn về chức năng/API **làm mất tương thích ngược (*breaking change*)**.\n(`MINOR`: thêm tính năng tương thích ngược; `PATCH`: sửa lỗi).",
         "Đề mẫu `20252` tr. 2.", sref("it3180-mat-021", 22, "C5.3"), ["c5", "semver"], "FOUNDATION", None),
        ("it3180-ch-05", "it3180-tp-version-control", "CONFUSABLE",
         "Phân biệt `git fetch`, `git pull`, `git log -p` và `.gitignore`?",
         "- `git fetch`: tải thay đổi từ remote, **KHÔNG** tự merge.\n- `git pull`: = `git fetch` + `git merge`.\n- `git log -p`: xem commit **kèm diff chi tiết từng thay đổi**.\n- `.gitignore`: liệt kê file/thư mục **không cho Git theo dõi**.",
         "Hai lệnh `log -p` & `.gitignore` đều ra ở đề mẫu `20252`!", sref("it3180-mat-022", 16, "C5.4"), ["c5", "git"], "STANDARD", None),

        # ---- CH 6 (9 cards) ----
        ("it3180-ch-06", "it3180-tp-requirements-basics", "CONFUSABLE",
         "Phân biệt Yêu cầu chức năng (FR) và Yêu cầu phi chức năng (NFR)?",
         "- **FR:** hệ thống **làm gì** (tính năng, dịch vụ cụ thể).\n- **NFR:** làm **tốt thế nào / ràng buộc** (hiệu năng, bảo mật, độ tin cậy, bảo trì, khả chuyển, chuẩn pháp lý). *Lưu ý:* NFR ảnh hưởng toàn cục kiến trúc!",
         "Bảo trì, khả chuyển, đúng đắn đều là NFR!", sref("it3180-mat-023", 18, "C6.1"), ["c6", "fr", "nfr"], "FOUNDATION", None),
        ("it3180-ch-06", "it3180-tp-requirements-basics", "CONCEPT",
         "Kỹ thuật thu thập yêu cầu nào hiệu quả nhất để phát hiện yêu cầu ngầm ẩn (tacit/social)?",
         "**Quan sát thực địa / Dân tộc học (*Ethnography*)** — nhà phân tích quan sát trực tiếp cách nhân viên làm việc hằng ngày để phát hiện thói quen/quy tắc họ quên kể khi phỏng vấn.",
         "Không phải phỏng vấn hay bảng hỏi.", sref("it3180-mat-024", 11, "C6.2"), ["c6", "elicitation"], "STANDARD", None),
        ("it3180-ch-06", "it3180-tp-requirements-basics", "TERM",
         "Khả năng truy vết yêu cầu (Requirements Traceability) là gì?",
         "Khả năng theo dõi **nguồn gốc** yêu cầu (ai đề xuất) và liên kết xuôi–ngược giữa **Yêu cầu (SRS) ↔ Thiết kế ↔ Mã nguồn ↔ Test case**.",
         "Dùng ma trận truy vết (RTM).", sref("it3180-mat-024", 20, "C6.2"), ["c6", "traceability"], "STANDARD", None),
        ("it3180-ch-06", "it3180-tp-use-case-modeling", "CONFUSABLE",
         "Phân biệt chiều mũi tên và ngữ nghĩa `<<include>>` vs `<<extend>>` trong UML2?",
         "- **`<<include>>`:** `Base ⇢ Included` — **BẮT BUỘC** gọi mỗi khi Base chạy.\n- **`<<extend>>`:** `Extending ⇢ Base` — **TÙY CHỌN** chèn thêm tại *extension point* (Base không biết Extending tồn tại!).",
         "Đừng nhầm `<<extend>>` với kế thừa!", sref("it3180-mat-027", 24, "C6.5"), ["c6", "include", "extend"], "FOUNDATION", None),
        ("it3180-ch-06", "it3180-tp-use-case-modeling", "DIAGRAM",
         "Với sơ đồ quan hệ `<<include>>` chuẩn UML2 bên dưới (`A --<<include>>--> B`), phát biểu nào đúng về tính thực thi?",
         "Mỗi lần thực hiện `A` (**Base UC**), hành vi của `B` (**Included UC**) **bắt buộc** được chèn vào và thực thi. `A` không hoàn chỉnh nếu thiếu `B`.",
         "Kiểm tra chiều mũi tên nét đứt.", sref("it3180-mat-068", 1, "GK 20231", "DIAGRAM"), ["c6", "diagram", "include"], "STANDARD",
         figref("it3180-fig-m68-p01-01", "Sơ đồ <<include>> UML2", "Quan hệ `<<include>>` chuẩn UML2 (`it3180-mat-068`, tr. 1).", "UML_DIAGRAM")),
        ("it3180-ch-06", "it3180-tp-use-case-modeling", "DIAGRAM",
         "Với sơ đồ quan hệ `<<extend>>` chuẩn UML2 bên dưới, Use Case mở rộng có bắt buộc chạy mỗi lần Base chạy không?",
         "**KHÔNG!** Trong `<<extend>>` (`Ext ⇢ Base`), Use Case mở rộng chỉ chạy **tùy chọn** khi thỏa điều kiện tại *extension point*; Base vẫn chạy hoàn chỉnh độc lập.",
         "Mũi tên `<<extend>>` chĩa vào Base.", sref("it3180-mat-068", 2, "GK 20231", "DIAGRAM"), ["c6", "diagram", "extend"], "STANDARD",
         figref("it3180-fig-m68-p02-01", "Sơ đồ <<extend>> UML2", "Quan hệ `<<extend>>` chuẩn UML2 (`it3180-mat-068`, tr. 2).", "UML_DIAGRAM")),
        ("it3180-ch-06", "it3180-tp-use-case-modeling", "CONCEPT",
         "Mẹo tìm tập Use Case mà một Actor có thể giao tiếp khi có kế thừa (UML2)?",
         "**Actor đi LÊN (lấy cha/ông), Use Case đi XUỐNG (lấy con/cháu)!**\n- `C —▷ B` và `B — Y` ⇒ `C` giao tiếp được với `Y`.\n- `A — X` và `Y —▷ X` ⇒ `A` giao tiếp được với `Y`.",
         "Giám đốc (nhiều quyền) kế thừa Thư ký (ít quyền).", sref("it3180-mat-027", 22, "C6.5"), ["c6", "generalization"], "ADVANCED", None),
        ("it3180-ch-06", "it3180-tp-activity-dfd-modeling", "CONCEPT",
         "Nêu 3 luật cấm kết nối Data Flow trong Biểu đồ luồng dữ liệu (DFD)?",
         "Mọi *Data Flow* phải nối với **≥ 1 Process**! Do đó **CẤM**:\n1. `External Entity → External Entity`\n2. `Data Store → Data Store`\n3. `External Entity ↔ Data Store` trực tiếp.",
         "Data Store chỉ lưu trữ, không tự xử lý.", sref("it3180-mat-026", 7, "C6.4"), ["c6", "dfd"], "FOUNDATION", None),
        ("it3180-ch-06", "it3180-tp-activity-dfd-modeling", "CONFUSABLE",
         "Phân biệt Decision/Merge (hình thoi) với Fork/Join (thanh đậm) trong Activity Diagram?",
         "- **Decision/Merge (◇):** rẽ nhánh / hội tụ **có điều kiện** (chỉ **1** nhánh chạy).\n- **Fork/Join (▬):** tách / đồng bộ **xử lý SONG SONG đồng thời** (Join đợi **tất cả** luồng vào hoàn tất!).",
         "Từ khóa 'đồng thời' = Fork/Join.", sref("it3180-mat-028", 12, "C6.6"), ["c6", "activity"], "FOUNDATION", None),

        # ---- CH 7 (9 cards) ----
        ("it3180-ch-07", "it3180-tp-design-concepts", "CONFUSABLE",
         "Nguyên tắc vàng giữa Cohesion và Coupling trong thiết kế mô-đun là gì?",
         "**High Cohesion (gắn kết TRONG mô-đun CAO) — Low Coupling (phụ thuộc GIỮA các mô-đun THẤP)**.\nGiúp mô-đun độc lập, dễ hiểu, dễ test và dễ bảo trì.",
         "Slide C7.2 tr. 18–19.", sref("it3180-mat-033", 18, "C7.2"), ["c7", "cohesion", "coupling"], "FOUNDATION", None),
        ("it3180-ch-07", "it3180-tp-design-concepts", "TERM",
         "Mức Cohesion nào tốt nhất / kém nhất? Mức Coupling nào tốt nhất / kém nhất?",
         "- **Cohesion:** tốt nhất = **Functional**, kém nhất = **Coincidental**.\n- **Coupling:** tốt nhất = **Data** (hoặc *Message*), kém nhất = **Content** (kế tiếp là **Common** — biến toàn cục).",
         "Nhớ 2 đầu mút của cả 2 thang!", sref("it3180-mat-033", 19, "C7.2"), ["c7", "cohesion", "coupling"], "STANDARD", None),
        ("it3180-ch-07", "it3180-tp-design-concepts", "CONFUSABLE",
         "Phân biệt 4 dấu hiệu thiết kế xấu: Rigidity, Fragility, Immobility, Viscosity?",
         "- **Rigidity:** khó sửa (kéo dây chuyền).\n- **Fragility:** sửa 1 nơi **gây lỗi ở nơi khác** *(đề mẫu `20252`!)*.\n- **Immobility:** khó tách tái sử dụng.\n- **Viscosity:** làm đúng thiết kế khó hơn làm tắt.",
         "Fragile = dễ vỡ.", sref("it3180-mat-033", 14, "C7.2"), ["c7", "design-smells"], "STANDARD", None),
        ("it3180-ch-07", "it3180-tp-design-concepts", "DIAGRAM",
         "Trong biểu đồ lớp UML (`Whole ◆— Part` vs `Whole ◇— Part`), đầu hình thoi đặt ở đâu và khác nhau gì?",
         "Đầu hình thoi **luôn đặt ở phía Toàn thể (Whole)**.\n- **Aggregation (◇ rỗng):** Part sống độc lập khi Whole xóa.\n- **Composition (◆ đặc):** Whole bị xóa → **Part bị xóa theo**.",
         "Ví dụ: `Invoice ◆— LineItem` vs `Library ◇— Book`.", sref("it3180-mat-060", 3, "Quiz GK 20242", "DIAGRAM"), ["c7", "diagram", "composition"], "FOUNDATION",
         figref("it3180-fig-m60-p03-01", "Quan hệ lớp A và B", "Đọc đầu hình thoi trong biểu đồ lớp (`it3180-mat-060`, tr. 3).", "UML_DIAGRAM")),
        ("it3180-ch-07", "it3180-tp-design-concepts", "CONCEPT",
         "Chia phần mềm thành CÀNG NHIỀU mô-đun nhỏ thì tổng chi phí có luôn giảm không?",
         "**KHÔNG!** Khi số mô-đun $m$ quá lớn, chi phí từng mô-đun giảm nhưng **chi phí tích hợp & giao tiếp tăng vọt** → tồn tại **vùng số mô-đun tối ưu $m^*$** ở giữa.",
         "$C_{\\text{total}}(m) = C_{\\text{dev}}(m) + C_{\\text{int}}(m)$.", sref("it3180-mat-033", 14, "C7.2"), ["c7", "modularity"], "STANDARD", None),
        ("it3180-ch-07", "it3180-tp-architecture-design", "DIAGRAM",
         "So sánh vai trò 3 thành phần trong kiến trúc MVC và nhận diện kiến trúc Component (`BankService`)?",
         "- **Model:** dữ liệu & logic nghiệp vụ.\n- **View:** hiển thị giao diện.\n- **Controller:** nhận input & điều phối.\n- Trên **Component Diagram**, giao diện cung cấp là hình tròn (**lollipop**), giao diện yêu cầu là hình bán nguyệt (**socket**).",
         "Xem hình Component Diagram đáp án `20242`.", sref("it3180-mat-078", 2, "Đáp án CK 20242", "DIAGRAM"), ["c7", "diagram", "component"], "STANDARD",
         figref("it3180-fig-m78-p02-01", "Sơ đồ Component Diagram BankService", "Đáp án chính thức cuối kỳ 20242 (`it3180-mat-078`, tr. 2).", "UML_DIAGRAM")),
        ("it3180-ch-07", "it3180-tp-architecture-design", "CONCEPT",
         "Mẫu thiết kế Composite Pattern dùng cho bài toán nào?",
         "Tổ chức đối tượng thành **cấu trúc cây** (vd. thư mục chứa tập tin & thư mục con; bức tranh chứa hình & nhóm hình) để xử lý đối tượng đơn và nhóm **một cách thống nhất**.",
         "Ra ở cả `m64-p174` và đề mẫu `20252` câu 38!", sref("it3180-mat-034", 20, "C7.3"), ["c7", "composite"], "STANDARD", None),
        ("it3180-ch-07", "it3180-tp-ui-design", "CONCEPT",
         "Nêu 3 quy tắc vàng trong thiết kế giao diện người dùng (UI)?",
         "1. **Đặt người dùng vào vị trí kiểm soát / trung tâm**\n2. **Giảm tải bộ nhớ người dùng**\n3. **Giao diện nhất quán (*consistent*)**.\n*(Bẫy: 'tương tác đa dạng' KHÔNG thuộc 3 quy tắc này!)*",
         "Quiz 100 câu p.2.", sref("it3180-mat-036", 10, "C7.5"), ["c7", "ui"], "FOUNDATION", None),
        ("it3180-ch-07", "it3180-tp-ui-design", "DIAGRAM",
         "Trên bố cục màn hình đọc trái→phải, vùng nào dễ tìm thấy thông tin nhất? Và Mockup khác Prototype thế nào?",
         "- Vùng **góc trên bên trái** dễ nhìn thấy nhất (mẫu quét mắt **F / Z**).\n- **Mockup:** hình ảnh **tĩnh** (bố cục, màu sắc, nhãn).\n- **Prototype:** mẫu **có tương tác** (nhấn chuyển màn).",
         "Liên hệ vị trí logo & tiêu đề web.", sref("it3180-mat-064", 168, "Quiz C7", "DIAGRAM"), ["c7", "diagram", "ui"], "FOUNDATION",
         figref("it3180-fig-m64-p168-01", "Sơ đồ vùng nhìn trên màn hình UI", "Phân bố mức chú ý thị giác trên bố cục màn hình (`it3180-mat-064`, tr. 168).", "ILLUSTRATION")),

        # ---- CH 8 (9 cards) ----
        ("it3180-ch-08", "it3180-tp-construction-style", "CONCEPT",
         "4 nguyên tắc cốt lõi của Xây dựng phần mềm (Software Construction)?",
         "1. **Tối thiểu hóa độ phức tạp**\n2. **Dự liệu thay đổi** (*Anticipating change*)\n3. **Xây dựng để kiểm chứng** (*Constructing for verification*)\n4. **Tái sử dụng & áp dụng tiêu chuẩn**.",
         "Giảm phức tạp là số 1.", sref("it3180-mat-040", 5, "C8.1"), ["c8", "construction"], "FOUNDATION", None),
        ("it3180-ch-08", "it3180-tp-construction-style", "CONCEPT",
         "Chú thích (comment) trong mã nguồn tốt nên giải thích điều gì?",
         "Giải thích **TẠI SAO (*Why*)** — ý định thiết kế, giả định nghiệp vụ, ràng buộc biên; **KHÔNG** lặp lại hiển nhiên dòng code đang làm gì và không dùng comment để che code đặt tên tệ.",
         "Why > What.", sref("it3180-mat-041", 10, "C8.2"), ["c8", "comment"], "FOUNDATION", None),
        ("it3180-ch-08", "it3180-tp-construction-style", "TERM",
         "Lỗi `dangling else` khi viết code là gì và cách phòng tránh (Slide C8.2 tr. 14)?",
         "Khi lồng nhiều `if` **thiếu ngoặc nhọn `{ }`** dù thụt lề đánh lừa mắt, `else` luôn gắn với **`if` gần nhất**. Cách tránh: **luôn dùng `{ }` rõ ràng** và thụt lề chuẩn.",
         "Slide C8.2 tr. 14 ví dụ `month == FEB`.", sref("it3180-mat-041", 14, "C8.2"), ["c8", "style"], "STANDARD", None),
        ("it3180-ch-08", "it3180-tp-construction-style", "TERM",
         "Giải thích 3 nguyên tắc viết mã sạch: DRY, KISS, YAGNI?",
         "- **DRY:** *Don't Repeat Yourself* (tránh lặp logic).\n- **KISS:** *Keep It Simple, Stupid* (giữ đơn giản).\n- **YAGNI:** *You Aren't Gonna Need It* (không xây sẵn thứ chưa cần).",
         "3 từ viết tắt kinh điển của Clean Code.", sref("it3180-mat-041", 6, "C8.2"), ["c8", "dry-kiss"], "FOUNDATION", None),
        ("it3180-ch-08", "it3180-tp-refactoring", "CONCEPT",
         "Định nghĩa chuẩn của Tái cấu trúc mã nguồn (Refactoring)?",
         "Cải thiện **cấu trúc bên trong** của mã nguồn (dễ đọc, gọn, dễ bảo trì) **MÀ KHÔNG làm thay đổi hành vi quan sát được bên ngoài**.",
         "Dirty code → Clean code, giữ nguyên I/O!", sref("it3180-mat-042", 6, "C8.3"), ["c8", "refactoring"], "FOUNDATION", None),
        ("it3180-ch-08", "it3180-tp-refactoring", "CONFUSABLE",
         "Code Smell có phải là lỗi biên dịch / bug làm chương trình sai kết quả không?",
         "**KHÔNG!** *Code Smell* (Martin Fowler) là **dấu hiệu bề mặt** cho thấy có vấn đề thiết kế sâu bên trong — chương trình **vẫn chạy đúng** nhưng khó hiểu và tốn công bảo trì.",
         "Slide C8.3 tr. 12.", sref("it3180-mat-042", 12, "C8.3"), ["c8", "code-smell"], "FOUNDATION", None),
        ("it3180-ch-08", "it3180-tp-refactoring", "TERM",
         "Feature Envy là Code Smell gì và Refactor bằng kỹ thuật nào?",
         "Một phương thức của lớp A **truy cập dữ liệu/hàm của lớp B nhiều hơn chính lớp A**.\n→ Xử lý bằng **`Move Method`** (chuyển phương thức sang lớp B).",
         "Envy = ghen tị dữ liệu lớp khác.", sref("it3180-mat-042", 14, "C8.3"), ["c8", "feature-envy"], "STANDARD", None),
        ("it3180-ch-08", "it3180-tp-refactoring", "CONCEPT",
         "Điều kiện an toàn bắt buộc trước và sau khi thực hiện Refactoring là gì?",
         "Phải có **bộ kiểm thử tự động (Unit Tests)** chạy **pass** cả trước và sau từng bước refactoring nhỏ để đảm bảo hành vi ngoài không bị phá vỡ.",
         "Regression safety net.", sref("it3180-mat-042", 16, "C8.3"), ["c8", "unit-test"], "STANDARD", None),
        ("it3180-ch-08", "it3180-tp-refactoring", "CONCEPT",
         "Rà soát mã nguồn (Code Review) do ai thực hiện và mang lại lợi ích gì (Slide C8.3 tr. 18)?",
         "Do **một người/nhóm KHÁC tác giả** thực hiện. Lợi ích: phát hiện lỗi/smell sớm trước khi chạy test, đảm bảo tuân thủ *coding convention* và **chia sẻ tri thức** trong nhóm.",
         "Là kỹ thuật kiểm thử tĩnh (static).", sref("it3180-mat-042", 18, "C8.3"), ["c8", "code-review"], "FOUNDATION", None),

        # ---- CH 9 (9 cards) ----
        ("it3180-ch-09", "it3180-tp-sqa-concepts", "CONFUSABLE",
         "Phân biệt Verification và Validation (Boehm — Slide C9.1 tr. 8)?",
         "- **Verification (Xác minh):** *'Are we building the product right?'* — đúng **đặc tả/quy cách**.\n- **Validation (Thẩm định):** *'Are we building the right product?'* — đúng **nhu cầu thực của khách hàng**.",
         "Product right vs Right product!", sref("it3180-mat-044", 8, "C9.1"), ["c9", "vv"], "FOUNDATION", None),
        ("it3180-ch-09", "it3180-tp-sqa-concepts", "CONFUSABLE",
         "Phân biệt chuỗi Error → Fault (Bug/Defect) → Failure?",
         "- **Error (Mistake):** sai lầm của **con người**.\n- **Fault (Defect/Bug):** khiếm khuyết **trong mã/tài liệu**.\n- **Failure:** hành vi sai lệch **khi chạy** phần mềm.",
         "Người → Mã → Chạy.", sref("it3180-mat-044", 11, "C9.1"), ["c9", "fault-failure"], "FOUNDATION", None),
        ("it3180-ch-09", "it3180-tp-sqa-concepts", "CONFUSABLE",
         "Phân biệt Stub và Driver trong kiểm thử tích hợp (Integration Testing)?",
         "- **Stub:** dùng trong **Top-down**, giả lập **mô-đun CON** chưa code.\n- **Driver:** dùng trong **Bottom-up**, giả lập **mô-đun CHA** gọi & truyền dữ liệu xuống con.",
         "Top-down = **S**tub; Bottom-up = **D**river.", sref("it3180-mat-044", 12, "C9.1"), ["c9", "stub", "driver"], "FOUNDATION", None),
        ("it3180-ch-09", "it3180-tp-sqa-concepts", "CONFUSABLE",
         "Phân biệt Alpha Testing, Beta Testing và Regression Testing?",
         "- **Alpha:** test chấp nhận **tại hãng phát triển** (có giám sát).\n- **Beta:** test **tại môi trường khách hàng thật**.\n- **Regression:** chạy lại test cũ **sau sửa đổi** để chắc chắn không làm hỏng tính năng cũ.",
         "Nơi thực hiện: nội bộ vs khách hàng.", sref("it3180-mat-044", 13, "C9.1"), ["c9", "alpha-beta", "regression"], "FOUNDATION", None),
        ("it3180-ch-09", "it3180-tp-whitebox-testing", "FORMULA",
         "Viết 3 công thức tính độ phức tạp Cyclomatic (McCabe) $V(G)$?",
         "$$V(G) = E - N + 2 = P + 1 = R$$\n($E$: cạnh, $N$: đỉnh, $P$: đỉnh quyết định nhị phân, $R$: miền **kể cả miền ngoài**).",
         "Cho biết số đường dẫn độc lập cơ sở.", sref("it3180-mat-045", 14, "C9.2"), ["c9", "cyclomatic"], "FOUNDATION", None),
        ("it3180-ch-09", "it3180-tp-whitebox-testing", "DIAGRAM",
         "Trong CFG của hàm `kq(qt, ck)` (`qt*0.3+ck*0.7 < 4`, rồi `qt < 3 || ck < 3`), tại sao test `<2, 3>` KHÔNG phủ được nhánh `qt < 3`?",
         "Vì `2*0.3 + 3*0.7 = 2.7 < 4` nên hàm **thoát ngay ở `if` đầu tiên**! Để đi tới nhánh `True` của `if` thứ hai, phải chọn ví dụ **`<2, 8>`** (`6.2 >= 4` và `qt = 2 < 3`).",
         "Luôn kiểm tra điều kiện phía trên = False!", sref("it3180-mat-061", 193, "Quiz C9", "DIAGRAM"), ["c9", "diagram", "cfg"], "ADVANCED",
         figref("it3180-fig-m61-p193-01", "CFG hàm kq(qt, ck)", "Đồ thị luồng điều khiển xét đạt môn (`it3180-mat-061`, tr. 193).", "CHART")),
        ("it3180-ch-09", "it3180-tp-whitebox-testing", "CONCEPT",
         "Đạt 100% bao phủ lệnh (Statement) có đảm bảo 100% bao phủ nhánh (Branch) không?",
         "**KHÔNG!** Chiều đúng là **100% Branch $\\Rightarrow$ 100% Statement** (vì `Path ⊇ Branch ⊇ Statement`). Ví dụ `if (x > 0) y = 1;` không có `else`: `x = 1` phủ 100% lệnh nhưng chỉ 50% nhánh.",
         "Thứ tự mạnh: Path > Branch > Statement.", sref("it3180-mat-046", 16, "C9.3"), ["c9", "coverage"], "STANDARD", None),
        ("it3180-ch-09", "it3180-tp-blackbox-testing", "DIAGRAM",
         "Trong bài toán Toán–Lý (`M, P >= 70` và `(M+P)/2 >= 80`), số test BVA chuẩn & Robust cho $n=2$ biến là bao nhiêu?",
         "- **BVA chuẩn:** $4n + 1 = 4(2) + 1 = \\mathbf{9}$ TC.\n- **Robust BVA:** $6n + 1 = 6(2) + 1 = \\mathbf{13}$ TC.\n- Chú ý ca `(65, 98)`: $TB = 81.5 \\ge 80$ nhưng **vẫn trượt** vì $M < 70$!",
         "Xem biểu đồ 2 chiều các đường biên `M=70, P=70, M+P=160`.", sref("it3180-mat-061", 201, "Quiz C9", "DIAGRAM"), ["c9", "diagram", "bva", "ep"], "STANDARD",
         figref("it3180-fig-m61-p201-01", "Phân miền tương đương Toán và Vật lý", "Đồ thị phân lớp tương đương 2 biến (`it3180-mat-061`, tr. 201).", "CHART")),
        ("it3180-ch-09", "it3180-tp-maintenance", "CONFUSABLE",
         "Kể tên 4 hình thái bảo trì phần mềm (Slide C9.8) — loại nào tốn nhiều chi phí nhất?",
         "1. **Corrective:** sửa lỗi bug.\n2. **Adaptive:** thích nghi **môi trường ngoài** (OS, CSDL, phần cứng, luật).\n3. **Perfective:** thêm tính năng mới, **tối ưu hiệu năng** (**lớn nhất ~50–65%!**).\n4. **Preventive:** phòng ngừa, refactoring cho tương lai.",
         "Không phải Corrective chiếm nhiều nhất!", sref("it3180-mat-051", 7, "C9.8"), ["c9", "maintenance"], "FOUNDATION", None),
    ]

    # Map chapter counter to stable ID `it3180-fc-<ch>-<seq>`
    ch_seq: dict[str, int] = {}
    cards: list[dict[str, Any]] = []
    for ch_id, tp_id, kind, front, back, hint, sr, tags, diff, fref in raw:
        if kind == "DEFINITION_FIX":
            kind = "CONCEPT"
        ch_num = ch_id.split("-")[-1]
        ch_seq[ch_num] = ch_seq.get(ch_num, 0) + 1
        fc_id = f"it3180-fc-{ch_num}-{ch_seq[ch_num]:03d}"
        card: dict[str, Any] = {
            "id": fc_id,
            "subjectId": "it3180",
            "chapterId": ch_id,
            "topicId": tp_id,
            "kind": kind,
            "front": front,
            "back": back,
            "sourceRef": sr,
            "tags": tags,
            "difficulty": diff,
        }
        if hint:
            card["hint"] = hint
        if fref:
            card["figureRef"] = fref
        cards.append(card)

    assert len(cards) == 81, f"Expected 81 flashcards, got {len(cards)}"
    return cards


LESSON_SELF_CHECK_IDS: dict[str, list[str]] = {
    "it3180-les-01-software-overview": [
        "it3180-q-m67-012",
        "it3180-q-m67-039",
        "it3180-q-m67-042",
    ],
    "it3180-les-02-lifecycle-process": [
        "it3180-q-f71-061",
        "it3180-q-lms-021",
        "it3180-q-lms-022",
    ],
    "it3180-les-03-process-models": [
        "it3180-q-m67-004",
        "it3180-q-m67-010",
        "it3180-q-m67-015",
    ],
    "it3180-les-04-agile-principles": [
        "it3180-q-m67-008",
        "it3180-q-m67-017",
        "it3180-q-m82-004",
    ],
    "it3180-les-05-scrum-process": [
        "it3180-q-m63-005",
        "it3180-q-f71-016",
        "it3180-q-f71-027",
    ],
    "it3180-les-06-project-planning": [
        "it3180-q-m67-031",
        "it3180-q-f71-039",
        "it3180-q-lms-096",
    ],
    "it3180-les-07-risk-management": [
        "it3180-q-f71-038",
        "it3180-q-lms-101",
        "it3180-q-lms-102",
    ],
    "it3180-les-08-scm-version-control": [
        "it3180-q-m67-043",
        "it3180-q-m67-045",
        "it3180-q-m82-012",
    ],
    "it3180-les-09-requirements-engineering": [
        "it3180-q-m63-013",
        "it3180-q-m67-001",
        "it3180-q-m67-030",
    ],
    "it3180-les-10-use-case-modeling": [
        "it3180-q-m82-008",
        "it3180-q-f71-005",
        "it3180-q-f71-026",
    ],
    "it3180-les-11-req-modeling-tools": [
        "it3180-q-m63-044",
        "it3180-q-m67-037",
        "it3180-q-f71-014",
    ],
    "it3180-les-12-design-architecture": [
        "it3180-q-m63-019",
        "it3180-q-m82-006",
        "it3180-q-f71-024",
    ],
    "it3180-les-13-ui-design": [
        "it3180-q-f71-003",
        "it3180-q-f71-047",
        "it3180-q-f71-086",
    ],
    "it3180-les-14-construction-refactoring": [
        "it3180-q-m63-009",
        "it3180-q-f71-019",
        "it3180-q-lms-268",
    ],
    "it3180-les-15-testing-whitebox-sqa": [
        "it3180-q-m63-010",
        "it3180-q-lms-283",
        "it3180-q-lms-287",
    ],
    "it3180-les-16-blackbox-maintenance": [
        "it3180-q-lms-297",
        "it3180-q-lms-298",
        "it3180-q-lms-300",
    ],
}


def main() -> int:
    import sys

    lessons_only = "--lessons-only" in sys.argv[1:]
    verify_numeric_examples()

    lessons = build_lessons_part1() + build_lessons_part2()

    # Cross-check lesson IDs & topic IDs against published chapters.json
    chapters = json.loads(CHAP_PATH.read_text(encoding="utf-8"))
    ch_ids = {c["id"] for c in chapters}
    tp_to_ch = {t["id"]: c["id"] for c in chapters for t in c["topics"]}
    declared_lesson_ids = {lid for c in chapters for t in c["topics"] for lid in t["lessonIds"]}
    actual_lesson_ids = {l["id"] for l in lessons}
    assert declared_lesson_ids == actual_lesson_ids, (
        f"Lesson ID mismatch! missing={declared_lesson_ids - actual_lesson_ids}, "
        f"extra={actual_lesson_ids - declared_lesson_ids}"
    )

    # Wire deterministic VERIFIED selfCheckQuestionIds (verified against questions.json if present)
    q_path = PACK_DIR / "questions.json"
    q_map: dict[str, dict[str, Any]] | None = (
        {q["id"]: q for q in json.loads(q_path.read_text(encoding="utf-8"))}
        if q_path.exists()
        else None
    )
    seen_sc: set[str] = set()
    for l in lessons:
        assert l["chapterId"] in ch_ids
        assert tp_to_ch[l["topicId"]] == l["chapterId"]
        sc_ids = list(LESSON_SELF_CHECK_IDS[l["id"]])
        assert 2 <= len(sc_ids) <= 3, f"Expected 2-3 selfCheckQuestionIds for {l['id']}"
        for qid in sc_ids:
            assert qid not in seen_sc, f"Duplicate selfCheckQuestionId across lessons: {qid}"
            seen_sc.add(qid)
            if q_map is not None:
                q = q_map.get(qid)
                assert q is not None, f"Missing selfCheckQuestionId {qid} in questions.json"
                assert q["verificationStatus"] == "VERIFIED", f"{qid} is {q['verificationStatus']}, not VERIFIED"
                assert q["chapterId"] == l["chapterId"], f"{qid} chapter mismatch for {l['id']}"
                assert q["topicId"] == l["topicId"], f"{qid} topic mismatch for {l['id']}"
        l["selfCheckQuestionIds"] = sc_ids

    # Check zero raw ASCII control characters (\x00-\x08, \x0b, \x0c, \x0e-\x1f) — catches bad LaTeX escapes like \frac -> \f
    bad_ctrl = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

    def write_json(name: str, obj: Any) -> int:
        text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
        assert not bad_ctrl.search(text), f"Control character detected in {name}!"
        p = PACK_DIR / name
        p.write_text(text, encoding="utf-8")
        return len(text)

    b_les = write_json("lessons.json", lessons)
    les_diags = sum(len(l["diagrams"]) for l in lessons)
    if lessons_only:
        print(
            f"OK (--lessons-only): lessons={len(lessons)} ({b_les:,}B, "
            f"diagrams={les_diags}, selfCheckIds={len(seen_sc)} VERIFIED)"
        )
        return 0

    cheatsheets = build_cheatsheets()
    flashcards = build_flashcards()
    for fc in flashcards:
        assert fc["chapterId"] in ch_ids
        assert tp_to_ch[fc["topicId"]] == fc["chapterId"]

    b_cs = write_json("cheatsheets.json", cheatsheets)
    b_fc = write_json("flashcards.json", flashcards)

    cs_entries = sum(len(g["entries"]) for cs in cheatsheets for g in cs["groups"])
    diag_cards = sum(1 for fc in flashcards if fc["kind"] == "DIAGRAM")
    print(
        f"OK: lessons={len(lessons)} ({b_les:,}B, diagrams={les_diags}, selfCheckIds={len(seen_sc)}), "
        f"cheatsheets={len(cheatsheets)} ({cs_entries} entries, {b_cs:,}B), "
        f"flashcards={len(flashcards)} ({diag_cards} DIAGRAM cards, {b_fc:,}B)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
