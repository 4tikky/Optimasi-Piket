# PiketOpt — paket penyerahan akademik

**Optimasi Penjadwalan Piket Santri di Pondok Pesantren Mahasiswa Nurul Hikmah Tembalang Menggunakan Genetic Algorithm**

## Latar belakang dan tujuan

Piket Reguler perlu mengikuti komitmen santri, ketersediaan di sela kuliah, kebutuhan dua Ndalem, dan riwayat pembagian tugas. Izin yang disetujui dapat memerlukan pengganti tanpa mengubah penugasan lain. Roan pada hari Minggu menambah kebutuhan pembagian beban dan prioritas penempatan. Proyek menghasilkan jadwal yang layak, menyajikan indikator pemerataan dan stabilitas, dan membandingkan Genetic Algorithm (GA) dengan metode yang lebih sederhana serta solusi eksak.

## Dataset dan batasan

Eksperimen terkoreksi menggunakan skenario sintetis `b_with_history`, minggu 5 semester `2026-GENAP` (2–8 Februari 2026), dengan histori dari minggu sebelumnya. Terdapat 98 santri, 24 slot Reguler, 45 posisi Reguler aktif, 44 tugas Roan, dan 98 posisi Roan. Satu-satunya perubahan pada [CSV kebutuhan versi koreksi](../phase6_3c_1_1/research_corrected_demand_v2/kebutuhan_reguler_mingguan.csv) adalah R001 dari tiga menjadi dua pekerja. SHA-256 kedua versi tercatat dalam [metadata eksperimen](experiments/experiment.json). Histori, dataset asli, dan hasil fase terdahulu tetap tersedia. Demo UI menggunakan fixture lokal tersendiri dengan data sintetis dan jam simulasi WIB.

| Aspek | Reguler | Roan |
| --- | --- | --- |
| Kendala keras | Senin–Sabtu, 07.00 atau 16.00 WIB, maksimal dua posisi operasional per slot. Kandidat mengikuti kelompok AB/DS, komitmen, ketersediaan, izin dan pengecualian resmi. Satu santri tidak boleh berada di dua posisi pada waktu sama. | Hari Minggu. Tepat satu tugas untuk setiap peserta tersedia ketika layak. Kapasitas tugas, kelayakan peserta, absensi dan penggabungan tugas yang disetujui harus dipenuhi. |
| Kendala lunak | Pemerataan frekuensi historis dan penugasan baru dalam kelompok komitmen, rotasi dari minggu sebelumnya, penalti tugas berulang dalam minggu ketika relevan. | Pemerataan beban termasuk Reguler yang benar-benar dilaksanakan, rotasi kategori, preferensi lokasi, dan prioritas Ndalem. |
| Kromosom | Urutan kode santri pada posisi petugas yang dikelompokkan menurut slot. | Urutan kode tugas menurut urutan peserta. Jumlah kemunculan kode mengikuti kapasitas tugas. |

Kapasitas anggota komitmen dapat berubah per slot dan berbeda dari kebutuhan petugas. AB meliputi AB Atas, AB Bawah, dan NI di Ndalem Ibu. DS meliputi DS Atas dan DS Bawah di Ndalem Umi. Jika peserta tidak cukup, aplikasi menampilkan kekurangan. Izin penggantian mengikuti batas H−1 pukul 16.00 WIB dan mekanisme persetujuan yang berlaku.

## Objektif, fitness, dan operator

Semua pencarian meminimalkan penalti langsung dengan **fitness = P**. Besaran dalam formula berikut dinormalisasi oleh evaluator. Komponen tanpa peluang yang relevan memperoleh bobot nol.

- **Reguler.** Dalam kasus ini, (P=0{,}80F+0{,}20G+0{,}00E). (F) adalah varians populasi tertimbang frekuensi pascajadwal dalam kelompok komitmen, (G) adalah proporsi posisi bagi pekerja yang sudah bertugas minggu sebelumnya, dan (E) mempenalti tugas berulang di minggu yang sama. (E) tidak aktif pada minggu ini.
- **Roan.** (P=0{,}40B+0{,}25R+0{,}25C+0{,}10K). (B) adalah varians beban proyeksi, (R) mengukur pengulangan kategori, (C) adalah biaya penempatan lintas lokasi, dan (K) adalah penalti prioritas Ndalem yang tidak terpenuhi.
- **Penjadwalan ulang.** Pencarian dibatasi pada posisi yang perlu diperbaiki. Evaluator perbaikan memeriksa penalti Reguler dan perubahan yang dapat dihindari. Nilai sebelum revisi dipakai sebagai diagnostik karena posisi dengan izin aktif sudah tidak layak.

| Modul | Populasi × generasi | Seleksi dan elitisme | Rekombinasi dan mutasi | Anggaran GA |
| --- | --- | --- | --- | ---: |
| Reguler | 200 × 23 | Turnamen 3, 5 elite | Crossover blok slot 0,90, mutasi resampling slot 0,30, inisialisasi layak | 4.685 |
| Roan | 50 × 300 | Turnamen 5, 2 elite | Cycle crossover 0,90, inisialisasi campuran greedy/acak. Swap dengan peluang 0,30 lalu 0,75 setelah 12 generasi stagnan. | 14.450 |

GA memakai repair berbasis pencocokan bila diperlukan. Anggaran dihitung sebagai populasi awal + generasi × (populasi − elite). Parameter berasal dari [Reguler terpilih](../../configs/selected_regular.json) dan [Roan terpilih](../../configs/selected_roan.json).

## Metode dan hasil

Tiga seed GA dan acak adalah **42, 101, 202**. Pencarian acak memperoleh anggaran objektif yang sama dengan GA. Greedy dan eksak deterministik dijalankan sekali per konteks. Kombinasi eksak Reguler berlaku karena slot dapat dipisahkan pada fixture ini. Baseline Roan menggunakan Hungarian pada matriks biaya untuk konteks tetap. Jumlah evaluasi yang dicatat untuk baseline deterministik adalah panggilan evaluator, sehingga angka itu tidak mencakup semua operasi internal solver.

Integrasi memakai rencana Reguler seed 42 yang dipilih untuk reproduksi. Satu izin R001 disetujui sebelum batas waktu, satu pengganti slot yang sama dikonfirmasi, dan satu kejadian lain disimulasikan sebagai ketidakhadiran tanpa izin. Sebanyak 44 dari 45 posisi memiliki pekerja aktual. Seluruh metode Roan menerima ledger Reguler hasil simulasi yang sama. Pekerja pengganti memperoleh kredit aktual dan hasil penugasan Roan dilaporkan sebagai proyeksi.

| Modul | GA, seed 42 / 101 / 202 | Acak, seed 42 / 101 / 202 | Greedy | Eksak |
| --- | --- | --- | ---: | ---: |
| Reguler | 0,109684 / 0,109684 / 0,109684 | 0,301814 / 0,292926 / 0,315148 | 0,109684 | 0,109684 |
| Roan | 0,049923 / 0,050181 / 0,047594 | 0,209252 / 0,212168 / 0,205514 | 0,197745 | 0,042416 |

Semua hasil layak, memenuhi 100% posisi, dan memiliki nol pelanggaran keras. GA Reguler menyamai greedy dan solusi eksak pada ketiga seed. GA Roan selalu mengungguli acak dan greedy, dengan selisih absolut 0,005178–0,007765 dari Hungarian. Runtime GA Reguler 0,95–2,82 detik dan Roan 6,00–12,17 detik. Runtime per metode dan seed, evaluasi aktual, dan cakupan tercatat di [tabel perbandingan](experiments/comparison.csv). Log eksperimen menggunakan satu thread BLAS dan runtime bergantung pada mesin serta beban lokal.

**Konvergensi.** Seed 42 memperoleh nilai terbaik pertama pada generasi 12 untuk Reguler dan 285 untuk Roan. Data seluruh seed tersedia di [CSV konvergensi](experiments/convergence.csv). Unduh grafik [PNG](experiments/convergence.png) atau [SVG](experiments/convergence.svg).

![Kurva penalti GA dan acak, dengan garis pembanding eksak per modul](experiments/convergence.png)

**Pemerataan.** Varians beban aktual kumulatif sebelum Roan 13,9081. Proyeksi setelah Roan GA seed 42 menghasilkan varians 10,2445 dan Gini turun dari 0,10611 menjadi 0,07801. Varians frekuensi Reguler aktual 0,82684. Satu dari satu prioritas Ndalem terpenuhi. Unduh grafik [PNG](experiments/fairness.png) atau [SVG](experiments/fairness.svg).

![Varians dan Gini sebelum Roan dan setelah alokasi Roan](experiments/fairness.png)

**Penjadwalan ulang.** Kasus satu izin menghasilkan 44 dari 45 posisi dipertahankan (97,78%), satu perubahan wajib, nol perubahan tambahan, dan nol posisi belum terisi. GA seed 42 dan pencarian eksak memberi penalti akhir yang sama, 0,097273. Evaluator perbaikan mencatat 4.686 evaluasi untuk GA dan 3 untuk eksak. Waktu, komponen objektif, dan perubahan tersedia pada bagian `repair` di [metadata](experiments/experiment.json).

## Reproduksi dan perekaman

Prasyarat demo adalah Linux termasuk WSL2, Python 3.12, Node sesuai Vite, Chromium, dan dua port loopback kosong (55173 dan 8764). Jalankan dari root repositori pada checkout paket ini. `pgserver` menyiapkan PostgreSQL disposable. Fixture memakai token lokal bertanda tangan dan login aplikasi pada dua peran.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e . -r backend/requirements.txt 'pgserver==0.1.4'
npm --prefix frontend ci
export PLAYWRIGHT_CHROMIUM_EXECUTABLE="$(command -v chromium || command -v chromium-browser)"
env -u DATABASE_URL PYTHONPATH=.:src OPENBLAS_NUM_THREADS=1 \
  python -m scripts.run_academic_demo --screenshots /tmp/piketopt-screenshots
PYTHONPATH=.:src OPENBLAS_NUM_THREADS=1 \
  python -m scripts.run_academic_submission --output /tmp/piketopt-experiment-new
```

Gunakan direktori keluaran eksperimen yang kosong. Jika Chromium sistem belum tersedia dan dependensi browser sudah terpenuhi, jalankan `npm --prefix frontend exec -- playwright install chromium` lalu set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` ke executable unduhan Playwright.

1. Jalankan demo otomatis sekali sampai tuntas. Buka hasil tangkapan layar yang baru atau [arsip PNG demo](screenshots/). Untuk merekam, siapkan OBS atau perekam desktop pada 1920×1080, aktifkan mikrofon, dan rekam layar yang menampilkan browser. Tambahkan `--headed` ke perintah demo untuk memperlihatkan Chromium secara langsung. Gunakan `--spec commitments.spec.ts`, `--spec weekly.spec.ts`, atau `--spec workflow.spec.ts` pada pengambilan terpisah.
2. Rekam pembuka sekitar 30 detik dengan judul, alasan koreksi R001, dan batas dua pekerja. Masukkan [layar login](screenshots/01-login.png), [matriks AB](screenshots/admin-matrix-ab.png), [matriks DS](screenshots/admin-matrix-ds.png), [dialog kapasitas 7](screenshots/slot-capacity.png), dan [konfirmasi langsung Santri](screenshots/commitment-consent.png). Jelaskan bahwa kuota keanggotaan komitmen 7 tidak menambah jumlah pekerja Reguler di atas dua.
3. Lanjutkan sekitar satu menit dari [inisialisasi input](screenshots/weekly-initialization.png) ke [hasil GA Reguler](screenshots/08-hasil-optimasi.png) dan [matriks jadwal](screenshots/07-kalender-reguler.png). Tampilkan satu penggantian dan [hasil Roan](screenshots/09-jadwal-roan.png). Jam fixture maju hanya di database lokal sehingga tenggat dan konfirmasi tetap diperiksa oleh aturan aplikasi.
4. Tutup dengan [analitik aplikasi](screenshots/13-analitik-optimasi.png), grafik konvergensi, grafik pemerataan, dan tabel penalti. Simpan rekaman sebagai MP4. Angka di layar demo aplikasi dan di paket eksperimen dapat berbeda karena alur demo memakai data eksekusi sintetis tersendiri.

Untuk berjaga jika perubahan UI otomatis terlalu cepat saat rekaman, tahan tiap PNG 5–10 detik dan beri narasi pada transisi. Untuk eksplorasi manual, jalankan versi loopback berikut. Masukkan tiga nilai lokal berbeda dengan minimal 16 karakter. Buka Chrome biasa untuk Pengurus `pengurus@piketopt.test` dan jendela privat untuk Santri `s001@piketopt.test`. Hentikan server dengan Ctrl+C setelah selesai.

```bash
read -rs -p 'Sandi demo Pengurus: ' PIKETOPT_DEMO_ADMIN; printf '\n'
read -rs -p 'Sandi demo Santri: ' PIKETOPT_DEMO_STUDENT; printf '\n'
read -rs -p 'Kunci jam fixture: ' PIKETOPT_E2E_CONTROL; printf '\n'
export PIKETOPT_DEMO_ADMIN PIKETOPT_DEMO_STUDENT PIKETOPT_E2E_CONTROL
env -u DATABASE_URL PYTHONPATH=.:src OPENBLAS_NUM_THREADS=1 \
  python -m scripts.run_academic_demo --manual
unset PIKETOPT_DEMO_ADMIN PIKETOPT_DEMO_STUDENT PIKETOPT_E2E_CONTROL
```

## Verifikasi paket

Empat skenario Playwright lokal lulus secara kumulatif. Tiga skenario komitmen, konflik lintas kelompok, dan inisialisasi minggu lulus pada run awal. Alur lengkap Reguler hingga Roan lulus pada pengulangan setelah assertion dua pekerja memakai kunci slot API yang benar. TypeScript dan build produksi lulus. Dua peringatan dependensi Zod/Rollup muncul saat build. Empat perbaikan P1 memakai baseline terverifikasi dengan 170 tes Python dan 12 regresi PostgreSQL terarah. Suite Python lengkap tidak diulang karena kode aplikasi tidak berubah. Bukti tersedia pada [laporan hotfix](../phase6_3c_1_2_hotfix/test_report.txt).

## Kesimpulan dan batas interpretasi

Batas dua pekerja dapat dipenuhi pada fixture terkoreksi, dan penggantian lokal mempertahankan 97,78% jadwal. Baseline eksak merupakan pilihan yang kuat untuk struktur sederhana pada minggu ini. Eksperimen tiga seed di satu minggu sintetis mendukung reproduksi dan perbandingan deskriptif, belum mendukung klaim signifikansi statistik atau keunggulan pada seluruh jenis skenario. Varians sesudah Roan adalah proyeksi penugasan, sementara kejadian Reguler adalah pelaksanaan sintetis pada alur simulasi. Data dan deployment hosted tidak diubah.
