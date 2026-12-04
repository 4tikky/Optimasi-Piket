# Hasil dataset PiketOpt Phase 1.1

| Eksperimen | Kelayakan | Pemeriksaan lulus | Minggu reguler terisi | Peserta Roan per minggu |
|---|---|---:|---|---|
| [a_cold_start](a_cold_start/validation_report.json) | LAYAK | 35 | 48/48, 48/48 | 98, 98 |
| [b_with_history](b_with_history/validation_report.json) | LAYAK | 71 | 48/48, 48/48, 48/48, 48/48, 46/46 | 98, 98, 98, 98, 98 |
| [c_reguler_ringan](c_reguler_ringan/validation_report.json) | LAYAK | 23 | 48/48 | 98 |
| [c_reguler_buntu](c_reguler_buntu/validation_report.json) | TIDAK_LAYAK | 23 | 47/48 | 98 |
| [c_reguler_disetujui](c_reguler_disetujui/validation_report.json) | LAYAK | 23 | 48/48 | 98 |
| [c_roan_3](c_roan_3/validation_report.json) | LAYAK | 23 | 48/48 | 95 |
| [c_roan_10](c_roan_10/validation_report.json) | LAYAK | 23 | 48/48 | 88 |
| [d_transisi_libur](d_transisi_libur/validation_report.json) | LAYAK | 59 | 48/48, 48/48, 48/48, 8/8 | 98, 98, 98, 88 |

Urutan dimulai dari semester arsip bila ada. Skenario buntu ditandai memerlukan pengurus dan posisi kosong dibiarkan tanpa petugas pengganti.

## Jumlah baris CSV

| Dataset | a_cold_start | b_with_history | c_reguler_ringan | c_reguler_buntu | c_reguler_disetujui | c_roan_3 | c_roan_10 | d_transisi_libur |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `santri.csv` | 98 | 98 | 98 | 98 | 98 | 98 | 98 | 99 |
| `semester.csv` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 2 |
| `keanggotaan_semester.csv` | 98 | 98 | 98 | 98 | 98 | 98 | 98 | 196 |
| `slot_reguler.csv` | 24 | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `komitmen.csv` | 109 | 109 | 109 | 109 | 109 | 109 | 109 | 224 |
| `kebutuhan_reguler_mingguan.csv` | 48 | 120 | 24 | 24 | 24 | 24 | 24 | 96 |
| `ketersediaan_mingguan.csv` | 4704 | 11760 | 2352 | 2352 | 2352 | 2352 | 2352 | 9408 |
| `pekerjaan_roan.csv` | 44 | 44 | 44 | 44 | 44 | 44 | 44 | 44 |
| `peserta_roan.csv` | 196 | 490 | 98 | 98 | 98 | 98 | 98 | 392 |
| `kebutuhan_roan_mingguan.csv` | 88 | 220 | 44 | 44 | 44 | 45 | 45 | 177 |
| `penggabungan_tugas_roan.csv` | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 2 |
| `jadwal_reguler.csv` | 96 | 239 | 49 | 50 | 51 | 48 | 48 | 152 |
| `jadwal_roan.csv` | 196 | 490 | 98 | 98 | 98 | 95 | 88 | 382 |
| `riwayat_pelaksanaan.csv` | 0 | 584 | 2 | 4 | 4 | 0 | 0 | 292 |
| `izin.csv` | 0 | 2 | 1 | 3 | 3 | 3 | 10 | 0 |
| `persetujuan_pengganti.csv` | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `kondisi_awal.csv` | 196 | 490 | 98 | 98 | 98 | 98 | 98 | 392 |

## Grafik

- [01_distribusi_kompleks](dataset_analysis/01_distribusi_kompleks.png)
- [02_jumlah_komitmen](dataset_analysis/02_jumlah_komitmen.png)
- [03_utilisasi_komitmen](dataset_analysis/03_utilisasi_komitmen.png)
- [04_kebutuhan_vs_kandidat](dataset_analysis/04_kebutuhan_vs_kandidat.png)
- [05_frekuensi_reguler](dataset_analysis/05_frekuensi_reguler.png)
- [06_beban_aktual](dataset_analysis/06_beban_aktual.png)
- [07_status_pelaksanaan](dataset_analysis/07_status_pelaksanaan.png)
- [08_peserta_roan](dataset_analysis/08_peserta_roan.png)
- [09_kapasitas_roan](dataset_analysis/09_kapasitas_roan.png)
- [10_lintas_kompleks](dataset_analysis/10_lintas_kompleks.png)
- [11_izin_dan_penggantian](dataset_analysis/11_izin_dan_penggantian.png)
