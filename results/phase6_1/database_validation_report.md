# Validasi database Phase 6.1

Validasi awal memakai PostgreSQL 16.2 lokal dari `pgserver` melalui psycopg. Migrasi dijalankan dua kali pada database sementara. Pengujian tambahan membuat role `anon`, `authenticated`, dan `service_role` sebelum migrasi untuk memeriksa pencabutan akses schema.

| Indikator | Hasil yang diverifikasi |
| --- | --- |
| Skema | 23 tabel PostgreSQL, 96 constraint tercatat di `pg_constraint` |
| Akses | RLS aktif pada 23 tabel, tanpa privilege USAGE schema `piketopt` pada tiga role klien yang diuji |
| Demo | `2026-GENAP`, minggu 5, 98 santri, 583 eksekusi historis terminal, 0 jadwal operasional tepat setelah impor |
| Idempotensi | Impor dua kali mempertahankan jumlah santri dan histori |
| Feasibility | 24 slot Reguler dalam konteks yang layak. Roan layak dengan 98 peserta dan 98 kapasitas aktif. |
| Integritas | FK invalid dan duplikasi pengajuan ditolak. Kegagalan dalam transaksi membatalkan sisipan sebelumnya. UPDATE snapshot dan histori terminal ditolak. |
| Konkurensi | Dua review untuk kursi kelima menghasilkan satu persetujuan dan satu konflik. Dua apply atas pratinjau yang sama menghasilkan satu revisi dan satu konflik. |
| Pengarsipan | Aktivasi semester baru mengarsipkan semester demo. Optimasi semester lama ditolak dan histori baru dimulai tanpa kontribusi dari semester lama. |

Validasi ini mencakup engine PostgreSQL dan aturan aplikasi. Data API Supabase yang di-host tidak dihubungi. Untuk mengulang pemeriksaan nonmutasi, jalankan `python -m scripts.validate_database --semester 2026-GENAP --week 5` setelah migrasi dan seed pada database demo.

Service Compose `postgres:16` yang diuji melaporkan versi 16.16. Smoke API pada service tersebut berhasil, dan validasi database setelah membuat ulang service mengonfirmasi kembali 23 tabel ber-RLS, 98 santri serta 583 histori demo.
