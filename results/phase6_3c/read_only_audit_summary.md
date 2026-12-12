# Phase 6.3C.1 — Audit baca-saja

**Keputusan CONDITIONAL GO** untuk peninjauan perbaikan dan gladi lokal. Pemeriksaan alur login penuh, diagnosis dasbor Pengurus, dan penulisan operasional hosted menunggu verifikasi dan persetujuan terpisah.

Pemeriksaan publik Railway mendapati `/health`, `/ready`, `/docs` dan `/openapi.json` mengembalikan 200. API mengembalikan 401 untuk akses tanpa token dan token palsu. CORS mengizinkan origin produksi dan menolak origin uji. Browser Vercel mengalihkan rute terlindungi ke login tanpa sesi. Rute tak dikenal di root menerima 404 Vercel, sedangkan rute tak dikenal di bawah prefiks terlindungi memuat pesan 404 aplikasi.

## Dasbor Pengurus

Pemulihan autentikasi menunggu `/me` sebelum memasang Shell. Shell mengambil semester aktif, daftar semester, dan overview Pengurus. API menentukan minggu default dari minggu yang disiapkan pada semester aktif. Pada baseline lokal, overview selesai untuk `2026-GENAP`, minggu 5. API mengembalikan 98 Santri aktif, 98 komitmen disetujui, 46 posisi Reguler, 98 peserta Roan, dan nol jadwal terbit. GET data induk memuat 5 kompleks, 24 slot, dan 98 keanggotaan. Input mingguan memuat 44 tugas Roan dan 2.352 baris ketersediaan. Suite integrasi PostgreSQL memverifikasi 583 eksekusi historis. Angka ini berasal dari fixture dan hasil uji lokal. Validasi hosted sebelumnya tetap tercatat pada laporan Phase 6.3A dan Phase 6.3B.

Dua GET overview HTTP 200 terekam pada baseline lokal. GET pertama `/dashboard/admin` menentukan minggu. Komponen dasbor kemudian mengganti query key menjadi `/dashboard/admin?week=5` dan menampilkan keadaan memuat saat GET kedua berlangsung. Perbaikan menjaga kunci bersama selama pilihan minggu mengikuti server. Cabang kosong untuk jadwal dan konvergensi tetap terlihat saat belum ada hasil. Jika minggu yang dipilih tidak disiapkan, respons error diuji melalui fixture. Kontrak overview tetap menggunakan semester aktif. Pemeriksaan hosted dengan sesi Pengurus dibutuhkan untuk mengetahui sebab spinner di tangkapan layar sebelumnya.

## Riset dan batas audit

API riset lokal mengembalikan metadata `ARCHIVED_EXPERIMENTS` dan `synthetic: true`. Semua 16 detail dalam katalog merespons 200 dengan metadata arsip sintetis. Halaman menampilkan label Data sintetis dan menjelaskan konteks eksperimen Phase 4 dan 5. Pohon dataset, konfigurasi, notebook, backend dan artefak penelitian identik dengan commit dasar. Pemerataan, pembanding eksak/Hungarian, konfigurasi GA dan hasil eksperimen tetap menggunakan sumber sebelumnya.

Lihat matriks untuk hasil semua rute, daftar isu, dan laporan autentikasi untuk checklist hosted. Handoff C.2 mendeskripsikan isolasi dan batas perubahan sebelum persetujuan. Seluruh perubahan audit berada di branch lokal.
