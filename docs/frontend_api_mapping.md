# Pemetaan API frontend

Semua path berikut relatif terhadap `/api/v1`. Rute metadata FastAPI tetap berada di root backend.

| Halaman | Endpoint yang dipakai |
| --- | --- |
| Masuk dan guard | `GET /me` setelah login Supabase JS |
| Dasbor | `GET /dashboard/admin` atau `GET /dashboard/student`, `GET /semesters/active` |
| Data induk | `/students`, `/students/{id}`, `/complexes`, `/semesters`, `/semesters/{id}/activate`, `/semesters/{id}/memberships`, `/regular-slots`, `/roan/tasks` |
| Komitmen | `/semesters/{id}/commitment-period`, `/semesters/{id}/commitments` dan cabang `eligible`, `me`, `{commitment_id}/review` |
| Input mingguan | `/semesters/{id}/weeks/{week}`, `/feasibility`, `/presence`, `/roan` di bawah konteks minggu |
| Reguler/Roan dan jadwal santri | `/optimization/{kind}`, `/optimization/runs`, `/schedules`, detail jadwal, `/versions`, `/changes`, `/publish`, `/export`, `/schedules/roan/leave-window` |
| Izin | `/leave-requests`, detail, serta aksi `approve`, `reject`, `cancel`, `authorize-late-handling` |
| Revisi | `/rescheduling/{schedule_id}/candidates`, `/cross-slot/proposals`, `/cross-slot/approve`, `/scope/approve`, `/catalog/approve`, `/{kind}/preview`; apply/cancel lewat `/rescheduling/previews/{preview_id}/{action}`; lock lewat endpoint posisi jadwal |
| Pelaksanaan | `GET /executions`, `POST /schedules/{schedule_id}/executions/{assignment_id}/confirm` |
| Analitik | `/analytics/optimization`, `/analytics/fairness`, `/analytics/schedule-preservation`, detail run, `/convergence`, `/metrics` |
| Riset | `GET /research` dan `GET /research/{artifact}` dengan ID dalam daftar backend |
| Histori, beban, notifikasi | `/students/me/history`, `/students/me/workload`, `/students/me/notifications` dan perubahan dari dasbor santri |

Pagination memakai `items`, `limit`, `offset`, dan `next_offset`. Optimasi mengirim `Idempotency-Key`. Kesalahan 401 memicu penanganan sesi, sedangkan 403, 404, 409, dan 422 dibaca dari envelope error. Pesan server 500 ditampilkan dalam bentuk umum. Aksi mutasi mengambil status backend sebelum mengonfirmasi hasil pada UI.

[Kontrak backend](api_contract.md) · [Tipe yang dihasilkan](../frontend/src/api/schema.ts)

Phase 6.3C.1.1 menggunakan endpoint matriks dan bantuan penempatan pada Komitmen Semester dan Komitmen Saya. Dialog konfirmasi Santri mengirim `confirmed: true` setelah kotak persetujuan dipilih. Data Induk menampilkan status lifecycle semester dan memasukkan nama tampil melalui endpoint Santri. Kontrak lengkap ada di `api_contract.md`.

Pemilih minggu pada header menggunakan GET daftar minggu. Halaman Input Mingguan menyediakan inisialisasi dan konfirmasi grid. Piket Reguler menampilkan matriks memakai metadata dari detail jadwal. Panel beberapa minggu mengirim permintaan optimasi berurutan. Detail draf menampilkan tenggat, status dan alasan penolakan penerbitan.
