"""Negative controls. All objects live only in memory. Never written as production evidence."""
from copy import deepcopy
from datetime import datetime
import json
import unittest
from . import run, audit as a


def key(i):
    return f"{i:064x}"


def millis(d):
    return int(datetime.fromisoformat(d + "T21:00:00+00:00").timestamp() * 1000)


def sample(c):
    dates = ["2026-12-31", "2027-01-04"]
    identity = dict(
        day=dates[1],
        ledger=key(1),
        latest=lambda m: dates[int(m >= millis(dates[1]))],
        decision=millis,
        sessions=lambda start, end: [d for d in dates if start <= d <= end],
        is_closed=lambda x: millis("2027-01-01") <= x < millis("2027-01-02"),
    )
    link = dict(account=key(2), instance=key(3), release=key(4))
    data = dict(
        **link,
        protocol=c["version"],
        ledger=key(1),
        source="SAAS_POSTGRES_AGENT",
        environment="PRODUCTION",
        observations=[],
    )
    for k in ("strategy", "registration", "clock", "branch", "cost", "multiplier"):
        data[k] = c[k]
    for i, d in enumerate((dates[0], dates[0], dates[1], dates[1])):
        clock = millis(d)
        ms = clock + 1200000 + (86400000 if i == 1 else 60000 if i == 3 else 0)
        lines = []
        for s in c["instruments"]:
            x = dict(
                symbol=s,
                weight="0",
                reserved="0",
                held="0",
                pending="0",
                mark="2000",
                step="0.01",
                target_usdt="0",
                delta="0",
                requested="0",
                allowed="0",
                remaining="0",
                notional="0",
                side="HOLD",
            )
            if s == "ETHUSDT":
                x.update(
                    weight="0.1",
                    held="2",
                    pending="1",
                    target_usdt="8000",
                    delta="1",
                    requested="1",
                    allowed="1",
                    notional="2000",
                    side="BUY",
                    limit="2000",
                    tick="0.1",
                    reduce_only=False,
                )
            lines.append(x)
        day = dict(
            **link,
            day=d,
            previous=dates[0] if i > 1 else "2026-12-30",
            input="AGENT_READ_ONLY",
            engine="SAAS_STEP",
            external_targets=False,
            writes=0,
            snapshot=key(10 + i),
            decision_receipt=key(21 if i < 2 else 22),
            funding_revision=1,
            agent_online=True,
            ordinary=True,
            conditional=True,
            history=True,
            trades=True,
            risk_age=True,
            costs=True,
            margin_verified=True,
            complete_pages=True,
            decision_ms=clock,
            features_through_ms=clock,
            observed_ms=ms - 1000,
            begin_ms=ms - 1000,
            end_ms=ms - 500,
            review_ms=ms,
            scheduled_ms=ms,
            trigger="manual" if i == 3 else "05:20",
            closed_day=i == 1,
            new_receipt=i in (0, 2),
            preview=key(30 + i),
            reference_proof=key(40 + i),
            saas_proof=key(50 + i),
            reference_input=key(10 + i),
            saas_input=key(10 + i),
            raw_hash=key(10 + i),
            capital="80000",
            equity="80000",
            portion="1",
            mode="unified",
            reference=lines,
            saas=deepcopy(lines),
            ui=deepcopy(lines),
            universe=list(c["instruments"]),
            margin="1000",
            available="20000",
            stress="5000",
            risk_cap="0.8",
        )
        if i == 2:
            day.update(
                mode="dated",
                seed="79000",
                warm_through="2026-12-30",
                requested_day=dates[0],
                effective=dates[0],
                equity="70000",
                initial="flat",
                transfers_included=False,
                periods=[
                    dict(
                        day=dates[1],
                        previous=dates[0],
                        opening="79000",
                        gross="1020",
                        fees="18",
                        funding="-2",
                    )
                ],
            )
        data["observations"].append(day)
    data["rehearsal"] = dict(
        **link,
        db="postgres",
        mode="PAPER",
        real_writes=0,
        ended_ms=ms - 500,
        capabilities=[s + ":" + v for s in c["instruments"] for v in ("open", "reduce")],
        single_writer=True,
        reservation_collisions=0,
        kill_switch="RECOVERED",
        unresolved=0,
        rollback="RECOVERED",
        trading_keys_in_saas=False,
        paper_batch=key(60),
    )
    data["approval"] = dict(
        **link,
        mode="LIVE",
        source="USER_CONFIRMED",
        registration=c["registration"],
        scope="per_batch",
        third=False,
        batch=key(61),
        enable_grant=key(62),
        batch_grant=key(63),
        preview=day["preview"],
        funding_revision=1,
        snapshot=day["snapshot"],
        at_ms=ms + 100,
        valid_until_ms=ms + 60000,
        budget="2001",
        lines=[
            dict(
                symbol="ETHUSDT",
                side="BUY",
                reduce_only=False,
                qty="1",
                min_price="1999",
                max_price="2001",
                max_usdt="2001",
            )
        ],
    )
    trade = dict(
        trade=key(71),
        order=key(70),
        maker=True,
        at_ms=ms + 900,
        price="2000",
        qty="1",
        quote="2000",
        fee_usdt="0.4",
    )
    data["orders"] = [
        dict(
            **link,
            symbol="ETHUSDT",
            batch=key(61),
            origin="BINANCE_UM",
            tif="GTX",
            type="LIMIT",
            side="BUY",
            reduce_only=False,
            acknowledged_by="LOCAL_AGENT",
            preview=day["preview"],
            client=key(66),
            bid="1999.9",
            ask="2000.1",
            price="2000",
            qty="1",
            sent_ms=ms + 500,
            book_ms=ms + 300,
            status="FILLED",
            exchange_order=key(70),
            created_ms=ms + 600,
            terminal_ms=ms + 1000,
            fills=[trade, deepcopy(trade)],
            cum_qty="1",
            cum_quote="2000",
            unfilled="0",
        )
    ]
    data["settlement"] = dict(
        **link,
        tracking="SAAS",
        expiry_owner="SAAS",
        reconciler="SAAS",
        manual_followups=0,
        outside_cancellations=0,
        unknown=0,
        active=0,
        batch=key(61),
        funding_revision=1,
        duplicate_after_restart=0,
        asof_ms=ms + 2000,
        next_review_ms=ms + 4000,
        after=key(81),
        next_snapshot=key(82),
        notional="2000",
        fees="0.4",
        positions={
            s: dict(actual="3" if s == "ETHUSDT" else "0", other_verified_change="0")
            for s in c["instruments"]
        },
        gross_pnl="1",
        funding="-1",
        transfers="500",
        end_equity="80499.6",
    )
    return data, identity, ms + 5000


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.c = run.contract()
        self.data, self.o, self.now = sample(self.c)
        self.cases = [k for g in self.c["gates"] for k in g["cases"]]
        self.passes = dict.fromkeys(self.cases, "pass")

    def check(self, stage, reason):
        out = run.evaluate(self.c, self.data, self.passes, self.o, self.now)
        self.assertEqual(out[stage]["reason"], reason)
        self.assertTrue(all(x["status"] == "blocked" for x in out[stage + 1 :]))

    def test_arithmetic_on_in_memory_records_only(self):
        self.check(6, "VERIFIED")
        self.assertEqual(
            run.evaluate(self.c, self.data, {}, self.o, self.now)[1]["reason"], "MISSING_VERIFIER"
        )

    def test_no_production_evidence(self):
        self.data = None
        self.check(1, "NO_PLATFORM_EVIDENCE")

    def test_demo_is_not_live(self):
        self.data["environment"] = "PAPER"
        self.check(1, "PROVENANCE")

    def test_single_source_projection(self):
        r = self.data["observations"][0]
        r["saas_proof"] = r["reference_proof"]
        self.check(2, "COPIED_OR_DIFFERENT_INPUT")

    def test_observation_may_be_after_close_not_features(self):
        self.data["observations"][0]["features_through_ms"] += 1
        self.check(1, "LOOKAHEAD")

    def test_missing_conditional(self):
        self.data["observations"][0]["conditional"] = False
        self.check(1, "INCOMPLETE")

    def test_closed_day(self):
        self.data["observations"][1]["new_receipt"] = True
        self.check(1, "HOLIDAY_WRITE")

    def test_no_equity_fallback(self):
        self.data["observations"][2]["capital"] = "70000"
        self.check(2, "COMPOUND")

    def test_pending_subtracted_once(self):
        r = self.data["observations"][2]
        for k in ("reference", "saas", "ui"):
            r[k][0]["delta"] = "0"
        self.check(2, "SIZING")

    def test_ui_mismatch(self):
        self.data["observations"][3]["ui"][0]["allowed"] = "2"
        self.check(2, "DUAL")

    def test_incomplete_scope(self):
        self.data["rehearsal"]["capabilities"].remove("HYPEUSDT:reduce")
        self.check(3, "MISSING_DIRECTIONS")

    def test_no_auto_authority(self):
        self.data["approval"]["source"] = "CRON"
        self.check(4, "AUTH_SCOPE")

    def test_batch_budget(self):
        self.data["approval"]["budget"] = "1999"
        self.check(4, "BATCH_BUDGET")

    def test_no_unapproved_reprice(self):
        self.data["orders"][0]["price"] = "1999.9"
        self.check(5, "MAKER")

    def test_stale_quote(self):
        self.data["orders"][0]["book_ms"] -= 2000
        self.check(5, "PRICE_OR_TIME")

    def test_timeout(self):
        self.data["orders"][0]["status"] = "UNKNOWN"
        self.check(5, "UNKNOWN_ORDER")

    def test_unfilled(self):
        self.data["orders"][0].update(status="NEW", fills=[], cum_qty="0", cum_quote="0", unfilled="1")
        self.check(5, "NO_REAL_FILL")

    def test_not_a_taker(self):
        self.data["orders"][0]["fills"][0]["maker"] = False
        self.check(5, "TRADE")

    def test_pending_partial_retains_reservation(self):
        r = self.data["orders"][0]
        r.update(status="PARTIALLY_FILLED", cum_qty="0.5", cum_quote="1000", unfilled="0.5")
        for x in r["fills"]:
            x.update(qty="0.5", quote="1000")
        self.check(6, "OPEN_ORDER")

    def test_duplicate_cannot_change(self):
        self.data["orders"][0]["fills"][1]["qty"] = "0.1"
        self.check(5, "TRADE_CONFLICT")

    def test_no_manual_tracking(self):
        self.data["settlement"]["manual_followups"] = 1
        self.check(6, "MANUAL_OR_FOREIGN")

    def test_position_discrepancy(self):
        self.data["settlement"]["positions"]["ETHUSDT"]["actual"] = "4"
        self.check(6, "POSITION")

    def test_cash_discrepancy(self):
        self.data["settlement"]["end_equity"] = "80000"
        self.check(6, "CASH")

    def test_proof_not_just_go_pass(self):
        raw = [
            json.dumps(dict(Package="quantsaas/" + p, Test=name, Action="pass"))
            for p, names in self.c["probes"].items()
            for name in names
        ]
        raw.append(json.dumps(dict(Package="quantsaas/" + run.API, Test=self.cases[0], Action="pass")))
        self.assertEqual(run.proofs(self.c, "\n".join(raw), key(1))[self.cases[0]], "unbound")
        raw.append(
            json.dumps(dict(Package="quantsaas/" + run.API, Test=self.cases[0] + "/second", Action="skip"))
        )
        self.assertEqual(run.proofs(self.c, "\n".join(raw), key(1))[self.cases[0]], "fail")

    def test_absent_approval_stays_pending(self):
        self.data.pop("approval")
        self.check(4, "WAIT_APPROVAL")

    def test_no_cross_instance(self):
        self.data["orders"][0]["instance"] = key(777)
        self.check(5, "BROKER")

    def test_reject_previous_preview(self):
        self.data["approval"]["preview"] = self.data["observations"][0]["preview"]
        self.check(4, "SUPERSEDED")

    def test_single_receipt_not_dual(self):
        self.data["observations"][-1]["new_receipt"] = True
        self.check(2, "SECOND_DECISION")

    def test_two_ticks_on_verified_rejection(self):
        first = self.data["orders"][0]
        rejected = deepcopy(first)
        rejected.update(
            client=key(100),
            code=-5022,
            status="POST_ONLY_REJECTED",
            absent_by_client=True,
            fills=[],
            terminal_ms=first["sent_ms"] + 20,
            cum_qty="0",
            cum_quote="0",
            unfilled="1",
        )
        first.update(
            previous_client=key(100),
            book_ms=first["sent_ms"] + 30,
            sent_ms=first["sent_ms"] + 50,
            price="1999.9",
            cum_quote="1999.9",
        )
        for t in first["fills"]:
            t.update(price="1999.9", quote="1999.9")
        self.data["orders"].insert(0, rejected)
        self.data["settlement"]["notional"] = "1999.9"
        self.check(6, "VERIFIED")
        rejected["absent_by_client"] = False
        self.check(5, "NOT_RECONCILED")

    def expiry(self, at):
        ms = int(datetime.fromisoformat(at).timestamp() * 1000)
        o = self.data["orders"][0]
        o.update(
            status="CANCELED",
            cum_qty="0.5",
            cum_quote="1000",
            unfilled="0.5",
            cancel_order=o["exchange_order"],
            cancel_batch=o["batch"],
            expiry_cancel=True,
            cancel_sent_ms=ms,
            terminal_ms=ms + 50,
        )
        for t in o["fills"]:
            t.update(qty="0.5", quote="1000")
        z = self.data["settlement"]
        z.update(asof_ms=ms + 100, next_review_ms=ms + 200, notional="1000")
        z["positions"]["ETHUSDT"]["actual"] = "2.5"
        self.now = ms + 1000
        return o

    def test_today_crypto_safe(self):
        self.expiry("2027-01-05T08:00:00+08:00")
        self.check(5, "CRYPTO_EXPIRY")

    def test_yesterday_unfilled_only(self):
        self.expiry("2027-01-06T08:00:00+08:00")
        self.check(6, "VERIFIED")

    def test_expiry_cannot_cancel_other_batch(self):
        o = self.expiry("2027-01-06T08:00:00+08:00")
        o["cancel_batch"] = key(444)
        self.check(5, "CANCEL_BINDING")

    def test_v7_uses_actual_next_close(self):
        o = self.expiry("2027-01-06T08:00:00+08:00")
        o.update(symbol="SOXSUSDT", side="SELL", v7_next_close_ms=o["cancel_sent_ms"])
        self.o["next_close"] = lambda ms: millis("2027-01-05")
        self.data["approval"]["lines"][0].update(symbol="SOXSUSDT", side="SELL")
        row = self.data["observations"][-1]
        for src in ("ui", "reference", "saas"):
            eth = row[src][0]
            soxs = row[src][-1]
            eth["symbol"] = "SOXSUSDT"
            soxs["symbol"] = "ETHUSDT"
            for k in ("weight", "held", "pending", "target_usdt", "delta", "requested", "allowed"):
                eth[k] = "-" + eth[k]
            eth["side"] = "SELL"
        self.check(5, "V7_EXPIRY")
