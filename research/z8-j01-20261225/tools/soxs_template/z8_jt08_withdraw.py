"""JT08: rebuild the capital path with exactly one intervention disabled."""
from .z8_jt03_run import *
from . import z8_jt03_inputs_r2 as basejt
isolated=root.with_name('z8-jt08-withdraw_20261226')
def run():
    isolated.mkdir(exist_ok=True);k=primary[5]
    dates=feeds29()
    events=[r for r in data(inp,'decisions')if r['key']==k and int(r['strong'])]
    p=read_json(inp/'protocol.json')
    p.update(strategy_id='Z8.JT08-withdraw',variants={f"Z8.JT08-revoke{r['day']}@0.1.0":r['day']for r in events},
        data_visibility=dict(source=verified(inp),code=digest(Path(__file__)),engine=digest(Path(basejt.__file__))),
        scoring='逐次撤回单个强势调拨的整次干预，原信号下一收盘直接归位。后续均沿用相同参考时钟与当时真实模拟库存、预留、成交、费用。核对撤回前净值一致；不新增拟合或择优。')
    freeze(isolated,p)
    boot(state());rows=[];nav=[];cal=[]
    for c in cost:
        A=arrays(c);i=allkeys.index(k)
        control=engine(c,k);ref=engine(c,up)
        raw,s=assets(c)
        F,L,P,R,_=st.pct.events0.load(c)
        for t in events:
            if t['cost']!=c:continue
            day=t['day'];j=dates.index(day)
            f=metrics(raw,21);f['strong'][j,:]=False
            a=allocate(c,raw,f,'pause')
            plan,semi,factor,series=build(c,raw,s,a,'pause',21,f)
            rem,other=room(c,dates,plan,semi)
            alt=post(c,F,L,P,R,{},plan,factor,None)
            temp={name:x.copy()for name,x in A.items()}
            for name,v in dict(share=a['share'],target=a['target'],semi=semi,room=rem,reference=other,dyn25=alt,turn=A['turn'][0]*a['share'][:-1,1]/A['share'][0,:-1,1]).items():temp[name][i]=v
            test=locally(engine,arrays=lambda c:temp)(c,k)
            np.testing.assert_allclose(control.nav[:j+2],test.nav[:j+2],rtol=1.e-10,atol=1.e-9)
            nav.append(test.nav);cal.append(test.calendar)
            rows.append(dict(key=k,cost=c,day=day,donor=t['donor'],base=control.nav[-1]/ref.nav[-1]-1,
                removed=test.nav[-1]/ref.nav[-1]-1,impact=control.nav[-1]/test.nav[-1]-1,dd=max(1-test.calendar/np.maximum.accumulate(test.calendar))))
            print(c,day,flush=True)
    rowsave(isolated,'individual.csv',rows)
    store(isolated/'withdraw.npz',dates=dates,nav=np.stack(nav),cal=np.stack(cal))
    finish(isolated,dict(count=len(rows),forward=0));print(verified(isolated))
if __name__=='__main__':run()
