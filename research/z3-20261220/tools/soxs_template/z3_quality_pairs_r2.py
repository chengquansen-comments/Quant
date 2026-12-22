"""Frozen-pair reversions and held-inventory PnL attribution, not additional strategy selection."""
from . import z3_quality as study
from .z3_quality import *
from .z3_quality_audit import get,d
AUX=ROOT/'z3-quality-pairs-r2_20261223'

def flows(k,c,post):
    w=np.array(study.targets[c][k])
    if post:w[:study.days.index(HYPE)]=study.plan[c][0][:study.days.index(HYPE)]
    stats,b=study.sim(study.market,study.days,w,study.plan[c][1],x.Z1.FEES[c],REF,tag='normal',seed=SIZE,fixed=True,full=True)
    offsets=[0]+[i+1 for i,q in enumerate(b['ledger']) if q[0] in study.days]
    am=np.array([[*q[7][:4],q[8],q[9],q[10]] for q in b['ledger']])
    moves=np.diff(np.vstack([np.zeros(7),am.cumsum(0)[np.array(offsets[1:])-1]]),axis=0)
    nav=np.array(get(k,c,'postonly' if post else 'fixed')['path']['nav'])
    np.testing.assert_allclose(moves.sum(1),SIZE*np.diff(nav)/nav[:-1],atol=1e-6)
    return moves

def run():
    AUX.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    proto.update(strategy_id='z3-quality-pairs',scoring='历史解释性复盘。先按预定四组配对双成本平均现金差替换最强一段及最多三段，保留后续成交与费用。另拆原版正负收益期间现金差、各币损益和费用。HYPE以做决策可见的21日涨跌及高波动分组，含遗留库存，首个入篮期无信号。高波动是21日收益均方根超过60日收益标准差。全期与入篮后独立启用分开。')
    proto['data_visibility'].update(parent=z.pool.shared.old.verified(OUT),attribution=digest(Path(__file__)),attempt1=digest(ROOT/"z3-quality-pairs_20261223/failed_run.json"))
    jm.write_frozen(AUX/'protocol.json',proto)
    ds,plan=paths();start=ds.index(HYPE);end=len(ds)-1
    pairs=proto['parameters']['paired'];events=proto['parameters']['events']
    tags=['fixed','postonly']
    todo=[];results={};ledger={}
    for tag in tags:
        st=0 if tag=='fixed' else start
        results[tag]={};ledger[tag]={}
        for pair in pairs:
            k,q=map(key,pair.split('/'))
            v=results[tag][pair]=dict(candidate=k,control=q)
            net={}
            for c in COST:
                def ret(a):
                    nav=np.array(get(a,c,tag)['path']['nav'])
                    return SIZE*np.diff(nav)/nav[:-1]
                net[c]=ret(k)-ret(q)
                v[c]=dict(diff=float(net[c][st:].sum()))
            ev=[(max(i,st),j) for i,j in events if j>st]
            val=lambda e:float(sum(net[c][slice(*e)].sum() for c in COST)/2)
            top=sorted([e for e in ev if val(e)>1e-7],key=val,reverse=True)[:3]
            v['top']=[[ds[i],ds[j],val((i,j))] for i,j in top]
            for c in COST:
                for n in (1,3):
                    todo.append((k,c,f'paired2{tag}-{q}-{n}',([(0,st,REF)] if st else [])+[(i,j,q) for i,j in top[:n]]))
    execute(todo)
    for tag in tags:
        st=0 if tag=='fixed' else start
        for pair,v in results[tag].items():
            k,q=v['candidate'],v['control']
            for c in COST:
                for n in (1,3):
                    path0=get(k,c,f'paired2{tag}-{q}-{n}')
                    v[c][f'ex{n}']=path0['stats']['pnl']-get(q,c,tag)['stats']['pnl']
                    ledger[tag][f'{pair}/{c}/{n}']=path0['path']['nav']
    study.init()
    F=quality(ds);labels=[]
    for i in range(start,end):
        f=F[i-1]['q',21]
        if len(f['eff'])<3:labels.append('none');continue
        labels.append(('high' if f['vol'][2]>1 else 'low')+('Up' if f['eff'][2]>0 else 'Down'))
    diag={}
    for tag in tags:
        post=tag=='postonly';st=start if post else 0
        diag[tag]={}
        for c in COST:
            base0=flows(REF,c,post);positive=(base0.sum(1)>0)[st:]
            for k in CENTERS:
                v=flows(k,c,post)-base0
                pnl=v[st:].sum(1)
                assert abs(pnl.sum()-(get(k,c,tag)['stats']['pnl']-get(REF,c,tag)['stats']['pnl']))<1e-5
                diag[tag][k+'/'+c]=dict(parts=v[st:].sum(0).tolist(),up=float(pnl[positive].sum()),down=float(pnl[~positive].sum()),
                    hype={l:float(v[start:,3][np.array(labels)==l].sum()) for l in sorted(set(labels))})
                ledger[tag][k+'/'+c]=v[st:].tolist()
    lines=['# Z3.H15—20 配对撤销与分腿归因 @0.1.0','','正式 Z3.73-20@0.1.0。固定 75000 U。按正贡献分段撤换为对照，最多三段。H17/H20 含不同总敞口。其余三对每日总目标相同。','','|区间|候选|对照|成本|差U|撤最佳|撤最多三段|','|---|---|---|---|---|---|---|']
    for tag in tags:
        for pair,r in results[tag].items():
            for c in COST:
                s0=r[c]
                lines.append(f"|{tag}|{r['candidate']}|{r['control']}|{c}|{s0['diff']:+.2f}|{s0['ex1']:+.2f}|{s0['ex3']:+.2f}|")
    lines+=['','正式组合正负收益期按共同收盘分组。逐币损益与资金费、交易费分开。正数表示比正式版多赚或少亏，单位 U。','','|区间|候选|正式正收益期|正式非正期|BTC|ETH|SOL|HYPE|V7|资金费|手续费|','|---|---|---|---|---|---|---|---|---|---|---|']
    for t,r in diag.items():
        for k,s0 in r.items():
            lines.append('|'+t+'|'+k+'|'+'|'.join(f'{v:+.2f}' for v in (s0['up'],s0['down'],*s0['parts']))+'|')
    d.save(AUX,proto,dict(results=results,attribution=diag),dict(dates=ds,labels=labels,paths=ledger),lines)
if __name__=='__main__':run()
