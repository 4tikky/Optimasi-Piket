# Handoff pengujian integrasi hosted · Phase 6.3C

Phase 6.3C dapat mulai dengan pengujian read-only pada frontend Vercel dan API Railway. Gunakan akun demo yang telah tertaut ke proyek Supabase dan simpan kredensial di pengelola secret. Asumsikan hasil login yang dikonfirmasi pengguna sebagai baseline dan dokumentasikan bukti baru secara terpisah. [Handoff deployment](phase6_3b_deployment_handoff.md)

| Cakupan | Bukti kelulusan yang akan dicatat |
| --- | --- |
| Dashboard pengurus | Loading selesai. Data operasional tampil atau keadaan kosong yang sah ditampilkan. Catat endpoint dan status HTTP jika gagal. |
| Semua rute ADMIN dan STUDENT | Navigasi, refresh langsung, penanganan loading/error, dan responsivitas mobile berfungsi untuk kedua peran. |
| Sesi hosted | Login, refresh, logout, dan akses setelah sesi berakhir dapat dibuktikan tanpa menyimpan token. |
| Otorisasi | Kedua peran hanya dapat mengakses data masing-masing. Verifikasi 401 tanpa sesi, penolakan akses lintas peran, dan penolakan mutasi tanpa izin. |
| GA Reguler dan Roan | Ukur durasi, status run, CPU/RAM Railway, dan cold start dengan input sintetis yang disetujui. |
| Publikasi | Uji publikasi dan visibilitas jadwal pada akun santri yang semestinya. |
| Izin dan penjadwalan ulang | Uji izin, revisi, serta perubahan dan pemertahanan penugasan yang semestinya. |
| Pelaksanaan | Uji konfirmasi dan kredit untuk petugas yang benar-benar bekerja. |
| Analitik dan riset | Periksa akses per peran, hasil analitik, dan artefak riset yang diharapkan. |

Selesaikan pemeriksaan read-only terlebih dahulu. Semua uji yang menulis data membutuhkan persetujuan terpisah dan skenario sintetis terisolasi. Siapkan skenario UAS bertanggal mendatang di lingkungan terpisah setelah scope, roster sintetis, jadwal uji, dan prosedur pembersihan disepakati. Pertahankan dataset historis serta Phase 6.3A. Simpan hanya status HTTP, hasil fungsional, dan tangkapan layar yang telah disanitasi.
