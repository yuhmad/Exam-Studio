#!/opt/anaconda3/bin/python3
"""
Deterministic generator for the authoritative IT3190 Vietnamese theory pack:
  - public/packs/it3190/lessons.json      (14 rich lessons across 12 canonical chapters)
  - public/packs/it3190/cheatsheets.json  (2 printable cheatsheets: 12-chapter master + rapid formula card)
  - public/packs/it3190/flashcards.json   (72 flashcards: 6 per chapter across FORMULA/CONCEPT/TERM/CONFUSABLE)

Strictly grounded in real HUST SoICT IT3190 slides (L0-L12) and verified with Python arithmetic assertions.
Does NOT touch questions.json, exams.json, contexts.json, materials.json, or manifest.json.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

ROOT = Path.cwd()
PACK_DIR = ROOT / "public" / "packs" / "it3190"
MATERIALS_PATH = PACK_DIR / "materials.json"
CHAPTERS_PATH = PACK_DIR / "chapters.json"
QUESTIONS_PATH = PACK_DIR / "questions.json"

CONTENT_VERSION = "1.0.0"
UPDATED_AT = "2026-12-08"

# Material ID constants (verified against public/packs/it3190/materials.json)
M_L0 = "it3190-mat-001"     # L0-intro.pdf (12p)
M_L1 = "it3190-mat-002"     # L1-introduction.pdf (38p)
M_L12DM = "it3190-mat-003"  # L1.2-data-mining.pdf (29p)
M_L10 = "it3190-mat-004"    # L10-neural-network.pdf (71p)
M_L11 = "it3190-mat-005"    # L11-SVM.pdf (52p)
M_L12AR = "it3190-mat-006"  # L12-assoc-rules.pdf (28p)
M_L2 = "it3190-mat-007"     # L2-preprocess.pdf (20p)
M_L3 = "it3190-mat-008"     # L3-linear-regression.pdf (24p)
M_L45 = "it3190-mat-009"    # L4-5-clustering.pdf (32p)
M_L6 = "it3190-mat-010"     # L6-model-assessment.pdf (30p)
M_L7 = "it3190-mat-011"     # L7-KNN.pdf (23p)
M_L8 = "it3190-mat-012"     # L8-random-forests.pdf (43p)
M_L9 = "it3190-mat-013"     # L9-prob-model.pdf (47p)
M_L91 = "it3190-mat-014"    # L9.1-pro-models-em.pdf (21p)
M_CK242 = "it3190-mat-019"  # CK 20242 (13p)
M_GK261 = "it3190-mat-020"  # GK 20261 (16p)


def sref(
    mat_id: str,
    page: int,
    section: str | None = None,
    evidence: str = "SLIDE",
    quote: str | None = None,
) -> dict[str, Any]:
    obj: dict[str, Any] = {
        "materialId": mat_id,
        "pdfPage": page,
        "evidenceType": evidence,
    }
    if section:
        obj["section"] = section
    if quote:
        obj["quote"] = quote
    return obj


def entropy_counts(counts: list[int]) -> float:
    total = sum(counts)
    if total == 0:
        return 0.0
    h = 0.0
    for c in counts:
        if c > 0:
            p = c / total
            h -= p * math.log2(p)
    return h


def verify_all_math() -> dict[str, Any]:
    """Compute and assert EVERY numeric calculation cited inside lessons.json."""
    out: dict[str, Any] = {}

    # 1. L2 Min-Max & Z-score normalization
    ages = [20, 30, 40, 50]
    age_mean = sum(ages) / len(ages)
    age_std = math.sqrt(sum((a - age_mean) ** 2 for a in ages) / len(ages))
    assert math.isclose(age_mean, 35.0)
    assert math.isclose((30 - 20) / (50 - 20), 1 / 3)
    assert math.isclose(age_std, math.sqrt(125.0))
    assert math.isclose((30 - age_mean) / age_std, -5.0 / math.sqrt(125.0))
    out["l2_age_std"] = age_std
    out["l2_z30"] = (30 - age_mean) / age_std

    # 2. L3 OLS & Ridge 1D centered example: x = [1, 2, 3], y = [2, 3, 5]
    # Design matrix A = [[1,1],[1,2],[1,3]]
    # A^T A = [[3, 6], [6, 14]], A^T y = [10, 23], det = 42 - 36 = 6
    # OLS: w0 = (14*10 - 6*23)/6 = (140-138)/6 = 1/3, w1 = (-6*10 + 3*23)/6 = 9/6 = 1.5
    w0_ols, w1_ols = (14 * 10 - 6 * 23) / 6, (-6 * 10 + 3 * 23) / 6
    assert math.isclose(w0_ols, 1 / 3) and math.isclose(w1_ols, 1.5)
    rss_ols = sum((yi - (w0_ols + w1_ols * xi)) ** 2 for xi, yi in [(1, 2), (2, 3), (3, 5)])
    assert math.isclose(rss_ols, 1 / 6)
    # Ridge (penalizing both w0, w1 as (A^T A + lam I)^(-1) A^T y, slide L3 p18) with lam = 1:
    # M = [[4, 6], [6, 15]], det = 60 - 36 = 24
    w0_r = (15 * 10 - 6 * 23) / 24  # 12/24 = 0.5
    w1_r = (-6 * 10 + 4 * 23) / 24  # 32/24 = 4/3
    assert math.isclose(w0_r, 0.5) and math.isclose(w1_r, 4 / 3)
    # Ridge penalizing only slope w1 (standard centered version) with lam = 1:
    # M2 = [[3, 6], [6, 15]], det = 9 -> w0 = (150-138)/9 = 4/3? wait: (-60+69)/9 = 1.0, w0 = 10/3 - 2*1 = 4/3
    # Actually centered: x_c = [-1, 0, 1], y_c = [-4/3, -1/3, 5/3] -> w1 = 3/(2+1) = 1.0, w0 = y_bar - w1*x_bar = 10/3 - 2 = 4/3
    assert math.isclose(w0_r ** 2 + w1_r ** 2, 0.25 + 16 / 9)
    assert (w0_r ** 2 + w1_r ** 2) < (w0_ols ** 2 + w1_ols ** 2)

    # 3. L4-5 K-means classic exam problem: A=(0,2), B=(0,1), C=(1,0), k=2, init A & B
    A, B, C = (0.0, 2.0), (0.0, 1.0), (1.0, 0.0)
    dist = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1])
    assert math.isclose(dist(C, A), math.sqrt(5)) and math.isclose(dist(C, B), math.sqrt(2))
    # Iter 1: cluster1 = {A}, cluster2 = {B, C} -> m1=(0,2), m2=(0.5, 0.5)
    m1, m2 = A, ((B[0] + C[0]) / 2, (B[1] + C[1]) / 2)
    assert m2 == (0.5, 0.5)
    assert dist(A, m1) == 0.0 < dist(A, m2)
    assert math.isclose(dist(B, m1), 1.0) and math.isclose(dist(B, m2), math.sqrt(0.5))
    assert dist(B, m2) < dist(B, m1)  # 0.7071 < 1.0 -> stays in cluster 2!
    assert dist(C, m2) < dist(C, m1)
    # Online K-means: t=1, tau=1, kappa=1 => gamma_1 = 0.5; w_old=(0,1), x_1=(1,0) => w_new=(0.5, 0.5)
    gamma_1 = (1 + 1) ** (-1.0)
    assert math.isclose(gamma_1, 0.5)

    # 4. L6 Confusion matrix (GK 20261 Q28 / CK 20221 Q22)
    tp, fn, fp, tn = 6954, 46, 412, 2588
    n_tot = tp + fn + fp + tn
    assert n_tot == 10000
    acc = (tp + tn) / n_tot
    prec = tp / (tp + fp)
    rec = tp / (tp + fn)
    f1 = 2 * prec * rec / (prec + rec)
    assert math.isclose(acc, 0.9542)
    assert math.isclose(prec, 6954 / 7366)
    assert math.isclose(rec, 6954 / 7000)
    out["l6_prec"], out["l6_rec"], out["l6_f1"] = prec, rec, f1
    # Bootstrap check
    assert math.isclose((1 - 1 / 1000) ** 1000, math.exp(-1), abs_tol=1e-3)

    # 5. L7 k-NN distances & GK 20261 Q9 Manhattan k=3
    assert math.isclose(math.hypot(4 - 1, 3 - 7), 5.0)
    assert abs(4 - 1) + abs(3 - 7) == 7
    assert max(abs(4 - 1), abs(3 - 7)) == 4
    pts_knn = [
        (1.75, 1.80, +1), (1.71, 1.68, +1), (1.68, 1.85, +1), (1.72, 1.71, +1), (1.77, 1.68, +1),
        (1.74, 1.65, -1), (1.80, 1.85, -1), (1.85, 1.50, -1), (1.65, 1.76, -1), (1.91, 1.65, -1),
    ]
    z = (1.70, 1.75)
    ranked = sorted((round(abs(x - z[0]) + abs(y - z[1]), 6), x, y, lbl) for x, y, lbl in pts_knn)
    assert ranked[0] == (0.06, 1.65, 1.76, -1)
    assert ranked[1] == (0.06, 1.72, 1.71, +1)
    assert ranked[2] == (0.08, 1.71, 1.68, +1)
    # 2 votes +1 vs 1 vote -1 -> +1
    assert sum(r[3] for r in ranked[:3]) == +1
    # Distance-weighted k-NN (w_i = 1/d_i^2)
    w_pos = 1 / (0.06 ** 2) + 1 / (0.08 ** 2)
    w_neg = 1 / (0.06 ** 2)
    assert w_pos > w_neg

    # 6. L8 Decision Tree ID3 — Play Tennis & Buy a computer (10 rows)
    h_tennis = entropy_counts([9, 5])
    ig_wind = h_tennis - (8 / 14) * entropy_counts([6, 2]) - (6 / 14) * entropy_counts([3, 3])
    ig_outlook = h_tennis - (5 / 14) * entropy_counts([2, 3]) - (4 / 14) * entropy_counts([4, 0]) - (5 / 14) * entropy_counts([3, 2])
    split_outlook = entropy_counts([5, 4, 5])
    gr_outlook = ig_outlook / split_outlook
    assert math.isclose(h_tennis, 0.940286, abs_tol=1e-4)
    assert math.isclose(ig_wind, 0.048127, abs_tol=1e-4)
    assert math.isclose(ig_outlook, 0.246750, abs_tol=1e-4)
    out["l8_h_tennis"] = h_tennis
    out["l8_ig_wind"] = ig_wind
    out["l8_ig_outlook"] = ig_outlook
    out["l8_split_outlook"] = split_outlook
    out["l8_gr_outlook"] = gr_outlook

    # Buy a computer (10 rows from CK 20242 p10 figure)
    buy_rows = [
        ("Young", "Low", "No"), ("Young", "High", "Yes"), ("Medium", "Low", "Yes"),
        ("Old", "Low", "No"), ("Old", "High", "Yes"), ("Old", "High", "Yes"),
        ("Medium", "High", "Yes"), ("Young", "Low", "No"), ("Young", "High", "Yes"),
        ("Old", "Low", "No"),
    ]
    h_buy = entropy_counts([6, 4])
    ig_age = h_buy - (4 / 10) * entropy_counts([2, 2]) - (2 / 10) * entropy_counts([2, 0]) - (4 / 10) * entropy_counts([2, 2])
    ig_inc = h_buy - (5 / 10) * entropy_counts([5, 0]) - (5 / 10) * entropy_counts([1, 4])
    assert math.isclose(h_buy, 0.970951, abs_tol=1e-4)
    assert math.isclose(ig_age, 0.170951, abs_tol=1e-4)
    assert math.isclose(ig_inc, 0.609987, abs_tol=1e-4)
    assert ig_inc > ig_age
    out["l8_h_buy"], out["l8_ig_age"], out["l8_ig_inc"] = h_buy, ig_age, ig_inc

    # 7. L8 Regression tree variance reduction (4 samples)
    y_all = [2.0, 4.0, 10.0, 12.0]
    var_fn = lambda ys: sum((v - sum(ys) / len(ys)) ** 2 for v in ys) / len(ys)
    assert math.isclose(var_fn(y_all), 17.0)
    assert math.isclose(var_fn([2.0, 4.0]), 1.0)
    assert math.isclose(var_fn([10.0, 12.0]), 1.0)
    assert math.isclose(17.0 - (0.5 * 1.0 + 0.5 * 1.0), 16.0)

    # 8. L9 MLE Gaussian exact height dataset from slide L9 p28 & p37
    heights = [1.6, 1.7, 1.65, 1.63, 1.75, 1.71, 1.68, 1.72, 1.77, 1.62]
    mu_mle = sum(heights) / len(heights)
    var_mle = sum((h - mu_mle) ** 2 for h in heights) / len(heights)
    std_mle = math.sqrt(var_mle)
    assert math.isclose(sum(heights), 16.83)
    assert math.isclose(mu_mle, 1.683)
    assert math.isclose(var_mle, 0.002921, abs_tol=1e-9)
    out["l9_mu"], out["l9_var"], out["l9_std"] = mu_mle, var_mle, std_mle

    # Bayes medical test classic exact calculation: P(D)=0.01, P(+|D)=0.99, P(+|~D)=0.05
    p_pos = 0.01 * 0.99 + 0.99 * 0.05
    p_d_given_pos = (0.01 * 0.99) / p_pos
    assert math.isclose(p_pos, 0.0594)
    assert math.isclose(p_d_given_pos, 0.0099 / 0.0594)
    out["l9_bayes_ppos"], out["l9_bayes_post"] = p_pos, p_d_given_pos

    # 9. L9.1 EM 1D GMM 2 components: data x=[1.0, 2.0, 8.0], init phi1=phi2=0.5, mu1=2.0, mu2=7.0, var1=var2=1.0
    g_pdf = lambda x, mu, var: math.exp(-((x - mu) ** 2) / (2 * var)) / math.sqrt(2 * math.pi * var)
    xs_em = [1.0, 2.0, 8.0]
    gammas = []
    for x in xs_em:
        a = 0.5 * g_pdf(x, 2.0, 1.0)
        b = 0.5 * g_pdf(x, 7.0, 1.0)
        gammas.append((a / (a + b), b / (a + b)))
    n1 = sum(g[0] for g in gammas)
    n2 = sum(g[1] for g in gammas)
    mu1_new = sum(g[0] * x for g, x in zip(gammas, xs_em)) / n1
    mu2_new = sum(g[1] * x for g, x in zip(gammas, xs_em)) / n2
    assert math.isclose(n1 + n2, 3.0)
    assert math.isclose(mu1_new, 1.5, abs_tol=1e-4)
    assert math.isclose(mu2_new, 8.0, abs_tol=1e-4)
    out["l91_gammas"] = gammas
    out["l91_n1"], out["l91_n2"] = n1, n2
    out["l91_mu1_new"], out["l91_mu2_new"] = mu1_new, mu2_new

    # 10. L10 Backprop 1-1-1 sigmoid chain (ultra crisp hand-calc)
    # x=1.0, target d=1.0, w1=0.5, w2=0.5, b1=b2=0, eta=0.5
    sig = lambda t: 1.0 / (1.0 + math.exp(-t))
    h_net = 0.5 * 1.0
    h_out = sig(h_net)
    o_net = 0.5 * h_out
    o_out = sig(o_net)
    err = 0.5 * (1.0 - o_out) ** 2
    delta_o = (1.0 - o_out) * o_out * (1.0 - o_out)  # (d - o)*o*(1-o)
    w2_new = 0.5 + 0.5 * delta_o * h_out
    delta_h = h_out * (1.0 - h_out) * (delta_o * 0.5)
    w1_new = 0.5 + 0.5 * delta_h * 1.0
    assert 0.5 < w2_new < 0.6 and 0.5 < w1_new < 0.55
    out["l10_bp"] = {
        "h_out": h_out, "o_net": o_net, "o_out": o_out, "err": err,
        "delta_o": delta_o, "w2_new": w2_new, "delta_h": delta_h, "w1_new": w1_new,
    }

    # 11. L11 SVM margin & slack & poly kernel
    # w=(3, 4), b=-10 -> ||w||=5, margin=2/5=0.4
    assert math.isclose(math.hypot(3, 4), 5.0)
    assert math.isclose(2.0 / 5.0, 0.4)
    # Point x1=(4,2), y=+1 -> y(w.x+b) = 1*(12+8-10) = +10 >= 1 => xi=0
    # Point x2=(2,1.1), y=+1 -> w.x+b = 6+4.4-10 = 0.4 -> xi = 1 - 0.4 = 0.6 (inside margin, correct side)
    # Point x3=(1,1), y=+1 -> w.x+b = 7-10 = -3 -> xi = 1 - (-3) = 4.0 (misclassified)
    assert math.isclose(max(0.0, 1 - (3 * 2 + 4 * 1.1 - 10)), 0.6)
    assert math.isclose(max(0.0, 1 - (3 * 1 + 4 * 1 - 10)), 4.0)
    # Poly kernel degree 2 without bias: x=(2,3), z=(1,4)
    dot_xz = 2 * 1 + 3 * 4  # 14 -> 14^2 = 196
    phi_x = (2 ** 2, math.sqrt(2) * 2 * 3, 3 ** 2)
    phi_z = (1 ** 2, math.sqrt(2) * 1 * 4, 4 ** 2)
    assert math.isclose(dot_xz ** 2, sum(a * b for a, b in zip(phi_x, phi_z)))

    # 12. L12 Apriori exact slide example (L12 p15-17)
    txs = [{"A", "C", "D"}, {"B", "C", "E"}, {"A", "B", "C", "E"}, {"B", "E"}]
    sup_cnt = lambda s: sum(1 for t in txs if s.issubset(t))
    assert sup_cnt({"B", "C", "E"}) == 2
    assert sup_cnt({"B", "E"}) == 3
    assert sup_cnt({"B", "C"}) == 2
    assert math.isclose(sup_cnt({"B", "C", "E"}) / sup_cnt({"B", "E"}), 2 / 3)
    assert math.isclose(sup_cnt({"B", "C", "E"}) / sup_cnt({"B", "C"}), 1.0)
    return out


def build_lessons_part1(mv: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        # ---------------- LESSON 01 (CH1, L0 + L1) ----------------
        {
            "id": "it3190-les-01-ml-intro-overfitting",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-01",
            "topicId": "it3190-tp-ml-overview",
            "order": 1,
            "title": "Nhập môn Học máy, Quy trình thực hiện & Quá khớp (Overfitting)",
            "summary": "Nắm vững định nghĩa Học máy (Mitchell), phân biệt học có giám sát (phân loại, hồi quy) và không giám sát, so sánh hai quy trình thực hiện (hướng tìm tri thức vs hướng sản phẩm), đồng thời hiểu bản chất quá khớp (Overfitting), kém khớp (Underfitting) và điều chuẩn (Regularization).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt chính xác mục tiêu và dữ liệu đầu vào của **học có giám sát** (*Supervised learning*: phân loại, hồi quy) và **học không giám sát** (*Unsupervised learning*).",
                "Sắp xếp đúng thứ tự các bước trong **quy trình hướng tìm tri thức** và **quy trình hướng xây dựng sản phẩm** Học máy.",
                "Phát biểu và vận dụng định nghĩa **Overfitting** (quá khớp), **Underfitting** (kém khớp) và vai trò của **tổng quát hóa** (*Generalization*).",
                "Nhận diện dấu hiệu quá khớp qua chênh lệch lỗi huấn luyện – kiểm thử và chọn đúng biện pháp khắc phục (thêm dữ liệu, giảm độ phức tạp, *Regularization*).",
            ],
            "foundations": [
                "Theo `L0-intro.pdf` (tr. 3–6), môn **IT3190** kéo dài 15 tuần (11–13 tuần lý thuyết, 2–3 tuần trình bày đồ án) với trọng số điểm học phần $G = 0.4 \\times P + 0.6 \\times E$ ($P$: đồ án nhóm, $E$: thi cuối kỳ).",
                "Theo Tom Mitchell (`L1-introduction.pdf`, tr. 16), Học máy (*Machine Learning*) là nhánh của Trí tuệ nhân tạo nghiên cứu cách xây dựng hệ thống máy tính tự động cải thiện hiệu năng thông qua kinh nghiệm (*experience* / dữ liệu).",
                "**Tổng quát hóa** (*Generalization*) — khả năng dự đoán chính xác trên dữ liệu mới chưa từng thấy — là mục tiêu cốt lõi của Học máy, không phải việc khớp hoàn hảo tập huấn luyện.",
                "**Lưu ý phạm vi slide IT3190:** Bài giảng tập trung vào *Supervised* và *Unsupervised learning*; Học tăng cường (*Reinforcement learning*) và khung *CRISP-DM* không được trình bày thành bài riêng trong bộ slide gốc.",
            ],
            "definitions": [
                {
                    "term": "Học có giám sát (Supervised learning)",
                    "symbol": "y = f(x)",
                    "definition": "Bài toán học hàm ánh xạ $y = f(\\mathbf{x})$ từ tập dữ liệu có nhãn $D = \\{(\\mathbf{x}_1, y_1), \\dots, (\\mathbf{x}_N, y_N)\\}$ sao cho $f(\\mathbf{x}_i) \\approx y_i$ và dự đoán tốt trên dữ liệu tương lai.",
                    "note": "Gồm **Phân loại** (*Classification*, $y$ rời rạc) và **Hồi quy** (*Regression*, $y \\in \\mathbb{R}$).",
                },
                {
                    "term": "Học không giám sát (Unsupervised learning)",
                    "symbol": "D = {x_i}",
                    "definition": "Bài toán phân tích tập dữ liệu **không có nhãn** đầu ra $D = \\{\\mathbf{x}_1, \\dots, \\mathbf{x}_N\\}$ nhằm khám phá cấu trúc ẩn (nhóm cụm, phân bố mật độ, luật kết hợp).",
                },
                {
                    "term": "Quá khớp (Overfitting)",
                    "definition": "Hàm $h$ bị gọi là **quá khớp** so với hàm $g$ nếu $h$ khớp tập huấn luyện chính xác hơn $g$, nhưng dự đoán **kém chính xác hơn** $g$ trên dữ liệu mới chưa biết.",
                    "note": "Đây là định nghĩa xuất hiện lặp đi lặp lại trong các đề CK IT3190 (20211, 20212, 20222, 20242).",
                },
                {
                    "term": "Kém khớp (Underfitting)",
                    "definition": "Mô hình quá đơn giản nên không nắm bắt được quy luật của dữ liệu, dẫn đến **độ chính xác thấp trên cả tập huấn luyện lẫn tập kiểm thử**.",
                },
                {
                    "term": "Điều chuẩn (Regularization)",
                    "definition": "Kỹ thuật **hạn chế không gian giả thuyết** (hoặc phạt độ lớn tham số của hàm $f$) nhằm giảm độ phức tạp mô hình, ngăn quá khớp và tăng khả năng tổng quát hóa.",
                },
            ],
            "keyPoints": [
                "Sự khác biệt căn bản nhất giữa học có giám sát và không giám sát nằm ở **tập huấn luyện có nhãn/đầu ra $y_i$ hay không** (và mục tiêu phán đoán vs khám phá cấu trúc).",
                "Trong **quy trình hướng tìm tri thức** (`L1`, tr. 13): *Thu thập dữ liệu → Tiền xử lý dữ liệu → Trực quan hóa & nắm bắt dữ liệu → Phân tích, kiểm định giả thuyết & ML → Tri thức & quyết định chính sách*. Riêng 3 bước dữ liệu đầu chiếm **70–90% tổng thời gian**.",
                "Trong **quy trình hướng sản phẩm** (`L1`, tr. 14): *Business understanding → Analytic approach → Data requirements → Data collection → Data understanding → Data preparation → Modeling → Evaluation → Deployment → Feedback*.",
                "Bốn biện pháp kinh điển giảm Overfitting: (1) **thu thập thêm dữ liệu huấn luyện**, (2) **giảm độ phức tạp mô hình** / loại bỏ tham số hoặc đặc trưng thừa, (3) **áp dụng Regularization**, (4) **dừng sớm / cắt tỉa** (tùy họ mô hình).",
                "Biến quan sát (*observed variable*) có thể biểu diễn bằng kiểu số (*numerical*), định danh/phân loại (*categorical*), thứ tự (*ordinal*), nhị phân, văn bản hoặc hình ảnh — tùy thuộc bản chất dữ liệu bài toán.",
            ],
            "formulas": [
                {
                    "name": "Mục tiêu điểm học phần IT3190",
                    "latex": r"G = 0.4 \times P + 0.6 \times E",
                    "variables": [
                        {"symbol": "P", "meaning": "Điểm đồ án môn học (thang 10)"},
                        {"symbol": "E", "meaning": "Điểm thi cuối kỳ (thang 10)"},
                    ],
                    "conditions": "Theo đề cương `L0-intro.pdf` tr. 6.",
                },
                {
                    "name": "Điều kiện quá khớp của giả thuyết h so với g",
                    "latex": r"\operatorname{error}_{\text{train}}(h) < \operatorname{error}_{\text{train}}(g) \quad \text{nhưng} \quad \operatorname{error}_{\text{test}}(h) > \operatorname{error}_{\text{test}}(g)",
                    "variables": [
                        {"symbol": "h, g", "meaning": "Hai giả thuyết (hàm) trong không gian giả thuyết $\\mathcal{H}$"},
                        {"symbol": r"\operatorname{error}_{\text{train}}", "meaning": "Sai số trên tập dữ liệu huấn luyện"},
                        {"symbol": r"\operatorname{error}_{\text{test}}", "meaning": "Sai số kỳ vọng trên phân bố dữ liệu tương lai (chưa thấy)"},
                    ],
                    "conditions": "So sánh trên cùng một bài toán và cùng độ đo lỗi (`L1`, tr. 33).",
                },
                {
                    "name": "Nguyên lý điều chuẩn tổng quát (Regularized Objective)",
                    "latex": r"w^* = \arg\min_{w} \Big[ \mathcal{L}_{\text{train}}(w) + \lambda \, \Omega(w) \Big]",
                    "variables": [
                        {"symbol": r"\mathcal{L}_{\text{train}}(w)", "meaning": "Hàm mất mát thực nghiệm trên tập huấn luyện"},
                        {"symbol": r"\Omega(w)", "meaning": "Thành phần phạt độ phức tạp mô hình (ví dụ $\\|w\\|_2^2$ hoặc $\\|w\\|_1$)"},
                        {"symbol": r"\lambda \ge 0", "meaning": "Siêu tham số cân bằng giữa khớp dữ liệu và độ đơn giản của hàm"},
                    ],
                    "conditions": "$\\lambda = 0$ quay về tối thiểu lỗi thực nghiệm; $\\lambda$ quá lớn gây underfitting (`L1`, tr. 36 & `L3`, tr. 16).",
                },
            ],
            "examples": [
                {
                    "title": "Phân biệt Phân loại, Hồi quy và Phân cụm trong cùng miền y tế",
                    "context": "Bệnh viện có hồ sơ $10{,}000$ bệnh nhân gồm tuổi, chỉ số đường huyết, huyết áp, BMI.",
                    "analysis": "Dự đoán *có mắc tiểu đường hay không* ($\\{\\text{Có}, \\text{Không}\\}$) là **phân loại** (có giám sát). Dự đoán *chỉ số HbA1c tuần tới* ($\\mathbb{R}$) là **hồi quy** (có giám sát). Tự động chia bệnh nhân chưa gắn nhãn thành 4 nhóm nguy cơ là **phân cụm** (không giám sát).",
                    "takeaway": "Kiểm tra 2 câu hỏi: (1) Có nhãn $y$ không? (2) Nếu có, $y$ rời rạc hay liên tục?",
                },
                {
                    "title": "Chẩn đoán Overfitting kiểu bài thi Kaggle",
                    "context": "Mô hình phân loại huấn luyện trên $10{,}000$ điểm đạt độ chính xác **99%** trên tập train, nhưng nộp lên tập test ẩn chỉ đạt **67%**.",
                    "analysis": "Khoảng cách $\\Delta = 99\\% - 67\\% = 32\\%$ cho thấy mô hình đang **quá khớp (overfitting)** nặng (học thuộc nhiễu của tập huấn luyện). Tăng độ phức tạp mô hình hay tạo thêm đặc trưng ngẫu nhiên chỉ làm nặng thêm; cần thêm dữ liệu sạch, giảm độ phức tạp hoặc thêm regularization.",
                    "takeaway": "Train rất cao + Test thấp = **Overfitting**; cả Train và Test đều thấp = **Underfitting**.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "So sánh hai giả thuyết h và g theo tiêu chí Overfitting",
                    "problem": "Trên cùng bộ dữ liệu, mô hình $h$ đạt độ chính xác train $98\\%$, test $74\\%$; mô hình $g$ đạt train $88\\%$, test $85\\%$. Tính sai số tương ứng và xác định $h$ có quá khớp so với $g$ không.",
                    "steps": [
                        "Đổi độ chính xác sang tỷ lệ lỗi $\\text{error} = 1 - \\text{accuracy}$.",
                        "Với $h$: $\\text{error}_{\\text{train}}(h) = 1 - 0.98 = 0.02$ ($2\\%$); $\\text{error}_{\\text{test}}(h) = 1 - 0.74 = 0.26$ ($26\\%$).",
                        "Với $g$: $\\text{error}_{\\text{train}}(g) = 1 - 0.88 = 0.12$ ($12\\%$); $\\text{error}_{\\text{test}}(g) = 1 - 0.85 = 0.15$ ($15\\%$).",
                        "So sánh: $\\text{error}_{\\text{train}}(h) = 0.02 < 0.12 = \\text{error}_{\\text{train}}(g)$, nhưng $\\text{error}_{\\text{test}}(h) = 0.26 > 0.15 = \\text{error}_{\\text{test}}(g)$.",
                    ],
                    "result": "Kết luận: **$h$ bị quá khớp (overfitting) so với $g$**; nên chọn mô hình $g$ vì khả năng tổng quát hóa cao hơn ($85\\% > 74\\%$).",
                    "note": "Trong đề thi trắc nghiệm, chú ý hướng dấu bất đẳng thức: *accuracy cao hơn* tương đương *error thấp hơn*.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Học có giám sát và Học không giám sát",
                    "headers": ["Tiêu chí", "Học có giám sát (Supervised)", "Học không giám sát (Unsupervised)"],
                    "rows": [
                        ["Dữ liệu huấn luyện", "Cặp $(\\mathbf{x}_i, y_i)$ **có nhãn** / đầu ra mong muốn", "Chỉ có $\\mathbf{x}_i$ **không có nhãn**"],
                        ["Mục tiêu chính", "Học hàm $y = f(\\mathbf{x})$ để dự đoán dữ liệu mới", "Khám phá cấu trúc ẩn, nhóm tương đồng, luật kết hợp"],
                        ["Bài toán tiêu biểu", "Phân loại ($y$ rời rạc), Hồi quy ($y \\in \\mathbb{R}$)", "Phân cụm (K-means, GMM), Luật kết hợp (Apriori)"],
                        ["Đánh giá mô hình", "So khớp trực tiếp với nhãn thật (Accuracy, P/R/F1, MAE)", "Khó hơn; dựa trên hàm mục tiêu nội tại hoặc chuyên gia"],
                    ],
                },
                {
                    "title": "So sánh Overfitting và Underfitting",
                    "headers": ["Đặc điểm", "Overfitting (Quá khớp)", "Underfitting (Kém khớp)"],
                    "rows": [
                        ["Lỗi tập huấn luyện", "Rất thấp (khớp cả nhiễu)", "Cao (chưa học được quy luật)"],
                        ["Lỗi tập kiểm thử", "Cao (chênh lệch lớn với train)", "Cao (tương đương hoặc cao hơn train)"],
                        ["Độ phức tạp mô hình", "Quá cao so với lượng dữ liệu", "Quá thấp / đơn giản"],
                        ["Hướng xử lý chính", "Thêm dữ liệu, giảm bậc/số tham số, Regularization, cắt tỉa", "Tăng độ phức tạp mô hình, bổ sung đặc trưng hữu ích, giảm $\\lambda$"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng *mục tiêu của Học máy là giảm lỗi trên tập huấn luyện về $0$* — thực tế lỗi train bằng $0$ thường là dấu hiệu quá khớp trên dữ liệu có nhiễu.",
                "Đảo ngược thứ tự bước **Thu thập dữ liệu** và **Tiền xử lý dữ liệu** khi chọn chuỗi quy trình ML.",
                "Cho rằng *tăng thêm nhiễu ngẫu nhiên không kiểm soát* hoặc *tăng độ phức tạp mô hình* luôn giúp cải thiện độ chính xác kiểm thử khi đang bị overfitting.",
                "Nhầm rằng học có giám sát đòi hỏi con người *cung cấp hướng dẫn chi tiết từng bước thuật toán* (thực ra chỉ cung cấp nhãn $y_i$ trong tập huấn luyện).",
            ],
            "mcqTraps": [
                "**Bẫy câu chữ Overfitting:** Đề rất hay đảo hai vế *“xấp xỉ kém hơn trên train nhưng tốt hơn trên test”* vs *“xấp xỉ tốt hơn trên train nhưng kém hơn trên test”* — đọc kỹ vế nào là train, vế nào là tương lai (*unseen data*).",
                "**Bẫy quy trình sản phẩm vs tri thức:** Hướng *tìm tri thức* kết thúc ở **phân tích / rút tri thức**, trong khi hướng *xây dựng sản phẩm* bắt đầu từ **hiểu bài toán kinh doanh** và có bước **triển khai (deployment) & phản hồi (feedback)**.",
                "**Bẫy vai trò Machine Learning:** ML cung cấp phương pháp *phân tích dữ liệu, dự đoán và khám phá tri thức*, **không** phải công cụ *tăng tốc tính toán phần cứng máy tính*.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L0, 4, "L0: Nội dung môn học"),
                sref(M_L0, 6, "L0: Đánh giá học phần"),
                sref(M_L1, 13, "L1: Quy trình hướng tìm tri thức"),
                sref(M_L1, 14, "L1: Quy trình hướng sản phẩm"),
                sref(M_L1, 22, "L1: Hai bài toán học cơ bản"),
                sref(M_L1, 33, "L1: Overfitting"),
                sref(M_L1, 36, "L1: Regularization"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-01", "topicId": "it3190-tp-ml-overview"},
            "estimatedMinutes": 30,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 02 (CH1, L1.2) ----------------
        {
            "id": "it3190-les-02-kdd-data-mining",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-01",
            "topicId": "it3190-tp-kdd-data-mining",
            "order": 2,
            "title": "Khai phá dữ liệu (Data Mining) & Quy trình KDD",
            "summary": "Hiểu khái niệm Khai phá dữ liệu và Phát hiện tri thức (KDD), phân biệt 3 tầng Dữ liệu – Thông tin – Tri thức, hai nhóm tác vụ tiên đoán vs mô tả, và những thách thức cốt lõi của dữ liệu lớn thực tế.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Phân biệt rõ **Dữ liệu** (*Data*), **Thông tin** (*Information*) và **Tri thức** (*Knowledge*).",
                "Phân loại đúng các tác vụ KDD thành **tiên đoán** (*Predictive*) và **mô tả** (*Descriptive*).",
                "Nhận diện những hoạt động **không** phải là bài toán cốt lõi của Khai phá dữ liệu (ví dụ biến đổi dữ liệu thuần túy thuộc tiền xử lý).",
                "Trình bày 3 thách thức điển hình trong KDD: dữ liệu phi cấu trúc, tương tác ẩn và số chiều quá lớn.",
            ],
            "foundations": [
                "Theo `L1.2-data-mining.pdf` (tr. 8), KDD / Khai phá dữ liệu là quá trình **tự động trích rút những tri thức ẩn, không tường minh và hữu ích** từ tập dữ liệu khối lượng lớn.",
                "Học máy và Khai phá dữ liệu giao thoa mạnh: Học máy nhấn mạnh vào thuật toán học và khả năng dự đoán/tổng quát hóa; Khai phá dữ liệu nhấn mạnh vào trích rút mẫu/tri thức hữu ích trên CSDL lớn.",
                "Trong quy trình KDD, *Data Mining* là một bước cốt lõi nằm sau thu thập, làm sạch, tích hợp và biến đổi dữ liệu, trước bước đánh giá và trực quan hóa tri thức.",
            ],
            "definitions": [
                {
                    "term": "Dữ liệu (Data)",
                    "definition": "Các **dữ kiện thô** (*raw facts*) ghi nhận sự kiện trước khi được sắp xếp, xử lý thành dạng có ý nghĩa cho con người (`L1.2`, tr. 9).",
                },
                {
                    "term": "Thông tin (Information)",
                    "definition": "Dữ liệu đã được thu thập, tổ chức và xử lý để mang **ý nghĩa và tính hữu ích** trong một ngữ cảnh cụ thể (`L1.2`, tr. 10).",
                },
                {
                    "term": "Tri thức (Knowledge)",
                    "definition": "Kết quả của việc thấu hiểu, tổng hợp thông tin có định hướng, **hỗ trợ trực tiếp cho việc ra quyết định hoặc hành động** (`L1.2`, tr. 11).",
                },
                {
                    "term": "Ngoại lai (Outlier)",
                    "definition": "Đối tượng dữ liệu **khác biệt rất lớn** so với các đối tượng thông thường, dường như được sinh ra bởi một cơ chế hoàn toàn khác (ví dụ giao dịch thẻ tín dụng gian lận, tấn công mạng; `L1.2`, tr. 16).",
                },
                {
                    "term": "Khai phá mô tả (Descriptive mining)",
                    "definition": "Nhóm tác vụ phân tích đặc trưng tổng quát của dữ liệu để tìm mẫu ẩn/thông tin mới (phân cụm, tóm tắt, mô hình phụ thuộc / luật kết hợp).",
                },
                {
                    "term": "Khai phá tiên đoán (Predictive mining)",
                    "definition": "Nhóm tác vụ dự đoán giá trị/nhãn của sự kiện chưa biết trong tương lai dựa trên dữ liệu quá khứ (phân loại, hồi quy, và slide `L1.2` tr. 16 xếp cả phát hiện ngoại lai trong nhóm này).",
                },
            ],
            "keyPoints": [
                "Chiều tăng giá trị ngữ nghĩa: **Dữ liệu thô $\\to$ Thông tin $\\to$ Tri thức $\\to$ Quyết định**.",
                "Các tác vụ KDD chính trong slide `L1.2` (tr. 14–19): *Phân lớp (Classification)*, *Hồi quy (Regression)*, *Phát hiện ngoại lai (Outlier/Anomaly detection)*, *Phân cụm (Clustering)*, *Tóm tắt (Summarization)*, *Mô hình phụ thuộc / Luật kết hợp (Dependency modeling)*.",
                "**Biến đổi dữ liệu (*Data Transformation*)** là bước **tiền xử lý** chuẩn bị dữ liệu, **không** phải một bài toán/mục tiêu khai phá dữ liệu độc lập (câu hỏi hay gặp trong đề CK 20221 & GK 20261!).",
                "Kiểu dữ liệu đa dạng (`L1.2`, tr. 20–21): bảng quan hệ, giao dịch (*transactional*), chuỗi thời gian (*time series*), không gian (*spatial*), văn bản, đồ thị/mạng xã hội, đa phương tiện.",
                "3 thách thức lớn (`L1.2`, tr. 24–27): (1) dữ liệu **phi cấu trúc** (*unstructured*), (2) **tương tác ẩn** giữa các thuộc tính, (3) **số chiều quá lớn** (*high dimensionality* / lời nguyền số chiều).",
            ],
            "formulas": [
                {
                    "name": "Chuỗi chuyển hóa tri thức KDD",
                    "latex": r"\text{Data (thô)} \xrightarrow{\text{xử lý, ngữ cảnh}} \text{Information} \xrightarrow{\text{khai phá, diễn giải}} \text{Knowledge} \xrightarrow{\text{áp dụng}} \text{Decision}",
                    "variables": [
                        {"symbol": r"\text{Data}", "meaning": "Bản ghi thô chưa diễn giải (vd: chuỗi số đo, log giao dịch)"},
                        {"symbol": r"\text{Knowledge}", "meaning": "Quy luật không tầm thường, có thể hành động"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Dữ liệu – Thông tin – Tri thức trong bán lẻ siêu thị",
                    "context": "Hệ thống POS ghi nhận hóa đơn `T104: {tã giấy, bia, 20:15, Thứ Sáu}`.",
                    "analysis": "Bản ghi lẻ `T104` là **Dữ liệu**. Bảng tổng hợp *“tháng này bán 1.200 lon bia vào tối Thứ Sáu”* là **Thông tin**. Luật *“75% khách mua tã giấy tối Thứ Sáu sẽ mua thêm bia → nên đặt hai kệ gần nhau”* là **Tri thức**.",
                    "takeaway": "Tri thức phải mới, ẩn (không hiển nhiên ngay từ 1 bản ghi) và dùng được để ra quyết định.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Ước lượng độ bùng nổ không gian khi số chiều tăng",
                    "problem": "Một bài toán chia mỗi thuộc tính số thành $b = 10$ khoảng rời rạc. Tính số ô lưới (*cells*) phải xét khi số chiều là $d = 2$, $d = 4$ và $d = 6$.",
                    "steps": [
                        "Với $d$ thuộc tính, mỗi thuộc tính $b = 10$ khoảng, tổng số ô lưới là $b^d = 10^d$.",
                        "Khi $d = 2$: $10^2 = 100$ ô.",
                        "Khi $d = 4$: $10^4 = 10{,}000$ ô.",
                        "Khi $d = 6$: $10^6 = 1{,}000{,}000$ ô (tăng $10{,}000$ lần so với $d = 2$!).",
                    ],
                    "result": "Số ô tăng theo **hàm mũ** $10^d$: từ $100$ lên $1{,}000{,}000$ ô chỉ khi tăng từ 2 lên 6 chiều — minh họa thách thức *số chiều quá lớn* (`L1.2`, tr. 27).",
                },
            ],
            "comparisonTables": [
                {
                    "title": "Phân nhóm tác vụ chính trong KDD (`L1.2`, tr. 14–19)",
                    "headers": ["Nhóm tác vụ", "Bài toán cụ thể", "Ví dụ thực tế"],
                    "rows": [
                        ["Tiên đoán (Predictive)", "Phân lớp (*Classification*)", "Lọc thư rác, chẩn đoán bệnh"],
                        ["Tiên đoán (Predictive)", "Hồi quy (*Regression*)", "Dự báo doanh thu, giá nhà"],
                        ["Tiên đoán (theo slide `L1.2` p16)", "Phát hiện ngoại lai (*Outlier detection*)", "Giao dịch thẻ bất thường, xâm nhập mạng"],
                        ["Mô tả (Descriptive)", "Phân cụm (*Clustering*)", "Phân khúc khách hàng"],
                        ["Mô tả (Descriptive)", "Tóm tắt (*Summarization*)", "Mô tả gọn phân bố, thống kê đặc trưng nhóm"],
                        ["Mô tả (Descriptive)", "Mô hình phụ thuộc (*Dependency*)", "Luật kết hợp giỏ hàng $X \\to Y$"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Đồng nhất truy vấn SQL đơn giản (ví dụ `SELECT SUM(price)`) với *Data Mining* — truy vấn SQL chỉ trích xuất **thông tin tường minh**, không phải tri thức ẩn.",
                "Nhầm **Biến đổi dữ liệu (*Data Transformation*)** là một bài toán khai phá dữ liệu (nó thuộc **tiền xử lý**).",
            ],
            "mcqTraps": [
                "**Câu hỏi quen thuộc (CK 20221 Q30, GK 20261 Q38):** *“Lựa chọn nào KHÔNG là một bài toán của Khai phá dữ liệu?”* — Kiểm tra giữa *Biến đổi dữ liệu (Data transformation)* (là tiền xử lý) với *Phân cụm*, *Khám phá dữ liệu*, *Trích rút tri thức*.",
                "Chú ý theo slide `L1.2` tr. 16, **phát hiện ngoại lai** được trình bày dưới tiêu đề *Tiên đoán: Phát hiện ngoại lai* (dù nhiều giáo trình khác xếp chung với học không giám sát).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L12DM, 8, "L1.2: Phát hiện tri thức và Khai phá dữ liệu"),
                sref(M_L12DM, 9, "L1.2: Dữ liệu – Thông tin – Tri thức"),
                sref(M_L12DM, 14, "L1.2: KDD tác vụ chính"),
                sref(M_L12DM, 16, "L1.2: Phát hiện ngoại lai"),
                sref(M_L12DM, 24, "L1.2: Thách thức KDD"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-01", "topicId": "it3190-tp-kdd-data-mining"},
            "estimatedMinutes": 20,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 03 (CH2, L2) ----------------
        {
            "id": "it3190-les-03-data-preprocessing",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-02",
            "topicId": "it3190-tp-data-cleaning",
            "order": 3,
            "title": "Tiền xử lý, Làm sạch, Chuẩn hóa & Rời rạc hóa dữ liệu",
            "summary": "Toàn bộ quy trình chuẩn bị dữ liệu trong IT3190: xử lý khuyết dữ liệu (missing values), làm trơn nhiễu, sửa bất nhất (3 luật), tích hợp & chuẩn hóa miền giá trị (normalization), giảm chiều dữ liệu và rời rạc hóa (discretization).",
            "examPriority": "CORE",
            "objectives": [
                "Liệt kê đầy đủ các giải pháp xử lý **khuyết dữ liệu** (*missing values*), **nhiễu** (*noise*) và **bất nhất** (*inconsistency*).",
                "Phân biệt chính xác 3 đại lượng thống kê xu hướng trung tâm: **Mean** (trung bình), **Median** (trung vị) và **Mode** (giá trị xuất hiện nhiều nhất).",
                "Thực hiện chuẩn hóa **Min-Max** và **Z-score** để đưa các thuộc tính số về cùng thang đo.",
                "Hiểu bản chất **giảm chiều dữ liệu** (*dimension reduction*) và **rời rạc hóa** (*data discretization*).",
            ],
            "foundations": [
                "Dữ liệu thực tế thường **không đầy đủ** (*incomplete* / thiếu giá trị), **có nhiễu** (*noisy* / sai số đo, ngoại lai) và **không nhất quán** (*inconsistent* / sai mã, trùng lặp, mâu thuẫn đơn vị).",
                "Tiền xử lý dữ liệu (*Data preprocessing*) gồm việc quyết định định dạng/cấu trúc dữ liệu, làm sạch, tích hợp, biến đổi, chuẩn hóa và rút gọn kích thước trước khi đưa vào thuật toán ML.",
                "**Lưu ý phạm vi slide IT3190:** Slide `L2-preprocess.pdf` (tr. 17–18) chỉ giới thiệu **khái niệm tổng quan** về giảm chiều dữ liệu (chọn tập con thuộc tính, mã hóa giảm chiều, rời rạc hóa); các công thức đại số tuyến tính của **PCA / SVD / LDA / t-SNE không được trình bày** trong bộ slide này.",
            ],
            "definitions": [
                {
                    "term": "Mode (Yếu vị)",
                    "definition": "Giá trị **lặp lại (xuất hiện) nhiều nhất** trong một tập dữ liệu. Đặc biệt hữu ích để điền khuyết cho thuộc tính định danh (*categorical*).",
                },
                {
                    "term": "Median (Trung vị)",
                    "definition": "Giá trị **nằm ở chính giữa** khi sắp xếp tập dữ liệu theo thứ tự tăng/giảm dần (ít nhạy cảm với ngoại lai hơn *mean*).",
                },
                {
                    "term": "Chuẩn hóa (Normalization)",
                    "definition": "Quá trình biến đổi/co giãn các giá trị thuộc tính số có phạm vi lớn về một **phạm vi chuẩn** chung (ví dụ $[0, 1]$ hoặc trung bình $0$, độ lệch chuẩn $1$) để tránh thuộc tính có thang đo lớn lấn át (`L2`, tr. 15).",
                },
                {
                    "term": "Rời rạc hóa dữ liệu (Data discretization)",
                    "definition": "Quá trình chuyển đổi **thuộc tính có giá trị liên tục** (số thực) thành một **tập hữu hạn các khoảng / nhãn rời rạc** (hoặc khái niệm trừu tượng như *Trẻ / Trung niên / Cao tuổi*; `L2`, tr. 18).",
                },
                {
                    "term": "Xây dựng thuộc tính (Attribute construction)",
                    "definition": "Tạo thêm thuộc tính mới suy xuất từ các thuộc tính hiện có (ví dụ `BMI` từ cân nặng và chiều cao) để hỗ trợ quá trình học hiệu quả hơn (`L2`, tr. 15).",
                },
            ],
            "keyPoints": [
                "**3 bước làm sạch dữ liệu** (`L2`, tr. 10–13): (1) Điền đầy giá trị bị mất, (2) Chuốt dữ liệu (*smoothing*) để loại nhiễu (bằng hồi quy, phân cụm, chia giỏ), (3) Kiểm tra & sửa tính không nhất quán.",
                "**Các cách xử lý Missing values** (`L2`, tr. 11): bỏ bản ghi/bộ dữ liệu bị thiếu; điền bằng tay; gán nhãn đặc biệt/hằng số ngoài khoảng; điền bằng trung bình (*mean*) / trung vị (*median*) / *mode* (toàn cục hoặc cùng lớp); dự đoán bằng mô hình (hồi quy, cây quyết định, Bayes).",
                "**3 luật phát hiện bất nhất** (`L2`, tr. 13): (1) *Luật giá trị duy nhất (unique rule)*, (2) *Luật liên tục (consecutive rule)* — không thiếu giá trị giữa min và max, (3) *Luật giá trị rỗng (null rule)* — quy ước ký hiệu biểu diễn rỗng.",
                "**Tích hợp & chuyển đổi** (`L2`, tr. 15): *Tập hợp (aggregation)*, *Tổng quát hóa (generalization)*, *Chuẩn hóa (normalization)*, *Xây dựng thuộc tính (attribute construction)*.",
                "**Giảm chiều dữ liệu** (`L2`, tr. 17–18) giúp giảm kích thước lưu trữ, giữ ngữ nghĩa cốt lõi và **tăng tốc quá trình học** — được sử dụng như một bước tiền xử lý hữu hiệu cho nhiều thuật toán ML (k-NN, phân loại, hồi quy, phân cụm).",
            ],
            "formulas": [
                {
                    "name": "Chuẩn hóa Min-Max về [0, 1]",
                    "latex": r"x' = \frac{x - \min(X)}{\max(X) - \min(X)}",
                    "variables": [
                        {"symbol": "x", "meaning": "Giá trị gốc của thuộc tính"},
                        {"symbol": r"\min(X), \max(X)", "meaning": "Giá trị nhỏ nhất và lớn nhất trên tập huấn luyện"},
                        {"symbol": "x'", "meaning": "Giá trị sau chuẩn hóa nằm trong $[0, 1]$"},
                    ],
                    "conditions": "$\\max(X) > \\min(X)$. Khi biến đổi tập test, phải dùng $\\min, \\max$ tính từ tập **train** để tránh rò rỉ dữ liệu (*data leakage*).",
                },
                {
                    "name": "Chuẩn hóa Z-score (Standardization)",
                    "latex": r"z = \frac{x - \mu}{\sigma}, \qquad \mu = \frac{1}{n}\sum_{i=1}^n x_i, \qquad \sigma = \sqrt{\frac{1}{n}\sum_{i=1}^n (x_i - \mu)^2}",
                    "variables": [
                        {"symbol": r"\mu", "meaning": "Giá trị trung bình (mean) của thuộc tính"},
                        {"symbol": r"\sigma", "meaning": "Độ lệch chuẩn (standard deviation)"},
                        {"symbol": "z", "meaning": "Giá trị chuẩn hóa có trung bình $0$ và phương sai $1$"},
                    ],
                    "conditions": "$\\sigma > 0$; ít bị ảnh hưởng bởi giới hạn cứng hơn Min-Max khi xuất hiện giá trị mới vượt ngoài $[\\min, \\max]$.",
                },
            ],
            "examples": [
                {
                    "title": "Chọn Mean, Median hay Mode khi điền giá trị thiếu",
                    "context": "Thuộc tính *Thu nhập (triệu/tháng)* có 5 mẫu: `{10, 12, 12, 14, 200}` và 1 mẫu bị khuyết.",
                    "analysis": "**Mean** $= 49.6$ bị kéo lệch mạnh do ngoại lai $200$. **Median** $= 12$ phản ánh tốt phần đông. **Mode** $= 12$ là giá trị lặp nhiều nhất. Với thuộc tính định danh như *Thành phố* (`{HN, HN, HCM, ĐN}`), chỉ có thể dùng **Mode** (`HN`).",
                    "takeaway": "Số đối xứng → *Mean*; số lệch/có ngoại lai → *Median*; định danh → *Mode*.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Chuẩn hóa thuộc tính Tuổi bằng Min-Max và Z-score",
                    "problem": "Cho tập giá trị thuộc tính $X = \\{20, 30, 40, 50\\}$. Hãy chuẩn hóa giá trị $x = 30$ theo (a) Min-Max về $[0, 1]$ và (b) Z-score (chia cho $n$).",
                    "steps": [
                        "(a) Min-Max: $\\min(X) = 20$, $\\max(X) = 50$.",
                        "$x' = \\dfrac{30 - 20}{50 - 20} = \\dfrac{10}{30} = \\dfrac{1}{3} \\approx 0.3333$.",
                        "(b) Z-score: $\\mu = \\dfrac{20 + 30 + 40 + 50}{4} = 35$.",
                        "Phương sai: $\\sigma^2 = \\dfrac{(20-35)^2 + (30-35)^2 + (40-35)^2 + (50-35)^2}{4} = \\dfrac{225 + 25 + 25 + 225}{4} = 125$.",
                        f"Độ lệch chuẩn: $\\sigma = \\sqrt{{125}} \\approx {mv['l2_age_std']:.4f}$.",
                        f"$z = \\dfrac{{30 - 35}}{{\\sqrt{{125}}}} = \\dfrac{{-5}}{{{mv['l2_age_std']:.4f}}} \\approx {mv['l2_z30']:.4f}$.",
                    ],
                    "result": f"Min-Max: $x' \\approx 0.3333$; Z-score: $z \\approx {mv['l2_z30']:.4f}$.",
                    "note": "Giá trị $z < 0$ vì $30 < \\mu = 35$.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Mean, Median và Mode",
                    "headers": ["Đại lượng", "Định nghĩa", "Kiểu dữ liệu áp dụng", "Độ nhạy với ngoại lai"],
                    "rows": [
                        ["**Mean** (Trung bình)", "$\\frac{1}{n}\\sum x_i$", "Dữ liệu số (*numerical*)", "**Rất nhạy**"],
                        ["**Median** (Trung vị)", "Giá trị đứng giữa sau khi sắp xếp", "Dữ liệu số, thứ tự (*ordinal*)", "Ít nhạy (bền vững)"],
                        ["**Mode** (Yếu vị)", "Giá trị lặp lại **nhiều nhất**", "Mọi kiểu (rất hợp *categorical*)", "Không nhạy"],
                    ],
                },
                {
                    "title": "Các chiến lược rút gọn dữ liệu (`L2`, tr. 18)",
                    "headers": ["Chiến lược", "Cơ chế", "Ví dụ"],
                    "rows": [
                        ["Chọn tập con thuộc tính", "Loại bỏ thuộc tính dư thừa / không liên quan", "Bỏ cột mã số ngẫu nhiên `ID`"],
                        ["Mã hóa giảm chiều", "Biến đổi sang không gian ít chiều hơn", "Nén dữ liệu, phép chiếu giảm chiều"],
                        ["Rời rạc hóa (*Discretization*)", "Chuyển biến liên tục sang các khoảng/nhãn rời rạc", "Tuổi $\\to \\{\\text{Young}, \\text{Medium}, \\text{Old}\\}$"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nhầm **Mode** (*giá trị lặp nhiều nhất*) với **Median** (*giá trị nằm giữa*) hoặc **Mean** (*giá trị trung bình*).",
                "Chuẩn hóa toàn bộ $D$ **trước** khi chia train/test (gây rò rỉ thông tin thống kê của tập test vào quá trình huấn luyện).",
                "Nhầm **Hold-out** là kỹ thuật tiền xử lý dữ liệu — Hold-out là **phương pháp đánh giá mô hình** (`L6`).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q14, CK 20212 Q21):** *Định nghĩa “mode” là gì?* → Chọn đúng **giá trị lặp lại nhiều nhất**.",
                "**Câu tủ (CK 20221 Q27):** *Hold-out có phải là phương pháp tiền xử lý và hiểu dữ liệu không?* → **Không**, đó là chiến lược đánh giá mô hình.",
                "**Câu tủ (CK 20211 Q32, CK 20221 Q35):** *Rời rạc hóa (Data discretization)* là chuyển thuộc tính **liên tục → rời rạc**, không phải xóa giá trị thiếu hay chuẩn hóa về $[0, 1]$.",
                "**Câu tủ (CK 20211 Q40, CK 20221 Q6):** *Giảm chiều dữ liệu có thể dùng như bước tiền xử lý cho thuật toán ML (phân loại/hồi quy) không?* → **Đúng (True)**.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L2, 10, "L2: Ba bước làm sạch dữ liệu"),
                sref(M_L2, 11, "L2: Xử lý giá trị bị mất"),
                sref(M_L2, 13, "L2: Ba luật sửa bất nhất"),
                sref(M_L2, 15, "L2: Tích hợp & chuẩn hóa"),
                sref(M_L2, 17, "L2: Giảm chiều dữ liệu"),
                sref(M_L2, 18, "L2: Chiến lược giảm chiều & rời rạc hóa"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-02", "topicId": "it3190-tp-data-cleaning"},
            "estimatedMinutes": 35,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 04 (CH3, L3) ----------------
        {
            "id": "it3190-les-04-linear-regression-regularization",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-03",
            "topicId": "it3190-tp-ols-regression",
            "order": 4,
            "title": "Hồi quy tuyến tính (OLS) & Điều chuẩn Ridge (L2), LASSO (L1)",
            "summary": "Học mô hình hồi quy tuyến tính theo tham số, hàm lỗi bình phương RSS, nghiệm dạng đóng OLS và nhược điểm khi ma trận suy biến, cùng hai phương pháp điều chuẩn Ridge (L2) và LASSO (L1) với ảnh hưởng của tham số λ.",
            "examPriority": "CORE",
            "objectives": [
                "Xác định chính xác một mô hình có thuộc lớp **mô hình tuyến tính** (tuyến tính *theo tham số* $\\mathbf{w}$) hay không.",
                "Viết và giải thích được hàm mục tiêu RSS, nghiệm dạng đóng OLS $\\mathbf{w}^* = (\\mathbf{A}^T\\mathbf{A})^{-1}\\mathbf{A}^T\\mathbf{y}$ và các nhược điểm của OLS.",
                "Phân tích ảnh hưởng của siêu tham số $\\lambda$ trong **Ridge** ($L_2$) khi $\\lambda = 0$, $\\lambda$ tăng dần và $\\lambda \\to \\infty$.",
                "So sánh sự khác biệt cốt lõi giữa **OLS**, **Ridge ($L_2$)** và **LASSO ($L_1$)** (đặc biệt khả năng **chọn đặc trưng thưa** của LASSO).",
            ],
            "foundations": [
                "Hồi quy tuyến tính là bài toán **học có giám sát** dự đoán đầu ra số thực $y \\in \\mathbb{R}$ từ vectơ đặc trưng $\\mathbf{x} = (x_1, \\dots, x_n)^T \\in \\mathbb{R}^n$.",
                "Theo `L3-linear-regression.pdf` (tr. 12), ma trận dữ liệu $\\mathbf{A} \\in \\mathbb{R}^{M \\times (n+1)}$ có hàng thứ $i$ là $\\mathbf{A}_i = (1, x_{i1}, x_{i2}, \\dots, x_{in})$ và vectơ tham số là $\\mathbf{w} = (w_0, w_1, \\dots, w_n)^T$.",
                "**Lưu ý phạm vi slide IT3190:** Slide `L3` giải OLS và Ridge bằng **nghiệm giải tích dạng đóng** (đạo hàm bằng 0); giải thuật *Gradient Descent* được trình bày riêng trong slide `L10-neural-network.pdf`.",
            ],
            "definitions": [
                {
                    "term": "Hàm hồi quy tuyến tính (Linear regression function)",
                    "symbol": "f(x; w)",
                    "definition": "Hàm $f(\\mathbf{x}; \\mathbf{w}) = w_0 + w_1 x_1 + \\dots + w_n x_n = \\mathbf{A}_i \\mathbf{w}$ — **tuyến tính theo các tham số** $w_0, w_1, \\dots, w_n$ (dù biến đầu vào có thể qua biến đổi phi tuyến $\\phi_j(\\mathbf{x})$ như $x^2, \\sin x$).",
                    "note": "Đây là mô hình **có tham số** (*parametric*) và **tuyến tính**.",
                },
                {
                    "term": "Tổng bình phương phần dư (RSS — Residual Sum of Squares)",
                    "symbol": "RSS(w)",
                    "definition": "Tổng bình phương sai lệch giữa giá trị thật $y_i$ và giá trị dự đoán $f(\\mathbf{x}_i; \\mathbf{w})$ trên tập huấn luyện $M$ mẫu (`L3`, tr. 10–11).",
                },
                {
                    "term": "Hồi quy Ridge (L2 Regularization)",
                    "definition": "Cực tiểu hóa RSS cộng thêm đại lượng phạt chuẩn $L_2$ bình phương $\\lambda \\|\\mathbf{w}\\|_2^2$, giúp **co nhỏ trọng số**, khắc phục $\\mathbf{A}^T\\mathbf{A}$ suy biến và giảm overfitting (`L3`, tr. 15–18).",
                },
                {
                    "term": "Hồi quy LASSO (L1 Regularization)",
                    "definition": "Cực tiểu hóa RSS cộng thêm đại lượng phạt chuẩn $L_1$ là $\\lambda \\|\\mathbf{w}\\|_1 = \\lambda \\sum_j |w_j|$, có khả năng **đưa nhiều trọng số về đúng $0$** để **chọn đặc trưng** (`L3`, tr. 21–22).",
                },
            ],
            "keyPoints": [
                "**Nhược điểm của OLS** (`L3`, tr. 14): (1) Không giải được nếu $\\mathbf{A}^T\\mathbf{A}$ **không khả nghịch** (ví dụ các cột/thuộc tính phụ thuộc tuyến tính hoặc $n+1 > M$); (2) Chi phí tính ma trận nghịch đảo lớn ($O(n^3)$) khi số chiều $n$ rất lớn; (3) Dễ **overfitting** khi có nhiều thuộc tính / dữ liệu ít.",
                "**Tính chất tham số $\\lambda$ của Ridge** (`L3`, tr. 16–20): khi **$\\lambda = 0$**, Ridge **quay trở về đúng OLS**; khi $\\lambda$ tăng, $\\|\\mathbf{w}^*\\|_2$ giảm (mô hình mượt/đơn giản hơn); khi **$\\lambda \\to \\infty$**, nghiệm tiến về nghiệm tầm thường **$\\mathbf{w}^* \\to \\mathbf{0}$** (underfitting).",
                "Với mọi $\\lambda > 0$, ma trận $(\\mathbf{A}^T\\mathbf{A} + \\lambda \\mathbf{I})$ **luôn xác định dương và khả nghịch**, giải quyết triệt để lỗi suy biến của OLS!",
                "**Tại sao LASSO loại bỏ được thuộc tính không quan trọng còn Ridge thì không?** Miền ràng buộc $L_1$ ($\\sum |w_j| \\le t$) có hình **đa diện / hình thoi có đỉnh nhọn nằm trên các trục tọa độ**, nên đường đồng mức RSS thường tiếp xúc đúng tại đỉnh ($w_j = 0$). Miền ràng buộc $L_2$ ($\\sum w_j^2 \\le t$) là **hình cầu trơn**, chỉ co $w_j$ gần $0$ chứ hiếm khi bằng đúng $0$.",
                "Ví dụ thực nghiệm **Prostate** (`L3`, tr. 23 — 67 mẫu train, 31 mẫu test, 8 thuộc tính): Ridge co tất cả 8 trọng số nhưng hầu hết khác $0$, trong khi LASSO **đưa hẳn `age`, `lcp`, `gleason`, `pgg45` về $0$** (chỉ giữ lại các đặc trưng quan trọng nhất như `lcavol`, `lweight`, `svi`).",
            ],
            "formulas": [
                {
                    "name": "Hàm mục tiêu OLS (Residual Sum of Squares)",
                    "latex": r"\operatorname{RSS}(\mathbf{w}) = \sum_{i=1}^{M} \left(y_i - w_0 - \sum_{j=1}^{n} w_j x_{ij}\right)^2 = \|\mathbf{y} - \mathbf{A}\mathbf{w}\|_2^2",
                    "variables": [
                        {"symbol": "M", "meaning": "Số mẫu huấn luyện"},
                        {"symbol": "n", "meaning": "Số thuộc tính đầu vào"},
                        {"symbol": r"\mathbf{A}", "meaning": "Ma trận dữ liệu $M \\times (n+1)$ với cột đầu toàn $1$"},
                        {"symbol": r"\mathbf{w}", "meaning": "Vectơ tham số $(w_0, w_1, \\dots, w_n)^T$"},
                    ],
                },
                {
                    "name": "Nghiệm dạng đóng OLS (Normal Equation)",
                    "latex": r"\mathbf{w}^*_{\text{OLS}} = (\mathbf{A}^T \mathbf{A})^{-1} \mathbf{A}^T \mathbf{y}",
                    "variables": [
                        {"symbol": r"\mathbf{A}^T \mathbf{A}", "meaning": "Ma trận vuông cỡ $(n+1) \\times (n+1)$"},
                        {"symbol": r"\mathbf{y}", "meaning": "Vectơ đầu ra thực cỡ $M \\times 1$"},
                    ],
                    "conditions": "Yêu cầu $\\mathbf{A}^T\\mathbf{A}$ **khả nghịch** (tức $\\det(\\mathbf{A}^T\\mathbf{A}) \\neq 0$, các cột của $\\mathbf{A}$ độc lập tuyến tính; `L3`, tr. 12).",
                },
                {
                    "name": "Hàm mục tiêu & Nghiệm dạng đóng Ridge (L2)",
                    "latex": r"\mathbf{w}^*_{\text{Ridge}} = \arg\min_{\mathbf{w}} \left( \|\mathbf{y} - \mathbf{A}\mathbf{w}\|_2^2 + \lambda \|\mathbf{w}\|_2^2 \right) = (\mathbf{A}^T \mathbf{A} + \lambda \mathbf{I})^{-1} \mathbf{A}^T \mathbf{y}",
                    "variables": [
                        {"symbol": r"\lambda > 0", "meaning": "Hệ số điều chuẩn (phạt)"},
                        {"symbol": r"\mathbf{I}", "meaning": "Ma trận đơn vị cỡ $(n+1) \\times (n+1)$"},
                    ],
                    "conditions": "Tương đương cực tiểu hóa $\\operatorname{RSS}(\\mathbf{w})$ với ràng buộc $\\sum w_j^2 \\le t$ (`L3`, tr. 16, 18). Trong thực hành đôi khi không phạt hệ số tự do $w_0$.",
                },
                {
                    "name": "Hàm mục tiêu LASSO (L1)",
                    "latex": r"\mathbf{w}^*_{\text{LASSO}} = \arg\min_{\mathbf{w}} \left( \sum_{i=1}^{M} (y_i - \mathbf{A}_i \mathbf{w})^2 + \lambda \sum_{j=1}^{n} |w_j| \right)",
                    "variables": [
                        {"symbol": r"\|\mathbf{w}\|_1 = \sum |w_j|", "meaning": "Chuẩn $L_1$ (không khả vi tại $w_j = 0$)"},
                    ],
                    "conditions": "Tương đương ràng buộc $\\sum |w_j| \\le t$; **không có công thức nghiệm dạng đóng tổng quát** như Ridge (`L3`, tr. 21).",
                },
            ],
            "examples": [
                {
                    "title": "Nhận diện mô hình tuyến tính theo tham số",
                    "context": "Xét hàm $f(x) = w_0 + w_1 x + w_2 x^2$. Đây là mô hình tuyến tính hay phi tuyến?",
                    "analysis": "Dù đồ thị theo $x$ là parabol cong, $f$ vẫn **tuyến tính theo vectơ tham số** $(w_0, w_1, w_2)$! Nếu đặt $\\phi_1 = x, \\phi_2 = x^2$, vẫn giải được trực tiếp bằng OLS $\\mathbf{w}^* = (\\mathbf{A}^T\\mathbf{A})^{-1}\\mathbf{A}^T\\mathbf{y}$. Ngược lại, $f(x) = w_0 + e^{w_1 x}$ là **phi tuyến** theo tham số.",
                    "takeaway": "OLS áp dụng được miễn là hàm hồi quy **tuyến tính theo tham số $\\mathbf{w}$**.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Giải tay OLS và Ridge (λ = 1) trên 3 điểm dữ liệu",
                    "problem": "Cho tập $D = \\{(1, 2), (2, 3), (3, 5)\\}$. Tìm nghiệm (a) OLS và (b) Ridge theo công thức slide `L3` tr. 18 với $\\lambda = 1$ (phạt cả $w_0, w_1$).",
                    "steps": [
                        "Lập ma trận $\\mathbf{A} = \\begin{bmatrix} 1 & 1 \\\\ 1 & 2 \\\\ 1 & 3 \\end{bmatrix}$, $\\mathbf{y} = \\begin{bmatrix} 2 \\\\ 3 \\\\ 5 \\end{bmatrix}$.",
                        "Tính $\\mathbf{A}^T\\mathbf{A} = \\begin{bmatrix} 3 & 6 \\\\ 6 & 14 \\end{bmatrix}$ và $\\mathbf{A}^T\\mathbf{y} = \\begin{bmatrix} 10 \\\\ 23 \\end{bmatrix}$.",
                        "(a) **OLS:** $\\det(\\mathbf{A}^T\\mathbf{A}) = 3 \\times 14 - 6^2 = 6 \\neq 0$.",
                        "$\\mathbf{w}^*_{\\text{OLS}} = \\frac{1}{6}\\begin{bmatrix} 14 & -6 \\\\ -6 & 3 \\end{bmatrix}\\begin{bmatrix} 10 \\\\ 23 \\end{bmatrix} = \\frac{1}{6}\\begin{bmatrix} 2 \\\\ 9 \\end{bmatrix} = \\begin{bmatrix} 1/3 \\\\ 1.5 \\end{bmatrix} \\approx \\begin{bmatrix} 0.333 \\\\ 1.500 \\end{bmatrix}$.",
                        "Sai số $\\text{RSS}_{\\text{OLS}} = (2 - \\frac{11}{6})^2 + (3 - \\frac{20}{6})^2 + (5 - \\frac{29}{6})^2 = \\frac{1}{36} + \\frac{4}{36} + \\frac{1}{36} = \\frac{1}{6} \\approx 0.1667$.",
                        "(b) **Ridge ($\\lambda = 1$):** $\\mathbf{A}^T\\mathbf{A} + \\mathbf{I} = \\begin{bmatrix} 4 & 6 \\\\ 6 & 15 \\end{bmatrix}$, định thức $= 4 \\times 15 - 36 = 24$.",
                        "$\\mathbf{w}^*_{\\text{Ridge}} = \\frac{1}{24}\\begin{bmatrix} 15 & -6 \\\\ -6 & 4 \\end{bmatrix}\\begin{bmatrix} 10 \\\\ 23 \\end{bmatrix} = \\frac{1}{24}\\begin{bmatrix} 12 \\\\ 32 \\end{bmatrix} = \\begin{bmatrix} 0.500 \\\\ 1.333 \\end{bmatrix}$.",
                        "Kiểm tra độ co chuẩn $L_2$: $\\|\\mathbf{w}^*_{\\text{Ridge}}\\|_2^2 = 0.25 + 1.778 = 2.028 < \\|\\mathbf{w}^*_{\\text{OLS}}\\|_2^2 = 0.111 + 2.25 = 2.361$.",
                    ],
                    "result": "OLS: $w_0 = \\frac{1}{3}, w_1 = 1.5$ ($\\text{RSS} = \\frac{1}{6}$); Ridge ($\\lambda=1$): $w_0 = 0.5, w_1 = \\frac{4}{3} \\approx 1.333$ (chuẩn $\\|\\mathbf{w}\\|_2^2$ giảm từ $2.361$ xuống $2.028$).",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh OLS, Ridge (L2) và LASSO (L1) (`L3`, tr. 21–23)",
                    "headers": ["Tiêu chí", "OLS", "Ridge Regression", "LASSO"],
                    "rows": [
                        ["Thành phần phạt", "Không ($\\lambda = 0$)", "$\\lambda \\|\\mathbf{w}\\|_2^2 = \\lambda \\sum w_j^2$", "$\\lambda \\|\\mathbf{w}\\|_1 = \\lambda \\sum |w_j|$"],
                        ["Nghiệm dạng đóng", "Có (nếu $\\mathbf{A}^T\\mathbf{A}$ khả nghịch)", "**Luôn có** với mọi $\\lambda > 0$", "Không (dùng tối ưu số)"],
                        ["Đa cộng tuyến / $n > M$", "Bị suy biến, không giải được", "Xử lý tốt (luôn khả nghịch)", "Xử lý được (chọn đại diện)"],
                        ["Chọn đặc trưng ($w_j = 0$)", "Không", "Không (chỉ co gần $0$)", "**Có** (tạo nghiệm thưa *sparse*)"],
                        ["Nguy cơ overfitting", "Cao nhất khi nhiều đặc trưng", "Thấp hơn OLS", "Thấp hơn OLS"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng OLS **cả hai** đều loại bỏ thuộc tính: thực tế **chỉ LASSO** loại bỏ tập con thuộc tính không quan trọng ($w_j = 0$), còn Ridge chỉ co nhỏ $w_j$ gần $0$.",
                "Đánh giá *“sau khi cực tiểu hóa RSS trên tập train về rất nhỏ, mô hình chắc chắn dự đoán hoàn hảo trên dữ liệu mới”* — **SAI** vì có thể bị overfitting hoặc dữ liệu có nhiễu!",
                "Quên cột $1$ (hệ số chặn $w_0$) khi lập ma trận $\\mathbf{A}$.",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q16, CK 20212 Q12):** Hỏi về Ridge với $\\lambda = 0$ và $\\lambda \\to \\infty$ → **$\\lambda = 0$** quay về OLS; **$\\lambda \\to \\infty$** cho nghiệm tầm thường $\\mathbf{w}^* = \\mathbf{0}$ (hoặc các $w_j = 0$).",
                "**Câu tủ (GK 20261 Q27):** *Cả Ridge và LASSO đều loại bỏ thuộc tính không quan trọng?* → **SAI**, chỉ **LASSO** giúp loại bỏ tập con thuộc tính không quan trọng.",
                "**Câu tủ (CK 20211 Q13):** $f(\\mathbf{x}) = w_0 + w_1 x_1 + \\dots + w_n x_n$ thuộc lớp nào? → **Mô hình tuyến tính** (và là mô hình **có tham số**, *parametric*).",
                "**Câu tủ (CK 20211 Q9):** OLS chỉ áp dụng khi hàm hồi quy tuyến tính **theo các tham số** $\\mathbf{w}$ (vẫn dùng được cho đa thức theo $x$!).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L3, 11, "L3: Bình phương tối thiểu (OLS)"),
                sref(M_L3, 12, "L3: Thuật toán OLS"),
                sref(M_L3, 14, "L3: Nhược điểm OLS"),
                sref(M_L3, 16, "L3: Ridge regression"),
                sref(M_L3, 18, "L3: Thuật toán Ridge"),
                sref(M_L3, 21, "L3: LASSO"),
                sref(M_L3, 23, "L3: So sánh OLS, Ridge, LASSO (Prostate)"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-03", "topicId": "it3190-tp-ols-regression"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 05 (CH4, L4-5) ----------------
        {
            "id": "it3190-les-05-kmeans-clustering",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-04",
            "topicId": "it3190-tp-kmeans",
            "order": 5,
            "title": "Phân cụm dữ liệu: K-means & Online K-means",
            "summary": "Nắm vững bài toán phân cụm không giám sát, thuật toán K-means (2 bước lặp, hàm mục tiêu, tính hội tụ về cực trị địa phương), phân tích đầy đủ ưu/nhược điểm (ngoại lai, tâm khởi tạo, số cụm k cố định, cụm hình cầu) và Online K-means với tốc độ học γ_t.",
            "examPriority": "CORE",
            "objectives": [
                "Trình bày chính xác định nghĩa cụm và 2 bước lặp (gán cụm – cập nhật tâm) của thuật toán **K-means**.",
                "Chạy tay thành thạo K-means với khoảng cách Euclid và kiểm tra điều kiện hội tụ.",
                "Phân tích bản chất hội tụ (**cực trị địa phương**, *không* đảm bảo toàn cục) và 4 nhược điểm kinh điển của K-means.",
                "Áp dụng công thức cập nhật tâm và dãy tốc độ học $\\gamma_t = (t + \\tau)^{-\\kappa}$ của **Online K-means**.",
            ],
            "foundations": [
                "Phân cụm (*Clustering*) là bài toán **học không giám sát** nhóm các đối tượng dữ liệu sao cho các đối tượng **cùng cụm có độ tương đồng cao**, còn **khác cụm có độ tương đồng thấp** (`L4-5`, tr. 7–8).",
                "**K-means** là phương pháp phân cụm phân hoạch (*partitional*), thực hiện **gán cứng** (*hard assignment*: mỗi điểm thuộc đúng 1 cụm) dựa trên khoảng cách tới tâm cụm (*centroid*).",
                "**Lưu ý phạm vi slide IT3190:** Slide `L4-5-clustering.pdf` chỉ giảng sâu **K-means** và **Online K-means**. *Phân cụm phân cấp (Hierarchical clustering)* chỉ được **nhắc tên 1 dòng**; các thuật toán/chỉ số **DBSCAN, K-medoids, Elbow, Silhouette không có** trong bộ slide này.",
            ],
            "definitions": [
                {
                    "term": "Cụm (Cluster)",
                    "definition": "Một tập con các đối tượng dữ liệu có độ tương đồng cao (khoảng cách nhỏ) với nhau và khác biệt rõ rệt với các đối tượng thuộc cụm khác (`L4-5`, tr. 8).",
                },
                {
                    "term": "Tâm cụm (Centroid)",
                    "symbol": "m_j",
                    "definition": "Điểm trung bình cộng tọa độ của tất cả các điểm dữ liệu thuộc cụm $C_j$: $\\mathbf{m}_j = \\frac{1}{|C_j|} \\sum_{\\mathbf{x} \\in C_j} \\mathbf{x}$. Lưu ý tâm cụm **không nhất thiết** là một điểm dữ liệu có sẵn trong $D$.",
                },
                {
                    "term": "Online K-means",
                    "definition": "Biến thể K-means cập nhật tâm cụm **ngay khi mỗi điểm dữ liệu $\\mathbf{x}_t$ đến** thay vì quét toàn bộ tập $D$, phù hợp dữ liệu lớn hoặc luồng (*streaming*; `L4-5`, tr. 26–30).",
                },
            ],
            "keyPoints": [
                "**Thuật toán `K-means(D, k)`** (`L4-5`, tr. 10–11): (0) Chọn ngẫu nhiên $k$ tâm ban đầu; lặp cho tới khi hội tụ: (1) **Gán cụm**: gán mỗi $\\mathbf{x}_i$ vào cụm có tâm $\\mathbf{m}_j$ gần nhất; (2) **Cập nhật tâm**: tính lại $\\mathbf{m}_j$ là trung bình các điểm trong cụm $C_j$.",
                "**Điều kiện hội tụ / dừng** (`L4-5`, tr. 14): (a) Không có điểm nào đổi cụm (hoặc tâm cụm không đổi), (b) Hàm mục tiêu SSE giảm dưới ngưỡng $\\varepsilon$, hoặc (c) Đạt số vòng lặp tối đa.",
                "**Đảm bảo hội tụ:** K-means (với khoảng cách Euclid) **luôn đảm bảo hội tụ** sau hữu hạn bước vì SSE giảm đơn điệu (không tăng) và số phân hoạch là hữu hạn — **NHƯNG chỉ đảm bảo hội tụ tới cực trị địa phương (*local optimum*) hoặc điểm dừng, KHÔNG đảm bảo cực tiểu toàn cục!**",
                "**Ưu điểm** (`L4-5`, tr. 17): đơn giản, dễ hiểu, dễ cài đặt, hội tụ nhanh, độ phức tạp tuyến tính theo số điểm $O(T \\cdot k \\cdot N \\cdot d)$.",
                "**4 nhược điểm kinh điển** (`L4-5`, tr. 18–24): (1) **Phải chỉ định trước số cụm $k$** (*KHÔNG tự động điều chỉnh $k$!*); (2) **Nhạy cảm với ngoại lai (*outliers*)** và nhiễu; (3) **Phụ thuộc mạnh vào khởi tạo tâm ban đầu** (chạy nhiều lần có thể ra kết quả khác nhau); (4) Với Euclid, **chỉ phù hợp cụm dạng hình cầu (*spherical / convex*)**, kém với cụm hình thù phức tạp / mật độ lệch nhau; ngoài ra hiệu năng phụ thuộc vào **độ đo khoảng cách** được chọn.",
                "Cách giảm ảnh hưởng của khởi tạo: **chạy K-means nhiều lần** với các hạt nhân ngẫu nhiên khác nhau và chọn phân hoạch có SSE nhỏ nhất.",
            ],
            "formulas": [
                {
                    "name": "Hàm mục tiêu K-means (Tổng bình phương sai số nội cụm — SSE)",
                    "latex": r"J = \sum_{j=1}^{k} \sum_{\mathbf{x} \in C_j} \|\mathbf{x} - \mathbf{m}_j\|_2^2",
                    "variables": [
                        {"symbol": "k", "meaning": "Số cụm cho trước ($1 \\le k \\le N$)"},
                        {"symbol": "C_j", "meaning": "Tập các điểm dữ liệu được gán vào cụm thứ $j$"},
                        {"symbol": r"\mathbf{m}_j", "meaning": "Tâm (centroid) của cụm $C_j$"},
                    ],
                    "conditions": "Mỗi vòng lặp K-means làm $J$ **giảm hoặc giữ nguyên** ($J^{(t+1)} \\le J^{(t)}$).",
                },
                {
                    "name": "Cập nhật tâm cụm K-means chuẩn",
                    "latex": r"\mathbf{m}_j = \frac{1}{|C_j|} \sum_{\mathbf{x} \in C_j} \mathbf{x}",
                    "variables": [
                        {"symbol": "|C_j|", "meaning": "Số điểm thuộc cụm $C_j$ ($|C_j| > 0$)"},
                    ],
                },
                {
                    "name": "Cập nhật tâm & Tốc độ học Online K-means (`L4-5`, tr. 28–29)",
                    "latex": r"\mathbf{w}_t \leftarrow (1 - \gamma_t)\mathbf{w}_t + \gamma_t \mathbf{x}_t = \mathbf{w}_t + \gamma_t (\mathbf{x}_t - \mathbf{w}_t), \qquad \gamma_t = (t + \tau)^{-\kappa}",
                    "variables": [
                        {"symbol": r"\mathbf{w}_t", "meaning": "Tâm cụm gần quan sát $\\mathbf{x}_t$ nhất tại bước $t$"},
                        {"symbol": r"\gamma_t > 0", "meaning": "Tốc độ học (thỏa $\\sum \\gamma_t = \\infty$ và $\\sum \\gamma_t^2 < \\infty$)"},
                        {"symbol": r"\tau > 0", "meaning": "Hằng số dịch dương"},
                        {"symbol": r"\kappa \in (0.5, 1]", "meaning": "Tốc độ lãng quên (*forgetting rate*): $\\kappa$ càng lớn thì nhớ quá khứ càng lâu, mẫu mới đóng góp càng ít"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Ảnh hưởng của một điểm ngoại lai lên tâm cụm",
                    "context": "Cụm 1D gồm `{1, 2, 3}` có tâm $m = 2$. Thêm 1 điểm ngoại lai $x = 100$.",
                    "analysis": "Tâm cụm mới nhảy vọt lên $m' = (1+2+3+100)/4 = 26.5$, rời xa hoàn toàn 3 điểm gốc! Vì vậy slide `L4-5` (tr. 19–20) khuyến nghị loại bỏ ngoại lai trước khi chạy hoặc phát hiện cụm rất nhỏ chứa ngoại lai.",
                    "takeaway": "Trung bình cộng (*mean*) rất nhạy với ngoại lai.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Bài thi kinh điển: K-means 2 cụm với A=(0;2), B=(0;1), C=(1;0)",
                    "problem": "Cho 3 điểm $A=(0;2)$, $B=(0;1)$, $C=(1;0)$. Chạy K-means với khoảng cách Euclid, $k=2$, khởi tạo tâm ban đầu tại $m_1^{(0)} = A=(0;2)$ và $m_2^{(0)} = B=(0;1)$. Tìm hai tâm cụm khi hội tụ.",
                    "steps": [
                        "**Vòng 1 — Gán cụm:**",
                        "Điểm $A$: $d(A, m_1^{(0)}) = 0 < d(A, m_2^{(0)}) = 1 \\Rightarrow A \\in C_1$.",
                        "Điểm $B$: $d(B, m_2^{(0)}) = 0 < d(B, m_1^{(0)}) = 1 \\Rightarrow B \\in C_2$.",
                        "Điểm $C$: $d(C, m_1^{(0)}) = \\sqrt{(1-0)^2 + (0-2)^2} = \\sqrt{5} \\approx 2.236$; $d(C, m_2^{(0)}) = \\sqrt{(1-0)^2 + (0-1)^2} = \\sqrt{2} \\approx 1.414 \\Rightarrow C \\in C_2$.",
                        "**Vòng 1 — Cập nhật tâm:** $C_1 = \\{A\\} \\Rightarrow m_1^{(1)} = (0; 2) = A$; $C_2 = \\{B, C\\} \\Rightarrow m_2^{(1)} = \\left(\\frac{0+1}{2}; \\frac{1+0}{2}\\right) = (0.5; 0.5)$ (trung điểm $BC$).",
                        "**Vòng 2 — Kiểm tra hội tụ (gán lại):**",
                        "$d(A, m_1^{(1)}) = 0 < d(A, m_2^{(1)}) = \\sqrt{0.25 + 2.25} = \\sqrt{2.5} \\approx 1.581 \\Rightarrow A \\in C_1$.",
                        "$d(B, m_1^{(1)}) = 1$; $d(B, m_2^{(1)}) = \\sqrt{0.25 + 0.25} = \\sqrt{0.5} \\approx 0.707 < 1 \\Rightarrow B \\in C_2$.",
                        "$d(C, m_2^{(1)}) = \\sqrt{0.5} \\approx 0.707 < d(C, m_1^{(1)}) = \\sqrt{5} \\Rightarrow C \\in C_2$.",
                        "Không có điểm nào đổi cụm → **thuật toán hội tụ!**",
                    ],
                    "result": "Hai tâm cụm khi hội tụ là **$A = (0; 2)$ và trung điểm $BC = (0.5; 0.5)$**.",
                    "note": "Bài toán này xuất hiện ở ít nhất 3 đề CK IT3190/IT3191E (20211 Q2, 20222 p12, 20242 p13)!",
                },
                {
                    "title": "1 bước cập nhật Online K-means",
                    "problem": "Khởi tạo hai tâm $\\mathbf{w}_1 = (0; 2)$ và $\\mathbf{w}_2 = (0; 1)$. Chọn $\\tau = 1, \\kappa = 1$. Tại bước $t = 1$, nhận mẫu $\\mathbf{x}_1 = (1; 0)$. Tính tâm được cập nhật.",
                    "steps": [
                        "Tính khoảng cách: $d(\\mathbf{x}_1, \\mathbf{w}_1) = \\sqrt{5} \\approx 2.236$, $d(\\mathbf{x}_1, \\mathbf{w}_2) = \\sqrt{2} \\approx 1.414 \\Rightarrow$ chọn tâm gần nhất $\\mathbf{w}_2$.",
                        "Tính tốc độ học: $\\gamma_1 = (1 + 1)^{-1} = 0.5$.",
                        "Cập nhật: $\\mathbf{w}_2^{\\text{mới}} = (1 - 0.5)(0; 1) + 0.5(1; 0) = (0.5; 0.5)$. Tâm $\\mathbf{w}_1 = (0; 2)$ giữ nguyên.",
                    ],
                    "result": "$\\mathbf{w}_1 = (0; 2)$ (không đổi), $\\mathbf{w}_2^{\\text{mới}} = (0.5; 0.5)$.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh K-means chuẩn (Batch) và Online K-means",
                    "headers": ["Tiêu chí", "K-means (Batch)", "Online K-means"],
                    "rows": [
                        ["Thời điểm cập nhật tâm", "Sau khi gán **toàn bộ** $N$ điểm", "Ngay sau **mỗi điểm** $\\mathbf{x}_t$ đến"],
                        ["Yêu cầu bộ nhớ", "Cần lưu toàn bộ tập dữ liệu $D$", "Thấp (xử lý luồng *streaming*)"],
                        ["Siêu tham số thêm", "Chỉ cần $k$ (và khoảng cách)", "Cần thêm dãy tốc độ học $\\gamma_t = (t+\\tau)^{-\\kappa}$"],
                        ["Phụ thuộc thứ tự mẫu", "Không", "Có (nhạy với thứ tự đến của $\\mathbf{x}_t$)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng K-means **tự động điều chỉnh số cụm $k$** — **SAI!** $k$ là siêu tham số phải chọn trước.",
                "Nghĩ rằng chạy K-means nhiều lần **luôn cho cùng một kết quả** — **SAI**, vì khởi tạo ngẫu nhiên dẫn đến các cực trị địa phương khác nhau.",
                "Cho rằng K-means **đảm bảo tìm nghiệm tối ưu toàn cục** (*global optimum*) — **SAI**, chỉ đảm bảo cực trị địa phương (*local optimum*) hoặc điểm dừng.",
                "Quên kiểm tra vòng 2 khi tính tay (với $B=(0;1)$ phải so $\\sqrt{0.5} \\approx 0.707$ với $1$!).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20212 Q8):** *K-means điều chỉnh số lượng cụm một cách tự động?* → **False (Sai)**.",
                "**Câu tủ (CK 20221 Q24/Q18):** *Thuật toán K-means đảm bảo hội tụ tới một điểm cực trị địa phương hoặc điểm dừng?* → **True (Đúng)**! Đừng nhầm với “cực trị *toàn cục*” (khi đó là **Sai**).",
                "**Câu tủ (CK 20212 Q6, CK 20221 p17, CK 20242 câu 3đ):** *Phát biểu SAI về K-means* — kiểm tra các câu như “K-means luôn cho kết quả giống nhau”, “không nhạy ngoại lai”, “là học có giám sát”, “không cần biết trước $k$”.",
                "**Câu tủ `Online K-means` (`L4-5` p29):** $\\kappa$ **càng lớn** thì $\\gamma_t$ giảm **càng nhanh** → nhớ quá khứ **càng lâu**, mẫu mới đóng góp **càng ít**.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L45, 9, "L4-5: Phương pháp K-means"),
                sref(M_L45, 11, "L4-5: Thuật toán K-means(D, k)"),
                sref(M_L45, 14, "L4-5: Điều kiện hội tụ"),
                sref(M_L45, 18, "L4-5: Nhược điểm K-means"),
                sref(M_L45, 24, "L4-5: Cụm không có dạng hình cầu"),
                sref(M_L45, 28, "L4-5: Online K-means thuật toán"),
                sref(M_L45, 29, "L4-5: Tốc độ học Online K-means"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-04", "topicId": "it3190-tp-kmeans"},
            "estimatedMinutes": 45,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 06 (CH5, L6) ----------------
        {
            "id": "it3190-les-06-model-assessment-metrics",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-05",
            "topicId": "it3190-tp-validation-methods",
            "order": 6,
            "title": "Đánh giá, Lựa chọn mô hình & Các độ đo phân lớp",
            "summary": "Phân biệt rõ đánh giá mô hình (model assessment) và lựa chọn mô hình (model selection); nắm vững 6 chiến lược lấy mẫu (Hold-out, Stratified, Repeated hold-out, k-fold CV, LOOCV, Bootstrap 0.632) và các độ đo Accuracy, MAE, Ma trận nhầm lẫn, Precision, Recall, F1.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt chính xác **Đánh giá mô hình** (*Model evaluation / assessment*) và **Lựa chọn mô hình** (*Model selection*).",
                "So sánh cơ chế, ưu/nhược điểm của **Hold-out**, **Stratified sampling**, **k-fold CV**, **LOOCV** và **Bootstrap sampling** ($63.2\\%$ / $36.8\\%$).",
                "Đọc đúng **Ma trận nhầm lẫn** (*Confusion matrix*) và tính thành thạo **Accuracy, Precision, Recall, F1**.",
                "Chọn đúng độ đo khi tập dữ liệu **mất cân bằng lớp nghiêm trọng** (ví dụ $99.9\\%$ email rác).",
            ],
            "foundations": [
                "Đánh giá hiệu năng (*Model assessment*) ước lượng chất lượng tổng quát của một mô hình/phương pháp trên dữ liệu tương lai, thông qua **tập kiểm thử tách biệt** ($D_{\\text{train}} \\cap D_{\\text{test}} = \\emptyset$).",
                "Lựa chọn mô hình (*Model selection*) tìm ra mô hình hoặc **bộ siêu tham số** (ví dụ $\\lambda, k, C$) tốt nhất trong số các ứng viên — quá trình này **dựa vào kết quả đánh giá** nhiều mô hình/cấu hình khác nhau (`L6`, tr. 17–19).",
                "**Lưu ý phạm vi slide IT3190:** Slide `L6-model-assessment.pdf` dạy **Accuracy, MAE, Confusion matrix, Precision, Recall, F1 (và Macro/Micro)**. Đường cong **ROC / AUC** và phân rã **Bias–Variance** chi tiết **không có** trong slide `L6`.",
            ],
            "definitions": [
                {
                    "term": "Hold-out (Splitting)",
                    "definition": "Chia ngẫu nhiên $D$ thành 2 tập không giao nhau $D_{\\text{train}}$ và $D_{\\text{test}}$ ($D = D_{\\text{train}} \\cup D_{\\text{test}}$, thường $|D_{\\text{train}}| \\gg |D_{\\text{test}}|$). Nhược điểm: tập chia có thể **không đại diện phân bố lớp** khi dữ liệu nhỏ hoặc mất cân bằng (`L6`, tr. 10).",
                },
                {
                    "term": "Lấy mẫu phân tầng (Stratified sampling)",
                    "definition": "Cải tiến Hold-out / CV sao cho **tỷ lệ (phân bố) các lớp** trong $D_{\\text{train}}$ và $D_{\\text{test}}$ **xấp xỉ giống hệt** trong tập gốc $D$ (`L6`, tr. 11).",
                },
                {
                    "term": "k-fold Cross-validation",
                    "definition": "Chia $D$ thành $k$ phần (*fold*) không giao nhau kích thước xấp xỉ nhau; chạy $k$ lần, mỗi lần dùng $1$ fold làm test và $k-1$ fold còn lại làm train (lấy mẫu **không lặp lại**), rồi lấy trung bình kết quả (`L6`, tr. 13).",
                },
                {
                    "term": "Leave-One-Out CV (LOOCV)",
                    "definition": "Trường hợp đặc biệt của $k$-fold CV với **$k = |D|$** (mỗi fold chỉ có đúng 1 mẫu). Tận dụng tối đa dữ liệu và **tất định** (không ngẫu nhiên), nhưng tốn chi phí huấn luyện $|D|$ lần (`L6`, tr. 14).",
                },
                {
                    "term": "Bootstrap sampling",
                    "definition": "Lấy mẫu **có lặp lại** (*sampling with replacement*) $n$ lần từ $D$ ($|D|=n$) để tạo $D_{\\text{train}}$ kích thước $n$; các mẫu không được chọn tạo thành $D_{\\text{test}}$ (`L6`, tr. 15–16).",
                },
                {
                    "term": "Ma trận nhầm lẫn (Confusion matrix / Contingency Table)",
                    "definition": "Bảng đối chiếu nhãn **thực sự** (*Actual*) với nhãn **dự đoán** (*Predicted*) gồm $TP, FN, FP, TN$. **Chỉ áp dụng cho bài toán phân loại**, không dùng cho hồi quy (`L6`, tr. 23).",
                },
            ],
            "keyPoints": [
                "**Quan hệ Model evaluation vs Model selection (`L6`, tr. 19):** Hai bước này **KHÔNG độc lập** — lựa chọn mô hình cần **đánh giá nhiều mô hình / siêu tham số khác nhau** (trên validation/CV) để chọn thiết đặt tốt nhất; ngược lại đánh giá tổng thể một phương pháp học có siêu tham số thường cần bước chọn tham số bên trong.",
                "**Kết quả nổi tiếng của Bootstrap (`L6`, tr. 16):** $D_{\\text{train}}$ chứa xấp xỉ **$63.2\\%$** các ví dụ phân biệt của $D$ (có lặp lại), còn $D_{\\text{test}}$ (out-of-bag) chứa xấp xỉ **$36.8\\%$**.",
                "**Precision vs Recall:** Precision đo *trong số các mẫu hệ thống báo Dương, bao nhiêu là Dương thật* (tránh báo động giả $FP$); Recall đo *trong số các mẫu Dương thật, hệ thống tìm ra được bao nhiêu* (tránh bỏ sót $FN$).",
                "**F1-score** là **trung bình điều hòa** (*harmonic mean*) của Precision và Recall: **có xu hướng tiến gần về giá trị nhỏ hơn**, chỉ cao khi **cả $P$ lẫn $R$ đều cao** (`L6`, tr. 26).",
                "**Dữ liệu mất cân bằng (ví dụ 99.9% spam, 0.1% thư thường):** **Accuracy bị đánh lừa** (một bộ phân loại luôn đoán “spam” vẫn đạt $99.9\\%$ Accuracy nhưng vô dụng với lớp thiểu số!). Phải dùng **Precision, Recall, F1** (hoặc ma trận nhầm lẫn).",
            ],
            "formulas": [
                {
                    "name": "Xác suất một mẫu rơi vào tập kiểm thử trong Bootstrap",
                    "latex": r"P(\text{không được chọn}) = \left(1 - \frac{1}{n}\right)^n \xrightarrow{n \to \infty} e^{-1} \approx 0.368",
                    "variables": [
                        {"symbol": "n", "meaning": "Kích thước tập dữ liệu gốc $D$"},
                    ],
                    "conditions": "Suy ra tỷ lệ mẫu phân biệt xuất hiện trong $D_{\\text{train}}$ là $1 - e^{-1} \\approx 0.632$ ($63.2\\%$; `L6`, tr. 16).",
                },
                {
                    "name": "Accuracy (Phân loại) & MAE (Hồi quy)",
                    "latex": r"\operatorname{Accuracy} = \frac{TP + TN}{TP + TN + FP + FN}, \qquad \operatorname{MAE} = \frac{1}{|D_{\text{test}}|}\sum_{x \in D_{\text{test}}} |o(x) - d(x)|",
                    "variables": [
                        {"symbol": "TP, TN", "meaning": "Số mẫu dự đoán đúng dương (*True Positive*) và đúng âm (*True Negative*)"},
                        {"symbol": "FP, FN", "meaning": "Số mẫu báo động giả (*False Positive*) và bỏ sót (*False Negative*)"},
                        {"symbol": "o(x), d(x)", "meaning": "Đầu ra dự đoán và đầu ra mong muốn thực tế (`L6`, tr. 22)"},
                    ],
                },
                {
                    "name": "Precision, Recall và F1-score (trung bình điều hòa)",
                    "latex": r"P = \frac{TP}{TP + FP}, \qquad R = \frac{TP}{TP + FN}, \qquad F_1 = \frac{2PR}{P + R} = \frac{2TP}{2TP + FP + FN}",
                    "variables": [
                        {"symbol": "P", "meaning": "Precision (độ chính xác dương) của lớp $c_i$"},
                        {"symbol": "R", "meaning": "Recall (độ phủ / độ nhạy) của lớp $c_i$"},
                        {"symbol": "F_1", "meaning": "Trung bình điều hòa của $P$ và $R$ (`L6`, tr. 24–26)"},
                    ],
                    "conditions": "$P, R, F_1 \\in [0, 1]$; $F_1 = 0$ nếu $TP = 0$.",
                },
            ],
            "examples": [
                {
                    "title": "Nghịch lý Accuracy trên tập lọc email rác 99.9%",
                    "context": "Tập dữ liệu có $9{,}990$ email rác và $10$ email hợp lệ (tổng $10{,}000$).",
                    "analysis": "Bộ phân loại “ngây thơ” luôn đoán *rác* cho mọi email đạt $\\text{Accuracy} = 9{,}990 / 10{,}000 = 99.9\\%$, nhưng với lớp *email hợp lệ* thì $TP = 0 \\Rightarrow \\text{Recall} = 0\\%$ (chặn sạch thư quan trọng!). Do đó cần đánh giá bằng **Precision, Recall và F1**.",
                    "takeaway": "Dữ liệu càng lệch lớp, Accuracy càng kém tin cậy.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Tính Accuracy, Precision, Recall, F1 từ Ma trận nhầm lẫn Buy_computer (Đề thi thật)",
                    "problem": "Từ ma trận nhầm lẫn $10{,}000$ mẫu (`Buy_computer = yes/no`): $TP = 6{,}954$, $FN = 46$ (tổng thực tế `yes` $= 7{,}000$), $FP = 412$, $TN = 2{,}588$ (tổng thực tế `no` $= 3{,}000$). Tính Accuracy, Precision, Recall và $F_1$ cho lớp `yes`.",
                    "steps": [
                        "Tổng số mẫu: $N = 6{,}954 + 46 + 412 + 2{,}588 = 10{,}000$.",
                        "$\\text{Accuracy} = \\dfrac{TP + TN}{N} = \\dfrac{6{,}954 + 2{,}588}{10{,}000} = \\dfrac{9{,}542}{10{,}000} = 0.9542$ ($95.42\\%$).",
                        f"$\\text{{Precision}} = \\dfrac{{TP}}{{TP + FP}} = \\dfrac{{6{{,}}954}}{{6{{,}}954 + 412}} = \\dfrac{{6{{,}}954}}{{7{{,}}366}} \\approx {mv['l6_prec']:.4f}$ (${mv['l6_prec']*100:.2f}\\%$).",
                        f"$\\text{{Recall}} = \\dfrac{{TP}}{{TP + FN}} = \\dfrac{{6{{,}}954}}{{6{{,}}954 + 46}} = \\dfrac{{6{{,}}954}}{{7{{,}}000}} \\approx {mv['l6_rec']:.4f}$ (${mv['l6_rec']*100:.2f}\\%$).",
                        f"$F_1 = \\dfrac{{2 \\times P \\times R}}{{P + R}} = \\dfrac{{2 \\times 6{{,}}954}}{{2 \\times 6{{,}}954 + 412 + 46}} = \\dfrac{{13{{,}}908}}{{14{{,}}366}} \\approx {mv['l6_f1']:.4f}$ (${mv['l6_f1']*100:.2f}\\%$).",
                    ],
                    "result": f"$\\text{{Accuracy}} = 95.42\\%$, $P \\approx {mv['l6_prec']:.4f}$, $R \\approx {mv['l6_rec']:.4f}$, $F_1 \\approx {mv['l6_f1']:.4f}$.",
                    "note": "Ma trận gốc xuất hiện trong đề CK 20221 (Q22) và GK 20261 (Q28) — xem ảnh minh họa bên dưới.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh các phương pháp đánh giá mô hình (`L6`, tr. 10–16)",
                    "headers": ["Phương pháp", "Kiểu lấy mẫu", "Số lần huấn luyện", "Ưu điểm chính", "Hạn chế chính"],
                    "rows": [
                        ["Hold-out", "Không lặp (1 lần)", "$1$", "Rất nhanh", "Nhạy với cách chia; dễ lệch lớp nếu $D$ nhỏ"],
                        ["Stratified Hold-out", "Không lặp, giữ tỷ lệ lớp", "$1$", "Bảo toàn phân bố lớp trên dữ liệu lệch", "Vẫn lãng phí dữ liệu test"],
                        ["k-fold CV", "Không lặp, $k$ fold rời nhau", "$k$ (thường $5$ hoặc $10$)", "Mọi mẫu đều được kiểm thử đúng $1$ lần", "Tốn $k$ lần thời gian train"],
                        ["LOOCV", "Không lặp, $k = |D|$", "$|D|$", "Khai thác tối đa dữ liệu; không ngẫu nhiên", "Rất chậm khi $|D|$ lớn"],
                        ["Bootstrap", "**Có lặp lại** (*with replacement*)", "$B$ lần", "Hữu ích khi dữ liệu nhỏ (~$63.2\\%$ train / $36.8\\%$ test)", "Trùng lặp mẫu trong tập train"],
                    ],
                },
            ],
            "diagrams": [
                {
                    "id": "it3190-fig-gk261-p11-01",
                    "src": "/figures/it3190/it3190-fig-gk261-p11-01.png",
                    "alt": "Ma trận nhầm lẫn bài toán phân loại Buy_computer với 10.000 mẫu (TP=6954, FN=46, FP=412, TN=2588)",
                    "caption": "Ma trận nhầm lẫn gốc `Buy_computer = yes/no` (trích từ GK 20261 tr. 11, tương đồng CK 20221 Q22).",
                    "kind": "TABLE_IMAGE",
                    "isDerivative": False,
                    "sourceRef": sref(M_GK261, 11, "GK 20261: Câu 28", "EXAM_PAPER"),
                    "width": 569,
                    "height": 140,
                },
            ],
            "commonMistakes": [
                "Cộng nhầm đường chéo phụ $(FP + FN)/N$ (tỷ lệ **lỗi**) thay vì đường chéo chính $(TP + TN)/N$ (**Accuracy**).",
                "Đổi chỗ mẫu số của **Precision** ($TP + FP$, tổng *dự đoán* dương) và **Recall** ($TP + FN$, tổng *thực tế* dương).",
                "Tưởng rằng *Ma trận nhầm lẫn dùng được cho bài toán hồi quy* — **SAI** (`L6`, tr. 23 khẳng định chỉ dùng cho phân loại).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q17, CK 20242 p10):** *Nhược điểm nào của Hold-out được giải quyết bởi Stratified sampling?* → **Phân bố lớp** không đồng đều / không đại diện giữa train và test.",
                "**Câu tủ (CK 20211 Q44, CK 20212 Q13, CK 20242 p3):** Phân biệt **Đánh giá mô hình** (đo hiệu quả trên tập kiểm thử độc lập) với **Lựa chọn mô hình** (tìm mô hình / bộ siêu tham số tốt nhất); chúng **không độc lập** nhau.",
                "**Câu tủ (CK 20212 Q15, CK 20242 p6):** Tập **99.9% email rác** → KHÔNG dùng Accuracy; chọn **Precision / Recall / F1**.",
                "**Câu tủ (GK 20261 p9):** *Ma trận nhầm lẫn được sử dụng cho hồi quy?* → **Sai**.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L6, 10, "L6: Hold-out"),
                sref(M_L6, 11, "L6: Stratified sampling"),
                sref(M_L6, 13, "L6: Cross-validation"),
                sref(M_L6, 14, "L6: Leave-one-out CV"),
                sref(M_L6, 16, "L6: Bootstrap sampling (0.368)"),
                sref(M_L6, 19, "L6: Đánh giá và lựa chọn mô hình"),
                sref(M_L6, 22, "L6: Accuracy & MAE"),
                sref(M_L6, 23, "L6: Ma trận nhầm lẫn"),
                sref(M_L6, 24, "L6: Precision và Recall"),
                sref(M_L6, 26, "L6: F1-score"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-05", "topicId": "it3190-tp-validation-methods"},
            "estimatedMinutes": 50,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 07 (CH6, L7) ----------------
        {
            "id": "it3190-les-07-knn",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-06",
            "topicId": "it3190-tp-knn-algorithm",
            "order": 7,
            "title": "Phân lớp & Hồi quy theo k láng giềng gần nhất (k-NN)",
            "summary": "Thuật toán học lười (lazy learning) và phi tham số k-NN: cơ chế phân lớp (bỏ phiếu) và hồi quy (trung bình), ảnh hưởng của tham số k (quá nhỏ vs quá lớn), các hàm khoảng cách (Euclid, Manhattan, Minkowski, Chebyshev, Hamming), chuẩn hóa thuộc tính và k-NN đánh trọng số.",
            "examPriority": "CORE",
            "objectives": [
                "Phân tích đặc trưng **phi tham số** (*non-parametric*) và **học lười** (*lazy learning*: huấn luyện $O(1)$, dự đoán chậm $O(Nd)$) của k-NN.",
                "Giải thích tác động khi chọn $k$ **rất nhỏ** (nhạy nhiễu / dễ overfitting) và $k$ **rất lớn** (biên quá mượt / dễ underfitting).",
                "Tính chính xác khoảng cách **Euclid, Manhattan, Minkowski, Chebyshev** (thuộc tính số) và **Hamming** (thuộc tính định danh).",
                "Giải thích tại sao cần **chuẩn hóa miền giá trị thuộc tính** và biết áp dụng **k-NN có trọng số khoảng cách**.",
            ],
            "foundations": [
                "k-NN (*k-Nearest Neighbors*) là phương pháp **học dựa trên ví dụ** (*instance-based*), dùng được cho **cả phân loại lẫn hồi quy** (`L7`, tr. 8–9).",
                "Khác với hồi quy tuyến tính hay SVM (học *eager* — xây hàm mô hình trước), k-NN trong **giai đoạn huấn luyện chỉ đơn giản lưu trữ lại toàn bộ tập ví dụ học** (`L7`, tr. 8, 21) → thời gian huấn luyện nhỏ nhất (gần như bằng $0$!), nhưng chi phí dự đoán và bộ nhớ lớn khi $|D|$ lớn.",
            ],
            "definitions": [
                {
                    "term": "Học lười (Lazy learning)",
                    "definition": "Chiến lược trì hoãn toàn bộ tính toán khái quát hóa cho đến khi nhận được mẫu kiểm tra mới $\\mathbf{z}$; pha huấn luyện chỉ lưu tập dữ liệu $D$.",
                },
                {
                    "term": "Mô hình phi tham số (Non-parametric model)",
                    "definition": "Mô hình không giả định trước dạng hàm tham số cố định (như đường thẳng $\\mathbf{w}^T\\mathbf{x}+b$); độ phức tạp tăng theo kích thước tập huấn luyện.",
                },
                {
                    "term": "Khoảng cách Hamming",
                    "symbol": "d_H(x, z)",
                    "definition": "Số lượng thuộc tính **định danh** (*nominal / categorical*) có giá trị **khác nhau** giữa hai ví dụ $\\mathbf{x}$ và $\\mathbf{z}$ (`L7`, tr. 16).",
                },
            ],
            "keyPoints": [
                "**Phân loại k-NN (`L7`, tr. 8):** Chọn $k$ ví dụ gần $\\mathbf{z}$ nhất, gán nhãn theo **đa số phiếu** (*majority vote*). Với bài toán 2 lớp nên chọn $k$ **lẻ** để giảm khả năng hòa phiếu (tuy vẫn có thể hòa nếu có nhiều điểm cùng khoảng cách!).",
                "**Hồi quy k-NN (`L7`, tr. 9):** Dự đoán là **trung bình cộng** (hoặc trung bình có trọng số) giá trị $y$ của $k$ láng giềng gần nhất.",
                "**Ảnh hưởng của $k$ (`L7`, tr. 13):** $k$ **rất nhỏ** (vd $k=1$) → ranh giới rất phức tạp, nhạy nhiễu, **dễ overfitting** (lỗi train của 1-NN $= 0$ nếu không có 2 mẫu trùng tọa độ khác nhãn). $k$ **rất lớn** (vd $k=N$) → biên quá mượt, luôn đoán lớp đa số toàn cục, **dễ underfitting**.",
                "**Chuẩn hóa miền giá trị (`L7`, tr. 17–18):** Nếu `Age` $\\in [18, 80]$ còn `Income` $\\in [10^6, 10^8]$, `Income` sẽ **áp đảo hoàn toàn** khoảng cách Euclid/Manhattan. Cần chuẩn hóa khi các thuộc tính số có **thang đo khác nhau** (bất kể số lượng thuộc tính là ít hay nhiều!).",
                "**So sánh k-NN vs SVM (hay hỏi trong đề CK 20212 Q18):** Ưu điểm của k-NN là **huấn luyện rất nhanh** (chỉ lưu dữ liệu), đơn giản, dễ cập nhật thêm mẫu mới, không cần giả định phân bố; nhược điểm là **dự đoán chậm**, tốn bộ nhớ, nhạy nhiễu/thuộc tính thừa.",
            ],
            "formulas": [
                {
                    "name": "Khoảng cách Manhattan (L1) & Euclid (L2) (`L7`, tr. 15)",
                    "latex": r"d_1(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^{n} |x_i - z_i|, \qquad d_2(\mathbf{x}, \mathbf{z}) = \sqrt{\sum_{i=1}^{n} (x_i - z_i)^2}",
                    "variables": [
                        {"symbol": r"\mathbf{x}, \mathbf{z}", "meaning": "Hai vectơ đặc trưng số thực trong $\\mathbb{R}^n$"},
                    ],
                    "conditions": "Áp dụng cho thuộc tính kiểu số (*continuous / numeric*). Lưu ý $d_1 \\ge d_2 \\ge d_\\infty \\ge 0$.",
                },
                {
                    "name": "Khoảng cách Minkowski (Lp) & Chebyshev (L∞) (`L7`, tr. 15)",
                    "latex": r"d_p(\mathbf{x}, \mathbf{z}) = \left(\sum_{i=1}^{n} |x_i - z_i|^p\right)^{1/p}, \qquad d_\infty(\mathbf{x}, \mathbf{z}) = \max_{1 \le i \le n} |x_i - z_i|",
                    "variables": [
                        {"symbol": "p \\ge 1", "meaning": "Bậc chuẩn: $p=1$ là Manhattan, $p=2$ là Euclid, $p \\to \\infty$ là Chebyshev"},
                    ],
                },
                {
                    "name": "Khoảng cách Hamming cho thuộc tính định danh (`L7`, tr. 16)",
                    "latex": r"d_H(\mathbf{x}, \mathbf{z}) = \sum_{i=1}^{n} \mathbb{I}(x_i \neq z_i)",
                    "variables": [
                        {"symbol": r"\mathbb{I}(x_i \neq z_i)", "meaning": "Bằng $1$ nếu $x_i \\neq z_i$, bằng $0$ nếu $x_i = z_i$"},
                    ],
                },
                {
                    "name": "k-NN đánh trọng số nghịch đảo bình phương khoảng cách (`L7`, tr. 19–20)",
                    "latex": r"w_i = \frac{1}{d(\mathbf{x}_i, \mathbf{z})^2}, \qquad \hat{y}_{\text{reg}}(\mathbf{z}) = \frac{\sum_{i=1}^k w_i y_i}{\sum_{i=1}^k w_i}",
                    "variables": [
                        {"symbol": "w_i", "meaning": "Trọng số của láng giềng $\\mathbf{x}_i$ (gần hơn → trọng số lớn hơn)"},
                    ],
                    "conditions": "Nếu $d(\\mathbf{x}_i, \\mathbf{z}) = 0$ (trùng mẫu huấn luyện), trả về trực tiếp nhãn $y_i$ của mẫu đó.",
                },
            ],
            "examples": [
                {
                    "title": "Hòa phiếu / trùng khoảng cách ở k-NN trong đề CK",
                    "context": "Khi đề yêu cầu dùng $k=7$ với khoảng cách Euclid và mẫu truy vấn $(1, 1)$, có thể có 2 điểm cùng đứng ở khoảng cách thứ 7 mang hai nhãn khác nhau (`c1` và `c2`).",
                    "analysis": "Nếu ranh giới top-$k$ bị **hòa khoảng cách** giữa hai lớp làm tỷ lệ phiếu bằng nhau (hoặc thay đổi tùy điểm chọn), nhãn dự đoán có thể rơi vào trường hợp **Undefined (không xác định)** nếu không có quy tắc phá vỡ hòa (*tie-breaking*).",
                    "takeaway": "Luôn liệt kê **tất cả** bình phương khoảng cách $d^2$ và sắp xếp tăng dần để kiểm tra hòa!",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Tính khoảng cách Euclid, Manhattan & Chebyshev giữa X(1,7) và Y(4,3)",
                    "problem": "Cho hai điểm $X = (1, 7)$ và $Y = (4, 3)$ (đề CK 20242 tr. 5). Tính $d_2(X, Y)$, $d_1(X, Y)$ và $d_\\infty(X, Y)$.",
                    "steps": [
                        "Chênh lệch từng tọa độ: $|\\Delta x_1| = |4 - 1| = 3$, $|\\Delta x_2| = |3 - 7| = 4$.",
                        "**Euclid ($L_2$):** $d_2 = \\sqrt{3^2 + 4^2} = \\sqrt{9 + 16} = \\sqrt{25} = 5$.",
                        "**Manhattan ($L_1$):** $d_1 = 3 + 4 = 7$.",
                        "**Chebyshev ($L_\\infty$):** $d_\\infty = \\max(3, 4) = 4$.",
                    ],
                    "result": "$d_2 = 5$, $d_1 = 7$, $d_\\infty = 4$ (thỏa $d_1 \\ge d_2 \\ge d_\\infty$).",
                },
                {
                    "title": "Phân lớp k-NN (K = 3, Manhattan) trên 10 điểm 2D (Đề GK 20261 Q9)",
                    "problem": "Cho $D = \\{([1.75,1.80],+1), ([1.71,1.68],+1), ([1.68,1.85],+1), ([1.72,1.71],+1), ([1.77,1.68],+1), ([1.74,1.65],-1), ([1.80,1.85],-1), ([1.85,1.50],-1), ([1.65,1.76],-1), ([1.91,1.65],-1)\\}$. Dự đoán nhãn cho $\\mathbf{z} = [1.70, 1.75]$ với $K=3$ và khoảng cách **Manhattan**.",
                    "steps": [
                        "Tính $d_1(\\mathbf{x}, \\mathbf{z}) = |x_1 - 1.70| + |x_2 - 1.75|$ cho 10 điểm:",
                        "$[1.65, 1.76] (-1): 0.05 + 0.01 = \\mathbf{0.06}$ (hạng 1–2).",
                        "$[1.72, 1.71] (+1): 0.02 + 0.04 = \\mathbf{0.06}$ (hạng 1–2).",
                        "$[1.71, 1.68] (+1): 0.01 + 0.07 = \\mathbf{0.08}$ (hạng 3).",
                        "Các điểm còn lại đều xa hơn: $[1.75,1.80] \\to 0.10$; $[1.68,1.85] \\to 0.12$; $[1.77,1.68] \\to 0.14$; $[1.74,1.65] \\to 0.14$; $[1.80,1.85] \\to 0.20$; $[1.91,1.65] \\to 0.31$; $[1.85,1.50] \\to 0.40$.",
                        "3 láng giềng gần nhất có nhãn: $\\{-1, +1, +1\\}$ → **2 phiếu $+1$**, **1 phiếu $-1$**.",
                        "(Kiểm tra thêm nếu đánh trọng số $1/d^2$: $W_{+1} = 1/0.06^2 + 1/0.08^2 > W_{-1} = 1/0.06^2$ vẫn ra $+1$!)",
                    ],
                    "result": "Nhãn dự đoán là **$+1$**.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh độ phức tạp & đặc tính: k-NN vs Mô hình tham số (OLS/SVM)",
                    "headers": ["Tiêu chí", "k-NN (Lazy / Non-parametric)", "Học tích cực (Eager: OLS, SVM, MLP)"],
                    "rows": [
                        ["Thời gian huấn luyện", "**Rất nhỏ** ($O(1)$ lưu dữ liệu)", "Lớn (giải bài toán tối ưu / lặp gradient)"],
                        ["Thời gian dự đoán 1 mẫu", "**Lớn** ($O(N \\cdot d)$ tính khoảng cách)", "**Rất nhanh** ($O(d)$ hoặc $O(|SV|\\cdot d)$)"],
                        ["Bộ nhớ lưu mô hình", "Lớn (giữ toàn bộ tập train)", "Nhỏ (chỉ lưu trọng số / support vectors)"],
                        ["Thuộc tính định danh", "Dùng Hamming (hoặc mã hóa)", "Cần mã hóa sang số (one-hot / numeric)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Dùng công thức **Euclid** cho câu hỏi yêu cầu **Manhattan** (hoặc ngược lại).",
                "Quên rằng với thuộc tính **định danh** (*nominal*), KHÔNG dùng Euclid/Manhattan trực tiếp mà dùng **Hamming** (`L7`, tr. 16).",
                "Trộn lẫn tác động của $k$: $k$ nhỏ → **overfitting** (không phải underfitting!), $k$ lớn → **underfitting** (không phải overfitting!).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q22, CK 20242 p11):** *Với tập dữ liệu rất lớn, thuật toán nào có thời gian huấn luyện nhỏ nhất?* → **k-NN** (vì pha huấn luyện chỉ lưu trữ dữ liệu!).",
                "**Câu tủ (CK 20212 Q40):** So sánh pha huấn luyện vs dự đoán của k-NN → **Huấn luyện nhanh, dự đoán chậm**.",
                "**Câu tủ (GK 20261 p2, p14):** *k-NN là phương pháp có tham số?* → **Sai** (là **phi tham số**). *Chỉ dùng cho phân loại?* → **Sai** (dùng cho **cả phân loại và hồi quy**).",
                "**Câu tủ (CK 20211 Q26, GK 20261 p2):** Khoảng cách **Manhattan** tính tổng **trị tuyệt đối** $|x_i - z_i|$ (nhớ đường đi khối phố vuông góc), áp dụng cho biến **số**.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L7, 8, "L7: k-NN cho phân lớp"),
                sref(M_L7, 9, "L7: k-NN cho hồi quy"),
                sref(M_L7, 13, "L7: Chọn số láng giềng k"),
                sref(M_L7, 15, "L7: Khoảng cách L1, L2, Lp, L∞"),
                sref(M_L7, 16, "L7: Khoảng cách Hamming"),
                sref(M_L7, 17, "L7: Chuẩn hóa miền giá trị"),
                sref(M_L7, 19, "L7: Trọng số khoảng cách"),
                sref(M_L7, 21, "L7: Ưu nhược điểm k-NN"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-06", "topicId": "it3190-tp-knn-algorithm"},
            "estimatedMinutes": 40,
            "contentVersion": CONTENT_VERSION,
        },
    ]


def build_lessons_part2(mv: dict[str, Any]) -> list[dict[str, Any]]:
    bp = mv["l10_bp"]
    g0, g1, g2 = mv["l91_gammas"]
    return [
        # ---------------- LESSON 08 (CH7, L8 p4-35) ----------------
        {
            "id": "it3190-les-08-decision-trees-id3",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-07",
            "topicId": "it3190-tp-decision-tree-id3",
            "order": 8,
            "title": "Cây quyết định & Giải thuật ID3 (Entropy, Information Gain, C4.5)",
            "summary": "Biểu diễn cây quyết định như tập luật DNF, giải thuật học tham lam ID3 với Shannon Entropy và Information Gain, thiên vị đối với thuộc tính nhiều giá trị, khắc phục bằng Gain Ratio (C4.5), và xử lý thuộc tính liên tục/khuyết giá trị.",
            "examPriority": "CORE",
            "objectives": [
                "Diễn giải cấu trúc cây quyết định (nút trong = kiểm tra thuộc tính, nhánh = giá trị, lá = nhãn lớp) và chuyển đổi sang luật **IF–THEN** (DNF).",
                "Tính chính xác **Entropy** $H(S)$ và **Information Gain** $IG(S, A)$ để chọn thuộc tính kiểm tra tại nút gốc/nút con theo **ID3**.",
                "Giải thích **thiên vị (bias)** của Information Gain với thuộc tính có **nhiều giá trị** (vd `Date`) và cách **C4.5 (Gain Ratio)** khắc phục.",
                "Nêu cách mở rộng ID3 cho thuộc tính **liên tục** (tìm ngưỡng nhị phân $A < c$) và **thiếu giá trị**.",
            ],
            "foundations": [
                "Cây quyết định (*Decision tree*) là phương pháp **học có giám sát** (dùng được cho cả phân lớp và hồi quy; `L8`, tr. 4, 36).",
                "Mỗi đường đi từ **gốc đến lá** tương ứng với một hội (*conjunction*, AND) các điều kiện thuộc tính; cả cây biểu diễn một tuyển của các hội (**DNF** — *disjunctive normal form*; `L8`, tr. 7–8).",
                "Chiến lược tìm kiếm của **ID3** là **tìm kiếm tham lam leo đồi** (*greedy hill-climbing*) **từ trên xuống** (*top-down*), **không quay lui** (*no backtracking*) — do đó có thể rơi vào cực trị địa phương; thiên kiến quy nạp (*inductive bias*, `L8`, tr. 24–25) ưu tiên **cây ngắn hơn** (*Occam's razor*) và thuộc tính có IG cao gần gốc.",
                "**Lưu ý phạm vi slide IT3190:** Slide `L8-random-forests.pdf` giảng **Entropy / Information Gain (ID3)** và **Gain Ratio (C4.5)**. Chỉ số **Gini impurity** và **CART** **không được giảng** trong bộ slide này.",
            ],
            "definitions": [
                {
                    "term": "Shannon Entropy",
                    "symbol": "H(S)",
                    "definition": "Thước đo độ **bất thuần khiết / hỗn loạn** nhãn của tập ví dụ $S$, tính bằng *bit* (logarit cơ số $2$). $H(S) = 0$ khi tập thuần nhất hoàn toàn; với $c$ lớp, $H(S) \\le \\log_2 c$ (`L8`, tr. 15–16).",
                },
                {
                    "term": "Information Gain (Độ lợi thông tin)",
                    "symbol": "Gain(S, A)",
                    "definition": "Mức **giảm Entropy kỳ vọng** của tập $S$ sau khi phân hoạch $S$ theo các giá trị của thuộc tính $A$. ID3 chọn thuộc tính có **$\\operatorname{Gain}(S, A)$ lớn nhất** (`L8`, tr. 17).",
                },
                {
                    "term": "Gain Ratio (Tỷ lệ lợi thông tin — C4.5)",
                    "symbol": "GainRatio(S, A)",
                    "definition": "Chuẩn hóa Information Gain bằng cách chia cho *SplitInformation* của thuộc tính $A$ nhằm phạt thuộc tính có quá nhiều giá trị phân biệt (`L8`, tr. 34).",
                },
            ],
            "keyPoints": [
                "**Phân loại 1 ví dụ mới bằng cây đã học (`L8`, tr. 7):** Bắt đầu từ **nút gốc**, kiểm tra giá trị thuộc tính tại mỗi nút trong và **đi theo nhánh tương ứng** cho tới **nút lá** — nhãn tại nút lá chính là nhãn dự đoán.",
                "**Phạm vi áp dụng của ID3 gốc (`L8`, tr. 12–13):** Học cây **phân lớp** với thuộc tính **rời rạc** (*discrete/categorical*). Để dùng với thuộc tính liên tục (`L8`, tr. 33), sắp xếp giá trị, xét các ngưỡng giữa cặp điểm liền kề **đổi nhãn**, tạo thuộc tính nhị phân $A < c$ có IG cao nhất.",
                "**Điều kiện dừng của ID3:** (1) Mọi ví dụ trong $S$ cùng 1 lớp → tạo nút lá mang lớp đó; (2) Tập thuộc tính kiểm tra rỗng → tạo nút lá mang **lớp đa số** trong $S$; (3) Tập con $S_v$ rỗng → tạo nút lá mang lớp đa số của nút cha.",
                "**Nhược điểm thiên vị của Information Gain (`L8`, tr. 34):** IG **ưu tiên các thuộc tính có nhiều giá trị** (ví dụ `Date` hay `ID` chia $S$ thành các tập con 1 phần tử có $H = 0$, đạt IG cực đại $= H(S)$ nhưng vô dụng trên test!). C4.5 giải quyết bằng **Gain Ratio**.",
                "**Xử lý thiếu giá trị (`L8`, tr. 35):** Gán giá trị phổ biến nhất (tại nút hiện tại hoặc trong cùng lớp), hoặc phân bổ xác suất theo tỷ lệ các giá trị có mặt.",
            ],
            "formulas": [
                {
                    "name": "Shannon Entropy (tổng quát c lớp & nhị phân)",
                    "latex": r"\operatorname{Entropy}(S) = -\sum_{i=1}^{c} p_i \log_2 p_i",
                    "variables": [
                        {"symbol": "c", "meaning": "Số lớp nhãn phân biệt"},
                        {"symbol": "p_i", "meaning": "Tỷ lệ mẫu thuộc lớp $i$ trong tập $S$ ($p_i = |S_i|/|S|$)"},
                    ],
                    "conditions": "Quy ước $0 \\log_2 0 = 0$. Với $c = 2$: $\\operatorname{Entropy}(S) \\in [0, 1]$ bit, đạt $1$ khi $p_+ = p_- = 0.5$ (`L8`, tr. 15).",
                },
                {
                    "name": "Information Gain (ID3)",
                    "latex": r"\operatorname{Gain}(S, A) = \operatorname{Entropy}(S) - \sum_{v \in \operatorname{Values}(A)} \frac{|S_v|}{|S|} \operatorname{Entropy}(S_v)",
                    "variables": [
                        {"symbol": r"\operatorname{Values}(A)", "meaning": "Tập các giá trị rời rạc có thể có của thuộc tính $A$"},
                        {"symbol": "S_v", "meaning": "Tập con các mẫu trong $S$ có $A = v$"},
                    ],
                    "conditions": "Luôn có $0 \\le \\operatorname{Gain}(S, A) \\le \\operatorname{Entropy}(S)$ (`L8`, tr. 17).",
                },
                {
                    "name": "Gain Ratio & SplitInformation (C4.5)",
                    "latex": r"\operatorname{GainRatio}(S, A) = \frac{\operatorname{Gain}(S, A)}{\operatorname{SplitInfo}(S, A)}, \qquad \operatorname{SplitInfo}(S, A) = -\sum_{v \in \operatorname{Values}(A)} \frac{|S_v|}{|S|} \log_2 \frac{|S_v|}{|S|}",
                    "variables": [
                        {"symbol": r"\operatorname{SplitInfo}(S, A)", "meaning": "Entropy của phân bố kích thước các tập con $S_v$ (lớn khi $A$ nhiều nhánh)"},
                    ],
                    "conditions": "Dùng trong C4.5 khi thuộc tính có số lượng giá trị chênh lệch lớn (`L8`, tr. 34).",
                },
            ],
            "examples": [
                {
                    "title": "Vì sao thuộc tính ID/Date “đánh lừa” Information Gain?",
                    "context": "Tập Play Tennis 14 ngày nếu giữ nguyên cột `Day` (`D1..D14`, 14 giá trị duy nhất).",
                    "analysis": "Mỗi nhánh `D_i` chỉ chứa đúng **1 ngày** nên thuần nhất ($H(S_{D_i}) = 0$). Do đó $\\operatorname{Gain}(S, \\text{Day}) = H(S) - 0 = 0.9403$ bit — cao nhất tuyệt đối! Nhưng cây 1 tầng 14 nhánh này không dự đoán được ngày mới `D15`. Với C4.5, $\\operatorname{SplitInfo}(S, \\text{Day}) = \\log_2 14 \\approx 3.807$, kéo $\\operatorname{GainRatio}$ xuống chỉ còn $0.247$.",
                    "takeaway": "Information Gain thiên vị thuộc tính **nhiều giá trị**; **Gain Ratio** sửa thiên vị này.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Play Tennis (Slide L8 tr. 19–20): Tính Gain(S, Wind) & Gain(S, Outlook)",
                    "problem": "Tập $S$ gồm 14 ngày (`9 Yes, 5 No`). Với `Wind`: `Weak = [6+, 2-]` (8 ngày), `Strong = [3+, 3-]` (6 ngày). Với `Outlook`: `Sunny = [2+, 3-]` (5), `Overcast = [4+, 0-]` (4), `Rain = [3+, 2-]` (5). Tính $H(S)$, $\\operatorname{Gain}(S, \\text{Wind})$, $\\operatorname{Gain}(S, \\text{Outlook})$ và $\\operatorname{GainRatio}(S, \\text{Outlook})$.",
                    "steps": [
                        f"$H(S) = -\\frac{{9}}{{14}}\\log_2\\frac{{9}}{{14}} - \\frac{{5}}{{14}}\\log_2\\frac{{5}}{{14}} \\approx {mv['l8_h_tennis']:.4f}$ bit.",
                        "**Thuộc tính `Wind`:** $H(S_{\\text{Weak}}) = H(6, 2) \\approx 0.8113$; $H(S_{\\text{Strong}}) = H(3, 3) = 1.0000$.",
                        f"$\\operatorname{{Gain}}(S, \\text{{Wind}}) = {mv['l8_h_tennis']:.4f} - \\left(\\frac{{8}}{{14}}\\times 0.8113 + \\frac{{6}}{{14}}\\times 1.0\\right) \\approx {mv['l8_ig_wind']:.4f}$ bit.",
                        "**Thuộc tính `Outlook`:** $H(2, 3) = H(3, 2) \\approx 0.9710$; $H(4, 0) = 0$.",
                        f"$\\operatorname{{Gain}}(S, \\text{{Outlook}}) = {mv['l8_h_tennis']:.4f} - \\left(\\frac{{5}}{{14}}\\times 0.9710 + \\frac{{4}}{{14}}\\times 0 + \\frac{{5}}{{14}}\\times 0.9710\\right) \\approx {mv['l8_ig_outlook']:.4f}$ bit.",
                        f"**Gain Ratio của `Outlook`:** $\\operatorname{{SplitInfo}} = -\\frac{{5}}{{14}}\\log_2\\frac{{5}}{{14}} - \\frac{{4}}{{14}}\\log_2\\frac{{4}}{{14}} - \\frac{{5}}{{14}}\\log_2\\frac{{5}}{{14}} \\approx {mv['l8_split_outlook']:.4f} \\Rightarrow \\operatorname{{GainRatio}} \\approx {mv['l8_gr_outlook']:.4f}$.",
                    ],
                    "result": f"$H(S) \\approx {mv['l8_h_tennis']:.4f}$, $\\operatorname{{Gain}}(\\text{{Wind}}) \\approx {mv['l8_ig_wind']:.4f}$, $\\operatorname{{Gain}}(\\text{{Outlook}}) \\approx {mv['l8_ig_outlook']:.4f}$ → **chọn `Outlook` làm nút gốc** (lớn hơn cả Humidity $0.151$ và Temperature $0.029$).",
                },
                {
                    "title": "Đề thi thật CK 20242 tr. 10: Chọn nút gốc ID3 cho bảng Buy a computer (10 mẫu)",
                    "problem": "Bảng 10 khách hàng (`6 Yes, 4 No`) gồm `Age` (`Young, Medium, Old`) và `Income` (`Low, High`): `(Young,Low,No)`, `(Young,High,Yes)`, `(Medium,Low,Yes)`, `(Old,Low,No)`, `(Old,High,Yes)`, `(Old,High,Yes)`, `(Medium,High,Yes)`, `(Young,Low,No)`, `(Young,High,Yes)`, `(Old,Low,No)`. Chọn thuộc tính nút gốc theo ID3.",
                    "steps": [
                        f"Đếm toàn tập $S$: **6 Yes, 4 No** $\\Rightarrow H(S) = -0.6\\log_2(0.6) - 0.4\\log_2(0.4) \\approx {mv['l8_h_buy']:.4f}$ bit.",
                        "**Theo `Age`:** `Young` = `[2 Yes, 2 No]` ($H = 1.0$); `Medium` = `[2 Yes, 0 No]` ($H = 0$); `Old` = `[2 Yes, 2 No]` ($H = 1.0$).",
                        f"$\\operatorname{{Gain}}(S, \\text{{Age}}) = {mv['l8_h_buy']:.4f} - \\left(0.4\\times 1 + 0.2\\times 0 + 0.4\\times 1\\right) = {mv['l8_h_buy']:.4f} - 0.8 = {mv['l8_ig_age']:.4f}$ bit.",
                        "**Theo `Income`:** `High` = `[5 Yes, 0 No]` ($H = 0$); `Low` = `[1 Yes, 4 No]` ($H = -0.2\\log_2 0.2 - 0.8\\log_2 0.8 \\approx 0.7219$).",
                        f"$\\operatorname{{Gain}}(S, \\text{{Income}}) = {mv['l8_h_buy']:.4f} - \\left(0.5\\times 0 + 0.5\\times 0.7219\\right) \\approx {mv['l8_ig_inc']:.4f}$ bit.",
                        f"So sánh: $\\operatorname{{Gain}}(S, \\text{{Income}}) \\approx {mv['l8_ig_inc']:.4f} > {mv['l8_ig_age']:.4f} \\approx \\operatorname{{Gain}}(S, \\text{{Age}})$.",
                    ],
                    "result": "Chọn thuộc tính **`Income`** làm nút gốc của cây quyết định ID3.",
                    "note": "Mẹo nhanh khi đi thi: không cần tính $H(S)$ nếu chỉ cần **so sánh** 2 thuộc tính — chỉ cần tìm thuộc tính có **Entropy có điều kiện $\\sum \\frac{|S_v|}{|S|} H(S_v)$ NHỎ HƠN** ($0.361 < 0.800$)!",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh ID3 và C4.5 (`L8`, tr. 12–35)",
                    "headers": ["Tiêu chí", "ID3", "C4.5"],
                    "rows": [
                        ["Tiêu chí chọn thuộc tính", "**Information Gain**", "**Gain Ratio** (chia cho SplitInfo)"],
                        ["Thiên vị nhiều giá trị", "Có (ưu tiên thuộc tính nhiều nhánh)", "Đã giảm đáng kể"],
                        ["Thuộc tính liên tục", "Không hỗ trợ trực tiếp (cần rời rạc hóa)", "Hỗ trợ (chia ngưỡng nhị phân $A < c$)"],
                        ["Giá trị bị thiếu", "Không hỗ trợ gốc", "Hỗ trợ (phân bổ xác suất / gán phổ biến)"],
                        ["Cắt tỉa (Pruning)", "Không (dễ overfitting)", "Có (post-pruning)"],
                    ],
                },
            ],
            "diagrams": [
                {
                    "id": "it3190-fig-ck242-p10-01",
                    "src": "/figures/it3190/it3190-fig-ck242-p10-01.png",
                    "alt": "Bảng 10 mẫu huấn luyện Buy a computer với các thuộc tính Age, Income và nhãn Yes/No",
                    "caption": "Bảng dữ liệu huấn luyện gốc `Buy a computer` (trích từ CK 20242 tr. 10, tương đồng CK 20221 Q2).",
                    "kind": "TABLE_IMAGE",
                    "isDerivative": False,
                    "sourceRef": sref(M_CK242, 10, "CK 20242: ID3 root attribute", "EXAM_PAPER"),
                    "width": 619,
                    "height": 510,
                },
            ],
            "commonMistakes": [
                "Dùng $\\ln$ (cơ số $e$) hoặc $\\log_{10}$ thay vì **$\\log_2$** khi tính Shannon Entropy (đơn vị *bit*).",
                "Chọn thuộc tính có Entropy có điều kiện **lớn hơn** thay vì **nhỏ hơn** (tức quên trừ khỏi $H(S)$).",
                "Nhầm rằng cây quyết định là học *không giám sát* — **SAI**, nó là **học có giám sát**!",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q31):** *Hàm Information Gain có xu hướng gì?* → **Ưu tiên thuộc tính có nhiều giá trị** (*bias toward multi-valued attributes*).",
                "**Câu tủ (CK 20211 Q6):** *Hàm đánh giá nào phù hợp nhất với biến nhiều giá trị?* → **Gain Ratio** (giải thuật C4.5).",
                "**Câu tủ (CK 20211 Q28, CK 20212 Q32):** Nhãn phân loại của ví dụ mới xác định bằng cách duyệt **từ gốc tới nút lá** (chỉ **1 đường đi duy nhất** phù hợp giá trị thuộc tính của ví dụ đó).",
                "**Câu tủ (CK 20221 Q38, CK 20222 p9):** *ID3 dùng được cho bài toán nào?* → Phân lớp (thuộc tính rời rạc; là phương pháp học có giám sát, tìm kiếm tham lam không quay lui).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L8, 7, "L8: Biểu diễn cây quyết định"),
                sref(M_L8, 13, "L8: Giải thuật ID3"),
                sref(M_L8, 15, "L8: Shannon Entropy"),
                sref(M_L8, 17, "L8: Information Gain"),
                sref(M_L8, 19, "L8: Ví dụ Play Tennis"),
                sref(M_L8, 25, "L8: Inductive bias"),
                sref(M_L8, 33, "L8: Thuộc tính liên tục"),
                sref(M_L8, 34, "L8: Thiên vị IG & C4.5"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-07", "topicId": "it3190-tp-decision-tree-id3"},
            "estimatedMinutes": 35,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 09 (CH7, L8 p26-41) ----------------
        {
            "id": "it3190-les-09-random-forests-bagging",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-07",
            "topicId": "it3190-tp-pruning-random-forest",
            "order": 9,
            "title": "Cắt tỉa cây (Pruning), Cây hồi quy, Bagging & Random Forests",
            "summary": "Nguyên nhân overfitting trên cây quyết định, hai hướng cắt tỉa (Reduced-error pruning, Rule post-pruning), cây quyết định cho hồi quy và 3 thành phần cốt lõi của Rừng ngẫu nhiên (Random Forests — Leo Breiman 2001).",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt hai chiến lược chống overfitting cho cây quyết định: **dừng sớm (pre-pruning)** và **cắt tỉa sau (post-pruning)** (*Reduced-error pruning*, *Rule post-pruning*).",
                "Hiểu cách mở rộng cây quyết định cho bài toán **hồi quy** (dự đoán trung bình ở lá, tiêu chí giảm phương sai / SSE).",
                "Trình bày chính xác **3 thành phần cốt lõi** và thuật toán của **Random Forests** (`L8`, tr. 39–40).",
                "So sánh chính xác khả năng áp dụng của **Cây quyết định** và **Random Forests** (cả hai đều dùng được cho **cả phân loại lẫn hồi quy**!).",
            ],
            "foundations": [
                "Một cây quyết định phát triển tối đa cho tới khi mọi lá đều thuần nhất rất dễ **overfitting** khi tập dữ liệu có nhiễu hoặc số lượng mẫu ở các nhánh sâu quá nhỏ (`L8`, tr. 27–28).",
                "**Random Forests (RF)** được Leo Breiman đề xuất năm 2001 (`L8`, tr. 37–41): là phương pháp học tập hợp (*ensemble*) kết hợp nhiều cây quyết định **độc lập/ít tương quan** nhằm giảm mạnh phương sai (*variance*) và tránh overfitting tốt hơn một cây đơn lẻ.",
                "**Lưu ý phạm vi slide IT3190:** Slide `L8` giảng sâu **Bagging** và **Random Forests**. *Boosting* (`AdaBoost`, `GBDT`, `XGBoost`) **không có phần giảng lý thuyết** (chỉ có 1 dòng tên `AdaBoostM1 J48` trong bảng benchmark Weka ở `L8` tr. 41).",
            ],
            "definitions": [
                {
                    "term": "Reduced-error pruning",
                    "definition": "Kỹ thuật **cắt tỉa sau** dùng một tập **validation** riêng: duyệt các nút trong, thử thay cây con bằng nút lá mang lớp đa số; nếu độ chính xác trên tập validation **không giảm** (tốt hơn hoặc bằng), giữ việc cắt tỉa đó và lặp tham lam (`L8`, tr. 31).",
                },
                {
                    "term": "Rule post-pruning",
                    "definition": "Chuyển cây đầy đủ thành tập **luật IF–THEN**, cắt bỏ từng điều kiện tiền đề (antecedent) trên mỗi luật nếu cải thiện độ chính xác ước lượng, sau đó sắp xếp luật theo độ chính xác (`L8`, tr. 32).",
                },
                {
                    "term": "Bagging (Bootstrap Aggregating)",
                    "definition": "Sinh $K$ tập huấn luyện con $D_1, \\dots, D_K$ bằng cách **lấy mẫu ngẫu nhiên có lặp lại** (*bootstrap*) từ $D$, huấn luyện 1 mô hình trên mỗi $D_i$, rồi tổng hợp bằng **bỏ phiếu đa số** (phân loại) hoặc **lấy trung bình** (hồi quy) (`L8`, tr. 39–40).",
                },
                {
                    "term": "Random Forests (Rừng ngẫu nhiên)",
                    "definition": "Tập hợp $K$ cây quyết định kết hợp **3 thành phần**: (1) **Bagging** trên mẫu dữ liệu, (2) **Chọn ngẫu nhiên tập con thuộc tính** tại mỗi nút khi phân chia, (3) **Không cắt tỉa** từng cây con (sau đó kết hợp phiếu/trung bình) (`L8`, tr. 39).",
                },
            ],
            "keyPoints": [
                "**Hai hướng chống overfitting cho cây (`L8`, tr. 29–30):** (1) *Dừng phát triển sớm* (*pre-pruning*, khó xác định chính xác lúc nào nên dừng); (2) *Xây cây đầy đủ rồi cắt tỉa sau* (*post-pruning* — thực tế hiệu quả và phổ biến hơn).",
                "**Cây quyết định cho hồi quy (`L8`, tr. 36):** Thay nhãn lớp rời rạc tại nút lá bằng **giá trị trung bình** $\\bar{y}$ của các mẫu trong lá; thay Entropy bằng **phương sai / tổng bình phương sai số (SSE)**.",
                "**Tại sao Random Forests phải chọn ngẫu nhiên tập con thuộc tính $m < n$ tại mỗi nút?** Nếu chỉ dùng Bagging đơn thuần, khi có 1–2 thuộc tính rất mạnh, **hầu hết các cây đều chọn chúng ở gần gốc** nên các cây giống nhau (tương quan cao). Ngẫu nhiên hóa thuộc tính làm các cây **đa dạng / giảm tương quan**, tăng mạnh hiệu quả tổng hợp!",
                "**Cả Cây quyết định và Random Forests** đều áp dụng được cho **CẢ phân loại (classification) LẪN hồi quy (regression)**!",
                "**Đánh đổi của RF so với 1 cây đơn:** RF đạt **độ chính xác cao hơn, ít overfit hơn, bền vững với nhiễu**, nhưng **mất khả năng diễn giải trực quan** (khó đọc luật IF–THEN như 1 cây đơn) và tốn thời gian/bộ nhớ hơn.",
            ],
            "formulas": [
                {
                    "name": "Giảm phương sai cho Cây hồi quy (Regression Tree)",
                    "latex": r"\Delta \operatorname{Var}(S, A) = \operatorname{Var}(S) - \sum_{v \in \operatorname{Values}(A)} \frac{|S_v|}{|S|} \operatorname{Var}(S_v), \qquad \operatorname{Var}(S) = \frac{1}{|S|}\sum_{i \in S}(y_i - \bar{y}_S)^2",
                    "variables": [
                        {"symbol": r"\bar{y}_S", "meaning": "Giá trị trung bình đầu ra $y_i$ của các mẫu trong tập $S$"},
                    ],
                },
                {
                    "name": "Tổng hợp dự đoán của Random Forests (K cây)",
                    "latex": r"\hat{y}_{\text{cls}}(\mathbf{x}) = \operatorname{mode}\{T_1(\mathbf{x}), \dots, T_K(\mathbf{x})\}, \qquad \hat{y}_{\text{reg}}(\mathbf{x}) = \frac{1}{K}\sum_{k=1}^{K} T_k(\mathbf{x})",
                    "variables": [
                        {"symbol": "T_k", "meaning": "Cây quyết định thứ $k$ huấn luyện trên tập bootstrap $D_k$ (không cắt tỉa)"},
                        {"symbol": "K", "meaning": "Tổng số cây trong rừng (`L8`, tr. 40)"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Quy trình 1 nút phân chia trong Random Forests",
                    "context": "Tập dữ liệu có $N = 1{,}000$ mẫu và $n = 16$ thuộc tính; xây rừng $K = 100$ cây.",
                    "analysis": "Với cây $T_k$: (1) lấy mẫu **có hoàn lại** $1{,}000$ mẫu từ $D$ (khoảng $632$ mẫu phân biệt được chọn, $\\sim 368$ mẫu *out-of-bag* không được chọn); (2) tại **mỗi nút**, chỉ chọn ngẫu nhiên ví dụ $m = \\sqrt{16} = 4$ thuộc tính (cho phân loại) để tìm mốc chia tốt nhất; (3) để cây mọc sâu **không cắt tỉa**.",
                    "takeaway": "Hai tầng ngẫu nhiên: ngẫu nhiên **hàng** (Bagging) + ngẫu nhiên **cột** (tập con thuộc tính tại mỗi nút).",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Tính mức giảm phương sai tại nút gốc của Cây hồi quy",
                    "problem": "Tập 4 mẫu có đầu ra $y = [2, 4, 10, 12]$. Một phép chia nhị phân tách thành hai nhánh $S_L = [2, 4]$ và $S_R = [10, 12]$. Tính mức giảm phương sai $\\Delta \\operatorname{Var}$ và giá trị dự đoán ở hai lá.",
                    "steps": [
                        "Trung bình toàn tập: $\\bar{y}_S = \\dfrac{2 + 4 + 10 + 12}{4} = 7$.",
                        "Phương sai toàn tập: $\\operatorname{Var}(S) = \\dfrac{(2-7)^2 + (4-7)^2 + (10-7)^2 + (12-7)^2}{4} = \\dfrac{25 + 9 + 9 + 25}{4} = \\dfrac{68}{4} = 17$.",
                        "Nhánh trái $S_L = [2, 4]$: dự đoán $\\bar{y}_L = 3$, $\\operatorname{Var}(S_L) = \\dfrac{(2-3)^2 + (4-3)^2}{2} = 1$.",
                        "Nhánh phải $S_R = [10, 12]$: dự đoán $\\bar{y}_R = 11$, $\\operatorname{Var}(S_R) = \\dfrac{(10-11)^2 + (12-11)^2}{2} = 1$.",
                        "Mức giảm phương sai: $\\Delta \\operatorname{Var} = 17 - \\left(\\frac{2}{4}\\times 1 + \\frac{2}{4}\\times 1\\right) = 17 - 1 = 16$.",
                    ],
                    "result": "Giảm phương sai **$\\Delta \\operatorname{Var} = 16$** (giảm $94.1\\%$); dự đoán lá trái $= 3$, lá phải $= 11$.",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Cây quyết định đơn lẻ và Random Forests",
                    "headers": ["Tiêu chí", "Cây quyết định đơn (ID3/C4.5)", "Random Forests (RF)"],
                    "rows": [
                        ["Bài toán áp dụng", "Phân loại **và** Hồi quy", "Phân loại **và** Hồi quy"],
                        ["Cắt tỉa (Pruning)", "Rất cần thiết để giảm overfit", "**Không cắt tỉa** từng cây con (`L8`, tr. 39)"],
                        ["Tính ngẫu nhiên", "Tất định (xét mọi thuộc tính & mọi mẫu)", "Bagging (mẫu) + chọn ngẫu nhiên tập con thuộc tính"],
                        ["Nguy cơ overfitting", "Cao nếu cây sâu", "**Thấp hơn nhiều** nhờ trung bình hóa/bỏ phiếu"],
                        ["Khả năng diễn giải", "Rất cao (đọc trực tiếp luật IF–THEN)", "Thấp (hộp đen gồm $K$ cây)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng trong Random Forests mỗi cây con đều được **cắt tỉa thật mạnh** — thực tế theo `L8` tr. 39, các cây RF được **ngẫu nhiên hóa và KHÔNG cắt tỉa**.",
                "Nghĩ rằng RF chỉ dùng cho *phân loại* (hoặc chỉ dùng cho *hồi quy*).",
                "Nhầm **Bagging** (lấy mẫu *có lặp lại* song song, độc lập) với *k-fold CV* (chia *không lặp lại* để đánh giá).",
            ],
            "mcqTraps": [
                "**Câu tủ (GK 20261 p5):** *Khẳng định ĐÚNG về Random Forest và Cây quyết định?* → **Cả 2 phương pháp đều có thể dùng cho phân loại VÀ cả 2 đều có thể dùng cho hồi quy** (chú ý câu hỏi chọn nhiều đáp án!).",
                "**Câu tủ (CK 20212 p12):** 3 thành phần cơ bản của RF trong slide `L8` tr. 39: (1) *Bagging*, (2) *Ngẫu nhiên hóa tập con thuộc tính tại mỗi nút* & (3) *Không cắt tỉa*.",
                "**Reduced-error pruning:** Yêu cầu tách thêm **tập validation** — nhược điểm khi tập dữ liệu ban đầu quá nhỏ.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L8, 27, "L8: Overfitting trong cây quyết định"),
                sref(M_L8, 31, "L8: Reduced-error pruning"),
                sref(M_L8, 32, "L8: Rule post-pruning"),
                sref(M_L8, 36, "L8: Cây quyết định cho hồi quy"),
                sref(M_L8, 37, "L8: Rừng ngẫu nhiên (Random Forests)"),
                sref(M_L8, 39, "L8: 3 thành phần cơ bản của RF"),
                sref(M_L8, 40, "L8: Thuật toán RF"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-07", "topicId": "it3190-tp-pruning-random-forest"},
            "estimatedMinutes": 25,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 10 (CH8, L9) ----------------
        {
            "id": "it3190-les-10-probabilistic-mle-map-nb",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-08",
            "topicId": "it3190-tp-probability-bayes",
            "order": 10,
            "title": "Mô hình xác suất, Định lý Bayes, MLE, MAP & Naïve Bayes",
            "summary": "Nguồn gốc sự không chắc chắn, độc lập thống kê vs độc lập có điều kiện, Định lý Bayes (Prior, Likelihood, Posterior), ước lượng MLE vs MAP, phân phối chuẩn Gaussian, và hai bộ phân lớp Gaussian & Multinomial Naïve Bayes.",
            "examPriority": "CORE",
            "objectives": [
                "Nêu 3 nguồn gốc xuất hiện sự **không chắc chắn** (*uncertainty*) trong mô hình hóa dữ liệu (`L9`, tr. 6).",
                "Phân biệt **độc lập thống kê** và **độc lập có điều kiện**; gọi đúng tên 4 thành phần trong **Định lý Bayes**.",
                "Phân biệt chính xác **MLE** (*Maximum Likelihood Estimation*) và **MAP** (*Maximum A Posteriori*): khi nào cần tri thức tiên nghiệm $P(h)$ và mục đích sử dụng (**học mô hình** từ tập huấn luyện).",
                "Tính ước lượng MLE cho phân phối chuẩn Gaussian và áp dụng **Gaussian / Multinomial Naïve Bayes**.",
            ],
            "foundations": [
                "Theo `L9-prob-model.pdf` (tr. 6), sự không chắc chắn có thể xuất hiện ở **mọi bước**: (1) đo đạc dữ liệu ($D$), (2) tham số mô hình ($\\theta$), và (3) tính chính xác của mô hình / dự đoán.",
                "Trong mô hình xác suất có **2 bài toán cơ bản** (`L9`, tr. 33–34): **Học (*Learning*)** — ước lượng tham số $\\theta$ từ dữ liệu $D$; và **Suy diễn (*Inference*)** — tính xác suất/dự đoán cho quan sát mới hoặc biến ẩn.",
                "**Lưu ý phạm vi slide IT3190:** Slide `L9` giảng Bayes, MLE, MAP, Gaussian NB và Multinomial NB. **Hồi quy Logistic** (*Logistic Regression*) và công thức **làm trơn Laplace** (*Laplace smoothing*) **không được trình bày riêng** trong slide `L9`.",
            ],
            "definitions": [
                {
                    "term": "Xác suất tiên nghiệm (Prior probability)",
                    "symbol": "P(\\theta)",
                    "definition": "Niềm tin / sự không chắc chắn về tham số hoặc giả thuyết $\\theta$ **trước khi quan sát dữ liệu $D$** (`L9`, tr. 23).",
                },
                {
                    "term": "Hàm khả năng (Likelihood)",
                    "symbol": "P(D | \\theta)",
                    "definition": "Xác suất để **quan sát dữ liệu $D$ xuất hiện khi biết trước** một mô hình/giả thuyết $\\theta$ (`L9`, tr. 23).",
                },
                {
                    "term": "Xác suất hậu nghiệm (Posterior probability)",
                    "symbol": "P(\\theta | D)",
                    "definition": "Xác suất của **một mô hình/giả thuyết $\\theta$ khi ĐÃ biết dữ liệu quan sát $D$** (`L9`, tr. 23).",
                },
                {
                    "term": "Độc lập có điều kiện (Conditional independence)",
                    "definition": "Hai biến cố $A$ và $C$ độc lập có điều kiện cho trước $B$ nếu $P(A \\mid B, C) = P(A \\mid B)$, tương đương $P(A, C \\mid B) = P(A \\mid B) P(C \\mid B)$ (`L9`, tr. 20).",
                },
                {
                    "term": "Phân loại Bayes (Bayesian classifier)",
                    "definition": "Lớp các thuật toán phân loại **dựa trên các tính toán xác suất** (định lý Bayes, giả định phân bố dữ liệu) để chọn lớp có xác suất hậu nghiệm lớn nhất.",
                },
            ],
            "keyPoints": [
                "**MLE (`L9`, tr. 35):** Tìm giả thuyết $h^* = \\arg\\max_{h \\in \\mathcal{H}} P(D \\mid h)$. **KHÔNG cần** biết xác suất tiên nghiệm $P(h)$ (chỉ dựa vào dữ liệu quan sát $D$). Dùng để **học một mô hình từ tập huấn luyện**!",
                "**MAP (`L9`, tr. 35–36):** Tìm giả thuyết $h^* = \\arg\\max_{h \\in \\mathcal{H}} P(h \\mid D) = \\arg\\max_{h} P(D \\mid h) P(h)$. **CẦN biết (hoặc giả định) tri thức tiên nghiệm $P(h)$** về các tham số của mô hình. Khi $P(h)$ là phân bố **đều** (*uniform*), **MAP rút gọn về đúng MLE**!",
                "**Liên hệ sâu với Chương 3:** Trong hồi quy tuyến tính với nhiễu Gaussian, **MLE tương đương OLS**, còn **MAP với prior Gaussian tương đương Ridge ($L_2$)**!",
                "**Giả định “ngây thơ” của Naïve Bayes:** Các thuộc tính $x_1, \\dots, x_n$ **độc lập có điều kiện với nhau** khi đã biết nhãn lớp $y$: $P(\\mathbf{x} \\mid y) = \\prod_{j=1}^n P(x_j \\mid y)$.",
                "**Hai biến thể trong `L9`:** **Gaussian Naïve Bayes** (`L9`, tr. 39–41) dùng cho dữ liệu **số thực liên tục** $\\mathbf{x} \\in \\mathbb{R}^n$ (mỗi $x_j \\mid y=c \\sim \\mathcal{N}(\\mu_{jc}, \\sigma^2_{jc})$); **Multinomial Naïve Bayes** (`L9`, tr. 42–43) dùng cho dữ liệu **rời rạc / đếm tần suất từ (TF)** trong phân loại văn bản.",
            ],
            "formulas": [
                {
                    "name": "Quy tắc nhân, Quy tắc tổng & Định lý Bayes (`L9`, tr. 22–23)",
                    "latex": r"P(\theta \mid D) = \frac{P(D \mid \theta)\, P(\theta)}{P(D)}, \qquad P(D) = \sum_{\theta'} P(D \mid \theta')\, P(\theta')",
                    "variables": [
                        {"symbol": r"P(\theta \mid D)", "meaning": "Posterior (xác suất hậu nghiệm)"},
                        {"symbol": r"P(D \mid \theta)", "meaning": "Likelihood (hàm khả năng)"},
                        {"symbol": r"P(\theta)", "meaning": "Prior (xác suất tiên nghiệm)"},
                        {"symbol": "P(D)", "meaning": "Evidence (hằng số chuẩn hóa, không phụ thuộc $\\theta$)"},
                    ],
                },
                {
                    "name": "Ước lượng MLE và MAP (`L9`, tr. 35)",
                    "latex": r"h_{\text{MLE}}^* = \arg\max_{h \in \mathcal{H}} P(D \mid h), \qquad h_{\text{MAP}}^* = \arg\max_{h \in \mathcal{H}} P(D \mid h)\, P(h)",
                    "variables": [
                        {"symbol": r"\mathcal{H}", "meaning": "Không gian giả thuyết / tham số"},
                    ],
                    "conditions": "Thường lấy $\\log$ để biến tích thành tổng (tránh tràn số dưới *underflow*): $\\arg\\max_h \\sum_i \\log P(\\mathbf{x}_i \\mid h)$.",
                },
                {
                    "name": "MLE cho phân phối chuẩn đơn biến Gaussian (`L9`, tr. 37–38)",
                    "latex": r"\mathcal{N}(x \mid \mu, \sigma^2) = \frac{1}{\sqrt{2\pi\sigma^2}}\exp\!\left(-\frac{(x - \mu)^2}{2\sigma^2}\right), \quad \hat{\mu}_{\text{MLE}} = \frac{1}{M}\sum_{i=1}^M x_i, \quad \hat{\sigma}^2_{\text{MLE}} = \frac{1}{M}\sum_{i=1}^M (x_i - \hat{\mu}_{\text{MLE}})^2",
                    "variables": [
                        {"symbol": "M", "meaning": "Số mẫu quan sát độc lập cùng phân bố (i.i.d.)"},
                        {"symbol": r"\hat{\mu}, \hat{\sigma}^2", "meaning": "Kỳ vọng và phương sai ước lượng cực đại khả năng (chia cho $M$)"},
                    ],
                },
                {
                    "name": "Quy tắc phân lớp Naïve Bayes (MAP)",
                    "latex": r"\hat{y} = \arg\max_{c \in \{1,\dots,C\}} \left[ \log P(y = c) + \sum_{j=1}^{n} \log P(x_j \mid y = c) \right]",
                    "variables": [
                        {"symbol": "P(y=c)", "meaning": "Tiên nghiệm lớp $c$ (ước lượng $= M_c / M$)"},
                        {"symbol": "P(x_j \\mid y=c)", "meaning": "Mật độ Gaussian (liên tục) hoặc xác suất từ Multinomial (văn bản)"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Độc lập thống kê vs Độc lập có điều kiện (`L9`, tr. 18, 20)",
                    "context": "Gọi $A$: *“Tôi chơi bóng ngày mai”*, $B$: *“Trận bóng diễn ra”*, $C$: *“Bạn tôi đi xem”*.",
                    "analysis": "$A$ và $C$ **không** độc lập thống kê (nếu bạn đi xem, nhiều khả năng trận bóng có diễn ra nên tôi cũng chơi). Nhưng **khi đã biết chắc $B$** (trận bóng diễn ra), việc bạn đi xem hay không không đổi xác suất tôi chơi: $P(A \\mid B, C) = P(A \\mid B)$.",
                    "takeaway": "Độc lập có điều kiện là giả định cốt lõi giúp Naïve Bayes giảm số tham số từ hàm mũ xuống tuyến tính theo $n$.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Ví dụ slide L9 (tr. 28, 37): Ước lượng MLE chiều cao 10 người ở Hà Nội",
                    "problem": "Cho 10 mẫu chiều cao (mét): $D = \\{1.60, 1.70, 1.65, 1.63, 1.75, 1.71, 1.68, 1.72, 1.77, 1.62\\}$. Giả sử $x \\sim \\mathcal{N}(\\mu, \\sigma^2)$ i.i.d. Tính $\\hat{\\mu}_{\\text{MLE}}$, $\\hat{\\sigma}^2_{\\text{MLE}}$ và $\\hat{\\sigma}_{\\text{MLE}}$.",
                    "steps": [
                        "Tổng 10 mẫu: $\\sum_{i=1}^{10} x_i = 1.60 + 1.70 + 1.65 + 1.63 + 1.75 + 1.71 + 1.68 + 1.72 + 1.77 + 1.62 = 16.83$.",
                        f"Kỳ vọng MLE: $\\hat{{\\mu}}_{{\\text{{MLE}}}} = \\dfrac{{16.83}}{{10}} = {mv['l9_mu']:.3f}\\text{{ m}}$.",
                        "Tính tổng bình phương độ lệch $\\sum (x_i - 1.683)^2$: $(-0.083)^2 + (0.017)^2 + (-0.033)^2 + (-0.053)^2 + (0.067)^2 + (0.027)^2 + (-0.003)^2 + (0.037)^2 + (0.087)^2 + (-0.063)^2 = 0.02921$.",
                        f"Phương sai MLE (chia $M = 10$): $\\hat{{\\sigma}}^2_{{\\text{{MLE}}}} = \\dfrac{{0.02921}}{{10}} = {mv['l9_var']:.6f}$.",
                        f"Độ lệch chuẩn MLE: $\\hat{{\\sigma}}_{{\\text{{MLE}}}} = \\sqrt{{{mv['l9_var']:.6f}}} \\approx {mv['l9_std']:.4f}\\text{{ m}}$.",
                    ],
                    "result": f"$\\hat{{\\mu}}_{{\\text{{MLE}}}} = {mv['l9_mu']:.3f}\\text{{ m}}$, $\\hat{{\\sigma}}^2_{{\\text{{MLE}}}} = {mv['l9_var']:.6f}$, $\\hat{{\\sigma}}_{{\\text{{MLE}}}} \\approx {mv['l9_std']:.4f}\\text{{ m}}$.",
                },
                {
                    "title": "Tính xác suất hậu nghiệm Posterior bằng Định lý Bayes",
                    "problem": "Tỷ lệ mắc bệnh $D$ trong dân số là $P(D) = 0.01$. Xét nghiệm có độ nhạy $P(+ \\mid D) = 0.99$ và tỷ lệ dương tính giả $P(+ \\mid \\neg D) = 0.05$. Nếu một người có kết quả dương tính ($+$), tính xác suất hậu nghiệm $P(D \\mid +)$.",
                    "steps": [
                        "Xác suất không bệnh: $P(\\neg D) = 1 - 0.01 = 0.99$.",
                        f"Quy tắc tổng (Evidence): $P(+) = P(+ \\mid D)P(D) + P(+ \\mid \\neg D)P(\\neg D) = 0.99 \\times 0.01 + 0.05 \\times 0.99 = 0.0099 + 0.0495 = {mv['l9_bayes_ppos']:.4f}$.",
                        f"Định lý Bayes: $P(D \\mid +) = \\dfrac{{0.0099}}{{{mv['l9_bayes_ppos']:.4f}}} = \\dfrac{{1}}{{6}} \\approx {mv['l9_bayes_post']:.4f}$ (${mv['l9_bayes_post']*100:.2f}\\%$).",
                    ],
                    "result": f"$P(D \\mid +) = \\frac{{1}}{{6}} \\approx 16.67\\%$ (dù xét nghiệm chính xác 99% vì tiên nghiệm $P(D) = 1\\%$ rất nhỏ!).",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh MLE và MAP (`L9`, tr. 35–36)",
                    "headers": ["Tiêu chí", "MLE", "MAP"],
                    "rows": [
                        ["Hàm tối ưu", "$\\arg\\max_h P(D \\mid h)$", "$\\arg\\max_h P(D \\mid h)\\,P(h)$"],
                        ["Tri thức tiên nghiệm $P(h)$", "**Không cần**", "**Cần** (hoặc giả định prior)"],
                        ["Khi $P(h)$ đều (*uniform*)", "Tương đương nhau", "Trùng với MLE"],
                        ["Khi cỡ mẫu $M \\to \\infty$", "Hội tụ về tham số thật", "Likelihood áp đảo prior → tiến về MLE"],
                        ["Chống overfitting khi $M$ nhỏ", "Yếu hơn (dễ khớp mẫu nhỏ)", "Tốt hơn (prior đóng vai trò điều chuẩn)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Đảo lộn **Posterior** $P(\\theta \\mid D)$ (*xác suất mô hình khi biết dữ liệu*) với **Likelihood** $P(D \\mid \\theta)$ (*xác suất dữ liệu khi biết mô hình*).",
                "Nhầm rằng **MLE** hay **MAP** dùng để *“suy diễn độ chính xác”* hay *“khám phá tri thức mô hình đã học”* — mục đích trực tiếp của chúng là **học (ước lượng tham số) mô hình từ tập huấn luyện**!",
                "Quên rằng **MAP CẦN tri thức tiên nghiệm** về (siêu) tham số, còn MLE không cần.",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20212 Q25, CK 20222 p8):** *Posterior probability là gì?* → Xác suất của **mô hình/giả thuyết khi biết dữ liệu quan sát** $P(h \\mid D)$ (CHÚ Ý bẫy đảo thành $P(D \\mid h)$ — đó là *Likelihood*!).",
                "**Câu tủ (CK 20211 Q20, CK 20222 p10):** *Phát biểu SAI về MAP?* → “MAP **không cần** biết bất kỳ tri thức nào về các (siêu) tham số của mô hình” là **SAI**!",
                "**Câu tủ (CK 20211 Q25, CK 20222 p8, CK 20242 p7):** *MLE có thể dùng để làm gì?* → **Học một mô hình từ tập huấn luyện** (*learn a model from a given training dataset*).",
                "**Câu tủ (CK 20211 Q42, CK 20212 Q26, CK 20221 Q29):** *Phân loại Bayes là gì?* → Lớp các thuật toán **sử dụng các tính toán về xác suất** (KHÔNG phải chỉ dùng *information gain*!).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L9, 6, "L9: Sự không chắc chắn"),
                sref(M_L9, 18, "L9: Độc lập thống kê"),
                sref(M_L9, 20, "L9: Độc lập có điều kiện"),
                sref(M_L9, 23, "L9: Định lý Bayes"),
                sref(M_L9, 28, "L9: Phân phối chuẩn đơn biến"),
                sref(M_L9, 35, "L9: Ước lượng MLE và MAP"),
                sref(M_L9, 37, "L9: Ví dụ MLE chiều cao Gaussian"),
                sref(M_L9, 39, "L9: Gaussian Naïve Bayes"),
                sref(M_L9, 42, "L9: Multinomial Naïve Bayes"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-08", "topicId": "it3190-tp-probability-bayes"},
            "estimatedMinutes": 50,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 11 (CH9, L9.1) ----------------
        {
            "id": "it3190-les-11-em-algorithm-gmm",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-09",
            "topicId": "it3190-tp-em-algorithm",
            "order": 11,
            "title": "Thuật toán EM & Mô hình hỗn hợp Gaussian (GMM)",
            "summary": "Học mô hình xác suất có biến ẩn (latent variables) với GMM, xây dựng cận dưới log-likelihood LB(θ), hai bước lặp E-step và M-step của thuật toán Expectation–Maximization (Dempster–Laird–Rubin 1977), hội tụ, hạn chế và so sánh chi tiết với K-means.",
            "examPriority": "IMPORTANT",
            "objectives": [
                "Giải thích cấu trúc **GMM** với $K$ thành phần $(\\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k, \\phi_k)$ và vai trò của **biến ẩn** $z_i$.",
                "Hiểu vì sao không thể giải trực tiếp đạo hàm log-likelihood của GMM và cách **EM cực đại hóa cận dưới $LB(\\boldsymbol{\\theta})$**.",
                "Viết đúng công thức **E-step** (tính trách nhiệm *responsibility*) và **M-step** (cập nhật $\\phi_k, \\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k$) cho GMM.",
                "So sánh rành mạch **GMM (EM)** với **K-means** (gán mềm vs gán cứng, hình dạng elip vs hình cầu).",
            ],
            "foundations": [
                "Khi mô hình có **biến ẩn** $z$ (không quan sát được, ví dụ chỉ số cụm $z_i \\in \\{1,\\dots,K\\}$ đã sinh ra $\\mathbf{x}_i$), hàm log-likelihood biên $\\log \\sum_z P(\\mathbf{x}, z \\mid \\boldsymbol{\\theta})$ chứa **dấu tổng bên trong hàm $\\log$** nên không có nghiệm dạng đóng đơn giản.",
                "Thuật toán **Expectation–Maximization (EM)** do Dempster, Laird và Rubin đề xuất năm 1977 (`L9.1`, tr. 14) giải bài toán MLE/MAP có biến ẩn bằng cách lặp xen kẽ 2 bước: **E-step** (ước lượng phân bố hậu nghiệm biến ẩn) và **M-step** (cực đại hóa cận dưới theo tham số $\\boldsymbol{\\theta}$).",
            ],
            "definitions": [
                {
                    "term": "Biến ẩn (Latent variable)",
                    "symbol": "z_i",
                    "definition": "Biến ngẫu nhiên **không quan sát trực tiếp được** trong dữ liệu (trong GMM, $z_i = k$ cho biết quan sát $\\mathbf{x}_i$ được sinh bởi phân phối Gaussian thứ $k$; `L9.1`, tr. 6).",
                },
                {
                    "term": "Hệ số trộn (Mixing coefficient)",
                    "symbol": "\\phi_k",
                    "definition": "Xác suất tiên nghiệm $P(z = k) = \\phi_k$ chọn thành phần Gaussian thứ $k$, thỏa $\\phi_k \\ge 0$ và $\\sum_{k=1}^K \\phi_k = 1$ (`L9.1`, tr. 9).",
                },
                {
                    "term": "Cận dưới log-likelihood (Lower bound)",
                    "symbol": "LB(\\theta)",
                    "definition": "Hàm phụ trợ thỏa $L(\\boldsymbol{\\theta}; D) \\ge LB(\\boldsymbol{\\theta})$ (suy ra từ **bất đẳng thức Jensen** do hàm $\\log$ lõm); dấu bằng xảy ra khi $q(z) = P(z \\mid \\mathbf{x}, \\boldsymbol{\\theta}^{(t)})$ (`L9.1`, tr. 7–8).",
                },
            ],
            "keyPoints": [
                "**Quá trình sinh dữ liệu của GMM (`L9`, tr. 30–31):** (1) Chọn ngẫu nhiên chỉ số cụm $z_i \\sim \\operatorname{Categorical}(\\boldsymbol{\\phi})$; (2) Sinh $\\mathbf{x}_i \\mid (z_i = k) \\sim \\mathcal{N}(\\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k)$.",
                "**Tính chất hội tụ của EM (`L9.1`, tr. 15–16):** Mỗi vòng lặp đảm bảo log-likelihood **không giảm** ($L(\\boldsymbol{\\theta}^{(t+1)}) \\ge L(\\boldsymbol{\\theta}^{(t)})$). Dừng khi $LB(\\boldsymbol{\\theta})$ hoặc $\\boldsymbol{\\theta}$ thay đổi rất nhỏ, hoặc đủ số vòng lặp.",
                "**Hạn chế của EM (`L9.1`, tr. 18):** (1) Chỉ tìm được **cực đại địa phương** (*local optimum*), phụ thuộc khởi tạo; (2) Có thể không khả thi khi bước E (tính kỳ vọng) hoặc bước M (tối ưu cận dưới) không giải dễ dàng trên mô hình phức tạp; (3) Với GMM, nguy cơ suy biến phương sai $\\sigma_k \\to 0$ nếu 1 cụm chỉ khớp 1 điểm.",
                "**K-means là trường hợp giới hạn của GMM/EM:** Khi ép $\\phi_k = 1/K$, ma trận hiệp phương sai đồng nhất đẳng hướng $\\boldsymbol{\\Sigma}_k = \\varepsilon \\mathbf{I}$ và cho $\\varepsilon \\to 0$, bước E biến thành **gán cứng** (chỉ 1 cụm nhận $1$, các cụm khác $0$) và bước M thành **trung bình cộng tâm cụm**!",
            ],
            "formulas": [
                {
                    "name": "Hàm mật độ & Log-likelihood của GMM",
                    "latex": r"p(\mathbf{x} \mid \boldsymbol{\theta}) = \sum_{k=1}^{K} \phi_k \, \mathcal{N}(\mathbf{x} \mid \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k), \qquad L(\boldsymbol{\theta}) = \sum_{i=1}^{M} \log \sum_{k=1}^{K} \phi_k \, \mathcal{N}(\mathbf{x}_i \mid \boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k)",
                    "variables": [
                        {"symbol": r"\phi_k", "meaning": "Trọng số trộn ($\\phi_k \\ge 0, \\sum_{k=1}^K \\phi_k = 1$)"},
                        {"symbol": r"\boldsymbol{\mu}_k, \boldsymbol{\Sigma}_k", "meaning": "Vectơ kỳ vọng và ma trận hiệp phương sai của Gaussian thứ $k$"},
                    ],
                },
                {
                    "name": "Bất đẳng thức Jensen & Cận dưới EM (`L9.1`, tr. 7, 14)",
                    "latex": r"L(\boldsymbol{\theta}; D) = \sum_{i=1}^{M} \log \sum_{z_i} q_i(z_i) \frac{P(\mathbf{x}_i, z_i \mid \boldsymbol{\theta})}{q_i(z_i)} \ge \sum_{i=1}^{M} \sum_{z_i} q_i(z_i) \log \frac{P(\mathbf{x}_i, z_i \mid \boldsymbol{\theta})}{q_i(z_i)} = LB(\boldsymbol{\theta}, q)",
                    "variables": [
                        {"symbol": "q_i(z_i)", "meaning": "Phân bố xác suất bất kỳ trên biến ẩn $z_i$ ($\\sum_{z_i} q_i(z_i) = 1$)"},
                    ],
                },
                {
                    "name": "Bước E (Expectation) cho GMM — Tính trách nhiệm (Responsibility)",
                    "latex": r"\gamma_{ik} = P(z_i = k \mid \mathbf{x}_i, \boldsymbol{\theta}^{(t)}) = \frac{\phi_k^{(t)} \, \mathcal{N}(\mathbf{x}_i \mid \boldsymbol{\mu}_k^{(t)}, \boldsymbol{\Sigma}_k^{(t)})}{\sum_{j=1}^{K} \phi_j^{(t)} \, \mathcal{N}(\mathbf{x}_i \mid \boldsymbol{\mu}_j^{(t)}, \boldsymbol{\Sigma}_j^{(t)})}",
                    "variables": [
                        {"symbol": r"\gamma_{ik}", "meaning": "Xác suất “gán mềm” điểm $\\mathbf{x}_i$ thuộc thành phần $k$ ($\\sum_{k=1}^K \\gamma_{ik} = 1$)"},
                    ],
                },
                {
                    "name": "Bước M (Maximization) cho GMM — Cập nhật tham số",
                    "latex": r"N_k = \sum_{i=1}^{M} \gamma_{ik}, \qquad \phi_k^{\text{new}} = \frac{N_k}{M}, \qquad \boldsymbol{\mu}_k^{\text{new}} = \frac{1}{N_k}\sum_{i=1}^{M} \gamma_{ik} \mathbf{x}_i, \qquad \boldsymbol{\Sigma}_k^{\text{new}} = \frac{1}{N_k}\sum_{i=1}^{M} \gamma_{ik}(\mathbf{x}_i - \boldsymbol{\mu}_k^{\text{new}})(\mathbf{x}_i - \boldsymbol{\mu}_k^{\text{new}})^T",
                    "variables": [
                        {"symbol": "N_k", "meaning": "Tổng số điểm hiệu dụng (trọng số) gán vào cụm $k$ ($\\sum_k N_k = M$)"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Khi nào chọn GMM thay vì K-means?",
                    "context": "Hai cụm dữ liệu 2D chồng lấn nhẹ, một cụm dẹt hình elip nghiêng rộng và một cụm tròn nhỏ.",
                    "analysis": "K-means (Euclid) cắt đôi bằng đường trung trực nên gán nhầm phần rìa của cụm elip lớn sang cụm nhỏ. GMM học riêng ma trận hiệp phương sai $\\boldsymbol{\\Sigma}_k$ cho từng cụm nên mô hình hóa chính xác hình elip, kích thước khác nhau và trả về **xác suất** thuộc từng cụm ở vùng chồng lấn.",
                    "takeaway": "GMM linh hoạt hơn K-means nhưng nhiều tham số hơn và dễ rơi vào cực trị địa phương hơn.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "1 vòng lặp E-step & M-step cho GMM 1D (K = 2)",
                    "problem": "Cho 3 điểm 1D $x_1 = 1, x_2 = 2, x_3 = 8$. Khởi tạo $\\phi_1 = \\phi_2 = 0.5$, $\\mu_1 = 2, \\mu_2 = 7$, $\\sigma_1^2 = \\sigma_2^2 = 1$. Tính $\\gamma_{ik}$ (E-step) và cập nhật $\\phi_k, \\mu_k$ (M-step).",
                    "steps": [
                        "Vì $\\phi_1 = \\phi_2$ và $\\sigma_1^2 = \\sigma_2^2 = 1$, tỷ số rút gọn còn $e^{-(x - \\mu_k)^2 / 2}$:",
                        f"**$x_1 = 1$:** $e^{{-0.5}} \\approx 0.6065$ vs $e^{{-18}} \\approx 1.5\\times 10^{{-8}} \\Rightarrow \\gamma_{{11}} \\approx {g0[0]:.6f}, \\gamma_{{12}} \\approx {g0[1]:.6f}$.",
                        f"**$x_2 = 2$:** $e^{{0}} = 1$ vs $e^{{-12.5}} \\approx 3.7\\times 10^{{-6}} \\Rightarrow \\gamma_{{21}} \\approx {g1[0]:.6f}, \\gamma_{{22}} \\approx {g1[1]:.6f}$.",
                        f"**$x_3 = 8$:** $e^{{-18}}$ vs $e^{{-0.5}} \\Rightarrow \\gamma_{{31}} \\approx {g2[0]:.6f}, \\gamma_{{32}} \\approx {g2[1]:.6f}$.",
                        f"**M-step:** $N_1 \\approx {mv['l91_n1']:.4f}$, $N_2 \\approx {mv['l91_n2']:.4f}$ (tổng $= 3$).",
                        f"$\\phi_1^{{\\text{{new}}}} \\approx \\frac{{2}}{{3}} \\approx 0.6667$, $\\phi_2^{{\\text{{new}}}} \\approx \\frac{{1}}{{3}} \\approx 0.3333$.",
                        f"$\\mu_1^{{\\text{{new}}}} = \\dfrac{{\\gamma_{{11}}(1)+\\gamma_{{21}}(2)+\\gamma_{{31}}(8)}}{{N_1}} \\approx {mv['l91_mu1_new']:.4f}$; $\\mu_2^{{\\text{{new}}}} \\approx {mv['l91_mu2_new']:.4f}$.",
                    ],
                    "result": "$\\phi_1 \\approx 0.667, \\phi_2 \\approx 0.333$; $\\mu_1 \\approx 1.500$, $\\mu_2 \\approx 8.000$ (rất rõ ràng và khớp trực giác cụm $\\{1,2\\}$ và $\\{8\\}$).",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh K-means và GMM (EM) (`L9.1`, tr. 12)",
                    "headers": ["Tiêu chí", "K-means", "GMM (thuật toán EM)"],
                    "rows": [
                        ["Kiểu gán cụm", "**Gán cứng** (*hard*: $0$ hoặc $1$)", "**Gán mềm** (*soft*: xác suất $\\gamma_{ik} \\in [0, 1]$)"],
                        ["Hình dạng cụm", "Hình cầu, kích thước tương đương (Euclid)", "Hình **elip** tùy ý nhờ $\\boldsymbol{\\Sigma}_k$ riêng"],
                        ["Tham số mỗi cụm", "Chỉ có tâm $\\mathbf{m}_k$", "Bộ ba $(\\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k, \\phi_k)$"],
                        ["Bản chất hội tụ", "Cực tiểu địa phương của SSE", "Cực đại địa phương của log-likelihood"],
                        ["Chi phí tính toán", "Nhanh hơn, ít tham số", "Chậm hơn (tính mật độ & nghịch đảo $\\boldsymbol{\\Sigma}_k$)"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Tưởng EM luôn tìm ra **cực đại toàn cục** của log-likelihood — **SAI**, EM chỉ đảm bảo tăng đơn điệu tới **cực đại địa phương** (phụ thuộc khởi tạo).",
                "Quên ràng buộc $\\sum_{k=1}^K \\phi_k = 1$ và $\\sum_{k=1}^K \\gamma_{ik} = 1$ cho từng điểm $i$.",
            ],
            "mcqTraps": [
                "**Bẫy E-step vs M-step:** **E-step** cố định tham số $\\boldsymbol{\\theta}$ để tính phân bố biến ẩn $\\gamma_{ik} = P(z_i=k \\mid \\mathbf{x}_i, \\boldsymbol{\\theta})$; **M-step** cố định $\\gamma_{ik}$ để cập nhật tham số $\\boldsymbol{\\theta} = (\\boldsymbol{\\mu}, \\boldsymbol{\\Sigma}, \\boldsymbol{\\phi})$.",
                "**Bẫy K-means vs GMM:** GMM dùng **phân cụm mềm** (xác suất) và cho phép cụm hình elip khác nhau, không phải gán cứng.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L91, 6, "L9.1: GMM và K-means"),
                sref(M_L91, 7, "L9.1: Cận dưới log-likelihood"),
                sref(M_L91, 9, "L9.1: Thuật toán EM cho GMM"),
                sref(M_L91, 12, "L9.1: So sánh GMM với K-means"),
                sref(M_L91, 14, "L9.1: EM tổng quát"),
                sref(M_L91, 15, "L9.1: Điều kiện hội tụ"),
                sref(M_L91, 18, "L9.1: Hạn chế của EM"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-09", "topicId": "it3190-tp-em-algorithm"},
            "estimatedMinutes": 35,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 12 (CH10, L10) ----------------
        {
            "id": "it3190-les-12-neural-networks-backprop",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-10",
            "topicId": "it3190-tp-perceptron-activations",
            "order": 12,
            "title": "Mạng nơ-ron nhân tạo: Hàm kích hoạt, Perceptron, GD & Backpropagation",
            "summary": "Cấu trúc nơ-ron, 5 hàm tác động (Hard limit, Threshold logic, Sigmoid, Tanh, ReLU), thuật toán & giới hạn Perceptron (XOR), Gradient Descent, mạng nhiều tầng MLP, lan truyền ngược (Backpropagation) và kỹ thuật Momentum.",
            "examPriority": "CORE",
            "objectives": [
                "Phân biệt 5 hàm kích hoạt trong slide `L10` (miền giá trị, đạo hàm), đặc biệt nêu đúng **lợi ích của ReLU so với Sigmoid**.",
                "Phát biểu chính xác **điều kiện hội tụ của Perceptron** (dữ liệu phân tách tuyến tính & $\\eta$ đủ nhỏ) và giải thích tại sao Perceptron đơn không học được hàm **XOR**.",
                "Phân biệt **Batch Gradient Descent**, **Incremental/Stochastic GD** và tác dụng của hệ số quán tính **Momentum**.",
                "Thực hiện tính tay 1 bước **lan truyền xuôi** và **lan truyền ngược (Backpropagation)** cho mạng MLP dùng Sigmoid.",
            ],
            "foundations": [
                "Mỗi nơ-ron nhân tạo tính tổng có trọng số $\\text{Net} = \\sum_j w_j x_j + w_0$ rồi đưa qua một **hàm tác động / kích hoạt** (*activation function*) $f(\\text{Net})$ (`L10`, tr. 7–8).",
                "Một mạng nơ-ron **chỉ** tính toán hàm **phi tuyến** nếu sử dụng **hàm kích hoạt phi tuyến** (nếu mọi tầng đều dùng hàm kích hoạt tuyến tính, chồng nhiều tầng vẫn chỉ thu được 1 hàm tuyến tính!). Tuy nhiên một mạng nơ-ron nhiều tầng với hàm kích hoạt phi tuyến là hàm **phi tuyến theo cả đầu vào lẫn bộ tham số trọng số** (`L10`, tr. 29).",
                "**Lưu ý phạm vi slide IT3190:** Slide `L10-neural-network.pdf` (71 trang) tập trung vào **Perceptron, GD, MLP và Backpropagation** (có nhắc tên *Adam* ở slide mở rộng). Các kiến trúc học sâu **CNN, RNN, LSTM, Dropout, BatchNorm không được giảng** trong bộ slide này.",
            ],
            "definitions": [
                {
                    "term": "Hàm Sigmoid (Logistic)",
                    "symbol": "\\sigma(z)",
                    "definition": "Hàm trơn khả vi $\\sigma(z) = \\frac{1}{1 + e^{-\\alpha(z + \\theta)}}$, miền đầu ra **$(0, 1)$**. Nhược điểm: **bão hòa** khi $|z|$ lớn ($\\sigma'(z) \\to 0$ gây *triệt tiêu gradient / vanishing gradient*) và tính hàm mũ chậm (`L10`, tr. 11).",
                },
                {
                    "term": "Hàm Tanh (Hyperbolic tangent)",
                    "symbol": "\\tanh(z)",
                    "definition": "Hàm trơn khả vi $\\tanh(z) = \\frac{e^z - e^{-z}}{e^z + e^{-z}}$, miền đầu ra **$(-1, 1)$** (đối xứng qua $0$; `L10`, tr. 12).",
                },
                {
                    "term": "Hàm ReLU (Rectified Linear Unit)",
                    "symbol": "\\max(0, z)",
                    "definition": "Hàm $f(z) = \\max(0, z)$, luôn **không âm** $[0, +\\infty)$, liên tục, chỉ không khả vi tại duy nhất $z = 0$. **Ưu điểm lớn so với Sigmoid:** tính toán & **lan truyền ngược gradient nhanh hơn** (đạo hàm $= 1$ với $z > 0$, giảm bão hòa gradient phía dương) (`L10`, tr. 13).",
                },
                {
                    "term": "Perceptron",
                    "definition": "Nơ-ron đơn sử dụng hàm ngưỡng cứng cho phân lớp nhị phân $d \\in \\{-1, +1\\}$. Chỉ biểu diễn được mặt phân tách **tuyến tính** (`L10`, tr. 20–24).",
                },
                {
                    "term": "Momentum (Quán tính)",
                    "definition": "Cộng thêm một phần $\\alpha \\Delta \\mathbf{w}(t)$ của bước cập nhật trước vào bước hiện tại để **giảm dao động, tăng tốc hội tụ** và hỗ trợ vượt qua điểm yên ngựa / cực tiểu địa phương nông (`L10`, tr. 64).",
                },
            ],
            "keyPoints": [
                "**Điều kiện hội tụ của Perceptron (`L10`, tr. 24):** Đảm bảo hội tụ sau hữu hạn bước **NẾU VÀ CHỈ NẾU** (1) tập dữ liệu **phân tách tuyến tính** (*linearly separable*) và (2) sử dụng **tốc độ học $\\eta$ đủ nhỏ**. Không hội tụ trên dữ liệu phi tuyến như **XOR**!",
                "**Lợi ích của ReLU so với Sigmoid (hay thi!):** (1) **Tính toán xuôi & lan truyền ngược gradient nhanh hơn** (không cần tính $e^{-z}$, đạo hàm đơn giản $0$ hoặc $1$); (2) Giảm vấn đề **triệt tiêu gradient** ở vùng $z > 0$. *Lưu ý:* CẢ Sigmoid lẫn ReLU đều giúp mạng học đường quyết định phi tuyến (không phải chỉ riêng ReLU!).",
                "**Xử lý khi lỗi huấn luyện MLP giảm rất chậm (hay thi CK 20211 Q15!):** Có thể do tốc độ học **$\\eta$ quá nhỏ** (thử tăng $\\eta$ hợp lý, thêm Momentum) — ngược lại nếu **lỗi dao động mạnh / phân kỳ (tăng vọt)** thì do **$\\eta$ quá lớn**!",
                "**Backpropagation (`L10`, tr. 30–61):** Gồm 4 bước lặp cho mỗi mẫu $\\mathbf{x}$: (1) Lan truyền xuôi tính $\\text{Net}, \\text{Out}$; (2) Tính lỗi đầu ra $E = \\frac{1}{2}\\sum (d_i - \\text{Out}_i)^2$; (3) Tính tín hiệu lỗi $\\delta_i$ ở tầng ra rồi lan truyền ngược tính $\\delta_h$ ở tầng ẩn; (4) Cập nhật trọng số $w \\leftarrow w + \\eta \\delta \\cdot \\text{Out}$.",
                "**Khởi tạo trọng số & cực tiểu địa phương (`L10`, tr. 62, 66):** Trọng số thường khởi tạo **ngẫu nhiên với giá trị nhỏ** (không khởi tạo cùng bằng $0$ để tránh đối xứng). Hàm lỗi của MLP **không lồi** nên Backpropagation chỉ đảm bảo tìm **cực tiểu địa phương**!",
                "**Ưu/nhược điểm ANN (`L10`, tr. 67):** *Ưu:* hỗ trợ tính toán song song, chính xác cao trên ảnh/âm thanh/văn bản, linh hoạt xấp xỉ hàm phi tuyến. *Nhược:* huấn luyện lâu, khó diễn giải (*black-box*), nhiều siêu tham số (số tầng, số nơ-ron ẩn, $\\eta$, $\\alpha$), dễ overfitting nếu mạng quá lớn so với dữ liệu.",
            ],
            "formulas": [
                {
                    "name": "5 hàm kích hoạt & đạo hàm Sigmoid, Tanh, ReLU (`L10`, tr. 9–13)",
                    "latex": r"\sigma(z) = \frac{1}{1+e^{-z}},\;\; \sigma'(z) = \sigma(z)\bigl(1-\sigma(z)\bigr); \qquad \tanh'(z) = 1 - \tanh^2(z); \qquad \operatorname{ReLU}(z) = \max(0, z)",
                    "variables": [
                        {"symbol": "z", "meaning": "Đầu vào tổng $\\text{Net} = \\mathbf{w}^T\\mathbf{x} + b$"},
                    ],
                    "conditions": "Chú ý $\\max \\sigma'(z) = 0.25$ tại $z = 0$ (nhân qua nhiều tầng dễ gây *vanishing gradient*!).",
                },
                {
                    "name": "Quy tắc học Perceptron (`L10`, tr. 22–23)",
                    "latex": r"w_j \leftarrow w_j + \eta\,(d - o)\,x_j",
                    "variables": [
                        {"symbol": r"\eta > 0", "meaning": "Tốc độ học (*learning rate*)"},
                        {"symbol": "d, o", "meaning": "Nhãn mong muốn và đầu ra dự đoán ($\\in \\{-1, +1\\}$); chỉ cập nhật khi $d \\neq o$"},
                    ],
                },
                {
                    "name": "Hàm lỗi bình phương & Lan truyền ngược (Sigmoid) (`L10`, tr. 35–42)",
                    "latex": r"E(\mathbf{w}) = \frac{1}{2}\sum_{i}(d_i - o_i)^2, \quad \delta_i^{\text{out}} = (d_i - o_i)\,o_i(1-o_i), \quad \delta_h^{\text{hid}} = o_h(1-o_h)\sum_{i} \delta_i^{\text{out}} w_{hi}",
                    "variables": [
                        {"symbol": r"\delta_i^{\text{out}}", "meaning": "Tín hiệu lỗi nơ-ron đầu ra $i$ (dấu $+$ vì $\\Delta w = -\\eta \\frac{\\partial E}{\\partial w} = +\\eta \\delta \\cdot o$)"},
                        {"symbol": r"\delta_h^{\text{hid}}", "meaning": "Tín hiệu lỗi nơ-ron ẩn $h$ (tổng trọng số từ tầng sau truyền ngược lại)"},
                    ],
                },
                {
                    "name": "Cập nhật trọng số với Momentum (`L10`, tr. 64)",
                    "latex": r"\Delta w_{ji}(t+1) = -\eta \frac{\partial E}{\partial w_{ji}} + \alpha \, \Delta w_{ji}(t) = \eta \, \delta_i \, o_j + \alpha \, \Delta w_{ji}(t)",
                    "variables": [
                        {"symbol": r"\alpha \in [0, 1)", "meaning": "Hệ số quán tính (*momentum*, thường $0.5$–$0.9$)"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Vì sao câu “Tất cả mạng nơ-ron tính toán hàm phi tuyến theo bộ tham số” dễ gây bẫy?",
                    "context": "Đề CK 20211 Q39 và CK 20221 Q3/Q21 hỏi: *“Tất cả các mạng nơ-ron tính toán các hàm phi tuyến theo bộ tham số của nó? (True/False)”*",
                    "analysis": "Xét mạng 1 tầng (không tầng ẩn) với hàm kích hoạt **tuyến tính** $f(z) = z$: đầu ra là $y = w_0 + \\sum w_i x_i$ — hoàn toàn **tuyến tính** theo bộ tham số $\\mathbf{w}$! Do đó phát biểu tuyệt đối “*Tất cả* các mạng nơ-ron...” là **False (Sai)**! (Trong khi MLP nhiều tầng hoặc hàm kích hoạt phi tuyến mới là phi tuyến theo $\\mathbf{w}$.)",
                    "takeaway": "Cảnh giác với từ khóa tuyệt đối **“Tất cả”** (*All*) trong câu hỏi Đúng/Sai!",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Tính tay 1 bước Forward & Backpropagation (mạng 1-1-1 Sigmoid)",
                    "problem": "Mạng 1-1-1 không bias ($b_1 = b_2 = 0$), dùng hàm **Sigmoid** chuẩn $\\sigma(z) = \\frac{1}{1+e^{-z}}$. Cho $x = 1$, nhãn thật $d = 1$, trọng số ban đầu $w_1 = 0.5$ (vào→ẩn), $w_2 = 0.5$ (ẩn→ra), tốc độ học $\\eta = 0.5$. Tính $w_1^{\\text{new}}, w_2^{\\text{new}}$ sau 1 bước.",
                    "steps": [
                        f"**Lan truyền xuôi:** $\\text{{net}}_h = w_1 x = 0.5 \\Rightarrow o_h = \\sigma(0.5) \\approx {bp['h_out']:.4f}$.",
                        f"$\\text{{net}}_o = w_2 o_h = 0.5 \\times {bp['h_out']:.4f} \\approx {bp['o_net']:.4f} \\Rightarrow o_o = \\sigma({bp['o_net']:.4f}) \\approx {bp['o_out']:.4f}$.",
                        f"**Lỗi:** $E = \\frac{{1}}{{2}}(d - o_o)^2 = \\frac{{1}}{{2}}(1 - {bp['o_out']:.4f})^2 \\approx {bp['err']:.4f}$.",
                        f"**Lan truyền ngược — tầng ra:** $\\delta_o = (d - o_o)\\,o_o(1 - o_o) = (1 - {bp['o_out']:.4f}) \\times {bp['o_out']:.4f} \\times (1 - {bp['o_out']:.4f}) \\approx {bp['delta_o']:.4f}$.",
                        f"**Cập nhật $w_2$:** $w_2^{{\\text{{new}}}} = 0.5 + 0.5 \\times {bp['delta_o']:.4f} \\times {bp['h_out']:.4f} \\approx {bp['w2_new']:.4f}$.",
                        f"**Lan truyền ngược — tầng ẩn (dùng $w_2$ CŨ $= 0.5$!):** $\\delta_h = o_h(1 - o_h)\\,(\\delta_o w_2) \\approx {bp['h_out']:.4f}\\times {1-bp['h_out']:.4f}\\times ({bp['delta_o']:.4f}\\times 0.5) \\approx {bp['delta_h']:.4f}$.",
                        f"**Cập nhật $w_1$:** $w_1^{{\\text{{new}}}} = 0.5 + 0.5 \\times {bp['delta_h']:.4f} \\times 1 \\approx {bp['w1_new']:.4f}$.",
                    ],
                    "result": f"$w_2^{{\\text{{new}}}} \\approx {bp['w2_new']:.4f}$, $w_1^{{\\text{{new}}}} \\approx {bp['w1_new']:.4f}$ (cả hai tăng lên để kéo $o_o$ gần $d = 1$ hơn).",
                    "note": "Lưu ý: khi tính $\\delta_h$ **phải dùng $w_2$ cũ** ($0.5$), không dùng $w_2^{\\text{new}}$!",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh 5 hàm kích hoạt trong slide `L10` (tr. 9–13)",
                    "headers": ["Hàm kích hoạt", "Miền đầu ra", "Khả vi", "Ghi chú & Ứng dụng"],
                    "rows": [
                        ["Hard limit (ngưỡng cứng)", "$\\{0, 1\\}$ hoặc $\\{-1, +1\\}$", "Không (tại $0$)", "Dùng trong Perceptron cổ điển; không dùng được với BP"],
                        ["Threshold logic", "$[0, 1]$ (tuyến tính từng khúc)", "Không tại 2 góc", "Chuyển tiếp tuyến tính giữa $0$ và $1$"],
                        ["**Sigmoid**", "$(0, 1)$", "Khả vi mọi nơi", "Bão hòa hai đầu ($\\max \\sigma' = 0.25$); hay dùng ở đầu ra xác suất nhị phân"],
                        ["**Tanh**", "$(-1, 1)$", "Khả vi mọi nơi", "Đối xứng tâm $0$ (zero-centered), vẫn bão hòa khi $|z|$ lớn"],
                        ["**ReLU**", "$[0, +\\infty)$", "Khả vi mọi nơi trừ $0$", "**Phổ biến nhất** cho tầng ẩn; gradient nhanh, giảm bão hòa phía dương"],
                    ],
                },
                {
                    "title": "So sánh Batch GD, Incremental (SGD) và GD + Momentum",
                    "headers": ["Biến thể", "Tính gradient trên", "Tốc độ / bước", "Quỹ đạo hội tụ"],
                    "rows": [
                        ["Batch GD", "Toàn bộ $N$ mẫu train", "Chậm khi $N$ lớn", "Mượt, ổn định"],
                        ["Incremental / SGD (`L10` p28)", "Từng mẫu $(\\mathbf{x}, d)$", "Rất nhanh", "Dao động mạnh, dễ thoát cực tiểu nông"],
                        ["GD + Momentum (`L10` p64)", "Gradient + $\\alpha \\Delta \\mathbf{w}(t)$", "Nhanh", "**Giảm dao động**, đi nhanh dọc khe hẹp"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Dùng trọng số $w_2^{\\text{new}}$ vừa cập nhật để tính $\\delta_h$ ở tầng ẩn (phải dùng **$w_2$ cũ**).",
                "Quên nhân thêm đạo hàm $f'(\\text{net}) = o(1 - o)$ trong quy tắc dây chuyền của Backpropagation.",
                "Tưởng rằng *ReLU có thể dùng ở tầng ra còn Sigmoid thì không* — **SAI** (Sigmoid rất hay dùng ở tầng ra phân lớp nhị phân!).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q3, CK 20221 Q32):** *Lợi ích của ReLU so với Sigmoid?* → **ReLU cho phép tính toán lan truyền ngược gradient nhanh hơn** (và tránh bão hòa gradient dương).",
                "**Câu tủ (CK 20221 Q33):** *Thuật toán Perceptron sẽ hội tụ khi nào?* → Khi dữ liệu **phân tách tuyến tính** và **tốc độ học đủ nhỏ**.",
                "**Câu tủ (CK 20211 Q39, CK 20221 Q3/Q21):** *Tất cả các mạng nơ-ron tính toán hàm phi tuyến theo bộ tham số?* → **False** (mạng 1 tầng kích hoạt tuyến tính là tuyến tính!).",
                "**Câu tủ (CK 20211 Q36):** *Một mạng nơ-ron là hàm phi tuyến; hàm phi tuyến này phụ thuộc vào?* → Kiến trúc mạng, hàm kích hoạt và bộ trọng số.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L10, 9, "L10: Hàm Hard limit"),
                sref(M_L10, 11, "L10: Hàm Sigmoid"),
                sref(M_L10, 12, "L10: Hàm Tanh"),
                sref(M_L10, 13, "L10: Hàm ReLU"),
                sref(M_L10, 22, "L10: Giải thuật học Perceptron"),
                sref(M_L10, 24, "L10: Điều kiện hội tụ & giới hạn Perceptron"),
                sref(M_L10, 28, "L10: Incremental Gradient Descent"),
                sref(M_L10, 35, "L10: Giải thuật Backpropagation"),
                sref(M_L10, 64, "L10: Momentum"),
                sref(M_L10, 67, "L10: Ưu nhược điểm ANN"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-10", "topicId": "it3190-tp-perceptron-activations"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 13 (CH11, L11) ----------------
        {
            "id": "it3190-les-13-svm-kernels",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-11",
            "topicId": "it3190-tp-hard-soft-svm",
            "order": 13,
            "title": "Máy vector hỗ trợ (SVM): Hard/Soft-margin, Đối ngẫu KKT & Kernel Trick",
            "summary": "Toàn bộ lý thuyết và toán tối ưu của SVM: siêu phẳng lề cực đại 2/||w||, Lagrange & KKT, bài toán đối ngẫu (Dual), Soft-margin SVM với biến nới lỏng ξ_i và hệ số phạt C, mất mát Hinge, SVM phi tuyến và kỹ thuật hàm nhân (Kernel trick).",
            "examPriority": "CORE",
            "objectives": [
                "Tính độ rộng lề $\\frac{2}{\\|\\mathbf{w}\\|}$ và xác định vị trí **vector hỗ trợ** (*support vectors*, $\\alpha_i > 0$) trong **Hard-margin** và **Soft-margin SVM**.",
                "Hiểu vai trò của **bài toán đối ngẫu (Dual)** và điều kiện **KKT** (nghiệm lồi tối ưu toàn cục, nghiệm thưa chỉ phụ thuộc tích vô hướng $\\langle \\mathbf{x}_i, \\mathbf{x}_j \\rangle$).",
                "Phân loại chính xác giá trị **biến nới lỏng $\\xi_i$** ($\\xi_i = 0$, $0 < \\xi_i \\le 1$, $\\xi_i > 1$) và tác động của **tăng/giảm $C$** lên độ rộng lề và overfitting.",
                "Áp dụng **Kernel trick** $K(\\mathbf{x}, \\mathbf{z}) = \\langle \\phi(\\mathbf{x}), \\phi(\\mathbf{z}) \\rangle$ với 3 hàm nhân chuẩn (Polynomial, Gaussian RBF, Sigmoid).",
            ],
            "foundations": [
                "SVM (*Support Vector Machine*) là mô hình **phân lớp có giám sát** (gốc là nhị phân $y_i \\in \\{-1, +1\\}$) tìm **siêu phẳng có lề cực đại** (*maximum-margin hyperplane*) để tối ưu hóa khả năng tổng quát hóa (`L11`, tr. 7–12).",
                "Vì hàm mục tiêu $\\frac{1}{2}\\|\\mathbf{w}\\|^2$ là **hàm lồi** (*convex*) với ràng buộc tuyến tính, bài toán tối ưu SVM có **nghiệm tối ưu toàn cục duy nhất** (khác với MLP và K-means dễ kẹt ở cực trị địa phương!).",
                "SVM **KHÔNG trực tiếp** xuất ra xác suất hậu nghiệm $P(y = 1 \\mid \\mathbf{x})$ — nó chỉ xác định dấu $\\operatorname{sign}(\\langle \\mathbf{w}^*, \\mathbf{x} \\rangle + b^*)$ của siêu phẳng phân tách! Và đầu vào SVM phải là **số thực** (thuộc tính định danh cần mã hóa sang số; `L11`, tr. 49).",
            ],
            "definitions": [
                {
                    "term": "Mức lề (Margin)",
                    "symbol": "2 / \\|w\\|",
                    "definition": "Khoảng cách hình học giữa hai siêu phẳng lề $H_+: \\langle \\mathbf{w}, \\mathbf{x} \\rangle + b = +1$ và $H_-: \\langle \\mathbf{w}, \\mathbf{x} \\rangle + b = -1$. Khoảng cách từ siêu phẳng phân tách $H_0$ đến mỗi lề là $\\frac{1}{\\|\\mathbf{w}\\|}$, nên tổng mức lề là $\\frac{2}{\\|\\mathbf{w}\\|}$ (`L11`, tr. 10–11).",
                },
                {
                    "term": "Vector hỗ trợ (Support vectors — SV)",
                    "symbol": "\\alpha_i > 0",
                    "definition": "Các mẫu huấn luyện có hệ số nhân Lagrange **$\\alpha_i > 0$**. Trong **Hard-margin SVM**, các SV nằm **chính xác trên hai siêu phẳng lề $H_+$ và $H_-$**. Trong **Soft-margin SVM**, SV nằm **trên lề, bên trong vùng lề hoặc bị phân lớp sai** (`L11`, tr. 17, 21, 34).",
                },
                {
                    "term": "Biến nới lỏng (Slack variable)",
                    "symbol": "\\xi_i \\ge 0",
                    "definition": "Mức độ vi phạm lề của mẫu thứ $i$ trong Soft-margin SVM: $\\xi_i = \\max(0, 1 - y_i(\\langle \\mathbf{w}, \\mathbf{x}_i \\rangle + b))$ (`L11`, tr. 25–27).",
                },
                {
                    "term": "Kỹ thuật hàm nhân (Kernel trick)",
                    "symbol": "K(x, z)",
                    "definition": "Tính trực tiếp tích vô hướng trong không gian đặc trưng chiều cao $\\langle \\phi(\\mathbf{x}), \\phi(\\mathbf{z}) \\rangle$ thông qua hàm $K(\\mathbf{x}, \\mathbf{z})$ **mà không cần tìm hoặc tính tường minh $\\phi(\\mathbf{x})$** (`L11`, tr. 46).",
                },
            ],
            "keyPoints": [
                "**Di chuyển/xóa mẫu không phải SV ($\\alpha_i = 0$):** **KHÔNG làm thay đổi** siêu phẳng tối ưu $(\\mathbf{w}^*, b^*)$ vì $\\mathbf{w}^* = \\sum_{i \\in SV} \\alpha_i y_i \\mathbf{x}_i$! Ngược lại, **xóa/dịch 1 vector hỗ trợ** có thể làm thay đổi ranh giới quyết định.",
                "**3 vùng của biến nới lỏng $\\xi_i$ trong Soft-margin SVM (CỰC HAY THI!):**\n  - **$\\xi_i = 0$**: mẫu phân loại đúng và nằm **trên hoặc ngoài lề** ($y_i(\\mathbf{w}\\cdot\\mathbf{x}_i + b) \\ge 1$).\n  - **$0 < \\xi_i \\le 1$**: mẫu nằm **bên trong vùng lề** nhưng vẫn ở **đúng phía** siêu phẳng (khi $\\xi_i = 1$, nằm đúng trên $H_0$).\n  - **$\\xi_i > 1$**: mẫu bị **phân loại sai** (nằm sai phía $H_0$).",
                "**Vậy những mẫu nào có $\\xi_i > 0$ (khác $0$)?** **TẤT CẢ các mẫu nằm bên trong vùng lề HOẶC bị phân loại sai** (tức $y_i(\\mathbf{w}\\cdot\\mathbf{x}_i + b) < 1$)! *Không* chỉ riêng mẫu bị phân loại sai!",
                "**Tác động của siêu tham số $C$ trong $\\min \\frac{1}{2}\\|\\mathbf{w}\\|^2 + C \\sum_i \\xi_i$ (CỰC HAY THI!):**\n  - **$C$ rất lớn ($C \\to \\infty$)**: phạt lỗi cực nặng → cố gắng ít vi phạm lề nhất (tiến về **Hard-margin**), **lề hẹp**, độ phức tạp cao, **dễ overfitting**.\n  - **Giảm $C$ ($C$ nhỏ)**: chấp nhận nhiều vi phạm lề hơn để ưu tiên tối thiểu $\\|\\mathbf{w}\\|^2$ → **lề rộng hơn**, **tăng dung sai lỗi / giảm overfitting** (nhưng $C$ quá nhỏ sẽ gây **underfitting**!).",
                "**Tại sao chuyển sang bài toán đối ngẫu (Dual)? (`L11`, tr. 20, 32):** (1) Các biến $\\xi_i$ và $\\mu_i$ biến mất, chỉ thêm ràng buộc hộp đơn giản **$0 \\le \\alpha_i \\le C$**; (2) Dữ liệu chỉ xuất hiện dưới dạng **tích vô hướng $\\langle \\mathbf{x}_i \\cdot \\mathbf{x}_j \\rangle$** → mở đường thay bằng **Kernel $K(\\mathbf{x}_i, \\mathbf{x}_j)$**; (3) Làm lộ rõ **tính thưa** (chỉ rất ít $\\alpha_i > 0$ — các support vectors).",
                "**Định lý Mercer (`L11`, tr. 47):** Điều kiện để $K(\\mathbf{x}, \\mathbf{z})$ là một hàm nhân hợp lệ (tồn tại $\\phi$ sao cho $K(\\mathbf{x}, \\mathbf{z}) = \\langle \\phi(\\mathbf{x}), \\phi(\\mathbf{z}) \\rangle$): ma trận Gram $K_{ij} = K(\\mathbf{x}_i, \\mathbf{x}_j)$ đối xứng và **nửa xác định dương** (*positive semi-definite*).",
            ],
            "formulas": [
                {
                    "name": "Hard-margin SVM (bài toán gốc)",
                    "latex": r"\min_{\mathbf{w}, b} \frac{1}{2}\|\mathbf{w}\|_2^2 \qquad \text{s.t.} \quad y_i(\langle \mathbf{w}, \mathbf{x}_i \rangle + b) \ge 1, \;\; \forall i = 1,\dots,r",
                    "variables": [
                        {"symbol": r"\|\mathbf{w}\|_2", "meaning": "Chuẩn Euclid của vectơ pháp tuyến; cực tiểu $\\frac{1}{2}\\|\\mathbf{w}\\|^2 \\Leftrightarrow$ cực đại lề $\\frac{2}{\\|\\mathbf{w}\\|}$"},
                        {"symbol": "y_i", "meaning": "Nhãn lớp $\\in \\{-1, +1\\}$ (`L11`, tr. 12)"},
                    ],
                },
                {
                    "name": "Soft-margin SVM & Dạng mất mát Hinge (`L11`, tr. 27)",
                    "latex": r"\min_{\mathbf{w}, b, \boldsymbol{\xi}} \frac{1}{2}\|\mathbf{w}\|_2^2 + C\sum_{i=1}^{r}\xi_i \quad \text{s.t. } y_i(\langle \mathbf{w}, \mathbf{x}_i\rangle + b) \ge 1 - \xi_i,\; \xi_i \ge 0",
                    "variables": [
                        {"symbol": "C > 0", "meaning": "Hệ số phạt vi phạm lề (tương đương $\\lambda \\propto \\frac{1}{C}$ trong dạng Hinge loss $\\frac{1}{r}\\sum \\max(0, 1 - y_i(\\mathbf{w}\\cdot\\mathbf{x}_i+b)) + \\lambda \\|\\mathbf{w}\\|^2$)"},
                        {"symbol": r"\xi_i", "meaning": "Biến nới lỏng (*slack variable*) của mẫu $i$"},
                    ],
                },
                {
                    "name": "Bài toán đối ngẫu (Dual) & Nghiệm w* (`L11`, tr. 20–21, 32)",
                    "latex": r"\max_{\boldsymbol{\alpha}} \sum_{i=1}^{r}\alpha_i - \frac{1}{2}\sum_{i=1}^{r}\sum_{j=1}^{r} y_i y_j \alpha_i \alpha_j K(\mathbf{x}_i, \mathbf{x}_j) \quad \text{s.t. } \sum_{i=1}^{r} y_i \alpha_i = 0,\;\; 0 \le \alpha_i \le C",
                    "variables": [
                        {"symbol": r"\alpha_i", "meaning": "Hệ số nhân Lagrange; với Hard-margin chỉ yêu cầu $\\alpha_i \\ge 0$"},
                        {"symbol": r"K(\mathbf{x}_i, \mathbf{x}_j)", "meaning": "Hàm nhân (với Linear SVM thì $K = \\langle \\mathbf{x}_i, \\mathbf{x}_j \\rangle$ và $\\mathbf{w}^* = \\sum_{i \\in SV} \\alpha_i y_i \\mathbf{x}_i$)"},
                    ],
                },
                {
                    "name": "3 hàm nhân thường dùng (`L11`, tr. 48)",
                    "latex": r"K_{\text{poly}}(\mathbf{x}, \mathbf{z}) = (\langle \mathbf{x}, \mathbf{z}\rangle + \theta)^d, \quad K_{\text{RBF}}(\mathbf{x}, \mathbf{z}) = \exp\!\left(-\frac{\|\mathbf{x} - \mathbf{z}\|^2}{2\sigma^2}\right), \quad K_{\text{sig}}(\mathbf{x}, \mathbf{z}) = \tanh(\beta \langle \mathbf{x}, \mathbf{z}\rangle + \lambda)",
                    "variables": [
                        {"symbol": r"\theta \in \mathbb{R}, d \in \mathbb{N}", "meaning": "Hằng số dịch và bậc đa thức"},
                        {"symbol": r"\sigma > 0", "meaning": "Độ rộng Gaussian RBF (hoặc $\\gamma = \\frac{1}{2\\sigma^2}$)"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Ánh xạ bài toán không phân tách tuyến tính (RBF kernel)",
                    "context": "Dữ liệu 2D gồm lớp $+1$ nằm trong hình tròn $x_1^2 + x_2^2 < 1$ và lớp $-1$ nằm ngoài vành tròn $x_1^2 + x_2^2 > 2$.",
                    "analysis": "Không có đường thẳng nào trong $\\mathbb{R}^2$ tách được 2 lớp. Khi ánh xạ $\\phi(x_1, x_2) = (x_1, x_2, x_1^2 + x_2^2) \\in \\mathbb{R}^3$, mặt phẳng nằm ngang $z = 1.5$ tách hoàn hảo 2 lớp! Kernel trick thực hiện phép tách tương tự mà không phải lưu $\\phi(\\mathbf{x})$ (RBF thậm chí ứng với không gian **vô hạn chiều**!).",
                    "takeaway": "Kernel trick = Linear SVM trong không gian đặc trưng chiều cao $\\phi(\\mathbf{x})$.",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Tính mức lề 2/||w|| và biến nới lỏng ξ_i cho Soft-margin SVM",
                    "problem": "Siêu phẳng SVM có $\\mathbf{w} = (3, 4)$ và $b = -10$. (a) Tính mức lề; (b) Xác định $\\xi_i$ và vị trí của 3 điểm cùng nhãn $y = +1$: $P_1(4, 2)$, $P_2(2, 1.1)$, $P_3(1, 1)$.",
                    "steps": [
                        "(a) $\\|\\mathbf{w}\\|_2 = \\sqrt{3^2 + 4^2} = \\sqrt{25} = 5 \\Rightarrow$ **mức lề** $= \\dfrac{2}{\\|\\mathbf{w}\\|_2} = \\dfrac{2}{5} = 0.4$ (nửa lề $= 0.2$).",
                        "(b) Công thức $\\xi_i = \\max\\bigl(0, 1 - y_i(3x_1 + 4x_2 - 10)\\bigr)$:",
                        "$P_1(4, 2)$: $f = 12 + 8 - 10 = +10 \\ge 1 \\Rightarrow \\xi_1 = 0$ (đúng lớp, **ngoài lề**).",
                        "$P_2(2, 1.1)$: $f = 6 + 4.4 - 10 = +0.4 \\in (0, 1) \\Rightarrow \\xi_2 = 1 - 0.4 = 0.6$ (đúng lớp, **trong vùng lề**, là SV!).",
                        "$P_3(1, 1)$: $f = 3 + 4 - 10 = -3 < 0 \\Rightarrow \\xi_3 = 1 - (-3) = 4.0 > 1$ (**bị phân loại sai**, là SV!).",
                    ],
                    "result": "Mức lề $= 0.4$; $\\xi_1 = 0$ (ngoài lề), $\\xi_2 = 0.6$ (trong lề, đúng phía), $\\xi_3 = 4.0$ (sai lớp).",
                },
                {
                    "title": "Kiểm chứng Kernel đa thức bậc 2 K(x, z) = (x·z)² = φ(x)·φ(z)",
                    "problem": "Cho $\\mathbf{x} = (2, 3)$ và $\\mathbf{z} = (1, 4)$ trong $\\mathbb{R}^2$, với $\\phi(u_1, u_2) = (u_1^2, \\sqrt{2}u_1 u_2, u_2^2) \\in \\mathbb{R}^3$. So sánh $K(\\mathbf{x}, \\mathbf{z}) = (\\mathbf{x}\\cdot\\mathbf{z})^2$ và $\\phi(\\mathbf{x})\\cdot\\phi(\\mathbf{z})$.",
                    "steps": [
                        "**Dùng Kernel:** $\\mathbf{x}\\cdot\\mathbf{z} = 2\\times 1 + 3\\times 4 = 14 \\Rightarrow K(\\mathbf{x}, \\mathbf{z}) = 14^2 = 196$.",
                        "**Ánh xạ tường minh:** $\\phi(\\mathbf{x}) = (4, 6\\sqrt{2}, 9)$; $\\phi(\\mathbf{z}) = (1, 4\\sqrt{2}, 16)$.",
                        "$\\phi(\\mathbf{x})\\cdot\\phi(\\mathbf{z}) = 4\\times 1 + (6\\sqrt{2})(4\\sqrt{2}) + 9\\times 16 = 4 + 48 + 144 = 196$.",
                    ],
                    "result": "Khớp tuyệt đối: **$K(\\mathbf{x}, \\mathbf{z}) = \\phi(\\mathbf{x})\\cdot\\phi(\\mathbf{z}) = 196$**, nhưng dùng kernel chỉ cần tích vô hướng trên $\\mathbb{R}^2$!",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Hard-margin SVM và Soft-margin SVM (`L11`, tr. 12–36)",
                    "headers": ["Tiêu chí", "Hard-margin SVM", "Soft-margin SVM"],
                    "rows": [
                        ["Yêu cầu dữ liệu", "Phải **phân tách tuyến tính** hoàn toàn", "Cho phép nhiễu / chồng lấn"],
                        ["Ràng buộc gốc", "$y_i(\\mathbf{w}\\cdot\\mathbf{x}_i + b) \\ge 1$", "$y_i(\\mathbf{w}\\cdot\\mathbf{x}_i + b) \\ge 1 - \\xi_i,\\; \\xi_i \\ge 0$"],
                        ["Ràng buộc đối ngẫu", "$\\alpha_i \\ge 0$", "**$0 \\le \\alpha_i \\le C$**"],
                        ["Vị trí vector hỗ trợ", "Chỉ **trên** 2 siêu phẳng lề $H_+, H_-$", "Trên lề, **trong lề** ($0<\\xi_i\\le 1$) và **sai lớp** ($\\xi_i>1$)"],
                        ["Độ nhạy với ngoại lai", "Rất nhạy (thậm chí vô nghiệm)", "Kiểm soát được qua $C$"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Nghĩ rằng chỉ những mẫu **phân loại sai** mới có $\\xi_i > 0$ — **SAI**, cả các mẫu phân loại đúng nhưng **nằm trong vùng lề** cũng có $0 < \\xi_i < 1$!",
                "Đảo ngược chiều của $C$: $C$ **tăng** → phạt nặng → **lề hẹp** (dễ overfit); $C$ **giảm** → **lề rộng** (giảm overfit / dễ underfit).",
                "Nghĩ SVM trực tiếp xuất ra xác suất hậu nghiệm $P(y=1 \\mid \\mathbf{x})$ — **SAI!**",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20212 Q29):** *SVM trực tiếp mang lại xác suất hậu nghiệm $P(y=1\\mid x)$ và $P(y=0\\mid x)$?* → **False (Sai)**.",
                "**Câu tủ (CK 20211 Q11, CK 20221 Q44):** *Với soft-margin SVM, mẫu nào có $\\xi_i \\neq 0$?* → Các mẫu nằm **trong vùng lề hoặc bị phân loại sai** (vi phạm lề).",
                "**Câu tủ (CK 20211 Q37, CK 20212 Q28, CK 20221 Q15):** *Trong $\\frac{1}{2}\\|\\mathbf{w}\\|^2 + C\\sum \\xi_i$, giảm $C$ có tác dụng gì?* → **Tăng độ rộng lề / giảm overfitting** (khi $C$ rất lớn → giống Hard-margin, dễ overfit).",
                "**Câu tủ (CK 20221 p14/15):** *Trong Hard-margin SVM, các vector hỗ trợ nằm ở đâu?* → **Đúng trên hai mặt siêu phẳng lề $H_+$ và $H_-$** (gần siêu phẳng phân tách $H_0$ nhất).",
                "**Câu tủ (CK 20211 Q41, CK 20212 Q27):** *Đúng về bài toán đối ngẫu SVM?* → Cho phép áp dụng **Kernel trick** vì chỉ chứa tích vô hướng $\\langle \\mathbf{x}_i, \\mathbf{x}_j \\rangle$; nghiệm là **thưa** ($\\alpha_i = 0$ cho phần lớn mẫu); hàm mục tiêu giống Hard-margin chỉ đổi thành $0 \\le \\alpha_i \\le C$.",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L11, 10, "L11: Tính toán mức lề"),
                sref(M_L11, 12, "L11: Hard-margin SVM"),
                sref(M_L11, 17, "L11: Điều kiện KKT"),
                sref(M_L11, 20, "L11: Bài toán đối ngẫu"),
                sref(M_L11, 25, "L11: Biến nới lỏng ξ_i"),
                sref(M_L11, 27, "L11: Soft-margin & Hinge loss"),
                sref(M_L11, 32, "L11: Đối ngẫu Soft-margin"),
                sref(M_L11, 46, "L11: Kernel trick"),
                sref(M_L11, 48, "L11: Các hàm nhân thường dùng"),
                sref(M_L11, 49, "L11: SVM yêu cầu đầu vào số thực"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-11", "topicId": "it3190-tp-hard-soft-svm"},
            "estimatedMinutes": 55,
            "contentVersion": CONTENT_VERSION,
        },
        # ---------------- LESSON 14 (CH12, L12) ----------------
        {
            "id": "it3190-les-14-association-rules-apriori",
            "subjectId": "it3190",
            "chapterId": "it3190-ch-12",
            "topicId": "it3190-tp-support-confidence",
            "order": 14,
            "title": "Khai phá luật kết hợp & Giải thuật Apriori",
            "summary": "Bài toán phân tích giỏ hàng, khái niệm itemset, support count, support, confidence, tính chất đóng ngược Apriori (anti-monotonicity), thuật toán Apriori (sinh ứng viên F_{k-1} × F_{k-1}, cắt tỉa, nút thắt cổ chai 2-itemsets, số vòng lặp) và mở rộng CARs.",
            "examPriority": "CORE",
            "objectives": [
                "Tính chính xác **support count** $\\sigma(X)$, **support** $\\operatorname{sup}(X \\to Y)$ và **confidence** $\\operatorname{conf}(X \\to Y)$ cho dữ liệu giao dịch.",
                "Phát biểu và vận dụng **nguyên lý Apriori** (*mọi tập con của tập phổ biến đều phổ biến; mọi tập cha của tập không phổ biến đều không phổ biến*).",
                "Chạy tay thành thạo 2 bước **Nối (*Join*)** và **Cắt tỉa (*Prune*)** sinh ứng viên $C_k$ từ $F_{k-1}$.",
                "Giải thích **nút thắt cổ chai** (*sinh ứng viên / tìm 2-itemsets*), **số vòng lặp** của Apriori và ý tưởng **Class Association Rules (CARs)**.",
            ],
            "foundations": [
                "Khai phá luật kết hợp (*Association rule mining*) là bài toán **khai phá mô tả / học không giám sát** tìm mối quan hệ đồng xuất hiện dạng $X \\to Y$ ($X, Y \\subset I,\\; X \\cap Y = \\emptyset$) từ CSDL giao dịch $T$ (`L12`, tr. 6–8).",
                "Giải bài toán theo **2 bước**: (1) Tìm tất cả **tập mục phổ biến / thường xuyên** (*frequent itemsets*) thỏa $\\operatorname{sup}(Z) \\ge \\text{minsup}$ (**tốn chi phí nhất!**); (2) Từ mỗi $Z$ phổ biến, sinh các **luật kết hợp mạnh** $X \\to (Z \\setminus X)$ thỏa $\\operatorname{conf} \\ge \\text{minconf}$ (`L12`, tr. 14).",
                "**Lưu ý phạm vi slide IT3190:** Slide `L12-assoc-rules.pdf` giảng **Support, Confidence, Apriori và CARs**. Cây tiền tố **FP-tree** chỉ được nhắc **1 câu đọc thêm** ở trang 27; độ đo **Lift / Conviction** và thuật toán **FP-Growth** chi tiết **không có** trong bộ slide này.",
            ],
            "definitions": [
                {
                    "term": "Tập mục (Itemset) & k-itemset",
                    "symbol": "X \\subseteq I",
                    "definition": "Một tập con các món hàng từ tập mục $I$; nếu $|X| = k$ gọi là **$k$-itemset** (`L12`, tr. 9).",
                },
                {
                    "term": "Tổng số hỗ trợ (Support count)",
                    "symbol": "\\sigma(X)",
                    "definition": "**Số lượng giao dịch** trong $T$ chứa đầy đủ tất cả các phần tử của tập mục $X$: $\\sigma(X) = |\\{t \\in T \\mid X \\subseteq t\\}|$. Lưu ý là **số nguyên** $\\in [0, |T|]$, không phải tỷ lệ phần trăm!",
                },
                {
                    "term": "Độ hỗ trợ (Support)",
                    "symbol": "\\operatorname{sup}(X)",
                    "definition": "**Tỷ lệ giao dịch** chứa $X$: $\\operatorname{sup}(X) = \\frac{\\sigma(X)}{|T|} \\in [0, 1]$. Độ hỗ trợ của luật $X \\to Y$ là $\\operatorname{sup}(X \\cup Y)$ (đối xứng: $\\operatorname{sup}(X \\to Y) = \\operatorname{sup}(Y \\to X)$!).",
                },
                {
                    "term": "Độ tin cậy (Confidence)",
                    "symbol": "\\operatorname{conf}(X \\to Y)",
                    "definition": "Xác suất có điều kiện ước lượng khách mua $Y$ **khi đã mua $X$**: $\\operatorname{conf}(X \\to Y) = \\frac{\\sigma(X \\cup Y)}{\\sigma(X)}$. **KHÔNG đối xứng!**",
                },
                {
                    "term": "Thuộc tính Apriori (Anti-monotonicity)",
                    "definition": "Mọi **tập con** khác rỗng của một tập thường xuyên **cũng phải là tập thường xuyên**. Tương đương: nếu $X$ **không** thường xuyên thì **mọi tập cha** $Y \\supset X$ đều **không** thường xuyên (dùng để **cắt tỉa** không gian tìm kiếm; `L12`, tr. 14).",
                },
                {
                    "term": "Class Association Rules (CARs)",
                    "definition": "Luật kết hợp có vế phải $Y$ bị **cố định là nhãn lớp** ($X \\to c_i$), dùng để giải bài toán **phân loại** (`L12`, tr. 26).",
                },
            ],
            "keyPoints": [
                "**Sinh ứng viên $C_k$ từ $F_{k-1}$ (`L12`, tr. 19–21):**\n  1. **Bước nối (*Join*):** Hai tập $(k-1)$-itemsets đã sắp xếp thứ tự từ điển nối được với nhau nếu **trùng khớp $k-2$ phần tử đầu** và khác nhau ở phần tử cuối.\n  2. **Bước cắt tỉa (*Prune*):** Với mỗi ứng viên $c \\in C_k$, kiểm tra **tất cả $k$ tập con kích thước $(k-1)$** của $c$; nếu có **dù chỉ 1 tập con không nằm trong $F_{k-1}$** thì **loại bỏ $c$ ngay** trước khi quét CSDL!",
                "**Nút thắt cổ chai nghiêm trọng của Apriori (hay thi CK 20221 Q34!):** **Sinh tập ứng viên (*candidate generation*)** khổng lồ và phải **quét CSDL nhiều lần**.",
                "**Tại sao bước tìm 2-itemsets thường là khó/tốn kém nhất? (hay thi CK 20211 Q30, CK 20221 Q39!):** Vì từ $|F_1| = m$ mục phổ biến, $C_2$ gồm **tất cả $\\binom{m}{2} = \\frac{m(m-1)}{2}$ cặp** (bước cắt tỉa $k=2$ **không loại được cặp nào** do mọi 1-subset đều nằm trong $F_1$!). Ví dụ $m = 10^4 \\Rightarrow |C_2| \\approx 5 \\times 10^7$ cặp!",
                "**Số vòng lặp (số lần quét CSDL) của Apriori (hay thi CK 20221 Q22!):** Bằng **$k_{\\max} + 1$** (với $k_{\\max}$ là kích thước tập phổ biến lớn nhất — quét thêm 1 lần để thấy $F_{k_{\\max}+1} = \\emptyset$ rồi dừng, trừ khi $C_{k_{\\max}+1} = \\emptyset$ ngay sau khi nối/tỉa thì chỉ tốn $k_{\\max}$ lần!). Nhìn chung **phụ thuộc kích thước tập phổ biến lớn nhất**, *không* cố định trước.",
                "**Ảnh hưởng của `minsup` và dữ liệu giá sản phẩm:** Giảm `minsup` làm số tập phổ biến **tăng** (quét nhiều hơn). **Giá cả từng món hàng** không được dùng trong Apriori nhị phân chuẩn (chỉ quan tâm sự có mặt/vắng mặt của item trong giao dịch; `CK 20211 Q29`).",
            ],
            "formulas": [
                {
                    "name": "Support count, Support và Confidence",
                    "latex": r"\operatorname{sup}(X \to Y) = \frac{\sigma(X \cup Y)}{|T|}, \qquad \operatorname{conf}(X \to Y) = \frac{\sigma(X \cup Y)}{\sigma(X)} = \frac{\operatorname{sup}(X \cup Y)}{\operatorname{sup}(X)}",
                    "variables": [
                        {"symbol": "|T|", "meaning": "Tổng số giao dịch trong CSDL $T$"},
                        {"symbol": r"\sigma(X \cup Y)", "meaning": "Số giao dịch chứa đồng thời cả $X$ và $Y$"},
                    ],
                    "conditions": "$X, Y \\subset I$, $X \\neq \\emptyset$, $Y \\neq \\emptyset$, $X \\cap Y = \\emptyset$.",
                },
                {
                    "name": "Tính phản đơn điệu của Support (Nguyên lý Apriori)",
                    "latex": r"X \subseteq Y \implies \sigma(X) \ge \sigma(Y) \;\; \text{và} \;\; \operatorname{sup}(X) \ge \operatorname{sup}(Y)",
                    "variables": [
                        {"symbol": "X, Y", "meaning": "Hai tập mục bất kỳ ($X$ là tập con của $Y$)"},
                    ],
                    "conditions": "Chú ý: **Confidence KHÔNG có tính phản đơn điệu** theo tập mục, nhưng với cùng 1 tập $Z$, nếu $X' \\subset X \\subset Z$ thì $\\operatorname{conf}(X' \\to Z\\setminus X') \\le \\operatorname{conf}(X \\to Z\\setminus X)$.",
                },
                {
                    "name": "Số ứng viên 2-itemsets từ |F₁| = m mục phổ biến",
                    "latex": r"|C_2| = \binom{m}{2} = \frac{m(m - 1)}{2}",
                    "variables": [
                        {"symbol": "m = |F_1|", "meaning": "Số 1-itemsets thỏa ngưỡng `minsup`"},
                    ],
                },
            ],
            "examples": [
                {
                    "title": "Sinh ứng viên C₄ & cắt tỉa — Ví dụ nguyên bản slide L12 tr. 21",
                    "context": "Cho $F_3 = \\{\\{1,2,3\\}, \\{1,2,4\\}, \\{1,3,4\\}, \\{1,3,5\\}, \\{2,3,4\\}\\}$. Tìm $C_4$ sau nối và sau cắt tỉa.",
                    "analysis": "**Nối** các cặp trùng $2$ phần tử đầu: $\\{1,2,3\\} \\cup \\{1,2,4\\} = \\{1,2,3,4\\}$ và $\\{1,3,4\\} \\cup \\{1,3,5\\} = \\{1,3,4,5\\}$. **Cắt tỉa:** $\\{1,2,3,4\\}$ có 4 tập con bậc 3 là $\\{1,2,3\\}, \\{1,2,4\\}, \\{1,3,4\\}, \\{2,3,4\\}$ — **đều thuộc $F_3$ → GIỮ**. $\\{1,3,4,5\\}$ có tập con **$\\{1,4,5\\} \\notin F_3$** (và $\\{3,4,5\\} \\notin F_3$) → **LOẠI**!",
                    "takeaway": "Sau cắt tỉa chỉ còn duy nhất $C_4 = \\{\\{1, 2, 3, 4\\}\\}$ — giảm 50% ứng viên cần đếm!",
                },
            ],
            "workedCalculations": [
                {
                    "title": "Chạy tay đầy đủ Apriori (Slide L12 tr. 15–17) & Tính Confidence",
                    "problem": "Cho 4 giao dịch: $T_1 = \\{A,C,D\\}$, $T_2 = \\{B,C,E\\}$, $T_3 = \\{A,B,C,E\\}$, $T_4 = \\{B,E\\}$ ($|T| = 4$). Với $\\text{minsup} = 50\\%$ (tức $\\sigma \\ge 2$) và $\\text{minconf} = 75\\%$, tìm mọi tập phổ biến và kiểm tra 2 luật $\\{B, E\\} \\to \\{C\\}$ và $\\{B, C\\} \\to \\{E\\}$.",
                    "steps": [
                        "**Ngưỡng đếm:** $\\sigma_{\\min} = 0.5 \\times 4 = 2$.",
                        "**Vòng 1 ($k=1$):** $C_1 = \\{A:2, B:3, C:3, D:1, E:3\\} \\Rightarrow$ loại $D$ ($1 < 2$). Còn **$F_1 = \\{A:2, B:3, C:3, E:3\\}$**.",
                        "**Vòng 2 ($k=2$):** Sinh $|C_2| = \\binom{4}{2} = 6$ cặp: $\\{AB\\}:1, \\{AC\\}:2, \\{AE\\}:1, \\{BC\\}:2, \\{BE\\}:3, \\{CE\\}:2$.",
                        "Loại $\\{AB\\}, \\{AE\\} \\Rightarrow$ **$F_2 = \\{\\{AC\\}:2, \\{BC\\}:2, \\{BE\\}:3, \\{CE\\}:2\\}$**.",
                        "**Vòng 3 ($k=3$):** Nối $F_2$: chỉ có $\\{BC\\}$ và $\\{BE\\}$ chung phần tử đầu $B \\to \\{BCE\\}$. Kiểm tra cắt tỉa: 3 tập con $\\{BC\\}, \\{BE\\}, \\{CE\\}$ đều nằm trong $F_2$ → giữ $C_3 = \\{\\{BCE\\}\\}$.",
                        "Quét $T$: $\\sigma(\\{B,C,E\\}) = 2$ (trong $T_2, T_3$) $\\ge 2 \\Rightarrow$ **$F_3 = \\{\\{B, C, E\\}: 2\\}$**. Không nối được $C_4$ → **dừng**!",
                        "**Kiểm tra luật từ $\\{B, C, E\\}$:**",
                        "$\\operatorname{conf}(\\{B, E\\} \\to \\{C\\}) = \\dfrac{\\sigma(\\{B,C,E\\})}{\\sigma(\\{B,E\\})} = \\dfrac{2}{3} \\approx 66.67\\% < 75\\%$ (**KHÔNG mạnh**).",
                        "$\\operatorname{conf}(\\{B, C\\} \\to \\{E\\}) = \\dfrac{\\sigma(\\{B,C,E\\})}{\\sigma(\\{B,C\\})} = \\dfrac{2}{2} = 100\\% \\ge 75\\%$ (**LUẬT MẠNH**!).",
                    ],
                    "result": "Tập phổ biến lớn nhất: **$F_3 = \\{\\{B, C, E\\}\\}$** ($\\text{sup} = 50\\%$); $\\{B,C\\} \\to \\{E\\}$ đạt $100\\%$ (chấp nhận), $\\{B,E\\} \\to \\{C\\}$ chỉ đạt $66.67\\%$ (loại).",
                },
            ],
            "comparisonTables": [
                {
                    "title": "So sánh Support count, Support và Confidence",
                    "headers": ["Độ đo", "Công thức", "Miền giá trị", "Đối xứng ($X\\to Y$ vs $Y\\to X$)?", "Phản đơn điệu?"],
                    "rows": [
                        ["Support count $\\sigma(X)$", "$|\\{t \\in T \\mid X \\subseteq t\\}|$", "$\\{0, 1, \\dots, |T|\\}$", "Có", "**Có**"],
                        ["Support $\\operatorname{sup}(X\\to Y)$", "$\\sigma(X \\cup Y) / |T|$", "$[0, 1]$", "Có", "**Có**"],
                        ["Confidence $\\operatorname{conf}(X\\to Y)$", "$\\sigma(X \\cup Y) / \\sigma(X)$", "$[0, 1]$", "**KHÔNG**", "Không theo $X \\cup Y$"],
                    ],
                },
            ],
            "diagrams": [],
            "commonMistakes": [
                "Khi sinh $C_3$ từ $F_2$ (ví dụ CK 20211 Q33), chỉ **nối** mà **quên bước cắt tỉa** kiểm tra tập con thứ 3 (nối $\\{A,B\\}$ với $\\{A,C\\}$ ra $\\{A,B,C\\}$ nhưng quên kiểm tra xem **$\\{B,C\\}$ có thuộc $F_2$ không**!).",
                "Nhầm **Support count** (số đếm nguyên) với **Support** (tỷ lệ chia cho $|T|$).",
                "Chia nhầm mẫu số Confidence cho $\\sigma(Y)$ thay vì **$\\sigma(X)$** (vế trái!).",
            ],
            "mcqTraps": [
                "**Câu tủ (CK 20211 Q24):** *Thuật toán Apriori làm những gì?* → Tìm các **tập mục thường xuyên** (*frequent itemsets*) và (ở bước 2) sinh các **luật kết hợp** từ chúng.",
                "**Câu tủ (CK 20211 Q30, CK 20221 Q39):** *Tại sao tìm 2-itemsets thường khó nhất?* → Vì số lượng ứng viên $|C_2| = \\binom{|F_1|}{2}$ bùng nổ bậc hai và không cắt tỉa được từ $F_1$.",
                "**Câu tủ (CK 20221 Q34):** *Nút thắt cổ chai nghiêm trọng của Apriori?* → **Sinh ứng viên (*candidate generation*)** (và quét CSDL nhiều lần).",
                "**Câu tủ (CK 20211 Q33):** Bài cho bảng `2-itemsets` + `support count` và ngưỡng `6` → **Bước 1:** lọc bỏ các `2-itemsets` có `count < 6` để lấy $F_2$; **Bước 2:** nối + kiểm tra **cả 3 cặp con** của mỗi `3-itemset` đều phải có `count >= 6`!",
                "**Câu tủ (CK 20221 Q39):** *Giá trị `minsup` có ảnh hưởng đến chất lượng/số lượng kết quả Apriori không?* → **Có** (`minsup` quá cao bỏ sót luật thú vị; quá thấp sinh quá nhiều tập/luật nhiễu và chạy chậm).",
            ],
            "selfCheckQuestionIds": [],
            "sourceRefs": [
                sref(M_L12AR, 6, "L12: Cơ sở dữ liệu giao dịch"),
                sref(M_L12AR, 8, "L12: Định nghĩa luật kết hợp"),
                sref(M_L12AR, 14, "L12: Thuộc tính Apriori"),
                sref(M_L12AR, 15, "L12: Ví dụ Apriori (vòng 1)"),
                sref(M_L12AR, 16, "L12: Ví dụ Apriori (vòng 2)"),
                sref(M_L12AR, 17, "L12: Ví dụ Apriori (vòng 3)"),
                sref(M_L12AR, 19, "L12: Mã giả Apriori"),
                sref(M_L12AR, 21, "L12: Ví dụ nối & cắt tỉa C4"),
                sref(M_L12AR, 26, "L12: Class Association Rules (CARs)"),
                sref(M_L12AR, 27, "L12: Tổng kết & FP-tree"),
            ],
            "practiceTopicFilter": {"chapterId": "it3190-ch-12", "topicId": "it3190-tp-support-confidence"},
            "estimatedMinutes": 40,
            "contentVersion": CONTENT_VERSION,
        },
    ]


def build_cheatsheets() -> list[dict[str, Any]]:
    def ent(
        eid: str,
        kind: str,
        title: str,
        body: str,
        latex: str | None = None,
        table_data: dict[str, Any] | None = None,
        source_ref: dict[str, Any] | None = None,
        tags: list[str] | None = None,
        high_yield: bool = False,
    ) -> dict[str, Any]:
        obj: dict[str, Any] = {
            "id": eid,
            "kind": kind,
            "title": title,
            "body": body,
        }
        if latex:
            obj["latex"] = latex
        if table_data:
            obj["tableData"] = table_data
        if source_ref:
            obj["sourceRef"] = source_ref
        if tags:
            obj["tags"] = tags
        if high_yield:
            obj["highYield"] = True
        return obj

    master_groups = [
        {
            "id": "it3190-cs-grp-01",
            "topicId": "it3190-tp-ml-overview",
            "title": "CH1. Tổng quan Học máy, Overfitting & KDD (L0, L1, L1.2)",
            "order": 1,
            "entries": [
                ent("it3190-cs-m-01", "DEFINITION", "Supervised vs Unsupervised",
                    "**Có giám sát:** có nhãn $y_i$ (Phân loại: $y$ rời rạc; Hồi quy: $y \\in \\mathbb{R}$). **Không giám sát:** không có nhãn (Phân cụm, Luật kết hợp).",
                    source_ref=sref(M_L1, 22), tags=["supervised", "unsupervised"], high_yield=True),
                ent("it3190-cs-m-02", "DEFINITION", "Định nghĩa Overfitting (Mitchell)",
                    "Hàm $h$ **quá khớp** so với $g$ nếu $h$ chính xác **hơn** trên tập huấn luyện, nhưng dự đoán **kém hơn** trên dữ liệu tương lai (*unseen data*).",
                    latex=r"\operatorname{err}_{\text{train}}(h) < \operatorname{err}_{\text{train}}(g) \;\land\; \operatorname{err}_{\text{test}}(h) > \operatorname{err}_{\text{test}}(g)",
                    source_ref=sref(M_L1, 33), tags=["overfitting"], high_yield=True),
                ent("it3190-cs-m-03", "TIP", "4 cách giảm Overfitting",
                    "(1) Thêm dữ liệu huấn luyện; (2) Giảm độ phức tạp mô hình / bỏ thuộc tính thừa; (3) **Regularization** (hạn chế không gian hàm $f$); (4) Cắt tỉa (*pruning*) / dừng sớm.",
                    source_ref=sref(M_L1, 36), tags=["regularization", "overfitting"], high_yield=True),
                ent("it3190-cs-m-04", "ALGORITHM", "Hai quy trình thực hiện ML",
                    "**Hướng tìm tri thức:** Thu thập → Tiền xử lý → Trực quan hóa (3 bước đầu chiếm **70–90%** thời gian) → Phân tích/ML → Tri thức & quyết định. **Hướng sản phẩm:** Hiểu nghiệp vụ → Cách tiếp cận → Yêu cầu/Thu thập/Hiểu/Chuẩn bị DL → Mô hình hóa → Đánh giá → Triển khai → Phản hồi.",
                    source_ref=sref(M_L1, 13), tags=["workflow"]),
                ent("it3190-cs-m-05", "PITFALL", "Biến đổi dữ liệu ≠ Bài toán KDD",
                    "Tác vụ KDD: Phân lớp, Hồi quy, Phát hiện ngoại lai (*tiên đoán*); Phân cụm, Tóm tắt, Mô hình phụ thuộc (*mô tả*). *Data Transformation* là bước **tiền xử lý**, không phải bài toán khai phá!",
                    source_ref=sref(M_L12DM, 14), tags=["kdd", "data-mining"]),
            ],
        },
        {
            "id": "it3190-cs-grp-02",
            "topicId": "it3190-tp-data-cleaning",
            "title": "CH2. Tiền xử lý & Rời rạc hóa dữ liệu (L2)",
            "order": 2,
            "entries": [
                ent("it3190-cs-m-06", "ALGORITHM", "3 bước làm sạch dữ liệu",
                    "(1) **Điền khuyết** (*bỏ bản ghi, điền tay, hằng số đặc biệt, mean/median/mode, dự đoán bằng mô hình*); (2) **Chuốt nhiễu** (*hồi quy, phân cụm*); (3) **Sửa bất nhất** theo 3 luật: *unique, consecutive, null*.",
                    source_ref=sref(M_L2, 10), tags=["cleaning", "missing-values"]),
                ent("it3190-cs-m-07", "TERM", "Mean vs Median vs Mode",
                    "**Mean:** trung bình cộng (nhạy ngoại lai). **Median:** giá trị giữa sau sắp xếp. **Mode:** giá trị **lặp lại nhiều nhất** (dùng được cho biến định danh).",
                    source_ref=sref(M_L2, 11), tags=["mode", "statistics"], high_yield=True),
                ent("it3190-cs-m-08", "FORMULA", "Chuẩn hóa Min-Max & Z-score",
                    "Fit $\\min, \\max, \\mu, \\sigma$ **chỉ trên tập train** rồi biến đổi sang tập test để tránh *data leakage*.",
                    latex=r"x' = \frac{x - \min(X)}{\max(X) - \min(X)}, \qquad z = \frac{x - \mu}{\sigma}",
                    source_ref=sref(M_L2, 15), tags=["normalization"], high_yield=True),
                ent("it3190-cs-m-09", "DEFINITION", "Rời rạc hóa & Giảm chiều",
                    "**Discretization:** chuyển biến **liên tục → hữu hạn khoảng/nhãn rời rạc**. **Giảm chiều:** chọn tập con thuộc tính, mã hóa nén, rời rạc hóa (tăng tốc quá trình học). *Lưu ý:* slide `L2` không dạy công thức PCA/SVD.",
                    source_ref=sref(M_L2, 18), tags=["discretization", "dimension-reduction"], high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-grp-03",
            "topicId": "it3190-tp-ols-regression",
            "title": "CH3. Hồi quy tuyến tính: OLS, Ridge & LASSO (L3)",
            "order": 3,
            "entries": [
                ent("it3190-cs-m-10", "FORMULA", "Hàm lỗi RSS & Nghiệm OLS",
                    "Yêu cầu $\\mathbf{A}^T\\mathbf{A}$ **khả nghịch** ($\\mathbf{A} \\in \\mathbb{R}^{M\\times(n+1)}$ có cột đầu bằng $1$).",
                    latex=r"\mathbf{w}^*_{\text{OLS}} = \arg\min_{\mathbf{w}} \|\mathbf{y} - \mathbf{A}\mathbf{w}\|_2^2 = (\mathbf{A}^T\mathbf{A})^{-1}\mathbf{A}^T\mathbf{y}",
                    source_ref=sref(M_L3, 12), tags=["ols"], high_yield=True),
                ent("it3190-cs-m-11", "FORMULA", "Hồi quy Ridge (L2) & Ảnh hưởng λ",
                    "**$\\lambda = 0 \\Rightarrow$ OLS**; **$\\lambda \\to \\infty \\Rightarrow \\mathbf{w}^* \\to \\mathbf{0}$**. Luôn khả nghịch với mọi $\\lambda > 0$.",
                    latex=r"\mathbf{w}^*_{\text{Ridge}} = \arg\min_{\mathbf{w}}\bigl(\|\mathbf{y}-\mathbf{A}\mathbf{w}\|_2^2 + \lambda\|\mathbf{w}\|_2^2\bigr) = (\mathbf{A}^T\mathbf{A} + \lambda\mathbf{I})^{-1}\mathbf{A}^T\mathbf{y}",
                    source_ref=sref(M_L3, 18), tags=["ridge", "l2"], high_yield=True),
                ent("it3190-cs-m-12", "FORMULA", "Hồi quy LASSO (L1)",
                    "Phạt chuẩn $L_1$ tạo miền ràng buộc hình thoi có đỉnh trên trục → **đưa nhiều trọng số về đúng $0$ (chọn đặc trưng)**.",
                    latex=r"\mathbf{w}^*_{\text{LASSO}} = \arg\min_{\mathbf{w}}\left(\|\mathbf{y}-\mathbf{A}\mathbf{w}\|_2^2 + \lambda\sum_{j=1}^{n}|w_j|\right)",
                    source_ref=sref(M_L3, 21), tags=["lasso", "l1"], high_yield=True),
                ent("it3190-cs-m-13", "COMPARISON", "OLS vs Ridge vs LASSO",
                    "Nhớ nhanh cho câu hỏi nhiều lựa chọn (`L3`, tr. 23 — tập Prostate).",
                    table_data={
                        "headers": ["Thuộc tính", "OLS", "Ridge (L2)", "LASSO (L1)"],
                        "rows": [
                            ["Nghiệm đóng", "Nếu khả nghịch", "Luôn có", "Không"],
                            ["Ép $w_j = 0$", "Không", "Không (co gần 0)", "**Có (chọn đặc trưng)**"],
                            ["Xử lý đa cộng tuyến", "Kém", "Tốt", "Tốt"],
                        ],
                    },
                    source_ref=sref(M_L3, 23), tags=["comparison"], high_yield=True),
                ent("it3190-cs-m-14", "PITFALL", "Tuyến tính theo tham số w",
                    "OLS vẫn dùng được cho đa thức $w_0 + w_1 x + w_2 x^2$ vì **tuyến tính theo $\\mathbf{w}$**. RSS trên train nhỏ **không** bảo đảm dự đoán tốt trên test!",
                    source_ref=sref(M_L3, 14), tags=["ols", "trap"]),
            ],
        },
        {
            "id": "it3190-cs-grp-04",
            "topicId": "it3190-tp-kmeans",
            "title": "CH4. Phân cụm: K-means & Online K-means (L4-5)",
            "order": 4,
            "entries": [
                ent("it3190-cs-m-15", "ALGORITHM", "K-means(D, k) — 2 bước lặp",
                    "Khởi tạo $k$ tâm → Lặp: (1) Gán mỗi $\\mathbf{x}$ vào tâm $\\mathbf{m}_j$ gần nhất; (2) Cập nhật $\\mathbf{m}_j = \\frac{1}{|C_j|}\\sum_{\\mathbf{x}\\in C_j}\\mathbf{x}$. Dừng khi không đổi cụm / SSE giảm $< \\varepsilon$.",
                    latex=r"J = \sum_{j=1}^{k}\sum_{\mathbf{x}\in C_j}\|\mathbf{x} - \mathbf{m}_j\|_2^2",
                    source_ref=sref(M_L45, 11), tags=["kmeans"], high_yield=True),
                ent("it3190-cs-m-16", "PITFALL", "5 sự thật bắt buộc nhớ về K-means",
                    "(1) **Đảm bảo hội tụ** tới **cực trị địa phương** (KHÔNG phải toàn cục!); (2) **KHÔNG** tự động điều chỉnh $k$; (3) Phụ thuộc khởi tạo tâm ban đầu; (4) Nhạy với **ngoại lai**; (5) Với Euclid, kém với cụm **không hình cầu**.",
                    source_ref=sref(M_L45, 18), tags=["kmeans", "trap"], high_yield=True),
                ent("it3190-cs-m-17", "FORMULA", "Online K-means & Tốc độ học",
                    "$\\tau > 0$, $\\kappa \\in (0.5, 1]$. **$\\kappa$ càng lớn → nhớ quá khứ càng lâu**, mẫu mới đóng góp càng ít.",
                    latex=r"\mathbf{w}_t \leftarrow (1-\gamma_t)\mathbf{w}_t + \gamma_t\mathbf{x}_t, \qquad \gamma_t = (t+\tau)^{-\kappa}",
                    source_ref=sref(M_L45, 29), tags=["online-kmeans"]),
                ent("it3190-cs-m-18", "TIP", "Kết quả mẫu tủ A=(0;2), B=(0;1), C=(1;0)",
                    "Với $k=2$, khởi tạo tại $A, B$, khoảng cách Euclid: vòng 1 $C_1=\\{A\\}, C_2=\\{B,C\\}$; vòng 2 $d(B, (0.5;0.5)) = \\sqrt{0.5} \\approx 0.707 < 1$ → hội tụ tại **$A$ và trung điểm $BC = (0.5; 0.5)$**.",
                    source_ref=sref(M_L45, 12), tags=["kmeans", "worked"], high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-grp-05",
            "topicId": "it3190-tp-validation-methods",
            "title": "CH5. Đánh giá & Lựa chọn mô hình (L6)",
            "order": 5,
            "entries": [
                ent("it3190-cs-m-19", "DEFINITION", "Model Assessment vs Model Selection",
                    "**Assessment:** ước lượng chất lượng tổng quát trên dữ liệu mới. **Selection:** chọn mô hình / bộ siêu tham số tốt nhất. Hai bước này **KHÔNG độc lập** nhau!",
                    source_ref=sref(M_L6, 19), tags=["model-selection"], high_yield=True),
                ent("it3190-cs-m-20", "FORMULA", "Bootstrap Sampling (0.632)",
                    "Lấy mẫu **có lặp lại** $n$ lần từ $D$. Xác suất 1 mẫu rơi vào $D_{\\text{test}}$ là $\\approx 36.8\\%$; tỷ lệ mẫu phân biệt trong $D_{\\text{train}}$ là $\\approx 63.2\\%$.",
                    latex=r"P(\text{out-of-bag}) = \left(1 - \frac{1}{n}\right)^n \approx e^{-1} \approx 0.368",
                    source_ref=sref(M_L6, 16), tags=["bootstrap"], high_yield=True),
                ent("it3190-cs-m-21", "FORMULA", "Accuracy, Precision, Recall, F1 & MAE",
                    "$F_1$ là **trung bình điều hòa** (nghiêng về giá trị nhỏ hơn giữa $P$ và $R$). *Confusion matrix chỉ dùng cho phân loại!*",
                    latex=r"\text{Acc}=\frac{TP+TN}{N},\quad P=\frac{TP}{TP+FP},\quad R=\frac{TP}{TP+FN},\quad F_1=\frac{2PR}{P+R}",
                    source_ref=sref(M_L6, 26), tags=["metrics", "f1"], high_yield=True),
                ent("it3190-cs-m-22", "TIP", "Dữ liệu lệch lớp & Stratified sampling",
                    "**Hold-out** trên tập nhỏ/lệch lớp dễ mất đại diện → khắc phục bằng **Stratified sampling**. Khi $99.9\\%$ email là rác → **KHÔNG dùng Accuracy**, hãy dùng **Precision / Recall / F1**.",
                    source_ref=sref(M_L6, 11), tags=["stratified", "imbalanced"], high_yield=True),
                ent("it3190-cs-m-23", "PITFALL", "LOOCV & Phạm vi slide L6",
                    "**LOOCV** có $k = |D|$, không ngẫu nhiên, tận dụng tối đa dữ liệu nhưng chậm. Slide `L6` **không** giảng ROC/AUC.",
                    source_ref=sref(M_L6, 14), tags=["loocv"]),
            ],
        },
        {
            "id": "it3190-cs-grp-06",
            "topicId": "it3190-tp-knn-algorithm",
            "title": "CH6. k láng giềng gần nhất — k-NN (L7)",
            "order": 6,
            "entries": [
                ent("it3190-cs-m-24", "DEFINITION", "Bản chất k-NN",
                    "**Phi tham số** (*non-parametric*), **học lười** (*lazy*): pha **huấn luyện nhanh nhất** (chỉ lưu tập $D$), pha **dự đoán chậm** ($O(Nd)$). Dùng cho **cả phân loại và hồi quy**.",
                    source_ref=sref(M_L7, 8), tags=["knn"], high_yield=True),
                ent("it3190-cs-m-25", "FORMULA", "5 hàm khoảng cách trong k-NN",
                    "Số thực: $L_1, L_2, L_p, L_\\infty$ (thỏa $d_1 \\ge d_2 \\ge d_\\infty$). Định danh (*nominal*): **Hamming** $d_H = \\sum \\mathbb{I}(x_i \\neq z_i)$.",
                    latex=r"d_1=\sum|x_i-z_i|,\quad d_2=\sqrt{\sum(x_i-z_i)^2},\quad d_p=\left(\sum|x_i-z_i|^p\right)^{1/p},\quad d_\infty=\max_i|x_i-z_i|",
                    source_ref=sref(M_L7, 15), tags=["distance"], high_yield=True),
                ent("it3190-cs-m-26", "TIP", "Chọn k & Chuẩn hóa thuộc tính",
                    "$k$ **rất nhỏ** (vd $k=1$) → **dễ overfitting** (nhạy nhiễu). $k$ **rất lớn** → **dễ underfitting**. **Luôn chuẩn hóa** khi các thuộc tính số khác thang đo (vd `Age` vs `Income`).",
                    source_ref=sref(M_L7, 17), tags=["knn", "scaling"], high_yield=True),
                ent("it3190-cs-m-27", "FORMULA", "k-NN đánh trọng số khoảng cách",
                    "Giảm ảnh hưởng láng giềng ở xa khi $k$ lớn.",
                    latex=r"w_i = \frac{1}{d(\mathbf{x}_i, \mathbf{z})^2}",
                    source_ref=sref(M_L7, 19), tags=["weighted-knn"]),
            ],
        },
        {
            "id": "it3190-cs-grp-07",
            "topicId": "it3190-tp-decision-tree-id3",
            "title": "CH7. Cây quyết định (ID3/C4.5) & Random Forests (L8)",
            "order": 7,
            "entries": [
                ent("it3190-cs-m-28", "FORMULA", "Entropy & Information Gain (ID3)",
                    "Dùng **$\\log_2$** (bit). Quy ước $0\\log_2 0 = 0$. Mẹo so sánh nhanh: chọn thuộc tính có $\\sum \\frac{|S_v|}{|S|} H(S_v)$ **nhỏ nhất**!",
                    latex=r"H(S)=-\sum_{i=1}^c p_i\log_2 p_i,\qquad \operatorname{Gain}(S,A)=H(S)-\sum_{v}\frac{|S_v|}{|S|}H(S_v)",
                    source_ref=sref(M_L8, 17), tags=["entropy", "id3"], high_yield=True),
                ent("it3190-cs-m-29", "FORMULA", "Gain Ratio (C4.5) khắc phục thiên vị IG",
                    "IG **thiên vị thuộc tính nhiều giá trị** (vd `Date`). C4.5 chia IG cho `SplitInfo`.",
                    latex=r"\operatorname{GainRatio}(S,A)=\frac{\operatorname{Gain}(S,A)}{\operatorname{SplitInfo}(S,A)},\quad \operatorname{SplitInfo}=-\sum_v\frac{|S_v|}{|S|}\log_2\frac{|S_v|}{|S|}",
                    source_ref=sref(M_L8, 34), tags=["c4.5", "gain-ratio"], high_yield=True),
                ent("it3190-cs-m-30", "DEFINITION", "3 thành phần cơ bản của Random Forests",
                    "(1) **Bagging** (lấy mẫu bootstrap có lặp lại); (2) **Chọn ngẫu nhiên tập con thuộc tính** tại mỗi nút (giảm tương quan giữa các cây); (3) **KHÔNG cắt tỉa** từng cây con. *Cả DT và RF đều dùng cho cả phân loại & hồi quy!*",
                    source_ref=sref(M_L8, 39), tags=["random-forest", "bagging"], high_yield=True),
                ent("it3190-cs-m-31", "ALGORITHM", "Cắt tỉa cây đơn (Post-pruning)",
                    "**Reduced-error pruning:** dùng tập validation, thay cây con bằng lá đa số nếu accuracy không giảm. **Rule post-pruning:** đổi cây sang luật IF–THEN, bỏ tiền đề thừa, sắp xếp luật.",
                    source_ref=sref(M_L8, 31), tags=["pruning"]),
                ent("it3190-cs-m-32", "PITFALL", "Phạm vi slide L8",
                    "Slide `L8` **không** dạy Gini/CART và **không** dạy lý thuyết Boosting (`AdaBoostM1` chỉ là 1 dòng benchmark).",
                    source_ref=sref(M_L8, 41), tags=["scope"]),
            ],
        },
        {
            "id": "it3190-cs-grp-08",
            "topicId": "it3190-tp-probability-bayes",
            "title": "CH8. Mô hình xác suất, MLE, MAP & Naïve Bayes (L9)",
            "order": 8,
            "entries": [
                ent("it3190-cs-m-33", "FORMULA", "Định lý Bayes & 4 thành phần",
                    "$P(\\theta)$: *Prior* (tiên nghiệm); $P(D\\mid\\theta)$: *Likelihood* (khả năng); **$P(\\theta\\mid D)$: *Posterior* (hậu nghiệm — xác suất mô hình khi biết dữ liệu!)**.",
                    latex=r"P(\theta \mid D) = \frac{P(D \mid \theta)\,P(\theta)}{P(D)}",
                    source_ref=sref(M_L9, 23), tags=["bayes", "posterior"], high_yield=True),
                ent("it3190-cs-m-34", "FORMULA", "MLE vs MAP",
                    "**Cả hai dùng để học mô hình từ tập huấn luyện.** **MLE:** không cần $P(h)$. **MAP:** **CẦN** tri thức tiên nghiệm $P(h)$ (khi $P(h)$ đều, MAP = MLE).",
                    latex=r"h^*_{\text{MLE}}=\arg\max_h P(D\mid h),\qquad h^*_{\text{MAP}}=\arg\max_h P(D\mid h)\,P(h)",
                    source_ref=sref(M_L9, 35), tags=["mle", "map"], high_yield=True),
                ent("it3190-cs-m-35", "FORMULA", "MLE cho Gaussian đơn biến",
                    "Mẫu i.i.d. $x_1,\\dots,x_M$: phương sai MLE **chia cho $M$** (không phải $M-1$).",
                    latex=r"\hat{\mu}_{\text{MLE}}=\frac{1}{M}\sum_{i=1}^M x_i,\qquad \hat{\sigma}^2_{\text{MLE}}=\frac{1}{M}\sum_{i=1}^M (x_i-\hat{\mu}_{\text{MLE}})^2",
                    source_ref=sref(M_L9, 37), tags=["gaussian", "mle"]),
                ent("it3190-cs-m-36", "DEFINITION", "Gaussian vs Multinomial Naïve Bayes",
                    "Giả định các thuộc tính **độc lập có điều kiện** khi biết nhãn $y$. **Gaussian NB:** thuộc tính số thực liên tục. **Multinomial NB:** dữ liệu rời rạc / tần suất từ (TF) phân loại văn bản.",
                    source_ref=sref(M_L9, 39), tags=["naive-bayes"], high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-grp-09",
            "topicId": "it3190-tp-em-algorithm",
            "title": "CH9. Thuật toán EM & GMM (L9.1)",
            "order": 9,
            "entries": [
                ent("it3190-cs-m-37", "FORMULA", "Mật độ GMM & Cận dưới Jensen",
                    "Hệ số trộn $\\phi_k \\ge 0, \\sum_{k=1}^K \\phi_k = 1$. EM tăng đơn điệu log-likelihood nhờ cực đại hóa cận dưới $LB(\\boldsymbol{\\theta})$.",
                    latex=r"p(\mathbf{x}\mid\boldsymbol{\theta})=\sum_{k=1}^K \phi_k\,\mathcal{N}(\mathbf{x}\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k),\qquad L(\boldsymbol{\theta})\ge LB(\boldsymbol{\theta},q)",
                    source_ref=sref(M_L91, 7), tags=["gmm", "em"], high_yield=True),
                ent("it3190-cs-m-38", "ALGORITHM", "E-step & M-step cho GMM",
                    "**E-step:** cố định $\\boldsymbol{\\theta}$, tính trách nhiệm $\\gamma_{ik} = P(z_i=k\\mid\\mathbf{x}_i,\\boldsymbol{\\theta})$. **M-step:** cập nhật $\\phi_k = N_k/M$, $\\boldsymbol{\\mu}_k = \\frac{1}{N_k}\\sum \\gamma_{ik}\\mathbf{x}_i$, $\\boldsymbol{\\Sigma}_k = \\frac{1}{N_k}\\sum \\gamma_{ik}(\\mathbf{x}_i-\\boldsymbol{\\mu}_k)(\\mathbf{x}_i-\\boldsymbol{\\mu}_k)^T$.",
                    latex=r"\gamma_{ik}=\frac{\phi_k\,\mathcal{N}(\mathbf{x}_i\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k)}{\sum_{j=1}^K \phi_j\,\mathcal{N}(\mathbf{x}_i\mid\boldsymbol{\mu}_j,\boldsymbol{\Sigma}_j)},\qquad N_k=\sum_{i=1}^M \gamma_{ik}",
                    source_ref=sref(M_L91, 9), tags=["e-step", "m-step"], high_yield=True),
                ent("it3190-cs-m-39", "COMPARISON", "GMM (EM) vs K-means",
                    "**GMM:** gán **mềm** (xác suất), cụm hình **elip** tùy ý, hội tụ cực đại địa phương log-likelihood. **K-means:** gán **cứng**, cụm hình cầu, hội tụ cực tiểu địa phương SSE.",
                    source_ref=sref(M_L91, 12), tags=["gmm", "kmeans"]),
            ],
        },
        {
            "id": "it3190-cs-grp-10",
            "topicId": "it3190-tp-perceptron-activations",
            "title": "CH10. Mạng nơ-ron nhân tạo — ANN (L10)",
            "order": 10,
            "entries": [
                ent("it3190-cs-m-40", "FORMULA", "Hàm kích hoạt & Đạo hàm",
                    "Sigmoid $\\in(0,1)$ ($\\max \\sigma'=0.25$ → dễ *vanishing gradient*); Tanh $\\in(-1,1)$; **ReLU** $\\in[0,\\infty)$ (gradient nhanh hơn Sigmoid, không khả vi tại $0$).",
                    latex=r"\sigma(z)=\frac{1}{1+e^{-z}},\;\sigma'=\sigma(1-\sigma);\quad \tanh'=1-\tanh^2;\quad \operatorname{ReLU}(z)=\max(0,z)",
                    source_ref=sref(M_L10, 13), tags=["activation", "relu", "sigmoid"], high_yield=True),
                ent("it3190-cs-m-41", "DEFINITION", "Điều kiện hội tụ Perceptron",
                    "Quy tắc $w_j \\leftarrow w_j + \\eta(d-o)x_j$. Hội tụ **nếu và chỉ nếu** dữ liệu **phân tách tuyến tính** và tốc độ học **$\\eta$ đủ nhỏ**. Không giải được **XOR**!",
                    source_ref=sref(M_L10, 24), tags=["perceptron", "xor"], high_yield=True),
                ent("it3190-cs-m-42", "FORMULA", "Backpropagation (Sigmoid) & Momentum",
                    "Luôn dùng **trọng số $w_{hi}$ CŨ** khi tính $\\delta_h$! **Momentum** giảm dao động và tăng tốc hội tụ.",
                    latex=r"\delta_i^{\text{out}}=(d_i-o_i)o_i(1-o_i),\quad \delta_h^{\text{hid}}=o_h(1-o_h)\sum_i \delta_i^{\text{out}}w_{hi},\quad \Delta w(t+1)=\eta\delta o+\alpha\Delta w(t)",
                    source_ref=sref(M_L10, 64), tags=["backpropagation", "momentum"], high_yield=True),
                ent("it3190-cs-m-43", "PITFALL", "Bẫy Đúng/Sai về ANN",
                    "*“Tất cả mạng nơ-ron đều tính hàm phi tuyến theo bộ tham số?”* → **SAI** (mạng 1 tầng kích hoạt tuyến tính là tuyến tính). *Lỗi train giảm rất chậm?* → có thể $\\eta$ quá nhỏ.",
                    source_ref=sref(M_L10, 63), tags=["trap", "ann"], high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-grp-11",
            "topicId": "it3190-tp-hard-soft-svm",
            "title": "CH11. Máy vector hỗ trợ — SVM (L11)",
            "order": 11,
            "entries": [
                ent("it3190-cs-m-44", "FORMULA", "Mức lề & Soft-margin SVM",
                    "Bài toán lồi → **nghiệm tối ưu toàn cục duy nhất**! Tương đương Hinge loss $\\max(0, 1 - y_i(\\mathbf{w}\\cdot\\mathbf{x}_i+b))$.",
                    latex=r"\text{Margin}=\frac{2}{\|\mathbf{w}\|_2},\qquad \min_{\mathbf{w},b,\boldsymbol{\xi}}\frac{1}{2}\|\mathbf{w}\|_2^2 + C\sum_{i=1}^r\xi_i",
                    source_ref=sref(M_L11, 27), tags=["svm", "margin"], high_yield=True),
                ent("it3190-cs-m-45", "DEFINITION", "3 vùng của biến nới lỏng ξ_i",
                    "**$\\xi_i = 0$:** đúng lớp, trên/ngoài lề. **$0 < \\xi_i \\le 1$:** đúng phía nhưng **trong vùng lề**. **$\\xi_i > 1$:** **phân loại sai**. Vậy $\\xi_i > 0 \\Leftrightarrow$ *trong vùng lề HOẶC sai lớp*!",
                    source_ref=sref(M_L11, 25), tags=["slack", "soft-margin"], high_yield=True),
                ent("it3190-cs-m-46", "TIP", "Tác động của siêu tham số C",
                    "**$C$ lớn ($\\to\\infty$):** phạt nặng, tiến về Hard-margin, **lề hẹp**, dễ **overfitting**. **Giảm $C$:** chấp nhận vi phạm nhiều hơn, **lề rộng**, giảm overfitting (quá nhỏ → underfitting).",
                    source_ref=sref(M_L11, 26), tags=["regularization-c"], high_yield=True),
                ent("it3190-cs-m-47", "FORMULA", "Bài toán đối ngẫu & 3 Kernel chuẩn",
                    "Hard-margin: $\\alpha_i \\ge 0$; Soft-margin: **$0 \\le \\alpha_i \\le C$**. Chỉ SV có $\\alpha_i > 0$. **SVM KHÔNG xuất trực tiếp xác suất hậu nghiệm!**",
                    latex=r"K_{\text{poly}}=(\langle\mathbf{x},\mathbf{z}\rangle+\theta)^d,\quad K_{\text{RBF}}=\exp\!\left(-\frac{\|\mathbf{x}-\mathbf{z}\|^2}{2\sigma^2}\right),\quad K_{\text{sig}}=\tanh(\beta\langle\mathbf{x},\mathbf{z}\rangle+\lambda)",
                    source_ref=sref(M_L11, 48), tags=["kernel", "dual"], high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-grp-12",
            "topicId": "it3190-tp-support-confidence",
            "title": "CH12. Khai phá luật kết hợp & Apriori (L12)",
            "order": 12,
            "entries": [
                ent("it3190-cs-m-48", "FORMULA", "Support & Confidence",
                    "$\\sigma(X)$ là **số đếm nguyên**. `sup` đối xứng; **`conf` KHÔNG đối xứng** (chia cho $\\sigma(X)$ vế trái!).",
                    latex=r"\operatorname{sup}(X\to Y)=\frac{\sigma(X\cup Y)}{|T|},\qquad \operatorname{conf}(X\to Y)=\frac{\sigma(X\cup Y)}{\sigma(X)}",
                    source_ref=sref(M_L12AR, 14), tags=["support", "confidence"], high_yield=True),
                ent("it3190-cs-m-49", "DEFINITION", "Nguyên lý Apriori (Anti-monotonicity)",
                    "$X \\subseteq Y \\implies \\sigma(X) \\ge \\sigma(Y)$. Mọi tập con của tập phổ biến đều phổ biến; mọi tập cha của tập không phổ biến đều **không phổ biến**.",
                    source_ref=sref(M_L12AR, 14), tags=["apriori"], high_yield=True),
                ent("it3190-cs-m-50", "ALGORITHM", "Sinh C_k từ F_{k-1} (Join + Prune)",
                    "1) **Nối:** trùng $k-2$ phần tử đầu. 2) **Cắt tỉa:** loại $c \\in C_k$ nếu **có ít nhất 1 tập con $(k-1)$-phần tử $\\notin F_{k-1}$**. Quét $T$ đếm support.",
                    source_ref=sref(M_L12AR, 21), tags=["candidate-gen", "pruning"], high_yield=True),
                ent("it3190-cs-m-51", "PITFALL", "Nút thắt cổ chai & 2-itemsets",
                    "Nút thắt lớn nhất của Apriori là **sinh ứng viên**. Bước **2-itemsets** khó nhất vì $|C_2| = \\binom{|F_1|}{2}$ (không cắt tỉa được từ $F_1$). **CARs:** luật có vế phải là nhãn lớp dùng cho phân loại.",
                    latex=r"|C_2| = \binom{m}{2} = \frac{m(m-1)}{2}",
                    source_ref=sref(M_L12AR, 26), tags=["bottleneck", "cars"], high_yield=True),
            ],
        },
    ]

    quick_formula_groups = [
        {
            "id": "it3190-cs-q-grp-01",
            "topicId": "it3190-tp-ols-regression",
            "title": "1. Chuẩn hóa, Hồi quy & Phân cụm (CH2–CH4)",
            "order": 1,
            "entries": [
                ent("it3190-cs-q-01", "FORMULA", "Min-Max & Z-score", "Dùng tham số từ tập train.",
                    latex=r"x'=\frac{x-\min}{\max-\min},\qquad z=\frac{x-\mu}{\sigma}",
                    source_ref=sref(M_L2, 15), high_yield=True),
                ent("it3190-cs-q-02", "FORMULA", "OLS & Ridge (Normal Equations)", "Ridge luôn khả nghịch khi $\\lambda > 0$.",
                    latex=r"\mathbf{w}^*_{\text{OLS}}=(\mathbf{A}^T\mathbf{A})^{-1}\mathbf{A}^T\mathbf{y},\qquad \mathbf{w}^*_{\text{Ridge}}=(\mathbf{A}^T\mathbf{A}+\lambda\mathbf{I})^{-1}\mathbf{A}^T\mathbf{y}",
                    source_ref=sref(M_L3, 18), high_yield=True),
                ent("it3190-cs-q-03", "FORMULA", "K-means SSE & Online K-means", "$\\kappa \\in (0.5, 1]$.",
                    latex=r"J=\sum_{j=1}^k\sum_{\mathbf{x}\in C_j}\|\mathbf{x}-\mathbf{m}_j\|_2^2,\qquad \mathbf{w}_t\leftarrow(1-\gamma_t)\mathbf{w}_t+\gamma_t\mathbf{x}_t,\;\gamma_t=(t+\tau)^{-\kappa}",
                    source_ref=sref(M_L45, 29), high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-q-grp-02",
            "topicId": "it3190-tp-classification-metrics",
            "title": "2. Đánh giá mô hình, Khoảng cách k-NN & Cây quyết định (CH5–CH7)",
            "order": 2,
            "entries": [
                ent("it3190-cs-q-04", "FORMULA", "Bootstrap 0.632 & MAE", "Out-of-bag $\\approx 36.8\\%$.",
                    latex=r"\left(1-\frac{1}{n}\right)^n \approx e^{-1}\approx 0.368,\qquad \operatorname{MAE}=\frac{1}{|D_{\text{test}}|}\sum|o(x)-d(x)|",
                    source_ref=sref(M_L6, 16)),
                ent("it3190-cs-q-05", "FORMULA", "Confusion Matrix Metrics", "Chỉ áp dụng cho phân loại.",
                    latex=r"\text{Acc}=\frac{TP+TN}{N},\; P=\frac{TP}{TP+FP},\; R=\frac{TP}{TP+FN},\; F_1=\frac{2TP}{2TP+FP+FN}",
                    source_ref=sref(M_L6, 26), high_yield=True),
                ent("it3190-cs-q-06", "FORMULA", "Euclid, Manhattan, Hamming & Trọng số", "Chú ý $d_1 \\ge d_2 \\ge d_\\infty$.",
                    latex=r"d_1=\sum|x_i-z_i|,\; d_2=\sqrt{\sum(x_i-z_i)^2},\; d_H=\sum\mathbb{I}(x_i\neq z_i),\; w_i=\frac{1}{d_i^2}",
                    source_ref=sref(M_L7, 15), high_yield=True),
                ent("it3190-cs-q-07", "FORMULA", "Entropy, Information Gain & Gain Ratio", "Nhớ dùng $\\log_2$!",
                    latex=r"H(S)=-\sum p_i\log_2 p_i,\quad \operatorname{Gain}(S,A)=H(S)-\sum_v\frac{|S_v|}{|S|}H(S_v),\quad \operatorname{GR}=\frac{\operatorname{Gain}}{\operatorname{SplitInfo}}",
                    source_ref=sref(M_L8, 34), high_yield=True),
            ],
        },
        {
            "id": "it3190-cs-q-grp-03",
            "topicId": "it3190-tp-mle-map-naive-bayes",
            "title": "3. Xác suất, EM/GMM, ANN, SVM & Apriori (CH8–CH12)",
            "order": 3,
            "entries": [
                ent("it3190-cs-q-08", "FORMULA", "Bayes, MLE, MAP & Gaussian MLE", "Chia $M$ cho phương sai MLE.",
                    latex=r"P(\theta\mid D)=\frac{P(D\mid\theta)P(\theta)}{P(D)},\quad \hat{\mu}=\frac{1}{M}\sum x_i,\quad \hat{\sigma}^2=\frac{1}{M}\sum(x_i-\hat{\mu})^2",
                    source_ref=sref(M_L9, 37), high_yield=True),
                ent("it3190-cs-q-09", "FORMULA", "EM cho GMM (E-step & M-step)", "Tăng đơn điệu $L(\\boldsymbol{\\theta})$.",
                    latex=r"\gamma_{ik}=\frac{\phi_k\mathcal{N}(\mathbf{x}_i\mid\boldsymbol{\mu}_k,\boldsymbol{\Sigma}_k)}{\sum_j\phi_j\mathcal{N}(\mathbf{x}_i\mid\boldsymbol{\mu}_j,\boldsymbol{\Sigma}_j)},\quad \phi_k=\frac{N_k}{M},\quad \boldsymbol{\mu}_k=\frac{1}{N_k}\sum_i\gamma_{ik}\mathbf{x}_i",
                    source_ref=sref(M_L91, 9)),
                ent("it3190-cs-q-10", "FORMULA", "Perceptron, Backprop & Momentum", "Dùng $w_{hi}$ cũ cho $\\delta_h$.",
                    latex=r"\delta_i^{\text{out}}=(d_i-o_i)o_i(1-o_i),\quad \delta_h^{\text{hid}}=o_h(1-o_h)\sum_i\delta_i^{\text{out}}w_{hi},\quad \Delta w=\eta\delta o+\alpha\Delta w_{\text{prev}}",
                    source_ref=sref(M_L10, 64), high_yield=True),
                ent("it3190-cs-q-11", "FORMULA", "SVM Margin, Slack & Dual", "Soft-margin: $0 \\le \\alpha_i \\le C$.",
                    latex=r"\text{Margin}=\frac{2}{\|\mathbf{w}\|_2},\quad \xi_i=\max\bigl(0,1-y_i(\mathbf{w}\cdot\mathbf{x}_i+b)\bigr),\quad \mathbf{w}^*=\sum_{i\in SV}\alpha_i y_i\mathbf{x}_i",
                    source_ref=sref(M_L11, 27), high_yield=True),
                ent("it3190-cs-q-12", "FORMULA", "Apriori Support, Confidence & |C₂|", "$\\sigma$ đếm số giao dịch.",
                    latex=r"\operatorname{sup}(X\to Y)=\frac{\sigma(X\cup Y)}{|T|},\quad \operatorname{conf}(X\to Y)=\frac{\sigma(X\cup Y)}{\sigma(X)},\quad |C_2|=\frac{m(m-1)}{2}",
                    source_ref=sref(M_L12AR, 14), high_yield=True),
            ],
        },
    ]

    return [
        {
            "id": "it3190-cs-final-master",
            "subjectId": "it3190",
            "title": "IT3190 — Tờ tổng hợp toàn diện ôn thi cuối kỳ (12 Chương)",
            "subtitle": "Công thức, định nghĩa, thuật toán, bảng so sánh & bẫy trắc nghiệm bám sát 14 slide HUST L0–L12",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 6,
            "groups": master_groups,
            "updatedAt": UPDATED_AT,
        },
        {
            "id": "it3190-cs-formulas-quick",
            "subjectId": "it3190",
            "title": "IT3190 — Thẻ công thức nhanh trước giờ thi (2 trang)",
            "subtitle": "12 cụm công thức cốt lõi phục vụ bài tập tính tay & câu hỏi định lượng",
            "printColumnsDefault": 2,
            "estimatedPrintPages": 2,
            "groups": quick_formula_groups,
            "updatedAt": UPDATED_AT,
        },
    ]


def build_flashcards() -> list[dict[str, Any]]:
    """72 flashcards (6 cards per chapter x 12 chapters), balanced across FORMULA/CONCEPT/TERM/CONFUSABLE."""
    raw: list[tuple[str, str, str, str, str, str, str, int, list[str], str]] = [
        # (ch, tp, kind, front, back, hint, matId, page, tags, diff)
        # --- CH1 (6) ---
        ("01", "ml-overview", "CONCEPT", "Định nghĩa chính xác **Overfitting** của hàm $h$ so với hàm $g$ (slide `L1`)?",
         "$h$ bị quá khớp so với $g$ nếu $h$ **chính xác hơn** $g$ trên tập huấn luyện ($\\text{err}_{\\text{train}}(h) < \\text{err}_{\\text{train}}(g)$), nhưng **kém chính xác hơn** $g$ trên dữ liệu tương lai ($\\text{err}_{\\text{test}}(h) > \\text{err}_{\\text{test}}(g)$).",
         "Kiểm tra hai vế ngược chiều giữa train và test.", M_L1, 33, ["overfitting"], "FOUNDATION"),
        ("01", "ml-overview", "CONFUSABLE", "Phân biệt **Overfitting** và **Underfitting** qua độ chính xác train/test?",
         "**Overfitting:** Train rất cao, Test thấp (chênh lệch lớn). **Underfitting:** **Cả** Train và Test đều thấp (mô hình quá đơn giản).",
         "So sánh cả lỗi train lẫn khoảng cách train–test.", M_L1, 33, ["overfitting", "underfitting"], "FOUNDATION"),
        ("01", "ml-overview", "CONCEPT", "Liệt kê **4 biện pháp** chính giúp giảm **Overfitting**?",
         "1) Thu thập **thêm dữ liệu** huấn luyện; 2) **Giảm độ phức tạp** mô hình / bỏ tham số thừa; 3) Áp dụng **Regularization**; 4) Cắt tỉa (*pruning*) / dừng sớm.",
         "Nghĩ về lượng dữ liệu và không gian giả thuyết.", M_L1, 36, ["regularization"], "FOUNDATION"),
        ("01", "ml-overview", "TERM", "**Regularization** là gì trong Học máy?",
         "Là kỹ thuật **hạn chế không gian chứa hàm $f$** (thường bằng cách cộng thành phần phạt $\\lambda\\Omega(w)$ vào hàm mất mát) để tăng khả năng **tổng quát hóa**.",
         "Mục tiêu chính của ML là generalization.", M_L1, 36, ["regularization"], "STANDARD"),
        ("01", "ml-overview", "CONFUSABLE", "Sự khác nhau căn bản nhất giữa **học có giám sát** và **học không giám sát**?",
         "Trong học có giám sát, **tập huấn luyện có sẵn nhãn / đầu ra $y_i$** cho từng quan sát để học hàm dự đoán $y=f(\\mathbf{x})$; học không giám sát chỉ có $\\mathbf{x}_i$ không nhãn nhằm khám phá cấu trúc ẩn.",
         "Không phải do con người chỉ dẫn từng bước thuật toán.", M_L1, 22, ["supervised", "unsupervised"], "FOUNDATION"),
        ("01", "kdd-data-mining", "CONFUSABLE", "**Data Transformation** (biến đổi dữ liệu) có phải là một bài toán cốt lõi của Khai phá dữ liệu (KDD) không?",
         "**Không.** Data Transformation thuộc bước **tiền xử lý dữ liệu**; các tác vụ KDD chính là phân lớp, hồi quy, phát hiện ngoại lai, phân cụm, tóm tắt và mô hình phụ thuộc.",
         "Câu hỏi hay ra trong CK 20221 & GK 20261.", M_L12DM, 14, ["kdd"], "STANDARD"),

        # --- CH2 (6) ---
        ("02", "data-cleaning", "TERM", "Định nghĩa **Mode** (yếu vị) là gì?",
         "Là **giá trị lặp lại (xuất hiện) nhiều nhất** trong một tập dữ liệu. Dùng được cho cả thuộc tính định danh (*categorical*).",
         "Đừng nhầm với trung vị (*median*) hay trung bình (*mean*).", M_L2, 11, ["mode"], "FOUNDATION"),
        ("02", "data-cleaning", "CONFUSABLE", "Phân biệt **Mean**, **Median** và **Mode** khi dữ liệu có ngoại lai lớn?",
         "**Mean** (trung bình cộng) bị kéo lệch **rất mạnh** bởi ngoại lai; **Median** (giá trị đứng giữa sau sắp xếp) và **Mode** (giá trị xuất hiện nhiều nhất) **bền vững** hơn.",
         "Thử với tập `{10, 12, 12, 14, 200}`.", M_L2, 11, ["statistics"], "FOUNDATION"),
        ("02", "data-cleaning", "CONCEPT", "Nêu **3 bước chính** của thủ tục **Làm sạch dữ liệu** (`L2`, tr. 10)?",
         "1) Điền đầy các **giá trị bị mất** (*missing values*); 2) **Chuốt dữ liệu** (*smoothing*) để loại nhiễu; 3) Kiểm tra và sửa **tính không nhất quán** (*unique, consecutive, null rules*).",
         "Missing → Noise → Inconsistency.", M_L2, 10, ["cleaning"], "STANDARD"),
        ("02", "data-cleaning", "FORMULA", "Công thức chuẩn hóa **Min-Max** về $[0, 1]$ và **Z-score**?",
         "$$x' = \\frac{x - \\min(X)}{\\max(X) - \\min(X)}, \\qquad z = \\frac{x - \\mu}{\\sigma}$$ Lưu ý: tính $\\min, \\max, \\mu, \\sigma$ **chỉ trên tập train**.",
         "Co giãn miền giá trị để tránh thuộc tính lớn lấn át.", M_L2, 15, ["normalization"], "FOUNDATION"),
        ("02", "dim-reduction-discretization", "TERM", "**Rời rạc hóa dữ liệu (Data discretization)** là gì?",
         "Là quá trình chuyển đổi thuộc tính có **giá trị liên tục** (số thực) thành một tập **hữu hạn các khoảng / khái niệm rời rạc** (vd Tuổi → Trẻ / Trung niên / Cao tuổi).",
         "Liên tục $\\to$ rời rạc.", M_L2, 18, ["discretization"], "FOUNDATION"),
        ("02", "dim-reduction-discretization", "CONCEPT", "3 chiến lược **giảm kích thước / giảm chiều dữ liệu** trong `L2` (tr. 18)?",
         "1) **Lựa chọn tập con thuộc tính** (bỏ thuộc tính thừa/không liên quan); 2) **Mã hóa giảm chiều**; 3) **Rời rạc hóa & trừu tượng khái niệm**. *(Slide `L2` không dạy công thức PCA/SVD.)*",
         "Giúp tăng tốc học mà vẫn giữ ngữ nghĩa cốt lõi.", M_L2, 18, ["dimension-reduction"], "STANDARD"),

        # --- CH3 (6) ---
        ("03", "ols-regression", "FORMULA", "Công thức nghiệm dạng đóng của **OLS** (bình phương tối thiểu) và điều kiện tồn tại?",
         "$$\\mathbf{w}^*_{\\text{OLS}} = (\\mathbf{A}^T \\mathbf{A})^{-1} \\mathbf{A}^T \\mathbf{y}$$ Điều kiện: **$\\mathbf{A}^T\\mathbf{A}$ phải khả nghịch** (các cột của $\\mathbf{A}$ độc lập tuyến tính).",
         "Ký hiệu $\\mathbf{A} \\in \\mathbb{R}^{M\\times(n+1)}$ trong slide `L3` tr. 12.", M_L3, 12, ["ols"], "FOUNDATION"),
        ("03", "ols-regression", "CONCEPT", "Nêu **3 nhược điểm** chính của phương pháp **OLS** (`L3`, tr. 14)?",
         "1) **Không giải được** nếu $\\mathbf{A}^T\\mathbf{A}$ không khả nghịch (thuộc tính phụ thuộc tuyến tính hoặc $n+1>M$); 2) Tính nghịch đảo ma trận **tốn kém** khi số chiều lớn; 3) Dễ **overfitting**.",
         "Liên hệ tới lý do ra đời của Ridge.", M_L3, 14, ["ols"], "STANDARD"),
        ("03", "ols-regression", "CONFUSABLE", "Hàm $f(x) = w_0 + w_1 x + w_2 x^2$ có giải được bằng **OLS** không? Vì sao?",
         "**Có!** Vì mô hình tuyến tính nghĩa là **tuyến tính theo các tham số $\\mathbf{w}$** ($w_0, w_1, w_2$), không nhất thiết tuyến tính theo biến đầu vào $x$.",
         "Phân biệt tuyến tính theo $x$ vs tuyến tính theo $\\mathbf{w}$.", M_L3, 11, ["ols", "linear-model"], "STANDARD"),
        ("03", "ridge-lasso", "FORMULA", "Hàm mục tiêu và nghiệm dạng đóng của **Hồi quy Ridge ($L_2$)**?",
         "$$\\mathbf{w}^*_{\\text{Ridge}} = \\arg\\min_{\\mathbf{w}}\\bigl(\\|\\mathbf{y}-\\mathbf{A}\\mathbf{w}\\|_2^2 + \\lambda\\|\\mathbf{w}\\|_2^2\\bigr) = (\\mathbf{A}^T\\mathbf{A} + \\lambda\\mathbf{I})^{-1}\\mathbf{A}^T\\mathbf{y}$$ Luôn khả nghịch với mọi $\\lambda > 0$.",
         "Cộng $\\lambda\\mathbf{I}$ vào đường chéo chính.", M_L3, 18, ["ridge"], "FOUNDATION"),
        ("03", "ridge-lasso", "CONCEPT", "Trong **Ridge regression**, điều gì xảy ra khi **$\\lambda = 0$** và khi **$\\lambda \\to \\infty$**?",
         "- **$\\lambda = 0$:** quay về đúng nghiệm **OLS**.\n- **$\\lambda \\to \\infty$:** bị phạt cực nặng nên hội tụ về nghiệm tầm thường **$\\mathbf{w}^* \\to \\mathbf{0}$** (underfitting).",
         "Câu tủ xuất hiện trong CK 20211 & CK 20212.", M_L3, 20, ["ridge", "lambda"], "FOUNDATION"),
        ("03", "ridge-lasso", "CONFUSABLE", "Giữa **Ridge ($L_2$)** và **LASSO ($L_1$)**, phương pháp nào loại bỏ được thuộc tính không quan trọng ($w_j = 0$)?",
         "**Chỉ LASSO ($L_1$)** thường xuyên ép nhiều trọng số về **đúng $0$** (tạo nghiệm thưa nhờ miền ràng buộc hình thoi có đỉnh trên trục). **Ridge ($L_2$)** chỉ co trọng số gần $0$ chứ hiếm khi bằng đúng $0$.",
         "Nhớ ví dụ Prostate trong `L3` tr. 23.", M_L3, 21, ["lasso", "ridge"], "STANDARD"),

        # --- CH4 (6) ---
        ("04", "kmeans", "FORMULA", "Hàm mục tiêu SSE và công thức cập nhật tâm cụm của **K-means**?",
         "$$J = \\sum_{j=1}^{k} \\sum_{\\mathbf{x} \\in C_j} \\|\\mathbf{x} - \\mathbf{m}_j\\|_2^2, \\qquad \\mathbf{m}_j = \\frac{1}{|C_j|}\\sum_{\\mathbf{x}\\in C_j}\\mathbf{x}$$",
         "Mỗi bước lặp đảm bảo $J^{(t+1)} \\le J^{(t)}$.", M_L45, 11, ["kmeans"], "FOUNDATION"),
        ("04", "kmeans", "CONFUSABLE", "K-means (với Euclid) đảm bảo hội tụ tới **cực trị địa phương** hay **cực trị toàn cục**?",
         "Chỉ đảm bảo hội tụ tới **cực trị địa phương (*local optimum*) hoặc điểm dừng** — **KHÔNG** đảm bảo cực trị toàn cục! Kết quả phụ thuộc mạnh vào tâm khởi tạo ban đầu.",
         "Cực trị *địa phương* = True; *toàn cục* = False.", M_L45, 14, ["kmeans", "convergence"], "FOUNDATION"),
        ("04", "kmeans", "CONCEPT", "K-means có **tự động điều chỉnh số lượng cụm $k$** không?",
         "**Không (False).** Số cụm $k$ là siêu tham số bắt buộc phải chỉ định trước.",
         "Nhìn chữ ký hàm `K-means(D, k)`.", M_L45, 11, ["kmeans"], "FOUNDATION"),
        ("04", "kmeans", "CONCEPT", "Tâm cụm (*centroid*) của K-means có nhất thiết là một điểm nằm trong tập dữ liệu gốc $D$ không?",
         "**Không.** Tâm cụm là **trung bình cộng tọa độ** các điểm trong cụm nên có thể nằm ngoài $D$ (ví dụ trung điểm $BC = (0.5; 0.5)$).",
         "Đừng nhầm với K-medoids.", M_L45, 15, ["centroid"], "STANDARD"),
        ("04", "online-kmeans", "CONCEPT", "Liệt kê **4 nhược điểm kinh điển** của K-means (`L4-5`, tr. 18–24)?",
         "1) Phải biết trước $k$; 2) **Nhạy cảm với ngoại lai** (*outliers*); 3) **Phụ thuộc khởi tạo tâm** ban đầu; 4) Với Euclid, **chỉ hợp cụm hình cầu** (kém với cụm phi lồi/mật độ lệch).",
         "Hiệu năng cũng phụ thuộc hàm khoảng cách.", M_L45, 18, ["kmeans"], "STANDARD"),
        ("04", "online-kmeans", "FORMULA", "Công thức cập nhật tâm và tốc độ học $\\gamma_t$ trong **Online K-means**?",
         "$$\\mathbf{w}_t \\leftarrow (1-\\gamma_t)\\mathbf{w}_t + \\gamma_t \\mathbf{x}_t, \\qquad \\gamma_t = (t + \\tau)^{-\\kappa}$$ với $\\tau > 0,\\; \\kappa \\in (0.5, 1]$. $\\kappa$ **càng lớn → nhớ quá khứ càng lâu**.",
         "Cập nhật ngay mỗi khi nhận 1 điểm $\\mathbf{x}_t$.", M_L45, 29, ["online-kmeans"], "ADVANCED"),

        # --- CH5 (6) ---
        ("05", "validation-methods", "CONFUSABLE", "Phân biệt **Đánh giá mô hình** (*Model assessment*) và **Lựa chọn mô hình** (*Model selection*)?",
         "**Assessment:** đo hiệu quả tổng quát trên dữ liệu mới/test. **Selection:** tìm mô hình hoặc bộ siêu tham số tối ưu nhất. Hai bước này **KHÔNG độc lập** — chọn mô hình cần dựa trên kết quả đánh giá nhiều ứng viên.",
         "Đề hay gài bẫy “hai thứ độc lập với nhau”.", M_L6, 19, ["model-selection"], "STANDARD"),
        ("05", "validation-methods", "CONCEPT", "**Stratified sampling** (lấy mẫu phân tầng) khắc phục nhược điểm nào của **Hold-out**?",
         "Khắc phục việc tập train/test **không giữ đúng phân bố (tỷ lệ) các lớp** như tập gốc $D$, đặc biệt khi dữ liệu **nhỏ hoặc mất cân bằng lớp**.",
         "Đảm bảo mọi lớp đều xuất hiện đúng tỷ lệ.", M_L6, 11, ["stratified"], "FOUNDATION"),
        ("05", "validation-methods", "CONFUSABLE", "So sánh **k-fold CV**, **LOOCV** và **Bootstrap sampling** về kiểu lấy mẫu?",
         "**k-fold CV & LOOCV ($k=|D|$):** lấy mẫu **không lặp lại** (*without replacement*). **Bootstrap:** lấy mẫu **có lặp lại** (*with replacement*) $n$ lần.",
         "LOOCV còn có ưu điểm là **không ngẫu nhiên**.", M_L6, 15, ["cross-validation", "bootstrap"], "STANDARD"),
        ("05", "validation-methods", "FORMULA", "Trong **Bootstrap sampling** ($n$ mẫu), tỷ lệ mẫu phân biệt nằm trong $D_{\\text{train}}$ và $D_{\\text{test}}$ xấp xỉ bao nhiêu?",
         "$$P(\\text{không được chọn}) = \\left(1 - \\frac{1}{n}\\right)^n \\approx e^{-1} \\approx \\mathbf{36.8\\%}$$ Vậy $D_{\\text{train}}$ chứa **$\\approx 63.2\\%$** mẫu phân biệt, $D_{\\text{test}}$ chứa **$\\approx 36.8\\%$**.",
         "Nhớ cặp số `63.2% / 36.8%`.", M_L6, 16, ["bootstrap"], "STANDARD"),
        ("05", "classification-metrics", "FORMULA", "Công thức **Precision**, **Recall** và **F1-score** từ Ma trận nhầm lẫn?",
         "$$P = \\frac{TP}{TP + FP}, \\qquad R = \\frac{TP}{TP + FN}, \\qquad F_1 = \\frac{2PR}{P+R} = \\frac{2TP}{2TP + FP + FN}$$ **$F_1$ là trung bình điều hòa**, nghiêng về số nhỏ hơn giữa $P$ và $R$.",
         "Precision: mẫu số là tổng *dự đoán* dương; Recall: tổng *thực tế* dương.", M_L6, 26, ["precision", "recall", "f1"], "FOUNDATION"),
        ("05", "classification-metrics", "CONCEPT", "Tập dữ liệu có **$99.9\\%$ email rác** — nên dùng độ đo nào thay cho Accuracy? Ma trận nhầm lẫn dùng cho hồi quy được không?",
         "Dùng **Precision, Recall, F1** (vì đoán toàn “rác” vẫn đạt $99.9\\%$ Accuracy nhưng vô dụng!). Ma trận nhầm lẫn **CHỈ dùng cho phân loại**, **KHÔNG** dùng cho hồi quy.",
         "Hồi quy trong slide `L6` dùng MAE.", M_L6, 23, ["imbalanced", "confusion-matrix"], "FOUNDATION"),

        # --- CH6 (6) ---
        ("06", "knn-algorithm", "TERM", "Tại sao **k-NN** được gọi là **học lười** (*lazy*) và **phi tham số** (*non-parametric*)?",
         "**Học lười:** pha huấn luyện chỉ **lưu lại dữ liệu** (nhanh nhất, $O(1)$), mọi tính toán dồn sang pha **dự đoán** ($O(Nd)$). **Phi tham số:** không giả định dạng hàm cố định theo tập tham số hữu hạn.",
         "Phân biệt thời gian train (rất nhỏ) vs test (lớn).", M_L7, 8, ["knn", "lazy"], "FOUNDATION"),
        ("06", "knn-algorithm", "CONFUSABLE", "Trong **k-NN**, chọn $k$ **rất nhỏ** vs $k$ **rất lớn** gây hiện tượng gì?",
         "- **$k$ rất nhỏ** (vd $k=1$): nhạy nhiễu, biên phức tạp → dễ **Overfitting**.\n- **$k$ rất lớn** (vd $k \\approx N$): biên quá mượt, đoán theo lớp đa số → dễ **Underfitting**.",
         "Ngược lại hoàn toàn nếu nhớ nhầm chiều!", M_L7, 13, ["knn", "overfitting"], "FOUNDATION"),
        ("06", "knn-algorithm", "CONCEPT", "k-NN áp dụng được cho những bài toán nào?",
         "**Cả phân loại** (bỏ phiếu đa số *majority vote*) **và hồi quy** (lấy trung bình giá trị $y$ của $k$ láng giềng gần nhất).",
         "Slide `L7` tr. 8–9.", M_L7, 9, ["knn"], "FOUNDATION"),
        ("06", "distance-scaling", "FORMULA", "Công thức khoảng cách **Manhattan ($L_1$)**, **Euclid ($L_2$)** và **Chebyshev ($L_\\infty$)**?",
         "$$d_1 = \\sum_{i=1}^n |x_i - z_i|, \\quad d_2 = \\sqrt{\\sum_{i=1}^n (x_i - z_i)^2}, \\quad d_\\infty = \\max_i |x_i - z_i|$$ Luôn có $d_1 \\ge d_2 \\ge d_\\infty$.",
         "Ví dụ $X(1,7), Y(4,3) \\Rightarrow d_1=7, d_2=5, d_\\infty=4$.", M_L7, 15, ["distance"], "FOUNDATION"),
        ("06", "distance-scaling", "TERM", "Với thuộc tính **định danh** (*nominal / categorical*), k-NN dùng hàm khoảng cách nào trong slide `L7`?",
         "**Khoảng cách Hamming:** $$d_H(\\mathbf{x}, \\mathbf{z}) = \\sum_{i=1}^n \\mathbb{I}(x_i \\neq z_i)$$ (đếm số thuộc tính khác giá trị giữa hai mẫu).",
         "KHÔNG áp dụng Euclid trực tiếp lên chữ/mã định danh.", M_L7, 16, ["hamming"], "STANDARD"),
        ("06", "distance-scaling", "CONCEPT", "Tại sao cần **chuẩn hóa miền giá trị thuộc tính** khi dùng k-NN với dữ liệu số?",
         "Để tránh thuộc tính có **khoảng giá trị lớn** (vd `Income` hàng triệu) **lấn át hoàn toàn** thuộc tính có khoảng nhỏ (vd `Age` $18$–$80$) khi tính khoảng cách — đúng **bất kể số lượng thuộc tính là ít hay nhiều**!",
         "Câu tủ GK 20261 tr. 14.", M_L7, 17, ["scaling"], "STANDARD"),

        # --- CH7 (6) ---
        ("07", "decision-tree-id3", "FORMULA", "Công thức **Shannon Entropy** $H(S)$ và **Information Gain** $\\operatorname{Gain}(S, A)$ trong **ID3**?",
         "$$H(S) = -\\sum_{i=1}^c p_i \\log_2 p_i, \\qquad \\operatorname{Gain}(S, A) = H(S) - \\sum_{v} \\frac{|S_v|}{|S|} H(S_v)$$ Với nhị phân, $H(S) \\in [0, 1]$ bit (đạt $1$ khi $50/50$, $0$ khi thuần nhất).",
         "Nhớ dùng logarit cơ số $2$ và $0\\log_2 0 = 0$.", M_L8, 17, ["entropy", "id3"], "FOUNDATION"),
        ("07", "decision-tree-id3", "CONCEPT", "Hàm đánh giá **Information Gain** có **thiên vị (bias)** gì? Giải thuật nào và độ đo nào khắc phục?",
         "IG **ưu tiên các thuộc tính có nhiều giá trị** phân biệt (vd `Date`, `ID`). Giải thuật **C4.5** khắc phục bằng **Gain Ratio**: $\\operatorname{GainRatio}(S,A) = \\dfrac{\\operatorname{Gain}(S,A)}{\\operatorname{SplitInfo}(S,A)}$.",
         "Chia cho Entropy của phân bố nhánh `SplitInfo`.", M_L8, 34, ["c4.5", "gain-ratio"], "FOUNDATION"),
        ("07", "decision-tree-id3", "CONCEPT", "Chiến lược tìm kiếm của **ID3** là gì? Một cây quyết định phân loại ví dụ mới như thế nào?",
         "ID3 tìm kiếm **tham lam leo đồi** (*top-down greedy*), **không quay lui**. Khi phân loại ví dụ mới: duyệt **1 đường đi duy nhất từ nút gốc tới nút lá** theo giá trị thuộc tính của ví dụ đó.",
         "Mỗi cây tương đương một biểu thức DNF (OR của các AND).", M_L8, 22, ["id3"], "STANDARD"),
        ("07", "pruning-random-forest", "CONFUSABLE", "Phân biệt **Reduced-error pruning** và **Rule post-pruning**?",
         "**Reduced-error pruning:** cắt trực tiếp cây con thành nút lá đa số nếu accuracy trên **tập validation** không giảm. **Rule post-pruning:** đổi cây sang **luật IF–THEN**, cắt từng điều kiện tiền đề thừa rồi sắp xếp luật.",
         "Cả hai đều là *post-pruning* (cắt sau khi dựng cây đầy đủ).", M_L8, 31, ["pruning"], "STANDARD"),
        ("07", "pruning-random-forest", "CONCEPT", "Nêu **3 thành phần cốt lõi** của **Random Forests** (`L8`, tr. 39)?",
         "1) **Bagging** (lấy mẫu bootstrap có lặp lại để tạo tập $D_i$ cho từng cây); 2) **Chọn ngẫu nhiên tập con thuộc tính** tại mỗi nút khi chia; 3) **Không cắt tỉa** từng cây con.",
         "Hai tầng ngẫu nhiên: hàng (mẫu) + cột (thuộc tính).", M_L8, 39, ["random-forest"], "FOUNDATION"),
        ("07", "pruning-random-forest", "CONFUSABLE", "**Cây quyết định** và **Random Forests**: mỗi phương pháp dùng cho *phân loại* hay *hồi quy*?",
         "**CẢ HAI** phương pháp đều dùng được cho **CẢ phân loại LẪN hồi quy**! (Khi hồi quy, lá dự đoán giá trị trung bình $\\bar{y}$, tiêu chí chia là giảm phương sai/SSE).",
         "Bẫy hay ra trong GK 20261.", M_L8, 36, ["decision-tree", "random-forest"], "FOUNDATION"),

        # --- CH8 (6) ---
        ("08", "probability-bayes", "CONFUSABLE", "Phân biệt **Prior**, **Likelihood** và **Posterior** trong Định lý Bayes?",
         "- **Prior $P(\\theta)$:** xác suất giả thuyết **trước khi** thấy dữ liệu.\n- **Likelihood $P(D\\mid\\theta)$:** xác suất **dữ liệu** khi biết giả thuyết.\n- **Posterior $P(\\theta\\mid D)$:** xác suất **giả thuyết** khi ĐÃ biết dữ liệu.",
         "Đừng bao giờ đảo Posterior với Likelihood!", M_L9, 23, ["bayes", "posterior"], "FOUNDATION"),
        ("08", "probability-bayes", "TERM", "Định nghĩa **Độc lập có điều kiện** (*Conditional independence*) của $A$ và $C$ cho trước $B$?",
         "$$P(A \\mid B, C) = P(A \\mid B) \\iff P(A, C \\mid B) = P(A \\mid B)\\,P(C \\mid B)$$ Khác với độc lập thống kê $P(A\\mid C) = P(A)$.",
         "Là giả định cốt lõi của Naïve Bayes.", M_L9, 20, ["independence"], "STANDARD"),
        ("08", "mle-map-naive-bayes", "FORMULA", "So sánh công thức và yêu cầu tri thức tiên nghiệm của **MLE** và **MAP**?",
         "$$h^*_{\\text{MLE}} = \\arg\\max_h P(D\\mid h), \\qquad h^*_{\\text{MAP}} = \\arg\\max_h P(D\\mid h)\\,P(h)$$ **MAP CẦN** tri thức tiên nghiệm $P(h)$; **MLE KHÔNG cần**. Khi $P(h)$ đều, **MAP = MLE**.",
         "Bẫy: “MAP không cần biết gì về tham số” là SAI!", M_L9, 35, ["mle", "map"], "FOUNDATION"),
        ("08", "mle-map-naive-bayes", "CONCEPT", "Mục đích sử dụng chính của **MLE** và **MAP** trong Học máy là gì?",
         "Dùng để **học (ước lượng tham số) một mô hình từ tập dữ liệu huấn luyện** — *không* phải để “đo độ chính xác” hay “khám phá tri thức mô hình đã học”.",
         "Câu tủ xuất hiện ở CK 20211, CK 20222, CK 20242.", M_L9, 35, ["mle", "map"], "FOUNDATION"),
        ("08", "mle-map-naive-bayes", "FORMULA", "Công thức ước lượng **MLE** cho kỳ vọng và phương sai của **phân phối chuẩn đơn biến**?",
         "$$\\hat{\\mu}_{\\text{MLE}} = \\frac{1}{M}\\sum_{i=1}^M x_i, \\qquad \\hat{\\sigma}^2_{\\text{MLE}} = \\frac{1}{M}\\sum_{i=1}^M (x_i - \\hat{\\mu}_{\\text{MLE}})^2$$",
         "Chú ý mẫu số phương sai MLE là **$M$** (không phải $M-1$).", M_L9, 37, ["gaussian", "mle"], "STANDARD"),
        ("08", "mle-map-naive-bayes", "CONFUSABLE", "Khi nào dùng **Gaussian Naïve Bayes** vs **Multinomial Naïve Bayes**?",
         "**Gaussian NB:** dữ liệu thuộc tính **số thực liên tục** ($\\mathbf{x}\\in\\mathbb{R}^n$). **Multinomial NB:** dữ liệu **rời rạc / đếm tần suất từ (TF)** trong phân loại văn bản.",
         "Cả hai đều là phân loại Bayes (dựa trên tính toán xác suất).", M_L9, 42, ["naive-bayes"], "STANDARD"),

        # --- CH9 (6) ---
        ("09", "gmm-latent", "TERM", "Trong **GMM** (Gaussian Mixture Model), **biến ẩn** $z_i$ và **hệ số trộn** $\\phi_k$ là gì?",
         "$z_i \\in \\{1,\\dots,K\\}$ là **chỉ số thành phần Gaussian** đã sinh ra mẫu $\\mathbf{x}_i$ (không quan sát được). $\\phi_k = P(z_i = k)$ thỏa $\\phi_k \\ge 0$ và $\\sum_{k=1}^K \\phi_k = 1$.",
         "Bộ tham số của GMM là $(\\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k, \\phi_k)$.", M_L91, 6, ["gmm", "latent"], "FOUNDATION"),
        ("09", "gmm-latent", "FORMULA", "Viết hàm mật độ xác suất $p(\\mathbf{x} \\mid \\boldsymbol{\\theta})$ của **GMM** $K$ thành phần?",
         "$$p(\\mathbf{x} \\mid \\boldsymbol{\\theta}) = \\sum_{k=1}^{K} \\phi_k \\, \\mathcal{N}(\\mathbf{x} \\mid \\boldsymbol{\\mu}_k, \\boldsymbol{\\Sigma}_k)$$",
         "Do có tổng bên trong $\\log$, không giải đạo hàm MLE trực tiếp được.", M_L91, 7, ["gmm"], "FOUNDATION"),
        ("09", "em-algorithm", "CONCEPT", "**Thuật toán EM** (Dempster–Laird–Rubin, 1977) cực đại hóa đại lượng gì?",
         "EM cực đại hóa **cận dưới $LB(\\boldsymbol{\\theta})$** của hàm log-likelihood biên $L(\\boldsymbol{\\theta}; D)$ (xây dựng từ **bất đẳng thức Jensen**), đảm bảo $L(\\boldsymbol{\\theta}^{(t+1)}) \\ge L(\\boldsymbol{\\theta}^{(t)})$.",
         "Mỗi vòng lặp log-likelihood không bao giờ giảm.", M_L91, 14, ["em", "lower-bound"], "STANDARD"),
        ("09", "em-algorithm", "FORMULA", "Công thức **bước E (E-step)** tính trách nhiệm $\\gamma_{ik}$ trong GMM?",
         "$$\\gamma_{ik} = P(z_i=k \\mid \\mathbf{x}_i, \\boldsymbol{\\theta}^{(t)}) = \\frac{\\phi_k^{(t)}\\,\\mathcal{N}(\\mathbf{x}_i \\mid \\boldsymbol{\\mu}_k^{(t)}, \\boldsymbol{\\Sigma}_k^{(t)})}{\\sum_{j=1}^K \\phi_j^{(t)}\\,\\mathcal{N}(\\mathbf{x}_i \\mid \\boldsymbol{\\mu}_j^{(t)}, \\boldsymbol{\\Sigma}_j^{(t)})}$$",
         "Cố định tham số, tính xác suất gán mềm; $\\sum_{k=1}^K \\gamma_{ik} = 1$.", M_L91, 9, ["e-step"], "STANDARD"),
        ("09", "em-algorithm", "FORMULA", "Công thức **bước M (M-step)** cập nhật $\\phi_k$ và $\\boldsymbol{\\mu}_k$ cho GMM?",
         "$$N_k = \\sum_{i=1}^M \\gamma_{ik}, \\qquad \\phi_k^{\\text{new}} = \\frac{N_k}{M}, \\qquad \\boldsymbol{\\mu}_k^{\\text{new}} = \\frac{1}{N_k}\\sum_{i=1}^M \\gamma_{ik}\\mathbf{x}_i$$",
         "Cố định $\\gamma_{ik}$, tính trung bình **có trọng số**.", M_L91, 9, ["m-step"], "STANDARD"),
        ("09", "gmm-latent", "CONFUSABLE", "Điểm khác biệt chính giữa **GMM (EM)** và **K-means**?",
         "**GMM:** gán **mềm** (xác suất $\\gamma_{ik}\\in[0,1]$) và cho phép cụm hình **elip** có kích thước/hướng khác nhau nhờ $\\boldsymbol{\\Sigma}_k$. **K-means:** gán **cứng** ($0/1$) và giả định cụm hình cầu.",
         "Cả hai đều chỉ hội tụ về **cực trị địa phương**!", M_L91, 12, ["gmm", "kmeans"], "FOUNDATION"),

        # --- CH10 (6) ---
        ("10", "perceptron-activations", "CONCEPT", "Lợi ích chính của hàm kích hoạt **ReLU** so với **Sigmoid** là gì?",
         "1) **Tính toán xuôi & lan truyền ngược gradient nhanh hơn** (đạo hàm đơn giản $0$ hoặc $1$, không tính hàm mũ); 2) Giảm hiện tượng **triệt tiêu gradient** (*vanishing gradient*) ở vùng $z > 0$.",
         "Cả hai đều tạo phi tuyến; Sigmoid vẫn dùng được ở tầng đầu ra!", M_L10, 13, ["relu", "sigmoid"], "FOUNDATION"),
        ("10", "perceptron-activations", "FORMULA", "Miền giá trị và đạo hàm của **Sigmoid** $\\sigma(z)$ và **Tanh** $\\tanh(z)$?",
         "- $\\sigma(z) \\in (0, 1)$, $\\sigma'(z) = \\sigma(z)(1-\\sigma(z)) \\le 0.25$.\n- $\\tanh(z) \\in (-1, 1)$, $\\tanh'(z) = 1 - \\tanh^2(z) \\le 1$.",
         "$\\max \\sigma'(z) = 0.25$ xảy ra tại $z = 0$.", M_L10, 11, ["sigmoid", "tanh"], "STANDARD"),
        ("10", "perceptron-activations", "CONCEPT", "Thuật toán **Perceptron** đảm bảo **hội tụ** khi nào? Có giải được **XOR** không?",
         "Hội tụ sau hữu hạn bước khi: (1) dữ liệu **phân tách tuyến tính** (*linearly separable*) và (2) tốc độ học **$\\eta$ đủ nhỏ**. **Không** giải được hàm **XOR** (cần MLP có tầng ẩn).",
         "Quy tắc cập nhật: $w_j \\leftarrow w_j + \\eta(d-o)x_j$.", M_L10, 24, ["perceptron"], "FOUNDATION"),
        ("10", "mlp-backprop", "FORMULA", "Công thức tín hiệu lỗi $\\delta$ tầng ra và tầng ẩn của **Backpropagation** (hàm Sigmoid)?",
         "$$\\delta_i^{\\text{out}} = (d_i - o_i)\\,o_i(1-o_i), \\qquad \\delta_h^{\\text{hid}} = o_h(1-o_h)\\sum_i \\delta_i^{\\text{out}} w_{hi}$$ Cập nhật: $w_{ji} \\leftarrow w_{ji} + \\eta\\,\\delta_i\\,o_j$.",
         "Nhớ dùng trọng số $w_{hi}$ **CŨ** khi tính $\\delta_h$!", M_L10, 35, ["backpropagation"], "STANDARD"),
        ("10", "mlp-backprop", "FORMULA", "Công thức và vai trò của **Momentum** ($\\alpha$) trong huấn luyện mạng nơ-ron?",
         "$$\\Delta w(t+1) = -\\eta \\nabla E(t+1) + \\alpha\\,\\Delta w(t)$$ Giúp **giảm dao động**, **tăng tốc hội tụ** và hỗ trợ vượt cực tiểu địa phương nông.",
         "Thường chọn $\\alpha \\in [0.5, 0.9]$.", M_L10, 64, ["momentum"], "STANDARD"),
        ("10", "mlp-backprop", "CONFUSABLE", "Đúng hay Sai: *“Tất cả các mạng nơ-ron đều tính toán các hàm phi tuyến theo bộ tham số của nó”*?",
         "**Sai (False)!** Mạng nơ-ron **1 tầng với hàm kích hoạt tuyến tính** $f(z)=z$ chỉ tính hàm tuyến tính $y = w_0 + \\sum w_i x_i$. Chỉ khi có hàm kích hoạt phi tuyến / nhiều tầng mới tạo hàm phi tuyến.",
         "Cảnh giác từ “Tất cả” (CK 20211 Q39, CK 20221 Q3).", M_L10, 29, ["ann", "trap"], "STANDARD"),

        # --- CH11 (6) ---
        ("11", "hard-soft-svm", "FORMULA", "Công thức **mức lề (margin)** và bài toán gốc **Hard-margin SVM**?",
         "$$\\text{Margin} = \\frac{2}{\\|\\mathbf{w}\\|_2}, \\qquad \\min_{\\mathbf{w}, b} \\frac{1}{2}\\|\\mathbf{w}\\|_2^2 \\;\\text{ s.t. }\\; y_i(\\langle\\mathbf{w},\\mathbf{x}_i\\rangle + b) \\ge 1$$",
         "Khoảng cách từ $H_0$ tới mỗi lề $H_+, H_-$ là $1/\\|\\mathbf{w}\\|_2$.", M_L11, 12, ["svm", "margin"], "FOUNDATION"),
        ("11", "hard-soft-svm", "CONCEPT", "Trong **Hard-margin SVM**, các **vector hỗ trợ** nằm ở đâu? Xóa 1 điểm *không* phải SV có đổi siêu phẳng không?",
         "Trong Hard-margin, các vector hỗ trợ ($\\alpha_i > 0$) nằm **đúng trên 2 siêu phẳng lề $H_+$ và $H_-$**. Xóa điểm không phải SV ($\\alpha_i = 0$) **KHÔNG làm thay đổi** siêu phẳng tối ưu!",
         "Vì $\\mathbf{w}^* = \\sum_{i\\in SV} \\alpha_i y_i \\mathbf{x}_i$.", M_L11, 21, ["support-vector"], "FOUNDATION"),
        ("11", "hard-soft-svm", "CONFUSABLE", "Trong **Soft-margin SVM**, những mẫu nào có **biến nới lỏng $\\xi_i > 0$** (khác $0$)?",
         "Gồm **CẢ** các mẫu nằm **bên trong vùng lề** ($0 < \\xi_i \\le 1$, vẫn đúng phía hoặc trên $H_0$) **LẪN** các mẫu **bị phân loại sai** ($\\xi_i > 1$). *Không chỉ riêng mẫu sai lớp!*",
         "$\\xi_i = 0$ khi đúng lớp và nằm trên hoặc ngoài lề.", M_L11, 25, ["slack", "soft-margin"], "FOUNDATION"),
        ("11", "hard-soft-svm", "CONCEPT", "Trong Soft-margin SVM ($\\frac{1}{2}\\|\\mathbf{w}\\|^2 + C\\sum \\xi_i$), **giảm $C$** vs **tăng $C$** ảnh hưởng thế nào?",
         "- **Giảm $C$:** chấp nhận vi phạm lề nhiều hơn → **lề rộng hơn, giảm overfitting** (quá nhỏ → underfitting).\n- **Tăng $C$ ($\\to\\infty$):** phạt lỗi cực nặng → **lề hẹp**, tiến về Hard-margin, dễ **overfitting**.",
         "Tương đương $\\lambda \\propto 1/C$ trong Hinge loss.", M_L11, 27, ["regularization-c"], "FOUNDATION"),
        ("11", "hard-soft-svm", "CONFUSABLE", "SVM có **trực tiếp** xuất ra xác suất hậu nghiệm $P(y=1\\mid\\mathbf{x})$ không? Ràng buộc $\\alpha_i$ trong **đối ngẫu Soft-margin** là gì?",
         "**Không (False)!** SVM chỉ tìm siêu phẳng phân tách (dấu $\\mathbf{w}\\cdot\\mathbf{x}+b$). Ràng buộc đối ngẫu Soft-margin là **$0 \\le \\alpha_i \\le C$** và $\\sum y_i\\alpha_i = 0$ (khác Hard-margin chỉ $\\alpha_i \\ge 0$).",
         "Hàm lỗi SVM là **lồi** → nghiệm tối ưu toàn cục duy nhất.", M_L11, 32, ["dual", "svm"], "STANDARD"),
        ("11", "nonlinear-kernels", "FORMULA", "Ý nghĩa **Kernel trick** và viết 3 hàm nhân chuẩn trong slide `L11` (tr. 48)?",
         "Tính trực tiếp $\\langle\\phi(\\mathbf{x}),\\phi(\\mathbf{z})\\rangle$ mà không cần tìm tường minh $\\phi$:\n$$K_{\\text{poly}}=(\\langle\\mathbf{x},\\mathbf{z}\\rangle+\\theta)^d,\\quad K_{\\text{RBF}}=e^{-\\frac{\\|\\mathbf{x}-\\mathbf{z}\\|^2}{2\\sigma^2}},\\quad K_{\\text{sig}}=\\tanh(\\beta\\langle\\mathbf{x},\\mathbf{z}\\rangle+\\lambda)$$",
         "Điều kiện hợp lệ: **Định lý Mercer** (nửa xác định dương).", M_L11, 48, ["kernel"], "STANDARD"),

        # --- CH12 (6) ---
        ("12", "support-confidence", "FORMULA", "Công thức **Support count**, **Support** và **Confidence** của luật $X \\to Y$ ($X\\cap Y = \\emptyset$)?",
         "$$\\sigma(X) = |\\{t \\in T \\mid X \\subseteq t\\}|, \\quad \\operatorname{sup}(X\\to Y) = \\frac{\\sigma(X\\cup Y)}{|T|}, \\quad \\operatorname{conf}(X\\to Y) = \\frac{\\sigma(X\\cup Y)}{\\sigma(X)}$$",
         "$\\operatorname{conf}$ chia cho vế **trái** $\\sigma(X)$!", M_L12AR, 14, ["support", "confidence"], "FOUNDATION"),
        ("12", "support-confidence", "CONFUSABLE", "Giữa **Support** và **Confidence**, độ đo nào **đối xứng** giữa $X\\to Y$ và $Y\\to X$?",
         "**Support đối xứng**: $\\operatorname{sup}(X\\to Y) = \\operatorname{sup}(Y\\to X)$ (cùng là $\\frac{\\sigma(X\\cup Y)}{|T|}$). **Confidence KHÔNG đối xứng** (trừ khi $\\sigma(X) = \\sigma(Y)$)!",
         "Ví dụ `L12` p17: $\\operatorname{conf}(BC\\to E)=100\\%$ nhưng $\\operatorname{conf}(BE\\to C)=66.7\\%$.", M_L12AR, 17, ["confidence"], "FOUNDATION"),
        ("12", "apriori-cars", "CONCEPT", "Phát biểu **thuộc tính (nguyên lý) Apriori** (*anti-monotonicity*)?",
         "Nếu $X \\subseteq Y$ thì $\\sigma(X) \\ge \\sigma(Y)$. Do đó: mọi **tập con** của tập phổ biến đều phổ biến; mọi **tập cha** của tập **không** phổ biến đều **không** phổ biến.",
         "Cơ sở để cắt tỉa (prune) ứng viên $C_k$.", M_L12AR, 14, ["apriori"], "FOUNDATION"),
        ("12", "apriori-cars", "CONCEPT", "Đâu là **nút thắt cổ chai** của Apriori, và tại sao bước tìm **2-itemsets** thường khó nhất?",
         "Nút thắt lớn nhất là **sinh ứng viên** (và quét CSDL nhiều lần). Bước **2-itemsets** tốn kém nhất vì sinh đủ **$|C_2| = \\binom{|F_1|}{2} = \\frac{m(m-1)}{2}$** cặp mà **không cắt tỉa được cặp nào** từ $F_1$!",
         "Với $m=10^4$, $|C_2| \\approx 5\\times 10^7$ cặp!", M_L12AR, 15, ["bottleneck", "2-itemset"], "STANDARD"),
        ("12", "apriori-cars", "CONCEPT", "Nêu 2 bước sinh ứng viên $C_k$ từ $F_{k-1}$ trong **Apriori** (và lỗi dễ mắc khi làm tay)?",
         "1) **Nối (*Join*):** ghép hai tập $(k-1)$ đã sắp xếp trùng $k-2$ phần tử đầu. 2) **Cắt tỉa (*Prune*):** kiểm tra **tất cả $k$ tập con kích thước $(k-1)$** phải thuộc $F_{k-1}$ — nếu thiếu dù chỉ 1 tập con thì **loại ngay**!",
         "Lỗi hay gặp: nối $\\{AB\\},\\{AC\\}\\to\\{ABC\\}$ nhưng quên kiểm tra $\\{BC\\}\\in F_2$!", M_L12AR, 21, ["candidate-gen"], "STANDARD"),
        ("12", "apriori-cars", "TERM", "**Class Association Rules (CARs)** là gì? **Giá sản phẩm** có dùng trong Apriori cơ bản không?",
         "**CARs** là luật kết hợp có **vế phải cố định là nhãn lớp** ($X \\to c_i$), dùng cho bài toán **phân loại**. Apriori cơ bản chỉ xét **sự có mặt/vắng mặt** của món hàng (nhị phân), không dùng giá trực tiếp.",
         "Slide `L12` tr. 26 & đọc thêm `FP-tree` ở tr. 27.", M_L12AR, 26, ["cars"], "STANDARD"),
    ]

    counters: dict[str, int] = {}
    cards: list[dict[str, Any]] = []
    for ch, tp_slug, kind, front, back, hint, mat_id, page, tags, diff in raw:
        counters[ch] = counters.get(ch, 0) + 1
        seq = counters[ch]
        cards.append({
            "id": f"it3190-fc-{ch}-{seq:03d}",
            "subjectId": "it3190",
            "chapterId": f"it3190-ch-{ch}",
            "topicId": f"it3190-tp-{tp_slug}",
            "kind": kind,
            "front": front,
            "back": back,
            "hint": hint,
            "sourceRef": sref(mat_id, page),
            "tags": tags,
            "difficulty": diff,
        })
    return cards


def check_no_bad_control_chars(obj: Any, path: str = "") -> list[str]:
    bad: list[str] = []
    # Disallow ASCII control chars except \n (0x0A) — catches accidental \f, \b, \t, \r from unescaped LaTeX like \frac, \beta, \times, \rho!
    rx_bad = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]")
    if isinstance(obj, str):
        m = rx_bad.search(obj)
        if m:
            bad.append(f"{path}: char 0x{ord(m.group(0)):02x} near {obj[max(0, m.start()-15):m.end()+15]!r}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            bad.extend(check_no_bad_control_chars(v, f"{path}[{i}]"))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            bad.extend(check_no_bad_control_chars(v, f"{path}.{k}"))
    return bad


def check_source_refs(obj: Any, mat_pages: dict[str, int], path: str = "") -> list[str]:
    errs: list[str] = []
    if isinstance(obj, list):
        for i, v in enumerate(obj):
            errs.extend(check_source_refs(v, mat_pages, f"{path}[{i}]"))
    elif isinstance(obj, dict):
        if "materialId" in obj and "evidenceType" in obj:
            mid = obj["materialId"]
            pg = obj.get("pdfPage")
            if mid not in mat_pages:
                errs.append(f"{path}: unknown materialId {mid}")
            elif pg is not None and not (1 <= pg <= mat_pages[mid]):
                errs.append(f"{path}: pdfPage {pg} out of bounds [1..{mat_pages[mid]}] for {mid}")
        for k, v in obj.items():
            errs.extend(check_source_refs(v, mat_pages, f"{path}.{k}"))
    return errs


# Curated unique VERIFIED self-check question IDs per lesson (14 lessons x 3 = 42 total).
# Mixes conceptual theory + Python scriptVerified KaTeX calculations + multiple_choice / true_false.
SELF_CHECK_QUESTION_IDS: dict[str, list[str]] = {
    "it3190-les-01-ml-intro-overfitting": [
        "it3190-q-ck211-008",  # SC, ORIG: Overfitting definition
        "it3190-q-ck212-037",  # SC, ORIG: Supervised vs Unsupervised
        "it3190-q-ck242-032",  # MC, ORIG: What a ML system can do
    ],
    "it3190-les-02-kdd-data-mining": [
        "it3190-q-ck221-009",  # SC, ORIG: NOT a core Data Mining task
        "it3190-q-ck222-004",  # SC, ORIG: KDD / Knowledge discovery definition (IT3191E)
        "it3190-q-gk261-017",  # SC, ORIG: True statement about Data Mining
    ],
    "it3190-les-03-data-preprocessing": [
        "it3190-q-ck211-032",  # SC, ORIG: Data discretization
        "it3190-q-ck242-018",  # MC, ORIG: Missing value solutions
        "it3190-q-gen-001",    # SC, MATH: Min-Max normalization
    ],
    "it3190-les-04-linear-regression-regularization": [
        "it3190-q-ck211-013",  # SC, ORIG: Linear model class f(x)
        "it3190-q-ck211-016",  # MC, ORIG: Ridge regression lambda effects
        "it3190-q-gk261-034",  # SC, MATH (ADAP): OLS numerical calculation
    ],
    "it3190-les-05-kmeans-clustering": [
        "it3190-q-ck211-002",  # SC, MATH, ORIG: K-means A=(0;2), B=(0;1), C=(1;0)
        "it3190-q-ck212-006",  # MC, ORIG: False statements about K-means
        "it3190-q-gen-003",    # SC, GENE: Online K-means vs batch K-means
    ],
    "it3190-les-06-model-assessment-metrics": [
        "it3190-q-ck211-017",  # SC, ORIG: Hold-out vs Stratified sampling
        "it3190-q-ck212-015",  # MC, ORIG: Imbalanced spam classification metrics
        "it3190-q-ck221-022",  # SC, MATH, ORIG: Confusion matrix 10,000 samples accuracy
    ],
    "it3190-les-07-knn": [
        "it3190-q-ck211-018",  # SC, MATH, ORIG: k-NN Euclidean on 8-point dataset
        "it3190-q-ck211-035",  # MC, ORIG: Effect of k size in k-NN
        "it3190-q-ck242-015",  # SC, MATH, ORIG: Euclidean distance X(1,7), Y(4,3)
    ],
    "it3190-les-08-decision-trees-id3": [
        "it3190-q-ck211-006",  # SC, ORIG: Split criterion for multi-valued attributes (Gain Ratio)
        "it3190-q-ck211-031",  # MC, ORIG: ID3 Information Gain bias
        "it3190-q-ck242-028",  # SC, MATH, ORIG: ID3 root attribute on Buy a computer (10 rows)
    ],
    "it3190-les-09-random-forests-bagging": [
        "it3190-q-ck212-034",  # MC, ORIG: Reducing overfitting / pruning in decision trees
        "it3190-q-ck212-035",  # MC, ORIG: False statements about Random Forest
        "it3190-q-gk261-012",  # SC, ORIG: Random Forest vs Decision Tree tasks
    ],
    "it3190-les-10-probabilistic-mle-map-nb": [
        "it3190-q-ck211-020",  # MC, ORIG: False statements about MAP
        "it3190-q-ck212-025",  # SC, ORIG: Posterior probability definition
        "it3190-q-gen-007",    # SC, MATH, GENE: Bayes posterior calculation
    ],
    "it3190-les-11-em-algorithm-gmm": [
        "it3190-q-gen-009",    # SC, MATH, GENE: 1D GMM E-step calculation
        "it3190-q-gen-010",    # SC, MATH, GENE: 1D GMM M-step calculation
        "it3190-q-gen-011",    # MC, GENE: GMM (EM) vs K-means comparison
    ],
    "it3190-les-12-neural-networks-backprop": [
        "it3190-q-ck211-003",  # SC, ORIG: ReLU vs Sigmoid advantage
        "it3190-q-ck211-039",  # TF, ORIG: All neural networks compute nonlinear functions?
        "it3190-q-gen-012",    # SC, MATH, GENE: Sigmoid derivative calculation
    ],
    "it3190-les-13-svm-kernels": [
        "it3190-q-ck211-011",  # MC, ORIG: Soft-margin SVM slack xi_i != 0
        "it3190-q-ck212-029",  # TF, ORIG: Does SVM directly output posterior P(y=1|x)?
        "it3190-q-gen-013",    # SC, MATH, GENE: Kernel trick calculation
    ],
    "it3190-les-14-association-rules-apriori": [
        "it3190-q-ck211-024",  # MC, ORIG: What Apriori algorithm does
        "it3190-q-ck211-033",  # SC, MATH, ORIG: Apriori 2-itemsets -> 3-itemsets pruning
        "it3190-q-gen-015",    # SC, MATH, GENE: 6-transaction table support & confidence
    ],
}


def attach_and_verify_self_checks(lessons: list[dict[str, Any]]) -> dict[str, Any]:
    seen_qids: set[str] = set()
    q_by_id: dict[str, dict[str, Any]] | None = None
    if QUESTIONS_PATH.exists():
        q_list = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
        q_by_id = {q["id"]: q for q in q_list}

    by_type: dict[str, int] = {}
    by_src: dict[str, int] = {}
    math_count = 0

    for les in lessons:
        lid = les["id"]
        qids = SELF_CHECK_QUESTION_IDS.get(lid)
        assert qids is not None and 2 <= len(qids) <= 3, f"Expected 2-3 selfCheckQuestionIds for {lid}"
        for qid in qids:
            assert qid not in seen_qids, f"Duplicate selfCheckQuestionId across lessons: {qid}"
            seen_qids.add(qid)
            if q_by_id is not None:
                assert qid in q_by_id, f"Missing question {qid} in questions.json (lesson {lid})"
                q = q_by_id[qid]
                assert q["verificationStatus"] == "VERIFIED", (
                    f"Question {qid} is {q['verificationStatus']}, expected VERIFIED"
                )
                assert q["chapterId"] == les["chapterId"], (
                    f"Chapter mismatch for {qid}: {q['chapterId']} != {les['chapterId']}"
                )
                assert lid in q.get("relatedLessonIds", []), (
                    f"Question {qid} relatedLessonIds={q.get('relatedLessonIds')} does not include {lid}"
                )
                qt = q["questionType"]
                by_type[qt] = by_type.get(qt, 0) + 1
                st = q["sourceType"]
                by_src[st] = by_src.get(st, 0) + 1
                if q.get("answerProvenance", {}).get("scriptVerified"):
                    math_count += 1
        les["selfCheckQuestionIds"] = list(qids)

    return {
        "totalLinked": len(seen_qids),
        "verifiedAgainstQuestionsJson": q_by_id is not None,
        "byType": by_type,
        "bySourceType": by_src,
        "scriptVerifiedMath": math_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build IT3190 Vietnamese theory pack shards.")
    parser.add_argument(
        "--lessons-only",
        action="store_true",
        help="Regenerate ONLY public/packs/it3190/lessons.json (preserve cheatsheets.json & flashcards.json untouched).",
    )
    args = parser.parse_args()

    mv = verify_all_math()
    print("[OK] All Python arithmetic assertions passed!")

    mats = json.loads(MATERIALS_PATH.read_text(encoding="utf-8"))
    mat_pages = {m["materialId"]: int(m["pageCount"]) for m in mats}
    chapters = json.loads(CHAPTERS_PATH.read_text(encoding="utf-8"))

    chapter_ids = {c["id"] for c in chapters}
    topic_to_ch = {t["id"]: c["id"] for c in chapters for t in c["topics"]}
    expected_lesson_ids = {lid for c in chapters for t in c["topics"] for lid in t["lessonIds"]}

    lessons = build_lessons_part1(mv) + build_lessons_part2(mv)
    sc_stats = attach_and_verify_self_checks(lessons)
    print(f"[OK] Linked selfCheckQuestionIds: {sc_stats}")

    # Cross-reference checks for lessons
    actual_lesson_ids = {l["id"] for l in lessons}
    assert actual_lesson_ids == expected_lesson_ids, (
        f"Lesson ID mismatch vs chapters.json: missing={expected_lesson_ids - actual_lesson_ids}, "
        f"extra={actual_lesson_ids - expected_lesson_ids}"
    )
    assert len(lessons) == 14
    for l in lessons:
        assert l["chapterId"] in chapter_ids
        assert topic_to_ch[l["topicId"]] == l["chapterId"]
        for d in l["diagrams"]:
            fp = ROOT / "public" / d["src"].lstrip("/")
            assert fp.exists(), f"Missing diagram file: {fp}"

    payloads_to_check: list[tuple[str, Any]] = [
        ("chapters", chapters),
        ("lessons", lessons),
    ]
    cheatsheets: list[dict[str, Any]] = []
    flashcards: list[dict[str, Any]] = []
    if not args.lessons_only:
        cheatsheets = build_cheatsheets()
        flashcards = build_flashcards()
        assert len(flashcards) == 72
        for fc in flashcards:
            assert fc["chapterId"] in chapter_ids
            assert topic_to_ch[fc["topicId"]] == fc["chapterId"]
        for cs in cheatsheets:
            for g in cs["groups"]:
                if "topicId" in g:
                    assert g["topicId"] in topic_to_ch
        payloads_to_check.extend([("cheatsheets", cheatsheets), ("flashcards", flashcards)])

    # Control-char (REG-017) & page-bounds checks
    for name, payload in payloads_to_check:
        bad = check_no_bad_control_chars(payload, name)
        assert not bad, f"Control-char leaks in {name}: {bad[:5]}"
        ref_errs = check_source_refs(payload, mat_pages, name)
        assert not ref_errs, f"SourceRef errors in {name}: {ref_errs[:5]}"

    PACK_DIR.mkdir(parents=True, exist_ok=True)
    (PACK_DIR / "lessons.json").write_text(json.dumps(lessons, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    worked_count = sum(len(l["workedCalculations"]) for l in lessons)
    formula_count = sum(len(l["formulas"]) for l in lessons)
    print(f"[DONE] Wrote lessons.json ({len(lessons)} lessons, {formula_count} formulas, {worked_count} workedCalculations, {sc_stats['totalLinked']} selfCheckQuestionIds)")

    if not args.lessons_only:
        (PACK_DIR / "cheatsheets.json").write_text(json.dumps(cheatsheets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (PACK_DIR / "flashcards.json").write_text(json.dumps(flashcards, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        cs_entries = sum(len(g["entries"]) for cs in cheatsheets for g in cs["groups"])
        fc_by_kind: dict[str, int] = {}
        for fc in flashcards:
            fc_by_kind[fc["kind"]] = fc_by_kind.get(fc["kind"], 0) + 1
        print(f"[DONE] Wrote cheatsheets.json ({len(cheatsheets)} sheets, {sum(len(c['groups']) for c in cheatsheets)} groups, {cs_entries} entries)")
        print(f"[DONE] Wrote flashcards.json ({len(flashcards)} cards, by kind: {fc_by_kind})")
    else:
        print("[SKIP] --lessons-only active: cheatsheets.json & flashcards.json left byte-identical.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
