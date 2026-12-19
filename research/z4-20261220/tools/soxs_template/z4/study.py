"""Z4 fixed search. Each candidate gets an independent compounded execution path."""
from panel import *
from allocation import *
import allocation,inspect
from tools.soxs_template import z3_budget79 as parent
from scipy.optimize import brentq
MAIN=['A0',*CENTERS]
def register():
    proto=read_json(OUT/'protocol.json')
    dates=unpack(PANEL,'clock')['dates']
    params=dict(variants={k:'Z4-'+k+'@0.1.0' for k in ALL},centers=CENTERS,diagnostics=DELETE+HCASES+CLONES,
      family=list(FAMILY)+TRIALS,neighbors={k:[k+'-lo',k+'-hi'] for k in CENTERS},events=proto['parameters']['events'],
      support=read_json(PANEL/'summary.json')['main']['support'],factors=['BTC ETH SOL equal + HYPE when eligible','SOXX close'],
      units='每条腿4份原保护后分量，统一预算和1，1.05乘数。A1邻域3.8/4.2，其余105/126/147。63期前等额，月初及入篮重算，协方差对角收缩20%及半中位波动下限。V7残差主按期初净资本，Rzero剔除，Rcapital改等分。',
      budget='A6在A5上21/252下行连续减仓至0.4，A7另加同口径组合约束。首日2.5点，BTC/HYPE减半，第二天等待，连续三天起双步恢复或减仓。Tcov/Tdown/Tes/Tjoint替换组合风险量，Dfactor/Dmrc/Dup/Dother/Dhedge替换局部预算或释放用途。A5起按策略来源合并复制；近似腿额外3% long-SOXX。复制和删除只作扰动，不参与选择。',
      hype='A0 风险端决定共同预算、倾斜和大类份额，交易端提供原底层信号，混合重算保证金；A7交易独享1/8中性槽，观察独享1/8虚拟风险槽。跨市场不添加收盘后数据。',
      limits=audit.LIMITS,walk='126后504扩训，隔一轮，每126重选全族Z4；对中心另按邻域；拼接目标后连续重放。等平均名义、等波动和等下行均为事后缩放另扣调仓费；同初始资本同限额。撤销以A0替换双成本最大段并全量重放。')
    assert params['events'][-1][-1]==len(dates)-1
    freeze(STUDY,dict(strategy_id='Z4-pool',strategy_version='0.1.0',baseline=FULL,controls=[BASE,'A0'],capital=SEED,costs=COST,
        windows=[dates[0],HYPE,dates[-1],engine.WINDOWS['native']],parameters=params,
        scoring='双成本较低共同Calmar；6/8块PBO，DSR，126/252首尾，事件、邻域、延迟和前瞻均依z2-robustness@1.0.0；未见独立前瞻不得晋级。同风险年化+20%、同收益回撤-25%、压力Calmar+25%作参考。已见历史全部探索。',
        execution='纽约共同收盘，权重下轮生效，入篮日仅用截至该日已见收益及前一轮预算。北京08被动，分钟只模拟成交及风险。V7日代理额外扣分量系数变化成本；延迟保持原V7底层并迟配额一轮。原生七合约另跑。原生与长窗均用Z3.62.2，冲击为severe乘1.1、半量减仓压力。无实盘。',
        data_visibility=dict(parent=z.pool.shared.old.verified(PANEL),hashes={u.name:digest(u) for u in [Path(__file__),Path(allocation.__file__),Path(parent.__file__),Path(audit.__file__),Path(engine.__file__)]})))
def stats(days,l,ref=None):
    a=np.array(l['nav']);y=np.array(l['calendar']);r=np.diff(y)/y[:-1]
    m=audit.engine.nav_stats(a,days)
    dd=1-y/np.maximum.accumulate(y);tr=int(dd.argmax());pk=int(y[:tr+1].argmax())
    rec=np.flatnonzero(dd[tr:]==0)
    u=np.diff(a)/a[:-1]
    pos=np.diff(ref)/ref[:-1] if ref is not None else u
    return m|dict(calendar_dd=dd.max(),ES95=-np.sort(r)[:int(np.ceil(.05*len(r)))].mean(),ES99=-np.sort(r)[:int(np.ceil(.01*len(r)))].mean(),worst=r.min(),
        drawdown_count=int(sum((dd[:-1]<.10)&(dd[1:]>=.10))),recovery=int(rec[0]) if len(rec) else None,underwater=int(max(np.diff(np.r_[np.flatnonzero(dd==0),len(y)]))-1),
        gross=np.mean(l['gross']),capture=u[pos>0].sum()/pos[pos>0].sum(),down=downside(u)*np.sqrt(252))
def sub(ds,l,i,j):
    def at(v):return (date.fromisoformat(ds[v])-date.fromisoformat(ds[0])).days
    return stats(ds[i:j+1],dict(nav=l['nav'][i:j+1],gross=l['gross'][i:j+1],calendar=l['calendar'][at(i):at(j)+1]))
def hybrid(c,a4,sig4,a3,sig3,mode,panel):
    risk4=mode=='observe';hold4=mode=='trade'
    b,ctx,scores,ratio=(a4 if hold4 else a3)[0]
    risk,rctx,rscores,_=(a4 if risk4 else a3)[0]
    ratio_share=np.array(risk['shares'])/b['shares']
    olddata,tilt,cur,goal,fee=ctx[1]
    rt=rctx[1][1].copy()
    if not hold4:rt[:,3]=0
    adjust=ratio_share[:,0:1]*(1+rt[:,:4])/(1+tilt[:,:4])
    now=cur.copy();now[:,:4]*=adjust;now[:,4:]*=ratio_share[:,1:]
    plan=goal.copy();plan[:,4:]*=ratio_share[:,1:]
    # Remove the trading basket's forecast tilt and rebuild it from risk basket scores.
    trade_score=g.p.dyn.load(b,c)[2][:,2,:4]
    risk_score=g.p.dyn.load(risk,c)[2][:,2,:4]
    plan[:,:4]*=ratio_share[:,0:1]*(1+.30*risk_score)/(1+.30*trade_score)
    mixed=(dict(b,shares=risk['shares']),{1:(olddata,rt,now,plan,fee)},rscores,ratio),None
    return f.plan(mixed,c,sig4 if hold4 else sig3,panel,(1,1,1,20),None)
def build(c,clock,row,baseplans,args,data):
    ds=clock['dates'];cut=ds.index(HYPE)
    sig=read_json(qa.src.align.SIGNAL)[c];panel=read_json(d.inp.PANEL)
    three=read_json(RUN/(c+'.json'));a3,s3=make3(c,three,panel)
    plans={};info={}
    for k,m in [('A0',FULL),('A0-no',idof(False,20))]:
        w,v=map(np.array,baseplans[m]);plans[k]=(w,v,v)
    for mode in ['trade','observe']:
        w,v=hybrid(c,args,sig,a3,s3,mode,panel)
        np.testing.assert_allclose(w[:cut],plans['A0'][0][:cut],atol=1e-9)
        w[:cut]=plans['A0'][0][:cut];v[:cut]=plans['A0'][1][:cut]
        plans['A0-'+mode]=(w,v,v)
    raw3=qa.src.align.inputs(a3,s3)/np.array(three['panel']['shares'])[:,0:1]
    raw4=np.array(row['signal'])
    np.testing.assert_allclose(raw3[:cut],raw4[:cut],atol=1e-10)
    raw3[:cut]=raw4[:cut]
    unit3=np.array(row['unit']);unit3[:,3]=0
    for i in range(3):
        w=np.zeros((len(ds),7));w[:,i]=raw3[:,i]
        _,l=engine.replay(data,ds,w,np.zeros(len(ds)-1),COST[c],'Z4-P',full=True)
        unit3[:,i]=np.diff(l['nav'])/l['nav'][:-1]
    signed=np.array(row['signed'])[:,4:,4:]
    for k in ALL:
        if k in plans:continue
        h=k.split('-')[-1]
        raw=raw3 if h in ('no','observe') else raw4
        unit=unit3.copy() if h in ('no','trade') else np.array(row['unit'])
        if h=='observe':unit[:,:3]=unit3[:,:3]
        if k=='Rzero':unit[:,4:]=row['semi']['parts']
        if k=='Rcapital':unit[:,4:]=np.array(row['semi']['parts'])+np.array(row['semi']['residual'])[:,None]/4
        coef,budget,ratios=alloc(k,unit,clock)
        coef*=1.05
        if h.startswith('near'):coef[:,6]+=.03*coef[:,4]*(1-1/int(h[4:]))
        w=np.column_stack([raw*coef[:,:4],np.einsum('ij,ijk->ik',coef[:,4:],signed)])
        # Common pre-trade guard on close-known target. Identical exchange-tier execution checks follow.
        risk=g.stress(w,g.SEVERE,SEED,engine.TABLE)
        scale=np.minimum(1,.85/np.maximum(risk,1e-6))
        coef*=scale[:,None];w*=scale[:,None]
        def semi(q):
            inc=np.sum(abs(np.diff(q,axis=0,prepend=q[:1]))*abs(signed).sum(2),1)
            return (q[:-1]*unit[:,4:]).sum(1)-COST[c]*inc[:-1],inc
        v,turn=semi(coef[:,4:]);lag=semi(np.vstack([coef[0],coef[:-1]])[:,4:])[0]
        plans[k]=(w,v,lag)
        info[k]=dict(coef=coef,guard=scale,semi_turn=turn,base=budget,local_combo=ratios)
        if h in HMODES:
            for j in [0,1]:
                np.testing.assert_allclose(plans[k][j][:cut],plans['A7'][j][:cut],atol=1e-9)
                plans[k][j][:cut]=plans['A7'][j][:cut]
    return plans,info
def execute(data,ds,plan,c,tag='normal',risk=False,native=False):
    w,v,delayed=plan
    st,l=engine.replay(data,ds,w,None if native else delayed if tag=='delay' else v,COST[c],FULL,tag=tag,full=True,risk=risk)
    for name in ('ledger','orders','events','fills'):
        if name=='ledger':
            rows=l[name];st.update(funding=sum(a[9] for a in rows),fee=-sum(a[10] for a in rows),turn=sum(a[11]/a[2] for a in rows))
        l.pop(name)
    return st,l
def run():
    register()
    clock=unpack(PANEL,'clock');ds,args=d.prepare();assert ds==clock['dates']
    allplans=read_json(OUT/'plans.json')['plans']
    _,dates,data=tape.load(ds);assert dates==ds
    sl,nd,native=engine.calendar('native',dict(dates=ds))
    print('ready',nd[0],nd[-1],flush=True)
    for c in COST:
        row=unpack(PANEL,c)
        plans,info=build(c,clock,row,allplans[c],args[c],data)
        pack(STUDY,c+'-plans',{k:[w,v,l] for k,(w,v,l) in plans.items()})
        pack(STUDY,c+'-allocation',info)
        seen={};out={}
        for k in ALL:
            file=STUDY/(c+'-'+k+'.json.gz')
            if file.exists():out[k]=unpack(STUDY,c+'-'+k);continue
            core=k in MAIN+HCASES
            w,v,lag=plans[k]
            try:
                if '-copy' in k and k[:2] in ['A5','A6','A7']:
                    for a,b in zip(plans[k],plans[k[:2]]):np.testing.assert_allclose(a,b,atol=1e-12)
                    result=out[k[:2]]
                else:
                    st,l=execute(data,ds,plans[k],c,risk=core)
                    if k=='A0':np.testing.assert_allclose(l['nav'],row['execution']['nav'],rtol=1e-10)
                    result=dict(path=l,metrics=stats(ds,l,np.array(out['A0']['path']['nav']) if k!='A0' else None),execution=st)
                    if core:
                        for tag in ['delay','half']:
                            t,q=execute(data,ds,plans[k],c,tag,risk=tag=='half')
                            result[tag]=dict(metrics=stats(ds,q),execution=t,path=q)
                        t,q=execute(native,nd,(w[sl],None,None),c,native=True,risk=True)
                        result['native']=dict(metrics=stats(nd,q),execution=t,path=q)
                pack(STUDY,c+'-'+k,result);out[k]=result
                print(c,k,round(result['metrics']['calmar'],3),round(result['metrics']['cagr'],3),flush=True)
            except Exception:
                atomic_write(STUDY/(c+'-'+k+'-failure.txt'),traceback.format_exc().encode())
                raise
if __name__=='__main__':run()

