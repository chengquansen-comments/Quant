"""JY13–15. Locked conditional three-sleeve replay, never a trade interface."""
from .z8_jy_stress import init,loadp,old,quote,funds,spans,rb,d,P as parent,verified,freeze,finish,store,digest,data,read_json,registration,R,rowsave,cat,size,cost,j1,study,SimpleNamespace,product
from . import z8_jx109_entry as j,z8_wxc10_run as wood
from .z1_risk_budget_study import fund
from .z6_k84_r3 import verify
import numpy as np,inspect,json,time
from pathlib import Path
from functools import lru_cache
def root(n):return R/('z8-jy13-'+n+'_20261227')
F=root('integrate');T=root('execution');N=root('counter');A=root('audit');E=root('review')
sv=R/'z8-sv07-11_20261227';focus=sv/'focus';combo=sv/'combo'
svid='Z8.SV12-earthMetal-J01@0.1.0'
thirds={'J01':j.original,'X57':j.j57,'X93':j.j93,'X109':j.flow}
def tag(t,c,v):
    if t=='X109'and c and v:return 'JY13'
    return ('J01'if t=='J01'and not c and not v else '+'.join([n for n in [t if t!='J01'else '', 'C'if c else '', 'V'if v else '']if n]))
grid={tag(t,x,v):(t,x,v,0)for t,x,v in product(thirds,[0,1],[0,1])}
grid.update(JY14=('X109',1,1,1),JY15=('X109',1,1,2),JY15R=('X93',1,1,2))
primary=['JY13','JY14','JY15','JY15R','X93+C+V']
solo=['J01','C','V','X57','X93','X109']
keys=solo+[k for k in grid if k not in solo]
versions={k:'Z8.'+k+'@0.1.0'for k in keys}
versions.update(J01=j1,C=wood.variants['catch'],V=svid,X57=j.j57,X93=j.j93,X109=j.combo)
cases=['delay','single','half3','block3','stuck','half','lagV','sellHalf']
testkeys=['J01','X93','X109',*primary]
def proto():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    src=[combo,focus,j.out,j.src53.out,j.joint.out,wood.P,j.first96.out]
    return dict(strategy_id='Z8.JY13-15',strategy_version='0.1.0',variants=versions,baseline=j1,controls=solo,capital=size,costs=d.du.u.COST,windows=['2021-10-06','2025-09-05','2026-12-10'],
      data_visibility=dict(parent=verified(parent),source={s.relative_to(R).as_posix():verify(s) for s in src},script=digest(Path(__file__)),code={Path(q.__file__).name:digest(Path(q.__file__))for q in [j,j.src53,j.first96,j.joint,j.limits,j.localguard,j.part,j.src53.family,wood,wood.rules,d.du,d.simulator30]},v7=digest(Path('research/z8-sv07-20261227/joint.py'))),
      parameters=dict(grid=grid,events=old.blocks,focus=primary,cases=cases,testkeys=testkeys,
      intent='三仓共同承担五行职责。木为核心由零重启后未成交买单的WXC15，水为JX57/93/109释放与回收，火为第三仓盈利趋势留存与扩张，土金为SV12克制过度REFILL和加强已有天气防守。先复现原路径，再检验三仓联合及争用本金时的约束，防止重复占用。C、V开关与原195、57、93、109四层全交叉。JY13=109+C+V，JY14在13上加冲突让位，JY15再加V7新增需求，15R用93替代109。前次WXC15主压仅25/26次实际让价，JX57原机制稀疏，不调阈值，不追溯选股。',
      rules='JY14在加密有新增需求或旧缺口经净买入确认时，第三仓原195和已持盈利漂移不动，仅不放行其上额外火的主动新增。JY15把V7本次分腿目标增加且同向库存不足的交集也列为让位需求，先退被动预留，保留原2.5点缓冲，多个回收约束取最大，不重复减仓。回到无冲突后每步仍受原2.5点限制。V7需求不新增主动卖出。保留原信用、持仓、未平和资金优先权。',
      audit='双成本较低共同日Calmar，主版对J01及单项，分前后982/318期，收益回撤频次及五行贡献、同预留现金、匹配平均名义、126/252首尾非重叠、年度和13段1/3撤销、PBO6/8和DSR。滚动时序，延迟原双移与单移区分，SV12另做独立市场状态滞后。近邻报价25/75与重启3/10期，第三仓入场0.25/1倍，保留反证。历史选择偏差与独立前瞻分列。'),
      execution='J01实际可见纽约共同收盘、加密UTC20日线。北京时间08时首挂345分钟仅估成交，SV12按原冻结调资重建收益及有符号目标，锁定原上游份额保护和时点，第三仓原195次开代理。7.5万固定执行归位、库存连续和净值指数复合，10/30基点、资金费与原参与率。只读模拟。',
      scoring='相对正式及强单项，主压收益和Calmar提高、回撤不扩，重大增量要求年化增20点或回撤降5点且另一项不恶化，保留原z2全门槛，不自动晋升。')
@lru_cache(None)
def semi(c,mode):
    # Same archived protection and transfers as research/z8-sv07.../joint.prepare, no writes upstream.
    ds=d.du.dates
    mapping={(q['day'],q['clock']=='open'):float(q['target'])for q in data(combo,'clock')if q['cost']==c}
    i=next(t['i']for t in read_json(focus/'index.json')if t['cost']==c and t['key']==svid.replace('-J01','') and t['case']==mode)
    with np.load(focus/'paths.npz')as z:
        x=z[str(i)+'_x'][-1301:];e=z[str(i)+'_exposure'][-1301:]
        assert z['dates'][-1301:].tolist()==ds
    opg=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
    units=1.;cash=0.;nav=[];pos=[]
    for i,day in enumerate(ds):
        for op in (True,False):
            price=x[i,int(op)];g=opg[i] if op else x[i,2]
            if (day,op)in mapping:
                inv,cash,_,_=fund(units*price,cash,mapping[day,op],g,d.du.u.COST[c]);units=inv/price
        equity=units*price+cash;nav.append(equity);pos.append(e[i]*units*price/equity)
    with np.load(combo/'paths.npz')as z:
        w=z[c+'raw'];share=z[c+'share'];g=z[c+'ratio']
    w[:,4:]=np.array(pos)*share[:,None]*1.05*g
    return w,np.diff(nav)/nav[:-1]*share[:-1]*1.05
originals={}
def boot():
    j.boot(j.prepare())
    for c in cost:
        originals[c]=tuple(v.copy()for v in [d.du.control[c]['dyn25'],d.du.clock[c][1],d.du.turn7[c]])
        with np.load(combo/'paths.npz')as z:
            np.testing.assert_allclose(originals[c][0],z[c+'raw'],atol=1e-10)
            np.testing.assert_allclose(originals[c][1],z[c+'net'],atol=1e-10)
fields='reserve prior budget goal actual_usd returning bank profit extra cratio vratio resize fee third turn confirmed room gap growth rotation filled short paused sold refund pushed refused freed'.split()
def play(c,key,s='normal',chg=50,age=5,level=.5,off=(),remove='all',scale=1.,switch=None):
    third,coin,sector,rule=grid[key]
    du=d.du;late=s in ('delay','single');case='delay'if late else s if s in ('stuck','half','thin','cross5')else 'normal'
    orig,r0,turn=originals[c];w,u=semi(c,'lag' if s=='lagV' else 'normal') if sector else (orig,r0)
    on=np.ones(1301,bool)
    for l,h in off:on[l:h]=False
    if switch is not None:on=np.array(switch,bool)
    w=w.copy();u=u.copy()
    if remove in ('all','V'):
        w[~on]=orig[~on];u[~on[:-1]]=r0[~on[:-1]]
    delta=abs(np.diff(w[:,4:],axis=0)).sum(1)-abs(np.diff(orig[:,4:],axis=0)).sum(1)
    du.turn7[c]=turn+np.r_[0.,delta[:-1]]
    du.control[c]['dyn25']=w;du.clock[c]=(w,u)
    raw,px,info=wood.input0(c);flags=np.zeros((1301,3));trig=np.zeros_like(flags)
    signal=dict(gap=0.,fresh=0.,conflict=0.,v=0.,vfire=0.)
    meta=np.zeros((1300,5))
    class Policy(j.first96.Rule):
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            a=super().decide(i,old,cap,ceiling,bank,pnl,need,gross,profits)
            q=self.info
            if not rule or not on[i]:return a
            v=signal['v']if rule==2 else 0.
            credit=q['growth']+q['rotation']+q['filled']
            idx=j.names.index(q['winner'])if q['winner']in j.names else -1
            if idx>=0 and credit+v>1.e-10:
                cut=min(q.get('pushed',0.),max(0.,a[idx]-old[idx]))
                if cut>0:
                    a[idx]-=cut;self.press-=cut;q['pushed']-=cut;meta[i,2]=cut
            if v>1.e-10:
                meta[i,3]=max(0.,min(cap-max(sum(old),sum(a))-.025,v-q['refund']))
                q['returning']=1;q['refund']=max(q['refund'],v)
            return a
    anchor={'X109':j.flow}.get(third,thirds[third])
    g=j.localguard.bind
    if third=='X109':
        g=j.limits.patch('entry',level,late,s in ('half3','block3'))
        if s=='block3':g=d.locally(g,execution_case='blocked')
        if remove in ('all','T')and not on.all():g=d.locally(g,volatility=np.where(on[:len(j.inputs().sd),None],j.inputs().sd,100.))
    elif s in ('half3','block3'):g=d.locally(j.part.bind,execution_case='blocked'if s=='block3'else 'half')
    def instrument(f):
        def wrap(*args,**kw):
            call,trace=j.src53.instrument(f)(*args,**kw);last=None
            def step(i,eq,carry,prev,common):
                nonlocal last
                t=max(0,i-int(late))
                a=common[4:].copy();b=carry[4:]/prev
                before=last if last is not None else a
                gap=abs(a)-np.where(a*b>0,np.minimum(abs(a),abs(b)),0.)
                inc=abs(a)-np.where(a*before>0,np.minimum(abs(a),abs(before)),0.)
                signal['v']=min(1.,float(np.minimum(gap,inc).sum()))
                meta[i,0]=signal['v'];last=a
                result=call(i,eq,carry,prev,common);row=step.last=call.last
                meta[i,1]=row['growth']+row['rotation']+row['filled']
                if coin and (remove not in ('all','C')or on[t]):
                    for m,v in enumerate(common[1:4]):
                        start=info[t,m,0]
                        if start>0 and 0<t-start<=age and v>1.e-10 and px[t,m]>px[start,m] and max(0,carry[m+1]/(eq-result[0]))<=1.e-9:flags[i,m]=chg
                return result
            return step,trace
        return wrap
    def improve(i,m,limit,opening,tick):
        h=flags[i,m-1]
        if not h:return limit
        nearest=int(np.ceil(opening/tick-1.e-9))-1
        n=max(0,int((nearest-round(limit/tick))*h//100))
        if n:trig[i,m-1]=1.
        return (round(limit/tick)+n)*tick if n else limit
    fn=d.locally(wood.custom(size,True),improve=improve,record_end=lambda *args:None)
    ax=j.src53.m.engine
    if s=='single':ax=j.diag.clone(ax,{'delayed=late,':'delayed=False,'})
    axis=SimpleNamespace(**(vars(j.src53.m)|dict(engine=ax)))
    proxy=d.locally(j.src53.family.engine,m=axis)
    fam=SimpleNamespace(engine=proxy)
    runner=d.locally(j.src53.bind,Recipe=Policy,localguard=SimpleNamespace(bind=g),instrument=instrument,family=fam,fix=SimpleNamespace(simulator=lambda *args:fn))
    sch=None
    if remove in ('all','T')and not on.all() and third!='J01':
        sch={i:anchor if on[i]else j.original for i in range(1301)if not i or on[i]!=on[i-1]}
    y=runner(c,anchor,case,schedule=sch)
    x=quote.observe(y,c);r=y.trace
    tr=np.array([[t.get(f,0.)for f in fields]for t in r])
    assert np.min(tr[:,0]-tr[:,1])>=-1.e-9 and all(t['goal']<=t['ceiling_trade']+1.e-9 for t in r)
    np.testing.assert_allclose((tr[:,6]+tr[:,7])*size,np.r_[0.,np.cumsum(tr[:-1,13])],atol=1.e-5)
    return {n:x[n]for n in ['nav','cal','book','order','flow','inv']}|dict(peak=quote.flowdetail(y)[1],trace=tr,actions=meta,trigger=trig[:-1],asset=np.array([t['winner']for t in r],dtype='U20'))
def reference(c,k):
    if k=='J01':return loadp(c,'J01')
    if k=='C':return dict(np.load(wood.P/f'{c}-normal-catch.npz'))
    if k=='V':
        i=next(t['i']for t in read_json(combo/'index.json')if t['key']==svid and t['case']=='fixed'and t['cost']==c)
        with np.load(combo/'paths.npz')as f:return {n:f[str(i)+'_'+n]for n in ['nav','cal']}
    if k=='X109':
        with np.load(j.out/'paths.npz')as f:return dict(nav=f[c][f['keys'].tolist().index(j.combo)])
    p=j.joint.out if k=='X93'else j.src53.out
    i=next(i for i,t in enumerate(data(p,'metrics'))if t['key']==thirds[k]and t['cost']==c and t['scenario']=='normal')
    with np.load(p/'paths.npz')as f:return {n:f[n][i]for n in ['nav','cal','book']}
def run():
    F.mkdir(exist_ok=True);freeze(F,proto());print('sealed',flush=True);boot();index=[]
    for k,c in product(keys,cost):
        x=play(c,k);err=''
        if k in solo:
            b=reference(c,k);err=np.max(abs(b['nav']/x['nav']-1))
            for n in ['nav','cal']:
                if n in b:np.testing.assert_allclose(b[n],x[n],rtol=1.e-9,atol=1.e-6)
        name=c+'-'+k+'.npz';store(F/name,**x);index.append(dict(cost=c,key=k,name=name,sha=digest(F/name),error=err))
        print(c,k,err,round(x['nav'][-1]/size,3),flush=True)
    rowsave(F,'index.csv',index);finish(F,dict(paths=len(index),orders=False,forward=0));print(verified(F))
if __name__=='__main__':run()
