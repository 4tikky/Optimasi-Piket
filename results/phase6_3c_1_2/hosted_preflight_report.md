# Preflight Supabase Phase 6.3C.1.2

**COMPLETED via Supabase SQL Editor oleh operator.** Hasil `P6312 PIKETOPT_READ_ONLY_PREFLIGHT_COMPLETE` dilaporkan pada 2026-12-13T11:10:08.629736+00:00 di PostgreSQL 17.12 dengan transaksi read-only dan isolasi repeatable read. Koneksi langsung Codex sebelumnya tertahan pada validasi DSN sebelum membuka sesi dan tidak diuji ulang.

| Inventaris | Hasil operator |
| --- | --- |
| Ledger | Hanya `202612120001_backend.sql` |
| Semester | `2026-GENAP`, 5 Januari–28 Juni 2026, sintetis, ENDED, masih berflag aktif dan enrollment terbuka, belum diarsipkan |
| Komitmen | 98 APPROVED dan satu PENDING di slot R001 pada semester berakhir |
| Jadwal dan optimasi | Dua draf Reguler versi 0, minggu 5, belum terbit dan sudah kedaluwarsa. Dua run COMPLETED terkait. Nol jadwal terbit. |
| Permintaan historis di atas dua | Satu baris R001, Senin 2 Februari 2026, minggu 5, tiga pekerja |
| Versi lama di atas dua | Kedua versi UAT yang kedaluwarsa memuat tiga pekerja untuk R001 |
| Pelaksanaan historis | 583 event impor historis terminal |
| Keamanan | RLS aktif pada 23 tabel aplikasi. Ledger privat walau RLS nonaktif. Nol hak PUBLIC atau peran klien efektif pada schema aplikasi dan metadata serta objek yang diperiksa. Peran anon, authenticated dan service_role tersedia. |

Hasil ini merupakan bukti inventaris operator sebelum migrasi. Tidak ada ID rekaman internal, informasi akun, atau kredensial yang disalin. Paket SQL yang sama telah menghasilkan transaksi read-only dan JSON DETAIL pada PostgreSQL lokal melalui Psycopg. Release tetap NO-GO sampai gate teknis, rekonsiliasi, backup produksi, dan otorisasi terpenuhi.
