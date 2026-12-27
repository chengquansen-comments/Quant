"""Only fill holes with exchange records having exactly the missing minute."""
import urllib.request
import numpy as np
import json
from .prepare import matrix, LAB, ASSETS, MINUTE, ORIGIN, sha, at


def repair():
    changes = {}
    for s in ASSETS:
        a = matrix(s)
        missing = np.flatnonzero(~np.isfinite(a[:, 6]) & (np.arange(len(a)) >= at(2021)))
        for d in np.unique(missing // 1440):
            pick = missing[missing // 1440 == d]
            first = int(pick.min()) - 2
            last = int(pick.max()) + 3
            start = ORIGIN + first * MINUTE
            end = ORIGIN + last * MINUTE
            url = f"https://fapi.binance.com/fapi/v1/markPriceKlines?symbol={s}&interval=1m&startTime={start}&endTime={end-1}&limit=1000"
            path = LAB / f"{s}-{start}.json"
            if not path.exists():
                with urllib.request.urlopen(url, timeout=20) as f:
                    path.write_bytes(f.read())
            body = path.read_bytes()
            records = {}
            for row in json.loads(body):
                i = (int(row[0]) - ORIGIN) // MINUTE
                v = list(map(float, row[1:5]))
                if (
                    int(row[0]) % MINUTE
                    or int(row[6]) != int(row[0]) + 59999
                    or not first <= i < last
                    or not 0 < v[2] <= min(v[0], v[3]) <= max(v[0], v[3]) <= v[1]
                ):
                    raise ValueError("invalid repair data")
                if i in pick:
                    records[i] = v
                elif not np.allclose(a[i, 6:10], v, rtol=1e-9, atol=1e-9):
                    raise ValueError("inconsistent adjacent data")
            changes[path.name] = dict(sha=sha(body), asset=s, missing=len(pick), filled=records)
            print(s, len(pick), len(records))
    (LAB / "repair.json").write_text(json.dumps(changes, sort_keys=True))


if __name__ == "__main__":
    repair()
