package main

import (
	"encoding/csv"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	"quantsaas/internal/strategies/hkipo"
)

type datasetColumn struct {
	Name        string
	Description string
}

type datasetSchema struct {
	Columns      []datasetColumn
	FeatureNames []string
}

func exportReturnDataset(inputPath, allocationPath, mode, csvPath, mdPath string, report returnModelReport) error {
	events, err := loadEvents(inputPath)
	if err != nil {
		return err
	}
	allocationSamples, err := loadAllocationSamples(allocationPath)
	if err != nil {
		return err
	}
	rows, schema, err := buildReturnDatasetRows(events, allocationSamples, mode)
	if err != nil {
		return err
	}
	if strings.TrimSpace(csvPath) != "" {
		if err := writeReturnDatasetCSV(csvPath, schema, rows); err != nil {
			return err
		}
	}
	if strings.TrimSpace(mdPath) != "" {
		if err := writeFile(mdPath, []byte(renderReturnDatasetMarkdown(inputPath, allocationPath, mode, len(rows), schema, report))); err != nil {
			return err
		}
	}
	return nil
}

func buildReturnDatasetRows(events []returnEvent, allocationSamples []hkipo.AllocationCalibrationSample, mode string) ([][]string, datasetSchema, error) {
	if strings.TrimSpace(mode) == "" {
		mode = "ordinary"
	}
	featureNames := hkipo.RidgeV1ReturnFeatureNames()
	schema := returnDatasetSchema(featureNames)
	columnIndexes := make(map[string]int, len(schema.Columns))
	for i, column := range schema.Columns {
		columnIndexes[column.Name] = i
	}

	allocationProvider := hkipo.StaticAllocationCalibrationProvider{Samples: allocationSamples}
	rows := make([][]string, 0, len(events))
	for _, batch := range groupBatches(events) {
		trainEvents := trainingEventsForBatch(events, batch, mode)
		trainSamples := hkipo.EnrichCalibrationSamplesByDecision(toCalibrationSamples(trainEvents))
		currentParams, currentFallback := trainCurrentParams(trainSamples)
		rawBatchCandidates := make([]hkipo.CandidateSnapshot, len(batch.Events))
		for i, event := range batch.Events {
			candidate := event.Candidate
			candidate.AllocationCalibrationListingDate = msToTime(eventAsOfMS(event))
			candidate.AllocationCalibrationSamples = allocationProvider.SamplesBefore(candidate.AllocationCalibrationListingDate)
			rawBatchCandidates[i] = candidate
		}
		enriched := hkipo.EnrichCandidatesWithSponsorHistory(rawBatchCandidates, trainSamples)
		enriched = hkipo.EnrichBatchCandidateFeatures(enriched)
		for i := range enriched {
			enriched[i].AllocationCalibrationListingDate = rawBatchCandidates[i].AllocationCalibrationListingDate
			enriched[i].AllocationCalibrationSamples = allocationProvider.SamplesBefore(enriched[i].AllocationCalibrationListingDate)
		}

		for i, event := range batch.Events {
			candidate := enriched[i]
			currentPrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, currentParams)
			rulePrediction := hkipo.PredictReturnFromCandidateFeatures(candidate, hkipo.DefaultParams())
			marketPrediction := predictMarketBucketBaseline(candidate, trainSamples)
			marketPriorV2Prediction := predictMarketRegimePriorV2(candidate, rulePrediction.ExpectedReturnPct, trainSamples, marketPrediction)
			exposure := allocationExposureHKD(candidate)
			fixedFee := hkipo.FixedApplicationFeeHKD(hkipo.DefaultParams())
			tradingFee := exposure * (math.Max(0, candidate.FeePct) + math.Max(0, candidate.FXCostPct))
			currentRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, currentPrediction.ExpectedReturnPct, event.ActualExitReturnPct, exposure, fixedFee, tradingFee)
			productionRow := makeModelRow(batch.DecisionMS, eventAsOfMS(event), candidate.StockCode, marketPriorV2Prediction.PredictedReturn, event.ActualExitReturnPct, exposure, fixedFee, tradingFee)

			row := make([]string, len(schema.Columns))
			set := func(name, value string) {
				if idx, ok := columnIndexes[name]; ok {
					row[idx] = value
				}
			}
			set("decision_ms", csvInt64(event.DecisionMS))
			set("decision_date", csvDate(event.DecisionMS))
			set("listing_ms", csvInt64(event.ListingMS))
			set("listing_date", csvDate(event.ListingMS))
			set("data_as_of_ms", csvInt64(eventAsOfMS(event)))
			set("data_as_of_date", csvDate(eventAsOfMS(event)))
			set("source", event.Source)
			set("stock_code", candidate.StockCode)
			set("name", candidate.Name)
			set("industry", candidate.Industry)
			set("stage", candidate.Stage)
			set("sponsors", candidate.Sponsors)
			set("actual_first_day_return_pct", csvFloat(event.ActualExitReturnPct))
			set("actual_week1_return_pct", csvFloat(event.ActualWeek1ReturnPct))
			set("actual_first_day_positive", csvBool(event.ActualExitReturnPct >= 0))
			set("actual_first_day_break", csvBool(event.ActualExitReturnPct < 0))
			set("walk_forward_ridge_predicted_first_day_return", csvFloat(currentPrediction.ExpectedReturnPct))
			set("walk_forward_ridge_loss_probability", csvFloat(currentPrediction.LossProbability))
			set("walk_forward_ridge_prediction_source", currentPrediction.Source)
			set("walk_forward_ridge_fallback_reason", currentFallback)
			set("production_prior_predicted_first_day_return", csvFloat(marketPriorV2Prediction.PredictedReturn))
			set("production_prior_prediction_source", marketPriorV2Prediction.Source)
			set("production_prior_bucket_level", marketPriorV2Prediction.BucketLevel)
			set("production_prior_bucket_sample_count", csvInt(marketPriorV2Prediction.BucketSampleCount))
			set("production_prior_bucket_mean_return", csvFloat(marketPriorV2Prediction.BucketMeanReturn))
			set("production_prior_bucket_median_return", csvFloat(marketPriorV2Prediction.BucketMedianReturn))
			set("production_prior_bucket_trimmed_mean_return", csvFloat(marketPriorV2Prediction.BucketTrimmedMeanReturn))
			set("production_prior_bucket_positive_rate", csvFloat(marketPriorV2Prediction.BucketPositiveRate))
			set("production_prior_bucket_loss_rate", csvFloat(marketPriorV2Prediction.BucketLossRate))
			set("allocation_exposure_hkd", csvFloat(exposure))
			set("walk_forward_ridge_predicted_ev_hkd", csvFloat(currentRow.PredictedEVHKD))
			set("walk_forward_ridge_predicted_net_hkd", csvFloat(currentRow.PredictedNetHKD))
			set("production_prior_predicted_ev_hkd", csvFloat(productionRow.PredictedEVHKD))
			set("production_prior_predicted_net_hkd", csvFloat(productionRow.PredictedNetHKD))
			set("actual_ev_hkd", csvFloat(currentRow.ActualEVHKD))
			set("actual_net_hkd", csvFloat(currentRow.ActualNetHKD))
			setCandidateColumns(set, candidate)

			featureValues := hkipo.RidgeV1ReturnFeatureVector(candidate, currentParams, featureNames)
			for j, name := range featureNames {
				if j < len(featureValues) {
					set("feature_"+name, csvFloat(featureValues[j]))
				}
			}
			rows = append(rows, row)
		}
	}
	if len(rows) == 0 {
		return nil, schema, fmt.Errorf("no dataset rows generated")
	}
	return rows, schema, nil
}

func writeReturnDatasetCSV(path string, schema datasetSchema, rows [][]string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	file, err := os.Create(path)
	if err != nil {
		return err
	}
	defer file.Close()
	writer := csv.NewWriter(file)
	header := make([]string, len(schema.Columns))
	for i, column := range schema.Columns {
		header[i] = column.Name
	}
	if err := writer.Write(header); err != nil {
		return err
	}
	for _, row := range rows {
		if err := writer.Write(row); err != nil {
			return err
		}
	}
	writer.Flush()
	return writer.Error()
}

func setCandidateColumns(set func(string, string), candidate hkipo.CandidateSnapshot) {
	set("offer_price_hkd", csvFloat(candidate.OfferPriceHKD))
	set("board_lot_size", csvInt(candidate.BoardLotSize))
	set("days_locked", csvInt(candidate.DaysLocked))
	set("application_lot_tiers", csvIntList(candidate.ApplicationLotTiers))
	set("application_lot_tier_count", csvInt(len(candidate.ApplicationLotTiers)))
	set("application_lot_tiers_source", candidate.ApplicationLotTiersSource)
	set("offer_size_hkd", csvFloat(candidate.OfferSizeHKD))
	set("market_cap_hkd", csvFloat(candidate.MarketCapHKD))
	set("offer_to_market_cap_pct", csvFloat(candidate.OfferToMarketCapPct))
	set("public_offer_pct", csvFloat(candidate.PublicOfferPct))
	set("cornerstone_pct", csvFloat(candidate.CornerstonePct))
	set("old_share_pct", csvFloat(candidate.OldSharePct))
	set("price_to_sales", csvFloat(candidate.PriceToSales))
	set("price_to_earnings", csvFloat(candidate.PriceToEarnings))
	set("revenue_growth", csvFloat(candidate.RevenueGrowth))
	set("gross_margin", csvFloat(candidate.GrossMargin))
	set("net_margin", csvFloat(candidate.NetMargin))
	set("operating_cash_flow_margin", csvFloat(candidate.OperatingCashFlowMargin))
	set("sponsor_score", csvFloat(candidate.SponsorScore))
	set("underwriter_score", csvFloat(candidate.UnderwriterScore))
	set("sponsor_history_avg_day1_return", csvFloat(candidate.SponsorHistoryAvgDay1Return))
	set("sponsor_history_alpha", csvFloat(candidate.SponsorHistoryAlpha))
	set("sponsor_history_win_rate", csvFloat(candidate.SponsorHistoryWinRate))
	set("sponsor_history_break_rate", csvFloat(candidate.SponsorHistoryBreakRate))
	set("sponsor_history_sample_count", csvFloat(candidate.SponsorHistorySampleCount))
	set("sponsor_history_decayed_count", csvFloat(candidate.SponsorHistoryDecayedCount))
	set("sponsor_history_recent_count", csvFloat(candidate.SponsorHistoryRecentCount))
	set("sponsor_history_confidence", csvFloat(candidate.SponsorHistoryConfidence))
	set("sponsor_syndicate_top_score", csvFloat(candidate.SponsorSyndicateTopScore))
	set("sponsor_syndicate_avg_score", csvFloat(candidate.SponsorSyndicateAvgScore))
	set("sponsor_syndicate_count", csvFloat(candidate.SponsorSyndicateCount))
	set("hsi_20d_log_return", csvFloat(candidate.HSI20DLogReturn))
	set("hstech_20d_log_return", csvFloat(candidate.HSTECH20DLogReturn))
	set("sector_20d_log_return", csvFloat(candidate.Sector20DLogReturn))
	set("market_volatility_21d", csvFloat(candidate.MarketVolatility21D))
	set("recent_ipo_avg_return", csvFloat(candidate.RecentIPOAvgReturn))
	set("recent_ipo_win_rate", csvFloat(candidate.RecentIPOWinRate))
	set("recent_ipo_break_rate", csvFloat(candidate.RecentIPOBreakRate))
	set("recent_ipo_momentum", csvFloat(candidate.RecentIPOMomentum))
	set("recent_ipo_return_volatility", csvFloat(candidate.RecentIPOReturnVolatility))
	set("recent_ipo_count_30d", csvFloat(candidate.RecentIPOCount30D))
	set("recent_public_subscription_median", csvFloat(candidate.RecentPublicSubscriptionMedian))
	set("recent_public_subscription_p75", csvFloat(candidate.RecentPublicSubscriptionP75))
	set("recent_public_subscription_max", csvFloat(candidate.RecentPublicSubscriptionMax))
	set("recent_public_subscription_hot_rate", csvFloat(candidate.RecentPublicSubscriptionHotRate))
	set("recent_public_subscription_momentum", csvFloat(candidate.RecentPublicSubscriptionMomentum))
	set("recent_public_subscription_count", csvFloat(candidate.RecentPublicSubscriptionCount))
	set("recent_public_demand_median_hkd", csvFloat(candidate.RecentPublicDemandMedianHKD))
	set("recent_public_demand_p75_hkd", csvFloat(candidate.RecentPublicDemandP75HKD))
	set("recent_public_demand_max_hkd", csvFloat(candidate.RecentPublicDemandMaxHKD))
	set("recent_public_demand_pool_hkd", csvFloat(candidate.RecentPublicDemandPoolHKD))
	set("recent_public_demand_count", csvFloat(candidate.RecentPublicDemandCount))
	set("margin_subscription_multiple", csvFloat(candidate.MarginSubscriptionMultiple))
	set("public_subscription_multiple", csvFloat(candidate.PublicSubscriptionMultiple))
	set("international_subscription_multiple", csvFloat(candidate.InternationalSubscriptionMultiple))
	set("one_lot_success_rate", csvFloat(candidate.OneLotSuccessRate))
	set("grey_market_return", csvFloat(candidate.GreyMarketReturn))
	set("financing_apr", csvFloat(candidate.FinancingAPR))
	set("fee_pct", csvFloat(candidate.FeePct))
	set("fx_cost_pct", csvFloat(candidate.FXCostPct))
	set("allocation_mechanism", candidate.AllocationMechanism)
	set("is_specialist_18c", csvBool(candidate.IsSpecialist18C))
	set("same_batch_ipo_count", csvFloat(candidate.SameBatchIPOCount))
	set("same_batch_total_offer_size_hkd", csvFloat(candidate.SameBatchTotalOfferSizeHKD))
	set("same_batch_offer_size_share", csvFloat(candidate.SameBatchOfferSizeShare))
	set("same_batch_public_subscription_rank_pct", csvFloat(candidate.SameBatchPublicSubscriptionRankPct))
	set("same_batch_public_subscription_relative", csvFloat(candidate.SameBatchPublicSubscriptionRelative))
	set("same_batch_max_public_subscription_multiple", csvFloat(candidate.SameBatchMaxPublicSubscriptionMultiple))
	set("same_batch_hot_ipo_count", csvFloat(candidate.SameBatchHotIPOCount))
	set("same_batch_public_demand_hkd", csvFloat(candidate.SameBatchPublicDemandHKD))
	set("same_batch_total_public_demand_hkd", csvFloat(candidate.SameBatchTotalPublicDemandHKD))
	set("initial_public_offer_hkd", csvFloat(candidate.InitialPublicOfferHKD))
	set("estimated_final_public_offer_pct", csvFloat(candidate.EstimatedFinalPublicOfferPct))
	set("estimated_final_public_offer_hkd", csvFloat(candidate.EstimatedFinalPublicOfferHKD))
	set("top_head_application_lots", csvInt(candidate.TopHeadApplicationLots))
	set("top_head_application_amount_hkd", csvFloat(candidate.TopHeadApplicationAmountHKD))
	set("top_head_to_offer_size_pct", csvFloat(candidate.TopHeadToOfferSizePct))
}

func returnDatasetSchema(featureNames []string) datasetSchema {
	columns := []datasetColumn{
		{"decision_ms", "建模决策批次时间戳，毫秒。"},
		{"decision_date", "建模决策批次日期。"},
		{"listing_ms", "上市日期时间戳，毫秒。"},
		{"listing_date", "上市日期。"},
		{"data_as_of_ms", "样本可见数据截点；walk-forward 训练只使用早于该截点的历史。"},
		{"data_as_of_date", "样本可见数据截点日期。"},
		{"source", "事件数据来源组合。"},
		{"stock_code", "港股股票代码。"},
		{"name", "公司名称。"},
		{"industry", "行业。"},
		{"stage", "样本所处阶段。"},
		{"sponsors", "保荐人文本。"},
		{"actual_first_day_return_pct", "标签：首日退出涨幅，1.0 表示 +100%。"},
		{"actual_week1_return_pct", "参考标签：首周涨幅，1.0 表示 +100%。"},
		{"actual_first_day_positive", "首日涨幅是否非负。"},
		{"actual_first_day_break", "首日是否破发。"},
		{"walk_forward_ridge_predicted_first_day_return", "按当前批次历史滚动训练的 ridge_v1 预测首日涨幅。"},
		{"walk_forward_ridge_loss_probability", "ridge_v1 损失概率预测。"},
		{"walk_forward_ridge_prediction_source", "ridge 预测来源。"},
		{"walk_forward_ridge_fallback_reason", "滚动训练不足或失败时的 fallback 原因。"},
		{"production_prior_predicted_first_day_return", "当前生产参考口径 market_regime_prior_v2 的首日涨幅预测。"},
		{"production_prior_prediction_source", "生产参考预测来源。"},
		{"production_prior_bucket_level", "生产参考模型使用的市场/需求桶层级。"},
		{"production_prior_bucket_sample_count", "该桶可用历史样本数。"},
		{"production_prior_bucket_mean_return", "该桶历史均值涨幅。"},
		{"production_prior_bucket_median_return", "该桶历史中位数涨幅。"},
		{"production_prior_bucket_trimmed_mean_return", "该桶历史截尾均值涨幅。"},
		{"production_prior_bucket_positive_rate", "该桶历史首日上涨率。"},
		{"production_prior_bucket_loss_rate", "该桶历史破发率。"},
		{"allocation_exposure_hkd", "用于 EV 评估的估算获配敞口。"},
		{"walk_forward_ridge_predicted_ev_hkd", "ridge 预测首日涨幅对应的预测毛 EV。"},
		{"walk_forward_ridge_predicted_net_hkd", "ridge 预测首日涨幅扣费用后的预测净收益。"},
		{"production_prior_predicted_ev_hkd", "生产参考口径预测毛 EV。"},
		{"production_prior_predicted_net_hkd", "生产参考口径预测净收益。"},
		{"actual_ev_hkd", "实际首日涨幅对应的毛 EV。"},
		{"actual_net_hkd", "实际首日涨幅扣费用后的净收益。"},
	}
	columns = append(columns, candidateDatasetColumns()...)
	featureDescriptions := ridgeFeatureDescriptions()
	for _, name := range featureNames {
		description := featureDescriptions[name]
		if description == "" {
			description = "ridge_v1 工程特征。"
		}
		columns = append(columns, datasetColumn{Name: "feature_" + name, Description: description})
	}
	return datasetSchema{Columns: columns, FeatureNames: featureNames}
}

func candidateDatasetColumns() []datasetColumn {
	return []datasetColumn{
		{"offer_price_hkd", "招股价，港元。"},
		{"board_lot_size", "每手股数。"},
		{"days_locked", "预计锁资天数。"},
		{"application_lot_tiers", "可申购手数阶梯，分号分隔。"},
		{"application_lot_tier_count", "可申购手数阶梯数量。"},
		{"application_lot_tiers_source", "申购阶梯来源。"},
		{"offer_size_hkd", "全球发售规模，港元。"},
		{"market_cap_hkd", "上市估值/市值，港元。"},
		{"offer_to_market_cap_pct", "发行规模占市值比例。"},
		{"public_offer_pct", "初始公开发售比例。"},
		{"cornerstone_pct", "基石占比。"},
		{"old_share_pct", "旧股占比。"},
		{"price_to_sales", "市销率。"},
		{"price_to_earnings", "市盈率。"},
		{"revenue_growth", "收入增速。"},
		{"gross_margin", "毛利率。"},
		{"net_margin", "净利率。"},
		{"operating_cash_flow_margin", "经营现金流利润率。"},
		{"sponsor_score", "保荐人基础评分。"},
		{"underwriter_score", "承销商基础评分。"},
		{"sponsor_history_avg_day1_return", "保荐人历史首日平均涨幅。"},
		{"sponsor_history_alpha", "保荐人相对市场历史 alpha。"},
		{"sponsor_history_win_rate", "保荐人历史上涨率。"},
		{"sponsor_history_break_rate", "保荐人历史破发率。"},
		{"sponsor_history_sample_count", "保荐人历史样本数。"},
		{"sponsor_history_decayed_count", "保荐人时间衰减样本数。"},
		{"sponsor_history_recent_count", "保荐人近期样本数。"},
		{"sponsor_history_confidence", "保荐人历史统计置信度。"},
		{"sponsor_syndicate_top_score", "保荐团最高评分。"},
		{"sponsor_syndicate_avg_score", "保荐团平均评分。"},
		{"sponsor_syndicate_count", "保荐团数量。"},
		{"hsi_20d_log_return", "恒生指数 20 日对数收益。"},
		{"hstech_20d_log_return", "恒生科技指数 20 日对数收益。"},
		{"sector_20d_log_return", "行业 20 日对数收益。"},
		{"market_volatility_21d", "市场 21 日波动率。"},
		{"recent_ipo_avg_return", "近期 IPO 首日平均涨幅。"},
		{"recent_ipo_win_rate", "近期 IPO 首日上涨率。"},
		{"recent_ipo_break_rate", "近期 IPO 首日破发率。"},
		{"recent_ipo_momentum", "近期 IPO 涨幅动量。"},
		{"recent_ipo_return_volatility", "近期 IPO 首日涨幅波动率。"},
		{"recent_ipo_count_30d", "近 30 日 IPO 数量。"},
		{"recent_public_subscription_median", "近期公开认购倍数中位数。"},
		{"recent_public_subscription_p75", "近期公开认购倍数 P75。"},
		{"recent_public_subscription_max", "近期公开认购倍数最大值。"},
		{"recent_public_subscription_hot_rate", "近期热票比例。"},
		{"recent_public_subscription_momentum", "近期公开认购热度动量。"},
		{"recent_public_subscription_count", "近期公开认购统计样本数。"},
		{"recent_public_demand_median_hkd", "近期公开认购资金需求中位数。"},
		{"recent_public_demand_p75_hkd", "近期公开认购资金需求 P75。"},
		{"recent_public_demand_max_hkd", "近期公开认购资金需求最大值。"},
		{"recent_public_demand_pool_hkd", "近期公开认购资金池估计。"},
		{"recent_public_demand_count", "近期公开认购资金需求样本数。"},
		{"margin_subscription_multiple", "孖展认购倍数。"},
		{"public_subscription_multiple", "公开认购倍数。"},
		{"international_subscription_multiple", "国际配售认购倍数。"},
		{"one_lot_success_rate", "一手中签率；live 未上市预测不得把未知真实获配结果当特征。"},
		{"grey_market_return", "暗盘涨幅；首日涨幅 live 预测禁用上市后/暗盘未来字段。"},
		{"financing_apr", "融资年化利率。"},
		{"fee_pct", "交易/申购相关费率。"},
		{"fx_cost_pct", "换汇成本比例。"},
		{"allocation_mechanism", "公开发售分配机制。"},
		{"is_specialist_18c", "是否 18C 特专科技公司。"},
		{"same_batch_ipo_count", "同批可比 IPO 数量。"},
		{"same_batch_total_offer_size_hkd", "同批总发行规模。"},
		{"same_batch_offer_size_share", "本票发行规模占同批比例。"},
		{"same_batch_public_subscription_rank_pct", "本票公开认购倍数在同批中的百分位排名。"},
		{"same_batch_public_subscription_relative", "本票公开认购倍数相对同批最高倍数。"},
		{"same_batch_max_public_subscription_multiple", "同批最高公开认购倍数。"},
		{"same_batch_hot_ipo_count", "同批公开认购倍数 >=100 的热票数量。"},
		{"same_batch_public_demand_hkd", "本票公开认购资金需求估计。"},
		{"same_batch_total_public_demand_hkd", "同批公开认购资金需求估计总量。"},
		{"initial_public_offer_hkd", "初始公开发售规模，港元。"},
		{"estimated_final_public_offer_pct", "估算回拨后最终公开发售比例。"},
		{"estimated_final_public_offer_hkd", "估算回拨后最终公开发售规模，港元。"},
		{"top_head_application_lots", "顶头槌手数上限估计。"},
		{"top_head_application_amount_hkd", "顶头槌金额上限估计。"},
		{"top_head_to_offer_size_pct", "顶头槌金额占发行规模比例。"},
	}
}

func ridgeFeatureDescriptions() map[string]string {
	return map[string]string{
		"intercept":                               "常数项。",
		"public_subscription_log":                 "公开认购倍数的 log 缩放特征。",
		"recent_ipo_avg_return":                   "近期 IPO 平均首日涨幅缩放特征。",
		"recent_ipo_win_rate":                     "近期 IPO 上涨率缩放到 [-1,1]。",
		"recent_ipo_break_rate":                   "近期 IPO 破发率。",
		"recent_ipo_momentum":                     "近期 IPO 首日表现动量。",
		"recent_ipo_return_volatility":            "近期 IPO 首日涨幅波动率缩放特征。",
		"recent_ipo_count_30d":                    "近 30 日 IPO 密度缩放特征。",
		"sponsor_score":                           "保荐人基础评分缩放特征。",
		"underwriter_score":                       "承销商基础评分缩放特征。",
		"market_cap_log":                          "市值 log 缩放特征。",
		"offer_to_market_cap":                     "发行规模/市值比例缩放特征。",
		"hsi_20d_log_return":                      "恒生指数 20 日对数收益缩放特征。",
		"hstech_20d_log_return":                   "恒生科技指数 20 日对数收益缩放特征。",
		"sector_20d_log_return":                   "行业 20 日对数收益缩放特征。",
		"market_volatility_21d":                   "市场 21 日波动率缩放特征。",
		"days_locked":                             "锁资天数缩放特征。",
		"public_offer_pct":                        "公开发售比例缩放特征。",
		"sponsor_history_avg_day1_return":         "保荐人历史首日平均涨幅缩放特征。",
		"sponsor_history_alpha":                   "保荐人历史 alpha 缩放特征。",
		"sponsor_history_win_rate":                "保荐人历史上涨率缩放特征。",
		"sponsor_history_break_rate":              "保荐人历史破发率。",
		"sponsor_history_sample_count":            "保荐人历史样本数 log 缩放特征。",
		"sponsor_history_decayed_count":           "保荐人时间衰减样本数 log 缩放特征。",
		"sponsor_history_recent_count":            "保荐人近期样本数 log 缩放特征。",
		"sponsor_history_confidence":              "保荐人历史统计置信度。",
		"sponsor_syndicate_top_score":             "保荐团最高评分缩放特征。",
		"sponsor_syndicate_avg_score":             "保荐团平均评分缩放特征。",
		"sponsor_syndicate_count":                 "保荐团数量缩放特征。",
		"demand_score":                            "由公开/孖展/国际配售需求合成的需求分。",
		"quality_score":                           "由成长、利润率、现金流、保荐、基石和旧股等合成的质量分。",
		"market_score":                            "由指数动量、近期 IPO 表现和波动率合成的市场分。",
		"valuation_score":                         "由市销率、市盈率、市值和发行占比合成的估值分。",
		"public_subscription_log_sq":              "公开认购 log 特征平方，用于捕捉高热度非线性。",
		"margin_subscription_log":                 "孖展认购倍数 log 缩放特征。",
		"hot_demand_x_recent_ipo_return":          "公开热度与近期 IPO 平均涨幅的交互项。",
		"recent_ipo_risk_adjusted_return":         "近期 IPO 平均涨幅 / 波动率。",
		"same_batch_ipo_count":                    "同批 IPO 数量缩放特征。",
		"same_batch_total_offer_size_log":         "同批总发行规模 log 缩放特征。",
		"same_batch_offer_size_share":             "本票发行规模占同批比例。",
		"same_batch_public_subscription_rank_pct": "本票公开认购热度同批排名缩放特征。",
		"same_batch_public_subscription_relative": "本票公开认购倍数相对同批最高倍数。",
		"same_batch_hot_ipo_count":                "同批热票数量缩放特征。",
		"same_batch_public_demand_log":            "本票公开认购资金需求 log 缩放特征。",
		"same_batch_total_public_demand_log":      "同批公开认购资金需求总量 log 缩放特征。",
		"estimated_final_public_offer_pct":        "估算最终公开发售比例缩放特征。",
		"estimated_final_public_offer_hkd_log":    "估算最终公开发售规模 log 缩放特征。",
		"top_head_application_hkd_log":            "顶头槌金额 log 缩放特征。",
		"top_head_to_offer_size_pct":              "顶头槌金额占发行规模比例缩放特征。",
		"cornerstone_x_public_final_pct":          "基石占比与最终公开发售比例交互项。",
		"old_share_x_public_final_pct":            "旧股占比与最终公开发售比例交互项。",
		"float_pressure":                          "最终公开发售盘对市值的供给压力。",
		"scarcity_adjusted_float":                 "以公开认购热度调整后的供给压力。",
		"old_share_pressure":                      "旧股出售占比与发行/市值比例的供给压力交互项。",
		"quality_x_demand":                        "质量分与公开认购热度的交互项。",
	}
}

func renderReturnDatasetMarkdown(inputPath, allocationPath, mode string, rowCount int, schema datasetSchema, report returnModelReport) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# 港股打新首日涨幅预测数据集说明\n\n")
	fmt.Fprintf(&b, "## 文件\n\n")
	fmt.Fprintf(&b, "- 数据集：`data/hkipo/return_model_training_dataset.csv`\n")
	fmt.Fprintf(&b, "- 输入事件：`%s`\n", inputPath)
	fmt.Fprintf(&b, "- 获配辅助数据：`%s`\n", allocationPath)
	fmt.Fprintf(&b, "- 样本数：%d\n", rowCount)
	fmt.Fprintf(&b, "- 评估模式：`%s`\n\n", mode)
	fmt.Fprintf(&b, "## 目标\n\n")
	fmt.Fprintf(&b, "本数据集用于港股打新首日涨幅预测。主标签是 `actual_first_day_return_pct`，数值口径为收益率小数，`0.25` 表示首日 +25%%，`-0.10` 表示首日 -10%%。`actual_week1_return_pct` 仅作为参考标签，不参与首日 live 预测特征。\n\n")
	fmt.Fprintf(&b, "## 特征完整性\n\n")
	fmt.Fprintf(&b, "CSV 同时包含三类字段：样本/标签字段、live 可见原始候选字段、以及当前 ridge_v1 return 模型的工程特征向量（统一以 `feature_` 前缀输出）。同批特征、保荐历史特征和发行结构特征在导出时复用评估工具的滚动补全逻辑。\n\n")
	fmt.Fprintf(&b, "防未来函数口径：walk-forward 模式下，每个决策批次只使用当前批次 `data_as_of_ms` 之前的历史 IPO 训练/补全；当前批次可以使用同批 live 可见信息，但不能使用上市后的首日涨幅、首周涨幅、暗盘或真实分配结果作为预测特征。\n\n")
	fmt.Fprintf(&b, "## 当前建模方法参考\n\n")
	fmt.Fprintf(&b, "当前参考链路是：历史已上市样本 -> 有效 label 过滤 -> 按 `decision_ms` 滚动补全历史/同批特征 -> ridge_v1 拟合首日涨幅 -> affine calibration 后校准 -> residual p05/p50/p95 -> market_regime_prior_v2 生产参考口径。\n\n")
	fmt.Fprintf(&b, "- 评估报告选定生产模型：`%s`\n", report.SelectedProductionReturnModel)
	fmt.Fprintf(&b, "- 生产模型 kind：`%s`\n", report.SelectedProductionModelKind)
	fmt.Fprintf(&b, "- 启用模块：`%s`\n", strings.Join(report.SelectedProductionEnabledModules, ", "))
	fmt.Fprintf(&b, "- fallback chain：`%s`\n", strings.Join(report.ChampionParamFallbackChain, " -> "))
	fmt.Fprintf(&b, "- 泄漏检查通过：`%t`\n\n", report.LeakageGuardPass)
	fmt.Fprintf(&b, "## 评估方法\n\n")
	fmt.Fprintf(&b, "首选评估方式是 `walk_forward`。每个决策批次作为测试窗口，只用更早历史作为训练窗口，输出每只 IPO 的预测涨幅和预测 EV，并在全样本和同批排序维度汇总指标。\n\n")
	fmt.Fprintf(&b, "核心指标包括：\n\n")
	fmt.Fprintf(&b, "- `return_mae` / `return_rmse`：首日涨幅预测误差。\n")
	fmt.Fprintf(&b, "- `direction_accuracy`：涨跌方向准确率。\n")
	fmt.Fprintf(&b, "- `ev_rank_correlation`：同批预测 EV 与实际 EV 排序相关性。\n")
	fmt.Fprintf(&b, "- `top_k_ev_hit_rate`：同批 Top-K 命中率。\n")
	fmt.Fprintf(&b, "- `loss_ipo_avoidance_rate`：破发/亏损 IPO 回避率。\n")
	fmt.Fprintf(&b, "- `expected_net_profit_error_hkd`：预期净收益误差。\n")
	fmt.Fprintf(&b, "- `same_batch_best_pick_rate` / `pairwise_accuracy`：同批最佳票与两两排序质量。\n\n")
	fmt.Fprintf(&b, "当前 `walk_forward` 评估摘要：样本数 %d，生产参考 Top-K 命中率 %.4f，EV 排序相关 %.4f，破发回避率 %.4f。\n\n",
		report.SampleCount,
		report.MarketRegimePriorV2Metrics.TopKEVHitRate,
		report.MarketRegimePriorV2Metrics.EVRankCorrelation,
		report.MarketRegimePriorV2Metrics.LossIPOAvoidanceRate,
	)
	fmt.Fprintf(&b, "## 字段字典\n\n")
	fmt.Fprintf(&b, "| 字段 | 含义 |\n|---|---|\n")
	for _, column := range schema.Columns {
		fmt.Fprintf(&b, "| `%s` | %s |\n", column.Name, column.Description)
	}
	return b.String()
}

func csvFloat(v float64) string {
	if math.IsNaN(v) || math.IsInf(v, 0) {
		return ""
	}
	return strconv.FormatFloat(v, 'f', 8, 64)
}

func csvInt(v int) string {
	return strconv.Itoa(v)
}

func csvInt64(v int64) string {
	if v == 0 {
		return ""
	}
	return strconv.FormatInt(v, 10)
}

func csvBool(v bool) string {
	if v {
		return "true"
	}
	return "false"
}

func csvDate(ms int64) string {
	if ms == 0 {
		return ""
	}
	return msToTime(ms).Format("2006-01-02")
}

func csvIntList(values []int) string {
	if len(values) == 0 {
		return ""
	}
	parts := make([]string, len(values))
	for i, value := range values {
		parts[i] = strconv.Itoa(value)
	}
	return strings.Join(parts, ";")
}
