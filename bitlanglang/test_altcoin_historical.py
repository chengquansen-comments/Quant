#!/usr/bin/env python3
"""Offline deterministic guardrails for altcoin historical signal and execution mechanics."""
import datetime as dt,unittest
import altcoin_historical_v1 as a

def daybar(i,c=100,o=None,h=None,l=None,v=100):
 return {"t":a.dayms(dt.date(2024,10,1)+dt.timedelta(days=i)),
         "o":c if o is None else o,"h":c*1.01 if h is None else h,
         "l":c*.99 if l is None else l,"c":c,"v":v}
def fivemin(i,o=10,h=10.2,l=9.8,c=10):
 return {"t":1704067200000+i*300000,"o":o,"h":h,"l":l,"c":c,"v":100}
class AltcoinResearchTests(unittest.TestCase):
 def test_temperature_uses_only_closed_candles(self):
  x=[daybar(i,c=100+i*.03) for i in range(100)]
  x[84]=daybar(84,c=110,h=111,l=108)
  before=a.btc_regime(x,84)
  x[85]=daybar(85,c=99999)
  self.assertEqual(a.btc_regime(x,84),before)
 def test_retest_requires_prior_volume_and_no_chase(self):
  bars=[daybar(i) for i in range(50)]
  bars[45]=daybar(45,c=110,h=111,l=101,v=400)
  bars[46]=daybar(46,c=102,h=105,l=101,v=100)
  self.assertTrue(any(z[0]=="BUY1_RETEST" for z in a.three_setups(bars,46)))
  self.assertFalse(any(z[0]=="BUY1_RETEST" for z in a.three_setups(bars,45)))
  bars[45]["v"]=200
  self.assertFalse(any(z[0]=="BUY1_RETEST" for z in a.three_setups(bars,46)))
 def test_five_minute_turn_executes_next_bar_open(self):
  x=[fivemin(i) for i in range(12)]
  x[2]=fivemin(2,l=9.95)
  x[3]=fivemin(3,l=9.95)
  x[4]=fivemin(4,l=9.89,c=9.95,o=10.0,h=10.1)
  x[5]=fivemin(5,l=9.92,h=10.0,c=9.95,o=9.97)
  x[6]=fivemin(6,l=9.92,h=10.0,c=9.98,o=9.99)
  x[7]=fivemin(7,l=9.93,h=10.0,c=9.95,o=9.98)
  x[8]=fivemin(8,o=9.8,h=10.7,l=9.7,c=10.6)
  x[9]=fivemin(9,o=10.6,h=10.7,l=10.5,c=10.65)
  mark={z["t"]:dict(z) for z in x}
  turn=a.find_turn(x,mark)
  self.assertIsNotNone(turn)
  self.assertEqual(turn["ts"],x[9]["t"])
  self.assertEqual(turn["entry"],x[9]["o"])
  self.assertLess(turn["stop"],turn["low"])
  x[6]["l"]=9.2
  self.assertIsNone(a.find_turn(x,mark))
 def test_historical_targets_never_use_future_highs(self):
  bars=[daybar(i,c=100) for i in range(60)]
  bars[15]=daybar(15,c=110,h=115,l=99)
  bars[30]=daybar(30,c=111,h=125,l=99)
  self.assertIsNotNone(a.targets(bars,35,100,98))
  bars[15]=daybar(15,c=100)
  bars[30]=daybar(30,c=100)
  bars[50]=daybar(50,c=111,h=155,l=99)
  bars[55]=daybar(55,c=110,h=175,l=99)
  self.assertIsNone(a.targets(bars,35,100,98))
 def test_daily_ranking_is_past_only(self):
  self.assertEqual(len(a.ALT),16)
  self.assertNotIn("BTCUSDT",a.ALT)
  self.assertNotIn("ETHUSDT",a.ALT)
if __name__=="__main__":unittest.main()
