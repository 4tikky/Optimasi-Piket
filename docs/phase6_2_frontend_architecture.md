# Arsitektur frontend Phase 6.2

```mermaid
flowchart LR
  UI[React dan React Router] --> SDK[Supabase JS]
  SDK --> Auth[Supabase Auth atau issuer fixture terisolasi]
  UI --> Client[HTTP bearer dan TanStack Query]
  Client --> API[FastAPI]
  API --> DB[PostgreSQL lokal]
  API --> GA[Engine GA Reguler dan Roan]
```

`app.tsx` mendefinisikan rute dan kedua shell. `auth.tsx` memulihkan, memperbarui, dan mengakhiri sesi serta membaca profil tepercaya dari `/me`. Perubahan identitas mengosongkan cache query. `client.ts` mengodekan parameter, membawa Bearer, membatasi waktu permintaan, mendukung pembatalan dan unduhan, serta memetakan kesalahan. Mutasi tidak diulang otomatis. Setelah berhasil, query operasional diinvalidasi agar versi yang ditampilkan berasal dari backend.

`api/schema.ts` dihasilkan dari OpenAPI FastAPI menggunakan `openapi-typescript`. `api/types.ts` melengkapi bentuk respons yang belum bertipe di OpenAPI, mengikuti implementasi backend. `operations.tsx`, `management.tsx`, dan `dashboards.tsx` memisahkan operasi jadwal, pengelolaan, dan baca analitik. Grafik membaca data aktual atau arsip sintetis yang dilayani backend. Tampilan tidak mengarang status generasi aktif.

Rute pengurus diawali `/pengurus` dengan navigasi data induk, komitmen, input mingguan, Reguler, Roan, izin, revisi, pelaksanaan, analitik, dan riset. Rute santri diawali `/santri` dengan beranda, jadwal, izin, profil, komitmen, riwayat, beban, dan notifikasi. Penjaga rute memakai role backend. FastAPI tetap menegakkan otorisasi objek dan role.

Fixture browser dibuat hanya oleh skrip loopback terpisah. Produksi tidak mengemas issuer fixture atau endpoint jam. Gateway pratinjau meneruskan API dan Auth ke Vite agar browser memakai origin yang sama. Tidak ada layanan backend hosted atau deployment produksi baru.

[Petunjuk pengembangan dan fixture](../frontend/README.md) · [Peta API](frontend_api_mapping.md)
