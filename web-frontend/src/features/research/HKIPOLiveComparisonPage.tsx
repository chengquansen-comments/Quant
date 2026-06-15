import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Calculator, RefreshCw } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  formatHKIPOModelDisplayID,
  getHKIPOLiveComparison,
  getHKIPOModelComponents,
  updateHKIPOUnlistedPublicSubscriptionMultiples,
  type HKIPOModel,
  type HKIPOModelBundle,
  type HKIPOModelType,
  type HKIPOLiveComparisonBatch,
  type HKIPOLiveCandidate,
  type HKIPOLiveComparisonPlan,
  type HKIPOLiveLadderEvaluation,
  type HKIPOLivePlanLeg,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'
import { HKIPONavTabs } from './HKIPONavTabs'

const defaultStartingCashHKD = 1_000_000
const financingLeverage = 10
const stockConnectReferenceMarketCapHKD = 5_000_000_000

export function HKIPOLiveComparisonPage() {
  const queryClient = useQueryClient()
  const [cashInput, setCashInput] = useState(String(defaultStartingCashHKD))
  const [startingCashHKD, setStartingCashHKD] = useState(defaultStartingCashHKD)
  const [selectedBatchID, setSelectedBatchID] = useState('')
  const [selectedAllocationModelID, setSelectedAllocationModelID] = useState('')
  const [selectedSubscriptionModelID, setSelectedSubscriptionModelID] = useState('')
  const [selectedReturnModelID, setSelectedReturnModelID] = useState('')
  const [selectedDecisionModelID, setSelectedDecisionModelID] = useState('')
  const [publicMultipleInputs, setPublicMultipleInputs] = useState<Record<string, string>>({})
  const [appliedPublicMultipleOverrides, setAppliedPublicMultipleOverrides] = useState<Record<string, number>>({})
  const parsedCashInput = parseCashInput(cashInput)
  const cashInputValid = parsedCashInput > 0
  const publicMultipleOverrideKey = useMemo(() => serializePublicMultipleOverrides(appliedPublicMultipleOverrides), [appliedPublicMultipleOverrides])
  const selectedModelKey = `${selectedAllocationModelID}|${selectedSubscriptionModelID}|${selectedReturnModelID}|${selectedDecisionModelID}`
  const modelComponentsQuery = useQuery({
    queryKey: ['hkipo-model-components'],
    queryFn: getHKIPOModelComponents,
  })
  const liveComparisonQuery = useQuery({
    queryKey: [
      'hkipo-live-comparison',
      startingCashHKD,
      financingLeverage,
      publicMultipleOverrideKey,
      selectedAllocationModelID,
      selectedSubscriptionModelID,
      selectedReturnModelID,
      selectedDecisionModelID,
    ],
    queryFn: () => getHKIPOLiveComparison({
      starting_cash_hkd: startingCashHKD,
      financing_leverage: financingLeverage,
      limit: 3,
      plan_scope: 'essential',
      public_subscription_multiples: appliedPublicMultipleOverrides,
      allocation_model_id: selectedAllocationModelID || undefined,
      subscription_model_id: selectedSubscriptionModelID || undefined,
      return_model_id: selectedReturnModelID || undefined,
      decision_model_id: selectedDecisionModelID || undefined,
    }),
  })
  const publicMultipleMutation = useMutation({
    mutationFn: updateHKIPOUnlistedPublicSubscriptionMultiples,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['hkipo-live-comparison'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-unlisted-subscriptions'] })
    },
  })

  const batches = useMemo(() => {
    const data = liveComparisonQuery.data
    if (!data) {
      return []
    }
    if (data.batches?.length) {
      return data.batches
    }
    return [{
      id: 'legacy',
      decision_ms: data.as_of_ms,
      candidates: data.candidates ?? [],
      plans: data.plans ?? [],
    }]
  }, [liveComparisonQuery.data])
  useEffect(() => {
    if (batches.length === 0) {
      if (selectedBatchID !== '') {
        setSelectedBatchID('')
      }
      return
    }
    if (!selectedBatchID || !batches.some((batch) => batch.id === selectedBatchID)) {
      setSelectedBatchID(batches[0].id)
    }
  }, [batches, selectedBatchID])

  const selectedBatch = batches.find((batch) => batch.id === selectedBatchID) ?? batches[0]
  useEffect(() => {
    if (!selectedBatch) {
      return
    }
    setPublicMultipleInputs((previous) => {
      const next = { ...previous }
      for (const candidate of selectedBatch.candidates) {
        if (next[candidate.stock_code] === undefined && candidate.manual_public_subscription_multiple && candidate.manual_public_subscription_multiple > 0) {
          next[candidate.stock_code] = String(candidate.manual_public_subscription_multiple)
        }
      }
      return next
    })
  }, [selectedBatch])
  const selectedBatchIndex = selectedBatch ? batches.findIndex((batch) => batch.id === selectedBatch.id) : -1
  const selectedPlans = useMemo(
    () => (selectedBatch?.plans ?? []).filter((plan) => plan.kind !== 'model'),
    [selectedBatch],
  )
  const candidateCount = selectedBatch?.candidates.length ?? 0
  const bestNetPlan = bestBy(selectedPlans, (plan) => plan.summary.expected_net_hkd)
  const bestROIPlan = bestBy(selectedPlans.filter((plan) => plan.summary.subscribe_count > 0), (plan) => plan.summary.expected_cash_roi)
  const loading = liveComparisonQuery.isLoading || liveComparisonQuery.isFetching || modelComponentsQuery.isLoading || publicMultipleMutation.isPending
  const errorMessage = liveComparisonQuery.error instanceof Error
    ? liveComparisonQuery.error.message
    : modelComponentsQuery.error instanceof Error
      ? modelComponentsQuery.error.message
      : ''
  const displayedStartingCashHKD = liveComparisonQuery.data?.starting_cash_hkd ?? startingCashHKD
  const currentBundle = selectedPlans.find((plan) => plan.kind === 'model_bundle')?.model_bundle ?? modelComponentsQuery.data?.bundle

  function handleCapitalSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!cashInputValid) {
      return
    }
    setStartingCashHKD(roundHKD(parsedCashInput))
  }

  function handlePublicMultipleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedBatch || !publicMultipleInputsValid(selectedBatch.candidates, publicMultipleInputs)) {
      return
    }
    const overrides = collectPublicMultipleOverrides(selectedBatch.candidates, publicMultipleInputs)
    setAppliedPublicMultipleOverrides(overrides)
    publicMultipleMutation.mutate(collectPublicMultipleUpdates(selectedBatch.candidates, publicMultipleInputs))
  }

  return (
    <div className="space-y-4">
      <HKIPONavTabs />
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">未上市打新预测</h1>
          <div className="mt-2 text-sm text-slate-500">
            {liveComparisonQuery.data?.as_of_ms ? formatDateTime(liveComparisonQuery.data.as_of_ms) : '—'}
          </div>
        </div>
        <button
          className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/[0.03] px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
          disabled={loading}
          onClick={() => liveComparisonQuery.refetch()}
          type="button"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          刷新
        </button>
      </div>

      {errorMessage ? <Card className="border-rose-500/20 p-4 text-sm text-rose-300">{errorMessage}</Card> : null}

      <Card className="p-4">
        <form className="grid gap-3 md:grid-cols-[minmax(240px,360px)_auto_1fr] md:items-end" onSubmit={handleCapitalSubmit}>
          <label className="block">
            <span className="text-sm font-medium text-slate-300">投入资金</span>
            <div className="mt-2 flex items-center gap-2 rounded-lg border border-white/8 bg-black/20 px-3 py-2 focus-within:border-[#2dd4bf]/40">
              <span className="text-sm text-slate-500">HK$</span>
              <input
                className="w-full bg-transparent text-sm font-medium text-slate-100 outline-none placeholder:text-slate-600"
                inputMode="decimal"
                min="1"
                onChange={(event) => setCashInput(event.target.value)}
                placeholder="1000000"
                type="number"
                value={cashInput}
              />
            </div>
          </label>
          <button
            className="inline-flex h-10 items-center justify-center gap-2 rounded-full border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-4 text-sm font-medium text-[#2dd4bf] transition hover:bg-[#2dd4bf]/15 disabled:cursor-not-allowed disabled:border-white/8 disabled:bg-white/[0.03] disabled:text-slate-500"
            disabled={!cashInputValid || loading}
            type="submit"
          >
            <Calculator className="h-4 w-4" />
            统一演算
          </button>
          <div className="text-sm text-slate-500">
            当前按 HK$ {formatMoney(displayedStartingCashHKD)}、{formatMoney(financingLeverage)} 倍融资额度统一计算。
            {!cashInputValid ? <span className="ml-2 text-rose-300">请输入大于 0 的金额。</span> : null}
          </div>
        </form>
      </Card>

      <ModelBundleSelector
        bundle={currentBundle}
        components={modelComponentsQuery.data?.components ?? []}
        disabled={loading}
        selectedAllocationModelID={selectedAllocationModelID}
        selectedSubscriptionModelID={selectedSubscriptionModelID}
        selectedDecisionModelID={selectedDecisionModelID}
        selectedReturnModelID={selectedReturnModelID}
        onAllocationChange={setSelectedAllocationModelID}
        onSubscriptionChange={setSelectedSubscriptionModelID}
        onDecisionChange={setSelectedDecisionModelID}
        onReturnChange={setSelectedReturnModelID}
      />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        <Stat label="申购批次" value={selectedBatch ? `${selectedBatchIndex + 1}/${batches.length}` : '0'} />
        <Stat label="本批候选" value={String(candidateCount)} />
        <Stat label="总现金额度" value={`HK$ ${formatMoney(displayedStartingCashHKD)}`} />
        <Stat label="最高预期净额" value={bestNetPlan ? `HK$ ${formatMoney(bestNetPlan.summary.expected_net_hkd)}` : '—'} tone={(bestNetPlan?.summary.expected_net_hkd ?? 0) >= 0 ? 'up' : 'down'} />
        <Stat label="最高资金 ROI" value={bestROIPlan ? formatPercent(bestROIPlan.summary.expected_cash_roi) : '—'} tone={(bestROIPlan?.summary.expected_cash_roi ?? 0) >= 0 ? 'up' : 'down'} />
      </div>

      <BatchSelector
        batches={batches}
        disabled={loading}
        selectedBatchID={selectedBatch?.id ?? ''}
        onChange={setSelectedBatchID}
      />
      {selectedBatch ? (
        <PublicMultipleOverrideForm
          appliedOverrides={appliedPublicMultipleOverrides}
          candidates={selectedBatch.candidates}
          disabled={loading}
          inputs={publicMultipleInputs}
          onChange={(stockCode, value) => setPublicMultipleInputs((previous) => ({ ...previous, [stockCode]: value }))}
          onSubmit={handlePublicMultipleSubmit}
        />
      ) : null}
      {selectedBatch ? <LiveBatchSection batch={selectedBatch} index={selectedBatchIndex} loading={loading} modelKey={selectedModelKey} /> : null}
      {!loading && batches.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-500">暂无未上市候选</Card>
      ) : null}
    </div>
  )
}

function BatchSelector({
  batches,
  disabled,
  selectedBatchID,
  onChange,
}: {
  batches: HKIPOLiveComparisonBatch[]
  disabled: boolean
  selectedBatchID: string
  onChange: (value: string) => void
}) {
  return (
    <Card className="p-4">
      <label className="block max-w-xl">
        <span className="text-sm font-medium text-slate-300">选择批次</span>
        <select
          className="mt-2 h-10 w-full rounded-lg border border-white/8 bg-black/20 px-3 text-sm font-medium text-slate-100 outline-none transition focus:border-[#2dd4bf]/40 disabled:cursor-not-allowed disabled:text-slate-500"
          disabled={disabled || batches.length === 0}
          onChange={(event) => onChange(event.target.value)}
          value={selectedBatchID}
        >
          {batches.map((batch, index) => (
            <option className="bg-slate-950 text-slate-100" key={batch.id} value={batch.id}>
              {formatBatchOptionLabel(batch, index)}
            </option>
          ))}
        </select>
      </label>
    </Card>
  )
}

function ModelBundleSelector({
  bundle,
  components,
  disabled,
  selectedAllocationModelID,
  selectedSubscriptionModelID,
  selectedReturnModelID,
  selectedDecisionModelID,
  onAllocationChange,
  onSubscriptionChange,
  onReturnChange,
  onDecisionChange,
}: {
  bundle?: HKIPOModelBundle
  components: HKIPOModel[]
  disabled: boolean
  selectedAllocationModelID: string
  selectedSubscriptionModelID: string
  selectedReturnModelID: string
  selectedDecisionModelID: string
  onAllocationChange: (value: string) => void
  onSubscriptionChange: (value: string) => void
  onReturnChange: (value: string) => void
  onDecisionChange: (value: string) => void
}) {
  const allocationModels = useMemo(() => selectableModels(components, 'allocation'), [components])
  const subscriptionModels = useMemo(() => selectableModels(components, 'subscription'), [components])
  const returnModels = useMemo(() => selectableModels(components, 'return'), [components])
  const decisionModels = useMemo(() => selectableModels(components, 'decision'), [components])
  return (
    <Card className="p-4">
      <div className="grid gap-3 xl:grid-cols-[1fr_1fr_1fr_1fr_auto] xl:items-end">
        <ModelSelect
          disabled={disabled}
          label="中签模型"
          modelType="allocation"
          models={allocationModels}
          value={selectedAllocationModelID}
          onChange={onAllocationChange}
        />
        <ModelSelect
          disabled={disabled}
          label="申购倍数模型"
          modelType="subscription"
          models={subscriptionModels}
          value={selectedSubscriptionModelID}
          onChange={onSubscriptionChange}
        />
        <ModelSelect
          disabled={disabled}
          label="涨幅模型"
          modelType="return"
          models={returnModels}
          value={selectedReturnModelID}
          onChange={onReturnChange}
        />
        <ModelSelect
          disabled={disabled}
          label="决策模型"
          modelType="decision"
          models={decisionModels}
          value={selectedDecisionModelID}
          onChange={onDecisionChange}
        />
        <div className="rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2 text-xs leading-relaxed text-slate-400">
          <div className="font-medium text-slate-300">当前组合</div>
          <div className="mt-1 flex flex-wrap gap-1.5">
            <span>{formatBundleComponent('allocation', bundle?.allocation_model_id, bundle?.allocation.display_id)}</span>
            <span>{formatBundleComponent('subscription', bundle?.subscription_model_id, bundle?.subscription.display_id)}</span>
            <span>{formatBundleComponent('return', bundle?.return_model_id, bundle?.return.display_id)}</span>
            <span>{formatBundleComponent('decision', bundle?.decision_model_id, bundle?.decision.display_id)}</span>
          </div>
        </div>
      </div>
    </Card>
  )
}

function ModelSelect({
  disabled,
  label,
  modelType,
  models,
  value,
  onChange,
}: {
  disabled: boolean
  label: string
  modelType: HKIPOModelType
  models: HKIPOModel[]
  value: string
  onChange: (value: string) => void
}) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-300">{label}</span>
      <select
        className="mt-2 h-10 w-full rounded-lg border border-white/8 bg-black/20 px-3 text-sm font-medium text-slate-100 outline-none transition focus:border-[#2dd4bf]/40 disabled:cursor-not-allowed disabled:text-slate-500"
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        value={value}
      >
        <option className="bg-slate-950 text-slate-100" value="">当前 Champion</option>
        {models.map((model) => (
          <option className="bg-slate-950 text-slate-100" key={model.id} value={model.id}>
            {formatModelOption(modelType, model)}
          </option>
        ))}
      </select>
    </label>
  )
}

function PublicMultipleOverrideForm({
  appliedOverrides,
  candidates,
  disabled,
  inputs,
  onChange,
  onSubmit,
}: {
  appliedOverrides: Record<string, number>
  candidates: HKIPOLiveCandidate[]
  disabled: boolean
  inputs: Record<string, string>
  onChange: (stockCode: string, value: string) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  const valid = publicMultipleInputsValid(candidates, inputs)
  return (
    <Card className="p-4">
      <form className="space-y-4" onSubmit={onSubmit}>
        <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">申购倍数手动输入</h2>
            <div className="mt-1 text-sm text-slate-500">模型推算倍数和手动倍数会同时保存；有手动值时，后续预测和方案优先使用手动值。</div>
          </div>
          <button
            className="inline-flex h-10 items-center justify-center gap-2 rounded-full border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-4 text-sm font-medium text-[#2dd4bf] transition hover:bg-[#2dd4bf]/15 disabled:cursor-not-allowed disabled:border-white/8 disabled:bg-white/[0.03] disabled:text-slate-500"
            disabled={disabled || !valid || candidates.length === 0}
            type="submit"
          >
            <Calculator className="h-4 w-4" />
            应用并重算
          </button>
        </div>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {candidates.map((candidate) => {
            const applied = appliedOverrides[candidate.stock_code] ?? candidate.manual_public_subscription_multiple
            const placeholder = candidate.public_subscription_multiple && candidate.public_subscription_multiple > 0
              ? String(candidate.public_subscription_multiple)
              : candidate.model_public_subscription_multiple && candidate.model_public_subscription_multiple > 0
                ? String(candidate.model_public_subscription_multiple)
                : candidate.forecast_public_subscription_multiple && candidate.forecast_public_subscription_multiple > 0
                  ? String(candidate.forecast_public_subscription_multiple)
                : ''
            const raw = inputs[candidate.stock_code] ?? ''
            const invalid = raw.trim() !== '' && parseMultipleInput(raw) <= 0
            return (
              <label className="block rounded-lg border border-white/8 bg-white/[0.02] px-3 py-3" key={candidate.stock_code}>
                <span className="flex items-center justify-between gap-3 text-sm font-medium text-slate-200">
                  <span>{candidate.stock_code}</span>
                  <span className="truncate text-xs font-normal text-slate-500">{stockDisplayName(candidate)}</span>
                </span>
                <div className={`mt-2 flex items-center gap-2 rounded-lg border bg-black/20 px-3 py-2 ${invalid ? 'border-rose-500/40' : 'border-white/8 focus-within:border-[#2dd4bf]/40'}`}>
                  <input
                    className="w-full bg-transparent text-sm font-medium text-slate-100 outline-none placeholder:text-slate-600"
                    disabled={disabled}
                    inputMode="decimal"
                    min="0"
                    onChange={(event) => onChange(candidate.stock_code, event.target.value)}
                    placeholder={placeholder || '输入公开倍数'}
                    step="0.01"
                    type="number"
                    value={raw}
                  />
                  <span className="text-sm text-slate-500">倍</span>
                </div>
                <div className="mt-2 flex items-center justify-between gap-2 text-xs text-slate-500">
                  <span>模型 <ForecastMultiple forecast={candidate.model_public_subscription_multiple ?? candidate.forecast_public_subscription_multiple} /></span>
                  {applied ? <span className="text-[#2dd4bf]">手动 {formatMoney(applied)}x</span> : null}
                </div>
                {invalid ? <div className="mt-1 text-xs text-rose-300">请输入大于 0 的倍数。</div> : null}
              </label>
            )
          })}
        </div>
      </form>
    </Card>
  )
}

function LiveBatchSection({ batch, index, loading, modelKey }: { batch: HKIPOLiveComparisonBatch; index: number; loading: boolean; modelKey: string }) {
  const visiblePlans = batch.plans.filter((plan) => plan.kind !== 'model')
  const bestNetPlan = bestBy(visiblePlans, (plan) => plan.summary.expected_net_hkd)
  const bestROIPlan = bestBy(visiblePlans.filter((plan) => plan.summary.subscribe_count > 0), (plan) => plan.summary.expected_cash_roi)
  const modelPlan = visiblePlans.find((plan) => plan.kind === 'model_bundle') ?? visiblePlans[0]
  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-1 border-t border-white/6 pt-5">
        <h2 className="text-xl font-semibold text-slate-100">申购批次 {index + 1}</h2>
        <div className="text-sm text-slate-500">
          申购日 {formatDateTime(batch.decision_ms).split(' ')[0]}，上市 {formatBatchListingRange(batch)}
        </div>
      </div>
      <SectionHeader title="预测输入" description="模型推算和手动倍数在这里外显；有手动倍数时，方案推演优先使用手动值。" />
      <CandidateTable candidates={batch.candidates} loading={loading} />
      <SectionHeader title="打新方案" description="这里只展示 baseline 与当前模型组合，隐藏的 challenger 对比不再拖慢未上市页。" />
      <PlanSummaryTable plans={visiblePlans} bestNetPlanID={bestNetPlan?.id} bestROIPlanID={bestROIPlan?.id} loading={loading} />
      <PlanLegTabs key={`${batch.id}-${modelKey}`} plans={visiblePlans} />
      <SectionHeader title="上市后对比" description="新股上市或结果回填后，对照预测首日、预期配售和实际表现。" />
      <PredictionActualComparison candidates={batch.candidates} plan={modelPlan} loading={loading} />
    </section>
  )
}

function SectionHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="border-t border-white/6 pt-4">
      <h2 className="text-lg font-semibold text-slate-100">{title}</h2>
      <div className="mt-1 text-sm text-slate-500">{description}</div>
    </div>
  )
}

function PredictionActualComparison({ candidates, plan, loading }: { candidates: HKIPOLiveCandidate[]; plan?: HKIPOLiveComparisonPlan; loading: boolean }) {
  const legByCode = useMemo(() => {
    const out = new Map<string, HKIPOLivePlanLeg>()
    for (const leg of plan?.legs ?? []) {
      out.set(leg.stock_code, leg)
    }
    return out
  }, [plan])
  return (
    <Card className="overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-[1120px] table-fixed divide-y divide-white/6">
          <thead className="bg-white/[0.02]">
            <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
              <th className="w-64 px-5 py-3 font-medium">股票</th>
              <th className="px-5 py-3 text-right font-medium">预测动作</th>
              <th className="px-5 py-3 text-right font-medium">预测首日</th>
              <th className="px-5 py-3 text-right font-medium">实际首日</th>
              <th className="px-5 py-3 text-right font-medium">预测配售率</th>
              <th className="px-5 py-3 text-right font-medium">实际配售率</th>
              <th className="px-5 py-3 text-right font-medium">实际一周</th>
              <th className="px-5 py-3 text-right font-medium">状态</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {candidates.map((candidate) => {
              const leg = legByCode.get(candidate.stock_code)
              const hasActual = hasActualResult(candidate)
              return (
                <tr className="text-sm text-slate-300" key={`${candidate.stock_code}-${candidate.decision_ms}-actual`}>
                  <td className="whitespace-normal break-words px-5 py-3 font-semibold leading-snug text-slate-100">
                    <div>{stockDisplayName(candidate)}</div>
                    <div className="mt-1 text-xs font-normal text-slate-500">{stockSecondaryName(candidate)}</div>
                    <div className="mt-1 font-mono text-xs font-normal text-slate-600">{candidate.stock_code}</div>
                  </td>
                  <td className="px-5 py-3 text-right">{leg?.action === 'SUBSCRIBE' ? '申购' : leg ? '跳过' : '-'}</td>
                  <td className="px-5 py-3 text-right">{leg ? formatPercent(leg.expected_day1_return_pct) : '-'}</td>
                  <td className={`px-5 py-3 text-right ${toneForOptional(candidate.actual_day1_return_pct)}`}>{formatOptionalSignedPercent(candidate.actual_day1_return_pct)}</td>
                  <td className="px-5 py-3 text-right">{leg ? formatPercent(leg.allocation_rate) : '-'}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.actual_allocation_rate)}</td>
                  <td className={`px-5 py-3 text-right ${toneForOptional(candidate.actual_week1_return_pct)}`}>{formatOptionalSignedPercent(candidate.actual_week1_return_pct)}</td>
                  <td className="px-5 py-3 text-right">{hasActual ? '已回填' : '等待上市/结果'}</td>
                </tr>
              )
            })}
            {!loading && candidates.length === 0 ? (
              <tr>
                <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={8}>
                  暂无可对比记录
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function CandidateTable({ candidates, loading }: { candidates: HKIPOLiveCandidate[]; loading: boolean }) {
  return (
    <Card className="overflow-hidden">
      <div className="border-b border-white/6 px-5 py-4">
        <h2 className="text-lg font-semibold text-slate-100">候选股</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-[4600px] table-fixed divide-y divide-white/6">
          <thead className="bg-white/[0.02]">
            <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
              <th className="w-24 px-5 py-3 font-medium">代码</th>
              <th className="w-80 px-5 py-3 font-medium">名称</th>
              <th className="w-44 px-5 py-3 font-medium">行业</th>
              <th className="px-5 py-3 text-right font-medium">保荐分</th>
              <th className="w-80 px-5 py-3 font-medium">保荐人</th>
              <th className="px-5 py-3 text-right font-medium">联席分</th>
              <th className="px-5 py-3 text-right font-medium">保荐样本</th>
              <th className="px-5 py-3 text-right font-medium">保荐Alpha</th>
              <th className="px-5 py-3 text-right font-medium">保荐胜/破</th>
              <th className="w-32 px-5 py-3 font-medium">上市日</th>
              <th className="px-5 py-3 text-right font-medium">发行价</th>
              <th className="px-5 py-3 text-right font-medium">每手股数</th>
              <th className="px-5 py-3 text-right font-medium">锁资天</th>
              <th className="px-5 py-3 text-right font-medium">发行规模</th>
              <th className="px-5 py-3 text-right font-medium">市值</th>
              <th className="px-5 py-3 text-right font-medium">入通参考涨幅</th>
              <th className="px-5 py-3 text-right font-medium">发行/市值</th>
              <th className="px-5 py-3 text-right font-medium">公开发售</th>
              <th className="px-5 py-3 text-right font-medium">基石</th>
              <th className="w-72 px-5 py-3 text-right font-medium">申购阶梯</th>
              <th className="px-5 py-3 text-right font-medium">一手率</th>
              <th className="px-5 py-3 text-right font-medium">公开倍数</th>
              <th className="px-5 py-3 text-right font-medium">模型倍数</th>
              <th className="px-5 py-3 text-right font-medium">手动倍数</th>
              <th className="px-5 py-3 text-right font-medium">有效来源</th>
              <th className="px-5 py-3 text-right font-medium">孖展倍数</th>
              <th className="px-5 py-3 text-right font-medium">国际倍数</th>
              <th className="px-5 py-3 text-right font-medium">近期均值</th>
              <th className="px-5 py-3 text-right font-medium">近期胜率</th>
              <th className="px-5 py-3 text-right font-medium">近期破发</th>
              <th className="px-5 py-3 text-right font-medium">动量</th>
              <th className="px-5 py-3 text-right font-medium">波动</th>
              <th className="px-5 py-3 text-right font-medium">30日密度</th>
              <th className="px-5 py-3 text-right font-medium">收入增速</th>
              <th className="px-5 py-3 text-right font-medium">毛利率</th>
              <th className="px-5 py-3 text-right font-medium">净利率</th>
              <th className="px-5 py-3 text-right font-medium">费率</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {candidates.map((candidate) => {
              const connectReturnPct = stockConnectReferenceReturnPct(candidate)
              return (
                <tr className="text-sm text-slate-300" key={`${candidate.stock_code}-${candidate.decision_ms}`}>
                  <td className="px-5 py-3 font-semibold text-slate-100">{candidate.stock_code}</td>
                  <td className="whitespace-normal break-words px-5 py-3 leading-snug text-slate-200">
                    <div>{stockDisplayName(candidate)}</div>
                    <div className="mt-1 text-xs text-slate-500">{stockSecondaryName(candidate)}</div>
                  </td>
                  <td className="whitespace-normal break-words px-5 py-3 leading-snug text-slate-400">{candidate.industry || '—'}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalNumber(candidate.sponsor_score)}</td>
                  <td className="whitespace-normal break-words px-5 py-3 leading-snug text-slate-400">{candidate.sponsors || '—'}</td>
                  <td className="px-5 py-3 text-right">
                    <div>{formatOptionalNumber(candidate.sponsor_syndicate_top_score)}</div>
                    <div className="text-[11px] text-slate-500">均 {formatOptionalNumber(candidate.sponsor_syndicate_avg_score)}</div>
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div>{formatOptionalNumber(candidate.sponsor_history_sample_count)}</div>
                    <div className="text-[11px] text-slate-500">衰减 {formatOptionalNumber(candidate.sponsor_history_decayed_count)}</div>
                    <div className="text-[11px] text-slate-500">近端 {formatOptionalNumber(candidate.sponsor_history_recent_count)}</div>
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div>{formatSignedPercent(candidate.sponsor_history_alpha)}</div>
                    <div className="text-[11px] text-slate-500">置信 {formatOptionalPercent(candidate.sponsor_history_confidence)}</div>
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div>{formatOptionalPercent(candidate.sponsor_history_win_rate)}</div>
                    <div className="text-[11px] text-slate-500">破 {formatOptionalPercent(candidate.sponsor_history_break_rate)}</div>
                  </td>
                  <td className="px-5 py-3 text-slate-400">{candidate.listing_ms ? formatDateTime(candidate.listing_ms).split(' ')[0] : '—'}</td>
                  <td className="px-5 py-3 text-right">HK$ {formatMoney(candidate.offer_price_hkd)}</td>
                  <td className="px-5 py-3 text-right">{candidate.board_lot_size.toLocaleString()}</td>
                  <td className="px-5 py-3 text-right">{candidate.days_locked || '—'}</td>
                  <td className="px-5 py-3 text-right">{formatCompactHKD(candidate.offer_size_hkd)}</td>
                  <td className="px-5 py-3 text-right">{formatCompactHKD(candidate.market_cap_hkd)}</td>
                  <td className={`px-5 py-3 text-right ${stockConnectReferenceTone(connectReturnPct)}`}>{formatStockConnectReferenceReturnPct(connectReturnPct)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.offer_to_market_cap_pct)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.public_offer_pct)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.cornerstone_pct)}</td>
                  <td className="whitespace-normal px-5 py-2 text-right leading-tight">
                    <div>{candidate.application_tier_count || '—'} 档</div>
                    {candidate.application_lot_tiers_source ? <div className="mt-1 text-[11px] text-slate-500">{candidate.application_lot_tiers_source}</div> : null}
                    <div className="mt-1 text-xs text-slate-500">{formatLotTierPreview(candidate.application_lot_tiers)}</div>
                  </td>
                  <td className="px-5 py-3 text-right"><ForecastPercent actual={candidate.one_lot_success_rate} forecast={candidate.forecast_one_lot_success_rate} /></td>
                  <td className="px-5 py-3 text-right"><ForecastMultiple actual={candidate.public_subscription_multiple} forecast={candidate.forecast_public_subscription_multiple} /></td>
                  <td className="px-5 py-3 text-right"><ForecastMultiple forecast={candidate.model_public_subscription_multiple ?? candidate.forecast_public_subscription_multiple} /></td>
                  <td className="px-5 py-3 text-right"><ForecastMultiple actual={candidate.manual_public_subscription_multiple} /></td>
                  <td className="px-5 py-3 text-right">{publicMultipleSourceLabel(candidate.public_subscription_multiple_source)}</td>
                  <td className="px-5 py-3 text-right"><ForecastMultiple actual={candidate.margin_subscription_multiple} forecast={candidate.forecast_margin_subscription_multiple} /></td>
                  <td className="px-5 py-3 text-right"><ForecastMultiple actual={candidate.international_subscription_multiple} forecast={candidate.forecast_international_subscription_multiple} /></td>
                  <td className="px-5 py-3 text-right">{formatSignedPercent(candidate.recent_ipo_avg_return)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.recent_ipo_win_rate)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.recent_ipo_break_rate)}</td>
                  <td className="px-5 py-3 text-right">{formatSignedPercent(candidate.recent_ipo_momentum)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.recent_ipo_return_volatility)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalNumber(candidate.recent_ipo_count_30d)}</td>
                  <td className="px-5 py-3 text-right">{formatSignedPercent(candidate.revenue_growth)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.gross_margin)}</td>
                  <td className="px-5 py-3 text-right">{formatSignedPercent(candidate.net_margin)}</td>
                  <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.fee_pct)}</td>
                </tr>
              )
            })}
            {!loading && candidates.length === 0 ? (
              <tr>
                <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={37}>
                  暂无未上市候选
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function PlanSummaryTable({
  plans,
  bestNetPlanID,
  bestROIPlanID,
  loading,
}: {
  plans: HKIPOLiveComparisonPlan[]
  bestNetPlanID?: string
  bestROIPlanID?: string
  loading: boolean
}) {
  return (
    <Card className="overflow-hidden">
      <div className="border-b border-white/6 px-5 py-4">
        <h2 className="text-lg font-semibold text-slate-100">方案比较</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-[1240px] table-fixed divide-y divide-white/6">
          <thead className="bg-white/[0.02]">
            <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
              <th className="w-72 px-5 py-3 font-medium">方案</th>
              <th className="px-5 py-3 font-medium">类型</th>
              <th className="px-5 py-3 text-right font-medium">申购/跳过</th>
              <th className="px-5 py-3 text-right font-medium">申购额</th>
              <th className="px-5 py-3 text-right font-medium">现金占用</th>
              <th className="px-5 py-3 text-right font-medium">预期净额</th>
              <th className="px-5 py-3 text-right font-medium">资金 ROI</th>
              <th className="px-5 py-3 text-right font-medium">首日预期</th>
              <th className="px-5 py-3 text-right font-medium">独立首周</th>
              <th className="px-5 py-3 text-right font-medium">亏损概率</th>
              <th className="px-5 py-3 text-right font-medium">标记</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {plans.map((plan) => (
              <PlanSummaryRow
                bestNetPlanID={bestNetPlanID}
                bestROIPlanID={bestROIPlanID}
                key={plan.id}
                plan={plan}
              />
            ))}
            {!loading && plans.length === 0 ? (
              <tr>
                <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={11}>
                  暂无方案
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function PlanSummaryRow({
  plan,
  bestNetPlanID,
  bestROIPlanID,
}: {
  plan: HKIPOLiveComparisonPlan
  bestNetPlanID?: string
  bestROIPlanID?: string
}) {
  const hasSubscriptions = plan.summary.subscribe_count > 0
  const week1ReturnPct = weightedExpectedWeek1ReturnPct(plan)
  return (
    <tr className="text-sm text-slate-300">
      <td className="whitespace-normal break-words px-5 py-3 font-semibold leading-snug text-slate-100">{plan.name}</td>
      <td className="px-5 py-3">
        <KindBadge kind={plan.kind} />
      </td>
      <td className="px-5 py-3 text-right">
        {plan.summary.subscribe_count}/{plan.summary.skip_count}
      </td>
      <td className="px-5 py-3 text-right">HK$ {formatMoney(plan.summary.total_application_hkd)}</td>
      <td className="px-5 py-3 text-right">HK$ {formatMoney(plan.summary.total_cash_required_hkd)}</td>
      <td className={`px-5 py-3 text-right ${plan.summary.expected_net_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
        HK$ {formatMoney(plan.summary.expected_net_hkd)}
      </td>
      <td className={`px-5 py-3 text-right ${plan.summary.expected_cash_roi >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
        {hasSubscriptions ? formatPercent(plan.summary.expected_cash_roi) : '—'}
      </td>
      <td className={`px-5 py-3 text-right ${plan.summary.average_day1_return_pct >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
        {hasSubscriptions ? formatPercent(plan.summary.average_day1_return_pct) : '—'}
      </td>
      <td className={`px-5 py-3 text-right ${week1ReturnPct === undefined ? 'text-slate-400' : week1ReturnPct >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
        {hasSubscriptions && week1ReturnPct !== undefined ? formatPercent(week1ReturnPct) : '—'}
      </td>
      <td className="px-5 py-3 text-right">{hasSubscriptions ? formatPercent(plan.summary.average_loss_probability) : '—'}</td>
      <td className="px-5 py-3 text-right">
        <div className="flex justify-end gap-1.5">
          {plan.id === bestNetPlanID ? <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2 py-1 text-xs text-emerald-300">净额</span> : null}
          {plan.id === bestROIPlanID ? <span className="rounded-full border border-sky-500/20 bg-sky-500/10 px-2 py-1 text-xs text-sky-300">ROI</span> : null}
        </div>
      </td>
    </tr>
  )
}

function PlanLegTabs({ plans }: { plans: HKIPOLiveComparisonPlan[] }) {
  const defaultPlanID = useMemo(() => latestModelPlanID(plans), [plans])
  const [selectedPlanID, setSelectedPlanID] = useState(defaultPlanID)

  useEffect(() => {
    if (!plans.some((plan) => plan.id === selectedPlanID)) {
      setSelectedPlanID(defaultPlanID)
    }
  }, [defaultPlanID, plans, selectedPlanID])

  const selectedPlan = plans.find((plan) => plan.id === selectedPlanID)
    ?? plans.find((plan) => plan.id === defaultPlanID)
    ?? plans[0]

  if (!selectedPlan) {
    return <Card className="p-8 text-center text-sm text-slate-500">暂无方案明细</Card>
  }

  return (
    <Card className="overflow-hidden">
      <div className="border-b border-white/6 px-5 py-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <h2 className="text-lg font-semibold text-slate-100">方案明细</h2>
            <div className="mt-1 truncate text-sm text-slate-500">{selectedPlan.name}</div>
            <PlanBundleLine plan={selectedPlan} />
          </div>
          <KindBadge kind={selectedPlan.kind} />
        </div>
        <div className="mt-4 flex gap-2 overflow-x-auto pb-1" role="tablist" aria-label="方案明细页签">
          {plans.map((plan) => {
            const active = plan.id === selectedPlan.id
            return (
              <button
                aria-selected={active}
                className={`min-w-[180px] max-w-[260px] rounded-lg border px-3 py-2 text-left transition ${active ? 'border-[#2dd4bf]/40 bg-[#2dd4bf]/10 text-[#2dd4bf]' : 'border-white/8 bg-white/[0.02] text-slate-300 hover:border-white/16 hover:bg-white/[0.04]'}`}
                key={plan.id}
                onClick={() => setSelectedPlanID(plan.id)}
                role="tab"
                type="button"
              >
                <span className="block truncate text-sm font-medium">{plan.name}</span>
                <span className={`mt-1 block text-xs ${plan.summary.expected_net_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                  HK$ {formatMoney(plan.summary.expected_net_hkd)}
                </span>
              </button>
            )
          })}
        </div>
      </div>
      <PlanLegList plan={selectedPlan} />
    </Card>
  )
}

function PlanBundleLine({ plan }: { plan: HKIPOLiveComparisonPlan }) {
  const decision = plan.decision_model_id ?? plan.model_bundle?.decision_model_id
  const decisionDisplayID = plan.model_bundle?.decision.display_id
  if (!decision) {
    return null
  }
  return (
    <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-400">
      <span className="rounded-md border border-white/8 bg-white/[0.02] px-2 py-1">决策模型：{formatHKIPOModelDisplayID('decision', decision, decisionDisplayID)}</span>
    </div>
  )
}

function latestModelPlanID(plans: HKIPOLiveComparisonPlan[]) {
  const modelPlans = plans.filter((plan) => plan.kind === 'model_bundle')
  if (modelPlans.length === 0) {
    return plans[0]?.id ?? ''
  }
  return modelPlans.find((plan) => plan.is_champion)?.id ?? modelPlans[0].id
}

function selectableModels(components: HKIPOModel[], modelType: HKIPOModelType) {
  return components
    .filter((model) => model.model_type === modelType && model.id !== 'baseline')
    .sort((left, right) => {
      if (left.is_champion !== right.is_champion) {
        return left.is_champion ? -1 : 1
      }
      const leftID = numericModelID(left.id)
      const rightID = numericModelID(right.id)
      if (leftID !== rightID) {
        return rightID - leftID
      }
      return formatHKIPOModelDisplayID(modelType, left.id, left.display_id).localeCompare(formatHKIPOModelDisplayID(modelType, right.id, right.display_id))
    })
}

function numericModelID(id: string) {
  const normalized = id.startsWith('gene:') ? id.slice(5) : id
  const parsed = Number(normalized)
  return Number.isFinite(parsed) ? parsed : 0
}

function formatModelOption(modelType: HKIPOModelType, model: HKIPOModel) {
  const displayID = formatHKIPOModelDisplayID(modelType, model.id, model.display_id)
  const role = model.is_champion ? 'Champion' : model.role
  return `${displayID} · ${role}`
}

function formatBundleComponent(modelType: HKIPOModelType, id?: string, displayID?: string) {
  const labelMap: Record<HKIPOModelType, string> = {
    allocation: '中签',
    subscription: '申购倍数',
    return: '涨幅',
    decision: '决策',
  }
  return `${labelMap[modelType]} ${formatHKIPOModelDisplayID(modelType, id, displayID)}`
}

function PlanLegList({ plan }: { plan: HKIPOLiveComparisonPlan }) {
  if (plan.legs.length === 0) {
    return <div className="px-5 py-8 text-center text-sm text-slate-500">暂无股票明细</div>
  }
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="min-w-[1720px] table-fixed divide-y divide-white/6">
          <thead className="bg-white/[0.02]">
            <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
              <th className="w-56 px-5 py-3 font-medium">股票</th>
              <th className="w-24 px-5 py-3 font-medium">动作</th>
              <th className="w-28 px-5 py-3 text-right font-medium">申购手数</th>
              <th className="w-32 px-5 py-3 text-right font-medium">申购额</th>
              <th className="w-32 px-5 py-3 text-right font-medium">现金占用</th>
              <th className="w-28 px-5 py-3 text-right font-medium">中签率</th>
              <th className="w-28 px-5 py-3 text-right font-medium">一手中签</th>
              <th className="w-48 px-5 py-3 text-right font-medium">预测必中档</th>
              <th className="w-32 px-5 py-3 text-right font-medium">预计中签金额</th>
              <th className="w-28 px-5 py-3 text-right font-medium">预测首日</th>
              <th className="w-28 px-5 py-3 text-right font-medium">独立首周</th>
              <th className="w-28 px-5 py-3 text-right font-medium">排序涨幅</th>
              <th className="w-28 px-5 py-3 text-right font-medium">亏损概率</th>
              <th className="w-32 px-5 py-3 text-right font-medium">中性净收益</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {plan.legs.map((leg) => (
              <PlanLegRow key={`${plan.id}-${leg.stock_code}`} leg={leg} />
            ))}
          </tbody>
        </table>
      </div>
      <PlanLegNotes legs={plan.legs} />
    </div>
  )
}

function PlanLegRow({ leg }: { leg: HKIPOLivePlanLeg }) {
  const subscribed = leg.action === 'SUBSCRIBE'
  const week1ReturnPct = expectedWeek1ReturnPct(leg)
  const rankingReturn = typeof leg.return_ranking_return_pct === 'number' ? leg.return_ranking_return_pct : undefined
  const netP50 = leg.expected_net_profit_p50 ?? leg.expected_net_hkd
  return (
    <tr className={`text-sm ${subscribed ? 'text-slate-200' : 'bg-white/[0.01] text-slate-400'}`}>
      <td className="whitespace-normal break-words px-5 py-3">
        <div className="font-semibold text-slate-100">{leg.stock_code}</div>
        <div className="mt-1 leading-snug text-slate-400">{stockDisplayName(leg)}</div>
        <div className="mt-0.5 text-xs text-slate-500">{stockSecondaryName(leg)}</div>
      </td>
      <td className="px-5 py-3">
        <div className="flex flex-col items-start gap-1.5">
          <span className={`rounded-full border px-2.5 py-1 text-xs ${subscribed ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-white/8 bg-white/[0.03] text-slate-400'}`}>
            {subscribed ? '申购' : '未申购'}
          </span>
          {subscribed ? <ExecutionBadge mode={leg.execution_mode} /> : null}
        </div>
      </td>
      <td className="px-5 py-3 text-right">{subscribed && leg.application_lots ? `${leg.application_lots.toLocaleString()} 手` : '—'}</td>
      <td className="px-5 py-3 text-right">{subscribed ? `HK$ ${formatMoney(leg.application_amount_hkd ?? 0)}` : '—'}</td>
      <td className="px-5 py-3 text-right">{subscribed ? `HK$ ${formatMoney(leg.cash_required_hkd ?? 0)}` : '—'}</td>
      <td className="px-5 py-3 text-right">{formatPercent(leg.allocation_rate)}</td>
      <td className="px-5 py-3 text-right">{formatOptionalRate(leg.one_lot_success_rate)}</td>
      <td className="whitespace-normal break-words px-5 py-3 text-right leading-snug">{formatGuaranteedOneLot(leg)}</td>
      <td className="px-5 py-3 text-right">{subscribed ? `HK$ ${formatMoney(leg.expected_allocation_hkd ?? 0)}` : '—'}</td>
      <td className={`px-5 py-3 text-right ${leg.expected_day1_return_pct >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
        {formatPercent(leg.expected_day1_return_pct)}
      </td>
      <td className={`px-5 py-3 text-right ${toneForOptional(week1ReturnPct)}`}>{formatOptionalSignedPercent(week1ReturnPct)}</td>
      <td className={`px-5 py-3 text-right ${toneForOptional(rankingReturn)}`}>{formatOptionalSignedPercent(rankingReturn)}</td>
      <td className="px-5 py-3 text-right">{formatPercent(leg.loss_probability)}</td>
      <td className={`px-5 py-3 text-right ${subscribed ? moneyTone(netP50) : 'text-slate-500'}`}>
        {subscribed ? `HK$ ${formatMoney(netP50)}` : '—'}
      </td>
    </tr>
  )
}

function PlanLegNotes({ legs }: { legs: HKIPOLivePlanLeg[] }) {
  return (
    <div className="border-t border-white/6 px-5 py-4">
      <h3 className="text-sm font-semibold text-slate-200">备注与附属模型</h3>
      <div className="mt-3 grid gap-3 xl:grid-cols-2">
        {legs.map((leg) => (
          <PlanLegNote key={`note-${leg.stock_code}`} leg={leg} />
        ))}
      </div>
    </div>
  )
}

function PlanLegNote({ leg }: { leg: HKIPOLivePlanLeg }) {
  const subscribed = leg.action === 'SUBSCRIBE'
  const eligibleLotTiers = (leg.ladder_evaluations ?? []).map((evaluation) => evaluation.lots)
  const returnP05 = leg.predicted_return_p05 ?? Math.max(leg.expected_day1_return_pct - 0.18, -0.8)
  const returnP50 = leg.predicted_return_p50 ?? leg.expected_day1_return_pct
  const returnP95 = leg.predicted_return_p95 ?? leg.expected_day1_return_pct + 0.25
  const netP05 = leg.expected_net_profit_p05 ?? leg.expected_net_hkd
  const netP95 = leg.expected_net_profit_p95 ?? leg.expected_net_hkd
  return (
    <div className="rounded-lg border border-white/8 bg-black/15 p-4 text-sm text-slate-300">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-semibold text-slate-100">{leg.stock_code} · {stockDisplayName(leg)}</div>
        <span className={`rounded-full border px-2.5 py-1 text-xs ${subscribed ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-white/8 bg-white/[0.03] text-slate-400'}`}>
          {subscribed ? '申购' : '未申购'}
        </span>
      </div>
      <div className="mt-3 space-y-2 text-xs leading-relaxed text-slate-500">
        <div>{explainDecisionReason(leg.reason)}</div>
        <div>{allocationCalibrationText(leg)}</div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {subscribed ? <span className="rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 text-slate-400">资金内有效阶梯：{formatLotTierPreview(eligibleLotTiers)}</span> : null}
        <span className="rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 text-slate-400">获配来源：{allocationSourceLabel(leg.allocation_source)}</span>
        <span className="rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 text-slate-400">校准样本：{leg.calibration_sample_count ?? 0}</span>
        <span className={`rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 ${returnP05 >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>悲观首日：{formatPercent(returnP05)}</span>
        <span className={`rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 ${returnP50 >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>中性首日：{formatPercent(returnP50)}</span>
        <span className={`rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 ${returnP95 >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>乐观首日：{formatPercent(returnP95)}</span>
        {leg.return_alpha_components ? <span className="rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 text-slate-400">R44组件：{leg.return_alpha_components}</span> : null}
        {leg.a_tail_b_head_signal ? (
          <span className="rounded-md border border-amber-400/20 bg-amber-400/10 px-2.5 py-1 text-amber-100">甲尾 &gt; 乙头：{formatATailBHeadSignal(leg)}</span>
        ) : null}
        {leg.week1_continuation_signal ? (
          <span className="rounded-md border border-sky-400/20 bg-sky-400/10 px-2.5 py-1 text-sky-100">首周 &gt; 首日：{formatWeek1ContinuationSignal(leg)}</span>
        ) : null}
        {subscribed ? (
          <>
            <span className={`rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 ${moneyTone(netP05)}`}>悲观净收益：HK$ {formatMoney(netP05)}</span>
            <span className={`rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 ${moneyTone(netP95)}`}>乐观净收益：HK$ {formatMoney(netP95)}</span>
            <span className="rounded-md border border-white/8 bg-white/[0.02] px-2.5 py-1 text-slate-400">预计成本：HK$ {formatMoney(expectedCostHKD(leg))}</span>
          </>
        ) : null}
      </div>
      <AllocationReasonSummary reason={leg.allocation_reason} />
      {subscribed ? (
        <details className="mt-4 rounded-lg border border-white/8 bg-black/15">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-200">展开阶梯明细</summary>
          <LadderEvaluationTable evaluations={leg.ladder_evaluations ?? []} />
        </details>
      ) : null}
    </div>
  )
}

function LadderEvaluationTable({ evaluations }: { evaluations: HKIPOLiveLadderEvaluation[] }) {
  if (evaluations.length === 0) {
    return <div className="border-t border-white/6 px-4 py-4 text-sm text-slate-500">暂无阶梯明细</div>
  }
  return (
    <div className="overflow-x-auto border-t border-white/6">
      <table className="min-w-[2580px] table-fixed divide-y divide-white/6">
        <thead className="bg-white/[0.02]">
          <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
            <th className="px-4 py-3 font-medium">手数</th>
            <th className="px-4 py-3 text-right font-medium">申购额</th>
            <th className="px-4 py-3 text-right font-medium">现金占用</th>
            <th className="px-4 py-3 text-right font-medium">预估中签率</th>
            <th className="px-4 py-3 text-right font-medium">一手中签率</th>
            <th className="px-4 py-3 text-right font-medium">预测必中一手档</th>
            <th className="px-4 py-3 text-right font-medium">预计中签金额</th>
            <th className="px-4 py-3 text-right font-medium">预计获配手数</th>
            <th className="px-4 py-3 text-right font-medium">获配来源</th>
            <th className="px-4 py-3 text-right font-medium">样本</th>
            <th className="px-4 py-3 text-right font-medium">规则</th>
            <th className="px-4 py-3 text-right font-medium">经验</th>
            <th className="px-4 py-3 text-right font-medium">最终</th>
            <th className="px-4 py-3 text-right font-medium">置信度</th>
            <th className="px-4 py-3 text-right font-medium">预期净收益</th>
            <th className="px-4 py-3 text-right font-medium">悲观净收益</th>
            <th className="px-4 py-3 text-right font-medium">中性净收益</th>
            <th className="px-4 py-3 text-right font-medium">乐观净收益</th>
            <th className="px-4 py-3 text-right font-medium">边际净收益</th>
            <th className="px-4 py-3 text-right font-medium">优化器</th>
            <th className="w-96 px-4 py-3 font-medium">原因</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {evaluations.map((evaluation) => (
            <tr
              className={`text-sm ${evaluation.selected_by_optimizer ? 'bg-[#2dd4bf]/8 text-slate-100' : 'text-slate-300'}`}
              key={`${evaluation.lots}-${evaluation.application_amount_hkd}`}
            >
              <td className="px-4 py-3 font-medium text-slate-100">{evaluation.lots.toLocaleString()} 手</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.application_amount_hkd)}</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.cash_required_hkd)}</td>
              <td className="px-4 py-3 text-right">{formatPercent(evaluation.expected_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.one_lot_success_rate)}</td>
              <td className="px-4 py-3 text-right">{formatGuaranteedOneLot(evaluation)}</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.expected_allocated_amount_hkd)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalNumber(evaluation.expected_allocated_lots)}</td>
              <td className="px-4 py-3 text-right">{allocationSourceLabel(evaluation.allocation_source)}</td>
              <td className="px-4 py-3 text-right">{evaluation.calibration_sample_count ?? 0}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.rule_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.empirical_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.expected_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{confidenceLabel(evaluation.allocation_confidence)}</td>
              <td className={`px-4 py-3 text-right ${moneyTone(evaluation.expected_net_profit_hkd)}`}>
                HK$ {formatMoney(evaluation.expected_net_profit_hkd)}
              </td>
              <td className={`px-4 py-3 text-right ${moneyTone(evaluation.expected_net_profit_p05 ?? evaluation.expected_net_profit_hkd)}`}>
                HK$ {formatMoney(evaluation.expected_net_profit_p05 ?? evaluation.expected_net_profit_hkd)}
              </td>
              <td className={`px-4 py-3 text-right ${moneyTone(evaluation.expected_net_profit_p50 ?? evaluation.expected_net_profit_hkd)}`}>
                HK$ {formatMoney(evaluation.expected_net_profit_p50 ?? evaluation.expected_net_profit_hkd)}
              </td>
              <td className={`px-4 py-3 text-right ${moneyTone(evaluation.expected_net_profit_p95 ?? evaluation.expected_net_profit_hkd)}`}>
                HK$ {formatMoney(evaluation.expected_net_profit_p95 ?? evaluation.expected_net_profit_hkd)}
              </td>
              <td className={`px-4 py-3 text-right ${moneyTone(evaluation.marginal_net_profit_hkd)}`}>
                HK$ {formatMoney(evaluation.marginal_net_profit_hkd)}
              </td>
              <td className="px-4 py-3 text-right">{evaluation.selected_by_optimizer ? '已选' : '未选'}</td>
              <td className="whitespace-normal px-4 py-2 leading-tight text-slate-400">
                <div>{explainDecisionReason(evaluation.skip_reason)}</div>
                <div className="mt-1 text-[11px] text-slate-500">{allocationReasonBrief(evaluation)}</div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function AllocationReasonSummary({ reason }: { reason?: string }) {
  const fields = parseAllocationReason(reason)
  if (!fields) {
    return null
  }
  const group = fields.group ? `${fields.group} 组` : ''
  const regime = regimeLabel(fields.regime)
  const publicFinalPct = formatReasonPercent(fields.public_final_pct)
  const bHead = fields.effective_b_head_lots && fields.effective_b_head_lots !== '0' ? `有效乙头 ${Number(fields.effective_b_head_lots).toLocaleString()} 手` : ''
  const bucket = bucketLabel(fields.bucket)
  const items = [
    group,
    regime,
    publicFinalPct ? `最终公开 ${publicFinalPct}` : '',
    bHead,
    bucket,
  ].filter(Boolean)
  if (items.length === 0) {
    return null
  }
  return (
    <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-400">
      {items.map((item) => (
        <span className="rounded-full border border-white/8 bg-black/15 px-2 py-1" key={item}>{item}</span>
      ))}
    </div>
  )
}

function Stat({ label, value, tone = 'neutral' }: { label: string; value: string; tone?: 'neutral' | 'up' | 'down' }) {
  const toneClass = tone === 'up' ? 'text-emerald-300' : tone === 'down' ? 'text-rose-300' : 'text-slate-100'
  return (
    <Card className="p-5">
      <div className="text-sm text-slate-500">{label}</div>
      <div className={`mt-2 text-2xl font-semibold ${toneClass}`}>{value}</div>
    </Card>
  )
}

function KindBadge({ kind }: { kind: string }) {
  const modelLike = kind === 'model' || kind === 'model_bundle'
  const label = kind === 'model_bundle' ? '模型组合' : kind === 'model' ? '模型' : 'Baseline'
  const className = modelLike ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/10 text-[#2dd4bf]' : 'border-white/8 bg-white/[0.03] text-slate-300'
  return <span className={`rounded-full border px-2.5 py-1 text-xs ${className}`}>{label}</span>
}

function ExecutionBadge({ mode }: { mode?: string }) {
  const cash = mode === 'cash'
  return (
    <span className={`rounded-full border px-2.5 py-1 text-xs ${cash ? 'border-sky-500/20 bg-sky-500/10 text-sky-300' : 'border-violet-500/20 bg-violet-500/10 text-violet-300'}`}>
      {cash ? '现金' : '融资'}
    </span>
  )
}

function explainDecisionReason(reason?: string) {
  const labelMap: Record<string, string> = {
    all_subscription_policy: '全申购规则：该方案按固定 baseline 申购。',
    positive_expected_value: '模型认为该档通过期望收益和亏损概率过滤。',
    tail_risk_above_threshold: '亏损概率超过模型阈值，因此跳过。',
    expected_value_below_threshold: '期望收益低于模型阈值，因此跳过。',
    invalid_lot_or_cash: '手数或资金不足，无法形成有效申购。',
    optimizer_not_selected: '模型认为该档为正收益，但组合优化下资金效率不如其他选择，因此未选。',
    negative_ev: '该申购档预期净收益为负，因此跳过。',
  }
  return reason ? labelMap[reason] ?? reason : '—'
}

function allocationSourceLabel(source?: string) {
  const labelMap: Record<string, string> = {
    calibrated_history: '历史校准',
    calibrated_ladder_history: '分档历史校准',
    calibrated_one_lot_anchor: '一手中签锚定',
    rule_fallback: '规则估算',
    manual_override: '手工覆盖',
  }
  return source ? labelMap[source] ?? source : '规则估算'
}

function confidenceLabel(confidence?: string) {
  const labelMap: Record<string, string> = {
    low: '低',
    medium: '中',
    high: '高',
  }
  return confidence ? labelMap[confidence] ?? confidence : '低'
}

function allocationCalibrationText(item: {
  allocation_source?: string
  calibration_sample_count?: number
  rule_allocation_rate?: number
  empirical_allocation_rate?: number
  final_allocation_rate?: number
  allocation_rate?: number
}) {
  const sampleCount = item.calibration_sample_count ?? 0
  const ruleRate = item.rule_allocation_rate ?? 0
  const empiricalRate = item.empirical_allocation_rate ?? 0
  const finalRate = item.final_allocation_rate ?? item.allocation_rate ?? 0
  if (item.allocation_source === 'calibrated_ladder_history') {
    return `该获配率来自历史真实分档获配样本校准，命中同热度/同金额区间样本 ${sampleCount} 条，规则估算为 ${formatPercent(ruleRate)}，历史经验为 ${formatPercent(empiricalRate)}，最终采用 ${formatPercent(finalRate)}。`
  }
  if (item.allocation_source === 'calibrated_history') {
    return sampleCount > 0
      ? `该获配率由历史同热度/同金额区间样本校准，样本数 ${sampleCount}，规则估算为 ${formatPercent(ruleRate)}，历史经验为 ${formatPercent(empiricalRate)}，最终采用 ${formatPercent(finalRate)}。`
      : '暂无足够同档历史获配样本，当前使用规则估算。'
  }
  if (item.allocation_source === 'calibrated_one_lot_anchor') {
    return '该获配率主要由一手中签率锚定，适合参考小额申购档，大额档仍需谨慎。'
  }
  if (item.allocation_source === 'manual_override') {
    return `当前获配率使用手工覆盖，最终采用 ${formatPercent(finalRate)}。`
  }
  return '暂无足够同档历史获配样本，当前使用规则估算。'
}

function allocationReasonBrief(item: {
  allocation_source?: string
  allocation_confidence?: string
  calibration_sample_count?: number
  allocation_reason?: string
}) {
  const fields = parseAllocationReason(item.allocation_reason)
  const parts = [
    allocationSourceLabel(item.allocation_source),
    confidenceLabel(item.allocation_confidence),
    `${item.calibration_sample_count ?? 0} 样本`,
  ]
  if (fields?.group) {
    parts.push(`${fields.group}组`)
  }
  const regime = regimeLabel(fields?.regime)
  if (regime) {
    parts.push(regime)
  }
  const publicFinalPct = formatReasonPercent(fields?.public_final_pct)
  if (publicFinalPct) {
    parts.push(`公开 ${publicFinalPct}`)
  }
  if (fields?.effective_b_head_lots && fields.effective_b_head_lots !== '0') {
    parts.push(`乙头 ${Number(fields.effective_b_head_lots).toLocaleString()}手`)
  }
  return parts.filter(Boolean).join(' · ')
}

function parseAllocationReason(reason?: string) {
  if (!reason) {
    return null
  }
  const fields: Record<string, string> = {}
  for (const part of reason.split(';')) {
    const index = part.indexOf('=')
    if (index <= 0) {
      continue
    }
    const key = part.slice(0, index).trim()
    const value = part.slice(index + 1).trim()
    if (key && value && key !== 'detail') {
      fields[key] = value
    }
  }
  return Object.keys(fields).length > 0 ? fields : null
}

function regimeLabel(regime?: string) {
  const labelMap: Record<string, string> = {
    old_pn18: '旧 PN18',
    mechanism_a: '机制 A',
    mechanism_b: '机制 B',
    specialist_18c: '18C',
  }
  return regime ? labelMap[regime] ?? regime : ''
}

function bucketLabel(bucket?: string) {
  const labelMap: Record<string, string> = {
    'low_demand:small_application': '低热度小额',
    'low_demand:medium_application': '低热度中额',
    'low_demand:large_application': '低热度大额',
    'mid_demand:small_application': '中热度小额',
    'mid_demand:medium_application': '中热度中额',
    'mid_demand:large_application': '中热度大额',
    'high_demand:small_application': '高热度小额',
    'high_demand:medium_application': '高热度中额',
    'high_demand:large_application': '高热度大额',
    'extreme_demand:small_application': '极热小额',
    'extreme_demand:medium_application': '极热中额',
    'extreme_demand:large_application': '极热大额',
  }
  return bucket ? labelMap[bucket] ?? bucket : ''
}

function formatReasonPercent(value?: string) {
  if (!value) {
    return ''
  }
  const parsed = Number(value)
  return Number.isFinite(parsed) ? formatPercent(parsed) : ''
}

function formatBatchOptionLabel(batch: HKIPOLiveComparisonBatch, index: number) {
  const listing = formatBatchListingRange(batch)
  const codes = batch.candidates.map((candidate) => candidate.stock_code).join(' / ')
  return `批次 ${index + 1} · 上市 ${listing}${codes ? ` · ${codes}` : ''}`
}

function formatBatchListingRange(batch: HKIPOLiveComparisonBatch) {
  if (!batch.listing_from_ms && !batch.listing_to_ms) {
    return '—'
  }
  const from = formatDateTime(batch.listing_from_ms).split(' ')[0]
  const to = formatDateTime(batch.listing_to_ms).split(' ')[0]
  return from === to ? from : `${from} 至 ${to}`
}

function formatOptionalPercent(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
}

function stockDisplayName(item: { stock_code: string; name?: string; name_zh?: string }) {
  return item.name_zh?.trim() || item.name?.trim() || item.stock_code
}

function stockSecondaryName(item: { stock_code: string; name?: string; name_zh?: string }) {
  const nameZH = item.name_zh?.trim()
  const name = item.name?.trim()
  if (nameZH && name && nameZH !== name) {
    return name
  }
  return item.stock_code
}

function formatOptionalRate(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
}

function formatGuaranteedOneLot(item: {
  guaranteed_one_lot_lots?: number
  guaranteed_one_lot_amount_hkd?: number
  guaranteed_one_lot_source?: string
  lots_to_guaranteed_one_lot?: number
}) {
  const lots = item.guaranteed_one_lot_lots ?? 0
  if (lots <= 0 || item.guaranteed_one_lot_source === 'not_available') {
    return '暂无预测必中档'
  }
  const prefix = item.guaranteed_one_lot_source === 'predicted_allocation_logic' ? '预测 ' : ''
  const amount = item.guaranteed_one_lot_amount_hkd && item.guaranteed_one_lot_amount_hkd > 0
    ? ` / HK$ ${formatMoney(item.guaranteed_one_lot_amount_hkd)}`
    : ''
  const distance = item.lots_to_guaranteed_one_lot && item.lots_to_guaranteed_one_lot > 0
    ? `，还差 ${item.lots_to_guaranteed_one_lot.toLocaleString()} 手`
    : '，已达'
  return `${prefix}${lots.toLocaleString()} 手${amount}${distance}`
}

function formatATailBHeadSignal(item: {
  a_tail_b_head_signal?: string
  a_tail_b_head_probability?: number
  a_tail_b_head_predicted_lots_ratio?: number
}) {
  if (!item.a_tail_b_head_signal) {
    return '—'
  }
  const probability = item.a_tail_b_head_probability ? `，概率 ${formatPercent(item.a_tail_b_head_probability)}` : ''
  const ratio = item.a_tail_b_head_predicted_lots_ratio ? `，预测手数比 ${item.a_tail_b_head_predicted_lots_ratio.toFixed(2)}` : ''
  return `${item.a_tail_b_head_signal}${probability}${ratio}`
}

function formatWeek1ContinuationSignal(item: {
  week1_continuation_signal?: string
  week1_continuation_probability?: number
  week1_continuation_delta_pct?: number
  week1_continuation_return_pct?: number
}) {
  if (!item.week1_continuation_signal) {
    return '—'
  }
  const probability = item.week1_continuation_probability ? `，概率 ${formatPercent(item.week1_continuation_probability)}` : ''
  const delta = item.week1_continuation_delta_pct ? `，首周-首日 ${formatPercent(item.week1_continuation_delta_pct)}` : ''
  const week1 = item.week1_continuation_return_pct ? `，首周 ${formatPercent(item.week1_continuation_return_pct)}` : ''
  return `${item.week1_continuation_signal}${probability}${delta}${week1}`
}

function weightedExpectedWeek1ReturnPct(plan: HKIPOLiveComparisonPlan) {
  let weightedReturn = 0
  let totalWeight = 0
  for (const leg of plan.legs) {
    if (leg.action !== 'SUBSCRIBE') {
      continue
    }
    const weight = leg.application_amount_hkd ?? 0
    if (weight <= 0) {
      continue
    }
    const week1ReturnPct = expectedWeek1ReturnPct(leg)
    if (week1ReturnPct === undefined) {
      continue
    }
    weightedReturn += week1ReturnPct * weight
    totalWeight += weight
  }
  return totalWeight > 0 ? weightedReturn / totalWeight : undefined
}

function expectedWeek1ReturnPct(leg: HKIPOLivePlanLeg) {
  if (typeof leg.expected_week1_return_pct === 'number') {
    return leg.expected_week1_return_pct
  }
  if (typeof leg.week1_continuation_return_pct === 'number') {
    return leg.week1_continuation_return_pct
  }
  return undefined
}

function ForecastPercent({ actual, forecast }: { actual?: number; forecast?: number }) {
  const value = actual && actual > 0 ? actual : forecast
  if (!value) {
    return <>—</>
  }
  return (
    <span className="inline-flex items-center justify-end gap-1">
      <span>{formatPercent(value)}</span>
      {(!actual || actual <= 0) && forecast && forecast > 0 ? <span className="text-[10px] text-slate-500">预测</span> : null}
    </span>
  )
}

function ForecastMultiple({ actual, forecast }: { actual?: number; forecast?: number }) {
  const value = actual && actual > 0 ? actual : forecast
  if (!value) {
    return <>—</>
  }
  return (
    <span className="inline-flex items-center justify-end gap-1">
      <span>{formatMoney(value)}x</span>
      {(!actual || actual <= 0) && forecast && forecast > 0 ? <span className="text-[10px] text-slate-500">预测</span> : null}
    </span>
  )
}

function formatSignedPercent(value?: number) {
  if (value === undefined || value === 0) {
    return '—'
  }
  return <span className={value >= 0 ? 'text-emerald-300' : 'text-rose-300'}>{formatPercent(value)}</span>
}

function formatOptionalSignedPercent(value?: number) {
  return value === undefined || value === 0 ? '-' : formatPercent(value)
}

function stockConnectReferenceReturnPct(candidate: HKIPOLiveCandidate) {
  if (!candidate.market_cap_hkd || candidate.market_cap_hkd <= 0) {
    return undefined
  }
  return stockConnectReferenceMarketCapHKD / candidate.market_cap_hkd - 1
}

function formatStockConnectReferenceReturnPct(value?: number) {
  return value === undefined ? '—' : formatPercent(value)
}

function stockConnectReferenceTone(value?: number) {
  if (value === undefined) {
    return 'text-slate-400'
  }
  return value <= 0 ? 'text-emerald-300' : 'text-amber-300'
}

function toneForOptional(value?: number) {
  if (value === undefined || value === 0) {
    return 'text-slate-400'
  }
  return value >= 0 ? 'text-emerald-300' : 'text-rose-300'
}

function hasActualResult(candidate: HKIPOLiveCandidate) {
  return Boolean(
    candidate.actual_allocation_rate ||
    candidate.actual_day1_return_pct ||
    candidate.actual_week1_return_pct ||
    candidate.actual_cost_pct,
  )
}

function formatOptionalNumber(value?: number) {
  return value === undefined || value === 0 ? '—' : formatMoney(value)
}

function publicMultipleSourceLabel(source?: string) {
  const labelMap: Record<string, string> = {
    actual: '实际',
    model_forecast: '模型',
    manual: '手动',
  }
  return source ? labelMap[source] ?? source : '-'
}

function moneyTone(value: number) {
  return value >= 0 ? 'text-emerald-300' : 'text-rose-300'
}

function parseCashInput(value: string) {
  const parsed = Number(value.replaceAll(',', '').trim())
  return Number.isFinite(parsed) ? parsed : 0
}

function parseMultipleInput(value: string) {
  const parsed = Number(value.replaceAll(',', '').trim())
  return Number.isFinite(parsed) ? parsed : 0
}

function publicMultipleInputsValid(candidates: HKIPOLiveCandidate[], inputs: Record<string, string>) {
  return candidates.every((candidate) => {
    const raw = inputs[candidate.stock_code]?.trim() ?? ''
    return raw === '' || parseMultipleInput(raw) > 0
  })
}

function collectPublicMultipleOverrides(candidates: HKIPOLiveCandidate[], inputs: Record<string, string>) {
  const overrides: Record<string, number> = {}
  for (const candidate of candidates) {
    const value = parseMultipleInput(inputs[candidate.stock_code] ?? '')
    if (value > 0) {
      overrides[candidate.stock_code] = value
    }
  }
  return overrides
}

function collectPublicMultipleUpdates(candidates: HKIPOLiveCandidate[], inputs: Record<string, string>) {
  return candidates.map((candidate) => ({
    stock_code: candidate.stock_code,
    decision_ms: candidate.decision_ms,
    manual_public_subscription_multiple: parseMultipleInput(inputs[candidate.stock_code] ?? ''),
  }))
}

function serializePublicMultipleOverrides(overrides: Record<string, number>) {
  return Object.entries(overrides)
    .filter(([stockCode, value]) => stockCode.trim() !== '' && Number.isFinite(value) && value > 0)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([stockCode, value]) => `${stockCode}:${value}`)
    .join(',')
}

function formatLotTierPreview(tiers?: number[]) {
  if (!tiers?.length) {
    return '未录入有效阶梯'
  }
  if (tiers.length <= 14) {
    return tiers.map((tier) => `${tier.toLocaleString()}手`).join('、')
  }
  const head = tiers.slice(0, 6).map((tier) => `${tier.toLocaleString()}手`)
  const tail = tiers.slice(-4).map((tier) => `${tier.toLocaleString()}手`)
  return `${head.join('、')} … ${tail.join('、')}`
}

function roundHKD(value: number) {
  return Math.round(value * 100) / 100
}

function formatCompactHKD(value?: number) {
  if (!value) {
    return '—'
  }
  if (Math.abs(value) >= 1_000_000_000) {
    return `HK$ ${(value / 1_000_000_000).toFixed(2)}B`
  }
  if (Math.abs(value) >= 1_000_000) {
    return `HK$ ${(value / 1_000_000).toFixed(2)}M`
  }
  return `HK$ ${formatMoney(value)}`
}

function expectedCostHKD(leg: HKIPOLivePlanLeg) {
  return (leg.financing_cost_hkd ?? 0) + (leg.allocation_cost_hkd ?? 0) + (leg.fixed_fee_hkd ?? 0) + (leg.tail_risk_cost_hkd ?? 0)
}

function bestBy<T>(items: T[], score: (item: T) => number) {
  let best: T | undefined
  let bestScore = Number.NEGATIVE_INFINITY
  for (const item of items) {
    const value = score(item)
    if (value > bestScore) {
      best = item
      bestScore = value
    }
  }
  return best
}
