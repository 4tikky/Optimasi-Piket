import { expect, test } from '@playwright/test'

test('minggu kosong dapat diinisialisasi dan grid dikonfirmasi', async ({ page }) => {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill('pengurus@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(process.env.PIKETOPT_DEMO_ADMIN!)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(/\/pengurus$/)
  await page.goto('/pengurus/input')
  const fixture = async (restore = false) => page.evaluate(async (restore) => {
    const key = Object.keys(localStorage).find((name) => name.startsWith('sb-') && name.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    const commands = restore ? [['POST', '/semesters/2026-GENAP/activate', null]] : [
      ['POST', '/semesters', { id: 'UJI-MINGGU', starts: '2026-02-02', ends: '2026-03-01', active: true }],
      ['PUT', '/semesters/UJI-MINGGU/memberships', { student_id: 'S001' }],
      ['PUT', '/semesters/UJI-MINGGU/memberships', { student_id: 'S002' }],
      ['POST', '/semesters/UJI-MINGGU/weeks/1/initialize', { confirmed: true }],
    ]
    for (const [method, path, body] of commands) {
      const response = await fetch('/api/v1' + path, {
        method: String(method), headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: body === null ? undefined : JSON.stringify(body),
      })
      if (!response.ok) throw new Error('Pengaturan fixture minggu gagal dengan HTTP ' + response.status)
    }
  }, restore)
  const week = page.getByLabel('Minggu operasional')
  await expect(week).toHaveValue('5')
  await fixture()
  await page.reload()
  await expect(week).toHaveValue('1')
  await week.selectOption('2')
  await expect(page.getByRole('heading', { name: 'Input minggu ini belum disiapkan' })).toBeVisible()
  await page.getByRole('button', { name: 'Siapkan Input Mingguan' }).click()
  const initialize = page.getByRole('dialog', { name: 'Siapkan Input Mingguan' })
  await initialize.getByLabel('Sumber konfigurasi').selectOption('1')
  await page.screenshot({ path: `${process.env.PIKETOPT_SCREENSHOT_DIR ?? '../results/phase6_3c_1_1/screenshots'}/weekly-initialization.png`, animations: 'disabled' })
  await initialize.getByRole('button', { name: 'Konfirmasi inisialisasi' }).click()
  await expect(page.getByText(/Grid awal belum dikonfirmasi/)).toBeVisible()
  await page.getByRole('button', { name: 'Kehadiran' }).click()
  await expect(page.getByText('1–30 dari 48')).toBeVisible()
  await page.getByRole('button', { name: 'Berikutnya' }).click()
  await expect(page.getByText('31–48 dari 48')).toBeVisible()
  await page.screenshot({ path: `${process.env.PIKETOPT_SCREENSHOT_DIR ?? '../results/phase6_3c_1_1/screenshots'}/weekly-editor.png`, animations: 'disabled' })
  await page.getByRole('button', { name: 'Simpan dan konfirmasi grid' }).click()
  await expect(page.getByText('Input mingguan tersimpan.')).toBeVisible()
  await expect(page.getByText(/Grid awal belum dikonfirmasi/)).toBeHidden()
  await fixture(true)
})
