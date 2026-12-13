# Regresi hotfix

## Reproduksi pada baseline

- Phase 6.3C.1.2 mereproduksi pengurangan kapasitas di bawah okupansi efektif dan perpindahan kompleks lintas kelompok pada semester persiapan.
- Sebelum kode hotfix diterapkan, dua reproduksi PostgreSQL disposable mengonfirmasi cakupan tambahan. Penonaktifan menghilangkan komitmen dan roster pada konteks minggu historis. Penarikan keanggotaan Selasa membiarkan flag attendance terkonfirmasi serta versi input minggu aktif tetap 0.

## Pemeriksaan hotfix

- Dua belas kasus regresi terarah lulus. Cakupan mencakup batas interval yang bersebelahan, kapasitas di tengah perpindahan, konflik enrollment dengan penurunan kapasitas, perpindahan AB/DS dua arah, pengarsipan, penonaktifan setelah pekerjaan terminal, pelestarian pending, minggu yang dimulai Senin dengan perubahan pada Senin/Selasa/Sabtu, dan penolakan draf stale.
- Regresi integrasi Phase 6.3C.1.1 tetap mencakup perebutan satu slot, isolasi peran, publikasi independen, dan rantai Reguler → izin → pengganti → konfirmasi → Roan.
- PostgreSQL 17.12 lokal lulus pada instalasi kosong, upgrade baseline produksi, dan upgrade skema Phase 6.3C.1.1. Transaksi migrasi yang disengaja gagal menggulung DDL. Upgrade mempertahankan ledger yang semestinya, satu PENDING buatan, 583 event historis, dan inventaris permintaan Reguler historis.
- Hasil operator hosted hanya digunakan sebagai inventaris baca-saja. Produk tetap memerlukan persetujuan rekonsiliasi dan pemulihan backup produksi yang dibuktikan.

Suite Python lengkap lulus 170 tes. Dua error penyiapan fixture pada putaran awal berasal dari ruang penyimpanan Cloud yang habis. Pengulangan setelah membersihkan fixture disposable lulus. TypeScript, sembilan unit test frontend, dan build produksi juga lulus.

Tujuh skenario Playwright lulus secara kumulatif. Alur utama Reguler hingga Roan, analitik, dan riset sempat terkena timeout pada dua putaran gabungan. Alur yang sama lulus terpisah dengan batas 240 detik dan assertion 15 detik melalui konfigurasi lokal sementara. Uji baru juga membuktikan Pengurus dapat melihat semester dan slot yang perlu diselesaikan ketika pengubahan kompleks lintas kelompok ditolak.
