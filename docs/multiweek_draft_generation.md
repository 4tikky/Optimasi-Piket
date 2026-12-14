# Draf Reguler beberapa minggu

Gunakan aksi satu minggu pada formulir utama atau pilih empat minggu berturut-turut atau hingga empat minggu tertentu di panel beberapa minggu. Browser mengirim permintaan satu per satu, melewati minggu kosong, belum dikonfirmasi, di luar semester, atau sudah terbit. Tombol berhenti mengakhiri antrean sesudah permintaan aktif. Daftar hasil menampilkan status tiap minggu, termasuk kegagalan dan skip.

Retry mempertahankan kunci ketika hasil layanan belum dapat dipastikan. Jika layanan mengonfirmasi kegagalan, ketidaklayakan, atau versi lama, retry eksplisit dapat memakai kunci baru. Server mengikat kunci dengan parameter dan versi input serta menolak draf yang menjadi stale ketika optimasi berlangsung.

Optimasi berjalan berurutan dengan satu model mingguan per permintaan. Pemerataan memakai pelaksanaan aktual dan proyeksi dari versi jadwal yang layak pada minggu sebelumnya. Pelaksanaan yang sudah dikonfirmasi menggantikan proyeksi pada posisi yang sama. Proyeksi tidak masuk ke ledger pelaksanaan. Publikasi dilakukan dari detail setiap draf setelah tinjauan Pengurus.

## Menarik dan mengganti publikasi Reguler

1. Di **Piket Reguler**, pilih semester dan buka jadwal terbit paling akhir yang perlu diganti. Untuk minggu 1–3, mulai dari minggu 3.
2. Pilih **Tarik Publikasi**, baca dampaknya, isi alasan, lalu pilih **Ya, tarik publikasi**. Pastikan detail menunjukkan **Publikasi ditarik**. Ulangi untuk minggu 2 dan minggu 1.
3. Periksa kesiapan input dan konfirmasi kehadiran. Buat draf baru berurutan dari minggu 1 hingga 3, atau pilih ketiga minggu tersebut pada panel multiweek. Tinjau kelayakan, dasar proyeksi, dan tenggat penerbitan masing-masing draf.
4. Terbitkan draf baru dari minggu 1 hingga 3. Santri dapat melihat penugasan baru setelah draf terkait terbit. Pengurus tetap dapat membuka versi lama melalui **Riwayat versi**.

Penarikan ditolak setelah waktu tugas pertama tercapai dalam WIB, atau ketika ada catatan pelaksanaan, pengajuan izin, kunci, reparasi aktif, Roan terbit pada minggu yang sama, atau Reguler terbit pada minggu yang lebih akhir. Aturan urutan juga melindungi jadwal lama yang belum mencatat sumber proyeksi. Jika penarikan ditolak, lihat alasan di detail jadwal sebelum melanjutkan. Jadwal yang ditarik tidak dapat diterbitkan ulang. Draf terdampak harus dihitung kembali.
