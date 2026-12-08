#!/usr/bin/env python3
"""
Deterministic generator for the IT3120 (Phân tích & Thiết kế Hệ thống / OOSAD)
theory pack shards:
  - public/packs/it3120/lessons.json      (14 lessons covering CH1..CH10)
  - public/packs/it3120/cheatsheets.json  (2 printable high-density cheat sheets)
  - public/packs/it3120/flashcards.json   (80 active-recall flashcards)

Reads `public/packs/it3120/chapters.json`, `public/packs/it3120/materials.json`,
and `.work/it3120/uml-and-figures.json` read-only to verify every chapterId,
topicId, materialId, pdfPage bound, and figure image file & dimensions.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = ROOT / "public" / "packs" / "it3120"
PUBLIC_DIR = ROOT / "public"
FIG_INDEX_PATH = ROOT / ".work" / "it3120" / "uml-and-figures.json"

MATERIALS: dict[str, dict[str, Any]] = {
    m["materialId"]: m
    for m in json.loads((PACK_DIR / "materials.json").read_text(encoding="utf-8"))
}

_fig_raw = json.loads(FIG_INDEX_PATH.read_text(encoding="utf-8"))
FIG_META: dict[str, dict[str, Any]] = {
    f["figureId"]: f for f in _fig_raw.get("figures", [])
}


def ref(
    material_id: str,
    pdf_page: int,
    evidence_type: str = "SLIDE",
    section: str | None = None,
) -> dict[str, Any]:
    mat = MATERIALS.get(material_id)
    assert mat is not None, f"Unknown materialId: {material_id}"
    pc = mat.get("pageCount") or 0
    assert 1 <= pdf_page <= pc, f"pdfPage {pdf_page} out of range 1..{pc} for {material_id}"
    out: dict[str, Any] = {
        "materialId": material_id,
        "pdfPage": pdf_page,
        "evidenceType": evidence_type,
    }
    if section:
        out["section"] = section
    return out


def fig(
    figure_id: str,
    alt: str,
    caption: str,
    kind: str = "UML_DIAGRAM",
    suffix: str = "",
) -> dict[str, Any]:
    meta = FIG_META.get(figure_id)
    assert meta is not None, f"Missing figure in uml-and-figures.json: {figure_id}"
    pub_path: str = meta["publicPath"]
    disk_path = PUBLIC_DIR / pub_path.lstrip("/")
    assert disk_path.is_file(), f"Missing PNG on disk: {disk_path}"
    mat_id = meta.get("materialId") or meta.get("canonicalMaterialId")
    page = int(meta.get("pdfPage") or meta.get("page"))
    return {
        "id": f"{figure_id}{suffix}",
        "src": pub_path,
        "alt": alt,
        "caption": caption,
        "kind": kind,
        "isDerivative": False,
        "sourceRef": ref(mat_id, page, "DIAGRAM"),
        "width": int(meta["width"]),
        "height": int(meta["height"]),
    }


def build_lessons() -> list[dict[str, Any]]:
    # Verify ROI / BEP / NPV worked calculation numerically inside Python!
    # Cash flow (triệu đồng): Year 0 = -100, Year 1 = +40, Year 2 = +50, Year 3 = +60, discount rate r = 10%
    cost0 = 100.0
    benefits = [40.0, 50.0, 60.0]
    total_benefit = sum(benefits)
    roi = (total_benefit - cost0) / cost0  # 0.50 = 50%
    assert abs(roi - 0.5) < 1e-9
    # Cumulative cash flow: Y0=-100, Y1=-60, Y2=-10, Y3=+50 (2 full negative years after Y0 -> Y1, Y2; turns positive in Y3)
    bep = 2 + (60.0 - 50.0) / 60.0  # 2.1667 năm
    assert abs(bep - (2 + 10.0 / 60.0)) < 1e-9
    r = 0.10
    pvs = [b / ((1 + r) ** (i + 1)) for i, b in enumerate(benefits)]
    npv = sum(pvs) - cost0
    assert abs(npv - 22.76483846731779) < 1e-6

    return [
        # ---------------- LESSON 01 (CH1) ----------------
        {
            "id": "it3120-les-01-system-sdlc-rup",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-01",
            "topicId": "it3120-tp-system-sdlc",
            "order": 1,
            "title": "Tổng quan hệ thống thông tin, SDLC, RUP và UML 2.0",
            "summary": "Nền tảng về hệ thống, hệ thống thông tin (HTTT), vòng đời phát triển SDLC, các mô hình phát triển phần mềm, tiến trình RUP (4 pha, 10 bước), tiếp cận hướng đối tượng và bức tranh tổng thể 13 biểu đồ UML 2.0.",
            "examPriority": "CORE",
            "objectives": [
                "Trình bày được định nghĩa, cấu trúc, môi trường, đầu vào/ra, trạng thái và hành vi của hệ thống và HTTT.",
                "So sánh được ưu/nhược điểm và hoàn cảnh áp dụng các mô hình SDLC (Waterfall, Prototyping, V-model, Evolutionary, Spiral, Unified, Agile).",
                "Nắm vững 4 pha và tiến trình 10 bước dựa trên RUP cùng nguyên tắc lặp–tăng trưởng, dẫn dắt bởi ca sử dụng.",
                "Phân biệt được 5 góc nhìn và 2 nhóm biểu đồ UML 2.0 (6 biểu đồ cấu trúc vs 7 biểu đồ hành vi) cùng các cơ chế mở rộng.",
            ],
            "foundations": [
                "Hệ thống (System) là một tập hợp các phần tử tương tác lẫn nhau hướng tới mục tiêu chung, tách biệt với môi trường bên ngoài qua biên hệ thống và trao đổi thông qua đầu vào (input) – đầu ra (output). Hệ thống thông tin (Information System) tích hợp con người, quy trình, dữ liệu, phần cứng và phần mềm để thu thập, lưu trữ, xử lý và cung cấp thông tin hỗ trợ vận hành và ra quyết định.",
                "Phát triển hệ thống tuân theo vòng đời SDLC gồm các pha chính: Lập kế hoạch, Phân tích, Thiết kế, Cài đặt và Vận hành/Bảo trì. Trong học phần IT3120, tiến trình tham chiếu trọng tâm là RUP (Rational Unified Process) — một tiến trình mô hình hóa lặp và tăng trưởng (iterative & incremental) dẫn dắt bởi ca sử dụng (use-case driven), lấy kiến trúc làm trung tâm (architecture-centric), sử dụng UML làm ngôn ngữ trực quan hóa.",
                "Khác với tiếp cận cấu trúc (Structured — phân rã hàm/chức năng, tách biệt dữ liệu và xử lý bằng DFD/ERD), tiếp cận hướng đối tượng (OOSAD) đóng gói dữ liệu và hành vi trong cùng một đối tượng/lớp, giúp mô hình bám sát miền bài toán thực tế, dễ tái sử dụng và giảm khoảng cách ngữ nghĩa khi chuyển sang ngôn ngữ lập trình OOP.",
            ],
            "definitions": [
                {
                    "term": "Hệ thống (System)",
                    "definition": "Tập hợp các thành phần có liên kết và tương tác với nhau trong một ranh giới xác định để thực hiện mục tiêu chung.",
                    "note": "Trạng thái là tập giá trị tại một thời điểm; hành vi là cách hệ thống phản ứng (ánh xạ đầu vào → đầu ra).",
                },
                {
                    "term": "RUP (Rational Unified Process)",
                    "definition": "Tiến trình phát triển phần mềm hướng đối tượng lặp và tăng trưởng, sử dụng UML để mô hình hóa. Lưu ý: RUP là một tiến trình (process), KHÔNG phải một chuẩn (standard) hay ngôn ngữ.",
                    "note": "Gồm 4 pha: Khởi đầu (Inception), Triển khai/Tinh chế (Elaboration), Xây dựng (Construction), Chuyển giao (Transition).",
                },
                {
                    "term": "UML (Unified Modeling Language)",
                    "definition": "Ngôn ngữ mô hình hóa đồ họa hợp nhất dùng để trực quan hóa, đặc tả, xây dựng và tài liệu hóa các thành phần của hệ thống phần mềm.",
                    "note": "Ra đời từ hợp nhất phương pháp của Rumbaugh, Booch (10/1994) và Jacobson (Three Amigos).",
                },
                {
                    "term": "Khuôn dập (Stereotype)",
                    "definition": "Cơ chế mở rộng UML đặt trong dấu ngoặc kép góc `<<...>>` (hoặc biểu tượng riêng) nhằm tạo loại phần tử mô hình mới từ phần tử có sẵn.",
                    "symbol": "<<stereotype>>",
                },
                {
                    "term": "Giá trị gán nhãn (Tagged Value) & Ràng buộc (Constraint)",
                    "definition": "Thông tin thuộc tính mở rộng hoặc điều kiện hạn chế bổ sung cho phần tử UML, đặt trong cặp ngoặc nhọn `{...}`.",
                    "symbol": "{nhãn = giá trị}",
                },
            ],
            "keyPoints": [
                "RUP KHÔNG phải là một chuẩn cố định mà là tiến trình linh hoạt gồm **4 pha** (Inception, Elaboration, Construction, Transition) và **tiến trình 10 bước** từ Nghiên cứu sơ bộ → Đặc tả UC → MHH lĩnh vực → Xác định lớp → MHH tương tác → MHH ứng xử → Nguyên mẫu UI → Thiết kế HT → Thiết kế chi tiết → Cài đặt.",
                "Agile Manifesto nhấn mạnh: Cá nhân & tương tác hơn quy trình & công cụ; phần mềm chạy được hơn tài liệu đầy đủ; cộng tác khách hàng hơn đàm phán hợp đồng; phản hồi thay đổi hơn bám sát kế hoạch.",
                "UML 2.0 (theo slide `l01` tr. 51) gồm **13 biểu đồ**: **6 cấu trúc** (Class, Object, Deployment, Package, Component, Composite Structure) và **7 hành vi** (Use Case, Activity, State Machine, Sequence, Communication, Timing, Interaction Overview). *(Ghi chú: UML 2.2/2.5 bổ sung thêm Profile Diagram thành 14 biểu đồ.)*",
                "5 góc nhìn của UML: Góc nhìn ca sử dụng (trung tâm), Góc nhìn thiết kế/logic, Góc nhìn quá trình (process), Góc nhìn thực thi (implementation), Góc nhìn bố trí/triển khai (deployment).",
                "5 cách bổ sung ý nghĩa cho biểu đồ UML: Đặc tả (`specification`), Tô điểm (`adornment`), Khuôn dập (`stereotype`), Giá trị gán nhãn (`tagged value`), Ràng buộc (`constraint`).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Chọn mô hình phát triển cho hệ thống đăng ký học phần mới",
                    "context": "Yêu cầu ban đầu chưa ổn định hoàn toàn (quy chế tín chỉ có thể bổ sung) nhưng cần bản thử nghiệm sớm cho sinh viên và phòng đào tạo góp ý, đồng thời kiểm soát rủi ro quá tải ngày mở cổng.",
                    "analysis": "Waterfall không phù hợp vì đóng băng yêu cầu sớm và trả sản phẩm muộn. Nên áp dụng **RUP (lặp–tăng trưởng)** hoặc **Spiral/Agile**: xây dựng nguyên mẫu UI sớm, kiểm thử kiến trúc chịu tải ở pha Elaboration rồi mở rộng dần tính năng ở Construction.",
                    "takeaway": "Yêu cầu rõ, ít đổi → Waterfall/V-model; yêu cầu mơ hồ → Prototyping/Agile; rủi ro cao → Spiral; hệ thống HĐT lớn chuẩn hóa → RUP.",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh các mô hình phát triển hệ thống (SDLC)",
                    "headers": ["Mô hình", "Đặc điểm chính", "Ưu điểm", "Hạn chế / Khi tránh dùng"],
                    "rows": [
                        ["Waterfall (Thác nước)", "Tuần tự từng pha, xong pha trước mới sang pha sau", "Dễ quản lý mốc, tài liệu đầy đủ", "Khó quay lui khi yêu cầu thay đổi; phát hiện lỗi muộn"],
                        ["V-model (Chữ V)", "Mỗi pha phát triển gắn song song 1 mức kiểm thử", "Nhấn mạnh xác minh & thẩm định sớm", "Vẫn cứng nhắc với thay đổi yêu cầu như Waterfall"],
                        ["Prototyping (Nguyên mẫu)", "Tạo bản mẫu nhanh để người dùng góp ý sớm", "Làm rõ yêu cầu mơ hồ, giảm sai lệch UI", "Dễ khiến khách hàng nhầm bản mẫu là sản phẩm hoàn chỉnh"],
                        ["Spiral (Xoắn ốc)", "Lặp theo vòng, mỗi vòng đều phân tích rủi ro", "Kiểm soát rủi ro tốt cho dự án lớn, phức tạp", "Tốn chi phí & đòi hỏi chuyên gia đánh giá rủi ro"],
                        ["RUP (Unified)", "Lặp & tăng trưởng, 4 pha, dẫn dắt bởi Use Case", "Kết hợp góc nhìn quản lý & kỹ thuật, chuẩn UML", "Cồng kềnh nếu áp dụng máy móc cho dự án quá nhỏ"],
                        ["Agile", "Vòng lặp ngắn, giao phần mềm chạy được sớm", "Thích nghi thay đổi nhanh, phản hồi liên tục", "Phụ thuộc mức độ tham gia sát sao của khách hàng"],
                    ],
                },
                {
                    "title": "Phân loại 13 biểu đồ UML 2.0 (theo slide IT3120)",
                    "headers": ["Nhóm", "Biểu đồ", "Mục đích chính"],
                    "rows": [
                        ["Cấu trúc (Tĩnh)", "Class (Lớp)", "Mô tả lớp, thuộc tính, thao tác và quan hệ tĩnh"],
                        ["Cấu trúc (Tĩnh)", "Object (Đối tượng)", "Ảnh chụp các cá thể đối tượng & kết nối tại 1 thời điểm"],
                        ["Cấu trúc (Tĩnh)", "Package (Gói)", "Gom nhóm phần tử mô hình & quản lý phụ thuộc gói"],
                        ["Cấu trúc (Tĩnh)", "Component (Thành phần)", "Cấu trúc vật lý các module, thư viện, tệp thực thi"],
                        ["Cấu trúc (Tĩnh)", "Deployment (Triển khai/Bố trí)", "Phân bố thành phần phần mềm lên nút phần cứng/môi trường"],
                        ["Cấu trúc (Tĩnh)", "Composite Structure (Cấu trúc đa hợp)", "Cấu trúc bên trong của một lớp/thành phần phức tạp"],
                        ["Hành vi (Động)", "Use Case (Ca sử dụng)", "Yêu cầu chức năng nhìn từ tác nhân bên ngoài"],
                        ["Hành vi (Động)", "Activity (Hoạt động)", "Luồng công việc, quy trình nghiệp vụ, rẽ nhánh/song song"],
                        ["Hành vi (Động)", "State Machine (Máy trạng thái)", "Vòng đời trạng thái của 1 đối tượng chủ động trước sự kiện"],
                        ["Hành vi (Động)", "Sequence (Trình tự/Tuần tự)", "Tương tác giữa các đối tượng nhấn mạnh thứ tự thời gian"],
                        ["Hành vi (Động)", "Communication (Giao tiếp)", "Tương tác nhấn mạnh cấu trúc kết nối & đánh số thông điệp"],
                        ["Hành vi (Động)", "Timing (Thời khắc)", "Biến đổi trạng thái/giá trị theo ràng buộc thời gian thực"],
                        ["Hành vi (Động)", "Interaction Overview (Bao quát tương tác)", "Kết hợp Activity với các mảnh tương tác"],
                    ],
                    "note": "Sequence, Communication, Timing và Interaction Overview tạo thành nhóm con Biểu đồ tương tác (Interaction Diagrams).",
                },
                {
                    "title": "Tiếp cận Cấu trúc vs Hướng đối tượng (OOSAD)",
                    "headers": ["Tiêu chí", "PTTK Cấu trúc (Structured)", "PTTK Hướng đối tượng (OOSAD)"],
                    "rows": [
                        ["Đơn vị trọng tâm", "Chức năng/Tiến trình (hàm) tách rời dữ liệu", "Đối tượng/Lớp (đóng gói dữ liệu + hành vi)"],
                        ["Kỹ thuật phân rã", "Phân rã chức năng top-down (DFD, ERD)", "Mô hình hóa ca sử dụng, lớp, tương tác, trạng thái (UML)"],
                        ["Khả năng tái sử dụng", "Thấp hơn, dễ vỡ khi cấu trúc dữ liệu đổi", "Cao nhờ đóng gói, kế thừa, đa hình"],
                        ["Chuyển sang cài đặt", "Tốt cho ngôn ngữ thủ tục (C, Pascal)", "Ánh xạ tự nhiên sang OOP (Java, C#, C++, Python)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nhầm **RUP** là một ngôn ngữ mô hình hóa hoặc một chuẩn bắt buộc (thực chất UML là ngôn ngữ, RUP là tiến trình).",
                "Xếp nhầm **Use Case Diagram** vào nhóm biểu đồ cấu trúc (thực chất Use Case thuộc nhóm **hành vi / behavioral**!).",
                "Đảo thứ tự 4 pha của RUP hoặc nhầm công đoạn (discipline/workflow) với pha (phase): trong RUP, phân tích/thiết kế/kiểm thử lặp lại qua nhiều pha với cường độ khác nhau.",
            ],
            "mcqTraps": [
                "Bẫy số lượng biểu đồ UML: slide `l01` nêu **UML 2.0 có 13 biểu đồ** (6 cấu trúc + 7 hành vi); câu hỏi hỏi nhóm *Interaction* chỉ gồm 4 biểu đồ (`Sequence`, `Communication`, `Timing`, `Interaction Overview`).",
                "Bẫy ký pháp mở rộng: `<<...>>` là **stereotype** (khuôn dập), còn `{...}` là **tagged value / constraint** — KHÔNG phải ngược lại.",
                "Bẫy câu hỏi mô hình phát triển: *\"Phân rã hệ thống thành các mô-đun và tiếp tục phân rã...\"* mô tả **tiếp cận cấu trúc** (không phải HĐT).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-020", "it3120-q-ck242k4-020"],
            "sourceRefs": [
                ref("it3120-mat-001", 4, "SLIDE", "Thông tin học phần"),
                ref("it3120-mat-002", 5, "SLIDE", "Khái niệm hệ thống"),
                ref("it3120-mat-002", 15, "SLIDE", "Các mô hình SDLC"),
                ref("it3120-mat-002", 24, "SLIDE", "Tiến trình RUP"),
                ref("it3120-mat-002", 30, "SLIDE", "Tiến trình 10 bước RUP"),
                ref("it3120-mat-002", 51, "SLIDE", "Các biểu đồ UML 2.0"),
                ref("it3120-mat-002", 53, "SLIDE", "Bổ sung ý nghĩa cho biểu đồ"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-01", "topicId": "it3120-tp-system-sdlc"},
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 02 (CH2) ----------------
        {
            "id": "it3120-les-02-feasibility-planning",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-02",
            "topicId": "it3120-tp-feasibility-planning",
            "order": 2,
            "title": "Phân tích môi trường, khả thi (ROI/BEP/NPV) và Lập kế hoạch",
            "summary": "Cách hình thành đề xuất xây dựng hệ thống (System Request), đánh giá 3 trụ cột khả thi (kỹ thuật, kinh tế, tổ chức), tính toán dòng tiền (ROI, BEP, PV, NPV) và quản lý tam giác đánh đổi dự án.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Liệt kê được mục đích và thành phần của đề xuất dự án (System Request).",
                "Phân biệt rõ 3 nhóm phân tích khả thi: Kỹ thuật, Kinh tế và Tổ chức.",
                "Tính chính xác các chỉ số phân tích dòng tiền: **ROI**, **BEP**, **PV** và **NPV**.",
                "Hiểu nguyên tắc lựa chọn dự án, phương pháp luận, nhân sự và đánh đổi Kích thước – Thời gian – Chi phí.",
            ],
            "foundations": [
                "Giai đoạn Lập kế hoạch (Planning) trả lời câu hỏi nền tảng: *Tại sao tổ chức nên xây dựng hệ thống này và nên tổ chức thực hiện như thế nào?* Mọi dự án khởi nguồn từ nhu cầu/cơ hội nghiệp vụ được ghi nhận trong **System Request** (đề xuất xây dựng hệ thống).",
                "Trước khi đổ nguồn lực vào phân tích chi tiết, đội dự án phải thực hiện **Phân tích khả thi (Feasibility Analysis)** trên 3 phương diện: Kỹ thuật (có làm được không?), Kinh tế (có đáng làm về mặt tài chính không?), và Tổ chức (nếu làm xong thì tổ chức/người dùng có đón nhận và sử dụng hiệu quả không?).",
                "Sau khi dự án được phê duyệt, quản lý dự án chọn phương pháp luận phù hợp, lập lịch trình, tổ chức nhân sự và cân bằng tam giác đánh đổi **Kích thước (Phạm vi) – Thời gian – Chi phí**.",
            ],
            "definitions": [
                {
                    "term": "Khả thi kỹ thuật (Technical Feasibility)",
                    "definition": "Đánh giá mức độ đội ngũ có thể thiết kế, xây dựng và vận hành hệ thống với mức độ quen thuộc bài toán, quen thuộc công nghệ, kích thước dự án và tính tương thích hệ thống hiện có.",
                },
                {
                    "term": "Khả thi kinh tế (Economic Feasibility)",
                    "definition": "Đánh giá chi phí phát triển, chi phí vận hành, lợi ích hữu hình (lợi nhuận/tiết kiệm) và chi phí–lợi ích vô hình thông qua phân tích dòng tiền (ROI, BEP, NPV).",
                },
                {
                    "term": "Khả thi tổ chức (Organizational Feasibility)",
                    "definition": "Đánh giá mức độ phù hợp của dự án với chiến lược nghiệp vụ, sự ủng hộ của người chủ trì (project champion), ban quản lý, đội thực thi và người dùng cuối.",
                },
                {
                    "term": "Điểm hòa vốn (BEP — Break-Even Point)",
                    "definition": "Số năm cần thiết để tổ chức thu hồi đủ tổng chi phí đầu tư ban đầu từ dòng tiền tích lũy của dự án.",
                },
            ],
            "keyPoints": [
                "4 bước phân tích khả thi kinh tế: (1) Xác định mục lợi ích & chi phí → (2) Gán giá trị → (3) Đánh giá dòng tiền theo nhiều năm → (4) Tính các chỉ số **ROI**, **BEP**, **NPV**.",
                "**ROI càng cao** càng tốt (tỷ suất lợi nhuận trên chi phí); **BEP càng nhỏ** càng nhanh hoàn vốn; **NPV > 0** nghĩa là dự án có giá trị hiện tại ròng dương (đáng đầu tư về mặt tài chính).",
                "Lợi ích/chi phí **vô hình (intangible)** (uy tín thương hiệu, sự hài lòng khách hàng, tinh thần nhân viên) khó quy đổi chính xác sang tiền nhưng vẫn phải liệt kê trong báo cáo khả thi kinh tế.",
                "Trong tam giác đánh đổi (Tradeoff): **Kích thước (Scope) – Thời gian (Time) – Chi phí (Cost)**, khi cố định chất lượng, rút ngắn thời gian thường buộc phải giảm phạm vi hoặc tăng chi phí (nhưng chú ý thêm nhân sự muộn/bán thời gian không phải lúc nào cũng giúp nhanh hơn!).",
            ],
            "formulas": [
                {
                    "name": "Tỷ suất hoàn vốn (ROI — Return on Investment / Interest)",
                    "latex": r"\text{ROI} = \frac{\text{Tổng lợi ích} - \text{Tổng chi phí}}{\text{Tổng chi phí}}",
                    "variables": [
                        {"symbol": r"\text{Tổng lợi ích}", "meaning": "Tổng lợi ích tài chính thu được trong giai đoạn đánh giá"},
                        {"symbol": r"\text{Tổng chi phí}", "meaning": "Tổng chi phí đầu tư ban đầu và vận hành"},
                    ],
                    "note": "Thường biểu diễn theo phần trăm (%). Không tính đến giá trị thời gian của tiền nếu dùng dòng tiền chưa chiết khấu.",
                },
                {
                    "name": "Điểm hòa vốn (BEP — Break-Even Point)",
                    "latex": r"\text{BEP} = N_{\text{âm}} + \frac{CF_k - CCF_k}{CF_k}",
                    "variables": [
                        {"symbol": r"N_{\text{âm}}", "meaning": "Số năm có dòng tiền tích lũy còn âm (tính sau năm đầu tư 0)", "unit": "năm"},
                        {"symbol": r"CF_k", "meaning": "Dòng tiền ròng của năm k (năm đầu tiên tích lũy dương)"},
                        {"symbol": r"CCF_k", "meaning": "Dòng tiền tích lũy tại cuối năm k (dương)"},
                    ],
                    "conditions": r"CF_k > 0 \text{ và } CCF_k \ge 0.",
                    "note": "Tương đương: số năm âm + |dòng tiền tích lũy cuối năm âm cuối| / dòng tiền năm hòa vốn.",
                },
                {
                    "name": "Giá trị hiện tại (PV) & Giá trị hiện tại ròng (NPV)",
                    "latex": r"\text{PV}_n = \frac{CF_n}{(1 + r)^n}, \qquad \text{NPV} = \sum \text{PV}(\text{Lợi ích}) - \sum \text{PV}(\text{Chi phí})",
                    "variables": [
                        {"symbol": r"CF_n", "meaning": "Dòng tiền ở năm thứ n"},
                        {"symbol": r"r", "meaning": "Tỷ lệ thu hồi / lãi suất chiết khấu (discount rate)"},
                        {"symbol": r"n", "meaning": "Số thứ tự năm (n = 0, 1, 2, ...)"},
                    ],
                    "conditions": r"\text{NPV} > 0 \Rightarrow \text{khả thi về mặt tài chính}.",
                },
            ],
            "examples": [
                {
                    "title": "Phân loại yếu tố khả thi trong dự án chuyển đổi ERP",
                    "context": "Công ty mua công nghệ Cloud ERP hoàn toàn mới với đội IT, chi phí bản quyền 2 tỷ/năm, và trưởng phòng kế toán phản đối thay đổi quy trình.",
                    "analysis": "Công nghệ mới → rủi ro **khả thi kỹ thuật**; chi phí 2 tỷ/năm → **khả thi kinh tế**; trưởng phòng phản đối → rủi ro **khả thi tổ chức**.",
                    "takeaway": "Ba khía cạnh độc lập: dự án có NPV dương vẫn có thể thất bại nếu khả thi tổ chức kém.",
                }
            ],
            "workedCalculations": [
                {
                    "title": "Tính ROI, BEP và NPV cho dự án phần mềm 3 năm",
                    "problem": "Một dự án đầu tư ban đầu $100$ triệu đồng (năm $0$, không phát sinh thêm chi phí). Lợi ích ròng các năm $1, 2, 3$ lần lượt là $40$, $50$, $60$ triệu đồng. Tỷ lệ chiết khấu $r = 10\\%$/năm. Tính ROI, BEP và NPV.",
                    "steps": [
                        r"Tổng lợi ích $= 40 + 50 + 60 = 150$ triệu; Tổng chi phí $= 100$ triệu.",
                        r"$\text{ROI} = \frac{150 - 100}{100} = 0.5 = 50\%$.",
                        r"Dòng tiền tích lũy: Năm $0: -100$; Năm $1: -60$; Năm $2: -10$ ($2$ năm sau đầu tư còn âm); Năm $3: +50$.",
                        r"$\text{BEP} = 2 + \frac{60 - 50}{60} = 2 + \frac{10}{60} \approx 2.17$ năm.",
                        r"Chiết khấu về hiện tại ($r = 0.1$): $\text{PV}_1 = \frac{40}{1.1} \approx 36.36$, $\text{PV}_2 = \frac{50}{1.1^2} \approx 41.32$, $\text{PV}_3 = \frac{60}{1.1^3} \approx 45.08$.",
                        r"$\text{NPV} = (36.36 + 41.32 + 45.08) - 100 \approx 122.76 - 100 = +22.76$ triệu đồng ($> 0$).",
                    ],
                    "result": r"$\text{ROI} = 50\%$, $\text{BEP} \approx 2.17$ năm, $\text{NPV} \approx +22.76$ triệu đồng (khả thi kinh tế).",
                    "note": "Đã kiểm chứng số học bằng Python script (`build_it3120_theory.py`).",
                }
            ],
            "comparisonTables": [
                {
                    "title": "So sánh 3 chỉ số phân tích dòng tiền",
                    "headers": ["Chỉ số", "Xét giá trị thời gian của tiền?", "Ý nghĩa", "Ngưỡng ưu tiên"],
                    "rows": [
                        ["ROI", "Không (nếu dùng dòng tiền thô)", "Tỷ suất lợi nhuận trên tổng chi phí", "Càng lớn càng tốt (> 0%)"],
                        ["BEP", "Không (trừ BEP chiết khấu)", "Thời gian thu hồi vốn đầu tư", "Càng ngắn càng tốt"],
                        ["NPV", "Có (dùng tỷ lệ chiết khấu r)", "Giá trị thực ròng quy về hiện tại", "NPV > 0; chọn dự án NPV lớn hơn"],
                    ],
                }
            ],
            "diagrams": [],
            "commonMistakes": [
                "Quên trừ chi phí đầu tư ban đầu ở tử số công thức ROI (viết nhầm `Lợi ích / Chi phí`).",
                "Lấy sai `CF_k` và `CCF_k` trong công thức BEP (nhầm dòng tiền từng năm với dòng tiền tích lũy).",
                "Xếp *độ quen thuộc công nghệ* hoặc *tính tương thích* vào khả thi tổ chức (thực chất là **khả thi kỹ thuật**).",
            ],
            "mcqTraps": [
                "Câu hỏi về biện pháp rút ngắn/cân bằng dự án: chú ý sự hỗ trợ của người chủ trì thuộc **khả thi tổ chức**; còn tăng nhân sự bán thời gian khi trễ tiến độ có thể làm tăng chi phí giao tiếp.",
                "Phân biệt ROI (không tính chiết khấu theo công thức slide cơ bản) vs NPV (có hệ số chiết khấu $\\frac{1}{(1+r)^n}$).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck251-009", "it3120-q-gen-001"],
            "sourceRefs": [
                ref("it3120-mat-003", 6, "SLIDE", "System Request"),
                ref("it3120-mat-003", 7, "SLIDE", "3 khía cạnh khả thi"),
                ref("it3120-mat-003", 8, "SLIDE", "Quy trình khả thi kinh tế"),
                ref("it3120-mat-003", 10, "SLIDE", "Công thức ROI, BEP, NPV"),
                ref("it3120-mat-003", 15, "SLIDE", "Quản lý đánh đổi dự án"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-02", "topicId": "it3120-tp-feasibility-planning"},
            "estimatedMinutes": 20,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 03 (CH3) ----------------
        {
            "id": "it3120-les-03-requirements-engineering",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-03",
            "topicId": "it3120-tp-req-classification",
            "order": 3,
            "title": "Phân loại yêu cầu (BABOK 3.0) và Kỹ nghệ yêu cầu",
            "summary": "Hệ thống hóa 4 nhóm yêu cầu chuẩn BABOK 3.0 (Business, Stakeholder, Solution chức năng/phi chức năng, Transition), 7 đặc trưng yêu cầu tốt và 4 bước kỹ nghệ yêu cầu: thu thập, phân tích, đặc tả SRS và thẩm định.",
            "examPriority": "CORE",
            "objectives": [
                "Phân loại chính xác một phát biểu yêu cầu vào đúng 4 nhóm BABOK 3.0: Nghiệp vụ, Bên liên quan, Giải pháp (Chức năng vs Phi chức năng), Dịch chuyển.",
                "Nêu được 7 đặc trưng của yêu cầu tốt và các tính chất của tài liệu SRS (IEEE).",
                "Chọn kỹ thuật thu thập yêu cầu phù hợp với từng bối cảnh dự án.",
                "Áp dụng 5 tiêu chí và 3 kỹ thuật thẩm định yêu cầu (Review, Prototyping, Test case).",
            ],
            "foundations": [
                "Sai sót ở pha yêu cầu là nguyên nhân đắt đỏ nhất trong phát triển hệ thống. Slide IT3120 (`l03`) phân loại yêu cầu theo khung **BABOK 3.0** gồm 4 tầng rõ ràng: *Business* (tại sao cần thay đổi?) → *Stakeholder* (các bên cần gì để đạt mục tiêu nghiệp vụ?) → *Solution* (năng lực & phẩm chất của hệ thống: Functional vs Non-functional) → *Transition* (điều kiện chuyển giao tạm thời từ hiện trạng sang trạng thái mới).",
                "Quy trình **Kỹ nghệ yêu cầu (Requirement Engineering)** gồm 4 hoạt động cốt lõi: (1) **Thu thập** (Elicitation), (2) **Phân tích** (Analysis), (3) **Đặc tả** (Specification — SRS theo IEEE), và (4) **Thẩm định** (Validation).",
            ],
            "definitions": [
                {
                    "term": "Yêu cầu nghiệp vụ (Business Requirement)",
                    "definition": "Phát biểu về mục tiêu, đích đến và kết quả lý giải *tại sao* tổ chức khởi tạo sự thay đổi (vd: giảm 10% tỷ lệ sai sót xử lý đơn hàng).",
                },
                {
                    "term": "Yêu cầu bên liên quan (Stakeholder Requirement)",
                    "definition": "Mô tả nhu cầu của từng nhóm bên liên quan (HR, Sales, CSKH...) cần được thỏa mãn để đạt yêu cầu nghiệp vụ.",
                },
                {
                    "term": "Yêu cầu giải pháp (Solution Requirement)",
                    "definition": "Gồm **Yêu cầu chức năng** (Functional — hành vi, thông tin hệ thống thực hiện, vd: CRUD đơn hàng) và **Yêu cầu phi chức năng** (Non-functional — điều kiện chất lượng như bảo mật, hiệu năng/năng suất, độ sẵn sàng).",
                },
                {
                    "term": "Yêu cầu dịch chuyển (Transition Requirement)",
                    "definition": "Năng lực/điều kiện **tạm thời** cần có để chuyển đổi từ hệ thống cũ sang hệ thống mới, **không còn cần thiết** sau khi chuyển đổi hoàn tất (vd: 3 buổi đào tạo người dùng, di chuyển dữ liệu, chạy thử test case 2 lần bởi khách hàng).",
                },
                {
                    "term": "Thẩm định yêu cầu (Requirement Validation)",
                    "definition": "Hoạt động chứng minh tập yêu cầu phản ánh *đúng* những gì khách hàng thực sự mong muốn, dựa trên 5 tiêu chí: Validity, Consistency, Completeness, Realism, Verifiability.",
                },
            ],
            "keyPoints": [
                "**7 đặc trưng của yêu cầu tốt** (`l03` tr. 11): Đầy đủ, Chính xác, Khả thi, Cần thiết, Có thứ tự ưu tiên, Không nhập nhằng, Có thể thẩm định.",
                "**10 kỹ thuật thu thập tiêu biểu** (`l03` tr. 14): Brainstorming, Interview (phỏng vấn), Meeting, Workshop, Focus group, Interface analysis, Observation (quan sát thực địa), Prototype, Survey (khảo sát diện rộng), Process modeling.",
                "**7 tính chất của tài liệu đặc tả SRS** (`l03` tr. 18): Chính xác, Không nhập nhằng, Đầy đủ, Kiểm chứng được, Ổn định, Dễ hiểu, Súc tích.",
                "**5 tiêu chí thẩm định** (`l03` tr. 21): Hiệu lực (*Validity*), Nhất quán (*Consistency* — không xung đột), Đầy đủ (*Completeness*), Thực tế (*Realism* — khả thi ngân sách/công nghệ/thời gian), Kiểm định được (*Verifiability*).",
                "**3 kỹ thuật thẩm định** (`l03` tr. 22): Duyệt yêu cầu (*Review*), Tạo bản thử nghiệm (*Prototyping*), Viết ca kiểm thử (*Test case*).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Phân biệt 4 loại yêu cầu BABOK cho hệ thống thương mại điện tử",
                    "context": "Đọc 4 câu: (1) \"Tăng doanh thu online 20% năm 2026\"; (2) \"Bộ phận kho cần xem tồn kho theo chi nhánh\"; (3) \"Cho phép khách nhập số lượng sản phẩm muốn mua\"; (4) \"Tổ chức 2 buổi tập huấn và nạp dữ liệu khách hàng từ Excel cũ trước ngày golive\".",
                    "analysis": "(1) là **Business**; (2) là **Stakeholder**; (3) là **Solution — Functional**; (4) là **Transition** (không cần sau khi đã golive xong!). Nếu thêm \"Thời gian phản hồi trang thanh toán <= 2 giây\" thì đó là **Solution — Non-functional**.",
                    "takeaway": "Hỏi *\"Yêu cầu này còn cần sau khi chuyển giao xong không?\"* → Không = Transition!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh 4 nhóm yêu cầu theo BABOK 3.0",
                    "headers": ["Nhóm yêu cầu", "Trọng tâm", "Ví dụ thực tế (từ slide l03)", "Thời điểm tồn tại"],
                    "rows": [
                        ["Business", "Mục tiêu cấp tổ chức / lý do thay đổi", "Giảm 10% sai sót đơn hàng; áp dụng ERP trước 1/2022", "Xuyên suốt dự án"],
                        ["Stakeholder", "Nhu cầu nhóm vai trò cụ thể", "Sales kiểm tra doanh số khách theo tháng/quý/năm", "Cầu nối Business ↔ Solution"],
                        ["Solution — Functional", "Hành vi, dịch vụ, dữ liệu hệ thống làm", "CRUD đơn hàng; lấy dữ liệu chuyến bay từ Airline GDS", "Khi hệ thống vận hành"],
                        ["Solution — Non-functional", "Ràng buộc chất lượng, hiệu năng, bảo mật", "Bảo mật dữ liệu, năng suất xử lý, thời gian phản hồi", "Khi hệ thống vận hành"],
                        ["Transition", "Chuyển đổi từ cũ → mới (tạm thời)", "3 buổi đào tạo end-user; khách hàng chạy test 2 lần", "Hết hiệu lực sau chuyển đổi"],
                    ],
                },
                {
                    "title": "Chọn kỹ thuật thu thập yêu cầu phù hợp",
                    "headers": ["Kỹ thuật", "Thế mạnh", "Phù hợp nhất khi"],
                    "rows": [
                        ["Interview (Phỏng vấn)", "Đào sâu quan điểm, ngữ cảnh riêng", "Làm việc với lãnh đạo, chuyên gia nghiệp vụ then chốt"],
                        ["Survey (Khảo sát)", "Thu thập số lượng lớn, chi phí thấp", "Người dùng đông, phân tán địa lý (hàng trăm/nghìn người)"],
                        ["Observation (Quan sát)", "Phát hiện thao tác thực tế không được nói ra", "Quy trình hiện trường/kho/bệnh viện dễ khác tài liệu"],
                        ["Workshop / JAD", "Giải quyết xung đột nhanh, tạo đồng thuận", "Nhiều phòng ban có yêu cầu giao thoa/mâu thuẫn"],
                        ["Prototype", "Trực quan, gợi mở yêu cầu ẩn", "Khách hàng khó diễn đạt mong muốn bằng văn bản"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Viết yêu cầu phi chức năng mơ hồ như *\"Hệ thống phải nhanh và thân thiện\"* — vi phạm tiêu chí **không nhập nhằng** và **kiểm định được (Verifiability)**.",
                "Nhầm **Transition requirement** (đào tạo, chuyển đổi dữ liệu cũ) với Non-functional requirement.",
            ],
            "mcqTraps": [
                "Các phát biểu như *\"Tiết kiệm bộ nhớ, tối ưu tính toán\"*, *\"Mã hóa mật khẩu\"*, *\"Hoạt động 99.9%\"* là **phi chức năng**; còn *\"Cho phép khách nhập số lượng sản phẩm muốn mua\"* là **chức năng**.",
                "Thẩm định (*Validation*) kiểm tra 5 tiêu chí; cẩn thận phân biệt **Consistency** (không xung đột nhau) với **Completeness** (đủ chức năng) và **Validity** (đúng cái khách cần).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-005", "it3120-q-ck242k4-005"],
            "sourceRefs": [
                ref("it3120-mat-004", 6, "SLIDE", "Business requirement"),
                ref("it3120-mat-004", 8, "SLIDE", "Solution requirement"),
                ref("it3120-mat-004", 9, "SLIDE", "Transition requirement"),
                ref("it3120-mat-004", 11, "SLIDE", "Đặc trưng yêu cầu tốt"),
                ref("it3120-mat-004", 14, "SLIDE", "Kỹ thuật thu thập"),
                ref("it3120-mat-004", 18, "SLIDE", "Tính chất SRS"),
                ref("it3120-mat-004", 21, "SLIDE", "Tiêu chí thẩm định"),
                ref("it3120-mat-004", 22, "SLIDE", "Kỹ thuật thẩm định"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-03", "topicId": "it3120-tp-req-classification"},
            "estimatedMinutes": 20,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 04 (CH4 - Activity) ----------------
        {
            "id": "it3120-les-04-business-activity-diagram",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-04",
            "topicId": "it3120-tp-activity-diagram",
            "order": 4,
            "title": "Mô hình hóa nghiệp vụ & Biểu đồ hoạt động (Activity Diagram)",
            "summary": "Nắm vững mô hình hóa quy trình nghiệp vụ và toàn bộ ký pháp UML Activity Diagram: initial/final/flow-final, action, decision/merge, guard condition, thanh đồng bộ fork/join, swimlane/pool và object flow.",
            "examPriority": "CORE",
            "objectives": [
                "Giải thích vai trò của mô hình hóa nghiệp vụ và Biểu đồ hoạt động trong phân tích chức năng.",
                "Sử dụng chính xác ký pháp nút bắt đầu, kết thúc, hành động, dịch chuyển và điều kiện cảnh giới `[guard]`.",
                "Phân biệt rẽ nhánh điều kiện (**Decision/Merge** — hình thoi) với xử lý song song (**Fork/Join** — thanh ngang/dọc đậm).",
                "Đọc và vẽ đúng **Swimlane / Pool** (phân tuyến trách nhiệm) và luồng đối tượng (Object flow).",
            ],
            "foundations": [
                "Trước khi xác định ranh giới phần mềm, nhà phân tích cần mô hình hóa tường minh **quy trình nghiệp vụ (business process)** của tổ chức để hiểu ai làm gì, theo trình tự nào, dữ liệu/tài liệu nào được trao đổi. **Biểu đồ hoạt động (Activity Diagram)** là công cụ trực quan chuẩn UML diễn tả luồng điều khiển (control flow) và luồng đối tượng (object flow) từ hoạt động này sang hoạt động khác.",
                "Ngoài mô hình hóa quy trình nghiệp vụ ở mức tổng thể, Activity Diagram còn dùng để đặc tả chi tiết luồng sự kiện (luồng chính, rẽ nhánh, ngoại lệ, xử lý đồng thời) bên trong một ca sử dụng hoặc một thuật toán phức tạp.",
            ],
            "definitions": [
                {
                    "term": "Điều kiện cảnh giới (Guard Condition)",
                    "definition": "Biểu thức logic (Boolean) đặt trong ngoặc vuông `[điều kiện]` gắn trên cạnh dịch chuyển; nhánh chỉ được thực thi khi điều kiện đúng.",
                    "symbol": "[guard]",
                },
                {
                    "term": "Decision & Merge Node",
                    "definition": "Hình thoi rỗng: **Decision** có 1 luồng vào, nhiều luồng ra kèm `[guard]` loại trừ nhau (OR); **Merge** có nhiều luồng vào, 1 luồng ra (chỉ cần 1 nhánh đi tới, KHÔNG chờ đồng bộ).",
                    "symbol": "◇",
                },
                {
                    "term": "Fork (Chạc) & Join (Chụm)",
                    "definition": "Thanh đồng bộ đậm nét: **Fork** tách 1 luồng vào thành nhiều nhánh chạy **song song (AND)**; **Join** gom nhiều nhánh song song thành 1 luồng ra và **bắt buộc chờ tất cả** nhánh vào hoàn tất.",
                    "symbol": "▬ (sync bar)",
                },
                {
                    "term": "Phân tuyến (Swimlane / Activity Partition) & Pool",
                    "definition": "Các làn dọc/ngang chia biểu đồ hoạt động theo đơn vị, phòng ban hoặc vai trò chịu trách nhiệm thực hiện từng hành động.",
                },
            ],
            "keyPoints": [
                "Quy tắc cân đối quan trọng (`l04` tr. 18): Khi các nhánh song song được mở ra từ một **Chạc (Fork)** thì phải được đồng bộ đóng lại tại một **Chụm (Join)** tương ứng (tránh treo luồng/deadlock).",
                "Các điều kiện `[guard]` rời khỏi cùng một **Decision** nên **độc lập/loại trừ nhau** (disjoint) và **phủ đầy đủ** (thường có `[else]`) để luồng luôn xác định.",
                "**Activity Final** (hình tròn đen có vòng bao `◉`) kết thúc **toàn bộ** biểu đồ hoạt động (kể cả các nhánh song song khác đang chạy); còn **Flow Final** (vòng tròn chữ X `⊗`) chỉ kết thúc riêng 1 luồng/nhánh đó.",
                "Biểu đồ hoạt động hỗ trợ ký hiệu **tạo lập đối tượng (Object Node — hình chữ nhật)** và **xuất/nhập sự kiện (Send Signal / Accept Event)**.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Xử lý đơn hàng song song với Fork/Join và Swimlane",
                    "context": "Gồm 3 làn: *Khách hàng*, *Bán hàng*, *Kho*. Sau khi xác nhận đơn hàng, hệ thống đồng thời: (a) gửi hóa đơn yêu cầu thanh toán và (b) xuất kho đóng gói. Chỉ khi cả hai hoàn tất mới đóng đơn.",
                    "analysis": "Dùng **Decision** kiểm tra `[còn hàng]` vs `[hết hàng]`. Khi `[còn hàng]`, dùng **Fork** tách 2 luồng song song (làn Bán hàng lập hóa đơn, làn Kho đóng gói), sau đó dùng **Join** đồng bộ trước khi thực hiện *Đóng đơn hàng* → `◉`.",
                    "takeaway": "Sai lầm hay gặp là dùng hình thoi `◇` để gom 2 nhánh từ Fork — `◇` (Merge) KHÔNG chờ nhánh còn lại hoàn tất!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Decision/Merge vs Fork/Join trong Activity Diagram",
                    "headers": ["Cặp ký hiệu", "Hình dạng", "Ngữ nghĩa logic", "Cơ chế vào / ra"],
                    "rows": [
                        ["Decision (Rẽ nhánh)", "Hình thoi `◇`", "Chọn **1** nhánh (XOR)", "1 vào → ≥2 ra (có `[guard]`)"],
                        ["Merge (Hợp nhất)", "Hình thoi `◇`", "Gom luồng chọn (OR)", "≥2 vào → 1 ra (không chờ nhau)"],
                        ["Fork (Chạc)", "Thanh đậm `▬`", "Tách **song song** (AND)", "1 vào → ≥2 ra (chạy đồng thời)"],
                        ["Join (Chụm)", "Thanh đậm `▬`", "Đồng bộ **tất cả** (AND)", "≥2 vào → 1 ra (chờ đủ mọi nhánh)"],
                    ],
                },
                {
                    "title": "So sánh nhanh Activity Diagram vs State Machine Diagram",
                    "headers": ["Tiêu chí", "Activity Diagram", "State Machine Diagram"],
                    "rows": [
                        ["Trọng tâm", "Luồng công việc / chuỗi hành động (có thể nhiều vai trò)", "Vòng đời trạng thái của **1** đối tượng chủ động"],
                        ["Tác nhân chuyển tiếp", "Tự chuyển khi hành động trước **kết thúc** (completion)", "Chuyển khi có **sự kiện (event)** kích thích"],
                        ["Phân tuyến vai trò", "Có Swimlane / Pool", "Không dùng Swimlane theo phòng ban"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m05-p14-01",
                    "Ví dụ Biểu đồ hoạt động minh họa trong slide l04 trang 14",
                    "Minh họa cấu trúc cơ bản của Biểu đồ hoạt động (slide l04, tr. 14).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m05-p20-01",
                    "Biểu đồ hoạt động có phân tuyến Swimlane và thanh đồng bộ (slide l04 trang 20)",
                    "Ví dụ phân tuyến Swimlane phân chia trách nhiệm các bên trong Activity Diagram (slide l04, tr. 20).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Dùng thanh **Join** (`▬`) để gom hai nhánh xuất phát từ **Decision** (`◇`) → gây **deadlock** vĩnh viễn vì chỉ có 1 nhánh chạy!",
                "Quên đặt điều kiện `[guard]` trong ngoặc vuông trên các nhánh ra của Decision.",
                "Vẽ hành động nằm vắt ngang đường ranh giới của hai Swimlane không rõ ai chịu trách nhiệm.",
            ],
            "mcqTraps": [
                "Bẫy kinh điển đề cuối kỳ: *Nhánh rẽ từ Decision đi vào Join* → lỗi cú pháp/ngữ nghĩa nghiêm trọng (bị treo); ngược lại *nhánh từ Fork đi vào Merge* → mất đồng bộ!",
                "Nhầm **trạng thái kết thúc toàn cục** (`◉` — dừng toàn bộ activity) với **Flow Final** (`⊗` — chỉ hủy 1 token nhánh).",
            ],
            "selfCheckQuestionIds": ["it3120-q-to242a-017", "it3120-q-ck242k3-006"],
            "sourceRefs": [
                ref("it3120-mat-005", 13, "SLIDE", "Định nghĩa Activity Diagram"),
                ref("it3120-mat-005", 16, "SLIDE", "Các yếu tố chính"),
                ref("it3120-mat-005", 17, "SLIDE", "Guard condition"),
                ref("it3120-mat-005", 18, "SLIDE", "Fork & Join"),
                ref("it3120-mat-005", 19, "SLIDE", "Swimlane & Pool"),
                ref("it3120-mat-005", 21, "SLIDE", "Object flow & Event"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-04", "topicId": "it3120-tp-activity-diagram"},
            "estimatedMinutes": 30,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 05 (CH4 - Use Case) ----------------
        {
            "id": "it3120-les-05-use-case-modeling",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-04",
            "topicId": "it3120-tp-use-case",
            "order": 5,
            "title": "Đặc tả và Biểu đồ ca sử dụng (Use Case Modeling)",
            "summary": "Kỹ thuật mô hình hóa yêu cầu chức năng trọng tâm của IT3120: đặc tả ca sử dụng, phân loại Actor chính/phụ, ranh giới hệ thống và phân biệt tuyệt đối chiều mũi tên <<include>>, <<extend>>, Generalization.",
            "examPriority": "CORE",
            "objectives": [
                "Viết và đọc chuẩn một bản đặc tả ca sử dụng (trigger, pre-condition, post-condition, main flow, alternative/exception flows).",
                "Phân biệt **Actor chính (primary)** và **Actor phụ (secondary)**; nhận diện đúng các loại actor (người, hệ thống ngoài, thiết bị đặc thù).",
                "Xác định đúng ngữ nghĩa và **chiều mũi tên đứt nét** của `<<include>>` và `<<extend>>` (dạng câu hay ra thi nhất!).",
                "Phân biệt khái quát hóa (Generalization) của Actor và giữa các Use Case.",
            ],
            "foundations": [
                "Ca sử dụng (Use Case) mô tả tập hợp các chuỗi tương tác giữa tác nhân bên ngoài (Actor) và hệ thống nhằm mang lại một **kết quả có giá trị quan sát được** cho tác nhân chính. Biểu đồ ca sử dụng trả lời *hệ thống làm được gì cho ai* (hộp đen), không mô tả cài đặt bên trong hay thứ tự thời gian thực thi giữa các ca sử dụng.",
                "Một ca sử dụng đầy đủ không chỉ có hình oval trên biểu đồ mà quan trọng nhất là **bản đặc tả văn bản** (Use Case Specification) ghi rõ sự kiện kích hoạt (trigger), điều kiện trước (pre-condition), điều kiện sau (post-condition), chuỗi sự kiện chính và các chuỗi rẽ nhánh/ngoại lệ.",
            ],
            "definitions": [
                {
                    "term": "Đối tác / Tác nhân (Actor)",
                    "definition": "Thực thể nằm **bên ngoài** hệ thống có tương tác trực tiếp với hệ thống: (1) Người dùng, (2) Hệ thống bên ngoài, hoặc (3) Thiết bị đặc thù.",
                    "symbol": "<<actor>> / hình người que",
                    "note": "Actor chính: chủ động kích hoạt UC để nhận giá trị; Actor phụ: bị động, hỗ trợ hệ thống hoàn thành UC (vd: Ngân hàng).",
                },
                {
                    "term": "Điều kiện trước (Pre-condition) & Sau (Post-condition)",
                    "definition": "**Pre-condition** là trạng thái hệ thống phải thỏa mãn *trước* khi UC bắt đầu (không phải bước kiểm tra nằm trong luồng chính); **Post-condition** là trạng thái đảm bảo *sau* khi UC kết thúc.",
                },
                {
                    "term": "Bao hàm (<<include>>)",
                    "definition": "UC `A` bao hàm UC `B` (`A - - -> B`): chuỗi sự kiện của `A` **bắt buộc** chứa chuỗi sự kiện của `B` tại một điểm xác định. `A` không hoàn chỉnh nếu thiếu `B`.",
                    "symbol": "Base - - <<include>> - -> Included",
                },
                {
                    "term": "Mở rộng (<<extend>>)",
                    "definition": "UC `A` mở rộng UC `B` (`A - - -> B`): `A` là hành vi **tùy chọn / có điều kiện** được chèn vào `B` tại điểm mở rộng (*extension point*). `B` vẫn chạy hoàn chỉnh mà **không cần** `A`.",
                    "symbol": "Extending - - <<extend>> - -> Base",
                },
                {
                    "term": "Khái quát hóa Actor (Generalization)",
                    "definition": "`B ──▷ A` (`A` là tổng quát, `B` là cụ thể): `B` kế thừa và có thể tham gia mọi UC liên kết với `A`, đồng thời có thể tham gia thêm các UC riêng.",
                    "symbol": "Con ──▷ Cha (nét liền, tam giác rỗng)",
                },
            ],
            "keyPoints": [
                "Mục đích của `<<include>>` và `<<extend>>`: tách UC phức tạp thành UC đơn giản hơn và **tránh trùng lặp** (tái sử dụng hành vi chung).",
                "Ví dụ chuẩn từ slide `l04` tr. 37: `Mua tem` **- - `<<include>>` - ->** `Thanh toán` (mũi tên đi từ UC gốc *Mua tem* sang UC được bao hàm *Thanh toán*).",
                "Ví dụ chuẩn từ slide `l04` tr. 38: `Thêm hồ sơ khách hàng` **- - `<<extend>>` - ->** `Quản lý khách hàng` (mũi tên đi **ngược** từ UC mở rộng sang UC cơ sở!).",
                "Khung hình chữ nhật **System Boundary** (biên hệ thống) bao quanh các hình oval Use Case; **Actor luôn nằm NGOÀI** khung biên này.",
                "Mọi ngoại lệ xảy ra khi **tiền điều kiện không được đáp ứng** có nghĩa là ca sử dụng không thể bắt đầu theo đúng hợp đồng đặc tả.",
                "Biểu đồ Use Case **KHÔNG** biểu diễn tuần tự từng bước (không nối mũi tên bước 1 → bước 2 giữa các UC!).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đặt vé tàu trực tuyến với <<include>> và <<extend>>",
                    "context": "Khách hàng thực hiện *Đặt vé* (bắt buộc *Đăng nhập* và *Thanh toán qua cổng ngân hàng*); tùy chọn *Áp mã giảm giá* nếu có voucher; nếu lỗi thẻ có thể *Xử lý lỗi thanh toán*.",
                    "analysis": "Actor chính: *Khách hàng* (bên trái). Actor phụ: *Cổng ngân hàng* (bên phải). Mũi tên: `Đặt vé - - <<include>> - -> Thanh toán`, `Đặt vé - - <<include>> - -> Đăng nhập`, `Áp mã giảm giá - - <<extend>> - -> Đặt vé`.",
                    "takeaway": "Kiểm tra nhanh: bỏ UC X đi, UC gốc có còn nghĩa trọn vẹn không? Còn → `<<extend>>` (X trỏ về gốc). Mất nghĩa → `<<include>>` (gốc trỏ sang X).",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Phân biệt tuyệt đối <<include>> vs <<extend>> vs Generalization",
                    "headers": ["Tiêu chí", "`<<include>>` (Bao hàm)", "`<<extend>>` (Mở rộng)", "Generalization (Khái quát hóa)"],
                    "rows": [
                        ["Ký hiệu đường", "Mũi tên **đứt nét**, đầu mở (`- - ->`)", "Mũi tên **đứt nét**, đầu mở (`- - ->`)", "Mũi tên **nét liền**, tam giác rỗng (`──▷`)"],
                        ["Chiều mũi tên", "**Base** ──→ **Included**", "**Extension** ──→ **Base**", "**UC Con** ──▷ **UC Cha**"],
                        ["Tính bắt buộc", "**Bắt buộc** (luôn thực thi)", "**Tùy chọn / Có điều kiện** (theo extension point)", "Thay thế / chuyên biệt hóa hành vi cha"],
                        ["Base đứng một mình?", "Không hoàn chỉnh nếu thiếu Included", "Hoàn chỉnh, không cần biết về Extension", "UC Cha có thể trừu tượng hoặc hoàn chỉnh"],
                        ["Khi nào dùng?", "Tách bước chung dùng lại ở nhiều UC", "Tách nhánh tùy chọn, ngoại lệ, khuyến mãi", "Nhiều biến thể của cùng 1 mục tiêu (vd: Thanh toán thẻ / ví)"],
                    ],
                },
                {
                    "title": "Actor chính (Primary) vs Actor phụ (Secondary)",
                    "headers": ["Tiêu chí", "Actor chính (Primary)", "Actor phụ (Secondary)"],
                    "rows": [
                        ["Vai trò", "Chủ động kích hoạt Use Case, hưởng giá trị chính", "Bị động, cung cấp dịch vụ/dữ liệu hỗ trợ"],
                        ["Vị trí quy ước", "Thường đặt bên **trái** khung hệ thống", "Thường đặt bên **phải** khung hệ thống"],
                        ["Ví dụ (`Mua tem`)", "Khách hàng", "Ngân hàng / Cổng thanh toán"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m05-p23-01",
                    "Minh họa mô hình hóa ca sử dụng từ slide l04 trang 23",
                    "Tổng quan mô hình hóa ca sử dụng (slide l04, tr. 23).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Vẽ **ngược chiều mũi tên** `<<extend>>` (nhiều bạn vẽ từ Base → Extension là **SAI**!).",
                "Đặt **Actor** (vd: Cơ sở dữ liệu nội bộ hoặc nhân viên) vào *bên trong* khung hệ thống, hoặc biến CSDL nội bộ của chính hệ thống thành Actor.",
                "Biến từng nút bấm/thao tác nhỏ rời rạc (*Nhập mật khẩu*, *Bấm OK*) thành một Use Case riêng (phân rã quá vụn).",
            ],
            "mcqTraps": [
                "Bẫy cực hay gặp: *\"A mở rộng B (`<<extend>>`) nghĩa là chuỗi sự kiện của ai chứa ai?\"* → Theo slide `l04` tr. 38: **chuỗi sự kiện của B (cơ sở) chứa chuỗi sự kiện của A (mở rộng)** khi điều kiện mở rộng thỏa mãn!",
                "Mũi tên `<<include>>` và `<<extend>>` đều là **đứt nét đầu mở** (quan hệ phụ thuộc), KHÔNG phải nét liền tam giác rỗng.",
                "Cơ sở dữ liệu **nội bộ** do hệ thống tự quản lý KHÔNG phải Actor; chỉ hệ thống/CSDL **bên ngoài** nằm ngoài ranh giới mới là Actor.",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k4-001", "it3120-q-ck242k4-007"],
            "sourceRefs": [
                ref("it3120-mat-005", 24, "SLIDE", "Khái niệm Use Case"),
                ref("it3120-mat-005", 26, "SLIDE", "Đặc tả Use Case"),
                ref("it3120-mat-005", 32, "SLIDE", "Actor chính & phụ"),
                ref("it3120-mat-005", 35, "SLIDE", "Khái quát hóa Actor"),
                ref("it3120-mat-005", 37, "SLIDE", "Quan hệ <<include>>"),
                ref("it3120-mat-005", 38, "SLIDE", "Quan hệ <<extend>>"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-04", "topicId": "it3120-tp-use-case"},
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 06 (CH5 - OO Fundamentals) ----------------
        {
            "id": "it3120-les-06-oo-class-fundamentals",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-05",
            "topicId": "it3120-tp-oo-fundamentals",
            "order": 6,
            "title": "Nền tảng hướng đối tượng: Đối tượng, Lớp, Thuộc tính, Thao tác & Giao diện",
            "summary": "Ba đặc trưng của đối tượng (trạng thái, hành vi, định danh), cú pháp đầy đủ thuộc tính và thao tác trong UML, 4 mức tầm nhìn (+, -, #, ~), thuộc tính dẫn xuất (/), class-scope, lớp trừu tượng và giao diện.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt chính xác **Đối tượng (Object)** và **Lớp (Class)**, bao gồm ký hiệu tên đối tượng gạch chân `tên : Lớp`.",
                "Đọc và viết đúng cú pháp UML của **thuộc tính** và **thao tác** (visibility, `/`, multiplicity, default, property string).",
                "Phân biệt 4 ký hiệu tầm nhìn: `+` (public), `-` (private), `#` (protected), `~` (package).",
                "Phân biệt **lớp trừu tượng (abstract class)** và **giao diện (interface)** cùng khái niệm kế thừa, đa kế thừa và đa hình.",
            ],
            "foundations": [
                "Trong mô hình hóa hướng đối tượng (`l05` & bài bổ trợ `object-oriented-modeling`), mỗi **đối tượng** là biểu diễn trừu tượng của một thực thể vật lý hay khái niệm và được đặc trưng bởi **3 yếu tố**: **Trạng thái** (giá trị thuộc tính & kết nối tại thời điểm hiện tại), **Hành vi** (tập thao tác/phản ứng khi nhận thông điệp), và **Định danh (Identity)** (duy nhất, kể cả khi hai đối tượng có toàn bộ giá trị thuộc tính giống hệt nhau!).",
                "**Lớp (Class)** là đặc tả (khuôn mẫu) cho một tập đối tượng có cùng thuộc tính, thao tác, quan hệ và ngữ nghĩa. Trong UML, lớp vẽ bằng hình chữ nhật gồm 3 ngăn chuẩn: (1) Tên lớp, (2) Thuộc tính (attributes), (3) Thao tác (operations).",
            ],
            "definitions": [
                {
                    "term": "Cú pháp thuộc tính UML",
                    "definition": "`[tầm nhìn] [/] tên [: Kiểu] [cơ số] [= giá trị đầu] [{xâu tính chất}]`. Dấu `/` đứng trước tên biểu thị **thuộc tính dẫn xuất (derived attribute)** — giá trị suy ra từ thuộc tính khác.",
                    "symbol": "- /tuổi : int = 0 {readOnly}",
                },
                {
                    "term": "Cú pháp thao tác UML",
                    "definition": "`[tầm nhìn] tên([chiều] thamSố : Kiểu [= mặcĐịnh], ...) [: KiểuTrảVề] [{tính chất}]`. Chiều tham số gồm `in`, `out`, `inout`.",
                    "symbol": "+ rútTiền(sốTiền : double) : boolean",
                },
                {
                    "term": "Phạm vi lớp (Class-scope / Static)",
                    "definition": "Thuộc tính hoặc thao tác dùng chung cho toàn bộ lớp thay vì riêng từng đối tượng; trong UML được ký hiệu bằng **gạch chân** (underline).",
                    "symbol": "+ đếmSốLượng : int (gạch chân)",
                },
                {
                    "term": "Lớp trừu tượng (Abstract Class)",
                    "definition": "Lớp sinh ra từ khái quát hóa, **không thể tạo đối tượng trực tiếp**; có thể chứa cả thao tác trừu tượng lẫn thao tác/thuộc tính cụ thể. Tên lớp (và thao tác trừu tượng) được **in nghiêng** (*italic*) hoặc gắn `{abstract}`.",
                },
                {
                    "term": "Giao diện (Interface)",
                    "definition": "Lớp đặc biệt gắn khuôn dập `<<interface>>` (hoặc ký hiệu hình tròn *lollipop*), chỉ khai báo các thao tác trừu tượng mà không có cài đặt cụ thể.",
                    "symbol": "<<interface>>",
                },
            ],
            "keyPoints": [
                "**2 đối tượng giống hệt trạng thái** (cùng họ tên, ngày sinh...) vẫn là **2 đối tượng khác nhau** nhờ định danh duy nhất (identity).",
                "**Biểu diễn đối tượng** trên Biểu đồ đối tượng: `tênĐốiTượng : TênLớp` (hoặc `: TênLớp` nếu vô danh) — **luôn gạch chân!** Ngăn thuộc tính ghi `tên = giá trị`, **không** có ngăn thao tác.",
                "4 nguyên lý nền tảng HĐT (`object-oriented-modeling` tr. 3): Trừu tượng hóa (Abstraction), Đóng gói (Encapsulation), Khái quát hóa/Kế thừa (Generalization/Inheritance), Đa hình (Polymorphism).",
                "**Đa kế thừa (Multiple inheritance)** cho phép một lớp con kế thừa từ nhiều lớp cha nhưng dễ phát sinh nhập nhằng (xung đột tên thuộc tính/thao tác) — Java/C# dùng 1 lớp cha + nhiều `interface` để tránh.",
                "Trong thiết kế tốt, thuộc tính mặc định có tầm nhìn **private (`-`)** để đảm bảo tính đóng gói.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đọc đúng khai báo lớp TàiKhoản trong UML",
                    "context": "Ngăn thuộc tính có: `- sốTK : String {frozen}`, `- sốDư : double = 0`, `- /lãiDựKiến : double`, `# trạngThái : String`, và `- lãiSuấtChung : double` *(gạch chân)*.",
                    "analysis": "`sốTK` là private và chỉ gán 1 lần lúc khởi tạo (`{frozen}`); `sốDư` private mặc định 0; `/lãiDựKiến` là thuộc tính dẫn xuất tính từ `sốDư` và `lãiSuấtChung`; `trạngThái` protected (lớp con truy cập được); `lãiSuấtChung` gạch chân là **static (class-scope)**.",
                    "takeaway": "Gạch chân ở ngăn thuộc tính/thao tác = `static`; gạch chân ở tên `a : A` = đối tượng (instance); in nghiêng = `abstract`!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Bảng 4 mức tầm nhìn (Visibility) trong UML",
                    "headers": ["Ký hiệu", "Tên tiếng Anh", "Tên tiếng Việt", "Phạm vi truy cập"],
                    "rows": [
                        ["`+`", "public", "Công cộng", "Mọi lớp khác đều truy cập được"],
                        ["`-`", "private", "Riêng tư", "Chỉ trong chính lớp hiện tại"],
                        ["`#`", "protected", "Bảo vệ", "Lớp hiện tại và các **lớp con kế thừa**"],
                        ["`~`", "package", "Gói", "Các phần tử trong **cùng một gói** hẹp nhất"],
                    ],
                },
                {
                    "title": "Phân biệt Lớp (Class) vs Đối tượng (Object) trong UML",
                    "headers": ["Đặc điểm", "Biểu đồ lớp (Class)", "Biểu đồ đối tượng (Object)"],
                    "rows": [
                        ["Nhãn tiêu đề", "`TênLớp` (chữ đậm, không gạch chân)", "`tênĐT : TênLớp` (**gạch chân**!)"],
                        ["Thuộc tính", "Khai báo kiểu & tầm nhìn", "Ghi **giá trị cụ thể** (`tên = \"An\"`)"],
                        ["Thao tác", "Có ngăn thao tác", "Không hiển thị ngăn thao tác"],
                        ["Đường nối", "Liên kết (*Association*, có bội số)", "Kết nối (*Link*, không ghi bội số)"],
                        ["Bản chất", "Mô tả cấu trúc tổng quát", "Ảnh chụp (*snapshot*) tại 1 thời điểm"],
                    ],
                },
                {
                    "title": "Phân biệt Abstract Class vs Interface",
                    "headers": ["Tiêu chí", "Lớp trừu tượng (Abstract Class)", "Giao diện (Interface)"],
                    "rows": [
                        ["Ký hiệu", "Tên *in nghiêng* hoặc `{abstract}`", "`<<interface>>` hoặc vòng tròn (lollipop)"],
                        ["Cài đặt phương thức", "Có thể chứa cả cụ thể lẫn trừu tượng", "Chỉ khai báo thao tác trừu tượng (hợp đồng)"],
                        ["Thuộc tính trạng thái", "Có thể có thuộc tính & constructor", "Không lưu trạng thái thể hiện"],
                        ["Quan hệ với lớp cài đặt", "Kế thừa (**nét liền** tam giác rỗng `──▷`)", "Hiện thực hóa (**đứt nét** tam giác rỗng `- - ▷`)"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m06-p09-01",
                    "Minh họa thuộc tính lớp trong UML (slide l05 trang 9)",
                    "Biểu diễn các thuộc tính của lớp trong UML (slide l05, tr. 9).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m06-p14-01",
                    "Minh họa thao tác lớp trong UML (slide l05 trang 14)",
                    "Biểu diễn các thao tác (operations) của lớp trong UML (slide l05, tr. 14).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m14-p17-01",
                    "Ký hiệu giao diện interface trong UML (slide object-oriented-modeling trang 17)",
                    "Ký hiệu `<<interface>>` và quan hệ hiện thực hóa (slide OOM, tr. 17).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Nhầm ký hiệu `#` (`protected`) với `~` (`package`).",
                "Nhầm **gạch chân** (static / đối tượng) với **in nghiêng** (abstract).",
                "Ghi bội số (multiplicity `1..*`) lên đường *Link* trong Biểu đồ đối tượng.",
            ],
            "mcqTraps": [
                "Dấu gạch chéo `/` trước tên thuộc tính (vd: `/thànhTiền : double`) là **thuộc tính dẫn xuất (derived)** — KHÔNG phải phạm vi truy cập!",
                "Trong OOP/UML, *tồn tại nhiều hình thái khác nhau của cùng một biểu diễn/thông điệp* là **tính đa hình (polymorphism)**.",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-002", "it3120-q-ck242k3-009"],
            "sourceRefs": [
                ref("it3120-mat-006", 6, "SLIDE", "Đối tượng và lớp"),
                ref("it3120-mat-006", 10, "SLIDE", "Tầm nhìn thuộc tính"),
                ref("it3120-mat-006", 13, "SLIDE", "Class-scope"),
                ref("it3120-mat-006", 14, "SLIDE", "Thao tác"),
                ref("it3120-mat-006", 20, "SLIDE", "Lớp trừu tượng"),
                ref("it3120-mat-014", 7, "SLIDE", "Trạng thái, hành vi, định danh"),
                ref("it3120-mat-014", 17, "SLIDE", "Giao diện (Interface)"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-05", "topicId": "it3120-tp-oo-fundamentals"},
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 07 (CH5 - Class Relationships & A&D) ----------------
        {
            "id": "it3120-les-07-class-relationships-ad",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-05",
            "topicId": "it3120-tp-class-relationships",
            "order": 7,
            "title": "Quan hệ giữa các lớp (Class Diagram) & Phân tích vs Thiết kế",
            "summary": "Toàn bộ hệ thống quan hệ trong Biểu đồ lớp UML: Generalization, Realization, Dependency, Association, Aggregation (◇), Composition (◆), Multiplicity, Navigability, Qualifier, Association Class và so sánh Phân tích vs Thiết kế trong RUP.",
            "examPriority": "CORE",
            "objectives": [
                "Nhận diện chính xác cả **6 loại mũi tên/đường nối** trong Biểu đồ lớp UML và ngữ nghĩa tương ứng trong mã nguồn OOP.",
                "Đọc đúng **bội số (multiplicity)** và **vai trò (role)** ở hai đầu liên kết không bao giờ bị đảo ngược.",
                "Phân biệt sâu sắc **Aggregation (`◇`)** vs **Composition (`◆`)** về quyền sở hữu và vòng đời tồn tại.",
                "Áp dụng đúng **Qualifier (hạn định)** và **Association Class (lớp liên kết)**; phân biệt vai trò pha Phân tích vs Thiết kế.",
            ],
            "foundations": [
                "Theo slide `l05` tr. 17, giữa các lớp có **3 nhóm mối liên quan chính**: (1) **Khái quát hóa** (*Generalization* — is-a), (2) **Phụ thuộc** (*Dependency* — uses-a tạm thời), và (3) **Liên kết** (*Association* — quan hệ cấu trúc bền vững, bao gồm hai dạng đặc biệt toàn thể–bộ phận là **Kết nhập / Aggregation** và **Hợp thành / Composition**). Cộng thêm **Hiện thực hóa** (*Realization*) giữa lớp và giao diện.",
                "Mức độ ràng buộc (coupling) tăng dần từ yếu đến mạnh: `Dependency < Association < Aggregation < Composition < Generalization`.",
                "Ở nửa sau chương 5 (`l05` tr. 39–46), RUP tách rõ **Phân tích** (tìm hiểu *vấn đề*, mô hình lý tưởng cỡ nhỏ, đáp ứng yêu cầu chức năng) và **Thiết kế** (tìm hiểu *giải pháp*, mô hình cỡ lớn, xác định kiểu/thao tác/vòng đời, đáp ứng yêu cầu phi chức năng như hiệu năng).",
            ],
            "definitions": [
                {
                    "term": "Phụ thuộc (Dependency)",
                    "definition": "Thay đổi ở lớp `B` có thể ảnh hưởng tới `A` (`A - - -> B`). Trong OOP: `B` thường xuất hiện như tham số phương thức, biến cục bộ, hoặc giá trị trả về của `A` (KHÔNG phải thuộc tính lưu trữ lâu dài).",
                    "symbol": "A - - -> B",
                },
                {
                    "term": "Liên kết (Association)",
                    "definition": "Quan hệ cấu trúc bền vững giữa các lớp; đối tượng `A` giữ tham chiếu tới `B` (thường cài bằng thuộc tính). Có thể có chiều lưu hành (`──>`), vai trò (role) và cơ số (multiplicity).",
                    "symbol": "A ─── B hoặc A ──> B",
                },
                {
                    "term": "Kết nhập (Aggregation)",
                    "definition": "Quan hệ *toàn thể – bộ phận* **lỏng** (has-a): hình thoi **rỗng** `◇` đặt phía **toàn thể**. Bộ phận **có thể tồn tại độc lập** khi toàn thể bị hủy và có thể được chia sẻ bởi nhiều toàn thể (vd: `TrườngĐH ◇── SinhViên`).",
                    "symbol": "ToànThể ◇─── BộPhận",
                },
                {
                    "term": "Hợp thành (Composition)",
                    "definition": "Quan hệ *toàn thể – bộ phận* **chặt**: hình thoi **đặc** `◆` đặt phía **toàn thể**. Mỗi bộ phận thuộc về **tối đa 1 toàn thể** (`1` hoặc `0..1`); khi toàn thể bị hủy, bộ phận **bị hủy theo** (vd: `TrườngĐH ◆── Khoa`, `Ôtô ◆── ĐộngCơ`).",
                    "symbol": "ToànThể ◆─── BộPhận",
                },
                {
                    "term": "Hạn định (Qualifier)",
                    "definition": "Thuộc tính tìm kiếm đặt trong **hộp chữ nhật nhỏ** gắn ở đầu mút phía **lớp xuất phát**, giúp thu hẹp bội số phía đích từ nhiều (`*`) xuống `0..1` hoặc `1` (vd: `NgânHàng [sốTK] ─── 0..1 TàiKhoản`).",
                    "symbol": "A [key] ─── 0..1 B",
                },
                {
                    "term": "Lớp liên kết (Association Class)",
                    "definition": "Lớp gắn với đường liên kết bằng **đường đứt nét** (`- - -`) để lưu thuộc tính/thao tác thuộc về *chính bản thân mối liên kết* đó (vd: `CôngViệc {môTả, ngàyTuyển, lương}` gắn vào liên kết `CôngTy * ─── 1..* Người`).",
                },
            ],
            "keyPoints": [
                "**Cách đọc Multiplicity (Cơ số):** Với `A  m1  ───  m2  B`, hãy đọc: *\"1 cá thể `A` liên kết với `m2` cá thể `B`\"* và *\"1 cá thể `B` liên kết với `m1` cá thể `A`\"*.",
                "Đầu có **hình thoi đặc `◆` (Composition)** chỉ được phép mang cơ số **`1`** hoặc **`0..1`** (KHÔNG bao giờ là `*` hay `1..*`, vì 1 bộ phận không thể thuộc đồng thời nhiều chủ sở hữu độc quyền!).",
                "Đầu **Qualifier** gắn ở lớp **nguồn** (vd: gắn sát `NgânHàng`), còn cơ số bị thu hẹp (`0..1`) nằm ở lớp **đích** (`TàiKhoản`).",
                "Phân biệt nhanh **Dependency vs Association** trong OOP (`l05` tr. 33): `Association` → biến thành viên (field/attribute); `Dependency` → tham số hàm / biến cục bộ / gọi static method.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đặt đúng hình thoi Aggregation và Composition",
                    "context": "Xét 2 cặp: (1) `ĐơnHàng` và `ChiTiếtĐơnHàng`; (2) `ĐộiBóng` và `CầuThủ`.",
                    "analysis": "(1) Xóa `ĐơnHàng` thì `ChiTiếtĐơnHàng` mất ý nghĩa và bị xóa theo → **Composition**: `ĐơnHàng 1 ◆─── 1..* ChiTiếtĐơnHàng`. (2) Giải tán `ĐộiBóng`, `CầuThủ` vẫn tồn tại và có thể chuyển sang đội khác → **Aggregation**: `ĐộiBóng * ◇─── 11..* CầuThủ`.",
                    "takeaway": "Luôn đặt hình thoi (rỗng hay đặc) ở phía **cái TOÀN THỂ (Whole)**!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Bảng tổng hợp 6 loại quan hệ trong Biểu đồ lớp UML",
                    "headers": ["Quan hệ", "Ký hiệu đường", "Đầu mũi tên / thoi", "Ngữ nghĩa", "Mức cài đặt OOP"],
                    "rows": [
                        ["Dependency", "Đứt nét `- - ->`", "Đầu mở `>` (phía bị phụ thuộc)", "A sử dụng tạm B", "Tham số hàm, biến cục bộ"],
                        ["Association", "Nét liền `───` / `──>`", "Không hoặc đầu mở `>`", "A biết/liên kết bền với B", "Thuộc tính (field) tham chiếu"],
                        ["Aggregation", "Nét liền `◇───`", "Thoi **rỗng** phía Whole", "Whole chứa Part (Part sống độc lập)", "Field tham chiếu truyền từ ngoài"],
                        ["Composition", "Nét liền `◆───`", "Thoi **đặc** phía Whole", "Whole sở hữu vòng đời Part", "Whole tự `new` và hủy Part"],
                        ["Generalization", "Nét liền `──▷`", "Tam giác **rỗng** phía Cha", "Con *is-a* Cha", "`extends` (kế thừa lớp)"],
                        ["Realization", "Đứt nét `- - ▷`", "Tam giác **rỗng** phía Interface", "Lớp cài đặt Interface", "`implements` (hiện thực hóa)"],
                    ],
                },
                {
                    "title": "Phân tích (Analysis) vs Thiết kế (Design) theo slide l05 tr. 42",
                    "headers": ["Khía cạnh", "Phân tích (Analysis)", "Thiết kế (Design)"],
                    "rows": [
                        ["Trọng tâm", "Tìm hiểu **vấn đề** (What)", "Tìm hiểu **giải pháp** (How)"],
                        ["Bản chất mô hình", "Bản thiết kế lý tưởng, **cỡ nhỏ**", "Chi tiết công nghệ, **cỡ lớn**"],
                        ["Nội dung chính", "Nắm bắt hành vi và cấu trúc hệ thống", "Xác định thao tác, kiểu thuộc tính, vòng đời đối tượng"],
                        ["Loại yêu cầu ưu tiên", "Yêu cầu **chức năng**", "Đảm bảo **hiệu năng** & yêu cầu **phi chức năng**"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m06-p33-01",
                    "So sánh quan hệ phụ thuộc Dependency và liên kết Association trong OOP (slide l05 trang 33)",
                    "Đối chiếu Dependency vs Association dưới góc nhìn lập trình hướng đối tượng (slide l05, tr. 33).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m06-p34-01",
                    "Minh họa quan hệ kết nhập Aggregation (slide l05 trang 34)",
                    "Ví dụ quan hệ kết nhập Aggregation — hình thoi rỗng (slide l05, tr. 34).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m06-p35-01",
                    "Minh họa quan hệ hợp thành Composition (slide l05 trang 35)",
                    "Ví dụ quan hệ hợp thành Composition — hình thoi đặc (slide l05, tr. 35).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m06-p37-01",
                    "Ví dụ tổng hợp biểu đồ lớp UML (slide l05 trang 37)",
                    "Ví dụ biểu đồ lớp đầy đủ kết hợp các quan hệ (slide l05, tr. 37).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Đặt hình thoi `◇`/`◆` nhầm sang phía **bộ phận (Part)** thay vì phía **toàn thể (Whole)**.",
                "Ghi bội số `*` ở đầu hình thoi đặc `◆` của Composition (vi phạm tính sở hữu duy nhất).",
                "Đọc ngược bội số (`Trường 1 ─── * SinhViên` lại đọc thành \"1 sinh viên học nhiều trường\").",
                "Nối Association Class bằng đường **nét liền** thay vì đường **đứt nét**.",
            ],
            "mcqTraps": [
                "Bẫy cực phổ biến trong đề thi `IT3120` (như đề 20242, 20251): phân biệt **4 mũi tên** bằng hình ảnh — nhớ cặp **(nét liền vs đứt nét)** × **(tam giác rỗng vs đầu mở vs thoi rỗng vs thoi đặc)**!",
                "Phân biệt `0..*` (hoặc `*` — cho phép 0) với `1..*` (bắt buộc ít nhất 1).",
                "Liên kết *n-ngôi (n-ary, n ≥ 3)* biểu diễn bằng **hình thoi rỗng lớn ở trung tâm** nối tới tất cả các lớp tham gia (không phải Aggregation!).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k4-002", "it3120-q-ck242k4-008"],
            "sourceRefs": [
                ref("it3120-mat-006", 17, "SLIDE", "3 nhóm quan hệ lớp"),
                ref("it3120-mat-006", 22, "SLIDE", "Dependency"),
                ref("it3120-mat-006", 27, "SLIDE", "Multiplicity"),
                ref("it3120-mat-006", 28, "SLIDE", "Qualifier"),
                ref("it3120-mat-006", 29, "SLIDE", "Association Class"),
                ref("it3120-mat-006", 31, "SLIDE", "Aggregation"),
                ref("it3120-mat-006", 32, "SLIDE", "Composition"),
                ref("it3120-mat-006", 42, "SLIDE", "Phân tích vs Thiết kế"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-05", "topicId": "it3120-tp-class-relationships"},
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 08 (CH6 - BCE) ----------------
        {
            "id": "it3120-les-08-uc-structural-bce",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-06",
            "topicId": "it3120-tp-bce-analysis",
            "order": 8,
            "title": "Phân tích cấu trúc ca sử dụng: Mô hình BCE (Boundary–Control–Entity)",
            "summary": "Nguyên tắc phân tích ca sử dụng dẫn dắt (use-case driven), 3 loại lớp phân tích Boundary (3 nhóm con), Control, Entity, quy tắc liên kết hợp lệ giữa Actor–B–C–E và tổng hợp biểu đồ lớp phân tích (VOPC).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt rõ trách nhiệm và biểu tượng stereotype của 3 lớp phân tích: `<<boundary>>`, `<<control>>`, `<<entity>>`.",
                "Nêu được 3 loại lớp biên (`<<boundary>>`): giao diện người dùng, giao diện hệ thống ngoài và giao diện thiết bị.",
                "Áp dụng đúng quy tắc giao tiếp hợp lệ giữa **Actor ↔ Boundary ↔ Control ↔ Entity**.",
                "Hiểu cách tổng hợp biểu đồ lớp phân tích từ các ca sử dụng riêng lẻ (View of Participating Classes — VOPC).",
            ],
            "foundations": [
                "Từ đặc tả ca sử dụng (góc nhìn hộp đen), bước **Phân tích cấu trúc** mở hộp đen để phát hiện các lớp phân tích cộng tác thực hiện ca sử dụng đó. RUP/UML dùng mô hình **BCE (Boundary – Control – Entity)** (hay ECB) để tách biệt rõ 3 mối quan tâm: giao tiếp bên ngoài, điều phối luồng nghiệp vụ và lưu trữ dữ liệu miền.",
                "Sự phân tách này giúp hệ thống **dễ bảo trì**: thay đổi giao diện người dùng hoặc giao thức bên ngoài chỉ chạm tới `<<boundary>>`; đổi quy trình UC chỉ chạm tới `<<control>>`; còn `<<entity>>` ổn định và tái sử dụng qua nhiều ca sử dụng.",
            ],
            "definitions": [
                {
                    "term": "Lớp biên (<<boundary>>)",
                    "definition": "Chịu trách nhiệm giao tiếp giữa **Actor bên ngoài** và bên trong hệ thống. Quy tắc kinh nghiệm: **1 lớp biên cho mỗi cặp (Actor, Use Case)**.",
                    "symbol": "<<boundary>> (vòng tròn có chân chữ T bên trái)",
                    "note": "3 loại: (1) Giao diện người sử dụng, (2) Giao diện hệ thống ngoài, (3) Giao diện thiết bị.",
                },
                {
                    "term": "Lớp thực thể (<<entity>>)",
                    "definition": "Chịu trách nhiệm lưu trữ và quản lý **thông tin bền vững (miền nghiệp vụ)** được sử dụng trong hệ thống; thường trích chọn từ mô hình lĩnh vực (domain model) và tái sử dụng qua nhiều UC.",
                    "symbol": "<<entity>> (vòng tròn có gạch ngang đáy)",
                },
                {
                    "term": "Lớp điều khiển (<<control>>)",
                    "definition": "Chịu trách nhiệm **điều phối hoạt động** và logic luồng xử lý của ca sử dụng. Quy tắc kinh nghiệm: mỗi ca sử dụng có **ít nhất 1 lớp điều khiển**.",
                    "symbol": "<<control>> (vòng tròn có mũi tên vòng trên đỉnh)",
                },
            ],
            "keyPoints": [
                "**3 loại lớp biên** (`l06` tr. 10) đều chỉ tập trung vào *thông tin trao đổi*, **KHÔNG** đi sâu chi tiết mỹ thuật UI hay cài đặt giao thức vật lý ở giai đoạn phân tích.",
                "**Quy tắc liên kết chuẩn trong BCE (rất hay hỏi thi!):**\n  - `Actor` **CHỈ** giao tiếp trực tiếp với `<<boundary>>` (KHÔNG nối trực tiếp Actor ↔ Control hay Actor ↔ Entity!).\n  - `<<boundary>>` giao tiếp với `Actor` và `<<control>>` (tránh nối trực tiếp Boundary ↔ Entity).\n  - `<<control>>` giao tiếp với `<<boundary>>`, `<<entity>>` và `<<control>>` khác.\n  - `<<entity>>` giao tiếp với `<<control>>` và `<<entity>>` khác.",
                "Khi tổng hợp biểu đồ lớp toàn hệ thống (`l06` tr. 19): hợp nhất các lớp thực thể trùng tên/ngữ nghĩa giữa nhiều UC, giữ thống nhất thuộc tính, thao tác và liên kết.",
                "Lớp `<<entity>>` thường ánh xạ thành tầng nghiệp vụ & bảng CSDL bền vững; `<<control>>` ánh xạ sang tầng ứng dụng; `<<boundary>>` ánh xạ sang tầng trình bày / adapter tích hợp.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Phân tích BCE cho ca sử dụng \"Thanh toán giỏ hàng\"",
                    "context": "Khách hàng bấm thanh toán giỏ hàng; hệ thống kiểm tra tồn kho, tính tiền và kết nối Ngân hàng xác thực giao dịch.",
                    "analysis": "- `<<boundary>>`: `MànHìnhThanhToán` (giao diện người dùng cho Khách hàng) và `GiaoDiệnNgânHàng` (giao diện hệ thống ngoài cho Ngân hàng).\n- `<<control>>`: `ĐiềuKhiểnThanhToán` (điều phối kiểm tra giỏ, gọi ngân hàng, tạo hóa đơn).\n- `<<entity>>`: `GiỏHàng`, `SảnPhẩm`, `ĐơnHàng`, `HóaĐơn`.",
                    "takeaway": "Mỗi tác nhân bên ngoài (cả Khách hàng lẫn Ngân hàng) đều có lớp `<<boundary>>` riêng ngăn cách với lõi hệ thống!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Ma trận giao tiếp hợp lệ giữa Actor và BCE",
                    "headers": ["Từ \\ Tới", "Actor", "`<<boundary>>`", "`<<control>>`", "`<<entity>>`"],
                    "rows": [
                        ["**Actor**", "Không", "**CÓ**", "Không", "Không"],
                        ["**`<<boundary>>`**", "**CÓ**", "Hạn chế", "**CÓ**", "Tránh / Không"],
                        ["**`<<control>>`**", "Không", "**CÓ**", "**CÓ**", "**CÓ**"],
                        ["**`<<entity>>`**", "Không", "Tránh / Không", "**CÓ**", "**CÓ**"],
                    ],
                },
                {
                    "title": "So sánh 3 loại lớp phân tích BCE",
                    "headers": ["Lớp phân tích", "Vai trò chính", "Vòng đời điển hình", "Tái sử dụng giữa các UC"],
                    "rows": [
                        ["`<<boundary>>`", "Giao tiếp vào/ra với Actor (người/HT ngoài/thiết bị)", "Gắn với phiên/màn hình UC", "Thấp – trung bình"],
                        ["`<<control>>`", "Điều phối trình tự, luật xử lý của UC", "Tồn tại trong thời gian chạy UC", "Thấp (gắn riêng từng UC)"],
                        ["`<<entity>>`", "Lưu trữ dữ liệu & logic miền bền vững", "Lâu dài (lưu CSDL)", "**Rất cao** (dùng chung nhiều UC)"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m07-p12-01",
                    "Biểu tượng và ví dụ lớp thực thể entity (slide l06 trang 12)",
                    "Ký hiệu khuôn dập `<<entity>>` trong phân tích cấu trúc UC (slide l06, tr. 12).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p16-01",
                    "Biểu đồ lớp phân tích cho ca sử dụng VOPC (slide l06 trang 16)",
                    "Kết quả lập biểu đồ lớp cho ca sử dụng theo mô hình BCE (slide l06, tr. 16).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Cho `Actor` gửi thông điệp trực tiếp vào `<<entity>>` hoặc `<<control>>` (bỏ qua lớp biên `<<boundary>>`).",
                "Quên tạo `<<boundary>>` cho **tác nhân phụ** là hệ thống ngoài (vd: Ngân hàng, Máy in, Đầu đọc thẻ).",
                "Dồn toàn bộ dữ liệu miền vào `<<control>>` (tạo God Controller) hoặc nhét code hiển thị UI vào `<<entity>>`.",
            ],
            "mcqTraps": [
                "Trong pha phân tích, `<<boundary>>` loại giao diện người dùng tập trung vào **thông tin trao đổi**, **KHÔNG** tập trung vào thiết kế mỹ thuật UI (màu sắc, font chữ).",
                "Lớp ổn định nhất và tái sử dụng cao nhất trong 3 lớp BCE là **`<<entity>>`**.",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-003", "it3120-q-ck242k3-004"],
            "sourceRefs": [
                ref("it3120-mat-007", 8, "SLIDE", "Lớp biên"),
                ref("it3120-mat-007", 10, "SLIDE", "3 loại lớp biên"),
                ref("it3120-mat-007", 12, "SLIDE", "Lớp thực thể"),
                ref("it3120-mat-007", 14, "SLIDE", "Lớp điều khiển"),
                ref("it3120-mat-007", 16, "SLIDE", "Biểu đồ lớp cho ca sử dụng"),
                ref("it3120-mat-007", 19, "SLIDE", "Tổng hợp biểu đồ lớp"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-06", "topicId": "it3120-tp-bce-analysis"},
            "estimatedMinutes": 25,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 09 (CH6 - Sequence & Communication) ----------------
        {
            "id": "it3120-les-09-interaction-sequence-comm",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-06",
            "topicId": "it3120-tp-interaction-diagrams",
            "order": 9,
            "title": "Phân tích tương tác: Biểu đồ trình tự (Sequence) & Giao tiếp (Communication)",
            "summary": "Kỹ thuật mô hình hóa tương tác giữa các đối tượng trong kịch bản UC: các loại thông điệp (đồng bộ, không đồng bộ, trả về, lost, found), lifeline, focus of control, combined fragments (opt/alt/loop), đánh số Communication Diagram và đối chiếu với Biểu đồ lớp.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt 5 loại thông điệp UML 2.0: đồng bộ (synchronous), không đồng bộ (asynchronous), trả về (return), mất hút (lost), kiếm được (found).",
                "Đọc/vẽ chính xác **Biểu đồ trình tự (Sequence Diagram)**: trục ngang (đối tượng), trục dọc (thời gian), lifeline, focus of control (activation bar) và khung kết hợp (`opt`, `alt`, `loop`, `par`, `ref`).",
                "Đọc chính xác cú pháp đánh số lồng nhau và bước trước (`1.1, 2.3/ C3.1.2:`) trên **Biểu đồ giao tiếp (Communication Diagram)**.",
                "Áp dụng quy tắc **đối chiếu biểu đồ tương tác ↔ biểu đồ lớp** (mọi thông điệp gửi đến `B` đòi hỏi thao tác public ở `B` và đường kết nối từ `A` tới `B`).",
            ],
            "foundations": [
                "Biểu đồ trình tự (*Sequence Diagram*) và Biểu đồ giao tiếp (*Communication Diagram* — UML 1.x gọi là *Collaboration Diagram*) là **hai biểu đồ tương tác tương đương về mặt ngữ nghĩa** nhưng nhấn mạnh hai khía cạnh khác nhau: Sequence làm nổi bật **thứ tự thời gian** (từ trên xuống dưới), còn Communication làm nổi bật **cấu trúc kết nối không gian** giữa các đối tượng.",
                "Một ca sử dụng có thể chứa nhiều kịch bản (1 luồng chính + nhiều luồng phụ/ngoại lệ); mỗi biểu đồ tương tác thường mô tả một kịch bản cụ thể hoặc gom các nhánh nhỏ bằng Combined Fragment (`opt`, `alt`, `loop`).",
            ],
            "definitions": [
                {
                    "term": "Thông điệp đồng bộ (Synchronous Message)",
                    "definition": "Lời gọi thao tác lồng nhau: bên gửi chuyển điều khiển cho bên nhận rồi **tạm dừng chờ** đến khi bên nhận hoàn thành và trả điều khiển. Thông điệp trả về (mũi tên đứt nét) có thể vẽ tường minh hoặc lược bỏ.",
                    "symbol": "────▶ (nét liền, tam giác ĐẶC)",
                },
                {
                    "term": "Thông điệp không đồng bộ (Asynchronous Message)",
                    "definition": "Chuyển giao điều khiển phẳng (gửi tín hiệu vào hàng đợi): bên gửi **không chờ**, tiếp tục làm việc khác ngay. Nếu có trả về thì **phải vẽ tường minh**.",
                    "symbol": "────> (nét liền, đầu mũi tên MỞ)",
                },
                {
                    "term": "Thông điệp trả về (Reply / Return Message)",
                    "definition": "Trả kết quả và quyền điều khiển về cho bên gọi.",
                    "symbol": "- - - -> (nét đứt, đầu mở)",
                },
                {
                    "term": "Lost Message & Found Message (UML 2.0)",
                    "definition": "**Lost (mất hút):** biết nơi gửi, nơi nhận ngoài phạm vi (hình tròn đen ở **cuối** `──>●`). **Found (kiếm được):** biết nơi nhận, nơi gửi ngoài phạm vi (hình tròn đen ở **gốc** `●──>`).",
                },
                {
                    "term": "Tiêu trình điều khiển (Focus of Control / Activation Bar)",
                    "definition": "Hình chữ nhật hẹp đặt dọc trên đường đời (**lifeline** — đường đứt nét dọc) chỉ khoảng thời gian đối tượng đang nắm giữ điều khiển/thực thi.",
                },
                {
                    "term": "Bước trước (Predecessor) & Biểu thức trình tự (Communication)",
                    "definition": "Danh sách số thứ tự kết thúc bằng `/` yêu cầu đồng bộ (vd: `1.1, 2.3/`); biểu thức trình tự chấm phân cấp kết thúc bằng `:` thể hiện lời gọi lồng nhau (vd: `1.1.2:`, lặp `* [i:=1..n]:`, điều kiện `[x<0]:`).",
                },
            ],
            "keyPoints": [
                "**Combined Fragments trọng tâm** (`l06` tr. 37):\n  - `opt` (`if`): thực thi khi `[điều kiện]` đúng (1 ngăn).\n  - `alt` (`if / else`): nhiều ngăn cách nhau bởi **đường kẻ ngang đứt nét**, chỉ chạy ngăn đầu tiên có `[guard]` đúng.\n  - `loop` (`for / while`): lặp theo `[điều kiện]` hoặc `[min..max]`.\n  - *(Mở rộng UML 2.x)*: `par` (song song), `ref` (tham chiếu biểu đồ tuần tự khác), `break` (thoát khung bao).",
                "Đối tượng tạo mới giữa chừng (`<<create>>` — mũi tên đứt nét trỏ thẳng vào hộp đầu của đối tượng); hủy đối tượng vẽ dấu **`X`** lớn cuối lifeline.",
                "**Quy tắc đối chiếu vàng sang Biểu đồ lớp** (`l06` tr. 66–70):\n  1. Đối tượng lớp `A` gửi thông điệp `m(args)` tới đối tượng lớp `B` ⇒ lớp **`B` (bên nhận)** phải có thao tác **public (`+`)** tương ứng `m(args)`, lớp `A` có thao tác gửi đi, và giữa `A` và `B` **phải có đường kết nối/truy cập**.\n  2. *Ngoại lệ:* thông điệp gửi đến **tác nhân người** (chỉ là hướng dẫn dùng) hoặc **thiết bị** (kích hoạt cảm biến/động cơ); riêng **hệ thống ngoài** cần lớp đại diện có thao tác tương ứng.",
                "Chuyển từ Sequence sang Code (`l06` tr. 41): trình tự thông điệp gọi ra trong 1 activation bar của `A` chính là thân phương thức tương ứng của lớp `A`!",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đọc đúng biểu thức trình tự trên Communication Diagram",
                    "context": "Trên biểu đồ giao tiếp thấy: `1: dànhSẵn(d)`, `1.1: lấyDanhSáchMục()`, `1.2 * [i:=1..n]: kiểmTraTồn(mục[i])`, `1.3 [đủHàng]: giữHàng(d)`.",
                    "analysis": "Lời gọi `1` kích hoạt phương thức `dànhSẵn(d)`. *Bên trong* thân `dànhSẵn(d)`, hệ thống lần lượt gọi `1.1`, lặp `n` lần `1.2`, rồi nếu `[đủHàng]` mới gọi `1.3`. Do dùng ký pháp chấm phân cấp (`1.1`, `1.2`, `1.3`), ta biết tất cả được lồng trong `1`.",
                    "takeaway": "Ký hiệu `1.1, 2.3/ 3: inHóaĐơn()` nghĩa là `3` chỉ gửi đi **sau khi cả `1.1` và `2.3` đã hoàn tất**!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Bảng các loại thông điệp trong Sequence Diagram (UML 2.0)",
                    "headers": ["Loại thông điệp", "Nét đường", "Đầu mũi tên", "Bên gửi có chờ?"],
                    "rows": [
                        ["Đồng bộ (Synchronous)", "Nét liền", "Tam giác **đặc** (`▶`)", "**Có** (tạm dừng chờ trả về)"],
                        ["Không đồng bộ (Asynchronous)", "Nét liền", "Đầu mũi tên **mở** (`>`)", "**Không** (chạy tiếp ngay)"],
                        ["Trả về (Return / Reply)", "Nét đứt", "Đầu mũi tên **mở** (`>`)", "Trả quyền điều khiển"],
                        ["Tạo đối tượng (`<<create>>`)", "Nét đứt", "Đầu mở trỏ vào **hộp đối tượng**", "Khởi tạo đối tượng mới"],
                        ["Mất hút (Lost)", "Nét liền", "Trỏ vào **chấm tròn đen** (`──>●`)", "Nơi nhận ngoài phạm vi"],
                        ["Kiếm được (Found)", "Nét liền", "Xuất phát từ **chấm tròn đen** (`●──>`)", "Nơi gửi ngoài phạm vi"],
                    ],
                },
                {
                    "title": "So sánh Sequence Diagram vs Communication Diagram",
                    "headers": ["Tiêu chí", "Sequence Diagram (Trình tự)", "Communication Diagram (Giao tiếp)"],
                    "rows": [
                        ["Điểm mạnh hiển thị", "**Thứ tự thời gian** (trục dọc trên → dưới)", "**Cấu trúc kết nối** giữa các đối tượng"],
                        ["Lifeline & Activation", "Có đường đời dọc & focus of control", "Không vẽ lifeline / activation bar"],
                        ["Cách đọc thứ tự", "Đọc từ trên xuống dưới", "Đọc **số thứ tự chấm phân cấp** (`1`, `1.1`, `1.2`...)"],
                        ["Phù hợp khi", "Kịch bản dài, có `opt`/`alt`/`loop` phức tạp", "Cần đối chiếu nhanh quan hệ tĩnh & kết nối lớp"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m07-p30-01",
                    "Ký hiệu thông điệp lost và found trong UML 2.0 (slide l06 trang 30)",
                    "Thông điệp mất hút (lost) và kiếm được (found) trong UML 2.0 (slide l06, tr. 30).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p33-01",
                    "Ví dụ Biểu đồ trình tự Sequence Diagram (slide l06 trang 33)",
                    "Ví dụ biểu đồ trình tự với lifeline, focus of control và thông điệp (slide l06, tr. 33).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p37-01",
                    "Combined fragments opt, alt, loop trong Sequence Diagram (slide l06 trang 37)",
                    "Cú pháp điều kiện `opt`, `alt` và lặp `loop` trong Sequence Diagram (slide l06, tr. 37).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p41-01",
                    "Ánh xạ Biểu đồ trình tự sang mã nguồn (slide l06 trang 41)",
                    "Cách ánh xạ thông điệp trên Biểu đồ trình tự sang code OOP (slide l06, tr. 41).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p56-01",
                    "Ví dụ Biểu đồ giao tiếp Communication Diagram (slide l06 trang 56)",
                    "Ví dụ đánh số thông điệp trên Biểu đồ giao tiếp (slide l06, tr. 56).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m07-p66-01",
                    "Đối chiếu thông điệp sang thao tác lớp (slide l06 trang 66)",
                    "Quy tắc thêm thao tác vào lớp nhận khi đối chiếu biểu đồ tương tác và biểu đồ lớp (slide l06, tr. 66).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Nhầm đầu mũi tên **tam giác đặc** (đồng bộ) với **đầu mũi tên mở** (không đồng bộ).",
                "Thêm thao tác tương ứng với thông điệp vào **lớp gửi** thay vì **lớp nhận**!",
                "Quên vẽ đường gạch ngang đứt nét ngăn cách giữa các nhánh `if` / `else` trong khung `alt`.",
                "Ghi tên lớp mà quên dấu hai chấm hoặc gạch chân đối tượng (`: Lớp` vs `tên : Lớp`).",
            ],
            "mcqTraps": [
                "Thông điệp gửi từ `A` đến `B`: thao tác công cộng thuộc về **lớp `B` (bên nhận)**!",
                "Trong UML 2.0, **Lost** có chấm đen ở *đích* (`──>●`), **Found** có chấm đen ở *nguồn* (`●──>`).",
                "Phân biệt mũi tên nét liền đầu tam giác **đặc** (`▶` = synchronous message trong Sequence) vs tam giác **rỗng** (`▷` = Generalization trong Class Diagram!).",
                "Đừng quên: UML 1.3 trở về trước dùng **mũi tên nửa** cho thông điệp không đồng bộ, UML 2.0 dùng **mũi tên mở thường** (`>`).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-010", "it3120-q-ck242k3-011"],
            "sourceRefs": [
                ref("it3120-mat-007", 28, "SLIDE", "Thông điệp đồng bộ"),
                ref("it3120-mat-007", 29, "SLIDE", "Thông điệp không đồng bộ"),
                ref("it3120-mat-007", 30, "SLIDE", "Lost & Found message"),
                ref("it3120-mat-007", 35, "SLIDE", "Focus of control"),
                ref("it3120-mat-007", 37, "SLIDE", "opt, alt, loop"),
                ref("it3120-mat-007", 52, "SLIDE", "Communication predecessor"),
                ref("it3120-mat-007", 53, "SLIDE", "Biểu thức trình tự"),
                ref("it3120-mat-007", 66, "SLIDE", "Đối chiếu thao tác lớp"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-06", "topicId": "it3120-tp-interaction-diagrams"},
            "estimatedMinutes": 45,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 10 (CH6.1 - State Machine) ----------------
        {
            "id": "it3120-les-10-state-machine-diagram",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-06",
            "topicId": "it3120-tp-state-machine",
            "order": 10,
            "title": "Phân tích ứng xử: Biểu đồ máy trạng thái (State Machine Diagram)",
            "summary": "Đối tượng chủ động vs bị động, 4 loại sự kiện (call, signal, after, when), cú pháp dịch chuyển event [guard] / action, phân biệt action (tức thời) vs activity (có thời lượng, ngắt được), entry/do/exit và 6 thời điểm hành động quanh một trạng thái.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt đối tượng **chủ động** (cần State Machine) và **bị động** (chỉ khoảng 10–20% số lớp cần vẽ, và nên có ≥ 3 trạng thái).",
                "Phân loại chính xác **4 loại sự kiện**: Call, Signal, Time (`after`), Change (`when`).",
                "Viết/đọc chuẩn cú pháp dịch chuyển `event(params) [guard] / action` và `^ target.event(params)`.",
                "Phân biệt **hành động (action)** (tức thời, không ngắt) vs **hoạt động (activity)** (tốn thời gian, có thể bị ngắt) cùng `entry` / `do` / `exit` và **6 thời điểm** quanh một trạng thái.",
            ],
            "foundations": [
                "Nếu Biểu đồ tương tác mô tả cách *nhiều* đối tượng phối hợp trong *1* ca sử dụng, thì **Biểu đồ máy trạng thái (State Machine Diagram)** là cách nhìn **bên trong 1 đối tượng** xuyên suốt toàn bộ vòng đời (qua mọi ca sử dụng). Nó là một ô-tô-mát hữu hạn có đầu vào (sự kiện) và đầu ra (hành động/hoạt động/sự kiện gửi đi).",
                "Không phải lớp nào cũng cần vẽ máy trạng thái: chỉ **10%–20%** số lớp (các đối tượng chủ động có hành vi phụ thuộc trạng thái hiện tại, vd: `ĐơnHàng`, `ChuyếnHàng`, `TàiKhoản`) mới cần; và theo slide `l06.1` tr. 29, **không cần vẽ nếu có ít hơn 3 trạng thái**.",
            ],
            "definitions": [
                {
                    "term": "Trạng thái (State)",
                    "definition": "Sự trừu tượng hóa hay tổ hợp của một tập giá trị thuộc tính và kết nối của đối tượng trong một khoảng thời gian, thỏa mãn một điều kiện hoặc đang chờ sự kiện.",
                    "symbol": "Hình chữ nhật bo góc",
                },
                {
                    "term": "4 loại sự kiện (Events)",
                    "definition": "2 loại qua thông điệp: **Call event** (gọi thao tác — *đồng bộ*) & **Signal event** (tín hiệu — *không đồng bộ*). 2 loại khách quan: **Time event** (`after 2 seconds`) & **Change event** (`when độCao < 1000`).",
                },
                {
                    "term": "Cú pháp dịch chuyển (Transition)",
                    "definition": "`sựKiệnTới(thamSố) [điềuKiện] / thaoTác(thamSố)` hoặc `sựKiệnTới(thamSố) [điềuKiện] ^ đốiTượngĐích.sựKiệnGửiĐi(thamSố)`. Dịch chuyển là **tức thời**, nên đầu ra trên dịch chuyển chỉ là **action** hoặc **event** (KHÔNG thể là activity!).",
                    "symbol": "event [guard] / action",
                },
                {
                    "term": "entry / exit / do (Đầu ra bên trong trạng thái)",
                    "definition": "`entry / action`: chạy khi vừa bước vào trạng thái; `exit / action`: chạy ngay trước khi rời trạng thái; `do / activity`: hoạt động kéo dài bên trong trạng thái (có thể bị ngắt khi có dịch chuyển ra ngoài).",
                },
                {
                    "term": "Hoạt động liên tục vs hữu hạn",
                    "definition": "**Liên tục:** lặp kéo dài, chỉ dừng khi rời trạng thái. **Hữu hạn:** tuần tự, tự dừng sau một khoảng thời gian hoặc khi xong (có thể kích hoạt dịch chuyển tự động không tên).",
                },
            ],
            "keyPoints": [
                "**6 thời điểm xuất hiện hành động/hoạt động quanh 1 trạng thái** (`l06.1` tr. 21): (1) Hành động trên dịch chuyển *tới* trạng thái; (2) `entry` khi vào; (3) `do` hoạt động định sẵn trong trạng thái; (4) Hành động gắn với **sự kiện nội (internal transition)** (không kích hoạt `exit`/`entry`!); (5) `exit` khi rời đi; (6) Hành động trên dịch chuyển *rời* trạng thái.",
                "**Số trạng thái đầu & cuối** (`l06.1` tr. 31): Mỗi máy trạng thái có **đúng 1 trạng thái đầu (`●`)** (trừ vùng song song), nhưng **có thể có nhiều trạng thái cuối (`◉`)** với tên gọi khác nhau (vd: `Đã giao`, `Đã hủy`).",
                "**Cảnh giới (`[guard]`)** dùng để làm cho máy trạng thái trở nên **xác định (deterministic)** khi cùng 1 sự kiện có thể dẫn tới nhiều đích.",
                "**Self-transition** (mũi tên tự quay về chính trạng thái đó) **CÓ** kích hoạt `exit` rồi `entry`; ngược lại **Internal transition** (viết bên trong khung trạng thái `ev / act`) **KHÔNG** kích hoạt `exit` và `entry`!",
                "**Đối chiếu động ↔ tĩnh** (`l06.1` tr. 38–41): sự kiện `call` phải tương ứng thao tác trong Class Diagram; `[guard]` và sự kiện `when` phải tham chiếu thuộc tính/liên kết tồn tại trong lớp.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Thứ tự thực thi khi dịch chuyển từ S1 sang S2",
                    "context": "Đang ở trạng thái `S1` (có `exit / a1`), nhận sự kiện `ev [ok] / a2` dẫn sang `S2` (có `entry / a3` và `do / act4`).",
                    "analysis": "Thứ tự chuẩn UML: ngắt `do` của `S1` (nếu đang chạy) → chạy **`a1`** (`exit` của `S1`) → chạy **`a2`** (action trên dịch chuyển) → chạy **`a3`** (`entry` của `S2`) → bắt đầu **`act4`** (`do` của `S2`).",
                    "takeaway": "Ghi nhớ chuỗi: **`exit` cũ → `action` chuyển → `entry` mới → `do` mới**!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "4 loại sự kiện (Event) trong State Machine Diagram",
                    "headers": ["Loại sự kiện", "Nguồn gốc", "Đồng bộ?", "Cú pháp / Từ khóa mẫu"],
                    "rows": [
                        ["Call event (Gọi)", "Nhận lời gọi thao tác", "Đồng bộ", "`thanhToán(sốTiền)`"],
                        ["Signal event (Tín hiệu)", "Nhận tín hiệu bất đồng bộ", "Không đồng bộ", "`<<signal>> HếtPin`"],
                        ["Time event (Thời gian)", "Trôi qua mốc/khoảng thời gian", "Khách quan", "`after(2 seconds)`, `at(12:00)`"],
                        ["Change event (Thay đổi)", "Điều kiện chuyển từ false → true", "Khách quan", "`when(độCao < 1000)`"],
                    ],
                },
                {
                    "title": "Hành động (Action) vs Hoạt động (Activity)",
                    "headers": ["Tiêu chí", "Hành động (Action)", "Hoạt động (Activity)"],
                    "rows": [
                        ["Thời lượng", "Coi như **tức thời** (atomic)", "**Cần thời gian** thực thi"],
                        ["Khả năng bị ngắt", "**Không** bị ngắt ngang", "**Có thể** tạm dừng hoặc ngắt khi rời trạng thái"],
                        ["Vị trí gắn", "Trên **dịch chuyển**, `entry`, `exit`, internal event", "Gắn với **`do`** bên trong trạng thái"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m08-p13-01",
                    "Minh họa dịch chuyển trạng thái trong State Machine Diagram (slide l06.1 trang 13)",
                    "Cấu trúc dịch chuyển giữa các trạng thái (slide l06.1, tr. 13).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m08-p14-01",
                    "Dịch chuyển có điều kiện cảnh giới guard (slide l06.1 trang 14)",
                    "Sử dụng guard condition `[điều kiện]` để đảm bảo máy trạng thái xác định (slide l06.1, tr. 14).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m08-p22-01",
                    "Hành động và hoạt động do trong trạng thái (slide l06.1 trang 22)",
                    "Phân biệt action tức thời và activity `do` có thời lượng (slide l06.1, tr. 22).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m08-p41-01",
                    "Đối chiếu Biểu đồ máy trạng thái và Biểu đồ lớp Chuyến hàng (slide l06.1 trang 41)",
                    "Đối chiếu mô hình động (State Machine) với mô hình tĩnh (Class Diagram) cho lớp Chuyến hàng (slide l06.1, tr. 41).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Gắn **activity** (kéo dài, có thể ngắt) lên mũi tên dịch chuyển (chỉ được gắn **action** tức thời!).",
                "Đảo ngược thứ tự `action` trên transition với `exit` của trạng thái cũ (`exit` chạy **trước** transition action!).",
                "Đặt **động từ hành động** làm tên trạng thái thay vì tính từ/danh từ mô tả trạng thái (vd: nên là *Đang chờ duyệt*, *Đã hủy*).",
            ],
            "mcqTraps": [
                "Phân biệt **`after(...)`** (sự kiện *thời gian*) vs **`when(...)`** (sự kiện *thay đổi điều kiện*).",
                "`entry` và `exit` chỉ kích hoạt **action**; **`do`** kích hoạt **activity**.",
                "**Internal transition** KHÔNG chạy `exit`/`entry`, trong khi **self-transition** CÓ chạy `exit` rồi `entry`!",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck232-002", "it3120-q-ck232-003"],
            "sourceRefs": [
                ref("it3120-mat-008", 5, "SLIDE", "Đối tượng chủ động vs bị động"),
                ref("it3120-mat-008", 8, "SLIDE", "Call & Signal event"),
                ref("it3120-mat-008", 9, "SLIDE", "Time & Change event"),
                ref("it3120-mat-008", 17, "SLIDE", "Cú pháp dịch chuyển"),
                ref("it3120-mat-008", 20, "SLIDE", "entry, exit, do"),
                ref("it3120-mat-008", 21, "SLIDE", "6 thời điểm quanh trạng thái"),
                ref("it3120-mat-008", 29, "SLIDE", "Quy tắc < 3 trạng thái"),
                ref("it3120-mat-008", 38, "SLIDE", "Đối chiếu động ↔ tĩnh"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-06", "topicId": "it3120-tp-state-machine"},
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 11 (CH7 - Architecture) ----------------
        {
            "id": "it3120-les-11-architecture-views-patterns",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-07",
            "topicId": "it3120-tp-arch-views-patterns",
            "order": 11,
            "title": "Kiến trúc hệ thống: 4+1 Views, Package, Mẫu kiến trúc, Component & Deployment",
            "summary": "Kiến trúc phần mềm theo mô hình 4+1 góc nhìn, thiết kế Biểu đồ gói (cố kết mạnh, tương liên yếu, tránh phụ thuộc vòng), 4 mẫu kiến trúc (Layered, MVC, Microservices, Event-bus), Biểu đồ thành phần, Biểu đồ triển khai và góc nhìn tiến trình.",
            "examPriority": "CORE",
            "objectives": [
                "Mô tả được **mô hình 4+1 góc nhìn kiến trúc** (Kruchten) và biểu đồ UML tương ứng cho mỗi góc nhìn.",
                "Áp dụng nguyên tắc gom nhóm **Biểu đồ gói (Package)**: cố kết mạnh trong gói, phụ thuộc lỏng giữa các gói, **tránh phụ thuộc vòng**.",
                "So sánh **4 mẫu kiến trúc** trình bày trong slide: **Layered (Phân tầng)**, **MVC**, **Microservices**, **Event-bus**.",
                "Phân biệt 3 loại thành phần, **5 khuôn dập chuẩn** của Component Diagram, **2 mức** và **2 loại nút** của Deployment Diagram (`<<device>>`, `<<execution env>>`), cùng 2 chiến lược phân phối tiến trình (**Inside-Out** vs **Outside-In**).",
            ],
            "foundations": [
                "Kiến trúc phần mềm cung cấp bức tranh tổ chức tổng thể ở mức cao, là cầu nối giữa yêu cầu (đặc biệt là yêu cầu phi chức năng: hiệu năng, mở rộng, bảo trì, bảo mật) và thiết kế chi tiết. Để mọi bên liên quan hiểu đúng, slide `l07` trình bày **Mô hình 4+1 góc nhìn**: 4 góc nhìn chính (*Logic*, *Thực hiện/Implementation*, *Triển khai/Deployment*, *Tiến trình/Process*) liên kết xoay quanh góc nhìn trung tâm (*+1: Use Case*).",
                "Trên góc nhìn Logic, các lớp được tổ chức thành các **Gói (Package)** và định hình theo một **mẫu kiến trúc (architectural pattern)**. Trên góc nhìn Thực hiện và Triển khai, phần mềm được đóng gói thành các **Thành phần (Component)** vật lý và bố trí lên các **Nút (Node)** phần cứng/môi trường thực thi.",
            ],
            "definitions": [
                {
                    "term": "Gói (Package)",
                    "definition": "Kỹ thuật gom nhóm các phần tử mô hình (lớp, ca sử dụng, gói con...) thành đơn vị quản lý. Phụ thuộc gói vẽ bằng mũi tên đứt nét `- - ->` (A phụ thuộc B nếu có lớp trong A dùng lớp trong B).",
                    "symbol": "Hình thư mục (tabbed folder)",
                },
                {
                    "term": "Thành phần (Component)",
                    "definition": "Bộ phận **vật lý và thay thế được** của hệ thống, tuân thủ và cung cấp hiện thực hóa cho một tập giao diện. Gồm 3 loại: *triển khai* (DLL/exe), *sản phẩm làm việc* (mã nguồn/dữ liệu), và *thực hiện* (vd: `.JAR` sinh ra).",
                    "symbol": "<<component>>",
                },
                {
                    "term": "Nút (Node — Deployment Diagram)",
                    "definition": "Tài nguyên tính toán vật lý hoặc môi trường chạy, vẽ bằng **hình hộp 3D**. Gồm 2 loại: `<<device>>` (phần cứng: `<<processor>>`, `<<kiosk>>`, `<<printer>>`...) và `<<execution env>>` (môi trường phần mềm: `<<EJB Container>>`, `<<J2EEServer>>`).",
                },
                {
                    "term": "Inside-Out vs Outside-In (Góc nhìn tiến trình)",
                    "definition": "**Inside-Out:** gom các lớp tương tác thường xuyên vào cùng luồng điều khiển, tách lớp ít tương tác. **Outside-In:** gán 1 luồng độc lập cho mỗi yêu cầu/sự kiện ngoài rồi gom giảm dần theo tài nguyên.",
                },
            ],
            "keyPoints": [
                "**Nguyên tắc vàng với Package Diagram** (`l07` tr. 14–15): **Cố kết mạnh** (*high cohesion*) bên trong cùng 1 gói, **tương liên yếu** (*low coupling*) giữa các gói, và **tránh phụ thuộc vòng quanh** (`A → B → C → A`)!",
                "**5 khuôn dập chuẩn UML cho Component** (`l07` tr. 31): `<<executable>>`, `<<library>>`, `<<table>>`, `<<file>>`, `<<document>>`.",
                "**Biểu đồ triển khai** có **2 mức diễn tả**: mức *lớp* (kiểu nút chung) và mức *cá thể* (tên nút gạch chân cụ thể). Các khuôn dập kết nối phổ biến: `HTTP`, `JDBC`, `ODBC`, `RMI`, `RPC`, `Synchronous`, `Asynchronous`, `Web services`.",
                "Góc nhìn **Tiến trình (Process View)** mô hình hóa đa luồng/đồng thời bằng **Active classes** (lớp chủ động có 2 vạch dọc hai bên khung) và đối tượng tiến trình `<<process>>`.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Đọc phụ thuộc vòng giữa các gói",
                    "context": "Gói `Order` phụ thuộc `Payment`, `Payment` phụ thuộc `Customer`, và `Customer` lại phụ thuộc ngược vào `Order`.",
                    "analysis": "Xuất hiện chu trình `Order → Payment → Customer → Order` (phụ thuộc vòng), khiến không thể biên dịch/kiểm thử/triển khai độc lập từng gói. Cách gỡ: tách phần dùng chung sang gói thứ tư hoặc đảo ngược phụ thuộc qua `<<interface>>` (DIP).",
                    "takeaway": "Đồ thị phụ thuộc gói tốt phải là **đồ thị có hướng không chu trình (DAG)**!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Mô hình 4+1 góc nhìn kiến trúc (slide l07)",
                    "headers": ["Góc nhìn", "Biểu đồ UML tiêu biểu", "Mối quan tâm chính", "Đối tượng đọc chính"],
                    "rows": [
                        ["**+1: Use Case** (Kịch bản)", "Use Case Diagram", "Gắn kết & kiểm chứng 4 góc nhìn còn lại", "Mọi bên liên quan, khách hàng"],
                        ["**Logic** (Thiết kế)", "Class, Package, Interaction, State", "Chức năng hệ thống, cấu trúc gói/lớp", "Kiến trúc sư, nhà phân tích/thiết kế"],
                        ["**Thực hiện** (Implementation)", "Component Diagram", "Quản lý mã nguồn, thư viện, tệp thực thi", "Lập trình viên, quản lý cấu hình"],
                        ["**Triển khai** (Deployment)", "Deployment Diagram", "Ánh xạ phần mềm lên phần cứng, mạng", "Kỹ sư hệ thống, vận hành/DevOps"],
                        ["**Tiến trình** (Process)", "Active Class, Activity, Sequence", "Đồng thời, luồng, hiệu năng, chịu lỗi", "Kỹ sư tích hợp, hiệu năng"],
                    ],
                },
                {
                    "title": "So sánh 4 mẫu kiến trúc trong slide l07",
                    "headers": ["Mẫu kiến trúc", "Cơ chế tổ chức", "Ưu điểm", "Lưu ý / Đánh đổi"],
                    "rows": [
                        ["**Layered** (Phân tầng)", "Chia thành $n$ tầng xếp chồng; tầng trên gọi dịch vụ tầng dưới", "Rõ ràng, dễ bảo trì, thay thế từng tầng", "Có thể giảm hiệu năng nếu đi qua quá nhiều tầng"],
                        ["**MVC** (Model–View–Controller)", "Tách dữ liệu (`Model`), hiển thị (`View`), điều phối (`Controller`)", "Nhiều View cùng 1 Model, dễ test UI/logic", "Phức tạp hơn với ứng dụng cực nhỏ"],
                        ["**Microservices**", "Chia nhỏ thành các dịch vụ độc lập, giao tiếp qua mạng/API", "Triển khai & mở rộng độc lập từng dịch vụ", "Phức tạp vận hành phân tán, trễ mạng, nhất quán dữ liệu"],
                        ["**Event-bus**", "Các thành phần phát/nhận sự kiện qua kênh bus trung tâm", "Giảm ghép nối trực tiếp, dễ mở rộng listener", "Khó lần vết luồng, rủi ro nút cổ chai tại bus"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m09-p12-01",
                    "Góc nhìn logic với Biểu đồ gói Package Diagram (slide l07 trang 12)",
                    "Tổ chức các lớp thành gói trong góc nhìn logic (slide l07, tr. 12).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m09-p17-01",
                    "Mẫu kiến trúc phân tầng Layered (slide l07 trang 17)",
                    "Sơ đồ mẫu kiến trúc phân tầng Layered (slide l07, tr. 17).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m09-p20-01",
                    "Mẫu kiến trúc MVC (slide l07 trang 20)",
                    "Sơ đồ mẫu kiến trúc Model–View–Controller (slide l07, tr. 20).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m09-p35-01",
                    "Ví dụ Biểu đồ thành phần Component Diagram (slide l07 trang 35)",
                    "Biểu đồ thành phần triển khai: tệp thực thi và thư viện (slide l07, tr. 35).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m09-p43-01",
                    "Ví dụ Biểu đồ triển khai Deployment Diagram (slide l07 trang 43)",
                    "Bố trí thành phần phần mềm lên các nút phần cứng/môi trường thực thi (slide l07, tr. 43).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Nhầm **Component Diagram** (góc nhìn Thực hiện — phần mềm đóng gói) với **Deployment Diagram** (góc nhìn Triển khai — nút phần cứng 3D & mạng).",
                "Nhầm `<<application>>` hoặc `<<database>>` là 1 trong 5 khuôn dập *chuẩn* UML của Component (chúng là khuôn dập **không chuẩn** mở rộng trong slide tr. 31!).",
            ],
            "mcqTraps": [
                "5 khuôn dập **chuẩn** UML cho Component: `<<executable>>`, `<<library>>`, `<<table>>`, `<<file>>`, `<<document>>`.",
                "Nút `<<EJB Container>>`, `<<J2EEServer>>`, Web Server phần mềm là **`<<execution env>>`**, KHÔNG phải `<<device>>`!",
                "Phụ thuộc gói là **KHÔNG có tính bắc cầu mặc định** trong một số trường hợp import ẩn, nhưng **phụ thuộc vòng** luôn là mùi thiết kế xấu cần tránh.",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-012", "it3120-q-ck242k3-013"],
            "sourceRefs": [
                ref("it3120-mat-009", 9, "SLIDE", "Mô hình 4+1"),
                ref("it3120-mat-009", 14, "SLIDE", "Cố kết và phụ thuộc gói"),
                ref("it3120-mat-009", 17, "SLIDE", "Layered, MVC, Microservices, Event-bus"),
                ref("it3120-mat-009", 29, "SLIDE", "3 loại thành phần"),
                ref("it3120-mat-009", 31, "SLIDE", "5 khuôn dập chuẩn Component"),
                ref("it3120-mat-009", 42, "SLIDE", "Deployment Diagram & 2 loại nút"),
                ref("it3120-mat-009", 45, "SLIDE", "Khuôn dập kết nối"),
                ref("it3120-mat-009", 50, "SLIDE", "Inside-Out vs Outside-In"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-07", "topicId": "it3120-tp-arch-views-patterns"},
            "estimatedMinutes": 35,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 12 (CH8 - System Design, SOLID & Patterns) ----------------
        {
            "id": "it3120-les-12-system-design-solid-patterns",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-08",
            "topicId": "it3120-tp-design-principles",
            "order": 12,
            "title": "Thiết kế hệ thống: Nguyên lý SOLID, Hệ thống con & Mẫu thiết kế",
            "summary": "Ánh xạ lớp phân tích sang yếu tố thiết kế, 5 nguyên lý SOLID + DRY/KISS/YAGNI, đóng gói hệ thống con (<<subsystem>> và lớp Proxy), cùng khái niệm Mẫu thiết kế (23 mẫu GoF, parameterized collaboration, Command, RMI/JDBC).",
            "examPriority": "CORE",
            "objectives": [
                "Hiểu cách ánh xạ 1 lớp phân tích thành 1 lớp thiết kế, nhiều lớp thiết kế hoặc 1 hệ thống con (`<<subsystem>>`).",
                "Giải thích và nhận diện vi phạm **5 nguyên lý SOLID** (SRP, OCP, LSP, ISP, DIP) cùng **DRY, KISS, YAGNI**.",
                "Phân biệt **Hệ thống con (`<<subsystem>>`)** với gói thường (`Package`) và vai trò của **giao diện + lớp ủy thác (Proxy)**.",
                "Nêu được 3 nhóm của **23 mẫu thiết kế GoF** (Creational, Structural, Behavioral) và ví dụ Command Pattern / RDBMS:JDBC trong slide.",
            ],
            "foundations": [
                "Trong pha Thiết kế hệ thống (`l08`), các lớp phân tích trừu tượng được biến đổi thành các yếu tố thiết kế sát công nghệ cài đặt: một lớp phân tích có thể ánh xạ **1–1**, tách thành **nhiều lớp**, hoặc gộp thành một **Hệ thống con (`<<subsystem>>`)** nếu hành vi phức tạp.",
                "Để bản thiết kế dễ mở rộng, ít phụ thuộc chéo và dễ bảo trì, slide nhấn mạnh bộ nguyên lý **SOLID** (Robert C. Martin) kết hợp **DRY**, **KISS**, **YAGNI**, cùng việc tái sử dụng các **Mẫu thiết kế (Design Patterns)** kinh điển (Gang of Four, 1994) và mẫu đặc thù công nghệ (RMI, JDBC).",
            ],
            "definitions": [
                {
                    "term": "DRY · KISS · YAGNI",
                    "definition": "**DRY** (*Don't Repeat Yourself*): tránh lặp lại trong thiết kế. **KISS** (*Keep It Simple, Stupid*): giữ thiết kế đơn giản. **YAGNI** (*You Aren't Gonna Need It*): chỉ thiết kế những gì thực sự cần, tránh dư thừa.",
                },
                {
                    "term": "Hệ thống con (<<subsystem>>)",
                    "definition": "Một **gói \"đóng\"** — kết hợp đặc tính của gói (chứa phần tử) và lớp (có hành vi), che giấu hoàn toàn chi tiết bên trong và **chỉ bộc lộ chức năng thông qua giao diện (`<<interface>>`)**.",
                    "symbol": "<<subsystem>>",
                },
                {
                    "term": "Lớp ủy thác (Proxy Class)",
                    "definition": "Lớp đại diện bên trong/tại biên của hệ thống con nhận lời gọi qua giao diện và chuyển tiếp xử lý tới các lớp nội bộ (vd: giao tiếp với hệ thống ngoài qua `ICourseCatalogSystem`).",
                },
                {
                    "term": "Mẫu thiết kế (Design Pattern)",
                    "definition": "Giải pháp thiết kế được khái quát hóa, tái sử dụng cho các bài toán lặp lại. Trong UML có thể xem là một **khuôn mẫu cộng tác có tham số** (*parameterized collaboration*) gồm yếu tố bất biến + yếu tố tham số (`<<role>>`).",
                },
            ],
            "keyPoints": [
                "**Ví dụ kinh điển vi phạm LSP trong slide (`l08` tr. 18):** `HìnhVuông` kế thừa `HìnhChữNhật`, ghi đè `setWidth()` / `setHeight()` làm thay đổi *cả hai* kích thước → phá vỡ giả định độc lập chiều dài/rộng của lớp cha!",
                "Trong **SRP**, khi 1 lớp `<<control>>` ở pha phân tích ôm quá nhiều trách nhiệm từ các lớp biên, ta tách thành nhiều lớp nhỏ mỗi lớp chỉ lo 1 lý do thay đổi.",
                "**DIP** dùng `<<interface>>` để cả module tầng cao lẫn module tầng thấp đều phụ thuộc vào **sự trừu tượng**, không để tầng cao phụ thuộc trực tiếp vào lớp chi tiết tầng dưới.",
                "**Gang of Four (Erich Gamma et al., 1994):** gồm **23 mẫu** chia thành **3 nhóm**: *Creational* (Khởi tạo), *Structural* (Cấu trúc), và *Behavioral* (Hành vi — vd **Command Pattern** trong slide tr. 36–39).",
                "Mẫu thiết kế đặc thù công nghệ trong slide `l08` tr. 40–45: **RMI** (triệu gọi từ xa) và **RDBMS:JDBC** (`DriverManager` → `Connection` → `Statement` → `ResultSet` cho các thao tác CRUD).",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Áp dụng OCP và DIP cho tính năng xuất báo cáo",
                    "context": "Slide `l08` tr. 17: Thay vì viết cứng phương thức `inRaMànHình()` trong lớp nghiệp vụ (mỗi lần thêm xuất PDF/CSV lại phải sửa lớp đó).",
                    "analysis": "Truyền vào một giao diện kênh xuất (`OutputChannel`) như tham số: lớp nghiệp vụ gọi `channel.write(data)`. Khi cần thêm PDF/CSV, chỉ tạo lớp mới `implements OutputChannel` mà không sửa mã cũ (**OCP** + **DIP**).",
                    "takeaway": "Mở cho mở rộng (thêm lớp mới), đóng cho sửa đổi (không đụng code đã chạy ổn định)!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Tóm tắt 5 nguyên lý SOLID (slide l08 tr. 14–20)",
                    "headers": ["Chữ cái", "Tên đầy đủ", "Ý nghĩa cốt lõi", "Ví dụ / Dấu hiệu vi phạm"],
                    "rows": [
                        ["**S**", "Single Responsibility (SRP)", "Mỗi lớp chỉ đảm nhiệm **1 trách nhiệm** / 1 lý do thay đổi", "1 lớp Control vừa xác thực, vừa tính thuế, vừa gửi email"],
                        ["**O**", "Open / Closed (OCP)", "**Mở** để mở rộng, **đóng** để sửa đổi", "Phải sửa chuỗi `if/else` trong lớp cũ mỗi khi thêm định dạng xuất"],
                        ["**L**", "Liskov Substitution (LSP)", "Đối tượng lớp con **thay thế được** lớp cha mà không làm sai chương trình", "`HìnhVuông` kế thừa `HìnhChữNhật` đổi cả dài lẫn rộng"],
                        ["**I**", "Interface Segregation (ISP)", "Tách giao diện lớn thành nhiều **giao diện nhỏ** chuyên biệt", "1 interface 20 hàm ép lớp con cài nhiều hàm rỗng"],
                        ["**D**", "Dependency Inversion (DIP)", "Tầng trên & dưới đều phụ thuộc vào **giao diện trừu tượng**", "Lớp nghiệp vụ `new MySQLDatabase()` trực tiếp"],
                    ],
                },
                {
                    "title": "So sánh Package (Gói thường) vs Subsystem (Hệ thống con)",
                    "headers": ["Tiêu chí", "Package (Gói)", "Subsystem (`<<subsystem>>`)"],
                    "rows": [
                        ["Mức đóng gói", "Gói \"mở\" (tổ chức không gian tên)", "Gói **\"đóng\"** (che giấu hoàn toàn bên trong)"],
                        ["Có hành vi riêng?", "Không", "**Có** (hiện thực hóa qua `<<interface>>`)"],
                        ["Cách bên ngoài gọi vào", "Truy cập trực tiếp lớp `public` bên trong", "**Bắt buộc** gọi qua giao diện công khai (realization)"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m10-p08-01",
                    "Ví dụ ánh xạ lớp phân tích sang lớp thiết kế (slide l08 trang 8)",
                    "Chuyển đổi từ lớp phân tích sang các yếu tố thiết kế (slide l08, tr. 8).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m10-p13-01",
                    "Ví dụ gom nhóm yếu tố thiết kế vào gói/hệ thống con (slide l08 trang 13)",
                    "Gom nhóm các yếu tố thiết kế liên quan mật thiết (slide l08, tr. 13).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Nhầm **ISP** (tách *giao diện* lớn thành nhiều giao diện nhỏ) với **SRP** (tách *lớp* có nhiều trách nhiệm).",
                "Nhầm **OCP** (dùng mở rộng/đa hình để không sửa code cũ) với **LSP** (lớp con không phá vỡ hợp đồng hành vi của lớp cha).",
                "Cho phép lớp ngoài gọi thẳng vào lớp nội bộ bên trong một `<<subsystem>>` bỏ qua giao diện.",
            ],
            "mcqTraps": [
                "Câu hỏi kinh điển: `HìnhVuông` kế thừa `HìnhChữNhật` vi phạm nguyên lý nào? → **Liskov Substitution Principle (LSP)**!",
                "GoF 1994 có **23** mẫu chia thành **3** nhóm (`Creational`, `Structural`, `Behavioral`).",
                "`<<subsystem>>` = **Gói + Lớp** (vừa chứa phần tử mô hình vừa cung cấp hành vi qua giao diện).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k4-018", "it3120-q-ck251-001"],
            "sourceRefs": [
                ref("it3120-mat-010", 14, "SLIDE", "SOLID, DRY, KISS, YAGNI"),
                ref("it3120-mat-010", 18, "SLIDE", "Liskov Substitution"),
                ref("it3120-mat-010", 20, "SLIDE", "Dependency Inversion"),
                ref("it3120-mat-010", 21, "SLIDE", "Hệ thống con <<subsystem>>"),
                ref("it3120-mat-010", 25, "SLIDE", "Lớp ủy thác Proxy"),
                ref("it3120-mat-010", 34, "SLIDE", "GoF 23 mẫu thiết kế"),
                ref("it3120-mat-010", 35, "SLIDE", "Parameterized collaboration"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-08", "topicId": "it3120-tp-design-principles"},
            "estimatedMinutes": 30,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 13 (CH9 - UI Design) ----------------
        {
            "id": "it3120-les-13-ui-interface-design",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-09",
            "topicId": "it3120-tp-ui-design",
            "order": 13,
            "title": "Thiết kế giao diện người dùng (UI): Nguyên mẫu & 8 nguyên tắc vàng",
            "summary": "4 cấp độ nguyên mẫu UI (Sketch → Wireframe → Mockup → Prototype), 8 nguyên tắc vàng thiết kế UI của Shneiderman, quy trình lặp 3 hoạt động, 6 vấn đề lưu ý, kỹ thuật đánh giá và các nhóm mẫu thiết kế UI.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Sắp xếp và phân biệt rõ 4 mức độ chi tiết của nguyên mẫu UI: **Sketch, Wireframe, Mockup, Prototype** (kèm rủi ro của Prototype).",
                "Thuộc và áp dụng **8 nguyên tắc vàng của Shneiderman** vào tình huống đánh giá lỗi giao diện thực tế.",
                "Nắm 3 hoạt động trong quy trình lặp thiết kế UI: Phân tích giao diện, Làm nguyên mẫu, Đánh giá giao diện.",
                "Liệt kê được các kỹ thuật đánh giá chọn lọc và các nhóm mẫu thiết kế UI phổ biến.",
            ],
            "foundations": [
                "Giao diện người dùng (UI) là **toàn bộ những gì người dùng tương tác với hệ thống** (màn hình, bàn phím, chuột, cảm ứng, âm thanh, thông báo...). Trong `l09`, thiết kế UI không phải công việc vẽ 1 lần là xong mà là **quy trình lặp 3 hoạt động**: (1) *Phân tích giao diện* (người dùng, tác vụ, nội dung hiển thị), (2) *Làm nguyên mẫu* (từ phác thảo thô tới tương tác), và (3) *Đánh giá giao diện*.",
                "Chất lượng UI ảnh hưởng trực tiếp tới năng suất, tỷ lệ nhập lỗi và khả năng chấp nhận hệ thống của người dùng cuối (liên kết chặt với khả thi tổ chức).",
            ],
            "definitions": [
                {
                    "term": "Sketch (Phác họa)",
                    "definition": "Vẽ nhanh bằng tay trên giấy/bảng trong giai đoạn brainstorming để nắm bắt ý tưởng bố cục sơ khai, chi phí gần như bằng 0.",
                },
                {
                    "term": "Wireframe (Khung xương)",
                    "definition": "Bản vẽ bố cục đen–trắng thể hiện cấu trúc thông tin và luồng thao tác (công cụ: Balsamiq, Figma; thường do BA hoặc UX designer thực hiện).",
                },
                {
                    "term": "Mockup",
                    "definition": "Bản chi tiết hóa **tĩnh** của wireframe có màu sắc, vị trí, kích thước, font chữ, quy tắc nhập liệu — hướng tới vẻ ngoài \"chân thật\" (do UI designer thực hiện).",
                },
                {
                    "term": "Prototype (Bản mẫu tương tác)",
                    "definition": "Bổ sung **khả năng tương tác** (click, chuyển màn hình mô phỏng ở mức \"nông/bề mặt\"; công cụ: AxureRP, Adobe XD). Tốn công sức nhất và cần tránh để khách hàng **ngộ nhận** là hệ thống đã hoàn thiện!",
                },
            ],
            "keyPoints": [
                "**8 nguyên tắc vàng của Shneiderman** (`l09` tr. 9):\n  1. Đề cao sự **nhất quán** (*consistency* — tên menu, icon, chuỗi thao tác).\n  2. Cho phép người dùng thường xuyên dùng **phím tắt** (*shortcut*).\n  3. Đưa ra **phản hồi giàu thông tin** (*informative feedback*).\n  4. Thiết kế luồng hội thoại có **tính đóng** (*closure* — có đầu, giữa, kết thúc rõ).\n  5. Cơ chế **phòng ngừa & xử lý lỗi đơn giản**.\n  6. Cho phép dễ dàng **quay ngược hành động** (*Undo*).\n  7. Tạo cảm giác **người dùng kiểm soát** hệ thống (*internal locus of control*).\n  8. **Giảm tải cho bộ nhớ ngắn hạn** (nhất quán thông tin, không bắt nhớ mã giữa nhiều màn hình).",
                "**6 vấn đề cần lưu ý khi làm nguyên mẫu** (`l09` tr. 19): Thời gian trả lời, Trợ giúp/tiện nghi, Xử lý lỗi, Gắn nhãn menu & câu lệnh, Khả năng tiếp cận (*accessibility*), Quốc tế hóa (*i18n*).",
                "**4 kỹ thuật đánh giá UI** (`l09` tr. 22): Bảng câu hỏi điều tra, Quay video sử dụng để phân tích, Chèn mã đo lường (telemetry/analytics) thao tác & lỗi, Phần mềm thu thập phản hồi trực tuyến. Vì đánh giá tốn kém → cần **chọn lọc các giao diện đại diện**.",
                "**Các nhóm mẫu thiết kế UI** (`l09` tr. 24): Whole UI, Bố cục trang, Biểu mẫu & đầu vào, Bảng, Xử lý dữ liệu trực tiếp, Điều hướng, Tìm kiếm...",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Bắt lỗi UI theo 8 nguyên tắc vàng của Shneiderman",
                    "context": "Form xóa dữ liệu bấm vào là xóa luôn không hỏi, không có nút Hoàn tác, không hiện thông báo \"Đã xóa\", và nút Xóa ở trang A màu đỏ nằm bên phải còn trang B màu xanh nằm bên trái.",
                    "analysis": "Vi phạm đồng thời: **#1 Nhất quán** (màu & vị trí nút), **#3 Phản hồi giàu thông tin** (không thông báo), **#5 Phòng/xử lý lỗi đơn giản** (không xác nhận hành động nguy hiểm), **#6 Dễ dàng hoàn tác** (thiếu Undo).",
                    "takeaway": "Học thuộc 8 nguyên tắc bằng từ khóa: *Nhất quán – Shortcut – Phản hồi – Đóng – Xử lý lỗi – Undo – Kiểm soát – Giảm nhớ*.",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "So sánh 4 mức độ chi tiết của nguyên mẫu UI (slide l09 tr. 6–8)",
                    "headers": ["Cấp độ", "Độ chi tiết thị giác", "Tương tác?", "Vai trò / Công cụ", "Chi phí"],
                    "rows": [
                        ["**Sketch**", "Rất thấp (nét vẽ thô)", "Không", "Nhóm brainstorming · Giấy, bảng", "Rất thấp"],
                        ["**Wireframe**", "Thấp–trung (khung xương, luồng)", "Không", "BA / UX · Balsamiq, Figma", "Thấp"],
                        ["**Mockup**", "**Cao** (màu, font, kích thước thật)", "Không (tĩnh)", "UI designer · Figma, Sketch", "Trung bình"],
                        ["**Prototype**", "Cao (bề mặt/nông)", "**Có** (click mô phỏng)", "UI designer · AxureRP, Adobe XD", "**Cao nhất**"],
                    ],
                }
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m11-p06-01",
                    "Minh họa phác họa UI Sketch (slide l09 trang 6)",
                    "Ví dụ Sketch — phác họa nhanh giao diện (slide l09, tr. 6).",
                    "ORIGINAL_CROP",
                ),
                fig(
                    "it3120-fig-m11-p07-01",
                    "Minh họa khung xương UI Wireframe (slide l09 trang 7)",
                    "Ví dụ Wireframe — khung xương bố cục và cấu trúc thông tin (slide l09, tr. 7).",
                    "ORIGINAL_CROP",
                ),
                fig(
                    "it3120-fig-m11-p10-01",
                    "Quy trình lặp thiết kế giao diện người dùng (slide l09 trang 10)",
                    "Quy trình lặp thiết kế giao diện người dùng (slide l09, tr. 10).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Đánh đồng **Mockup** (bản tĩnh có màu sắc/font đầy đủ) với **Prototype** (có tương tác bấm thử).",
                "Quên cảnh báo khách hàng rằng Prototype chỉ cài đặt ở mức *\"nông/bề mặt\"*, dẫn tới kỳ vọng sai về tiến độ.",
            ],
            "mcqTraps": [
                "Thứ tự độ chi tiết tăng dần: **`Sketch → Wireframe → Mockup → Prototype`**.",
                "Đề thi hay đưa 1 tình huống (vd: *hiển thị thanh tiến trình/thông báo xác nhận sau khi gửi form* → **Phản hồi giàu thông tin** hoặc **Tính đóng của hội thoại**; *cho phép `Ctrl+S`* → **Shortcut**; *hiển thị lại mã đơn ở bước thanh toán* → **Giảm tải bộ nhớ ngắn hạn**).",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-016", "it3120-q-ck242k3-017"],
            "sourceRefs": [
                ref("it3120-mat-011", 6, "SLIDE", "Sketch"),
                ref("it3120-mat-011", 7, "SLIDE", "Wireframe"),
                ref("it3120-mat-011", 8, "SLIDE", "Mockup & Prototype"),
                ref("it3120-mat-011", 9, "SLIDE", "8 nguyên tắc vàng"),
                ref("it3120-mat-011", 12, "SLIDE", "Quy trình lặp UI"),
                ref("it3120-mat-011", 19, "SLIDE", "Lưu ý làm nguyên mẫu"),
                ref("it3120-mat-011", 22, "SLIDE", "Kỹ thuật đánh giá UI"),
                ref("it3120-mat-011", 24, "SLIDE", "Nhóm mẫu thiết kế UI"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-09", "topicId": "it3120-tp-ui-design"},
            "estimatedMinutes": 20,
            "contentVersion": "1.0.0",
        },
        # ---------------- LESSON 14 (CH10 - Detailed Class & DB Mapping) ----------------
        {
            "id": "it3120-les-14-detailed-class-db-mapping",
            "subjectId": "it3120",
            "chapterId": "it3120-ch-10",
            "topicId": "it3120-tp-or-mapping",
            "order": 14,
            "title": "Thiết kế chi tiết lớp, 3 tầng & Ánh xạ lớp HĐT sang CSDL (O-R Mapping)",
            "summary": "Vòng lặp thiết kế chi tiết (lớp, liên kết, thuộc tính, thao tác), thiết kế 3 tầng (Presentation, Application — 3 loại luật James Martin, Business), chọn lưu trữ (File/RDBMS/OODBMS/NoSQL) và toàn bộ quy tắc ánh xạ O-R Mapping (1-1, 1-n, n-n, Aggregation/Composition, đệ quy, 3 chiến lược kế thừa).",
            "examPriority": "CORE",
            "objectives": [
                "Chuyển đổi đúng liên kết, lớp liên kết và tính chất thuộc tính (`{changeable}`, `{frozen}`, `{readOnly}`) sang mã OOP (Java).",
                "Phân biệt 3 loại luật nghiệp vụ theo **James Martin** (toàn vẹn, dẫn xuất, hành vi) và vai trò 3 tầng thiết kế.",
                "So sánh 4 giải pháp lưu trữ: Hệ thống tệp, **RDBMS**, **OODBMS**, **NoSQL** (4 nhóm: Key-value, Column, Document, Graph).",
                "Áp dụng thành thạo quy tắc **O-R Mapping** cho liên kết `1-1`, `1-0..1`, `1-n`, `n-n`, Aggregation/Composition, đệ quy và **3 chiến lược ánh xạ kế thừa**.",
            ],
            "foundations": [
                "Dữ liệu trong RAM sẽ mất khi tắt máy, nên các **lớp trường cửu (persistent classes)** phải được lưu trên bộ nhớ ngoài (`l10` tr. 37). Trong thực tế, hệ thống được mô hình hóa hướng đối tượng nhưng thường lưu trữ trên **CSDL quan hệ (RDBMS)** — vốn *không* hỗ trợ trực tiếp con trỏ liên kết, thuộc tính đa trị hay kế thừa (hiện tượng *impedance mismatch*). Do đó ta cần bộ quy tắc **O-R Mapping** chuẩn.",
                "Trước bước CSDL, **vòng lặp thiết kế chi tiết** tinh chỉnh biểu đồ lớp cho từng tầng (*Trình bày*, *Ứng dụng*, *Nghiệp vụ*): thêm lớp cấu trúc dữ liệu, lớp mô tả (*meta-class*), lớp dẫn xuất (lưu cache tính toán tránh tính lại), lớp cha gom chung; biến liên kết thành thuộc tính tham chiếu/tập hợp (`ArrayList`/`Set`); gán kiểu & getter/setter cho thuộc tính; hoàn thiện thuật toán thao tác.",
            ],
            "definitions": [
                {
                    "term": "{changeable} · {frozen} · {readOnly}",
                    "definition": "Tính chất UML của thuộc tính (`l10` tr. 17): **`{changeable}`** → có cả `get` và `set`; **`{frozen}`** → gán 1 lần duy nhất trong **constructor**; **`{readOnly}`** → chỉ có `get`, **không có `set`**.",
                },
                {
                    "term": "3 loại luật nghiệp vụ (James Martin)",
                    "definition": "(1) **Luật toàn vẹn** (*integrity*): điều luôn phải đúng (vd: giá trị nguyên 1..5); (2) **Luật dẫn xuất** (*derivation*): công thức tính (vd: `thànhTiền = đơnGiá × sốLượng`); (3) **Luật hành vi** (*behavior*): điều kiện động (vd: mở cửa lò vi sóng → bật đèn).",
                },
                {
                    "term": "Lớp mô tả (Meta-class) & Lớp dẫn xuất",
                    "definition": "**Meta-class:** đối tượng của nó là mô tả đặc điểm dùng chung cho nhiều đối tượng khác (vd: `ĐầuSách` mô tả các `BảnSaoSách`). **Lớp dẫn xuất:** lưu kết quả đã tính sẵn để tối ưu hiệu năng.",
                },
                {
                    "term": "4 nhóm CSDL NoSQL",
                    "definition": "**Key-value**, **Column**, **Document**, **Graph** — phù hợp dữ liệu phi quan hệ, đa khuôn dạng, kích thước rất lớn (terabytes), tốc độ ghi/cập nhật rất cao.",
                },
            ],
            "keyPoints": [
                "**Cài đặt liên kết có thuộc tính (không có thao tác) sang lớp OOP** (`l10` tr. 15):\n  - `1–1`: đặt thuộc tính vào 1 trong 2 lớp.\n  - `1–n` (nhiều–một): đặt thuộc tính vào lớp ở **đầu nhiều**.\n  - `n–n`: lập thêm **1 lớp mới** chứa thuộc tính liên kết.\n  - Nếu liên kết 2 ngôi có *cả thuộc tính & thao tác*, hoặc liên kết *n-ngôi (n ≥ 3)*: **bắt buộc** lập 1 lớp liên kết riêng!",
                "**Liên kết 1 chiều** (`A ──> B`) chỉ thêm thuộc tính tham chiếu ở phía gốc (`A`); liên kết đầu nhiều (`*`) có thứ tự `{ordered}` ánh xạ sang `ArrayList` trong Java (`l10` tr. 55–56).",
                "**Tại sao KHÔNG ánh xạ 1 lớp = 1 bảng một cách máy móc?** (`l10` tr. 43–45): (1) Quá nhiều bảng → quá nhiều phép `JOIN` làm chậm truy vấn; (2) Thiếu bảng cho liên kết `n–n`; (3) Mất khả năng thừa kế.",
                "**Tầng nghiệp vụ (Domain/Entity)** là tầng **ổn định nhất** và có khả năng tái sử dụng cao nhất trong kiến trúc 3 tầng.",
                "**Catalô OID** ở tầng ứng dụng (Identity Map / cache) giúp tối ưu tải nạp đối tượng thực thể trong hệ phân tán.",
            ],
            "formulas": [],
            "examples": [
                {
                    "title": "Chọn chiến lược ánh xạ kế thừa cho phả hệ KháchHàng",
                    "context": "`KháchHàng (mãKH, họTên, sđt)` có 2 lớp con: `KháchCáNhân (cccd, ngàySinh)` và `KháchTổChức (mãSốThuế, ngườiĐạiDiện)`.",
                    "analysis": "- Nếu mỗi lớp con chỉ có 1–2 thuộc tính phụ và muốn đọc nhanh không `JOIN` → **1 bảng duy nhất (Single Table)** `KhachHang` (thêm cột phân loại `loaiKH`, chấp nhận vài giá trị `NULL`).\n- Nếu có nhiều thuộc tính riêng và hay thêm loại khách mới → **Mỗi lớp 1 bảng (Class Table)** (`KhachHang`, `KhachCaNhan`, `KhachToChuc` dùng chung khóa `maKH`/OID).\n- Nếu lớp cha ít thuộc tính và truy vấn riêng từng loại → **Mỗi lớp con 1 bảng (Concrete Table)** (`KhachCaNhan`, `KhachToChuc` lặp lại `họTên, sđt`).",
                    "takeaway": "Không có chiến lược nào \"tốt nhất mọi lúc\" — luôn xét số thuộc tính riêng, tần suất `JOIN` và khả năng thêm lớp con!",
                }
            ],
            "workedCalculations": [],
            "comparisonTables": [
                {
                    "title": "Quy tắc ánh xạ liên kết HĐT → CSDL quan hệ (slide l10 tr. 46–48)",
                    "headers": ["Loại liên kết", "Cách ánh xạ sang bảng RDBMS", "Lưu ý quan trọng"],
                    "rows": [
                        ["**`1` – `1` (bắt buộc 2 đầu)**", "**Tốt nhất gộp thành 1 bảng**", "Giảm phép JOIN thừa"],
                        ["**`1` – `0..1` (ánh xạ vào)**", "Lập **2 bảng**, đặt khóa ngoại (FK)", "Tránh nhiều giá trị `NULL`"],
                        ["**`1` – `n` (một–nhiều)**", "2 bảng; **PK của đầu Một → FK trong bảng đầu Nhiều**", "Bẫy hay nhầm ngược đầu!"],
                        ["**`n` – `n` (nhiều–nhiều)**", "2 bảng + **1 bảng giao (bảng kết nối C)**", "C chứa 2 FK (PK riêng hoặc khóa bội từ 2 FK)"],
                        ["**Hợp thành `◆` (Composition)**", "`1–1`: gộp 1 bảng; nếu tách 2 bảng → bật **xóa lan truyền (`ON DELETE CASCADE`)**", "Bảo toàn ràng buộc vòng đời"],
                        ["**Kết nhập `◇` (Aggregation)**", "Nên giữ **2 bảng riêng**", "Bộ phận tồn tại độc lập"],
                        ["**Đệ quy (Self-association)**", "Thêm 1 cột **FK trỏ về chính PK của bảng đó**", "VD: `NhanVien(maNV, maQuanLy)`"],
                    ],
                },
                {
                    "title": "So sánh 3 chiến lược ánh xạ kế thừa (Generalization) sang RDBMS (tr. 49–50)",
                    "headers": ["Chiến lược", "Số bảng", "Ưu điểm", "Nhược điểm", "Khi phù hợp"],
                    "rows": [
                        ["**1 bảng / mỗi lớp** *(Class Table / Joined)*", "1 cha + $k$ con", "Không dư thừa dữ liệu, ít `NULL`, **dễ thêm lớp con**", "Phải **`JOIN`** khi đọc đối tượng đầy đủ (dùng OID chung hoặc SQL View)", "Lớp con nhiều thuộc tính, cây kế thừa hay mở rộng"],
                        ["**Chỉ 1 bảng duy nhất** *(Single Table)*", "**1** (tối thiểu)", "Không cần `JOIN`, truy vấn nhanh", "Nhiều cột thừa / **`NULL`**, khó thêm lớp con mới", "Các lớp con có **rất ít** thuộc tính riêng"],
                        ["**1 bảng / mỗi lớp con** *(Concrete Table)*", "$k$ con (không bảng cha)", "Bớt bảng, **dễ thêm lớp con**, ít `JOIN`", "Lặp thuộc tính cha (hạ chuẩn); **sửa lớp cha phải sửa mọi bảng con**", "Lớp cha có **ít** thuộc tính, ít sửa đổi"],
                    ],
                },
                {
                    "title": "So sánh 4 phương tiện lưu trữ dữ liệu (slide l10 tr. 38–39)",
                    "headers": ["Loại lưu trữ", "Đặc điểm", "Điểm mạnh", "Hạn chế"],
                    "rows": [
                        ["Hệ thống tệp (File)", "Đọc/ghi tuần tự hoặc nhị phân", "Đơn giản nhất", "Kém với truy vấn phức tạp, ít dùng cho HT lớn"],
                        ["**RDBMS** (Quan hệ)", "Bảng, hàng, cột, khóa PK/FK, SQL", "**Phổ biến nhất**, chuẩn hóa, giao dịch mạnh", "Cần O-R Mapping cho kế thừa & liên kết"],
                        ["**OODBMS** (Hướng ĐT)", "Lưu trực tiếp đối tượng", "Hầu như không cần bước ánh xạ bảng", "Thị phần thực tế nhỏ"],
                        ["**NoSQL** (Phi quan hệ)", "Key-value, Column, Document, Graph", "Đa khuôn dạng, dữ liệu cực lớn (TB), ghi cực nhanh", "Không tối ưu cho truy vấn quan hệ phức tạp"],
                    ],
                },
            ],
            "diagrams": [
                fig(
                    "it3120-fig-m12-p05-01",
                    "Quy trình lặp thiết kế chi tiết lớp (slide l10 trang 5)",
                    "Vòng lặp thiết kế chi tiết: lớp → liên kết → thuộc tính → thao tác (slide l10, tr. 5).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m12-p12-01",
                    "Chuyển đổi liên kết UML thành thuộc tính tham chiếu (slide l10 trang 12)",
                    "Minh họa thiết kế liên kết sang thuộc tính trong OOP (slide l10, tr. 12).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m12-p42-01",
                    "Ví dụ ánh xạ lớp Đơn hàng sang bảng quan hệ (slide l10 trang 42)",
                    "Ánh xạ lớp trường cửu Đơn hàng sang bảng RDBMS (slide l10, tr. 42).",
                    "UML_DIAGRAM",
                ),
                fig(
                    "it3120-fig-m12-p44-01",
                    "Xử lý liên kết nhiều-nhiều khi ánh xạ bảng (slide l10 trang 44)",
                    "Lập bảng giao cho liên kết nhiều–nhiều tránh thiếu bảng (slide l10, tr. 44).",
                    "UML_DIAGRAM",
                ),
            ],
            "commonMistakes": [
                "Trong liên kết `1–n`, đặt khóa ngoại (FK) nhầm sang bảng **đầu Một** thay vì bảng **đầu Nhiều**!",
                "Quên tách bảng giao cho liên kết **`n–n`** (cố nhét danh sách ID ngăn cách bởi dấu phẩy vào 1 cột → vi phạm tính nguyên tử/1NF!).",
                "Nhầm **Single Table** (1 bảng cho cả cha và con) với **Concrete Table** (mỗi lớp con 1 bảng, lặp thuộc tính cha).",
            ],
            "mcqTraps": [
                "Liên kết **`1–1`** thuần túy nên **gộp 1 bảng**; chỉ thực sự cần tách **2 bảng** khi là **`1` đến `0..1`** (slide `l10` tr. 46 — từng xuất hiện trực tiếp trong đề thi `IT3120`!).",
                "Composition tách 2 bảng phải cài **xóa lan truyền (cascade delete)**; Aggregation nên giữ **2 bảng riêng**.",
                "Trong 3 luật James Martin: `thànhTiền = đơnGiá × sốLượng` là **luật dẫn xuất**; `điểm ∈ [1..5]` là **luật toàn vẹn**; *mở cửa → bật đèn* là **luật hành vi**.",
                "Thuộc tính **`{readOnly}`** chỉ có `get` (không `set`), còn **`{frozen}`** khởi tạo giá trị cố định qua **constructor**.",
            ],
            "selfCheckQuestionIds": ["it3120-q-ck242k3-015", "it3120-q-ck242k4-014"],
            "sourceRefs": [
                ref("it3120-mat-012", 5, "SLIDE", "Quy trình thiết kế chi tiết"),
                ref("it3120-mat-012", 15, "SLIDE", "Liên kết có thuộc tính"),
                ref("it3120-mat-012", 17, "SLIDE", "{changeable}, {frozen}, {readOnly}"),
                ref("it3120-mat-012", 28, "SLIDE", "3 loại luật James Martin"),
                ref("it3120-mat-012", 38, "SLIDE", "Chọn lưu trữ dữ liệu"),
                ref("it3120-mat-012", 46, "SLIDE", "Ánh xạ 1-1"),
                ref("it3120-mat-012", 47, "SLIDE", "Ánh xạ 1-n và n-n"),
                ref("it3120-mat-012", 48, "SLIDE", "Ánh xạ Aggregation/Composition/Đệ quy"),
                ref("it3120-mat-012", 49, "SLIDE", "Ánh xạ kế thừa (Class Table)"),
                ref("it3120-mat-012", 50, "SLIDE", "Ánh xạ kế thừa (Single & Concrete Table)"),
            ],
            "practiceTopicFilter": {"chapterId": "it3120-ch-10", "topicId": "it3120-tp-or-mapping"},
            "estimatedMinutes": 40,
            "contentVersion": "1.0.0",
        },
    ]


def build_cheatsheets() -> list[dict[str, Any]]:
    return [
        # ---------------- CHEAT SHEET 1: UML 2.x NOTATIONS & ARROWS ----------------
        {
            "id": "it3120-cs-uml-notations",
            "subjectId": "it3120",
            "title": "Cheat Sheet 1 — Bảng tra nhanh Ký pháp & Mũi tên UML 2.0",
            "subtitle": "Tổng hợp cô đọng mọi mũi tên, khuôn dập, bội số, khung kết hợp và quy tắc đọc biểu đồ cho kỳ thi cuối kỳ IT3120",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 3,
            "updatedAt": "2026-12-08",
            "groups": [
                {
                    "id": "it3120-csg-uml-map",
                    "topicId": "it3120-tp-rup-uml-overview",
                    "title": "1. Bản đồ 13 biểu đồ UML 2.0 & Cơ chế mở rộng",
                    "order": 1,
                    "entries": [
                        {
                            "id": "it3120-cse-uml-13",
                            "kind": "COMPARISON",
                            "title": "6 biểu đồ Cấu trúc vs 7 biểu đồ Hành vi",
                            "body": "Ghi nhớ nhanh để không xếp nhầm **Use Case** vào nhóm cấu trúc! *(UML 2.2/2.5 bổ sung thêm Profile Diagram thành 14.)*",
                            "tableData": {
                                "headers": ["Nhóm", "Danh sách biểu đồ (slide l01 tr. 51)"],
                                "rows": [
                                    ["Cấu trúc (6)", "Class, Object, Package, Component, Deployment, Composite Structure"],
                                    ["Hành vi (7)", "Use Case, Activity, State Machine + 4 Interaction (Sequence, Communication, Timing, Interaction Overview)"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-002", 51),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-ext-mech",
                            "kind": "TERM",
                            "title": "Ký hiệu mở rộng UML",
                            "body": "`<<stereotype>>` = **khuôn dập** (tạo loại phần tử mới); `{tag = value}` = **giá trị gán nhãn**; `{condition}` = **ràng buộc**; `[guard]` = **điều kiện cảnh giới**.",
                            "sourceRef": ref("it3120-mat-002", 53),
                            "highYield": True,
                        },
                    ],
                },
                {
                    "id": "it3120-csg-uc-activity",
                    "topicId": "it3120-tp-use-case",
                    "title": "2. Use Case & Activity Diagram",
                    "order": 2,
                    "entries": [
                        {
                            "id": "it3120-cse-uc-arrows",
                            "kind": "COMPARISON",
                            "title": "Chiều mũi tên <<include>>, <<extend>>, Generalization",
                            "body": "Lỗi sai #1 trong đề thi là vẽ ngược chiều `<<extend>>`!",
                            "tableData": {
                                "headers": ["Quan hệ", "Chiều & nét vẽ", "Tính chất"],
                                "rows": [
                                    ["`<<include>>`", "**Base** `- - ->` **Included**", "Bắt buộc; Base chứa Included"],
                                    ["`<<extend>>`", "**Extension** `- - ->` **Base**", "Tùy chọn; Base chứa Extension khi thỏa đ/k"],
                                    ["Generalization", "**Con** `──▷` **Cha**", "Nét liền, tam giác rỗng; kế thừa"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-005", 36),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-act-nodes",
                            "kind": "COMPARISON",
                            "title": "Decision/Merge vs Fork/Join",
                            "body": "**Decision/Merge (`◇`)** là chọn nhánh (OR, không chờ nhau). **Fork/Join (`▬`)** là song song (AND, Join **bắt buộc chờ tất cả**).",
                            "tableData": {
                                "headers": ["Ký hiệu", "Tên", "Vào → Ra"],
                                "rows": [
                                    ["`●`", "Initial node", "0 → 1"],
                                    ["`◉`", "Activity Final", "Kết thúc **toàn bộ** biểu đồ"],
                                    ["`⊗`", "Flow Final", "Chỉ kết thúc **1 nhánh**"],
                                    ["`◇`", "Decision / Merge", "1 → ≥2 (`[guard]`) / ≥2 → 1"],
                                    ["`▬`", "Fork / Join", "1 → ≥2 (song song) / ≥2 → 1 (đồng bộ)"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-005", 18),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-act-pitfall",
                            "kind": "PITFALL",
                            "title": "Bẫy Deadlock trên Activity Diagram",
                            "body": "Các nhánh tách từ **Decision (`◇`)** KHÔNG ĐƯỢC gom bằng **Join (`▬`)** (sẽ treo vĩnh viễn). Nhánh tách từ **Fork (`▬`)** phải đóng bằng **Join (`▬`)**.",
                            "sourceRef": ref("it3120-mat-005", 18),
                            "highYield": True,
                        },
                    ],
                },
                {
                    "id": "it3120-csg-class-arrows",
                    "topicId": "it3120-tp-class-relationships",
                    "title": "3. Class Diagram — Visibility & 6 loại quan hệ",
                    "order": 3,
                    "entries": [
                        {
                            "id": "it3120-cse-visibility",
                            "kind": "TERM",
                            "title": "Tầm nhìn, thuộc tính dẫn xuất & định dạng chữ",
                            "body": "`+` public · `-` private · `#` protected · `~` package · `/` dẫn xuất (derived) · **gạch chân** = static (`class-scope`) hoặc đối tượng (`a : A`) · ***in nghiêng*** = `abstract`.",
                            "sourceRef": ref("it3120-mat-006", 10),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-6-rels",
                            "kind": "COMPARISON",
                            "title": "6 mũi tên Biểu đồ lớp (yếu → mạnh)",
                            "body": "Hình thoi `◇`/`◆` **luôn gắn phía Toàn thể (Whole)**; đầu `◆` chỉ mang cơ số `1` hoặc `0..1`.",
                            "tableData": {
                                "headers": ["Quan hệ", "Ký hiệu", "OOP"],
                                "rows": [
                                    ["Dependency", "`A - - -> B`", "Tham số / biến cục bộ"],
                                    ["Association", "`A ─── B` / `──>`", "Thuộc tính tham chiếu"],
                                    ["Aggregation", "`Whole ◇─── Part`", "Chứa lỏng, Part sống độc lập"],
                                    ["Composition", "`Whole ◆─── Part`", "Sở hữu chặt, hủy theo Whole"],
                                    ["Generalization", "`Con ──▷ Cha`", "`extends`"],
                                    ["Realization", "`Lớp - - ▷ Interface`", "`implements`"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-006", 32),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-qual-assoc",
                            "kind": "DEFINITION",
                            "title": "Qualifier & Association Class",
                            "body": "**Qualifier** (`NgânHàng [sốTK] ── 0..1 TàiKhoản`): hộp nhỏ gắn phía **nguồn** thu hẹp bội số phía đích. **Association Class**: nối vào đường liên kết bằng nét **đứt** `- - -`.",
                            "sourceRef": ref("it3120-mat-006", 28),
                        },
                        {
                            "id": "it3120-cse-class-fig",
                            "kind": "DIAGRAM",
                            "title": "Đối chiếu nhanh Dependency vs Association",
                            "body": "Phân biệt khi đọc mã nguồn OOP và biểu đồ lớp.",
                            "figureRef": fig(
                                "it3120-fig-m06-p33-01",
                                "Đối chiếu Dependency vs Association",
                                "Slide l05, tr. 33.",
                                "UML_DIAGRAM",
                                suffix="-cs",
                            ),
                            "sourceRef": ref("it3120-mat-006", 33),
                        },
                    ],
                },
                {
                    "id": "it3120-csg-interaction-state",
                    "topicId": "it3120-tp-interaction-diagrams",
                    "title": "4. BCE, Sequence, Communication & State Machine",
                    "order": 4,
                    "entries": [
                        {
                            "id": "it3120-cse-bce",
                            "kind": "TIP",
                            "title": "Quy tắc giao tiếp BCE",
                            "body": "`Actor` ↔ **`<<boundary>>`** ↔ **`<<control>>`** ↔ **`<<entity>>`**. Không nối trực tiếp `Actor` vào `Control`/`Entity`. 3 loại Boundary: *người dùng*, *hệ thống ngoài*, *thiết bị*.",
                            "sourceRef": ref("it3120-mat-007", 10),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-seq-msgs",
                            "kind": "COMPARISON",
                            "title": "Thông điệp & Combined Fragments (Sequence)",
                            "body": "Đầu `▶` (đặc) = đồng bộ (chờ); `>` (mở) = bất đồng bộ (không chờ); `- - ->` = trả về; `──>●` = Lost; `●──>` = Found; `X` = hủy đối tượng.",
                            "tableData": {
                                "headers": ["Fragment", "Tương đương", "Đặc điểm"],
                                "rows": [
                                    ["`opt`", "`if`", "1 ngăn có `[guard]`"],
                                    ["`alt`", "`if / else`", "Nhiều ngăn cách bởi **nét đứt ngang**"],
                                    ["`loop`", "`for / while`", "Lặp theo `[điều kiện]`"],
                                    ["`par` / `ref`", "Song song / Gọi lại", "Nhiều luồng / tham chiếu SD khác"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-007", 37),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-comm-num",
                            "kind": "TERM",
                            "title": "Đánh số Communication Diagram",
                            "body": "`1.1, 2.3/` = **bước trước** (chờ cả `1.1` và `2.3`); `3.1.2:` = lồng cấp chấm; `* [i:=1..n]:` = lặp; `[x<0]:` = điều kiện.",
                            "sourceRef": ref("it3120-mat-007", 53),
                        },
                        {
                            "id": "it3120-cse-sm-syntax",
                            "kind": "DEFINITION",
                            "title": "Cú pháp & thứ tự thực thi State Machine",
                            "body": "Dịch chuyển: `event(args) [guard] / action` (hoặc `^ target.ev()`). Thứ tự chuyển `S1 → S2`: **`exit(S1)` → `action` chuyển → `entry(S2)` → `do(S2)`**. Internal transition KHÔNG chạy `exit`/`entry`!",
                            "sourceRef": ref("it3120-mat-008", 21),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-sm-events",
                            "kind": "COMPARISON",
                            "title": "4 loại sự kiện State Machine",
                            "body": "Chỉ khoảng 10–20% lớp cần vẽ State Machine; không cần vẽ khi `< 3` trạng thái. Đúng 1 `●` đầu, có thể nhiều `◉` cuối.",
                            "tableData": {
                                "headers": ["Loại", "Đồng bộ?", "Ví dụ"],
                                "rows": [
                                    ["Call", "Đồng bộ", "`pay(amount)`"],
                                    ["Signal", "Bất đồng bộ", "`<<signal>> Cancel`"],
                                    ["Time", "Khách quan", "`after(30s)`"],
                                    ["Change", "Khách quan", "`when(temp > 100)`"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-008", 9),
                            "highYield": True,
                        },
                    ],
                },
            ],
        },
        # ---------------- CHEAT SHEET 2: FORMULAS, ARCHITECTURE, SOLID, UI & O-R MAPPING ----------------
        {
            "id": "it3120-cs-theory-design-db",
            "subjectId": "it3120",
            "title": "Cheat Sheet 2 — Khả thi, Yêu cầu, Kiến trúc, SOLID, UI & O-R Mapping",
            "subtitle": "Công thức tài chính, khung BABOK 3.0, 4+1 Views, 5 nguyên lý SOLID, 8 nguyên tắc vàng UI và bảng quy tắc ánh xạ CSDL",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 3,
            "updatedAt": "2026-12-08",
            "groups": [
                {
                    "id": "it3120-csg-planning-req",
                    "topicId": "it3120-tp-feasibility-planning",
                    "title": "1. Công thức Khả thi kinh tế & Yêu cầu BABOK",
                    "order": 1,
                    "entries": [
                        {
                            "id": "it3120-cse-roi",
                            "kind": "FORMULA",
                            "title": "ROI — Return on Interest / Investment",
                            "body": "Tỷ suất lợi nhuận ròng trên tổng chi phí (càng cao càng tốt).",
                            "latex": r"\text{ROI} = \frac{\text{Tổng lợi ích} - \text{Tổng chi phí}}{\text{Tổng chi phí}}",
                            "sourceRef": ref("it3120-mat-003", 10),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-bep",
                            "kind": "FORMULA",
                            "title": "BEP — Điểm hòa vốn (năm)",
                            "body": "Số năm có dòng tiền tích lũy âm cộng phần năm hòa vốn (càng ngắn càng tốt).",
                            "latex": r"\text{BEP} = N_{\text{âm}} + \frac{CF_k - CCF_k}{CF_k}",
                            "sourceRef": ref("it3120-mat-003", 10),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-npv",
                            "kind": "FORMULA",
                            "title": "PV & NPV — Giá trị hiện tại ròng",
                            "body": "Có chiết khấu theo tỷ lệ thu hồi $r$. Dự án khả thi tài chính khi $\\text{NPV} > 0$.",
                            "latex": r"\text{PV}_n = \frac{CF_n}{(1+r)^n}, \quad \text{NPV} = \sum \text{PV}_{\text{lợi ích}} - \sum \text{PV}_{\text{chi phí}}",
                            "sourceRef": ref("it3120-mat-003", 10),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-babok",
                            "kind": "COMPARISON",
                            "title": "4 loại yêu cầu BABOK 3.0 & 5 tiêu chí thẩm định",
                            "body": "5 tiêu chí thẩm định: **Validity** (hiệu lực), **Consistency** (nhất quán), **Completeness** (đầy đủ), **Realism** (thực tế), **Verifiability** (kiểm định được).",
                            "tableData": {
                                "headers": ["Loại yêu cầu", "Ghi nhớ nhanh"],
                                "rows": [
                                    ["Business", "Mục tiêu cấp doanh nghiệp (*tại sao làm*)"],
                                    ["Stakeholder", "Nhu cầu từng nhóm vai trò (HR, Sales...)"],
                                    ["Solution", "**Functional** (hành vi) + **Non-functional** (chất lượng)"],
                                    ["Transition", "**Tạm thời** lúc chuyển đổi (đào tạo, nạp dữ liệu)"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-004", 6),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-rup4",
                            "kind": "ALGORITHM",
                            "title": "4 pha RUP & 3 trụ cột khả thi",
                            "body": "**4 pha RUP:** `Inception` (Khởi đầu) → `Elaboration` (Triển khai) → `Construction` (Xây dựng) → `Transition` (Chuyển giao). **3 khả thi:** Kỹ thuật, Kinh tế, Tổ chức.",
                            "sourceRef": ref("it3120-mat-002", 27),
                        },
                    ],
                },
                {
                    "id": "it3120-csg-arch-solid",
                    "topicId": "it3120-tp-arch-views-patterns",
                    "title": "2. Kiến trúc 4+1, Component/Deployment & SOLID",
                    "order": 2,
                    "entries": [
                        {
                            "id": "it3120-cse-4plus1",
                            "kind": "COMPARISON",
                            "title": "4+1 Views & Khuôn dập chuẩn",
                            "body": "Package: **high cohesion, low coupling, NO cyclic dependencies**. Tiến trình: **Inside-Out** (gom lớp hay gọi nhau) vs **Outside-In** (1 luồng / sự kiện ngoài rồi gom).",
                            "tableData": {
                                "headers": ["Góc nhìn", "Biểu đồ chính", "Ký hiệu / Khuôn dập"],
                                "rows": [
                                    ["+1 Use Case", "Use Case", "Trung tâm liên kết"],
                                    ["Logic", "Class, Package", "Layered, MVC, Microservices, Event-bus"],
                                    ["Thực hiện", "Component", "**5 chuẩn:** `executable, library, table, file, document`"],
                                    ["Triển khai", "Deployment", "`<<device>>`, `<<execution env>>`"],
                                    ["Tiến trình", "Active Class", "`<<process>>`, 2 vạch dọc"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-009", 31),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-solid",
                            "kind": "DEFINITION",
                            "title": "5 nguyên lý SOLID + DRY/KISS/YAGNI",
                            "body": "**S**RP (1 trách nhiệm) · **O**CP (mở rộng, đóng sửa) · **L**SP (con thay cha — bẫy *HìnhVuông/HìnhChữNhật*) · **I**SP (tách interface nhỏ) · **D**IP (phụ thuộc interface). Thêm: **DRY** (không lặp), **KISS** (đơn giản), **YAGNI** (chỉ làm khi cần).",
                            "sourceRef": ref("it3120-mat-010", 14),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-subsys-gof",
                            "kind": "TERM",
                            "title": "Subsystem & 23 mẫu GoF (1994)",
                            "body": "`<<subsystem>>` = gói **đóng** bộc lộ qua `<<interface>>` (+ lớp **Proxy**). GoF 23 mẫu = **Creational** (Khởi tạo) + **Structural** (Cấu trúc) + **Behavioral** (Hành vi, vd *Command*). Công nghệ: *RMI*, *JDBC*.",
                            "sourceRef": ref("it3120-mat-010", 34),
                        },
                    ],
                },
                {
                    "id": "it3120-csg-ui",
                    "topicId": "it3120-tp-ui-design",
                    "title": "3. Thiết kế UI — Nguyên mẫu & 8 nguyên tắc vàng",
                    "order": 3,
                    "entries": [
                        {
                            "id": "it3120-cse-ui-levels",
                            "kind": "ALGORITHM",
                            "title": "4 mức độ nguyên mẫu UI (thô → tương tác)",
                            "body": "**Sketch** (giấy, brainstorming) → **Wireframe** (khung xương, luồng) → **Mockup** (tĩnh, màu/font thật) → **Prototype** (**có tương tác** bề mặt; tránh làm khách nhầm là bản hoàn thiện!).",
                            "sourceRef": ref("it3120-mat-011", 8),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-shneiderman",
                            "kind": "TIP",
                            "title": "8 nguyên tắc vàng của Shneiderman",
                            "body": "(1) Nhất quán · (2) Phím tắt (*shortcut*) · (3) Phản hồi giàu thông tin · (4) Hội thoại có tính đóng (*closure*) · (5) Xử lý lỗi đơn giản · (6) Dễ quay ngược (*Undo*) · (7) Người dùng làm chủ kiểm soát · (8) Giảm tải bộ nhớ ngắn hạn.",
                            "sourceRef": ref("it3120-mat-011", 9),
                            "highYield": True,
                        },
                    ],
                },
                {
                    "id": "it3120-csg-or-mapping",
                    "topicId": "it3120-tp-or-mapping",
                    "title": "4. Thiết kế chi tiết & Ánh xạ O-R Mapping",
                    "order": 4,
                    "entries": [
                        {
                            "id": "it3120-cse-props-rules",
                            "kind": "TERM",
                            "title": "Tính chất thuộc tính & 3 luật James Martin",
                            "body": "`{changeable}` = `get` + `set` · `{frozen}` = gán trong **constructor** · `{readOnly}` = chỉ `get`. **3 luật:** *Toàn vẹn* (1..5), *Dẫn xuất* (`tiền = giá × SL`), *Hành vi* (mở cửa → bật đèn).",
                            "sourceRef": ref("it3120-mat-012", 17),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-or-assoc",
                            "kind": "COMPARISON",
                            "title": "Bảng ánh xạ liên kết sang RDBMS",
                            "body": "Lưu ý: NoSQL gồm 4 nhóm (**Key-value, Column, Document, Graph**).",
                            "tableData": {
                                "headers": ["Liên kết", "Số bảng", "Khóa ngoại / Ghi chú"],
                                "rows": [
                                    ["`1 – 1`", "**1 bảng** (tốt nhất)", "Gộp giảm JOIN"],
                                    ["`1 – 0..1`", "2 bảng", "PK ↔ FK, tránh `NULL`"],
                                    ["`1 – n`", "2 bảng", "**PK đầu Một → FK đầu Nhiều**"],
                                    ["`n – n`", "**3 bảng**", "Thêm bảng giao chứa 2 FK"],
                                    ["`◆` Composition", "1 (`1-1`) hoặc 2", "Bật `ON DELETE CASCADE`"],
                                    ["`◇` Aggregation", "2 bảng", "Bộ phận sống độc lập"],
                                    ["Đệ quy", "1 bảng", "FK tự trỏ về PK cùng bảng"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-012", 47),
                            "highYield": True,
                        },
                        {
                            "id": "it3120-cse-or-inherit",
                            "kind": "COMPARISON",
                            "title": "3 chiến lược ánh xạ kế thừa (Generalization)",
                            "body": "Chọn tùy theo số thuộc tính riêng, tần suất `JOIN` và nhu cầu mở rộng lớp con.",
                            "tableData": {
                                "headers": ["Chiến lược", "Bảng", "Đánh đổi chính"],
                                "rows": [
                                    ["Class Table (mỗi lớp 1 bảng)", "$1 + k$", "Dễ thêm con, sạch `NULL`; tốn **`JOIN`**"],
                                    ["Single Table (1 bảng cha)", "$1$", "Nhanh, không `JOIN`; nhiều **`NULL`**, khó thêm con"],
                                    ["Concrete Table (mỗi con 1 bảng)", "$k$", "Dễ thêm con; **lặp cột cha**, sửa cha phải sửa hết"],
                                ],
                            },
                            "sourceRef": ref("it3120-mat-012", 49),
                            "highYield": True,
                        },
                    ],
                },
            ],
        },
    ]


def build_flashcards() -> list[dict[str, Any]]:
    raw_cards: list[dict[str, Any]] = [
        # ---- CH1 (7 cards) ----
        {
            "ch": "01", "tp": "it3120-tp-rup-uml-overview", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "RUP (Rational Unified Process) là một **chuẩn**, một **ngôn ngữ**, hay một **tiến trình**?",
            "back": "RUP là một **tiến trình phát triển phần mềm** (lặp và tăng trưởng, dẫn dắt bởi ca sử dụng) sử dụng ngôn ngữ UML — **KHÔNG** phải là một chuẩn hay ngôn ngữ.",
            "hint": "Phân biệt vai trò giữa RUP và UML.",
            "ref": ref("it3120-mat-002", 24), "tags": ["rup", "uml"],
        },
        {
            "ch": "01", "tp": "it3120-tp-rup-uml-overview", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Kể tên đúng thứ tự **4 pha** của tiến trình RUP.",
            "back": "1. **Inception** (Khởi đầu)\n2. **Elaboration** (Triển khai / Tinh chế)\n3. **Construction** (Xây dựng)\n4. **Transition** (Chuyển giao).",
            "hint": "Viết tắt I – E – C – T.",
            "ref": ref("it3120-mat-002", 27), "tags": ["rup", "phases"],
        },
        {
            "ch": "01", "tp": "it3120-tp-system-sdlc", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Khi nào nên chọn **Spiral (Xoắn ốc)** thay vì **Waterfall (Thác nước)**?",
            "back": "**Spiral** phù hợp dự án lớn, yêu cầu phức tạp, **nhiều rủi ro** (mỗi vòng lặp đều phân tích rủi ro). **Waterfall** chỉ phù hợp khi yêu cầu đã **rõ ràng, ổn định** từ đầu.",
            "hint": "Điểm đặc trưng nổi bật nhất của mỗi vòng xoắn ốc là gì?",
            "ref": ref("it3120-mat-002", 20), "tags": ["sdlc", "spiral", "waterfall"],
        },
        {
            "ch": "01", "tp": "it3120-tp-system-sdlc", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Sự khác biệt cốt lõi giữa tiếp cận **Cấu trúc** và tiếp cận **Hướng đối tượng**?",
            "back": "**Cấu trúc** phân rã theo chức năng (hàm) và **tách rời** dữ liệu với xử lý. **Hướng đối tượng** đóng gói dữ liệu (thuộc tính) và hành vi (thao tác) trong cùng **đối tượng/lớp**.",
            "hint": "Xét cách tổ chức dữ liệu và hàm xử lý.",
            "ref": ref("it3120-mat-002", 38), "tags": ["oosad", "structured"],
        },
        {
            "ch": "01", "tp": "it3120-tp-rup-uml-overview", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "**Use Case Diagram** thuộc nhóm biểu đồ *Cấu trúc (tĩnh)* hay *Hành vi (động)* trong UML 2.0?",
            "back": "Thuộc nhóm **Hành vi (Behavioral)**! 7 biểu đồ hành vi: Use Case, Activity, State Machine, Sequence, Communication, Timing, Interaction Overview.",
            "hint": "Nó mô tả chức năng và tương tác bên ngoài, không phải cấu trúc bộ nhớ/lớp.",
            "ref": ref("it3120-mat-002", 51), "tags": ["uml", "use-case"],
        },
        {
            "ch": "01", "tp": "it3120-tp-rup-uml-overview", "kind": "TERM", "diff": "STANDARD",
            "front": "Kể tên **6 biểu đồ cấu trúc** của UML 2.0 (theo slide IT3120).",
            "back": "1. Class (Lớp) · 2. Object (Đối tượng) · 3. Package (Gói) · 4. Component (Thành phần) · 5. Deployment (Bố trí/Triển khai) · 6. Composite Structure (Cấu trúc đa hợp). *(UML 2.2+ thêm Profile.)*",
            "hint": "Tất cả đều mô tả thành phần tĩnh.",
            "ref": ref("it3120-mat-002", 51), "tags": ["uml", "structural"],
        },
        {
            "ch": "01", "tp": "it3120-tp-rup-uml-overview", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt ký hiệu `<<...>>` và `{...}` khi mở rộng biểu đồ UML.",
            "back": "- `<<...>>`: **Stereotype (khuôn dập)** — tạo loại phần tử mới (vd: `<<interface>>`, `<<boundary>>`).\n- `{...}`: **Tagged value** (`{tácGiả = A}`) hoặc **Constraint** (ràng buộc, vd `{readOnly}`, `{ordered}`).",
            "hint": "Ngoặc kép góc vs ngoặc nhọn.",
            "ref": ref("it3120-mat-002", 53), "tags": ["uml", "stereotype", "constraint"],
        },
        # ---- CH2 (6 cards) ----
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Phân tích khả thi (Feasibility Analysis) gồm **3 phương diện** nào?",
            "back": "1. **Kỹ thuật** (*Technical*): quen thuộc bài toán/công nghệ, quy mô, tương thích.\n2. **Kinh tế** (*Economic*): chi phí, lợi ích hữu hình/vô hình, ROI/BEP/NPV.\n3. **Tổ chức** (*Organizational*): phù hợp nghiệp vụ, người chủ trì, quản lý, người dùng.",
            "hint": "T – E – O.",
            "ref": ref("it3120-mat-003", 7), "tags": ["feasibility"],
        },
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "FORMULA", "diff": "FOUNDATION",
            "front": "Công thức tính **ROI** (Return on Interest / Investment)?",
            "back": "$$\\text{ROI} = \\frac{\\text{Tổng lợi ích} - \\text{Tổng chi phí}}{\\text{Tổng chi phí}}$$\nNhớ **trừ** tổng chi phí trên tử số!",
            "hint": "Lợi nhuận ròng chia cho tổng chi phí.",
            "ref": ref("it3120-mat-003", 10), "tags": ["roi", "formula"],
        },
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "FORMULA", "diff": "STANDARD",
            "front": "Công thức tính **BEP** (Break-Even Point — điểm hòa vốn)?",
            "back": "$$\\text{BEP} = N_{\\text{âm}} + \\frac{CF_k - CCF_k}{CF_k}$$\nTrong đó $N_{\\text{âm}}$ là số năm có dòng tiền tích lũy âm, $CF_k$ là dòng tiền năm hòa vốn $k$, $CCF_k$ là dòng tiền tích lũy cuối năm $k$.",
            "hint": "BEP tính bằng đơn vị năm; càng nhỏ càng hoàn vốn nhanh.",
            "ref": ref("it3120-mat-003", 10), "tags": ["bep", "formula"],
        },
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "FORMULA", "diff": "STANDARD",
            "front": "Công thức tính **PV** và **NPV** (Net Present Value)? Khi nào dự án đáng đầu tư?",
            "back": "$$\\text{PV}_n = \\frac{CF_n}{(1 + r)^n}, \\quad \\text{NPV} = \\sum \\text{PV}(\\text{Lợi ích}) - \\sum \\text{PV}(\\text{Chi phí})$$\nDự án khả thi tài chính khi **$\\text{NPV} > 0$**.",
            "hint": "Có xét giá trị thời gian của tiền nhờ tỷ lệ chiết khấu r.",
            "ref": ref("it3120-mat-003", 10), "tags": ["npv", "formula"],
        },
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Sự ủng hộ của người chủ trì dự án (*champion*) và phản ứng của người dùng thuộc loại khả thi nào?",
            "back": "**Khả thi tổ chức (Organizational Feasibility)** — không phải khả thi kỹ thuật hay kinh tế.",
            "hint": "Liên quan đến con người & văn hóa doanh nghiệp.",
            "ref": ref("it3120-mat-003", 7), "tags": ["feasibility"],
        },
        {
            "ch": "02", "tp": "it3120-tp-feasibility-planning", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Ba đỉnh của tam giác đánh đổi (*Tradeoff*) trong quản lý dự án ở slide `l02` là gì?",
            "back": "**Kích thước (Phạm vi) – Thời gian – Chi phí**.",
            "hint": "Scope – Time – Cost.",
            "ref": ref("it3120-mat-003", 15), "tags": ["planning", "tradeoff"],
        },
        # ---- CH3 (6 cards) ----
        {
            "ch": "03", "tp": "it3120-tp-req-classification", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "4 nhóm phân loại yêu cầu theo chuẩn **BABOK 3.0** trong slide `l03` là gì?",
            "back": "1. **Business** (nghiệp vụ)\n2. **Stakeholder** (bên liên quan)\n3. **Solution** (giải pháp: *Functional* & *Non-functional*)\n4. **Transition** (dịch chuyển).",
            "hint": "B – S – S – T.",
            "ref": ref("it3120-mat-004", 6), "tags": ["babok", "requirements"],
        },
        {
            "ch": "03", "tp": "it3120-tp-req-classification", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Yêu cầu *\"Tổ chức 3 buổi đào tạo cho người dùng cuối trước khi vận hành\"* thuộc loại nào?",
            "back": "**Yêu cầu dịch chuyển (Transition Requirement)** — vì chỉ cần tạm thời để chuyển từ hiện trạng sang trạng thái mới, không còn cần sau khi chuyển đổi hoàn tất.",
            "hint": "Nó có còn tồn tại mãi trong phần mềm sau khi golive không?",
            "ref": ref("it3120-mat-004", 9), "tags": ["transition", "babok"],
        },
        {
            "ch": "03", "tp": "it3120-tp-req-classification", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt **Functional** và **Non-functional requirement**.",
            "back": "- **Functional (chức năng):** năng lực/hành vi/thông tin hệ thống thực hiện (vd: CRUD đơn hàng, nhập số lượng mua).\n- **Non-functional (phi chức năng):** điều kiện chất lượng đảm bảo hệ thống hoạt động tốt (bảo mật, hiệu năng, tiết kiệm bộ nhớ, độ sẵn sàng).",
            "hint": "Hệ thống *làm gì* vs *làm tốt đến mức nào*.",
            "ref": ref("it3120-mat-004", 8), "tags": ["functional", "non-functional"],
        },
        {
            "ch": "03", "tp": "it3120-tp-req-engineering", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Kể tên **5 tiêu chí thẩm định yêu cầu** (Requirement Validation).",
            "back": "1. **Validity** (hiệu lực — đúng cái khách cần)\n2. **Consistency** (nhất quán — không xung đột)\n3. **Completeness** (đầy đủ)\n4. **Realism** (thực tế — khả thi nguồn lực)\n5. **Verifiability** (kiểm định được).",
            "hint": "V – C – C – R – V.",
            "ref": ref("it3120-mat-004", 21), "tags": ["validation", "requirements"],
        },
        {
            "ch": "03", "tp": "it3120-tp-req-engineering", "kind": "TERM", "diff": "FOUNDATION",
            "front": "3 kỹ thuật thẩm định yêu cầu nêu trong slide `l03` là gì?",
            "back": "1. **Duyệt yêu cầu** (*Review*)\n2. **Tạo bản thử nghiệm** (*Prototyping*)\n3. **Viết ca kiểm thử** (*Test case*).",
            "hint": "Đọc duyệt, chạy thử mẫu, và kiểm tra khả năng test.",
            "ref": ref("it3120-mat-004", 22), "tags": ["validation"],
        },
        {
            "ch": "03", "tp": "it3120-tp-req-engineering", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Khi cần thu thập ý kiến từ **hàng nghìn** người dùng phân tán địa lý, kỹ thuật nào hiệu quả nhất?",
            "back": "**Survey (Khảo sát bằng bảng hỏi)** — chi phí thấp, bao phủ rộng; khác với Interview phù hợp đào sâu nhóm nhỏ chuyên gia.",
            "hint": "So sánh chi phí giữa phỏng vấn trực tiếp và bảng hỏi.",
            "ref": ref("it3120-mat-004", 14), "tags": ["elicitation"],
        },
        # ---- CH4 (9 cards) ----
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Chiều mũi tên của quan hệ **`<<include>>`** giữa `Mua tem` (gốc) và `Thanh toán` (bắt buộc)?",
            "back": "**`Mua tem` `- - <<include>> - ->` `Thanh toán`** (mũi tên **đứt nét**, đầu mở, đi từ **Base** sang **Included**).",
            "hint": "Base phụ thuộc vào Included nên trỏ sang Included.",
            "ref": ref("it3120-mat-005", 37), "tags": ["use-case", "include"],
        },
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Chiều mũi tên của quan hệ **`<<extend>>`** giữa `Áp mã giảm giá` (mở rộng) và `Đặt hàng` (cơ sở)?",
            "back": "**`Áp mã giảm giá` `- - <<extend>> - ->` `Đặt hàng`** (mũi tên **đứt nét**, đi **từ Extension trỏ về Base**!).",
            "hint": "Base không cần biết sự tồn tại của Extension; Extension phụ thuộc Base.",
            "ref": ref("it3120-mat-005", 38), "tags": ["use-case", "extend"],
        },
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Trong Use Case Diagram, khi **`A` mở rộng `B`** (`A - - <<extend>> - -> B`), chuỗi sự kiện của ai chứa chuỗi sự kiện của ai?",
            "back": "Chuỗi sự kiện của **`B` (UC cơ sở)** chứa chuỗi sự kiện của **`A` (UC mở rộng)** tại điểm mở rộng (*extension point*) khi điều kiện thỏa mãn.",
            "hint": "Trái ngược trực giác tên gọi nếu đọc vội! (`l04` tr. 38).",
            "ref": ref("it3120-mat-005", 38), "tags": ["use-case", "extend"],
        },
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Actor (tác nhân) trong Use Case Diagram có thể đại diện cho **3 loại thực thể** nào?",
            "back": "1. Người dùng tương tác trực tiếp\n2. Hệ thống bên ngoài tương tác trực tiếp\n3. Thiết bị đặc thù được hệ thống sử dụng.\n*(Luôn nằm **NGOÀI** ranh giới hệ thống!)*",
            "hint": "Không chỉ có con người!",
            "ref": ref("it3120-mat-005", 32), "tags": ["actor", "use-case"],
        },
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt **Actor chính (primary)** và **Actor phụ (secondary)**.",
            "back": "- **Actor chính:** chủ động kích hoạt UC để đạt mục tiêu (đặt bên trái).\n- **Actor phụ:** bị động, hỗ trợ dịch vụ cho hệ thống hoàn thành UC (đặt bên phải, vd: Ngân hàng).",
            "hint": "Ai là người bấm nút bắt đầu Use Case?",
            "ref": ref("it3120-mat-005", 32), "tags": ["actor"],
        },
        {
            "ch": "04", "tp": "it3120-tp-use-case", "kind": "TERM", "diff": "STANDARD",
            "front": "Một **đặc tả ca sử dụng** bằng văn bản gồm những mục cơ bản nào?",
            "back": "Tên, Mô tả ngắn, Sự kiện kích hoạt (*trigger*), Điều kiện trước (*pre-condition*), Điều kiện sau (*post-condition*), Chuỗi sự kiện chính, Chuỗi sự kiện khác (rẽ nhánh/ngoại lệ/xử lý lỗi).",
            "hint": "Pre → Trigger → Main/Alt flows → Post.",
            "ref": ref("it3120-mat-005", 26), "tags": ["use-case-spec"],
        },
        {
            "ch": "04", "tp": "it3120-tp-activity-diagram", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Trong Activity Diagram, điều gì xảy ra nếu gom 2 nhánh xuất phát từ **Decision (`◇`)** vào một thanh **Join (`▬`)**?",
            "back": "**Deadlock (treo luồng)!** Vì Decision chỉ cho chạy **1** nhánh, trong khi Join chờ **cả 2** nhánh cùng đi tới mới mở khóa.",
            "hint": "Decision đi với Merge; Fork đi với Join.",
            "ref": ref("it3120-mat-005", 18), "tags": ["activity", "fork-join"],
        },
        {
            "ch": "04", "tp": "it3120-tp-activity-diagram", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt **Activity Final (`◉`)** và **Flow Final (`⊗`)** trong Activity Diagram.",
            "back": "- **`◉` (Activity Final):** chấm dứt **toàn bộ** biểu đồ hoạt động (hủy cả các nhánh song song khác).\n- **`⊗` (Flow Final):** chỉ chấm dứt **riêng luồng/nhánh** đi tới nó.",
            "hint": "Toàn cục vs cục bộ một luồng.",
            "ref": ref("it3120-mat-005", 16), "tags": ["activity"],
        },
        {
            "ch": "04", "tp": "it3120-tp-activity-diagram", "kind": "DIAGRAM", "diff": "FOUNDATION",
            "front": "Các làn dọc/ngang phân chia trách nhiệm phòng ban/vai trò trong Activity Diagram này gọi là gì?",
            "back": "**Phân tuyến (Swimlane / Activity Partition)** (và **Pool** ở mức tổ chức/quy trình lớn).",
            "hint": "Nghĩa đen là \"làn bơi\".",
            "figureRef": fig(
                "it3120-fig-m05-p20-01",
                "Activity Diagram có phân tuyến Swimlane",
                "Slide l04, tr. 20.",
                "UML_DIAGRAM",
                suffix="-fc",
            ),
            "ref": ref("it3120-mat-005", 20), "tags": ["activity", "swimlane"],
        },
        # ---- CH5 (10 cards) ----
        {
            "ch": "05", "tp": "it3120-tp-oo-fundamentals", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Ba yếu tố đặc trưng của một **đối tượng (Object)** là gì?",
            "back": "1. **Trạng thái (State)** — giá trị thuộc tính & kết nối\n2. **Hành vi (Behavior)** — các thao tác phản ứng\n3. **Định danh (Identity)** — duy nhất kể cả khi 2 đối tượng có cùng trạng thái.",
            "hint": "S – B – I.",
            "ref": ref("it3120-mat-014", 7), "tags": ["object", "oop"],
        },
        {
            "ch": "05", "tp": "it3120-tp-oo-fundamentals", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Ý nghĩa 4 ký hiệu tầm nhìn (visibility) **`+`**, **`-`**, **`#`**, **`~`** trong UML?",
            "back": "- `+` **public** (công cộng)\n- `-` **private** (riêng tư)\n- `#` **protected** (bảo vệ — lớp con kế thừa truy cập được)\n- `~` **package** (cùng gói hẹp nhất).",
            "hint": "Nhớ `#` là protected, `~` là package.",
            "ref": ref("it3120-mat-006", 10), "tags": ["visibility", "class-diagram"],
        },
        {
            "ch": "05", "tp": "it3120-tp-oo-fundamentals", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Trong khai báo thuộc tính `- /thànhTiền : double`, dấu **`/`** có ý nghĩa gì?",
            "back": "Biểu thị **thuộc tính dẫn xuất (derived attribute)** — giá trị được tính toán suy ra từ các thuộc tính khác (vd: `đơnGiá × sốLượng`).",
            "hint": "Không phải phạm vi truy cập!",
            "ref": ref("it3120-mat-006", 10), "tags": ["attribute", "derived"],
        },
        {
            "ch": "05", "tp": "it3120-tp-oo-fundamentals", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt chữ **gạch chân (underline)** và chữ **in nghiêng (italic)** trên biểu đồ UML.",
            "back": "- **Gạch chân:** thuộc tính/thao tác **static (`class-scope`)** trong Class Diagram, hoặc **đối tượng (`tên : Lớp`)** trong Object/Interaction Diagram.\n- **In nghiêng:** lớp hoặc thao tác **trừu tượng (`abstract`)**.",
            "hint": "Underline = static/instance; Italic = abstract.",
            "ref": ref("it3120-mat-006", 13), "tags": ["uml", "static", "abstract"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt **Aggregation (`◇`)** và **Composition (`◆`)**.",
            "back": "- **Aggregation (thoi rỗng `◇`):** chứa lỏng; bộ phận **tồn tại độc lập** khi toàn thể bị hủy, có thể chia sẻ.\n- **Composition (thoi đặc `◆`):** sở hữu chặt; bộ phận thuộc **tối đa 1 toàn thể** (`1` hoặc `0..1`), **bị hủy theo** toàn thể.",
            "hint": "Thoi gắn phía Toàn thể (Whole); đặc = chặt!",
            "ref": ref("it3120-mat-006", 32), "tags": ["aggregation", "composition"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Đầu gắn hình thoi đặc **`◆` (Composition)** có được ghi cơ số `*` hoặc `1..*` không?",
            "back": "**KHÔNG!** Đầu `◆` chỉ được mang cơ số **`1`** hoặc **`0..1`**, vì một đối tượng bộ phận không thể bị sở hữu vòng đời đồng thời bởi nhiều toàn thể.",
            "hint": "Xét quy tắc 1 bộ phận chỉ thuộc 1 chủ sở hữu duy nhất.",
            "ref": ref("it3120-mat-006", 32), "tags": ["composition", "multiplicity"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt **Generalization (`──▷`)** và **Realization (`- - ▷`)**.",
            "back": "- **Generalization (nét liền, tam giác rỗng):** kế thừa lớp–lớp (`extends`).\n- **Realization (nét đứt, tam giác rỗng):** lớp hiện thực hóa giao diện `<<interface>>` (`implements`).",
            "hint": "Cùng tam giác rỗng, chỉ khác nét liền vs nét đứt.",
            "ref": ref("it3120-mat-014", 17), "tags": ["generalization", "realization"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "DIAGRAM", "diff": "STANDARD",
            "front": "Trong OOP, khi nào một lớp `A` có quan hệ **Dependency (`- - ->`)** thay vì **Association (`──>`)** với `B`?",
            "back": "**Dependency:** `B` chỉ dùng tạm (tham số phương thức, biến cục bộ, giá trị trả về, gọi static). **Association:** `A` lưu trữ tham chiếu tới `B` dưới dạng **thuộc tính (field)**.",
            "hint": "Biến cục bộ/tham số vs biến thành viên.",
            "figureRef": fig(
                "it3120-fig-m06-p33-01",
                "Dependency vs Association trong OOP",
                "Slide l05, tr. 33.",
                "UML_DIAGRAM",
                suffix="-fc",
            ),
            "ref": ref("it3120-mat-006", 33), "tags": ["dependency", "association"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "TERM", "diff": "STANDARD",
            "front": "**Qualifier (Hạn định)** được gắn ở đầu nào của liên kết và có tác dụng gì?",
            "back": "Gắn trong **hộp chữ nhật nhỏ ở phía lớp xuất phát (nguồn)** (vd: `NgânHàng [sốTK] ── 0..1 TàiKhoản`), dùng thuộc tính khóa để **giảm bội số tìm kiếm ở đầu đích** (từ `*` xuống `0..1`/`1`).",
            "hint": "Giống key trong bảng băm / Map.",
            "ref": ref("it3120-mat-006", 28), "tags": ["qualifier"],
        },
        {
            "ch": "05", "tp": "it3120-tp-class-relationships", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "So sánh nhanh trọng tâm của **Phân tích (Analysis)** vs **Thiết kế (Design)**.",
            "back": "- **Phân tích:** tìm hiểu *vấn đề*, bản lý tưởng cỡ nhỏ, ưu tiên yêu cầu **chức năng**.\n- **Thiết kế:** tìm hiểu *giải pháp*, mô hình cỡ lớn, xác định kiểu/thao tác/vòng đời, đáp ứng hiệu năng & yêu cầu **phi chức năng**.",
            "hint": "What vs How.",
            "ref": ref("it3120-mat-006", 42), "tags": ["analysis", "design"],
        },
        # ---- CH6 (12 cards) ----
        {
            "ch": "06", "tp": "it3120-tp-bce-analysis", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Kể tên **3 loại lớp biên (`<<boundary>>`)** trong phân tích cấu trúc UC.",
            "back": "1. **Giao diện người sử dụng** (User Interface)\n2. **Giao diện hệ thống ngoài** (System Interface)\n3. **Giao diện thiết bị** (Device Interface).\n*(Pha phân tích chỉ tập trung thông tin trao đổi, chưa đi sâu mỹ thuật UI/giao thức.)*",
            "hint": "Tương ứng đúng 3 loại Actor!",
            "ref": ref("it3120-mat-007", 10), "tags": ["bce", "boundary"],
        },
        {
            "ch": "06", "tp": "it3120-tp-bce-analysis", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Trong mô hình **BCE**, Actor có được giao tiếp trực tiếp với `<<entity>>` hoặc `<<control>>` không?",
            "back": "**KHÔNG!** Actor **chỉ** giao tiếp trực tiếp với **`<<boundary>>`**. Luồng chuẩn: `Actor ↔ Boundary ↔ Control ↔ Entity`.",
            "hint": "Lớp biên đóng vai trò cách ly bên trong với bên ngoài.",
            "ref": ref("it3120-mat-007", 8), "tags": ["bce"],
        },
        {
            "ch": "06", "tp": "it3120-tp-bce-analysis", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Trong 3 lớp BCE, lớp nào **ổn định nhất** và có khả năng **tái sử dụng cao nhất** giữa nhiều ca sử dụng?",
            "back": "**`<<entity>>` (Lớp thực thể)** — vì lưu trữ dữ liệu & khái niệm miền nghiệp vụ cốt lõi, ít thay đổi hơn giao diện hay luồng điều phối từng UC.",
            "hint": "Liên quan đến dữ liệu bền vững.",
            "ref": ref("it3120-mat-007", 12), "tags": ["bce", "entity"],
        },
        {
            "ch": "06", "tp": "it3120-tp-interaction-diagrams", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt mũi tên **Thông điệp đồng bộ** và **không đồng bộ** trên Sequence Diagram (UML 2.0).",
            "back": "- **Đồng bộ:** nét liền, đầu **tam giác ĐẶC (`▶`)** — bên gửi **tạm dừng chờ** trả về.\n- **Không đồng bộ:** nét liền, đầu **mũi tên MỞ (`>`)** — bên gửi **không chờ**, chạy tiếp ngay.",
            "hint": "Đầu đặc = dừng chờ; đầu mở = bắn và chạy tiếp.",
            "ref": ref("it3120-mat-007", 28), "tags": ["sequence", "message"],
        },
        {
            "ch": "06", "tp": "it3120-tp-interaction-diagrams", "kind": "DIAGRAM", "diff": "STANDARD",
            "front": "Phân biệt **Lost message** (mất hút) và **Found message** (kiếm được) trong UML 2.0.",
            "back": "- **Lost (`──>●`):** biết nguồn, đích không xác định / ngoài sơ đồ (chấm đen ở **cuối**).\n- **Found (`●──>`):** biết đích, nguồn không xác định / ngoài sơ đồ (chấm đen ở **gốc**).",
            "hint": "Chấm tròn đen đặt tại phía *không biết*.",
            "figureRef": fig(
                "it3120-fig-m07-p30-01",
                "Lost message và Found message",
                "Slide l06, tr. 30.",
                "UML_DIAGRAM",
                suffix="-fc",
            ),
            "ref": ref("it3120-mat-007", 30), "tags": ["sequence", "lost-found"],
        },
        {
            "ch": "06", "tp": "it3120-tp-interaction-diagrams", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Phân biệt Combined Fragment **`opt`**, **`alt`**, và **`loop`** trong Sequence Diagram.",
            "back": "- **`opt`:** giống `if` (1 ngăn, chạy nếu `[guard]` đúng).\n- **`alt`:** giống `if / else` (nhiều ngăn ngăn bởi **nét đứt ngang**, chọn 1 nhánh).\n- **`loop`:** lặp `for / while` theo điều kiện.",
            "hint": "Optional, Alternative, Loop.",
            "ref": ref("it3120-mat-007", 37), "tags": ["sequence", "fragments"],
        },
        {
            "ch": "06", "tp": "it3120-tp-interaction-diagrams", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Khi đối tượng lớp `A` gửi thông điệp `tínhTiền()` sang đối tượng lớp `B`, thao tác `tínhTiền()` phải được khai báo ở lớp nào?",
            "back": "Ở **lớp `B` (bên nhận)** với tầm nhìn **công cộng (`public`)**! (Và giữa `A` → `B` phải có đường kết nối/truy cập.)",
            "hint": "Đối tượng nào nhận yêu cầu thì phải cung cấp dịch vụ đó.",
            "ref": ref("it3120-mat-007", 66), "tags": ["sequence", "cross-check"],
        },
        {
            "ch": "06", "tp": "it3120-tp-interaction-diagrams", "kind": "TERM", "diff": "STANDARD",
            "front": "Trên **Communication Diagram**, ký hiệu **`1.1, 2.3/ 3: gửiEmail()`** có nghĩa gì?",
            "back": "`1.1, 2.3/` là **bước trước (predecessor)**: thông điệp `3: gửiEmail()` chỉ được gửi đi **sau khi cả hai thông điệp `1.1` và `2.3` đã chuyển giao xong**.",
            "hint": "Dấu `/` kết thúc danh sách đồng bộ.",
            "ref": ref("it3120-mat-007", 52), "tags": ["communication"],
        },
        {
            "ch": "06", "tp": "it3120-tp-state-machine", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt sự kiện **`after(...)`** và **`when(...)`** trong State Machine Diagram.",
            "back": "- **`after(...)`**: sự kiện **thời gian** (*time event*, vd `after 2 seconds`).\n- **`when(...)`**: sự kiện **thay đổi** (*change event*, kích hoạt khi biểu thức chuyển sang đúng, vd `when độCao < 1000`).",
            "hint": "Time vs Change.",
            "ref": ref("it3120-mat-008", 9), "tags": ["state-machine", "event"],
        },
        {
            "ch": "06", "tp": "it3120-tp-state-machine", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt **Action (hành động)** và **Activity (hoạt động)** trong State Machine Diagram.",
            "back": "- **Action:** coi như **tức thời**, **không** bị ngắt; gắn trên *dịch chuyển*, `entry`, `exit`, sự kiện nội.\n- **Activity:** **tốn thời gian**, **có thể bị ngắt** khi rời trạng thái; gắn với **`do`**.",
            "hint": "Dịch chuyển tức thời nên chỉ có thể gắn cái nào?",
            "ref": ref("it3120-mat-008", 22), "tags": ["state-machine", "action-activity"],
        },
        {
            "ch": "06", "tp": "it3120-tp-state-machine", "kind": "CONCEPT", "diff": "ADVANCED",
            "front": "Thứ tự thực thi khi đối tượng chuyển từ trạng thái `S1` sang `S2` qua `ev / actTrans`?",
            "back": "1. Ngắt `do` của `S1` (nếu có)\n2. **`exit`** của `S1`\n3. **`actTrans`** (hành động trên dịch chuyển)\n4. **`entry`** của `S2`\n5. Bắt đầu **`do`** của `S2`.",
            "hint": "Rời nhà cũ → đi qua cửa → bước vào nhà mới → làm việc ở nhà mới.",
            "ref": ref("it3120-mat-008", 21), "tags": ["state-machine", "entry-exit"],
        },
        {
            "ch": "06", "tp": "it3120-tp-state-machine", "kind": "CONFUSABLE", "diff": "ADVANCED",
            "front": "Khác biệt giữa **Self-transition** và **Internal transition** trong State Machine Diagram?",
            "back": "- **Self-transition** (mũi tên đi ra rồi vòng về chính trạng thái đó): **CÓ** chạy `exit` rồi `entry`.\n- **Internal transition** (ghi bên trong khung trạng thái): **KHÔNG** chạy `exit` và `entry`.",
            "hint": "Có rời khỏi khung trạng thái hay không?",
            "ref": ref("it3120-mat-008", 20), "tags": ["state-machine"],
        },
        # ---- CH7 (7 cards) ----
        {
            "ch": "07", "tp": "it3120-tp-arch-views-patterns", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Kể tên **5 góc nhìn** trong mô hình kiến trúc **4+1 Views**.",
            "back": "4 góc nhìn: **Logic** (Thiết kế), **Thực hiện** (Implementation), **Triển khai** (Deployment), **Tiến trình** (Process) — liên kết quanh góc nhìn **+1: Use Case (Kịch bản)**.",
            "hint": "L – I – D – P + UC.",
            "ref": ref("it3120-mat-009", 9), "tags": ["architecture", "4plus1"],
        },
        {
            "ch": "07", "tp": "it3120-tp-arch-views-patterns", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Ba nguyên tắc tổ chức **Biểu đồ gói (Package Diagram)** tốt là gì?",
            "back": "1. **Cố kết mạnh** (*high cohesion*) bên trong cùng 1 gói\n2. **Tương liên lỏng** (*low coupling*) giữa các gói\n3. **Tránh phụ thuộc vòng quanh** (`A → B → C → A`).",
            "hint": "Cohesion, coupling và DAG.",
            "ref": ref("it3120-mat-009", 14), "tags": ["package", "cohesion", "coupling"],
        },
        {
            "ch": "07", "tp": "it3120-tp-arch-views-patterns", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Kể tên **4 mẫu kiến trúc** trình bày trong slide Chương 7 (`l07`).",
            "back": "1. **Phân tầng (Layered)**\n2. **MVC (Model–View–Controller)**\n3. **Microservices**\n4. **Event-bus**.",
            "hint": "L – M – M – E.",
            "ref": ref("it3120-mat-009", 17), "tags": ["architecture", "patterns"],
        },
        {
            "ch": "07", "tp": "it3120-tp-component-deployment", "kind": "TERM", "diff": "STANDARD",
            "front": "Kể tên **5 khuôn dập chuẩn UML** cho Component Diagram (`l07` tr. 31).",
            "back": "`<<executable>>`, `<<library>>`, `<<table>>`, `<<file>>`, `<<document>>`.\n*(Chú ý: `<<application>>`, `<<database>>`, `<<web service>>` là khuôn dập không chuẩn!)*",
            "hint": "e – l – t – f – d.",
            "ref": ref("it3120-mat-009", 31), "tags": ["component", "stereotype"],
        },
        {
            "ch": "07", "tp": "it3120-tp-component-deployment", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "3 loại **thành phần (Component)** trong UML là gì?",
            "back": "1. **Triển khai** (*deployment*): DLL, exe, trang web động...\n2. **Sản phẩm làm việc** (*work product*): tệp mã nguồn, dữ liệu.\n3. **Thực hiện** (*execution*): sinh ra như kết quả xây dựng/thực thi (vd `.JAR`).",
            "hint": "Deployment – Work product – Execution.",
            "ref": ref("it3120-mat-009", 29), "tags": ["component"],
        },
        {
            "ch": "07", "tp": "it3120-tp-component-deployment", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Trên **Deployment Diagram**, phân biệt 2 loại nút **`<<device>>`** và **`<<execution env>>`**.",
            "back": "- **`<<device>>`:** nút **phần cứng** (vd: `<<processor>>`, `<<kiosk>>`, `<<printer>>`).\n- **`<<execution env>>`:** nút **môi trường phần mềm** (vd: `<<EJB Container>>`, `<<J2EEServer>>`).",
            "hint": "Phần cứng vật lý vs môi trường chạy phần mềm.",
            "ref": ref("it3120-mat-009", 42), "tags": ["deployment"],
        },
        {
            "ch": "07", "tp": "it3120-tp-component-deployment", "kind": "CONFUSABLE", "diff": "ADVANCED",
            "front": "Phân biệt chiến lược phân phối tiến trình **Inside-Out** và **Outside-In**.",
            "back": "- **Inside-Out:** gom các yếu tố thiết kế **tương tác thường xuyên** vào 1 luồng, tách yếu tố ít tương tác.\n- **Outside-In:** gán 1 luồng độc lập cho **mỗi yêu cầu/sự kiện ngoài** rồi gom giảm dần theo tài nguyên.",
            "hint": "Từ tương tác nội bộ đi ra vs từ sự kiện bên ngoài đi vào.",
            "ref": ref("it3120-mat-009", 50), "tags": ["process-view"],
        },
        # ---- CH8 (7 cards) ----
        {
            "ch": "08", "tp": "it3120-tp-design-principles", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Giải nghĩa 5 chữ cái **S – O – L – I – D**.",
            "back": "- **S:** Single Responsibility (trách nhiệm duy nhất)\n- **O:** Open/Closed (mở mở rộng, đóng sửa đổi)\n- **L:** Liskov Substitution (thay thế Liskov)\n- **I:** Interface Segregation (phân tách giao diện)\n- **D:** Dependency Inversion (đảo ngược phụ thuộc).",
            "hint": "5 nguyên lý thiết kế HĐT kinh điển.",
            "ref": ref("it3120-mat-010", 14), "tags": ["solid"],
        },
        {
            "ch": "08", "tp": "it3120-tp-design-principles", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "`HìnhVuông` kế thừa `HìnhChữNhật` và ghi đè `setWidth()` đổi cả `height` vi phạm nguyên lý SOLID nào?",
            "back": "**LSP (Liskov Substitution Principle)** — vì cá thể lớp con không thể thay thế lớp cha mà vẫn giữ đúng hành vi mong đợi (hai cạnh thay đổi độc lập).",
            "hint": "Liên quan đến tính thay thế cha–con.",
            "ref": ref("it3120-mat-010", 18), "tags": ["solid", "lsp"],
        },
        {
            "ch": "08", "tp": "it3120-tp-design-principles", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt **SRP** (Single Responsibility) và **ISP** (Interface Segregation).",
            "back": "- **SRP:** mỗi **lớp** chỉ đảm nhiệm 1 trách nhiệm / 1 lý do thay đổi.\n- **ISP:** chia **giao diện (`interface`)** lớn thành nhiều giao diện nhỏ để lớp cài đặt không bị ép cài hàm không dùng.",
            "hint": "Tách *lớp* vs tách *giao diện*.",
            "ref": ref("it3120-mat-010", 19), "tags": ["solid", "srp", "isp"],
        },
        {
            "ch": "08", "tp": "it3120-tp-design-principles", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Nguyên lý **DIP (Dependency Inversion)** phát biểu điều gì và cài đặt bằng cách nào?",
            "back": "Lớp tầng trên **không** phụ thuộc trực tiếp vào lớp chi tiết tầng dưới; cả hai nên phụ thuộc vào **sự trừu tượng** — giao tiếp thông qua **`<<interface>>`**.",
            "hint": "Đảo ngược chiều phụ thuộc qua trừu tượng.",
            "ref": ref("it3120-mat-010", 20), "tags": ["solid", "dip"],
        },
        {
            "ch": "08", "tp": "it3120-tp-design-principles", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Ý nghĩa bộ ba **DRY**, **KISS**, **YAGNI** trong thiết kế?",
            "back": "- **DRY** (*Don't Repeat Yourself*): tránh lặp lại.\n- **KISS** (*Keep It Simple, Stupid*): giữ thiết kế đơn giản.\n- **YAGNI** (*You Aren't Gonna Need It*): chỉ thiết kế khi thực sự cần.",
            "hint": "Slide `l08` tr. 14.",
            "ref": ref("it3120-mat-010", 14), "tags": ["dry", "kiss", "yagni"],
        },
        {
            "ch": "08", "tp": "it3120-tp-subsystem-patterns", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "**Hệ thống con (`<<subsystem>>`)** khác gì với **Gói (`Package`)** thông thường?",
            "back": "`<<subsystem>>` là một **gói \"đóng\"** (kết hợp Gói + Lớp): che giấu toàn bộ chi tiết bên trong và **chỉ bộc lộ chức năng qua giao diện** (`<<interface>>`, thường kết hợp lớp *Proxy*).",
            "hint": "Gói mở vs gói đóng có hành vi.",
            "ref": ref("it3120-mat-010", 21), "tags": ["subsystem", "package"],
        },
        {
            "ch": "08", "tp": "it3120-tp-subsystem-patterns", "kind": "TERM", "diff": "FOUNDATION",
            "front": "Bộ **23 mẫu thiết kế GoF** (Erich Gamma et al., 1994) chia thành **3 nhóm** nào?",
            "back": "1. **Creational Patterns** (Khởi tạo)\n2. **Structural Patterns** (Cấu trúc)\n3. **Behavioral Patterns** (Hành vi — vd *Command Pattern*).",
            "hint": "C – S – B.",
            "ref": ref("it3120-mat-010", 34), "tags": ["gof", "design-patterns"],
        },
        # ---- CH9 (6 cards) ----
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Sắp xếp **4 mức độ nguyên mẫu UI** theo độ chi tiết và chi phí tăng dần.",
            "back": "**Sketch** (phác họa giấy) → **Wireframe** (khung xương, luồng) → **Mockup** (tĩnh, màu/font thật) → **Prototype** (có **tương tác** mô phỏng).",
            "hint": "S → W → M → P.",
            "ref": ref("it3120-mat-011", 6), "tags": ["ui", "prototype"],
        },
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "CONFUSABLE", "diff": "FOUNDATION",
            "front": "Điểm khác biệt quan trọng nhất giữa **Mockup** và **Prototype**?",
            "back": "**Mockup** là bản thiết kế **tĩnh** (màu sắc, font, kích thước thật); **Prototype** bổ sung **khả năng tương tác** (bấm chuyển màn hình mô phỏng ở mức bề mặt/nông).",
            "hint": "Tĩnh vs tương tác.",
            "ref": ref("it3120-mat-011", 8), "tags": ["mockup", "prototype"],
        },
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Nhắc lại **8 nguyên tắc vàng thiết kế UI** của Shneiderman.",
            "back": "1. Nhất quán (*consistency*)\n2. Phím tắt (*shortcut*)\n3. Phản hồi giàu thông tin\n4. Luồng hội thoại có tính đóng (*closure*)\n5. Xử lý lỗi đơn giản\n6. Dễ quay ngược (*Undo*)\n7. Kiểm soát hướng người dùng\n8. Giảm tải bộ nhớ ngắn hạn.",
            "hint": "8 nguyên tắc slide `l09` tr. 9.",
            "ref": ref("it3120-mat-011", 9), "tags": ["ui", "shneiderman"],
        },
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Cần lưu ý rủi ro tâm lý nào khi trình bày **Prototype** tương tác cho khách hàng?",
            "back": "Tránh để khách hàng **ngộ nhận** rằng Prototype (chỉ cài đặt mức nông/bề mặt) là một phiên bản hệ thống đã hoàn thiện sắp bàn giao.",
            "hint": "Slide `l09` tr. 8.",
            "ref": ref("it3120-mat-011", 8), "tags": ["prototype", "ui"],
        },
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Quy trình lặp thiết kế UI gồm **3 hoạt động chính** nào?",
            "back": "1. **Phân tích giao diện** (người dùng, tác vụ, nội dung hiển thị)\n2. **Làm nguyên mẫu giao diện**\n3. **Đánh giá giao diện** (chọn lọc màn hình đại diện).",
            "hint": "Phân tích → Nguyên mẫu → Đánh giá.",
            "ref": ref("it3120-mat-011", 12), "tags": ["ui-process"],
        },
        {
            "ch": "09", "tp": "it3120-tp-ui-design", "kind": "DIAGRAM", "diff": "FOUNDATION",
            "front": "Bản vẽ khung xương đen–trắng thể hiện cấu trúc thông tin & bố cục như hình gọi là gì?",
            "back": "**Wireframe** (thường vẽ bằng Balsamiq, Figma bởi BA hoặc UX designer).",
            "hint": "Đứng giữa Sketch và Mockup.",
            "figureRef": fig(
                "it3120-fig-m11-p07-01",
                "Ví dụ Wireframe giao diện",
                "Slide l09, tr. 7.",
                "ORIGINAL_CROP",
                suffix="-fc",
            ),
            "ref": ref("it3120-mat-011", 7), "tags": ["wireframe", "ui"],
        },
        # ---- CH10 (10 cards) ----
        {
            "ch": "10", "tp": "it3120-tp-detailed-class-tiers", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Phân biệt **`{changeable}`**, **`{frozen}`**, và **`{readOnly}`** khi cài đặt thuộc tính lớp.",
            "back": "- **`{changeable}`:** có cả `get` và `set`.\n- **`{frozen}`:** gán giá trị ban đầu 1 lần trong **constructor** (thường qua tham số).\n- **`{readOnly}`:** chỉ có `get`, **không có `set`**.",
            "hint": "Khác nhau ở constructor vs getter/setter.",
            "ref": ref("it3120-mat-012", 17), "tags": ["attribute", "detailed-design"],
        },
        {
            "ch": "10", "tp": "it3120-tp-detailed-class-tiers", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Kể tên **3 loại luật nghiệp vụ** theo **James Martin** (`l10` tr. 28) kèm ví dụ.",
            "back": "1. **Luật toàn vẹn:** điều luôn đúng (vd: điểm nguyên từ 1..5).\n2. **Luật dẫn xuất:** công thức tính (vd: `thànhTiền = đơnGiá × sốLượng`).\n3. **Luật hành vi:** điều kiện động (vd: mở cửa lò vi sóng → bật đèn).",
            "hint": "Toàn vẹn – Dẫn xuất – Hành vi.",
            "ref": ref("it3120-mat-012", 28), "tags": ["business-rules", "james-martin"],
        },
        {
            "ch": "10", "tp": "it3120-tp-detailed-class-tiers", "kind": "CONCEPT", "diff": "STANDARD",
            "front": "Khi một liên kết có **thuộc tính** (không có thao tác), ta cài đặt thuộc tính đó vào đâu trong OOP?",
            "back": "- **`1–1`:** vào 1 trong 2 lớp.\n- **`1–n`:** vào lớp ở **đầu nhiều**.\n- **`n–n`:** lập **thêm 1 lớp mới**.\n*(Nếu có cả thao tác hoặc là liên kết ≥3 ngôi → bắt buộc lập lớp liên kết!)*",
            "hint": "Giống quy tắc đặt khóa ngoại O-R Mapping.",
            "ref": ref("it3120-mat-012", 15), "tags": ["association-class", "oop"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "TERM", "diff": "FOUNDATION",
            "front": "4 nhóm chính của **CSDL phi quan hệ (NoSQL)** trong slide `l10` là gì?",
            "back": "1. **Key-value**\n2. **Column**\n3. **Document**\n4. **Graph**.",
            "hint": "K – C – D – G.",
            "ref": ref("it3120-mat-012", 39), "tags": ["nosql", "database"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Trong O-R Mapping, khi nào liên kết **một–một** nên **gộp 1 bảng** vs **tách 2 bảng**?",
            "back": "- **`1` – `1` (thuần túy):** cách tốt nhất là **gộp thành 1 bảng** (tránh JOIN thừa).\n- **`1` – `0..1` (ánh xạ vào):** nên lập **2 bảng** (PK↔FK) để tránh nhiều giá trị `NULL`.",
            "hint": "Slide `l10` tr. 46!",
            "ref": ref("it3120-mat-012", 46), "tags": ["or-mapping", "one-to-one"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Quy tắc ánh xạ liên kết **`1–n`** (một–nhiều) và **`n–n`** (nhiều–nhiều) sang RDBMS?",
            "back": "- **`1–n`:** 2 bảng; **PK của bảng đầu Một** thành **FK trong bảng đầu Nhiều**.\n- **`n–n`:** 2 bảng + **1 bảng giao (C)** chứa 2 FK trỏ tới 2 bảng (PK riêng hoặc khóa bội).",
            "hint": "Một → sang làm khóa ngoại ở Nhiều.",
            "ref": ref("it3120-mat-012", 47), "tags": ["or-mapping"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "Ánh xạ **Composition (`◆`)** khác **Aggregation (`◇`)** thế nào trong RDBMS?",
            "back": "- **Composition:** nếu `1–1` nên gộp **1 bảng**; nếu tách 2 bảng phải cài **xóa lan truyền (`ON DELETE CASCADE`)**.\n- **Aggregation:** nên tách **2 bảng riêng** vì đối tượng bộ phận tồn tại độc lập.",
            "hint": "Ràng buộc hủy theo toàn thể!",
            "ref": ref("it3120-mat-012", 48), "tags": ["or-mapping", "composition"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Cách ánh xạ **liên kết đệ quy** (một lớp liên kết với chính nó, vd `NhânViên` quản lý `NhânViên`) sang bảng RDBMS?",
            "back": "Thêm **1 cột khóa ngoại (FK)** trong chính bảng đó, lưu giá trị khóa chính (PK) của bản ghi liên kết (vd `maQuanLy → maNV`).",
            "hint": "Self-referencing foreign key.",
            "ref": ref("it3120-mat-012", 48), "tags": ["or-mapping", "recursive"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONFUSABLE", "diff": "STANDARD",
            "front": "So sánh **3 chiến lược ánh xạ kế thừa** sang CSDL quan hệ (`l10` tr. 49–50).",
            "back": "1. **Class Table (1 bảng/mỗi lớp):** $1+k$ bảng, sạch `NULL`, dễ thêm lớp con, nhưng **tốn `JOIN`** (OID chung / View).\n2. **Single Table (1 bảng duy nhất):** nhanh, không `JOIN`, nhưng **nhiều cột `NULL`**, hợp khi lớp con ít thuộc tính.\n3. **Concrete Table (1 bảng/mỗi lớp con):** $k$ bảng, lặp cột cha (hạ chuẩn), hợp khi lớp cha ít thuộc tính; sửa cha phải sửa mọi bảng con.",
            "hint": "$1+k$ bảng vs $1$ bảng vs $k$ bảng.",
            "ref": ref("it3120-mat-012", 49), "tags": ["or-mapping", "inheritance"],
        },
        {
            "ch": "10", "tp": "it3120-tp-or-mapping", "kind": "CONCEPT", "diff": "FOUNDATION",
            "front": "Tại sao **không** nên ánh xạ máy móc *1 lớp = 1 bảng* khi thiết kế CSDL quan hệ?",
            "back": "Vì 3 nhược điểm (`l10` tr. 43–45):\n1. **Quá nhiều bảng** → quá nhiều phép **`JOIN`** làm chậm truy vấn.\n2. **Thiếu bảng** cho liên kết nhiều–nhiều (`n–n`).\n3. **Mất khả năng thừa kế** (RDBMS không hỗ trợ trực tiếp).",
            "hint": "JOIN, n-n và kế thừa.",
            "ref": ref("it3120-mat-012", 43), "tags": ["or-mapping"],
        },
    ]

    seq_by_ch: dict[str, int] = {}
    cards: list[dict[str, Any]] = []
    for item in raw_cards:
        ch = item["ch"]
        seq_by_ch[ch] = seq_by_ch.get(ch, 0) + 1
        seq = seq_by_ch[ch]
        card: dict[str, Any] = {
            "id": f"it3120-fc-{ch}-{seq:03d}",
            "subjectId": "it3120",
            "chapterId": f"it3120-ch-{ch}",
            "topicId": item["tp"],
            "kind": item["kind"],
            "front": item["front"],
            "back": item["back"],
            "hint": item["hint"],
            "sourceRef": item["ref"],
            "tags": item["tags"],
            "difficulty": item["diff"],
        }
        if "figureRef" in item:
            card["figureRef"] = item["figureRef"]
        cards.append(card)

    assert len(cards) == 71 or len(cards) >= 60, f"Unexpected card count: {len(cards)}"
    return cards


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate IT3120 theory pack shards.")
    parser.add_argument(
        "--lessons-only",
        action="store_true",
        help="Write only public/packs/it3120/lessons.json without touching cheatsheets.json or flashcards.json.",
    )
    args = parser.parse_args()

    chapters = json.loads((PACK_DIR / "chapters.json").read_text(encoding="utf-8"))
    chapter_ids = {c["id"] for c in chapters}
    topic_to_chapter = {
        t["id"]: c["id"] for c in chapters for t in c["topics"]
    }

    lessons = build_lessons()
    cheatsheets = build_cheatsheets()
    flashcards = build_flashcards()

    # Cross-check lesson, topic, chapter IDs match chapters.json cleanly
    lesson_ids = {l["id"] for l in lessons}
    for c in chapters:
        for t in c["topics"]:
            for lid in t["lessonIds"]:
                assert lid in lesson_ids, f"Topic {t['id']} points to missing lesson {lid}"
    for l in lessons:
        assert l["chapterId"] in chapter_ids, f"Bad chapterId in {l['id']}"
        assert topic_to_chapter.get(l["topicId"]) == l["chapterId"], f"Bad topicId in {l['id']}"
    for fc in flashcards:
        assert fc["chapterId"] in chapter_ids, f"Bad chapterId in {fc['id']}"
        assert topic_to_chapter.get(fc["topicId"]) == fc["chapterId"], f"Bad topicId in {fc['id']}"

    # Cross-check selfCheckQuestionIds when questions.json exists (read-only)
    seen_self_check: set[str] = set()
    questions_path = PACK_DIR / "questions.json"
    questions_by_id: dict[str, dict[str, Any]] | None = None
    if questions_path.exists():
        questions_by_id = {
            q["id"]: q
            for q in json.loads(questions_path.read_text(encoding="utf-8"))
        }
    for l in lessons:
        sc_ids = l["selfCheckQuestionIds"]
        assert len(sc_ids) == 2, f"Expected 2 selfCheckQuestionIds in {l['id']}, got {len(sc_ids)}"
        for qid in sc_ids:
            assert qid not in seen_self_check, f"Duplicate selfCheckQuestionId {qid}"
            seen_self_check.add(qid)
            if questions_by_id is not None:
                assert qid in questions_by_id, f"Missing selfCheckQuestionId {qid} in questions.json"
                q_status = questions_by_id[qid].get("verificationStatus")
                assert q_status == "VERIFIED", (
                    f"selfCheckQuestionId {qid} in {l['id']} has status {q_status!r} != 'VERIFIED'"
                )
                q_ch = questions_by_id[qid].get("chapterId")
                assert q_ch == l["chapterId"], (
                    f"selfCheckQuestionId {qid} in {l['id']} has chapterId {q_ch!r} != {l['chapterId']!r}"
                )

    # Verify global uniqueness of figure IDs across lessons, cheatsheets, flashcards
    seen_fig_ids: set[str] = set()
    for l in lessons:
        for d in l["diagrams"]:
            assert d["id"] not in seen_fig_ids, f"Duplicate figure id {d['id']}"
            seen_fig_ids.add(d["id"])
    for cs in cheatsheets:
        for g in cs["groups"]:
            for e in g["entries"]:
                if "figureRef" in e:
                    fid = e["figureRef"]["id"]
                    assert fid not in seen_fig_ids, f"Duplicate figure id {fid}"
                    seen_fig_ids.add(fid)
    for fc in flashcards:
        if "figureRef" in fc:
            fid = fc["figureRef"]["id"]
            assert fid not in seen_fig_ids, f"Duplicate figure id {fid}"
            seen_fig_ids.add(fid)

    (PACK_DIR / "lessons.json").write_text(
        json.dumps(lessons, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lesson_figs = sum(len(l["diagrams"]) for l in lessons)
    if args.lessons_only:
        print(
            f"OK (--lessons-only): wrote {len(lessons)} lessons ({lesson_figs} figures, "
            f"{len(seen_self_check)} unique VERIFIED selfCheckQuestionIds)."
        )
        return

    (PACK_DIR / "cheatsheets.json").write_text(
        json.dumps(cheatsheets, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (PACK_DIR / "flashcards.json").write_text(
        json.dumps(flashcards, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    cs_entries = sum(len(g["entries"]) for cs in cheatsheets for g in cs["groups"])
    print(
        f"OK: wrote {len(lessons)} lessons ({lesson_figs} figures, "
        f"{len(seen_self_check)} unique VERIFIED selfCheckQuestionIds), "
        f"{len(cheatsheets)} cheatsheets ({cs_entries} entries), "
        f"{len(flashcards)} flashcards ({len(seen_fig_ids)} unique figure refs)."
    )


if __name__ == "__main__":
    main()
