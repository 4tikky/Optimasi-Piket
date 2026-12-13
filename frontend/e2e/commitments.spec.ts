import { expect, test, type Page } from '@playwright/test'

async function login(page: Page, role: 'admin' | 'student') {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill(role === 'admin' ? 'pengurus@piketopt.test' : 's001@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(
    (role === 'admin' ? process.env.PIKETOPT_DEMO_ADMIN : process.env.PIKETOPT_DEMO_STUDENT)!,
  )
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(role === 'admin' ? /\/pengurus$/ : /\/santri$/)
}

async function adminSetup(page: Page) {
  await page.evaluate(async () => {
    const key = Object.keys(localStorage).find((name) => name.startsWith('sb-') && name.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    for (const [method, path, body] of [
      ['POST', '/semesters', { id: 'UJI-KOMITMEN', starts: '2026-02-02', ends: '2026-03-01' }],
      ['PUT', '/semesters/UJI-KOMITMEN/memberships', { student_id: 'S001' }],
      ['PUT', '/semesters/UJI-KOMITMEN/commitment-period', { open: true }],
    ] as const) {
      const response = await fetch('/api/v1' + path, {
        method, headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!response.ok) throw Error('Pengaturan fixture gagal dengan HTTP ' + response.status)
    }
  })
}

async function shot(page: Page, name: string) {
  await page.screenshot({ path: `${process.env.PIKETOPT_SCREENSHOT_DIR ?? '../results/phase6_3c_1_1/screenshots'}/${name}.png`, animations: 'disabled' })
}

test('semester persiapan, matriks per kelompok, komitmen langsung, dan bantuan', async ({ page, browser }) => {
  await login(page, 'admin')
  await adminSetup(page)
  await page.goto('/pengurus/data')
  await page.getByRole('button', { name: 'Semester', exact: true }).click()
  await expect(page.getByText('UJI-KOMITMEN', { exact: true }).last()).toBeVisible()
  await shot(page, 'semester-management')
  await page.goto('/pengurus/komitmen')
  await expect(page.getByRole('heading', { name: 'Komitmen AB — Ndalem Ibu' })).toBeVisible()
  await shot(page, 'admin-matrix-ab')
  await page.getByRole('button', { name: 'Komitmen DS — Ndalem Umi' }).click()
  await expect(page.getByRole('heading', { name: 'Komitmen DS — Ndalem Umi' })).toBeVisible()
  await shot(page, 'admin-matrix-ds')
  await page.getByLabel('Semester operasional').selectOption('UJI-KOMITMEN')
  await page.getByRole('button', { name: 'Pengaturan slot' }).first().click()
  const capacity = page.getByRole('dialog', { name: 'Pengaturan kapasitas slot' })
  await capacity.getByLabel('Kapasitas khusus (kosong mengikuti default)').fill('7')
  await capacity.getByLabel('Alasan').fill('Fixture kapasitas komitmen')
  await shot(page, 'slot-capacity')
  await capacity.getByRole('button', { name: 'Simpan pengaturan' }).click()
  await expect(capacity).toBeHidden()

  const studentContext = await browser.newContext({ viewport: { width: 390, height: 900 } })
  const student = await studentContext.newPage()
  await login(student, 'student')
  await student.goto('/santri/komitmen')
  await student.getByLabel('Semester komitmen').selectOption('UJI-KOMITMEN')
  await expect(student.getByRole('heading', { name: /Komitmen (AB|DS) — Ndalem/ })).toBeVisible()
  await shot(student, 'student-matrix-mobile')
  await student.getByRole('button', { name: 'Pilih jadwal' }).first().click()
  const consent = student.getByRole('dialog', { name: 'Konfirmasi komitmen' })
  await expect(consent.getByRole('button', { name: 'Ya, Saya Berkomitmen' })).toBeDisabled()
  await consent.getByRole('checkbox').check()
  await shot(student, 'commitment-consent')
  await consent.getByRole('button', { name: 'Ya, Saya Berkomitmen' }).click()
  await expect(student.getByText('Komitmen disetujui.')).toBeVisible()
  await expect(student.getByText('Disetujui', { exact: true })).toBeVisible()
  for (const width of [360, 390, 768, 1024, 1440]) {
    await student.setViewportSize({ width, height: 900 })
    await expect.poll(() => student.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
  }
  await student.setViewportSize({ width: 390, height: 900 })
  await student.getByRole('button', { name: 'Ajukan Bantuan Penempatan' }).click()
  const assistance = student.getByRole('dialog', { name: 'Ajukan Bantuan Penempatan' })
  await assistance.getByLabel('Sabtu').check()
  await assistance.getByLabel('Pagi').check()
  await assistance.getByLabel('Kendala jadwal').fill('Bentrok jadwal kuliah sintetis')
  await shot(student, 'placement-form')
  await assistance.getByRole('button', { name: 'Kirim permintaan' }).click()
  await expect(student.getByText('Menunggu penanganan')).toBeVisible()
  await page.reload()
  await page.getByLabel('Semester operasional').selectOption('UJI-KOMITMEN')
  await expect(page.getByText('Bentrok jadwal kuliah sintetis')).toBeVisible()
  await shot(page, 'placement-inbox')
  await page.getByRole('button', { name: 'Selesai', exact: true }).click()
  const handling = page.getByRole('dialog', { name: 'Tanggapi bantuan penempatan' })
  await handling.getByLabel('Alasan').fill('Pilihan jadwal sudah dikonfirmasi')
  await handling.getByRole('button', { name: 'Simpan keputusan' }).click()
  await expect(page.getByText('Pilihan jadwal sudah dikonfirmasi')).toBeVisible()
  await studentContext.close()
})

test('edit kompleks menampilkan semester dan slot yang harus diselesaikan', async ({ page }) => {
  await login(page, 'admin')
  await page.evaluate(async () => {
    const key = Object.keys(localStorage).find((name) => name.startsWith('sb-') && name.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    const semester = '/semesters/UJI-KONFLIK'
    for (const [method, path, body] of [
      ['POST', '/students', { id: 'UJI-PINDAH', complex_id: 'AB Atas' }],
      ['POST', '/semesters', { id: 'UJI-KONFLIK', starts: '2026-02-02', ends: '2026-03-01' }],
      ['PUT', semester + '/memberships', { student_id: 'UJI-PINDAH' }],
      ['PUT', semester + '/commitments/manual', { student_id: 'UJI-PINDAH', slot_id: 'R001', reason: 'Fixture lokal' }],
    ] as const) {
      const response = await fetch('/api/v1' + path, {
        method, headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!response.ok) throw Error('Pengaturan fixture gagal dengan HTTP ' + response.status)
    }
  })
  await page.goto('/pengurus/data')
  await page.getByLabel('Cari ID atau nama santri').fill('UJI-PINDAH')
  await page.getByRole('row').filter({ hasText: 'UJI-PINDAH' }).getByRole('button', { name: 'Ubah' }).click()
  const editor = page.getByRole('dialog', { name: 'Ubah santri' })
  await editor.getByLabel('Kompleks').selectOption('DS Atas')
  await editor.getByRole('button', { name: 'Simpan' }).click()
  await expect(editor.getByRole('alert')).toContainText('Semester UJI-KONFLIK masih memiliki komitmen slot R001')
})
