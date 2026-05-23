import { apiFetch } from './http'
import type { AuthUser } from '../../stores/authStore'

export type AuthResponse = {
  token: string
  user: AuthUser
}

export function loginRequest(email: string, password: string) {
  return apiFetch<AuthResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function registerRequest(email: string, password: string) {
  return apiFetch<AuthResponse>('/api/v1/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  })
}

export function getMe() {
  return apiFetch<{ user: AuthUser }>('/api/v1/auth/me')
}
