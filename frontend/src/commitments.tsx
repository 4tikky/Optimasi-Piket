import { useState } from 'react'
import { BulkCommitments } from './bulk-commitments'
import { id, queryPath, useRead, useWrite, type Page } from './api/client'
import type { Commitment, Semester, Slot } from './api/types'
import { usePeriod } from './app'
import { ReasonDialog } from './operations'
import { Badge, Button, Dialog, Empty, Failure, Field, Load, PageTitle, Pagination, Panel, Table, date } from './ui'

const days = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu']
type Group = 'AB' | 'DS'
const locations: Record<Group, string> = { AB: 'Ndalem Ibu', DS: 'Ndalem Umi' }
interface MatrixSlot extends Slot {
  capacity: number
  occupied: number
  remaining: number
  members: string[]
  enrollment_open: boolean
  operational_active: boolean
  override_capacity: number | null
}
interface Matrix {
  group: Group
  open: boolean
  effective_from?: string | null
  items: MatrixSlot[]
  status?: string
  default_capacity?: number
  roster?: { id: string; display_name: string; complex_id: string; slot_id: string | null }[]
}
interface Placement {
  id: string
  display_name: string
  preferred_days: string[]
  preferred_shifts: string[]
  explanation: string
  status: string
  resolution_note?: string
}

export function canChoose(open: boolean, slot: (Slot & { enrollment_open?: boolean }) | undefined) {
  return open && !!slot && slot.enrollment_open !== false && (slot.remaining ?? 0) > 0
}

function enrollmentLabel(matrix: Matrix) {
  if (matrix.status === 'ARCHIVED') return 'Semester diarsipkan'
  if (matrix.status === 'ENDED') return 'Semester berakhir'
  return matrix.open ? 'Periode dibuka' : 'Periode ditutup'
}

function slotLabel(slot: Slot) {
  const { hari, shift, jam, lokasi } = slot.payload
  return `${hari} · ${shift} ${jam} WIB · ${lokasi}`
}

function CommitmentStatus({ value }: { value: string }) {
  const labels: Record<string, string> = {
    APPROVED: 'Disetujui',
    PENDING: 'Menunggu persetujuan',
    REJECTED: 'Ditolak',
    REVOKED: 'Dicabut',
    SUPERSEDED: 'Digantikan',
  }
  return <Badge tone={value === 'APPROVED' ? 'positive' : value === 'PENDING' ? 'warning' : 'neutral'}>
    {labels[value] ?? value}
  </Badge>
}

function commitmentSlotLabel(record: Commitment) {
  return record.slot ? slotLabel({ id: record.slot_id, payload: record.slot }) : record.slot_id
}

function CurrentCommitment({ records, open, cancel }: {
  records: Commitment[]; open: boolean; cancel: (record: Commitment) => void
}) {
  const current = records.find((record) => record.is_current)
  const scheduled = records.find((record) => record.is_scheduled)
  const active = [current, scheduled].filter((record): record is Commitment => record !== undefined)
  return <Panel title="Komitmen saat ini">
    {active.length ? <div className="stack">
      {active.map((record) => <div className="stack" key={record.id}>
        <strong>{commitmentSlotLabel(record)}</strong>
        <div className="row">
          <CommitmentStatus value={record.status} />
          {record.admin_assigned && <Badge>Penempatan Pengurus</Badge>}
          {record.is_scheduled && <Badge>Terjadwal</Badge>}
          {record.effective_from && <span>Berlaku mulai {date(record.effective_from)}</span>}
          {record.current_until && <span>Masih berlaku sampai {date(record.current_until)}</span>}
          {record.status === 'APPROVED' && <Button variant="danger" disabled={!open} onClick={() => cancel(record)}>
            Batalkan komitmen
          </Button>}
        </div>
      </div>)}
      {!open && <small>Periode perubahan tutup. Hubungi Pengurus jika perlu menyesuaikan komitmen.</small>}
    </div> : <Empty label="Belum memilih komitmen" />}
  </Panel>
}

export function Commitments({ student = false }: { student?: boolean }) {
  const { semester } = usePeriod()
  const [chosenSemester, setChosenSemester] = useState('')
  const list = useRead<Page<Semester>>(student ? '/semesters?limit=100' : null)
  const term = chosenSemester || semester || list.data?.items[0]?.id
  return (
    <>
      <PageTitle title={student ? 'Komitmen Saya' : 'Komitmen Semester'} />
      {student && list.data && (
        <Field label="Semester komitmen">
          <select value={term ?? ''} onChange={(event) => setChosenSemester(event.target.value)}>
            {list.data.items.map((item) => <option key={item.id}>{item.id}</option>)}
          </select>
        </Field>
      )}
      {!student && <BulkCommitments term={term} />}
      {term ? <CommitmentWorkspace key={term} term={term} student={student} /> : <Empty label="Semester belum tersedia" />}
    </>
  )
}

function CommitmentWorkspace({ term, student }: { term: string; student: boolean }) {
  const base = `/semesters/${id(term)}`
  const [group, setGroup] = useState<Group>('AB')
  const query = useRead<Matrix>(student ? `${base}/commitments/eligible` : queryPath(`${base}/commitments/matrix`, { group }))
  const mine = useRead<Commitment[]>(student ? `${base}/commitments/me` : null)
  const write = useWrite()
  const [selected, setSelected] = useState<MatrixSlot | null>(null)
  const [cancelling, setCancelling] = useState<Commitment | null>(null)
  const current = mine.data?.find((record) => record.is_current)
  const approved = mine.data?.find((record) => record.status === 'APPROVED' && (record.is_current || record.is_scheduled))
  const [consent, setConsent] = useState(false)
  const [message, setMessage] = useState('')
  const [assistance, setAssistance] = useState(false)
  function choose(slot: MatrixSlot) {
    setSelected(slot)
    setConsent(false)
    setMessage('')
    write.reset()
  }
  return (
    <div className="stack">
      {!student && <div className="tabs" aria-label="Kelompok komitmen">
        {(['AB', 'DS'] as const).map((value) =>
          <Button key={value} aria-pressed={group === value} onClick={() => setGroup(value)}>Komitmen {value} — {locations[value]}</Button>
        )}
      </div>}
      <Load query={query}>
        {(matrix) => <>
          {student && <Load query={mine}>{(records) => <CurrentCommitment records={records} open={matrix.open}
            cancel={(record) => { write.reset(); setMessage(''); setCancelling(record) }} />}</Load>}
          <Panel title={`Komitmen ${matrix.group} — ${locations[matrix.group]}`} action={<Badge>{enrollmentLabel(matrix)}</Badge>}>
            {matrix.effective_from && <p className="muted">Berlaku mulai {date(matrix.effective_from)}</p>}
            {!student && <GroupControls base={base} matrix={matrix} />}
            <div className="commitment-grid">
              {days.map((day) => <section key={day} className="commitment-day">
                <h3>{day}</h3>
                {matrix.items.filter((slot) => slot.payload.hari === day).sort((a,b) => a.payload.jam.localeCompare(b.payload.jam))
                  .map((slot) => <div className="commitment-slot" key={slot.id}>
                    <strong>{slot.payload.shift} · {slot.payload.jam} WIB</strong>
                    <small>{slot.payload.lokasi}</small>
                    <span>{slot.occupied}/{slot.capacity} terisi</span>
                    <ul>{slot.members.map((name, index) => <li key={index}>{name}</li>)}</ul>
                    <Badge tone={slot.enrollment_open && slot.remaining ? 'positive' : 'warning'}>
                      {!slot.enrollment_open ? 'Ditutup' : slot.remaining ? `${slot.remaining} tempat tersedia` : 'Penuh'}
                    </Badge>
                    {student && approved?.slot_id !== slot.id && current?.slot_id === slot.id && <Badge>Masih berlaku</Badge>}
                    {!slot.operational_active && <small>Slot operasional nonaktif</small>}
                    {student && approved?.slot_id === slot.id ? <Badge tone="positive">Jadwal pilihan Anda</Badge> :
                      <Button variant="outline" disabled={student ? !mine.isSuccess || !canChoose(matrix.open, slot) : ['ENDED','ARCHIVED'].includes(matrix.status ?? '')} onClick={() => choose(slot)}>
                        {student ? (approved ? 'Ganti jadwal' : 'Pilih jadwal') : 'Pengaturan slot'}
                      </Button>}

                  </div>)}
              </section>)}
            </div>
          </Panel>
          {student ? <Panel title="Riwayat komitmen">
            <Load query={mine}>{(records) => {
              const history = records.filter((record) => !record.is_current && !record.is_scheduled)
              return history.length ? <Table head={['Jadwal','Status','Mulai berlaku']} rows={history.map((row) => [
                commitmentSlotLabel(row),
                <div><CommitmentStatus value={row.status} />{row.admin_assigned && <Badge>Penempatan Pengurus</Badge>}</div>,
                row.effective_from ? date(row.effective_from) : '—',
              ])} /> : <Empty label="Belum ada riwayat komitmen" />
            }}</Load>
          </Panel> : <AdminRoster base={base} matrix={matrix} />}
          {cancelling && <Dialog title="Batalkan komitmen" close={() => { if (!write.isPending) setCancelling(null) }}>
            <div className="stack">
              <strong>{commitmentSlotLabel(cancelling)}</strong>
              <p>Tempat pada slot ini tersedia kembali mulai {matrix.effective_from ? date(matrix.effective_from) : 'tanggal efektif pembatalan'}.
                Anda mungkin perlu memilih komitmen lain. Catatan piket sebelumnya tetap tersimpan.</p>
              {write.error && <Failure error={write.error} />}
              <div className="actions">
                <Button variant="outline" disabled={write.isPending} onClick={() => setCancelling(null)}>Batal</Button>
                <Button variant="danger" disabled={write.isPending || !matrix.open} onClick={() => write.mutate({
                  path: `${base}/commitments/${id(cancelling.id)}/cancel`,
                }, {
                  onSuccess: () => { setCancelling(null); setMessage('Komitmen dibatalkan.') },
                })}>Ya, batalkan</Button>
              </div>
            </div>
          </Dialog>}
          {selected && (student
            ? <Dialog title="Konfirmasi komitmen" close={() => setSelected(null)}>
              <div className="stack">
                <strong>{slotLabel(selected)}</strong>
                <p>{selected.occupied}/{selected.capacity} terisi</p>
                {approved && approved.slot_id !== selected.id && <p>Komitmen sebelumnya berlaku hingga perubahan ini efektif.</p>}
                <p>InsyaAllah, saya berkomitmen untuk melaksanakan piket pada jadwal yang telah dipilih dan akan melakukan konfirmasi atau mencari pengganti sesuai ketentuan apabila berhalangan.</p>
                <Field label="Saya yakin dengan pilihan jadwal ini dan bersedia menjalankan komitmen.">
                  <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
                </Field>
                {write.error && <Failure error={write.error} />}
                <div className="row">
                  <Button variant="outline" onClick={() => setSelected(null)}>Batal</Button>
                  <Button disabled={!consent || write.isPending || !mine.isSuccess} onClick={() => write.mutate({
                    path: `${base}/commitments`, body: { slot_id: selected.id, confirmed: true, replace: Boolean(approved && approved.slot_id !== selected.id) },
                  }, { onSuccess: () => { setSelected(null); setMessage('Komitmen disetujui.') }, onError: () => void query.refetch() })}>
                    Ya, Saya Berkomitmen
                  </Button>
                </div>
              </div>
            </Dialog>
            : <SlotEditor key={selected.id} base={base} slot={selected} close={() => setSelected(null)} />)}
        </>}
      </Load>
      {student && <Panel title="Tidak menemukan jadwal yang sesuai?">
        <Button variant="outline" onClick={() => setAssistance(true)}>Ajukan Bantuan Penempatan</Button>
      </Panel>}
      <PlacementInbox base={base} student={student} />
      {assistance && <AssistanceForm base={base} close={() => setAssistance(false)} />}
      {message && <div className="notice success" role="status">{message}</div>}
    </div>
  )
}

function SlotEditor({ base, slot, close }: { base: string; slot: MatrixSlot; close: () => void }) {
  const write = useWrite()
  return <Dialog title="Pengaturan kapasitas slot" close={close}>
    <form className="stack" onSubmit={(event) => {
      event.preventDefault()
      const form = new FormData(event.currentTarget)
      const capacity = form.get('capacity')
      write.mutate({ method: 'PUT', path: `${base}/commitments/slots/${id(slot.id)}`, body: {
        capacity: capacity ? Number(capacity) : null, enrollment_open: form.has('enrollment'),
        operational_active: form.has('operational'), reason: form.get('reason'),
      }}, { onSuccess: close })
    }}>
      <p>{slotLabel(slot)} · {slot.occupied} terisi</p>
      <Field label="Kapasitas khusus (kosong mengikuti default)"><input name="capacity" type="number" min={1} max={250} defaultValue={slot.override_capacity ?? ''} /></Field>
      <Field label="Pendaftaran dibuka"><input name="enrollment" type="checkbox" defaultChecked={slot.enrollment_open} /></Field>
      <Field label="Slot aktif untuk operasi"><input name="operational" type="checkbox" defaultChecked={slot.operational_active} /></Field>
      <Field label="Alasan"><textarea name="reason" required maxLength={500} /></Field>
      {write.error && <Failure error={write.error} />}
      <Button type="submit" disabled={write.isPending}>Simpan pengaturan</Button>
    </form>
  </Dialog>
}

function GroupControls({ base, matrix }: { base: string; matrix: Matrix }) {
  const write = useWrite()
  const [action, setAction] = useState<'capacity' | 'period' | null>(null)
  const locked = ['ENDED','ARCHIVED'].includes(matrix.status ?? '')
  return <>
    <div className="row">
      <Button variant="outline" disabled={locked} onClick={() => { setAction('capacity'); write.reset() }}>Kapasitas grup · {matrix.default_capacity}</Button>
      <Button variant="outline" disabled={locked} onClick={() => { setAction('period'); write.reset() }}>Atur periode pemilihan</Button>
    </div>
    {action && <Dialog title={action === 'capacity' ? 'Kapasitas grup' : 'Periode pemilihan WIB'} close={() => setAction(null)}>
      <form className="stack" onSubmit={(event) => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        const wibTime = (key: string) => form.get(key) ? `${form.get(key)}:00+07:00` : null
        const suffix = action === 'capacity' ? `/commitments/capacity/${matrix.group}` : '/commitment-period'
        const body = action === 'capacity'
          ? { capacity: Number(form.get('capacity')), reason: form.get('reason') }
          : { open: form.has('open'), opens_at: wibTime('opens'), closes_at: wibTime('closes') }
        write.mutate({ path: base + suffix, method: 'PUT', body }, { onSuccess: () => setAction(null) })
      }}>
        {action === 'capacity' ? <>
          <Field label="Kapasitas"><input name="capacity" type="number" min={1} max={250} defaultValue={matrix.default_capacity} required /></Field>
          <Field label="Alasan"><textarea name="reason" maxLength={500} required /></Field>
        </> : <>
          <Field label="Aktifkan pendaftaran"><input name="open" type="checkbox" defaultChecked={matrix.open} /></Field>
          <Field label="Buka pada (WIB)"><input name="opens" type="datetime-local" /></Field>
          <Field label="Tutup pada (WIB)"><input name="closes" type="datetime-local" /></Field>
        </>}
        {write.error && <Failure error={write.error} />}
        <Button type="submit" disabled={write.isPending}>Konfirmasi perubahan</Button>
      </form>
    </Dialog>}
  </>
}

function AdminRoster({ base, matrix }: { base: string; matrix: Matrix }) {
  const [search, setSearch] = useState('')
  const [complex, setComplex] = useState('')
  const [unassigned, setUnassigned] = useState(false)
  const [offset, setOffset] = useState(0)
  const [chosen, setChosen] = useState<string | null>(null)
  const [legacy, setLegacy] = useState<{ id: string; approve: boolean } | null>(null)
  const write = useWrite()
  const history = useRead<Page<Commitment>>(queryPath(`${base}/commitments`, { limit: 10, offset }))
  const all = matrix.roster ?? []
  const rows = all.filter((row) => (!unassigned || !row.slot_id) && (!complex || row.complex_id === complex)
    && `${row.id} ${row.display_name}`.toLowerCase().includes(search.toLowerCase()))
  return <>
    <Panel title="Anggota dan penempatan">
      <div className="row">
        <Field label="Cari santri"><input value={search} onChange={(event) => setSearch(event.target.value)} /></Field>
        <Field label="Kompleks"><select value={complex} onChange={(event) => setComplex(event.target.value)}>
          <option value="">Semua kompleks</option>{[...new Set(all.map((row) => row.complex_id))].map((value) => <option key={value}>{value}</option>)}
        </select></Field>
        <Field label="Tanpa komitmen"><input type="checkbox" checked={unassigned} onChange={(event) => setUnassigned(event.target.checked)} /></Field>
      </div>
      <Table head={['Santri','Kompleks','Slot','Tindakan']} rows={rows.map((row) => [row.display_name, row.complex_id, row.slot_id ?? '—',
        <Button variant="outline" disabled={['ENDED','ARCHIVED'].includes(matrix.status ?? '')} onClick={() => { setChosen(row.id); write.reset() }}>Kelola penempatan</Button>,
      ])} />
    </Panel>
    <Panel title="Riwayat komitmen dan permintaan lama">
      <Load query={history}>{(page) => <>
        <Table head={['Santri','Slot','Status','Tindakan']} rows={page.items.map((row) => [row.student_id, row.slot_id, <div><CommitmentStatus value={row.status} />{row.admin_assigned && <Badge>Penempatan Pengurus</Badge>}</div>,
          row.status === 'PENDING' && matrix.status !== 'ARCHIVED' && <div className="row">
            <Button variant="outline" disabled={matrix.status === 'ENDED'} onClick={() => setLegacy({ id: row.id, approve: true })}>Setujui permintaan lama</Button>
            <Button variant="outline" onClick={() => setLegacy({ id: row.id, approve: false })}>Tolak permintaan lama</Button>
          </div>,
        ])} />
        <Pagination page={page} change={setOffset} />
      </>}</Load>
    </Panel>
    {chosen && <Dialog title="Kelola penempatan" close={() => setChosen(null)}>
      <form className="stack" onSubmit={(event) => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        write.mutate({ method: 'PUT', path: `${base}/commitments/manual`, body: {
          student_id: chosen, slot_id: form.get('slot') || null, reason: form.get('reason'),
        }}, { onSuccess: () => setChosen(null) })
      }}>
        <Field label="Penempatan"><select name="slot" defaultValue={all.find((row) => row.id === chosen)?.slot_id ?? ''}>
          <option value="">Batalkan komitmen</option>
          {matrix.items.map((slot) => <option key={slot.id} value={slot.id}>{slotLabel(slot)}</option>)}
        </select></Field>
        <Field label="Alasan"><textarea name="reason" maxLength={500} required /></Field>
        {write.error && <Failure error={write.error} />}
        <Button type="submit" disabled={write.isPending}>Konfirmasi penempatan</Button>
      </form>
    </Dialog>}
    {legacy && <ReasonDialog title="Tinjau komitmen lama" action="Simpan keputusan" close={() => setLegacy(null)}
      pending={write.isPending} error={write.error} submit={(reason) => write.mutate({
        path: `${base}/commitments/${id(legacy.id)}/review`, body: { approve: legacy.approve, reason },
      }, { onSuccess: () => setLegacy(null) })} />}
  </>
}

function PlacementInbox({ base, student }: { base: string; student: boolean }) {
  const [offset, setOffset] = useState(0)
  const [decision, setDecision] = useState<{ id: string; status: string } | null>(null)
  const requests = useRead<Page<Placement>>(queryPath(`${base}/placement-requests`, { limit: 10, offset }))
  const write = useWrite()
  const labels: Record<string, string> = {
    PENDING: 'Menunggu penanganan', IN_PROGRESS: 'Dalam penanganan', RESOLVED: 'Selesai', CLOSED: 'Ditutup',
  }
  return <Panel title={student ? 'Bantuan penempatan saya' : 'Bantuan penempatan'}>
    <Load query={requests}>{(page) => <>
      <Table head={['Santri','Hari dan shift','Keterangan','Status','Tindakan']} rows={page.items.map((row) => [
        row.display_name, [...row.preferred_days, ...row.preferred_shifts].join(', '), row.explanation,
        <div>{labels[row.status]}{row.resolution_note && <small>{row.resolution_note}</small>}</div>,
        !student && ['PENDING','IN_PROGRESS'].includes(row.status) && <div className="row">
          {(['IN_PROGRESS','RESOLVED','CLOSED'] as const).filter((status) => status !== row.status).map((status) => (
            <Button key={status} variant="outline" onClick={() => { write.reset(); setDecision({ id: row.id, status }) }}>{labels[status]}</Button>
          ))}
        </div>,
      ])} />
      <Pagination page={page} change={setOffset} />
    </>}</Load>
    {decision && <ReasonDialog title="Tanggapi bantuan penempatan" action="Simpan keputusan" close={() => setDecision(null)}
      pending={write.isPending} error={write.error} submit={(reason) => write.mutate({
        method: 'PATCH', path: `${base}/placement-requests/${id(decision.id)}`, body: { status: decision.status, reason },
      }, { onSuccess: () => setDecision(null) })} />}
  </Panel>
}

function AssistanceForm({ base, close }: { base: string; close: () => void }) {
  const write = useWrite()
  return <Dialog title="Ajukan Bantuan Penempatan" close={close}>
    <form className="stack" onSubmit={(event) => {
      event.preventDefault()
      const form = new FormData(event.currentTarget)
      write.mutate({ path: `${base}/placement-requests`, body: {
        preferred_days: form.getAll('days'), preferred_shifts: form.getAll('shifts'), explanation: form.get('explanation'),
      } }, { onSuccess: close })
    }}>
      <fieldset><legend>Hari yang sesuai</legend><div className="row">
        {days.map((day) => <label key={day}><input name="days" value={day} type="checkbox" /> {day}</label>)}
      </div></fieldset>
      <fieldset><legend>Shift yang memungkinkan</legend><div className="row">
        <label><input name="shifts" type="checkbox" value="PAGI" /> Pagi</label>
        <label><input name="shifts" type="checkbox" value="SORE" /> Sore</label>
      </div></fieldset>
      <Field label="Kendala jadwal"><textarea name="explanation" required maxLength={500} /></Field>
      <p className="muted">Jelaskan kendala waktu yang relevan. Hindari informasi pribadi yang tidak diperlukan.</p>
      {write.error && <Failure error={write.error} />}
      <Button disabled={write.isPending} type="submit">Kirim permintaan</Button>
    </form>
  </Dialog>
}
