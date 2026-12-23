"""V57-59 paired post-close offset controls."""
from .z3_v57_replay import *
from . import z3_v57_replay as s0,z3_v18_audit as prioraudit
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
    parent=read_json(expiry.ROOT18/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in expiry.NEW})
    prevset.update(expiry.NEW)
    parent=read_json(prev35.ROOT18/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in prev35.NEW})
    prevset.update(prev35.NEW)
    parent=read_json(first41.ROOT18/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in first41.NEW})
    prevset.update(first41.NEW)
    parent=read_json(past50.ROOT18/'ledger.json')['paths']
    joint.update({k:{c:{'nav':parent[k][c]['nav'][:-2]} for c in COST} for k in past50.NEW})
    prevset.update(past50.NEW)
    method=FunctionType(oldaudit.probabilities.__code__,dict(vars(oldaudit),CASES=prevset,CENTERS=CENTERS))
    hist,dsr,family=method(joint,dates[:-2])
    def mat(c):
        return np.column_stack([np.diff(t[k][c]['nav'])/t[k][c]['nav'][:-1] for k in CASES])
    m={c:mat(c) for c in COST}
    for start,lab in ((126,'full'),(dates.index(HYPE),'hype')):
        for n in [6,8]:
            hist[lab+str(n)]=gate.audit.pbo({c:u[start:] for c,u in m.items()},n,list(CASES))
    for n in [6,8]:hist['pre'+str(n)]=gate.audit.pbo({c:u[126:dates.index(HYPE)] for c,u in m.items()},n,list(CASES))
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
                if k in [B,*CENTERS]:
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
    lines=['# V57 至 V59 退出报价 @0.1.0','','对照 '+B+'。固定75000 U的2021-10-06到2026-12-22连续账本。日线决策，08时首挂，V7冻结收益代理。成本10及30基点。名义以08时开价代理。','','|版本|成本|年化|回撤|Calmar|全期差U|无HYPE|有HYPE|清仓覆盖|清仓首小时覆盖|未平风险小时|','|---|---|---|---|---|---|---|---|---|---|---|']
    def profile(rows):
        total=sum(v['requested'] for v in rows)
        if not total:return None
        return dict(orders=len(rows),total=total,coverage=1-sum(v['left'] for v in rows)/total,
              hour=1-sum(v['first_hour_left'] for v in rows)/total,pending=sum(v['left']>.01 for v in rows),
              left=sum(v['left'] for v in rows),miss_loss=sum(v['miss_loss'] for v in rows),drag=sum(v['cost_vs_entry'] for v in rows),
              weighted_hours=sum(v['requested']*v['wait'] for v in rows)/total/60.,near=sum(v['near'] for v in rows)/total)
    for k,rec in stats.items():
        for c,variants in rec.items():
            m=variants['fixed'];b=stats[B][c]['fixed']
            m['capture']=z.stats(ds,np.array(ledger[k][c]['nav']),np.array(ledger[B][c]['nav']))['capture']
            m['delta']=diff=m['pnl']-b['pnl'];m['profile']={}
            for label,lo,hi in [('full',0,j),('pre',0,i),('post',i,j)]:
                support0=[v for v in m['exits'] if lo<=v['i']<hi]
                for reason in ('all','single','both'):
                    sel=[v for v in support0 if reason=='both' or v['allflat']==(reason=='all')]
                    m['profile'][label+'/'+reason]=profile(sel)
            v=m['profile']['full/both']
            pre,post=[m['phase'][t]['pnl']-b['phase'][t]['pnl'] for t in ('pre','post')]
            assert abs(pre+post-diff)<1e-5
            lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['calendar_dd']:.3%}|{m['calmar']:.3f}|{diff:+.2f}|{pre:+.2f}|{post:+.2f}|{v['coverage']:.2%}|{v['hour']:.2%}|{v['weighted_hours']:.2f}|")
    lines+=['','## 危机诊断','','按 V18 原有清仓请求，若首挂至24小时后该币跌幅不低于 5%，列出同日同币的净卖价改善，单位 U。成交按模拟价，残量按24小时末价格标记，费用和资金费另计。正值为相对V18改善。','','|日期|币种|类型|跌幅|V18未平U|V57|V58|V59|V59单价|','|---|---|---|---|---|---|---|---|---|']
    exitcmp={}
    for c in COST:
        fixed=stats[B][c]['fixed']['exits']
        maps={k:{(v['i'],v['j']):v for v in stats[k][c]['fixed']['exits']} for k in GROUPS}
        diag0=exitcmp[c]={}
        for limit in (.03,.05,.07):
            wing=[v for v in fixed if v['decline'] is not None and v['decline']>=limit]
            comparable=[v for v in wing if all((v['i'],v['j']) in m for m in maps.values())]
            def spread(k,v):
                a=maps[k][v['i'],v['j']]
                return v['cost_vs_entry']-a['cost_vs_entry']*v['requested']/a['requested']
            diag0[str(limit)]=dict(n=len(wing),paired=len(comparable),values={k:sum(spread(k,v) for v in comparable) for k in GROUPS})
            if c=='main' and limit==.05:
                for v in comparable:
                    lines.append(f"|{v['day']}|{SYMS[v['j']]}|{'整仓' if v['allflat'] else '单腿'}|{v['decline']:.2%}|{v['left']:.0f}|"+'|'.join(f'{spread(GROUPS[n],v):+.1f}' for n in (0,1,2,5))+'|')
    d.save(ROOT18,proto,dict(results=stats,pbo=hist,family=family,dsr=dsr,audits=audits,exitcmp=exitcmp,
        audit=digest(Path(__file__)),ablation=digest(ROOT18/'ablation.json')),dict(dates=ds,paths=ledger,stress_paths=paths1),lines)
if __name__=='__main__':run()
