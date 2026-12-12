import { fireEvent, render, screen, within } from '@testing-library/react'
import { it, expect, vi } from 'vitest'
import { Calendar, ReasonDialog } from '../src/operations'
import { Pagination, Status } from '../src/ui'

it('menampilkan hari WIB dan penugasan, serta kondisi kosong', () => {
  const { rerender } = render(
    <Calendar
      items={[
        {
          assignment_id: 'A1',
          key: 'R01',
          posisi: 1,
          santri_id: 'S001',
          tanggal: '2026-02-03',
          jam: '07:00:00',
        },
      ]}
    />,
  )
  expect(screen.getByText('Selasa')).toBeInTheDocument()
  expect(screen.getByText('S001')).toBeInTheDocument()
  rerender(<Calendar items={[]} />)
  expect(screen.getByText('Belum ada penugasan pada jadwal ini')).toBeInTheDocument()
})
it('memerlukan alasan sebelum konfirmasi penerbitan', () => {
  const submitted = vi.fn()
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute('open', '')
  }
  render(
    <ReasonDialog
      title="Terbitkan jadwal"
      action="Terbitkan"
      close={() => {}}
      error={null}
      pending={false}
      submit={submitted}
    />,
  )
  const dialog = screen.getByLabelText('Terbitkan jadwal')
  const button = within(dialog).getByRole('button', { name: 'Terbitkan' })
  expect(button).toBeDisabled()
  fireEvent.change(within(dialog).getByLabelText('Alasan'), { target: { value: 'Tinjauan selesai' } })
  fireEvent.click(button)
  expect(submitted).toHaveBeenCalledWith('Tinjauan selesai')
})
it('paginasi menggunakan offset backend dan status berbahasa Indonesia', () => {
  const next = vi.fn()
  render(
    <>
      <Pagination page={{ items: [1, 2], offset: 0, limit: 2, next_offset: 2 }} change={next} />
      <Status value="MENUNGGU_PERSETUJUAN" />
    </>,
  )
  expect(screen.getByRole('button', { name: 'Halaman sebelumnya' })).toBeDisabled()
  fireEvent.click(screen.getByRole('button', { name: 'Halaman berikutnya' }))
  expect(next).toHaveBeenCalledWith(2)
  expect(screen.getByText('Menunggu persetujuan')).toBeInTheDocument()
})
