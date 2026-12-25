"""J37: trace the interactions in the frozen J01 book without generating new trade signals."""
from .z8_j33_factorial import *
from . import z8_j32_scan_r2 as scan,z8_j33_factorial as fac,z8_j01_official as official
from datetime import date
path=root.with_name('z8-j37-wuxing_20261225')
def ratio(x,y):
    return float(x/y) if y else None
def chunks(mask):
    return np.flatnonzero(np.diff(np.r_[0,np.asarray(mask,int),0])).reshape(-1,2).tolist()
def plan():
    assert official.configuration()['strategy']==j1
    idx=inputs();ds,X,hashes=panel0()
    support=[]
    for c in cost:
        a=books(idx,size,c,j1);b=a['book'];v=b[:,23:].max(1)>1+1.e-10
        for l,h in chunks(v):support.append(dict(cost=c,kind='boost',day=ds[l],end=ds[h]))
        for j,s in enumerate(coins):
            held=a['hold'][:,j,0]>1.e-7
            for l,h in chunks(held):
                support.append(dict(cost=c,kind=s,day=ds[l],end=ds[h],ranks={str(n):int(indicators(X,n)[l,j]>0)for n in (10,21,42)}))
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J37-wuxing',strategy_version='0.1.0',capital=size,baseline=j1,controls=list(keys33.values()),variants=['Z8.J37-cycle@0.1.0','Z8.J37-inventory@0.1.0'],
        data_visibility=dict(source={q.name:verified(q)for q in [root,out,runpath,ablation,report]},registration=sha0(),prices=hashes,
           code={Path(f).name:digest(Path(f))for f in [__file__,scan.__file__,fac.__file__]}),
        parameters=dict(support=support,calendar=[ds[0],ds[982],ds[-1]],lookback=[10,21,42],events=groups(),coin_epsilon_usd=1.e-7),
        scoring='五行关系的历史观察。假设木生火、火生土、土生金、金生水、水生木在同一轮可辨认。若增强集中少数轮次、盈利留存差、退仓后长期未能接上新机会，保留反证。主问题为整轮结果，非预测，未改变任何信号、参数及报价，非晋升检验。交流只用已封存双成本。独立前瞻零。',
        execution='J01每个共同收盘后固定本金7.5万U，净收益指数复合，库存不断。组合以351倍率任一高于1的连续段为单位，结束后再跟踪到下一次增强。比较与两侧关闭的连续账本；全期相对对数贡献可加，单段不是独立撤销。币种按前次收盘为空、本次持仓持续到首次收盘为零分组。左截断和右未平排除，跨阶段按开始日计一次。用前期已完成趋势分组，不将事后峰值作为信号。')
    return p
def sha0():return digest(official.ACTIVE)
def run():
    path.mkdir(exist_ok=True)
    freeze(path,plan())
    ds,X,_=panel0();N=len(ds)-1;idx=inputs()
    ref=data(ablation,'index')
    with np.load(ablation/'paths.npz') as f:curve=f['nav'];pieces=f['legs']
    cycles=[];holdings=[];sleeves0=[];outcomes=[];summary=[];close_records=[];daily=[]
    for c in cost:
        z=books(idx,size,c,j1);v=sample(c,idx)
        b=z['book'];held=z['hold'];o=z['order']
        ix={q['mode']:i for i,q in enumerate(ref)if q['cost']==c and q['scenario']=='normal'}
        yp=curve[ix['both']];np.testing.assert_array_equal(yp,z['nav'])
        np.testing.assert_allclose(pieces[ix['both']],b[:,1:4],atol=1.e-7)
        comp=curve[ix['none']]
        d=np.diff(np.log(yp/comp));g=b[:,0]-pieces[ix['none']].sum(1)
        hot=b[:,23:25].max(1)>1+1.e-10
        assert np.array_equal(hot,v['boost'])
        blocks0=chunks(hot)
        for i,(l,h) in enumerate(blocks0):
            r=blocks0[i+1][0]if i+1<len(blocks0)else N
            flow=np.r_[0.,np.cumsum(b[l:h,0])]
            fire=np.r_[0.,np.cumsum(g[l:h])]
            j=l+np.argmax(flow)
            cycles.append(dict(cost=c,num=i+1,phase='pre' if l<982 else 'post',signal=ds[l],end=ds[h],next_start=ds[r],days=h-l,
                crossed=int(l<982<h),left=int(l==0),right=int(h==N),gap=r-h,wood=v['trend'][l],fast=v['fast'][l],up=int(v['trend'][l]>0),ready=int(l>=21),
                risk0=v['risk'][l],risk_max=max(v['risk'][l:h]),boost_crypto=max(b[l:h,24]),boost_v7=max(b[l:h,23]),
                cash=flow[-1],peak=flow.max(),peak_date=ds[j],giveback=flow.max()-flow[-1],extra_cash=fire[-1],peak_extra=fire.max(),
                log_on=d[l:h].sum(),log_after=d[h:r].sum(),total_rel=np.expm1(d[l:r].sum()),active_rel=np.expm1(d[l:h].sum()),
                request_blocked=sum(b[l:h,18]),incomplete=sum(b[l:h,21]),third_after=sum(b[h:r,4]>1.e-7),third_used=b[h:r,5].sum()/size,
                idle_lock=b[h:r,9].sum()/size,third_cash=b[h:r,3].sum(),next_trend=v['trend'][r]if r<N else None))
        assert abs(sum(t['log_on']+t['log_after']for t in cycles if t['cost']==c)+d[:blocks0[0][0]].sum()-sum(d))<1.e-9
        for name,l,h in spans:
            mask=np.arange(N);phase=(mask>=l)&(mask<h)
            for state0,flag in [('all',phase),('fire',phase&hot),('cool',phase&~hot),('fire_positive',phase&hot&(v['trend']>0)),('fire_other',phase&hot&(v['trend']<=0)),('carry',phase&hot&(b[:,4]>1.e-7))]:
                if not flag.any():continue
                s=np.where(flag)[0]
                sleeves0.append(dict(cost=c,phase=name,tag=state0,days=len(s),runs=len(chunks(flag)),log_delta=d[s].sum(),cash_delta=g[s].sum(),cash=sum(b[s,0]),third=sum(b[s,3]),peak_pressure=max(v['risk'][s]),pressure_limits=sum(b[s,18]),third_reserve=b[s,4].mean()/size,third_use=b[s,5].mean()/size))
        for t in range(N):
            daily.append(dict(cost=c,start=ds[t],end=ds[t+1],trend=v['trend'][t],fast=v['fast'][t],fire=int(hot[t]),risk=v['risk'][t],extra_cash=g[t],extra_log=d[t],block=b[t,18],boost_limit=b[t,21],third_lock=b[t,4],third_mark=b[t,5],cash=b[t,0],crypto_sell=o[t,:,1:,0].sum(),crypto_fill=o[t,:,1:,1].sum(),stale=held[t,:,4].sum()))
        for j,symbol in enumerate(coins):
            stock=held[:,j,0];live=stock>1.e-7;net=held[:,j,11]
            prior=np.r_[False,live[:-1]]
            solo=(~prior)&(~live)&(abs(net)>1.e-8)
            episodes=sorted(chunks(live)+[[int(i),int(i)] for i in np.flatnonzero(solo)])
            for t in np.flatnonzero(o[:,j,2,0]>0):
                a=o[t,j,2]
                close_records.append(dict(cost=c,symbol=symbol,signal=ds[t],mark_day=ds[t+1],requested=a[0],filled=a[1],expired=a[3],stock=stock[t],after_mark=-held[t,j,5],flat=int(not live[t]),pressure=v['risk'][t],hot=int(hot[t])))
            for ordinal,(l,h) in enumerate(episodes):
                end=min(N,h+1);r=episodes[ordinal+1][0]if ordinal+1<len(episodes)else N
                assert end<=r
                p=np.r_[0.,np.cumsum(net[l:end])];peak=p.max();peakday=ds[l+np.argmax(p)]
                goal=np.flatnonzero((held[l:end,j,1]<1.e-7)&prior[l:end])
                exits=np.flatnonzero(o[l:end,j,2,0]>0)
                sells=np.flatnonzero(o[l:end,j,1:,0].sum(1)>0)
                entry=np.flatnonzero(held[end:r+1,j,1]>1.e-7)if r<N else []
                full=l>0 and h<N and h>l
                row=dict(cost=c,symbol=symbol,i=ordinal+1,phase='pre'if l<982 else 'post',start=ds[l],first_mark=ds[l+1],end=ds[end],
                     complete=int(full),left=int(l==0),open=int(h==N),same_day=int(l==h),cross=int(l<982<end),days=end-l,
                     **{'momentum'+str(span):indicators(X,span)[l,j]if l>=span else None for span in (10,21,42)},
                     held0=stock[l],maximum=stock[l:end].max(),added=int((o[l+1:end,j,0,1]>1.e-7).any()),
                     enabled=int(max(b[l:end,24])>1+1.e-10),peak=peak,peak_day=peakday,net=p[-1],giveback=peak-p[-1],positive=int(p[-1]>0),
                     keep=ratio(max(p[-1],0),peak),first_sell=ds[l+sells[0]]if len(sells)else '',
                     first_exit=ds[l+exits[0]]if len(exits)else '',exit_wait=h-l-exits[0]if len(exits)and h<N else None,
                     exit_request=o[l:end,j,2,0].sum(),exit_filled=o[l:end,j,2,1].sum(),zero_gap=held[l:end,j,4].max(),
                     next_signal=ds[r]if r<N else '',flat_periods=r-end if r<N else None,
                     entry_wait=r-end-entry[0] if len(entry)else None)
                holdings.append(row)
            np.testing.assert_allclose(sum(r['net']for r in holdings if r['symbol']==symbol and r['cost']==c),net.sum(),rtol=0,atol=1.e-6)
        for name,l,r in spans:
            for symbol in ['ALL',*coins]:
                rows=[v0 for v0 in holdings if v0['cost']==c and v0['complete']and (symbol=='ALL'or v0['symbol']==symbol)and(name=='all'or name==v0['phase'])]
                for n in (10,21,42):
                    for side in ['all','positive','other']:
                        q=[x for x in rows if side=='all'or (x['momentum'+str(n)] is not None and (x['momentum'+str(n)]>0)==(side=='positive'))]
                        if not q:continue
                        cash=np.array([x['net']for x in q]);pos=cash[cash>0];neg=-cash[cash<0]
                        waits=[x['entry_wait']for x in q if x['entry_wait']is not None]
                        summary.append(dict(cost=c,phase=name,asset=symbol,span=n,group=side,count=len(q),winners=len(pos),win=len(pos)/len(q),payoff=ratio(pos.mean(),neg.mean())if len(pos)and len(neg)else None,
                        net=sum(cash),median=np.median(cash),peak=sum(x['peak']for x in q),keep=ratio(sum(pos),sum(x['peak']for x in q)),
                        positive_rounds=sum(x['peak']>0 for x in q),to_loss=sum(x['peak']>0 and x['net']<0 for x in q),added=sum(x['added']for x in q),top3=ratio(sum(sorted(pos)[-3:]),sum(pos)),
                        ex3=sum(cash)-sum(sorted(pos)[-3:]),lagged=sum(x>0 for x in waits),reentries=len(waits)))
        for name,l,r in spans:
            for side in ['all','positive','other']:
                u=[x for x in cycles if x['cost']==c and (name=='all'or name==x['phase'])and (side=='all'or (x['ready']and (x['wood']>0)==(side=='positive')))]
                if not u:continue
                p=np.array([x['extra_cash']for x in u]);pos=p[p>0]
                outcomes.append(dict(cost=c,phase=name,group=side,n=len(p),wins=sum(p>0),median=np.median(p),sum=sum(p),ex3=sum(p)-sum(sorted(pos)[-3:]),top3=ratio(sum(sorted(pos)[-3:]),sum(pos)),giveback=sum(x['peak_extra']-x['extra_cash']for x in u)))
    for n,rs in [('fire',cycles),('routes',sleeves0),('rounds',holdings),('exits',close_records),('round_stats',summary),('boost_stats',outcomes),('daily',daily)]:rowsave(path,n+'.csv',rs)
    finish(path,dict(level='retrospective',forward=0,n=[len(cycles),len(holdings),len(close_records)]))
    print(verified(path))
if __name__=='__main__':run()
