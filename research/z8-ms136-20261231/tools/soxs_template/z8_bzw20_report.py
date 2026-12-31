"""Recheck and package the four research passes using local Quant parent files."""
from .z8_bzw20_verify import *
import hashlib,zipfile,re
def rerun_from_parents():
 # For a fresh research directory with existing Quant parents. Avoid both obsolete QA wrappers.
 first17();second18();third19();fourth20()
 verify_action=replay_checked()
 if not ready17(p5):
  seal17(p5,'20-check-r1',{'20G':'精简胜出','18S':'对照'},[trial,check,p4],__file__,purpose='Repeat confirmed arms and scenes including delayed-capital check; independent of failed attempts')
  for c in costs9:
   for k in ['18S','20G']:verify_action(p5,c,k,get17(k),'single')
   for sc in ('half3','stuck'):verify_action(p5,c,'20G',get17('20G'),sc)
   for n in [3,7]:verify_action(p5,c,'20G'+str(n),get17('20G',n))
   verify_action(p5,c,'20G',get17('20G'),minute=True)
  finish17(p5,lead='20G',delayed=['18S','20G'])
 if not ready17(pa):
  seal17(pa,'20-action-r2',{'20A':'暂停新增','19A':'原对照'},[p4,p3,check,p5],__file__,purpose='Replay repaired no-sale arms')
  for c in costs9:
   for case in ('normal','single'):
    verify_action(pa,c,'20A',PauseLean('20G'),scene=case)
    verify_action(pa,c,'19A',Pause19('E5','18S'),scene=case)
  finish17(pa,diagnostic=True,trigger='20G')
 runaudit()
def deliver():
 independent()
 for c in costs9:
  for d,k,orig in [(p5,'20G',p4),(pa,'19A',p3)]:
   x=loadp(d,c,k);b=loadp(orig,c,k)
   for col in ['nav','cal','rows','book','core','third','goal']:np.testing.assert_array_equal(x[col],b[col])
  for k,d in [('20G',p5),('18S',p5),('20A',pa),('19A',pa)]:capital(loadp(d,c,k+'-single'),'single')
 results=readtab(p6,'main');legs=readtab(p6,'legs');audit=readtab(p6,'stability')
 def at(t,k,c):return next(r for r in t if r['key']==k and r['cost']==c and r.get('phase',r.get('scope','full'))=='full')
 def val(k,name,scale=1.,src=results):
  return '／'.join(f"{float(at(src,k,c)[name])*scale:.2f}"for c in costs9)
 simpleRows=[]
 for r in results:
  if r['phase']!='full':continue
  k=r['key'];c=r['cost'];row={'版本':k,'成本':'主' if c=='main'else '压'}
  for dest,col,sc in [('年化%','cagr',100.),('最大回撤%','dd',100.),('Calmar','calmar',1.),('年换手倍','turn',1.),('终值相对F%','relative',100.),('夏普','sharpe',1.),('索提诺','sortino',1.),('回撤超过10%次数','episodes10',1.),('深回撤天数','deep10',1.),('5%尾损均值%','tail05',100.),('上涨捕获%','capture',100.),('平均敞口%','gross',100.),('第三仓平均实际名义%','oilBudget',100.)]:
   row[dest]=round(float(r[col])*sc,5)
  for i,j in [('加密变化U','crypto'),('半导体变化U','semi'),('第三仓变化U','third')]:
   row[i]=round(float(at(legs,k,c)[j]),3)if k not in ['E','F','11','15','JLR96']else ''
  simpleRows.append(row)
 write(root17,'summary-CN',simpleRows)
 names={'F':'F　同成交强基线','17E':'17E　收跌、波动上升与效率转弱','18S':'18S　次日继续下跌并破支撑','19P':'19P　保护首批、只减后续仓位','19A':'19A　暂停新增','19R':'19R　首批保护加主动归还','20G':'20G　删盈利门槛与批次跟踪','20A':'20A　精简信号只停新增'}
 tbl='\n'.join('|'+label+'|'+'|'.join([val(k,'cagr',100),val(k,'dd',100),val(k,'calmar'),val(k,'turn')])+'|'for k,label in names.items())
 doc=f"""# 月度赢家的风险预警、仓位处理与精简

BZW17—20　2026-12-30 冻结　研究观察，不升级

**20G 在历史全组合中收益最高。20A 对第三仓自身的改善更大，延迟时表现也更好。两者在剔除焦点行情后均无稳定增益。建议保留正式策略。**

## 四轮结果

|试验|主／压年化 %|主／压最大回撤 %|主／压 Calmar|年换手 倍|
|---|---:|---:|---:|---:|
{tbl}

主窗为 2021-05-03 至 2026-12-10 的 1,409 个收益期。原代理 109 期统一保留，2021-10-06 交接后原 1,300 期才有新规则。日历回撤含周末，Calmar 按共同收盘计。固定 75,000 U 执行规模，逐期复合，主／压沿用原 10／30 基点。固定本金累计贡献的差额不同于复合净值变化。复用 MS109b、JLR96 和前期原始仓位账本。F 为 BZR03-F，以 BNO 排名，2026-04-01 共同收盘后将布油执行映射至 BZUSDT，沿用实际分钟量价及资金费的被动模拟。没有真实排队数据，6 月 24 日 04:00 UTC 缺少一次独立资金费记录，未补值。第三仓其他标的仍为原代理。各轮版本为 @0.1.0，原版与全部未胜出试验见[中文指标](summary-CN.csv)和[分段记录](06-audit/main.csv)。

### 第一轮 BZW17　盈利高点前能看到什么

只用同标的已完成日线。成交量与此前 20 日中位数比较。趋势效率为一段对数收益之和除以对数收益绝对值之和，保留方向。盈利峰值按 BZW13 已扣费持仓段确定，仅作历史标签。主成本 67 段中，39 段曾盈利且在最高点后仍有调整机会。高点前五个收盘含高点当天，收跌、放量收跌、收跌伴波动扩张及效率恶化、跌破前五收盘低点依次覆盖 18、9、5、3 段。把警报在各持仓段内循环平移，未发现能显著提前定位峰值的证据。

高点日 5 期有向效率中位数 0.676，前一日 0.447，后一日 0.243。高点日成交量相对前 20 日中位数为 0.945。各相对日期可观察段数不同，不能把中位数拼接成一条可交易的价格轨迹。四种警报触发就减仓，主成本年化依次为 369.47%、373.58%、380.49%、379.06%，都落后于 F。按较低双成本 Calmar，保留 17E 供下一轮检验。[事件窗口](00-signals/profile.csv) · [置换对照](06-audit/placebo.csv)

### 第二轮 BZW18　等待进一步破坏

17E 预警满足收跌、5 期日波动高于 20 期、5 期有向效率低于 20 期。取曾出现过盈利的持仓，主成本 42 个间隔至少五期的预警，17 个下一日继续下跌，12 个同时跌穿预警前五个收盘的最低值。12 个中有 5 个在预警后 5 期内收复预警前收盘。次日反弹、次日续跌且破位后各自从后续开盘持有 5 期，净均值 +1.36% 与 +0.08%，组别与持仓段仍有相关性。

18R 等续跌后保护到收复预警前收盘，18Q 在首次反弹时恢复，两者年化为 383.32%／344.12%、383.08%／343.97%。18S 另要求确认收盘低于预警前五收盘低点，收复该低点后解除。对组合有改善，但主成本第三仓固定规模累计贡献比 F 少 9 U，双核多 1,616 U。[样本与结果](02-confirm/alerts.csv)

### 第三轮 BZW19　首笔保护和本金归还

部分出售时按比例更新第一批剩余库存，19P 只缩减后续批次。19H 再保护触发时一半追加量，19A 只停新增。19R 与 19P 使用同一交易规则，次日可归还上一决策已发现且本日仍闲置的被动预留，最多归还本日未承诺部分，留下 2.5 点缓冲，未平义务优先。

19P 相对 18S 的主／压年化差都小于 0.01 个百分点，批次跟踪没有足够价值。19R 各 12 次释放闲置预留，平均预留只降低约 0.06 个百分点，终值相对 19P 反而低 0.33%／0.32%。不保留这项规则。19A 的第三仓贡献多 1,008／1,110 U，提示应单列仅限制新增的对照。[逐对归因](06-audit/ablation.csv)

### 精简轮 BZW20　保留价格确认，删除冗余记忆

先去掉首批跟踪和预留归还，再分别撤掉波动扩张、趋势效率、曾经盈利的要求，或压缩成无记忆的连续两跌破位。20G 满足事前精简筛选。它仅需收盘价和最近的警报状态，不使用成交量、成交成本基础、分批账龄或持仓盈亏高点。

1. 已持有当月赢家时，若今日收跌、近 5 期对数收益标准差高于 20 期，且 5 期有向效率低于 20 期，则记录预警前 5 个收盘价的最低值。
2. 只在下一收盘继续下跌且低于记录的支撑价时启动保护。未确认则此次预警失效，仍可依据新一天重新预警。
3. 20G 每个保护决策将申请上限设为当前实持减去实持的 25% 与组合净值 2.5 个百分点中较小者。原申请更低时服从原申请。20A 只把新增限制到零，不主动削减存量。核心强制回收仍然优先。
4. 收复支撑或保护满 5 个共同决策后解除，恢复受原批准与步长约束。全部操作在共同收盘决定，按原次开执行，未成交部分继续占用。新建仓当天不由这条规则保护。

20G 主／压各 15 次确认，36 个收盘实际压低申请。独立按日线重算 2,600 条决策并核对逐日状态和目标。20A 在看到第三轮结果后补作动作对照，未参与原筛选。[触发明细](20G-decisions-CN.csv) · [分仓贡献](06-audit/legs.csv)

|主成本，固定规模累计变化 U|加密|半导体|第三仓|
|---|---:|---:|---:|
|20G|+1,613|+734|+385|
|20A|+202|+661|+1,282|

20G 在 2026 年夏季布油段把第三仓损失从 3,582 U 降至 1,886 U。1 月白银急跌的保护直到 2 月 2 日才确认，只少亏约 131 U。3 月白银没有改善。2022 年初布油观察窗截至 4 月 1 日，少赚约 738 U。[关键时段](06-audit/focal.csv) · [按年归因](annual-delta.csv)

## 为什么不升级

- 20G 年化增加 3.20／3.08 个百分点，未达到增加 20 个点或回撤下降 5 个点的目标。20G 累计终值相对 F 高 3.77%／3.94%，按分仓平均名义静态配平后高 4.74%／4.77%。去掉 2025-08 至 2026-03 的白银和上市后布油对应决策日，终值差变为 −0.37%／−0.43%。20A 同口径 −0.39%／−0.15%。剔除按收益归因，不重造库存。
- 20G 单个最大正贡献块占 45.00%／44.71%，前三块占 90.71%／90.58%。126 期首尾 Calmar 胜率主 36%／27%、压 27%／27%，252 期均 40%。20A 集中度更高。3 期和 7 期两侧保护期限仍有小幅正收益。
- 同场景对比使用原 1,300 期。20G 延迟一个决策后终值 −0.03%／−0.44%，第三仓半量 −0.10%／+0.05%，原积压场景 +3.72%／+4.24%。20A 延迟终值 +0.95%／+0.82%，未额外跑半量和积压。1.3 倍冲击在途峰值仍为 100.57%／100.37%，存在原有超限。该值是压力模拟，非实际强平概率。
- 17 条本轮路径八块 PBO 25.71%，合并 65 条去重历史路径后 31.43%，超过 20%。绝对收益 DSR 无法代替相对增量。504 期训练，间隔一期后每 126 期选一次，扩展窗口相对终值 +1.38%／+1.44%，滚动窗口 −0.76%／−0.77%。这是已见历史上、给定已选路径的诊断，未扣模型切换费用，不能视作完整嵌套的样本外验证。独立前瞻为零。

[反证指标](06-audit/stability.csv) · [执行](06-audit/execution.csv) · [PBO](06-audit/pbo.csv) · [分钟压力](06-audit/pressure.csv) · [滚动](06-audit/walk.csv)

## 复现与失败记录

历史输入沿用 BZR、BZW、JLR96、MS109b 的冻结档案。补充成交量来自项目既有四标的日线，按日期核对，复权收盘与信号档最大偏差约 0.023%，信号价格始终取原档。两次执行复核曾误把延迟场景的预留本金当成名义上限。更正后的检查要求覆盖旧仓、名义不超过原场景允许上限（普通 1 倍、原延迟最高 1.5 倍）、压力占用覆盖完整义务，并通过原引擎逐笔审批。修正只涉及研究校验。19A 的普通路径重演与原表相同。失效尝试和原因存放在各自 failed_run.json。

研究路径版本均为 @0.1.0。四轮与附加反证各自保存 protocol.json 和 results.json。项目根目录使用原 Python 与 NumPy 1.26.4 环境，已有证据可直接校验，以下命令只对缺失的轮次执行回放。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -c "from tools.soxs_template.z8_bzw20_report import rerun_from_parents, deliver; rerun_from_parents(); deliver()"
```
"""
 for item in re.findall(r'\]\(([^)]+)\)',doc):assert (root17/item).is_file(),item
 atomic_write(root17/'report.md',doc.encode('utf-8'))
 runs=[p0,p1,p2,p3,p4,p5,pa,p6]
 state=dict(version='BZW17–20@0.1.0',through='2026-12-10',windows=[1409,109,1300],target='识别盈利衰退和修复，降低风险并保持增长',results={d.name:valid17(d)for d in runs},screen=['17E','18S','19P','20G'],hold='20A 仅暂停新增，事后对照',failures=['收益集中于2026年布油','跨窗口不稳','20G 延迟不利','原压力超限'],confirmed='20G移除累计盈亏、交易批次与主动归还。仅在部分历史回撤有用。',next='在冻结条件下新增非布油独立事件和执行证据，不继续调整阈值',forward=0,orders=False,production=False,approval=False)
 atomic_write(root17/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[f for f in root17.rglob('*')if f.is_file()and f.suffix in ('.json','.npz','.md','.csv')and f.name!='manifest.json']+[binding17(d)for d in runs]
 files+=[Path(__file__).with_name('z8_bzw'+k+'.py')for k in ['17_peak','18_confirm','19_split','20_lean','20_post','20_check_r1','20_check_r2','20_audit','20_verify','20_report']]
 manifest={f.resolve().relative_to(Path.cwd()).as_posix():digest(f)for f in files}
 atomic_write(root17/'manifest.json',json.dumps(manifest,indent=2).encode())
 dest=root17/'BZW17-20.zip'
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in files+[root17/'manifest.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(dest)as z:
  for key,v in manifest.items():assert hashlib.sha256(z.read(key)).hexdigest()==v
 print(len(manifest),dest.stat().st_size,digest(dest))
if __name__=='__main__':deliver()

