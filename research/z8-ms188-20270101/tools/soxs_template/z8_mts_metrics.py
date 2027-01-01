"""MS184-187. Comparable paths, exposure attribution and paired calendar windows."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_risk import *
evidence=statsN
trials=anchors+variantsR()if (rounds[3]/'results.json').exists()else []
@lru_cache(52)
def path_at(c,k,use):
    if k.startswith('ref-'):return pair_path(c,k[4:],True)
    return pathM(c,k) if use=='raw' else pair_path(c,k)
def calendar_stats(x,l,r):
    a0=x['cal'][days[l]:days[r]+1]
    dd=1.-a0/np.maximum.accumulate(a0)
    return max(dd),float(np.sqrt(np.mean(dd*dd))),int(sum(dd>=.2))
@lru_cache(None)
def by_window(c,k,use,width):
    v=path_at(c,k,use)
    out=[]
    for i in range(N-width+1):
        j=i+width
        x=v['nav'][i:j+1];fall=max(1-x/np.maximum.accumulate(x))
        growth=x[-1]/x[0];ann=growth**(365.25/(days[j]-days[i]))-1.
        dd,ulcer,num=calendar_stats(v,i,j)
        out.append([growth,ann/fall if fall>1.e-12 else np.nan,dd,ulcer,num])
    return np.array(out)
def check_grid(tab,c,k,b,use):
    for w in (126,252):
        m=by_window(c,k,use,w);u=by_window(c,b,use,w)
        for ph in ('full','pre','post','late','actual'):
            l,r=segments[ph];n=r-l
            for tail in (0,1):
                info=rb.windows(dates[l:r+1],path_at(c,k,use)['nav'][l:r+1],path_at(c,b,use)['nav'][l:r+1],w,bool(tail))
                ix=l+(n%w if tail else 0)
                pp=np.arange(ix,r-w+1,w)
                delta=m[pp]-u[pp]
                assert sum(delta[:,1]>1.e-10)==info['wins']
                tab['windows'].append(dict(key=k,ref=b,cost=c,series=use,phase=ph,width=w,tail=tail,wins=info['wins'],count=info['count'],joint=sum(q['joint'] for q in info['rows']),lower=sum(delta[:,2]<-1.e-10),ties=sum(abs(delta[:,2])<=1.e-10),status=info['status'],remainder=info['remainder']))
            ix=np.arange(l,r-w+1);diff=m[ix]-u[ix]
            tab['roll'].append(dict(key=k,ref=b,cost=c,series=use,phase=ph,width=w,windows=len(ix),lower=int(sum(diff[:,2]<-1.e-10)),deeper=int(sum(diff[:,2]>1.e-10)),same=int(sum(abs(diff[:,2])<=1.e-10)),joint=int(sum((diff[:,0]>=-1.e-10)&(diff[:,2]<-1.e-10))),lessTime=int(sum(diff[:,4]<0)),rmsWin=int(sum(diff[:,3]<-1.e-10)),medianBenefit=-np.median(diff[:,2]),cmWin=sum(diff[:,1]>1.e-10)))
            for off in range(min(w,n-w+1)):
                sample=diff[off::w];count=len(sample)
                tab['offsets'].append(dict(key=k,ref=b,cost=c,series=use,phase=ph,width=w,offset=off,count=count,valid=int(count>=4 and np.isfinite(sample[:,1]).all()),wins=sum(sample[:,1]>1.e-10),better=sum(sample[:,2]<-1.e-10)))
def record(t,k,b,use):
    dlog=[]
    for c in costs:
        x,y=path_at(c,k,use),path_at(c,b,use)
        d=np.diff(np.log(x['nav']/y['nav']));d[abs(d)<1.e-12]=0.;dlog.append(d)
        check_grid(t,c,k,b,use)
        yrs=np.asarray([q[:4]for q in dates[1:]])
        for basis,sets in [('events',[(dates[l],slice(l,r))for l,r in breaks]),('fixed',[(dates[i],slice(i,min(i+63,N)))for i in range(cut,N,63)]),('year',[(year,yrs==year)for year in sorted(set(yrs))])]:
            gains={name:float(sum(d[sl]))for name,sl in sets}
            pos=sorted([u for u in gains.values()if u>0],reverse=True)
            t['concentration'].append(dict(key=k,ref=b,cost=c,series=use,basis=basis,**rb.concentration(gains),remove1=np.expm1(d.sum()-sum(pos[:1])),remove3=np.expm1(d.sum()-sum(pos[:3])),residual=d.sum()-sum(gains.values())))
            for group,gain in gains.items():
                t['events'].append(dict(key=k,ref=b,cost=c,series=use,basis=basis,group=group,relative=np.expm1(gain),without=np.expm1(d.sum()-gain)))
        for ph,(l,r) in segments.items():
            q=metric(x,y,l,r);z0=metric(y,y,l,r)
            t['metrics'].append(dict(key=k,ref=b,cost=c,series=use,phase=ph,start=dates[l],end=dates[r],vol=vol(x,l,r),baseVol=vol(y,l,r),refCM=z0['calmar'],refDD=z0['dd'],refN20=z0['n20'],refD20=z0['d20'],refRMS=calendar_stats(y,l,r)[1],rms=calendar_stats(x,l,r)[1],refCAGR=z0['cagr'],refSortino=z0['sortino'],**q))
        for year in sorted(set(yrs)):
            steps=np.flatnonzero(yrs==year);l=int(steps[0]);r=int(steps[-1]+1)
            a0=calendar_stats(x,l,r);b0=calendar_stats(y,l,r)
            t['annual'].append(dict(key=k,ref=b,cost=c,series=use,year=year,dd=a0[0],other=b0[0],saved=b0[0]-a0[0],relative=np.expm1(sum(d[l:r])),n=r-l))
    diff=np.stack(dlog,axis=1)
    for ph in ('full','pre','post','late'):
        l,r=segments[ph];n=r-l;v=diff[l:r]
        cs=np.vstack([np.zeros(2),np.tile(v,(2,1)).cumsum(0)])
        for width in (63,126):
            gen=np.random.default_rng(162000+width)
            q,rem=divmod(n,width)
            starts=gen.integers(0,n,(5000,q));tail0=gen.integers(0,n,5000)
            draw=np.expm1((cs[starts+width]-cs[starts]).sum(1)+cs[tail0+rem]-cs[tail0])
            for j,c in enumerate(costs):
                low,mid,high=np.quantile(draw[:,j],[.025,.50,.975])
                t['sampling'].append(dict(key=k,ref=b,cost=c,series=use,phase=ph,width=width,low=low,mid=mid,high=high,positive=(draw[:,j]>1.e-10).mean(),joint=(draw.min(1)>1.e-10).mean()))

def source_rows(t,c,k,b,u):
    x,y=path_at(c,k,u),path_at(c,b,u)
    for ph,(l,r)in segments.items():
        a0=x['rows'][l:r];b0=y['rows'][l:r]
        delta=(a0[:,:3]-b0[:,:3]).sum(0)*S
        f=a0[:,4:7].mean(0)/b0[:,4:7].mean(0)
        available=1.-a0[:,7]
        assert 0<=min(available)and max(b0[:,7])<1.
        aligned=available/(1.-b0[:,7])
        core=b0[:,:2].sum(1)*aligned
        gross=(core+b0[:,2])
        locked=core+a0[:,2]
        assert min(locked)>-1. and min(gross)>-1.
        ours=np.prod(1.+a0[:,:3].sum(1))
        t['reserve_pair'].append(dict(cost=c,key=k,ref=b,series=u,phase=ph,meanA=a0[:,7].mean(),meanB=b0[:,7].mean(),reserveDiff=np.mean(abs(a0[:,7]-b0[:,7])),residual=np.max(abs((1.-b0[:,7])*aligned-available)),pairedCore=ours/np.prod(1.+locked)-1.,fixedReserve=ours/np.prod(1.+gross)-1.,actual=ours/np.prod(1.+b0[:,:3].sum(1))-1.))
        residual=np.max(np.abs((b0[:,4:7]*f).mean(0)-a0[:,4:7].mean(0)))
        t['money'].append(dict(key=k,ref=b,cost=c,phase=ph,series=u,coin=delta[0],semiDelta=delta[1],thirdDelta=delta[2],total=sum(delta),residual=residual,**oldb.a.matched(x,y,l,r)))

def leverage(t,c,k):
    x=pathM(c,k);ref=pathM(c,B)
    factor=x['approval'][:,11:13];held=np.abs(x['core']).sum(1)
    goal=np.abs(x['goal']).sum(1)
    base=np.abs(ref['core']).sum(1)
    extra=(factor>1.15000001).any(1)
    ack=x['approval'][:,4]>0.
    raw=x['book'];delta=(x['rows'][cut:,:3]-ref['rows'][cut:,:3])*S
    log=np.diff(np.log(x['nav'][cut:]/ref['nav'][cut:]))
    o=x['order']
    for ph in ('full','design','late','pre','post'):
        i,j=segments[ph];p=slice(max(i-cut,0),j-cut)
        focus=np.flatnonzero(extra[p])
        t['usage'].append(dict(key=k,cost=c,phase=ph,n=len(held[p]),ceiling=spec(k).cap,scale=spec(k).scale,
         first=dates[max(i,cut)+int(focus[0])]if len(focus)else '',count=len(focus),clusters=int(len(focus)>0)+sum(np.diff(focus)>21),
         cOver=sum(factor[p,0]>1.15000001),sOver=sum(factor[p,1]>1.15000001),cmax=max(factor[p,0]),smax=max(factor[p,1]),
         meanHeld=held[p].mean(),maxHeld=max(held[p]),maxTarget=max(goal[p]),meanTarget=goal[p].mean(),
         clipped=ack[p].sum(),exposureGain=(held[p]-base[p]).mean(),above=sum(held[p]>1.),
         fees=raw[p][:,[14,16,17]].sum(),transfer=raw[p,16].sum(),funding=raw[p,15].sum(),
         fill=o[p,:,1].sum()/o[p,:,0].sum(),reduce=o[p,1:,1].sum()/o[p,1:,0].sum()))
        for v,mask in [('crypto',factor[:,0]>1.15000001),('semi',factor[:,1]>1.15000001),('both',(factor>1.15000001).all(1)),('high',extra),('other',~extra)]:
            ds=delta[p][mask[p]];net=ds.sum(1)
            t['effect'].append(dict(cost=c,key=k,phase=ph,part=v,n=len(net),positive=net[net>1.e-6].sum(),negative=net[net< -1.e-6].sum(),net=net.sum(),up=sum(net>1.e-6),down=sum(net< -1.e-6),crypto=ds[:,0].sum(),semi=ds[:,1].sum(),third=ds[:,2].sum(),log=log[p][mask[p]].sum()))
    if k in trials:
        p0=anchors[0]
        for use in ['raw','risk']:
            cur=pair_path(c,k,False,use);orig=pair_path(c,p0,False,use)
            if k in models:
                action=cur['conditional']
                for ph,(l,h) in segments.items():
                    j=max(0,l-cut);i=max(0,h-cut)
                    if j>=i:continue
                    aa=action[j:i]
                    rise=aa[:,10]>1.e-8;drop=aa[:,10]<-1.e-8
                    grant=cur['approval'][j:i,11:13]
                    daysOver=grant.max(1)>1.25000001
                    v0=np.where(daysOver)[0]
                    gains=cur['rows'][cut+j:cut+i,:3]-orig['rows'][cut+j:cut+i,:3]
                    t['activity'].append(dict(key=k,cost=c,series=use,phase=ph,requests=sum(rise),cuts=sum(drop),over=sum(daysOver),maxGrant=grant.max(),episodes=int(len(v0)>0)+sum(np.diff(v0)>21),overCoin=sum(grant[:,0]>1.25000001),overSemi=sum(grant[:,1]>1.25000001),maxP=aa[:,5].max(),cashOver=S*gains[daysOver].sum(),cashElse=S*gains[~daysOver].sum(),maxAtRisk=aa[:,12].max()))
                for i,d0 in enumerate(dates[cut:-1]):
                    w=action[i]
                    t['permissions'].append(dict(key=k,cost=c,series=use,date=d0,baseC=w[0],baseS=w[1],aimC=w[2],aimS=w[3],room=w[4],pressure=w[5],side=w[6],strength=w[7],fade=w[8],difference=w[10],grantC=w[12],grantS=w[13]))
            for ph,(l,h)in segments.items():
                q=metric(cur,orig,l,h);old=metric(orig,orig,l,h)
                t['same'].append(dict(key=k,cost=c,series=use,phase=ph,parent=p0,refCM=old['calmar'],refDD=old['dd'],refCAGR=old['cagr'],**q))
            mm=minutes(c,k,use)
            parts,v=downside(cur,mm)
            hs=pair.sheet(dict(cur,nav=cur['nav'][cut:]),1.5)['fixed']
            r0=cur['approval'][:,11:13].max(1)-1.
            diff=cur['rows'][cut:,:3]-orig['rows'][cut:,:3]
            hits=r0>.250000001
            t['effect25'].append(dict(cost=c,key=k,series=use,parent=p0,cap=spec(k).cap,
                atCap=sum(r0>=spec(k).cap-1.e-8),over=sum(hits),pre=sum(hits[:982]),post=sum(hits[982:]),maxGranted=max(r0),maxHeld=max(abs(cur['core']).sum(1)),
                overCash=diff[hits].sum()*S,otherCash=diff[~hits].sum()*S,coin=sum(diff[:,0])*S,semi=sum(diff[:,1])*S,third=sum(diff[:,2])*S,
                peak=max(v),day=dates[cut+int(v.argmax())],hits=sum(v>=1.),severe=sum(hs>=1.)))
    for i,row in enumerate(factor):
        t['leverage'].append(dict(cost=c,key=k,day=dates[cut+i],crypto=row[0],semi=row[1],held=held[i],base=base[i],goal=goal[i],refusal=int(ack[i]),extra=int(extra[i]),cash=delta[i].sum(),log=log[i]))
def run():
    if check(evidence):return
    assert all(check(p) for p in rounds)
    allpairs=[(k,B,'raw')for k in ctrl+trials]+[(k,'ref-'+k,'risk')for k in [P,*trials]]+[(k,P,mode)for k in trials for mode in ('raw','risk')]
    freeze(evidence,'187-metrics',[planN,*rounds],dict(pairs=allpairs,selected=subject(),note='按日同预留对照用对照的双核每单位可用现金净收益乘候选当日可用份额，第三仓分别保留对照或相同候选现金贡献，保留误差。仅归因不替代重放。对照以 ref-候选编号 区分配平后的正式版。等名义按各仓平均名义缩放分仓净贡献，记录残差。事后按单核心实际增强批准超过旧15%时的次期分组，含资金反馈，非独立归因。'))
    try:
        t=defaultdict(list)
        for k,b,u in allpairs:
            record(t,k,b,u)
            if k in trials:
                for c in costs:source_rows(t,c,k,b,u)
        for c in costs:
            for k in [B,P,*trials]:leverage(t,c,k)
        groups=defaultdict(list)
        for row in t['offsets']:
            if row['valid']:groups[tuple(row[a0]for a0 in ['key','ref','series','phase','width','offset'])].append(row)
        stats0=defaultdict(list)
        for code,rows in groups.items():
            assert len(rows)==2
            stats0[code[:-1]].append(min(row['wins']/row['count'] for row in rows))
        for (k,b,u,ph,w),values in stats0.items():t['anchors'].append(dict(key=k,ref=b,series=u,phase=ph,width=w,count=len(values),both=sum(a0>=.6 for a0 in values),rate=np.mean(np.array(values)>=.6)))
        for c in costs:
            for k,u in dict.fromkeys([(k,u)for k,b,u in allpairs]+[(b,u)for k,b,u in allpairs]):
                x=path_at(c,k,u)
                np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
                np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-10)
                for i,d in enumerate(dates):t['nav'].append(dict(cost=c,key=k,series=u,i=i,day=d,nav=x['nav'][i]))
                for i,v in enumerate(x['cal']):t['calendar'].append(dict(cost=c,key=k,series=u,i=i,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),nav=v))
        for name,rr in t.items():save(evidence,name,rr)
        end(evidence,'仅按冻结入选复核。',selected=subject())
    except Exception as err:failed(evidence,err);raise
if __name__=='__main__':run()