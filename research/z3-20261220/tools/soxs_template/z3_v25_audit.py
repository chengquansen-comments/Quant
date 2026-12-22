"""V25-V28 family audit versus both Z3.84 and V18."""
from .z3_v25_replay import *
from . import z3_v25_replay as s0,z3_v18_audit as prioraudit,z3_v25_events as evt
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
                if k in [A,V17,V18,*CENTERS]:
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
    event=read_json(ROOT18/'episodes.json')
    assert event['code']==digest(Path(evt.__file__))
    assert all(ledger[GROUPS[0]][c]['nav']==read_json(ROOT/'z3-v18-overlap_20261223/ledger.json')['paths']['Z3.V18-cash-first-04@0.1.0'][c] for c in COST)
    for k in VAR:
        for c in COST:
            st=stats[k][c]['fixed'];st['capture']=z.stats(ds,np.array(ledger[k][c]['nav']),np.array(ledger[A][c]['nav']))['capture']
            st['restart']={}
            starts={t['resume_index'] for t in event['rebounds'][c]}
            for lab,l,r in [('full',0,j),('pre',0,i),('post',i,j)]:
                # First day only. The outstanding amounts on retries are not counted twice.
                sel=[v0 for v0 in st['entries'] if v0[0]==v0[2] and v0[2] in starts and l<=v0[0]<r]
                st['restart'][lab]=dict(orders=len(sel),covered=1-sum(t[5] for t in sel)/sum(t[4] for t in sel),edge=sum(t[6] for t in sel))
    episodes={}
    for c in COST:
        episodes[c]={}
        for lab in ['full','pre','post']:
            rows=[t for t in event['rebounds'][c] if lab=='full' or (t['resume']<HYPE)==(lab=='pre')]
            for horizon in ['one','three']:
                for direction in ('up','down'):
                    selected=[v['windows'][horizon] for v in rows if (v['windows'][horizon]['move']>0)==(direction=='up')]
                    episodes[c][lab+'/'+horizon+'/'+direction]=dict(n=len(selected),delta={k:sum(s['profits'][k]-s['profits'][GROUPS[0]] for s in selected) for k in [A,V17,V18,*GROUPS,variant('26-price')]})
    lines=['# V25 至 V28 恢复报价实验 @0.1.0','','2021-10-06 至 2026-12-22，固定 75000 U。以2025-09-05共同收盘分段。V7 日收益代理。双成本10和30基点。','','|版本|成本|年化|逐日回撤|Calmar|对84现金差U|对18差U|对18无HYPE|对18有HYPE|首轮恢复覆盖|','|---|---|---|---|---|---|---|---|---|---|']
    for k,t in stats.items():
        for c,v0 in t.items():
            a=v0['fixed'];b=stats[V18][c]['fixed'];e=stats[A][c]['fixed']
            pre,post=[a['phase'][l]['pnl']-b['phase'][l]['pnl'] for l in ['pre','post']]
            lines.append(f"|{k}|{c}|{a['cagr']:.2%}|{a['calendar_dd']:.3%}|{a['calmar']:.3f}|{a['pnl']-e['pnl']:+.2f}|{a['pnl']-b['pnl']:+.2f}|{pre:+.2f}|{post:+.2f}|{a['restart']['full']['covered']:.2%}|")
    lines+=['','## 事后反弹分组','','从北京时间08首挂到下个共同收盘或最多三期，用恢复目标币篮涨跌作标签，止于再清仓或下一次恢复。统计相应组合实际模拟现金差，单位 U。标签不参与决策。','','|成本|分段/期限/方向|次数|V26对25|V27对25|V28对25|','|---|---|---|---|---|---|']
    for c,d0 in episodes.items():
        for name,v0 in d0.items():lines.append(f"|{c}|{name}|{v0['n']}|"+'|'.join(f"{v0['delta'][k]:+.2f}" for k in GROUPS[1:])+'|')
    d.save(ROOT18,proto,dict(results=stats,pbo=hist,family=family,dsr=dsr,audits=audits,episode_summary=episodes,
        audit=digest(Path(__file__)),episodes=digest(ROOT18/'episodes.json'),ablation=digest(ROOT18/'ablation.json')),dict(dates=ds,paths=ledger,stress_paths=paths1),lines)
if __name__=='__main__':run()
