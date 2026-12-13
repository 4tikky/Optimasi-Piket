# Kesiapan rilis Phase 6.3C.1.2

**NO-GO untuk migrasi hosted.** Review awal menemukan cacat pada pengurangan kapasitas, integritas kelompok, riwayat setelah deaktivasi, dan validasi ulang minggu berjalan. Hotfix lokal ditinjau terpisah di `results/phase6_3c_1_2_hotfix/`. Inventaris hosted selesai via SQL Editor oleh operator. Backup produksi dan persetujuan rekonsiliasi masih tertunda. Review menggunakan implementasi remote `821129629e9e212a6aa30b2df502c81deb69d323`. Baseline produksi `3a8517ac0602d06d8b75b9b61a0e452ac4a1d372` tetap utuh.

## Validasi migrasi dan pemulihan

Migrasi `202612130001`, `202612130002`, lalu `202612130003` terurut lewat nama file. Runner memakai advisory transaction lock dan transaksi Psycopg bersama ledger. DDL, trigger dan catatan ledger di-rollback bersama pada kegagalan. Runner mempercayai nama ledger; preflight harus membandingkan terhadap schema yang diharapkan dan keputusan operator. CHECK NOT VALID melindungi tulis baru dan menjaga input lama. Trigger versi baru aktif setelah migrasi. Preflight melaporkan ACL efektif, termasuk akses lewat peran yang diwarisi, dan hak PUBLIC pada schema dan objek.

Rehearsal PostgreSQL 16.2 membuat backup custom `pg_dump` dari dua schema aplikasi, memulihkan dengan `pg_restore --exit-on-error --single-transaction` ke database baru, dan meng-upgrade hasilnya. R001 minggu 5 tetap tiga dan 583 eksekusi historis tetap ada. Paket Dashboard memberikan JSON berlabel P6312 dalam pengujian lokal. Backup serta restore produksi perlu dilakukan secara terpisah setelah perbaikan dan persetujuan.

## Langkah rilis

Gunakan inventaris baca-saja yang sudah diterima untuk meninjau usulan rekonsiliasi. Tahan perubahan sampai bukti hotfix ditinjau, rekonsiliasi disetujui, backup produksi berhasil dipulihkan di lingkungan uji, dan perubahan diotorisasi. Gladi lokal dapat memakai manifest sintetis dan test clock dari fixture. Aktivasi demo hosted serta deployment tetap menunggu persetujuan.

Pemeriksaan manifest demo lokal menunjukkan 98 anggota, 98 komitmen, 2.352 kombinasi ketersediaan per minggu, empat minggu dengan target 48 posisi, serta kapasitas Roan 98. Manifest disusun relatif terhadap tanggal gladi dan tidak memerlukan database. Tidak ada semester, akun demo, atau seed baru yang diaktifkan.
