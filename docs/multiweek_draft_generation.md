# Draf Reguler beberapa minggu

Gunakan aksi satu minggu pada formulir utama atau pilih empat minggu berturut-turut atau hingga empat minggu tertentu di panel beberapa minggu. Browser mengirim permintaan satu per satu, melewati minggu kosong, belum dikonfirmasi, di luar semester, atau sudah terbit. Tombol berhenti mengakhiri antrean sesudah permintaan aktif. Daftar hasil menampilkan status tiap minggu, termasuk kegagalan dan skip.

Retry mempertahankan kunci ketika hasil layanan belum dapat dipastikan. Jika layanan mengonfirmasi kegagalan, ketidaklayakan, atau versi lama, retry eksplisit dapat memakai kunci baru. Server mengikat kunci dengan parameter dan versi input serta menolak draf yang menjadi stale ketika optimasi berlangsung.

Optimasi berjalan berurutan dengan satu model mingguan per permintaan. Draf minggu lain tidak dimasukkan ke ledger. Pemerataan tiap draf memakai riwayat pelaksanaan aktual yang tersedia untuk minggu tersebut. Publikasi dilakukan dari detail setiap draf setelah tinjauan Pengurus.
