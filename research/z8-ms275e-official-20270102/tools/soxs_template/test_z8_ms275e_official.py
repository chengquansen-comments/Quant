"""不访问交易所，不读旧策略私有账本。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import z8_ms275e_official as reg, z8_ms275e_review as rv, z8_official_review as selector

class Official275(unittest.TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root=Path(td.name)
        self.role=dict(strategy=reg.ID,pointer=reg.ACTIVE.name,registration=reg.digest(reg.REC),
                       runbook=reg.MANUAL.name,entry_point=reg.ENTRY)

    def test_frozen(self):
        rec=reg.identity()
        self.assertEqual(reg.pointer(rec),reg.read_json(reg.ACTIVE))
        self.assertEqual(len(rec['validation']['open_gates']),48)
        self.assertFalse(rec['qualified'] or rec['scope']['account_takeover'] or rec['orders_enabled'])
        self.assertEqual((rec['parameters']['cost'],rec['parameters']['scale']),('main',1.075))
        self.assertIsNone(selector.review_ledger(self.role,{}))

    def test_rejects_other_version_and_unbound_record(self):
        for change in (dict(strategy='Z8.MS185EM@0.1.0'),dict(registration='0'*64),
                       dict(runbook='ms185em-official-review.md')):
            with patch.object(selector,'resolve',return_value=dict(self.role,**change)), \
                 patch.object(rv.guard.source.snap.pm,'ReadOnlyPM') as client:
                with self.assertRaises(ValueError):
                    rv.capture()
                client.assert_not_called()

    def test_no_legacy_snapshots(self):
        path=self.root/'live-1.json'
        path.write_text(json.dumps(dict(strategyScope='MS185EM',registration=self.role['registration'])))
        with patch.object(rv,'HOME',self.root),patch.object(selector,'resolve',return_value=self.role), \
             patch.object(rv.clock,'latest',return_value='2026-12-31'):
            with self.assertRaises(ValueError):
                rv.snapshot(path,1)
            with self.assertRaises(ValueError):
                rv.local(reg.REC)

    def test_unbound_and_unknown_journal(self):
        with patch.object(selector,'resolve',return_value=self.role),patch.object(rv,'BOOK',self.root), \
             patch.object(rv.clock,'latest',return_value='2026-12-31'), \
             patch.object(rv,'precheck',return_value={'outputs':{'main':{'day':'2026-12-31'}}}):
            status=rv.status()
            self.assertEqual(status['independent_records'],0)
            self.assertEqual(status['state'],'independent_inputs_missing')
            self.assertFalse(status['complete'])
            with self.assertRaises(ValueError):
                rv.require_receipts()
            (self.root/'2026-12-31.json').write_text('{}')
            with self.assertRaises(ValueError):
                rv.status()

    def test_missing_upstream(self):
        with patch.object(rv,'BOOK',self.root),patch.object(rv.clock,'latest',return_value='2026-12-31'), \
             patch.object(rv,'precheck',side_effect=ValueError('缺少最新已完成决策日输入')):
            self.assertEqual(rv.status()['state'],'upstream_missing')

if __name__=='__main__':
    unittest.main()
