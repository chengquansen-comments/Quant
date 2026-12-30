"""Read-only integrity tests and local evidence bundle for BZW01–05."""
from .z8_bzw05_account_r1 import *
import hashlib,zipfile
def verify_all():
 sources={}
 for d in (dst,embedded,same,out):
  h=verify(d);proto=read_json(d/'protocol.json')
  assert read_json(index(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':h}
  for filename,v in proto['data_visibility']['code'].items():assert digest(Path(__file__).with_name(filename))==v
  sources[d.name]=h
 for d in (trial,opt,check,feed,rank):verify(d)
 p=market()
 for c in COST:
  w=[r for r in readtab(dst,'predictions')if r['cost']==c]
  assert all(int(r['train_through'])<int(r['i'])for r in w)
  assert len(w)==len(set(r['date'] for r in w))
  base0=loadp(trial,c,'F')
  for k in cases:
   x=loadp(embedded,c,k)
   np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1.e-9)
   assert np.min(x['book'][:,4]/S-x['prior'])>=-1.e-8
   if k=='H5BZ':np.testing.assert_array_equal(x['book'][:1125],base0['book'][:1125])
  for level in ['F','H5BZ']:
   z=[r for r in readtab(dst,'oilDays')if r['cost']==c and r['key']==level]
   assert all(abs(float(r['net'])-float(r['fromOpen'])-float(r['beforeOpen']))<1.e-7 for r in z)
   records=readtab(trial if level=='F' else embedded,c+'-'+level+'-fills')
   assert abs(sum(float(r['pnl'])for r in records)-sum(float(r['net'])for r in z))<1.e-7
  for name in ('Hold','h3','h5','h10'):
   z=[r for r in readtab(out,'unitDays')if r['cost']==c and r['key']==name and r['lag']=='0']
   nav=np.array([float(r['end'])for r in z])
   np.testing.assert_allclose(np.cumprod([1+float(r['rate'])for r in z]),nav,rtol=1.e-11)
   assert np.all(nav>0) and len(nav)==1409
   assert max(float(r['opening'])for r in z)<1+1e-8
   if c=='main' and name=='Hold':
    trough=int(np.argmax(1-nav/np.maximum.accumulate(nav)))
    peak=int(np.argmax(nav[:trough]))
    assert p.days[p.lo+trough+1]=='2026-07-01' and p.days[p.lo+peak+1]=='2026-01-28'
    slv=p.op[p.days.index('2026-04-02'),2]/p.cl[p.lo+peak+1,2]*.999
    assert abs(slv-1+.3988025553)<1.e-7 and abs(nav[trough]/nav[peak]/slv-1+.3149928766)<1.e-7
 print('Verified',sources)
 return sources
def report():
 sources=verify_all()
 txt="""# 第三仓月度赢家的独立评估

**BZW01–05 · 2026-12-30 · 已见历史研究**

短期转弱能解释一部分布油亏损。月检仍有选标信息，实际承接资金时机与短期走势需要分开判断。单独给布油做 5 期减仓有局部改善，证据不足以改动正式策略。

## 一、先看选中的资产本身

以原四标的 LLY、GLD、SLV、BNO 中 105 期最高正收益者为当月赢家。当月首个共同收盘决定，下一纽约开盘建仓，持至下次月检收盘，单月独立假设双边扣费。上市后布油按 BZUSDT 开盘和标记价、实际单位资金费计。2021 年 10 月跨账本交接月和未走完的 2026 年 12 月不计入完整月统计。66 个月里主成本 41 个月盈利，40 个月跑赢第二名。第二名仅为相对参考，未加正收益门槛。平均每月净收益为 3.13%，第二名 0.43%。每月重新开平的统计与下文连续持有的年化不同。

|资产|完整入选月份|盈利月|月均净收益|
|---|---:|---:|---:|
|LLY|25|16|+3.56%|
|GLD|9|6|+1.80%|
|SLV|16|11|+4.55%|
|布油|16|8|+1.77%|

BZ 上市后五个完整入选月的独立净收益依次是 −2.53%、−11.10%、−24.45%、+19.35%、+21.49%。这五个月若逐月复合，合计 −5.08%。6 月亏损后有两个月大幅反弹。[逐月记录](research/month.csv)

## 二、布油在完整组合里为何亏损

原 F 复用 Z8.MS109b@0.1.0 和 Z8.BZR03-F@0.1.0 的已核对账本。主成本 BZ 的 6 段持仓中有 5 段平仓，12 月末段截至 12 月 10 日按标记价计。其中 5 月 29 日决策、6 月 1 日首次买入、8 月 11 日卖完的连续持仓累计亏损 3,582 U，占净损失约 78%。按决策月拆解如下。

|决策月|原 BZ 净损益 U|5 期减仓 U|固定缩仓 U|
|---|---:|---:|---:|
|4|−519|−333|−266|
|5|−6|+1|−1|
|6|−4,048|−2,631|−3,086|
|7|+280|+9|−163|
|8|+199|−155|+56|
|12，未完|−527|−495|−527|
|合计|−4,621|−3,605|−3,987|

实际仓位受双核借还、批准额度和未成交约束。上表与独立月收益的资金规模、建仓时点及持有期均不同。6 月承受较大下跌，7 月和 8 月获利有限。[实际执行模拟分段](research/episodes.csv) · [逐日归因](research/oilDays.csv)

主成本原油净亏损中，纽约共同收盘至次开合计 −3,774 U，次开至收盘连同模拟成交和成本合计 −847 U。按决策时 BNO 的 5 期方向分组，负组净损益 −3,683 U，内含开盘前 −3,511 U。此前持有的仓位承担这段风险。该分解按库存和资金费时点计算，不能把全部开盘前损失视为提早挂单可挽回的金额。1、3、5、10、20 期方向分组见[分期损益](research/exposure.csv)。

## 三、短期方向提供多少增量信息

BZW01–02 以每个决策日的当月赢家为对象，即使没有可投额度也持续观察。假设次开买入，持有至第 5 个共同收盘，扣双边成本。月末的固定期限标签继续跟踪原资产。主成本如下。

|观察位置|数量|后 5 期均值|胜率|盈利均值／亏损绝对均值|
|---|---:|---:|---:|---:|
|月检|68|+0.67%|52.9%|1.25|
|当月首次从零进场|31|−0.83%|45.2%|0.80|
|当月退出后再进|30|−1.23%|63.3%|0.34|
|已有仓位延续|640|+0.83%|59.8%|1.04|

后面三组以原 1,300 期执行库存确认，属于事后分组，不能直接作为可交易信号。首次和重入按该月与该标的定义，上月带入后平仓再进计重入。连续持仓标签会重叠。仅看 BZ 赢家，前 5 期走弱时，后 5 期平均 +0.10%，走强时 +0.31%。样本分别为 56 和 52 个日标签，只有 6 个月。[条件分布](research/conditional.csv)

慢模型用 105 期收益、当前对其他最强资产的领先幅度、入选天数和 20 期自身波动。快模型再加入 5、20 期收益。所有特征只用当日已完成价格，按训练样本标准化，固定岭惩罚为样本数的 0.1 倍。满 504 期后逐月扩展，只用该月首日前已完整结算的标签。三个月连续抽块 2,000 次。模型在所有赢家上共同训练，再逐资产评价，避免用六个月拟合一套专属布油模型。

43 个月 881 个可结算的留后标签，加入短期收益后均方误差增加 1.28%，相对改善的抽块区间 −4.21% 至 +0.84%。方向命中率从 56.19% 降至 53.46%。去掉 BZ 标签仍无可靠改善。留后使用既往已见历史，独立前瞻样本为零。[模型分组](research/model.csv) · [逐日预测](research/predictions.csv)

## 四、单独管理月度赢家

2021-05-03 至 2026-12-10 共 1,409 个共同收益期，前 109 期代理，10 月 6 日按原账本交接重选。独立账户从 1 倍目标开始，连续持有，同标的跨月不重复开平，信号变化后次开调整，资金费造成超额时次开缩回本金上限。负方向目标 50%，恢复非负回到 100%。独立诊断按开盘成交，不模拟盘口排队，不参与双核资金调拨。主／压分别为 10／30 基点。回撤按共同收盘，双成本顺序一致。

|日级依据|年化 %|最大回撤 %|Calmar|年换手 倍|
|---|---:|---:|---:|---:|
|月检原样续持|39.51／37.98|58.82／58.98|0.67／0.64|5.47／5.46|
|3 期|23.98／15.81|51.93／53.59|0.46／0.29|34.11／34.09|
|5 期|27.72／21.49|53.28／54.35|0.52／0.40|24.97／24.95|
|10 期|27.42／22.06|51.29／52.10|0.53／0.42|21.48／21.46|

原账户最深回撤从 2026-01-28 至 07-01。以 04-02 开盘换标为界，白银从峰值到卖出净损失 39.88%，之后布油到谷底再损失 31.50%，复合回撤 58.82%。5 期版主成本平均开盘敞口 79.83%。原版按已扣费日收益静态配到同平均敞口，年化仍有 32.28%。5 期版低 4.55 个百分点。邻域也没有改善。[独立账户](unit-r1/unit.csv) · [逐日净值](unit-r1/unitDays.csv)

## 五、放回 MS109b

75,000 U 固定执行规模，采用原三仓的复合记账、日历回撤、实际旧仓、原成本、模拟部分成交与在途限制。第一批仍受原 2.5 点和后续 5 点上限约束。短期机制按已批准申请减半，额外主动减仓每天最多 5 个百分点，双核心回收优先，回补受原上限约束。原 109 期未改。单独账户按状态调仓，组合按每日批准额计，两种年化不能直接相减。

|方案|主／压年化 %|主／压最大回撤 %|
|---|---:|---:|
|F 原 BNO 信号＋BZ 行情及资金费|383.27／344.12|22.93／23.96|
|上市后只对布油用 5 期减仓|385.79／346.73|22.93／23.96|
|上市后布油同平均敞口固定缩仓|384.80／345.81|22.93／23.96|
|所有赢家 5 期走弱时暂停新增|381.41／342.77|22.93／23.87|
|所有赢家 5 期走弱时分步减仓|376.80／337.84|22.93／23.96|

上市后 175 期内，主动版主／压平均实持油仓 4.38%／4.53%，固定版 4.42%／4.53%。主动版油腿比原版少亏 1,016／1,358 U，比固定缩仓少亏 383／454 U。固定缩仓以样本内敞口校准，只用于归因。主动版相对固定版组合终值 +1.16%／+1.16%。对两条既有路径剔除 05-29 至 08-11 决策对应收益后只余 +0.05%／+0.12%，这是事后剔除，未重造库存。若全部赢家用 5 期减仓，即使匹配分仓敞口，终值仍低 3.16%／4.25%。原 1,300 期延迟一日对照下仍低 9.69%／10.54%。全赢家版 126、252 期窗口胜率均未达标。局部 PBO 和 DSR 无法补足收益、集中度和前瞻的缺口。

[组合与分窗](unit-r1/joint.csv) · [等敞口](matched/fit.csv) · [布油归因](unit-r1/oil.csv) · [稳健性](unit-r1/robust.csv)

**研究判断**　保留原月选。下一阶段把“已有仓继续持有”“从零新开”“失败后再进”分开，检验选中资产的下行尾损和开盘前风险。特别关注重入高胜率与大额单次亏损能否同时解释。需要跨资产、跨行情的独立事件，移除最大事件仍保留改善才考虑晋级。无正式修改、交易或调度。

## 复核说明

各试验均以 Z8.BZW01-02、Z8.BZW03、Z8.BZW04、Z8.BZW05 的 protocol.json 中变体名和 @0.1.0 登记。原版 F 证据来自 z8-bzr01-08_20261230。资金费使用已记录值，沿用 6 月 24 日 04:00 UTC 单次记录缺口，不插值。初版独立账户资金费后本金上限检查失败，记录保存在 standalone，修正版 unit-r1 执行次开本金上限检查。

依赖本项目的原始 MS109b、JLR96、BZR 冻结档案、Python 和 NumPy 1.26.4。在 Quant 根目录依次运行 Python 模块 tools.soxs_template.z8_bzw03_fast、z8_bzw01_model、z8_bzw04_match、z8_bzw05_account_r1、z8_bzw06_report，后四个同一命名空间。已有结果用下列命令只读核验。

```powershell
python -B -c "from tools.soxs_template.z8_bzw06_report import verify_all; verify_all()"
```
"""
 atomic_write(root/'report.md',txt.encode('utf-8'))
 state=dict(id='Z8.BZW01-05',through='2026-12-10',scope='月度赢家独立账户、下一期开仓和留后模型、MS109b验证',sources=sources,known='短期减仓改善BZ单段；全篮子收益受损。',hypothesis='分开研究重入后尾损与隔夜旧仓风险',rejected='所有赢家统一5日半仓',watch='H5BZ仅事后观察',bottleneck='仅6段BZ，其中一段未完，夏季贡献集中',next='独立事件覆盖后复核预期损失，不按单一行情定参数',forward=0,promotion=False,live=False)
 atomic_write(root/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 files=[f for f in root.rglob('*')if f.suffix in ('.csv','.md','.npz','.json')and f.name!='hashes.json']
 files+=list(Path(__file__).parent.glob('z8_bzw*.py'))+[index(d)for d in (dst,embedded,same,out)]
 manifest={p.resolve().relative_to(Path.cwd()).as_posix():digest(p)for p in files}
 atomic_write(root/'hashes.json',json.dumps(manifest,indent=2).encode())
 dest=root/'BZW01-05.zip'
 with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for p in [*files,root/'hashes.json']:z.write(p,p.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(dest)as z:
  for k,v in manifest.items():assert hashlib.sha256(z.read(k)).hexdigest()==v
 print(len(files),dest.stat().st_size)
if __name__=='__main__':report()

