"""WX15. Market clocks, confirmed directional changes and complete cycles. Research only."""
from .z8_wx01_ledger import *
from . import z8_wx02_cycle as old,z8_j38_cycles as clocks,z8_wx13_market as prices13,z8_wx11_reserve as ledger
from .z8_wx03_review_r2 import ratio,risk
from collections import defaultdict
from itertools import product
cycle=R/'z8-wx15-cycles_20261226'
power=R/'z8-wx16-potential_20261226'
flowdir=R/'z8-wx17-flow_20261226'
targets=['crypto','semi','mix','three']
labels={'crypto':'加密篮子','semi':'半导体','mix':'双核心合成','three':'固定三币'}
ks=[2.,1.5,2.5]
periods=['D','W','M']
length=dict(D=63,W=13,M=6)
def phase_name(i):return 'pre'if i<982 else 'post'
def range_name(l,r):return 'pre'if r<=982 else ('post'if l>=982 else 'cross')
def timeline(x,n,k):
    # Once an extreme is set, freeze the level required for its reversal.
    hist=np.lib.stride_tricks.sliding_window_view(np.diff(x),n).std(axis=1,ddof=1)
    sig=np.r_[np.full(n,np.nan),hist]
    hi=lo=n;u=0;born=n;events=[]
    result=np.zeros((len(x),7))
    for i in range(n,len(x)):
        if x[i]>=x[hi]:hi=i
        if x[i]<=x[lo]:lo=i
        prev=u
        if u<=0 and x[i]>x[lo] and x[i]-x[lo]>=k*sig[lo]:
            u=1;anchor=lo;hi=i
        elif u>=0 and x[i]<x[hi] and x[hi]-x[i]>=k*sig[hi]:
            u=-1;anchor=hi;lo=i
        if prev!=u:
            born=i
            events.append((i,u,anchor,float(k*sig[anchor])))
        if u:
            e=hi if u==1 else lo
            result[i]=u,i-born,(x[i]-x[born])/max(sig[born],1.e-10),(x[i]-x[e])/max(sig[e],1.e-10),x[anchor],e,anchor
    return result,events
def periodkey(d,p):
    t=date.fromisoformat(str(d))
    return t.isocalendar()[:2] if p=='W'else(t.year,t.month)
def streams():
    ds,tapes,files=clocks.clocks()
    p=read_json(clocks.cycle_dir/'protocol.json')
    for path0,h in files.items():
        assert digest(path0)==h and p['data_visibility']['etf'][path0.name]==h
    assert digest(st.diagnostic.prices)==p['data_visibility']['crypto']
    d0,v,start=old.market()
    assert d0==ds
    with np.load(study/'clock.npz')as c:
        np.testing.assert_allclose(v[:,start:],c['price'],atol=1.e-12)
    cs,x,ix=tapes[0,'D'];ed,ey,iy=tapes[1,'D']
    # The alternative shares the pre-inclusion history; never backfill the new coin.
    P=st.diagnostic.load();z=np.array([np.log([P[s][str(d)]for s in st.diagnostic.syms[:3]]).mean()for d in cs])
    fixed_three=z-z[0]
    np.testing.assert_allclose(fixed_three[:ix[982]+1],x[:ix[982]+1],atol=1.e-10)
    cc=np.searchsorted(cs,ed[1:],side='right')-1
    cc=cc.copy();cc[start:]=ix
    NY=clocks.du.u.official.x.PH.F.schedule('2020-10-05',ds[-1])
    dc=np.array([str(d)if NY[str(d)][1]>=clocks.du.u.official.x.r.closes(str(d))else str(date.fromisoformat(str(d))-timedelta(days=1))for d in ed[1:]])
    cc=np.searchsorted(cs,dc,side='right')-1
    assert np.array_equal(cc[start:],ix)
    dset={}
    for name,values in zip(targets,[*v,fixed_three[cc]]):
        dset[name,'D']=(np.array(ed[1:]),values,np.arange(start,start+len(ds)))
    for per in ['W','M']:
        xc,pc,lc=tapes[0,per];xs,ps,ls=tapes[1,per]
        dset['crypto',per]=xc,pc,lc;dset['semi',per]=xs,ps,ls
        dset['three',per]=xc,fixed_three[np.searchsorted(cs,xc)],lc
        a={periodkey(d,per):i for i,d in enumerate(xc)};b={periodkey(d,per):i for i,d in enumerate(xs)}
        keys=sorted(set(a)&set(b))
        ic=np.array([a[t]for t in keys]);ib=np.array([b[t]for t in keys])
        # Both clocks must have completed the same ISO week or calendar month.
        loc=np.minimum(np.searchsorted(ic,lc,side='right'),np.searchsorted(ib,ls,side='right'))-1
        dset['mix',per]=np.array([max(xc[i],xs[j])for i,j in zip(ic,ib)]),(pc[ic]+ps[ib])/2,loc
        assert np.all(ic[loc]<=lc)and np.all(ib[loc]<=ls)
    return ds,dset
def protocol():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(study/'protocol.json')
    return dict(strategy_id='Z8.WX15-cycle',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=size,costs=p['costs'],windows=p['windows'],
        variants={f'Z8.WX15-{m}-{t}-{k}@1.0.0':dict(market=m,freq=t,k=k)for m,t,k in product(targets,periods,ks)},
        data_visibility=dict(sources={a.name:verified(a)for a in [study,folder,clocks.cycle_dir,prices13.market,ledger.out]},script=digest(Path(__file__)),etf=read_json(clocks.cycle_dir/'protocol.json')['data_visibility']['etf']),
        parameters=dict(spans=spans,markets=labels,frequency=periods,vol_lookback=length,k=ks,
          cycle='复用WX02实际双核心与分仓价格，固定三币另列。D用当时可见的共同日收盘，W按各自已完成周末，M按各自已完成月末，合成周月取双方都完成的同一周月。每出现新极值，以当时已完成的63日、13周、6月对数收益样本标准差冻结反转门槛。反向走满两倍后确认，1.5及2.5作为粗尺度稳定性核对。左端前史用于预热，未结束的右端单列，转折日与确认日分离，禁止用未来峰谷当作当日信号。',
          anchor='从已确认向上到已确认向下再到下一次已确认向上为一个完整的决策周期。实际谷峰时点只作事后评价，按确认日可见时钟计算持续期与组合归因。跨入篮的周期计入整体且不归入任一子段。先统计每段和多层周期冲突，不以收益选阈值。',
          next='WX16在扩展和滚动历史之外评估双向剩余空间及修复与趋势延续，WX17只读正式J01按流动性、参与、增值、沉淀和收缩的可见事件复核。五行可同时出现，允许中断和跳转。'),
        execution='研究测量，不新增或改动任何交易方案。正式J01逐日主压账本独立封存，原共同日决策，交易与状态无新增读写。加密以已完成UTC20日线为准，HYPE在2025-09-05收盘后计收益。第三仓不取得独立固定本金。',
        scoring='完整周期和可见转折覆盖优先。按市场和HYPE前后分列。保留失败修复、未结束与跨界样本；不得把日级同一行情重复视为独立事件。仅基础研究，无独立前瞻与晋级。')
def run():
    cycle.mkdir(exist_ok=True)
    freeze(cycle,protocol());ds,tape=streams()
    daily=[];legs=[];cycles=[];ages=[];stocks=[];tails=[];summary=[];states={}
    for name,t in product(targets,periods):
        dates,x,idx=tape[name,t];dates=dates.astype(str)
        assert len(ds)==len(idx) and idx.min()>=length[t] and np.all(dates[idx]<=np.array(ds))
        assert np.all((np.diff(idx)>=0)&(np.diff(idx)<=1))
        states[name+t]=x[idx];states[name+t+'cut']=dates[idx]
        for k in ks:
            h,events=timeline(x,length[t],k)
            for end in np.unique(idx[[0,252,504,981,982,1150,-1]]):
                hx,ev=timeline(x[:end+1],length[t],k)
                np.testing.assert_allclose(hx,h[:end+1]);assert ev==[q for q in events if q[0]<=end]
            arr=h[idx];states[name+t+str(k)]=arr
            tag=dict(market=name,freq=t,k=k)
            converted=[]
            for j,(position,direction,pivot,barrier)in enumerate(events):
                i=int(np.searchsorted(idx,position))
                if i>=len(ds)or position<idx[0]:continue
                if position==idx[0] and dates[position]<ds[0]:continue
                side='up'if direction==1 else 'down'
                item=dict(**tag,idx=i,day=ds[i],close=dates[position],pivot=dates[pivot],direction=side,anchor=position,extreme=pivot,threshold=barrier,lag=position-pivot,
                    gap=np.expm1(x[position]-x[pivot]),phase=phase_name(i))
                converted.append(item)
                legs.append(item)
            z=tape[name,'D'][1][tape[name,'D'][2]]
            for j in range(len(converted)-2):
                a,b,c=converted[j:j+3]
                if a['direction']!='up':continue
                l,r,s=[v['idx']for v in (a,b,c)];p,q,d=[v['extreme']for v in (a,b,c)]
                assert l<r<s and p<q<d
                obs=z[l:s+1];high=np.max(obs)
                cycles.append(dict(**tag,phase=range_name(l,s),start=ds[l],top=ds[r],end=ds[s],l=l,r=r,s=s,
                    trough=dates[p],peak=dates[q],bottom=dates[d],left_warm=int(dates[p]<ds[0]),length=s-l,rise=r-l,fall=s-r,days=(date.fromisoformat(ds[s])-date.fromisoformat(ds[l])).days,
                    upbars=q-p,downbars=d-q,actual_up=np.expm1(x[q]-x[p]),actual_down=np.expm1(x[d]-x[q]),up_lag=a['lag'],down_lag=b['lag'],
                    confirmed_up=np.expm1(z[r]-z[l]),confirmed_down=np.expm1(z[s]-z[r]),ret=np.expm1(z[s]-z[l]),upside=np.expm1(high-z[l]),downside=-np.expm1(min(obs)-z[l]),dd=max(-np.expm1(obs-np.maximum.accumulate(obs)))))
            if converted:
                last=converted[-1]
                tails.append(dict(**tag,last=last['day'],cut=ds[-1],direction=last['direction'],market_end=dates[idx[-1]],sessions=len(ds)-1-last['idx'],change=np.expm1(z[-1]-z[last['idx']])))
            this=[a for a in cycles if a['market']==name and a['freq']==t and a['k']==k]
            for ph,l,r in spans:
                sel=[a for a in this if ph=='all'or a['phase']==ph]
                agg=dict(**tag,phase=ph,n=len(sel),turns=sum(l<=v['idx']<r for v in converted),cross=sum(a['phase']=='cross' for a in this)if ph=='all'else 0)
                for key in ['length','rise','fall','upbars','downbars','actual_up','actual_down','up_lag','down_lag','confirmed_up','confirmed_down','ret','dd']:
                    agg[key]=np.median([a[key]for a in sel])if sel else None
                summary.append(agg)
    for name in targets:
        for i,d in enumerate(ds):
            row=dict(market=name,i=i,day=d,phase=phase_name(i),value=states[name+'D'][i])
            for t in periods:
                x=states[name+t+'2.0'][i]
                row[t]=int(x[0]);row[t+'age']=int(x[1]);row[t+'cut']=states[name+t+'cut'][i]
            daily.append(row)
    for n,v in [('timeline',daily),('turns',legs),('cycles',cycles),('right',tails),('summary',summary)]:rowsave(cycle,n+'.csv',v)
    store(cycle/'states.npz',ds=ds,**states)
    finish(cycle,dict(complete=len(cycles),entries=len(legs),forward=0));print(verified(cycle))
if __name__=='__main__':run()
