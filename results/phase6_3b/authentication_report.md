# Phase 6.3B · Bukti Auth dan otorisasi

## Bukti hosted yang dilaporkan pengguna

- Kedua akun demo berhasil masuk melalui frontend produksi.
- ADMIN diarahkan ke `/pengurus`. Shell dashboard dan navigasi tampil. Tangkapan layar masih menunjukkan data operasional dalam keadaan memuat, sehingga pemuatan data pengurus belum terverifikasi penuh.
- STUDENT diarahkan ke `/santri`. Identitas sintetis `S001` dan komitmen disetujui `R021` tampil. Dashboard menunjukkan belum ada penugasan terbit mendatang, sesuai keadaan awal dataset.

## Pemeriksaan independen

Pemeriksaan HTTP publik memakai request tanpa token. Hasilnya membuktikan ketersediaan rute dan perilaku HTTP/CORS, sedangkan akses terautentikasi di atas berasal dari bukti pengguna. Pengujian fixture lokal sebelumnya meliputi login, refresh, akses berdasarkan peran, dan penolakan lintas peran. [Konektivitas dan HTTP](hosted_connectivity_report.md) · [Hasil tes lokal](test_report.txt)

Phase 6.3C masih perlu menguji pemuatan data pengurus, sesi refresh dan logout hosted, token tidak valid, serta penolakan akses lintas peran di browser dan API. Bukti finalisasi tidak menyertakan kata sandi, access token, atau refresh token. [Handoff Phase 6.3C](../../docs/phase6_3c_integration_handoff.md)
