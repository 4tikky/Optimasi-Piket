# Tuning bertahap

1. Uji satu baseline dan tujuh variasi operator Roan dengan populasi 50, 100 generasi, crossover 0,8, mutasi 0,2, turnamen 3 dan elit 2. Reguler memakai operator blok asli.
2. Uji populasi 30, 50, 100 dan 200 dengan jumlah generasi yang menargetkan anggaran mendekati 4.850. Uji pula 50, 100, 200 dan 300 generasi dengan populasi tetap 50.
3. Ambil konfigurasi peringkat teratas pada tahap 2. Uji subset kombinasi laju crossover dan mutasi yang dicatat pada manifest. Sel kosong pada heatmap berarti kombinasi belum diuji.
4. Uji subset turnamen dan elit pada kandidat tahap 3. Elit dapat mengubah jumlah evaluasi sehingga anggaran aktual dilaporkan.
5. Bandingkan shortlist, jangkar operator, pemenang anggaran, dan konfigurasi awal. Konfigurasi identik dirujuk ke checkpoint yang sama. Urutkan tingkat kelayakan, median, simpangan baku, anggaran terukur, dan waktu sebagai pemutus seri terakhir. Fitness dibulatkan ke 10 desimal untuk pemeringkatan agar perbedaan presisi float tidak mendominasi.
6. Bekukan pilihan per modul. Jalankan held-out dan jangan memasukkan skornya pada pemilihan. Standard dan Extended adalah versi eksperimen terpisah. Mengubah konfigurasi menghasilkan fingerprint baru.

Peningkatan pada anggaran sama menilai efek perubahan operator atau populasi. Peningkatan ketika jumlah generasi meningkat juga mencerminkan tambahan komputasi. Hasil penelitian mengutamakan median dan kestabilan sesuai konteks, bukan skor satu run yang kebetulan paling baik.

- [Konfigurasi reguler terpilih](../configs/selected_regular.json)
- [Konfigurasi Roan terpilih](../configs/selected_roan.json)
- [Desain eksperimen](phase4_experiment_design.md)
