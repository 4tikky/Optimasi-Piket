# Migrasi operasional Phase 6.3C.1.1

Paket ini untuk tinjauan dan pengujian lokal. Instalasi SQL v2.0.2 tetap merepresentasikan baseline Phase 6.3A. Migrasi forward tersedia di `supabase/migrations/202612130001_operational_lifecycle.sql`. Migrasi tersebut berjalan melalui runner `backend.app.db.migrate`, yang memegang advisory lock dan menulis ledger dalam transaksi yang sama. Startup aplikasi tetap tidak menjalankan migrasi.

## Operator

1. Ambil snapshot dan uji pemulihan di database disposable. Cocokkan commit paket, target database per lingkungan, serta pipeline deployment. Dapatkan persetujuan eksplisit sebelum penulisan hosted.
2. Jalankan `supabase/phase6_3c_1_1/preflight.sql` secara baca-saja. Klasifikasikan permintaan PENDING, draf dan jadwal terbit, beserta input lama dengan lebih dari dua pekerja. Tanda synthetic perlu ditinjau bersama konteks minggu dan status jadwal. Baseline penelitian dan data operasional lama dapat hidup dalam semester yang sama.
3. Pertahankan rekaman histori dan jadwal terbit. Eskalasikan konflik jadwal terbit melalui proses revisi. Untuk minggu mendatang yang belum terbit, lakukan koreksi permintaan secara eksplisit dengan persetujuan Pengurus dan alasan tercatat, lalu buat draf baru. Tinjau permintaan PENDING satu per satu. Migrasi mempertahankan isi dan statusnya.
4. Setelah persetujuan terpisah, hentikan lalu lintas tulis lama selama migrasi dan jalankan migrasi dari runtime backend terpercaya dengan koneksi Session Pooler dan `verify-full`. Pertahankan CA resmi. Deploy versi backend dan frontend yang berpasangan setelah validasi.
5. Jalankan `supabase/phase6_3c_1_1/validate.sql`. Harapkan entri ledger baseline, operasional dan persiapan mingguan, CHECK maksimal dua dengan status awal NOT VALID, RLS aktif, dan array peran yang tidak semestinya kosong. Bandingkan kembali hasil preflight. NOT VALID mempertahankan baris lama sambil menolak insert atau update baru di atas batas. Jangan menjalankan VALIDATE sampai data lama yang boleh dikoreksi selesai direkonsiliasi.
6. Jika migrasi gagal, transaksi dan perubahan ledger dibatalkan. Setelah migrasi sukses, utamakan perbaikan maju. Pemulihan snapshot memerlukan persetujuan, penghentian write, dan pemeriksaan transaksi sesudah snapshot agar pekerjaan baru tidak hilang.

Default kapasitas AB adalah 5, DS adalah 4. Migrasi menyimpan override per slot apabila okupansi lama melebihi default. Kapasitas lama dan jadwal lama tidak dikurangi. Pemeriksaan administratif terhadap kapasitas perlu mempertimbangkan komitmen efektif dan perpindahan terjadwal.

## Fixture penelitian

Seed operasional lokal skema baru memiliki penyesuaian terukur untuk R001 pada minggu 5, dari 3 menjadi 2 pekerja. Kode seed melaporkan override ini. CSV asli, seed SQL lama, dan eksekusi historis dipertahankan. Migrasi tidak menjalankan seed.

Migrasi `202612130002_weekly_preparation.sql` menambahkan konfirmasi grid dan target. Migrasi `202612130003_regular_version_guard.sql` menambahkan trigger versi Reguler baru. Validasi akhir memeriksa bahwa trigger aktif. Versi lama yang melebihi batas tetap tersedia untuk inspeksi dan tercatat saat preflight. Rekonsiliasi versi terbit memerlukan keputusan Pengurus melalui proses yang disetujui.

Hotfix Phase 6.3C.1.2 menambah `202612130004_temporal_integrity.sql` sebagai migrasi forward. Instalasi manual v2.0.2 tetap baseline. Untuk rilis hotfix, gunakan runner resmi dan periksa detail backup serta pemulihan di `docs/phase6_3c_1_2_hotfix_release_handoff.md`.
