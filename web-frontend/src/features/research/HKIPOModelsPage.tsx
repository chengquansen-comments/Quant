import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw, Trophy } from 'lucide-react'

import { formatDateTime, formatMoney, formatPercent } from '../../shared/lib/format'
import {
  formatHKIPOModelDisplayID,
  getHKIPOModelComponents,
  promoteHKIPOModelComponent,
  type HKIPOModel,
  type HKIPOModelBundle,
  type HKIPOModelType,
} from '../../shared/services/hkipoResearch'
import { Card } from '../../shared/ui/Card'
import { HKIPONavTabs } from './HKIPONavTabs'

const tabs: Array<{ type: HKIPOModelType; label: string }> = [
  { type: 'allocation', label: '中签预测' },
  { type: 'subscription', label: '申购倍数' },
  { type: 'return', label: '涨幅预测' },
  { type: 'decision', label: '打新决策' },
]

export function HKIPOModelsPage() {
  const queryClient = useQueryClient()
  const [activeType, setActiveType] = useState<HKIPOModelType>('allocation')
  const componentsQuery = useQuery({
    queryKey: ['hkipo-model-components'],
    queryFn: getHKIPOModelComponents,
  })
  const promoteMutation = useMutation({
    mutationFn: promoteHKIPOModelComponent,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-components'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-model-bundle'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-predictions'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-backtest'] })
      await queryClient.invalidateQueries({ queryKey: ['hkipo-live-comparison'] })
    },
  })
  const components = componentsQuery.data?.components ?? []
  const usingLegacyComponents = components.some((model) => model.is_legacy)
  const activeModels = useMemo(
    () => components.filter((model) => model.model_type === activeType).sort(modelSort),
    [activeType, components],
  )
  const loading = componentsQuery.isLoading || componentsQuery.isFetching || promoteMutation.isPending
  const errorMessage = componentsQuery.error instanceof Error ? componentsQuery.error.message : promoteMutation.error instanceof Error ? promoteMutation.error.message : ''

  return (
    <div className="space-y-4">
      <HKIPONavTabs />
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100">HKIPO 模型组件</h1>
          <div className="mt-2 text-sm text-slate-500">allocation / subscription / return / decision</div>
        </div>
        <button
          className="inline-flex items-center gap-2 rounded-full border border-white/8 bg-white/[0.03] px-4 py-2 text-sm font-medium text-slate-300 transition hover:border-[#2dd4bf]/20 hover:text-[#2dd4bf]"
          disabled={loading}
          onClick={() => componentsQuery.refetch()}
          type="button"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          刷新
        </button>
      </div>

      {errorMessage ? <Card className="border-rose-500/20 p-4 text-sm text-rose-300">{errorMessage}</Card> : null}
      {usingLegacyComponents ? (
        <Card className="border-amber-500/20 bg-amber-500/[0.04] p-4 text-sm text-amber-200">
          当前后端尚未接入 model-components API，下面暂按旧模型列表映射展示；设为 Champion 需要新版后端接口。
        </Card>
      ) : null}
      <BundleSummary bundle={componentsQuery.data?.bundle} />

      <Card className="overflow-hidden">
        <div className="border-b border-white/6 px-5 py-4">
          <div className="flex gap-2 overflow-x-auto" role="tablist" aria-label="HKIPO 模型类型">
            {tabs.map((tab) => {
              const active = tab.type === activeType
              return (
                <button
                  aria-selected={active}
                  className={`min-w-[120px] rounded-lg border px-4 py-2 text-sm font-medium transition ${active ? 'border-[#2dd4bf]/40 bg-[#2dd4bf]/10 text-[#2dd4bf]' : 'border-white/8 bg-white/[0.02] text-slate-300 hover:border-white/16 hover:bg-white/[0.04]'}`}
                  key={tab.type}
                  onClick={() => setActiveType(tab.type)}
                  role="tab"
                  type="button"
                >
                  {tab.label}
                </button>
              )
            })}
          </div>
        </div>
        <ModelTable
          disabled={loading}
          models={activeModels}
          onPromote={(id) => promoteMutation.mutate(id)}
        />
      </Card>
    </div>
  )
}

function BundleSummary({ bundle }: { bundle?: HKIPOModelBundle }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      <BundleCard title="中签 Champion" model={bundle?.allocation} id={bundle?.allocation_model_id} />
      <BundleCard title="申购倍数 Champion" model={bundle?.subscription} id={bundle?.subscription_model_id} />
      <BundleCard title="涨幅 Champion" model={bundle?.return} id={bundle?.return_model_id} />
      <BundleCard title="决策 Champion" model={bundle?.decision} id={bundle?.decision_model_id} />
    </div>
  )
}

function BundleCard({ title, model, id }: { title: string; model?: HKIPOModel; id?: string }) {
  return (
    <Card className="p-4">
      <div className="text-xs uppercase tracking-[0.22em] text-slate-500">{title}</div>
      <div className="mt-2 font-mono text-xl text-slate-100">{formatHKIPOModelDisplayID(model?.model_type, id, model?.display_id)}</div>
      <div className="mt-1 truncate text-sm text-slate-400">{model?.name ?? 'Baseline'}</div>
    </Card>
  )
}

function ModelTable({ disabled, models, onPromote }: { disabled: boolean; models: HKIPOModel[]; onPromote: (id: string) => void }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-[1160px] table-fixed divide-y divide-white/6">
        <thead className="bg-white/[0.02]">
          <tr className="text-left text-xs uppercase tracking-[0.18em] text-slate-500">
            <th className="w-28 px-5 py-3 font-medium">ID</th>
            <th className="w-32 px-5 py-3 font-medium">role</th>
            <th className="w-32 px-5 py-3 font-medium">champion</th>
            <th className="w-40 px-5 py-3 font-medium">创建</th>
            <th className="w-40 px-5 py-3 font-medium">启用</th>
            <th className="w-72 px-5 py-3 font-medium">关键指标</th>
            <th className="px-5 py-3 font-medium">参数摘要</th>
            <th className="w-44 px-5 py-3 text-right font-medium">操作</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {models.map((model) => (
            <tr className="text-sm text-slate-300" key={`${model.model_type}-${model.id}`}>
              <td className="px-5 py-4 font-mono text-slate-100">{formatHKIPOModelDisplayID(model.model_type, model.id, model.display_id)}</td>
              <td className="px-5 py-4">{model.role}</td>
              <td className="px-5 py-4">{model.is_champion ? <ChampionBadge /> : <span className="text-slate-500">—</span>}</td>
              <td className="px-5 py-4 text-slate-400">{model.created_at ? formatDateTime(model.created_at).split(' ')[0] : '—'}</td>
              <td className="px-5 py-4 text-slate-400">{model.activated_at ? formatDateTime(model.activated_at).split(' ')[0] : '—'}</td>
              <td className="px-5 py-4">{formatReport(model)}</td>
              <td className="px-5 py-4 text-slate-400">{formatParamSummary(model)}</td>
              <td className="px-5 py-4 text-right">
                <button
                  className="inline-flex h-9 items-center justify-center gap-2 rounded-full border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-3 text-sm font-medium text-[#2dd4bf] transition hover:bg-[#2dd4bf]/15 disabled:cursor-not-allowed disabled:border-white/8 disabled:bg-white/[0.03] disabled:text-slate-500"
                  disabled={disabled || model.is_default || model.is_champion || model.is_legacy}
                  onClick={() => onPromote(model.id)}
                  type="button"
                >
                  <Trophy className="h-4 w-4" />
                  {model.is_legacy ? '待接入' : '设为 Champion'}
                </button>
              </td>
            </tr>
          ))}
          {models.length === 0 ? (
            <tr>
              <td className="px-5 py-8 text-center text-sm text-slate-500" colSpan={8}>
                暂无模型
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  )
}

function ChampionBadge() {
  return <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-300">champion</span>
}

function formatReport(model: HKIPOModel) {
  const report = model.report
  if (!report) {
    return <span className="text-slate-500">—</span>
  }
  if (model.model_type === 'allocation') {
    const hasExposureMetric = report.allocation_amount_weighted_abs_error !== undefined || report.allocation_profit_exposure_error_hkd !== undefined
    return (
      <div className="space-y-1 font-mono text-xs text-slate-300">
        <div>
          AEE {hasExposureMetric ? formatPercent(report.allocation_amount_weighted_abs_error ?? 0) : '—'} / Exp{' '}
          {hasExposureMetric ? formatMoney(report.allocation_profit_exposure_error_hkd ?? 0) : '—'}
        </div>
        <div>RMSE {formatPercent(report.allocation_rmse ?? report.test_rmse)} / MAE {formatPercent(report.allocation_mae ?? 0)}</div>
        <div>MAPE20 {(report.allocation_clipped_mape_20 ?? 0).toFixed(2)}x / {formatMoney(report.allocation_evaluated_rows ?? report.sample_count)} samples</div>
      </div>
    )
  }
  if (model.model_type === 'subscription') {
    return (
      <div className="space-y-1 font-mono text-xs text-slate-300">
        <div>MAPE {formatPercent(report.subscription_mape ?? 0)} / cMAPE20 {formatPercent(report.subscription_clipped_mape_20 ?? 0)}</div>
        <div>LogMAE {(report.subscription_log_mae ?? 0).toFixed(3)} / Fold {(report.subscription_fold_mae ?? 0).toFixed(2)}x</div>
        <div>LogRMSE {(report.subscription_log_rmse ?? report.raw_test_rmse ?? 0).toFixed(3)} / base LogMAE {(report.subscription_baseline_log_mae ?? 0).toFixed(3)}</div>
        <div>raw MAE {formatMoney(report.subscription_mae ?? 0)}x / RMSE {formatMoney(report.subscription_rmse ?? report.test_rmse)}x</div>
        <div>{report.subscription_target_kind ?? 'multiple'} / weight {report.subscription_training_weighting ?? 'recent'}</div>
        <div>BaseQ {(report.subscription_baseline_quantile ?? 0).toFixed(2)} / shrink {(report.subscription_prediction_shrinkage ?? 0).toFixed(2)}</div>
        <div>RecentW {(report.subscription_recent_weight ?? 0).toFixed(2)} / base {formatMoney(report.subscription_baseline_multiple ?? report.subscription_median_multiple ?? 0)}x</div>
        <div>EV fb {(report.subscription_equilibrium_strength ?? 0).toFixed(2)} / min {(report.subscription_equilibrium_min_damp ?? 0).toFixed(2)}</div>
        <div>Median {formatMoney(report.subscription_median_multiple ?? 0)}x / {formatMoney(report.subscription_evaluated_rows ?? report.sample_count)} samples</div>
      </div>
    )
  }
  return (
    <div className="space-y-1 font-mono text-xs text-slate-300">
      <div>test {formatPercent(report.test_direction_rate)} / RMSE {formatPercent(report.test_rmse)}</div>
      <div>AUC {report.break_auc.toFixed(3)} / P05 {formatPercent(report.return_residual_p05 ?? 0)}</div>
    </div>
  )
}

function formatParamSummary(model: HKIPOModel) {
  if (model.is_default) {
    return 'baseline'
  }
  if (model.is_legacy) {
    return 'legacy models API'
  }
  const report = model.report
  if (!report) {
    return model.name
  }
  if (model.model_type === 'allocation') {
    return `${report.allocation_production_model ?? report.model_kind ?? 'allocation'} · ${formatMoney(report.allocation_evaluated_rows ?? report.sample_count)} samples`
  }
  if (model.model_type === 'subscription') {
    return `${report.model_kind ?? 'subscription'} · ${formatMoney(report.subscription_evaluated_rows ?? report.sample_count)} samples`
  }
  return `${report.model_kind ?? 'ridge_v1'} · ${formatMoney(report.sample_count)} samples`
}

function modelSort(left: HKIPOModel, right: HKIPOModel) {
  if (left.is_champion !== right.is_champion) {
    return left.is_champion ? -1 : 1
  }
  if (left.is_default !== right.is_default) {
    return left.is_default ? 1 : -1
  }
  if (left.is_legacy !== right.is_legacy) {
    return left.is_legacy ? 1 : -1
  }
  return right.id.localeCompare(left.id, undefined, { numeric: true })
}
