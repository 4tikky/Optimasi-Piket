"""Grafik diagnostik dari CSV hasil eksperimen."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

CREAM, FOREST, SAGE = "#f8f4e8", "#234e3a", "#89a883"
INK = "#25372d"
plt.rcParams.update({"figure.facecolor": CREAM, "axes.facecolor": CREAM, "axes.labelcolor": INK,
                     "text.color": INK, "xtick.color": INK, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def chart(output, name, title, xlabel, ylabel, draw, size=(8.5, 4.4)):
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    draw(ax)
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis="y", alpha=0.22, color=FOREST)
    fig.savefig(output / f"{name}.png", dpi=155)
    plt.close(fig)


def plot_regular(output):
    convergence(output, "reguler")
    baseline_plot(output, "reguler")
    frame = pd.read_csv(output / "frekuensi_reguler_individu.csv")
    if not frame.empty:
        groups = frame.groupby("kelompok", sort=True)
        labels = list(groups.groups)
        chart(output, "frekuensi_per_kelompok", "Frekuensi reguler per kelompok komitmen",
              "Kelompok slot · frekuensi proyeksi", "Jumlah tugas per santri",
              lambda ax: (
                  ax.boxplot([group.proyeksi for _, group in groups], tick_labels=labels, patch_artist=True,
                             boxprops={"facecolor": SAGE, "color": FOREST}, medianprops={"color": FOREST}),
                  ax.tick_params(axis="x", rotation=70),
              ), (11.5, 5.2))


def convergence(output, kind):
    frame = pd.read_csv(output / f"konvergensi_{kind}.csv")
    chart(output, f"konvergensi_{kind}", f"Konvergensi GA {kind.title()}", "Generasi", "Fitness minimasi",
          lambda ax: (ax.plot(frame.generation, frame.best_so_far, label="Terbaik sejauh ini", color=FOREST),
                      ax.plot(frame.generation, frame.average_feasible, label="Rata-rata layak", color=SAGE),
                      ax.legend(frameon=False)))


def baseline_plot(output, kind):
    frame = pd.read_csv(output / f"evaluasi_{kind}.csv").dropna(subset=["fitness"])
    chart(output, f"baseline_{kind}", f"Fitness pembanding {kind.title()}", "Metode", "Fitness minimasi",
          lambda ax: ax.bar(frame.metode, frame.fitness, color=[FOREST] + [SAGE] * (len(frame) - 1)))


def plot_roan(output):
    convergence(output, "roan")
    baseline_plot(output, "roan")
    frame = pd.read_csv(output / "beban_proyeksi_roan.csv")
    if not frame.empty:
        chart(output, "beban_sebelum_dan_sesudah", "Beban sebelum dan proyeksi setelah Roan", "Beban per peserta", "Peserta",
              lambda ax: (ax.hist([frame.beban_sebelum, frame.beban_proyeksi], bins=12,
                                  color=[SAGE, FOREST], label=["Aktual sebelum Roan", "Proyeksi termasuk Roan"]),
                          ax.legend(frameon=False)))


def plot_ablation(output):
    frame = pd.read_csv(output / "evaluasi_integrasi.csv")
    labels = ["A · Histori", "B · Beban aktual", "C · Beban + prioritas"]
    for field, title, unit in (
        ("fitness_konteks_penuh", "Perbandingan ablation dalam satu konteks evaluasi", "Fitness minimasi"),
        ("pengulangan_kategori", "Pengulangan kategori Roan", "Proporsi dari peserta dengan riwayat"),
        ("prioritas_terpenuhi", "Pemenuhan prioritas Roan di Ndalem", "Proporsi prioritas yang terpenuhi"),
    ):
        chart(output, field, title, "Konfigurasi pencarian", unit,
              lambda ax, column=field: ax.bar(labels, frame[column], color=[SAGE, SAGE, FOREST]))
    columns = ["sendiri", "bersama", "pasangan", "lainnya"]
    chart(output, "distribusi_lintas_kompleks", "Jenis penempatan Roan", "Konfigurasi pencarian", "Penugasan",
          lambda ax: (frame[columns].set_axis(labels).plot.bar(stacked=True, ax=ax,
                      color=[FOREST, SAGE, "#b7ba8e", "#c68856"], rot=0),
                      ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.22))))


def plot_multiweek(output):
    output = Path(output)
    frame = pd.read_csv(output / "distribusi_multiweek.csv")
    groups = frame.groupby("minggu")
    for key, title, unit in (
        ("beban_aktual", "Distribusi beban aktual kumulatif", "Beban terkonfirmasi per santri"),
        ("frekuensi_reguler", "Pemerataan frekuensi reguler lintas minggu", "Jumlah tugas terkonfirmasi per santri"),
    ):
        chart(output, f"multiweek_{key}", title, "Minggu", unit,
              lambda ax, column=key: ax.boxplot([group[column] for _, group in groups],
                  tick_labels=[str(label) for label in groups.groups], patch_artist=True,
                  boxprops={"facecolor": SAGE, "color": FOREST}, medianprops={"color": FOREST}))
