import { createContext, useContext, useEffect, useState } from 'react'
import { NavLink, Link, Navigate, Route, Routes, Outlet, useLocation } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import {
  Activity,
  BookOpen,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronRight,
  ClipboardCheck,
  ClipboardList,
  Database,
  Eye,
  EyeOff,
  GraduationCap,
  House,
  LayoutDashboard,
  LogOut,
  Menu,
  Repeat2,
  ShieldCheck,
  Users,
  Bell,
  UserRound,
} from 'lucide-react'
import { useAuth } from './auth'
import { id, queryPath, useRead } from './api/client'
import type { Semester, WeekOptions } from './api/types'
import { Button, Failure, Field, Pending, Empty } from './ui'
import { AdminDashboard, StudentDashboard, Analytics, Research, Personal } from './dashboards'
import { Schedules, Leaves, Repair, Execution } from './operations'
import { Commitments, Master, WeeklyInputs } from './management'

const adminLinks = [
  { label: 'RINGKASAN', items: [['Dasbor', '', LayoutDashboard]] },
  {
    label: 'PENJADWALAN',
    items: [
      ['Piket Reguler', 'reguler', CalendarDays],
      ['Roan Akbar', 'roan', Users],
      ['Permohonan Izin', 'izin', ClipboardList],
      ['Penjadwalan Ulang', 'revisi', Repeat2],
      ['Konfirmasi Piket', 'pelaksanaan', ClipboardCheck],
    ],
  },
  {
    label: 'PENGELOLAAN',
    items: [
      ['Data Induk', 'data', Database],
      ['Komitmen Semester', 'komitmen', ShieldCheck],
      ['Input Mingguan', 'input', ClipboardList],
    ],
  },
  {
    label: 'EVALUASI',
    items: [
      ['Analitik Optimasi', 'analitik', ChartNoAxesCombined],
      ['Riset Akademik', 'riset', BookOpen],
    ],
  },
] as const
const studentLinks = [
  {
    label: 'SANTRI',
    items: [
      ['Beranda', '', House],
      ['Jadwal', 'jadwal', CalendarDays],
      ['Izin', 'izin', ClipboardList],
      ['Profil', 'profil', UserRound],
    ],
  },
  {
    label: 'AKTIVITAS',
    items: [
      ['Komitmen Saya', 'komitmen', ShieldCheck],
      ['Riwayat Piket', 'riwayat', ClipboardCheck],
      ['Statistik Beban', 'beban', Activity],
      ['Notifikasi', 'notifikasi', Bell],
    ],
  },
] as const
const context = createContext<{ semester: string; week: number; selectedWeek: number | null; dashboardSemester?: string; weeks?: WeekOptions }>({
  semester: '',
  week: 0,
  selectedWeek: null,
})
export const usePeriod = () => useContext(context)
function Brand() {
  return (
    <div className="brand">
      <img src={`${import.meta.env.BASE_URL}logo.svg`} alt="" />
      <div>
        <b>PiketOpt</b>
        <small>Nurul Hikmah Tembalang</small>
      </div>
    </div>
  )
}
export function roleHome(role: 'ADMIN' | 'STUDENT') {
  return role === 'ADMIN' ? '/pengurus' : '/santri'
}
const loginSchema = z.object({
  email: z.email('Masukkan alamat email yang valid.'),
  password: z.string().min(1, 'Kata sandi wajib diisi.'),
})
function Login() {
  const auth = useAuth()
  const [show, setShow] = useState(false)
  const [failure, setFailure] = useState<Error | null>(null)
  const { register, handleSubmit, formState } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  })
  const [submitted, setSubmitted] = useState(false)
  if (auth.profile) return <Navigate to={roleHome(auth.profile.role)} replace />
  const demo = import.meta.env.DEV && import.meta.env.VITE_SUPABASE_URL === 'same-origin'
  return (
    <main className="login-screen">
      <section className="login-story">
        <Brand />
        <div>
          <div className="login-lines" aria-hidden="true" />
          <h1>Adil dalam jadwal, mudah dalam pengelolaan.</h1>
          <p>Kelola jadwal piket, komitmen semester, dan pelaksanaan harian dalam satu aplikasi.</p>
        </div>
        <p className="org">Pondok Pesantren Mahasiswa Nurul Hikmah Tembalang</p>
      </section>
      <section className="login-side">
        <form
          className="login-form"
          noValidate
          onSubmit={handleSubmit(async (body) => {
            setFailure(null)
            setSubmitted(true)
            try {
              await auth.login(body.email, body.password)
            } catch (e) {
              setFailure(e as Error)
              setSubmitted(false)
            }
          })}
        >
          <div>
            <h2>Masuk ke PiketOpt</h2>
            <p>Gunakan akun pengurus atau santri yang sudah terdaftar.</p>
          </div>
          {demo && <div className="notice">Pratinjau lokal · data sintetis</div>}
          {(failure || auth.error) && <Failure error={failure ?? new Error(auth.error)} />}
          <div className="form-inputs">
            <Field label="Email" error={formState.errors.email?.message}>
              <input
                type="email"
                autoComplete="username"
                placeholder="nama@contoh.id"
                {...register('email')}
              />
            </Field>
            <Field label="Kata sandi" error={formState.errors.password?.message}>
              <div className="password-wrap">
                <input
                  type={show ? 'text' : 'password'}
                  autoComplete="current-password"
                  {...register('password')}
                />
                <Button
                  aria-label={show ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
                  variant="plain"
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={16} /> : <Eye size={16} />}
                </Button>
              </div>
            </Field>
          </div>
          <Button type="submit" disabled={formState.isSubmitting || (submitted && auth.loading)}>
            {formState.isSubmitting || (submitted && auth.loading) ? 'Memeriksa akun…' : 'Masuk'}
          </Button>
        </form>
      </section>
    </main>
  )
}
function Gate({ role }: { role: 'ADMIN' | 'STUDENT' }) {
  const auth = useAuth()
  if (auth.loading) return <Pending label="Memulihkan sesi…" />
  if (!auth.profile) return <Navigate to="/masuk" replace />
  if (auth.profile.role !== role) return <Navigate to={roleHome(auth.profile.role)} replace />
  return <Shell role={role} />
}
function Shell({ role }: { role: 'ADMIN' | 'STUDENT' }) {
  const { profile, logout } = useAuth()
  const list = role === 'ADMIN' ? adminLinks : studentLinks
  const base = roleHome(role)
  const location = useLocation()
  const section = location.pathname.split('/')[2] ?? ''
  const current = list.flatMap((g) => [...g.items]).find((x) => x[1] === section)?.[0]
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const [week, setWeek] = useState<number | null>(null)
  const active = useRead<Semester>('/semesters/active')
  const semesters = useRead<{ items: Semester[] }>(role === 'ADMIN' ? '/semesters?limit=100' : null)
  const semester = selected ?? active.data?.id ?? ''
  const dashboardSemester = selected && selected !== active.data?.id ? selected : undefined
  const dash = useRead<{ week: number | null }>(role === 'ADMIN' ? queryPath('/dashboard/admin', { semester_id: dashboardSemester }) : null)
  const weeks = useRead<WeekOptions>(role === 'ADMIN' && semester ? `/semesters/${id(semester)}/weeks` : null)
  const target = week ?? weeks.data?.default_week ?? dash.data?.week ?? 0
  useEffect(() => {
    if (selected && semesters.data && !semesters.data.items.some((term) => term.id === selected)) {
      setSelected(null)
      setWeek(null)
    }
  }, [selected, semesters.data])
  useEffect(() => setOpen(false), [location.pathname])
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  const nav = (label: string, path: string, Icon: typeof House) => (
    <NavLink className="nav-item" to={path ? `${base}/${path}` : base} end={!path} key={path}>
      <Icon size={16} />
      <span>{label}</span>
    </NavLink>
  )
  return (
    <div className={`shell ${role === 'STUDENT' ? 'student-shell' : ''}`}>
      {open && (
        <button className="drawer-overlay" aria-label="Tutup navigasi" onClick={() => setOpen(false)} />
      )}
      <aside className={`sidebar ${open ? 'open' : ''}`} id="navigation-sidebar">
        <Link to={base}>
          <Brand />
        </Link>
        <nav aria-label="Navigasi utama">
          {list.map((g) => (
            <div className="nav-group" key={g.label}>
              <div className="nav-title">{g.label}</div>
              {g.items.map(([label, path, Icon]) => nav(label, path, Icon))}
            </div>
          ))}
        </nav>
        <div className="side-foot">
          <div>
            <span className="avatar">{role === 'ADMIN' ? 'PG' : 'SN'}</span>
            <span>
              <b>{role === 'ADMIN' ? 'Pengurus' : profile?.student_id}</b>
              <small>{role === 'ADMIN' ? 'Administrator' : 'Akun Santri'}</small>
            </span>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="row">
            <Button
              variant="plain"
              className="nav-toggle"
              aria-label="Buka navigasi"
              aria-expanded={open}
              aria-controls="navigation-sidebar"
              onClick={() => setOpen(!open)}
            >
              <Menu size={19} />
            </Button>
            <nav className="breadcrumbs" aria-label="Breadcrumb">
              <Link to={base}>{role === 'ADMIN' ? 'Ruang Pengurus' : 'Ruang Santri'}</Link>
              <ChevronRight size={12} />
              <b>{current ?? 'PiketOpt'}</b>
            </nav>
          </div>
          <div className="context-wrap">
            {role === 'ADMIN' && (
              <>
                <select
                  aria-label="Semester operasional"
                  value={semester}
                  onChange={(e) => {
                    if (!window.dispatchEvent(new Event('piketopt-period-changing', { cancelable: true }))) return
                    setSelected(e.target.value || null)
                    setWeek(null)
                  }}
                >
                  <option value="">Semester</option>
                  {(semesters.data?.items ?? (active.data ? [active.data] : [])).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id}
                    </option>
                  ))}
                </select>
                <select
                  className="week-select"
                  aria-label="Minggu operasional"
                  value={target || ''}
                  onChange={(e) => {
                    if (window.dispatchEvent(new Event('piketopt-period-changing', { cancelable: true })))
                      setWeek(e.target.value ? Number(e.target.value) : null)
                  }}
                >
                  <option value="">Minggu</option>
                  {weeks.data?.items.map((entry) => (
                    <option key={entry.number} value={entry.number}>
                      Minggu {entry.number} · {entry.starts}–{entry.ends} · {entry.regular_published ? 'Terbit' : entry.prepared ? 'Siap' : 'Belum siap'} · {entry.stage === 'HISTORICAL' ? 'Historis' : entry.stage === 'CURRENT' ? 'Berjalan' : 'Mendatang'}
                    </option>
                  ))}
                </select>
              </>
            )}
            <Button variant="plain" aria-label="Keluar" title="Keluar" onClick={() => void logout()}>
              <LogOut size={16} />
              <span className="hide-mobile">Keluar</span>
            </Button>
          </div>
        </header>
        <context.Provider value={{ semester, week: target, selectedWeek: week, dashboardSemester, weeks: weeks.data }}>
          <main className="shell-main">
            <Outlet />
          </main>
        </context.Provider>
      </div>
      {role === 'STUDENT' && (
        <nav className="student-bottom" aria-label="Navigasi santri">
          {studentLinks[0].items.map(([label, path, Icon]) => (
            <NavLink key={path} to={path ? `${base}/${path}` : base} end={!path}>
              <Icon size={17} />
              {label}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  )
}
export function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/masuk" replace />} />
      <Route path="/masuk" element={<Login />} />
      <Route path="/pengurus" element={<Gate role="ADMIN" />}>
        <Route index element={<AdminDashboard />} />
        <Route path="reguler" element={<Schedules kind="regular" />} />
        <Route path="roan" element={<Schedules kind="roan" />} />
        <Route path="izin" element={<Leaves />} />
        <Route path="revisi" element={<Repair />} />
        <Route path="pelaksanaan" element={<Execution />} />
        <Route path="data" element={<Master />} />
        <Route path="komitmen" element={<Commitments />} />
        <Route path="input" element={<WeeklyInputs />} />
        <Route path="analitik" element={<Analytics />} />
        <Route path="riset" element={<Research />} />
      </Route>
      <Route path="/santri" element={<Gate role="STUDENT" />}>
        <Route index element={<StudentDashboard />} />
        <Route path="jadwal" element={<Schedules student />} />
        <Route path="izin" element={<Leaves student />} />
        <Route path="komitmen" element={<Commitments student />} />
        <Route path="profil" element={<Personal mode="profil" />} />
        <Route path="riwayat" element={<Personal mode="riwayat" />} />
        <Route path="beban" element={<Personal mode="beban" />} />
        <Route path="notifikasi" element={<Personal mode="notifikasi" />} />
      </Route>
      <Route
        path="*"
        element={
          <div className="shell-main">
            <Empty label="Halaman tidak ditemukan" />
            <Link to="/masuk">Kembali ke PiketOpt</Link>
          </div>
        }
      />
    </Routes>
  )
}
