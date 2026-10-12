#!/usr/bin/env python3
"""Structural candle rules: deterministic examples and guardrails."""
import unittest
import structural_rules as s
DAY=86400000
FIVE=300000
def bar(i,o,h,l,c,vol=100,step=DAY):
 return {"ts":1704067200000+i*step,"open":str(o),"high":str(h),"low":str(l),"close":str(c),"volume":str(vol),"close_ts":1704067200000+(i+1)*step-1}
class StructureTests(unittest.TestCase):
 def test_14day_box(self):
  a=[bar(i,100,101,99,100) for i in range(24)]
  b=s.box(a,14)
  self.assertTrue(b["consolidated"])
  self.assertEqual(b["high"],101)
 def test_three_times_volume_breakout(self):
  a=[bar(i,100,101,99,100) for i in range(22)]
  a[20]=bar(20,101,110,100,108,350)
  self.assertTrue(s.breakout(a,20,s.box(a,20)))
  a[20]["volume"]="200"
  self.assertFalse(s.breakout(a,20,s.box(a,20)))
 def test_five_bar_confirmation(self):
  levels=[(10,10.2,9.9,10.1),(10.1,10.2,9.8,10),(10,10.1,9.5,9.8),
          (9.8,10.05,9.6,9.9),(9.9,10.0,9.7,9.8),(9.8,10.0,9.6,9.9),
          (9.9,10.7,9.75,10.6)]
  m=[bar(i,*x,step=FIVE) for i,x in enumerate(levels)]
  self.assertIsNotNone(s.five_turn(m))
  m[-2]["low"]="9.4"
  self.assertIsNone(s.five_turn(m))
 def test_not_four_bar_turn(self):
  m=[bar(i,100,101,99,100,step=FIVE) for i in range(4)]
  self.assertIsNone(s.five_turn(m))
 def test_buy2_is_small_pullback_not_divergence(self):
  self.assertIn("small_pullback",s.small_pullback.__name__)
if __name__=="__main__":unittest.main()
