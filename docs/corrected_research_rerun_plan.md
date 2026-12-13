# Rencana pengulangan riset terkoreksi

Bandingkan metode dalam dataset, tujuan, seed dan anggaran evaluasi yang sama. Nilai penalti yang dinormalisasi bergantung pada konteks. Catat pemetaan parameter, seed, operasi, runtime, versi dependensi, hardware, kelayakan dan nilai baseline. Hasil historis harus tetap dapat direproduksi dan tidak ditimpa.

| Prioritas | Ruang lingkup | Kriteria |
| --- | --- | --- |
| 1 | Reguler minggu 5, GA, random, greedy, eksak per slot | 45 posisi, R001 maksimal dua, evaluasi dan pelanggaran tercatat. Referensi lama diberi label tidak kompatibel. |
| 2 | Integrasi Reguler → pekerjaan aktual → Roan | Jalankan konfirmasi simulasi dari jadwal baru dan hitung beban pekerja aktual. |
| 3 | Pembanding Roan dan Hungarian, termasuk standalone | Pakai konfirmasi dari Reguler yang sama dengan jalur integrasi. Audit tujuan dan kelayakan. |
| 4 | Ablasi histori, beban aktual, dan prioritas | Evaluasi seluruh varian dalam konteks objektif penuh yang sama. |
| 5 | Pemerataan multi-week | Mulai minggu 5 selama empat minggu. Cocokkan seed mingguan dan ledger simulasi. Draf UI berurutan tidak dipakai sebagai pengganti eksperimen ini. |
| 6 | Rekonsiliasi Phase 5, kasus SB dan jalur turunan b_with_history | Hitung disrupsi dan feasibilitas terhadap baseline versi baru. Pertahankan kasus dari dataset lain sebagai kontrol. Rerun Phase 4 standar setelah run prioritas bila asumsi R001 masuk input atau ledger. |

## Persiapan reproduksibel

Perintah berikut menggunakan salinan commit yang dibekukan. Dependensi riset dari repositori harus sudah tersedia. Direktori asal baca-saja selama pengulangan.

```sh
rerun_root="$(mktemp -d)"
git archive 821129629e9e212a6aa30b2df502c81deb69d323 -- configs data src scripts \
  results/phase6_3c_1_1/research_corrected_demand_v2 | tar -x -C "$rerun_root"
cd "$rerun_root"
python - <<'PY'
import json
import shutil
from pathlib import Path

root = Path("data/b_with_history")
config = root / "config.json"
value = json.loads(config.read_text())
slot = value["skenario"]["b_with_history"]["kebutuhan_reguler"]["5"]["slot"]
assert slot["R001"] == 3
slot["R001"] = 2
config.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
shutil.copyfile(
    "results/phase6_3c_1_1/research_corrected_demand_v2/kebutuhan_reguler_mingguan.csv",
    root / "kebutuhan_reguler_mingguan.csv",
)
PY
sha256sum data/b_with_history/{config.json,kebutuhan_reguler_mingguan.csv}
```

### Rerun setelah disetujui

Setelan contoh mengikuti Reguler terpilih untuk seed 42. Untuk perbandingan definitif, ambil daftar seed, anggaran dan konfigurasi tiap run dari manifest aslinya. Integrasi bawaan menulis hasil ablation dan pembanding Roan.

```sh
ga=(--scenario b_with_history --semester 2026-GENAP --week 5 --seed 42
    --population-size 200 --generations 23 --crossover-rate .9 --mutation-rate .3
    --tournament-size 3 --elite-size 5)
python scripts/run_regular_ga.py "${ga[@]}" --output run-v2/regular
python scripts/run_integrated_ga.py "${ga[@]}" --execution-seed 2026 --output run-v2/integrated
python scripts/run_roan_ga.py "${ga[@]}" \
  --regular-schedule run-v2/integrated/jadwal_reguler.csv \
  --confirmations run-v2/integrated/pelaksanaan_reguler_simulasi.csv --output run-v2/roan
python scripts/run_multiweek_demo.py "${ga[@]}" --horizon 4 --execution-seed 2026 --output run-v2/multiweek
```

Untuk Phase 5, siapkan turunan fixture SB yang sesuai dengan batas dua. Skrip Phase 5 memakai referensi jadwal, sehingga posisi ketiga R001 harus dikeluarkan dari **salinan** jadwal baseline untuk kasus itu. Identitas posisi lainnya dipertahankan. Periksa bahwa tidak ada izin atau persetujuan yang merujuk ke posisi yang dikeluarkan. Catat pemilihan penugasan dan perubahan file dalam manifest. Jalankan `python scripts/run_phase5.py --output run-v2/rescheduling --seeds 101 202 303 404 505 606 707 808 909 1010` dari salinan tersebut setelah tersetujui. Tidak ada eksperimen panjang dijalankan pada fase ini.

Penyesuaian fixture SB pada salinan yang sama dapat dibuat dengan perintah berikut, setelah perbandingan baseline Reguler selesai. Jalankan sebelum `run_phase5.py`.

```sh
python - <<'PY'
import csv
from pathlib import Path

root = Path("data/b_with_history")
target = "2026-GENAP:2026-02-02:R:R001:03"
for name in ("izin.csv", "persetujuan_pengganti.csv"):
    with (root / name).open(newline="", encoding="utf-8") as source:
        assert not any(row.get("assignment_id") == target for row in csv.DictReader(source))
schedule = root / "jadwal_reguler.csv"
with schedule.open(newline="", encoding="utf-8") as source:
    reader = csv.DictReader(source)
    fields, rows = reader.fieldnames, list(reader)
filtered = [row for row in rows if row["assignment_id"] != target]
assert len(rows) - len(filtered) == 1
with schedule.open("w", newline="", encoding="utf-8") as output:
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(filtered)
PY
sha256sum data/b_with_history/jadwal_reguler.csv
```
