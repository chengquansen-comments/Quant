"""JF33-38 paired timing attribution. No new trading candidates."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from .z8_jf33_run import *
detail=root.with_name('z8-jf38-effects_20261226')
def run():
    detail.mkdir(exist_ok=True)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    ctl={v[0]:k for k,v in specs.items()if k not in primary and k not in sum(neighbors.values(),[])}
    fixed=ctl['steps'];special=primary[1];supply=primary[2]
    eligible=set()
    for c in cost:
        with np.load(inp/(c+'.npz'))as a:
            gap=z['actions'][ix[c,special],:,:,3]
            delta=a['pending'][allkeys.index(fixed),:-1]-a['pending'][allkeys.index(special),:-1]
            eligible.update(np.flatnonzero((gap*delta).sum(1)>1.e-8).tolist())
    periods=[]
    for t in sorted(eligible):
        if not periods or t-periods[-1][1]>5:periods.append([t,t])
        else:periods[-1][1]=t
    matches=[primary[i]for i in (1,2,4)]
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JF38-effects',variants={f'Z8.JF34-revoke{i+1}@0.1.0':v for i,v in enumerate(periods)}|{f'{k[:7]}-dose@0.1.0':k for k in matches},
        scoring='事后归因。按相同实际库存计算增加目标的释放日，将相距不超过5个共同期的日期合并成轮，逐轮撤回JF34的提前释放，改用固定分步，保留后续真实模拟成交。按两段各自实际平均加密敞口，对照等比例调整J01加密目标，均值比反推最多3次，偏差大于权益0.1点不认作匹配。跨基线移植和逐腿净现金只作归因。',
        data_visibility=dict(paths=verified(runpath),signal=verified(inp),code=digest(Path(__file__))))
    freeze(detail,p);boot(state());print('groups',periods,flush=True)
    summary=[];events=[];legs=[];release=[];matched=[];step=[];traces=[];nav=[];cal=[];timing=[]
    for c in cost:
        arr=arrays(c);orig=ix[c,j1];ids=allkeys+attr
        for k in allkeys+attr:
            i=ix[c,k];s=z['actions'][i]
            np.testing.assert_allclose(s[1:,:,1],z['hold'][i,:-1],rtol=0,atol=1.e-6)
            np.testing.assert_allclose(s[:,:,0]-s[:,:,2],s[:,:,3]-s[:,:,4]+s[:,:,5],atol=1.e-7)
            assert min((s[:,:,0]-s[:,:,2]).ravel())>=-1.e-8
            assert np.max(abs(s[:hstart,3,:]))<1.e-8
            if k in (j1,up):np.testing.assert_allclose(s[:,:,0],s[:,:,2])
            if k in (special,fixed):assert s[:,:,5].max()<1.e-8
            if k in probe:
                delta=(arr['pending'][ids.index(fixed),:-1]-arr['pending'][ids.index(k),:-1])*s[:,:,3] if k in (special,primary[4])else np.zeros(s.shape[:2])
                for phase,l,h in spans:
                    a=s[l:h];r=delta[l:h];cut=a[:,:,5];hold=a[:,:,3]-a[:,:,4]
                    summary.append(dict(key=k,cost=c,phase=phase,reduce_days=sum(cut.sum(1)>1.e-8),reduce=cut.sum(),
                        defer_days=sum(hold.sum(1)>1.e-8),defer=hold.sum(),release_days=sum(r.sum(1)>1.e-8),release=r.sum()))
                for t,j in zip(*np.where((s[:,:,0]-s[:,:,2]>1.e-8)|(delta>1.e-8))):
                    release.append(dict(key=k,cost=c,day=ds[t],coin=coins[j],prior=s[t,j,1],wanted=s[t,j,0],new=s[t,j,2],cut=s[t,j,5],defer=s[t,j,3]-s[t,j,4],faster=delta[t,j]))
        for k,ref in [(t,j1)for t in new]+[(paired[t],up)for t in primary]+[(special,fixed),(supply,ctl['netonly']),(primary[4],ctl['slow']),(primary[4],supply),(primary[5],primary[4]),(primary[3],primary[4]),(primary[0],fixed)]:
            i,j=ix[c,k],ix[c,ref]
            for ph,l,h in spans:
                v,r=z['nav'][[i,j],l:h+1];a=z['book'][i,l:h]-z['book'][j,l:h]
                parts=(z['coinp'][i,l:h]-z['coinp'][j,l:h]).sum(0)
                np.testing.assert_allclose(parts.sum(),a[:,1].sum(),atol=1.e-6)
                legs.append(dict(key=k,ref=ref,phase=ph,cost=c,relative=(v[-1]/v[0])/(r[-1]/r[0])-1,cash=a[:,0].sum(),crypto=a[:,1].sum(),v7=a[:,2].sum(),third=a[:,3].sum(),
                     changed=sum(np.max(abs(z['actions'][i,l:h,:,2]-z['actions'][j,l:h,:,2]),axis=1)>1.e-6),fees=a[:,14].sum(),**dict(zip(coins,parts))))
        y,r=[z['nav'][ix[c,v]]for v in [special,fixed]]
        for l,h in periods:
            v=engine(c,special,schedule={l:fixed,h+1:special})
            np.testing.assert_allclose(v.nav[:l+1],y[:l+1],atol=1.e-8,rtol=1.e-10)
            events.append(dict(cost=c,start=ds[l],end=ds[h],base=y[-1]/r[-1]-1,removed=v.nav[-1]/r[-1]-1,impact=y[-1]/v.nav[-1]-1))
            traces.append(v.nav)
        for k in matches:
            i=ix[c,k];avg=lambda b:np.array([b[l:h,6].mean()/size for _,l,h in spans[1:]])
            goal=np.minimum(avg(z['book'][i]),avg(z['book'][orig]))
            paths=[]
            for v in (k,j1):
                j=ix[c,v];x=z['nav'][j];b=z['book'][j];d=z['cal'][j]
                rate=goal/avg(b);temp=dict(arr,lim=arr['lim'].copy());loc=ids.index(v)
                if min(rate)<1.-1.e-10:
                    for n in range(3):
                        for q,(_,l,h)in enumerate(spans[1:]):temp['lim'][loc,l:h]=arr['lim'][loc,l:h]*rate[q]
                        res=locally(engine,arrays=lambda c:temp)(c,v)
                        x=res.nav;d=res.calendar;b=diagnostics(res,c,size)['book'];got=avg(b)
                        step.append(dict(key=k,leg=v,cost=c,iteration=n+1,before=rate[0],after=rate[1],pre_gap=got[0]-goal[0],post_gap=got[1]-goal[1]))
                        rate=np.clip(rate*goal/got,0,1)
                paths.append((x,b));nav.append(x);cal.append(d)
            (v,b),(ref,q)=paths
            for ph,l,h in spans:
                gap=(b[l:h,6]-q[l:h,6]).mean()/size
                matched.append(dict(cost=c,key=k,phase=ph,gap=gap,ok=int(abs(gap)<=.001),relative=v[h]/v[l]/(ref[h]/ref[l])-1,calmar=gate.engine.nav_stats(v[l:h+1],ds[l:h+1])['calmar']-gate.engine.nav_stats(ref[l:h+1],ds[l:h+1])['calmar']))
            print(c,k,flush=True)
    for n,r in [('summary',summary),('events',events),('actions',release),('legs',legs),('exposure',matched),('steps',step)]:rowsave(detail,n+'.csv',r)
    store(detail/'counter.npz',dates=ds,withdraw=np.stack(traces),nav=np.stack(nav),cal=np.stack(cal))
    finish(detail,dict(count=len(step)+len(events),forward=0));print(verified(detail))
if __name__=='__main__':run()
