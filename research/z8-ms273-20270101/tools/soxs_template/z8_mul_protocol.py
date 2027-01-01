"""Pre-registered low-load screen, supersedes the former collection plan for research after 00-input."""
from .z8_mul_shared import *
sources={B:R/'z8-ms188-189_20270101/01b-raw',Z:R/'z8-ms245-248-permit_20270101/02-sell',G:prev/'03-recovery',L:prev/'04-lean'}
def path(c,k,m):
    return (sources[k]if m=='raw'or k==B else prev/'05-match')/(c+'-'+k+'-normal.npz')
def bind(f):
    p=f.parent;record=cat.parent/p.parent.name/p.name/'backtest_record.json'
    r=read_json(p/'results.json');h=digest(f)
    assert not f.name.endswith('-mm.npz')
    assert r['artifacts_sha256'][f.name]==h and digest(p/'protocol.json')==r['protocol_sha256']
    assert read_json(record)['artifacts_sha256']==dict(protocol=r['protocol_sha256'],results=digest(p/'results.json'))
    return dict(file=f.relative_to(R).as_posix(),sha256=h,protocol=r['protocol_sha256'],results=digest(p/'results.json'),binding=digest(record))
def start():
    if sealed(plan):return
    assert sealed(coverage)
    files=[path(c,k,m)for c in COSTS for k in anchors for m in ('raw','risk')]+[prev/'07-metrics/nav.csv',prev/'07-metrics/metrics.csv',prev/'05-match/fit.csv']
    refs=[bind(f)for f in dict.fromkeys(files)]
    seal(plan,[coverage],dict(inputs=refs,stage='仅日级。一台电脑一个研究进程，一次数值线程。MS253至MS256按次序执行。前次仅完成输入采集，未测候选。',hypothesis='获利后且半导体延续时转移可能延续趋势。避险、同步转弱或保护性退出应当留现或收回。若交互过少、额外摩擦侵蚀或收益集中则驳回。',design=groups,
        signal='已完成的MS251B逐币确认卖出净量。普通成交按扣双边费后的持仓均价盈亏划分，保护性先单列。风险释放按三类名义占比分摊。近五个共同期购入按先进先出抵扣，未成交不释放。MS252L只用当期。两核上期损失各除以前21个已完成区间均方根，截至0到1，取小后五期线性衰减取峰为同步压力。半导体最近五期累计亏损除以上述尺度乘根号五，截至0到1为走弱。预热满21期才引入压力。母版原21与63期均强且审批允许才新增。',policies={
        '253P':'正收益份额取五期，非正收益只准当期，保护性不转。',
        '254C':'不区分来源。五期与当期按半导体强弱分配，两份均乘一减同步压力。',
        '255J':'五期只接正收益且仍强，走弱部分及非正仅当期，保护不转。同步只限制新增，保留不超过上期的增强。',
        '255R':'在联合版上按同步压力与半导体走弱的乘积主动收回存量。',
        '256L':'只看当期盈利份额及最近一期同步强度，仅走MS252L当期，删五期分摊、走弱与主动收回。'},
        approximation='按预先决定的额度权重合成三条已审批路径MS251B、MS252L、MS246S分仓净损益与日历盯市。未获批的份额退回MS246S无转移。额外名义增加首期2.5点、连续5点，原额度失效即停。按相对上期权重变化产生的同一时点七腿及第三仓逐标的目标差收取10或30基点单边摩擦。原资金费与换手在母版中，不假设减仓成交再释放。日级近似不生成独立回执，不可验证真实退出、峰值与资金竞争。',
        matching='原倍率1.075。前813期正式年化标准差为目标。仅在已冻结原倍率和已配平的三条母版账本间统一插值，0到1二分，不外推，同权重同调价规则，偏差超过0.5%视为缺证。后段不重估。独立成交复核时须以仅缩放加密目标的完整账户重配。',
        study='邻档将相对无转移基准的许可强度乘0.8及1.2，合计上限1及原风险上限。原倍率另查去掉保护归因、延后一日许可、双倍切换摩擦、固定加密及第三仓为MS246S、撤前一及前三正段。后487期滚动504与扩展，隔离21，每63期更新。与MS185EM比较原倍率及等风险、前后两段及原生94。13段与固定63，首尾126和252，局部去重6和8块PBO，DSR仅本族分散度并以1546加15试验校正，不能替代累计验收。',selection='只看813期。原倍率主压年化均提高20个百分点或日历回撤均降低5个百分点，且双成本两种口径年化、日历回撤、共同Calmar均不退，风险匹配合格。按等风险较低Calmar、原倍率较低Calmar、低换手取前二，禁止补位。',stop='四格HYPE硬否决。主窗1300、无币982及后487期两成本两口径终值、回撤、Calmar均不退。主窗两口径头尾非重叠126和252胜率均至少60%，事件最大30%前三60%至少五正段，去最佳仍增，邻档通过70%，局部八块PBO不超20%，修正DSR至少95%。先锁后验，零入围停止。只对入围者串行分钟复演，延迟、部分成交、旧仓未退、买先卖后等同口径及200%模型压力上限，旧有其他门槛仍保留。未做不能标过。'))
    done(plan,priorCollection='00-input',inputs=len(refs),dailyOnly=True)
if __name__=='__main__':start()