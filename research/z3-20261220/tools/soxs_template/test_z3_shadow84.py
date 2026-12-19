import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from . import z3_shadow84 as main,z3_shadow84_watch as w
from decimal import Decimal as D
import numpy as np
class TestShadow(unittest.TestCase):
    def setUp(self):
        self.order=dict(symbol='ETHUSDT',side='SELL',quantity='1.1',reduce_only=True,tick='0.1',lot='.1',limit='105.1',rate='.50')
        self.book=dict(bidPrice='99.9',askPrice='100',time=1000,symbol='ETHUSDT')
    def test_grades(self):
        t=dict(prior=[0,.2,.3,.1],weights=[0,.15,.35,0])
        self.assertEqual(main.grade('ETHUSDT','SELL',True,t)[1],D('.25'))
        self.assertEqual(main.grade('SOLUSDT','SELL',True,t)[1],0)
        self.assertEqual(main.grade('HYPEUSDT','SELL',True,t)[1],D('.50'))
        for sym in ('ETHUSDT','SOXSUSDT'):
            self.assertEqual(main.grade(sym,'BUY',True,t)[1],0)
        self.assertEqual(main.grade('SOXSUSDT','SELL',True,t)[1],0)
        self.assertEqual(main.grade('ETHUSDT','SELL',True,dict(t,weights=[0]*4))[0],'整仓归零')
    def test_quantity(self):
        p=main.pair(self.order,self.book,1800)
        self.assertEqual(p['shadow'],'102.6')
        self.assertEqual(D(p['original_usdt']),D('115.61'))
        self.assertEqual(D(p['shadow_usdt']),D('112.86'))
        self.assertEqual(main.pair(dict(self.order,rate='.25'),self.book,1700)['shadow'],'103.9')
        self.assertIsNone(main.pair(self.order,None,1000)['shadow'])
        for ms in [999,3001]:
            with self.assertRaises(ValueError):main.pair(self.order,self.book,ms)
        with self.assertRaises(ValueError):main.pair(self.order,dict(self.book,bidPrice='101'),2000)
        with self.assertRaises(ValueError):main.pair(dict(self.order,side='BUY'),self.book,1000)
    def test_partial(self):
        t=dict(main.pair(self.order,self.book,1800),start=0,opening=600000,end=1200000)
        next_stage=dict(t,observed=601000,original='101',shadow='100.5')
        bars=np.zeros((20,6))
        bars[4,[2,5]]=[104,40]
        bars[14,[2,5]]=[102,200]
        v=w.simulate(t,next_stage,bars,'shadow',.01)
        self.assertEqual(D(v['stages'][1]['requested']),D('.7'))
        self.assertEqual(D(v['filled']),D('1.1'))
        self.assertEqual(D(w.simulate(t,next_stage,bars,'original',.01)['left']),0)
        self.assertIsNone(w.simulate(t,dict(book_valid=False),bars,'shadow',.01))
        self.assertEqual(D(w.simulate(dict(t,opening=None),None,bars,'shadow',.01)['left']),D('.7'))
    def test_log(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(main,'JOURNAL',Path(folder)),patch.object(main,'RECORD',Path(__file__)):
            main.append('test','a',dict(x=1));main.append('test','a',dict(x=1))
            self.assertEqual(len(main.read_events()),1)
            with self.assertRaises(ValueError):main.append('test','a',dict(x=2))
            main.append('test','b',dict(x=2))
            (Path(folder)/'00000001.json').write_text('{}')
            with self.assertRaises(ValueError):main.read_events()
    def test_cycle(self):
        day='2026-12-14'
        _,start,end=main.q.periods('crypto',main.date.fromisoformat(day))
        opening=main.q.crypto_reprice_at(start,end)
        self.assertTrue(start<opening<end)
        target=dict(day=day,weights=[0,.1,.1,.2],prior=[0,.2,.1,.2])
        order=dict(self.order,signal_date=day,open_limit='104',anchor='103',reason='目标下调',start=start,end=end,opening=opening,rate='.25')
        key=day+'/ETHUSDT'
        clock=[start-600000]
        bars=np.zeros((1440,6));bars[:,0]=bars[:,3]=100.
        bars[5,[2,5]]=[104,40]
        bars[-10,[2,5]]=[105,400]
        def fresh(o,offset):return main.pair(o,dict(self.book,time=clock[0]),clock[0])
        def lookup(client,sym,oid):return dict(symbol=sym,side='SELL',orderId=oid,timeInForce='GTX',time=start+1000,updateTime=start+5000,status='FILLED',price='105.1',origQty='1.1',executedQty='1.1',cumQuote='115.61')
        with tempfile.TemporaryDirectory() as folder,patch.object(main,'JOURNAL',Path(folder)/'events'),patch.object(main,'RECORD',Path(__file__)),patch.object(w,'PRIVATE',Path(folder)),patch.object(w,'verify',return_value={'selected_at':day,'strategy':main.STRATEGY}),patch.object(w,'now',side_effect=lambda:clock[0]),patch.object(main,'now',side_effect=lambda:clock[0]),patch.object(w,'proxy'),patch.object(w,'clock_offset',return_value=0),patch.object(w,'snapshot',side_effect=fresh),patch.object(w.real,'klines',return_value=bars),patch.object(w.real,'sync',return_value=None),patch.object(w.real,'lookup',side_effect=lookup):
            main.append('review','one',dict(target=target,quotes=[order],account_ms=clock[0]))
            clock[0]=start+100
            self.assertEqual(w.observe('first')['valid'],1)
            self.assertEqual(w.observe('first')['count'],0)
            clock[0]=opening+100
            self.assertEqual(w.observe('opening')['valid'],1)
            clock[0]=end+61000
            self.assertEqual(len(w.settle()),1)
            self.assertEqual(w.settle(),[])
            self.assertEqual(w.status()['paired'],0)
            with self.assertRaises(ValueError):w.reconcile({key:['1','1']})
            w.reconcile({key:['1']})
            self.assertEqual(w.status()['paired'],1)
            self.assertEqual(w.reconcile(),[])
            self.assertEqual(w.status()['records'][key]['actual']['cum_quote'],'115.61')
    def test_patch(self):
        self.assertEqual(w.schedule([], 'first', 1),{})
        with self.assertRaises(ValueError):w.schedule([], 'trade', 1)
        self.assertEqual(main.q.crypto_reprice_at(*main.q.periods('crypto',main.date(2026,12,18))[1:]),None)
if __name__=='__main__':unittest.main()
