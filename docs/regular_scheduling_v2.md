# Penjadwalan Reguler

Matriks menampilkan Senin–Sabtu, pagi 07.00 dan sore 16.00 untuk Ndalem Ibu dan Ndalem Umi. Pengelompokan memakai metadata slot yang disimpan bersama draf. Pengurus dapat menyaring lokasi, membuka tabel, serta melihat target, petugas terpilih dan kekurangan. Jadwal lama dengan tiga pekerja terlihat dengan peringatan dan tidak bisa diterbitkan.

Input operasional baru dan versi jadwal baru dibatasi dua pekerja per slot oleh PostgreSQL. Optimizer menolak permintaan lama yang melebihi dua dan mengevaluasi kandidat berdasarkan komitmen, kehadiran, kelompok dan aturan waktu yang sama. Jika kandidat kurang, Pengurus boleh memberi alasan untuk menghitung draf target efektif terbatas. Draf tetap melaporkan target awal dan jumlah posisi kosong. Jika semua posisi tidak dapat terisi, hasil tetap tidak layak. Skor GA tetap memakai minimasi penalti langsung; data riset asli dan pembanding tidak berubah.

Sebelum publikasi, server memeriksa batas tenaga, keberadaan draf, versi input, jadwal yang sudah terbit, dan tenggat tugas pertama dalam Asia/Jakarta. Draf historis dapat ditinjau sebagai simulasi. Penerbitan tetap ditolak pada atau setelah tenggat. Perbaikan jadwal tidak dapat membuat versi baru yang melebihi batas.
