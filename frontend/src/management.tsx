import { useState, type FormEvent, type ReactNode } from 'react'
import { z } from 'zod'
import { id, queryPath, useRead, useWrite, weekPath, type Page } from './api/client'
import type { Commitment, Contract, Semester, Slot, Student, Weekly } from './api/types'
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

const reserveSchema = z.object({ slot_id: z.string().trim().min(1).max(80) })
export function canChoose(open: boolean, slot: Slot | undefined) {
  return open && !!slot && (slot.remaining ?? 0) > 0
}
function Toast({ message }: { message: string }) {
  return (
    <div className="notice success" role="status">
      {message}
    </div>
  )
}
export function Commitments({ student = false }: { student?: boolean }) {
  const { semester } = usePeriod()
  const base = semester ? `/semesters/${id(semester)}` : ''
  const [offset, setOffset] = useState(0)
  const [choice, setChoice] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [review, setReview] = useState<{ item: Commitment; approve: boolean } | null>(null)
  const [message, setMessage] = useState('')
  const info = useRead<Semester>(student ? null : '/semesters/active')
  const eligible = useRead<{ open: boolean; items: Slot[] }>(
    student && base ? `${base}/commitments/eligible` : null,
  )
  const mine = useRead<Commitment[]>(student && base ? `${base}/commitments/me` : null)
  const all = useRead<Page<Commitment> & { distribution: { slot_id: string; approved: number }[] }>(
    !student && base ? queryPath(`${base}/commitments`, { limit: 15, offset }) : null,
  )
  const write = useWrite()
  const labels = useRead<Page<Slot>>('/regular-slots?limit=100')
  const slot = eligible.data?.items.find((x) => x.id === choice)
  const select = () => {
    const parsed = reserveSchema.safeParse({ slot_id: choice })
    if (!parsed.success || !canChoose(!!eligible.data?.open, slot)) return
    write.mutate(
      { path: `${base}/commitments`, body: parsed.data },
      {
        onSuccess: () => {
          setConfirm(false)
          setMessage('Pilihan komitmen diajukan.')
        },
      },
    )
  }
  return (
    <>
      <PageTitle
        title={student ? 'Komitmen Saya' : 'Komitmen Semester'}
        detail="Lihat status komitmen dan kapasitas slot untuk semester aktif."
      />
      <div className="stack">
        {!semester ? (
          <Empty label="Semester belum tersedia" />
        ) : student ? (
          <>
            <Panel title="Komitmen tercatat">
              <Load query={mine}>
                {(data) => (
                  <Table
                    head={['Slot', 'Status', 'Mulai berlaku']}
                    rows={data.map((x) => [
                      x.slot_id,
                      <Status value={x.status} />,
                      x.effective_from ? date(x.effective_from) : '—',
                    ])}
                  />
                )}
              </Load>
            </Panel>
            <Panel title="Pilih slot komitmen">
              <Load query={eligible}>
                {(data) => (
                  <div className="stack">
                    <div className="row">
                      <Badge tone={data.open ? 'positive' : 'warning'}>
                        Periode {data.open ? 'dibuka' : 'ditutup'}
                      </Badge>
                      <small>{semester}</small>
                    </div>
                    <Table
                      head={['Slot', 'Jadwal', 'Tersedia', '']}
                      rows={data.items.map((x) => [
                        x.id,
                        `${x.payload.hari}, ${x.payload.jam} · ${x.payload.lokasi}`,
                        x.remaining ?? '—',
                        <Button
                          variant="outline"
                          disabled={!canChoose(data.open, x)}
                          onClick={() => {
                            write.reset()
                            setChoice(x.id)
                            setConfirm(true)
                          }}
                        >
                          Pilih slot
                        </Button>,
                      ])}
                    />
                  </div>
                )}
              </Load>
            </Panel>
          </>
        ) : (
          <>
            <Panel title="Periode pemilihan">
              <div className="row">
                <Badge>{semester}</Badge>
                {info.data?.id === semester && (
                  <Button
                    variant="outline"
                    disabled={write.isPending}
                    onClick={() =>
                      write.mutate(
                        {
                          path: `${base}/commitment-period`,
                          method: 'PUT',
                          body: { open: !info.data?.commitment_open },
                        },
                        { onSuccess: () => setMessage('Periode pemilihan diperbarui.') },
                      )
                    }
                  >
                    {info.data.commitment_open ? 'Tutup periode' : 'Buka periode'}
                  </Button>
                )}
              </div>
            </Panel>
            <Panel title="Daftar komitmen">
              <Load query={all}>
                {(data) => (
                  <>
                    <Table
                      head={['Santri', 'Slot', 'Status', '']}
                      rows={data.items.map((x) => [
                        x.student_id,
                        x.slot_id,
                        <Status value={x.status} />,
                        x.status === 'PENDING' ? (
                          <div className="row">
                            <Button
                              variant="outline"
                              onClick={() => {
                                write.reset()
                                setReview({ item: x, approve: true })
                              }}
                            >
                              Setujui
                            </Button>
                            <Button
                              variant="plain"
                              onClick={() => {
                                write.reset()
                                setReview({ item: x, approve: false })
                              }}
                            >
                              Tolak
                            </Button>
                          </div>
                        ) : (
                          '—'
                        ),
                      ])}
                    />
                    <Pagination page={data} change={setOffset} />
                  </>
                )}
              </Load>
            </Panel>
            <Panel title="Distribusi slot">
              <Load query={all}>
                {(data) => (
                  <Table
                    head={['Slot', 'Waktu', 'Disetujui']}
                    rows={data.distribution.map((x) => [
                      x.slot_id,
                      labels.data?.items.find((s) => s.id === x.slot_id)?.payload.jam ?? '—',
                      x.approved,
                    ])}
                  />
                )}
              </Load>
            </Panel>
          </>
        )}
        {confirm && (
          <Dialog title="Konfirmasi pilihan slot" close={() => setConfirm(false)}>
            <div className="stack">
              <p>
                Ajukan komitmen untuk slot <b>{choice}</b>?
              </p>
              {write.error && <Failure error={write.error} />}
              <div className="row">
                <Button variant="outline" onClick={() => setConfirm(false)}>
                  Batal
                </Button>
                <Button disabled={write.isPending} onClick={select}>
                  Ajukan komitmen
                </Button>
              </div>
            </div>
          </Dialog>
        )}
        {review && (
          <ReasonDialog
            title={review.approve ? 'Setujui komitmen' : 'Tolak komitmen'}
            action="Simpan keputusan"
            pending={write.isPending}
            error={write.error}
            close={() => setReview(null)}
            submit={(reason) =>
              write.mutate(
                {
                  path: `${base}/commitments/${id(review.item.id)}/review`,
                  body: { approve: review.approve, reason },
                },
                {
                  onSuccess: () => {
                    setReview(null)
                    setMessage('Keputusan komitmen tersimpan.')
                  },
                },
              )
            }
          />
        )}
        {write.error && !confirm && !review && <Failure error={write.error} />}
        {message && <Toast message={message} />}
      </div>
    </>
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
    { key: 'shift', label: 'Shift' },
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
  const [edit, setEdit] = useState<Student | null>(null)
  const [membership, setMembership] = useState<MasterRow | null>(null)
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
    const form = new FormData(e.currentTarget)
    const body: Record<string, unknown> = Object.fromEntries(form)
    if (tab === 'santri') {
      body.active = form.has('active')
      if (edit) delete body.id
    } else
      for (const field of fields[tab])
        if (field.type === 'number') body[field.key] = Number(body[field.key])
    write.mutate(
      {
        path: edit ? `/students/${id(edit.id)}` : masterTabs[tab].path,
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
    santri: ['ID Santri', 'Kompleks', 'Status', ''],
    semester: ['Semester', 'Mulai', 'Selesai', 'Status', ''],
    kompleks: ['Kompleks', 'Kelompok'],
    slot: ['Slot', 'Hari', 'Lokasi', 'Jam'],
    katalog: ['Tugas', 'Lokasi', 'Jenis pekerjaan', 'Kapasitas'],
  }
  const row = (item: MasterRow): ReactNode[] => {
    const active = (
      <Badge tone={item.active ? 'positive' : 'neutral'}>{item.active ? 'Aktif' : 'Tidak aktif'}</Badge>
    )
    if (tab === 'santri')
      return [
        item.id,
        item.complex_id,
        active,
        <Button
          variant="outline"
          onClick={() => {
            write.reset()
            setEdit(item as Student)
            setOpen(true)
          }}
        >
          Ubah
        </Button>,
      ]
    if (tab === 'semester')
      return [
        item.id,
        item.starts,
        item.ends,
        active,
        <div className="row">
          <Button
            variant="outline"
            onClick={() => {
              write.reset()
              setMembership(item)
            }}
          >
            Keanggotaan
          </Button>
          {!item.active && (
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
        </div>,
      ]
    if (tab === 'kompleks') return [item.id, item.duty_group]
    if (tab === 'slot') return [item.id, item.payload?.hari, item.payload?.lokasi, item.payload?.jam]
    return [item.id, item.payload?.lokasi, item.payload?.jenis_pekerjaan, item.payload?.kapasitas_default]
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
                aria-label="Cari ID santri"
                placeholder="Cari ID santri"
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
            title={edit ? 'Ubah santri' : `Tambah ${masterTabs[tab].label.toLowerCase()}`}
            close={close}
          >
            <form className="stack" onSubmit={submit}>
              {tab === 'santri' ? (
                <>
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
                </>
              ) : (
                fields[tab].map((f) => (
                  <Field key={f.key} label={f.label}>
                    {f.options ? (
                      <select name={f.key} required>
                        {f.options.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type={f.type ?? 'text'}
                        name={f.key}
                        required
                        min={f.min}
                        max={f.max}
                        maxLength={f.key === 'jenis_pekerjaan' ? 500 : 80}
                      />
                    )}
                  </Field>
                ))
              )}
              {write.error && <Failure error={write.error} />}
              <div className="actions">
                <Button type="submit" disabled={write.isPending}>
                  Simpan
                </Button>
              </div>
            </form>
          </Dialog>
        )}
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
                    body: { student_id: form.get('student_id'), active: form.has('active') },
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
              {write.error && <Failure error={write.error} />}
              <Button type="submit" disabled={write.isPending}>
                Simpan keanggotaan
              </Button>
            </form>
          </Dialog>
        )}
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
  const { semester, week } = usePeriod()
  const path = semester && week ? weekPath(semester, week) : null
  const query = useRead<Weekly>(path)
  return (
    <>
      <PageTitle
        title="Input Mingguan"
        detail="Kelola kebutuhan reguler, kehadiran, peserta Roan, dan kapasitas tugas."
      />
      {path ? (
        <Load query={query}>{(data) => <WeekEditor key={path} path={path} initial={data} />}</Load>
      ) : (
        <Empty label="Pilih semester dan minggu operasional" />
      )}
    </>
  )
}
function WeekEditor({ path, initial }: { path: string; initial: Weekly }) {
  const [demand, setDemand] = useState<Contract['Demand'][]>(() =>
    (initial.demand ?? []).map((x) => ({ slot_id: x.slot_id, workers: x.kebutuhan_petugas })),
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
    const common = { participants: people, tasks, merges }
    const body =
      tab === 'roan'
        ? common
        : tab === 'reguler'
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
        path: tab === 'roan' ? `${path}/roan` : tab === 'kehadiran' ? `${path}/presence` : path,
        method: tab === 'kehadiran' ? 'PATCH' : 'PUT',
        body,
      },
      {
        onSuccess: () => {
          setMessage('Input mingguan tersimpan.')
          if (tab === 'kehadiran') setDirtyPresence([])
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
        <form className="stack" onSubmit={save}>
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
                  head={['Slot', 'Kebutuhan petugas']}
                  rows={demand.map((x, i) => [
                    x.slot_id,
                    <input
                      type="number"
                      min={0}
                      max={5}
                      required
                      aria-label={`Kebutuhan ${x.slot_id}`}
                      value={x.workers}
                      onChange={(e) =>
                        setDemand((before) =>
                          before.map((r, j) => (j === i ? { ...r, workers: Number(e.target.value) } : r)),
                        )
                      }
                    />,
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
                  onChange={(e) => setFilter(e.target.value)}
                  placeholder="Filter ID santri"
                />
              </Field>
              <div className="scroll-limit">
                <Table
                  head={['Santri', 'Slot', 'Hadir', 'Tersedia']}
                  rows={attendance
                    .filter((x) => x.student_id.toLowerCase().includes(filter.toLowerCase()))
                    .slice(0, 120)
                    .map((a) => {
                      const key = `${a.student_id}:${a.slot_id}`
                      const change = (field: 'present' | 'available', value: boolean) => {
                        setDirtyPresence((prev) => (prev.includes(key) ? prev : [...prev, key]))
                        setAttendance((prev) =>
                          prev.map((r) =>
                            `${r.student_id}:${r.slot_id}` === key ? { ...r, [field]: value } : r,
                          ),
                        )
                      }
                      return [
                        a.student_id,
                        a.slot_id,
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
                          t.task_id,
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
          <div>
            <Button
              type="submit"
              disabled={
                write.isPending ||
                (tab === 'kehadiran' && !dirtyPresence.length) ||
                (tab === 'roan' && roster !== capacity)
              }
            >
              {write.isPending ? 'Menyimpan…' : 'Simpan input'}
            </Button>
          </div>
        </form>
      </Panel>
    </div>
  )
}
