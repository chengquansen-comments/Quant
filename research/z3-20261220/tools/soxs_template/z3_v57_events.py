"""Risk dollars left on unfilled exits, anti-concentration and full-account stress proxies."""
from .z3_v57_replay import *
from . import z3_v57_replay as engine57
EX=ROOT/'z3-v57-risk_20261223'
PRIMARY=[GROUPS[i] for i in [0,1,2,5]]
def run():
    EX.mkdir(exist_ok=True)
    ds,plans=paths();h=ds.index(HYPE)
    proto=read_json(ROOT18/'protocol.json')
    a=read_json(ROOT18/'results.json');stats=a['results']
    episodes=sorted(set(v['i'] for c in COST for v in stats[B][c]['fixed']['exits']))
    groups=[]
    for i in episodes:
        if not groups or i-groups[-1][-1]>21 or (groups[-1][0]<h<=i):groups.append([])
        groups[-1].append(i)
    proto.update(strategy_id='z3-v57-risk',variants={k:NEW[k] for k in PRIMARY},
        scoring='按上轮协议，V18实际清仓请求按21个共同决策间隔合并，分界拆开，整段仅替换清仓报价，按两成本平均现金贡献取正段前三，保留行情与库存。另单独恢复2024-08-02。补充风险归因：08首挂时估值冻结，其他仓和新增按原压力，按各币未成交量逐档重算应清残仓压力，区分初始、1小时和期限末。初始模型为预估分档情景，不解释成真实强平概率。危机按指定3/5/7%逐日标签，取最多两个收益期并集。')
    proto['data_visibility'].update(risk=digest(Path(__file__)),base57=z.pool.shared.old.verified(ROOT18))
    jm.write_frozen(EX/'protocol.json',proto)
    def cash(k,c,tag='fixed'):
        v=np.array(load0(k,c,tag)['path']['nav']);pnl=SIZE*np.diff(v)/v[:-1]
        return np.array([pnl.sum(),pnl[:h].sum(),pnl[h:].sum()])
    aug=ds.index('2024-08-02')
    jobs=[(k,c,'episode'+str(n),[(cohort[0],cohort[-1]+1,B)]) for k in PRIMARY for c in COST for n,cohort in enumerate(groups)]
    record={};ledger={}
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        run_batch(jobs,pool)
        more=[]
        for k in PRIMARY:
            effects=[{c:(cash(k,c)-cash(k,c,'episode'+str(l))).tolist() for c in COST} for l in range(len(groups))]
            score=lambda j:sum(effects[j][c][0] for c in COST)
            pick=sorted([j for j in range(len(effects)) if score(j)>1e-6],key=score,reverse=True)[:3]
            record[k]=dict(effects=effects,top=pick)
            for c in COST:
                more.append((k,c,'aug',[(aug,aug+1,B)]))
                for n in [1,3]:more.append((k,c,'revert'+str(n),[(groups[l][0],groups[l][-1]+1,B) for l in pick[:n]]))
        run_batch(more,pool)
    for k in PRIMARY:
        for c in COST:
            m=record[k][c]={}
            for t in ('fixed','revert1','revert3','aug'):
                m[t]=(cash(k,c,t)-cash(B,c)).tolist()
                if t!='fixed':ledger[k+'/'+c+'/'+t]=load0(k,c,t)['path']['nav']
            if record[k]['top']:np.testing.assert_allclose(np.array(m['fixed'])-m['revert1'],record[k]['effects'][record[k]['top'][0]][c],atol=1e-5)
    table=base.engine.TABLE
    risk={};crisis={}
    for c in COST:
        for k in [B,*GROUPS]:
            t=stats[k][c]['fixed']['exits']
            levels=risk.setdefault(k,{})[c]={}
            for i in sorted(set(o['i'] for o in t)):
                sells=[o for o in t if o['i']==i]
                row=sells[0];eq=row['eq'];remaining=row['pressure']-row['released']
                points=[]
                for field in ('requested','first_hour_left','left'):
                    notionals=np.zeros(7)
                    for o in sells:notionals[o['j']]=o[field]
                    points.append(remaining+float(g.stress(notionals[None,:]/eq,g.SEVERE,eq,table)[0]))
                assert abs(points[0]-row['pressure'])<1e-9
                assert points[0]+1e-10>=points[1]>=points[2]-1e-10
                levels[ds[i]]=dict(usage=points,other=remaining,exit_risk_u=[(u-remaining)*eq for u in points],allflat=row['allflat'])
        for threshold in (.03,.05,.07):
            hits={o['i'] for o in stats[B][c]['fixed']['exits'] if o['decline']!=None and o['decline']>=threshold}
            mask=np.zeros(len(ds)-1,bool)
            for i in hits:mask[i:i+2]=True
            count=int(np.ceil(mask.sum()*.2))
            def pnl(k):
                nav=np.array(load0(k,c)['path']['nav'])
                return SIZE*np.diff(nav)/nav[:-1]
            b=pnl(B)
            out=crisis.setdefault(c,{})[str(threshold)]=dict(groups=sum(bool(hits.intersection(g0)) for g0 in groups),dates=[ds[i] for i in sorted(hits)],rows={})
            for k in [B,*GROUPS]:
                y=pnl(k)
                out['rows'][k]=dict(tail=float(-np.sort(y[mask])[:count].mean()),difference=float((y-b)[mask].sum()),non_crisis=float((y-b)[~mask].sum()))
    lines=['# 退出压力与离群事件 @0.1.0','','相对 '+B+'。仅换回对照报价，保留行情和后续库存。金额均为 U。','','|配置|成本|净差|撤最佳|撤前三|仅撤2024-08-02|','|---|---|---|---|---|---|']
    for k,v in record.items():
        for c in COST:lines.append('|'+k+'|'+c+'|'+'|'.join(f"{v[c][t][0]:+.2f}" for t in ('fixed','revert1','revert3','aug'))+'|')
    lines+=['','## 退出压力代理','','冻结首挂价格与其他持仓，应清未平部分再跌40%并计分档维持保证金。下列为各方案有清仓请求日的均值。尾部列为 V18 清仓后24小时下跌至少5%对应两期并集中的最差20%收益期平均损失。','','|配置|成本|请求日|首挂压力均值|1小时后|到期|危机期损益差|非危机差|尾部损失|','|---|---|---|---|---|---|---|---|---|']
    for k,items in risk.items():
        for c,v in items.items():
            x0=crisis[c]['0.05']['rows'][k]
            means=np.mean([r['exit_risk_u'] for r in v.values()],axis=0)
            lines.append('|'+k+'|'+c+'|'+str(len(v))+'|'+'|'.join(f'{t:.2f}' for t in (*means,x0['difference'],x0['non_crisis'],x0['tail']))+'|')
    d.save(EX,proto,dict(results=record,groups=groups,risk=risk,crisis=crisis),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()
