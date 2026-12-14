# Verifikasi rotasi Reguler empat minggu

Uji lokal memakai semester sintetis baru berisi 98 santri, 24 slot dengan dua posisi, grid kehadiran identik pada empat minggu, dan konfigurasi Reguler terpilih dengan seed 42. Tidak ada pelaksanaan aktual dalam periode pembandingan. Kolom **sebelum** menjalankan GA terpilih terhadap state ledger aktual yang kosong pada tiap minggu, sesuai jalur lama. Kolom **sesudah** menggunakan empat permintaan API identik secara berurutan. UI multiweek menggunakan endpoint yang sama. Artefak uji terdahulu dan benchmark akademik tetap tersimpan.

| Ukuran | Sebelum | Sesudah |
| --- | ---: | ---: |
| Penugasan per minggu | 48, 48, 48, 48 | 48, 48, 48, 48 |
| Pekerja unik selama empat minggu | 48 | 98 |
| Santri tanpa penugasan | 50 | 0 |
| Santri dengan 1 / 2 / 3 / 4 tugas | 0 / 0 / 0 / 48 | 28 / 54 / 8 / 8 |
| Varians populasi frekuensi kumulatif | 3,998334 | 0,692212 |
| Pekerja yang mengulang antarpekan M1→M2, M2→M3, M3→M4 | 48, 48, 48 | 12, 12, 12 |
| S001 pada M1 / M2 / M3 / M4 | 1 / 1 / 1 / 1 | 1 / 0 / 1 / 0 |
| Pelanggaran kendala keras | 0 | 0 |
| Event eksekusi ditulis oleh optimasi | 0 | 0 |

S001 terpilih empat kali pada baseline fixture ini. Pengamatan S001 tidak terpilih pada roster hosted tidak direproduksi dengan data sintetis ini. Perbaikannya memberi rotasi berdasarkan frekuensi dan komitmen, tanpa aturan khusus untuk S001. Setelah perbaikan, seluruh santri sintetis yang layak memperoleh tugas. Empat slot dengan tepat dua kandidat masih memakai kedua kandidat setiap minggu. Empat slot dengan tiga kandidat juga membutuhkan sedikitnya satu pekerja berulang per transisi untuk memenuhi dua posisi.

- [Frekuensi per santri dan minggu](frekuensi.csv)
- [Penugasan per minggu, slot, dan posisi](penugasan.csv)

Backend memilih satu versi per minggu menggunakan prioritas jadwal terbit versi terbaru. Jika belum terbit, backend memilih draf valid dari run selesai dengan waktu pembuatan terbaru dan ID sebagai pemecah seri. Draf kedaluwarsa, dengan cap lama, atau dengan dependensi berubah dilewati. Sumber dan minggu yang terlewat tampak di diagnosis. Penerbitan draf dengan penugasan yang sama mempertahankan dependensi. Penugasan atau jadwal sumber yang berubah menahan publikasi draf turunannya. Jadwal yang sudah terbit tetap melalui alur reparasi.

Tes lanjutan mencatat satu penggantian aktual setelah pembandingan berakhir. Minggu kedua kemudian memakai 1 penugasan aktual untuk pengganti dan 47 proyeksi tersisa, tanpa menambah frekuensi petugas rencana pada posisi yang sudah dikonfirmasi. Roan memperoleh kredit beban dari pelaksanaan aktual tersebut dan tetap tidak menerima proyeksi. Kapasitas, izin, histori dan output eksperimen asli tidak diubah.

### Regenerasi draf hosted

1. Buka **Piket Reguler** dan pilih semester. Tinjau jadwal terbit serta indikator kesiapan input pada setiap minggu. Gunakan alur reparasi yang ada untuk mengubah jadwal yang sudah terbit.
2. Dari minggu belum terbit paling awal yang terdampak, periksa kelayakan dan pilih **Buat draf Piket Reguler**. Untuk beberapa minggu, gunakan **Buat draf beberapa minggu** agar permintaan berjalan dari minggu paling awal. Pastikan input sudah disiapkan dan kehadiran dikonfirmasi. Draf lama tetap tersedia untuk audit.
3. Periksa **Histori aktual**, **Proyeksi penugasan**, dan dasar proyeksi di hasil optimasi sebelum menerbitkan draf baru. Jika minggu sebelumnya sudah lewat dan tidak memiliki jadwal layak, catat kekosongan proyeksi dan gunakan histori aktual yang tersedia.
4. Jika jadwal sumber kemudian berubah, ulangi optimasi pada draf berikutnya sampai indikator publikasi kembali mengizinkan. Jangan menerbitkan draf kedaluwarsa.

Untuk reproduksi, jalankan dari root repositori setelah dependensi backend dan fixture `pgserver` tersedia. Perintah ini memakai PostgreSQL disposable.

```sh
env -u DATABASE_URL -u PIKETOPT_TEST_DSN PYTHONPATH=.:src OPENBLAS_NUM_THREADS=1 \
  PIKETOPT_ROTATION_REPORT=/tmp/rotation-report python -m pytest -q backend/tests/test_multiweek_rotation.py
```
