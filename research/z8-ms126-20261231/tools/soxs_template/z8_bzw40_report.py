"""Package local evidence for BZW36–40. Reconcile the printed returns to actual 31 curves."""
from .z8_bzw40_verify import *
import re
def all40():
 optimize();build40();audit36();package()
def package():
 dirs=verify40()
 def rows(name,**kwargs):
  return [r for r in readtab(audit40,name)if all(r[k]==v for k,v in kwargs.items())]
 def metric(k,c,ph='full'):return rows('metrics',key=k,cost=c,phase=ph)[0]
 def pair(k,name,m=100,ph='full'):
  return '／'.join(f"{float(metric(k,c,ph)[name])*m:.2f}"for c in cost26)
 titles={'31':'原资格独立','36C':'扩预留、不扩仓','36H':'使用一半超额空间','36F':'上限升至75%','37V':'领先票数','37D':'下行波动','37B':'两项取严','38W':'五日最小值','38M':'五日中位数','38R':'中位数与归还','39T':'短趋势加归还','39V':'投票加归还','39S':'只保留上限与归还','40E':'三项取中位','40R':'附加缺口尾损约束','40P':'分批放开额外额度'}
 summary=[];tr=[]
 for k,desc in titles.items():
  for c in cost26:
   x=metric(k,c);r=ref36(c,k)
   real=(r['nav'][-1]/r['nav'][0])**(365.25/2047)-1
   assert abs(float(x['cagr'])-real)<1.e-10
   item={'版本':k,'说明':desc,'成本':'主'if c=='main'else'压'}
   for field,title,m in [('cagr','年化%',100),('dd','日历最大回撤%',100),('calmar','共同Calmar',1),('turn','年换手倍数',1),('multiple','期末倍数',1),('capture','上涨捕获%',100),('sharpe','夏普',1),('sortino','索提诺',1),('tail05','尾损5%',100),('gross','总名义%',100),('oilBudget','第三仓平均名义%',100),('reserve','平均预留%',100),('deep10','深回撤天数',1),('episodes10','10%以上回撤次数',1),('relative','终值相对31%',100)]:item[title]=round(float(x[field])*m,6)
   item['年化对31增量百分点']=round(100*(real-float(metric('31',c)['cagr'])),6)
   item['筛选期年化%']=round(float(metric(k,c,'design')['cagr'])*100,6)
   item['留后相对31终值%']=round(float(metric(k,c,'late')['relative'])*100,6)
   item['第三仓累计贡献变化U']=round(float(x['third'])-float(metric('31',c)['third']),3)
   summary.append(item)
  tr.append('|'+k+' '+desc+'|'+'|'.join([pair(k,'cagr'),pair(k,'dd'),pair(k,'calmar',1),pair(k,'turn',1),pair(k,'relative',100,'late')])+'|')
 table='\n'.join(tr)
 write(r36,'summary-CN',summary)
 cohorts=[]
 for c in cost26:
  for k in ('39S','40E'):
   z=ref36(c,k);b=ref36(c,'31');dd=np.diff(np.log(z['nav']/b['nav']))
   track=readtab(paths36[k],c+'-'+k+'-capacity')
   for year in sorted(set(v['date'][:4]for v in track)):
    ids=np.array([i+109 for i,v in enumerate(track)if v['date'][:4]==year])
    gap=S*(z['rows'][ids,:3]-b['rows'][ids,:3]).sum(0)
    cohorts.append(dict(key=k,cost=c,year=year,over50=int(sum(z['third'][ids-109]>.500001)),crypto=gap[0],v7=gap[1],third=gap[2],relative=np.expm1(sum(dd[ids]))))
 write(r36,'time-attribution',cohorts)
 instruments=[]
 for c in cost26:
  for k in ['39S','40E']:
   x=ref36(c,k);b=ref36(c,'31');g=readtab(paths36[k],c+'-'+k+'-gate');g0=readtab(e31,c+'-31-gate')
   assert [v['asset'] for v in g]==[v['asset']for v in g0]
   r=defaultdict(float)
   for i,(q,q0) in enumerate(zip(g,g0)):
    for z,v,sign in [(x,q,1),(b,q0,-1)]:
     assert float(v['debt'])<1.e-8 or v['asset']=='CASH'
     sym=v['asset'] if v['asset']!='CASH'else v['actual']
     r[sym]+=sign*z['rows'][109+i,2]*S
   assert abs(sum(r.values())-sum(x['rows'][:,2]-b['rows'][:,2])*S)<1.e-6
   instruments.append(dict(cost=c,key=k,**{symbol:r[symbol]for symbol in assets},total=sum(r.values())))
 write(r36,'instrument-attribution',instruments)
 doc=f"""# BZW36—40　以 BZW31 为基线的第三仓闲置额度研究

2026-12-31　只读研究。三轮优化、一轮精简、一轮抗过拟合设计。

**39S 是本轮历史收益最高的简化路径。** 它把未使用的额外预留归还给核心仓。增益主要来自少数长趋势，用仓增加，最大回撤未改善。第五轮冻结的最差情景筛选回退到 31。没有建议将第三仓正式上限提高至 75%。

[全部路径中文表](summary-CN.csv) · [逐次额外申请](expansion-CN.csv) · [按实际持有标的归因](instrument-attribution.csv) · [逐年损益](time-attribution.csv)

## 组合对照

2021-05-03 至 2026-12-10，同窗 1,409 期，按 75,000 U 固定执行规模、净收益复合。每格按主／压成本排列，沿用 10／30 基点与原组合执行。最大回撤用日历净值，Calmar 用共同收盘。最后一列为 2025 年初至截止日相对 31 的累计终值差。策略为独立研究 @0.1.0 版本，配置写入 00-plan/protocol.json。旧 31 与背景参照 MS109b、F、JLR96 及 30V 直接复用。

|方案|年化 %|回撤 %|Calmar|年换手 倍|留后变化 %|
|---|---:|---:|---:|---:|---:|
{table}

筛选窗截至 2024-12-31，922 期。31 的主／压筛选年化为 266.77%／237.18%，39S 为 272.89%／242.15%。31 的全窗年化为 391.02%／351.70%。旧版 21G 的 261.94% 不属于本轮基线。留后窗从上述收盘归一化，487 个收益期，数据过去已经看过，不能算独立前瞻。39S 的留后相对终值增量为 3.04%／2.87%，63 期循环分块重采样的 95% 经验区间分别约 −0.52% 至 +9.20%、−0.55% 至 +8.82%。

## 三轮优化与精简

1. **36　增加闲置额度的使用。** 原 31 的主成本账本中，第三仓目标至少 49%、同时原有可用空间大于 50% 的共 105 期，集中于 13 个月。该数字只描述覆盖。原双核在途、旧仓、压力闸门和资金需求优先不变。在原可用上限内，36H 开放超出 50% 空间的一半，36F 全额开放，两者均止于 75%。36C 只扩本金预留，将申请仍限制在 50%。全窗 36C 年化反而下降，支持第三仓实际持仓是主要收益来源。
2. **37　按机会与下行风险分配。** 37V 使用原赢家在 84、105、126 期拿到第一的票数占比。37D 用 252 期下行均方根除以 20 期下行均方根，比例不超过 1。37B 取两者更严格的值，均只限制新增上限。三个方案筛选期都落后 36F。
3. **38　判断额度能持续多久。** 38W 取最近 5 个共同收盘可用额度的最低值。38M 用中位数且不超过当天可用空间。38R 再归还没有实际占用的新增预留。保守等待会错过部分上涨。
4. **39　精简。** 39T 只保留 20 期方向，39V 只保留投票比例，39S 去掉新增层全部预测条件。三者都归还未使用的额外预留。按事前容差选中 39S，39V 也在容差内。

39S 仍按 31 决定谁有资格，仍用原 20A 保护。当天预算上限等于原动态可用空间与 75% 的较小者，首档最多 2.5 个组合百分点，随后每日最多增加 5 点。预算不足时按原核心回收规则收回。仅归还超过原 50% 的被动未占用部分，实持及已批准需求占用继续取严。主成本有 127 期目标超过 50%，分布于 15 个月。实际最高标记名义 80.69%，因为持有期间会产生价格漂移。75% 是申请上限，并非盘中硬性仓位上限。

## 收益和风险来自哪里

- 主成本 39S 固定规模累计贡献差额为第三仓 +9,324 U、加密 −1,294 U、半导体 −286 U。压力成本为 +8,795、−1,398、−300 U。39S 和 40E 两档成本均未改变 31 的选标序列。按实际持有工具归因，39S 主成本的第三仓差额中，布油约 +6,432 U，黄金 +2,274 U，白银 +653 U，LLY −34 U。这里用实际目标与旧仓匹配；07-evidence-r1/focus.csv 的事件组按原 MS109b 月选日期分层，仅用于对照。
- 主成本平均第三仓名义从 14.08% 升到 15.70%。主／压终值增量为 9.47%／8.54%，把每仓平均名义静态缩至两路径较小值后仅余 2.90%／2.68%。静态配平使用已扣费收益，不能保证真实调仓也有同样收益。
- 主成本 39S 的相对组合变化按决策年统计，2022 年 +5.71%，2024 年 +0.53%，2025 年 +3.32%，2026 年 −0.29%，其余近零。2022 年和 2025 年是主要贡献阶段。
- 最大回撤没有下降。31 主成本最深回撤在 2021 年 9 月，属于前 109 期共用代理段。只看实际改动的 2021-10-06 后 1,300 期，主／压回撤同样停留在 21.84%／24.13%。主成本全窗深度至少 10% 的回撤次数从 29 到 31，压力从 31 到 32。最差 5% 共同期的平均损失主成本从 6.89% 至 6.95%，压力从 6.94% 至 7.00%。

## 第五轮主动降低集中度和执行退化

在 39S 上构建三条独立规则，并把额度延续条件固定为当日上限和近五期中位数取小。40E 用领先票数比例、下行波动覆盖率、20 期正趋势指示三者的中位数来决定额外额度比例。40R 再限制 20 期负向跳空和 60 期最差一成收益相对自身 252 期的风险扩张。40P 进一步要求受限后的比例不超过近 5 期均值。三版都保留对未使用的额外额度的回收。

截至 2024 年底，将两档成本下正常、延迟、第三仓半量、撤回最佳 63 期块、撤回前三正贡献块的年化对数相对增长取最差值，再扣除相同情景下最大回撤恶化的最大值。低于零则回到 31。40E 在三条新规则里最优，但分值仍略低于零。**不从留后结果倒选。** 40E 相对 39S 将最大正贡献占比从 50.81%／48.72% 降至 47.40%／44.63%，前三仍占 91.20%／92.37%。去前三后，40R 和 40P 两档都转负。40E 的改善不足以通过验收。

|相对 31 的终值增量|39S 主／压|40E 主／压|
|---|---:|---:|
|正常成交|+9.47%／+8.54%|+8.62%／+7.65%|
|延迟一个共同决策|+5.66%／+5.33%|+4.84%／+4.29%|
|第三仓半量成交|+2.57%／+2.57%|+2.20%／+2.21%|
|旧仓积压|+9.69%／+8.64%|+8.82%／+7.75%|
|剔除布油重新选标|+2.08%／+1.17%|+2.16%／+1.41%|
|撤销筛选期最佳贡献块的额外预算，重新回放|+4.00%／+3.74%|+3.90%／+3.61%|
|按全窗收益差撤去前三正贡献块|+0.46%／+0.30%|+0.41%／+0.24%|

执行压力与去布油测试仅比较原 1,300 期。脉冲撤销重新生成后续仓位，分块剔除只对已成收益做归因。39S 的 70%／80% 邻域相对 31 的主成本终值增量为 +8.68%／+9.85%，压力为 +7.93%／+8.75%。本轮 16 条路径的八块 PBO 为 18.57%，本地累计 130 条路径为 4.29%。PBO 与完整组合 DSR 不能抵消收益集中和窗口失败。39S 的 126 期首、尾胜率主成本为 45%／36%，压力为 55%／45%。252 期两档均为 80%／40%。504 期滚动选择、隔一期后回放 126 期，普通选优合计 +3.37%／+3.13%，稳健选择合计 −0.24%／−0.23%，未另计切换策略费用。

39S 和 40E 额外核对 1.3 倍冲击；31 的原 2021-11-15 预算越线仍存在，主／压峰值 100.57%／100.37%。39S 在第三仓批准超过 50% 的决策期内，在途压力最高 45.80%／45.84%。压力按原加密分钟资产和 V7、第三仓冻结义务估算，并非全工具逐分钟盯市或实盘保证金结论。未做任何交易、调度或正式变更。

[全部指标](07-evidence-r1/metrics.csv) · [三仓贡献](07-evidence-r1/legs.csv) · [最差情景设计](05-robust/training.csv) · [集中度及等敞口](07-evidence-r1/stability.csv) · [压力](07-evidence-r1/pressure.csv) · [PBO](07-evidence-r1/pbo.csv)

## 复现

在原 Quant 工作区运行，依赖已有 BZW31、BZR03、MS109b 冻结档案和 NumPy 1.26.4。第五轮最初读取 39S 压力文件时指错目录，改为读取第五轮存放的同一批文件。历史 PBO 归并首次使用了相反的参数顺序，07-evidence-r1 仅修正读取与汇总。原始失败记录保留。所有策略参数、交易记录和筛选口径未随这些修复变化。筛选基准以本报告复核的 31 净值为准。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -c "from tools.soxs_template.z8_bzw40_report import all40; all40()"
```
"""
 for link in re.findall(r'\]\((.*?)\)',doc):assert (r36/link).is_file()
 atomic_write(r36/'report.md',doc.encode('utf-8'))
 state=dict(version='BZW36–40@0.1.0',through=a.dates[-1],goal='在实际闲置风险额度内改善31的组合收益与回撤',results={d.name:verify(d)for d in dirs},confirmed='39S增量主要来自第三仓而非单纯留现。未改善组合回撤，贡献集中。',rejected='以更多筛选变量替代风险独立性验证',research='39S 观察，40E 风险对照',retained='31',next='积累新的独立高闲置期和非布油样本，继续核对核心恢复时的真实退出能力。',forward=0,orders=False,production=False)
 atomic_write(r36/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[v for v in r36.rglob('*')if v.suffix in ('.json','.md','.csv','.npz') and v.name!='manifest.json']+[cat36(d)for d in dirs]
 files+=[Path(__file__).with_name('z8_bzw'+s+'.py')for s in ('36_room','39_40','40_resume','40_audit','40_audit_r1','40_verify','40_report')]
 rec={q.resolve().relative_to(Path.cwd()).as_posix():digest(q)for q in files}
 atomic_write(r36/'manifest.json',json.dumps(rec,indent=2).encode())
 target=r36/'BZW36-40.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in files+[r36/'manifest.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(target)as z:
  for k,v in rec.items():assert hashlib.sha256(z.read(k)).hexdigest()==v
 print(len(rec),target.stat().st_size,digest(target))
if __name__=='__main__':package()

