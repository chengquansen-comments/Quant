#!/usr/bin/env python3
"""Strict Bit浪浪 original-MD daily evidence contracts, no invented order."""
import datetime as dt,unittest
import original_md_report as report

def fixture():
 source={"status":"COLLECTED","source":"binance","collected_utc":"2026-10-13T01:39:45+00:00",
         "selection":{"original_top10":[f"ALT{i}USDT" for i in range(10)],
                      "original_top10_details":[{"symbol":f"ALT{i}USDT","priceChangePercent":str(20-i)} for i in range(10)],
                      "eligible_top10":[f"ALT{i}USDT" for i in range(1,11)],
                      "excluded":["ALT0USDT"]},
         "top10":[{"symbol":"ALT1USDT","priceChangePercent":"19"}],
         "coins":{"BTCUSDT":{"1d":[]}},"futures_marks":{}}
 start=dt.date(2026,10,12)-dt.timedelta(days=89)
 for i in range(90):
  day=start+dt.timedelta(days=i)
  stamp=int(dt.datetime.combine(day,dt.time(),dt.timezone.utc).timestamp()*1000)
  row={"ts":stamp,"close_ts":stamp+86400000-1,"open":"100","high":"101",
       "low":"99","close":"100","volume":"100"}
  source["coins"]["BTCUSDT"]["1d"].append(dict(row))
 source["coins"]["ALT2USDT"]={"1d":[dict(x) for x in source["coins"]["BTCUSDT"]["1d"]]}
 last=source["coins"]["ALT2USDT"]["1d"][-1]
 last["close"]="106";last["high"]="107";last["volume"]="400"
 return source

class OriginalMDReportTest(unittest.TestCase):
 def test_exact_original_topten_without_eligible_11th_backfill(self):
  x=fixture()
  z=report.make(x)
  self.assertEqual([r["symbol"] for r in z["original_rolling_top10"]],x["selection"]["original_top10"])
  self.assertEqual(z["original_rolling_top10"][0]["rolling_24h_gain_pct"],20.)
  self.assertEqual(z["original_rolling_top10"][0]["daily_count"],0)
  self.assertNotIn("ALT10USDT",[r["symbol"] for r in z["original_rolling_top10"]])
 def test_volume_3x_is_diagnostic_not_approved_buy1(self):
  z=report.make(fixture())
  r=z["original_rolling_top10"][2]
  self.assertTrue(r["today_3x_box_breakout_diagnostic_only"])
  self.assertEqual(r["daily_volume_vs_previous_7d"],4)
  self.assertEqual(z["entry_signal"],"NO_CONFIRMED_NEW_ENTRY")
  self.assertIn("不得追涨",report.render(z))
 def test_breakout_uses_immediately_prior_14_days_not_skipping_yesterday(self):
  x=fixture()
  # Yesterday's swing high MUST be part of the prior 14 complete daily bars.
  x["coins"]["ALT2USDT"]["1d"][-2]["high"]="120"
  r=report.make(x)["original_rolling_top10"][2]
  self.assertEqual(r["reference_14d_ceiling"],120.)
  self.assertFalse(r["today_3x_box_breakout_diagnostic_only"])

 def test_market_season_is_computed_not_hardcoded_pending(self):
  x=fixture()
  out=report.make(x)
  self.assertNotEqual(out["market_spring_summer"],"UNCONFIRMED")
  self.assertFalse(out["market_new_long_permission"])
  self.assertIn("BTC_7d_pct",out["market_season_evidence"]["metrics"])
  rendered=report.render(out)
  self.assertIn("禁止新开山寨多头",rendered)
  self.assertNotIn("春夏尚未确认，不产生新开仓指令",rendered)

 def test_three_original_leader_gates_are_explicit_outcomes(self):
  out=report.make(fixture())
  eligible=out["original_rolling_top10"][2]["hard_gate"]
  self.assertEqual(eligible["complete_daily_count"],90)
  self.assertIn(eligible["hard1_structure"],("PASS","FAIL"))
  self.assertIn(eligible["hard2_wave"],("PASS","FAIL"))
  self.assertIn(eligible["hard3_anti_drop"],("PASS","FAIL"))
  self.assertEqual(eligible["admission_decision"],"NO_ADMISSION")
  self.assertIn("BTC回落日",report.render(out))
  self.assertNotIn("**待三项门槛确认**",report.render(out))
  insufficient=out["original_rolling_top10"][0]["hard_gate"]
  self.assertEqual(insufficient["hard1_structure"],"INSUFFICIENT")
  self.assertEqual(insufficient["hard2_wave"],"INSUFFICIENT")
  self.assertEqual(insufficient["hard3_anti_drop"],"INSUFFICIENT")

 def test_no_rank_substitution_when_extra_raw_topten_bars_available(self):
  x=fixture()
  other=[dict(t) for t in x["coins"]["BTCUSDT"]["1d"]]
  x["original_top10_daily"]={"ALT0USDT":other}
  out=report.make(x)
  self.assertTrue(out["original_rolling_top10"][0]["has_90_complete_daily"])
  self.assertEqual(out["original_rolling_top10"][0]["hard_gate"]["complete_daily_count"],90)
  self.assertNotIn("ALT10USDT",[r["symbol"] for r in out["original_rolling_top10"]])

 def test_original_doc_only_boundaries_in_report(self):
  s=report.render(report.make(fixture()))
  for literal in ("14日盘整","≥前7日均量3倍","第一或第二次",
                  "第三次禁止","5m低点","0.5%—1%","Mark Price",
                  "5倍","3:1","平50%","三分","总资金翻倍"):
   self.assertIn(literal,s)
  self.assertNotIn("MA20",s)
  self.assertNotIn("RSI",s)
 def test_fail_closed_missing_original_ten(self):
  x=fixture();x["selection"]["original_top10"]=x["selection"]["original_top10"][:-1]
  with self.assertRaisesRegex(RuntimeError,"ORIGINAL_TOP10_INCOMPLETE"):
   report.make(x)
 def test_future_entry_is_never_generated_from_single_snapshot(self):
  x=fixture();x["futures_marks"]={"ALT2USDT":{"mark_price":"100"}}
  z=report.make(x)
  self.assertEqual(z["entry_signal"],"NO_CONFIRMED_NEW_ENTRY")
  self.assertEqual(z["future_mark_verified_count"],1)
 def test_only_verified_paper_pool_allowed(self):
  with self.assertRaisesRegex(RuntimeError,"NOT_VERIFIED_CONTINUOUS_WATCHLIST"):
   report.make(fixture(),{"mode":"LIVE","schema":"arbitrary"})
  s={"schema":"bitlanglang-paper-C-P2-P8-v1","mode":"PAPER_NO_ORDERS",
     "watchlist":{"ALT2USDT":{"admission_day":"2026-10-10"}},"latest_daily_day":"2026-10-12"}
  result=report.make(fixture(),s)
  self.assertEqual(result["continuous_leader_watchlist"]["qualified_historical_leaders"],["ALT2USDT"])
if __name__=="__main__":unittest.main()
