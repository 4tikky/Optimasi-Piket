# Formula gangguan jadwal

F, G, E, B, R, C, dan K memakai definisi dan normalisasi Phase 3 pada kendala baru. Semua fitness diminimalkan langsung.

## Reguler

Bobot awal 0,30 F + 0,15 G + 0,05 E + 0,50 D. D adalah jumlah pekerja asal yang tidak terdampak izin tetapi hilang dari himpunan pekerja slotnya dibagi jumlah posisi mutabel asal yang tidak terdampak izin. Penyebut nol menghasilkan D=0. Kehilangan pekerja berizin dihitung sebagai perubahan wajib. Permutasi urutan pekerja dalam slot memberi D=0. Audit revisi masih menyimpan beda ID posisi.

Contoh R001 memuat S001 dan S002. Izin S002 menggantinya dengan S003, sehingga satu perubahan wajib dan nol tambahan. Jika pengurus juga membuka posisi S001 lalu pengganti mengambil alih posisi itu, tambahan satu dan D=1. D konstan pada perbaikan lokal ketat. Fitness lintas cakupan memerlukan evaluasi ulang dalam satu konteks. Laporan membandingkan jumlah perubahan antarlingkup dan menyediakan gap dalam lingkup yang sama.

## Roan

Bobot awal 0,25 B + 0,15 R + 0,15 C + 0,10 K + 0,35 D. R dan K dihapus bila kesempatan efektif nol. D dihapus bila penyebut nol. Bobot aktif dinormalisasi. Publikasi awal memakai bobot Phase 4.

Peserta tidak tersedia dianggap keluar secara wajib. Paket lama yang digabung dipetakan ke padanan aktif yang disetujui. Berpindah ke hasil merge ekuivalen dihitung sebagai migrasi ID. Jika paket atau padanan tidak sah, perpindahan dihitung wajib. Limpahan wajib akibat pengurangan kapasitas adalah jumlah bagian positif dari peminat awal yang masih bisa dibandingkan dikurangi kapasitas tiap padanan. Peminat yang beku memakai kursinya. Numerator D adalah mismatch peserta mutabel terhadap padanan asal dikurangi limpahan wajib. Penyebutnya jumlah peserta mutabel dengan padanan sah dikurangi limpahan wajib.

Jika dua peserta tetap hadir dan kapasitas tugasnya menyusut dari dua ke satu, satu perpindahan wajib. Jika paket menjadi hasil merge dan peserta masuk padanan itu, hitung migrasi. Tingkat preservasi membagi penugasan lama yang dipertahankan secara semantik dengan ukuran jadwal asal.

Pada roster, katalog, himpunan beku dan bobot tetap, indikator mismatch merupakan biaya pasangan peserta–kursi. Rata-rata proyeksi dan limpahan wajib merupakan konstanta. Hungarian membuktikan minimum objektif pada masalah tersebut. Jadwal lama yang melanggar kelayakan hanya diberi fitness diagnostik bila komponennya masih terdefinisi.
