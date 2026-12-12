# Alur frontend PiketOpt

1. **Masuk.** Pengguna memasukkan email dan kata sandi. Supabase JS memulihkan sesi dan FastAPI mengembalikan profil terverifikasi. Pengurus dan santri masuk ke shell masing-masing.
2. **Reguler.** Pengurus memilih semester dan minggu, memeriksa kelayakan, menjalankan optimasi, membaca penalti dan konvergensi, lalu meninjau draf. Publikasi memerlukan alasan. Santri melihat jadwal terbit yang diizinkan oleh API.
3. **Izin dan reparasi.** Santri memilih tugas sendiri atau jendela izin Roan yang tersedia. Pengurus menilai permohonan, mencari kandidat, dapat meminta persetujuan yang relevan, lalu memilih metode lokal, eksak, atau GA. Pratinjau memisahkan hasil usulan dari versi terbit. Apply atau cancel memerlukan keputusan eksplisit.
4. **Aktual dan Roan.** Pengurus mengonfirmasi status dan pelaksana aktual setelah tugas dimulai. Optimasi Roan membaca konfirmasi Reguler. Alasan provisional dapat diberikan sesuai kontrak, dan hasil tetap draf sampai dipublikasikan.
5. **Input dan evaluasi.** Pengurus mengelola data induk, periode komitmen, kehadiran, kebutuhan, kapasitas dan merge eksplisit. Analitik membaca run dan pemerataan operasional. Riset membaca daftar arsip yang dikurasi API. Santri membaca histori dan beban pribadinya.

ID, kelayakan, tenggat, status workflow, dan penolakan revisi usang ditentukan server. UI menampilkan konflik 409 dengan pesan backend. Waktu tugas tampil dalam WIB. Jam sintetis hanya ada dalam fixture browser.

[Kontrak API](api_contract.md) · [Bukti alur browser](../results/phase6_2/browser_test_report.md)
