"""Pure checks for one real-account acceptance sequence. No I/O or authority."""
import re
from datetime import datetime, timedelta, timezone
from fractions import Fraction as Q

BJ = timezone(timedelta(hours=8))


class Gap(ValueError):
    pass


class Pending(Gap):
    pass


def need(ok, code):
    if not ok:
        raise Gap(code)


def wait_for(ok, code):
    if not ok:
        raise Pending(code)


def num(s):
    need(isinstance(s, str) and re.fullmatch(r"-?(0|[1-9]\d{0,20})(\.\d{1,30})?", s), "DECIMAL")
    return Q(s)


def ts(v):
    need(type(v) is int and 0 < v < 4102444800000, "TIMESTAMP")
    return v


def ident(s):
    need(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s) and s != "0" * 64, "IDENTITY")
    return s


def index(rows, field):
    need(isinstance(rows, list) and rows, "EMPTY_ROWS")
    out = {row[field]: row for row in rows}
    need(len(out) == len(rows) and all(out), "DUPLICATE_KEY")
    return out


def inputs(data, c, official, now):
    need(
        data["strategy"] == c["strategy"]
        and data["registration"] == c["registration"]
        and data["branch"] == c["branch"]
        and data["clock"] == c["clock"]
        and data["cost"] == c["cost"]
        and data["multiplier"] == c["multiplier"],
        "VERSION",
    )
    need(
        data["environment"] == "PRODUCTION"
        and data["source"] == "SAAS_POSTGRES_AGENT"
        and data["protocol"] == c["version"]
        and data["ledger"] == official["ledger"],
        "PROVENANCE",
    )
    for k in ("account", "instance", "release"):
        ident(data[k])
    rows = data["observations"]
    wait_for(rows, "NO_OBSERVATION")
    last = 0
    scheduled = manual = holiday = False
    for row in rows:
        need(
            row["account"] == data["account"]
            and row["release"] == data["release"]
            and row["instance"] == data["instance"]
            and row["input"] == "AGENT_READ_ONLY"
            and row["engine"] == "SAAS_STEP"
            and row["external_targets"] is False
            and row["writes"] == 0,
            "SOURCE",
        )
        raw = ident(row["snapshot"])
        need(raw != ident(row["decision_receipt"]), "SOURCE_ALIAS")
        need(
            row["funding_revision"] > 0
            and row["agent_online"] is True
            and all(
                row[k] is True
                for k in (
                    "ordinary",
                    "conditional",
                    "history",
                    "trades",
                    "risk_age",
                    "costs",
                    "margin_verified",
                    "complete_pages",
                )
            ),
            "INCOMPLETE",
        )
        decision, begin, end, at = map(
            ts, (row["decision_ms"], row["begin_ms"], row["end_ms"], row["review_ms"])
        )
        need(
            last < at <= now
            and decision <= begin <= end <= at
            and end - begin <= 60000
            and at - end < 900000,
            "FRESHNESS",
        )
        need(
            ts(row["features_through_ms"]) <= decision and decision <= ts(row["observed_ms"]) <= at,
            "LOOKAHEAD",
        )
        need(
            official["latest"](at) == row["day"] and official["decision"](row["day"]) == decision,
            "DECISION_CLOCK",
        )
        last = at
        trigger = row["trigger"]
        if trigger == "05:20":
            due = datetime.fromtimestamp(ts(row["scheduled_ms"]) / 1000, BJ)
            need(
                (due.hour, due.minute, due.second, due.microsecond) == (5, 20, 0, 0)
                and row["scheduled_ms"] <= at
                and due.date() == datetime.fromtimestamp(at / 1000, BJ).date(),
                "DAILY_CLOCK",
            )
            scheduled = True
        else:
            need(trigger == "manual", "TRIGGER")
            manual = True
        need(type(row["new_receipt"]) is bool and type(row["closed_day"]) is bool, "DAY_FLAG")
        need(row["closed_day"] == official["is_closed"](at), "DAY_FLAG")
        if row["closed_day"]:
            need(row["new_receipt"] is False and official["is_closed"](at), "HOLIDAY_WRITE")
            holiday = True
    wait_for(scheduled and manual and holiday, "NEED_DAILY_MANUAL_HOLIDAY")
    return rows


def signed_line(line, capital, portion):
    get = lambda k: num(line[k])
    held, keep, pending, mark, step, weight = map(
        get, ("held", "reserved", "pending", "mark", "step", "weight")
    )
    need(
        mark > 0
        and step > 0
        and keep * held >= 0
        and abs(keep) <= abs(held)
        and keep % step == 0
        and held * weight >= 0,
        "RESERVE",
    )
    target = weight * capital
    gap = target / mark - (held - keep)
    need(pending * gap >= 0 and abs(pending) <= abs(gap), "WORKING_CONFLICT")
    delta = int((gap - pending) / step) * step
    request = int(delta * portion / step) * step
    allowed = get("allowed")
    need(
        get("target_usdt") == target
        and get("delta") == delta
        and get("requested") == request
        and abs(allowed) <= abs(request)
        and allowed * request >= 0
        and allowed % step == 0
        and get("remaining") == delta - allowed,
        "SIZING",
    )
    if allowed:
        need(
            get("limit") > 0
            and get("tick") > 0
            and get("limit") % get("tick") == 0
            and get("notional") == abs(allowed) * get("limit")
            and line["side"] == ("BUY" if allowed > 0 else "SELL")
            and line["reduce_only"] is (held * allowed < 0),
            "PRICE",
        )
    else:
        need(get("notional") == 0 and (not delta or bool(line.get("reason"))), "UNQUOTED")
    return allowed


def pair(row, c):
    ident(row["preview"])
    need(
        ident(row["reference_proof"]) != ident(row["saas_proof"])
        and row["raw_hash"] == row["snapshot"] == row["reference_input"] == row["saas_input"],
        "COPIED_OR_DIFFERENT_INPUT",
    )
    capital, eq, portion = map(num, (row["capital"], row["equity"], row["portion"]))
    need(capital > 0 and eq > 0 and 0 < portion <= 1, "CAPITAL")
    if row["mode"] == "unified":
        need(capital == eq, "UNIFIED")
    else:
        need(
            row["mode"] == "dated" and row["initial"] == "flat" and row["transfers_included"] is False,
            "DATED",
        )
        cash = num(row["seed"])
        prior = row["effective"]
        need(cash > 0 and row["warm_through"] < row["requested_day"] <= prior <= row["day"], "START")
        for item in row["periods"]:
            cost = num(item["fees"])
            need(
                item["previous"] == prior < item["day"] and num(item["opening"]) == cash and cost >= 0,
                "SETTLEMENT",
            )
            cash += num(item["gross"]) - cost + num(item["funding"])
            need(cash > 0, "CAPITAL")
            prior = item["day"]
        need(cash == capital and prior == row["day"], "COMPOUND")
    ref = index(row["reference"], "symbol")
    out = index(row["saas"], "symbol")
    ui = index(row["ui"], "symbol")
    need(
        ref == out == ui
        and len(out) == len(row["universe"])
        and set(out) == set(row["universe"])
        and set(c["instruments"]) <= set(out),
        "DUAL",
    )
    adds = False
    for symbol, line in out.items():
        q = signed_line(line, capital, portion)
        if symbol in c["instruments"]:
            direction = 1 if c["instruments"][symbol] == "LONG" else -1
            need(num(line["held"]) * direction >= 0 and num(line["weight"]) * direction >= 0, "DIRECTION")
        if symbol not in c["instruments"]:
            need(q == 0 and num(line["held"]) == 0 and num(line["pending"]) == 0, "UNSUPPORTED")
        if q and not line["reduce_only"]:
            adds = True
    if adds:
        need(
            0 <= num(row["margin"]) <= num(row["available"])
            and 0 <= num(row["stress"]) <= min(Q("0.8"), num(row["risk_cap"])) * eq,
            "RISK",
        )
    return out


def dual(data, c, official):
    days = []
    last = None
    modes = set()
    by_day = {}
    for r in data["observations"]:
        pair(r, c)
        modes.add(r["mode"])
        d = r["day"]
        if d in by_day:
            need(by_day[d] == r["decision_receipt"] and not r["new_receipt"], "SECOND_DECISION")
        else:
            need(last is None or r["previous"] == last < d, "GAP")
            days.append(d)
            by_day[d] = r["decision_receipt"]
            last = d
        if r["mode"] == "dated":
            need(
                [x["day"] for x in r["periods"]] == official["sessions"](r["requested_day"], d)[1:]
                and r["effective"] == official["sessions"](r["requested_day"], d)[0],
                "DATED_COVERAGE",
            )
    need(last == official["day"] and days == official["sessions"](days[0], last), "STALE_DAY")
    wait_for(
        len(days) >= c["minimum_common_days"]
        and modes == {"unified", "dated"}
        and any(r["mode"] == "dated" and r["periods"] for r in data["observations"]),
        "NEED_PAIRS",
    )


def rehearsal(data, c):
    r = data["rehearsal"]
    need(
        r["account"] == data["account"]
        and r["instance"] == data["instance"]
        and r["release"] == data["release"]
        and r["db"] == "postgres"
        and r["mode"] == "PAPER"
        and r["real_writes"] == 0,
        "ENVIRONMENT",
    )
    expected = {s + ":" + side for s in c["instruments"] for side in ("open", "reduce")}
    wait_for(expected <= set(r["capabilities"]), "MISSING_DIRECTIONS")
    need(
        r["single_writer"] is True
        and r["reservation_collisions"] == 0
        and r["kill_switch"] == "RECOVERED"
        and r["unresolved"] == 0
        and r["rollback"] == "RECOVERED"
        and r["trading_keys_in_saas"] is False,
        "DRILL",
    )
    ident(r["paper_batch"])


def approval(data, c, now):
    a = data["approval"]
    need(
        a["mode"] == "LIVE"
        and a["source"] == "USER_CONFIRMED"
        and a["account"] == data["account"]
        and a["instance"] == data["instance"]
        and a["release"] == data["release"]
        and a["registration"] == c["registration"]
        and a["scope"] == c["authorization"]
        and a["third"] is False,
        "AUTH_SCOPE",
    )
    need(
        len(
            {ident(a[k]) for k in ("batch", "enable_grant", "batch_grant")}
            | {ident(data["rehearsal"]["paper_batch"])}
        )
        == 4,
        "GRANT_ALIAS",
    )
    matches = [r for r in data["observations"] if r["preview"] == a["preview"]]
    need(len(matches) == 1, "PREVIEW")
    r = matches[0]
    eligible = [obs for obs in data["observations"] if obs["review_ms"] <= ts(a["at_ms"])]
    need(eligible and eligible[-1]["preview"] == a["preview"], "SUPERSEDED")
    need(
        not r["closed_day"]
        and a["funding_revision"] == r["funding_revision"]
        and a["snapshot"] == r["snapshot"]
        and r["review_ms"] <= ts(a["at_ms"]) <= now
        and a["at_ms"] < ts(a["valid_until_ms"])
        and a["at_ms"] - r["end_ms"] < 900000
        and a["at_ms"] >= ts(data["rehearsal"]["ended_ms"]),
        "STALE_GRANT",
    )
    lines = pair(r, c)
    approved = index(a["lines"], "symbol")
    total = Q(0)
    for s, v in approved.items():
        need(s in lines and s in c["instruments"], "INSTRUMENT")
        l = lines[s]
        q, lo, hi, cap = map(num, (v["qty"], v["min_price"], v["max_price"], v["max_usdt"]))
        need(
            v["side"] == l["side"]
            and v["reduce_only"] == l["reduce_only"]
            and 0 < q <= abs(num(l["allowed"]))
            and q % num(l["step"]) == 0
            and 0 < lo <= num(l["limit"]) <= hi
            and q * hi <= cap,
            "AMENDED",
        )
        total += cap
    need(total <= num(a["budget"]), "BATCH_BUDGET")
    return a, lines, approved


def broker(data, c, now, official, settled=False):
    a, lines, approved = approval(data, c, now)
    orders = data["orders"]
    wait_for(orders, "NO_ORDER")
    clients = set()
    exchanges = set()
    last = {}
    fills = {}
    qty = {s: Q(0) for s in approved}
    paid = {s: Q(0) for s in approved}
    fees = Q(0)
    working = False
    for o in orders:
        s = o["symbol"]
        need(
            s in approved
            and o["batch"] == a["batch"]
            and o["account"] == a["account"]
            and o["instance"] == a["instance"]
            and o["release"] == a["release"]
            and o["origin"] == "BINANCE_UM"
            and o["tif"] == "GTX"
            and o["type"] == "LIMIT",
            "BROKER",
        )
        grant = approved[s]
        line = lines[s]
        need(
            o["side"] == grant["side"]
            and o["reduce_only"] == grant["reduce_only"]
            and o["acknowledged_by"] == "LOCAL_AGENT"
            and o["preview"] == a["preview"],
            "BOUND",
        )
        client = ident(o["client"])
        need(client not in clients, "DUPLICATE_SUBMIT")
        clients.add(client)
        bid, ask, limit, volume, tick = map(num, (o["bid"], o["ask"], o["price"], o["qty"], line["tick"]))
        sent = ts(o["sent_ms"])
        need(
            a["at_ms"] <= sent < min(now + 1, a["valid_until_ms"])
            and 0 <= sent - ts(o["book_ms"]) <= 2000
            and 0 < bid < ask
            and 0 < volume <= num(grant["qty"]) - qty[s]
            and num(grant["min_price"]) <= limit <= num(grant["max_price"])
            and not any(x % tick for x in (bid, ask, limit))
            and volume % num(line["step"]) == 0,
            "PRICE_OR_TIME",
        )
        buy = o["side"] == "BUY"
        preferred = num(line["limit"])
        expected = preferred
        if buy and preferred >= ask:
            expected = bid
        if not buy and preferred <= bid:
            expected = ask
        retry = 0
        anchor = limit
        if s in last:
            old, retry, anchor = last[s]
            need(old["status"] not in ("NEW", "PARTIALLY_FILLED"), "REPLACE_LIVE")
            need(
                o["previous_client"] == old["client"]
                and sent >= old["terminal_ms"]
                and o["book_ms"] > old["book_ms"],
                "REPLACEMENT",
            )
            if old["status"] == "POST_ONLY_REJECTED":
                retry += 1
                need(retry <= 2 and old["absent_by_client"] is True and old["code"] == -5022, "RETRY")
                expected = min(bid, ask - (retry + 1) * tick) if buy else max(ask, bid + (retry + 1) * tick)
            else:
                need(old["status"] == "CANCELED" and o["resized_after_lookup"] is True, "REISSUE")
                retry = 0
        else:
            need(o.get("previous_client") is None, "ORPHAN")
        need(limit == expected and (limit - anchor) * (1 if buy else -1) <= 3 * tick, "MAKER")
        need(paid[s] + limit * volume <= num(grant["max_usdt"]), "LEG_CAP")
        if o["status"] == "UNKNOWN":
            raise Pending("UNKNOWN_ORDER")
        if o["status"] == "POST_ONLY_REJECTED":
            need(
                o["absent_by_client"] is True
                and o["code"] == -5022
                and not o["fills"]
                and sent <= ts(o["terminal_ms"]) <= now,
                "NOT_RECONCILED",
            )
            last[s] = (o, retry, anchor)
            continue
        key = (s, ident(o["exchange_order"]))
        need(key not in exchanges, "ORDER_ALIAS")
        exchanges.add(key)
        created = ts(o["created_ms"])
        need(sent <= created <= now, "CREATED")
        if o["status"] in ("NEW", "PARTIALLY_FILLED"):
            working = True
            terminal = now
        else:
            need(o["status"] in ("CANCELED", "FILLED", "EXPIRED"), "STATUS")
            terminal = ts(o["terminal_ms"])
            need(created <= terminal <= now, "TERMINAL")
        done = cash = Q(0)
        for t in o["fills"]:
            k = (s, ident(t["trade"]))
            need(
                t["order"] == key[1] and t["maker"] is True and created <= ts(t["at_ms"]) <= terminal,
                "TRADE",
            )
            if k in fills:
                need(t == fills[k], "TRADE_CONFLICT")
                continue
            fills[k] = t
            p, q, amount = map(num, (t["price"], t["qty"], t["quote"]))
            need(q > 0 and p > 0 and p * q == amount and (p <= limit if buy else p >= limit), "TRADE_PRICE")
            done += q
            cash += amount
            fees += num(t["fee_usdt"])
        need(
            done <= volume
            and ((o["status"] == "FILLED") == (done == volume))
            and num(o["cum_qty"]) == done
            and num(o["cum_quote"]) == cash
            and num(o["unfilled"]) == volume - done,
            "CUMULATIVE",
        )
        if o["status"] == "CANCELED":
            need(
                o.get("expiry_cancel") is True
                or o.get("cancel_reason") in ("APPROVED_REPLACE", "USER_CANCEL", "RISK_STOP"),
                "CANCEL_REASON",
            )
            need(o["cancel_order"] == key[1] and o["cancel_batch"] == a["batch"], "CANCEL_BINDING")
        if o.get("expiry_cancel"):
            need(o["status"] == "CANCELED" and o["cancel_order"] == key[1], "CANCEL_BINDING")
            canceled = ts(o["cancel_sent_ms"])
            need(created <= canceled <= terminal, "CANCEL_TIME")
            if s == "SOXSUSDT":
                need(
                    canceled >= ts(o["v7_next_close_ms"]) == official["next_close"](created) > created,
                    "V7_EXPIRY",
                )
            else:
                actual = datetime.fromtimestamp(created / 1000, BJ)
                at = datetime.fromtimestamp(canceled / 1000, BJ)
                need(at.hour >= 8 and at.date() == actual.date() + timedelta(days=1), "CRYPTO_EXPIRY")
        qty[s] += done
        paid[s] += cash
        last[s] = (o, retry, anchor)
    wait_for(set(last) == set(approved), "UNACCOUNTED_LEG")
    wait_for(bool(fills), "NO_REAL_FILL")
    if settled:
        wait_for(not working, "OPEN_ORDER")
    return qty, paid, fees


def settlement(data, c, now, official):
    qty, paid, fees = broker(data, c, now, official, True)
    a, lines, approved = approval(data, c, now)
    z = data["settlement"]
    need(
        z["tracking"] == "SAAS"
        and z["expiry_owner"] == "SAAS"
        and z["reconciler"] == "SAAS"
        and z["manual_followups"] == 0
        and z["outside_cancellations"] == 0,
        "MANUAL_OR_FOREIGN",
    )
    wait_for(z["unknown"] == 0 and z["active"] == 0, "UNRESOLVED")
    need(
        z["account"] == a["account"]
        and z["instance"] == a["instance"]
        and z["release"] == a["release"]
        and z["batch"] == a["batch"]
        and z["funding_revision"] == a["funding_revision"]
        and z["duplicate_after_restart"] == 0,
        "SETTLEMENT_SCOPE",
    )
    need(
        max(o["terminal_ms"] for o in data["orders"]) <= ts(z["asof_ms"]) < ts(z["next_review_ms"]) <= now,
        "NEXT_REVIEW",
    )
    need(len({ident(z["after"]), ident(z["next_snapshot"]), a["snapshot"]}) == 3, "SAME_SNAPSHOT")
    need(sum(paid.values()) == num(z["notional"]) and fees == num(z["fees"]), "CASH_TOTAL")
    need(set(z["positions"]) == set(lines), "MISSING_POSITION")
    for s, l in lines.items():
        x = z["positions"][s]
        delta = qty.get(s, Q(0)) * (1 if l["side"] == "BUY" else -1)
        need(num(l["held"]) + delta + num(x["other_verified_change"]) == num(x["actual"]), "POSITION")
    start = next(r for r in data["observations"] if r["preview"] == a["preview"])
    need(
        num(start["equity"]) + num(z["gross_pnl"]) + num(z["funding"]) + num(z["transfers"]) - fees
        == num(z["end_equity"]),
        "CASH",
    )
