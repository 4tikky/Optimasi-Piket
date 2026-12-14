import { expect, test, type Page } from '@playwright/test'

async function login(page: Page, isAdmin: boolean) {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill(isAdmin ? 'pengurus@piketopt.test' : 's001@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(
    (isAdmin ? process.env.PIKETOPT_DEMO_ADMIN : process.env.PIKETOPT_DEMO_STUDENT)!,
  )
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(isAdmin ? /\/pengurus$/ : /\/santri$/)
}

test('Santri membatalkan komitmen, melihat riwayat, dan memilih ulang', async ({ page, browser }) => {
  await login(page, true)
  await page.evaluate(async () => {
    const key = Object.keys(localStorage).find((value) => value.startsWith('sb-') && value.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    for (const [method, path, body] of [
      ['POST', '/semesters', { id: 'QA-BATAL-UI', starts: '2026-02-02', ends: '2026-03-01' }],
      ['PUT', '/semesters/QA-BATAL-UI/memberships', { student_id: 'S001' }],
      ['PUT', '/semesters/QA-BATAL-UI/commitment-period', { open: true }],
    ] as const) {
      const response = await fetch('/api/v1' + path, {
        method, headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!response.ok) throw Error('Pengaturan fixture gagal dengan HTTP ' + response.status)
    }
  })
  const context = await browser.newContext({ viewport: { width: 390, height: 820 } })
  try {
    const student = await context.newPage()
    await login(student, false)
    await student.goto('/santri/komitmen')
    await student.getByLabel('Semester komitmen').selectOption('QA-BATAL-UI')
    await expect(student.getByText('Belum memilih komitmen')).toBeVisible()
    const monday = student.locator('.commitment-day').filter({ has: student.getByRole('heading', { name: 'Senin', exact: true }) })
    const morning = monday.locator('.commitment-slot').filter({ hasText: 'Pagi' })
    const afternoon = monday.locator('.commitment-slot').filter({ hasText: 'Sore' })
    const selection = student.getByRole('dialog', { name: 'Konfirmasi komitmen' })
    await morning.getByRole('button', { name: 'Pilih jadwal' }).click()
    await selection.getByRole('checkbox').check()
    await selection.getByRole('button', { name: 'Ya, Saya Berkomitmen' }).click()

    const active = student.locator('section').filter({ has: student.getByRole('heading', { name: 'Komitmen saat ini' }) })
    await expect(active.getByText(/Senin · Pagi 07:00 WIB · Ndalem Ibu/)).toBeVisible()
    await expect(active.getByText('Terjadwal')).toBeVisible()
    await expect(morning.getByText('Jadwal pilihan Anda')).toBeVisible()
    await expect(afternoon.getByRole('button', { name: 'Ganti jadwal' })).toBeVisible()
    await active.getByRole('button', { name: 'Batalkan komitmen' }).click()
    const cancellation = student.getByRole('dialog', { name: 'Batalkan komitmen' })
    await expect(cancellation.getByText(/Catatan piket sebelumnya tetap tersimpan/)).toBeVisible()
    await cancellation.getByRole('button', { name: 'Batal', exact: true }).click()
    await expect(active.getByText('Terjadwal')).toBeVisible()
    await active.getByRole('button', { name: 'Batalkan komitmen' }).click()
    await cancellation.getByRole('button', { name: 'Ya, batalkan' }).click()
    await expect(student.getByText('Komitmen dibatalkan.')).toBeVisible()
    await expect(active.getByText('Belum memilih komitmen')).toBeVisible()
    const history = student.locator('section').filter({ has: student.getByRole('heading', { name: 'Riwayat komitmen' }) })
    await expect(history.getByText('Dicabut', { exact: true })).toBeVisible()

    await afternoon.getByRole('button', { name: 'Pilih jadwal' }).click()
    await selection.getByRole('checkbox').check()
    await selection.getByRole('button', { name: 'Ya, Saya Berkomitmen' }).click()
    await expect(active.getByText(/Senin · Sore 16:00 WIB · Ndalem Ibu/)).toBeVisible()
    await expect(history.getByText('Dicabut', { exact: true })).toBeVisible()
  } finally {
    await context.close()
  }
})
