#!/usr/bin/env python3
"""Phase 1: historical BTC market-temperature baseline, strictly time ordered.
NOT a Bitlanglang altcoin strategy backtest. No historical top-10 reconstructed.
"""
import csv,datetime as dt,io,json,pathlib,statistics as st,time,urllib.error,urllib.request,zipfile
ROOT=pathlib.Path(__file__).parent
START=dt.date(2023,1,1)
END=dt.date(2026,9,30)
FEE_BPS=10 # round-trip total fees + assumed slippage, deliberately disclosed
def month_iter():
 y,m=START.year,START.month
 while (y,m)<=(END.year,END.month):
  yield y,m
  y,m=(y+1,1) if m==12 else (y,m+1)
def fetch(y,m):
 name=f"BTCUSDT-1d-{y}-{m:02d}.zip"
 url=f"https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1d/{name}"
 err=None
 for retry in range(3):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=25) as r:raw=r.read()
   with zipfile.ZipFile(io.BytesIO(raw)) as z:
    rows=list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]),encoding="utf-8")))
   out=[]
   for row in rows:
    try:
     ts=int(row[0]);ts=ts//1000 if ts>10**14 else ts
     day=dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc).date()
     if START<=day<=END:out.append({"day":str(day),"open":float(row[1]),"high":float(row[2]),"low":float(row[3]),"close":float(row[4]),"volume":float(row[5])})
    except (ValueError,IndexError):continue
   return out
  except (urllib.error.URLError,TimeoutError,zipfile.BadZipFile,OSError) as e:
   err=e;time.sleep(min(2**retry,4))
 raise RuntimeError(f"Cannot download {name}: {err}")
def evaluate(bars,year_min,year_max):
 # EOD signal executed NEXT daily OPEN. No same-bar entry. Long BTC spot baseline only.
 # Breakout previous 14 highs and above MA20, 7-day return positive.
 equity=1.0;peak=1.0;dd=0;trades=0;wins=0;gross_gain=0;gross_loss=0
 held=False;entry=None;curve=[];events=[]
 for i in range(60,len(bars)-1):
  today=dt.date.fromisoformat(bars[i]["day"])
  tomorrow=dt.date.fromisoformat(bars[i+1]["day"])
  if tomorrow.year<year_min or tomorrow.year>year_max:continue
  b=bars[i];n=bars[i+1]
  signal=b["close"]>max(x["high"] for x in bars[i-14:i]) and b["close"]>st.mean(x["close"] for x in bars[i-20:i]) and b["close"]>bars[i-7]["close"]
  # Exit when close below 20d MA or below 7d close; evaluated after today's close.
  exit_signal=b["close"]<st.mean(x["close"] for x in bars[i-20:i]) or b["close"]<bars[i-7]["close"]
  if held:
   # Daily mark-to-market using close-to-close with next open execution adjustment.
   if exit_signal:
    px=n["open"];factor=(px/entry)*(1-FEE_BPS/10000)
    pnl=factor-1;equity*=factor;trades+=1;wins+=pnl>0
    gross_gain+=max(pnl,0);gross_loss+=max(-pnl,0)
    events.append({"exit_day":str(tomorrow),"entry_day":entry_day,"pnl_pct":round(pnl*100,3)})
    held=False;entry=None
  elif signal:
   held=True;entry=n["open"];entry_day=str(tomorrow)
  # Portfolio NAV from realized trades plus open marked position; no compounding while open
  # Execution occurs at tomorrow OPEN; mark NAV at tomorrow CLOSE, never at today's close.
  nav=equity*(n["close"]/entry if held else 1)
  peak=max(peak,nav);dd=min(dd,nav/peak-1)
  curve.append({"day":str(tomorrow),"nav":round(nav,6)})
 if held:
  last=next(x for x in reversed(bars) if year_min<=int(x["day"][:4])<=year_max)
  px=last["close"];factor=px/entry*(1-FEE_BPS/10000)
  pnl=factor-1;equity*=factor;trades+=1;wins+=pnl>0
  gross_gain+=max(pnl,0);gross_loss+=max(-pnl,0)
  events.append({"exit_day":last["day"],"entry_day":entry_day,"pnl_pct":round(pnl*100,3),"forced_at_end":True})
 return {"start_year":year_min,"end_year":year_max,"completed_trades":trades,"return_pct":round((equity-1)*100,3),"max_drawdown_pct":round(dd*100,3),"win_rate_pct":round(wins/trades*100,2) if trades else None,"profit_factor":round(gross_gain/gross_loss,3) if gross_loss else None,"trades":events}
def main():
 bars=[]
 for y,m in month_iter():
  chunk=fetch(y,m);bars.extend(chunk);print("DOWNLOADED",y,m,len(chunk),flush=True)
 bars=sorted({b["day"]:b for b in bars}.values(),key=lambda x:x["day"])
 if len(bars)<1200:raise SystemExit("FAIL_CLOSED: insufficient historical BTC daily data")
 dates=[dt.date.fromisoformat(b["day"]) for b in bars]
 if any((dates[i]-dates[i-1]).days!=1 for i in range(1,len(dates))):raise SystemExit("FAIL_CLOSED: missing BTC dates")
 result={"status":"PHASE1_BTC_BASELINE_COMPLETE","strategy":"BTC long-only breakout/MA20 filter; NOT altcoin leader strategy","data":"Binance archived BTCUSDT spot monthly 1d","first_day":bars[0]["day"],"last_day":bars[-1]["day"],"daily_bars":len(bars),"assumed_roundtrip_cost_bps":FEE_BPS,"in_sample":evaluate(bars,2023,2025),"out_of_sample_2026":evaluate(bars,2026,2026),"limitations":["BTC baseline only; no historical daily top-10 membership","Spot OHLCV, not futures mark prices","No funding costs or leverage","No 5m turning point or altcoin TP/SL","No parameter optimization or claim of validated Bitlanglang strategy"]}
 out=ROOT/"historical_backtest_phase1.json";out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
 report=ROOT/"historical_backtest_phase1.md"
 report.write_text("# 历史回测第一阶段：BTC温度过滤基线\n\n**仅BTC基线，非Bit浪浪完整策略收益。**\n\n"+f"样本：{result['first_day']} 至 {result['last_day']}；{len(bars)}日K；假定单笔往返成本{FEE_BPS}bp。\n\n"+"|区间|笔数|收益率|最大回撤|胜率|Profit Factor|\n|---|---:|---:|---:|---:|---:|\n"+ "".join(f"|{key}|{v['completed_trades']}|{v['return_pct']}%|{v['max_drawdown_pct']}%|{v['win_rate_pct']}%|{v['profit_factor']}|\n" for key,v in [("2023-2025",result["in_sample"]),("2026样本外",result["out_of_sample_2026"])])+"\n限制：没有历史每日涨幅榜与5m入场，因此不能据此宣称完整山寨龙头策略有效。\n",encoding="utf8")
 print("PHASE1_BACKTEST_COMPLETED",len(bars),result["in_sample"]["completed_trades"],result["out_of_sample_2026"]["completed_trades"])
if __name__=="__main__":main()
