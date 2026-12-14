import { expect, test, type Page } from '@playwright/test'

function row(page: Page, identity: string) {
  return page.getByRole('row').filter({ has: page.getByRole('cell', { name: identity, exact: true }) })
}

test('Data Induk membuka lima tab, formulir terisi, dan konfirmasi penghapusan', async ({ page, request }) => {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill('pengurus@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(process.env.PIKETOPT_DEMO_ADMIN!)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(/\/pengurus$/)
  await page.goto('/pengurus/data')

  await page.getByRole('button', { name: 'Tambah santri' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('ID santri').fill('UI-CRUD')
  await dialog.getByLabel('Nama tampilan').fill('Santri fixture')
  await dialog.getByLabel('Kompleks').selectOption('AB Atas')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()
  await page.getByLabel('Cari ID atau nama santri').fill('UI-CRUD')
  await row(page, 'UI-CRUD').getByRole('button', { name: 'Ubah' }).click()
  await expect(dialog.getByLabel('Nama tampilan')).toHaveValue('Santri fixture')
  await dialog.getByLabel('Nama tampilan').fill('Santri fixture diubah')
  await dialog.getByLabel('Alasan perubahan').fill('Bukti edit santri')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(row(page, 'UI-CRUD')).toContainText('Santri fixture diubah')
  await row(page, 'UI-CRUD').getByRole('button', { name: 'Hapus' }).click()
  await expect(dialog).toContainText('Hapus permanen UI-CRUD?')
  await expect(dialog.getByRole('button', { name: 'Hapus' })).toBeDisabled()
  await dialog.getByLabel('Alasan').fill('Hapus santri fixture belum dipakai')
  await dialog.getByRole('button', { name: 'Hapus' }).click()
  await expect(row(page, 'UI-CRUD')).toHaveCount(0)

  await page.getByRole('button', { name: 'Semester', exact: true }).click()
  await page.getByRole('button', { name: 'Tambah semester' }).click()
  await dialog.getByLabel('ID semester').fill('UI-PERSIAPAN')
  await dialog.getByLabel('Mulai').fill('2026-08-03')
  await dialog.getByLabel('Selesai').fill('2026-08-30')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await page.getByLabel('Semester operasional').selectOption('UI-PERSIAPAN')
  await row(page, 'UI-PERSIAPAN').getByRole('button', { name: 'Ubah' }).click()
  await expect(dialog.getByLabel('Mulai')).toHaveValue('2026-08-03')
  await dialog.getByLabel('ID semester').fill('UI PERSIAPAN BARU')
  await dialog.getByLabel('Alasan perubahan').fill('Koreksi kode semester fixture')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByLabel('Semester operasional')).toHaveValue('2026-GENAP')
  await row(page, 'UI PERSIAPAN BARU').getByRole('button', { name: 'Hapus' }).click()
  await dialog.getByRole('button', { name: 'Batal' }).click()
  await expect(row(page, 'UI PERSIAPAN BARU')).toBeVisible()

  for (const [tab, identity, field, value] of [
    ['Kompleks', 'AB Atas', 'Nama kompleks', 'AB Atas'],
    ['Slot reguler', 'R001', 'ID slot', 'R001'],
    ['Katalog Roan', 'T001', 'ID tugas', 'T001'],
  ]) {
    await page.getByRole('button', { name: tab, exact: true }).click()
    await expect(page.getByRole('columnheader', { name: 'Aksi' })).toBeVisible()
    await row(page, identity).getByRole('button', { name: 'Ubah' }).click()
    await expect(dialog.getByLabel(field)).toHaveValue(value)
    await dialog.getByRole('button', { name: 'Batal' }).click()
    await row(page, identity).getByRole('button', { name: 'Hapus' }).click()
    await dialog.getByLabel('Alasan').fill('Uji konflik riwayat')
    await dialog.getByRole('button', { name: 'Hapus' }).click()
    await expect(dialog.getByText(/Data masih dirujuk/)).toBeVisible()
    await dialog.getByRole('button', { name: 'Batal' }).click()
  }

  const res = await request.post('http://127.0.0.1:8764/__fixture/clock', {
    data: { at: '2026-07-01T09:00:00+07:00' },
    headers: { 'X-Fixture-Key': process.env.PIKETOPT_E2E_CONTROL! },
  })
  expect(res.ok()).toBeTruthy()
  await page.goto('/pengurus/komitmen')
  await expect(page.getByText('Semester berakhir', { exact: true })).toBeVisible()
})
