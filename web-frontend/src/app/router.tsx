import { lazy, Suspense } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  Bot,
  FlaskConical,
  LogOut,
  Orbit,
  Settings,
} from 'lucide-react'

import { LoginPage } from '../features/auth/LoginPage'
import { RegisterPage } from '../features/auth/RegisterPage'
import { useI18n } from '../i18n/I18nProvider'
import { hasFeature } from '../shared/config/features'
import { type NavItem, navItems } from '../shared/config/navigation'
import { Card } from '../shared/ui/Card'
import { getSystemStatus } from '../shared/services/system'
import { useAuth } from './AuthProvider'
import { AppBackground } from './shell/AppBackground'
import { AuthScaffold } from './shell/AuthScaffold'
import { useSystemStatusStore } from '../stores/systemStatusStore'

const AgentsPage = lazy(() => import('../features/agents/AgentsPage').then((module) => ({ default: module.AgentsPage })))
const BacktestingPage = lazy(() => import('../features/backtesting/BacktestingPage').then((module) => ({ default: module.BacktestingPage })))
const DashboardPage = lazy(() => import('../features/dashboard/DashboardPage').then((module) => ({ default: module.DashboardPage })))
const EvolutionPage = lazy(() => import('../features/strategies/EvolutionPage').then((module) => ({ default: module.EvolutionPage })))
const HKIPOLiveComparisonPage = lazy(() => import('../features/research/HKIPOLiveComparisonPage').then((module) => ({ default: module.HKIPOLiveComparisonPage })))
const HKIPOModelsPage = lazy(() => import('../features/research/HKIPOModelsPage').then((module) => ({ default: module.HKIPOModelsPage })))
const HKIPOResearchPage = lazy(() => import('../features/research/HKIPOResearchPage').then((module) => ({ default: module.HKIPOResearchPage })))
const ShortTCNResearchPage = lazy(() => import('../features/research/ShortTCNResearchPage').then((module) => ({ default: module.ShortTCNResearchPage })))
const InstanceCreatePage = lazy(() => import('../features/strategies/InstanceCreatePage').then((module) => ({ default: module.InstanceCreatePage })))
const InstanceListPage = lazy(() => import('../features/strategies/InstanceListPage').then((module) => ({ default: module.InstanceListPage })))
const TemplatesPage = lazy(() => import('../features/strategies/TemplatesPage').then((module) => ({ default: module.TemplatesPage })))
const TrashPage = lazy(() => import('../features/strategies/TrashPage').then((module) => ({ default: module.TrashPage })))

export function AppRouter() {
  return (
    <Routes>
      <Route element={<AuthScaffold />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      <Route element={<AuthGate />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<RouteFallback><DashboardPage /></RouteFallback>} />
          <Route path="/templates" element={<FeatureRoute feature="strategies"><RouteFallback><TemplatesPage /></RouteFallback></FeatureRoute>} />
          <Route path="/instances" element={<FeatureRoute feature="strategies"><RouteFallback><InstanceListPage /></RouteFallback></FeatureRoute>} />
          <Route path="/instances/new" element={<FeatureRoute feature="strategies"><RouteFallback><InstanceCreatePage /></RouteFallback></FeatureRoute>} />
          <Route path="/trash" element={<FeatureRoute feature="strategies"><RouteFallback><TrashPage /></RouteFallback></FeatureRoute>} />
          <Route path="/evolution" element={<FeatureRoute feature="evolution"><RouteFallback><EvolutionPage /></RouteFallback></FeatureRoute>} />
          <Route path="/agents" element={<FeatureRoute feature="agents"><RouteFallback><AgentsPage /></RouteFallback></FeatureRoute>} />
          <Route path="/backtesting" element={<FeatureRoute feature="backtesting"><RouteFallback><BacktestingPage /></RouteFallback></FeatureRoute>} />
          <Route path="/research/shorttcn" element={<FeatureRoute feature="research"><RouteFallback><ShortTCNResearchPage /></RouteFallback></FeatureRoute>} />
          <Route path="/research/hkipo" element={<FeatureRoute feature="research"><RouteFallback><HKIPOResearchPage /></RouteFallback></FeatureRoute>} />
          <Route path="/research/hkipo/models" element={<FeatureRoute feature="research"><RouteFallback><HKIPOModelsPage /></RouteFallback></FeatureRoute>} />
          <Route path="/research/hkipo/live" element={<FeatureRoute feature="research"><RouteFallback><HKIPOLiveComparisonPage /></RouteFallback></FeatureRoute>} />
          <Route path="/settings" element={<SettingsPlaceholder />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function AuthGate() {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="relative min-h-[100dvh] overflow-hidden">
        <AppBackground />
        <div className="relative z-10 flex min-h-[100dvh] items-center justify-center px-6">
          <Card className="px-6 py-5 text-sm text-slate-300">正在恢复会话...</Card>
        </div>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }

  return <Outlet />
}

function RouteFallback({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<Card className="p-5 text-sm text-slate-400">正在加载页面...</Card>}>
      {children}
    </Suspense>
  )
}

function FeatureRoute({
  children,
  feature,
}: {
  children: React.ReactNode
  feature: Parameters<typeof hasFeature>[0]
}) {
  if (!hasFeature(feature)) {
    return <Navigate to="/" replace />
  }
  return <>{children}</>
}

function AppShell() {
  const { t } = useI18n()
  const { user, logout } = useAuth()
  const setStatus = useSystemStatusStore((state) => state.setStatus)
  const status = useSystemStatusStore((state) => state.status)

  useQuery({
    queryKey: ['system-status'],
    queryFn: async () => {
      const data = await getSystemStatus()
      setStatus(data)
      return data
    },
    refetchInterval: 30000,
  })

  const mainItems = navItems.filter((item) => item.placement !== 'footer' && canShowItem(item))
  const footerItems = navItems.filter((item) => item.placement === 'footer' && canShowItem(item))

  return (
    <div className="relative min-h-[100dvh] overflow-hidden bg-transparent">
      <AppBackground />
      <div className="relative z-10 flex min-h-[100dvh]">
        <aside className="flex h-[100dvh] w-16 flex-col border-r border-white/[0.08] bg-[#020617]/95 lg:w-64">
          <div className="flex h-16 items-center gap-3 border-b border-white/5 px-4">
            <div className="rounded-lg border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 p-2">
              <Activity className="h-5 w-5 text-[#2dd4bf]" />
            </div>
            <div className="hidden min-w-0 lg:block">
              <div className="text-sm font-semibold tracking-[0.24em] text-slate-200 uppercase">QuantSaaS</div>
              <div className="text-xs text-slate-500">{t('common.tagline')}</div>
            </div>
          </div>
          <nav className="flex-1 space-y-2 px-2 py-4">
            {mainItems.map((item) => (
              <SidebarLink key={item.to} item={item} />
            ))}
          </nav>
          <div className="space-y-2 border-t border-white/5 px-2 py-4">
            {footerItems.map((item) => (
              <SidebarLink key={item.to} item={item} />
            ))}
          </div>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-16 items-center justify-between gap-4 border-b border-white/[0.08] bg-[#020617]/90 px-4 lg:px-6">
            <div className="flex items-center gap-3 text-sm text-slate-400">
              <TopbarPill
                icon={<Orbit className="h-3.5 w-3.5" />}
                label={t('topbar.apiConfigured')}
                value={status?.api_configured ? t('common.configured') : t('common.notConfigured')}
                tone={status?.api_configured ? 'safe' : 'warn'}
              />
              <TopbarPill
                icon={<Bot className="h-3.5 w-3.5" />}
                label={t('topbar.agent')}
                value={status?.api_connected ? t('common.online') : t('common.offline')}
                tone={status?.api_connected ? 'safe' : 'warn'}
              />
              <TopbarPill
                icon={<FlaskConical className="h-3.5 w-3.5" />}
                label={t('topbar.engine')}
                value={t(`status.${status?.engine_status ?? 'paused'}`)}
                tone={status?.engine_status === 'halted' ? 'danger' : status?.engine_status === 'running' ? 'safe' : 'warn'}
              />
            </div>
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block">
                <div className="text-sm font-medium text-slate-200">{user?.email}</div>
                <div className="text-xs uppercase tracking-[0.24em] text-slate-500">{user?.role}</div>
              </div>
              <button
                className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/4 px-3 py-2 text-sm text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
                onClick={logout}
                type="button"
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">{t('common.logout')}</span>
              </button>
            </div>
          </header>
          <main className="custom-scrollbar min-h-0 flex-1 overflow-y-auto p-4 lg:p-6">
            <div className="mx-auto max-w-[1800px]">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </div>
  )
}

function SidebarLink({ item }: { item: NavItem }) {
  const { t } = useI18n()
  const Icon = item.icon

  return (
    <NavLink
      end={item.end}
      to={item.to}
      className={({ isActive }) =>
        [
          'group flex items-center gap-3 rounded-lg border px-3 py-3 transition duration-150',
          isActive
            ? 'border-[#2dd4bf]/10 bg-[#2dd4bf]/[0.06] text-[#2dd4bf] shadow-[inset_0_0_18px_rgba(45,212,191,0.08)]'
            : 'border-transparent text-slate-500 hover:border-white/6 hover:bg-white/[0.03] hover:text-slate-200',
        ].join(' ')
      }
    >
      <Icon className="h-5 w-5 shrink-0" />
      <span className="hidden truncate text-sm font-medium lg:inline">{t(item.labelKey)}</span>
    </NavLink>
  )
}

function TopbarPill({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode
  label: string
  value: string
  tone: 'safe' | 'warn' | 'danger'
}) {
  const toneMap = {
    safe: 'border-emerald-500/20 text-emerald-300',
    warn: 'border-amber-500/20 text-amber-300',
    danger: 'border-rose-500/20 text-rose-300',
  }

  return (
    <div className={`hidden items-center gap-2 rounded-full border bg-white/[0.03] px-3 py-2 md:flex ${toneMap[tone]}`}>
      {icon}
      <span className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</span>
      <span className="text-sm font-medium text-slate-200">{value}</span>
    </div>
  )
}

function SettingsPlaceholder() {
  const { t } = useI18n()
  return (
    <Card className="mx-auto max-w-3xl p-8">
      <div className="flex items-center gap-3 text-slate-200">
        <Settings className="h-5 w-5 text-[#2dd4bf]" />
        <h1 className="text-2xl font-semibold">{t('nav.settings')}</h1>
      </div>
      <p className="mt-4 text-sm text-slate-400">{t('settings.placeholder')}</p>
    </Card>
  )
}

function canShowItem(item: NavItem) {
  return !item.feature || hasFeature(item.feature)
}
