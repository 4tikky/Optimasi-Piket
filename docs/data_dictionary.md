# Kamus data PiketOpt

CSV menggunakan UTF-8 dengan satu header. Semua ID adalah string. Kolom rujukan tugas atau slot yang tidak berlaku di riwayat disimpan kosong. Pada kondisi awal, atribut Roan terakhir yang belum tersedia disimpan sebagai sel kosong (null). Kolom tanggal memakai kalender Gregorian. Waktu lokal memakai WIB (`Asia/Jakarta`).

## `santri.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `santri_id` | string | Kunci utama. Default `S001`–`S098` aktif, `S099` khusus arsip B dan C |
| `nama_dummy` | string | Label sintetis seperti `Santri 001` |
| `kompleks` | string | AB Atas, AB Bawah, NI, DS Atas, atau DS Bawah |
| `kelompok_piket` | string | AB atau DS, sesuai pemetaan konfigurasi |
| `peserta_reguler` | integer | 1 dapat ikut reguler, 0 di luar daftar kandidat |
| `status_aktif` | integer | 1 aktif pada semester berjalan, 0 hanya tersimpan sebagai peserta arsip |

## `slot_reguler.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `slot_id` | string | Kunci slot mingguan, `R001`–`R024` |
| `hari` | string | Senin hingga Sabtu |
| `lokasi` | string | Ndalem Ibu atau Ndalem Umi |
| `kelompok_piket` | string | Kelompok yang diizinkan di lokasi, AB atau DS |
| `shift` | string | Pagi atau Sore |
| `jam` | string | `HH:MM`, `07:00` untuk Pagi dan `16:00` untuk Sore |
| `kapasitas` | integer | Tepat 2 petugas per slot |

## `ketersediaan.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | ID semester yang memiliki rekaman |
| `santri_id` | string | FK ke santri |
| `hari` | string | Senin hingga Sabtu |
| `shift` | string | Pagi atau Sore |
| `tersedia` | integer | 1 tersedia, 0 tidak tersedia |

Kunci gabungan `(semester_id, santri_id, hari, shift)`. Slot reguler memakai hari dan shift yang sama dalam semester terkait. Pola berlaku di seluruh minggu pada semester tersebut.

## `pekerjaan_roan.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `tugas_id` | string | Kunci pekerjaan, `T001` hingga `T044` pada katalog default |
| `lokasi` | string | Lima kompleks, DN, Ndalem Ibu, atau Ndalem Umi |
| `jenis_pekerjaan` | string | Uraian tugas |
| `kategori_pekerjaan` | string | Menyapu, Mengepel, Membersihkan kamar mandi, Membersihkan tempat wudhu, Membuang sampah, Menata barang, Piket ndalem, atau Pekerjaan gabungan |
| `shift` | string | Pagi atau Sore pada Minggu |
| `kapasitas` | integer | 1–4 petugas per pekerjaan |
| `estimasi_durasi_menit` | integer | Estimasi positif dalam menit |
| `tingkat_kesulitan` | integer | 1 ringan, 2 sedang, 3 berat |
| `bobot_beban` | integer | Estimasi 1–5 per petugas |
| `kelompok_diizinkan` | string | Daftar AB atau DS dipisah karakter pipa. Urutan mengikuti konfigurasi |
| `sumber_data` | string | `referensi_jadwal;atribut_estimasi` menandai tugas rujukan dengan atribut taksiran. `sintetis` disediakan untuk pengembangan katalog |

## `riwayat_piket.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | ID semester yang memiliki rekaman |
| `minggu` | integer | Indeks historis 1–4 untuk B dan C. A hanya memuat header |
| `santri_id` | string | FK ke santri |
| `jenis_piket` | string | Reguler atau Roan Akbar |
| `slot_id` | string | FK ke slot reguler untuk Reguler, kosong pada Roan Akbar |
| `tugas_id` | string | FK ke pekerjaan Roan, kosong pada Reguler |
| `kategori_pekerjaan` | string | Piket ndalem untuk Reguler atau kategori dari katalog Roan |
| `lokasi` | string | Salinan lokasi dari slot atau pekerjaan |
| `shift` | string | Salinan shift dari slot atau pekerjaan |
| `bobot_beban` | integer | 3 untuk Reguler atau salinan bobot pekerjaan Roan |

Kunci logis reguler adalah `(semester_id, minggu, slot_id, santri_id)`. Kunci logis Roan adalah `(semester_id, minggu, santri_id)`. Hari reguler diturunkan dari slot dan hari Roan adalah Minggu.

## `jadwal_referensi.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | ID semester yang memiliki rekaman |
| `minggu` | integer | Indeks periode optimasi, 1–4 untuk A dan 5–8 untuk B/C |
| `tanggal_piket` | tanggal | `YYYY-MM-DD`, diturunkan dari minggu dan hari slot |
| `slot_id` | string | FK ke slot reguler |
| `posisi` | integer | 1 atau 2 dalam slot |
| `santri_id` | string | FK ke santri yang dijadwalkan |

Kunci gabungan `(semester_id, minggu, slot_id, posisi)`. Gabungan `(semester_id, tanggal_piket, slot_id, santri_id)` dicocokkan oleh izin.

## `izin.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | ID semester yang memiliki rekaman |
| `izin_id` | string | Kunci unik berurutan `I001` dst. |
| `skenario_id` | string | Kunci dalam `config.skenario_izin`, default ringan, sedang, atau berat |
| `santri_id` | string | FK ke santri dan bagian kunci rujukan jadwal referensi |
| `tanggal_piket` | tanggal | `YYYY-MM-DD`, tanggal tugas yang terdampak |
| `slot_id` | string | FK ke slot referensi |
| `shift` | string | Pagi atau Sore, sesuai slot |
| `waktu_pengajuan` | waktu lokal | `YYYY-MM-DDTHH:MM`, maksimal 16.00 WIB H-1 |
| `status_izin` | string | `disetujui` untuk skenario aktif yang sudah dikonfirmasi |

## `keanggotaan_semester.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | Semester dari konfigurasi |
| `santri_id` | string | FK ke master santri, termasuk peserta arsip |

Kunci gabungan `(semester_id, santri_id)`. Kapasitas Roan dan riwayat setiap minggu diperiksa terhadap roster semester terkait.

## `kondisi_awal.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | Semester aktif |
| `santri_id` | string | FK ke roster aktif |
| `frekuensi_reguler_historis` | integer | Jumlah penugasan reguler dari riwayat terpilih, default 0 |
| `akumulasi_beban_historis` | integer | Total bobot reguler dan Roan dari riwayat terpilih, default 0 |
| `tugas_roan_terakhir` | string atau null | FK pekerjaan Roan terakhir pada riwayat yang dipakai |
| `kategori_roan_terakhir` | string atau null | Kategori dari pekerjaan terakhir |
| `minggu_roan_terakhir` | integer atau null | Indeks minggu penugasan Roan terakhir, disimpan kosong bila null |

Kunci gabungan `(semester_id, santri_id)`. Ketiga kolom terakhir null bila peserta belum memiliki Roan dalam riwayat terpilih.

## `jadwal_roan_referensi.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | Semester aktif |
| `minggu` | integer | Minggu optimasi yang sama dengan jadwal reguler |
| `tanggal_piket` | tanggal | Hari Minggu pada minggu terkait, `YYYY-MM-DD` |
| `tugas_id` | string | FK ke katalog Roan |
| `posisi` | integer | Mulai 1 hingga kapasitas tugas |
| `santri_id` | string | FK ke roster aktif |

Kunci gabungan `(semester_id, minggu, tugas_id, posisi)`. Setiap santri dijadwalkan tepat satu kali per minggu.

## `perubahan_ketersediaan.csv`

| Kolom | Tipe | Arti dan nilai |
|---|---|---|
| `semester_id` | string | Semester aktif |
| `santri_id` | string | FK ke roster aktif |
| `tanggal_piket` | tanggal | Tanggal reguler dalam periode optimasi |
| `shift` | string | Pagi atau Sore |
| `tersedia` | integer | 0 mencabut ketersediaan, 1 membuka ketersediaan |

Kunci gabungan `(semester_id, santri_id, tanggal_piket, shift)`. Perubahan berlaku untuk tanggal dan shift tersebut pada seluruh lokasi. Paket A dan B hanya berisi header. Nilai dasar tetap tersimpan pada `ketersediaan.csv`.

## `config.json`

| Properti | Tipe | Arti dan nilai |
|---|---|---|
| `random_seed` | integer | Seed nonnegatif |
| `jumlah_santri` | integer | Ukuran roster semester aktif dan arsip contoh, serta total kapasitas Roan per minggu |
| `distribusi_kompleks` | objek | Lima nama kompleks ke integer nonnegatif |
| `periode_optimasi_minggu` | integer | Jumlah minggu mendatang, positif |
| `periode_riwayat_minggu` | integer | 0 untuk A atau 4 untuk B/C |
| `tanggal_mulai_optimasi` | tanggal | Senin pertama optimasi |
| `maksimum_piket_reguler_per_minggu` | integer | Batas positif penugasan reguler per santri |
| `aturan_kelompok_piket` | objek | `per_kompleks` dan `per_lokasi_reguler` memetakan ke satu kelompok. `per_lokasi_roan` memetakan lokasi ke daftar kelompok. Lokasi lain terbuka bagi AB dan DS |
| `aturan_kapasitas` | objek | `reguler_per_slot` 2, `roan_min_per_tugas` 1, `roan_maks_per_tugas` 4 |
| `aturan_rotasi` | objek | `atribut` kategori_pekerjaan, `jendela_minggu` integer positif, `hard_constraint` false |
| `batas_waktu_izin` | objek | `hari_sebelum` 1, `jam` 16:00, `zona_waktu` Asia/Jakarta |
| `konfigurasi_ketersediaan` | objek | `probabilitas` hari ke shift ke desimal 0–1, `simpangan_individu_per_shift` 0–1, `maksimum_percobaan` integer positif |
| `skenario_izin` | objek | Nama skenario ke jumlah petugas berbeda per skenario (1–48, dibatasi kelayakan) |
| `skenario_dataset` | string | cold_start, with_history atau dynamic_rescheduling. Ditulis ke konfigurasi keluaran per paket |
| `semester_aktif` dan `semester_arsip` | string | Label semester untuk optimasi dan riwayat |
| `gunakan_riwayat_lintas_semester` | boolean | true menyertakan arsip dalam kondisi awal, false membatasi ke riwayat semester aktif |
| `jumlah_santri_baru` | integer | Jumlah anggota aktif baru yang menggantikan anggota arsip pada B dan C |
| `selisih_probabilitas_semester_arsip` | objek | Offset peluang menurut shift, masing-masing dari −1 sampai 1 |
| `jumlah_perubahan_ketersediaan` | integer | Jumlah entri perubahan tanggal dan shift untuk skenario C, 0–6 |
