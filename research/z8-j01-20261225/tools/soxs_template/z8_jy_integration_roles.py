"""JY15R role knockouts and direct reserve controls after the first table."""
from .z8_jy_integration_stress import *
B=root('roles')
drop=['wood','fire','earth','metal','water','dates']
@lru_cache(None)
def semiAlt(c,k):
    target='Z8.SV10-metal-J01@0.1.0'if k=='earth'else 'Z8.SV09-earth-J01@0.1.0'
    return d.locally(semi.__wrapped__,svid=target)(c,'normal')
def alt(c,k):
    env=dict(globals());new=dict(grid)
    if k=='wood':new['JY15R']=('X93',0,1,2)
    if k in ('fire','water'):
        env['thirds']=thirds|{'X93':j.joint.water if k=='fire'else j.joint.fire}
    if k in ('earth','metal'):env['semi']=lambda c,s:semiAlt(c,k)
    env['grid']=new
    src=inspect.getsource(play).replace('not rule or not on[i]','not rule or (not on[i] and remove!="C")')
    if k=='water':
        src=src.replace('            if v>1.e-10:', '            if False:')
    exec(compile(src,'<five roles>','exec'),env)
    off=[(ds,ds+1)for ds in [d.du.dates.index(t)for t in ['2023-12-27','2024-11-25','2026-08-27']]]if k=='dates'else []
    return env['play'](c,'JY15R',off=off,remove='C')
def cash(c,k,x):
    du=d.du
    _,coin,v,_=grid[k]
    w,u=semi(c,'normal')if v else originals[c][:2]
    def improve(i,m,limit,opening,tick):
        if x['trigger'][i,m-1]==0:return limit
        n=max(0,int((int(np.ceil(opening/tick-1.e-9))-1-round(limit/tick))*50//100))
        return (round(limit/tick)+n)*tick if n else limit
    sim=d.locally(wood.custom(size,True),improve=improve,record_end=lambda *args:None,pricing=SimpleNamespace(REF=j.m.quotes.REF,choose=j.m.jt.joint(j.m.jt.lead)))
    def swap(i,total,carry,prev,common):
        t=x['trace'][i];fv=t[10]
        common[:4]*=t[9];common[4:]*=fv
        swap.last=dict(eligible=0.,vratio=fv,quote=du.Q)
        return total*t[0],-total*du.u.COST[c]*t[11],0.
    b=sim(du.market,du.dates,w,u,du.u.COST[c],du.core,allocation=swap,vols=du.volumes)
    np.testing.assert_allclose(b['raw'][:,:2],x['book'][:,1:3],atol=1.e-6)
    np.testing.assert_allclose(b['raw'][:,2],-x['book'][:,16],atol=1.e-6)
    return b['nav'],b['raw']
def run():
    stage(B,'roles',dict(source=verified(F),test='事后拆解JY15R。木关掉WXC15，火仅保留JX89-float，水保留JX57底层和火、去掉五期预留回流及V7额外预留回流，土或金分别换为独立SV10或SV09。各自重新回放。三日限制只关报价不关协调，另核撤回。锁定同预留与实际倍率重跑第三仓持现金。低频分组仅作反证，加入完整族。',variants={k:'Z8.JY15R-off-'+k+'@0.1.0'for k in drop}))
    boot();idx=[]
    for k,c in product(drop,cost):
        x=alt(c,k);f=f'{c}-{k}.npz'
        store(B/f,**x);idx.append(dict(cost=c,key=k,file=f));print(f,flush=True)
    for k,c in product(keys,cost):
        v,r=cash(c,k,readp(c,k));f=f'cash-{c}-{k}.npz'
        store(B/f,nav=v,raw=r);print(f,flush=True)
    rowsave(B,'index.csv',idx);finish(B,dict(paths=len(idx),forward=0,orders=False));print(verified(B))
if __name__=='__main__':run()
