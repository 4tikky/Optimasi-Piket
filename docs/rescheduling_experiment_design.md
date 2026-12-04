# Desain eksperimen Phase 5

```bash
python -m pip install -r requirements.txt
python scripts/run_phase5.py --output results/phase5-v2
python scripts/plot_phase5.py --results-dir results/phase5-v2
python -m pytest
```

Gunakan --seeds untuk memilih deret unik. Run terkirim memakai seed 101, 202, 303, 404, 505, 606, 707, 808, 909 dan 1010. Pembanding deterministik dilaksanakan sekali per konteks. Reguler memakai konfigurasi Phase 4 dengan populasi 200, 23 generasi, mutasi 0,30, crossover 0,90, turnamen 3 dan elit 5. Roan memakai 50, 300, 0,30, 0,90, 5, dan 2. Cakupan analitis yang lebih luas diberi label tersendiri. Runtime solver mencakup inisialisasi dan repair. Pembentukan konteks, daftar kandidat dan ekspor berada di luar timer. Di Roan, penyusunan problem feasibility bersama dilakukan sebelum timer metode. Evaluasi menghitung panggilan evaluator saat pencarian dan evaluasi skor akhir.

| Kasus | Fixture dan uji |
|---|---|
| S1 | Izin tunggal di c_reguler_ringan. |
| S2 | Dua izin awal di c_reguler_buntu, keduanya punya cadangan. |
| S3 | Calon slot terakhir c_reguler_buntu dipangkas pada salinan ketersediaan. |
| S4 | Seluruh izin c_reguler_buntu, calon luar tersedia tanpa persetujuan. |
| S5 | c_reguler_disetujui dengan replay persetujuan khusus posisi. |
| S6/S6B | Dua izin satu slot, satu calon sekomitmen dan calon luar yang hanya diizinkan di posisi pertama. Greedy memilih calon sekomitmen dulu sehingga posisi kedua buntu. S6B menambah izin perubahan satu posisi lain. |
| S7/S7B | Izin H-1 pukul 16:00:01. S7 menunggu keputusan. S7B memiliki keputusan penanganan eksplisit. |
| S8 | Izin pada posisi selesai ditolak. |
| S9/S10 | Izin Roan pra-publikasi dari fixture tiga/sepuluh izin, diterapkan ke roster awal 98. |
| S11/S12 | Izin Roan pascapublikasi dan merge. S12 sengaja menambahkan satu kursi. |
| S13 | Pengganti terkonfirmasi untuk kasus izin sah dan ketidakhadiran tanpa izin. |
| S14 | D minggu libur. Semester aktif tidak mengambil frekuensi dari arsip. |
| S15 | B minggu 5. GA terpilih membuat jadwal reguler awal. Setelah satu penggantian dan satu mangkir lain, Roan memakai kredit aktual. Tiga peserta Roan lalu izin dan pengurus menetapkan katalog baru. |
| SB | B minggu 5 dengan izin tambahan untuk diagnostik fairness saat histori ada. |

Dataset Phase 1.1 dan hasil Phase 4 dipertahankan. Hasil eksperimen berada di results/phase5. Posisi tanpa solusi penuh masuk laporan unresolved. Coverage pada CSV kosong ketika solver tidak menghasilkan jadwal penuh. Fixture menguji perilaku pada kondisi sintetis dan belum mengukur performa lapangan.
