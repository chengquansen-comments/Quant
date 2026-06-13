const PREFERENCE_KEY_PREFIX = 'quantsaas:ui:'

export function loadPreference<T>(
  key: string,
  fallback: T,
  normalize: (value: unknown, fallback: T) => T = (value) => value as T,
) {
  const storage = getLocalStorage()
  if (!storage) {
    return fallback
  }

  const raw = storage.getItem(`${PREFERENCE_KEY_PREFIX}${key}`)
  if (!raw) {
    return fallback
  }

  try {
    return normalize(JSON.parse(raw) as unknown, fallback)
  } catch {
    return fallback
  }
}

export function savePreference<T>(key: string, value: T) {
  const storage = getLocalStorage()
  if (!storage) {
    return
  }

  try {
    storage.setItem(`${PREFERENCE_KEY_PREFIX}${key}`, JSON.stringify(value))
  } catch {
    // Ignore quota and private-mode failures; preferences should never block the UI.
  }
}

export function isPreferenceRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function getLocalStorage() {
  if (typeof window === 'undefined') {
    return null
  }

  try {
    return window.localStorage
  } catch {
    return null
  }
}
