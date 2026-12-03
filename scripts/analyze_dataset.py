"""Buat delapan grafik dan ringkasan statistik dataset PiketOpt."""

import argparse
import os
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd

from dataset import CATEGORIES, COMPLEXES, DAYS, GROUPS, REGULAR_WEIGHT, ROOT, SCENARIOS, SHIFTS, load_config, read_tables, selected_history, semester_view
from validate_dataset import Report, validate

BLUE = "#126b79"
ORANGE = "#9c491d"


def save_chart(fig, directory, name):
    fig.savefig(directory / f"{name}.png", dpi=160, facecolor="white")
    plt.close(fig)


def bars(directory, name, values, title, xlabel, ylabel, horizontal=False):
    fig, ax = plt.subplots(figsize=(8.4, 4.7), layout="constrained")
    labels = [str(value) for value in values.index]
    if horizontal:
        containers = ax.barh([textwrap.fill(label, 22) for label in labels], values, color=BLUE, zorder=2)
        ax.invert_yaxis()
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis="x", alpha=0.22)
        ax.margins(x=0.16)
    else:
        containers = ax.bar(labels, values, color=BLUE, zorder=2)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis="y", alpha=0.22)
        ax.margins(y=0.20)
    ax.bar_label(containers, padding=4, color="#182e3b")
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    save_chart(fig, directory, name)


def repeat_counts(roan, window):
    """Hitung penugasan yang mengulang kategori setidaknya sekali dalam jendela."""
    assignments = roan[["minggu", "santri_id", "kategori_pekerjaan"]]
    prior = assignments.rename(columns={"minggu": "minggu_lalu"})
    pairs = assignments.merge(prior, on=["santri_id", "kategori_pekerjaan"])
    lag = pairs.minggu - pairs.minggu_lalu
    repeated = pairs.loc[lag.between(1, window)].drop_duplicates(["santri_id", "minggu"])
    return repeated.kategori_pekerjaan.value_counts().reindex(CATEGORIES, fill_value=0)


def analyze(tables, config, report, directory, summary_path):
    directory.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    semester = config["semester_aktif"]
    people = semester_view(tables, semester)["santri"]
    history = tables["riwayat_piket"]
    jobs = tables["pekerjaan_roan"]
    reference_reg = tables["jadwal_referensi"].assign(jenis_piket="Reguler", bobot_beban=REGULAR_WEIGHT)
    reference_roan = tables["jadwal_roan_referensi"].merge(
        jobs[["tugas_id", "kategori_pekerjaan", "bobot_beban"]], on="tugas_id"
    ).assign(jenis_piket="Roan Akbar")
    reference = pd.concat([reference_reg, reference_roan], ignore_index=True)
    population = semester_view(tables, config["semester_arsip"])["santri"] if not history.empty else people
    assignments = history if not history.empty else reference
    period_label = "historis" if not history.empty else "referensi"
    regular = assignments.query("jenis_piket == 'Reguler'")
    roan = assignments.query("jenis_piket == 'Roan Akbar'")
    area_counts = people.kompleks.value_counts().reindex(COMPLEXES, fill_value=0)
    group_counts = people.kelompok_piket.value_counts().reindex(GROUPS, fill_value=0)
    bars(directory, "01_distribusi_kompleks", area_counts, "Jumlah santri per kompleks", "Kompleks", "Santri")
    bars(directory, "02_distribusi_kelompok", group_counts, "Jumlah santri per kelompok piket", "Kelompok", "Santri")

    availabilities = {
        sid: frame.pivot_table(index="shift", columns="hari", values="tersedia")
        .reindex(index=list(SHIFTS), columns=DAYS) * 100
        for sid, frame in tables["ketersediaan"].groupby("semester_id", sort=False)
    }
    availability = availabilities[semester]
    fig, axes = plt.subplots(len(availabilities), 1, figsize=(8.4, 2.1 * len(availabilities) + 0.7),
                             layout="constrained", squeeze=False)
    for ax, (sid, panel) in zip(axes[:, 0], availabilities.items()):
        heat = ax.imshow(panel, vmin=0, vmax=100, cmap="YlGnBu", aspect="auto")
        ax.set(xticks=range(len(DAYS)), xticklabels=DAYS, yticks=range(len(SHIFTS)), yticklabels=SHIFTS,
               title=f"Ketersediaan santri · {sid}")
        for row, shift in enumerate(SHIFTS):
            for col, day in enumerate(DAYS):
                value = panel.loc[shift, day]
                ax.text(col, row, f"{value:.1f}%", ha="center", va="center",
                        color="white" if value >= 67 else "#142f44")
    fig.colorbar(heat, ax=axes[:, 0], label="Santri tersedia (%)", shrink=0.9)
    save_chart(fig, directory, "03_heatmap_ketersediaan")

    capacities = jobs.kapasitas.value_counts().reindex(range(1, 5), fill_value=0)
    weights = jobs.bobot_beban.value_counts().reindex(range(1, 6), fill_value=0)
    bars(directory, "04_distribusi_kapasitas_roan", capacities, "Kapasitas pekerjaan Roan Akbar",
         "Petugas per pekerjaan", "Pekerjaan")
    bars(directory, "05_distribusi_bobot_roan", weights, "Bobot estimasi pekerjaan Roan Akbar",
         "Bobot per petugas", "Pekerjaan")

    regular_counts = regular.santri_id.value_counts().reindex(population.santri_id, fill_value=0)
    total_counts = assignments.santri_id.value_counts().reindex(population.santri_id, fill_value=0)
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.6), sharey=True, layout="constrained")
    fig.suptitle(f"Distribusi frekuensi piket {period_label}")
    for ax, counts, label, color in zip(
        axes, (regular_counts, total_counts), ("Reguler", "Reguler dan Roan Akbar"), (BLUE, ORANGE)
    ):
        values = counts.value_counts().sort_index()
        container = ax.bar(values.index, values, color=color, zorder=2)
        ax.bar_label(container, padding=4)
        ax.set(title=label, xlabel="Penugasan per santri", xticks=values.index)
        ax.grid(axis="y", alpha=0.22)
        ax.margins(y=0.20)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Santri")
    axes[0].yaxis.set_major_locator(MaxNLocator(integer=True))
    save_chart(fig, directory, "06_distribusi_frekuensi")

    burdens = assignments.groupby("santri_id").bobot_beban.sum().reindex(population.santri_id, fill_value=0)
    burden_distribution = burdens.value_counts().reindex(range(burdens.min(), burdens.max() + 1), fill_value=0)
    bars(directory, "07_distribusi_beban", burden_distribution, f"Akumulasi beban {period_label}",
         "Total bobot reguler dan Roan per santri", "Santri")
    window = config["aturan_rotasi"]["jendela_minggu"]
    repeated = repeat_counts(roan, window)
    bars(directory, "08_pengulangan_kategori_roan", repeated, f"Pengulangan kategori Roan {period_label} · jendela {window} minggu",
         "Penugasan berulang", "Kategori", horizontal=True)

    cross = selected_history(history, config).query("jenis_piket == 'Roan Akbar'")
    combined = pd.concat([cross, reference_roan], ignore_index=True)
    future_repeats = (
        repeat_counts(combined, window).sum() - repeat_counts(cross, window).sum()
    )
    lines = [
        f"# PiketOpt · {config['skenario_dataset']}", "",
        f"Semester aktif **{semester}**. Riwayat arsip **{len(history)} penugasan**. "
        f"Penggunaan riwayat lintas semester **{'aktif' if config['gunakan_riwayat_lintas_semester'] else 'nonaktif'}**.", "",
        f"Validasi **{report['status']}** pada {len(report['pemeriksaan'])} pemeriksaan. "
        f"Dataset direproduksi dari seed {config['random_seed']}.", "",
        "## Dataset", "", "| Berkas | Baris data |", "|---|---:|",
        *(f"| `{filename}` | {count if count is not None else '1 objek JSON'} |"
          for filename, count in report["jumlah_baris"].items()),
        "", "## Santri dan kapasitas", "",
        "- Kompleks " + ", ".join(f"{key} {value}" for key, value in area_counts.items()) + ".",
        "- Kelompok " + ", ".join(f"{key} {value}" for key, value in group_counts.items()) + ".",
        f"- Ketersediaan rata-rata pagi {availability.loc['Pagi'].mean():.1f}% dan "
        f"sore {availability.loc['Sore'].mean():.1f}%.",
        f"- Reguler mengisi {report['kapasitas']['reguler_per_minggu']} posisi per minggu dalam "
        f"{len(tables['slot_reguler'])} slot.",
        f"- Roan Akbar mengisi {report['kapasitas']['roan_per_minggu']} posisi per minggu dalam {len(jobs)} pekerjaan.",
        "", "## Kelayakan izin", "",
        "| Skenario | Izin | Feasible | Metode | Perubahan penugasan (D) |", "|---|---:|---|---|---:|",
    ]
    for scenario, result in report["kelayakan"]["izin"].items():
        methods = ", ".join(sorted({row["metode"].replace("_", " ") for row in result["minggu"]}))
        changes = sum(row["D"] for row in result["minggu"]) if result["feasible"] else "–"
        lines.append(f"| {scenario} | {result['jumlah_izin']} | {'Ya' if result['feasible'] else 'Tidak'} "
                     f"| {methods} | {changes} |")
    if not report["kelayakan"]["izin"]:
        lines.append("| — | 0 | — | — | — |")
    denominators = roan.minggu.gt(roan.minggu.min()).sum()
    lines.extend([
        "", f"## Statistik {period_label}", "",
        f"- Frekuensi reguler per santri {regular_counts.min()}–{regular_counts.max()} kali "
        f"(rata-rata {regular_counts.mean():.2f}).",
        f"- Akumulasi bobot per santri {burdens.min()}–{burdens.max()} "
        f"(rata-rata {burdens.mean():.2f}).",
        f"- {repeated.sum()} dari {denominators} penugasan Roan setelah minggu pertama mengulang "
        f"kategori dalam jendela {window} minggu.",
        f"- Pada periode optimasi, {future_repeats} dari {len(reference_roan)} penugasan Roan mengulang "
        f"kategori dalam jendela {window} minggu dengan riwayat yang diaktifkan.",
        f"- Perubahan ketersediaan bertanggal {len(tables['perubahan_ketersediaan'])} entri.",
        "", "## Grafik", "",
        *(f"- [{chart.name}](dataset_analysis/{chart.name})" for chart in sorted(directory.glob("0[1-8]_*.png"))),
        "", "## Status Phase 2", "",
        "Dataset siap sebagai masukan simulasi Phase 2. Pola mingguan diulang dalam tiap semester, kelayakan kelompok "
        "diasumsikan, dan bobot pekerjaan merupakan estimasi.",
        "", f"[Asumsi]({os.path.relpath(ROOT / 'docs/assumptions.md', summary_path.parent)})",
        *(["[Laporan validasi](validation_report.json)"] if (summary_path.parent / "validation_report.json").is_file() else []),
    ])
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--results-dir", type=Path)
    args = parser.parse_args()
    single = (args.data_dir / "santri.csv").is_file()
    default_results = ROOT / "results"
    if single:
        sources = [(args.data_dir, args.results_dir or default_results / args.data_dir.name)]
    else:
        results_dir = args.results_dir or default_results
        sources = [(args.data_dir / scenario, results_dir / scenario) for scenario in SCENARIOS]
    overview = [
        "# Ringkasan eksperimen PiketOpt", "",
        "Setiap skenario mempunyai roster, histori, ketersediaan, dan jadwal referensi tersendiri.", "",
        "| Skenario | Baris riwayat | Reguler per minggu | Roan per minggu | Pemeriksaan lulus |",
        "|---|---:|---:|---:|---:|",
    ]
    try:
        for source, output in sources:
            config = load_config(source / "config.json")
            tables = read_tables(source)
            report = validate(tables, config, Report())
            if report["status"] != "lulus":
                raise ValueError(", ".join(report["error"]))
            analyze(tables, config, report, output / "dataset_analysis", output / "dataset_summary.md")
            scenario = config["skenario_dataset"]
            coverage = report["kapasitas"]
            overview.append(
                f"| [{scenario}]({scenario}/dataset_summary.md) | {len(tables['riwayat_piket'])} | "
                f"{coverage['reguler_per_minggu']} | {coverage['roan_per_minggu']} | "
                f"{len(report['pemeriksaan'])} |"
            )
            print(f"Delapan grafik dan ringkasan tersimpan di {output}.")
        if not single:
            (results_dir / "dataset_summary.md").write_text("\n".join(overview) + "\n", encoding="utf-8")
    except (ValueError, KeyError, OSError, TypeError) as error:
        parser.exit(1, f"Gagal menganalisis dataset: {error}\n")


if __name__ == "__main__":
    main()
