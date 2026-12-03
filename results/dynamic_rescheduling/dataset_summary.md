# PiketOpt · dynamic_rescheduling

Semester aktif **2026-GENAP**. Riwayat arsip **584 penugasan**. Penggunaan riwayat lintas semester **aktif**.

Validasi **lulus** pada 44 pemeriksaan. Dataset direproduksi dari seed 2026.

## Dataset

| Berkas | Baris data |
|---|---:|
| `santri.csv` | 99 |
| `slot_reguler.csv` | 24 |
| `ketersediaan.csv` | 2352 |
| `keanggotaan_semester.csv` | 196 |
| `pekerjaan_roan.csv` | 44 |
| `riwayat_piket.csv` | 584 |
| `izin.csv` | 10 |
| `jadwal_referensi.csv` | 192 |
| `jadwal_roan_referensi.csv` | 392 |
| `perubahan_ketersediaan.csv` | 1 |
| `kondisi_awal.csv` | 98 |
| `config.json` | 1 objek JSON |

## Santri dan kapasitas

- Kompleks AB Atas 21, AB Bawah 20, NI 16, DS Atas 21, DS Bawah 20.
- Kelompok AB 57, DS 41.
- Ketersediaan rata-rata pagi 81.8% dan sore 63.9%.
- Reguler mengisi 48 posisi per minggu dalam 24 slot.
- Roan Akbar mengisi 98 posisi per minggu dalam 44 pekerjaan.

## Kelayakan izin

| Skenario | Izin | Feasible | Metode | Perubahan penugasan (D) |
|---|---:|---|---|---:|
| ringan | 1 | Ya | langsung | 2 |
| sedang | 3 | Ya | langsung | 4 |
| berat | 6 | Ya | langsung | 7 |

## Statistik historis

- Frekuensi reguler per santri 1–3 kali (rata-rata 1.96).
- Akumulasi bobot per santri 12–24 (rata-rata 17.76).
- 62 dari 294 penugasan Roan setelah minggu pertama mengulang kategori dalam jendela 1 minggu.
- Pada periode optimasi, 13 dari 392 penugasan Roan mengulang kategori dalam jendela 1 minggu dengan riwayat yang diaktifkan.
- Perubahan ketersediaan bertanggal 1 entri.

## Grafik

- [01_distribusi_kompleks.png](dataset_analysis/01_distribusi_kompleks.png)
- [02_distribusi_kelompok.png](dataset_analysis/02_distribusi_kelompok.png)
- [03_heatmap_ketersediaan.png](dataset_analysis/03_heatmap_ketersediaan.png)
- [04_distribusi_kapasitas_roan.png](dataset_analysis/04_distribusi_kapasitas_roan.png)
- [05_distribusi_bobot_roan.png](dataset_analysis/05_distribusi_bobot_roan.png)
- [06_distribusi_frekuensi.png](dataset_analysis/06_distribusi_frekuensi.png)
- [07_distribusi_beban.png](dataset_analysis/07_distribusi_beban.png)
- [08_pengulangan_kategori_roan.png](dataset_analysis/08_pengulangan_kategori_roan.png)

## Status Phase 2

Dataset siap sebagai masukan simulasi Phase 2. Pola mingguan diulang dalam tiap semester, kelayakan kelompok diasumsikan, dan bobot pekerjaan merupakan estimasi.

[Asumsi](../../docs/assumptions.md)
[Laporan validasi](validation_report.json)
