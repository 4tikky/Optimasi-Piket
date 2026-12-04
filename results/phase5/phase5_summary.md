# Laporan eksperimen PiketOpt Phase 5

Phase 5 menambahkan layanan izin, kandidat, persetujuan, preview, jadwal immutable berversi, tugas aktual, serta perbaikan lokal, eksak dan GA. Skenario memakai salinan diskret Phase 1.1 dan fixture sintetis. Dataset dan hasil sebelumnya tersedia pada commit sebelumnya tanpa perubahan.

Sebanyak **158 run pembanding** tercatat, terdiri atas 113 reguler dan 45 Roan. Totalnya 141 hasil layak, 5 tidak layak, 3 memerlukan persetujuan lintas slot, 3 menunggu keputusan pengurus, 2 Greedy gagal walaupun matching layak, dan 4 pembanding lokal tidak berlaku pada multi-izin. Eksperimen stokastik representatif menggunakan 10 seed berpasangan. Pemeriksaan integrasi dan status pelaksanaan dilaporkan terpisah.

## Pembanding reguler

| Kasus | Metode | Perubahan wajib | Perubahan tambahan | Preservasi | Waktu |
|---|---|---:|---:|---:|---:|
| S1 | Lokal | 1 | 0 | 97,92% | 0,003 detik |
| S1 | GA parsial | 1 | 0 | 97,92% | median 0,319 detik |
| S1 | Regenerasi analitis | median 1 | median 15 | median 66,67% | median 0,445 detik |
| S2 | Eksak | 2 | 0 | 95,83% | 0,004 detik |
| S5 | Eksak setelah persetujuan | 3 | 0 | 93,75% | 0,005 detik |
| S6 | Eksak | 2 | 0 | 95,83% | 0,004 detik |
| S6 | GA parsial | 2 | 0 | 95,83% | median 0,419 detik |
| S6 | Regenerasi analitis | median 2 | median 14,5 | median 65,63% | median 0,464 detik |
| S14 | Eksak, libur | 1 | 0 | 87,50% | 0,003 detik |

Kasus S3 menunjukkan input yang tetap tidak layak karena tidak ada calon hadir yang dapat mengisi posisi. S4 memiliki calon di luar slot dan status BUTUH_PERSETUJUAN. S5 terisi penuh dengan keputusan yang dibatasi posisi serta santri. Pada S6, Greedy buntu karena memakai satu calon yang juga dibutuhkan posisi kedua. Matching menempatkan calon luar yang telah disetujui pada posisi pertama sehingga calon sekomitmen tersedia untuk posisi kedua. Di semua kasus reguler yang menguji GA parsial, gap median terhadap enumerasi pada cakupan yang sama adalah 0%. D pada lingkup izin ketat bernilai nol karena semua posisi tidak terdampak dipegang tetap.

S7 tetap tertahan setelah izin terlambat disetujui tanpa keputusan untuk menangani. S7B layak setelah penanganan secara eksplisit diizinkan. S8 menolak pengajuan pada posisi yang telah selesai. Hasil eksak yang layak dapat diterbitkan dengan riwayat revisi. Regenerasi analitis memakai cakupan lebih luas dan hanya dinilai sebagai pembanding.

## Pembanding Roan

S9 memberi **95/95** dan S10 **88/88** peserta tepat satu kursi dalam seluruh 10 seed masing-masing. Aturan merge dan perubahan kapasitas memakai keputusan yang tersedia. S12 menolak selisih satu kursi sebelum optimasi.

| S11 pascapublikasi | Fitness | Waktu | Total perubahan | Tambahan |
|---|---:|---:|---:|---:|
| Eksak terbatas | 0,162778 | 0,00095 detik | 6 | 0 |
| Greedy terbatas | 0,162778 | 0,00057 detik | 6 | 0 |
| GA terbatas | median 0,162778 | median 2,471 detik | median 6 | median 0 |
| Eksak cakupan analitis | 0,162778 | 0,00134 detik | 6 | 0 |
| Regenerasi GA, cakupan analitis | median 0,555963 | median 2,034 detik | median 90,5 | median 84,5 |

Eksak terbatas mempertahankan **92 dari 98** penugasan asal secara semantik. Enam perubahan wajib mencakup tiga peserta yang keluar dan tiga pemindahan struktural. Satu migrasi ekuivalen dari paket lama ke paket gabungan dilaporkan terpisah. GA terbatas mencapai gap median 0% terhadap eksak di cakupan itu. Pada cakupan analitis, regenerasi awal memiliki gap median **241,55%** ketika dinilai ulang dengan objektif gangguan yang sama. Perbandingan eksak dan GA menggunakan hard constraints yang sama pada setiap lingkup. Waktu yang dicatat adalah waktu metode pada konteks masing-masing.

## Pelaksanaan dan integrasi

- S13: S057 menerima **3 unit** kredit pengganti dan S048 menerima **0**. Pada izin sah, prioritas Ndalem asal tetap nonaktif. Pada kegagalan tanpa izin yang dikonfirmasi secara eksplisit, pekerja asal mendapat prioritas. Riwayat menunggu tidak menambah kredit.
- S15: Jadwal reguler terbit **46 posisi**, dengan **45 selesai** aktual, satu di antaranya oleh pengganti. Total **135 unit beban reguler** masuk ke Roan. Satu petugas mangkir terkonfirmasi dan prioritasnya terpenuhi. Roan terbit awal **98** peserta, disesuaikan ke **95** dengan katalog resmi fixture, lalu **95** penyelesaian dicatat. Ledger bertambah dari **584 menjadi 725** catatan (46 reguler termasuk satu mangkir, ditambah 95 Roan).
- Cakupan publikasi dan penyelesaian aktual dipisah. Ekspor jadwal mencatat ID stabil dan revisi. Ekspor ledger mencatat pekerja asal, pekerja versi baru, pelaksana aktual, serta keputusan yang mendukung perubahan.

## Verifikasi dan batasan

Seluruh **78 tes** lulus, termasuk 55 tes lama dan 23 tes Phase 5. Pengecekan mencakup cutoff inklusif, perlindungan snapshot, izin lintas slot, preview kadaluwarsa, kandidat tumpang tindih, kesetaraan biaya Hungarian, dan konfirmasi tanpa penghitungan ganda.

Penggantian tunggal yang tersedia dapat diselesaikan dengan peringkat lokal. Matching atau enumerasi memberikan pembanding efisien saat kandidat bertumpang tindih, sementara GA parsial menjadi metode yang dapat diuji pada ruang mutabel lebih rumit. Eksperimen ini memakai leave simulasi, bobot eksperimental, katalog yang disediakan, dan batas waktu mulai tugas sintetis untuk Roan. Kebijakan darurat perlu validasi pengurus. Status layak pada fixture sintetis belum menjadi bukti efektivitas produksi.

**Siap untuk Phase 6 pada lapisan domain.** Layanan mempunyai objek bertipe, error terstruktur, audit, keputusan eksplisit, dan preview tanpa mutasi jadwal. Integrasi antarmuka selanjutnya perlu otorisasi dari sumber tepercaya, persistensi dan transaksi.

[Laporan tes](test_report.txt) · [Desain kasus](../../docs/rescheduling_experiment_design.md) · [Kontrak aplikasi](../../docs/application_service_contract.md)

## Grafik
- [01_sebelum_sesudah](figures/01_sebelum_sesudah.png)
- [02_total_dan_avoidable](figures/02_total_dan_avoidable.png)
- [03_preservasi](figures/03_preservasi.png)
- [04_runtime](figures/04_runtime.png)
- [05_kelayakan](figures/05_kelayakan.png)
- [06_fairness_reguler](figures/06_fairness_reguler.png)
- [07_fairness_roan](figures/07_fairness_roan.png)
- [08_ga_vs_eksak](figures/08_ga_vs_eksak.png)
- [09_ketersediaan_kandidat](figures/09_ketersediaan_kandidat.png)
- [10_workflow](figures/10_workflow.png)
- [11_integrasi](figures/11_integrasi.png)
- [12_robustness](figures/12_robustness.png)
