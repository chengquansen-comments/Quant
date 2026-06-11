import { useEffect, useMemo } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ArrowRight, Cog, PauseCircle, PlayCircle, Plus } from 'lucide-react'

import { Card } from '../../shared/ui/Card'
import { PnLChartSkeleton } from '../../shared/ui/skeletons/PnLChartSkeleton'
import { StatusBadge } from '../../shared/ui/StatusBadge'
import { formatAsset, formatDateTime, formatMoney } from '../../shared/lib/format'
import { getDashboard, getEquitySnapshots, type Instance } from '../../shared/services/dashboard'
import { startInstance, stopInstance } from '../../shared/services/instances'

export function DashboardPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const queryClient = useQueryClient()
  const selectedInstanceID = Number(searchParams.get('instance') ?? 0)

  const dashboardQuery = useQuery({
    queryKey: ['dashboard'],
    queryFn: getDashboard,
    refetchInterval: 60000,
  })

  const instances = dashboardQuery.data?.instances ?? []
  const portfolios = dashboardQuery.data?.portfolios ?? []
  const accountBalances = dashboardQuery.data?.account_balances ?? []

  useEffect(() => {
    if (!selectedInstanceID && instances.length > 0) {
      const next = new URLSearchParams(searchParams)
      next.set('instance', String(instances[0].id))
      setSearchParams(next, { replace: true })
    }
  }, [instances, searchParams, selectedInstanceID, setSearchParams])

  const selectedInstance = instances.find((instance) => instance.id === selectedInstanceID) ?? instances[0]
  const selectedPortfolio = portfolios.find((portfolio) => portfolio.instance_id === selectedInstance?.id) ?? null

  const range = (searchParams.get('range') as '7d' | '30d' | '90d' | null) ?? '30d'
  const snapshotsQuery = useQuery({
    queryKey: ['equity-snapshots', selectedInstance?.id, range],
    queryFn: () => getEquitySnapshots(selectedInstance!.id, range),
    enabled: Boolean(selectedInstance?.id),
    refetchInterval: 60000,
  })

  const toggleMutation = useMutation({
    mutationFn: async (instance: Instance) =>
      instance.status === 'RUNNING' ? stopInstance(instance.id) : startInstance(instance.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const chartData =
    snapshotsQuery.data?.snapshots.map((snapshot) => ({
      time: new Date(snapshot.timestamp_ms).toLocaleDateString(),
      equity: snapshot.total_equity,
    })) ?? []

  const journey = useMemo(() => {
    const trades = dashboardQuery.data?.recent_trades.filter((trade) => trade.symbol === selectedInstance?.symbol) ?? []
    return {
      firstRun: selectedInstance?.started_at ?? selectedInstance?.created_at,
      decisionCount: trades.length,
      monthTrades: trades.filter((trade) => Date.now() - trade.executed_at_ms < 30 * 24 * 60 * 60 * 1000).length,
    }
  }, [dashboardQuery.data?.recent_trades, selectedInstance])

  return (
    <div className="qs-bento-grid">
      <Card className="col-span-1 flex min-h-[680px] flex-col p-4">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-slate-100">策略实例</h1>
            <p className="text-sm text-slate-500">选择一个实例查看资产与决策轨迹</p>
          </div>
          <Link className="rounded-2xl border border-white/8 p-2 text-slate-400 transition hover:text-[#2dd4bf]" to="/instances/new">
            <Plus className="h-5 w-5" />
          </Link>
        </div>
        <div className="flex-1 space-y-3 overflow-y-auto pr-1 custom-scrollbar">
          {instances.map((instance) => {
            const portfolio = portfolios.find((row) => row.instance_id === instance.id)
            const isActive = selectedInstance?.id === instance.id
            return (
              <button
                key={instance.id}
                className={`w-full rounded-lg border p-4 text-left transition ${isActive ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/[0.06]' : 'border-white/6 bg-white/[0.02] hover:border-white/12'}`}
                onClick={() => setSearchParams({ instance: String(instance.id), range })}
                type="button"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-slate-100">{instance.name}</div>
                    <div className="mt-1 text-xs uppercase tracking-[0.18em] text-slate-500">{instance.symbol}</div>
                  </div>
                  <StatusBadge status={instance.status.toLowerCase()} />
                </div>
                <div className="mt-4 flex items-center justify-between">
                  <div className="font-mono text-lg text-slate-100">{formatMoney(portfolio?.total_equity ?? 0)} USDT</div>
                  <button
                    className="inline-flex items-center gap-2 rounded-full border border-white/8 px-3 py-2 text-xs text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
                    onClick={(event) => {
                      event.stopPropagation()
                      toggleMutation.mutate(instance)
                    }}
                    type="button"
                  >
                    {instance.status === 'RUNNING' ? <PauseCircle className="h-4 w-4" /> : <PlayCircle className="h-4 w-4" />}
                    {instance.status === 'RUNNING' ? '暂停' : '启动'}
                  </button>
                </div>
              </button>
            )
          })}
        </div>
        <div className="mt-4 flex items-center justify-between border-t border-white/5 pt-4">
          <Link className="inline-flex items-center gap-2 text-sm text-slate-400 transition hover:text-[#2dd4bf]" to="/settings">
            <Cog className="h-4 w-4" />
            前往配置
          </Link>
          <Link className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950" to="/instances/new">
            新建实例
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </Card>

      <div className="col-span-1 space-y-4 md:col-span-1 lg:col-span-3">
        <Card className="p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="text-xs uppercase tracking-[0.24em] text-slate-500">Strategy overview</div>
              <h2 className="mt-2 text-2xl font-semibold text-slate-100">{selectedInstance?.name ?? 'No instance selected'}</h2>
            </div>
            <StatusBadge status={(selectedInstance?.status ?? 'paused').toLowerCase()} />
          </div>
          <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Metric label="总资产" value={`${formatMoney(selectedPortfolio?.total_equity ?? 0)} USDT`} />
            <Metric label="长期持仓" value={`${formatAsset(selectedPortfolio?.dead_btc ?? 0)} BTC`} />
            <Metric label="活跃仓位" value={`${formatAsset(selectedPortfolio?.float_btc ?? 0)} BTC`} />
            <Metric label="可用资金" value={`${formatMoney(selectedPortfolio?.usdt_balance ?? 0)} USDT`} />
          </div>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Metric label="封存资产" value={`${formatAsset(selectedPortfolio?.cold_sealed_btc ?? 0)} BTC`} />
            <Metric label="最后决策时间" value={formatDateTime(selectedPortfolio?.last_processed_bar_time)} />
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-lg font-semibold text-slate-100">账户持仓</h3>
              <div className="mt-1 text-sm text-slate-500">全部 Agent 同步资产</div>
            </div>
            <div className="rounded-lg border border-white/8 px-3 py-2 text-xs text-slate-400">
              {dashboardQuery.data?.agent_connected ? 'Agent 在线' : 'Agent 离线'}
            </div>
          </div>
          <div className="mt-5 overflow-x-auto">
            {accountBalances.length > 0 ? (
              <table className="w-full min-w-[620px] text-left text-sm">
                <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                  <tr>
                    <th className="py-3 pr-4 font-medium">资产</th>
                    <th className="py-3 pr-4 font-medium">可用</th>
                    <th className="py-3 pr-4 font-medium">冻结</th>
                    <th className="py-3 pr-4 font-medium">合计</th>
                    <th className="py-3 font-medium">同步时间</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/6">
                  {accountBalances.map((balance) => (
                    <tr key={balance.asset} className="text-slate-300">
                      <td className="py-4 pr-4 font-semibold text-slate-100">{balance.asset}</td>
                      <td className="py-4 pr-4 font-mono">{formatAsset(balance.available)}</td>
                      <td className="py-4 pr-4 font-mono">{formatAsset(balance.frozen)}</td>
                      <td className="py-4 pr-4 font-mono text-slate-100">{formatAsset(balance.total)}</td>
                      <td className="py-4 text-slate-500">{formatDateTime(balance.last_synced_at_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="rounded-lg border border-white/6 bg-white/[0.02] px-4 py-5 text-sm text-slate-500">暂无同步持仓</div>
            )}
          </div>
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-lg font-semibold text-slate-100">净值曲线</h3>
              <p className="text-sm text-slate-500">查看近期总资产的策略运行轨迹</p>
            </div>
            <div className="inline-flex rounded-full border border-white/8 bg-white/[0.03] p-1">
              {(['7d', '30d', '90d'] as const).map((item) => (
                <button
                  key={item}
                  className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${range === item ? 'bg-[#2dd4bf] text-slate-950' : 'text-slate-400 hover:text-slate-100'}`}
                  onClick={() => setSearchParams({ instance: String(selectedInstance?.id ?? ''), range: item })}
                  type="button"
                >
                  {item.replace('d', '天')}
                </button>
              ))}
            </div>
          </div>
          {snapshotsQuery.isLoading ? (
            <PnLChartSkeleton />
          ) : (
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient id="equityFill" x1="0" x2="0" y1="0" y2="1">
                      <stop offset="5%" stopColor="#2dd4bf" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#2dd4bf" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="time" stroke="#64748b" tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748b" tickLine={false} axisLine={false} width={80} tickFormatter={(value) => `${Math.round(value)}`} />
                  <Tooltip contentStyle={{ background: '#020617', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 16 }} />
                  <Area dataKey="equity" stroke="#2dd4bf" fill="url(#equityFill)" strokeWidth={2.5} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card className="p-6">
          <h3 className="text-lg font-semibold text-slate-100">策略旅程</h3>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <Metric label="首次运行时间" value={formatDateTime(journey.firstRun)} />
            <Metric label="累计成交次数" value={String(journey.decisionCount)} />
            <Metric label="本月成交次数" value={String(journey.monthTrades)} />
          </div>
        </Card>
      </div>
    </div>
  )
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-lg text-slate-100">{value}</div>
    </div>
  )
}
