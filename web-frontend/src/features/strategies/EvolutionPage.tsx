import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { Card } from '../../shared/ui/Card'
import { formatPercent } from '../../shared/lib/format'
import { getStrategies } from '../../shared/services/strategies'
import { createEvolutionTask, getChampion, getEvolutionTasks, getGenomes, promoteGenome } from '../../shared/services/evolution'
import { getCatalogItem } from './strategyCatalog'

export function EvolutionPage() {
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<'optimize' | 'library'>('optimize')
  const [popSize, setPopSize] = useState(300)
  const [maxGenerations, setMaxGenerations] = useState(25)
  const [spawnMode, setSpawnMode] = useState('inherit')

  const strategiesQuery = useQuery({ queryKey: ['strategies'], queryFn: getStrategies })
  const tasksQuery = useQuery({
    queryKey: ['evolution-tasks'],
    queryFn: getEvolutionTasks,
    refetchInterval: 5000,
  })
  const genomesQuery = useQuery({ queryKey: ['evolution-genomes'], queryFn: getGenomes })
  const championQuery = useQuery({ queryKey: ['evolution-champion'], queryFn: getChampion })

  const startMutation = useMutation({
    mutationFn: createEvolutionTask,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['evolution-tasks'] })
      await queryClient.invalidateQueries({ queryKey: ['evolution-genomes'] })
    },
  })

  const promoteMutation = useMutation({
    mutationFn: promoteGenome,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['evolution-genomes'] })
      await queryClient.invalidateQueries({ queryKey: ['evolution-champion'] })
    },
  })

  const currentTemplate =
    strategiesQuery.data?.find((template) => template.strategy_id === (championQuery.data?.strategy_id ?? 'sigbalance-btc-spot')) ??
    strategiesQuery.data?.find((template) => template.strategy_id === 'sigbalance-btc-spot') ??
    null
  const catalog = getCatalogItem(currentTemplate?.strategy_id)

  const championScores = useMemo(
    () => championQuery.data?.window_scores?.reduce<Record<string, number>>((acc, item) => {
      acc[item.window] = item.score
      return acc
    }, {}) ?? {},
    [championQuery.data?.window_scores],
  )

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-slate-100">进化实验室</h1>
            <p className="mt-2 text-sm text-slate-500">启动参数优化、观察任务进度，并管理历史候选参数。</p>
          </div>
          <div className="rounded-lg border border-white/8 bg-white/[0.03] px-4 py-3 text-right">
            <div className="text-xs uppercase tracking-[0.18em] text-slate-500">策略模板</div>
            <div className="mt-1 text-sm font-medium text-slate-100">{catalog?.title ?? currentTemplate?.name ?? 'SigBalance BTC Spot'}</div>
            <div className="mt-1 text-xs text-slate-500">v{currentTemplate?.version ?? '0.1.0'} · {currentTemplate?.strategy_id ?? 'sigbalance-btc-spot'}</div>
          </div>
        </div>
      </Card>

      <div className="inline-flex rounded-full border border-white/8 bg-white/[0.03] p-1">
        {(['optimize', 'library'] as const).map((item) => (
          <button
            key={item}
            className={`rounded-full px-4 py-2 text-sm ${tab === item ? 'bg-[#2dd4bf] text-slate-950' : 'text-slate-400'}`}
            onClick={() => setTab(item)}
            type="button"
          >
            {item === 'optimize' ? '参数优化' : '基因库'}
          </button>
        ))}
      </div>

      {tab === 'optimize' ? (
        <div className="space-y-4">
          <Card className="p-6">
            <h2 className="text-lg font-semibold text-slate-100">进化控制面板</h2>
            {!tasksQuery.data?.current_task || tasksQuery.data.current_task.status !== 'running' ? (
              <div className="mt-4 grid gap-4 md:grid-cols-3">
                <Field label="种群大小" type="number" value={String(popSize)} onChange={(value) => setPopSize(Number(value))} />
                <Field label="最大代数" type="number" value={String(maxGenerations)} onChange={(value) => setMaxGenerations(Number(value))} />
                <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
                  <div className="text-xs uppercase tracking-[0.22em] text-slate-500">继承方式</div>
                  <select
                    className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
                    onChange={(event) => setSpawnMode(event.target.value)}
                    value={spawnMode}
                  >
                    <option value="inherit">继承当前最优</option>
                    <option value="random_once">随机探索</option>
                  </select>
                </label>
                <div className="md:col-span-3">
                  <button
                    className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950"
                    onClick={() => startMutation.mutate({ pop_size: popSize, max_generations: maxGenerations, spawn_mode: spawnMode })}
                    type="button"
                  >
                    启动新一轮优化
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="text-sm text-slate-400">任务正在运行，进度会每 5 秒自动刷新。</div>
                <div className="rounded-full bg-slate-800/60">
                  <div
                    className="h-3 rounded-full bg-[#2dd4bf]"
                    style={{ width: `${Math.round((tasksQuery.data.current_task.progress ?? 0) * 100)}%` }}
                  />
                </div>
                <div className="grid gap-4 md:grid-cols-3">
                  <Stat label="当前状态" value={tasksQuery.data.current_task.status} />
                  <Stat label="任务进度" value={`${Math.round((tasksQuery.data.current_task.progress ?? 0) * 100)}%`} />
                  <Stat label="当前最优评分" value={String(championQuery.data?.score_total ?? '—')} />
                </div>
              </div>
            )}
          </Card>

          <Card className="p-6">
            <h2 className="text-lg font-semibold text-slate-100">任务队列</h2>
            <div className="mt-4 space-y-3">
              {(tasksQuery.data?.challengers ?? []).slice(0, 8).map((item) => (
                <div key={item.id} className="grid gap-4 rounded-2xl border border-white/6 bg-white/[0.02] p-4 md:grid-cols-4">
                  <Stat label="候选参数" value={`#${item.id}`} />
                  <Stat label="综合评分" value={item.score_total.toFixed(4)} />
                  <Stat label="最大回撤" value={formatPercent(item.max_drawdown)} />
                  <Stat label="角色" value={item.role} />
                </div>
              ))}
            </div>
          </Card>

          <Card className="border-[#2dd4bf]/20 p-6">
            <h2 className="text-lg font-semibold text-slate-100">当前最优参数</h2>
            <div className="mt-4 grid gap-4 md:grid-cols-4">
              <Stat label="综合评分" value={String(championQuery.data?.score_total ?? '—')} />
              <Stat label="6m" value={String(championScores['6m'] ?? '—')} />
              <Stat label="2y" value={String(championScores['2y'] ?? '—')} />
              <Stat label="5y" value={String(championScores['5y'] ?? '—')} />
            </div>
          </Card>
        </div>
      ) : (
        <Card className="p-6">
          <h2 className="text-lg font-semibold text-slate-100">基因库</h2>
          <div className="mt-4 space-y-3">
            {(genomesQuery.data?.genomes ?? []).map((genome) => (
              <div
                key={genome.id}
                className={`rounded-lg border p-4 ${genome.role === 'champion' ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/[0.06]' : 'border-white/6 bg-white/[0.02]'}`}
              >
                <div className="grid gap-4 md:grid-cols-[1.4fr_1fr_1fr_1fr_auto] md:items-center">
                  <div>
                    <div className="text-base font-semibold text-slate-100">#{genome.id}</div>
                    <div className="mt-1 text-sm text-slate-500">{genome.role}</div>
                  </div>
                  <Stat label="综合评分" value={genome.score_total.toFixed(4)} />
                  <Stat label="最大回撤" value={formatPercent(genome.max_drawdown)} />
                  <Stat
                    label="窗口分数"
                    value={genome.window_scores.map((item) => `${item.window}:${item.score.toFixed(2)}`).join(' · ') || '—'}
                  />
                  {genome.role === 'challenger' && genome.promote_task_id ? (
                    <button
                      className="rounded-full border border-[#2dd4bf]/20 px-4 py-2 text-sm text-[#2dd4bf]"
                      onClick={() => promoteMutation.mutate(genome.promote_task_id!)}
                      type="button"
                    >
                      晋升为最优
                    </button>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}

function Field({
  label,
  value,
  onChange,
  type = 'text',
}: {
  label: string
  value: string
  onChange: (value: string) => void
  type?: string
}) {
  return (
    <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <input
        className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
        onChange={(event) => onChange(event.target.value)}
        type={type}
        value={value}
      />
    </label>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}
