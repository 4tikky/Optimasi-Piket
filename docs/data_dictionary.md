# Kamus data Phase 1.1

Setiap paket mandiri berisi 17 CSV UTF-8 dan satu konfigurasi JSON. Angka ditulis sebagai integer kecuali probabilitas konfigurasi. Tanggal memakai `YYYY-MM-DD`, waktu lokal WIB memakai `YYYY-MM-DDTHH:MM`, dan sel kosong menandakan nilai null atau rujukan yang tidak berlaku. Nama kolom dan format berbeda dari Phase 1.

## Roster dan kalender

| Berkas | Kolom dan tipe | Relasi dan nilai |
|---|---|---|
| `santri.csv` | `santri_id` string, `kompleks` string, `kelompok_piket` string, `status_aktif` integer | PK santri. Lima kompleks, kelompok AB atau DS, status 1 untuk aktif di semester berjalan atau 0 untuk identitas arsip. |
| `semester.csv` | `semester_id` string, `tanggal_mulai`, `tanggal_selesai`, `status` string | PK semester. Mulai Senin, rentang inklusif. Status AKTIF atau ARSIP. |
| `keanggotaan_semester.csv` | `semester_id`, `santri_id`, `status_keanggotaan` string | PK gabungan semester dan santri, keduanya FK. Status AKTIF pada semester aktif atau ARSIP pada semester historis. |
| `slot_reguler.csv` | `slot_id`, `hari`, `lokasi`, `kelompok_piket`, `shift`, `jam` string, `kapasitas_komitmen` integer | PK slot. Hari Senin–Sabtu, lokasi Ndalem Ibu atau Ndalem Umi, shift Pagi 07:00 atau Sore 16:00. Kapasitas komitmen tepat 5. |

## Komitmen dan kebutuhan reguler

| Berkas | Kolom dan tipe | Relasi dan nilai |
|---|---|---|
| `komitmen.csv` | `komitmen_id`, `semester_id`, `santri_id`, `slot_id`, `status_komitmen`, `waktu_pengajuan`, `revisi_dari`, `persetujuan_pengurus`, `berlaku_mulai` | PK pengajuan. FK roster semester, slot dan pengajuan sebelumnya. Status DISETUJUI, DIREVISI untuk persetujuan yang digantikan, atau DITOLAK_PENUH. Persetujuan DISETUJUI pada pengajuan yang pernah efektif. Berlaku mulai Senin, null bila ditolak. |
| `kebutuhan_reguler_mingguan.csv` | `semester_id`, `minggu` integer, `tanggal`, `slot_id`, `kebutuhan_petugas` integer, `status_slot`, `mode_penjadwalan`, `persetujuan_pengurus` | PK semester, minggu dan slot. Tanggal cocok dengan hari slot. Kebutuhan ≥0, AKTIF jika positif dan NONAKTIF jika nol. Mode NORMAL atau LIBUR. ID keputusan wajib untuk penyesuaian dan mode LIBUR. |
| `ketersediaan_mingguan.csv` | `semester_id`, `minggu` integer, `tanggal`, `santri_id`, `slot_id`, `tersedia`, `hadir` integer | PK semester, minggu, santri dan slot. Grid mencakup calon pengganti di luar slot komitmen. Nilai 0/1. Santri tidak hadir memiliki tersedia 0. |

## Katalog dan peserta Roan

| Berkas | Kolom dan tipe | Relasi dan nilai |
|---|---|---|
| `pekerjaan_roan.csv` | `tugas_id`, `lokasi`, `kategori_pekerjaan`, `jenis_pekerjaan`, `estimasi_durasi`, `tingkat_kesulitan`, `bobot_beban`, `prioritas_pekerjaan`, `kapasitas_default` | PK template Tnnn. Lokasi lima kompleks, DN atau dua ndalem. Durasi integer menit, kesulitan 1–3, bobot 1–5 per petugas, prioritas UTAMA atau BIASA. Kapasitas default integer positif. Template sumber adalah `data/katalog_roan_template.csv`. |
| `peserta_roan.csv` | `semester_id`, `minggu` integer, `tanggal`, `santri_id`, `status_ketersediaan` | PK semester, minggu dan santri. Tanggal hari Minggu. Status TERSEDIA, IZIN atau TIDAK_HADIR. Hanya TERSEDIA masuk kromosom. |
| `kebutuhan_roan_mingguan.csv` | `semester_id`, `minggu` integer, `tanggal`, `tugas_id`, `kapasitas_aktual` integer, `status_tugas`, `kategori_pekerjaan`, `bobot_beban_aktual` integer, `persetujuan_pengurus`, `lokasi` | PK semester, minggu dan ID tugas. ID Tnnn untuk template atau Pnnn untuk paket. AKTIF memiliki kapasitas positif, DIGABUNG atau NONAKTIF nol. Bobot per petugas 1–5. Lokasi dan kategori ditentukan katalog mingguan. ID keputusan pengurus wajib. |
| `penggabungan_tugas_roan.csv` | `semester_id`, `minggu` integer, `tanggal`, `paket_id`, `tugas_asal_id`, `persetujuan_pengurus` | Relasi satu paket ke dua atau lebih template. PK semester, minggu, paket dan sumber. Sumber berstatus DIGABUNG dengan kapasitas 0. Paket berstatus AKTIF di katalog mingguan. |

## Publikasi, izin, dan pekerjaan aktual

| Berkas | Kolom dan tipe | Relasi dan nilai |
|---|---|---|
| `jadwal_reguler.csv` | `semester_id`, `minggu` integer, `tanggal`, `slot_id`, `santri_id`, `status_jadwal`, `versi_jadwal` dan `posisi` integer, `assignment_id` | FK kebutuhan reguler dan roster. Status TERBIT. Versi 1 baseline, versi tertinggi jadwal terkini. Posisi mulai 1. |
| `jadwal_roan.csv` | `semester_id`, `minggu` integer, `tanggal`, `tugas_id`, `santri_id`, `status_jadwal`, `versi_jadwal` dan `posisi` integer, `assignment_id` | FK kebutuhan Roan dan roster. Status TERBIT. Semua contoh memakai versi 1. Paket gabungan hanya satu penugasan per santri. |
| `riwayat_pelaksanaan.csv` | `pelaksanaan_id`, `semester_id`, `minggu` integer, `tanggal`, `jenis_piket`, `assignment_id`, `slot_id`, `tugas_id`, `santri_terjadwal`, `santri_pelaksana`, `status_pelaksanaan`, `bobot_beban_aktual` integer, `kategori_pekerjaan`, `status_konfirmasi_pengurus` | PK pelaksanaan. Maksimum satu hasil per assignment. REGULER merujuk slot, ROAN merujuk tugas, kolom lainnya null. Santri terjadwal berasal dari versi 1. Pelaksana null sebelum pekerjaan dianggap selesai. Status SELESAI, IZIN, TIDAK_HADIR_TANPA_IZIN, DIGANTIKAN atau MENUNGGU_KONFIRMASI. Konfirmasi DIKONFIRMASI atau MENUNGGU. Bobot 0 tanpa pekerjaan aktual. |
| `izin.csv` | `izin_id`, `semester_id`, `minggu` integer, `santri_id`, `jenis_piket`, `assignment_id`, `tanggal_piket`, `waktu_pengajuan`, `status_izin`, `status_penanganan`, `santri_pengganti` | PK izin. DISETUJUI pada fixture. REGULER merujuk ID penugasan asal dan maksimal H-1 16:00. ROAN pra-penugasan memakai assignment null dengan status PRAJADWAL. Reguler memakai DIGANTI, TIDAK_DIGANTI untuk kejadian historis yang ditutup, atau BUTUH_PENGURUS. FK santri pengganti null bila kosong. |
| `persetujuan_pengganti.csv` | `persetujuan_id`, `izin_id`, `assignment_id`, `semester_id`, `santri_pengganti`, `status_persetujuan` | PK persetujuan. Rujukan tepat ke izin reguler, posisi dan orang. DISETUJUI memberi hak mengganti posisi itu lintas slot, dengan kelompok dan ketersediaan tetap berlaku. |
| `kondisi_awal.csv` | `semester_id`, `minggu` integer, `tanggal`, `santri_id`, `frekuensi_reguler_historis`, `beban_historis`, `kategori_roan_terakhir`, `beban_menjelang_roan`, `prioritas_ndalem_roan` | PK semester, minggu, santri. Tanggal Senin. Frekuensi dan beban integer dari pelaksanaan terkonfirmasi sebelum Senin semester yang sama. Kategori sebelumnya null bila kosong. Beban aktual menjelang Minggu menambahkan reguler yang sudah selesai. Prioritas Ndalem 0/1 untuk ketidakhadiran tanpa izin sejak Senin. |

ID penugasan berbentuk `semester:tanggal:R|T:slot_atau_tugas:posisi`. PK jadwal adalah `(assignment_id, versi_jadwal)`. Satu posisi hanya memiliki satu ID walaupun petugas berganti. Jadwal terbit yang masih memuat petugas berizin tanpa pengganti tidak dianggap terisi. Diagnosis posisi kosong tersedia di laporan validasi.

## Konfigurasi JSON

| Nama | Arti |
|---|---|
| `versi_skema`, `random_seed`, `paket` | Skema 1.1, seed integer, dan ID eksperimen. Paket disimpan oleh generator. |
| `jumlah_santri_aktif`, `distribusi_kompleks` | Ukuran roster aktif dan jumlah per kompleks. |
| `semester_aktif`, `semester_arsip`, `semester` | ID semester dan rentang tanggal masing-masing. |
| `kapasitas_komitmen`, `kebutuhan_reguler_default`, `peserta_komitmen_opsional` | Kapasitas 5, kebutuhan awal per slot, dan ID yang tidak mengajukan. |
| `batas_izin_reguler` | H-1, pukul 16:00, Asia/Jakarta. |
| `preferensi_kompleks` | Biaya sendiri, bersama, pasangan, lainnya. Default 0, 0, 1, 3. |
| `ketersediaan` | Peluang per shift dan slot komitmen, offset arsip, batas percobaan. |
| `bobot_reguler`, `bobot_roan_override` | Bobot default reguler dan pemetaan bobot per template, 1–5. |
| `reset_fairness_semester` | Selalu true sesuai aturan studi kasus. |
| `aturan_libur` | Aktivasi mode, jumlah hadir, kebutuhan tiap slot, izin luar komitmen, ID keputusan, dan katalog Roan. |
| `penyesuaian_roan_disetujui` | Keputusan sintetis untuk jumlah absen, paket gabungan, tugas nonaktif, dan kapasitas yang diganti. |
| `skenario` | Jumlah minggu dan riwayat, arsip, izin, perubahan kebutuhan akhir, mode libur, serta harapan kelayakan. |
