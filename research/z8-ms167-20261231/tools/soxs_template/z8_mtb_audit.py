"""Shared independent review of all four rounds, including negative evidence."""
from .z8_mtb_proof import *
A2=Y/'07-comparison'
A3=Y/'08-audit'
@lru_cache(72)
def data(c,k):
    if k in newkeys or k in baselines:return view(c,k)
    if k in variants():return eng.load(T/f'{c}-{k}.npz')
    return ah.data(c,k)
def detail(c,k,s):
    if k==lead() and s not in ['normal','half','half3']:return eng.load(T/f'{s}-{c}.npz')
    return panel(c,k,s)
def savefiles(out,p):
    for table,rows in out.items():tab(p/f'{table}.csv',rows)
def attribution(emit,k,c,b):
    x=panel(c,k,'normal');orig=panel(c,b,'normal')
    def demand(row):
        t=row['approval'];g=t[:,17:24];h=t[:,31:38];p=t[:,38:42]
        room=np.maximum(0.,abs(g)-np.where(h*g>0,abs(h),0.))
        room[:,:4]=np.maximum(0.,room[:,:4]-p)
        simultaneous=(room[:,:4].sum(1)>1.e-9)&(room[:,4:].sum(1)>1.e-9)
        return simultaneous,simultaneous&(t[:,4]>0)
    both,tight=demand(orig)
    own,active=demand(x)
    def extra(v):
        return (abs(v['conservative'][:,4:])-abs(v['goal'][:,4:])).clip(0.).sum(1)
    diff=data(c,k)['rows'][CUT:,:3]-data(c,b)['rows'][CUT:,:3]
    daylog=np.diff(np.log(data(c,k)['nav']/data(c,b)['nav']))[CUT:]
    z0=x['approval'];z1=orig['approval']
    # Same input approvals distinguish direct throttling from later state propagation.
    for scene in ['normal','half','half3']:
        u=panel(c,k,scene)
        logs=u['approval']
        tx=logs[:,17:24];q=logs[:,31:38]
        binding=logs[:,3]<.975-1.e-10
        denied=(logs[:,6]+logs[:,7])>1.e-9
        changed=np.zeros(len(tx),dtype=bool)
        direct=np.zeros((len(tx),2))
        for i in np.flatnonzero(binding&denied):
            pending=np.r_[logs[i,38:42],np.zeros(3)]
            carry=np.r_[u['decision'][i,6:10]-pending[:4],logs[i,42:45]]
            # Recover max(held,carry) from pre-gate pressure inputs net of pending purchases.
            net=u['conservative'][i,4:]+tx[i,4:]-u['goal'][i,4:]
            from .z8_mta_policy import permit as rerun
            out,_,tr=rerun(benchcfg['109b'],q[i],pending,carry,tx[i],logs[i,13],logs[i,11:13],None,guard.stress,net)
            np.testing.assert_allclose(tr[0],logs[i,0],atol=1.e-7)
            repro=rerun(replace(benchcfg['109b'],ceiling=logs[i,3]),q[i],pending,carry,tx[i],logs[i,13],logs[i,11:13],None,guard.stress,net)[0]
            np.testing.assert_allclose(repro,u['goal'][i],atol=1.e-7)
            dif=abs(out)-abs(u['goal'][i])
            direct[i]=[sum(dif[:4]),sum(dif[4:])]
            changed[i]=max(abs(dif))>1.e-7
        for ph in ['original','dual','post']:
            l,r=spans[ph];ix=slice(l-CUT,r-CUT)
            emit('activation',key=k,cost=c,case=scene,phase=ph,periods=r-l,lowered=sum(binding[ix]),floor=sum(logs[ix,3]<=.95+1.e-10),
                old=sum(logs[ix,8]>1.e-10),today=sum(logs[ix,9]>1.e-10),both=sum((logs[ix,8]>1.e-10)&(logs[ix,9]>1.e-10)),rejected=sum(binding[ix]&denied[ix]),changed=sum(changed[ix]),
                directC=sum(direct[ix,0]),directV=sum(direct[ix,1]),avg=logs[ix,3].mean())
        for i in np.flatnonzero(binding&denied):
            emit('gating',key=k,cost=c,case=scene,day=dates[i+CUT],end=dates[i+CUT+1],old=logs[i,8],today=logs[i,9],load=logs[i,10],ceiling=logs[i,3],changed=changed[i],directC=direct[i,0],directV=direct[i,1])
    zlate=eng.load(T/f'single-{c}.npz' if k==lead()else T/f'single-{c}-{k}.npz')
    for ref0 in ['109b','109','102']:
        emit('delay',key=k,cost=c,ref=ref0,**a.stressrow(zlate,panel(c,ref0,'single'),'single'))
    # Only the first decision acts directly. Later PnL includes path dependence.
    revisited=(np.abs(x['goal']-orig['goal']).sum(1)>1.e-9)
    for ph in ['original','dual','post']:
        start,stop=spans[ph]
        inside=np.zeros(len(tight),bool);inside[start-CUT:stop-CUT]=True
        for name,flag in [('all',inside),('simultaneous',both&inside),('constrained',tight&inside),('other',(~tight)&inside)]:
            offered=diff[flag].sum(0)*S
            emit('attribution',key=k,ref=b,cost=c,phase=ph,condition=name,n=sum(flag),changed=sum(flag&revisited),ownCompete=sum(flag&active),
                crypto=offered[0],semi=offered[1],third=offered[2],cash=offered.sum(),log=sum(daylog[flag]),growth=np.expm1(sum(daylog[flag])),
                rejectedC=sum(z0[flag,6]),rejectedV=sum(z0[flag,7]),oldRef=sum(extra(orig)[flag]),oldTest=sum(extra(x)[flag]),
                released=sum(extra(orig)[flag]-extra(x)[flag]),targetC=(abs(x['goal'][flag,:4])-abs(orig['goal'][flag,:4])).sum(),targetV=(abs(x['goal'][flag,4:])-abs(orig['goal'][flag,4:])).sum())
    for i in np.flatnonzero(tight|active):
        emit('competition',key=k,ref=b,cost=c,day=dates[i+CUT],end=dates[i+CUT+1],prior=tight[i],now=active[i],baseC=z1[i,6],baseV=z1[i,7],testC=z0[i,6],testV=z0[i,7],cash=diff[i].sum()*S,log=daylog[i])
    for s in ['normal','half','half3']:
        mm=eng.load(dest(k)/f'minute-{c}-{s}.npz')
        for n in ['equity','pending','buy_first','tie_first']:
            seq=mm['peak_'+n]
            i=np.argmax(seq)
            emit('screen',key=k,cost=c,case=s,stage=n,peak=max(seq),day=dates[CUT+i],hits=sum(seq>=1.),pendingMinutes=sum(mm['pending_minutes']),n=sum(mm['minutes']),
             held=mm['pending_held'][i],onV=mm['pending_pre'][i]-mm['pending_held'][i],remaining=mm['peak_pending'][i]-mm['pending_pre'][i],pendingPeak=mm['peak_pending'][i])
    for b1 in ['109b','109','102']:
        r=np.diff(np.log(data(c,k)['nav']/data(c,b1)['nav']))
        for yr in sorted(set(d[:4] for d in dates[1:])):
            mask=np.array([d.startswith(yr)for d in dates[1:]])
            emit('years',key=k,cost=c,ref=b1,year=yr,n=sum(mask),daily=np.expm1(r[mask].sum()),without=np.expm1(r[~mask].sum()))

def compareall():
    for p in [PLAN,T,INPUTS,*map(dest,newkeys)]:valid(p)
    seal(A2,'MS115-118-compare',[PLAN,T,INPUTS,extra.W,*map(dest,newkeys)],dict(leader=lead(),diagnostics='全部三仓收益、回撤、Calmar、Sortino、交易和占用。按成本写入逐期损益和日历路径。逐时点同日期并集，原生合约重开。自助法 126 收益为一块，配对循环抽样 2000 组。前14段按原边界，合并2024年11月，另按自然年。累计试验使用上一组全部路径，按双成本联合收益路径去重。'),allnames())
    out={}
    def emit(t,**v):out.setdefault(t,[]).append(v)
    k0=lead();neighbors=variants()
    keys=baselines+newkeys+list(neighbors)
    def comparepaths(c,k,x,y,b):
        r=np.diff(np.log(x['nav']/y['nav']))
        for s in ['full','pre','post']:
            l,u=spans[s]
            if b=='109b' or k==k0:
                emit('sleeves',key=k,ref=b,cost=c,phase=s,**a.matched(x,y,l,u))
            for n in [126,252]:
                for end in [0,1]:
                    e=rb.windows(dates[l:u+1],x['nav'][l:u+1],y['nav'][l:u+1],n,bool(end))
                    emit('windows',key=k,ref=b,cost=c,phase=s,window=n,tail=end,wins=e['wins'],count=e['count'],status=e['status'])
            if k==k0 or b=='109b':
                rng=np.random.default_rng(91102)
                n=u-l;m0,rem=divmod(n,126)
                group=r[l:u];partial=np.r_[0.,np.cumsum(np.tile(group,2))]
                ix=rng.integers(0,n,size=(2000,m0));last=rng.integers(0,n,2000)
                draw=np.expm1((partial[ix+126]-partial[ix]).sum(1)+partial[last+rem]-partial[last])
                emit('bootstrap',key=k,ref=b,cost=c,phase=s,positive=float(np.mean(draw>0)),low=np.quantile(draw,.025),high=np.quantile(draw,.975))
        years=np.array([d[:4] for d in dates[1:]])
        for kind,groups in [('original',{dates[l]+'_'+dates[u]:slice(l,u)for l,u in blocks}),('year',{key:years==key for key in np.unique(years)}),('merged',{dates[l]+'_'+dates[u]:slice(l,u)for l,u in [*[(l,u)for l,u in blocks if l!=888 and u!=888],(767,1009)]})]:
            amounts={}
            for group,ix in groups.items():
                delta=float(sum(r[ix]));amounts[group]=0. if abs(delta)<1.e-12 else delta
                emit('events',key=k,ref=b,cost=c,group=kind,segment=group,delta=delta,remaining=np.expm1(r.sum()-delta))
            assert abs(sum(amounts.values())-r.sum())<1.e-9
            emit('concentration',key=k,ref=b,cost=c,group=kind,**rb.concentration(amounts))
    for c in COST:
        for k in keys:
            x=data(c,k)
            for r in measure(c,k,x)if k in vnames else neighborrows(k,c,x):
                emit('metrics',**r)
            for i,r in enumerate(x['rows']):
                emit('daily',key=k,cost=c,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=r[0],v7=r[1],third=r[2],gross=r[3],reserve=r[7],turn=x['turn'][i])
            for b in (baselines if k==k0 else ['109b']):
                if b!=k:comparepaths(c,k,x,data(c,b),b)
            if k not in newkeys:continue
            parentkey=read_json(dest(k)/'protocol.json')['parameters']['parent']
            for ph in ['full','pre','post']:
                l,u=spans[ph];parent=data(c,parentkey)
                delta=x['rows'][l:u,:3]-parent['rows'][l:u,:3]
                money=delta.sum(0)*S
                y=a.stat(x,parent,l,u);p=a.stat(parent,parent,l,u)
                emit('change',key=k,ref=parentkey,cost=c,phase=ph,crypto=money[0],semi=money[1],third=money[2],net=sum(money),changed=sum(np.max(abs(delta),1)>1.e-10),
                    relative=y['relative'],cagr=y['cagr']-p['cagr'],dd=y['dd']-p['dd'],calmar=y['excessCM'],sortino=y['sortino']-p['sortino'])
            attribution(emit,k,c,parentkey)
        print(c,'common checks',flush=True)
        for k in ['109b','109','102',k0]:
            grouped={}
            for s in scenes:
                v=detail(c,k,s)
                for b in ['109b','109','102']:
                    x=detail(c,b,s)
                    emit('execution',cost=c,key=k,ref=b,case=s,**a.stressrow(v,x,s))
                if s=='native':continue
                for power in [1.1,1.3,1.5]:
                    base0=sheet(detail(c,'109b',s),power)
                    for field,pres in sheet(v,power).items():
                        if field=='upper':continue
                        h0=base0[field]
                        emit('stress',key=k,cost=c,case=s,power=power,stage=field,hits=sum(pres>=1.),added=sum((pres>=1.)&(h0<1.)),avoided=sum((pres<1.)&(h0>=1.)),peak=max(pres))
                        grouped.setdefault((power,field),[]).append(pres)
                        for i in np.flatnonzero((pres>=1.)|(h0>=1.)):
                            emit('dates',key=k,cost=c,case=s,power=power,stage=field,day=dates[CUT+i],value=pres[i],ref=h0[i])
                if k==k0:fp=T/f'intra-{c}-{s}.npz' if s=='stuck'else dest(k)/f'minute-{c}-{s}.npz'
                elif k=='109b':fp=an.W1/f'intra-{c}-{s}.npz'
                elif k=='109':fp=ap.T/f'intra-{c}-{s}.npz' if s=='stuck'else pa.dest(k)/f'minute-{c}-{s}.npz'
                elif k=='102':fp=checks.T/f'intra-{c}-{s}.npz'
                else:fp=extra.minuteFile(c,k,s)
                if not fp.exists():continue
                z0=eng.load(fp)
                for stage in ['fixed','equity','pending','tie_first','buy_first']:
                    v1=z0['peak_'+stage];i=int(v1.argmax())
                    emit('minute',cost=c,key=k,case=s,stage=stage,day=dates[CUT+i],peak=max(v1),hits=sum(v1>=1),minutes=sum(z0['minutes']),riskMinutes=sum(z0['risky_minutes']),pendingMinutes=sum(z0['pending_minutes']),maxSubmit=max(z0['submit_error']),maxClose=max(z0['close_error']))
            for (power,stage),xx in grouped.items():
                v2=np.max(xx,0)
                emit('union',cost=c,key=k,power=power,stage=stage,hits=sum(v2>=1.),peak=max(v2),day=dates[CUT+int(v2.argmax())])
    print('pressure done',flush=True)
    unionkeys=[*prev.ablate,*x90.versions,*origin.newkeys,*checks.variants(),*pa.newkeys,*ap.variants(),*newkeys,*neighbors]
    m.d.locally(prev.score_family,get=data,ablate=unionkeys)(emit,['109b','109','102',*newkeys])
    for ph in ['full','pre','post']:
        l,r=spans[ph];seen=set();unique=[]
        for k in ['109b',*newkeys,*neighbors]:
            key=b''.join(np.rint(z.ret(data(c,k))[l:r]*1.e10).astype(np.int64).tobytes()for c in COST)
            if key not in seen:unique.append(k);seen.add(key)
        x={c:np.stack([z.ret(data(c,k))[l:r]for k in unique],1)for c in COST}
        for n in [6,8]:
            y=rb.audit.pbo(x,n,unique)
            emit('pbo',scope='batch',phase=ph,blocks=n,total=5+len(neighbors),unique=len(unique),pbo=y['pbo'],ties=sum(t['rank_fraction']==.5 for t in y['splits']))
    savefiles(out,A2)
    done(A2,leader=k0)
def neighborrows(k,c,x):
    for ph,(l,r) in spans.items():
        y=data(c,'109b');m0=a.stat(x,y,l,r);b0=a.stat(y,y,l,r)
        ok=all(m0[q]+1.e-10>=b0[q]for q in ['cagr','calmar','sortino']) and m0['dd']<=b0['dd']+1.e-10
        yield dict(key=k,id=allnames()[k],cost=c,phase=ph,start=dates[l],end=dates[r],n=r-l,passed=int(ok),**m0,
         **{b:m0['multiple']/z.metric(data(c,b),l,r)['multiple']-1 for b in baselines})
def table(p,n):return rec(p/(n+'.csv'))
def both(p,n):return [x for c in COST for x in table(p,n+'-'+c)]
def sub(rows,**where):return [x for x in rows if all(x[k]==v for k,v in where.items())]
def auditfinal():
    for p in (A2,T,G):valid(p)
    k=lead()
    seal(A3,'MS115-118-audit',[A2,G,T],dict(focus=k,standard='z2-robustness@1.0.0 与事前分段约束并行。含收益、回撤、Calmar、Sortino、1.3冲击同日去重、延迟、归因与独立前瞻。模拟不是实盘。'),allnames())
    rows=[]
    def test(code,criteria,v,proof):
        rows.append(dict(key=k,item=code,criteria=criteria,result='不足' if v is None else ('通过'if v else '未通过'),evidence=proof))
    met=table(A2,'metrics')
    pbo=table(A2,'pbo')
    for ph in ['full','pre','post']:
        data0=sub(met,key=k,phase=ph)
        test(ph,'两成本年化、日历回撤、Calmar、Sortino 不劣于 MS109b',len(data0)==2 and all(int(x['passed'])for x in data0),'07-comparison/metrics.csv')
        n=sub(pbo,scope='all',phase=ph,blocks='8')[0]
        test('PBO-'+ph,'累计去重八块不高于20%',float(n['pbo'])<=.2,'07-comparison/pbo.csv')
    dsr=sub(table(A2,'dsr'),key=k,scope='all',phase='full')
    test('DSR','自相关修正双成本至少95%',all(float(x['adjusted'])>=.95 for x in dsr)if len(dsr)==2 else None,'07-comparison/dsr.csv')
    w=table(A2,'windows')
    for ph in ['full','pre','post']:
        for n in ['126','252']:
            r=sub(w,key=k,ref='109b',phase=ph,window=n)
            test('W'+n+'-'+ph,'首尾对齐双成本胜率均至少60%，少于四窗证据不足',all(int(t['wins'])>=.6*int(t['count']) for t in r) if len(r)==4 and min(int(t['count'])for t in r)>=4 else None,'07-comparison/windows.csv')
    ev=sub(table(A2,'concentration'),key=k,ref='109b',group='original')
    test('top','最大正贡献不超过30%，前三不超过60%',all(float(x['top1'])<=.3 and float(x['top3'])<=.6 for x in ev)if len(ev)==2 and all(x['top1']and x['top3']for x in ev)else None,'07-comparison/concentration.csv')
    for n in ['1','3']:
        rr=[x for x in both(G,'restore') if x['case']in ('main'+n,'stress'+n)and x['phase']=='full']
        test('omit'+n,'撤回前'+n+'段仍双成本领先',all(float(x['relative'])>0 and float(x['cm'])>float(x['otherCM'])+1.e-10 for x in rr) if len(rr)==4 else None,'06-falsify/restore-*.csv')
    nbr=variants()
    ok=sum(all(float(t['excessCM'])>1.e-10 for t in sub(met,key=kk,phase='full'))for kk in nbr)
    test('neighbors','相邻压力或衰减设置双成本至少70%改善',ok>=.7*len(nbr),'07-comparison/metrics.csv')
    rr=sub(both(G,'equal'),ref='109b',phase='full')
    test('equal','重算等总名义后两档 Calmar 均改善',all(float(t['cm'])>float(t['otherCM'])+1.e-10 for t in rr) if len(rr)==2 and all(t['matched']=='1'for t in rr)else None,'06-falsify/equal-*.csv')
    rr=sub(table(A2,'execution'),ref='109b',key=k,case='single')
    test('delay','延迟一期双成本 Calmar 改善',len(rr)==2 and all(float(x['delta'])>1.e-10 for x in rr),'07-comparison/execution.csv')
    rr=sub(both(G,'walk'),ref='109b',key='combined')
    test('walk','扩展、滚动历史选模双成本 Calmar 改善',len(rr)==4 and all(float(t['excessCM'])>1.e-10 for t in rr),'06-falsify/walk-*.csv')
    rr=sub(table(A2,'union'),key=k,power='1.3')
    test('risk','1.3倍六情景四时点无超限',len(rr)==8 and all(int(t['hits'])==0 for t in rr),'07-comparison/union.csv')
    rr=sub(table(A2,'minute'),key=k)
    for field in ('equity','pending','buy_first'):
        tt=sub(rr,stage=field)
        test('minute-'+field,'四类执行分钟压力小于100%',all(int(t['hits'])==0 for t in tt)if len(tt)==8 else None,'07-comparison/minute.csv')
    test('independent','独立前瞻行情',None,'0')
    for b in ('109','102','69J','85'):
        ss=sub(met,key=b);dd=sub(met,key=k)
        for ph in ['full','pre','post']:
            beats=[]
            for c in COST:
                t0=sub(ss,phase=ph,cost=c)[0];t1=sub(dd,phase=ph,cost=c)[0]
                beats.append(all(float(t1[z])+1.e-10>=float(t0[z]) for z in ('calmar','sortino','cagr')) and float(t1['dd'])<=float(t0['dd'])+1.e-10)
            test('versus-'+b+'-'+ph,'两成本四指标同时守住 MS'+b,all(beats),'07-comparison/metrics.csv')
    tab(A3/'gates.csv',rows)
    done(A3,review=k,checks=rows)
if __name__=='__main__':
    for folder,fun in [(A2,compareall),(A3,auditfinal)]:
        if (folder/'results.json').exists():valid(folder);continue
        try:fun()
        except Exception as exc:fail(folder,exc);raise
