# Temuan eksperimen dan bahan presentasi

[Laporan Phase 4 standard](../results/phase4/standard/phase4_summary.md) memuat tabel lengkap, interval, statistik, dan grafik.

## Pertanyaan riset

- **RQ1 dan RQ6 · Kelayakan dan robustness.** Seluruh 51 run yang berhadapan dengan konteks layak menghasilkan penugasan layak. Ketiga percobaan reguler pada paket buntu mendeteksi kekurangan kandidat sebelum GA. Penanganan skenario izin di sini menguji konteks serta batas yang sudah tersedia. Optimasi perubahan dari jadwal terbit merupakan pekerjaan Phase 5.
- **RQ2 · Baseline.** Pada B minggu 5, Greedy, GA awal dan GA terpilih sama dengan minimum eksak reguler pada semua seed yang dinilai. Masalah ini dapat dipecah menjadi blok komitmen yang independen. Enumerasi langsung lebih murah dari GA. Pada Roan satu minggu, kapasitas tetap membuat rata-rata beban proyeksi konstan. Dengan komponen lain bersifat biaya pasangan, Hungarian menjadi solver eksak. Hasilnya lebih baik dalam nilai maupun waktu pada konteks uji utama.
- **RQ3 · Operator dan anggaran.** Pada 4.850 evaluasi development, median Roan turun dari 0,189087 ke 0,070661 untuk kombinasi siklus, adaptif, dan campuran. Uniform secara sendiri juga memperbaiki median menjadi 0,080939. Perubahan jumlah swap atau laju adaptif secara sendiri memberi perubahan kecil. Keragaman akhir yang tinggi pada operator awal bersamaan dengan skor buruk, sehingga data tidak menunjuk konvergensi prematur sebagai satu-satunya penjelasan. Crossover prefiks dapat mengubah asosiasi peserta–tugas yang berguna saat mengisi sisa gen, sedangkan siklus menjaganya pada posisi asal. Tahap anggaran juga menunjukkan perbaikan ketika lebih banyak evaluasi diberikan. Konfigurasi akhir menggabungkan perbaikan operator, inisialisasi, parameter, dan tambahan anggaran.
- **RQ4 · Integrasi.** Dengan operator terpilih dan anggaran yang sama, median konteks penuh turun dari 0,15846 pada A dan 0,15951 pada B menjadi 0,06783 pada C. Median prioritas terpenuhi naik dari 0 ke 100%. B memiliki varians beban lebih rendah (11,0282) daripada C (11,2425). C memperoleh nilai gabungan yang lebih baik melalui komponen prioritas, disertai perubahan pada pengulangan dan penempatan.
- **RQ5 · Lintas minggu.** Enam strategi menghadapi input eksogen dan simulasi izin yang dipasangkan dengan ledger terpisah. Pada akhir minggu 8, median Gini beban adalah 0,0780 untuk GA awal, 0,0465 untuk GA terintegrasi terpilih, dan 0,0457 untuk eksak sekuensial pada tiga replikasi. Baca varians beban kumulatif bersama CV dan Gini. Solusi eksak mingguan adalah pembanding sekuensial dengan riwayatnya sendiri. Sasaran global lintas minggu akan memerlukan formulasi yang menghubungkan keputusan sekarang dan masa depan.

## Sensitivitas bobot

Ketiga profil reguler mempunyai median yang sama pada F mentah dan proporsi G di konteks separabel ini. Pada Roan, profil fokus beban mencapai median varians 9,2323, sedangkan profil fokus kompleks membatasi median penempatan ke kompleks lain sekitar 1,02%. Median prioritas terpenuhi sudah mencapai 100% pada semua profil yang diuji dalam konteks utama. Trade-off tersebut dapat berubah bila jumlah prioritas, tugas bersama, dan tingkat absensi berbeda.

## Perbandingan berpasangan

Semua 10 pasangan seed Roan memberi penalti lebih rendah pada GA terpilih. Median selisih terpilih dikurangi awal adalah −0,135107, dengan efek rank-biserial −1 dan p Holm 0,01172. Sepuluh pasangan reguler memiliki selisih nol. Untuk konteks ablation, perbandingan C dengan A dan B merata-ratakan dua realisasi per seed sebelum uji. Empat kontras menunjukkan selisih median negatif dengan p Holm 0,01172. Inferensi terbatas pada seed, dataset, dan realisasi sintetis yang diuji.

## Kalimat presentasi

GA menjadi metode evolusioner yang diuji. Operator dipilih sesuai bentuk solusi, blok untuk reguler dan keping penugasan berkapasitas untuk Roan. Perbaikan Roan mengurangi gap median held-out dari 333,17% menjadi 15,63%, sementara Hungarian tetap menjadi pembanding unggul untuk formulasi mingguan ini. Ukuran ruang pencarian saja tidak cukup untuk menyatakan GA diperlukan. Penjadwalan reguler independen dapat dipecah per slot dan Roan mingguan memiliki bentuk biaya pasangan.

Angka diperoleh dari data sintetis dengan estimasi beban pekerjaan. Ketelitian kebijakan lapangan bergantung pada data kehadiran, komitmen, dan verifikasi beban oleh pengurus. Phase 5 siap menguji kebijakan perubahan minimal, slot tanpa cadangan, izin dan persetujuan lintas slot, dengan baseline dan laporan kelayakan Phase 4 sebagai referensi.
