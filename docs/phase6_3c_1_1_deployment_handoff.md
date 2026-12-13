# Handoff deployment Phase 6.3C.1.1

Branch pengembangan `phase-6.3c-1-1` adalah checkpoint untuk review. PR #6 tetap mengarah dari `phase-6.3c` ke baseline produksi `phase-6.3b`. Tidak ada promosi atau migrasi otomatis.

1. Verifikasi commit yang disetujui dan rangkaian migrasi pada tiruan disposable. Lakukan preflight baca-saja dengan operator yang diberi akses. Tinjau draf dan permintaan lama sebelum memulai perubahan.
2. Pada jendela perubahan yang disetujui, hentikan operasi tulis dari klien lama. Ambil snapshot dan verifikasi pemulihan. Terapkan paket forward dengan runner yang atomic, lalu periksa ledger, trigger, RLS, grants dan jumlah record melalui panduan migrasi.
3. Rilis backend Railway dengan verifikasi CA dan Session Pooler tetap aktif, kemudian frontend Vercel yang memakai kontrak API yang sama. Aplikasi tidak memanggil migrasi saat build/startup. Pastikan verifikasi backend selesai sebelum promosi frontend.
4. Periksa health, readiness, API dan CORS. Lanjutkan autentikasi masing-masing peran dan inspeksi data baca-saja. Uji operasional hanya di lingkungan sintetis sesuai persetujuan Phase 6.3C.2.
5. Jika rollout aplikasi gagal, pertahankan fencing write. Rollback versi aplikasi bila kompatibilitas dengan skema baru telah diverifikasi, atau perbaiki maju. Jangan jalankan DDL penghapusan otomatis. Gunakan pemulihan snapshot yang disetujui jika diperlukan, setelah inventarisasi transaksi baru.
