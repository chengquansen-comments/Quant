package positionbasis

import "testing"

// An unquotable proposed increase cannot consume the batch's free margin.
// Existing inventory or working orders on the same symbol remain fully charged.
func TestPolicyBlockedLegDoesNotSpendNewMargin(t *testing.T) {
	for _, why := range []string{"no_quote", "side_changed", "invalid_minimum", "dust"} {
		t.Run(why, func(t *testing.T) {
			f := reviewSample()
			f.Available = "50"
			l := f.Review.Limits["ETHUSDT"]
			switch why {
			case "no_quote":
				l.Limit = ""
			case "side_changed":
				l.QuoteSide = "SELL"
			case "invalid_minimum":
				l.MinimumQty = ""
			case "dust":
				l.Minimum = "5000"
			}
			f.Review.Limits["ETHUSDT"] = l
			out, err := BuildReview(f, datedPolicy(), "100", 1, "fixture")
			if err != nil {
				t.Fatal(err)
			}
			a, b := out.Lines[0], out.Lines[1]
			if a.Allowed != "0" || a.Remainder != a.Delta || a.Reason == "" {
				t.Fatal("unavailable proposal was not held back")
			}
			if b.Allowed != "-9.5" || b.Remainder != "0" {
				t.Fatalf("available margin 50, valid addition needs 38.95, got %s of %s", b.Allowed, b.Delta)
			}
			if out.RiskBefore == nil || *out.RiskBefore < .09 || out.RiskAfter == nil || *out.RiskAfter <= *out.RiskBefore {
				t.Fatal("existing holdings or pending exposure lost")
			}
		})
	}
}

func TestPolicyCurrentTransferDoesNotResizeDatedTarget(t *testing.T) {
	f := reviewSample()
	a, e := BuildReview(f, datedPolicy(), "100", 1, "same-account")
	if e != nil {
		t.Fatal(e)
	}
	f.Equity = "35000"
	b, e := BuildReview(f, datedPolicy(), "100", 1, "same-account")
	if e != nil || a.Capital != b.Capital || a.Total != b.Total || a.Lines[1].TargetQuantity != b.Lines[1].TargetQuantity ||
		a.PreviewID == b.PreviewID || *b.RiskBefore <= *a.RiskBefore {
		t.Fatal("transfer must change account pressure, not the independent target", e)
	}
}
