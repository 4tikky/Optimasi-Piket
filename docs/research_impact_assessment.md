# Dampak koreksi aturan bagi penelitian

Inventaris otomatis memeriksa CSV kebutuhan Reguler semua delapan skenario. Satu record di skenario b_with_history melampaui dua pekerja, yaitu R001 pada 2 Februari 2026 di minggu 5. Cold start, transisi/libur, dan lima skenario dinamis yang diperiksa tidak memiliki baris di atas dua. Lihat SHA-256 sumber, konfigurasi terpilih, dan varian koreksi di `results/phase6_3c_1_1/research_comparison.json`.

Notebook pilot, hasil Phase 2/3, tuning Phase 4, dan hasil Phase 5 memakai artefak asli. Run Phase 2/3 yang mulai dari b_with_history minggu 5 dan eksperimen yang memakai outputnya berpotensi berubah. Analisis multi-minggu dan Roan terintegrasi bisa terpengaruh secara tidak langsung melalui perubahan penugasan serta kredit aktual minggu sebelumnya. Pembanding eksak dan Hungarian tetap disimpan. Hasil lama valid terhadap eksperimen yang tercatat dengan asumsi aslinya. Untuk kesimpulan pada aturan operasional baru, gunakan hasil yang diulang pada input terkoreksi.

## Eksperimen target

Jalankan `PYTHONPATH=.:src python scripts/audit_corrected_regular.py` dengan dependensi riset. Script membuat varian CSV R001 3→2 di direktori hasil baru. Pemetaan komitmen, histori, ketersediaan, roster, seed 42, dan parameter GA lainnya tetap sama. Dataset asli tidak ditimpa. Perubahan menghasilkan 45 penugasan dibanding 46 di konteks awal. GA, greedy dan metode eksak mencapai penalti yang sama di masing-masing konteks. Jadwal referensi awal tidak sesuai dengan jumlah posisi pada dataset terkoreksi.

Nilai absolut penalti memakai normalisasi untuk konteks masing-masing. Penurunan nilai absolut lintas konteks tidak mengukur peningkatan algoritme. Kapasitas komitmen dinamis dapat mengubah kumpulan kandidat. Eksperimen terpisah diperlukan ketika mengevaluasi dampaknya terhadap fairness.

## Rencana pengulangan lengkap

Bekukan versi data, parameter, seed, anggaran evaluasi, baseline dan hardware pada manifest baru. Ulangi kelayakan dan seluruh pembanding pada minggu yang berubah, ulangi jalur terintegrasi dengan kredit untuk pekerja aktual, lalu ulangi tuning, ablation dan rescheduling jika bagian eksperimennya memiliki input atau ledger yang bergantung pada hasil lama. Laporkan statistik antar-seed, runtime, dan perubahan editorial pada kesimpulan. Pertahankan seluruh hasil lama dan label eksperimen sintetis.
