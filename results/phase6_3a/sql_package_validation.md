# Penutupan Phase 6.3A · Setup manual Supabase

Branch lokal `phase-6.3a` memakai base `4f8dcbc3cab7f2a9f5430ea931206f0491176d74` dari `origin/main`, hasil merge PR #3 yang memuat implementasi Phase 6.2 `589e80826185a92a5ac1ffc519d36ebc4a8346b3`. Seluruh implementasi dan artefak riset dari base tetap tersedia. Migrasi asli, importer, data, dan aplikasi frontend/backend tidak diubah oleh paket.

## Hasil hosted · GO untuk setup database

Pemilik proyek `lfgwrosendlnlqpznypr` melaporkan telah menyelesaikan pemasangan skema, impor dataset sintetis, provisioning dua akun demo, dan pengaitan profil melalui Dashboard dengan paket SQL **v2.0.2**. Hasil berikut berasal dari validasi SQL final yang dilaporkan pengguna. Finalisasi ini menggunakan hasil tersebut tanpa menjalankan ulang SQL hosted.

| Pemeriksaan hosted | Hasil yang dilaporkan |
| --- | --- |
| Validasi SQL final | **72 dari 72 PASS**, 0 STOP |
| Skema | 23 tabel aplikasi, 5 trigger noninternal |
| Akses privat | 0 pelanggaran grants |
| Ledger aplikasi | `202612120001_backend.sql` tercatat |
| Santri sintetis, komitmen disetujui, dan membership | Masing-masing 98 |
| Slot reguler dan kebutuhan petugas | 24 slot, 46 petugas |
| Ketersediaan | 2.352 baris |
| Tugas dan kapasitas Roan | 44 tugas, kapasitas 98 |
| Pelaksanaan historis | 583 kejadian |
| Pemeriksaan isi dataset | Seluruh checksum cocok |
| Profil aplikasi | 2 profil tertaut, terdiri dari 1 ADMIN sintetis aktif dan 1 STUDENT sintetis aktif dengan komitmen disetujui |

### Penyelesaian kendala

- Validasi migrasi awal menggabungkan selisih katalog dan grants dalam satu exception. v2.0.0 menambahkan diagnostik per objek, perbandingan katalog terstruktur, serta validasi keamanan sebelum ledger dicatat. [Perbaikan validasi](schema_validation_v2.md)
- Diagnostik berbasis tabel temporer menghasilkan `42P01` di SQL Editor. v2.0.1 menggantinya dengan satu blok yang mengembalikan laporan JSON melalui `P6302: PIKETOPT_DIAGNOSTIC_COMPLETE` setelah rollback. Pengguna berhasil menerima laporan hosted dari blok tersebut. [Hotfix diagnostik](schema_diagnostic_v2_0_1.md)
- Diagnostik hosted mengonfirmasi perbedaan CRLF/LF pada isi `guard_commitment()` dan `immutable_record()`. v2.0.2 membandingkan isi kedua fungsi setelah menormalkan pasangan CRLF ke LF, dengan definisi dan properti lain tetap diperiksa. [Hotfix akhir baris](schema_crlf_v2_0_2.md)
- Pengaitan profil memakai salinan privat `05_link_auth_profiles.sql`. Penggantian placeholder UUID dilakukan pada dua deklarasi `admin_uuid` dan `student_uuid` saja. Sentinel nol di blok pemeriksaan tetap dipertahankan. Validasi final mengonfirmasi kedua profil tertaut. [Panduan pengaitan](../../docs/phase6_3a_manual_supabase_setup.md)
- SQL Editor menampilkan `relation "complexes" does not exist` saat eksekusi migrasi dan saat eksekusi seed. Validasi berikutnya yang dijalankan secara terpisah mengonfirmasi bahwa skema dan entri ledger tersimpan, serta data dan checksum seed cocok. Penyebab pesan SQL Editor belum diketahui.

**Kesiapan deployment.** Phase 6.3A berstatus GO untuk instalasi database manual dan pengaitan profil. Koneksi FastAPI hosted, TLS, login nyata, refresh sesi, serta otorisasi API dan alur browser tetap menjadi pekerjaan Phase 6.3B–6.3C. [Handoff deployment](../../docs/phase6_3b_deployment_handoff.md)

## Pengujian paket lokal

Paket diuji pada PostgreSQL 16.2 yang dibuat ulang untuk pengujian, melalui Unix socket. `DATABASE_URL` dan `PIKETOPT_TEST_DSN` dilepas dari proses pengujian. Database referensi dibuat terpisah dengan `backend.app.db.migrate()` dan `scripts.import_demo_data.seed()`. Tiga UUID sintetis di tabel lokal `auth.users` dipakai untuk menguji referensi dan penolakan konflik. Fixture Auth berada di kode tes, di luar paket SQL dashboard.

| Pemeriksaan | Hasil |
| --- | --- |
| Ketujuh file | Dieksekusi dengan `psql -X -v ON_ERROR_STOP=1`. Semua pemeriksaan validasi pada pemasangan bersih lulus. |
| Definisi skema | Manifest katalog PiketOpt cocok dengan migrasi kanonik. Terverifikasi 23 tabel, 23 PK, 40 FK, 96 constraint total, 43 indeks, dua fungsi, dan lima trigger noninternal. |
| RLS dan grants | RLS aktif pada 23 tabel. `02` mendeteksi penonaktifan RLS dan grant tingkat kolom yang sengaja dimasukkan pada fixture. Query langsung sebagai `authenticated` ditolak. |
| Integritas data | Snapshot semua kolom dari semua 23 tabel sama dengan referensi Python setelah impor. JSONB dan waktu diuji sebagai nilai PostgreSQL. Membership dengan ID santri yang tidak valid ditolak. `04` memakai checksum isi tabel dan memeriksa total serta relasi. |
| Repetisi dan data yang sudah ada | `01` menolak pemasangan ulang. `03` dapat diulang dengan isi seed yang persis sama dan menolak seed parsial atau bentrok. Profil yang sama dapat ditautkan ulang. UUID kosong, Auth ID tak dikenal, ID santri tidak memenuhi syarat, dan konflik profil ditolak. |
| Rollback | Galat yang disuntik sebelum commit mengembalikan seluruh schema atau seluruh seed pada database uji masing-masing. |
| Ledger | `01` mencatat `202612120001_backend.sql` hanya setelah perbandingan skema dan grants lulus. Migrator Python dapat dijalankan sesudahnya tanpa mengulang DDL. Benturan versi di ledger CLI ditolak. Entri CLI untuk versi berbeda tetap utuh. |

## Isi sintetis yang diverifikasi

| Data | Jumlah |
| --- | ---: |
| Semester aktif `2026-GENAP` | 1 |
| Kompleks | 5 |
| Santri sintetis dan membership | 98 masing-masing |
| Komitmen disetujui | 98 |
| Slot reguler | 24 |
| Komitmen terbesar pada satu slot | 5 |
| Pekan input | 1, yakni pekan 5 |
| Ketersediaan pekan 5 | 2.352 |
| Baris kebutuhan reguler pekan 5 | 24 |
| Total kebutuhan petugas reguler pekan 5 | 46 |
| Katalog tugas dan baris tugas Roan pekan 5 | 44 masing-masing |
| Peserta Roan berstatus `TERSEDIA` | 98 |
| Total kapasitas Roan `AKTIF` | 98 |
| Penggabungan tugas Roan | 0 |
| Pelaksanaan historis sintetis terkonfirmasi | 583 |
| Jadwal, penugasan, izin, atau pelaksanaan operasional | 0 |

Distribusi kompleks adalah AB Atas 24, AB Bawah 17, DS Atas 26, DS Bawah 14, dan NI 17. Distribusi sejarah pekan 1–4 adalah 146, 146, 146, dan 145. Importer hanya mengambil riwayat sebelum pekan target yang telah dikonfirmasi. File validasi ini ditujukan untuk keadaan awal setelah setup. Perubahan operasional yang sah dapat mengubah hasil hitungan atau checksum dari patokan awal.

## Regresi paket v2.0.2

Seluruh 115 tes Python lulus kembali dalam 62,13 detik pada finalisasi, dengan satu peringatan deprecation Starlette/httpx. Pengujian mencakup paket v2.0.2 dan memakai database lokal sekali pakai. [Laporan pengujian awal](test_report.txt) · [Regresi v2.0.2](schema_crlf_v2_0_2.md)
