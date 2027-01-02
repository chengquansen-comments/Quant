"""Local read-only Agent. Does not expose the exchange client to SaaS."""
import time
import os
from pathlib import Path
import subprocess
import yaml

from .fees import check, canonical

ROOT = Path(__file__).resolve().parents[2]
BINS = ROOT / "data/local/portfolio-live-development/bridge"
PROFILE = ROOT / "config.agent.binance.yaml"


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
