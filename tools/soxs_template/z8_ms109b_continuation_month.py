"""Month-start market panel for the MS109b continuation only. No account access."""
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
import inspect
import numpy as np
from . import z8_ms109b_signals as signals, z8_mta_run as run, z8_jf_data as data
from .z8_ms109b_continuation import (
    first,
    clock,
    rev,
    check,
    digest,
    read_json,
    write_frozen,
)


def panel(day):
    px, off = run.rt.panel()
    ds = list(run.rt.ds)
    if ds[-1][:7] >= day[:7]:
        return px, off, ds
    calendar = sorted(clock.model.x.PH.F.schedule("2021-10-06", day))
    check(calendar[: len(ds)] == ds, "原始交易日不一致")
    i = next(i for i, d in enumerate(calendar) if d.startswith(day[:7]))
    dest = first.DEST / "month"
    dest.mkdir(exist_ok=True, parents=True)
    extra = np.full((i + 1 - len(ds), 4), np.nan)
    evidence = {}
    # Use only actual observations. Only the two endpoints enter the 105-period return.
    for j in [i - 105, i]:
        if j < len(ds):
            continue
        d = calendar[j]
        cal = data.locally(data.six.sessions, DAYS=(d,))()
        for k, s in enumerate(run.rt.assets):
            file = dest / (d + "-" + s + ".json")
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1={data.stamp(d)-7*86400}&period2={data.stamp(d)+86400}&interval=1d&events=div%2Csplits"
            raw = data.web(url, file)
            _, close = data.locally(data.six.parse, DAYS=(d,))(s + ".json", raw, cal)[d]
            check(np.isfinite(close) and close > 0, "月检价格无效")
            if not file.exists():
                data.atomic_write(file, raw)
            evidence[file.name] = digest(file)
            extra[j - len(ds), k] = close
    full = np.vstack((px, extra))
    check(np.isfinite(full[[off + i - 105, off + i]]).all(), "月选观察不足")
    write_frozen(
        dest / (calendar[i] + "-sources.json"),
        dict(month=calendar[i], start=calendar[i - 105], files=evidence),
    )
    return full, off, calendar[: i + 1]


def collect():
    first.reg.identity()
    day = clock.latest(rev.account.now())
    px, off, ds = panel(day)
    if ds == list(run.rt.ds):
        return signals.collect()
    # Keep the frozen calculation, inject only the extended point-in-time selection panel.
    rt = SimpleNamespace(**(vars(run.rt) | dict(ds=ds, panel=lambda: (px, off))))
    context = SimpleNamespace(**(vars(run) | dict(rt=rt)))
    code = inspect.getsource(signals.collect)
    needle = "    px,off=a.rt.panel()"
    check(code.count(needle) == 1, "信号接口已改变")
    ns = dict(vars(signals), extended=context)
    exec(code.replace(needle, "    a=extended\n" + needle), ns)
    return ns["collect"]()


if __name__ == "__main__":
    print(collect())
