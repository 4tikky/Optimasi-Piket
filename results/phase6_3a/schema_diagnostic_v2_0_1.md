# Phase 6.3A v2.0.1 · Hotfix diagnostik SQL Editor

Base `phase-6.3a` pada `5ebe20f`. Proyek `lfgwrosendlnlqpznypr` melaporkan PostgreSQL 17.12 dan preflight kosong. Dashboard mengembalikan `42P01` yang menyebut `piketopt_schema_diagnostics` saat menjalankan diagnostik v2.0.0.

## Kesimpulan diagnosis

Pada v2.0.0, baris 50–52 menjalankan `CREATE TEMP TABLE piketopt_schema_diagnostics (...) ON COMMIT DROP`. Referensi pertama adalah `INSERT INTO pg_temp.piketopt_schema_diagnostics` pada baris 53. Referensi berikutnya menyimpan dan memulihkan baris saat replay, menampung hasil v2, serta membaca laporan pada baris 1497–1498. `ROLLBACK` berada setelah pembacaan, di baris 1499. Pada eksekusi utuh dengan sesi dan transaksi yang sama, hasil dibaca sebelum tabel dihapus. Kualifikasi `pg_temp` mengarahkan pencarian ke skema temporer sesi tersebut meski `search_path` dibatasi ke `pg_catalog`. Kualifikasi itu tidak mempertahankan tabel jika terjadi commit atau pergantian sesi.

Di PostgreSQL 16.2 dan 17.12 lokal, v2.0.0 utuh melalui driver mengembalikan 25 baris. Menyisipkan batas commit tepat setelah `CREATE TEMP TABLE` membuat PostgreSQL menghapus tabel dan `INSERT` pertama gagal dengan `42P01`. Referensi yang dikualifikasi tampil sebagai `pg_temp.piketopt_schema_diagnostics` pada pesan lokal. Ini mereproduksi kegagalan siklus hidup dan SQLSTATE. Penyebab persis pemisahan eksekusi atau pemrosesan server di proyek hosted belum terverifikasi.

Kode publik Studio mengirim teks SQL ke endpoint eksekusi dan meneruskan kesalahan. Implementasi publik tersebut tidak menetapkan cara backend hosted untuk proyek ini mengelola transaksi, pemilihan sesi, atau panjang pesan. Pengujian lokal tidak menjalankan Dashboard dan tidak menghubungi basis data hosted. [Kode eksekusi SQL Studio](https://github.com/supabase/supabase/blob/master/apps/studio/data/sql/execute-sql-mutation.ts)

## Perubahan dan batas keamanan

- `00b` sekarang berupa satu statement `DO`. `CREATE TEMP TABLE`, semua `INSERT` dan `SELECT` terhadap tabel laporan, serta transaksi luar eksplisit dihapus. Setiap rehearsal menyimpan baris ke variabel JSONB, lalu memicu dan menangkap `P6301` untuk me-rollback subtransaksinya. Variabel PL/pgSQL tetap membawa laporan keluar dari masing-masing subtransaksi.
- Setelah rollback kedua rehearsal, blok memastikan kedua skema aplikasi tidak ada, lalu mengirim JSON pada pesan `P6302: PIKETOPT_DIAGNOSTIC_COMPLETE`. Pesan ini juga mengakhiri statement dengan galat yang disengaja. Hasil dapat diambil tanpa bergantung pada NOTICE, query lanjutan, atau result set sebelum rollback. Status `v2_passed` dihitung atas seluruh pemeriksaan, termasuk bila keluaran ditampilkan per halaman.
- Guard pemasangan kosong, advisory lock, DDL kanonik, RLS, pencabutan ACL yang terbatas pada objek baru, dan seluruh pemeriksaan v1/v2 digunakan kembali. Diagnostik tidak mengisi ledger atau memuat seed. Tabel ledger kosong pada rehearsal v2 ikut dibatalkan. Pemeriksaan ulang dari sesi lain memastikan skema, tabel, fungsi, grants terkait objek, dan ledger tidak tersisa. Seluruh SQL lain di ZIP, termasuk installer `01` dan validator `02`, identik byte demi byte dengan v2.0.0.
- Hasil mempertahankan tahap `v1_detail`, `before_acl`, ringkasan `v2` dengan `PASS` atau `STOP`, serta `v2_detail` dengan nilai `expected` dan `actual`. Kutipan katalog dan nama role dalam laporan adalah informasi operasional. Salin hasil ke lokasi privat.

[Petunjuk eksekusi Dashboard dan paginasi](../../docs/phase6_3a_manual_supabase_setup.md)

## Hasil pengujian lokal

| Pemeriksaan | Hasil aktual |
| --- | --- |
| PostgreSQL 16.2 | Suite Python lengkap lulus, 108 tes. Seluruh 104 tes sebelumnya dan 4 tes hotfix lulus. Satu peringatan deprecation Starlette TestClient/httpx. |
| PostgreSQL 17.12 | Seluruh 13 tes paket SQL lulus dalam 19,34 detik. |
| Transport | `psql` menerima SQLSTATE dan pesan JSON. Psycopg mengirim file utuh sebagai satu payload melalui protokol simple dan extended, lalu membaca JSON dari `diag.message_primary`. Pengujian memeriksa keluaran yang lengkap, selisih yang terdeteksi, dan paginasi. |
| Persistensi | Setelah diagnostik, sesi yang sama dan sesi baru melihat `piketopt`, `piketopt_meta`, tabel laporan temporer, dan ledger sebagai tidak ada. Pengaturan sesi, akses pada objek skema lain, dan pelepasan advisory lock juga diverifikasi. |

Tes memakai cluster sekali pakai, Unix socket lokal, dan proses yang dijalankan tanpa `DATABASE_URL` maupun `PIKETOPT_TEST_DSN`. Kode frontend, migrasi kanonik, installer SQL, dan validator SQL di luar diagnostik tetap sama dengan base.
