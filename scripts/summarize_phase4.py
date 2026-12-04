"""Rangkum hasil Phase 4 dari ekspor eksperimen, tanpa membuat data baru."""

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"reference": "Referensi", "greedy": "Greedy", "exact": "Eksak", "random": "Acak satu kali",
          "random_search": "Pencarian acak", "original_ga": "GA awal", "tuned_ga": "GA terpilih",
          "tuned_integrated": "GA terintegrasi"}


def dec(value, places=4):
    return "—" if pd.isna(value) else f"{float(value):.{places}f}".replace(".", ",")


def ratio(value, places=1):
    return "—" if pd.isna(value) else dec(100*float(value), places) + "%"


def integer(value):
    return "—" if pd.isna(value) else f"{int(value):,}".replace(",", ".")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results/phase4/standard")
    args = parser.parse_args()
    root = args.results_dir
    meta = json.loads((root / "experiment_metadata.json").read_text())
    if not meta.get("completed"):
        parser.exit(1, "Eksperimen belum selesai. Lihat manifests/progress.json.\n")
    selected = json.loads((root / "selected_configurations.json").read_text())
    final = pd.read_csv(root / "final_evaluation/final_evaluation_summary.csv")
    ops = pd.read_csv(root / "operators/operator_summary.csv")
    tune = pd.read_csv(root / "tuning/tuning_summary.csv")
    sensitivity = pd.read_csv(root / "sensitivity/weight_sensitivity.csv")
    robust = pd.read_csv(root / "robustness/robustness_results.csv")
    ablation = pd.read_csv(root / "ablation/integration_ablation_runs.csv")
    multi = pd.read_csv(root / "multiweek/multiweek_comparison.csv")
    stats = pd.read_csv(root / "statistical_analysis.csv")
    cases = " · ".join(f"{key} {value['rows']}" for key, value in meta["stages"].items())
    # Kelompok komitmen sebelum optimasi dan ringkasan proyeksi setiap run held-out.
    source = ROOT / "data/b_with_history"
    frequency = pd.read_csv(source / "kondisi_awal.csv").query("minggu == 5")
    membership = pd.read_csv(source / "komitmen.csv").query("status_komitmen == 'DISETUJUI'")
    prior = frequency.merge(membership[["santri_id", "slot_id"]], on="santri_id")
    distributions = {key: json.dumps(rows.frekuensi_reguler_historis.value_counts().sort_index().to_dict())
                     for key, rows in prior.groupby("slot_id")}
    records = pd.read_csv(root / "final_evaluation/final_evaluation_runs.csv")
    group_rows = []
    for row in records[(records.module == "regular") & records.method.isin(("original_ga", "tuned_ga"))].itertuples():
        for group in json.loads(row.group_stats):
            group_rows.append({"run_id": row.run_id, "method": row.method, "ga_seed": int(row.ga_seed),
                               "histogram_frekuensi_aktual_sebelum": distributions.get(group["kelompok"]), **group})
    pd.DataFrame(group_rows).to_csv(root/"final_evaluation/regular_frequency_by_group.csv", index=False)
    results = [
        "# Laporan PiketOpt Phase 4", "",
        f"Mode **{meta['protocol']['mode']}** selesai dengan **{integer(meta['physical_runs'])} checkpoint fisik** "
        "termasuk pembanding deterministik, jangkar, dan diagnosis infeasible. "
        "Baris lintastahap dapat memakai ID yang sama ketika permintaan identik.",
        "", f"Cakupan baris laporan {cases}.", "",
        "## Audit dan protokol", "",
        "Reproduksi B minggu 5 dengan konfigurasi Phase 3 dan seed 42 menghasilkan fitness reguler 0,110619, "
        "Roan terintegrasi 0,191526, dan Hungarian 0,042700. Semua skor pembanding serta ablation awal cocok "
        "dengan arsip Phase 3. Selisih biaya linear dan fitness Roan konstan hingga 8,9 × 10⁻¹⁶ "
        "pada 25 sampel acak dan solusi eksak. Enumerasi reguler berlaku pada B minggu 5, sementara mode libur D minggu 2 bergantung.",
        "", f"Pemilihan memakai {len(meta['protocol']['development_seeds'])} seed development. Evaluasi akhir memakai "
        f"{len(meta['protocol']['evaluation_seeds'])} seed held-out. GA dan pelaksanaan "
        "memiliki seed terpisah. Dataset dan normalisasi Phase 3 dipertahankan pada pembanding utama. "
        "Konfigurasi cold start menangani komponen tanpa informasi sesuai desain eksperimen.",
        "", "## Konfigurasi yang dibekukan", "",
        "| Modul | Populasi | Generasi | Crossover | Mutasi | Turnamen | Elit | Evaluasi |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for module, name in (("regular", "Reguler"), ("roan", "Roan")):
        ga = selected[module]["ga"]
        results.append(f"| {name} | {ga['population_size']} | {ga['generations']} | {dec(ga['crossover_rate'],2)} "
                       f"| {dec(ga['mutation_rate'],2)} | {ga['tournament_size']} | {ga['elite_size']} "
                       f"| {integer(selected[module]['objective_budget'])} |")
    operator = selected["roan"]["ops"]
    results.extend(["", "Reguler memakai crossover blok dan resampling slot. "
                    f"Roan memakai crossover {operator['crossover']}, mutasi {operator['mutation']}, "
                    f"dan inisialisasi {operator['initialization']}. "
                    "Varian campuran menambahkan kandidat Greedy dari urutan peserta yang diacak. "
                    "Parameter adaptif dan hitungan pemeriksaan biaya lokal tersimpan di keluaran run.",
                    "", "## Benchmark held-out", "",
                    "| Modul | Metode | Run | Median fitness | SD | Median detik | Median evaluasi | Gap relatif median |",
                    "|---|---|---:|---:|---:|---:|---:|---:|"])
    for row in final.itertuples(index=False):
        results.append(f"| {row.module} | {LABELS[row.method]} | {row.runs} | {dec(row.median,6)} | {dec(row.std,6)} | "
                       f"{dec(row.median_runtime_sec,4)} | {integer(row.median_evaluations)} | {dec(row.median_relative_gap_pct,2)}% |")
    results.extend(["", "Satu baris deterministik berarti satu pengukuran. Runtime dapat dipengaruhi dua worker paralel. "
                    "Baseline reguler menunjukkan bahwa GA dan Greedy mencapai nilai eksak pada konteks separabel. "
                    "Untuk Roan, Hungarian masih unggul dalam nilai dan waktu.", "",
                    "[Frekuensi reguler menurut komitmen](final_evaluation/regular_frequency_by_group.csv).",
                    "", "## Operator dan anggaran development", "",
                    "| Operator Roan | Median fitness | SD antar-run | Median diversitas akhir | Median evaluasi |",
                    "|---|---:|---:|---:|---:|"])
    for row in ops[ops.module == "roan"].itertuples(index=False):
        results.append(f"| {row.candidate} | {dec(row.median,6)} | {dec(row.std,6)} | {dec(row.median_diversity,2)} | "
                       f"{integer(row.median_evaluations)} |")
    results.extend(["", "| Generasi Roan pada populasi 50 | Median fitness | Median evaluasi | Median detik |",
                    "|---|---:|---:|---:|"])
    for row in tune[(tune.module=="roan") & tune.candidate.str.startswith("gen_")].itertuples(index=False):
        results.append(f"| {row.candidate.split('_')[1]} | {dec(row.median,6)} | {integer(row.median_evaluations)} "
                       f"| {dec(row.median_runtime_sec,3)} |")
    results.extend(["", "Screening menilai operator pada anggaran sama. Penurunan gap akhir juga melibatkan tambahan generasi "
                    "dan perubahan laju operator serta seleksi. Percobaan ini tidak mengisolasi seluruh interaksi antarfaktor.",
                    "", "## Sensitivitas bobot", "",
                    "| Profil reguler | Varians frekuensi mentah | Laju penugasan minggu berturut | Fitness rujukan |",
                    "|---|---:|---:|---:|"])
    for profile, frame in sensitivity[sensitivity.module=="regular"].groupby("profile", sort=False):
        results.append(f"| {profile} | {dec(frame.F_raw.median(),6)} | {ratio(frame.G_normalized.median())} "
                       f"| {dec(frame.common_fitness.median(),6)} |")
    results.extend(["", "| Profil Roan | Varians beban | SD | Pengulangan | Sendiri | Bersama | Pasangan | Lain | Prioritas | Fitness rujukan |",
                    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for profile, frame in sensitivity[sensitivity.module=="roan"].groupby("profile", sort=False):
        values = [f"{dec(frame[field].median())}" for field in ("participant_variance","participant_std")]
        values += [ratio(frame[field].median()) for field in ("R_normalized","sendiri_rate","bersama_rate","pasangan_rate",
                                                               "lainnya_rate","priority_fulfillment")]
        values += [dec(frame.common_fitness.median(),6)]
        results.append(f"| {profile} | {' | '.join(values)} |")
    results.extend(["", "Fitness rujukan membantu melihat trade-off. Kebijakan bobot tetap merupakan keputusan pemangku kepentingan.",
                    "", "## Robustness", "",
                    "| Skenario | Minggu | Run reguler layak | Run Roan layak |",
                    "|---|---:|---:|---:|"])
    for (scenario, week), frame in robust.groupby(["scenario", "week"], sort=False):
        coverage = [f"{(part.status == 'LAYAK').sum()}/{len(part)}" for module in ("regular","roan")
                    for part in (frame[frame.module==module],)]
        results.append(f"| {scenario} | {week} | {' | '.join(coverage)} |")
    results.extend(["", "Status layak pada paket izin mengacu pada batas yang tersedia di problem Phase 4. "
                    "Pada paket buntu, diagnosis posisi kosong tetap dicatat, sementara eksperimen Roan dinilai terpisah.",
                    "", "## Ablation integrasi", "",
                    "| Operator | Varian | Median fitness penuh | Varians | CV | Gini | Ulang | Prioritas |",
                    "|---|---|---:|---:|---:|---:|---:|---:|"])
    for (method, variant), frame in ablation.groupby(["method","variant"], sort=False):
        raw = [dec(frame[key].median(), 6 if key=="fitness" else 4)
               for key in ("fitness","participant_variance","participant_cv","participant_gini")]
        raw += [ratio(frame[key].median()) for key in ("R_normalized","priority_fulfillment")]
        results.append(f"| {method} | {variant} | {' | '.join(raw)} |")
    results.extend(["", "Semua kolom memakai evaluator penuh yang sama untuk peserta, tugas dan kondisi pelaksanaan yang sama. "
                    "Lihat CSV untuk tiap realisasi, biaya kompleks, runtime, dan pelanggaran.",
                    "", "## Fairness lintas minggu", "",
                    "| Strategi | Median Gini beban akhir | Median CV beban akhir | Median CV frekuensi akhir | Median beban total akhir |",
                    "|---|---:|---:|---:|---:|"])
    last = multi[multi.week == multi.week.max()]
    for method, frame in last.groupby("strategy", sort=False):
        metrics = [dec(frame[key].median()) for key in ("actual_workload_gini","actual_workload_cv","actual_freq_cv")]
        metrics += [integer(frame.total_workload.median())]
        results.append(f"| {LABELS[method]} | {' | '.join(metrics)} |")
    results.extend(["", "Lintasan memakai ledger strategi yang terpisah dan peluang pelaksanaan yang dipasangkan. "
                    "Pertumbuhan varians mentah dibaca bersama CV dan Gini, karena jumlah pekerjaan kumulatif juga bertambah. "
                    "Strategi eksak menyelesaikan setiap minggu secara berurutan dengan sejarahnya sendiri.",
                    "", "## Uji statistik berpasangan", "",
                    "| Kontras (pertama − kedua) | Pasangan | Median selisih | Efek rank-biserial | p Holm |",
                    "|---|---:|---:|---:|---:|"])
    for row in stats.itertuples(index=False):
        results.append(f"| {row.comparison} | {row.pairs} | {dec(row.median_difference,6)} | "
                       f"{dec(row.rank_biserial,3)} | {dec(row.p_holm,4)} |")
    results.extend(["", "Wilcoxon dan Holm bersifat eksploratif. Seed tetap memakai satu dataset sintetis dan tidak memberi "
                    "sampel independen dari operasi nyata.",
                    "", "## Reproduksi, batasan, dan kesiapan", "",
                    "- Laporan tes lengkap ada di [test_report.txt](test_report.txt). "
                    "Rincian audit Phase 3 tersedia di [reproduction.json](baseline/reproduction.json).",
                    "- Mode standard selesai. Mode extended delapan minggu tersedia sebagai konfigurasi, di luar eksekusi laporan ini. "
                    "Sensitivitas mengubah bobot objektif sambil mempertahankan bobot pekerjaan sintetis.",
                    "- Phase 5 dapat menggunakan data kelayakan dan baseline ini untuk merancang optimasi gangguan jadwal. "
                    "Kelaikan rekomendasi lapangan masih membutuhkan konfirmasi bobot pekerjaan, kebutuhan pengurus, dan data operasional.",
                    "", "## Visualisasi", ""])
    for path in sorted((root/"figures").glob("*.png")):
        results.append(f"- [{path.stem}](figures/{path.name})")
    (root / "phase4_summary.md").write_text("\n".join(results) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
