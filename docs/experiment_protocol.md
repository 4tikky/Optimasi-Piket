# Protokol eksperimen diagnostik

Jalankan dari akar repo dengan dependensi pada requirements.txt. Empat skrip default memakai b_with_history, semester aktif 2026-GENAP, dan minggu 5. Semua jadwal dan grafik berasal dari eksekusi kode. Metadata menyimpan parameter, seed, identitas dataset, skala normalisasi, waktu eksekusi, dan versi kode bila tersedia.

- Reguler dan Roan standalone memiliki baseline referensi, Random Feasible satu undian, Greedy, dan pembanding eksak ketika berlaku. Roan standalone memakai histori sebelum minggu target kecuali diberikan publikasi reguler beserta konfirmasi. Integrasi menggunakan keadaan yang dihitung ulang setelah pelaksanaan simulasi.
- Ablation A memakai histori saja, B menambah beban reguler aktual, dan C menambah prioritas. Ketiganya memakai peserta, paket, seed, profil pelaksanaan, dan anggaran GA yang sama. Nilai yang dibandingkan berasal dari evaluasi penuh yang sama. Laporkan juga perubahan komponen, karena skor gabungan dapat membaik saat suatu komponen memburuk.
- Demo multiweek dimulai minggu 5 dan berjalan empat minggu. Seed GA dan pelaksanaan bertambah satu setiap minggu. Komitmen tetap dan waktu kuliah mingguan bervariasi dari fixture. Beban aktual hanya bertambah ketika pelaksanaan disimulasikan terkonfirmasi.
- Hasil pilot mahasiswa dicatat sebagai laporan lama. CSV jadwal reguler yang tersedia dapat dinilai ulang dengan model ini. Ketiga notebook pilot dan rumus normalisasi lama tidak tersedia sehingga reproduksi numerik pilot tidak diklaim.

## Phase 4

Gunakan seed berpasangan pada semua metode, bandingkan waktu dan gap terhadap baseline eksak, serta ukur perubahan komponen secara terpisah. Uji beberapa ukuran populasi dan laju operator setelah menetapkan anggaran evaluasi. Untuk Roan, selidiki sensitivitas bobot dan bentuk masalah yang sungguh menggandeng minggu atau tugas. Untuk reguler, pisahkan skenario yang dapat didekomposisi dari skenario yang memiliki dependensi lintas slot. Laporkan distribusi kualitas, interval ketidakpastian, dan pengecualian infeasible. Hindari klaim umum dari satu seed atau struktur pencarian teoretis.
