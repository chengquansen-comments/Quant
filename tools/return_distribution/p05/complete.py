"""Resolve truncated public monthly files using the corresponding USD-M REST bars."""
import calendar
from datetime import date
from urllib.parse import urlencode
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
import json, time
from zipfile import ZipFile
from .source import CACHE, tasks


def supplement(key):
    kind, s = key.split("/")[:2]
    if kind == "fundingRate" or not (CACHE / key).is_file():
        return
    year, m = map(int, key[-11:-4].split("-"))
    count = calendar.monthrange(year, m)[1] * 24
    with ZipFile(CACHE / key) as z:
        lines = z.read(z.namelist()[0]).splitlines()
    if len(lines) - int(not lines[0][:1].isdigit()) == count:
        return
    out = (CACHE / "rest" / key).with_suffix(".json")
    if not out.is_file():
        first = (date(year, m, 1) - date(1970, 1, 1)).days * 86400000
        query = urlencode(
            dict(
                symbol=s, interval="1h", startTime=first, endTime=first + count * 3600000 - 1, limit=1000
            )
        )
        for attempt in range(3):
            try:
                with urlopen("https://fapi.binance.com/fapi/v1/" + kind + "?" + query, timeout=20) as r:
                    data = r.read()
                if not isinstance(json.loads(data), list):
                    raise ValueError(key)
                out.parent.mkdir(exist_ok=True, parents=True)
                out.write_bytes(data)
                break
            except Exception as e:
                if attempt == 2:
                    print(key, e)
                time.sleep(2)
    if out.exists():
        print(key, len(lines), len(json.loads(out.read_bytes())), count, flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(supplement, tasks(json.loads((CACHE / "ranks.json").read_bytes()))))
