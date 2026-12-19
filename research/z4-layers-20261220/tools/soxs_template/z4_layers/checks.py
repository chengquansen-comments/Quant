"""Recompute expanding training choices, counterfactuals and cumulative family diagnostics."""
from layers import *
def family_test(results):
    prior=read_json(PATH/'protocol.json')['parameters']['prior']
    old=unpack(STUDY,'returns-cumulative')
    family={}
    for scope,keys in [('local',KEYS[1:]),('cumulative',prior+KEYS[1:])]:
        mats={}
        for c in COST:
            m=rates(np.column_stack([results[c][k]['path']['nav'] for k in KEYS[1:]]))[126:]
            if scope=='cumulative':
                m=np.column_stack([old[c],rates(unpack(BRIDGE,c)['path']['nav'])[126:],m])
            assert m.shape==(1174,len(keys))
            mats[c]=m
        pack(PATH,'matrix-'+scope,mats)
        pbo={}
        for blocks in (6,8):
            study=audit.audit.pbo(mats,blocks,keys)
            ties=0
            for v in study['splits']:
                ix=np.concatenate([np.array_split(np.arange(1174),blocks)[j] for j in v['in_blocks']])
                score=np.minimum(*[audit.audit.batch_calmar(m[ix]) for m in mats.values()])
                ties+=int(np.count_nonzero(np.isclose(score,score.max(),rtol=0,atol=1e-12))>1)
            pbo[str(blocks)]=study|dict(ties=ties)
        family[scope]=dict(keys=keys,pbo=pbo,dsr={k:{c:audit.dsr(m,keys.index(k),len(keys)) for c,m in mats.items()} for k in KEYS[1:]})
    return family
def checks(ds,data,table,results,summary):
    blocks=read_json(PATH/'protocol.json')['parameters']['events']
    picks={};walk={};omit={}
    for k in ['all']+NODES:
        picks[k]={}
        for i in range(630,len(ds)-1,126):
            def score(j):return min(audit.engine.nav_stats(l[j]['path']['nav'][126:i+1],ds[126:i+1])['calmar'] for l in results.values())
            selected=max(KEYS[1:] if k=='all' else [k]+NEAR[k],key=score)
            picks[k][i]=dict(winner=selected,train_end=ds[i],activate=ds[i+1],end=ds[min(i+127,len(ds)-1)])
    for c in COST:
        book=table[c]
        def replay(k,swaps):
            w,v,_=[p.copy() for p in book[k]]
            for i,j,t in swaps:w[i:j],v[i:j]=book[t][0][i:j],book[t][1][i:j]
            return execute(data,ds,(w,v,v),c)[1]
        ref=results[c]['O0']['path']['nav']
        walk[c]={'O0':audit.engine.nav_stats(ref[631:],ds[631:])};omit[c]={}
        for key,selected in picks.items():
            y=replay('O0' if key=='all' else key,[(i+1,min(i+127,len(ds)-1),v['winner']) for i,v in selected.items()])
            walk[c][key]=audit.engine.nav_stats(y['nav'][631:],ds[631:])|dict(nav=y['nav'])
        for k in NODES:
            remove={rank[k]['concentration']['best'] for rank in summary.values()}
            omit[c][k]={}
            for i,j in blocks:
                if ds[i] in remove:
                    l=replay(k,[(i,j,'O0')]);omit[c][k][ds[i]]=stats(ds,l)|dict(nav=l['nav'])
        print(c,'replays complete',flush=True)
    return dict(walk=walk,picks=picks,omit=omit)
def evaluate(summary,fam,verification):
    out={};pb=fam['cumulative']
    for k in NODES:
        def better(j):return all(l[j]['metrics']['calmar']>l['O0']['metrics']['calmar'] for l in summary.values())
        matched=all(l[k]['metrics']['calmar']>l[k]['match']['gross']['calmar'] for l in summary.values())
        late=all(l[k]['delay']['metrics']['calmar']>l['O0']['delay']['metrics']['calmar'] for l in summary.values())
        walk=all(l[k]['calmar']>l['O0']['calmar'] for l in verification['walk'].values())
        removal={c:{t:r['calmar']>summary[c]['O0']['metrics']['calmar'] for t,r in o[k].items()} for c,o in verification['omit'].items()}
        trial=audit.decide({c:l[k]['windows'] for c,l in summary.items()},pb['dsr'][k],pb['pbo']['8']['pbo'],[better(j) for j in NEAR[k]],matched,late,better(k),
          complete=False,independent_events={c:l[k]['events'] for c,l in summary.items()},omissions=removal,walk_forward=walk,forward=None,
          original_limits=all(l[k]['metrics']['ES99']<=l['O0']['metrics']['ES99'] and l[k]['execution']['risk']['days']<=l['O0']['execution']['risk']['days'] for l in summary.values()))
        trial.update(neighbor_rate=sum(better(j) for j in NEAR[k])/2,observed_pbo=audit.gate(pb['pbo']['8']['pbo']<=.20),
            observed_dsr=audit.gate(min(v['adjusted'] for v in pb['dsr'][k].values())>=.95),omit=removal)
        out[k]=trial
    return out
def run():
    seed()
    ds,args=d.prepare();_,dates,data=tape.load(ds);assert dates==ds
    tables={c:plans(c,args[c],ds)[0] for c in COST}
    print('audit inputs ready',flush=True)
    for _ in range(360):
        if (PATH/'stress-historical-A5.json.gz').exists():break
        time.sleep(2)
    results={c:{k:unpack(PATH,c+'-'+k) for k in KEYS} for c in COST}
    family=family_test(results)
    jm.write_frozen(PATH/'family.json',clean(family))
    summary={c:account(ds,c,t|{'A0':t['O0']}) for c,t in results.items()}
    for c in COST:summary[c].pop('A0')
    pack(PATH,'comparisons',summary)
    print('statistics ready',flush=True)
    replay=checks(ds,data,tables,results,summary)
    pack(PATH,'replays',replay)
    jm.write_frozen(PATH/'gates.json',clean(evaluate(summary,family,replay)))
if __name__=='__main__':run()
