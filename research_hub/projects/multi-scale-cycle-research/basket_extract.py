"""Load only the frozen Z2 1.3 research archive, using native market definitions."""
import csv, hashlib, json, math, sys
from pathlib import Path

def offline(event,args):
    if event in ("socket.connect","socket.getaddrinfo"):
        raise RuntimeError("offline replay only")
sys.addaudithook(offline)
root=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root))
from tools.soxs_template import z2_crypto_drawdown_rebound_distribution as native
from tools.soxs_template import z2_crypto_higher_timeframe_context as context

reg=root/"data/local/soxs_template/research_champions/Z2-v1.3.0.json"
record=json.loads(reg.read_bytes())
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

params=record["parameters"]["crypto"]
assert native.CLOCK.SEAM==params["transition_common_close"]=="2025-09-04"
assert params["four_leg_symbols"]==[native.BTC,*native.ALTS]
assert params["three_leg_symbols"]==[native.BTC,*native.ALTS[:2]]
assert record["research_only"] and not record["orders_enabled"]
verified={}
# The frozen cache reader requests a proxy even offline. Supply an empty mapping.
import tempfile,os
here=Path.cwd()
with tempfile.TemporaryDirectory(dir=here/".local") as temp:
    try:
        os.chdir(temp)
        Path("config.agent.yaml").write_text("{}")
        days,prices,sector,_=native.markets(verified)
    finally:
        os.chdir(here)
btc,basket=context.market_history(days,prices,sector)
local=Path(".local/basket.tmp")
with local.open("w",newline="") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["day","btc","basket","eth","sol","hype"])
    for d in days:
        use=native.alt_names(d)
        w.writerow([d,btc[d],sector[d],*[prices[s][d][0] if s in use or d==native.CLOCK.SEAM else "" for s in native.ALTS]])
info=dict(registration=digest(reg),parameter_sha=record["parameter_sha256"],seam=native.CLOCK.SEAM,
          verified_inputs=len(verified),first=days[0],last=days[-1],days=len(days),panel_sha=digest(local),
          source={p.name:digest(p) for p in [Path(native.__file__),Path(context.__file__),native.PH.crash.RUN/"extension_market.json"]})
lock=Path("basket.json")
if lock.exists():
    assert info==json.loads(lock.read_bytes())
else:
    lock.write_text(json.dumps(info,indent=2)+"\n")
local.replace(".local/basket.csv")
print(info)

