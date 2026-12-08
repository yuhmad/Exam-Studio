#!/opt/anaconda3/bin/python3
"""Exam Studio v1.0.0 — IT3190 (ML&DM) Reference Numerical Verifier Library & CLI.

Pure Python standard library (`math`, `statistics`, `json`, `argparse`).
Provides exact, deterministic reference implementations for hand-calculation
verification during Wave 4 (`content-verifier`) for IT3190 questions:

  1. Linear algebra helpers (dot, matmul, transpose, Gaussian elimination)
  2. OLS linear regression (1D & multivariate) + Ridge regression
  3. Regression metrics (MSE, RMSE, MAE, R², Adjusted R²)
  4. Classification metrics (confusion matrix, precision, recall, F1, F-beta,
     accuracy, specificity, FPR, FNR, NPV, balanced accuracy, MCC, exact ROC-AUC)
  5. Decision tree / information theory (Entropy, Conditional Entropy,
     Information Gain, Split Info, Gain Ratio, Gini impurity, Gini Gain)
  6. KNN distances (Euclidean, Manhattan, Minkowski, Cosine) & classify/regress
  7. K-means assignment, centroid updates, SSE, full loop
  8. Naive Bayes (categorical w/ Laplace smoothing + Gaussian PDF/classifier)
  9. Logistic sigmoid, numerically stable BCE loss, softmax, cross-entropy
 10. Perceptron update (signed/binary) & 1-hidden-layer MLP forward + backprop
 11. SVM margin (`2/||w||`), point distance, functional/geometric margin, hinge, kernels
 12. Apriori / Association rules (support, confidence, lift, conviction, leverage)
 13. 1D Gaussian Mixture EM (E-step responsibilities + log-likelihood, M-step)
 14. 2x2 PCA (covariance matrix, closed-form eigenvalues/eigenvectors, projections)

CLI Usage:
  /opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --self-test
  /opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --list
  /opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --call svm_margin --args '{"w": [3, 4]}'
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

Vector = Sequence[float]
Matrix = Sequence[Sequence[float]]


# ---------------------------------------------------------------------------
# 1. Pure-stdlib Linear Algebra Helpers
# ---------------------------------------------------------------------------

def dot(a: Vector, b: Vector) -> float:
    """Inner product of two equal-length vectors."""
    if len(a) != len(b):
        raise ValueError(f"Vector length mismatch: {len(a)} vs {len(b)}")
    return sum(float(x) * float(y) for x, y in zip(a, b))


def l2_norm(v: Vector) -> float:
    """Euclidean L2 norm of a vector."""
    return math.sqrt(sum(float(x) * float(x) for x in v))


def mat_transpose(A: Matrix) -> List[List[float]]:
    """Transpose a 2D rectangular matrix."""
    if not A:
        return []
    cols = len(A[0])
    if any(len(row) != cols for row in A):
        raise ValueError("Matrix rows must have equal length.")
    return [[float(A[r][c]) for r in range(len(A))] for c in range(cols)]


def mat_mul(A: Matrix, B: Matrix) -> List[List[float]]:
    """Multiply matrices A (m x k) and B (k x n)."""
    if not A or not B:
        raise ValueError("Cannot multiply empty matrices.")
    k = len(A[0])
    if len(B) != k:
        raise ValueError(f"Inner dimension mismatch: {k} vs {len(B)}")
    n = len(B[0])
    Bt = mat_transpose(B)
    return [[sum(float(A[i][t]) * Bt[j][t] for t in range(k)) for j in range(n)] for i in range(len(A))]


def mat_vec_mul(A: Matrix, v: Vector) -> List[float]:
    """Multiply matrix A (m x n) by vector v (n,)."""
    return [dot(row, v) for row in A]


def solve_linear_system(A: Matrix, b: Vector, eps: float = 1e-12) -> List[float]:
    """Solve Ax = b using Gaussian elimination with partial pivoting."""
    n = len(A)
    if n == 0 or len(b) != n or any(len(row) != n for row in A):
        raise ValueError("Expected non-empty square matrix A (n x n) and vector b (n,).")
    aug = [[float(A[i][j]) for j in range(n)] + [float(b[i])] for i in range(n)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < eps:
            raise ValueError(f"Singular or ill-conditioned matrix at column {col}.")
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]
        pivot = aug[col][col]
        for r in range(col + 1, n):
            factor = aug[r][col] / pivot
            aug[r][col] = 0.0
            for c in range(col + 1, n + 1):
                aug[r][c] -= factor * aug[col][c]

    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        rhs = aug[r][n] - sum(aug[r][c] * x[c] for c in range(r + 1, n))
        x[r] = rhs / aug[r][r]
    return x


# ---------------------------------------------------------------------------
# 2. OLS Linear Regression & Ridge Regression
# ---------------------------------------------------------------------------

def ols_1d(x: Vector, y: Vector) -> Dict[str, Any]:
    """Closed-form simple linear regression y = intercept + slope * x."""
    if len(x) != len(y) or len(x) < 2:
        raise ValueError("ols_1d requires equal-length sequences with n >= 2.")
    xf = [float(v) for v in x]
    yf = [float(v) for v in y]
    mx = statistics.fmean(xf)
    my = statistics.fmean(yf)
    s_xx = sum((xi - mx) ** 2 for xi in xf)
    if s_xx == 0.0:
        raise ValueError("Zero variance in x; slope is undefined.")
    s_xy = sum((xi - mx) * (yi - my) for xi, yi in zip(xf, yf))
    slope = s_xy / s_xx
    intercept = my - slope * mx
    preds = [intercept + slope * xi for xi in xf]
    return {
        "intercept": intercept,
        "slope": slope,
        "mean_x": mx,
        "mean_y": my,
        "s_xx": s_xx,
        "s_xy": s_xy,
        "predictions": preds,
        "mse": mse(yf, preds),
        "r2": r2_score(yf, preds),
    }


def _design_matrix(X: Matrix, fit_intercept: bool) -> List[List[float]]:
    if not X:
        raise ValueError("Design matrix X cannot be empty.")
    cols = len(X[0])
    if any(len(r) != cols for r in X):
        raise ValueError("All rows in X must have the same length.")
    if fit_intercept:
        return [[1.0] + [float(v) for v in row] for row in X]
    return [[float(v) for v in row] for row in X]


def ridge_fit(
    X: Matrix,
    y: Vector,
    alpha: float = 0.0,
    fit_intercept: bool = True,
    penalize_intercept: bool = False,
) -> Dict[str, Any]:
    """Solve OLS (alpha=0) or Ridge regression: min ||Xw - y||^2 + alpha * ||w||^2.

    By default, the intercept column is NOT penalized (`penalize_intercept=False`).
    """
    if alpha < 0:
        raise ValueError("Regularization parameter alpha must be >= 0.")
    if len(X) != len(y):
        raise ValueError(f"Sample count mismatch: len(X)={len(X)} vs len(y)={len(y)}")
    Xd = _design_matrix(X, fit_intercept=fit_intercept)
    yf = [float(v) for v in y]
    Xt = mat_transpose(Xd)
    XtX = mat_mul(Xt, Xd)
    d = len(XtX)
    for i in range(d):
        if i == 0 and fit_intercept and not penalize_intercept:
            continue
        XtX[i][i] += float(alpha)
    Xty = mat_vec_mul(Xt, yf)
    params = solve_linear_system(XtX, Xty)
    preds = mat_vec_mul(Xd, params)
    intercept = params[0] if fit_intercept else 0.0
    coef = params[1:] if fit_intercept else params
    return {
        "intercept": intercept,
        "coefficients": coef,
        "params": params,
        "alpha": float(alpha),
        "predictions": preds,
        "mse": mse(yf, preds),
        "rmse": rmse(yf, preds),
        "mae": mae(yf, preds),
        "r2": r2_score(yf, preds),
    }


def ols_fit(X: Matrix, y: Vector, fit_intercept: bool = True) -> Dict[str, Any]:
    """Ordinary least squares linear regression via normal equations."""
    return ridge_fit(X, y, alpha=0.0, fit_intercept=fit_intercept)


# ---------------------------------------------------------------------------
# 3. Regression Metrics
# ---------------------------------------------------------------------------

def mse(y_true: Vector, y_pred: Vector) -> float:
    """Mean Squared Error."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length vectors.")
    return sum((float(a) - float(b)) ** 2 for a, b in zip(y_true, y_pred)) / len(y_true)


def rmse(y_true: Vector, y_pred: Vector) -> float:
    """Root Mean Squared Error."""
    return math.sqrt(mse(y_true, y_pred))


def mae(y_true: Vector, y_pred: Vector) -> float:
    """Mean Absolute Error."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length vectors.")
    return sum(abs(float(a) - float(b)) for a, b in zip(y_true, y_pred)) / len(y_true)


def r2_score(y_true: Vector, y_pred: Vector) -> float:
    """Coefficient of determination R² = 1 - SS_res / SS_tot."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length vectors.")
    yt = [float(a) for a in y_true]
    yp = [float(b) for b in y_pred]
    mean_y = statistics.fmean(yt)
    ss_res = sum((a - b) ** 2 for a, b in zip(yt, yp))
    ss_tot = sum((a - mean_y) ** 2 for a in yt)
    if ss_tot == 0.0:
        return 1.0 if ss_res == 0.0 else 0.0
    return 1.0 - (ss_res / ss_tot)


def adjusted_r2(r2: float, n: int, p: int) -> float:
    """Adjusted R² for n observations and p predictors."""
    if n - p - 1 <= 0:
        raise ValueError("Adjusted R² requires n > p + 1.")
    return 1.0 - (1.0 - float(r2)) * (n - 1) / (n - p - 1)


# ---------------------------------------------------------------------------
# 4. Classification Metrics & ROC-AUC
# ---------------------------------------------------------------------------

def confusion_counts(y_true: Sequence[Any], y_pred: Sequence[Any], positive: Any = 1) -> Dict[str, int]:
    """Compute binary TP, FP, TN, FN counts."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length sequences.")
    tp = fp = tn = fn = 0
    for yt, yp in zip(y_true, y_pred):
        t_pos = yt == positive
        p_pos = yp == positive
        if t_pos and p_pos:
            tp += 1
        elif not t_pos and p_pos:
            fp += 1
        elif not t_pos and not p_pos:
            tn += 1
        else:
            fn += 1
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def f_beta_score(precision: float, recall: float, beta: float = 1.0) -> float:
    """Compute F-beta score from precision and recall."""
    if beta <= 0:
        raise ValueError("beta must be > 0.")
    b2 = beta * beta
    denom = b2 * precision + recall
    return 0.0 if denom == 0.0 else (1.0 + b2) * precision * recall / denom


def confusion_metrics(tp: int, fp: int, tn: int, fn: int) -> Dict[str, float]:
    """Compute full suite of binary classification metrics from TP/FP/TN/FN."""
    if min(tp, fp, tn, fn) < 0:
        raise ValueError("Confusion matrix counts must be non-negative.")
    total = tp + fp + tn + fn
    if total == 0:
        raise ValueError("Total sample count must be > 0.")
    accuracy = (tp + tn) / total
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (tp + fn) if (tp + fn) > 0 else 0.0
    npv = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    f1 = f_beta_score(precision, recall, beta=1.0)
    balanced_acc = 0.5 * (recall + specificity)
    mcc_denom = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = ((tp * tn) - (fp * fn)) / mcc_denom if mcc_denom > 0 else 0.0
    return {
        "total": float(total),
        "tp": float(tp),
        "fp": float(fp),
        "tn": float(tn),
        "fn": float(fn),
        "accuracy": accuracy,
        "error_rate": 1.0 - accuracy,
        "precision": precision,
        "recall": recall,
        "tpr": recall,
        "f1": f1,
        "specificity": specificity,
        "tnr": specificity,
        "fpr": fpr,
        "fnr": fnr,
        "npv": npv,
        "balanced_accuracy": balanced_acc,
        "mcc": mcc,
    }


def multiclass_confusion_matrix(
    y_true: Sequence[Any], y_pred: Sequence[Any], labels: Optional[Sequence[Any]] = None
) -> Dict[str, Any]:
    """Build multiclass confusion matrix + macro/micro/weighted precision/recall/F1."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length sequences.")
    lbls = list(labels) if labels is not None else sorted(set(y_true) | set(y_pred))
    idx = {c: i for i, c in enumerate(lbls)}
    k = len(lbls)
    mat = [[0] * k for _ in range(k)]
    for yt, yp in zip(y_true, y_pred):
        mat[idx[yt]][idx[yp]] += 1
    total = len(y_true)
    per_class: Dict[str, Dict[str, float]] = {}
    for i, c in enumerate(lbls):
        tp = mat[i][i]
        fp = sum(mat[r][i] for r in range(k)) - tp
        fn = sum(mat[i][col] for col in range(k)) - tp
        tn = total - tp - fp - fn
        support = tp + fn
        m = confusion_metrics(tp, fp, tn, fn)
        per_class[str(c)] = {
            "precision": m["precision"],
            "recall": m["recall"],
            "f1": m["f1"],
            "support": float(support),
        }
    correct = sum(mat[i][i] for i in range(k))
    macro_p = statistics.fmean(v["precision"] for v in per_class.values())
    macro_r = statistics.fmean(v["recall"] for v in per_class.values())
    macro_f1 = statistics.fmean(v["f1"] for v in per_class.values())
    weighted_f1 = sum(v["f1"] * v["support"] for v in per_class.values()) / total
    return {
        "labels": lbls,
        "matrix": mat,
        "accuracy": correct / total,
        "macro_precision": macro_p,
        "macro_recall": macro_r,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "per_class": per_class,
    }


def roc_auc(y_true: Sequence[Any], y_scores: Vector, positive: Any = 1) -> Dict[str, Any]:
    """Compute exact ROC curve points and trapezoidal ROC-AUC (handles ties accurately)."""
    if len(y_true) != len(y_scores) or not y_true:
        raise ValueError("Expected non-empty equal-length sequences.")
    pairs = sorted(
        [(float(s), 1 if yt == positive else 0) for yt, s in zip(y_true, y_scores)],
        key=lambda t: t[0],
        reverse=True,
    )
    total_pos = sum(lbl for _, lbl in pairs)
    total_neg = len(pairs) - total_pos
    if total_pos == 0 or total_neg == 0:
        raise ValueError("ROC-AUC requires at least one positive and one negative sample.")

    points: List[Dict[str, Optional[float]]] = [{"threshold": None, "fpr": 0.0, "tpr": 0.0}]
    tp = 0
    fp = 0
    i = 0
    n = len(pairs)
    while i < n:
        thresh = pairs[i][0]
        while i < n and pairs[i][0] == thresh:
            if pairs[i][1] == 1:
                tp += 1
            else:
                fp += 1
            i += 1
        points.append({"threshold": thresh, "fpr": fp / total_neg, "tpr": tp / total_pos})

    auc = 0.0
    for j in range(1, len(points)):
        x0, y0 = float(points[j - 1]["fpr"]), float(points[j - 1]["tpr"])
        x1, y1 = float(points[j]["fpr"]), float(points[j]["tpr"])
        auc += (x1 - x0) * (y0 + y1) * 0.5

    return {"auc": auc, "positives": total_pos, "negatives": total_neg, "points": points}


# ---------------------------------------------------------------------------
# 5. Decision Trees & Information Theory
# ---------------------------------------------------------------------------

def _normalize_dist(values: Vector) -> List[float]:
    vals = [float(v) for v in values]
    if any(v < 0 for v in vals):
        raise ValueError("Counts/probabilities must be non-negative.")
    total = sum(vals)
    if total == 0.0:
        return [0.0 for _ in vals]
    return [v / total for v in vals]


def entropy(counts_or_probs: Vector, base: float = 2.0) -> float:
    """Shannon entropy H(X) with 0 * log(0) = 0 convention."""
    if base <= 0 or base == 1.0:
        raise ValueError("Logarithm base must be > 0 and != 1.")
    probs = _normalize_dist(counts_or_probs)
    return -sum(p * math.log(p, base) for p in probs if p > 0.0)


def conditional_entropy(child_groups: Sequence[Vector], base: float = 2.0) -> float:
    """Weighted conditional entropy H(Y | A) over child class-count groups."""
    totals = [sum(float(v) for v in g) for g in child_groups]
    grand = sum(totals)
    if grand <= 0.0:
        raise ValueError("Child groups total count must be > 0.")
    return sum((nt / grand) * entropy(g, base=base) for g, nt in zip(child_groups, totals) if nt > 0.0)


def information_gain(
    parent_counts: Vector, child_groups: Sequence[Vector], base: float = 2.0
) -> float:
    """Information Gain IG(Y, A) = H(Y) - H(Y | A)."""
    return entropy(parent_counts, base=base) - conditional_entropy(child_groups, base=base)


def split_info(child_groups: Sequence[Vector], base: float = 2.0) -> float:
    """C4.5 SplitInfo(A) = -sum (|D_v|/|D|) log(|D_v|/|D|)."""
    totals = [sum(float(v) for v in g) for g in child_groups]
    return entropy(totals, base=base)


def gain_ratio(
    parent_counts: Vector, child_groups: Sequence[Vector], base: float = 2.0
) -> Dict[str, float]:
    """C4.5 Gain Ratio = IG / SplitInfo along with intermediate values."""
    h_parent = entropy(parent_counts, base=base)
    h_cond = conditional_entropy(child_groups, base=base)
    ig = h_parent - h_cond
    si = split_info(child_groups, base=base)
    gr = ig / si if si > 0.0 else 0.0
    return {
        "parent_entropy": h_parent,
        "conditional_entropy": h_cond,
        "information_gain": ig,
        "split_info": si,
        "gain_ratio": gr,
    }


def gini_impurity(counts_or_probs: Vector) -> float:
    """CART Gini impurity = 1 - sum(p_i^2)."""
    probs = _normalize_dist(counts_or_probs)
    if sum(probs) == 0.0:
        return 0.0
    return 1.0 - sum(p * p for p in probs)


def weighted_gini(child_groups: Sequence[Vector]) -> float:
    """Weighted Gini impurity after splitting into child groups."""
    totals = [sum(float(v) for v in g) for g in child_groups]
    grand = sum(totals)
    if grand <= 0.0:
        raise ValueError("Child groups total count must be > 0.")
    return sum((nt / grand) * gini_impurity(g) for g, nt in zip(child_groups, totals) if nt > 0.0)


def gini_gain(parent_counts: Vector, child_groups: Sequence[Vector]) -> Dict[str, float]:
    """CART Gini impurity decrease = Gini(parent) - WeightedGini(children)."""
    gp = gini_impurity(parent_counts)
    gc = weighted_gini(child_groups)
    return {"parent_gini": gp, "weighted_child_gini": gc, "gini_gain": gp - gc}


# ---------------------------------------------------------------------------
# 6. KNN Distances & Prediction
# ---------------------------------------------------------------------------

def euclidean_distance(a: Vector, b: Vector) -> float:
    """Euclidean (L2) distance."""
    if len(a) != len(b):
        raise ValueError("Vector length mismatch.")
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))


def manhattan_distance(a: Vector, b: Vector) -> float:
    """Manhattan (L1) distance."""
    if len(a) != len(b):
        raise ValueError("Vector length mismatch.")
    return sum(abs(float(x) - float(y)) for x, y in zip(a, b))


def minkowski_distance(a: Vector, b: Vector, p: float) -> float:
    """Minkowski (Lp) distance; supports p = inf (Chebyshev)."""
    if len(a) != len(b):
        raise ValueError("Vector length mismatch.")
    if p <= 0:
        raise ValueError("p must be > 0.")
    if math.isinf(p):
        return max((abs(float(x) - float(y)) for x, y in zip(a, b)), default=0.0)
    return sum(abs(float(x) - float(y)) ** p for x, y in zip(a, b)) ** (1.0 / p)


def cosine_similarity(a: Vector, b: Vector) -> float:
    """Cosine similarity in [-1, 1]."""
    na = l2_norm(a)
    nb = l2_norm(b)
    if na == 0.0 or nb == 0.0:
        raise ValueError("Cosine similarity is undefined for zero-norm vector.")
    return dot(a, b) / (na * nb)


def cosine_distance(a: Vector, b: Vector) -> float:
    """Cosine distance = 1 - cosine_similarity."""
    return 1.0 - cosine_similarity(a, b)


def _pair_distance(a: Vector, b: Vector, metric: str, p: float = 2.0) -> float:
    m = metric.lower()
    if m == "euclidean":
        return euclidean_distance(a, b)
    if m == "manhattan":
        return manhattan_distance(a, b)
    if m == "minkowski":
        return minkowski_distance(a, b, p=p)
    if m == "cosine":
        return cosine_distance(a, b)
    raise ValueError(f"Unsupported metric: {metric}")


def knn_classify(
    train_X: Matrix,
    train_y: Sequence[Any],
    query: Vector,
    k: int,
    metric: str = "euclidean",
    weighted: bool = False,
    p: float = 2.0,
) -> Dict[str, Any]:
    """K-Nearest Neighbors classification (uniform or inverse-distance weighted)."""
    if k < 1 or k > len(train_X):
        raise ValueError(f"k must satisfy 1 <= k <= {len(train_X)}.")
    dists = [
        (i, _pair_distance(x, query, metric=metric, p=p), y)
        for i, (x, y) in enumerate(zip(train_X, train_y))
    ]
    dists.sort(key=lambda t: (t[1], t[0]))
    neighbors = dists[:k]
    votes: Dict[Any, float] = {}
    if weighted:
        exact = [lbl for _, d, lbl in neighbors if d == 0.0]
        if exact:
            for lbl in exact:
                votes[lbl] = votes.get(lbl, 0.0) + 1.0
        else:
            for _, d, lbl in neighbors:
                votes[lbl] = votes.get(lbl, 0.0) + (1.0 / d)
    else:
        for _, _, lbl in neighbors:
            votes[lbl] = votes.get(lbl, 0.0) + 1.0
    max_vote = max(votes.values())
    tied = sorted([lbl for lbl, v in votes.items() if abs(v - max_vote) < 1e-12], key=str)
    return {
        "predicted": tied[0],
        "tied_labels": tied,
        "votes": {str(lbl): v for lbl, v in votes.items()},
        "neighbors": [{"index": i, "distance": d, "label": lbl} for i, d, lbl in neighbors],
    }


def knn_regress(
    train_X: Matrix,
    train_y: Vector,
    query: Vector,
    k: int,
    metric: str = "euclidean",
    weighted: bool = False,
    p: float = 2.0,
) -> Dict[str, Any]:
    """K-Nearest Neighbors regression."""
    if k < 1 or k > len(train_X):
        raise ValueError(f"k must satisfy 1 <= k <= {len(train_X)}.")
    dists = [
        (i, _pair_distance(x, query, metric=metric, p=p), float(y))
        for i, (x, y) in enumerate(zip(train_X, train_y))
    ]
    dists.sort(key=lambda t: (t[1], t[0]))
    neighbors = dists[:k]
    if weighted:
        exact = [y for _, d, y in neighbors if d == 0.0]
        if exact:
            pred = statistics.fmean(exact)
        else:
            ws = [1.0 / d for _, d, _ in neighbors]
            pred = sum(w * y for w, (_, _, y) in zip(ws, neighbors)) / sum(ws)
    else:
        pred = statistics.fmean(y for _, _, y in neighbors)
    return {
        "predicted": pred,
        "neighbors": [{"index": i, "distance": d, "value": y} for i, d, y in neighbors],
    }


# ---------------------------------------------------------------------------
# 7. K-Means Clustering
# ---------------------------------------------------------------------------

def kmeans_assign(points: Matrix, centroids: Matrix) -> List[int]:
    """Assign each point to nearest centroid (Euclidean; lowest index breaks ties)."""
    if not centroids:
        raise ValueError("Centroids cannot be empty.")
    assignments: List[int] = []
    for pt in points:
        best_c = min(range(len(centroids)), key=lambda c: (euclidean_distance(pt, centroids[c]), c))
        assignments.append(best_c)
    return assignments


def kmeans_update_centroids(
    points: Matrix, assignments: Sequence[int], prev_centroids: Matrix
) -> Tuple[List[List[float]], List[int]]:
    """Recompute cluster centroids; retains previous centroid if a cluster becomes empty."""
    k = len(prev_centroids)
    dim = len(prev_centroids[0])
    new_centroids: List[List[float]] = []
    empty_clusters: List[int] = []
    for c in range(k):
        members = [points[i] for i, a in enumerate(assignments) if a == c]
        if not members:
            empty_clusters.append(c)
            new_centroids.append([float(v) for v in prev_centroids[c]])
        else:
            new_centroids.append([sum(float(m[d]) for m in members) / len(members) for d in range(dim)])
    return new_centroids, empty_clusters


def kmeans_sse(points: Matrix, assignments: Sequence[int], centroids: Matrix) -> float:
    """Sum of Squared Errors (inertia) = sum ||x_i - mu_{c_i}||^2."""
    return sum(
        sum((float(a) - float(b)) ** 2 for a, b in zip(pt, centroids[c]))
        for pt, c in zip(points, assignments)
    )


def kmeans_step(points: Matrix, centroids: Matrix) -> Dict[str, Any]:
    """Execute one K-means assignment + centroid update step."""
    assignments = kmeans_assign(points, centroids)
    sse_before = kmeans_sse(points, assignments, centroids)
    new_centroids, empty = kmeans_update_centroids(points, assignments, centroids)
    sse_after = kmeans_sse(points, assignments, new_centroids)
    return {
        "assignments": assignments,
        "centroids": new_centroids,
        "empty_clusters": empty,
        "sse_before_update": sse_before,
        "sse_after_update": sse_after,
    }


def kmeans_run(points: Matrix, init_centroids: Matrix, max_iter: int = 100) -> Dict[str, Any]:
    """Run Lloyd's K-means until assignments converge or max_iter reached."""
    centroids = [[float(v) for v in c] for c in init_centroids]
    prev_assign: Optional[List[int]] = None
    history: List[Dict[str, Any]] = []
    for it in range(1, max_iter + 1):
        res = kmeans_step(points, centroids)
        history.append({"iter": it, **res})
        centroids = res["centroids"]
        if res["assignments"] == prev_assign:
            return {
                "converged": True,
                "iterations": it,
                "assignments": res["assignments"],
                "centroids": centroids,
                "sse": res["sse_after_update"],
                "history": history,
            }
        prev_assign = res["assignments"]
    last = history[-1]
    return {
        "converged": False,
        "iterations": max_iter,
        "assignments": last["assignments"],
        "centroids": centroids,
        "sse": last["sse_after_update"],
        "history": history,
    }


# ---------------------------------------------------------------------------
# 8. Naive Bayes (Categorical w/ Laplace Smoothing & Gaussian)
# ---------------------------------------------------------------------------

def naive_bayes_categorical(
    train_X: Sequence[Sequence[Any]],
    train_y: Sequence[Any],
    query: Sequence[Any],
    alpha: float = 1.0,
    vocab_sizes: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Categorical Naive Bayes with additive (Laplace/Lidstone) smoothing `alpha`."""
    n = len(train_X)
    if n == 0 or len(train_y) != n:
        raise ValueError("Expected non-empty equal-length train_X and train_y.")
    d = len(train_X[0])
    if len(query) != d:
        raise ValueError(f"Query feature length {len(query)} != {d}.")
    if alpha < 0:
        raise ValueError("Smoothing parameter alpha must be >= 0.")

    v_sizes = (
        [int(v) for v in vocab_sizes]
        if vocab_sizes is not None
        else [len({row[j] for row in train_X}) for j in range(d)]
    )
    if len(v_sizes) != d:
        raise ValueError("vocab_sizes length must match feature count.")

    class_counts = Counter(train_y)
    classes = sorted(class_counts.keys(), key=str)

    priors: Dict[str, float] = {}
    likelihoods: Dict[str, List[float]] = {}
    joint: Dict[str, float] = {}
    log_joint: Dict[str, Optional[float]] = {}

    for c in classes:
        c_key = str(c)
        nc = class_counts[c]
        prior = nc / n
        priors[c_key] = prior
        c_rows = [row for row, y in zip(train_X, train_y) if y == c]
        lks: List[float] = []
        prod = prior
        log_sum = math.log(prior) if prior > 0 else -math.inf
        for j in range(d):
            cnt = sum(1 for row in c_rows if row[j] == query[j])
            p_x_c = (cnt + alpha) / (nc + alpha * v_sizes[j])
            lks.append(p_x_c)
            prod *= p_x_c
            log_sum = log_sum + math.log(p_x_c) if p_x_c > 0 else -math.inf
        likelihoods[c_key] = lks
        joint[c_key] = prod
        log_joint[c_key] = None if math.isinf(log_sum) else log_sum

    evidence = sum(joint.values())
    posteriors = {ck: (v / evidence if evidence > 0 else 0.0) for ck, v in joint.items()}
    best_class = max(classes, key=lambda c: joint[str(c)])
    return {
        "predicted": best_class,
        "alpha": float(alpha),
        "vocab_sizes": v_sizes,
        "priors": priors,
        "likelihoods": likelihoods,
        "joint_scores": joint,
        "log_joint_scores": log_joint,
        "posteriors": posteriors,
    }


def gaussian_pdf(x: float, mean: float, variance: float) -> float:
    """1D Gaussian probability density N(x | mean, variance)."""
    if variance <= 0.0:
        raise ValueError("Gaussian variance must be > 0.")
    coef = 1.0 / math.sqrt(2.0 * math.pi * variance)
    return coef * math.exp(-((float(x) - float(mean)) ** 2) / (2.0 * float(variance)))


def naive_bayes_gaussian(
    train_X: Matrix,
    train_y: Sequence[Any],
    query: Vector,
    sample_var: bool = False,
    var_smoothing: float = 0.0,
) -> Dict[str, Any]:
    """Gaussian Naive Bayes classifier (`sample_var=False` uses MLE 1/n; `True` uses 1/(n-1))."""
    n = len(train_X)
    if n == 0 or len(train_y) != n:
        raise ValueError("Expected non-empty equal-length train_X and train_y.")
    d = len(train_X[0])
    if len(query) != d:
        raise ValueError("Query dimension mismatch.")
    classes = sorted(set(train_y), key=str)

    priors: Dict[str, float] = {}
    means: Dict[str, List[float]] = {}
    variances: Dict[str, List[float]] = {}
    likelihoods: Dict[str, List[float]] = {}
    joint: Dict[str, float] = {}

    for c in classes:
        ck = str(c)
        c_rows = [row for row, y in zip(train_X, train_y) if y == c]
        nc = len(c_rows)
        priors[ck] = nc / n
        c_means: List[float] = []
        c_vars: List[float] = []
        c_lks: List[float] = []
        prod = priors[ck]
        for j in range(d):
            col = [float(r[j]) for r in c_rows]
            mu = statistics.fmean(col)
            denom = (nc - 1) if sample_var else nc
            if denom <= 0:
                raise ValueError(f"Class {c} needs >= 2 samples when sample_var=True.")
            var = sum((v - mu) ** 2 for v in col) / denom + var_smoothing
            c_means.append(mu)
            c_vars.append(var)
            lk = gaussian_pdf(query[j], mu, var)
            c_lks.append(lk)
            prod *= lk
        means[ck] = c_means
        variances[ck] = c_vars
        likelihoods[ck] = c_lks
        joint[ck] = prod

    evidence = sum(joint.values())
    posteriors = {ck: (v / evidence if evidence > 0 else 0.0) for ck, v in joint.items()}
    best_class = max(classes, key=lambda c: joint[str(c)])
    return {
        "predicted": best_class,
        "sample_var": sample_var,
        "priors": priors,
        "means": means,
        "variances": variances,
        "likelihoods": likelihoods,
        "joint_scores": joint,
        "posteriors": posteriors,
    }


# ---------------------------------------------------------------------------
# 9. Sigmoid, Logistic Loss, Softmax & Cross-Entropy
# ---------------------------------------------------------------------------

def sigmoid(z: float) -> float:
    """Numerically stable logistic sigmoid 1 / (1 + exp(-z))."""
    zf = float(z)
    if zf >= 0.0:
        ez = math.exp(-zf)
        return 1.0 / (1.0 + ez)
    ez = math.exp(zf)
    return ez / (1.0 + ez)


def logistic_loss(
    y_true: Vector,
    y_pred: Vector,
    from_logits: bool = False,
    eps: float = 1e-15,
) -> float:
    """Mean binary cross-entropy (logistic) loss."""
    if len(y_true) != len(y_pred) or not y_true:
        raise ValueError("Expected non-empty equal-length vectors.")
    total = 0.0
    for yt, yp in zip(y_true, y_pred):
        y = float(yt)
        v = float(yp)
        if from_logits:
            total += max(v, 0.0) - v * y + math.log1p(math.exp(-abs(v)))
        else:
            p = min(max(v, eps), 1.0 - eps)
            total += -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))
    return total / len(y_true)


def softmax(logits: Vector) -> List[float]:
    """Numerically stable softmax (max-shifted)."""
    if not logits:
        raise ValueError("logits cannot be empty.")
    xs = [float(v) for v in logits]
    m = max(xs)
    exps = [math.exp(v - m) for v in xs]
    s = sum(exps)
    return [e / s for e in exps]


def cross_entropy_loss(target_probs: Vector, pred_probs: Vector, eps: float = 1e-15) -> float:
    """Categorical cross-entropy -sum(y_i * log(p_i)) (natural log)."""
    if len(target_probs) != len(pred_probs) or not target_probs:
        raise ValueError("Expected non-empty equal-length vectors.")
    return -sum(
        float(y) * math.log(min(max(float(p), eps), 1.0))
        for y, p in zip(target_probs, pred_probs)
        if float(y) > 0.0
    )


# ---------------------------------------------------------------------------
# 10. Perceptron & 1-Hidden-Layer MLP Forward + Backprop
# ---------------------------------------------------------------------------

def perceptron_update(
    w: Vector,
    b: float,
    x: Vector,
    y: int,
    lr: float = 1.0,
    label_mode: str = "signed",
) -> Dict[str, Any]:
    """Single Rosenblatt perceptron prediction & update step.

    `label_mode="signed"` expects y in {-1, +1}; `"binary"` expects y in {0, 1}.
    """
    score = dot(w, x) + float(b)
    if label_mode == "signed":
        if y not in (-1, 1):
            raise ValueError("Signed perceptron requires y in {-1, +1}.")
        y_hat = 1 if score >= 0.0 else -1
        updated = y_hat != y
        factor = lr * y if updated else 0.0
    elif label_mode == "binary":
        if y not in (0, 1):
            raise ValueError("Binary perceptron requires y in {0, 1}.")
        y_hat = 1 if score >= 0.0 else 0
        err = y - y_hat
        updated = err != 0
        factor = lr * err
    else:
        raise ValueError("label_mode must be 'signed' or 'binary'.")

    w_new = [float(wi) + factor * float(xi) for wi, xi in zip(w, x)]
    b_new = float(b) + factor
    return {
        "score": score,
        "y_hat": y_hat,
        "updated": updated,
        "w_new": w_new,
        "b_new": b_new,
    }


def _act(z: float, name: str) -> float:
    if name == "sigmoid":
        return sigmoid(z)
    if name == "tanh":
        return math.tanh(z)
    if name == "relu":
        return z if z > 0.0 else 0.0
    if name == "linear":
        return z
    raise ValueError(f"Unsupported activation: {name}")


def _act_deriv(z: float, a: float, name: str) -> float:
    if name == "sigmoid":
        return a * (1.0 - a)
    if name == "tanh":
        return 1.0 - a * a
    if name == "relu":
        return 1.0 if z > 0.0 else 0.0
    if name == "linear":
        return 1.0
    raise ValueError(f"Unsupported activation: {name}")


def mlp_forward_backprop_step(
    x: Vector,
    y: Vector,
    W1: Matrix,
    b1: Vector,
    W2: Matrix,
    b2: Vector,
    lr: float = 0.1,
    hidden_act: str = "sigmoid",
    output_act: str = "sigmoid",
    loss_fn: str = "half_mse",
) -> Dict[str, Any]:
    """Single sample forward pass + exact backprop + SGD weight update for 1-hidden-layer MLP.

    Shapes:
      x : (D,)
      W1: (H, D), b1: (H,)
      W2: (O, H), b2: (O,)
      y : (O,)

    loss_fn options:
      - "half_mse": 0.5 * sum((y_hat_k - y_k)^2)  [classic textbook convention]
      - "mse"     : (1/O) * sum((y_hat_k - y_k)^2)
      - "bce"     : -(1/O) * sum(y_k log(y_hat_k) + (1 - y_k) log(1 - y_hat_k))
    """
    H = len(W1)
    O = len(W2)
    D = len(x)
    if len(b1) != H or any(len(r) != D for r in W1):
        raise ValueError("Shape mismatch in layer 1 (W1, b1, x).")
    if len(b2) != O or len(y) != O or any(len(r) != H for r in W2):
        raise ValueError("Shape mismatch in layer 2 (W2, b2, y).")

    xf = [float(v) for v in x]
    yf = [float(v) for v in y]

    # Forward
    z1 = [dot(W1[h], xf) + float(b1[h]) for h in range(H)]
    a1 = [_act(z1[h], hidden_act) for h in range(H)]
    z2 = [dot(W2[o], a1) + float(b2[o]) for o in range(O)]
    y_hat = [_act(z2[o], output_act) for o in range(O)]

    # Loss & output delta = dL / dz2
    delta2: List[float] = []
    if loss_fn == "half_mse":
        loss = 0.5 * sum((y_hat[o] - yf[o]) ** 2 for o in range(O))
        for o in range(O):
            dL_da = y_hat[o] - yf[o]
            delta2.append(dL_da * _act_deriv(z2[o], y_hat[o], output_act))
    elif loss_fn == "mse":
        loss = sum((y_hat[o] - yf[o]) ** 2 for o in range(O)) / O
        for o in range(O):
            dL_da = 2.0 * (y_hat[o] - yf[o]) / O
            delta2.append(dL_da * _act_deriv(z2[o], y_hat[o], output_act))
    elif loss_fn == "bce":
        if output_act == "sigmoid":
            loss = logistic_loss(yf, z2, from_logits=True)
            delta2 = [(y_hat[o] - yf[o]) / O for o in range(O)]
        else:
            eps = 1e-15
            loss = logistic_loss(yf, y_hat, from_logits=False, eps=eps)
            for o in range(O):
                p = min(max(y_hat[o], eps), 1.0 - eps)
                dL_da = (-(yf[o] / p) + ((1.0 - yf[o]) / (1.0 - p))) / O
                delta2.append(dL_da * _act_deriv(z2[o], y_hat[o], output_act))
    else:
        raise ValueError("loss_fn must be 'half_mse', 'mse', or 'bce'.")

    # Gradients layer 2
    dW2 = [[delta2[o] * a1[h] for h in range(H)] for o in range(O)]
    db2 = list(delta2)

    # Hidden delta = dL / dz1
    delta1 = [
        sum(float(W2[o][h]) * delta2[o] for o in range(O)) * _act_deriv(z1[h], a1[h], hidden_act)
        for h in range(H)
    ]

    # Gradients layer 1
    dW1 = [[delta1[h] * xf[d] for d in range(D)] for h in range(H)]
    db1 = list(delta1)

    # SGD updates
    W1_new = [[float(W1[h][d]) - lr * dW1[h][d] for d in range(D)] for h in range(H)]
    b1_new = [float(b1[h]) - lr * db1[h] for h in range(H)]
    W2_new = [[float(W2[o][h]) - lr * dW2[o][h] for h in range(H)] for o in range(O)]
    b2_new = [float(b2[o]) - lr * db2[o] for o in range(O)]

    return {
        "z1": z1,
        "a1": a1,
        "z2": z2,
        "y_hat": y_hat,
        "loss": loss,
        "delta2": delta2,
        "delta1": delta1,
        "dW2": dW2,
        "db2": db2,
        "dW1": dW1,
        "db1": db1,
        "W1_new": W1_new,
        "b1_new": b1_new,
        "W2_new": W2_new,
        "b2_new": b2_new,
    }


# ---------------------------------------------------------------------------
# 11. SVM Margin, Distances, Hinge Loss & Kernels
# ---------------------------------------------------------------------------

def svm_margin(w: Vector) -> Dict[str, float]:
    """Full hard-margin width 2/||w|| and half-margin 1/||w||."""
    norm = l2_norm(w)
    if norm == 0.0:
        raise ValueError("Weight vector w must be non-zero.")
    return {"norm_w": norm, "half_margin": 1.0 / norm, "margin": 2.0 / norm}


def svm_point_distance(w: Vector, b: float, x: Vector, y: Optional[int] = None) -> Dict[str, Optional[float]]:
    """Signed and unsigned perpendicular distance from point x to hyperplane w·x + b = 0."""
    norm = l2_norm(w)
    if norm == 0.0:
        raise ValueError("Weight vector w must be non-zero.")
    score = dot(w, x) + float(b)
    signed = score / norm
    func_margin = float(y) * score if y is not None else None
    geom_margin = float(y) * signed if y is not None else None
    return {
        "score": score,
        "norm_w": norm,
        "signed_distance": signed,
        "distance": abs(signed),
        "functional_margin": func_margin,
        "geometric_margin": geom_margin,
    }


def svm_hinge_loss(w: Vector, b: float, X: Matrix, y: Sequence[int], C: Optional[float] = None) -> Dict[str, Any]:
    """Compute per-sample hinge losses max(0, 1 - y_i(w·x_i + b)) and optional primal objective."""
    if len(X) != len(y) or not X:
        raise ValueError("Expected non-empty equal-length X and y.")
    losses = [max(0.0, 1.0 - float(yi) * (dot(w, xi) + float(b))) for xi, yi in zip(X, y)]
    total = sum(losses)
    obj = (0.5 * dot(w, w) + float(C) * total) if C is not None else None
    return {
        "per_sample": losses,
        "sum_hinge": total,
        "mean_hinge": total / len(losses),
        "primal_objective": obj,
    }


def poly_kernel(x: Vector, z: Vector, degree: int = 2, coef0: float = 1.0, gamma: float = 1.0) -> float:
    """Polynomial kernel (gamma * x·z + coef0)^degree."""
    return (float(gamma) * dot(x, z) + float(coef0)) ** degree


def rbf_kernel(x: Vector, z: Vector, gamma: Optional[float] = None, sigma: Optional[float] = None) -> float:
    """Gaussian RBF kernel exp(-gamma * ||x - z||^2) or exp(-||x - z||^2 / (2*sigma^2))."""
    if (gamma is None) == (sigma is None):
        raise ValueError("Provide exactly one of `gamma` or `sigma`.")
    g = float(gamma) if gamma is not None else 1.0 / (2.0 * float(sigma) ** 2)
    sq_dist = sum((float(a) - float(b)) ** 2 for a, b in zip(x, z))
    return math.exp(-g * sq_dist)


# ---------------------------------------------------------------------------
# 12. Apriori / Association Rules
# ---------------------------------------------------------------------------

def apriori_from_counts(total: int, count_a: int, count_b: int, count_ab: int) -> Dict[str, Any]:
    """Compute support, confidence, lift, conviction, leverage for rule A -> B from counts."""
    if total <= 0 or min(count_a, count_b, count_ab) < 0:
        raise ValueError("Counts must be non-negative and total > 0.")
    if count_ab > count_a or count_ab > count_b or max(count_a, count_b) > total:
        raise ValueError("Inconsistent counts: count_ab <= min(count_a, count_b) <= total.")
    sup_a = count_a / total
    sup_b = count_b / total
    sup_ab = count_ab / total
    conf = (count_ab / count_a) if count_a > 0 else 0.0
    lift = (conf / sup_b) if sup_b > 0 else math.inf
    conviction = math.inf if conf >= 1.0 else (1.0 - sup_b) / (1.0 - conf)
    leverage = sup_ab - sup_a * sup_b
    return {
        "total": total,
        "count_a": count_a,
        "count_b": count_b,
        "count_ab": count_ab,
        "support_a": sup_a,
        "support_b": sup_b,
        "support": sup_ab,
        "confidence": conf,
        "lift": lift,
        "conviction": conviction,
        "leverage": leverage,
    }


def apriori_metrics(
    transactions: Sequence[Iterable[Any]],
    antecedent: Iterable[Any],
    consequent: Iterable[Any],
) -> Dict[str, Any]:
    """Compute association rule A -> B metrics directly from transaction list."""
    tx_sets = [set(t) for t in transactions]
    a_set = set(antecedent)
    b_set = set(consequent)
    ab_set = a_set | b_set
    total = len(tx_sets)
    count_a = sum(1 for t in tx_sets if a_set.issubset(t))
    count_b = sum(1 for t in tx_sets if b_set.issubset(t))
    count_ab = sum(1 for t in tx_sets if ab_set.issubset(t))
    return apriori_from_counts(total, count_a, count_b, count_ab)


# ---------------------------------------------------------------------------
# 13. 1D Gaussian Mixture EM (E-step & M-step)
# ---------------------------------------------------------------------------

def gmm_1d_e_step(
    xs: Vector, weights: Vector, means: Vector, variances: Vector
) -> Dict[str, Any]:
    """1D GMM E-step: compute posterior responsibilities gamma[i][k] and log-likelihood."""
    k = len(weights)
    if not xs or k == 0 or len(means) != k or len(variances) != k:
        raise ValueError("Invalid dimensions for 1D GMM E-step.")
    if any(w < 0 for w in weights) or abs(sum(weights) - 1.0) > 1e-6:
        raise ValueError("Mixing weights must be non-negative and sum to 1.")
    gamma: List[List[float]] = []
    log_likelihood = 0.0
    for x in xs:
        numer = [float(weights[j]) * gaussian_pdf(x, means[j], variances[j]) for j in range(k)]
        denom = sum(numer)
        if denom <= 0.0:
            raise ValueError(f"Zero total mixture density at x={x}; check variances.")
        gamma.append([v / denom for v in numer])
        log_likelihood += math.log(denom)
    return {"gamma": gamma, "log_likelihood": log_likelihood}


def gmm_1d_m_step(xs: Vector, gamma: Matrix, min_var: float = 1e-12) -> Dict[str, Any]:
    """1D GMM M-step: update mixing weights, means, and variances from responsibilities."""
    n = len(xs)
    if n == 0 or len(gamma) != n:
        raise ValueError("Dimension mismatch between xs and gamma.")
    k = len(gamma[0])
    xf = [float(x) for x in xs]
    nk = [sum(float(gamma[i][j]) for i in range(n)) for j in range(k)]
    weights = [nk[j] / n for j in range(k)]
    means = [
        (sum(float(gamma[i][j]) * xf[i] for i in range(n)) / nk[j]) if nk[j] > 0 else 0.0
        for j in range(k)
    ]
    variances = [
        max(
            min_var,
            (sum(float(gamma[i][j]) * (xf[i] - means[j]) ** 2 for i in range(n)) / nk[j])
            if nk[j] > 0
            else min_var,
        )
        for j in range(k)
    ]
    return {"nk": nk, "weights": weights, "means": means, "variances": variances}


def gmm_1d_step(
    xs: Vector, weights: Vector, means: Vector, variances: Vector, min_var: float = 1e-12
) -> Dict[str, Any]:
    """Perform one complete 1D Gaussian EM iteration (E-step + M-step)."""
    e_res = gmm_1d_e_step(xs, weights, means, variances)
    m_res = gmm_1d_m_step(xs, e_res["gamma"], min_var=min_var)
    ll_after = gmm_1d_e_step(xs, m_res["weights"], m_res["means"], m_res["variances"])["log_likelihood"]
    return {
        "gamma": e_res["gamma"],
        "log_likelihood_before": e_res["log_likelihood"],
        "log_likelihood_after": ll_after,
        **m_res,
    }


# ---------------------------------------------------------------------------
# 14. 2x2 PCA (Covariance Matrix, Eigenvalues & Eigenvectors)
# ---------------------------------------------------------------------------

def covariance_matrix_2d(points: Matrix, sample: bool = True) -> Dict[str, Any]:
    """Compute 2D mean vector and 2x2 covariance matrix (`sample=True` divides by n-1)."""
    n = len(points)
    if n == 0 or any(len(p) != 2 for p in points):
        raise ValueError("Expected non-empty list of 2D points.")
    denom = (n - 1) if sample else n
    if denom <= 0:
        raise ValueError("Sample covariance requires n >= 2.")
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    s_xx = sum((x - mx) ** 2 for x in xs) / denom
    s_yy = sum((y - my) ** 2 for y in ys) / denom
    s_xy = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    return {
        "mean": [mx, my],
        "centered": [[x - mx, y - my] for x, y in zip(xs, ys)],
        "cov": [[s_xx, s_xy], [s_xy, s_yy]],
        "sample": sample,
    }


def _canonical_unit(vx: float, vy: float) -> List[float]:
    n = math.hypot(vx, vy)
    ux, uy = vx / n, vy / n
    if ux < -1e-12 or (abs(ux) <= 1e-12 and uy < 0.0):
        ux, uy = -ux, -uy
    return [ux, uy]


def eigen_2x2(cov: Matrix) -> Dict[str, Any]:
    """Exact closed-form eigenvalues (desc) and orthonormal eigenvectors for symmetric 2x2 matrix."""
    if len(cov) != 2 or len(cov[0]) != 2 or len(cov[1]) != 2:
        raise ValueError("Expected a 2x2 matrix.")
    a = float(cov[0][0])
    b = float(cov[0][1])
    c = float(cov[1][0])
    d = float(cov[1][1])
    if abs(b - c) > 1e-9:
        raise ValueError(f"Expected symmetric 2x2 covariance matrix; got off-diagonals {b} vs {c}.")
    off = 0.5 * (b + c)
    trace = a + d
    det = a * d - off * off
    disc = math.sqrt(max(0.0, (a - d) ** 2 + 4.0 * off * off))
    lam1 = 0.5 * (trace + disc)
    lam2 = 0.5 * (trace - disc)

    if abs(off) < 1e-15:
        if a >= d:
            v1, v2 = [1.0, 0.0], [0.0, 1.0]
        else:
            v1, v2 = [0.0, 1.0], [1.0, 0.0]
    else:
        # (a - lam1) vx + off * vy = 0  -> pick larger numerical magnitude formula
        if abs(lam1 - d) >= abs(lam1 - a):
            v1 = _canonical_unit(off, lam1 - a) if abs(off) >= abs(lam1 - d) else _canonical_unit(lam1 - d, off)
        else:
            v1 = _canonical_unit(off, lam1 - a)
        v2 = _canonical_unit(-v1[1], v1[0])

    total_var = lam1 + lam2
    ratios = [lam1 / total_var, lam2 / total_var] if total_var > 0 else [0.0, 0.0]
    return {
        "trace": trace,
        "determinant": det,
        "eigenvalues": [lam1, lam2],
        "eigenvectors": [v1, v2],
        "explained_variance_ratio": ratios,
    }


def pca_2d(points: Matrix, sample: bool = True) -> Dict[str, Any]:
    """Complete 2x2 PCA: centering, covariance, eigen-decomposition, and projections."""
    cov_res = covariance_matrix_2d(points, sample=sample)
    eig = eigen_2x2(cov_res["cov"])
    v1, v2 = eig["eigenvectors"]
    centered = cov_res["centered"]
    proj_1d = [dot(pt, v1) for pt in centered]
    proj_2d = [[dot(pt, v1), dot(pt, v2)] for pt in centered]
    return {
        **cov_res,
        **eig,
        "projected_1d": proj_1d,
        "projected_2d": proj_2d,
    }


# ---------------------------------------------------------------------------
# Exported registry for CLI `--call`
# ---------------------------------------------------------------------------

EXPORTED_FUNCTIONS: Dict[str, Any] = {
    "dot": dot,
    "l2_norm": l2_norm,
    "solve_linear_system": solve_linear_system,
    "ols_1d": ols_1d,
    "ols_fit": ols_fit,
    "ridge_fit": ridge_fit,
    "mse": mse,
    "rmse": rmse,
    "mae": mae,
    "r2_score": r2_score,
    "adjusted_r2": adjusted_r2,
    "confusion_counts": confusion_counts,
    "confusion_metrics": confusion_metrics,
    "multiclass_confusion_matrix": multiclass_confusion_matrix,
    "f_beta_score": f_beta_score,
    "roc_auc": roc_auc,
    "entropy": entropy,
    "conditional_entropy": conditional_entropy,
    "information_gain": information_gain,
    "split_info": split_info,
    "gain_ratio": gain_ratio,
    "gini_impurity": gini_impurity,
    "weighted_gini": weighted_gini,
    "gini_gain": gini_gain,
    "euclidean_distance": euclidean_distance,
    "manhattan_distance": manhattan_distance,
    "minkowski_distance": minkowski_distance,
    "cosine_similarity": cosine_similarity,
    "cosine_distance": cosine_distance,
    "knn_classify": knn_classify,
    "knn_regress": knn_regress,
    "kmeans_assign": kmeans_assign,
    "kmeans_sse": kmeans_sse,
    "kmeans_step": kmeans_step,
    "kmeans_run": kmeans_run,
    "naive_bayes_categorical": naive_bayes_categorical,
    "gaussian_pdf": gaussian_pdf,
    "naive_bayes_gaussian": naive_bayes_gaussian,
    "sigmoid": sigmoid,
    "logistic_loss": logistic_loss,
    "softmax": softmax,
    "cross_entropy_loss": cross_entropy_loss,
    "perceptron_update": perceptron_update,
    "mlp_forward_backprop_step": mlp_forward_backprop_step,
    "svm_margin": svm_margin,
    "svm_point_distance": svm_point_distance,
    "svm_hinge_loss": svm_hinge_loss,
    "poly_kernel": poly_kernel,
    "rbf_kernel": rbf_kernel,
    "apriori_from_counts": apriori_from_counts,
    "apriori_metrics": apriori_metrics,
    "gmm_1d_e_step": gmm_1d_e_step,
    "gmm_1d_m_step": gmm_1d_m_step,
    "gmm_1d_step": gmm_1d_step,
    "covariance_matrix_2d": covariance_matrix_2d,
    "eigen_2x2": eigen_2x2,
    "pca_2d": pca_2d,
}


# ---------------------------------------------------------------------------
# Comprehensive Analytical Self-Test Suite
# ---------------------------------------------------------------------------

def _approx(a: float, b: float, tol: float = 1e-7, label: str = "") -> None:
    if not math.isclose(a, b, rel_tol=tol, abs_tol=tol):
        raise AssertionError(f"{label}: expected {b!r}, got {a!r} (diff={abs(a - b):.3e})")


def run_self_test() -> None:
    # 1. OLS 1D & multivariate + Ridge
    r1 = ols_1d([1, 2, 3, 4], [3, 5, 7, 9])
    _approx(r1["intercept"], 1.0, label="ols_1d intercept")
    _approx(r1["slope"], 2.0, label="ols_1d slope")
    _approx(r1["r2"], 1.0, label="ols_1d r2")

    rm = ols_fit([[1, 0], [0, 1], [1, 1], [2, 1]], [3, 4, 6, 8])  # y = 1 + 2*x1 + 3*x2
    _approx(rm["intercept"], 1.0, label="ols_fit intercept")
    _approx(rm["coefficients"][0], 2.0, label="ols_fit w1")
    _approx(rm["coefficients"][1], 3.0, label="ols_fit w2")

    # Ridge 1D centered: x=[-1, 0, 1], y=[-2, 0, 2], alpha=2 -> slope = 4 / (2 + 2) = 1.0
    rr = ridge_fit([[-1], [0], [1]], [-2, 0, 2], alpha=2.0, fit_intercept=True)
    _approx(rr["intercept"], 0.0, label="ridge intercept")
    _approx(rr["coefficients"][0], 1.0, label="ridge slope")

    # 2. Regression metrics
    _approx(mse([1, 2, 3], [1, 4, 1]), 8.0 / 3.0, label="mse")
    _approx(rmse([1, 2, 3], [1, 4, 1]), math.sqrt(8.0 / 3.0), label="rmse")
    _approx(mae([1, 2, 3], [1, 4, 1]), 4.0 / 3.0, label="mae")
    _approx(r2_score([3, -0.5, 2, 7], [2.5, 0.0, 2, 8]), 0.9486081370449679, label="r2")
    _approx(adjusted_r2(0.9, 10, 2), 1.0 - 0.1 * 9 / 7, label="adjusted_r2")

    # 3. Classification metrics & ROC-AUC (with ties)
    cm = confusion_metrics(tp=40, fp=10, tn=45, fn=5)
    _approx(cm["accuracy"], 0.85, label="accuracy")
    _approx(cm["precision"], 0.8, label="precision")
    _approx(cm["recall"], 40.0 / 45.0, label="recall")
    _approx(cm["specificity"], 45.0 / 55.0, label="specificity")
    _approx(cm["fpr"], 10.0 / 55.0, label="fpr")
    _approx(cm["f1"], 2 * 0.8 * (40 / 45) / (0.8 + 40 / 45), label="f1")

    cnt = confusion_counts([1, 1, 0, 0], [1, 0, 1, 0])
    assert cnt == {"tp": 1, "fp": 1, "tn": 1, "fn": 1}, cnt

    # Perfect separation AUC = 1.0; tied scores AUC = 0.75
    _approx(roc_auc([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8])["auc"], 0.75, label="roc_auc standard")
    _approx(roc_auc([1, 0, 1, 0], [0.9, 0.5, 0.5, 0.1])["auc"], 0.875, label="roc_auc tied")

    # 4. Entropy, IG, Gain Ratio, Gini (classic PlayTennis Outlook split: 9+,5- -> [2+,3-],[4+,0-],[3+,2-])
    _approx(entropy([9, 5]), 0.9402859586706311, label="entropy(9,5)")
    gr = gain_ratio([9, 5], [[2, 3], [4, 0], [3, 2]])
    _approx(gr["information_gain"], 0.24674981977443933, label="IG Outlook")
    _approx(gr["split_info"], 1.5774062828523454, label="SplitInfo Outlook")
    _approx(gr["gain_ratio"], 0.24674981977443933 / 1.5774062828523454, label="GainRatio Outlook")
    _approx(gini_impurity([5, 5]), 0.5, label="gini(5,5)")
    _approx(gini_impurity([7, 0]), 0.0, label="gini pure")
    gg = gini_gain([6, 6], [[6, 0], [0, 6]])
    _approx(gg["gini_gain"], 0.5, label="gini_gain perfect")

    # 5. KNN distances & prediction
    _approx(euclidean_distance([0, 0], [3, 4]), 5.0, label="euclidean")
    _approx(manhattan_distance([1, 2], [4, -2]), 7.0, label="manhattan")
    _approx(minkowski_distance([1, 2], [4, -2], p=1), 7.0, label="minkowski p=1")
    _approx(minkowski_distance([1, 2], [4, -2], p=math.inf), 4.0, label="chebyshev")
    _approx(cosine_similarity([1, 0], [1, 1]), 1.0 / math.sqrt(2.0), label="cosine_sim")
    _approx(cosine_distance([1, 2], [2, 4]), 0.0, label="cosine_dist parallel")
    knn_r = knn_classify([[0, 0], [0, 1], [5, 5]], ["A", "A", "B"], [0.2, 0.2], k=3)
    assert knn_r["predicted"] == "A"

    # 6. K-means
    km = kmeans_run([[0, 0], [0, 2], [10, 0], [10, 2]], [[0, 0], [10, 0]])
    assert km["converged"] and km["assignments"] == [0, 0, 1, 1]
    _approx(km["centroids"][0][1], 1.0, label="kmeans c0_y")
    _approx(km["sse"], 4.0, label="kmeans sse")

    # 7. Naive Bayes (categorical Laplace & Gaussian)
    nb_c = naive_bayes_categorical(
        [["S", "H"], ["S", "L"], ["R", "H"], ["R", "L"]],
        ["N", "N", "Y", "Y"],
        ["S", "H"],
        alpha=1.0,
    )
    # P(N)=0.5, P(S|N)=(2+1)/(2+2)=0.75, P(H|N)=(1+1)/(2+2)=0.5 -> joint=0.1875
    # P(Y)=0.5, P(S|Y)=(0+1)/(2+2)=0.25, P(H|Y)=(1+1)/(2+2)=0.5 -> joint=0.0625
    _approx(nb_c["joint_scores"]["N"], 0.1875, label="nb_cat joint N")
    _approx(nb_c["posteriors"]["N"], 0.75, label="nb_cat post N")
    assert nb_c["predicted"] == "N"

    _approx(gaussian_pdf(0.0, 0.0, 1.0), 1.0 / math.sqrt(2.0 * math.pi), label="gaussian_pdf std")
    nb_g = naive_bayes_gaussian([[0.0], [1.0], [10.0], [11.0]], ["A", "A", "B", "B"], [0.5])
    assert nb_g["predicted"] == "A"

    # 8. Sigmoid, logistic loss, softmax
    _approx(sigmoid(0.0), 0.5, label="sigmoid(0)")
    _approx(sigmoid(1000.0), 1.0, label="sigmoid overflow guard")
    _approx(sigmoid(-1000.0), 0.0, label="sigmoid underflow guard")
    _approx(logistic_loss([1, 0], [0.0, 0.0], from_logits=True), math.log(2.0), label="bce logits")
    sm = softmax([1000.0, 1000.0, 1000.0])
    _approx(sum(sm), 1.0, label="softmax sum")
    _approx(sm[0], 1.0 / 3.0, label="softmax uniform")

    # 9. Perceptron & MLP backprop finite-difference gradient check
    pu = perceptron_update([0.0, 0.0], 0.0, [1.0, 2.0], y=-1, lr=0.5, label_mode="signed")
    assert pu["updated"] and pu["w_new"] == [-0.5, -1.0] and pu["b_new"] == -0.5

    x_in = [0.6, -0.4]
    y_tgt = [0.8]
    W1 = [[0.2, -0.3], [0.5, 0.1]]
    b1 = [0.05, -0.1]
    W2 = [[0.4, -0.6]]
    b2 = [0.2]
    for h_act, o_act, l_fn in [
        ("sigmoid", "sigmoid", "half_mse"),
        ("tanh", "linear", "mse"),
        ("relu", "sigmoid", "bce"),
    ]:
        step = mlp_forward_backprop_step(
            x_in, y_tgt, W1, b1, W2, b2, lr=0.1, hidden_act=h_act, output_act=o_act, loss_fn=l_fn
        )
        eps = 1e-6
        for h in range(2):
            for d in range(2):
                W1p = [row[:] for row in W1]
                W1m = [row[:] for row in W1]
                W1p[h][d] += eps
                W1m[h][d] -= eps
                lp = mlp_forward_backprop_step(x_in, y_tgt, W1p, b1, W2, b2, hidden_act=h_act, output_act=o_act, loss_fn=l_fn)["loss"]
                lm = mlp_forward_backprop_step(x_in, y_tgt, W1m, b1, W2, b2, hidden_act=h_act, output_act=o_act, loss_fn=l_fn)["loss"]
                num_g = (lp - lm) / (2.0 * eps)
                _approx(step["dW1"][h][d], num_g, tol=1e-5, label=f"MLP dW1[{h}][{d}] ({h_act}/{o_act}/{l_fn})")
        for h in range(2):
            W2p = [row[:] for row in W2]
            W2m = [row[:] for row in W2]
            W2p[0][h] += eps
            W2m[0][h] -= eps
            lp = mlp_forward_backprop_step(x_in, y_tgt, W1, b1, W2p, b2, hidden_act=h_act, output_act=o_act, loss_fn=l_fn)["loss"]
            lm = mlp_forward_backprop_step(x_in, y_tgt, W1, b1, W2m, b2, hidden_act=h_act, output_act=o_act, loss_fn=l_fn)["loss"]
            _approx(step["dW2"][0][h], (lp - lm) / (2.0 * eps), tol=1e-5, label=f"MLP dW2[0][{h}] ({h_act}/{o_act}/{l_fn})")

    # 10. SVM
    smg = svm_margin([3, 4])
    _approx(smg["margin"], 0.4, label="svm_margin")
    spd = svm_point_distance([3, 4], -5, [3, 4], y=1)
    _approx(spd["distance"], 4.0, label="svm_point_distance")
    _approx(rbf_kernel([1, 0], [1, 0], gamma=0.5), 1.0, label="rbf self")
    _approx(poly_kernel([1, 2], [3, 4], degree=2, coef0=1), 144.0, label="poly_kernel")

    # 11. Apriori
    ap = apriori_metrics(
        [["bread", "milk"], ["bread", "diaper", "beer"], ["milk", "diaper"], ["bread", "milk", "diaper"]],
        ["bread"],
        ["milk"],
    )
    _approx(ap["support"], 0.5, label="apriori support")
    _approx(ap["confidence"], 2.0 / 3.0, label="apriori conf")
    _approx(ap["lift"], (2.0 / 3.0) / 0.75, label="apriori lift")
    _approx(ap["conviction"], 0.25 / (1.0 / 3.0), label="apriori conviction")

    # 12. 1D Gaussian EM (log-likelihood must be non-decreasing!)
    em = gmm_1d_step([1.0, 1.5, 2.0, 8.0, 8.5, 9.0], [0.5, 0.5], [2.0, 7.0], [1.0, 1.0])
    assert em["log_likelihood_after"] >= em["log_likelihood_before"] - 1e-12
    _approx(sum(em["weights"]), 1.0, label="gmm weights sum")
    assert all(math.isclose(sum(row), 1.0, abs_tol=1e-9) for row in em["gamma"])

    # 13. 2x2 PCA
    pts = [[-2, -2], [-1, -1], [0, 0], [1, 1], [2, 2]]
    p2 = pca_2d(pts, sample=True)
    _approx(p2["eigenvalues"][0], 5.0, label="pca lam1")
    _approx(p2["eigenvalues"][1], 0.0, label="pca lam2")
    _approx(p2["explained_variance_ratio"][0], 1.0, label="pca evr1")
    _approx(dot(p2["eigenvectors"][0], p2["eigenvectors"][1]), 0.0, label="pca ortho")

    # Verify A*v = lam*v on non-trivial symmetric matrix [[4, 2], [2, 3]]
    eig_nt = eigen_2x2([[4, 2], [2, 3]])
    for lam, vec in zip(eig_nt["eigenvalues"], eig_nt["eigenvectors"]):
        av = mat_vec_mul([[4, 2], [2, 3]], vec)
        _approx(av[0], lam * vec[0], label="eig check 0")
        _approx(av[1], lam * vec[1], label="eig check 1")

    print("verify_math_it3190.py --self-test: ALL 13 FORMULA SUITES PASSED (0 failures).")


def _json_default(obj: Any) -> Any:
    if isinstance(obj, float) and (math.isinf(obj) or math.isnan(obj)):
        return str(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="IT3190 (ML&DM) pure-stdlib numerical verifier CLI.")
    parser.add_argument("--self-test", action="store_true", help="Run full analytical + finite-difference self-test suite.")
    parser.add_argument("--list", action="store_true", help="List available callable verifier functions.")
    parser.add_argument("--call", type=str, help="Invoke a single exported function by name.")
    parser.add_argument("--args", type=str, default="{}", help="JSON object of keyword arguments for --call.")
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0
    if args.list:
        for name in sorted(EXPORTED_FUNCTIONS):
            doc = (EXPORTED_FUNCTIONS[name].__doc__ or "").splitlines()[0]
            print(f"  {name:30s} {doc}")
        return 0
    if args.call:
        fn = EXPORTED_FUNCTIONS.get(args.call)
        if fn is None:
            print(f"Error: unknown function '{args.call}'. Use --list to inspect available functions.", file=sys.stderr)
            return 2
        kwargs = json.loads(args.args)
        if not isinstance(kwargs, dict):
            print("Error: --args must decode to a JSON object of keyword arguments.", file=sys.stderr)
            return 2
        result = fn(**kwargs)
        print(json.dumps(result, indent=2, ensure_ascii=False, default=_json_default))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
