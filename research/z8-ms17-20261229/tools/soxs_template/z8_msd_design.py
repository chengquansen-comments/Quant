"""MS17–24: frozen third sleeve diversification. No mandate to trade."""
from . import z8_msf_design as prior,z8_msf_switch as pair,z8_ms_checks as check0
from .z8_msf_design import (sys,Path,np,math,time,json,digest,verify,freeze,finish,read_json,writer,atomic_write,tab,fail,rec,ROOT,
                          S,dates,days,spans,blocks,COST,N,CUT,LAUNCH,h,ms,z,eng,j,rt,m,a,rb,book,proxy,lru_cache,pressure28)
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace as NS
import inspect
HOME=ROOT/'z8-ms17-24_20261229'
D=HOME/'01-study';P=HOME/'02-joint';U=HOME/'03-review';T=HOME/'04-audit'
CAT=ROOT.parent/'backtest_catalog'/HOME.name
prevbinding=ROOT.parent/'backtest_catalog'/prior.X.name/'MSF.binding.json'
HASH='61f0e75f743b505ec521848ec0e21cc91462aee0dbcbbe063fe5fdc6287c85e2'
# D and B use identical crypto tilt. Only the method of allocating the original face capital changes.
ref=['D','B','A','R','JLR96']
spec={
 '17a':('top',.5),'17b':('top',.25),'17c':('strength',0),
 '18a':('clock',10),'18b':('clock',5),'18c':('clock',15),
 '19a':('vote',.5),'19b':('vote',.25),'19c':('vote',.75),
 '20a':('fund',.5),'20b':('fund',.25),'20c':('fund',.75),
 '21a':('history',5),'21b':('history',3),'21c':('history',10),
 '22a':('cash',.5),'22b':('cash',0)}
candidates=[k for k in spec if k[:2]!='22']
centers=['17a','18a','19a','20a','21a']
names={k:'Z8.MS'+k+'@0.1.0'for k in spec}|{k:prior.id0[k]for k in ref}
groups=pair.schedules()
oil=read_json(prior.P/'selection.json')['oil']
extra=['single','half','stuck','half3','exOil','native']
def verify_run(folder):
    for f,v in read_json(folder/'protocol.json')['data_visibility']['code'].items():
        assert digest(Path(__file__).with_name(f))==v,f
    return verify(folder)
def lock(folder,kind,parents,notes):
    folder.mkdir(exist_ok=True,parents=True)
    dep={p.relative_to(ROOT).as_posix():verify(p)for p in parents}
    code={p.name:digest(p)for p in Path(__file__).parent.glob('z8_msd_*.py')}
    proto=dict(strategy_id='Z8.MS'+kind,strategy_version='0.1.0',variants=names,baseline=names['D'],controls=ref,
       capital=75000,costs={'main':.001,'stress':.003},windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
       data_visibility=dict(code=code,inputs=dep,prior=HASH,cut='纽约常规交易及UTC20加密收盘均完成，时钟沿用原短市。前109期用原现货代理，后1300期原逐日账本。只观察已收盘数据，分时仅估值和撮合。'),
       execution='同MS02双核、原仓龄、保护、审批和345。固定75000 U执行，组合净值复合。第三仓只取已批本金，新增跨腿合计首笔2.5点、续步5点。先减后买，未退旧仓留占，审批采用逐腿较大值之和。2021-10-06按库存差扣费衔接，原生94期单列。',
       parameters=dict(models=spec,primary=['18a','19a'],centers=centers,episodes=groups,blocks=blocks,oil=oil,priorExposure='双核信号和三币分配规则原样冻结，组合反馈独立演算。历史篮子四项不扩池，排名不按名称设例外。',
          hypotheses='多份正向需求或分时点确认可降低月初单标误选，但可能牺牲强趋势或阻碍资金回流。17只分正分前二，18两份月度额度错开，19两种已冻结排名各自分配，20一部分在首次有可用本金时复核，21月初看三次历史排名稳定性。22保留预留的半仓与全现金。不得用少赚最佳事件压低集中度作为改进。',
          decision='全组报告。优先仅比较a中心，b、c作邻域。必须双成本同时保住MS02全窗年化、共同收盘Calmar和日历最大回撤，撤E03后仍双成本提高，且E03贡献不下降才算新增分散。其余仅为贡献替代或失败。继续复核预设18a与满足门槛的最高较低Calmar中心；若无人过门槛则另选全窗较低Calmar最高中心作反证，若重复取次位。最高排名不自动入选。',
          details=notes),scoring='z2-robustness@1.0.0，原始与等平均名义、双端126/252、逐年、时序验证、6/8块PBO与DSR；分列后318期、原执行期、去油、迟一期、半量、阻塞和独立原生。E03及前三撤销联合重放。独立样本0。')
    freeze(folder,proto)
def done(p,**kwargs):
    finish(p,dict(orders=False,promotion=False,forward=0,**kwargs))
    print(p.name,verify(p),flush=True)
def scores(px,offset=0):
    x=px[:len(px)-offset]
    return x[-1,:4]/x[-106,:4]-1
def choose(v,ex=False):
    order=sorted([i for i,x in enumerate(v)if x>0 and not(ex and i==3)],key=lambda i:-v[i])
    return order
def allocation(v,weight=1.):
    w=np.zeros(4)
    if v:w[v[0]]=weight
    return w
def propose(px,key,ex=False):
    order=choose(scores(px),ex)
    win=allocation(order)
    if key=='D':return win
    if key=='B':return allocation(choose(rt.rank_history(px,14),ex))
    mode,q=spec[key]
    if mode in ('fund','clock'):return win
    if mode=='cash':return win*q
    if mode=='vote':return win*(1-q)+propose(px,'B',ex)*q
    if mode=='history':
        votes=sum(allocation(choose(scores(px,lag),ex)) for lag in (0,q,2*q))
        if not order:return win
        slot=max(order,key=lambda i:votes[i])
        return allocation([slot])
    if len(order)<2:return win
    if mode=='strength':
        val=scores(px);q=val[order[1]]/(val[order[0]]+val[order[1]])
    assert 0<=q<=.5
    return (1-q)*win+q*allocation(order[1:])
def calendar(px,ds,offset,key,ex=False,route=None):
    # Each dated instruction is causal. The funding callback only consumes the current row.
    result=[];flag=[];segment=None;second=None
    for i,d in enumerate(ds):
        if segment!=d[:7]:
            segment=d[:7];age=0
            k=key if route is None else route[i]
            mode,v=spec.get(k,('fixed',0))
            first=propose(px[:offset+i+1],k,ex)
            if second is None or mode!='clock' or last!=k:second=first
            last=k
        if mode=='clock'and age==v:second=propose(px[:offset+i+1],'D',ex)
        if mode=='fund':
            current=propose(px[:offset+i+1],'D',ex)
            result.append((first,current,v))
        else:
            w=.5*(first+second)if mode=='clock'else first
            result.append((w,w,0.))
        flag.append(age==0);age+=1
    return result,flag
def at(row,first_day,slot,cap):
    a,b,q=row
    if first_day:slot=None
    if slot is None and cap>1.e-10:slot=b
    w=a if slot is None else a*(1-q)+q*slot
    assert np.count_nonzero(w)<=2 and min(w)>=0 and w.sum()<=1.+1.e-12
    return w,slot
@lru_cache(1)
def panel():
    mat,offset=rt.panel()
    assert len(mat)-offset==1301 and list(rt.ds)==dates[CUT:]
    return mat,offset
def activity():
    assert digest(prevbinding)==HASH
    for n,h0 in read_json(prevbinding)['seals'].items():assert prior.check(prior.X/n)==h0
    prior.frozen_inputs()
    lock(D,'17-design',[prior.D,prior.P,prior.Q,ms.P,h.J,z.ten.OUT,m.j.panel.out],dict(goal='验证现有月选条件的支持度，比较两个可选正分候选的月数和排名分歧。只核原始需求，不读新策略收益。'))
    p0=np.load(proxy.OUT/'market.npz');ds=p0['ds'][j.start:-1]
    x,offset=panel()
    rows=[]
    for phase,px,off,daylist in [('proxy',p0['cl'],j.start,ds),('original',x,offset,rt.ds[:-1])]:
        for i,t in enumerate(daylist):
            if i and t[:7]==daylist[i-1][:7]:continue
            v=px[:off+i+1];r=choose(scores(v));q=choose(rt.rank_history(v,14))
            label=lambda k:rt.assets[k[0]]if k else 'CASH'
            rows.append(dict(day=t,stage=phase,n=len(r),first=label(r),second=label(r[1:]),eff=label(q),diverge=label(r)!=label(q)))
    tab(D/'support.csv',rows)
    writer.write_frozen(D/'config.json',dict(active=spec,names=names,centers=centers,approved=False))
    done(D,observations=len(rows),second=sum(bool(q['n']>=2)for q in rows),disagreements=sum(bool(q['diverge'])for q in rows))
if __name__=='__main__':
    try:activity()
    except Exception as e:fail(D,e);raise
