# Operator genetik

Loop bersama menjalankan 100 generasi setelah populasi awal, dengan populasi 50, turnamen 3, elit 2, peluang crossover 0,8, peluang mutasi 0,2, dan seed 42. Peluang operator berlaku per keturunan. Early stopping bersifat opsional dan nonaktif pada eksperimen default.

- **Inisialisasi reguler.** Ambil pekerja berbeda dari kumpulan kandidat per blok. Kasus dengan benturan lintas blok menggunakan pencocokan. Prapemeriksaan membuktikan ada atau tidaknya penugasan penuh.
- **Crossover reguler.** Untuk setiap blok, salin semua posisi dari salah satu induk dengan peluang setengah. Mutasi memilih satu blok yang bisa diganti dan mengambil sampel ulang seluruh blok.
- **Inisialisasi Roan.** Susun multiset kode tugas sesuai kapasitas dan acak. Jika ada kelayakan tambahan, gunakan matching peserta ke kursi yang diizinkan.
- **Crossover Roan.** Potong kromosom dan salin prefiks induk A. Isi sisa sesuai urutan tugas di induk B sampai kapasitas setiap kode terpenuhi. Multiset kode terjaga, sedangkan hubungan peserta–tugas pada induk B dapat berubah. Mutasi menukar dua posisi peserta dan mempertahankan multiset.
- **Seleksi dan perbaikan.** Turnamen memilih kandidat layak sebelum membandingkan penalti. Jika keturunan melanggar batas lintas blok atau kelayakan Roan, matching mencoba membentuk solusi lengkap sambil mendahulukan gen keturunan. Batas ini juga diperiksa setelah operator. Elit disalin sebagai tuple tak dapat diubah.

Log generasi berisi fitness terbaik sejauh ini, terbaik generasi, rata-rata dan terburuk di antara solusi layak, tingkat kelayakan, dan keragaman. Keragaman membagi jumlah kromosom layak unik secara semantik dengan ukuran populasi. Statistik fitness menggunakan minimasinya. Hitungan evaluasi menghitung panggilan evaluasi untuk kandidat layak dan mengecualikan elit yang skornya diwariskan. Default memberi 4.850 evaluasi bila semua inisialisasi dan keturunan layak.
