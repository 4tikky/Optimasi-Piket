import type { components } from './schema'
export type Contract = components['schemas']
export interface Profile {
  subject: string
  role: 'ADMIN' | 'STUDENT'
  student_id: string | null
}
export interface Semester {
  id: string
  starts: string
  ends: string
  active?: boolean
  commitment_open?: boolean
  status?: "PREPARATION" | "ACTIVE" | "ENDED" | "ARCHIVED"
}
export interface Student {
  id: string
  display_name?: string | null
  complex_id: string
  active: boolean
}
export interface Schedule {
  id: string
  semester_id: string
  week: number
  kind: 'REGULER' | 'ROAN'
  published: boolean
  withdrawn?: boolean
  anchor: boolean
}
export type Assignment = Contract['Assignment']
export type Snapshot = Contract['Snapshot']
export interface ScheduleDetail {
  id: string
  version: number
  published: boolean
  withdrawn?: boolean
  withdrawal?: { allowed: boolean; reason: string | null } | null
  snapshot: Snapshot
  names?: Record<string, string>
  slots?: Record<string, Slot['payload']>
  demand?: Record<string, { kebutuhan_petugas: number; desired_workers?: number }>
  task_names?: Record<string, string>
  publication?: { deadline: string | null; monday: string; allowed: boolean; reason: string | null } | null
}
export interface Version {
  version: number
  snapshot: Snapshot
}
export type RunKind = 'regular' | 'roan'
export interface Run {
  id: string
  semester_id: string
  week: number
  kind: 'REGULER' | 'ROAN'
  status: string
  runtime_seconds: number | null
  schedule_id: string | null
  metrics?: {
    fitness?: number
    normalized?: Record<string, number>
    raw?: Record<string, number>
    [key: string]: unknown
  }
  diagnostics?: Record<string, unknown> & { planning?: RegularPlanning }
  config?: {
    source: string
    ga: { random_seed: number; population_size: number; generations: number }
    operators: Record<string, string>
  }
  created_at?: string
}
export interface Generation {
  generation: number
  best_so_far?: number
  generation_best?: number
  average_feasible?: number
  feasibility_rate?: number
  diversity?: number
}
export interface RegularPlanning {
  actual_assignments: number
  projected_assignments: number
  sources: { week: number; published: boolean; version: number; projected_assignments: number }[]
  unavailable_weeks: number[]
  ignored_draft_weeks: number[]
}
export interface Feasible {
  planning?: RegularPlanning
  feasible: boolean
  reason?: string
  slots?: { slot_id: string; required: number; eligible: number; effective?: number; unfilled?: number }[]
  participants?: number
  active_capacity?: number
  published?: boolean
  pending?: number
}
export interface WeekOption {
  number: number
  starts: string
  ends: string
  stage: 'HISTORICAL' | 'CURRENT' | 'UPCOMING'
  prepared: boolean
  regular_published: boolean
  attendance_confirmed: boolean
}
export interface WeekOptions {
  default_week: number
  items: WeekOption[]
}
export interface Weekly {
  attendance_confirmed?: boolean
  semester_id: string
  week: number
  monday: string
  sunday: string
  regular: Feasible
  roan: Feasible
  demand?: { slot_id: string; kebutuhan_petugas: number; tanggal: string; desired_workers?: number; exception_reason?: string | null }[]
  participants?: Contract['Participant'][]
  availability?: Contract['Availability'][]
  tasks?: {
    tugas_id: string
    status_tugas: Contract['TaskInput']['status']
    kapasitas_aktual: number
    bobot_beban_aktual: number
    persetujuan_pengurus: string
    lokasi: string
    kategori_pekerjaan: string
    jenis_pekerjaan?: string
  }[]
  merges?: Contract['MergeInput'][]
  holiday?: { holiday: boolean; holiday_reason: string | null }
}
export type Leave = Contract['Leave']
export interface LeaveRow {
  id: string
  schedule_id: string
  state: string
  payload: Leave
}
export interface Commitment {
  admin_assigned?: boolean
  is_current?: boolean
  is_scheduled?: boolean
  current_until?: string | null
  slot?: Slot['payload']
  id: string
  student_id?: string
  slot_id: string
  status: string
  effective_from?: string | null
}
export interface Slot {
  id: string
  remaining?: number
  payload: { hari: string; lokasi: string; jam: string; shift: string }
}
export interface ResearchIndex {
  mode: string
  synthetic: boolean
  items: { id: string; path: string }[]
}
export interface ResearchArtifact {
  synthetic: boolean
  content?: string
  items?: Record<string, string>[]
  next_offset?: number | null
  phase: string
  scenario: string
  runtime_context: string
}
