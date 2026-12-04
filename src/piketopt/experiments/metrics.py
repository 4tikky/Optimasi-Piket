"""Metrik pelaporan yang tidak mengubah fungsi objektif."""

import math
import statistics

import numpy as np
from scipy.stats import rankdata, t, wilcoxon


def gap(fitness, exact):
    if fitness is None or exact is None:
        return None, None
    absolute = fitness - exact
    if abs(absolute) <= 1e-12:
        absolute = 0.0
    if absolute < 0:
        raise ValueError("Fitness lebih rendah daripada baseline eksak. Periksa ekuivalensi.")
    return absolute, 100 * absolute / exact if exact > 0 else None


def improvement(baseline, fitness):
    return 100 * (baseline - fitness) / baseline if baseline and fitness is not None else None


def fairness(values):
    ordered = sorted(float(v) for v in values)
    if not ordered:
        return dict.fromkeys(("mean", "variance", "std", "cv", "gini", "min", "max"))
    if ordered[0] < 0:
        raise ValueError("Metrik beban memerlukan nilai nonnegatif.")
    size = len(ordered)
    mean = statistics.fmean(ordered)
    variance = statistics.pvariance(ordered)
    std = math.sqrt(variance)
    gini = (2 * sum(i * value for i, value in enumerate(ordered, 1)) / (size**2 * mean)
            - (size + 1) / size) if mean else 0.0
    return {"mean": mean, "variance": variance, "std": std, "cv": std / mean if mean else 0.0,
            "gini": max(0., gini), "min": ordered[0], "max": ordered[-1]}


def describe(values):
    values = [value for value in values if value is not None]
    n = len(values)
    base = dict.fromkeys(("best", "mean", "median", "worst", "std", "iqr", "ci_low", "ci_high"))
    if not values:
        return {"n": n, **base}
    low, median, high = (float(value) for value in np.quantile(values, [.25, .5, .75]))
    mean = statistics.fmean(values)
    std = statistics.stdev(values) if n > 1 else None
    margin = float(t.ppf(.975, n-1)) * std / math.sqrt(n) if std is not None else None
    return {"n": n, "best": min(values), "mean": mean, "median": median, "worst": max(values),
            "std": std, "iqr": high - low, "ci_low": mean - margin if margin is not None else None,
            "ci_high": mean + margin if margin is not None else None}


def paired(label, first, second):
    keys = sorted(first.keys() & second.keys())
    diff = np.asarray([first[seed] - second[seed] for seed in keys])
    nonzero = diff[np.abs(diff) > 1e-12]
    if not len(diff):
        return {"comparison": label, "pairs": 0, "median_difference": None, "rank_biserial": None, "p": None}
    if not len(nonzero):
        probability = 1.0
        effect = 0.0
    else:
        ranks = rankdata(abs(nonzero))
        effect = float(np.dot(ranks, np.sign(nonzero)) / sum(ranks))
        probability = float(wilcoxon(nonzero, alternative="two-sided", method="auto").pvalue)
    return {"comparison": label, "pairs": len(keys), "nonzero_pairs": len(nonzero),
            "median_difference": float(np.median(diff)), "rank_biserial": effect, "p": probability}


def holm(rows):
    tests = sorted((row for row in rows if row["p"] is not None), key=lambda row: row["p"])
    adjusted = 0.0
    for index, row in enumerate(tests):
        adjusted = max(adjusted, min(1., row["p"] * (len(tests) - index)))
        row["p_holm"] = adjusted
    return rows
