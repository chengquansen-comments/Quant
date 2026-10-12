#!/usr/bin/env python3
"""Offline trade gate regression; no exchange access or private trading data."""
import unittest
import trade_gate as g
DAY=86400000
def bar(i,high=101):
    low=99;op=100;cl=100
    return {"ts":1704067200000+i*DAY,"open":str(op),"high":str(high),"low":str(low),"close":str(cl),"volume":"100","close_ts":1704067200000+(i+1)*DAY-1}
def history():
    a=[bar(i) for i in range(50)]
    a[18]=bar(18,115)
    a[34]=bar(34,130)
    return a
def mark():
    return {"status":"VERIFIED","exchange":"binance","symbol":"AAAUSDT","contract_type":"PERPETUAL","contract_status":"TRADING","mark_price":"100.2","observed_utc":"2026-10-12T15:19:00+00:00"}
NOW="2026-10-12T15:20:00+00:00"
TURN={"low":99,"entry":100}
class GateTests(unittest.TestCase):
    def test_valid_dual_target(self):
        result,why=g.risk_plan("AAAUSDT",TURN,history(),mark(),NOW,"binance")
        self.assertIsNone(why)
        self.assertEqual(result["order_status"],"NOT_PLACED")
        self.assertGreaterEqual(result["average_r_multiple"],3)
        self.assertLessEqual(result["leverage_ceiling"],5)
        self.assertLess(result["stop_mark_trigger"],TURN["low"])
        self.assertLess(result["tp1_observed_resistance"],result["tp2_observed_resistance"])
    def test_no_marks_fail_closed(self):
        result,why=g.risk_plan("AAAUSDT",TURN,history(),None,NOW,"binance")
        self.assertIsNone(result);self.assertIn("标记价",why)
    def test_stale_mark_fail_closed(self):
        m=mark();m["observed_utc"]="2026-10-12T15:00:00+00:00"
        result,why=g.risk_plan("AAAUSDT",TURN,history(),m,NOW,"binance")
        self.assertIsNone(result);self.assertIn("过期",why)
    def test_wrong_contract_rejected(self):
        m=mark();m["contract_type"]="CURRENT_QUARTER"
        result,why=g.risk_plan("AAAUSDT",TURN,history(),m,NOW,"binance")
        self.assertIsNone(result);self.assertIn("合约身份",why)
    def test_spread_rejected(self):
        m=mark();m["mark_price"]="106"
        result,why=g.risk_plan("AAAUSDT",TURN,history(),m,NOW,"binance")
        self.assertIsNone(result);self.assertIn("价差",why)
    def test_without_target_rejected(self):
        a=[bar(i) for i in range(50)]
        result,why=g.risk_plan("AAAUSDT",TURN,a,mark(),NOW,"binance")
        self.assertIsNone(result);self.assertIn("不足两档",why)
    def test_under_three_to_one_rejected(self):
        a=[bar(i) for i in range(50)]
        a[18]=bar(18,102);a[34]=bar(34,103.5)
        result,why=g.risk_plan("AAAUSDT",TURN,a,mark(),NOW,"binance")
        self.assertIsNone(result);self.assertIn("不足3",why)
    def test_bearish_turn_rejected(self):
        result,why=g.risk_plan("AAAUSDT",None,history(),mark(),NOW,"binance")
        self.assertIsNone(result)
    def test_mismatched_source_rejected(self):
        result,why=g.risk_plan("AAAUSDT",TURN,history(),mark(),NOW,"okx")
        self.assertIsNone(result)
    def test_okx_same_exchange_accepted(self):
        m=mark();m["exchange"]="okx"
        result,why=g.risk_plan("AAAUSDT",TURN,history(),m,NOW,"okx")
        self.assertIsNone(why);self.assertIsNotNone(result)
    def test_future_mark_rejected(self):
        m=mark();m["observed_utc"]="2026-10-12T15:21:00+00:00"
        result,why=g.risk_plan("AAAUSDT",TURN,history(),m,NOW,"binance")
        self.assertIsNone(result)
if __name__=="__main__":unittest.main()
