import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError, request } from './api/client'
import type { Run, WeekOption } from './api/types'
import { Button, Field, Panel, Status, Table, date } from './ui'

type Entry = { week: number; status: string; run?: Run; error?: string; errorCode?: string }
type BatchProps = {
  semester: string
  current: number
  weeks: WeekOption[]
  seed: number
  shortage: string
  individualRunning: boolean
  onOpen: (value: string) => void
  onRunning: (running: boolean) => void
}
export function MultiweekDrafts({ semester, current, weeks, seed, shortage, individualRunning, onOpen, onRunning }: BatchProps) {
  const cache = useQueryClient()
  const [mode, setMode] = useState<'four' | 'selected'>('four')
  const [selected, setSelected] = useState<number[]>([])
  const [results, setResults] = useState<Entry[]>([])
  const [running, setRunning] = useState(false)
  const controller = useRef({ running: false, stop: false })
  const keys = useRef(new Map<string, string>())
  useEffect(() => () => { controller.current.stop = true }, [])

  const choices = mode === 'four' ? (current ? [current, current + 1, current + 2, current + 3] : []) : selected
  const options = new Map(weeks.map((option) => [option.number, option]))
  function unavailable(week: number) {
    const row = options.get(week)
    if (!row) return 'Di luar semester'
    if (!row.prepared) return 'Input belum disiapkan'
    if (!row.attendance_confirmed) return 'Kehadiran belum dikonfirmasi'
    if (row.regular_published) return 'Sudah terbit'
    return ''
  }
  async function runBatch(input: number[], retry: boolean = false) {
    if (individualRunning || controller.current.running || !input.length || input.length > 4 || !Number.isInteger(seed)) return
    controller.current = { running: true, stop: false }
    setRunning(true)
    onRunning(true)
    const pending = [...input].sort((a,b) => a-b).map((week): Entry => {
      const error = unavailable(week)
      return error ? { week, status: 'DILEWATI', error } : { week, status: 'MENUNGGU' }
    })
    setResults((previous) => [...previous.filter((entry) => !input.includes(entry.week)), ...pending].sort((a,b) => a.week-b.week))
    const update = (next: Entry) => setResults((previous) => previous.map((row) => row.week === next.week ? next : row))
    try {
      for (const entry of pending) {
        if (entry.error) continue
        if (controller.current.stop) {
          update({ ...entry, status: 'DIBATALKAN' })
          continue
        }
        const body = { semester_id: semester, week: entry.week, seed,
          ...(shortage.trim() ? { shortage_reason: shortage.trim() } : {}) }
        const fingerprint = JSON.stringify(body)
        const previous = results.find((item) => item.week === entry.week)
        if (!retry || ['FAILED','INFEASIBLE'].includes(previous?.status ?? '') || previous?.errorCode === 'STALE_INPUT') {
          keys.current.delete(fingerprint)
        }
        const key = keys.current.get(fingerprint) ?? crypto.randomUUID()
        keys.current.set(fingerprint, key)
        update({ ...entry, status: 'BERJALAN' })
        try {
          const run = await request<Run>('/optimization/regular', { method: 'POST', body, key })
          update({ week: entry.week, status: run.status, run })
        } catch (error) {
          update({ week: entry.week, status: 'GAGAL',
            error: error instanceof ApiError ? error.message : 'Permintaan belum selesai. Periksa hasil sebelum mengulang.',
            errorCode: error instanceof ApiError ? error.code : 'NETWORK' })
        }
      }
      await cache.invalidateQueries({ queryKey: ['api'] })
    } finally {
      controller.current.running = false
      setRunning(false)
      onRunning(false)
    }
  }
  const retryable = results.filter((row) => !['COMPLETED','MENUNGGU','BERJALAN'].includes(row.status)
    && !unavailable(row.week)).map((row) => row.week)
  return <Panel title="Draf beberapa minggu">
    <div className="stack">
      <p>Optimasi berjalan dari minggu paling awal. Penugasan pada jadwal sebelumnya menjadi proyeksi rotasi sampai ada hasil aktual. Tiap minggu menghasilkan draf terpisah.</p>
      <Field label="Cakupan draf"><select value={mode} disabled={running} onChange={(event) => setMode(event.target.value as typeof mode)}>
        <option value="four">Empat minggu berturut-turut</option>
        <option value="selected">Pilih hingga empat minggu</option>
      </select></Field>
      {mode === 'selected' && <div className="form-grid">{weeks.map((row) => <label key={row.number}>
        <input type="checkbox" disabled={running || !!unavailable(row.number) || (selected.length >= 4 && !selected.includes(row.number))}
          checked={selected.includes(row.number)} onChange={(event) => setSelected((previous) => event.target.checked
            ? [...previous, row.number] : previous.filter((item) => item !== row.number))} />
        {' '}Minggu {row.number} · {date(row.starts)}{unavailable(row.number) && ` · ${unavailable(row.number)}`}
      </label>)}</div>}
      {mode === 'four' && <ul>{choices.map((week) => <li key={week}>Minggu {week}{unavailable(week) && ` · ${unavailable(week)}`}</li>)}</ul>}
      <div className="row">
        <Button disabled={individualRunning || running || !choices.some((week) => !unavailable(week))} onClick={() => void runBatch(choices)}>Buat draf beberapa minggu</Button>
        {running && <Button variant="outline" onClick={() => { controller.current.stop = true }}>Hentikan setelah proses aktif</Button>}
        {retryable.length > 0 && <Button variant="outline" disabled={individualRunning || running} onClick={() => void runBatch(retryable, true)}>Ulangi minggu yang belum berhasil</Button>}
      </div>
      {results.length > 0 && <div aria-live="polite"><Table head={['Minggu','Status','Keterangan','Tindakan']}
        rows={results.map((row) => [row.week, <Status value={row.status} />,
          row.error ?? (row.run?.diagnostics?.reason === 'STALE_INPUT'
            ? 'Input atau proyeksi berubah. Ulangi minggu ini.'
            : row.run?.diagnostics?.reason ? String(row.run.diagnostics.reason)
            : row.run?.diagnostics?.planning
              ? `${row.run.diagnostics.planning.actual_assignments} aktual · ${row.run.diagnostics.planning.projected_assignments} proyeksi`
              : ''),
          row.run?.schedule_id && <Button variant="outline" onClick={() => onOpen(row.run!.schedule_id!)}>Buka draf minggu {row.week}</Button>,
        ])} /></div>}
    </div>
  </Panel>
}
