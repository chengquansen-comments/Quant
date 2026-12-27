"""WX37D. Check which part of a measured deficit the proposed intervention can touch."""
from .z8_wx36_ablation import *
last37=dest36('wx37-coverage')
def configL():
    p=read_json(extra/'protocol.json')
    p.update(strategy_id='Z8.WX37D-coverage',variants={'Z8.WX37D-'+k+'@1.0.0':k for k in ['speed','unconditional','before','mix','noAugust','noEvent','short','long','earlyExclude']},data_visibility=dict(source=verified(extra),repair=verified(trial),code=digest(Path(__file__))))
    p['parameters'].update(hypothesisD='事后诊断。JD03修复差距集中于2026年8月18、19两次已经在恢复的决策，提前启动不覆盖。冻结同样的2.5点半步，只在原限制首次或继续回升且仍小于1、属于修复期时加快，当限制再收紧、警报出现或回满时终止。扩展到全部阶段、5/21和42/126反证，联合版取较大许可不叠加。按目标阶段而非事后指定收益日挑选。全8月回到原JD03、合并全次受限轮次撤回重放，不得据此追认新规则。',
       limitD='逐日相对净对数贡献，区分原约束新增、维持、回升中、无限制；“可触达”只指目标在该收盘会被修改，未把成交后续差异强行归于当期。撤回8月禁用整月的新增干预，仍保留原JD03恢复。')
    return p
def run():
    last37.mkdir(exist_ok=True);freeze(last37,configL());print('sealed',flush=True)
    jd.boot(jd.state());m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist()
    outcomes=[];contrib=[];detail=[];sign=[];paths=[]
    for c in cost:
        J=pathX(c,'J');D=pathX(c,'D');base=D['limits'];early=pathX(c,'wood')['limits']
        date0=np.array(ds);aug=np.array([r.startswith('2026-08')for r in ds])
        prior=np.r_[1.,base[:-1]]
        state=np.select([base>=1-eps,base<prior-eps,base>prior+eps],['free','cut','restore'],'hold')
        active=np.flatnonzero(np.diff(np.r_[False,(base<1-eps),False]*1)).reshape(-1,2)
        centers=[q for q in active if aug[q[0]:q[1]].any()];assert len(centers)
        alerts={q['day'] for q in data(jd.inp,'changes')if q['key']==ref and q['cost']==c and int(q['reason']) in (1,2)}
        def speed(band,anytime=False):
            v=base.copy();on=False
            for i in range(252,len(v)):
                if base[i]>=1-eps or base[i]<prior[i]-eps or ds[i]in alerts:on=False
                elif base[i]>prior[i]+eps and (anytime or m['mix'+str(band)][i]==0):on=True
                if on:v[i]=min(1.,base[i]+.025)
            return v
        s=speed(21);ex=s.copy()
        for l,h in centers:ex[l:h]=base[l:h]
        curves=dict(speed=s,unconditional=speed(21,True),before=early,mix=np.maximum(s,early),noAugust=np.where(aug,base,s),noEvent=ex,short=speed(5),long=speed(42),earlyExclude=np.where(aug,base,early))
        log=np.diff(np.log(D['nav']/J['nav']))
        for ph,l,h in periods:
            ix=np.arange(l,h);f=ix[m['mix21'][ix]==0]
            for mode in ['total','cut','free','restore','hold','early','speed','august']:
                a=f if mode=='total'else f[dict(early=early>base+eps,speed=s>base+eps,august=aug).get(mode,state==mode)[f]]
                contrib.append(dict(cost=c,phase=ph,stage=mode,n=len(a),loss=log[a].sum(),absLoss=-log[a].clip(max=0).sum(),grossPos=log[a].clip(min=0).sum()))
        for i in np.flatnonzero((m['mix21'][:-1]==0)&(base[:-1]<1-eps)):
            detail.append(dict(cost=c,day=ds[i],end=ds[i+1],phase='pre'if i<982 else 'post',step=state[i],limit=base[i],early=early[i],speed=s[i],log=log[i]))
        for k,v in curves.items():
            assert np.all(v>=base-eps)and max(v)<=1 and not np.any((v>base+eps)&(state=='cut'))
            a=pathX(c,'wood')if k=='before'else replay(c,v,'normal')
            paths.append([a[n]for n in ['nav','cal','book']]+[v])
            for ph,l,h in periods:
                mask=v[l:h]>base[l:h]+eps
                outcomes.append(dict(cost=c,phase=ph,model=k,index=len(paths)-1,n=mask.sum(),groups=int(sum(mask&~np.r_[False,mask[:-1]])),**statsX(a,D,J,m,l,h)))
            print(c,k,flush=True)
    for k,t in [('summary',outcomes),('attribution',contrib),('days',detail)]:rowsave(last37,k+'.csv',t)
    store(last37/'paths.npz',**{k:np.stack([q[i]for q in paths])for i,k in enumerate(['nav','cal','book','limits'])})
    finish(last37,dict(forward=0,eligible=False));print(verified(last37))
if __name__=='__main__':run()
