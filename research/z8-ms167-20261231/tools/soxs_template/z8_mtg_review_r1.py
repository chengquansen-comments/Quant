"""Independent validation ledger for MS136–138. Only audited historical inputs."""
from .z8_mtg_events import *
from .z8_mtg_time import returns
summary=home/'04-review-r1'
def both(d,f):return [r for c in costs for r in table(d,f+'-'+c)]
def case(c,k,sc):
    if (k=='129E'and sc in ('single','omit'))or(k in ('130L','130H')and sc=='half'):
        return load(file(three,c,k,sc)),load(three/f'{c}-{k}-{sc}-minutes.npz')
    if k in ('130L','130H'):
        return full(c,k),load(parentRun.d5/f'{c}-{k}-normal-minutes.npz')
    x=F.stresspath(c,k,sc)
    if k=='E'and sc=='normal':
        u=a.eng.load(z.engine9.n.W1/('normal-'+c+'.npz'))
        np.testing.assert_allclose(z.engine9.splice(u,c)['nav'],x['nav'],rtol=1.e-10)
        x={**u,**x}
    p=F.mfile(c,k,sc)
    return x,load(p)if p.exists()else None
def inspect_risk(t):
    for c in costs:
        for k in [*CAND,'E','39S','130L','130H']:
            aggregate=[]
            for sc in (['normal','half'] if k in ('130L','130H')else ['normal','half','half3','stuck','single','omit']):
                x,m=case(c,k,sc)
                exposure=dict(x,nav=x['nav'][cut:])
                scores={p:pair.sheet(exposure,p)for p in (1.1,1.3,1.5)}
                aggregate.append(scores[1.5]['fixed'])
                day=np.maximum.reduce([scores[1.3][n]for n in ['fixed','equity','decision','submission']])
                for p,q in scores.items():
                    for name,v in q.items():
                        if name=='upper':continue
                        t['shocks'].append(dict(cost=c,key=k,case=sc,mult=p,kind=name,hits=sum(v>=1.),peak=max(v),date=dates[cut+int(v.argmax())]))
                minute=dict()
                if m is not None:
                    assert sum(m['minutes'])==2723100
                    assert max(max(m['submit_error']),max(m['close_error']))<1.e-5
                    for tag in ['equity','pending','buy_first','tie_first']:
                        v=minute[tag]=m['peak_'+tag]
                        t['minute'].append(dict(cost=c,key=k,case=sc,stage=tag,peak=max(v),date=dates[cut+int(v.argmax())],hits=sum(v>=1.),check=float(max(max(m['submit_error']),max(m['close_error'])))))
                v=np.maximum.reduce([day,*minute.values()])
                for ph,(l,r)in segments.items():
                    sl=slice(max(l,cut)-cut,r-cut)
                    peak=v[sl];arg=int(peak.argmax())+sl.start
                    q=metric(x,F.stresspath(c,'E',sc),l,r)
                    t['stress'].append(dict(cost=c,key=k,case=sc,phase=ph,observations=len(peak),minutes=int(bool(minute)),hits=sum(peak>=1.),pressurePeak=max(peak),date=dates[cut+arg],dayPeak=max(day[sl]),maxMinute=max(np.maximum.reduce(list(minute.values()))[sl])if minute else None,near=sum(peak>=.99),**q))
                b=x['book'];o=x['order']
                t['execution'].append(dict(cost=c,key=k,case=sc,fills=o[:,:,1].sum()/o[:,:,0].sum(),reduction=o[:,1:,1].sum()/o[:,1:,0].sum(),fee=b[:,[14,16,17]].sum(),fund=b[:,15].sum(),transfer=b[:,16].sum(),stale=x['inv'][:,4].mean(),thirdFees=sum(b[:,17]>1.e-10),cryptoTradeIntervals=sum(o[:,:,1].sum(1)>1.e-10)))
            severe=np.maximum.reduce(aggregate)
            t['severe'].append(dict(cost=c,key=k,scenes=len(aggregate),fixedHits=sum(severe>=1.),peak=max(severe),pre=sum(severe[:982]>=1.),post=sum(severe[982:]>=1.)))
def validate(t):
    focus='129E'
    def test(label,ok,reason):
        t['gates'].append(dict(item=label,status='证据不足'if ok is None else '通过'if bool(ok)else '未通过',rule=reason))
    for ph in ('full','pre','post','late'):
        rows=pick(table(stats,'pbo'),scope='union',phase=ph,blocks='8')
        test('PBO-'+ph,float(rows[0]['pbo'])<=.2,'累计试验族八块不超过20%')
    ds=pick(table(stats,'dsr'),scope='union',phase='full',key=focus)
    test('DSR',all(min(float(v['iid']),float(v['adjusted']))>=.95 for v in ds) if len(ds)==2 else None,'两成本原始及校正至少95%')
    fixed=table(stats,'fixed');conc=table(tests,'concentration')
    for b in ['E','39S','124E']:
        for ph in ('full','pre','post'):
            for w in ('126','252'):
                z0=pick(fixed,key=focus,ref=b,phase=ph,width=w)
                test('窗口-'+b+'-'+w+'-'+ph,all(int(t['wins'])>=.6*int(t['count'])for t in z0)if len(z0)==4 and min(int(t['count'])for t in z0)>=4 else None,'主压首尾四项均达到60%，每项至少四个完整窗口')
        cc=pick(conc,ref=b,key=focus,basis='event')
        test('集中度-'+b,all(float(t['top1'])<=.3 and float(t['top3'])<=.6 for t in cc)if len(cc)==2 and min(int(t['positive'])for t in cc)>=5 else None,'至少五段正贡献，最大30%且前三60%以内')
        for typ in ['expand','rolling']:
            ww=pick(both(one,'walk'),ref=b,part='joint',method=typ)
            test('时序-'+typ+'-'+b,all(float(t['excessCM'])>0 for t in ww)if len(ww)==2 else None,'21期隔离，顺序重演后双档 Calmar 改善')
        for ph in ('full','late'):
            r=pick(both(three,'match'),phase=ph,ref=b)
            test('训练波动配平-'+ph+'-'+b,all(float(t['excessCM'])>0 and float(t['relative'])>=0 and float(t['sortino'])>=float(t['otherSortino']) and float(t['dd'])<=float(t['otherDD'])+1.e-10 for t in r)if all(t['matched']=='1'for t in r)and len(r)==2 else None,'训练波动率相对差不超过0.5%，双成本Calmar提高且年化、回撤、索提诺不劣')
        eq=pick(t['matched'],key='129E',ref=b,phase='full')
        test('等名义-'+b,all(float(r['relative'])>0 and float(r['cm'])>float(r['otherCM'])for r in eq) if len(eq)==2 and all(r['matched']=='1'for r in eq)else None,'全窗平均名义差不超过0.01点，双档终值、Calmar 均提高')
        test('同延迟-'+b,all(pick(t['stress'],key=focus,cost=c,phase='full',case='single')[0]['calmar']>pick(t['stress'],key=b,cost=c,phase='full',case='single')[0]['calmar'] for c in costs),'单次延迟后双档 Calmar 提高')
    for n in ['1','3']:
        row=[v for v in t['restore']if v['case'].endswith(n)]
        test('撤回-'+n,all(float(v['relative'])>0 and float(v['cm'])>float(v['otherCM'])for v in row)if len(row)==8 else None,'对收益母版，旧分组和63期实际切回后双成本终值、Calmar 均改善')
    test('邻域',all(pick(t['stress'],key=k,cost=c,phase='full',case='normal')[0]['calmar']>pick(t['stress'],key='124E',cost=c,phase='full',case='normal')[0]['calmar'] for c in costs for k in ('130L','130H')),'半倍和1.5倍预留，至少70%的邻档双成本优于收益母版')
    test('全压力',all(t['minutes'] and not t['hits'] for t in pick(t['stress'],key=focus,phase='full')),'六个执行情景1.3倍日级及分钟均无缺口')
    test('独立前瞻',None,'冻结后独立样本为零，不得自动晋升')
def run():
    if check(summary):return
    assert all(check(q)for q in [plan,one,two,three,stats,tests])
    sealrun(summary,'138-review',[plan,one,two,three,stats,tests],dict(failure=digest(home/'04-review/failed_run.json'),correction='压力峰值与净值峰日分列。',selected='129E',scope='既有路径、全部诊断及反证汇总。暴露与训练波动配平分开。保留中止原因与上轮失败。'))
    try:
        t=defaultdict(list)
        for r in both(E0.home/'05b-precision','fine'):
            if r['key'] in ('124E','129E'):t['matched'].append(r)
        for r in both(F.dd,'match'):
            t['matched'].append(dict(r,case='match'))
        t['restore']=both(E0.dd,'restore')
        for c in costs:
            x=full(c,'129E');base=full(c,'124E')
            for v in table(two,'withdraw-'+c):
                f=load(two/(c+'-'+v['event']+'.npz'))
                np.testing.assert_allclose(returns(f),f['rows'][:,:3].sum(1),atol=1.e-10)
                y=float(v['turnBack'])
                assert abs(y-f['nav'][-1]/x['nav'][-1]+1)<1.e-10
                assert abs((1+float(v['direct']))*(1+float(v['later']))-1-y)<1.e-9
                t['withdraw'].append(v)
            for k in CAND:
                v=full(c,k)
                for b in ('124E','E','39S','129E'):
                    if b==k:continue
                    u=full(c,b)
                    for ph,(l,r) in segments.items():
                        cash=((v['rows'][l:r,:3]-u['rows'][l:r,:3])*S).sum(0)
                        flat=lambda w:np.prod(1+w['rows'][l:r,:2].sum(1))
                        t['money'].append(dict(cost=c,key=k,ref=b,phase=ph,deltaCrypto=cash[0],deltaSemi=cash[1],deltaThird=cash[2],total=sum(cash),sameReserveFlat=flat(v)/flat(u)-1,**oldb.a.matched(v,u,l,r)))
        inspect_risk(t);validate(t)
        for name,rows in t.items():save(summary,name,rows)
        finish(summary,selected='129E',qualified=False)
    except Exception as err:failed(summary,err);raise
if __name__=='__main__':run()
