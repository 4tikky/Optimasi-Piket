# Arsitektur backend Phase 6.1

FastAPI memverifikasi identitas Supabase, memeriksa peran dan kepemilikan, dan membuka transaksi PostgreSQL untuk perubahan operasional. Adaptor memuat konteks semester dan minggu serta membangun ulang `ScheduleService` Phase 5 dari versi dan keputusan tersimpan. Layanan Phase 5 tetap menentukan kelayakan pengganti, cakupan posisi yang boleh berubah, dan aturan eksekusi.

```mermaid
flowchart LR
    UI[Klien Phase 6.2] -->|Login| Auth[Supabase Auth]
    UI -->|Bearer JWT| API[FastAPI]
    API -->|Verifikasi JWKS| Auth
    API -->|Transaksi| PG[(PostgreSQL privat)]
    API --> Adapter[Adaptor Phase 5]
    API -->|Proses dengan batas waktu| GA[GA Phase 2 sampai 4]
    GA -->|Jadwal terurai dan metrik| API
```

## Alur operasional

1. Pengurus menyiapkan semester, roster, periode komitmen, dan input minggu. Kelompok AB memilih slot Ndalem Ibu dan kelompok DS memilih Ndalem Umi. Satu persetujuan akhir berlaku per santri. Perubahan hasil review mulai efektif Senin berikutnya atau awal semester, mana yang lebih akhir.
2. Pengurus memeriksa kecocokan posisi Reguler dan keseimbangan kapasitas Roan. Optimasi memakai seed eksplisit dan konfigurasi terpilih. Hasil awal disimpan sebagai draf versi 0. Publikasi setelah peninjauan menghasilkan versi 1.
3. Pemilik posisi dapat mengajukan izin. Reguler tepat waktu sampai H-1 pukul 16.00 WIB, inklusif. Izin terlambat memerlukan otorisasi penanganan terpisah. Izin Roan dapat diajukan melalui jendela khusus sebelum publikasi atau pada posisi terbit sebelum pekerjaan dimulai.
4. Pengurus menilai kandidat, memberi persetujuan lintas slot atau memperluas cakupan jika perlu, lalu meminta pratinjau dan menerapkan usulan. Posisi dimulai, dikunci, sedang dikerjakan, atau terkonfirmasi tetap beku. Revisi versi 2 dan seterusnya mengacu ke versi induk dan mempertahankan ID posisi.
5. Pengurus mencatat pekerjaan aktual. Beban bertambah hanya untuk pelaksana aktual yang terkonfirmasi. Status menunggu tidak menambah beban. Izin disetujui tidak memberi prioritas absen tanpa izin. Eksekusi terminal hanya dapat dicatat satu kali.
6. Setelah publikasi Reguler dan konfirmasi aktual, pengurus menjalankan Roan. Jika ada konfirmasi tertunda, API mengembalikan jumlahnya dan meminta alasan eksplisit untuk draf provisional. Beban provisional tetap menghitung hanya pekerjaan terkonfirmasi. Setelah Roan terbit, pengurus mengonfirmasi eksekusi.

## Optimasi dan transaksi

`configs/selected_regular.json` menentukan populasi 200, 23 generasi, crossover blok, dan mutasi slot. `configs/selected_roan.json` menentukan populasi 50, 300 generasi, crossover siklus, mutasi adaptif, dan inisialisasi campuran. Keduanya memakai laju crossover 0,90 dan mutasi dasar 0,30. Fungsi objektif mengikuti evaluasi masing-masing modul dan fitness tetap nilai penalti yang diminimalkan langsung. Arsip riset berasal dari file hasil terdahulu.

Optimasi berjalan sinkron dengan proses anak tanpa akses database. Ukuran input dibatasi dan waktu proses anak dapat dikonfigurasi 10–120 detik, baku 90 detik. PostgreSQL menyimpan reservasi `RUNNING`, hasil akhir, metrik, dan riwayat konvergensi. Hanya satu run per kombinasi jenis, semester, dan minggu yang dapat berjalan bersamaan. Kunci idempotensi opsional mengembalikan run sebelumnya untuk permintaan identik. Permintaan baru dalam lingkup yang sama menandai reservasi terputus yang berumur lebih dari 180 detik sebagai `FAILED`. Tidak ada antrean, auto-resume, atau pembatalan proses melalui API.

Perubahan operasional mengunci baris semester sebelum baris jadwal. Publikasi dan apply memeriksa versi roster, input minggu, dan histori semester. Apply juga memeriksa versi dasar, epoch persetujuan Phase 5, dan waktu pencatatan. Tafsir stamp dibuat konservatif sehingga konfirmasi baru dalam semester dapat membuat draf lain perlu dihasilkan ulang. Segala perubahan pencatatan dan publikasi berlangsung bersama audit dalam transaksi yang sama.

Input minggu ditulis lengkap sebelum publikasi. Sesudah publikasi, perubahan kehadiran Reguler menggunakan PATCH dan keputusan perubahan jadwal mengikuti reparasi. Daftar tugas Roan direvisi lewat persetujuan katalog. Semester lama dipertahankan untuk arsip. Penghitungan produksi Phase 6.1 memakai semester target, sehingga santri baru memiliki frekuensi dan beban awal nol. Pengaturan riwayat lintas semester sebelumnya tetap tersedia dalam dataset/eksperimen terpisah.
