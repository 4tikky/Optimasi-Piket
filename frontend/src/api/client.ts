import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export interface Page<T> {
  items: T[]
  limit: number
  offset: number
  next_offset: number | null
}
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: unknown = null,
  ) {
    super(message)
  }
}
const fallback: Record<number, string> = {
  401: 'Sesi telah berakhir. Silakan masuk kembali.',
  403: 'Akun ini tidak memiliki akses.',
  404: 'Data tidak ditemukan.',
  409: 'Kondisi data berubah. Muat ulang sebelum mencoba lagi.',
  422: 'Periksa kembali isian formulir.',
  500: 'Server mengalami gangguan. Coba lagi nanti.',
}
export function apiError(status: number, data: unknown) {
  const error = (data as { error?: { code?: string; message?: string; details?: unknown } } | null)?.error
  return new ApiError(
    status,
    error?.code ?? 'HTTP_ERROR',
    status >= 500
      ? fallback[500]
      : (error?.message ?? fallback[status] ?? 'Permintaan tidak dapat diselesaikan.'),
    error?.details,
  )
}
export function queryPath(
  path: string,
  params: Record<string, string | number | boolean | null | undefined>,
) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params))
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
  return query.size ? `${path}?${query}` : path
}
export const id = encodeURIComponent
export const weekPath = (semester: string, week: number) => `/semesters/${id(semester)}/weeks/${week}`
let accessToken: string | null = null
export const setAccessToken = (token: string | null) => {
  accessToken = token
}
export async function request<T>(
  path: string,
  options: {
    method?: string
    body?: unknown
    signal?: AbortSignal
    key?: string
    download?: boolean
    token?: string
  } = {},
): Promise<T> {
  const token = options.token ?? accessToken
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')
  if (options.key) headers.set('Idempotency-Key', options.key)
  const timeout = AbortSignal.timeout(
    path.startsWith('/optimization/') && options.method === 'POST' ? 135000 : 30000,
  )
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let res: Response
  try {
    res = await fetch(`${(import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')}/api/v1${path}`, {
      method: options.method ?? 'GET',
      headers,
      signal,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(
      0,
      'NETWORK',
      timeout.aborted
        ? 'Waktu permintaan habis. Periksa hasil terakhir sebelum mengulang.'
        : 'Gagal terhubung ke API. Periksa koneksi.',
    )
  }
  if (!res.ok) {
    if (res.status === 401 && token === accessToken)
      window.dispatchEvent(new Event('piketopt-session-invalid'))
    throw apiError(res.status, await res.json().catch(() => null))
  }
  return (options.download ? await res.blob() : await res.json()) as T
}
export function useRead<T>(path: string | null) {
  return useQuery({
    queryKey: ['api', path],
    queryFn: ({ signal }) => request<T>(path!, { signal }),
    enabled: !!path,
  })
}
export function useWrite<T = unknown>() {
  const cache = useQueryClient()
  return useMutation({
    mutationFn: ({
      path,
      method = 'POST',
      body,
      key,
    }: {
      path: string
      method?: string
      body?: unknown
      key?: string
    }) => request<T>(path, { method, body, key }),
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: ['api'] })
    },
  })
}
export async function exportSchedule(schedule: string) {
  const blob = await request<Blob>(`/schedules/${id(schedule)}/export`, { download: true })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'jadwal-piket.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
