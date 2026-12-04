# Laporan implementasi PiketOpt Phase 2 dan 3

Eksperimen default memakai b_with_history, semester aktif 2026-GENAP, dan minggu 5. Dataset serta hasil Phase 1.1 dipertahankan. Perubahan pada generator lama hanya menyesuaikan impor agar generator dapat dipakai sebagai modul Python.

## Implementasi dan reproduksi

- Paket src/piketopt memuat loader, problem reguler dan Roan, loop GA, baseline, ledger pelaksanaan, pipeline, CLI, ekspor, serta grafik. Empat skrip run_*.py menjalankan diagnostik. Tes baru ada di tests/test_ga_engine.py.
- GA A membentuk 46 gen pada B/M5. Posisi adalah slot dan nomor petugas. Nilai adalah indeks nol santri pada roster aktif yang diurutkan. GA B membentuk 98 gen. Posisi adalah peserta yang diurutkan, nilai adalah indeks nol dari paket aktif yang diurutkan. ID asli dan mapping tersimpan bersama CSV dan JSON.
- Konfigurasi memakai 50 individu, 100 generasi, crossover 0,8, mutasi per keturunan 0,2, turnamen 3, elit 2, seed GA 42, dan early stopping nonaktif. Seed pelaksanaan 2026 terpisah. Platform eksekusi Python 3.12.14.
- Total tes 45 lulus, termasuk 24 tes Phase 1.1. Tes membandingkan solusi mainan dengan enumerasi, serta memeriksa kapasitas, history, reproduktibilitas, dan ablation. Paket c_reguler_buntu ditolak oleh CLI dengan status TIDAK_LAYAK dan kode keluar 2 karena R012 posisi 2 tanpa kandidat.

[Laporan tes](test_report.txt) · [Kontrak kromosom](../../docs/chromosome_representation.md) · [Formulasi](../../docs/mathematical_formulation.md) · [Normalisasi](../../docs/fitness_design.md)

## Jadwal dan baseline

| Metode | Reguler B/M5 | Roan hanya histori | Roan konteks penuh |
|---|---:|---:|---:|
| GA | 0,110619 | 0,179859 | 0,191526 |
| Referensi | 0,110619 | 0,159709 | 0,243479 |
| Random Feasible | 0,510739 | 0,272465 | 0,345181 |
| Greedy | 0,110619 | 0,106006 | 0,161662 |
| Eksak per slot / Hungarian | 0,110619 | 0,040461 | 0,042700 |

GA reguler menghasilkan jadwal layak dengan F mentah 0,065476, batas F 0,834184, F ternormalisasi 0,078491, dan G 11/46. Bobot efektif F dan G masing-masing 0,8 dan 0,2. E serta D tidak aktif. Waktu GA standalone 0,332 detik. Gap terhadap enumerasi 0% pada submasalah yang independen.

Roan standalone memberi 98 peserta tepat satu dari 44 tugas. Varians sebelum Roan 12,8560 dan setelah penugasan terproyeksi 11,8038. Waktu GA 0,541 detik. Pada integrasi, varians sebelum Roan 12,8301 dan proyeksi setelah Roan 12,2425. Hungarian memperoleh nilai lebih rendah pada kedua konteks Roan. Varians dapat dilinearkan dalam satu minggu karena rata-rata proyeksi tetap ketika kapasitas dipenuhi. Data ini mendukung baseline eksak sebagai pembanding kuat.

[Reguler](regular/evaluasi_reguler.csv) · [Roan standalone](roan/evaluasi_roan.csv) · [Roan terintegrasi](integrated/evaluasi_roan.csv)

## Integrasi dan ablation

Dari 46 posisi reguler terbit, 41 disimulasikan selesai, dua berizin dan tiga tidak hadir tanpa izin. Sebanyak 123 unit beban reguler masuk ke konteks Roan, berdasarkan bobot 3 per pelaksanaan. Ketiga ketidakhadiran memicu prioritas. Sembilan puluh delapan tugas Roan kemudian disimulasikan selesai. Tidak ada pengganti otomatis dalam run ini.

| Varian | Fitness evaluasi penuh | Varians | SD | Pengulangan | Prioritas terpenuhi | Pelanggaran |
|---|---:|---:|---:|---:|---:|---:|
| A_histori | 0,262947 | 12,0996 | 3,4785 | 7,14% | 0/3 | 0 |
| B_beban_aktual | 0,259065 | 12,2017 | 3,4931 | 8,16% | 0/3 | 0 |
| C_beban_dan_prioritas | 0,191526 | 12,2425 | 3,4989 | 13,27% | 3/3 | 0 |

Setiap varian memakai 4.850 evaluasi. Varian penuh memperoleh penalti gabungan terendah, didorong oleh pemenuhan prioritas Ndalem. Varian histori memiliki varians dan pengulangan lebih rendah pada run ini. Waktu dan distribusi lintas kompleks setiap varian tersimpan di CSV.

[Ablation lengkap](integrated/evaluasi_integrasi.csv) · [Keadaan penghubung](integrated/kondisi_penghubung.csv)

## Demonstrasi empat minggu

| Minggu | Reguler selesai | Roan selesai | Varians beban aktual kumulatif | Varians frekuensi reguler kumulatif |
|---|---:|---:|---:|---:|
| 5 | 41 | 98 | 12,2425 | 0,7776 |
| 6 | 43 | 98 | 15,3679 | 1,1276 |
| 7 | 43 | 98 | 19,1055 | 1,4802 |
| 8 | 43 | 98 | 20,4757 | 1,7540 |

Ledger dimulai dari 584 catatan Phase 1.1 sebelum minggu 5. Selama demo, 170 pelaksanaan reguler dan 392 pelaksanaan Roan selesai dalam simulasi. Riwayat izin/ketidakhadiran tercatat dengan beban nol. Data masukan minggu 6–8 dihasilkan di memori dari generator lama. Demo tidak memakai hasil eksekusi masa depan dari referensi.

[Evaluasi multiweek](multiweek/evaluasi_multiweek.csv) · [Ledger simulasi](multiweek/riwayat_simulasi.csv)

## Audit pilot, batasan, dan kesiapan

- Tiga notebook pilot yang disebut di brief tidak ditemukan di repo atau workspace. Angka sebelumnya adalah laporan mahasiswa. CSV reguler yang dikirim sebelumnya diperiksa dan dinilai ulang pada 0,110619, setara dengan minimum model ini. Nilai lama 0,175048 dan runtime 9,565 detik tidak direproduksi. Normalisasi pilot tidak diketahui. Penurunan varians standalone Roan yang dijalankan di sini juga dihitung dengan konteks dan jadwal baru. Sel kode notebook demo baru telah dijalankan melalui Python, tanpa sesi Jupyter interaktif.
- Eksperimen ini memakai satu seed utama dan fixture sintetis. Bobot, pengelompokan, peluang ketersediaan, profil izin serta kelayakan prioritas Ndalem perlu tinjauan mahasiswa dan pengurus untuk penggunaan lapangan. Kapasitas dan paket Roan berasal dari keputusan yang sudah disediakan.
- Phase 4 siap mengukur stabilitas beberapa seed berpasangan, gap dan runtime, sensitivitas bobot, serta fairness per komponen. Pisahkan kasus reguler independen dari kasus yang menggandeng slot dan bandingkan Roan dengan Hungarian. Hasil ini belum mendukung kesimpulan umum tentang keunggulan GA.

## Grafik

- [regular · baseline_reguler](regular/baseline_reguler.png)
- [regular · frekuensi_per_kelompok](regular/frekuensi_per_kelompok.png)
- [regular · konvergensi_reguler](regular/konvergensi_reguler.png)
- [roan · baseline_roan](roan/baseline_roan.png)
- [roan · beban_sebelum_dan_sesudah](roan/beban_sebelum_dan_sesudah.png)
- [roan · konvergensi_roan](roan/konvergensi_roan.png)
- [integrated · baseline_reguler](integrated/baseline_reguler.png)
- [integrated · baseline_roan](integrated/baseline_roan.png)
- [integrated · beban_sebelum_dan_sesudah](integrated/beban_sebelum_dan_sesudah.png)
- [integrated · distribusi_lintas_kompleks](integrated/distribusi_lintas_kompleks.png)
- [integrated · fitness_konteks_penuh](integrated/fitness_konteks_penuh.png)
- [integrated · frekuensi_per_kelompok](integrated/frekuensi_per_kelompok.png)
- [integrated · konvergensi_reguler](integrated/konvergensi_reguler.png)
- [integrated · konvergensi_roan](integrated/konvergensi_roan.png)
- [integrated · pengulangan_kategori](integrated/pengulangan_kategori.png)
- [integrated · prioritas_terpenuhi](integrated/prioritas_terpenuhi.png)
- [multiweek · multiweek_beban_aktual](multiweek/multiweek_beban_aktual.png)
- [multiweek · multiweek_frekuensi_reguler](multiweek/multiweek_frekuensi_reguler.png)
