import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'

import { Card } from '../../shared/ui/Card'
import { formatPercent } from '../../shared/lib/format'
import { loadPreference, savePreference } from '../../shared/lib/preferences'
import { getStrategies } from '../../shared/services/strategies'
import {
  createEvolutionTask,
  getChampion,
  getEvolutionTasks,
  getGenomes,
  promoteGenome,
  stopEvolutionTask,
  type EvolutionDiagnostics,
  type EvolutionTask,
  type EvolutionTasksResponse,
  type Genome,
  type OverfitReport,
  type WindowScore,
} from '../../shared/services/evolution'
import { PriceCycleMLModelLabPanel, isPriceCycleMLStrategy } from './PriceCycleMLModelLabPanel'
import { getCatalogItem, getTemplateCatalog } from './strategyCatalog'

const DEFAULT_EVOLUTION_STRATEGY_ID = 'donchian-vol-btc-spot'
const EVOLUTION_PREFERENCES_KEY = 'evolution-page'

type EvolutionOptimizationMode = 'quick' | 'full'
type EvolutionSpawnMode = 'inherit' | 'random_once'
type EvolutionTab = 'optimize' | 'models' | 'library'

type EvolutionPreferences = {
  maxGenerations: number
  optimizationMode: EvolutionOptimizationMode
  popSize: number
  screeningTopN: number
  spawnMode: EvolutionSpawnMode
  strategyID: string
  tab: EvolutionTab
  walkForwardEnabled: boolean
  walkForwardFolds: number
  walkForwardForwardDays: number
  walkForwardGenerations: number
  walkForwardPopSize: number
  walkForwardTrainDays: number
}

export function EvolutionPage() {
  const queryClient = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedStrategyID = searchParams.get('strategy')?.trim() ?? ''
  const hasRequestedStrategy = requestedStrategyID.length > 0
  const [initialPreferences] = useState(() => loadPreference(EVOLUTION_PREFERENCES_KEY, defaultEvolutionPreferences(), normalizeEvolutionPreferences))
  const [tab, setTab] = useState<EvolutionTab>(initialPreferences.tab)
  const [selectedStrategyID, setSelectedStrategyID] = useState(requestedStrategyID || initialPreferences.strategyID || DEFAULT_EVOLUTION_STRATEGY_ID)
  const [popSize, setPopSize] = useState(initialPreferences.popSize)
  const [maxGenerations, setMaxGenerations] = useState(initialPreferences.maxGenerations)
  const [optimizationMode, setOptimizationMode] = useState<EvolutionOptimizationMode>(initialPreferences.optimizationMode)
  const [screeningTopN, setScreeningTopN] = useState(initialPreferences.screeningTopN)
  const [spawnMode, setSpawnMode] = useState<EvolutionSpawnMode>(initialPreferences.spawnMode)
  const [walkForwardEnabled, setWalkForwardEnabled] = useState(initialPreferences.walkForwardEnabled)
  const [walkForwardFolds, setWalkForwardFolds] = useState(initialPreferences.walkForwardFolds)
  const [walkForwardTrainDays, setWalkForwardTrainDays] = useState(initialPreferences.walkForwardTrainDays)
  const [walkForwardForwardDays, setWalkForwardForwardDays] = useState(initialPreferences.walkForwardForwardDays)
  const [walkForwardPopSize, setWalkForwardPopSize] = useState(initialPreferences.walkForwardPopSize)
  const [walkForwardGenerations, setWalkForwardGenerations] = useState(initialPreferences.walkForwardGenerations)

  const strategiesQuery = useQuery({ queryKey: ['strategies'], queryFn: getStrategies })
  const evolvableTemplates = useMemo(
    () => (strategiesQuery.data ?? []).filter((template) => getTemplateCatalog(template)?.supportsEvolution),
    [strategiesQuery.data],
  )

  useEffect(() => {
    if (!evolvableTemplates.length || evolvableTemplates.some((template) => template.strategy_id === selectedStrategyID)) {
      return
    }
    const fallback = evolvableTemplates.find((template) => template.strategy_id === DEFAULT_EVOLUTION_STRATEGY_ID) ?? evolvableTemplates[0]
    setSelectedStrategyID(fallback.strategy_id)
    if (hasRequestedStrategy) {
      setSearchParams({ strategy: fallback.strategy_id }, { replace: true })
    }
  }, [evolvableTemplates, hasRequestedStrategy, selectedStrategyID, setSearchParams])

  const taskDiscoveryQueries = useQueries({
    queries: evolvableTemplates.map((template) => ({
      queryKey: ['evolution-tasks', template.strategy_id],
      queryFn: () => getEvolutionTasks(template.strategy_id),
      refetchInterval: (query: { state: { data?: EvolutionTasksResponse } }) =>
        isEvolutionTaskInProgress(query.state.data?.current_task) ? 3000 : false,
      refetchOnMount: 'always' as const,
    })),
  })
  const runningTask = useMemo(() => {
    return taskDiscoveryQueries
      .map((query) => query.data?.current_task ?? null)
      .filter((task): task is EvolutionTask => Boolean(task && isEvolutionTaskInProgress(task)))
      .sort((a, b) => b.id - a.id)[0] ?? null
  }, [taskDiscoveryQueries])

  useEffect(() => {
    if (hasRequestedStrategy || !runningTask || runningTask.strategy_id === selectedStrategyID) {
      return
    }
    setSelectedStrategyID(runningTask.strategy_id)
    setSearchParams({ strategy: runningTask.strategy_id }, { replace: true })
  }, [hasRequestedStrategy, runningTask, selectedStrategyID, setSearchParams])

  useEffect(() => {
    savePreference(EVOLUTION_PREFERENCES_KEY, {
      maxGenerations,
      optimizationMode,
      popSize,
      screeningTopN,
      spawnMode,
      strategyID: selectedStrategyID,
      tab,
      walkForwardEnabled,
      walkForwardFolds,
      walkForwardForwardDays,
      walkForwardGenerations,
      walkForwardPopSize,
      walkForwardTrainDays,
    })
  }, [
    maxGenerations,
    optimizationMode,
    popSize,
    screeningTopN,
    selectedStrategyID,
    spawnMode,
    tab,
    walkForwardEnabled,
    walkForwardFolds,
    walkForwardForwardDays,
    walkForwardGenerations,
    walkForwardPopSize,
    walkForwardTrainDays,
  ])

  const tasksQuery = useQuery({
    queryKey: ['evolution-tasks', selectedStrategyID],
    queryFn: () => getEvolutionTasks(selectedStrategyID),
    refetchInterval: (query) => (isEvolutionTaskInProgress(query.state.data?.current_task) ? 3000 : false),
    refetchOnMount: 'always',
  })
  const genomesQuery = useQuery({
    queryKey: ['evolution-genomes', selectedStrategyID],
    queryFn: () => getGenomes(selectedStrategyID),
  })
  const championQuery = useQuery({
    queryKey: ['evolution-champion', selectedStrategyID],
    queryFn: () => getChampion(selectedStrategyID),
  })

  const startMutation = useMutation({
    mutationFn: createEvolutionTask,
    onMutate: async (payload) => {
      const taskStrategyID = payload.strategy_id || selectedStrategyID
      const queryKey = ['evolution-tasks', taskStrategyID]
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<EvolutionTasksResponse>(queryKey)
      const now = new Date().toISOString()
      queryClient.setQueryData<EvolutionTasksResponse>(queryKey, {
        current_task: {
          id: 0,
          strategy_id: taskStrategyID,
          status: 'pending',
          progress: 0,
          created_at: now,
          started_at: now,
        },
        challengers: previous?.challengers ?? [],
      })
      return { previous, taskStrategyID }
    },
    onError: (_error, _payload, context) => {
      if (!context) {
        return
      }
      queryClient.setQueryData(['evolution-tasks', context.taskStrategyID], context.previous)
    },
    onSuccess: async (task) => {
      const taskStrategyID = task.strategy_id || selectedStrategyID
      const queryKey = ['evolution-tasks', taskStrategyID]
      queryClient.setQueryData<EvolutionTasksResponse>(queryKey, (previous) => ({
        current_task: task,
        challengers: previous?.challengers ?? [],
      }))
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.refetchQueries({ queryKey, type: 'active' })
      await queryClient.invalidateQueries({ queryKey: ['evolution-genomes'] })
      await queryClient.invalidateQueries({ queryKey: ['evolution-champion'] })
    },
  })

  const promoteMutation = useMutation({
    mutationFn: promoteGenome,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['evolution-genomes'] })
      await queryClient.invalidateQueries({ queryKey: ['evolution-champion'] })
    },
  })

  const stopMutation = useMutation({
    mutationFn: ({ taskID }: { taskID: number; strategyID: string }) => stopEvolutionTask(taskID),
    onSuccess: async (_data, variables) => {
      const queryKey = ['evolution-tasks', variables.strategyID]
      await queryClient.invalidateQueries({ queryKey })
      await queryClient.refetchQueries({ queryKey, type: 'active' })
    },
  })

  const currentTemplate = strategiesQuery.data?.find((template) => template.strategy_id === selectedStrategyID) ?? null
  const catalog = getTemplateCatalog(currentTemplate) ?? getCatalogItem(selectedStrategyID)
  const selectedConfigKey = catalog?.configKey
  const strategyOptions = evolvableTemplates.length ? evolvableTemplates : currentTemplate ? [currentTemplate] : []
  const currentTask = tasksQuery.data?.current_task ?? null
  const taskDiagnostics = currentTask?.config?.diagnostics
  const challengers = tasksQuery.data?.challengers ?? []
  const genomes = genomesQuery.data?.genomes ?? []
  const bestChallenger = challengers[0] ?? genomes.find((genome) => genome.role === 'challenger') ?? null
  const latestResultGenome = currentTask?.result_gene_id ? genomes.find((genome) => genome.id === currentTask.result_gene_id) ?? null : null
  const taskInProgress = isEvolutionTaskInProgress(currentTask)
  const isRestoringTask = tasksQuery.isFetching && !taskInProgress && !startMutation.isPending

  useEffect(() => {
    if (currentTask?.status !== 'succeeded' || !currentTask.result_gene_id) {
      return
    }
    void queryClient.invalidateQueries({ queryKey: ['evolution-genomes', selectedStrategyID] })
    void queryClient.invalidateQueries({ queryKey: ['evolution-champion', selectedStrategyID] })
  }, [currentTask?.result_gene_id, currentTask?.status, queryClient, selectedStrategyID])

  const championScores = useMemo(
    () => windowScoresByName(championQuery.data?.window_scores),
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
          <div className="flex flex-wrap items-end gap-3">
            <label className="min-w-[280px] rounded-lg border border-white/8 bg-white/[0.03] px-4 py-3">
              <div className="text-xs uppercase tracking-[0.18em] text-slate-500">策略模板</div>
              <select
                className="mt-2 w-full bg-transparent text-sm font-medium text-slate-100 outline-none"
                onChange={(event) => {
                  const nextStrategyID = event.target.value
                  setSelectedStrategyID(nextStrategyID)
                  setSearchParams({ strategy: nextStrategyID }, { replace: true })
                }}
                value={selectedStrategyID}
              >
                {strategyOptions.length ? (
                  strategyOptions.map((template) => (
                    <option key={template.strategy_id} value={template.strategy_id}>
                      {getTemplateCatalog(template)?.title ?? template.name}
                    </option>
                  ))
                ) : (
                  <option value={selectedStrategyID}>{selectedStrategyID}</option>
                )}
              </select>
              <div className="mt-1 text-xs text-slate-500">v{currentTemplate?.version ?? '0.1.0'} · {selectedStrategyID}</div>
            </label>
            <div className="rounded-lg border border-white/8 bg-white/[0.03] px-4 py-3 text-right">
              <div className="text-xs uppercase tracking-[0.18em] text-slate-500">Champion</div>
              <div className="mt-1 font-mono text-sm text-slate-100">{formatScore(championQuery.data?.score_total)}</div>
              <div className="mt-1 text-xs text-slate-500">{championQuery.data ? `#${championQuery.data.id}` : '未晋升'}</div>
            </div>
          </div>
        </div>
        <div className="mt-4 text-sm text-slate-500">{catalog?.description ?? currentTemplate?.manifest?.description ?? '可进化策略参数库'}</div>
      </Card>

      <div className="inline-flex rounded-full border border-white/8 bg-white/[0.03] p-1">
        {(['optimize', 'models', 'library'] as const).map((item) => (
          <button
            key={item}
            className={`rounded-full px-4 py-2 text-sm ${tab === item ? 'bg-[#2dd4bf] text-slate-950' : 'text-slate-400'}`}
            onClick={() => setTab(item)}
            type="button"
          >
            {evolutionTabLabel(item)}
          </button>
        ))}
      </div>

      {tab === 'optimize' ? (
        <div className="space-y-4">
          <Card className="p-6">
            <h2 className="text-lg font-semibold text-slate-100">进化控制面板</h2>
            {!taskInProgress && !startMutation.isPending && !isRestoringTask ? (
              <div className="mt-4 grid gap-4 md:grid-cols-3">
                <Field label="种群大小" type="number" value={String(popSize)} onChange={(value) => setPopSize(Number(value))} />
                <Field label="最大代数" type="number" value={String(maxGenerations)} onChange={(value) => setMaxGenerations(Number(value))} />
                <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
                  <div className="text-xs uppercase tracking-[0.22em] text-slate-500">Optimization</div>
                  <select
                    className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
                    onChange={(event) => setOptimizationMode(normalizeEvolutionOptimizationMode(event.target.value, optimizationMode))}
                    value={optimizationMode}
                  >
                    <option value="quick">quick</option>
                    <option value="full">full</option>
                  </select>
                </label>
                {optimizationMode === 'quick' ? (
                  <Field label="Top N" type="number" value={String(screeningTopN)} onChange={(value) => setScreeningTopN(Number(value))} />
                ) : null}
                <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
                  <div className="text-xs uppercase tracking-[0.22em] text-slate-500">继承方式</div>
                  <select
                    className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none"
                    onChange={(event) => setSpawnMode(normalizeEvolutionSpawnMode(event.target.value, spawnMode))}
                    value={spawnMode}
                  >
                    <option value="inherit">继承当前最优</option>
                    <option value="random_once">随机探索</option>
                  </select>
                </label>
                <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
                  <div className="text-xs uppercase tracking-[0.22em] text-slate-500">WFO</div>
                  <div className="mt-3 flex items-center gap-3 text-sm text-slate-100">
                    <input
                      checked={walkForwardEnabled}
                      className="h-4 w-4 accent-[#2dd4bf]"
                      onChange={(event) => setWalkForwardEnabled(event.target.checked)}
                      type="checkbox"
                    />
                    <span>walk-forward audit</span>
                  </div>
                </label>
                {walkForwardEnabled ? (
                  <>
                    <Field label="WFO folds" type="number" value={String(walkForwardFolds)} onChange={(value) => setWalkForwardFolds(Number(value))} />
                    <Field label="Train days" type="number" value={String(walkForwardTrainDays)} onChange={(value) => setWalkForwardTrainDays(Number(value))} />
                    <Field label="Forward days" type="number" value={String(walkForwardForwardDays)} onChange={(value) => setWalkForwardForwardDays(Number(value))} />
                    <Field label="WFO pop" type="number" value={String(walkForwardPopSize)} onChange={(value) => setWalkForwardPopSize(Number(value))} />
                    <Field label="WFO gens" type="number" value={String(walkForwardGenerations)} onChange={(value) => setWalkForwardGenerations(Number(value))} />
                  </>
                ) : null}
                <div className="md:col-span-3">
                  <button
                    className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
                    disabled={startMutation.isPending}
                    onClick={() =>
                      startMutation.mutate({
                        strategy_id: selectedStrategyID,
                        pop_size: popSize,
                        max_generations: maxGenerations,
                        optimization_mode: optimizationMode,
                        screening_top_n: screeningTopN,
                        walk_forward_enabled: walkForwardEnabled,
                        walk_forward_folds: walkForwardFolds,
                        walk_forward_train_days: walkForwardTrainDays,
                        walk_forward_forward_days: walkForwardForwardDays,
                        walk_forward_pop_size: walkForwardPopSize,
                        walk_forward_generations: walkForwardGenerations,
                        spawn_mode: spawnMode,
                      })
                    }
                    type="button"
                  >
                    启动新一轮优化
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="text-sm text-slate-400">
                    {stopMutation.isPending ? '正在停止任务。' : taskStatusMessage(currentTask, startMutation.isPending || isRestoringTask)}
                  </div>
                  {currentTask?.id && currentTask.id > 0 && taskInProgress ? (
                    <button
                      className="rounded-full border border-rose-400/30 px-4 py-2 text-sm font-semibold text-rose-200 disabled:opacity-60"
                      disabled={stopMutation.isPending}
                      onClick={() => stopMutation.mutate({ taskID: currentTask.id, strategyID: currentTask.strategy_id || selectedStrategyID })}
                      type="button"
                    >
                      {stopMutation.isPending ? '停止中' : '停止优化'}
                    </button>
                  ) : null}
                </div>
                <div className="rounded-full bg-slate-800/60">
                  <div className="h-3 rounded-full bg-[#2dd4bf]" style={{ width: `${formatProgressPercent(currentTask?.progress)}%` }} />
                </div>
                <div className="grid gap-4 md:grid-cols-3">
                  <Stat label="当前状态" value={formatTaskStatus(currentTask?.status, startMutation.isPending || isRestoringTask)} />
                  <Stat label="任务进度" value={`${formatProgressPercent(currentTask?.progress)}%`} />
                  <Stat label="最佳候选评分" value={formatScore(bestChallenger?.score_total)} />
                  <Stat label="Mode" value={currentTask?.config?.optimization_mode ?? optimizationMode} />
                  <Stat label="Cache" value={formatCacheStats(taskDiagnostics)} />
                  <Stat label="Windows" value={formatWindowCounts(taskDiagnostics?.per_window_evaluation_count)} />
                </div>
              </div>
            )}
          </Card>

          <Card className="border-[#2dd4bf]/20 p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-100">最近优化结果</h2>
                <div className="mt-1 text-sm text-slate-500">{formatTaskTitle(currentTask)}</div>
              </div>
              <div className="rounded-lg border border-white/8 px-3 py-2 text-xs text-slate-400">{formatTaskStatus(currentTask?.status, isRestoringTask)}</div>
            </div>
            <div className="mt-4 grid gap-4 md:grid-cols-5">
              <Stat label="结果基因" value={currentTask?.result_gene_id ? `#${currentTask.result_gene_id}` : '—'} />
              <Stat label="角色" value={formatRole(latestResultGenome?.role)} />
              <Stat label="综合评分" value={formatScore(latestResultGenome?.score_total)} />
              <Stat label="最大回撤" value={latestResultGenome ? formatPercent(latestResultGenome.max_drawdown) : '—'} />
              <Stat label="防拟合" value={formatOverfitStatus(latestResultGenome?.overfit_report)} />
            </div>
            <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-xs text-slate-400">
              {latestResultGenome
                ? `参数 ${formatParamSummary(latestResultGenome.param_pack, selectedConfigKey)}`
                : currentTask?.result_gene_id
                  ? '结果基因已生成，正在刷新基因库数据。'
                  : '启动优化后，这里会显示最新一轮产出的基因编号和参数。'}
            </div>
          </Card>

          <Card className="p-6">
            <h2 className="text-lg font-semibold text-slate-100">候选队列</h2>
            <div className="mt-4 space-y-3">
              {challengers.length ? (
                challengers.slice(0, 8).map((item) => (
                  <div key={item.id} className="grid gap-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 md:grid-cols-5">
                    <Stat label="候选参数" value={`#${item.id}`} />
                    <Stat label="综合评分" value={formatScore(item.score_total)} />
                    <Stat label="最大回撤" value={formatPercent(item.max_drawdown)} />
                    <Stat label="防拟合" value={formatOverfitStatus(item.overfit_report)} />
                    <Stat label="角色" value={item.role} />
                    <div className="md:col-span-5 text-xs text-slate-500">参数 {formatParamSummary(item.param_pack, selectedConfigKey)}</div>
                  </div>
                ))
              ) : (
                <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">当前策略还没有候选基因。</div>
              )}
            </div>
          </Card>

          <Card className="border-[#2dd4bf]/20 p-6">
            <h2 className="text-lg font-semibold text-slate-100">当前最优参数</h2>
            <div className="mt-4 grid gap-4 md:grid-cols-4">
              <Stat label="综合评分" value={formatScore(championQuery.data?.score_total)} />
              <Stat label="6m" value={formatScore(championScores['6m'])} />
              <Stat label="2y" value={formatScore(championScores['2y'])} />
              <Stat label="5y" value={formatScore(championScores['5y'])} />
            </div>
            <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-xs text-slate-400">
              {formatParamSummary(championQuery.data?.param_pack, selectedConfigKey)}
            </div>
          </Card>
        </div>
      ) : tab === 'models' ? (
        <PriceCycleMLModelLabPanel enabled={isPriceCycleMLStrategy(selectedStrategyID)} />
      ) : (
        <Card className="p-6">
          <h2 className="text-lg font-semibold text-slate-100">基因库</h2>
          <div className="mt-4 space-y-3">
            {genomes.length ? (
              genomes.map((genome) => (
                <GenomeRow
                  genome={genome}
                  isPromoting={promoteMutation.isPending}
                  key={genome.id}
                  onPromote={(taskID) => promoteMutation.mutate(taskID)}
                  strategyConfigKey={selectedConfigKey}
                />
              ))
            ) : (
              <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">当前策略还没有基因记录。</div>
            )}
          </div>
        </Card>
      )}
    </div>
  )
}

function defaultEvolutionPreferences(): EvolutionPreferences {
  return {
    maxGenerations: 25,
    optimizationMode: 'quick',
    popSize: 300,
    screeningTopN: 20,
    spawnMode: 'inherit',
    strategyID: DEFAULT_EVOLUTION_STRATEGY_ID,
    tab: 'optimize',
    walkForwardEnabled: false,
    walkForwardFolds: 3,
    walkForwardForwardDays: 183,
    walkForwardGenerations: 5,
    walkForwardPopSize: 80,
    walkForwardTrainDays: 1825,
  }
}

function normalizeEvolutionPreferences(value: unknown, fallback: EvolutionPreferences): EvolutionPreferences {
  if (!isRecord(value)) {
    return fallback
  }

  return {
    maxGenerations: normalizePositiveInteger(value.maxGenerations, fallback.maxGenerations),
    optimizationMode: normalizeEvolutionOptimizationMode(value.optimizationMode, fallback.optimizationMode),
    popSize: normalizePositiveInteger(value.popSize, fallback.popSize),
    screeningTopN: normalizePositiveInteger(value.screeningTopN, fallback.screeningTopN),
    spawnMode: normalizeEvolutionSpawnMode(value.spawnMode, fallback.spawnMode),
    strategyID: typeof value.strategyID === 'string' && value.strategyID.trim() ? value.strategyID.trim() : fallback.strategyID,
    tab: normalizeEvolutionTab(value.tab, fallback.tab),
    walkForwardEnabled: typeof value.walkForwardEnabled === 'boolean' ? value.walkForwardEnabled : fallback.walkForwardEnabled,
    walkForwardFolds: normalizePositiveInteger(value.walkForwardFolds, fallback.walkForwardFolds),
    walkForwardForwardDays: normalizePositiveInteger(value.walkForwardForwardDays, fallback.walkForwardForwardDays),
    walkForwardGenerations: normalizePositiveInteger(value.walkForwardGenerations, fallback.walkForwardGenerations),
    walkForwardPopSize: normalizePositiveInteger(value.walkForwardPopSize, fallback.walkForwardPopSize),
    walkForwardTrainDays: normalizePositiveInteger(value.walkForwardTrainDays, fallback.walkForwardTrainDays),
  }
}

function normalizeEvolutionOptimizationMode(value: unknown, fallback: EvolutionOptimizationMode): EvolutionOptimizationMode {
  return value === 'full' || value === 'quick' ? value : fallback
}

function normalizeEvolutionSpawnMode(value: unknown, fallback: EvolutionSpawnMode): EvolutionSpawnMode {
  return value === 'inherit' || value === 'random_once' ? value : fallback
}

function normalizeEvolutionTab(value: unknown, fallback: EvolutionTab): EvolutionTab {
  return value === 'optimize' || value === 'models' || value === 'library' ? value : fallback
}

function evolutionTabLabel(value: EvolutionTab) {
  const labels: Record<EvolutionTab, string> = {
    optimize: '参数优化',
    models: '模型训练',
    library: '基因库',
  }
  return labels[value]
}

function normalizePositiveInteger(value: unknown, fallback: number) {
  const number = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(number) && number > 0 ? Math.trunc(number) : fallback
}

function canPromoteGenome(genome: Genome) {
  return Boolean(genome.promote_task_id && genome.role !== 'champion')
}

function GenomeRow({
  genome,
  isPromoting,
  onPromote,
  strategyConfigKey,
}: {
  genome: Genome
  isPromoting: boolean
  onPromote: (taskID: number) => void
  strategyConfigKey?: string
}) {
  return (
    <div className={`rounded-lg border p-4 ${genome.role === 'champion' ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/[0.06]' : 'border-white/6 bg-white/[0.02]'}`}>
      <div className="grid gap-4 md:grid-cols-[0.7fr_0.8fr_0.8fr_0.8fr_1.4fr_auto] md:items-center">
        <div>
          <div className="text-base font-semibold text-slate-100">#{genome.id}</div>
          <div className="mt-1 text-sm text-slate-500">{genome.role}</div>
        </div>
        <Stat label="综合评分" value={formatScore(genome.score_total)} />
        <Stat label="最大回撤" value={formatPercent(genome.max_drawdown)} />
        <Stat label="防拟合" value={formatOverfitStatus(genome.overfit_report)} />
        <Stat label="窗口分数" value={formatWindowScores(genome.window_scores)} />
        {canPromoteGenome(genome) ? (
          <button
            className="rounded-full border border-[#2dd4bf]/20 px-4 py-2 text-sm text-[#2dd4bf] disabled:opacity-60"
            disabled={isPromoting}
            onClick={() => onPromote(genome.promote_task_id!)}
            type="button"
          >
            {genome.role === 'retired' ? '切回冠军' : '晋升为最优'}
          </button>
        ) : null}
      </div>
      <div className="mt-3 rounded-lg border border-white/6 bg-black/10 p-3 text-xs text-slate-400">参数 {formatParamSummary(genome.param_pack, strategyConfigKey)}</div>
      <div className="mt-2 text-xs text-slate-500">{formatWindowMetrics(genome.window_scores)}</div>
      <div className="mt-2 text-xs text-slate-500">{formatOverfitSummary(genome.overfit_report)}</div>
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
      <input className="mt-3 w-full bg-transparent text-lg text-slate-100 outline-none" onChange={(event) => onChange(event.target.value)} type={type} value={value} />
    </label>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function windowScoresByName(scores?: WindowScore[] | null) {
  return (
    scores?.reduce<Record<string, number>>((acc, item) => {
      acc[item.window] = item.score
      return acc
    }, {}) ?? {}
  )
}

function formatScore(value?: number | null) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '—'
  }
  return value.toFixed(4)
}

function formatRole(value?: string | null) {
  if (!value) {
    return '—'
  }
  const labels: Record<string, string> = {
    champion: 'champion',
    challenger: 'challenger',
    retired: 'retired',
  }
  return labels[value] ?? value
}

function isEvolutionTaskInProgress(task?: Pick<EvolutionTask, 'status'> | null) {
  return task?.status === 'pending' || task?.status === 'running'
}

function formatProgressPercent(value?: number | null) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return 0
  }
  return Math.round(Math.max(0, Math.min(1, value)) * 100)
}

function formatCacheStats(diagnostics?: EvolutionDiagnostics | null) {
  if (!diagnostics) {
    return '—'
  }
  const hits = (diagnostics.fitness_cache_hits ?? 0) + (diagnostics.window_cache_hits ?? 0)
  const misses = (diagnostics.fitness_cache_misses ?? 0) + (diagnostics.window_cache_misses ?? 0)
  return `${hits}/${hits + misses}`
}

function formatWindowCounts(counts?: Record<string, number> | null) {
  if (!counts) {
    return '—'
  }
  const labels = ['6m', '2y', '5y', 'full']
  return labels.map((label) => `${label}:${counts[label] ?? 0}`).join(' · ')
}

function formatTaskStatus(value?: string | null, syncing = false) {
  if (syncing && !isEvolutionTaskInProgress(value ? { status: value } : null)) {
    return '同步中'
  }
  if (!value) {
    return '—'
  }
  const labels: Record<string, string> = {
    pending: '等待中',
    running: '运行中',
    succeeded: '已完成',
    failed: '失败',
  }
  return labels[value] ?? value
}

function taskStatusMessage(task: EvolutionTask | null, syncing: boolean) {
  if (syncing && !isEvolutionTaskInProgress(task)) {
    return '正在同步最新优化任务状态。'
  }
  if (task?.status === 'pending') {
    return '任务已提交，等待计算开始。'
  }
  return '任务正在运行，进度会自动刷新。'
}

function formatTaskTitle(task: EvolutionTask | null) {
  if (!task) {
    return '当前策略还没有优化任务'
  }
  if (task.id <= 0) {
    return `任务创建中 · ${task.strategy_id}`
  }
  return `任务 #${task.id} · ${task.strategy_id}`
}

function formatWindowScores(scores?: WindowScore[] | null) {
  const items = scores ?? []
  return items.map((item) => `${item.window}:${item.score.toFixed(2)}`).join(' · ') || '—'
}

function formatWindowMetrics(scores?: WindowScore[] | null) {
  const items = scores ?? []
  return (
    items
      .map((item) => `${item.window} ROI ${formatPercent(item.roi, 1)} / DD ${formatPercent(item.max_dd, 1)} / Alpha ${formatPercent(item.alpha, 1)}`)
      .join(' · ') || '—'
  )
}

function formatOverfitStatus(report?: OverfitReport | null) {
  if (!report) {
    return '—'
  }
  const suffix = report.can_promote ? 'manual' : 'blocked'
  return `${report.status} · ${suffix}`
}

function formatOverfitSummary(report?: OverfitReport | null) {
  if (!report) {
    return '防拟合审查：—'
  }
  const worst = report.worst_window ? `${report.worst_window} ${formatScore(report.worst_slice_score)}` : '—'
  const profile = report.scoring_profile ? ` · ${report.scoring_profile}` : ''
  const absoluteDD = typeof report.max_absolute_drawdown === 'number' ? ` · 绝对回撤 ${formatPercent(report.max_absolute_drawdown, 1)}` : ''
  const recentNegative =
    typeof report.recent_negative_window_count === 'number' ? ` · 近期负窗口 ${report.recent_negative_window_count}` : ''
  const wfo = report.walk_forward_report
    ? ` · WFO ${report.walk_forward_report.status} ${report.walk_forward_report.passed_fold_count}/${report.walk_forward_report.fold_count}, adjusted ${formatScore(report.walk_forward_report.selected_adjusted_score)}, worst ${formatScore(report.walk_forward_report.worst_forward_score)}`
    : ''
  const warnings = report.warnings?.length ? ` · ${report.warnings.join(', ')}` : ''
  return `防拟合审查：最弱窗口 ${worst}${profile} · 负窗口 ${report.negative_window_count}/${report.window_count} · 超额回撤 ${formatPercent(report.max_excess_drawdown, 1)}${absoluteDD}${recentNegative}${wfo}${warnings}`
}

function formatParamSummary(paramPack: unknown, preferredConfigKey?: string) {
  const config = extractParamConfig(paramPack, preferredConfigKey)
  if (!config) {
    return '—'
  }

  const keys = [
    'reversal_n',
    'bottom_lookback_n',
    'top_exit_n',
    'entry_n',
    'exit_n',
    'hard_exit_n',
    'average_cycle_days',
    'sma_200d',
    'sma_20w',
    'bottom_core_buy_score',
    'top_core_sell_score',
    'buy_tier_2_threshold',
    'buy_tier_3_cap',
    'sell_reduce_threshold',
    'drawdown_pause_threshold',
    'max_position',
    'vol_n',
    'cooldown_bars',
    'hold_weight',
    'bottom_probe_weight',
    'top_escape_weight',
    'float_overlay_weight',
    'runner_profit_pct',
    'runner_trailing_stop_pct',
    'min_runner_weight',
    'sigma_target',
    'base_weight',
    'cash_weight',
    'max_weight_cap',
    'rebalance_band',
    'max_weight_step',
  ]

  return keys
    .filter((key) => key in config)
    .slice(0, 8)
    .map((key) => `${paramLabel(key)} ${formatParamValue(config[key])}`)
    .join(' · ') || '—'
}

function extractParamConfig(paramPack: unknown, preferredConfigKey?: string): Record<string, unknown> | null {
  if (!isRecord(paramPack)) {
    return null
  }

  if (preferredConfigKey && isRecord(paramPack[preferredConfigKey])) {
    return paramPack[preferredConfigKey]
  }

  const composite = paramPack['cyclesig_donchian_btc_spot_config']
  if (isRecord(composite)) {
    return {
      ...(isRecord(composite.chromosome) ? composite.chromosome : {}),
      ...(isRecord(composite.donchian_config) ? composite.donchian_config : {}),
    }
  }

  const configKeys = [
    'cycleguard_btc_spot_config',
    'cyclepivot_btc_spot_config',
    'cyclebreak_btc_spot_config',
    'cyclesig_btc_spot_config',
    'donchian_btc_spot_config',
    'trendvol_btc_spot_config',
    'sigbalance_btc_spot_config',
    'chromosome',
  ]
  for (const key of configKeys) {
    if (isRecord(paramPack[key])) {
      return paramPack[key]
    }
  }
  return paramPack
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function formatParamValue(value: unknown) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return String(value)
  }
  if (Number.isInteger(value)) {
    return String(value)
  }
  return String(Number(value.toFixed(Math.abs(value) < 1 ? 4 : 3)))
}

function paramLabel(key: string) {
  const labels: Record<string, string> = {
    entry_n: 'entry',
    bottom_lookback_n: 'bottom',
    top_exit_n: 'topExit',
    exit_n: 'exit',
    hard_exit_n: 'hardExit',
    vol_n: 'vol',
    cooldown_bars: 'cooldown',
    hold_weight: 'hold',
    bottom_probe_weight: 'probe',
    top_escape_weight: 'escape',
    float_overlay_weight: 'float',
    runner_profit_pct: 'runner+',
    runner_trailing_stop_pct: 'runnerStop',
    min_runner_weight: 'runnerMin',
    sigma_target: 'sigma',
    base_weight: 'base',
    cash_weight: 'cash',
    max_weight_cap: 'cap',
    rebalance_band: 'band',
    max_weight_step: 'step',
    reversal_n: 'reversal',
    average_cycle_days: 'cycle',
    sma_200d: 'sma200',
    sma_20w: 'sma20w',
    bottom_core_buy_score: 'bottomBuy',
    top_core_sell_score: 'topSell',
    buy_tier_2_threshold: 'tier2',
    buy_tier_3_cap: 'tier3Cap',
    sell_reduce_threshold: 'sell',
    drawdown_pause_threshold: 'pause',
    max_position: 'maxPos',
  }
  return labels[key] ?? key
}
