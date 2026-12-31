"""MS158–162. Paired time windows, block tests and calendar drawdowns."""
from .z8_mtl_run import *
from itertools import product
@lru_cache(44)
def path_at(c,k,use='risk'):
    if k in mainkeys:return read_fixed(c,k,use)
    if k=='158Equal':return load(may/(c+'-equal.npz'))
    if k.startswith('157D'):return load(priorProbe.probeDir/(c+'-'+k+'.npz'))
    return load(may/f'{c}-{k}-{use}.npz')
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
def run():
    if check(comparison):return
    assert check(protocol)and check(may)
    allpairs=[('157T',b,how)for how in ['raw','risk']for b in ['129E','157E','E']]
    allpairs+=[(k,b,'risk')for k in ('158D12','158Month') for b in ('129E','157E','E','158Equal')]
    allpairs+=[('157T','158Equal','risk'),('158D12','157D12','risk'),('157T','157D12','risk')]
    freeze(comparison,'158-periods',[protocol,may],dict(pairs=allpairs,purpose='共同收盘 Calmar、自然日回撤及水下均方根、年内重置和126/252期全偏移，重叠窗口不当独立样本，配对循环块只诊断净收益。'))
    try:
        t=defaultdict(list)
        for k,b,u in allpairs:record(t,k,b,u)
        groups=defaultdict(list)
        for row in t['offsets']:
            if row['valid']:groups[tuple(row[a0]for a0 in ['key','ref','series','phase','width','offset'])].append(row)
        stats0=defaultdict(list)
        for code,rows in groups.items():
            assert len(rows)==2
            stats0[code[:-1]].append(min(row['wins']/row['count'] for row in rows))
        for (k,b,u,ph,w),values in stats0.items():t['anchors'].append(dict(key=k,ref=b,series=u,phase=ph,width=w,count=len(values),both=sum(a0>=.6 for a0 in values),rate=np.mean(np.array(values)>=.6)))
        for c in costs:
            for k in [*mainkeys,*switches,'158Equal','157D1','157D2','157D12']:
                for u in (['risk']if k=='158Equal'or k.startswith('157D')else['raw','risk']):
                    x=path_at(c,k,u)
                    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
                    np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-10)
                    for i,d in enumerate(dates):t['nav'].append(dict(cost=c,key=k,series=u,i=i,day=d,nav=x['nav'][i]))
                    for i,v in enumerate(x['cal']):t['calendar'].append(dict(cost=c,key=k,series=u,i=i,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),nav=v))
        for name,rr in t.items():save(comparison,name,rr)
        end(comparison,'滚动窗口只描述覆盖率。每种对齐不足四窗时不计通过。',selected='157T')
    except Exception as err:failed(comparison,err);raise
if __name__=='__main__':run()
