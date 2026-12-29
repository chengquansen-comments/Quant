"""MS16. Freeze paper-only monitoring roles. No ingestion of real accounts or historic fill fabrication."""
from .z8_msf_design import *
from . import z3_decision_clock as clock
import argparse
from datetime import timedelta
V=X/'04-observation'
def policy():
    return dict(roles=bindings,version='Z8.MS16-paper@1.0.0',clock='z3-after-crypto@1.0.0',
      base=[id0[k]for k in ['D','A','R','JLR96']],shadow={'03A':'A','03B':'D'},keys=id0,
      end_of_history=dates[-1],inputs='所有版本同日，入篮与历史覆盖须可审计。由独立纸面引擎记录相同账户规模、当日原始申请、仓龄、库存、在途及压力许可，不借用旧检阅目标。',
      opening='在全部版本与双成本输入齐备并事前封存后，以下一有效共同收盘为起点。只从同步模拟现金开账，保留原规则预热。开账当日不计收益。未具备连续预热与独立执行底座时只登记，不启算。',
      timing='纽约收盘与UTC20日线都完成后决策。北京08:00前锁定下一期模拟申请。记录真实封存时点、前序哈希、行情截止、成本、原始信号与审批摘要；在下一决策后只按可核对的市场成交数据结算。缺日停止并另标新序列，禁止回填。',
      market_state='沿用各自原成交模拟与上游SV44-live，月初独立选标。冻结时已知历史禁止计入前瞻。时钟/脚本/成分变更必须重编号。',
      review=[126,252,504,1008],independent_events=['月初选标分歧及其退出和资金回收','三币倾斜改变了真实模拟库存','额外回补单档与累积档出现实际差异'],
      criteria='主比较 MS02 对 MS01 并列 R、JLR96。另做 MS03A/B 对各自母版。双成本、全组合、同平均名义、延迟、逐段撤回、三组周期和资金退出审查。前126与252期只作阶段检查，不自动决策。保留 z2-robustness@1.0.0 全部要求，重叠事件合并并追至恢复；少于五个独立正事件或不足四个完整非重叠窗口为不足。',
      orders=False,live=False,auto_run=False,automatic_upgrade=False)
def validate():
    check(V)
    plan=read_json(V/'plan.json')
    assert plan['rules']==policy()and plan['rules']['clock']==clock.CLOCK
    assert plan['sealed_at_utc']<plan['next_possible_decision_utc']
    assert (V/'plan.json').is_file()and digest(V/'plan.json')==read_json(V/'results.json')['results']['plan']
    return dict(plan=digest(V/'plan.json'),roles=bindings,readiness='awaiting_synchronized_paper_inputs',paper_returns=0,orders=False)
def seal():
    if (V/'results.json').exists():return validate()
    check(D)
    lock(V,'16',[D,ms.D,ms.P,ms.Q],dict(monitor=policy(),scope='只冻结前瞻协议，首个纸面账本未接入。'))
    now=datetime.now(timezone.utc)
    t=clock.model.x.PH.F.schedule(str(now.date()),str(now.date()+timedelta(days=15)))
    cut=min(clock.times(day)[2] for day in t if clock.times(day)[2]>now.timestamp()*1000)
    writer.write_frozen(V/'plan.json',dict(rules=policy(),sealed_at_utc=now.isoformat(),
        next_possible_decision_utc=datetime.fromtimestamp(cut/1000,timezone.utc).isoformat(),anchor=digest(D/'research.json')))
    close(V,plan=digest(V/'plan.json'),ready=False)
    return validate()
if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('action',choices=['seal','verify'])
    opt=arg.parse_args()
    print(json.dumps(seal()if opt.action=='seal'else validate(),ensure_ascii=False))
