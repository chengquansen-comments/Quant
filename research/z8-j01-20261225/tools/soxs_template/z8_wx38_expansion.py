"""WX39C. Post hoc expansion-only water challenge, matched opportunity control."""
from .z8_wx38_challenge import *
from .z8_wx38_utility import G,action
Z39=dest('wx39-expansion')
def protoZ():
    p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.WX39C-expand',variants={'Z8.WX39C-'+v+'@1.0.0':v for v in ['original','all','expand','uniform','lag','fast','slow','back','skip']},
      data_visibility=dict(source={q.name:verified(q)for q in [C,G,X]},script=digest(Path(__file__))))
    p['parameters'].update(extra='WX39实际干预后观察到扩张期D25对两段两档成本均为正，事后挑战，禁止追认。相同预警时钟，比较一直开启、只在扩张、按截至上一收盘扩张占比均匀缩短报价距离、前一日、提前63期看到的旧状态及5/21、42/126均线。25%乘历史扩张比例后按整跳截断。均摊仅控制日历剂量，不保证同请求或同名义。撤回对基线贡献最大的1、3个冻结行情段，以原J01报价从头重放。复核两成本和执行压力。')
    return p
def run():
    Z39.mkdir(exist_ok=True)
    while not (X/'results.json').exists():time.sleep(3)
    for _ in range(30):
        try:p=protoZ();break
        except (KeyError,AssertionError):time.sleep(2)
    freeze(Z39,p);print('sealed',flush=True)
    d.boot(d.state());m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist();state=m['mix21']==1
    levels=dict(expand=state*25,uniform=25*np.r_[0,state[:-1].cumsum()/np.arange(1,len(state))],lag=np.r_[0,state[:-1]*25],
      fast=(m['mix5']==1)*25,slow=(m['mix42']==1)*25,back=np.r_[np.zeros(63),state[:-63]*25])
    scores=[];details=[];flows=[];doses=[]
    for c in cost:
        b=read(c,0)
        for scenario in cases:
            base=read(c,0,scenario)
            variants=levels.copy()if scenario=='normal'else {'expand':levels['expand']}
            if scenario=='normal':
                a=action(c,0,0,1)
                delta=funds.core.groups(a,b);order=sorted(delta,key=delta.get,reverse=True)
                for n in [1,3]:
                    v=levels['expand'].copy()
                    for k in order[:n]:
                        l,h=blocks[int(k)];v[l:h]=0
                    variants['omit'+str(n)]=v
            for key,v in variants.items():
                x=replayX(c,1,scenario,v)
                if key=='expand'and scenario=='normal':np.testing.assert_array_equal(x['nav'],a['nav'])
                store(Z39/f'{c}-{scenario}-{key}.npz',nav=x['nav'],cal=x['cal'],book=x['book'],levels=v)
                for ph,l,h in spans:
                    u=funds.core.stats(x,base,l,h);orders=x['order'][l:h,:,0];joint=(orders[:,0]>0)&(orders[:,1:].sum(1)>0)
                    common=np.minimum(orders[:,1:],base['order'][l:h,1:,0])
                    rate=lambda a:np.sum(common*np.divide(a['flow'][l:h,1:,0],a['order'][l:h,1:,0],out=np.zeros_like(common),where=a['order'][l:h,1:,0]>0))/common.sum()
                    scores.append(dict(cost=c,scenario=scenario,key=key,phase=ph,**u,peak=x['peak'][l:h,2].max(),newFirst=x['peak'][l:h,3].max(),
                     volume=common.sum(),joint=joint.sum(),changed=(joint&(v[l:h]>0)).sum(),dose=v[l:h].mean(),paired=rate(x)-rate(base)))
                if key=='expand'and scenario=='normal':
                    x0=np.diff(np.log(x['nav']/base['nav']))
                    for year in sorted(set(t[:4]for t in ds[:-1])):
                        valid=np.array([t[:4]!=year for t in ds[:-1]])
                        details.append(dict(cost=c,omit=year,ret=np.expm1(x0[valid].sum())))
                    for width in [126,252]:
                        for end in [False,True]:
                            q=rb.windows(ds,x['nav'],b['nav'],width,end)
                            flows.append(dict(cost=c,width=width,end=end,n=q['count'],wins=q['wins'],status=q['status']))
            print(c,scenario,flush=True)
    for k,z in [('scores',scores),('years',details),('windows',flows)]:rowsave(Z39,k+'.csv',z)
    finish(Z39,dict(forward=0));print(verified(Z39))
if __name__=='__main__':run()
