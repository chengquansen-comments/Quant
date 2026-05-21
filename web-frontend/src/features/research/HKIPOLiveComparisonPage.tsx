import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Calculator, RefreshCw } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  getHKIPOLiveComparison,
  type HKIPOLiveComparisonBatch,
  type HKIPOLiveCandidate,
  type HKIPOLiveComparisonPlan,
  type HKIPOLiveLadderEvaluation,
  type HKIPOLivePlanLeg,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'

const defaultStartingCashHKD = 1_000_000
const financingLeverage = 10

export function HKIPOLiveComparisonPage() {
  const [cashInput, setCashInput] = useState(String(defaultStartingCashHKD))
  const [startingCashHKD, setStartingCashHKD] = useState(defaultStartingCashHKD)
  const [selectedBatchID, setSelectedBatchID] = useState('')
  const parsedCashInput = parseCashInput(cashInput)
  const cashInputValid = parsedCashInput > 0
  const comparisonQuery = useQuery({
    queryKey: ['hkipo-live-comparison', startingCashHKD, financingLeverage],
    queryFn: () => getHKIPOLiveComparison({ starting_cash_hkd: startingCashHKD, financing_leverage: financingLeverage, limit: 20 }),
  })

  const batches = useMemo(() => {
    const data = comparisonQuery.data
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
  }, [comparisonQuery.data])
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
  const selectedBatchIndex = selectedBatch ? batches.findIndex((batch) => batch.id === selectedBatch.id) : -1
  const selectedPlans = selectedBatch?.plans ?? []
  const candidateCount = selectedBatch?.candidates.length ?? 0
  const bestNetPlan = bestBy(selectedPlans, (plan) => plan.summary.expected_net_hkd)
  const bestROIPlan = bestBy(selectedPlans.filter((plan) => plan.summary.subscribe_count > 0), (plan) => plan.summary.expected_cash_roi)
  const loading = comparisonQuery.isLoading || comparisonQuery.isFetching
  const errorMessage = comparisonQuery.error instanceof Error ? comparisonQuery.error.message : ''
  const displayedStartingCashHKD = comparisonQuery.data?.starting_cash_hkd ?? startingCashHKD

  function handleCapitalSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!cashInputValid) {
      return
    }
    setStartingCashHKD(roundHKD(parsedCashInput))
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">未上市打新预测</h1>
          <div className="mt-2 text-sm text-slate-500">
            {comparisonQuery.data?.as_of_ms ? formatDateTime(comparisonQuery.data.as_of_ms) : '—'}
          </div>
        </div>
        <button
          className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/[0.03] px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
          disabled={loading}
          onClick={() => comparisonQuery.refetch()}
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
      {selectedBatch ? <LiveBatchSection batch={selectedBatch} index={selectedBatchIndex} loading={loading} /> : null}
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

function LiveBatchSection({ batch, index, loading }: { batch: HKIPOLiveComparisonBatch; index: number; loading: boolean }) {
  const bestNetPlan = bestBy(batch.plans, (plan) => plan.summary.expected_net_hkd)
  const bestROIPlan = bestBy(batch.plans.filter((plan) => plan.summary.subscribe_count > 0), (plan) => plan.summary.expected_cash_roi)
  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-1 border-t border-white/6 pt-5">
        <h2 className="text-xl font-semibold text-slate-100">申购批次 {index + 1}</h2>
        <div className="text-sm text-slate-500">
          申购日 {formatDateTime(batch.decision_ms).split(' ')[0]}，上市 {formatBatchListingRange(batch)}
        </div>
      </div>
      <CandidateTable candidates={batch.candidates} loading={loading} />
      <PlanSummaryTable plans={batch.plans} bestNetPlanID={bestNetPlan?.id} bestROIPlanID={bestROIPlan?.id} loading={loading} />
      <PlanLegs plans={batch.plans} />
    </section>
  )
}

function CandidateTable({ candidates, loading }: { candidates: HKIPOLiveCandidate[]; loading: boolean }) {
  return (
    <Card className="overflow-hidden">
      <div className="border-b border-white/6 px-5 py-4">
        <h2 className="text-lg font-semibold text-slate-100">候选股</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-[3480px] table-fixed divide-y divide-white/6">
          <thead className="bg-white/[0.02]">
            <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
              <th className="w-24 px-5 py-3 font-medium">代码</th>
              <th className="w-80 px-5 py-3 font-medium">名称</th>
              <th className="w-44 px-5 py-3 font-medium">行业</th>
              <th className="w-32 px-5 py-3 font-medium">上市日</th>
              <th className="px-5 py-3 text-right font-medium">发行价</th>
              <th className="px-5 py-3 text-right font-medium">每手股数</th>
              <th className="px-5 py-3 text-right font-medium">锁资天</th>
              <th className="px-5 py-3 text-right font-medium">发行规模</th>
              <th className="px-5 py-3 text-right font-medium">市值</th>
              <th className="px-5 py-3 text-right font-medium">发行/市值</th>
              <th className="px-5 py-3 text-right font-medium">公开发售</th>
              <th className="px-5 py-3 text-right font-medium">基石</th>
              <th className="px-5 py-3 text-right font-medium">申购阶梯</th>
              <th className="px-5 py-3 text-right font-medium">一手率</th>
              <th className="px-5 py-3 text-right font-medium">公开倍数</th>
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
              <th className="px-5 py-3 text-right font-medium">保荐分</th>
              <th className="px-5 py-3 text-right font-medium">费率</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {candidates.map((candidate) => (
              <tr className="text-sm text-slate-300" key={`${candidate.stock_code}-${candidate.decision_ms}`}>
                <td className="px-5 py-3 font-semibold text-slate-100">{candidate.stock_code}</td>
                <td className="whitespace-normal break-words px-5 py-3 leading-snug text-slate-200">{candidate.name || '—'}</td>
                <td className="whitespace-normal break-words px-5 py-3 leading-snug text-slate-400">{candidate.industry || '—'}</td>
                <td className="px-5 py-3 text-slate-400">{candidate.listing_ms ? formatDateTime(candidate.listing_ms).split(' ')[0] : '—'}</td>
                <td className="px-5 py-3 text-right">HK$ {formatMoney(candidate.offer_price_hkd)}</td>
                <td className="px-5 py-3 text-right">{candidate.board_lot_size.toLocaleString()}</td>
                <td className="px-5 py-3 text-right">{candidate.days_locked || '—'}</td>
                <td className="px-5 py-3 text-right">{formatCompactHKD(candidate.offer_size_hkd)}</td>
                <td className="px-5 py-3 text-right">{formatCompactHKD(candidate.market_cap_hkd)}</td>
                <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.offer_to_market_cap_pct)}</td>
                <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.public_offer_pct)}</td>
                <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.cornerstone_pct)}</td>
                <td className="px-5 py-3 text-right">{candidate.application_tier_count || '—'}</td>
                <td className="px-5 py-3 text-right"><ForecastPercent actual={candidate.one_lot_success_rate} forecast={candidate.forecast_one_lot_success_rate} /></td>
                <td className="px-5 py-3 text-right"><ForecastMultiple actual={candidate.public_subscription_multiple} forecast={candidate.forecast_public_subscription_multiple} /></td>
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
                <td className="px-5 py-3 text-right">{formatOptionalNumber(candidate.sponsor_score)}</td>
                <td className="px-5 py-3 text-right">{formatOptionalPercent(candidate.fee_pct)}</td>
              </tr>
            ))}
            {!loading && candidates.length === 0 ? (
              <tr>
                <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={28}>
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
        <table className="min-w-[1120px] table-fixed divide-y divide-white/6">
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
              <th className="px-5 py-3 text-right font-medium">亏损概率</th>
              <th className="px-5 py-3 text-right font-medium">标记</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/6">
            {plans.map((plan) => (
              <tr className="text-sm text-slate-300" key={plan.id}>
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
                  {formatPercent(plan.summary.expected_cash_roi)}
                </td>
                <td className={`px-5 py-3 text-right ${plan.summary.average_day1_return_pct >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                  {formatPercent(plan.summary.average_day1_return_pct)}
                </td>
                <td className="px-5 py-3 text-right">{formatPercent(plan.summary.average_loss_probability)}</td>
                <td className="px-5 py-3 text-right">
                  <div className="flex justify-end gap-1.5">
                    {plan.id === bestNetPlanID ? <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2 py-1 text-xs text-emerald-300">净额</span> : null}
                    {plan.id === bestROIPlanID ? <span className="rounded-full border border-sky-500/20 bg-sky-500/10 px-2 py-1 text-xs text-sky-300">ROI</span> : null}
                  </div>
                </td>
              </tr>
            ))}
            {!loading && plans.length === 0 ? (
              <tr>
                <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={10}>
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

function PlanLegs({ plans }: { plans: HKIPOLiveComparisonPlan[] }) {
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {plans.map((plan) => (
        <Card className="overflow-hidden" key={plan.id}>
          <div className="flex items-center justify-between gap-3 border-b border-white/6 px-5 py-4">
            <h2 className="truncate text-lg font-semibold text-slate-100">{plan.name}</h2>
            <KindBadge kind={plan.kind} />
          </div>
          <div className="divide-y divide-white/6">
            {plan.legs.map((leg) => (
              <LegDecision key={`${plan.id}-${leg.stock_code}`} leg={leg} />
            ))}
          </div>
        </Card>
      ))}
    </div>
  )
}

function LegDecision({ leg }: { leg: HKIPOLivePlanLeg }) {
  const subscribed = leg.action === 'SUBSCRIBE'
  return (
    <div className="px-5 py-4 text-sm text-slate-300">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-100">{leg.stock_code}</span>
            <span className="min-w-0 whitespace-normal break-words text-slate-400">{leg.name || '—'}</span>
            <span className={`rounded-full border px-2.5 py-1 text-xs ${subscribed ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-white/8 bg-white/[0.03] text-slate-400'}`}>
              {subscribed ? '申购' : '跳过'}
            </span>
            <ExecutionBadge mode={leg.execution_mode} />
          </div>
          <div className="mt-2 text-xs leading-relaxed text-slate-500">{explainDecisionReason(leg.reason)}</div>
        </div>
        <div className={`text-lg font-semibold ${leg.expected_net_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
          HK$ {formatMoney(leg.expected_net_hkd)}
        </div>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2 2xl:grid-cols-4">
        <Metric label="申购手数" value={leg.application_lots?.toLocaleString() ?? '—'} />
        <Metric label="申购额" value={`HK$ ${formatMoney(leg.application_amount_hkd ?? 0)}`} />
        <Metric label="现金占用" value={`HK$ ${formatMoney(leg.cash_required_hkd ?? 0)}`} />
        <Metric label="中签率" value={formatPercent(leg.allocation_rate)} />
        <Metric label="获配来源" value={allocationSourceLabel(leg.allocation_source)} />
        <Metric label="校准样本" value={String(leg.calibration_sample_count ?? 0)} />
        <Metric label="预计中签金额" value={`HK$ ${formatMoney(leg.expected_allocation_hkd ?? 0)}`} />
        <Metric label="预测首日涨幅" value={formatPercent(leg.expected_day1_return_pct)} tone={leg.expected_day1_return_pct >= 0 ? 'up' : 'down'} />
        <Metric label="亏损概率" value={formatPercent(leg.loss_probability)} />
        <Metric label="预计成本" value={`HK$ ${formatMoney(expectedCostHKD(leg))}`} />
      </div>
      <div className="mt-3 rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2 text-xs leading-relaxed text-slate-500">
        {allocationCalibrationText(leg)}
      </div>
      {leg.allocation_reason ? (
        <div className="mt-2 rounded-lg border border-white/8 bg-black/15 px-3 py-2 font-mono text-xs leading-relaxed text-slate-400">
          {leg.allocation_reason}
        </div>
      ) : null}

      <details className="mt-4 rounded-lg border border-white/8 bg-black/15">
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-slate-200">展开阶梯明细</summary>
        <LadderEvaluationTable evaluations={leg.ladder_evaluations ?? []} />
      </details>
    </div>
  )
}

function LadderEvaluationTable({ evaluations }: { evaluations: HKIPOLiveLadderEvaluation[] }) {
  if (evaluations.length === 0) {
    return <div className="border-t border-white/6 px-4 py-4 text-sm text-slate-500">暂无阶梯明细</div>
  }
  return (
    <div className="overflow-x-auto border-t border-white/6">
      <table className="min-w-[1980px] table-fixed divide-y divide-white/6">
        <thead className="bg-white/[0.02]">
          <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
            <th className="px-4 py-3 font-medium">手数</th>
            <th className="px-4 py-3 text-right font-medium">申购额</th>
            <th className="px-4 py-3 text-right font-medium">现金占用</th>
            <th className="px-4 py-3 text-right font-medium">预估中签率</th>
            <th className="px-4 py-3 text-right font-medium">预计中签金额</th>
            <th className="px-4 py-3 text-right font-medium">预计获配手数</th>
            <th className="px-4 py-3 text-right font-medium">获配来源</th>
            <th className="px-4 py-3 text-right font-medium">样本</th>
            <th className="px-4 py-3 text-right font-medium">规则</th>
            <th className="px-4 py-3 text-right font-medium">经验</th>
            <th className="px-4 py-3 text-right font-medium">最终</th>
            <th className="px-4 py-3 text-right font-medium">置信度</th>
            <th className="px-4 py-3 text-right font-medium">预期净收益</th>
            <th className="px-4 py-3 text-right font-medium">边际净收益</th>
            <th className="px-4 py-3 text-right font-medium">优化器</th>
            <th className="w-96 px-4 py-3 font-medium">原因</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {evaluations.map((evaluation) => (
            <tr className="text-sm text-slate-300" key={`${evaluation.lots}-${evaluation.application_amount_hkd}`}>
              <td className="px-4 py-3 font-medium text-slate-100">{evaluation.lots.toLocaleString()}</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.application_amount_hkd)}</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.cash_required_hkd)}</td>
              <td className="px-4 py-3 text-right">{formatPercent(evaluation.expected_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">HK$ {formatMoney(evaluation.expected_allocated_amount_hkd)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalNumber(evaluation.expected_allocated_lots)}</td>
              <td className="px-4 py-3 text-right">{allocationSourceLabel(evaluation.allocation_source)}</td>
              <td className="px-4 py-3 text-right">{evaluation.calibration_sample_count ?? 0}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.rule_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.empirical_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{formatOptionalRate(evaluation.expected_allocation_rate)}</td>
              <td className="px-4 py-3 text-right">{confidenceLabel(evaluation.allocation_confidence)}</td>
              <td className={`px-4 py-3 text-right ${evaluation.expected_net_profit_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                HK$ {formatMoney(evaluation.expected_net_profit_hkd)}
              </td>
              <td className={`px-4 py-3 text-right ${evaluation.marginal_net_profit_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                HK$ {formatMoney(evaluation.marginal_net_profit_hkd)}
              </td>
              <td className="px-4 py-3 text-right">{evaluation.selected_by_optimizer ? '已选' : '未选'}</td>
              <td className="whitespace-normal px-4 py-3 leading-snug text-slate-400">
                <div>{explainDecisionReason(evaluation.skip_reason)}</div>
                {evaluation.allocation_reason ? (
                  <div className="mt-1 font-mono text-[11px] leading-relaxed text-slate-500">{evaluation.allocation_reason}</div>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Metric({ label, value, tone = 'neutral' }: { label: string; value: string; tone?: 'neutral' | 'up' | 'down' }) {
  const toneClass = tone === 'up' ? 'text-emerald-300' : tone === 'down' ? 'text-rose-300' : 'text-slate-100'
  return (
    <div className="rounded-lg border border-white/8 bg-white/[0.02] px-3 py-2">
      <div className="text-xs text-slate-500">{label}</div>
      <div className={`mt-1 font-medium ${toneClass}`}>{value}</div>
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
  const label = kind === 'model' ? '模型' : 'Baseline'
  const className = kind === 'model' ? 'border-[#2dd4bf]/20 bg-[#2dd4bf]/10 text-[#2dd4bf]' : 'border-white/8 bg-white/[0.03] text-slate-300'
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

function formatOptionalRate(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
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

function formatOptionalNumber(value?: number) {
  return value === undefined || value === 0 ? '—' : formatMoney(value)
}

function parseCashInput(value: string) {
  const parsed = Number(value.replaceAll(',', '').trim())
  return Number.isFinite(parsed) ? parsed : 0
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
