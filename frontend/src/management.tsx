import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ApiError, id, queryPath, useRead, useWrite, weekPath, type Page } from './api/client'
import type { Contract, Semester, Slot, Weekly } from './api/types'
import { usePeriod } from './app'
import { ReasonDialog } from './operations'
import {
  Badge,
  Button,
  Dialog,
  Empty,
  Failure,
  Field,
  Load,
  PageTitle,
  Pagination,
  Panel,
  Status,
  Table,
  date,
  number,
} from './ui'

export { canChoose, Commitments } from './commitments'

function Toast({ message }: { message: string }) {
  return (
    <div className="notice success" role="status">
      {message}
    </div>
  )
}
type MasterTab = 'santri' | 'semester' | 'kompleks' | 'slot' | 'katalog'
type MasterForm = {
  key: string
  label: string
  type?: string
  options?: string[]
  min?: number
  max?: number
}
const fields: Record<Exclude<MasterTab, 'santri'>, MasterForm[]> = {
  semester: [
    { key: 'id', label: 'ID semester' },
    { key: 'starts', label: 'Mulai', type: 'date' },
    { key: 'ends', label: 'Selesai', type: 'date' },
  ],
  kompleks: [
    { key: 'id', label: 'Nama kompleks' },
    { key: 'duty_group', label: 'Kelompok', options: ['AB', 'DS'] },
  ],
  slot: [
    { key: 'slot_id', label: 'ID slot' },
    { key: 'hari', label: 'Hari', options: ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'] },
    { key: 'lokasi', label: 'Lokasi', options: ['Ndalem Ibu', 'Ndalem Umi'] },
    { key: 'kelompok_piket', label: 'Kelompok piket', options: ['AB', 'DS'] },
    { key: 'shift', label: 'Shift', options: ['Pagi', 'Sore'] },
    { key: 'jam', label: 'Jam', type: 'time' },
  ],
  katalog: [
    { key: 'tugas_id', label: 'ID tugas' },
    { key: 'lokasi', label: 'Lokasi' },
    { key: 'kategori_pekerjaan', label: 'Kategori' },
    { key: 'jenis_pekerjaan', label: 'Deskripsi tugas' },
    { key: 'estimasi_durasi', label: 'Estimasi menit', type: 'number', min: 1, max: 480 },
    { key: 'tingkat_kesulitan', label: 'Kesulitan', type: 'number', min: 1, max: 5 },
    { key: 'bobot_beban', label: 'Bobot', type: 'number', min: 1, max: 5 },
    { key: 'prioritas_pekerjaan', label: 'Prioritas', options: ['UTAMA', 'BIASA'] },
    { key: 'kapasitas_default', label: 'Kapasitas', type: 'number', min: 1, max: 200 },
  ],
}
const masterTabs: Record<MasterTab, { label: string; path: string }> = {
  santri: { label: 'Santri', path: '/students' },
  semester: { label: 'Semester', path: '/semesters' },
  kompleks: { label: 'Kompleks', path: '/complexes' },
  slot: { label: 'Slot reguler', path: '/regular-slots' },
  katalog: { label: 'Katalog Roan', path: '/roan/tasks' },
}
type MasterRow = {
  id: string
  status?: Semester["status"]
  display_name?: string | null
  active?: boolean
  complex_id?: string
  starts?: string
  ends?: string
  duty_group?: string
  payload?: Record<string, string | number>
}
export function Master() {
  const [tab, setTab] = useState<MasterTab>('santri')
  const [offset, setOffset] = useState(0)
  const [filter, setFilter] = useState('')
  const [open, setOpen] = useState(false)
  const [edit, setEdit] = useState<MasterRow | null>(null)
  const [deleting, setDeleting] = useState<MasterRow | null>(null)
  const [membership, setMembership] = useState<MasterRow | null>(null)
  const [archiving, setArchiving] = useState<MasterRow | null>(null)
  const [activate, setActivate] = useState<MasterRow | null>(null)
  const [success, setSuccess] = useState('')
  const list = useRead<Page<MasterRow>>(
    queryPath(masterTabs[tab].path, { limit: 15, offset, q: tab === 'santri' ? filter : undefined }),
  )
  const complexes = useRead<Page<MasterRow>>(tab === 'santri' ? '/complexes?limit=100' : null)
  const members = useRead<Page<{ student_id: string; active: boolean }>>(
    membership ? `/semesters/${id(membership.id)}/memberships?limit=100` : null,
  )
  const write = useWrite()
  const close = () => {
    setOpen(false)
    setEdit(null)
  }
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (write.isPending) return
    const form = new FormData(e.currentTarget)
    const body: Record<string, unknown> = Object.fromEntries(form)
    if (tab === 'santri') {
      body.active = form.has('active')
      body.display_name = String(form.get('display_name') ?? '').trim() || null
      if (edit) {
        delete body.id
        body.reason = String(form.get('reason') ?? '').trim() || null
      }
    } else
      for (const field of fields[tab])
        if (field.type === 'number') body[field.key] = Number(body[field.key])
    write.mutate(
      {
        path: edit ? `${masterTabs[tab].path}/${id(edit.id)}` : masterTabs[tab].path,
        method: edit ? 'PATCH' : 'POST',
        body,
      },
      {
        onSuccess: () => {
          close()
          setSuccess('Data induk tersimpan.')
        },
      },
    )
  }
  const headers: Record<MasterTab, string[]> = {
    santri: ['ID Santri', 'Nama', 'Kompleks', 'Status', 'Aksi'],
    semester: ['Semester', 'Mulai', 'Selesai', 'Status', 'Aksi'],
    kompleks: ['Kompleks', 'Kelompok', 'Aksi'],
    slot: ['Slot', 'Hari', 'Lokasi', 'Jam', 'Aksi'],
    katalog: ['Tugas', 'Lokasi', 'Jenis pekerjaan', 'Kapasitas', 'Aksi'],
  }
  const row = (item: MasterRow): ReactNode[] => {
    const active = (
      <Badge tone={item.active ? 'positive' : 'neutral'}>{item.active ? 'Aktif' : 'Tidak aktif'}</Badge>
    )
    const actions = (tab !== 'semester' || (!item.active && item.status === 'PREPARATION')) && <>
      <Button variant="outline" onClick={() => { write.reset(); setSuccess(''); setEdit(item); setOpen(true) }}>Ubah</Button>
      <Button variant="danger" onClick={() => { write.reset(); setSuccess(''); setDeleting(item) }}>Hapus</Button>
    </>
    if (tab === 'santri') return [item.id, item.display_name ?? item.id, item.complex_id, active, <div className="row">{actions}</div>]
    if (tab === 'semester')
      return [
        item.id,
        item.starts,
        item.ends,
        <Badge>{item.status ? { PREPARATION: "Persiapan", ACTIVE: "Aktif", ENDED: "Berakhir", ARCHIVED: "Diarsipkan" }[item.status] : "Tidak tersedia"}</Badge>,
        <div className="row">
          {actions}
          <Button
            variant="outline"
            onClick={() => {
              write.reset()
              setMembership(item)
            }}
          >
            Keanggotaan
          </Button>
          {!item.active && item.status === "PREPARATION" && (
            <Button
              variant="outline"
              onClick={() => {
                write.reset()
                setActivate(item)
              }}
            >
              Aktifkan
            </Button>
          )}
          {item.status === 'ENDED' && <Button variant="outline" onClick={() => { write.reset(); setArchiving(item) }}>Arsipkan</Button>}
        </div>,
      ]
    const buttons = <div className="row">{actions}</div>
    if (tab === 'kompleks') return [item.id, item.duty_group, buttons]
    if (tab === 'slot') return [item.id, item.payload?.hari, item.payload?.lokasi, item.payload?.jam, buttons]
    return [item.id, item.payload?.lokasi, item.payload?.jenis_pekerjaan, item.payload?.kapasitas_default, buttons]
  }
  return (
    <>
      <PageTitle
        title="Data Induk"
        detail="Kelola santri, semester dan referensi operasional."
        action={
          <Button
            onClick={() => {
              write.reset()
              setOpen(true)
            }}
          >
            Tambah {masterTabs[tab].label.toLowerCase()}
          </Button>
        }
      />
      <div className="stack">
        <div className="tabs">
          {Object.entries(masterTabs).map(([k, v]) => (
            <button
              key={k}
              type="button"
              aria-pressed={tab === k}
              onClick={() => {
                setTab(k as MasterTab)
                setOffset(0)
                setFilter('')
                setSuccess('')
              }}
            >
              {v.label}
            </button>
          ))}
        </div>
        <Panel
          title={masterTabs[tab].label}
          action={
            tab === 'santri' ? (
              <input
                className="query-select"
                aria-label="Cari ID atau nama santri"
                placeholder="Cari ID atau nama santri"
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value)
                  setOffset(0)
                }}
              />
            ) : undefined
          }
        >
          <Load query={list}>
            {(data) => (
              <>
                <Table head={headers[tab]} rows={data.items.map(row)} />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        </Panel>
        {success && <Toast message={success} />}
        {open && (
          <Dialog
            title={`${edit ? 'Ubah' : 'Tambah'} ${masterTabs[tab].label.toLowerCase()}`}
            close={close}
          >
            <form className="stack" onSubmit={submit}>
              {tab === 'santri' ? (
                <>
                  <Field label="Nama tampilan"><input name="display_name" defaultValue={edit?.display_name ?? ''} maxLength={120} /></Field>
                  {!edit && (
                    <Field label="ID santri">
                      <input name="id" maxLength={80} required />
                    </Field>
                  )}
                  <Field label="Kompleks">
                    <select name="complex_id" defaultValue={edit?.complex_id} required>
                      <option value="">Pilih kompleks</option>
                      {complexes.data?.items.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.id} · {c.duty_group}
                        </option>
                      ))}
                    </select>
                  </Field>
                  <label className="row">
                    <input type="checkbox" name="active" defaultChecked={edit?.active ?? true} /> Santri
                    aktif
                  </label>
                  {edit && <Field label="Alasan perubahan">
                    <input name="reason" maxLength={500} required />
                  </Field>}
                </>
              ) : (
                fields[tab].map((f) => {
                  const value = edit?.payload?.[f.key] ?? edit?.[f.key as keyof MasterRow]
                  const initial = typeof value === 'string' || typeof value === 'number' ? value : undefined
                  return <Field key={f.key} label={f.label}>
                    {f.options ? (
                      <select name={f.key} defaultValue={initial} required>
                        {f.options.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={f.type ?? 'text'}
                        name={f.key}
                        defaultValue={initial}
                        required
                        min={f.min}
                        max={f.max}
                        maxLength={f.key === 'jenis_pekerjaan' ? 500 : 80}
                      />
                    )}
                  </Field>
                })
              )}
              {edit && tab !== 'santri' && <Field label="Alasan perubahan">
                <input name="reason" maxLength={500} required />
              </Field>}
              {write.error && <Failure error={write.error} />}
              <div className="actions">
                <Button variant="outline" onClick={close} disabled={write.isPending}>Batal</Button>
                <Button type="submit" disabled={write.isPending}>
                  {write.isPending ? 'Menyimpan…' : 'Simpan'}
                </Button>
              </div>
            </form>
          </Dialog>
        )}
        {deleting && <ReasonDialog
          title={`Hapus ${masterTabs[tab].label.toLowerCase()} ${deleting.id}`}
          detail={`Hapus permanen ${deleting.id}? Data yang masih digunakan akan dipertahankan.`}
          action="Hapus"
          destructive
          pending={write.isPending}
          error={write.error}
          close={() => { if (!write.isPending) setDeleting(null) }}
          submit={(reason) => write.mutate({
            path: `${masterTabs[tab].path}/${id(deleting.id)}`, method: 'DELETE', body: { reason },
          }, { onSuccess: () => {
            setDeleting(null)
            if (list.data?.items.length === 1 && offset > 0) setOffset(Math.max(0, offset - 15))
            setSuccess('Data induk dihapus.')
          } })}
        />}
        {membership && (
          <Dialog title={`Keanggotaan ${membership.id}`} close={() => setMembership(null)}>
            <Load query={members}>
              {(data) => (
                <Table
                  head={['Santri', 'Keanggotaan']}
                  rows={data.items.map((x) => [x.student_id, x.active ? 'Aktif' : 'Tidak aktif'])}
                />
              )}
            </Load>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault()
                const form = new FormData(e.currentTarget)
                write.mutate(
                  {
                    path: `/semesters/${id(membership.id)}/memberships`,
                    method: 'PUT',
                    body: { student_id: form.get('student_id'), active: form.has('active'),
                      reason: String(form.get('reason') ?? '').trim() || null },
                  },
                  {
                    onSuccess: () => {
                      setSuccess('Keanggotaan diperbarui.')
                      setMembership(null)
                    },
                  },
                )
              }}
            >
              <Field label="ID santri">
                <input name="student_id" required />
              </Field>
              <label className="row">
                <input name="active" type="checkbox" defaultChecked /> Keanggotaan aktif
              </label>
              <Field label="Alasan penonaktifan keanggotaan">
                <input name="reason" maxLength={500} />
              </Field>
              {write.error && <Failure error={write.error} />}
              <Button type="submit" disabled={write.isPending}>
                Simpan keanggotaan
              </Button>
            </form>
          </Dialog>
        )}
        {archiving && <ReasonDialog title="Arsipkan semester" detail={archiving.id} action="Konfirmasi pengarsipan" pending={write.isPending}
          error={write.error} close={() => setArchiving(null)} submit={(reason) => write.mutate({
            path: `/semesters/${id(archiving.id)}/archive`, body: { approve: true, reason },
          }, { onSuccess: () => { setSuccess('Semester diarsipkan.'); setArchiving(null) } })} />}
        {activate && (
          <Dialog title="Aktifkan semester" close={() => setActivate(null)}>
            <div className="stack">
              <p>Jadikan {activate.id} sebagai semester aktif?</p>
              {write.error && <Failure error={write.error} />}
              <div className="actions">
                <Button
                  onClick={() =>
                    write.mutate(
                      { path: `/semesters/${id(activate.id)}/activate` },
                      {
                        onSuccess: () => {
                          setSuccess('Semester aktif diperbarui.')
                          setActivate(null)
                        },
                      },
                    )
                  }
                  disabled={write.isPending}
                >
                  Konfirmasi
                </Button>
              </div>
            </div>
          </Dialog>
        )}
      </div>
    </>
  )
}

export function WeeklyInputs() {
  const { semester, week, weeks } = usePeriod()
  const path = semester && week ? weekPath(semester, week) : null
  const query = useRead<Weekly>(path)
  const selected = weeks?.items.find((entry) => entry.number === week)
  const write = useWrite()
  const [prepare, setPrepare] = useState(false)
  const [copy, setCopy] = useState('')
  return (
    <>
      <PageTitle
        title="Input Mingguan"
        detail="Kelola kebutuhan reguler, kehadiran, peserta Roan, dan kapasitas tugas."
      />
      {path && query.error instanceof ApiError && query.error.code === 'WEEK_NOT_FOUND' ? (
        <Panel title="Input minggu ini belum disiapkan">
          {selected && <p>{date(selected.starts)} – {date(selected.ends)} WIB</p>}
          <p>Siapkan kebutuhan piket berdasarkan anggota dan komitmen semester aktif.</p>
          {selected?.stage === 'HISTORICAL' ? <p>Minggu historis hanya dapat dibaca.</p>
            : <Button onClick={() => { setCopy(''); write.reset(); setPrepare(true) }}>Siapkan Input Mingguan</Button>}
        </Panel>
      ) : path ? (
        <Load query={query}>{(data) => <WeekEditor key={path} path={path} initial={data} readOnly={selected?.stage === 'HISTORICAL'} />}</Load>
      ) : (
        <Empty label="Pilih semester dan minggu operasional" />
      )}
      {prepare && path && <Dialog title="Siapkan Input Mingguan" close={() => setPrepare(false)}>
        <div className="stack">
          <Field label="Sumber konfigurasi"><select value={copy} onChange={(event) => setCopy(event.target.value)}>
            <option value="">Keanggotaan dan katalog semester</option>
            {weeks?.items.filter((entry) => entry.prepared && entry.number < week).map((entry) => (
              <option key={entry.number} value={entry.number}>Salin konfigurasi minggu {entry.number}</option>
            ))}
          </select></Field>
          <p>Grid awal memuat asumsi berdasarkan keanggotaan dan komitmen. Konfirmasi kehadiran sebelum menjalankan optimasi.</p>
          {write.error && <Failure error={write.error} />}
          <Button disabled={write.isPending} onClick={() => write.mutate({
            path: `${path}/initialize`, body: { confirmed: true, copy_from: copy ? Number(copy) : null },
          }, { onSuccess: () => setPrepare(false) })}>Konfirmasi inisialisasi</Button>
        </div>
      </Dialog>}
    </>
  )
}
type DemandRow = Contract['Demand'] & { desired_workers?: number; exception_reason?: string | null }
function WeekEditor({ path, initial, readOnly }: { path: string; initial: Weekly; readOnly?: boolean }) {
  const [demand, setDemand] = useState<DemandRow[]>(() =>
    (initial.demand ?? []).map((x) => ({ slot_id: x.slot_id, workers: x.kebutuhan_petugas, desired_workers: x.desired_workers, exception_reason: x.exception_reason })),
  )
  const [people, setPeople] = useState(initial.participants ?? [])
  const [tasks, setTasks] = useState<Contract['TaskInput'][]>(() =>
    (initial.tasks ?? []).map((x) => ({
      task_id: x.tugas_id,
      capacity: x.kapasitas_aktual,
      status: x.status_tugas,
      weight: x.bobot_beban_aktual,
      reason: x.persetujuan_pengurus,
    })),
  )
  const [merges, setMerges] = useState(initial.merges ?? [])
  const [attendance, setAttendance] = useState(initial.availability ?? [])
  const [dirtyPresence, setDirtyPresence] = useState<string[]>([])
  const [filter, setFilter] = useState('')
  const [attendancePage, setAttendancePage] = useState(0)
  const [dirty, setDirty] = useState(false)
  const [confirmed, setConfirmed] = useState(initial.attendance_confirmed !== false)
  const [resetting, setResetting] = useState(false)
  const slots = useRead<Page<Slot>>('/regular-slots?limit=100')
  const slotLabels = new Map(slots.data?.items.map((slot) => [slot.id, `${slot.payload.hari} · ${slot.payload.lokasi} · ${slot.payload.jam} WIB`]))
  const personnel = attendance.filter((row) => `${row.student_id} ${row.slot_id} ${slotLabels.get(row.slot_id) ?? ''}`.toLowerCase().includes(filter.toLowerCase()))
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true }
    const check = (event: Event) => { if (!window.confirm('Perubahan input belum disimpan. Tinggalkan halaman?')) event.preventDefault() }
    const nav = (event: MouseEvent) => {
      if (event.target instanceof Element && event.target.closest('a[href]')) {
        check(event)
        if (event.defaultPrevented) event.stopPropagation()
      }
    }
    window.addEventListener('beforeunload', warn)
    window.addEventListener('piketopt-period-changing', check)
    document.addEventListener('click', nav, true)
    return () => {
      window.removeEventListener('beforeunload', warn)
      window.removeEventListener('piketopt-period-changing', check)
      document.removeEventListener('click', nav, true)
    }
  }, [dirty])
  const [tab, setTab] = useState<'reguler' | 'roan' | 'kehadiran'>('reguler')
  const [holiday, setHoliday] = useState(initial.holiday?.holiday ?? false)
  const [reason, setReason] = useState(initial.holiday?.holiday_reason ?? '')
  const [message, setMessage] = useState('')
  const write = useWrite()
  const [feasible, setFeasible] = useState(false)
  const diagnostics = useRead<Weekly>(feasible ? `${path}/feasibility` : null)
  const roster = people.filter((x) => x.status === 'TERSEDIA').length
  const capacity = tasks.filter((x) => x.status === 'AKTIF').reduce((a, b) => a + b.capacity, 0)
  const save = (e: FormEvent) => {
    e.preventDefault()
    if (readOnly) return
    const fullSave = tab === 'reguler' || !confirmed
    const common = { participants: people, tasks, merges }
    const body =
      !fullSave && tab === 'roan'
        ? common
        : fullSave
          ? {
              ...common,
              demand,
              availability: attendance,
              holiday,
              holiday_reason: holiday ? reason.trim() : null,
            }
          : { rows: attendance.filter((x) => dirtyPresence.includes(`${x.student_id}:${x.slot_id}`)) }
    write.mutate(
      {
        path: fullSave ? path : tab === 'roan' ? `${path}/roan` : `${path}/presence`,
        method: !fullSave && tab === 'kehadiran' ? 'PATCH' : 'PUT',
        body,
      },
      {
        onSuccess: () => {
          setMessage('Input mingguan tersimpan.')
          if (fullSave || tab === 'kehadiran') setDirtyPresence([])
          if (fullSave) setConfirmed(true)
          setDirty(false)
        },
      },
    )
  }
  return (
    <div className="stack">
      <Panel
        title={`Minggu ${initial.week} · ${initial.semester_id}`}
        action={
          <Button
            variant="outline"
            onClick={() => {
              setFeasible(true)
              if (feasible) void diagnostics.refetch()
            }}
          >
            Periksa kelayakan
          </Button>
        }
      >
        <p className="muted">
          {date(initial.monday)} – {date(initial.sunday)} · WIB
        </p>
        {!confirmed && <p className="notice">Grid awal belum dikonfirmasi. Periksa kehadiran dan simpan konfirmasi sebelum optimasi.</p>}
        {readOnly && <p className="notice">Minggu historis hanya dapat dibaca.</p>}
        {feasible && (
          <Load query={diagnostics}>
            {(data) => (
              <div className="row">
                <span>
                  Reguler <Status value={data.regular.feasible ? 'LAYAK' : 'TIDAK_LAYAK'} />
                </span>
                <span>
                  Roan <Status value={data.roan.feasible ? 'LAYAK' : 'TIDAK_LAYAK'} />
                </span>
                {data.regular.reason && <small>{data.regular.reason}</small>}
                {data.roan.reason && <small>{data.roan.reason}</small>}
              </div>
            )}
          </Load>
        )}
      </Panel>
      <Panel>
        <div className="tabs">
          {(['reguler', 'roan', 'kehadiran'] as const).map((x) => (
            <button
              key={x}
              type="button"
              aria-pressed={tab === x}
              onClick={() => {
                setTab(x)
                write.reset()
                setMessage('')
              }}
            >
              {x[0].toUpperCase() + x.slice(1)}
            </button>
          ))}
        </div>
        <form className="stack" onSubmit={save} onChange={() => setDirty(true)}>
          <fieldset className="stack" disabled={readOnly}>
          {tab === 'reguler' && (
            <>
              <label className="row">
                <input type="checkbox" checked={holiday} onChange={(e) => setHoliday(e.target.checked)} />{' '}
                Minggu libur
              </label>
              {holiday && (
                <Field label="Alasan libur">
                  <input
                    required
                    maxLength={500}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                  />
                </Field>
              )}
              <div className="scroll-limit">
                <Table
                  head={['Slot', 'Target', 'Kebutuhan efektif', 'Alasan pengecualian']}
                  rows={demand.map((x, i) => [
                    slotLabels.get(x.slot_id) ?? x.slot_id,
                    <input aria-label={`Target ${x.slot_id}`} type="number" min={0} max={2} required value={x.desired_workers ?? 2}
                      onChange={(event) => setDemand((before) => before.map((row, index) =>
                        index === i ? { ...row, desired_workers: Number(event.target.value) } : row))} />,
                    <input
                      type="number"
                      min={0}
                      max={2}
                      required
                      aria-label={`Kebutuhan ${x.slot_id}`}
                      value={x.workers}
                      onChange={(e) =>
                        setDemand((before) =>
                          before.map((r, j) => (j === i ? { ...r, workers: Number(e.target.value) } : r)),
                        )
                      }
                    />,
                    <input aria-label={`Alasan ${x.slot_id}`} maxLength={500} value={x.exception_reason ?? ''} onChange={(event) =>
                      setDemand((before) => before.map((row, index) => index === i ? { ...row, exception_reason: event.target.value || null } : row))
                    } />,
                  ])}
                />
              </div>
            </>
          )}
          {tab === 'kehadiran' && (
            <>
              <Field label="Cari santri">
                <input
                  value={filter}
                  onChange={(e) => { setFilter(e.target.value); setAttendancePage(0) }}
                  placeholder="Filter santri, slot, hari atau lokasi"
                />
              </Field>
              <div className="scroll-limit">
                <Table
                  head={['Santri', 'Slot', 'Hadir', 'Tersedia']}
                  rows={personnel.slice(attendancePage * 30, attendancePage * 30 + 30)
                    .map((a) => {
                      const key = `${a.student_id}:${a.slot_id}`
                      const change = (field: 'present' | 'available', value: boolean) => {
                        setDirtyPresence((prev) => (prev.includes(key) ? prev : [...prev, key]))
                        setAttendance((prev) =>
                          prev.map((r) =>
                            `${r.student_id}:${r.slot_id}` === key ? { ...r, [field]: value,
                              present: field === 'present' ? value : (r.present || value),
                              available: field === 'available' ? value : (r.available && value),
                            } : r,
                          ),
                        )
                      }
                      return [
                        a.student_id,
                        slotLabels.get(a.slot_id) ?? a.slot_id,
                        <input
                          type="checkbox"
                          aria-label={`Hadir ${key}`}
                          checked={a.present}
                          onChange={(e) => change('present', e.target.checked)}
                        />,
                        <input
                          type="checkbox"
                          aria-label={`Tersedia ${key}`}
                          checked={a.available}
                          onChange={(e) => change('available', e.target.checked)}
                        />,
                      ]
                    })}
                />
              </div>
              <div className="row">
                <Button variant="outline" disabled={attendancePage === 0} onClick={() => setAttendancePage((page) => page - 1)}>Sebelumnya</Button>
                <span>{personnel.length ? attendancePage * 30 + 1 : 0}–{Math.min((attendancePage + 1) * 30, personnel.length)} dari {personnel.length}</span>
                <Button variant="outline" disabled={(attendancePage + 1) * 30 >= personnel.length} onClick={() => setAttendancePage((page) => page + 1)}>Berikutnya</Button>
              </div>

            </>
          )}
          {tab === 'roan' && (
            <>
              <div className="row">
                <Badge tone={roster === capacity ? 'positive' : 'warning'}>
                  {roster} peserta / {capacity} kapasitas aktif
                </Badge>
              </div>
              <div className="grid2">
                <Panel title="Peserta Roan">
                  <div className="scroll-limit">
                    <Table
                      head={['Santri', 'Ketersediaan']}
                      rows={people.map((p, i) => [
                        p.student_id,
                        <select
                          aria-label={`Status ${p.student_id}`}
                          value={p.status}
                          onChange={(e) =>
                            setPeople((prev) =>
                              prev.map((x, j) =>
                                i === j ? { ...x, status: e.target.value as typeof p.status } : x,
                              ),
                            )
                          }
                        >
                          {['TERSEDIA', 'IZIN', 'TIDAK_HADIR'].map((s) => (
                            <option key={s}>{s}</option>
                          ))}
                        </select>,
                      ])}
                    />
                  </div>
                </Panel>
                <Panel title="Kapasitas paket">
                  <div className="scroll-limit">
                    <Table
                      head={['Tugas', 'Status', 'Kapasitas', 'Alasan']}
                      rows={tasks.map((t, i) => {
                        const edit = (value: Partial<Contract['TaskInput']>) =>
                          setTasks((prev) => prev.map((x, j) => (i === j ? { ...x, ...value } : x)))
                        return [
                          initial.tasks?.find((task) => task.tugas_id === t.task_id)?.jenis_pekerjaan ?? t.task_id,
                          <select
                            aria-label={`Status ${t.task_id}`}
                            value={t.status}
                            onChange={(e) => edit({ status: e.target.value as typeof t.status })}
                          >
                            {['AKTIF', 'NONAKTIF', 'DIGABUNG'].map((s) => (
                              <option key={s}>{s}</option>
                            ))}
                          </select>,
                          <input
                            type="number"
                            aria-label={`Kapasitas ${t.task_id}`}
                            min="0"
                            max="200"
                            required
                            value={t.capacity}
                            onChange={(e) => edit({ capacity: Number(e.target.value) })}
                          />,
                          <input
                            aria-label={`Alasan ${t.task_id}`}
                            required
                            maxLength={500}
                            value={t.reason}
                            onChange={(e) => edit({ reason: e.target.value })}
                          />,
                        ]
                      })}
                    />
                  </div>
                </Panel>
              </div>
              <Panel title="Penggabungan eksplisit">
                <div className="stack">
                  {merges.map((x, i) => (
                    <div key={i} className="form-grid">
                      {(['source', 'target', 'reason'] as const).map((k) => (
                        <Field
                          key={k}
                          label={{ source: 'Tugas sumber', target: 'Tugas tujuan', reason: 'Alasan' }[k]}
                        >
                          <input
                            required
                            value={x[k]}
                            onChange={(e) =>
                              setMerges((prev) =>
                                prev.map((v, j) => (i === j ? { ...v, [k]: e.target.value } : v)),
                              )
                            }
                          />
                        </Field>
                      ))}
                      <Button
                        variant="plain"
                        onClick={() => setMerges((prev) => prev.filter((_, j) => i !== j))}
                      >
                        Hapus penggabungan
                      </Button>
                    </div>
                  ))}
                  <div>
                    <Button
                      variant="outline"
                      onClick={() => setMerges((prev) => [...prev, { source: '', target: '', reason: '' }])}
                    >
                      Tambah penggabungan
                    </Button>
                  </div>
                </div>
              </Panel>
            </>
          )}
          {write.error && <Failure error={write.error} />}
          {message && <Toast message={message} />}
          <div className="row weekly-save">
            <Button type="submit" disabled={write.isPending || (confirmed && tab === 'kehadiran' && !dirtyPresence.length)}>
              {write.isPending ? 'Menyimpan…' : confirmed ? 'Simpan input' : 'Simpan dan konfirmasi grid'}
            </Button>
            {!confirmed && <Button variant="outline" onClick={() => { write.reset(); setResetting(true) }}>Reset draf input</Button>}
          </div>
          </fieldset>
        </form>
      </Panel>
      {resetting && <ReasonDialog title="Reset draf input mingguan" action="Konfirmasi reset" pending={write.isPending}
        error={write.error} close={() => setResetting(false)} submit={(reason) => write.mutate({
          path, method: 'DELETE', body: { reason },
        }, { onSuccess: () => { setDirty(false); setResetting(false) } })} />}
    </div>
  )
}
