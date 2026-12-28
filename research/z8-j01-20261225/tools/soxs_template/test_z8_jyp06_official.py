"""Read-only designation, handoff, separation and refusal tests. Never place an order."""
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from . import z8_jyp06_official as reg, z8_jyp06_review as rev
from tools.data_center.storage import canonical


class TestOfficial(unittest.TestCase):
    def setUp(self):
        s=ExitStack()
        self.addCleanup(s.close)
        tmp=Path(s.enter_context(tempfile.TemporaryDirectory()))
        self.tmp=tmp
        for key,name in [('REG',''),('ACTIVE','active_jyp06.json'),('RECORD','JYP06-v0.1.0.json'),
                         ('PAIR','active_parallel_reviews.json'),('Z3','active_z3.json')]:
            s.enter_context(patch.object(reg,key,tmp/name))
        s.enter_context(patch.object(rev,'RECORD',reg.RECORD))
        s.enter_context(patch.object(rev,'HOME',tmp/'private'))
        s.enter_context(patch.object(rev,'BOOK',tmp/'private'/'official-v1'))
        z=tmp/'Z3.73-20-v0.1.0.json'
        z.write_bytes(canonical(dict(strategy=reg.Z3_ID,read_only=True,status=reg.STATUS,orders_enabled=False)))
        reg.Z3.write_bytes(canonical(dict(strategy=reg.Z3_ID,record=z.name,read_only=True,
                                         orders_enabled=False,sha256=reg.digest(z))))
        s.enter_context(patch.object(reg,'configuration',return_value=dict(strategy=reg.ID,status=reg.STATUS,
                                                      validation=dict(through='2026-12-10'))))
        s.enter_context(patch.object(rev,'precheck',return_value={'outputs':{'main':{'day':'2026-12-24'}}}))
        s.enter_context(patch.object(rev.clock,'latest',return_value='2026-12-24'))
        s.enter_context(patch.object(rev.account.v18,'verify'))
        s.enter_context(patch.object(rev.clock,'targets',return_value={'day':'2026-12-24','weights':[1]}))

    def test_registration_is_independent_and_idempotent(self):
        z=reg.Z3.read_bytes()
        a=reg.designate()
        self.assertEqual(a,reg.designate())
        self.assertEqual(reg.Z3.read_bytes(),z)
        self.assertEqual(a['peers'],[reg.Z3_ID,reg.ID])
        self.assertFalse(a['orders_enabled'] or a['qualified'] or a['complete'])
        self.assertFalse(reg.read_json(reg.PAIR)['merge_orders'])
        self.assertIsNone(reg.read_json(reg.PAIR)['capital_split'])

    def test_frozen_records_cannot_be_replaced(self):
        reg.PAIR.write_bytes(b'{}')
        with self.assertRaises(ValueError):reg.designate()
        self.assertFalse(reg.ACTIVE.exists() or reg.RECORD.exists())

    def test_modified_pointer_fails(self):
        reg.designate()
        reg.ACTIVE.write_bytes(canonical(dict(reg.pointer(),orders_enabled=True)))
        with self.assertRaises(ValueError):reg.verify()

    def test_corrupt_paired_index_fails(self):
        reg.designate()
        reg.PAIR.write_bytes(canonical(dict(reg.parallel(),merge_orders=True)))
        with self.assertRaises(ValueError):reg.verify(pair=True)

    def test_missing_does_not_substitute(self):
        reg.designate()
        state=reg.verify(pair=True)
        self.assertFalse(state['comparable'])
        self.assertIsNone(state['JYP06']['current'])
        self.assertIsNone(state['Z3']['targets'])
        with self.assertRaises(ValueError):rev.status(strict=True)

    def test_missing_upstream_exposes_gap(self):
        reg.designate()
        with patch.object(rev,'precheck',side_effect=ValueError('缺少最新已完成决策日输入')), \
                patch.object(rev.clock,'latest',return_value=reg.FIRST):
            state=reg.verify(pair=True)
        self.assertFalse(state['Z3']['complete'])
        self.assertEqual(state['JYP06']['state'],'upstream_missing')

    def test_different_clock_or_day_rejected(self):
        with self.assertRaises(ValueError):rev.require_clock(reg.FIRST,dict(day=reg.FIRST,clock='old'))
        with self.assertRaises(ValueError):rev.require_clock(reg.FIRST,dict(day='2026-12-24',clock=reg.CLOCK))

    def test_private_source_only(self):
        rev.HOME.mkdir()
        with self.assertRaises(ValueError):rev.private_file(reg.Z3)

    def frame(self):
        return dict(strategy=reg.ID,cost='main',day=reg.FIRST,modules=rev.SLEEVES,
                    stage='post_allocation_pre_age',reconciled=True,assets=list(rev.account.ASSETS),
                    pre_age_core=[.25,.08,.03,.02,-.75,.4,0.],prior_core=[.3,.1,.1,.1,-.5,.25,0.],
                    inventory_age=[1]*6+[0],reserve=0.,third=[0.]*6,third_limit=0.,
                    account=dict(equity=75000.,held=[22500.,7500.,7500.,7500.,-37500.,18750.]+[0.]*7,
                                 pending=[0.]*13))

    def test_other_version_or_complete_target_not_accepted(self):
        for change in [dict(strategy=reg.Z3_ID),dict(strategy='Z8.JYP10@0.1.0'),
                       dict(modules=[]),dict(target=[1]),dict(reconciled=False),dict(cost='stress')]:
            with self.assertRaises(ValueError):rev.ratios(dict(self.frame(),**change))

    def test_third_old_and_pending(self):
        f=self.frame()
        f['account']['held'][7]=1000.
        with self.assertRaises(ValueError):rev.ratios(f)
        f['reserve']=.1
        f['account']['pending'][7]=1000.
        with self.assertRaises(ValueError):rev.ratios(f)

    def test_price_and_inventory_constraints(self):
        f=self.frame()
        for change in [dict(pre_age_core=[float('nan')]*7),dict(inventory_age=[1]*7),
                       dict(prior_core=[1]*6),dict(pre_age_core=[1]*7)]:
            with self.assertRaises(ValueError):rev.ratios(dict(f,**change))

    def test_sealed_handoff_and_tamper(self):
        reg.designate()
        rev.HOME.mkdir()
        snap=rev.HOME/'snapshot.json'
        src=self.tmp/(reg.FIRST+'.json')
        src.write_bytes(b'{}')
        cut=rev.clock.times(reg.FIRST)[2]
        snap.write_bytes(canonical(dict(asof=cut+1,end=cut+2)))
        request=rev.HOME/'input.json'
        fields=self.frame()
        account=fields.pop('account')
        fields.update(clock=reg.CLOCK,source_end_ms=cut,decision_ms=cut,inventory_asof=cut+2,
                      parent=reg.digest(reg.RECORD),upstream=reg.digest(src),
                      snapshot=snap.name,snapshot_sha256=reg.digest(snap),
                      initial_state=dict(day='2026-12-24',strategy=reg.ID,verified=True,
                                         state=dict(age_cut=[0.,0.],hair=0.,sign=0,deferred=0.,up=0)))
        request.write_bytes(canonical(fields))
        with patch.object(rev.clock,'HOME',self.tmp),patch.object(rev.clock,'latest',return_value=reg.FIRST), \
             patch.object(rev.account,'now',return_value=cut+3),patch.object(rev.account,'inventory',return_value=account), \
             patch.object(rev,'precheck',return_value={'outputs':{'main':{'day':reg.FIRST}}}):
            rev.append(request)
            self.assertEqual(rev.status(strict=True)['current']['day'],reg.FIRST)
            with self.assertRaises(ValueError):rev.append(request)
            snap.write_bytes(b'{}')
            with self.assertRaises(ValueError):rev.journal()

    def test_frozen_valve_never_forces_old_v7_sales(self):
        f=self.frame()
        s=dict(age_cut=[0.,0.],hair=0.,sign=0,deferred=0.,up=0)
        a=rev.calculate(f,s)
        self.assertGreater(a['pressure_before'],.9)
        self.assertLess(a['pressure_after'],a['pressure_before'])
        self.assertFalse(a['submission_approved'])
        self.assertGreaterEqual(abs(a['core'][4]),.50)
        self.assertGreaterEqual(a['core'][5],.25)
        self.assertEqual(a,rev.calculate(f,s))


if __name__=='__main__':
    unittest.main()

