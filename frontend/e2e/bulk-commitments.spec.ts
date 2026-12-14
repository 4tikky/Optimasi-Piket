import { expect, test, type Page } from '@playwright/test'

async function login(page: Page, administrator: boolean) {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill(administrator ? 'pengurus@piketopt.test' : 's001@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(
    (administrator ? process.env.PIKETOPT_DEMO_ADMIN : process.env.PIKETOPT_DEMO_STUDENT)!,
  )
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(administrator ? /\/pengurus$/ : /\/santri$/)
}

test('Pengurus menyalin 97 penempatan dan S001 memilih sendiri', async ({ page, browser }) => {
  await login(page, true)
  await page.evaluate(async () => {
    const key = Object.keys(localStorage).find((name) => name.startsWith('sb-') && name.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    const target = '/semesters/UI-BULK-COMMIT'
    const setup: ReadonlyArray<readonly [string, string, object]> = [
      ['POST', '/semesters', { id: 'UI-BULK-COMMIT', starts: '2026-05-04', ends: '2026-05-31' }],
      ['POST', target + '/memberships/bulk', { mode: 'all' }],
      ...['R007', 'R008', 'R016', 'R023'].map((slot) => ['PUT', `${target}/commitments/slots/${slot}`, {
        capacity: 5, enrollment_open: true, operational_active: true, reason: 'Kapasitas sintetis untuk uji browser',
      }] as const),
      ['PUT', target + '/commitment-period', { open: true }],
    ] as const
    for (const [method, path, body] of setup) {
      const response = await fetch('/api/v1' + path, {
        method, headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!response.ok) throw Error('Fixture komitmen gagal dengan HTTP ' + response.status)
    }
  })

  await page.goto('/pengurus/komitmen')
  await page.getByLabel('Semester operasional').selectOption('UI-BULK-COMMIT')
  await expect(page.getByText('Tanpa komitmen 98', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Penempatan massal' }).click()
  const manual = page.getByRole('dialog', { name: 'Penempatan massal' })
  await manual.getByLabel('Cari nama atau ID santri').fill('S002')
  await manual.getByLabel('Slot S002').selectOption('R021')
  await manual.getByRole('button', { name: 'Pratinjau penempatan' }).click()
  await expect(manual.getByText('Siap ditambahkan 1')).toBeVisible()
  await manual.getByRole('button', { name: 'Batal' }).click()

  await page.getByRole('button', { name: 'Salin komitmen semester sebelumnya' }).click()
  const copy = page.getByRole('dialog', { name: 'Salin komitmen semester sebelumnya' })
  await expect(copy.getByLabel('Semester sumber')).toHaveValue('2026-GENAP')
  await copy.getByLabel('Sisakan tempat untuk pilihan mandiri').selectOption('S001')
  await copy.getByLabel('Cari nama atau ID santri').fill('S001')
  await expect(copy.getByLabel('Kecualikan S001')).toBeChecked()
  await copy.getByRole('button', { name: 'Pratinjau penempatan' }).click()
  await expect(copy.getByText('Siap ditambahkan 97')).toBeVisible()
  await expect(copy.getByText(/Satu tempat tersedia pada R021/)).toBeVisible()
  const confirm = copy.getByRole('button', { name: 'Konfirmasi penempatan' })
  await expect(confirm).toBeDisabled()
  await copy.getByLabel('Alasan penempatan').fill('Penempatan sintetis untuk demonstrasi akademik')
  await confirm.click()
  await expect(page.getByText(/97 komitmen ditambahkan pada UI-BULK-COMMIT/)).toBeVisible()
  await expect(page.getByText('Tanpa komitmen 1', { exact: true })).toBeVisible()
  await expect(page.getByText('Penempatan Pengurus', { exact: true }).first()).toBeVisible()

  const context = await browser.newContext()
  try {
    const student = await context.newPage()
    await login(student, false)
    await student.goto('/santri/komitmen')
    await student.getByLabel('Semester komitmen').selectOption('UI-BULK-COMMIT')
    const saturday = student.locator('.commitment-day').filter({ has: student.getByRole('heading', { name: 'Sabtu' }) })
    await saturday.locator('.commitment-slot').filter({ hasText: 'Pagi' })
      .getByRole('button', { name: 'Pilih jadwal' }).click()
    const consent = student.getByRole('dialog', { name: 'Konfirmasi komitmen' })
    await consent.getByRole('checkbox').check()
    await consent.getByRole('button', { name: 'Ya, Saya Berkomitmen' }).click()
    await expect(student.getByText('Komitmen disetujui.')).toBeVisible()
  } finally {
    await context.close()
  }
  await page.reload()
  await page.getByLabel('Semester operasional').selectOption('UI-BULK-COMMIT')
  await expect(page.getByText('Dengan komitmen 98', { exact: true })).toBeVisible()
})
