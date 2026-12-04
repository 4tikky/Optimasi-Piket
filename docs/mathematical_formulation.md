# Formulasi matematis Phase 2

PiketOpt menyelesaikan dua masalah untuk satu minggu pada satu semester aktif. Pilihan komitmen, daftar peserta, kebutuhan petugas, dan persetujuan pengurus masuk sebagai parameter.

## GA A · Reguler

- I adalah roster aktif. S adalah slot aktif Senin–Sabtu. Setiap slot s memiliki permintaan d_s dan posisi p = 1,…,d_s.
- x_{isp} bernilai 1 jika santri i mengisi posisi (s,p). Setiap posisi wajib memiliki satu petugas. Santri aktif harus hadir, tersedia, memenuhi kelompok, dan terikat komitmen pada slotnya. Pengecualian libur harus dikonfigurasi dan disetujui. Pengecualian lintas slot biasa dibatasi ke posisi dan santri pada keputusan yang dicatat.
- Untuk setiap santri, jumlah x pada posisi yang bertumpuk tanggal dan jam maksimal satu. Ini juga mencegah petugas ganda di satu slot. Slot nonaktif tidak mempunyai posisi. Penugasan beberapa kali pada jam berbeda masih mungkin pada mode yang mengizinkan lintas slot.
- h_i menghitung tugas reguler terkonfirmasi sebelum minggu ini. r_i bernilai 1 jika santri benar-benar bertugas reguler pada minggu tepat sebelumnya. Proyeksi frekuensi adalah f_i = h_i + Σ_{s,p} x_{isp}.
- Objektif default meminimalkan 0,8 F + 0,2 G. Jika calon dapat bekerja di beberapa waktu, penalti E berbobot awal 0,1 juga aktif. D disimpan untuk pekerjaan Phase 5. Pada paket dengan keputusan izin terbit, posisi yang dipertahankan atau telah disetujui dibekukan sebagai masukan.

## GA B · Roan

- J adalah peserta tersedia pada hari Minggu. T adalah paket tugas aktif. Paket t mempunyai kapasitas c_t, bobot per petugas v_t, kategori dan lokasi.
- y_{it} bernilai 1 jika peserta i memperoleh paket t. Untuk setiap peserta, Σ_t y_{it}=1. Untuk setiap paket, Σ_i y_{it}=c_t. Total kapasitas sama dengan |J|. Kelayakan tambahan dapat dikonfigurasi menurut kompleks untuk setiap ID tugas. Area DN dan Ndalem terbuka secara default.
- b_i menjumlah beban historis terkonfirmasi dan beban reguler terkonfirmasi minggu ini. Beban proyeksi setelah Roan adalah z_i = b_i + Σ_t v_t y_{it}.
- Objektif meminimalkan kombinasi B untuk ketimpangan z, R untuk pengulangan kategori, C untuk biaya preferensi kompleks, dan K untuk prioritas Ndalem yang belum dipenuhi. Penugasan baru menjadi beban aktual setelah dikonfirmasi.

## Pencocokan dan pembanding eksak

Reguler memakai graph posisi → santri dan batas satu posisi per waktu. Baseline eksak per slot hanya digunakan ketika setiap santri yang dapat dijadwalkan terikat ke satu slot komitmennya. Dalam kasus ini kelompok F terpisah, G dapat dijumlahkan per posisi, dan E nol. Enumerasi kombinasi pada setiap blok memberikan minimum global untuk formulasi ini. Kandidat lintas slot atau libur yang menggandeng kelompok menonaktifkan klaim tersebut. Ruang kombinasi produk yang besar dapat terdiri dari submasalah kecil yang mudah diselesaikan secara terpisah.

Untuk Roan satu minggu, rata-rata proyeksi selalu μ = (Σ_i b_i + Σ_t c_t v_t)/|J| pada solusi lengkap. Varians adalah Σ_i z_i²/|J| − μ². Suku μ² konstan, sehingga bagian B yang harus dioptimalkan dapat dibebankan ke setiap pasangan santri–paket. R, C dan K juga dijumlahkan per pasangan dengan penyebut tetap. Baseline Hungarian menggandakan setiap paket menjadi c_t kursi, melarang sisi yang tidak memenuhi syarat, dan meminimalkan biaya yang ekuivalen. Pembuktian ini berlaku pada satu minggu dan konteks tetap. Tujuan yang mengaitkan beberapa minggu atau beberapa peserta dalam tugas yang sama dapat mengubah sifat masalah.

Lihat [normalisasi objektif](fitness_design.md) dan [mekanisme operator](genetic_operators.md).
