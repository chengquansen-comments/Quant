"""Conservative executable trading gate: no unconfirmed patterns produce orders."""
import json, pathlib, math
P=pathlib.Path(__file__).parent
D=json.loads((P/"evidence.json").read_text())
def f(x):return float(x)
def main():
 out={"source":D.get("source"),"collected_utc":D.get("collected_utc"),"status":"NO_TRADE","signals":[],"rejected":[],"rules_version":"bitlanglang-strict-v1"}
 if D.get("status")!="COLLECTED":
  out["status"]="DATA_UNAVAILABLE"
 else:
  for sym,raw in D["coins"].items():
   if sym.startswith(("BTC","ETH")):continue
   daily=raw["1d"];m=raw["5m"]
   reject=[]
   if len(daily)<90 or len(m)<50:
    reject.append("历史数据不足")
   else:
    # Base uses fourteen FULL days before the potential breakout day.
    base=daily[-16:-2]
    ceiling=max(f(x["high"]) for x in base)
    floor=min(f(x["low"]) for x in base)
    last=daily[-1]
    v7=sum(f(x["volume"]) for x in daily[-8:-1])/7
    vol=f(last["volume"])/v7 if v7 else 0
    breakout=f(last["close"])>ceiling and vol>=3
    if not breakout:reject.append("未确认≥3倍量日线箱顶突破")
    # A retrace to within 3% of ceiling must be seen AFTER breakout.
    # Current dataset has only the latest complete daily bar; if breakout is last bar,
    # subsequent retest has not occurred on a complete daily bar.
    reject.append("尚无突破后独立回踩事件的已收盘日K证据")
    # Five-minute turning point must be latest closed bar.
    turn=None
    if len(m)>=4:
     candidate=m[-4];follow=m[-3:]
     low=f(candidate["low"])
     if all(f(x["low"])>=low for x in follow) and f(follow[-1]["close"])>f(follow[-1]["open"]) and f(follow[-1]["close"])>f(follow[-2]["high"]):
      turn={"price":f(follow[-1]["close"]),"low":low}
    if not turn:reject.append("最近已收盘5分钟K未确认三根不破低拐点")
    # Long-range resistance, 1st-wave participation and anti-drop are qualitative
    # in source MD. Never silently replace with invented numeric thresholds.
    reject+=["BTC第一波参与和抗跌性未获完整结构确认","上方压力空间未获结构确认","两档止盈无法证明平均盈亏比≥3"]
   out["rejected"].append({"symbol":sym,"reasons":reject})
 (P/"signals.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
 print("SIGNAL_GATE",out["status"],"confirmed",len(out["signals"]),"rejected",len(out["rejected"]))
if __name__=="__main__":main()
