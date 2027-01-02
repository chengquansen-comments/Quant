"""Synthetic statement and calendar checks. No API access and no real accounts."""
import unittest
from copy import deepcopy
from . import z8_position_basis_export as export


class Capital(unittest.TestCase):
    def setUp(self):
        self.rows=[dict(day="2026-12-24",previous="2026-12-23",nav="10"),
                   dict(day="2026-12-28",previous="2026-12-24",nav="11"),
                   dict(day="2026-12-29",previous="2026-12-28",nav="10.45")]
        self.v=dict(strategy=export.h.reg.ID, registration="registration",clock=export.h.clock.CLOCK,
                    cost="main",type="strategy_net_unit_value",flow_neutral=True,net_of_costs=True,closes=self.rows)

    def make(self,v):
        return export.net_curve("2026-12-29","registration","2026-12-28",v)

    def test_after_holiday(self):
        self.assertEqual(self.make(self.v),self.rows)
        self.assertEqual(self.make(None),[dict(day="2026-12-29",previous="2026-12-28",nav="1")])

    def test_reject_bad_path(self):
        for change in [dict(cost="stress"),dict(registration="wrong"),dict(strategy="other"),
                       dict(flow_neutral=False),dict(net_of_costs=False),dict(clock="other"),
                       dict(type="account_balance"),dict(closes=self.rows[:-1]),dict(closes=self.rows[::2])]:
            with self.assertRaises(ValueError): self.make(dict(self.v,**change))
        bad=deepcopy(self.v)
        bad["closes"][-1]["previous"]="2026-12-24"
        with self.assertRaises(ValueError): self.make(bad)
