# Penjadwalan ulang PiketOpt Phase 5

Penjadwalan awal mengisi kebutuhan mingguan. Penjadwalan ulang bekerja pada versi yang telah terbit dan menangani posisi terdampak. Posisi selain lingkup yang diizinkan dipegang tetap. Posisi yang sudah mulai, sedang berjalan, terkonfirmasi, atau dikunci pengurus tidak dipindahkan. Kunci administratif hanya dapat dibuka oleh pengurus dengan keputusan tersendiri sebelum tugas mulai.

## Reguler

1. Saring calon dari roster aktif, kelompok yang sah, kehadiran, ketersediaan, komitmen, izin dan konflik waktu. Calon lintas komitmen biasa berada sebagai calon potensial sampai pengurus menyetujui posisi, calon, izin, semester, minggu, tanggal, dan revisi asal. Pengecualian libur mengikuti mode dataset.
2. Metode lokal untuk satu posisi mengurutkan calon menurut komitmen sama, belum bekerja aktual minggu ini, frekuensi terkonfirmasi lebih rendah, preferensi menghindari pengulangan minggu sebelumnya, dan ID. Tugas mingguan berulang adalah preferensi lunak. Izin tidak mengubah komitmen semester.
3. Beberapa posisi memakai jaringan posisi → santri-jam → santri. Batas kapasitas santri-jam satu menghindari dua tugas bersamaan. Matching maksimum membedakan kegagalan Greedy dari kekurangan kandidat yang terbukti. Jika semua posisi terisi, enumerasi pada ruang pilihan kecil meminimalkan objektif atas jadwal lengkap. Batas default 20.000 kombinasi produk. Di atas batas, matching tetap membuktikan kelayakan, dengan gap eksak kosong.
4. GA memakai satu gen per posisi mutabel, berupa indeks santri yang diurutkan. Dekoder menyisipkan pekerja ke jadwal lengkap. Crossover memilih blok slot dari induk. Mutasi mengambil sampel untuk satu blok. Matching memperbaiki konflik antarposisi. Jadwal lengkap diperiksa lagi sebelum diterbitkan.
5. Pengurus bisa mengizinkan posisi tambahan secara eksplisit untuk versi tertentu. Pratinjau memberitahu daftar posisi, alasan, perubahan dan izin. Persetujuan cakupan tidak memberi izin lintas komitmen secara umum. Regenerasi seluruh jadwal hanya menjadi pembanding analitis.

## Roan

- Sebelum publikasi, izin dan katalog keputusan pengurus menentukan peserta dan kursi. GA menggunakan bobot awal Phase 4. Kapasitas harus sama dengan jumlah peserta. Lokasi, kategori dan bobot paket mengikuti katalog yang disetujui.
- Setelah publikasi, pertahankan kelompok tanpa perubahan kebutuhan atau peserta. Kelompok yang terdampak perubahan kapasitas, penggabungan atau kehilangan peserta menjadi mutabel. Jika katalog tidak cocok dengan kunci, preview mengembalikan alasan infeasible.
- GA memakai crossover siklus, mutasi adaptif pada peserta mutabel, serta inisialisasi campuran Greedy dan matching. Matching mengurangi kursi yang telah diisi peserta beku. Hungarian menambah fungsi biaya gangguan pada biaya kursi.
- ID lama untuk peserta yang bertahan tetap berlaku ketika paket atau nomor kursi berubah. Perlakukan ID Phase 5 sebagai identifier opaque. Kolom paket dan posisi menyatakan keadaan pada versi kini.

## Pelaksanaan

Hasil ditautkan ke posisi yang pertama terbit, versi yang berlaku, dan pekerja aktual. DIGANTIKAN memberi kredit hanya kepada pelaksana. Pengurus bisa mengonfirmasi kegagalan tanpa izin pada pekerja asal sehingga prioritas Ndalem tetap dapat diberikan walaupun pengganti menerima beban. Izin sah, konfirmasi menunggu, dan keterlambatan pengajuan tidak memicu prioritas tanpa fakta terkonfirmasi. Konfirmasi dari menunggu ke aktual mengganti satu proyeksi ledger per ID. Catatan transisi tetap berada di layanan. Roan memakai histori semester yang benar serta pekerjaan reguler aktual sebelum publikasi.

[Layanan Phase 6](application_service_contract.md) · [Rumus gangguan](schedule_disruption.md) · [Alur izin](leave_management_workflow.md)
