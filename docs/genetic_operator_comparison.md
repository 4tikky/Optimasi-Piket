# Perbandingan operator genetik Phase 4

Reguler tetap menggunakan blok slot, karena satu blok menyatakan kebutuhan petugas yang tidak boleh berubah. Roan menggunakan multiset kode tugas, karena jumlah pengulangan tiap kode harus tepat sama dengan kapasitas tugas.

## Crossover Roan

- **Prefiks Phase 3.** Ambil potongan awal dari induk A dan isi sisa menurut urutan kode induk B hingga kapasitas terpenuhi. Kapasitas terjaga, sedangkan kode tugas induk B dapat berpindah peserta.
- **Uniform sadar kapasitas.** Acak urutan indeks peserta. Pada setiap indeks, urutan penawaran dua induk dipilih dengan koin acak. Terima kode pertama yang masih punya kapasitas dan sisi layak. Isi lubang dari multiset sisa. Jika tersisa kombinasi yang melanggar kelayakan, mesin menjalankan matching sebagai perbaikan. Sebagai contoh, dua orang yang sama-sama menawar tugas X pada kapasitas satu tidak dapat memakai X bersama. Penawaran tugas lain atau kursi tersisa dipakai.
- **Crossover siklus penugasan.** Untuk posisi i yang berbeda pada kedua induk, buat sisi tugas A_i → B_i dengan label posisi i. Karena multiset tugas sama, setiap simpul memiliki arus masuk dan keluar yang sama. Ambil lintasan tertutup sampai sisi habis. Setiap lintasan berpeluang setengah untuk memakai seluruh pilihan A atau seluruh pilihan B. Contohnya, pertukaran X→Y dan Y→X mempertahankan satu kursi masing-masing. Lintasan X→Y→Z→X mempertahankan kursi ketiga tugas. Kode setiap peserta berasal dari salah satu induk tepat pada posisi yang sama. Kelayakan posisi dari induk ikut terjaga.

Ketiga operator adalah implementasi khusus kasus kapasitas. Preservasi asosiasi dinilai lewat konstruksi operator dan uji, sedangkan kemampuan mencapai skor yang lebih rendah diukur lewat development dan held-out.

## Mutasi dan inisialisasi

- Single-swap menukar dua peserta. Multi-swap memilih hingga tiga pasangan posisi yang saling lepas dan menukar setiap pasangan. Bila ada pembatasan tambahan, hasil diperbaiki lewat matching.
- Mutasi adaptif tetap menggunakan satu swap, dengan peluang dasar dinaikkan 2,5 kali sampai maksimum 1 setelah 12 generasi tanpa perbaikan terukur. Peluang kembali ke dasar ketika solusi membaik.
- Inisialisasi campuran menambahkan hingga tiga solusi Greedy dengan urutan prioritas peserta yang diacak, lalu mengisi sisanya dengan solusi acak. Matriks biaya lokal dihitung dan ukuran serta jumlah pemeriksaan pasangan dicatat terpisah dari evaluasi objektif lengkap. Hungarian tetap pembanding luar populasi.
- Mutasi berpandu fitness tidak termasuk paket ini. Semua konfigurasi utama memakai GA tanpa pencarian lokal pada keturunannya. Inisialisasi Greedy dilaporkan sebagai varian campuran.

Screening mengubah satu faktor untuk uniform, siklus, multi-swap, adaptif, dan campuran. Dua kombinasi menilai interaksi. Perbedaan operator diuji pada anggaran yang sama, tanpa mengubah bentuk objektif. Keragaman terminal dan waktu membantu membaca hasil, tetapi satu nilai keragaman belum cukup untuk membuktikan penyebab konvergensi prematur.
