import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, RefreshCw } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  calibrateHKIPOModel,
  getHKIPODatasetSummary,
  getHKIPOModels,
  getHKIPOPredictions,
  runHKIPOBacktest,
  type HKIPOBacktestMetrics,
  type HKIPOCalibrationReport,
  type HKIPOModel,
  type HKIPOPrediction,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'

export function HKIPOResearchPage() {
  const queryClient = useQueryClient()
  const [selectedModelID, setSelectedModelID] = useState('baseline')
  const [modelInitialized, setModelInitialized] = useState(false)
  const financingLeverage = 10
  const summaryQuery = useQuery({
    queryKey: ['hkipo-summary'],
    queryFn: () => getHKIPODatasetSummary({ limit: 5000 }),
  })
  const modelsQuery = useQuery({
    queryKey: ['hkipo-models'],
    queryFn: getHKIPOModels,
  })
  const predictionsQuery = useQuery({
    queryKey: ['hkipo-predictions', selectedModelID, financingLeverage],
    queryFn: () => getHKIPOPredictions({ limit: 200, model_id: selectedModelID, financing_leverage: financingLeverage }),
  })
  const backtestQuery = useQuery({
    queryKey: ['hkipo-backtest', selectedModelID, financingLeverage],
    queryFn: () => runHKIPOBacktest({ starting_cash_hkd: 1_000_000, model_id: selectedModelID, financing_leverage: financingLeverage }),
    enabled: Boolean(selectedModelID),
  })

  const predictions = useMemo(
    () =>
      [...(predictionsQuery.data?.predictions ?? [])].sort((a, b) => {
        if (b.decision_ms !== a.decision_ms) {
          return b.decision_ms - a.decision_ms
        }
        return b.score - a.score
      }),
    [predictionsQuery.data?.predictions],
  )

  const calibrateMutation = useMutation({
    mutationFn: () => calibrateHKIPOModel({ test_ratio: 0.25, ridge_lambda: 0.35 }),
    onSuccess: async (result) => {
      setSelectedModelID(`gene:${result.champion_id}`)
      await queryClient.invalidateQueries({ queryKey: ['hkipo-predictions'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-summary'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-models'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-backtest'] })
    },
  })

  useEffect(() => {
    const models = modelsQuery.data?.models ?? []
    if (modelInitialized || !models.length) {
      return
    }
    const champion = models.find((model) => model.is_champion)
    if (champion) {
      setSelectedModelID(champion.id)
    } else if (!models.some((model) => model.id === selectedModelID)) {
      setSelectedModelID('baseline')
    }
    setModelInitialized(true)
  }, [modelInitialized, modelsQuery.data?.models, selectedModelID])

  const summary = summaryQuery.data
  const loading = summaryQuery.isLoading || predictionsQuery.isLoading || backtestQuery.isLoading || calibrateMutation.isPending
  const selectedModel = (modelsQuery.data?.models ?? []).find((model) => model.id === selectedModelID)
  const calibrationReport = calibrateMutation.data?.report ?? selectedModel?.report

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">港股打新预测</h1>
          <div className="mt-2 text-sm text-slate-500">
            {summary?.from_decision_ms ? formatDateTime(summary.from_decision_ms).split(' ')[0] : '—'} 至{' '}
            {summary?.to_decision_ms ? formatDateTime(summary.to_decision_ms).split(' ')[0] : '—'}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            className="rounded-full border border-white/8 bg-[#020617] px-4 py-2 text-sm text-slate-200 outline-none"
            onChange={(event) => setSelectedModelID(event.target.value)}
            value={selectedModelID}
          >
            {(modelsQuery.data?.models ?? [{ id: 'baseline', name: 'Baseline', role: 'builtin', is_default: true, is_champion: false }]).map((model) => (
              <option key={model.id} value={model.id}>
                {model.name}
              </option>
            ))}
          </select>
          <button
            className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/[0.03] px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
            disabled={loading}
            onClick={() => {
              void summaryQuery.refetch()
              void predictionsQuery.refetch()
              void backtestQuery.refetch()
            }}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            刷新
          </button>
          <button
            className="inline-flex items-center gap-2 rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-[#5eead4] disabled:cursor-not-allowed disabled:opacity-60"
            disabled={loading || (summary?.count ?? 0) < 20}
            onClick={() => calibrateMutation.mutate()}
            type="button"
          >
            <RefreshCw className={`h-4 w-4 ${calibrateMutation.isPending ? 'animate-spin' : ''}`} />
            训练/校准模型
          </button>
        </div>
      </div>

      <ModelPanel model={selectedModel} />
      {calibrationReport ? <CalibrationPanel report={calibrationReport} /> : null}
      {backtestQuery.data ? <BacktestPanel metrics={backtestQuery.data} /> : null}
      {calibrateMutation.error ? (
        <Card className="border-rose-500/20 p-4 text-sm text-rose-300">{calibrateMutation.error.message}</Card>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Stat label="样本数" value={String(summary?.count ?? 0)} />
        <Stat label="首日均值" value={formatPercent(summary?.average_day1_return_pct ?? 0)} tone={(summary?.average_day1_return_pct ?? 0) >= 0 ? 'up' : 'down'} />
        <Stat label="首日胜率" value={formatPercent(summary?.day1_win_rate ?? 0)} />
        <Stat label="破发率" value={formatPercent(summary?.day1_break_rate ?? 0)} tone={(summary?.day1_break_rate ?? 0) > 0.25 ? 'down' : 'up'} />
      </div>

      <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-4">
        <Coverage label="公开认购倍数" count={summary?.public_subscription_multiple_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="一手中签率" count={summary?.one_lot_success_rate_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="滚动新股情绪" count={summary?.recent_ipo_feature_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="短期情绪动量" count={summary?.recent_ipo_momentum_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="近期首日波动" count={summary?.recent_ipo_volatility_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="30天上市密度" count={summary?.recent_ipo_count_30d_count ?? 0} total={summary?.count ?? 0} />
        <Coverage label="发行/市值比例" count={summary?.offer_to_market_cap_count ?? 0} total={summary?.count ?? 0} />
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-white/6 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-100">预测列表</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-white/6">
            <thead className="bg-white/[0.02]">
              <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
                <th className="px-5 py-3 font-medium">代码</th>
                <th className="px-5 py-3 font-medium">名称</th>
                <th className="px-5 py-3 font-medium">行业</th>
                <th className="px-5 py-3 font-medium">上市日</th>
                <th className="px-5 py-3 text-right font-medium">发行价</th>
                <th className="px-5 py-3 text-right font-medium">每手</th>
                <th className="px-5 py-3 text-right font-medium">锁资天</th>
                <th className="px-5 py-3 text-right font-medium">发行规模</th>
                <th className="px-5 py-3 text-right font-medium">市值</th>
                <th className="px-5 py-3 text-right font-medium">发行/市值</th>
                <th className="px-5 py-3 text-right font-medium">公开发售</th>
                <th className="px-5 py-3 text-right font-medium">基石</th>
                <th className="px-5 py-3 text-right font-medium">申购额</th>
                <th className="px-5 py-3 text-right font-medium">手数</th>
                <th className="px-5 py-3 text-right font-medium">阶梯</th>
                <th className="px-5 py-3 text-right font-medium">方式</th>
                <th className="px-5 py-3 text-right font-medium">现金占用</th>
                <th className="px-5 py-3 text-right font-medium">中签率</th>
                <th className="px-5 py-3 text-right font-medium">一手率</th>
                <th className="px-5 py-3 text-right font-medium">公开倍数</th>
                <th className="px-5 py-3 text-right font-medium">孖展倍数</th>
                <th className="px-5 py-3 text-right font-medium">国际倍数</th>
                <th className="px-5 py-3 text-right font-medium">资金ROI</th>
                <th className="px-5 py-3 text-right font-medium">预期净额</th>
                <th className="px-5 py-3 text-right font-medium">首日预期</th>
                <th className="px-5 py-3 text-right font-medium">首周预期</th>
                <th className="px-5 py-3 text-right font-medium">亏损概率</th>
                <th className="px-5 py-3 text-right font-medium">评分</th>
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
                <th className="px-5 py-3 text-right font-medium">真实中签</th>
                <th className="px-5 py-3 text-right font-medium">真实首日</th>
                <th className="px-5 py-3 text-right font-medium">真实首周</th>
                <th className="px-5 py-3 text-right font-medium">实际成本</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {predictions.map((item) => (
                <PredictionRow item={item} key={`${item.stock_code}-${item.decision_ms}`} />
              ))}
              {!loading && predictions.length === 0 ? (
                <tr>
                  <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={42}>
                    暂无样本
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function ModelPanel({ model }: { model?: HKIPOModel }) {
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">当前模型</h2>
          <div className="mt-1 text-sm text-slate-500">{model?.name ?? 'Baseline'}</div>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="rounded-full border border-white/8 bg-white/[0.03] px-3 py-1.5 text-slate-300">{model?.role ?? 'builtin'}</span>
          {model?.is_champion ? <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1.5 text-emerald-300">champion</span> : null}
          {model?.is_default ? <span className="rounded-full border border-sky-500/20 bg-sky-500/10 px-3 py-1.5 text-sky-300">baseline</span> : null}
          <span className="rounded-full border border-white/8 bg-white/[0.03] px-3 py-1.5 text-slate-300">
            10x financing
          </span>
          {model?.activated_at ? <span className="rounded-full border border-white/8 bg-white/[0.03] px-3 py-1.5 text-slate-400">{formatDateTime(model.activated_at)}</span> : null}
        </div>
      </div>
    </Card>
  )
}

function BacktestPanel({ metrics }: { metrics: HKIPOBacktestMetrics }) {
  const tradeWinRate = metrics.subscribe_count > 0 ? metrics.win_count / metrics.subscribe_count : 0
  const settledCount = metrics.settled_count ?? metrics.subscribe_count
  const missingActualCount = metrics.missing_actual_allocation_count ?? 0
  const trades = metrics.trades ?? []
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-7">
        <Stat label="回测 ROI" value={formatPercent(metrics.roi)} tone={metrics.roi >= 0 ? 'up' : 'down'} />
        <Stat label="回测收益" value={`HK$ ${formatMoney(metrics.net_profit_hkd)}`} tone={metrics.net_profit_hkd >= 0 ? 'up' : 'down'} />
        <Stat label="最大回撤" value={formatPercent(metrics.max_drawdown)} tone={metrics.max_drawdown > 0.1 ? 'down' : 'neutral'} />
        <Stat label="申购次数" value={String(metrics.subscribe_count)} />
        <Stat label="官方结算" value={String(settledCount)} />
        <Stat label="预测补算" value={String(missingActualCount)} tone={missingActualCount > 0 ? 'down' : 'neutral'} />
        <Stat label="申购胜率" value={formatPercent(tradeWinRate)} />
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-white/6 px-5 py-4">
          <h2 className="text-lg font-semibold text-slate-100">回测明细</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-white/6">
            <thead className="bg-white/[0.02]">
              <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
                <th className="px-5 py-3 font-medium">决策日</th>
                <th className="px-5 py-3 font-medium">代码</th>
                <th className="px-5 py-3 font-medium">动作</th>
                <th className="px-5 py-3 text-right font-medium">公开倍数</th>
                <th className="px-5 py-3 text-right font-medium">孖展倍数</th>
                <th className="px-5 py-3 text-right font-medium">国际倍数</th>
                <th className="px-5 py-3 text-right font-medium">申购额</th>
                <th className="px-5 py-3 text-right font-medium">手数</th>
                <th className="px-5 py-3 text-right font-medium">结算获配</th>
                <th className="px-5 py-3 text-right font-medium">获配来源</th>
                <th className="px-5 py-3 text-right font-medium">真实首日</th>
                <th className="px-5 py-3 text-right font-medium">实际收益</th>
                <th className="px-5 py-3 text-right font-medium">预期净额</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {trades.map((trade, index) => (
                <tr className="text-sm text-slate-300 transition hover:bg-white/[0.025]" key={`${trade.decision_ms}-${trade.stock_code}-${index}`}>
                  <td className="px-5 py-3 text-slate-400">{formatDateTime(trade.decision_ms).split(' ')[0]}</td>
                  <td className="px-5 py-3 font-mono text-slate-100">{trade.stock_code}</td>
                  <td className="px-5 py-3 text-xs">
                    <span className={`rounded-full border px-2 py-1 ${trade.action === 'SUBSCRIBE' ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-white/8 bg-white/[0.03] text-slate-400'}`}>
                      {trade.action === 'SUBSCRIBE' ? '申购' : '跳过'}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatMultiple(trade.public_subscription_multiple)}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatMultiple(trade.margin_subscription_multiple)}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatMultiple(trade.international_subscription_multiple)}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.application_amount_hkd ? `HK$ ${formatMoney(trade.application_amount_hkd)}` : '—'}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{trade.application_lots ? `${formatMoney(trade.application_lots)} 手` : '—'}</td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">{formatOptionalPercent(trade.actual_allocation_rate)}</td>
                  <td className="px-5 py-3 text-right text-xs text-slate-400">{allocationSourceLabel(trade.actual_allocation_source)}</td>
                  <td className="px-5 py-3 text-right">{trade.settled ? <ReturnValue value={trade.actual_exit_return_pct ?? 0} /> : <span className="text-slate-500">—</span>}</td>
                  <td className={`px-5 py-3 text-right font-mono ${trade.realized_pnl_hkd >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                    {trade.settled ? `HK$ ${formatMoney(trade.realized_pnl_hkd)}` : <span className="text-slate-500">未结算</span>}
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-slate-300">HK$ {formatMoney(trade.expected_net_hkd)}</td>
                </tr>
              ))}
              {trades.length === 0 ? (
                <tr>
                  <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={13}>
                    暂无回测明细
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function CalibrationPanel({ report }: { report: HKIPOCalibrationReport }) {
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">校准结果</h2>
          <div className="mt-1 text-sm text-slate-500">
            {report.model_kind ?? 'ridge_v1'}，训练样本 {report.train_count}，留出测试 {report.test_count}
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-5 xl:grid-cols-7">
          <MiniMetric label="特征数" value={String(report.feature_count ?? 0)} />
          <MiniMetric label="测试方向" value={formatPercent(report.test_direction_rate)} />
          <MiniMetric label="测试 RMSE" value={formatPercent(report.test_rmse)} />
          <MiniMetric label="基线 RMSE" value={formatPercent(report.baseline_rmse)} />
          <MiniMetric label="破发 AUC" value={report.break_auc.toFixed(3)} />
          <MiniMetric label="收益斜率" value={(report.return_calibration_slope ?? 1).toFixed(2)} />
          <MiniMetric label="P05/P95" value={`${formatPercent(report.return_residual_p05 ?? -0.18)} / ${formatPercent(report.return_residual_p95 ?? 0.25)}`} />
        </div>
      </div>
    </Card>
  )
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] px-3 py-2">
      <div className="text-[11px] uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-1 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function PredictionRow({ item }: { item: HKIPOPrediction }) {
  return (
    <tr className="text-sm text-slate-300 transition hover:bg-white/[0.025]">
      <td className="px-5 py-4 font-mono text-slate-100">{item.stock_code}</td>
      <td className="max-w-[320px] truncate px-5 py-4 text-slate-200">{item.name ?? '—'}</td>
      <td className="max-w-[180px] truncate px-5 py-4 text-slate-400">{item.industry ?? '—'}</td>
      <td className="px-5 py-4 text-slate-400">{formatDateTime(item.listing_ms).split(' ')[0]}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.offer_price_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.board_lot_size?.toLocaleString() ?? '—'}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.days_locked || '—'}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatCompactHKD(item.offer_size_hkd)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatCompactHKD(item.market_cap_hkd)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.offer_to_market_cap_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.public_offer_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.cornerstone_pct)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.application_amount_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.application_lots ? `${formatMoney(item.application_lots)} 手` : '—'}</td>
      <td className="px-5 py-4 text-right text-xs">
        <span className={`rounded-full border px-2 py-1 ${item.has_lot_tiers ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-amber-500/20 bg-amber-500/10 text-amber-300'}`}>
          {item.has_lot_tiers ? `${item.application_tier_count ?? 0}档` : '未接入'}
        </span>
      </td>
      <td className="px-5 py-4 text-right text-xs">
        <span className={`rounded-full border px-2 py-1 ${item.execution_mode === 'cash' ? 'border-sky-500/20 bg-sky-500/10 text-sky-300' : 'border-violet-500/20 bg-violet-500/10 text-violet-300'}`}>
          {item.execution_mode === 'cash' ? '现金' : '融资'}
        </span>
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.cash_required_hkd ?? 0)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatPercent(item.allocation_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.one_lot_success_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.public_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.margin_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatMultiple(item.international_subscription_multiple)}</td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.expected_cash_roi} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">HK$ {formatMoney(item.expected_net_hkd)}</td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.expected_day1_return_pct} />
      </td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.expected_week1_return_pct} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatPercent(item.loss_probability)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{item.score.toFixed(3)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.recent_ipo_avg_return ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_win_rate)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_break_rate)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.recent_ipo_momentum ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.recent_ipo_return_volatility)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalNumber(item.recent_ipo_count_30d)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.revenue_growth ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.gross_margin)}</td>
      <td className="px-5 py-4 text-right"><ReturnValue value={item.net_margin ?? 0} /></td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalNumber(item.sponsor_score)}</td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.actual_allocation_rate)}</td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.actual_day1_return_pct ?? 0} />
      </td>
      <td className="px-5 py-4 text-right">
        <ReturnValue value={item.actual_week1_return_pct ?? 0} />
      </td>
      <td className="px-5 py-4 text-right font-mono text-slate-300">{formatOptionalPercent(item.actual_cost_pct)}</td>
    </tr>
  )
}

function Stat({ label, value, tone = 'neutral' }: { label: string; value: string; tone?: 'neutral' | 'up' | 'down' }) {
  const valueClass = tone === 'up' ? 'text-emerald-300' : tone === 'down' ? 'text-rose-300' : 'text-slate-100'
  return (
    <Card className="p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{label}</div>
      <div className={`mt-2 font-mono text-xl ${valueClass}`}>{value}</div>
    </Card>
  )
}

function Coverage({ label, count, total }: { label: string; count: number; total: number }) {
  const pct = total > 0 ? count / total : 0
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-4">
        <div className="text-sm font-medium text-slate-200">{label}</div>
        <div className="font-mono text-sm text-slate-400">
          {formatMoney(count)} / {formatMoney(total)}
        </div>
      </div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/[0.04]">
        <div className="h-full rounded-full bg-[#2dd4bf]" style={{ width: `${Math.min(100, Math.max(0, pct * 100))}%` }} />
      </div>
    </Card>
  )
}

function ReturnValue({ value }: { value: number }) {
  const positive = value >= 0
  const Icon = positive ? ArrowUp : ArrowDown
  return (
    <span className={`inline-flex items-center justify-end gap-1 font-mono ${positive ? 'text-emerald-300' : 'text-rose-300'}`}>
      <Icon className="h-3.5 w-3.5" />
      {formatPercent(value)}
    </span>
  )
}

function formatOptionalPercent(value?: number) {
  return value === undefined || value === 0 ? '—' : formatPercent(value)
}

function formatOptionalNumber(value?: number) {
  return value === undefined || value === 0 ? '—' : formatMoney(value)
}

function formatMultiple(value?: number) {
  return value === undefined || value === 0 ? '—' : `${formatMoney(value)}x`
}

function allocationSourceLabel(source?: string) {
  switch (source) {
    case 'official_allotment_ladder':
      return '官方分档'
    case 'event_actual_allocation_rate':
      return '事件真实率'
    case 'model_estimated_allocation_rate':
      return '预测补算'
    default:
      return source || '—'
  }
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
