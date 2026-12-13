# Audit keamanan

Checkpoint dipisah dari branch produksi. Deploy startup tetap bebas migrasi dan seed. Pengujian backend dan browser memakai PostgreSQL disposable dengan DATABASE_URL dan PIKETOPT_TEST_DSN hosted dikeluarkan dari runtime.

RLS dan grants diperiksa di PostgreSQL dengan peran anon, authenticated, dan service_role termasuk skenario default privilege yang memberi hak tambahan. Endpoint matriks Santri menghitung kelompok dari keanggotaan server dan hanya memberi nama tampil anggota slot. Akses matriks Pengurus gagal untuk Santri. Request bantuan Santri difilter oleh identitas server. Seluruh perubahan persetujuan, kapasitas dan bantuan memakai transaksi dan audit log.

Pemulihan Phase 6.3C.1 tetap tersedia di commit dasar. Pengujian fixture tidak mengakses Supabase hosted, mengubah Railway atau Vercel, atau mempromosikan deployment.

Gitleaks pada perubahan staged tidak menemukan kebocoran. Pemeriksaan tambahan OCR atas 15 tangkapan layar tidak mendeteksi pola token, kata sandi tersusun dalam DSN, kunci privat, atau alamat email. Kredensial dan header autentikasi tidak dikumpulkan dalam hasil eksperimen.
