# Skema PostgreSQL PiketOpt

```mermaid
erDiagram
    COMPLEXES ||--o{ STUDENTS : menaungi
    STUDENTS o|--o| PROFILES : ditautkan
    STUDENTS ||--o{ MEMBERSHIPS : mengikuti
    SEMESTERS ||--o{ MEMBERSHIPS : mencatat
    MEMBERSHIPS ||--o{ COMMITMENTS : memilih
    SLOTS ||--o{ COMMITMENTS : dibatasi
    SEMESTERS ||--o{ WEEKS : mencakup
    WEEKS ||--o{ AVAILABILITY : menampung
    WEEKS ||--o{ REGULAR_DEMAND : menentukan
    WEEKS ||--o{ ROAN_PARTICIPANTS : menentukan
    WEEKS ||--o{ WEEKLY_TASKS : membutuhkan
    TASKS ||--o{ WEEKLY_TASKS : mendefinisikan
    WEEKLY_TASKS ||--o{ MERGES : menggabungkan
    WEEKS ||--o{ OPTIMIZATION_RUNS : menjalankan
    OPTIMIZATION_RUNS ||--o{ FITNESS_HISTORY : merekam
    OPTIMIZATION_RUNS o|--o| SCHEDULES : menghasilkan
    SCHEDULES ||--|{ SCHEDULE_VERSIONS : mengarsipkan
    SCHEDULE_VERSIONS ||--o{ ASSIGNMENTS : berisi
    MEMBERSHIPS ||--o{ ASSIGNMENTS : ditugaskan
    SCHEDULES ||--o{ LEAVES : menerima
    SCHEDULE_VERSIONS ||--o{ REPAIR_PREVIEWS : menjadi_dasar
    ASSIGNMENTS o|--o{ EXECUTION_EVENTS : dikonfirmasi
    PROFILES o|--o{ AUDIT_LOGS : bertindak
```

| Kelompok | Tabel dan aturan |
| --- | --- |
| Identitas | `profiles` ber-PK UUID subjek JWT, `students` dan `complexes` memakai ID stabil. Peran STUDENT wajib menunjuk satu santri. `semesters` membatasi satu semester aktif. `memberships` menyimpan keanggotaan tanpa menghapus arsip. |
| Komitmen | `commitments` menyimpan pengajuan dan review. Indeks unik parsial membatasi satu status APPROVED dan satu PENDING per santri per semester. Trigger transaksi memeriksa keanggotaan, pemetaan kelompok, dan lima kursi maksimum. |
| Input dan kapasitas | `weeks`, `slots`, `availability`, `regular_demand`, `roan_participants`, `tasks`, `weekly_tasks`, dan `merges` memiliki kunci gabungan/kunci asing untuk konteks. Grid mingguan divalidasi melalui layanan. |
| Optimasi | `optimization_runs` menyimpan versi input, konfigurasi, status, diagnostik, runtime, dan metrik. Setiap baris `fitness_history` unik per generasi per run. |
| Jadwal | `schedules` menjadi identitas tetap. `schedule_versions` menyimpan snapshot, versi induk, dan detail revisi. Proyeksi `assignments` menyediakan FK keanggotaan per semester dan indeks otorisasi. Versi serta isi posisi bersifat append-only. |
| Workflow | `leaves` menyimpan status dan riwayat keputusan. `repair_previews` mengikat usulan ke versi dan stamp. Persetujuan lintas slot, cakupan, katalog, kunci posisi, dan epoch ada di `schedules.workflow` sebagai dokumen JSONB terstruktur Phase 5. Perubahan penting dicatat di `audit_logs`. |
| Pelaksanaan | `execution_events` memiliki maksimal satu event menunggu dan satu event terminal per posisi per semester. Event operasional ber-FK ke versi dan posisi. Histori sebelum minggu target berlabel sintetis dan tidak memerlukan jadwal operasional palsu. |

Timestamp audit, publikasi, dan peristiwa memakai `timestamptz`. Hari dan jam tugas lokal disimpan dengan `date` dan `time`; aplikasi menetapkan zona `Asia/Jakarta`. Snapshot JSONB mempertahankan informasi domain immutable meski input minggu yang aktif berubah. DDL lengkap ada di [migrasi](../supabase/migrations/202612120001_backend.sql).
