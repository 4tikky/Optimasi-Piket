"""Hasilkan grafik dan ringkasan dari paket eksperimen Phase 1.1."""

import argparse
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from dataset import ROOT, WORKED, latest_rows, load_config, preference_kind, read_tables
from validate_dataset import validate

TEAL = "#126b79"
GOLD = "#d48b38"
NAVY = "#294566"
TITLES = {
    "a_cold_start": "A · Cold Start",
    "b_with_history": "B · Riwayat",
    "c_reguler_ringan": "C · Reguler ringan",
    "c_reguler_buntu": "C · Reguler buntu",
    "c_reguler_disetujui": "C · Reguler berizin lintas slot",
    "c_roan_3": "C · Roan 3 izin",
    "c_roan_10": "C · Roan 10 izin",
    "d_transisi_libur": "D · Transisi dan libur",
}


def save(fig, output, name):
    fig.savefig(output / f"{name}.png", dpi=150, facecolor="white")
    plt.close(fig)


def bar(frame, title, xlabel, output, name, stacked=False, horizontal=False):
    size = (9.2, max(3.8, 0.37 * len(frame) + 1.9)) if horizontal else (10.4, 4.7)
    colors = [TEAL, GOLD, NAVY, "#ab6259", "#818c4f"]
    ax = frame.plot.barh(figsize=size, stacked=stacked, color=colors[:len(frame.columns)], width=0.76) if horizontal else (
        frame.plot.bar(figsize=size, stacked=stacked, color=colors[:len(frame.columns)], width=0.74)
    )
    ax.set_title(title, loc="left", fontweight="bold", pad=13)
    ax.set_xlabel(xlabel if horizontal else "")
    ax.set_ylabel("" if horizontal else xlabel)
    if horizontal:
        ax.invert_yaxis()
    else:
        ax.tick_params(axis="x", labelrotation=0)
    ax.grid(axis="x" if horizontal else "y", alpha=0.25)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    if len(frame.columns) == 1:
        ax.get_legend().remove()
    else:
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10 if horizontal else -0.13), ncol=min(3, len(frame.columns)),
                  frameon=False)
    ax.figure.tight_layout()
    save(ax.figure, output, name)


def weekly_metrics(packs):
    rows = []
    for key, (config, _, report) in packs.items():
        for key_week in report["minggu"]:
            regular, roan = key_week["reguler"], key_week["roan"]
            semester = key_week["semester_id"]
            label_semester = " arsip" if semester != config["semester_aktif"] else ""
            rows.append({
                "label": f"{TITLES.get(key, key)}{label_semester} · M{key_week['minggu']}",
                "kebutuhan": regular["kebutuhan"], "kandidat": regular["kandidat_unik"],
                "sesudah_izin": regular["terisi_setelah_izin"],
                "peserta": roan["peserta"], "kapasitas": roan["kapasitas"], "roan_matching": roan["matching"],
            })
    return pd.DataFrame(rows).set_index("label")


def analyze(packs, output):
    output.mkdir(parents=True, exist_ok=True)
    primary = packs.get("b_with_history", next(iter(packs.values())))[1]
    active = [row for row in primary["santri"] if row["status_aktif"]]
    counts = pd.Series(Counter(row["kompleks"] for row in active), name="Santri")
    bar(counts.to_frame(), "Distribusi santri aktif menurut kompleks", "Santri", output, "01_distribusi_kompleks")
    main_semester = next(row["semester_id"] for row in primary["semester"] if row["status"] == "AKTIF")
    committed = Counter(row["slot_id"] for row in primary["komitmen"] if row["status_komitmen"] == "DISETUJUI"
                        and row["semester_id"] == main_semester)
    cap = {row["slot_id"]: row["kapasitas_komitmen"] for row in primary["slot_reguler"]}
    counts = pd.Series({slot: committed[slot] for slot in cap}, name="Komitmen")
    bar(counts.to_frame(), "Komitmen disetujui per slot · semester aktif", "Santri", output, "02_jumlah_komitmen")
    bar(pd.DataFrame({"Terisi": counts, "Sisa": pd.Series(cap) - counts}), "Kapasitas komitmen per slot",
        "Tempat komitmen", output, "03_utilisasi_komitmen", stacked=True)

    weekly = weekly_metrics(packs)
    bar(weekly[["kebutuhan", "kandidat", "sesudah_izin"]].rename(columns={
            "kebutuhan": "Kebutuhan", "kandidat": "Kandidat unik yang tersedia", "sesudah_izin": "Terisi sesudah izin"}),
        "Kebutuhan reguler dan kandidat yang tersedia", "Posisi atau orang", output,
        "04_kebutuhan_vs_kandidat", horizontal=True)
    history = primary["riwayat_pelaksanaan"]
    worked = [row for row in history if row["semester_id"] == main_semester
              and row["status_pelaksanaan"] in WORKED and row["status_konfirmasi_pengurus"] == "DIKONFIRMASI"]
    frequency = Counter(row["santri_pelaksana"] for row in worked if row["jenis_piket"] == "REGULER")
    load = Counter()
    for row in worked:
        load[row["santri_pelaksana"]] += row["bobot_beban_aktual"]
    for metric, title, name in (
        (frequency, "Frekuensi reguler aktual per santri", "05_frekuensi_reguler"),
        (load, "Akumulasi beban aktual per santri", "06_beban_aktual"),
    ):
        dist = pd.Series(Counter(metric[row["santri_id"]] for row in active), name="Santri").sort_index()
        bar(dist.to_frame(), title, "Santri", output, name)
    outcomes = Counter(row["status_pelaksanaan"].replace("_", " ") for row in history)
    statuses = ("SELESAI", "IZIN", "TIDAK HADIR TANPA IZIN", "DIGANTIKAN", "MENUNGGU KONFIRMASI")
    status_frame = pd.DataFrame({"Penugasan": [outcomes[status] for status in statuses]}, index=statuses)
    bar(status_frame, "Status pelaksanaan yang tercatat", "Penugasan", output, "07_status_pelaksanaan", horizontal=True)
    bar(weekly[["peserta"]].rename(columns={"peserta": "Peserta"}), "Peserta Roan tersedia per minggu",
        "Santri", output, "08_peserta_roan", horizontal=True)
    bar(weekly[["kapasitas", "roan_matching"]].rename(columns={"kapasitas": "Kapasitas aktif", "roan_matching": "Terisi"}),
        "Kapasitas aktif dan keterisian Roan per minggu", "Posisi pekerjaan", output, "09_kapasitas_roan", horizontal=True)

    cross, leaves = {}, {}
    for key, (_, tables, report) in packs.items():
        title = TITLES.get(key, key)
        residences = {row["santri_id"]: row["kompleks"] for row in tables["santri"]}
        tasks = {(row["semester_id"], row["minggu"], row["tugas_id"]): row["lokasi"]
                 for row in tables["kebutuhan_roan_mingguan"]}
        cross[title] = Counter(preference_kind(residences[row["santri_id"]],
                                             tasks[row["semester_id"], row["minggu"], row["tugas_id"]])
                               for row in latest_rows(tables["jadwal_roan"]).values())
        leaves[title] = {
            "Izin reguler": sum(row["jenis_piket"] == "REGULER" for row in tables["izin"]),
            "Izin Roan": sum(row["jenis_piket"] == "ROAN" for row in tables["izin"]),
            "Penggantian": sum(len(row["reguler"]["penggantian"]) for row in report["minggu"]),
            "Butuh pengurus": sum(len(row["reguler"]["butuh_pengurus"]) for row in report["minggu"]),
        }
    cross_frame = pd.DataFrame.from_dict(cross, orient="index").reindex(
        columns=["sendiri", "bersama", "pasangan", "lainnya"]).fillna(0)
    cross_frame.columns = ["Kompleks sendiri", "Area bersama", "Kompleks pasangan", "Kompleks lain"]
    bar(cross_frame, "Penugasan Roan menurut relasi kompleks", "Penugasan", output, "10_lintas_kompleks",
        horizontal=True, stacked=True)
    bar(pd.DataFrame.from_dict(leaves, orient="index"), "Izin dan penggantian per eksperimen", "Kasus", output,
        "11_izin_dan_penggantian", horizontal=True)


def write_summary(packs, results_dir):
    lines = [
        "# Hasil dataset PiketOpt Phase 1.1", "",
        "| Eksperimen | Kelayakan | Pemeriksaan lulus | Minggu reguler terisi | Peserta Roan per minggu |",
        "|---|---|---:|---|---|",
    ]
    for key, (_, _, report) in packs.items():
        regular = ", ".join(f"{row['reguler']['terisi_setelah_izin']}/{row['reguler']['kebutuhan']}" for row in report["minggu"])
        roan = ", ".join(str(row["roan"]["peserta"]) for row in report["minggu"])
        passed = sum(report["pemeriksaan"].values())
        lines.append(f"| [{key}]({key}/validation_report.json) | {report['status']} | {passed} | {regular} | {roan} |")
    lines.extend(["", "Urutan dimulai dari semester arsip bila ada. Skenario buntu ditandai memerlukan pengurus "
                  "dan posisi kosong dibiarkan tanpa petugas pengganti.", "", "## Jumlah baris CSV", ""])
    lines.append("| Dataset | " + " | ".join(packs) + " |")
    lines.append("|---|" + "---:|" * len(packs))
    first = next(iter(packs.values()))[2]
    for table in first["jumlah_baris"]:
        lines.append(f"| `{table}` | " + " | ".join(str(pack[2]["jumlah_baris"][table]) for pack in packs.values()) + " |")
    lines.extend(["", "## Grafik", ""])
    for chart in sorted((results_dir / "dataset_analysis").glob("*.png")):
        lines.append(f"- [{chart.stem}](dataset_analysis/{chart.name})")
    (results_dir / "dataset_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    config = load_config(args.data_dir / "config.json")
    sources = {config["paket"]: args.data_dir} if "paket" in config else {
        key: args.data_dir / key for key in config["skenario"]
    }
    packs = {}
    for key, path in sources.items():
        local = load_config(path / "config.json")
        tables = read_tables(path)
        report = validate(tables, local, key)
        if report["error"]:
            parser.exit(1, f"{key}: dataset rusak, periksa laporan validasi.\n")
        packs[key] = local, tables, report
    analyze(packs, args.results_dir / "dataset_analysis")
    write_summary(packs, args.results_dir)
    print(f"{len(packs)} paket, 11 grafik dan ringkasan tersimpan di {args.results_dir}.")


if __name__ == "__main__":
    main()
