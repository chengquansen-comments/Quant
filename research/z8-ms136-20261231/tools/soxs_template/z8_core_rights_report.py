"""Local deliverables for the dual-core eligibility audit migration."""
from .z8_core_rights_audit import *
from . import z8_core_order_guard as guard0
import re,zipfile,hashlib,json
def rerun():
 ce_run();isolate();auditce();deliver()
def deliver():
 for p in (c0,c1,c5,c2):
  assert checkedce(p)
  cfg=read_json(p/'protocol.json')
  for q,h in cfg['data_visibility']['inputs'].items():assert verify(R/q)==h
 old=readtab(c2,'metrics');table=[]
 scenarios={'normal':'正常成交','half':'加密减仓半量','single':'延迟一日','stuck':'减仓积压'}
 names={'CE00':'正式MS109b复现','CE01':'加密恢复资格','CE02':'V7恢复资格','CE03':'加密报价身份','CE04':'双核资格及报价','CE05':'仅残仓重入报价'}
 for c in cost26:
  for case in casesCE:
   base0=referencece(c,case)
   for k in ceFocus:
    x=result(c,k,case)
    np.testing.assert_allclose(navret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
    np.testing.assert_array_equal(x['rows'][:109],base0['rows'][:109])
    if k in ('CE00','CE02') or k=='CE05'and case=='normal':np.testing.assert_array_equal(x['nav'],base0['nav'])
    if k=='CE04':
     t=x['rights'];expected=(t[:,:7]*t[:,7:14]>0)&(t[:,7:14]*x['approval'][:,17:24]>0)
     np.testing.assert_array_equal(expected,t[:,14:21].astype(bool))
    v=next(q for q in old if q['key']==k and q['cost']==c and q['case']==case and q['phase']=='full')
    row={'编号':k,'说明':names[k],'成本':'主'if c=='main'else'压','场景':scenarios[case]}
    for key,label,factor in [('cagr','年化%',100),('dd','日历最大回撤%',100),('calmar','共同Calmar',1),('turn','年换手倍数',1),('multiple','期末倍数',1),('relative','相对同场景终值%',100),('deep10','深回撤天数',1),('episodes10','10%以上回撤次数',1),('tail05','尾部损失均值%',100),('sharpe','夏普',1),('sortino','索提诺',1),('gross','平均名义%',100),('capture','上涨捕获%',100)]:
     row[label]=round(float(v[key])*factor,6)
    table.append(row)
 write(rootCE,'comparison-CN',table)
 def f(k,case,field):
  return '／'.join(f"{100*float(next(y for y in old if y['key']==k and y['case']==case and y['cost']==c and y['phase']=='full')[field]):.2f}" for c in cost26)
 lines=[]
 for k in ceFocus:
  for case in (casesCE if k in ['CE00','CE04','CE05']else ['normal','half']):
   lines.append('|'+k+' '+names[k]+'|'+scenarios[case]+'|'+'|'.join(f(k,case,label)for label in ('cagr','dd','relative'))+'|')
 tbl='\n'.join(lines)
 doc=f"""# 双核心持有资格与实仓分离　实施记录

2026-12-31　只读安全入口 core-order-guard@1.0.0　独立研究 Z8.CE00—05@0.1.0

## 上线边界

已新增在途核对入口，根约束和 J01、MS109b、JLR96、JYP06、R 手册均改用该入口采集与衔接。旧入口受登记摘要保护，保留用于历史复核，直接运行旧命令仍可能绕过新检查。新入口没有交易权限。本次没有接入真实账户、采集新快照、追加正式收盘记录或发送委托。实盘网络路径仍需在下一次授权只读检阅中核对。所有策略资格和报价变化仅在独立研究程序中，未切换正式版本。

[新入口使用说明](../../../../../runbooks/core-order-guard.md) · [中文对比](comparison-CN.csv) · [完整场景和分窗](02-evidence/metrics.csv)

## P0　在途核对

- 保存方向、单向模式、只减仓标识、原量、已成量与成交额。采集对相同标的与单号的相同回执去重，冲突记录阻断。未规范化的重复快照不交给冻结读取器。校验状态、时钟、标记价和原单。
- 普通委托按已完结成交扣除剩余量。同一合约累计待减量不得超过真实库存。拒绝未保护的反向单、同标的同时待增与待减、未核清条件单和跨期旧单。SOXS 使用空头方向。未成退出不能释放风险占用。
- 全部核准数量需由本版目标与当前合约规则换算并绑定快照。净缺口按方向扣减在途。目标变动后超量、方向冲突、原单不明时停止复用；重新报价上限只适用于相同订单，不得重复增加。MS109b 另核对委托与本次活动记录。旧版的额外约束仍然生效。只读 `append` 仅在明确执行时写本地正式衔接凭证。
- 合成测试包括持有 3 单位多头、挂出 8 单位非只减仓卖单，以及等价的 SOXS 空头超量买入。两者均被拒绝。原量 10、已成 4 的同向单只占 6 单位。已成交数量不再追加计入。

## P1　研究改动

CE00 原版逐日对照，CE01 只改加密恢复优先级，CE02 只改半导体恢复优先级，CE03 只改加密首建、主动加仓和漂移补仓的分类，CE04 联合应用。CE05 在看到联动结果后追加，仅把原有残仓的新周期首建归回首建，其他分类保持原样，属于事后归因对照。

每腿以相邻策略申请的方向和是否为零确定连续性。实际库存及订单仍决定可加规模、可平数量、保证金、风险仓龄和在途占用。若策略申请已经清零，再有同向申请时按新周期处理。临时审批拒绝不自动撤销策略申请。原 982 期加密两币交接在旧分配器最终分币后取值，其他时期与 V7 取仓龄前申请。判定按当时可见日级时钟。首帧无前值，报价保留原标签。

## 统一账本

2021-05-03 至 2026-12-10，共 1,409 期。前 109 期共用原代理，2021-10-06 后 1,300 期应用新规则，主压成本同为原 MS109b 口径，固定 75,000 U 执行，日收益复合。布油使用正式版历史代理。正常、加密减仓半量、延迟一个共同决策、积压为四条独立路径。各列为主／压，百分数。组合回撤含周末，Calmar 以共同收盘计。

|版本|成交情景|年化|最大回撤|相对同场景终值|
|---|---|---:|---:|---:|
{tbl}

**解释**　主成本半量情况下 CE05 共 103 条买入分类从已有仓加仓改为新周期首建，正常路径没有这种变化。它在加密半量下有较大改善，但并非正常成交收益提高。CE04 正常路径主成本改动的 116 次分类中，29 次是没有库存但资格连续，87 次是主动与漂移分类之间的转换。正常主成本增益不能归给仅修复残仓的规则。首建报价为原模型较保守规则，模拟依赖历史可成交条件。

正常成交 CE04 的压力成本最大回撤由 23.96% 增至 24.07%，压力 Calmar 由 14.35 降至 14.31，主成本正贡献前三占约 88%，正常路径局部八块 PBO 为 90%。半量 CE05 主成本最大正贡献约 33.70%，仍高于 30%。局部样本不足以推导全研究族合格。没有独立前瞻证据；不自动晋级。实际成交归属、订单风险和策略绩效分别评价。

[分类及审批变化](02-evidence/change.csv) · [分段与等敞口](02-evidence/stability.csv) · [局部 PBO](02-evidence/pbo.csv) · [非重叠窗口](02-evidence/windows.csv)

## P2　半导体实仓压力

CE02 与正式组合在四个原始场景中净值完全一致。长窗原账本以预先重演的 V7 仓位与经济损益衔接，并不模拟每个实际的半导体未平单。另建单独的签名目标与实际模拟库存表，覆盖 2016-12-09 至 2026-12-10 的 2,513 期，2017-01-03 前为现金。2021-10-06 切到原晚期仓位输入；另列原组合 1,300 期 V7 目标。使用原复权收盘换算数量，按全部、每次半量、滞后一日、首日卖出阻塞、先退旧后新等方式推进，名义低于 0.01 U 视为空。仅作路径压力，不计新的 V7 收益，也不声称交易所会如此成交。

十年主成本目标从零恢复 34 次。半量情景其中 20 次仍有库存，延迟 7 次，首日减仓受阻 6 次。原组合 1,300 期的半量情景为 17 次中 9 次。固定上游目标，对照空仓与实际模拟库存，CE02 的资格方向未发生变化。这里包括初始激活，和此前只计相邻目标的 15 次口径不同。SOXS 只允许空头、SOXL 和 SPY 只允许多头。SOXL 多头与 SOXS 空头在半导体底层同向。未模拟任何同合约实盘反手。

[库存压力汇总](02-evidence/v7.csv) · [逐次余量](02-evidence/v7-events.csv)

## 复现

依赖原工作区的登记、冻结数据及 NumPy 1.26.4。保留两个早期未通过的开发记录。首次检查未考虑历史两币再分配，第二次将动态编译缓存命中误判为未执行。修订版逐步检查实际回调和原八条路径逐数组一致。报告只采用通过复核的 R2 证据。命令均从 Quant 根目录执行，不需要真实账户。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
python -B -m unittest tools.soxs_template.test_z8_core_order_guard
python -B -m tools.soxs_template.z8_core_rights_replay_r2
python -B -m tools.soxs_template.z8_core_rights_isolate
python -B -m tools.soxs_template.z8_core_rights_audit
python -B -m tools.soxs_template.z8_core_rights_report
```
"""
 for p in re.findall(r'\]\(([^)]+)\)',doc):assert (rootCE/p).is_file(),p
 atomic_write(rootCE/'report.md',doc.encode('utf-8'))
 state=dict(version='Core-Eligibility-CE00-05@0.1.0',scope='在途订单接入与双核心资格分离',through=a.dates[-1],evidence={p.name:verify(p)for p in (c0,c1,c5,c2)},guard=guard0.VERSION,status='新核对入口；策略改动只供研究',observation='CE05 残仓重入首建报价，正常路径复现，半量执行有改善',limitations=['未访问真实账户','V7是固定目标库存压力','正常压力成本回撤未过','前瞻为零'],next='复核新进入及半量场景的逐次成交与集中度',orders=False,officialChange=False)
 atomic_write(rootCE/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
 src=Path(__file__).parent
 files=[v for v in rootCE.rglob('*')if v.is_file()and v.suffix in ('.json','.csv','.md','.npz')and v.name!='manifest.json']
 files+=[catce(p)for p in (c0,c1,c5,c2)]
 files+=[src/('z8_core_'+s+'.py')for s in ['order_guard','order_review','rights','rights_replay_r2','rights_isolate','rights_audit','rights_report']]
 files+=[src/'test_z8_core_order_guard.py',Path('runbooks/core-order-guard.md')]
 files+=[Path('runbooks')/(s+'-official-review.md')for s in ('j01','jlr96','ms109b','jyp06','jlc60-r')]
 files+=[R/d/'00-parity'/'failed_run.json'for d in ('core-rights_20261231','core-rights-r1_20261231')]
 manifest={q.resolve().relative_to(Path.cwd()).as_posix():digest(q)for q in files}
 atomic_write(rootCE/'manifest.json',json.dumps(manifest,indent=2).encode())
 target=rootCE/'Core-Eligibility.zip'
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=2)as z:
  for q in files+[rootCE/'manifest.json']:z.write(q,q.resolve().relative_to(Path.cwd()).as_posix())
 with zipfile.ZipFile(target)as z:
  for k,v in manifest.items():assert hashlib.sha256(z.read(k)).hexdigest()==v
 print(len(manifest),target.stat().st_size,digest(target))
if __name__=='__main__':deliver()

