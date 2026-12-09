#!/opt/anaconda3/bin/python3
"""Exam Studio v1.1 Swarm B — Independent IT3190 Math & Theory Verification Suite.

Leaves `scripts/verify_math_it3190.py` untouched and imports it as Method 1,
cross-checking EVERY calculation question (23/23 `scriptVerified`) directly
against `public/packs/it3190/questions.json` and `contexts.json` via an
independent second method (exact `fractions.Fraction`, finite differences,
explicit polynomial feature map, brute-force combinatorics, etc.).

Also runs 6 theoretical/quantitative proofs (#24-#29) supporting Wave B2
verification and answer-conflict resolution in IT3190:
  24. `verify_ck211_010_svm_sv_properties` — SMO dual soft-margin linear SVM
  25. `verify_ck211_030_apriori_c2_combinatorics` — zero pruning at k=2, |C_2|
  26. `verify_ck211_037_svm_decreasing_c_dual_effects` — C down => margin up & outlier deflection down
  27. `verify_ck212_038_rss_zero_properties` — RSS=0 cannot underfit; can fail to generalize
  28. `verify_ck222_045_tx6_support_counts` — full 1- & 2-itemset counts on tx6
  29. `verify_gk261_006_lasso_zero_coef_counterexamples` — y = x^2 => w1 = 0 despite dependence

Usage:
  /opt/anaconda3/bin/python3 -B scripts/verify_math_it3190_v11.py
  /opt/anaconda3/bin/python3 -B scripts/verify_math_it3190_v11.py --json
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import verify_math_it3190 as ref  # noqa: E402

PACK_DIR = ROOT / "public" / "packs" / "it3190"


def load_pack() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    qs = json.loads((PACK_DIR / "questions.json").read_text(encoding="utf-8"))
    ctxs = json.loads((PACK_DIR / "contexts.json").read_text(encoding="utf-8"))
    return {q["id"]: q for q in qs}, {c["id"]: c for c in ctxs}


def opt_text(q: Dict[str, Any], oid: str) -> str:
    for o in q["options"]:
        if o["id"] == oid:
            return o["text"]
    raise KeyError(f"{q['id']}: missing option {oid}")


def frac_ols_1d(xs: Sequence[Fraction], ys: Sequence[Fraction]) -> Tuple[Fraction, Fraction, Fraction]:
    """Exact rational simple linear regression y = w0 + w1 * x returning (w0, w1, rss)."""
    n = Fraction(len(xs))
    mx = sum(xs) / n
    my = sum(ys) / n
    s_xx = sum((x - mx) ** 2 for x in xs)
    s_xy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    w1 = s_xy / s_xx
    w0 = my - w1 * mx
    rss = sum((y - (w0 + w1 * x)) ** 2 for x, y in zip(xs, ys))
    return w0, w1, rss


def frac_solve_2x2(a: Fraction, b: Fraction, c: Fraction, d: Fraction, r1: Fraction, r2: Fraction) -> Tuple[Fraction, Fraction]:
    det = a * d - b * c
    assert det != 0, "Singular 2x2 system"
    return (d * r1 - b * r2) / det, (-c * r1 + a * r2) / det


def solve_linear_svm_dual_smo(
    X: Sequence[Sequence[float]],
    y: Sequence[int],
    C: float,
    tol: float = 1e-10,
    max_passes: int = 800,
) -> Dict[str, Any]:
    """Deterministic Platt-style simplified SMO solver for linear soft-margin SVM:

      min_{w, b, xi >= 0} 0.5 * ||w||^2 + C * sum_i xi_i
      s.t. y_i (w . x_i + b) >= 1 - xi_i
    """
    m = len(X)
    d = len(X[0])
    K = [[sum(X[i][t] * X[j][t] for t in range(d)) for j in range(m)] for i in range(m)]
    alpha = [0.0] * m
    b = 0.0

    def margin_fn(i: int) -> float:
        return sum(alpha[j] * y[j] * K[j][i] for j in range(m)) + b

    passes = 0
    while passes < max_passes:
        changed = 0
        for i in range(m):
            Ei = margin_fn(i) - y[i]
            ri = y[i] * Ei
            if (ri < -tol and alpha[i] < C) or (ri > tol and alpha[i] > 0.0):
                # Deterministic partner maximizing |Ei - Ej| (fallback sweep)
                best_j = -1
                best_step = -1.0
                for j in range(m):
                    if j == i:
                        continue
                    diff = abs(Ei - (margin_fn(j) - y[j]))
                    if diff > best_step:
                        best_step = diff
                        best_j = j
                candidates = [best_j] + [j for j in range(m) if j not in (i, best_j)]
                for j in candidates:
                    Ej = margin_fn(j) - y[j]
                    ai_old, aj_old = alpha[i], alpha[j]
                    if y[i] != y[j]:
                        L = max(0.0, aj_old - ai_old)
                        H = min(C, C + aj_old - ai_old)
                    else:
                        L = max(0.0, ai_old + aj_old - C)
                        H = min(C, ai_old + aj_old)
                    if H - L <= 1e-15:
                        continue
                    eta = 2.0 * K[i][j] - K[i][i] - K[j][j]
                    if eta >= -1e-15:
                        # Coincident points (K_ii + K_jj - 2 K_ij == 0): linear dual along segment
                        slope = y[j] * (Ej - Ei)
                        aj_new = L if slope > 0 else (H if slope < 0 else aj_old)
                    else:
                        aj_new = aj_old - y[j] * (Ei - Ej) / eta
                        aj_new = min(H, max(L, aj_new))
                    if abs(aj_new - aj_old) < 1e-12:
                        continue
                    ai_new = ai_old + y[i] * y[j] * (aj_old - aj_new)
                    b1 = b - Ei - y[i] * (ai_new - ai_old) * K[i][i] - y[j] * (aj_new - aj_old) * K[i][j]
                    b2 = b - Ej - y[i] * (ai_new - ai_old) * K[i][j] - y[j] * (aj_new - aj_old) * K[j][j]
                    if 0.0 < ai_new < C:
                        b = b1
                    elif 0.0 < aj_new < C:
                        b = b2
                    else:
                        b = 0.5 * (b1 + b2)
                    alpha[i] = ai_new
                    alpha[j] = aj_new
                    changed += 1
                    break
        passes = 0 if changed else passes + 1

    w = [sum(alpha[i] * y[i] * X[i][t] for i in range(m)) for t in range(d)]
    # Refine b from strictly free support vectors if present, else minimize 1D hinge primal loss
    free_sv = [i for i in range(m) if 1e-6 * C < alpha[i] < C * (1.0 - 1e-6)]
    if free_sv:
        b = sum(y[i] - sum(w[t] * X[i][t] for t in range(d)) for i in free_sv) / len(free_sv)
    else:
        knots = sorted(set(y[i] - sum(w[t] * X[i][t] for t in range(d)) for i in range(m)))
        b = min(
            knots,
            key=lambda bc: sum(max(0.0, 1.0 - y[i] * (sum(w[t] * X[i][t] for t in range(d)) + bc)) for i in range(m)),
        )
    w_norm = math.sqrt(sum(wt * wt for wt in w))
    xi = [max(0.0, 1.0 - y[i] * (sum(w[t] * X[i][t] for t in range(d)) + b)) for i in range(m)]
    primal = 0.5 * w_norm * w_norm + C * sum(xi)
    dual = sum(alpha) - 0.5 * sum(alpha[i] * alpha[j] * y[i] * y[j] * K[i][j] for i in range(m) for j in range(m))
    sv_indices = [i for i, a in enumerate(alpha) if a > 1e-6]
    strictly_wrong = sum(1 for i in range(m) if y[i] * (sum(w[t] * X[i][t] for t in range(d)) + b) < -1e-9)
    return {
        "w": w,
        "b": b,
        "w_norm": w_norm,
        "alpha": alpha,
        "sv_indices": sv_indices,
        "n_sv": len(sv_indices),
        "primal": primal,
        "dual": dual,
        "gap": abs(primal - dual),
        "strictly_wrong": strictly_wrong,
    }


def parse_itemset(cell: str) -> frozenset[str]:
    inner = cell.strip().strip("{}")
    return frozenset(tok.strip() for tok in inner.split(",") if tok.strip())


# ---------------------------------------------------------------------------
# 23 Baseline `scriptVerified` Calculation Checks (Dual-Method Cross-Check)
# ---------------------------------------------------------------------------

def verify_ck211_002(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck211-002"]
    pts = [[0.0, 2.0], [0.0, 1.0], [1.0, 0.0]]
    r1 = ref.kmeans_run(pts, [[0.0, 2.0], [0.0, 1.0]])
    # Method 2: exact Fraction coordinates
    A, B, C = (Fraction(0), Fraction(2)), (Fraction(0), Fraction(1)), (Fraction(1), Fraction(0))
    d2 = lambda p, r: (p[0] - r[0]) ** 2 + (p[1] - r[1]) ** 2
    assert d2(C, B) == 2 < d2(C, A) == 5
    m1 = A
    m2 = ((B[0] + C[0]) / 2, (B[1] + C[1]) / 2)
    assert m2 == (Fraction(1, 2), Fraction(1, 2))
    assert d2(B, m2) == Fraction(1, 2) < d2(B, m1) == 1
    assert d2(A, m1) == 0 < d2(A, m2) == Fraction(5, 2)
    assert d2(C, m2) == Fraction(1, 2) < d2(C, m1) == 5
    sse_ab = d2(A, m1) + d2(B, m2) + d2(C, m2)
    sse_opt = d2(A, (Fraction(0), Fraction(3, 2))) + d2(B, (Fraction(0), Fraction(3, 2))) + 0
    assert sse_ab == 1 and sse_opt == Fraction(1, 2)
    assert [round(v, 9) for v in r1["centroids"][0]] == [0.0, 2.0]
    assert [round(v, 9) for v in r1["centroids"][1]] == [0.5, 0.5]
    assert q["correctOptionIds"] == ["opt-b"]
    return f"m1=(0,2), m2=(0.5,0.5), SSE_init_AB={float(sse_ab)} vs SSE_opt={float(sse_opt)}"


def _load_knn8(ctxs: Dict[str, Any]) -> Tuple[List[List[float]], List[str]]:
    rows = ctxs["it3190-ctx-knn-8rows"]["tableData"]["rows"]
    assert len(rows) == 8
    return [[float(r[0]), float(r[1])] for r in rows], [str(r[2]) for r in rows]


def verify_ck211_018(qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck211-018"]
    X, y = _load_knn8(ctxs)
    r1 = ref.knn_classify(X, y, [1.0, 1.0], k=7, metric="euclidean")
    # Method 2: exact squared Euclidean distances
    d2s = sorted((((p[0] - 1) ** 2 + (p[1] - 1) ** 2), lbl, p) for p, lbl in zip(X, y))
    assert d2s[6][0] == 4 < d2s[7][0] == 5 and d2s[7][1] == "c1"
    votes = Counter(lbl for _, lbl, _ in d2s[:7])
    assert r1["predicted"] == "c2" and votes == Counter({"c2": 4, "c1": 3})
    assert q["correctOptionIds"] == ["opt-c"] and "c_2" in opt_text(q, "opt-c")
    return f"k=7 Euclid: c2=4, c1=3 (excluded {d2s[7][2]} d^2=5)"


def verify_ck212_017(qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck212-017"]
    X, y = _load_knn8(ctxs)
    r1 = ref.knn_classify(X, y, [1.0, 1.0], k=3, metric="euclidean")
    d2s = sorted((((p[0] - 1) ** 2 + (p[1] - 1) ** 2), lbl) for p, lbl in zip(X, y))
    assert d2s[2][0] == 1 < d2s[3][0] == 2
    votes = Counter(lbl for _, lbl in d2s[:3])
    assert r1["predicted"] == "c1" and votes == Counter({"c1": 3})
    assert q["correctOptionIds"] == ["opt-c"] and "c_1" in opt_text(q, "opt-c")
    return "k=3 Euclid: c1=3, c2=0 (all at d=1)"


def verify_ck211_033(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck211-033"]
    counts = {parse_itemset(r[0]): int(r[1]) for r in q["tableData"]["rows"]}
    minsup = 6
    f2 = {k for k, v in counts.items() if v >= minsup}
    infreq2 = {k for k, v in counts.items() if v < minsup}
    assert infreq2 == {frozenset({"i1", "i4"})} and counts[frozenset({"i1", "i4"})] == 4
    items = sorted(set().union(*counts.keys()))
    pruned3 = [
        frozenset(c)
        for c in itertools.combinations(items, 3)
        if not all(frozenset(sub) in f2 for sub in itertools.combinations(c, 2))
    ]
    kept3 = [
        frozenset(c)
        for c in itertools.combinations(items, 3)
        if all(frozenset(sub) in f2 for sub in itertools.combinations(c, 2))
    ]
    assert frozenset({"i1", "i2", "i4"}) in pruned3
    assert frozenset({"i1", "i2", "i3"}) in kept3 and frozenset({"i2", "i3", "i4"}) in kept3
    assert q["correctOptionIds"] == ["opt-b"]
    return f"infreq2={{i1,i4}}(4<6); pruned3 includes {{i1,i2,i4}}, kept {{i1,i2,i3}} & {{i2,i3,i4}}"


def verify_ck242_028(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck242-028"]
    rows = q["tableData"]["rows"]
    assert len(rows) == 10
    ages = [r[0] for r in rows]
    incs = [r[1] for r in rows]
    labels = [r[2] for r in rows]
    ig_inc = ref.information_gain([6, 4], [[5, 0], [1, 4]])
    ig_age = ref.information_gain([6, 4], [[2, 2], [2, 2], [2, 0]])
    gr_inc = ref.gain_ratio([6, 4], [[5, 0], [1, 4]])["gain_ratio"]
    gr_age = ref.gain_ratio([6, 4], [[2, 2], [2, 2], [2, 0]])["gain_ratio"]
    # Verify contingency counts straight from pack table rows
    assert Counter(labels) == Counter({"Yes": 6, "No": 4})
    assert [Counter(y for a, y in zip(incs, labels) if a == v) for v in ("High", "Low")] == [
        Counter({"Yes": 5}), Counter({"Yes": 1, "No": 4})
    ]
    assert [Counter(y for a, y in zip(ages, labels) if a == v) for v in ("Young", "Old", "Medium")] == [
        Counter({"Yes": 2, "No": 2}), Counter({"Yes": 2, "No": 2}), Counter({"Yes": 2})
    ]
    # Method 2: direct binary entropy formula
    h = lambda p: 0.0 if p in (0.0, 1.0) else -(p * math.log2(p) + (1 - p) * math.log2(1 - p))
    hs = h(6 / 10)
    hs_inc = 0.5 * h(5 / 5) + 0.5 * h(1 / 5)
    hs_age = 0.4 * h(2 / 4) + 0.4 * h(2 / 4) + 0.2 * h(2 / 2)
    assert math.isclose(ig_inc, hs - hs_inc, abs_tol=1e-12)
    assert math.isclose(ig_age, hs - hs_age, abs_tol=1e-12)
    assert ig_inc > ig_age and gr_inc > gr_age
    assert q["correctOptionIds"] == ["opt-a"] and "Income" in opt_text(q, "opt-a")
    return f"H(S)={hs:.4f}, IG(Income)={ig_inc:.4f} > IG(Age)={ig_age:.4f} (GR: {gr_inc:.4f} > {gr_age:.4f})"


def verify_ck221_022(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck221-022"]
    rows = q["tableData"]["rows"]
    tp, fn, tot_p = rows[0][1], rows[0][2], rows[0][3]
    fp, tn, tot_n = rows[1][1], rows[1][2], rows[1][3]
    assert tp + fn == tot_p and fp + tn == tot_n and tot_p + tot_n == rows[2][3] == 10000
    m1 = ref.confusion_metrics(tp=tp, fp=fp, fn=fn, tn=tn)["accuracy"]
    m2 = Fraction(tp + tn, tot_p + tot_n)
    assert math.isclose(m1, float(m2), abs_tol=1e-12) and m2 == Fraction(9542, 10000)
    assert q["correctOptionIds"] == ["opt-c"] and "6954" in opt_text(q, "opt-c") and "2588" in opt_text(q, "opt-c")
    return f"Accuracy = ({tp}+{tn})/10000 = {float(m2):.4f}"


def verify_ck222_041(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck222-041"]
    clusters = {
        "C1": [(0, 6), (6, 0)],
        "C2": [(2, 2), (4, 4), (6, 6)],
        "C3": [(5, 5), (7, 7)],
    }
    pts = [list(p) for grp in clusters.values() for p in grp]
    assign = [0, 0, 1, 1, 1, 2, 2]
    r1, empty_clusters = ref.kmeans_update_centroids(pts, assign, [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]])
    m2 = {k: (Fraction(sum(p[0] for p in v), len(v)), Fraction(sum(p[1] for p in v), len(v))) for k, v in clusters.items()}
    assert m2 == {"C1": (3, 3), "C2": (4, 4), "C3": (6, 6)} and empty_clusters == []
    assert r1 == [[3.0, 3.0], [4.0, 4.0], [6.0, 6.0]]
    assert q["correctOptionIds"] == ["opt-a"]
    return "C1=(3,3), C2=(4,4), C3=(6,6)"


def verify_ck242_015(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-ck242-015"]
    d1 = ref.euclidean_distance([1, 7], [4, 3])
    d2_sq = (4 - 1) ** 2 + (3 - 7) ** 2
    assert d2_sq == 25 and math.isclose(d1, 5.0, abs_tol=1e-12)
    assert q["correctOptionIds"] == ["opt-e"] and "5" in opt_text(q, "opt-e")
    return "d_2((1,7),(4,3)) = sqrt(9+16) = 5.0"


def verify_gk261_002(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gk261-002"]
    xs_s = ["1", "1.02", "3", "-2.5", "1.44", "5"]
    ys_s = ["-2", "-0.17", "1.61", "-2", "0.1", "3.36"]
    r1 = ref.ols_1d([float(v) for v in xs_s], [float(v) for v in ys_s])
    w0, w1, rss = frac_ols_1d([Fraction(v) for v in xs_s], [Fraction(v) for v in ys_s])
    assert math.isclose(r1["intercept"], float(w0), abs_tol=1e-11)
    assert math.isclose(r1["slope"], float(w1), abs_tol=1e-11)
    assert -1.0 <= float(w0) <= -0.5 and 0.7 <= float(w1) <= 0.8
    assert q["correctOptionIds"] == ["opt-d"]
    return f"w0={float(w0):.6f} in [-1,-0.5], w1={float(w1):.6f} in [0.7,0.8], RSS={float(rss):.6f}"


def verify_gk261_001(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gk261-001"]
    vals_s = ["1.75", "1.71", "1.68", "1.72", "1.77", "1.74", "1.80", "1.85", "1.65", "1.91"]
    vf = [Frac := Fraction(v) for v in vals_s]
    mu = sum(vf) / Fraction(len(vf))
    var_mle = sum((x - mu) ** 2 for x in vf) / Fraction(len(vf))
    var_unbiased = sum((x - mu) ** 2 for x in vf) / Fraction(len(vf) - 1)
    std_mle = math.sqrt(float(var_mle))
    std_unbiased = math.sqrt(float(var_unbiased))
    # Cross-check with E[X^2] - (E[X])^2 identity
    var_alt = sum(x * x for x in vf) / Fraction(10) - mu * mu
    assert var_mle == var_alt and mu == Fraction("1.758")
    assert f"{std_mle:.3f}" == "0.074" and f"{std_unbiased:.3f}" == "0.078"
    assert q["correctOptionIds"] == ["opt-b"] and "0.074" in opt_text(q, "opt-b")
    return f"mu={float(mu):.3f}, std_mle={std_mle:.6f} (->0.074; unbiased={std_unbiased:.6f})"


def verify_gk261_009(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gk261-009"]
    data = [
        ([1.75, 1.80], "+1"), ([1.71, 1.68], "+1"), ([1.68, 1.85], "+1"), ([1.72, 1.71], "+1"), ([1.77, 1.68], "+1"),
        ([1.74, 1.65], "-1"), ([1.80, 1.85], "-1"), ([1.85, 1.50], "-1"), ([1.65, 1.76], "-1"), ([1.91, 1.65], "-1"),
    ]
    X, y = [p for p, _ in data], [lbl for _, lbl in data]
    r1 = ref.knn_classify(X, y, [1.70, 1.75], k=3, metric="manhattan")
    # Method 2: exact integer scaling x100
    d1s = sorted((abs(round(p[0] * 100) - 170) + abs(round(p[1] * 100) - 175), lbl, p) for p, lbl in data)
    assert [d for d, _, _ in d1s[:4]] == [6, 6, 8, 10]
    votes = Counter(lbl for _, lbl, _ in d1s[:3])
    assert r1["predicted"] == "+1" and votes == Counter({"+1": 2, "-1": 1})
    assert q["correctOptionIds"] == ["opt-c"] and "+1" in opt_text(q, "opt-c")
    return "k=3 Manhattan: +1=2, -1=1 (top-4 scaled L1 = [6, 6, 8, 10])"


def verify_gk261_024(qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gk261-024"]
    rows = ctxs["it3190-ctx-ols-4pts"]["tableData"]["rows"]
    X = [[float(r[1])] for r in rows]
    y = [float(r[2]) for r in rows]
    lam = Fraction(2, 5)
    # Method 1: verify_math_it3190
    r_pen = ref.ridge_fit(X, y, alpha=0.4, fit_intercept=True, penalize_intercept=True)
    r_nopen = ref.ridge_fit(X, y, alpha=0.4, fit_intercept=True, penalize_intercept=False)
    j_pen_1 = r_pen["mse"] * 4 + 0.4 * (r_pen["intercept"] ** 2 + r_pen["coefficients"][0] ** 2)
    j_nopen_1 = r_nopen["mse"] * 4 + 0.4 * (r_nopen["coefficients"][0] ** 2)
    # Method 2: exact Fraction 2x2 normal equation (A^T A + lam I_2) w = A^T y (per L3 p.15)
    xs = [Fraction(r[1]) for r in rows]
    ys = [Fraction(r[2]) for r in rows]
    w0, w1 = frac_solve_2x2(
        Fraction(4) + lam, sum(xs), sum(xs), sum(x * x for x in xs) + lam,
        sum(ys), sum(x * y_i for x, y_i in zip(xs, ys)),
    )
    rss = sum((y_i - w0 - w1 * x) ** 2 for x, y_i in zip(xs, ys))
    j_pen_2 = rss + lam * (w0 * w0 + w1 * w1)
    assert math.isclose(j_pen_1, float(j_pen_2), abs_tol=1e-12)
    assert f"{float(j_pen_2):.3f}" == "7.110" and f"{j_nopen_1:.3f}" == "4.754"
    assert q["correctOptionIds"] == ["opt-d"] and "7.110" in opt_text(q, "opt-d")
    return f"J_pen_intercept={float(j_pen_2):.6f} (->7.110, w=({float(w0):.4f},{float(w1):.4f})); slope_only={j_nopen_1:.6f}"


def verify_gk261_034(qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gk261-034"]
    rows = ctxs["it3190-ctx-ols-4pts"]["tableData"]["rows"]
    xs = [Fraction(r[1]) for r in rows]
    ys = [Fraction(r[2]) for r in rows]
    w0, w1, rss = frac_ols_1d(xs, ys)
    r1 = ref.ols_1d([float(x) for x in xs], [float(y) for y in ys])
    assert w0 == Fraction(107, 35) and w1 == Fraction(-6, 35) and rss == Fraction(166, 35)
    assert math.isclose(r1["mse"] * 4, float(rss), abs_tol=1e-12)
    assert f"{float(rss):.3f}" == "4.743"
    assert q["correctOptionIds"] == ["opt-a"] and "4.743" in opt_text(q, "opt-a")
    return f"w0=107/35, w1=-6/35, RSS=166/35={float(rss):.6f} (->4.743)"


def verify_gen_001(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-001"]
    val = Fraction(25 - 10, 60 - 10)
    assert val == Fraction(3, 10)
    assert q["correctOptionIds"] == ["opt-b"] and "0.3" in opt_text(q, "opt-b")
    return "minmax(25; 10, 60) = 15/50 = 0.3"


def verify_gen_004(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-004"]
    lim = 1.0 - math.exp(-1.0)
    approx_n = 1.0 - (1.0 - 1.0 / 1_000_000) ** 1_000_000
    assert math.isclose(lim, approx_n, abs_tol=1e-6) and f"{lim*100:.1f}" == "63.2"
    assert q["correctOptionIds"] == ["opt-a"] and "63.2" in opt_text(q, "opt-a")
    return f"1 - e^-1 = {lim*100:.4f}% (N=1e6: {approx_n*100:.4f}%)"


def verify_gen_005(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-005"]
    r1 = ref.confusion_metrics(tp=40, fp=10, fn=30, tn=120)
    p, r = Fraction(40, 50), Fraction(40, 70)
    f1 = 2 * p * r / (p + r)
    assert p == Fraction(4, 5) and r == Fraction(4, 7) and f1 == Fraction(2, 3)
    assert math.isclose(r1["f1"], float(f1), abs_tol=1e-12)
    assert q["correctOptionIds"] == ["opt-b"]
    return "P=4/5=0.80, R=4/7≈0.571, F1=2/3≈0.667"


def verify_gen_007(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-007"]
    num = Fraction(6, 10) * Fraction(2, 10)
    den = num + Fraction(1, 10) * Fraction(8, 10)
    post = num / den
    assert post == Fraction(3, 5)
    assert q["correctOptionIds"] == ["opt-d"] and "0.60" in opt_text(q, "opt-d")
    return "P(c=1|x) = 0.12 / 0.20 = 0.60"


def verify_gen_009(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-009"]
    p1 = 0.5 * ref.gaussian_pdf(0.0, mean=0.0, variance=1.0)
    p2 = 0.5 * ref.gaussian_pdf(0.0, mean=2.0, variance=1.0)
    g1 = p1 / (p1 + p2)
    g2 = 1.0 / (1.0 + math.exp(-2.0))
    assert math.isclose(g1, g2, abs_tol=1e-12) and f"{g1:.3f}" == "0.881"
    assert q["correctOptionIds"] == ["opt-c"] and "0.881" in opt_text(q, "opt-c")
    return f"gamma(z_i1) = 1/(1+e^-2) = {g1:.6f}"


def verify_gen_010(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-010"]
    xs = [Fraction(0), Fraction(2), Fraction(4)]
    gs = [Fraction(4, 5), Fraction(1, 5), Fraction(0)]
    n1 = sum(gs)
    mu1 = sum(x * g for x, g in zip(xs, gs)) / n1
    pi1 = n1 / Fraction(len(xs))
    assert n1 == 1 and mu1 == Fraction(2, 5) and pi1 == Fraction(1, 3)
    assert q["correctOptionIds"] == ["opt-d"]
    return "N1=1.0, mu1_new=0.4, pi1_new=1/3"


def verify_gen_012(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-012"]
    s0 = ref.sigmoid(0.0)
    ds_exact = s0 * (1.0 - s0)
    h = 1e-6
    ds_fd = (ref.sigmoid(h) - ref.sigmoid(-h)) / (2 * h)
    assert math.isclose(ds_exact, 0.25, abs_tol=1e-12)
    assert math.isclose(ds_fd, 0.25, abs_tol=1e-10)
    assert q["correctOptionIds"] == ["opt-a"] and "0.25" in opt_text(q, "opt-a")
    return f"sigma(0)={s0}, sigma'(0)={ds_exact} (central FD={ds_fd:.10f})"


def verify_gen_013(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-013"]
    x, z = [1.0, 2.0], [3.0, 1.0]
    k1 = ref.poly_kernel(x, z, degree=2, coef0=1.0)
    # Method 2: explicit 6D feature map phi(u) = [1, sqrt(2) u1, sqrt(2) u2, u1^2, sqrt(2) u1 u2, u2^2]
    s2 = math.sqrt(2.0)
    phi = lambda u: [1.0, s2 * u[0], s2 * u[1], u[0] ** 2, s2 * u[0] * u[1], u[1] ** 2]
    k2 = sum(a * b for a, b in zip(phi(x), phi(z)))
    assert math.isclose(k1, 36.0, abs_tol=1e-12) and math.isclose(k2, 36.0, abs_tol=1e-12)
    assert q["correctOptionIds"] == ["opt-b"] and "36" in opt_text(q, "opt-b")
    return f"K((1,2),(3,1)) = {k1} == phi(x).phi(z) = {k2:.6f}"


def verify_gen_014(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-014"]
    m1 = ref.svm_margin([3.0, 4.0])["margin"]
    # Method 2: distance along normal from H^- (3x1+4x2-1=-1 -> (0,0)) to H^+ (3x1+4x2-1=1 -> t*(3,4) with 25t=2)
    t = Fraction(2, 25)
    m2 = math.sqrt(float((3 * t) ** 2 + (4 * t) ** 2))
    assert math.isclose(m1, 0.4, abs_tol=1e-12) and math.isclose(m2, 0.4, abs_tol=1e-12)
    assert q["correctOptionIds"] == ["opt-d"] and "0.4" in opt_text(q, "opt-d")
    return "margin = 2/||[3,4]||_2 = 2/5 = 0.4"


def verify_gen_015(qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    q = qs["it3190-q-gen-015"]
    txs = [parse_itemset(r[1]) for r in ctxs["it3190-ctx-tx6-apriori"]["tableData"]["rows"]]
    assert len(txs) == 6
    c_a = sum(1 for t in txs if "A" in t)
    c_ab = sum(1 for t in txs if {"A", "B"} <= t)
    sup = Fraction(c_ab, len(txs))
    conf = Fraction(c_ab, c_a)
    r1 = ref.apriori_metrics([sorted(t) for t in txs], ["A"], ["B"])
    assert sup == Fraction(1, 2) and conf == Fraction(3, 5)
    assert math.isclose(r1["support"], float(sup), abs_tol=1e-12)
    assert math.isclose(r1["confidence"], float(conf), abs_tol=1e-12)
    assert q["correctOptionIds"] == ["opt-a"]
    return "sup(A->B)=3/6=0.50, conf(A->B)=3/5=0.60"


# ---------------------------------------------------------------------------
# 6 New Wave B2 Theoretical / Quantitative Checks
# ---------------------------------------------------------------------------

def verify_ck211_010_svm_sv_properties(_qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    # (a) & (d): Always n_sv >= 2 and never misclassifies all m points across separable/overlapping/imbalanced & C values
    datasets = [
        ("sep_2", [[0.0, 0.0], [2.0, 0.0]], [1, -1]),
        ("sep_iso3", [[0.0, -1.0], [0.0, 1.0], [2.0, 0.0]], [1, 1, -1]),
        ("imbal_5", [[0.0], [0.1], [0.2], [0.3], [0.15]], [1, 1, 1, 1, -1]),
        ("overlap_6", [[-0.2], [0.0], [0.2], [-0.1], [0.1], [0.3]], [1, 1, 1, -1, -1, -1]),
    ]
    for name, X, y in datasets:
        m = len(X)
        m_min = min(y.count(1), y.count(-1))
        for C in (0.05, 1.0, 50.0):
            sol = solve_linear_svm_dual_smo(X, y, C)
            assert sol["gap"] < 1e-4, f"{name} C={C} duality gap={sol['gap']}"
            assert sol["n_sv"] >= 2, f"{name} C={C} had {sol['n_sv']} SVs"
            assert sol["primal"] <= 2.0 * C * m_min + 1e-5
            assert sol["strictly_wrong"] < m, f"{name} C={C} misclassified all points"

    # (b): n_sv depends on C
    X_c = [[-3.0], [-1.5], [-0.4], [0.4], [1.5], [3.0]]
    y_c = [-1, -1, -1, 1, 1, 1]
    sv_small_c = solve_linear_svm_dual_smo(X_c, y_c, C=0.1)["n_sv"]
    sv_large_c = solve_linear_svm_dual_smo(X_c, y_c, C=100.0)["n_sv"]
    assert sv_small_c > sv_large_c

    # (c) vs (e): n_sv depends on m in BOTH distinct hard-margin (m=2->2, m=3->3) AND distinct overlapping soft-margin
    s2 = solve_linear_svm_dual_smo([[0.0, 0.0], [2.0, 0.0]], [1, -1], C=100.0)
    s3 = solve_linear_svm_dual_smo([[0.0, -1.0], [0.0, 1.0], [2.0, 0.0]], [1, 1, -1], C=100.0)
    assert s2["n_sv"] == 2 and s3["n_sv"] == 3
    assert [round(a, 4) for a in s3["alpha"]] == [0.25, 0.25, 0.5]
    sv_by_m = []
    for k in (2, 5, 10):
        m = 2 * k
        Xm = [[0.01 * i] for i in range(m)]
        ym = [1 if i % 2 == 0 else -1 for i in range(m)]
        sm = solve_linear_svm_dual_smo(Xm, ym, C=1.0)
        assert sm["gap"] < 1e-4 and sm["n_sv"] == m
        sv_by_m.append((m, sm["n_sv"]))
    return f"hard-margin SV(m=2->2, m=3->3 alpha=[0.25,0.25,0.5]); C-dep SV({sv_small_c}>{sv_large_c}); soft-margin SV={sv_by_m}"


def verify_ck211_030_apriori_c2_combinatorics(_qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    # For k=2, every 1-subset of a pair {a, b} (a, b in F_1) is already in F_1 => 0 pruned
    for n in (5, 20, 50):
        f1 = {frozenset([i]) for i in range(n)}
        joined = [frozenset(pair) for pair in itertools.combinations(range(n), 2)]
        pruned = [c for c in joined if any(frozenset(s) not in f1 for s in itertools.combinations(c, 1))]
        assert len(joined) == math.comb(n, 2) and len(pruned) == 0
    c2_1e4 = math.comb(10_000, 2)
    c2_1e5 = math.comb(100_000, 2)
    assert c2_1e4 == 49_995_000 and c2_1e5 == 4_999_950_000
    return f"k=2 prune_rate=0%; |F1|=1e4=>|C2|={c2_1e4:,} (~{c2_1e4*4/1e6:.0f} MB); |F1|=1e5=>|C2|={c2_1e5:,} (~{c2_1e5*4/1e9:.1f} GB)"


def verify_ck211_037_svm_decreasing_c_dual_effects(_qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    # Clean linearly separable 2D data along x1 axis (true normal = (1, 0)) + 1 tilted outlier
    X_clean = [[-2.0, -1.0], [-2.0, 0.0], [-2.0, 1.0], [2.0, -1.0], [2.0, 0.0], [2.0, 1.0]]
    y_clean = [-1, -1, -1, 1, 1, 1]
    X_out = X_clean + [[1.2, 1.8]]
    y_out = y_clean + [-1]  # outlier invading positive half-space asymmetrically

    clean = solve_linear_svm_dual_smo(X_clean, y_clean, C=10.0)
    hi = solve_linear_svm_dual_smo(X_out, y_out, C=50.0)
    lo = solve_linear_svm_dual_smo(X_out, y_out, C=0.2)
    assert clean["gap"] < 1e-4 and hi["gap"] < 1e-3 and lo["gap"] < 1e-4

    margin_hi = 2.0 / hi["w_norm"]
    margin_lo = 2.0 / lo["w_norm"]
    cos_angle = lambda u, v: (u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
    deg_hi = math.degrees(math.acos(max(-1.0, min(1.0, cos_angle(clean["w"], hi["w"])))))
    deg_lo = math.degrees(math.acos(max(-1.0, min(1.0, cos_angle(clean["w"], lo["w"])))))
    assert margin_lo > margin_hi, "Expected wider margin when C decreases"
    assert lo["alpha"][-1] < hi["alpha"][-1], "Expected smaller outlier dual weight when C decreases"
    assert deg_lo < deg_hi, "Expected smaller hyperplane deflection from outlier when C decreases"
    return (
        f"C=50->0.2: margin {margin_hi:.3f}->{margin_lo:.3f} (wider, opt-b); "
        f"outlier alpha {hi['alpha'][-1]:.3f}->{lo['alpha'][-1]:.3f}, deflection {deg_hi:.1f}°->{deg_lo:.1f}° (opt-c)"
    )


def verify_ck212_038_rss_zero_properties(_qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    # True line y = 2x + 1; 2 noisy observations (0, 1) and (1, 10) yield exact RSS_train = 0
    w0, w1, rss = frac_ols_1d([Fraction(0), Fraction(1)], [Fraction(1), Fraction(10)])
    assert w0 == 1 and w1 == 9 and rss == 0
    unseen_err = (2 * 5 + 1 - (w0 + w1 * 5)) ** 2
    assert unseen_err == 1225 > 0
    return f"2-pt noisy fit y={w0}+{w1}x has RSS_train=0 (cannot underfit) yet squared error at x=5 is {unseen_err}"


def verify_ck222_045_tx6_support_counts(_qs: Dict[str, Any], ctxs: Dict[str, Any]) -> str:
    txs = [parse_itemset(r[1]) for r in ctxs["it3190-ctx-tx6-apriori"]["tableData"]["rows"]]
    c1 = {it: sum(1 for t in txs if it in t) for it in ("A", "B", "C", "D", "E")}
    assert c1 == {"A": 5, "B": 3, "C": 2, "D": 3, "E": 2}
    c2 = {a + b: sum(1 for t in txs if {a, b} <= t) for a, b in itertools.combinations("ABCDE", 2)}
    expected_c2 = {"AB": 3, "AC": 1, "AD": 2, "AE": 2, "BC": 0, "BD": 1, "BE": 1, "CD": 1, "CE": 0, "DE": 1}
    assert c2 == expected_c2
    return f"tx6 c1={c1}, nonzero_c2={sum(1 for v in c2.values() if v > 0)}/10 verified"


def verify_gk261_006_lasso_zero_coef_counterexamples(_qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    xs = [Fraction(v) for v in (-2, -1, 0, 1, 2)]
    ys = [x * x for x in xs]
    w0, w1, _ = frac_ols_1d(xs, ys)
    assert w0 == 2 and w1 == 0  # Hence for every lambda >= 0, subgradient 0 in [-lambda, lambda] => w1_lasso = 0
    return "y=x^2 on {-2,-1,0,1,2}: w1_OLS = w1_LASSO = 0 for all lambda>=0 despite exact dependence"


def verify_gk261_011_supervised_discretization(qs: Dict[str, Any], _ctxs: Dict[str, Any]) -> str:
    data = sorted([
        (1.75, "Y"), (1.71, "Y"), (1.68, "Y"), (1.72, "Y"), (1.77, "Y"),
        (1.74, "N"), (1.80, "N"), (1.85, "N"), (1.65, "N"), (1.91, "N"),
    ])
    assert len(data) == 10 and len({x for x, _ in data}) == 10
    labels = [y for _, y in data]
    assert labels == ["N", "Y", "Y", "Y", "N", "Y", "Y", "N", "N", "N"]
    midpoints = [round((data[i][0] + data[i + 1][0]) / 2, 4) for i in range(9) if labels[i] != labels[i + 1]]
    assert midpoints == [1.665, 1.73, 1.745, 1.785]
    intervals = len(midpoints) + 1
    assert intervals == 5

    def ent(seq: List[str]) -> float:
        n = len(seq)
        return -sum((c / n) * math.log2(c / n) for c in (seq.count("Y"), seq.count("N")) if c > 0)

    h_d = ent(labels)
    assert abs(h_d - 1.0) < 1e-12
    igs = {}
    for t in midpoints:
        left = [y for x, y in data if x <= t]
        right = [y for x, y in data if x > t]
        ig = h_d - (len(left) / 10) * ent(left) - (len(right) / 10) * ent(right)
        igs[t] = round(ig, 4)
    assert igs == {1.665: 0.108, 1.73: 0.1245, 1.745: 0.029, 1.785: 0.3958}, f"Unexpected IGs: {igs}"
    # Fayyad-Irani MDLP stopping threshold at best split t=1.785 (left: 5Y/2N k1=2, right: 0Y/3N k2=1)
    h1 = ent([y for x, y in data if x <= 1.785])
    delta = math.log2(3**2 - 2) - (2 * h_d - 2 * h1 - 0.0)
    mdlp_thresh = (math.log2(9) + delta) / 10
    assert abs(round(mdlp_thresh, 4) - 0.5704) < 1e-4 and igs[1.785] < mdlp_thresh
    q = qs["it3190-q-gk261-011"]
    assert q["verificationStatus"] == "PROVISIONAL" and q["correctOptionIds"] == ["opt-c"]
    return f"10 pts -> 4 midpoints {midpoints} -> 5 pure intervals (PROVISIONAL opt-c); IGs={igs}; MDLP thresh={mdlp_thresh:.4f}"


CHECKS: List[Tuple[str, Callable[[Dict[str, Any], Dict[str, Any]], str]]] = [
    ("it3190-q-ck211-002", verify_ck211_002),
    ("it3190-q-ck211-018", verify_ck211_018),
    ("it3190-q-ck212-017", verify_ck212_017),
    ("it3190-q-ck211-033", verify_ck211_033),
    ("it3190-q-ck242-028", verify_ck242_028),
    ("it3190-q-ck221-022", verify_ck221_022),
    ("it3190-q-ck222-041", verify_ck222_041),
    ("it3190-q-ck242-015", verify_ck242_015),
    ("it3190-q-gk261-002", verify_gk261_002),
    ("it3190-q-gk261-001", verify_gk261_001),
    ("it3190-q-gk261-009", verify_gk261_009),
    ("it3190-q-gk261-024", verify_gk261_024),
    ("it3190-q-gk261-034", verify_gk261_034),
    ("it3190-q-gen-001", verify_gen_001),
    ("it3190-q-gen-004", verify_gen_004),
    ("it3190-q-gen-005", verify_gen_005),
    ("it3190-q-gen-007", verify_gen_007),
    ("it3190-q-gen-009", verify_gen_009),
    ("it3190-q-gen-010", verify_gen_010),
    ("it3190-q-gen-012", verify_gen_012),
    ("it3190-q-gen-013", verify_gen_013),
    ("it3190-q-gen-014", verify_gen_014),
    ("it3190-q-gen-015", verify_gen_015),
    ("it3190-q-ck211-010", verify_ck211_010_svm_sv_properties),
    ("it3190-q-ck211-030", verify_ck211_030_apriori_c2_combinatorics),
    ("it3190-q-ck211-037", verify_ck211_037_svm_decreasing_c_dual_effects),
    ("it3190-q-ck212-038", verify_ck212_038_rss_zero_properties),
    ("it3190-q-ck222-045", verify_ck222_045_tx6_support_counts),
    ("it3190-q-gk261-006", verify_gk261_006_lasso_zero_coef_counterexamples),
    ("it3190-q-gk261-011", verify_gk261_011_supervised_discretization),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify all IT3190 numeric & theoretical math checks (v1.1).")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary.")
    args = parser.parse_args()

    qs, ctxs = load_pack()
    # Ensure every scriptVerified question in pack is covered
    pack_sv = {qid for qid, q in qs.items() if q["answerProvenance"].get("scriptVerified")}
    covered = {qid for qid, _ in CHECKS}
    missing_sv = sorted(pack_sv - covered)
    if missing_sv:
        print(f"ERROR: Uncovered scriptVerified questions: {missing_sv}", file=sys.stderr)
        return 1

    results = []
    failed = 0
    for qid, fn in CHECKS:
        try:
            detail = fn(qs, ctxs)
            results.append({"id": qid, "fn": fn.__name__, "status": "PASS", "detail": detail})
        except Exception as exc:
            failed += 1
            results.append({"id": qid, "fn": fn.__name__, "status": "FAIL", "error": repr(exc)})

    if args.json:
        print(json.dumps({"total": len(results), "passed": len(results) - failed, "failed": failed, "results": results}, ensure_ascii=False, indent=2))
    else:
        for i, r in enumerate(results, 1):
            msg = r["detail"] if r["status"] == "PASS" else r["error"]
            print(f"[{i:02d}/{len(results)}] {r['status']} {r['id']} ({r['fn']}): {msg}")
        print(f"\nSUMMARY: {len(results) - failed}/{len(results)} PASS, {failed} FAIL (all {len(pack_sv)} scriptVerified covered)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
