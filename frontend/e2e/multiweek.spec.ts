import { expect, test, type Page } from '@playwright/test'

async function prepare(page: Page, restore = false) {
  await page.evaluate(async (restore) => {
    const key = Object.keys(localStorage).find((name) => name.startsWith('sb-') && name.endsWith('-auth-token'))!
    const { access_token } = JSON.parse(localStorage.getItem(key)!)
    async function api(method: string, path: string, body?: unknown) {
      const response = await fetch('/api/v1' + path, {
        method,
        headers: { Authorization: 'Bearer ' + access_token, 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
      })
      if (!response.ok) throw Error(path + ' HTTP ' + response.status)
      return await response.json()
    }
    if (restore) return api('POST', '/semesters/2026-GENAP/activate')
    const term = '/semesters/UJI-DRAF'
    const reason = 'Fixture browser beberapa minggu'
    await api('POST', '/semesters', { id: 'UJI-DRAF', starts: '2026-02-02', ends: '2026-03-01', active: true })
    await api('PUT', term + '/memberships', { student_id: 'S001' })
    const person = await api('GET', '/students/S001')
    const complexes = await api('GET', '/complexes')
    const group = complexes.items.find((value: { id: string }) => value.id === person.complex_id).duty_group
    const matrix = await api('GET', term + '/commitments/matrix?group=' + group)
    await api('PUT', term + '/commitments/manual', { student_id: 'S001', slot_id: matrix.items[0].id, reason })
    for (const week of [1, 2, 4]) {
      const path = term + '/weeks/' + week
      await api('POST', path + '/initialize', { confirmed: true })
      const data = await api('GET', path)
      await api('PUT', path, {
        demand: data.demand.map((row: { slot_id: string; kebutuhan_petugas: number }) => ({ slot_id: row.slot_id, workers: row.kebutuhan_petugas })),
        availability: data.availability, participants: data.participants, merges: data.merges,
        tasks: data.tasks.map((row: Record<string, unknown>) => ({ task_id: row.tugas_id, capacity: row.kapasitas_aktual,
          status: row.status_tugas, weight: row.bobot_beban_aktual, reason: row.persetujuan_pengurus })),
      })
    }
  }, restore)
}

test('draf beberapa minggu menangani minggu kosong dan publikasi independen', async ({ page, request }) => {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill('pengurus@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(process.env.PIKETOPT_DEMO_ADMIN!)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(/\/pengurus$/)
  await prepare(page)
  try {
    await page.goto('/pengurus/reguler')
    await expect(page.getByLabel('Minggu operasional')).toHaveValue('1')
    await page.getByRole('button', { name: 'Periksa kelayakan' }).click()
    await expect(page.getByRole('columnheader', { name: 'Kekurangan calon' })).toBeVisible()
    await page.screenshot({ path: '../results/phase6_3c_1_1/screenshots/regular-shortages.png', animations: 'disabled' })
    await page.getByLabel('Alasan jika menyetujui kekurangan petugas').fill('Gladi operasional terbatas')
    await page.getByRole('button', { name: 'Buat draf beberapa minggu' }).click()
    await expect(page.getByRole('button', { name: 'Buka draf minggu 4' })).toBeVisible({ timeout: 60000 })
    await expect(page.getByText('Input belum disiapkan', { exact: true })).toBeVisible()
    await expect(page.getByText('0 aktual · 1 proyeksi', { exact: true })).toBeVisible()
    await expect(page.getByText('0 aktual · 2 proyeksi', { exact: true })).toBeVisible()
    await page.screenshot({ path: '../results/phase6_3c_1_1/screenshots/multiweek-drafts.png', animations: 'disabled' })
    await page.getByRole('button', { name: 'Buka draf minggu 2' }).click()
    await expect(page.getByRole('button', { name: 'Terbitkan jadwal' })).toBeEnabled()
    const matrix = page.getByRole('table').filter({ has: page.getByRole('columnheader', { name: 'Lokasi dan shift' }) })
    await expect(matrix.getByText('Ndalem Ibu').first()).toBeVisible()
    await expect(matrix.getByText('Ndalem Umi').first()).toBeVisible()
    await expect(matrix.getByText('Minggu', { exact: true })).toHaveCount(0)
    await page.screenshot({ path: '../results/phase6_3c_1_1/screenshots/regular-matrix.png', animations: 'disabled' })
    await page.getByRole('button', { name: 'Terbitkan jadwal' }).click()
    const publish = page.getByRole('dialog', { name: 'Terbitkan jadwal' })
    await publish.getByLabel('Alasan').fill('Publikasi minggu kedua fixture')
    await publish.getByRole('button', { name: 'Konfirmasi penerbitan' }).click()
    await expect(page.getByText('Jadwal berhasil diterbitkan')).toBeVisible()
    await page.getByRole('button', { name: 'Buka draf minggu 4' }).click()
    await expect(page.getByText('Minggu 3 belum memiliki jadwal yang dapat dipakai sebagai proyeksi.')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Terbitkan jadwal' })).toBeEnabled()

    const clock = await request.post('http://127.0.0.1:8764/__fixture/clock', {
      data: { at: '2026-01-31T10:00:00+07:00' },
      headers: { 'X-Fixture-Key': process.env.PIKETOPT_E2E_CONTROL! },
    })
    expect(clock.ok()).toBeTruthy()
    const [regenerated] = await Promise.all([
      page.waitForResponse((response) =>
        response.url().endsWith('/optimization/regular') && response.request().method() === 'POST',
        { timeout: 25000 },
      ),
      page.getByRole('button', { name: 'Buat draf Piket Reguler' }).click({ timeout: 10000 }),
    ])
    expect((await regenerated.json()).status).toBe('COMPLETED')
    await page.getByRole('button', { name: 'Buka draf minggu 4' }).click({ timeout: 10000 })
    await expect(page.getByRole('button', { name: 'Terbitkan jadwal' })).toBeDisabled()
    await expect(page.getByText(/Input atau proyeksi minggu sebelumnya berubah/)).toBeVisible()
  } finally {
    await prepare(page, true)
  }
})

test('pengurus menarik publikasi secara mundur dan tetap dapat membuka riwayat', async ({ page }) => {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill('pengurus@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(process.env.PIKETOPT_DEMO_ADMIN!)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(/\/pengurus$/)
  await prepare(page)
  try {
    await page.goto('/pengurus/reguler')
    await expect(page.getByLabel('Minggu operasional')).toHaveValue('1')
    await page.getByLabel('Alasan jika menyetujui kekurangan petugas').fill('Gladi penarikan publikasi')
    await page.getByRole('button', { name: 'Buat draf beberapa minggu' }).click()
    await expect(page.getByRole('button', { name: 'Buka draf minggu 4' })).toBeVisible({ timeout: 60000 })

    for (const week of [1, 2]) {
      await page.getByRole('button', { name: `Buka draf minggu ${week}` }).click()
      await page.getByRole('button', { name: 'Terbitkan jadwal' }).click()
      const publish = page.getByRole('dialog', { name: 'Terbitkan jadwal' })
      await publish.getByLabel('Alasan').fill('Publikasi untuk uji penarikan')
      await publish.getByRole('button', { name: 'Konfirmasi penerbitan' }).click()
      await expect(page.getByText('Jadwal berhasil diterbitkan.')).toBeVisible()
    }
    await page.getByRole('button', { name: 'Buka draf minggu 1' }).click()
    await expect(page.getByRole('button', { name: 'Tarik Publikasi', exact: true })).toBeDisabled()
    await expect(page.getByText(/Tarik publikasi Reguler minggu 2 terlebih dahulu/)).toBeVisible()

    for (const week of [2, 1]) {
      await page.getByRole('button', { name: `Buka draf minggu ${week}` }).click()
      await page.getByRole('button', { name: 'Tarik Publikasi', exact: true }).click()
      const dialog = page.getByRole('dialog', { name: 'Tarik Publikasi' })
      await expect(dialog.getByText(/Riwayat versi tetap tersedia/)).toBeVisible()
      const confirm = dialog.getByRole('button', { name: 'Ya, tarik publikasi' })
      await expect(confirm).toBeDisabled()
      await dialog.getByLabel('Alasan').fill('Buat ulang jadwal dengan rotasi terbaru')
      await confirm.click()
      await expect(page.getByText(/Publikasi berhasil ditarik/)).toBeVisible()
      await expect(page.getByText('Publikasi ditarik', { exact: true }).last()).toBeVisible()
      await expect(page.getByRole('button', { name: 'Terbitkan jadwal' })).toHaveCount(0)
    }
    await page.getByRole('button', { name: 'Riwayat versi' }).click()
    await expect(page.getByRole('button', { name: 'Versi 1' })).toBeVisible()
  } finally {
    await prepare(page, true)
  }
})
