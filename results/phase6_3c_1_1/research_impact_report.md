# Hasil penelitian target

Dataset b_with_history minggu 5 adalah satu-satunya konteks CSV yang diperiksa dengan kebutuhan melebihi dua. Simulasi terkoreksi memakai seed 42, anggaran 4.685 evaluasi dan histori yang sama.

| Konteks | Posisi | GA | Greedy | Eksak | Pelanggaran GA |
| --- | ---: | ---: | ---: | ---: | ---: |
| Asli | 46 | 0,110619 | 0,110619 | 0,110619 | 0 |
| Terkoreksi | 45 | 0,109684 | 0,109684 | 0,109684 | 0 |

Referensi lama tidak valid pada jumlah posisi baru. Nilai penalti antarkonteks memakai penyebut yang berbeda. Artefak historis, termasuk Hungarian, tetap berada di lokasi lama. Rencana uji ulang lengkap ada di `docs/research_impact_assessment.md`.
