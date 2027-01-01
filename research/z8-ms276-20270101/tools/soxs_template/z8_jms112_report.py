"""Local Chinese evidence report. No operational authority."""
from .z8_jms112_stats_r1 import *
from .z8_jms112_alternatives import O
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
    parts=[D,I,G,P,L,E,FLOW,T,M0,A,O]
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
    stress=index(T,'stress','key cost mode')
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
    def highest(order,field):return max(order,key=lambda k:quota(k,field))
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
    def simp(k):
        t0=next(r0 for r0 in table(E,'decisions')if r0['key']==k)
        return [k,ranks[k]['label'],t0['changes'],pct(float(t0['minimum'])),'通过'if int(t0['pass0'])else '未通过',cm(low(k,'risk')),pair0(k,'cagr'),pair0(k,'dd'),pair0(k,'turn',val)]
    def aggregate(p):
        nominal=highest(p,'raw_full');risk0=highest(p,'risk_full');income=highest(p,'raw_fullpoints');draw=highest(p,'raw_fullsaved')
        return [nominal,risk0,income,draw]
    first100=aggregate(fixed);ten=aggregate(simple)
    visible=list(dict.fromkeys([*dev,*first100,*ten]))
    tags=[B,*list(dict.fromkeys([*visible,"Q051","Q031"])),'F43','I94','cash',J]
    assert len(ranks)==110 and len(table(P,'loops'))==100 and len(table(E,'loops'))==10
    pathstats=table(P,'paths')
    carry=table(P,'handover')
    fullbridge=[r for r in carry if float(r['scale'])==1.075]
    finalbridge=[r for r in carry if abs(float(r['scale'])-float(fit[r['cost'],r['key']]['scale']))<1.e-10 or abs(float(r['scale'])-float(fit[r['cost'],r['key']]['base']))<1.e-10]
    def distinct(xs):return len({(r['cost'],r['key'])for r in xs})
    def ranked(focus):
        return [[k,ranks[k]['signal'],ranks[k]['budget'],cm(quota(k,'risk_design')),cm(quota(k,'risk_full')),cm(quota(k,'risk_late')),pair0(k,'cagr'),pair0(k,'dd'),pair0(k,'turn',val),ranks[k]['daily']]for k in focus]
    results=read(A/'results.json')['results']['judgement']
    leaders='、'.join([f'{k}（{ranks[k]["signal"]}，{ranks[k]["budget"]}）'for k in [original]+dev[2:]])
    versions=[dict(key=k,id=v)for k,v in refs.items()]+[serial(k)for k in trials]
    csvout(root,'versions',versions)
    csvout(root,'scores',list(ranks.values()))
    save(root,'candidate.json',dict(chosen=dev,controls=refs,fullWindowLeaders=first100,simpleLeaders=ten,definitions=versions,removals=simple,selectedSimplification=read(E/'results.json')['results'],orders=False,promoted=False))
    progress=[dict(r,stage=stage)for stage,folder in [('search',P),('reduce',E)]for r in table(folder,'loops')]
    csvout(root,'loops',progress)
    text0='开发期锁定 '+original+'，删减复核 '+small+'，全窗等风险搜索最高为 '+first100[1]+'。'
    md=['# 加密仓领导权与风险额度｜100 轮 Calmar 搜索和 10 轮删减',
        '**'+text0+'**  '+('、'.join(k+' '+r for k,r in results.items()))+'。正式 MS185EM 保留。',
        '主窗从纽约 2021-05-03 收盘归一到 2026-12-10，共 1,409 个共同收益期。75,000 U 固定执行，组合日净收益连乘，未对复利后的大规模资金做容量承诺。以下是主成本／压力成本，单边 10／30 基点，沿用原资金费、借贷、调拨费、库存、在途和成交约束。Calmar 用共同收盘，日历最大回撤和恢复含周末。所有数据均已见，独立前瞻不计入本轮判定。',
        '## 一　目标与完整组合结果',
        '对原倍率的 MS185EM，年化收益率翻倍需要 '+pair(lambda c:2*item(B,c,'cagr'))+'，回撤相对降低 5% 要求不超过 '+pair(lambda c:.95*item(B,c,'dd'))+'。若按百分点理解，两项目标为年化达到 '+pair(lambda c:item(B,c,'cagr')+1)+' 和回撤不超过 '+pair(lambda c:item(B,c,'dd')-.05)+'。每行按双成本同时成立计数，风险配平行使用本行各自的配平基线。',
        lines('阶段 口径 轮数 Calmar双胜 年化翻倍 回撤相对降5% 两者同过 年化增100点 回撤降5点 点数同过',screen(fixed)+screen(simple)),
        '以下列原倍率成绩，含开发代表和事后回看代表。旧 JMS103 仍用原三仓组合，上轮 F43、I94 及留现直接复用，不把组合架构变化归给本轮加密信号。',
        lines('方案 净年化 日历最大回撤 年单边换手 双档Calmar 较低Calmar 终值增量',[row(k)for k in tags]),
        '上表训练选定与全窗回看分别记录。开发候选及附加日级风险对照为 '+leaders+'。在开发收益出来后，额外检查原倍率和配平倍率均无日级缺口者，不能把它追认为首选。给定版本以实际信号和独立授权参与测试，不代表生产升级。',
        '[全部110项排序与阈值](scores.csv) · [逐项版本](versions.csv) · [每轮进展](loops.csv) · [未配平与配平逐窗明细](05b-scores-r1/metrics.csv)',
        '## 二　训练期校准与风险漂移',
        '2021-05-03 至 2024-12-31 的 922 个共同收益期为开发段。每档独立以组合净日收益样本标准差匹配，只缩高波动侧，由 1.075 开始，最低 0.8，最多四次，差异超过 0.5% 的结果保留并判未匹配。后 487 期不再反选倍率。比较时看本行各自配平基准。各方案风险水平不必相同。下面列出锁定代表和事后全窗代表。',
        lines('候选 训练候选倍率 正式倍率 训练误差 后段风险偏差 对照Calmar 候选Calmar增量 后段终值差',[riskrow(k)for k in visible]),
        lines('风险配平 净年化 日历最大回撤 年单边换手 双档Calmar 较低Calmar 配对终值增量',[row(k,'risk')for k in visible]),
        lines('代表 对照阶段 终值差 候选回撤 基线回撤 Calmar增量',[periods0(k,ph)for k in dev for ph in ['design','late','pre','post','actual']]),
        lines('代表 相对原103等风险终值 103较低Calmar 同风险候选低Calmar',[[k,pair(lambda c:compare[k,c,'risk','full']['relative'],sig),
          cm(min(float(compare[k,c,'risk','full']['refCM'])for c in costs)),cm(min(float(compare[k,c,'risk','full']['calmar'])for c in costs))]for k in dev]),
        'design 是开发段，late 是锁定后段，pre 和 post 是 2025-09-05 入篮前后，actual 是原执行账本 2021-10-06 起 1,300 期。actual 仍含代理工具。只有最后 94 期有更短的原生重叠标记，不能据此替换长窗。原 103 采用独立归档和原宿主配平，结果差额包含加密之外的架构变化。',
        '[100轮配平轨迹](02b-complete/fit.csv) · [10轮配平轨迹](04-reduce/fit.csv) · [开发段排名](03-primary/ranking.csv) · [原103配对](05-verify/legacy.csv)',
        '## 三　精简有没有保住表现',
        '每次都从同一个训练原型出发。删除后重新归一剩余输入。验收要求开发段原倍率、配平倍率及两档成本全部保留原型至少 99.5% 的 Calmar，净年化至多下降 0.5 个百分点，日历回撤至多加深 0.1 个百分点。通过才按删项数及换手优先；否则仅取保留率最高的不同路径做反证。等价输入不记为新增改善。表中保留率取四种条件的最小值，后四列为全窗，年化、回撤、换手使用原倍率。',
        lines('编号 删除内容 变化期数 训练保留率 验收 全窗等风险低CM 全窗年化 日历回撤 年换手',[simp(k)for k in simple]),
        '[逐项删减](04-reduce/decisions.csv) · [输入核验](04-reduce/inputs.csv)',
        '## 四　原始申请与实际成交',
        '本次 100 个方案由十种经济假设和十种预算行为交叉构成。采用成分币自身方向、相对 BTC 的表现、上涨和下跌能量差、各轮信号计算强弱。市场许可利用当时合格成员的上涨广度、BTC 与成分币共同强度。信号只看当时已完成的日线，不能因实际成交、残仓或旧单获得策略资格。原上游申请为零的币不靠该层重开。原生 BTC 目标保留，只有明确的承接模式允许把减少的额度换成 BTC，其他模式释放后可留现。扩张额度不超过原成分仓与一倍额度中较小者，单币不超过自身原申请两倍，仍经过三仓原始审批。每期强度增加最多 1/8，减仓强度增加最多 1/4，新需求遇硬保护停止扩张。预热不足及尚未获准的成员不参与。',
        lines('方案 倍率 终值倍数 加密均值 总名义 10%次数 15%次数 20%次数 深回撤天 最长水下天 5%尾损 索提诺 上涨捕获',[weights(k,m0)for k in dev for m0 in ['raw','risk']]),
        lines('方案 加密损益差 半导体差 第三仓差 实际加密变化 同预留终值差 同名义终值差 成交率 减仓成交率 费用合计 调拨费 资金费',[portfolio(k)for k in dev]),
        '分仓损益是逐期固定规模净差加总，单位 U。调拨费与资金费保留原记账符号，成交率和费用表对应后 1,300 期，前段另存。名义匹配为事后按分仓均值缩放，等预留按当期两核心可用份额调整，均只作归因。归因中的静态缩放不能替代完整重演。',
        '[分仓、同预留与同名义](05b-scores-r1/attribution.csv) · [成交与费用](05b-scores-r1/execution.csv) · [代表逐期账本](05b-scores-r1/journal.csv) · [逐年](05b-scores-r1/years.csv)',
        '## 五　前段和交接',
        '旧对照前 109 期采用历史现货与 ETF 代理，前一轮新策略不能改变该段。主成本 2021 年 9 月的原始回撤已经超过本次目标。此次逐项先复现相同原账，2021-05-03 收盘后替换申请，重算代理份额、仓龄、成交、在途和按差交接。2021-10-06 按原启动库存独立接入，保留后段原上游份额和投票。该交接不是完全原生的十年连续信号，以下列固定早段的反证。',
        lines('代表 原倍率低CM 保持旧前段低CM 保持旧前段回撤 保持旧前段终值差',[[k,cm(low(k)),cm(min(float(no0[k,c]['calmar'])for c in costs)),pair(lambda c:no0[k,c]['dd']),pair(lambda c:no0[k,c]['relative'],sig)]for k in dev]),
        '首批搜索中，部分倍率导致 BNO 到布油合约接入日仍有库存，触发旧引擎空仓断言。修订版 proxy-flat@1.0.1 继续按旧 BNO 价格和融资核算已有仓位，平仓后才接入 BZ。没有用新旧工具的跨品种价差制造收益，没有提前释放本金。共 '+str(sum(q['source']=='sealed-parent'for q in pathstats))+' 条成本路径直接复用已完成的旧解，另 '+str(sum(q['source']=='reconstructed'for q in pathstats))+' 条重放。原倍率受交接影响的试验和成本组合为 '+str(distinct(fullbridge))+' 条，最终配平倍率涉及 '+str(distinct(finalbridge))+' 条。校准中间尝试也留存。原始中断、相同输入哈希和修订规则分别归档。',
        '[交接规则](02a-handoff/protocol.json) · [逐日旧仓](02b-complete/handover.csv) · [重放来源](02b-complete/paths.csv) · [旧前段对照](05b-scores-r1/unchanged.csv)',
        '## 六　抗过拟合及压力测试',
        '14 段按原危机和恢复分组。事件份额按净对数增量正贡献归一。窗口内重置高水位，首端和末端分别计分。以下为等风险结果，三币期仅够两个 126 期窗和一个 252 期窗，按不足四窗处理。',
        lines('代表 正段 负段 最大占比 前三占比 有效正段 126首 126尾 252首 252尾',[group(k)for k in dev]),
        lines('代表 撤主最佳 撤压最佳 撤主前三 撤压前三 撤26Q2 换回旧前段 低邻档CM差 高邻档CM差',[withdrawal(k)for k in dev]),
        '撤销是按原倍率回到指定时点使用正式申请并重算后续状态。自然季度按收益结算日。相邻档为分步申请强度的 0.8 与 1.2 倍。下表同步重抽净对数差 5,000 次，等风险全窗终值变化的 2.5% 和 97.5% 分位，概率为两档同时为正的频率。',
        lines('方案 63期下限 上限 双正 126期下限 上限 双正',[[k,*[pct(float(ci[k,'main','risk','full',w0]['both']))if tag=='both'else pair(lambda c:ci[k,c,'risk','full',w0][tag],sig) for w0 in ['63','126']for tag in ('low','high','both')]]for k in dev]),
        lines('时序重选 相对终值 Calmar差',[[kind,pair(lambda c:tests['W',c,kind]['relative'],sig),pair(lambda c:tests['W',c,kind]['excessCM'],plus)]for kind in ['expand','roll']]),
        '扩展和 504 期滚动在 21 期隔离后锁定下一批 126 期。原始倍率双档较低 Calmar，候选为事前 100 项和 MS185EM。跨折重放三仓，不清账户。后验删减未回填进早期可选集合。',
        lines('范围 阶段 路径数 去重后 六块PBO 八块PBO',[[pop,ph,pbo[pop,ph,'8']['columns'],pbo[pop,ph,'8']['unique'],*[pct(float(pbo[pop,ph,n]['pbo']))for n in ['6','8']]]for pop in ['current','risk','union']for ph in ['full','design','late','pre','post']]),
        'current 为本轮原始搜索与精简及实际邻域，risk 为训练配平后的本轮候选净收益，配平基准按各对照独立比较。union 包含原完整同窗族。沿用旧家族申报次数并保留旧路径缺口，主压收益联合去重。DSR 检查绝对收益，同一强基线带来的高值不证明新信号有独立增量。风险门槛沿用 z8-risk-review@1.1.0，独立前瞻不计分。',
        lines('代表 倍率 1.3压力峰值 超限日 对照日 1.5超限日 对照日 延迟净差 加密半量 第三仓半量 积压 去油',[scenario(k,q)for k in dev for q in ['raw','risk']]),
        '极端压力按后 1,300 期的 2,723,100 分钟统计。1.3 倍取日末、提交、持有、在途、先买后卖和同分钟冲突的最大值。1.5 倍按固定本金口径去重日期。100% 代表压力模型的资金缺口，不能视作实盘强平概率。前段只可核对代理日级义务，不能提供真实分钟流动性。整体额外延迟在代理段只延迟加密申请，比较双方用同口径。其他候选只核常规日级压力，未视作通过分钟验收。',
        '[逐项结论](06-audit/gates.csv) · [交叉验证](06-audit/pbo.csv) · [DSR](06-audit/dsr.csv) · [事件分组](05b-scores-r1/events.csv) · [时序计划](05a-controls/plans.csv) · [极端风险](05-verify/stress.csv) · [执行明细](05-verify/scenarios.csv)',
        '## 七　复核与复现',
        '本轮脚本在独立研究目录运行。保留首次输入摘要缺导入导致的中断、原交接断言和修订。未触发交接时的原始、修订版双成本逐字段核对。初次进程还遇到代理包装函数的冷启动递归，先绑定原函数后才进入新回放。官方检阅、实盘账、策略登记与订单均不变。',
        '使用归档环境 NumPy 1.26、原 Quant 数据与冻结的 MS185EM、JMS103 和上一轮 BTC 证据。约定保留旧问题记录、01-requests、02-search 和原始协议；下面命令以目录中已封存的检查点为起点。无完整上游行情、双币输入和历史代码时不能从压缩包独立重建原始数据。首次运行若需从原始环境复现，应在单独研究副本运行，保留输入包及失败凭据，不重写冻结报告。',
        '\n'.join(['~~~powershell',"$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'","$env:OPENBLAS_NUM_THREADS='1'","$env:PYTHONIOENCODING='utf-8'",
         *['python -B -X utf8 -m tools.soxs_template.z8_jms112_'+s for s in ['design','early_r1','handover','reduce_r1','verify_r1','metrics_r1','alternatives','stats_r1','report']],'~~~']),
        '按顺序先核对 [冻结假设](00-design/protocol.json)、[对称检查](01-requests-r1/proof.csv)、[申请覆盖](01-requests-r1/support.csv)、[删减选择](04-reduce/decisions.csv) 及 [全部搜索记录](loops.csv)。[候选配置](candidate.json) · [研究状态](state.json)',
        '## 附录　100 轮搜索',
        '按事前编号顺序。列出训练段等风险及全窗等风险的较低 Calmar，另列原倍率全窗收益与回撤、换手和原倍率两成本日级压力缺口之和。后者只作筛查，完整压力以代表复核为准。',
        lines('编号 信号 预算 训练低CM 全窗低CM 原倍率年化 原倍率回撤 年换手 压力计数',ranked(fixed))]
    oldspace=index(I,'space','cost n extra')
    md.insert(md.index('## 二　训练期校准与风险漂移'),'事后每 5 期都能从所有候选及原版中挑中当时最优的一条，按四腿净标记收益叠加目标差并补换手费，估计年化 '+pair(lambda c:oldspace[c,'5','True']['cagr'])+'，最大回撤 '+pair(lambda c:oldspace[c,'5','True']['dd'])+'。这项实验使用未来收益，仅估空间，不能证明实际可实现或理论最优。原额度释放、分钟成交和日历路径仍为近似。[逐期及21期对照](01-requests-r1/space.csv)')

    # Show the mechanics behind the portfolio-level gain and risk tradeoff.
    assert original=='Q059' and small=='S06'
    panel0=index(O,'delayed','key cost scene')
    md[2:2]=[
        '**没有同时达到收益和回撤目标的版本。** 主压等风险后较低 Calmar 最高为 S06 的 17.784，代价是年化与终值下降。开发期选出的 Q059 及 S06 的 2025 年起留出表现均落后。未晋升任何版本。',
        'Q059 在允许持有的成分币内，用 63 日趋势效率减去 5 日趋势效率捕捉强趋势中的回调，再结合 20 日方向、相对 BTC 的强度、上下行能量差、BTC 趋势和市场广度调整申请。市场合力为正时允许提高成分仓总额，并按各币信号在原需求基础上倾斜。保留原生 BTC 轮换，不额外给 BTC 固定份额。S06 只去掉能量差一项。Q089 改用成交量加权方向作为主要信号。三者都在原策略之后增加一个分配模块。',
        '最大权衡来自风险配平。Q059 开发期需要把组合申请倍率压到 '+pair(lambda c:fit[c,original]['scale'],cm)+'。相同风险下原加密模块的分仓损益增加，但半导体仓的风险额度及贡献也减少。下表按固定本金逐期净差加总，单位 U，复利终值另算。静态名义对照不用于晋升。',
        lines('等风险 组合终值差 加密损益差 半导体差 第三仓差 后487期终值差 20%次数 深回撤天数',
          [[k,pair0(k,'relative',sig,'risk'),
            *[pair(lambda c:item(k,c,fld,'risk')-item(B,c,fld),val)for fld in ['cashC','cashV','cashT']],pair0(k,'relative',sig,'risk','late'),pair0(k,'n20',count0,'risk'),pair0(k,'d20',count0,'risk')]for k in dev]),
        'Q059 原倍率的后 487 期相对净值为 '+pair0(original,'relative',sig,'raw','late')+'。前 109 期历史代理却有 '+pair0(original,'relative',sig,'raw','proxy')+' 的优势。将代理段冻结回原版后，全窗原倍率较低 Calmar 为 '+cm(min(float(no0[original,c]['calmar'])for c in costs))+'。此前 109 期不宜被当作额外的原生证据。开发胜者、简化代表和额外日级安全代表均未触发原倍率 BNO 交接修订。']
    note=md.index('## 七　复核与复现')
    md[note:note]=[
        '### 全窗回看之后的额外反证',
        'Q060 是搜索组原倍率较低 Calmar 最高的方案，Q031 在两档中较小的回撤降低点数最高，Q051 在原倍率、配平两种口径都保住收益和回撤者中，配平较低 Calmar 最高。三项均是已跑过的旧编号，只补充正常及迟一期的分钟核验。没有回填为训练优胜者，未完成相同的六项分钟测试。',
        lines('已见历史 原倍率净年化 原倍率回撤 等风险低CM 等风险后段终值差 正常压力缺口日 迟一期缺口日',
           [[k,pair0(k,'cagr'),pair0(k,'dd'),cm(low(k,'risk')),pair0(k,'relative',sig,'risk','late'),*[pair(lambda c:panel0[k,c,sc0]['hits'],count0)for sc0 in ['normal','single']]]for k in ['Q060','Q031','Q051']]),
        '[补充压力归因](05c-retention/delayed.csv) · [控制时钟和条件](05c-retention/protocol.json)',
        '旧仓交接统计覆盖前 100 轮，精简阶段每项独立保存交接标记。初版统计缺少代理段分组键，已从相同净值路径补算后单独封存；未改动原试验。']
    report='\n\n'.join(md)+'\n'
    save(root,'state.json',dict(goal='100轮提高双成本较低Calmar，10轮精简，年化翻倍和最大回撤相对降低5%',window=clock,
      trajectory=text0,search=100,cut=10,chosen=dev,results=results,known='已见历史，基线及旧代表直接复用，代理段原始申请单列重放',
      failed=[r for r in limits if r['verdict']!='通过'],pending=['核对已有仓、资本漂移及计费对实际压力风险的影响','强势延续在不同阶段和市场广度下的稳定性'],
      scripts={p.name:digest(p)for p in sorted(source.glob('z8_jms112_*.py'))},hashes=hashes,
      promoted=False,orders=False))
    atomic_write(root/'report.md',report.encode('utf-8'))
    links=re.findall(r'\]\(([^)]*)\)',report)
    assert all((root/n).is_file()for n in links),[n for n in links if not(root/n).is_file()]
    for full in [False,True]:
        out=root/('JMS112-116-full.zip'if full else 'JMS112-116-summary.zip')
        with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=1,allowZip64=True)as bundle:
            for file in sorted(root.rglob('*')):
                if not file.is_file()or file.suffix not in ('.md','.json','.npz','.csv'):continue
                if not full and (file.suffix=='.npz'or file.stat().st_size>2_000_000 and file.relative_to(root).as_posix()not in links or (file.parent==P and file.stem.startswith(('main-Q','stress-Q')))):continue
                bundle.write(file,file.relative_to(R.parents[3]),compress_type=ZIP_STORED if file.suffix=='.npz'else ZIP_DEFLATED)
            for file in sorted(source.glob('z8_jms112_*.py')):bundle.write(file,'tools/soxs_template/'+file.name)
        with ZipFile(out)as bundle:
            prefix=root.relative_to(R.parents[3]).as_posix()+'/'
            assert bundle.testzip()is None and bundle.read(prefix+'report.md')==report.encode()
            assert all(prefix+name in bundle.namelist()for name in links)
            print('checked',out.name,len(bundle.namelist()),out.stat().st_size,digest(out),flush=True)
    print(text0,flush=True)
if __name__=='__main__':run()