package main

import "testing"

func TestEvaluateBatchModelComparesAdjustedFirstOption(t *testing.T) {
	agg := &aggregate{}
	evaluateBatchModel(modelBreakVeto, [][]optionRow{{
		{
			DecisionMS:      1,
			StockCode:       "A",
			BaseScore:       100,
			DecisionScore:   100,
			BreakRiskScore:  0.90,
			CashRequired:    10_000,
			PredictedNet:    100,
			ActualNet:       -100,
			ApplicationLots: 1,
		},
		{
			DecisionMS:      1,
			StockCode:       "B",
			BaseScore:       90,
			DecisionScore:   90,
			BreakRiskScore:  0.10,
			CashRequired:    10_000,
			PredictedNet:    90,
			ActualNet:       90,
			ApplicationLots: 1,
		},
	}}, agg)

	if len(agg.Rows) != 1 {
		t.Fatalf("expected one selected option, got %d", len(agg.Rows))
	}
	if agg.Rows[0].StockCode != "B" {
		t.Fatalf("expected adjusted score to dethrone penalized first option, got %+v", agg.Rows[0])
	}
	if agg.Rows[0].DecisionScore <= agg.Rows[0].BaseScore-0.01 {
		t.Fatalf("expected selected replacement to keep its adjusted score, got %+v", agg.Rows[0])
	}
}
