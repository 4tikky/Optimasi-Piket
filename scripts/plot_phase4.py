"""Buat 21 grafik Phase 4 dari hasil standard yang tersimpan."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FOREST, SAGE, CREAM, CHARCOAL = "#183D3D", "#93B1A6", "#F5F3EB", "#263238"
COLORS = [FOREST, SAGE, "#4e756c", "#bd8861", "#7f694f", "#62676c"]
METHODS = {
    "reference": "Referensi", "greedy": "Greedy", "exact": "Eksak",
    "random": "Acak satu kali", "random_search": "Pencarian acak",
    "original_ga": "GA awal", "tuned_ga": "GA terpilih", "tuned_integrated": "GA terintegrasi",
}
MODULES = {"regular": "Reguler", "roan": "Roan Akbar"}
plt.rcParams.update({"figure.facecolor": CREAM, "axes.facecolor": CREAM, "text.color": CHARCOAL,
                     "axes.labelcolor": CHARCOAL, "xtick.color": CHARCOAL, "ytick.color": CHARCOAL,
                     "axes.spines.right": False, "axes.spines.top": False, "axes.titleweight": "bold",
                     "font.size": 10})


def read(root, name):
    return pd.read_csv(root / name)


def canvas(title, columns=2, rows=1, size=None):
    fig, ax = plt.subplots(rows, columns, figsize=size or (10.7 if columns > 1 else 8.5, 4.8 * rows),
                           squeeze=False, layout="constrained")
    fig.suptitle(title, color=FOREST, fontsize=14, fontweight="bold")
    for panel in ax.flat:
        panel.set_axisbelow(True)
        panel.grid(axis="y", color=SAGE, alpha=.45)
    return fig, ax.ravel()


def finish(fig, root, name):
    fig.savefig(root / f"{name}.png", dpi=170)
    plt.close(fig)


def box(ax, groups, ylabel):
    labels = list(groups)
    if labels:
        for i, values in enumerate(groups.values(), 1):
            if len(values) == 1:
                ax.scatter([i], values, marker="D", color=FOREST, zorder=5)
            elif len(values) > 1:
                ax.boxplot([values], positions=[i], widths=.55, patch_artist=True, manage_ticks=False,
                           boxprops={"facecolor": SAGE, "edgecolor": FOREST}, medianprops={"color": FOREST})
        ax.set_xticks(range(1, len(labels)+1), labels, rotation=25, ha="right")
    ax.set_ylabel(ylabel)


def groups(frame, by, field, labels=None):
    return {(labels or {}).get(key, key): group[field].dropna().to_numpy()
            for key, group in frame.groupby(by, sort=False)}


def benchmark_figures(root, output, final):
    for index, field, title, ylabel in (
        (1, "fitness", "Fitness pembanding pada seed evaluasi", "Penalti (lebih rendah lebih baik)"),
        (2, "runtime_sec", "Waktu komputasi pembanding", "Detik per run (skala log)"),
    ):
        fig, axes = canvas(title)
        for module, ax in zip(MODULES, axes):
            box(ax, groups(final[final.module == module], "method", field, METHODS), ylabel)
            ax.set_title(MODULES[module])
            if field == "runtime_sec":
                ax.set_yscale("log")
        finish(fig, output, f"{index:02}_baseline_{field}")

    stochastic = final[final.method.isin(("original_ga", "tuned_ga"))]
    for index, field, title, label in (
        (10, "fitness", "Distribusi fitness GA pada seed held-out", "Penalti (lebih rendah lebih baik)"),
        (11, "relative_gap_pct", "Distribusi gap terhadap minimum eksak", "Gap relatif (%)"),
    ):
        fig, axes = canvas(title)
        for module, ax in zip(MODULES, axes):
            box(ax, groups(stochastic[stochastic.module == module], "method", field, METHODS), label)
            ax.set_title(MODULES[module])
        finish(fig, output, f"{index:02}_{field}_held_out")
    fig, axes = canvas("Trade-off antara waktu dan kualitas")
    for module, ax in zip(MODULES, axes):
        for index, (method, subset) in enumerate(final[final.module == module].groupby("method", sort=False)):
            ax.scatter(subset.runtime_sec, subset.fitness, color=COLORS[index % len(COLORS)],
                       label=METHODS.get(method, method), alpha=.80, s=25)
        ax.set(xscale="log", xlabel="Detik per run", ylabel="Penalti (lebih rendah lebih baik)", title=MODULES[module])
    axes[-1].legend(loc="best", frameon=False, fontsize=8)
    finish(fig, output, "12_waktu_dan_kualitas")


def operator_and_tuning(output, operators, tuning):
    fig, (ax,) = canvas("Screening operator Roan pada anggaran evaluasi yang sama", 1, size=(10.5, 5))
    labels = {"original": "Awal", "uniform": "Uniform", "cycle": "Siklus", "multi": "Multi-swap",
              "adaptive": "Adaptif", "mixed": "Campuran", "uniform_multi_mixed": "Uniform + multi + campuran",
              "cycle_adaptive_mixed": "Siklus + adaptif + campuran"}
    box(ax, groups(operators[operators.module == "roan"], "candidate", "fitness", labels),
        "Fitness development (lebih rendah lebih baik)")
    finish(fig, output, "03_operator")
    for index, prefix, field, title in (
        (4, "pop_", "population_size", "Ukuran populasi pada anggaran mendekati tetap"),
        (5, "gen_", "generations", "Jumlah generasi dengan populasi tetap"),
    ):
        fig, axes = canvas(title)
        for module, ax in zip(MODULES, axes):
            frame = tuning[(tuning.module == module) & tuning.candidate.str.startswith(prefix)].copy()
            stats = frame.groupby(field).fitness.agg(["min", "median", "max"])
            ax.plot(stats.index, stats["median"], marker="o", color=FOREST)
            ax.fill_between(stats.index, stats["min"], stats["max"], color=SAGE, alpha=.55)
            ax.set(xlabel="Ukuran populasi" if index == 4 else "Generasi", ylabel="Penalti development",
                   title=MODULES[module])
        finish(fig, output, f"{index:02}_{field}")
    rates = tuning[tuning.stage == "3_rates"]
    fig, axes = canvas("Sensitivitas probabilitas crossover dan mutasi")
    for module, ax in zip(MODULES, axes):
        frame = rates[rates.module == module].copy()
        frame["rate_label"] = [f"{x:.2f} / {y:.2f}" for x, y in zip(frame.crossover_rate, frame.mutation_rate)]
        box(ax, groups(frame, "rate_label", "fitness"), "Penalti development")
        ax.set(xlabel="Crossover / mutasi", title=MODULES[module])
    finish(fig, output, "06_laju_operator")

    fig, (ax,) = canvas("Peta tuning Roan · median fitness tiap kombinasi yang diuji", 1)
    grid = rates[rates.module == "roan"].pivot_table(index="mutation_rate", columns="crossover_rate",
                                                    values="fitness", aggfunc="median").sort_index(ascending=False)
    cmap = plt.get_cmap("YlGn").copy()
    cmap.set_bad(CREAM)
    image = ax.imshow(grid, cmap=cmap)
    ax.set(xticks=range(len(grid.columns)), xticklabels=grid.columns, yticks=range(len(grid)), yticklabels=grid.index,
           xlabel="Probabilitas crossover", ylabel="Probabilitas mutasi")
    midpoint = (np.nanmin(grid.values) + np.nanmax(grid.values)) / 2
    for i in range(len(grid)):
        for j in range(len(grid.columns)):
            score = grid.iloc[i,j]
            ax.text(j, i, f"{score:.4f}" if pd.notna(score) else "—", ha="center", va="center",
                    color="white" if pd.notna(score) and score > midpoint else CHARCOAL)
    ax.grid(False)
    fig.colorbar(image, ax=ax, label="Fitness development (lebih rendah lebih baik)")
    finish(fig, output, "07_heatmap_tuning")


def convergence(root, output, final):
    trace = read(root, "convergence_histories.csv.gz")
    keys = final[(final.module == "roan") & final.method.isin(("original_ga", "tuned_ga"))][["run_id", "method", "ga_seed"]]
    frame = trace.merge(keys, on="run_id")
    fig, axes = canvas("Konvergensi Roan pada seed held-out")
    for method, ax in zip(("original_ga", "tuned_ga"), axes):
        for idx, (_, series) in enumerate(frame[frame.method == method].groupby("ga_seed")):
            ax.step(series.evaluations, series.best_so_far, where="post", color=COLORS[idx % len(COLORS)], alpha=.75)
        ax.set(title=METHODS[method], xlabel="Evaluasi objektif", ylabel="Fitness terbaik sejauh ini")
    finish(fig, output, "08_konvergensi_per_seed")

    fig, (ax,) = canvas("Konvergensi Roan · median dan rentang antarkuartil", 1)
    for idx, (method, group) in enumerate(frame.groupby("method")):
        points = group.groupby("evaluations").best_so_far
        med, low, high = points.median(), points.quantile(.25), points.quantile(.75)
        ax.plot(med.index, med, color=[FOREST, "#4e756c"][idx], label=METHODS[method])
        ax.fill_between(med.index, low, high, color=COLORS[idx], alpha=.25)
    ax.set(xlabel="Evaluasi objektif", ylabel="Fitness terbaik sejauh ini")
    ax.legend(frameon=False)
    finish(fig, output, "09_konvergensi_median")


def sensitivity_ablation(root, output):
    sensitivity = read(root, "sensitivity/weight_sensitivity.csv")
    roan = sensitivity[sensitivity.module == "roan"]
    sensitivity_labels = {"default":"Default", "balanced":"Seimbang", "workload":"Beban", "rotation":"Rotasi",
                          "complex":"Kompleks", "priority":"Prioritas"}
    fig, axes = canvas("Sensitivitas bobot Roan · komponen mentah", 2, 2)
    for ax, (field, name) in zip(axes, (("participant_variance","Varians beban"),("R_normalized","Proporsi pengulangan"),
                                     ("lainnya_rate","Proporsi kompleks lain"),("priority_fulfillment","Proporsi prioritas terpenuhi"))):
        box(ax, groups(roan, "profile", field, sensitivity_labels), name)
    finish(fig, output, "13_sensitivitas_bobot")

    ablation = read(root, "ablation/integration_ablation_runs.csv")
    variants = {"A_histori":"A · Histori", "B_beban":"B · Beban", "C_beban_prioritas":"C · Prioritas"}
    for index, field, title, unit in (
        (14, "fitness", "Ablation · fitness dengan evaluator penuh yang sama", "Penalti (lebih rendah lebih baik)"),
        (15, "participant_variance", "Ablation · pemerataan beban proyeksi", "Varians peserta (lebih rendah lebih baik)"),
        (16, "R_normalized", "Ablation · pengulangan kategori", "Proporsi pengulangan (lebih rendah lebih baik)"),
        (18, "priority_fulfillment", "Ablation · pemenuhan prioritas Ndalem", "Proporsi terpenuhi (lebih tinggi lebih baik)"),
    ):
        fig, axes = canvas(title)
        for method, ax in zip(("original_ops", "selected_ops"), axes):
            box(ax, groups(ablation[ablation.method == method], "variant", field, variants), unit)
            ax.set_title("Operator awal" if method == "original_ops" else "Operator terpilih")
        finish(fig, output, f"{index:02}_ablation_{field}")
    fig, axes = canvas("Ablation · distribusi penempatan kompleks")
    cols = ["sendiri_rate", "bersama_rate", "pasangan_rate", "lainnya_rate"]
    for method, ax in zip(("original_ops", "selected_ops"), axes):
        frame = ablation[ablation.method == method].groupby("variant", sort=False)[cols].mean()
        base = np.zeros(len(frame))
        for idx, (column, label) in enumerate(zip(cols, ("Sendiri", "Area bersama", "Pasangan", "Lainnya"))):
            ax.bar([variants[v] for v in frame.index], frame[column], bottom=base, color=COLORS[idx], label=label)
            base += frame[column].to_numpy()
        ax.set(title="Operator awal" if method == "original_ops" else "Operator terpilih", ylabel="Proporsi penempatan")
    axes[-1].legend(frameon=False, loc="upper center", bbox_to_anchor=(.5,-.13), ncol=2)
    finish(fig, output, "17_distribusi_kompleks")


def multi_robust(root, output):
    multi = read(root, "multiweek/multiweek_comparison.csv")
    for index, title, metrics in (
        (19, "Perkembangan beban aktual kumulatif", [("total_workload","Beban total"),("actual_workload_variance","Varians beban")]),
        (20, "Fairness relatif lintas minggu", [("actual_workload_gini","Gini beban"),("actual_freq_cv","CV frekuensi reguler")]),
    ):
        fig, axes = canvas(title)
        for ax, (field, label) in zip(axes, metrics):
            for idx, (method, frame) in enumerate(multi.groupby("strategy", sort=False)):
                points = frame.groupby("week")[field].median()
                ax.plot(points.index, points, color=COLORS[idx], marker="o", label=METHODS.get(method, method))
            ax.set(xlabel="Minggu", ylabel=label, xticks=sorted(multi.week.unique()))
        axes[0].legend(frameon=False, loc="upper center", bbox_to_anchor=(.5,-.15), ncol=2, fontsize=9)
        finish(fig, output, f"{index:02}_multiweek")
    frame = read(root, "robustness/robustness_results.csv")
    frame["label"] = [f"{scenario} · M{week}" for scenario, week in zip(frame.scenario, frame.week)]
    frame["feasible"] = frame.status == "LAYAK"
    grid = frame.pivot_table(index="label", columns="module", values="feasible", aggfunc="mean")
    fig, (ax,) = canvas("Robustness · proporsi run layak per skenario", 1, size=(9,6))
    grid.rename(columns=MODULES).plot.barh(ax=ax, color=[FOREST, SAGE])
    ax.set(xlim=(0,1.08), xlabel="Proporsi run layak", ylabel="")
    ax.invert_yaxis()
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, -.10), ncol=2)
    finish(fig, output, "21_robustness")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results/phase4/standard")
    args = parser.parse_args()
    root = args.results_dir
    out = root / "figures"
    out.mkdir(parents=True, exist_ok=True)
    final = read(root, "final_evaluation/final_evaluation_runs.csv")
    benchmark_figures(root, out, final)
    operator_and_tuning(out, read(root, "operators/operator_runs.csv"), read(root, "tuning/tuning_runs.csv"))
    convergence(root, out, final)
    sensitivity_ablation(root, out)
    multi_robust(root, out)
    print(f"{len(list(out.glob('*.png')))} grafik diekspor.")


if __name__ == "__main__":
    main()
