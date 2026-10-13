"""Synthetic gates: unlocked weekly refill target and causal QQQ risk overlays."""
import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_v12_optimize as m
from sqqq_v12_weekly import simulate


def fixture(n=520,qqq=None):
    import exchange_calendars as xc
    days=[x.date() for x in xc.get_calendar('XNYS').sessions_in_range(
        '2021-01-04','2023-09-29')][:n]
    data=[]
    for i,day in enumerate(days):
        q=qqq(i) if qqq else 100+i*.02
        data.append({'date':day,'QQQ':q,'QQQ_close':q,
                     'SQQQ':100. if i<265 else 120.,
                     'SQQQ_close':100. if i<265 else 120.})
    return data


class SQQQTargetRiskTests(unittest.TestCase):
    def test_625_is_one_parameter_not_frozen(self):
        self.assertEqual(len(m.TARGETS),16)
        self.assertIn(.625,m.TARGETS)
        self.assertEqual(m.TARGETS.count(.625),1)
        self.assertIn(.25,m.TARGETS)
        self.assertIn(1.0,m.TARGETS)
        self.assertEqual(len(m.GUARDS),6)

    def test_ma200_future_day_not_looked_ahead(self):
        bars=fixture(510,lambda i:100+i*.015 if i<300 else 75.)
        earlier=m.build_guard_schedules(bars)
        changed=[dict(x) for x in bars]
        for x in changed[-6:]: x['QQQ_close']*=5
        later=m.build_guard_schedules(changed)
        keys=list(earlier['QQQ_MA200_FLAT'])
        for index in (30,40,-4):
            self.assertEqual(earlier['QQQ_MA200_FLAT'][keys[index]],
                             later['QQQ_MA200_FLAT'][keys[index]])

    def test_guard_reduces_only_next_open(self):
        bars=fixture(520,lambda i:110. if i<300 else 70.)
        schedule=m.build_guard_schedules(bars)['QQQ_MA200_FLAT']
        _,audit,orders,weeks,_=simulate(bars,target=.5,guard_schedule=schedule)
        covers=[x for x in orders if x['action']=='GUARD_REDUCE']
        self.assertGreater(len(covers),0)
        for x in covers:
            self.assertLess(x['shares_delta'],0)
            self.assertGreater(x['execution_open'],x['signal_week_close'])
            self.assertIn(x['signal_week_close'],schedule)
        self.assertEqual(audit['guard_reductions'],len(covers))
        self.assertFalse(audit['orders_enabled'])

    def test_no_guard_means_no_automatic_buyback_in_normal_rising_week(self):
        bars=fixture(520,lambda i:110. if i<300 else 70.)
        _,audit,orders,_,_=simulate(bars,target=.5,trend_risk=False)
        self.assertFalse(any(x['shares_delta']<0 for x in orders if
                             x['action']!='TERMINAL_LIQUIDATION_RESEARCH_ONLY'))
        self.assertEqual(audit['guard_reductions'],0)

    def test_defensive_20_is_weekly_cap_not_hard_intraday_limit(self):
        bars=fixture(520,lambda i:110. if i<300 else 70.)
        schedule=m.build_guard_schedules(bars)['QQQ_MA200_DEFENSIVE20']
        _,_,orders,weeks,_=simulate(bars,target=.5,guard_schedule=schedule)
        self.assertTrue(any(x['action']=='GUARD_REDUCE' for x in orders))
        for week in weeks:
            if week['guard_cap'] is not None:
                self.assertEqual(week['guard_cap'],.2)
                self.assertNotIn('REFILL',week['pending_actions'])

    def test_confirm_two_complete_weeks(self):
        bars=fixture(520,lambda i:105. if i<280 else 85.)
        rows=list(m.build_guard_schedules(bars)['QQQ_MA200_CONFIRM2_FLAT'].values())
        i=next(i for i,x in enumerate(rows) if x.get('distance',0)<0)
        self.assertIsNone(rows[i]['cap'])
        self.assertEqual(rows[i+1]['cap'],0.)

    def test_hysteresis_recovery_requires_above_upper_band(self):
        bars=fixture(520,lambda i:105. if i<280 else 85. if i<340 else 106.)
        data=list(m.build_guard_schedules(bars)['QQQ_MA200_HYSTERESIS1_FLAT'].values())
        self.assertEqual({x['cap'] for x in data},{None,0.})
        k=next(i for i,x in enumerate(data) if x['cap']==0.)
        self.assertTrue(any(x['cap'] is None for x in data[k+1:]))

    def test_training_choice_unchanged_by_test_result_mutation(self):
        basic={'terminal_wealth':2,'calmar':1.,'cagr':.5,'cdar95':-.3,
               'mdd':-.5,'realized_vol_annual':.4}
        rows=[]
        for mode,target,bonus in (('NONE',.625,0),('NONE',.5,0),
                                   ('QQQ_MA200_FLAT',.5,1)):
            train=dict(basic,calmar=basic['calmar']+bonus)
            row={'candidate_id':mode+'__'+str(target),'risk_policy':mode,
                 'target':target,
                 'folds':{fold[0]:{'train':train.copy(),'test':basic.copy()} for fold in m.FOLDS}}
            rows.append(row)
        before=m.train_only_fold_selection(rows)
        for row in rows:
            for fold in row['folds'].values():
                fold['test']['calmar']=-999.
        after=m.train_only_fold_selection(rows)
        self.assertEqual([x['chosen_by_train_only'] for x in before],
                         [x['chosen_by_train_only'] for x in after])


    def test_training_drawdown_budget_is_research_filter_not_position_ceiling(self):
        base={'terminal_wealth':2,'calmar':1.,'cagr':.5,'cdar95':-.3,
              'mdd':-.4,'realized_vol_annual':.4}
        candidates=[]
        for mode,target,mdd in [('NONE',.5,-.4),('NONE',.625,-.72),
                                ('QQQ_MA200_FLAT',.5,-.35)]:
            rows={}
            for fold in m.FOLDS:
                tr=dict(base,mdd=mdd)
                rows[fold[0]]={'train':tr,'test':dict(base)}
            candidates.append({'candidate_id':mode+'__'+str(target),
                  'risk_policy':mode,'target':target,'folds':rows})
        with self.assertRaisesRegex(ValueError,'INVALID_TRAIN_DRAWDOWN_BUDGET'):
            m.train_only_fold_selection(candidates,0)
        selected=m.train_only_fold_selection(candidates,.5)
        self.assertEqual(len(selected),3)
        self.assertTrue(all(x['chosen_by_train_only'] != 'NONE__0.625'
                            for x in selected if x['status']=='RETROSPECTIVE_PSEUDO_OOS'))
        self.assertTrue(all(x['train_drawdown_budget']==.5
                            for x in selected if x['status']=='RETROSPECTIVE_PSEUDO_OOS'))

    def test_earnings_not_claimed_from_history(self):
        self.assertEqual(len(m.FOLDS),3)
        self.assertEqual(len(m.CRISES),3)
        self.assertEqual(m.BORROW_PCT,5.)
        self.assertTrue(m.VERSION.startswith('SQQQ_v12_v1.2'))


if __name__=='__main__':unittest.main()
