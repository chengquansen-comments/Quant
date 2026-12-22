"""Shared Z2 robustness audit of V18 ablations and post-hoc followups."""
from .z3_v18_replay import *
from . import z3_v18_replay as s0,z3_v18_follow as s1,z3_v18_ablate as ab
from .z3_priorityflip_audit import oldaudit
import math
CASES={k:v for k,v in (VAR|s1.NEW).items() if k not in core.CASES and k!=A}
CENTERS=GROUPS+s1.GROUPS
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
    method=FunctionType(oldaudit.probabilities.__code__,dict(vars(oldaudit),CASES=prevset,CENTERS=CENTERS))
    hist,dsr,family=method(joint,dates[:-2])
    def mat(c):
        return np.column_stack([np.diff(t[k][c]['nav'])/t[k][c]['nav'][:-1] for k in CASES])
    m={c:mat(c) for c in COST}
    for start,lab in ((126,'full'),(dates.index(HYPE),'hype')):
        for n in [6,8]:
            hist[lab+str(n)]=gate.audit.pbo({c:u[start:] for c,u in m.items()},n,list(CASES))
    return hist,{k:dsr[k] for k in set(CASES)|set(CENTERS)},family

def attribution(stats):
    result={}
    for c in COST:
        result[c]={}
        for phase in ['full','pre','post']:
            def cash(m):return stats[ident(m)][c]['fixed']['phase'][phase]['pnl']
            def value(bit,fast):
                return sum((cash(m+fast+bit)-cash(m+fast))/(5*math.comb(4,m.bit_count())) for m in range(32) if not m&bit)
            rows={name:dict(direct=cash(bit)-cash(0),alone=value(bit,0),conditional=value(bit,32),remove=cash(63)-cash(63-bit)) for name,bit in zip(NAMES0,SINGLES)}
            for col,t in [('alone',0),('conditional',32)]:
                assert abs(sum(row[col] for row in rows.values())-cash(t+31)+cash(t))<1e-6
            result[c][phase]=dict(rows=rows,wait=cash(63)-cash(32),fast=cash(32)-cash(0),alone=cash(31)-cash(0),total=cash(63)-cash(0))
    return result
def run():
    ds,plans=paths();i=ds.index(HYPE);j=len(ds)-1
    proto=freeze()
    ledger={};stats={};full={}
    for study,variants in ((s0,VAR),(s1,s1.NEW)):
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
                if k in [A,*CENTERS]:
                    for tag in TYPES[1:]:a[tag]=study.load0(k,c,tag)['stats']
    attr=attribution(stats)
    hist,dsr,family=probs(ledger,ds)
    print('family',len(family),[(name,v['pbo']) for name,v in hist.items()],flush=True)
    audits={};abat={};paths1={}
    for study in (s0,s1):
        data=read_json(study.ROOT18/'ablation.json');abat[study.ROOT18.name]=data
        assert data['code']==digest(Path(ab.__file__))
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
    data=abat[ROOT18.name]
    drops={}
    for lab in ['all','pre','post']:
        for c in COST:
            t=load0(V18,c,'joint'+lab)['path']
            paths1['joint/'+lab+'/'+c]=t['nav']
            l,r={'all':(0,j),'pre':(0,i),'post':(i,j)}[lab]
            drops[lab+'/'+c]=part(t,ds,l,r)['pnl']-part(full[V17][c],ds,l,r)['pnl']
    lines=['# V18 首建起因与压力检验 @0.1.0','','固定 75000 U，2021-10-06 至 2026-12-22，2025-09-05 收盘分界。主压 10 / 30 基点。V7 冻结日收益代理。现金差相对 '+A+'。','','|版本|成本|年化|逐日回撤|共同Calmar|全期差U|无HYPE|有HYPE|','|---|---|---|---|---|---|---|---|']
    for study,variants in ((s0,VAR),(s1,s1.NEW)):
        for k in variants:
            for c in COST:
                u,v=[stats[t][c]['fixed'] for t in (k,A)]
                delta=[u['phase'][t]['pnl']-v['phase'][t]['pnl'] for t in ('full','pre','post')]
                lines.append(f"|{k}|{c}|{u['cagr']:.2%}|{u['calendar_dd']:.3%}|{u['calmar']:.3f}|"+'|'.join(f'{x0:+.2f}' for x0 in delta)+'|')
        lines+=['','后续反证按原基础账本的交叉比较。',''] if study==s1 else []
    lines+=['','## 保留主动加仓提速后的五类等待贡献','','|成本|区间|分类|单独对84|固定提速后的Shapley|去掉该类的原贡献|','|---|---|---|---|---|---|']
    for c in COST:
        for phase,seg in attr[c].items():
            for n0,r in seg['rows'].items():lines.append(f"|{c}|{phase}|{n0}|{r['direct']:+.2f}|{r['conditional']:+.2f}|{r['remove']:+.2f}|")
    for folder in [ROOT18,s1.ROOT18]:
        protocol=read_json(folder/'protocol.json')
        use=VAR if folder==ROOT18 else s1.NEW
        sub={k:stats[k] for k in use}
        body=dict(results=sub,attribution=attr,audits=audits,pbo=hist,dsr=dsr,family=family,birth_removals=drops,ablation=digest(folder/'ablation.json'),audit=digest(Path(__file__)))
        if folder==s1.ROOT18:
            sub.update({k:stats[k] for k in [V18,A]})
        d.save(folder,protocol,body,dict(dates=ds,paths={k:ledger[k] for k in sub},stress_paths=paths1 if folder==ROOT18 else {}),lines)
    print('complete',drops)
if __name__=='__main__':run()
