# Laporan PiketOpt Phase 4

Mode **standard** selesai dengan **789 checkpoint fisik** termasuk pembanding deterministik, jangkar, dan diagnosis infeasible. Baris lintastahap dapat memakai ID yang sama ketika permintaan identik.

Cakupan baris laporan development_frozen 260 · baseline 66 · final_evaluation 86 · sensitivity 90 · robustness 54 · ablation 120 · multiweek 72.

## Audit dan protokol

Reproduksi B minggu 5 dengan konfigurasi Phase 3 dan seed 42 menghasilkan fitness reguler 0,110619, Roan terintegrasi 0,191526, dan Hungarian 0,042700. Semua skor pembanding serta ablation awal cocok dengan arsip Phase 3. Selisih biaya linear dan fitness Roan konstan hingga 8,9 × 10⁻¹⁶ pada 25 sampel acak dan solusi eksak. Enumerasi reguler berlaku pada B minggu 5, sementara mode libur D minggu 2 bergantung.

Pemilihan memakai 5 seed development. Evaluasi akhir memakai 10 seed held-out. GA dan pelaksanaan memiliki seed terpisah. Dataset dan normalisasi Phase 3 dipertahankan pada pembanding utama. Konfigurasi cold start menangani komponen tanpa informasi sesuai desain eksperimen.

## Konfigurasi yang dibekukan

| Modul | Populasi | Generasi | Crossover | Mutasi | Turnamen | Elit | Evaluasi |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reguler | 200 | 23 | 0,90 | 0,30 | 3 | 5 | 4.685 |
| Roan | 50 | 300 | 0,90 | 0,30 | 5 | 2 | 14.450 |

Reguler memakai crossover blok dan resampling slot. Roan memakai crossover cycle, mutasi adaptive, dan inisialisasi mixed. Varian campuran menambahkan kandidat Greedy dari urutan peserta yang diacak. Parameter adaptif dan hitungan pemeriksaan biaya lokal tersimpan di keluaran run.

## Benchmark held-out

| Modul | Metode | Run | Median fitness | SD | Median detik | Median evaluasi | Gap relatif median |
|---|---|---:|---:|---:|---:|---:|---:|
| regular | Referensi | 1 | 0,110619 | — | 0,0004 | 1 | 0,00% |
| regular | Greedy | 1 | 0,110619 | — | 0,0051 | 1 | 0,00% |
| regular | Eksak | 1 | 0,110619 | — | 0,0072 | 176 | 0,00% |
| regular | Acak satu kali | 10 | 0,473769 | 0,049563 | 0,0003 | 1 | 328,29% |
| regular | Pencarian acak | 10 | 0,283495 | 0,009550 | 0,7350 | 4.685 | 156,28% |
| regular | GA awal | 10 | 0,110619 | 0,000000 | 0,5132 | 4.850 | 0,00% |
| regular | GA terpilih | 10 | 0,110619 | 0,000000 | 0,5242 | 4.685 | 0,00% |
| roan | Referensi | 1 | 0,243479 | — | 0,0004 | 1 | 470,20% |
| roan | Greedy | 1 | 0,161662 | — | 0,0038 | 1 | 278,60% |
| roan | Eksak | 1 | 0,042700 | — | 0,0018 | 1 | 0,00% |
| roan | Acak satu kali | 10 | 0,346009 | 0,021643 | 0,0002 | 1 | 710,32% |
| roan | Pencarian acak | 10 | 0,233858 | 0,006518 | 2,1353 | 14.450 | 447,67% |
| roan | GA awal | 10 | 0,184965 | 0,012933 | 0,9094 | 4.850 | 333,17% |
| roan | GA terpilih | 10 | 0,049375 | 0,001561 | 3,1689 | 14.450 | 15,63% |

Satu baris deterministik berarti satu pengukuran. Runtime dapat dipengaruhi dua worker paralel. Baseline reguler menunjukkan bahwa GA dan Greedy mencapai nilai eksak pada konteks separabel. Untuk Roan, Hungarian masih unggul dalam nilai dan waktu.

[Frekuensi reguler menurut komitmen](final_evaluation/regular_frequency_by_group.csv).

## Operator dan anggaran development

| Operator Roan | Median fitness | SD antar-run | Median diversitas akhir | Median evaluasi |
|---|---:|---:|---:|---:|
| original | 0,189087 | 0,011923 | 0,92 | 4.850 |
| uniform | 0,080939 | 0,004909 | 0,76 | 4.850 |
| cycle | 0,102685 | 0,010242 | 0,58 | 4.850 |
| multi | 0,188316 | 0,013219 | 0,92 | 4.850 |
| adaptive | 0,188273 | 0,011344 | 0,94 | 4.850 |
| mixed | 0,125854 | 0,009839 | 0,92 | 4.850 |
| uniform_multi_mixed | 0,074953 | 0,003518 | 0,30 | 4.850 |
| cycle_adaptive_mixed | 0,070661 | 0,012422 | 0,34 | 4.850 |

| Generasi Roan pada populasi 50 | Median fitness | Median evaluasi | Median detik |
|---|---:|---:|---:|
| 50 | 0,080093 | 2.450 | 0,468 |
| 100 | 0,070661 | 4.850 | 0,791 |
| 200 | 0,058606 | 9.650 | 1,898 |
| 300 | 0,053535 | 14.450 | 2,859 |

Screening menilai operator pada anggaran sama. Penurunan gap akhir juga melibatkan tambahan generasi dan perubahan laju operator serta seleksi. Percobaan ini tidak mengisolasi seluruh interaksi antarfaktor.

## Sensitivitas bobot

| Profil reguler | Varians frekuensi mentah | Laju penugasan minggu berturut | Fitness rujukan |
|---|---:|---:|---:|
| balanced | 0,065476 | 23,9% | 0,110619 |
| default | 0,065476 | 23,9% | 0,110619 |
| strong_fairness | 0,065476 | 23,9% | 0,110619 |

| Profil Roan | Varians beban | SD | Pengulangan | Sendiri | Bersama | Pasangan | Lain | Prioritas | Fitness rujukan |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| default | 9,3445 | 3,0569 | 1,0% | 72,4% | 17,3% | 7,7% | 2,6% | 100,0% | 0,049375 |
| balanced | 9,4568 | 3,0752 | 1,0% | 73,5% | 17,3% | 6,6% | 2,6% | 100,0% | 0,049339 |
| workload | 9,2323 | 3,0385 | 1,0% | 70,4% | 17,3% | 9,7% | 3,1% | 100,0% | 0,051630 |
| rotation | 9,4466 | 3,0735 | 1,0% | 72,4% | 17,3% | 7,7% | 2,0% | 100,0% | 0,048396 |
| complex | 9,4670 | 3,0768 | 1,0% | 74,5% | 17,3% | 7,1% | 1,0% | 100,0% | 0,046031 |
| priority | 9,4262 | 3,0702 | 1,0% | 70,9% | 17,3% | 8,7% | 3,1% | 100,0% | 0,050967 |

Fitness rujukan membantu melihat trade-off. Kebijakan bobot tetap merupakan keputusan pemangku kepentingan.

## Robustness

| Skenario | Minggu | Run reguler layak | Run Roan layak |
|---|---:|---:|---:|
| a_cold_start | 1 | 3/3 | 3/3 |
| b_with_history | 5 | 3/3 | 3/3 |
| c_reguler_ringan | 1 | 3/3 | 3/3 |
| c_reguler_buntu | 1 | 0/3 | 3/3 |
| c_reguler_disetujui | 1 | 3/3 | 3/3 |
| c_roan_3 | 1 | 3/3 | 3/3 |
| c_roan_10 | 1 | 3/3 | 3/3 |
| d_transisi_libur | 1 | 3/3 | 3/3 |
| d_transisi_libur | 2 | 3/3 | 3/3 |

Status layak pada paket izin mengacu pada batas yang tersedia di problem Phase 4. Pada paket buntu, diagnosis posisi kosong tetap dicatat, sementara eksperimen Roan dinilai terpisah.

## Ablation integrasi

| Operator | Varian | Median fitness penuh | Varians | CV | Gini | Ulang | Prioritas |
|---|---|---:|---:|---:|---:|---:|---:|
| original_ops | A_histori | 0,260437 | 13,0996 | 0,1654 | 0,0908 | 10,2% | 0,0% |
| selected_ops | A_histori | 0,158459 | 11,3956 | 0,1542 | 0,0846 | 0,0% | 0,0% |
| original_ops | B_beban | 0,258012 | 12,7119 | 0,1629 | 0,0893 | 7,1% | 0,0% |
| selected_ops | B_beban | 0,159513 | 11,0282 | 0,1517 | 0,0830 | 0,0% | 0,0% |
| original_ops | C_beban_prioritas | 0,183509 | 12,9058 | 0,1641 | 0,0902 | 12,2% | 100,0% |
| selected_ops | C_beban_prioritas | 0,067834 | 11,2425 | 0,1532 | 0,0841 | 1,0% | 100,0% |

Semua kolom memakai evaluator penuh yang sama untuk peserta, tugas dan kondisi pelaksanaan yang sama. Lihat CSV untuk tiap realisasi, biaya kompleks, runtime, dan pelanggaran.

## Fairness lintas minggu

| Strategi | Median Gini beban akhir | Median CV beban akhir | Median CV frekuensi akhir | Median beban total akhir |
|---|---:|---:|---:|---:|
| Acak satu kali | 0,0951 | 0,1725 | 0,4630 | 3.405 |
| Greedy | 0,0893 | 0,1586 | 0,3879 | 3.405 |
| GA awal | 0,0780 | 0,1455 | 0,3859 | 3.405 |
| GA terpilih | 0,0491 | 0,0932 | 0,3899 | 3.405 |
| GA terintegrasi | 0,0465 | 0,0895 | 0,3899 | 3.405 |
| Eksak | 0,0457 | 0,0884 | 0,3899 | 3.405 |

Lintasan memakai ledger strategi yang terpisah dan peluang pelaksanaan yang dipasangkan. Pertumbuhan varians mentah dibaca bersama CV dan Gini, karena jumlah pekerjaan kumulatif juga bertambah. Strategi eksak menyelesaikan setiap minggu secara berurutan dengan sejarahnya sendiri.

## Uji statistik berpasangan

| Kontras (pertama − kedua) | Pasangan | Median selisih | Efek rank-biserial | p Holm |
|---|---:|---:|---:|---:|
| regular: tuned - original | 10 | 0,000000 | 0,000 | 1,0000 |
| roan: tuned - original | 10 | -0,135107 | -1,000 | 0,0117 |
| ablation selected_ops: C - A | 10 | -0,082830 | -1,000 | 0,0117 |
| ablation selected_ops: C - B | 10 | -0,088083 | -1,000 | 0,0117 |
| ablation original_ops: C - A | 10 | -0,071477 | -1,000 | 0,0117 |
| ablation original_ops: C - B | 10 | -0,062107 | -1,000 | 0,0117 |

Wilcoxon dan Holm bersifat eksploratif. Seed tetap memakai satu dataset sintetis dan tidak memberi sampel independen dari operasi nyata.

## Reproduksi, batasan, dan kesiapan

- Laporan tes lengkap ada di [test_report.txt](test_report.txt). Rincian audit Phase 3 tersedia di [reproduction.json](baseline/reproduction.json).
- Mode standard selesai. Mode extended delapan minggu tersedia sebagai konfigurasi, di luar eksekusi laporan ini. Sensitivitas mengubah bobot objektif sambil mempertahankan bobot pekerjaan sintetis.
- Phase 5 dapat menggunakan data kelayakan dan baseline ini untuk merancang optimasi gangguan jadwal. Kelaikan rekomendasi lapangan masih membutuhkan konfirmasi bobot pekerjaan, kebutuhan pengurus, dan data operasional.

## Visualisasi

- [01_baseline_fitness](figures/01_baseline_fitness.png)
- [02_baseline_runtime_sec](figures/02_baseline_runtime_sec.png)
- [03_operator](figures/03_operator.png)
- [04_population_size](figures/04_population_size.png)
- [05_generations](figures/05_generations.png)
- [06_laju_operator](figures/06_laju_operator.png)
- [07_heatmap_tuning](figures/07_heatmap_tuning.png)
- [08_konvergensi_per_seed](figures/08_konvergensi_per_seed.png)
- [09_konvergensi_median](figures/09_konvergensi_median.png)
- [10_fitness_held_out](figures/10_fitness_held_out.png)
- [11_relative_gap_pct_held_out](figures/11_relative_gap_pct_held_out.png)
- [12_waktu_dan_kualitas](figures/12_waktu_dan_kualitas.png)
- [13_sensitivitas_bobot](figures/13_sensitivitas_bobot.png)
- [14_ablation_fitness](figures/14_ablation_fitness.png)
- [15_ablation_participant_variance](figures/15_ablation_participant_variance.png)
- [16_ablation_R_normalized](figures/16_ablation_R_normalized.png)
- [17_distribusi_kompleks](figures/17_distribusi_kompleks.png)
- [18_ablation_priority_fulfillment](figures/18_ablation_priority_fulfillment.png)
- [19_multiweek](figures/19_multiweek.png)
- [20_multiweek](figures/20_multiweek.png)
- [21_robustness](figures/21_robustness.png)
