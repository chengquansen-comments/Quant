"""Assemble local Chinese evidence and a reproducible research package, never live data."""
from .z8_bzr09_withdraw import *
from .z8_bzr07_reproduce import test
def report():
 test();verify(extra)
 summary=readtab(audit,'metrics')
 def grab(src,key,c,phase):
  return next(v for v in src if v['key']==key and v['phase']==phase and v['cost']==c)
 def fmt(key,field,scale=1,phase='full',t=summary):
  return '／'.join(f"{float(grab(t,key,c,phase)[field])*scale:,.2f}"for c in COST)
 def tbl(items,phase='full',t=summary):
  lines=['|路径|主／压年化 %|主／压日历最大回撤 %|主／压 Calmar|主／压年换手 倍|主／压终值倍数|','|---|---:|---:|---:|---:|---:|']
  for k,label in items.items():
   lines.append('|'+label+'|'+'|'.join(fmt(k,f,w,phase,t)for f,w in [('cagr',100),('dd',100),('calmar',1),('turn',1),('multiple',1)])+'|')
  return '\n'.join(lines)
 primary={'JLR96':'JLR96 原冻结对照','E':'E 正式 MS109b，布油按 BNO 代理','G':'G BNO 选标，BZ 成交，去掉资金费','F':'F BNO 选标，BZ 成交和资金费','P':'P BZ 纯价格选标，BZ 成交和资金费','T':'T BZ 含费指数选标，BZ 成交和资金费','M':'M BNO 选标，BZ 开盘价立即成交'}
 cash={'F':'保留布油','C':'仅上市后遇布油留现金','blank':'全窗遇布油留现金','replace':'全窗剔除布油，递补其他正分资产'}
 signal=readtab(rank,'monthly')
 month=['|月检日|BNO %|BZ 价格 %|BZ 含费 %|LLY %|BNO／价格／含费的赢家|','|---|---:|---:|---:|---:|---|']
 for l in range(9):
  t=signal[l::9];month.append('|'+t[0]['date']+'|'+'|'.join(f"{float(v['oil105'])*100:.2f}"for v in t)+'|'+f"{float(t[0]['LLY'])*100:.2f}"+'|'+'／'.join(v['winner'].replace('BNO','油')for v in t)+'|')
 lines='\n'.join(month)
 short=[]
 for k in ('E','F','P','T'):
  r=[grab(summary,k,c,'listing')for c in COST]
  short.append('|'+k+'|'+'／'.join(f"{100*(float(q['multiple'])-1):.2f}%"for q in r)+'|'+fmt(k,'dd',100,'listing')+'%|'+fmt(k,'turn',1,'listing')+'|')
 short='\n'.join(short)
 text=f"""# MS109b 布油信号、合约成交与第三仓优化

2026-12-30 冻结。BZR01 至 BZR09 均为研究，主／压的顺序固定。MS109b 与 JLR96 只读。本研究没有改变月检、策略、调度、账户或在途委托。

**保留 BNO 做 105 期排名，研究账本在上市后切换至 BZUSDT 成交和实际资金费。含费指数可作交叉检查，独立月检样本不足以取代 BNO。** 最接近的两项优化均未通过，暂不推荐升级。

## 一、组合结果

{tbl(primary)}

2021-05-03 至 2026-12-10，1,409 个共同收益期。按 75,000 U 固定交易规模复合逐期收益，终值为初始净值 1 的模型倍数，不能按终值外推大额成交容量。原 109 期代理衔接 1,300 期冻结账本。首日重置高水位。HYPE 前后 1,091／318 期。原 JLR96 用作背景对照，没有为其重算 BZ 成交。MS109b 原版逐日核对通过。E、G、F、P、T 在上市锚点以前的执行账本一致。

年化按实际日历天数。最大回撤包括周末，Calmar 使用共同收盘最大回撤。原账本把第三仓收益在共同收盘结算，周末 BZ 浮盈亏不会另造交易决策或单独抬高周末高水位。F 的 ≥10% 独立回撤为 29／30 次，深回撤 525／614 天，与 E、T 相同。成交金额年换手沿用原三仓口径。全年化、波动调整收益、尾部、深度、恢复、捕获、逐年与分段见 [组合明细](audit/metrics.csv)。表内 oilBudget 是第三仓全部工具的平均实持名义，单列原油请看各路径 intent 文件的 oil 列。

只评价 2026-04-01 至 12-10 的 175 期，不重复年化短窗。

|路径|主／压累计收益|主／压最大回撤|主／压年换手 倍|
|---|---:|---:|---:|
{short}

F 相对 E 全窗终值 +0.048%／+0.368%。原油实际成交后，主成本第三仓固定规模累计贡献比 E 少约 96 U，加密和半导体合计多约 97 U。逐日时序与复合还会改变净值差，不能把组合微增归到布油预测能力。T 相对 F 终值 −0.924%／−1.362%，年化 −0.80／−1.09 个百分点。T 相比 P 同样没有增量。[月度归因](audit/monthly.csv) 按发出决策的月份分组。

## 二、谁赢了月检

{lines}

4 月 1 日前持有 SLV 的月选资格。计入 4 月切换后，九次月检内 BNO、BZ 裸价、BZ 含费三套实际排名分别换标 3、3、5 次。含费版仅 7 月异选，7 月切走、8 月再切回，额外两次切换。7 月决策对应的相对净值贡献约 −1.34%／−1.72%，8 月回补 +0.42%／+0.36%。4 至 8 月的 105 期仍用到了上市前 BNO。9 月 1 日起才有完整 105 期 BZ，至 12 月 10 日仅 70 个收益期和 4 次月检，三种赢家完全一致。期间 F 累计 +10.88%／+8.91%，T 几乎相同，微差来自之前的库存状态。

截至 12 月 10 日，176 次共同收盘若每日重算，含费版有 14 天赢家不同，裸价版 41 天。每日观察没有改成每日换标。12 月 29 日仅作信号观察，BNO +17.44%、LLY +17.23%、BZ 裸价 +0.10%、含费复合 +18.15%，同段固定数量持有的含费收益 +18.35%。12 月 1 日到 29 日，BNO 窗口起点由 39.67 上移到 49.66，收盘回落到 58.32。旧低价滚出和价格下跌同时压低分数。保留用户本月等待复核的决定。详见 [每日排名](rank/daily.csv) 和 [月检记录](rank/monthly.csv)。

## 三、成交与资金费

- [币安 BZUSDT 上市公告](https://www.binance.com/en/support/announcement/detail/e7a10ca855524655ab3dea73add40ef4) 和分钟档始于 2026-04-01 09:10 UTC。[USCF 的 BNO](https://www.uscfinvestments.com/bno) 是布伦特期货基金。两者的移仓、定价与资金费不同。4 月 1 日至 12 月 29 日同收盘 187 个收益期裸价相关约 0.9944，累计 BNO +15.88%、BZ 价格 −13.78%、BZ 含费 +5.13%。高日相关不保证长期排名一致。
- 纽约共同收盘对齐夏令、冬令及提前收市。4 月 1 日以 BNO 收盘作为指数锚，不拼美元绝对价格。之后每期指数乘以（本期 BZ 标记价 − 期内各次标记价乘相应费率之和）除以上期标记价。月初只挑原四标的中 105 期正分最高者。组合对已持有单位结算，多头负费率收款。排名指数不再作为成交损益。[币安资金费接口](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History) 与 [公开分钟行情](https://data.binance.vision/?prefix=data/futures/um/monthly/klines/BZUSDT/) 用于复核。上市后共 392,390 根连续分钟线，1,634 次结算记录，事件时间归至标称整秒。股票复权价按原冻结输入，补充日期用 Yahoo Finance 复权数据，交集相对差低于千万分之一。
- 日线决策不动。次纽约开盘，用 BZ 开盘首笔向外一跳模拟被动单。须实际穿价，单分钟最多取对侧主动成交量估计值的 1%／0.5%，数量步长 0.01，买入最小 5 U。旧仓未卖完继续占资，收盘撤余，下一决策重估。主／压沿用 10／30 基点的仓位成交成本，M 用开盘一次成交做诊断。分钟成交量不能还原盘口排队，成交率属于模拟。模拟挂法不可直接代替正式 GTX 盘口规则。
- F 上市后布油目标成交金额比例 93.29%／87.03%，超过一个最小数量步长的缺额有 3／4 次。资金费净收入 +654.66／+658.41 U，交易成本 221.96／660.88 U，油腿含费净损益 −4,620.54／−5,058.23 U。G 去资金费后，组合年化低约 0.76／0.71 个百分点。M 对 F 的差距也大于 F 对 E 的增益，提示成交模型误差足以改变排序。[逐笔模拟成交](proof/fills.csv)、[逐次结算](proof/funding.csv)、[成交归因](audit/fills.csv)。
- 6 月 24 日 04:00 UTC 没有独立资金费记录，月归档与接口均从 00:00 直接跨到 08:00。未补造。按前收名义约 24,383／24,922 U 做 ±50 基点单次敏感性，约 ±122／125 U。这只是敞口压力估计。无法由缺口断言发生过额外扣费。

## 四、第三仓结构循环

沿用原核心需求、额度、回收和优先级。BZR04 全部在 2021-10-06 开始改动，前 109 期保持统一旧代理，对照与试验均从 2021-05-03 计分。F 作为同成交口径基线。已有仓、当月首次申请、退出后重入分别计数。主成本有 32 次首次、29 次重入、337 次续加，其中低于均线 11、10、121 次。仅 2 次首次和 7 次重入落在月末七天，不能从单次接管推导普遍规律。按月记录不等于独立行情。[触发支持](loop/support.csv)。

{tbl({'F':'原机制＋BZ 成交',**{k:k+' '+v for k,v in modes.items()}})}

按双成本较低 Calmar 选出的 D 为 14.31，低于 F 的 14.36。D 在均线下并失去 105 期第一时把申请减半，额外减仓每天最多 5 点，恢复仍受上游同一额度限制。15、30 日邻域均落后。分仓平均敞口向双方较小者配平后，D 终值仍差 0.87%／1.12%，这是按已扣费收益静态配平的归因。其前三个正贡献块占 95.83%／96.95%。L 年化略升，压力回撤增加 0.18 个百分点，前三贡献约 75%，移除前三后终值增益约 0.002%／0.045%。

D 相对同场景 F，延迟一日终值 −0.65%／−0.80%，积压 −1.30%／−1.34%，第三仓半量成交 +0.49%／+0.94%，剔除布油 −3.62%／−4.01%。执行扰动单列原 1,300 期。1.3 倍冲击下 F 与 D 各有一天在途压力达到 100.57%／100.37%，对应 2021-11-15 决策，风险未解除。沿用加密分钟压力与另外两仓冻结义务，未模拟三仓每分钟同步盯市。这些压力比不代表实际强平概率。[反证](audit/challenges.csv) · [压力](audit/pressure.csv)。

本轮 14 条去重选优路径含 F、11 个机制、两个邻域。六／八块 PBO 为 90%／78.57%。含诊断的 21 条路径八块 PBO 为 37.14%。两者均高于 20%。组合绝对 DSR 很高，因大量收益来自共同双核，不能证明改动有效。D 的 126 期首尾胜率主 36%／36%、压 27%／18%，252 期首尾主 40%／60%、压 40%／40%。63 期分块只衡量敏感性。504 期训练、隔一期、每 126 期重选，8 个留后区间相对 F 滚动 −0.45%／−0.42%，扩展 −3.23%／−3.13%。留后拼接未加入换模型的额外费用。当前独立前瞻为零。[窗口](audit/windows.csv) · [集中度及等敞口](audit/robustness.csv) · [PBO](audit/pbo.csv) · [DSR](audit/dsr.csv) · [滚动](audit/walk.csv)。

## 五、为什么不删除布油

{tbl(cash,t=readtab(extra,'summary'))}

C 是看到上市后损失的诊断。全窗撤回单独在代理段也处理了布油，原双核管理不变。全窗现金和递补都低于 F，说明前段收益抵消了最近的损失。区间起点不应成为禁用原油的交易信号。[分段撤回](withdraw/summary.csv)。BZR09 属于事后归因，不参加先前候选选择。

下一步只做影子记录。独立记录月初赢家、当月新建或重入、真实队列和资金费。完整原生排名至少积累 5 次相互独立的异选事件、跨两个行情阶段后再初筛。仍须满足工作区稳健性和压力门槛。若扣掉最大贡献、计入排队损失或延迟一日后增益消失，停止晋级。没有达到年化增加 20 个百分点或回撤下降 5 个百分点的候选。

## 六、复现与失败记录

研究包内含冻结输入、路径、清单及研究代码，依赖原 Quant 工作区和既有 MS109b、JLR96、JX00 冻结档案。Windows 以项目根目录为工作目录，Python 3.11 和 NumPy 1.26.4。运行下列命令校验或独立重算。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -m tools.soxs_template.z8_bzr07_reproduce verify
python -B -m tools.soxs_template.z8_bzr07_reproduce market
python -B -m tools.soxs_template.z8_bzr07_reproduce all
```

BZR01 为行情，BZR02 为指数，BZR03 为工具与信号拆分，BZR04 为政策组，BZR05 为反证，BZR06–08 为归因与验收，BZR09 为撤回。每个新变体的版本为 @0.1.0，按各目录 protocol.json 内的 Z8.BZR 编号与后缀识别。归档两次失败运行。初版前缀逐位比较受浮点运算顺序影响，R1 的名单缓存未切换且留现金对照误跨上市前，均未使用相关无效比较。R2 对每月赢家逐笔断言；独立验证按分钟成交重算跨时点的资金费。代码及结果由 SHA-256 清单绑定。
"""
 atomic_write(rt/'report.md',text.encode('utf-8'))
 state=dict(asof='2026-12-30',through='2026-12-10',diagnostic_end='2026-12-29',focus='MS109b 布油信号和执行映射',baseline=CTRL,default_research='Z8.JLR96@0.1.0',history=1409,protocols={d.name:verify(d)for d in [feed,rank,trial,opt,check,audit,extra]},failed=['trial','trial-r1'],supported=['F 保留BNO选标，BZ按实际行情和资金费回放','完整105期仅四次月检，零异选'],rejected=['此次不切换含费BZ选标','不增加均线或月末硬门槛','不按短窗停用布油'],watch='L 月末等待的收益集中度与回撤未过',forward=0,bottleneck='独立异选、真实盘口排队、一次未记录的资金费时点',next='积累完整原生窗口和真实执行收据，至少5次独立异选跨两种行情后复核',orders=False,official_change=False)
 atomic_write(rt/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
def package():
 dest=rt/'BZR01-09.zip'
 files=[f for f in rt.rglob('*') if f.is_file()and 'cache'not in f.parts and f.suffix in ['.csv','.npz','.json','.md']and f.name!='sha256.json']
 files+=list(Path(__file__).parent.glob('z8_bzr*.py'))+[cat(d)for d in (feed,rank,trial,opt,check,audit,extra)]
 manifest={f.resolve().relative_to(Path.cwd()).as_posix():digest(f) for f in files}
 atomic_write(rt/'sha256.json',json.dumps(manifest,indent=2).encode())
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in [*files,rt/'sha256.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(dest)as z:
  for k,v in manifest.items():assert hashlib.sha256(z.read(k)).hexdigest()==v
 print(len(manifest),dest.stat().st_size,digest(dest))
if __name__=='__main__':report();package()

