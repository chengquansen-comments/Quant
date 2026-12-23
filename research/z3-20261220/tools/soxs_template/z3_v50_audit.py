"""V41-49 paired post-close offset controls."""
from .z3_v50_replay import *
from . import z3_v50_replay as s0,z3_v18_audit as prioraudit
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
    lines=['# V50 至 V56 收盘后波动与涨跌调价 @0.1.0','','基准 '+B+'。固定 75000 USDT，2021-10-06 至 2026-12-22。V7 采用冻结日收益代理。主压成本 10 和 30 基点，美股收盘到北京07:59的行情只用于北京08时首挂偏离；V18同锚同窗。累计现金差以 U 计。','','|配置|成本|收益指数年化|逐日回撤|共同Calmar|全期差|无HYPE差|有HYPE差|名义覆盖|08前成交占请求|','|---|---|---|---|---|---|---|---|---|---|']
    for k,rec in stats.items():
        for c,variants in rec.items():
            m=variants['fixed'];b=stats[B][c]['fixed']
            t=full[k][c];nav=np.array(t['nav'])
            m['capture']=z.stats(ds,nav,np.array(ledger[B][c]['nav']))['capture']
            m['delta']=diff=m['pnl']-b['pnl']
            trace=np.array(m['trace'])
            cuts=trace.sum(axis=0)
            assert abs(cuts[:2].sum()-m['all']['requested'])<1e-4
            assert np.all(trace[:,4:6]<=trace[:,2:4]+1e-6)
            assert np.all(trace[:,2:4]<=trace[:,:2]+1e-6)
            assert not trace[:,4:6].any()
            m['early']=early=float(cuts[4:6].sum()/cuts[:2].sum())
            m['early_buy']=float(cuts[4]/cuts[0]);m['early_sell']=float(cuts[5]/cuts[1])
            m['edge']=float(cuts[6:].sum())
            m['edge_delta']=m['edge']-b['edge']
            m['fund_delta']=m['funding']-b['funding']
            m['fee_delta']=b['fees']-m['fees']
            m['exposure_delta']=diff-m['edge_delta']-m['fund_delta']-m['fee_delta']
            pre,post=[m['phase'][tag]['pnl']-b['phase'][tag]['pnl'] for tag in ['pre','post']]
            assert abs(pre+post-diff)<1e-5
            lines.append(f"|{k}|{c}|{m['cagr']:.2%}|{m['calendar_dd']:.3%}|{m['calmar']:.3f}|{diff:+.2f}|{pre:+.2f}|{post:+.2f}|{m['all']['coverage']:.2%}|{early:.2%}|")
    lines+=['','## 执行与风险差异','','同一口径下相对08时。撤前三为原13个区间按双成本平均相对对数增量换回对照，保留后续库存。旧锚列按历史纽约成交价和振幅重跑。','','|配置|成本|撤前三U|5万差U|10万差U|延迟差U|复利Calmar差|触穿差U|旧锚差U|','|---|---|---|---|---|---|---|---|---|']
    for k in GROUPS:
        for c in COST:
            a,b0=stats[k][c],stats[B][c]
            fields=[audits[k][c]['top']['delta']]+[a[t]['pnl']-b0[t]['pnl'] for t in ['small','large','delay']]+[a['compound']['calmar']-b0['compound']['calmar']]+[a[t]['pnl']-b0[t]['pnl'] for t in ['touch','proxy']]
            lines.append('|'+k+'|'+c+'|'+'|'.join(f'{u:+.3f}' for u in fields)+'|')
    lines+=['','## 截止时点与采样敏感性','','现金净差 U，均对 V18。小时只取北京07时前的完整小时。','','|版本|成本|1分钟|5分钟截至07:55|5分钟截至07:00|完整小时截至07:00|','|---|---|---|---|---|---|']
    for k in GROUPS:
        for c in COST:
            fields=[stats[k][c][t]['pnl']-stats[B][c][t]['pnl'] for t in ['one','five','early','hour']]
            lines.append('|'+k+'|'+c+'|'+'|'.join(f'{v:+.2f}' for v in fields)+'|')
    for k in VAR:
        for c in COST:stats[k][c]['fixed'].pop('trace')
    d.save(ROOT18,proto,dict(results=stats,pbo=hist,family=family,dsr=dsr,audits=audits,
        features=digest(ROOT18/'signals.json'),audit=digest(Path(__file__)),ablation=digest(ROOT18/'ablation.json')),dict(dates=ds,paths=ledger,stress_paths=paths1),lines)
if __name__=='__main__':run()
