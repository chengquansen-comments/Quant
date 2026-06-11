import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Card } from '../../shared/ui/Card'
import { formatMoney, formatPercent } from '../../shared/lib/format'
import { createBacktest, getBacktest } from '../../shared/services/backtests'
import { getGenomes } from '../../shared/services/evolution'
import { getInstances } from '../../shared/services/instances'

export function BacktestingPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [instanceID, setInstanceID] = useState<number>(Number(searchParams.get('instance') ?? 0))
  const [mode, setMode] = useState<'champion' | 'challenger' | 'json'>('champion')
  const [genomeID, setGenomeID] = useState<number>(0)
  const [customJSON, setCustomJSON] = useState('{}')
  const [activeRunID, setActiveRunID] = useState<string | null>(null)

  const instancesQuery = useQuery({ queryKey: ['instances'], queryFn: getInstances })
  const genomesQuery = useQuery({ queryKey: ['evolution-genomes'], queryFn: getGenomes })
  const runQuery = useQuery({
    queryKey: ['backtest-run', activeRunID],
    queryFn: () => getBacktest(activeRunID!),
    enabled: Boolean(activeRunID),
    refetchInterval: (query) => (query.state.data?.status === 'running' ? 3000 : false),
  })

  const createMutation = useMutation({
    mutationFn: createBacktest,
    onSuccess: (run) => setActiveRunID(run.id),
  })

  useEffect(() => {
    if (!instanceID && instancesQuery.data?.length) {
      const firstID = instancesQuery.data[0].id
      setInstanceID(firstID)
      setSearchParams({ instance: String(firstID) }, { replace: true })
    }
  }, [instanceID, instancesQuery.data, setSearchParams])

  const selectedInstance = instancesQuery.data?.find((instance) => instance.id === instanceID) ?? null
  const challengers = (genomesQuery.data?.genomes ?? []).filter((genome) => genome.role === 'challenger')
  const selectedChallenger = challengers.find((genome) => genome.id === genomeID) ?? null
  const metrics = runQuery.data?.result
  const curveData = useMemo(
    () =>
      metrics?.equity_curve.map((value, index) => ({
        index,
        strategy: value,
        dca: metrics.dca_baseline.equity_curve?.[index] ?? null,
      })) ?? [],
    [metrics],
  )

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <h1 className="text-2xl font-semibold text-slate-100">回测实验台</h1>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <SelectCard
            label="实例"
            onChange={(value) => {
              const nextID = Number(value)
              setInstanceID(nextID)
              if (nextID) {
                setSearchParams({ instance: String(nextID) })
              }
            }}
            options={(instancesQuery.data ?? []).map((instance) => ({ label: instance.name, value: String(instance.id) }))}
            value={instanceID ? String(instanceID) : ''}
          />
          <SelectCard
            label="参数来源"
            onChange={(value) => setMode(value as 'champion' | 'challenger' | 'json')}
            options={[
              { label: '使用当前最优参数', value: 'champion' },
              { label: '使用指定候选参数', value: 'challenger' },
              { label: '自定义 JSON', value: 'json' },
            ]}
            value={mode}
          />
          {mode === 'challenger' ? (
            <SelectCard
              label="候选参数"
              onChange={(value) => setGenomeID(Number(value))}
              options={challengers.map((genome) => ({ label: `#${genome.id}`, value: String(genome.id) }))}
              value={genomeID ? String(genomeID) : ''}
            />
          ) : null}
        </div>
        {mode === 'json' ? (
          <textarea
            className="mt-4 h-48 w-full rounded-lg border border-white/6 bg-white/[0.02] p-4 font-mono text-sm text-slate-100 outline-none"
            onChange={(event) => setCustomJSON(event.target.value)}
            value={customJSON}
          />
        ) : null}
        <div className="mt-6">
          <button
            className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
            disabled={createMutation.isPending || !selectedInstance || (mode === 'challenger' && !selectedChallenger)}
            onClick={() => {
              createMutation.mutate({
                instance_id: selectedInstance?.id,
                use_champion: mode === 'champion',
                genome_id: mode === 'challenger' ? selectedChallenger?.id : undefined,
                param_pack: mode === 'json' ? JSON.parse(customJSON) : undefined,
              })
            }}
            type="button"
          >
            开始回测
          </button>
        </div>
      </Card>

      {metrics ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="总收益率" value={formatPercent(metrics.roi)} />
            <Stat label="终值资产" value={`${formatMoney(metrics.final_equity)} USDT`} />
            <Stat label="最大回撤" value={formatPercent(metrics.max_drawdown)} />
            <Stat label="决策次数" value={String(metrics.decision_count)} />
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="DCA 收益率" value={formatPercent(metrics.dca_baseline.roi)} />
            <Stat label="策略 Alpha" value={formatPercent(metrics.alpha_roi)} />
            <Stat label="DCA 最大回撤" value={formatPercent(metrics.dca_baseline.max_drawdown)} />
            <Stat label="回撤差值" value={formatPercent(metrics.drawdown_delta)} />
          </div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Stat label="月目标达标率" value={`${metrics.monthly_target_hit_count}/${metrics.month_count} · ${formatPercent(metrics.monthly_target_hit_rate)}`} />
            <Stat label="平均月收益" value={formatPercent(metrics.average_monthly_roi)} />
            <Stat label="最差月收益" value={formatPercent(metrics.worst_monthly_roi)} />
            <Stat label="连续亏损月" value={String(metrics.max_consecutive_losing_months)} />
          </div>
          <Card className="p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-semibold text-slate-100">月度收益验收</h3>
                <div className="mt-1 text-sm text-slate-500">目标 {formatPercent(metrics.monthly_target_roi)} / 自然月</div>
              </div>
              <div className="rounded-lg border border-white/8 px-3 py-2 text-xs text-slate-400">
                {metrics.losing_month_count} 个亏损月
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="border-b border-white/8 text-xs uppercase tracking-[0.18em] text-slate-500">
                  <tr>
                    <th className="py-3 pr-4 font-medium">月份</th>
                    <th className="py-3 pr-4 font-medium">收益率</th>
                    <th className="py-3 pr-4 font-medium">月内回撤</th>
                    <th className="py-3 pr-4 font-medium">期初权益</th>
                    <th className="py-3 pr-4 font-medium">注资</th>
                    <th className="py-3 font-medium">验收</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/6">
                  {metrics.monthly_returns.slice(-18).map((item) => (
                    <tr key={item.month} className="text-slate-300">
                      <td className="py-3 pr-4 font-mono text-slate-100">{item.month}</td>
                      <td className={`py-3 pr-4 font-mono ${item.roi >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>{formatPercent(item.roi)}</td>
                      <td className="py-3 pr-4 font-mono">{formatPercent(item.max_drawdown)}</td>
                      <td className="py-3 pr-4 font-mono">{formatMoney(item.beginning_equity)} USDT</td>
                      <td className="py-3 pr-4 font-mono">{formatMoney(item.cash_flow)} USDT</td>
                      <td className={item.target_hit ? 'py-3 text-emerald-300' : 'py-3 text-slate-500'}>{item.target_hit ? '达标' : '未达标'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <Card className="p-6">
            <div className="h-96">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={curveData}>
                  <CartesianGrid stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="index" stroke="#64748b" tickLine={false} axisLine={false} />
                  <YAxis stroke="#64748b" tickLine={false} axisLine={false} width={80} />
                  <Tooltip contentStyle={{ background: '#020617', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 16 }} />
                  <Area dataKey="strategy" stroke="#2dd4bf" fill="rgba(45,212,191,0.16)" strokeWidth={2.4} />
                  <Area dataKey="dca" stroke="#64748b" fill="rgba(100,116,139,0.02)" strokeDasharray="6 6" strokeWidth={1.6} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </>
      ) : null}
    </div>
  )
}

function SelectCard({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: Array<{ label: string; value: string }>
}) {
  return (
    <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <select
        className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
        onChange={(event) => onChange(event.target.value)}
        value={value}
      >
        <option value="">请选择</option>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <Card className="p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-xl text-slate-100">{value}</div>
    </Card>
  )
}
