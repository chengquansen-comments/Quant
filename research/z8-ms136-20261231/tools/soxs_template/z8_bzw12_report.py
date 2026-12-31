"""Offline verification and delivery of BZW09 through BZW12."""
from .z8_bzw12_audit import *
def integrity():
 dirs=[plan9,atime,books,scenes9,secondary,review9]
 for path in dirs:
  assert ready9(path)
  for d,h in read_json(path/'protocol.json')['data_visibility']['sources'].items():assert verify(R/d)==h
 for c in costs9:
  base9=loadp(trial,c,'F')
  for k in families:
   led=loadp(books,c,k)
   np.testing.assert_array_equal(led['rows'][:109],base9['rows'][:109])
   x=readtab(books,c+'-'+k+'-permission');assert len(x)==1300
   for i,r in enumerate(x):
    old=float(r['held']);req=float(r['request']);amount=float(r['approved'])
    assert -1.e-10<=amount<=req+1.e-10 and req<=float(r['step'])+1.e-10
    assert abs(min(old,float(r['raw']))+amount-led['third'][i])<1.e-8
    if k.startswith('10')and old<=1.e-8:assert abs(amount-req)<1.e-8
    if k.startswith('11')and old>1.e-8:assert abs(amount-req)<1.e-8
    if k=='11'and old<=1.e-8 and req>1.e-8:
     assert abs(amount-req*min(float(r[n]) for n in ('volFactor','gapFactor','tailFactor')))<1.e-10
    if k=='10' and old>1.e-8 and req>1.e-8:
     rate=(float(r['profit'])-(.002 if c=='main'else .006))/float(r['vol'])
     assert abs(amount-req*min(1.,max(0.,rate)))<1.e-10
   assert min(led['book'][:,4]-led['prior']*S)>-1.e-6
   assert min(led['nav'])>0
   assert np.max(abs(led['nav']/led['cal'][a.eng.days]-1))<1.e-8
  a0=readtab(books,c+'-F-permission')
  np.testing.assert_allclose([min(float(z['held']),float(z['raw']))+float(z['approved'])for z in a0],base9['third'],atol=1.e-9)
  # Recompute several risk snapshots with independent slices of the historical ETF panels.
  f=np.load(feature);m=np.load(panel0)
  for i in [0,300,1186,1299]:
   q=f['px'][max(0,i-252):i+1,:4];op=f['op'][max(0,i-252):i+1,:4]
   if len(q)<253:
    shift=f['px'][0,:4]/m['cl'][-1]
    q=np.r_[m['cl'][-253:-1]*shift,q];op=np.r_[m['op'][-253:-1]*shift,op]
   x=np.log(q[1:]/q[:-1]);g=np.log(op[1:]/q[:-1]);g[g>0]=0
   for h in (15,20,30):
    sz=math.ceil(h*.3);v=np.c_[x[-h:].std(0,ddof=1),np.mean(g[-h:]**2,axis=0)**.5,-np.sort(x[-3*h:],axis=0)[:sz].mean(0)]
    np.testing.assert_allclose(self_risk(h)[i,:,:3],v,atol=1.e-12)
 print('Passed: hashes, controls, causal prices, inventory and budget limits, grants, daily compounding.')
 return dirs
def details():
 out1=[]
 for c in costs9:
  idx=load_rows(c);baseline=loadp(trial,c,'F')
  for k in ('09','10','11','12'):
   x=loadp(books,c,k)
   for group in ('silver','oil','other'):
    keep=[q['case']==group for q in idx]
    contribution=(x['rows'][:,:3]-baseline['rows'][:,:3])[keep].sum(0)*S
    v=np.diff(np.log(x['nav']/baseline['nav']))[keep].sum()
    out1.append(dict(cost=c,key=k,slice=group,crypto=contribution[0],v7=contribution[1],third=contribution[2],relative=np.expm1(v)))
 write(folder,'case-attribution',out1)
def assemble():
 paths=integrity();details()
 text="""# BZW09—12　资金什么时候到，第三仓应当何时买

2026-12-30　只读研究 · 2021-05-03 至 2026-12-10 · 主成本／压力成本

**保留现有月选和资金回收规则。** BZW11 缩小首笔能缓冲少数冲击，尚未证明它有足够稳定的净增益。BZW10 以持仓浮盈作为加仓前提，长期代价较大。组合版 BZW12 未达标，没有建议晋级的策略。

## 1　资金释放与实际买入

按第三仓可申请的预算从零恢复为正，识别资金重新可用的日期。预算已受双核心实际占用、第三仓上游许可与步长影响，不能把每次增长都归因为核心减仓。实际委托需求还要扣除核心恢复所需额度。统计每段首次新增，延迟以共同交易日计。主成本 64 段包含 2021-10-06 交接首段，去掉后为 63 次。

|可申请后实际发生的事|主成本|压力成本|
|---|---:|---:|
|额度从零开始的区段|64|61|
|首次决策有新增，下一交易日执行|41|40|
|多等一个决策才提出新增|12|13|
|多等两个决策|4|3|
|本段始终未产生新增|7|5|

主成本第一天有 16 次首次、25 次重入、22 次空仓无目标和 1 次存量未退。统计从额度恢复起次日开盘买入同一赢家，到第 5 个共同收盘的独立净收益。比较同月同一资产的其他日期，各月按对应事件数加权。该对照只用于评估机会，不能用事后日期选择实际买点。

|主成本分组|样本|未来 5 期均值|同月对照|差额|双侧置换 p|
|---|---:|---:|---:|---:|---:|
|额度从零恢复|64|−0.11%|+0.80%|−0.91 点|0.240|
|去掉交接首段|63|−0.16%|+0.82%|−0.97 点|0.221|
|只保留不重叠的恢复日|54|+0.39%|+0.60%|−0.22 点|0.794|
|剔除白银、布油焦点行情及跨界标签|44|+0.52%|+0.60%|−0.08 点|0.886|
|第一天有新增|41|−0.98%|+0.83%|−1.81 点|0.075|
|第一天未新增|23|+1.44%|+0.66%|+0.77 点|0.397|

压力成本有新增的 40 段，差额为 −2.13 点，单项置换 p 约 0.036。剔除两段行情后 p 约 0.125，取不重叠窗口后约 0.241。4,000 次同月同资产循环移位置换保持局部聚集。多重观察、行情重叠及同市场条件共同影响申请与收益，不能据此做因果推断。主成本所有恢复日的未来 20 期均值 +3.83%，同月对照 +3.20%，不支持把所有释放统一推迟。日历、逐日预算与分组见[时点](01-clock/days.csv)、[区段](01-clock/spells.csv)、[同窗比较](01-clock/paired.csv)。

## 2　四个假设的完整组合结果

研究比较固定 75,000 U 执行规模，日收益连续复合，期初净值和高水位重置。前 109 期共用原代理，候选自 2021-10-06 的原 1,300 期执行账本开始改变行为。HYPE 实际入篮前后 1,091／318 期，BZ 上市后 175 期。日历回撤含周末，Calmar 用共同收盘。年换手为全年累计交易金额除以账户规模的年均倍数。保留双成本 10／30 基点、原保证金和归还约束。

|版本|年化 %|最大回撤 %|Calmar|年换手 倍|
|---|---:|---:|---:|---:|
|正式研究参照 JLR96|355.68／315.50|23.49／23.74|15.14／13.29|43.36／42.97|
|原 MS109b，BNO 代理|383.22／343.83|22.93／23.96|16.71／14.35|41.88／41.60|
|F，BNO 选标与 BZ 执行|383.27／344.12|22.93／23.96|16.71／14.36|41.85／41.57|
|09　新增额度多等一次确认|384.12／345.25|22.93／24.20|16.75／14.26|41.54／41.28|
|10　浮盈决定续加|373.60／332.20|22.93／24.16|16.29／13.75|40.36／39.96|
|11　只调首次及重入首笔|384.02／344.71|22.93／23.97|16.75／14.38|41.81／41.52|
|12　首笔与浮盈规则组合|374.10／332.58|22.93／24.17|16.31／13.76|40.24／39.83|

JLR96 为历史参照。直接判断增量使用 F。BNO 产生原油排名与风险输入，上市后用 BZUSDT 的分钟成交量、穿价和实际已记录资金费回放，未平仓继续占用。历史队列不能复原，资金费 6 月 24 日 04:00 UTC 的单次缺口没有插补。其余资产沿用原账本。独立现金观测用同路径已实现的核心收益与调拨费用，将第三仓损益置零。该归因固定真实路径，不重新分配空余现金。[全指标](04-audit/summary.csv) · [逐年](04-audit/year.csv) · [分仓和预留](04-audit/legs.csv)

## 3　增量来自哪一仓

下表为主成本相对 F 的逐日固定规模净损益差额累计，单位 U。半导体已扣因第三仓调拨产生的 V7 费用，第三仓剥离该费用。与模型复合终值不同。

|版本|加密|半导体|第三仓|合计|
|---|---:|---:|---:|---:|
|09|+52|+1,886|−987|+950|
|10|+1,418|+1,839|−11,550|−8,294|
|11|+73|+521|+107|+702|
|12|+1,387|+2,705|−11,886|−7,794|

**09** 当期增加申请不得使用刚释放的增量，下一共同日再确认。缩减和存量优先，随时服从回收。收益增加主要来自半导体，第三仓实际少赚。去掉焦点行情，主／压组合相对终值变为 −0.89%／−0.67%。

**10** 不主动压缩存量。以当日收盘相对实际平均买入成本的浮盈，扣双边摩擦估计后除以标的自身 20 日对数收益标准差，裁剪至 0—1，只控制原本可增加的部分。它不把历史已收资金费当作价格浮盈。只要求覆盖交易成本的宽松版也降至 376.84%／335.80%。原账本中浮盈不足以覆盖费用的 127 个可用加仓观测，后 5 期均值仍为 +0.67%，其中 125 个有完整 20 期标签，均值 +5.72%。短期亏损并不等于随后缺乏盈利机会。观测有重叠。[成本与机会](04-audit/profit.csv)

**11** 从零建仓或清仓后重入时，用三个无量纲比例中最严格的一项限制首笔，最大为原申请的 100%。分母为当前风险，分子为该资产过去 252 个已完成收益期的对应风险。三个分母依次为 20 日收益波动率、20 日负向隔夜跳空均方根、60 日最差一成日对数收益平均损失。仅使用收盘已知行情。首次后回到原始步长与上限。主成本 31 次首次与 30 次重入，分别有 24、26 次被压缩。缩小涉及 50 笔，平均第一收盘实持从 2.28% 降到 1.60%，第二收盘差距降至 0.37 点，第五收盘仅约 0.25 点。统计仅追踪同一赢家尚在的窗口，分别有 50、49、48 笔，包含归零。

**12** 从零用 11，有仓续加用 10，两项互斥，不重复缩放。浮盈门槛引发的收益损失压过了首笔保护。相同平均分仓敞口下，净终值仍落后 0.70%／4.49%。这是按成本后分仓收益做的事后配平。原 15／45 和 30／90 期风险邻域也落后。

## 4　两次实盘相关行情与事后固定缩量反证

- 2026-01-29 白银重入，低开风险约束最紧。申请由 2.50% 限至 1.22%。主成本第一收盘实持从 1.79% 降至 0.87%，第三仓当期净贡献多约 127 U。第 5 个收盘两者均为空仓。
- 2026-05-29 布油重入，历史左尾约束最紧。申请由 2.34% 限至 1.35%。第 5 个收盘实际持仓 16.57% 与 15.63%，第 10 个收盘已回到 7.45% 与 7.45%。6 月持续持仓的损失很难仅靠首笔控制解决。

固定缩量版按动态版累计首笔申请金额校准，主／压固定保留比例约 74.93%／74.65%。两个版本首笔合计相差不到 0.06%。这是使用全历史的反事实对照，不能提前从历史取得系数。固定版年化 383.75%／344.49%。动态版终值只多 0.30%／0.27%，第三仓自身累计损益只多约 5 U／少约 6 U。动态版相对 F 的改善大部分来自核心仓。剔除白银与布油两段后，组合相对终值仅 +0.10%／+0.01%。

[首单许可与成本](02-book/main-11-permission.csv) · [后续敞口](04-audit/starterMean.csv) · [逐笔跟踪](04-audit/starter.csv) · [匹配首单](05-first-control/notional.csv) · [焦点行情归因](case-attribution.csv)

## 5　反证与验收

- 09、10、12 的压力 Calmar 均下降。11 的压力 Calmar 增约 0.02，远低于年化增加 20 点或回撤降低 5 点的研究目标。
- 11 的 63 期正贡献块中，最大块占 41.67%／47.98%，前三占 71.42%／79.74%。去前三后组合终值增益仅 0.09%／0.01%。126 期末端胜率两档均为 54.55%，252 期压力末端为 40%。11 的邻域和延迟仍有小幅收益，不能弥补集中度和窗口失败。
- 12 在原 1,300 期同场景的一日延迟、第三仓半成交、旧仓积压情景，组合相对终值分别为 −10.63%／−12.98%、−10.12%／−12.21%、−9.35%／−11.14%。12 与 F 的在途分钟压力均于 2021-11-15 决策日超过模拟预算，峰值 100.57%／100.37%。保留原加密分钟及其他两仓义务口径，不能解释为实际强平概率。
- 本轮冻结的 11 条路径八块 PBO 12.86%。加入本地可复核的布油及第三仓历史试验共 42 条去重路径，六／八块 PBO 35%／30%，超过 20%。这是本地诊断，未把全部历年搜索纳入。绝对组合 DSR 较高，不能证明第三仓的边际价值。
- 先训练 504 期，隔一期，每 126 期重新选择较低双成本 Calmar 最好的路径。扩展训练的八个时序留后窗口合计相对 F 终值 +0.23%／+0.15%，滚动训练 +1.70%／+1.95%。按各路径原库存拼接，未额外扣除切换策略的代价。没有独立前瞻证据。

[稳健性](04-audit/stability.csv) · [执行压力](04-audit/execution.csv) · [分钟压力](04-audit/pressure.csv) · [累计 PBO](04-audit/pbo.csv) · [DSR](04-audit/dsr.csv) · [滚动](04-audit/walk.csv)

## 6　研究建议与复现

停止把浮盈设为普遍加仓条件，暂不继续微调首笔风险窗口。下一步应先核算持续亏损阶段是否有足够大的可避免损失，按同预算比较“首次建仓后仍未确认修复的累计新增”与“已经持有的存量”。只有跨独立行情仍达到收益空间门槛，才值得提出新的状态规则。

各路径版本为 @0.1.0。BZW09、10、11、12 及拆分对照在 00-plan/protocol.json 冻结。11 的固定缩量、额外延迟与邻域在 05-first-control 单独注明事后性质。全部为研究，未改正式策略、检阅、交易或自动调度。依赖本地 Quant 项目既有 BZR 和 BZW01—08 原始档案、Python 与 NumPy 1.26.4。已有档案按哈希复核，缺失的未完成路径才执行。项目根目录下依次运行如下命令。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -m tools.soxs_template.z8_bzw09_book
python -B -m tools.soxs_template.z8_bzw09_clock
python -B -m tools.soxs_template.z8_bzw11_control
python -B -m tools.soxs_template.z8_bzw12_audit
python -B -m tools.soxs_template.z8_bzw12_report
```
"""
 atomic_write(folder/'report.md',text.encode('utf-8'))
 state=dict(version='BZW09-12@0.1.0',through='2026-12-10',goal='分离额度释放、存量持有、续加与首笔风险',history=[1409,109,1300,175],results={p.name:verify(p)for p in paths},supported=['浮盈不足的加仓仍存在反弹价值','首笔调整不能约束后续风险累积'],rejected=['统一延迟释放','浮盈前置门槛','联合规则12'],watch='11 仅首笔，增量小且集中',limits='独立样本不足，回放分钟压力仍超预算，未达材料性改善',next='先核算首笔后新增敞口的可避免损失，再决定是否开发新机制',orders=False,official=False,forward=0)
 atomic_write(folder/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[f for f in folder.rglob('*')if f.suffix in ('.csv','.npz','.md','.json') and f.name!='manifest.json']+[bind9(d)for d in paths]+[Path(__file__).with_name('z8_bzw'+k+'.py')for k in ['09_book','09_clock','11_control','12_audit','12_report']]
 manifest={p.resolve().relative_to(Path.cwd()).as_posix():digest(p)for p in files}
 atomic_write(folder/'manifest.json',json.dumps(manifest,indent=2).encode())
 bundle=folder/'BZW09-12.zip'
 with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED,compresslevel=3)as z:
  for p in files+[folder/'manifest.json']:z.write(p,p.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(bundle)as z:
  for f,h in manifest.items():assert hashlib.sha256(z.read(f)).hexdigest()==h
 print(len(manifest),bundle.stat().st_size,digest(bundle))
if __name__=='__main__':assemble()

