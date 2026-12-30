"""Chinese research index and verification. Reuses the locked Quant checkout."""
from .z8_bzw16_validate import *
from pathlib import Path
def chosen(n,c='main',table='campaigns',method='proportional'):
 return [r for r in readtab(n,table)if r['cost']==c and r.get('method',method)==method]
def verify_experiment():
 for q in (spec13,ledger13,lots13,oracle13):verify13(q)
 for q in (run16,rob16):check16(q)
 for p0 in (spec13,ledger13,lots13,oracle13,run16,rob16):
  rec=read_json(p0/'protocol.json')['data_visibility']
  for p,h in rec.get('parents',rec.get('sources',{})).items():assert verify(R/p)==h
 for c in costs9:
  x=loadp(trial,c,'F');daily=np.load(ledger13/'components.npz')[c]
  np.testing.assert_allclose(daily[:,:4].sum(1),x['rows'][:,2]*S,atol=1.e-6)
  a0=extract(c)
  for m in methods:
   p=np.load(lots13/'lotPnl.npz')[c+'_'+m];t=chosen(lots13,c,'lots',m)
   np.testing.assert_allclose(p.sum(0),daily[:,6],atol=1.e-6)
   np.testing.assert_allclose(p.sum(1),[float(r['net'])for r in t],atol=1.e-6)
   for r in chosen(lots13,c,'campaigns',m):
    z=[v for v in t if v['id']==r['id']]
    assert abs(sum(float(v['net'])for v in z)-float(r['net']))<1.e-6
    assert abs(float(r['firstLot'])+float(r['laterLots'])-float(r['net']))<1.e-6
    trace=a0[int(r['id'])]
    assert trace[0]['old']==0 and all(abs(l['post']-v['old'])<1.e-8 for l,v in zip(trace,trace[1:]))
   path=np.load(oracle13/'changes.npz')
   blind=-p[[i for i,r in enumerate(t)if r['kind']=='add'and float(r['net'])<0]].sum(0)
   np.testing.assert_allclose(path[c+'_'+m+'_adds'],blind,atol=1.e-7)
   # Independently calculate single early liquidation from the archived marks.
   value=0.
   for e,rows0 in a0.items():
    historical=sum(r['net']for r in rows0)
    value+=max([0.]+[sum(r['net']for r in rows0[:j])+rows0[j]['openExitNet']-historical for j in range(1,len(rows0))])
   assert abs(value-path[c+'_'+m+'_exit'].sum())<1.e-5
  for k in rates:
   rows0=readtab(run16,c+'-'+k+'-risk')
   state=loadp(run16,c,k)
   for i,r in enumerate(rows0):
    if float(r['old'])<=1.e-10:continue
    assert i>0
    assert abs(float(r['old'])-state['rows'][108+i,6])<1.e-8
    assert abs(float(r['stress'])-float(r['draw'])/float(r['risk']))<1.e-7
    assert float(r['raw'])+1.e-9>=float(r['goal'])
   assert not (state['rows'][:,6]<-1.e-8).any()
 print('Passed: parent provenance, dual path identity, lots, bridge, patient inventory, one-exit bounds, causal caps.')
def exports():
 orders=[];cohorts=[];detail=[]
 def num(x):return round(float(x),4)
 for c in costs9:
  cost='主' if c=='main'else '压'
  t=chosen(lots13,c)
  for row in t:
   ids=row['id'];cc={'成本':cost,'持仓编号':ids,'资产':row['asset'],'计价工具':row['instrument'],'首次决策':row['decision'],'开仓成交日':row['entry'],'平仓或估值日':row['last'],'状态':'已平' if row['closed']=='1' else '未平估值','涉及收益期':row['sessions'],'加仓批数':row['numAdds']}
   def row0(m):return {name:num(row[k])for k,name in m.items()}
   cc.update(row0(dict(initial='首笔名义U',addUSD='累计加仓名义U',maxMarked='峰值收盘名义U',firstLot='首批全程U',laterLots='追加批次全程U',net='整段净损益U',first='首笔至收盘U',add='新增至收盘U',carry='持续持有U',decrease='减仓卖出部分U',clear='清仓卖出部分U',exit='减仓及退出合计U',beforeOpen='原持仓至次开U',afterOpen='次开后含成本U',fee='已扣交易成本U',fund='已计资金费净收入U',peakPnL='段内最高累计损益U',maxFall='段内最大回吐U',losingAddsUSD='亏损加仓合计绝对值U')))
   for name,label in [('exit','最佳提前退出'),('cutAdds','最佳停止加仓'),('adds','剔除全部亏损加仓')]:
    q=next(r for r in chosen(oracle13,c,'choices')if r['id']==ids and r['scenario']==name)
    cc[label+'理论改善U']=num(q['saved'])
    if name!='adds':cc[label+'事后决策日']=q['action']
   orders.append(cc)
  for r in chosen(lots13,c,'lots'):
   cohorts.append({'成本':cost,'持仓编号':r['id'],'批次':r['lot'],'资产':r['asset'],'类型':'首笔'if r['kind']=='first'else '加仓','买入决策':r['decision'],'买入成交日':r['purchase'],'最终卖出或估值日':r['through'],'买入名义U':num(r['amount']),'已售回收U':num(r['proceeds']),'未售市值U':num(r['openMark']),'交易成本U':num(r['fee']),'资金费U':num(r['fund']),'首次收盘损益U':num(r['entryPnL']),'后续损益U':num(r['laterPnL']),'全程损益U':num(r['net'])})
  for label,l,h in [('2022布油首段','2022-01-03','2022-03-29'),('白银上涨段','2025-12-08','2026-01-15'),('白银一月急跌','2026-01-29','2026-02-05'),('白银三月回落','2026-03-04','2026-03-17'),('布油夏季','2026-05-29','2026-08-11')]:
   i=a.dates.index(l);j=a.dates.index(h)
   for k in ['F','14','15']:
    y=loadp(trial if k=='F'else run16,c,k)['rows'][i:j,:3]*S
    detail.append(dict(cost=c,case=label,key=k,start=l,through=h,third=y[:,2].sum(),core=y[:,:2].sum(),net=y.sum()))
 write(root13,'campaigns-CN',orders);write(root13,'lots-CN',cohorts);write(root13,'cases',detail)
 assert len(orders)==133 and len(cohorts)==863
def publish_local():
 verify_experiment();exports()
 doc="""# BZW13　第三仓历次持仓归因与可避免损失

2026-12-30 · 完整账本 2021-05-03 至 2026-12-10 · 1,409 个共同收益期 · 模型研究，无实盘操作

**结论**　加仓批次贡献了约 97% 的主成本净收益。单纯减少加仓很难达到组合目标。理论上更大的空间在持有后如何退出，尤以盈利回吐为重。但 BZW14—16 的实际规则无法稳定实现，建议保留原版。

[全部 133 条主压持仓记录](campaigns-CN.csv)　[全部 863 条买入批次](lots-CN.csv)　[逐日双成本明细](01-ledger/daily.csv)　[理论空间](03-space/limits.csv)　[组合验证](../z8-bzw14-16_20261230/02-audit/main.csv)

## 一　从哪里赚钱、在哪里亏钱

复用 Z8.BZR03-F@0.1.0。MS109b 的四个信号资产、双核批准、原调拨和成交结果保持原样。以 75,000 U 固定规模核算现金贡献，日收益复合计算组合净值，期初归一。主／压交易成本每边 10／30 基点。前 109 期为原代理，10 月 6 日交接强制退出单独计费，随后 1,300 期为冻结执行账本。布油以 BNO 为信号，2026-04-01 收盘后转为 BZUSDT 实际行情、已记录资金费与分钟被动成交模拟。历史排队无法完全还原。6 月 24 日 04:00 UTC 没有独立资金费记录，未补值。

同一资产第一次成交为起点，完全平仓才结束，不按月份切断。换标先后分别记账，卖出未成交部分仍在原持仓。两档成本各有最后一段未平，按 12 月 10 日收盘估值，不虚构平仓费。两档分别为 67／66 段，433／430 批买入。逐日第三仓净损益对原账本最大差异低于 0.000001 U。V7 调拨费仍由 V7 承担。

### 买入来源

|主／压，U|主成本|压力成本|
|---|---:|---:|
|首笔全生命周期净损益|+1,403|+1,578|
|后续加仓全生命周期净损益|+45,037|+40,118|
|合计|+46,440|+41,696|
|其中已扣交易费|2,324|6,907|
|其中已计资金费净收入|+655|+658|

部分卖出按各批次剩余数量同比分摊，逐日给每批次分配持有收益、资金费及退出损益。主成本 366 批加仓中 123 批亏损。加仓占累计买入名义的 90.17%，贡献净损益的 96.98%，并不能凭这个比例推断每一笔加仓都有优势。改用先进先出、后进先出，加仓净贡献依次为 +45,881、+43,951 U，结论方向一致。

### 损益实现阶段

|阶段|主成本 U|压力成本 U|
|---|---:|---:|
|首笔成交至首次收盘|−18|−144|
|之后各次新增成交至当日收盘|−1,137|−3,230|
|前一收盘至本次收盘持续保留的数量|+42,818|+42,559|
|减仓及退出数量，从前收至实际卖出|+4,778|+2,511|

以上两张表是同一笔损益的两种拆法，不能相加。卖出阶段包含待平库存的前收至成交涨跌、适用资金费与卖出费。正数不代表卖得好，负数也不等于能在前一收盘无成本规避。金额四舍五入。[按资产与批次规则汇总](02-lots/sleeve.csv)

## 二　白银与布油有不同的风险

|主成本，按首次决策日|加仓批数|首笔全程 U|加仓全程 U|整段净损益 U|
|---|---:|---:|---:|---:|
|白银 2025-12-08 至 2026-01-15|13|+20|+7,121|+7,142|
|白银 2026-01-23 至 01-27|0|−30|0|−30|
|白银 01-29 至 02-05|1|−378|−35|−412|
|白银 03-04 至 03-17|4|−48|−904|−952|
|布油 05-29 至 08-11|29|−91|−3,491|−3,582|
|布油 12-01 至 12-10，未平|3|−238|−289|−527|

白银历史 20 段合计 +6,778 U。2025 年 8 月起的焦点区间 11 段合计 +5,204 U，主要来自 12 月启动的一轮上涨。1 月 29 日重入首笔占该段净亏损的 91.6%，3 月回落则主要亏在加仓。前次研究中 1 月 23 日、29 日的未来五期收益标签有重叠，这里按真实模拟持有数量和实际平仓日分别结算。

布油全历史 13 段合计 +14,427 U，其中 BZ 上市后的 6 段合计 −4,621 U。夏季一段首笔名义约 1,752 U，累计加仓名义约 90,292 U，峰值收盘库存 36,423 U。加仓占该段净亏损的 97.5%。阶段拆分为首笔 −13、后续新增 −122、保留库存 −2,435、卖出 −1,012 U。最后两项包含早先买进的追加仓位。夏季峰谷回吐 4,425 U，不能把这个数字再加到净亏损上。

## 三　空间有多大

所有数字都是事后反事实。仍保留原始核心仓、资金预留与调拨费用，不将空余本金重新投入。替换第三仓每日净损益后重算整个组合，包括周末原核心收益。最高现金贡献按每段已知未来的结果选定，随后复合，不能把事后日期用作交易信号。

|事后可选择的动作|主／压可改善现金 U|主／压年化增量，百分点|主／压回撤降幅，百分点|
|---|---:|---:|---:|
|整段跳过所有亏损持仓|10,094／11,474|12.07／12.63|0.56／约 0|
|只删除亏损首批，保留后续原交易|2,202／2,412|2.58／2.60|0.12／约 0|
|逐笔跳过全部亏损加仓|11,337／12,644|13.73／14.06|0.46／0.03|
|每段选一次截止日，此后不加仓|9,413／10,739|11.29／11.83|0.46／0.03|
|首次买入后选一次最佳提前退出|26,286／27,418|32.36／31.04|0.52／0.06|
|选择性跳过加仓，并选一次最佳退出|28,726／29,845|35.42／33.86|0.54／0.07|

逐批剔除时，跳过该批对应的持有、部分卖出与成本。允许只删首批但保留后续买入仅用于归因。按原复合路径的对数切线，再给每批任意比例的事后减量，主口径跳过加仓的年化增量上界为 13.89／14.24 点。更换分摊方式后，三种规则下最高也只有 16.50／16.81 点。禁止全部加仓则组合年化下降 46.96／38.44 点。

提前退出要求至少已经实际持有到一个收盘；在每段后续决策日选择一次，将全部剩余量按次日开盘卖出，承担此前资金费和成交成本，原段结束前不再进入。全额开盘成交是有利假设，未验证深度与排队。允许根本不提前退出。原本盈利的持仓贡献约 14,992 U 的可改善空间，亏损段约 11,293 U。最大三段分别来自 2022 年初布油、2026 年夏季布油和 2022 年二季度布油。2022 年初的布油单段赚 13,849 U，仍有约 4,375 U 事后退出空间，说明理论空间的一半以上来自保护已有利润。

**为何推进到 BZW14—16**　事前规定，剔除焦点后两档成本仍有年化 20 点或回撤 5 点的理论改善，再试可执行机制。剔除是保留这些段的原始损益，只撤销反事实改善。焦点为 2025-08 起至 2026-03 的白银以及 BZ 上市后的布油。单次最佳退出仍有 22.13／21.08 点，联合方案 22.73／21.72 点，满足进入试验的条件。单避亏损加仓仅剩 5.27／5.75 点。若撤回最佳退出前三贡献，降到 17.99／17.23 点。撤回全部布油的改善后，降至 12.78／12.22 点。可实现比例必须极高才可能达标。

**关于回撤目标**　即便每批每天只取继续持有、当日次开卖出或无损三者中最有利的贡献，日历最大回撤也只降低约 0.70／0.11 点。这个极宽的上界仅适用于原库存和预留不变、只能减量或提前卖出的选择集。双核心会因调拨改变仓位时需要重新回放。这里不能推断所有第三仓结构都没有机会。[按动作统计](03-space/limits.csv) · [逐段最佳日期，仅事后](03-space/choices.csv) · [撤回集中度](03-space/concentration.csv)

## 四　BZW14—16　验证理论空间能否兑现

14 在真实成交后按实际标的累计净损益记账，计入费用和资金费。累计净损益的高点减去当前累计净损益为回吐。风险单位取截至当时的峰值收盘名义，乘首次买入决定时已知的标的 20 期日对数波动率，再乘 5 的平方根。回吐从 1 到 2 个风险单位时，允许的存量上限从峰值名义 100% 线性降到 25%，每日主动减仓最多 5 个组合百分点。核心回收要求优先，完全退出后重置。14 将最低许可保留到该段结束。

15 在此基础上，按价格从触发后低点向本段高点修复的比例恢复许可，仍受当前回吐压力、核心可用资金及原有首 2.5 点和后续 5 点步长约束。预先保留 0.75 和 1.25 倍风险单位的邻域。16 在完整组合内做验证，前 109 期不变，原 1,300 期从 2021-10-06 开始改变。对照复用原历史，不以独立账户代替完整组合。

|版本|年化主／压 %|最大回撤主／压 %|共同收盘 Calmar 主／压|年换手主／压 倍|
|---|---:|---:|---:|---:|
|JLR96 原研究参照|355.68／315.50|23.49／23.74|15.14／13.29|43.36／42.97|
|原 MS109b 代理|383.22／343.83|22.93／23.96|16.71／14.35|41.88／41.60|
|同成交 F|383.27／344.12|22.93／23.96|16.71／14.36|41.85／41.57|
|BZW14 累计回吐限制|371.43／328.33|22.93／23.96|16.20／13.70|41.29／40.80|
|BZW15 加修复恢复|380.60／340.65|22.93／23.96|16.60／14.22|41.57／41.20|

按原持仓窗口，15 在夏季布油减少第三仓损失约 1,796 U，在白银 1 月 29 日重入段少亏 110 U，3 月那段没有改善。可是 2022 年 1 月 3 日至 3 月 29 日原布油持仓段少赚 2,450 U。扩展到 4 月 1 日窗口的差额约为 2,330 U，两种区间单列。2026 年夏季最理想的退出决策日是 6 月 2 日，15 在 6 月 15 日才越过预算线，16 日决策才开始主动削减，无法复制事后收益。[同一窗口对照](cases.csv) · [分仓贡献](../z8-bzw14-16_20261230/02-audit/legs.csv)

- 15 主／压相对 F 终值 −3.06%／−4.29%。按分仓平均名义静态配平后为 +0.40%／−0.82%。去掉焦点行情的日收益差，仍落后 7.53%／8.76%。
- 126 期首尾 Calmar 胜率主／压 45.45%／54.55%，252 期均为 40%。前三正贡献块占 95.66%／94.32%。两个邻域均落后。
- 原 1,300 期同场景单日延迟、第三仓半量、旧仓积压的终值差分别为 −5.38%／−3.02%、−5.25%／−6.50%、−0.04%／−2.19%。 1.3 倍冲击下，15 和 F 的分钟在途压力峰值仍为 100.57%／100.37%，原有压力问题未解除。
- 5 条局部路径八块 PBO 7.14%，增加可复核的历史路径后 46 条为 30%。扩展 504 期起训、隔一期、留后 126 期，8 折均选回 F。滚动训练相对 F 终值 −0.70%／−0.79%。按现有库存路径拼接，没有计换模型的额外成本。独立前瞻为零。[窗口与集中度](../z8-bzw14-16_20261230/02-audit/stability.csv) · [成交](../z8-bzw14-16_20261230/02-audit/execution.csv) · [PBO](../z8-bzw14-16_20261230/02-audit/pbo.csv)

## 结论和复现

停止继续微调这条回吐上限。未调整正式三仓策略、审阅、调度和交易。后续若继续第三仓研究，应先寻找能够在回吐发生前识别盈利拐点的独立信息，且需在布油之外有足够贡献。保持现有 BZR 与 BZW 历史索引；新增结果由两目录的 protocol.json、results.json 和目录绑定记录核验。

包内为新增证据与研究代码，依赖原 Quant 工作区的既有 MS109b、JLR96、BZR 及 BZW 研究档案。Python 配置与此前一致，NumPy 1.26.4。各新口径均为 @0.1.0，精确编号在对应 protocol.json。在项目根目录依次执行下列命令。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -m tools.soxs_template.z8_bzw13_ledger
python -B -m tools.soxs_template.z8_bzw13_lots
python -B -m tools.soxs_template.z8_bzw13_space
python -B -m tools.soxs_template.z8_bzw14_16_budget
python -B -m tools.soxs_template.z8_bzw16_validate
python -B -m tools.soxs_template.z8_bzw13_report
```
"""
 atomic_write(root13/'report.md',doc.encode('utf-8'))
 status=dict(version='BZW13-16@0.1.0',through='2026-12-10',goal='第三仓整段持仓归因与动态风险预算可行性',results={d.name:verify(d)for d in [spec13,ledger13,lots13,oracle13,run16,rob16]},verified='双账133段863批，按日与原组合核验',finding='完美事后提前退出有空间，主要在布油；真实检验只在少数段有收益。',rejected=['全面限制加仓','14累计回吐','15价格修复'],candidate=None,next='跨资产验证回吐前可用的独立证据，停调累计损失门槛。',limits='集中于历史布油，独立前瞻无，原压力超限保留',control='BZR03-F',forward=0,orders=False,production=False)
 atomic_write(root13/'state.json',json.dumps(status,ensure_ascii=False,indent=2).encode())
 files=[f for d in (root13,base16)for f in d.rglob('*')if f.is_file()and f.suffix in ['.csv','.md','.json','.npz']and f.name!='manifest.json']
 files+=[catalog13(d)for d in (spec13,ledger13,lots13,oracle13)]+[q16(d)for d in (run16,rob16)]
 files+=[Path(__file__).with_name('z8_bzw'+s+'.py')for s in ('13_ledger','13_lots','13_space','14_16_budget','16_validate','13_report')]
 manifest={q.resolve().relative_to(Path.cwd()).as_posix():digest(q)for q in files}
 atomic_write(root13/'manifest.json',json.dumps(manifest,indent=2).encode())
 dest=root13/'BZW13-16.zip'
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=3)as z:
  for q in files+[root13/'manifest.json']:z.write(q,q.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(dest)as z:
  for q,h in manifest.items():assert hashlib.sha256(z.read(q)).hexdigest()==h
 print(len(manifest),dest.stat().st_size,digest(dest))
if __name__=='__main__':publish_local()

