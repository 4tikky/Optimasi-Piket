# Smoke API Phase 6.1

Smoke memakai PostgreSQL nyata dan `FastAPI TestClient`. Dua akun masuk dengan JWT RS256 yang benar-benar ditandatangani. Resolver kunci dan jam WIB diinjeksi hanya dalam mode pengujian. Penerbit Supabase yang di-host, endpoint login eksternal, dan JWKS eksternal tidak digunakan. Proses anak GA menjalankan engine dan konfigurasi terpilih yang sebenarnya.

| Langkah | Hasil |
| --- | --- |
| 1–3 | Pengurus dan santri terautentikasi. Santri membaca komitmen sendiri. |
| 4–6 | Feasibility Reguler/Roan berhasil diperiksa. GA Reguler menghasilkan draf, metrik, dan 24 baris generasi termasuk generasi 0. |
| 7–8 | Pengurus menerbitkan v1. Santri melihat dan mengekspor penugasannya sendiri. Draf dan penugasan orang lain ditolak. |
| 9–11 | Pemilik mengirim izin tepat pada H-1 16.00 WIB. Pengurus menyetujui dan meminta daftar kandidat. |
| 12–14 | Pratinjau lokal mengubah satu posisi dengan nol perubahan yang dapat dihindari. Dua apply bersaing, satu berhasil menerbitkan v2. |
| 15–16 | Konfirmasi Reguler mencatat pelaksana aktual. Status pending dan absen tidak memberi beban. Pengganti menerima kredit, pemilik dengan izin tidak memperoleh prioritas absen, dan pengulangan konfirmasi tidak mencatat event terminal baru. |
| 17–19 | Pengajuan Roan tanpa izin provisional ditolak saat masih ada konfirmasi tertunda. Setelah Reguler terminal, GA Roan memakai beban aktual, menyimpan 301 baris generasi, terbit v1 dan menerima konfirmasi aktual. |
| 20–21 | Santri membaca histori yang dibatasi ke akun sendiri. Pengurus membaca fairness, metadata optimasi, dan statistik preservasi. |
| 22–23 | FastAPI dibuat ulang dengan koneksi baru. Jadwal Reguler/Roan, keputusan izin, dan histori aktual tetap tersedia. |

Skenario tambahan memeriksa batas waktu terlambat, penolakan izin, persetujuan lintas slot, invalidasi versi input pada draf dan preview, serta posisi yang dimulai sebelum apply. Lihat [laporan pytest](test_report.txt).

Smoke 23 langkah juga lulus secara terpisah dengan service database Compose `postgres:16`. Query setelah pengujian menemukan v0, v1, dan v2 untuk Reguler, v0 dan v1 untuk Roan, 47 event terminal operasional, serta satu event pending yang dipertahankan dalam audit. Waktu pencarian yang tercatat untuk seed 42 adalah 0,365 detik Reguler dan 2,176 detik Roan, dengan penalti langsung masing-masing 0,110619 dan 0,049816. Waktu tersebut hanya mencakup engine GA pada satu eksekusi, termasuk periode sintetis minggu 5.

Pengujian tambahan memakai HTTP JWKS lokal untuk memverifikasi jalur pengambilan public key tanpa resolver injeksi, termasuk cache JWKS dan penolakan issuer berbeda. Pada proses Uvicorn yang dijalankan terpisah, HTTP `/health`, `/ready`, dan `/openapi.json` berhasil, sedangkan `/api/v1/me` tanpa token menghasilkan 401. OpenAPI memuat 57 path.
