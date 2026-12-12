# Sistem desain PiketOpt

Palet memakai forest `#183D3D` untuk navigasi dan aksi utama, sage `#93B1A6` untuk aksen, cream `#F5F3EB` untuk latar, charcoal `#263238` untuk teks, muted green `#E7EEE7` dan putih untuk permukaan. Plus Jakarta Sans dibundel lokal dengan fallback sans-serif. Logo SVG kalender dan centang dibuat untuk aplikasi ini.

Komponen UI mencakup tombol utama, outline, dan plain, label field, select/input/textarea/checkbox, badge status, dialog native, tabel dengan header, pagination, tab, panel metrik, spinner, dan kondisi kosong atau gagal. Kontras status memakai teks gelap pada permukaan pucat dan label eksplisit. Fokus keyboard terlihat dan animasi menghormati preferensi reduced motion. Dialog keputusan memerlukan alasan, menonaktifkan aksi saat menunggu, dan menampilkan hasil backend.

Sidebar desktop berpindah menjadi drawer pada layar sempit. Santri mendapat navigasi bawah pada layar kecil. Tabel dan kalender mempertahankan susunan kolom di dalam area yang dapat digulir. Grafik konvergensi memakai generasi dan fitness dari backend; modul yang memiliki objektif berbeda tidak disatukan dalam satu pembanding riset.

[Bukti visual Chromium](../results/phase6_2/screenshots/)
