# Handoff rilis hotfix Phase 6.3C.1.2

Operator menyelesaikan inventaris hosted melalui SQL Editor dengan P6312. Koneksi langsung Codex tidak diverifikasi ulang. Inventaris menunjukkan satu PENDING pada semester berakhir, dua draf UAT kedaluwarsa yang tidak terbit, satu permintaan R001 historis di atas batas, nol jadwal terbit, dan 583 event historis terminal.

1. Tinjau bukti hotfix lokal dan setujui usulan rekonsiliasi secara tertulis. Pertahankan dua draf serta run, permintaan R001 historis, 98 komitmen disetujui, dan semua event. Jangan memaksa validasi CHECK terhadap pengecualian lama.
2. Pagari tulis, ambil backup produksi, dan pulihkan ke database disposable. Verifikasi ledger, counts, RLS dan grants pada salinan dan jalankan runner forward yang disetujui.
3. Runner resmi menerapkan migrasi melalui `202612130004_temporal_integrity.sql` lalu mencatat ledger dalam transaksi. Jalankan `validate.sql` dan preflight baca-saja setelahnya. Verifikasi kelima entri ledger, kolom roster historis, trigger reguler, dan fungsi privat. Untuk kegagalan sebelum commit, transaksi menggulung DDL dan ledger. Setelah commit, gunakan perbaikan maju atau prosedur pemulihan yang disetujui.
4. Hanya setelah otorisasi, lakukan rekonsiliasi beraudit. Tutup satu permintaan lama melalui penolakan beraudit dengan alasan semester berakhir. Setelah itu, pengarsipan semester ENDED menutup enrollment dan menghapus flag aktif secara atomik tanpa menghapus data. Jangan terbitkan draf yang kedaluwarsa atau mengaktifkan semester baru secara otomatis. Deployment Railway/Vercel dan gladi hosted adalah keputusan terpisah.

Lihat checklist operator Phase 6.3C.1.2 untuk perintah dan urutan lengkap. Handoff ini bukan persetujuan perubahan hosted.
