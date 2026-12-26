"""Post hoc falsification of JF21-23. No change to the registered test or thresholds."""
from .z8_jf23_evidence import *
extra=root.with_name('z8-jf23-mechanism_20261226')
def run():
    extra.mkdir(exist_ok=True)
    p=read_json(proof/'protocol.json')
    p.update(strategy_id='Z8.JF23-mechanism',variants={'Z8.JF23-R@0.1.0':'滚动移出和市场共振归因'},
        scoring='仅解释已经观察的结果，不调参，不反向生成信号。沿用21/5/5。按日合并同类，比较同日等权其他在篮币种，另做共同日彻底去重叠、剔除提前收盘和去掉最有利日期。将效率变化拆为先移出5根再加入5根。对照过去幅度与未来回撤。',data_visibility=dict(source=verified(study),label=verified(events),evidence=verified(proof),code=digest(Path(__file__))))
    freeze(extra,p);z=arrays();ds,tapes=ev.raw()
    assert ds==z['dates'].tolist()
    def eff(x):return x.sum()/max(np.abs(x).sum(),1.e-14)
    raw=[];combined=[];days=[]
    for j,t,s,ret,low,high in group(z,21,5,'strict',5):
        if j==4:continue
        d,x,ix=tapes[j];end=ix[t]
        v=np.diff(x[end-26:end+1])
        e0,common,now=eff(v[:21]),eff(v[5:-5]),eff(v[5:])
        assert abs(now-z['E_21_5'][j,t])<1.e-10
        assert abs(now-e0-z['de_21_5'][j,t])<1.e-10
        other=[i for i in range(4)if i!=j and np.isfinite(z['log'][i,t])]
        peer=np.expm1(z['log'][other,t+5]-z['log'][other,t]).mean()
        side=1 if s>0 else -1
        fresh=side*(now-common);expired=side*(common-e0)
        row=dict(asset=assets[j],day=ds[t],end=ds[t+5],t=t,state=s,kind=states[s],change=ret,excess=ret-peer,peer=peer,
            previous_return=np.expm1(v[5:].sum()),incoming=np.expm1(v[-5:].sum()),previous_eff=e0,eff=now,delta_expired=expired,delta_fresh=fresh,
            fresh_leads=int(abs(fresh)>abs(expired)),fresh_direction=int(fresh*(1 if abs(s)==1 else -1)>0),
            up=z['U_21_5'][j,t],down=z['D_21_5'][j,t],du=z['du_21_5'][j,t],dd=z['dd_21_5'][j,t],
            max_gain=high,max_loss=low,regular=int(d[end]==ds[t]and d[ix[t+5]]==ds[t+5]))
        raw.append(row)
    cols=['change','excess','peer','previous_return','incoming','previous_eff','eff','delta_expired','delta_fresh','fresh_leads','fresh_direction','up','down','du','dd','max_gain','max_loss']
    for (test,(a,b)) in pairs.items():
        for ph,l,h in spans:
            pool=[r for r in raw if r['state']in (a,b)and l<=r['t']<h]
            for mode in ('default','regular','nonoverlap','incoming','outgoing'):
                filtered=[q for q in pool if mode=='default'or mode=='nonoverlap'or(mode=='regular' and q['regular'])or(mode=='incoming'and q['fresh_leads'])or(mode=='outgoing'and not q['fresh_leads'])]
                allowed=[];last=-1
                for t in sorted(set(q['t']for q in filtered)):
                    if mode=='nonoverlap'and t<last:continue
                    allowed.append(t);last=t+5
                for state in (a,b):
                    cohort=[]
                    for t in allowed:
                        picked=[r for r in filtered if r['t']==t and r['state']==state]
                        if not picked:continue
                        values={k:np.mean([r[k]for r in picked])for k in cols}
                        cohort.append(values)
                        if ph=='all' and mode=='default':days.append(dict(test=test,kind=states[state],day=ds[t],**values))
                    summary=dict(test=test,kind=states[state],state=state,phase=ph,mode=mode,count=len(cohort))
                    if cohort:summary.update({k:np.mean([r[k]for r in cohort])for k in cols})
                    combined.append(summary)
    for n,v in [('signals',raw),('summary',combined),('dates',days)]:rowsave(extra,n+'.csv',v)
    finish(extra,dict(count=len(raw),forward=0));print(verified(extra))
if __name__=='__main__':run()
