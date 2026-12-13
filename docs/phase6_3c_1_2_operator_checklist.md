# Checklist operator Phase 6.3C.1.2

## Status inventaris baca-saja

Operator telah menerima P6312 pada 13 Desember 2026. Koneksi langsung Codex belum tersedia. Gunakan hasil ringkasan hosted dan rencana rekonsiliasi pada `results/phase6_3c_1_2/`. Langkah 1–3 hanya berlaku bila inventaris perlu diperbarui.

1. Buka proyek Supabase PiketOpt yang disetujui, ref `lfgwrosendlnlqpznypr`. Di SQL Editor, buka query baru dan tempel seluruh `supabase/phase6_3c_1_2/01_preflight_sql_editor.sql`.
2. Jalankan sekali. Cari `P6312 PIKETOPT_READ_ONLY_PREFLIGHT_COMPLETE` dan JSON DETAIL. Periksa `transaction_read_only: on`, `transaction_isolation: repeatable read`, ledger, serta semua bagian inventaris. SQL grid/Psycopg ada di `supabase/phase6_3c_1_1/preflight.sql` bila DETAIL terpotong.
3. Simpan hasil pada lokasi privat operator. Laporkan jumlah per kategori dan redaksi bila menyalin hasil. Eskalasikan ledger tak dikenal, schema tak ada, grants tak semestinya, atau status detail terpotong. Jangan memasukkan DSN, password, token, service role key, atau data akun ke chat.
4. Gunakan aturan `results/phase6_3c_1_2/reconciliation_plan.md` untuk meminta keputusan Pengurus atas data yang ditemukan. Gate rilis masih NO-GO hingga bukti hotfix ditinjau, rekonsiliasi disetujui, backup produksi dipulihkan untuk verifikasi, dan deployment diotorisasi.

## Setelah perbaikan dan izin tertulis · backup dan deployment

1. Pilih commit rilis yang memuat perbaikan dan bukti uji. Cocokkan artefak backend, frontend, migrasi dan branch produksi terhadap SHA sepadan. Catat status PR #5/#6.
2. Jadwalkan jendela perubahan, lalu pagari write sebelum mengambil backup. Gunakan jalur maintenance yang disetujui untuk menghentikan route mutasi dari frontend **dan** API, job serta operator. Uji write rejection melalui tiruan disposable terlebih dahulu. Jaga akses untuk operator validasi. Bila fencing tidak dapat dibuktikan, hentikan perubahan.
3. Jika snapshot tersedia sesuai paket aktif, catat identitas snapshot dan waktu. Jika memakai backup logis, gunakan client PostgreSQL setara/lebih baru dari hosted, koneksi operator TLS `verify-full` dengan CA resmi, dan file service/pass privat. Dua schema aplikasi harus disertakan. Verifikasi rencana pemulihan Supabase Auth/role secara terpisah melalui mekanisme resmi; dump dua schema ini hanya memuat data aplikasi dan ledger. Simpan backup secara terenkripsi, terapkan akses terbatas, dan catat SHA-256 tanpa membuka isi backup.

   ```sh
   umask 077
   pg_dump --dbname='service=piketopt_hosted_backup' --format=custom \
     --schema=piketopt --schema=piketopt_meta --file=piketopt-release.pgdump
   sha256sum piketopt-release.pgdump > piketopt-release.pgdump.sha256
   pg_restore --list piketopt-release.pgdump > piketopt-release.contents
   pg_restore --dbname='service=piketopt_disposable_restore' \
     --exit-on-error --single-transaction piketopt-release.pgdump
   ```

   Target restore harus kosong, disposable, dan menyediakan role/prasyarat yang dirujuk dump. Validasi jumlah, ledger, ACL, isi event historis terpilih, dan waktu pemulihan. Ulangi rehearsalnya jika snapshot atau versi release berubah. Restore lokal Phase ini membuktikan prosedur terhadap fixture; backup produksi belum dibuat.

4. Di runtime operator tervalidasi, pakai runner resmi untuk migrasi, setelah mencocokkan project, port 5432, CA dan TLS. Wrapper berikut memproses DSN yang sudah disimpan secara privat dan mempertahankan advisory lock serta ledger runner. Jalankan hanya dari checkout commit rilis yang disetujui setelah selesai langkah 1–3.

   ```sh
   PYTHONPATH=.:src python - <<'PY'
   import os
   from backend.app.db import migrate
   from scripts.inspect_hosted_supabase import ORIGIN, PROJECT, hosted_dsn

   if os.environ.get("SUPABASE_URL", "").rstrip("/") != ORIGIN:
       raise SystemExit("Proyek Supabase tidak cocok.")
   try:
       migrate(hosted_dsn(os.environ.get("DATABASE_URL"), PROJECT))
   except Exception as failure:
       print(type(failure).__name__, getattr(failure, "sqlstate", None))
       raise SystemExit(1) from None
   PY
   ```

5. Jalankan `validate.sql`, lalu inventaris ulang. Harapkan ledger baseline dan empat migrasi forward sampai 202612130004 dalam urutan nama, CHECK maksimal dua yang aktif pada tulis baru, trigger `regular_version_worker_limit` aktif, RLS pada tabel aplikasi, dan tanpa akses client yang tak semestinya. Cocokkan jumlah versi, komitmen PENDING dan event sejarah dengan backup. Jangan VALIDATE constraint yang masih memiliki pengecualian historis tanpa rencana yang disetujui.
6. Deploy backend Railway yang sesuai dengan SHA rilis. Verifikasi `/health`, `/ready`, `/openapi.json`, `/api/v1/me` tanpa token, CORS origin resmi, dan koneksi TLS `verify-full` dengan log yang tersanitasi. Sertifikat chain dan hostname harus diverifikasi.
7. Setelah backend lolos, deploy frontend Vercel dari rilis yang sama. Verifikasi login, refresh, logout, akses Pengurus dan Santri serta batasan peran. Gunakan akun uji privat. Jalankan pemeriksaan hosted awal dalam mode baca-saja dengan fencing tetap aktif.
8. Buka kembali akses tulis setelah owner menyetujui validasi. Bila ada kegagalan, pertahankan fencing dan tahan rollout. Transaksi migrasi yang gagal membatalkan DDL dan perubahan ledger. Untuk masalah setelah commit, utamakan perbaikan maju atau rollback aplikasi yang telah diuji kompatibel. Restore snapshot/logis perlu persetujuan dan rekonsiliasi transaksi sesudah cutoff.

## Demo dan kapasitas

Gunakan `scripts/prepare_operational_demo.py` dengan tanggal gladi yang direncanakan sesuai `docs/operational_demo_scenario.md`. Untuk gladi lokal, gunakan PostgreSQL dan akun sintetis terisolasi serta kendalikan WIB melalui fixture test saja. Selesaikan urutan komitmen, kapasitas, bantuan, input, Reguler, beberapa draf, terbit, izin, pengganti, konfirmasi, Roan, dan fairness. Data historis 2026-GENAP hanya untuk referensi.

Demo hosted terpisah dapat dipertimbangkan jika Dashboard mengonfirmasi slot project Supabase Free tambahan dan kapasitas Railway Free serta Vercel Hobby yang cukup untuk layanan terisolasi. Kuota akun belum diperiksa. Bila tidak tersedia atau menuntut paket berbayar, pertahankan demo disposable lokal. Jangan menghubungkan seed ke proyek produksi, mengaktifkan demo hosted atau menaikkan paket tanpa persetujuan. [Supabase](https://supabase.com/pricing) · [Railway](https://railway.com/pricing) · [Vercel](https://vercel.com/pricing)

Langkah rilis hotfix diringkas juga di `docs/phase6_3c_1_2_hotfix_release_handoff.md`.
