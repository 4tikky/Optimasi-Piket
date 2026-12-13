# Pengelolaan komitmen

Santri memilih slot dari matriks kelompok yang dibatasi server. Nama tampil rekan diambil dari daftar anggota slot. Pengurus melihat kedua kelompok, mengatur kapasitas, mencari anggota, dan meninjau riwayat serta bantuan penempatan.

Dialog persetujuan mewajibkan tindakan eksplisit. Server memegang row lock semester sebelum memeriksa kapasitas, periode, keanggotaan dan kelompok. Pemilihan yang valid langsung APPROVED. Pengiriman yang sama mengembalikan komitmen yang sudah berlaku. Pilihan pengganti harus dikonfirmasi dan kegagalan membatalkan transaksi. Riwayat sebelumnya dibatasi hingga hari sebelum perubahan efektif. Perubahan menggeser versi roster agar draf lama terdeteksi. Jika ada benturan dengan jadwal terbit, perubahan diblokir dan Pengurus diarahkan ke proses revisi.

Bantuan penempatan adalah antrean tersendiri. Pengajuan memakai hari dan shift pilihan serta uraian singkat. Pengurus dapat menangani, menyelesaikan, atau menutup permintaan dengan alasan. Penempatan manual tetap menghormati kelompok dan kapasitas.

Permintaan PENDING lama hanya diselesaikan lewat peninjauan eksplisit. Pengaturan kapasitas wajib memiliki alasan dan tidak boleh lebih kecil dari okupansi. Slot tertutup bagi pemilihan mandiri masih dapat dipilih untuk penempatan manual yang beralasan.
