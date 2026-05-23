import { create } from 'zustand'

export type AuthUser = {
  id: number
  email: string
  role: string
  subscription_plan?: string
  instance_quota?: number
  is_active?: boolean
}

type AuthState = {
  token: string | null
  user: AuthUser | null
  loading: boolean
  login: (token: string, user: AuthUser) => void
  logout: () => void
  setUser: (user: AuthUser | null) => void
  setLoading: (loading: boolean) => void
}

const storedToken = localStorage.getItem('qs_token')

export const useAuthStore = create<AuthState>((set) => ({
  token: storedToken,
  user: null,
  loading: Boolean(storedToken),
  login: (token, user) => {
    localStorage.setItem('qs_token', token)
    set({ token, user, loading: false })
  },
  logout: () => {
    localStorage.removeItem('qs_token')
    set({ token: null, user: null, loading: false })
  },
  setUser: (user) => set({ user }),
  setLoading: (loading) => set({ loading }),
}))
