import { useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CalendarDays, Download, Play, Send } from 'lucide-react'
import { ApiError, type Page, exportSchedule, id, queryPath, useRead, useWrite, weekPath } from './api/client'
import type {
  Assignment,
  Contract,
  Feasible,
  Generation,
  LeaveRow,
  RegularPlanning,
  Run,
  RunKind,
  Schedule,
  ScheduleDetail,
  Version,
  Weekly,
} from './api/types'
import { usePeriod } from './app'
import { MultiweekDrafts } from './multiweek'
import { Convergence } from './dashboards'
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
  Pending,
  Status,
  Table,
  date,
  number,
} from './ui'

function selectable(rows: Schedule[] | undefined, current: string) {
  return rows?.some((row) => row.id === current) ? current : (rows?.[0]?.id ?? '')
}
const boardKind = (kind?: RunKind) => (kind === 'roan' ? 'Roan Akbar' : 'Piket Reguler')
function success(label: string) {
  return (
    <div role="status" className="notice success">
      {label}
    </div>
  )
}

export function Calendar({ items, weekStart }: { items: Assignment[]; weekStart?: string }) {
  if (!items.length) return <Empty label="Belum ada penugasan pada jadwal ini" />
  const first = weekStart ?? [...items].sort((a, b) => a.tanggal.localeCompare(b.tanggal))[0].tanggal
  const start = new Date(`${first}T00:00:00Z`)
  start.setUTCDate(start.getUTCDate() - ((start.getUTCDay() + 6) % 7))
  const days = Array.from({ length: 7 }, (_, i) =>
    new Date(start.getTime() + i * 86400000).toISOString().slice(0, 10),
  )
  const names = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
  return (
    <div className="calendar-wrap" tabIndex={0} aria-label="Kalender mingguan">
      <div className="calendar">
        {days.map((day, i) => (
          <section key={day} className="day-cell">
            <h3>{names[i]}</h3>
            <small>{date(day)}</small>
            {items
              .filter((x) => x.tanggal === day)
              .map((x) => (
                <div key={x.assignment_id} className="day-assignment">
                  <b>
                    {x.jam.slice(0, 5)} · {x.key}
                  </b>
                  <br />
                  {x.santri_id}
                </div>
              ))}
          </section>
        ))}
      </div>
    </div>
  )
}
function AssignmentTable({ rows, names = {} }: { rows: Assignment[]; names?: Record<string, string> }) {
  return (
    <Table
      head={['Tanggal · WIB', 'Slot / tugas', 'Posisi', 'Santri']}
      rows={rows.map((a) => [`${date(a.tanggal)} · ${a.jam.slice(0, 5)}`, a.key, a.posisi, names[a.santri_id] ?? a.santri_id])}
    />
  )
}
function RegularMatrix({ schedule, assignments, student }: { schedule: ScheduleDetail; assignments: Assignment[]; student?: boolean }) {
  const [location, setLocation] = useState('')
  const slots = Object.entries(schedule.slots ?? {})
  const locations = ['Ndalem Ibu', 'Ndalem Umi'].filter((value) => !location || value === location)
  const days = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu']
  return <div className="stack">
    <Field label="Lokasi Reguler"><select value={location} onChange={(event) => setLocation(event.target.value)}>
      <option value="">Semua lokasi</option>
      <option>Ndalem Ibu</option>
      <option>Ndalem Umi</option>
    </select></Field>
    <Table head={['Lokasi dan shift', ...days]} rows={locations.flatMap((place) => ['07:00', '16:00'].map((clock) => [
      <div className="stack"><strong>{place}</strong><small>{clock === '07:00' ? 'Pagi' : 'Sore'} · {clock} WIB</small></div>,
      ...days.map((day) => {
        const entry = slots.find(([, slot]) => slot.lokasi === place && slot.jam === clock && slot.hari === day)
        if (!entry) return '—'
        const [key] = entry
        const assigned = assignments.filter((item) => item.key === key)
        const demand = schedule.demand?.[key]
        const target = demand?.desired_workers ?? demand?.kebutuhan_petugas
        return <div className={place === 'Ndalem Ibu' ? 'regular-cell ibu' : 'regular-cell umi'}>
          {assigned.length > 0 && <ul>{assigned.map((item) => <li key={item.assignment_id}>
            {schedule.names?.[item.santri_id] ?? item.santri_id}
          </li>)}</ul>}
          {!student && target !== undefined && <small>
            {target === 0 ? 'Nonaktif' : `${assigned.length}/${target} petugas`}
          </small>}
          {assigned.length > 2 ? <Badge tone="warning">Melebihi batas</Badge>
            : !student && target !== undefined && assigned.length < target ? <Badge tone="warning">Kurang {target - assigned.length}</Badge> : null}
        </div>
      }),
    ]))} />
  </div>
}

function RoanBoard({ schedule, snapshot, student }: { schedule: ScheduleDetail; snapshot: ScheduleDetail['snapshot']; student?: boolean }) {
  const [location, setLocation] = useState('')
  const locations = [...new Set(snapshot.tasks.map((task) => task.lokasi))].sort()
  const rows = snapshot.tasks.filter((task) => !location || task.lokasi === location)
  return <div className="stack">
    <Field label="Lokasi tugas Roan"><select value={location} onChange={(event) => setLocation(event.target.value)}>
      <option value="">Semua lokasi</option>
      {locations.map((value) => <option key={value}>{value}</option>)}
    </select></Field>
    <Table head={student ? ['Tugas','Lokasi','Santri'] : ['Tugas','Lokasi','Status','Kapasitas','Santri']} rows={rows.map((task) => {
      const names = snapshot.assignments.filter((item) => item.key === task.tugas_id).map((item) =>
        schedule.names?.[item.santri_id] ?? item.santri_id)
      const title = schedule.task_names?.[task.tugas_id] ?? task.kategori ?? task.tugas_id
      return student ? [title, task.lokasi, names.join(', ')] : [
        title, task.lokasi, <Status value={task.status} />, task.kapasitas, names.join(', ') || '—',
      ]
    })} />
  </div>
}

export function ReasonDialog({
  title,
  action,
  pending,
  error,
  close,
  submit,
  detail,
  destructive = false,
}: {
  title: string
  action: string
  pending: boolean
  error: Error | null
  close: () => void
  submit: (reason: string) => void
  detail?: string
  destructive?: boolean
}) {
  const [reason, setReason] = useState('')
  return (
    <Dialog title={title} close={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          if (reason.trim() && !pending) submit(reason.trim())
        }}
      >
        {detail && <p className="muted">{detail}</p>}
        <Field label="Alasan">
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} required />
        </Field>
        {error && <Failure error={error} />}
        <div className="actions">
          <Button variant="outline" onClick={close} disabled={pending}>
            Batal
          </Button>
          <Button variant={destructive ? 'danger' : 'primary'} type="submit" disabled={!reason.trim() || pending}>
            {pending ? 'Menyimpan…' : action}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
function ScheduleView({
  schedule,
  student,
  onOpenLeave,
}: {
  schedule: ScheduleDetail
  student?: boolean
  onOpenLeave?: (a: Assignment) => void
}) {
  const regular = schedule.snapshot.jenis_piket === 'REGULER'
  const [display, setDisplay] = useState<'kalender' | 'tabel'>('kalender')
  const [version, setVersion] = useState<number | null>(null)
  const [fetchVersions, setFetchVersions] = useState(false)
  const [message, setMessage] = useState('')
  const [fail, setFail] = useState<Error | null>(null)
  const versions = useRead<Version[]>(fetchVersions ? `/schedules/${id(schedule.id)}/versions` : null)
  const changes = useRead<
    {
      version: number
      changes: {
        assignment_id: string
        previous_worker?: string
        replacement_worker?: string
        previous_key?: string
        replacement_key?: string
      }[]
    }[]
  >(fetchVersions ? `/schedules/${id(schedule.id)}/changes` : null)
  const snapshot = versions.data?.find((v) => v.version === version)?.snapshot ?? schedule.snapshot
  return (
    <div className="stack">
      <div className="row between">
        <div className="row">
          <Status value={schedule.withdrawn ? 'PUBLIKASI_DITARIK' : schedule.published ? 'TERBIT' : 'DRAF'} />
          <Badge>Versi {version ?? schedule.version}</Badge>
          <small>
            {snapshot.semester_id} · Minggu {snapshot.minggu} · WIB
          </small>
        </div>
        <div className="row">
          <Button variant="outline" onClick={() => setFetchVersions(!fetchVersions)}>
            Riwayat versi
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              setMessage('')
              setFail(null)
              void exportSchedule(schedule.id)
                .then(() => setMessage('CSV siap diunduh.'))
                .catch((e: Error) => setFail(e))
            }}
          >
            <Download size={15} /> Ekspor CSV
          </Button>
        </div>
      </div>
      {fail && <Failure error={fail} />}
      {message && success(message)}
      {fetchVersions && (
        <div className="grid2">
          <Panel title="Versi jadwal">
            <Load query={versions}>
              {(data) => (
                <div className="row">
                  {data.map((x) => (
                    <Button
                      variant={x.version === (version ?? schedule.version) ? 'primary' : 'outline'}
                      key={x.version}
                      onClick={() => setVersion(x.version)}
                    >
                      Versi {x.version}
                    </Button>
                  ))}
                  <Button variant="plain" onClick={() => setVersion(null)}>
                    Versi terbaru
                  </Button>
                </div>
              )}
            </Load>
          </Panel>
          <Panel title="Perubahan">
            <Load query={changes}>
              {(data) => (
                <Table
                  head={['Versi', 'Posisi', 'Sebelum', 'Sesudah']}
                  rows={data.flatMap((x) =>
                    x.changes.map((c) => [
                      x.version,
                      c.assignment_id,
                      c.previous_worker ?? c.previous_key ?? '—',
                      c.replacement_worker ?? c.replacement_key ?? '—',
                    ]),
                  )}
                />
              )}
            </Load>
          </Panel>
        </div>
      )}
      <div className="tabs">
        <button type="button" aria-pressed={display === 'kalender'} onClick={() => setDisplay('kalender')}>
          {regular ? 'Matriks Reguler' : 'Tugas Roan'}
        </button>
        <button type="button" aria-pressed={display === 'tabel'} onClick={() => setDisplay('tabel')}>
          Tabel
        </button>
      </div>
      {display === 'kalender' ? (
        regular ? <RegularMatrix schedule={schedule} assignments={snapshot.assignments} student={student} />
          : <RoanBoard schedule={schedule} snapshot={snapshot} student={student} />
      ) : (
        <AssignmentTable rows={snapshot.assignments} names={schedule.names} />
      )}
      {student && version === null && snapshot.assignments.length > 0 && (
        <div className="row">
          {snapshot.assignments.map((x) => (
            <Button key={x.assignment_id} variant="outline" onClick={() => onOpenLeave?.(x)}>
              Ajukan izin · {date(x.tanggal)} {x.jam.slice(0, 5)}
            </Button>
          ))}
        </div>
      )}
    </div>
  )
}
function Feasibility({ weekly, kind }: { weekly: Weekly; kind: RunKind }) {
  const data: Feasible = kind === 'regular' ? weekly.regular : weekly.roan
  return (
    <div className="stack">
      <div className="row">
        <Status value={data.feasible ? 'LAYAK' : 'TIDAK_LAYAK'} />
        <b>{boardKind(kind)}</b>
        <small>
          {date(weekly.monday)}–{date(weekly.sunday)}
        </small>
      </div>
      {kind === 'regular' && data.planning && <PlanningHistory data={data.planning} />}
      {data.reason && <p className="notice">{data.reason}</p>}
      {kind === 'roan' ? (
        <p className="muted">
          Peserta tersedia {number(data.participants)} · Kapasitas aktif {number(data.active_capacity)} ·
          Konfirmasi reguler tertunda {number(data.pending)}
        </p>
      ) : (
        data.slots && (
          <div className="scroll-limit">
            <Table
              head={['Slot', 'Target', 'Kebutuhan efektif', 'Kandidat layak', 'Kekurangan calon']}
              rows={data.slots.map((s) => [s.slot_id, s.required, s.effective ?? s.required, s.eligible, Math.max(s.unfilled ?? 0, s.required - s.eligible, 0)])}
            />
          </div>
        )
      )}
    </div>
  )
}
function PlanningHistory({ data }: { data: RegularPlanning }) {
  return <div className="stack">
    <p><strong>Histori aktual</strong> {data.actual_assignments} · <strong>Proyeksi penugasan</strong> {data.projected_assignments}</p>
    {data.sources.length > 0 && <p className="muted">Dasar proyeksi: {data.sources.map((source) =>
      `minggu ${source.week} (${source.published ? 'terbit' : 'draf'}, ${source.projected_assignments} proyeksi)`).join(', ')}.</p>}
    {data.unavailable_weeks.length > 0 && <p className="notice">
      Minggu {data.unavailable_weeks.join(', ')} belum memiliki jadwal yang dapat dipakai sebagai proyeksi.
    </p>}
    {data.ignored_draft_weeks.length > 0 && <p className="notice">
      Draf minggu {data.ignored_draft_weeks.join(', ')} yang usang atau tidak valid dilewati. Buat ulang dari minggu paling awal yang terdampak.
    </p>}
  </div>
}

export function RunSummary({ run }: { run: Run }) {
  const q = useRead<Generation[]>(`/optimization/runs/${id(run.id)}/convergence`)
  const metrics = useRead<{ status: string; metrics: Run['metrics']; diagnostics: Run['diagnostics'] }>(
    `/optimization/runs/${id(run.id)}/metrics`,
  )
  return (
    <div className="grid-analytic">
      <Panel title="Konvergensi optimasi" action={<Status value={run.status} />}>
        <Load query={q}>{(data) => <Convergence data={data} />}</Load>
      </Panel>
      <Panel title="Hasil optimasi">
        <Load query={metrics}>
          {(data) => (
            <div className="stack">
              <div className="detail-list">
                <div>
                  <b>Penalti total</b>
                  <span>{number(data.metrics?.fitness)}</span>
                </div>
                <div>
                  <b>Durasi</b>
                  <span>{run.runtime_seconds == null ? '—' : `${number(run.runtime_seconds)} dtk`}</span>
                </div>
                <div>
                  <b>ID optimasi</b>
                  <small>{run.id}</small>
                </div>
              </div>
              {run.config && (
                <div className="detail-list">
                  <div>
                    <b>Seed</b>
                    <span>{run.config.ga.random_seed}</span>
                  </div>
                  <div>
                    <b>Populasi / generasi</b>
                    <span>
                      {run.config.ga.population_size} / {run.config.ga.generations}
                    </span>
                  </div>
                  <div>
                    <b>Konfigurasi</b>
                    <small>{run.config.source}</small>
                  </div>
                </div>
              )}
              {data.diagnostics?.planning && <PlanningHistory data={data.diagnostics.planning} />}
              {typeof data.diagnostics?.reason === 'string' && (
                <p className="notice">{data.diagnostics.reason}</p>
              )}
              <Table
                head={['Komponen', 'Penalti normalisasi']}
                rows={Object.entries(data.metrics?.normalized ?? {}).map(([key, v]) => [key, number(v)])}
              />
            </div>
          )}
        </Load>
      </Panel>
    </div>
  )
}
export function Schedules({ kind, student = false }: { kind?: RunKind; student?: boolean }) {
  const { semester, week, weeks } = usePeriod()
  const [batchRunning, setBatchRunning] = useState(false)
  const [params, setParams] = useSearchParams()
  const [filter, setFilter] = useState<RunKind | ''>('')
  const [offset, setOffset] = useState(0)
  const [showFeasible, setShowFeasible] = useState(false)
  const [seed, setSeed] = useState(42)
  const [provisional, setProvisional] = useState('')
  const [shortage, setShortage] = useState('')
  const [catalog, setCatalog] = useState(params.get('katalog') ?? '')
  const [run, setRun] = useState<Run | null>(null)
  const [publish, setPublish] = useState(false)
  const [withdrawalTarget, setWithdrawalTarget] = useState<string | null>(null)
  const [leave, setLeave] = useState<Assignment | null>(null)
  const [message, setMessage] = useState('')
  const schedules = useRead<Page<Schedule>>(
    queryPath('/schedules', {
      kind: kind ?? filter,
      semester_id: student ? undefined : semester,
      week: student ? undefined : week || undefined,
      limit: 15,
      offset,
    }),
  )
  const chosen = params.get('jadwal') || run?.schedule_id || selectable(schedules.data?.items, '')
  const detail = useRead<ScheduleDetail>(chosen ? `/schedules/${id(chosen)}` : null)
  const feasible = useRead<Weekly>(
    !student && semester && week && showFeasible ? `${weekPath(semester, week)}/feasibility` : null,
  )
  const optimize = useWrite<Run>()
  const publishReq = useWrite()
  const withdrawReq = useWrite()
  const submit = useWrite()
  const openWindow = useWrite<{ id: string }>()
  const key = useRef<{ input: string; uuid: string } | null>(null)
  const recent = useRead<Page<Run>>(
    !student && semester ? queryPath('/optimization/runs', { semester_id: semester, limit: 50 }) : null,
  )
  const recentRun = recent.data?.items.find((r) => r.schedule_id === chosen)
  const fullRun = useRead<Run>(recentRun ? `/optimization/runs/${id(recentRun.id)}` : null)
  const result = run && (!chosen || run.schedule_id === chosen) ? run : fullRun.data
  const pick = (value: string) => {
    setParams(value ? { jadwal: value } : {})
    setMessage('')
  }
  const generate = (e: FormEvent) => {
    e.preventDefault()
    if (!kind || !semester || !week || !Number.isInteger(seed)) return
    const body = {
      semester_id: semester,
      week,
      seed,
      ...(kind === 'regular' && shortage.trim() ? { shortage_reason: shortage.trim() } : {}),
      ...(provisional.trim() ? { provisional_reason: provisional.trim() } : {}),
      ...(catalog.trim() ? { catalog_id: catalog.trim() } : {}),
    }
    const input = JSON.stringify(body)
    if (key.current?.input !== input) key.current = { input, uuid: crypto.randomUUID() }
    optimize.mutate(
      { path: `/optimization/${kind}`, body, key: key.current.uuid },
      {
        onSuccess: (data) => {
          if (kind === 'regular') key.current = null
          setRun(data)
          pick(data.schedule_id ?? '')
        },
        onError: (error) => {
          if (kind === 'regular' && error instanceof ApiError && error.code === 'STALE_INPUT') key.current = null
        },
      },
    )
  }
  return (
    <>
      <PageTitle
        title={student ? 'Jadwal Saya' : boardKind(kind)}
        detail={
          student
            ? 'Lihat penugasan terbit dan informasi izin.'
            : 'Tinjau kebutuhan, buat draf, dan terbitkan jadwal.'
        }
      />
      <div className="stack">
        {!student && kind && (
          <Panel
            title="Persiapan optimasi"
            action={
              <Button variant="outline" disabled={!semester || !week} onClick={() => setShowFeasible(true)}>
                Periksa kelayakan
              </Button>
            }
          >
            <div className="stack">
              {showFeasible && semester && week > 0 && (
                <Load query={feasible}>{(data) => <Feasibility weekly={data} kind={kind} />}</Load>
              )}
              <form className="form-grid" onSubmit={generate}>
                <Field label="Seed optimasi">
                  <input
                    type="number"
                    min={0}
                    max={4294967295}
                    required
                    value={seed}
                    onChange={(e) => setSeed(e.target.valueAsNumber)}
                  />
                </Field>
                {kind === 'regular' && <Field label="Alasan jika menyetujui kekurangan petugas">
                  <input value={shortage} maxLength={500} onChange={(event) => setShortage(event.target.value)} />
                </Field>}
                {kind === 'roan' && (
                  <>
                    <Field label="Alasan provisional (opsional)">
                      <input
                        maxLength={500}
                        value={provisional}
                        onChange={(e) => setProvisional(e.target.value)}
                      />
                    </Field>
                    <Field label="ID keputusan katalog (opsional)">
                      <input value={catalog} onChange={(e) => setCatalog(e.target.value)} />
                    </Field>
                  </>
                )}
                <Button disabled={!semester || !week || optimize.isPending || batchRunning} type="submit">
                  <Play size={15} />
                  {optimize.isPending ? 'Menjalankan optimasi…' : `Buat draf ${boardKind(kind)}`}
                </Button>
              </form>
              {optimize.isPending && (
                <Pending label="Optimasi sedang berlangsung. Hasil tersedia setelah server selesai." />
              )}
              {optimize.error && <Failure error={optimize.error} />}
              {result && result.status !== 'COMPLETED' && (
                <div className="notice">
                  <Status value={result.status} />{' '}
                  {result.diagnostics?.reason === 'STALE_INPUT'
                    ? 'Input atau proyeksi sebelumnya berubah. Buat ulang draf Reguler.'
                    : String(result.diagnostics?.reason ?? 'Lihat diagnosis run pada analitik.')}
                </div>
              )}
              {kind === 'roan' && (
                <div className="row">
                  <Button
                    variant="outline"
                    disabled={!semester || !week || openWindow.isPending}
                    onClick={() =>
                      openWindow.mutate({
                        path: '/schedules/roan/leave-window',
                        body: { semester_id: semester, week },
                      })
                    }
                  >
                    Buka jendela izin Roan
                  </Button>
                  {openWindow.data && success('Jendela izin Roan dibuka.')}
                  {openWindow.error && <Failure error={openWindow.error} />}
                </div>
              )}
            </div>
          </Panel>
        )}
        {!student && kind === 'regular' && semester && weeks && <MultiweekDrafts
          key={semester} semester={semester} current={week} weeks={weeks.items} seed={seed} shortage={shortage}
          individualRunning={optimize.isPending} onOpen={pick} onRunning={setBatchRunning} />}
        {result && <RunSummary run={result} />}
        <Panel
          title={student ? 'Daftar jadwal terbit' : 'Daftar jadwal'}
          action={
            student ? (
              <select
                className="query-select"
                aria-label="Jenis piket"
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value as typeof filter)
                  setOffset(0)
                  pick('')
                }}
              >
                <option value="">Semua jenis</option>
                <option value="regular">Reguler</option>
                <option value="roan">Roan</option>
              </select>
            ) : undefined
          }
        >
          <Load query={schedules}>
            {(data) => (
              <>
                <Table
                  head={['Semester', 'Minggu', 'Jenis', 'Status', '']}
                  rows={data.items.map((s) => [
                    s.semester_id,
                    s.week,
                    s.kind,
                    <Status value={s.withdrawn ? 'PUBLIKASI_DITARIK' : s.published ? 'TERBIT' : 'DRAF'} />,
                    <Button variant="outline" onClick={() => pick(s.id)}>
                      Buka jadwal
                    </Button>,
                  ])}
                />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        </Panel>
        {chosen && (
          <Panel
            title="Detail jadwal"
            action={
              !student && detail.data && (detail.data.withdrawal ? (
                <Button
                  variant="danger"
                  disabled={!detail.data.withdrawal.allowed || withdrawReq.isPending}
                  onClick={() => {
                    withdrawReq.reset()
                    setWithdrawalTarget(detail.data!.id)
                  }}
                >
                  Tarik Publikasi
                </Button>
              ) : !detail.data.published && !detail.data.withdrawn && (
                <Button
                  disabled={detail.data.publication?.allowed === false}
                  onClick={() => {
                    publishReq.reset()
                    setPublish(true)
                  }}
                >
                  <Send size={15} /> Terbitkan jadwal
                </Button>
              ))
            }
          >
            <Load query={detail}>
              {(data) => (<>
                {!student && data.withdrawal?.reason && <p className="notice">{data.withdrawal.reason}</p>}
                {!student && !data.published && data.publication && <div className="notice">
                  {!data.withdrawn && data.publication.deadline && <p>Batas penerbitan {new Intl.DateTimeFormat('id-ID', {
                    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Jakarta',
                  }).format(new Date(data.publication.deadline))} WIB</p>}
                  {data.publication.reason && <p>{data.publication.reason}</p>}
                </div>}
                <ScheduleView
                  key={data.id}
                  schedule={data}
                  student={student}
                  onOpenLeave={(a) => {
                    submit.reset()
                    setLeave(a)
                  }}
                />
              </>)}
            </Load>
            {message && success(message)}
          </Panel>
        )}
        {publish && (
          <ReasonDialog
            title="Terbitkan jadwal"
            action="Konfirmasi penerbitan"
            detail="Jadwal versi terbit akan terlihat oleh santri yang mendapat penugasan."
            pending={publishReq.isPending}
            error={publishReq.error}
            close={() => setPublish(false)}
            submit={(reason) =>
              publishReq.mutate(
                { path: `/schedules/${id(chosen)}/publish`, body: { reason } },
                {
                  onSuccess: () => {
                    setPublish(false)
                    setMessage('Jadwal berhasil diterbitkan.')
                  },
                },
              )
            }
          />
        )}
        {withdrawalTarget && (
          <ReasonDialog
            title="Tarik Publikasi"
            action="Ya, tarik publikasi"
            detail="Jadwal ini tidak akan terlihat lagi sebagai jadwal terbit bagi santri. Buat dan terbitkan jadwal pengganti. Draf yang bergantung pada jadwal ini mungkin perlu dibuat ulang. Riwayat versi tetap tersedia."
            destructive
            pending={withdrawReq.isPending}
            error={withdrawReq.error}
            close={() => setWithdrawalTarget(null)}
            submit={(reason) =>
              withdrawReq.mutate(
                { path: `/schedules/${id(withdrawalTarget)}/withdraw`, body: { reason, confirmed: true } },
                {
                  onSuccess: () => {
                    setWithdrawalTarget(null)
                    setMessage('Publikasi berhasil ditarik. Buat dan terbitkan jadwal pengganti.')
                  },
                },
              )
            }
          />
        )}
        {leave && (
          <ReasonDialog
            title="Ajukan izin"
            action="Kirim permohonan"
            detail={`${date(leave.tanggal)} · ${leave.jam.slice(0, 5)} WIB. Pengurus akan meninjau permohonan ini.`}
            pending={submit.isPending}
            error={submit.error}
            close={() => setLeave(null)}
            submit={(reason) =>
              submit.mutate(
                {
                  path: '/leave-requests',
                  body: { schedule_id: chosen, assignment_id: leave.assignment_id, reason },
                },
                {
                  onSuccess: () => {
                    setLeave(null)
                    setMessage('Permohonan izin terkirim.')
                  },
                },
              )
            }
          />
        )}
      </div>
    </>
  )
}
export function Leaves({ student = false }: { student?: boolean }) {
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState('')
  const [action, setAction] = useState('')
  const [window, setWindow] = useState('')
  const list = useRead<Page<LeaveRow>>(queryPath('/leave-requests', { status, offset, limit: 15 }))
  const item = useRead<LeaveRow>(selected ? `/leave-requests/${id(selected)}` : null)
  const roan = useRead<{ roan_leave_windows: { id: string; week: number; semester_id: string }[] }>(
    student ? '/dashboard/student' : null,
  )
  const change = useWrite()
  const [message, setMessage] = useState('')
  const decisions = student
    ? [['cancel', 'Batalkan izin']]
    : [
        ['approve', 'Setujui izin'],
        ['reject', 'Tolak izin'],
        ['authorize-late-handling', 'Otorisasi penanganan terlambat'],
        ['cancel', 'Batalkan izin'],
      ]
  return (
    <>
      <PageTitle
        title={student ? 'Izin Saya' : 'Permohonan Izin'}
        action={
          student ? (
            <Link className="btn btn-primary" to="/santri/jadwal">
              Pilih tugas untuk izin
            </Link>
          ) : undefined
        }
      />
      <div className="stack">
        {student && (
          <Load query={roan}>
            {(data) =>
              data.roan_leave_windows.length > 0 ? (
                <Panel title="Izin Roan sebelum terbit">
                  <div className="row">
                    {data.roan_leave_windows.map((x) => (
                      <Button
                        key={x.id}
                        onClick={() => {
                          change.reset()
                          setWindow(x.id)
                        }}
                      >
                        Ajukan izin Roan · Minggu {x.week}
                      </Button>
                    ))}
                  </div>
                </Panel>
              ) : null
            }
          </Load>
        )}
        <Panel
          title="Daftar permohonan"
          action={
            <select
              className="query-select"
              aria-label="Status izin"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value)
                setOffset(0)
              }}
            >
              <option value="">Semua status</option>
              <option value="MENUNGGU_PERSETUJUAN">Menunggu persetujuan</option>
              <option value="DISETUJUI">Disetujui</option>
              <option value="DITOLAK">Ditolak</option>
            </select>
          }
        >
          <Load query={list}>
            {(data) => (
              <>
                <Table
                  head={['Tanggal piket', 'Jenis', 'Status', '']}
                  rows={data.items.map((x) => [
                    date(x.payload.request.tanggal_piket),
                    x.payload.request.jenis_piket,
                    <Status value={x.state} />,
                    <Button
                      variant="outline"
                      onClick={() => {
                        setSelected(x.id)
                        setMessage('')
                      }}
                    >
                      Lihat izin
                    </Button>,
                  ])}
                />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        </Panel>
        {selected && (
          <Panel title="Detail izin">
            <Load query={item}>
              {(data) => (
                <div className="stack">
                  <div className="row">
                    <Status value={data.state} />
                    {data.payload.terlambat && <Badge tone="warning">Terlambat</Badge>}
                  </div>
                  <div className="detail-list">
                    <div>
                      <b>Santri</b>
                      <span>{data.payload.request.santri_id}</span>
                    </div>
                    <div>
                      <b>Tanggal</b>
                      <span>{date(data.payload.request.tanggal_piket)}</span>
                    </div>
                    <div>
                      <b>Alasan</b>
                      <span>{data.payload.request.alasan}</span>
                    </div>
                  </div>
                  <Table
                    head={['Keputusan', 'Alasan']}
                    rows={data.payload.decisions.map((x) => [<Status value={x.status} />, x.reason])}
                  />
                  <div className="row">
                    {decisions
                      .filter(([key]) =>
                        key === 'cancel'
                          ? ['MENUNGGU_PERSETUJUAN', 'DISETUJUI'].includes(data.state)
                          : key === 'authorize-late-handling'
                            ? data.state === 'DISETUJUI' &&
                              data.payload.terlambat &&
                              !data.payload.tangani_terlambat
                            : data.state === 'MENUNGGU_PERSETUJUAN',
                      )
                      .map(([key, label]) => (
                        <Button
                          key={key}
                          variant={key === 'approve' ? 'primary' : 'outline'}
                          onClick={() => {
                            change.reset()
                            setAction(key)
                          }}
                        >
                          {label}
                        </Button>
                      ))}
                    {!student && data.state === 'DISETUJUI' && (
                      <Link
                        className="btn btn-outline"
                        to={queryPath('/pengurus/revisi', {
                          jadwal: data.schedule_id,
                          posisi: data.payload.request.assignment_id,
                          izin: data.id,
                        })}
                      >
                        Tinjau pengganti
                      </Link>
                    )}
                  </div>
                </div>
              )}
            </Load>
            {message && success(message)}
          </Panel>
        )}
        {action && (
          <ReasonDialog
            title={decisions.find((x) => x[0] === action)?.[1] ?? 'Keputusan izin'}
            action="Simpan keputusan"
            pending={change.isPending}
            error={change.error}
            close={() => setAction('')}
            submit={(reason) =>
              change.mutate(
                { path: `/leave-requests/${id(selected)}/${action}`, body: { reason } },
                {
                  onSuccess: () => {
                    setAction('')
                    setMessage('Keputusan izin tersimpan.')
                  },
                },
              )
            }
          />
        )}
        {window && (
          <ReasonDialog
            title="Izin Roan sebelum terbit"
            action="Ajukan izin"
            pending={change.isPending}
            error={change.error}
            close={() => setWindow('')}
            submit={(reason) =>
              change.mutate(
                { path: '/leave-requests', body: { schedule_id: window, reason } },
                {
                  onSuccess: () => {
                    setWindow('')
                    setMessage('Permohonan izin Roan terkirim.')
                  },
                },
              )
            }
          />
        )}
        {!selected && message && success(message)}
      </div>
    </>
  )
}
function SchedulePicker({
  schedules,
  value,
  change,
  anchors = false,
}: {
  schedules: Schedule[]
  value: string
  change: (value: string) => void
  anchors?: boolean
}) {
  return (
    <Field label={anchors ? 'Jadwal atau jendela izin' : 'Jadwal terbit'}>
      <select value={value} onChange={(e) => change(e.target.value)}>
        <option value="">Pilih jadwal</option>
        {schedules
          .filter((s) => s.published || (anchors && s.anchor))
          .map((s) => (
            <option key={s.id} value={s.id}>
              {s.kind} · {s.semester_id} · Minggu {s.week}
              {s.anchor ? ' · Jendela izin' : ''}
            </option>
          ))}
      </select>
    </Field>
  )
}
export function Repair() {
  const [params] = useSearchParams()
  const [chosen, setChosen] = useState(params.get('jadwal') ?? '')
  const [position, setPosition] = useState(params.get('posisi') ?? '')
  const [leaveId, setLeaveId] = useState(params.get('izin') ?? '')
  const [method, setMethod] = useState<Contract['PreviewInput']['method']>('exact')
  const [scope, setScope] = useState('')
  const [catalog, setCatalog] = useState('')
  const [candidatePath, setCandidatePath] = useState<string | null>(null)
  const [proposalsPath, setProposalsPath] = useState<string | null>(null)
  const [action, setAction] = useState<'apply' | 'cancel' | 'scope' | 'cross' | 'lock' | 'unlock' | null>(
    null,
  )
  const [candidate, setCandidate] = useState('')
  const [message, setMessage] = useState('')
  const list = useRead<Page<Schedule>>('/schedules?limit=100')
  const detail = useRead<ScheduleDetail>(chosen ? `/schedules/${id(chosen)}` : null)
  const candidates = useRead<Contract['CandidateInfo'][]>(candidatePath)
  const cross = useRead<Contract['CrossSlotProposal'][]>(proposalsPath)
  const preview = useWrite<Contract['Preview']>()
  const mutation = useWrite<{ approval_id?: string }>()
  const schedule = list.data?.items.find((s) => s.id === chosen)
  const kind = schedule?.kind === 'ROAN' ? 'roan' : 'regular'
  const selected = detail.data?.snapshot.assignments.find((a) => a.assignment_id === position)
  const [baseRows, setBaseRows] = useState<Assignment[]>([])
  const root = `/rescheduling/${id(chosen)}`
  const result = preview.data
  const changed =
    result?.assignments.filter(
      (a) => baseRows.find((b) => a.assignment_id === b.assignment_id)?.santri_id !== a.santri_id,
    ) ?? []
  const confirm = (reason: string) => {
    if (!action) return
    const path =
      action === 'scope'
        ? `${root}/scope/approve`
        : action === 'cross'
          ? `${root}/cross-slot/approve`
          : action === 'lock' || action === 'unlock'
            ? `/schedules/${id(chosen)}/assignments/${id(position)}/lock`
            : `/rescheduling/previews/${id(result?.preview_id ?? '')}/${action}`
    const body =
      action === 'scope'
        ? { reason, assignment_ids: [position] }
        : action === 'cross'
          ? { reason, leave_id: leaveId, replacement: candidate }
          : action === 'lock' || action === 'unlock'
            ? { reason, locked: action === 'lock' }
            : { reason }
    mutation.mutate(
      { path, body, method: action === 'lock' || action === 'unlock' ? 'PUT' : 'POST' },
      {
        onSuccess: (data) => {
          if (action === 'scope' && data.approval_id) setScope(data.approval_id)
          setAction(null)
          setMessage(
            action === 'apply'
              ? 'Revisi berhasil diterapkan.'
              : action === 'cancel'
                ? 'Pratinjau dibatalkan.'
                : 'Keputusan tersimpan.',
          )
          if (action === 'apply' || action === 'cancel') preview.reset()
        },
      },
    )
  }
  const ask = (value: typeof action) => {
    mutation.reset()
    setAction(value)
  }
  return (
    <>
      <PageTitle
        title="Penjadwalan Ulang"
        detail="Periksa pengganti dan tinjau selisih sebelum menerapkan revisi."
      />
      <div className="stack">
        <Panel title="Jadwal dan posisi">
          <div className="stack">
            <Load query={list}>
              {(data) => (
                <SchedulePicker
                  schedules={data.items}
                  value={chosen}
                  anchors
                  change={(value) => {
                    setChosen(value)
                    setPosition('')
                    setLeaveId('')
                    setCandidatePath(null)
                    setProposalsPath(null)
                    setScope('')
                    setCatalog('')
                    setMessage('')
                    preview.reset()
                  }}
                />
              )}
            </Load>
            {chosen && (
              <Load query={detail}>
                {(data) => (
                  <div className="form-grid">
                    <Field label="Posisi tugas">
                      <select
                        value={position}
                        onChange={(e) => {
                          setPosition(e.target.value)
                          setCandidatePath(null)
                        }}
                      >
                        <option value="">Pilih posisi</option>
                        {data.snapshot.assignments.map((a) => (
                          <option key={a.assignment_id} value={a.assignment_id}>
                            {date(a.tanggal)} · {a.key} · {a.santri_id}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Metode reparasi">
                      <select value={method} onChange={(e) => setMethod(e.target.value as typeof method)}>
                        <option value="exact">Pembandingan eksak</option>
                        <option value="local">Pengganti lokal</option>
                        <option value="ga">Genetic Algorithm</option>
                      </select>
                    </Field>
                    <Field label="ID cakupan (opsional)">
                      <input value={scope} onChange={(e) => setScope(e.target.value)} />
                    </Field>
                    {kind === 'roan' && (
                      <Field label="ID keputusan katalog (opsional)">
                        <input value={catalog} onChange={(e) => setCatalog(e.target.value)} />
                      </Field>
                    )}
                  </div>
                )}
              </Load>
            )}
            <div className="row">
              {kind === 'regular' && (
                <Button
                  variant="outline"
                  disabled={!selected}
                  onClick={() =>
                    setCandidatePath(
                      queryPath(`${root}/candidates`, { assignment_id: position, scope_id: scope }),
                    )
                  }
                >
                  Cari kandidat
                </Button>
              )}
              <Button variant="outline" disabled={!selected} onClick={() => ask('scope')}>
                Setujui cakupan posisi
              </Button>
              <Button variant="outline" disabled={!selected} onClick={() => ask('lock')}>
                Kunci posisi
              </Button>
              <Button variant="outline" disabled={!selected} onClick={() => ask('unlock')}>
                Buka kunci
              </Button>
              <Button
                disabled={!detail.data || preview.isPending}
                onClick={() => {
                  setMessage('')
                  setBaseRows(detail.data?.snapshot.assignments ?? [])
                  preview.mutate({
                    path: `${root}/${kind}/preview`,
                    body: {
                      method,
                      ...(scope ? { scope_id: scope } : {}),
                      ...(catalog ? { catalog_id: catalog } : {}),
                    },
                  })
                }}
              >
                {preview.isPending ? 'Membangun pratinjau…' : 'Buat pratinjau'}
              </Button>
            </div>
            {kind === 'regular' && chosen && (
              <div className="form-grid">
                <Field label="ID izin lintas slot">
                  <input
                    value={leaveId}
                    onChange={(e) => {
                      setLeaveId(e.target.value)
                      setProposalsPath(null)
                    }}
                  />
                </Field>
                <Button
                  variant="outline"
                  disabled={!leaveId.trim()}
                  onClick={() =>
                    setProposalsPath(queryPath(`${root}/cross-slot/proposals`, { leave_id: leaveId }))
                  }
                >
                  Lihat usulan lintas slot
                </Button>
              </div>
            )}
            {preview.isPending && <Pending />}
            {preview.error && <Failure error={preview.error} />}
            {message && success(message)}
          </div>
        </Panel>
        {schedule?.kind === 'ROAN' && detail.data && (
          <CatalogDecision key={chosen} schedule={schedule} onApproved={setCatalog} />
        )}
        {candidatePath && (
          <Panel title="Kandidat pengganti">
            <Load query={candidates}>
              {(rows) => (
                <Table
                  head={['Santri', 'Status', 'Alasan', 'Tugas selesai', 'Frekuensi historis']}
                  rows={rows.map((c) => [
                    c.santri_id,
                    <Status value={c.status} />,
                    c.reasons.join(', ') || '—',
                    c.completed_this_week,
                    c.historical_frequency,
                  ])}
                />
              )}
            </Load>
          </Panel>
        )}
        {proposalsPath && (
          <Panel title="Usulan lintas slot">
            <Load query={cross}>
              {(rows) => (
                <Table
                  head={['Kandidat', 'Posisi', 'Keputusan']}
                  rows={rows.map((c) => [
                    c.santri_pengganti,
                    c.assignment_id,
                    <Button
                      variant="outline"
                      onClick={() => {
                        setCandidate(c.santri_pengganti)
                        ask('cross')
                      }}
                    >
                      Setujui kandidat
                    </Button>,
                  ])}
                />
              )}
            </Load>
          </Panel>
        )}
        {result && (
          <Panel title="Perbandingan revisi" action={<Status value={result.status} />}>
            <div className="stack">
              <p className="muted">
                Versi dasar {result.base_revision}. Jadwal terbit tetap tercatat sampai revisi diterapkan.
              </p>
              {result.disruption && (
                <div className="row">
                  <Badge tone="positive">
                    {number(result.disruption.preservation_rate * 100)}% posisi tetap
                  </Badge>
                  <Badge>{result.disruption.mandatory} perubahan wajib</Badge>
                  <Badge>{result.disruption.avoidable} perubahan tambahan</Badge>
                </div>
              )}
              {changed.length ? (
                <Table
                  head={['Posisi', 'Sebelum', 'Sesudah']}
                  rows={changed.map((a) => [
                    a.key,
                    baseRows.find((b) => a.assignment_id === b.assignment_id)?.santri_id ?? '—',
                    a.santri_id,
                  ])}
                />
              ) : (
                <Empty label="Tidak ada perubahan posisi untuk dibandingkan" />
              )}
              {!!result.unresolved.length && (
                <Table
                  head={['Posisi', 'Masalah']}
                  rows={result.unresolved.map((x) => [x.assignment_id, x.reason])}
                />
              )}
              {!!result.approvals.length && (
                <p className="muted">Keputusan terkait: {result.approvals.join(', ')}</p>
              )}
              <div className="row">
                <Button
                  disabled={!schedule?.published || result.status !== 'LAYAK' || !result.preview_id}
                  onClick={() => ask('apply')}
                >
                  Terapkan revisi
                </Button>
                <Button variant="outline" disabled={!result.preview_id} onClick={() => ask('cancel')}>
                  Batalkan pratinjau
                </Button>
              </div>
            </div>
          </Panel>
        )}
        {action && (
          <ReasonDialog
            title={
              {
                apply: 'Terapkan revisi',
                cancel: 'Batalkan pratinjau',
                scope: 'Setujui cakupan posisi',
                cross: 'Setujui pengganti lintas slot',
                lock: 'Kunci posisi',
                unlock: 'Buka kunci posisi',
              }[action]
            }
            action="Konfirmasi"
            close={() => setAction(null)}
            pending={mutation.isPending}
            error={mutation.error}
            submit={confirm}
          />
        )}
      </div>
    </>
  )
}
function CatalogDecision({
  schedule,
  onApproved,
}: {
  schedule: Schedule
  onApproved: (id: string) => void
}) {
  const [editing, setEditing] = useState(false)
  const weekly = useRead<Weekly>(editing ? weekPath(schedule.semester_id, schedule.week) : null)
  return (
    <Panel
      title="Persetujuan katalog Roan"
      action={
        <Button variant="outline" onClick={() => setEditing(!editing)}>
          {editing ? 'Tutup katalog' : 'Tinjau katalog'}
        </Button>
      }
    >
      {editing ? (
        <Load query={weekly}>
          {(data) => <CatalogForm schedule={schedule} weekly={data} onApproved={onApproved} />}
        </Load>
      ) : (
        <p className="muted">
          Kapasitas atau penggabungan perlu ditinjau pengurus sebelum dipakai pada reparasi.
        </p>
      )}
    </Panel>
  )
}
function CatalogForm({
  schedule,
  weekly,
  onApproved,
}: {
  schedule: Schedule
  weekly: Weekly
  onApproved: (id: string) => void
}) {
  const [tasks, setTasks] = useState<Contract['TaskInput'][]>(() =>
    (weekly.tasks ?? []).map((x) => ({
      task_id: x.tugas_id,
      capacity: x.kapasitas_aktual,
      status: x.status_tugas,
      weight: x.bobot_beban_aktual,
      reason: x.persetujuan_pengurus,
    })),
  )
  const [merges, setMerges] = useState(weekly.merges ?? [])
  const [confirm, setConfirm] = useState(false)
  const approve = useWrite<Contract['CatalogApproval']>()
  const capacity = tasks.filter((x) => x.status === 'AKTIF').reduce((acc, x) => acc + x.capacity, 0)
  return (
    <div className="stack">
      <p className="muted">
        Kapasitas aktif yang diusulkan {capacity}. Kelayakan roster diperiksa lagi ketika pratinjau atau
        optimasi dibuat.
      </p>
      <div className="scroll-limit">
        <Table
          head={['Tugas', 'Status', 'Kapasitas', 'Alasan']}
          rows={tasks.map((task, i) => {
            const patch = (value: Partial<Contract['TaskInput']>) =>
              setTasks((rows) => rows.map((row, j) => (i === j ? { ...row, ...value } : row)))
            return [
              task.task_id,
              <select
                aria-label={`Status ${task.task_id}`}
                value={task.status}
                onChange={(e) => patch({ status: e.target.value as typeof task.status })}
              >
                {['AKTIF', 'NONAKTIF', 'DIGABUNG'].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>,
              <input
                aria-label={`Kapasitas ${task.task_id}`}
                type="number"
                min={0}
                max={200}
                value={task.capacity}
                onChange={(e) => patch({ capacity: e.target.valueAsNumber })}
              />,
              <input
                aria-label={`Alasan ${task.task_id}`}
                value={task.reason}
                maxLength={500}
                onChange={(e) => patch({ reason: e.target.value })}
              />,
            ]
          })}
        />
      </div>
      {merges.map((row, i) => (
        <div className="form-grid" key={i}>
          {(['source', 'target', 'reason'] as const).map((k) => (
            <Field key={k} label={{ source: 'Sumber', target: 'Tujuan', reason: 'Alasan penggabungan' }[k]}>
              <input
                value={row[k]}
                onChange={(e) =>
                  setMerges((before) => before.map((x, j) => (i === j ? { ...x, [k]: e.target.value } : x)))
                }
              />
            </Field>
          ))}
          <Button variant="plain" onClick={() => setMerges((before) => before.filter((_, j) => j !== i))}>
            Hapus penggabungan
          </Button>
        </div>
      ))}
      <div className="row">
        <Button
          variant="outline"
          onClick={() => setMerges((before) => [...before, { source: '', target: '', reason: '' }])}
        >
          Tambah penggabungan
        </Button>
        <Button
          disabled={
            !tasks.length ||
            tasks.some(
              (x) =>
                !Number.isInteger(x.capacity) || x.capacity < 0 || x.capacity > 200 || !x.reason.trim(),
            ) ||
            merges.some((x) => !x.source.trim() || !x.target.trim() || !x.reason.trim())
          }
          onClick={() => {
            approve.reset()
            setConfirm(true)
          }}
        >
          Setujui katalog
        </Button>
      </div>
      {approve.data && (
        <div className="row">
          {success('Keputusan katalog tersimpan.')}
          <Link
            className="btn btn-outline"
            to={queryPath('/pengurus/roan', { katalog: approve.data.decision_id })}
          >
            Gunakan pada optimasi Roan
          </Link>
        </div>
      )}
      {confirm && (
        <ReasonDialog
          title="Setujui katalog Roan"
          action="Simpan keputusan"
          pending={approve.isPending}
          error={approve.error}
          close={() => setConfirm(false)}
          submit={(reason) =>
            approve.mutate(
              { path: `/rescheduling/${id(schedule.id)}/catalog/approve`, body: { tasks, merges, reason } },
              {
                onSuccess: (value) => {
                  onApproved(value.decision_id)
                  setConfirm(false)
                },
              },
            )
          }
        />
      )}
    </div>
  )
}
type EventRow = {
  schedule_id: string | null
  terminal: boolean
  payload: {
    assignment_id: string
    santri_terjadwal: string
    santri_revisi?: string
    santri_pelaksana: string
    status_pelaksanaan: string
    bobot_beban_aktual: number
    tanggal: string
    jenis_piket: string
  }
}
const actualStatuses: Contract['ExecutionInput']['status'][] = [
  'SELESAI',
  'DIGANTIKAN',
  'IZIN',
  'TIDAK_HADIR_TANPA_IZIN',
  'MENUNGGU_KONFIRMASI',
]
export function Execution() {
  const [chosen, setChosen] = useState('')
  const [position, setPosition] = useState('')
  const [status, setStatus] = useState<Contract['ExecutionInput']['status']>('SELESAI')
  const [actual, setActual] = useState('')
  const [originalMissed, setOriginalMissed] = useState(false)
  const [message, setMessage] = useState('')
  const [offset, setOffset] = useState(0)
  const list = useRead<Page<Schedule>>('/schedules?limit=100')
  const detail = useRead<ScheduleDetail>(chosen ? `/schedules/${id(chosen)}` : null)
  const records = useRead<Page<EventRow>>(queryPath('/executions', { limit: 30, offset }))
  const current = detail.data?.snapshot.assignments.find((x) => x.assignment_id === position)
  const prior = records.data?.items.find(
    (x) => x.schedule_id === chosen && x.payload.assignment_id === position,
  )
  const write = useWrite()
  const workerRequired = status === 'SELESAI' || status === 'DIGANTIKAN'
  const future =
    current && new Date(`${current.tanggal}T${current.jam.slice(0, 5)}:00+07:00`).getTime() > Date.now()
  function confirm(e: FormEvent) {
    e.preventDefault()
    if (future || !position || !chosen || (workerRequired && !actual.trim())) return
    const body: Contract['ExecutionInput'] = {
      status,
      actual_worker: workerRequired ? actual.trim() : null,
      original_missed: status === 'DIGANTIKAN' && originalMissed,
    }
    write.mutate(
      { path: `/schedules/${id(chosen)}/executions/${id(position)}/confirm`, body },
      { onSuccess: () => setMessage('Konfirmasi pelaksanaan tersimpan.') },
    )
  }
  return (
    <>
      <PageTitle
        title="Konfirmasi Piket"
        detail="Catat pelaksanaan dan pelaksana aktual setelah tugas berlangsung."
      />
      <div className="stack">
        <Panel title="Konfirmasi pelaksanaan">
          <form className="stack" onSubmit={confirm}>
            <Load query={list}>
              {(data) => (
                <SchedulePicker
                  schedules={data.items}
                  value={chosen}
                  change={(value) => {
                    setChosen(value)
                    setPosition('')
                    setActual('')
                    setMessage('')
                    write.reset()
                  }}
                />
              )}
            </Load>
            {chosen && (
              <Load query={detail}>
                {(data) => (
                  <Field label="Posisi pelaksanaan">
                    <select
                      value={position}
                      onChange={(e) => {
                        setPosition(e.target.value)
                        setActual(
                          data.snapshot.assignments.find((x) => x.assignment_id === e.target.value)
                            ?.santri_id ?? '',
                        )
                        setMessage('')
                        write.reset()
                      }}
                    >
                      <option value="">Pilih posisi</option>
                      {data.snapshot.assignments.map((a) => (
                        <option key={a.assignment_id} value={a.assignment_id}>
                          {date(a.tanggal)} · {a.key} · {a.santri_id}
                        </option>
                      ))}
                    </select>
                  </Field>
                )}
              </Load>
            )}
            {current && (
              <>
                <small>
                  {date(current.tanggal)} · {current.jam.slice(0, 5)} WIB · Terjadwal {current.santri_id}
                </small>
                {prior && (
                  <p className="muted">
                    Catatan terakhir <Status value={prior.payload.status_pelaksanaan} />
                  </p>
                )}
                {future && <p className="notice">Jadwal ini belum dimulai.</p>}
                <div className="form-grid">
                  <Field label="Status pelaksanaan">
                    <select value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
                      {actualStatuses.map((s) => (
                        <option key={s} value={s}>
                          {s.replaceAll('_', ' ').toLowerCase()}
                        </option>
                      ))}
                    </select>
                  </Field>
                  {workerRequired && (
                    <Field label="ID pelaksana aktual">
                      <input required value={actual} onChange={(e) => setActual(e.target.value)} />
                    </Field>
                  )}
                </div>
                {status === 'DIGANTIKAN' && (
                  <label className="row">
                    <input
                      type="checkbox"
                      checked={originalMissed}
                      onChange={(e) => setOriginalMissed(e.target.checked)}
                    />{' '}
                    Petugas awal tidak menjalankan tugas
                  </label>
                )}
                <div>
                  <Button type="submit" disabled={!!future || write.isPending || !!prior?.terminal}>
                    Simpan konfirmasi
                  </Button>
                </div>
              </>
            )}
            {write.error && <Failure error={write.error} />}
            {message && success(message)}
          </form>
        </Panel>
        <Panel title="Riwayat pelaksanaan">
          <Load query={records}>
            {(data) => (
              <>
                <Table
                  head={['Tanggal', 'Jenis', 'Terjadwal', 'Aktual', 'Status', 'Beban']}
                  rows={data.items.map(({ payload: x }) => [
                    date(x.tanggal),
                    x.jenis_piket,
                    x.santri_terjadwal,
                    x.santri_pelaksana || '—',
                    <Status value={x.status_pelaksanaan} />,
                    number(x.bobot_beban_aktual),
                  ])}
                />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        </Panel>
      </div>
    </>
  )
}
