import { expect, test, type Page } from '@playwright/test'

async function openAdmin(page: Page) {
  await page.goto('/masuk')
  await page.getByLabel('Email', { exact: true }).fill('pengurus@piketopt.test')
  await page.getByLabel('Kata sandi', { exact: true }).fill(process.env.PIKETOPT_DEMO_ADMIN!)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
  await expect(page).toHaveURL(/\/pengurus$/)
}

test('dasbor memakai satu permintaan awal dan tetap menerima pilihan minggu', async ({ page }) => {
  const overviewRequests: string[] = []
  page.on('requestfinished', (request) => {
    const url = new URL(request.url())
    if (url.pathname === '/api/v1/dashboard/admin') overviewRequests.push(url.search)
  })

  await openAdmin(page)
  const week = page.getByRole('combobox', { name: 'Minggu operasional' })
  await expect(week).toHaveValue('5')
  await expect(page.getByText('Santri aktif', { exact: true })).toBeVisible()
  expect(overviewRequests).toEqual([''])

  const explicit = page.waitForResponse((response) => {
    const url = new URL(response.url())
    return url.pathname === '/api/v1/dashboard/admin' && url.searchParams.get('week') === '6'
  })
  await week.selectOption('6')
  expect((await explicit).status()).toBe(404)
  await expect(page.getByRole('alert')).toBeVisible()

  await week.selectOption('')
  await expect(week).toHaveValue('5')
  await expect(page.getByText('Santri aktif', { exact: true })).toBeVisible()
  expect(overviewRequests).toEqual(['', '?week=6'])
})

test('tabel arsip dan grafik analitik tidak membuat halaman meluber', async ({ page }) => {
  await openAdmin(page)
  await page.goto('/pengurus/riset')
  const table = page.locator('.research-text table').first()
  await expect(table).toBeVisible()

  for (const width of [360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBe(width)
  }
  await page.setViewportSize({ width: 390, height: 900 })
  expect(await table.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true)
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/pengurus/analitik')
  await expect(page.locator('.chart .recharts-surface').first()).toBeVisible()
  await page.setViewportSize({ width: 360, height: 900 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360)
})
