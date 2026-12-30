"""Local Chinese index, checksums and resumable state, BZW21–25."""
from .z8_bzw25_verify import *
import re
def continue_study():
 run21();fourth();stress25();validate_pair();withdrawal25();score25();deliver25()
def deliver25():
 runs=qa25()
 labels={'F':'同成交基线','20A':'上轮仅停新增','20G':'上轮主动减仓','21A':'连续监测，暂停新增','21G':'连续监测，主动减仓','21R':'持续到价格修复','22F':'从零重选，月初照常换标','22T':'从零重选加20期确认','22H':'从零重选，有仓续持','23M':'月度双条件换标','23W':'周度双条件换标','23D':'每日双条件换标','24B':'去掉预警','24T':'只保留月度挑战确认','24F':'22H 去掉预警','24U':'退回原月检','E':'MS109b 原代理','11':'首笔风险对照','JLR96':'原研究参照'}
 def find(d,table,**kw):return [r for r in readtab(d,table)if all(r[k]==v for k,v in kw.items())]
 main=readtab(final25,'summary')
 def row(c,k,period):return next(r for r in main if r['cost']==c and r['key']==k and r['scope']==period)
 def pair(k,metric,factor=1.,period='full'):return '／'.join(f'{float(row(c,k,period)[metric])*factor:.2f}'for c in costs9)
 table=[];csvrows=[]
 for k,label in labels.items():
  if k not in ('11','E','JLR96'):
   table.append('|'+k+' '+label+'|'+'|'.join([pair(k,'cagr',100),pair(k,'dd',100),pair(k,'calmar'),pair(k,'turn'),pair(k,'relative',100,'late')])+'|')
  for c in costs9:
   x=row(c,k,'full');u=row(c,k,'design');z=row(c,k,'late')
   e={'编号':k,'方案':label,'成本':'主'if c=='main'else'压力'}
   for title,col,factor in [('年化%','cagr',100.),('日历最大回撤%','dd',100.),('回撤超过10%次数','episodes10',1),('深回撤天数','deep10',1),('Calmar','calmar',1),('夏普','sharpe',1),('索提诺','sortino',1),('终值倍数','multiple',1),('全窗相对终值%','relative',100),('换手倍每年','turn',1),('第三仓名义占比%','oilBudget',100),('预留占比%','reserve',100),('5%尾损均值%','tail05',100),('上涨捕获%','capture',100)]:e[title]=round(float(x[col])*factor,6)
   e.update({'筛选期净值增量%':round(float(u['relative'])*100,5),'留后期净值增量%':round(float(z['relative'])*100,5),'第三仓固定规模累计差额U':round(float(x['third'])-float(row(c,'F','full')['third']),2)})
   csvrows.append(e)
 write(root21,'summary-CN',csvrows)
 comparison='\n'.join(table)
 doc=f"""# 第三仓重新选标与持有资格　BZW21—25

2026-12-30 冻结。三轮优化，一轮精简，一轮单独验证。**保留原月检。全窗收益最高的新路径 22H 依赖一次白银续持，无法通过抗过拟合验收。**

[汇总 CSV](summary-CN.csv) · [逐日仓位差异](positions-CN.csv) · [单次换标反证](05c-withdrawal/event.csv) · [验证窗口](06-audit/windows.csv)

## 口径与选择顺序

沿用 Z8.MS109b@0.1.0 的三仓账本。直接增量对照 F 为 Z8.BZR03-F@0.1.0，布油用 BNO 信号，2026-04-01 锚点后用 BZUSDT 实际行情、已记录资金费和分钟被动成交模拟。历史盘口排队未知，6 月 24 日缺独立的一笔费率时点记录，沿用原处理。正式 MS109b 代理和 JLR96 原档仅作背景对照。其他标的交易沿用原账本。固定 75,000 U 执行规模，按每日净收益复合，终值倍数不能外推大额实盘容量。

主窗 2021-05-03 至 2026-12-10，1,409 期。前 109 期代理不变，2021-10-06 交接后 1,300 期实施研究逻辑。HYPE 前后 1,091／318 期，布油合约重叠 175 期。先看 2024-12-31 以前及当日共 {split21} 期，再用该收盘归一化，2025-01-02 起到期末 487 个共同收益期单列。此前见过这些历史，真实独立前瞻为零。首 3 轮的规则族一起冻结，第二轮用 21A 做隔离，第三轮用 22F 做统一入口。先按较低双成本 Calmar 比较，再按预设容差优先简化，最后锁定后做压力测试。没有根据留后收益重选候选。

下表顺序为主／压成本，年化与最大回撤单位为 %，换手为倍／年。最大回撤用含周末的日历净值，Calmar 用共同收盘回撤。末列为留后期相对 F 的累计终值变化，不是年化。

|方案|年化|最大回撤|Calmar|换手|留后变化 %|
|---|---:|---:|---:|---:|---:|
{comparison}

## 前三轮优化

**21　空仓时继续监测。** 四个标的各自在日收盘更新状态。收跌、5 期波动率高于 20 期、5 期有向效率低于 20 期时，冻结预警前五个收盘的最低价。有向效率为一段对数收益之和除以绝对对数收益之和。下一收盘再跌且低于该价才确认。21A 暂停追加，21G 还将实持压低至最多减去 25% 或组合 2.5 点中较小者。原有目标更低则从低执行。两者在收复支撑或 5 次决策后解除。21R 用收复支撑或 20 期均线替代固定到期。若在保护期内首次入场，首笔不超过第一档申请的一半。在主成本的 57 次从零申请中，21A 和 21G 实际只有 7 次触及首笔限制。持续监测未能超越原 20A、20G。

**22　本金可用时再选择。** 22F 从零且有可用资金时，重新取当日 105 期正收益最高的资产，月初仍按原口径更换。22T 再要求挑战者近 20 期为正且优于原赢家。22H 以当前资金是否已经实际退出作为重新选择的主要时钟。开始时依 105 期重选，已有持仓只要 105 期仍为正，跨月继续保留；转非正后才允许当日正分第一名接替，原来的核心回收与预算照常优先。完全归零后下次从零重选。三种方案使用相同的 21A 风险监测。22H 在主成本有 56 次从零申请，其中 12 次不同于原月选名单。

**23　持仓中允许有条件换标。** 月、周的首次共同收盘或每天收盘复核候选。105 期仍为正的在手标的，只有当前 105 期第一名近 20 期也为正且跑赢在手标的才替换。若在手长周期已转负，取合格正分赢家。三个版本都保留从零重选和 21A 监测。在有仓时选择新标的且存在申请的天数，主成本分别为 2、5、11 天，不能当作独立成交数。月度触发的在手换标申请最少。周、日两版主成本第三仓累计贡献相对 F 分别少约 4,186／6,524 U。

## 第四轮精简与锁定

从 23M 开始，24B 取消风险监测，24T 再取消从零日的额外排名，24U 再取消双周期挑战确认，逐数组等于 F，直接复用。24F 单独检验 22H 删除风险监测。按预先确定的顺序，选择能使较低 Calmar 至少达到 23M 的 99.5%，两档年化各不落后 0.5 点、回撤各不恶化 0.1 点以上的最简单版本。原月检 24U 已满足，故保留原版并对被简化的 23M 做完整反证。24T 虽有较高筛选期 Calmar，留后相对终值仅 +0.14%／+0.23%。同时补测筛选期表现较好的 22H、24F 与 24T，结果不改变锁定顺序。[锁定凭证](04-simplify/results.json)

## 第五轮抗过拟合验证

**22H 的历史增量与集中度。** 全窗累计终值高 6.21%／7.05%，等平均敞口静态配平后高 5.90%／6.72%。固定交易规模下，加密 −27／+206 U，半导体 +508／+502 U，第三仓 +3,924／+4,295 U。2025 年贡献接近零，2026 年为主要留后来源。留后终值多 4.37%／4.69%，按 63 期循环抽块 3,000 次，95% 经验区间约 −0.46% 至 +11.11%／−0.36% 至 +11.76%。样本外增益仍不确定。[分仓](06-audit/legs.csv) · [经验区间](06-audit/uncertainty.csv)

**只撤回一次决策。** 2024-09-03 月初，LLY 的 105 期涨幅约 23.6%，SLV 约 3.4%。22H 已经持有约 30.74% 账户名义的白银，选择续持。25X 将当天决定恢复成原月选 LLY，随后重新回放所有库存、成本、资金调拨。主／压年化回落至 384.05%／345.37%，第三仓自身相对 F 的累计差额只剩 −0.54／+271.67 U。该事件为观察历史后做的反证，不是可交易条件。只有这一次撤回重演了全部后续路径。常规年度、资产、分块撤回只按收益变化归因。

**稳健性不达标。**

- 22H 最大正贡献块占 55.49%／54.44%，前三占 98.51%／97.41%。126 期首尾 Calmar 胜率均为 36.36%，252 期为 60%／40%（起点／终点切分）。去最大块后仍有小幅提升，去前三后终值 −3.54%／−3.07%。[稳健性明细](06-audit/stability.csv)
- 22H 的 84／126 期邻域中只有 126 期相对 F 改善，低于 70% 门槛。原 1,300 期额外延迟一日后相对同场景 +2.77%／+2.91%，第三仓半量 −3.55%／−3.78%，积压 +5.98%／+7.02%。24T 在延迟与半量两档均落后。[执行验证](06-audit/execution.csv) · [邻域](06-audit/neighbors.csv)
- 23M 真正删除任意一个标的后相对相应基线终值仍有改善。22H 和 24F 的额外篮子对照只做去布油。删除资产后的重新排名与单纯剔除极端行情不同。23M 原 1,300 期延迟和半量均落后，分钟压力峰值仍达 100.57%／100.37%。分钟压力仅对指定的 23M 和 F 检验，不能据此推定其他版本通过。[篮子](06-audit/basket.csv) · [压力](06-audit/pressure.csv)
- 本轮去重 15 条路径的八块 PBO 为 80%，合并此前可复核的本地路径后，83 条去重路径的六／八块 PBO 为 30%／42.86%，均高于 20%。绝对收益 DSR 较高，不能替代增量检验。初始三轮及 F、20A、20G 每 504 期滚动或扩展训练，隔一期后选取下一段 126 期，合计八折相对终值滚动 +3.46%／+3.69%，扩展 +1.26%／+1.33%。未额外计入切换模型的成本，不能当作独立前瞻。[PBO](06-audit/pbo.csv) · [分折记录](06-audit/walk.csv)

结论为保留原版，22H 可观察，不给任何单一新规则正式地位。若继续，优先积累新的跨月换标对照，区分继续持有带来的收益和卖后按原步长重新建仓的损失。当前证据不支持再根据 2024 年 9 月这个特例调参。

## 执行边界与复核

各项研究路径均为 @0.1.0，版本、原始文件指纹和参数见各目录的 protocol.json。所有决定只在日级共同收盘生成，旧仓与在途继续占用本金。母策略、实盘、订单、检阅与定时任务均未操作。依赖 H 盘 Quant 工作区中既有冻结行情和 BZR、BZW 历史档案。Python 使用原 NumPy 1.26.4 环境。执行方式如下。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -c "from tools.soxs_template.z8_bzw25_report import continue_study; continue_study()"
```
"""
 for link in re.findall(r'\]\(([^)]+)\)',doc):assert (root21/link).is_file()
 atomic_write(root21/'report.md',doc.encode('utf-8'))
 state=dict(version='BZW21–25@0.1.0',through=a.dates[-1],objective='择标时钟、持有资格与独立风险状态',frozen={d.name:check21(d) for d in runs},design=split21,late=1409-split21,rounds=['21G','22H','23M','24U=F','25反证未通过'],retained='F',watch='22H 对一次换标敏感',confirmed='月度优于频繁换标，24U复现原初始化',rejected='不据历史最高年化改版',bottleneck='独立跨月轮换不足，半量执行与贡献集中失败',next='等待非重叠的跨月换标机会并分解再建成本',forward=0,orders=False,production=False)
 atomic_write(root21/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[v for v in root21.rglob('*')if v.is_file()and v.suffix in ('.json','.npz','.md','.csv')and v.name!='manifest.json']+[cat21(d)for d in runs]
 files+=[Path(__file__).with_name('z8_bzw'+k+'.py')for k in ['21_opt','24_lock','25_pair','25_withdraw','25_audit','25_verify','25_report']]
 manifest={p.resolve().relative_to(Path.cwd()).as_posix():digest(p)for p in files}
 atomic_write(root21/'manifest.json',json.dumps(manifest,indent=2).encode())
 target=root21/'BZW21-25.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in files+[root21/'manifest.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(target)as z:
  for k,v in manifest.items():assert hashlib.sha256(z.read(k)).hexdigest()==v
 print('files',len(files),target.stat().st_size,digest(target))
if __name__=='__main__':deliver25()

