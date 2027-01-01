"""Local Chinese evidence report. No operational authority."""
from .z8_jms117_audit import *
from .z8_jms117_diagnose import O,HEAD
from .z8_jms117_isolate import G,names0
from .z8_jms117_breakdown import G0
from .z8_jms117_common import W0,U0,F0
from collections import Counter
from zipfile import ZipFile,ZIP_DEFLATED,ZIP_STORED
import re
def index(folder,name,fields):return {tuple(r[k]for k in fields.split()):r for r in table(folder,name)}
def pct(x):return f'{x:.2%}'
def sig(x):return f'{x:+.2%}'
def cm(x):return f'{x:.3f}'
def plus(x):return f'{x:+.3f}'
def val(x):return f'{x:.2f}'
def pp(x):return f'{100*x:+.2f}'
def count0(x):return str(int(x))
def pair(fn,fmt=pct):
    return '／'.join(fmt(float(v))if v not in (None,'')else '—' for v in map(fn,costs))
def lines(head,rows):
    def one(row):return '| '+' | '.join(str(q)for q in row)+' |'
    return '\n'.join([one(head.split()),one(['---']*len(head.split())),*[one(z0)for z0 in rows]])
def run():
    parts=[D,I,G,P,L,E,FLOW,T,M0,A,O,HEAD,G0,F0,U0,W0]
    hashes={p.name:check(p)for p in parts}
    metrics0=index(M0,'metrics','key cost mode phase')
    ranks={r['key']:r for r in table(M0,'ranking')}
    events=index(M0,'concentration','key cost mode group')
    windows=index(M0,'windows','key cost mode phase n tail')
    ci=index(M0,'bootstrap','key cost mode phase width')
    fit=fitinfo()
    pay=index(M0,'execution','key cost')
    attr=index(M0,'attribution','key cost phase')
    tests=index(T,'tests','key cost case')
    compare=index(T,'legacy','key cost mode phase')
    stress=index(W0,'summary','key cost mode')
    rawpressure=index(T,'stress','key cost mode')
    evidence=index(W0,'components','key cost scene')
    sc=index(T,'scenarios','key cost mode case phase')
    limits=table(A,'gates')
    pbo=index(A,'pbo','scope phase n')
    dstat=index(A,'dsr','scope key cost phase')
    no0=index(M0,'unchanged','key cost')
    original,small=reps()[:2]
    dev=reps();alts=list(dict.fromkeys(aliases0 for aliases0 in dev))
    def item(k,c,q,mode='raw',ph='full'):return float(metrics0[k,c,mode,ph][q])
    def pair0(k,q,fmt=pct,mode='raw',ph='full'):return pair(lambda c:item(k,c,q,mode,ph),fmt)
    def low(k,mode='raw',ph='full',q='calmar'):return min(item(k,c,q,mode,ph)for c in costs)
    def label(k):
        return {B:'MS185EM',J:'JMS103-relClip','F43':'上轮 F43','I94':'上轮 I94','cash':'上轮 F43 留现'}.get(k,k)
    def row(k,m='raw'):
        return [label(k),*[pair0(k,n,f,m)for n,f in [('cagr',pct),('dd',pct),('turn',val),('calmar',cm)]],cm(low(k,m)),pair0(k,'relative',sig,m)]
    def riskrow(k):
        return [label(k),pair(lambda c:fit[c,k]['scale'],cm),pair(lambda c:fit[c,k]['base'],cm),pair(lambda c:fit[c,k]['err']),pair0(k,'riskGap',sig,'risk','late'),pair0(k,'refCM',cm,'risk'),pair0(k,'excessCM',plus,'risk'),pair0(k,'relative',sig,'risk','late')]
    def periods0(k,ph):
        return [k,ph,pair0(k,'relative',sig,'risk',ph),pair0(k,'dd',pct,'risk',ph),pair0(k,'refDD',pct,'risk',ph),pair0(k,'excessCM',plus,'risk',ph)]
    def weights(k,mode):
        return [k,mode,*[pair0(k,q,f,mode)for q,f in [('multiple',val),('crypto',pct),('gross',pct),('n10',count0),('n15',count0),('n20',count0),('d20',count0),('longest',count0),('tailLoss',pct),('sortino',val),('upcapture',pct)]]]
    def quota(q,field):return float(ranks[q][field])
    def highest(order,field):return max(order,key=lambda k:(int(ranks[k]['match'])if field.startswith('risk')else 1,quota(k,field)))
    def screen(group):
        x=list(group)
        return [[q,mode,len(x),sum(quota(k,mode+'_fullCM')>1e-10 for k in x),sum(quota(k,mode+'_fullCAGR')>=1 for k in x),
              sum(quota(k,mode+'_fullMDD')>=.05 for k in x),sum(quota(k,mode+'RelativePass')>0 for k in x),sum(quota(k,mode+'_fullpoints')>=1 for k in x),
              sum(quota(k,mode+'_fullsaved')>=.05 for k in x),sum(quota(k,mode+'PointPass')>0 for k in x)] for q in ['搜索'if len(x)==100 else '精简']for mode in ['raw','risk']]
    def win(k,n,t):
        return '／'.join(windows[k,c,'risk','full',str(n),str(t)]['win']+'/'+windows[k,c,'risk','full',str(n),str(t)]['count']for c in costs)
    def group(k):
        return [k,*[pair(lambda c:events[k,c,'risk','events'][q],f)for q,f in [('positive',count0),('negative',count0),('top1',pct),('top3',pct),('effective',val)]],*[win(k,n,u)for n in (126,252)for u in (False,True)]]
    def scenario(k,m):
        return [k,m,pair(lambda c:stress[k,c,m]['peak'],lambda x:f'{x:.3%}'),pair(lambda c:stress[k,c,m]['hits'],count0),pair(lambda c:stress[k,c,m]['refHits'],count0),
                pair(lambda c:stress[k,c,m]['heavy'],count0),pair(lambda c:stress[k,c,m]['refHeavy'],count0),
                *[pair(lambda c:sc[k,c,m,q,'full']['relative'],sig)for q in ['single','half','half3','stuck','omit']]]
    def withdrawal(k):
        return [k,*[pair(lambda c:tests[k,c,q]['relative'],sig)if (k,'main',q)in tests else '不足'for q in ('main1','stress1','main3','stress3','quarter','noProxy')],
            *[pair(lambda c:tests[k,c,k+q]['excessCM'],plus)for q in ('L','H')]]
    def portfolio(k):
        return [k,*[pair(lambda c:attr[k,c,'full'][q],f)for q,f in [('crypto',val),('semi',val),('third',val),('cryptoDiff',sig),('reserve',sig),('nominal',sig)]],
             *[pair(lambda c:pay[k,c][q],f)for q,f in [('fills',pct),('reduce',pct),('fees',val),('transfer',val),('fund',val)]]]
    deletes=['取消额外币间倾斜','不另加BTC趋势分','不另加广度分','不另加绝对方向','不另加相对强度','不另加波动能量差','取消盈利回落时的缓降','去能量、绝对与倾斜','保留主因子及广度等','主因子加基本保护']
    def simp(k):
        t0=next(r0 for r0 in table(E,'decisions')if r0['key']==k)
        return [k,deletes[list(simple).index(k)],t0['changes'],pct(float(t0['minimum'])),'通过'if int(t0['pass0'])else '未通过',cm(low(k,'risk')),pair0(k,'cagr'),pair0(k,'dd'),pair0(k,'turn',val)]
    def aggregate(p):
        nominal=highest(p,'raw_full');risk0=highest(p,'risk_full');income=highest(p,'raw_fullpoints');draw=highest(p,'raw_fullsaved')
        return [nominal,risk0,income,draw]
    first100=aggregate(fixed);ten=aggregate(simple)
    visible=list(dict.fromkeys([*dev,*first100,*ten]))
    tags=[B,*visible,*diag,J]
    assert len(ranks)==110 and len(table(P,'loops'))==100 and len(table(E,'loops'))==10

    bridge=table(M0,'handover') if (M0/'handover.csv').exists()else []
    expo=index(M0,'isolation','key cost mode phase')
    isolation=index(G,'sameclock','key cost phase')
    checked=index(O,'checks','key cost case')
    for pathid,r0 in checked.items():
        if pathid in evidence:
            r0['peak']=evidence[pathid]['comparable'];r0['hits']=evidence[pathid]['hits']
    guard0=index(T,'tests','key cost case')
    trial=table(M0,'ranking')
    loops=[dict(step=i,stage='搜索'if i<=100 else '精简',**rec)for i,rec in enumerate(table(P,'loops')+table(E,'loops'),1)]
    csvout(root,'loops',loops);csvout(root,'scores',trial)
    versions=[dict(key=k,id=v)for k,v in refs.items()]+[dict(key='only-'+k,id=v)for k,v in diag.items()]+[serial(k)for k in trials]
    csvout(root,'versions',versions)
    def serial2(k):return label(k)+'（'+ranks[k]['signal']+'，'+ranks[k]['budget']+'）'
    def pair1(t0,q,formatter=pct):return pair(lambda c:t0[c][q],formatter)
    def organic(k,mode):
        return [k,mode,*[pair(lambda c:expo[k,c,mode,'full'][field],fmt)for field,fmt in [('cryptoCash',val),('v7Cash',val),('thirdCash',val),('v7Shift',sig),('meanAbsTargetChange',pct)]],pair0(k,'relative',sig,mode,'late')]
    def isolate(k,ph):
        return [k,ph,*[pair(lambda c:isolation[k,c,ph][field],fmt)for field,fmt in [('jointCM',cm),('cryptoCM',cm),('difference',sig),('v7Diff',sig),('cashV',val),('cashC',val),('error',pct)]]]
    def protection(k):
        return [k,pair0(k,'relative',sig),pair(lambda c:guard0[k,c,'noGuard']['relative'],sig),pair(lambda c:guard0[k,c,'shieldOnly']['relative'],sig),
            pair(lambda c:(1+item(k,c,'relative'))/(1+float(guard0[k,c,'noGuard']['relative']))-1,sig),
            pair(lambda c:float(guard0[k,c,'noGuard']['calmar']),cm),pair0(k,'calmar',cm)]
    def quality(k,ph):
        return all(item(k,c,'excessCM','risk',ph)>1.e-10 for c in costs)
    best=highest(list(trials),'risk_full');top=highest(list(trials),'raw_full')
    goals={k:sum(int(x[k])for x in trial) for k in ('rawRelativePass','riskRelativePass','rawPointPass','riskPointPass')}
    matchCount=sum(int(x['match'])for x in trial)
    cross=[k for k in trials if int(ranks[k]['match']) and all(quality(k,ph)for ph in ('full','late','post','actual'))]
    robust=[k for k in trials if int(ranks[k]['match'])and quota(k,'risk_fullCM')>0 and quota(k,'risk_fullpoints')>=0 and quota(k,'risk_fullsaved')>=0]
    maximum=max(float(r['v7error'])for r in expo.values())
    title='开发期选中 '+original+'，精简复核 '+small+'。等风险全窗最高分为 '+best+'（'+cm(low(best,'risk'))+'），原倍率最高分为 '+top+'（'+cm(low(top))+'）。'
    after=read(E/'results.json')['results']
    conclusions=read(A/'results.json')['results']['judgement']
    meta=dict(controls=refs,versions=versions,representatives=dev,search=fixed,drops=simple,admission='2025-09-05',confirmed=False,
              forecast='已见历史',gates=goals,matched=matchCount,chosen=after,verdict=conclusions)
    save(root,'candidate.json',meta)
    md=['# JMS117–123｜只调整加密风险的三仓研究',
        '**'+title+'**  '+('没有方案同时达到两个目标。' if not any(goals.values())else '分别按下表核对两个目标。')+'正式版维持 MS185EM。',
        '## 一　主窗与目标',
        '从 2021-05-03 共同收盘归一，至 2026-12-10 共 1,409 个收益期。纽约日级决策与 UTC 20 点及历史短市截止，前 109 期代理，后 1,300 期为原执行账本。75000 U 固定执行规模，净值指数复利，容量不可外推。均为已见历史。每对数值左为主成本、右为压力成本，保留单边 10／30 基点、资金费、借贷、冲击与调拨。Calmar 按共同收盘算，另列含周末的日历回撤。',
        '以原倍率 MS185EM 为参考，年化收益率翻倍需达到 '+pair(lambda c:item(B,c,'cagr')*2)+'，回撤相对降 5% 需不超过 '+pair(lambda c:item(B,c,'dd')*.95)+'。百分点口径分别为年化至少 '+pair(lambda c:item(B,c,'cagr')+1)+' 和回撤不超过 '+pair(lambda c:item(B,c,'dd')-.05)+'。配平时各自改用同风险对照。下列计数要求两个成本均达标。',
        lines('阶段 口径 轮数 Calmar提高 年化翻倍 回撤降5% 相对同过 年化增100点 回撤降5点 点数同过',screen(fixed)+screen(simple)),
        '110 项中 '+str(matchCount)+' 项双档配平在容差内，等风险全窗收益回撤均守住且 Calmar 双档提高的有 '+str(len(robust))+' 项。全窗、执行段、三币期和锁定后段都保持等风险双档 Calmar 改善的有 '+str(len(cross))+' 项。不同条件单列，不以排名代替验收。',
        '开发期代表为 '+serial2(original)+'。删减从同一开发代表开始。若两档原倍率与配平开发期均无日级压力超限者存在，另查其中较低 Calmar 最高者，否则复核缺口日数合计最少的其他版本。未用后段重选。',
        '### 原倍率',
        lines('版本 净年化 日历回撤 年单边换手 共同Calmar 低Calmar 相对终值',[row(k)for k in tags]),
        'Q 系列和 S06 为上轮信号对照。原始后段成交和股仓基础直接复用，前 109 期冻结正式份额重算，收益和旧报告可能不同。未给这些旧信号叠加本轮附加保护。JMS103 保留原宿主原账本。实际交易权益与每期固定规模模拟分开。',
        '### 训练风险配平后',
        lines('版本 净年化 日历回撤 年单边换手 共同Calmar 低Calmar 配对终值差',[row(k,'risk')for k in [*visible,*diag]]),
        '开发用 2021-05-03 至 2024-12-31 的 922 个共同收益期，主压分别匹配组合净收益样本标准差，后 487 期锁定。以分仓协方差估初始倍率，再仅降低高风险侧的四币申请，最多五次完整重放。加密系数 0.25 至 1，校准误差上限 0.5%。V7 基础倍率一直为 1.075。每个版本和自己的配对基准比较，名单中跨方案风险尺度可能有差异。未配平项仅保留诊断。',
        lines('版本 加密系数 对照系数 风险误差 后段漂移 配对基准CM 候选CM差 后段终值差',[riskrow(k)for k in [*visible,*diag]]),
        '[110项完整排名与目标](scores.csv) · [实验记录](loops.csv) · [版本清单](versions.csv) · [校准过程](02-full/fit.csv) · [分段对比](06-metrics/metrics.csv)',
        '## 二　改变加密风险与整体缩放的区别',
        '对四个旧规则单独复核，保持原始申请、时点、再平衡与上游资本相同。仅改变训练期波动配准的缩放范围。在整体缩放一侧，必要时同时压缩半导体。后两列钱数为固定规模逐期损益差，单位 U。终值差为两个配对增量之比减一，保留各自参考基准。late 是锁定后段。actual 从 2021-10-06 起，post 是 2025-09-05 后的三币段。',
        lines('版本 窗口 整体缩放CM 单缩加密CM 配对终值差 V7名义差 V7损益差 加密损益差 整体误差',[isolate(k,ph)for k in names0 for ph in ['full','late']]),
        '配平前后及与同情景正式账本相比，半导体增强前的基础申请逐日最大误差为 '+f'{maximum:.3g}'+'。前段直接固定母版基础份额和投票，后段从已记录的授权金额扣回预留比例与增强系数核对。最终股仓仍会因共用资金、压力、仓龄、在途和第三仓预留而变化。',
        lines('版本 倍率 加密损益差 半导体差 第三仓差 V7实持均值差 V7目标绝对偏差 后段终值差',[organic(k,mode)for k in dev for mode in ['raw','risk']]),
        '[同输入缩放对照](02a-isolation/sameclock.csv) · [V7 基础与实持差异](06-metrics/isolation.csv) · [原规则校准差异](06-metrics/oldcalibration.csv)',
        '## 三　精简验证',
        '10 轮独立删除，均保留硬保护。比较各自的开发期原倍率及配平版本，两档均要求 Calmar 至少保留原型 99.5%，年化至多低 0.5 个百分点且回撤至多多 0.1 个点。最小保留率取四种条件中最低值。允许的简化优先删项多、低换手，其次高 Calmar。等价单列。若全部不通过，只取最低保留率最高的不同路径做反证。表中最后四列为全窗，收益、回撤和换手列按原倍率。',
        lines('编号 删项 变化期数 最低保留率 保留验收 等风险低CM 原倍率年化 回撤 换手',[simp(k)for k in simple]),
        '删掉一个分数项时，原始数据仍可能经组合因子、市场许可及上游规则进入模型。D08 同时删去绝对方向、能量和额外倾斜，D09 仍保留预算行为与盈利缓降，D10 也保留基础保护。算分所需的输入与控制风险的必要输入分别对待。',
        '[删减结果](04-simplify/decisions.csv) · [删减配准](04-simplify/fit.csv) · [训练期入选顺序](03-rank/ranking.csv)',
        '## 四　从信号到真实成交',
        '本轮组合 10 类信号与 10 类申请方式。每行同等处理当日合格成员，只用该币已完成的价格、波动、相对变化及量价特征。信号主项双权，自身 20 日方向、相对 BTC 表现、上下行能量差各一权。组合脉冲由双权成员均值、BTC 方向和成员广度构成。BTC 熊态突破并保持时，视相对强弱压缩成分币额度。恢复只跟随当期许可。未获授权的币维持零，不从实际库存补造资格。原生 BTC 先按原规则生成，配平系数统一作用四币。没有新币提前作用，HYPE 从 2025-09-05 起一次加入。额外申请的强度每期最多上升 1/8 或回收 1/4，保护预算以较严者优先。',
        '单独申请的增量受原成分需求和一倍授权中较小者约束，单币总目标不超过原目标两倍，不以币名分配。价格急跌或禁止时不允许扩张。最近 20 个完整日的正对数收益均方根乘以根号 5，取 BTC 和有效成员中最高值并截到 25%，作为审批的附加上行变动。对已有数量与可能先买入的新增量放大计压，保持 80% 线。该缓冲不强制平旧仓，也不构成对在途最坏情况的保证。独立的分钟重放核验持有、在途、同分钟先买和整个期间推迟卖出。',
        '原时钟固定收盘信号，历史短市使用原可见切点。代理期只重演日级开盘与收盘。合约期保留 345 挂单、月初第三仓、资金回收、V7 及义务审批；先核实卖出方可释放预算。BNO 有旧库存时继续按旧工具计价、融资，直至归零再接入布油合约。代表中计入收益的头寸来自独立重放。前段和后段按库存差计费交接，未把 2021-05-03 之前的收益或高水位带入统计。',
        lines('方案 口径 终值倍数 加密均值 总名义 10%次数 15%次数 20%次数 深回撤天 最长水下天 5%尾损 索提诺 上涨捕获',[weights(k,q)for k in dev for q in ['raw','risk']]),
        lines('方案 加密损益差 半导体差 第三仓差 实际加密变化 同预留终值差 同名义终值差 成交率 减仓成交率 费用合计 调拨费 资金费',[portfolio(k)for k in dev]),
        '以上原倍率分仓净损益和费用按 U。成交率和交易费用为后 1,300 期，前段和桥接费用另存。静态等名义和同预留只作归因。提高对风险的预留不保证多赚，下表把保护与申请单独重放。相对正式版的终值差为完整账本的对比。',
        lines('候选 两者并用 只改申请 只加保护 保护相对无保护增量 无保护Calmar 有保护Calmar',[protection(k)for k in dev]),
        '[组合预留与费用归因](06-metrics/attribution.csv) · [早段、交接和实际成交](06-metrics/execution.csv) · [代表逐期账本](06-metrics/journal.csv) · [逐年收益](06-metrics/years.csv)',
        '## 五　检验能否跨时期保留增益',
        lines('代表 窗口 相对终值 候选回撤 基准回撤 Calmar差',[periods0(k,ph)for k in dev for ph in ['design','late','pre','post','actual']]),
        '以上使用各自配平后的同窗对照。pre 至入篮前，post 为 318 期三币窗口。最后 94 个共同期只作原生重叠参照。将前 109 期保持为原版，下表检查原倍率收益对早段的依赖。最后两列使用旧版 JMS103-relClip 的独立资金账本；若其风险更高，历史对照自身按原整体缩放。误差超限的配对只作诊断。',
        lines('代表 低Calmar 前段固定后低Calmar 固定后回撤 固定后终值差 配平后对103终值差 对103误差',[[k,cm(low(k)),cm(min(float(no0[k,c]['calmar'])for c in costs)),pair(lambda c:no0[k,c]['dd']),pair(lambda c:no0[k,c]['relative'],sig),pair(lambda c:compare[k,c,'risk','full']['relative'],sig),pair(lambda c:compare[k,c,'risk','full']['err'],sig)]for k in dev]),
        '计算 14 个冻结区间的相对净对数贡献。正项归一化，独立正贡献少于五段视为不足。附加的 63 期分块从原 1,300 期开始，前 109 期列为残差。下表按配平结果，首尾窗口分别重置高水位且不重复计票。三币段只有两个 126 期和一个 252 期窗口。',
        lines('代表 正段 负段 最大占比 前三占比 有效正段 126首 126尾 252首 252尾',[group(k)for k in dev]),
        lines('代表 撤主最佳 撤压最佳 撤主前三 撤压前三 撤26Q2 换回旧前段 低邻档CM差 高邻档CM差',[withdrawal(k)for k in dev]),
        '撤回按原倍率回到指定时点，把候选申请和本轮额外保护换回正式版，再连续清算。季度按结算日取 2026 年 4 至 6 月。邻域是原分步目标的 0.8 和 1.2 倍，硬限不放宽。抽块同步重抽配平后的收益差 5,000 次，下表为终值差的 2.5% 与 97.5% 分位和双正频率。',
        lines('方案 63期下限 上限 双正 126期下限 上限 双正',[[k,*[pct(float(ci[k,'main','risk','full',w0]['both']))if tag=='both'else pair(lambda c:ci[k,c,'risk','full',w0][tag],sig) for w0 in ['63','126']for tag in ('low','high','both')]]for k in dev]),
        lines('时序重选 相对终值 Calmar差',[[kind,pair(lambda c:tests['W',c,kind]['relative'],sig),pair(lambda c:tests['W',c,kind]['excessCM'],plus)]for kind in ['expand','roll']]),
        '时序选择用原倍率的 100 项和 MS185EM，初始 504 期后隔 21 期，再每 126 期扩展或滚动重选。每折只依据过去共同收盘，沿用已可见的信号记忆，持续重演实际资金与库存。后验删减不回填。训练后选择与全窗回看必须分开阅读。',
        lines('范围 阶段 路径数 去重后 六块PBO 八块PBO',[[pop,ph,pbo[pop,ph,'8']['columns'],pbo[pop,ph,'8']['unique'],*[pct(float(pbo[pop,ph,n]['pbo']))for n in ['6','8']]]for pop in ['current','risk','union']for ph in ['full','design','late','pre','post']]),
        'current 为本轮原倍率及对照、删减、实际检查的邻档。risk 只用 110 项配平路径及正式版，用于诊断。union 按相同真实覆盖延续旧家族，保留原计数与清单缺口，按两档逐期收益 1e−10 去重。DSR 报独立与自相关修正，高值可来自共享的原策略。按 z8-risk-review@1.1.0 没有将独立前瞻作为门槛，所有历史均已见。不得用累计族的低 PBO 抵消单项失败。',
        '## 六　执行压力与反证',
        lines('代表 口径 1.3峰值 缺口日 对照日 1.5超限日 对照日 延迟终值差 加密半量 第三仓半量 积压 去油',[scenario(k,q)for k in dev for q in ['raw','risk']]),
        '压力日为各情景按日期去重并集。1.3 倍涵盖提交、日末、权益、持仓、未成交、同分钟和区间买先。1.5 倍为固定本金口径，模型缺口不代表实际强平。后 1,300 期按 2,723,100 分钟复核，前 109 期日级代理单列。第一期及合约交接按原边界初始化。半量与积压等执行故障只施加于有对应执行证据的后段。其他方案没有相同的分钟峰值认证。',
        '补充观察只检查全窗等风险最高，以及全窗原倍率不损收益回撤中较低 Calmar 最高者；若没有后者则选双档较小年化增量最高者。该表优先使用统一口径，若有不在复核集的其他项则保留内部口径。原倍率分钟补查不重选，不计作新的策略轮次。',
        lines('事后入选 正常超限日 延迟超限日 最高压力正常 最高压力延迟',[[k,*[pair(lambda c:checked[k,c,sc0][col],fmt)for col,fmt in [('hits',count0),('peak',pct)]for sc0 in ['normal','single']]]for k in sorted(set(r['key']for r in checked.values()))]),
        '另列事后每五期从已经成交的原版和一百个账户中挑选最佳者，估算主压年化 '+pair(lambda c:float(next(r['cagr'] for r in table(O,'space')if r['cost']==c and r['length']=='5')))+'。已用未来行情、未计换轨成本和差异持仓衔接，不能实际实现，不能作为可交付的增益。',
        '[逐项验收](08-audit/gates.csv) · [统计指标](08-audit/pbo.csv) · [DSR](08-audit/dsr.csv) · [事件明细](06-metrics/events.csv) · [时序计划](05-lock/plans.csv) · [统一压力复核](07b-comparable/summary.csv) · [原缓冲警戒](07-validation/stress.csv) · [执行情景](07-validation/scenarios.csv) · [事后检查](06c-diagnostic/checks.csv)',
        '## 七　证据、适用范围与复现',
        '旧说明对两个编号的文字有误。Q059 与 Q060 的主因子是 5 日趋势效率减 20 日趋势效率后作双曲正切，Q089 是相对 BTC 的短中期强度变化。此次按原始代码及其冻结目标复用，旧文件不改写。固定前段份额后的 Q 组对照需要与本轮同口径数据比较。复用 Q059 等时不加新缓冲。新旧差异同时含分币配置、分配规则和新增审批，不能归因于某一项。单独控制实验见第二、四节。',
        '本轮只读历史回放。未授权实盘、账户接管、交易或修改 MS185EM。配平的乘数是研究对照，不能直接作为实际委托倍率。1.3 情景复核不构成对更极端行情的安全承诺。未观测前瞻不计算为通过或失败。',
        '按本地原 Quant 环境和冻结上游数据运行。摘要包和完整包均含本批代码，不含全量原始行情库与旧引擎环境。重建使用相同版本上游证据及独立输出目录。已封存目录只读校验，不能覆盖原证据。',
        '\n'.join(['~~~powershell',"$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'","$env:OPENBLAS_NUM_THREADS='1'","$env:PYTHONIOENCODING='utf-8'",
          *['python -B -X utf8 -m tools.soxs_template.z8_jms117_'+n for n in ('design','engine','diagnose plan','rerun','isolate','reduce','verify','metrics','breakdown','explain','measure','common','audit','diagnose','report')],'~~~']),
        '[设计与样本](00-plan/protocol.json) · [置换与前缀检查](01-input/preflight.csv) · [申请次数](01-input/signals.csv) · [候选配置](candidate.json) · [研究状态及代码摘要](state.json)',
        '## 附录　100 轮新方案',
        '按事前编号顺序。首列为训练期等风险较低 Calmar，随后是全窗等风险分数和原倍率下的收益、回撤、换手及两成本日级压力计数之和。原倍率日级压力仅筛查。',
        lines('编号 信号 预算 开发低CM 全窗低CM 原倍率年化 原倍率回撤 年换手 压力计数',[[k,ranks[k]['signal'],ranks[k]['budget'],cm(quota(k,'risk_design')),cm(quota(k,'risk_full')),pair0(k,'cagr'),pair0(k,'dd'),pair0(k,'turn',val),ranks[k]['daily']]for k in fixed])]
    comparegroups=index(G0,'groups','group name mode phase')
    def describe(name):
        f=lambda ph,tag:comparegroups['budget',name,'risk',ph][tag]
        return [name,*[f(ph,'dualWins')+'/'+f(ph,'n') for ph in ('design','full','late','post')],*[cm(float(f(ph,'median')))for ph in ('design','full','late')]]
    where=md.index('## 三　精简验证')
    md[where:where]=['### 每类预算是否跨期有效',
        lines('额度方式 开发双胜 主窗双胜 后段双胜 三币期双胜 开发中位CM 主窗中位CM 后段中位CM',[describe(n)for n in rules.actions]),
        '同种预算各有十个信号版本。双胜表示两档共同收盘 Calmar 均超过各自的训练配平对照。分母只含匹配通过的版本。同组高度相关，不能视为十次独立验证。[分组详情](06b-groups/groups.csv)']
    sel=md.index('## 六　执行压力与反证')+1
    md[sel:sel]=[
        '内部审批会主动加一层上行价格缓冲。初次汇总将内部警戒值放在提交压力列。为排除口径差异，所有锁定代表都额外重放，仅在审批后按原 1.3 倍压力公式复核。订单、净值、仓位和费用保持一致，比较使用复核值。初始压力和复核结果同时保存。开发期无警戒对照的筛选不追溯变更。',
        lines('代表 正常内部上界 正常可比上界 延迟可比上界 原警戒日并集 统一超限日并集',
           [[q,pair(lambda c:evidence[q,c,'normal']['internal'],pct),pair(lambda c:evidence[q,c,'normal']['comparable'],pct),pair(lambda c:evidence[q,c,'single']['comparable'],pct),
             pair(lambda c:rawpressure[q,c,'raw']['hits'],count0),pair(lambda c:stress[q,c,'raw']['hits'],count0)]for q in dev]),
        '[压力来源及获批增量](07b-comparable/components.csv) · [逐事件库存](07b-comparable/events.csv)。110 项常规筛查表中的压力列仅代表含缓冲警戒，不能推断未逐分钟复核版本的安全性。']
    capture=md.index('## 七　证据、适用范围与复现')
    md[capture:capture]=[
        '### 附加诊断',
        'R008 是原始全窗 Calmar 最强的搜索项，R060 的双档较小回撤降幅最大，R081 的双档较小年化增加点数最高。以下仅用于事后解释，未用于选取原型。',
        lines('原倍率 正常情况超限日 迟一期超限日 正常压力峰值 延迟压力峰值',[[q,*[pair(lambda c:evidence[q,c,model][fld],fmt)for fld,fmt in [('hits',count0),('comparable',pct)]for model in ['normal','single']]]for q in ['R008','R060','R081']]),
        '[附加归因数据](03b-explain/diagnostics.csv)。该表中的压力峰值为内部口径，跨策略比较按统一压力复核。']
    assert (original,small,best)==('R010','D06','R010')
    assert after['pass0'] and not any(goals.values())
    md[2:2]=[
       '**优先保留 D06 作研究对照，不建议改正式版。** R010 的主项是 5 日与 20 日标准化趋势效率的差，快速转强时申请反弹额度，冲高回落时降低风险。D06 去掉单独计算的上下行能量差，原四币资格、市场广度、相对强弱、盈利缓降和压力审批仍在。只有 D06 通过删减保留测试，最低保留率 99.83%。它的原倍率年化 423.66%／380.52%，回撤 22.12%／22.39%，换手 40.97／40.71 倍。两项均低于目标增益。',
       '关键反证来自有效期和成交。后 487 期，D06 在原倍率下的组合终值比正式版低 6.36%／6.43%，等风险低 4.62%／4.96%。冻结回原来的前 109 期，D06 终值也低 2.12%／4.18%。R008 的原倍率分数更高，但在正常与延迟两项压力检查的并集均有 3 天越线。三个训练代表在统一压力口径的六情景中未越线，不能据此宣布未来安全。',
       'R010 和 D06 均保持加密系数 1，风险配平缩小了正式版的加密申请至 0.97。两者原倍率全窗均有改善，但等风险下 R010 主成本回撤略大于配对对照，D06 则仍较浅。100 个搜索项和 10 个精简项在后 487 期都没有实现两档 Calmar 同时提高。累计八块 PBO 24.29%，超过 20% 门槛。']
    report='\n\n'.join(md)+'\n'
    state=dict(goal='新100轮按等风险双成本Calmar，再独立精简10轮。年化翻倍，回撤降5%。',window=clock,results=conclusions,
           locked=dev,comparison=title,search=100,prune=10,thresholds=goals,qualified=[],riskMatched=matchCount,
           pending=['核对不同时段的仓位与现金流贡献','在相同资格和审批环境中继续验证成分币风险效率与退出能力'],
           checks=hashes,code={f.name:digest(f)for f in sorted(source.glob('z8_jms117_*.py'))},
           caveat='全部历史已经观察，真实合约与独立危机样本不足。旧搜索计数不齐。',orders=False,promoted=False)
    save(root,'state.json',state)
    atomic_write(root/'report.md',report.encode())
    links=re.findall(r'\]\(([^)]*)\)',report)
    assert all((root/name).is_file()for name in links),[q for q in links if not(root/q).is_file()]
    for full in [False,True]:
        f=root/('JMS117-123-full.zip'if full else 'JMS117-123-summary.zip')
        with ZipFile(f,'w',ZIP_DEFLATED,compresslevel=1,allowZip64=True)as out:
            for p in sorted(root.rglob('*')):
                if not p.is_file()or p.suffix not in ('.md','.json','.npz','.csv'):continue
                if not full and (p.suffix=='.npz'or p.stat().st_size>1800000 and p.relative_to(root).as_posix()not in links or (p.parent==P and p.stem.startswith(('main-R','stress-R')))):continue
                out.write(p,p.relative_to(R.parents[3]),compress_type=ZIP_STORED if p.suffix=='.npz'else ZIP_DEFLATED)
            for p in sorted(source.glob('z8_jms117_*.py')):out.write(p,'tools/soxs_template/'+p.name)
        with ZipFile(f)as inp:
            prefix=root.relative_to(R.parents[3]).as_posix()+'/'
            assert inp.testzip()is None and inp.read(prefix+'report.md')==report.encode()
            assert all(prefix+name in inp.namelist()for name in links)
            print('checked',f.name,len(inp.namelist()),f.stat().st_size,digest(f),flush=True)
    print(title,flush=True)
if __name__=='__main__':run()