# Autentikasi dan otorisasi

Klien memperoleh access token dari Supabase Auth dan mengirim `Authorization: Bearer <access_token>`. API mengambil kunci publik dari `/auth/v1/.well-known/jwks.json` pada origin Auth yang dikonfigurasi. Token ES256 atau RS256 harus memiliki tanda tangan valid, issuer `<SUPABASE_URL>/auth/v1`, audience yang dikonfigurasi, waktu kedaluwarsa, dan subjek UUID. Gunakan signing key asimetris pada proyek Supabase. Token dengan skema tanda tangan lama HS256 ditolak.

Subjek terverifikasi dicocokkan dengan profil aktif di PostgreSQL. Pengurus memakai peran `ADMIN` dan santri memakai `STUDENT`. Nilai metadata JWT dan input pengguna tidak dapat memberikan peran. Pengurus memasang tautan akun ke ID santri melalui proses provisioning terotorisasi. Pada produksi, isi tabel profil lewat proses administratif database dengan UUID yang diverifikasi dari Supabase Auth.

| Akses | Publik | Santri | Pengurus |
| --- | --- | --- | --- |
| Health, readiness, Swagger, OpenAPI | Ya | Ya | Ya |
| Profil, izin, histori dan beban pribadi | 401 | Milik sendiri | Profil data induk, izin dan eksekusi lewat rute pengurus |
| Komitmen | 401 | Slot sesuai kelompok dan pengajuan sendiri | Periode, distribusi, persetujuan |
| Jadwal dan ekspor | 401 | Versi terbit dan penugasan sendiri | Draf dan terbit, publikasi |
| Keputusan izin dan reparasi | 401 | Ajukan/batalkan izin sendiri sesuai domain | Keputusan, pratinjau, apply, dan penguncian |
| Input semester, optimasi, eksekusi, analitik dan riset | 401 | 403 | Ya |

Pemeriksaan horizontal berlaku sebelum detail objek dikembalikan. ID milik orang lain menghasilkan 404 pada rute santri terkait. Respons jadwal santri mengecualikan alasan izin dan detail pelaksanaan orang lain. Ekspor memakai representasi yang sama dengan API jadwal.

Schema `piketopt` bersifat privat, RLS diaktifkan, dan peran standar klien Supabase tidak diberi akses schema atau tabel. Pengguna aplikasi mengakses API melalui FastAPI. Jika DSN server memakai pemilik schema atau peran yang dapat melewati RLS, pembatasan objek dan tindakan tetap diterapkan oleh API. Gunakan origin CORS eksplisit. API tidak memerlukan service-role key untuk memvalidasi tanda tangan JWT. Test clock dan key resolver hanya dapat diberikan lewat factory ketika `environment="test"`; konfigurasi produksi menolaknya.

## Verifikasi hosted Phase 6.1.1

Endpoint JWKS proyek terpilih memublikasikan satu kunci publik ES256 P-256 yang dapat dibaca verifier. `authenticated` tetap audience yang diminta backend. Pemeriksaan claim issuer, audience, `exp`, dan `sub` pada token hosted menunggu akun demo dan login nyata. Gunakan login email dan password dari Supabase JS, kirim access token lewat header `Authorization: Bearer <access_token>`, lalu ambil peran dan ID santri yang tepercaya di `GET /api/v1/me`. Profil dicocokkan dari database, sehingga metadata pengguna tidak menentukan peran. [Handoff frontend](../results/phase6_1_1/frontend_handoff.md)
