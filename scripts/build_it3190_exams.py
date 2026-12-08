#!/opt/anaconda3/bin/python3
"""Build verified IT3190 exam & question pack shards under public/packs/it3190/.

Generates (STRICT FILE OWNERSHIP):
  - public/packs/it3190/contexts.json
  - public/packs/it3190/questions.json
  - public/packs/it3190/exams.json
  - public/packs/it3190/manifest.json  (synced with existing chapters/lessons/cheatsheets/flashcards/materials)

Does NOT modify chapters.json, lessons.json, cheatsheets.json, flashcards.json, or materials.json.
All LaTeX uses Python raw strings so zero ASCII control escapes (\b, \f, \t) leak into JSON.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PACK_DIR = Path("public/packs/it3190")
PUBLIC_DIR = Path("public")
VERIFIED_AT = "2026-12-09"
VERIFIED_BY = "it3190-questions"

# Exact canonical topic -> (chapterId, lessonId) map matching public/packs/it3190/chapters.json
TOPIC_META: dict[str, tuple[str, str]] = {
    "it3190-tp-ml-overview": ("it3190-ch-01", "it3190-les-01-ml-intro-overfitting"),
    "it3190-tp-kdd-data-mining": ("it3190-ch-01", "it3190-les-02-kdd-data-mining"),
    "it3190-tp-data-cleaning": ("it3190-ch-02", "it3190-les-03-data-preprocessing"),
    "it3190-tp-dim-reduction-discretization": ("it3190-ch-02", "it3190-les-03-data-preprocessing"),
    "it3190-tp-ols-regression": ("it3190-ch-03", "it3190-les-04-linear-regression-regularization"),
    "it3190-tp-ridge-lasso": ("it3190-ch-03", "it3190-les-04-linear-regression-regularization"),
    "it3190-tp-kmeans": ("it3190-ch-04", "it3190-les-05-kmeans-clustering"),
    "it3190-tp-online-kmeans": ("it3190-ch-04", "it3190-les-05-kmeans-clustering"),
    "it3190-tp-validation-methods": ("it3190-ch-05", "it3190-les-06-model-assessment-metrics"),
    "it3190-tp-classification-metrics": ("it3190-ch-05", "it3190-les-06-model-assessment-metrics"),
    "it3190-tp-knn-algorithm": ("it3190-ch-06", "it3190-les-07-knn"),
    "it3190-tp-distance-scaling": ("it3190-ch-06", "it3190-les-07-knn"),
    "it3190-tp-decision-tree-id3": ("it3190-ch-07", "it3190-les-08-decision-trees-id3"),
    "it3190-tp-pruning-random-forest": ("it3190-ch-07", "it3190-les-09-random-forests-bagging"),
    "it3190-tp-probability-bayes": ("it3190-ch-08", "it3190-les-10-probabilistic-mle-map-nb"),
    "it3190-tp-mle-map-naive-bayes": ("it3190-ch-08", "it3190-les-10-probabilistic-mle-map-nb"),
    "it3190-tp-gmm-latent": ("it3190-ch-09", "it3190-les-11-em-algorithm-gmm"),
    "it3190-tp-em-algorithm": ("it3190-ch-09", "it3190-les-11-em-algorithm-gmm"),
    "it3190-tp-perceptron-activations": ("it3190-ch-10", "it3190-les-12-neural-networks-backprop"),
    "it3190-tp-mlp-backprop": ("it3190-ch-10", "it3190-les-12-neural-networks-backprop"),
    "it3190-tp-hard-soft-svm": ("it3190-ch-11", "it3190-les-13-svm-kernels"),
    "it3190-tp-nonlinear-kernels": ("it3190-ch-11", "it3190-les-13-svm-kernels"),
    "it3190-tp-support-confidence": ("it3190-ch-12", "it3190-les-14-association-rules-apriori"),
    "it3190-tp-apriori-cars": ("it3190-ch-12", "it3190-les-14-association-rules-apriori"),
}

# Verified clean figure records (all exist under public/figures/it3190/)
FIG_KNN_8ROWS = {
    "id": "it3190-fig-ck222-p08-01",
    "src": "/figures/it3190/it3190-fig-ck222-p08-01.png",
    "alt": "Bảng 8 điểm dữ liệu huấn luyện k-NN với hai thuộc tính x1, x2 và hai nhãn lớp c1, c2",
    "caption": "Bảng tập học k-NN 8 mẫu (trích bản ảnh sạch không dấu chọn sinh viên từ đề IT3191E 20222, trùng dữ liệu với CK 20211 Q18 và CK 20212 Q17/Q20).",
    "kind": "TABLE_IMAGE",
    "isDerivative": False,
    "sourceRef": {"materialId": "it3190-mat-018", "pdfPage": 8, "originalQuestionNumber": "Q24 (#b9aede)", "evidenceType": "EXAM_PAPER"},
    "hasOriginalAnswerMarkings": False,
    "width": 274,
    "height": 420,
}

FIG_APRIORI_CK211 = {
    "id": "it3190-fig-ck211-p06-01",
    "src": "/figures/it3190/it3190-fig-ck211-p06-01.png",
    "alt": "Bảng 6 tập mục kích thước 2 (2-itemsets) và support count trong câu 33 đề CK 20211",
    "caption": "Ảnh Moodle gốc chưa có dấu đánh dấu của câu 33 đề CK 20211: các 2-itemsets {i1,i2}=6, {i1,i3}=7, {i1,i4}=4, {i2,i3}=6, {i2,i4}=9, {i3,i4}=6.",
    "kind": "TABLE_IMAGE",
    "isDerivative": False,
    "sourceRef": {"materialId": "it3190-mat-015", "pdfPage": 6, "originalQuestionNumber": "Câu 33", "evidenceType": "EXAM_PAPER"},
    "hasOriginalAnswerMarkings": False,
    "width": 1100,
    "height": 388,
}

FIG_ID3_BUY = {
    "id": "it3190-fig-ck242-p10-01",
    "src": "/figures/it3190/it3190-fig-ck242-p10-01.png",
    "alt": "Bảng 10 dòng dữ liệu huấn luyện Age, Income và nhãn Buy a computer cho thuật toán ID3",
    "caption": "Bảng dữ liệu gốc phân loại mua máy tính (Age, Income -> Buy a computer, 10 mẫu) từ đề CK 20242 (sắc nét hơn ảnh chụp CK 20221 p.16).",
    "kind": "TABLE_IMAGE",
    "isDerivative": False,
    "sourceRef": {"materialId": "it3190-mat-019", "pdfPage": 10, "originalQuestionNumber": "Q28 (#5a8cf7)", "evidenceType": "EXAM_PAPER"},
    "hasOriginalAnswerMarkings": False,
    "width": 619,
    "height": 510,
}

FIG_CM_BUY = {
    "id": "it3190-fig-gk261-p11-01",
    "src": "/figures/it3190/it3190-fig-gk261-p11-01.png",
    "alt": "Ma trận nhầm lẫn 2x2 bài toán Buy_computer trên 10000 mẫu: TP=6954, FN=46, FP=412, TN=2588",
    "caption": "Ma trận nhầm lẫn gốc không có dấu đánh dấu (10.000 mẫu, Buy_computer = yes/no), trùng số liệu giữa CK 20221 Q22 và GK 20261 Q28.",
    "kind": "TABLE_IMAGE",
    "isDerivative": False,
    "sourceRef": {"materialId": "it3190-mat-020", "pdfPage": 11, "originalQuestionNumber": "Câu 28", "evidenceType": "EXAM_PAPER"},
    "hasOriginalAnswerMarkings": False,
    "width": 569,
    "height": 140,
}

FIG_TX6_CK222 = {
    "id": "it3190-fig-ck222-p14-01",
    "src": "/figures/it3190/it3190-fig-ck222-p14-01.png",
    "alt": "Bảng 6 giao dịch T1 đến T6 cho bài toán khai phá luật kết hợp trong đề IT3191E 20222",
    "caption": "Bảng 6 giao dịch gốc trích từ trang 14 đề IT3191E 20222 (T1:{A,B,E}, T2:{A,B}, T3:{A,B,D}, T4:{A,C}, T5:{C,D}, T6:{A,D,E}).",
    "kind": "TABLE_IMAGE",
    "isDerivative": False,
    "sourceRef": {"materialId": "it3190-mat-018", "pdfPage": 14, "originalQuestionNumber": "Q45 (#352277)", "evidenceType": "EXAM_PAPER"},
    "hasOriginalAnswerMarkings": False,
    "width": 227,
    "height": 147,
}

TABLE_KNN_8ROWS = {
    "title": "Tập huấn luyện k-NN (8 mẫu, 2 chiều)",
    "headers": ["x1", "x2", "Class"],
    "rows": [
        [-1, 1, "c2"],
        [0, 1, "c1"],
        [0, 2, "c2"],
        [1, -1, "c2"],
        [1, 0, "c1"],
        [1, 2, "c1"],
        [2, 2, "c2"],
        [2, 3, "c1"],
    ],
}

TABLE_TX6 = {
    "title": "Tập 6 giao dịch (T1–T6)",
    "headers": ["Transaction ID", "Bought items"],
    "rows": [
        ["T1", "{A, B, E}"],
        ["T2", "{A, B}"],
        ["T3", "{A, B, D}"],
        ["T4", "{A, C}"],
        ["T5", "{C, D}"],
        ["T6", "{A, D, E}"],
    ],
}

TABLE_OLS_4PTS = {
    "title": "Tập dữ liệu hồi quy 1 chiều (4 điểm)",
    "headers": ["Mẫu i", "x_i", "y_i"],
    "rows": [[1, 3, 4], [2, 4, 3], [3, 1, 2], [4, 5, 1]],
}

CONTEXTS: list[dict[str, Any]] = [
    {
        "id": "it3190-ctx-knn-8rows",
        "subjectId": "it3190",
        "title": "Tập học 2D (8 mẫu) cho bài toán k-NN với khoảng cách Euclid",
        "body": r"Xét tập huấn luyện gồm $8$ điểm dữ liệu trong không gian $\mathbb{R}^2$, trong đó $x_1, x_2$ là hai thuộc tính đầu vào kiểu số thực và $c_1, c_2$ là hai nhãn lớp. Bảng dữ liệu này xuất hiện lặp lại trong các đề CK 20211 (Q18, $k=7$), CK 20212 (Q17 với $k=3$; Q20 với $k=7$) và IT3191E CK 20222 (Q24, $k=7$).",
        "tableData": TABLE_KNN_8ROWS,
        "figureRefs": [FIG_KNN_8ROWS],
        "sourceRefs": [
            {"materialId": "it3190-mat-015", "pdfPage": 3, "originalQuestionNumber": "Câu 18", "evidenceType": "EXAM_PAPER"},
            {"materialId": "it3190-mat-016", "pdfPage": 6, "originalQuestionNumber": "Câu 17", "evidenceType": "EXAM_PAPER"},
            {"materialId": "it3190-mat-018", "pdfPage": 8, "originalQuestionNumber": "Q24 (#b9aede)", "evidenceType": "EXAM_PAPER"},
        ],
    },
    {
        "id": "it3190-ctx-tx6-apriori",
        "subjectId": "it3190",
        "title": "Cơ sở dữ liệu 6 giao dịch (T1–T6) — IT3191E 20222",
        "body": r"Cơ sở dữ liệu giỏ hàng gồm $6$ giao dịch $\mathcal{T} = \{T_1, T_2, T_3, T_4, T_5, T_6\}$ trên tập mục $I = \{A, B, C, D, E\}$, trích từ trang 14 đề IT3191E học kỳ 20222.",
        "tableData": TABLE_TX6,
        "figureRefs": [FIG_TX6_CK222],
        "sourceRefs": [
            {"materialId": "it3190-mat-018", "pdfPage": 14, "originalQuestionNumber": "Q45 (#352277)", "evidenceType": "EXAM_PAPER"},
        ],
    },
    {
        "id": "it3190-ctx-ols-4pts",
        "subjectId": "it3190",
        "title": "Tập dữ liệu hồi quy 4 điểm D = {(3,4), (4,3), (1,2), (5,1)}",
        "body": r"Tập huấn luyện 1 chiều $D = \{(3, 4), (4, 3), (1, 2), (5, 1)\}$ với hàm dự đoán tuyến tính bậc 1 $f(x) = w_0 + w_1 x$ (ký hiệu $f(x) = mx + n$ trong đề gốc GK 20261). Theo quy ước slide `L3` (tr. 15), hàm mục tiêu Ridge cộng phạt $\lambda (w_0^2 + w_1^2)$ trên toàn bộ vector tham số $\mathbf{w} = (w_0, w_1)^T$.",
        "tableData": TABLE_OLS_4PTS,
        "figureRefs": [],
        "sourceRefs": [
            {"materialId": "it3190-mat-020", "pdfPage": 9, "originalQuestionNumber": "Câu 24", "evidenceType": "EXAM_PAPER"},
            {"materialId": "it3190-mat-020", "pdfPage": 13, "originalQuestionNumber": "Câu 34", "evidenceType": "EXAM_PAPER"},
        ],
    },
]

LABELS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def sr_exam(mat: str, page: int, qnum: str) -> dict[str, Any]:
    return {"materialId": mat, "pdfPage": page, "originalQuestionNumber": qnum, "evidenceType": "EXAM_PAPER"}


def sr_slide(mat: str, page: int, section: str | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {"materialId": mat, "pdfPage": page, "evidenceType": "SLIDE"}
    if section:
        d["section"] = section
    return d


def make_q(
    qid: str,
    topic: str,
    qtype: str,
    stem: str,
    opts: list[tuple[str, str]],  # [(text, explanation), ...]
    correct_idx: list[int],
    status: str,
    basis: str,
    vnotes: str,
    summary: str,
    reasoning: str,
    hints: tuple[tuple[str, str], tuple[str, str], tuple[str, str]],
    difficulty: str,
    source_type: str,
    source_refs: list[dict[str, Any]],
    tags: list[str],
    *,
    calc_steps: list[str] | None = None,
    pitfalls: list[str] | None = None,
    takeaway: str | None = None,
    script_verified: bool = False,
    competing: list[dict[str, Any]] | None = None,
    disable_shuffle: bool | None = None,
    figures: list[dict[str, Any]] | None = None,
    table_data: dict[str, Any] | None = None,
    shared_ctx: str | None = None,
) -> dict[str, Any]:
    assert topic in TOPIC_META, f"Unknown topicId: {topic}"
    ch_id, les_id = TOPIC_META[topic]
    options = []
    opt_expls = {}
    for i, (otext, oexp) in enumerate(opts):
        if qtype == "true_false" and len(opts) == 2:
            oid = "opt-true" if i == 0 else "opt-false"
        else:
            oid = f"opt-{LABELS[i].lower()}"
        options.append({"id": oid, "label": LABELS[i], "text": otext})
        opt_expls[oid] = oexp
    correct_ids = [options[i]["id"] for i in correct_idx]
    prov: dict[str, Any] = {
        "basis": basis,
        "verifiedBy": VERIFIED_BY,
        "verifiedAt": VERIFIED_AT,
        "verificationNotes": vnotes,
    }
    if source_refs:
        prov["primarySource"] = source_refs[-1] if source_refs[-1]["evidenceType"] == "SLIDE" else source_refs[0]
    if script_verified:
        prov["scriptVerified"] = True
    if competing is not None:
        prov["competingAnswers"] = competing

    expl: dict[str, Any] = {"summary": summary, "correctReasoning": reasoning}
    if calc_steps:
        expl["calculationSteps"] = calc_steps
    if pitfalls:
        expl["commonPitfalls"] = pitfalls
    if takeaway:
        expl["keyTakeaway"] = takeaway

    rec: dict[str, Any] = {
        "id": qid,
        "subjectId": "it3190",
        "chapterId": ch_id,
        "topicId": topic,
        "questionType": qtype,
        "stem": re.sub(r"\\n(?![a-zA-Z])", "\n", stem),
        "options": options,
        "correctOptionIds": correct_ids,
        "verificationStatus": status,
        "answerProvenance": prov,
        "explanation": expl,
        "optionExplanations": opt_expls,
        "hints": [
            {"level": 1, "title": hints[0][0], "content": hints[0][1]},
            {"level": 2, "title": hints[1][0], "content": hints[1][1]},
            {"level": 3, "title": hints[2][0], "content": hints[2][1]},
        ],
        "difficulty": difficulty,
        "sourceType": source_type,
        "sourceRefs": source_refs,
        "relatedLessonIds": [les_id],
        "figureRefs": figures if figures is not None else [],
        "originalExamRefs": [],  # populated automatically from EXAMS_SPEC
        "tags": tags,
        "contentVersion": "1.0.0",
        "answerContractVersion": 1,
    }
    if shared_ctx:
        rec["sharedContextId"] = shared_ctx
    if table_data:
        rec["tableData"] = table_data
    if disable_shuffle is True or qtype == "true_false":
        rec["disableOptionShuffle"] = True
    return rec


QUESTIONS: list[dict[str, Any]] = []

# ===========================================================================
# BATCH 1: CK 20211 (it3190-mat-015) — Q2 through Q23 (22 canonical Qs)
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck211-002", "it3190-tp-kmeans", "single_choice",
        r"Cho tập dữ liệu gồm các điểm dữ liệu sau: $A = (0; 2)$, $B = (0; 1)$ và $C = (1; 0)$. Thuật toán K-means (với khoảng cách Euclid) với $k = 2$ cụm và tâm cụm được khởi tạo tại $A$ và $B$. Khi hội tụ, hai tâm cụm sẽ là gì?",
        [
            (r"$A$ và $C$", r"Sai: $C$ chỉ là một điểm đơn lẻ khi $B$ nhập vào cụm của $A$, nhưng ở vòng 1 thì $d(B, m_2)=0 < d(B, m_1)=1$ và $d(C, m_2)=\sqrt{2} < d(C, m_1)=\sqrt{5}$, nên $B$ và $C$ ở cùng cụm $C_2$."),
            (r"$A$ và trung điểm $BC$", r"Đúng: Sau vòng 1, $C_1 = \{A\} \Rightarrow m_1 = (0;2)$ và $C_2 = \{B, C\} \Rightarrow m_2 = (0.5; 0.5)$. Sang vòng 2 không có điểm nào đổi cụm nên thuật toán hội tụ."),
            (r"$C$ và trung điểm $AB$", r"Sai: Đây là nghiệm khi khởi tạo khác (ví dụ $m_1=A, m_2=C$). Chú ý SSE của $\{A,B\},\{C\}$ là $0.5$ nhỏ hơn $1.0$ của $\{A\},\{B,C\}$ — minh họa K-means có thể hội tụ vào cực tiểu địa phương!"),
            (r"$A$ và $B$", r"Sai: $A$ và $B$ chỉ là hai tâm cụm khởi tạo ban đầu; ngay sau vòng 1, tâm $m_2$ phải dịch chuyển về trung bình cộng của $B$ và $C$."),
        ],
        [1], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng từng vòng lặp bằng Python (`math-verification.py: kmeans-abc-init-ab`, `scriptVerified=true`). Lặp lại y hệt trong IT3191E CK 20222 Q40 (`#8d15ad`) và CK 20242 Q39 (`#f03cfa`).",
        r"Với khởi tạo tại $A=(0;2)$ và $B=(0;1)$, K-means hội tụ sau 2 vòng lặp tại hai tâm $m_1 = A = (0;2)$ và $m_2 = \text{trung điểm}(BC) = (0.5; 0.5)$.",
        r"Ở mỗi vòng lặp K-means gồm 2 bước: (1) gán từng điểm vào tâm gần nhất theo khoảng cách Euclid $d(p,q)=\sqrt{(p_1-q_1)^2+(p_2-q_2)^2}$; (2) cập nhật lại mỗi tâm bằng trung bình cộng tọa độ các điểm trong cụm.",
        (
            ("Nhớ 2 bước của K-means", r"Mỗi vòng lặp gồm bước gán cụm (Assignment) theo khoảng cách Euclid và bước cập nhật tâm cụm (Update) bằng trung bình cộng."),
            ("Tính khoảng cách vòng 1", r"Với $m_1 = A = (0;2)$ và $m_2 = B = (0;1)$, hãy so sánh $d(C, A)$ và $d(C, B)$ để xem $C=(1;0)$ thuộc cụm nào."),
            ("Kiểm tra hội tụ vòng 2", r"Sau khi cập nhật $m_2 = (\frac{0+1}{2}; \frac{1+0}{2}) = (0.5; 0.5)$, tính $d(B, m_1)=1$ và $d(B, m_2)=\sqrt{0.5} \approx 0.707$ để kiểm tra $B$ có đổi cụm không."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 2"),
            sr_exam("it3190-mat-018", 12, "Q40 (#8d15ad)"),
            sr_exam("it3190-mat-019", 13, "Q39 (#f03cfa)"),
            sr_slide("it3190-mat-009", 10, "K-means algorithm"),
        ],
        ["k-means", "clustering", "hand-calculation", "euclidean", "multi-exam"],
        calc_steps=[
            r"Khởi tạo: $m_1^{(0)} = A = (0; 2)$, $m_2^{(0)} = B = (0; 1)$.",
            r"Vòng 1 — Gán cụm: $d(A,m_1)=0 < 1 \Rightarrow A\in C_1$; $d(B,m_2)=0 < 1 \Rightarrow B\in C_2$; $d(C,m_1)=\sqrt{(1-0)^2+(0-2)^2}=\sqrt{5}\approx 2.236$ vs $d(C,m_2)=\sqrt{(1-0)^2+(0-1)^2}=\sqrt{2}\approx 1.414 \Rightarrow C\in C_2$.",
            r"Vòng 1 — Cập nhật tâm: $m_1^{(1)} = (0; 2) = A$; $m_2^{(1)} = \left(\frac{0+1}{2}; \frac{1+0}{2}\right) = (0.5; 0.5)$ (trung điểm $BC$).",
            r"Vòng 2 — Kiểm tra: $d(A, m_1)=0 < d(A, m_2)=\sqrt{2.5}\approx 1.581$; $d(B, m_2)=\sqrt{0.5}\approx 0.707 < d(B, m_1)=1$; $d(C, m_2)=\sqrt{0.5} < d(C, m_1)=\sqrt{5}$. Phân cụm giữ nguyên $\Rightarrow$ hội tụ ($\text{SSE} = 0 + 0.5 + 0.5 = 1.0$).",
        ],
        pitfalls=[
            r"Nhầm sang nghiệm tối ưu toàn cục $\{A,B\},\{C\}$ ($\text{SSE}=0.5$): K-means chỉ đảm bảo hội tụ tới cực tiểu địa phương phụ thuộc khởi tạo, không tự nhảy khỏi $\{A\},\{B,C\}$!",
        ],
        takeaway=r"Khi giải bài K-means bằng tay, luôn chạy đúng từng vòng từ tâm khởi tạo đã cho thay vì đoán cụm gần nhất bằng trực giác.",
        script_verified=True,
    ),

    make_q(
        "it3190-q-ck211-003", "it3190-tp-perceptron-activations", "single_choice",
        r"Trong mạng nơ-ron nhân tạo, đâu là lợi ích của hàm kích hoạt ReLU so với hàm kích hoạt Sigmoid?",
        [
            (r"ReLU cho phép tính toán lan truyền ngược gradient nhanh hơn", r"Đúng: $\text{ReLU}(z) = \max(0, z)$ chỉ cần phép so sánh và đạo hàm đơn giản ($1$ với $z>0$, $0$ với $z<0$), không phải tính hàm mũ $e^{-z}$ như Sigmoid và tránh bão hòa (vanishing gradient) ở miền dương."),
            (r"ReLU có thể sử dụng cho tầng đầu ra, trong khi hàm Sigmoid thì không thể", r"Sai: Sigmoid rất hay được dùng ở tầng đầu ra cho bài toán phân lớp nhị phân (đầu ra nằm trong $(0, 1)$)."),
            (r"ReLU cho phép mô hình học một đường quyết định phi tuyến", r"Sai: Đây không phải lợi thế riêng của ReLU so với Sigmoid, vì bản thân Sigmoid cũng là hàm phi tuyến cho phép học ranh giới phi tuyến."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Đối chiếu slide `L10-neural-network.pdf` (`it3190-mat-004`) tr. 11 (Sigmoid chứa $e^{-net}$, dễ bão hòa ở tr. 62) và tr. 13 (ReLU $\max(0, net)$ dễ tính toán, phổ biến nhất). Lặp lại ở CK 20221 p.5 (Q32).",
        r"Ưu điểm nổi bật của ReLU so với Sigmoid là tính toán và lan truyền ngược gradient nhanh, đơn giản hơn.",
        r"Hàm $\text{ReLU}(net) = \max(0, net)$ có đạo hàm bằng $1$ trên miền dương (không tính hàm mũ $e^{-x}$, không triệt tiêu gradient khi $net$ lớn), trong khi Sigmoid $\sigma(net)=\frac{1}{1+e^{-net}}$ tốn chi phí tính lũy thừa và đạo hàm tiến về $0$ ở hai đuôi.",
        (
            ("So sánh công thức", r"Viết công thức $\text{ReLU}(z)=\max(0,z)$ và $\sigma(z)=\frac{1}{1+e^{-z}}$ cùng đạo hàm của chúng."),
            ("Loại điểm chung", r"Đặc tính nào mà cả Sigmoid lẫn ReLU đều có (tức không phải ưu thế riêng của ReLU)?"),
            ("Chi phí đạo hàm", r"Trong Backpropagation, phép tính đạo hàm của $\max(0, z)$ so với $\sigma(z)(1-\sigma(z))$ khác nhau thế nào về tốc độ và bão hòa?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 3"),
            sr_exam("it3190-mat-017", 5, "Câu 32"),
            sr_slide("it3190-mat-004", 13, "ReLU activation"),
            sr_slide("it3190-mat-004", 11, "Sigmoid activation"),
        ],
        ["neural-network", "relu", "sigmoid", "activation", "multi-exam"],
        pitfalls=["Nhầm chọn tính phi tuyến — cả Sigmoid, Tanh và ReLU đều tạo tính phi tuyến cho MLP."],
        takeaway=r"ReLU: đơn giản, không hàm mũ, đạo hàm hằng $1$ với $z>0$ $\Rightarrow$ lan truyền ngược nhanh và giảm suy giảm gradient.",
    ),

    make_q(
        "it3190-q-ck211-004", "it3190-tp-decision-tree-id3", "single_choice",
        r"Cây quyết định (Decision Tree) ...",
        [
            (r"không phải là phương pháp học có giám sát và cũng không phải là phương pháp học không giám sát", r"Sai: Cây quyết định là một trong các mô hình học có giám sát kinh điển nhất."),
            (r"là một phương pháp học có giám sát và cũng là một phương pháp học không giám sát", r"Sai: Việc xây dựng cây quyết định (ID3, C4.5, cây hồi quy) đòi hỏi phải có nhãn lớp hoặc giá trị đầu ra $y_i$ để tính Entropy/Information Gain hoặc sai số dự đoán."),
            (r"là một phương pháp học có giám sát", r"Đúng: Tập huấn luyện phải có nhãn lớp (bài toán phân loại) hoặc giá trị mục tiêu (bài toán hồi quy) để chọn mốc chia tại mỗi nút."),
            (r"là một phương pháp học không giám sát", r"Sai: Học không giám sát (như K-means, Apriori) làm việc trên dữ liệu không có nhãn."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 13 (`ID3_alg(Training_Set, Class_Labels, Attributes)`) và tr. 36 (cây hồi quy dùng giá trị đầu ra) chứng minh cây quyết định là học có giám sát. Lặp lại ở CK 20221 (p.2 Q35 & p.29/30 Q27), IT3191E CK 20222 (Q29 `#a23c56`), GK 20261 (Q25).",
        r"Cây quyết định là một phương pháp học có giám sát (supervised learning).",
        r"Khi huấn luyện cây quyết định, mọi ví dụ trong tập học đều cần có nhãn lớp $y_i$ (để tính Entropy, Information Gain cho phân lớp) hoặc giá trị số thực $y_i$ (để tính giá trị trung bình tại lá cho hồi quy).",
        (
            ("Phân biệt hai nhóm học", r"Học có giám sát khác học không giám sát ở việc dữ liệu huấn luyện có nhãn đầu ra $y_i$ hay không."),
            ("Nhìn đầu vào của ID3", r"Để tính Entropy $H(S)$ ở mỗi nút của cây quyết định, ta cần biết thông tin gì của các mẫu?"),
            ("Kiểm tra khả năng không giám sát", r"Không có nhãn lớp thì có thể gán nhãn ở nút lá của cây quyết định chuẩn được không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 4"),
            sr_exam("it3190-mat-017", 2, "Câu 35"),
            sr_exam("it3190-mat-018", 9, "Q29 (#a23c56)"),
            sr_exam("it3190-mat-020", 10, "Câu 25"),
            sr_slide("it3190-mat-012", 13, "ID3 algorithm"),
        ],
        ["decision-tree", "supervised-learning", "multi-exam"],
        takeaway="Cây quyết định (phân lớp và hồi quy) là mô hình học có giám sát vì luôn cần nhãn/đầu ra $y$ khi chia nút.",
    ),

    make_q(
        "it3190-q-ck211-005", "it3190-tp-probability-bayes", "single_choice",
        r"Trong mô hình hóa xác suất, một biến quan sát được (observed variable) có thể biểu diễn điều gì?",
        [
            (r"Bất kể thứ gì", r"Sai: Các đại lượng ẩn không đo đạc trực tiếp được biểu diễn bằng biến ẩn (latent/hidden variable), không phải biến quan sát được."),
            (r"Một sự kiện mà không thể quan sát được", r"Sai: Đó là định nghĩa của biến ẩn (latent variable, ví dụ $z_i$ trong GMM)."),
            (r"Một sự kiện mà có thể quan sát được hoặc không", r"Sai: Biến quan sát được chỉ dùng cho các sự kiện/đặc trưng có thể ghi nhận/đo đạc được trong thực tế."),
            (r"Một sự kiện mà có thể quan sát được trong thực tế", r"Đúng: Trong mô hình xác suất, biến quan sát được ($x_i$) biểu diễn dữ kiện/sự kiện đo đạc được trong tập dữ liệu thực tế."),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 5, 9–10, 33 và `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 13 phân biệt rõ biến quan sát được $x$ (observed data) với biến ẩn $z$ (latent/hidden variable). Lặp lại ở CK 20221 (p.12/13 Q23 & p.19 Q13), CK 20242 (Q12 `#1364df`), GK 20261 (Q31).",
        r"Biến quan sát được biểu diễn một sự kiện hoặc đại lượng có thể quan sát/đo đạc được trong thực tế.",
        r"Trong các mô hình xác suất (như GMM hay mô hình đồ thị), biến ngẫu nhiên được tách làm biến quan sát được (observed, ghi nhận được trong dữ liệu $D$) và biến ẩn (latent/unobserved, cần suy diễn gián tiếp).",
        (
            ("Đọc đúng thuật ngữ", r"Phân biệt hai loại biến trong mô hình xác suất: *observed variable* (biến quan sát được) và *latent variable* (biến ẩn)."),
            ("Ví dụ trong GMM", r"Trong GMM, chiều cao đo được $x_i$ là biến quan sát được, còn chỉ số cụm $z_i$ không thấy trong dữ liệu là biến ẩn."),
            ("Loại phương án quá rộng", r"Tránh chọn phương án bao gồm cả sự kiện không quan sát được."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 5"),
            sr_exam("it3190-mat-017", 12, "Câu 23"),
            sr_exam("it3190-mat-019", 4, "Q12 (#1364df)"),
            sr_exam("it3190-mat-020", 12, "Câu 31"),
            sr_slide("it3190-mat-013", 33, "Observed vs latent variables"),
        ],
        ["probabilistic-model", "observed-variable", "multi-exam"],
        takeaway="Biến quan sát được ($x$) tương ứng sự kiện đo đạc được trong thực tế; đối lập với biến ẩn ($z$).",
    ),

    make_q(
        "it3190-q-ck211-006", "it3190-tp-decision-tree-id3", "single_choice",
        r"Hàm đánh giá nào để chọn thuộc tính kiểm tra trong cây quyết định là phù hợp nhất đối với các biến (thuộc tính) kiểu định danh có rất nhiều giá trị?",
        [
            (r"Entropy", r"Sai: Entropy $H(S)$ đo độ hỗn tạp của một tập mẫu chứ không tự điều chỉnh thiên lệch theo số lượng giá trị rẽ nhánh."),
            (r"Gain Ratio", r"Đúng: $\text{GainRatio}(S, A) = \frac{\text{Gain}(S, A)}{\text{SplitInformation}(S, A)}$ (dùng trong C4.5) chia Information Gain cho $\text{SplitInformation}$ để phạt thuộc tính có quá nhiều giá trị rời rạc (như `Date`, `ID`)."),
            (r"Information Gain", r"Sai: Slide `L8` tr. 34 chỉ rõ Information Gain có xu hướng thiên vị thuộc tính có nhiều giá trị (ví dụ `Date` cho `Gain` cực đại dù vô dụng khi tổng quát hóa)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 34 nêu trực tiếp xu hướng thiên vị thuộc tính nhiều giá trị của Information Gain (ví dụ thuộc tính `Date`) và đề xuất dùng Gain Ratio (C4.5) để khắc phục.",
        r"Gain Ratio khắc phục thiên lệch của Information Gain đối với thuộc tính định danh có nhiều giá trị.",
        r"Khi thuộc tính $A$ có rất nhiều giá trị riêng biệt (như mã sinh viên hoặc ngày tháng), việc chia theo $A$ tạo ra vô số tập con rất nhỏ gần như thuần nhất nên $\text{Gain}(S, A)$ rất lớn nhưng dễ quá khớp. Gain Ratio chuẩn hóa bằng cách chia cho $\text{SplitInformation}(S, A) = -\sum_{v} \frac{|S_v|}{|S|} \log_2 \frac{|S_v|}{|S|}$.",
        (
            ("Nhớ ví dụ thuộc tính Date", r"Trong slide ID3/C4.5, thuộc tính `Date` có quá nhiều giá trị khác nhau sẽ gây vấn đề gì khi dùng Information Gain?"),
            ("Cách phạt số nhánh lớn", r"Làm sao chuẩn hóa Information Gain để phạt thuộc tính tách tập dữ liệu thành quá nhiều tập con nhỏ?"),
            ("Tiêu chí của C4.5", r"Độ đo thay thế Information Gain trong C4.5 có công thức chia `Gain` cho `SplitInformation`."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 6"),
            sr_slide("it3190-mat-012", 34, "Gain Ratio vs Information Gain"),
        ],
        ["decision-tree", "gain-ratio", "information-gain", "c45"],
        pitfalls=["Chọn Information Gain do quen với ID3 cơ bản — quên rằng IG thiên vị mạnh thuộc tính nhiều giá trị."],
        takeaway=r"ID3 dùng Information Gain (thiên vị nhiều giá trị); C4.5 dùng $\text{GainRatio} = \frac{\text{Gain}}{\text{SplitInfo}}$ để khắc phục.",
    ),

    make_q(
        "it3190-q-ck211-007", "it3190-tp-kmeans", "single_choice",
        r"Cho trước tập dữ liệu không có nhãn gồm $N$ điểm dữ liệu $\{x_1, x_2, \dots, x_N\}$. Chúng ta chạy K-means với $50$ lần khởi tạo ngẫu nhiên tâm cụm khác nhau (luôn với cùng số lượng tâm cụm $K$) và thu được $50$ bộ tâm cụm khác nhau. Đâu là cách được gợi ý để chọn $1$ kết quả tốt nhất trong $50$ kết quả trên?",
        [
            (r"Chỉ có cách duy nhất để chọn là yêu cầu dữ liệu phải có nhãn $y_i$", r"Sai: K-means là học không giám sát, không có nhãn $y_i$; ta hoàn toàn đánh giá được chất lượng phân cụm nội tại qua hàm lỗi biến dạng (SSE/distortion)."),
            (r"Chọn kết quả mà $\frac{1}{N}\sum_{i=1}^{N} \|x_i - m_{c_i}\|^2$ đạt giá trị nhỏ nhất trong $50$ lần chạy, với $m_{c_i}$ là tâm cụm mà $x_i$ được gán vào", r"Đúng: Vì $K$ cố định giữa cả $50$ lần chạy, hàm mục tiêu K-means (lỗi bình phương trung bình tới tâm cụm) so sánh trực tiếp độ tốt của các cực tiểu địa phương; giá trị nhỏ nhất là nghiệm tốt nhất."),
            (r"Luôn chọn lần cuối cùng (thứ 50), vì lần này có khả năng đã hội tụ thành một giải pháp tốt", r"Sai: $50$ lần chạy là độc lập với các hạt nhân khởi tạo ngẫu nhiên khác nhau, lần thứ 50 không kế thừa kết quả của $49$ lần trước."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 14 (hàm lỗi phân cụm $\sum_{i=1}^k \sum_{x \in C_i} d(x, m_i)^2$) và tr. 22 (chạy K-means nhiều lần với các hạt nhân khởi tạo ngẫu nhiên để tránh cực tiểu địa phương xấu).",
        r"Với cùng số cụm $K$, chạy K-means nhiều lần và chọn bộ tâm cụm có tổng/trung bình bình phương khoảng cách tới tâm cụm (distortion/SSE) nhỏ nhất.",
        r"Do K-means chỉ hội tụ về cực tiểu địa phương phụ thuộc khởi tạo, kỹ thuật multi-start (chạy 50 lần độc lập) chọn nghiệm cực tiểu hóa hàm mục tiêu $J = \frac{1}{N}\sum_{i=1}^N \|x_i - m_{c_i}\|^2$.",
        (
            ("Tính chất của 50 lần chạy", r"Các lần khởi tạo ngẫu nhiên độc lập nhau — lần sau có học từ lần trước không?"),
            ("Bản chất không giám sát", r"K-means không cần nhãn $y_i$; nó tối ưu hóa một hàm mục tiêu cụ thể dựa trên khoảng cách."),
            ("So sánh với K cố định", r"Khi $K$ giữ nguyên, giá trị $\frac{1}{N}\sum_{i=1}^N \|x_i - m_{c_i}\|^2$ càng nhỏ hay càng lớn thì cụm càng gọn?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 1, "Câu 7"),
            sr_slide("it3190-mat-009", 14, "K-means error objective"),
            sr_slide("it3190-mat-009", 22, "Multiple random restarts"),
        ],
        ["k-means", "initialization", "sse", "local-optimum"],
        takeaway=r"Chỉ được so sánh SSE/distortion trực tiếp khi **cùng số cụm $K$** (vì tăng $K$ luôn làm giảm SSE).",
    ),

    make_q(
        "it3190-q-ck211-008", "it3190-tp-ml-overview", "single_choice",
        r"Hãy chọn phát biểu đúng về **Quá khớp (Overfitting)**.",
        [
            (r"Một hàm được gọi là bị quá khớp so với hàm khác nếu nó xấp xỉ kém chính xác hơn trên tập dữ liệu huấn luyện, nhưng chính xác hơn khi phán đoán các dữ liệu trong tương lai", r"Sai: Đây là chiều ngược lại — hàm tốt hơn trên dữ liệu mới là hàm tổng quát hóa tốt hơn (hàm kia mới bị quá khớp)."),
            (r"Một hàm được gọi là bị quá khớp so với hàm khác nếu nó xấp xỉ kém chính xác hơn trên tập dữ liệu huấn luyện và phán đoán các dữ liệu trong tương lai kém chính xác hơn", r"Sai: Đây là mô tả của **kém khớp (underfitting)**."),
            (r"Một hàm được gọi là bị quá khớp so với hàm khác nếu nó xấp xỉ chính xác hơn trên tập dữ liệu huấn luyện, nhưng kém chính xác hơn khi phán đoán các dữ liệu trong tương lai", r"Đúng: Khớp nguyên văn định nghĩa Mitchell trong slide `L1` tr. 33 (*more accurate in fitting known data, but less accurate in predicting unseen data*)."),
            (r"Tất cả các lựa chọn khác là sai", r"Sai: Đã có một phát biểu khớp chính xác định nghĩa kinh điển về quá khớp."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Nguyên văn slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 33: *'A learning algorithm is said to overfit relative to another one if it is more accurate in fitting known data, but less accurate in predicting unseen data.'* Lặp lại ở CK 20212 Q3, IT3191E CK 20222 Q1 (`#6fef7a`), CK 20242 Q37 (`#693a3f`).",
        r"Quá khớp xảy ra khi mô hình khớp tốt hơn trên tập huấn luyện nhưng dự đoán kém hơn trên dữ liệu chưa từng thấy.",
        r"Theo định nghĩa trong bài giảng `L1`, hàm $h$ bị overfitting so với $g$ nếu $\text{error}_{\text{train}}(h) < \text{error}_{\text{train}}(g)$ nhưng $\text{error}_{\text{test}}(h) > \text{error}_{\text{test}}(g)$ — tức $h$ học thuộc cả nhiễu của tập huấn luyện nên giảm khả năng tổng quát hóa.",
        (
            ("Hai thước đo cần so sánh", r"Định nghĩa quá khớp luôn đối chiếu độ chính xác trên **hai** tập: tập huấn luyện (known data) và dữ liệu tương lai (unseen data)."),
            ("Hiện tượng học vẹt", r"Một sinh viên học vẹt đề cũ sẽ làm điểm ra sao trên đề cũ (train) và đề thi thật mới (unseen)?"),
            ("Phân biệt với underfitting", r"Kém ở **cả hai** tập là underfitting; tốt ở train nhưng kém ở test là overfitting."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 8"),
            sr_exam("it3190-mat-016", 1, "Câu 3"),
            sr_exam("it3190-mat-018", 1, "Q1 (#6fef7a)"),
            sr_exam("it3190-mat-019", 13, "Q37 (#693a3f)"),
            sr_slide("it3190-mat-002", 33, "Overfitting definition"),
        ],
        ["overfitting", "generalization", "multi-exam"],
        disable_shuffle=True,
        takeaway="Overfitting = chính xác hơn trên train, kém chính xác hơn trên unseen data.",
    ),

    make_q(
        "it3190-q-ck211-009", "it3190-tp-ols-regression", "true_false",
        r"Phương pháp bình phương tối thiểu (OLS) chỉ có thể áp dụng được khi hàm hồi quy có độ lệch (slope/bias) dương?",
        [
            (r"Đúng (True)", r"Sai: Nghiệm OLS $\mathbf{w}^* = (A^T A)^{-1} A^T \mathbf{y}$ cho phép các hệ số $w_0, w_1, \dots, w_n$ nhận mọi giá trị thực (dương, âm hoặc bằng $0$)."),
            (r"Sai (False)", r"Đúng: OLS không hề ràng buộc dấu của hệ số góc (slope) hay hệ số tự do (bias $w_0$). Ngay ví dụ slide `L3` tr. 6 đã có $f(x) = -1.02 + 0.83x$ ($w_0 < 0$)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 6 ($f(x) = -1.02 + 0.83x$) và tr. 11 ($\mathbf{w}^* = (A^T A)^{-1} A^T \mathbf{y} \in \mathbb{R}^{n+1}$, chỉ yêu cầu $A^T A$ khả nghịch). Lặp lại ở IT3191E CK 20222 Q17 (`#f4bde8`) và CK 20242 Q38 (`#f720aa`).",
        r"Sai — OLS áp dụng được cho mọi giá trị thực (âm, dương hoặc 0) của cả slope và bias.",
        r"Điều kiện duy nhất của công thức nghiệm đóng OLS $\mathbf{w}^* = (A^T A)^{-1} A^T \mathbf{y}$ là ma trận $A^T A$ khả nghịch (không suy biến). Các thành phần của $\mathbf{w}^*$ thuộc $\mathbb{R}$, hoàn toàn có thể âm khi $x$ và $y$ tương quan nghịch hoặc đường thẳng cắt trục tung ở phần âm.",
        (
            ("Xem công thức OLS", r"Nhớ lại bài toán cực tiểu hóa $\text{RSS}(\mathbf{w}) = \sum_{i=1}^M (y_i - w_0 - \sum_{j=1}^n w_j x_{ij})^2$: có ràng buộc bất đẳng thức $w_j > 0$ không?"),
            ("Xét tương quan nghịch", r"Nếu $x$ tăng mà $y$ giảm (hệ số góc âm), hồi quy tuyến tính có khớp đường thẳng được không?"),
            ("Ví dụ trong slide L3", r"Slide L3 có ví dụ $f(x) = -1.02 + 0.83x$ với hệ số chặn âm — điều đó chứng tỏ mệnh đề đúng hay sai?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 9"),
            sr_exam("it3190-mat-018", 5, "Q17 (#f4bde8)"),
            sr_exam("it3190-mat-019", 13, "Q38 (#f720aa)"),
            sr_slide("it3190-mat-008", 11, "OLS closed-form solution"),
        ],
        ["linear-regression", "ols", "true-false", "multi-exam"],
        takeaway="OLS là bài toán tối ưu không ràng buộc trên $\\mathbb{R}^{n+1}$ — chỉ cần $A^T A$ khả nghịch, không ràng buộc dấu của $w_j$.",
    ),

    make_q(
        "it3190-q-ck211-010", "it3190-tp-hard-soft-svm", "multiple_choice",
        r"Những phát biểu nào sau đây là **SAI** khi huấn luyện bộ phân loại SVM tuyến tính từ một tập huấn luyện kích thước $m$?",
        [
            (r"Có thể không có vector hỗ trợ", r"SAI (chắc chắn chọn): Với bài toán 2 lớp không tầm thường, $\mathbf{w}^* = \sum_i \alpha_i y_i \mathbf{x}_i \ne \mathbf{0}$ và $\sum_i \alpha_i y_i = 0$ nên luôn tồn tại ít nhất $1$ vector hỗ trợ dương và $1$ vector hỗ trợ âm (tối thiểu $2$ SV)."),
            (r"Số lượng vector hỗ trợ phụ thuộc vào việc chọn hằng số phạt $C$", r"ĐÚNG (không chọn): Trong soft-margin SVM, $C$ nhỏ cho lề rộng hơn và thường nhiều điểm nằm trong/trên lề hơn (nhiều SV hơn); $C$ lớn giảm số điểm vi phạm lề."),
            (r"Số lượng vector hỗ trợ phụ thuộc vào $m$", r"Gây tranh cãi: Về mặt thống kê / soft-margin có nhiễu, số SV tăng theo $m$ (bị chặn trên bởi $m$, $O(m)$). Tuy nhiên theo góc nhìn hard-margin hình học (thêm điểm nằm ngoài lề không đổi SV), đáp án cộng đồng CK 20221 p.20 lại đánh dấu câu này là SAI."),
            (r"Bộ phân loại học được có thể đưa ra dự đoán sai cho tất cả tập dữ liệu huấn luyện", r"SAI (chắc chắn chọn): Không thể phân loại sai 100% tập học (với 2 lớp, nếu mọi mẫu bị sai thì đảo dấu siêu phẳng hoặc đặt $\mathbf{w}=\mathbf{0}$ chọn lớp đa số luôn cho lỗi nhỏ hơn hoặc bằng $50\%$)."),
            (r"Số lượng vector hỗ trợ độc lập với $m$", r"Gây tranh cãi: Trực tiếp phủ định phát biểu *'phụ thuộc vào $m$'*. Trong soft-margin có nhiễu/chồng lấn, số SV phụ thuộc vào $m$ (nên câu này SAI); trong tài liệu cộng đồng CK 20221 p.20, sinh viên không chọn câu này."),
        ],
        [], "CONFLICTING", "CONFLICTING_SOURCES",
        r"Đánh dấu CONFLICTING (không auto-grade): hai phương án 'phụ thuộc vào m' và 'độc lập với m' phủ định nhau, trong khi không có đáp án chính thức từ giảng viên. Hai câu 'không có SV' và 'sai toàn bộ tập học' chắc chắn SAI; còn giữa 'phụ thuộc m' và 'độc lập m' phụ thuộc cách hiểu hard-margin (thêm mẫu ngoài lề không đổi SV) vs soft-margin (số SV tỉ lệ thuận với m khi có nhiễu, bị chặn trên bởi m). Lặp lại ở CK 20221 p.20.",
        r"Câu hỏi có hai phương án đối lập về việc số vector hỗ trợ có phụ thuộc kích thước tập học $m$ hay không; không chấm điểm tự động.",
        r"Phân tích đối chiếu: (1) Hai phát biểu *'Có thể không có vector hỗ trợ'* và *'Dự đoán sai toàn bộ tập huấn luyện'* đều chắc chắn **SAI** theo bài toán đối ngẫu `L11` tr. 20–21, 32–34. (2) Phát biểu *'Số lượng SV phụ thuộc $C$'* chắc chắn **ĐÚNG**. (3) Giữa *'phụ thuộc vào $m$'* và *'độc lập với $m$'*: nếu hiểu chặt chẽ theo lý thuyết học (Steinwart 2003 / soft-margin với dữ liệu nhiễu), số SV tăng theo $m$ nên *'độc lập với $m$'* là SAI; ngược lại một số ghi chú sinh viên (CK 20221 p.20) dựa vào tính thưa (sparsity) của hard-margin nên chọn *'phụ thuộc vào $m$'* là SAI.",
        (
            ("Tìm hai câu chắc chắn sai trước", r"Kiểm tra công thức $\mathbf{w}^* = \sum_i \alpha_i y_i \mathbf{x}_i$ và điều kiện $\sum_i \alpha_i y_i = 0$: có thể mọi $\alpha_i = 0$ không?"),
            ("Kiểm tra vai trò của C", r"Trong soft-margin SVM, $0 \le \alpha_i \le C$ ảnh hưởng thế nào đến độ rộng lề và số điểm nằm trong lề?"),
            ("So sánh cặp mệnh đề đối lập", r"Chú ý hai phát biểu về $m$ mâu thuẫn nhau — thử xét trường hợp dữ liệu nhiễu chồng lấn (soft-margin) khi tăng gấp đôi $m$."),
        ),
        "ADVANCED", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 10"),
            sr_exam("it3190-mat-017", 20, "p.20"),
            sr_slide("it3190-mat-005", 34, "Sparsity of support vectors"),
        ],
        ["svm", "support-vectors", "conflicting", "multi-exam"],
        competing=[
            {
                "optionIds": ["opt-a", "opt-d", "opt-e"],
                "sourceLabel": "Phân tích toán học Soft-margin SVM & lý thuyết thống kê",
                "materialId": "it3190-mat-005",
                "pdfPage": 34,
                "rationale": "Số SV luôn <= m và trên dữ liệu có nhiễu/chồng lấn (tỷ lệ lỗi Bayes > 0), số SV tăng tuyến tính theo m nên 'độc lập với m' là phát biểu SAI (cùng với 'không có SV' và 'sai tất cả tập học').",
            },
            {
                "optionIds": ["opt-a", "opt-c", "opt-d"],
                "sourceLabel": "Dấu chọn bài làm sinh viên CK 20221 (tr. 20, chưa chấm)",
                "materialId": "it3190-mat-017",
                "pdfPage": 20,
                "rationale": "Nhấn mạnh tính thưa của SVM: siêu phẳng chỉ phụ thuộc các mẫu biên (SV), thêm mẫu ngoài lề vào m không thay đổi số SV, nên đánh dấu 'phụ thuộc vào m' là SAI.",
            },
        ],
        pitfalls=["Đọc sót từ khóa **SAI** trong câu hỏi chọn nhiều đáp án."],
        takeaway="SVM tuyến tính không tầm thường luôn có $\\ge 2$ vector hỗ trợ và số SV phụ thuộc vào $C$; quan hệ với $m$ phụ thuộc chế độ hard- vs soft-margin.",
    ),

    make_q(
        "it3190-q-ck211-011", "it3190-tp-hard-soft-svm", "multiple_choice",
        r"Với soft-margin SVM (ràng buộc $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) \ge 1 - \xi_i,\ \xi_i \ge 0$), những mẫu dữ liệu nào sẽ có giá trị biến nới lỏng $\xi_i \ne 0$ (tức $\xi_i > 0$)?",
        [
            (r"Tất cả các mẫu nằm trên siêu phẳng lề", r"Sai: Các mẫu nằm đúng trên siêu phẳng lề $H^+$ hoặc $H^-$ thỏa $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) = 1$, nên $\xi_i = 0$."),
            (r"Tất cả các mẫu nằm ngoài lề", r"Sai: Các mẫu nằm ngoài lề đúng phía thỏa $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) > 1$, nên $\xi_i = 0$ (và $\alpha_i = 0$)."),
            (r"Tất cả các mẫu bị sai lớp", r"Đúng: Mẫu bị phân lớp sai có $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) < 0 \Rightarrow \xi_i > 1 > 0$."),
            (r"Tất cả các mẫu nằm bên trong lề", r"Đúng: Mẫu nằm bên trong dải lề đúng phía (hoặc trên siêu phẳng $H_0$) có $0 \le y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) < 1 \Rightarrow 0 < \xi_i \le 1$."),
        ],
        [2, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 25–27: $\xi_i = \max(0, 1 - y_i(\mathbf{w}\cdot \mathbf{x}_i + b)) > 0 \iff y_i(\mathbf{w}\cdot \mathbf{x}_i + b) < 1$ (gồm mẫu bên trong lề $0 < \xi_i \le 1$ và mẫu bị sai lớp $\xi_i > 1$). Lặp lại ở CK 20221 p.40 (Q44) và CK 20242 Q16 (`#19863e`).",
        r"Các mẫu có $\xi_i > 0$ là tất cả các mẫu nằm bên trong lề ($0 < \xi_i \le 1$) và tất cả các mẫu bị phân loại sai lớp ($\xi_i > 1$).",
        r"Từ dạng tương đương Hinge loss $\xi_i = \max(0, 1 - y_i(\mathbf{w}\cdot \mathbf{x}_i + b))$, ta phân loại vị trí mọi mẫu $\mathbf{x}_i$: ngoài lề đúng phía ($\xi_i = 0$), trên siêu phẳng lề ($\xi_i = 0$, vẫn là SV với $0 \le \alpha_i \le C$), trong lề đúng phía ($0 < \xi_i < 1$), trên ranh giới $H_0$ ($\xi_i = 1$), và sai lớp ($\xi_i > 1$).",
        (
            ("Nhớ công thức Hinge loss", r"$\xi_i = \max\big(0,\, 1 - y_i(\mathbf{w}\cdot \mathbf{x}_i + b)\big)$ với $\xi_i \ge 0$."),
            ("Xét ranh giới = 1", r"Trên siêu phẳng lề $H^+, H^-$, giá trị $y_i(\mathbf{w}\cdot \mathbf{x}_i + b)$ bằng $1$, suy ra $\xi_i$ bằng bao nhiêu?"),
            ("Phân biệt 2 vùng vi phạm lề", r"Có hai loại mẫu thỏa $y_i(\mathbf{w}\cdot \mathbf{x}_i + b) < 1$: loại đúng phía nhưng lấn vào trong lề ($0 < \xi_i \le 1$) và loại sang hẳn phía sai ($\xi_i > 1$)."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 11"),
            sr_exam("it3190-mat-017", 40, "Câu 44"),
            sr_exam("it3190-mat-019", 6, "Q16 (#19863e)"),
            sr_slide("it3190-mat-005", 25, "Soft-margin slack variables"),
            sr_slide("it3190-mat-005", 27, "Hinge loss equivalence"),
        ],
        ["svm", "soft-margin", "slack-variable", "multi-exam"],
        pitfalls=["Nhầm giữa điều kiện vector hỗ trợ ($\\alpha_i > 0$, gồm cả mẫu trên lề) với điều kiện $\\xi_i > 0$ (KHÔNG gồm mẫu trên lề!)."],
        takeaway=r"Ngoài lề / trên lề: $\xi_i = 0$; trong lề: $0 < \xi_i \le 1$; sai lớp: $\xi_i > 1$.",
    ),

    make_q(
        "it3190-q-ck211-012", "it3190-tp-ols-regression", "single_choice",
        r"Trong hồi quy tuyến tính, ta thường muốn tìm một hàm $f(\mathbf{x}; \mathbf{w}) = w_0 + w_1 x_1 + \dots + w_n x_n$ từ không gian hàm $F$, trong đó $\mathbf{w} = (w_0, w_1, \dots, w_n)$ thuộc một không gian tham số $W$. Ta có thể nói gì về $F$ và $W$?",
        [
            (r"Chúng có thể giao nhau", r"Sai: Một tập gồm các ánh xạ $\mathbb{R}^n \to \mathbb{R}$, tập kia gồm các vector số thực trong $\mathbb{R}^{n+1}$ — khác loại đối tượng nên không xét giao nhau như hai tập con cùng không gian."),
            (r"Chúng không giao nhau", r"Chưa chuẩn theo ngữ cảnh câu hỏi gốc (bản tiếng Anh IT3191E 20222 diễn đạt đáp án chuẩn là *'It is inappropriate to say that they are overlapping or disjoint'*)."),
            (r"Chúng là một", r"Sai: Tuy có song ánh $\mathbf{w} \mapsto f(\cdot; \mathbf{w})$ (đẳng cấu không gian vector), không gian hàm $F$ và không gian tham số $W = \mathbb{R}^{n+1}$ không phải là cùng một tập hợp. (Trong CK 20212 Q9, sinh viên chọn đáp án này và bị đánh dấu X)."),
            (r"Ta không thể nói chúng giao nhau hay không giao nhau", r"Hợp lý nhất (tạm tính): $F$ là tập các hàm số còn $W = \mathbb{R}^{n+1}$ là tập các bộ tham số số thực; bản tiếng Anh IT3191E CK 20222 (`#4193c1`) viết rõ *'It is inappropriate to say that they are overlapping or disjoint'*."),
        ],
        [3], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL vì slide `L3` tr. 9–11 chỉ ký hiệu không gian hàm $H$ và vector tham số $w$, không ghi nguyên văn câu khẳng định về quan hệ giao nhau. Tuy nhiên đối chiếu bản tiếng Anh gốc IT3191E 20222 Q18 (`#4193c1`: 'It is inappropriate to say that they are overlapping or disjoint') và dấu X trên 'Chúng là một' ở CK 20212 Q9 xác nhận mạnh phương án này. Lặp lại 4 học kỳ (20211 Q12, 20212 Q9, 20222 Q18, 20242 Q35).",
        r"$F$ (không gian hàm) và $W$ (không gian tham số) là hai loại đối tượng khác nhau (tuy tương ứng 1-1), nên không thích hợp để nói chúng giao nhau hay không giao nhau.",
        r"Mỗi vector $\mathbf{w} \in W = \mathbb{R}^{n+1}$ xác định duy nhất một hàm tuyến tính $f(\cdot;\mathbf{w}) \in F$ (song ánh/đẳng cấu), giúp chuyển bài toán tìm hàm $f^* \in F$ thành bài toán tìm vector $\mathbf{w}^* \in W$ (`L3` tr. 11). Tuy nhiên về bản chất tập hợp, một bên là hàm số và một bên là vector tham số — khác kiểu đối tượng nên câu trả lời phù hợp nhất là không thể nói chúng giao nhau hay không giao nhau.",
        (
            ("Phân biệt kiểu phần tử", r"Một phần tử của $F$ là gì (hàm số hay vector)? Một phần tử của $W$ là gì?"),
            ("Song ánh ≠ đồng nhất", r"Hai tập có tương ứng 1-1 (mỗi $\mathbf{w}$ ứng với 1 hàm $f_{\mathbf{w}}$) có đồng nghĩa chúng là một tập duy nhất không?"),
            ("So sánh hai đối tượng khác kiểu", r"Có hợp lý không khi hỏi một tập hợp các *hàm số* và một tập hợp các *bộ số thực* có 'giao nhau' hay không?"),
        ),
        "ADVANCED", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 12"),
            sr_exam("it3190-mat-016", 3, "Câu 9"),
            sr_exam("it3190-mat-018", 6, "Q18 (#4193c1)"),
            sr_exam("it3190-mat-019", 12, "Q35 (#c9c54f)"),
            sr_slide("it3190-mat-008", 11, "Function space vs parameter vector"),
        ],
        ["linear-regression", "hypothesis-space", "parameter-space", "multi-exam"],
        pitfalls=["Nhầm chọn 'Chúng là một' vì thấy công thức OLS viết tương đương $\\arg\\min_{f\\in H} \\iff \\arg\\min_{\\mathbf{w}}$."],
        takeaway="Bài toán học tìm hàm $f^* \\in F$ được tham số hóa thành tìm vector $\\mathbf{w}^* \\in W$, nhưng $F$ và $W$ khác bản chất đối tượng.",
    ),

    make_q(
        "it3190-q-ck211-013", "it3190-tp-ols-regression", "single_choice",
        r"Mô hình hồi quy sau đây thuộc lớp nào? $f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n x_n$, trong đó $w_0, w_1, \dots, w_n$ là các hệ số hồi quy.",
        [
            (r"Mô hình tuyến tính", r"Đúng: $f(\mathbf{x})$ là tổ hợp tuyến tính của các hệ số tham số $w_0, w_1, \dots, w_n$ (và cả của $x_1, \dots, x_n$)."),
            (r"Mô hình phi tuyến", r"Sai: Không có phép biến đổi phi tuyến nào tác động lên các hệ số $w_j$ hay biến $x_j$."),
            (r"Mô hình phi tham số", r"Sai: Mô hình có số lượng tham số cố định là $n+1$ ($w_0, \dots, w_n$), không tăng theo số mẫu $M$ (đây là mô hình **có tham số** — parametric)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 5–7 định nghĩa trực tiếp hàm hồi quy tuyến tính $f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n x_n$. Lặp lại ở IT3191E CK 20222 Q16 (`#a9c1ae`), CK 20242 Q36 (`#7957b4`), GK 20261 Q33.",
        r"$f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n x_n$ là một mô hình tuyến tính (và có tham số).",
        r"Hàm $f(\mathbf{x})$ có dạng tuyến tính theo bộ tham số cố định $\mathbf{w} = (w_0, \dots, w_n) \in \mathbb{R}^{n+1}$, đúng với định nghĩa lớp mô hình hồi quy tuyến tính trong slide `L3`.",
        (
            ("Kiểm tra bậc của w và x", r"Các hệ số $w_0, w_1, \dots, w_n$ xuất hiện ở bậc mấy trong biểu thức?"),
            ("Phân biệt có tham số vs phi tham số", r"k-NN là phi tham số (lưu toàn bộ tập học); mô hình chỉ lưu $n+1$ hệ số $w_j$ là có tham số."),
            ("Gọi tên trực tiếp", r"Dạng $w_0 + \sum_{j=1}^n w_j x_j$ là phương trình chuẩn của lớp mô hình nào?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 2, "Câu 13"),
            sr_exam("it3190-mat-018", 5, "Q16 (#a9c1ae)"),
            sr_exam("it3190-mat-019", 12, "Q36 (#7957b4)"),
            sr_exam("it3190-mat-020", 13, "Câu 33"),
            sr_slide("it3190-mat-008", 7, "Linear regression model"),
        ],
        ["linear-regression", "parametric", "multi-exam"],
        takeaway="Mô hình hồi quy tuyến tính là mô hình tuyến tính theo bộ tham số $\\mathbf{w}$ (thậm chí ngay cả khi thay $x_j$ bằng đặc trưng cơ sở $\\phi_j(x)$).",
    ),

    make_q(
        "it3190-q-ck211-014", "it3190-tp-data-cleaning", "single_choice",
        r'Trong thống kê mô tả và tiền xử lý dữ liệu, định nghĩa **"mode"** (yếu vị / mốt) là gì?',
        [
            (r"Giá trị lặp lại nhiều nhất", r"Đúng: Mode là giá trị xuất hiện với tần suất cao nhất trong tập dữ liệu (rất hữu ích để điền giá trị thiếu cho thuộc tính định danh)."),
            (r"Giá trị trung bình", r"Sai: Đó là **mean** ($\bar{x} = \frac{1}{N}\sum x_i$)."),
            (r"Giá trị nằm ở giữa", r"Sai: Đó là **median** (trung vị) sau khi sắp xếp dữ liệu theo thứ tự."),
            (r"Độ phân tách (phân tán) dữ liệu", r"Sai: Độ phân tán được đo bằng phương sai (variance), độ lệch chuẩn (std) hoặc khoảng tứ phân vị (IQR)."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Định nghĩa chuẩn toán học/thống kê mô tả (mean = trung bình, median = trung vị, mode = yếu vị / giá trị có tần suất lớn nhất). Lặp lại ở CK 20212 Q21 và IT3191E CK 20222 Q8 (`#5255e8`).",
        r"Mode (mốt/yếu vị) là giá trị xuất hiện lặp lại nhiều lần nhất trong tập dữ liệu.",
        r"Ba thước đo xu hướng trung tâm cơ bản: **Mean** (trung bình cộng), **Median** (giá trị chính giữa sau khi sắp xếp), và **Mode** (giá trị có tần suất lớn nhất). Với thuộc tính định danh/rời rạc không cộng chia được, *mode* thường được dùng để điền giá trị bị thiếu.",
        (
            ("Phân biệt bộ ba M", r"Nhớ 3 thuật ngữ tiếng Anh: *mean*, *median*, và *mode*."),
            ("Loại trừ mean và median", r"*Mean* là trung bình cộng, *median* (middle) là giá trị ở giữa."),
            ("Gợi ý ghi nhớ", r"*Mo*de gắn với *Mo*st frequent — xuất hiện nhiều nhất."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 3, "Câu 14"),
            sr_exam("it3190-mat-016", 8, "Câu 21"),
            sr_exam("it3190-mat-018", 3, "Q8 (#5255e8)"),
            sr_slide("it3190-mat-007", 11, "Missing value imputation"),
        ],
        ["preprocessing", "statistics", "mode", "multi-exam"],
        takeaway="Mean = trung bình, Median = giữa, Mode = lặp lại nhiều nhất.",
    ),

    make_q(
        "it3190-q-ck211-015", "it3190-tp-mlp-backprop", "multiple_choice",
        r"Minh đang sử dụng một mạng nơ-ron nhiều tầng (MLP) và nhận thấy rằng lỗi huấn luyện đang giảm và hội tụ tới một cực tiểu cục bộ. Sau đó, khi Minh kiểm tra trên dữ liệu mới, lỗi cao bất thường. Có lẽ điều gì đang xảy ra và chúng ta nên khuyên Minh làm gì?",
        [
            (r"Sử dụng cùng dữ liệu huấn luyện nhưng thêm nhiều tầng ẩn hơn", r"Sai: Lỗi train thấp nhưng lỗi test cao là dấu hiệu quá khớp (overfitting); thêm tầng ẩn làm tăng độ phức tạp mô hình và làm overfitting nghiêm trọng hơn."),
            (r"Kích thước dữ liệu huấn luyện không đủ lớn. Thu thập một tập dữ liệu lớn hơn và huấn luyện lại mô hình", r"Đúng: Thiếu dữ liệu huấn luyện là nguyên nhân kinh điển gây overfitting (`L1` tr. 33); tăng dữ liệu giúp cải thiện khả năng tổng quát hóa."),
            (r"Sử dụng cách khởi tạo khác và huấn luyện mạng nhiều lần. Sử dụng kết quả dự đoán trung bình của các mạng đã huấn luyện để dự đoán cho dữ liệu kiểm thử", r"Đúng: Vì mạng hội tụ vào cực tiểu cục bộ phụ thuộc khởi tạo (`L10` tr. 62), huấn luyện lại với nhiều khởi tạo và lấy trung bình dự đoán (ensemble) giúp giảm phương sai và cải thiện lỗi kiểm thử."),
            (r"Thử nghiệm với các tốc độ học (learning rate) khác nhau và bổ sung thêm thành phần hiệu chỉnh (regularization) vào hàm mục tiêu", r"Đúng: Tốc độ học ảnh hưởng trực tiếp tới điểm hội tụ của BP (`L10` tr. 63), còn regularization hạn chế không gian hàm để giảm overfitting (`L1` tr. 36)."),
        ],
        [1, 2, 3], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: chắc chắn loại phương án 'thêm nhiều tầng ẩn' và chọn 'thêm dữ liệu' (`L1` tr. 33) + 'điều chỉnh learning rate & regularization' (`L1` tr. 36, `L10` tr. 63); phương án 'ensemble lấy trung bình nhiều lần khởi tạo' hoàn toàn hợp lý về mặt lý thuyết MLP giảm phương sai/cực tiểu cục bộ nhưng không ghi nguyên văn trong slide `L10`.",
        r"Hiện tượng là **overfitting** (kèm hội tụ cực tiểu cục bộ xấu); cả 3 giải pháp thu thập thêm dữ liệu, ensemble nhiều khởi tạo, và tinh chỉnh learning rate + regularization đều giúp cải thiện.",
        r"Khi lỗi huấn luyện giảm nhỏ nhưng lỗi trên dữ liệu mới cao bất thường, mô hình đã bị quá khớp (hoặc kẹt ở cực tiểu cục bộ kém tổng quát). Do đó ta cần *giảm* độ phức tạp hiệu dụng / giảm phương sai (regularization, ensemble nhiều khởi tạo) hoặc *tăng* dữ liệu huấn luyện — tuyệt đối không tăng thêm tầng ẩn trên cùng tập dữ liệu cũ.",
        (
            ("Chẩn đoán triệu chứng", r"Train error thấp nhưng test error cao bất thường là hiện tượng gì?"),
            ("Loại phương án phản tác dụng", r"Thêm nhiều tầng ẩn làm tăng hay giảm độ phức tạp mô hình?"),
            ("Xử lý đồng thời cực tiểu cục bộ & overfitting", r"Cân nhắc: thêm dữ liệu, regularization + learning rate, và khởi tạo lại/lấy trung bình nhiều mạng."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 3, "Câu 15"),
            sr_slide("it3190-mat-002", 33, "Causes of overfitting"),
            sr_slide("it3190-mat-004", 63, "BP learning rate"),
        ],
        ["neural-network", "overfitting", "regularization", "ensemble"],
        pitfalls=["Bỏ sót phương án lấy trung bình nhiều mạng (ensemble) — đây là cách chuẩn giảm variance và khắc phục cực tiểu cục bộ."],
        takeaway="Chống overfitting ở MLP: thêm dữ liệu, thêm regularization, tinh chỉnh learning rate, và/hoặc ensemble nhiều lần khởi tạo.",
    ),

    make_q(
        "it3190-q-ck211-016", "it3190-tp-ridge-lasso", "multiple_choice",
        r"Hồi quy Ridge tìm $\mathbf{w}^* = \arg\min_{\mathbf{w}} \sum_{i=1}^{M} (y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2 + \lambda \|\mathbf{w}\|_2^2$ khi cần học một hàm từ tập học $\{(\mathbf{x}_1, y_1), \dots, (\mathbf{x}_M, y_M)\}$. Tham số $\lambda \ge 0$ gợi ý điều gì?",
        [
            (r"Khi $\lambda \to +\infty$, hàm học được sẽ có xu hướng bị underfitting", r"Đúng: Phạt $\|\mathbf{w}\|_2^2$ quá lớn ép $\mathbf{w}^* \to \mathbf{0}$ (mô hình tầm thường quá đơn giản), gây kém khớp (underfitting)."),
            (r"Khi $\lambda \to +\infty$, hàm học được sẽ có xu hướng bị overfitting", r"Sai: $\lambda$ lớn thu hẹp mạnh không gian hàm, giảm độ phức tạp nên dẫn tới underfitting chứ không phải overfitting."),
            (r"Khi $\lambda \to 0$, hàm học được sẽ có xu hướng bị underfitting", r"Sai: Khi $\lambda \to 0$, thành phần phạt biến mất và Ridge quay về OLS không điều chuẩn, mô hình tự do hơn nên dễ overfitting hơn."),
            (r"$\lambda$ chẳng liên quan gì đến overfitting hay underfitting", r"Sai: $\lambda$ là siêu tham số chính kiểm soát sự đánh đổi giữa lỗi huấn luyện và độ phức tạp mô hình."),
            (r"Khi $\lambda \to 0$, hàm học được sẽ có xu hướng bị overfitting", r"Đúng: $\lambda \to 0$ làm mất hiệu chỉnh, bài toán trở về OLS tối thiểu hóa thuần túy RSS trên tập học nên dễ quá khớp hơn (đặc biệt khi nhiều chiều hoặc dữ liệu ít)."),
        ],
        [0, 4], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 15–17, 20: đại lượng phạt $\lambda \|\mathbf{w}\|_2^2$ giới hạn độ lớn $\mathbf{w}^*$. Khi $\lambda \to 0 \Rightarrow$ OLS (dễ overfitting); khi $\lambda \to +\infty \Rightarrow \mathbf{w}^* \to \mathbf{0}$ (underfitting). Lặp lại ở CK 20212 Q12.",
        r"$\lambda \to +\infty$ đẩy $\mathbf{w}^* \to \mathbf{0}$ (dễ underfitting); $\lambda \to 0$ đưa Ridge về OLS không điều chuẩn (dễ overfitting).",
        r"Nghiệm đóng của Ridge là $\mathbf{w}^* = (A^T A + \lambda I)^{-1} A^T \mathbf{y}$. Khi $\lambda \to +\infty$, $(A^T A + \lambda I)^{-1} \to 0 \Rightarrow \mathbf{w}^* \to \mathbf{0}$ (hàm hằng $0$, underfitting). Khi $\lambda \to 0$, $\mathbf{w}^*$ tiến về nghiệm OLS $(A^T A)^{-1} A^T \mathbf{y}$ (không hạn chế độ lớn trọng số, dễ overfitting).",
        (
            ("Thử hai giới hạn cực đoan", r"Thay trực tiếp $\lambda = 0$ và $\lambda = 10^9$ vào hàm mục tiêu $\text{RSS}(\mathbf{w}) + \lambda \|\mathbf{w}\|_2^2$."),
            ("Giới hạn lambda rất lớn", r"Để tổng $\text{RSS} + \lambda \|\mathbf{w}\|_2^2$ nhỏ khi $\lambda \to +\infty$, vector $\mathbf{w}$ buộc phải tiến tới giá trị nào?"),
            ("Giới hạn lambda tiến tới 0", r"Khi bỏ hẳn số hạng phạt $\lambda \|\mathbf{w}\|_2^2$, Ridge trở thành phương pháp nào và rủi ro chính của nó là gì?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 3, "Câu 16"),
            sr_exam("it3190-mat-016", 5, "Câu 12"),
            sr_slide("it3190-mat-008", 16, "Role of lambda in Ridge"),
            sr_slide("it3190-mat-008", 20, "Effect of lambda"),
        ],
        ["ridge-regression", "regularization", "lambda", "overfitting", "multi-exam"],
        pitfalls=["Nhầm ngược chiều giữa $\\lambda$ trong Ridge (lớn $\\to$ đơn giản/underfit) và $C$ trong SVM (lớn $\\to$ phức tạp/overfit; $C \\propto 1/\\lambda$)!"],
        takeaway=r"Ridge: $\lambda \uparrow \implies$ phạt nặng $\implies$ underfitting. (Ngược chiều với $C$ trong soft-margin SVM!).",
    ),

    make_q(
        "it3190-q-ck211-017", "it3190-tp-validation-methods", "single_choice",
        r"Cái gì là nhược điểm của phương pháp Hold-out ngẫu nhiên, nhưng lại có thể được giải quyết bằng lấy mẫu phân tầng (stratified sampling) khi đánh giá hiệu quả mô hình?",
        [
            (r"Ảnh hưởng xấu của sự mất cân bằng giữa các lớp", r"Đúng: Stratified sampling giữ nguyên tỷ lệ phân bố các lớp trong cả $D_{\text{train}}$ và $D_{\text{test}}$ xấp xỉ như tập gốc $D$, tránh tình huống lớp thiểu số vắng mặt hoặc lệch tỷ lệ."),
            (r"Ảnh hưởng xấu của thời gian đánh giá", r"Sai: Hold-out vốn là phương pháp nhanh nhất (chỉ huấn luyện 1 lần); stratified sampling không nhằm giảm thời gian chạy."),
            (r"Ảnh hưởng xấu của tính ngẫu nhiên lên kết quả đánh giá, do cỡ của tập dữ liệu bé", r"Sai: Để giảm phương sai do tính ngẫu nhiên khi chia dữ liệu 1 lần, ta dùng **Repeated hold-out** hoặc **k-fold Cross-validation** (`L6` tr. 12–13)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 11: Stratified sampling đảm bảo tỷ lệ phân bố lớp trong train/test xấp xỉ tập gốc $D$ cho dữ liệu mất cân xứng. Lặp lại ở IT3191E CK 20222 Q12 (`#b2a230`), CK 20242 Q29 (`#b569df`), GK 20261 Q7.",
        r"Lấy mẫu phân tầng (stratified sampling) giải quyết sự lệch tỷ lệ / mất cân bằng giữa các lớp khi chia tập train–test.",
        r"Trong Hold-out ngẫu nhiên thuần túy trên tập dữ liệu mất cân bằng, tập kiểm thử $D_{\text{test}}$ có thể chứa quá ít (hoặc không có) mẫu của lớp thiểu số. Stratified sampling lấy mẫu theo đúng tỷ lệ từng lớp trong $D$.",
        (
            ("Hiểu nghĩa 'phân tầng'", r"'Tầng' (stratum) trong bài toán phân lớp là gì?"),
            ("Phân biệt với Repeated hold-out / CV", r"Phương pháp nào giảm ảnh hưởng ngẫu nhiên (chia 1 lần), còn phương pháp nào giữ đúng tỷ lệ lớp?"),
            ("Ví dụ thực tế", r"Nếu tập dữ liệu có 5% lớp dương, lấy mẫu phân tầng đảm bảo cả train và test đều có đúng ~5% lớp dương."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 3, "Câu 17"),
            sr_exam("it3190-mat-018", 4, "Q12 (#b2a230)"),
            sr_exam("it3190-mat-019", 10, "Q29 (#b569df)"),
            sr_exam("it3190-mat-020", 3, "Câu 7"),
            sr_slide("it3190-mat-010", 11, "Stratified sampling"),
        ],
        ["model-assessment", "hold-out", "stratified-sampling", "imbalanced", "multi-exam"],
        takeaway="Stratified sampling $\\to$ bảo toàn tỷ lệ lớp; k-fold CV / repeated hold-out $\\to$ giảm phương sai do chia ngẫu nhiên.",
    ),

    make_q(
        "it3190-q-ck211-018", "it3190-tp-knn-algorithm", "single_choice",
        r"Xét tập học $8$ điểm dữ liệu dưới đây, trong đó $x_1, x_2$ là hai thuộc tính đầu vào và $c_1, c_2$ là hai nhãn lớp. Áp dụng giải thuật học láng giềng gần nhất (k-NN) với hàm khoảng cách Euclid và sử dụng **$k = 7$** láng giềng gần nhất, hãy xác định nhãn lớp cho ví dụ $(x_1 = 1, x_2 = 1)$?",
        [
            (r"Không xác định", r"Sai: Vì $k=7$ là số lẻ, khoảng cách thứ 7 là $d_7 = 2 < d_8 = \sqrt{5}$ (không có hòa khoảng cách ở biên) và phiếu bầu là $4$ vs $3$ (không hòa phiếu)."),
            (r"$c_1$", r"Sai: $c_1$ chỉ có $3$ phiếu trong $7$ láng giềng gần nhất (điểm $c_1$ thứ tư là $(2, 3)$ bị loại vì xa nhất với $d = \sqrt{5}$). Chú ý với $k=3$ thì đáp án mới là $c_1$!"),
            (r"$c_2$", r"Đúng: Trong $7$ láng giềng gần nhất (loại điểm xa nhất $(2, 3)$ nhãn $c_1$), có $4$ điểm nhãn $c_2$ và $3$ điểm nhãn $c_1$, nên đa số là $c_2$."),
        ],
        [2], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng bằng Python (`math-verification.py: knn-8rows-k7`, `scriptVerified=true`). Lặp lại trên đúng bảng 8 dòng ở CK 20212 Q20 và IT3191E CK 20222 Q24 (`#b9aede`). Dùng ảnh bảng sạch `it3190-fig-ck222-p08-01.png` (không có dấu chọn sinh viên).",
        r"Với $k = 7$ và khoảng cách Euclid tại $(1,1)$, chỉ loại điểm xa nhất $(2,3)$ (nhãn $c_1$); $7$ điểm còn lại gồm $4$ nhãn $c_2$ và $3$ nhãn $c_1 \Rightarrow$ dự đoán **$c_2$**.",
        r"Mẹo tính nhanh: tập có đúng $8$ mẫu ($4$ mẫu $c_1$, $4$ mẫu $c_2$) và đề hỏi $k = 7$, nên chỉ cần tìm **1 điểm xa $(1,1)$ nhất** rồi loại nó đi! Điểm xa nhất là $(2,3)$ có $d^2 = (2-1)^2 + (3-1)^2 = 5$ mang nhãn $c_1$, suy ra $7$ điểm còn lại gồm $3$ nhãn $c_1$ và $4$ nhãn $c_2$.",
        (
            ("Mẹo đếm phần bù", r"Tập có tổng cộng $8$ mẫu, đề hỏi $k = 7$ láng giềng gần nhất $\Rightarrow$ chỉ cần loại đúng $1$ điểm xa nhất!"),
            ("Tính bình phương khoảng cách", r"Tính $d^2 = (x_1 - 1)^2 + (x_2 - 1)^2$ cho 3 điểm có vẻ xa $(1,1)$ nhất: $(-1,1)$, $(1,-1)$ và $(2,3)$."),
            ("Đếm nhãn còn lại", r"Ban đầu có $4$ mẫu $c_1$ và $4$ mẫu $c_2$. Loại bỏ điểm $(2,3)$ ($d^2=5$, nhãn $c_1$) thì lớp nào chiếm đa số $4/7$?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 3, "Câu 18"),
            sr_exam("it3190-mat-016", 7, "Câu 20"),
            sr_exam("it3190-mat-018", 8, "Q24 (#b9aede)"),
            sr_slide("it3190-mat-011", 8, "k-NN classification"),
        ],
        ["knn", "euclidean", "hand-calculation", "multi-exam"],
        calc_steps=[
            r"Tính $d^2(\mathbf{x}, (1,1)) = (x_1 - 1)^2 + (x_2 - 1)^2$ cho cả $8$ mẫu:",
            r"$(0,1): d^2 = 1\ (c_1)$;\quad $(1,0): d^2 = 1\ (c_1)$;\quad $(1,2): d^2 = 1\ (c_1)$.",
            r"$(0,2): d^2 = 2\ (c_2)$;\quad $(2,2): d^2 = 2\ (c_2)$.",
            r"$(-1,1): d^2 = 4\ (c_2)$;\quad $(1,-1): d^2 = 4\ (c_2)$.",
            r"$(2,3): d^2 = 1^2 + 2^2 = 5\ (c_1)$ — **xa nhất** ($d_8 = \sqrt{5} > d_7 = 2$, không hòa).",
            r"Lấy $7$ điểm gần nhất: $c_1$ có $3$ phiếu, $c_2$ có $4$ phiếu $\Rightarrow \hat{y} = c_2$.",
        ],
        pitfalls=["Đọc nhầm $k=7$ thành $k=3$ (cùng bảng này, đề CK 20212 hỏi cả hai câu Q17 $k=3 \\to c_1$ và Q20 $k=7 \\to c_2$!)."],
        takeaway="Với $k=N-1$, loại $1$ điểm xa nhất nhanh và ít sai sót hơn nhiều so với sắp xếp toàn bộ.",
        script_verified=True,
        figures=[FIG_KNN_8ROWS],
        table_data=TABLE_KNN_8ROWS,
        shared_ctx="it3190-ctx-knn-8rows",
    ),

    make_q(
        "it3190-q-ck211-019", "it3190-tp-distance-scaling", "single_choice",
        r"Phát biểu nào sau đây là đúng về giải thuật học láng giềng gần nhất (k-NN) khi làm việc với các thuộc tính kiểu số?",
        [
            (r"Khi số lượng các thuộc tính kiểu số là ít, k-NN đạt độ chính xác cao hơn nếu các thuộc tính kiểu số đó có cùng khoảng giá trị", r"Sai: Không chỉ khi số lượng thuộc tính ít — dù nhiều hay ít thuộc tính, thuộc tính có thang đo lớn hơn (vd: thu nhập hàng nghìn so với chiều cao ~1.7m) vẫn lấn át khoảng cách."),
            (r"Bất kể số lượng các thuộc tính kiểu số, k-NN đạt độ chính xác cao hơn nếu các thuộc tính kiểu số đó có cùng khoảng giá trị", r"Đúng: Trong công thức khoảng cách (Euclid, Manhattan), mọi thuộc tính đều cần đưa về cùng miền giá trị (chuẩn hóa) bất kể $n$ nhỏ hay lớn (slide `L7` tr. 17–18 minh họa ngay với $n=3$: `Age, Income, Height`)."),
            (r"Khi số lượng các thuộc tính kiểu số là nhiều, k-NN đạt độ chính xác cao hơn nếu các thuộc tính kiểu số đó có cùng khoảng giá trị", r"Sai: Ngay cả với chỉ $2$ thuộc tính (vd: `Income` và `Height`), không chuẩn hóa đã khiến `Income` chi phối hoàn toàn khoảng cách Euclid."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 17–18 giải thích chuẩn hóa miền giá trị thuộc tính để mọi thuộc tính có mức ảnh hưởng cân bằng trong hàm khoảng cách Euclid, không phụ thuộc số lượng thuộc tính. Lặp lại ở CK 20221 p.8 (Q33) và GK 20261 Q37.",
        r"Chuẩn hóa các thuộc tính số về cùng khoảng giá trị giúp k-NN tránh bị một thuộc tính thang đo lớn lấn át, **bất kể** số lượng thuộc tính ít hay nhiều.",
        r"Ví dụ kinh điển trong slide `L7` tr. 17: với $(Age=20, Income=12000, Height=1.68)$, sai khác $100$ đơn vị ở `Income` tạo $(100)^2 = 10000$, lấn át hoàn toàn sai khác $0.3$m ở `Height` ($(0.3)^2 = 0.09$). Hiện tượng này xảy ra với mọi số chiều $n \ge 2$.",
        (
            ("Nhớ ví dụ Age–Income–Height", r"Trong bài giảng k-NN, chênh lệch thang đo gây vấn đề gì khi tính $\sqrt{\sum_j (x_j - z_j)^2}$?"),
            ("Thử với n=2 và n=100", r"Với $2$ thuộc tính (`Lương` 10 triệu vs `Tuổi` 20) có cần chuẩn hóa không? Với $100$ thuộc tính có cần không?"),
            ("Chọn phát biểu tổng quát đúng", r"Lợi ích của chuẩn hóa thang đo có bị giới hạn theo 'ít' hay 'nhiều' thuộc tính không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 19"),
            sr_exam("it3190-mat-017", 8, "Câu 33"),
            sr_exam("it3190-mat-020", 14, "Câu 37"),
            sr_slide("it3190-mat-011", 17, "Feature scaling in k-NN"),
        ],
        ["knn", "normalization", "feature-scaling", "multi-exam"],
        takeaway="Thuật toán dựa trên khoảng cách (k-NN, K-means, SVM) luôn nhạy cảm với thang đo bất kể số chiều $n$.",
    ),

    make_q(
        "it3190-q-ck211-020", "it3190-tp-mle-map-naive-bayes", "multiple_choice",
        r"Phát biểu nào sau đây là **SAI** về ước lượng cực đại hóa hậu nghiệm (Maximum A Posteriori estimation — MAP)?",
        [
            (r"MAP cần biết vài tri thức về các (siêu) tham số của mô hình", r"ĐÚNG (không chọn): MAP yêu cầu có phân phối tiên nghiệm (prior) $P(h)$ thể hiện tri thức trước khi quan sát dữ liệu (`L9` tr. 36)."),
            (r"MAP có thể được dùng để học một mô hình từ dữ liệu", r"ĐÚNG (không chọn): Slide `L9` tr. 39–43 dùng MAP để học Gaussian & Multinomial Naïve Bayes."),
            (r"MAP không cần biết bất kỳ tri thức nào về các (siêu) tham số của mô hình", r"SAI (chọn): Trái với MLE (không dùng prior ngoài trường hợp đều), MAP dựa trên $\arg\max_h P(D|h)P(h)$ nên bắt buộc cần giả định phân phối tiên nghiệm $P(h)$."),
            (r"MAP có thể ước lượng phân bố hậu nghiệm đầy đủ từ một tập dữ liệu", r"SAI (chọn): Slide `L9` tr. 36 nhấn mạnh *'MAP tìm một điểm, không phải phân phối $\to$ ước lượng điểm. Suy diễn Bayes đầy đủ mới cố gắng ước lượng phân phối hậu nghiệm đầy đủ $P(h|D)$.'*"),
            (r"MAP có thể thực hiện suy diễn và phán đoán cho các ví dụ (quan sát) cụ thể", r"ĐÚNG (không chọn): Ví dụ Gaussian Naïve Bayes dùng quy tắc MAP $c_z = \arg\max_c P(z|\mu_c, \Sigma_c)P(c)$ để phân lớp quan sát mới `z` (`L9` tr. 41)."),
        ],
        [2, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 36 ghi nguyên văn: MAP cần phân phối tiên nghiệm $P(h)$, và 'MAP tìm một điểm, không phải phân phối -> ước lượng điểm' (phân biệt với suy diễn Bayes đầy đủ). Lặp lại ở IT3191E CK 20222 Q27 (`#6454b7`).",
        r"Hai phát biểu SAI là: *'MAP không cần biết tri thức về tham số'* (MAP cần prior $P(h)$) và *'MAP ước lượng phân bố hậu nghiệm đầy đủ'* (MAP chỉ là ước lượng điểm!).",
        r"Công thức MAP: $h^*_{\text{MAP}} = \arg\max_{h \in H} P(h|D) = \arg\max_{h \in H} P(D|h)P(h)$. Vì trả về **một điểm** $h^*$ (mode của hậu nghiệm) chứ không phải toàn bộ hàm phân phối $P(h|D)$, MAP là *point estimation* — khác với *full Bayesian inference*.",
        (
            ("Nhớ công thức MAP", r"$h^* = \arg\max_h P(D|h)P(h)$ — thành phần $P(h)$ biểu diễn điều gì?"),
            ("Ước lượng điểm vs suy diễn Bayes đầy đủ", r"Toán tử $\arg\max$ trả về **một giá trị** $h^*$ hay **cả một phân phối xác suất**?"),
            ("Kiểm tra hai câu đối lập", r"Chú ý hai câu đầu và ba về 'tri thức (siêu) tham số' trái ngược nhau; một trong hai chắc chắn SAI."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 20"),
            sr_exam("it3190-mat-018", 9, "Q27 (#6454b7)"),
            sr_slide("it3190-mat-013", 36, "MAP point estimation"),
            sr_slide("it3190-mat-013", 41, "Gaussian Naive Bayes prediction"),
        ],
        ["map", "bayesian", "prior", "point-estimation", "multi-exam"],
        pitfalls=["Nhầm MAP với Full Bayesian Inference: MAP có dùng hậu nghiệm $P(h|D)$ nhưng chỉ tìm **cực đại** (1 điểm $h^*$), không ước lượng cả phân phối!"],
        takeaway=r"MAP = ước lượng **điểm** + có dùng **prior** $P(h)$. Khi prior đều, MAP suy biến về MLE.",
    ),

    make_q(
        "it3190-q-ck211-021", "it3190-tp-validation-methods", "single_choice",
        r"Đánh giá mô hình (model assessment) là gì?",
        [
            (r"Việc đánh giá hiệu quả (chất lượng) của một mô hình hoặc phương pháp phân tích dữ liệu, chỉ bằng cách sử dụng các kịch bản thực tế", r"Sai: Không bị giới hạn 'chỉ' dùng kịch bản thực tế (có thể đánh giá tự động trên dữ liệu lịch sử/mô phỏng hoặc tập dữ liệu chuẩn)."),
            (r"Việc đánh giá hiệu quả (chất lượng) của một mô hình hoặc phương pháp phân tích dữ liệu, bằng cách sử dụng một hoặc nhiều tập dữ liệu", r"Đúng: Slide `L6` tr. 8 định nghĩa *model assessment* là đánh giá hiệu năng tổng thể của phương pháp/mô hình học máy một cách tự động dựa trên tập dữ liệu đã quan sát."),
            (r"Việc khám phá của chúng ta về một mô hình đã được học để tìm ra tri thức mới", r"Sai: Đó là bước diễn giải mô hình / khám phá tri thức, không phải đánh giá hiệu năng."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 8: 'Bài toán đánh giá (model assessment): cần đánh giá hiệu năng của phương pháp (model) học máy A, chỉ dựa trên bộ dữ liệu đã quan sát D.' Lặp lại ở CK 20212 Q14.",
        r"Đánh giá mô hình là đo lường hiệu năng/chất lượng của một mô hình hoặc phương pháp trên một hoặc nhiều tập dữ liệu.",
        r"Trong quy trình ML (`L6` tr. 8), đánh giá thực nghiệm dùng chiến lược chia dữ liệu (Hold-out, k-fold CV, Bootstrap) và tiêu chí đánh giá (Accuracy, Precision, Recall, F1, MAE...) trên một hoặc nhiều tập dữ liệu để ước lượng lỗi tổng quát hóa.",
        (
            ("Cẩn thận từ tuyệt đối", r"Chú ý từ khóa *'chỉ bằng cách sử dụng các kịch bản thực tế'* — đánh giá thực nghiệm trên benchmark có cần triển khai thật không?"),
            ("Phân biệt đánh giá vs khám phá", r"Assessment (đánh giá) trả lời câu hỏi 'mô hình tốt đến mức nào?'."),
            ("Nhớ slide L6 tr. 8", r"Đánh giá thực nghiệm dựa trên cái gì để đo hiệu năng tự động?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 21"),
            sr_exam("it3190-mat-016", 5, "Câu 14"),
            sr_slide("it3190-mat-010", 8, "Model assessment definition"),
        ],
        ["model-assessment", "evaluation", "multi-exam"],
        takeaway="Model assessment đo chất lượng tổng quát hóa bằng một hoặc nhiều tập dữ liệu (thường qua Hold-out/CV).",
    ),

    make_q(
        "it3190-q-ck211-022", "it3190-tp-knn-algorithm", "single_choice",
        r"Với một tập dữ liệu huấn luyện rất lớn, thuật toán nào sau đây có **thời gian huấn luyện** nhỏ nhất?",
        [
            (r"Random forests", r"Sai: Phải xây dựng $K$ cây quyết định đầy đủ trên các mẫu bootstrap — tốn nhiều thời gian huấn luyện khi $N$ lớn."),
            (r"k-NN", r"Đúng: k-NN là phương pháp *học lười* (lazy learning / instance-based); giai đoạn huấn luyện hầu như không tính toán gì ngoài việc lưu trữ tập dữ liệu ($O(1)$ / $O(N)$ lưu bộ nhớ)."),
            (r"Linear SVM", r"Sai: Phải giải bài toán tối ưu bậc hai / tối ưu lồi trên tập huấn luyện lớn."),
            (r"Neural nets", r"Sai: Phải chạy nhiều epoch lan truyền tiến/ngược (Gradient Descent / Backpropagation), thường tốn thời gian huấn luyện lớn nhất."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 21: 'Chi phí thấp cho quá trình huấn luyện (chỉ việc lưu lại các ví dụ học)'. Lặp lại ở CK 20242 Q25 (`#da4088`).",
        r"k-NN có thời gian huấn luyện nhỏ nhất vì chỉ lưu lại tập ví dụ huấn luyện (lazy learning).",
        r"Khác với các phương pháp *eager learning* (Random Forests, SVM, Neural Networks) phải tối ưu hóa tham số/cấu trúc trong lúc train, k-NN trì hoãn toàn bộ phép tính sang giai đoạn **dự đoán** (tính khoảng cách tới mọi mẫu đã lưu).",
        (
            ("Đọc kỹ giai đoạn được hỏi", r"Đề hỏi thời gian **huấn luyện** (training), KHÔNG phải thời gian **dự đoán** (inference)!"),
            ("Nhớ khái niệm lazy learning", r"Thuật toán nào không xây dựng mô hình tường minh trong giai đoạn training?"),
            ("So sánh chi phí lưu vs tối ưu", r"Chỉ lưu dữ liệu vào bộ nhớ nhanh hơn rất nhiều so với giải QP (SVM), dựng nhiều cây (RF) hay chạy Backprop (NN)."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 22"),
            sr_exam("it3190-mat-019", 9, "Q25 (#da4088)"),
            sr_slide("it3190-mat-011", 21, "k-NN pros and cons"),
        ],
        ["knn", "lazy-learning", "training-time", "multi-exam"],
        pitfalls=["Đọc nhầm thành thời gian **dự đoán** — khi dự đoán, k-NN lại chậm nhất trên dữ liệu lớn!"],
        takeaway="k-NN: train cực nhanh (chỉ lưu dữ liệu), test chậm ($O(Nd)$ cho mỗi mẫu mới).",
    ),

    make_q(
        "it3190-q-ck211-023", "it3190-tp-ml-overview", "single_choice",
        r"Hãy chọn phát biểu đúng về **Kém khớp (Underfitting)**.",
        [
            (r"Một hàm được gọi là bị kém khớp so với hàm khác nếu nó xấp xỉ chính xác hơn trên tập dữ liệu huấn luyện, nhưng kém chính xác hơn khi phán đoán các dữ liệu trong tương lai", r"Sai: Đây là định nghĩa của **quá khớp (overfitting)**."),
            (r"Một hàm được gọi là bị kém khớp so với hàm khác nếu nó xấp xỉ kém chính xác hơn trên tập dữ liệu huấn luyện và phán đoán các dữ liệu trong tương lai kém chính xác hơn", r"Đúng: Mô hình quá đơn giản không nắm bắt được quy luật nền của dữ liệu nên lỗi cao trên **cả** tập huấn luyện lẫn tập kiểm thử."),
            (r"Tất cả các lựa chọn khác là sai", r"Sai: Có một phát biểu mô tả chính xác khái niệm kém khớp."),
            (r"Một hàm được gọi là bị kém khớp so với hàm khác nếu nó xấp xỉ kém chính xác hơn trên tập dữ liệu huấn luyện, nhưng chính xác hơn khi phán đoán các dữ liệu trong tương lai", r"Sai: Một hàm dự đoán *chính xác hơn* trên dữ liệu tương lai là hàm tổng quát hóa tốt hơn (hàm đối chiếu mới bị overfitting)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Đối chiếu trực tiếp định nghĩa overfitting trong `L1-introduction.pdf` (`it3190-mat-002`) tr. 32–34 và chuẩn ML: underfitting = kém chính xác trên cả tập huấn luyện và dữ liệu chưa thấy. Lặp lại ở IT3191E CK 20222 Q3 (`#0c26ac`), CK 20242 Q30 (`#4d167`), GK 20261 Q23.",
        r"Kém khớp (underfitting) là khi mô hình đạt độ chính xác kém trên **cả** tập huấn luyện lẫn dữ liệu tương lai.",
        r"Khi lớp mô hình quá đơn giản (ví dụ dùng đường thẳng khớp dữ liệu parabol) hoặc điều chuẩn quá mạnh ($\lambda \to +\infty$), mô hình không học nổi cấu trúc cơ bản trong $D_{\text{train}}$ nên cho sai số lớn trên cả tập học và tập kiểm thử.",
        (
            ("Đối chiếu với overfitting", r"Overfitting tốt trên train, kém trên test. Còn underfitting thì sao trên hai tập đó?"),
            ("Hình dung đường thẳng trên parabol", r"Một đường thẳng khớp dữ liệu hình chữ U có lỗi thế nào trên điểm đã biết và điểm mới?"),
            ("Cẩn thận câu bẫy", r"Nếu một hàm kém hơn trên train nhưng **tốt hơn** trên test, hàm đó tốt (không quá khớp), KHÔNG phải kém khớp!"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 23"),
            sr_exam("it3190-mat-018", 2, "Q3 (#0c26ac)"),
            sr_exam("it3190-mat-019", 10, "Q30 (#4d167)"),
            sr_exam("it3190-mat-020", 9, "Câu 23"),
            sr_slide("it3190-mat-002", 33, "Overfitting vs underfitting"),
        ],
        ["underfitting", "generalization", "multi-exam"],
        disable_shuffle=True,
        takeaway="Underfitting = kém trên **cả** train **lẫn** test (high bias).",
    ),
])

# ===========================================================================
# BATCH 2: CK 20211 (it3190-mat-015) — Q24 through Q45 (22 canonical Qs)
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck211-024", "it3190-tp-apriori-cars", "multiple_choice",
        r"Thuật toán Apriori làm những gì?",
        [
            (r"Sinh ra những luật có độ tin cậy (confidence) lớn hơn (hoặc bằng) ngưỡng $\text{minconf}$", r"Đúng: Bước 2 của Apriori (`L12` tr. 13, 22) sinh tất cả luật $X \to Y$ từ tập thường xuyên thỏa $\text{conf}(X \to Y) \ge \text{minconf}$."),
            (r"Sinh ra những luật có độ tin cậy (confidence) nhỏ hơn ngưỡng $\text{minconf}$", r"Sai: Các luật có confidence nhỏ hơn $\text{minconf}$ bị loại bỏ vì không đủ tin cậy."),
            (r"Cắt đi những luật (tập mục) có độ hỗ trợ (support) lớn hơn ngưỡng $\text{minsup}$", r"Sai: Các tập mục/luật có support $\ge \text{minsup}$ là các tập **thường xuyên** cần được giữ lại."),
            (r"Cắt đi những luật (tập mục) có độ hỗ trợ (support) nhỏ hơn ngưỡng $\text{minsup}$", r"Đúng: Bước 1 (`L12` tr. 13–14, 19–20) loại bỏ/cắt tỉa mọi tập ứng viên có support $< \text{minsup}$ (và mọi siêu tập của chúng theo tính chất Apriori)."),
        ],
        [0, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 13–14, 19–20, 22: Bước 1 giữ tập thường xuyên $\ge \text{minsup}$ (cắt bỏ $< \text{minsup}$); Bước 2 sinh luật có $\text{conf} \ge \text{minconf}$. Lặp lại ở IT3191E CK 20222 Q43 (`#9bc723`).",
        r"Apriori cắt bỏ các tập mục/luật có $\text{support} < \text{minsup}$ và sinh ra các luật có $\text{confidence} \ge \text{minconf}$.",
        r"Đầu ra bài toán khai phá luật kết hợp (`L12` tr. 13) là mọi luật $X \to Y$ thỏa đồng thời $\text{sup}(X \to Y) \ge \text{minsup}$ và $\text{conf}(X \to Y) \ge \text{minconf}$. Apriori dùng $\text{minsup}$ để cắt tỉa không gian tìm kiếm trước, rồi lọc theo $\text{minconf}$ khi sinh luật.",
        (
            ("Nhớ 2 bước của Apriori", r"Bước 1 tìm gì theo `minsup`? Bước 2 sinh gì theo `minconf`?"),
            ("Kiểm tra chiều bất đẳng thức", r"Ta muốn giữ lại luật phổ biến (support cao) và tin cậy (confidence cao), cắt bỏ phần thấp."),
            ("Chọn đủ cả 2 mệnh đề", r"Đây là câu chọn nhiều đáp án: một ý về `confidence` (sinh) và một ý về `support` (cắt)."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 24"),
            sr_exam("it3190-mat-018", 13, "Q43 (#9bc723)"),
            sr_slide("it3190-mat-006", 13, "Apriori 2-step overview"),
            sr_slide("it3190-mat-006", 22, "Rule generation >= minconf"),
        ],
        ["apriori", "association-rules", "support", "confidence", "multi-exam"],
        takeaway=r"Apriori: cắt bỏ $\text{sup} < \text{minsup}$, sinh luật $\text{conf} \ge \text{minconf}$.",
    ),

    make_q(
        "it3190-q-ck211-025", "it3190-tp-mle-map-naive-bayes", "multiple_choice",
        r"Cực đại hóa khả năng (Maximum Likelihood Estimation — MLE) có thể được sử dụng để làm gì?",
        [
            (r"Thực hiện suy diễn hoặc phán đoán cho một ví dụ (quan sát)", r"Đúng: Slide `L9` tr. 35 xếp MLE trong nhóm *'Một số cách suy diễn'*, trong đó giả thuyết $h$ có thể là tham số chưa biết hoặc biến ẩn/nhãn của một quan sát."),
            (r"Ước lượng khả năng cực đại của một mô hình", r"Sai (bẫy diễn đạt): MLE cực đại hóa hàm khả năng $P(D|h)$ (likelihood của **dữ liệu** $D$ khi biết $h$) để tìm *tham số/giả thuyết* $h^*$, không phải định nghĩa 'ước lượng khả năng cực đại của mô hình' một cách mù mờ."),
            (r"Suy diễn sự chính xác của một mô hình", r"Sai: Đánh giá độ chính xác thuộc về bài toán *model assessment* (Hold-out, CV, Accuracy/F1)."),
            (r"Học một mô hình từ một tập huấn luyện", r"Đúng: Ứng dụng phổ biến nhất của MLE là ước lượng bộ tham số $\theta^* = \arg\max_\theta P(D|\theta)$ từ tập huấn luyện $D$ (ví dụ Gaussian ở `L9` tr. 37–38)."),
            (r"Khám phá tri thức của một mô hình đã học", r"Sai: MLE là nguyên lý ước lượng tham số/suy diễn, không phải công cụ diễn giải tri thức từ mô hình có sẵn."),
        ],
        [0, 3], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: chắc chắn đúng ý 'học một mô hình từ tập huấn luyện' (`L9` tr. 37–38) và ý 'suy diễn/phán đoán cho một quan sát' (`L9` tr. 35 đặt giả thuyết $h$ là tham số hoặc biến ẩn; khớp với CK 20242 `#eb37f3` là checkbox nhiều lựa chọn). Tuy nhiên cần lưu ý cách dịch 'ước lượng khả năng cực đại của một mô hình' đôi khi gây phân vân ở nguồn sinh viên. Lặp lại ở IT3191E CK 20222 Q25 (`#fc7a08`) và CK 20242 Q20 (`#eb37f3`).",
        r"MLE dùng để học bộ tham số của mô hình từ tập huấn luyện và có thể dùng cho suy diễn/phán đoán biến ẩn hoặc nhãn của quan sát mới.",
        r"Theo slide `L9` tr. 35: $h^*_{\text{MLE}} = \arg\max_{h \in H} P(D|h)$, với giả thuyết $h$ đại diện cho tham số chưa biết (bài toán học mô hình, ví dụ ước lượng $\mu, \sigma$ của Gaussian ở tr. 37) hoặc biến ẩn/nhãn lớp (bài toán suy diễn/phán đoán, ví dụ chọn lớp cực đại hóa likelihood $P(\mathbf{x}|c)$).",
        (
            ("Nhớ công thức MLE", r"$h^* = \arg\max_{h \in H} P(D|h)$ — $h$ có thể đóng vai trò gì trong slide `L9` tr. 33–35?"),
            ("Hai bài toán của mô hình xác suất", r"Slide `L9` tr. 33 nêu hai bài toán chính: **Học (ước lượng tham số)** và **Suy diễn (inference)**."),
            ("Cẩn thận câu bẫy từ ngữ", r"Phân biệt mục đích tìm $h^*$ tối đa hóa $P(D|h)$ với cụm từ lặp chữ 'ước lượng khả năng cực đại của một mô hình'."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 4, "Câu 25"),
            sr_exam("it3190-mat-018", 8, "Q25 (#fc7a08)"),
            sr_exam("it3190-mat-019", 7, "Q20 (#eb37f3)"),
            sr_slide("it3190-mat-013", 35, "MLE definition & inference"),
            sr_slide("it3190-mat-013", 37, "MLE Gaussian learning"),
        ],
        ["mle", "probabilistic-model", "inference", "multi-exam"],
        takeaway=r"MLE = $\arg\max_h P(D|h)$ (trường hợp đặc biệt của MAP khi prior đều), phục vụ cả học tham số lẫn suy diễn.",
    ),

    make_q(
        "it3190-q-ck211-026", "it3190-tp-distance-scaling", "single_choice",
        r"Phát biểu nào sau đây là đúng về hàm khoảng cách Manhattan ($d_1(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^n |x_i - z_i|$)?",
        [
            (r"Hàm khoảng cách Manhattan được dùng cho các biến kiểu định danh", r"Sai: Biến định danh (nominal, vd: Đỏ/Xanh/Vàng) không có phép trừ đại số $|x_i - z_i|$; cần dùng khoảng cách Hamming (`L7` tr. 16)."),
            (r"Hàm khoảng cách Manhattan được dùng cho các biến (thuộc tính) kiểu liên tục", r"Đúng: Khoảng cách Manhattan ($L_1$, $p=1$ của họ Minkowski) được định nghĩa cho thuộc tính số/liên tục (`L7` tr. 15)."),
            (r"Hàm khoảng cách Manhattan không dùng được cho các biến kiểu liên tục hoặc kiểu định danh", r"Sai: Nó dùng chuẩn cho các thuộc tính số/liên tục."),
            (r"Hàm khoảng cách Manhattan được dùng cho các biến kiểu liên tục hoặc kiểu định danh", r"Sai: Không áp dụng trực tiếp cho thuộc tính định danh (chưa mã hóa)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 15 (Manhattan/Euclid/Minkowski cho thuộc tính liên tục) và tr. 16 (Hamming cho thuộc tính nhị phân/định danh). Lặp lại ở IT3191E CK 20222 Q21 (`#0a4211`) và GK 20261 Q5.",
        r"Khoảng cách Manhattan ($L_1$) được dùng cho các thuộc tính kiểu số/liên tục, không dùng cho biến định danh.",
        r"Vì $d_1(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^n |x_i - z_i|$ yêu cầu phép trừ và trị tuyệt đối, nó chỉ có ý nghĩa trên miền số liên tục (hoặc rời rạc có thang đo khoảng/tỷ lệ), còn với biến định danh phải dùng khoảng cách Hamming (đếm số chiều khác nhau).",
        (
            ("Viết công thức Manhattan", r"$d_1(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^n |x_i - z_i|$."),
            ("Thử áp dụng cho biến màu sắc", r"Có thể tính $|\text{Đỏ} - \text{Xanh}|$ hay không?"),
            ("Đối chiếu slide L7 tr. 15–16", r"Liên tục dùng Euclid/Manhattan/Minkowski; định danh/nhị phân dùng Hamming."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 26"),
            sr_exam("it3190-mat-018", 6, "Q21 (#0a4211)"),
            sr_exam("it3190-mat-020", 2, "Câu 5"),
            sr_slide("it3190-mat-011", 15, "Manhattan & Minkowski distances"),
        ],
        ["knn", "manhattan", "distance", "multi-exam"],
        takeaway="Manhattan ($L_1$) và Euclid ($L_2$) dùng cho thuộc tính liên tục; Hamming dùng cho thuộc tính định danh/nhị phân.",
    ),

    make_q(
        "it3190-q-ck211-027", "it3190-tp-kmeans", "single_choice",
        r"Trong phân cụm dữ liệu (clustering), **một cụm (cluster)** là gì?",
        [
            (r"Phép toán làm việc trên cơ sở dữ liệu để biến đổi hoặc đơn giản hóa dữ liệu nhằm chuẩn bị cho thuật toán học máy hoặc khai phá dữ liệu", r"Sai: Đó là **tiền xử lý / chuyển đổi dữ liệu** (`L2`)."),
            (r"Một nhóm các đối tượng giống và khác nhau", r"Sai: Thiếu tiêu chí cốt lõi — các đối tượng trong cùng cụm phải *tương đồng* với nhau và *khác biệt* với các cụm khác."),
            (r"Biểu diễn tượng trưng về các sự kiện hoặc ý tưởng mà từ đó thông tin có thể được trích xuất", r"Sai: Đó là định nghĩa **dữ liệu (data)** (`L1.2` tr. 9)."),
            (r"Một nhóm các đối tượng giống nhau và chúng khác biệt lớn với các đối tượng của nhóm khác", r"Đúng: Nguyên tắc kinh điển của phân cụm — độ tương đồng nội cụm (intra-cluster similarity) cao và độ tương đồng liên cụm (inter-cluster similarity) thấp."),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 7–8 và `L1.2-data-mining.pdf` (`it3190-mat-003`) tr. 17 định nghĩa cụm là nhóm đối tượng giống nhau bên trong và khác biệt rõ với các cụm khác. Lặp lại ở IT3191E CK 20222 Q39 (`#ab0712`).",
        r"Một cụm là nhóm các đối tượng tương đồng với nhau và khác biệt lớn với các đối tượng thuộc cụm khác.",
        r"Mục tiêu phân cụm: tối đa hóa sự tương đồng *trong cùng cụm* (high intra-cluster similarity) và tối thiểu hóa sự tương đồng *giữa các cụm khác nhau* (low inter-cluster similarity).",
        (
            ("Hai tiêu chí vàng của phân cụm", r"So sánh quan hệ giữa 2 điểm **cùng cụm** và 2 điểm **khác cụm**."),
            ("Loại định nghĩa của tiền xử lý & dữ liệu", r"Phép biến đổi chuẩn bị dữ liệu là preprocessing; biểu diễn thô là data."),
            ("Kiểm tra độ chặt chẽ", r"Một cụm tốt có khoảng cách nội cụm nhỏ hay lớn? Khoảng cách liên cụm nhỏ hay lớn?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 27"),
            sr_exam("it3190-mat-018", 12, "Q39 (#ab0712)"),
            sr_slide("it3190-mat-009", 7, "Cluster definition"),
        ],
        ["clustering", "cluster-definition", "multi-exam"],
        takeaway="Cụm tốt = tương đồng nội cụm cao (high intra-cluster) + khác biệt liên cụm lớn (low inter-cluster).",
    ),

    make_q(
        "it3190-q-ck211-028", "it3190-tp-decision-tree-id3", "single_choice",
        r"Với một cây quyết định học được, nhãn phân loại đối với $1$ ví dụ mới được xác định bằng việc duyệt (đi theo) ...",
        [
            (r"một đường đi duy nhất trong cây", r"Đúng: Bắt đầu từ nút gốc, tại mỗi nút trong kiểm tra giá trị thuộc tính tương ứng của ví dụ mới để rẽ vào đúng $1$ nhánh con, kết thúc tại đúng $1$ nút lá chứa nhãn dự đoán."),
            (r"đường đi có độ sâu lớn nhất trong cây", r"Sai: Ví dụ mới có thể dừng ở một nút lá nông nếu thỏa điều kiện rẽ nhánh sớm."),
            (r"tất cả các đường đi trong cây", r"Sai: Các nhánh tại một nút trong loại trừ nhau (phân hoạch miền giá trị thuộc tính), không duyệt tất cả đường đi."),
            (r"đường đi có độ sâu nhỏ nhất trong cây", r"Sai: Đường đi phụ thuộc vào giá trị thuộc tính của ví dụ mới, không tự chọn đường ngắn nhất."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 7–8, 10, 32: mỗi ví dụ đi theo đúng một đường từ nút gốc tới một nút lá (tương ứng một luật hội các điều kiện). Lặp lại trong CẢ 5 ĐỀ CK: 20211 Q28, 20212 Q32, 20221 p.11, 20222 Q30 (`#27df10`), 20242 Q13 (`#96915c`)!",
        r"Phân loại một ví dụ mới bằng cây quyết định chỉ duyệt theo **một đường đi duy nhất** từ nút gốc xuống nút lá.",
        r"Tại mỗi nút trong của cây quyết định, các nhánh con biểu diễn các giá trị/khoảng giá trị rời nhau của thuộc tính kiểm tra. Do đó mỗi ví dụ $\mathbf{x}$ đi qua đúng một đường gốc $\to$ lá duy nhất (và tương đương kích hoạt đúng $1$ luật `IF ... THEN ...`).",
        (
            ("Nhớ ví dụ Play Tennis", r"Với một ngày cụ thể `(Sunny, Hot, High, Weak)`, bạn rẽ mấy nhánh ở nút gốc `Outlook`?"),
            ("Tính loại trừ của nhánh con", r"Một ví dụ có thể vừa `Outlook=Sunny` vừa `Outlook=Rain` cùng lúc không?"),
            ("Từ gốc đến lá", r"Mỗi ví dụ mới kết thúc ở bao nhiêu nút lá trong một cây quyết định đơn lẻ?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 28"),
            sr_exam("it3190-mat-016", 11, "Câu 32"),
            sr_exam("it3190-mat-017", 11, "p.11 (cropped)"),
            sr_exam("it3190-mat-018", 9, "Q30 (#27df10)"),
            sr_exam("it3190-mat-019", 5, "Q13 (#96915c)"),
            sr_slide("it3190-mat-012", 7, "Decision tree representation"),
        ],
        ["decision-tree", "inference", "multi-exam"],
        takeaway="Mỗi cây quyết định phân loại một mẫu bằng đúng **1 đường đi duy nhất** từ gốc tới lá (chi phí $O(\\text{depth})$).",
    ),

    make_q(
        "it3190-q-ck211-029", "it3190-tp-apriori-cars", "true_false",
        r"Giả sử rằng chúng ta có một cơ sở dữ liệu trong đó mỗi giao dịch chứa cả **tên** và **giá** của từng item. Thông tin về **giá** có ảnh hưởng đến chất lượng (kết quả) của thuật toán Apriori chuẩn không?",
        [
            (r"Đúng (True)", r"Sai: Thuật toán Apriori kinh điển không sử dụng thông tin giá hay số lượng — nó chỉ đếm sự xuất hiện nhị phân (có/không) của item trong mỗi giao dịch."),
            (r"Sai (False)", r"Đúng: Apriori chuẩn chỉ dựa trên `support` (tỷ lệ giao dịch *chứa* tập mục) và `confidence` (tỷ lệ giao dịch chứa $X$ đồng thời chứa $Y$), hoàn toàn bỏ qua giá bán của từng item."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 6, 10, 19: giao dịch $t \subseteq I$ là tập hợp các tên mục (nhị phân có/không), `if (c chứa trong t) then c.count += 1`. Không sử dụng thuộc tính giá (trừ các mở rộng ngoài chương trình như high-utility itemset mining). Lặp lại ở CK 20221 p.36/37 (Q39).",
        r"Sai — Apriori chuẩn chỉ xét sự có mặt (nhị phân) của item trong giao dịch, không dùng thông tin giá.",
        r"Trong mô hình luật kết hợp cơ bản (`L12` tr. 6, 10), mỗi giao dịch là một tập con $t \subseteq I$ các mặt hàng. Khi tính $\text{sup}(X) = \frac{|\{t \in \mathcal{T} : X \subseteq t\}|}{|\mathcal{T}|}$ và $\text{conf}(X \to Y) = \frac{\text{sup}(X \cup Y)}{\text{sup}(X)}$, giá cả không hề xuất hiện trong công thức.",
        (
            ("Nhìn đầu vào của Apriori", r"Trong slide `L12`, mỗi giao dịch $t$ được biểu diễn như thế nào?"),
            ("Kiểm tra phép đếm support", r"Một món hàng giá 10.000đ và một món giá 10.000.000đ đều xuất hiện 1 lần trong giao dịch thì tăng `count` lên mấy?"),
            ("Kết luận về Apriori chuẩn", r"Không xuất hiện trong `support` hay `confidence` thì thông tin giá có thay đổi tập luật sinh ra không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 29"),
            sr_exam("it3190-mat-017", 36, "Câu 39"),
            sr_slide("it3190-mat-006", 6, "Transaction database model"),
            sr_slide("it3190-mat-006", 19, "Apriori counting loop"),
        ],
        ["apriori", "association-rules", "true-false", "multi-exam"],
        takeaway="Apriori chuẩn hoạt động trên tập mục nhị phân (có/không xuất hiện), bỏ qua số lượng và giá bán.",
    ),

    make_q(
        "it3190-q-ck211-030", "it3190-tp-apriori-cars", "single_choice",
        r"Trong thực tế chạy thuật toán Apriori trên dữ liệu lớn, tại sao bước tìm tập mục thường xuyên kích thước $2$ ($2$-itemsets) thường là bước khó nhất?",
        [
            (r"Đây luôn là bước bắt buộc để tìm bất kỳ tập mục thường xuyên lớn hơn", r"Sai: Đúng là bắt buộc, nhưng $1$-itemsets cũng bắt buộc — lý do này không giải thích vì sao bước $k=2$ đặc biệt nặng nhất."),
            (r"Với một xác suất cao, nó yêu cầu bộ nhớ lớn nhất so với các loại tập thường xuyên kích thước khác", r"Đúng (tạm tính theo giáo trình MMDS Ch. 6): Từ $|F_1|$ mục phổ biến đơn lẻ, bước nối tạo ra toàn bộ $\binom{|F_1|}{2} = O(|F_1|^2)$ cặp ứng viên $C_2$ mà **chưa có** cắt tỉa tập con nào loại bớt được (vì mọi $1$-subset đã thuộc $F_1$), khiến bộ nhớ lưu bộ đếm cặp thường đạt đỉnh lớn nhất!"),
            (r"Lý do chính là thời gian tính toán lớn", r"Không phải lý do cốt lõi nhất theo MMDS (dù sinh viên CK 20221 p.39 chọn phương án này): nếu đủ RAM thì đếm cặp nhanh, nút thắt lớn nhất ở bước $k=2$ là **bộ nhớ chính (main memory)** để chứa $\binom{|F_1|}{2}$ bộ đếm cặp (từ đó sinh ra thuật toán PCY)."),
        ],
        [1], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL vì slide `L12` không viết nguyên văn câu này. Căn cứ giáo trình chuẩn Leskovec–Rajaraman–Ullman (MMDS Ch. 6, §6.2 'Market-Basket Model & A-Priori'): bước tìm frequent pairs (k=2) khó nhất do số lượng cặp ứng viên C_2 = |F_1|*(|F_1|-1)/2 thường chiếm bộ nhớ chính lớn nhất. Lưu ý: bài làm sinh viên CK 20221 p.39 (Q9, chưa chấm) tick phương án 'thời gian tính toán lớn'.",
        r"Bước tìm $2$-itemsets thường khó nhất vì số cặp ứng viên $|C_2| = \binom{|F_1|}{2}$ (không cắt tỉa được) thường đạt đỉnh tiêu thụ **bộ nhớ** lớn nhất.",
        r"Ở $k=2$, từ tập $F_1$ gồm $m$ mục phổ biến, mọi cặp $\{i, j\} \subseteq F_1$ đều có cả hai tập con kích thước $1$ là phổ biến nên phép xén (prune) của Apriori không loại được cặp nào: $|C_2| = \frac{m(m-1)}{2}$ tăng bậc hai. Với $k \ge 3$, phần lớn cặp đã bị lọc khỏi $F_2$ nên $|C_k|$ thường giảm mạnh. Vì vậy lưu trữ bộ đếm cho $C_2$ trong RAM thường là đỉnh điểm tiêu tốn bộ nhớ.",
        (
            ("Tính kích thước C_2", r"Nếu có $m = |F_1| = 10^5$ mặt hàng phổ biến, số cặp ứng viên $|C_2| = \binom{m}{2}$ xấp xỉ bao nhiêu?"),
            ("Kiểm tra bước cắt tỉa ở k=2", r"Ở $k=2$, mọi tập con $1$-itemset của $\{i, j\}$ ($i, j \in F_1$) đều đã phổ biến — bước prune có loại được ứng viên nào không?"),
            ("Tài nguyên cạn trước", r"Để lưu $\sim 5 \times 10^9$ biến đếm (4 byte/biến $\approx 20\text{ GB}$), tài nguyên nào bị quá tải đầu tiên?"),
        ),
        "ADVANCED", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 30"),
            sr_exam("it3190-mat-017", 39, "Câu 9"),
            sr_slide("it3190-mat-006", 19, "Apriori candidate C_k counting"),
        ],
        ["apriori", "2-itemsets", "memory-bottleneck", "multi-exam"],
        pitfalls=["Chọn 'thời gian tính toán lớn' (như dấu chọn sinh viên trong CK 20221 p.39) thay vì **bộ nhớ lớn nhất** để lưu $\\binom{|F_1|}{2}$ bộ đếm cặp."],
        takeaway=r"$|C_2| = \binom{|F_1|}{2}$ không được cắt tỉa nên thường tạo đỉnh bộ nhớ lớn nhất trong Apriori.",
    ),

    make_q(
        "it3190-q-ck211-031", "it3190-tp-decision-tree-id3", "multiple_choice",
        r"Trong giải thuật học cây quyết định ID3, hàm đánh giá Information Gain có xu hướng ...",
        [
            (r"đẩy các thuộc tính có độ giảm ít hơn về mức độ hỗn tạp về phía gần hơn các nút lá", r"Đúng: Vì các thuộc tính giảm Entropy nhiều nhất đã được chọn trước ở các tầng trên, các thuộc tính giảm hỗn tạp ít hơn sẽ chỉ được xét ở các tầng sâu hơn (gần nút lá)."),
            (r"đẩy các thuộc tính có độ giảm nhiều hơn về mức độ hỗn tạp về phía gần hơn nút gốc", r"Đúng: ID3 tìm kiếm tham lam từ trên xuống (top-down greedy), luôn chọn thuộc tính có $\text{Gain}(S, A)$ **lớn nhất** (giảm Entropy/độ hỗn tạp nhiều nhất) đặt ở nút gốc và các tầng gần gốc."),
            (r"đẩy các thuộc tính có độ giảm ít hơn về mức độ hỗn tạp về phía gần hơn nút gốc", r"Sai: Ngược với chiến lược chọn `argmax Gain(S, A)` của ID3."),
            (r"đẩy các thuộc tính có độ giảm nhiều hơn về mức độ hỗn tạp về phía gần hơn các nút lá", r"Sai: Thuộc tính giảm hỗn tạp nhiều nhất được ưu tiên ở gần nút gốc để cây nhỏ/ngắn nhất có thể (`L8` tr. 24–25)."),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 13, 17, 23–25: ID3 ưu tiên tham lam thuộc tính có Information Gain cao nhất (độ giảm Entropy lớn nhất) đặt gần nút gốc, dẫn đến thuộc tính giảm ít hơn nằm gần nút lá (inductive bias: cây ngắn + IG cao ở gần gốc).",
        r"Information Gain đặt các thuộc tính giảm độ hỗn tạp **nhiều** ở gần **nút gốc**, và giảm **ít** ở gần **nút lá**.",
        r"ID3 xây dựng cây theo chiến lược tham lam từ gốc xuống lá: ở mỗi nút, chọn $A^* = \arg\max_A \big[H(S) - \sum_v \frac{|S_v|}{|S|} H(S_v)\big]$. Hai hệ quả tương đương là thuộc tính phân tách mạnh nằm gần gốc và thuộc tính yếu hơn bị đẩy xuống gần lá.",
        (
            ("Nhớ ý nghĩa Information Gain", r"$\text{Gain}(S, A) = H(S) - H(S|A)$ đo **độ giảm** độ hỗn tạp (Entropy) sau khi chia theo $A$."),
            ("ID3 chọn max hay min Gain ở nút gốc?", r"ID3 chọn thuộc tính có Gain **lớn nhất** tại nút gốc."),
            ("Chú ý câu chọn nhiều đáp án", r"Hai mệnh đề 'mạnh $\to$ gần gốc' và 'yếu $\to$ gần lá' có cùng một chiều logic hay trái chiều?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 31"),
            sr_slide("it3190-mat-012", 17, "Information Gain"),
            sr_slide("it3190-mat-012", 25, "ID3 inductive bias"),
        ],
        ["decision-tree", "id3", "information-gain", "inductive-bias"],
        takeaway="Inductive bias của ID3: ưu tiên cây ngắn và đặt thuộc tính có Information Gain cao ở gần nút gốc.",
    ),

    make_q(
        "it3190-q-ck211-032", "it3190-tp-dim-reduction-discretization", "single_choice",
        r"Rời rạc hóa dữ liệu (Data discretization) là gì?",
        [
            (r"Chuyển đổi dữ liệu từ liên tục thành rời rạc", r"Đúng: Chia miền giá trị số liên tục thành một số hữu hạn các khoảng/nhãn rời rạc (ví dụ tuổi $\to$ Young/Medium/Old, dùng trong `L2` tr. 18 và xử lý thuộc tính liên tục ở `L8` tr. 33)."),
            (r"Tìm ngoại lai (outliers)", r"Sai: Đó là tác vụ phát hiện ngoại lai / làm sạch nhiễu (`L1.2` tr. 16, `L2` tr. 12)."),
            (r"Chuyển đổi dữ liệu từ rời rạc thành liên tục", r"Sai: Ngược chiều hoàn toàn với khái niệm rời rạc hóa."),
            (r"Mở rộng dữ liệu (scale up data)", r"Sai: Rời rạc hóa nằm trong nhóm chiến lược **giảm kích thước / giảm số giá trị** dữ liệu (`L2` tr. 18)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 18 và `L8-random-forests.pdf` (`it3190-mat-012`) tr. 33: 'Rời rạc hóa: chuyển đổi thành các thuộc tính có giá trị rời rạc' (từ liên tục). Lặp lại ở CK 20221 p.23/24 (Q35) và IT3191E CK 20222 Q6 (`#c96b71`).",
        r"Rời rạc hóa (discretization) là quá trình chuyển đổi thuộc tính từ dạng **liên tục** sang dạng **rời rạc**.",
        r"Nhiều thuật toán (như ID3 hay Apriori cơ bản) làm việc trực tiếp trên thuộc tính rời rạc. Rời rạc hóa chia miền giá trị liên tục $[a, b]$ thành các khoảng bằng các ngưỡng cắt (thresholds), giúp giảm số giá trị riêng biệt và tăng tính tổng quát.",
        (
            ("Đọc đúng gốc từ tiếng Anh", r"*Discretize* = biến thành *discrete* (rời rạc)."),
            ("Ví dụ thực tế", r"Chuyển `Điểm số` $\in [0, 10]$ thành `{F, D, C, B, A}` là chuyển từ dạng nào sang dạng nào?"),
            ("Đích đến của phép biến đổi", r"Đích là *rời rạc* (discrete), vậy nguồn là *liên tục* (continuous)."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 5, "Câu 32"),
            sr_exam("it3190-mat-017", 23, "Câu 35"),
            sr_exam("it3190-mat-018", 2, "Q6 (#c96b71)"),
            sr_slide("it3190-mat-007", 18, "Discretization"),
            sr_slide("it3190-mat-012", 33, "Continuous attributes in ID3"),
        ],
        ["preprocessing", "discretization", "multi-exam"],
        takeaway="Discretization: continuous $\\to$ discrete (ví dụ đặt ngưỡng tách thuộc tính liên tục cho ID3).",
    ),

    make_q(
        "it3190-q-ck211-033", "it3190-tp-apriori-cars", "single_choice",
        r"Cho trước các tập mục kích thước $2$ ($2$-itemsets) và tổng số hỗ trợ (`support count`) của chúng như trong bảng sau. Nếu ngưỡng `support count` tối thiểu là **$6$**, theo thuật toán Apriori, tập mục $3$-itemset nào sau đây **chắc chắn không phải** là tập mục thường xuyên?",
        [
            (r"$\{i_2, i_3, i_4\}$", r"Sai: Cả ba tập con kích thước $2$ đều thường xuyên: $\{i_2,i_3\}=6 \ge 6$, $\{i_2,i_4\}=9 \ge 6$, $\{i_3,i_4\}=6 \ge 6$. Nó là ứng viên hợp lệ trong $C_3$ (có thể thường xuyên)."),
            (r"$\{i_1, i_2, i_4\}$", r"Đúng: Chứa tập con $\{i_1, i_4\}$ có $\text{count} = 4 < 6$ (không thường xuyên). Theo tính chất Apriori (đóng xuống), mọi siêu tập chứa $\{i_1, i_4\}$ đều có $\text{count} \le 4 < 6$, nên chắc chắn bị cắt tỉa!"),
            (r"Tất cả các tập mục kích thước $3$ ($3$-itemsets)", r"Sai: $\{i_1, i_2, i_3\}$ và $\{i_2, i_3, i_4\}$ đều thỏa điều kiện mọi $2$-subset có count $\ge 6$, chưa thể khẳng định chúng không thường xuyên khi chưa quét lại dữ liệu."),
            (r"$\{i_1, i_2, i_3\}$", r"Sai: Cả ba $2$-subset đều $\ge 6$: $\{i_1,i_2\}=6$, $\{i_1,i_3\}=7$, $\{i_2,i_3\}=6$. Nó vẫn được giữ làm ứng viên $C_3$."),
        ],
        [1], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Xác minh từng số trong ảnh gốc `it3190-fig-ck211-p06-01.png` (`{i1,i2}:6, {i1,i3}:7, {i1,i4}:4, {i2,i3}:6, {i2,i4}:9, {i3,i4}:6`) và kiểm chứng bằng Python (`math-verification.py: apriori-ck211-q33`, `scriptVerified=true`). Căn cứ thuộc tính Apriori slide `L12` tr. 14, 20.",
        r"$\{i_1, i_2, i_4\}$ chắc chắn **không** phải tập mục thường xuyên vì chứa tập con $\{i_1, i_4\}$ chỉ có `count = 4 < 6`.",
        r"Theo **thuộc tính Apriori** (*downward closure* / phản đơn điệu): nếu một tập $X$ là thường xuyên thì **mọi** tập con $s \subset X$ cũng phải thường xuyên ($\text{count}(X) \le \text{count}(s)$). Đảo lại, chỉ cần $1$ tập con không thường xuyên ($< 6$), $X$ chắc chắn không thường xuyên và bị xén ngay trong `candidate-gen`.",
        (
            ("Lọc F_2 trước", r"Với ngưỡng `min_sup_count = 6`, những $2$-itemset nào trong bảng có `Count < 6`?"),
            ("Nhớ thuộc tính Apriori", r"Nếu tập con $\{i_1, i_4\}$ chỉ xuất hiện $4$ lần, thì một tập lớn hơn chứa nó có thể xuất hiện $\ge 6$ lần không?"),
            ("Kiểm tra từng 3-itemset", r"Tập $3$-itemset nào trong các phương án có chứa cặp $\{i_1, i_4\}$?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 33"),
            sr_slide("it3190-mat-006", 14, "Apriori property"),
            sr_slide("it3190-mat-006", 20, "Candidate pruning"),
        ],
        ["apriori", "pruning", "hand-calculation", "frequent-itemset"],
        calc_steps=[
            r"Lọc $F_2$ với $\text{min\_sup\_count} = 6$: giữ $\{i_1,i_2\}(6), \{i_1,i_3\}(7), \{i_2,i_3\}(6), \{i_2,i_4\}(9), \{i_3,i_4\}(6)$; **loại** $\{i_1, i_4\}(4 < 6)$.",
            r"Kiểm tra $\{i_1, i_2, i_3\}$: các $2$-subset là $\{i_1,i_2\}(6), \{i_1,i_3\}(7), \{i_2,i_3\}(6)$ — đều $\ge 6$ (giữ trong $C_3$).",
            r"Kiểm tra $\{i_2, i_3, i_4\}$: các $2$-subset là $\{i_2,i_3\}(6), \{i_2,i_4\}(9), \{i_3,i_4\}(6)$ — đều $\ge 6$ (giữ trong $C_3$).",
            r"Kiểm tra $\{i_1, i_2, i_4\}$: chứa $\{i_1, i_4\}(4 < 6) \Rightarrow \text{count}(\{i_1,i_2,i_4\}) \le 4 < 6 \Rightarrow$ **chắc chắn KHÔNG thường xuyên** (bị cắt tỉa).",
        ],
        pitfalls=[r"Lầm tưởng `count = 6` bị loại — điều kiện thường xuyên là **$\ge \text{minsup}$** (`>= 6` là giữ lại!)."],
        takeaway=r"Apriori property: $\text{count}(A \cup B) \le \min(\text{count}(A), \text{count}(B))$. Thấy $1$ tập con $< \text{minsup}$ là loại ngay!",
        script_verified=True,
        figures=[FIG_APRIORI_CK211],
        table_data={
            "title": "Bảng support count của các 2-itemsets (CK 20211 — Câu 33)",
            "headers": ["2-itemset", "Count"],
            "rows": [
                ["{i1, i2}", 6],
                ["{i1, i3}", 7],
                ["{i1, i4}", 4],
                ["{i2, i3}", 6],
                ["{i2, i4}", 9],
                ["{i3, i4}", 6],
            ],
        },
        disable_shuffle=True,
    ),

    make_q(
        "it3190-q-ck211-034", "it3190-tp-ols-regression", "single_choice",
        r"Phương pháp bình phương tối thiểu (OLS) học một hàm $f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n x_n$ từ một tập học có cỡ $M$ bằng cách tìm vector $\mathbf{w}^* = (w_0^*, w_1^*, \dots, w_n^*)$, trong đó:",
        [
            (r"$\mathbf{w}^* = \arg\min_{\mathbf{w}} \sum_{i=1}^{M} (y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2 + \lambda \|\mathbf{w}\|_2^2$", r"Sai: Đây là hàm mục tiêu của **Hồi quy Ridge** (có thêm số hạng điều chuẩn $L_2$: $\lambda \|\mathbf{w}\|_2^2$, `L3` tr. 15)."),
            (r"$\mathbf{w}^* = \arg\min_{\mathbf{w}} \sum_{i=1}^{M} (y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})$", r"Sai: Thiếu dấu **bình phương** — nếu không bình phương, sai số dương và âm triệt tiêu nhau (và hàm không bị chặn dưới khi $w_0 \to +\infty$)."),
            (r"$\mathbf{w}^* = \arg\min_{\mathbf{w}} \sum_{i=1}^{M} (y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2$", r"Đúng: OLS cực tiểu hóa tổng bình phương phần dư $\text{RSS}(\mathbf{w}) = \sum_{i=1}^M (y_i - f(\mathbf{x}_i))^2$ không kèm số hạng phạt (`L3` tr. 10–11)."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 11 (Eq. 1): $\mathbf{w}^* = \arg\min_{\mathbf{w}} \sum_{i=1}^M (y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2$. Lặp lại ở CK 20212 Q11 và CK 20242 Q24 (`#2692a2`).",
        r"OLS tìm $\mathbf{w}^*$ cực tiểu hóa tổng bình phương sai số (RSS) không điều chuẩn.",
        r"Ba biểu thức đại diện cho ba dạng khác nhau: (1) tổng phần dư có dấu (không bình phương — sai), (2) tổng bình phương phần dư $\text{RSS}$ (**OLS** — đúng), và (3) $\text{RSS} + \lambda \|\mathbf{w}\|_2^2$ (**Ridge regression**).",
        (
            ("Đọc đúng tên phương pháp", r"*Bình phương tối thiểu* (*Ordinary Least Squares*) — bắt buộc phải có lũy thừa bậc mấy?"),
            ("Phân biệt OLS với Ridge", r"OLS **không** có thành phần phạt $\lambda \|\mathbf{w}\|_2^2$."),
            ("Kiểm tra mũ 2", r"Chọn biểu thức có dấu ngoặc bình phương $(\dots)^2$ và không có $\lambda$."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 34"),
            sr_exam("it3190-mat-016", 4, "Câu 11"),
            sr_exam("it3190-mat-019", 8, "Q24 (#2692a2)"),
            sr_slide("it3190-mat-008", 11, "OLS Eq. (1)"),
        ],
        ["linear-regression", "ols", "rss", "formula", "multi-exam"],
        takeaway=r"OLS = $\min \text{RSS}$; Ridge = $\min (\text{RSS} + \lambda \|\mathbf{w}\|_2^2)$; LASSO = $\min (\text{RSS} + \lambda \|\mathbf{w}\|_1)$.",
    ),

    make_q(
        "it3190-q-ck211-035", "it3190-tp-knn-algorithm", "multiple_choice",
        r"Đối với giải thuật học láng giềng gần nhất (k-NN), điều gì xảy ra nếu sử dụng một số lượng **rất lớn** các láng giềng gần nhất ($k$ quá lớn) để đưa ra dự đoán?",
        [
            (r"Kết quả dự đoán sẽ có xu hướng trở nên chính xác hơn", r"Sai: $k$ quá lớn làm mờ ranh giới cục bộ, gom cả những điểm rất xa thuộc lớp khác vào tập láng giềng nên độ chính xác giảm mạnh."),
            (r"Kết quả dự đoán sẽ có xu hướng là hiển nhiên (trivial)", r"Đúng: Khi $k \to N$ (cỡ toàn bộ tập học), k-NN luôn trả về cùng một kết quả cho mọi đầu vào mới — lớp đa số toàn cục (phân lớp) hoặc trung bình toàn cục $\bar{y}$ (hồi quy)."),
            (r"Giải thuật học láng giềng gần nhất sẽ có xu hướng học quá khớp (overfitting)", r"Sai: Quá khớp (nhạy cảm với nhiễu, ranh giới phức tạp) xảy ra khi $k$ **rất nhỏ** (vd: $k = 1$), không phải $k$ rất lớn."),
            (r"Giải thuật học láng giềng gần nhất sẽ có xu hướng học chưa khớp (underfitting)", r"Đúng: Ranh giới quyết định trở nên quá mượt/đơn giản, không nắm bắt được cấu trúc dữ liệu $\Rightarrow$ bias cao, underfitting."),
        ],
        [1, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 13: phân tích lựa chọn $k$ — $k$ quá nhỏ nhạy cảm nhiễu (overfitting), $k$ rất lớn làm mờ cấu trúc cục bộ, tiến tới dự đoán tầm thường/hiển nhiên (lớp đa số) và underfitting. Lặp lại ở CK 20212 Q19 và IT3191E CK 20222 Q19 (`#c6c360`).",
        r"Khi $k$ rất lớn, k-NN có xu hướng **underfitting** và cho dự đoán **hiển nhiên (trivial)** (lớp đa số / trung bình toàn tập).",
        r"Xét giới hạn $k = M$ (toàn bộ tập huấn luyện): với mọi điểm truy vấn $\mathbf{z}$, tập $k$ láng giềng gần nhất đều là toàn bộ $D$. Vì vậy mô hình dự đoán hằng số (lớp có tần suất lớn nhất) bất kể $\mathbf{z}$ ở đâu — đây vừa là dự đoán hiển nhiên (trivial) vừa là underfitting cực độ.",
        (
            ("Thử giới hạn k = M", r"Giả sử tập học có $M = 100$ điểm (60 lớp A, 40 lớp B) và ta chọn $k = 100$. Mọi điểm mới được dự đoán lớp nào?"),
            ("Kiểm tra độ phức tạp ranh giới", r"Tăng $k$ làm ranh giới quyết định của k-NN mượt/đơn giản hơn hay phức tạp/gấp khúc hơn?"),
            ("Nhớ chọn đủ 2 đáp án", r"Ngoài xu hướng underfitting, hàm dự đoán hằng số (luôn ra lớp đa số) còn có tính chất gì?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 35"),
            sr_exam("it3190-mat-016", 7, "Câu 19"),
            sr_exam("it3190-mat-018", 6, "Q19 (#c6c360)"),
            sr_slide("it3190-mat-011", 13, "Choosing k in k-NN"),
        ],
        ["knn", "underfitting", "hyperparameter-k", "multi-exam"],
        pitfalls=["Đảo ngược chiều của $k$: trong k-NN, $k$ **nhỏ** = phức tạp (overfit), $k$ **lớn** = đơn giản (underfit) — NGƯỢC với $k$ trong K-means!"],
        takeaway="k-NN: $k$ nhỏ $\\to$ overfitting; $k$ lớn $\\to$ underfitting + dự đoán hiển nhiên (lớp đa số).",
    ),

    make_q(
        "it3190-q-ck211-036", "it3190-tp-mlp-backprop", "single_choice",
        r"Một mạng nơ-ron nhân tạo (với hàm kích hoạt phi tuyến) có thể được coi là một hàm phi tuyến. Hàm phi tuyến đó phi tuyến theo đại lượng nào?",
        [
            (r"Cả tín hiệu đầu vào $\mathbf{x}$ và bộ trọng số $\mathbf{w}$", r"Đúng: Với $\hat{y} = g_2\!\big(\mathbf{W}^{(2)} g_1(\mathbf{W}^{(1)}\mathbf{x} + \mathbf{b}^{(1)}) + \mathbf{b}^{(2)}\big)$ ($g_1, g_2$ phi tuyến), đầu ra là hàm **phi tuyến** theo cả vector đầu vào $\mathbf{x}$ lẫn bộ tham số trọng số $\mathbf{w}$ (nên bài toán tối ưu lỗi không lồi)."),
            (r"Chỉ bộ trọng số $\mathbf{w}$", r"Sai: Ngoài phi tuyến theo $\mathbf{w}$, mạng còn phi tuyến theo $\mathbf{x}$ — nhờ đó mới học được ranh giới quyết định phi tuyến (như bài toán XOR)."),
            (r"Chỉ tín hiệu đầu vào $\mathbf{x}$", r"Sai: Khác với hồi quy tuyến tính dùng đặc trưng cơ sở $\mathbf{w}^T \phi(\mathbf{x})$ (phi tuyến theo $\mathbf{x}$ nhưng tuyến tính theo $\mathbf{w}$), mạng nơ-ron còn phi tuyến theo cả trọng số $\mathbf{w}$."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L10-neural-network.pdf` (`it3190-mat-004`) tr. 11–13, 29–31: MLP là phép hợp thành các hàm kích hoạt phi tuyến (Sigmoid, Tanh, ReLU) trên tổ hợp tuyến tính $\mathbf{w}^T \mathbf{x}$, do đó phi tuyến theo cả $\mathbf{x}$ và $\mathbf{w}$. Lặp lại ở IT3191E CK 20222 Q36 (`#59f1a9`).",
        r"Một mạng nơ-ron nhiều tầng (kích hoạt phi tuyến) là hàm phi tuyến theo **cả** đầu vào $\mathbf{x}$ và bộ trọng số $\mathbf{w}$.",
        r"Ví dụ ngay với 1 nơ-ron Sigmoid $\sigma(w_1 x_1 + w_0) = \frac{1}{1 + e^{-(w_1 x_1 + w_0)}}$, biểu thức không tuyến tính theo $x_1$ và cũng không tuyến tính theo $(w_0, w_1)$. Sự phi tuyến theo $\mathbf{w}$ giải thích tại sao MLP không có nghiệm đóng như OLS và hàm lỗi có nhiều cực tiểu cục bộ.",
        (
            ("Thử với 1 nơ-ron Sigmoid", r"Viết $f(x; w) = \frac{1}{1 + e^{-wx}}$. Nếu cố định $w$, $f$ có tuyến tính theo $x$ không?"),
            ("Cố định x, xét theo w", r"Nếu cố định $x$, $f(x; w) = \frac{1}{1+e^{-wx}}$ có tuyến tính theo $w$ không?"),
            ("So sánh với hồi quy đa thức", r"Hồi quy đa thức $w_0 + w_1 x + w_2 x^2$ chỉ phi tuyến theo $x$ (tuyến tính theo $w$); MLP phi tuyến theo mấy phía?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 36"),
            sr_exam("it3190-mat-018", 11, "Q36 (#59f1a9)"),
            sr_slide("it3190-mat-004", 29, "MLP architecture"),
        ],
        ["neural-network", "mlp", "non-linearity", "multi-exam"],
        takeaway="MLP phi tuyến theo $\\mathbf{x}$ (tạo ranh giới quyết định phi tuyến) VÀ phi tuyến theo $\\mathbf{w}$ (hàm mất mát không lồi).",
    ),

    make_q(
        "it3190-q-ck211-037", "it3190-tp-hard-soft-svm", "single_choice",
        r"Nhắc lại hàm mục tiêu của soft-margin SVM có dạng $\|\mathbf{w}\|^2 + C \sum_i \xi_i$. Giảm giá trị của $C$ có thể dẫn đến điều gì? *(Lưu ý: Đề gốc Moodle dùng nút chọn một `Select one`, nhưng có hai hệ quả cùng đúng về mặt toán học — xem đối chiếu)*",
        [
            (r"Tăng khả năng overfitting", r"Sai: Giảm $C$ tăng cường hiệu chỉnh (ưu tiên tối thiểu hóa $\|\mathbf{w}\|^2$, mở rộng lề), nên **giảm** overfitting chứ không tăng."),
            (r"Giảm khả năng overfitting", r"ĐÚNG về toán học: Giảm $C$ tương đương tăng hệ số điều chuẩn $\lambda \propto 1/C$ (`L11` tr. 27), ưu tiên lề rộng hơn và chấp nhận một số vi phạm lề trên tập học $\Rightarrow$ giảm overfitting."),
            (r"Ít nhạy cảm với ngoại lai (outliers)", r"ĐÚNG về toán học: Giảm $C$ giảm trọng số phạt trên $\xi_i$ của các điểm nhiễu/ngoại lai (và hạ trần $\alpha_i \le C$ trong bài toán đối ngẫu `L11` tr. 32), nên siêu phẳng **ít bị kéo lệch** bởi ngoại lai hơn. (Bài làm sinh viên CK 20221 p.38 tick phương án này)."),
            (r"Lề nhỏ hơn", r"Sai: Giảm $C$ ưu tiên giảm $\|\mathbf{w}\|^2$, dẫn đến lề $\frac{2}{\|\mathbf{w}\|}$ **lớn hơn** (rộng hơn)."),
        ],
        [], "CONFLICTING", "CONFLICTING_SOURCES",
        r"Đánh dấu CONFLICTING (không auto-grade): đã kiểm tra trực tiếp ảnh gốc `ck-20211` Q37 (xref=51) và `ck-20221` p.38 (Q15) — CẢ HAI đều để radio `Select one:`, nhưng cả 'giảm khả năng overfitting' VÀ 'ít nhạy cảm với ngoại lai (outliers)' đều ĐÚNG về mặt toán học (theo `L11` tr. 27, 32, khi $C$ giảm: $\|\mathbf{w}\|$ giảm -> lề rộng hơn -> giảm overfitting, đồng thời phạt $C\xi_i$ nhỏ hơn & chặn trên $\alpha_i \le C$ nhỏ hơn -> ít nhạy cảm ngoại lai hơn). Không chọn bừa 1 đáp án làm chân lý duy nhất.",
        r"Cả *'giảm khả năng overfitting'* và *'ít nhạy cảm với ngoại lai'* đều đúng khi giảm $C$; đề gốc Moodle lại cấu hình chọn $1$ nên không chấm tự động.",
        r"Viết lại hàm mục tiêu soft-margin SVM: $\min \frac{1}{C}\|\mathbf{w}\|^2 + \sum_i \xi_i$ (tương đương $\lambda = \frac{1}{C}$ trong `L11` tr. 27) và đối ngẫu $0 \le \alpha_i \le C$ (`L11` tr. 32). Khi giảm $C$: (1) lề $2/\|\mathbf{w}\|$ rộng ra, mô hình mượt hơn $\to$ **giảm overfitting**; (2) ảnh hưởng của từng điểm ngoại lai bị chặn bởi $\alpha_i \le C$ $\to$ **ít nhạy cảm với ngoại lai**.",
        (
            ("Chuyển về dạng regularization", r"Chia hai vế mục tiêu cho $C$: $\frac{1}{C}\|\mathbf{w}\|^2 + \sum_i \xi_i$. Giảm $C$ làm $\frac{1}{C}$ tăng hay giảm?"),
            ("Kiểm tra độ rộng lề", r"$\|\mathbf{w}\|$ nhỏ đi thì độ rộng lề $\frac{2}{\|\mathbf{w}\|}$ rộng ra hay hẹp lại?"),
            ("Phát hiện hai hệ quả đúng", r"Lề rộng và phạt $C\xi_i$ nhẹ vừa giảm overfitting vừa giảm ảnh hưởng của điểm ngoại lai (nhiễu)."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 37"),
            sr_exam("it3190-mat-017", 38, "Câu 15"),
            sr_slide("it3190-mat-005", 27, "Soft-margin objective"),
            sr_slide("it3190-mat-005", 32, "Box constraint 0 <= alpha_i <= C"),
        ],
        ["svm", "soft-margin", "hyperparameter-c", "conflicting", "multi-exam"],
        competing=[
            {
                "optionIds": ["opt-b"],
                "sourceLabel": "Slide L11 tr. 27 — Hiệu chỉnh lambda = 1/C trong Hinge loss",
                "materialId": "it3190-mat-005",
                "pdfPage": 27,
                "rationale": "Giảm C tương đương tăng hệ số hiệu chỉnh lambda -> ưu tiên tối thiểu hóa ||w||^2, mở rộng lề, giảm khả năng overfitting (đối xứng với câu C=100 gây overfitting).",
            },
            {
                "optionIds": ["opt-c"],
                "sourceLabel": "Slide L11 tr. 32 & bài làm sinh viên CK 20221 p.38 (Q15)",
                "materialId": "it3190-mat-017",
                "pdfPage": 38,
                "rationale": "Giảm C hạ thấp phạt C*xi_i và chặn trên alpha_i <= C nên các điểm nhiễu/ngoại lai ít kéo lệch siêu phẳng; sinh viên CK 20221 chọn phương án này.",
            },
        ],
        pitfalls=["Tin rằng chỉ có một trong hai hệ quả đúng — thực chất khi gặp câu nhiều lựa chọn (`Select one or more`), hãy chọn **cả hai**!"],
        takeaway=r"Soft-margin SVM: $C \downarrow \implies$ lề rộng hơn, lỗi train tăng, giảm overfitting, và ít nhạy cảm với ngoại lai hơn.",
    ),

    make_q(
        "it3190-q-ck211-038", "it3190-tp-kmeans", "multiple_choice",
        r"Thuật toán phân cụm K-means có những tính chất nào sau đây?",
        [
            (r"Có thể hội tụ tới các cụm (nghiệm) khác nhau, phụ thuộc vào cách khởi tạo tâm cụm", r"Đúng: Slide `L4-5` tr. 21–22 chỉ rõ K-means rất nhạy cảm với hạt nhân ban đầu (initial centroids) và có thể dừng ở các cực tiểu địa phương khác nhau."),
            (r"Luôn hội tụ tới một cách phân cụm duy nhất", r"Sai: Vì hàm mục tiêu K-means không lồi, các cách khởi tạo khác nhau thường cho các nghiệm khác nhau."),
            (r"Nhạy cảm với dữ liệu ngoại lai (outliers)", r"Đúng: Slide `L4-5` tr. 19–20 chứng minh một vài điểm ngoại lai xa tâm sẽ kéo lệch mạnh giá trị trung bình (centroid) và làm biến dạng cụm."),
        ],
        [0, 2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 19–22 liệt kê trực tiếp hai nhược điểm kinh điển của K-means: nhạy cảm với ngoại lai và phụ thuộc hạt nhân khởi tạo. Lặp lại ở CK 20212 Q36.",
        r"K-means phụ thuộc vào khởi tạo tâm cụm (có thể hội tụ tới nhiều nghiệm khác nhau) và nhạy cảm với ngoại lai.",
        r"Tâm cụm của K-means là **trung bình cộng** (*mean*) — thống kê cực nhạy cảm với ngoại lai (outliers). Đồng thời cập nhật xen kẽ chỉ giảm đơn điệu SSE tới cực tiểu địa phương nên kết quả phụ thuộc mạnh vào bộ tâm khởi tạo.",
        (
            ("Nhớ 2 mệnh đề đối lập", r"'Hội tụ tới các nghiệm khác nhau' và 'luôn hội tụ tới một cách phân cụm duy nhất' không thể cùng đúng."),
            ("Nhớ cách tính tâm cụm", r"Trung bình cộng (`mean`) bị ảnh hưởng ra sao nếu thêm $1$ điểm tọa độ $(1000, 1000)$ vào cụm?"),
            ("Nhớ lại câu K-means 3 điểm A,B,C", r"Khởi tạo ở $(A,B)$ ra $\{A\},\{B,C\}$, còn khởi tạo ở $(A,C)$ ra $\{A,B\},\{C\}$."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 6, "Câu 38"),
            sr_exam("it3190-mat-016", 12, "Câu 36"),
            sr_slide("it3190-mat-009", 19, "K-means outlier sensitivity"),
            sr_slide("it3190-mat-009", 21, "K-means initial centroids"),
        ],
        ["k-means", "outliers", "initialization", "multi-exam"],
        takeaway="3 nhược điểm lớn của K-means (slide L4–5): phải chọn trước $k$, phụ thuộc tâm khởi tạo, nhạy cảm với ngoại lai & cụm không hình cầu.",
    ),

    make_q(
        "it3190-q-ck211-039", "it3190-tp-perceptron-activations", "true_false",
        r"**Tất cả** các mạng nơ-ron đều tính toán các hàm phi tuyến theo bộ tham số của nó?",
        [
            (r"Đúng (True)", r"Sai: Đây là bẫy từ khóa *'Tất cả'*! Phản ví dụ: một mạng nơ-ron 1 tầng không có hàm kích hoạt phi tuyến (dùng hàm đồng nhất $g(z) = z$) tính $f(\mathbf{x}; \mathbf{w}) = w_0 + \sum_i w_i x_i$, là hàm **tuyến tính** theo cả $\mathbf{w}$ và $\mathbf{x}$. (Lưu ý: sinh viên CK 20221 p.21/p.32 tick nhầm True)."),
            (r"Sai (False)", r"Đúng: Không phải *tất cả* — mạng đơn tầng với hàm kích hoạt tuyến tính $g(z) = z$ (linear unit / ADALINE) tính hàm tuyến tính theo bộ trọng số $\mathbf{w}$."),
        ],
        [1], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Chứng minh bằng phản ví dụ toán học: mạng nơ-ron 1 tầng dùng hàm kích hoạt tuyến tính $Out(net) = net = w_0 + \sum_{i=1}^m w_i x_i$ (`L10` tr. 8, tr. 26 linear unit cho Gradient Descent) là hàm tuyến tính theo bộ tham số $\mathbf{w}$. Lưu ý: dấu chọn sinh viên (chưa chấm) trong CK 20221 p.21 (Q3) và p.32 (Q21) chọn nhầm True!",
        r"**Sai** — vì mạng nơ-ron đơn tầng với hàm kích hoạt tuyến tính (linear unit, `L10` tr. 26) tính một hàm **tuyến tính** theo bộ tham số $\mathbf{w}$.",
        r"Trong chính slide `L10-neural-network.pdf` tr. 26, phần Gradient Descent xét nơ-ron tuyến tính $Out(\mathbf{x}) = \mathbf{w}^T \mathbf{x}$ (không hàm kích hoạt phi tuyến). Ngoài ra ngay cả mạng 2 tầng tuyến tính $y = \mathbf{w}_2^T \mathbf{W}_1 \mathbf{x}$ thì phi tuyến (song tuyến) theo $(\mathbf{W}_1, \mathbf{w}_2)$ nhưng tuyến tính theo $\mathbf{x}$; còn mạng 1 tầng tuyến tính thì tuyến tính theo **cả** $\mathbf{w}$ và $\mathbf{x}$ — đủ bác bỏ mệnh đề lượng từ toàn称 *'Tất cả'*.",
        (
            ("Chú ý từ khóa lượng từ", r"Mệnh đề có từ **'Tất cả'** — chỉ cần tìm $1$ phản ví dụ duy nhất là đủ kết luận Sai."),
            ("Thử thay hàm kích hoạt", r"Nếu chọn hàm kích hoạt là hàm đồng nhất $g(net) = net$ trên mạng 1 tầng (linear unit), $Out$ có dạng gì?"),
            ("Kiểm tra tính tuyến tính theo w", r"$f(\mathbf{x}; \mathbf{w}) = w_0 + w_1 x_1 + \dots + w_m x_m$ có phi tuyến theo $\mathbf{w}$ không?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 39"),
            sr_exam("it3190-mat-017", 21, "Câu 3"),
            sr_slide("it3190-mat-004", 8, "Linear net input"),
            sr_slide("it3190-mat-004", 26, "Linear unit Gradient Descent"),
        ],
        ["neural-network", "non-linearity", "true-false", "trap", "multi-exam"],
        pitfalls=["Chọn nhầm True như bài làm sinh viên CK 20221 do mặc định mọi mạng nơ-ron đều là MLP có Sigmoid/ReLU."],
        takeaway="Mạng nơ-ron đơn tầng với hàm kích hoạt tuyến tính là phản ví dụ bác bỏ mệnh đề 'Tất cả mạng nơ-ron đều phi tuyến'.",
    ),

    make_q(
        "it3190-q-ck211-040", "it3190-tp-dim-reduction-discretization", "true_false",
        r"Giảm chiều dữ liệu có thể được sử dụng như một cách tiền xử lý cho các thuật toán học máy như cây quyết định, K-means, mạng nơ-ron, v.v.?",
        [
            (r"Đúng (True)", r"Đúng: Slide `L2` tr. 7 và tr. 17–18 xếp giảm chiều dữ liệu (lựa chọn thuộc tính, mã hóa giảm chiều, rời rạc hóa) là bước tiền xử lý tổng quát giúp giảm kích thước và tăng tốc quá trình học cho nhiều thuật toán ML."),
            (r"Sai (False)", r"Sai: Giảm chiều dữ liệu là bước tiền xử lý độc lập mô hình, áp dụng rộng rãi trước cây quyết định, K-means, k-NN, SVM, mạng nơ-ron..."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 7, 17–18: Giảm chiều (dimension reduction) là bước 4 trong quy trình tiền xử lý dữ liệu nhằm giữ ngữ nghĩa cốt lõi và tăng tốc các thuật toán học máy/khai phá tri thức. Đã kiểm tra ảnh gốc `ck-20211` Q40 (xref=59: `Select one: True / False`). Lặp lại ở CK 20221 p.18 (Q6).",
        r"**Đúng** — giảm chiều dữ liệu là một bước tiền xử lý chuẩn áp dụng được trước hầu hết các thuật toán học máy.",
        r"Trong quy trình tiền xử lý (`L2` tr. 7, 17), giảm chiều loại bỏ thuộc tính dư thừa/nhiễu (feature selection) hoặc nén biểu diễn sang không gian ít chiều hơn, giúp chống lời nguyền số chiều, giảm thời gian huấn luyện và hạn chế overfitting cho cả học có giám sát lẫn không giám sát.",
        (
            ("Nhớ 4 bước tiền xử lý ở slide L2", r"Làm sạch $\to$ Tích hợp $\to$ Chuyển đổi $\to$ ... bước thứ 4 là gì?"),
            ("Tính độc lập với mô hình", r"Tập dữ liệu sau khi bỏ thuộc tính dư thừa có đưa vào K-means, Decision Tree hay MLP được không?"),
            ("Lợi ích thực tế", r"Giảm số chiều $n$ giúp tăng tốc và giảm nhiễu trước khi chạy thuật toán học."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 40"),
            sr_exam("it3190-mat-017", 18, "Câu 6"),
            sr_slide("it3190-mat-007", 17, "Dimension reduction"),
        ],
        ["preprocessing", "dimensionality-reduction", "true-false", "multi-exam"],
        takeaway="Giảm chiều dữ liệu là bước tiền xử lý phổ quát áp dụng cho cả học có giám sát (DT, MLP, SVM) và không giám sát (K-means).",
    ),

    make_q(
        "it3190-q-ck211-041", "it3190-tp-hard-soft-svm", "multiple_choice",
        r"Những phát biểu nào sau đây là **đúng** về bài toán đối ngẫu và SVM?",
        [
            (r"Chúng ta sử dụng nhân tử Lagrange trong vấn đề tối ưu với ràng buộc bất đẳng thức tuyến tính", r"Đúng: Các ràng buộc lề của SVM là $y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) \ge 1$ (hard-margin) hoặc $\ge 1 - \xi_i, \xi_i \ge 0$ (soft-margin) — đều là bất đẳng thức **tuyến tính** theo $(\mathbf{w}, b, \boldsymbol{\xi})$ (`L11` tr. 16, 20, 28)."),
            (r"Khi giải quyết bài toán đối ngẫu của SVM, chúng ta chỉ cần tích vô hướng $\langle \mathbf{x}_i, \mathbf{x}_j \rangle$ cho tất cả $i, j$, và không cần thông tin tường minh của từng $\mathbf{x}_i$", r"Đúng: Hàm mục tiêu đối ngẫu $L_D(\boldsymbol{\alpha}) = \sum_i \alpha_i - \frac{1}{2}\sum_{i,j} \alpha_i \alpha_j y_i y_j \langle \mathbf{x}_i, \mathbf{x}_j \rangle$ chỉ chứa các tích vô hướng $\langle \mathbf{x}_i, \mathbf{x}_j \rangle$ — chính là cơ sở cho **Kernel trick** (`L11` tr. 20, 32, 44)!"),
            (r"Chúng ta sử dụng nhân tử Lagrange trong vấn đề tối ưu với ràng buộc bất đẳng thức bậc 2", r"Sai: Trong SVM, **hàm mục tiêu** $\frac{1}{2}\|\mathbf{w}\|^2$ là bậc 2 (lồi), còn các **ràng buộc** bất đẳng thức là **tuyến tính** (bậc 1)!"),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 16, 20 ('hàm mục tiêu lồi và các ràng buộc tuyến tính'), tr. 32 và tr. 44 (chỉ cần tích vô hướng `<x_i, x_j>` để giải đối ngẫu và áp dụng kernel trick). Lặp lại ở CK 20212 Q27.",
        r"SVM dùng nhân tử Lagrange với ràng buộc bất đẳng thức **tuyến tính**, và bài toán đối ngẫu chỉ phụ thuộc vào các tích vô hướng $\langle \mathbf{x}_i, \mathbf{x}_j \rangle$.",
        r"Bài toán gốc SVM (Quadratic Programming — QP) có hàm mục tiêu bậc 2 $\frac{1}{2}\|\mathbf{w}\|^2$ và các ràng buộc bất đẳng thức tuyến tính $1 - y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) \le 0$. Khi chuyển sang đối ngẫu Lagrange, mọi vector dữ liệu chỉ xuất hiện dưới dạng tích vô hướng $\langle \mathbf{x}_i, \mathbf{x}_j \rangle$, cho phép thay bằng hàm nhân $K(\mathbf{x}_i, \mathbf{x}_j)$.",
        (
            ("Phân biệt bậc của mục tiêu vs ràng buộc", r"Trong $\min \frac{1}{2}\|\mathbf{w}\|^2$ s.t. $y_i(\mathbf{w}\cdot \mathbf{x}_i + b) \ge 1$, cái nào bậc 2, cái nào bậc 1?"),
            ("Nhìn biểu thức đối ngẫu L_D", r"$L_D(\boldsymbol{\alpha}) = \sum_i \alpha_i - \frac{1}{2}\sum_{i,j} \alpha_i \alpha_j y_i y_j \langle \mathbf{x}_i, \mathbf{x}_j \rangle$ — $\mathbf{x}_i$ có đứng lẻ một mình không?"),
            ("Liên hệ Kernel trick", r"Tại sao ta có thể dùng kernel RBF (không gian vô hạn chiều) mà không cần biết $\phi(\mathbf{x}_i)$?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 41"),
            sr_exam("it3190-mat-016", 10, "Câu 27"),
            sr_slide("it3190-mat-005", 20, "SVM dual optimization"),
            sr_slide("it3190-mat-005", 44, "Inner product & kernel trick"),
        ],
        ["svm", "dual-problem", "lagrange", "inner-product", "multi-exam"],
        pitfalls=["Nhầm hàm mục tiêu bậc 2 ($\\frac{1}{2}\\|\\mathbf{w}\\|^2$) thành 'ràng buộc bậc 2' — ràng buộc của SVM là **tuyến tính**!"],
        takeaway="SVM dual: ràng buộc tuyến tính + chỉ cần ma trận Gram $\\langle \\mathbf{x}_i, \\mathbf{x}_j \\rangle$ $\\Rightarrow$ mở đường cho Kernel trick.",
    ),

    make_q(
        "it3190-q-ck211-042", "it3190-tp-mle-map-naive-bayes", "single_choice",
        r"Phân loại Bayes (Bayesian classifiers) là gì?",
        [
            (r"Một lớp các thuật toán sử dụng tính toán về tần suất xuất hiện của các giá trị thuộc tính trong tập huấn luyện", r"Sai: Tần suất xuất hiện chỉ là *một cách* ước lượng xác suất (cho dữ liệu rời rạc/Multinomial NB), còn Gaussian NB dùng hàm mật độ chuẩn $\mathcal{N}(\mu_c, \Sigma_c)$ (`L9` tr. 39–41). (Lưu ý: sinh viên CK 20221 p.4 tick nhầm phương án này!)."),
            (r"Một lớp các thuật toán sử dụng các tính toán về xác suất hậu nghiệm", r"Đúng: Mọi bộ phân loại Bayes đều dự đoán nhãn lớp bằng quy tắc cực đại hóa xác suất hậu nghiệm $c^* = \arg\max_c P(c \mid \mathbf{x}) = \arg\max_c P(\mathbf{x} \mid c)P(c)$ (`L9` tr. 23, 41)."),
            (r"Một lớp các thuật toán sử dụng Information Gain", r"Sai: Information Gain là tiêu chí chọn thuộc tính của cây quyết định ID3 (`L8` tr. 17)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 23 ('Cách tiếp cận Bayesian dựa trên xác suất hậu nghiệm') và tr. 41 ($c_z = \arg\max_c P(c|z,\mu_c,\Sigma_c)$). Lưu ý: sinh viên CK 20221 p.4 (Q29, chưa chấm) tick nhầm 'tần suất xuất hiện'. Lặp lại ở CK 20212 Q26, CK 20221 p.4 (Q29), CK 20242 Q11 (`#decb2e`).",
        r"Phân loại Bayes là lớp các thuật toán dự đoán dựa trên tính toán **xác suất hậu nghiệm** $P(c \mid \mathbf{x})$.",
        r"Theo định lý Bayes: $P(c \mid \mathbf{x}) = \frac{P(\mathbf{x} \mid c)P(c)}{P(\mathbf{x})}$. Cả Gaussian Naïve Bayes (dữ liệu liên tục) lẫn Multinomial Naïve Bayes (dữ liệu đếm/văn bản) đều chung bản chất chọn lớp có xác suất hậu nghiệm cao nhất.",
        (
            ("Nhớ định lý Bayes", r"$P(c|\mathbf{x}) = \frac{P(\mathbf{x}|c)P(c)}{P(\mathbf{x})}$ — vế trái $P(c|\mathbf{x})$ gọi là gì?"),
            ("Kiểm tra với Gaussian NB", r"Gaussian Naïve Bayes trên chiều cao liên tục có chỉ đếm tần suất xuất hiện hay dùng phân phối chuẩn để tính $P(c|\mathbf{x})$?"),
            ("Loại ID3", r"Information Gain thuộc thuật toán nào?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 42"),
            sr_exam("it3190-mat-016", 9, "Câu 26"),
            sr_exam("it3190-mat-017", 4, "Câu 29"),
            sr_exam("it3190-mat-019", 4, "Q11 (#decb2e)"),
            sr_slide("it3190-mat-013", 23, "Bayes theorem & posterior"),
            sr_slide("it3190-mat-013", 41, "Gaussian NB posterior decision"),
        ],
        ["naive-bayes", "posterior", "bayes-theorem", "multi-exam"],
        pitfalls=["Chọn nhầm 'tần suất xuất hiện' (như sinh viên CK 20221 p.4) — tần suất chỉ là cách ước lượng likelihood cho biến rời rạc, không phải bản chất chung."],
        takeaway=r"Phân loại Bayes $\equiv$ chọn lớp cực đại hóa xác suất hậu nghiệm $P(c \mid \mathbf{x})$.",
    ),

    make_q(
        "it3190-q-ck211-043", "it3190-tp-ml-overview", "single_choice",
        r"Nhận định sau đúng hay sai? *“Học máy (Machine Learning) cung cấp các phương pháp để phân tích dữ liệu, tạo các phán đoán cho các quan sát trong tương lai.”*",
        [
            (r"Đúng", r"Đúng: Slide `L1` tr. 11, 16, 20 nêu rõ trọng tâm của Học máy là học từ dữ liệu để đưa ra phán đoán cho các kết quả/quan sát trong tương lai."),
            (r"Sai, nó cung cấp các phương pháp tăng tốc tính toán của máy tính", r"Sai: Tăng tốc tính toán thuộc lĩnh vực kiến trúc máy tính / tính toán song song / thuật toán tối ưu phần cứng, không phải mục đích định nghĩa của ML."),
            (r"Đúng, nó còn cung cấp các phương pháp tăng tốc tính toán của máy tính", r"Sai: Vế sau sai — ML không định nghĩa là lĩnh vực tăng tốc tính toán máy tính. (Lưu ý: sinh viên CK 20221 p.10 tick nhầm phương án này!)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 11 (Học máy vs Khai phá dữ liệu: ML 'Nhằm dự đoán các kết quả trong tương lai'), tr. 16, 20. Lưu ý: sinh viên CK 20221 p.10 (Q10, chưa chấm) tick nhầm vế có 'tăng tốc tính toán'. Lặp lại ở CK 20212 Q2, CK 20221 p.10 (Q10), CK 20242 Q31 (`#dd93`), GK 20261 Q10.",
        r"**Đúng** — Học máy cung cấp các phương pháp phân tích/học từ dữ liệu để dự đoán cho các quan sát tương lai (không phải tăng tốc tính toán máy tính).",
        r"Trong bảng so sánh ở `L1` tr. 11, Học máy tập trung vào khả năng học của hệ thống nhằm dự đoán kết quả tương lai, còn Khai phá dữ liệu tập trung hiểu và trích rút tri thức ẩn từ dữ liệu hiện có (quá khứ).",
        (
            ("Kiểm tra vế chính", r"Mục tiêu chính của Học máy (slide `L1` tr. 11) là dự đoán cho dữ liệu mới hay phân tích quá khứ?"),
            ("Kiểm tra vế 'tăng tốc tính toán'", r"ML có cung cấp phương pháp tăng tốc phần cứng/tính toán máy tính không?"),
            ("Chọn phương án sạch bẫy", r"Loại mọi phương án dính cụm 'tăng tốc tính toán của máy tính'."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 43"),
            sr_exam("it3190-mat-016", 1, "Câu 2"),
            sr_exam("it3190-mat-017", 10, "Câu 10"),
            sr_exam("it3190-mat-019", 11, "Q31 (#dd93)"),
            sr_exam("it3190-mat-020", 4, "Câu 10"),
            sr_slide("it3190-mat-002", 11, "ML vs Data Mining"),
        ],
        ["ml-overview", "definition", "multi-exam"],
        takeaway="ML: học từ dữ liệu để dự đoán quan sát tương lai (generalization).",
    ),

    make_q(
        "it3190-q-ck211-044", "it3190-tp-validation-methods", "single_choice",
        r"Phát biểu nào sau đây là phù hợp nhất về **lựa chọn mô hình (model selection)**?",
        [
            (r"Lựa chọn mô hình quan tâm đến việc tìm thiết đặt tốt nhất về bộ (siêu) tham số trong một mô hình khi huấn luyện nó từ một tập dữ liệu. Đôi khi nó cũng nói đến việc lựa chọn một trong số các mô hình đang có.", r"Đúng: Khớp chính xác slide `L6` tr. 17–19 — model selection bao gồm cả tối ưu siêu tham số $\lambda$ (vd: $C$, $k$, $\lambda$ của Ridge) lẫn chọn giữa nhiều họ mô hình (vd: SVM vs Random Forest)."),
            (r"Các phát biểu khác đều sai.", r"Sai: Đã có phát biểu mô tả đầy đủ cả hai khía cạnh của model selection."),
            (r"Lựa chọn mô hình chỉ quan tâm đến việc lựa chọn một mô hình tốt nhất từ một tập đang có.", r"Sai: Từ *'chỉ'* quá hẹp — trong bài giảng `L6` tr. 17–19, model selection trước hết là bài toán chọn thiết đặt siêu tham số tốt nhất (như $\lambda$) trên tập validation."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 17–19 ('lựa chọn tham số λ (model selection) cho phương pháp học A') và tr. 27–28 (chọn tham số SVM & so sánh SVM vs RF). Lặp lại ở CK 20212 Q13.",
        r"Model selection là tìm bộ (siêu) tham số tốt nhất cho một mô hình, và đôi khi cũng chỉ việc chọn mô hình tốt nhất trong một tập các mô hình.",
        r"Mỗi giá trị siêu tham số khác nhau (vd: $k=1,3,5,7$ hay $\lambda = 0.01, 0.1, 1$) thực chất tạo ra một mô hình ứng viên khác nhau; do đó model selection vừa bao gồm hyperparameter tuning vừa bao gồm so sánh/chọn giữa các họ mô hình khác nhau.",
        (
            ("Nhớ slide L6 tr. 19", r"Trong slide `L6`, `model selection` được chú thích ngay bên cạnh cụm tiếng Việt nào?"),
            ("Chú ý từ 'chỉ'", r"Nếu chỉ có một họ mô hình (ví dụ SVM) và cần chọn $C \in \{0.1, 1, 10, 100\}$, đó có phải model selection không?"),
            ("Chọn phát biểu bao quát hơn", r"Phát biểu đúng nêu được cả hyperparameter tuning lẫn chọn giữa các họ mô hình."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 44"),
            sr_exam("it3190-mat-016", 5, "Câu 13"),
            sr_slide("it3190-mat-010", 19, "Model selection & assessment"),
        ],
        ["model-selection", "hyperparameters", "multi-exam"],
        disable_shuffle=True,
        takeaway="Model selection = chọn siêu tham số tối ưu (trên validation) và/hoặc chọn mô hình tốt nhất giữa nhiều phương pháp.",
    ),

    make_q(
        "it3190-q-ck211-045", "it3190-tp-validation-methods", "multiple_choice",
        r"Hãy chọn **các** phát biểu đúng về đánh giá chéo (Cross-validation).",
        [
            (r"Đánh giá chéo có thể được dùng để đánh giá hiệu quả và lựa chọn tham số cho một mô hình học máy", r"Đúng: k-fold CV vừa ước lượng lỗi tổng quát hóa (model assessment) vừa chọn siêu tham số $\lambda$ (model selection, `L6` tr. 13, 17–19)."),
            (r"Đánh giá chéo không tốn kém thời gian", r"Sai: Phải huấn luyện và kiểm thử mô hình lặp lại $k$ lần (đặc biệt LOOCV là $N$ lần), tốn thời gian gấp $k$ lần Hold-out."),
            (r"Đánh giá chéo có thể tốn thời gian", r"Đúng: Khi $k$ lớn (như $k=10$ hoặc LOOCV $k=N$) hoặc tập dữ liệu/mô hình lớn (như MLP), chạy $k$ lần huấn luyện rất tốn chi phí tính toán."),
            (r"Đánh giá chéo không bị ảnh hưởng xấu từ sự ngẫu nhiên, nghĩa là việc chia tập dữ liệu một cách ngẫu nhiên không làm ảnh hưởng nhiều đến kết quả đánh giá", r"Đúng (tạm tính, theo nghĩa tương đối so với Hold-out 1 lần): Vì mọi mẫu đều được đánh giá đúng 1 lần làm test và kết quả lấy trung bình trên $k$ fold, CV giảm mạnh phương sai do chia ngẫu nhiên (tuy vẫn còn một chút dao động nếu $D$ rất nhỏ)."),
            (r"Đánh giá chéo (Cross-validation) chỉ được sử dụng để đánh giá hiệu quả của một mô hình học máy", r"Sai: Từ *'chỉ'* sai — CV còn rất phổ biến để lựa chọn siêu tham số (model selection)."),
        ],
        [0, 2, 3], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: hai phát biểu 'dùng cho cả đánh giá & chọn tham số' và 'có thể tốn thời gian' chắc chắn ĐÚNG (`L6` tr. 13–14, 17–19). Phát biểu thứ tư ('chia ngẫu nhiên không làm ảnh hưởng nhiều đến kết quả') đúng theo nghĩa tương đối so với Hold-out 1 lần (vì lấy trung bình $k$ fold, mọi điểm đều vào test 1 lần), nhưng nếu hiểu tuyệt đối thì k-fold vẫn phụ thuộc nhẹ vào phép chia fold ngẫu nhiên (so với LOOCV tất định).",
        r"Cross-validation dùng được cho cả đánh giá và chọn tham số, có thể tốn thời gian ($k$ lần train), và giảm đáng kể ảnh hưởng của việc chia ngẫu nhiên nhờ lấy trung bình trên $k$ fold.",
        r"Trong $k$-fold CV (`L6` tr. 13), tập $D$ được chia thành $k$ fold không giao nhau; lặp $k$ lần (mỗi lần 1 fold test, $k-1$ fold train) rồi lấy trung bình cộng $k$ giá trị lỗi. Nhờ vậy mỗi mẫu xuất hiện đúng $1$ lần trong tập kiểm thử (ít lệ thuộc ngẫu nhiên hơn Hold-out), nhưng đổi lại chi phí huấn luyện tăng gấp $k$ lần.",
        (
            ("Loại ngay 2 cặp phủ định", r"So sánh cặp *'tốn thời gian'* vs *'không tốn'* và cặp *'chỉ đánh giá'* vs *'đánh giá + chọn tham số'*."),
            ("Tính chi phí huấn luyện", r"Chạy $10$-fold CV hay LOOCV cần huấn luyện mô hình bao nhiêu lần?"),
            ("Đọc kỹ sắc thái 'không ảnh hưởng nhiều'", r"Nhờ trung bình hóa trên $k$ fold (mọi mẫu đều được test đúng 1 lần), CV giảm mạnh phương sai do chia ngẫu nhiên."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-015", 7, "Câu 45"),
            sr_slide("it3190-mat-010", 13, "k-fold cross-validation"),
            sr_slide("it3190-mat-010", 14, "LOOCV"),
        ],
        ["cross-validation", "model-assessment", "model-selection"],
        takeaway="k-fold CV: tin cậy hơn Hold-out (giảm phương sai chia ngẫu nhiên), dùng cho cả assessment & tuning, nhưng tốn thời gian gấp $k$ lần.",
    ),
])

# ===========================================================================
# BATCH 3: CK 20212 (it3190-mat-016) — 25 unique NEW canonical Qs
# (14 duplicates reused from ck-20211; Q30 missing in source PDF; student scored 23/40!)
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck212-001", "it3190-tp-ml-overview", "single_choice",
        r"Chuỗi hành động nào sau đây là phù hợp nhất khi bạn muốn xây dựng một sản phẩm dựa trên Học máy (hoặc khám phá tri thức mới từ dữ liệu)?",
        [
            (r"Thu thập dữ liệu, tiền xử lý dữ liệu, đánh giá kết quả, mô hình hóa", r"Sai: Không thể đánh giá kết quả mô hình trước khi thực hiện bước mô hình hóa."),
            (r"Mô hình hóa, thu thập dữ liệu, tiền xử lý dữ liệu, đánh giá kết quả", r"Sai: Không thể mô hình hóa khi chưa thu thập và làm sạch dữ liệu."),
            (r"Thu thập dữ liệu, tiền xử lý dữ liệu, mô hình hóa, đánh giá kết quả", r"Đúng: Khớp chính xác trình tự quy trình trong slide `L1` tr. 13–14 (*Data collection $\to$ Data preparation $\to$ Modeling $\to$ Evaluation*)."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 13–14 (quy trình hướng tìm tri thức và hướng sản phẩm). Lặp lại dạng tương đương ở GK 20261 Q13.",
        r"Thứ tự chuẩn: Thu thập dữ liệu $\to$ Tiền xử lý dữ liệu $\to$ Mô hình hóa $\to$ Đánh giá kết quả.",
        r"Dữ liệu thô phải được thu thập trước, rồi làm sạch/chuyển đổi (chiếm 70–90% thời gian theo `L1` tr. 13), sau đó mới huấn luyện mô hình và cuối cùng đánh giá hiệu năng (và có thể lặp quay lại bước trước nếu kết quả chưa đạt).",
        (
            ("Xác định bước đầu tiên", r"Học máy học từ đâu? Ta phải có gì trước tiên?"),
            ("Dữ liệu thô dùng ngay được không?", r"Sau khi thu thập dữ liệu thô, bước bắt buộc trước khi huấn luyện là gì?"),
            ("Thứ tự 2 bước cuối", r"Giữa *mô hình hóa* và *đánh giá kết quả*, bước nào diễn ra trước?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 1, "Câu 1"),
            sr_exam("it3190-mat-020", 5, "Câu 13"),
            sr_slide("it3190-mat-002", 14, "Product-oriented ML process"),
        ],
        ["ml-process", "workflow", "multi-exam"],
        takeaway="Quy trình ML cốt lõi: Thu thập $\\to$ Tiền xử lý $\\to$ Mô hình hóa $\\to$ Đánh giá (lặp lại được).",
    ),

    make_q(
        "it3190-q-ck212-004", "it3190-tp-ml-overview", "single_choice",
        r"Kỹ thuật nào dưới đây có thể giúp giảm **Overfitting**?",
        [
            (r"Sử dụng hiệu chỉnh (regularization), nhằm giới hạn lại không gian tìm kiếm của hàm cần học", r"Đúng: Slide `L1` tr. 36 định nghĩa nguyên văn *Regularization: cách dùng phổ biến, là cách hạn chế không gian chứa hàm $f$* để tăng khả năng tổng quát hóa."),
            (r"Bỏ bớt dữ liệu nếu nó có kích cỡ quá lớn", r"Sai: Giảm kích thước tập huấn luyện thường làm overfitting **nặng hơn**; thêm dữ liệu mới giúp giảm overfitting."),
            (r"Thay đổi mô hình mới hoặc phương pháp học mới", r"Sai: Đổi sang mô hình mới bất kỳ không đảm bảo giảm overfitting (nếu mô hình mới còn phức tạp hơn thì càng quá khớp); câu chuẩn và trực tiếp theo slide là regularization."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 36: 'Regularization: cách dùng phổ biến — Là cách hạn chế không gian chứa hàm f.'",
        r"Regularization (hiệu chỉnh/điều chuẩn) giảm overfitting bằng cách giới hạn không gian hàm tìm kiếm.",
        r"Ví dụ Ridge ($L_2$) ràng buộc $\|\mathbf{w}\|_2^2 \le t$ và LASSO ($L_1$) ràng buộc $\|\mathbf{w}\|_1 \le t$ (`L3` tr. 16, 21), ngăn các trọng số phình to để khớp nhiễu trên tập huấn luyện.",
        (
            ("Nguyên nhân overfitting", r"Một nguyên nhân chính là không gian hàm $H$ quá rộng/phức tạp so với lượng dữ liệu."),
            ("Ảnh hưởng của bỏ bớt dữ liệu", r"Có bao giờ ta bỏ bớt dữ liệu huấn luyện sạch để giảm overfitting không?"),
            ("Nhớ slide L1 tr. 36", r"Kỹ thuật cộng thêm số hạng phạt $\lambda \|\mathbf{w}\|^2$ để thu hẹp không gian hàm gọi là gì?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 2, "Câu 4"),
            sr_slide("it3190-mat-002", 36, "Overfitting & Regularization"),
        ],
        ["overfitting", "regularization"],
        takeaway="Regularization thu hẹp không gian giả thuyết $H$, đánh đổi lỗi train nhẹ để tăng tổng quát hóa.",
    ),

    make_q(
        "it3190-q-ck212-005", "it3190-tp-kmeans", "single_choice",
        r"K-means là ...",
        [
            (r"một thuật toán không giám sát làm việc trên dữ liệu không có nhãn", r"Đúng: K-means gom nhóm tập $D = \{\mathbf{x}_1, \dots, \mathbf{x}_M\}$ không có nhãn $y_i$ vào $k$ cụm dựa trên khoảng cách tới tâm cụm (`L4-5` tr. 5, 10)."),
            (r"một thuật toán giám sát làm việc trên dữ liệu có nhãn", r"Sai: Đó là mô tả của phân lớp/hồi quy (như k-NN, SVM, Decision Tree)."),
            (r"một thuật toán giám sát làm việc trên dữ liệu không có nhãn", r"Sai: Học có giám sát yêu cầu có nhãn, và K-means là học không giám sát."),
            (r"một thuật toán không giám sát làm việc trên dữ liệu có nhãn", r"Sai: K-means không sử dụng nhãn lớp trong quá trình phân cụm."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 5, 10. Lặp lại ở CK 20242 Q23 (`#7ec027`).",
        r"K-means là thuật toán **học không giám sát** hoạt động trên dữ liệu **không có nhãn**.",
        r"Đừng nhầm **K-means** (phân cụm, không giám sát, $k$ là số cụm) với **k-NN** (phân lớp/hồi quy, có giám sát, $k$ là số láng giềng gần nhất).",
        (
            ("Phân biệt K-means và k-NN", r"K-means thuộc bài toán phân cụm (clustering) hay phân lớp (classification)?"),
            ("Đầu vào của K-means", r"Thuật toán `K-means(D, k, d)` có nhận nhãn $y_i$ không?"),
            ("Ghép hai vế khớp nhau", r"Phân cụm = học không giám sát + dữ liệu không nhãn."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 2, "Câu 5"),
            sr_exam("it3190-mat-019", 8, "Q23 (#7ec027)"),
            sr_slide("it3190-mat-009", 10, "K-means input & steps"),
        ],
        ["k-means", "unsupervised-learning", "multi-exam"],
        takeaway="K-means = không giám sát (không nhãn); k-NN = có giám sát (có nhãn).",
    ),

    make_q(
        "it3190-q-ck212-006", "it3190-tp-kmeans", "multiple_choice",
        r"Những phát biểu nào sau đây **SAI** về thuật toán K-means?",
        [
            (r"Hiệu năng của thuật toán K-means có thể thay đổi khi chạy các lần khác nhau với các khởi tạo tâm cụm khác nhau", r"ĐÚNG (không chọn): K-means hội tụ về cực tiểu địa phương phụ thuộc tâm khởi tạo (`L4-5` tr. 21–22)."),
            (r"Hiệu năng của thuật toán K-means có thể phụ thuộc vào việc chọn độ đo khoảng cách giữa $2$ điểm", r"ĐÚNG (không chọn): Độ đo khoảng cách quyết định hình dạng cụm và phép gán điểm (`L4-5` tr. 10, 16, 24)."),
            (r"K-means có thể chịu kết quả học tồi (underfitting) khi tăng số lượng cụm", r"SAI (chọn): Ngược lại! Tăng $k$ làm mô hình **phức tạp hơn**, lỗi SSE giảm dần về $0$ (khi $k = M$, mỗi điểm là $1$ cụm) $\Rightarrow$ xu hướng **overfitting**, KHÔNG phải underfitting!"),
            (r"Khi số lượng cụm tăng, lỗi huấn luyện (SSE) sẽ có thể giảm", r"ĐÚNG (không chọn): Thêm tâm cụm luôn cho phép giảm (không tăng) tổng bình phương khoảng cách tới tâm gần nhất tối ưu."),
            (r"K-means không thể bị quá khớp (overfitting) do không có hàm lỗi nào được sử dụng cho huấn luyện", r"SAI (chọn): K-means **có** hàm lỗi (SSE $\sum_{i=1}^k \sum_{x \in C_i} d(x, m_i)^2$, `L4-5` tr. 14) và **có thể** overfitting khi $k$ quá lớn (vd: $k = M \Rightarrow \text{SSE} = 0$)."),
        ],
        [2, 4], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 14 (hàm lỗi SSE), tr. 21 (khởi tạo), tr. 24 (chọn $k$ và khoảng cách). Lặp lại ở CK 20221 p.17 và CK 20242 Q4 (`#4d49c0`, câu 3 điểm!).",
        r"Hai câu **SAI** là: *'tăng số cụm gây underfitting'* (đúng ra là overfitting) và *'không có hàm lỗi nên không thể overfitting'* (K-means tối ưu hàm lỗi SSE).",
        r"Trong K-means, khi $k = 1$ (quá ít cụm) mô hình quá đơn giản (underfitting); khi tăng $k \to M$ (mỗi mẫu một cụm), hàm lỗi $\text{SSE} = \sum_{i=1}^k \sum_{x\in C_i}\|x - m_i\|^2$ giảm về $0$ (ghi nhớ từng điểm, overfitting).",
        (
            ("Kiểm tra trường hợp k = M", r"Nếu mỗi điểm dữ liệu là một cụm riêng ($k = M$), tổng lỗi khoảng cách tới tâm bằng bao nhiêu?"),
            ("K-means có hàm mục tiêu không?", r"Xem lại công thức $\text{Error} = \sum_{i=1}^k \sum_{x \in C_i} d(x, m_i)^2$ ở slide `L4-5` tr. 14."),
            ("Cẩn thận bẫy nhầm với k-NN", r"Trong k-NN tăng $k \to$ underfitting; còn trong K-means tăng $k \to$ overfitting!"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 2, "Câu 6"),
            sr_exam("it3190-mat-017", 17, "p.17"),
            sr_exam("it3190-mat-019", 2, "Q4 (#4d49c0, 3pt)"),
            sr_slide("it3190-mat-009", 14, "K-means error function"),
        ],
        ["k-means", "sse", "overfitting", "multi-exam"],
        pitfalls=["Câu này từng xuất hiện với trọng số **3 điểm** ở đề CK 20242 (`#4d49c0`)! Đọc kỹ từ khóa **SAI**."],
        takeaway="K-means tối ưu hàm lỗi SSE; tăng $k$ làm giảm SSE và tăng nguy cơ overfitting (ngược chiều $k$ của k-NN).",
    ),

    make_q(
        "it3190-q-ck212-007", "it3190-tp-kmeans", "multiple_choice",
        r"Những công việc nào dưới đây mà sử dụng **phân cụm (clustering)** có thể là cách tiếp cận phù hợp?",
        [
            (r"Cho trước cơ sở dữ liệu về người dùng, tự động nhóm họ thành các phân khúc thị trường khác nhau.", r"Đúng: Phân khúc khách hàng (*market segmentation*) trên dữ liệu chưa có nhãn nhóm là ứng dụng kinh điển của phân cụm (`L1` tr. 25, `L4-5` tr. 5)."),
            (r"Cho trước dữ liệu bán hàng từ một số lượng lớn sản phẩm trong siêu thị, hãy dự đoán doanh số bán hàng trong tương lai cho từng sản phẩm này.", r"Sai: Dự đoán doanh số (số thực) là bài toán **hồi quy (regression — học có giám sát)**."),
            (r"Cho trước dữ liệu lịch sử thời tiết, hãy dự đoán xem thời tiết ngày mai là nắng hay mưa.", r"Sai: Dự đoán nhãn rời rạc `{nắng, mưa}` là bài toán **phân lớp (classification — học có giám sát)**."),
            (r"Từ các kiểu sử dụng của người dùng trên một trang web, hãy xác định các nhóm người dùng khác nhau.", r"Đúng: Khám phá nhóm hành vi người dùng chưa được gán nhãn trước là bài toán **phân cụm (học không giám sát)**."),
        ],
        [0, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 22–25 và `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 5 phân biệt rõ hồi quy, phân lớp (có giám sát) và phân cụm (không giám sát). Lặp lại ở CK 20242 Q7 (`#f2ae1f`).",
        r"Hai bài toán gom nhóm người dùng chưa có nhãn (phân khúc thị trường và nhóm hành vi web) phù hợp với phân cụm.",
        r"Hai bài toán còn lại đều yêu cầu dự đoán đầu ra mục tiêu đã biết nhãn trong lịch sử: doanh số (số thực $\to$ hồi quy) và nắng/mưa (nhãn rời rạc $\to$ phân lớp).",
        (
            ("Nhận diện học có giám sát", r"Bài toán nào yêu cầu *dự đoán* một đại lượng/nhãn cụ thể trong tương lai từ lịch sử?"),
            ("Nhận diện phân cụm", r"Bài toán nào muốn *gom nhóm* các đối tượng tương đồng mà không có nhãn định trước?"),
            ("Phân loại đủ 4 phương án", r"Có 2 bài toán gom nhóm (clustering), 1 bài hồi quy và 1 bài phân lớp nhị phân."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 3, "Câu 7"),
            sr_exam("it3190-mat-019", 3, "Q7 (#f2ae1f)"),
            sr_slide("it3190-mat-002", 25, "Clustering examples"),
        ],
        ["clustering", "unsupervised-learning", "applications", "multi-exam"],
        takeaway="Gom nhóm không nhãn $\\to$ clustering; đoán số thực $\\to$ regression; đoán nhãn rời rạc $\\to$ classification.",
    ),

    make_q(
        "it3190-q-ck212-008", "it3190-tp-kmeans", "true_false",
        r"Thuật toán K-means điều chỉnh số lượng cụm $k$ một cách tự động?",
        [
            (r"Đúng (True)", r"Sai: K-means không thể tự chọn hay tự điều chỉnh số cụm $k$; người dùng bắt buộc phải truyền trước $k$."),
            (r"Sai (False)", r"Đúng: Số cụm $k$ là siêu tham số đầu vào cố định của `K-means(D, k, d)` (`L4-5` tr. 10, 24). Việc phải biết trước $k$ là một hạn chế kinh điển của K-means."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 10 ('Đầu vào: tập học D, số lượng cụm k, khoảng cách d(x,y)'). Lặp lại ở CK 20242 Q34 (`#6`).",
        r"**Sai** — K-means yêu cầu người dùng chỉ định trước số cụm $k$ cố định.",
        r"Thuật toán K-means nhận $k$ làm đầu vào, khởi tạo đúng $k$ tâm cụm và lặp cập nhật $k$ cụm đó cho tới hội tụ (chỉ có ngoại lệ suy biến hiếm gặp là một cụm bị rỗng, không phải cơ chế tự tối ưu $k$).",
        (
            ("Nhìn chữ K trong K-means", r"Chữ $K$ đại diện cho cái gì?"),
            ("Xem đầu vào thuật toán", r"Ở Bước 1 của K-means, ta phải chọn trước bao nhiêu hạt nhân ban đầu?"),
            ("Kết luận Đúng/Sai", r"Nếu không cho trước $k$, K-means chuẩn có chạy được không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 3, "Câu 8"),
            sr_exam("it3190-mat-019", 12, "Q34 (#6)"),
            sr_slide("it3190-mat-009", 10, "K-means input parameter k"),
        ],
        ["k-means", "hyperparameter-k", "true-false", "multi-exam"],
        takeaway="K-means đòi hỏi xác định trước số cụm $k$ — không tự động tìm $k$.",
    ),

    make_q(
        "it3190-q-ck212-010", "it3190-tp-ols-regression", "single_choice",
        r"Cho các phát biểu về hồi quy tuyến tính:\n- **A.** Một mô hình hồi quy tuyến tính được học bằng cách lấy trung bình sai khác giữa hàm hồi quy và dữ liệu huấn luyện.\n- **B.** Một mô hình hồi quy tuyến tính có thể được học bằng cách cực tiểu hóa sự sai khác giữa hàm hồi quy và dữ liệu huấn luyện.\n- **C.** Hồi quy tuyến tính có thể được dùng cho các bài toán hồi quy và phân loại.\n- **D.** Hồi quy tuyến tính chỉ được dùng cho bài toán phân loại.\n- **E.** Hồi quy tuyến tính chỉ được dùng cho bài toán hồi quy.\n\nPhát biểu nào là **ĐÚNG**?",
        [
            (r"A và C", r"Sai: A sai — hồi quy tuyến tính *cực tiểu hóa* tổng bình phương sai khác (RSS), không phải lấy trung bình sai khác có dấu."),
            (r"A, B, C, D và E", r"Sai: C, D, E mâu thuẫn nhau không thể cùng đúng."),
            (r"B và C", r"Một trong hai đáp án tranh luận: B chắc chắn đúng (`L3` tr. 10–11). C đúng theo giáo trình Bishop/ESL (có thể mã hóa nhãn $\{+1,-1\}$ hoặc one-hot rồi lấy ngưỡng $\text{sign}(f(x))$ để phân loại tuyến tính). Ghi chú sinh viên CK 20212 p.4 cũng chọn phương án này (dù nhầm ví dụ sang Logistic Regression)."),
            (r"A và E", r"Sai: A sai."),
            (r"B và E", r"Một trong hai đáp án tranh luận: B chắc chắn đúng. E phản ánh định nghĩa hẹp trong slide `L1` tr. 22–24 & `L3` tr. 5 (hồi quy tuyến tính chỉ được trình bày cho bài toán đầu ra số thực $y \in \mathbb{R}$, không dạy phân lớp bằng OLS)."),
            (r"A, B và C", r"Sai: A sai."),
        ],
        [], "CONFLICTING", "CONFLICTING_SOURCES",
        r"Đánh dấu CONFLICTING (không auto-grade): mệnh đề B chắc chắn ĐÚNG và A, D chắc chắn SAI. Tuy nhiên giữa C ('dùng cho cả hồi quy và phân loại') và E ('chỉ dùng cho hồi quy'): giáo trình ESL/Bishop dùng OLS với nhãn {+1,-1}/one-hot (indicator matrix) cho phân loại nên C đúng; trong khi slide `L1` tr. 22 & `L3` tr. 5 chỉ định nghĩa hồi quy tuyến tính cho đầu ra số thực (và ghi chú SV CK 20212 23/40 chọn 'B và C' nhưng lại viện dẫn nhầm Logistic Regression!). Lặp lại ở GK 20261 Q20.",
        r"Mệnh đề **B** chắc chắn đúng; còn **C** (dùng cho cả hồi quy & phân loại) và **E** (chỉ cho hồi quy) khác nhau theo phạm vi giáo trình vs slide nên không chấm tự động.",
        r"Ta loại ngay A (sai vì phải *cực tiểu hóa* RSS, không phải lấy trung bình sai khác) và D (sai vì chắc chắn dùng cho hồi quy). Điểm tranh cãi duy nhất là C vs E: (1) Theo ESL Ch. 4 / Bishop §4.1.3, OLS hoàn toàn áp dụng được cho phân loại nhị phân/đa lớp bằng cách mã hóa nhãn số rồi đặt ngưỡng (Least-squares classification); (2) Theo định nghĩa nhập môn trong slide `L1` tr. 22 & `L3` tr. 5, hồi quy tuyến tính được giới thiệu riêng cho bài toán hồi quy ($y \in \mathbb{R}$).",
        (
            ("Loại A và D trước", r"OLS *lấy trung bình* sai khác hay *cực tiểu hóa* tổng bình phương sai khác?"),
            ("Phân biệt hai ứng viên còn lại", r"Chỉ còn cặp `(B, C)` và `(B, E)` — điểm khác biệt duy nhất là hồi quy tuyến tính có dùng được cho *phân loại* không."),
            ("Cẩn thận nhầm Logistic Regression", r"Chú ý: Logistic Regression là mô hình phân loại riêng, nhưng chính hàm tuyến tính $\mathbf{w}^T\mathbf{x} + w_0$ kết hợp ngưỡng $\text{sign}(\cdot)$ vẫn phân loại được."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 4, "Câu 10"),
            sr_exam("it3190-mat-020", 7, "Câu 20"),
            sr_slide("it3190-mat-008", 5, "Linear regression problem"),
            sr_slide("it3190-mat-008", 11, "OLS minimization"),
        ],
        ["linear-regression", "classification", "conflicting", "multi-exam"],
        competing=[
            {
                "optionIds": ["opt-c"],
                "sourceLabel": "Ghi chú sinh viên CK 20212 (tr. 4) & giáo trình ESL Ch. 4 (Least-squares classification)",
                "materialId": "it3190-mat-016",
                "pdfPage": 4,
                "rationale": "OLS có thể phân loại bằng cách mã hóa nhãn thành {-1, +1} (hoặc ma trận chỉ thị one-hot) và gán nhãn theo dấu/argmax của f(x). (Lưu ý: không nên nhầm sang Logistic Regression như ghi chú SV).",
            },
            {
                "optionIds": ["opt-e"],
                "sourceLabel": "Slide bài giảng L1 tr. 22–24 & L3 tr. 5",
                "materialId": "it3190-mat-008",
                "pdfPage": 5,
                "rationale": "Slide định nghĩa bài toán hồi quy tuyến tính riêng cho dự đoán đầu ra số thực liên tục, phân biệt với bài toán phân loại rời rạc.",
            },
        ],
        disable_shuffle=True,
        takeaway="OLS chắc chắn học bằng cực tiểu hóa sai số (RSS); có thể mã hóa nhãn để phân loại theo ESL/Bishop (nhưng nhạy cảm với outliers hơn SVM/Logistic).",
    ),

    make_q(
        "it3190-q-ck212-015", "it3190-tp-classification-metrics", "multiple_choice",
        r"Công việc của bạn yêu cầu xây dựng một bộ phân loại phán đoán một email cho trước là *thường* hay *rác*. Tuy nhiên bạn chỉ thu thập được một tập dữ liệu **rất mất cân đối**, trong đó **$99.9\%$** là email rác. Độ đo nào sau đây bạn nên dùng để đánh giá hiệu quả của bộ phân loại?",
        [
            (r"Accuracy", r"Sai: Một bộ phân loại tầm thường luôn đoán mọi email là *rác* vẫn đạt $\text{Accuracy} = 99.9\%$ dù bỏ sót $100\%$ email thường! (`L6` tr. 24)."),
            (r"Precision cho từng lớp", r"Đúng: Precision đo độ chính xác trong số các mẫu được dự đoán thuộc lớp $c$ ($\frac{TP_c}{TP_c + FP_c}$), phản ánh rõ hiệu năng trên cả lớp thiểu số $0.1\%$ email thường (`L6` tr. 24–25)."),
            (r"Trung bình bình phương lỗi (Mean Squared Error — MSE)", r"Sai: MSE là độ đo dành cho bài toán **hồi quy** (dự đoán số thực), không phù hợp đánh giá nhãn phân loại mất cân bằng."),
            (r"Recall cho từng lớp", r"Đúng: Recall đo tỷ lệ phát hiện đúng trên tổng số mẫu thực sự thuộc lớp $c$ ($\frac{TP_c}{TP_c + FN_c}$); bộ phân loại luôn đoán rác có $\text{Recall}(\text{thường}) = 0\%$ nên bị phát hiện ngay (`L6` tr. 24–25)!"),
        ],
        [1, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 24–25 (Precision và Recall đặc biệt hay dùng để đánh giá dữ liệu mất cân bằng lớp). Lặp lại ở IT3191E CK 20222 Q14 (`#4f3e62`) và CK 20242 Q17 (`#00c7da`).",
        r"Trên dữ liệu mất cân bằng cực độ ($99.9\%$ vs $0.1\%$), nên dùng **Precision** và **Recall cho từng lớp** (hoặc $F_1$), không dùng Accuracy.",
        r"Thử một mô hình 'lười' luôn trả về `spam` cho mọi email: $\text{Accuracy} = 99.9\%$ (gây ảo giác mô hình xuất sắc!), nhưng với lớp `normal` thì $TP = 0 \Rightarrow \text{Recall}(\text{normal}) = 0$, lột trần ngay sự thất bại của mô hình.",
        (
            ("Thử mô hình luôn đoán 'rác'", r"Nếu mô hình lúc nào cũng in `rác`, Accuracy đạt bao nhiêu phần trăm?"),
            ("Loại độ đo của hồi quy", r"MSE dùng cho bài toán hồi quy hay phân lớp?"),
            ("Nhớ cặp độ đo slide L6 tr. 24", r"Hai độ đo đi cặp cho từng lớp (và kết hợp thành $F_1$) là gì?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 5, "Câu 15"),
            sr_exam("it3190-mat-018", 4, "Q14 (#4f3e62)"),
            sr_exam("it3190-mat-019", 6, "Q17 (#00c7da)"),
            sr_slide("it3190-mat-010", 24, "Precision and Recall"),
        ],
        ["metrics", "imbalanced", "precision", "recall", "accuracy-trap", "multi-exam"],
        takeaway="Dữ liệu mất cân bằng $\\implies$ tránh Accuracy; dùng Precision, Recall và $F_1$ cho từng lớp.",
    ),

    make_q(
        "it3190-q-ck212-016", "it3190-tp-validation-methods", "multiple_choice",
        r"Giả sử bạn huấn luyện một mô hình phân loại trên một tập huấn luyện gồm $10{,}000$ điểm và thu được độ chính xác trên tập đó là **$99\%$**. Tuy nhiên, khi bạn nộp lên Kaggle (tập kiểm thử) thì chỉ thu được độ chính xác **$67\%$**. Cách làm nào sau đây có khả năng giúp tăng hiệu quả trên Kaggle?",
        [
            (r"Dùng bước tối ưu/lựa chọn tham số (model selection / hyperparameter tuning)", r"Đúng: Tinh chỉnh siêu tham số (như $C, \lambda, k$, độ sâu cây...) trên tập validation / CV giúp tìm độ phức tạp cân bằng, giảm overfitting (`L6` tr. 17–19, 27)."),
            (r"Đặt hệ số hiệu chỉnh (regularization, nếu có) bằng $0$", r"Sai: Bỏ hiệu chỉnh ($\lambda = 0$) làm mô hình càng tự do và **tăng** overfitting!"),
            (r"Huấn luyện trên nhiều dữ liệu hơn", r"Đúng: Tăng cỡ tập huấn luyện $M$ là cách hiệu quả kinh điển để giảm overfitting và thu hẹp khoảng cách train–test (`L1` tr. 33, `L6` tr. 29)."),
            (r"Bỏ bớt dữ liệu một cách ngẫu nhiên khi huấn luyện", r"Sai: Giảm dữ liệu huấn luyện làm mô hình càng dễ học thuộc nhiễu và giảm hiệu quả trên test."),
        ],
        [0, 2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1` tr. 33, 36 và `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 17–19, 27, 29 (lựa chọn tham số + tăng cỡ tập huấn luyện). Lặp lại ở CK 20242 Q3 (`#d5061b`).",
        r"Chênh lệch $99\%$ (train) vs $67\%$ (test) là **overfitting nặng** $\to$ cần **tối ưu siêu tham số** và **huấn luyện trên nhiều dữ liệu hơn**.",
        r"Cả hai cách bỏ regularization ($\lambda = 0$) và bỏ bớt dữ liệu đều đẩy mô hình overfitting nặng hơn. Ngược lại, tăng dữ liệu huấn luyện và dùng validation/CV chọn siêu tham số điều chuẩn phù hợp trực tiếp cải thiện khả năng tổng quát hóa.",
        (
            ("Chẩn đoán tình huống", r"Train $99\%$ nhưng test chỉ $67\%$ — đây là overfitting hay underfitting?"),
            ("Loại 2 hành động làm nặng thêm", r"Đặt $\lambda = 0$ hay xóa bớt dữ liệu huấn luyện giúp ích hay gây hại?"),
            ("Chọn đủ 2 biện pháp", r"Một biện pháp về *dữ liệu*, một biện pháp về *siêu tham số*."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 6, "Câu 16"),
            sr_exam("it3190-mat-019", 2, "Q3 (#d5061b)"),
            sr_slide("it3190-mat-010", 17, "Parameter selection"),
            sr_slide("it3190-mat-010", 29, "Effect of dataset size"),
        ],
        ["overfitting", "model-selection", "kaggle", "multi-exam"],
        takeaway="Khoảng cách train–test lớn (99% vs 67%) = overfitting $\\to$ thêm dữ liệu, tăng regularization, tinh chỉnh siêu tham số bằng CV.",
    ),

    make_q(
        "it3190-q-ck212-017", "it3190-tp-knn-algorithm", "single_choice",
        r"Xét tập học $8$ điểm dữ liệu dưới đây ($x_1, x_2$ là thuộc tính đầu vào; $c_1, c_2$ là nhãn lớp). Áp dụng giải thuật k-NN với hàm khoảng cách Euclid và sử dụng **$k = 3$** láng giềng gần nhất, hãy xác định nhãn lớp cho ví dụ $(x_1 = 1, x_2 = 1)$?",
        [
            (r"Không xác định", r"Sai: $3$ láng giềng gần nhất có cùng khoảng cách $d = 1 < d_4 = \sqrt{2}$ (không hòa biên) và đồng thuận tuyệt đối $3/3$ phiếu cho $c_1$."),
            (r"$c_2$", r"Sai: $c_2$ có $0$ phiếu trong $3$ láng giềng gần nhất ($c_2$ chỉ thắng khi $k = 7$!)."),
            (r"$c_1$", r"Đúng: $3$ điểm gần $(1,1)$ nhất là $(0,1)$, $(1,0)$ và $(1,2)$ — đều cách $(1,1)$ đúng $d = 1$ và cả $3$ đều mang nhãn $c_1$."),
        ],
        [2], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng bằng Python (`math-verification.py: knn-8rows-k3`, `scriptVerified=true`). Đính kèm ảnh bảng sạch `it3190-fig-ck222-p08-01.png` (không có dấu chọn radio sinh viên như `ck212-p06-01.png`).",
        r"Với $k = 3$ tại $(1,1)$, $3$ láng giềng gần nhất đều ở khoảng cách $d = 1$ và cả $3$ đều có nhãn **$c_1$**.",
        r"So với câu hỏi cùng bảng nhưng $k = 7$ (`it3190-q-ck211-018`, kết quả $c_2$), bài này cho thấy rất trực quan cách giá trị $k$ làm thay đổi hoàn toàn kết quả phân lớp của k-NN!",
        (
            ("Tìm các điểm cách (1,1) đúng 1 đơn vị", r"Thay đổi tọa độ $x_1$ hoặc $x_2$ đi $\pm 1$: kiểm tra $(0,1), (2,1), (1,0), (1,2)$ trong bảng."),
            ("Kiểm tra khoảng cách thứ 4", r"Các điểm chéo $(0,2), (2,2)$ có $d = \sqrt{2} \approx 1.414 > 1$, có lọt vào top $3$ không?"),
            ("Bỏ phiếu đa số", r"Đếm số nhãn $c_1$ và $c_2$ trong $3$ điểm có $d = 1$."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 6, "Câu 17"),
            sr_slide("it3190-mat-011", 8, "k-NN classification"),
        ],
        ["knn", "euclidean", "hand-calculation"],
        calc_steps=[
            r"Tính $d^2(\mathbf{x}, (1,1)) = (x_1 - 1)^2 + (x_2 - 1)^2$:",
            r"$(0,1): d^2 = 1 \Rightarrow d = 1\ (c_1)$.",
            r"$(1,0): d^2 = 1 \Rightarrow d = 1\ (c_1)$.",
            r"$(1,2): d^2 = 1 \Rightarrow d = 1\ (c_1)$.",
            r"Điểm gần thứ 4 là $(0,2)$ và $(2,2)$ với $d^2 = 2 \Rightarrow d = \sqrt{2} > 1$ (không hòa biên).",
            r"Bỏ phiếu với $k = 3$: $c_1$ được $3$ phiếu, $c_2$ được $0$ phiếu $\Rightarrow \hat{y} = c_1$.",
        ],
        pitfalls=["Nhớ nhầm kết quả $c_2$ của biến thể $k = 7$."],
        takeaway="Cùng một điểm $(1,1)$ trên cùng bảng dữ liệu: $k=3 \\to c_1$ (3–0), nhưng $k=7 \\to c_2$ (4–3)!",
        script_verified=True,
        figures=[FIG_KNN_8ROWS],
        table_data=TABLE_KNN_8ROWS,
        shared_ctx="it3190-ctx-knn-8rows",
    ),

    make_q(
        "it3190-q-ck212-018", "it3190-tp-knn-algorithm", "multiple_choice",
        r"Các ưu điểm của giải thuật học láng giềng gần nhất (k-NN) so với giải thuật máy vector hỗ trợ (SVM) là ...",
        [
            (r"k-NN đòi hỏi ít thời gian tính toán tổng thể hơn SVM", r"Sai: Tuy train nhanh nhưng dự đoán k-NN phải duyệt toàn bộ $M$ mẫu ($O(Md)$ mỗi truy vấn), thường chậm hơn rất nhiều so với SVM tuyến tính ($O(d)$) hoặc SVM thưa (chỉ tính trên SV) khi số truy vấn lớn."),
            (r"k-NN không tốn chi phí xây dựng (học) mô hình trong giai đoạn huấn luyện", r"Đúng: k-NN là *lazy learning*, chỉ lưu tập ví dụ học (`L7` tr. 21), còn SVM phải giải bài toán tối ưu bậc hai (QP)."),
            (r"k-NN có thể là tối ưu Bayes với các điều kiện phù hợp", r"Đúng: Slide `L7` tr. 13 và tr. 21 khẳng định *'k-NN là một phương pháp tối ưu Bayes nếu gặp một số điều kiện'* (như $M \to \infty$, $k \to \infty$, $k/M \to 0$)."),
            (r"k-NN tốn ít chi phí hơn cho việc đưa ra dự đoán", r"Sai: Đây là **nhược điểm** của k-NN — tốn nhiều thời gian và bộ nhớ khi dự đoán."),
            (r"k-NN có độ chính xác cao hơn linear SVM trong thực tế", r"Sai: Theo định lý *No-Free-Lunch* (`L1` tr. 29), không có thuật toán nào luôn chính xác hơn trên mọi bài toán; thực tế với dữ liệu nhiều chiều (như văn bản), linear SVM thường vượt trội k-NN."),
        ],
        [1, 2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 13 (k-NN tối ưu Bayes dưới điều kiện phù hợp) và tr. 21 (ưu điểm: chi phí huấn luyện thấp, đa lớp tự nhiên, tối ưu Bayes về lý thuyết; nhược điểm: chi phí dự đoán cao).",
        r"Hai ưu điểm của k-NN so với SVM là: không tốn chi phí học mô hình khi huấn luyện và có thể đạt tối ưu Bayes dưới các điều kiện phù hợp.",
        r"Ngoài 2 ý trên, slide `L7` tr. 21 còn nêu k-NN tự nhiên hỗ trợ phân lớp đa lớp (không cần dựng nhiều bộ phân lớp nhị phân như SVM cơ bản), còn nhược điểm lớn nhất là chi phí tính khoảng cách & lưu trữ lớn ở pha dự đoán.",
        (
            ("So sánh pha huấn luyện vs dự đoán", r"k-NN lợi thế ở pha nào và bất lợi ở pha nào so với SVM?"),
            ("Nhớ slide L7 tr. 13 & 21", r"Khi $M \to \infty$ cùng điều kiện phù hợp về $k$, k-NN có tính chất lý thuyết gì?"),
            ("Áp dụng định lý No-Free-Lunch", r"Có khẳng định được k-NN *luôn* chính xác hơn linear SVM trong thực tế không?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 6, "Câu 18"),
            sr_slide("it3190-mat-011", 13, "Bayes consistency of k-NN"),
            sr_slide("it3190-mat-011", 21, "k-NN pros and cons"),
        ],
        ["knn", "svm", "comparison", "bayes-optimal"],
        takeaway="Ưu điểm k-NN (L7 tr. 21): train $O(1)$ (chỉ lưu), đa lớp tự nhiên, tiệm cận tối ưu Bayes; nhược: test chậm & tốn RAM.",
    ),

    make_q(
        "it3190-q-ck212-022", "it3190-tp-data-cleaning", "single_choice",
        r"Tiền xử lý dữ liệu (Data preprocessing) có thể xem như ...",
        [
            (r"quá trình quyết định định dạng về dữ liệu và thu thập dữ liệu", r"Sai: Đó là bước *data requirements & data collection* diễn ra **trước** tiền xử lý. *(Lưu ý: bản giải SV 23/40 ở CK 20212 tr. 8 đánh dấu V nhầm vào câu này!)*"),
            (r"quá trình biến đổi dữ liệu thô tới một dạng thích hợp cho bước phân tích", r"Đúng: Slide `L2` tr. 6–7 mô tả tiền xử lý gồm làm sạch, tích hợp, chuyển đổi và giảm chiều nhằm biến dữ liệu thô (thiếu, nhiễu, bất nhất) thành dạng phù hợp cho học máy/khai phá dữ liệu."),
            (r"phân tích một số tính chất chính của tập dữ liệu", r"Sai: Đó là bước *khám phá / hiểu dữ liệu (data understanding / exploration)*."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 6–7 (tiền xử lý biến đổi dữ liệu thô thành dạng sạch, nhất quán, chuẩn hóa để phân tích). Chú ý: dấu tick V trên phương án 'quyết định định dạng và thu thập dữ liệu' trong PDF SV CK 20212 (23/40) là SAI! Lặp lại ở CK 20221 p.28 (Q4) và IT3191E CK 20222 Q7 (`#4fb77e`).",
        r"Tiền xử lý dữ liệu là quá trình biến đổi **dữ liệu thô** sang một **dạng thích hợp** cho bước phân tích/mô hình hóa.",
        r"Trong quy trình ML (`L1` tr. 14), thứ tự là: Thu thập dữ liệu (`collection`) $\to$ Hiểu dữ liệu (`understanding`) $\to$ **Tiền xử lý (`preparation / preprocessing`)** $\to$ Mô hình hóa (`modeling`).",
        (
            ("Đặt vào đúng vị trí quy trình", r"Tiền xử lý đứng *sau* bước thu thập dữ liệu hay *bao gồm* việc thu thập?"),
            ("Phân biệt với Data understanding", r"Thống kê/trực quan hóa để hiểu tính chất cơ bản là *data understanding*."),
            ("Đầu vào & đầu ra của tiền xử lý", r"Đầu vào là dữ liệu thô (raw data); đầu ra là dữ liệu sẵn sàng cho thuật toán học máy."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 8, "Câu 22"),
            sr_exam("it3190-mat-017", 28, "Câu 4"),
            sr_exam("it3190-mat-018", 3, "Q7 (#4fb77e)"),
            sr_slide("it3190-mat-007", 7, "Data preprocessing pipeline"),
        ],
        ["preprocessing", "definition", "student-key-trap", "multi-exam"],
        pitfalls=["Cảnh giác tài liệu sinh viên CK 20212 (điểm 23/40) đánh dấu V nhầm vào 'thu thập dữ liệu'!"],
        takeaway="Data preprocessing = raw data $\\to$ suitable form for analysis (cleaning, integration, transformation, reduction).",
    ),

    make_q(
        "it3190-q-ck212-023", "it3190-tp-data-cleaning", "single_choice",
        r"Phát biểu nào sau đây là **SAI** về tiền xử lý dữ liệu? *(Ghi chú: đề gốc viết lỗi chính tả 'dữ toàn bộ', chuẩn là 'giữ toàn bộ')*",
        [
            (r"Tiền xử lý giữ toàn bộ thông tin từ tập dữ liệu gốc", r"SAI (chọn): Các thao tác như xóa mẫu thiếu/ngoại lai, làm trơn nhiễu, tổng hợp (aggregation), chọn thuộc tính, giảm chiều, rời rạc hóa (`L2` tr. 11–18) đều thường gây **mất mát một phần thông tin** (chỉ giữ ngữ nghĩa cốt lõi)!"),
            (r"Tiền xử lý thường được yêu cầu trước bất kỳ một bước phân tích sâu hơn trên một tập dữ liệu cho trước", r"ĐÚNG (không chọn): Dữ liệu thực tế thường thiếu, nhiễu, không nhất quán nên cần tiền xử lý trước khi phân tích sâu. *(Lưu ý: lời giải SV 23/40 CK 20212 tr. 8 chọn nhầm câu này!)*"),
            (r"Tiền xử lý thường dẫn đến một số mất mát thông tin trên một tập dữ liệu cho trước", r"ĐÚNG (không chọn): Ví dụ rời rạc hóa tuổi `23 -> Young` làm mất con số chính xác `23`, nhưng giúp giảm nhiễu và tổng quát hóa tốt hơn."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 6–7, 11, 17–18: tiền xử lý xóa mẫu thiếu/lỗi, tổng hợp, rời rạc hóa và giảm chiều (chỉ giữ *ngữ nghĩa cốt lõi*, không giữ nguyên 100% thông tin thô). Chú ý: phát biểu 1 và 3 đối lập trực tiếp; lời giải SV 23/40 ở CK 20212 tr. 8 viết nhầm 'Đáp án đúng: b' (bỏ qua mâu thuẫn 1 vs 3)! Lặp lại ở CK 20242 Q26 (`#2f9f9d`).",
        r"Phát biểu **SAI** là: *'Tiền xử lý giữ toàn bộ thông tin từ tập dữ liệu gốc'* — thực tế nó thường chấp nhận mất mát một phần thông tin chi tiết/nhiễu.",
        r"Nhận xét logic cực nhanh: hai phương án *'giữ toàn bộ thông tin'* và *'thường dẫn đến một số mất mát thông tin'* mâu thuẫn trực tiếp nhau, nên chắc chắn 1 trong 2 là câu SAI. Khi ta xóa outlier, bỏ cột dư thừa hay rời rạc hóa số thực thành khoảng, thông tin chi tiết chắc chắn không còn giữ nguyên $100\%$.",
        (
            ("Tìm cặp mệnh đề mâu thuẫn", r"So sánh phát biểu nói về 'giữ toàn bộ thông tin' và 'dẫn đến một số mất mát thông tin'."),
            ("Thử 1 phép tiền xử lý cụ thể", r"Nếu chuyển chiều cao `1.68m` thành `Medium` (rời rạc hóa) hoặc xóa dòng có ô thiếu, ta có khôi phục được dữ liệu gốc $100\%$ không?"),
            ("Kết luận câu SAI", r"Trong hai câu đối lập, câu nào không đúng với thực tế làm sạch & giảm chiều?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 8, "Câu 23"),
            sr_exam("it3190-mat-019", 9, "Q26 (#2f9f9d)"),
            sr_slide("it3190-mat-007", 17, "Dimension reduction keeps core semantics"),
        ],
        ["preprocessing", "information-loss", "student-key-trap", "multi-exam"],
        pitfalls=["Đề thi SV CK 20212 (23/40) viết nhầm đáp án 'b' dù 'a' và 'c' phủ định trực tiếp nhau!"],
        takeaway="Tiền xử lý giữ *ngữ nghĩa cốt lõi* (core signal) nhưng thường làm mất một phần thông tin chi tiết/nhiễu.",
    ),

    make_q(
        "it3190-q-ck212-024", "it3190-tp-probability-bayes", "single_choice",
        r"Khi mô hình hóa dữ liệu, sự không chắc chắn (uncertainty) có thể xuất hiện ở đâu?",
        [
            (r"Những nơi đã được liệt kê trong các lựa chọn khác", r"Đúng: Slide `L9` tr. 6 liệt kê đầy đủ **cả 3 nguồn** không chắc chắn: (1) do đo đạc trong tập dữ liệu $D$, (2) của bộ tham số $\theta$, và (3) về tính chính xác của lớp mô hình $H$!"),
            (r"Bộ tham số của một mô hình (hàm) đã học được", r"Chưa đủ: Chỉ mới là $1$ trong $3$ nguồn không chắc chắn (tham số $\theta$)."),
            (r"Lớp mô hình (lớp hàm) đang dùng", r"Chưa đủ: Chỉ mới là $1$ trong $3$ nguồn không chắc chắn (mô hình $H$)."),
            (r"Tập dữ liệu thu thập được", r"Chưa đủ: Chỉ mới là $1$ trong $3$ nguồn không chắc chắn (đo đạc / dữ liệu $D$)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 6: 'Sự không chắc chắn xuất hiện trong bất kỳ bước nào: do đo đạc (D), của tham số (θ), về tính chính xác của mô hình (H).' Chú ý: đây là câu `Select one:` và sinh viên CK 20212 (23/40) ghi nhầm 'b, c' (bỏ sót D và không chọn phương án bao hàm!).",
        r"Sự không chắc chắn xuất hiện ở **cả ba** nơi: dữ liệu $D$, bộ tham số $\theta$, và lớp mô hình $H$.",
        r"Vì dữ liệu thực tế luôn có nhiễu đo đạc ($D$), dữ liệu hữu hạn nên tham số ước lượng không tuyệt đối chính xác ($\theta$), và ta không biết chắc lớp hàm giả thuyết có chứa hàm thật hay không ($H$), lý thuyết xác suất được dùng để mô hình hóa cả ba (`L9` tr. 6).",
        (
            ("Chú ý dạng câu hỏi", r"Đây là câu chọn **một** đáp án (`Select one`), có một phương án gộp tất cả các lựa chọn còn lại."),
            ("Nhớ 3 ký hiệu ở slide L9 tr. 6", r"Slide nêu sự không chắc chắn ở $D$ (đo đạc), $\theta$ (tham số), và $H$ (mô hình)."),
            ("Kiểm tra từng phương án lẻ", r"Cả dữ liệu, tham số, lẫn lớp hàm đều có bất định $\Rightarrow$ chọn phương án bao trùm!"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 8, "Câu 24"),
            sr_slide("it3190-mat-013", 6, "Sources of uncertainty"),
        ],
        ["probabilistic-model", "uncertainty", "student-key-trap"],
        disable_shuffle=True,
        takeaway="3 nguồn bất định (L9 tr. 6): dữ liệu/đo đạc ($D$), tham số ($\\theta$), và lớp mô hình ($H$).",
    ),

    make_q(
        "it3190-q-ck212-025", "it3190-tp-probability-bayes", "single_choice",
        r"Trong định lý Bayes, **xác suất hậu nghiệm (Posterior probability)** nói đến đại lượng nào?",
        [
            (r"Xác suất để một quan sát (sự kiện) xuất hiện khi biết trước một mô hình hoặc giả thuyết", r"Sai: Đó là **hàm khả năng (likelihood)** $P(D \mid \theta)$."),
            (r"Tri thức ban đầu của một mô hình trước khi xem dữ liệu", r"Sai: Đó là **xác suất tiên nghiệm (prior)** $P(\theta)$."),
            (r"Xác suất của một mô hình hoặc giả thuyết khi cho trước (một tập) dữ liệu đã quan sát", r"Đúng: Xác suất hậu nghiệm là $P(\theta \mid D) = \frac{P(D \mid \theta)P(\theta)}{P(D)}$ (`L9` tr. 23)."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 23: '$P(\theta|D)$ xác suất hậu nghiệm của $\theta$ khi đã quan sát được tập dữ liệu $D$.' Lặp lại ở IT3191E CK 20222 Q26 (`#265f13`).",
        r"Xác suất hậu nghiệm $P(\theta \mid D)$ là xác suất của mô hình/giả thuyết $\theta$ **sau khi** đã biết dữ liệu $D$.",
        r"Trong $P(\theta \mid D) = \frac{P(D \mid \theta)P(\theta)}{P(D)}$: $P(\theta)$ là **tiên nghiệm (prior)**, $P(D \mid \theta)$ là **khả năng (likelihood)**, $P(D)$ là **bằng chứng (evidence)**, và $P(\theta \mid D)$ là **hậu nghiệm (posterior)**.",
        (
            ("Dịch nghĩa 'hậu nghiệm'", r"*Hậu* = sau, *nghiệm* = quan sát/thử nghiệm $\Rightarrow$ biết gì trước (nằm sau dấu `|`)?"),
            ("Viết định lý Bayes", r"So sánh $P(\theta \mid D)$ và $P(D \mid \theta)$: cái nào là posterior, cái nào là likelihood?"),
            ("Khớp câu chữ", r"Điều kiện *'khi cho trước dữ liệu $D$'* tương ứng với vế `| D`."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 9, "Câu 25"),
            sr_exam("it3190-mat-018", 8, "Q26 (#265f13)"),
            sr_slide("it3190-mat-013", 23, "Bayes theorem terminology"),
        ],
        ["bayes-theorem", "posterior", "likelihood", "prior", "multi-exam"],
        takeaway=r"$P(\theta)$: prior | $P(D|\theta)$: likelihood | $P(\theta|D)$: posterior.",
    ),

    make_q(
        "it3190-q-ck212-028", "it3190-tp-hard-soft-svm", "single_choice",
        r"Nhắc lại hàm mục tiêu của soft-margin SVM có dạng $\|\mathbf{w}\|^2 + C \sum_i \xi_i$. Trong các giá trị sau, giá trị nào của $C$ **rất có thể dẫn đến quá khớp (overfitting)** nhất?",
        [
            (r"$C = 100$", r"Đúng: $C$ lớn nhất phạt cực nặng mọi vi phạm lề $\xi_i$, ép siêu phẳng cố gắng phân loại đúng cả các điểm nhiễu/ngoại lai với lề hẹp $\Rightarrow$ dễ overfitting nhất!"),
            (r"$C = 0.001$", r"Sai: $C$ rất nhỏ cho phép nhiều vi phạm lề để ưu tiên lề rộng tối đa $\Rightarrow$ xu hướng **underfitting**."),
            (r"$C = 0.01$", r"Sai: $C$ nhỏ ưu tiên lề rộng và điều chuẩn mạnh (giảm overfitting)."),
            (r"$C = 1$", r"Sai: Mức cân bằng trung bình, ít nguy cơ overfitting hơn nhiều so với $C = 100$."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 27 (dạng tương đương Hinge loss với $\lambda \propto 1/C$) và tr. 32 ($0 \le \alpha_i \le C$). $C$ càng lớn thì phạt lỗi train càng nặng $\to$ tiến về hard-margin $\to$ dễ overfitting nhất. Lặp lại ở CK 20242 Q14 (`#086f91`).",
        r"$C = 100$ (giá trị **lớn nhất**) dễ gây overfitting nhất trong soft-margin SVM.",
        r"Vì $C$ nhân với tổng lỗi vi phạm lề $\sum_i \xi_i$, khi $C$ rất lớn mô hình gần như không dung thứ bất kỳ điểm sai/vi phạm nào (tiệm cận hard-margin SVM khi $C \to +\infty$), khiến lề $2/\|\mathbf{w}\|$ bị thu hẹp và siêu phẳng bị kéo theo nhiễu.",
        (
            ("Xem vai trò của C", r"$C$ đứng trước thành phần phạt lỗi $\sum_i \xi_i$ — $C$ lớn nghĩa là phạt lỗi train nặng hay nhẹ?"),
            ("So sánh C = 100 với C = 0.001", r"Khi $C \to +\infty$, soft-margin SVM tiến về mô hình nào?"),
            ("Chọn cực trị phù hợp", r"Cố ép lỗi train về $0$ bất chấp nhiễu tương ứng với $C$ lớn nhất hay nhỏ nhất?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 10, "Câu 28"),
            sr_exam("it3190-mat-019", 5, "Q14 (#086f91)"),
            sr_slide("it3190-mat-005", 27, "Soft-margin SVM & C"),
        ],
        ["svm", "soft-margin", "hyperparameter-c", "overfitting", "multi-exam"],
        pitfalls=["Đừng nhầm $C$ của SVM với $\\lambda$ của Ridge: SVM cần $C$ **lớn** để overfit, còn Ridge cần $\\lambda$ **nhỏ** để overfit!"],
        takeaway=r"Soft-margin SVM: $C = 100$ (lớn) $\to$ phạt nặng, lề hẹp, dễ overfitting; $C = 0.001$ (nhỏ) $\to$ lề rộng, dễ underfitting.",
    ),

    make_q(
        "it3190-q-ck212-029", "it3190-tp-hard-soft-svm", "true_false",
        r"Thuật toán SVM chuẩn **trực tiếp** mang lại xác suất hậu nghiệm $P(y = 1 \mid \mathbf{x})$ và $P(y = 0 \mid \mathbf{x})$?",
        [
            (r"Đúng (True)", r"Sai: SVM chuẩn là mô hình phân biệt dựa trên hình học (lề cực đại), chỉ xuất giá trị hàm quyết định $f(\mathbf{x}) = \langle \mathbf{w}, \mathbf{x} \rangle + b \in \mathbb{R}$ và nhãn $\text{sign}(f(\mathbf{x})) \in \{-1, +1\}$, **không** phải xác suất trong $[0, 1]$."),
            (r"Sai (False)", r"Đúng: SVM chuẩn không trực tiếp trả về xác suất hậu nghiệm (muốn có xác suất phải hiệu chỉnh hậu kỳ như Platt scaling — nằm ngoài SVM cơ bản)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 22, 35–36: ranh giới quyết định SVM dự đoán nhãn theo $\text{sign}(\langle \mathbf{w}^*, \mathbf{x} \rangle + b^*) \in \{-1, +1\}$, không tính xác suất hậu nghiệm như Naïve Bayes (`L9`).",
        r"**Sai** — SVM chuẩn chỉ trả về khoảng cách có dấu $\mathbf{w}^T\mathbf{x} + b$ và nhãn $\{-1, +1\}$, không trực tiếp sinh xác suất hậu nghiệm.",
        r"Khác với bộ phân loại Bayes (`L9` tr. 41) ước lượng trực tiếp $P(c \mid \mathbf{x})$, hàm quyết định $f(\mathbf{x}) = \sum_{i \in SV} \alpha_i y_i K(\mathbf{x}_i, \mathbf{x}) + b$ của SVM nhận giá trị trên toàn trục $(-\infty, +\infty)$.",
        (
            ("Nhớ công thức dự đoán của SVM", r"SVM phân lớp mẫu $\mathbf{z}$ bằng phép toán nào trên $\langle \mathbf{w}^*, \mathbf{z} \rangle + b^*$?"),
            ("Kiểm tra miền giá trị", r"Giá trị $\langle \mathbf{w}^*, \mathbf{z} \rangle + b^*$ có nằm trong $[0, 1]$ và có tổng bằng $1$ không?"),
            ("So với Naïve Bayes", r"Mô hình nào dựa trên xác suất hậu nghiệm, mô hình nào dựa trên siêu phẳng lề cực đại?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 10, "Câu 29"),
            sr_slide("it3190-mat-005", 35, "SVM decision boundary"),
        ],
        ["svm", "posterior", "true-false"],
        takeaway="SVM là bộ phân lớp hình học (trả về dấu của $\\mathbf{w}^T\\mathbf{x}+b$), KHÔNG trực tiếp sinh xác suất hậu nghiệm.",
    ),

    make_q(
        "it3190-q-ck212-031", "it3190-tp-hard-soft-svm", "multiple_choice",
        r"Những phát biểu nào sau đây là **đúng** về SVM (với hàm mục tiêu soft-margin $\frac{1}{2}\|\mathbf{w}\|^2 + C\sum_i \xi_i$)?",
        [
            (r"Tăng tham số $C$ hướng tới giảm lỗi huấn luyện", r"Đúng: $C$ càng lớn, mức phạt trên các biến nới lỏng $\xi_i$ càng nặng nên thuật toán ưu tiên giảm $\sum_i \xi_i$ (giảm lỗi trên tập học)."),
            (r"Tăng tham số $C$ hướng tới giảm lề (lề hẹp hơn)", r"Đúng: Để giảm $\sum_i \xi_i$, thuật toán chấp nhận $\|\mathbf{w}\|^2$ lớn hơn $\Rightarrow$ độ rộng lề $\frac{2}{\|\mathbf{w}\|}$ **giảm**."),
            (r"Hard-margin SVM là một trường hợp đặc biệt của soft-margin SVM khi $C$ được cho bằng $0$", r"SAI (bẫy kinh điển!): Hard-margin SVM yêu cầu mọi $\xi_i = 0$, tức phạt vi phạm **vô cùng lớn**: **$C \to +\infty$**, KHÔNG phải $C = 0$! *(Cảnh giác: lời giải SV 23/40 ở CK 20212 tr. 10 tick nhầm V vào câu này!)*"),
            (r"Tăng tham số $C$ hướng tới giảm nhạy cảm với ngoại lai (outliers)", r"Sai: Ngược lại, tăng $C$ làm mô hình **nhạy cảm hơn** với ngoại lai vì cố gắng phân loại đúng cả điểm nhiễu."),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 25–27, 32: với $\frac{1}{2}\|\mathbf{w}\|^2 + C\sum \xi_i$ và $0 \le \alpha_i \le C$, khi $C = 0$ thì tối ưu cho $\mathbf{w}^* = \mathbf{0}$ (không phạt lỗi gì cả!); chỉ khi $C \to +\infty$ mới buộc mọi $\xi_i = 0$ (hard-margin SVM!). Lời giải SV 23/40 trong `ck-20212` p.10 chọn sai `{a, b, c}`.",
        r"Tăng $C$ hướng tới **giảm lỗi huấn luyện** và **giảm độ rộng lề**; hard-margin SVM là trường hợp **$C \to +\infty$** (KHÔNG phải $C = 0$!).",
        r"Kiểm tra nhanh $C = 0$: hàm mục tiêu thành $\min \frac{1}{2}\|\mathbf{w}\|^2$ (không phạt $\xi_i$), cho nghiệm tầm thường $\mathbf{w}^* = \mathbf{0}$ (mọi điểm đều có thể vi phạm!). Ngược lại, khi $C \to +\infty$, chỉ cần một điểm $\xi_i > 0$ sẽ đẩy hàm mục tiêu tới $+\infty$, buộc mọi $\xi_i = 0$ — chính là hard-margin SVM (khi dữ liệu phân tách tuyến tính).",
        (
            ("Thử thay C = 0 vào hàm mục tiêu", r"Nếu $C = 0$, $\frac{1}{2}\|\mathbf{w}\|^2 + 0 \cdot \sum \xi_i$ có còn phạt các mẫu sai lớp không?"),
            ("Khi nào bắt buộc mọi xi_i = 0?", r"Phải đặt $C$ bằng $0$ hay $C \to +\infty$ để không cho phép bất kỳ vi phạm lề nào?"),
            ("Quan hệ đánh đổi khi tăng C", r"Tăng $C \implies \sum \xi_i \downarrow$ (lỗi train giảm) và $\|\mathbf{w}\| \uparrow \implies \frac{2}{\|\mathbf{w}\|} \downarrow$ (lề hẹp hơn)."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 10, "Câu 31"),
            sr_slide("it3190-mat-005", 27, "Soft-margin objective"),
            sr_slide("it3190-mat-005", 32, "Dual constraint 0 <= alpha_i <= C"),
        ],
        ["svm", "hard-margin", "soft-margin", "hyperparameter-c", "student-key-trap"],
        pitfalls=["Đừng tin mù quáng bản PDF sinh viên CK 20212 (23/40) — ở đây SV nhầm $C=0$ (sai!) với $\\lambda=0$ trong dạng Hinge loss $\\frac{1}{r}\\sum \\xi_i + \\lambda \\|\\mathbf{w}\\|^2$!"],
        takeaway=r"Hard-margin SVM = Soft-margin khi $C \to +\infty$ (tương đương $\lambda \to 0^+$).",
    ),

    make_q(
        "it3190-q-ck212-033", "it3190-tp-decision-tree-id3", "single_choice",
        r"Trong quá trình phát triển cây quyết định cho bài toán phân loại, độ phân biệt (discriminativeness) được dùng để lựa chọn thuộc tính kiểm tra cho $1$ nút trung gian. Một thuộc tính có độ phân biệt cao ...",
        [
            (r"nhằm giảm độ hỗn tạp của tập học khi được phân chia vào các nhánh mới.", r"Đúng: Thuộc tính phân biệt tốt (Information Gain cao) tách tập mẫu thành các tập con thuần nhất hơn $\Rightarrow$ **giảm độ hỗn tạp (Entropy)** mạnh nhất (`L8` tr. 14–17)."),
            (r"nhằm tăng độ hỗn tạp của tập học khi được phân chia vào các nhánh mới.", r"Sai: Nếu độ hỗn tạp tăng thì các nhánh con càng pha trộn nhiều lớp, vô ích cho phân loại."),
            (r"nhằm giảm độ phân biệt (discriminativeness) của tập học khi được phân chia vào các nhánh mới.", r"Sai: Diễn đạt sai mục tiêu — ta muốn các nhánh con thuần nhất hơn (giảm Entropy)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 14–17 (chọn thuộc tính tối đa hóa Information Gain = tối đa hóa độ giảm Entropy/độ hỗn tạp). Lặp lại ở CK 20242 Q5 (`#011705`).",
        r"Thuộc tính có độ phân biệt cao giúp **giảm mạnh độ hỗn tạp (Entropy)** khi chia tập học vào các nhánh con.",
        r"Mục tiêu ở nút lá là tập mẫu **thuần nhất** (Entropy $= 0$, tất cả cùng một nhãn lớp). Vì vậy tại mỗi nút trung gian ta chọn thuộc tính làm giảm Entropy nhiều nhất.",
        (
            ("Nút lá lý tưởng có Entropy bằng mấy?", r"Một tập gồm 100% nhãn `Yes` có độ hỗn tạp bằng $0$ hay $1$?"),
            ("Liên hệ với Information Gain", r"$\text{Gain}(S, A) = H(S) - H(S|A)$ lớn nhất khi $H(S|A)$ nhỏ nhất hay lớn nhất?"),
            ("Chọn chiều biến thiên đúng", r"Chia tốt $\implies$ độ hỗn tạp các nhánh con *giảm*."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 11, "Câu 33"),
            sr_exam("it3190-mat-019", 2, "Q5 (#011705)"),
            sr_slide("it3190-mat-012", 14, "Attribute selection"),
            sr_slide("it3190-mat-012", 17, "Information Gain"),
        ],
        ["decision-tree", "entropy", "information-gain", "multi-exam"],
        takeaway="Chọn thuộc tính chia nút = tối đa hóa độ giảm độ hỗn tạp (max Information Gain / min Entropy có trọng số).",
    ),

    make_q(
        "it3190-q-ck212-034", "it3190-tp-pruning-random-forest", "multiple_choice",
        r"Vấn đề học quá khớp (overfitting) trong phương pháp học cây quyết định có thể được xử lý bằng cách ...",
        [
            (r"ngừng sớm đối với quá trình phát triển cây quyết định (early stopping / pre-pruning)", r"Đúng: Chiến lược 1 trong slide `L8` tr. 29 — dừng mở rộng cây trước khi khớp hoàn hảo tập huấn luyện."),
            (r"phát triển hoàn chỉnh (đầy đủ) cây quyết định", r"Sai: Chỉ phát triển cây đầy đủ mà **không** cắt tỉa lại chính là nguyên nhân **gây ra** overfitting (`L8` tr. 26–28)!"),
            (r"giảm số lượng các ví dụ huấn luyện", r"Sai: Ít ví dụ huấn luyện hơn làm cây càng dễ quá khớp nhiễu."),
            (r"giảm số lượng các thuộc tính đầu vào", r"Sai: Đây không phải một trong 2 chiến lược cắt tỉa chuẩn trong `L8` tr. 29–32 (dù bỏ thuộc tính nhiễu là bước tiền xử lý chung; trong câu chuẩn của đề 20212 & IT3191E 20222, hai đáp án đúng trực tiếp là ngừng sớm và rule post-pruning)."),
            (r"chuyển đổi cây quyết định thành một tập các luật, rồi tiến hành cắt tỉa các luật đó (rule post-pruning)", r"Đúng: Chiến lược 2 (`L8` tr. 29–32) — học cây đầy đủ, đổi thành tập luật rồi rút gọn từng điều kiện dư thừa trên tập validation (used in C4.5)."),
        ],
        [0, 4], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 29 (2 chiến lược: ngừng sớm & tỉa cây đầy đủ) và tr. 32 (Rule post-pruning: chuyển thành tập luật rồi rút gọn). Lặp lại ở IT3191E CK 20222 Q31 (`#dc8ba6`).",
        r"Hai cách xử lý overfitting kinh điển của cây quyết định (theo slide `L8`): **ngừng sớm** (pre-pruning) và **rule post-pruning** (chuyển sang tập luật rồi cắt tỉa).",
        r"Slide `L8` tr. 29–32 nêu đúng 2 nhóm: (1) Pre-pruning (ngừng phát triển cây sớm); (2) Post-pruning (dựng cây đầy đủ rồi cắt tỉa — gồm *reduced-error pruning* và *rule post-pruning*). Trong thực tế post-pruning thường hiệu quả hơn ngừng sớm.",
        (
            ("Nhớ slide L8 tr. 29", r"Có 2 chiến lược chống overfitting cho cây quyết định: trước khi mọc xong và sau khi mọc xong."),
            ("Nhớ tên 2 kỹ thuật post-pruning", r"*Reduced-error pruning* và *Rule post-pruning* (đổi cây thành luật rồi tỉa luật)."),
            ("Loại phương án làm nặng thêm", r"Mọc cây đầy đủ (không tỉa) và giảm số ví dụ train đều gây overfitting nặng hơn."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 11, "Câu 34"),
            sr_exam("it3190-mat-018", 10, "Q31 (#dc8ba6)"),
            sr_slide("it3190-mat-012", 29, "Two pruning strategies"),
            sr_slide("it3190-mat-012", 32, "Rule post-pruning"),
        ],
        ["decision-tree", "overfitting", "pruning", "rule-post-pruning", "multi-exam"],
        takeaway="Chống overfitting ở Decision Tree: (1) ngừng sớm (pre-pruning), (2) post-pruning (reduced-error & rule post-pruning).",
    ),

    make_q(
        "it3190-q-ck212-035", "it3190-tp-pruning-random-forest", "multiple_choice",
        r"Những phát biểu nào sau đây là **SAI** về Rừng ngẫu nhiên (Random Forest)?",
        [
            (r"Để đạt độ chính xác cao hơn, rừng ngẫu nhiên cần thực hiện việc cắt tỉa (pruning) đối với các cây để giảm bớt vấn đề học quá khớp", r"SAI (chọn): Slide `L8` tr. 39 ghi rõ: *'Cây đó sẽ được sinh ra với cỡ lớn nhất, mà **không** dùng cắt tỉa.'*"),
            (r"Các cây quyết định riêng lẻ có thể không tốt trong dự đoán, nhưng sự kết hợp đơn giản của chúng có thể mạnh hơn nhiều", r"ĐÚNG (không chọn): Bản chất của ensemble / Bagging / Random Forests (`L8` tr. 37–39)."),
            (r"Rừng ngẫu nhiên (Random forest) kết hợp các cây học quá khớp khác nhau để xử lý vấn đề học quá khớp", r"ĐÚNG (không chọn): Mỗi cây mọc tối đa không cắt tỉa trên 1 mẫu bootstrap (bias thấp, variance cao / overfitting riêng lẻ); khi lấy trung bình/bỏ phiếu các cây ít tương quan, phương sai giảm mạnh $\Rightarrow$ xử lý overfitting! *(Cảnh giác: lời giải SV 23/40 ở CK 20212 tr. 11 đánh dấu nhầm câu này là SAI!)*"),
            (r"Rừng ngẫu nhiên kết hợp các cây học quá khớp khác nhau để xử lý vấn đề học chưa khớp (underfitting)", r"SAI (chọn): Random Forest dùng Bagging để giảm **phương sai (overfitting)**, KHÔNG phải để xử lý underfitting (vốn từng cây không cắt tỉa đã có bias thấp)."),
        ],
        [0, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 37–39: Random Forest kết hợp (lấy trung bình/bỏ phiếu) nhiều cây mọc tối đa **không cắt tỉa** (từng cây có thể quá khớp mẫu bootstrap) với chọn ngẫu nhiên tập con thuộc tính để **chống overfitting** (giảm variance). Khớp với CK 20242 Q10 (`#4071ff`, 2 ô chọn). Lưu ý: lời giải SV 23/40 ở `ck-20212` p.11 chọn sai `{a, c, d}` vì hiểu nhầm ý `c`!",
        r"Hai phát biểu **SAI** là: *'RF cần cắt tỉa từng cây'* (RF KHÔNG cắt tỉa!) và *'RF kết hợp các cây quá khớp để xử lý underfitting'* (đúng ra là xử lý **overfitting**).",
        r"Vì mỗi cây trong Random Forest được huấn luyện đầy đủ không cắt tỉa trên tập bootstrap + chọn ngẫu nhiên tập con thuộc tính tại mỗi nút, từng cây riêng lẻ dễ quá khớp (high variance, low bias). Lấy trung bình dự đoán của $K$ cây ngẫu nhiên ít tương quan giúp triệt tiêu nhiễu/variance $\to$ chống overfitting hiệu quả!",
        (
            ("Nhớ 3 thành phần RF ở L8 tr. 39", r"Bagging + Chọn ngẫu nhiên thuộc tính & **không cắt tỉa** + Tổng hợp (trung bình/bỏ phiếu)."),
            ("So sánh cặp mệnh đề cuối", r"Cây mọc hết cỡ không cắt tỉa là cây có xu hướng overfitting; kết hợp nhiều cây như vậy nhằm giảm *overfitting* (variance) hay *underfitting* (bias)?"),
            ("Đọc kỹ từ khóa SAI", r"Chọn đúng 2 phát biểu SAI."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 11, "Câu 35"),
            sr_exam("it3190-mat-019", 4, "Q10 (#4071ff)"),
            sr_slide("it3190-mat-012", 39, "Random Forest 3 core components"),
        ],
        ["random-forest", "bagging", "pruning", "overfitting", "student-key-trap", "multi-exam"],
        pitfalls=["Tài liệu SV CK 20212 (23/40) gạt nhầm câu *'kết hợp các cây học quá khớp để xử lý quá khớp'* là sai — thực ra đó chính là nguyên lý giảm variance của Breiman (2001)!"],
        takeaway="Random Forest = nhiều cây **không cắt tỉa** (low bias, high variance) + Bagging + random feature subset $\\to$ chống **overfitting**.",
    ),

    make_q(
        "it3190-q-ck212-037", "it3190-tp-ml-overview", "single_choice",
        r"Sự khác nhau cơ bản nhất giữa **học có giám sát** (supervised learning) và **học không giám sát** (unsupervised learning) nằm ở đâu?",
        [
            (r"Ở mục tiêu của thuật toán học, vì học không giám sát thường không thực hiện phán đoán nào cả", r"Sai: Học không giám sát vẫn có thể gán cụm cho điểm mới, ước lượng mật độ, phát hiện bất thường hoặc gợi ý bằng luật kết hợp."),
            (r"Ở cách chúng ta huấn luyện một mô hình, học có giám sát đòi hỏi phải cung cấp hướng dẫn chi tiết từng bước để máy học", r"Sai: Máy tự tối ưu hàm mục tiêu từ cặp $(\mathbf{x}_i, y_i)$, không cần con người viết luật chi tiết từng bước."),
            (r"Ở tập dữ liệu huấn luyện, học có giám sát thường yêu cầu biết nhãn hoặc đầu ra cho mỗi quan sát trong giai đoạn huấn luyện", r"Đúng: Slide `L1` tr. 22 định nghĩa: Supervised dùng $\{(\mathbf{x}_i, y_i)\}_{i=1}^N$ (có nhãn/đầu ra $y_i$); Unsupervised chỉ dùng $\{\mathbf{x}_i\}_{i=1}^N$ (không có $y_i$)."),
            (r"Ở kiểu đầu ra, vì nó thường là các số thực trong học có giám sát", r"Sai: Học có giám sát gồm **cả** phân loại (đầu ra rời rạc) lẫn hồi quy (đầu ra số thực)."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 22: định nghĩa Supervised learning $\{x_i; y_i\}$ vs Unsupervised learning $\{x_i\}$. Lặp lại ở IT3191E CK 20222 Q2 (`#2fbde8`) và GK 20261 Q40.",
        r"Khác biệt cốt lõi nằm ở **tập dữ liệu huấn luyện**: học có giám sát có nhãn/đầu ra $y_i$ cho mỗi mẫu, còn không giám sát thì không.",
        r"Chính nhãn $y_i$ đóng vai trò 'người giám sát' (supervisor/teacher) cho phép thuật toán đo sai khác giữa dự đoán $f(\mathbf{x}_i)$ và đáp án thật $y_i$.",
        (
            ("Nhớ ký hiệu tập học D", r"So sánh $D = \{(\mathbf{x}_1, y_1), \dots, (\mathbf{x}_N, y_N)\}$ với $D = \{\mathbf{x}_1, \dots, \mathbf{x}_N\}$."),
            ("Vai trò của 'người giám sát'", r"Trong ML, cái gì đóng vai trò nhãn hướng dẫn?"),
            ("Loại bẫy kiểu đầu ra", r"Phân loại mèo/chó cũng là học có giám sát — đầu ra có phải số thực không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 12, "Câu 37"),
            sr_exam("it3190-mat-018", 1, "Q2 (#2fbde8)"),
            sr_exam("it3190-mat-020", 15, "Câu 40"),
            sr_slide("it3190-mat-002", 22, "Supervised vs Unsupervised"),
        ],
        ["supervised-learning", "unsupervised-learning", "multi-exam"],
        takeaway="Supervised = có nhãn $y_i$ trong tập học; Unsupervised = chỉ có $\\mathbf{x}_i$ không nhãn.",
    ),

    make_q(
        "it3190-q-ck212-038", "it3190-tp-ols-regression", "multiple_choice",
        r"Xét một mô hình hồi quy tuyến tính. Sau khi cực tiểu hóa hàm lỗi thực nghiệm (empirical loss / RSS), ta thu được một hàm $f^*(\mathbf{x})$ có **lỗi thực nghiệm bằng $0$**. Những phát biểu nào sau đây là **SAI**?",
        [
            (r"$f^*(\mathbf{x})$ có thể bị underfitting", r"SAI (chọn): Underfitting đòi hỏi lỗi trên tập huấn luyện **cao** (khớp kém dữ liệu đã biết). Một hàm đạt lỗi thực nghiệm $= 0$ (khớp hoàn hảo mọi điểm train $f^*(\mathbf{x}_i) = y_i$) **không thể** bị underfitting!"),
            (r"$f^*(\mathbf{x})$ có thể bị overfitting", r"ĐÚNG (không chọn): Nếu $n \ge M-1$ hoặc có nhiễu trong $y_i$, hàm tuyến tính đi qua chính xác mọi điểm nhiễu sẽ có $\text{RSS} = 0$ nhưng dự đoán rất tệ trên dữ liệu mới (overfitting)."),
            (r"$f^*(\mathbf{x})$ có thể có khả năng tổng quát hóa cao", r"ĐÚNG (không chọn): Nếu quy luật thật của dữ liệu đúng là tuyến tính và không có nhiễu (với đủ mẫu $M \gg n$), thì $f^*(\mathbf{x})$ vừa có $\text{RSS} = 0$ vừa khôi phục đúng hàm thật $\Rightarrow$ tổng quát hóa cao! *(Chú ý: SV 23/40 ở CK 20212 tr. 12 tick nhầm V vào câu này là SAI!)*"),
            (r"$f^*(\mathbf{x})$ có khả năng tổng quát hóa cao nhất trong lớp hàm dạng tuyến tính", r"SAI (chọn): Khẳng định chắc chắn tuyệt đối này sai — do tồn tại sai số tổng quát hóa $|\frac{1}{M}\text{RSS}(f) - \mathbb{E}[r(\mathbf{x})]|$ (`L3` tr. 10), khi có nhiễu thì một hàm Ridge ($\text{RSS} > 0$) có thể tổng quát hóa **tốt hơn** $f^*$ ($\text{RSS} = 0$)!"),
            (r"$f^*(\mathbf{x})$ có thể có khả năng tổng quát hóa tệ", r"ĐÚNG (không chọn): Khi bị overfitting (ví dụ $M = 2$ điểm nhiễu trong không gian 2D hay $n > M$), lỗi test có thể cực lớn."),
        ],
        [0, 3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1` tr. 33 (định nghĩa overfitting/underfitting) và `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 10, 14, 17, 23 (lỗi thực nghiệm RSS=0 không đảm bảo lỗi tổng quát hóa thấp nhất — Ridge có RSS train lớn hơn OLS nhưng Test RSS nhỏ hơn!). Khớp với CK 20242 Q1 (`#bd7229`, 2 ô chọn). Lưu ý: SV 23/40 CK 20212 p.12 chọn nhầm 'có thể tổng quát hóa cao' là SAI.",
        r"Khi $\text{RSS}(f^*) = 0$, hai phát biểu **SAI** là: *'có thể bị underfitting'* (lỗi train = 0 không thể underfit!) và *'chắc chắn có khả năng tổng quát cao nhất'* (vẫn có thể bị overfitting khi có nhiễu).",
        r"Chú ý sự khác biệt giữa **'có thể'** (tồn tại trường hợp xảy ra) và khẳng định **tuyệt đối**: với $\text{RSS} = 0$, $f^*$ *có thể* tổng quát tốt (dữ liệu thật tuyến tính, sạch, đủ mẫu) và cũng *có thể* overfitting / tổng quát tệ (ít mẫu, có nhiễu, nhiều chiều). Nhưng nó *không thể* underfitting và *không đảm bảo* tổng quát cao nhất.",
        (
            ("Chú ý từ khóa 'có thể' vs khẳng định tuyệt đối", r"Nếu $y = 2x + 1$ hoàn toàn không nhiễu với 1000 điểm, $f^*(x) = 2x + 1$ có $\text{RSS} = 0$ và tổng quát hóa thế nào?"),
            ("Nếu có 2 điểm bị nhiễu thì sao?", r"Đường thẳng qua 2 điểm luôn có $\text{RSS} = 0$, nhưng nó có chắc tổng quát cao nhất trong mọi đường thẳng không?"),
            ("Kiểm tra định nghĩa underfitting", r"Lỗi trên tập huấn luyện đã bằng $0$ (tối ưu tuyệt đối!) thì có gọi là *xấp xỉ kém trên tập huấn luyện* được không?"),
        ),
        "ADVANCED", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 12, "Câu 38"),
            sr_exam("it3190-mat-019", 1, "Q1 (#bd7229)"),
            sr_slide("it3190-mat-008", 10, "Empirical loss vs generalization error"),
            sr_slide("it3190-mat-008", 23, "OLS vs Ridge test RSS"),
        ],
        ["linear-regression", "empirical-loss", "generalization", "student-key-trap", "multi-exam"],
        pitfalls=["Đánh nhầm câu *'có thể có khả năng tổng quát hóa cao'* là sai — quên mất trường hợp dữ liệu thật tuyến tính sạch (không nhiễu)!"],
        takeaway=r"$\text{RSS}(f^*) = 0 \implies$ **không** underfitting, **chưa chắc** tổng quát tốt nhất (có thể tốt hoặc overfitting tùy nhiễu và $M/n$).",
    ),

    make_q(
        "it3190-q-ck212-039", "it3190-tp-validation-methods", "single_choice",
        r"Phát biểu nào sau đây là **SAI** về đánh giá mô hình và lựa chọn mô hình?",
        [
            (r"Đánh giá mô hình và lựa chọn mô hình trong Học máy là hai thứ độc lập với nhau", r"SAI (chọn): Chúng **gắn bó chặt chẽ** (lồng nhau): để đánh giá công bằng một phương pháp học $A$ có siêu tham số $\lambda$, ta phải thực hiện bước lựa chọn mô hình ($\lambda^*$) trên tập train/validation bên trong trước khi đo trên $D_{\text{test}}$ (`L6` tr. 19)!"),
            (r"Lựa chọn mô hình là một bước bắt buộc khi muốn so sánh nhiều mô hình (hoặc phương pháp) học máy khác nhau", r"ĐÚNG (không chọn): Muốn so sánh công bằng SVM vs Random Forest (`L6` tr. 28), phải tối ưu siêu tham số cho từng phương pháp trước."),
            (r"Đánh giá mô hình thường yêu cầu thực hiện bước lựa chọn mô hình", r"ĐÚNG (không chọn): Khớp nguyên văn quy trình kết hợp `L6` tr. 19 (*Đánh giá và lựa chọn mô hình*)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 17–19, 28: model assessment thường lồng model selection (chọn $\lambda$) làm một bước bên trong, không độc lập với nhau. Lặp lại ở IT3191E CK 20222 Q11 (`#e6aa98`), CK 20242 Q8 (`#b5cd72`), GK 20261 Q15.",
        r"Phát biểu **SAI** là: *'Đánh giá mô hình và lựa chọn mô hình là hai thứ độc lập với nhau'*.",
        r"Trong thực tế (`L6` tr. 19), chia $D$ thành `train` / `validation` / `test` (hoặc nested CV): bước *lựa chọn mô hình* tìm $\lambda^*$ trên `train+validation`, rồi bước *đánh giá mô hình* huấn luyện lại với $\lambda^*$ và đánh giá khách quan trên `test`.",
        (
            ("Tìm mâu thuẫn giữa 3 phát biểu", r"Nếu phát biểu 3 nói *'đánh giá thường yêu cầu lựa chọn'*, nó mâu thuẫn với phát biểu nào?"),
            ("Ví dụ so sánh SVM vs RF", r"So sánh SVM với $C$ mặc định tệ và RF đã tune kỹ có công bằng không?"),
            ("Nhớ slide L6 tr. 19", r"Mục 4 của `L6` tên là *'Đánh giá và lựa chọn mô hình'* — chúng lồng vào nhau chứ không độc lập."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 12, "Câu 39"),
            sr_exam("it3190-mat-018", 4, "Q11 (#e6aa98)"),
            sr_exam("it3190-mat-019", 3, "Q8 (#b5cd72)"),
            sr_exam("it3190-mat-020", 6, "Câu 15"),
            sr_slide("it3190-mat-010", 19, "Joint assessment & selection"),
        ],
        ["model-assessment", "model-selection", "multi-exam"],
        takeaway="Model assessment và model selection phụ thuộc chặt chẽ (selection thường là bước con bên trong assessment).",
    ),

    make_q(
        "it3190-q-ck212-040", "it3190-tp-knn-algorithm", "single_choice",
        r"Trong $2$ giai đoạn huấn luyện và dự đoán, giải thuật học láng giềng gần nhất (k-NN) tốn chi phí tính toán nhiều hơn cho giai đoạn nào?",
        [
            (r"Cho giai đoạn dự đoán", r"Đúng: Khi dự đoán cho một mẫu mới $\mathbf{z}$, k-NN phải tính khoảng cách $d(\mathbf{z}, \mathbf{x}_i)$ tới **toàn bộ** $M$ ví dụ trong tập học và chọn $k$ điểm nhỏ nhất ($O(Md)$ mỗi truy vấn, `L7` tr. 8, 21)."),
            (r"Cho giai đoạn huấn luyện", r"Sai: Giai đoạn huấn luyện của k-NN hầu như không tính toán gì (chỉ lưu tập dữ liệu học vào bộ nhớ — lazy learning)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 8, 21: chi phí huấn luyện thấp (chỉ lưu dữ liệu), chi phí tính toán cao ở giai đoạn phân lớp/dự đoán.",
        r"k-NN tốn chi phí tính toán nhiều hơn ở **giai đoạn dự đoán** (do là thuật toán học lười — lazy learning).",
        r"Trong khi các mô hình tham số (OLS, SVM, MLP) dồn chi phí vào lúc huấn luyện để tìm $\mathbf{w}^*$, k-NN trì hoãn mọi phép tính tới thời điểm cần dự đoán cho từng mẫu mới.",
        (
            ("Nhớ biệt danh của k-NN", r"k-NN gọi là *lazy learner* (học lười) — nó 'lười' ở giai đoạn nào?"),
            ("Tính khoảng cách xảy ra khi nào?", r"Khi có mẫu kiểm thử $\mathbf{z}$ mới, k-NN phải làm gì với $M$ mẫu huấn luyện?"),
            ("Chọn đúng pha nặng hơn", r"Huấn luyện chỉ lưu dữ liệu; dự đoán tính $M$ khoảng cách."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-016", 13, "Câu 40"),
            sr_slide("it3190-mat-011", 21, "k-NN prediction cost"),
        ],
        ["knn", "lazy-learning", "complexity"],
        takeaway="k-NN: huấn luyện gần như $0$ phép tính, dự đoán tốn $O(Md)$ cho mỗi mẫu kiểm thử.",
    ),
])

# ===========================================================================
# BATCH 4A: CK 20221 (it3190-mat-017) — 12 unique NEW canonical Qs
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck221-001", "it3190-tp-validation-methods", "single_choice",
        r"Hold-out có phải là một phương pháp để tiền xử lý và hiểu dữ liệu không?",
        [
            (r"Không, nó là một phương pháp để huấn luyện một mô hình từ một tập dữ liệu cho trước", r"Sai: Hold-out chỉ chia tập dữ liệu thành train và test để đánh giá, không phải thuật toán huấn luyện mô hình."),
            (r"Đúng, tất nhiên rồi", r"Sai: Hold-out không thuộc bước tiền xử lý hay khám phá dữ liệu (`L2`)."),
            (r"Không, nó là một chiến lược để đánh giá (và lựa chọn) một mô hình", r"Đúng: Slide `L6` tr. 9–10 xếp Hold-out (splitting $D = D_{\text{train}} \cup D_{\text{test}}$) là chiến lược đánh giá hiệu năng mô hình cơ bản nhất."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 9–10 (Các phương pháp đánh giá: Hold-out). Lặp lại ở IT3191E CK 20222 Q13 (`#89a2ec`) và GK 20261 Q8.",
        r"Không — Hold-out là một **chiến lược đánh giá mô hình** (chia $D$ thành tập train và test không giao nhau).",
        r"Hold-out tách tập quan sát $D$ thành hai tập rời nhau $D_{\text{train}}$ (để huấn luyện) và $D_{\text{test}}$ (để đánh giá độc lập), cùng nhóm với Repeated hold-out, k-fold CV, LOOCV và Bootstrap (`L6` tr. 9–15).",
        (
            ("Nhớ slide L6", r"Hold-out được dạy ở chương Tiền xử lý (`L2`) hay chương Đánh giá mô hình (`L6`)?"),
            ("Hold-out làm gì?", r"Nó chia $D$ thành $D_{\text{train}}$ và $D_{\text{test}}$ nhằm mục đích gì?"),
            ("Loại 'huấn luyện mô hình'", r"Hold-out *dùng để đo* mô hình đã học, không tự tối ưu trọng số $\mathbf{w}$."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 1, "Câu 27"),
            sr_exam("it3190-mat-018", 4, "Q13 (#89a2ec)"),
            sr_exam("it3190-mat-020", 3, "Câu 8"),
            sr_slide("it3190-mat-010", 10, "Hold-out splitting"),
        ],
        ["hold-out", "model-assessment", "multi-exam"],
        takeaway="Hold-out = chiến lược đánh giá/lựa chọn mô hình bằng cách chia $D$ thành các tập con không giao nhau.",
    ),

    make_q(
        "it3190-q-ck221-003", "it3190-tp-apriori-cars", "single_choice",
        r"Một nút thắt cổ chai (bottleneck) nghiêm trọng của thuật toán Apriori là gì?",
        [
            (r"Sinh ứng viên (candidate generation)", r"Một trong hai đáp án tranh luận (chuẩn giáo trình Han–Kamber–Pei Ch. 6): Apriori có 2 nút thắt cổ chai kinh điển là (1) sinh quá nhiều tập ứng viên $C_k$ (vd: $10^4$ mục phổ biến sinh $\approx 5\times 10^7$ cặp $C_2$) và (2) quét CSDL nhiều lần."),
            (r"Tìm các tập mục thường xuyên (frequent itemset mining)", r"Một trong hai đáp án tranh luận (dấu chọn SV CK 20221 tr. 3): Trong 2 bước của Apriori (`L12` tr. 13), Bước 1 (tìm tập thường xuyên — bao trùm cả sinh ứng viên & đếm support) nặng hơn hẳn Bước 2 (sinh luật)."),
            (r"Số vòng lặp", r"Sai: Số vòng lặp chỉ bằng $k_{\max} + 1$ (kích thước tập phổ biến lớn nhất, thường nhỏ), vấn đề chính là chi phí bùng nổ tổ hợp ứng viên và quét đĩa."),
            (r"Cắt tỉa (pruning)", r"Sai: Cắt tỉa là kỹ thuật **tăng tốc** giúp giảm số ứng viên trong $C_k$, không phải nguyên nhân nút thắt cổ chai."),
        ],
        [], "CONFLICTING", "CONFLICTING_SOURCES",
        r"Đánh dấu CONFLICTING (không auto-grade): Han–Kamber–Pei (tài liệu tham khảo ở `L0` tr. 10) gọi đích danh 'candidate generation' (sinh ứng viên) là nút thắt cổ chai nghiêm trọng nhất của Apriori; trong khi bài làm sinh viên CK 20221 p.3 (Q34, chưa chấm) tick 'tìm các tập mục thường xuyên' (Bước 1 bao hàm cả sinh ứng viên + đếm support). Slide `L12` không viết nguyên văn cụm 'nút thắt cổ chai'.",
        r"Cả *'sinh ứng viên'* (cụ thể theo Han–Kamber–Pei Ch. 6) và *'tìm các tập mục thường xuyên'* (tổng quát theo dấu chọn SV CK 20221) đều có cơ sở hợp lý; không chấm tự động.",
        r"Giáo trình Han–Kamber–Pei (Ch. 6) phân tích lý do đề xuất FP-Growth (nhắc ở `L12` tr. 27) là để tránh hai bottleneck của Apriori: (1) **sinh ứng viên** khổng lồ $C_k$ (`candidate generation`) và (2) quét CSDL lặp lại để đếm. Do cả hai nằm trong Bước 1 (*tìm các tập mục thường xuyên*), câu hỏi không đủ sắc nét để bác bỏ tuyệt đối một trong hai khi thiếu đáp án chính thức.",
        (
            ("Nhớ 2 bước của Apriori", r"Bước 1: tìm tập thường xuyên (gồm nối sinh ứng viên $C_k$, cắt tỉa, quét CSDL đếm). Bước 2: sinh luật."),
            ("Tại sao FP-Growth ra đời?", r"Thuật toán FP-tree/FP-Growth (slide `L12` tr. 27) khắc phục bước tốn kém nào của Apriori?"),
            ("Phân biệt mức độ cụ thể", r"Sinh ứng viên ($C_k$) là thao tác con cụ thể bên trong bước tìm tập mục thường xuyên."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 3, "Câu 34"),
            sr_slide("it3190-mat-006", 19, "Apriori frequent-itemsets"),
            sr_slide("it3190-mat-006", 27, "FP-tree alternative"),
        ],
        ["apriori", "bottleneck", "candidate-generation", "conflicting"],
        competing=[
            {
                "optionIds": ["opt-a"],
                "sourceLabel": "Giáo trình Han–Kamber–Pei (Data Mining, Ch. 6 — TL tham khảo L0 tr. 10)",
                "materialId": "it3190-mat-001",
                "pdfPage": 10,
                "rationale": "Han–Kamber–Pei nêu đích danh 'candidate generation' (bùng nổ số lượng tập ứng viên C_k) là nút thắt cổ chai cốt lõi của Apriori — lý do FP-Growth loại bỏ bước sinh ứng viên.",
            },
            {
                "optionIds": ["opt-b"],
                "sourceLabel": "Dấu chọn sinh viên CK 20221 (tr. 3, Q34, chưa chấm)",
                "materialId": "it3190-mat-017",
                "pdfPage": 3,
                "rationale": "So với Bước 2 (sinh luật kết hợp), toàn bộ Bước 1 (tìm tập mục thường xuyên) chiếm chi phí tính toán và I/O chủ yếu của Apriori.",
            },
        ],
        takeaway="FP-Growth (dùng FP-tree) thay thế Apriori chủ yếu để tránh sinh lượng khổng lồ tập ứng viên $C_k$ và quét CSDL nhiều lần.",
    ),

    make_q(
        "it3190-q-ck221-006", "it3190-tp-kmeans", "true_false",
        r"Thuật toán K-means (với khoảng cách Euclid bình phương) cho bài toán phân cụm đảm bảo hội tụ tới một điểm cực trị địa phương hoặc điểm dừng?",
        [
            (r"Đúng (True)", r"Đúng: Sau mỗi bước gán cụm và cập nhật tâm cụm (trung bình cộng), hàm mục tiêu SSE **không bao giờ tăng** ($\text{SSE}^{(t+1)} \le \text{SSE}^{(t)}$). Vì số phân hoạch hữu hạn $M$ điểm vào $k$ cụm là hữu hạn ($\le k^M$), K-means chắc chắn dừng sau hữu hạn bước tại một cực tiểu địa phương/điểm dừng!"),
            (r"Sai (False)", r"Sai: K-means **không** đảm bảo hội tụ tới cực tiểu *toàn cục*, nhưng **có** đảm bảo hội tụ tới cực tiểu *địa phương* (hoặc điểm dừng) sau hữu hạn bước."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 14 và chứng minh toán học chuẩn: hàm lỗi SSE giảm đơn điệu (hoặc không tăng) và bị chặn dưới bởi $0$ trên tập hữu hạn các phân hoạch $\implies$ luôn hội tụ tới điểm dừng / cực tiểu địa phương. Xuất hiện 2 lần trong `ck-20221`: p.6 (Q24) và p.35 (Q18).",
        r"**Đúng** — K-means luôn hội tụ sau hữu hạn bước tới cực tiểu địa phương/điểm dừng (nhưng không chắc là cực tiểu toàn cục).",
        r"Gán mỗi điểm vào tâm gần nhất làm SSE giảm/không đổi; thay mỗi tâm bằng trung bình cộng $m_j = \frac{1}{|C_j|}\sum_{x\in C_j} x$ tối ưu chính xác hàm bậc hai $\sum_{x\in C_j}\|x - m\|^2$ nên SSE tiếp tục giảm/không đổi. Do tập phân hoạch hữu hạn, thuật toán chắc chắn hội tụ.",
        (
            ("Chú ý từ 'địa phương' vs 'toàn cục'", r"Đề nói *cực trị địa phương (local optimum)* hay *cực trị toàn cục (global optimum)*?"),
            ("Tính đơn điệu của SSE", r"Sau mỗi bước Assignment và Update của K-means, hàm SSE có bao giờ tăng lên không?"),
            ("Số lượng phân hoạch", r"Có hữu hạn hay vô hạn cách chia $M$ điểm thành $k$ cụm?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 6, "Câu 24"),
            sr_exam("it3190-mat-017", 35, "Câu 18 (repeat)"),
            sr_slide("it3190-mat-009", 14, "K-means convergence"),
        ],
        ["k-means", "convergence", "local-optimum", "true-false"],
        takeaway="K-means: **có** đảm bảo hội tụ tới cực tiểu *địa phương*/điểm dừng; **không** đảm bảo cực tiểu *toàn cục*.",
    ),

    make_q(
        "it3190-q-ck221-007", "it3190-tp-apriori-cars", "single_choice",
        r"Số vòng lặp (số lần quét cơ sở dữ liệu) của thuật toán Apriori trong giai đoạn tìm tập mục thường xuyên ...",
        [
            (r"giảm khi kích thước tập mục thường xuyên lớn nhất tăng", r"Sai: Ngược chiều — tập phổ biến lớn nhất càng dài thì càng cần nhiều vòng lặp $k = 1, 2, \dots, k_{\max}$."),
            (r"tăng theo kích thước của dữ liệu (số giao dịch)", r"Sai: Số giao dịch $|\mathcal{T}|$ làm tăng thời gian của *mỗi* vòng quét, không quyết định *số vòng lặp* `for (k = 2; F_{k-1} != ∅; k++)`."),
            (r"tăng theo kích thước của tập mục thường xuyên lớn nhất", r"Đúng: Slide `L12` tr. 19 cho thấy vòng lặp `k = 1, 2, ...` chỉ dừng khi $F_{k-1} = \emptyset$ (hoặc $C_k = \emptyset$), tức thực hiện tối đa $k_{\max} + 1$ vòng lặp theo kích thước $k_{\max}$ của tập mục thường xuyên lớn nhất!"),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 19 (`Function frequent-itemsets(T)`): vòng lặp `for (k <- 2; F_{k-1} != empty; k++)` dừng ngay sau khi đạt kích thước tập thường xuyên lớn nhất $k_{\max}$.",
        r"Số vòng lặp của Apriori tăng tuyến tính theo **kích thước $k_{\max}$ của tập mục thường xuyên lớn nhất**.",
        r"Mỗi vòng lặp thứ $k$ của Apriori tìm tập phổ biến kích thước $k$ ($F_k$). Nếu tập thường xuyên lớn nhất có $k_{\max} = 5$ món hàng, Apriori cần lặp $5$ hoặc $6$ lần (vòng 6 cho $F_6 = \emptyset$ hoặc $C_6 = \emptyset$ rồi dừng).",
        (
            ("Đọc mã giả slide L12 tr. 19", r"`for (k <- 2; F_{k-1} != ∅; k++)` — biến $k$ đại diện cho cái gì?"),
            ("Khi nào vòng lặp dừng?", r"Nếu tập mục thường xuyên dài nhất có $k_{\max} = 4$ phần tử thì $F_4 \ne \emptyset$ và $F_5 = \emptyset$."),
            ("Phân biệt số vòng lặp vs thời gian 1 vòng", r"Tăng gấp đôi số giao dịch $|\mathcal{T}|$ làm mỗi lần quét lâu hơn, nhưng có tăng $k_{\max}$ không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 7, "Câu 22"),
            sr_slide("it3190-mat-006", 19, "Apriori loop termination"),
        ],
        ["apriori", "iterations", "complexity"],
        takeaway=r"Số lượt quét CSDL của Apriori $= k_{\max}$ (hoặc $k_{\max}+1$), tỷ lệ với độ dài tập thường xuyên lớn nhất.",
    ),

    make_q(
        "it3190-q-ck221-009", "it3190-tp-kdd-data-mining", "single_choice",
        r"Lựa chọn nào sau đây **KHÔNG** phải là một bài toán cốt lõi của Khai phá dữ liệu (Data Mining)?",
        [
            (r"Khám phá dữ liệu (Data exploration)", r"Sai (là tác vụ DM): Khám phá dữ liệu tìm mẫu/xu hướng ẩn là một nhánh chính của khai phá dữ liệu (`L1.2` tr. 6, 14)."),
            (r"Phân cụm (Cluster analysis)", r"Sai (là tác vụ DM): Slide `L1.2` tr. 17 liệt kê trực tiếp phân cụm là tác vụ chính của KDD/DM."),
            (r"Biến đổi dữ liệu (Data Transformation)", r"Đúng (KHÔNG phải bài toán DM): Biến đổi/chuyển đổi dữ liệu (chuẩn hóa, tập hợp, rời rạc hóa) thuộc giai đoạn **Tiền xử lý dữ liệu (Data Preprocessing)** (`L2` tr. 7, 15), thực hiện *trước* bước khai phá dữ liệu."),
            (r"Trích rút tri thức (Knowledge extraction)", r"Sai (là mục tiêu DM): Slide `L1.2` tr. 8 định nghĩa DM là *'tự động trích rút tri thức ẩn, không hiển nhiên từ lượng lớn dữ liệu'*."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1.2-data-mining.pdf` (`it3190-mat-003`) tr. 8, 14–18 (DM: trích rút tri thức, khám phá, phân lớp, phân cụm, ngoại lai) và `L2-preprocess.pdf` (`it3190-mat-007`) tr. 7, 15 (Chuyển đổi/Biến đổi dữ liệu thuộc Tiền xử lý). Lặp lại ở GK 20261 Q38.",
        r"**Biến đổi dữ liệu (Data Transformation)** thuộc giai đoạn **tiền xử lý**, không phải bài toán khai phá dữ liệu.",
        r"Trong quy trình KDD, tiền xử lý (làm sạch, tích hợp, **biến đổi/chuyển đổi**, giảm chiều) chuẩn bị dữ liệu sạch; sau đó mới tới bước Khai phá dữ liệu (phân lớp, phân cụm, luật kết hợp, phát hiện ngoại lai, khám phá & trích rút tri thức).",
        (
            ("Phân biệt bước chuẩn bị vs bước khai phá", r"Một lựa chọn trong 4 phương án nằm ở bài giảng `L2` (Tiền xử lý)."),
            ("Nhớ 4 bước tiền xử lý L2 tr. 7", r"Làm sạch $\to$ Tích hợp $\to$ **Chuyển đổi (Transformation)** $\to$ Giảm chiều."),
            ("Kiểm tra 3 phương án còn lại", r"Khám phá, phân cụm và trích rút tri thức đều trực tiếp thuộc Data Mining."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 9, "Câu 30"),
            sr_exam("it3190-mat-020", 14, "Câu 38"),
            sr_slide("it3190-mat-003", 14, "Main KDD/DM tasks"),
            sr_slide("it3190-mat-007", 7, "Transformation in preprocessing"),
        ],
        ["data-mining", "kdd", "preprocessing", "multi-exam"],
        takeaway="Data Transformation thuộc Tiền xử lý (`L2`), không phải bài toán đích của Data Mining.",
    ),

    make_q(
        "it3190-q-ck221-014", "it3190-tp-hard-soft-svm", "single_choice",
        r"Trong **hard-margin SVM** cho dữ liệu phân tách tuyến tính, các vector hỗ trợ (support vectors) nằm ở đâu?",
        [
            (r"Nằm ở vùng giữa đường phân tách âm và đường phân tách dương", r"Sai: Trong *hard-margin* SVM, vùng giữa $H^-$ và $H^+$ hoàn toàn **trống** (không có mẫu nào vi phạm lề $y_i(\mathbf{w}\cdot\mathbf{x}_i+b) \ge 1$)."),
            (r"Chỉ trên đường phân tách âm ($H^-$)", r"Sai: Cần có vector hỗ trợ ở **cả hai** phía (vì $\sum_i \alpha_i y_i = 0$ và $\mathbf{w}^* \ne \mathbf{0}$)."),
            (r"Chỉ trên đường phân tách dương ($H^+$)", r"Sai: Thiếu các vector hỗ trợ thuộc lớp âm trên $H^-$."),
            (r"Trên đường phân tách âm ($H^-$) hoặc đường phân tách dương ($H^+$)", r"Đúng: Theo điều kiện KKT bù ($\alpha_i[y_i(\mathbf{w}\cdot\mathbf{x}_i + b) - 1] = 0$, `L11` tr. 10, 13, 17), mọi mẫu có $\alpha_i > 0$ (vector hỗ trợ) đều thỏa $\mathbf{w}\cdot\mathbf{x}_i + b = +1$ (trên $H^+$) hoặc $= -1$ (trên $H^-$)."),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 10, 12–13, 17–21 (hard-margin SVM: support vectors nằm đúng trên hai siêu phẳng lề $H^+$ và $H^-$). Ảnh CK 20221 p.14/15 hơi mờ, đối chiếu nguyên văn rõ nét từ CK 20242 Q6 (`#9b63db`).",
        r"Trong hard-margin SVM, mọi vector hỗ trợ nằm đúng trên siêu phẳng lề dương ($H^+$) **hoặc** siêu phẳng lề âm ($H^-$).",
        r"Ràng buộc của hard-margin SVM cấm mọi điểm nằm trong khoảng lề ($-1 < \mathbf{w}\cdot\mathbf{x}+b < 1$). Các điểm nằm hẳn ngoài lề ($|\mathbf{w}\cdot\mathbf{x}+b| > 1$) có $\alpha_i = 0$ (không phải SV); chỉ các điểm nằm đúng trên $H^+$ ($+1$) hoặc $H^-$ ($-1$) mới có thể có $\alpha_i > 0$ (là support vectors).",
        (
            ("Nhớ 3 siêu phẳng của SVM", r"$H_0$: $\mathbf{w}\cdot\mathbf{x}+b = 0$; $H^+$: $= +1$; $H^-$: $= -1$."),
            ("Đặc trưng của hard-margin", r"Trong *hard-margin*, có được phép có mẫu nào nằm lọt vào *giữa* $H^-$ và $H^+$ không?"),
            ("Dùng điều kiện KKT", r"$\alpha_i > 0 \implies y_i(\mathbf{w}\cdot\mathbf{x}_i + b) = 1$, tức $\mathbf{x}_i$ nằm trên đường nào?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 14, "p.14 (dup p.15)"),
            sr_exam("it3190-mat-019", 3, "Q6 (#9b63db)"),
            sr_slide("it3190-mat-005", 10, "Margin hyperplanes H+ and H-"),
            sr_slide("it3190-mat-005", 17, "KKT conditions"),
        ],
        ["svm", "hard-margin", "support-vectors", "multi-exam"],
        takeaway="Hard-margin SV: chỉ trên $H^+$ hoặc $H^-$. Soft-margin SV: trên $H^+/H^-$, trong lề, hoặc bị sai lớp.",
    ),

    make_q(
        "it3190-q-ck242-028", "it3190-tp-decision-tree-id3", "single_choice",
        r"Xét tập huấn luyện $10$ mẫu sau ghi lại các trường hợp khách hàng có hay không mua máy tính (`Age`, `Income` $\to$ `Buy a computer`). Áp dụng giải thuật học cây quyết định **ID3**, thuộc tính kiểm tra được chọn cho **nút gốc** của cây quyết định là gì?",
        [
            (r"`Income`", r"Đúng: $\text{Gain}(S, \text{Income}) \approx 0.6100$ lớn hơn rất nhiều so với $\text{Gain}(S, \text{Age}) \approx 0.1710$ (nhánh `Income=High` thuần nhất 100%: $5/5$ `Yes`!)."),
            (r"`Age`", r"Sai: $\text{Gain}(S, \text{Age}) \approx 0.1710 < 0.6100$ (hai nhánh `Young` và `Old` đều chia $2$ `Yes` / $2$ `No`, Entropy cực đại $= 1$!). *(Lưu ý: dấu chọn sinh viên trong CK 20221 p.16 chọn nhầm `Age`!)*"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng từng dòng ảnh gốc sắc nét `it3190-fig-ck242-p10-01.png` và tính chính xác bằng Python (`math-verification.py: id3-buy-computer-10rows`, `scriptVerified=true`): $H(S)=0.970951$, $IG(\text{Income})=0.609987$, $IG(\text{Age})=0.170951$ (thậm chí Gain Ratio cũng cho `Income` $0.6100 > 0.1123$). Chú ý: bài làm SV CK 20221 p.16 (Q2, chưa chấm) tick nhầm `Age`!",
        r"ID3 chọn **`Income`** làm nút gốc vì $\text{Gain}(S, \text{Income}) \approx 0.6100 > \text{Gain}(S, \text{Age}) \approx 0.1710$.",
        r"Tổng $10$ mẫu gồm $6$ `Yes` và $4$ `No` ($H(S) \approx 0.971$). Chia theo **`Income`**: `High` có $5$ `Yes`/ $0$ `No` ($H=0$, thuần nhất!), `Low` có $1$ `Yes`/ $4$ `No` ($H \approx 0.722$) $\Rightarrow H(S|\text{Income}) \approx 0.361$. Chia theo **`Age`**: `Young` ($2$Y/$2$N, $H=1$), `Old` ($2$Y/$2$N, $H=1$), `Medium` ($2$Y/$0$N, $H=0$) $\Rightarrow H(S|\text{Age}) = 0.800$. Vì $0.361 < 0.800$, `Income` thắng áp đảo!",
        (
            ("Mẹo tránh tính H(S) trước", r"Để so sánh $\text{Gain}(S, A) = H(S) - H(S|A)$, chỉ cần tìm thuộc tính có **Entropy sau chia $H(S|A)$ nhỏ hơn**!"),
            ("Đếm nhanh theo Income", r"Trong $5$ dòng `Income = High`, có mấy `Yes`, mấy `No`? Trong $5$ dòng `Income = Low`, có mấy `Yes`, mấy `No`?"),
            ("Đếm nhanh theo Age", r"`Young` có $2$ `Yes` / $2$ `No` ($H=1$), `Old` có $2$ `Yes` / $2$ `No` ($H=1$), `Medium` có $2$ `Yes` ($H=0$) $\Rightarrow H(S|\text{Age}) = 0.8$."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 16, "Câu 2"),
            sr_exam("it3190-mat-019", 10, "Q28 (#5a8cf7)"),
            sr_slide("it3190-mat-012", 17, "Information Gain formula"),
        ],
        ["decision-tree", "id3", "entropy", "information-gain", "hand-calculation", "student-key-trap", "multi-exam"],
        calc_steps=[
            r"Tập $S$ ($N=10$): $6$ `Yes`, $4$ `No` $\Rightarrow H(S) = -\frac{6}{10}\log_2\frac{6}{10} - \frac{4}{10}\log_2\frac{4}{10} \approx 0.9710$.",
            r"Theo `Age`: `Young` ($4$: $2$Y/$2$N, $H=1$), `Medium` ($2$: $2$Y/$0$N, $H=0$), `Old` ($4$: $2$Y/$2$N, $H=1$).",
            r"$H(S|\text{Age}) = \frac{4}{10}(1) + \frac{2}{10}(0) + \frac{4}{10}(1) = 0.8000 \Rightarrow \text{Gain}(S, \text{Age}) = 0.9710 - 0.8000 = 0.1710$.",
            r"Theo `Income`: `High` ($5$: $5$Y/$0$N, $H=0$), `Low` ($5$: $1$Y/$4$N, $H = -\frac{1}{5}\log_2\frac{1}{5} - \frac{4}{5}\log_2\frac{4}{5} \approx 0.7219$).",
            r"$H(S|\text{Income}) = \frac{5}{10}(0) + \frac{5}{10}(0.7219) = 0.3610 \Rightarrow \text{Gain}(S, \text{Income}) = 0.9710 - 0.3610 = 0.6100$.",
            r"Vì $0.6100 > 0.1710 \Rightarrow$ chọn **`Income`** cho nút gốc (dùng Gain Ratio cũng ra `Income`: $0.6100 > 0.1123$).",
        ],
        pitfalls=["Chọn thuộc tính có $H(S|A)$ lớn hơn ($0.8 > 0.361$) — ngược dấu! Phải chọn $\\min H(S|A) \\equiv \\max \\text{Gain}(S, A)$."],
        takeaway="Mẹo thi nhanh ID3: $\\arg\\max_A \\text{Gain}(S, A) = \\arg\\min_A \\sum_v \\frac{|S_v|}{|S|} H(S_v)$ — không nhất thiết phải bấm $H(S)$!",
        script_verified=True,
        figures=[FIG_ID3_BUY],
        table_data={
            "title": "Tập huấn luyện Buy a computer (10 mẫu — CK 20221 Q2 & CK 20242 Q28)",
            "headers": ["Age", "Income", "Buy a computer"],
            "rows": [
                ["Young", "Low", "No"],
                ["Young", "High", "Yes"],
                ["Medium", "Low", "Yes"],
                ["Old", "Low", "No"],
                ["Old", "High", "Yes"],
                ["Old", "High", "Yes"],
                ["Medium", "High", "Yes"],
                ["Young", "Low", "No"],
                ["Young", "High", "Yes"],
                ["Old", "Low", "No"],
            ],
        },
    ),

    make_q(
        "it3190-q-ck221-038", "it3190-tp-decision-tree-id3", "single_choice",
        r"Giải thuật học cây quyết định **ID3** nguyên bản ...",
        [
            (r"có thể dùng cho bài toán hồi quy", r"Sai: ID3 dùng Entropy & Information Gain định nghĩa trên phân phối nhãn lớp rời rạc, không áp dụng trực tiếp cho biến mục tiêu số thực."),
            (r"có thể dùng cho bài toán phân loại", r"Đúng: Slide `L8` tr. 12–13, 36 khẳng định ID3 dành cho bài toán phân loại (muốn làm cây hồi quy phải *thay đổi từ ID3*, bỏ Information Gain và thay bằng độ đo sai số hồi quy)."),
            (r"có thể dùng cho cả bài toán phân loại và bài toán hồi quy", r"Sai: *Cây quyết định* nói chung (hoặc CART/Random Forest) làm được cả hai, nhưng riêng **ID3** chỉ dùng cho **phân loại**!"),
            (r"không thể dùng cho bài toán phân loại cũng như bài toán hồi quy", r"Sai: ID3 là thuật toán kinh điển cho phân loại."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 13 (`ID3_alg(Training_Set, Class_Labels, Attributes)`) và tr. 36 ('Cây quyết định cho hồi quy — Thay đổi từ ID3: thay thế độ đo Information gain...'). Lặp lại ở IT3191E CK 20222 Q28 (`#04be97`), CK 20242 Q33 (`#0e`), GK 20261 Q36.",
        r"Thuật toán **ID3** dùng cho **bài toán phân loại** (vì dựa trên Entropy / Information Gain của nhãn lớp rời rạc).",
        r"Phân biệt câu hỏi: *'Cây quyết định / Random Forest'* dùng được cho **cả phân loại và hồi quy** (GK 20261 Q12), còn riêng thuật toán **ID3** (dùng Entropy/IG) chỉ dùng cho **phân loại**.",
        (
            ("Kiểm tra tiêu chí chia nút của ID3", r"ID3 dùng Entropy $H(S) = -\sum_{c} p_c \log_2 p_c$ — $p_c$ tính trên nhãn rời rạc hay số thực liên tục?"),
            ("Phân biệt Decision Tree nói chung vs ID3", r"Đề hỏi mô hình cây quyết định nói chung hay hỏi đích danh thuật toán **ID3**?"),
            ("Nhớ slide L8 tr. 36", r"Để giải hồi quy, slide nói phải *thay đổi từ ID3*, thay thế Information Gain."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 22, "Câu 38"),
            sr_exam("it3190-mat-018", 9, "Q28 (#04be97)"),
            sr_exam("it3190-mat-019", 11, "Q33 (#0e)"),
            sr_exam("it3190-mat-020", 14, "Câu 36"),
            sr_slide("it3190-mat-012", 13, "ID3 classification algorithm"),
            sr_slide("it3190-mat-012", 36, "Adapting away from ID3 for regression"),
        ],
        ["decision-tree", "id3", "classification", "multi-exam"],
        pitfalls=["Nhầm ID3 (chỉ phân loại) với Cây quyết định / Random Forest nói chung (cả phân loại và hồi quy)."],
        takeaway="ID3 $\\to$ **chỉ phân loại**; Decision Tree / Random Forest / k-NN $\\to$ **cả phân loại và hồi quy**.",
    ),

    make_q(
        "it3190-q-ck221-025", "it3190-tp-distance-scaling", "single_choice",
        r"Những hàm khoảng cách nào sau đây có thể được dùng trong giải thuật học láng giềng gần nhất (k-NN) đối với các biến (thuộc tính) **kiểu định danh** (nominal)?\n1. Hàm khoảng cách Hamming\n2. Hàm khoảng cách Manhattan\n3. Hàm khoảng cách Euclidean",
        [
            (r"1, 2 và 3", r"Sai: Manhattan (2) và Euclidean (3) yêu cầu phép trừ đại số trên biến số/liên tục."),
            (r"Chỉ 1", r"Đúng: Khoảng cách Hamming $d(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^n \mathbb{I}(x_i \ne z_i)$ chỉ cần phép so sánh bằng/khác (`a == b ? 0 : 1`, `L7` tr. 16), nên áp dụng trực tiếp cho thuộc tính định danh và nhị phân!"),
            (r"Chỉ 3", r"Sai: Euclidean dùng cho biến số/liên tục (`L7` tr. 15)."),
            (r"Chỉ 2", r"Sai: Manhattan dùng cho biến số/liên tục (`L7` tr. 15)."),
            (r"1 và 2", r"Sai: Manhattan không dùng trực tiếp cho biến định danh."),
            (r"2 và 3", r"Sai: Cả Manhattan và Euclidean đều dành cho biến liên tục, không phải định danh."),
            (r"1 và 3", r"Sai: Euclidean không dùng trực tiếp cho biến định danh."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 15 (Manhattan, Euclidean cho biến số liên tục) và tr. 16 (Hamming `Difference(a,b)=0 if a=b else 1` cho biến nhị phân/định danh). Lặp lại ở CK 20242 Q19 (`#de2dc4`).",
        r"Chỉ có **Hamming (1)** dùng được trực tiếp cho thuộc tính kiểu định danh.",
        r"Thuộc tính định danh (như `Màu = {Đỏ, Xanh, Vàng}`) không có thứ tự và không có phép trừ $x_i - z_i$. Chỉ phép kiểm tra giống/khác (`Difference = 0` nếu $x_i = z_i$, `1` nếu $x_i \ne z_i$) của khoảng cách Hamming là hợp lệ.",
        (
            ("Đọc kỹ kiểu dữ liệu", r"Biến **định danh** (nominal, ví dụ quê quán, màu sắc) hỗ trợ phép toán nào: trừ số học hay so sánh `=` / `≠`?"),
            ("Kiểm tra Euclid & Manhattan", r"Cả $\sqrt{\sum (x_i - z_i)^2}$ và $\sum |x_i - z_i|$ đều cần phép toán gì?"),
            ("Nhớ slide L7 tr. 16", r"Hàm khoảng cách đếm số vị trí khác nhau gọi là gì?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 25, "p.25"),
            sr_exam("it3190-mat-019", 7, "Q19 (#de2dc4)"),
            sr_slide("it3190-mat-011", 16, "Hamming distance"),
        ],
        ["knn", "hamming", "distance", "nominal", "multi-exam"],
        disable_shuffle=True,
        takeaway="Định danh/nhị phân $\\to$ **Hamming**; số liên tục $\\to$ **Manhattan / Euclidean / Minkowski**.",
    ),

    make_q(
        "it3190-q-ck221-033", "it3190-tp-perceptron-activations", "single_choice",
        r"Thuật toán học **Perceptron** sẽ đảm bảo hội tụ khi nào?",
        [
            (r"Luôn luôn hội tụ", r"Sai: Nếu dữ liệu không phân tách tuyến tính (ví dụ hàm **XOR**, `L10` tr. 24), thuật toán Perceptron sẽ dao động mãi và **không** hội tụ!"),
            (r"Dù cho dữ liệu không phân tách tuyến tính", r"Sai: Perceptron chỉ biểu diễn được siêu phẳng tuyến tính, không thể phân loại đúng $100\%$ dữ liệu không phân tách tuyến tính."),
            (r"Nếu dữ liệu có thể phân tách tuyến tính (linearly separable)", r"Đúng: Định lý hội tụ Perceptron (`L10` tr. 24) chứng minh Perceptron chắc chắn hội tụ sau hữu hạn bước nếu tập học phân tách tuyến tính (với tốc độ học $\eta$ dương đủ nhỏ / hữu hạn)."),
            (r"Nếu chúng ta khởi tạo tất cả các trọng số mạng bằng $0$", r"Sai: Khởi tạo bằng $0$ không giúp Perceptron hội tụ nếu dữ liệu không phân tách tuyến tính."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L10-neural-network.pdf` (`it3190-mat-004`) tr. 24 ('Perceptron: Giới hạn'): 'Giải thuật học cho perceptron được chứng minh là hội tụ nếu: Các ví dụ học là có thể phân tách tuyến tính (linearly separable); Sử dụng một tốc độ học η đủ nhỏ.' (Dup byte ở p.26–27 của CK 20221).",
        r"Thuật toán Perceptron đảm bảo hội tụ khi và chỉ khi dữ liệu huấn luyện **phân tách tuyến tính** (cùng $\eta$ phù hợp).",
        r"Nhắc lại điều kiện dừng của `Perceptron_batch` (`L10` tr. 23): lặp `until all the training instances in D are correctly classified`. Với bài toán không phân tách tuyến tính như XOR, không tồn tại siêu phẳng nào phân loại đúng mọi mẫu nên vòng lặp không bao giờ dừng!",
        (
            ("Nhớ điều kiện dừng Perceptron", r"Perceptron chỉ dừng khi **tất cả** mẫu huấn luyện được phân loại đúng (`Out == d`)."),
            ("Thử với bài toán XOR", r"Một đường thẳng đơn lẻ có tách được 4 điểm của hàm XOR không?"),
            ("Nhớ slide L10 tr. 24", r"Điều kiện hình học để tồn tại siêu phẳng tách đúng 2 lớp là gì?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 26, "Câu 33 (dup p.27)"),
            sr_slide("it3190-mat-004", 24, "Perceptron convergence theorem"),
        ],
        ["perceptron", "neural-network", "convergence", "linearly-separable"],
        takeaway="Perceptron hội tụ $\\iff$ dữ liệu **linearly separable** (không giải được XOR $\\to$ cần MLP nhiều tầng!).",
    ),

    make_q(
        "it3190-q-ck221-019", "it3190-tp-support-confidence", "single_choice",
        r"Trong khai phá luật kết hợp, **tổng số hỗ trợ (`support count`)** của tập mục (itemset) $A$ được định nghĩa là gì?",
        [
            (r"Tỷ lệ giữa tổng số giao dịch chứa $A$ và tổng số tất cả các giao dịch", r"Sai: Đó là **độ hỗ trợ (`support`)** $\text{sup}(A) = \frac{\text{count}(A)}{|\mathcal{T}|} \in [0, 1]$, KHÔNG phải `support count`!"),
            (r"Tổng số lượng giao dịch chứa $A$", r"Đúng: `support count` (số đếm hỗ trợ, ký hiệu $\sigma(A)$ hoặc `A.count` trong `L12` tr. 19) là số nguyên đếm tổng số giao dịch $t \in \mathcal{T}$ thỏa $A \subseteq t$."),
            (r"Tỷ lệ giữa tổng số giao dịch không chứa $A$ và tổng số tất cả các giao dịch", r"Sai: Đó là $1 - \text{sup}(A)$."),
            (r"Tổng số giao dịch không chứa $A$", r"Sai: Ngược nghĩa — đó là $|\mathcal{T}| - \sigma(A)$."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 10 (`sup(X)=Pr(X)`) và tr. 19 (`f.count / n >= minsup`, trong đó `f.count` là số lượng giao dịch chứa `f`). Lặp lại ở IT3191E CK 20222 Q44 (`#10315e`).",
        r"`support count` của $A$ là **tổng số lượng giao dịch chứa $A$** (phân biệt với `support` là *tỷ lệ* chia cho $|\mathcal{T}|$).",
        r"Mối liên hệ: $\text{sup}(A) = \frac{\text{support\_count}(A)}{|\mathcal{T}|}$. `support count` là số nguyên $\in \{0, 1, \dots, |\mathcal{T}|\}$, còn `support` là tỷ lệ/xác suất $\in [0, 1]$.",
        (
            ("Chú ý chữ 'count'", r"`count` nghĩa là số đếm tuyệt đối hay tỷ lệ phần trăm?"),
            ("Phân biệt support vs support count", r"$\text{sup}(A) = \frac{\text{support\_count}(A)}{|\mathcal{T}|}$."),
            ("Kiểm tra 'chứa' vs 'không chứa'", r"Hỗ trợ đếm các giao dịch **chứa** $A$."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 31, "Câu 19"),
            sr_exam("it3190-mat-018", 13, "Q44 (#10315e)"),
            sr_slide("it3190-mat-006", 10, "Support definition"),
            sr_slide("it3190-mat-006", 19, "f.count / n >= minsup"),
        ],
        ["association-rules", "support-count", "multi-exam"],
        pitfalls=["Nhầm `support count` (số nguyên) với `support` (tỷ lệ chia cho tổng số giao dịch)."],
        takeaway=r"$\text{support\_count}(A) = |\{t \in \mathcal{T} : A \subseteq t\}|$; $\text{support}(A) = \frac{\text{support\_count}(A)}{|\mathcal{T}|}$.",
    ),

    make_q(
        "it3190-q-ck221-022", "it3190-tp-classification-metrics", "single_choice",
        r"Giả sử có ma trận nhầm lẫn (confusion matrix) trên $10{,}000$ mẫu dưới đây cho bài toán dự đoán một người có mua máy tính hay không (`Buy_computer = yes / no`). **Độ chính xác (Accuracy)** của bộ phân loại là bao nhiêu?",
        [
            (r"$(6954 + 46) / 10000$", r"Sai: $6954 + 46 = 7000$ là tổng số mẫu thực tế `yes` ($TP + FN$), nên $(6954+46)/10000 = 0.70$ chỉ là tỷ lệ lớp dương, không phải Accuracy."),
            (r"$(6954 + 412) / 10000$", r"Sai: $6954 + 412 = 7366$ là tổng số mẫu được dự đoán `yes` ($TP + FP$)."),
            (r"$(6954 + 2588) / 10000$", r"Đúng: $\text{Accuracy} = \frac{TP + TN}{N} = \frac{6954 + 2588}{10000} = \frac{9542}{10000} = 0.9542$ ($95.42\%$) — tổng đường chéo chính chia tổng số mẫu!"),
            (r"$(46 + 412) / 10000$", r"Sai: Đây là **tỷ lệ lỗi (Error rate)** $\frac{FN + FP}{N} = \frac{458}{10000} = 4.58\% = 1 - \text{Accuracy}$!"),
        ],
        [2], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng từng ô từ ảnh bảng sạch `it3190-fig-gk261-p11-01.png` (khớp CK 20221 p.33/34 Q22) và tính bằng Python (`math-verification.py: confusion-matrix-buy-computer`, `scriptVerified=true`).",
        r"$\text{Accuracy} = \frac{TP + TN}{N} = \frac{6954 + 2588}{10000} = 95.42\%$.",
        r"Trên ma trận nhầm lẫn, các mẫu **dự đoán đúng** nằm trên **đường chéo chính**: $TP = 6954$ (`yes`$\to$`yes`) và $TN = 2588$ (`no`$\to$`no`). Các mẫu **dự đoán sai** nằm trên đường chéo phụ: $FN = 46$ và $FP = 412$.",
        (
            ("Nhớ công thức Accuracy", r"$\text{Accuracy} = \frac{\text{Số mẫu dự đoán đúng}}{\text{Tổng số mẫu}} = \frac{TP + TN}{TP + TN + FP + FN}$."),
            ("Xác định đường chéo chính", r"Hai ô nào có nhãn thực tế trùng với nhãn dự đoán (`yes-yes` và `no-no`)?"),
            ("Tránh nhầm tỷ lệ lỗi", r"Tổng $46 + 412 = 458$ là số mẫu dự đoán **sai** (error rate)."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-017", 33, "Câu 22 (dup p.34)"),
            sr_exam("it3190-mat-020", 11, "Câu 28"),
            sr_slide("it3190-mat-010", 22, "Classification accuracy"),
            sr_slide("it3190-mat-010", 23, "Confusion matrix"),
        ],
        ["confusion-matrix", "accuracy", "metrics", "hand-calculation", "multi-exam"],
        calc_steps=[
            r"Đọc bảng: $TP = 6954$, $FN = 46$ (tổng hàng 1 $= 7000$); $FP = 412$, $TN = 2588$ (tổng hàng 2 $= 3000$); $N = 10000$.",
            r"$\text{Accuracy} = \frac{TP + TN}{N} = \frac{6954 + 2588}{10000} = \frac{9542}{10000} = 0.9542\ (95.42\%)$.",
            r"*(Mở rộng ôn thi)* $\text{Error rate} = \frac{46+412}{10000} = 4.58\%$; $\text{Precision}_{\text{yes}} = \frac{6954}{7366} \approx 0.9441$; $\text{Recall}_{\text{yes}} = \frac{6954}{7000} \approx 0.9934$; $F_{1,\text{yes}} \approx 0.9681$.",
        ],
        takeaway="Accuracy = tổng **đường chéo chính** chia tổng $N$; Error rate = tổng **đường chéo phụ** chia tổng $N$.",
        script_verified=True,
        figures=[FIG_CM_BUY],
        table_data={
            "title": "Confusion Matrix — Buy_computer (10,000 mẫu)",
            "headers": ["Actual \\ Predicted", "Buy_computer = yes", "Buy_computer = no", "Total"],
            "rows": [
                ["Buy_computer = yes", 6954, 46, 7000],
                ["Buy_computer = no", 412, 2588, 3000],
                ["Total", 7366, 2634, 10000],
            ],
        },
    ),
])

# ===========================================================================
# BATCH 4B: CK 20222 — IT3191E EN (it3190-mat-018) — 14 unique NEW canonical Qs
# (Includes #c02f95 unmasked from p.12 & #352277 p.14 truncated UNVERIFIED!)
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck222-004", "it3190-tp-kdd-data-mining", "single_choice",
        r"*(IT3191E EN)* **Knowledge discovery is ...**\n*(Khám phá tri thức — KDD — là ...)*",
        [
            (r"the process of creating knowledge from a dataset *(quá trình tạo/trích rút tri thức từ một tập dữ liệu)*", r"Đúng: Slide `L1.2` tr. 8 định nghĩa KDD (*Knowledge Discovery from Data*) là quá trình trích rút tri thức ẩn, hữu ích từ tập dữ liệu lớn."),
            (r"the process of grouping objects in such a way that objects in the same group are more similar than those in the other groups *(gom nhóm đối tượng)*", r"Sai: Đây là định nghĩa của **phân cụm (clustering)**."),
            (r"the process of converting data from one format (or structure) into a different type of format *(chuyển đổi định dạng dữ liệu)*", r"Sai: Đây là **biến đổi dữ liệu (data transformation)** trong tiền xử lý."),
            (r"the process of finding data points that do not have values for the input variables *(tìm điểm khuyết giá trị)*", r"Sai: Đây là phát hiện **dữ liệu thiếu (missing values)** trong bước làm sạch (`L2` tr. 10–11)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1.2-data-mining.pdf` (`it3190-mat-003`) tr. 8 & 11 (KDD = phát hiện/trích rút tri thức từ dữ liệu).",
        r"Knowledge discovery (KDD) là quá trình tạo/trích rút tri thức hữu ích từ tập dữ liệu.",
        r"Ba phương án nhiễu lần lượt là định nghĩa của: phân cụm (`clustering`), chuyển đổi dữ liệu (`transformation`) và tìm giá trị thiếu (`missing values`).",
        (
            ("Dịch trực tiếp cụm từ", r"*Knowledge discovery* = khám phá/phát hiện tri thức."),
            ("Loại trừ định nghĩa cụ thể", r"Gom nhóm là *clustering*; đổi định dạng là *transformation*."),
            ("Nhớ slide L1.2 tr. 8", r"KDD là viết tắt của *Knowledge Discovery from Data*."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 2, "Q4 (#949251)"),
            sr_slide("it3190-mat-003", 8, "KDD definition"),
        ],
        ["kdd", "data-mining", "it3191e-en"],
        takeaway="KDD (Knowledge Discovery from Data) = toàn bộ quy trình biến dữ liệu thô thành tri thức hữu ích.",
    ),

    make_q(
        "it3190-q-ck222-005", "it3190-tp-data-cleaning", "multiple_choice",
        r"*(IT3191E EN)* **Which of the following is/are a solution to cleaning noise data?**\n*(Những phương pháp nào sau đây là giải pháp làm sạch dữ liệu nhiễu?)*",
        [
            (r"Binning *(phân giỏ / làm trơn theo khoảng)*", r"Đúng: Binning (chia giỏ theo mean/median/boundaries) là kỹ thuật kinh điển chuốt nhiễu (smoothing noisy data) trong Han–Kamber–Pei Ch. 3."),
            (r"Outlier detection *(phát hiện ngoại lai)*", r"Đúng: Phát hiện và loại bỏ/kiểm tra ngoại lai (qua clustering hoặc kết hợp máy–người, `L2` tr. 12) giúp làm sạch dữ liệu nhiễu."),
            (r"Normalization *(chuẩn hóa thang đo)*", r"Sai: Normalization thuộc bước **chuyển đổi dữ liệu** (`L2` tr. 15), đưa miền giá trị về khoảng chung — không xóa nhiễu."),
            (r"Aggregation *(tập hợp / tổng hợp dữ liệu)*", r"Sai: Aggregation thuộc bước **tích hợp / chuyển đổi / giảm kích thước** dữ liệu (`L2` tr. 15)."),
        ],
        [0, 1], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: OCR `ck-20222` p.2 cho thấy `#b1b2bc` là câu checkbox nhiều lựa chọn (`_ Binning`, `• Outlier detection`, `Normalization`, `_ Aggregation`). Slide `L2` tr. 12 liệt kê Regression và Clustering (để phát hiện outlier/làm trơn nhiễu); giáo trình chuẩn Han–Kamber–Pei Ch. 3 (§3.2.2 'Noisy Data') liệt kê: Binning, Regression, và Outlier analysis/Clustering — còn Normalization và Aggregation thuộc Data Transformation (`L2` tr. 15).",
        r"**Binning** (làm trơn theo giỏ) và **Outlier detection** (phát hiện ngoại lai) là hai giải pháp làm sạch dữ liệu nhiễu.",
        r"Phân biệt 2 giai đoạn trong `L2` tr. 7: **Làm sạch dữ liệu nhiễu** (Binning, Regression, Clustering / Outlier detection) vs **Chuyển đổi dữ liệu** (Normalization, Aggregation, Generalization).",
        (
            ("Nhớ slide L2 tr. 15", r"`Normalization` và `Aggregation` nằm ở mục *Làm sạch* hay mục *Tích hợp & Chuyển đổi*?"),
            ("3 phương pháp xử lý nhiễu chuẩn Han–Kamber–Pei", r"*Binning* (phân giỏ), *Regression* (hồi quy), *Outlier analysis / Clustering*."),
            ("Chọn đúng 2 kỹ thuật thuộc nhóm làm sạch", r"Loại bỏ `Normalization` và `Aggregation`."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 2, "Q5 (#b1b2bc)"),
            sr_slide("it3190-mat-007", 12, "Smoothing noisy data"),
            sr_slide("it3190-mat-007", 15, "Normalization & Aggregation"),
        ],
        ["preprocessing", "noise-cleaning", "binning", "outliers", "it3191e-en"],
        takeaway="Chuốt nhiễu (Noisy data): Binning, Regression, Clustering/Outlier detection. Chuyển đổi: Normalization, Aggregation.",
    ),

    make_q(
        "it3190-q-ck222-010", "it3190-tp-ols-regression", "single_choice",
        r"*(IT3191E EN)* **What is the role of a loss/error function in machine learning?**\n*(Vai trò của hàm lỗi / hàm lỗi thực nghiệm trong Học máy là gì?)*",
        [
            (r"No role in the machine learning process *(không có vai trò gì)*", r"Sai: Hàm lỗi là thành phần cốt lõi dẫn đường cho quá trình tối ưu hóa mô hình."),
            (r"To measure the error in some senses and to often play as the objective function for training a model *(đo đạc lỗi theo một nghĩa nào đó và thường đóng vai trò hàm mục tiêu khi huấn luyện mô hình)*", r"Đúng: Slide `L3` tr. 9–10 định nghĩa hàm lỗi/lỗi thực nghiệm (vd: RSS) dùng để đo sai khác giữa dự đoán và nhãn thật, đồng thời làm hàm mục tiêu cực tiểu hóa khi học $f^*$."),
            (r"To measure the loss/error when making future prediction *(chỉ để đo lỗi khi phán đoán tương lai)*", r"Sai: Chưa chính xác — lỗi tương lai $E_x[r(x)]$ không tính trực tiếp được lúc train; vai trò chính của empirical loss là đo lỗi trên tập học để làm hàm mục tiêu huấn luyện (`L3` tr. 9–10)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 9–10 (Hàm đánh giá lỗi & hàm lỗi thực nghiệm RSS). Lặp lại bản tiếng Việt tương đương ở GK 20261 Q35.",
        r"Hàm lỗi dùng để **đo sai số dự đoán** theo một nghĩa nào đó và thường đóng vai trò **hàm mục tiêu** khi huấn luyện mô hình.",
        r"Ví dụ trong hồi quy tuyến tính (`L3` tr. 10), $\text{RSS}(f) = \sum_{i=1}^M (y_i - f(\mathbf{x}_i))^2$ đo tổng bình phương sai số và ta tìm $f^* = \arg\min_f \text{RSS}(f)$. Trong SVM (`L11` tr. 27) dùng Hinge loss; trong MLP (`L10` tr. 26) dùng bình phương lỗi.",
        (
            ("Nhớ slide L3 tr. 9–10", r"Làm sao thuật toán biết hàm $f_1$ tốt hơn hàm $f_2$ trong lúc huấn luyện?"),
            ("Có đo trực tiếp lỗi tương lai được không?", r"Trên dữ liệu tương lai ta chưa biết nhãn thật $c_z$!"),
            ("Hai vai trò song hành", r"Đo lỗi + làm **hàm mục tiêu (objective function)** để cực tiểu hóa."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 3, "Q10 (#532c0d)"),
            sr_exam("it3190-mat-020", 13, "Câu 35"),
            sr_slide("it3190-mat-008", 9, "Loss function role"),
            sr_slide("it3190-mat-008", 10, "Empirical loss"),
        ],
        ["loss-function", "empirical-loss", "objective", "it3191e-en", "multi-exam"],
        takeaway="Hàm lỗi thực nghiệm (empirical loss) đo sai số trên $D$ và làm hàm mục tiêu để tối ưu hóa mô hình.",
    ),

    make_q(
        "it3190-q-ck222-015", "it3190-tp-ridge-lasso", "single_choice",
        r"*(IT3191E EN)* The ordinary least squares (OLS) method learns $f(\mathbf{x}) = w_0 + w_1 x_1 + \dots + w_n x_n$ from a dataset of size $M$ by minimizing $L = \sum_{i=1}^{M}(y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2$. Consider the regularized loss $L_\lambda = \sum_{i=1}^{M}(y_i - w_0 - w_1 x_{i1} - \dots - w_n x_{in})^2 + \lambda \|\mathbf{w}\|_2^2$, where $\lambda \ge 0$. **Which of the following statements is WRONG?** *(Phát biểu nào SAI?)*",
        [
            (r"$\lambda$ can preserve the goodness of the solution of OLS *($\lambda$ có thể bảo toàn độ tốt của nghiệm OLS trên tập học)*", r"SAI (chọn): Với $\lambda > 0$, Ridge co nhỏ trọng số $\mathbf{w}^*_{\text{Ridge}} = (A^T A + \lambda I)^{-1}A^T\mathbf{y} \ne \mathbf{w}^*_{\text{OLS}}$, làm **tăng** lỗi RSS trên tập huấn luyện (đánh đổi độ khớp tập học để đổi lấy tổng quát hóa, `L3` tr. 16–17)!"),
            (r"$\lambda$ can help to reduce overfitting *($\lambda$ giúp giảm quá khớp)*", r"ĐÚNG (không chọn): Mục đích chính của điều chuẩn $L_2$ (`L3` tr. 16–17)."),
            (r"$\lambda$ plays a central role in the generalization of $f(\mathbf{x})$ *($\lambda$ đóng vai trò trung tâm đối với khả năng tổng quát hóa)*", r"ĐÚNG (không chọn): Slide `L3` tr. 17 & 20 nhấn mạnh chất lượng dự đoán tương lai của Ridge phụ thuộc rất lớn vào việc chọn $\lambda$."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Đã kiểm tra ảnh crop trực tiếp `ck-20222` p.5 (`#9f0a3e`): đúng chuẩn Ridge $L_\lambda = \text{RSS} + \lambda \|\mathbf{w}\|_2^2$. Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 16–17 ghi rõ Ridge 'Đánh đổi chất lượng của hàm f đối với tập học D... Lỗi trên tập học có thể nhiều hơn' (tức $\lambda > 0$ không giữ nguyên nghiệm tối ưu RSS của OLS!).",
        r"Phát biểu **SAI** là: *'$\lambda$ bảo toàn độ tốt của nghiệm OLS'* — thực tế Ridge chủ động **đánh đổi** (hy sinh) độ khớp trên tập học $D$ để giảm overfitting và tăng tổng quát hóa.",
        r"Vì $\mathbf{w}^*_{\text{OLS}}$ đạt cực tiểu toàn cục của $\text{RSS}(\mathbf{w})$, bất kỳ nghiệm Ridge $\mathbf{w}^*_\lambda$ nào ($\lambda > 0$) đều có $\text{RSS}(\mathbf{w}^*_\lambda) \ge \text{RSS}(\mathbf{w}^*_{\text{OLS}})$. Đổi lại, $\|\mathbf{w}^*_\lambda\|_2$ nhỏ hơn, tránh suy biến ma trận $A^T A$ và thường giảm **Test RSS** (`L3` tr. 23: $0.492 < 0.521$).",
        (
            ("Đọc từ khóa WRONG", r"Tìm phát biểu **SAI** về vai trò của $\lambda$ trong Ridge regression."),
            ("Kiểm tra 2 lợi ích kinh điển của Ridge", r"$\lambda$ có giúp giảm overfitting và ảnh hưởng lớn đến generalization không?"),
            ("So sánh RSS(w_Ridge) vs RSS(w_OLS)", r"Khi $\lambda > 0$, Ridge có giữ nguyên nghiệm OLS trên tập học không?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 5, "Q15 (#9f0a3e)"),
            sr_slide("it3190-mat-008", 16, "Trade-off in Ridge regression"),
            sr_slide("it3190-mat-008", 17, "OLS vs Ridge comparison"),
        ],
        ["ridge-regression", "ols", "regularization", "lambda", "it3191e-en"],
        takeaway="Ridge đánh đổi: **tăng** nhẹ lỗi trên tập học (so với OLS) để **giảm** overfitting và cải thiện lỗi kiểm thử.",
    ),

    make_q(
        "it3190-q-ck222-020", "it3190-tp-knn-algorithm", "single_choice",
        r"*(IT3191E EN)* **Which of the following options is true about Nearest Neighbor-based Learning (k-NN) algorithm?**\n*(Phát biểu nào đúng về giải thuật k-NN?)*",
        [
            (r"It can be used for both classification and regression *(dùng được cho cả phân loại và hồi quy)*", r"Đúng: Slide `L7` tr. 8 (k-NN cho **phân lớp**: bỏ phiếu đa số) và tr. 9 (k-NN cho **hồi quy**: lấy trung bình cộng $y_i$ của $k$ láng giềng gần nhất)."),
            (r"It can be used for regression only *(chỉ dùng cho hồi quy)*", r"Sai: k-NN rất phổ biến trong phân loại đa lớp."),
            (r"It can be used for classification only *(chỉ dùng cho phân loại)*", r"Sai: Thay phép bỏ phiếu đa số bằng trung bình (hoặc trung bình có trọng số) $y_i$ là có ngay k-NN hồi quy!"),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 8 ('Giải thuật k-NN cho phân lớp') và tr. 9 ('Giải thuật k-NN cho hồi quy'). Lặp lại bản tiếng Việt ở GK 20261 Q39.",
        r"k-NN sử dụng được cho **cả bài toán phân loại** (bỏ phiếu đa số) và **bài toán hồi quy** (lấy trung bình $y_i$).",
        r"Với $k$ láng giềng gần nhất $N_k(\mathbf{z})$: phân lớp trả về $\hat{y} = \arg\max_c \sum_{i \in N_k} \mathbb{I}(y_i = c)$, còn hồi quy trả về $\hat{y} = \frac{1}{k} \sum_{i \in N_k} y_i$ (hoặc đánh trọng số nghịch đảo khoảng cách, `L7` tr. 19–20).",
        (
            ("Cách tổng hợp nhãn k láng giềng", r"Với nhãn rời rạc ta bỏ phiếu đa số. Với giá trị số thực $y_i$ ta có thể tính gì?"),
            ("Nhớ slide L7 tr. 8–9", r"Bài giảng k-NN trình bày 2 giải thuật kế tiếp nhau cho 2 bài toán nào?"),
            ("Loại phương án có từ 'only'", r"k-NN không bị giới hạn ở một bài toán duy nhất."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 6, "Q20 (#96339b)"),
            sr_exam("it3190-mat-020", 15, "Câu 39"),
            sr_slide("it3190-mat-011", 8, "k-NN classification"),
            sr_slide("it3190-mat-011", 9, "k-NN regression"),
        ],
        ["knn", "classification", "regression", "it3191e-en", "multi-exam"],
        takeaway="k-NN: phân lớp (majority vote) + hồi quy (average of $k$ neighbors).",
    ),

    make_q(
        "it3190-q-ck222-032", "it3190-tp-pruning-random-forest", "single_choice",
        r"*(IT3191E EN)* **Which of the following is true about decision trees?**\n*(Phát biểu nào sau đây đúng về cây quyết định?)*",
        [
            (r"They can be used only for regression. *(chỉ dùng được cho hồi quy)*", r"Sai: Cây quyết định dùng được cho **cả** phân loại và hồi quy (`L8` tr. 4, 36)."),
            (r"Pruning usually achieves better test accuracy than stopping early. *(cắt tỉa hậu kỳ thường đạt độ chính xác kiểm thử tốt hơn ngừng sớm)*", r"Đúng: Slide `L8` tr. 29 ghi nguyên văn: *'Chiến lược tỉa cây đầy đủ (Post-pruning over-fit trees) thường cho hiệu quả tốt hơn trong thực tế'* vì ngừng sớm khó ước lượng đúng thời điểm dừng!"),
            (r"All data instances in each leaf must have the same class. *(mọi mẫu ở mỗi nút lá bắt buộc phải cùng một lớp)*", r"Sai: Không bắt buộc — khi hết thuộc tính để chia, khi gặp 2 mẫu giống hệt $\mathbf{x}$ nhưng khác nhãn $y$ (nhiễu), hoặc sau khi cắt tỉa/ngừng sớm, nút lá có thể chứa nhiều lớp và gán nhãn theo **đa số**."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 29: 'Chiến lược tỉa cây đầy đủ (Post-pruning over-fit trees) thường cho hiệu quả tốt hơn trong thực tế. Lý do: Chiến lược ngừng sớm cần đánh giá chính xác khi nào nên ngừng việc mở rộng.'",
        r"**Cắt tỉa sau (post-pruning)** thường cho độ chính xác kiểm thử tốt hơn **ngừng sớm (early stopping)**.",
        r"Ngừng sớm có thể bỏ lỡ một cặp thuộc tính chỉ hữu ích khi *kết hợp liên tiếp* (như XOR: từng thuộc tính đơn lẻ có IG thấp!). Trái lại, post-pruning cho phép cây phát triển hết để khám phá tương tác sâu rồi mới cắt bỏ các nhánh thừa trên tập validation.",
        (
            ("Loại mệnh đề 'only for regression'", r"Ví dụ Play Tennis (`Yes/No`) là hồi quy hay phân loại?"),
            ("Kiểm tra nút lá khi có nhiễu/cắt tỉa", r"Nếu 2 người cùng `(Age, Income)` nhưng một người mua, một người không mua thì nút lá có cùng 1 lớp được không?"),
            ("Nhớ slide L8 tr. 29", r"Giữa *ngừng sớm* và *tỉa cây đầy đủ (post-pruning)*, cách nào thường tốt hơn trong thực tế?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 10, "Q32 (#16ad1d)"),
            sr_slide("it3190-mat-012", 29, "Post-pruning vs early stopping"),
        ],
        ["decision-tree", "pruning", "early-stopping", "it3191e-en"],
        takeaway="Post-pruning > Early stopping trong thực tế vì tránh dừng quá sớm trước các tương tác thuộc tính nhiều bước.",
    ),

    make_q(
        "it3190-q-ck222-033", "it3190-tp-mlp-backprop", "multiple_choice",
        r"*(IT3191E EN)* **Which of the following are true of neural networks?**\n*(Những phát biểu nào sau đây đúng về mạng nơ-ron nhân tạo?)*",
        [
            (r"Optimize a linear objective function *(tối ưu một hàm mục tiêu tuyến tính)*", r"Sai: Mạng nơ-ron tối ưu hàm mục tiêu **phi tuyến và không lồi** theo bộ trọng số $\mathbf{w}$ (vd: MSE hoặc cross-entropy trên hàm hợp thành phi tuyến)."),
            (r"Can only be trained with stochastic gradient descent *(chỉ có thể huấn luyện bằng SGD)*", r"Sai: Ngoài SGD (`incremental`), có thể huấn luyện bằng **Batch Gradient Descent**, Mini-batch GD, Momentum, Adam, RMSProp, L-BFGS... (`L10` tr. 26–28, 64)."),
            (r"Can use a mix of different activation functions *(có thể kết hợp nhiều hàm kích hoạt khác nhau)*", r"Đúng: Hoàn toàn có thể dùng các hàm kích hoạt khác nhau giữa các tầng (ví dụ ReLU ở tầng ẩn, Sigmoid ở tầng đầu ra nhị phân hoặc tuyến tính cho hồi quy)."),
            (r"Can be made to perform well even when the number of parameters/weights is much greater than the number of data points *(vẫn có thể hoạt động tốt ngay cả khi số tham số lớn hơn nhiều số điểm dữ liệu)*", r"Đúng: Với điều chuẩn (regularization, weight decay, early stopping) và kiến trúc/tối ưu hóa phù hợp, các mạng nơ-ron hiện đại (overparameterized deep nets) vẫn tổng quát hóa rất tốt dù số trọng số $\gg N$."),
        ],
        [2, 3], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: chắc chắn loại hai câu đầu (hàm mục tiêu không tuyến tính; không 'chỉ' dùng SGD — slide `L10` tr. 26–28, 64 có Batch GD & Momentum) và chắc chắn đúng ý kết hợp nhiều hàm kích hoạt (`L10` tr. 9–13). Ý thứ 4 về overparameterization (số trọng số >> số mẫu vẫn tổng quát tốt với regularization/SGD) đúng theo lý thuyết học sâu hiện đại (Goodfellow — TL tham khảo `L0` tr. 10), nhưng không nêu trực tiếp trong slide `L10`.",
        r"Mạng nơ-ron **có thể phối hợp nhiều hàm kích hoạt khác nhau** và (với điều chuẩn/tối ưu hóa phù hợp) **vẫn tổng quát hóa tốt ngay cả khi số tham số lớn hơn nhiều số mẫu**.",
        r"Hai mệnh đề đầu sai rõ ràng: (1) hàm lỗi của MLP là phi tuyến, không lồi (có nhiều cực tiểu cục bộ & điểm yên ngựa, `L10` tr. 62–63); (2) từ *'only'* sai vì MLP dùng được Batch GD, Momentum, Adam, v.v.",
        (
            ("Kiểm tra từ 'linear' và 'only'", r"Hàm mất mát của MLP có tuyến tính không? MLP có *chỉ* train được bằng SGD không?"),
            ("Ví dụ thực tế tầng ẩn vs tầng ra", r"Một MLP dùng ReLU ở tầng ẩn và Sigmoid ở tầng đầu ra có hợp lệ không?"),
            ("Liên hệ mạng sâu hiện đại", r"Nhiều mạng deep learning có hàng triệu tham số trên tập hàng chục nghìn ảnh — chúng có thể tổng quát tốt nhờ regularization không?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 10, "Q33 (#3a5111)"),
            sr_slide("it3190-mat-004", 26, "Batch vs incremental GD"),
            sr_slide("it3190-mat-004", 64, "Momentum"),
        ],
        ["neural-network", "activation", "overparameterization", "it3191e-en"],
        takeaway="MLP hỗ trợ trộn nhiều hàm kích hoạt giữa các tầng (vd: ReLU ẩn + Sigmoid ra) và nhiều thuật toán tối ưu khác nhau.",
    ),

    make_q(
        "it3190-q-ck222-034", "it3190-tp-mlp-backprop", "single_choice",
        r"*(IT3191E EN)* **Which of the following is an effective way to reduce over-fitting in neural networks?**\n*(Cách nào sau đây hiệu quả để giảm quá khớp trong mạng nơ-ron? — Phục hồi đầy đủ 2 ô chọn từ lớp vector dưới banner trang 11 PDF gốc)*",
        [
            (r"Augmenting the training data with similar synthetic examples *(tăng cường dữ liệu huấn luyện bằng các ví dụ tổng hợp tương tự)*", r"Đúng: *Data augmentation* tăng kích thước hiệu dụng và sự đa dạng của tập huấn luyện (vd: xoay/lật/thêm nhiễu nhẹ ảnh), trực tiếp giảm overfitting!"),
            (r"Increasing the number of layers *(tăng số lượng tầng ẩn)*", r"Sai: Tăng thêm tầng làm tăng số tham số và độ phức tạp mô hình, khiến overfitting càng nghiêm trọng hơn."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Đã giải che (unmask) vector banner trang 11 đề IT3191E 20222 (`#c42a8e`): câu gốc dùng 2 checkbox (`Augmenting the training data...` và `Increasing the number of layers`). Phù hợp `L1` tr. 33 (thiếu dữ liệu & mô hình quá phức tạp gây overfitting) và giáo trình Goodfellow Ch. 7 (Data Augmentation).",
        r"**Tăng cường dữ liệu (data augmentation)** giúp giảm overfitting hiệu quả; tăng số tầng làm tăng overfitting.",
        r"Do thiếu dữ liệu là một trong các nguyên nhân chính của overfitting (`L1` tr. 33), tạo thêm mẫu tổng hợp bảo toàn nhãn (data augmentation) mở rộng tập học mà không tốn chi phí gán nhãn mới.",
        (
            ("Nguyên nhân overfitting ở mạng nơ-ron", r"Số tham số lớn so với lượng dữ liệu huấn luyện."),
            ("Tác động của thêm tầng ẩn", r"Thêm tầng ẩn làm tăng hay giảm dung lượng (capacity) của mạng?"),
            ("Tác động của tăng cường dữ liệu", r"Có thêm nhiều ví dụ huấn luyện đa dạng giúp mô hình học tổng quát hơn hay học vẹt hơn?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 11, "Q34 (#c42a8e)"),
            sr_slide("it3190-mat-002", 33, "Causes of overfitting"),
        ],
        ["neural-network", "overfitting", "data-augmentation", "it3191e-en"],
        takeaway="Data augmentation tăng kích thước hiệu dụng tập học $\\to$ giảm overfitting; tăng số tầng $\\to$ tăng overfitting.",
    ),

    make_q(
        "it3190-q-ck222-035", "it3190-tp-perceptron-activations", "single_choice",
        r"*(IT3191E EN)* **What is an activation function?**\n*(Hàm kích hoạt / hàm tác động là gì?)*",
        [
            (r"It computes the output of the neural network *(tính đầu ra của toàn bộ mạng nơ-ron)*", r"Sai: Hàm kích hoạt hoạt động ở cấp **từng nơ-ron** (kể cả nơ-ron tầng ẩn), không phải toàn mạng."),
            (r"It computes weighted sum of a neuron's input signals *(tính tổng có trọng số các tín hiệu vào của nơ-ron)*", r"Sai: Phép tính $\text{Net} = w_0 + \sum_{i=1}^m w_i x_i$ là **đầu vào tổng thể (`net input`)** (`L10` tr. 8), diễn ra *trước* hàm kích hoạt!"),
            (r"It computes the output of a neuron given its net input *(tính đầu ra của một nơ-ron khi biết đầu vào tổng thể `net input` của nó)*", r"Đúng: Slide `L10` tr. 8–13 định nghĩa chính xác 2 bước trong một nơ-ron: (1) $\text{Net} = \sum_{i=0}^m w_i x_i$; (2) hàm kích hoạt $f$ ánh xạ $\text{Out} = f(\text{Net})$!"),
            (r"It computes the output of a neuron given its input signals *(tính đầu ra của nơ-ron trực tiếp từ tín hiệu vào thô)*", r"Sai: Chưa chính xác bằng `given its net input` — đối số đầu vào của hàm kích hoạt $f(\cdot)$ là vô hướng `net input` $\text{Net} = \mathbf{w}^T\mathbf{x} + w_0$, không phải trực tiếp vector tín hiệu $\mathbf{x}$."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L10-neural-network.pdf` (`it3190-mat-004`) tr. 8–13: $\text{Net} = \sum_{i=0}^m w_i x_i$ (đầu vào tổng thể), sau đó hàm tác động (activation function) tính $\text{Out} = f(\text{Net})$ (Sigmoid tr. 11, Tanh tr. 12, ReLU tr. 13).",
        r"Hàm kích hoạt tính **đầu ra của một nơ-ron từ đầu vào tổng thể (`net input`)** của nó: $\text{Out} = f(\text{Net})$.",
        r"Cấu tạo một nơ-ron nhân tạo gồm đúng 2 khối nối tiếp (`L10` tr. 7–9): khối tổng tuyến tính $\text{Net} = w_0 + \sum_{i=1}^m w_i x_i$, tiếp theo là khối hàm kích hoạt $\text{Out} = f(\text{Net})$ (Hard limit, Threshold logic, Sigmoid, Tanh, ReLU).",
        (
            ("Tách 2 khối trong 1 nơ-ron", r"Khối 1 nhận vector $\mathbf{x}$ tính $\text{Net} = \mathbf{w}^T \mathbf{x} + w_0$. Khối 2 (activation function) nhận giá trị gì?"),
            ("Nhìn đối số của ReLU & Sigmoid", r"Trong slide `L10` tr. 11–13: $\text{Out}(\text{net}) = \max(0, \text{net})$."),
            ("Phân biệt 'input signals' vs 'net input'", r"Chọn phương án chính xác nhất dùng thuật ngữ `net input`."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 11, "Q35 (#54d929)"),
            sr_slide("it3190-mat-004", 8, "Net input"),
            sr_slide("it3190-mat-004", 9, "Activation function"),
        ],
        ["neural-network", "activation", "net-input", "it3191e-en"],
        pitfalls=["Nhầm giữa 'input signals' (vector $\\mathbf{x}$) và 'net input' (vô hướng $\\mathbf{w}^T\\mathbf{x}+w_0$)."],
        takeaway=r"Nơ-ron nhân tạo: $\mathbf{x} \xrightarrow{\text{weighted sum}} \text{Net} \xrightarrow{\text{activation } f} \text{Out}$.",
    ),

    make_q(
        "it3190-q-ck222-037", "it3190-tp-mlp-backprop", "multiple_choice",
        r"*(IT3191E EN)* **When training a neural network, we are trying to search for ...**\n*(Khi huấn luyện một mạng nơ-ron với kiến trúc đã chọn, ta đang tìm kiếm điều gì?)*",
        [
            (r"A function in the function family, which maps from an example to an output *(một hàm trong họ hàm ánh xạ từ ví dụ đầu vào tới đầu ra)*", r"Đúng: Về bản chất học máy (`L1` tr. 20, `L10` tr. 29), mỗi bộ trọng số xác định một hàm $f(\cdot; \mathbf{w})$ trong họ hàm biểu diễn bởi kiến trúc mạng."),
            (r"The best weights from the weight space *(bộ trọng số tốt nhất trong không gian trọng số)*", r"Đúng: Về mặt thuật toán (Backpropagation / Gradient Descent, `L10` tr. 26–35), huấn luyện tìm vector trọng số $\mathbf{w}^*$ cực tiểu hóa hàm lỗi trên tập huấn luyện."),
            (r"The hyper-parameter(s) that give best performance *(các siêu tham số tốt nhất)*", r"Sai: Tìm siêu tham số (learning rate, số tầng, $\lambda$...) là bước **lựa chọn mô hình (`model selection`)** trên validation, không phải bước training trọng số đơn lẻ."),
            (r"An estimate of the testing error *(ước lượng lỗi kiểm thử)*", r"Sai: Đó là mục tiêu của **đánh giá mô hình (`model assessment`)** trên tập kiểm thử `D_test`."),
            (r"A configuration of the network architecture *(cấu hình kiến trúc mạng)*", r"Sai: Kiến trúc mạng (số tầng ẩn, số nơ-ron/tầng) là siêu tham số được xác định trước khi chạy thuật toán huấn luyện BP."),
        ],
        [0, 1], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: cả hai ý 'tìm hàm ánh xạ trong họ hàm' (`L1` tr. 20) và 'tìm bộ trọng số tốt nhất trong không gian trọng số' (`L10` tr. 26–35) đều mô tả chính xác mục tiêu huấn luyện mạng nơ-ron ở hai góc nhìn (không gian hàm vs không gian tham số); ba ý còn lại thuộc về model selection và model assessment (`L6`).",
        r"Huấn luyện mạng nơ-ron là tìm **bộ trọng số tốt nhất** (trong không gian trọng số), tương đương tìm **một hàm ánh xạ** trong họ hàm của kiến trúc mạng đó.",
        r"Phân biệt 3 hoạt động: **Training** (tìm trọng số $\mathbf{w}^* \leftrightarrow$ hàm $f_{\mathbf{w}^*}$ trên $D_{\text{train}}$), **Model selection** (chọn siêu tham số & kiến trúc mạng trên $D_{\text{val}}$), và **Model assessment** (ước lượng lỗi kiểm thử trên $D_{\text{test}}$).",
        (
            ("Phân biệt training vs selection vs assessment", r"Tìm siêu tham số & kiến trúc thuộc bước nào? Ước lượng test error thuộc bước nào?"),
            ("Góc nhìn thuật toán BP", r"Lan truyền ngược (Backpropagation) cập nhật đại lượng nào ở mỗi bước lặp?"),
            ("Góc nhìn hàm mục tiêu ML", r"Khi tìm được $\mathbf{w}^*$, ta thu được ánh xạ $f(\mathbf{x}; \mathbf{w}^*): X \to Y$ thuộc họ hàm."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 11, "Q37 (#3aa9b4)"),
            sr_slide("it3190-mat-002", 20, "Learning a mapping f: x -> y"),
            sr_slide("it3190-mat-004", 30, "MLP weight optimization"),
        ],
        ["neural-network", "training", "weights", "hypothesis-space", "it3191e-en"],
        takeaway="Training tìm trọng số $\\mathbf{w}^*$ (tức hàm $f_{\\mathbf{w}^*}$); siêu tham số & kiến trúc do *model selection* chọn.",
    ),

    make_q(
        "it3190-q-ck222-038", "it3190-tp-kmeans", "multiple_choice",
        r"*(IT3191E EN)* **The K-means algorithm ...** *(Phục hồi phần đầu câu `#c02f95` từ lớp vector dưới banner trang 12 PDF gốc)*",
        [
            (r"always converges to a clustering that minimizes the mean-square vector-representative distance *(luôn hội tụ tới phân cụm cực tiểu hóa toàn cục khoảng cách bình phương trung bình tới tâm)*", r"Sai: K-means chỉ đảm bảo hội tụ tới **cực tiểu địa phương** (local minimum), KHÔNG phải lúc nào cũng đạt cực tiểu toàn cục của hàm lỗi! (Chú ý phản ví dụ 3 điểm $A=(0;2), B=(0;1), C=(1;0)$)."),
            (r"can converge to different final clusterings, depending on initial choice of clusters' centroids *(có thể hội tụ tới các phân cụm cuối cùng khác nhau tùy vào tâm cụm khởi tạo ban đầu)*", r"Đúng: Slide `L4-5` tr. 21–22."),
            (r"is sensitive to outliers *(nhạy cảm với ngoại lai)*", r"Đúng: Slide `L4-5` tr. 19–20 (vì tâm cụm là trung bình cộng)."),
        ],
        [1, 2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Giải che banner trang 12 đề IT3191E 20222 (`#c02f95`). Biến thể tiếng Anh gần với CK 20211 Q38 nhưng có phương án nhiễu chặt hơn ('always converges to a clustering that minimizes mean-square distance' — sai vì chỉ đạt local minimum, không đảm bảo global minimum!). Slide `L4-5` tr. 19–22.",
        r"K-means **phụ thuộc khởi tạo tâm cụm** và **nhạy cảm với ngoại lai**; nó **không** luôn đạt cực tiểu toàn cục.",
        r"Chú ý từ *'always'* ở phương án đầu: ví dụ ngay trong cùng đề IT3191E 20222 Q40 (`#8d15ad`), với $A=(0;2), B=(0;1), C=(1;0)$ khởi tạo tại $(A, B)$, K-means dừng ở $\{A\},\{B,C\}$ có $\text{SSE} = 1.0$, lớn gấp đôi nghiệm tối ưu toàn cục $\{A,B\},\{C\}$ ($\text{SSE} = 0.5$)! ",
        (
            ("Thử phản ví dụ 3 điểm A, B, C", r"Khi khởi tạo ở $(A,B)$, SSE hội tụ $= 1.0$ trong khi $\{A,B\},\{C\}$ có SSE $= 0.5$."),
            ("Kiểm tra 2 nhược điểm slide L4-5", r"Khởi tạo tâm cụm và điểm ngoại lai (outliers) ảnh hưởng thế nào tới K-means?"),
            ("Loại mệnh đề chứa 'always'", r"K-means chỉ hội tụ **local minimum**, không *always* đạt global minimum."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 12, "Q38 (#c02f95)"),
            sr_slide("it3190-mat-009", 19, "Outliers in K-means"),
            sr_slide("it3190-mat-009", 21, "Initial centroids in K-means"),
        ],
        ["k-means", "local-optimum", "outliers", "it3191e-en"],
        takeaway="K-means không luôn đạt global minimum của SSE — phụ thuộc hạt nhân khởi tạo và nhạy cảm với ngoại lai.",
    ),

    make_q(
        "it3190-q-ck222-040", "it3190-tp-kmeans", "single_choice",
        r"*(IT3191E EN)* **The K-means algorithm ...** *(Phục hồi đầy đủ 4 phương án từ trang 12–13 PDF gốc `#41dbd9`)*",
        [
            (r"requires the dimension of the feature space to be no bigger than the number of samples *(đòi hỏi số chiều không lớn hơn số mẫu)*", r"Sai: K-means tính khoảng cách Euclid và trung bình cộng bình thường ngay cả khi $d > M$ (vd: phân cụm văn bản TF-IDF chiều cao)."),
            (r"has the smallest value of the objective function when $K = 1$ *(hàm mục tiêu nhỏ nhất khi $K = 1$)*", r"Sai: Ngược hoàn toàn! SSE **lớn nhất** khi $K = 1$ (bằng tổng phương sai toàn tập) và **nhỏ nhất** ($= 0$) khi $K = M$ (mỗi điểm là 1 cụm)."),
            (r"converges to the global optimum if and only if the initial means are chosen as some of the training samples *(hội tụ toàn cục khi và chỉ khi chọn tâm khởi tạo từ các mẫu huấn luyện)*", r"Sai: Chọn tâm khởi tạo là mẫu huấn luyện là bước chuẩn (`L4-5` tr. 10) nhưng vẫn **có thể rơi vào cực tiểu địa phương** (chính là bài toán $A,B,C$ khởi tạo tại $A, B$!)."),
            (r"minimizes the within-cluster variance for a given number of clusters *(cực tiểu hóa phương sai nội cụm với số cụm $K$ cho trước)*", r"Đúng: Hàm mục tiêu của K-means là $\sum_{j=1}^K \sum_{\mathbf{x} \in C_j} \|\mathbf{x} - \mathbf{m}_j\|^2$ — chính là tổng bình phương độ lệch / phương sai nội cụm (*within-cluster variance / WCSS*) với $K$ cố định (`L4-5` tr. 14)."),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Giải che banner trang 13 đề IT3191E 20222 (`#41dbd9`). Khớp slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 14 (hàm lỗi WCSS/within-cluster sum of squares). Ba phương án còn lại đều sai rành mạch về toán học.",
        r"Mục tiêu của K-means là **cực tiểu hóa phương sai nội cụm (within-cluster variance / SSE)** với số cụm $K$ cho trước.",
        r"Loại trừ chắc chắn 3 câu sai: (1) không yêu cầu $d \le M$ (khác điều kiện $A^T A$ khả nghịch của OLS!); (2) khi $K=1$ hàm mục tiêu đạt **cực đại**, không phải cực tiểu; (3) chọn tâm ban đầu từ mẫu huấn luyện không đảm bảo global optimum.",
        (
            ("Thử K = 1 và K = M", r"Khi $K = 1$, SSE là nhỏ nhất hay lớn nhất?"),
            ("Kiểm tra điều kiện 'iff global optimum'", r"Ở bài $A,B,C$, hai tâm khởi tạo $A, B$ đều là mẫu huấn luyện nhưng có đạt global optimum không?"),
            ("Nhìn công thức SSE slide L4-5 tr. 14", r"$\sum_{i=1}^K \sum_{x \in C_i} \|x - m_i\|^2$ đo tổng đại lượng gì trong mỗi cụm?"),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 12, "Q41 (#41dbd9, cont. p.13)"),
            sr_slide("it3190-mat-009", 14, "Within-cluster SSE objective"),
        ],
        ["k-means", "within-cluster-variance", "sse", "it3191e-en"],
        takeaway="K-means tối thiểu hóa WCSS (within-cluster variance) với $K$ cố định; SSE lớn nhất ở $K=1$, bằng $0$ ở $K=M$.",
    ),

    make_q(
        "it3190-q-ck222-041", "it3190-tp-kmeans", "single_choice",
        r"*(IT3191E EN)* You want to cluster $7$ points into $3$ clusters using K-means (Euclidean distance). After the first iteration: $C_1 = \{(0, 6), (6, 0)\}$, $C_2 = \{(2, 2), (4, 4), (6, 6)\}$, and $C_3 = \{(5, 5), (7, 7)\}$. **What are the updated cluster centers?**\n*(Tâm cụm mới của $C_1, C_2, C_3$ là gì?)*",
        [
            (r"$C_1: (3, 3),\ C_2: (4, 4),\ C_3: (6, 6)$", r"Đúng: Trung bình cộng từng tọa độ: $m_1 = (\frac{0+6}{2}, \frac{6+0}{2}) = (3,3)$; $m_2 = (\frac{2+4+6}{3}, \frac{2+4+6}{3}) = (4,4)$; $m_3 = (\frac{5+7}{2}, \frac{5+7}{2}) = (6,6)$."),
            (r"$C_1: (6, 6),\ C_2: (12, 12),\ C_3: (12, 12)$", r"Sai: Đây là **tổng** tọa độ — quên chia cho số lượng điểm $|C_j|$ trong mỗi cụm!"),
            (r"$C_1: (0, 0),\ C_2: (48, 48),\ C_3: (35, 35)$", r"Sai: Đây là **tích** các tọa độ, hoàn toàn sai công thức centroid."),
            (r"$C_1: (3, 3),\ C_2: (6, 6),\ C_3: (12, 12)$", r"Sai: Chia sai cho $C_2$ ($12/2=6$ thay vì $12/3=4$) và quên chia $2$ cho $C_3$."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng chính xác bằng Python (`math-verification.py: kmeans-7pts-3clusters`, `scriptVerified=true`). Căn cứ công thức cập nhật tâm cụm `L4-5` tr. 10, 15.",
        r"Ba tâm cụm mới lần lượt là $m_1 = (3, 3)$, $m_2 = (4, 4)$ và $m_3 = (6, 6)$.",
        r"Trong K-means (Euclid), tâm cụm mới $\mathbf{m}_j = \frac{1}{|C_j|} \sum_{\mathbf{x} \in C_j} \mathbf{x}$ được tính bằng trung bình cộng độc lập trên từng chiều tọa độ.",
        (
            ("Công thức tâm cụm (centroid)", r"$\mathbf{m}_j = \left(\frac{\sum x_1}{|C_j|},\ \frac{\sum x_2}{|C_j|}\right)$."),
            ("Đếm đúng số điểm mỗi cụm", r"$|C_1| = 2$, $|C_2| = 3$, $|C_3| = 2$ — chú ý $C_2$ chia cho $3$, không phải $2$!"),
            ("Tính nhanh C_1, C_2, C_3", r"Tổng tọa độ là $(6,6)$, $(12,12)$, $(12,12)$ — chia lần lượt cho $2, 3, 2$."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 13, "Q42 (#31c916)"),
            sr_slide("it3190-mat-009", 10, "Centroid update step"),
        ],
        ["k-means", "centroid", "hand-calculation", "it3191e-en"],
        calc_steps=[
            r"$C_1 = \{(0,6), (6,0)\},\ |C_1|=2 \implies m_1 = \left(\frac{0+6}{2}, \frac{6+0}{2}\right) = (3, 3)$.",
            r"$C_2 = \{(2,2), (4,4), (6,6)\},\ |C_2|=3 \implies m_2 = \left(\frac{2+4+6}{3}, \frac{2+4+6}{3}\right) = (4, 4)$.",
            r"$C_3 = \{(5,5), (7,7)\},\ |C_3|=2 \implies m_3 = \left(\frac{5+7}{2}, \frac{5+7}{2}\right) = (6, 6)$.",
        ],
        pitfalls=["Quên chia cho $|C_j|$ (ra tổng $(6,6), (12,12), (12,12)$) hoặc chia nhầm $|C_2| = 2$."],
        takeaway="Cập nhật tâm cụm K-means = **trung bình cộng** tọa độ (tổng chia đúng $|C_j|$).",
        script_verified=True,
    ),

    make_q(
        "it3190-q-ck222-045", "it3190-tp-support-confidence", "single_choice",
        r"*(IT3191E EN — **BỊ CẮT CỤT TRONG PDF GỐC**)* Consider a set of $6$ transactions as shown in the table below (`T1:{A,B,E}, T2:{A,B}, T3:{A,B,D}, T4:{A,C}, T5:{C,D}, T6:{A,D,E}`).\n\n> ⚠️ **Cảnh báo nguồn gốc:** File PDF `Học máy - cuối kì 20222.pdf` (`it3190-mat-018`, trang 14) kết thúc **ngay sau bảng 6 giao dịch** — thiếu phần câu hỏi cụ thể và các phương án trả lời của câu 45 (`#352277`). Câu này được gắn **`UNVERIFIED`** và **không chấm điểm tự động** (xem câu luyện tập bổ sung `it3190-q-gen-015` trên chính bảng này).",
        [
            (r"[Đề gốc PDF bị cắt cụt sau bảng giao dịch — không có phương án để chấm tự động]", r"Không chấm điểm tự động: file PDF nguồn dừng ở trang 14 ngay dưới bảng $T_1$–$T_6$, thiếu câu hỏi cụ thể (support/confidence/Apriori)."),
            (r"[Đã xem bảng dữ liệu 6 giao dịch và ghi chú phân tích bên dưới]", r"Không chấm điểm tự động: hệ thống tách câu UNVERIFIED khỏi điểm chính thức theo quy tắc xác minh §05."),
        ],
        [], "UNVERIFIED", "NO_KEY_AVAILABLE",
        r"File PDF nguồn `it3190-mat-018` (`Học máy - cuối kì 20222.pdf`, tr. 14, Open edX `#352277`) bị cắt cụt ngay sau bảng 6 giao dịch `it3190-fig-ck222-p14-01.png`, mất hoàn toàn phần yêu cầu và các lựa chọn. Giữ trung thực `verificationStatus: UNVERIFIED`, `correctOptionIds: []`, KHÔNG bịa phương án gốc, KHÔNG auto-grade.",
        r"Câu 45 (`#352277`) của đề IT3191E 20222 bị cắt cụt sau bảng 6 giao dịch — không chấm điểm tự động.",
        r"Để bạn vẫn ôn tập được từ bảng dữ liệu gốc $6$ giao dịch (`T1..T6`), dưới đây là các `support count` đã kiểm chứng sẵn: `count(A)=5`, `count(B)=3`, `count(D)=3`, `count(C)=2`, `count(E)=2`; cặp `count({A,B})=3` ($\text{sup}=0.50$), `count({A,D})=2`, `count({A,E})=2`, `count({B,D})=1`, `count({B,E})=1`, `count({C,D})=1`, `count({A,C})=1`, `count({D,E})=1`.",
        (
            ("Kiểm tra nguồn PDF", r"Mở `it3190-mat-018` trang 14 để đối chiếu phần bị cắt ngay sau bảng $T_1$–$T_6$."),
            ("Tự luyện đếm support count", r"Đếm số lần xuất hiện của từng item $A, B, C, D, E$ trong $6$ giao dịch."),
            ("Tự luyện tính confidence", r"Thử tính $\text{conf}(A \to B) = \frac{\text{count}(A,B)}{\text{count}(A)} = \frac{3}{5} = 0.60$ và $\text{conf}(B \to A) = \frac{3}{3} = 1.00$."),
        ),
        "UNCLASSIFIED", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-018", 14, "Q45 (#352277, truncated)"),
            sr_slide("it3190-mat-006", 10, "Support & Confidence"),
        ],
        ["association-rules", "truncated-source", "unverified", "it3191e-en"],
        disable_shuffle=True,
        figures=[FIG_TX6_CK222],
        table_data=TABLE_TX6,
        shared_ctx="it3190-ctx-tx6-apriori",
        takeaway="Các câu bị cắt cụt / thiếu dữ kiện được gắn UNVERIFIED và loại khỏi điểm trừ chính thức.",
    ),
])

# ===========================================================================
# BATCH 5A: CK 20242 (it3190-mat-019) — 8 unique NEW canonical Qs
# (30 duplicates reused from 20211/20212/20221 + it3190-q-ck242-028 in Batch 4A = 39 total!)
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-ck242-002", "it3190-tp-classification-metrics", "single_choice",
        r"Độ chính xác phân loại (**Classification accuracy**) là gì?",
        [
            (r"Độ đo để đo đạc chất lượng của một mô hình phân loại đối với tập huấn luyện", r"Sai: Quá hẹp — Accuracy có thể đo trên bất kỳ tập dữ liệu có nhãn nào (đặc biệt là tập validation/kiểm thử để đánh giá tổng quát hóa, `L6` tr. 22)."),
            (r"Một nhiệm vụ gán nhãn lớp cho một tập dữ liệu", r"Sai: Đó là định nghĩa của bài toán **phân loại (classification)**, không phải *độ chính xác*."),
            (r"Độ đo để đo đạc chất lượng của một mô hình phân loại", r"Đúng: Slide `L6` tr. 20, 22 định nghĩa Accuracy là tiêu chí đánh giá (evaluation metric) cơ bản bằng tỷ lệ ví dụ được phân loại đúng $\frac{TP+TN}{N}$."),
            (r"Một phép chia nhỏ một tập dữ liệu vào một tập các lớp", r"Sai: Mô tả bài toán phân lớp/phân hoạch, không phải độ đo chất lượng."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 20, 22 (Các tiêu chí đánh giá: Tính chính xác Accuracy cho bài toán phân loại). Lặp lại ở GK 20261 Q18.",
        r"Classification accuracy là **độ đo đánh giá chất lượng** của một mô hình phân loại (tỷ lệ dự đoán đúng trên tổng số mẫu).",
        r"Đừng nhầm với phương án chỉ giới hạn *'đối với tập huấn luyện'* — trong thực hành đánh giá mô hình, ta quan tâm Accuracy trên tập kiểm thử (unseen test set) hơn nhiều.",
        (
            ("Phân biệt 'bài toán' vs 'độ đo'", r"Accuracy là nhiệm vụ hay là một thước đo (metric)?"),
            ("Kiểm tra phạm vi tập dữ liệu", r"Accuracy có chỉ dùng trên *tập huấn luyện* không, hay dùng cho cả validation và test?"),
            ("Chọn định nghĩa tổng quát đúng", r"Loại câu bó hẹp 'đối với tập huấn luyện'."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 1, "Q2 (#864715, cont. p.2)"),
            sr_exam("it3190-mat-020", 7, "Câu 18"),
            sr_slide("it3190-mat-010", 22, "Accuracy metric"),
        ],
        ["metrics", "accuracy", "multi-exam"],
        takeaway="Accuracy là độ đo tỷ lệ phân loại đúng (trên tập train, val hoặc test — lưu ý tránh dùng trên dữ liệu lệch lớp nặng).",
    ),

    make_q(
        "it3190-q-ck242-009", "it3190-tp-data-cleaning", "single_choice",
        r"Chuẩn hóa dữ liệu (**Normalization**) là quá trình gì?",
        [
            (r"Biến đổi dữ liệu từ một không gian vector này sang không gian vector khác", r"Sai: Đó là ánh xạ đặc trưng / giảm chiều (như $\phi(\mathbf{x})$ trong SVM phi tuyến, `L11` tr. 39)."),
            (r"Biến đổi dữ liệu để chuyển vào trong một khoảng phổ biến (chung)", r"Đúng: Slide `L2` tr. 15 và `L7` tr. 17–18 định nghĩa normalization là co giãn miền giá trị các thuộc tính số về một khoảng chung (như $[0, 1]$ hoặc $[-1, 1]$)."),
            (r"Thay thế giá trị khuyết (missing values)", r"Sai: Đó là điền dữ liệu thiếu (imputation) thuộc bước làm sạch (`L2` tr. 11)."),
            (r"Xóa ngoại lai (outliers)", r"Sai: Đó là làm sạch nhiễu/ngoại lai (`L2` tr. 12)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 15 (Chuẩn hóa/normalization phạm vi dữ liệu) và `L7` tr. 17–18. Lặp lại bản EN ở IT3191E CK 20222 Q9 (`#e22c51`).",
        r"Chuẩn hóa (Normalization) biến đổi dữ liệu số về cùng một **khoảng giá trị chung** (ví dụ $[0, 1]$).",
        r"Normalization nằm trong bước chuyển đổi dữ liệu (`L2` tr. 7, 15), đặc biệt quan trọng cho các thuật toán dựa trên khoảng cách (k-NN, K-means) hoặc gradient (MLP) và regularization (Ridge/LASSO/SVM).",
        (
            ("Nhớ công thức min-max", r"$x' = \frac{x - \min}{\max - \min}$ đưa mọi $x$ về đoạn nào?"),
            ("Loại 2 thao tác làm sạch", r"Thay giá trị thiếu và xóa ngoại lai thuộc bước *làm sạch*, không phải chuẩn hóa."),
            ("Khớp định nghĩa EN/VI", r"*Transforming the data to fall within a common range*."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 4, "Q9 (#0bc6d1)"),
            sr_exam("it3190-mat-018", 3, "Q9 (#e22c51)"),
            sr_slide("it3190-mat-007", 15, "Data normalization"),
        ],
        ["preprocessing", "normalization", "multi-exam"],
        takeaway="Normalization co giãn các thuộc tính về cùng miền giá trị chung (vd: $[0,1]$ hoặc mean $0$, std $1$).",
    ),

    make_q(
        "it3190-q-ck242-015", "it3190-tp-distance-scaling", "single_choice",
        r"Giá trị trả về của hàm khoảng cách **Euclidean** giữa $2$ điểm dữ liệu $X(1, 7)$ và $Y(4, 3)$ là bao nhiêu?",
        [
            (r"$9$", r"Sai: Nhầm phép tính; $(4-1)^2 = 9$ mới chỉ là bình phương hiệu tọa độ thứ nhất."),
            (r"$7$", r"Sai: $7 = |4-1| + |3-7| = 3 + 4$ là khoảng cách **Manhattan ($L_1$)**, KHÔNG phải Euclidean ($L_2$)!"),
            (r"$1$", r"Sai: $1 = |3 - 4|$ không phải khoảng cách Euclid."),
            (r"$3$", r"Sai: $3 = |4 - 1|$ chỉ là hiệu theo trục $x_1$."),
            (r"$5$", r"Đúng: $d_2(X, Y) = \sqrt{(4-1)^2 + (3-7)^2} = \sqrt{3^2 + (-4)^2} = \sqrt{9 + 16} = \sqrt{25} = 5$ (bộ ba Pytago $3$-$4$-$5$)."),
        ],
        [4], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng bằng Python (`math-verification.py: euclidean-1-7-to-4-3`, `scriptVerified=true`). Lặp lại ở IT3191E CK 20222 Q22 (`#ca8430`).",
        r"Khoảng cách Euclidean giữa $X(1, 7)$ và $Y(4, 3)$ bằng **$5$**.",
        r"Áp dụng công thức $d_2(X, Y) = \sqrt{(x_1 - y_1)^2 + (x_2 - y_2)^2}$ với bộ ba Pytago quen thuộc $(3, 4, 5)$. Cẩn thận đừng chọn nhầm $7$ (khoảng cách Manhattan $|3| + |-4| = 7$)!",
        (
            ("Nhớ công thức Euclid", r"$d_2(X, Y) = \sqrt{(x_1 - y_1)^2 + (x_2 - y_2)^2}$."),
            ("Tính hiệu từng chiều", r"$\Delta x = 4 - 1 = 3$ và $\Delta y = 3 - 7 = -4$."),
            ("Bộ ba Pytago", r"$\sqrt{3^2 + 4^2} = \sqrt{25} = ?$ (Chú ý $3+4=7$ là Manhattan!)."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 5, "Q15 (#aad623)"),
            sr_exam("it3190-mat-018", 7, "Q22 (#ca8430)"),
            sr_slide("it3190-mat-011", 15, "Euclidean distance"),
        ],
        ["knn", "euclidean", "distance", "hand-calculation", "multi-exam"],
        calc_steps=[
            r"$\Delta x_1 = 4 - 1 = 3 \implies (\Delta x_1)^2 = 9$.",
            r"$\Delta x_2 = 3 - 7 = -4 \implies (\Delta x_2)^2 = 16$.",
            r"$d_2(X, Y) = \sqrt{9 + 16} = \sqrt{25} = 5$.",
        ],
        pitfalls=["Chọn nhầm $7$ (tính bằng công thức Manhattan $|4-1|+|3-7|=7$)."],
        takeaway="Euclid ($L_2$) lấy căn tổng bình phương ($=5$); Manhattan ($L_1$) lấy tổng trị tuyệt đối ($=7$).",
        script_verified=True,
    ),

    make_q(
        "it3190-q-ck242-018", "it3190-tp-data-cleaning", "multiple_choice",
        r"Những cách nào sau đây được xem là giải pháp xử lý **khuyết dữ liệu (missing values)**?",
        [
            (r"Điền thủ công những ô thiếu dữ liệu", r"Đúng: Slide `L2` tr. 11 liệt kê trực tiếp *'Điền lại giá trị bằng tay'* (khả thi khi dữ liệu nhỏ/thiếu ít)."),
            (r"Sử dụng giá trị trung bình (mean) hoặc trung vị (median) cho các điểm thuộc cùng lớp", r"Đúng: Slide `L2` tr. 11 liệt kê gán giá trị trung bình (hoặc trung bình/trung vị theo cùng nhãn lớp — ít sai lệch hơn dùng trung bình toàn tập)."),
            (r"Chuẩn hóa dữ liệu (Normalization)", r"Sai: Normalization chỉ co giãn thang đo các giá trị **đã có**, thuộc bước chuyển đổi (`L2` tr. 15) và không điền được ô bị khuyết."),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L2-preprocess.pdf` (`it3190-mat-007`) tr. 11 (6 cách điền giá trị bị mất: bỏ bản ghi, điền bằng tay, gán hằng số/nhãn đặc biệt, gán trung bình, gán trung bình cùng lớp, dự đoán bằng mô hình). Đã xác minh `#689d83` là câu checkbox (`MULTI`, 2 ô chọn).",
        r"**Điền thủ công** và **điền bằng mean/median cùng lớp** đều là giải pháp xử lý missing values; Normalization thì không.",
        r"Ngoài 2 cách trên, slide `L2` tr. 11 còn nêu: bỏ mẫu thiếu, gán giá trị/nhãn đặc biệt (`Unknown`), dùng trung bình toàn cục, hoặc dùng giá trị có xác suất cao nhất (suy luận bằng hồi quy/cây quyết định/Bayes).",
        (
            ("Nhớ slide L2 tr. 11", r"Các cách điền ô bị thiếu thuộc Bước 1 của *Làm sạch dữ liệu*."),
            ("Kiểm tra Normalization", r"Nếu ô `Tuổi` đang là `NaN` (rỗng), công thức $\frac{x-\min}{\max-\min}$ có điền được giá trị cho `NaN` không?"),
            ("Chọn đủ 2 đáp án", r"Cả điền tay lẫn điền theo mean/median cùng lớp đều hợp lệ."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 6, "Q18 (#689d83)"),
            sr_slide("it3190-mat-007", 11, "Handling missing values"),
        ],
        ["preprocessing", "missing-values", "imputation"],
        takeaway="Xử lý missing values: bỏ mẫu, điền tay, hằng số toàn cục, mean/median/mode (toàn tập hoặc cùng lớp), hoặc dự đoán.",
    ),

    make_q(
        "it3190-q-ck242-021", "it3190-tp-knn-algorithm", "single_choice",
        r"Cho hai phát biểu về giải thuật học láng giềng gần nhất (k-NN):\n1. Nếu số lượng các láng giềng gần nhất ($k$) là rất lớn, k-NN rất dễ đưa các ví dụ có nhãn lớp khác nhau vào trong tập láng giềng gần nhất.\n2. Nếu số lượng các láng giềng gần nhất ($k$) là rất nhỏ, k-NN rất dễ mắc lỗi dự đoán vì các ví dụ nhiễu (lỗi).\n\nNhững phát biểu nào là **đúng**?",
        [
            (r"Chỉ 2", r"Sai: Phát biểu 1 cũng đúng — khi $k$ lớn, bán kính lân cận mở rộng vượt ranh giới lớp nên kéo cả điểm lớp khác vào."),
            (r"Chỉ 1", r"Sai: Phát biểu 2 cũng đúng — ví dụ $k=1$ chỉ nhìn đúng $1$ điểm gần nhất, nếu điểm đó bị gán nhãn nhiễu thì dự đoán sai ngay!"),
            (r"Cả 1 và 2", r"Đúng: Hai phát biểu tóm gọn chính xác sự đánh đổi khi chọn $k$ trong k-NN (`L7` tr. 13): $k$ rất lớn $\to$ bao trùm lớp khác (underfitting), $k$ rất nhỏ $\to$ nhạy cảm nhiễu (overfitting)."),
            (r"Không phải 1, cũng không phải 2", r"Sai: Cả hai phát biểu đều đúng."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 13 ('k-NN: một hay nhiều láng giềng?'). Lặp lại ở IT3191E CK 20222 Q23 (`#bc8473`) và GK 20261 Q3.",
        r"**Cả 1 và 2** đều đúng — mô tả sự đánh đổi bias–variance khi chọn $k$ trong k-NN.",
        r"Do đó $k$ tối ưu thường được chọn bằng Cross-validation (`L6` tr. 13, 17): không quá nhỏ (tránh nhiễu/overfit) và không quá lớn (tránh lấn sang lớp khác/underfit); với phân lớp nhị phân thường ưu tiên $k$ **lẻ** để tránh hòa phiếu.",
        (
            ("Kiểm tra phát biểu 1", r"Nếu $k$ lớn hơn cả số mẫu của một cụm nhỏ, vùng $k$ láng giềng bắt buộc phải lấy thêm điểm của lớp nào?"),
            ("Kiểm tra phát biểu 2", r"Với $k = 1$, nếu ngay cạnh $\mathbf{z}$ có một điểm bị nhiễu nhãn thì $\mathbf{z}$ nhận nhãn gì?"),
            ("Kết hợp cả hai", r"Cả hai cực đoan ($k$ quá nhỏ và $k$ quá lớn) đều có nhược điểm riêng."),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 7, "Q21 (#4e47d2)"),
            sr_exam("it3190-mat-018", 7, "Q23 (#bc8473)"),
            sr_exam("it3190-mat-020", 2, "Câu 3"),
            sr_slide("it3190-mat-011", 13, "One vs many neighbors"),
        ],
        ["knn", "hyperparameter-k", "noise", "multi-exam"],
        disable_shuffle=True,
        takeaway="k-NN: $k$ quá nhỏ $\\to$ nhạy nhiễu; $k$ quá lớn $\\to$ lấn lớp khác $\\to$ chọn $k$ qua validation/CV.",
    ),

    make_q(
        "it3190-q-ck242-022", "it3190-tp-ml-overview", "multiple_choice",
        r"Quá khớp (**Overfitting**) có thể do những nguyên nhân nào sau đây?",
        [
            (r"Nhiễu trong dữ liệu (tập huấn luyện)", r"Đúng: Slide `L1` tr. 33 liệt kê trực tiếp *'Lỗi (nhiễu) trong tập huấn luyện'* — mô hình cố khớp cả điểm nhiễu."),
            (r"Mô hình đang dùng quá phức tạp", r"Đúng: Slide `L1` tr. 33 liệt kê trực tiếp *'Hàm $h$ quá phức tạp'* (quá nhiều tham số so với dữ liệu)."),
            (r"Lựa chọn mô hình (model selection) không phù hợp", r"Đúng: Chọn họ mô hình quá phức tạp hoặc siêu tham số điều chuẩn không hợp lý (vd: $\lambda$ quá nhỏ, $C$ quá lớn, cây quá sâu) trực tiếp dẫn đến overfitting."),
            (r"Một lỗi nào đó trong quá trình huấn luyện", r"Sai: Lỗi lập trình/tối ưu thường ngăn mô hình học (lỗi train cao), không phải định nghĩa nguyên nhân bản chất của overfitting."),
            (r"Độ phức tạp của bài toán học", r"Sai: Bài toán phức tạp trong khi mô hình đơn giản thường gây **underfitting**, không tự gây overfitting nếu dữ liệu đủ và điều chuẩn tốt."),
        ],
        [0, 1, 2], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: hai nguyên nhân đầu ('Nhiễu trong dữ liệu' và 'Mô hình quá phức tạp') khớp nguyên văn `L1-introduction.pdf` (`it3190-mat-002`) tr. 33 (nguyên nhân thứ 3 trong slide là 'số lượng ví dụ học quá ít'). Phương án 'Lựa chọn mô hình không phù hợp' khớp `CHK=3` (3 ô chọn) trong `ck-20242` `#e7f735` và hợp lý về mặt hyperparameter/model selection (`L6` tr. 17), tuy không viết nguyên văn từng chữ trên `L1` tr. 33.",
        r"Overfitting có thể do **nhiễu trong dữ liệu**, **mô hình quá phức tạp**, và **lựa chọn mô hình/siêu tham số không phù hợp** (ngoài ra còn do tập học quá nhỏ).",
        r"Slide `L1` tr. 33 nêu 3 nguyên nhân kinh điển của overfitting: (1) hàm $h$ quá phức tạp; (2) lỗi/nhiễu trong tập huấn luyện; (3) số lượng ví dụ huấn luyện quá nhỏ. Việc chọn sai siêu tham số điều chuẩn (model selection không phù hợp) rơi trực tiếp vào nguyên nhân (1).",
        (
            ("Nhớ 3 nguyên nhân ở slide L1 tr. 33", r"Hàm $h$ quá phức tạp, nhiễu trong tập học, và số lượng mẫu học quá ít."),
            ("Liên hệ model selection", r"Chọn siêu tham số $\lambda = 0$ hoặc $k = 1$ (lựa chọn mô hình không phù hợp) có thể dẫn tới gì?"),
            ("Loại 'độ phức tạp của bài toán'", r"Nếu bài toán thật rất phức tạp còn mô hình đơn giản thì gây underfitting chứ không phải overfitting."),
        ),
        "STANDARD", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 8, "Q22 (#e7f735)"),
            sr_slide("it3190-mat-002", 33, "Causes of overfitting"),
        ],
        ["overfitting", "noise", "model-complexity"],
        takeaway="3 nguyên nhân gốc của overfitting (`L1` tr. 33): mô hình quá phức tạp, nhiễu dữ liệu, và thiếu dữ liệu huấn luyện.",
    ),

    make_q(
        "it3190-q-ck242-027", "it3190-tp-knn-algorithm", "single_choice",
        r"Phát biểu nào sau đây là **đúng** về giải thuật học láng giềng gần nhất (k-NN)?",
        [
            (r"k-NN học một mô hình (tường minh) để đưa ra dự đoán cho các ví dụ mới.", r"Sai: k-NN là phương pháp *phi tham số / học dựa trên ví dụ (instance-based, lazy learning)* — nó **không** xây dựng mô hình tham số tường minh mà chỉ lưu tập huấn luyện (`L7` tr. 8, 21)."),
            (r"k-NN học nhiều mô hình để đưa ra dự đoán cho các ví dụ mới.", r"Sai: Học nhiều mô hình là phương pháp tổ hợp (ensemble như Random Forest), không phải k-NN."),
            (r"Độ phức tạp tính toán của k-NN không phụ thuộc vào số lượng các ví dụ học.", r"Sai: Khi dự đoán cho một mẫu mới $\mathbf{z}$, k-NN phải tính khoảng cách tới tất cả $M$ mẫu trong $D$ $\Rightarrow$ phụ thuộc trực tiếp vào $M$ ($O(Md)$)."),
            (r"Độ phức tạp tính toán của k-NN phụ thuộc vào số lượng các ví dụ học.", r"Đúng: Cả độ phức tạp bộ nhớ ($O(Md)$) lẫn thời gian dự đoán ($O(Md)$ hoặc $O(M\log k)$) đều tăng theo số lượng ví dụ học $M$ (`L7` tr. 8, 21)."),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 8 & 21: k-NN không học mô hình tường minh (chỉ lưu tập dữ liệu) và khi dự đoán tính khoảng cách tới mọi mẫu trong $D$ nên độ phức tạp phụ thuộc trực tiếp vào số lượng ví dụ học $M$. (Lưu ý: đề Open edX `ck-20242` `#02078d` dùng widget checkbox nhưng chỉ có duy nhất 1 phát biểu đúng nên chuẩn hóa `single_choice`).",
        r"Độ phức tạp tính toán của k-NN **phụ thuộc vào số lượng các ví dụ học $M$**; k-NN không học mô hình tường minh.",
        r"Đừng để dạng ô checkbox (`multiple_choice`) đánh lừa: hai câu đầu đều sai vì k-NN là *lazy / instance-based learning* (chỉ lưu mẫu, không xây mô hình), câu 3 và 4 mâu thuẫn nhau nên chỉ có duy nhất câu 4 đúng.",
        (
            ("Tìm cặp mệnh đề phủ định", r"So sánh hai câu về *'độ phức tạp tính toán có phụ thuộc số ví dụ học không'*."),
            ("k-NN có tạo ra mô hình w* không?", r"Khi train k-NN, ta chỉ làm đúng 1 việc là lưu tập dữ liệu `D`."),
            ("Chú ý bẫy checkbox", r"Câu hỏi Open edX dạng checkbox vẫn có thể chỉ có **1** đáp án đúng!"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 9, "Q27 (#02078d)"),
            sr_slide("it3190-mat-011", 21, "k-NN pros and cons"),
        ],
        ["knn", "complexity", "lazy-learning"],
        takeaway="k-NN là *memory-based / non-parametric*: không xây mô hình tham số, độ phức tạp tăng theo $M$.",
    ),

    make_q(
        "it3190-q-ck242-032", "it3190-tp-ml-overview", "multiple_choice",
        r"Một hệ thống học máy (máy học) có thể làm những gì?",
        [
            (r"Học từ một tập dữ liệu cho trước và sau đó tạo ra các phán đoán cho dữ liệu trong tương lai", r"Đúng: Khớp trực tiếp slide `L1` tr. 11, 16, 20–21."),
            (r"Học một hàm có thể ánh xạ từ đầu vào tới đầu ra ($f: \mathbf{x} \mapsto y$)", r"Đúng: Slide `L1` tr. 20 (*Máy học gì?*) viết nguyên văn: *'Học một ánh xạ (hàm) $f: x \mapsto y$'*, với $x$ là quan sát và $y$ là phán đoán."),
            (r"Học mà không cần dữ liệu", r"Sai: Slide `L1` tr. 11, 21 nhấn mạnh ML bắt buộc cần dữ liệu (kinh nghiệm $E$ trong định nghĩa Mitchell)."),
            (r"Phán đoán mà không cần học từ dữ liệu", r"Sai: Trái với bản chất của học máy (không có dữ liệu/kinh nghiệm thì chỉ là luật lập trình cứng, không phải ML)."),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 16, 20 ('Học một ánh xạ (hàm) f: x -> y'), tr. 21–22 (cần tập dữ liệu huấn luyện để tạo phán đoán tương lai). Xác minh `#f73` là checkbox (`MULTI`, 2 ô chọn).",
        r"Máy học có thể **học từ dữ liệu để dự đoán tương lai** và **học hàm ánh xạ $f: \mathbf{x} \mapsto y$** (không thể học mà thiếu dữ liệu).",
        r"Cả hai phương án cuối đều phủ nhận vai trò bắt buộc của dữ liệu (kinh nghiệm) trong định nghĩa của Tom Mitchell (`L1` tr. 16–17) nên bị loại ngay.",
        (
            ("Nhớ 3 yếu tố Mitchell (T, P, E)", r"Cải thiện hiệu năng $P$ ở tác vụ $T$ thông qua **kinh nghiệm $E$ (dữ liệu)**."),
            ("Nhớ slide L1 tr. 20 ('Máy học gì?')", r"Ký hiệu $f: x \mapsto y$ biểu diễn điều gì?"),
            ("Loại 2 câu thiếu dữ liệu", r"Học máy có hoạt động mà *không cần dữ liệu* không?"),
        ),
        "FOUNDATION", "ORIGINAL_FINAL_EXAM",
        [
            sr_exam("it3190-mat-019", 11, "Q32 (#f73)"),
            sr_slide("it3190-mat-002", 20, "What does a machine learn?"),
        ],
        ["ml-overview", "definition"],
        takeaway="Cốt lõi ML: học hàm ánh xạ $f: \\mathbf{x} \\mapsto y$ từ **dữ liệu** để tổng quát hóa cho tương lai.",
    ),
])

# ===========================================================================
# BATCH 5B: GK 20261 (it3190-mat-020) — Supplementary Practice Pool (19 Qs)
# NOTE: NOT a standalone midterm exam! Labeled ORIGINAL_OTHER_SOURCE (15 MCQs)
#       and ADAPTED_SOURCE (4 fill-in math Qs adapted to 4-option MCQs).
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-gk261-002", "it3190-tp-ols-regression", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Cho tập huấn luyện $D = \{(1, -2);\, (1.02, -0.17);\, (3, 1.61);\, (-2.5, -2);\, (1.44, 0.1);\, (5, 3.36)\}$. Sau khi dùng phương pháp bình phương tối thiểu (**OLS**) để huấn luyện mô hình $f(x) = w_0 + w_1 x$, nghiệm tối ưu $(w_0^*, w_1^*)$ nằm trong khoảng nào?",
        [
            (r"$w_0 \in [3, 4.5];\ w_1 \in [1, 2]$", r"Sai: Khi $x=0$, đường thẳng đi qua gần $-1$ (nhìn điểm $(1,-2)$ và $(1.44, 0.1)$), không thể $w_0 \ge 3$."),
            (r"$w_0 \in [0.4, 0.6];\ w_1 \in [0.6, 0.7]$", r"Sai: $w_0^* \approx -0.9709 < 0$ (âm, không dương)."),
            (r"$w_0 \in [-0.7, -0.65];\ w_1 \in [0.69, 0.75]$", r"Sai: Nghiệm chính xác là $w_0^* \approx -0.9709 \notin [-0.7, -0.65]$ và $w_1^* \approx 0.7506 \notin [0.69, 0.75]$."),
            (r"$w_0 \in [-1, -0.5];\ w_1 \in [0.7, 0.8]$", r"Đúng: Tính chính xác OLS cho $w_0^* \approx -0.9709 \in [-1, -0.5]$ và $w_1^* \approx 0.7506 \in [0.7, 0.8]$ ($\text{RSS} \approx 2.3875$)."),
            (r"$w_0 \in [-1, -0.7];\ w_1 \in [-1, 0]$", r"Sai: Khi $x$ tăng từ $-2.5$ lên $5$, $y$ tăng từ $-2$ lên $3.36 \implies w_1 > 0$ (tương quan thuận)."),
        ],
        [3], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Kiểm chứng chính xác bằng Python (`math-verification.py: gk261-q2-ols-6pts`, `scriptVerified=true`): $w_0^* = -0.970922$, $w_1^* = 0.750583$, $\text{RSS} = 2.387502$. Nguồn bổ trợ GK 20261 Q2 (không thuộc đề cuối kỳ).",
        r"Nghiệm OLS là $w_0^* \approx -0.971$ và $w_1^* \approx 0.751$, thuộc khoảng $w_0 \in [-1, -0.5];\ w_1 \in [0.7, 0.8]$.",
        r"Giải hệ phương trình chuẩn (normal equations) $A^T A \mathbf{w} = A^T \mathbf{y}$ cho $M = 6$: $w_1^* = \frac{M\sum x_i y_i - (\sum x_i)(\sum y_i)}{M\sum x_i^2 - (\sum x_i)^2}$ và $w_0^* = \bar{y} - w_1^* \bar{x}$.",
        (
            ("Loại nhanh theo dấu", r"Khi $x$ tăng ($-2.5 \to 5$), $y$ tăng ($-2 \to 3.36$) nên $w_1 > 0$. Ước lượng độ dốc thô $\frac{3.36 - (-2)}{5 - (-2.5)} \approx 0.71$."),
            ("Tính tổng cơ bản", r"$\sum x_i = 8.96$, $\sum y_i = 0.90$, $\bar{x} \approx 1.4933$, $\bar{y} = 0.15$."),
            ("Suy ra w_0 từ (x_bar, y_bar)", r"Đường OLS luôn đi qua $(\bar{x}, \bar{y})$: $w_0^* = 0.15 - 0.7506 \times 1.4933 \approx -0.971$!"),
        ),
        "STANDARD", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 1, "Câu 2"),
            sr_slide("it3190-mat-008", 11, "OLS closed-form formula"),
        ],
        ["ols", "linear-regression", "hand-calculation", "midterm-supplementary"],
        calc_steps=[
            r"$M = 6$;\quad $\sum x_i = 8.96$ ($\bar{x} \approx 1.4933$);\quad $\sum y_i = 0.90$ ($\bar{y} = 0.15$).",
            r"$\sum x_i^2 = 1 + 1.0404 + 9 + 6.25 + 2.0736 + 25 = 44.364$.",
            r"$\sum x_i y_i = -2 - 0.1734 + 4.83 + 5 + 0.144 + 16.8 = 24.6006$.",
            r"$w_1^* = \frac{6(24.6006) - 8.96(0.90)}{6(44.364) - 8.96^2} = \frac{139.5396}{185.9024} \approx 0.7506$.",
            r"$w_0^* = \bar{y} - w_1^* \bar{x} = 0.15 - 0.7506(1.4933) \approx -0.9709$.",
        ],
        takeaway="Mẹo thi nhanh OLS 1 biến: đường hồi quy **luôn đi qua $(\\bar{x}, \\bar{y})$** $\\implies w_0^* = \\bar{y} - w_1^* \\bar{x}$.",
        script_verified=True,
    ),

    make_q(
        "it3190-q-gk261-004", "it3190-tp-pruning-random-forest", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Đâu là **lý do chính** đối với việc sử dụng Rừng ngẫu nhiên (**Random Forest**) để thay cho một Cây quyết định đơn lẻ?",
        [
            (r"Để ngăn chặn overfitting (giảm phương sai)", r"Đúng: Một cây quyết định sâu rất dễ quá khớp (high variance). Random Forest dùng Bagging + chọn ngẫu nhiên tập con thuộc tính rồi lấy trung bình/bỏ phiếu để giảm phương sai và ngăn chặn overfitting (`L8` tr. 37–39)."),
            (r"Để giảm thời gian suy diễn", r"Sai: Suy diễn trên $K$ cây chậm hơn gấp $K$ lần so với $1$ cây đơn lẻ."),
            (r"Để ngăn chặn underfitting", r"Sai: Random Forest giảm *variance* (overfitting), không nhằm giảm *bias* (vốn từng cây không cắt tỉa đã có bias thấp)."),
            (r"Để giảm chi phí tính toán", r"Sai: Huấn luyện và lưu trữ $K$ cây tốn nhiều CPU và RAM hơn $1$ cây."),
            (r"Không phải các lựa chọn khác", r"Sai: Đã có đáp án đúng là ngăn chặn overfitting."),
            (r"Để ngăn chặn cả underfitting và overfitting", r"Sai: Mục đích chính của Bagging/RF là giảm variance (overfitting), không giải quyết underfitting."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 37–39. Nguồn bổ trợ GK 20261 Q4.",
        r"Lý do chính dùng Random Forest thay cho 1 Decision Tree là **ngăn chặn overfitting** (giảm phương sai qua Bagging và ngẫu nhiên hóa thuộc tính).",
        r"Đánh đổi của Random Forest là **tăng** chi phí tính toán, **tăng** thời gian suy diễn và **giảm** khả năng diễn giải so với $1$ cây, để đổi lấy độ chính xác kiểm thử cao hơn hẳn nhờ chống overfitting.",
        (
            ("Nhược điểm lớn nhất của 1 cây sâu", r"Một cây quyết định phát triển đầy đủ hay mắc bệnh gì (`L8` tr. 26)?"),
            ("Chi phí chạy K cây vs 1 cây", r"Chạy $100$ cây có nhanh hơn hay rẻ hơn $1$ cây không?"),
            ("Tác dụng của lấy trung bình (Bagging)", r"Trung bình hóa nhiều biến độc lập có phương sai $\sigma^2$ thì phương sai giảm thành $\sigma^2/K$."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 2, "Câu 4"),
            sr_slide("it3190-mat-012", 39, "Random Forest Bagging"),
        ],
        ["random-forest", "decision-tree", "overfitting", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Random Forest đánh đổi tốc độ & tính dễ hiểu để **giảm variance / chống overfitting** của cây đơn lẻ.",
    ),

    make_q(
        "it3190-q-gk261-006", "it3190-tp-ridge-lasso", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Sau khi huấn luyện một hàm hồi quy tuyến tính bằng **LASSO** ($L_1$), ta thu được một hệ số $w_j = 0$. Phát biểu nào sau đây **KHÔNG hợp lý**?",
        [
            (r"Thuộc tính thứ $j$ sẽ tạo giá trị $0$ khi nhân với trọng số tương ứng trong hàm dự đoán $w_j x_j$", r"Hợp lý (không chọn): Hiển nhiên $0 \cdot x_j = 0$, nên thuộc tính $j$ không đóng góp vào dự đoán của mô hình."),
            (r"Thuộc tính thứ $j$ độc lập thống kê với biến đầu ra $y$", r"KHÔNG hợp lý (chọn): $w_j = 0$ trong LASSO **không** suy ra $x_j$ độc lập với $y$! Có thể (1) $x_j$ tương quan mạnh với thuộc tính khác $x_k$ (đa cộng tuyến — LASSO giữ $x_k$ và ép $w_j = 0$), (2) quan hệ giữa $x_j$ và $y$ là *phi tuyến*, hoặc (3) $\lambda$ chọn quá lớn!"),
            (r"Thuộc tính thứ $j$ có thể dư thừa (hoặc ít quan trọng) trong bài toán hồi quy", r"Hợp lý (không chọn): Slide `L3` tr. 22–23 ghi cẩn trọng *'Chúng **có thể** không quan trọng'* — dùng từ 'có thể' rất chuẩn xác."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 22–23 ('Một số trọng số là 0 -> Chúng có thể không quan trọng'). Về toán học, $w_j=0$ trong LASSO chỉ suy ra $x_j$ bị loại khỏi tổ hợp tuyến tính tối ưu (vd: do đa cộng tuyến $x_j = x_k$, quan hệ phi tuyến $y = x_j^2$, hay $\lambda$ lớn), KHÔNG suy ra độc lập thống kê $x_j \perp y$!",
        r"Không thể kết luận $x_j$ **độc lập thống kê** với $y$ chỉ vì LASSO cho $w_j = 0$.",
        r"Phản ví dụ đơn giản: giả sử $y = 2x_1$ và $x_2 = x_1$ (hai cột giống hệt nhau!). LASSO hoàn toàn có thể trả về $w_1 = 2, w_2 = 0$ (vì $x_2$ *dư thừa*), dù $x_2$ phụ thuộc hoàn toàn vào $y$ ($r = 1$)! Ngoài ra với $y = x^2$ đối xứng quanh $0$, hệ số tuyến tính $w_1 = 0$ dù $y$ là hàm xác định của $x$.",
        (
            ("Chú ý từ 'có thể' vs khẳng định tuyệt đối", r"Slide `L3` tr. 23 viết *'có thể không quan trọng'*, không bao giờ viết *'độc lập với $y$'*."),
            ("Thử phản ví dụ 2 cột giống hệt", r"Nếu `chiều_cao_cm` và `chiều_cao_m` cùng ở trong dữ liệu, LASSO ép 1 trọng số về $0$ — cột đó có độc lập với $y$ không?"),
            ("Thử phản ví dụ phi tuyến", r"Nếu $y = x^2$ trên $[-1, 1]$, hồi quy tuyến tính cho $w_1 = 0$ nhưng $y$ có độc lập với $x$ không?"),
        ),
        "STANDARD", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 3, "Câu 6"),
            sr_slide("it3190-mat-008", 22, "LASSO sparsity"),
            sr_slide("it3190-mat-008", 23, "Prostate dataset zero weights"),
        ],
        ["lasso", "feature-selection", "multicollinearity", "midterm-supplementary"],
        takeaway=r"LASSO cho $w_j = 0 \implies x_j$ *có thể* dư thừa/kém quan trọng, **KHÔNG** suy ra $x_j$ độc lập với $y$.",
    ),

    make_q(
        "it3190-q-gk261-012", "it3190-tp-pruning-random-forest", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Cho các khẳng định về **Random Forest** và **Cây quyết định**:\n1. Cả $2$ phương pháp có thể được sử dụng cho nhiệm vụ phân loại.\n2. Random Forest dùng cho phân loại, còn cây quyết định dùng cho hồi quy.\n3. Random Forest dùng cho hồi quy, còn cây quyết định dùng cho phân loại.\n4. Cả $2$ phương pháp có thể được sử dụng cho nhiệm vụ hồi quy.\n\nKhẳng định nào là **ĐÚNG**?",
        [
            (r"3 và 4 cùng sai", r"Sai: Mệnh đề 4 ĐÚNG — cả hai đều dùng được cho hồi quy (`L8` tr. 36–37)."),
            (r"2 sai còn 3 đúng", r"Sai: Cả 2 và 3 đều bó hẹp sai."),
            (r"Cả 1 và 4", r"Đúng: Slide `L8` tr. 4, 36 (Cây quyết định cho phân lớp & hồi quy) và tr. 37 ('Random forests là một phương pháp dành cho phân lớp và hồi quy')."),
            (r"Chỉ 1 hoặc 4 là đúng", r"Sai: Cả hai đều đúng đồng thời."),
            (r"2 và 4 cùng sai", r"Sai: Mệnh đề 4 ĐÚNG."),
            (r"1 sai còn 2 đúng", r"Sai: Mệnh đề 1 ĐÚNG."),
        ],
        [2], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L8-random-forests.pdf` (`it3190-mat-012`) tr. 36 (Cây quyết định cho hồi quy) và tr. 37 ('Random forests là một phương pháp dành cho phân lớp và hồi quy'). Nguồn bổ trợ GK 20261 Q12.",
        r"**Cả 1 và 4** đều đúng: cả Decision Tree và Random Forest đều giải được cả phân loại lẫn hồi quy.",
        r"So sánh tránh nhầm lẫn: **ID3** chỉ cho phân loại, nhưng **Decision Tree** nói chung và **Random Forest** đều làm được cả hai (ở hồi quy, lá trả trung bình cộng $y_i$ và RF lấy trung bình dự đoán $K$ cây).",
        (
            ("Kiểm tra Decision Tree", r"Slide `L8` tr. 36 có mục *'Cây quyết định cho hồi quy'* không?"),
            ("Kiểm tra Random Forest", r"RF là tập hợp của nhiều cây quyết định — nếu mỗi cây là cây hồi quy thì lấy trung bình ra gì?"),
            ("Phân biệt với ID3", r"Chỉ riêng ID3 nguyên bản mới giới hạn ở phân loại."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 5, "Câu 12"),
            sr_slide("it3190-mat-012", 36, "Regression trees"),
            sr_slide("it3190-mat-012", 37, "Random Forests for classification & regression"),
        ],
        ["decision-tree", "random-forest", "classification", "regression", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Decision Tree & Random Forest: **cả** phân loại và hồi quy. (Riêng ID3: chỉ phân loại).",
    ),

    make_q(
        "it3190-q-gk261-014", "it3190-tp-ml-overview", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Kiểu thuật toán học nào được sử dụng để dự đoán các giá trị **dạng số thực** (bài toán hồi quy)?",
        [
            (r"Học có giám sát", r"Đúng: Slide `L1` tr. 22 & 24 xếp bài toán **hồi quy (regression — dự đoán $y \in \mathbb{R}$)** thuộc **học có giám sát (supervised learning)**."),
            (r"Các phương án trả lời khác đều sai", r"Sai: Đáp án chuẩn là học có giám sát."),
            (r"Học có giám sát và Học không giám sát", r"Sai: Dự đoán giá trị số $y$ cần có cặp $(\mathbf{x}_i, y_i)$ trong tập huấn luyện, thuộc học có giám sát."),
            (r"Học không giám sát", r"Sai: Học không giám sát không có biến mục tiêu $y_i$ để học dự đoán giá trị số."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 22 ('Học có giám sát -> Hồi quy: nếu y nhận giá trị số thực') và tr. 24.",
        r"Dự đoán giá trị dạng số (hồi quy) là bài toán **học có giám sát**.",
        r"Hai nhánh chính của học có giám sát (`L1` tr. 22): **Phân loại** ($y$ rời rạc) và **Hồi quy** ($y$ số thực, vd: dự đoán giá nhà, chỉ số chứng khoán, doanh số).",
        (
            ("Gọi tên bài toán", r"Dự đoán giá trị số thực liên tục gọi là bài toán gì?"),
            ("Kiểm tra tập huấn luyện", r"Để đoán giá nhà, tập học có cần cột `giá nhà` ($y_i$) không?"),
            ("Xếp vào nhóm học", r"Hồi quy nằm dưới Supervised hay Unsupervised learning?"),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 6, "Câu 14"),
            sr_slide("it3190-mat-002", 22, "Regression under supervised learning"),
        ],
        ["supervised-learning", "regression", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Supervised learning gồm: Classification ($y$ rời rạc) và Regression ($y \\in \\mathbb{R}$).",
    ),

    make_q(
        "it3190-q-gk261-016", "it3190-tp-kdd-data-mining", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Khai phá dữ liệu (Data Mining) có thể được ứng dụng vào những mục đích/ngành nào sau đây?",
        [
            (r"Phân tích và quản lý rủi ro doanh nghiệp", r"Chưa đủ: Là một ứng dụng đúng của DM, nhưng các lựa chọn khác cũng đúng."),
            (r"Giúp kiện toàn dữ liệu thu thập được", r"Chưa đủ: Đúng ở vai trò phát hiện bất thường/nhiễu trong quy trình KDD."),
            (r"Giúp chuyển đổi dữ liệu về tri thức dễ khai thác", r"Chưa đủ: Đúng mục tiêu KDD (`L1.2` tr. 8–12)."),
            (r"Phân tích và quản lý thị trường", r"Chưa đủ: Ứng dụng kinh điển (phân khúc khách hàng, phân tích giỏ hàng `L12`)."),
            (r"Tất cả các lựa chọn khác", r"Đúng: Bao gồm đầy đủ các ứng dụng kinh điển của khai phá dữ liệu (rủi ro, thị trường, phát hiện gian lận, chuyển hóa dữ liệu thành tri thức — `L1.2` tr. 4–18)."),
            (r"Phát hiện gian lận (fraud detection)", r"Chưa đủ: Ứng dụng kinh điển của tác vụ phát hiện ngoại lai (`L1.2` tr. 16)."),
        ],
        [4], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1.2-data-mining.pdf` (`it3190-mat-003`) tr. 4–18 & Han–Kamber–Pei Ch. 1 (ứng dụng DM: phân tích thị trường, quản lý rủi ro, phát hiện gian lận, chuyển hóa dữ liệu -> tri thức).",
        r"**Tất cả các lựa chọn khác** đều là ứng dụng/lợi ích của khai phá dữ liệu và quy trình KDD.",
        r"Trong thực tế doanh nghiệp, Data Mining ứng dụng rộng rãi từ phân tích thị trường, quản lý rủi ro tín dụng, phát hiện gian lận (`L1.2` tr. 16) cho tới trích rút tri thức hỗ trợ ra quyết định (`L1.2` tr. 8–13).",
        (
            ("Kiểm tra từng ngành kinh điển", r"Phát hiện gian lận, quản lý rủi ro và phân tích thị trường có dùng Data Mining không?"),
            ("Kiểm tra số phương án đúng", r"Nếu đã thấy ít nhất 3 lựa chọn đúng trong câu `Select one`, hãy chú ý lựa chọn bao trùm."),
            ("Chọn phương án tổng hợp", r"`Tất cả các lựa chọn khác`."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 6, "Câu 16"),
            sr_slide("it3190-mat-003", 16, "Outlier & fraud detection"),
        ],
        ["data-mining", "applications", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Ứng dụng điển hình của DM: thị trường (market basket/segmentation), rủi ro, gian lận (anomaly detection), tri thức.",
    ),

    make_q(
        "it3190-q-gk261-017", "it3190-tp-kdd-data-mining", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Phát biểu nào là **đúng** nhất về Khai phá dữ liệu (Data Mining — DM)?",
        [
            (r"Tất cả các lựa chọn khác", r"Sai: Vì có phương án nói 'các kết hợp **tường minh**' — trái với bản chất tìm tri thức **ẩn** (*non-obvious, hidden*) của DM!"),
            (r"Mục đích của DM là tìm các thông tin, các mẫu thích đáng và có ích, đã có từ các tập tài liệu lớn", r"Chưa chính xác bằng phát biểu về dữ liệu lớn và mẫu **ẩn** (câu này mô tả hẹp về truy hồi thông tin / tài liệu văn bản)."),
            (r"Mục đích của DM là phát hiện các mẫu, các xu hướng và các kết hợp **tường minh**, đã có trong các tập dữ liệu lớn", r"Sai: Các mẫu tường minh (hiển nhiên) chỉ cần truy vấn SQL/báo cáo thống kê đơn giản, không phải đích của DM."),
            (r"Mục đích của DM là phát hiện các mẫu, các xu hướng và các kết hợp **ẩn** từ các tập dữ liệu lớn đã có", r"Đúng: Khớp chính xác slide `L1.2` tr. 8: *'The automatic extraction of **non-obvious, hidden** knowledge from large volumes of data'*!"),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1.2-data-mining.pdf` (`it3190-mat-003`) tr. 8 ('tự động trích rút tri thức ẩn, không hiển nhiên từ khối lượng lớn dữ liệu').",
        r"DM nhằm phát hiện các mẫu, xu hướng và kết hợp **ẩn** (không hiển nhiên) từ các tập dữ liệu lớn đã có.",
        r"Từ khóa then chốt phân biệt Data Mining với truy vấn/thống kê báo cáo thông thường là **ẩn / không hiển nhiên (`hidden, non-obvious`)** trên **tập dữ liệu lớn đã có** (`L1` tr. 11, `L1.2` tr. 8).",
        (
            ("Chú ý cặp từ đối lập", r"So sánh *'tường minh'* (hiển nhiên) với *'ẩn'* (non-obvious, hidden)."),
            ("Nhớ slide L1.2 tr. 8", r"`extraction of non-obvious, hidden knowledge from large volumes of data`."),
            ("Cẩn thận bẫy 'Tất cả'", r"Vì 'tường minh' và 'ẩn' trái ngược nhau, không thể chọn 'Tất cả các lựa chọn khác'!"),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 7, "Câu 17"),
            sr_slide("it3190-mat-003", 8, "Data mining hidden knowledge"),
        ],
        ["data-mining", "definition", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Từ khóa của Data Mining: tự động tìm mẫu/tri thức **ẩn** (`hidden, non-obvious`) từ dữ liệu **lớn**.",
    ),

    make_q(
        "it3190-q-gk261-019", "it3190-tp-kmeans", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Phương pháp nào sau đây **KHÔNG** thuộc nhóm **học có giám sát** (Supervised learning)?",
        [
            (r"Phân loại Naïve Bayes (Naïve Bayes Classifiers)", r"Sai: Là học có giám sát (phân lớp, `L9` tr. 39–43)."),
            (r"K-means", r"Đúng: K-means là thuật toán phân cụm **học không giám sát** (`L4-5` tr. 5, 10), làm việc trên dữ liệu không có nhãn!"),
            (r"k láng giềng gần nhất (k-NN)", r"Sai: Là học có giám sát (phân lớp và hồi quy, `L7` tr. 8–9)."),
            (r"Cây quyết định (Decision Tree)", r"Sai: Là học có giám sát (`L8` tr. 13, 36)."),
            (r"Hồi quy tuyến tính với Ridge (Ridge Regression)", r"Sai: Là học có giám sát (hồi quy có điều chuẩn $L_2$, `L3` tr. 15)."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 5–10; các phương pháp còn lại đều thuộc học có giám sát (`L3`, `L7`, `L8`, `L9`).",
        r"**K-means** thuộc **học không giám sát** (phân cụm); cả 4 thuật toán còn lại đều là học có giám sát.",
        r"Trong toàn bộ giáo trình IT3190 (`L1`–`L12`), các thuật toán **không giám sát** gồm: **K-means / Online K-means** (`L4-5`), **GMM / EM** (`L9.1`), và **Apriori** (`L12`). Còn lại (OLS/Ridge/LASSO, k-NN, ID3/C4.5/RF, Naïve Bayes, Perceptron/MLP, SVM) đều là **có giám sát**.",
        (
            ("Lọc các thuật toán cần nhãn y", r"Naïve Bayes, k-NN, Decision Tree và Ridge đều cần nhãn/giá trị đầu ra $y_i$ khi học."),
            ("Nhận diện thuật toán phân cụm", r"Thuật toán nào trong danh sách dùng để gom nhóm dữ liệu *không có nhãn*?"),
            ("Tránh nhầm K-means với k-NN", r"Cả hai đều có chữ `K`, nhưng chỉ một cái là không giám sát!"),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 7, "Câu 19"),
            sr_slide("it3190-mat-009", 5, "Unsupervised learning: K-means"),
        ],
        ["k-means", "unsupervised-learning", "taxonomy", "midterm-supplementary"],
        takeaway="IT3190 Unsupervised: **K-means**, **EM/GMM**, **Apriori**. Supervised: **OLS/Ridge/LASSO, k-NN, DT/RF, NB, MLP, SVM**.",
    ),

    make_q(
        "it3190-q-gk261-021", "it3190-tp-decision-tree-id3", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Cây quyết định (Decision Tree) có thể xử lý loại dữ liệu nào theo số lượng thuộc tính?",
        [
            (r"Dữ liệu có số thuộc tính trung bình", r"Chưa đủ: Đúng, nhưng không bị giới hạn chỉ ở mức trung bình."),
            (r"Dữ liệu có số thuộc tính cao", r"Chưa đủ: Đúng (cây quyết định còn tự chọn thuộc tính quan trọng nhất để chia nút như trong ví dụ phân loại tin tức ở `L8` tr. 6, và kết hợp với Random Forest cho dữ liệu nhiều chiều)."),
            (r"Tất cả các lựa chọn khác", r"Đúng (tạm tính): Về mặt thuật toán, cây quyết định không đặt giới hạn cứng về số chiều — hoạt động trên dữ liệu có số thuộc tính thấp (vd: 2–4 cột như Play Tennis), trung bình, lẫn cao (vd: túi từ văn bản, cần chú ý pruning/RF để tránh overfitting)."),
            (r"Dữ liệu có số thuộc tính thấp", r"Chưa đủ: Đúng (vd: Play Tennis chỉ có 4 thuộc tính, `L8` tr. 5)."),
        ],
        [2], "PROVISIONAL", "INDEPENDENT_SOLVE",
        r"Đánh dấu PROVISIONAL: slide `L8` minh họa cả dữ liệu ít thuộc tính (Play Tennis 4 thuộc tính, tr. 5) và dữ liệu văn bản/tin tức nhiều thuộc tính (tr. 6, 41), không ghi câu nguyên văn về thấp/trung bình/cao, nhưng về thuật toán cây quyết định xử lý được cả ba mức (có cắt tỉa/chọn thuộc tính).",
        r"Cây quyết định có thể xử lý dữ liệu với số thuộc tính **thấp, trung bình và cao** (`Tất cả các lựa chọn khác`).",
        r"Tại mỗi nút, ID3/C4.5 đánh giá từng thuộc tính ứng viên và chỉ chọn thuộc tính phân biệt tốt nhất, nên không gặp vấn đề ma trận suy biến $A^T A$ khi $n > M$ như OLS (tuy với số chiều rất cao nên dùng cắt tỉa hoặc Random Forest để giảm overfitting và thời gian duyệt).",
        (
            ("Kiểm tra dữ liệu ít thuộc tính", r"Ví dụ `Buy a computer` (2 thuộc tính) và `Play Tennis` (4 thuộc tính) dùng cây quyết định được không?"),
            ("Kiểm tra dữ liệu nhiều thuộc tính", r"Slide `L8` tr. 6 dùng cây quyết định cho bài toán *phân loại tin tức* (rất nhiều từ vựng/thuộc tính)."),
            ("Chọn phương án bao hàm", r"Nếu cả 3 mức thấp, trung bình, cao đều chạy được..."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 8, "Câu 21"),
            sr_slide("it3190-mat-012", 5, "Play Tennis (4 features)"),
            sr_slide("it3190-mat-012", 6, "News classification (high-dim)"),
        ],
        ["decision-tree", "dimensionality", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="Cây quyết định tự chọn thuộc tính tốt nhất tại mỗi nút nên xử lý được số chiều thấp, trung bình và cao (chú ý chống overfitting khi chiều rất cao).",
    ),

    make_q(
        "it3190-q-gk261-022", "it3190-tp-classification-metrics", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Phát biểu nào sau đây là **KHÔNG chính xác** về ma trận nhầm lẫn (Confusion Matrix) và các độ đo phân loại?",
        [
            (r"FN (False Negative) chỉ mẫu mà mô hình dự đoán là negative và sai so với nhãn thực tế (thực tế là positive)", r"ĐÚNG (không chọn)."),
            (r"TN (True Negative) chỉ mẫu mà mô hình dự đoán là negative và đúng so với nhãn thực tế", r"ĐÚNG (không chọn)."),
            (r"FP (False Positive) chỉ mẫu mà mô hình dự đoán là positive và sai so với nhãn thực tế (thực tế là negative)", r"ĐÚNG (không chọn)."),
            (r"Recall được tính từ các giá trị $TP$ và $FN$", r"ĐÚNG (không chọn): $\text{Recall} = \frac{TP}{TP + FN}$ (`L6` tr. 24)."),
            (r"Ma trận nhầm lẫn (confusion matrix) được sử dụng cho bài toán **hồi quy**", r"SAI (chọn): Ma trận nhầm lẫn chỉ dùng cho bài toán **phân loại (classification)** với tập nhãn rời rạc! Bài toán hồi quy ($y \in \mathbb{R}$) dùng RSS, MSE, RMSE, MAE (`L3` tr. 10, `L6` tr. 22–23)."),
            (r"Precision được tính từ các giá trị $TP$ và $FP$", r"ĐÚNG (không chọn): $\text{Precision} = \frac{TP}{TP + FP}$ (`L6` tr. 24)."),
            (r"TP (True Positive) chỉ mẫu mà mô hình dự đoán là positive và đúng so với nhãn thực tế", r"ĐÚNG (không chọn)."),
        ],
        [4], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 23–25: Confusion matrix, TP/FP/TN/FN, Precision = TP/(TP+FP), Recall = TP/(TP+FN) đều dành cho **phân loại**, không phải hồi quy.",
        r"Câu **SAI** là *'Ma trận nhầm lẫn được sử dụng cho hồi quy'* — nó dành cho **phân loại**.",
        r"Mẹo nhớ TP/FP/TN/FN cực chắc: chữ thứ 2 (`Positive`/`Negative`) là **dự đoán của mô hình**; chữ thứ 1 (`True`/`False`) cho biết dự đoán đó **đúng hay sai** so với thực tế. Và nhớ: `Precision` chia $TP + FP$ (cột dự đoán P), `Recall` chia $TP + FN$ (hàng thực tế P).",
        (
            ("Mẹo nhớ TP/FP/TN/FN", r"`True/False` = đúng/sai; `Positive/Negative` = mô hình đoán dương/âm."),
            ("Kiểm tra công thức P và R", r"$\text{Precision} = \frac{TP}{TP+FP}$ và $\text{Recall} = \frac{TP}{TP+FN}$ — có lỗi nào không?"),
            ("Kiểm tra loại bài toán", r"Có thể lập bảng đếm $c \times c$ nhãn cho giá nhà liên tục $y \in \mathbb{R}$ không?"),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 8, "Câu 22 (cont. p.9)"),
            sr_slide("it3190-mat-010", 23, "Confusion matrix"),
            sr_slide("it3190-mat-010", 24, "Precision & Recall"),
        ],
        ["confusion-matrix", "precision", "recall", "metrics", "midterm-supplementary"],
        takeaway="Confusion matrix chỉ dành cho **phân loại** (rời rạc); hồi quy dùng MAE/MSE/RMSE/RSS.",
    ),

    make_q(
        "it3190-q-gk261-026", "it3190-tp-ml-overview", "single_choice",
        r"*(Bổ trợ từ GK 20261)* **Khả năng tổng quát hóa (Generalization)** của một mô hình học máy nói về điều gì?",
        [
            (r"Khả năng tạo ra các phán đoán chính xác cho dữ liệu mới trong tương lai (chưa thấy khi huấn luyện)", r"Đúng: Slide `L1` tr. 36 viết nguyên văn: *'Tổng quát hóa là mục tiêu chính của học máy. Tức là, khả năng phán đoán tốt với dữ liệu tương lai.'*"),
            (r"Khả năng sử dụng tốt mô hình đó cho một bài toán hoàn toàn mới", r"Sai: Đó là học chuyển giao (transfer learning), không phải định nghĩa chuẩn của generalization trên cùng phân phối dữ liệu."),
            (r"Khả năng sử dụng mô hình học máy để tổng quát hóa kết quả bài toán học máy thuần", r"Sai: Diễn đạt vòng vo, sai định nghĩa."),
            (r"Khả năng làm cho mô hình đó giải quyết được các bài toán lớn hơn", r"Sai: Đó là khả năng mở rộng (**scalability**, `L6` tr. 21)."),
            (r"Khả năng giải quyết một bài toán khác dựa vào tri thức đã học từ bài toán hiện tại", r"Sai: Mô tả transfer learning."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 32, 36 và `L3` tr. 8 ('Tổng quát hóa = khả năng phán đoán tốt với dữ liệu tương lai').",
        r"Generalization là khả năng **dự đoán chính xác trên dữ liệu mới chưa gặp** (từ cùng phân phối) trong tương lai.",
        r"Đạt lỗi $0$ trên tập huấn luyện rất dễ (chỉ cần ghi nhớ/học vẹt), nhưng **mục tiêu tối thượng** của học máy là giảm lỗi trên dữ liệu tương lai (generalization error, `L3` tr. 10).",
        (
            ("Nhớ slide L1 tr. 36", r"Định nghĩa ngắn gọn của tổng quát hóa: làm tốt trên dữ liệu *đã thấy* hay *tương lai*?"),
            ("Phân biệt với Transfer learning", r"Generalization xét trên **cùng** bài toán với các mẫu mới unseen, không phải bài toán hoàn toàn khác."),
            ("Phân biệt với Scalability", r"Xử lý tập dữ liệu lớn hơn là *scalability* (`L6` tr. 21)."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 10, "Câu 26"),
            sr_slide("it3190-mat-002", 36, "Generalization definition"),
        ],
        ["generalization", "ml-overview", "midterm-supplementary"],
        takeaway="Generalization = dự đoán chính xác trên dữ liệu **tương lai (unseen)** — mục tiêu chính của Học máy.",
    ),

    make_q(
        "it3190-q-gk261-027", "it3190-tp-ridge-lasso", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Phát biểu nào sau đây là **đúng** về hồi quy **Ridge ($L_2$)** và **LASSO ($L_1$)**?",
        [
            (r"Tất cả các lựa chọn khác đều sai", r"Sai: Có phát biểu chính xác về tính chọn lọc đặc trưng của LASSO."),
            (r"Hồi quy Ridge có thể giúp loại bỏ (ép về đúng $0$) một tập con các thuộc tính không quan trọng", r"Sai: Miền ràng buộc hình cầu $L_2$ ($\sum w_j^2 \le t$) trơn không có góc nhọn, nên Ridge chỉ **co nhỏ** trọng số gần $0$ chứ hiếm khi ép về **đúng $0$** (`L3` tr. 22–23)."),
            (r"Cả hồi quy Ridge và LASSO đều có thể giúp loại bỏ một tập con các thuộc tính không quan trọng", r"Sai: Chỉ LASSO tạo nghiệm thưa (sparse) để lựa chọn đặc trưng (`L3` tr. 22)."),
            (r"Hồi quy LASSO có thể giúp loại bỏ một tập con các thuộc tính không quan trọng", r"Đúng: Slide `L3` tr. 22 viết: *'LASSO thường tạo ra nghiệm thưa, tức là nhiều thành phần của $\mathbf{w}$ có giá trị là $0$. Vì thế LASSO thực hiện đồng thời việc hạn chế và lựa chọn đặc trưng.'*"),
        ],
        [3], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 22–23 (hình học miền $L_1$ hình thoi tạo nghiệm thưa, thực hiện đồng thời điều chuẩn và chọn đặc trưng; bảng Prostate tr. 23 chứng minh LASSO cho `age, lcp, gleason, pgg45` bằng 0 còn Ridge đều khác 0!).",
        r"**LASSO ($L_1$)** tạo nghiệm thưa ($w_j = 0$), giúp tự động loại bỏ thuộc tính không quan trọng; Ridge ($L_2$) chỉ co nhỏ trọng số.",
        r"Về hình học (`L3` tr. 22), đường đồng mức elip của RSS rất dễ tiếp xúc tại các **đỉnh nhọn trên trục tọa độ** của miền $L_1$ ($\sum |w_j| \le t$, hình thoi/đa diện chéo), làm nhiều $w_j = 0$ chính xác. Miền $L_2$ (hình tròn/cầu) trơn nên tiếp điểm thường nằm ngoài trục tọa độ ($w_j \ne 0$).",
        (
            ("Nhớ chuẩn phạt của Ridge vs LASSO", r"Ridge dùng $L_2$ ($\|\mathbf{w}\|_2^2$); LASSO dùng $L_1$ ($\|\mathbf{w}\|_1$)."),
            ("So sánh hình tròn vs hình thoi", r"Đường elip tiếp xúc với hình nào dễ rơi đúng lên trục tọa độ ($w_j = 0$)?"),
            ("Nhớ slide L3 tr. 22", r"Phương pháp nào tạo **nghiệm thưa (sparse)** để làm *feature selection*?"),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 10, "Câu 27 (cont. p.11)"),
            sr_slide("it3190-mat-008", 22, "LASSO sparsity & feature selection"),
        ],
        ["ridge-regression", "lasso", "feature-selection", "sparsity", "midterm-supplementary"],
        disable_shuffle=True,
        takeaway="LASSO ($L_1$) = nghiệm thưa + chọn đặc trưng ($w_j=0$); Ridge ($L_2$) = co nhỏ trọng số + có nghiệm đóng $(A^T A + \\lambda I)^{-1}A^T y$.",
    ),

    make_q(
        "it3190-q-gk261-029", "it3190-tp-ml-overview", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Làm thế nào để khắc phục vấn đề **kém khớp (underfitting)** cho một mô hình học máy?",
        [
            (r"Tăng độ phức tạp của mô hình (ví dụ thêm đặc trưng/bậc đa thức, tăng số nơ-ron/độ sâu, giảm điều chuẩn $\lambda$)", r"Đúng: Underfitting xảy ra khi mô hình quá đơn giản (bias cao), không đủ khả năng biểu diễn quy luật dữ liệu $\Rightarrow$ cần **tăng độ phức tạp** của mô hình (`L1` tr. 32–33)."),
            (r"Thu thập thêm dữ liệu để huấn luyện", r"Sai: Thu thập thêm dữ liệu giúp giảm **overfitting** (variance), không tự cứu nổi mô hình quá đơn giản (ví dụ khớp đường thẳng lên $1$ triệu điểm parabol vẫn kém khớp!)."),
            (r"Loại bỏ các tham số không cần thiết", r"Sai: Làm giảm độ phức tạp $\to$ chống overfitting, làm underfitting **tệ hơn**."),
            (r"Giảm độ phức tạp của mô hình", r"Sai: Làm underfitting **nặng hơn**."),
            (r"Tạo thêm nhiễu cho dữ liệu", r"Sai: Làm giảm chất lượng dữ liệu, không khắc phục underfitting."),
            (r"Áp dụng (tăng) thành phần điều chuẩn (regularization)", r"Sai: Regularization thu hẹp không gian hàm (`L1` tr. 36), dùng để chống **overfitting**, làm underfitting nặng hơn!"),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 32–36 và `L3` tr. 16: regularization/giảm độ phức tạp/thêm dữ liệu chống *overfitting*; **tăng độ phức tạp mô hình** (mở rộng không gian hàm) khắc phục *underfitting*.",
        r"Khắc phục **underfitting** bằng cách **tăng độ phức tạp của mô hình** (hoặc giảm regularization).",
        r"Bốn trong các phương án còn lại (*thêm dữ liệu, bỏ tham số, giảm độ phức tạp, thêm regularization*) đều là biện pháp chống **overfitting** — bẫy kinh điển khi đọc nhầm `underfitting` thành `overfitting`!",
        (
            ("Đọc kỹ 'kém khớp' vs 'quá khớp'", r"Đề hỏi **underfitting** (mô hình quá *đơn giản*, lỗi cao ngay cả trên tập train!)."),
            ("Thử khớp đường thẳng lên dữ liệu hình parabol", r"Thêm 10.000 điểm parabol có giúp 1 đường thẳng cong lên được không?"),
            ("Làm sao để hàm đủ linh hoạt?", r"Phải tăng bậc / mở rộng không gian giả thuyết $H$."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 11, "Câu 29"),
            sr_slide("it3190-mat-002", 32, "Representational power"),
        ],
        ["underfitting", "model-complexity", "midterm-supplementary"],
        pitfalls=["Chọn nhầm 'Thu thập thêm dữ liệu' — thêm dữ liệu chữa **overfitting**, KHÔNG chữa underfitting!"],
        takeaway="Chữa **underfitting**: tăng độ phức tạp, thêm đặc trưng hữu ích, giảm $\\lambda$. Chữa **overfitting**: thêm dữ liệu, giảm độ phức tạp, tăng $\\lambda$.",
    ),

    make_q(
        "it3190-q-gk261-030", "it3190-tp-distance-scaling", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Tại sao **chuẩn hóa dữ liệu** lại rất quan trọng đối với thuật toán **k-NN**?",
        [
            (r"Nó cho phép so sánh và phân tích thống kê có ý nghĩa hơn nói chung", r"Chưa trúng trọng tâm: Lý do trực tiếp của k-NN là tác động lên hàm khoảng cách."),
            (r"Giúp tránh được vấn đề một thuộc tính (có miền giá trị lớn) đóng vai trò quyết định, lấn át các thuộc tính khác khi tính khoảng cách", r"Đúng: Slide `L7` tr. 17–18 chỉ rõ nếu `Income` $\sim 12000$ còn `Height` $\sim 1.68$, `Income` sẽ áp đảo hoàn toàn khoảng cách Euclid $d(\mathbf{x}, \mathbf{z})$."),
            (r"Nó biến đổi các giá trị thuộc tính thành $[0, 1]$ để dễ tính nhẩm hơn", r"Sai: Không phải chỉ để 'dễ tính toán' mà để cân bằng trọng số ảnh hưởng của từng chiều (và có thể dùng z-score ngoài min-max $[0,1]$)."),
            (r"Nó là điều kiện bắt buộc mới tính được khoảng cách giữa hai mẫu", r"Sai: Về mặt số học vẫn tính được $\sqrt{\sum (x_j - z_j)^2}$ khi chưa chuẩn hóa, nhưng kết quả phân lớp sẽ bị méo nặng do lệch thang đo."),
        ],
        [1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 17–18 (Chuẩn hóa miền giá trị để tất cả các thuộc tính có ảnh hưởng cân bằng đối với giá trị khoảng cách, tránh `Income` lấn át `Age` và `Height`).",
        r"Chuẩn hóa giúp **ngăn thuộc tính có thang đo lớn lấn át các thuộc tính khác** trong hàm khoảng cách của k-NN.",
        r"Chỉ cần đổi đơn vị đo `Height` từ *mét* (`1.70`) sang *milimét* (`1700`), thứ tự láng giềng gần nhất của k-NN chưa chuẩn hóa sẽ bị đảo lộn hoàn toàn! Chuẩn hóa loại bỏ sự lệ thuộc tùy tiện vào đơn vị đo.",
        (
            ("Nhớ ví dụ đổi đơn vị đo", r"Nếu đo thu nhập bằng **VNĐ** (`20,000,000`) và tuổi bằng **năm** (`22`), chiều nào quyết định gần như $100\%$ khoảng cách?"),
            ("Không chuẩn hóa có bị lỗi chia 0 không?", r"Vẫn *tính được* khoảng cách, nên không phải 'bắt buộc mới tính được'."),
            ("Chọn lý do sát slide L7 tr. 17–18", r"Tránh $1$ thuộc tính lấn át các thuộc tính khác."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 12, "Câu 30"),
            sr_slide("it3190-mat-011", 17, "Feature scaling motivation"),
        ],
        ["knn", "normalization", "distance", "midterm-supplementary"],
        takeaway="Chuẩn hóa loại bỏ sự lấn át của các thuộc tính thang đo lớn (phụ thuộc đơn vị đo) trong khoảng cách k-NN.",
    ),

    make_q(
        "it3190-q-gk261-032", "it3190-tp-ml-overview", "single_choice",
        r"*(Bổ trợ từ GK 20261)* Bước **“Data understanding”** (hiểu dữ liệu) trong một quy trình học máy hoặc khai phá dữ liệu nói về điều gì?",
        [
            (r"Việc sử dụng một vài tính toán (thống kê mô tả) hoặc trực quan hóa đơn giản trên tập dữ liệu để hiểu các đặc điểm cơ bản về dữ liệu đó", r"Đúng: Slide `L1` tr. 13–14 (*Data visualization & grasping / Data understanding*) diễn ra ngay sau *Data collection* và trước *Data preparation / Modeling*, dùng thống kê đơn giản và biểu đồ để nắm phân bố, giá trị thiếu, ngoại lai."),
            (r"Việc sử dụng một tiến trình xử lý dữ liệu để tổng quát hóa khái niệm cơ bản của học máy", r"Sai."),
            (r"Việc dùng các phương pháp khai phá dữ liệu phức tạp để hiểu đặc điểm cơ bản", r"Sai: Khai phá/mô hình hóa diễn ra ở bước *sau* (sau khi đã hiểu và tiền xử lý dữ liệu)."),
            (r"Việc sử dụng các phương pháp học máy để làm giàu dữ liệu", r"Sai."),
            (r"Việc dùng các phương pháp học máy để hiểu đặc điểm cơ bản", r"Sai: Modeling diễn ra sau *Data understanding* và *Data preparation* (`L1` tr. 14)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L1-introduction.pdf` (`it3190-mat-002`) tr. 13 ('Data visualization & Grasping') và tr. 14 ('Data understanding' trước 'Data preparation' và 'Modeling').",
        r"Data understanding dùng các **thống kê mô tả và trực quan hóa đơn giản** để nắm đặc điểm cơ bản của tập dữ liệu (phân bố, thiếu, nhiễu, lệch lớp).",
        r"Bước này giúp phát hiện sớm: dữ liệu có bị mất cân bằng lớp không, có cột nào thiếu nhiều hay có ngoại lai không, thang đo các thuộc tính ra sao — làm căn cứ cho bước *Data preparation* (tiền xử lý) kế tiếp.",
        (
            ("Vị trí trong quy trình L1 tr. 14", r"*Data understanding* nằm *trước* bước *Modeling* (học máy)."),
            ("Nhớ tên tương ứng ở slide L1 tr. 13", r"*Data visualization & Grasping* — dùng công cụ gì?"),
            ("Loại các câu dùng ML phức tạp", r"Chỉ cần tính toán thống kê cơ bản (mean, std, min, max, count) và trực quan hóa (histogram, scatter)."),
        ),
        "FOUNDATION", "ORIGINAL_OTHER_SOURCE",
        [
            sr_exam("it3190-mat-020", 12, "Câu 32"),
            sr_slide("it3190-mat-002", 13, "Data visualization & grasping"),
            sr_slide("it3190-mat-002", 14, "Data understanding step"),
        ],
        ["ml-process", "data-understanding", "midterm-supplementary"],
        takeaway="Data understanding (EDA) = thống kê mô tả + trực quan hóa đơn giản, làm tiền đề cho tiền xử lý.",
    ),

    # --- 4 ADAPTED_SOURCE hand-calculation MCQs converted cleanly from GK 20261 fill-in-the-blank ---
    make_q(
        "it3190-q-gk261-001", "it3190-tp-mle-map-naive-bayes", "single_choice",
        r"*(Chuyển đổi từ câu điền số GK 20261 — Q1)* Cho $10$ quan sát của một thuộc tính số thực: $\{1.75;\, 1.71;\, 1.68;\, 1.72;\, 1.77;\, 1.74;\, 1.80;\, 1.85;\, 1.65;\, 1.91\}$. Giả thiết thuộc tính này tuân theo phân phối chuẩn $\mathcal{N}(\mu, \sigma^2)$. Theo ước lượng **cực đại hóa khả năng (MLE)**, độ lệch chuẩn tối ưu $\hat{\sigma}_{\text{MLE}}$ (làm tròn $3$ chữ số thập phân) bằng bao nhiêu?",
        [
            (r"$0.074$", r"Đúng: $\hat{\mu}_{\text{MLE}} = \frac{17.58}{10} = 1.758$, phương sai MLE (chia $N=10$) $\hat{\sigma}^2_{\text{MLE}} = \frac{0.05536}{10} = 0.005536 \implies \hat{\sigma}_{\text{MLE}} = \sqrt{0.005536} \approx 0.074404 \approx 0.074$!"),
            (r"$0.078$", r"Sai (bẫy kinh điển!): $0.0784 \approx 0.078$ là độ lệch chuẩn mẫu hiệu chỉnh không chệch (chia $N - 1 = 9$), **không** phải nghiệm MLE (chia $N = 10$, `L9` tr. 38)!"),
            (r"$0.006$", r"Sai: $0.005536 \approx 0.006$ là **phương sai** $\hat{\sigma}^2$ — quên lấy căn bậc hai!"),
            (r"$0.068$", r"Sai: Sai số cộng/bình phương độ lệch."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Chuyển đổi từ câu điền đáp án GK 20261 Q1 (`it3190-mat-020` p.1) thành trắc nghiệm 4 lựa chọn (`ADAPTED_SOURCE`). Kiểm chứng bằng Python (`math-verification.py: gk261-q1-gaussian-mle-std`, `scriptVerified=true`): $\mu=1.758$, $\sigma_{\text{MLE}}=0.074404 \to 0.074$ (khớp slide `L9` tr. 37–38 chia $N$).",
        r"$\hat{\mu}_{\text{MLE}} = 1.758$ và $\hat{\sigma}_{\text{MLE}} = \sqrt{\frac{1}{10}\sum_{i=1}^{10}(x_i - 1.758)^2} \approx \mathbf{0.074}$.",
        r"Lấy đạo hàm log-likelihood Gaussian theo $\mu$ và $\sigma^2$ (`L9` tr. 37–38) cho nghiệm MLE: $\hat{\mu} = \frac{1}{N}\sum_{i=1}^N x_i$ và $\hat{\sigma}^2_{\text{MLE}} = \frac{1}{N}\sum_{i=1}^N (x_i - \hat{\mu})^2$ (chia đúng **$N$**, khác với $s^2$ chia $N-1$!).",
        (
            ("Bước 1: tính trung bình mu", r"Cộng cả $10$ giá trị rồi chia cho $10$: $\sum x_i = 17.58 \Rightarrow \hat{\mu} = ?$"),
            ("Bước 2: công thức phương sai MLE", r"MLE của Gaussian chia cho **$N = 10$** hay $N - 1 = 9$?"),
            ("Bước 3: đừng quên căn bậc hai", r"Đề hỏi **độ lệch chuẩn** $\sigma$, không phải phương sai $\sigma^2$!"),
        ),
        "STANDARD", "ADAPTED_SOURCE",
        [
            sr_exam("it3190-mat-020", 1, "Câu 1 (fill-in adapted)"),
            sr_slide("it3190-mat-013", 38, "MLE Gaussian estimators"),
        ],
        ["mle", "gaussian", "hand-calculation", "midterm-supplementary"],
        calc_steps=[
            r"$\sum_{i=1}^{10} x_i = 1.75+1.71+1.68+1.72+1.77+1.74+1.80+1.85+1.65+1.91 = 17.58 \implies \hat{\mu} = 1.758$.",
            r"$\sum_{i=1}^{10} (x_i - 1.758)^2 = (-0.008)^2 + (-0.048)^2 + (-0.078)^2 + (-0.038)^2 + 0.012^2 + (-0.018)^2 + 0.042^2 + 0.092^2 + (-0.108)^2 + 0.152^2 = 0.05536$.",
            r"$\hat{\sigma}^2_{\text{MLE}} = \frac{0.05536}{10} = 0.005536 \implies \hat{\sigma}_{\text{MLE}} = \sqrt{0.005536} \approx 0.074404 \approx 0.074$.",
        ],
        pitfalls=[r"Bấm nhầm phím `sx` (chia $N-1=9 \to 0.078$) trên máy tính bỏ túi thay vì `σx` (chia $N=10 \to 0.074$)."],
        takeaway=r"MLE cho phân phối chuẩn dùng mẫu số **$N$** ($\sigma_x$), không phải $N-1$ ($s_x$).",
        script_verified=True,
    ),

    make_q(
        "it3190-q-gk261-009", "it3190-tp-knn-algorithm", "single_choice",
        r"*(Chuyển đổi từ câu điền số GK 20261 — Q9)* Cho tập dữ liệu $10$ điểm 2D có nhãn $\in \{+1, -1\}$: $D = \{([1.75,1.80],+1);\, ([1.71,1.68],+1);\, ([1.68,1.85],+1);\, ([1.72,1.71],+1);\, ([1.77,1.68],+1);\, ([1.74,1.65],-1);\, ([1.80,1.85],-1);\, ([1.85,1.50],-1);\, ([1.65,1.76],-1);\, ([1.91,1.65],-1)\}$. Dự đoán nhãn lớp của mẫu $\mathbf{z} = [1.70, 1.75]$ bằng **k-NN với $K = 3$** và khoảng cách **Manhattan ($L_1$)**?",
        [
            (r"Nhãn dương ($+1$)", r"Đúng: $3$ láng giềng gần nhất theo $L_1$ là $[1.72, 1.71]$ ($d_1=0.06, +1$), $[1.65, 1.76]$ ($d_1=0.06, -1$), và $[1.71, 1.68]$ ($d_1=0.08, +1$). Phiếu bầu: $+1$ được $2$ phiếu, $-1$ được $1$ phiếu $\Rightarrow \hat{y} = +1$!"),
            (r"Nhãn âm ($-1$)", r"Sai: Lớp $-1$ chỉ có $1$ phiếu trong $3$ láng giềng gần nhất ($[1.65, 1.76]$)."),
            (r"Hòa phiếu (không xác định)", r"Sai: $K = 3$ lẻ và $d_{(3)} = 0.08 < d_{(4)} = 0.10$ (không có hòa khoảng cách ở biên thứ 3)."),
            (r"$0$", r"Sai: $0$ không thuộc tập nhãn rời rạc $\{+1, -1\}$."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Chuyển đổi từ câu điền đáp án GK 20261 Q9 (`it3190-mat-020` p.4) thành MCQ (`ADAPTED_SOURCE`). Kiểm chứng bằng Python (`math-verification.py: gk261-q9-knn-manhattan`, `scriptVerified=true`).",
        r"Với $K=3$ và khoảng cách Manhattan, $3$ điểm gần $\mathbf{z}=[1.70, 1.75]$ nhất cho $2$ phiếu **$+1$** và $1$ phiếu $-1 \Rightarrow \hat{y} = +1$.",
        r"Chú ý dùng đúng công thức **Manhattan** $d_1(\mathbf{x}, \mathbf{z}) = |x_1 - 1.70| + |x_2 - 1.75|$ (nhân $100$ lên cho dễ nhẩm số nguyên: so với $(170, 175)$!).",
        (
            ("Mẹo nhân 100 để nhẩm", r"Coi $\mathbf{z} = (170, 175)$ và tính $|x_1 - 170| + |x_2 - 175|$ bằng số nguyên."),
            ("Tìm 4 điểm gần nhất", r"Kiểm tra $(172,171)$, $(165,176)$, $(171,168)$ và $(175,180)$."),
            ("Đếm phiếu top-3", r"Tổng 3 khoảng cách nhỏ nhất là $6, 6, 8$ ($< 10$) — đếm nhãn $+1$ vs $-1$."),
        ),
        "STANDARD", "ADAPTED_SOURCE",
        [
            sr_exam("it3190-mat-020", 4, "Câu 9 (fill-in adapted)"),
            sr_slide("it3190-mat-011", 15, "Manhattan distance"),
        ],
        ["knn", "manhattan", "hand-calculation", "midterm-supplementary"],
        calc_steps=[
            r"Tính $d_1(\mathbf{x}, [1.70, 1.75]) = |x_1 - 1.70| + |x_2 - 1.75|$ (xếp tăng dần):",
            r"1. $[1.72, 1.71]\ (+1): |0.02| + |-0.04| = \mathbf{0.06}$.",
            r"2. $[1.65, 1.76]\ (-1): |-0.05| + |0.01| = \mathbf{0.06}$.",
            r"3. $[1.71, 1.68]\ (+1): |0.01| + |-0.07| = \mathbf{0.08}$.",
            r"4. $[1.75, 1.80]\ (+1): |0.05| + |0.05| = 0.10 > 0.08$ (và $[1.68,1.85]: 0.12$; các điểm còn lại $\ge 0.14$).",
            r"Top $K=3$: $2$ nhãn $+1$, $1$ nhãn $-1 \implies$ dự đoán **$+1$**.",
        ],
        script_verified=True,
        takeaway="Manhattan trên số thập phân 2 chữ số: nhân $100$ thành số nguyên giúp tính tay cực nhanh và không sai dấu phẩy.",
    ),

    make_q(
        "it3190-q-gk261-024", "it3190-tp-ridge-lasso", "single_choice",
        r"*(Chuyển đổi từ câu điền số GK 20261 — Q24)* Cho tập dữ liệu $D = \{(3, 4);\, (4, 3);\, (1, 2);\, (5, 1)\}$ cho bài toán **hồi quy Ridge** ($f(x) = w_0 + w_1 x$) với siêu tham số $\lambda = 0.4$ (theo quy ước slide `L3` tr. 15 phạt **cả** $w_0$ và $w_1$: $J(\mathbf{w}) = \sum_{i=1}^4 (y_i - w_0 - w_1 x_i)^2 + \lambda (w_0^2 + w_1^2)$). Giá trị nhỏ nhất $J(\mathbf{w}^*)$ (làm tròn $3$ chữ số thập phân) bằng bao nhiêu?",
        [
            (r"$7.110$", r"Đúng: Giải $(A^T A + 0.4 I_2)\mathbf{w}^* = A^T \mathbf{y}$ cho $w_0^* = \frac{111}{57.16} \approx 1.9419$, $w_1^* = \frac{6.4}{57.16} \approx 0.1120$ và $J(\mathbf{w}^*) = \text{RSS}(\mathbf{w}^*) + 0.4((w_0^*)^2 + (w_1^*)^2) \approx 5.5964 + 1.5134 \approx \mathbf{7.110}$!"),
            (r"$4.743$", r"Sai: $4.743$ ($\frac{166}{35}$) là $\text{RSS}$ nhỏ nhất của **OLS** ($\lambda = 0$), chưa có thành phần hiệu chỉnh!"),
            (r"$4.754$", r"Sai: $4.754$ là giá trị theo quy ước thư viện ngoài *chỉ phạt hệ số góc $w_1$* (không phạt $w_0$). Trong HUST IT3190 slide `L3` tr. 15–17, công thức phạt toàn bộ $\sum_{j=0}^n w_j^2$ (`I_{n+1}`)!"),
            (r"$5.596$", r"Sai: Mới chỉ là phần $\text{RSS}(\mathbf{w}^*_{\text{Ridge}}) \approx 5.596$, **quên cộng** đại lượng hiệu chỉnh $\lambda \|\mathbf{w}^*\|_2^2 \approx 1.513$!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Chuyển đổi từ GK 20261 Q24 (`it3190-mat-020` p.9; lưu ý đề gốc gõ nhầm cụm 'phi tuyến (Ridge Regression)' — Ridge là hồi quy tuyến tính có điều chuẩn $L_2$). Kiểm chứng bằng Python (`math-verification.py: gk261-q24-ridge-4pts`, `scriptVerified=true`): phạt cả $(w_0, w_1)$ theo `L3` tr. 15 cho $J(w^*)=7.110465 \approx 7.110$ (khớp chính xác con số 7.11 trong bản GK 20261!).",
        r"Theo quy ước slide `L3` tr. 15 (phạt cả $w_0, w_1$ với $\lambda=0.4$), $J(\mathbf{w}^*) \approx \mathbf{7.110}$.",
        r"Đây là lưu ý **cực kỳ quan trọng** cho kỳ thi IT3190 HUST: công thức Ridge ở slide `L3` tr. 15–17 dùng ma trận đơn vị đầy đủ $I_{n+1}$: $\mathbf{w}^* = (A^T A + \lambda I_{n+1})^{-1} A^T \mathbf{y}$ (phạt **cả $w_0$**). Khi $J(\mathbf{w}^*)$ hỏi 'có gồm cả đại lượng hiệu chỉnh', nhớ cộng $\lambda (w_0^2 + w_1^2)$!",
        (
            ("Lập ma trận A^T A", r"$M=4$, $\sum x_i = 13$, $\sum x_i^2 = 51$, $\sum y_i = 10$, $\sum x_i y_i = 31$."),
            ("Cộng lambda * I_2 (theo L3 tr. 17)", r"$A^T A + 0.4 I_2 = \begin{pmatrix} 4.4 & 13 \\ 13 & 51.4 \end{pmatrix}$."),
            ("Đừng quên cộng số hạng phạt", r"Sau khi tính $\mathbf{w}^*$, thay vào $J = \text{RSS}(\mathbf{w}^*) + 0.4\big((w_0^*)^2 + (w_1^*)^2\big)$."),
        ),
        "ADVANCED", "ADAPTED_SOURCE",
        [
            sr_exam("it3190-mat-020", 9, "Câu 24 (fill-in adapted)"),
            sr_slide("it3190-mat-008", 15, "Ridge includes w0 in penalty"),
            sr_slide("it3190-mat-008", 17, "Ridge closed-form (A^T A + lambda I)^{-1}"),
        ],
        ["ridge-regression", "hand-calculation", "lambda", "midterm-supplementary"],
        calc_steps=[
            r"$\sum x_i = 3+4+1+5 = 13$;\quad $\sum x_i^2 = 9+16+1+25 = 51$;\quad $\sum y_i = 4+3+2+1 = 10$;\quad $\sum x_i y_i = 12+12+2+5 = 31$.",
            r"$A^T A + 0.4 I_2 = \begin{pmatrix} 4.4 & 13 \\ 13 & 51.4 \end{pmatrix}$, định thức $\det = 4.4(51.4) - 169 = 57.16$.",
            r"$w_0^* = \frac{51.4(10) - 13(31)}{57.16} = \frac{111}{57.16} \approx 1.9419$;\quad $w_1^* = \frac{4.4(31) - 13(10)}{57.16} = \frac{6.4}{57.16} \approx 0.1120$.",
            r"Mẹo đại số nhanh: $J(\mathbf{w}^*) = \mathbf{y}^T\mathbf{y} - \mathbf{y}^T A \mathbf{w}^* = 30 - (10 \times 1.941917 + 31 \times 0.111966) = 30 - 22.890133 \approx \mathbf{7.110}$!",
        ],
        pitfalls=["Chú ý phân biệt quy ước phạt cả $w_0$ (slide `L3` tr. 15 $\\to 7.110$) vs chỉ phạt $w_1$ (scikit-learn $\\to 4.754$)."],
        takeaway=r"Đẳng thức cực nhanh tại nghiệm Ridge $\mathbf{w}^*$: $J(\mathbf{w}^*) = \mathbf{y}^T\mathbf{y} - (\mathbf{A}^T\mathbf{y})^T \mathbf{w}^*$!",
        script_verified=True,
        table_data=TABLE_OLS_4PTS,
        shared_ctx="it3190-ctx-ols-4pts",
    ),

    make_q(
        "it3190-q-gk261-034", "it3190-tp-ols-regression", "single_choice",
        r"*(Chuyển đổi từ câu điền số GK 20261 — Q34)* Cho bộ dữ liệu học $D = \{(5, 1);\, (3, 4);\, (4, 3);\, (1, 2)\}$ với hàm hồi quy tuyến tính bậc $1$: $f(x) = w_0 + w_1 x$. Giá trị **tổng bình phương lỗi (RSS) nhỏ nhất** trên $D$ bằng phương pháp OLS (làm tròn $3$ chữ số thập phân) là bao nhiêu?",
        [
            (r"$4.743$", r"Đúng: Giải OLS cho $w_1^* = -\frac{6}{35} \approx -0.1714$, $w_0^* = \frac{107}{35} \approx 3.0571$ và $\text{RSS}(\mathbf{w}^*) = \frac{166}{35} \approx \mathbf{4.742857} \approx 4.743$!"),
            (r"$5.000$", r"Sai: $5.0 = \sum (y_i - \bar{y})^2$ là tổng bình phương toàn phần (**TSS**, khi chỉ dùng hàm hằng $f(x) = \bar{y} = 2.5$)."),
            (r"$1.186$", r"Sai: $1.186 = \frac{4.743}{4}$ là **MSE** ($\text{RSS}/M$), trong khi đề hỏi *tổng bình phương lỗi* (RSS)!"),
            (r"$7.110$", r"Sai: $7.110$ là hàm mục tiêu của **Ridge ($\lambda = 0.4$)** trên cùng 4 điểm này!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Chuyển đổi từ câu điền đáp án GK 20261 Q34 (`it3190-mat-020` p.13) thành MCQ (`ADAPTED_SOURCE`). Kiểm chứng bằng Python (`math-verification.py: gk261-q34-ols-4pts`, `scriptVerified=true`): $w_0^* = 107/35$, $w_1^* = -6/35$, $\text{RSS} = 166/35 = 4.742857 \to 4.743$.",
        r"Nghiệm OLS là $w_0^* = \frac{107}{35},\ w_1^* = -\frac{6}{35}$ và $\text{RSS}_{\min} = \frac{166}{35} \approx \mathbf{4.743}$.",
        r"So với cùng bộ 4 điểm trong câu Ridge ($\lambda = 0.4$, $J = 7.110$), ta thấy trực quan $\text{RSS}_{\text{OLS}} = 4.743 < \text{RSS}_{\text{Ridge}} < J_{\text{Ridge}} = 7.110$!",
        (
            ("Tính 4 tổng cơ bản", r"$M=4$, $\sum x = 13$, $\sum x^2 = 51$, $\sum y = 10$, $\sum xy = 31$, $\sum y^2 = 30$."),
            ("Giải (w_0*, w_1*)", r"$\det(A^T A) = 4(51) - 13^2 = 35$; $w_1^* = \frac{4(31) - 130}{35} = -\frac{6}{35}$."),
            ("Tính RSS nhanh không cần cộng 4 bình phương", r"$\text{RSS}(\mathbf{w}^*) = \sum y_i^2 - w_0^*\sum y_i - w_1^*\sum x_i y_i$."),
        ),
        "STANDARD", "ADAPTED_SOURCE",
        [
            sr_exam("it3190-mat-020", 13, "Câu 34 (fill-in adapted)"),
            sr_slide("it3190-mat-008", 11, "OLS normal equations"),
        ],
        ["ols", "rss", "hand-calculation", "midterm-supplementary"],
        calc_steps=[
            r"$M=4$, $\sum x_i = 13$, $\sum x_i^2 = 51$, $\sum y_i = 10$, $\sum x_i y_i = 31$, $\sum y_i^2 = 1+16+9+4 = 30$.",
            r"$\det(A^T A) = 4\times 51 - 13^2 = 204 - 169 = 35$.",
            r"$w_1^* = \frac{4(31) - 13(10)}{35} = -\frac{6}{35} \approx -0.1714$;\quad $w_0^* = \frac{51(10) - 13(31)}{35} = \frac{107}{35} \approx 3.0571$.",
            r"$\text{RSS}(\mathbf{w}^*) = 30 - \frac{107}{35}(10) - \left(-\frac{6}{35}\right)(31) = \frac{1050 - 1070 + 186}{35} = \frac{166}{35} \approx \mathbf{4.743}$.",
        ],
        pitfalls=["Chia thêm cho $M=4$ (ra MSE $= 1.186$) khi đề yêu cầu tổng RSS."],
        takeaway=r"Với OLS: $\text{RSS}(\mathbf{w}^*) = \mathbf{y}^T\mathbf{y} - (\mathbf{A}^T\mathbf{y})^T\mathbf{w}^*$; và luôn có $\text{RSS}_{\text{OLS}} \le \text{TSS} = \sum(y_i - \bar{y})^2$.",
        script_verified=True,
        table_data=TABLE_OLS_4PTS,
        shared_ctx="it3190-ctx-ols-4pts",
    ),
])

# ===========================================================================
# BATCH 6: Targeted GENERATED_PRACTICE (18 Qs — strictly genuine slide gaps!)
# NEVER included in any OriginalExam.questionOrder!
# ===========================================================================
QUESTIONS.extend([
    make_q(
        "it3190-q-gen-001", "it3190-tp-data-cleaning", "single_choice",
        r"Một thuộc tính số $x$ có giá trị nhỏ nhất $\min = 10$ và lớn nhất $\max = 60$ trên tập huấn luyện. Sau khi chuẩn hóa Min-Max về đoạn $[0, 1]$, giá trị $x = 25$ được biến đổi thành bao nhiêu?",
        [
            (r"$0.3$", r"Đúng: $x' = \frac{x - \min}{\max - \min} = \frac{25 - 10}{60 - 10} = \frac{15}{50} = 0.3$."),
            (r"$0.25$", r"Sai: Nhầm mẫu số thành $60$ ($15/60 = 0.25$) thay vì $\max - \min = 50$."),
            (r"$0.417$", r"Sai: Lấy trực tiếp $25/60 \approx 0.417$, quên trừ $\min = 10$ ở cả tử và mẫu."),
            (r"$0.5$", r"Sai: $0.5$ ứng với giá trị trung điểm $x = 35$."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Câu luyện tập có chủ đích cho `it3190-ch-02` (chuẩn hóa Min-Max, `L2` tr. 15 & `L7` tr. 17). Kiểm chứng bằng Python (`math-verification.py: gen-minmax-norm`, `scriptVerified=true`).",
        r"$x' = \frac{25 - 10}{60 - 10} = \frac{15}{50} = 0.3$.",
        r"Chuẩn hóa Min-Max ánh xạ tuyến tính $[\min, \max] \to [0, 1]$ bằng $x' = \frac{x - \min}{\max - \min}$. Lưu ý khi triển khai phải dùng $\min, \max$ tính từ **tập huấn luyện** để tránh rò rỉ dữ liệu (data leakage).",
        (
            ("Nhắc công thức Min-Max", r"$x' = \frac{x - \min}{\max - \min}$."),
            ("Tính khoảng giá trị", r"$\max - \min = 60 - 10 = 50$."),
            ("Chia tử cho mẫu", r"$15 / 50 = ?$"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-007", 15, "Normalization"), sr_slide("it3190-mat-011", 17, "Feature scaling")],
        ["preprocessing", "normalization", "hand-calculation", "generated-practice"],
        calc_steps=[r"$x' = \frac{25 - 10}{60 - 10} = \frac{15}{50} = 0.3$."],
        script_verified=True,
        takeaway=r"Min-Max về $[0, 1]$: $x' = \frac{x - \min}{\max - \min}$; luôn fit $\min, \max$ chỉ trên $D_{\text{train}}$.",
    ),

    make_q(
        "it3190-q-gen-002", "it3190-tp-ridge-lasso", "single_choice",
        r"Trong hồi quy tuyến tính, khi ma trận dữ liệu $A \in \mathbb{R}^{M \times (n+1)}$ có số chiều lớn hơn số mẫu ($n + 1 > M$) hoặc có đa cộng tuyến hoàn hảo (cột phụ thuộc tuyến tính), điều gì xảy ra với nghiệm đóng OLS $\mathbf{w}^* = (A^T A)^{-1} A^T \mathbf{y}$ và Ridge giải quyết ra sao?",
        [
            (r"$A^T A$ suy biến (không khả nghịch); Ridge cộng thêm $\lambda I_{n+1}$ ($\lambda > 0$) để $A^T A + \lambda I_{n+1}$ luôn xác định dương và khả nghịch", r"Đúng: Khớp chính xác slide `L3` tr. 11, 14, 17 — vì $A^T A$ nửa xác định dương (mọi trị riêng $\ge 0$), cộng $\lambda I_{n+1}$ ($\lambda > 0$) nâng mọi trị riêng lên $\ge \lambda > 0 \implies$ luôn khả nghịch!"),
            (r"$A^T A$ luôn khả nghịch nhưng có định thức âm; Ridge đổi dấu định thức", r"Sai: $A^T A$ là ma trận đối xứng nửa xác định dương nên định thức $\ge 0$ (bằng $0$ khi suy biến)."),
            (r"OLS vẫn có nghiệm duy nhất bình thường; Ridge chỉ tăng tốc nhân ma trận", r"Sai: Khi $A^T A$ suy biến, OLS có vô số nghiệm và công thức $(A^T A)^{-1}$ không tồn tại (`L3` tr. 11, 14)."),
            (r"Ridge xóa bỏ ma trận $A^T A$ và chỉ giải $\lambda I_{n+1} \mathbf{w} = A^T \mathbf{y}$", r"Sai: Ridge giải $(A^T A + \lambda I_{n+1})\mathbf{w}^* = A^T \mathbf{y}$ (`L3` tr. 17)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L3-linear-regression.pdf` (`it3190-mat-008`) tr. 11 (giả thuyết $A^T A$ khả nghịch), tr. 14 (nhược điểm OLS) và tr. 17 ('Tránh được trường hợp ma trận dữ liệu suy biến. Hồi quy Ridge luôn làm việc được.').",
        r"Khi $A^T A$ suy biến, OLS không áp dụng được $(A^T A)^{-1}$; Ridge thêm $\lambda I_{n+1}$ ($\lambda > 0$) đảm bảo ma trận luôn khả nghịch.",
        r"Với mọi $\mathbf{v} \ne \mathbf{0}$ và $\lambda > 0$: $\mathbf{v}^T (A^T A + \lambda I)\mathbf{v} = \|A\mathbf{v}\|_2^2 + \lambda \|\mathbf{v}\|_2^2 \ge \lambda \|\mathbf{v}\|_2^2 > 0$, nên $A^T A + \lambda I_{n+1}$ luôn xác định dương và có nghịch đảo duy nhất.",
        (
            ("Kiểm tra hạng ma trận", r"Nếu $n + 1 > M$, $\text{rank}(A^T A) \le M < n + 1$ nên $\det(A^T A)$ bằng mấy?"),
            ("Nhớ công thức nghiệm đóng Ridge", r"$\mathbf{w}^*_{\text{Ridge}} = (A^T A + \lambda I_{n+1})^{-1} A^T \mathbf{y}$."),
            ("Tính chất trị riêng", r"Nếu trị riêng của $A^T A$ là $\mu_i \ge 0$, trị riêng của $A^T A + \lambda I$ là gì?"),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-008", 11, "OLS invertibility"), sr_slide("it3190-mat-008", 17, "Ridge avoids singularity")],
        ["ols", "ridge-regression", "singularity", "generated-practice"],
        takeaway=r"Ridge ($\lambda > 0$): $A^T A + \lambda I_{n+1} \succ 0$ $\implies$ luôn khả nghịch và nghiệm $\mathbf{w}^*$ luôn duy nhất.",
    ),

    make_q(
        "it3190-q-gen-003", "it3190-tp-online-kmeans", "single_choice",
        r"Trong thuật toán **Online K-means** (`L4-5` tr. 26–30), khác biệt chính so với K-means chuẩn (batch) khi cập nhật tâm cụm là gì?",
        [
            (r"Cập nhật ngay tâm cụm gần nhất sau **từng quan sát** $\mathbf{x}_t$ đến bằng tốc độ học $\eta_t$: $\mathbf{m}_{c} \leftarrow \mathbf{m}_c + \eta_t (\mathbf{x}_t - \mathbf{m}_c)$", r"Đúng: Slide `L4-5` tr. 27–29 mô tả Online K-means xử lý từng mẫu một (phù hợp dữ liệu lớn / streaming), dịch tâm cụm thắng $\mathbf{m}_c$ về phía $\mathbf{x}_t$ theo tốc độ học $\eta_t$ giảm dần (vd: $\eta_t = 1/n_c$ hoặc giảm theo $t$)."),
            (r"Phải lưu toàn bộ dữ liệu vào RAM và chỉ cập nhật tất cả $k$ tâm cụm sau khi duyệt hết $M$ mẫu", r"Sai: Đó là **Batch K-means** (K-means chuẩn, `L4-5` tr. 10)."),
            (r"Tự động xác định số cụm $k$ tối ưu mà không cần khởi tạo tâm ban đầu", r"Sai: Online K-means vẫn yêu cầu cho trước $k$ và khởi tạo $k$ tâm ban đầu (`L4-5` tr. 28)."),
            (r"Cập nhật đồng thời mọi tâm cụm bằng trung vị (median) của tập dữ liệu", r"Sai: Mỗi bước chỉ cập nhật tâm gần $\mathbf{x}_t$ nhất."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L4-5-clustering.pdf` (`it3190-mat-009`) tr. 26–30 (Online K-means: thuật toán cập nhật từng mẫu với tốc độ học giảm dần).",
        r"Online K-means cập nhật ngay tâm cụm gần nhất sau mỗi mẫu $\mathbf{x}_t$ theo tốc độ học $\eta_t$ thay vì đợi hết toàn bộ tập $D$.",
        r"Nhờ cập nhật trực tuyến $\mathbf{m}_c \leftarrow (1 - \eta_t)\mathbf{m}_c + \eta_t \mathbf{x}_t$, Online K-means xử lý được tập dữ liệu rất lớn không chứa vừa bộ nhớ hoặc dữ liệu luồng (streaming). Tốc độ học $\eta_t$ thường giảm dần để thuật toán hội tụ ổn định (`L4-5` tr. 29–30).",
        (
            ("Ý nghĩa từ 'Online'", r"Khác với *batch* (duyệt hết tập $D$ mới cập nhật), *online* cập nhật ở tần suất nào?"),
            ("Vai trò tốc độ học eta_t", r"Slide `L4-5` tr. 29 bàn về tốc độ học $\eta$ dùng để dịch chuyển tâm cụm về phía điểm mới."),
            ("Số tâm thay đổi mỗi bước", r"Khi 1 điểm $\mathbf{x}_t$ mới đến, chỉ có tâm cụm **gần nhất** với $\mathbf{x}_t$ được cập nhật."),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-009", 28, "Online K-means algorithm"), sr_slide("it3190-mat-009", 29, "Learning rate")],
        ["online-kmeans", "clustering", "learning-rate", "generated-practice"],
        takeaway=r"Online K-means: $\mathbf{m}_c \leftarrow \mathbf{m}_c + \eta_t (\mathbf{x}_t - \mathbf{m}_c)$ (cập nhật ngay sau mỗi mẫu $\mathbf{x}_t$).",
    ),

    make_q(
        "it3190-q-gen-004", "it3190-tp-validation-methods", "single_choice",
        r"Trong phương pháp lấy mẫu **Bootstrap** (lấy mẫu **có hoàn lại** $N$ lần từ tập $D$ gồm $N$ ví dụ, `L6` tr. 15–16), khi $N$ đủ lớn, tỷ lệ ví dụ **được chọn ít nhất 1 lần** vào tập huấn luyện xấp xỉ bao nhiêu?",
        [
            (r"$63.2\%$ ($1 - e^{-1}$)", r"Đúng: Xác suất một mẫu *không* được chọn sau $N$ lần rút là $\left(1 - \frac{1}{N}\right)^N \xrightarrow{N\to\infty} e^{-1} \approx 0.368$ ($36.8\%$ làm tập test/OOB), nên xác suất *được chọn* vào tập train là $1 - 0.368 = 0.632$ ($63.2\%$, slide `L6` tr. 16)!"),
            (r"$36.8\%$ ($e^{-1}$)", r"Sai: $36.8\%$ là tỷ lệ mẫu **bị bỏ sót** (không được chọn lần nào, dùng làm tập kiểm thử / *out-of-bag*)!"),
            (r"$50.0\%$", r"Sai: Không phải $1/2$."),
            (r"$100.0\%$", r"Sai: Chỉ xảy ra khi lấy mẫu **không hoàn lại** (hoán vị $D$); Bootstrap lấy mẫu **có hoàn lại** nên luôn có mẫu trùng lặp và mẫu bị sót."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 15–16 (Bootstrap sampling .632). Kiểm chứng bằng Python (`math-verification.py: gen-bootstrap-632`, `scriptVerified=true`).",
        r"Khoảng **$63.2\%$** số mẫu lọt vào tập huấn luyện bootstrap (và **$36.8\%$** còn lại không được chọn, dùng làm test/out-of-bag).",
        r"Đây cũng là cơ sở trực tiếp của kỹ thuật **Bagging** trong Random Forests (`L8` tr. 39): mỗi cây chỉ nhìn thấy trung bình $63.2\%$ số mẫu duy nhất của tập gốc $D$.",
        (
            ("Tính xác suất 1 lần rút trượt", r"Một mẫu cụ thể *không* được chọn trong $1$ lần rút ngẫu nhiên có xác suất bằng bao nhiêu?"),
            ("Lặp lại N lần độc lập", r"Xác suất *không* được chọn trong cả $N$ lần là $\left(1 - \frac{1}{N}\right)^N \to e^{-1} \approx 0.368$."),
            ("Lấy phần bù", r"Đề hỏi tỷ lệ **được chọn** vào tập huấn luyện: $1 - e^{-1} = ?$"),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-010", 16, "Bootstrap 0.632 probability")],
        ["bootstrap", "model-assessment", "bagging", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$P(\text{bị bỏ sót sau 1 lần}) = 1 - \frac{1}{N}$.",
            r"$P(\text{bị bỏ sót sau } N \text{ lần}) = \left(1 - \frac{1}{N}\right)^N \xrightarrow{N\to\infty} e^{-1} \approx 0.3679\ (36.8\%)$.",
            r"$P(\text{được chọn vào train}) = 1 - e^{-1} \approx 0.6321\ (63.2\%)$.",
        ],
        pitfalls=[r"Đọc nhầm giữa $63.2\%$ (trong train) và $36.8\%$ (ngoài train / OOB test)."],
        script_verified=True,
        takeaway="Bootstrap: **63.2%** train (có lặp) + **36.8%** test/OOB (chưa từng được chọn).",
    ),

    make_q(
        "it3190-q-gen-005", "it3190-tp-classification-metrics", "single_choice",
        r"Một bộ phân loại nhị phân cho kết quả trên tập kiểm thử: $TP = 40$, $FP = 10$, $FN = 30$, $TN = 120$. Giá trị **Precision**, **Recall** và **$F_1$-score** (cho lớp dương) lần lượt là bao nhiêu?",
        [
            (r"$\text{Precision} = 0.80,\ \text{Recall} = \frac{4}{7} \approx 0.571,\ F_1 = \frac{2}{3} \approx 0.667$", r"Đúng: $P = \frac{40}{40+10} = 0.80$; $R = \frac{40}{40+30} = \frac{4}{7}$; $F_1 = \frac{2PR}{P+R} = \frac{2TP}{2TP+FP+FN} = \frac{80}{120} = \frac{2}{3} \approx 0.667$."),
            (r"$\text{Precision} = 0.80,\ \text{Recall} = 0.571,\ F_1 = 0.686$", r"Sai: $0.686 = \frac{0.80 + 0.571}{2}$ là **trung bình cộng**, còn $F_1$ là **trung bình điều hòa** $\frac{2PR}{P+R}$ (`L6` tr. 26)!"),
            (r"$\text{Precision} = 0.571,\ \text{Recall} = 0.80,\ F_1 = 0.667$", r"Sai: Bị **đảo ngược** Precision ($\frac{TP}{TP+FP}$) và Recall ($\frac{TP}{TP+FN}$)!"),
            (r"$\text{Precision} = 0.80,\ \text{Recall} = 0.25,\ F_1 = 0.381$", r"Sai: Recall chia nhầm cho $TP + TN = 160$ thay vì $TP + FN = 70$."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L6-model-assessment.pdf` (`it3190-mat-010`) tr. 24–26. Kiểm chứng bằng Python (`math-verification.py: gen-f1-score`, `scriptVerified=true`).",
        r"$P = \frac{40}{50} = 0.80$, $R = \frac{40}{70} = \frac{4}{7} \approx 0.571$, $F_1 = \frac{2(40)}{80+10+30} = \frac{2}{3} \approx 0.667$.",
        r"Công thức $F_1 = \frac{2TP}{2TP + FP + FN}$ tính cực nhanh, tránh sai số làm tròn khi thay $P, R$ thập phân, và nhớ $F_1$ (trung bình điều hòa) luôn **nhỏ hơn hoặc bằng** trung bình cộng $\frac{P+R}{2}$!",
        (
            ("Tính P và R", r"$P = \frac{TP}{TP + FP}$, $R = \frac{TP}{TP + FN}$ (không dùng $TN$!)."),
            ("Phân biệt trung bình điều hòa vs cộng", r"$F_1 = \frac{2PR}{P+R} \le \frac{P+R}{2}$."),
            ("Mẹo tính nhanh F_1", r"$F_1 = \frac{2TP}{2TP + FP + FN} = \frac{80}{120} = ?$"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-010", 24, "Precision & Recall"), sr_slide("it3190-mat-010", 26, "F1-score")],
        ["metrics", "precision", "recall", "f1-score", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$P = \frac{TP}{TP + FP} = \frac{40}{40 + 10} = \frac{40}{50} = 0.80$.",
            r"$R = \frac{TP}{TP + FN} = \frac{40}{40 + 30} = \frac{4}{7} \approx 0.5714$.",
            r"$F_1 = \frac{2TP}{2TP + FP + FN} = \frac{2 \times 40}{80 + 10 + 30} = \frac{80}{120} = \frac{2}{3} \approx 0.6667$.",
        ],
        script_verified=True,
        takeaway=r"$F_1 = \frac{2PR}{P+R} = \frac{2TP}{2TP+FP+FN}$ là trung bình điều hòa (phạt nặng khi $P$ hoặc $R$ thấp).",
    ),

    make_q(
        "it3190-q-gen-006", "it3190-tp-distance-scaling", "single_choice",
        r"Trong giải thuật **k-NN có trọng số khoảng cách (distance-weighted k-NN, `L7` tr. 19–20)**, ta gán trọng số $w_i = \frac{1}{d(\mathbf{z}, \mathbf{x}_i)^2}$ cho mỗi láng giềng $\mathbf{x}_i$ nhằm mục đích chính gì?",
        [
            (r"Cho các láng giềng **gần** $\mathbf{z}$ hơn có tiếng nói (ảnh hưởng) lớn hơn các láng giềng xa hơn, đồng thời giúp giảm nhạy cảm với việc chọn $k$ hơi lớn", r"Đúng: Slide `L7` tr. 19–20 chỉ rõ trong k-NN đều, điểm rất gần và điểm xa (ở rìa $k$-lân cận) có trọng số bằng nhau; đánh trọng số $w_i = 1/d^2$ ưu tiên các láng giềng sát $\mathbf{z}$ hơn và hạn chế lấn lớp khi $k$ lớn."),
            (r"Giảm thời gian tính khoảng cách lúc dự đoán từ $O(Md)$ xuống $O(1)$", r"Sai: Vẫn phải tính khoảng cách $d(\mathbf{z}, \mathbf{x}_i)$ tới toàn bộ tập học."),
            (r"Cho phép bỏ qua hoàn toàn bước chuẩn hóa miền giá trị các thuộc tính", r"Sai: Vì $w_i$ tính trực tiếp từ $d(\mathbf{z}, \mathbf{x}_i)$, nếu không chuẩn hóa thì thuộc tính thang đo lớn vẫn lấn át khoảng cách!"),
            (r"Cho các láng giềng **xa** $\mathbf{z}$ hơn có trọng số lớn hơn để mượt hóa ranh giới", r"Sai: Ngược chiều — $d$ càng lớn thì $w_i = 1/d^2$ càng **nhỏ**."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L7-KNN.pdf` (`it3190-mat-011`) tr. 19–20 (Khoảng cách của các láng giềng — đánh trọng số nghịch đảo bình phương khoảng cách).",
        r"Distance-weighted k-NN ($w_i = 1/d^2$) cho láng giềng **gần hơn** ảnh hưởng lớn hơn, giảm tác động của các điểm xa khi $k$ lớn.",
        r"Lưu ý trường hợp biên: nếu mẫu mới $\mathbf{z}$ trùng khít một mẫu học $\mathbf{x}_j$ ($d(\mathbf{z}, \mathbf{x}_j) = 0$), ta trả về trực tiếp nhãn/giá trị $y_j$ (tránh chia cho $0$). Với hồi quy có trọng số: $\hat{y} = \frac{\sum w_i y_i}{\sum w_i}$.",
        (
            ("Xét hàm f(d) = 1/d^2", r"Khi $d$ tăng (điểm xa hơn), $w_i$ tăng hay giảm?"),
            ("So sánh với k-NN bỏ phiếu đều", r"Nếu $k=5$ gồm 2 điểm rất gần ($d=0.1$, lớp A) và 3 điểm rất xa ($d=10$, lớp B), lớp nào nên thắng?"),
            ("Kiểm tra độ phức tạp", r"Đánh trọng số có loại bỏ việc tính khoảng cách tới $M$ mẫu không?"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-011", 19, "Neighbor distance weighting"), sr_slide("it3190-mat-011", 20, "Weighted k-NN formula")],
        ["knn", "weighted-knn", "distance", "generated-practice"],
        takeaway=r"Weighted k-NN ($w_i = 1/d(\mathbf{z}, \mathbf{x}_i)^2$): gần $\to$ trọng số lớn; nếu $d=0$ thì trả trực tiếp $y_i$.",
    ),

    make_q(
        "it3190-q-gen-007", "it3190-tp-probability-bayes", "single_choice",
        r"Cho bài toán phân lớp nhị phân với xác suất tiên nghiệm $P(c=1) = 0.2$, $P(c=0) = 0.8$ và khả năng (likelihood) $P(\mathbf{x} \mid c=1) = 0.6$, $P(\mathbf{x} \mid c=0) = 0.1$. Theo **định lý Bayes**, xác suất hậu nghiệm $P(c=1 \mid \mathbf{x})$ bằng bao nhiêu?",
        [
            (r"$0.60$", r"Đúng: $P(c=1 \mid \mathbf{x}) = \frac{0.6 \times 0.2}{0.6 \times 0.2 + 0.1 \times 0.8} = \frac{0.12}{0.12 + 0.08} = \frac{0.12}{0.20} = 0.60$."),
            (r"$0.12$", r"Sai: $0.12 = P(\mathbf{x}, c=1)$ mới là **tử số** (xác suất đồng thời), quên chia cho $P(\mathbf{x}) = 0.20$!"),
            (r"$0.857$", r"Sai: $\frac{0.6}{0.6 + 0.1} = 0.857$ là quên nhân với xác suất tiên nghiệm $P(c)$ (tương đương giả định nhầm prior đều $0.5/0.5$)!"),
            (r"$0.40$", r"Sai: $0.40 = \frac{0.08}{0.20}$ là xác suất hậu nghiệm của lớp còn lại $P(c=0 \mid \mathbf{x})$!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 23 (Định lý Bayes & quy tắc tổng). Kiểm chứng bằng Python (`math-verification.py: gen-bayes-posterior`, `scriptVerified=true`).",
        r"$P(c=1 \mid \mathbf{x}) = \frac{0.12}{0.12 + 0.08} = 0.60$ (và $P(c=0 \mid \mathbf{x}) = 0.40 \implies$ chọn lớp $c=1$).",
        r"Áp dụng đồng thời quy tắc nhân và quy tắc tổng (`L9` tr. 21–23): mẫu số $P(\mathbf{x}) = \sum_c P(\mathbf{x} \mid c)P(c) = 0.12 + 0.08 = 0.20$ giúp chuẩn hóa tổng hậu nghiệm bằng $1$.",
        (
            ("Viết định lý Bayes", r"$P(c=1|\mathbf{x}) = \frac{P(\mathbf{x}|c=1)P(c=1)}{P(\mathbf{x})}$."),
            ("Tính hai xác suất đồng thời", r"$P(\mathbf{x}, c=1) = 0.6 \times 0.2 = 0.12$ và $P(\mathbf{x}, c=0) = 0.1 \times 0.8 = 0.08$."),
            ("Chia cho tổng evidence", r"$P(\mathbf{x}) = 0.12 + 0.08 = 0.20 \implies \frac{0.12}{0.20} = ?$"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-013", 23, "Bayes theorem")],
        ["bayes-theorem", "posterior", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"Tử số: $P(\mathbf{x} \mid c=1)P(c=1) = 0.6 \times 0.2 = 0.12$.",
            r"Phần còn lại: $P(\mathbf{x} \mid c=0)P(c=0) = 0.1 \times 0.8 = 0.08$.",
            r"Mẫu số (evidence): $P(\mathbf{x}) = 0.12 + 0.08 = 0.20$.",
            r"Hậu nghiệm: $P(c=1 \mid \mathbf{x}) = \frac{0.12}{0.20} = 0.60$.",
        ],
        script_verified=True,
        takeaway=r"Đừng quên nhân prior $P(c)$ và chia cho $P(\mathbf{x}) = \sum_c P(\mathbf{x}|c)P(c)$ khi tính xác suất hậu nghiệm chính xác.",
    ),

    make_q(
        "it3190-q-gen-008", "it3190-tp-mle-map-naive-bayes", "single_choice",
        r"Giả thiết **“ngây thơ” (Naïve)** trong bộ phân loại **Naïve Bayes** (`L9` tr. 19–20, 40–43) phát biểu điều gì?",
        [
            (r"Các thuộc tính đầu vào $x_1, x_2, \dots, x_n$ **độc lập có điều kiện** với nhau khi biết trước nhãn lớp $c$: $P(\mathbf{x} \mid c) = \prod_{j=1}^n P(x_j \mid c)$", r"Đúng: Nhờ giả thiết độc lập có điều kiện theo lớp $c$, số tham số cần ước lượng giảm mạnh (ví dụ trong Gaussian NB, ma trận hiệp phương sai $\Sigma_c$ trở thành **ma trận đường chéo**!)."),
            (r"Các nhãn lớp $c_1, \dots, c_C$ luôn có xác suất tiên nghiệm bằng nhau $P(c_k) = 1/C$", r"Sai: Naïve Bayes ước lượng prior $P(c)$ từ tỷ lệ tần suất từng lớp trong tập học, không ép bằng nhau."),
            (r"Các thuộc tính đầu vào độc lập biên tuyệt đối và cũng độc lập với nhãn lớp $c$", r"Sai: Nếu $x_j$ độc lập với nhãn lớp $c$ thì $P(x_j \mid c) = P(x_j)$ và thuộc tính sẽ vô dụng hoàn toàn cho việc phân lớp!"),
            (r"Dữ liệu huấn luyện phải có thể phân tách tuyến tính hoàn toàn", r"Sai: Đó là điều kiện của hard-margin SVM / Perceptron, không phải Naïve Bayes."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 19–20 (độc lập có điều kiện) và tr. 39–43 (Gaussian & Multinomial Naïve Bayes).",
        r"Naïve Bayes giả thiết các đặc trưng $x_1, \dots, x_n$ **độc lập có điều kiện khi đã biết nhãn lớp $c$**: $P(\mathbf{x} \mid c) = \prod_{j=1}^n P(x_j \mid c)$.",
        r"Chú ý sự khác biệt then chốt giữa *độc lập biên* $P(x_1, x_2) = P(x_1)P(x_2)$ và *độc lập có điều kiện* $P(x_1, x_2 \mid c) = P(x_1 \mid c)P(x_2 \mid c)$: khi biết lớp `c = spam`, việc xuất hiện từ `free` và từ `prize` được giả sử độc lập nhau.",
        (
            ("Tại sao gọi là 'ngây thơ'?", r"Trong thực tế các từ trong văn bản hay các thuộc tính thường tương quan nhau, nhưng mô hình đơn giản hóa $P(x_1, \dots, x_n \mid c)$ thành tích."),
            ("Điều kiện phía sau dấu `|`", r"Sự độc lập giữa $x_1, \dots, x_n$ được xét *khi biết trước* đại lượng nào?"),
            ("Loại câu 'độc lập với nhãn c'", r"Nếu đặc trưng độc lập với $c$ thì có dự đoán được $c$ không?"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-013", 20, "Conditional independence"), sr_slide("it3190-mat-013", 40, "Gaussian Naive Bayes")],
        ["naive-bayes", "conditional-independence", "generated-practice"],
        takeaway=r"Naïve Bayes: $P(x_1, \dots, x_n \mid c) = \prod_{j=1}^n P(x_j \mid c)$ (độc lập **có điều kiện** theo $c$).",
    ),

    # --- Chapter 09: EM & GMM (5 VERIFIED questions so ch-09 reaches >=5 VERIFIED despite 0 in raw finals!) ---
    make_q(
        "it3190-q-gen-009", "it3190-tp-em-algorithm", "single_choice",
        r"Xét mô hình hỗn hợp Gaussian (**GMM**) 1 chiều gồm $2$ thành phần cân bằng $\pi_1 = \pi_2 = 0.5$ với $\mathcal{N}(\mu_1 = 0, \sigma_1^2 = 1)$ và $\mathcal{N}(\mu_2 = 2, \sigma_2^2 = 1)$. Ở **bước E (E-step)** của thuật toán EM, xác suất hậu nghiệm (*responsibility*) $\gamma(z_{i1}) = P(z_i = 1 \mid x_i = 0)$ xấp xỉ bằng bao nhiêu?",
        [
            (r"$0.881$ ($\frac{1}{1 + e^{-2}}$)", r"Đúng: $\gamma_1 = \frac{0.5\,\mathcal{N}(0|0,1)}{0.5\,\mathcal{N}(0|0,1) + 0.5\,\mathcal{N}(0|2,1)} = \frac{e^0}{e^0 + e^{-(0-2)^2/2}} = \frac{1}{1 + e^{-2}} \approx \mathbf{0.8808}$!"),
            (r"$0.500$", r"Sai: $0.500$ xảy ra tại điểm chính giữa $x = 1$ (cách đều $\mu_1=0$ và $\mu_2=2$), còn $x = 0$ nằm ngay tại tâm $\mu_1$ nên $\gamma_1$ phải lớn hơn $0.5$ rất nhiều."),
            (r"$0.119$ ($\frac{e^{-2}}{1 + e^{-2}}$)", r"Sai: $0.119$ là xác suất thuộc thành phần thứ **2**: $\gamma(z_{i2}) = 1 - \gamma(z_{i1})$!"),
            (r"$1.000$", r"Sai: Gán cứng $1$ hoặc $0$ là **K-means**; GMM/EM là **phân cụm mềm** (soft assignment), vì mật độ Gaussian dương trên toàn $\mathbb{R}$ nên $\gamma_1 \in (0, 1)$!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Câu luyện tập lấp khoảng trống `it3190-ch-09` (EM & GMM — 0 câu trong 5 đề CK gốc dù chiếm trọn slide `L9.1`, 21 trang!). Slide `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 9–10. Kiểm chứng bằng Python (`math-verification.py: gen-em-gmm-estep`, `scriptVerified=true`).",
        r"Tại $x_i = 0$: $\gamma(z_{i1}) = \frac{1}{1 + e^{-2}} \approx \mathbf{0.881}$ (và $\gamma(z_{i2}) \approx 0.119$).",
        r"Vì hai thành phần có cùng trọng số $\pi_1 = \pi_2 = 0.5$ và cùng phương sai $\sigma^2 = 1$, thừa số $0.5 / \sqrt{2\pi}$ triệt tiêu sạch ở cả tử và mẫu, chỉ còn lại tỷ số hàm mũ $e^{-\frac{1}{2}(x-\mu_k)^2}$!",
        (
            ("Công thức bước E của GMM", r"$\gamma(z_{ik}) = \frac{\pi_k \mathcal{N}(x_i \mid \mu_k, \sigma_k^2)}{\sum_{j=1}^K \pi_j \mathcal{N}(x_i \mid \mu_j, \sigma_j^2)}$."),
            ("Rút gọn hằng số chung", r"Vì $\pi_1 = \pi_2$ và $\sigma_1 = \sigma_2 = 1$, triệt tiêu $\frac{0.5}{\sqrt{2\pi}}$ ở tử và mẫu."),
            ("Thay x_i = 0", r"Tử số $e^{0} = 1$; thành phần 2 là $e^{-(0-2)^2/2} = e^{-2} \approx 0.1353$."),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-014", 9, "EM for GMM E-step"), sr_slide("it3190-mat-014", 10, "Responsibility calculation")],
        ["em-algorithm", "gmm", "e-step", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$\mathcal{N}(0 \mid 0, 1) \propto e^{-\frac{(0-0)^2}{2}} = 1$;\quad $\mathcal{N}(0 \mid 2, 1) \propto e^{-\frac{(0-2)^2}{2}} = e^{-2} \approx 0.135335$.",
            r"Do $\pi_1 = \pi_2 = 0.5$: $\gamma(z_{i1}) = \frac{1}{1 + e^{-2}} \approx \frac{1}{1.135335} \approx \mathbf{0.8808}$.",
            r"Kiểm tra: $\gamma(z_{i2}) = 1 - 0.8808 = 0.1192$ ($\gamma_1 + \gamma_2 = 1$).",
        ],
        script_verified=True,
        takeaway="E-step trong GMM tính *trách nhiệm mềm* $\\gamma(z_{ik}) \\in (0, 1)$ theo định lý Bayes.",
    ),

    make_q(
        "it3190-q-gen-010", "it3190-tp-em-algorithm", "single_choice",
        r"Trong **bước M (M-step)** của thuật toán EM cho GMM 1 chiều trên $3$ điểm dữ liệu $x_1 = 0, x_2 = 2, x_3 = 4$, giả sử bước E đã tính được xác suất hậu nghiệm cho cụm $1$ là $\gamma_{11} = 0.8,\ \gamma_{21} = 0.2,\ \gamma_{31} = 0.0$. Giá trị cập nhật mới của trung bình $\mu_1^{\text{new}}$ và trọng số trộn $\pi_1^{\text{new}}$ lần lượt là bao nhiêu?",
        [
            (r"$\mu_1^{\text{new}} = 0.4,\ \pi_1^{\text{new}} = \frac{1}{3}$", r"Đúng: Số mẫu hiệu dụng $N_1 = \sum_{i=1}^3 \gamma_{i1} = 0.8 + 0.2 + 0 = 1.0$; $\mu_1^{\text{new}} = \frac{0(0.8) + 2(0.2) + 4(0)}{1.0} = 0.4$; $\pi_1^{\text{new}} = \frac{N_1}{N} = \frac{1}{3}$."),
            (r"$\mu_1^{\text{new}} = 2.0,\ \pi_1^{\text{new}} = \frac{1}{3}$", r"Sai: $2.0 = \frac{0+2+4}{3}$ là trung bình không trọng số của cả 3 điểm, không nhân trọng số $\gamma_{i1}$!"),
            (r"$\mu_1^{\text{new}} = 0.4,\ \pi_1^{\text{new}} = 1.0$", r"Sai: Quên chia $N_1 = 1.0$ cho tổng số mẫu $N = 3$ khi tính $\pi_1$!"),
            (r"$\mu_1^{\text{new}} = \frac{0.4}{3} \approx 0.133,\ \pi_1^{\text{new}} = \frac{1}{3}$", r"Sai: $\mu_1^{\text{new}}$ phải chia cho **$N_1 = \sum \gamma_{i1} = 1.0$**, KHÔNG chia cho $N = 3$!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 10 (M-step cập nhật $\mu_k, \Sigma_k, \pi_k$). Kiểm chứng bằng Python (`math-verification.py: gen-em-gmm-mstep`, `scriptVerified=true`).",
        r"$N_1 = 1.0 \implies \mu_1^{\text{new}} = 0.4$ (trung bình có trọng số $\gamma_{i1}$) và $\pi_1^{\text{new}} = \frac{N_1}{N} = \frac{1}{3}$.",
        r"So sánh với K-means: nếu $\gamma_{ik} \in \{0, 1\}$ (gán cứng), công thức $\mu_k = \frac{\sum \gamma_{ik} x_i}{\sum \gamma_{ik}}$ suy biến chính xác thành trung bình cộng tâm cụm $m_k = \frac{1}{|C_k|}\sum_{x\in C_k} x$ của K-means!",
        (
            ("Tính N_1 trước", r"$N_1 = \gamma_{11} + \gamma_{21} + \gamma_{31} = 0.8 + 0.2 + 0.0 = ?$"),
            ("Mẫu số của mu_1 vs pi_1", r"$\mu_1^{\text{new}} = \frac{1}{N_1}\sum \gamma_{i1} x_i$ (chia $N_1$); còn $\pi_1^{\text{new}} = \frac{N_1}{N}$ (chia $N=3$)!"),
            ("Tính tử số có trọng số", r"$0 \times 0.8 + 2 \times 0.2 + 4 \times 0.0 = 0.4$."),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-014", 10, "EM for GMM M-step")],
        ["em-algorithm", "gmm", "m-step", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$N_1 = \sum_{i=1}^3 \gamma_{i1} = 0.8 + 0.2 + 0.0 = 1.0$.",
            r"$\mu_1^{\text{new}} = \frac{0.8(0) + 0.2(2) + 0.0(4)}{1.0} = \frac{0.4}{1.0} = 0.4$.",
            r"$\pi_1^{\text{new}} = \frac{N_1}{N} = \frac{1.0}{3} = \frac{1}{3}$.",
        ],
        script_verified=True,
        takeaway=r"M-step GMM: $\mu_k$ chia $N_k = \sum_i \gamma_{ik}$, còn $\pi_k = N_k / N$.",
    ),

    make_q(
        "it3190-q-gen-011", "it3190-tp-gmm-latent", "multiple_choice",
        r"So sánh **GMM (huấn luyện bằng EM)** với **K-means** (`L9.1` tr. 5–6, 12), những phát biểu nào sau đây là **ĐÚNG**?",
        [
            (r"K-means thực hiện gán cụm **cứng** (mỗi điểm thuộc đúng 1 cụm), còn GMM thực hiện gán cụm **mềm** (xác suất hậu nghiệm thuộc từng cụm $\gamma_{ik} \in [0, 1]$)", r"Đúng: Slide `L9.1` tr. 6, 12."),
            (r"GMM linh hoạt hơn K-means vì mô hình hóa được cả **ma trận hiệp phương sai $\Sigma_k$** (cụm hình elip kích thước/hướng khác nhau), trong khi K-means Euclid phù hợp nhất với cụm hình cầu", r"Đúng: Slide `L4-5` tr. 24 và `L9.1` tr. 12 — K-means có thể xem là trường hợp giới hạn của GMM khi $\Sigma_k = \epsilon I$ với $\epsilon \to 0$."),
            (r"GMM luôn đảm bảo hội tụ tới cực đại **toàn cục** của log-likelihood bất kể khởi tạo", r"Sai: Giống K-means, EM cho GMM chỉ hội tụ tới **cực đại địa phương** (hoặc điểm yên ngựa) phụ thuộc tham số khởi tạo (`L9.1` tr. 15–17)!"),
            (r"GMM là thuật toán học **có giám sát** nên yêu cầu nhãn cụm $z_i$ cho sẵn", r"Sai: Chỉ số cụm $z_i$ là **biến ẩn (latent variable)** chưa biết; GMM là học không giám sát."),
        ],
        [0, 1], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 5–6 (liên hệ GMM & K-means), tr. 12 (bảng so sánh GMM vs K-means), tr. 15–17 (hội tụ cục bộ).",
        r"GMM dùng gán **mềm** (xác suất) và nắm được cụm hình **elip** nhờ $\Sigma_k$; cả GMM lẫn K-means đều là học không giám sát và chỉ hội tụ cục bộ.",
        r"Khi cố định $\pi_k = 1/K$, $\Sigma_k = \epsilon I$ và cho $\epsilon \to 0^+$, xác suất hậu nghiệm $\gamma_{ik}$ của GMM dồn hết $1$ vào tâm $\mu_k$ gần $x_i$ nhất theo khoảng cách Euclid — thu lại đúng thuật toán K-means (`L9.1` tr. 6, 12).",
        (
            ("Phân biệt hard vs soft clustering", r"K-means gán nhãn $\{0, 1\}$ hay xác suất trong $[0, 1]$?"),
            ("Hình dạng cụm", r"K-means Euclid tạo cụm dạng gì? Ma trận $\Sigma_k$ của GMM cho phép cụm dạng gì?"),
            ("Điểm yếu chung", r"Cả EM và K-means có tránh được cực trị địa phương không?"),
        ),
        "STANDARD", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-014", 12, "GMM vs K-means comparison")],
        ["gmm", "em-algorithm", "k-means", "comparison", "generated-practice"],
        takeaway="K-means = trường hợp đặc biệt giới hạn (hard assignment, hình cầu $\\epsilon I$) của GMM.",
    ),

    make_q(
        "it3190-q-gen-016", "it3190-tp-em-algorithm", "single_choice",
        r"Theo lý thuyết hội tụ của thuật toán **EM (Expectation–Maximization)** (`L9.1` tr. 7–8, 15–17), tại sao cực đại hóa **cận dưới (lower bound)** $\mathcal{L}(q, \theta)$ lại đảm bảo giá trị log-likelihood dữ liệu $\log P(D \mid \theta)$ **không bao giờ giảm** sau mỗi vòng lặp?",
        [
            (r"Bước E chọn $q^{(t)}(Z) = P(Z \mid D, \theta^{(t)})$ để cận dưới chạm khít $\log P(D \mid \theta^{(t)})$ (KL divergence $= 0$); Bước M tối đa hóa $\mathcal{L}(q^{(t)}, \theta)$ theo $\theta$ nên $\log P(D \mid \theta^{(t+1)}) \ge \mathcal{L}(q^{(t)}, \theta^{(t+1)}) \ge \mathcal{L}(q^{(t)}, \theta^{(t)}) = \log P(D \mid \theta^{(t)})$", r"Đúng: Chuỗi bất đẳng thức kinh điển của EM (`L9.1` tr. 7–8, 15) chứng minh $\log P(D \mid \theta)$ tăng đơn điệu (không giảm) sau mỗi vòng E–M."),
            (r"Vì hàm $\log P(D \mid \theta)$ của GMM là hàm lõm chặt nên đạo hàm bằng $0$ cho ngay cực đại toàn cục", r"Sai: $\log P(D \mid \theta)$ của GMM **không lõm** (có tổng bên trong $\log$ nên không có nghiệm đóng và có nhiều cực đại địa phương, `L9` tr. 44–45)."),
            (r"Vì EM chỉ cập nhật tham số khi lỗi trên tập kiểm thử giảm", r"Sai: EM tối ưu log-likelihood trên tập dữ liệu quan sát $D$ không nhãn, không dùng tập kiểm thử có nhãn."),
            (r"Vì cận dưới luôn **lớn hơn hoặc bằng** $\log P(D \mid \theta)$ tại mọi $\theta$", r"Sai: *Cận dưới* (lower bound) luôn thỏa $\mathcal{L}(q, \theta) \le \log P(D \mid \theta)$ (theo bất đẳng thức Jensen)."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 7–8 (cận dưới lower bound & cực đại hóa cận dưới) và tr. 15–16 (điều kiện hội tụ, tính đơn điệu).",
        r"Bước E làm cận dưới **chạm khít** $\log P(D|\theta^{(t)})$; Bước M **đẩy cận dưới lên** $\implies \log P(D|\theta)$ không bao giờ giảm.",
        r"Ta có phân rã $\log P(D \mid \theta) = \mathcal{L}(q, \theta) + \text{KL}\big(q(Z) \,\|\, P(Z \mid D, \theta)\big) \ge \mathcal{L}(q, \theta)$ (do $\text{KL} \ge 0$). Nhờ đó EM hội tụ đơn điệu về một điểm dừng / cực đại địa phương (chú ý có thể gặp suy biến $\sigma_k \to 0$ nếu một thành phần co vào đúng $1$ điểm dữ liệu!).",
        (
            ("Chiều bất đẳng thức của cận dưới", r"$\mathcal{L}(q, \theta)$ nhỏ hơn hay lớn hơn $\log P(D \mid \theta)$?"),
            ("Mục đích của Bước E", r"Chọn phân phối $q(Z)$ như thế nào để dấu `=` xảy ra tại $\theta^{(t)}$?"),
            ("Mục đích của Bước M", r"Giữ cố định $q^{(t)}$, cực đại hóa $\mathcal{L}(q^{(t)}, \theta)$ theo $\theta$."),
        ),
        "ADVANCED", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-014", 7, "Lower bound"), sr_slide("it3190-mat-014", 15, "EM convergence proof")],
        ["em-algorithm", "lower-bound", "convergence", "generated-practice"],
        takeaway=r"EM: $\log P(D|\theta^{(t+1)}) \ge \mathcal{L}(q^{(t)}, \theta^{(t+1)}) \ge \mathcal{L}(q^{(t)}, \theta^{(t)}) = \log P(D|\theta^{(t)})$.",
    ),

    make_q(
        "it3190-q-gen-017", "it3190-tp-gmm-latent", "single_choice",
        r"Trong mô hình hỗn hợp Gaussian (**GMM**) gồm $K$ thành phần trên không gian $\mathbb{R}^d$: $p(\mathbf{x}) = \sum_{k=1}^K \pi_k \mathcal{N}(\mathbf{x} \mid \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)$, bộ tham số cần học gồm những gì và các trọng số trộn $\pi_k$ phải thỏa điều kiện nào?",
        [
            (r"Tham số $\{(\pi_k, \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)\}_{k=1}^K$, với $\pi_k \ge 0$ và $\sum_{k=1}^K \pi_k = 1$", r"Đúng: Slide `L9` tr. 30–31 & `L9.1` tr. 5–6: $\pi_k = P(z = k)$ là phân phối xác suất tiên nghiệm trên $K$ thành phần nên không âm và có tổng bằng $1$; mỗi thành phần có vector trung bình $\boldsymbol{\mu}_k \in \mathbb{R}^d$ và ma trận hiệp phương sai $\boldsymbol{\Sigma}_k \in \mathbb{R}^{d\times d}$ đối xứng xác định dương."),
            (r"Chỉ cần học $\{\boldsymbol{\mu}_k\}_{k=1}^K$, với $\sum_{k=1}^K \pi_k = K$", r"Sai: Thiếu $\pi_k, \boldsymbol{\Sigma}_k$, và $\sum \pi_k$ phải bằng $1$ để $\int p(\mathbf{x})d\mathbf{x} = 1$."),
            (r"Tham số $\{(\pi_k, \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)\}_{k=1}^K$, với $\pi_k \in \mathbb{R}$ tùy ý (có thể âm)", r"Sai: Nếu $\pi_k < 0$ thì $p(\mathbf{x})$ có thể âm, vi phạm điều kiện hàm mật độ xác suất."),
            (r"Chỉ cần học $K$ siêu phẳng $(\mathbf{w}_k, b_k)$ và các biến slack $\xi_i$", r"Sai: Đó là tham số của **SVM**, không phải GMM."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L9-prob-model.pdf` (`it3190-mat-013`) tr. 30–31 (định nghĩa GMM) và `L9.1-pro-models-em.pdf` (`it3190-mat-014`) tr. 5 (tham số GMM).",
        r"GMM được tham số hóa bởi $\{(\pi_k, \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)\}_{k=1}^K$ với $\pi_k \ge 0$ và $\sum_{k=1}^K \pi_k = 1$.",
        r"Để $p(\mathbf{x}) = \sum_{k=1}^K \pi_k \mathcal{N}(\mathbf{x} \mid \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)$ là một hàm mật độ xác suất hợp lệ ($p(\mathbf{x}) \ge 0$ và $\int p(\mathbf{x})d\mathbf{x} = 1$), do mỗi $\mathcal{N}$ đã tích phân bằng $1$, bắt buộc $\pi_k \ge 0$ và $\sum_{k=1}^K \pi_k = 1$.",
        (
            ("Điều kiện hàm mật độ xác suất", r"Lấy tích phân $\int p(\mathbf{x}) d\mathbf{x} = \sum_{k=1}^K \pi_k \cdot 1$ phải bằng mấy?"),
            ("Ý nghĩa xác suất của pi_k", r"$\pi_k = P(z_i = k)$ — xác suất có được âm không?"),
            ("Tham số của 1 Gaussian đa biến", r"Mỗi thành phần $\mathcal{N}(\boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)$ gồm hai tham số nào?"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-013", 30, "GMM definition"), sr_slide("it3190-mat-014", 5, "GMM parameters")],
        ["gmm", "gaussian", "latent-variable", "generated-practice"],
        takeaway=r"GMM: $\{(\pi_k, \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)\}_{k=1}^K$ với $\pi_k \ge 0,\ \sum_{k=1}^K \pi_k = 1$ (xác suất biến ẩn $z$).",
    ),

    make_q(
        "it3190-q-gen-012", "it3190-tp-mlp-backprop", "single_choice",
        r"Với hàm kích hoạt Sigmoid chuẩn $\sigma(z) = \frac{1}{1 + e^{-z}}$ (`L10` tr. 11), đạo hàm $\sigma'(z) = \sigma(z)(1 - \sigma(z))$ tại $z = 0$ bằng bao nhiêu (và đây cũng là giá trị cực đại của $\sigma'(z)$)?",
        [
            (r"$0.25$", r"Đúng: $\sigma(0) = \frac{1}{1+e^0} = 0.5 \implies \sigma'(0) = 0.5 \times (1 - 0.5) = \mathbf{0.25}$! Chính vì $\sigma'(z) \le 0.25$ mọi $z$ nên nhân dồn qua nhiều tầng ẩn trong Backpropagation dễ gây **vanishing gradient**!"),
            (r"$0.50$", r"Sai: $0.50$ là **giá trị hàm** $\sigma(0)$, chưa nhân thêm $(1 - \sigma(0))$!"),
            (r"$1.00$", r"Sai: $1.00$ là đạo hàm cực đại của hàm $\tanh(z)$ tại $z = 0$ (và của $\text{ReLU}(z)$ với $z > 0$), không phải Sigmoid!"),
            (r"$0.00$", r"Sai: $\sigma'(z) \to 0$ chỉ khi $|z| \to +\infty$ (vùng bão hòa, `L10` tr. 62)."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L10-neural-network.pdf` (`it3190-mat-004`) tr. 11 (đạo hàm Sigmoid) và tr. 62 (bão hòa). Kiểm chứng bằng Python (`math-verification.py: gen-sigmoid-deriv`, `scriptVerified=true`).",
        r"Tại $z = 0$: $\sigma(0) = 0.5$ và $\sigma'(0) = 0.5(1 - 0.5) = \mathbf{0.25}$ (cực đại toàn cục của $\sigma'$).",
        r"Vì $0 < \sigma'(z) \le 0.25$, nếu một mạng sâu có $L$ tầng ẩn dùng Sigmoid, quy tắc dây chuyền (chain rule) trong lan truyền ngược nhân dồn $L$ thừa số $\le 0.25$, khiến gradient giảm theo hàm mũ $(\le 4^{-L})$.",
        (
            ("Tính sigma(0)", r"Thay $z = 0$ vào $\frac{1}{1 + e^{-z}}$ (nhớ $e^0 = 1$)."),
            ("Thay vào công thức đạo hàm", r"$\sigma'(0) = \sigma(0)(1 - \sigma(0))$."),
            ("So sánh với 1", r"$0.5 \times 0.5 = ?$"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-004", 11, "Sigmoid derivative")],
        ["neural-network", "sigmoid", "backpropagation", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$\sigma(0) = \frac{1}{1 + e^0} = \frac{1}{2} = 0.5$.",
            r"$\sigma'(0) = \sigma(0)(1 - \sigma(0)) = 0.5 \times 0.5 = 0.25$.",
        ],
        script_verified=True,
        takeaway=r"Sigmoid: $\max_z \sigma'(z) = \sigma'(0) = 0.25$ $\implies$ nhân nhiều tầng dễ làm triệt tiêu gradient.",
    ),

    make_q(
        "it3190-q-gen-013", "it3190-tp-nonlinear-kernels", "single_choice",
        r"Cho hai vector trong không gian đầu vào $\mathbf{x} = (1, 2)$ và $\mathbf{z} = (3, 1)$, cùng **hàm nhân đa thức (polynomial kernel)** bậc $2$: $K(\mathbf{x}, \mathbf{z}) = (\langle \mathbf{x}, \mathbf{z} \rangle + 1)^2$ (`L11` tr. 45, 48). Giá trị $K(\mathbf{x}, \mathbf{z})$ bằng bao nhiêu?",
        [
            (r"$36$", r"Đúng: $\langle \mathbf{x}, \mathbf{z} \rangle = 1\cdot 3 + 2\cdot 1 = 5 \implies K(\mathbf{x}, \mathbf{z}) = (5 + 1)^2 = 6^2 = \mathbf{36}$ (bằng chính xác tích vô hướng $\langle \phi(\mathbf{x}), \phi(\mathbf{z}) \rangle$ trong không gian đặc trưng $6$ chiều mà không cần tính $\phi$!)."),
            (r"$25$", r"Sai: $25 = 5^2$ — **quên cộng $1$** trước khi bình phương!"),
            (r"$26$", r"Sai: $26 = 5^2 + 1$ — bình phương trước rồi mới cộng $1$, sai dấu ngoặc!"),
            (r"$12$", r"Sai: $12 = (5+1)\times 2$ — nhân $2$ thay vì mũ $2$."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 44–46, 48 (Polynomial kernel trick). Kiểm chứng cả $K(x,z)$ lẫn $\langle \phi(x), \phi(z) \rangle$ 6 chiều bằng Python (`math-verification.py: gen-poly-kernel`, `scriptVerified=true`).",
        r"$\langle \mathbf{x}, \mathbf{z} \rangle = 5 \implies K(\mathbf{x}, \mathbf{z}) = (5 + 1)^2 = \mathbf{36}$.",
        r"Ánh xạ tường minh tương ứng là $\phi(v_1, v_2) = (1, \sqrt{2}v_1, \sqrt{2}v_2, v_1^2, \sqrt{2}v_1 v_2, v_2^2) \in \mathbb{R}^6$. Tính trực tiếp $\langle \phi(1,2), \phi(3,1) \rangle = 1 + 6 + 4 + 9 + 12 + 4 = 36$ — nhưng **Kernel trick** tính ra $36$ chỉ bằng $1$ tích vô hướng 2D!",
        (
            ("Bước 1: tích vô hướng <x, z>", r"$\langle (1,2), (3,1) \rangle = 1\cdot 3 + 2\cdot 1 = ?$"),
            ("Bước 2: chú ý thứ tự dấu ngoặc", r"Cộng $1$ **trước**, rồi mới lấy bình phương."),
            ("Kiểm tra kết quả", r"$(5 + 1)^2 = 6^2 = ?$"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-005", 45, "Polynomial kernel example"), sr_slide("it3190-mat-005", 48, "Common kernel functions")],
        ["svm", "kernel-trick", "polynomial-kernel", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$\langle \mathbf{x}, \mathbf{z} \rangle = 1 \times 3 + 2 \times 1 = 3 + 2 = 5$.",
            r"$K(\mathbf{x}, \mathbf{z}) = (5 + 1)^2 = 6^2 = 36$.",
            r"Đối chiếu $\mathbb{R}^6$: $\langle (1, \sqrt{2}, 2\sqrt{2}, 1, 2\sqrt{2}, 4),\, (1, 3\sqrt{2}, \sqrt{2}, 9, 3\sqrt{2}, 1) \rangle = 1+6+4+9+12+4 = 36$.",
        ],
        script_verified=True,
        takeaway=r"Kernel trick: tính $K(\mathbf{x}, \mathbf{z}) = \langle \phi(\mathbf{x}), \phi(\mathbf{z}) \rangle$ ngay trong không gian gốc mà không cần xây tường minh $\phi(\mathbf{x})$.",
    ),

    make_q(
        "it3190-q-gen-014", "it3190-tp-hard-soft-svm", "single_choice",
        r"Một bộ phân loại hard-margin SVM tuyến tính tìm được siêu phẳng phân tách $H_0: 3x_1 + 4x_2 - 1 = 0$ (với hai siêu phẳng lề chuẩn hóa $H^+: 3x_1 + 4x_2 - 1 = +1$ và $H^-: 3x_1 + 4x_2 - 1 = -1$). **Độ rộng lề (margin)** giữa $H^+$ và $H^-$ bằng bao nhiêu?",
        [
            (r"$0.4$ ($\frac{2}{5}$)", r"Đúng: $\mathbf{w} = (3, 4) \implies \|\mathbf{w}\|_2 = \sqrt{3^2 + 4^2} = 5$. Độ rộng lề $d^+ + d^- = \frac{1}{\|\mathbf{w}\|} + \frac{1}{\|\mathbf{w}\|} = \frac{2}{\|\mathbf{w}\|} = \frac{2}{5} = \mathbf{0.4}$ (`L11` tr. 10–11)!"),
            (r"$0.2$ ($\frac{1}{5}$)", r"Sai: $\frac{1}{\|\mathbf{w}\|} = 0.2$ mới chỉ là **nửa lề** ($d^+$, khoảng cách từ $H_0$ tới $H^+$)!"),
            (r"$5.0$", r"Sai: $5$ là chuẩn $\|\mathbf{w}\|_2$ — nhớ lề **tỷ lệ nghịch** với $\|\mathbf{w}\|_2$!"),
            (r"$0.08$ ($\frac{2}{25}$)", r"Sai: Chia nhầm cho $\|\mathbf{w}\|_2^2 = 25$ thay vì $\|\mathbf{w}\|_2 = 5$!"),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Slide `L11-SVM.pdf` (`it3190-mat-005`) tr. 10–11 (mức lề $= d^+ + d^- = \frac{2}{\|\mathbf{w}\|_2}$). Kiểm chứng bằng Python (`math-verification.py: gen-svm-margin`, `scriptVerified=true`).",
        r"$\|\mathbf{w}\|_2 = \sqrt{3^2 + 4^2} = 5 \implies \text{margin} = \frac{2}{\|\mathbf{w}\|_2} = \frac{2}{5} = \mathbf{0.4}$.",
        r"Chú ý $b = -1$ **không** ảnh hưởng đến độ rộng lề (chỉ dịch song song cả 3 siêu phẳng $H^-, H_0, H^+$). Cực đại hóa $\frac{2}{\|\mathbf{w}\|}$ tương đương cực tiểu hóa $\frac{1}{2}\|\mathbf{w}\|^2$ (`L11` tr. 12)!",
        (
            ("Đọc vector pháp tuyến w", r"Từ $3x_1 + 4x_2 - 1 = 0$, $\mathbf{w} = (3, 4)$ ($b = -1$ không vào công thức $\|\mathbf{w}\|$)."),
            ("Tính chuẩn Euclid của w", r"$\|\mathbf{w}\|_2 = \sqrt{3^2 + 4^2} = ?$"),
            ("Công thức độ rộng toàn lề", r"$\text{margin} = d^+ + d^- = \frac{2}{\|\mathbf{w}\|_2}$ (đừng quên số $2$!)."),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-005", 10, "Computing SVM margin")],
        ["svm", "hard-margin", "margin", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"$\mathbf{w} = (3, 4) \implies \|\mathbf{w}\|_2 = \sqrt{9 + 16} = 5$.",
            r"$d^+ = d^- = \frac{1}{\|\mathbf{w}\|_2} = \frac{1}{5} = 0.2$.",
            r"Độ rộng lề $= d^+ + d^- = \frac{2}{\|\mathbf{w}\|_2} = \frac{2}{5} = 0.4$.",
        ],
        script_verified=True,
        takeaway=r"Margin SVM chuẩn hóa $= \frac{2}{\|\mathbf{w}\|_2}$ ($b$ không ảnh hưởng độ rộng lề).",
    ),

    make_q(
        "it3190-q-gen-015", "it3190-tp-support-confidence", "single_choice",
        r"*(Luyện tập tính tay trên bảng 6 giao dịch của đề IT3191E 20222 tr. 14)* Cho $6$ giao dịch: $T_1=\{A,B,E\}$, $T_2=\{A,B\}$, $T_3=\{A,B,D\}$, $T_4=\{A,C\}$, $T_5=\{C,D\}$, $T_6=\{A,D,E\}$. Độ hỗ trợ (**support**) và độ tin cậy (**confidence**) của luật kết hợp **$A \to B$** lần lượt bằng bao nhiêu?",
        [
            (r"$\text{sup}(A \to B) = 0.50\ (3/6),\ \text{conf}(A \to B) = 0.60\ (3/5)$", r"Đúng: Có $3$ giao dịch chứa cả $\{A, B\}$ ($T_1, T_2, T_3$) trên tổng $6$ $\Rightarrow \text{sup} = 3/6 = 0.50$. Có $5$ giao dịch chứa $A$ ($T_1, T_2, T_3, T_4, T_6$) $\Rightarrow \text{conf}(A \to B) = 3/5 = 0.60$!"),
            (r"$\text{sup}(A \to B) = 0.50\ (3/6),\ \text{conf}(A \to B) = 1.00\ (3/3)$", r"Sai: $\frac{3}{3} = 1.00$ là **$\text{conf}(B \to A)$** (chia cho `count(B) = 3`), **không** phải $\text{conf}(A \to B)$!"),
            (r"$\text{sup}(A \to B) = 0.83\ (5/6),\ \text{conf}(A \to B) = 0.60\ (3/5)$", r"Sai: $5/6$ là $\text{sup}(A)$, còn $\text{sup}(A \to B) = \text{sup}(A \cup B) = 3/6$!"),
            (r"$\text{sup}(A \to B) = 0.60\ (3/5),\ \text{conf}(A \to B) = 0.50\ (3/6)$", r"Sai: Đảo ngược giữa `support` (chia $|\mathcal{T}|=6$) và `confidence` (chia `count(A)=5`)."),
        ],
        [0], "VERIFIED", "TEXTBOOK_OR_MATH_PROOF",
        r"Câu luyện tập trên chính bảng `it3190-fig-ck222-p14-01.png` (`T1..T6`, do câu gốc Q45 bị cắt cụt). Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 10. Kiểm chứng bằng Python (`math-verification.py: gen-assoc-rule-ab`, `scriptVerified=true`).",
        r"$\text{sup}(A \to B) = \frac{3}{6} = 0.50$ và $\text{conf}(A \to B) = \frac{3}{5} = 0.60$.",
        r"Chú ý tính đối xứng: $\text{sup}(A \to B) = \text{sup}(B \to A) = \frac{\text{count}(A \cup B)}{|\mathcal{T}|}$ (đối xứng), nhưng $\text{conf}(A \to B) = \frac{\text{count}(A \cup B)}{\text{count}(A)}$ **KHÔNG** đối xứng với $\text{conf}(B \to A)$!",
        (
            ("Đếm count(A) và count(A,B)", r"Những giao dịch nào chứa $A$? Những giao dịch nào chứa cả $A$ và $B$?"),
            ("Mẫu số của support", r"$\text{sup}(A \to B) = \frac{\text{count}(A \cup B)}{|\mathcal{T}|}$ (tổng $|\mathcal{T}| = 6$)."),
            ("Mẫu số của confidence", r"$\text{conf}(A \to B) = P(B \mid A) = \frac{\text{count}(A \cup B)}{\text{count}(A)}$ (chia vế trái $A$!)."),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-006", 10, "Support & Confidence formulas")],
        ["association-rules", "support", "confidence", "hand-calculation", "generated-practice"],
        calc_steps=[
            r"Giao dịch chứa $A$: $T_1, T_2, T_3, T_4, T_6 \implies \text{count}(A) = 5$.",
            r"Giao dịch chứa $\{A, B\}$: $T_1, T_2, T_3 \implies \text{count}(\{A, B\}) = 3$.",
            r"$\text{sup}(A \to B) = \frac{3}{6} = 0.50\ (50\%)$.",
            r"$\text{conf}(A \to B) = \frac{3}{5} = 0.60\ (60\%)$.",
        ],
        pitfalls=["Chia nhầm mẫu số cho `count(B) = 3` (ra `conf(B -> A) = 1.00`)."],
        script_verified=True,
        figures=[FIG_TX6_CK222],
        table_data=TABLE_TX6,
        shared_ctx="it3190-ctx-tx6-apriori",
        takeaway=r"`support` đối xứng (chia $|\mathcal{T}|$); `confidence(X -> Y)` **chia cho `count(X)`** (vế trái!).",
    ),

    make_q(
        "it3190-q-gen-018", "it3190-tp-apriori-cars", "single_choice",
        r"Trong mở rộng khai phá luật kết hợp **Class Association Rules (CARs)** (`L12` tr. 26), điểm khác biệt chính so với luật kết hợp thông thường là gì?",
        [
            (r"Vế phải của luật ($X \to y$) bị cố định là **nhãn lớp mục tiêu $y \in Y$**, dùng để xây dựng bộ **phân loại (classification)** trên dữ liệu có nhãn", r"Đúng: Slide `L12` tr. 26 nêu trực tiếp *'Khai phá luật kết hợp với dữ liệu lớp — mining Class Association Rules (CARs) dùng để phân loại'*, trong đó vế trái là tập cặp (thuộc tính, giá trị) và vế phải là một nhãn lớp duy nhất."),
            (r"Loại bỏ hoàn toàn hai ngưỡng `minsup` và `minconf`", r"Sai: CARs vẫn dùng `minsup` và `minconf` để tìm các luật phổ biến và tin cậy."),
            (r"Chỉ áp dụng cho dữ liệu không có nhãn để phân cụm", r"Sai: CARs yêu cầu có thuộc tính nhãn lớp $y$ (học có giám sát)."),
            (r"Vế phải của luật bắt buộc chứa tất cả các mặt hàng có giá cao nhất", r"Sai: Không liên quan đến giá mặt hàng."),
        ],
        [0], "VERIFIED", "LECTURER_SLIDE_PROOF",
        r"Slide `L12-assoc-rules.pdf` (`it3190-mat-006`) tr. 25–26 (Khai phá luật kết hợp với dữ liệu lớp — Class Association Rules / CARs dùng cho phân loại).",
        r"CARs ràng buộc vế phải của luật là **nhãn lớp mục tiêu** ($X \to c_i$) để ứng dụng luật kết hợp vào bài toán **phân loại**.",
        r"Trong luật kết hợp truyền thống (`L12` tr. 25), dữ liệu giao dịch không có biến đích cố định (mọi tập con $Y$ đều có thể đứng vế phải). Với CARs, ta tập trung đúng các luật dạng *điều kiện thuộc tính $\to$ nhãn lớp* và có thể dùng chúng trực tiếp làm bộ phân lớp dựa trên luật.",
        (
            ("Đọc tên thuật ngữ", r"*Class* Association Rules — chữ *Class* chỉ điều gì?"),
            ("Nhớ slide L12 tr. 26", r"CARs được giới thiệu để giải bài toán có giám sát nào?"),
            ("Cấu trúc luật X -> Y", r"Khi dùng luật để dự đoán lớp, vế phải $Y$ là gì?"),
        ),
        "FOUNDATION", "GENERATED_PRACTICE",
        [sr_slide("it3190-mat-006", 26, "Class Association Rules (CARs)")],
        ["association-rules", "cars", "classification", "generated-practice"],
        takeaway="CARs = luật kết hợp có vế phải là **nhãn lớp** ($X \\to y$), kết nối khai phá luật với bài toán phân loại.",
    ),
])


# ===========================================================================
# 5 REAL ORIGINAL FINAL EXAMS (STRICTLY ZERO GENERATED_PRACTICE!)
# ===========================================================================
EXAMS_SPEC: list[dict[str, Any]] = [
    {
        "id": "it3190-exam-20211-final",
        "title": "Đề thi cuối kỳ IT3190 — Học kỳ 20211 (Moodle, Q2–Q45)",
        "semester": "20211",
        "academicYear": "2021-2022",
        "examCode": "IT3190-20211-CK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 45,
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 60,
        "durationIsEstimated": True,
        "gradingNote": "Đề gốc Moodle 45 câu (PDF thiếu Câu 1, còn đủ 44 câu Q2–Q45). Không có đáp án chính thức từ giảng viên (chỉ có nét tick viết tay sinh viên overlay). Các câu đã được xác minh độc lập theo slide L1–L12 và kiểm chứng toán Python; câu CONFLICTING (Q10, Q37) KHÔNG tự động trừ điểm.",
        "sourceMaterialId": "it3190-mat-015",
        "pdfPageStart": 1,
        "pdfPageEnd": 7,
        "sourceType": "ORIGINAL_FINAL_EXAM",
        "missingQuestionNotes": [
            "Thiếu Câu 1 (Q1) trong file PDF nguồn `Học máy - cuối kì 20211.pdf` (trang 1 bắt đầu ngay từ Question 2).",
            "Câu 10 và Câu 37 được gắn `CONFLICTING` (Câu 37 đề gốc để radio Select one dù 2 hệ quả giảm overfitting & ít nhạy ngoại lai cùng đúng về toán học) — tách khỏi điểm chấm tự động.",
        ],
        "items": [(str(i), f"it3190-q-ck211-{i:03d}") for i in range(2, 46)],
    },
    {
        "id": "it3190-exam-20212-final",
        "title": "Đề thi cuối kỳ IT3190 — Học kỳ 20212 (Moodle, Q1–Q40, thiếu Q30)",
        "semester": "20212",
        "academicYear": "2021-2022",
        "examCode": "IT3190-20212-CK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 40,
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 60,
        "durationIsEstimated": True,
        "gradingNote": "Cảnh báo: file PDF gốc có ghi chú lời giải sinh viên nhưng điểm thi chỉ đạt 23/40 (57.5%) — NHIỀU đáp án sinh viên SAI (vd: Q9, Q22, Q23, Q24, Q31 C=0, Q35, Q38)! Toàn bộ đáp án trong hệ thống đã được kiểm chứng lại độc lập bằng slide L1–L12 và Python; mọi lỗi sai của bản 23/40 được giải thích rõ trong phần giải thích.",
        "sourceMaterialId": "it3190-mat-016",
        "pdfPageStart": 1,
        "pdfPageEnd": 13,
        "sourceType": "ORIGINAL_FINAL_EXAM",
        "missingQuestionNotes": [
            "Thiếu Câu 30 (Q30) giữa Q29 và Q31 trên trang 10 file PDF nguồn `Học máy - cuối kì 20212.pdf`.",
            "14 câu trùng nội dung với đề CK 20211 được liên kết về câu canonical duy nhất (`originalExamRefs`) để tránh trùng lặp khi luyện tập.",
            "Câu 10 (hồi quy tuyến tính dùng cho phân loại hay chỉ hồi quy) gắn `CONFLICTING` — tách khỏi điểm chính thức.",
        ],
        "items": [
            ("1", "it3190-q-ck212-001"), ("2", "it3190-q-ck211-043"), ("3", "it3190-q-ck211-008"),
            ("4", "it3190-q-ck212-004"), ("5", "it3190-q-ck212-005"), ("6", "it3190-q-ck212-006"),
            ("7", "it3190-q-ck212-007"), ("8", "it3190-q-ck212-008"), ("9", "it3190-q-ck211-012"),
            ("10", "it3190-q-ck212-010"), ("11", "it3190-q-ck211-034"), ("12", "it3190-q-ck211-016"),
            ("13", "it3190-q-ck211-044"), ("14", "it3190-q-ck211-021"), ("15", "it3190-q-ck212-015"),
            ("16", "it3190-q-ck212-016"), ("17", "it3190-q-ck212-017"), ("18", "it3190-q-ck212-018"),
            ("19", "it3190-q-ck211-035"), ("20", "it3190-q-ck211-018"), ("21", "it3190-q-ck211-014"),
            ("22", "it3190-q-ck212-022"), ("23", "it3190-q-ck212-023"), ("24", "it3190-q-ck212-024"),
            ("25", "it3190-q-ck212-025"), ("26", "it3190-q-ck211-042"), ("27", "it3190-q-ck211-041"),
            ("28", "it3190-q-ck212-028"), ("29", "it3190-q-ck212-029"),
            ("31", "it3190-q-ck212-031"), ("32", "it3190-q-ck211-028"), ("33", "it3190-q-ck212-033"),
            ("34", "it3190-q-ck212-034"), ("35", "it3190-q-ck212-035"), ("36", "it3190-q-ck211-038"),
            ("37", "it3190-q-ck212-037"), ("38", "it3190-q-ck212-038"), ("39", "it3190-q-ck212-039"),
            ("40", "it3190-q-ck212-040"),
        ],
    },
    {
        "id": "it3190-exam-20221-final",
        "title": "Đề thi cuối kỳ IT3190 — Học kỳ 20221 (Tổng hợp 29 câu duy nhất / 40 trang ảnh)",
        "semester": "20221",
        "academicYear": "2022-2023",
        "examCode": "IT3190-20221-CK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 45,
        "answerKeyStatus": "COMMUNITY_KEY",
        "durationMinutes": 45,
        "durationIsEstimated": True,
        "gradingNote": "PDF gốc gồm 40 trang ảnh chụp màn hình Moodle từ 2 lượt làm bài (chưa chấm điểm): chứa 7 cặp trang trùng byte MD5 và 4 câu lặp giữa 2 lượt, còn đúng 29 câu duy nhất. Nhiều dấu chọn sinh viên trong ảnh chụp là SAI (vd: p.4 Bayes, p.10 ML, p.16 ID3 Age, p.21/32 tất cả NN phi tuyến) — đã kiểm chứng lại độc lập!",
        "sourceMaterialId": "it3190-mat-017",
        "pdfPageStart": 1,
        "pdfPageEnd": 40,
        "sourceType": "ORIGINAL_FINAL_EXAM",
        "missingQuestionNotes": [
            "7 cặp trang trùng byte MD5 đã khử trùng: [12,13], [14,15], [23,24], [26,27], [29,30], [33,34], [36,37].",
            "4 trang lặp câu hỏi từ lượt thi khác trong cùng PDF đã gộp: p.19 (trùng p.12), p.29/30 (trùng p.2), p.32 (trùng p.21), p.35 (trùng p.6).",
            "Ảnh p.11 bị cắt phần đầu câu hỏi; khôi phục nguyên văn từ câu giống hệt trong CK 20211 Q28 / CK 20242 Q13.",
            "3 câu CONFLICTING (p.3 Apriori bottleneck, p.20 SVM kích thước m, p.38 SVM giảm C) tách khỏi điểm chấm tự động.",
        ],
        "items": [
            ("p.1 (Q27)", "it3190-q-ck221-001"), ("p.2 (Q35)", "it3190-q-ck211-004"),
            ("p.3 (Q34)", "it3190-q-ck221-003"), ("p.4 (Q29)", "it3190-q-ck211-042"),
            ("p.5 (Q32)", "it3190-q-ck211-003"), ("p.6 (Q24)", "it3190-q-ck221-006"),
            ("p.7 (Q22)", "it3190-q-ck221-007"), ("p.8 (Q33)", "it3190-q-ck211-019"),
            ("p.9 (Q30)", "it3190-q-ck221-009"), ("p.10 (Q10)", "it3190-q-ck211-043"),
            ("p.11", "it3190-q-ck211-028"), ("p.12 (Q23)", "it3190-q-ck211-005"),
            ("p.14", "it3190-q-ck221-014"), ("p.16 (Q2)", "it3190-q-ck242-028"),
            ("p.17", "it3190-q-ck212-006"), ("p.18 (Q6)", "it3190-q-ck211-040"),
            ("p.20", "it3190-q-ck211-010"), ("p.21 (Q3)", "it3190-q-ck211-039"),
            ("p.22 (Q38)", "it3190-q-ck221-038"), ("p.23 (Q35)", "it3190-q-ck211-032"),
            ("p.25", "it3190-q-ck221-025"), ("p.26 (Q33)", "it3190-q-ck221-033"),
            ("p.28 (Q4)", "it3190-q-ck212-022"), ("p.31 (Q19)", "it3190-q-ck221-019"),
            ("p.33 (Q22)", "it3190-q-ck221-022"), ("p.36 (Q39)", "it3190-q-ck211-029"),
            ("p.38 (Q15)", "it3190-q-ck211-037"), ("p.39 (Q9)", "it3190-q-ck211-030"),
            ("p.40 (Q44)", "it3190-q-ck211-011"),
        ],
    },
    {
        "id": "it3190-exam-20222-final",
        "title": "Đề thi cuối kỳ IT3191E (tiếng Anh) — Học kỳ 20222 (Open edX, 44 đủ + Q45 cắt cụt)",
        "semester": "20222",
        "academicYear": "2022-2023",
        "examCode": "IT3191E-20222-CK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 45,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 60,
        "durationIsEstimated": False,
        "gradingNote": "Đề cuối kỳ Open edX chương trình tiếng Anh IT3191E (60 phút, 45 câu × 1đ, results hidden — không có đáp án gốc). Đã phục hồi 100% các dòng bị banner Open edX che ở đầu trang (kể cả Q34 #c42a8e và Q38 #c02f95). 31 câu dịch song song trùng ngữ nghĩa với đề tiếng Việt IT3190 được liên kết về câu canonical; 13 câu riêng của IT3191E giữ nguyên đề tiếng Anh kèm chú giải & lời giải tiếng Việt. Q45 (#352277, tr.14) bị cắt cụt nên gắn UNVERIFIED (không trừ điểm).",
        "sourceMaterialId": "it3190-mat-018",
        "pdfPageStart": 1,
        "pdfPageEnd": 14,
        "sourceType": "ORIGINAL_FINAL_EXAM",
        "missingQuestionNotes": [
            "Câu 45 (#352277, trang 14) bị cắt cụt ngay sau bảng 6 giao dịch T1..T6 — được gắn `UNVERIFIED` (không chấm điểm tự động). Xem câu luyện tập `it3190-q-gen-015` trên cùng bảng dữ liệu này.",
            "Các dòng bị sticky banner Open edX che ở trang 2, 5, 6, 10, 11, 12, 13 đã được phục hồi trực tiếp từ lớp đường vector PDF gốc.",
        ],
        "items": [
            ("1", "it3190-q-ck211-008"), ("2", "it3190-q-ck212-037"), ("3", "it3190-q-ck211-023"),
            ("4", "it3190-q-ck222-004"), ("5", "it3190-q-ck222-005"), ("6", "it3190-q-ck211-032"),
            ("7", "it3190-q-ck212-022"), ("8", "it3190-q-ck211-014"), ("9", "it3190-q-ck242-009"),
            ("10", "it3190-q-ck222-010"), ("11", "it3190-q-ck212-039"), ("12", "it3190-q-ck211-017"),
            ("13", "it3190-q-ck221-001"), ("14", "it3190-q-ck212-015"), ("15", "it3190-q-ck222-015"),
            ("16", "it3190-q-ck211-013"), ("17", "it3190-q-ck211-009"), ("18", "it3190-q-ck211-012"),
            ("19", "it3190-q-ck211-035"), ("20", "it3190-q-ck222-020"), ("21", "it3190-q-ck211-026"),
            ("22", "it3190-q-ck242-015"), ("23", "it3190-q-ck242-021"), ("24", "it3190-q-ck211-018"),
            ("25", "it3190-q-ck211-025"), ("26", "it3190-q-ck212-025"), ("27", "it3190-q-ck211-020"),
            ("28", "it3190-q-ck221-038"), ("29", "it3190-q-ck211-004"), ("30", "it3190-q-ck211-028"),
            ("31", "it3190-q-ck212-034"), ("32", "it3190-q-ck222-032"), ("33", "it3190-q-ck222-033"),
            ("34", "it3190-q-ck222-034"), ("35", "it3190-q-ck222-035"), ("36", "it3190-q-ck211-036"),
            ("37", "it3190-q-ck222-037"), ("38", "it3190-q-ck222-038"), ("39", "it3190-q-ck211-027"),
            ("40", "it3190-q-ck211-002"), ("41", "it3190-q-ck222-040"), ("42", "it3190-q-ck222-041"),
            ("43", "it3190-q-ck211-024"), ("44", "it3190-q-ck221-019"), ("45", "it3190-q-ck222-045"),
        ],
    },
    {
        "id": "it3190-exam-20242-final",
        "title": "Đề thi cuối kỳ IT3190 — Học kỳ 20242 (Open edX, 39/40 câu)",
        "semester": "20242",
        "academicYear": "2024-2025",
        "examCode": "IT3190-20242-CK",
        "completeness": "PARTIAL",
        "expectedQuestionCount": 40,
        "answerKeyStatus": "NO_KEY",
        "durationMinutes": 60,
        "durationIsEstimated": True,
        "gradingNote": "Đề Open edX in PDF (39 câu có mặt: 38×1đ + Q4 #4d49c0 3đ = 41đ; bảng điều hướng trang 1 có 40 ô nên thiếu 1 câu Q40). Không có đáp án chính thức (results hidden); đã xác minh loại câu radio vs checkbox từ hình học vector PDF và sửa thứ tự công thức MathJax.",
        "sourceMaterialId": "it3190-mat-019",
        "pdfPageStart": 1,
        "pdfPageEnd": 13,
        "sourceType": "ORIGINAL_FINAL_EXAM",
        "missingQuestionNotes": [
            "Bảng chỉ mục trang 1 hiển thị 40 câu (1–40), file PDF nguồn dừng ở câu thứ 39 (#f03cfa) — thiếu 1 câu (Q40).",
            "Lưu ý trọng số gốc: Q4 (#4d49c0 — K-means SAI) có giá trị 3 điểm trong Open edX; 38 câu còn lại 1 điểm/câu.",
            "30 câu trùng từ ngân hàng đề các kỳ 20211–20222 đã được liên kết canonical (`originalExamRefs`). Đã ẩn sạch MSSV & email sinh viên khỏi toàn bộ dữ liệu.",
        ],
        "items": [
            ("1", "it3190-q-ck212-038"), ("2", "it3190-q-ck242-002"), ("3", "it3190-q-ck212-016"),
            ("4", "it3190-q-ck212-006"), ("5", "it3190-q-ck212-033"), ("6", "it3190-q-ck221-014"),
            ("7", "it3190-q-ck212-007"), ("8", "it3190-q-ck212-039"), ("9", "it3190-q-ck242-009"),
            ("10", "it3190-q-ck212-035"), ("11", "it3190-q-ck211-042"), ("12", "it3190-q-ck211-005"),
            ("13", "it3190-q-ck211-028"), ("14", "it3190-q-ck212-028"), ("15", "it3190-q-ck242-015"),
            ("16", "it3190-q-ck211-011"), ("17", "it3190-q-ck212-015"), ("18", "it3190-q-ck242-018"),
            ("19", "it3190-q-ck221-025"), ("20", "it3190-q-ck211-025"), ("21", "it3190-q-ck242-021"),
            ("22", "it3190-q-ck242-022"), ("23", "it3190-q-ck212-005"), ("24", "it3190-q-ck211-034"),
            ("25", "it3190-q-ck211-022"), ("26", "it3190-q-ck212-023"), ("27", "it3190-q-ck242-027"),
            ("28", "it3190-q-ck242-028"), ("29", "it3190-q-ck211-017"), ("30", "it3190-q-ck211-023"),
            ("31", "it3190-q-ck211-043"), ("32", "it3190-q-ck242-032"), ("33", "it3190-q-ck221-038"),
            ("34", "it3190-q-ck212-008"), ("35", "it3190-q-ck211-012"), ("36", "it3190-q-ck211-013"),
            ("37", "it3190-q-ck211-008"), ("38", "it3190-q-ck211-009"), ("39", "it3190-q-ck211-002"),
        ],
    },
]


def check_no_control_chars(obj: Any, path: str = "") -> None:
    if isinstance(obj, str):
        for ch in ("\x08", "\x0c", "\x09", "\x0d", "\x00", "\x07", "\x0b"):
            assert ch not in obj, f"Control char {repr(ch)} found at {path}: {obj[:80]!r}"
        # Zero raw PII / LMS URL leaks
        assert "@sis.hust.edu.vn" not in obj.lower(), f"PII email leak at {path}"
        assert "soict.daotao.ai" not in obj.lower(), f"LMS URL leak at {path}"
        assert not re.search(r"\b20[12]\d{5}\b", obj), f"Potential 8-digit MSSV leak at {path}: {obj[:100]!r}"
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            check_no_control_chars(v, f"{path}[{i}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_no_control_chars(v, f"{path}.{k}")


def main() -> None:
    # Load existing read-only sibling shards (materials, chapters, lessons, cheatsheets, flashcards)
    materials = json.loads((PACK_DIR / "materials.json").read_text(encoding="utf-8"))
    mat_pages = {m["materialId"]: m["pageCount"] for m in materials}

    chapters = json.loads((PACK_DIR / "chapters.json").read_text(encoding="utf-8")) if (PACK_DIR / "chapters.json").exists() else []
    lessons = json.loads((PACK_DIR / "lessons.json").read_text(encoding="utf-8")) if (PACK_DIR / "lessons.json").exists() else []
    cheatsheets = json.loads((PACK_DIR / "cheatsheets.json").read_text(encoding="utf-8")) if (PACK_DIR / "cheatsheets.json").exists() else []
    flashcards = json.loads((PACK_DIR / "flashcards.json").read_text(encoding="utf-8")) if (PACK_DIR / "flashcards.json").exists() else []

    valid_topics = {tp["id"]: ch["id"] for ch in chapters for tp in ch["topics"]}
    valid_lessons = {les["id"] for les in lessons}

    # Index questions & check uniqueness
    q_by_id: dict[str, dict[str, Any]] = {}
    for q in QUESTIONS:
        assert q["id"] not in q_by_id, f"Duplicate question id: {q['id']}"
        q_by_id[q["id"]] = q
        # Filter relatedLessonIds to lessons actually on disk (avoid broken refs if partial)
        if valid_lessons:
            for lid in q["relatedLessonIds"]:
                assert lid in valid_lessons, f"Unknown lessonId {lid} on {q['id']}"
        else:
            q["relatedLessonIds"] = []
        # Verify chapterId / topicId against chapters.json
        if valid_topics:
            assert q["topicId"] in valid_topics, f"Unknown topicId {q['topicId']} on {q['id']}"
            assert valid_topics[q["topicId"]] == q["chapterId"], f"Chapter mismatch on {q['id']}"
        # Verify sourceRefs materialId & pdfPage bounds
        for sr in q["sourceRefs"]:
            mid = sr["materialId"]
            assert mid in mat_pages, f"Unknown materialId {mid} on {q['id']}"
            if "pdfPage" in sr and mat_pages[mid] is not None:
                assert 1 <= sr["pdfPage"] <= mat_pages[mid], f"Out-of-range pdfPage {sr['pdfPage']} for {mid} (max {mat_pages[mid]}) on {q['id']}"
        # Verify figure files exist under public/
        for fg in q["figureRefs"]:
            fp = PUBLIC_DIR / fg["src"].lstrip("/")
            assert fp.exists(), f"Missing figure file: {fp}"

    # Build OriginalExam records & populate canonical originalExamRefs
    exams_out: list[dict[str, Any]] = []
    total_exam_refs = 0
    for spec in EXAMS_SPEC:
        order: list[str] = []
        seen: set[str] = set()
        for qnum, qid in spec["items"]:
            assert qid in q_by_id, f"Exam {spec['id']} references unknown question {qid}"
            assert qid not in seen, f"Duplicate question {qid} in exam {spec['id']}"
            assert q_by_id[qid]["sourceType"] != "GENERATED_PRACTICE", f"FORBIDDEN GENERATED_PRACTICE {qid} in exam {spec['id']}"
            seen.add(qid)
            order.append(qid)
            q_by_id[qid]["originalExamRefs"].append({"examId": spec["id"], "questionNumber": qnum})
            total_exam_refs += 1
        ex = {k: v for k, v in spec.items() if k != "items"}
        ex["subjectId"] = "it3190"
        ex["actualQuestionCount"] = len(order)
        ex["questionOrder"] = order
        exams_out.append(ex)

    # Deterministic polish pass (W4-FIX-IT3190):
    # 1. Remove identical duplicate question.tableData when sharedContext already renders it
    ctx_by_id = {c["id"]: c for c in CONTEXTS}
    deduped_tables: list[str] = []
    for q in QUESTIONS:
        scid = q.get("sharedContextId")
        if scid and "tableData" in q and ctx_by_id[scid].get("tableData") == q["tableData"]:
            del q["tableData"]
            deduped_tables.append(q["id"])
    assert len(deduped_tables) == 6, f"Expected 6 deduped SharedContext tables, got {len(deduped_tables)}: {deduped_tables}"

    # 2. Deterministically balance correct-option slots (A/B/C/D) across the 17 GENERATED_PRACTICE
    #    + 4 ADAPTED_SOURCE single_choice questions (pre-release answerContractVersion=1)
    target_slots: dict[str, int] = {
        # 4 ADAPTED_SOURCE -> 1A, 1B, 1C, 1D
        "it3190-q-gk261-001": 1, "it3190-q-gk261-009": 2, "it3190-q-gk261-024": 3, "it3190-q-gk261-034": 0,
        # 17 GENERATED_PRACTICE -> 4A, 5B, 4C, 4D (combined: 5A, 6B, 5C, 5D)
        "it3190-q-gen-001": 1, "it3190-q-gen-002": 2, "it3190-q-gen-003": 3, "it3190-q-gen-004": 0,
        "it3190-q-gen-005": 1, "it3190-q-gen-006": 2, "it3190-q-gen-007": 3, "it3190-q-gen-008": 0,
        "it3190-q-gen-009": 2, "it3190-q-gen-010": 3, "it3190-q-gen-012": 0, "it3190-q-gen-013": 1,
        "it3190-q-gen-014": 3, "it3190-q-gen-015": 0, "it3190-q-gen-016": 1, "it3190-q-gen-017": 2,
        "it3190-q-gen-018": 1,
    }
    slot_dist = {"A": 0, "B": 0, "C": 0, "D": 0}
    for q in QUESTIONS:
        if q["sourceType"] in ("GENERATED_PRACTICE", "ADAPTED_SOURCE") and q["questionType"] == "single_choice":
            assert q["id"] in target_slots, f"Missing target slot for {q['id']}"
            assert len(q["options"]) == 4 and len(q["correctOptionIds"]) == 1
            assert not q.get("disableOptionShuffle"), f"Unexpected disableOptionShuffle on {q['id']}"
            old_opts = q["options"]
            old_expls = q["optionExplanations"]
            old_cid = q["correctOptionIds"][0]
            old_cidx = next(i for i, o in enumerate(old_opts) if o["id"] == old_cid)
            old_correct_text = old_opts[old_cidx]["text"]
            old_correct_expl = old_expls[old_cid]
            tgt = target_slots[q["id"]]
            shift = (tgt - old_cidx) % 4
            # Cyclic right shift by `shift` puts old_cidx at `tgt`
            rotated = [old_opts[(i - shift) % 4] for i in range(4)]
            new_opts = []
            new_expls = {}
            for i, o in enumerate(rotated):
                lbl = LABELS[i]
                nid = f"opt-{lbl.lower()}"
                entry = {"id": nid, "label": lbl, "text": o["text"]}
                if "figureId" in o:
                    entry["figureId"] = o["figureId"]
                new_opts.append(entry)
                new_expls[nid] = old_expls[o["id"]]
            new_cid = new_opts[tgt]["id"]
            assert new_opts[tgt]["text"] == old_correct_text
            assert new_expls[new_cid] == old_correct_expl
            q["options"] = new_opts
            q["optionExplanations"] = new_expls
            q["correctOptionIds"] = [new_cid]
            slot_dist[LABELS[tgt]] += 1
    assert sum(slot_dist.values()) == 21 and slot_dist == {"A": 5, "B": 6, "C": 5, "D": 5}, slot_dist

    # Verify every ORIGINAL_FINAL_EXAM question appears in >= 1 exam
    for q in QUESTIONS:
        if q["sourceType"] == "ORIGINAL_FINAL_EXAM":
            assert len(q["originalExamRefs"]) >= 1, f"Orphan ORIGINAL_FINAL_EXAM question: {q['id']}"
        if q["sourceType"] == "GENERATED_PRACTICE":
            assert len(q["originalExamRefs"]) == 0, f"GENERATED_PRACTICE cannot have originalExamRefs: {q['id']}"
        assert len(q["hints"]) == 3, f"Expected 3 hints on {q['id']}, got {len(q['hints'])}"
        assert set(q["optionExplanations"].keys()) == {o["id"] for o in q["options"]}, f"Missing optionExplanations on {q['id']}"

    # Verify control chars & zero PII across all owned shards
    check_no_control_chars(CONTEXTS, "contexts")
    check_no_control_chars(QUESTIONS, "questions")
    check_no_control_chars(exams_out, "exams")

    # Compute manifest counts synced across all 9 shards
    ver_counts = {"VERIFIED": 0, "PROVISIONAL": 0, "CONFLICTING": 0, "UNVERIFIED": 0}
    src_counts = {
        "ORIGINAL_FINAL_EXAM": 0,
        "ORIGINAL_QUIZ": 0,
        "ORIGINAL_OTHER_SOURCE": 0,
        "ADAPTED_SOURCE": 0,
        "GENERATED_PRACTICE": 0,
    }
    ch_ver: dict[str, int] = {f"it3190-ch-{i:02d}": 0 for i in range(1, 13)}
    ch_all: dict[str, int] = {f"it3190-ch-{i:02d}": 0 for i in range(1, 13)}
    script_ver_cnt = 0
    for q in QUESTIONS:
        ver_counts[q["verificationStatus"]] += 1
        src_counts[q["sourceType"]] += 1
        ch_all[q["chapterId"]] += 1
        if q["verificationStatus"] == "VERIFIED":
            ch_ver[q["chapterId"]] += 1
        if q["answerProvenance"].get("scriptVerified"):
            script_ver_cnt += 1

    # Default mock blueprint: 40 verified Qs in 60 min (quotas sum to 40, every quota <= verified count!)
    quotas = {
        "it3190-ch-01": 4,
        "it3190-ch-02": 3,
        "it3190-ch-03": 4,
        "it3190-ch-04": 4,
        "it3190-ch-05": 4,
        "it3190-ch-06": 4,
        "it3190-ch-07": 4,
        "it3190-ch-08": 3,
        "it3190-ch-09": 2,
        "it3190-ch-10": 3,
        "it3190-ch-11": 3,
        "it3190-ch-12": 2,
    }
    assert sum(quotas.values()) == 40
    for cid, qn in quotas.items():
        assert qn <= ch_ver[cid], f"Quota {qn} > VERIFIED count {ch_ver[cid]} for {cid}"

    manifest = {
        "schemaVersion": "1.0.0",
        "subjectId": "it3190",
        "courseCode": "IT3190",
        "nameVi": "Nhập môn Học máy & Khai phá dữ liệu",
        "nameEn": "Machine Learning & Data Mining",
        "shortName": "ML & DM",
        "description": "Gói ôn thi cuối kỳ môn IT3190 (HUST SoICT), gồm 12 chương (L0–L12), 14 bài giảng trọng tâm, 5 đề thi cuối kỳ gốc đã khử trùng đa học kỳ (20211–20242, gồm IT3191E 20222), ngân hàng bổ trợ GK 20261 và câu luyện tập có chủ đích.",
        "packVersion": "1.0.0",
        "updatedAt": "2026-12-09T05:05:00+07:00",
        "examDate": None,
        "defaultMockBlueprint": {
            "questionCount": 40,
            "durationMinutes": 60,
            "chapterQuotas": quotas,
        },
        "counts": {
            "chapters": len(chapters),
            "topics": len(valid_topics),
            "lessons": len(lessons),
            "questions": len(QUESTIONS),
            "questionsByVerification": ver_counts,
            "questionsBySourceType": src_counts,
            "exams": len(exams_out),
            "cheatsheets": len(cheatsheets),
            "flashcards": len(flashcards),
            "materials": len(materials),
            "contexts": len(CONTEXTS),
        },
        "shards": {
            "manifest": "/packs/it3190/manifest.json",
            "chapters": "/packs/it3190/chapters.json",
            "lessons": "/packs/it3190/lessons.json",
            "questions": "/packs/it3190/questions.json",
            "exams": "/packs/it3190/exams.json",
            "cheatsheets": "/packs/it3190/cheatsheets.json",
            "flashcards": "/packs/it3190/flashcards.json",
            "materials": "/packs/it3190/materials.json",
            "contexts": "/packs/it3190/contexts.json",
        },
    }

    # Write ONLY owned files — skip byte-identical shards to preserve untouched mtimes
    def write_if_changed(path: Path, payload: Any) -> bool:
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        if path.exists() and path.read_text(encoding="utf-8") == text:
            return False
        path.write_text(text, encoding="utf-8")
        return True

    written = []
    for fname, data in [
        ("contexts.json", CONTEXTS),
        ("questions.json", QUESTIONS),
        ("exams.json", exams_out),
        ("manifest.json", manifest),
    ]:
        if write_if_changed(PACK_DIR / fname, data):
            written.append(fname)

    multi_q = sum(1 for q in QUESTIONS if len(q["originalExamRefs"]) >= 2)
    multi_extra = sum(len(q["originalExamRefs"]) - 1 for q in QUESTIONS if len(q["originalExamRefs"]) >= 2)
    print(f"=== BUILT IT3190 EXAM PACK ===")
    print(f"Written shards   : {written}")
    print(f"Deduped ctx tbls : {len(deduped_tables)} {deduped_tables}")
    print(f"Authored slots   : {slot_dist} (21 single_choice: 17 GEN + 4 ADAPTED)")
    print(f"Unique questions : {len(QUESTIONS)}")
    print(f"Verification     : {ver_counts}")
    print(f"Source types     : {src_counts}")
    print(f"Exams            : {len(exams_out)} ({total_exam_refs} total exam slots; {multi_q} multi-exam Qs, {multi_extra} deduped repeats)")
    print(f"Contexts         : {len(CONTEXTS)}")
    print(f"scriptVerified   : {script_ver_cnt}")
    print(f"Per-chapter (VERIFIED / total):")
    for cid in sorted(ch_all):
        print(f"  {cid}: {ch_ver[cid]:2d} / {ch_all[cid]:2d}")
    print(f"Synced sibling counts: chapters={len(chapters)}, topics={len(valid_topics)}, lessons={len(lessons)}, cheatsheets={len(cheatsheets)}, flashcards={len(flashcards)}, materials={len(materials)}")


if __name__ == "__main__":
    main()
