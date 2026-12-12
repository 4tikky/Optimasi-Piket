# Pengujian browser Phase 6.2

**Satu skenario Playwright Chromium lulus** pada FastAPI nyata dan database PostgreSQL sementara yang dimigrasi serta diisi dataset sintetis `b_with_history`. Supabase JS memproses login fixture dan token JWT bertanda tangan RS256. FastAPI memvalidasi JWT dan membaca role dari database. GoTrue lokal asli dan login hosted tidak termasuk dalam pembuktian ini.

| Langkah | Bukti yang diperiksa |
| --- | --- |
| 1–3. Masuk pengurus, masuk santri, dan proteksi rute | Form login berhasil untuk kedua profil. Rute pengurus mengarahkan pengguna tanpa sesi ke login serta mengembalikan santri ke shell santri. |
| 4–5. Komitmen dan kelayakan | Komitmen berstatus Disetujui tampil untuk santri. Pengurus mengambil diagnosis kelayakan mingguan lewat UI. |
| 6–8. GA, draf, dan publikasi Reguler | Browser menunggu status optimasi dan menerima run selesai, draf tersimpan, 24 titik konvergensi, dan publikasi setelah alasan dikonfirmasi. Santri tidak melihat draf. |
| 9–14. Jadwal santri, izin, persetujuan, kandidat, preview, dan revisi | Pemilik tugas melihat jadwal terbit dan mengajukan izin. Admin menyetujui lewat dialog, meninjau kandidat eligibel, lalu menerapkan preview lokal. Versi berubah ke 2 dan versi 1 tetap tersedia. |
| 15. Konfirmasi aktual | Browser memasukkan pengganti aktual. Sisa penugasan Reguler pada skenario ditutup melalui API terautentikasi sebagai setup terukur untuk Roan. |
| 16–18. Optimasi Roan, publikasi, dan penugasan santri | Status pending Reguler nol, run Roan selesai, 301 titik konvergensi tersedia, dan publikasi membuat tugas Roan tampak di jadwal santri. |
| 19. Pelaksanaan Roan, histori, beban | Form merekam satu tugas Roan. Status dan baris semester tampil pada halaman pribadi. Reload mempertahankan sesi dan data. |
| 20–21. Analitik dan riset | Konvergensi, hasil Roan, dan materi Phase 4 yang dibaca dari backend tampil di halaman pengurus. |

Pengujian tambahan melalui Chromium pada gateway preview lokal port 3000 memeriksa kedua akun sintetis, respons same-origin `/api/v1/me`, reload, dan logout. URL HTTPS portal mengembalikan 401 ketika diminta tanpa sesi Codex Cloud. Aplikasi gateway lokal yang sama lulus pengujian browser. Akses personal lewat portal memerlukan autentikasi Cloud.

## Bukti visual

| Halaman | Screenshot |
| --- | --- |
| Login | [01](screenshots/01-login.png) |
| Dasbor pengurus | [02](screenshots/02-dasbor-pengurus.png) |
| Dasbor santri desktop dan mobile | [03](screenshots/03-dasbor-santri.png) · [04](screenshots/04-dasbor-santri-mobile.png) |
| Komitmen dan input mingguan | [05](screenshots/05-komitmen.png) · [06](screenshots/06-input-mingguan.png) |
| Reguler, hasil GA, dan Roan | [07](screenshots/07-kalender-reguler.png) · [08](screenshots/08-hasil-optimasi.png) · [09](screenshots/09-jadwal-roan.png) |
| Permohonan izin, perbandingan revisi, dan aktual | [10](screenshots/10-permohonan-izin.png) · [11](screenshots/11-pratinjau-revisi.png) · [12](screenshots/12-konfirmasi-pelaksanaan.png) |
| Analitik dan riset | [13](screenshots/13-analitik-optimasi.png) · [14](screenshots/14-riset-akademik.png) |

Desktop diuji pada lebar 1440 piksel. Pada lebar 390 piksel, dasbor santri menampilkan navigasi bawah dan pemeriksaan tidak menemukan overflow horizontal pada dokumen. Nama field, heading, button, dan tabel diperiksa melalui locator aksesibilitas Playwright dan Testing Library. Belum ada audit WCAG menyeluruh untuk seluruh halaman.
