# Rencana rekonsiliasi berdasarkan preflight operator

Preflight SQL Editor pada 13 Desember 2026 selesai. Daftar berikut adalah keputusan yang diusulkan dan menunggu persetujuan eksplisit.

| Inventaris | Tindakan usulan |
| --- | --- |
| 98 komitmen APPROVED historis | Pertahankan seluruhnya. |
| Satu permintaan PENDING R001 pada semester ENDED | Tutup melalui transisi admin beraudit dengan alasan semester sudah berakhir. Jangan menyetujui otomatis. |
| Dua draf UAT Reguler EXPIRED, versi 0 dengan tiga pekerja R001, dan dua run COMPLETED | Pertahankan draf, versi, dan run untuk audit. Blokir penerbitan. |
| R001 historis, minggu 5, tiga pekerja | Pertahankan baris asli. Terapkan batas dua pada tulis operasional dan versi baru. Biarkan CHECK NOT VALID selama pengecualian historis dilindungi. |
| 583 event impor historis terminal | Pertahankan seluruhnya beserta kredit untuk pekerja aktual. |
| Semester berakhir dengan enrollment terbuka dan flag aktif | Tutup enrollment melalui prosedur yang disetujui. Siapkan arsip `2026-GENAP` tanpa penghapusan. |
| Nol jadwal terbit | Tidak ada perbaikan jadwal terbit yang perlu dieksekusi dari inventaris ini. |
| Semester demo masa depan | Siapkan secara terpisah setelah otorisasi. Aktivasi otomatis tidak diusulkan. |

Catat keputusan, alasan, pelaksana dan bukti sebelum/sesudah di area operator privat. Tidak ada rekonsiliasi, penghapusan, atau migrasi hosted dalam fase ini.
