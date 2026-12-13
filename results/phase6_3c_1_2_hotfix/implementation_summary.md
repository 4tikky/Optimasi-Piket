# Hotfix integritas operasional

Keempat temuan P1 diperbaiki dan diperiksa secara lokal. Rilis hosted tetap NO-GO sampai Pengurus menyetujui rekonsiliasi, operator memperoleh serta menguji pemulihan backup produksi, dan migrasi serta deployment mendapat otorisasi eksplisit.

- Kapasitas memakai interval komitmen setengah terbuka yang dibatasi akhir semester, batas eksplisit dan pilihan diterima berikutnya. Perubahan default grup dan override slot menghitung puncak okupansi per tanggal. Enrollment dan konfigurasi kapasitas mengambil write lock semester yang sama. Trigger PostgreSQL memeriksa okupansi setelah penulisan dan membatalkan perpindahan jika kapasitas tidak cukup.
- Pemeriksaan perpindahan kompleks mencakup komitmen efektif dan terjadwal di semester relevan yang belum diarsipkan, termasuk persiapan. Perpindahan dalam kelompok yang sama menjaga komitmen. Konflik lintas kelompok menyebut semester dan slot. Pengurus dapat menyelesaikan komitmen terlebih dahulu dan menempatkan ulang setelah perpindahan diizinkan.
- Penonaktifan menggunakan tanggal WIB dan alasan. Periode lama dipertahankan dan pilihan masa depan dibatalkan. Keanggotaan historis dan PENDING tidak dihapus. Penugasan terbit yang belum terminal menahan penonaktifan dan mengarahkan Pengurus ke alur penggantian. Event terminal dan kredit pekerja aktual dipertahankan.
- Revalidasi memakai akhir minggu yang beririsan dengan tanggal efektif. Perubahan Selasa atau Sabtu dapat menahan draf minggu berjalan. Perpindahan efektif Senin berikutnya hanya memagari input mulai minggu itu. Versi input yang berubah menahan publikasi draf stale. Grid terbit, versi jadwal, dan event pelaksanaan tetap tersimpan.

Migrasi forward `202612130004_temporal_integrity.sql` menambah fungsi privat interval dan okupansi, mengganti pemeriksaan kapasitas pada trigger komitmen dan menambah wadah roster historis pada tabel minggu. Roster minggu yang sudah selesai dibekukan saat mutasi relevan pertama setelah hotfix. Rekonstruksi mutasi yang terjadi sebelum hotfix tetap bergantung pada arsip asal. Hotfix tidak memasukkan data maupun menghapus sejarah dalam migrasinya.

Preflight hosted selesai via SQL Editor oleh operator. Koneksi langsung Codex tidak diuji ulang. Rekonsiliasi hosted, migrasi, aktivasi semester, demo dan deployment tetap belum dijalankan.
