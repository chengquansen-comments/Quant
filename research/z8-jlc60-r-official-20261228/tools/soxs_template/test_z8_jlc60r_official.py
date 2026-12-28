"""Run with python -B -m unittest tools.soxs_template.test_z8_jlc60r_official."""
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import numpy as np
from . import z8_jlc60r_official as registry, z8_jlc60r_review as review


class TestJLC60R(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames=registry.read_json(registry.BUNDLE/'main-inputs.json')['frames']

    def setUp(self):
        self.frame=self.frames[0]
        self.last=dict(next_v7=self.frame['prior_core'][4:],age_cut=[0.,0.],deferred=0.,up=0)

    def test_verified_designation(self):
        rec=registry.identity()
        self.assertFalse(rec['validation']['passed'])
        self.assertEqual(rec['parameters']['spec'],registry.PARAMS)
        self.assertEqual(registry.read_json(registry.REG/'active_three_sleeve_baseline.json')['registration'],'active_jlr96.json')
        self.assertEqual(rec['parameters']['allocation_windows'],[63,252])
        self.assertEqual(rec['parameters']['counts']['signals'],29)
        self.assertFalse(rec['scope']['default_review'])
        self.assertFalse(rec['orders_enabled'])

    def test_no_target_before_close(self):
        with TemporaryDirectory()as t, patch.object(review,'BOOK',Path(t)), \
             patch.object(review.clock,'latest',return_value='2026-12-24'), \
             patch.object(review,'precheck',return_value=dict(outputs=dict(main=dict(day='2026-12-24')))):
            self.assertEqual(review.status()['state'],'waiting_first_close')
            with self.assertRaises(ValueError):review.status(strict=True)

    def test_no_targets_from_the_other_strategies(self):
        with TemporaryDirectory()as t,patch.object(review,'BOOK',Path(t)), \
             patch.object(review.clock,'latest',return_value=registry.FIRST), \
             patch.object(review,'precheck',return_value=dict(outputs=dict(main=dict(day=registry.FIRST)))):
            self.assertEqual(review.status()['state'],'independent_inputs_missing')
            with self.assertRaises(ValueError):review.status(strict=True)
            packet=dict(registration=registry.digest(registry.RECORD),strategy='Z8.JLR96@0.1.0',
                        source_end_ms=1,decision_ms=1)
            with patch.object(review,'require_clock'):
                with self.assertRaises(ValueError):review.derive(packet,None,registry.FIRST,1)

    def test_r_only(self):
        with self.assertRaisesRegex(ValueError,'本金'):
            review.close(self.frame|dict(reserve=.1,third_limit=.15,third=[.12,0.,0.,0.]),self.last,75000.)
        packet=dict(registration=registry.digest(registry.RECORD),strategy=registry.ID,
                    modules=registry.SIGNALS,stage='post_allocation_pre_age',
                    source_end_ms=1,decision_ms=1,allocation_windows=[63,126,252])
        with patch.object(review,'require_clock'):
            with self.assertRaisesRegex(ValueError,'上游组件'):
                review.derive(packet,None,registry.FIRST,1)
        with TemporaryDirectory()as t,patch.object(review,'BOOK',Path(t)):
            registry.write_frozen(Path(t)/(registry.FIRST+'.json'),dict(checksum='broken'))
            with self.assertRaisesRegex(ValueError,'断链'):review.journal()

    def test_unresolved_and_tampering(self):
        with self.assertRaises(ValueError):review.close(self.frame,self.last|dict(next_v7=[0.]*3),75000.)
        with self.assertRaises(ValueError):review.close(self.frame|dict(pending=[0.]*10+[.1]),self.last,75000.)
        with self.assertRaises(ValueError):review.close(self.frame|dict(third=[.1]*4),self.last,75000.)
        with self.assertRaises(ValueError):review.close(self.frame|dict(pre_age_core=[float('nan')]*7),self.last,75000.)
        with TemporaryDirectory() as t:
            file=Path(t)/'active.json'
            file.write_text('{}')
            with patch.object(registry,'ACTIVE',file):
                with self.assertRaises(ValueError):registry.identity()
                with self.assertRaises(ValueError):registry.designate()
            self.assertEqual(file.read_text(),'{}')

    def test_all_normal_decisions(self):
        for cost in registry.COSTS:
            rows=registry.read_json(registry.BUNDLE/f'{cost}-inputs.json')['frames']
            with np.load(registry.SOURCE/f'normal-{cost}-JLC60-R.npz')as pack:
                expected=pack['goal'];dec=pack['decision'];net=pack['conservative']
            last=self.last|dict(next_v7=rows[0]['prior_core'][4:])
            for i,r in enumerate(rows):
                out=review.close(r,last,75000.)
                self.assertFalse(out['submission_approved'])
                np.testing.assert_allclose(out['core'],expected[i],atol=1.e-9,rtol=1.e-10)
                np.testing.assert_allclose(out['state']['next_v7'],net[i,4:],atol=1.e-9,rtol=1.e-10)
                np.testing.assert_allclose([out['pressure_before'],out['pressure_after']],dec[i,1:3],atol=1.e-9)
                last=out['state']

    def test_shared_cash_ledger(self):
        for c in registry.COSTS:
            groups=[registry.rows(registry.BUNDLE/f'{c}-{s}.csv')for s in registry.SLEEVES]
            self.assertTrue(all(len(group)==1300 for group in groups))
            for triple in zip(*groups):
                self.assertEqual(len({(r['decision'],r['settlement'],r['basket'])for r in triple}),1)
                self.assertAlmostEqual(sum(float(r['net_usdt'])for r in triple),float(triple[0]['portfolio_net_usdt']),places=7)
                self.assertTrue(all(r['strategy']==registry.ID for r in triple))


if __name__=='__main__':
    unittest.main()
