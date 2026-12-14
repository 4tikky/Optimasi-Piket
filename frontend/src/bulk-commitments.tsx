import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { id, request, useRead, useWrite, type Page } from './api/client'
import type { Semester, Slot } from './api/types'
import { Badge, Button, Dialog, Empty, Failure, Field, Load, Panel, Table } from './ui'

type Mode = 'copy' | 'manual'
type Member = { id: string; display_name: string; complex_id: string; duty_group: 'AB' | 'DS'; assigned: boolean }
type BulkOptions = {
  roster: Member[]
  slots: (Slot & { payload: Slot['payload'] & { kelompok_piket: 'AB' | 'DS' } })[]
  sources: string[]
  effective_from: string | null
}
type Selection = {
  source_semester_id?: string
  excluded_student_ids?: string[]
  reserve_student_id?: string
  assignments?: { student_id: string; slot_id: string }[]
}
type Plan = {
  source: string | null
  target: string
  effective_from: string
  preview_token: string
  rows: { student_id: string; slot_id: string; state: 'proposed' | 'skipped' | 'excluded' | 'conflict'; detail: string | null }[]
  reserved: { student_id: string; slot_id: string | null; detail: string | null } | null
  proposed: number
  skipped: number
  excluded: number
  conflicts: number
  added?: number
}
const labels = { proposed: 'Siap ditambahkan', skipped: 'Dilewati', excluded: 'Dikecualikan', conflict: 'Konflik' }
const actions = { copy: 'Salin komitmen semester sebelumnya', manual: 'Penempatan massal' }
const commitmentPath = (term: string) => `/semesters/${id(term)}/commitments/bulk`

export function BulkCommitments({ term }: { term?: string }) {
  const [mode, setMode] = useState<Mode | null>(null)
  const [target, setTarget] = useState('')
  const [notice, setNotice] = useState('')
  const options = useRead<BulkOptions>(term ? commitmentPath(term) + '/options' : null)
  const terms = useRead<Page<Semester>>(mode ? '/semesters?limit=100' : null)
  const eligible = terms.data?.items.filter((item) => item.status !== 'ENDED' && item.status !== 'ARCHIVED') ?? []
  const selected = eligible.some((item) => item.id === target) ? target : eligible[0]?.id ?? ''
  const dialogOptions = useRead<BulkOptions>(selected && mode ? commitmentPath(selected) + '/options' : null)
  const assigned = options.data?.roster.filter((row) => row.assigned).length ?? 0
  function open(next: Mode) {
    setTarget(term ?? '')
    setNotice('')
    setMode(next)
  }
  return <Panel title="Komitmen massal">
    <div className="stack">
      {options.data && <div className="row">
        <Badge>Anggota aktif {options.data.roster.length}</Badge>
        <Badge>Dengan komitmen {assigned}</Badge>
        <Badge>Tanpa komitmen {options.data.roster.length - assigned}</Badge>
      </div>}
      {notice && <div className="notice success" role="status">{notice}</div>}
      <div className="row">
        <Button variant="outline" onClick={() => open('copy')}>{actions.copy}</Button>
        <Button variant="outline" onClick={() => open('manual')}>{actions.manual}</Button>
      </div>
    </div>
    {mode && <Dialog title={actions[mode]} className="membership-dialog" close={() => setMode(null)}>
      <Load query={terms}>{() => eligible.length ? <div className="stack">
        <Field label="Semester tujuan"><select value={selected} onChange={(event) => setTarget(event.target.value)}>
          {eligible.map((item) => <option key={item.id}>{item.id}</option>)}
        </select></Field>
        <Load query={dialogOptions}>{(data) => <CommitmentBatchForm key={selected} target={selected}
          mode={mode} data={data} close={() => setMode(null)} onSaved={(plan) => {
            setMode(null)
            setNotice(`${plan.added ?? 0} komitmen ditambahkan pada ${plan.target} sebagai penempatan Pengurus.`)
          }} />}</Load>
      </div> : <Empty label="Belum ada semester tujuan yang dapat dikelola" />}</Load>
    </Dialog>}
  </Panel>
}

function CommitmentBatchForm({ target, mode, data, close, onSaved }: {
  target: string; mode: Mode; data: BulkOptions; close: () => void; onSaved: (plan: Plan) => void
}) {
  const [source, setSource] = useState(data.sources[0] ?? '')
  const [search, setSearch] = useState('')
  const [complex, setComplex] = useState('')
  const [excluded, setExcluded] = useState<Set<string>>(new Set())
  const [reserved, setReserved] = useState('')
  const [manual, setManual] = useState<Record<string, string>>({})
  const [reason, setReason] = useState('')
  const [snapshot, setSnapshot] = useState<Selection | null>(null)
  const preview = useMutation({ mutationFn: (body: Selection) =>
    request<Plan>(commitmentPath(target) + '/preview', { method: 'POST', body }) })
  const write = useWrite<Plan>()
  const busy = preview.isPending || write.isPending
  const rows = data.roster.filter((row) => (!complex || row.complex_id === complex)
    && `${row.id} ${row.display_name}`.toLowerCase().includes(search.trim().toLowerCase()))
  const assignments = Object.entries(manual).filter(([, slot]) => slot).map(([student_id, slot_id]) => ({ student_id, slot_id }))
  const selection: Selection = mode === 'copy'
    ? { source_semester_id: source, excluded_student_ids: [...excluded], ...(reserved ? { reserve_student_id: reserved } : {}) }
    : { assignments }
  function resetPreview() {
    setSnapshot(null)
    preview.reset()
    write.reset()
  }
  if (!data.effective_from) return <Empty label="Tidak ada minggu efektif tersisa untuk penempatan" />
  return <div className="stack">
    <p>Hasil dicatat sebagai penempatan Pengurus. Komitmen atau permintaan yang sudah ada dipertahankan.</p>
    {mode === 'copy' && <div className="membership-filters">
      <Field label="Semester sumber"><select value={source} disabled={busy} onChange={(event) => { setSource(event.target.value); resetPreview() }}>
        {!data.sources.length && <option value="">Belum ada semester sebelumnya</option>}
        {data.sources.map((value) => <option key={value}>{value}</option>)}
      </select></Field>
      <Field label="Sisakan tempat untuk pilihan mandiri"><select value={reserved} disabled={busy} onChange={(event) => { setReserved(event.target.value); resetPreview() }}>
        <option value="">Tidak ada</option>
        {data.roster.filter((person) => !person.assigned).map((person) => <option key={person.id} value={person.id}>{person.id} · {person.display_name}</option>)}
      </select></Field>
    </div>}
    {mode === 'copy' && reserved && <small>Kuota diperiksa untuk satu tempat pada slot sumber. Tempat ini tetap tersedia untuk pendaftaran biasa setelah periode dibuka.</small>}
    <div className="membership-filters">
      <Field label="Cari nama atau ID santri"><input value={search} onChange={(event) => setSearch(event.target.value)} /></Field>
      <Field label="Filter kompleks"><select value={complex} onChange={(event) => setComplex(event.target.value)}>
        <option value="">Semua kompleks</option>
        {[...new Set(data.roster.map((row) => row.complex_id))].sort().map((value) => <option key={value}>{value}</option>)}
      </select></Field>
    </div>
    <div className="membership-table">
      <Table head={['Nama santri', 'ID', 'Kompleks', mode === 'copy' ? 'Dikecualikan' : 'Slot tujuan']} rows={rows.map((row) => [
        row.display_name, row.id, row.complex_id,
        row.assigned ? <Badge>Sudah berkomitmen</Badge> : mode === 'copy' ?
          <input type="checkbox" aria-label={`Kecualikan ${row.id}`} checked={excluded.has(row.id) || row.id === reserved}
            disabled={busy || row.id === reserved} onChange={(event) => {
              const next = new Set(excluded)
              if (event.target.checked) next.add(row.id)
              else next.delete(row.id)
              setExcluded(next)
              resetPreview()
            }} /> :
          <select aria-label={`Slot ${row.id}`} disabled={busy} value={manual[row.id] ?? ''} onChange={(event) => {
            setManual({ ...manual, [row.id]: event.target.value })
            resetPreview()
          }}>
            <option value="">Tanpa usulan</option>
            {data.slots.filter((slot) => slot.payload.kelompok_piket === row.duty_group).map((slot) =>
              <option key={slot.id} value={slot.id}>{slot.id} · {slot.payload.hari} {slot.payload.jam}</option>
            )}
          </select>,
      ])} />
    </div>
    <div className="row">
      <Button disabled={busy || (mode === 'copy' ? !source : !assignments.length)} onClick={() => {
        setSnapshot(selection)
        write.reset()
        preview.mutate(selection)
      }}>{preview.isPending ? 'Menghitung…' : 'Pratinjau penempatan'}</Button>
      <span>{mode === 'copy' ? `${new Set([...excluded, ...(reserved ? [reserved] : [])]).size} dikecualikan`
        : `${assignments.length} usulan`}</span>
    </div>
    {preview.error && <Failure error={preview.error} />}
    {preview.data && snapshot && <form className="stack" onSubmit={(event) => {
      event.preventDefault()
      const plan = preview.data
      if (busy || plan.conflicts || !plan.proposed || !reason.trim()) return
      write.mutate({ path: commitmentPath(target), body: { ...snapshot, reason: reason.trim(), preview_token: plan.preview_token } },
        { onSuccess: onSaved })
    }}>
      <div className="row">
        <Badge>Berlaku {preview.data.effective_from}</Badge>
        <Badge>Siap ditambahkan {preview.data.proposed}</Badge>
        <Badge>Dilewati {preview.data.skipped}</Badge>
        <Badge>Dikecualikan {preview.data.excluded}</Badge>
        <Badge tone={preview.data.conflicts ? 'warning' : 'neutral'}>Konflik {preview.data.conflicts}</Badge>
      </div>
      {preview.data.reserved && <p>
        {preview.data.reserved.detail ?? `Satu tempat tersedia pada ${preview.data.reserved.slot_id} untuk demonstrasi ${preview.data.reserved.student_id}.`}
      </p>}
      <div className="membership-table"><Table head={['ID santri', 'Slot', 'Hasil', 'Catatan']}
        rows={preview.data.rows.map((row) => [row.student_id, row.slot_id, labels[row.state], row.detail ?? '—'])} /></div>
      {preview.data.conflicts > 0 && <p>Perbaiki konflik lalu buat pratinjau baru. Kapasitas dapat diatur melalui matriks slot.</p>}
      <Field label="Alasan penempatan"><textarea value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} required /></Field>
      {write.error && <Failure error={write.error} />}
      <div className="actions">
        <Button variant="outline" onClick={close} disabled={write.isPending}>Batal</Button>
        <Button type="submit" disabled={busy || !reason.trim() || preview.data.conflicts > 0 || !preview.data.proposed}>
          Konfirmasi penempatan
        </Button>
      </div>
    </form>}
  </div>
}
