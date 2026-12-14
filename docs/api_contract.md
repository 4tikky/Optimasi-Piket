# Kontrak HTTP Phase 6.1

Base path `/api/v1`. Rute metadata `/health`, `/ready`, `/docs`, `/redoc` dan `/openapi.json` berada di root. Rute terautentikasi membutuhkan header Bearer. Respons detail memakai objek JSON. Rute berpaginasi memakai `items`, `limit`, `offset`, dan `next_offset`. `next_offset: null` berarti halaman terakhir. Ekspor memakai CSV dengan header unduhan. Semua tanggal tugas mengikuti WIB.

## Contoh optimasi dan resolusi konflik

```http
POST /api/v1/optimization/regular
Authorization: Bearer <access_token>
Idempotency-Key: reguler-2026-genap-m5
Content-Type: application/json

{"semester_id":"2026-GENAP","week":5,"seed":42}
```

Respons menyertakan `id`, `status`, `config`, `input_stamp`, `runtime_seconds`, `diagnostics`, `metrics`, dan `schedule_id` ketika berhasil. Periksa draf melalui `GET /api/v1/schedules/{schedule_id}`. Publikasikan dengan `POST /api/v1/schedules/{schedule_id}/publish` dan body `{"reason":"Input diverifikasi pengurus"}`. Perubahan input sebelum publikasi menghasilkan respons HTTP 409 seperti berikut.

```json
{
  "error": {
    "code": "STALE_DRAFT",
    "message": "Input berubah setelah optimasi. Buat optimasi baru.",
    "details": null
  }
}
```

## Izin, reparasi, dan konfirmasi

Kirim izin dengan body `{"schedule_id":"<uuid-jadwal>","assignment_id":"<id-posisi>","reason":"Izin kegiatan kampus"}`. Untuk jendela izin Roan sebelum publikasi, gunakan ID jendela dari dashboard santri dan hilangkan `assignment_id`. API menentukan pemohon dan waktu dari token serta jam server. Detail memuat status dan riwayat keputusan. Rute keputusan mendukung `approve`, `reject`, `cancel`, dan `authorize-late-handling`, dengan alasan wajib.

Pratinjau menerima `{"method":"exact"}` atau metode `local`/ `ga` dalam ruang lingkup yang diizinkan. Kirim `scope_id` atau `catalog_id` jika keputusan terkait diperlukan. Hasil dapat berisi `assignments`, `unresolved`, `candidates`, `disruption`, `approvals`, dan `preview_id`. Terapkan pada rute `/rescheduling/previews/{preview_id}/apply` dengan alasan. Untuk konfirmasi eksekusi, kirim status domain dan ID pekerja aktual, misalnya `{"status":"DIGANTIKAN","actual_worker":"S012"}`. Status `MENUNGGU_KONFIRMASI`, `IZIN`, dan `TIDAK_HADIR_TANPA_IZIN` tidak menerima ID pelaksana.

Optimasi Roan memakai body target yang sama. `provisional_reason` mengotorisasi draf provisional ketika diagnosis menunjukkan reguler masih menunggu. `catalog_id` dapat menunjuk keputusan katalog jendela pra-publikasi untuk kapasitas yang berubah.

## Ubah dan hapus Data Induk

Pengurus dapat mengirim `PATCH` atau `DELETE` ke detail `/students/{id}`, `/semesters/{id}`, `/complexes/{id}`, `/regular-slots/{id}`, dan `/roan/tasks/{id}` di bawah `/api/v1`. Penghapusan menerima JSON `{"reason":"Alasan keputusan"}` dan mengembalikan `{"id":"...","deleted":true}`. Edit baru menggunakan bidang formulir dan `reason`. Edit santri tetap menerima kontrak PATCH sebelumnya. Perubahan status aktif tetap memerlukan alasan.

Semester hanya dapat diubah atau dihapus ketika persiapan, belum aktif, dan belum memiliki rujukan. Santri yang sudah terhubung profil atau catatan operasional hanya dapat dinonaktifkan. Kompleks, slot, dan katalog Roan dapat diubah atau dihapus jika belum digunakan. Rujukan relasional, payload dan snapshot historis diperiksa sebelum perubahan. Jika ditemukan rujukan, API mengembalikan 409 `MASTER_IN_USE`. Jadwal terbit, akun Supabase Auth dan catatan audit dipertahankan. Gunakan pengaturan slot per semester atau input Roan mingguan untuk menyesuaikan kebutuhan tanpa mengubah master yang sudah dipakai.

ID pendek yang sama dengan nilai dalam snapshot atau audit operasional dapat diblokir secara konservatif. Jika ada transaksi operasional yang sedang mengunci data terkait, API mengembalikan 409 `MASTER_BUSY` dan perubahan dapat dicoba kembali. Semua operasi memakai skema yang sudah ada.

## Keanggotaan semester massal

Rute Pengurus `GET /semesters/{id}/memberships/manage` menyediakan roster, status semester, total, dan kandidat semester sumber. `POST /semesters/{id}/memberships/bulk/preview` menampilkan rencana tanpa penulisan. `POST /semesters/{id}/memberships/bulk` menilai ulang kelayakan semua calon dan menyimpan transaksi tunggal. Path memakai prefiks `/api/v1`. Rute keanggotaan satu per satu tetap tersedia.

Mode `all` mengambil semua profil aktif. Mode `selected` dan `deactivate` menerima `student_ids`. Mode `copy` menerima `source_semester_id` dan menyalin keanggotaan aktif dari semester yang mulai lebih awal, selama profil santri masih aktif. Anggota aktif yang sudah terdaftar dilewati. Kirim `reactivate: true` hanya setelah Pengurus mengonfirmasi pengaktifan ulang. Mode `deactivate` membutuhkan `reason`; jika satu penugasan terbit memerlukan penggantian, seluruh batch tertahan. Status semester berakhir dan diarsipkan hanya dapat dibaca. Penyalinan tidak membawa komitmen, jadwal, atau histori.

## Pembatalan komitmen mandiri

`POST /api/v1/semesters/{id}/commitments/{commitment_id}/cancel` hanya tersedia bagi Santri pemilik komitmen selama periode perubahan efektif terbuka. Respons mengembalikan catatan komitmen beserta `cancellation_effective_from`. Komitmen yang belum berlaku menjadi `REVOKED`. Komitmen yang sudah berlaku ditutup pada sehari sebelum tanggal efektif dan dipertahankan dengan status `SUPERSEDED` sesuai model interval yang ada. Endpoint `GET .../commitments/me` menambahkan indikator berlaku atau terjadwal dan rincian slot, dengan nilai status API yang sama.

Jika jadwal Reguler periode terkait sudah terbit, API mengembalikan 409 `SCHEDULE_PUBLISHED` dan mengarahkan Santri ke Pengurus. Pembatalan dengan ID lama juga ditolak ketika jadwal pilihan telah diganti. Pembatalan mencegah draf terdampak diterbitkan sampai input dievaluasi kembali dan menjaga event pelaksanaan sebelum tanggal efektif.

## Katalog endpoint

Daftar berikut mengikuti rute yang tampil di OpenAPI. Peran terperinci tersedia di [otorisasi](auth_and_authorization.md).

### Metadata

| Metode | Path | Operasi |
| --- | --- | --- |
| GET | `/health` | Health |
| GET | `/ready` | Ready |

### Dashboard dan penelitian

| Metode | Path | Operasi |
| --- | --- | --- |
| GET | `/api/v1/students/me/history` | History |
| GET | `/api/v1/students/me/workload` | Workload |
| GET | `/api/v1/students/me/notifications` | Student Notifications |
| GET | `/api/v1/dashboard/student` | Student Dashboard |
| GET | `/api/v1/analytics/fairness` | Fairness Route |
| GET | `/api/v1/analytics/optimization` | Optimization Report |
| GET | `/api/v1/analytics/schedule-preservation` | Preservation |
| GET | `/api/v1/dashboard/admin` | Admin Dashboard |
| GET | `/api/v1/research` | Research |
| GET | `/api/v1/research/{artifact}` | Artifact Detail |

### Data induk dan komitmen

| Metode | Path | Operasi |
| --- | --- | --- |
| GET | `/api/v1/me` | Me |
| GET | `/api/v1/students` | Students |
| POST | `/api/v1/students` | Add Student |
| GET | `/api/v1/students/{student_id}` | Student Detail |
| PATCH | `/api/v1/students/{student_id}` | Edit Student |
| GET | `/api/v1/complexes` | Complexes |
| POST | `/api/v1/complexes` | Add Complex |
| GET | `/api/v1/semesters` | Semesters |
| POST | `/api/v1/semesters` | Add Semester |
| GET | `/api/v1/semesters/active` | Active Semester |
| POST | `/api/v1/semesters/{semester_id}/activate` | Activate Semester |
| GET | `/api/v1/semesters/{semester_id}/memberships` | Memberships |
| PUT | `/api/v1/semesters/{semester_id}/memberships` | Set Membership |
| GET | `/api/v1/regular-slots` | Slots |
| POST | `/api/v1/regular-slots` | Add Slot |
| GET | `/api/v1/roan/tasks` | Tasks |
| POST | `/api/v1/roan/tasks` | Add Task |
| PUT | `/api/v1/semesters/{semester_id}/commitment-period` | Period |
| GET | `/api/v1/semesters/{semester_id}/commitments/eligible` | Eligible Slots |
| GET | `/api/v1/semesters/{semester_id}/commitments/me` | My Commitments |
| GET | `/api/v1/semesters/{semester_id}/commitments` | Commitment List |
| POST | `/api/v1/semesters/{semester_id}/commitments` | Submit Commitment |
| POST | `/api/v1/semesters/{semester_id}/commitments/{commitment_id}/review` | Review Commitment |

### Input mingguan

| Metode | Path | Operasi |
| --- | --- | --- |
| GET | `/api/v1/semesters/{semester_id}/weeks/{week}` | Weekly |
| PUT | `/api/v1/semesters/{semester_id}/weeks/{week}` | Put Week |
| GET | `/api/v1/semesters/{semester_id}/weeks/{week}/feasibility` | Feasibility |
| PUT | `/api/v1/semesters/{semester_id}/weeks/{week}/roan` | Update Roan |
| PATCH | `/api/v1/semesters/{semester_id}/weeks/{week}/presence` | Update Presence |

### Operasi penjadwalan

| Metode | Path | Operasi |
| --- | --- | --- |
| POST | `/api/v1/optimization/{kind}` | Optimize |
| GET | `/api/v1/optimization/runs` | Runs |
| GET | `/api/v1/optimization/runs/{run_id}` | Optimization Detail |
| GET | `/api/v1/optimization/runs/{run_id}/convergence` | Convergence |
| GET | `/api/v1/optimization/runs/{run_id}/metrics` | Metrics |
| POST | `/api/v1/schedules/roan/leave-window` | Open Roan Leave |
| GET | `/api/v1/schedules` | List Schedules |
| GET | `/api/v1/schedules/{schedule_id}` | Schedule Detail |
| GET | `/api/v1/schedules/{schedule_id}/assignments/{assignment_id}` | Assignment Detail |
| GET | `/api/v1/schedules/{schedule_id}/versions` | Schedule Versions |
| GET | `/api/v1/schedules/{schedule_id}/changes` | Schedule Changes |
| GET | `/api/v1/schedules/{schedule_id}/export` | Export |
| POST | `/api/v1/schedules/{schedule_id}/publish` | Publish |
| POST | `/api/v1/leave-requests` | Submit Leave |
| GET | `/api/v1/leave-requests` | Leave Requests |
| GET | `/api/v1/leave-requests/{leave_id}` | Leave Detail |
| POST | `/api/v1/leave-requests/{leave_id}/{action}` | Decide Leave |
| GET | `/api/v1/rescheduling/{schedule_id}/candidates` | Candidates |
| GET | `/api/v1/rescheduling/{schedule_id}/cross-slot/proposals` | Crossing |
| POST | `/api/v1/rescheduling/{schedule_id}/cross-slot/approve` | Approve Crossing |
| POST | `/api/v1/rescheduling/{schedule_id}/scope/approve` | Approve Scope |
| POST | `/api/v1/rescheduling/{schedule_id}/catalog/approve` | Approve Catalog |
| POST | `/api/v1/rescheduling/{schedule_id}/{kind}/preview` | Preview |
| POST | `/api/v1/rescheduling/previews/{preview_id}/{action}` | Preview Action |
| PUT | `/api/v1/schedules/{schedule_id}/assignments/{assignment_id}/lock` | Lock |
| GET | `/api/v1/executions` | Executions |
| POST | `/api/v1/schedules/{schedule_id}/executions/{assignment_id}/confirm` | Confirm |

## Phase 6.3C.1.1 · Komitmen dan lifecycle

Daftar semester menyertakan status berdasarkan WIB. Pengurus dapat mengarsipkan semester berakhir melalui POST `/semesters/{id}/archive` dengan konfirmasi dan alasan. PUT `/semesters/{id}/commitment-period` menerima `open`, `opens_at`, dan `closes_at`.

- GET `/semesters/{id}/commitments/eligible` memberikan matriks kelompok milik Santri dengan nama tampilan anggota slot.
- GET `/semesters/{id}/commitments/matrix?group=AB` memberi Pengurus matriks dan roster grup.
- POST `/semesters/{id}/commitments` membutuhkan `slot_id` dan `confirmed: true`. `replace: true` diperlukan untuk mengganti pilihan. Hasil sah berstatus APPROVED.
- PUT `/semesters/{id}/commitments/capacity/{group}`, PUT `.../commitments/slots/{slot_id}`, dan PUT `.../commitments/manual` memerlukan Pengurus dan alasan.
- GET/POST `/semesters/{id}/placement-requests` mendukung daftar dan pengajuan. PATCH pada ID pengajuan memerlukan Pengurus dan alasan.

### Minggu operasional

- GET `/semesters/{id}/weeks` menyajikan daftar minggu, tanggal, kesiapan, publikasi dan default yang dihitung.
- POST `/semesters/{id}/weeks/{week}/initialize` menerima konfirmasi eksplisit dan sumber opsional `copy_from`.
- PUT input mingguan mengonfirmasi grid yang dikirim serta menerima target Reguler dan alasan pengecualian per slot.
- DELETE minggu tanpa rujukan memerlukan alasan. Input historis dan jadwal terbit dilindungi.

### Draf dan publikasi

POST `/optimization/regular` mendukung `shortage_reason` untuk menyetujui penyesuaian target efektif berdasarkan kandidat tersedia. Diagnosis mencatat target, kebutuhan efektif, kandidat, posisi kosong dan status keterisian. Idempotency-Key tidak dapat dipakai ulang untuk versi input lama. GET detail jadwal memberi metadata slot dan batas penerbitan pada Pengurus. POST publikasi tetap melakukan validasi ulang.
