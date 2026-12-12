import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { vi, it, expect, beforeEach } from 'vitest'

const mock = vi.hoisted(() => ({
  callback: undefined as ((event: string, session: unknown) => void) | undefined,
  login: vi.fn(),
  logout: vi.fn(),
  unsubscribe: vi.fn(),
  request: vi.fn(),
  setAccessToken: vi.fn(),
}))
vi.mock('@supabase/supabase-js', () => ({
  createClient: () => ({
    auth: {
      onAuthStateChange: (callback: typeof mock.callback) => {
        mock.callback = callback
        return { data: { subscription: { unsubscribe: mock.unsubscribe } } }
      },
      signInWithPassword: mock.login,
      signOut: mock.logout,
    },
  }),
}))
vi.mock('../src/api/client', async (importOriginal) => {
  const original = await importOriginal<typeof import('../src/api/client')>()
  return { ...original, request: mock.request, setAccessToken: mock.setAccessToken }
})
const profile = { role: 'STUDENT', subject: 'synthetic', student_id: 'S001' }
beforeEach(() => {
  vi.clearAllMocks()
  vi.stubEnv('VITE_SUPABASE_URL', 'http://127.0.0.1:54321')
  vi.stubEnv('VITE_SUPABASE_PUBLISHABLE_KEY', 'client-value')
})
it('mengambil peran sesi dari API dan mengabaikan metadata token', async () => {
  // Auth reads public build variables on import. Exercise the module under an explicit test configuration.
  vi.resetModules()
  const { AuthProvider: Provider, useAuth: useFixtureAuth } = await import('../src/auth')
  function View() {
    const auth = useFixtureAuth()
    return <span>{auth.loading ? 'Memuat' : (auth.profile?.role ?? 'Tidak masuk')}</span>
  }
  mock.request.mockResolvedValue(profile)
  const cache = new QueryClient()
  render(
    <QueryClientProvider client={cache}>
      <Provider>
        <View />
      </Provider>
    </QueryClientProvider>,
  )
  expect(screen.getByText('Memuat')).toBeVisible()
  mock.callback?.('INITIAL_SESSION', {
    access_token: 'fixture-session',
    user: { id: 'synthetic', user_metadata: { role: 'ADMIN' } },
  })
  await waitFor(() => expect(screen.getByText('STUDENT')).toBeVisible())
  expect(mock.request).toHaveBeenCalledWith('/me', expect.objectContaining({ token: 'fixture-session' }))
})
