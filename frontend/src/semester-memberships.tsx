import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { id, request, useRead, useWrite } from './api/client'
import { Badge, Button, Dialog, Empty, Failure, Field, Load, Pagination, Table } from './ui'

type Member = { id: string; name: string; complex_id: string; student_active: boolean; membership_active: boolean | null }
type Roster = {
  id: string
  status: 'PREPARATION' | 'ACTIVE' | 'ENDED' | 'ARCHIVED'
  items: Member[]
  sources: string[]
  active_students: number
  registered: number
}
type Selection = {
  mode: 'all' | 'copy' | 'selected' | 'deactivate'
  student_ids?: string[]
  source_semester_id?: string
  reactivate?: boolean
}
type Summary = {
  source: string | null
  target: string
  eligible: number
  existing: number
  added: number
  reactivated: number
  deactivated: number
  skipped: number
  excluded: number
  inactive_memberships: number
  rejected: string[]
}
const actions: Record<Selection['mode'], string> = {
  all: 'Tambahkan semua santri aktif',
  copy: 'Salin keanggotaan semester sebelumnya',
  selected: 'Tambahkan santri terpilih',
  deactivate: 'Nonaktifkan anggota terpilih',
}
const lifecycle = { PREPARATION: 'Persiapan', ACTIVE: 'Aktif', ENDED: 'Semester berakhir', ARCHIVED: 'Semester diarsipkan' }
const pageSize = 15

export function SemesterMemberships({ semesterId, close }: { semesterId: string; close: () => void }) {
  const base = `/semesters/${id(semesterId)}/memberships`
  const query = useRead<Roster>(`${base}/manage`)
  return (
    <Dialog title={`Keanggotaan ${semesterId}`} close={close} className="membership-dialog">
      <Load query={query}>{(roster) => <MembershipManager base={base} roster={roster} />}</Load>
    </Dialog>
  )
}

function MembershipManager({ base, roster }: { base: string; roster: Roster }) {
  const [search, setSearch] = useState('')
  const [complex, setComplex] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [chosen, setChosen] = useState<Set<string>>(new Set())
  const [source, setSource] = useState<string | undefined>()
  const [action, setAction] = useState<Selection | null>(null)
  const [reason, setReason] = useState('')
  const [result, setResult] = useState<Summary | null>(null)
  const preview = useMutation({ mutationFn: (body: Selection) => request<Summary>(`${base}/bulk/preview`, { method: 'POST', body }) })
  const write = useWrite<Summary>()
  const readOnly = roster.status === 'ENDED' || roster.status === 'ARCHIVED'
  const availableSource = source ?? roster.sources[0] ?? ''
  const key = search.trim().toLocaleLowerCase('id')
  const filtered = roster.items.filter((row) =>
    (!complex || row.complex_id === complex) &&
    (!status || (row.membership_active === null ? 'missing' : row.membership_active ? 'active' : 'inactive') === status) &&
    [row.name, row.id].some((value) => value.toLocaleLowerCase('id').includes(key)),
  )
  const selectedMembers = roster.items.filter((row) => chosen.has(row.id) && row.membership_active === true)
  const visibleOffset = Math.min(offset, Math.max(0, Math.floor((filtered.length - 1) / pageSize) * pageSize))
  const page = { items: filtered.slice(visibleOffset, visibleOffset + pageSize), limit: pageSize, offset: visibleOffset,
    next_offset: visibleOffset + pageSize < filtered.length ? visibleOffset + pageSize : null }
  function start(selection: Selection) {
    write.reset()
    setReason('')
    setResult(null)
    setAction(selection)
    preview.mutate(selection)
  }
  function toggle(student: string) {
    setChosen((previous) => {
      const next = new Set(previous)
      if (next.has(student)) next.delete(student)
      else next.add(student)
      return next
    })
  }
  function closeConfirmation() {
    if (!write.isPending) setAction(null)
  }

  return <div className="stack">
    <div className="row">
      <Badge>{lifecycle[roster.status]}</Badge>
      <span>Santri aktif {roster.active_students}</span>
      <span>Anggota terdaftar {roster.registered}</span>
      <strong role="status">{chosen.size} santri terpilih</strong>
    </div>
    <div className="membership-filters">
      <Field label="Cari nama atau ID santri">
        <input value={search} onChange={(event) => { setSearch(event.target.value); setOffset(0) }} />
      </Field>
      <Field label="Filter kompleks">
        <select value={complex} onChange={(event) => { setComplex(event.target.value); setOffset(0) }}>
          <option value="">Semua kompleks</option>
          {[...new Set(roster.items.map((row) => row.complex_id))].sort().map((value) => <option key={value}>{value}</option>)}
        </select>
      </Field>
      <Field label="Filter keanggotaan">
        <select value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0) }}>
          <option value="">Semua status</option>
          <option value="missing">Belum terdaftar</option>
          <option value="active">Anggota aktif</option>
          <option value="inactive">Anggota nonaktif</option>
        </select>
      </Field>
    </div>
    {!readOnly && <div className="row">
      <Button variant="outline" disabled={!filtered.length} onClick={() => setChosen((current) => new Set([...current, ...filtered.map((row) => row.id)]))}>
        Pilih semua hasil filter ({filtered.length})
      </Button>
      <Button variant="outline" disabled={!chosen.size} onClick={() => setChosen(new Set())}>Hapus pilihan</Button>
    </div>}
    {page.items.length ? <div className="membership-table">
      <Table head={['Pilih', 'Nama santri', 'ID', 'Kompleks', 'Keanggotaan', 'Aksi']} rows={page.items.map((row) => [
        <input type="checkbox" aria-label={`Pilih ${row.id}`} checked={chosen.has(row.id)} disabled={readOnly} onChange={() => toggle(row.id)} />,
        row.name,
        row.id,
        row.complex_id,
        <div className="stack">
          <Badge tone={row.membership_active ? 'positive' : 'neutral'}>
            {row.membership_active === null ? 'Belum terdaftar' : row.membership_active ? 'Anggota aktif' : 'Anggota nonaktif'}
          </Badge>
          {!row.student_active && <small>Profil santri nonaktif</small>}
        </div>,
        !readOnly && row.membership_active && <Button variant="outline" onClick={() => start({ mode: 'deactivate', student_ids: [row.id] })}>Nonaktifkan</Button>,
      ])} />
    </div> : <Empty label="Tidak ada santri yang cocok" />}
    <Pagination page={page} change={setOffset} />
    {result && <div className="notice success" role="status">
      Keanggotaan diperbarui. {result.added} baru, {result.reactivated} diaktifkan ulang, {result.deactivated} dinonaktifkan,
      {' '}{result.skipped} dilewati, {result.excluded} dikecualikan.
    </div>}
    {!readOnly && <footer className="membership-footer stack">
      <div className="row">
        <Button onClick={() => start({ mode: 'all' })}>{actions.all}</Button>
        <Button variant="outline" disabled={!chosen.size} onClick={() => start({ mode: 'selected', student_ids: [...chosen] })}>{actions.selected}</Button>
        <Button variant="danger" disabled={!selectedMembers.length}
          onClick={() => start({ mode: 'deactivate', student_ids: selectedMembers.map((row) => row.id) })}>{actions.deactivate}</Button>
      </div>
      <div className="row">
        <Field label="Semester sumber">
          <select value={availableSource} onChange={(event) => setSource(event.target.value)}>
            {!roster.sources.length && <option value="">Belum ada semester sebelumnya</option>}
            {roster.sources.map((value) => <option key={value}>{value}</option>)}
          </select>
        </Field>
        <Button variant="outline" disabled={!availableSource} onClick={() => start({ mode: 'copy', source_semester_id: availableSource })}>{actions.copy}</Button>
      </div>
    </footer>}
    {action && <Dialog title={actions[action.mode]} close={closeConfirmation}>
      <form className="stack" onSubmit={(event) => {
        event.preventDefault()
        if (preview.isPending || !preview.data || write.isPending) return
        write.mutate({ path: `${base}/bulk`, method: 'POST', body: { ...action, reason: reason.trim() || null } },
          { onSuccess: (summary) => { setAction(null); setResult(summary); setChosen(new Set()) } })
      }}>
        <p>Semester tujuan <strong>{roster.id}</strong>{action.source_semester_id && <> · Sumber <strong>{action.source_semester_id}</strong></>}</p>
        {preview.isPending && <p role="status">Menghitung pratinjau…</p>}
        {preview.error && <Failure error={preview.error} />}
        {preview.data && <dl className="membership-summary">
          <div><dt>Memenuhi syarat</dt><dd>{preview.data.eligible}</dd></div>
          <div><dt>Keanggotaan yang sudah ada</dt><dd>{preview.data.existing}</dd></div>
          <div><dt>Dikecualikan</dt><dd>{preview.data.excluded}</dd></div>
          <div><dt>Keanggotaan baru</dt><dd>{preview.data.added}</dd></div>
          <div><dt>Dilewati</dt><dd>{preview.data.skipped}</dd></div>
          <div><dt>Ditolak</dt><dd>{preview.data.rejected.length}</dd></div>
          <div><dt>Diaktifkan ulang</dt><dd>{preview.data.reactivated}</dd></div>
          <div><dt>Dinonaktifkan</dt><dd>{preview.data.deactivated}</dd></div>
        </dl>}
        {action.mode !== 'deactivate' && (action.reactivate || Boolean(preview.data?.inactive_memberships)) &&
          <label className="row">
            <input type="checkbox" checked={action.reactivate ?? false} disabled={preview.isPending || write.isPending} onChange={(event) => {
              const updated = { ...action, reactivate: event.target.checked }
              setAction(updated)
              preview.mutate(updated)
            }} />
            Saya setuju mengaktifkan ulang anggota nonaktif yang memenuhi syarat.
          </label>}
        {action.mode === 'deactivate' && <Field label="Alasan penonaktifan">
          <textarea value={reason} onChange={(event) => setReason(event.target.value)} maxLength={500} required />
        </Field>}
        {write.error && <Failure error={write.error} />}
        <div className="actions">
          <Button variant="outline" disabled={write.isPending} onClick={closeConfirmation}>Batal</Button>
          <Button type="submit" variant={action.mode === 'deactivate' ? 'danger' : 'primary'}
            disabled={write.isPending || preview.isPending || Boolean(preview.data?.rejected.length) ||
              !(preview.data && (preview.data.added + preview.data.reactivated + preview.data.deactivated)) ||
              (action.mode === 'deactivate' && !reason.trim())}>
            {write.isPending ? 'Menyimpan…' : 'Konfirmasi perubahan'}
          </Button>
        </div>
      </form>
    </Dialog>}
  </div>
}
