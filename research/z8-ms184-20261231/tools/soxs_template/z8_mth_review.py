"""MS139 eligibility. The verdict deliberately has no notional-matched input."""
from .z8_mth_run import *
out=home/'04-review'
parents={'124E':(base124.home/'09-audit-r1',D0.dd,'39S',['125L','125U']),'129E':(parentRun.home/'08-audit',E0.dd,'124E',['130L','130H']),'134C':(FA.audit,F.dd,'124E',['135L','135H'])}
def num(t,k):return float(t[k])
def only(rows,**kw):
    v=pick(rows,**kw);assert len(v)==1,(kw,len(v))
    return v[0]
def grade(v):
    if not v or not all(r['matched']=='1'for r in v):return None
    return bool(len(v)==2 and all(num(r,'excessCM')>1.e-10 and num(r,'relative')>=-1.e-10 and num(r,'sortino')>=num(r,'otherSortino')-1.e-10 and num(r,'dd')<=num(r,'otherDD')+1.e-10 for r in v))
def gate_arm(k,t):
    raw=table(stats,'metrics')
    factory,ablate,parent,ns=parents[k]
    gates=[]
    def test(item,flag,description):
        status=rb.gate(flag)
        gates.append(dict(key=k,gate=item,verdict=status,rule=description))
    for ph in ('full','late'):
        r=pick(t['returns'],phase=ph,key=k,ref='E')
        test('vol-'+ph,grade(r),'训练波动率相对误差不超过0.5%，两成本各自 Calmar 提高，收益、日历回撤与索提诺不劣')
    v=pick(raw,key=k,phase='full');b=pick(raw,key='E',phase='full')
    test('same-capital',all(num(j,'excessCM')>1.e-10 and num(j,'relative')>=0 and num(j,'dd')<=num(h,'dd')+1.e-10 and num(j,'sortino')>=num(h,'sortino')-1.e-10 for j,h in zip(v,b)),'原版同本金全窗四项守住，双成本 Calmar 提高')
    test('material',all(num(j,'cagr')-num(h,'cagr')>=.2 for j,h in zip(v,b)) or all(num(h,'dd')-num(j,'dd')>=.05 for j,h in zip(v,b)),'保留历轮重大改善线，同本金年化双档至少增加20点或回撤至少少5点')
    for ph in ('full','pre','post','late'):
        test('PBO-'+ph,num(only(t['pbo'],phase=ph,scope='union',blocks='8'),'pbo')<=.2,'可比历史族八分块不超过20%')
    vv=pick(t['dsr'],scope='union',phase='full',key=k)
    test('DSR',all(min(num(v,'iid'),num(v,'adjusted'))>=.95 for v in vv)if len(vv)==2 else None,'原始及自相关校正双档至少95%')
    for basis in ['original','matched']:
        for ph in ['full','pre','post']:
            for w in (126,252):
                vv=pick(t['windows'],phase=ph,key=k,series=basis,width=w)
                test(basis+'-'+str(w)+'-'+ph,all(r['wins']/r['count']>=.60 for r in vv) if len(vv)==4 and min(r['count']for r in vv)>=4 else None,'首尾各四个以上完整窗，两个成本的 Calmar 胜率均至少60%')
        r=pick(t['concentration'],key=k,series=basis)
        test(basis+'-events',all(v['top1']<=.3 and v['top3']<=.6 for v in r)if len(r)==2 and min(v['positive']for v in r)>=5 else None,'对正式版本至少5个正贡献段，最大和前三占比不超过30%及60%')
    original_gates=table(factory,'gates')
    originals={q['item']:q['verdict'] for q in original_gates}
    for item in ('neighbors','withdraw1','walk'):
        test('source-'+item,{'通过':True,'未通过':False}.get(originals[item]),'原版本相对 '+cls(parent)+' 的邻域、撤最佳或滚动选模独立反证，保留冻结结论')
    test('formal-rollback',None,'对正式版本的最佳段已有会计剔除，缺跨油仓映射的逐单切回')
    for basis in ('raw','calibrated'):
        rows=pick(t['risk'],key=k,series=basis,phase='full')
        test(basis+'-safety',False if any(num(r,'hits')>0 for r in rows)else (True if len(rows)==12 and all(int(r['complete'])for r in rows) else None),'1.3倍情景六种执行×双成本，日级与分钟均不允许资金缺口')
        test(basis+'-heavy',all(only(t['heavy'],key=k,series=basis,cost=c)['hits']<=int(only(t['heavy'],key='129E',series='raw',cost=c)['hits'])for c in costs),'1.5倍固定本金超限日期并集不多于原 MS129E')
        d=pick(t['conditions'],series=basis,key=k,phase='full',case='single')
        test(basis+'-lag',all(num(r,'excessCM')>0 and num(r,'relative')>0 for r in d)if len(d)==2 else None,'与同延迟的 MS109b 比较，双成本终值和 Calmar 均领先')
    test('forward',None,'冻结后没有独立前瞻证据')
    t['verdicts'].extend(gates)
    q=pick(t['returns'],phase='late',key=k,ref='E')
    t['rank'].append(dict(key=k,low=min(num(row,'calmar')for row in q),minCMdiff=min(num(row,'excessCM')for row in q),lowBase=min(num(row,'otherCM')for row in q),economic=rb.gate(grade(q)),rawSafety=only(gates,gate='raw-safety')['verdict'],fitSafety=only(gates,gate='calibrated-safety')['verdict'],final=rb.verdict({v['gate']:v['verdict']for v in gates}),failures=sum(v['verdict']==rb.FAIL for v in gates),missing=sum(v['verdict']==rb.UNKNOWN for v in gates)))
def stats_comparison(t):
    for c in costs:
        y=full(c,'E')
        for k in CAND:
            for basis,x in [('original',full(c,k)),('matched',load(fit/f'{c}-{k}-E.npz'))]:
                for ph,(l,r)in segments.items():
                    if ph in ('full','pre','post','late','actual'):
                        for w in (126,252):
                            for tail in (False,True):
                                info=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],w,tail)
                                t['windows'].append(dict(cost=c,key=k,series=basis,phase=ph,width=w,tail=int(tail),count=info['count'],wins=info['wins'],joint=sum(d['joint']for d in info['rows']),rem=info['remainder'],status=info['status']))
                    cash=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                    flat=lambda w:np.prod(1+w['rows'][l:r,:2].sum(1))
                    ndays=(date.fromisoformat(dates[r])-date.fromisoformat(dates[l])).days
                    count=int(sum(x['turn'][l:r]>1.e-10))
                    t['attribution'].append(dict(cost=c,key=k,series=basis,phase=ph,crypto=cash[0],semi=cash[1],third=cash[2],total=sum(cash),sameReserve=flat(x)/flat(y)-1,turnoverIntervals=count,annualIntervals=count*365.25/ndays))
                diff=np.diff(np.log(x['nav']/y['nav']));diff[abs(diff)<1.e-12]=0
                ev={dates[l]+'_'+dates[r]:diff[l:r].sum()for l,r in breaks}
                sign=rb.concentration(ev)
                vals=sorted([v for v in ev.values()if v>0],reverse=True)
                t['concentration'].append(dict(cost=c,key=k,series=basis,**sign,without1=np.expm1(sum(diff)-sum(vals[:1])),without3=np.expm1(sum(diff)-sum(vals[:3]))))
                for label,q in ev.items():t['events'].append(dict(cost=c,key=k,series=basis,event=label,log=q,relative=np.expm1(q),without=np.expm1(diff.sum()-q)))
                if basis=='matched':
                    for i,(day,val)in enumerate(zip(dates,x['nav'])):t['nav'].append(dict(key=k,cost=c,i=i,day=day,nav=val,base=y['nav'][i]))
                    for i,val in enumerate(x['cal']):t['calendar'].append(dict(key=k,cost=c,i=i,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),nav=val,base=y['cal'][i]))
                if basis=='original':
                    for v in t['windows']:
                        if v['key']==k and v['cost']==c and v['series']==basis:
                            j=only(t['clock_ref'],phase=v['phase'],width=str(v['width']),key=k,ref='E',tail=str(v['tail']),cost=c)
                            assert int(j['wins'])==v['wins']
def run():
    if check(out):return
    assert all(check(p)for p in [plan,fit,deep])
    seal(out,'assessment',[plan,fit,deep,stats,tests,report138.summary],dict(primary='MS109b',score='审批结论完全由等风险组合、原策略与非名义稳健性证据给出。此入口没有等名义归因输入。分组和时序以原对照留档，缺失与失败分列。'))
    try:
        t=defaultdict(list)
        t['returns']=both(fit,'results')
        t['clock_ref']=table(stats,'fixed');t['pbo']=table(stats,'pbo');t['dsr']=table(stats,'dsr')
        t['rawmetrics']=table(stats,'metrics')
        for series,rows in [('raw',table(report138.summary,'stress')),('calibrated',both(deep,'performance'))]:
            for v in rows:
                if v['key'] in CAND:t['conditions'].append(dict(series=series,**{q:v[q]for q in ['cost','key','case','phase','relative','excessCM','calmar','dd','cagr','sortino','turn','n20','d20']}))
        def risk_digest(rows,series):
            for v in rows:
                if v['key']in CAND and v['phase']in ('full','pre','post','late'):
                    t['risk'].append(dict(key=v['key'],cost=v['cost'],phase=v['phase'],series=series,case=v['case'],hits=v['hits'],peak=v['pressurePeak']if series=='raw'else v['peak'],date=v['date'] if series=='raw' else v['day'],complete=int(v['minutes'])if series=='raw'else 1))
        risk_digest(table(report138.summary,'stress'),'raw');risk_digest(both(deep,'risk'),'calibrated')
        for v in table(report138.summary,'severe'):
            if v['key'] in CAND:t['heavy'].append(dict(cost=v['cost'],key=v['key'],series='raw',hits=int(v['fixedHits']),peak=v['peak']))
        for c in costs:
            daily=table(deep,'daily-'+c)
            for k in CAND:
                rows=pick(daily,key=k)
                vv=np.asarray([float(v['heavy'])for v in rows]).reshape(6,1300).max(axis=0)
                t['heavy'].append(dict(cost=c,key=k,series='calibrated',hits=int(sum(vv>=1)),peak=max(vv)))
        for series,rows in [('raw',table(report138.summary,'execution')),('calibrated',both(deep,'execution'))]:
            for v in rows:
                if v['key'] in CAND:
                    t['fees'].append(dict(cost=v['cost'],key=v['key'],series=series,case=v['case'],buyAndSell=v.get('filled',v.get('fills')),reduce=v.get('exitRate',v.get('reduction')),fees=v.get('fees',v.get('fee')),fund=v['fund'],transfer=v['transfer']))
        stats_comparison(t)
        for k in CAND:
            factory,ablate,parent,ns=parents[k]
            for v in table(factory,'gates'):
                t['prior_checks'].append(dict(candidate=k,parent=parent,original=v['item'],verdict=v['verdict'],reason=v['reason'],nominalOnly=int(v['item'].startswith('matched'))))
            for v in both(ablate,'restore'):
                t['prior_events'].append(dict(candidate=k,**v))
            for v in table(factory,'metrics'):
                if v['key']in ns and v['phase']=='full':t['sensitivity'].append(dict(key=k,parent=parent,neighbor=v['key'],cost=v['cost'],relative=v['relative'],delta=v['excessCM'],cm=v['calmar']))
            gate_arm(k,t)
        for k in CAND:
            for ph in ['late','full','post','pre']:
                vals=pick(t['returns'],ref='E',phase=ph,key=k)
                for v in vals:
                    ref=only(t['rawmetrics'],phase=ph,cost=v['cost'],key='E')
                    assert abs(num(v,'otherCM')-num(ref,'calmar'))<1.e-8
        t['rank'].sort(key=lambda v:-v['low'])
        for name,rows in t.items():save(out,name,rows)
        finish(out,rankByVolCalmar=[v['key']for v in t['rank']],promotion=[v['key']for v in t['rank']if v['final']==rb.PASS],notionalGate=False)
    except Exception as err:failed(out,err);raise
if __name__=='__main__':run()
