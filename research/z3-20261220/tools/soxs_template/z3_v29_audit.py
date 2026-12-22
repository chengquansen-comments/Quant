"""V29-34 policy audit and fixed historical tail comparisons."""
from .z3_v29_replay import *
from . import z3_v29_replay as s0,z3_v18_audit as prioraudit,z3_v29_events as evt
from .z3_priorityflip_audit import oldaudit
CASES=NEW
CENTERS=GROUPS
def probs(t,dates):
    r=last
    joint=read_json(r.old.OUT/'ledger.json')['paths']|read_json(r.r85.OUT/'ledger.json')['paths']|read_json(r.before.OUT/'ledger.json')['paths']|read_json(r.first.OUT/'ledger.json')['paths']|read_json(r.OUT/'ledger.json')['paths']
    mkt=read_json(r.market94.RUN/'ledger.json')['paths']
    prevset=r.first.CASES|r.old.CASES|r.r85.CASES|r.before.CASES|r.market94.SL|r.CASES|CASES
    joint.update({k:{c:mkt[c][k] for c in COST} for k in r.market94.SL})
    joint.update({k:{c:{'nav':t[k][c]['nav'][:-2]} for c in COST} for k in CASES})
    past=read_json(prev.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':past[k][c]['nav'][:-1]} for c in COST} for k in prev.CASES})
    prevset.update(prev.CASES)
    past=read_json(second.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':past[k][c]['nav'][:-1]} for c in COST} for k in second.CASES})
    prevset.update(second.CASES)
    first=read_json(first_round.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':first[k][c]['nav'][:-2]} for c in COST} for k in first_round.CASES})
    prevset.update(first_round.CASES)
    extra=read_json(last_round.OUT/"ledger.json")["paths"]
    joint.update({k:{c:{"nav":extra[k][c]["nav"][:-2]} for c in COST} for k in last_round.CASES})
    prevset.update(last_round.CASES)
    parent=read_json(round1.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in round1.CASES})
    prevset.update(round1.CASES)
    parent=read_json(expstudy.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in expstudy.CASES})
    prevset.update(expstudy.CASES)
    parent=read_json(PAST/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in previous.CASES})
    prevset.update(previous.CASES)
    parent=read_json(ROOT/'z3-buypriority-r2_20261223'/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in firstpass.CASES})
    prevset.update(firstpass.CASES)
    parent=read_json(core.OUT/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in core.CASES})
    prevset.update(core.CASES)
    for folder in (prior18.ROOT18,prior22.ROOT18):
        parent=read_json(folder/'ledger.json')['paths']
        joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in parent if k in prioraudit.CASES})
    prevset.update(prioraudit.CASES)
    parent=read_json(prior25.ROOT18/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in prior25.NEW})
    prevset.update(prior25.NEW)
    method=FunctionType(oldaudit.probabilities.__code__,dict(vars(oldaudit),CASES=prevset,CENTERS=CENTERS))
    hist,dsr,family=method(joint,dates[:-2])
    def mat(c):
        return np.column_stack([np.diff(t[k][c]['nav'])/t[k][c]['nav'][:-1] for k in CASES])
    m={c:mat(c) for c in COST}
    for start,lab in ((126,'full'),(dates.index(HYPE),'hype')):
        for n in [6,8]:
            hist[lab+str(n)]=gate.audit.pbo({c:u[start:] for c,u in m.items()},n,list(CASES))
    return hist,{k:dsr[k] for k in set(CASES)|set(CENTERS)},family

def run():
    ds,plans=paths();i=ds.index(HYPE);j=len(ds)-1
    proto=freeze()
    ledger={};stats={};full={}
    for study,variants in ((s0,VAR),):
        for k in variants:
            ledger[k]={};stats[k]={};full[k]={}
            for c in COST:
                v=study.load0(k,c)
                nav=v['path']['nav']
                assert len(nav)==len(ds)
                ledger[k][c]=dict(nav=nav)
                full[k][c]=v['path']
                st=v['stats'];a=stats[k][c]=dict(fixed=st)
                st['phase']={tag:part(v['path'],ds,l,r) for tag,l,r in [('pre',0,i),('post',i,j),('full',0,j),('test',631,j)]}
                assert abs(st['pnl']-st['phase']['full']['pnl'])<1e-5
                if k in [A,V18,*CENTERS]:
                    for tag in TYPES[1:]:a[tag]=study.load0(k,c,tag)['stats']

    hist,dsr,family=probs(ledger,ds)
    print('family',len(family),[(name,v['pbo']) for name,v in hist.items()],flush=True)
    audits={};abat={};paths1={}
    for study in (s0,):
        data=read_json(study.ROOT18/'ablation.json');abat[study.ROOT18.name]=data
        assert data['code']==digest(Path(diag.__file__))
        for label,row in data['record'].items():
            k,ctrl=row['challenger'],row['base']
            item=audits[label]=dict(challenger=k,control=ctrl)
            def better(u,tag='fixed'):
                return all(stats[u][c][tag]['calmar']>stats[ctrl][c][tag]['calmar'] for c in COST)
            for c in COST:
                q0=item[c]={};t=full[k][c];b=full[ctrl][c]
                y,base0=[np.array(v['nav']) for v in (t,b)]
                for lab,l,r in [('windows',126,j),('pre',126,i),('post',i,j)]:
                    q0[lab]={f'{n}-{side}':gate.windows(ds[l:r+1],y[l:r+1],base0[l:r+1],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                ratio=np.mean(t['gross'])/np.mean(b['gross'])
                match=g.p.dyn.prior.scale(base0,np.array(b['gross']),x.Z1.FEES[c],ratio)[0]
                q0['matched']=stats[k][c]['fixed']['calmar']-p.engine.nav_stats(match,ds)['calmar']
                q0['events']=row['events'][c];q0['concentration']=gate.concentration(q0['events'])
                for tag in ['walk','top',*['off'+d0 for d0 in row['off']]]:
                    suffix=tag[:3]+label+tag[3:] if tag.startswith('off') else tag+label
                    v=study.load0(k,c,suffix)
                    paths1['/'.join([label,c,tag])]=v['path']['nav']
                    l=631 if tag=='walk' else 0
                    z0=q0[tag]=part(v['path'],ds,l,j)
                    z0['delta']=z0['pnl']-part(b,ds,l,j)['pnl']
                    z0['calmar_delta']=z0['calmar']-part(b,ds,l,j)['calmar']
                q0['sensitivity']={t0:stats[k][c][t0]['calmar']-stats[ctrl][c][t0]['calmar'] for t0 in TYPES}
            def hard(c):
                u,v=[stats[t][c]['fixed'] for t in (k,ctrl)]
                return u['pnl']>=v['pnl'] and u['cagr']>=v['cagr'] and u['calendar_dd']<=v['calendar_dd']+1e-12
            item['decision']=gate.decide({c:item[c]['windows'] for c in COST},dsr[k],hist['history8']['pbo'],[better(u) for u in study.NEIGH[k]],
             all(item[c]['matched']>0 for c in COST),better(k,'delay'),better(k),
             independent_events={c:item[c]['events'] for c in COST},
             omissions={c:{day:item[c]['off'+day]['calmar_delta']>0 for day in row['off']} for c in COST},
             walk_forward=all(item[c]['walk']['calmar_delta']>0 for c in COST),original_limits=all(hard(c) for c in COST))
    tails={};detail={}
    for c in COST:
        v18=stats[V18][c]['fixed']['trace']
        # Event labels fixed to the same V18 requests for every trial.
        targets=[row for row in v18 if row[4]>0 and row[0]>=3]
        tails[c]={}
        for phase,lo,hi in [('pre',0,i),('post',i,j),('full',0,j)]:
            sample=[row for row in targets if lo<=row[0]<hi]
            n=int(np.ceil(.05*len(sample)))
            seq=sorted(sample,key=lambda v:v[9])
            ups=seq[-n:];downs=seq[:n]
            unique=lambda events:sorted(set(u[0] for u in events))
            for k in [A,V18,*GROUPS]:
                t=stats[k][c]['fixed'];a0=np.array(ledger[k][c]['nav'])
                cash=SIZE*np.diff(a0)/a0[:-1]
                seg=[v for v in t['trace'] if lo<=v[0]<hi]
                late=[v for v in seg if v[7]>.01]
                buy=[v for v in seg if v[4]>0]
                rolling={};runs=[]
                for row in buy:
                    last0,count=rolling.get(row[1],(-2,0))
                    age=(count+1 if last0==row[0]-1 else 1) if row[6]>.01 else 0
                    rolling[row[1]]=row[0],age
                    if age>=2:runs.append((row[0],row[1],age,row[11]))
                m=t.setdefault('expiry',{})[phase]=dict(count=len(late),dates=len(unique(late)),amount=sum(z0[7] for z0 in late),
                    edge=sum(z0[8] for z0 in late),buyedge=sum(z0[8] for z0 in late if z0[4]>0),selledge=sum(z0[8] for z0 in late if z0[4]<0),
                    up_net=float(cash[unique(ups)].sum()),down_net=float(cash[unique(downs)].sum()),runs=len(runs),longest=max([v0[2] for v0 in runs] or [0]),
                    gap_request=sum(1 for v0 in seg if v0[3] and v0[5]>.01))
                if phase=='full':
                    detail[k+'/'+c]=dict(late=late,streak=runs)
            def fmt(row):
                return dict(signal=ds[row[0]],symbol=SYMS[row[1]],kind=row[2],z=row[9],miss=row[11],mtm=row[10],at_request=row[4])
            tails[c][phase]=dict(total=len(sample),n=n,up_days=len(unique(ups)),down_days=len(unique(downs)),
                miss=sum(v0[11] for v0 in ups),down_mtm=sum(v0[10] for v0 in downs),
                worstMiss=fmt(max(ups,key=lambda r:r[11])),worstFill=fmt(min(downs,key=lambda r:r[10])),
                up=[fmt(u) for u in ups],down=[fmt(u) for u in downs])
    for k in VAR:
        for c in COST:
            v=stats[k][c]['fixed'];v['capture']=z.stats(ds,np.array(ledger[k][c]['nav']),np.array(ledger[V18][c]['nav']))['capture']
            v.pop('trace')
    lines=['# V29 至 V34 加密余量期限研究 @0.1.0','','2021-10-06 至 2026-12-22，固定规模75000 U，2025-09-05 收盘分界。V7 冻结日收益代理，分钟仅判定模拟成交和计算风险标签。现金差对 '+V18+'，年化为收益指数年化，最大回撤为逐日值。','','|版本|成本|年化|回撤|Calmar|全期差U|前段差U|后段差U|覆盖|','|---|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,m0 in t.items():
            v=m0['fixed'];ref=stats[V18][c]['fixed']
            diff=[v['phase'][ph]['pnl']-ref['phase'][ph]['pnl'] for ph in ('full','pre','post')]
            lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.3%}|{v['calmar']:.3f}|"+'|'.join(f'{w0:+.2f}' for w0 in diff)+f"|{v['all']['coverage']:.2%}|")
    lines+=['','## 尾部窗口与成交敏感性','','固定V18买入标的的标准化收益上下5%对应共同收盘区间，按日期去重，同区间组合现金差对V18。触穿、含首分钟触穿和复利列均为相同模拟条件下相对V18的Calmar差。','','|版本|成本|上涨尾部差U|下跌尾部差U|触穿|含首分钟|复利|','|---|---|---|---|---|---|---|']
    for k in GROUPS:
        for c in COST:
            v,ref=[stats[q][c]['fixed']['expiry']['full'] for q in (k,V18)]
            m=audits[k][c]['sensitivity']
            lines.append(f"|{k}|{c}|{v['up_net']-ref['up_net']:+.2f}|{v['down_net']-ref['down_net']:+.2f}|{m['touch']:+.3f}|{m['immediate']:+.3f}|{m['compound']:+.3f}|")
    d.save(ROOT18,proto,dict(results=stats,pbo=hist,family=family,dsr=dsr,audits=audits,tails=tails,
        audit=digest(Path(__file__)),ablation=digest(ROOT18/'ablation.json')),dict(dates=ds,paths=ledger,stress_paths=paths1,detail=detail),lines)
if __name__=='__main__':run()
