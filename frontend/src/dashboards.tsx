import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  CheckCheck,
  ClipboardList,
  GraduationCap,
  Repeat2,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useRead, queryPath, id, type Page } from './api/client'
import type {
  Commitment,
  Generation,
  ResearchArtifact,
  ResearchIndex,
  Run,
  Schedule,
  Semester,
  Student as StudentRecord,
} from './api/types'
import { usePeriod } from './app'
import { useAuth } from './auth'
import {
  Badge,
  Button,
  Empty,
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

type ReadyDashboard = {
  semester: Semester | null
  week: number | null
  active_students: number
  regular_demand: number
  published_assignment_count: number
  completion_rate: number | null
  pending_leaves: number
  roan_participants: number
  revision_count: number
  published: (Pick<Schedule, 'id' | 'kind'> & { version: number; assignments: number })[]
  commitment_distribution: { slot_id: string; approved: number }[]
  unresolved: { reason: string }[]
  convergence: Generation[]
  latest_run: Run | null
}
type Workload = { semester_id: string; workload: number; regular_frequency: number }
type History = {
  recorded_at: string
  historical_import: boolean
  payload: {
    assignment_id: string
    tanggal: string
    jenis_piket: string
    kategori_pekerjaan: string
    credited_workload: number
    actual_worker: boolean
    status: string
    originally_scheduled: boolean
    semester_id: string
  }
}
type Notification = {
  id: string
  state: string
  submitted_at: string
  decisions: { reason: string; status: string }[]
}
type Duty = {
  schedule_id: string
  kind: string
  assignment_id: string
  work_date: string
  work_time: string
  version: number
}
type PersonalDashboard = {
  profile: StudentRecord
  commitment: Commitment | null
  upcoming: Duty[]
  roan_leave_windows: { id: string; semester_id: string; week: number }[]
  leaves: { id: string; state: string }[]
  history: History[]
  workload: Workload[]
  changes: { assignment_id: string; version: number; schedule_id: string }[]
}

export function Metric({
  label,
  value,
  detail,
  icon,
  tone = '',
}: {
  label: string
  value: ReactNode
  detail: string
  icon: ReactNode
  tone?: string
}) {
  return (
    <Panel className="metric">
      <div className="row between">
        <span className="metric-label">{label}</span>
        <span className={`metric-icon ${tone}`}>{icon}</span>
      </div>
      <strong className="metric-value">{value}</strong>
      <small>{detail}</small>
    </Panel>
  )
}
export function Convergence({ data }: { data: Generation[] }) {
  if (!data.length)
    return (
      <Empty
        label="Belum ada riwayat konvergensi"
        detail="Riwayat tampil setelah optimasi berhasil disimpan."
      />
    )
  return (
    <>
      <div className="chart" aria-label="Grafik konvergensi penalti">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 12, left: 0, right: 15, bottom: 5 }}>
            <CartesianGrid vertical={false} stroke="#e6ebe2" strokeDasharray="4 4" />
            <XAxis
              dataKey="generation"
              tickLine={false}
              tick={{ fontSize: 10, fill: '#597068' }}
              axisLine={false}
            />
            <YAxis
              domain={['auto', 'auto']}
              width={50}
              tickLine={false}
              axisLine={false}
              tick={{ fontSize: 10, fill: '#597068' }}
              tickFormatter={(v) => number(v)}
            />
            <Tooltip labelFormatter={(v) => `Generasi ${v}`} formatter={(v) => number(Number(v))} />
            <Line
              dataKey="best_so_far"
              name="Terbaik"
              stroke="#478368"
              strokeWidth={2.2}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="average_feasible"
              name="Rata-rata layak"
              stroke="#a18550"
              strokeWidth={1.7}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="legend">
        <span>
          <i />
          Terbaik
        </span>
        <span>
          <i className="avg" />
          Rata-rata layak
        </span>
        <span>Generasi</span>
      </div>
    </>
  )
}
function Action({
  to,
  title,
  detail,
  icon,
}: {
  to: string
  title: string
  detail: string
  icon: ReactNode
}) {
  return (
    <Link to={to} className="action-link">
      <span className="metric-icon">{icon}</span>
      <span>
        <b>{title}</b>
        <small>{detail}</small>
      </span>
      <ArrowUpRight size={15} />
    </Link>
  )
}
export function AdminDashboard() {
  const { selectedWeek, dashboardSemester } = usePeriod()
  const query = useRead<ReadyDashboard>(queryPath('/dashboard/admin', { semester_id: dashboardSemester, week: selectedWeek || undefined }))
  return (
    <div className="stack">
      <div className="hero">
        <div className="motif" aria-hidden="true" />
        <div>
          <h1>Ringkasan Operasional</h1>
          <p>Pantau jadwal, komitmen, dan pelaksanaan piket mingguan.</p>
        </div>
        <Link className="btn" to="/pengurus/reguler">
          <CalendarDays size={15} /> Buka jadwal reguler <ArrowRight size={14} />
        </Link>
      </div>
      <Load query={query}>
        {(data) =>
          !data.week ? (
            <Empty
              label="Belum ada minggu operasional"
              detail="Siapkan semester dan input mingguan untuk melanjutkan."
            />
          ) : (
            <>
              <div className="metric-grid">
                <Metric
                  label="Santri aktif"
                  value={number(data.active_students)}
                  detail={data.semester?.id ?? 'Semester aktif'}
                  icon={<Users size={16} />}
                />
                <Metric
                  label="Posisi reguler"
                  value={number(data.regular_demand)}
                  detail={`Kebutuhan minggu ${data.week}`}
                  icon={<CalendarDays size={16} />}
                  tone="blue"
                />
                <Metric
                  label="Peserta Roan"
                  value={number(data.roan_participants)}
                  detail="Peserta tersedia"
                  icon={<CheckCheck size={16} />}
                  tone="lilac"
                />
                <Metric
                  label="Izin menunggu"
                  value={number(data.pending_leaves)}
                  detail="Memerlukan keputusan"
                  icon={<ClipboardList size={16} />}
                  tone="sand"
                />
              </div>
              <div className="grid-analytic">
                <Panel
                  title="Konvergensi optimasi"
                  action={data.latest_run && <Status value={data.latest_run.status} />}
                >
                  {data.latest_run && (
                    <p className="subtle">
                      Hasil terakhir · {data.latest_run.kind === 'ROAN' ? 'Roan Akbar' : 'Piket Reguler'}
                    </p>
                  )}
                  <Convergence data={data.convergence ?? []} />
                </Panel>
                <Panel title="Aksi cepat">
                  <div className="action-list">
                    <Action
                      to="/pengurus/input"
                      title="Tinjau input mingguan"
                      detail="Kehadiran, kebutuhan, dan kapasitas"
                      icon={<ClipboardList size={15} />}
                    />
                    <Action
                      to="/pengurus/izin"
                      title="Periksa permohonan izin"
                      detail={`${number(data.pending_leaves)} menunggu keputusan`}
                      icon={<CalendarDays size={15} />}
                    />
                    <Action
                      to="/pengurus/revisi"
                      title="Penjadwalan ulang"
                      detail={`${number(data.revision_count)} revisi terbit`}
                      icon={<Repeat2 size={15} />}
                    />
                    <Action
                      to="/pengurus/riset"
                      title="Riset akademik"
                      detail="Arsip eksperimen Phase 4 dan 5"
                      icon={<GraduationCap size={15} />}
                    />
                  </div>
                </Panel>
              </div>
              <div className="grid2">
                <Panel
                  title="Jadwal terbit"
                  action={<Badge tone="positive">{number(data.published_assignment_count)} posisi</Badge>}
                >
                  <Table
                    head={['Jenis', 'Versi', 'Posisi']}
                    rows={data.published.map((x) => [x.kind, number(x.version), number(x.assignments)])}
                  />
                  {data.completion_rate !== null && (
                    <p className="muted subtle">Konfirmasi selesai {number(data.completion_rate * 100)}%</p>
                  )}
                  {!!data.unresolved.length && (
                    <small>{data.unresolved.length} usulan masih perlu ditinjau.</small>
                  )}
                </Panel>
                <Panel title="Distribusi komitmen">
                  <div className="scroll-limit">
                    <Table
                      head={['Slot', 'Disetujui']}
                      rows={data.commitment_distribution.map((x) => [x.slot_id, number(x.approved)])}
                    />
                  </div>
                </Panel>
              </div>
              <Panel title="Urutan kerja">
                <ol className="workflow-strip">
                  {[
                    'Optimasi Reguler',
                    'Terbitkan Reguler',
                    'Konfirmasi aktual',
                    'Perbarui beban',
                    'Optimasi Roan',
                    'Terbitkan Roan',
                    'Evaluasi',
                  ].map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>
              </Panel>
            </>
          )
        }
      </Load>
    </div>
  )
}
export function StudentDashboard() {
  const { profile } = useAuth()
  const query = useRead<PersonalDashboard>('/dashboard/student')
  return (
    <div className="stack">
      <div className="hero">
        <div className="motif" aria-hidden="true" />
        <div>
          <h1>Halo, {profile?.student_id}</h1>
          <p>Lihat jadwal dan aktivitas piketmu di sini.</p>
        </div>
        <Link className="btn" to="/santri/jadwal">
          Lihat jadwal <ArrowRight size={15} />
        </Link>
      </div>
      <Load query={query}>
        {(data) => (
          <>
            <Panel title="Piket berikutnya">
              {data.upcoming.length ? (
                <Table
                  head={['Tugas', 'Tanggal · WIB', 'Jadwal']}
                  rows={data.upcoming.slice(0, 4).map((x) => [
                    x.kind,
                    `${date(x.work_date)} · ${x.work_time.slice(0, 5)}`,
                    <Link className="btn btn-outline" to={`/santri/jadwal?jadwal=${x.schedule_id}`}>
                      Lihat tugas
                    </Link>,
                  ])}
                />
              ) : (
                <Empty
                  label="Belum ada tugas mendatang"
                  detail="Tugas tampil setelah pengurus menerbitkan jadwalmu."
                />
              )}
            </Panel>
            <div className="grid2">
              <Panel title="Komitmen saya">
                {data.commitment ? (
                  <p>
                    {data.commitment.slot_id} <Status value={data.commitment.status} />
                  </p>
                ) : (
                  <Empty label="Belum ada komitmen aktif" />
                )}
                <Link className="btn btn-outline" to="/santri/komitmen">
                  Lihat komitmen
                </Link>
              </Panel>
              <Panel title="Aktivitas saya">
                <div className="action-list">
                  <Action
                    to="/santri/izin"
                    title="Permohonan izin"
                    detail={`${data.leaves.length} permohonan tercatat`}
                    icon={<ClipboardList size={16} />}
                  />
                  <Action
                    to="/santri/riwayat"
                    title="Riwayat piket"
                    detail="Tugas dan pelaksanaan aktual"
                    icon={<CheckCheck size={16} />}
                  />
                  <Action
                    to="/santri/notifikasi"
                    title="Notifikasi"
                    detail="Keputusan izin dan perubahan jadwal"
                    icon={<CalendarDays size={16} />}
                  />
                </div>
              </Panel>
            </div>
          </>
        )}
      </Load>
    </div>
  )
}
export function Personal({ mode }: { mode: 'riwayat' | 'beban' | 'notifikasi' | 'profil' }) {
  const [offset, setOffset] = useState(0)
  const title = {
    riwayat: 'Riwayat Piket',
    beban: 'Statistik Beban',
    notifikasi: 'Notifikasi',
    profil: 'Profil Saya',
  }[mode]
  const profile = useRead<PersonalDashboard>(
    mode === 'profil' || mode === 'notifikasi' ? '/dashboard/student' : null,
  )
  const history = useRead<Page<History>>(
    mode === 'riwayat' ? queryPath('/students/me/history', { limit: 15, offset }) : null,
  )
  const load = useRead<{ semesters: Workload[]; workload: number; regular_frequency: number }>(
    mode === 'beban' ? '/students/me/workload' : null,
  )
  const notifications = useRead<Page<Notification>>(
    mode === 'notifikasi' ? queryPath('/students/me/notifications', { limit: 15, offset }) : null,
  )
  return (
    <>
      <PageTitle title={title} />
      <Panel>
        {mode === 'profil' && (
          <Load query={profile}>
            {(data) => (
              <div className="detail-list">
                <div>
                  <b>ID Santri</b>
                  <span>{data.profile.id}</span>
                </div>
                <div>
                  <b>Kompleks</b>
                  <span>{data.profile.complex_id}</span>
                </div>
              </div>
            )}
          </Load>
        )}
        {mode === 'riwayat' && (
          <Load query={history}>
            {(data) => (
              <>
                <Table
                  head={['Tanggal', 'Piket', 'Status', 'Beban aktual']}
                  rows={data.items.map(({ payload: x }) => [
                    date(x.tanggal),
                    x.jenis_piket,
                    <Status value={x.status} />,
                    number(x.credited_workload),
                  ])}
                />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        )}
        {mode === 'beban' && (
          <Load query={load}>
            {(data) => (
              <>
                <p className="muted">Beban mencatat kerja aktual yang sudah dikonfirmasi.</p>
                <Table
                  head={['Semester', 'Beban aktual', 'Frekuensi reguler']}
                  rows={data.semesters.map((x) => [
                    x.semester_id,
                    number(x.workload),
                    number(x.regular_frequency),
                  ])}
                />
              </>
            )}
          </Load>
        )}
        {mode === 'notifikasi' && (
          <>
            <Load query={notifications}>
              {(data) => (
                <>
                  <Table
                    head={['Diajukan', 'Status izin', 'Keputusan terbaru']}
                    rows={data.items.map((x) => [
                      date(x.submitted_at),
                      <Status value={x.state} />,
                      x.decisions?.at(-1)?.reason ?? '—',
                    ])}
                  />
                  <Pagination page={data} change={setOffset} />
                </>
              )}
            </Load>
            <Load query={profile}>
              {(data) => (
                <Panel title="Perubahan jadwal">
                  <Table
                    head={['Posisi', 'Versi']}
                    rows={data.changes.map((x) => [x.assignment_id, number(x.version)])}
                  />
                </Panel>
              )}
            </Load>
          </>
        )}
      </Panel>
    </>
  )
}
export function Analytics() {
  const { semester, week } = usePeriod()
  const [run, setRun] = useState('')
  const [offset, setOffset] = useState(0)
  const history = useRead<Page<Run>>(
    queryPath('/analytics/optimization', { semester_id: semester, limit: 15, offset }),
  )
  const selected = run || history.data?.items[0]?.id
  const detail = useRead<Run>(selected ? `/optimization/runs/${id(selected)}` : null)
  const convergence = useRead<Generation[]>(
    selected ? `/optimization/runs/${id(selected)}/convergence` : null,
  )
  const fairness = useRead<{
    workload_variance: number
    regular_frequency_variance: number
    students: { student_id: string; workload: number }[]
  }>(semester && week ? queryPath('/analytics/fairness', { semester_id: semester, week }) : null)
  const preserve = useRead<
    Page<{
      kind: string
      week: number
      version: number
      disruption?: { preservation_rate: number; changed: number }
    }>
  >(queryPath('/analytics/schedule-preservation', { semester_id: semester, limit: 20 }))
  return (
    <>
      <PageTitle title="Analitik Optimasi" detail="Tinjau percobaan, pemerataan, dan stabilitas jadwal." />
      <div className="stack">
        <Panel title="Riwayat optimasi">
          <Load query={history}>
            {(data) => (
              <>
                <Table
                  head={['Jenis', 'Minggu', 'Status', 'Penalti', 'Waktu', '']}
                  rows={data.items.map((x) => [
                    x.kind,
                    x.week,
                    <Status value={x.status} />,
                    number(x.metrics?.fitness),
                    x.runtime_seconds == null ? '—' : `${number(x.runtime_seconds)} dtk`,
                    <Button variant="outline" onClick={() => setRun(x.id)}>
                      Lihat hasil
                    </Button>,
                  ])}
                />
                <Pagination page={data} change={setOffset} />
              </>
            )}
          </Load>
        </Panel>
        {selected && (
          <div className="grid-analytic">
            <Panel title="Konvergensi">
              <p className="muted subtle">
                Penalti lebih kecil menunjukkan solusi yang lebih baik dalam objektif yang sama.
              </p>
              <Load query={convergence}>{(data) => <Convergence data={data} />}</Load>
            </Panel>
            <Panel title="Komponen objektif">
              <Load query={detail}>
                {(data) => (
                  <div className="stack">
                    {data.config && (
                      <p className="muted subtle">
                        Seed {data.config.ga.random_seed} · {data.config.ga.generations} generasi ·{' '}
                        {data.config.source}
                      </p>
                    )}
                    <Table
                      head={['Komponen', 'Normalisasi', 'Mentah']}
                      rows={Object.entries(data.metrics?.normalized ?? {}).map(([k, v]) => [
                        objectiveName[k] ?? k,
                        number(v),
                        number(data.metrics?.raw?.[k]),
                      ])}
                    />
                    {typeof data.diagnostics?.reason === 'string' && (
                      <p className="notice">{data.diagnostics.reason}</p>
                    )}
                  </div>
                )}
              </Load>
            </Panel>
          </div>
        )}
        <div className="grid2">
          {semester && week > 0 ? (
            <Panel title="Pemerataan beban">
              <Load query={fairness}>
                {(data) => (
                  <>
                    <div className="chart">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={data.students}>
                          <XAxis dataKey="student_id" hide />
                          <YAxis />
                          <Tooltip />
                          <Bar
                            dataKey="workload"
                            name="Beban aktual"
                            fill="#587f69"
                            isAnimationActive={false}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                    <small>
                      Varians beban {number(data.workload_variance)} · Varians frekuensi{' '}
                      {number(data.regular_frequency_variance)}
                    </small>
                  </>
                )}
              </Load>
            </Panel>
          ) : null}
          <Panel title="Preservasi jadwal">
            <Load query={preserve}>
              {(data) => (
                <Table
                  head={['Jenis', 'Minggu', 'Versi', 'Posisi tetap']}
                  rows={data.items.map((x) => [
                    x.kind,
                    x.week,
                    x.version,
                    x.disruption ? number(x.disruption.preservation_rate * 100) + '%' : '—',
                  ])}
                />
              )}
            </Load>
          </Panel>
        </div>
      </div>
    </>
  )
}

const objectiveName: Record<string, string> = {
  F: 'F · Pemerataan frekuensi',
  G: 'G · Pengulangan Reguler',
  E: 'E · Kelebihan penugasan',
  B: 'B · Pemerataan beban',
  R: 'R · Pengulangan tugas',
  C: 'C · Preferensi kompleks',
  K: 'K · Prioritas Ndalem',
  D: 'D · Disrupsi jadwal',
}
const researchLabels: Record<string, string> = {
  phase4_summary: 'Ringkasan eksperimen Phase 4',
  phase5_summary: 'Ringkasan reparasi Phase 5',
  phase4_held_out: 'Evaluasi held-out',
  phase4_baseline: 'Pembanding dasar',
  phase4_operators: 'Perbandingan operator',
  phase4_tuning: 'Tuning parameter',
  phase4_ablation: 'Ablasi integrasi',
  phase4_multiweek: 'Pemerataan lintas minggu',
  phase5_regular: 'Reparasi Reguler',
  phase5_roan: 'Reparasi Roan',
  phase4_test: 'Laporan pengujian Phase 4',
  phase5_test: 'Laporan pengujian Phase 5',
}
function ResearchChart({ data, artifact }: { data: Record<string, string>[]; artifact: string }) {
  const [module, setModule] = useState('roan')
  const heldOut = artifact === 'phase4_held_out' || artifact === 'phase4_baseline'
  const repair = artifact === 'phase5_regular' || artifact === 'phase5_roan'
  if (!heldOut && !repair) return null
  const metric = heldOut ? 'median' : 'preservation_rate_median'
  const values = data
    .filter((row) => !heldOut || row.module === module)
    .filter((row) => row[metric]?.trim() && Number.isFinite(Number(row[metric])))
    .map((row) => ({
      method: repair ? `${row.scenario} · ${row.method}` : row.method,
      value: Number(row[metric]) * (repair ? 100 : 1),
    }))
  if (!values.length) return null
  const label = heldOut ? 'Median fitness' : 'Median posisi tetap (%)'
  return (
    <div className="stack">
      {heldOut && (
        <Field label="Modul pembanding">
          <select value={module} onChange={(e) => setModule(e.target.value)}>
            <option value="regular">Reguler</option>
            <option value="roan">Roan</option>
          </select>
        </Field>
      )}
      <div className="chart" aria-label={label}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={values} margin={{ bottom: 15, left: 5, right: 6, top: 10 }}>
            <CartesianGrid vertical={false} stroke="#e6ebe2" />
            <XAxis dataKey="method" interval={0} tick={{ fontSize: 9 }} />
            <YAxis width={44} />
            <Tooltip formatter={(value) => number(Number(value))} />
            <Bar dataKey="value" name={label} fill="#568068" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <small>
        {heldOut
          ? 'Perbandingan dalam modul yang sama. Skor yang lebih kecil lebih baik.'
          : 'Arsip reparasi sintetis, dipisahkan berdasarkan skenario dan metode.'}
      </small>
    </div>
  )
}
export function Research() {
  const index = useRead<ResearchIndex>('/research')
  const [selected, setSelected] = useState('')
  const [offset, setOffset] = useState(0)
  const active =
    selected || index.data?.items.find((x) => x.id === 'phase4_summary')?.id || index.data?.items[0]?.id
  const artifact = useRead<ResearchArtifact>(
    active ? queryPath(`/research/${id(active)}`, { offset, limit: 12 }) : null,
  )
  return (
    <>
      <PageTitle
        title="Riset Akademik"
        detail="Arsip eksperimen PiketOpt untuk penelitian dan evaluasi."
        action={<Badge>Data sintetis</Badge>}
      />
      <div className="stack">
        <Panel title="Tentang penelitian">
          <p className="muted">
            PiketOpt mengevaluasi kualitas alokasi piket, pemerataan beban, dan seberapa banyak jadwal
            terbit dapat dipertahankan saat terjadi izin. Hasil bergantung pada skenario, batasan, dan
            ukuran masalah yang dicatat. Solusi eksak tetap pembanding dalam masalah yang memenuhi asumsi
            metode tersebut.
          </p>
        </Panel>
        <Panel title="Arsip Phase 4 dan Phase 5">
          <Load query={index}>
            {(data) => (
              <Field label="Artefak penelitian">
                <select
                  value={active ?? ''}
                  onChange={(e) => {
                    setSelected(e.target.value)
                    setOffset(0)
                  }}
                >
                  {data.items.map((x) => (
                    <option key={x.id} value={x.id}>
                      {researchLabels[x.id] ?? x.id.replaceAll('_', ' ')}
                    </option>
                  ))}
                </select>
              </Field>
            )}
          </Load>
        </Panel>
        {active && (
          <Panel title={researchLabels[active] ?? active.replaceAll('_', ' ')}>
            <Load query={artifact}>
              {(data) => {
                const headers = Object.keys(data.items?.[0] ?? {})
                return (
                  <div className="stack">
                    <p className="muted subtle">
                      {data.scenario} {data.runtime_context}
                    </p>
                    {data.content !== undefined ? (
                      <article className="research-text">
                        <Markdown remarkPlugins={[remarkGfm]} skipHtml>
                          {data.content}
                        </Markdown>
                      </article>
                    ) : (
                      <>
                        <ResearchChart data={data.items ?? []} artifact={active} />
                        <Table
                          head={headers}
                          rows={(data.items ?? []).map((row) => headers.map((k) => row[k]))}
                        />
                        <Pagination
                          page={{
                            items: data.items ?? [],
                            limit: 12,
                            offset,
                            next_offset: data.next_offset ?? null,
                          }}
                          change={setOffset}
                        />
                      </>
                    )}
                  </div>
                )
              }}
            </Load>
          </Panel>
        )}
      </div>
    </>
  )
}
