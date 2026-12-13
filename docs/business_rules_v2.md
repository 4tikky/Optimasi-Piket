# Aturan operasional Phase 6.3C.1.1

Kelompok AB mencakup AB Atas, AB Bawah, dan NI dengan lokasi Ndalem Ibu. Kelompok DS mencakup DS Atas dan DS Bawah dengan lokasi Ndalem Umi. Slot kanonis berjumlah 24, dari Senin sampai Sabtu, pada pukul 07.00 atau 16.00 WIB untuk masing-masing lokasi. Roan berlangsung pada Minggu.

Kapasitas komitmen default adalah lima untuk AB dan empat untuk DS. Pengurus dapat mengatur default kelompok dan kapasitas tiap slot per semester. Batas teknis 250 mengikuti batas roster operasional. Kapasitas komitmen mengatur jumlah anggota yang dapat memilih slot. Penjadwalan Reguler mengatur maksimal dua pekerja pada slot, dengan maksimal 48 penugasan per minggu. Status pendaftaran, status operasional, dan pengecualian mingguan adalah keputusan terpisah.

Target aktif adalah dua pekerja. Evaluasi perlu mencatat target, jumlah kandidat, kebutuhan efektif dan penugasan aktual. Kekurangan staf tetap tercatat. Pengurus menangani penugasan yang belum terisi dan mengesahkan pengecualian yang diperlukan. Riwayat serta versi jadwal terbit dipertahankan.

## Temuan audit skema dan kode dasar

- DDL dan API input mingguan: batas lama lima pada CHECK tabel regular_demand dan model Demand.
- Trigger guard_commitment, kueri eligible, dan katalog slot: batas lama lima. Loader dataset penelitian juga memvalidasi kapasitas tetap dari metadata eksperimen.
- Pemilihan lama memasukkan PENDING sebelum memastikan ada minggu yang bisa berjalan. Peninjauan dan publikasi sudah mengecek waktu, sehingga periode data historis menghasilkan penolakan di akhir alur.
- Seed penelitian b_with_history menyimpan R001 minggu 5 dengan tiga pekerja. Untuk seed operasional lokal pada skema v2, override eksplisit mengubah satu nilai itu menjadi dua. CSV penelitian dan record database yang sudah ada dipertahankan.
