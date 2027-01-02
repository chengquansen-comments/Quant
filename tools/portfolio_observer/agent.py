"""Local read-only Agent. Does not expose the exchange client to SaaS."""
import time
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace, FunctionType
import requests
import yaml

from .fees import check, canonical

ROOT = Path(__file__).resolve().parents[2]
BINS = ROOT / "data/local/portfolio-live-development/bridge"
PROFILE = ROOT / "config.agent.binance.yaml"


def public_clock(get=requests.get, now=lambda: int(time.time() * 1000)):
    # Both endpoints support a parameterless public GET. Explicitly reject
    # cached, malformed and future clocks. Never substitute the workstation time.
    for host in ("https://fapi.binance.com/fapi/v1/time", "https://api.binance.com/api/v3/time") * 2:
        before = now()
        try:
            response = get(
                host, headers={"Cache-Control": "no-cache, no-store"}, timeout=5, allow_redirects=False
            )
            if response.status_code != 200:
                continue
            stamp = response.json()["serverTime"]
            after = now()
            if type(stamp) is int and after >= before and abs(stamp - (before + after) // 2) < 30000:
                return {"serverTime": stamp}
        except (requests.RequestException, ValueError, KeyError, TypeError):
            continue
    raise ValueError("public clock unavailable")


def bound(fn, **changes):
    return FunctionType(
        fn.__code__, dict(fn.__globals__, **changes), fn.__name__, fn.__defaults__, fn.__closure__
    )


def capture_adapter(rv):
    # Keep the official collection, identity and completeness checks. Scope
    # the public clock adapter locally without changing the registry or modules.
    original = rv.guard.source
    reader = bound(original.synced_get, server_clock=public_clock)
    source = SimpleNamespace(**dict(vars(original), synced_get=reader))
    guard = SimpleNamespace(**dict(vars(rv.guard), source=source))
    return SimpleNamespace(**dict(vars(rv), guard=guard, capture=bound(rv.capture, guard=guard)))


def pipe(name, request=b"", timeout=60, env=None):
    result = subprocess.run(
        [str(BINS / (name + ".exe"))],
        input=request,
        capture_output=True,
        env=env,
        cwd=ROOT,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    check(result.returncode == 0, name + " rejected " + str(result.returncode))
    return result.stdout


def binding():
    # Local login goes only to the SaaS authenticator's anonymous stdin.
    # The exchange key remains inside the existing Agent config and read client.
    from tools.soxs_template import z8_ms275e_cost as cost

    cost.market.proxy()
    for i in range(3):
        try:
            uid = int(pipe("observer-account"))
            break
        except ValueError as e:
            if (
                str(e)
                not in (
                    "observer-account rejected 13",
                    "observer-account rejected 14",
                    "observer-account rejected 10",
                )
                or i == 2
            ):
                raise
            time.sleep(2 + i)
    obj = yaml.safe_load(os.path.expandvars(PROFILE.read_text(encoding="utf-8-sig")))
    account = pipe(
        "observer-auth", canonical({"UID": uid, "Email": obj["email"], "Password": obj["password"]})
    ).decode()
    check(len(account) == 64, "invalid account binding")
    return account
