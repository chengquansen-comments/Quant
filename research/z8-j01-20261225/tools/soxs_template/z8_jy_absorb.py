"""JY23-27. Capital returned by the third sleeve and absorption by each core."""
from .z8_jy_transfer_check import *
from . import z8_jy_bridge_r3 as bridge,z8_jy_filltiming_r1 as fill
from functools import lru_cache
def jy(n):return R/('z8-jy23-'+n+'_20261227')
G=jy('structure');N=jy('native');H=jy('stress');U=jy('audit');E=jy('review')
parents=names17[1:]
modes23=['all','cash','crypto','semi','stage','wait','buffer','phase','energy']
near23=['stageLo','stageHi','energyFast','energySlow']
modesAll=modes23+near23
def config23():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(D22/'protocol.json')
    p.update(strategy_id='Z8.JY23-27',strategy_version='0.1.0',variants={k+'-'+s:'Z8.JY'+str(23 if s=='all'else 24 if s in ['cash','crypto','semi']else 25 if s.startswith('stage')or s=='wait'else 26 if s=='buffer'else 27)+'-'+k+'-'+s+'@0.1.0'for k,s in product(parents,modesAll)},
       controls=[j1,*parents],data_visibility=dict(parents={p.name:verified(p)for p in [P17,B17,A17,D20,D22,E17,study,R16]},script=digest(Path(__file__)),deps={Path(v.__file__).name:digest(Path(v.__file__))for v in [j.localguard,j.part,j.src53,j.limits,bridge,wat,d.du,native0]}))
    p['parameters']=dict(family=modesAll,events=old.blocks,
       why='验证水生木的条件。释放只影响额外闲置预留，基础目标、主动回收、旧仓与2.5点缓冲不变。以同一时间的三仓组合净对数和逐期固定规模现金做四组配对，两种加入顺序平均。单侧释放不把另一侧的资本转送给接收方。不以当期收益设开关。',
       support='主成本无HYPE、含HYPE前224期、最后94期，JY16有276/48/46个可退日，94/13/6段。JY16D为290/50/47日，90/12/5段。阶段天数不当独立样本。无新择优阈值，稀疏新增按原有2.5与5点阶梯。',
       capital='令p为原规则从被动预留实际释放的占比。各仓可获本金为原当日资本份额乘各自许可回流，剩余仍冻结为现金。两份比例之和为一。按实际分配重算预留、仓内倍数、调拨费、持仓、未成交、日历净值和复利。优先约束目标上限与旧仓，JY24单仓为归因消融。每条路径的p随实际库存变化。即时与现金先逐日对上历史。',
       spec='all即时，cash不退，crypto或semi只归还该仓应得份额。stage为连续可退首期最多2.5点、以后每期5点，wait再等一收盘。buffer在双核合成21/63收缩时留现，phase对各核心各自收缩时留现。energy按各自原J01影子已结算21期净损益正额之和除以绝对损益之和乘当日可退额，上限为原归还许可。三种条件版每次首步2.5点、再次5点，许可下降时立即收回超额，无可退即重置。邻域首步1.25/3.75点，势能5/63期，势能预热不足或分母为零取一半。小时不择时。',
       check='全窗、两段和最新94期；全现金仅指额外未承诺预留。原生按94期独立历史口径复算，单移延迟与原生不混用。延迟、无布油重排、半量、阻塞、同预留现金和等敞口核查。主指标双成本较低Calmar，净改善须相对各自即时和J01，深回撤不恶化，不得靠后验94期挑规则。原13段与年度、首尾126/252、PBO6/8、DSR、滚动复选，均为已见历史，无独立前瞻。')
    p['execution']='纽约共同收盘，已完成UTC20日线，08时首挂。仅用既有分钟估成交。固定75000 U三仓连续复合，10/30基点双成本和实际模拟资金费，日线共1300期。V7净损益与第三仓次开代理，原生另算。'
    p['scoring']=p['parameters']['check']
    return p
@lru_cache(None)
def power(c,h):
    v=money(real(c,'J01'))[:,:2]
    def cum(x):return np.vstack((np.zeros(2),x.cumsum(0)))
    a=cum(v.clip(min=0));b=cum(abs(v));a=a[h:]-a[:-h];b=b[h:]-b[:-h]
    return np.vstack((np.full((h,2),.5),np.divide(a,b,out=np.full_like(a,.5),where=b>1.e-9)))
@lru_cache(None)
def clock23():return dict(np.load(study/'clock.npz'))
def grantfn(c,s,records,offset,route):
    m=clock23();prior=np.zeros(2);repeat=np.zeros(2);active=0
    def grant(i,late,par,r,cap,common,eq,carry):
        nonlocal prior,repeat,active
        t=max(0,i-int(late));day=offset+t;choice=route[i]if route is not None else s
        share=np.asarray(par['shares'][t],float)
        assert abs(sum(share)-1)<1.e-8 and min(share)>0
        p=max(0.,cap-r)
        if p<1.e-12:p=0.
        active=active+1 if p else 0
        goal=np.ones(2)*p
        if choice=='cash':goal[:]=0.
        if choice=='crypto':goal[1]=0.
        if choice=='semi':goal[0]=0.
        if choice=='wait' and active<2:goal[:]=0.
        if choice=='buffer'and m['mix21'][day]==3:goal[:]=0.
        if choice=='phase':goal*=np.array([m[k+'21'][day]!=3 for k in ['crypto','semi']])
        if choice.startswith('energy'):goal*=power(c,{'energyFast':5,'energySlow':63}.get(choice,21))[day]
        if choice not in ['all','cash','crypto','semi']:
            inc={'stageLo':.0125,'stageHi':.0375}.get(choice,.025)
            goal=np.minimum(goal,prior+np.where(repeat>0,.05,inc))
        repeat=np.where(goal>0,repeat+1,0);prior=goal.copy()
        released=goal*share
        actual=r+p-released.sum()
        if goal.min()==p:actual=r
        k=(1.-(r+p)+goal)/(1.-actual)
        if goal[0]==goal[1]:k[:]=1.
        assert min(released)>=0 and released.sum()<=p+1.e-9 and actual>=r-1e-10
        assert max((1-actual)*k)<=1-r+1e-10
        np.testing.assert_allclose((1-actual)*k@share,1-actual,atol=1e-10)
        records[i]=np.r_[share,p,released,actual-r,r,actual,k,abs(common[:4]).sum(),abs(common[4:]).sum(),abs(carry[:4]).sum()/eq,abs(carry[4:]).sum()/eq]
        return actual,k
    return grant
def wrapper(c,s,offset,route=None):
    rec=np.zeros((1300-offset,14));grant=grantfn(c,s,rec,offset,route)
    edits={'        reserve+=passive':"""        reserve+=passive
        original_common=common.copy()
        approved=reserve
        reserve,portion=grant(i,late,par,reserve,cap,common,eq,carry)
        passive+=reserve-approved
        common[:4]*=portion[0];common[4:]*=portion[1]""",
       '        vdebit=reserve if fv==1. else':"""        fc*=portion[0];fv*=portion[1]
        before=original_common
        vdebit=reserve if fv==1. else"""}
    def patch(fn,extra):
        out=j.diag.clone(fn,edits|extra)
        return d.locally(out,grant=grant)
    # JX109 entry guard is composed before the private replay function is compiled.
    js=source().replace('g=j.localguard.bind','g=guard23').replace('j.limits.patch(\'entry\',level,late,s in (\'half3\',\'block3\'))','entry23(level,late)').replace("g=d.locally(j.part.bind,execution_case=","g=d.locally(part23,execution_case=")
    guard=patch(j.localguard.bind,{})
    part=patch(j.part.bind,{})
    def entry(level,late):
        return d.locally(j.limits.patch.__wrapped__,diag=SimpleNamespace(clone=patch))('entry',level,late,False)
    return js,dict(guard23=guard,part23=part,entry23=entry),rec
def replay23(c,k,s,case='normal',route=None):
    js,add,rec=wrapper(c,s,0,route)
    if case=='trulyNoBNO':
        js=js.replace('    class Policy(j.first96.Rule):',"""    class Policy(j.first96.Rule):
        def __init__(self,*args):
            super().__init__(*args)
            z=self.base.ref.s
            a=z.score.copy();a[:,3]=0.
            self.base.ref.s=SimpleNamespace(**(vars(z)|dict(score=a)))""")
    env=dict(globals(),**add);exec(compile(js,'<JY23 capital>','exec'),env)
    x=env['play'](c,candidates[k],s='normal' if case=='trulyNoBNO'else case)
    np.testing.assert_allclose(x['trace'][:,0],rec[:,7],atol=1.e-8)
    if case=='trulyNoBNO':assert 'BNO'not in x['asset']
    return dict(x,receipt=rec)
def check23(c,k,s,x,case='normal'):
    if s=='all':b=readlong(c,k,case)
    elif s=='cash'and case=='normal':b=readlong(c,k,'noRefund')
    else:return
    for n in ['nav','cal','book']:np.testing.assert_allclose(x[n],b[n],rtol=1e-9,atol=1.e-6)
def load23(c,k,s):return named(G,f'{c}-{k}-{s}.npz')
def run():
    G.mkdir(exist_ok=True);freeze(G,config23());print('sealed',flush=True);boot()
    rows=[]
    for s,k,c in product(modesAll,parents,cost):
        x=replay23(c,k,s);check23(c,k,s,x)
        name=f'{c}-{k}-{s}.npz';store(G/name,**x)
        rows.append(dict(cost=c,key=k,mode=s,file=name))
        print(c,k,s,flush=True)
    rowsave(G,'index.csv',rows);finish(G,dict(paths=len(rows),orders=False,forward=0));print(verified(G))
if __name__=='__main__':run()
