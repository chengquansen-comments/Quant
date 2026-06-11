import { useSystemStatusStore } from '../../stores/systemStatusStore'

export type AppFeature = 'dashboard' | 'strategies' | 'agents' | 'risk' | 'evolution' | 'backtesting' | 'research' | 'settings'

export function hasFeature(feature: AppFeature): boolean {
  const status = useSystemStatusStore.getState().status
  if (status?.features?.length) {
    return status.features.includes(feature)
  }
  if (!status?.app_role) {
    return feature !== 'backtesting' && feature !== 'evolution' && feature !== 'risk'
  }
  if (status.app_role === 'lab' || status.app_role === 'dev') {
    return true
  }
  return feature !== 'backtesting' && feature !== 'evolution' && feature !== 'risk'
}
