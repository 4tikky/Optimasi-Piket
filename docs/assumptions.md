# Sumber dan asumsi dataset

## Struktur studi kasus yang disampaikan

Brief menyebut 98 santri di AB Atas, AB Bawah, NI, DS Atas, dan DS Bawah. Piket reguler berlangsung Senin–Sabtu di Ndalem Ibu dan Ndalem Umi dengan dua petugas pukul 07.00 dan dua petugas pukul 16.00 per lokasi. Batas konfirmasi berhalangan adalah pukul 16.00 WIB pada H-1. Jadwal reguler disusun kembali setiap semester karena perubahan jadwal perkuliahan. Pekerjaan reguler mencakup menyapu, mengepel, mencuci peralatan, dan tugas tambahan.

Seluruh santri mengikuti Roan Akbar pada Minggu, tepat satu pekerjaan per orang dengan kapasitas pekerjaan 1–4 petugas dan rotasi kategori antarpekan. Brief menyertakan contoh pekerjaan pada delapan area. Sumber struktur ini adalah brief studi kasus dari pengguna.

## Keputusan simulasi

- Distribusi AB Atas 21, AB Bawah 20, NI 16, DS Atas 21, dan DS Bawah 20 merupakan estimasi. NI bergabung ke kelompok AB. AB dan DS masing-masing menangani Ndalem Ibu dan Ndalem Umi. Pembatasan itu juga diterapkan pada tugas Roan di kedua ndalem. Tugas Roan di enam lokasi lain terbuka untuk kedua kelompok.
- Setiap semester memiliki 98 anggota aktif. Pada B dan C, `S098` baru masuk pada semester aktif dan menggantikan `S099` yang hanya ada dalam roster arsip. Ini contoh pergantian antarsemester dengan ukuran anggota tetap. Kedua identitas dipertahankan dalam master B dan C agar rujukan arsip utuh.
- Batas reguler satu tugas per minggu adalah asumsi yang dapat dikonfigurasi. Referensi reguler memprioritaskan kandidat dengan frekuensi dan beban awal rendah, lalu memperbarui hitungan setiap minggu. Roan referensi memprioritaskan kategori yang belum berulang dan kandidat dengan beban rendah. Urutan pencocokan membentuk baseline layak.
- Paket A memakai minggu 1–4 tanpa arsip. Paket B dan C menyimpan empat minggu arsip 1–4 pada `2025-GANJIL`, diikuti minggu aktif 5–8 pada `2026-GENAP`. Semua paket mengawali optimasi pada Senin 5 Januari 2026. Label periode dan tanggal tersebut adalah data simulasi. Indeks minggu berlaku lokal pada paket.
- Pola mingguan diulang dalam satu semester. Setiap hari dan shift memiliki peluang dasar dengan variasi normal per santri per shift. Pola disampel terpisah untuk kedua semester. Arsip menurunkan peluang pagi 8 poin persentase dan menaikkan peluang sore 10 poin persentase sebelum pembatasan ke rentang 0–1. Generator mengulang sampel ketika matching reguler gagal. Peserta Roan dianggap tersedia pada Minggu.
- Riwayat lintas semester dipakai secara default dan dapat dinonaktifkan. Riwayat yang dikecualikan tetap berada di arsip dan diperiksa dengan roster dan ketersediaan semesternya sendiri. Peserta tanpa riwayat yang dipakai mendapat hitungan nol dan nilai Roan terakhir null. Rotasi adalah penalti lunak, dengan jendela awal satu minggu.
- Paket C memperlakukan baseline sebagai jadwal terbit. Satu petugas baseline kehilangan ketersediaan pada satu tanggal dan shift di minggu pertama. Perubahan bertanggal berlaku di semua uji izin C. Skenario izin ringan, sedang, dan berat masing-masing memilih 1, 3, dan 6 petugas lain dari minggu tersebut. Pengajuan berada dalam empat jam menjelang tenggat. Izin berlaku pada slot yang dirujuk. Pilihan izin dibuat agar kelayakan masih dapat ditunjukkan. Jumlah perubahan menggambarkan kasus sintetis yang diuji.
- Generator menggunakan seed 2026 dan menjalankan matching deterministik untuk urutan kandidat yang sama. Gunakan versi paket pada `requirements.txt` untuk reproduksi.

## Katalog dan bobot Roan Akbar

Katalog memiliki 44 pekerjaan yang berasal dari contoh di brief. Piket ndalem dipisah per lokasi dan shift. Mengelap kaca digabungkan ke jadwal pagi Ndalem Ibu dan sore Ndalem Umi. Kamar mandi dengan nomor berbeda dijadikan pekerjaan tersendiri. Aula kecil dan besar NI tetap sebagai satu pekerjaan gabungan. Tugas yang disebut dalam contoh DS Bawah untuk jemuran NI dikelompokkan di lokasi operasional DS Bawah sesuai pengelompokan brief. Shift tugas tanpa jam ditetapkan pagi sebagai taksiran.

Seluruh kapasitas per pekerjaan adalah estimasi. Dua petugas menjadi titik awal, dengan kapasitas satu untuk tugas ringan tertentu dan tiga atau empat untuk area luas atau pekerjaan gabungan. Katalog nominal memiliki 96 posisi. Generator menambah satu petugas pada pekerjaan yang dapat diperbesar sesuai urutan durasi dikali kesulitan sampai mencapai 98. Pada konfigurasi default, penyesuaian menambah satu petugas pada piket pagi dan mengelap kaca (Ndalem Ibu, T001) serta piket sore dan mengelap kaca (Ndalem Umi, T004). Kedua pekerjaan berubah dari dua menjadi tiga petugas. Katalog mempertahankan jenis pekerjaan rujukan dan totalnya tepat 98 posisi. Pada eksperimen dengan jumlah santri berbeda, kapasitas dinaikkan menurut urutan beban menurun atau dikurangi menurut urutan beban menaik, dengan batas 1–4 per tugas. Distribusi kelompok dan ketersediaan tetap harus lolos pencocokan.

Bobot estimasi **per petugas** menggunakan rumus berikut.

```text
skor = durasi_menit × tingkat_kesulitan / (30 × akar(kapasitas))
bobot = pembulatan setengah ke atas dari skor, dibatasi ke rentang 1–5
```

Kesulitan 1 berarti ringan, 2 sedang, dan 3 berat. Durasi adalah taksiran waktu pekerjaan. Pembagi akar kapasitas mengasumsikan pembagian beban yang sebagian mengurangi beban individu. Bobot reguler konstan 3. Seluruh angka bobot merupakan estimasi sintetis.

## Verifikasi dengan pengurus

- Jumlah santri per kompleks, peran NI, aturan lintas kompleks, dan kelayakan tiap ndalem.
- Inventaris, kapasitas, jam, durasi dan beban pekerjaan Roan serta apakah tugas gabungan sebaiknya dipisah.
- Variasi ketersediaan antarpekan, batas giliran reguler, jendela rotasi, dan prosedur pengganti ketika izin terlambat atau bersamaan.
- Cara mengukur frekuensi dan beban yang dianggap adil oleh pengurus dan santri.
