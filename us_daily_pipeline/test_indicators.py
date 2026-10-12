"""Indicator tests confirm exact window boundaries and explicit parameters."""
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import indicators as i

class IndicatorsTests(unittest.TestCase):
    def test_prior_extreme_excludes_current_bar(self):
        self.assertEqual(i.previous_high([1,2,100],2),[None,None,2.0])
        self.assertEqual(i.previous_low([7,5,1],2),[None,None,5.0])
    def test_sma_seed_and_ema(self):
        self.assertEqual(i.sma([1,2,3,4],3),[None,None,2.0,3.0])
        self.assertEqual(i.ema([1,2,3,4],3),[None,None,2.0,3.0])
    def test_rsi_bounds(self):
        up=i.rsi_wilder(list(range(20)),14)
        self.assertEqual(up[14],100.0)
        down=i.rsi_wilder(list(range(20,0,-1)),14)
        self.assertEqual(down[14],0.0)
        self.assertEqual(i.rsi_wilder([5]*20,14)[14],50.0)
    def test_bollinger_no_lookahead(self):
        b=i.bollinger([1,1,1,50],3,2)
        self.assertEqual(b[2],(1.0,1.0,1.0))
        self.assertIsNotNone(b[3][0])
    def test_macd_has_unavailable_warmup(self):
        line,signal,hist=i.macd(list(range(1,50)),5,10,4)
        self.assertIsNone(line[8])
        self.assertIsNotNone(line[9])
        self.assertIsNone(signal[11])
        self.assertIsNotNone(signal[12])
        self.assertIsNone(hist[11])
    def test_fibonacci_requires_explicit_ratios(self):
        self.assertEqual(i.fibonacci_retracement(0,100,[0.5,0.618]),{0.5:50,0.618:38.2})
        with self.assertRaises(ValueError):
            i.fibonacci_retracement(0,100,[1.2])
    def test_invalid_period_rejected(self):
        with self.assertRaises(ValueError):i.sma([1,2],0)
        with self.assertRaises(ValueError):i.macd([1,2],10,5,3)

if __name__=="__main__":
    unittest.main()
