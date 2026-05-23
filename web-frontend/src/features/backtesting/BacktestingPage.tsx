import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Card } from '../../shared/ui/Card'
import { formatMoney, formatPercent } from '../../shared/lib/format'
import { createBacktest, getBacktest } from '../../shared/services/backtests'
import { getGenomes } from '../../shared/services/evolution'
import { getInstances } from '../../shared/services/instances'

export function BacktestingPage() {
  const [instanceID, setInstanceID] = useState<number>(0)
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
      setInstanceID(instancesQuery.data[0].id)
    }
  }, [instanceID, instancesQuery.data])

  const challengers = (genomesQuery.data?.genomes ?? []).filter((genome) => genome.role === 'challenger')
  const metrics = runQuery.data?.result
  const curveData = useMemo(
    () =>
      metrics?.equity_curve.map((value, index) => ({
        index,
        strategy: value,
        dca: metrics.total_injected + (metrics.final_equity - metrics.total_injected) * (index / Math.max(metrics.equity_curve.length - 1, 1)) * 0.92,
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
            onChange={(value) => setInstanceID(Number(value))}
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
            className="mt-4 h-48 w-full rounded-3xl border border-white/6 bg-white/[0.02] p-4 font-mono text-sm text-slate-100 outline-none"
            onChange={(event) => setCustomJSON(event.target.value)}
            value={customJSON}
          />
        ) : null}
        <div className="mt-6">
          <button
            className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950"
            onClick={() => {
              const challenger = challengers.find((genome) => genome.id === genomeID)
              createMutation.mutate({
                strategy_id: 'sigbalance-btc-spot',
                symbol: 'BTCUSDT',
                use_champion: mode === 'champion',
                param_pack: mode === 'json' ? JSON.parse(customJSON) : challenger,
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
    <label className="rounded-3xl border border-white/6 bg-white/[0.02] p-4">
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
