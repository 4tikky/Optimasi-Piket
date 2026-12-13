# Integrasi operasional lokal

Fixture memakai akun dan database disposable dengan jam WIB terkendali. Enam alur Playwright selesai, meliputi lifecycle komitmen, draf beberapa minggu, dua regresi UI Phase 6.3C.1, input mingguan, dan workflow lengkap Reguler sampai Roan.

- Pengurus dapat memilih grup AB dan DS, mengatur kapasitas tujuh, memilih semester persiapan dan menyelesaikan permintaan bantuan. Santri memakai konteks browser terpisah, tidak melihat grup lain dan tidak dapat mendaftar sebelum mencentang konfirmasi.
- Minggu kosong dapat diinisialisasi dari minggu sebelumnya. Grid terdiri dari semua kombinasi anggota-slot dan tersedia melalui pagination. Penyimpanan penuh mengonfirmasi grid. Backend menolak optimasi sebelum konfirmasi.
- Tiga minggu siap menghasilkan tiga draf pada uji browser, satu minggu kosong dilaporkan terlewati. Draf minggu 2 diterbitkan secara independen. Regresi Python terpisah menghasilkan empat draf, memeriksa retry idempoten, stale input, status draft lain dan tidak adanya event aktual sintetis dalam ledger.
- Regresi awal browser menguji Reguler, terbit, izin, replacement, konfirmasi pelaksanaan dan Roan. Hasil tersanitasi ada di `screenshots/`. Tes integrasi juga memeriksa batas waktu WIB, perlindungan schedule version, integrasi histori, dan investigasi pending lama pada fixture.

Pengujian ini tidak mengubah produksi. Inventaris hosted dan gladi dengan akun asli menunggu persetujuan terpisah.
