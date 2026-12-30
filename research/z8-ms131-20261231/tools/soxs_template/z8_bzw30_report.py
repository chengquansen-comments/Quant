"""Independent pre-close signal and portfolio checks, Chinese exports and archive."""
from .z8_bzw30_withdraw import *
import re
def verify26():
 dirs=[protocol26,d26,clock26,d27,d28,d29,d30,gate30,counter30,audit30]
 for d in dirs:
  assert good26(d)
  for src,dig in read_json(d/'protocol.json')['data_visibility']['parents'].items():assert verify(R/src)==dig
 lease=read_json(d30/'results.json')['results']
 p=market();logs=[];mth=[];checks=[];bridge=109
 for c in cost26:
  base0=load26(c,'F')
  for k,cfg in cfg26.items():
   x=load26(c,k);d=paths26[k];t=readtab(d,c+'-'+k+'-gate')
   assert len(t)==1300
   np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
   np.testing.assert_array_equal(x['rows'][:109],base0['rows'][:109])
   for i,r in enumerate(t):
    ix=p.lo+109+i;px=p.cl[:ix+1,:4];q=[]
    for h in [84,105,126]:
     y=px[-1]/px[-1-h]-1
     q.append(int(np.argmax(y)) if max(y)>0 else -1)
    pick=q[1]
    if cfg.mix!='one':
     if q.count(-1)>=2:pick=-1
     elif max(q.count(v)for v in q)>=2:pick=max(q,key=q.count)
    assert r['lead']==asset26(pick),(k,r['date'],r['lead'],pick)
    assert p.days[ix]==r['date']==a.dates[109+i]
    if r['incumbent']not in ('CASH',r['asset'])and int(r['roll'])or float(r['retained'])>0 or float(r['step'])>float(r['originalStep'])+1.e-9:
     logs.append({'成本':'主' if c=='main'else'压','版本':k,'收盘决定':r['date'],'执行日':a.dates[i+110],'原月选':r['base'],'实持优先标的':r['incumbent'],'候选':r['lead'],'选择':r['asset'],'旧仓名义%':100*float(r['prior']),'获批目标%':100*x['third'][i],'本期留旧申请%':100*float(r['retained']),'步长上限%':100*float(r['step']),'资金占用%':100*float(r['principal'])})
    assert x['book'][i,4]+1.e-6>=float(r['prior'])*S
    assert float(r['after'])<=float(r['cap'])+1.e-8
    if cfg.transfer in ('reserve','cross','half','pace','sell')and float(r['other'])>1.e-8:
     assert float(r['newDemand'])<=max(0,float(r['cap'])-float(r['prior']))+1.e-8
    if float(r['step'])>float(r['originalStep'])+1.e-8:assert float(r['other'])<=1.e-8 and float(r['confirmed'])>0
   checks.append(dict(cost=c,key=k,rows=len(t),maxError=np.max(abs(navret(x)-x['rows'][:,:3].sum(1)))))
  for k in r30:
   for scene in ('normal','single','half3'):
    x=load26(c,k)if scene=='normal'else scenario30(c,k,scene)
    b=base0 if scene=='normal'else scenario30(c,'F',scene)
    gates=readtab(d30,c+'-'+k+(''if scene=='normal'else'-'+scene)+'-gate')
    delta=np.diff(np.log(x['nav']/b['nav']))[109:]
    for month in sorted({r['date'][:7]for r in gates}):
     periods=[j for j,r in enumerate(gates)if r['date'][:7]==month]
     i=periods[0]
     mth.append(dict(cost=c,key=k,scenario=scene,month=month,first=gates[i]['date'],held=gates[i]['incumbent'],leader=gates[i]['lead'],selected=gates[i]['asset'],relative=np.expm1(sum(delta[periods]))))
  events=readtab(clock26,'events')
  for v in events:
   if v['cost']==c:assert abs(sum(float(v[z])for z in ['price','rebuild','feeDelta','residual'])-float(v['delta']))<1.e-7
 training=readtab(d30,'training')
 for k in ['22H',*r30]:
  values=[float(t['annualRelative'])for t in training if t['key']==k]
  assert len(values)==10 and min(values)==lease['robustScores'][k]
 assert lease['selection']=='F'and lease['probe']=='30R'
 write(home26,'switch-CN',logs);write(home26,'by-month',mth);write(home26,'checks',checks)
 print('passed',len(checks),'ledgers and',sum(v['rows']for v in checks),'decisions, switch accounting, old obligations, crossover and lock checks')
 return dirs
def continue26():
 run26();attribution26();robust30();proof30();runaudit30();withdraw30();deliver()
def deliver():
 dirs=verify26()
 def get(n,**attrs):return [r for r in readtab(audit30,n)if all(r[k]==v for k,v in attrs.items())]
 names={'F':'原同成交基线','22H':'上轮持有版','26H':'正收益旧仓跨月续持','26D':'先卖完再换','26S':'分步退旧建新','27C':'比较月度优势与换标成本','27E':'27C 加从零重选','27F':'仅比较双边费用','28H':'确认平仓后继承一半缺口','28P':'确认平仓后加快回补','28C':'成本筛选加预算继承','29P':'持续两次月检领先','29F':'从零重选且保留跨月资格','29T':'只比较20期相对强弱','30S':'新旧仓分步过渡','30V':'三个周期投票','30R':'票数分歧约束过渡仓'}
 out2=[];text=[]
 for k,title in names.items():
  arm=[]
  for c in cost26:
   x=get('summary',key=k,cost=c,phase='full')[0];u=get('summary',key=k,cost=c,phase='late')[0]
   base0=get('summary',key='F',cost=c,phase='full')[0]
   r={'版本':k,'方案':title,'成本':'主'if c=='main'else'压'}
   for col,label,factor in [('cagr','年化%',100),('dd','日历回撤%',100),('calmar','共同Calmar',1),('turn','换手倍数',1),('multiple','期末净值倍数',1),('relative','全窗相对终值%',100),('sharpe','夏普',1),('sortino','索提诺',1),('tail05','尾损5%',100),('capture','上涨捕获%',100),('deep10','深回撤天数',1),('episodes10','10%回撤次数',1),('gross','总名义%',100),('reserve','预留%',100)]:r[label]=round(float(x[col])*factor,5)
   r['历史留后相对终值%']=round(float(u['relative'])*100,4);r['第三仓累计增益U']=round(float(x['third'])-float(base0['third']),2)
   out2.append(r);arm.append(r)
  text.append('|'+k+' '+title+'|'+'|'.join('／'.join(f'{r[label]:.2f}'for r in arm)for label in ['年化%','日历回撤%','共同Calmar','换手倍数','历史留后相对终值%'])+'|')
 write(home26,'summary-CN',out2)
 results='\n'.join(text)
 doc=f"""# 第三仓换标、仓位衔接与抗过拟合设计

BZW26—30　北京时间 2026-12-30 冻结，12-31 完成。历史窗口保持 2021-05-03 至 2026-12-10。

**建议保留原月检。** 第五轮改变了实际持仓决策。30S 改善部分成交的结果，30V 提高正常历史收益，30R 降低筛选期最差情景的损失；没有一条同时通过独立性、收益与执行要求。

[全方案中文表](summary-CN.csv) · [逐笔换标与预算](switch-CN.csv) · [第五轮设计目标](05-robust/training.csv) · [执行情景逐月追踪](by-month.csv)

## 一、统一回测

采用 MS109b 原三仓引擎的同成交对照 F，即 Z8.BZR03-F@0.1.0。固定 75,000 U 执行，净收益复合。1,409 个共同收益期，首日归一并重置高水位。前 109 期共用原代理，2021-10-06 交接后回放原 1,300 期，HYPE 前后 1,091／318 期。BNO 做信号，BZUSDT 上市后的 175 期使用先前冻结的分钟价量和已记录资金费模拟。历史盘口排队不完整，2026-06-24 缺独立的一次资金费记录。其余工具和成本沿用原账本。原 MS109b 及 JLR96 另列于[完整指标](07-audit/summary.csv)。

筛选至 2024-12-31，共 {split21} 期。后续 487 期从该收盘归一，首个收益日为 2025-01-02。这些行情先前看过，只能作历史留后检验。每笔交易按共同日收盘决定，下一交易日执行。所有版本仍受核心回收和本金上限约束。下表按主／压成本排列，10／30 基点。最大回撤含周末。最后一列为留后期相对 F 的累计终值变化。

|路径|年化 %|回撤 %|Calmar|年换手 倍|留后增量 %|
|---|---:|---:|---:|---:|---:|
{results}

## 二、前三轮优化与第四轮精简

**26　拆开选标与重建。** 原账本中只有五次跨月时持有其他标的，四次初步批准新仓。逐次以原持仓名义和当前获批需求限制继承量，用相同名义路径比较旧、新标的，再还原实际建仓路径、交易费与执行误差。至下一自然月检、退出、21 期或数据截止取最早。固定旧仓影子不重新分配本金，结果只表明历史机会成本。[逐次拆解](01a-decomposition/events.csv)

|五个窗口合计，U|主成本|压力成本|
|---|---:|---:|
|同名义换标的资产表现差|−2,513|−2,686|
|分步重新建仓|+1,902|+1,932|
|净交易成本差|−110|−326|
|成交与计价余差|+2|+2|
|相对旧仓影子净增益|−720|−1,078|

2024-09-03 从白银切到 LLY，资产差 −3,540 U，分步重建抵消约 645 U，扣费后差 −2,940 U。去掉这个窗口，另外四个窗口合计 +2,221／+1,961 U。此处不同于整本重演单次撤回，因为固定比较的是相同名义和局部窗口。26D 先退旧，26S 每日自愿退旧至多 5 点，只用已有可支配额度开新仓。26H 只要旧仓 105 期正收益，就在月检时优先保留；归零后回到原月选名单。长期固定续持并无普遍优势。

**27　给换标定机会成本。** 27C 用 21 期乘以领先者与旧仓 105 期日均对数收益差，与双边成本、按每日 5 点重新爬仓的期望空置收益比较。这是假设近期均速延续的比较尺。27E 从零时重选，27F 只比较费用。27C 和 27F 筛选期决策没有产生可区分的净值差。样本太少，不支持细调门槛。

**28　继承预算。** 先确认旧仓平完，再让仍有效的历史名义限制下一笔可加的规模。28H 每次使用剩余缺口的一半，28P 允许加快到 10 点，两者均不超过当下批准目标。28C 同时使用换标成本筛选。上一笔卖出尚未完成时没有动用回收资金。实际完整账本表明单纯加快重建不产生实质性收益。

**29　删掉估值公式。** 29P 只要求同一挑战者连续两次月检领先，29F 从零重选并在月检时给予正收益旧仓续持资格，29T 只在月度挑战者近 20 期收益更高时替换仍为正的旧仓。29T 只得到很小增益，保留原版作为精简对照。

## 三、第五轮主动改进抗过拟合

上一轮 22H 在旧仓仍为正时给予跨月续持权，导致 2024 年 9 月一次白银选择决定了大部分第三仓增量。三条新结构均使用独立运行的破位保护，风险激活时暂停追加、空仓第一笔最多原首档的一半。三个方案在筛选前冻结，明确不按全窗最高年化选冠军。

- **30S**　集中度控制。出现不同月选赢家时，合格旧仓最多保留当前批准上限一半，且不超过其实际库存。新仓只在原有独立空间内买入，延续原步长，后续也不主动加回保留的旧仓。
- **30V**　形成多周期投票。84、105、126 期分别只允许正收益第一名投票，平票优先中间周期。至少两个周期没有正分赢家则可留现金。归零重选；在手资产至少两个周期仍为正时允许续持。每次仍只选一个主标的，并非三者等权。
- **30R**　联合两种约束。出现月度挑战者时，旧仓保留比例按未投给新赢家的票数占比计算，上限 50%。三票一致支持新标的时不额外保留旧仓。旧仓退出未确认时不提前释放本金。

**优化目标。** 以 2024 年底前的主压双成本路径，分别计算正常、延迟一日、第三仓半量、剔除最佳 63 期贡献块、剔除 2024 年 9 月的相对净值年化增长率，最大化十种情形中最差值。分母用筛选期原年数，逐段剔除只撤销相应增量。F 的相对增长恒为零，若所有候选最差值为负则维持 F。这里的相对年化是净值比的年化增长，不是两个组合 CAGR 的直接相减。

|版本|筛选期最差相对年化|全窗最大正贡献块占比，主／压|全窗前三占比，主／压|
|---|---:|---:|---:|
|22H|−1.00%|55.49%／54.44%|98.51%／97.41%|
|30S|−0.95%|35.37%／34.64%|96.66%／95.60%|
|30V|−3.13%|49.33%／48.94%|87.58%／87.57%|
|30R|−0.37%|37.27%／38.33%|90.01%／89.74%|

30R 的筛选期最差值有所改善，仍未超过零。其历史留后表现为 −2.43%／−2.21%，说明该优化没有稳定外推。30V 全窗收益最高，但不能事后替换冻结选择。[冻结结果](05-robust/results.json)

## 四、改进能否兑现

|相对同情景 F 的累计终值变化|延迟一个决策|第三仓半量成交|撤回 2024 年 9 月那次续持后|
|---|---:|---:|---:|
|22H|+2.77%／+2.91%|−3.55%／−3.78%|+0.92%／+1.59%|
|30S|+1.12%／+1.00%|+3.79%／+3.06%|+1.20%／+1.80%|
|30V|−1.66%／−1.46%|−11.94%／−11.89%|+4.19%／+4.72%|
|30R|−5.68%／−6.20%|−1.28%／−0.74%|−2.68%／−2.27%|

执行情景单列原 1,300 期。最后一列完整重演后续库存、成本和调拨，单次决定采用原月选名单，保留各自的成交限制。30S 与 30V 的单事件重演是锁定后补充诊断。30R 当日本来已投向 LLY，撤回没有产生新差额。[执行结果](07-audit/execution.csv) · [单次撤回](06b-withdraw/withdraw.csv)

30V 正常回放在 2022 年 1 月初持有布油，半量情景当时还剩 LLY。持仓是否归零改变了后续续持与换标的路径。主成本半量情景 2022 年 1、2、3 月按决策日归因的相对变化分别约 −2.18%、−5.97%、−3.31%。这些月度数据为组合路径归因，不把全部损失强行归到同一笔交易上。

- 30V 主／压第三仓自身净增量为 +6,250／+6,682 U，30S 为 +1,726／+2,138 U，30R 为 −2,890／−2,596 U。上述为每日 75,000 U 规模的累计贡献，不能换算为实际账户复合终值。剔除白银和布油焦点阶段后，30S 终值 −1.12%／−0.73%，30V +4.99%／+5.34%，30R −6.93%／−6.77%。
- 静态匹配双核和第三仓平均名义后，30S 终值 +3.02%／+3.63%，30V +8.94%／+9.58%，30R −2.46%／−2.21%。三条路径的前三正贡献占比都高于 60%，非重叠 126、252 期胜率均未全面达标。
- 本轮去重 14 条路径八块 PBO 为 31.43%，累计本地 97 条为 27.14%，均高于 20%。仅看 F、22H 和第五轮三条新路径，PBO 为 20%，不能通过缩小比较族认定抗过拟合通过。DSR 反映完整组合的收益水平，不能替代增量证明。
- 以 504 期滚动或扩展训练，隔一日，每 126 期重新选择。逐折优化不预知未来具体月份，只考虑最优贡献段撤回与执行冲击。允许退回原版时八折中七折选 F，合计仅 +0.22%／+0.27%。强制选新方案的拼接收益未计移交成本，且不符合冻结的零增益回退原则，仅供诊断。
- 冻结候选 30R 在相邻中心周期 84、126 期均落后；去掉布油重选有改善。积压时同情景落后 3.06%／2.54%。30R 与 F 的分钟在途压力峰值仍为 100.57%／100.37%，未通过原压力门槛。其他两版未额外重演分钟压力。独立前瞻为零。

[双成本归因](07-audit/legs.csv) · [集中度及窗口](07-audit/stability.csv) · [交叉撤回](07-audit/cross.csv) · [PBO](07-audit/pbo.csv) · [分折记录](07-audit/walk.csv) · [压力](07-audit/safety.csv)

## 五、结论与复现

建议停止调整换标门槛。下一步若继续，以部分成交的剩余负债与持有资格解耦为重点，观察真实残仓在持有逻辑里造成的错误延续。不可提前释放未平本金。保留当前正式策略，无委托或调度改动。

每个版本独立编号 @0.1.0。使用原 Quant 工作区的 BZR 与 BZW 历史冻结输入，Python、NumPy 1.26.4。文件目录按北京时间 12 月 30 日研究启动时命名。已有完整路径直接核验，不重复回测。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -c "from tools.soxs_template.z8_bzw30_report import continue26; continue26()"
```
"""
 for n in re.findall(r'\]\((.*?)\)',doc):assert (home26/n).is_file()
 atomic_write(home26/'report.md',doc.encode('utf-8'))
 state=dict(version='BZW26–30@0.1.0',through=a.dates[-1],goal='主动降低换标贡献集中、周期敏感和成交脆弱性',runs={d.name:verify(d)for d in dirs},winner='F',probe='30R',observations=['30S改善半量成交与单次贡献','30V提高正常收益但残仓拖累','30R改善筛选期最坏情景，留后表现失效'],falsified=['普遍放快重新建仓','仅凭年化选择30V'],limits='独立月初带仓切换只有5次，三条新方案均未过全门槛',next='研究残仓结算与持有资格分离，不微调换仓成本阈值',orders=False,official=False,forward=0)
 atomic_write(home26/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[v for v in home26.rglob('*')if v.suffix in ('.json','.md','.csv','.npz')and v.name!='manifest.json']+[catalog26(p)for p in dirs]
 files+=[Path(__file__).with_name('z8_bzw'+name+'.py') for name in ('26_switch','26_attribution','30_minimax','30_audit','30_withdraw','30_report')]
 meta={p.resolve().relative_to(Path.cwd()).as_posix():digest(p)for p in files}
 atomic_write(home26/'manifest.json',json.dumps(meta,indent=2).encode())
 target=home26/'BZW26-30.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for f in files+[home26/'manifest.json']:z.write(f,f.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(target)as z:
  for file,sha in meta.items():assert hashlib.sha256(z.read(file)).hexdigest()==sha
 print(len(meta),target.stat().st_size,digest(target))
if __name__=='__main__':deliver()

