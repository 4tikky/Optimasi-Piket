# Gladi operasional sintetis

Buat manifest pada hari gladi yang direncanakan dengan `PYTHONPATH=.:src python scripts/prepare_operational_demo.py --demo-date YYYY-MM-DD --output /tmp/piketopt-demo.json`. Input tanggal ditafsirkan dalam Asia/Jakarta. Semester dimulai Senin berikutnya dan mencakup empat minggu. Generator membaca data sintetis dan menulis manifest saja.

Manifest menyiapkan 98 ID santri sintetis berprefiks UAS, 98 komitmen, 24 slot Reguler, target 48 posisi per minggu, grid 2.352 baris per minggu, 44 tugas Roan dengan total kapasitas 98, dan nol event aktual. Gunakan project Supabase dan instance aplikasi terisolasi bila penulisan hosted kelak disetujui. Term environment credentials, akun demo, dan ID proyek disediakan lewat pengelola rahasia khusus lingkungan. Database hosted yang menyimpan Phase 6.3A dan input UAT tetap tidak digunakan.

1. Mulai PostgreSQL disposable dan backend dengan config uji. Verifikasi origin dan proyek, migrasikan schema, lalu siapkan katalog kanonis. Buat semester persiapan dan daftar anggota sintetis memakai manifest.
2. Buka periode pemilihan. Biarkan beberapa akun demo memilih secara langsung. Gunakan permintaan bantuan dan penempatan manual yang beralasan bila diperlukan. Bandingkan kapasitas, grup, komitmen dan okupansi.
3. Aktifkan semester setelah preflight, siapkan empat minggu, konfirmasi grid, periksa kelayakan, lalu buat draf Reguler. Terbitkan satu draf sebelum tugas pertama dimulai. Periksa visibilitas Santri.
4. Ajukan izin sebelum pukul 16.00 WIB pada H-1, setujui izin, lalu tinjau pengganti dan terapkan revisi. Gunakan setidaknya satu penugasan dengan waktu cukup untuk izin. Di fixture lokal, majukan test clock untuk konfirmasi pekerjaan setelah waktu mulai dan verifikasi kredit pekerja aktual. Jalankan Roan pada Minggu dan bandingkan fairness tanpa mencampur draf dan event aktual.
5. Arsipkan catatan uji yang tersanitasi, lokasi commit dan laporan. Hapus hanya database disposable atau lingkungan isolasi yang telah disetujui pemilik. Persetujuan terpisah diperlukan sebelum resource hosted, aktivasi, data impor, dan penulisan operasional.
