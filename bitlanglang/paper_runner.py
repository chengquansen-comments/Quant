#!/usr/bin/env python3
"""C runnable paper trader: atomic persistent JSON + independent audit status.

Commands:
  python bitlanglang/paper_runner.py --state-dir /var/lib/bitlanglang-paper --once
  python bitlanglang/paper_runner.py --state-dir ./state --init-only
  python bitlanglang/paper_runner.py --state-dir ./state --status
  python bitlanglang/paper_runner.py --state-dir ./state --halt "manual circuit breaker"

No Binance credentials accepted or used. This program never sends orders.
On an always-on host use provided systemd timer; GitHub cron is BEST EFFORT
and delayed polls do not retroactively pretend paper fills at historic opens.
"""
from __future__ import annotations
import argparse,contextlib,datetime as dt,fcntl,json,math,os,pathlib,tempfile,time
import paper_engine as engine
import paper_market as market

def atomic_json(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 encoded=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False,sort_keys=True)+"\n"
 fd,temp=tempfile.mkstemp(prefix="."+path.name+".",suffix=".tmp",dir=str(path.parent))
 try:
  with os.fdopen(fd,"w",encoding="utf8") as f:
   f.write(encoded);f.flush();os.fsync(f.fileno())
  os.replace(temp,path)
  # Also fsync containing directory so power-loss recovery is less fragile.
  fd=os.open(str(path.parent),os.O_RDONLY)
  try:os.fsync(fd)
  finally:os.close(fd)
 finally:
  if os.path.exists(temp):os.remove(temp)

def read(path):
 with path.open(encoding="utf8") as f:
  s=json.load(f)
 engine.require_state(s)
 engine.verify_full_journal(s)
 return s

def markdown(status):
 s=status
 lines=["# Bit浪浪｜实时模拟盘状态","",
        "**PAPER ONLY / NO REAL ORDER / 绝无真实下单权限**","",
        f"- 最近数据同步UTC：{dt.datetime.fromtimestamp(s['last_poll_ms']/1000,dt.timezone.utc).isoformat() if s['last_poll_ms'] else '尚未执行市场采集'}",
        f"- 策略版本：\`{s['strategy_version']}\`",
        f"- 当前状态：**{s['status']}**",
        f"- 观察池：{', '.join(s['leaders_in_pool']) if s['leaders_in_pool'] else '无'}",
        f"- 观察池30天连续冷启动覆盖：{'完成' if s['cold_start_pool_warmup_complete'] else '尚未完成'}",
        f"- 买点二/其他日线候选：{', '.join(s['potential_daily_setup_symbols']) if s['potential_daily_setup_symbols'] else '无'}",
        f"- 当前持仓：{s['open_symbol'] or '空仓'}",
        f"- 已完成模拟交易：{s['closed_trades']}",
        f"- 初始模拟资金：{s['initial_paper_USDT']:.2f} USDT（纯模拟）",
        f"- 当前按最近已处理Mark计权益：{s['equity_paper_USDT_last_mark']:.4f} USDT",
        f"- 单份合约资金：{s['sleeve_collateral_paper_USDT']:.4f} USDT",
        f"- 两份外部储备：{s['external_reserve_paper_USDT']:.4f} USDT",
        f"- 当前资金档位：{s['wealth_tier']}",
        f"- 观察到的最大权益回撤：{s['max_drawdown_pct_observed']:.4f}%",
        f"- 最后标记价日期：{s['last_mark_utc'] or '无'}",
        f"- 错误或风险阻断：{s['last_error'] or '无'}",
        f"- 可追溯哈希账本事件：{s['journal_events']}",
        "",
        "## 运行边界",
        "",
        "- 数据源：Binance公开Spot完整UTC日K全市场排名，Binance USD-M合约5m与Mark，Binance已结算Funding。",
        "- 决策规则：冻结历史P2/P8代理的三项选币门槛、30日观察池、三类买点、下一5m开盘模拟、两档3R、最高5倍及Mark止损。",
        "- **只有实际新5分钟K线窗口才可能开仓；延误的数据只用于恢复持仓和拒绝入场，不能伪装已经成交。**",
        "- GitHub Actions cron不是实时服务保障，存在拥堵延迟和停跑风险；若需长期5分钟可靠采集，必须迁至常驻主机。",
        "- 本系统没有真实盘口、真实交易所账户、真实挂单或清算; 结果不代表实盘可获得收益。",
        "- 如果状态为HALTED，必须核查缺失Mark、费率或余额，再经人工审批修复；**程序不会自动解锁**。",""]
 return "\n".join(lines)

def run(args):
 dest=pathlib.Path(args.state_dir)
 dest.mkdir(parents=True,exist_ok=True)
 lock=dest/".runner.lock"
 with lock.open("a+") as handle:
  fcntl.flock(handle,fcntl.LOCK_EX)
  file=dest/"state.json"
  if file.is_file():
   s=read(file)
  else:
   s=engine.fresh_state(args.initial_capital)
   engine.audit(s,"PAPER_CREATED_NO_REAL_FUNDS",int(time.time()*1000),
                initial_paper_capital=args.initial_capital)
  if args.halt is not None:
   engine.halt(s,int(time.time()*1000),"MANUAL_KILL_SWITCH: "+args.halt)
   result={"status":s["status"],"reason":"USER_REQUESTED_MANUAL_HALT"}
  elif getattr(args,"resume_flat",None) is not None:
   engine.manual_resume_flat(s,int(time.time()*1000),args.resume_flat)
   result={"status":"OPERATOR_RESUMED_FLAT_AFTER_PUBLIC_SOURCE_RESTORED"}
  elif args.init_only:
   result={"status":"INITIALIZED_NO_LIVE_MARKET_FETCH"}
  elif args.status:
   result={"status":"READ_ONLY_STATUS"}
  elif args.once:
   try:
    result=engine.on_poll(s,market.BinancePublic())
   except Exception as exc:
    # Any exceptional state transition is NOT hidden or repaired by inventing
    # fills. Halt until a human investigates the event log and source.
    engine.halt(s,int(time.time()*1000),
                f"PAPER_FATAL_RUN_EXCEPTION: {type(exc).__name__}: {exc}")
    result={"status":"HALTED","reason":str(exc)}
  else:raise ValueError("UNKNOWN_PAPER_MODE")
  engine.verify_full_journal(s)
  engine.require_state(s)
  # State is only persisted by this call after a successful journal integrity
  # check. GitHub workflow commits the state file on its isolated branch.
  atomic_json(file,s)
  status=engine.printable_status(s)
  atomic_json(dest/"latest_status.json",status)
  (dest/"latest_status.md").write_text(markdown(status),encoding="utf8")
  print("PAPER_C_RUN",json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)
  print("PAPER_C_STATUS",json.dumps(status,ensure_ascii=False,sort_keys=True),flush=True)
  if args.status:return 0
  if s["status"]=="HALTED":return 2
  if s["last_error"]:return 3
  return 0

def main():
 ap=argparse.ArgumentParser(description="Bitlanglang P2/P8 read-only realtime paper account")
 ap.add_argument("--state-dir",default="bitlanglang/.paper_state")
 ap.add_argument("--initial-capital",type=float,default=float(os.environ.get("PAPER_STARTING_USDT","10000")))
 g=ap.add_mutually_exclusive_group(required=True)
 g.add_argument("--once",action="store_true")
 g.add_argument("--init-only",action="store_true")
 g.add_argument("--status",action="store_true")
 g.add_argument("--halt",type=str,default=None)
 g.add_argument("--resume-flat",type=str,default=None,help="Manual audited source-only resume, requires flat account and reason")
 args=ap.parse_args()
 raise SystemExit(run(args))
if __name__=="__main__":main()
