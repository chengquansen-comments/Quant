"""Counterfactual JV01. Change the 252d weight and the signal calendar separately."""
from .z8_jv_run import *
diag=root.with_name('z8-jv-clock_20261226')
def run():
    diag.mkdir(exist_ok=True)
    p=read_json(inp/'protocol.json')
    pairs=[('std','down'),('down','std')]
    p.update(strategy_id='Z8.JV01-attribute',variants={f'Z8.JV01-{q}-dates-{t}@0.1.0':[q,t] for q,t in pairs},
       scoring='仅按事先固定的两种方法在当时真实发出的信号日期交叉归因。分别在J01调拨日期使用下行目标，及在下行方法日期使用原目标。上行与原日期相同。固定日期反事实绕开偏离阈值，不参与择优。仍按下一共同收盘执行，双成本原库存与费用。',data_visibility=dict(parent=verified(inp),code=digest(Path(__file__))))
    freeze(diag,p);boot(state())
    rows=[];curves=[];cal=[];sh=[]
    for c in cost:
        raw,s=assets(c);F,A,P,R,_=st.pct.events0.load(c);ds=s['dates'];days=raw['sessions'];start=days.index(ds[0])
        marks=np.array(raw['marks']);base=arrays(c)
        for q,t in pairs:
            i=0 if q=='std'else 1
            vol=np.full(len(days),np.nan);vol[start:]=base['target'][i];vol[start-1]=vol[start]
            chosen=[r['signal']for r in data(inp,'transfers') if r['cost']==c and r['mix']in ('0','100') and r['side']==t]
            rule=SimpleNamespace(**{name:getattr(au.x.Z1.RULE,name)for name in ['clock','lookback','share']},band=-1.)
            reviews=[{rule.clock}if d in chosen else set()for d in days]
            sim=au.engine.outer(days,marks[:,:,0],marks[:,:,1],rule,start=start,vol=vol,reviews=reviews,fee_rate=au.x.Z1.FEES[c],seed=au.x.Z1.SEED,detail=True)
            assert [t[1]for t in sim['trades']]==chosen
            share=sim['leg']/sim['nav'][:,None]
            w,semi,fac=coreplan(c,s,raw,dict(share=share,nav=sim['nav']))
            room0,ref=room(c,ds,w,semi)
            alt=post(c,F,A,P,R,{},w,fac,None)
            du.control[c]={'dyn25':alt}
            du.clock[c]=(w,semi);du.turn7[c]=base['turn'][0]*share[:-1,1]/base['share'][0,:-1,1]
            ctx=du.ctx[c,'funded'];ctx.nav=ref;ctx.room=room0
            for h in du.riskbook[c].values():h.update(inv=base['inv'][0],votes=base['votes'][0],shares=share)
            y=simulator30.run_engine(c,j1,size);curves.append(y.nav);cal.append(y.calendar);sh.append(share)
            for tag,l,h in spans:
                rows.append(dict(cost=c,weight=q,calendar=t,phase=tag,share=share[l:h,0].mean(),**gate.engine.nav_stats(y.nav[l:h+1],ds[l:h+1])))
            print(c,q,t,flush=True)
    rowsave(diag,'attribute.csv',rows)
    store(diag/'nav.npz',dates=ds,nav=np.stack(curves),cal=np.stack(cal),shares=np.stack(sh))
    finish(diag,dict(paths=4,forward=0));print(verified(diag))
if __name__=='__main__':run()
