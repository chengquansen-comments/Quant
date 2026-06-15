import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { Card } from '../../shared/ui/Card'
import {
  getPriceCycleMLModelLabStatus,
  trainPriceCycleMLModel,
  type PriceCycleMLActionPolicyRun,
  type PriceCycleMLConfidenceBin,
  type PriceCycleMLControlComparison,
  type PriceCycleMLExposureMatchedControls,
  type PriceCycleMLLabelPurgeFold,
  type PriceCycleMLModelWeightAblationRun,
  type PriceCycleMLModelSummary,
  type PriceCycleMLMultiSeedShuffledTest,
  type PriceCycleMLPnLDeltaPoint,
  type PriceCycleMLPositionDeltaPoint,
  type PriceCycleMLReplayReport,
  type PriceCycleMLResearchMatrixReport,
  type PriceCycleMLResidualOverrideRun,
  type PriceCycleMLRuleAlphaRun,
  type PriceCycleMLWalkForwardFold,
  type PriceCycleMLWFOCandidate,
  type PriceCycleMLWFODecisionAttribution,
  type PriceCycleMLScoreLayer,
} from '../../shared/services/pricecyclemlModelLab'

const PRICECYCLEML_STRATEGY_ID = 'pricecycleml-btc-spot'

export function PriceCycleMLModelLabPanel({ enabled }: { enabled: boolean }) {
  const queryClient = useQueryClient()
  const [symbol, setSymbol] = useState('BTCUSDT')
  const [interval, setInterval] = useState('1d')
  const [minRows, setMinRows] = useState(800)
  const [epochs, setEpochs] = useState(320)
  const [labelMode, setLabelMode] = useState('teacher_blend')

  const statusQuery = useQuery({
    queryKey: ['pricecycleml-model-lab'],
    queryFn: getPriceCycleMLModelLabStatus,
    enabled,
    refetchOnMount: 'always',
  })

  const trainMutation = useMutation({
    mutationFn: trainPriceCycleMLModel,
    onSuccess: (data) => {
      queryClient.setQueryData(['pricecycleml-model-lab'], data)
    },
  })

  const status = trainMutation.data ?? statusQuery.data ?? null
  const isTraining = trainMutation.isPending

  if (!enabled) {
    return (
      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Model Lab</h2>
        <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-400">
          Select pricecycleml-btc-spot to train and export model score artifacts.
        </div>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">PriceCycleML Model Lab</h2>
            <div className="mt-1 text-sm text-slate-500">{status?.output_dir ?? 'data/local/pricecycleml'}</div>
          </div>
          <button
            className="rounded-full bg-[#2dd4bf] px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-60"
            disabled={isTraining || status?.running}
            onClick={() =>
              trainMutation.mutate({
                symbol,
                interval,
                min_rows: minRows,
                epochs,
                label_mode: labelMode,
              })
            }
            type="button"
          >
            {isTraining || status?.running ? 'Training' : 'Train model'}
          </button>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Field label="Symbol" value={symbol} onChange={setSymbol} />
          <Field label="Interval" value={interval} onChange={setInterval} />
          <Field label="Min rows" type="number" value={String(minRows)} onChange={(value) => setMinRows(Number(value))} />
          <Field label="Epochs" type="number" value={String(epochs)} onChange={(value) => setEpochs(Number(value))} />
          <SelectField label="Label" value={labelMode} onChange={setLabelMode} options={['teacher_blend', 'future_outcomes']} />
        </div>

        {trainMutation.error ? <div className="mt-4 rounded-lg border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">{String(trainMutation.error.message)}</div> : null}
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Training Status</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-5">
          <Stat label="Artifact" value={status?.available ? 'available' : statusQuery.isLoading ? 'loading' : 'missing'} />
          <Stat label="K lines" value={formatInteger(status?.kline_count)} />
          <Stat label="Rows" value={formatInteger(status?.dataset_rows)} />
          <Stat label="Train start" value={formatDate(status?.train_start_ms)} />
          <Stat label="Train end" value={formatDate(status?.train_end_ms)} />
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <ModelStat label="TCN" model={status?.models?.tcn} />
          <ModelStat label="PatchTST" model={status?.models?.patchtst} />
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Latest Scores</h2>
        {status?.latest_scores ? (
          <div className="mt-4 space-y-4">
            <div className="grid gap-4 md:grid-cols-3">
              <Stat label="Bar" value={formatDate(status.latest_scores.open_time_ms)} />
              <Stat label="Close" value={formatNumber(status.latest_scores.close, 2)} />
              <Stat label="Decision for" value={formatDate(status.latest_scores.as_of?.decision_for_open_time_ms)} />
              <Stat label="Runtime patch" value="ready" />
              <Stat label="Model type" value={status.latest_scores.model_metadata?.model_type ?? '-'} />
              <Stat label="Deep model" value={formatBool(status.latest_scores.model_metadata?.is_deep_model)} />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <ScoreCard label="TCN scores" scores={status.latest_scores.tcn_scores} />
              <ScoreCard label="PatchTST scores" scores={status.latest_scores.patchtst_scores} />
            </div>
          </div>
        ) : (
          <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">No model scores have been exported yet.</div>
        )}
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Replay Check</h2>
        {status?.replay_report ? (
          <ReplayReportView report={status.replay_report} />
        ) : (
          <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">No replay report has been exported yet.</div>
        )}
      </Card>

      <Card className="p-6">
        <h2 className="text-lg font-semibold text-slate-100">Research Matrix</h2>
        {status?.research_matrix ? (
          <ResearchMatrixView matrix={status.research_matrix} />
        ) : (
          <div className="mt-4 rounded-lg border border-white/6 bg-white/[0.02] p-4 text-sm text-slate-500">No research matrix has been exported yet.</div>
        )}
      </Card>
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
          <option key={option} className="bg-slate-950" value={option}>
            {option}
          </option>
        ))}
      </select>
    </label>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-sm text-slate-100">{value}</div>
    </div>
  )
}

function ModelStat({ label, model }: { label: string; model?: PriceCycleMLModelSummary }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-sm font-semibold text-slate-100">{label}</div>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <Stat label="MAE" value={formatNumber(model?.mean_validation_mae, 2)} />
        <Stat label="Conf" value={formatNumber(model?.confidence, 3)} />
        <Stat label="Features" value={formatInteger(model?.feature_count)} />
      </div>
      <div className="mt-3 text-xs text-slate-500">{model?.family ?? 'not trained'}</div>
    </div>
  )
}

function ScoreCard({ label, scores }: { label: string; scores: PriceCycleMLScoreLayer }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-sm font-semibold text-slate-100">{label}</div>
      <div className="mt-3 grid gap-3 sm:grid-cols-5">
        <Stat label="Buy" value={formatNumber(scores.buy_score, 2)} />
        <Stat label="Sell" value={formatNumber(scores.sell_score, 2)} />
        <Stat label="Trend" value={formatNumber(scores.trend_score, 2)} />
        <Stat label="Risk" value={formatNumber(scores.drawdown_risk_score, 2)} />
        <Stat label="Conf" value={formatNumber(scores.confidence, 3)} />
      </div>
    </div>
  )
}

function ReplayReportView({ report }: { report: PriceCycleMLReplayReport }) {
  const metadata = report.model_metadata
  const attribution = report.attribution
  const controls = report.negative_controls
  const diagnosis = report.negative_control_diagnosis
  const multiSeed = report.multi_seed_shuffled_test
  const exposureMatched = report.exposure_matched_controls
  const exposureThreshold = report.exposure_match_threshold_audit
  const walkForward = report.walk_forward
  const labelPurge = report.label_purge_audit ?? walkForward?.label_purge_audit
  const ablation = report.model_weight_ablation
  const residual = report.residual_override_experiment
  const confidence = report.confidence_bin_analysis
  const ruleAlpha = report.rule_alpha_matrix
  const actionPolicy = report.action_policy_matrix
  const promote = report.promote_review
  return (
    <div className="mt-4 space-y-4">
      <div className="grid gap-4 md:grid-cols-5">
        <Stat label="Eval start" value={formatDate(report.eval_start_ms)} />
        <Stat label="Scores" value={formatInteger(report.score_point_count)} />
        <Stat label="ROI delta" value={formatPercent(report.roi_delta)} />
        <Stat label="Alpha delta" value={formatPercent(report.alpha_roi_delta)} />
        <Stat label="Promote" value={promote?.promote_status ?? '-'} />
      </div>
      <div className="grid gap-4 md:grid-cols-5">
        <Stat label="Model type" value={metadata?.model_type ?? '-'} />
        <Stat label="Surrogate" value={metadata ? (metadata.is_deep_model ? 'no' : 'yes') : '-'} />
        <Stat label="Exec mode" value={report.execution_mode ?? '-'} />
        <Stat label="Data policy" value={report.data_policy ?? '-'} />
        <Stat label="No lookahead" value={formatBool(report.no_lookahead_passed)} />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <Stat label="Objective" value={metadata?.training_objective ?? '-'} />
        <Stat label="Feature hash" value={shortHash(metadata?.feature_schema_hash)} />
        <Stat label="Config hash" value={shortHash(metadata?.config_hash)} />
      </div>
      <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
        <div className="text-sm font-semibold text-slate-100">Single Replay Smoke Test</div>
        <div className="mt-3 grid gap-4 md:grid-cols-2">
          <ReplayMetricCard label="Rule only" metric={report.rule_only} />
          <ReplayMetricCard label="Model replay" metric={report.model_replay} />
        </div>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Stat label="DD delta" value={formatPercent(report.drawdown_delta)} />
        <Stat label="Decision delta" value={formatInteger(report.decision_delta)} />
      </div>
      {attribution ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="text-sm font-semibold text-slate-100">Replay Attribution</div>
          <div className="mt-3 grid gap-3 md:grid-cols-5">
            <Stat label="Avg pos delta" value={formatPercent(attribution.avg_position_delta)} />
            <Stat label="Max pos delta" value={formatPercent(attribution.max_position_delta)} />
            <Stat label="Up exposure" value={formatInteger(attribution.days_model_increased_exposure)} />
            <Stat label="Down exposure" value={formatInteger(attribution.days_model_reduced_exposure)} />
            <Stat label="Turnover delta" value={formatNumber(attribution.turnover_delta, 3)} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            <AttributionTable title="Top position deltas" rows={attribution.top_10_position_delta_dates ?? []} />
            <PnLTable title="Top PnL deltas" rows={attribution.top_10_pnl_delta_dates ?? []} />
          </div>
        </div>
      ) : null}
      {controls ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Negative Controls</div>
            <StatusPill value={controls.passed ? 'passed' : 'failed'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <Stat label="Shuffled ROI" value={formatPercent(controls.shuffled_score_replay.roi)} />
            <Stat label="Lagged ROI" value={formatPercent(controls.lagged_score_replay.roi)} />
            <Stat label="Neutral ROI" value={formatPercent(controls.neutral_score_replay.roi)} />
            <Stat label="Lag bars" value={formatInteger(controls.lag_bars)} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <Stat label="Sched method" value={controls.schedule_match_method ?? '-'} />
            <Stat label="Sched shuf" value={formatPercent(controls.schedule_matched_shuffled_replay?.roi)} />
            <Stat label="Sched lag" value={formatPercent(controls.schedule_matched_lagged_replay?.roi)} />
            <Stat label="Sched neutral" value={formatPercent(controls.schedule_matched_neutral_replay?.roi)} />
          </div>
          {diagnosis ? (
            <div className="mt-4 space-y-3">
              <div className="grid gap-3 md:grid-cols-3">
                <Stat label="Failed controls" value={formatList(diagnosis.failed_controls)} />
                <Stat label="Failure reason" value={formatList(diagnosis.failure_reason)} />
                <Stat label="Diagnosis" value={diagnosis.status ?? '-'} />
              </div>
              <div className="grid gap-3 md:grid-cols-3">
                <ControlComparisonCard label="Model vs shuffled" value={diagnosis.model_vs_shuffled} />
                <ControlComparisonCard label="Model vs lagged" value={diagnosis.model_vs_lagged} />
                <ControlComparisonCard label="Model vs neutral" value={diagnosis.model_vs_neutral} />
              </div>
              <div className="grid gap-3 md:grid-cols-3">
                <ControlComparisonCard label="Model vs sched shuffled" value={diagnosis.model_vs_schedule_matched_shuffled} />
                <ControlComparisonCard label="Model vs sched lagged" value={diagnosis.model_vs_schedule_matched_lagged} />
                <ControlComparisonCard label="Model vs sched neutral" value={diagnosis.model_vs_schedule_matched_neutral} />
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
      {multiSeed ? <MultiSeedShuffledCard test={multiSeed} /> : null}
      {exposureMatched ? <ExposureMatchedControlsCard controls={exposureMatched} /> : null}
      {exposureThreshold ? <ExposureThresholdCard audit={exposureThreshold} /> : null}
      {walkForward ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">WFO Evaluation</div>
            <StatusPill value={walkForward.aggregate_verdict} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-5">
            <Stat label="Folds" value={formatInteger(walkForward.folds.length)} />
            <Stat label="Mean ROI delta" value={formatPercent(walkForward.mean_roi_delta)} />
            <Stat label="Median ROI delta" value={formatPercent(walkForward.median_roi_delta)} />
            <Stat label="ROI hit ratio" value={formatPercent(walkForward.positive_roi_delta_fold_ratio)} />
            <Stat label="Worst DD delta" value={formatPercent(walkForward.worst_fold_dd_delta)} />
          </div>
          {walkForward.wfo_leaderboard ? <WFOLeaderboardTable candidates={walkForward.wfo_leaderboard.candidates ?? []} scheduleMethod={walkForward.wfo_leaderboard.control_schedule_match_method} selected={walkForward.wfo_leaderboard.selected_candidate} /> : null}
          {walkForward.decision_attribution?.length ? <WFODecisionAttributionTable rows={walkForward.decision_attribution} /> : null}
          <FoldTable folds={walkForward.folds} />
          {walkForward.fold_failure_diagnosis ? <FoldFailureTable diagnosis={walkForward.fold_failure_diagnosis} /> : null}
        </div>
      ) : null}
      {labelPurge ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Label Purge Audit</div>
            <StatusPill value={labelPurge.passed ? 'passed' : 'failed'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            <Stat label="Max horizon" value={formatInteger(labelPurge.max_label_horizon_days)} />
            <Stat label="Folds" value={formatInteger(labelPurge.folds?.length)} />
            <Stat label="Failed folds" value={formatList(labelPurge.failed_folds)} />
          </div>
          <LabelPurgeTable folds={labelPurge.folds ?? []} />
        </div>
      ) : null}
      {ablation ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Model Weight Ablation</div>
            <StatusPill value={ablation.verdict ?? '-'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            <Stat label="Best MAR" value={ablation.best_by_mar ?? '-'} />
            <Stat label="Best DD" value={ablation.best_by_drawdown ?? '-'} />
            <Stat label="Best stable" value={ablation.best_stable_run ?? '-'} />
          </div>
          <AblationTable runs={ablation.runs ?? []} />
        </div>
      ) : null}
      {residual ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Residual Override Experiment</div>
            <StatusPill value={residual.verdict ?? '-'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            <Stat label="Default" value={residual.default_run ?? '-'} />
            <Stat label="Runs" value={formatInteger(residual.runs?.length)} />
            <Stat label="WFO ROI d" value={formatPercent(residual.residual_override_mean_roi_delta)} />
            <Stat label="WFO MAR d" value={formatNumber(residual.residual_override_mean_mar_delta, 2)} />
            <Stat label="Beat rule" value={formatInteger(residual.residual_override_folds_beating_rule)} />
            <Stat label="Beat controls" value={formatInteger(residual.residual_override_folds_beating_controls)} />
            <Stat label="Worst fold" value={residual.residual_override_worst_fold ?? '-'} />
            <Stat label="Notes" value={formatList(residual.notes)} />
          </div>
          <ResidualOverrideTable runs={residual.runs ?? []} />
        </div>
      ) : null}
      {confidence ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Confidence Bin Analysis</div>
            <StatusPill value={confidence.verdict ?? '-'} />
          </div>
          <ConfidenceBinTable bins={confidence.bins ?? []} />
        </div>
      ) : null}
      {ruleAlpha ? <RuleAlphaMatrixCard matrix={ruleAlpha} /> : null}
      {actionPolicy ? <ActionPolicyMatrixCard matrix={actionPolicy} /> : null}
      {promote ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">WFO-only Promote Review</div>
            <StatusPill value={promote.promote_status} />
          </div>
          <div className="mt-3 text-sm text-slate-400">{promote.reason}</div>
          <div className="mt-3 grid gap-3 md:grid-cols-4">
            <Stat label="Negative ctl" value={formatBool(promote.negative_control_passed)} />
            <Stat label="Decision src" value={promote.source_of_decision ?? '-'} />
            <Stat label="Single ignored" value={formatBool(promote.single_replay_ignored_for_promote)} />
            <Stat label="Selected" value={promote.selected_candidate ?? '-'} />
            <Stat label="Failed gates" value={formatList(promote.failed_gates)} />
            <Stat label="Exposure ctl" value={formatBool(promote.exposure_matched_controls_passed)} />
            <Stat label="Label purge" value={formatBool(promote.label_purge_passed)} />
            <Stat label="No lookahead" value={formatBool(promote.no_lookahead_passed)} />
            <Stat label="Feature audit" value={formatBool(promote.feature_audit_passed)} />
            <Stat label="Folds" value={`${formatInteger(promote.actual_folds)} / ${formatInteger(promote.min_folds)}`} />
            <Stat label="Best weights" value={promote.best_weight_ablation_run ?? '-'} />
            <Stat label="Confidence" value={promote.confidence_bin_verdict ?? '-'} />
            <Stat label="NC reason" value={formatList(promote.negative_control_failure_reason)} />
            <Stat label="Multi seed" value={promote.multi_seed_shuffled_verdict ?? '-'} />
            <Stat label="ROI pctile" value={formatPercent(promote.model_roi_percentile_vs_shuffled)} />
            <Stat label="MAR pctile" value={formatPercent(promote.model_mar_percentile_vs_shuffled)} />
            <Stat label="Exposure th" value={formatBool(promote.exposure_match_threshold_passed)} />
            <Stat label="Fold ctl wins" value={formatInteger(promote.folds_model_beats_all_controls)} />
            <Stat label="Residual" value={promote.residual_override_verdict ?? '-'} />
            <Stat label="Cal conf" value={promote.calibrated_confidence_verdict ?? '-'} />
          </div>
        </div>
      ) : null}
    </div>
  )
}

function ResearchMatrixView({ matrix }: { matrix: PriceCycleMLResearchMatrixReport }) {
  const bestRun = matrix.runs.find((run) => run.name === matrix.summary?.best_run) ?? matrix.runs[0]
  const candidate = matrix.summary?.candidate_review
  return (
    <div className="mt-4 space-y-4">
      <div className="grid gap-4 md:grid-cols-5">
        <Stat label="Best run" value={matrix.summary?.best_run ?? '-'} />
        <Stat label="Worst run" value={matrix.summary?.worst_run ?? '-'} />
        <Stat label="Best features" value={matrix.summary?.best_feature_set ?? '-'} />
        <Stat label="Baseline" value={matrix.baseline_run ?? '-'} />
        <Stat label="Verdict" value={matrix.summary?.verdict ?? '-'} />
      </div>
      <div className="grid gap-4 md:grid-cols-5">
        <Stat label="Model type" value={matrix.model_metadata?.model_type ?? '-'} />
        <Stat label="Surrogate" value={matrix.model_metadata ? (matrix.model_metadata.is_deep_model ? 'no' : 'yes') : '-'} />
        <Stat label="Exec mode" value={matrix.execution_mode ?? '-'} />
        <Stat label="Data policy" value={matrix.data_policy ?? '-'} />
        <Stat label="Runs" value={formatInteger(matrix.runs.length)} />
      </div>
      {candidate ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Candidate Branch</div>
            <StatusPill value={candidate.candidate_status ?? '-'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-5">
            <Stat label="Candidate" value={candidate.candidate_run ?? '-'} />
            <Stat label="Label" value={candidate.label_mode ?? '-'} />
            <Stat label="Features" value={candidate.feature_set ?? '-'} />
            <Stat label="WFO ROI d" value={formatPercent(candidate.wfo_mean_roi_delta)} />
            <Stat label="WFO MAR d" value={formatNumber(candidate.wfo_mean_mar_delta, 2)} />
            <Stat label="Neg ctl" value={formatBool(candidate.negative_controls_passed)} />
            <Stat label="Score util" value={candidate.score_utility_status ?? '-'} />
            <Stat label="Score signal" value={candidate.score_utility_primary_signal ?? '-'} />
            <Stat label="Score gate" value={candidate.score_utility_gate_recommendation ?? '-'} />
            <Stat label="Primary fail" value={candidate.primary_failure ?? '-'} />
            <Stat label="Next" value={candidate.next_action ?? '-'} />
            <Stat label="Reason" value={formatList(candidate.reason)} />
            <Stat label="Guards" value={formatBool(candidate.no_lookahead_passed && candidate.feature_audit_passed)} />
          </div>
        </div>
      ) : null}
      <div className="overflow-hidden rounded-lg border border-white/6">
        {matrix.runs.map((run) => (
          <div key={run.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-12">
            <span className="font-mono text-slate-100">{run.is_candidate ? `${run.name} / candidate` : run.name}</span>
            <span>{run.label_mode}</span>
            <span>{run.feature_set}</span>
            <span>{formatNumber(run.tcn_validation_mae, 2)}</span>
            <span>{formatNumber(run.patchtst_validation_mae, 2)}</span>
            <span>{formatPercent(run.roi_delta)}</span>
            <span>{formatNumber(run.mar_delta, 2)}</span>
            <span>{formatPercent(run.walk_forward?.mean_roi_delta)}</span>
            <span>{formatNumber(run.walk_forward?.mean_mar_delta, 2)}</span>
            <span>{formatBool(run.negative_controls_passed)}</span>
            <span>{formatBool(run.no_lookahead_passed && run.feature_audit_passed)}</span>
            <span>{run.verdict}</span>
          </div>
        ))}
      </div>
      {bestRun ? (
        <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="text-sm font-semibold text-slate-100">Best Run Breakdown</div>
            <StatusPill value={bestRun.verdict ?? '-'} />
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-5">
            <Stat label="Eval start" value={formatDate(bestRun.eval_start_ms)} />
            <Stat label="TCN features" value={`${formatInteger(bestRun.included_tcn_features)} / ${formatInteger(bestRun.total_tcn_features)}`} />
            <Stat label="Patch features" value={`${formatInteger(bestRun.included_patch_features)} / ${formatInteger(bestRun.total_patch_features)}`} />
            <Stat label="WFO folds" value={formatInteger(bestRun.walk_forward?.fold_count)} />
            <Stat label="Worst fold" value={bestRun.walk_forward?.worst_fold ?? '-'} />
            <Stat label="Primary fail" value={bestRun.control_attribution?.primary_failure ?? '-'} />
            <Stat label="Controls" value={`${formatInteger(bestRun.control_attribution?.controls_beaten)} / ${formatInteger(bestRun.control_attribution?.controls_total)}`} />
            <Stat label="Raw ctl" value={`${formatInteger(bestRun.control_attribution?.raw_controls_beaten)} / ${formatInteger(bestRun.control_attribution?.raw_controls_total)}`} />
            <Stat label="Sched ctl" value={`${formatInteger(bestRun.control_attribution?.schedule_controls_beaten)} / ${formatInteger(bestRun.control_attribution?.schedule_controls_total)}`} />
            <Stat label="Exposure" value={formatBool(bestRun.control_attribution?.exposure_explains_replay)} />
            <Stat label="Schedule" value={formatBool(bestRun.control_attribution?.schedule_explains_replay)} />
            <Stat label="Score util" value={bestRun.score_utility?.status ?? '-'} />
            <Stat label="Score samples" value={formatInteger(bestRun.score_utility?.sample_count)} />
            <Stat label="Edge corr 90" value={formatNumber(bestRun.score_utility?.edge_return_90_rank_corr, 3)} />
            <Stat label="Top-bottom 90" value={formatPercent(bestRun.score_utility?.top_vs_bottom_90_return_spread)} />
            <Stat label="Risk DD corr" value={formatNumber(bestRun.score_utility?.risk_drawdown_90_rank_corr, 3)} />
            <Stat label="Score gate" value={bestRun.score_utility?.gate_recommendation ?? '-'} />
          </div>
          {bestRun.control_attribution ? <ResearchControlAttributionTable attribution={bestRun.control_attribution} /> : null}
          <ResearchScoreUtilityTable utility={bestRun.score_utility} />
          <ResearchRegimeTable rows={bestRun.regime_breakdowns ?? []} />
        </div>
      ) : null}
    </div>
  )
}

function ResearchControlAttributionTable({ attribution }: { attribution: NonNullable<PriceCycleMLResearchMatrixReport['runs'][number]['control_attribution']> }) {
  const rows: Array<{ label: string; comparison?: PriceCycleMLControlComparison }> = [
    { label: 'shuffled', comparison: attribution.model_vs_shuffled },
    { label: 'lagged', comparison: attribution.model_vs_lagged },
    { label: 'neutral', comparison: attribution.model_vs_neutral },
    { label: 'sched shuffled', comparison: attribution.model_vs_schedule_matched_shuffled },
    { label: 'sched lagged', comparison: attribution.model_vs_schedule_matched_lagged },
    { label: 'sched neutral', comparison: attribution.model_vs_schedule_matched_neutral },
  ]
  const visibleRows = rows.filter((row): row is { label: string; comparison: PriceCycleMLControlComparison } => Boolean(row.comparison))
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {visibleRows.map(({ label, comparison }) => (
        <div key={label} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-6">
          <span className="font-mono text-slate-100">{label}</span>
          <span>{formatPercent(comparison.roi_delta)}</span>
          <span>{formatNumber(comparison.mar_delta, 2)}</span>
          <span>{formatPercent(comparison.max_dd_delta)}</span>
          <span>{formatPercent(comparison.avg_position_delta)}</span>
          <span>{comparison.verdict}</span>
        </div>
      ))}
    </div>
  )
}

function ResearchScoreUtilityTable({ utility }: { utility?: PriceCycleMLResearchMatrixReport['runs'][number]['score_utility'] }) {
  const bins = utility?.bins ?? []
  if (!utility || bins.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3">
      <div className="mb-2 grid gap-3 md:grid-cols-5">
        <Stat label="Mode" value={utility.validation_mode ?? '-'} />
        <Stat label="Primary" value={utility.primary_signal ?? '-'} />
        <Stat label="Edge corr 30" value={formatNumber(utility.edge_return_30_rank_corr, 3)} />
        <Stat label="Mono edge" value={formatBool(utility.monotonic_edge_bins)} />
        <Stat label="Reason" value={formatList(utility.failure_reason)} />
      </div>
      <div className="overflow-hidden rounded-lg border border-white/6">
        {bins.map((bin) => (
          <div key={bin.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
            <span className="font-mono text-slate-100">{bin.name}</span>
            <span>{formatInteger(bin.samples)}</span>
            <span>{formatNumber(bin.avg_edge, 3)}</span>
            <span>{formatNumber(bin.avg_confidence, 3)}</span>
            <span>{formatPercent(bin.avg_pred_residual)}</span>
            <span>{formatPercent(bin.avg_next_30d_return)}</span>
            <span>{formatPercent(bin.avg_next_90d_return)}</span>
            <span>{formatPercent(bin.avg_forward_dd_90d)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function ResearchRegimeTable({ rows }: { rows: NonNullable<PriceCycleMLResearchMatrixReport['runs'][number]['regime_breakdowns']> }) {
  if (rows.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {rows.slice(0, 8).map((row) => (
        <div key={`${row.year}-${row.regime_hint}`} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
          <span className="font-mono text-slate-100">{row.year}</span>
          <span>{row.regime_hint}</span>
          <span>{row.start}</span>
          <span>{formatInteger(row.sample_days)}</span>
          <span>{formatPercent(row.rule_roi)}</span>
          <span>{formatPercent(row.model_roi)}</span>
          <span>{formatPercent(row.roi_delta)}</span>
          <span>{formatPercent(row.avg_position_delta)}</span>
        </div>
      ))}
    </div>
  )
}

function MultiSeedShuffledCard({ test }: { test: PriceCycleMLMultiSeedShuffledTest }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-slate-100">Multi-seed Shuffled Significance</div>
        <StatusPill value={test.verdict ?? '-'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-5">
        <Stat label="Seeds" value={`${formatInteger(test.seed_count)} @ ${formatInteger(test.seed_start)}`} />
        <Stat label="Model ROI pctile" value={formatPercent(test.model_roi_percentile)} />
        <Stat label="Model MAR pctile" value={formatPercent(test.model_mar_percentile)} />
        <Stat label="ROI p" value={formatNumber(test.roi_p_value, 3)} />
        <Stat label="MAR p" value={formatNumber(test.mar_p_value, 3)} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <Stat label="Shuf ROI median" value={formatPercent(test.roi?.median)} />
        <Stat label="Shuf MAR median" value={formatNumber(test.mar?.median, 2)} />
        <Stat label="Shuf DD median" value={formatPercent(test.max_drawdown?.median)} />
      </div>
    </div>
  )
}

function ControlComparisonCard({ label, value }: { label: string; value?: PriceCycleMLControlComparison }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-3">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <Stat label="ROI d" value={formatPercent(value?.roi_delta)} />
        <Stat label="MAR d" value={formatNumber(value?.mar_delta, 2)} />
        <Stat label="DD d" value={formatPercent(value?.max_dd_delta)} />
        <Stat label="Pos d" value={formatPercent(value?.avg_position_delta)} />
      </div>
      <div className="mt-2 text-xs text-slate-400">{value?.verdict ?? '-'}</div>
    </div>
  )
}

function ExposureMatchedControlsCard({ controls }: { controls: PriceCycleMLExposureMatchedControls }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-slate-100">Exposure-Matched Controls</div>
        <StatusPill value={controls.passed ? 'passed' : controls.weak_alpha ? 'weak_alpha' : 'failed'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <ExposureMetricCard label="Shuffled" metric={controls.shuffled} />
        <ExposureMetricCard label="Lagged" metric={controls.lagged} />
        <ExposureMetricCard label="Neutral" metric={controls.neutral} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <Stat label="Stronger" value={formatBool(controls.stronger_evidence)} />
        <Stat label="Weak alpha" value={formatBool(controls.weak_alpha)} />
        <Stat label="Match" value={controls.match_method ?? '-'} />
        <Stat label="Reason" value={formatList(controls.failure_reason)} />
      </div>
    </div>
  )
}

function ExposureThresholdCard({ audit }: { audit: NonNullable<PriceCycleMLReplayReport['exposure_match_threshold_audit']> }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-slate-100">Exposure Match Threshold Audit</div>
        <StatusPill value={audit.verdict ?? '-'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-4">
        <Stat label="All passed" value={formatBool(audit.all_controls_threshold_passed)} />
        <Stat label="Failed" value={formatList(audit.failed_controls)} />
        <Stat label="Max pos err" value={formatPercent(audit.config?.max_avg_position_error)} />
        <Stat label="Max total err" value={formatNumber(audit.config?.max_total_match_error, 3)} />
        <Stat label="Match" value={audit.match_method ?? '-'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-3">
        <ExposureMetricCard label="Shuffled th" metric={audit.shuffled} />
        <ExposureMetricCard label="Lagged th" metric={audit.lagged} />
        <ExposureMetricCard label="Neutral th" metric={audit.neutral} />
      </div>
    </div>
  )
}

function ExposureMetricCard({ label, metric }: { label: string; metric?: PriceCycleMLExposureMatchedControls['shuffled'] }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-3">
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        <Stat label="ROI" value={formatPercent(metric?.roi)} />
        <Stat label="MAR" value={formatNumber(metric?.mar, 2)} />
        <Stat label="DD" value={formatPercent(metric?.max_drawdown)} />
        <Stat label="Err" value={formatNumber(metric?.exposure_match_error, 3)} />
        <Stat label="Th" value={formatBool(metric?.threshold_passed)} />
        <Stat label="Turn err" value={formatNumber(metric?.turnover_error, 3)} />
        <Stat label="Rebal err" value={formatNumber(metric?.rebalance_count_error, 3)} />
        <Stat label="Excluded" value={formatBool(metric?.control_excluded_from_strong_evidence)} />
        <Stat label="Method" value={metric?.match_method ?? '-'} />
      </div>
      <div className="mt-2 text-xs text-slate-400">{metric?.match_failed_reason ?? '-'}</div>
    </div>
  )
}

function WFOLeaderboardTable({ candidates, scheduleMethod, selected }: { candidates: PriceCycleMLWFOCandidate[]; scheduleMethod?: string; selected?: string }) {
  if (candidates.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">No WFO leaderboard candidates were available.</div>
  }
  return (
    <div className="mt-4">
      <div className="mb-2 grid gap-3 md:grid-cols-3">
        <Stat label="Selected" value={selected ?? '-'} />
        <Stat label="Candidates" value={formatInteger(candidates.length)} />
        <Stat label="Controls" value={scheduleMethod ?? 'walk_forward_leaderboard'} />
      </div>
      <div className="overflow-hidden rounded-lg border border-white/6">
        {candidates.map((candidate) => (
          <div key={candidate.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-9">
            <span className="font-mono text-slate-100">{candidate.name}</span>
            <span>{formatPercent(candidate.mean_roi_delta)}</span>
            <span>{formatPercent(candidate.median_roi_delta)}</span>
            <span>{formatNumber(candidate.mean_mar_delta, 2)}</span>
            <span>{formatPercent(candidate.mean_dd_delta)}</span>
            <span>{formatNumber(candidate.mean_turnover_delta, 3)}</span>
            <span>{formatInteger(candidate.folds_beating_rule)}</span>
            <span>{formatInteger(candidate.folds_beating_all_controls)}</span>
            <span>{candidate.verdict}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function WFODecisionAttributionTable({ rows }: { rows: PriceCycleMLWFODecisionAttribution[] }) {
  if (rows.length === 0) {
    return null
  }
  return (
    <div className="mt-4">
      <div className="mb-2 text-xs uppercase tracking-[0.18em] text-slate-500">WFO Decision Attribution</div>
      <div className="overflow-hidden rounded-lg border border-white/6">
        {rows.map((row) => (
          <div key={row.candidate_name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-10">
            <span className="font-mono text-slate-100">{row.candidate_name}</span>
            <span>{formatPercent(row.mean_roi_delta)}</span>
            <span>{formatNumber(row.mean_mar_delta, 2)}</span>
            <span>{formatPercent(row.mean_dd_delta)}</span>
            <span>{formatPercent(row.avg_position_delta)}</span>
            <span>{formatInteger(row.days_increased_exposure)}</span>
            <span>{formatInteger(row.days_reduced_exposure)}</span>
            <span>{formatInteger(row.missed_rally_days)}</span>
            <span>{formatInteger(row.risk_trim_days)}</span>
            <span>{row.worst_fold ?? '-'}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function FoldFailureTable({ diagnosis }: { diagnosis: NonNullable<PriceCycleMLReplayReport['walk_forward']>['fold_failure_diagnosis'] }) {
  const folds = diagnosis?.folds ?? []
  if (folds.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">No fold failure diagnosis was available.</div>
  }
  return (
    <div className="mt-4">
      <div className="grid gap-3 md:grid-cols-5">
        <Stat label="Beat rule" value={formatInteger(diagnosis?.folds_model_beats_rule)} />
        <Stat label="Beat controls" value={formatInteger(diagnosis?.folds_model_beats_all_controls)} />
        <Stat label="Residual rule" value={formatInteger(diagnosis?.folds_residual_beats_rule)} />
        <Stat label="Residual ctl" value={formatInteger(diagnosis?.folds_residual_beats_all_controls)} />
        <Stat label="Reduce DD" value={formatInteger(diagnosis?.folds_model_reduces_dd)} />
        <Stat label="Worst" value={diagnosis?.worst_failure_fold ?? '-'} />
        <Stat label="Best" value={diagnosis?.best_success_fold ?? '-'} />
        <Stat label="Worst regime" value={diagnosis?.worst_regime ?? '-'} />
        <Stat label="Best regime" value={diagnosis?.best_regime ?? '-'} />
      </div>
      <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
        {folds.map((fold) => (
          <div key={`${fold.fold_id}-failure`} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-10">
            <span className="font-mono text-slate-100">{fold.fold_id}</span>
            <span>{fold.regime_hint ?? fold.market_regime_hint}</span>
            <span>{formatPercent(fold.trend_return)}</span>
            <span>{formatPercent(fold.realized_vol)}</span>
            <span>{formatPercent(fold.roi_delta)}</span>
            <span>{formatPercent(fold.residual_roi)}</span>
            <span>{formatNumber(fold.mar_delta, 2)}</span>
            <span>{formatPercent(fold.shuffled_roi)}</span>
            <span>{formatPercent(fold.lagged_roi)}</span>
            <span>{formatList(fold.model_failure_reason ?? fold.failure_reason)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function ResidualOverrideTable({ runs }: { runs: PriceCycleMLResidualOverrideRun[] }) {
  if (runs.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {runs.map((run) => (
        <div key={run.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
          <span className="font-mono text-slate-100">{run.name}</span>
          <span>{run.surrogate_mode}</span>
          <span>{formatPercent(run.replay_roi_delta)}</span>
          <span>{formatNumber(run.replay_mar_delta, 2)}</span>
          <span>{formatPercent(run.max_drawdown)}</span>
          <span>{formatNumber(run.turnover, 3)}</span>
          <span>{formatInteger(run.folds_beating_controls)}</span>
          <span>{run.promote_status}</span>
        </div>
      ))}
    </div>
  )
}

function ReplayMetricCard({ label, metric }: { label: string; metric: PriceCycleMLReplayReport['rule_only'] }) {
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="text-sm font-semibold text-slate-100">{label}</div>
      <div className="mt-3 grid gap-3 sm:grid-cols-4">
        <Stat label="ROI" value={formatPercent(metric.roi)} />
        <Stat label="Alpha" value={formatPercent(metric.alpha_roi)} />
        <Stat label="Max DD" value={formatPercent(metric.max_drawdown)} />
        <Stat label="Decisions" value={formatInteger(metric.decision_count)} />
        <Stat label="MAR" value={formatNumber(metric.mar, 2)} />
        <Stat label="Sharpe" value={formatNumber(metric.sharpe, 2)} />
        <Stat label="Turnover" value={formatNumber(metric.turnover, 3)} />
        <Stat label="Avg pos" value={formatPercent(metric.avg_position)} />
      </div>
    </div>
  )
}

function AttributionTable({ title, rows }: { title: string; rows: PriceCycleMLPositionDeltaPoint[] }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{title}</div>
      <div className="mt-2 overflow-hidden rounded-lg border border-white/6">
        {rows.slice(0, 5).map((row) => (
          <div key={`${row.date}-${row.position_delta}`} className="grid grid-cols-4 gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0">
            <span>{row.date}</span>
            <span>{formatPercent(row.rule_position)}</span>
            <span>{formatPercent(row.model_position)}</span>
            <span>{formatPercent(row.position_delta)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function PnLTable({ title, rows }: { title: string; rows: PriceCycleMLPnLDeltaPoint[] }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-[0.18em] text-slate-500">{title}</div>
      <div className="mt-2 overflow-hidden rounded-lg border border-white/6">
        {rows.slice(0, 5).map((row) => (
          <div key={`${row.date}-${row.pnl_delta}`} className="grid grid-cols-4 gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0">
            <span>{row.date}</span>
            <span>{formatNumber(row.rule_equity, 0)}</span>
            <span>{formatNumber(row.model_equity, 0)}</span>
            <span>{formatNumber(row.pnl_delta, 0)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function FoldTable({ folds }: { folds: PriceCycleMLWalkForwardFold[] }) {
  if (folds.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">No walk-forward fold was available for the current history length.</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {folds.map((fold) => (
        <div key={fold.fold_id} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-7">
          <span className="font-mono text-slate-100">{fold.fold_id}</span>
          <span>{fold.test_start}</span>
          <span>{formatPercent(fold.rule_roi)}</span>
          <span>{formatPercent(fold.model_roi)}</span>
          <span>{formatPercent(fold.roi_delta)}</span>
          <span>{formatPercent(fold.max_dd_delta)}</span>
          <span>{formatNumber(fold.turnover_delta, 3)}</span>
        </div>
      ))}
    </div>
  )
}

function LabelPurgeTable({ folds }: { folds: PriceCycleMLLabelPurgeFold[] }) {
  if (folds.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {folds.slice(0, 8).map((fold) => (
        <div key={fold.fold_id} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-6">
          <span className="font-mono text-slate-100">{fold.fold_id}</span>
          <span>{fold.train_effective_end}</span>
          <span>{fold.test_start}</span>
          <span>{formatInteger(fold.purged_train_tail_days)}</span>
          <span>{formatInteger(fold.train_samples_after_purge)}</span>
          <span>{formatBool(fold.label_purge_passed)}</span>
        </div>
      ))}
    </div>
  )
}

function AblationTable({ runs }: { runs: PriceCycleMLModelWeightAblationRun[] }) {
  if (runs.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {runs.map((run) => (
        <div key={run.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
          <span className="font-mono text-slate-100">{run.name}</span>
          <span>{formatPercent(run.roi)}</span>
          <span>{formatPercent(run.max_drawdown)}</span>
          <span>{formatNumber(run.mar, 2)}</span>
          <span>{formatNumber(run.turnover, 3)}</span>
          <span>{formatPercent(run.avg_position)}</span>
          <span>{`${formatNumber(run.rule_weight, 2)}/${formatNumber(run.tcn_weight, 2)}/${formatNumber(run.patch_weight, 2)}`}</span>
          <span>{run.verdict}</span>
        </div>
      ))}
    </div>
  )
}

function ConfidenceBinTable({ bins }: { bins: PriceCycleMLConfidenceBin[] }) {
  if (bins.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {bins.map((bin) => (
        <div key={bin.range} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
          <span className="font-mono text-slate-100">{bin.range}</span>
          <span>{formatInteger(bin.bin_count ?? bin.sample_count)}</span>
          <span>{formatNumber(bin.avg_calibrated_confidence ?? bin.avg_confidence, 3)}</span>
          <span>{formatPercent(bin.realized_roi_delta)}</span>
          <span>{formatPercent(bin.win_rate_vs_rule)}</span>
          <span>{formatPercent(bin.avg_next_30d_return)}</span>
          <span>{formatPercent(bin.avg_next_90d_return)}</span>
          <span>{formatPercent(bin.avg_drawdown_next_90d)}</span>
        </div>
      ))}
    </div>
  )
}

function RuleAlphaMatrixCard({ matrix }: { matrix: NonNullable<PriceCycleMLReplayReport['rule_alpha_matrix']> }) {
  const bestRun = matrix.runs?.find((run) => run.strategy_id === matrix.best_candidate) ?? matrix.runs?.find((run) => run.family !== 'baseline') ?? matrix.runs?.[0]
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-slate-100">Rule Alpha Matrix</div>
        <StatusPill value={matrix.verdict ?? '-'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-5">
        <Stat label="Baseline" value={matrix.baseline_strategy_id ?? '-'} />
        <Stat label="Best" value={matrix.best_candidate ?? '-'} />
        <Stat label="Runs" value={formatInteger(matrix.runs?.length)} />
        <Stat label="Mode" value={matrix.mode ?? '-'} />
        <Stat label="No lookahead" value={formatBool(matrix.no_lookahead_passed)} />
        <Stat label="Best WFO ROI" value={formatPercent(bestRun?.walk_forward?.mean_roi_delta)} />
        <Stat label="Best WFO MAR" value={formatNumber(bestRun?.walk_forward?.mean_mar_delta, 2)} />
        <Stat label="Win ratio" value={formatPercent(bestRun?.walk_forward?.folds_beating_baseline_ratio)} />
        <Stat label="Worst DD" value={formatPercent(bestRun?.walk_forward?.worst_fold_dd_delta)} />
        <Stat label="Failure" value={formatList(bestRun?.failure_reason)} />
      </div>
      <RuleAlphaRunTable runs={matrix.runs ?? []} />
      {bestRun ? <RuleAlphaFoldTable run={bestRun} /> : null}
    </div>
  )
}

function RuleAlphaRunTable({ runs }: { runs: PriceCycleMLRuleAlphaRun[] }) {
  if (runs.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {runs.map((run) => (
        <div key={run.strategy_id} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-10">
          <span className="font-mono text-slate-100">{run.name}</span>
          <span>{run.family}</span>
          <span>{formatPercent(run.delta_vs_baseline.roi_delta)}</span>
          <span>{formatNumber(run.delta_vs_baseline.mar_delta, 2)}</span>
          <span>{formatPercent(run.delta_vs_baseline.max_dd_delta)}</span>
          <span>{formatPercent(run.walk_forward?.mean_roi_delta)}</span>
          <span>{formatNumber(run.walk_forward?.mean_mar_delta, 2)}</span>
          <span>{formatPercent(run.walk_forward?.folds_beating_baseline_ratio)}</span>
          <span>{formatPercent(run.walk_forward?.worst_fold_dd_delta)}</span>
          <span>{run.status}</span>
        </div>
      ))}
    </div>
  )
}

function RuleAlphaFoldTable({ run }: { run: PriceCycleMLRuleAlphaRun }) {
  const folds = run.walk_forward?.folds ?? []
  if (folds.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-4">
      <div className="mb-2 text-xs uppercase tracking-[0.18em] text-slate-500">{run.name} forward folds</div>
      <div className="overflow-hidden rounded-lg border border-white/6">
        {folds.slice(0, 8).map((fold) => (
          <div key={`${run.strategy_id}-${fold.fold_id}`} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
            <span className="font-mono text-slate-100">{fold.fold_id}</span>
            <span>{fold.test_start}</span>
            <span>{formatPercent(fold.baseline_roi)}</span>
            <span>{formatPercent(fold.candidate_roi)}</span>
            <span>{formatPercent(fold.roi_delta)}</span>
            <span>{formatNumber(fold.mar_delta, 2)}</span>
            <span>{formatPercent(fold.max_dd_delta)}</span>
            <span>{formatBool(fold.beats_baseline)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function ActionPolicyMatrixCard({ matrix }: { matrix: NonNullable<PriceCycleMLReplayReport['action_policy_matrix']> }) {
  const bestRun = matrix.runs?.find((run) => run.name === matrix.best_policy) ?? matrix.runs?.[0]
  return (
    <div className="rounded-lg border border-white/6 bg-white/[0.02] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-slate-100">Action Policy Matrix</div>
        <StatusPill value={matrix.verdict ?? '-'} />
      </div>
      <div className="mt-3 grid gap-3 md:grid-cols-5">
        <Stat label="Default" value={matrix.default_policy ?? '-'} />
        <Stat label="Best" value={matrix.best_policy ?? '-'} />
        <Stat label="Runs" value={formatInteger(matrix.runs?.length)} />
        <Stat label="Best WFO ROI" value={formatPercent(bestRun?.walk_forward?.mean_roi_delta)} />
        <Stat label="Best WFO MAR" value={formatNumber(bestRun?.walk_forward?.mean_mar_delta, 2)} />
        <Stat label="Beat controls" value={formatPercent(bestRun?.walk_forward?.folds_beating_all_controls_ratio)} />
        <Stat label="Single ctl" value={`${formatInteger(bestRun?.controls_beaten)} / ${formatInteger(bestRun?.controls_total)}`} />
        <Stat label="Sample gate" value={formatBool(bestRun?.sample_gate_passed)} />
        <Stat label="Active" value={`${formatInteger(bestRun?.active_sample_count)} / ${formatPercent(bestRun?.active_coverage)}`} />
        <Stat label="Failure" value={bestRun?.primary_failure ?? '-'} />
        <Stat label="Notes" value={formatList(matrix.notes)} />
      </div>
      <ActionPolicyRunTable runs={matrix.runs ?? []} />
      {bestRun ? <ActionPolicyBinAttributionTable run={bestRun} /> : null}
    </div>
  )
}

function ActionPolicyRunTable({ runs }: { runs: PriceCycleMLActionPolicyRun[] }) {
  if (runs.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-white/6">
      {runs.map((run) => (
        <div key={run.name} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-10">
          <span className="font-mono text-slate-100">{run.name}</span>
          <span>{formatPercent(run.roi_delta)}</span>
          <span>{formatNumber(run.mar_delta, 2)}</span>
          <span>{formatInteger(run.active_sample_count)}</span>
          <span>{formatPercent(run.active_coverage)}</span>
          <span>{formatBool(run.sample_gate_passed)}</span>
          <span>{formatPercent(run.walk_forward?.mean_roi_delta)}</span>
          <span>{formatNumber(run.walk_forward?.mean_mar_delta, 2)}</span>
          <span>{`${formatInteger(run.controls_beaten)} / ${formatInteger(run.controls_total)}`}</span>
          <span>{run.status}</span>
        </div>
      ))}
    </div>
  )
}

function ActionPolicyBinAttributionTable({ run }: { run: PriceCycleMLActionPolicyRun }) {
  const bins = run.bin_attribution ?? []
  if (bins.length === 0) {
    return <div className="mt-3 rounded-lg border border-white/6 bg-white/[0.02] p-3 text-sm text-slate-500">N/A</div>
  }
  return (
    <div className="mt-4">
      <div className="mb-2 text-xs uppercase tracking-[0.18em] text-slate-500">{run.name} q-bin attribution</div>
      <div className="overflow-hidden rounded-lg border border-white/6">
        {bins.map((bin) => (
          <div key={`${run.name}-${bin.bin}`} className="grid gap-2 border-b border-white/6 px-3 py-2 text-xs text-slate-300 last:border-b-0 md:grid-cols-8">
            <span className="font-mono text-slate-100">{bin.bin}</span>
            <span>{formatInteger(bin.sample_count)}</span>
            <span>{formatNumber(bin.avg_edge, 3)}</span>
            <span>{formatNumber(bin.avg_confidence, 3)}</span>
            <span>{formatPercent(bin.avg_position_delta)}</span>
            <span>{formatPercent(bin.realized_roi_delta)}</span>
            <span>{formatPercent(bin.win_rate_vs_rule)}</span>
            <span>{formatPercent(bin.avg_next_90d_return)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function StatusPill({ value }: { value: string }) {
  const tone = value === 'promote' || value === 'passed' ? 'border-emerald-400/30 bg-emerald-500/10 text-emerald-200' : value === 'reject' || value === 'failed' ? 'border-rose-400/30 bg-rose-500/10 text-rose-200' : 'border-amber-400/30 bg-amber-500/10 text-amber-200'
  return <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${tone}`}>{value}</span>
}

function formatInteger(value?: number | null) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '-'
  }
  return Math.trunc(value).toLocaleString()
}

function formatNumber(value?: number | null, digits = 2) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '-'
  }
  return value.toFixed(digits)
}

function formatPercent(value?: number | null) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '-'
  }
  return `${(value * 100).toFixed(2)}%`
}

function formatBool(value?: boolean | null) {
  if (typeof value !== 'boolean') {
    return '-'
  }
  return value ? 'yes' : 'no'
}

function formatList(value?: string[] | null) {
  if (!value || value.length === 0) {
    return '-'
  }
  return value.join(', ')
}

function shortHash(value?: string | null) {
  if (!value) {
    return '-'
  }
  return value.slice(0, 12)
}

function formatDate(value?: number | null) {
  if (typeof value !== 'number' || value <= 0) {
    return '-'
  }
  return new Date(value).toISOString().slice(0, 10)
}

export function isPriceCycleMLStrategy(strategyID: string) {
  return strategyID === PRICECYCLEML_STRATEGY_ID
}
