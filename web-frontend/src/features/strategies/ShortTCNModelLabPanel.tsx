import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { formatDateTime, formatPercent } from '../../shared/lib/format'
import {
  getShortTCNModelLabDecomposition,
  getShortTCNModelLabDiagnostics,
  getShortTCNModelLabGoNoGo,
  getShortTCNModelLabReport,
  getShortTCNModelLabStatus,
  getShortTCNModelLabValidation,
  replayShortTCNModel,
  runShortTCNWFO,
  trainShortTCNModel,
  type ShortTCNArtifactManifest,
  type ShortTCNAlphaDecompositionReport,
  type ShortTCNCompareReport,
  type ShortTCNDecompositionScenario,
  type ShortTCNDiagnosticsCompareReport,
  type ShortTCNDiagnosticsReport,
  type ShortTCNExecutionDelayPoint,
  type ShortTCNFeatureDiagnostic,
  type ShortTCNIntervalMetrics,
  type ShortTCNJointStressPoint,
  type ShortTCNMetricView,
  type ShortTCNMultiSymbolValidationReport,
  type ShortTCNModelLabStatus,
  type ShortTCNPeriodAttribution,
  type ShortTCNRegimeMetric,
  type ShortTCNResearchGoNoGoCompareReport,
  type ShortTCNResearchGoNoGoReport,
  type ShortTCNScoreBucketDiagnostic,
  type ShortTCNSplitValidationSummary,
  type ShortTCNThresholdGridPoint,
  type ShortTCNThresholdPerturbationPoint,
  type ShortTCNValidationCompareReport,
  type ShortTCNValidationReport,
  type ShortTCNWFOFoldDetail,
} from '../../shared/services/shorttcnModelLab'
import { Card } from '../../shared/ui/Card'

type ResearchView = '1h' | '4h' | 'compare' | 'multisymbol'

export function ShortTCNModelLabPanel() {
  const queryClient = useQueryClient()
  const [symbol, setSymbol] = useState('BTCUSDT')
  const [view, setView] = useState<ResearchView>('4h')
  const [minRows, setMinRows] = useState(300)
  const [showManifest, setShowManifest] = useState(false)

  const statusQuery = useQuery({
    queryKey: ['shorttcn-model-lab-status'],
    queryFn: getShortTCNModelLabStatus,
    refetchOnMount: 'always',
  })
  const reportQuery = useQuery({
    queryKey: ['shorttcn-model-lab-report', symbol, view],
    queryFn: () => getShortTCNModelLabReport(view, symbol),
    refetchOnMount: 'always',
    retry: false,
  })
  const diagnosticsQuery = useQuery({
    queryKey: ['shorttcn-model-lab-diagnostics', symbol, view],
    queryFn: () => getShortTCNModelLabDiagnostics(view, symbol),
    refetchOnMount: 'always',
    retry: false,
    enabled: view !== 'multisymbol',
  })
  const validationQuery = useQuery({
    queryKey: ['shorttcn-model-lab-validation', symbol, view],
    queryFn: () => getShortTCNModelLabValidation(view, symbol),
    refetchOnMount: 'always',
    retry: false,
  })
  const decompositionQuery = useQuery({
    queryKey: ['shorttcn-model-lab-decomposition', symbol, view],
    queryFn: () => getShortTCNModelLabDecomposition(view, symbol),
    refetchOnMount: 'always',
    retry: false,
    enabled: view !== 'compare' && view !== 'multisymbol',
  })
  const goNoGoQuery = useQuery({
    queryKey: ['shorttcn-model-lab-go-no-go', symbol, view],
    queryFn: () => getShortTCNModelLabGoNoGo(view, symbol),
    refetchOnMount: 'always',
    retry: false,
    enabled: view !== 'multisymbol',
  })
  const updateCache = (data: ShortTCNModelLabStatus) => {
    queryClient.setQueryData(['shorttcn-model-lab-status'], data)
    queryClient.setQueryData(['shorttcn-model-lab-report', data.symbol, data.interval], data)
  }
  const trainMutation = useMutation({ mutationFn: trainShortTCNModel, onSuccess: updateCache })
  const replayMutation = useMutation({ mutationFn: replayShortTCNModel, onSuccess: updateCache })
  const wfoMutation = useMutation({ mutationFn: runShortTCNWFO, onSuccess: updateCache })
  const mutationData = wfoMutation.data ?? replayMutation.data ?? trainMutation.data ?? null
  const status = mutationData?.interval === view ? mutationData : goNoGoQuery.data ?? decompositionQuery.data ?? diagnosticsQuery.data ?? validationQuery.data ?? reportQuery.data ?? null
  const directoryFallback = statusQuery.data?.artifact_directories?.[view] ?? (view === 'compare' ? 'data/local/shorttcn' : `data/local/shorttcn/${view}`)
  const isRunning = Boolean(status?.running || trainMutation.isPending || replayMutation.isPending || wfoMutation.isPending)
  const payload = { symbol, interval: view === 'compare' ? '4h' : view, min_rows: minRows }
  const error = trainMutation.error ?? replayMutation.error ?? wfoMutation.error ?? goNoGoQuery.error ?? decompositionQuery.error ?? diagnosticsQuery.error ?? validationQuery.error ?? reportQuery.error
  const flags = statusFlags(status)

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-slate-100">ShortTCN Research</h1>
            <div className="mt-1 font-mono text-sm text-slate-500">{status?.output_dir ?? directoryFallback}</div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200 disabled:opacity-60" disabled={reportQuery.isFetching} onClick={() => reportQuery.refetch()} type="button">
              Refresh report
            </button>
            <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200 disabled:opacity-60" disabled={diagnosticsQuery.isFetching} onClick={() => diagnosticsQuery.refetch()} type="button">
              Run shadow diagnostics
            </button>
            <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200 disabled:opacity-60" disabled={validationQuery.isFetching} onClick={() => validationQuery.refetch()} type="button">
              Run shadow validation
            </button>
            {view !== 'compare' && view !== 'multisymbol' ? (
              <>
                <button className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60" disabled={isRunning} onClick={() => trainMutation.mutate(payload)} type="button">
                  {isRunning ? 'Running' : 'Run shadow train'}
                </button>
                <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200 disabled:opacity-60" disabled={isRunning} onClick={() => replayMutation.mutate(payload)} type="button">
                  Run shadow replay
                </button>
                <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200 disabled:opacity-60" disabled={isRunning} onClick={() => wfoMutation.mutate(payload)} type="button">
                  Run shadow WFO
                </button>
              </>
            ) : null}
            <button className="rounded-full border border-white/10 px-4 py-2 text-sm text-slate-200" onClick={() => setShowManifest((value) => !value)} type="button">
              View manifest
            </button>
          </div>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-4">
          <Badge label="Research only" />
          <Badge label="Not production eligible" />
          <Badge label="Promotion disabled" />
          <Badge label="Surrogate model, not PyTorch TCN" />
          <Badge label="Frozen baseline, no parameter selection" />
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <Field label="Symbol" value={symbol} onChange={setSymbol} />
          <SelectField label="Research view" value={view} onChange={(value) => setView(value as ResearchView)} options={['1h', '4h', 'compare', 'multisymbol']} />
          <Field label="Min rows" type="number" value={String(minRows)} onChange={(value) => setMinRows(Number(value))} />
        </div>
        {error ? <div className="mt-4 rounded-lg border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">{String(error.message)}</div> : null}
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Research Status</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Status" value={status?.available ? 'available' : reportQuery.isLoading ? 'loading' : 'missing'} />
          <Stat label="Symbol" value={status?.symbol ?? symbol} />
          <Stat label="View" value={view} />
          <Stat label="Verdict" value={status?.verdict?.verdict ?? status?.compare_report?.verdict ?? 'research'} />
          <Stat label="Available intervals" value={(status?.available_intervals ?? statusQuery.data?.available_intervals ?? []).join(', ') || 'none'} />
          <Stat label="production_enabled" value={formatBool(flags.productionEnabled)} />
          <Stat label="promote_allowed" value={formatBool(flags.promoteAllowed)} />
          <Stat label="shadow_only" value={formatBool(flags.shadowOnly)} />
          <Stat label="is_deep_model" value={formatBool(flags.isDeepModel)} />
          <Stat label="diagnostics_only" value={formatBool(status?.diagnostics?.diagnostics_only ?? status?.validation?.diagnostics_only ?? status?.validation_compare?.diagnostics_only ?? true)} />
          <Stat label="validation_only" value={formatBool(status?.validation_only ?? status?.validation?.validation_only ?? status?.validation_compare?.validation_only ?? true)} />
          <Stat label="Model" value={status?.metadata?.model_type ?? status?.config?.model_type ?? 'go_short_tcn_surrogate'} />
        </div>
      </Card>

      {view === 'compare' ? (
        <ComparePanel compare={status?.compare_report} />
      ) : (
        <IntervalPanel status={status} />
      )}

      <DiagnosticsPanel compare={status?.diagnostics_compare} diagnostics={status?.diagnostics} view={view} />

      <ValidationPanel compare={validationQuery.data?.validation_compare ?? status?.validation_compare} multisymbol={validationQuery.data?.multisymbol_validation ?? status?.multisymbol_validation} validation={validationQuery.data?.validation ?? status?.validation} view={view} />

      <GoNoGoPanel compare={goNoGoQuery.data?.go_no_go_compare ?? status?.go_no_go_compare} decomposition={decompositionQuery.data?.alpha_decomposition ?? status?.alpha_decomposition} report={goNoGoQuery.data?.go_no_go ?? status?.go_no_go} view={view} />

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Promotion Blockers</h2>
        <BlockerList blockers={status?.promotion_blockers ?? status?.go_no_go?.promotion_blockers ?? status?.verdict?.promotion_blockers ?? status?.compare_report?.promotion_blockers ?? []} />
      </Card>

      <ManifestPanel compare={status?.compare_report} manifest={status?.artifact_manifest ?? status?.latest_manifest_summary} paths={status?.artifact_paths ?? {}} showManifest={showManifest} />
    </div>
  )
}

function IntervalPanel({ status }: { status: ShortTCNModelLabStatus | null }) {
  return (
    <>
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Triple Barrier</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-6">
          <Stat label="Input" value={formatInteger(status?.config?.input_length)} />
          <Stat label="ATR" value={formatInteger(status?.config?.atr_window)} />
          <Stat label="TP ATR" value={formatNumber(status?.config?.take_profit_atr)} />
          <Stat label="SL ATR" value={formatNumber(status?.config?.stop_loss_atr)} />
          <Stat label="Max hold" value={formatInteger(status?.config?.max_hold_bars)} />
          <Stat label="Policy" value={status?.config?.same_bar_tp_sl_policy ?? 'N/A'} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Replay Summary</h2>
        {status?.replay_report ? <MetricGrid metrics={status.replay_report.replay_summary} /> : <EmptyState text="No replay report." />}
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Baselines</h2>
        <MetricsTable rows={status?.baselines?.runs ?? {}} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Negative Controls</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Stat label="Random ROI" value={formatPercent(status?.controls?.random_overlay?.metrics.roi ?? 0)} />
          <Stat label="Neutral ROI" value={formatPercent(status?.controls?.neutral_short_scores?.metrics.roi ?? 0)} />
          <Stat label="Shuffled mean" value={formatPercent(status?.controls?.shuffled_short_scores?.mean_roi ?? 0)} />
          <Stat label="Percentile" value={formatPercent(status?.controls?.shuffled_short_scores?.model_percentile ?? 0)} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Cost Stress</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <Stat label="Verdict" value={status?.cost_stress?.verdict ?? 'N/A'} />
          <Stat label="Passed" value={formatBool(status?.cost_stress?.passed)} />
          <Stat label="x2 passed" value={formatBool(status?.cost_stress?.runs?.fee_slippage_x2?.cost_stress_passed)} />
        </div>
        <MetricsTable rows={Object.fromEntries(Object.entries(status?.cost_stress?.runs ?? {}).map(([name, run]) => [name, run.metrics]))} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">WFO</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Verdict" value={status?.wfo_report?.verdict ?? 'N/A'} />
          <Stat label="Folds" value={formatInteger(status?.wfo_report?.folds?.length)} />
          <Stat label="Mean delta" value={formatPercent(status?.wfo_report?.mean_roi_delta ?? 0)} />
          <Stat label="Positive folds" value={formatInteger(status?.wfo_report?.positive_roi_delta_folds)} />
          <Stat label="No lookahead" value={formatBool(status?.wfo_report?.no_lookahead_passed)} />
        </div>
        <WFOTable folds={status?.wfo_report?.folds ?? []} />
      </Card>
    </>
  )
}

function ComparePanel({ compare }: { compare?: ShortTCNCompareReport }) {
  if (!compare) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">1h vs 4h Compare</h2>
        <EmptyState text="No compare report." />
      </Card>
    )
  }
  return (
    <>
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">1h vs 4h Compare</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Verdict" value={compare.verdict} />
          <Stat label="production_enabled" value={formatBool(compare.production_enabled)} />
          <Stat label="promote_allowed" value={formatBool(compare.promote_allowed)} />
          <Stat label="shadow_only" value={formatBool(compare.shadow_only)} />
          <Stat label="is_deep_model" value={formatBool(compare.is_deep_model)} />
          <Stat label="Replay MAR" value={compare.comparison_summary.better_replay_mar} />
          <Stat label="Cost resilience" value={compare.comparison_summary.better_cost_resilience} />
          <Stat label="WFO stability" value={compare.comparison_summary.better_wfo_stability} />
          <Stat label="Research focus" value={compare.comparison_summary.recommended_research_focus} />
          <Stat label="Missing files" value={formatInteger(compare.missing_artifacts?.length ?? 0)} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Compare Metrics</h2>
        <CompareTable metrics={compare.metrics} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Missing Artifacts</h2>
        {compare.missing_artifacts?.length ? <PathList values={compare.missing_artifacts} /> : <EmptyState text="No missing artifacts." />}
      </Card>
    </>
  )
}

function DiagnosticsPanel({ compare, diagnostics, view }: { compare?: ShortTCNDiagnosticsCompareReport; diagnostics?: ShortTCNDiagnosticsReport; view: ResearchView }) {
  if (view === 'compare') {
    return <DiagnosticsComparePanel compare={compare} />
  }
  if (!diagnostics) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Diagnostics</h2>
        <EmptyState text="No diagnostics report." />
      </Card>
    )
  }
  return (
    <>
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Diagnostics Summary</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Version" value={formatInteger(diagnostics.diagnostics_version)} />
          <Stat label="diagnostics_only" value={formatBool(diagnostics.diagnostics_only)} />
          <Stat label="Replay ROI" value={formatPercent(diagnostics.summary.replay_roi)} />
          <Stat label="MaxDD" value={formatPercent(diagnostics.summary.max_drawdown)} />
          <Stat label="MAR" value={formatNumber(diagnostics.summary.mar)} />
          <Stat label="Trades" value={formatInteger(diagnostics.summary.trades)} />
          <Stat label="WFO folds" value={formatInteger(diagnostics.summary.wfo_folds)} />
          <Stat label="WFO mean delta" value={formatPercent(diagnostics.summary.wfo_mean_roi_delta_vs_flat)} />
          <Stat label="Cost x2" value={formatPercent(diagnostics.summary.cost_x2_roi)} />
          <Stat label="Cost x3" value={formatPercent(diagnostics.summary.cost_x3_roi)} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">WFO Fold Diagnostics</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Positive folds" value={formatInteger(diagnostics.wfo_diagnostics.fold_stability.positive_roi_delta_folds)} />
          <Stat label="Negative folds" value={formatInteger(diagnostics.wfo_diagnostics.fold_stability.negative_roi_delta_folds)} />
          <Stat label="Mean delta" value={formatPercent(diagnostics.wfo_diagnostics.fold_stability.mean_roi_delta)} />
          <Stat label="Median delta" value={formatPercent(diagnostics.wfo_diagnostics.fold_stability.median_roi_delta)} />
          <Stat label="Std delta" value={formatPercent(diagnostics.wfo_diagnostics.fold_stability.std_roi_delta)} />
        </div>
        <WFOFoldDetailTable folds={diagnostics.wfo_diagnostics.folds} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Time Attribution</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Stat label="Top 5% share" value={formatPercent(diagnostics.time_attribution.pnl_concentration.top_5_percent_periods_share)} />
          <Stat label="Top 10% share" value={formatPercent(diagnostics.time_attribution.pnl_concentration.top_10_percent_periods_share)} />
          <Stat label="Largest win share" value={formatPercent(diagnostics.time_attribution.pnl_concentration.largest_win_share)} />
          <Stat label="Largest loss share" value={formatPercent(diagnostics.time_attribution.pnl_concentration.largest_loss_share)} />
        </div>
        <PeriodTable rows={diagnostics.time_attribution.by_year} title="By year" />
        <PeriodTable rows={diagnostics.time_attribution.worst_periods} title="Worst periods" />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Score Buckets</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Stat label="Monotonicity" value={diagnostics.score_diagnostics.calibration.monotonicity_hint} />
          <Stat label="Usable signal" value={diagnostics.score_diagnostics.calibration.usable_signal_hint} />
          <Stat label="Top vs middle" value={formatPercent(diagnostics.score_diagnostics.calibration.top_bucket_edge_vs_middle)} />
          <Stat label="Bottom vs middle" value={formatPercent(diagnostics.score_diagnostics.calibration.bottom_bucket_edge_vs_middle)} />
        </div>
        <ScoreBucketTable rows={diagnostics.score_diagnostics.score_buckets} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Regime Diagnostics</h2>
        <RegimeTable title="Trend" rows={diagnostics.regime_diagnostics.by_trend_regime} />
        <RegimeTable title="Volatility" rows={diagnostics.regime_diagnostics.by_volatility_regime} />
        <RegimeTable title="Market drawdown" rows={diagnostics.regime_diagnostics.by_market_drawdown_regime} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Feature Diagnostics</h2>
        <div className="mt-4 text-sm text-slate-500">{diagnostics.feature_diagnostics.diagnostics_mode}</div>
        <FeatureDiagnosticTable rows={diagnostics.feature_diagnostics.leave_one_group_out} mode="leave-one-group-out" />
        <FeatureDiagnosticTable rows={diagnostics.feature_diagnostics.permutation_checks} mode="permutation" />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Threshold Sensitivity</h2>
        <div className="mt-4 text-sm text-slate-500">{diagnostics.threshold_sensitivity.note}</div>
        <ThresholdTable rows={diagnostics.threshold_sensitivity.grid} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Cost Sensitivity / Leakage Checks</h2>
        <CostSensitivityTable rows={diagnostics.cost_sensitivity.multipliers} />
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Stat label="Overlap" value={formatBool(diagnostics.leakage_checks.train_test_overlap_detected)} />
          <Stat label="Feature shift" value={diagnostics.leakage_checks.feature_future_shift_check.status} />
          <Stat label="Shuffle degradation" value={diagnostics.leakage_checks.label_shuffle_degradation.status} />
          <Stat label="Time reverse" value={diagnostics.leakage_checks.time_reverse_check.status} />
        </div>
        <BlockerList blockers={diagnostics.leakage_checks.warnings ?? []} />
      </Card>
    </>
  )
}

function DiagnosticsComparePanel({ compare }: { compare?: ShortTCNDiagnosticsCompareReport }) {
  if (!compare) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Diagnostics Compare</h2>
        <EmptyState text="No diagnostics compare report." />
      </Card>
    )
  }
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">Diagnostics Compare</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-5">
        <Stat label="Verdict" value={compare.verdict} />
        <Stat label="diagnostics_only" value={formatBool(compare.diagnostics_only)} />
        <Stat label="production_enabled" value={formatBool(compare.production_enabled)} />
        <Stat label="promote_allowed" value={formatBool(compare.promote_allowed)} />
        <Stat label="shadow_only" value={formatBool(compare.shadow_only)} />
        <Stat label="1h role" value={compare.research_conclusion.one_hour_role} />
        <Stat label="4h role" value={compare.research_conclusion.four_hour_role} />
        <Stat label="Primary focus" value={compare.research_conclusion.primary_focus} />
        <Stat label="Recommendation" value={compare.research_conclusion.production_recommendation} />
        <Stat label="Missing files" value={formatInteger(compare.missing_artifacts?.length ?? 0)} />
      </div>
      <KeyValueTable rows={compare.diagnostic_comparison} />
      <BlockerList blockers={compare.promotion_blockers} />
    </Card>
  )
}

function ValidationPanel({ compare, multisymbol, validation, view }: { compare?: ShortTCNValidationCompareReport; multisymbol?: ShortTCNMultiSymbolValidationReport; validation?: ShortTCNValidationReport; view: ResearchView }) {
  if (view === 'compare') {
    return <ValidationComparePanel compare={compare} />
  }
  if (view === 'multisymbol') {
    return <MultiSymbolValidationPanel report={multisymbol} />
  }
  if (!validation) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Frozen Validation</h2>
        <EmptyState text="No validation report." />
      </Card>
    )
  }
  return (
    <>
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Frozen Baseline</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="validation_only" value={formatBool(validation.validation_only)} />
          <Stat label="diagnostics_only" value={formatBool(validation.diagnostics_only)} />
          <Stat label="Config hash" value={shortHash(validation.frozen_baseline.config_sha256)} />
          <Stat label="Feature hash" value={shortHash(validation.frozen_baseline.feature_schema_sha256)} />
          <Stat label="Model hash" value={shortHash(validation.frozen_baseline.model_snapshot_sha256)} />
          <Stat label="No selection" value={formatBool(validation.frozen_baseline.frozen_policy.no_parameter_selection)} />
          <Stat label="No writeback" value={formatBool(validation.frozen_baseline.frozen_policy.no_config_writeback)} />
          <Stat label="Existing config" value={formatBool(validation.frozen_baseline.frozen_policy.existing_config_only)} />
          <Stat label="Verdict" value={validation.verdict} />
          <Stat label="Generated" value={validation.generated_at} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">OOS Holdout</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Hint" value={validation.oos_holdout.holdout_pass_hint} />
          <Stat label="Holdout ROI" value={formatPercent(validation.oos_holdout.holdout_roi)} />
          <Stat label="Delta vs flat" value={formatPercent(validation.oos_holdout.roi_delta_vs_flat)} />
          <Stat label="Cost x2" value={formatPercent(validation.oos_holdout.cost_x2_roi)} />
          <Stat label="Cost x3" value={formatPercent(validation.oos_holdout.cost_x3_roi)} />
          <Stat label="Train rows" value={formatInteger(validation.oos_holdout.train_rows)} />
          <Stat label="Holdout rows" value={formatInteger(validation.oos_holdout.holdout_rows)} />
          <Stat label="Trades" value={formatInteger(validation.oos_holdout.trades)} />
          <Stat label="Win rate" value={formatPercent(validation.oos_holdout.win_rate)} />
          <Stat label="MaxDD" value={formatPercent(validation.oos_holdout.max_drawdown)} />
        </div>
        <BlockerList blockers={validation.oos_holdout.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Split Robustness</h2>
        <SplitRobustnessTable rows={validation.split_robustness.splits} />
        <BlockerList blockers={validation.split_robustness.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Execution Delay</h2>
        <ExecutionDelayTable rows={validation.execution_delay.grid} />
        <BlockerList blockers={validation.execution_delay.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Temporal Integrity</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <Stat label="Status" value={validation.temporal_integrity.status} />
          <Stat label="Warnings" value={formatInteger(validation.temporal_integrity.warnings?.length ?? 0)} />
          <Stat label="Unknown" value={formatInteger(validation.temporal_integrity.unknown_items?.length ?? 0)} />
          <Stat label="Large gaps" value={formatInteger(validation.temporal_integrity.missing_timestamp_gaps_summary?.large_gaps ?? 0)} />
        </div>
        <TemporalIntegrityTable rows={validation.temporal_integrity.checked_items} />
        <BlockerList blockers={validation.temporal_integrity.blockers_to_add ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Threshold Perturbation</h2>
        <div className="mt-4 text-sm text-slate-500">{validation.threshold_perturbation.note}</div>
        <ThresholdPerturbationTable rows={validation.threshold_perturbation.grid} />
        <BlockerList blockers={validation.threshold_perturbation.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Joint Stress</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Pass" value={formatInteger(validation.joint_stress.summary.pass_count)} />
          <Stat label="Fail" value={formatInteger(validation.joint_stress.summary.fail_count)} />
          <Stat label="Worst ROI" value={formatPercent(validation.joint_stress.summary.worst_case_roi)} />
          <Stat label="Worst MAR" value={formatNumber(validation.joint_stress.summary.worst_case_mar)} />
          <Stat label="Boundary" value={validation.joint_stress.summary.breakeven_boundary_hint} />
        </div>
        <JointStressTable rows={validation.joint_stress.grid} />
        <BlockerList blockers={validation.joint_stress.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Risk Filter Dependency Audit</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Status" value={validation.risk_filter_audit.status} />
          <Stat label="Dependency" value={validation.risk_filter_audit.assessment?.dependency_level ?? 'unknown'} />
          <Stat label="Rule dominance" value={formatBool(validation.risk_filter_audit.assessment?.possible_rule_dominance)} />
          <Stat label="Possible overfit" value={formatBool(validation.risk_filter_audit.assessment?.possible_overfit)} />
          <Stat label="Missing rate" value={formatPercent(validation.risk_filter_audit.missing_rate)} />
          <Stat label="Risk-only ROI" value={formatOptionalPercent(validation.risk_filter_audit.baselines?.risk_filter_only_roi)} />
          <Stat label="No-risk ROI" value={formatOptionalPercent(validation.risk_filter_audit.baselines?.no_risk_filter_roi)} />
          <Stat label="Shuffled ROI" value={formatOptionalPercent(validation.risk_filter_audit.baselines?.shuffled_risk_filter_roi)} />
          <Stat label="Features" value={formatInteger(validation.risk_filter_audit.risk_filter_features.length)} />
          <Stat label="Reason" value={validation.risk_filter_audit.unknown_reason ?? 'N/A'} />
        </div>
        <RiskFilterBucketTable rows={validation.risk_filter_audit.future_return_buckets ?? []} />
        <BlockerList blockers={validation.risk_filter_audit.blockers ?? []} />
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Validation Blockers</h2>
        <BlockerList blockers={validation.validation_blockers} />
      </Card>
    </>
  )
}

function ValidationComparePanel({ compare }: { compare?: ShortTCNValidationCompareReport }) {
  if (!compare) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Validation Compare</h2>
        <EmptyState text="No validation compare report." />
      </Card>
    )
  }
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">Validation Compare</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-5">
        <Stat label="Verdict" value={compare.verdict} />
        <Stat label="validation_only" value={formatBool(compare.validation_only)} />
        <Stat label="diagnostics_only" value={formatBool(compare.diagnostics_only)} />
        <Stat label="Primary subject" value={compare.research_conclusion.primary_research_subject} />
        <Stat label="1h role" value={compare.research_conclusion.one_hour_role} />
        <Stat label="Recommendation" value={compare.research_conclusion.production_recommendation} />
        <Stat label="Missing files" value={formatInteger(compare.missing_artifacts?.length ?? 0)} />
        <Stat label="production_enabled" value={formatBool(compare.production_enabled)} />
        <Stat label="promote_allowed" value={formatBool(compare.promote_allowed)} />
        <Stat label="shadow_only" value={formatBool(compare.shadow_only)} />
      </div>
      <KeyValueTable rows={compare.comparison} />
      <BlockerList blockers={compare.promotion_blockers} />
    </Card>
  )
}

function MultiSymbolValidationPanel({ report }: { report?: ShortTCNMultiSymbolValidationReport }) {
  if (!report) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Multi-Symbol Shadow Validation</h2>
        <EmptyState text="No multi-symbol validation report." />
      </Card>
    )
  }
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">Multi-Symbol Shadow Validation</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-5">
        <Stat label="Status" value={report.status} />
        <Stat label="Interval" value={report.interval} />
        <Stat label="Available" value={formatInteger(report.available_symbols.length)} />
        <Stat label="Missing" value={formatInteger(report.missing_symbols.length)} />
        <Stat label="Mean ROI" value={formatPercent(report.aggregate.mean_roi)} />
        <Stat label="Median ROI" value={formatPercent(report.aggregate.median_roi)} />
        <Stat label="Best" value={report.aggregate.best_symbol || 'N/A'} />
        <Stat label="Worst" value={report.aggregate.worst_symbol || 'N/A'} />
        <Stat label="validation_only" value={formatBool(report.validation_only)} />
        <Stat label="Verdict" value={report.verdict} />
      </div>
      <MultiSymbolTable report={report} />
      <BlockerList blockers={report.blockers} />
      {report.missing_symbols.length ? <PathList values={report.missing_symbols} /> : null}
    </Card>
  )
}

function GoNoGoPanel({ compare, decomposition, report, view }: { compare?: ShortTCNResearchGoNoGoCompareReport; decomposition?: ShortTCNAlphaDecompositionReport; report?: ShortTCNResearchGoNoGoReport; view: ResearchView }) {
  if (view === 'compare') {
    return <GoNoGoComparePanel compare={compare} />
  }
  if (!report && !decomposition) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Go/No-Go Research Roadmap</h2>
        <EmptyState text="No go/no-go report." />
      </Card>
    )
  }
  const scenarios = decomposition ? [
    decomposition.full_current,
    decomposition.risk_filter_only_comparable,
    decomposition.score_only_no_risk_filter,
    decomposition.random_score,
    decomposition.shuffled_score,
  ] : []
  return (
    <>
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Go/No-Go Research Roadmap</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Recommendation" value={report?.research_recommendation ?? 'N/A'} />
          <Stat label="Verdict" value={report?.verdict ?? decomposition?.verdict ?? 'research'} />
          <Stat label="Independent alpha" value={report?.independent_shorttcn_alpha ?? decomposition?.independent_shorttcn_alpha ?? 'unknown'} />
          <Stat label="Risk dominance" value={report?.risk_filter_dominance ?? decomposition?.risk_filter_dominance ?? 'unknown'} />
          <Stat label="Score edge" value={report?.score_marginal_edge ?? 'unknown'} />
          <Stat label="Score specificity" value={report?.score_specificity ?? decomposition?.score_specificity ?? 'unknown'} />
          <Stat label="OOS status" value={report?.oos_status ?? 'unknown'} />
          <Stat label="Baseline semantics" value={report?.baseline_semantics_status ?? decomposition?.baseline_semantics_audit.status ?? 'unknown'} />
          <Stat label="decomposition_only" value={formatBool(report?.decomposition_only ?? decomposition?.decomposition_only)} />
          <Stat label="go_no_go_only" value={formatBool(report?.go_no_go_only ?? false)} />
          <Stat label="production_enabled" value={formatBool(report?.production_enabled ?? decomposition?.production_enabled)} />
          <Stat label="promote_allowed" value={formatBool(report?.promote_allowed ?? decomposition?.promote_allowed)} />
          <Stat label="shadow_only" value={formatBool(report?.shadow_only ?? decomposition?.shadow_only)} />
          <Stat label="is_deep_model" value={formatBool(report?.is_deep_model ?? decomposition?.is_deep_model)} />
          <Stat label="Generated" value={report?.generated_at ?? decomposition?.generated_at ?? 'N/A'} />
        </div>
      </Card>

      {report ? (
        <Card className="p-6">
          <h2 className="text-lg font-semibold text-slate-100">Decision Inputs</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-5">
            <Stat label="Full ROI" value={formatPercent(report.decision_inputs.full_current_roi)} />
            <Stat label="Risk-only ROI" value={formatPercent(report.decision_inputs.risk_filter_only_roi)} />
            <Stat label="Score-only ROI" value={formatPercent(report.decision_inputs.score_only_roi)} />
            <Stat label="Random ROI" value={formatPercent(report.decision_inputs.random_score_roi)} />
            <Stat label="Shuffled ROI" value={formatPercent(report.decision_inputs.shuffled_score_roi)} />
            <Stat label="Full - risk" value={formatPercent(report.decision_inputs.full_minus_risk_filter_only_roi)} />
            <Stat label="Full - random" value={formatPercent(report.decision_inputs.full_minus_random_score_roi)} />
            <Stat label="Score lift" value={formatPercent(report.decision_inputs.score_incremental_lift_roi)} />
            <Stat label="Conditional edge" value={report.decision_inputs.conditional_score_edge} />
            <Stat label="OOS ROI" value={formatPercent(report.decision_inputs.oos_holdout_roi)} />
          </div>
          <GoConditionTable rows={report.go_conditions} />
          <BlockerList blockers={report.no_go_reasons} />
        </Card>
      ) : null}

      {decomposition ? (
        <Card className="p-6">
          <h2 className="text-lg font-semibold text-slate-100">Alpha Decomposition MVD</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-5">
            <Stat label="Semantics" value={decomposition.baseline_semantics_audit.status} />
            <Stat label="Conditional edge" value={decomposition.conditional_score_calibration.status} />
            <Stat label="Top vs middle" value={formatPercent(decomposition.conditional_score_calibration.top_bucket_edge_vs_middle)} />
            <Stat label="Sample count" value={formatInteger(decomposition.conditional_score_calibration.sample_count)} />
            <Stat label="Score lift" value={formatPercent(decomposition.score_incremental_lift_roi)} />
          </div>
          <DecompositionScenarioTable rows={scenarios} />
          <BlockerList blockers={decomposition.decomposition_blockers} />
        </Card>
      ) : null}
    </>
  )
}

function GoNoGoComparePanel({ compare }: { compare?: ShortTCNResearchGoNoGoCompareReport }) {
  if (!compare) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Go/No-Go Research Roadmap</h2>
        <EmptyState text="No go/no-go compare report." />
      </Card>
    )
  }
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">Go/No-Go Research Roadmap</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-5">
        <Stat label="Overall" value={compare.overall_research_recommendation} />
        <Stat label="1h" value={compare.interval_recommendations['1h'] ?? 'unknown'} />
        <Stat label="4h" value={compare.interval_recommendations['4h'] ?? 'unknown'} />
        <Stat label="1h role" value={compare.decision_summary.one_hour_role} />
        <Stat label="4h role" value={compare.decision_summary.four_hour_role} />
        <Stat label="Independent alpha" value={compare.decision_summary.independent_shorttcn_alpha} />
        <Stat label="Risk dominance" value={compare.decision_summary.risk_filter_dominance} />
        <Stat label="Recommendation" value={compare.decision_summary.production_recommendation} />
        <Stat label="Missing files" value={formatInteger(compare.missing_artifacts?.length ?? 0)} />
        <Stat label="go_no_go_only" value={formatBool(compare.go_no_go_only)} />
        <Stat label="production_enabled" value={formatBool(compare.production_enabled)} />
        <Stat label="promote_allowed" value={formatBool(compare.promote_allowed)} />
        <Stat label="shadow_only" value={formatBool(compare.shadow_only)} />
        <Stat label="is_deep_model" value={formatBool(compare.is_deep_model)} />
        <Stat label="Verdict" value={compare.verdict} />
      </div>
      <PathList values={compare.stop_or_continue_reason} />
      <BlockerList blockers={compare.promotion_blockers} />
    </Card>
  )
}

function ManifestPanel({ compare, manifest, paths, showManifest }: { compare?: ShortTCNCompareReport; manifest?: ShortTCNArtifactManifest; paths: Record<string, string>; showManifest: boolean }) {
  const compareManifests = Object.entries(compare?.artifact_manifests ?? {})
  return (
    <Card className="p-6">
      <h2 className="text-lg font-semibold text-slate-100">Manifest / Artifacts</h2>
      {manifest ? (
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Module" value={manifest.module} />
          <Stat label="Interval" value={manifest.interval} />
          <Stat label="Generated" value={manifest.generated_at} />
          <Stat label="Config hash" value={shortHash(manifest.config_snapshot_sha256)} />
          <Stat label="Model hash" value={shortHash(manifest.model_snapshot_sha256)} />
          <Stat label="production_enabled" value={formatBool(manifest.production_enabled)} />
          <Stat label="promote_allowed" value={formatBool(manifest.promote_allowed)} />
          <Stat label="shadow_only" value={formatBool(manifest.shadow_only)} />
          <Stat label="is_deep_model" value={formatBool(manifest.is_deep_model)} />
          <Stat label="Data range" value={`${manifest.data_range.start || 'N/A'} / ${manifest.data_range.end || 'N/A'}`} />
        </div>
      ) : null}
      {compareManifests.length ? (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {compareManifests.map(([interval, item]) => (
            <div key={interval} className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
              <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{interval} manifest</div>
              <div className="mt-2 font-mono text-sm text-slate-100">{shortHash(item.model_snapshot_sha256)}</div>
              <div className="mt-1 text-xs text-slate-500">{item.generated_at}</div>
            </div>
          ))}
        </div>
      ) : null}
      {showManifest && manifest?.artifacts?.length ? <ManifestTable manifest={manifest} /> : null}
      <PathTable rows={paths} />
    </Card>
  )
}

function CompareTable({ metrics }: { metrics: Record<string, ShortTCNIntervalMetrics> }) {
  const entries = Object.entries(metrics)
  if (!entries.length) {
    return <EmptyState text="No compare metrics." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Interval</th>
            <th className="px-4 py-3 text-right">Replay ROI</th>
            <th className="px-4 py-3 text-right">MaxDD</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-right">Trades</th>
            <th className="px-4 py-3 text-right">WFO folds</th>
            <th className="px-4 py-3 text-right">Mean delta</th>
            <th className="px-4 py-3 text-right">Positive folds</th>
            <th className="px-4 py-3 text-right">Buy hold</th>
            <th className="px-4 py-3 text-right">Best rule</th>
            <th className="px-4 py-3 text-right">Random</th>
            <th className="px-4 py-3 text-right">Shuffled</th>
            <th className="px-4 py-3 text-right">Cost x2</th>
            <th className="px-4 py-3 text-right">Cost x3</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {entries.map(([interval, item]) => (
            <tr key={interval}>
              <td className="px-4 py-3 font-mono text-slate-300">{interval}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.replay_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.max_drawdown) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatNumber(item.mar) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatInteger(item.trades) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatInteger(item.wfo_folds) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.wfo_mean_roi_delta_vs_flat) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatInteger(item.wfo_positive_roi_delta_folds) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.buy_and_hold_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.best_simple_rule_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.random_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.shuffled_mean_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.cost_x2_roi) : 'missing'}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{item.available ? formatPercent(item.cost_x3_roi) : 'missing'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function WFOFoldDetailTable({ folds }: { folds: ShortTCNWFOFoldDetail[] }) {
  if (!folds.length) {
    return <EmptyState text="No WFO fold diagnostics." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Fold</th>
            <th className="px-4 py-3 text-left">Test</th>
            <th className="px-4 py-3 text-right">ROI</th>
            <th className="px-4 py-3 text-right">Delta</th>
            <th className="px-4 py-3 text-right">MaxDD</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-right">Trades</th>
            <th className="px-4 py-3 text-right">x2</th>
            <th className="px-4 py-3 text-right">x3</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {folds.map((fold) => (
            <tr key={fold.fold_id}>
              <td className="px-4 py-3 font-mono text-slate-300">{fold.fold_index}</td>
              <td className="px-4 py-3 font-mono text-slate-400">{fold.test_start}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.roi_delta_vs_flat)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.max_drawdown)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(fold.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(fold.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.cost_x2_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.cost_x3_roi)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PeriodTable({ rows, title }: { rows: ShortTCNPeriodAttribution[]; title: string }) {
  if (!rows.length) {
    return <EmptyState text={`No ${title.toLowerCase()} rows.`} />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <div className="border-b border-white/6 px-4 py-3 text-xs uppercase tracking-[0.16em] text-slate-500">{title}</div>
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={`${title}-${row.period}`}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.period}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.max_drawdown)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ScoreBucketTable({ rows }: { rows: ShortTCNScoreBucketDiagnostic[] }) {
  if (!rows.length) {
    return <EmptyState text="No score buckets." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Bucket</th>
            <th className="px-4 py-3 text-right">Count</th>
            <th className="px-4 py-3 text-right">Mean fwd</th>
            <th className="px-4 py-3 text-right">Median fwd</th>
            <th className="px-4 py-3 text-right">Hit rate</th>
            <th className="px-4 py-3 text-right">Trades</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.bucket}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.bucket}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.count)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.mean_forward_return)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.median_forward_return)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.hit_rate)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function RegimeTable({ rows, title }: { rows: ShortTCNRegimeMetric[]; title: string }) {
  if (!rows.length) {
    return <EmptyState text={`No ${title.toLowerCase()} regimes.`} />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <div className="border-b border-white/6 px-4 py-3 text-xs uppercase tracking-[0.16em] text-slate-500">{title}</div>
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={`${title}-${row.regime}`}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.regime}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.rows)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function FeatureDiagnosticTable({ rows, mode }: { rows: ShortTCNFeatureDiagnostic[]; mode: string }) {
  if (!rows.length) {
    return <EmptyState text={`No ${mode} rows.`} />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <div className="border-b border-white/6 px-4 py-3 text-xs uppercase tracking-[0.16em] text-slate-500">{mode}</div>
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={`${mode}-${row.feature_group}`}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.feature_group}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatOptionalPercent(row.replay_roi ?? row.permuted_replay_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatOptionalPercent(row.delta_vs_full_model ?? row.degradation_vs_full_model)}</td>
              <td className="px-4 py-3 font-mono text-slate-400">{row.interpretation}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ThresholdTable({ rows }: { rows: ShortTCNThresholdGridPoint[] }) {
  if (!rows.length) {
    return <EmptyState text="No threshold grid." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={`${row.threshold}-${row.cooldown_bars}`}>
              <td className="px-4 py-3 font-mono text-slate-300">{formatNumber(row.threshold, 2)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.cooldown_bars)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.replay_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CostSensitivityTable({ rows }: { rows: Array<{ cost_multiplier: number; roi: number; max_drawdown: number; mar: number; trades: number }> }) {
  if (!rows.length) {
    return <EmptyState text="No cost sensitivity rows." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.cost_multiplier}>
              <td className="px-4 py-3 font-mono text-slate-300">x{formatNumber(row.cost_multiplier, 1)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.max_drawdown)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SplitRobustnessTable({ rows }: { rows: ShortTCNSplitValidationSummary[] }) {
  if (!rows.length) {
    return <EmptyState text="No split robustness rows." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Split</th>
            <th className="px-4 py-3 text-right">Folds</th>
            <th className="px-4 py-3 text-right">Positive</th>
            <th className="px-4 py-3 text-right">Mean delta</th>
            <th className="px-4 py-3 text-right">Worst</th>
            <th className="px-4 py-3 text-right">x2 mean</th>
            <th className="px-4 py-3 text-left">Assessment</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.split_name}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.split_name}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.fold_count)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.positive_folds)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.mean_roi_delta_vs_flat)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.worst_fold_delta)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x2_mean_roi)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{row.assessment}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ExecutionDelayTable({ rows }: { rows: Array<ShortTCNExecutionDelayPoint> }) {
  if (!rows.length) {
    return <EmptyState text="No execution delay rows." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.delay_bars}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.delay_bars} bars</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.replay_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.roi_delta_vs_delay0)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{row.assessment}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function TemporalIntegrityTable({ rows }: { rows: Array<{ name: string; status: string; reason?: string }> }) {
  if (!rows.length) {
    return <EmptyState text="No temporal integrity checks." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.name}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.name}</td>
              <td className="px-4 py-3 font-mono text-slate-200">{row.status}</td>
              <td className="px-4 py-3 text-slate-400">{row.reason ?? ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ThresholdPerturbationTable({ rows }: { rows: ShortTCNThresholdPerturbationPoint[] }) {
  if (!rows.length) {
    return <EmptyState text="No threshold perturbation rows." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.perturbation}>
              <td className="px-4 py-3 font-mono text-slate-300">{formatPercent(row.perturbation)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.threshold, 3)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.replay_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{row.assessment}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function JointStressTable({ rows }: { rows: ShortTCNJointStressPoint[] }) {
  if (!rows.length) {
    return <EmptyState text="No joint stress rows." />
  }
  return (
    <div className="mt-4 max-h-96 overflow-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-right">Cost</th>
            <th className="px-4 py-3 text-right">Slippage</th>
            <th className="px-4 py-3 text-right">Delay</th>
            <th className="px-4 py-3 text-right">ROI</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-left">Assessment</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={`${row.cost_multiplier}-${row.slippage_multiplier}-${row.execution_delay_bars}`}>
              <td className="px-4 py-3 text-right font-mono text-slate-200">x{formatNumber(row.cost_multiplier, 1)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">x{formatNumber(row.slippage_multiplier, 1)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.execution_delay_bars)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.mar)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{row.assessment}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function RiskFilterBucketTable({ rows }: { rows: NonNullable<ShortTCNValidationReport['risk_filter_audit']['future_return_buckets']> }) {
  if (!rows.length) {
    return <EmptyState text="No risk filter buckets." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.bucket}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.bucket}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.count)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.mean_forward_return)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.hit_rate)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function MultiSymbolTable({ report }: { report: ShortTCNMultiSymbolValidationReport }) {
  if (!report.per_symbol_metrics.length) {
    return <EmptyState text="No multi-symbol rows." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Symbol</th>
            <th className="px-4 py-3 text-right">Rows</th>
            <th className="px-4 py-3 text-right">ROI</th>
            <th className="px-4 py-3 text-right">MaxDD</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-right">x2</th>
            <th className="px-4 py-3 text-right">x3</th>
            <th className="px-4 py-3 text-left">Score</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {report.per_symbol_metrics.map((row) => (
            <tr key={row.symbol}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.symbol}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.rows)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.replay_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.max_drawdown)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x2_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{row.score_monotonicity}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function DecompositionScenarioTable({ rows }: { rows: ShortTCNDecompositionScenario[] }) {
  if (!rows.length) {
    return <EmptyState text="No decomposition scenarios." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Scenario</th>
            <th className="px-4 py-3 text-right">ROI</th>
            <th className="px-4 py-3 text-right">MaxDD</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-right">Trades</th>
            <th className="px-4 py-3 text-right">x2</th>
            <th className="px-4 py-3 text-right">x3</th>
            <th className="px-4 py-3 text-left">Comparable</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.name}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.name}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.metrics.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.metrics.maxdd)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(row.metrics.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(row.metrics.trades)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x2_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(row.cost_x3_roi)}</td>
              <td className="px-4 py-3 font-mono text-slate-300">{formatBool(row.comparable)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function GoConditionTable({ rows }: { rows: ShortTCNResearchGoNoGoReport['go_conditions'] }) {
  if (!rows.length) {
    return <EmptyState text="No go/no-go conditions." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Condition</th>
            <th className="px-4 py-3 text-left">Status</th>
            <th className="px-4 py-3 text-left">Reason</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {rows.map((row) => (
            <tr key={row.condition}>
              <td className="px-4 py-3 font-mono text-slate-300">{row.condition}</td>
              <td className="px-4 py-3 font-mono text-slate-200">{row.status}</td>
              <td className="px-4 py-3 font-mono text-slate-400">{row.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function KeyValueTable({ rows }: { rows: Record<string, string> }) {
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {Object.entries(rows).map(([key, value]) => (
            <tr key={key}>
              <td className="px-4 py-3 font-mono text-slate-400">{key}</td>
              <td className="px-4 py-3 font-mono text-slate-200">{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Field({ label, value, onChange, type = 'text' }: { label: string; value: string; onChange: (value: string) => void; type?: string }) {
  return (
    <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <input className="mt-3 w-full bg-transparent text-sm text-slate-100 outline-none" onChange={(event) => onChange(event.target.value)} type={type} value={value} />
    </label>
  )
}

function SelectField({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: string[] }) {
  return (
    <label className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <select className="mt-3 w-full bg-transparent text-sm text-slate-100 outline-none" onChange={(event) => onChange(event.target.value)} value={value}>
        {options.map((option) => (
          <option key={option} className="bg-slate-950" value={option}>{option}</option>
        ))}
      </select>
    </label>
  )
}

function Badge({ label }: { label: string }) {
  return <div className="rounded-lg border border-[#2dd4bf]/20 bg-[#2dd4bf]/10 px-4 py-3 text-sm font-semibold text-[#99f6e4]">{label}</div>
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-2 break-words font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function EmptyState({ text }: { text: string }) {
  return <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">{text}</div>
}

function BlockerList({ blockers }: { blockers: string[] }) {
  if (!blockers.length) {
    return <EmptyState text="No blockers reported." />
  }
  return (
    <div className="mt-4 grid gap-2 md:grid-cols-2">
      {blockers.map((blocker) => (
        <div key={blocker} className="rounded-lg border border-amber-300/20 bg-amber-300/10 px-4 py-3 font-mono text-sm text-amber-100">
          {blocker}
        </div>
      ))}
    </div>
  )
}

function MetricGrid({ metrics }: { metrics: ShortTCNMetricView }) {
  return (
    <div className="mt-4 grid gap-4 md:grid-cols-5">
      <Stat label="ROI" value={formatPercent(metrics.roi)} />
      <Stat label="MaxDD" value={formatPercent(metrics.maxdd)} />
      <Stat label="MAR" value={formatNumber(metrics.mar)} />
      <Stat label="Sharpe" value={formatNumber(metrics.sharpe)} />
      <Stat label="Sortino" value={formatNumber(metrics.sortino)} />
      <Stat label="PF" value={formatNumber(metrics.profit_factor)} />
      <Stat label="Trades" value={formatInteger(metrics.trades)} />
      <Stat label="Turnover" value={formatNumber(metrics.turnover)} />
      <Stat label="Fee" value={formatPercent(metrics.fee_impact)} />
      <Stat label="Slippage" value={formatPercent(metrics.slippage_impact)} />
    </div>
  )
}

function MetricsTable({ rows }: { rows: Record<string, ShortTCNMetricView> }) {
  const entries = Object.entries(rows)
  if (!entries.length) {
    return <EmptyState text="No report." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Run</th>
            <th className="px-4 py-3 text-right">ROI</th>
            <th className="px-4 py-3 text-right">MaxDD</th>
            <th className="px-4 py-3 text-right">MAR</th>
            <th className="px-4 py-3 text-right">Sharpe</th>
            <th className="px-4 py-3 text-right">Trades</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {entries.map(([name, metrics]) => (
            <tr key={name}>
              <td className="px-4 py-3 font-mono text-slate-300">{name}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(metrics.roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(metrics.maxdd)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(metrics.mar)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatNumber(metrics.sharpe)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatInteger(metrics.trades)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function WFOTable({ folds }: { folds: NonNullable<ShortTCNModelLabStatus['wfo_report']>['folds'] }) {
  if (!folds.length) {
    return <EmptyState text="No WFO folds." />
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Fold</th>
            <th className="px-4 py-3 text-left">Test</th>
            <th className="px-4 py-3 text-right">ShortTCN</th>
            <th className="px-4 py-3 text-right">Buy hold</th>
            <th className="px-4 py-3 text-right">Best rule</th>
            <th className="px-4 py-3 text-right">Controls</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {folds.map((fold) => (
            <tr key={fold.fold_id}>
              <td className="px-4 py-3 font-mono text-slate-300">{fold.fold_id}</td>
              <td className="px-4 py-3 font-mono text-slate-400">{formatDateTime(fold.test_start)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.short_tcn_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.buy_hold_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatPercent(fold.best_simple_rule_roi)}</td>
              <td className="px-4 py-3 text-right font-mono text-slate-200">{formatBool(fold.beats_random && fold.beats_shuffled && fold.beats_lagged && fold.beats_neutral)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function ManifestTable({ manifest }: { manifest: ShortTCNArtifactManifest }) {
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <thead className="bg-white/[0.03] text-xs uppercase tracking-[0.16em] text-slate-500">
          <tr>
            <th className="px-4 py-3 text-left">Artifact</th>
            <th className="px-4 py-3 text-left">Path</th>
            <th className="px-4 py-3 text-left">SHA256</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/6">
          {manifest.artifacts.map((item) => (
            <tr key={item.name}>
              <td className="px-4 py-3 font-mono text-slate-300">{item.name}</td>
              <td className="px-4 py-3 font-mono text-slate-400">{item.path}</td>
              <td className="px-4 py-3 font-mono text-slate-200">{item.sha256}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PathTable({ rows }: { rows: Record<string, string> }) {
  if (!Object.keys(rows).length) {
    return null
  }
  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-white/6">
      <table className="min-w-full divide-y divide-white/6 text-sm">
        <tbody className="divide-y divide-white/6">
          {Object.entries(rows).map(([key, value]) => (
            <tr key={key}>
              <td className="px-4 py-3 font-mono text-slate-400">{key}</td>
              <td className="px-4 py-3 font-mono text-slate-200">{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PathList({ values }: { values: string[] }) {
  return (
    <div className="mt-4 space-y-2">
      {values.map((value) => (
        <div key={value} className="rounded-lg border border-white/6 bg-white/[0.02] px-4 py-3 font-mono text-sm text-slate-300">
          {value}
        </div>
      ))}
    </div>
  )
}

function statusFlags(status: ShortTCNModelLabStatus | null) {
  return {
    productionEnabled: status?.production_enabled ?? status?.verdict?.production_enabled ?? status?.compare_report?.production_enabled ?? false,
    promoteAllowed: status?.promote_allowed ?? status?.verdict?.promote_allowed ?? status?.compare_report?.promote_allowed ?? false,
    shadowOnly: status?.shadow_only ?? status?.verdict?.shadow_only ?? status?.compare_report?.shadow_only ?? true,
    isDeepModel: status?.is_deep_model ?? status?.metadata?.is_deep_model ?? status?.compare_report?.is_deep_model ?? false,
  }
}

function shortHash(value?: string) {
  return value ? value.slice(0, 12) : 'N/A'
}

function formatNumber(value?: number | null, digits = 3) {
  return typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits) : 'N/A'
}

function formatOptionalPercent(value?: number | null) {
  return typeof value === 'number' && Number.isFinite(value) ? formatPercent(value) : 'N/A'
}

function formatInteger(value?: number | null) {
  return typeof value === 'number' && Number.isFinite(value) ? String(Math.round(value)) : 'N/A'
}

function formatBool(value?: boolean | null) {
  return typeof value === 'boolean' ? (value ? 'true' : 'false') : 'N/A'
}
