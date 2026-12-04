# Asumsi dan keputusan simulasi Phase 1.1

[Aturan bisnis terkonfirmasi](confirmed_business_rules.md) berasal dari brief wawancara. Nama dan nomor kontak tidak dimasukkan. ID S001–S098 merupakan contoh roster aktif. Distribusi AB Atas 24, AB Bawah 17, NI 17, DS Atas 26, dan DS Bawah 14 adalah perkiraan yang dapat disunting. Pada transisi, S099 ada di arsip dan S098 masuk semester aktif.

## Komitmen, kalender, dan ketersediaan

- Seed 2026 membentuk urutan pengajuan dan ketersediaan. Generator menyimulasikan pilihan santri, penolakan ketika penuh, pengajuan alternatif, dan respons sukarela atas permintaan pengurus. Revisi ditautkan ke pengajuan sebelumnya. Keputusan nyata tetap bergantung pada santri dan pengurus.
- Roster default mengajukan komitmen. Properti peserta_komitmen_opsional memuat ID yang memilih tidak berkomitmen. Simulasi normal mengulang sampel ketersediaan sampai baseline layak ditemukan, dengan batas percobaan. Pembentukan komitmen melaporkan kebutuhan yang belum mendapat cukup relawan.
- Kolom berlaku_mulai menetapkan awal minggu efektif persetujuan. Validasi memakai komitmen yang efektif pada Senin minggu terkait. Bila ada beberapa revisi sebelum awal minggu yang sama, pilihan terakhir yang berlaku. Perubahan pertengahan minggu dapat dimodelkan sebagai pengecualian penggantian eksplisit.
- Semester dan tanggal adalah sintetis. Indeks minggu dimulai dari 1 pada masing-masing semester. Pola ketersediaan disampel setiap minggu. Peluang default 0,97 pada slot komitmen, 0,73 pagi dan 0,61 sore di luar komitmen. Simulasi arsip menurunkan peluang 0,12. Ketersediaan di slot lain bisa ada meskipun santri tidak berkomitmen di sana.
- Kebutuhan reguler default dua petugas. B minggu 5 memiliki keputusan sintetis REG-SIM-M05 dengan satu slot berisi tiga posisi, satu berisi satu, dan satu nonaktif. Mode libur D memakai keputusan LIBUR-SIM-01 untuk delapan posisi pada enam slot, kehadiran 88 orang, dan izin penempatan di luar komitmen. Kelayakan lokasi AB/DS tetap berlaku saat libur.
- Matching terlebih dahulu mencoba satu tugas reguler per orang. Pencocokan dapat mengisi beberapa slot pada waktu berbeda ketika diperlukan. Preferensi ini belum mengukur optimalitas pemerataan.

## Izin, penggantian, dan pelaksanaan aktual

- Pengajuan reguler sintetis berada dalam tenggat H-1 pukul 16.00 WIB. Kasus penggantian mandiri setelah tenggat memerlukan data kebijakan tambahan. Persetujuan lintas slot di paket C berlaku untuk satu posisi dan satu santri pengganti. Jika opsi itu tidak ada, kasus pembanding menyisakan satu posisi kosong. Semua versi mempertahankan ID posisi yang sama.
- Jadwal selain posisi yang berizin tetap dipertahankan, termasuk contoh pekerjaan Senin yang sudah selesai. Urutan pengganti mendahulukan slot sama, belum bertugas menurut data aktual sebelumnya, dan jumlah penugasan yang lebih sedikit minggu itu.
- DIGANTIKAN pada riwayat menyatakan pekerjaan dilakukan pengganti yang terkonfirmasi. Jadwal yang telah direvisi dan belum dikerjakan memakai MENUNGGU_KONFIRMASI. B memasukkan satu izin yang ditutup tanpa pengganti sebagai kejadian aktual masa lalu. C menunjukkan kegagalan kelayakan ketika penugasan mendatang belum berhasil diperbaiki.
- Kondisi awal menghitung frekuensi dan beban terkonfirmasi sebelum Senin. Beban aktual hingga menjelang Roan disediakan terpisah. Prioritas Ndalem berasal dari ketidakhadiran reguler tanpa izin pada minggu yang sama sebelum Minggu. Pekerjaan yang belum terkonfirmasi belum dibebankan. Semester baru memulai frekuensi dan beban dari nol serta kategori terakhir null.

## Roan dan katalog mingguan

- Katalog 44 template diadaptasi dari Phase 1. Prioritas UTAMA atau BIASA, durasi, kesulitan, kapasitas, dan bobot 1–5 per petugas adalah estimasi. Bobot reguler default 3. Bobot paket ditetapkan tersendiri, sedangkan kapasitas yang berubah dapat mempertahankan bobot template.
- Ketika kebutuhan turun tiga atau sepuluh, T022 dan T023 di AB Atas digabung menjadi P001 berkapasitas satu. Keputusan ROAN-SIM-10 juga menonaktifkan T014 dan T034 serta menurunkan kapasitas T008, T015, dan T037 masing-masing satu. Keputusan ini sintetis, termasuk saat libur. Pengurus perlu menetapkan ulang tugas yang boleh digabung, dinonaktifkan, atau dikurangi kapasitasnya untuk penggunaan operasional.
- Biaya awal penempatan adalah 0 untuk kompleks sendiri dan area bersama, 1 untuk pasangan AB atau DS, dan 3 untuk lintas kompleks lain. Biaya ini adalah preferensi eksperimental. Referensi mengurutkan kandidat berdasarkan preferensi dan melakukan pencocokan agar peserta mendapat tugas.
