"""JY28-32. Sealed three-sleeve composition. Simulation only."""
from .z8_jy_integrated_water_r1 import *
from . import z8_jy_integrated_water_r1 as wat,z8_cw08_rebuild as cw,z8_jx140_budget as guard,z8_jy_integrated_check as prev
from .z8_jy_proof import money
from .z8_wx38_report import sel
from .z8_jy_integration_audit import obs
import time
stock=cw.first.stock
def loc28(tag):return R/('z8-jy28-'+tag+'_20261227')
P=loc28('bundle-r3');S=loc28('stress');K=loc28('check');L28=loc28('native');E=loc28('report')
sv31=R/'z8-sv31_20261227';exact=sv31/'exact';linked=sv31/'combined'
sv31id='Z8.SV31-three-J01@0.1.0'
eqs={'J01':j1,'C':wood.variants['catch'],'S12':svid,'S31':sv31id,'X93':j.j93,'X109':j.combo,'X132':guard.wood5,'X138':guard.new,'X138H':guard.near[guard.new][1],'CW': 'Z8.CW08R-neutral@1.0.0','JY16':'Z8.JY16@0.1.0','JY16D':'Z8.JY16D@0.1.0'}
# third route, quote, V7, priority refund, multiplier, inventory age, incremental guard
cfg28={
'J01':('J01',0,0,0,1,0,''),'C':('J01',1,0,0,1,0,''),'S12':('J01',0,12,0,1,0,''),'S31':('J01',0,31,0,1,0,''),
'X93':('X93',0,0,0,1,0,''),'X109':('X109',0,0,0,1,0,''),
'X132':('X109',0,0,0,1,0,'raw'),'X138':('X109',0,0,0,1,0,'85'),'X138H':('X109',0,0,0,1,0,'90'),
'CW':('J01',0,0,0,1.075,10,''),'sizeOnly':('J01',0,0,0,1.075,0,''),'ageOnly':('J01',0,0,0,1,10,''),
'JY16':('X93',1,12,2,1,0,''),'JY16D':('X109',1,12,2,1,0,''),
'JY28':('X93',1,31,2,1,0,''),'JY28D':('X109',1,31,2,1,0,''),
'JY29':('X109',1,12,2,1,0,'85'),'JY29S':('X109',1,31,2,1,0,'85'),
'JY29H':('X109',1,12,2,1,0,'90'),
'JY30':('X93',0,12,2,1.075,10,''),'JY31':('X93',1,12,2,1.075,10,''),'JY31D':('X109',1,12,2,1.075,10,''),
'JY32':('X93',1,12,2,1,10,''),'JY32D':('X109',1,12,2,1,10,''),
'size16':('X93',1,12,2,1.075,0,''),'age5':('X93',1,12,2,1.075,5,''),'age21':('X93',1,12,2,1.075,21,''),
'low':('X93',1,12,2,1.05,10,''),'high':('X93',1,12,2,1.1,10,'')}
ids28={k:eqs.get(k,'Z8.'+k+'@0.1.0') for k in cfg28}
ids28['sizeOnly']='Z8.CW08R-onlyScale@1.0.0';ids28['ageOnly']='Z8.CW08-age@1.0.0'
focus28=['JY28','JY29','JY29S','JY30','JY31','JY31D','JY32','JY32D']
def seal28():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    folders=[exact,linked,cw.Z,guard.out,guard.trial.out,prev.H16,prev.Y,prev.YD,F,study]
    p=read_json(F/'protocol.json')
    p.update(strategy_id='Z8.JY28-32',strategy_version='0.1.3',variants=ids28,controls=eqs,parameters=dict(spec=cfg28,focus=focus28,events=old.blocks,
      model='三仓完整账本。原195或X93/X109为第三仓，木为WXC15重启首挂，火为第三仓盈利增强与可选JX132双核接替，土金为SV12或SV31，水为JY16原V7及加密归还。只回流多余预留，原有库存仍占用，保留2.5点缓冲。先独立复核CW08R及单项，再检验组合增量，禁止直接相加。SV31与SV28同一经济路径，仅一票。',
      family='JY28在JY16改SV31，D改用109。JY29在16D用138的5期接替与85%只限新增，S用31，H用90%。JY30为X93与12及V7需求归还加仓龄，不开报价。JY31再启报价，D用109。32与32D只做仓龄不放大。CW及31的仓龄和放大拆分，原5/21期与1.05/1.10敏感性均不选择参数。优先检查极端收盘和旧新叠加下新增100%压力日期。',
      risk='CW08R按原定义资金分配前双核请求乘1.075；压力加权仓龄10个共同期时只约束留存重叠，每级12.5%上限25%，解除逐级恢复。仓龄以本路径持仓与原成本动态更新。JX138使用独立未改JX109影子订单压力，只限超出影子的新增长度。两类额外风险不得叠加。与原J01、各自单项、JY16及D同窗，分982/318期，另核延迟、部分成交、换仓阻塞、等名义、非布油、94期原生。'),
      data_visibility=dict(inputs={str(f.relative_to(R)):verify(f) for f in folders},script=digest(Path(__file__)),code={Path(t.__file__).name:digest(Path(t.__file__))for t in [cw,stock,guard,guard.protected,guard.trial,j,j.first96,d.du,wat,wood]}),
      scoring='双成本较低Calmar，风险和存活先行。复合终值和现金、回撤深度频次、尾损、五行单项、相位与势能，13段与年度撤回，非重叠126/252，PBO6/8和DSR。主压年化增加20点且回撤不恶化或回撤降低5点且收益不降，原门槛不降低。无独立前瞻不得晋升。')
    return p
@lru_cache(None)
def newsemi(c,mode='normal'):
    # Recover the same frozen V7 funding and protection schedule from the three-slot path.
    text=inspect.getsource(semi.__wrapped__).replace("+'_exposure'","+'_exp'")
    env=dict(globals(),focus=exact,combo=linked,svid=sv31id)
    exec(compile(text,'<SV31>','exec'),env)
    return env['semi'](c,mode)
def baseline(c):
    du=d.du;w,u,t=originals[c];du.control[c]['dyn25']=w;du.clock[c]=(w,u);du.turn7[c]=t
def original(c,k):
    if k in ['J01','C','X93','X109']:return readp(c,k)
    if k in ['S12','S31']:
        a,b=(combo,svid)if k=='S12'else(linked,sv31id)
        i=next(r['i']for r in read_json(a/'index.json')if r['key']==b and r['case']=='fixed'and r['cost']==c)
        return {n:np.load(a/'paths.npz')[f'{i}_{n}']for n in ['nav','cal']}
    if k in ['JY16','JY16D']:return prev.real(c,k)
    if k in ['CW','sizeOnly']:
        qkey='neutral'if k=='CW'else'onlyScale'
        i=next(i for i,r in enumerate(data(cw.Z,'metrics'))if r['cost']==c and r['key']==qkey and r['case']=='normal')
        return {n:np.load(cw.Z/'paths.npz')[n][i]for n in ['nav','cal']}
    if k=='ageOnly':return cw.read(c,'age')
    if k.startswith('X13'):
        i=next(i for i,r in enumerate(data(guard.out,'metrics'))if r['cost']==c and r['key']==ids28[k]and r['scenario']=='normal')
        return {n:np.load(guard.out/'paths.npz')[n][i]for n in ['nav','cal']}
@lru_cache(None)
def sim28(kind):
    src=inspect.getsource(guard.routed_simulator if kind=='x'else d.simulator30.simulator)
    if kind=='age':
        taps=inspect.getsource(stock.inject8.__wrapped__)
        taps=taps.split('taps="""')[1].split('"""')[0]
        src=src.replace('    env=dict(vars(du.settled)',taps+'    env=dict(vars(du.settled)')
    token='    env=dict(vars(du.settled)'
    src=src.replace(token,"    change('                    assert limit>0', '''                    if 0<j<4 and buy and not reduce[j] and begin==submit and abs(qty[j])<lot[j]*.5:\\n                        limit=improve(i,j,limit,a[begin,j,0],tick[j])\\n                    assert limit>0''')\n"+token)
    g=dict(vars(guard if kind=='x'else d.simulator30));exec(compile(src,'<JY28 engine>','exec'),g)
    return g['routed_simulator'] if kind=='x'else g['simulator'](size,True)
def ages(c,h,late,native=False,omit=()):
    inv=stock.Inventory(stock.tape8(c)['raw'],1206 if native else 0,not native)
    level=np.zeros(2);use=[];priorV=None;debit=0.;lines=[];memo={}
    def step(i,total,carry,prev,common,call):
        nonlocal level,priorV,debit
        shadow=carry.copy()
        if priorV is not None and not native:shadow[4:]=priorV
        before=common.copy()
        reserve,pnl,held3=call(i,total,shadow,prev,common)
        r=call.last;share=1-reserve/total
        priorV=common[4:]*share*total;memo['priorV']=priorV
        target=common.copy()*share;snap=inv.data[i]
        held=snap[0]*snap[1]/total;keep=np.minimum(abs(held),abs(target));t=max(0,i-int(late))
        valid=np.array([keep[:4].sum(),keep[4:].sum()])>1.e-9;use.append(valid)
        age=stock.state8(inv.data[t],total)[1]
        if t:
            if any(l<=t<end for l,end in omit):valid[:]=False
            level=np.where(valid,np.clip(level+np.where((age>=h)&use[t],1,-1),0,2),0)
        cut=level*.125;common[:4]-=keep[:4]*cut[0]/share
        fv=1-cut[1]*(keep[4:]@stock.shock[4:])/max(1.e-12,stock.risk(target)[1])
        common[4:]*=fv
        inv.rebalance(i,common*share,total)
        r['vratio']*=fv;cur=1-share*r['vratio']
        turn=0. if native else abs(cur-debit)*abs(before[4:]).sum();debit=cur
        diff=(r['resize']-turn)*total*d.du.u.COST[c]
        pnl+=diff;r.update(resize=turn,third=pnl,age_adjust=diff)
        lines.append(np.r_[age,cut,keep.sum(),diff])
        return reserve,pnl,held3
    return inv,step,lines,memo
def controller28(c,x,case):
    key={'raw':guard.wood5,'85':guard.new,'90':guard.near[guard.new][1]}[x]
    ctl=guard.Control(c,key,case,None)
    gf=d.locally(guard.protected.bind,review=ctl,execution_case={'half3':'half','block3':'blocked'}.get(case,'normal'),volatility=j.inputs().sd.copy(),symidx={s:i for i,s in enumerate(j.names)},policy_at=lambda i:guard.parent128.no_policy,omit_oil=False)
    return gf,ctl
def build(c,k,case='normal',scale=None,omit=(),without=False):
    t,coin,v,water,m,h,x=cfg28[k];baseline(c)
    if scale is not None:m=scale
    alias='JY15R'if t=='X93'else 'JY15'if t=='X109'else 'J01'
    env=dict(globals(),grid={alias:(t,coin,bool(v),water)},semi=newsemi if v==31 else semi,amount28=m)
    src=wat.source()
    token='    delta=abs(np.diff(w'
    src=src.replace(token,'    w*=amount28;u*=amount28\n'+token)
    src=src.replace('du.turn7[c]=turn+','du.turn7[c]=amount28*turn+').replace('abs(np.diff(orig[:,4:]','abs(np.diff(amount28*orig[:,4:]')
    if without:
        src=src.replace('    class Policy(j.first96.Rule):',"""    class Policy(j.first96.Rule):
        def __init__(self,*args):
            super().__init__(*args)
            z=self.base.ref.s
            a=z.score.copy();a[:,3]=0.
            self.base.ref.s=SimpleNamespace(**(vars(z)|dict(score=a)))""")
    if h:
        watch,step,lines,memo=ages(c,h,case in ('single','delay'),omit=omit)
        def prior_hold(carry):
            a=carry.copy()
            if 'priorV'in memo:a[4:]=memo['priorV']
            return a
        f=j.diag.clone(d.du.budget_bind,{'        room=sleeve.live_room(carry,prev_core,common,d.room[i])':'        carry=prior_hold(carry)\n        room=sleeve.live_room(carry,prev_core,common,d.room[i])'})
        du28=SimpleNamespace(**(vars(d.du)|dict(budget_bind=d.locally(f,prior_hold=prior_hold))))
        src=src.replace("runner=d.locally(j.src53.bind,","runner=d.locally(j.src53.bind,du=du28,")
        env.update(du28=du28,watch=watch,age_step=step,age_sim=sim28('age'))
        src=src.replace('result=call(i,eq,carry,prev,common)','result=age_step(i,eq,carry,prev,common,call)')
        src=src.replace('wood.custom(size,True)','age_sim').replace('record_end=lambda *args:None','watcher=watch')
        # Correct next period's realized profit for changes in the V7 resize charge.

        def fixg(g):
            return j.diag.clone(g,{'        if switch and i in switch:':"        if rows:bank+=rows[-1].get('age_adjust',0.)\n        if switch and i in switch:"})
        # Include JX109 generated entry limits in the same isolated closure.
        src=src.replace('    def instrument(f):',"""    if third!='X109':g=fixg(g)
    def instrument(f):""")
        def patcher(f,edits):
            return j.diag.clone(f,edits|{'        if switch and i in switch:':"        if rows:bank+=rows[-1].get('age_adjust',0.)\n        if switch and i in switch:"})
        price=d.locally(j.limits.patch.__wrapped__,diag=SimpleNamespace(clone=patcher))
        src=src.replace('j.limits.patch(','price28(')
        env.update(fixg=fixg,price28=price)
    if x:
        gf,ctl=controller28(c,x,case)
        env.update(guard28=gf,simulator28=sim28('x')(size,True,ctl))
        src=src.replace('wood.custom(size,True)','simulator28').replace('    def instrument(f):','    g=guard28\n    def instrument(f):')
    src=src.split('    x=quote.observe(y,c)')[0]+'    return y,trig,meta\n'
    exec(compile(src,'<JY28 composition>','exec'),env)
    y,trig,meta=env['play'](c,alias,case)
    a=quote.observe(y,c);z={n:a[n]for n in ['nav','cal','book','inv','order','flow']};z['trigger']=trig[:-1];z['actions']=meta
    tr=y.trace
    assert all(q['reserve']>=q['prior']-1.e-9 and q['slots']<=3 for q in tr)
    np.testing.assert_allclose([(q['bank']+q['profit'])*size for q in tr],np.r_[0.,np.cumsum([q['third']for q in tr])[:-1]],atol=1e-5)
    if h:
        z['ages']=np.array(lines)
        np.testing.assert_allclose(watch.pnls,a['book'][:,1:3]/size,atol=1e-9)
    z['peak']=quote.flowdetail(y)[1];z['assets']=np.array([v['winner']for v in tr])
    z['core']=np.c_[a['held'][:,:4],y.source['chosen'][:,4:]]/size
    np.testing.assert_allclose(abs(z['core']).sum(1)*size,z['book'][:,6:8].sum(1),atol=1.e-5)
    z['goal']=y.source['chosen']/size
    z['prior']=np.array([q['prior']for q in tr])
    z['third']=np.array([q['goal']for q in tr])
    z['trace']=np.array([[q.get(n,0.)for n in fields]for q in tr])
    if x:z['approval']=np.array([[ctl.calls[i][n]for n in ['submitted','authorized','restricted']]for i in range(1300)])
    return z
def run():
    P.mkdir(exist_ok=True);freeze(P,seal28());print('sealed',flush=True);boot();rows=[]
    for k,c in product(['CW','S31','X138']+[k for k in cfg28 if k not in ['CW','S31','X138']],cost):
        x=build(c,k);y=original(c,k);e=''
        if y:
            e=max(abs(y['nav']/x['nav']-1))
            for n in ['nav','cal']:np.testing.assert_allclose(x[n],y[n],rtol=1.e-9,atol=1.e-6)
        name=f'{c}-{k}.npz';store(P/name,**x)
        rows.append(dict(cost=c,key=k,ref_error=e,file=name))
        print(c,k,e,round(x['nav'][-1]/size,2),flush=True)
    rowsave(P,'index.csv',rows);finish(P,dict(paths=len(rows),forward=0,orders=False));print(verified(P))
if __name__=='__main__':run()
