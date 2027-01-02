from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import hashlib
import unittest

from .daily import ZONE, take_request
from .status import verify_now
from .fees import canonical
from .current import transition


class ClockTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.p = Path(work.name)
        self.ms = int(datetime(2027, 1, 2, 12, 0, tzinfo=ZONE).timestamp() * 1000)
        self.request(self.ms)

    def request(self, t, enabled=False):
        (self.p / f"request-{t}.json").write_bytes(
            canonical(dict(requested_ms=t, orders_enabled=enabled))
        )

    def test_once(self):
        self.assertEqual(take_request(self.p, self.ms), self.ms)
        self.assertIsNone(take_request(self.p, self.ms))

    def test_expired(self):
        self.assertIsNone(take_request(self.p, self.ms + 90001))

    def test_future(self):
        with self.assertRaises(ValueError):
            take_request(self.p, self.ms - 1)

    def test_no_permission(self):
        self.request(self.ms, True)
        with self.assertRaises(ValueError):
            take_request(self.p, self.ms)

    def test_overlapping_jobs(self):
        self.request(self.ms - 5)
        with self.assertRaises(ValueError):
            take_request(self.p, self.ms)

    def test_verify_job(self):
        t = self.ms
        take_request(self.p, t + 500)
        body = canonical(
            dict(
                requested_ms=t,
                status="RECORDED",
                kind="task_now",
                orders_enabled=False,
                trigger_ms=t + 500,
                start_ms=t + 501,
                end_ms=t + 900,
            )
        )
        f = self.p / f"result-{t}.json"
        f.write_bytes(body)
        task = self.p / f"scheduler-{t}.json"
        task.write_bytes(
            canonical(
                dict(
                    task="QuantSaaS-MS275E-ReadOnly-Observer",
                    exit_code=0,
                    start_ms=t,
                    requested_ms=t,
                    proof=hashlib.sha256(body).hexdigest(),
                )
            )
        )
        self.assertEqual(verify_now(task)["trigger_ms"], t + 500)
        f.write_bytes(body + b" ")
        with self.assertRaises(ValueError):
            verify_now(task)


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(
            start=1,
            end=50,
            server_offset=0,
            missing=False,
            fills=[],
            orders=[
                dict(
                    symbol="ETHUSDT",
                    orderId=1,
                    clientOrderId="a",
                    time=10,
                    positionSide="BOTH",
                    price="2000",
                    side="SELL",
                    origQty="1",
                    executedQty="0",
                    cumQuote="0",
                    status="NEW",
                )
            ],
        )
        self.b = deepcopy(self.a)
        self.b["end"] = 80
        self.b["fills"] = [
            dict(
                symbol="ETHUSDT",
                orderId=1,
                id=55,
                time=60,
                price="2000",
                qty="0.4",
                quoteQty="800",
                side="SELL",
            )
        ]
        self.b["orders"][0].update(status="PARTIALLY_FILLED", executedQty="0.4", cumQuote="800")
        self.p = {"ETHUSDT": "1"}
        self.q = {"ETHUSDT": "0.6"}

    def test_actual_fill_and_no_double_count(self):
        report = transition(self.a, self.b, self.p, self.q)
        self.assertEqual(report["incremental_trades"], 1)
        self.assertEqual(report["incremental_usdt"], "800")
        self.assertEqual(report["total_open"], "1200.0")
        later = deepcopy(self.b)
        later["end"] = 90
        later["orders"][0]["status"] = "CANCELED"
        done = transition(self.b, later, self.q, self.q)
        self.assertEqual(done["incremental_trades"], 0)
        self.assertEqual(done["total_open"], "0")
        self.assertEqual(done["orders"][0]["unfilled"], "0.6")

    def test_orphan(self):
        self.b["fills"][0]["orderId"] = 3
        with self.assertRaises(ValueError):
            transition(self.a, self.b, self.p, self.q)

    def test_duplicate(self):
        self.b["fills"] *= 2
        with self.assertRaises(ValueError):
            transition(self.a, self.b, self.p, self.q)

    def test_rewritten(self):
        self.b["orders"][0]["side"] = "BUY"
        with self.assertRaises(ValueError):
            transition(self.a, self.b, self.p, self.q)

    def test_lost_fill(self):
        later = deepcopy(self.b)
        later.update(end=90, fills=[])
        with self.assertRaises(ValueError):
            transition(self.b, later, self.q, self.q)

    def test_position(self):
        with self.assertRaises(ValueError):
            transition(self.a, self.b, self.p, self.p)

    def test_missing_page(self):
        self.a["missing"] = True
        with self.assertRaises(ValueError):
            transition(self.a, self.b, self.p, self.q)


class InputDigestTests(unittest.TestCase):
    def test_ignore_log_not_receipt(self):
        from scripts.portfolio_live_loop import run
        from unittest.mock import patch

        with TemporaryDirectory() as temp, patch.object(run, "HOME", Path(temp)):
            folder = Path(temp) / "bridge" / "now"
            folder.mkdir(parents=True)
            key = run.observation_digest()
            (folder / "check-current.log").write_bytes(b"progress")
            self.assertEqual(run.observation_digest(), key)
            for name in ("request-1.json", "claim-1", "result-1.json", "scheduler-1.json"):
                (folder / name).write_bytes(b"change")
                changed = run.observation_digest()
                self.assertNotEqual(changed, key)
                key = changed


class PublicClockTests(unittest.TestCase):
    def test_zero_query_and_checked_fallback(self):
        from .agent import public_clock
        from unittest.mock import Mock

        seen = []

        def request(url, **kw):
            seen.append(url)
            self.assertNotIn("?", url)
            self.assertNotIn("params", kw)
            self.assertFalse(kw["allow_redirects"])
            response = Mock(status_code=200)
            response.json.return_value = {"serverTime": 160000 if len(seen) == 1 else 100012}
            return response

        self.assertEqual(public_clock(request, lambda: 100000), {"serverTime": 100012})
        self.assertEqual(len(seen), 2)

    def test_no_local_time_fallback(self):
        from .agent import public_clock
        from unittest.mock import Mock

        response = Mock(status_code=200)
        response.json.return_value = {"serverTime": 50000}
        with self.assertRaises(ValueError):
            public_clock(lambda *a, **k: response, lambda: 100000)

    def test_only_clock_belongs_to_overlay(self):
        from .agent import capture_adapter, public_clock
        from types import SimpleNamespace

        def fetch(client, path, params=None):
            return server_clock() if path == "time" else client

        def capture():
            return guard.source.synced_get

        src = SimpleNamespace(synced_get=fetch)
        rv = SimpleNamespace(guard=SimpleNamespace(source=src), capture=capture)
        view = capture_adapter(rv)
        self.assertIs(view.capture().__globals__["server_clock"], public_clock)
        self.assertIs(view.capture()(src, "account"), src)
        self.assertIs(rv.guard.source.synced_get, fetch)
