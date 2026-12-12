# Kinerja baca-saja

Pengukuran dari Codex Cloud mencakup DNS, TLS, jaringan dan pemrosesan hingga header HTTP diterima. Pengamatan bersifat deskriptif dengan dua sampel pada endpoint utama. Keadaan idle dan waktu boot internal Railway tidak teramati, sehingga sampel pertama tidak dapat diklasifikasikan sebagai cold start terkonfirmasi.

| Endpoint publik | HTTP | Sampel 1 | Sampel 2 |
| --- | --- | ---: | ---: |
| GET /health | 200, 200 | 9.175 ms | 460 ms |
| GET /ready | 200, 200 | 2.185 ms | 2.104 ms |
| GET /api/v1/me tanpa token | 401, 401 | 528 ms | 598 ms |
| GET /docs | 200 | 470 ms | |
| GET /openapi.json | 200 | 714 ms | |
| GET /api/v1/me dengan token palsu | 401 | 478 ms | |
| OPTIONS origin produksi | 200 | 484 ms | |
| OPTIONS origin uji tak diizinkan | 400 | 464 ms | |

Latensi hosted untuk dasbor Pengurus, dasbor Santri, riwayat Santri, daftar data induk, dan metadata riset berstatus BLOCKED karena sesi demo privat tidak tersedia. CPU dan memori Railway tidak terukur dari luar. Audit hanya menjalankan pemeriksaan publik terbatas dan navigasi tanpa sesi.

Di fixture awal, dua GET overview pada dasbor Pengurus merujuk ke minggu yang sama. Permintaan pertama tanpa parameter memperoleh minggu default; hasilnya mengubah kunci TanStack Query, memicu GET kedua dengan `?week=5`. Perbaikan membuat Shell dan dasbor berbagi satu kunci saat minggu mengikuti server. Pilihan minggu eksplisit tetap memakai parameter. Matriks memuat dependensi per rute; panggilan jadwal dan analitik dengan filter berbeda disimpan bersama query string agar permintaan yang berbeda dapat ditinjau.
