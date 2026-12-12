# Phase 6.3A v2.0.2 · Normalisasi akhir baris fungsi

Base `phase-6.3a` pada commit `9cde03e`. Hasil diagnostik hosted v2.0.1 yang diberikan pengguna mengonfirmasi bahwa `piketopt.guard_commitment()` dan `piketopt.immutable_record()` berbeda hanya pada akhir baris isi fungsi. PostgreSQL menyimpan CRLF dari input hosted di `pg_proc.prosrc`, sementara manifest memakai LF. Dua fungsi menghasilkan empat selisih karena setiap nilai yang tidak sama muncul satu kali dari masing-masing arah perbandingan katalog. Semua properti fungsi lain serta pemeriksaan tabel, kolom, constraint, indeks, relasi, trigger, dan akses privat sudah lulus dalam laporan hosted tersebut.

## Koreksi

- Query katalog bersama menormalkan pasangan CRLF menjadi LF hanya pada isi kedua fungsi PL/pgSQL kanonik tanpa argumen. Manifest harapan dan katalog aktual menggunakan query yang sama. Pemeriksaan historis v1 di diagnostik menerapkan aturan yang sama pada bagian isi dari definisi hasil deparse. Generator menyandikan nilai harapan multibaris sehingga akhir baris fisik pada SQL tidak mengubah nilai acuannya saat ditempel.
- Transformasi hanya berlaku pada fingerprint, tanpa mengubah DDL kanonik, nilai literal dalam fungsi, tanda CR yang berdiri sendiri, spasi, atau bidang lain dari fingerprint. Generator memeriksa bahwa kedua isi kanonik tidak mengandung konstruksi yang berpotensi membuat baris sebagai bagian dari nilai literal. Perubahan ke definisi dengan sintaks tersebut harus ditinjau sebelum paket diregenerasi.
- `00b_schema_diagnostics.sql`, `01_schema_migration.sql`, `02_schema_validation.sql`, dan `06_final_validation.sql` menggunakan pembanding yang diperbarui. Preflight, seed, validator seed, dan pengaitan profil tetap sama. Aturan ACL, RLS, constraint, trigger, transaksi, dan pencatatan ledger tidak berubah.
- Paket didistribusikan sebagai UTF-8 tanpa BOM dengan LF. Normalisasi menjaga kompatibilitas ketika editor atau clipboard mengirim keseluruhan skrip dengan CRLF.

## Cara membaca hasil

Pada diagnostik v2.0.2, cari `P6302: PIKETOPT_DIAGNOSTIC_COMPLETE`. Berdasarkan hasil hosted yang dikirim pengguna, `catalog_function` diharapkan `PASS` dengan nol selisih, `private_grant_violations` `PASS` dengan nol pelanggaran, `application_tables` bernilai 23, dan `user_triggers` bernilai 5. Kedua flag `v2_passed` dan `rollback_verified` diharapkan `true`. Status proyek hosted baru diketahui setelah pengguna menjalankan dan meninjau paket ini di Dashboard. [Panduan percobaan ulang yang aman](../../docs/phase6_3a_manual_supabase_setup.md)

## Hasil pengujian lokal

| Pemeriksaan | Hasil |
| --- | --- |
| Reproduksi pada PostgreSQL 17.12 | Dengan payload diagnostik utuh yang dikonversi ke CRLF melalui Psycopg, v2.0.1 memberi empat selisih katalog dari dua fungsi dan `v2_passed: false`. Dengan v2.0.2, selisih menjadi nol, `v2_passed: true`, dan `rollback_verified: true`. Kedua skema tetap tidak ada. |
| PostgreSQL 16.2 | Suite lengkap lulus, 115 tes, meliputi seluruh 108 tes sebelumnya dan 7 tes tambahan. Satu peringatan deprecation dependensi Starlette/httpx. |
| PostgreSQL 17.12 | Seluruh 20 tes paket SQL lulus. |
| Matriks paket lengkap | Pada kedua versi PostgreSQL, preflight, diagnostik, installer, validator skema, seed uji, validator seed, pengaitan dua profil uji, dan validator akhir lulus dengan seluruh payload CRLF melalui `psql` dan Psycopg. Pengujian Psycopg juga memastikan CRLF benar-benar tersimpan di `pg_proc.prosrc`. Data dan akun uji berada di database lokal sekali pakai. |
| Ketatnya pemeriksaan | LF harapan/CRLF aktual, CRLF harapan/LF aktual, dan akhir baris campuran lulus. Perubahan logika, `SECURITY DEFINER`, dan CR tunggal pada literal ditolak serta tidak meninggalkan skema atau ledger. Pembuatan paket menolak isi kanonik yang membutuhkan tinjauan atas literal multibaris. |
| Artefak | Delapan file SQL diverifikasi sebagai UTF-8 tanpa BOM dan LF. Isi migrasi kanonik dan komponen aplikasi tetap sama dengan base. |

Tidak ada koneksi atau perubahan pada database hosted selama penyiapan hotfix.
