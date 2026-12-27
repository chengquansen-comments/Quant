"""WX37C. Paired intervention audit, including replays with individual changes removed."""
from .z8_wx36_repair import *
extra=dest36('wx37-ablation')
def protoX():
    p=read_json(trial/'protocol.json')
    p.update(strategy_id='Z8.WX37C-ablation',data_visibility=dict(parent=verified(trial),code=digest(Path(__file__))))
    p['parameters'].update(extra='实际触发五轮后按相同日期拆解全部提前回补，逐轮把原始限制还给JD03并从开账重放。另按每个成本的最佳三段分别撤回、合并2024年10月两次密集触发作反证，同时列示全部组合净值与修复状态下贡献。均摊按全窗受限天数校准到同等事后折扣总幅度，只是剂量归因，不能据此执行。平均总名义匹配以比例控制J01及JD03净收益作诊断。')
    return p
@lru_cache(None)
def pathX(c,k,s='normal'):return dict(np.load(trial/f'{c}-{s}-{k}.npz'))
def statsX(a,b,J,m,l,h):
    years=(core.days[h]-core.days[l])/365.25
    nav=a['nav'][l:h+1];s=slice(l,h);cal=slice(core.days[l],core.days[h]+1)
    basic=prev.review.basic(nav,a['cal'][cal],J['nav'][l:h+1],years)
    risk=prev.review.basic(b['nav'][l:h+1],b['cal'][cal],b['nav'][l:h+1],years)
    delta=np.diff(np.log(nav/b['nav'][l:h+1]));state=m['mix21'][s]
    val=lambda x:x['book'][s,8].mean()/75000
    pressure=lambda x:x['book'][s,22].max()
    return dict(**basic,vsD=np.expm1(delta.sum()),ddCost=basic['dd']-risk['dd'],earth=basic['ulcer']-risk['ulcer'],tail=basic['es']-risk['es'],peak=pressure(a)-pressure(b),gross=val(a),inc=val(a)-val(b),turn=a['book'][s,10].sum()/years,fee=a['book'][s,14].sum(),fund=a['book'][s,15].sum(),
        **{k:delta[state==n].sum()for n,k in enumerate(['wood','fire','weak','cold'])})
def run():
    extra.mkdir(exist_ok=True);freeze(extra,protoX());print('sealed',flush=True)
    m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist();gates=[];metrics=[];omits=[];windows=[];touch=[];walk=[];tot=[];stats0={}
    daily={c:np.column_stack([core.ret(pathX(c,k))for k in tasks])for c in cost}
    pbo={n:rb.audit.pbo(daily,n,tasks)['pbo'] for n in [6,8]}
    jd.boot(jd.state())
    for c in cost:
        J=pathX(c,'J');D=pathX(c,'D');W=pathX(c,'wood');mask=W['limits']>D['limits']+eps
        assert not mask[-1]
        span=np.flatnonzero(np.diff(np.r_[False,mask[:-1],False]*1)).reshape(-1,2)
        change=np.diff(np.log(W['nav']/D['nav']))
        ys=jd.arrays(c);base=ys['dyn25'][jd.allkeys.index(ref)][:,:4].sum(1)
        eligible=pathX(c,'flat')['limits']>D['limits']+eps
        # Also include eligible days before the first observed release by rebuilding the mask.
        ch={r['day']:int(r['reason'])for r in data(jd.inp,'changes')if r['key']==ref and r['cost']==c}
        dt=np.array([r['cut']for r in data(jd.st.arc.out,'main_frames')][:1301])
        _,allowed,_=control(D['limits'],np.array([ch.get(day,0) for day in ds]),dt,m['mix21'],0)
        target=base[:-1]@(W['limits'][:-1]-D['limits'][:-1])
        f=target/(base[:-1]@allowed[:-1]);dose=D['limits']+allowed*f
        assert f<=.05 and np.max(dose)<=1+eps
        z=replay(c,dose,'normal');store(extra/(c+'-dose.npz'),**z)
        for s in ['normal','delay','half','stuck']:
            for k in (tasks+['dose']if s=='normal'else ['J','D','wood','flat']):
                a=z if k=='dose'else pathX(c,k,s)
                for ph,l,h in periods:
                    record=dict(cost=c,key=k,scenario=s,phase=ph,**statsX(a,pathX(c,'D',s),pathX(c,'J',s),m,l,h))
                    metrics.append(record);stats0[c,k,s,ph]=record
        for tag,comp in [('D',D),('J',J)]:
            refv=comp['nav'];v=W['nav'];factor=W['book'][:,8].mean()/comp['book'][:,8].mean()
            eq=np.r_[1.,np.cumprod(1+factor*core.ret(comp))]
            g=dict(cost=c,control=tag,matched=(v[-1]/v[0])/eq[-1]-1,calmar=rb.engine.nav_stats(v,ds)['calmar'],matchedCalmar=rb.engine.nav_stats(eq,ds)['calmar'],pbo6=pbo[6],pbo8=pbo[8],dsr=rb.dsr(daily[c],tasks.index('wood'),len(tasks))['adjusted'])
            for width in [126,252]:
                for tail in [False,True]:
                    r=rb.windows(ds,v,refv,width,tail);g[str(width)+str(int(tail))]=r['wins']/r['count']
                    windows.extend(dict(cost=c,control=tag,width=width,tail=tail,**x)for x in r['rows'])
            gates.append(g)
        for ph,l,h in periods:
            for s in ['normal','delay','half','stuck']:
                own=stats0[c,'wood',s,ph];flat=stats0[c,'flat',s,ph]
                tot.append(dict(cost=c,phase=ph,scenario=s,vsD=own['vsD'],vsJ=own['relative'],vsFlat=(1+own['vsD'])/(1+flat['vsD'])-1,wood=own['wood'],earth=own['earth'],tail=own['tail'],peak=own['peak'],dd=own['ddCost']))
        for i,(l,h)in enumerate(span):
            touch.append(dict(cost=c,episode=i,start=ds[l],end=ds[h],days=h-l,gain=change[l:h].sum(),goal=base[l:h].sum()*.025,woodDays=(m['mix21'][l:h]==0).sum()))
        episodes=[(int(l),int(h))for l,h in span];merged=[]
        for l,h in episodes:
            if merged and l-merged[-1][1]<21:merged[-1]=(merged[-1][0],h)
            else:merged.append((l,h))
        rank=np.argsort([-change[l:h].sum()for l,h in episodes])
        configs=[('single'+str(i),[q])for i,q in enumerate(episodes)]+[('top3',[episodes[i]for i in rank[:3]])]+[('block'+str(i),[q])for i,q in enumerate(merged)if q not in episodes]
        for label,drop in configs:
            lim=W['limits'].copy()
            for l,h in drop:lim[l:h]=D['limits'][l:h]
            v=replay(c,lim,'normal')
            omits.append(dict(cost=c,what=label,dates='/'.join(ds[l] for l,h in drop),**statsX(v,D,J,m,0,1300)))
            store(extra/f'{c}-{label}.npz',nav=v['nav'],cal=v['cal'])
        for year in sorted(set(s[:4]for s in ds[1:])):
            keep=np.array([s[:4]!=year for s in ds[1:]])
            walk.append(dict(cost=c,omit=year,vsD=np.expm1(change[keep].sum())))
        print(c,flush=True)
    for name,table in [('metrics',metrics),('summary',tot),('omit',omits),('windows',windows),('audit',gates),('events',touch),('year',walk)]:rowsave(extra,name+'.csv',table)
    finish(extra,dict(forward=0,eligibility=False));print(verified(extra))
if __name__=='__main__':run()
