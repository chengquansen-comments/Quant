import type { LucideIcon } from 'lucide-react'
import { Bot, Boxes, Gauge, LayoutDashboard, ListChecks, Radar, Settings, TestTubeDiagonal, Waypoints } from 'lucide-react'

import type { AppFeature } from './features'

export type NavItem = {
  to: string
  labelKey: string
  icon: LucideIcon
  placement?: 'main' | 'footer'
  feature?: AppFeature
  end?: boolean
}

export const navItems: NavItem[] = [
  { to: '/', labelKey: 'nav.dashboard', icon: LayoutDashboard, feature: 'dashboard', end: true },
  { to: '/templates', labelKey: 'nav.templates', icon: Waypoints, feature: 'strategies' },
  { to: '/instances', labelKey: 'nav.instances', icon: Gauge, feature: 'strategies' },
  { to: '/evolution', labelKey: 'nav.evolution', icon: TestTubeDiagonal, feature: 'strategies' },
  { to: '/agents', labelKey: 'nav.agents', icon: Bot, feature: 'agents' },
  { to: '/backtesting', labelKey: 'nav.backtesting', icon: TestTubeDiagonal, feature: 'backtesting' },
  { to: '/research/hkipo', labelKey: 'nav.hkipoResearch', icon: Radar, feature: 'research', end: true },
  { to: '/research/hkipo/models', labelKey: 'nav.hkipoModels', icon: Boxes, feature: 'research', end: true },
  { to: '/research/hkipo/live', labelKey: 'nav.hkipoLive', icon: ListChecks, feature: 'research', end: true },
  { to: '/settings', labelKey: 'nav.settings', icon: Settings, placement: 'footer', feature: 'settings' },
]
