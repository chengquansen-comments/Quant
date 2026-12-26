"""WX17. Distinct and overlapping roles on the unmodified J01 book, with observed ordering tests."""
from .z8_wx16_range import *
from . import z8_wx16_range as follow
from itertools import permutations
roles='水木火土金'
edges=['水木','木火','火土','土金','金水','水火','火金','金木','木土','土水']
def account(c):
    with np.load(ledger.path('J01',c))as z:a=dict(z)
    b=a['book'];nav=a['nav'];x=np.diff(np.log(nav))
    simple=b[:,1:4]/size;total=simple.sum(1)
    np.testing.assert_allclose(total,np.expm1(x),atol=1.e-10)
    w=np.divide(x,total,out=np.ones(len(x)),where=abs(total)>1.e-12)
    linked=simple*w[:,None];np.testing.assert_allclose(linked.sum(1),x,atol=1.e-10)
    return a,linked
def held_earnings(path):
    diff=path-path[0];mx=diff.max()
    return float(np.clip(diff[-1]/mx,0.,1.)) if mx>1.e-10 else None
def sequence(flags,per):
    q=0
    for row in flags:
        if row[per[q]]:q+=1
        if q==len(per):break
    return q
def future(idx,qty,h):return np.r_[0.,np.cumsum(qty)][idx+h]-np.r_[0.,np.cumsum(qty)][idx]
def indicator(book,legs,L):
    # Each daily role is a completed observation. No future outcome can select an origin.
    o=book['order'];flow=book['flow'];tr=book['trace'];nav=np.log(book['nav'])
    gap=(o[:,1:,0]-flow[:,1:,0]).sum(1)>1.e-5
    paid=flow[:,0,0]-flow[:,1:,0].sum(1)
    sell=o[:,1:,0].sum(1)-o[:,0,0]
    n=len(legs);idx=np.arange(21,n)
    liquid=np.zeros(n+1,bool)
    liquid[1:]=(L[1:]>=1)&np.isfinite(L[1:])&(~gap)&(tr[:,2]<=tr[:,0]+1.e-10)
    start=np.r_[False,paid>1.e-5]
    burn=np.r_[np.zeros(5,bool),np.convolve(legs[:,0],np.ones(5),'valid')>1.e-10]
    sustain=np.zeros(n+1,bool)
    for i in range(21,n+1):
        held=held_earnings(nav[i-21:i+1]);sustain[i]=held is not None and held>=.5
    reduce=np.r_[False,sell>1.e-5]
    flags=np.column_stack([liquid,start,burn,sustain,reduce])
    out=np.zeros((n,5))
    out[:,0]=liquid[1:]
    u=np.arange(n-5+1);out[u,1]=future(u,paid,5)>1.e-5;out[u,4]=future(u,sell,5)>1.e-5
    out[u,2]=future(u,legs[:,0],5)>1.e-10
    out[:n-20,3]=sustain[21:]
    return flags,out
def relation_table(c,book,flags,out,Z,vol):
    day=Z['cryptoD2.0'][:,0];wk=Z['cryptoW2.0'][:,0]
    tr=book['trace']
    active=np.r_[False,book['book'][:,6]>1.e-6]
    group=(day>0)*4+(wk>0)*2+active
    stats=[];draw=[]
    for i,code in enumerate(edges):
        j,k=[roles.index(x)for x in code];h=[1,5,5,21,5][k]
        event=flags[:,j].copy()
        if code=='水火':event=~flags[:,0]
        if code=='土水':event=np.r_[False,tr[:,2]>tr[:,3]+1.e-9]
        for ph,l,r in spans:
            idx=np.arange(max(l,21),r-h+1)
            idx=idx[np.isfinite(vol[idx])&np.isfinite(vol[idx+h])&~((idx<982)&(idx+h>982))]
            x=event[idx];y=out[idx,k]
            # Standardize to days with both exposed and unexposed observations in each stratum.
            a=group[idx];z=np.zeros(len(idx));n=0;s=0.;control=0.;cells=0
            for g in range(8):
                yes=(a==g)&x;no=(a==g)&~x
                if not yes.any()or not no.any():continue
                weight=int(min(yes.sum(),no.sum()));cells+=1;n+=weight
                z[yes]=weight*y[yes]/yes.sum();z[no]=-weight*y[no]/no.sum()
                s+=weight*y[yes].mean();control+=weight*y[no].mean()
            item=dict(cost=c,phase=ph,edge=code,expected=1 if i<5 else -1,h=h,origins=len(idx),exposed=x.sum(),cells=cells,common=n,
                with_rate=ratio(s,n),without_rate=ratio(control,n),lift=ratio(s-control,n),raw_yes=y[x].mean() if x.any()else None,raw_no=y[~x].mean()if not x.all()else None)
            stats.append(item)
            for block in [63,126]:
                rng=np.random.default_rng(1701);N=len(idx);b=(N+block-1)//block
                starts=rng.integers(0,N,(3000,b));w=np.full(b,block);w[-1]=N-block*(b-1)
                def boot(v):
                    cs=np.r_[0.,np.cumsum(np.r_[v,v[:block]])]
                    return (cs[starts+w]-cs[starts]).sum(1)
                den=np.zeros(len(starts));num=den.copy()
                for g in range(8):
                    u=(a==g)&x;v=(a==g)&~x
                    if not u.any() or not v.any():continue
                    s1=boot(u);s2=boot(v);z0=np.minimum(s1,s2)
                    num+=z0*(boot(u*y)/np.maximum(1,s1)-boot(v*y)/np.maximum(1,s2));den+=z0
                obs=num[den>0]/den[den>0]
                draw.append(dict(cost=c,phase=ph,edge=code,block=block,n=len(obs),lo=np.quantile(obs,.025)if len(obs)else None,hi=np.quantile(obs,.975)if len(obs)else None))
    return stats,draw
failed=flowdir
flowdir=R/'z8-wx17-flow-r2_20261226'
def run():
    note=failed/'failed_run.json'
    if not note.exists():base.write_frozen(note,dict(protocol_sha256=digest(failed/'protocol.json'),error='行情峰值日期与组合盈利峰值使用同一字段名，首次汇总中止。拆为peak和book_peak，其他定义与判据不变。'))
    flowdir.mkdir(exist_ok=True);p=read_json(power/'protocol.json')
    p.update(strategy_id='Z8.WX17-flow-r2',baseline=j1,controls=[j1],variants={f'Z8.WX17-{k}@1.0.0':code for k,code in enumerate(edges,1)},data_visibility=dict(failed=digest(note),cycles=verified(cycle),power=verified(power),range=verified(broad),ledger=verified(ledger.out),wx01=verified(folder),clock=verified(study),script=digest(Path(__file__))))
    p['parameters'].update(roles='可重叠，观测平行。水为当时可见加密名义成交量相对过去21日中位比不低于1、上次减仓无估值缺口且第三仓旧库存不超过空间。木为上一期按锚价折算及时成交净买入。火为刚结束5期加密对账户累计对数贡献为正。土为过去21期J01净值相对起点有正峰值且保留至少一半净对数盈利。金为上一期加密净减仓请求。各项只是代理，水另列成交、回收与缺口，标签之间允许同时出现。',response='下一期水、后5期净买额为正、后5期加密贡献为正、后21期有正峰并保留一半、后5期净减仓请求为正。每条关系按源是否出现对比，同一日周市场方向与期初加密有无持仓共8层，层内有两组才比较，按较小组人数加权。水克火用流动性不足作源，土克水用第三仓净回收义务作源。后续活动与当期标志不共用收益期。重复起点仅描述，63/126日连续时间块重抽3000次重算层权。',chain='从确认到下一次同向确认的完整周期内，按时间先后寻找水木火土金水，每次只能消耗一个新时点，但可跳过其他活动。对照固定水首尾、中间四项所有24种排列。同样本内强相关及较长窗口都会提高完成率，不用相生次序倒推状态。另列完整周期三仓贡献。',closure='净对数贡献按日各子仓净收益乘log(1+总收益)/总收益线性归因；全组合各周期精确闭合。周月与日各自有重叠故不得跨尺度累加。')
    p['scoring']='流转关系须主压方向同预期、两段不逆转、全期两档的63与126期95%区间均不跨零；10项联合仍有多重比较风险。完整顺序看相对其他排列的差距。只诊断账户，未测试调仓策略。'
    freeze(flowdir,p)
    Z=dict(np.load(cycle/'states.npz'));ds=Z['ds'];C=dict(np.load(study/'clock.npz'))
    clock=np.array([np.nanmedian(v) if np.isfinite(v).any()else np.nan for v in C['volume']])
    D=np.array([(date.fromisoformat(t)-date.fromisoformat(ds[0])).days for t in ds])
    assert len(clock)==len(ds)
    cycles=data(cycle,'cycles')
    stages=[];record=[];links=[];blocks=[];rows=[];sums=[];activity=[];cohorts=[];trace=[]
    seqs=[(0,*s,0)for s in permutations(range(1,5))]
    for c in cost:
        a,legs=account(c);book=a['book'];nav=a['nav'];o=a['order'];f=a['flow'];tr=a['trace']
        flags,tomorrow=indicator(a,legs,clock)
        s,r=relation_table(c,a,flags,tomorrow,Z,clock);links+=s;blocks+=r
        for i in range(1,len(ds)):
            due=max(0.,tr[i-1,2]-tr[i-1,3])*size
            activity.append(dict(cost=c,day=ds[i],i=i,phase=phase_name(i),volume=clock[i]if np.isfinite(clock[i])else None,
                buy=f[i-1,0,0],reduce=f[i-1,1:,0].sum(),unfilled=o[i-1,1:,0].sum()-f[i-1,1:,0].sum(),need=due,confirmed=min(due,tr[i-1,5]),risk=book[i-1,22],NAV=nav[i]/nav[0],crypto=legs[i-1,0],semi=legs[i-1,1],third=legs[i-1,2],**dict(zip(['water','wood','fire','earth','metal'],map(int,flags[i])))))
        for v in cycles:
            if v['market']=='three':continue
            m=v['market'];t=v['freq'];l,r,h=map(int,[v['l'],v['r'],v['s']]);k=float(v['k'])
            link=legs[l:h].sum(0);delta=np.log(nav[h]/nav[l])
            assert abs(link.sum()-delta)<1.e-9
            issue=o[l:h,1:,0].sum();buyreq=o[l:h,0,0].sum();need=(tr[l:h,2]-tr[l:h,3]).clip(min=0)*size
            early=min(h,l+5)
            row=dict(**v,cost=c,book_return=np.expm1(delta),book_up=nav[r]/nav[l]-1,book_down=nav[h]/nav[r]-1,book_dd=risk(a['cal'][D[l]:D[h]+1])['dd'],
                early=nav[early]/nav[l]-1,book_peak=max(nav[l:r+1])/nav[l]-1,retained=held_earnings(np.log(nav[l:r+1])),
                gold_drop=book[max(0,r-1),8]/size-book[min(r+4,h-1),8]/size,
                lognav=delta,crypto=link[0],semi=link[1],third=link[2],buy=ratio(f[l:h,0,0].sum(),buyreq),sell=ratio(f[l:h,1:,0].sum(),issue),gap=issue-f[l:h,1:,0].sum(),peak_stress=book[l:h,22].max(),
                due=need.sum(),covered=ratio(np.minimum(need,tr[l:h,5]).sum(),need.sum()),reserve=book[l:h,4].mean()/size,gross=book[l:h,8].mean()/size)
            record.append(row)
            if m=='mix'and k==2.:
                for j,seq in enumerate(seqs):
                    hit=sequence(flags[l:h],seq)
                    rows.append(dict(cost=c,phase=v['phase'],freq=t,start=ds[l],end=ds[h],seq=''.join(roles[s0]for s0 in seq),steps=hit,complete=int(hit==6),length=h-l))
        for t,k in product(periods,ks):
            for ph,l,h in spans:
                q=[v for v in record if v['market']=='mix' and v['freq']==t and float(v['k'])==k and v['cost']==c and (ph=='all'or v['phase']==ph)]
                if not q:continue
                sums.append(dict(cost=c,freq=t,k=k,phase=ph,n=len(q),positive=sum(v['book_return']>0 for v in q),upwin=sum(v['book_up']>0 for v in q),downwin=sum(v['book_down']>0 for v in q),
                    median=np.median([v['book_return']for v in q]),median_dd=np.median([v['book_dd']for v in q]),market=np.median([float(v['ret'])for v in q]),
                    **{n:sum(v[n]for v in q)for n in ['crypto','semi','third','lognav']}))
                if k!=2.:continue
                for seq in seqs:
                    name=''.join(roles[s]for s in seq)
                    sel=[v for v in rows if v['seq']==name and v['freq']==t and v['cost']==c and (ph=='all'or v['phase']==ph)]
                    if not sel:continue
                    stages.append(dict(cost=c,phase=ph,freq=t,seq=name,n=len(sel),can_fit=sum(v['length']>=6 for v in sel),complete=sum(v['complete']for v in sel),mean=np.mean([v['steps']for v in sel]),
                       **{f'at{j}':sum(v['steps']>=j for v in sel)for j in range(1,7)}))
        # All dates, no artificial per-cycle reset. Both direction references observed before the subsequent contribution.
        for t in periods:
            x=Z['crypto'+t+'2.0'][:-1,0];y=Z['semi'+t+'2.0'][:-1,0]
            for ph,l,h in spans:
                for j,b in product([-1,1],repeat=2):
                    sel=(x==j)&(y==b)&(np.arange(len(x))>=l)&(np.arange(len(x))<h)
                    if not sel.any():continue
                    a0=legs[sel].sum(0)
                    cohorts.append(dict(cost=c,phase=ph,freq=t,crypto_dir=j,semi_dir=b,n=sum(sel),
                        crypto=a0[0],semi=a0[1],third=a0[2],total=sum(a0),daily=sum(a0)/sum(sel),gross=book[sel,8].mean()/size,risk=book[sel,22].max(),reserve=book[sel,4].mean()/size))
    joint=[]
    for code in edges:
        obs=[t for t in links if t['edge']==code]
        s=obs[0]['expected']
        passed=all(t['lift'] is not None and t['lift']*s>0 for t in obs)
        clear=all(v['lo'] is not None and min(s*v['lo'],s*v['hi'])>0 for v in blocks if v['phase']=='all'and v['edge']==code)
        joint.append(dict(edge=code,both_periods=int(passed),interval=int(clear),passed=int(passed and clear)))
    for n,v in [('daily',activity),('relationships',links),('confidence',blocks),('cycle_book',record),('cycle_totals',sums),('order_trials',rows),('sequences',stages),('regimes',cohorts),('verdict',joint)]:rowsave(flowdir,n+'.csv',v)
    finish(flowdir,dict(cycles=len(record),forward=0));print(verified(flowdir))
if __name__=='__main__':run()
