"""Local, verifiable three-scenario comparison of official MS109b, 30V and new candidates."""
from .z8_bzw35_qa import *
from .z8_bzw35_audit_r1 import evidence
import hashlib,zipfile
def validate_all():
 dirs=[manifest,e31,e32,e33,e34,e35,hold35,evidence,qaDir]
 for q0 in dirs:
  assert sealed35(q0)
  for p,h in read_json(q0/'protocol.json')['data_visibility']['inputs'].items():assert verify(R/p)==h
 for r in readtab(qaDir,'counterfactual'):assert int(r['identityChanged'])==0
 for c in cost26:
  for case in scenarios:
   f=archive35(c,'F',case)
   for k in labels35:
    x=archive35(c,k,case)
    np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-10)
    assert len(x['nav'])==1410 and len(x['cal'])==2048
    assert x['nav'][0]==1 and min(x['nav'])>0
    capital(x,case)
    if k not in ('F','E','30V'):
     logs=daily35(c,k,case);assert len(logs)==1300
     assert not any(float(r['after'])>float(r['allowed'])+1e-8 for r in logs)
  for k in read_json(hold35/'results.json')['results']['tests']:
   x=archive35(c,k);b=loadp(hold35,c,k)
   for col in ('nav','cal','rows','book','third','goal'):np.testing.assert_array_equal(x[col],b[col])
 vals=read_json(e35/'results.json')['results']
 for k,v in vals['scores'].items():
  t=[worst_design(c,k)for c in cost26]
  assert abs(min(r['worst']for r in t)-max(r['penalty']for r in t)-v)<1e-10
 print('Verified complete archives, obligations, locked design objective and historical reruns.')
 return dirs
def output35():
 dirs=validate_all()
 def pick(name,**cond):return [r for r in readtab(evidence,name)if all(r[k]==v for k,v in cond.items())]
 nm={'E':'正式MS109b原代理','F':'MS109b同成交F','30V':'原30V','31':'持有资格独立','32':'独立虚拟目标','33A':'前收盘提名','33B':'连续两日有净额度','34':'只记额度窗口','35C':'三个时钟表决','35R':'分歧时缩小新增','35S':'相邻选票一致'}
 names={'normal':'正常','half3':'第三仓半量','single':'延迟一日'}
 metrics=readtab(evidence,'metrics')
 def m(k,sc,c='main',ph='full'):
  return next(v for v in metrics if v['key']==k and v['scene']==sc and v['cost']==c and v['phase']==ph)
 def pair(k,sc,col,factor=100,ph='full'):
  return '／'.join(f'{factor*float(m(k,sc,c,ph)[col]):.2f}' for c in cost26)
 table=[];report=[];changes=[]
 for k in labels35:
  line=['|'+k+' '+nm[k]]
  for case in scenarios:
   line.extend([pair(k,case,'cagr'),pair(k,case,'dd')])
   for c in cost26:
    r=m(k,case,c);h=m(k,case,c,'late');o=m(k,case,c,'original')
    row={'编号':k,'策略':nm[k],'场景':names[case],'成本':'主'if c=='main'else'压'}
    for key,col,factor in [('cagr','年化%',100),('dd','日历最大回撤%',100),('calmar','Calmar',1),('sharpe','夏普',1),('sortino','索提诺',1),('tail05','尾损5%',100),('turn','年换手倍数',1),('relative','终值相对F%',100),('vsE','终值相对正式MS109b%',100),('vs30V','终值相对30V%',100),('episodes10','回撤达到10%次数',1),('deep10','深回撤天数',1),('gross','平均名义%',100),('reserve','平均预留%',100),('capture','上涨捕获%',100)]:row[col]=round(float(r[key])*factor,6)
    row.update({'1300期年化%':float(o['cagr'])*100,'1300期回撤%':float(o['dd'])*100,'留后终值相对F%':float(h['relative'])*100,'留后终值相对30V%':float(h['vs30V'])*100})
    report.append(row)
    if k in ('31','32','34','35S'):
     changes.append(dict(cost=c,scene=case,key=k,**{base0+'_'+n:float(r[n])-float(m(base0,case,c)[n])for base0 in ['30V','E','F'] for n in ['cagr','dd','calmar','turn']}))
  table.append('|'.join(line)+'|')
 write(project,'summary-CN',report);write(project,'change',changes)
 ledger=[]
 for r in pick('trace',cost='main'):
  if r['key']not in ('30V','31','32','34','35S'):continue
  ledger.append({'方案':r['key'],'场景':names[r['scene']],'决策日期':r['date'],'市场投票':r['ballot'],'策略赢家':r['nominee'],'实际持有':r['position'],'实际库存U':round(float(r['quantityUSD']),4),'可申请上限%':100*float(r['cap']),'核心回收%':100*float(r['refund']),'申请%':100*float(r['request']),'当次目标%':100*float(r['approved']),'预留本金U':round(float(r['reserved']),3),'未平义务U':round(float(r['owed']),3),'下一收盘实持U':round(float(r['atClose']),3)})
 write(project,'identity-CN',ledger)
 table='\n'.join(table)
 doc=f"""# BZW31—35　持有资格与实仓解耦

2026-12-31 · 三轮优化、一轮精简、一轮主动抗过拟合

**建议用 31 的持有资格规则作下一轮结构研究的起点，32 作虚拟账本对照。** 两者均解决了本次半量情景中由残仓改变申请标的的问题，未解决所有真实持仓差异，也未消除回撤和收益集中风险。保留原正式策略。

[完整双成本对比](summary-CN.csv) · [相对三个基准的变化](change.csv) · [关键日资格与库存](identity-CN.csv) · [逐期分歧](07-audit/divergence.csv)

## 1　组合收益、回撤与口径

下表各格为主／压成本，单位 %。同一场景相邻两列分别为年化和日历最大回撤。正式版 E 完整复用 MS109b 已封存的三种历史路径；F 保持同一正式策略与审批规则，将布油腿自上市后改用 BZUSDT 实际量价与已记录资金费回放。30V 及全部候选均与 F 同成交口径。E 和 F 分列，避免把工具替换的损益归到策略改造。

|方案|正常年化|正常回撤|半量年化|半量回撤|延迟年化|延迟回撤|
|---|---:|---:|---:|---:|---:|---:|
{table}

- 2021-05-03 至 2026-12-10，1,409 个共同收益期。首日归一化，前 109 期代理统一保持原路径。2021-10-06 起 1,300 期进行机制替换与成交压力回放。原始 1,300 期年化与回撤、HYPE 前后、BZ 上市后 175 期另见 [完整分段](07-audit/metrics.csv)。固定 75,000 U 执行，日收益复合，主／压成本沿用 10／30 基点。组合年化不是第三仓单独收益。
- 正常场景按原成交模型。半量指第三仓每次减仓只执行一半，有待卖库存的轮换不能提前动用卖款，没有待卖库存时新增也只执行一半。延迟沿用正式档案 single 整体多等一个共同日的时钟，包含相应的资金授权与核心回收变化。两种压力分开。并未假设每笔真实订单都能成交。
- 仅在日级共同收盘决策。84、105、126 期各自取正收益第一名，平票优先中间周期；多数周期都没有正分赢家时留现。续持资格要求同资产在至少两个周期为正。保留 20A 破位期暂停新增和首笔限额，原核心回收及风险审批优先。BNO 为信号工具。历史盘口无法重建完整排队，2026-06-24 单次资金费时点缺口沿用原处理。母策略、审阅及交易未修改。

## 2　为什么半量时选错了标的

2021-11-23 首次出现身份差异，两路均无新增。12 月 7 日首次在双方都有正目标时发生冲突。主成本半量回放只剩约 0.58 U 的 LLY，30V 仍把它当成有权续持的赢家。市场投票已经选出 BNO。31 和 32 当天申请 BNO，同时依旧锁住 LLY 义务。因半量先退旧，12 月 15 日决策才具备完全清仓后的实际买入条件，12 月 16 日收盘前才有布油实仓。2022 年 1 月 3 日，原 30V 半量路径仍持有 LLY，两条解耦路径已经持有 BNO。

|主成本诊断|30V|31|32|34|35S|
|---|---:|---:|---:|---:|---:|
|正常与半量同时申请且标的不同|173／704|0／683|0／683|0／687|0／680|
|正常与半量只有一边申请|26|26|26|39|24|
|正常与半量实际同时持仓、标的不同|212／703|121／699|121／699|121／701|116／694|
|正常与延迟同时申请且标的不同|46／653|13／652|13／652|11／653|11／650|

分母仅统计双方都有相应申请或持仓的日期。申请比较使用决策时提出的正需求，实际持仓指收盘决策前的已成交库存。**零选标分歧不意味着成交路径相同。** 释放时点、实际额度、净回收要求和交易余量仍可不同。延迟的 13 天来自 2022 年 7 月下旬至 8 月初，以及 2024 年 10 月初两段。正常路径在 2022-07-19 预算归零，延迟路径仍有 8.28%。2024-10-03 两边净可申请额度不同。

### 独立因果检查

固定每条路径的上游额度、回收要求和当日行情，重新输入零库存与人工错标库存。31、32、34、35C、35R、35S 合计 46,800 个决策点，身份变化 0 次，申请规模变化 20,736 次。另核对把新占资限制单独应用到原 30V 既有决策，原步长后没有一日额外受限。该检查隔离了同一输入下的库存影响，并不主张实际成交永远不会通过双核心反馈影响下一日的可用资金。[库存干预测试](08-diagnostics/counterfactual.csv) · [原步长检查](08-diagnostics/baseline.csv)

## 3　三轮优化与精简

**31　只保存持有资格。** 从零时有净新增额度才取得资格。原资产双周期仍为正且上游批准上限仍为正时可续持；上限归零当日即终止原资格。实际数量只参与执行规模、交还与未平义务。重新有钱时重新投票。原持仓未退不能作为自动续持理由，也不能重复占用同一笔可用资金。

**32　独立虚拟目标。** 在 31 的原则上，另记虚拟标的和目标比例，按已完成信号价格更新。先扣除核心回收约束，受首 2.5 点、续加 5 点与破位保护限制，再与当前实际可执行申请取严。虚拟余额没有交易权，不能抵消真实未平义务，也不参与实际盈亏。正常回放较 31 年化仅多约 0.005 点。半量时多约 0.66／0.58 点，延迟时反而低 0.18／0.08 点。

**33　接管时点。** 33A 先看前一收盘候选是否仍有资格，33B 要求连续两个收盘均有净可用资金后才首次取得资格。33B 在正常与半量场景历史年化较高，延迟执行时退步，说明多等一次并不能通用地解决问题。

**34　拿掉虚拟金额。** 用上游总额度是否为正决定是否开启持有周期，撤去净需求对提名时点的限制。真实下单仍要求净额度。34 正常年化接近 30V，延迟时略优于 31，半量时落后。只看制度简洁性和三场景平衡，31 更适合作为后续研究起点。

## 4　第五轮改变决策规则，专门压低过拟合风险

在已冻结的 30V 标的投票之外，再给持有资格设置三种时钟，分别由 32、33A、33B 生成。三套时钟共享可观察的上游预算，各自形成虚拟申请。不同意真实库存直接投票。

- 35C 在三种提名间投票，现金也是一票。没有多数时采用 32 的提名。相同提名的目标取平均。
- 35R 在 35C 基础上，仅将新增部分按支持比例缩小，存量不因此强制平仓。
- 35S 在从零接管前要求最近两次市场选票相同。已有合法持有资格的标的继续按双周期正收益条件续持。

筛选窗口截至 2024-12-31。以相对 F 的年化对数增量为单位，取双成本下正常、半量、延迟、去掉最佳 63 期贡献块、撤去 2024 年 9 月收益差的最小值，再扣除从正常转为半量或延迟的最大相对退化。零分为回退基准。用于设计比较的惩罚值不等于组合年化。

|路径|最差条件扣除执行退化后，年化对数百分点|
|---|---:|
|原 30V|−7.77|
|31|−0.73|
|32|−0.74|
|34|−0.72|
|35C|−0.73|
|35R|−0.88|
|35S|−0.70|

35S 在第五轮得分最高，但未超过零。历史留后区间没有用于替换冻结选择。[优化分量](05-robust/training.csv) · [锁定记录](05-robust/results.json)

## 5　复核改善来自哪里

32 对原 30V 的全窗主／压终值变化，正常 −0.28%／−0.36%，半量 +32.74%／+30.38%，延迟 +7.11%／+6.77%。半量的主成本第三仓固定规模累计贡献改善约 18,859 U。剔除 2022 年一季度决策对应的增量后，半量终值仍多 11.01%／9.35%，延迟只多 0.34%／0.35%。剔除为归因，并未重演后续库存。[关键阶段](07-audit/withdrawals.csv) · [31 到 32 的边际变化](07-audit/incremental.csv)

- 2025-01-02 至 2026-12-10 共 487 个历史留后收益期。32 半量终值比 30V 高 2.45%／1.05%，但比正式 E 低 8.74%／9.40%，比同成交 F 变化 +1.34%／−0.03%。同一窗口的正常及延迟相对 30V 都略低。此前见过这些行情，独立前瞻为零。
- 半量下相对 F，32 的最大正贡献块占 28.32%／28.72%，前三占 53.88%／55.69%，126、252 双端胜率均达到 60%。正常路径前三贡献仍约 87%，延迟约 82%，且移到相邻周期中心 84 或 126 后正常收益均落后 F。正常、半量、延迟三场景不能相互替代验收。
- 32 的半量压力成本回撤约 24.76%，高于 30V 的 24.38%。31、32 与 35S 正常路径仍有 2021-11-15 的分钟在途压力超限，主／压峰值约为 100.57%／100.37%。压力上限是模型中的资金约束，不能当成强平概率。
- 本轮正常路径八块 PBO 65.71%，半量 57.14%，延迟 27.14%，累计 111 条去重正常路径为 28.57%。均未满足 20% 上限。滚动 504 期训练、隔一期、126 期重选，允许回退时八折均选 F。折间拼接未计策略切换成本。未达到全面升级要求。

[分窗统计](07-audit/metrics.csv) · [分仓贡献](07-audit/legs.csv) · [等敞口与集中度](07-audit/stability.csv) · [PBO](07-audit/pbo.csv) · [参数及资产篮子](07-audit/sensitivity.csv) · [压力](07-audit/pressure.csv)

## 6　复现与状态

版本均为 @0.1.0，包含 BZW31、32、33A、33B、34、35C、35R、35S。三个场景复用官方 MS109b 与 30V 的冻结证据。审计首次运行的邻域文件名连字符不匹配，已在 07-audit-r1 只更正读取路径并保留失败记录。没有改动任何策略模拟、注册、调度、仓位检阅或委托。

依赖 H 盘 Quant 原有研究工程、MS109b 及 BZR/BZW 冻结档案和 NumPy 1.26.4。以下命令复用已有结果并校验，缺少的本轮路径才会执行。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -m tools.soxs_template.z8_bzw31_ticket
python -B -m tools.soxs_template.z8_bzw35_robust
python -B -m tools.soxs_template.z8_bzw35_audit_r1
python -B -m tools.soxs_template.z8_bzw35_qa
python -B -m tools.soxs_template.z8_bzw35_report
```
"""
 doc=doc.replace('(07-audit/','(07-audit-r1/').replace('不同意真实库存直接投票','真实库存不参与投票')
 for f in re.findall(r'\]\((.*?)\)',doc):assert (project/f).is_file(),f
 atomic_write(project/'report.md',doc.encode('utf-8'))
 state=dict(version='BZW31-35@0.1.0',through=a.dates[-1],objective='隔离续持资格与实际未平库存，原30V多周期投票不变',evidence={d.name:verify(d)for d in dirs},observations=['固定上游预算时没有因残仓改变身份','31与32半量路径的选标差异消除，实际库存仍存在差异','延迟带来上游预算变化'],unresolved='独立持有资格机制的跨行情稳定性和尾部约束',research='31为简洁起点，32为虚拟账本对照，35S为抗退化观察',retained='F',robustFallback='F',bottleneck='正常与延迟贡献集中，邻域失效，缺少独立前瞻',next='固定31与32观察新现金回收及错位成交，不基于单一事件调参',forward=0,production=False,orders=False)
 atomic_write(project/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[f for f in project.rglob('*')if f.is_file()and f.suffix in('.json','.md','.csv','.npz')and f.name!='manifest.json']+[link35(d) for d in dirs]
 files+=[Path(__file__).with_name('z8_bzw'+s+'.py')for s in ('31_ticket','35_robust','35_audit','35_audit_r1','35_qa','35_report')]
 manifest0={q.resolve().relative_to(Path.cwd()).as_posix():digest(q)for q in files}
 atomic_write(project/'manifest.json',json.dumps(manifest0,indent=2).encode())
 path=project/'BZW31-35.zip'
 with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in files+[project/'manifest.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(path)as z:
  for key,v in manifest0.items():assert hashlib.sha256(z.read(key)).hexdigest()==v
 print(len(files),path.stat().st_size,digest(path))
if __name__=='__main__':output35()

