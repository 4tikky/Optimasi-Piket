# Tinjauan regresi terarah

## Cacat terkonfirmasi pada baseline 8211296

1. **P1 · Pengurangan kapasitas mengabaikan komitmen yang masih efektif.** `configure_group` dan `configure_slot` menggunakan okupansi dari `matrix_slots`, yang hanya menghitung APPROVED. Reproduksi lokal memberi dua Santri komitmen R001, menjadwalkan salah satunya pindah pekan berikutnya, lalu mengurangi kapasitas R001 menjadi satu. API menerima perubahan padahal dua komitmen masih efektif pada tanggal sekarang. Perbaikannya perlu melindungi okupansi selama transisi, selain reservasi berikutnya.
2. **P1 · Perpindahan kompleks dapat meninggalkan komitmen beda kelompok pada semester persiapan.** `edit_student` hanya melindungi keanggotaan semester berflag aktif. Reproduksi lokal membuat anggota AB pada semester persiapan, memberi komitmen AB, lalu mengubah kompleks menjadi DS. API mengizinkan perubahan dan baris APPROVED AB tetap ada. Perbaikannya perlu mencakup semester persiapan dan memagari lintasan perpindahan kelompok serta enrollment.
3. **P1 · Deaktivasi profil Santri dapat merusak representasi riwayat komitmen.** Kueri `edit_student` mengubah APPROVED, PENDING, dan SUPERSEDED menjadi REVOKED pada semester aktif. Resolver `context` hanya membaca APPROVED dan SUPERSEDED. Perubahan ini terbukti dari jalur SQL sumber. Pengujian khusus riwayat setelah deaktivasi belum dijalankan. Perbaikan harus menjaga rentang komitmen yang sudah berlaku.
4. **P1 · Validasi ulang minggu berjalan memiliki celah.** `recheck_weeks` memfilter mulai Senin ≥ hari ini. Perubahan sejak Selasa pada minggu yang masih berjalan dapat meninggalkan flag kehadiran terkonfirmasi meski roster atau konfigurasi slot berubah. Temuan dari predikat SQL. Uji khusus perubahan tengah minggu diperlukan.

## Safeguard yang teramati

| Area | Pemeriksaan dan batas |
| --- | --- |
| Enrollment, kapasitas, perpindahan | Lock per semester membatasi penempatan paralel. Trigger memeriksa kelayakan dan kapasitas, serta indeks membatasi satu APPROVED. Pemeriksaan tujuan terjadi sebelum komitmen lama ditutup. Uji tempat terakhir dan kegagalan pindah tersedia. |
| Efektivitas dan lifecycle | Perubahan biasa mulai Senin berikutnya atau awal semester. Komitmen lama diberi batas akhir. Aktivasi memakai advisory lock dan indeks satu semester aktif. Revisi historis tanpa `effective_until` masih menjadi risiko saat data lama direkonsiliasi. |
| Grup | Endpoint Santri menentukan grup dari keanggotaan. Matriks Pengurus ditolak untuk Santri dan API teman sebaya memberi nama tampilan saja. Jalur edit Santri menyisakan cacat yang dicatat di atas. |
| Batas dua | Validasi model, CHECK NOT VALID untuk tulis baru, optimizer, publikasi, trigger versi baru dan adapter perubahan versi menegakkan batas. Versi lama tetap tersimpan. Revisi yang masih menyisakan kelebihan dapat ditolak dan memerlukan alur Pengurus yang disetujui. |
| Input, multi-week | Grid awal tidak bisa dioptimasi sebelum dikonfirmasi. Copy tidak menyalin event pelaksanaan. Antrean browser mengirim per minggu; draft tidak dicatat ke ledger. Uji pembaruan roster tengah minggu masih diperlukan. |
| Publikasi | Backend membandingkan timestamp tugas pertama dalam WIB dan menahan draf stale atau draf duplikat. Bukti hosted untuk batas dan login belum tersedia pada fase ini. |
| Roan, kredit aktual | Regresi integrasi meliputi alur izin, pengganti dan konfirmasi. Ledger menghitung beban berdasarkan pekerja aktual. Penilaian menyeluruh semua kombinasi katalog dan perubahan lintas minggu belum dilakukan. |
| Grants dan RLS | Ketiga migrasi ditinjau untuk ACL dan RLS. Fixture lokal menguji hak bawaan dan preflight melaporkan grants efektif termasuk grant kolom. Keadaan hosted belum diketahui. |

Reproduksi kapasitas dan grup dijalankan pada PostgreSQL disposable, **2 lulus** dengan assertion yang mereproduksi perilaku cacat. Hasil tersebut menunjukkan cacatnya dapat diulang. Pemeriksaan sumber hanya mencatat dua cacat lain. Seluruh kode aplikasi dibiarkan pada baseline implementasi untuk review ini.

## Hasil eksekusi fase ini

`test_operational_migration.py` dan `test_persisted_api.py` dijalankan ulang pada PostgreSQL disposable. **11 lulus dalam 64,12 detik**, dengan peringatan Starlette TestClient dan alias Pydantic. Dua reproduksi tambahan lulus pada fixture yang menaati prasyarat grup. Regresi lengkap 158/9/6 berasal dari checkpoint sebelumnya. Fase ini tidak mengulang build atau suite browser karena kode aplikasi tidak berubah.

Pemeriksaan persiapan dataset pada salinan commit berhasil memuat 45 posisi setelah koreksi. Turunan SB Phase 5 juga membangun snapshot 45 posisi setelah mengeluarkan posisi ketiga dari salinan referensi. Pemeriksaan ini tidak menjalankan eksperimen penuh.
