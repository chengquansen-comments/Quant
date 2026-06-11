import { useAuthStore } from '../../stores/authStore'

export class ApiRequestError extends Error {
  status: number

  constructor(
    message: string,
    status: number,
  ) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = useAuthStore.getState().token
  const headers = new Headers(init?.headers)
  headers.set('Accept', 'application/json')
  if (!(init?.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(path, {
    ...init,
    cache: 'no-store',
    headers,
  })

  if (response.status === 401) {
    useAuthStore.getState().logout()
    window.location.assign('/login')
    throw new ApiRequestError('Unauthorized', 401)
  }

  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new ApiRequestError(payload.error ?? 'Request failed', response.status)
  }
  return payload as T
}
