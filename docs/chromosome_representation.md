# Representasi kromosom

Kedua modul memakai tuple integer berbasis nol. Pemetaan dibangun dari ID string yang diurutkan. Daftar pemetaan tercatat di detail JSON agar ID yang memiliki celah tetap bisa dipulihkan.

## Reguler

Satu blok memuat seluruh posisi pada satu slot, diurutkan berdasarkan ID slot dan nomor posisi. Jika R001 memiliki tiga posisi dan R002 satu, empat gen pertama adalah tiga kode santri untuk R001 lalu satu kode santri untuk R002. Kode menunjuk roster semester aktif. Panjangnya Σ_s d_s, misalnya 46 pada B minggu 5. Untuk keperluan diversitas, daftar pekerja setiap blok diurutkan, sehingga membalik posisi dua pekerja dalam slot yang sama menghasilkan representasi semantik yang sama.

## Roan

Posisi gen menunjuk peserta tersedia yang diurutkan berdasarkan ID santri. Nilai gen menunjuk ID paket aktif yang diurutkan. Bila P005 berkapasitas satu dan T010 berkapasitas dua, contoh kromosom valid adalah [1, 1, 0]. Peserta pada posisi pertama dan kedua menerima T010, peserta terakhir menerima P005. Multiplikitas memenuhi kapasitas. Paket gabungan tetap satu tugas, memakai kategori mingguan pengurus, misalnya Pekerjaan gabungan. ID paket nonaktif tidak ada dalam pemetaan.

Ekspor jadwal menyimpan semester, minggu, tanggal, dan ID penugasan stabil. Panjang kromosom ditentukan sekali per run. Kedua kromosom memiliki pemetaan dan panjang sendiri.
