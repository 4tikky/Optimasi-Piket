import { describe, it, expect, vi, afterEach } from 'vitest'
import { apiError, queryPath, request, setAccessToken } from '../src/api/client'
import { canChoose } from '../src/management'
import { roleHome } from '../src/app'
afterEach(() => {
  vi.unstubAllGlobals()
  setAccessToken(null)
})
describe('Kontrak API', () => {
  it('menyandikan filter, mengabaikan nilai kosong, dan menjaga offset 0', () =>
    expect(queryPath('/schedules', { semester_id: 'A & B', offset: 0, kind: '' })).toBe(
      '/schedules?semester_id=A+%26+B&offset=0',
    ))
  it('menyimpan kode konflik dan mengganti detail kesalahan server', () => {
    expect(
      apiError(409, { error: { code: 'STALE_PREVIEW', message: 'Buat pratinjau baru.' } }),
    ).toMatchObject({ code: 'STALE_PREVIEW', message: 'Buat pratinjau baru.' })
    expect(apiError(500, { error: { message: 'internal private stack' } }).message).not.toMatch('private')
  })
  it('mengirim Bearer dan idempotency key, serta tidak mengulang mutasi', async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ error: { code: 'STALE_DRAFT', message: 'Input berubah.' } }), {
          status: 409,
        }),
      )
    vi.stubGlobal('fetch', fetch)
    setAccessToken('synthetic-test-value')
    await expect(
      request('/optimization/regular', { method: 'POST', key: 'suite-key', body: { seed: 42 } }),
    ).rejects.toMatchObject({ status: 409 })
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(fetch.mock.calls[0][1].headers.get('Authorization')).toBe('Bearer synthetic-test-value')
    expect(fetch.mock.calls[0][1].headers.get('Idempotency-Key')).toBe('suite-key')
  })
})
it('memisahkan rute peran dan melarang slot penuh atau periode tutup', () => {
  expect(roleHome('ADMIN')).toBe('/pengurus')
  expect(roleHome('STUDENT')).toBe('/santri')
  const slot = {
    id: 'SLOT',
    remaining: 0,
    payload: { hari: 'Senin', jam: '07:00', lokasi: 'Ndalem Ibu', shift: 'Pagi' },
  }
  expect(canChoose(true, slot)).toBe(false)
  expect(canChoose(false, { ...slot, remaining: 1 })).toBe(false)
  expect(canChoose(true, { ...slot, remaining: 1 })).toBe(true)
})
it('membedakan sesi 401 dari konflik data tanpa mereset peran pada 403', async () => {
  const listener = vi.fn()
  window.addEventListener('piketopt-session-invalid', listener)
  setAccessToken('fixture-access')
  try {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ error: { code: 'ADMIN_REQUIRED' } }), { status: 403 }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ error: { code: 'INVALID_TOKEN' } }), { status: 401 }),
      )
    vi.stubGlobal('fetch', fetch)
    await expect(request('/dashboard/admin')).rejects.toMatchObject({ code: 'ADMIN_REQUIRED' })
    expect(listener).not.toHaveBeenCalled()
    await expect(request('/me')).rejects.toMatchObject({ code: 'INVALID_TOKEN' })
    expect(listener).toHaveBeenCalledTimes(1)
  } finally {
    window.removeEventListener('piketopt-session-invalid', listener)
  }
})
