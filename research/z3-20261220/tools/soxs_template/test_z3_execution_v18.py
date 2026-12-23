"""Offline checks only. No account or real-order endpoint is used."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from . import z3_execution_v18 as v, z3_priorityflip as frozen
from decimal import Decimal as D

class TestV18(unittest.TestCase):
    def setUp(self):
        self.target=dict(day='2026-12-22',previous='2026-12-21',
                         prior=[0,.2,.3,.2],weights=[0,.25,.27,.2])
        self.buy=dict(symbol='ETHUSDT',quantity='2',lot='.01',tick='.1',limit='99.4',
                      rate='0',reduce_only=False,side='BUY',anchor='100')
        self.book=dict(symbol='ETHUSDT',bidPrice='100.1',askPrice='100.2',time=1000)

    def test_categories(self):
        o=self.buy
        self.assertEqual(v.classify(dict(o,position_quantity='0'),self.target),'首次建仓')
        self.assertEqual(v.classify(dict(o,position_quantity='.1'),self.target),'主动加仓')
        self.assertEqual(v.classify(dict(o,symbol='HYPEUSDT',position_quantity='2'),self.target),'漂移补仓')
        for q in [None,-1,'NaN']:
            with self.assertRaises((ValueError,ArithmeticError)):
                v.classify(dict(o,position_quantity=q),self.target)
        with self.assertRaises(ValueError):v.classify(o,self.target)
        with self.assertRaises(ValueError):v.classify(dict(o,symbol='BTCUSDT',position_quantity=0),self.target)

    def test_rounding_and_market(self):
        row=v.sh.pair(self.buy,self.book,1100)
        ctx=dict(category='首次建仓',slow_limit='98.5')
        a=v.price(row,ctx)
        self.assertEqual(D(a['v18']),D('98.5'))
        self.assertEqual(D(a['v18_usdt']),197)
        self.assertEqual(D(v.price(row,dict(category='主动加仓'))['v18']),D('99.7'))
        self.assertEqual(D(v.price(row,dict(category='漂移补仓'))['v18']),D('99.4'))
        self.assertIsNone(v.price(row,dict(category='首次建仓'))['v18'])
        self.assertIsNone(v.price(row,dict(ctx,minimum='200'))['v18'])
        self.assertIsNone(v.price(v.sh.pair(self.buy,None,0),ctx)['v18'])
        with self.assertRaises(ValueError):v.price(dict(row,observed=3100),ctx)
        with self.assertRaises(ValueError):v.price(row,ctx,'2.1')
        low=v.sh.pair(self.buy,dict(self.book,bidPrice='97.3',askPrice='97.4'),1001)
        self.assertEqual(D(v.price(low,ctx)['v18']),D('97.3'))

    def test_sell_and_v7(self):
        for symbol,weight,rate in [('ETHUSDT',0,'.5'),('SOLUSDT',.27,'.25'),('HYPEUSDT',.2,'0')]:
            o=dict(self.buy,symbol=symbol,side='SELL',reduce_only=True,limit='102.2',rate=rate)
            target=dict(self.target,weights=[0,0,.27,.2])
            row=v.sh.pair(o,dict(self.book,symbol=symbol),1002)
            self.assertEqual(v.sh.grade(symbol,'SELL',True,target)[1],D(rate))
            self.assertEqual(v.price(row,dict(category=v.classify(o,target)))['v18'],row['shadow'])
        o=dict(self.buy,symbol='SOXLUSDT')
        row=v.sh.pair(o,dict(self.book,symbol=o['symbol']),1002)
        self.assertEqual(v.price(row,dict(category=v.classify(o,self.target)))['v18'],row['original'])

    def test_frozen_price_parity_at_identical_boundaries(self):
        # Stage open +/- one tick is the historical passive boundary.
        for first,depth in [(True,.006),(False,.005)]:
            for op in [96.3,101.1,104.5]:
                for typ,cat in [('first','首次建仓'),('raise','主动加仓'),('drift','漂移补仓')]:
                    tick=D('.1')
                    raw=v.q.limit_for('BUY',D('100'),tick,D(str(depth)))
                    book=dict(self.book,bidPrice=str(D(str(op))-tick),askPrice=str(op))
                    row=v.sh.pair(dict(self.buy,limit=str(raw)),book,1100)
                    for sigma in [.001,.025,.05,.12]:
                        spread=D(str(max(.001,min(.02,.30*sigma))))
                        ctx=dict(category=cat,slow_limit=str(v.q.limit_for('BUY',D(100),tick,spread)))
                        expected=frozen.choose(v.ID,1,False,first,False,False,100.,op,True,depth,.1,typ,1.,sigma,0.)
                        self.assertAlmostEqual(float(v.price(row,ctx)['v18']),expected)

    def test_paired_review_and_opening(self):
        date=self.target['day'];start=v.q.periods('crypto',v.date.fromisoformat(date))[1]
        opening=v.q.crypto_reprice_at(start,start+v.q.DAY)
        stamp=start-600000
        o=dict(self.buy,position_quantity='0',signal_date=date)
        ctx=dict(day=date,account_ms=stamp,reconciled=True,orders=[o])
        spec=dict(symbol=o['symbol'],status='TRADING',filters=[
            dict(filterType='PRICE_FILTER',tickSize='.1'),
            dict(filterType='LOT_SIZE',stepSize='.01',minQty='.01')])
        fake=lambda order,offset=0:v.sh.pair(order,dict(self.book,time=v.sh.now()),v.sh.now())
        with tempfile.TemporaryDirectory() as root,patch.object(v.sh,'JOURNAL',Path(root)),patch.object(v.sh,'RECORD',Path(__file__)),patch.object(v,'verify',return_value={'selected_at':'test','strategy':v.ID}),patch.object(v.sh,'targets',return_value=self.target),patch.object(v.sh,'latest_completed',return_value=date),patch.object(v.sh,'proxy'),patch.object(v.sh,'clock_offset',return_value=0),patch.object(v.sh,'snapshot',side_effect=fake),patch.object(v.sh,'public',return_value={'symbols':[spec]}),patch.object(v.q,'signal_anchor',return_value=D('100')),patch.object(v.q,'daily_ranges',return_value=[(110,100)]*3),patch.object(v.sh,'now',return_value=stamp) as clock:
            review=v.plan(ctx)['value']
            self.assertEqual(len(review['quotes']),1)
            view=review['quotes'][0]
            self.assertLess(D(view['v18']),D(view['original']))
            self.assertFalse(view['orders_enabled'])
            key=date+'/ETHUSDT'
            first=v.watch.schedule(v.sh.read_events(),'first',start)[key]
            clock.return_value=start
            v.sh.append('first',key,fake(first))
            self.assertEqual(v.status()['records'][key]['quotes']['first']['v18'],view['v18'])
            clock.return_value=opening
            op=v.watch.schedule(v.sh.read_events(),'opening',opening)[key]
            v.sh.append('opening',key,fake(op))
            self.assertIsNone(v.status()['records'][key]['quotes']['opening']['quantity'])
            order=dict(o,original_quantity='2',executed_quantity='.75',price='96',verified_original=True,
                       status='PARTIALLY_FILLED',time_in_force='GTX',order_id='test',
                       submitted_at=datetime.fromtimestamp(start/1000,v.q.UTC).isoformat())
            row=v.working(dict(account_ms=opening,order=order))
            self.assertEqual(row['reprice_quantity'],'1.25')
            self.assertEqual(D(row['reprice_usdt']),D(row['v18'])*D('1.25'))
            self.assertEqual(v.working(dict(account_ms=opening,order=dict(order,executed_quantity='2')))['reprice_quantity'],'0')
            clock.return_value=opening+1000
            self.assertEqual(v.working(dict(account_ms=opening,order=dict(order,price=row['v18'])))['reprice_quantity'],'0')
            with self.assertRaises(ValueError):v.working(dict(account_ms=opening,order=dict(order,verified_original=False)))
            self.assertIsNone(v.staged(key,[r for r in v.sh.read_events() if r['kind']!='v18.plan']))
            np=v.sh.real.np
            bars=np.zeros((1440,6))
            bars[5,[1,4]]=[97.,50.]
            bars[1000,[1,4]]=[97.,200.]
            digest=v.sh.textsha(bars.tobytes())
            with patch.object(v.sh,'PRIVATE',Path(root)):
                (Path(root)/'bars').mkdir()
                np.save(Path(root)/'bars'/(digest+'.npy'),bars)
                v.sh.append('settle',key,dict(bars_sha256=digest))
                rec=v.status()['records'][key]
                self.assertIsNone(rec['actual'])
                self.assertEqual(D(rec['simulated']['main']['filled']),2)
                self.assertEqual(D(rec['simulated']['main']['stages'][1]['requested']),D('1.5'))
                self.assertEqual(D(rec['simulated']['stress']['left']),D('.75'))

    def test_tamper_detection(self):
        with tempfile.TemporaryDirectory() as folder:
            rec=Path(folder)/'policy.json'
            active=Path(folder)/'active.json'
            with patch.object(v,'RECORD',rec),patch.object(v,'ACTIVE',active):
                rec.write_text('{}',encoding='utf8')
                active.write_bytes(v.canonical(v.pointer()))
                rec.write_text('{"orders_enabled":true}',encoding='utf8')
                with self.assertRaisesRegex(ValueError,'摘要'):v.verify()

if __name__=='__main__':unittest.main()
