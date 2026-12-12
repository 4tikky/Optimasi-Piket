# Backend PiketOpt Phase 6.1

FastAPI memakai PostgreSQL untuk data operasional dan Supabase Auth untuk identitas. API versi pertama tersedia di `/api/v1`. Swagger tersedia di `/docs` dan kontrak OpenAPI di `/openapi.json`.

## Mulai secara lokal

Gunakan Python 3.12, PostgreSQL, dan proyek Supabase lokal yang mengeluarkan token ES256 atau RS256. PostgreSQL Compose dapat dipakai bersama Supabase Auth lokal atau dengan proyek Auth yang sudah disetujui.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e . -r backend/requirements.txt -r backend/test-requirements.txt
cp .env.example .env
```

Isi `.env` dengan URL Supabase, kata sandi lokal yang valid untuk URL, dan DSN yang cocok. Variabel `SUPABASE_URL` harus sama dengan origin dalam klaim `iss` token. Jalankan perintah berikut dari root repositori.

```bash
set -a
source .env
set +a
docker compose up -d db
python -m backend.app.db
python -m scripts.import_demo_data --dry-run
python -m scripts.import_demo_data
python -m scripts.validate_database --semester 2026-GENAP --week 5
python -m scripts.run_backend
```

Swagger lokal ada di `http://127.0.0.1:8000/docs`. Isi dialog **Authorize** dengan access token Supabase. Gunakan `/health` untuk cek proses dan `/ready` untuk cek database. API akan memeriksa token, lalu mengambil peran dari database.

Jika sudah memiliki identitas sintetis di Supabase, tautkan dengan UUID pengguna yang sesuai.

```bash
python -m scripts.create_demo_users --link-existing admin=<uuid-admin> --link-existing S001=<uuid-santri>
```

Ganti nilai contoh dengan UUID aktual. Untuk Supabase lokal, set `SUPABASE_LOCAL_ADMIN_KEY` serta `PIKETOPT_DEMO_PASSWORD`, lalu jalankan `python -m scripts.create_demo_users --create-local admin S001`. Akun lokal memakai alamat seperti `piketopt-admin@demo.invalid`. Login dengan password grant di Supabase Auth, menggunakan publishable key pada header `apikey`, atau dengan `supabase.auth.signInWithPassword`. Admin key hanya diperlukan oleh skrip provisioning lokal. Tanggal demo tetap pada Februari 2026. Dengan jam server setelah tanggal tersebut, gunakan minggu operasional yang akan datang untuk publikasi manual. Smoke test mereproduksi tanggal sintetis dengan jam injeksi khusus pengujian.

Untuk membangun dan menjalankan API di Compose, jalankan `docker compose --profile api build api`, lalu `docker compose --profile api run --rm api python -m backend.app.db`, `docker compose --profile api run --rm api python -m scripts.import_demo_data`, dan `docker compose --profile api up -d api`. API container dan klien perlu menjangkau origin Auth yang sama. Alamat `127.0.0.1` di dalam container merujuk container API sendiri, sehingga gunakan origin Auth yang dapat diakses dari container dan sesuai klaim penerbit. Gunakan alur proses API di host jika memakai alamat loopback Supabase lokal.

## Pengujian

Untuk smoke test dengan PostgreSQL asli dan tanpa proyek Supabase, gunakan database kosong khusus pengujian dan tetapkan `PIKETOPT_TEST_DSN`. Migrasi dan data pengujian akan dibuat di database itu. Sebagai alternatif lokal, instal `pgserver==0.1.4` jika wheel tersedia. Fixture membuat PostgreSQL sementara secara otomatis. Pada Linux, bila diperlukan, set `XDG_RUNTIME_DIR` ke direktori runtime milik pengguna.

```bash
python -m pytest -q tests backend/tests
python -m pytest -q backend/tests
```

Sumber pengaturan ada di [arsitektur](../docs/phase6_1_backend_architecture.md), [API](../docs/api_contract.md), [skema](../docs/database_schema.md), [otorisasi](../docs/auth_and_authorization.md), dan [persiapan deployment](../docs/deployment_preparation.md).

## Pemeriksaan proyek hosted

Gunakan `.env.hosted.example` untuk konfigurasi template proyek `lfgwrosendlnlqpznypr`. Jalankan `python -m scripts.inspect_hosted_supabase` setelah menyiapkan DSN privat ber-TLS. Gunakan FastAPI langsung di host untuk konfigurasi ini. Profil Compose API di atas memakai PostgreSQL lokal service `db`. Setelah akun demo disetujui, tersedia, dan ditautkan, gunakan `python -m scripts.verify_hosted_auth` terhadap API loopback. [Runbook hosted](../docs/hosted_supabase_runbook.md)
