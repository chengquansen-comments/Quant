import { createContext, useContext, useEffect, useMemo } from 'react'

import { getMe } from '../shared/services/auth'
import { useAuthStore, type AuthUser } from '../stores/authStore'

type AuthContextValue = {
  user: AuthUser | null
  loading: boolean
  login: (token: string, user: AuthUser) => void
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const user = useAuthStore((state) => state.user)
  const token = useAuthStore((state) => state.token)
  const loading = useAuthStore((state) => state.loading)
  const setLoading = useAuthStore((state) => state.setLoading)
  const login = useAuthStore((state) => state.login)
  const logout = useAuthStore((state) => state.logout)
  const setUser = useAuthStore((state) => state.setUser)

  useEffect(() => {
    let cancelled = false

    async function restore() {
      if (!token) {
        setLoading(false)
        return
      }
      setLoading(true)
      try {
        const response = await getMe()
        if (!cancelled) {
          setUser(response.user)
        }
      } catch {
        if (!cancelled) {
          logout()
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    void restore()
    return () => {
      cancelled = true
    }
  }, [logout, setLoading, setUser, token])

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, logout }),
    [loading, login, logout, user],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}
