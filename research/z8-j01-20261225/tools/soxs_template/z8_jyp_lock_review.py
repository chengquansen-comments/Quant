"""JYP05–08. Cross-checked promotion gates, daily evidence and interactive charts."""
from .z8_jyp_lock_event import *
from . import z8_jyp_watch as readonly
from .z8_jyp_lock_audit_r1 import A
import json
shown=controls+cohort
def query(n,p=A,**q):return rows34(n,folder=p,**q)
def at(n,p=A,**q):return take(n,folder=p,**q)
def met(k,c,ph='all',s='normal'):return at('metrics',key=k,cost=c,case=s,phase=ph)
def risk5(k,c,mode,ph='all',s='normal'):return at('risk',key=k,cost=c,case=s,phase=ph,clock=mode,test='extreme')
def pair5(fn):return '／'.join(str(fn(c))for c in cost)
def fmt(k,n,ph='all',s='normal'):
    return pair5(lambda c:(str if n in ['time15','n15','n20','auth']else fmt34)(met(k,c,ph,s)[n]))
def verify5():
    for f,h in read_json(M/'protocol.json')['parameters']['current']['inputs'].items():assert digest(L/f)==h
    for k in ['JYP01','JYP02','JYP04']:
        u=np.load(sourcep/f'{k}.npz');assert abs(u['atOrder'][1143,21:28].sum()-float(met(k,'stress',s='stuck')['authPeak']))<1e-9 or k=='JYP01'
    for k in lead:
        for c in cost:
            x=read5(c,k);s=read5(c,k,'stuck')
            for i,l in enumerate(s['limits']):
                assert i==int(l[0])
            for rec in query('index',B,key=k,cost=c):
                n=int(rec['start'])+1;f=np.load(B/rec['file'])
                np.testing.assert_allclose(f['nav'][:n],x['nav'][:n],rtol=1.e-9)
            for rec in query('events',T,key=k,cost=c):
                n=int(rec['i'])+1;f=np.load(T/rec['file'])
                np.testing.assert_allclose(f['nav'][:n],s['nav'][:n],rtol=1.e-9)
def gate5():
    gates=[];drop=[];p=float(at('pbo',blocks=8,family='all')['pbo'])
    def cm(k,r,s='normal'):
        return all(float(met(k,c,s=s)['calmar'])>float(met(r,c,s=s)['calmar'])for c in cost)
    for k in lead:
        for r in ['J01','JYP01','JY33L',mapping[k]]:
            windows={};dsr={};events={};omissions={};match=True;wf=True;orig=True;survive=True
            for c in cost:
                z=met(k,c);ref=met(r,c);head=dict(key=k,cost=c,ref=r)
                gain=float(z['cagr'])-float(ref['cagr']);red=float(ref['dd'])-float(z['dd'])
                orig=orig and ((gain>=.20 and red>=0)or(gain>=0 and red>=.05))
                windows[c]={str(x['n'])+('-tail'if int(x['tail'])else '-head'):x for x in query('windows',phase='all',**head)}
                a=at('robust',**head);dsr[c]={s:float(a[s])for s in ['iid','adjusted']}
                events[c]={x['start']:float(x['log'])for x in query('events',**head)}
                omissions[c]={};y=loadp1(c,r)
                for t in query('index',B,key=k,cost=c):
                    with np.load(B/t['file']) as x:
                        result=funds.core.stats(x,y,0,1300)
                    change=result['calmar']-float(ref['calmar'])
                    omissions[c][t['start']]=result['relative']>0 and change>0
                    drop.append(dict(**head,start=t['start'],end=t['end'],best=int(t['start']==a['best']),relative=result['relative'],calmarDelta=change))
                e=at('equal',M,phase='all',**head)
                match=match and int(e['ok'])==1 and float(e['calmarDelta'])>0 and float(e['relative'])>0
                for name in [k,'choice']:
                    row=at('forward',target=name,cost=c,ref=r)
                    wf=wf and float(row['calmar'])>float(row['base'])
                for s in ['normal',*tests]:
                    survive=survive and int(met(k,c,s=s)['auth'])==0 and int(risk5(k,c,'close',s=s)['hits'])==0
            adj=[cm(k+suffix,r)for suffix in ['-H10','-H14','-B85','-B95']]
            delay=cm(k,r,'single')and all(float(met(k,c,s='single')['multiple'])>float(met(r,c,s='single')['multiple']) for c in cost)
            verdict=robust34.decide(windows,dsr,p,adj,match,delay,cm(k,r),complete=True,independent_events=events,omissions=omissions,walk_forward=wf,forward=None,original_limits=orig)
            gates.append(dict(key=k,ref=r,status=verdict['status'],**verdict['gates'],neighborsPct=sum(adj)/4,no_close_or_approved_gap=survive,local_family=86,cross_family_complete=False,orders=False,eligible=False))
    return gates,drop
def table5(drop):
    t=tbl34
    a=t('方案|净年化|日历最大回撤|15%次数|15%水下天数|20%次数|相对J01终值',[[k]+[fmt(k,n)for n in ['cagr','dd','n15','time15','n20','relative']] for k in shown])
    b=t('方案|入篮前较J01|入篮后较J01|全期较JYP01|全期较JY33L|原生94期较J01',[[k,fmt(k,'relative','pre'),fmt(k,'relative','post'),fmt(k,'vs01'),fmt(k,'vs33'),pair5(lambda c:fmt34(at('native',key=k,cost=c)['relative']))]for k in shown])
    def hit(k,n):return pair5(lambda c:risk5(k,c,n,s='stuck')['hits'])
    cr=t('换仓阻塞|审批后峰值|审批后缺口天数|极端收盘天数|重叠上界天数|终值较同情景J01',[[k]+([fmt(k,'authPeak',s='stuck'),fmt(k,'auth',s='stuck')]if k!='J01'else ['未归档','未归档'])+[hit(k,'close'),hit(k,'overlap'),fmt(k,'relative',s='stuck')]for k in shown])
    def g(k,n):return pair5(lambda c:fmt34(at('robust',key=k,cost=c,ref='J01')[n]))
    rg=t('方案|126首|126尾|252首|252尾|最大正段|前三正段|扣前三段后较J01',[[k]+[g(k,n)for n in '126H 126T 252H 252T top1 top3 ex3'.split()]for k in ['JYP01','JY33L','JYP02','JYP04',*lead]])
    eq=t('新版|配平较J01|配平较JYP01|配平较JY33L|配平较母版|比J01多赚U|比母版少赚U',[[k]+[pair5(lambda c:fmt34(at('equal',M,key=k,cost=c,ref=r,phase='all')['relative']))for r in ['J01','JYP01','JY33L',mapping[k]]]+[pair5(lambda c:format(float(met(k,c)['cashDelta']),',.0f')),pair5(lambda c:format(float(met(mapping[k],c)['cash'])-float(met(k,c)['cash']),',.0f'))]for k in lead])
    ages1=t('连续版|情景|对照的中心期数|终值差|无HYPE终值差|有HYPE终值差|最大回撤差|Calmar差',[[k,'正常'if s=='normal'else '阻塞',{'original':'12 对 10','10':'10 对 10','12':'12 对 12'}[age]]+[pair5(lambda c:(lambda v:fmt34(v)if fld!='calmar'else format(float(v),'.2f'))(at('pair',key=k,cost=c,case=s,age=age,phase=ph)[fld]))for ph,fld in [('all','relative'),('pre','relative'),('post','relative'),('all','dd'),('all','calmar')]]for k,s,age in product(lead,['normal','stuck'],['original','10','12'])])
    exe=t('方案|正常|阻塞|延迟|卖量半数|第三仓半量|去布油',[[k]+[fmt(k,'vsParent',s=s)for s in ['normal','stuck','single','half','half3','exOil']]for k in lead])
    ab=t('方案|撤最佳段后较J01|撤最佳段后较JYP01|撤最佳段后较JY33L|撤最佳段后较母版',[[k]+[pair5(lambda c:fmt34(next(x for x in drop if x['key']==k and x['cost']==c and x['ref']==r and x['best'])['relative']))for r in ['J01','JYP01','JY33L',mapping[k]]]for k in lead])
    return {'RETURNS':a,'STAGES':b,'PRESSURE':cr,'ROBUST':rg,'EQUAL':eq,'REVERT':ab,'AGES':ages1,'MODES':exe}

memo5="""# 换仓阻塞时的 V7 新增审批与连续仓龄复核

原来超线的日期已得到保护。JYP05 继承 JYP02，JYP06 继承 JYP04。前者回撤较浅，后者收益较高。正常终值相对各自母版均损失约 1%。同中心对照显示，原组合收益优势主要来自推迟减仓，连续平滑的独立作用更接近降低回撤。J01 继续正式检阅，JYP01 继续原观察预登记，无新晋升和交易。

## 一　从未平库存定位问题

2026-04-28，压力成本换仓阻塞。JYP02 在收盘的加密库存约占权益 54.35%，目标只剩 42.17%。申报时仍有 BTC、ETH、SOL、HYPE，未出现加密新增，第三仓也没占用。SOXS 空头和 SOXL 多头目标合计 118.24%，旧币与 V7 同时承担不利冲击。原审批压力达到 100.33%，JYP04 为 100.59%。相同日期只计一次历史反例。原来的 80% 加密新增限制在没有币种买入时无法减少这部分风险。

新增一项收盘审批。把未平加密和待买、第三仓已持和已承诺的逐腿并集、V7 新旧需求同时计入。V7 同向取大、反向相加，逐腿复核原始义务与标记估值。极端情景沿用既有冲击向量 1.3 倍、历史研究冻结的分档保证金、第三仓损失 45% 及剩余名义 15% 维持保证金和成本。以原有 90% 预留线按比例限制 V7 的新增，保留 85% 和 95% 作反证。已有加密审批及仓龄、原策略退出优先。释放约束时按可用目标先恢复最多 6.25 个百分点，随后每次 12.5 点，受留存量和原许可约束。所有动作由共同日线决策，小时数据不产生交易点。

JYP05、06 不对 V7 留存部分追加卖出。当天 V7 申请的比例分别收至约 85.63%、85.33%，暂缓约 12,740／13,054 U 名义，双版本审批后压力都为 89.99%。只撤回当天干预，分别反弹至 100.32%、100.58%。保护使全期压力成本净现金少约 1,025、1,040 U，包含后续库存、费用和交易变化。完整阻塞历史压力成本下两版各有 4 天干预，方向和日期都高度重合，样本很少。

PRESSURE

数字按主成本／压力成本。峰值是模拟审批后压力的全窗最大值，其他压力栏目统计达到权益 100% 的交易日。最不利重叠上界把第三仓原有和目标名义相加，含未获批目标，保守高估可能性较大。三个时点须区分。压力情景不可换算成真实强平概率，90% 是限制新增的预算，既有义务仍可能超出。

## 二　收益、回撤和实际保护成本

RETURNS

历史共同收益期 2021-10-06 至 2026-12-10 共 1,300 期。固定 75,000 U 执行，逐期复合收益指数按实际日期年化，固定规模现金单独统计。单边 10／30 基点，含资金费、调拨及未成交。回撤与恢复前高事件按日历，Calmar、Sharpe、Sortino 与最差 5% 期平均损失按共同收盘。长窗 V7 采用上游冻结保护和工具目标与日收益代理，第三仓按次开代理。加密 UTC20 日线完成后和纽约常规收盘取较晚者，北京 08 首挂，分钟线只模拟成交。加密阻塞指换仓时旧单未退出，半量限制每笔减仓最多完成半数。

MODES

上表为各自相对同情景母版的终值变化。单移延迟一个共同信号与报价状态，不等于每笔真实订单的延迟。JYP07 与 JYP08 是相同审批下沿用 10 期分档的 JYP01 和 JYP03。保留 JYP01 原始档案，不与实验账本混合。

STAGES

按 2025-09-05 收盘切为 982／318 期。时间切分同时包含市场环境差异，不能单独识别 HYPE 的因果影响。去布油从开账开始剔除 BNO 并重新排名。原生合约为 2026-07-29 至 12-10 独立开账 94 期模拟，与长窗重叠，未发生新的 V7 限制，不能验证该保护。

EQUAL

配平按实际平均总名义降低较高侧双核基础请求并重演，允许误差不超过 0.10 个百分点。系数仅用于归因。现金对照保持原有预留和双核成交，剥离第三仓交易损益并核对净对数恒等式。JYP05、06 的等名义终值未能在两成本上超过 JYP01 或 JY33L。更高收益与更多名义占用有关。

## 三　平滑与推迟的独立作用

JYP05 和 JYP07 采用 SV12，JYP06 和 JYP08 采用 SV31 等价三分账。连续均龄按各核心库存压力加权，折扣函数为 25% × u²(3−2u)，u 为均龄除以中心期数再减 0.5，限在 0 至 1，单期变化最多 12.5 点。分档版在达到中心后逐次减少 12.5 点，最多 25 点。两个版本在同一周期、同一审批和同一半导体模块下比较。先比较原来的 12 对 10，再同时锁定 10 或 12。

AGES

连续减分档，收益为累计终值比减一，回撤差为负表示回撤较浅，以百分点阅读。12 对 10 时连续版有收益优势，10 对 10 与 12 对 12 时全窗收益优势消失。12 对 12 连续版缓和了回撤，但在有 HYPE 段放弃了较多上涨。四个同中心组合均未把平滑作用转化为常态双成本 Calmar 提升。中心后移本身具有明显收益敏感性，不能顺势把邻域最大值选为冠军。

## 四　剩余风险和追加反证

2021-11-09 加密减仓半量时，原 SPY 留存需求卡住了整个组合的同比例收缩，新增 SOXS 不能单独裁减。JYP05 和 JYP06 的压力成本决策后压力均为 100.49%，到加密订单审批才回落至 100% 下方。阻塞场景若在不变的已定 V7 申请上再把已持与在途币名义放大 5%，两版都再次出现主压 1／2 天超线。这是时点敏感性测算，未计新增损益。

事后增加 JYP09 和 JYP10，分别从 JYP05、06 出发。若有可减少的新增压力且越过预算，允许降低整组 V7 比例，即使连带削减原计划保留的其他腿。仍须计入所有未平义务，无法只靠计划释放风险。既有义务已超线时只阻止继续恶化。追加路径不参与首轮选模。

SUPP

半量场景下 2021-11-09 的决策压力回到约 90%。两版在原生 94 期均无增量。延迟时相对首版的主压终值优势转负，单独撤去首个 265 期的额外强制缩放后，09 对 05 终值低 0.23%／0.37%，10 对 06 低 0.22%／0.32%。同平均名义对 JYP01，09 低 0.99%／1.72%，10 低 1.12%／2.75%。此处只能视为历史风险诊断，不能用一处已知极值推导未来安全性。

## 五　抗过拟合与晋升

ROBUST

126、252 期首尾非重叠窗口各自重置高水位，胜率对 J01 按 Calmar 判断。入篮后各只有 2 个、1 个完整窗口，无法单独验收。扣前三段采用相对对数差额，另逐段停用新规则重演。前三正贡献上限为 60%。两版均通过全窗 126 和 252 期的首尾门槛，均未通过集中度。

REVERT

撤回为按比较对象选择最佳组，撤销组内本次 V7 限制，其他规则与已有仓位延续。13 组均从原始开账重算。不是撤销所有上游相对 J01 的偏离。普通日的净收益改善不足以证明低频保护有效，原协议没有申请保险豁免。

原72条路径加本轮14条，局部八块 PBO 为 PBO8，六块为 PBO6。再加事后六条，八块 PBO 为 FULL92。跨分支全部搜索记录未覆盖。DSR 只针对各自净收益，不单独证明增量。第 504 期起隔离一日，每 126 期以双成本较低的 Calmar 在 05 和 06 之间选择。七折拼接 Calmar 为 WFTEST，对照 J01 为 28.25／25.17。拼接使用并行独立账本的下一段收益，不虚构跨策略换仓成交。此类历史外推不等于独立前瞻。

保留正式 J01 和原 JYP01 观察预登记。JYP05、06 为仅限制新增的风险对照，JYP09、10 为允许连带退出的事后对照。先核对分腿级减仓、跨日未退与下一次真实库存冲突，不继续在已见极值上选择阈值。汇总首版漏导出分档控制的分数，修订版对四项算分且仅两主项选模。追加对照首轮父类调用出错，修正后整账重跑，失败记录保留。"""

from .z8_jyp_lock_extra_r1 import alt,alts,exfolder,postseal
from .z8_jyp_lock_audit_r1 import panel5
def extra5():
    groups=[];returns={};totals=[]
    for c in cost:
        paths=panel5(c)
        for k,oldkey in alt.items():
            f=exfolder(k)
            for r in data(f,'index'):
                if r['cost']!=c:continue
                name=r['key'];s=r['case']
                with np.load(f/r['file'])as a:
                    ref=read5(c,oldkey+name[5:],s);v=a['nav'];cal=a['cal'];q=a['decision']
                    if s=='normal':paths[name]=v
                    if s=='native':close=turn=None
                    else:
                        pc,pv=pressure28(a,*guard.scenes[-1][1:]);close=sum(pc>=1);turn=sum(pv>=1)
                    cm0=robust34.engine.nav_stats(v,d34[-len(v):])
                    auth=limits34(a)
                    groups.append(dict(key=name,cost=c,case=s,ref=oldkey+name[5:],relative=v[-1]/ref['nav'][-1]-1,dd=max(1-cal/np.maximum.accumulate(cal)),ann=cm0['cagr']if s!='native'else '',calmar=cm0['calmar'],minScale=min(q[:,5]),forced=sum(q[:,5]<q[:,3]-1.e-9),actions=sum(q[:,5]<1-1.e-9),closeHits=close,upper=turn,cutPeak=max(q[:,2]),authPeak=max(auth),hits=sum(auth>=1.),nov9=q[24,2]if s!='native'else '',apr28=auth[1143]if s!='native'else '',pre=v[982]/ref['nav'][982]-1 if s!='native'else '',post=v[-1]/ref['nav'][-1]/(v[982]/ref['nav'][982])-1 if s!='native'else ''))
        names=list(paths);assert len(names)==92
        returns[c]=np.column_stack([np.diff(v)/v[:-1]for v in paths.values()])
    for n in [6,8]:
        p=robust34.audit.pbo(returns,n,names)
        totals.append(dict(blocks=n,versions=len(names),pbo=p['pbo'],ties=sum(r['rank_fraction']==.5 for r in p['splits'])))
    testrows=[]
    for c in cost:
        for k in alts:
            idx=names.index(k);v=np.r_[1.,np.cumprod(1+returns[c][:,idx])]
            for ref in ['J01','JYP01','JY33L',alt[k[:5]]]:
                y=read5(c,ref)['nav'];net=np.diff(np.log(v/y))
                events={str(l):sum(net[l:h])for l,h in old.blocks}
                win={}
                for width,t in product([126,252],[False,True]):
                    w=robust34.windows(d34,v,y,width,t)
                    win[str(width)+('tail'if t else 'head')]=w['wins']/w['count']
                testrows.append(dict(key=k,ref=ref,cost=c,**win,**robust34.concentration(events),**robust34.dsr(returns[c],idx,len(names))))
    rowsave(E5,'extra_robust.csv',testrows)
    rowsave(E5,'extra.csv',groups);rowsave(E5,'expanded.csv',totals)
    def get(k,s,c):return next(x for x in groups if x['case']==s and x['key']==k and x['cost']==c)
    t=tbl34('事后对照|常态年化|常态回撤|较首版终值|换仓阻塞较首版|半量决策压力峰值|半量审批后峰值',[[k]+[pair5(lambda c:fmt34(get(k,s,c)[name]))for s,name in [('normal','ann'),('normal','dd'),('normal','relative'),('stuck','relative'),('half','cutPeak'),('half','authPeak')]]for k in alt])
    return t,fmt34(totals[-1]['pbo'])

def publish5():
    bind={f.name:verified(f)for f in [sourcep,L,X,B,M,A,T,*[exfolder(k)for k in alt],*[dest('follow-'+k.lower())for k in alt]]}
    assert registration.pointer()==read_json(registration.ACTIVE)
    assert digest(readonly.plan)==read_json(L/'protocol.json')['data_visibility']['preregister']
    verify5()
    gates,drop=gate5();assert not any(x['status']=='通过'for x in gates)
    postseal(E5,'review',dict(sources=bind.copy(),orders=False,qualified=[],independent=0))
    rowsave(E5,'gates.csv',gates);rowsave(E5,'ablation.csv',drop)
    xt,pct92=extra5()
    me=[];curves={}
    for k,c in product(shown,cost):
        curves[c+k]=(read5(c,k)['nav']/size).round(10).tolist()
        for x in query('metrics',key=k,cost=c):
            ph,s=x['phase'],x['case']
            me.append(dict(**x,closeN=risk5(k,c,'close',ph,s)['hits'],overN=risk5(k,c,'overlap',ph,s)['hits']))
    rowsave(E5,'comparison.csv',me)
    finish(E5,dict(orders=False,qualified=[],forward=0));bind[E5.name]=verified(E5)
    msg=memo5.replace("SUPP",xt).replace("FULL92",pct92)
    for k,w in table5(drop).items():msg=msg.replace(k,w)
    for n in [6,8]:msg=msg.replace('PBO'+str(n),fmt34(at('pbo',blocks=n,family='all')['pbo']))
    msg=msg.replace('WFTEST',pair5(lambda c:format(float(at('forward',target='choice',cost=c,ref='J01')['calmar']),'.2f')))
    md=msg+'\n\n## 版本与复核\n\n'+'　'.join(k+' = '+n for k,n in roster.items())+'\n\n'+'　'.join(read_json(x/'protocol.json')['strategy_id']+'@0.1.0'for x in [sourcep,L,X,B,M,A,T,E5])+'\n\n保留母版和原始阈值。预登记与 J01 只读指针复核通过。完整历史重放依赖 Quant 原有冻结输入及模拟模块。'
    atomic_write(E5/'report.md',md.encode())
    atomic_write(E5/'candidates.json',canonical(dict(variants=roster|{k:pid(k)for k in alts},posthoc=alts,params=read_json(L/'protocol.json')['parameters'],previous=digest(beforep/'candidates.json'),orders=False,eligible=[])))
    atomic_write(E5/'state.json',canonical(dict(goal='给双核重叠提供保护，分离平滑与中心期数',official=j1,completed=bind,qualified=[],registered='Z8.JYP01@0.1.0',auto_promote=False,orders=False,forward=0,positive='收盘占用约束能降低新单先成交的模拟压力，V7退出与加密原审批保留。',negative='单一超线日、同中心的连续仓龄没有稳定收益优势。',open='等待独立换仓事件。分别记录申报阶段、入场阶段和持仓峰值。')))
    panel=dict(me=me,el=data(A,'roles'),rb=data(A,'robust'),nav=curves,span={ph:[l,h]for ph,l,h in spans},dates=d34,cases=dict(normal='正常',single='延迟一期',stuck='换仓阻塞',half='加密减半',half3='第三仓半量',exOil='去布油'))
    h=page34.replace('JY34–37','JYP05–08').replace('风险共用后，三仓付出了多少收益','旧仓未退时，V7 还能新增多少').replace('<option>JY31D</option><option>JY34</option>','<option>JYP01</option><option>JYP02</option><option>JYP04</option><option>JYP03</option>').replace('OPTS',''.join('<option>'+k+'</option>'for k in cohort)).replace('REPORT',render(msg)).replace('PACK',json.dumps(panel,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    sect=cat(E5);atomic_write(sect/'JYP05-08.html',h.encode())
    atomic_write(sect/'JYP05-08.binding.json',canonical(dict(html=digest(sect/'JYP05-08.html'),report=digest(E5/'report.md'),config=digest(E5/'candidates.json'),state=digest(E5/'state.json'),seals=bind)))
    print(sect)
if __name__=='__main__':publish5()

