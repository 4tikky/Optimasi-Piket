import { useEffect, useRef, type ReactNode, type ButtonHTMLAttributes } from 'react'
import { AlertCircle, CalendarDays, ChevronLeft, ChevronRight, LoaderCircle, X } from 'lucide-react'
import type { UseQueryResult } from '@tanstack/react-query'
import type { Page } from './api/client'

export const number = (value: number | null | undefined) =>
  value == null ? '—' : new Intl.NumberFormat('id-ID', { maximumFractionDigits: 3 }).format(value)
export const date = (value: string) =>
  new Intl.DateTimeFormat('id-ID', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'Asia/Jakarta',
  }).format(new Date(value.length === 10 ? `${value}T00:00:00+07:00` : value))
export function Button({
  variant = 'primary',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'outline' | 'plain' | 'danger' }) {
  return <button type="button" {...props} className={`btn btn-${variant} ${props.className ?? ''}`} />
}
export function Badge({
  children,
  tone = 'neutral',
}: {
  children: ReactNode
  tone?: 'neutral' | 'positive' | 'warning' | 'danger'
}) {
  return <span className={`badge ${tone}`}>{children}</span>
}
export function Status({ value }: { value: string }) {
  const labels: Record<string, string> = {
    COMPLETED: 'Selesai',
    PENDING: 'Menunggu',
    APPROVED: 'Disetujui',
    REJECTED: 'Ditolak',
    DISETUJUI: 'Disetujui',
    DITOLAK: 'Ditolak',
    DIAJUKAN: 'Diajukan',
    MENUNGGU_PERSETUJUAN: 'Menunggu persetujuan',
    SELESAI: 'Selesai',
    DIGANTIKAN: 'Digantikan',
    MENUNGGU_KONFIRMASI: 'Menunggu konfirmasi',
    TIDAK_HADIR_TANPA_IZIN: 'Tidak hadir tanpa izin',
    TERBIT: 'Terbit',
    PUBLIKASI_DITARIK: 'Publikasi ditarik',
    DRAF: 'Draf',
  }
  const tone =
    /APPROVED|DISETUJUI|SELESAI|COMPLETED|TERBIT|LAYAK/.test(value) && !value.startsWith('TIDAK_')
      ? 'positive'
      : /DITOLAK|REJECTED|FAILED|INFEASIBLE|TIDAK_LAYAK/.test(value)
        ? 'danger'
        : /MENUNGGU|PENDING|DIAJUKAN|DRAF|RUNNING/.test(value)
          ? 'warning'
          : 'neutral'
  return <Badge tone={tone}>{labels[value] ?? value.replaceAll('_', ' ').toLowerCase()}</Badge>
}
export function Panel({
  title,
  action,
  children,
  className = '',
}: {
  title?: string
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`panel ${className}`}>
      {title && (
        <div className="panel-head">
          <h2>{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}
export function PageTitle({
  title,
  detail,
  action,
}: {
  title: string
  detail?: string
  action?: ReactNode
}) {
  return (
    <div className="page-title">
      <div>
        <h1>{title}</h1>
        {detail && <p>{detail}</p>}
      </div>
      {action}
    </div>
  )
}
export function Empty({ label = 'Belum ada data', detail }: { label?: string; detail?: string }) {
  return (
    <div className="empty">
      <CalendarDays size={24} />
      <b>{label}</b>
      {detail && <p>{detail}</p>}
    </div>
  )
}
export function Failure({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="failure" role="alert">
      <AlertCircle size={18} />
      <div>
        {error.message}
        {retry && (
          <Button variant="plain" onClick={retry}>
            Coba lagi
          </Button>
        )}
      </div>
    </div>
  )
}
export function Pending({ label = 'Memuat data…' }: { label?: string }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle size={18} className="animate-spin" />
      {label}
    </div>
  )
}
export function Load<T>({
  query,
  children,
}: {
  query: UseQueryResult<T, Error>
  children: (data: T) => ReactNode
}) {
  if (query.isPending) return <Pending />
  if (query.error) return <Failure error={query.error} retry={() => void query.refetch()} />
  return query.data !== undefined ? children(query.data) : <Empty />
}
export function Field({ label, children, error }: { label: string; children: ReactNode; error?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {error && <small className="field-error">{error}</small>}
    </label>
  )
}
export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return rows.length ? (
    <div className="table-scroll" tabIndex={0} aria-label="Tabel data">
      <table>
        <thead>
          <tr>
            {head.map((item) => (
              <th key={item} scope="col">
                {item}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty />
  )
}
export function Pagination({ page, change }: { page: Page<unknown>; change: (value: number) => void }) {
  return (
    <div className="pagination">
      <span>
        {page.items.length ? number(page.offset + 1) + '–' + number(page.offset + page.items.length) : '0'}{' '}
        baris
      </span>
      <Button
        aria-label="Halaman sebelumnya"
        variant="outline"
        disabled={!page.offset}
        onClick={() => change(Math.max(0, page.offset - page.limit))}
      >
        <ChevronLeft size={16} />
      </Button>
      <Button
        aria-label="Halaman berikutnya"
        variant="outline"
        disabled={page.next_offset === null}
        onClick={() => page.next_offset !== null && change(page.next_offset)}
      >
        <ChevronRight size={16} />
      </Button>
    </div>
  )
}
export function Dialog({
  title,
  close,
  children,
  className,
}: {
  title: string
  close: () => void
  children: ReactNode
  className?: string
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    dialog.current?.showModal()
  }, [])
  return (
    <dialog
      ref={dialog}
      className={className}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
    >
      <header>
        <h2>{title}</h2>
        <Button variant="plain" aria-label="Tutup" onClick={close}>
          <X size={18} />
        </Button>
      </header>
      {children}
    </dialog>
  )
}
