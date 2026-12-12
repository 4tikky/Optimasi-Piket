# Phase 6.3A · Setup manual PiketOpt di Supabase

Paket ini menyiapkan basis data demo PiketOpt melalui **Dashboard → SQL Editor**. Gunakan proyek yang sudah ada, dengan referensi **`lfgwrosendlnlqpznypr`**. Semua penulisan di proyek hosted dilakukan oleh pemilik proyek setelah persetujuan untuk setiap langkah. Siapkan waktu ketika belum ada aplikasi yang menulis ke basis data.

Pakai paket **Phase 6.3A v2.0.2**. Laporan hosted v2.0.1 mengonfirmasi bahwa `guard_commitment()` dan `immutable_record()` berbeda hanya pada akhir baris CRLF versus LF. Paket didistribusikan sebagai UTF-8/LF dan dapat diperiksa ketika editor atau clipboard Windows mengubah payload menjadi CRLF.

**Status proyek terpilih:** pemilik proyek melaporkan setup selesai dan validasi SQL lulus 72/72. Gunakan prosedur di bawah sebagai referensi untuk instalasi baru yang disetujui. Untuk proyek yang sudah terpasang, mulai dari [laporan penutupan](../results/phase6_3a/sql_package_validation.md) dan [handoff deployment](phase6_3b_deployment_handoff.md).

[Paket SQL](../supabase/manual_setup/) · [Hotfix dan hasil v2.0.2](../results/phase6_3a/schema_crlf_v2_0_2.md) · [Dashboard proyek](https://supabase.com/dashboard/project/lfgwrosendlnlqpznypr)

## 1. Pastikan proyek dan paparan schema

1. Buka Supabase Dashboard, pilih organisasi dan proyek yang sudah ada, lalu cocokkan referensi pada URL Dashboard dan **Project Settings → General**. Referensi harus persis `lfgwrosendlnlqpznypr`. Konfirmasikan URL Auth `https://lfgwrosendlnlqpznypr.supabase.co`. Jika proyek atau cabang database berbeda, berhenti.
2. Periksa **Project Settings → Data API → Exposed schemas**. Jika label menu telah berpindah, cari **Data API** di pengaturan proyek. Pastikan daftar tersebut dan **Extra search path**, bila ditampilkan, tidak memuat `piketopt` atau `piketopt_meta`. Periksa kembali setelah setup. Aplikasi memakai FastAPI untuk mengakses data privat. Pertahankan RLS dan pencabutan grants pada peran API.
3. Buka **SQL Editor → New query** untuk tiap file. Tempel seluruh isi satu file dan jalankan tanpa menyeleksi potongan teks. Pertahankan pembatas transaksi asli pada file yang memilikinya. `00b` v2.0.2 berisi satu blok `DO` yang mengelola rollback sendiri. Gunakan peran pengelola basis data proyek yang dapat membuat skema dan membaca katalog serta tabel yang diperiksa. Simpan hasil validasi di tempat privat.

## 2. Jalankan diagnostik hotfix dari SQL Editor

1. Buka SQL Editor proyek `lfgwrosendlnlqpznypr` dan gunakan peran yang sama dengan preflight, yaitu `postgres`. Buat kueri baru. Jika sesi yang dipakai masih melaporkan transaksi aborted, jalankan `ROLLBACK;` sebagai kueri tersendiri sebelum mencoba lagi.
2. Jalankan ulang `00_preflight.sql`. Hasil yang diharapkan adalah `CLEAR_FRESH_INSTALL`, `auth_users=PRESENT`, `database_create=true`, serta `piketopt` dan `piketopt_meta` berstatus `ABSENT`. Jika ada skema atau ledger PiketOpt, berhenti dan tinjau keadaan database.
3. Buat kueri baru. Tempel seluruh **`00b_schema_diagnostics.sql` v2.0.2**, termasuk deklarasi di awal dan `END $piketopt_diagnostics$;` di akhir. Klik **Run** tanpa menyeleksi sebagian teks. Jangan tambahkan `BEGIN`, `COMMIT`, `ROLLBACK`, atau `SELECT` pembungkus.
4. Salin JSON setelah **`P6302: PIKETOPT_DIAGNOSTIC_COMPLETE`** dari pesan di panel hasil. Jika panel hanya mencantumkan teks tanpa kode, cari penanda yang sama. Pesan ini sengaja dipakai untuk mengirim laporan sesudah rollback. Hasil yang diharapkan memuat `"rollback_verified": true` dan `"v2_passed": true`. Baris `v2` untuk `catalog_function` serta `private_grant_violations` harus `PASS` dengan `actual="0"`. `application_tables` harus `PASS` dengan `actual="23"`, dan `user_triggers` harus `PASS` dengan `actual="5"`. Baca `rows` tahap `v1_detail`, `before_acl`, `v2`, dan `v2_detail`, termasuk `expected` serta `actual`. `v2_passed: false` atau `STOP` di tahap v2 memerlukan peninjauan. Jika muncul pesan lain tanpa penanda, berhenti dan simpan pesan tersebut.
5. Jika UI memotong JSON, ubah hanya tiga pengaturan di bagian `DECLARE`. Mulai dengan `report_stage text := 'v2';`, `page_offset integer := 0;`, dan `page_size integer := 5;`. Jalankan lagi blok utuh, lalu naikkan offset menjadi 5, 10, dan seterusnya hingga seluruh `matching_rows` tersalin. Jika masih terpotong, kecilkan `page_size` menjadi 1 dan naikkan offset satu per satu. Ulangi untuk tahap lain yang diperlukan, terutama `v1_detail`, `before_acl`, dan `v2_detail`. Untuk mengambil semua tahap secara berhalaman, biarkan `report_stage := NULL`. Filter halaman hanya mengubah keluaran. Status `v2_passed` tetap mencakup seluruh pemeriksaan v2.
6. Jalankan ulang `00_preflight.sql` sebagai kueri terpisah. Pastikan kedua skema masih `ABSENT`, dan simpan hasilnya bersama JSON. Jika status berbeda atau JSON terpotong sehingga hasil belum bisa diperiksa, berhenti untuk peninjauan.

### Coba ulang migrasi skema setelah diagnostik lulus

1. Setelah `00b` v2.0.2 lulus, preflight konfirmasi kembali kosong, dan percobaan ulang disetujui, tempel seluruh `01_schema_migration.sql` v2.0.2 di kueri baru. Pertahankan `BEGIN` dan `COMMIT` dari file. Tunggu hasil `schema_installed` untuk `202612120001_backend.sql`. Jika pesan hanya menunjukkan galat atau status transaksi belum jelas, simpan detail dan jalankan `00_preflight.sql` untuk memeriksa keadaan sebelum tindakan lain.
2. Jalankan seluruh `02_schema_validation.sql` dari paket v2.0.2. Semua baris harus `PASS`, termasuk `catalog_function`, 23 tabel, 5 trigger noninternal, nol pelanggaran grants, satu entri ledger aplikasi, dan nol benturan versi CLI.
3. Periksa lagi bahwa `piketopt` dan `piketopt_meta` tidak tercantum dalam **Data API → Exposed schemas**. Berhenti pada validasi skema dan tinjau hasil sebelum menyetujui tahap berikutnya. Untuk validasi akhir pada tahap yang telah disetujui terpisah, gunakan `06_final_validation.sql` v2.0.2.

### Referensi pemasangan lengkap

| File | Tindakan dan hasil yang diharapkan | Kondisi berhenti |
| --- | --- | --- |
| `00_preflight.sql` | Jalankan read-only. Periksa nama basis data, peran, versi PostgreSQL, `database_create=true`, `auth_users=PRESENT`, status skema, ringkasan ledger, RLS, grants, dan jumlah data PiketOpt yang terlihat. `potential_conflict` harus `CLEAR_FRESH_INSTALL` atau `CLEAR_UNRELATED_CLI_LEDGER`. Auth dan ledger CLI milik Supabase dapat tersedia di proyek yang belum pernah memasang PiketOpt. | Berhenti jika ada `STOP_*`, tabel/data aplikasi yang sudah ada, versi CLI target, ledger yang tidak dapat dibaca, peran yang tidak sesuai, atau indikasi schema terekspos. Jika sudah ada instalasi yang diharapkan, mulai investigasi dengan `02` dan bagian rekonsiliasi. |
| `01_schema_migration.sql` | Setelah menyetujui perubahan schema, jalankan satu transaksi. Hasil `schema_installed` menampilkan `202612120001_backend.sql`. SQL memakai isi migrasi kanonik lengkap, memeriksa katalog/grants, lalu mencatat satu entri ledger aplikasi sebelum commit. | Berhenti jika ada galat, indikasi rollback, perbedaan katalog, schema/ledger lama, atau status transaksi yang tidak jelas. Jalankan ulang `00` dan `02` untuk mengetahui keadaan sesungguhnya sebelum melakukan tindakan lain. Jangan mengulang `01` setelah berhasil. |
| `02_schema_validation.sql` | Jalankan read-only. Semua baris harus `PASS`. Periksa 23 tabel, lima trigger noninternal, definisi kolom/constraint/indeks/fungsi, RLS, nol pelanggaran grants, satu entri ledger aplikasi, dan nol entri CLI untuk versi yang sama. | Berhenti jika ada `STOP`, pesan galat, atau output kosong. Jika ada perbedaan katalog, gunakan hasil diagnostik dan laporan v2 untuk mengidentifikasi objek dan definisinya. |
| `03_seed_synthetic_data.sql` | Setelah menyetujui impor demo, jalankan sebagai satu transaksi. Hasil `seed_verified` menunjukkan 98 santri dan 583 pelaksanaan historis. Pada pengulangan dengan data seed yang identik, jumlah tetap sama dan isi seed tetap utuh. | Berhenti jika ada data operasional, data campuran atau berbeda, galat, batas ukuran editor, atau penyelesaian transaksi belum jelas. Pertahankan data yang ada dan verifikasi dengan `04`. |
| `04_seed_validation.sql` | Jalankan read-only. Semua baris harus `PASS`. Cocokkan semester, hitungan dan checksum isi tabel, distribusi kompleks, komitmen, kapasitas, input pekan 5, dan sejarah pekan 1–4. | Berhenti jika ada `STOP`, pesan galat, atau output kosong. Selidiki perbedaan sebelum membuat akun. |
| `05_link_auth_profiles.sql` | Setelah membuat dua akun melalui Dashboard dan mendapat persetujuan untuk kedua UUID, ikuti bagian pengaitan di bawah. Hasil `profiles_linked` menunjukkan satu ADMIN dan satu STUDENT. | Berhenti jika UUID tidak ditemukan, ada profil di luar pasangan yang disetujui, identitas bentrok, santri tidak memenuhi syarat, atau peran SQL tidak dapat mengambil kunci baris pada Auth. Pertahankan profil yang sudah ada. |
| `06_final_validation.sql` | Jalankan read-only. Semua baris harus `PASS`, termasuk dua profil sintetis aktif yang cocok dengan Auth, tepat satu ADMIN, satu STUDENT dengan komitmen aktif, serta seluruh pemeriksaan schema, data, dan ledger. Ulangi pemeriksaan **Exposed schemas**. | Selidiki semua `STOP` dan galat sebelum handoff. Setelah ada perubahan operasional, pemeriksaan seed awal dapat melaporkan perbedaan yang sah. |

Jika Dashboard hanya menampilkan konfirmasi transaksi, gunakan file validasi read-only berikutnya untuk memastikan keadaan database. Untuk menjalankan laporan baca di editor yang tidak menampilkan hasil `SELECT` saat diikuti `COMMIT`, jalankan paket melalui `psql` dan simpan keluaran secara privat. Jangan membuka langkah penulisan berikutnya sebelum hasil validasi lengkap.

### Jika seed terlalu besar untuk SQL Editor

Seed berukuran sekitar 513 KB. Gunakan mesin yang berwenang dan dapat mencapai **Session Pooler port 5432**. Siapkan `DATABASE_URL` privat melalui pengelola secret, verifikasi proyek/host, dan gunakan `sslmode=verify-full` serta CA tepercaya. Pastikan fail-fast dan batas transaksi asli dipertahankan. Jangan pecah impor menjadi beberapa transaksi independen.

Di konfigurasi libpq privat, siapkan service `piketopt_approved_session` dengan host pooler yang disetujui, port 5432, nama database dan pengguna dari Dashboard, `sslmode=verify-full`, serta `sslrootcert` yang sesuai. Gunakan `PGSERVICEFILE` untuk menunjuk konfigurasi service dan `PGPASSFILE` untuk berkas password yang diproteksi. Keduanya berasal dari penyimpanan privat. Dari root repositori atau root ZIP yang diekstrak, jalankan:

```bash
psql "service=piketopt_approved_session" -X -v ON_ERROR_STOP=1 -f supabase/manual_setup/03_seed_synthetic_data.sql
psql "service=piketopt_approved_session" -X -v ON_ERROR_STOP=1 -f supabase/manual_setup/04_seed_validation.sql
```

Gunakan shell tanpa tracing. Simpan log secara privat. Jika akses Session Pooler belum tersedia dari mesin tersebut, berhenti dan pertahankan status setup saat ini.

## 3. Buat dan kaitkan dua akun Auth

1. Setelah `04` lulus, buka **Authentication → Users → Add user → Create new user**. Buat satu akun demo milik pengurus dan satu akun demo milik santri uji dengan alamat yang disetujui dan dapat dikendalikan. Atur verifikasi email sesuai kebijakan proyek. Simpan kata sandi unik dalam pengelola secret. Jangan pakai kontak santri nyata.
2. Pada daftar/panel akun, salin **User UID** kedua akun. Cocokkan tiap UUID dengan akun yang telah disetujui. Gunakan satu salinan lokal privat `05_link_auth_profiles.sql` dan isi deklarasi `admin_uuid` serta `student_uuid`. Isi `approved_student` dengan ID yang telah disetujui, misalnya `S001`. Ganti hanya dua nilai UUID pada bagian `DECLARE` dan pertahankan sentinel di dalam bagian validasi dan pertahankan template repositori tanpa UUID nyata. Hindari menyimpan kueri berisi UUID nyata di folder SQL bersama.
3. Jalankan salinan tersebut di SQL Editor setelah persetujuan. Pemetaan memakai `piketopt.profiles.subject`, `role`, dan `student_id`. Akun ADMIN memakai `student_id=NULL`. Akun STUDENT memerlukan santri sintetis aktif dengan membership semester `2026-GENAP` dan komitmen yang disetujui. SQL membaca `auth.users` dan mengambil kunci baris untuk mencegah penghapusan paralel selama pengaitan. Hak baca dan hak yang diperlukan untuk `FOR KEY SHARE` harus sudah tersedia bagi peran pengelola. Jika akses tersebut gagal, hentikan pengaitan untuk ditinjau pemilik proyek.
4. Peran aplikasi berasal dari tabel profil privat. Jangan menempatkan peran tepercaya pada metadata pengguna yang bisa diubah klien. Seluruh pembuatan akun dilakukan lewat Dashboard Auth. Jalankan `06`, periksa paparan schema, lalu simpan hasilnya secara privat.

## 4. Ledger migrasi dan rekonsiliasi

Paket ini memakai ledger yang dibaca oleh `backend.app.db.migrate()` yaitu `piketopt_meta.migrations(name)`. `01` memakai advisory lock `60510001`, menjalankan definisi asli, mencabut ACL non-pemilik pada objek PiketOpt yang baru dibuat, memvalidasi katalog serta akses efektif, lalu merekam nama file dalam transaksi yang sama. `supabase_migrations.schema_migrations` tetap menjadi urusan CLI untuk migrasi lain. Untuk migrasi ini, jalankan langkah Dashboard tersebut sekali dan simpan satu sumber kebenaran di ledger aplikasi. Jangan menjalankan `supabase db push` yang memuat migrasi ini setelah instalasi Dashboard.

Jika `00` menemukan schema atau ledger PiketOpt, lakukan rekonsiliasi sebagai perubahan terpisah dan disetujui:

1. Jalankan `02` dengan peran pemilik. Catat status `application_ledger` dan `cli_version_collision_or_invalid`. Tinjau grant dan katalog. Cocokkan versi dengan file kanonik asli. Jika definisi berbeda, ledger tidak terbaca, entri lain tidak dikenal, atau hasil meragukan, berhenti dan minta pemilik menentukan pemulihan. Jangan catat migrasi secara spekulatif.
2. Jika katalog cocok, ledger aplikasi sudah berisi tepat `202612120001_backend.sql`, dan CLI tidak mencatat versi tersebut, instalasi untuk Python konsisten. Jangan terapkan kembali `01`.
3. Jika schema cocok persis, CLI tidak mencatat versi, dan ledger aplikasi benar-benar belum ada atau tabel validnya kosong, sepakati pemulihan ledger. Dalam satu transaksi pemilik yang direviu, ambil `pg_advisory_xact_lock(60510001)`, ulangi verifikasi schema dan kedua ledger di dalam transaksi, buat hanya objek ledger yang terbukti belum ada sesuai `backend/app/db.py`, cabut akses PUBLIC dan periksa grants klien, lalu masukkan tepat satu nilai `202612120001_backend.sql`. Commit hanya jika pemeriksaan lulus. Jalankan `02` kembali. Tahap ini tidak mengeksekusi ulang SQL aplikasi atau seed.
4. Jika CLI sudah mencatat `202612120001` atau dua ledger memuat versi yang sama, hentikan setup. Inventarisasi riwayat dan pilih satu pemilik migrasi bersama administrator. Jika beralih ke CLI di masa depan, verifikasi proyek tertaut, seluruh definisi dan ledger lalu rencanakan perpindahan pelacak secara terpisah. Jangan menjalankan migrator Python dan CLI terhadap versi ini secara paralel atau melakukan repair metadata di fase ini.

## 5. Handoff FastAPI Phase 6.3B

Siapkan konfigurasi di pengelola secret platform tujuan. Blok berikut memakai nilai contoh untuk rahasia dan origin.

```dotenv
APP_ENV=production
DATABASE_URL=<secure session pooler DSN>
SUPABASE_URL=https://lfgwrosendlnlqpznypr.supabase.co
SUPABASE_AUDIENCE=authenticated
CORS_ORIGINS=<future frontend origin>
OPTIMIZATION_TIMEOUT_SECONDS=90
```

- Ambil URI **Connect → Session Pooler** port **5432** untuk proyek yang sama. Lakukan percent-encoding pada kata sandi di URI. Pertahankan `sslmode=verify-full` dan gunakan `sslrootcert=system` pada libpq yang mendukungnya atau jalur CA tepercaya yang disetujui. Simpan DSN privat. Gunakan origin HTTPS frontend yang tepat, tanpa wildcard atau slash akhir.
- Pakai autentikasi JWT dengan JWKS dari URL proyek dan audience `authenticated`. Backend membaca role dari profil PiketOpt. FastAPI tidak memerlukan service-role key untuk verifikasi JWT.
- Pertahankan Session Pooler. Transaction Pooler port 6543 memerlukan pengujian kompatibilitas terpisah dengan Psycopg `prepare_threshold`, prepared statements, transaksi, dan kebutuhan migrasi. [Diagnosis jaringan terdahulu](../results/phase6_1_1/network_diagnostics.md)
- Phase 6.3B memverifikasi koneksi TLS dari host FastAPI, kesiapan API, login dua akun demo yang sudah tertaut, refresh token, JWKS, dan akses API per peran. Phase 6.3C menyelesaikan verifikasi CORS dan alur sesi browser dengan origin frontend yang disetujui. [Handoff deployment Phase 6.3B](phase6_3b_deployment_handoff.md)
