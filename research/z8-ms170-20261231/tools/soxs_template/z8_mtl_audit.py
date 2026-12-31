"""MS162. Frozen equal-risk and selection review for MS157T."""
from .z8_mtl_periods import *
from .z8_mtl_stress import allcases
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*roster,*keys4,'157L','157H',gkey,*neighbors]
    loc={c:np.stack([ret(load(file(neighbor,c,k,'raw')) if k in neighbors else priorAuditK.candidate(c,k))for k in names],1)for c in costs}
    for c in costs:
        old=base124.new+list(D0.variants())
        base[c].append(np.stack([ret(baseAudit.data(c,t))for t in old],1))
        old=parentRun.new+list(E0.variants())
        base[c].append(np.stack([ret(parentRun.data(c,t))for t in old],1))
        old=list(F.bench)+F.new+list(F.variants())
        base[c].append(np.stack([ret(F.data(c,t))for t in old],1))
        base[c].append(ret(load(prefixcheck/f'{c}-135P.npz'))[:,None])
        base[c].append(np.stack([ret(oldfamily.get_i(c,k))for k in [*family.choices,'143L','143H']],1))
        older=[*lastReview.trialsJ,*lastReview.neighbor(),'152-flat','152-lag']
        base[c].append(np.stack([ret(lastReview.get_j(c,k))for k in older],1))
        paths0=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths0)],1))
    priorLabels=[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('loopE',12),('loopF',21),('postHocP',1),('MS140_',8),('MS144_',9),('CE',6)]for i in range(n)]
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,658)]:
        assert len(labels)==x['main'].shape[1] and len(set(labels))==len(labels)
        for ph in ['full','pre','post','late']:
            l,r=spans[ph];seen={};unique=[];indices=[]
            for i,k in enumerate(labels):
                code=b''.join(np.rint(x[c][l:r,i]*1.e10).astype('i8').tobytes()for c in costs)
                if code not in seen:seen[code]=len(unique);unique.append(i)
                indices.append(seen[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=k,representative=labels[unique[indices[-1]]]))
            work={c:x[c][l:r,unique]for c in costs}
            for n in (6,8):
                p=z.rb.audit.pbo(work,n,[labels[t]for t in unique])
                tab['pbo'].append(dict(scope=scope,phase=ph,blocks=n,total=num,unique=len(unique),pbo=p['pbo'],ties=sum(q['rank_fraction']==.5 for q in p['splits'])))
                for row in p['splits']:tab['splits'].append(dict(scope=scope,phase=ph,blocks=n,**row))
            for k in names:
                for c in costs:
                    v=z.rb.dsr(work[c],indices[labels.index(k)],num)
                    if v:tab['dsr'].append(dict(cost=c,phase=ph,key=k,scope=scope,**v))



def assess(t):
    k='157T'
    def test(label,value,description):t['gates'].append(dict(key=k,item=label,status=rb.gate(value),rule=description))
    for how in ('raw','risk'):
        for ph in ('full','pre','post','late'):
            v=pick(t['metrics'],key=k,series=how,phase=ph)
            test(how+'-'+ph,len(v)==2 and all(d['relative']>=-1.e-10 and d['excessCM']>1.e-10 and d['dd']<=d['otherDD']+1.e-10 and d['sortino']>=d['otherSortino']-1.e-10 for d in v),'相对正式 MS109b 双档 Calmar 提高，回撤不增，收益和索提诺不降')
            if ph=='full'and how=='raw':
                test('material',all(d['cagr']-d['otherCAGR']>=.20 for d in v)or all(d['otherDD']-d['dd']>=.05 for d in v),'年化双档提高20点或回撤降低5点')
        for ph in ('full','pre','post'):
            for width in (126,252):
                v=pick(t['windows'],key=k,series=how,phase=ph,ref='E',width=width)
                test(f'{how}-{ph}-{width}',all(d['status']==rb.PASS for d in v)if len(v)==4 and min(d['count']for d in v)>=4 else None,'每档首尾各自至少四窗，胜率均不低于60%')
        for mode in ('events','fixed'):
            v=pick(t['concentration'],key=k,series=how,ref='E',basis=mode)
            test(how+'-'+mode,all(d['top1']<=.30 and d['top3']<=.60 for d in v)if len(v)==2 and min(d['positive']for d in v)>=5 else None,'相对正式至少五个正段，最大及前三不高于30%与60%')
        test(how+'-lag',all(float(d['relative'])>0 and float(d['excessCM'])>0 for d in pick(t['stress'],series=how,phase='full',case='single')),'同延迟一期对正式版双档终值与 Calmar 提高')
        test(how+'-funds',all(d['hits']==0 for d in pick(t['stress_union'],series=how,scope='standard')),'六种场景 1.3 倍无超限')
        test(how+'-more',all(d['heavy']<=int(only(table(audit139.out,'heavy'),series='raw',cost=d['cost'],key='129E')['hits'])for d in pick(t['stress_union'],series=how,scope='standard')),'1.5倍固定本金超限日不多于原MS129E')
        test(how+'-inside',all(d['hits']==0 for d in pick(t['stress_union'],series=how,scope='all')),'含附加内层压力的资金缺口检查')
    test('match',all(v['matched']=='1'for v in pick(t['calibration'],key=k)),'训练波动差双档≤0.5%')
    for ph in ('full','pre','post','late'):
        test('PBO-'+ph,only(t['pbo'],scope='union',phase=ph,blocks=8)['pbo']<=.20,'历史累计去重八块 PBO 不超过20%')
    v=pick(t['dsr'],scope='union',phase='full',key=k)
    test('DSR',all(min(d['iid'],d['adjusted'])>=.95 for d in v)if len(v)==2 else None,'原始及调整后 DSR 至少95%')
    valid=t['validation']
    test('neighbors',all(float(d['excessCM'])>0 for d in pick(valid,test='neighbor',ref='E')),'两项邻档双成本 Calmar 高于正式版')
    for n in (1,3):
        v=[q for q in pick(valid,test='withdraw',ref='129E')if q['variant'].endswith(str(n))]
        test('withdraw-'+str(n),all(float(q['excessCM'])>0 and float(q['relative'])>0 for q in v)if len(v)==4 else None,'相对直接母版撤最佳或前三，按主压选段交叉重演并领先')
    for b in ['E','129E']:
        v=pick(valid,test='walk',ref=b)
        test('walk-'+b,all(float(q['excessCM'])>0 for q in v)if len(v)==4 else None,'扩展和滚动重演双成本 Calmar 提高')
    return rb.verdict({r['item']:r['status']for r in t['gates']})

inputs=[protocol,may,comparison,pressure,neighbor,episodes]
def summarize(t):
    k='157T'
    t['metrics']=[{a:(float(b)if a in ('relative','excessCM','dd','otherDD','sortino','otherSortino','cagr','otherCAGR')else b) for a,b in r.items()}for r in pick(both(may,'results'),case='normal',ref='E',key=k)]
    t['calibration']=table(staged,'fit')
    t['stress']=pick(both(pressure,'scenes'),key=k)
    for name,fields in [('windows',['count','width']),('concentration',['positive','top1','top3'])]:
        for r in pick(table(comparison,name),key=k):
            for a in fields:r[a]=int(r[a]) if a in ('count','width','positive')else float(r[a])
            t[name].append(r)
    for test,data,label in [('neighbor',pick(both(neighbor,'sensitivity'),phase='full',series='raw'),'key'),
                            ('withdraw',pick(both(episodes,'withdraw'),kind='best',phase='full'),'case'),
                            ('walk',pick(both(episodes,'walk'),phase='walk'),'method')]:
        for r in data:t['validation'].append(dict(test=test,variant=r[label],**{a:r[a]for a in ('cost','ref','relative','excessCM','dd','calmar','cagr')}))
    for c in costs:
        d=table(pressure,'daily-'+c)
        for u in ('raw','risk'):
            for b in ['157T','129E','157E']:
                for scope,sc in [('standard',stages),('all',allcases)]:
                    v=[q for q in d if q['key']==b and q['series']==u and q['case']in sc]
                    assert len(v)==1300*len(sc)
                    p=max(v,key=lambda r:float(r['pressure']))
                    def exceed(field):return sorted({r['day']for r in v if float(r[field])>=1.})
                    hit=exceed('pressure');hard=exceed('heavy')
                    r=dict(key=b,cost=c,series=u,scope=scope,peak=p['pressure'],hits=len(hit),peak15=max(float(q['heavy'])for q in v),heavy=len(hard),case=p['case'],day=p['day'],breaches='|'.join(hit),extreme='|'.join(hard))
                    t['pressure_union'].append(r)
                    if b==k:t['stress_union'].append(r)
        for tag,b,w in product([k,'158D12'],['129E','158Equal','157E','E'],(126,252)):
            delta=by_window(c,b,'risk',w)[:,2]-by_window(c,tag,'risk',w)[:,2]
            for ph in ['full','pre','post','late']:
                l,r=segments[ph];v=delta[l:r-w+1]
                for edge in [.005,.01]:
                    t['size_check'].append(dict(cost=c,key=tag,ref=b,phase=ph,width=w,edge=edge,better=sum(v>=edge),worse=sum(v<=-edge),near=sum(abs(v)<edge),n=len(v)))
    assert len(t['metrics'])==2*2*len(segments)
    assert len(t['stress'])==2*2*4*8
    assert len(t['validation'])>=4
def run():
    if check(review):return
    assert all(check(p) for p in inputs)
    freeze(review,'162-review',inputs+[hist.deep,audit139.out],dict(selected='157T',family=658,sort='冻结的历史收益家族加两个首档邻档。按两成本日收益联合去重，使用原三仓晋升条件。',extra='补充诊断按滚动日历回撤差至少0.5点、1点分层，识别微小差异。此项是见到滚动结果后增设的描述，不参与判定。'))
    try:
        t=defaultdict(list)
        summarize(t);scores(t);status=assess(t)
        for name,rows in t.items():save(review,name,rows)
        end(review,'逐项保留压力、贡献、时序及样本不足。',selected='157T',qualified=bool(status==rb.PASS),verdict=status,forwardGate=False,nominalGate=False,promoted=False)
    except Exception as e:failed(review,e);raise
if __name__=='__main__':run()
