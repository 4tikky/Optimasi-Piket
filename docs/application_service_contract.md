# Kontrak layanan untuk Phase 6

ScheduleService mengelola satu jadwal reguler atau Roan dalam satu minggu dan semester. Snapshot, Assignment, LeaveInput, Decision, Approval, dan Preview adalah dataclass immutable. Waktu harus membawa zona/offset. DomainError.code dan DomainError.detail dapat dipetakan ke respons API.

| Operasi | Hasil |
|---|---|
| validate_leave_request, submit_leave_request | Validasi tenggat dan izin menunggu. |
| approve_leave_request, reject_leave_request, cancel_leave_request, authorize_late_handling | Status izin dengan riwayat keputusan aktor, alasan, dan waktu. |
| find_replacement_candidates | Kandidat terurut dengan status, alasan, dan statistik frekuensi. |
| propose_cross_slot_approval | Draf persetujuan calon luar slot yang belum mengubah jadwal atau eligibilitas. |
| approve_cross_slot_replacement, approve_broader_repair | Persetujuan khusus posisi, calon dan revisi, atau lingkup posisi tambahan. |
| approve_roan_catalog, set_lock | Katalog pengurus, relasi merge atau kunci yang dapat diaudit. |
| preview_regular_repair, preview_roan_repair | Pratinjau layak, posisi kosong atau kebutuhan keputusan. |
| apply_schedule_revision, cancel_pending_revision, get_schedule_revision_history | Penerbitan versi baru, pembatalan pratinjau, atau riwayat immutable. |
| confirm_actual_execution, get_execution_history, update_student_state | Kredit aktual, log transisi, dan keadaan terbaru. |
| generate_roan_from_actual_regular_history | Layanan jadwal Roan dan hasil GA dari state aktual. |

Preview terikat pada revisi dasar serta generasi konteks internal. Mutasi keputusan, kunci dan pelaksanaan membatalkan preview lama. Penerbitan hanya menerima preview tersimpan, dan mengecek lagi apakah posisi sudah mulai. Perubahan tersimpan dalam snapshot baru bersama referensi versi sebelumnya.

Untuk Phase 6, lapisan transport harus menyuplai identitas dan jam dari sumber tepercaya serta membungkus operasi dalam transaksi. Implementasi Phase 5 menargetkan penyimpanan in-memory dan mutasi serial. Autentikasi, otorisasi objek, konkurensi, persistensi permanen, dan keamanan produksi membutuhkan lapisan terpisah.
