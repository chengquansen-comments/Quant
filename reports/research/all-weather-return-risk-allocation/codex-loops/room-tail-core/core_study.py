"""底仓共同尾损重构与年度增强复验。输入和输出是本地文件，交易回放沿用冻结账户引擎。"""
import numpy as np,pandas as pd,sys,json,argparse,hashlib
from pathlib import Path
from datetime import date
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'parent'))
import experiment as a
sy=a.names
spec=pd.read_csv(root/'versions.csv').set_index('key')
training=pd.read_csv(root/'shadow_versions.csv')
families=list(training.family.unique())
options=list(training.template.unique())
keys=spec.index.tolist()
anchors=keys[:4]
stocks=[0,5]
ddcap=.1524
bound=.0125856
scenarios=np.array([[-20,5,2.5,-10,-15,-20,0],[-15,-20,-10,-10,5,-15,0],[-10,-15,-7.5,5,15,-10,0],[-15,-10,-5,-10,-10,-15,0]])*.01
shocks=['liquidity','rates','inflation','delever']
steps=[1.,.75,.50,.25,0.]
def read(f):return pd.read_csv(root/f,float_precision='round_trip')
def yrs(d):return ((date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days+1)/365.2425
def es(v):return -np.partition(v,10)[:11].mean()
def fit(ok):
    if ok(1.):return 1.
    if not ok(0.):return 0.
    lo=0.;hi=1.
    for _ in range(36):
        m=(lo+hi)/2
        if ok(m):lo=m
        else:hi=m
    return lo
def initialize():
    global first,base,orig,templates,cov,view,mom,vol,dates,ind,aux
    for f,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h,f
    a.build()
    ind={t:i for i,t in enumerate(a.marks)}
    refs=read('anchors.csv');fixed=read('fixed_candidates.csv')
    dates=[a.days[t] for t in a.marks]
    def panel(frame,k):
        x=frame[frame.key==k]
        assert x.signal.tolist()==dates
        assert np.max(abs(x.limit-a.limit))<1.e-10
        return x[sy+['raw_DBC','stock_rc','limit']].values
    orig={k:panel(refs,k) for k in anchors}
    def before(p):
        w=p[:,:6].copy();w[:,4]=p[:,7];return w
    base={k:before(q)for k,q in orig.items()}
    templates={k:before(panel(fixed,k))for k in options[1:]}
    first=base['FIRST']
    for k in ['ROOM','FIRST']:
        assert abs(a.build_targets(k)[:,:9]-orig[k][:,:9]).max()<1.e-8
    view=np.stack([a.ret[t-209:t+1]for t in a.marks])
    cov=np.array([a.st.covariance(r,.25)*252 for r in view])
def protect(i,q):
    return a.st.protected(q,a.guard[a.marks[i]],.5)
def clip(i,q):
    w=q.copy()
    assert w.min()>=-1.e-9 and w.sum()<=1.+1e-8
    for j,b in [([0,5],.65),([1,2],.65),([3],.30),([4],.30)]:
        if w[j].sum()>b:w[j]*=b/w[j].sum()
    if w.sum()<=1.e-14:return w  # 全短债端点无股票风险分母
    def test(x):
        z=w.copy();z[stocks]*=x
        return a.rc(protect(i,z),cov[i])<=a.limit[i]+2.e-10
    if not test(1.):w[stocks]*=fit(test)
    return w
def record(i,q):
    q=clip(i,q);w=protect(i,q)
    rc=a.rc(w,cov[i])
    assert rc<=a.limit[i]+2.e-9
    return np.r_[w,q[4],rc,a.limit[i]]
def pack(z):return np.stack([record(i,q)for i,q in enumerate(z)])
def ratio(x):
    return x/x.sum() if x.sum()>0 else np.zeros_like(x)

def reshape(fam,i,q,prior):
    # q 是保护前6个资本目标。每次只用对应月末前缀。
    t=a.marks[i]
    length={'N126':126,'N252':252}.get(fam,210)
    r=a.ret[t-length+1:t+1]
    rel=r-r[:,[6]]
    scenario=r
    if fam=='R':
        ratio0=rel[-63:,:6].std(0,ddof=1)/rel[:,:6].std(0,ddof=1)
        scenario=r.copy()
        scenario[:,:6]=rel[:,:6]*ratio0+r[:,[6]]
    w=protect(i,q);pnl=scenario@w
    n=int(np.ceil(length*.05))
    bad=np.argsort(pnl,kind='stable')[:n]
    loss=-(scenario[bad,:6]-scenario[bad,[6]][:,None]).mean(axis=0)
    cost=loss*w[:6]
    leg=np.array([cost[0]+cost[5],cost[3],cost[4]])
    total=-pnl[bad].mean()
    limit=bound*np.array([.5,.25,.25])*{'T':.9,'L':1.1}.get(fam,1.)
    pct=np.maximum(0.,1.-limit/np.maximum(1.e-12,leg))
    if fam in ['M','P']:
        joint=(leg[1]+leg[2]) if fam=='M' else (w[3]+w[4])
        portion=max(0.,1.-(.40*bound if fam=='M' else .30)/max(joint,1.e-12))
        pct=np.array([0.,portion,portion])
    if fam=='Y' and total<=bound:pct[:]=0.
    live=pct>1e-10
    pct=np.minimum(pct,np.where(prior,.5,.25))
    sold=q*np.array([pct[0],0.,0.,pct[1],pct[2],pct[0]])
    cut=q-sold
    cash=(w-protect(i,cut))[:6].sum()
    common=(rel[:,[0,5]].mean(1)<0)&(rel[:,3]<0)&(rel[:,4]<0)
    strength=rel[common,1:3].mean(0) if common.sum()>=10 else np.zeros(2)
    candidate=cut.copy()
    if fam=='I':
        # 只替换相对更高尾损的供资腿，未匹配部分留短债。
        if pct[0]>0:
            hi,lo=sorted([0,5],key=lambda c:-loss[c])
            candidate[lo]=q[lo]+sold[hi] if loss[lo]<loss[hi] else q[lo]
        for j,k in [(3,4),(4,3)]:
            if sold[j]>0 and sold[k]==0 and loss[k]<loss[j] and not(k==4 and a.guard[t]):
                candidate[k]+=min(.30-candidate[k],sold[j]*(.5 if j==4 and a.guard[t] else 1.))
    elif fam=='S':
        reference=protect(i,clip(i,cut))
        candidate=q*min(1.,reference[:6].sum()/w[:6].sum())
    elif fam!='C':
        add=ratio((strength>0)/r[:,1:3].std(0,ddof=1))
        candidate[1:3]+=add*min(cash,max(0.,.65-candidate[1:3].sum()))
    new=record(i,candidate)
    risk_new=scenario@new[:7]
    common_gain=(r[common]@(new[:7]-w)).mean() if common.any() else 0.
    row=dict(signal=dates[i],days=length,stress_count=int(common.sum()),bundle_pred=total,projected_after=-np.sort(risk_new)[:n].mean(),
        equity_tail=leg[0],gold_tail=leg[1],commodity_tail=leg[2],equity_reduction=pct[0],gold_reduction=pct[1],commodity_reduction=pct[2],
        protected_cash=cash,transfer_TLT=new[1]-w[1],transfer_IEF=new[2]-w[2],bill_change=new[6]-w[6],net_stock_reduction=w[0]+w[5]-new[0]-new[5],
        strong_TLT=strength[0],strong_IEF=strength[1],common_gain=common_gain,
        old_stock_rc=a.rc(w,cov[i]),new_stock_rc=new[8],limit=new[9])
    return new,live,row
def paths(save,gz):
    calc={};audit=[];detail=[]
    for f in families:
        for k in options:
            source=first if k=='FIRST' else templates[k]
            prior=np.zeros(3,dtype=bool);seq=[]
            for i,w in enumerate(source):
                if f=='OLD':new=record(i,w)
                else:
                    new,prior,diag=reshape(f,i,w,prior)
                    audit.append(dict(family=f,template=k,**diag))
                seq.append(new)
                detail.append([f,k,dates[i],*new])
            calc[f,k]=np.stack(seq)
    save('projected',audit)
    gz('shadow_targets',pd.DataFrame(detail,columns=['family','template','signal']+sy+['raw_DBC','stock_rc','limit']))
    return calc
def training_paths(maps,save,gz):
    # 各影子按冻结的开盘、手续费及库存逐日运行；两费率独立复利。
    stream={};summary=[]
    for f in families:
        for k in options:
            q=maps[f,k]
            for m in ['regular','high']:
                ledger,_,_=a.replay(q,m,{})
                v=a.changes(ledger)
                stream[f,k,m]=v
                summary.append(dict(family=f,template=k,mode=m,**a.risk(v,a.win['全期'])))
        print('training',f,flush=True)
    save('shadow_summary',summary)
    gz('shadow_returns',pd.DataFrame({'date':a.dates,**{f+'.'+k+'.'+m:v for (f,k,m),v in stream.items()}}))
    return stream
def choose(training,save):
    rows=[];used=[];picks={}
    old=read('annual_choices.csv').set_index('year')
    for y in sorted(set(a.yearmap)):
        idx=(a.yr<y)&(a.yr>=y-5)
        def score(f,k,m):
            z=a.risk(training[f,k,m],idx)
            return z['cagr'],z['max_drawdown'],z['daily_es95']
        for fam in families:
            active=own='FIRST';top=t2=0.;safety=passed=fair=0
            vals={};base_es=np.nan
            if y>=2014:
                base_es=max(score(fam,'FIRST',m)[2]for m in ['regular','high'])
                for k in options[1:]:
                    comp=dict(year=y,family=fam,template=k,last=a.dates[idx][-1],first=a.dates[idx][0])
                    worse=[];internal=[];eligible=True
                    for m in ['regular','high']:
                        c,d,e=score(fam,k,m)
                        oldc=score('OLD','FIRST',m)[0]
                        home=score(fam,'FIRST',m)[0]
                        comp.update({m+'_'+u:v for u,v in zip(['cagr','dd','es','old','home'],[c,d,e,oldc,home])})
                        internal.append(c-home);worse.append(c-max(oldc,home))
                        eligible &= (d<=ddcap and e<=bound)
                    safety+=int(eligible)
                    ok=eligible and min(worse)>1e-12;pass_own=eligible and min(internal)>1e-12
                    fair+=int(ok);passed+=int(pass_own)
                    rows.append(dict(**comp,safe=eligible,eligible=ok,own_ok=pass_own,score=min(worse),own_score=min(internal)))
                    if ok and min(worse)>top:active=k;top=min(worse)
                    if pass_own and min(internal)>t2:own=k;t2=min(internal)
            if fam=='OLD':assert active==old.loc[y,'selected'],(y,active)
            picks[fam,y]=(active,own)
            used.append(dict(year=y,family=fam,original=old.loc[y,'selected'],strict=active,own=own,eligible=fair,own_ok=passed,
                safe=safety,core_es=base_es,training_advantage=top,opened=int(active!='FIRST' and old.loc[y,'selected']=='FIRST'),lost=int(active=='FIRST'and old.loc[y,'selected']!='FIRST')))
    save('selection',used);save('training',rows)
    return picks
def select(k,maps,picks):
    fam,task=k.split('-')
    q=[]
    for j,y in enumerate(a.yearmap):
        active,own=picks[fam,y];old=picks['OLD',y][0]
        if task=='KEEP':
            w=maps[fam,active][j] if active!='FIRST' and old=='FIRST' else orig['WALK'][j]
        else:
            policy={'FIX':old,'BASE':'FIRST','ROLL':active,'OWN':own}[task]
            w=maps[fam,policy][j]
        q.append(w)
    return np.stack(q)

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    def save(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
    def zipc(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
    initialize();targets={};reference=read('anchor_returns.csv');assert np.array_equal(a.dates,reference.date)
    rr={};daily={};orders=[];checks=[];main=[];goals=[];refs={}
    # 先验算四锚。风险变换与训练不得改变任何锚点。
    for k in anchors:
        normal={}
        for m in a.costs:
            led,_,_=a.replay(orig[k],m,normal)
            assert np.max(abs(a.changes(led)-reference[k+'_'+m]))<1e-10
    maps=paths(save,zipc)
    tr=training_paths(maps,save,zipc)
    picks=choose(tr,save)
    old=np.stack([maps['OLD',picks['OLD',y][0]][j] for j,y in enumerate(a.yearmap)])
    assert np.max(abs(old-orig['WALK']))<2.e-9
    for k in keys:
        goal=orig[k] if k in anchors else select(k,maps,picks)
        targets[k]=goal
        normal={}
        for i,t in enumerate(a.marks):
            w=goal[i,:7];hist=a.ret[t-209:t+1]
            C=a.st.covariance(hist,.25)
            rc=w*(C@w)/(w@C@w)
            assert abs(rc[[0,5]].sum()/rc[:6].sum()-goal[i,8])<2.e-9
            assert goal[i,8]<=a.limit[i]+2.e-9
            goals.append(dict(key=k,signal=a.days[t],execution=a.days[t+1],**dict(zip(sy,w)),raw_DBC=goal[i,7],stock_rc=goal[i,8],limit=a.limit[i],**dict(zip(['rc_'+s for s in sy],rc)),vol=np.sqrt(w@C@w*252),tail=es(hist@w)))
        for mode,c in a.costs.items():
            row,tx,err=a.replay(goal,mode,normal)
            y=a.changes(row);rr[k,mode]=y
            gap=None
            if k in anchors:
                gap=abs(y-reference[k+'_'+mode]).max()
                assert gap<1e-10,(k,mode,gap)
            checks.append(dict(key=k,mode=mode,balance=err,anchor=gap,gross_drift_days=((row[:,3]+row[:,8])>.65).sum()))
            if mode=='regular':
                daily[k]=row;orders.extend([[k]+z for z in tx])
                book={t:(goal[i,:6],goal[i,7]) for i,t in enumerate(a.marks)}
                backup,_,_=a.core.replay('fund',book,a.start,a.days,a.op,a.cl,a.guard)
                diff=np.max(abs(np.array([b['nav'] for b in backup])-row[:,0]))
                checks[-1]['second_replay_error']=diff
                assert diff<1.e-5
            for name,b in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                v=a.risk(y,b)
                main.append(dict(key=k,version=spec.loc[k,'version'],mode=mode,bps=c,window=name,**v,**dict(zip(sy,row[b,3:10].mean(0))),
                    stock=(row[b,3]+row[b,8]).mean(),turnover=row[b,1].sum()/yrs(a.dates[b]),fee=row[b,2].sum(),beta=np.cov(y[b],a.stocks_ret[b])[0,1]/np.var(a.stocks_ret[b],ddof=1),
                    target=v['cagr']>.10 and v['max_drawdown']<=ddcap,tail_pass=v['daily_es95']<=bound))
            if mode=='regular':print(k,' '.join(f'{main[-2][v]*100:.4f}' for v in ['cagr','max_drawdown','daily_es95','stock','GLD','IEF']),flush=True)
    save('results',main);save('targets',goals);save('checks',checks)
    save('nav',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in daily.items()}}))
    zipc('orders',pd.DataFrame(orders,columns=['key','signal','execution','monthly','turnover_usd','fee']+sy))
    zipc('returns',pd.DataFrame({'date':a.dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    zipc('ledger',pd.concat([pd.DataFrame(z,columns=['nav','turnover','fee']+sy+['pnl_'+b for b in sy]).assign(date=a.dates,key=k) for k,z in daily.items()],ignore_index=True))
if __name__=='__main__':
    c=argparse.ArgumentParser()
    c.add_argument('--out',type=Path,default=root/'replay')
    run(c.parse_args().out)

