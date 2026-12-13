import { createHmac } from 'node:crypto'
import { test, expect, type Page, type APIRequestContext } from '@playwright/test'
import type { ScheduleDetail, Run } from '../src/api/types'

function password(email: string) {
  return email.startsWith('pengurus@')
    ? process.env.PIKETOPT_DEMO_ADMIN!
    : email.startsWith('s001@')
      ? process.env.PIKETOPT_DEMO_STUDENT!
      : createHmac('sha256', process.env.PIKETOPT_E2E_DERIVATION!).update(email).digest('hex')
}
const adminEmail = 'pengurus@piketopt.test'
async function shot(page: Page, name: string) {
  await page.screenshot({
    path: `${process.env.PIKETOPT_SCREENSHOT_DIR ?? '../results/phase6_2/screenshots'}/${name}.png`,
    animations: 'disabled',
    fullPage: false,
  })
}
async function login(page: Page, email: string) {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Kata sandi', { exact: true }).fill(password(email))
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(email === adminEmail ? /\/pengurus$/ : /\/santri$/)
}
async function setClock(request: APIRequestContext, at: string) {
  const response = await request.post('http://127.0.0.1:8764/__fixture/clock', {
    data: { at },
    headers: { 'X-Fixture-Key': process.env.PIKETOPT_E2E_CONTROL! },
  })
  expect(response.ok()).toBeTruthy()
}
async function api<T>(page: Page, path: string, body?: unknown): Promise<T> {
  return (await page.evaluate(
    async ({ path, body }) => {
      const key = Object.keys(localStorage).find((x) => x.startsWith('sb-') && x.endsWith('-auth-token'))
      const session = JSON.parse(localStorage.getItem(key!)!)
      const response = await fetch('/api/v1' + path, {
        method: body ? 'POST' : 'GET',
        headers: { Authorization: 'Bearer ' + session.access_token, 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined,
      })
      if (!response.ok) throw Error('Fixture call failed: ' + response.status)
      return await response.json()
    },
    { path, body },
  )) as T
}
async function decide(page: Page, heading: string, button: string, reason = 'Keputusan demo tervalidasi') {
  const dialog = page.getByRole('dialog', { name: heading, exact: true })
  await expect(dialog).toBeVisible()
  await dialog.getByLabel('Alasan', { exact: true }).fill(reason)
  await dialog.getByRole('button', { name: button, exact: true }).click()
}
async function publish(page: Page) {
  await page.getByRole('button', { name: 'Terbitkan jadwal', exact: true }).click()
  await decide(page, 'Terbitkan jadwal', 'Konfirmasi penerbitan')
  await expect(page.getByRole('status').filter({ hasText: 'Jadwal berhasil diterbitkan' })).toBeVisible()
}

test('alur jadwal reguler, izin, revisi, eksekusi, Roan dan riset pada PostgreSQL lokal', async ({
  page,
  browser,
  request,
}) => {
  await page.goto('/pengurus/reguler')
  await expect(page).toHaveURL(/\/masuk$/)
  await shot(page, '01-login')
  await login(page, adminEmail)
  await expect(page.getByRole('heading', { name: 'Ringkasan Operasional' })).toBeVisible()
  await expect(page.getByText('Santri aktif', { exact: true })).toBeVisible()
  await page.goto('/pengurus/input')
  await page.getByRole('button', { name: 'Periksa kelayakan', exact: true }).click()
  await expect(page.getByText('layak', { exact: true }).first()).toBeVisible()
  await shot(page, '06-input-mingguan')

  await page.goto('/pengurus/reguler')
  await page.getByRole('button', { name: 'Periksa kelayakan', exact: true }).click()
  await expect(page.getByText('layak', { exact: true }).first()).toBeVisible()
  const responseRegular = page.waitForResponse(
    (x) => x.url().endsWith('/optimization/regular') && x.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Buat draf Piket Reguler' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Optimasi sedang berlangsung' })).toBeVisible()
  const regular = (await (await responseRegular).json()) as Run
  expect(regular.status).toBe('COMPLETED')
  await expect(page.getByRole('heading', { name: 'Hasil optimasi' })).toBeVisible()
  expect((await api<unknown[]>(page, `/optimization/runs/${regular.id}/convergence`)).length).toBe(24)
  await shot(page, '08-hasil-optimasi')
  const regularId = regular.schedule_id!
  const draft = await api<ScheduleDetail>(page, `/schedules/${regularId}`)
  const affected = draft.snapshot.assignments.find((row) => row.tanggal === '2026-02-03')!
  expect(draft.published).toBe(false)
  const workersBySlot = new Map<string, number>()
  for (const row of draft.snapshot.assignments) {
    workersBySlot.set(row.key, (workersBySlot.get(row.key) ?? 0) + 1)
  }
  expect(workersBySlot.size).toBeGreaterThan(0)
  expect(Math.max(...workersBySlot.values())).toBeLessThanOrEqual(2)
  const studentContext = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const student = await studentContext.newPage()
  await login(student, `${affected.santri_id.toLowerCase()}@piketopt.test`)
  await student.goto('/pengurus')
  await expect(student).toHaveURL(/\/santri$/)
  await student.goto('/santri/jadwal')
  await expect(student.getByText('Belum ada data', { exact: true })).toBeVisible()
  await student.goto('/santri/komitmen')
  await expect(student.getByText('Disetujui', { exact: true })).toBeVisible()
  await shot(student, '05-komitmen')
  await publish(page)
  await shot(page, '07-kalender-reguler')
  await page.goto('/pengurus')
  await expect(page.getByRole('heading', { name: 'Konvergensi optimasi' })).toBeVisible()
  await expect(page.getByText('Hasil terakhir · Piket Reguler')).toBeVisible()
  await shot(page, '02-dasbor-pengurus')
  await student.goto('/santri')
  await expect(student.getByText('Lihat tugas', { exact: true }).first()).toBeVisible()
  await shot(student, '03-dasbor-santri')
  await student.setViewportSize({ width: 390, height: 840 })
  await expect(student.getByRole('navigation', { name: 'Navigasi santri' })).toBeVisible()
  expect(await student.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await shot(student, '04-dasbor-santri-mobile')
  await student.setViewportSize({ width: 1440, height: 1000 })
  await student.goto(`/santri/jadwal?jadwal=${regularId}`)
  await student
    .getByRole('button', { name: /Ajukan izin · 3 Feb/ })
    .first()
    .click()
  await decide(student, 'Ajukan izin', 'Kirim permohonan', 'Kegiatan kampus pada jadwal piket.')
  await expect(student.getByText('Permohonan izin terkirim.')).toBeVisible()
  await page.goto('/pengurus/izin')
  await page.getByRole('button', { name: 'Lihat izin', exact: true }).first().click()
  await expect(page.getByText('Kegiatan kampus pada jadwal piket.')).toBeVisible()
  await shot(page, '10-permohonan-izin')
  await page.getByRole('button', { name: 'Setujui izin', exact: true }).click()
  await decide(page, 'Setujui izin', 'Simpan keputusan')
  await expect(page.getByText('Keputusan izin tersimpan.')).toBeVisible()
  await page.getByRole('link', { name: 'Tinjau pengganti' }).click()
  await page.getByRole('button', { name: 'Cari kandidat' }).click()
  await expect(page.getByRole('heading', { name: 'Kandidat pengganti' })).toBeVisible()
  await expect(page.getByText('eligibel', { exact: true }).first()).toBeVisible()
  await page.getByLabel('Metode reparasi').selectOption('local')
  await page.getByRole('button', { name: 'Buat pratinjau' }).click()
  await expect(page.getByRole('heading', { name: 'Perbandingan revisi' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Terapkan revisi' })).toBeEnabled()
  await page.getByRole('heading', { name: 'Perbandingan revisi' }).scrollIntoViewIfNeeded()
  await shot(page, '11-pratinjau-revisi')
  await page.getByRole('button', { name: 'Terapkan revisi' }).click()
  await decide(page, 'Terapkan revisi', 'Konfirmasi')
  await expect(page.getByText('Revisi berhasil diterapkan.')).toBeVisible()
  const revised = await api<ScheduleDetail>(page, `/schedules/${regularId}`)
  expect(revised.version).toBe(2)
  const replacement = revised.snapshot.assignments.find(
    (row) => row.assignment_id === affected.assignment_id,
  )!
  expect(replacement.santri_id).not.toBe(affected.santri_id)
  await page.goto(`/pengurus/reguler?jadwal=${regularId}`)
  await page.getByRole('button', { name: 'Riwayat versi' }).click()
  await expect(page.getByRole('button', { name: 'Versi 1', exact: true })).toBeVisible()

  await setClock(request, '2026-02-07T23:00:00+07:00')
  await page.goto('/pengurus/pelaksanaan')
  await page.getByLabel('Jadwal terbit').selectOption(regularId)
  await page.getByLabel('Posisi pelaksanaan').selectOption(replacement.assignment_id)
  await page.getByLabel('Status pelaksanaan').selectOption('DIGANTIKAN')
  await expect(page.getByLabel('ID pelaksana aktual')).toHaveValue(replacement.santri_id)
  await shot(page, '12-konfirmasi-pelaksanaan')
  await page.getByRole('button', { name: 'Simpan konfirmasi' }).click()
  await expect(page.getByText('Konfirmasi pelaksanaan tersimpan.')).toBeVisible()

  // Close the remaining real assignments via authenticated API fixture calls.
  // The replacement and the Roan confirmation still exercise the actual browser forms.
  for (const row of revised.snapshot.assignments) {
    if (row.assignment_id !== replacement.assignment_id) {
      await api(
        page,
        `/schedules/${regularId}/executions/${encodeURIComponent(row.assignment_id)}/confirm`,
        { status: 'SELESAI', actual_worker: row.santri_id },
      )
    }
  }
  await page.goto('/pengurus/roan')
  await page.getByRole('button', { name: 'Periksa kelayakan' }).click()
  await expect(page.getByText(/Konfirmasi reguler tertunda 0/)).toBeVisible()
  const responseRoan = page.waitForResponse(
    (x) => x.url().endsWith('/optimization/roan') && x.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Buat draf Roan Akbar' }).click()
  const roan = (await (await responseRoan).json()) as Run
  expect(roan.status).toBe('COMPLETED')
  expect(roan.diagnostics?.pending_regular).toBe(0)
  expect((await api<unknown[]>(page, `/optimization/runs/${roan.id}/convergence`)).length).toBe(301)
  await publish(page)
  await page.getByRole('heading', { name: 'Detail jadwal' }).scrollIntoViewIfNeeded()
  await shot(page, '09-jadwal-roan')
  const roanDetail = await api<ScheduleDetail>(page, `/schedules/${roan.schedule_id}`)
  const assignment = roanDetail.snapshot.assignments.find((row) => row.santri_id === affected.santri_id)!
  await student.goto(`/santri/jadwal?jadwal=${roan.schedule_id}`)
  await expect(student.getByText(assignment.santri_id, { exact: true }).first()).toBeVisible()
  await setClock(request, '2026-02-08T10:00:00+07:00')
  await page.goto('/pengurus/pelaksanaan')
  await page.getByLabel('Jadwal terbit').selectOption(roan.schedule_id!)
  await page.getByLabel('Posisi pelaksanaan').selectOption(assignment.assignment_id)
  await page.getByRole('button', { name: 'Simpan konfirmasi' }).click()
  await expect(page.getByText('Konfirmasi pelaksanaan tersimpan.')).toBeVisible()
  await student.goto('/santri/riwayat')
  await expect(student.getByRole('cell', { name: 'ROAN', exact: true }).first()).toBeVisible()
  await student.goto('/santri/beban')
  await expect(student.getByRole('cell', { name: '2026-GENAP' })).toBeVisible()
  await student.reload()
  await expect(student.getByRole('heading', { name: 'Statistik Beban' })).toBeVisible()
  await shot(student, '15-statistik-beban-santri')
  await page.goto('/pengurus/analitik')
  await expect(page.getByRole('heading', { name: 'Konvergensi', exact: true })).toBeVisible()
  await expect(page.getByRole('cell', { name: 'ROAN', exact: true }).first()).toBeVisible()
  await shot(page, '13-analitik-optimasi')
  await page.goto('/pengurus/riset')
  await expect(
    page.getByRole('heading', { name: 'Ringkasan eksperimen Phase 4', exact: true }),
  ).toBeVisible()
  await expect(page.locator('article')).toContainText('Phase 4')
  await shot(page, '14-riset-akademik')
  await studentContext.close()
})
