import { createClient, type Session } from '@supabase/supabase-js'
import { useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { request, setAccessToken } from './api/client'
import type { Profile } from './api/types'

const configured = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
const origin = configured === 'same-origin' && import.meta.env.DEV ? location.origin : configured
const supabase = origin && key ? createClient(origin, key) : null
type Auth = {
  profile: Profile | null
  loading: boolean
  error: string
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
}
const Context = createContext<Auth | null>(null)
export function AuthProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loading, setLoading] = useState(Boolean(supabase))
  const [error, setError] = useState('')
  const cache = useQueryClient()
  useEffect(() => {
    if (!supabase) return
    let alive = true
    let revision = 0
    let subject: string | null = null
    let controller: AbortController | undefined
    const update = (session: Session | null) => {
      const current = ++revision
      controller?.abort()
      const next = session?.user.id ?? null
      if (next !== subject) {
        cache.clear()
        setProfile(null)
      }
      const changed = next !== subject
      subject = next
      setAccessToken(session?.access_token ?? null)
      if (!session) {
        setLoading(false)
        return
      }
      if (changed) setLoading(true)
      const signal = (controller = new AbortController()).signal
      void request<Profile>('/me', { token: session.access_token, signal })
        .then((data) => {
          if (!alive || current !== revision) return
          if (data.role !== 'ADMIN' && data.role !== 'STUDENT')
            throw new Error('Peran akun tidak tersedia.')
          setProfile(data)
          setError('')
        })
        .catch((err: Error) => {
          if (alive && current === revision) {
            setProfile(null)
            setError(err.message)
          }
        })
        .finally(() => {
          if (alive && current === revision) setLoading(false)
        })
    }
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => update(session))
    const expired = () => {
      setProfile(null)
      setError('Sesi telah berakhir. Silakan masuk kembali.')
      void supabase.auth.signOut({ scope: 'local' })
    }
    window.addEventListener('piketopt-session-invalid', expired)
    return () => {
      alive = false
      controller?.abort()
      subscription.unsubscribe()
      window.removeEventListener('piketopt-session-invalid', expired)
    }
  }, [cache])
  const login = async (email: string, password: string) => {
    if (!supabase) throw new Error('Konfigurasi Supabase belum tersedia.')
    setError('')
    const response = await supabase.auth.signInWithPassword({ email, password })
    if (response.error) throw new Error('Tidak dapat masuk. Periksa alamat email dan kata sandi.')
  }
  const logout = async () => {
    setAccessToken(null)
    setProfile(null)
    setError('')
    cache.clear()
    if (supabase) await supabase.auth.signOut({ scope: 'local' })
  }
  return <Context.Provider value={{ profile, loading, error, login, logout }}>{children}</Context.Provider>
}
export function useAuth() {
  const auth = useContext(Context)
  if (!auth) throw new Error('Auth provider is missing')
  return auth
}
