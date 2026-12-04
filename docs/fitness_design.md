# Desain fitness dan normalisasi

Nilai fitness adalah penalti yang diminimalkan langsung. Nilai lebih rendah berlaku pada fungsi yang sama dan dalam konteks yang sama.

## Reguler

Kelompok g berisi anggota komitmen slot yang sama, termasuk anggota yang belum berkesempatan bertugas atau frekuensinya nol. Santri tanpa komitmen dikelompokkan terpisah menurut kelompok regulernya. Var_g menghitung varians **populasi** proyeksi f_i di kelompok g.

- F mentah = Σ_g n_g Var_g / N. Kelompok berbobot jumlah anggota, sehingga setiap anggota memiliki bobot sama.
- Batas F = Σ_g n_g (max_{i∈g}(h_i + q_i) − min_{i∈g} h_i)² / (4N). q_i adalah banyak waktu berbeda pada posisi yang menjadi peluang i berdasarkan input tetap. Ini memakai batas varians rentang kuadrat dibagi empat. F ternormalisasi = F mentah / batas F.
- G mentah menghitung posisi yang diisi santri dengan tugas reguler selesai pada minggu sebelumnya. G ternormalisasi membagi hitungan itu dengan jumlah semua posisi.
- E mentah = Σ_i max(0, tugas_reguler_minggu_ini_i − 1). E ternormalisasi membagi hitungan itu dengan jumlah posisi. Bobot E nol bila peluang penugasan kedua tidak ada.
- Fitness = 0,8 F_norm + 0,2 G_norm + w_E E_norm, dengan w_E awal 0,1 jika aktif. Komponen dengan penyebut nol bernilai nol.

Peluang q ikut membatasi normalisasi dan dilaporkan pada statistik kelompok. Proyeksi tetap menggunakan jumlah tugas aktual. Ukuran pemerataan per kesempatan belum menjadi objektif. Contoh h = [0, 2, 1] dan satu tugas jatuh ke anggota pertama. f = [1, 2, 1], varians = 2/9. Bila semua memiliki satu peluang, batas varian 9/4 dan F_norm = 8/81. Bila petugas belum bertugas minggu lalu, G = 0.

Bentuk 0,8 F + 0,2 G kompatibel dengan tujuan pilot pada slot normal. Notebook dan detail normalisasi pilot tidak tersedia. Kami menetapkan pembobotan kelompok serta batas ini secara eksplisit untuk regresi fase sekarang. Angka pilot historis tidak dijadikan target tes.

## Roan

- B mentah = Var_pop(z_i) di antara peserta. Batasnya (max_i b_i − min_i b_i + max_t v_t − min_t v_t)²/4. B_norm membagi dengan batas ini.
- R mentah menghitung peserta yang memperoleh kategori Roan terakhir mereka dalam semester aktif. Penyebutnya jumlah peserta dengan kategori sebelumnya. Peserta tanpa kategori menjadi kesempatan nol. Kategori paket diambil persis dari katalog mingguan.
- C mentah menjumlah biaya pasangan. Penyebutnya |J| × biaya maksimum yang dikonfigurasi. Laporan juga memisahkan jumlah penempatan sendiri, bersama, pasangan, dan lainnya.
- K mentah menghitung prioritas yang tidak memperoleh tugas Ndalem. Penyebutnya peserta prioritas yang mempunyai setidaknya satu sisi layak ke tugas Ndalem aktif. Prioritas berasal dari ketidakhadiran reguler tanpa izin yang terkonfirmasi minggu ini.
- Bobot awal B=0,40, R=0,25, C=0,25, K=0,10. R dan K yang tidak memiliki kesempatan dinonaktifkan. Bobot aktif dibagi jumlah bobot aktif. Contoh tanpa R dan K menggunakan B=0,40/0,65 dan C=0,25/0,65. Komponen dengan penyebut nol bernilai nol.

Contoh beban sebelum Roan [1, 2, 3] dan bobot tugas [1, 1, 3] menghasilkan [2, 3, 6], varians 26/9, rentang batas 4, dan B_norm = 13/18. Jika dua peserta dengan kategori terakhir mengulang kategorinya, R_norm = 1. Jika biaya total 4 dan biaya maksimum 3, C_norm = 4/9. Satu prioritas yang gagal ditangani menghasilkan K_norm = 1 bila penyebutnya satu.

Metrik beban seluruh santri aktif memakai peserta dan nonpeserta. Metrik itu dilaporkan terpisah dari objektif peserta. Pada ablation, ketiga kromosom dievaluasi ulang memakai konteks penuh dengan penyebut dan bobot identik.
