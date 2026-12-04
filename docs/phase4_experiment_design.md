# Desain eksperimen Phase 4

Penelitian ini menggunakan GA sebagai metode evolusioner untuk mata kuliah, lalu membandingkannya dengan metode sederhana dan eksak. Eksperimen menguji kelayakan, kualitas solusi, pengaruh operator dan anggaran, integrasi pelaksanaan, pemerataan lintas minggu, serta robustness. Phase 1.1 dan Phase 2–3 tetap dapat dijalankan dari README.

## Memulai dan melanjutkan

```bash
python -m pip install -r requirements.txt
python scripts/run_phase4.py --mode quick
python scripts/run_phase4.py --mode standard
python scripts/plot_phase4.py
python -m pytest
```

Quick memakai dua seed di setiap split, screening singkat dan artefak terpisah. Standard memakai lima seed development dan sepuluh seed held-out. Extended menambah seed, kombinasi kandidat, dan horizon delapan minggu. Konfigurasi berada di `configs/`. Gunakan `--config` dan `--output` untuk versi eksperimen terpisah.

Satu direktori keluaran memiliki manifest protokol dan fingerprint sumber serta CSV. Perintah yang sama melanjutkan percobaan melalui checkpoint atomik gzip per pencarian. Satu permintaan identik di beberapa tahap memakai satu checkpoint dan ID run yang sama. Skrip menolak pemakaian direktori untuk fingerprint atau protokol berbeda. File `manifests/progress.json` menunjuk tahap yang selesai. Jalankan satu koordinator per direktori keluaran. Standard memakai dua worker lokal. Runtime adalah wall time pada worker sehingga dapat dipengaruhi beban paralel.

## Pemisahan data

- Development memakai 11, 22, 33, 44 dan 55. Daftar skor di split ini menjadi satu-satunya sumber seleksi operator dan parameter.
- Held-out memakai 101, 202, 303, 404, 505, 606, 707, 808, 909 dan 1010. Konfigurasi dipilih dan disimpan sebelum skor held-out dihitung. Sensitivitas bobot menggunakan seed tersebut setelah konfigurasi beku sebagai analisis tambahan.
- Baseline dan tuning utama memakai `b_with_history`, minggu 5. GA reguler Phase 3 dengan seed 42 memberi jadwal jangkar untuk simulasi pelaksanaan. Seed pelaksanaan 2026 membentuk konteks Roan penuh yang sama bagi semua pembanding utama.
- Rapid screening dan ablation operator memakai 4.850 evaluasi pada standard. Perbandingan akhir melaporkan anggaran asli dan terpilih masing-masing. Random Feasible adalah satu undian, sedangkan Random Search memakai anggaran GA terpilih. Referensi, Greedy, dan eksak dijalankan sekali per konteks utama. Median baselines deterministik menampilkan satu observasi.
- Eksperimen robustness menjalankan A, B, tiga kondisi reguler C, dua kondisi Roan C, dan dua minggu D. Seed held-out 101, 202, dan 303 dipakai untuk konteks tambahan. Kasus buntu dicatat sebagai tidak layak sebelum pencarian reguler. Roan pada kasus tersebut dinilai secara terpisah berdasarkan input yang tersedia. Baseline eksak reguler ditiadakan bila slot bergantung.
- Pada Cold Start, G tidak memiliki informasi historis. Eksperimen robustness memakai bobot F=1, G=0 pada mode reguler normal. Roan menonaktifkan R dan K sesuai peluang efektifnya, seperti Phase 3. F dapat menjadi konstan ketika semua riwayat nol, permintaan tiap slot tetap, dan petugas dipilih dari kelompok independen.

## Ablation dan multiweek

Ablation mencocokkan peserta, daftar tugas, kapasitas, seed GA, anggaran, dan realisasi pelaksanaan. Faktor integrasi terdiri dari histori saja, tambahan beban selesai, serta tambahan prioritas dari ketidakhadiran. Semua hasil dinilai ulang pada fungsi penuh yang sama. Operator awal dan operator terpilih dibandingkan pada anggaran dan parameter GA fase screening yang sama. Standard memakai dua realisasi pelaksanaan (2026 dan 2041).

Eksperimen multiweek menjalankan enam strategi dengan ledger terpisah untuk setiap strategi dan replikasi. Minggu tambahan berasal dari generator lama di memori, dengan komitmen yang sama. Semua strategi menghadapi slot, permintaan, pola hadir, dan roster yang sama. Seed pelaksanaan dipasangkan pada posisi jadwal stabil. Posisi yang sama menerima dua izin dan tiga ketidakhadiran tanpa izin per minggu, walaupun petugas di posisi tersebut dapat berbeda dari strategi ke strategi. Simulasi Roan menandai pekerjaan selesai. Tuned GA memakai histori untuk Roan, sedangkan Tuned Integrated menambahkan pelaksanaan minggu ini dan prioritas. Random, Greedy, GA awal, dan eksak memakai konteks Roan penuh masing-masing ledger. Eksak digunakan per minggu sesuai asumsi dan menghasilkan sebuah strategi sekuensial.

[Laporan eksperimen](../results/phase4/standard/phase4_summary.md)
