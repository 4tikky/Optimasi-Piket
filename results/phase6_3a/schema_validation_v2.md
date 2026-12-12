# Phase 6.3A v2.0.0 · Koreksi validasi skema hosted

Base lokal `ae888637179d9fb5d7c86982685b9ee55fe95488`. Proyek `lfgwrosendlnlqpznypr` melaporkan PostgreSQL 17.12 dan preflight instalasi baru. Eksekusi `01` lama menghasilkan SQLSTATE `P0001` di blok `$validate$`. Diagnosis proyek menunggu hasil `00b_schema_diagnostics.sql` dari Dashboard.

## Assertion lama

Pada `01` v1, setelah DDL kanonik dan sebelum membuat `piketopt_meta`, blok `$validate$` menaikkan pesan tersebut bila sedikitnya satu baris pemeriksaan memenuhi `actual IS DISTINCT FROM expected`. Kondisinya lengkap sebagai berikut.

| Pemeriksaan | Kondisi yang memicu pesan |
| --- | --- |
| `catalog_relation`, `catalog_column`, `catalog_constraint`, `catalog_index`, `catalog_trigger`, `catalog_function`, dan `catalog_policy` | Setidaknya satu baris katalog hilang, bertambah, atau berbeda dari manifest PostgreSQL 16.2, berdasarkan `EXCEPT ALL` dua arah. Definisi tipe/default kolom serta hasil `pg_get_constraintdef`, `pg_get_indexdef`, `pg_get_triggerdef` dan `pg_get_functiondef` lama dibandingkan sebagai teks. Perubahan definisi dan perbedaan serialisasi sama-sama dihitung. Status RLS aktif dan force-RLS masuk definisi relasi. Policy tambahan juga memicu selisih. |
| `application_tables`, `user_triggers` | Jumlah tabel biasa berbeda dari 23 atau trigger noninternal berbeda dari 5. |
| `private_grant_violations` | Ditemukan grant schema ke PUBLIC; akses schema `USAGE` atau `CREATE` yang efektif untuk `anon`, `authenticated`, atau `service_role`; grant relasi/kolom ke PUBLIC; atau hak relasi, kolom, dan sequence yang efektif bagi salah satu role API tersebut. Hak yang diwariskan dapat dihitung walaupun grant langsung sudah dicabut oleh DDL kanonik. |

ACL fungsi dan ownership tidak diperiksa langsung oleh assertion lama. Default ACL baru bisa memicunya bila menghasilkan grant yang tercakup di atas. `piketopt_meta` belum dibuat ketika assertion tersebut berjalan. V1 memiliki pesan berbeda untuk pelanggaran grants yang baru muncul setelah pembuatan ledger.

## Temuan dan perbaikan

- V1 berhasil di PostgreSQL 17.12 lokal dengan konfigurasi standar. Katalog v1 dari DDL yang sama pada PostgreSQL 16.2 dan 17.12 tidak berbeda. Versi mayor saja belum menjelaskan kegagalan.
- Pesan v1 yang sama direproduksi secara terpisah dengan sesi `quote_all_identifiers=on` dan dengan default grant tabel ke role perantara yang diwarisi `authenticated`. Kedua percobaan v1 berakhir tanpa skema PiketOpt. Project hosted belum diketahui mengalami salah satu kondisi tersebut.
- Sumber publik Supabase menunjukkan default grants pada schema `public` dan konfigurasi inheritance untuk role API. Itu tidak menentukan default ACL atau graf membership proyek yang dilaporkan. [Inisialisasi Supabase](https://github.com/supabase/postgres/blob/develop/migrations/db/init-scripts/00000000000000-initial-schema.sql) · [Inheritance role API](https://github.com/supabase/postgres/blob/develop/migrations/db/migrations/20230529180330_alter_api_roles_for_inherit.sql)
- V2 membandingkan properti katalog yang terstruktur untuk kolom, constraint, indeks, trigger, dan fungsi, termasuk validitas, RLS, kebijakan, FK, perilaku trigger, dan konfigurasi fungsi. Ekspresi SQL yang perlu dideparse tetap dibandingkan setelah pengaturan representasi yang relevan dipatok untuk transaksi. Kedua versi PostgreSQL diuji. Pemeriksaan tetap menghentikan migrasi bila ada perbedaan semantik atau representasi ekspresi yang belum didukung.
- V2 mencabut grant non-pemilik pada schema, tabel, kolom, sequence, dan fungsi yang baru dibuat di `piketopt` serta `piketopt_meta`. Ini termasuk default `EXECUTE` fungsi ke PUBLIC. Pemeriksaan selanjutnya menangkap sisa akses efektif dan role yang dapat diambil lewat `SET ROLE`, ownership, dan `MAINTAIN` pada PG17. Jika suatu role masih mendapat akses melalui hak global seperti `pg_read_all_data`, installer berhenti dan melakukan rollback. Singkirkan penyebabnya lewat perubahan proyek yang disetujui secara terpisah setelah diagnosis. Paket sendiri hanya mengelola ACL objek PiketOpt yang baru dan tidak mengubah default ACL global, membership role, atau schema lain. RLS tetap aktif.
- `backend.app.db.migrate()` dan langkah manual memakai advisory lock `60510001`, DDL kanonik, serta ledger `piketopt_meta.migrations(name)`. V2 menambahkan pemeriksaan dan pembatasan ACL khusus pemasangan melalui Dashboard. Migrator Python tetap seperti pada base dan mengenali entri yang ditulis v2. `01` menulis ledger setelah seluruh pemeriksaan lulus. Saat galat, DDL dan ledger berada di transaksi yang sama. V2 tidak menulis ledger CLI.
- `00b` merekonstruksi v1 dan mencatat hitungan serta selisih per objek, lalu me-rehearsal v2 dan berakhir dengan `ROLLBACK`. `before_acl` memperlihatkan role, hak yang sebenarnya, dan objek. Diagnostik tidak membaca data akun atau catatan siswa. `02` dan `06` memakai pemeriksaan v2 yang sama.

## Status hosted

Jalankan diagnostik dan tunggu hasilnya sebelum menyatakan penyebab pasti. Jika v2 lolos rehearsal, ulangi preflight, jalankan `01` v2 setelah persetujuan, lalu verifikasi setiap baris `02`. Berhenti pada tahap skema. [Panduan dan kondisi berhenti](../../docs/phase6_3a_manual_supabase_setup.md)

## Hasil pengujian lokal v2.0.0

| Lingkungan | Hasil aktual |
| --- | --- |
| PostgreSQL 16.2 | Suite Python lengkap lulus, 104 tes. Mencakup semua 99 tes sebelumnya dan 5 tes tambahan. Ada tiga peringatan dependensi Starlette/Pydantic. |
| PostgreSQL 17.12 | Sembilan tes paket SQL lulus pada PostgreSQL Debian 17.12 melalui Unix socket. Paket yang diuji sama dengan paket PostgreSQL 16.2. |
| Frontend | `npm run typecheck` lulus, 9 tes unit lulus, build produksi lulus, dan 1 skenario Playwright lokal lulus. |
| Reproduksi v1 asli | Dua percobaan terpisah di PG17.12 memunculkan `P0001` dan baris 410 pada blok PL/pgSQL, identik dengan pesan hosted. Pemeriksaan katalog setelah kedua kegagalan menunjukkan kedua skema tidak ada. |
| Keamanan dan rollback | Diagnostik mengembalikan skema dan tidak membuat ledger permanen. Diuji pencabutan grant tabel, sequence, dan fungsi yang diwariskan, preservasi default ACL skema lain, penolakan role dengan `pg_read_all_data`, drift FK, serta pemasangan oleh peran pemasang dengan hak CREATE pada database tanpa superuser. |

Test suite menggunakan cluster sekali pakai dan melepas `DATABASE_URL` serta `PIKETOPT_TEST_DSN` dari proses. PostgreSQL 17.12 diuji dengan `PIKETOPT_MANUAL_PG_BIN` menunjuk direktori biner lokal. Data dan akun yang dipakai tes adalah fixture lokal. Pada tahap v2 tidak ada koneksi TCP atau penulisan ke proyek hosted.
