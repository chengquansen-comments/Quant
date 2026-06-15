package pricecyclemllab

import "fmt"

func DefaultPromoteGateConfig() PromoteGateConfig {
	return PromoteGateConfig{
		Enabled:                                true,
		MinFolds:                               5,
		MinPositiveROIDeltaFoldRatio:           0.60,
		MinPositiveMARDeltaFoldRatio:           0.60,
		MaxAllowedDDWorseningRatio:             0.10,
		MaxAllowedTurnoverIncreaseRatio:        1.00,
		RequireModelBetterThanNegativeControls: true,
		RequireExposureMatchedControlsPassed:   true,
		RequireNegativeControlDiagnosisClean:   true,
		RequireLabelPurgePassed:                true,
		RequireNoLookaheadTestsPassed:          true,
		RequireFeatureAuditPassed:              true,
		RequireMultiSeedShuffledSignificance:   true,
		RequireExposureMatchThresholdPassed:    true,
		RequireFoldControlsMajority:            true,
		RequireCalibratedConfidenceUseful:      true,
	}
}

func EvaluateModelReplayPromoteReview(report ReplayReport, cfg PromoteGateConfig) *ModelReplayPromoteReview {
	if !cfg.Enabled {
		return &ModelReplayPromoteReview{
			PromoteStatus:                 PromoteStatusWatchlist,
			Reason:                        "model replay promote gate disabled",
			SourceOfDecision:              "walk_forward_leaderboard",
			SingleReplayIgnoredForPromote: true,
			SelectedCandidate:             "none",
			ModelMetadata:                 report.ModelMetadata,
			NoLookaheadPassed:             report.NoLookaheadPassed,
			FeatureAuditPassed:            report.FeatureAuditPassed,
			NegativeControlPassed:         report.NegativeControls != nil && report.NegativeControls.Passed,
			LabelPurgePassed:              report.LabelPurgeAudit != nil && report.LabelPurgeAudit.Passed,
			ExposureMatchedControlsPassed: report.ExposureMatchedControls != nil && report.ExposureMatchedControls.Passed,
			NegativeControlFailureReason:  negativeControlFailureReasons(report),
			MultiSeedShuffledVerdict:      multiSeedVerdict(report),
			ModelROIPercentileVsShuffled:  multiSeedROIPercentile(report),
			ModelMARPercentileVsShuffled:  multiSeedMARPercentile(report),
			ExposureMatchThresholdPassed:  exposureThresholdPassed(report),
			FoldsModelBeatsAllControls:    foldsModelBeatsAllControls(report),
			ResidualOverrideVerdict:       residualOverrideVerdict(report),
			CalibratedConfidenceVerdict:   calibratedConfidenceVerdict(report),
		}
	}
	review := &ModelReplayPromoteReview{
		PromoteStatus:                 PromoteStatusPromote,
		Reason:                        "walk-forward leaderboard validation passed",
		SourceOfDecision:              "walk_forward_leaderboard",
		SingleReplayIgnoredForPromote: true,
		SelectedCandidate:             "none",
		MinFolds:                      cfg.MinFolds,
		ModelMetadata:                 report.ModelMetadata,
		NoLookaheadPassed:             report.NoLookaheadPassed,
		FeatureAuditPassed:            report.FeatureAuditPassed,
		NegativeControlPassed:         report.NegativeControls != nil && report.NegativeControls.Passed,
		NegativeControlFailureReason:  negativeControlFailureReasons(report),
		ExposureMatchedControlsPassed: report.ExposureMatchedControls != nil && report.ExposureMatchedControls.Passed,
		LabelPurgePassed:              report.LabelPurgeAudit != nil && report.LabelPurgeAudit.Passed,
		TurnoverDelta:                 report.ModelReplay.Turnover - report.RuleOnly.Turnover,
		MultiSeedShuffledVerdict:      multiSeedVerdict(report),
		ModelROIPercentileVsShuffled:  multiSeedROIPercentile(report),
		ModelMARPercentileVsShuffled:  multiSeedMARPercentile(report),
		ExposureMatchThresholdPassed:  exposureThresholdPassed(report),
		FoldsModelBeatsAllControls:    foldsModelBeatsAllControls(report),
		ResidualOverrideVerdict:       residualOverrideVerdict(report),
		CalibratedConfidenceVerdict:   calibratedConfidenceVerdict(report),
	}
	if report.ModelWeightAblation != nil {
		review.BestWeightAblationRun = report.ModelWeightAblation.BestStableRun
	}
	if report.ConfidenceBinAnalysis != nil {
		review.ConfidenceBinVerdict = report.ConfidenceBinAnalysis.Verdict
	}
	if report.WalkForward != nil {
		review.ActualFolds = len(report.WalkForward.Folds)
		review.PositiveROIDeltaFolds = report.WalkForward.PositiveROIDeltaFolds
		review.PositiveROIDeltaFoldRatio = report.WalkForward.PositiveROIDeltaFoldRatio
		review.PositiveMARDeltaFolds = report.WalkForward.PositiveMARDeltaFolds
		review.PositiveMARDeltaFoldRatio = report.WalkForward.PositiveMARDeltaFoldRatio
		review.WorstFoldROIDelta = report.WalkForward.WorstFoldROIDelta
		review.WorstFoldDDDelta = report.WalkForward.WorstFoldDDDelta
		review.MeanROIDelta = report.WalkForward.MeanROIDelta
		review.MeanMARDelta = report.WalkForward.MeanMARDelta
		review.MeanMaxDDDelta = report.WalkForward.MeanMaxDDDelta
	}
	leaderboard := (*WFOLeaderboard)(nil)
	if report.WalkForward != nil {
		leaderboard = report.WalkForward.Leaderboard
	}
	selected := selectedWFOCandidate(leaderboard)
	if leaderboard != nil {
		review.SelectedCandidate = leaderboard.SelectedCandidate
	}
	if selected != nil {
		review.SelectedCandidate = selected.Name
		review.ActualFolds = len(selected.Folds)
		review.PositiveROIDeltaFolds = selected.PositiveROIDeltaFolds
		review.PositiveROIDeltaFoldRatio = selected.PositiveROIDeltaFoldRatio
		review.PositiveMARDeltaFolds = selected.PositiveMARDeltaFolds
		review.PositiveMARDeltaFoldRatio = selected.PositiveMARDeltaFoldRatio
		review.WorstFoldROIDelta = selected.WorstFoldROIDelta
		review.WorstFoldDDDelta = selected.WorstFoldDDDelta
		review.MeanROIDelta = selected.MeanROIDelta
		review.MeanMARDelta = selected.MeanMARDelta
		review.MeanMaxDDDelta = selected.MeanDDDelta
		review.TurnoverDelta = selected.MeanTurnoverDelta
		review.FoldsModelBeatsAllControls = selected.FoldsBeatingAllControls
	}

	if cfg.RequireFeatureAuditPassed && !review.FeatureAuditPassed {
		review.FailedGates = append(review.FailedGates, "feature_audit_failed")
	}
	if cfg.RequireLabelPurgePassed && !review.LabelPurgePassed {
		review.FailedGates = append(review.FailedGates, "label_purge_failed")
	}
	if cfg.RequireNoLookaheadTestsPassed && !review.NoLookaheadPassed {
		review.FailedGates = append(review.FailedGates, "no_lookahead_failed")
	}
	if leaderboard == nil || len(leaderboard.Candidates) == 0 {
		review.FailedGates = append(review.FailedGates, "wfo_leaderboard_missing")
	}
	if selected == nil || selected.Name == "none" {
		review.FailedGates = append(review.FailedGates, "no_wfo_candidate_selected")
	}
	if review.ActualFolds < cfg.MinFolds {
		review.FailedGates = append(review.FailedGates, fmt.Sprintf("wfo_folds_lt_%d", cfg.MinFolds))
	}
	if selected != nil {
		if review.PositiveROIDeltaFoldRatio < cfg.MinPositiveROIDeltaFoldRatio {
			review.FailedGates = append(review.FailedGates, "wfo_rule_beat_ratio_below_threshold")
		}
		if review.PositiveMARDeltaFoldRatio < cfg.MinPositiveMARDeltaFoldRatio {
			review.FailedGates = append(review.FailedGates, "wfo_mar_ratio_below_threshold")
		}
		if float64(selected.FoldsBeatingAllControls)/maxFloat(1, float64(len(selected.Folds))) < 0.50 {
			review.FailedGates = append(review.FailedGates, "wfo_controls_beat_ratio_below_threshold")
		}
		if review.WorstFoldDDDelta > cfg.MaxAllowedDDWorseningRatio {
			review.FailedGates = append(review.FailedGates, "wfo_worst_dd_worsening")
		}
		if report.RuleOnly.Turnover > 0 && review.TurnoverDelta/report.RuleOnly.Turnover > cfg.MaxAllowedTurnoverIncreaseRatio {
			review.FailedGates = append(review.FailedGates, "wfo_turnover_delta_too_high")
		}
	}
	if cfg.RequireExposureMatchThresholdPassed && report.ExposureMatchThreshold != nil && !report.ExposureMatchThreshold.AllControlsThresholdPassed {
		review.FailedGates = append(review.FailedGates, "exposure_match_threshold_failed")
	}
	if len(review.FailedGates) > 0 {
		review.PromoteStatus = PromoteStatusReject
		review.Reason = "walk-forward leaderboard gates failed: " + review.FailedGates[0]
		return review
	}
	if review.SelectedCandidate == "residual_override" || review.SelectedCandidate == "residual_conservative_v2" || review.ResidualOverrideVerdict == residualVerdictOverrideBetter {
		review.PromoteStatus = PromoteStatusWatchlist
		review.Reason = "residual override selected by WFO; keep watchlist until all governance checks are stable"
		return review
	}
	return review
}

func selectedWFOCandidate(leaderboard *WFOLeaderboard) *WFOCandidateResult {
	if leaderboard == nil || len(leaderboard.Candidates) == 0 {
		return nil
	}
	selectedName := leaderboard.SelectedCandidate
	if selectedName == "" || selectedName == "none" {
		selectedName = "teacher_blend_current"
	}
	for i := range leaderboard.Candidates {
		if leaderboard.Candidates[i].Name == selectedName {
			return &leaderboard.Candidates[i]
		}
	}
	return nil
}

func maxFloat(a, b float64) float64 {
	if a > b {
		return a
	}
	return b
}

func negativeControlFailureReasons(report ReplayReport) []string {
	if report.NegativeControlDiagnosis == nil {
		return nil
	}
	return append([]string(nil), report.NegativeControlDiagnosis.FailureReason...)
}

func multiSeedVerdict(report ReplayReport) string {
	if report.MultiSeedShuffledTest == nil {
		return ""
	}
	return report.MultiSeedShuffledTest.Verdict
}

func multiSeedROIPercentile(report ReplayReport) float64 {
	if report.MultiSeedShuffledTest == nil {
		return 0
	}
	return report.MultiSeedShuffledTest.ModelROIPercentile
}

func multiSeedMARPercentile(report ReplayReport) float64 {
	if report.MultiSeedShuffledTest == nil {
		return 0
	}
	return report.MultiSeedShuffledTest.ModelMARPercentile
}

func exposureThresholdPassed(report ReplayReport) bool {
	return report.ExposureMatchThreshold != nil && report.ExposureMatchThreshold.AllControlsThresholdPassed
}

func foldsModelBeatsAllControls(report ReplayReport) int {
	if report.WalkForward == nil || report.WalkForward.FoldFailureDiagnosis == nil {
		return 0
	}
	return report.WalkForward.FoldFailureDiagnosis.FoldsModelBeatsAllControls
}

func residualOverrideVerdict(report ReplayReport) string {
	if report.ResidualOverrideExperiment == nil {
		return ""
	}
	return report.ResidualOverrideExperiment.Verdict
}

func calibratedConfidenceVerdict(report ReplayReport) string {
	if report.ConfidenceBinAnalysis == nil {
		return ""
	}
	return report.ConfidenceBinAnalysis.Verdict
}
