"""Post-selection descriptive attribution, no new ranking or trading rule."""
from .z8_mtm_metrics import *
effects=home/'05c-effects'
def run():
    if check(effects):return
    assert check(evidence)
    freeze(effects,'166-cost',[evidence,timing,planM],dict(selected=subject(),posthoc='事后观察，非独立检验。改变档位后的下一期，按未改版同日半导体净贡献正负拆收益。按触发相隔超过21期合组，统计改变档位后的共同期及首次至末次再延长21期的净差，不能直接相加外推。'))
    try:
        t=defaultdict(list)
        for c in costs:
            a=pathM(c,B)
            for k in trials:
                x=pathM(c,k)
                data=table(mpath(k),c+'-'+k+'-stages')[:-1]
                active=np.array([int(d['changed'])for d in data],bool)
                ref=a['rows'][cut:,1]*S
                delta=(x['rows'][cut:,:3]-a['rows'][cut:,:3])*S
                cash=delta.sum(1)
                excess=np.diff(np.log(x['nav'][cut:]/a['nav'][cut:]))
                idx=np.flatnonzero(active)
                for n,ids in enumerate(np.split(idx,np.flatnonzero(np.diff(idx)>21)+1)):
                    if not len(ids):continue
                    stop=min(1300,ids[-1]+22)
                    section=slice(ids[0],stop)
                    t['episodes'].append(dict(cost=c,key=k,group=n+1,signal=dates[cut+ids[0]],last=dates[cut+ids[-1]],until=dates[cut+stop],n=len(ids),wins=sum(cash[ids]>1.e-6),losses=sum(cash[ids]<-1.e-6),net=sum(cash[ids]),semi=sum(delta[ids,1]),holding=sum(cash[section]),relative=np.expm1(sum(excess[section]))))
                for ph in ('full','pre','post','late'):
                    l,r=segments[ph];part=(np.arange(1300)>=l-cut)&(np.arange(1300)<r-cut)
                    for name,mask in [('positive',ref>0),('other',ref<=0),('all',np.ones(1300,bool))]:
                        g=part&active&mask
                        pos=cash[g&(cash>1.e-6)];neg=cash[g&(cash< -1.e-6)]
                        t['timing'].append(dict(cost=c,key=k,phase=ph,direction=name,n=sum(g),up=len(pos),down=len(neg),winrate=len(pos)/sum(g)if g.any()else '',payoff=-pos.mean()/neg.mean()if len(pos)*len(neg)else '',profit=sum(pos),loss=sum(neg),net=sum(cash[g]),semi=sum(delta[g,1]),crypto=sum(delta[g,0]),third=sum(delta[g,2]),log=sum(excess[g])))
                for i in np.flatnonzero(active|np.isin([r['day']for r in data],['2026-05-12','2026-05-15','2026-05-18','2026-05-19'])):
                    t['byday'].append(dict(cost=c,key=k,signal=dates[cut+i],date=dates[cut+i+1],active=int(active[i]),before=data[i]['normal'],after=data[i]['used'],baseSemi=ref[i],net=cash[i],semi=delta[i,1],relative=np.expm1(excess[i])))
            for ph,(l,r)in segments.items():
                rel=[]
                for mode in ['dir','gear','pair','delay']:
                    q=load(file(timing,c,mode,'raw'))
                    rel.append(q['nav'][r]/q['nav'][l]*a['nav'][l]/a['nav'][r])
                t['clock'].append(dict(cost=c,phase=ph,direction=rel[0]-1,gear=rel[1]-1,joint=rel[2]-1,delay=rel[3]-1,interaction=rel[2]/rel[0]/rel[1]-1,residual=rel[3]/rel[2]-1))
        for name,data in t.items():save(effects,name,data)
        end(effects,'仅做诊断，期内净差包括之前的资金反馈。',selected=subject())
    except Exception as e:failed(effects,e);raise
if __name__=='__main__':run()
