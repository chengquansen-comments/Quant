"""Frozen training selection with separate official/candidate execution caches."""
from .z8_mtk_run_r2 import *
def loadmin(c,k,how='raw'):
    return load(locator[k]/f'{c}-{k}-{how}-minutes.npz') if k in keys4 else load(F.mfile(c,k,'normal'))
def intro(c,k):
    x=series(c,k);y=full(c,'E');side=k if vol(x)>=vol(y)else 'E'
    return x,y,side
def fit(c,k):
    x,y,side=intro(c,k)
    hi,lo=(x,y)if side==k else(y,x)
    target=vol(lo);s=1.075;diff=vol(hi)/target-1;steps=[[s,diff]]
    best=abs(diff),s,hi,None
    p=locator[k];u=sleeve(p,c,k);rule=keyrule(k)
    for i in range(4):
        if best[0]<=.005:break
        slope=(1.+diff)/s
        if i:
            s0,old=steps[-2]
            if abs(s-s0)>1.e-10:slope=np.clip((diff-old)/(s-s0),.15,2.)
        s=float(np.clip(s-diff/slope,.8,1.075))
        if any(abs(s-w[0])<1.e-9 for w in steps):break
        if side=='E':v=baseline(c,s)
        else:v,orders,mm=execute_book(c,k,rule,u,scale=s,minute=True)
        diff=vol(v)/target-1;steps.append([s,diff])
        if abs(diff)<best[0]:best=abs(diff),s,v,((orders,mm)if side==k else None)
    err,sz,h,chosen=best
    right=sz if side=='E'else 1.075
    left=sz if side==k else 1.075
    if left==1.075:q=x;mm=loadmin(c,k);t=table(p,f'{c}-{k}-raw-quotes')
    else:q=h;t,mm=chosen
    ref=h if side=='E'else y
    persist(p,c,k,'risk',q,t,mm);storepath(p,f'{c}-{k}-standard',ref)
    _,peak=downside(q,mm);_,p0=downside(x,loadmin(c,k))
    tr=metric(q,ref,0,train)
    return dict(cost=c,key=k,matched=int(err<=.005),scale=left,reference=right,side=side,gap=err,trials=steps,
        hits=sum(p0[:train-cut]>=1)+sum(peak[:train-cut]>=1),peak=max(peak[:train-cut]),calmar=tr['calmar'],sortino=tr['sortino'],
        cagr=tr['cagr'],dd=tr['dd'],diff=tr['excessCM'],vol=vol(q),baseVol=vol(ref))
def work(arg):
    c,keys=arg
    return [fit(c,k)for k in keys]
def scales(c,k):
    if k=='129E':return float(only(table(hist.fit,'results-'+c),key=k,ref='E',phase='full')['scale']),1.075
    row=only(table(locator[k],'fit'),key=k,cost=c)
    return float(row['scale']),float(row['reference'])
def lead():return leaders()[-1]
def summary(k,rows):
    if k=='129E':
        s=[]
        for c in costs:
            x=load(hist.deep/f'{c}-{k}-normal.npz');np.testing.assert_array_equal(x['nav'],series(c,k,'risk')['nav']);p=metric(x,full(c,'E'),0,train)
            _,a0=downside(full(c,k),load(F.mfile(c,k,'normal')))
            _,b0=downside(x,load(hist.deep/f'{c}-{k}-normal-minutes.npz'))
            s.append(dict(calmar=p['calmar'],sortino=p['sortino'],cagr=p['cagr'],dd=p['dd'],matched=1,hits=sum(a0[:train-cut]>=1)+sum(b0[:train-cut]>=1)))
    elif k in groupsFlat(rows):s=pick(rows,key=k)
    else:s=pick(table(locator[k],'fit'),key=k)
    assert len(s)==2
    return dict(key=k,hits=sum(int(r['hits'])for r in s),matched=min(int(r['matched'])for r in s),low=min(float(r['calmar'])for r in s),sortino=min(float(r['sortino'])for r in s),cagr1=float(s[0]['cagr']),cagr2=float(s[1]['cagr']),dd1=float(s[0]['dd']),dd2=float(s[1]['dd']))
def groupsFlat(rows):return {r['key']for r in rows}
def select(n,pool0=None):
    p=dirs[n];parent=read(p/'protocol.json')['parameters']['detail']['parent']
    latest=groups[n];rows=[]
    for side in (() if (p/'fit.csv').exists() else ('higher','lower')):
        todo=[]
        for c in costs:
            keys=[k for k in latest if (intro(c,k)[2]==k)==(side=='higher')]
            if keys:todo.append((c,keys))
        if not todo:continue
        if pool0 and side=='higher':
            for items in pool0.map(work,todo):rows.extend(items)
        else:
            with ProcessPoolExecutor(len(todo))as pool:
                for items in pool.map(work,todo):rows.extend(items)
    rows.sort(key=lambda r:(r['cost'],r['key']))
    if (p/'fit.csv').exists():rows=table(p,'fit')
    else:save(p,'fit',rows)
    ranks=[summary(k,rows)for k in [parent,*latest]]
    if n<3:chosen=max(ranks[int(n==0):],key=lambda r:(-r['hits'],r['matched'],r['low'],r['sortino']))['key']
    else:
        def acceptable(t):
            return t['matched']and t['hits']<=ranks[0]['hits'] and t['low']>=.995*ranks[0]['low'] and all(t['cagr'+j]>=ranks[0]['cagr'+j]-.005 and t['dd'+j]<=ranks[0]['dd'+j]+.001 for j in ('1','2'))
        def size(k):
            q=keyrule(k)
            return len(set([q.refill,q.restart,q.attack])-{'keep'}), sum(v!='keep'for v in (q.refill,q.restart,q.attack)),int(q.refill=='giveback'),['157E','157S','157O'].index(k)
        good=[r['key']for r in ranks[1:]if acceptable(r)]
        chosen=min(good,key=size) if good else '157E'
        for c in costs:compare_path(series(c,'157E','risk'),series(c,parent,'risk'))
    save(p,'design',ranks)
    review='保留父版'if chosen==parent else '进入下一阶段'
    print('selected',n,chosen,flush=True)
    end(p,review+' '+chosen+'。仅据训练段，不按后段重选。',selected=chosen,base=parent)
def recover():
    old=home/'01-refill-r1';p=dirs[0]
    if check(p) or (p/'protocol.json').exists():return
    assert check(plan)
    note=read(old/'protocol.json')['parameters']['detail']
    snapshot={q.name:digest(q)for q in old.iterdir()if q.suffix in ('.csv','.npz')}
    assert 'fit.csv' in snapshot and len(list(old.glob('*.npz')))==30
    freeze(p,'154',[plan,hist.deep],dict(**note,summaryRepair='原母版摘要从MS139全压力文件取含未退出额度的原账本，验证与原压缩净值逐位一致。复制已完成的原始路径并逐项验算，沿用原选择，不改候选。',aborted=digest(old/'failed_run.json'),snapshot=snapshot))
    from tools.data_center.storage import atomic_write
    for name,sha in snapshot.items():
        atomic_write(p/name,(old/name).read_bytes());assert digest(p/name)==sha
    for c in costs:
        compare_path(load(file(p,c,'129E','raw')),full(c,'129E'))
        for k in groups[0]:
            line=only(table(p,'fit'),cost=c,key=k)
            v=series(c,k,'risk');y=benchmark(c,k)
            assert abs(float(line['calmar'])-metric(v,y,0,train)['calmar'])<1.e-10
def run():
    recover()
    with ProcessPoolExecutor(2)as pool:
        for n,p in enumerate(dirs):
            if check(p):continue
            if not (p/'protocol.json').exists():prepare(n,pool)
            if (p/'failed_run.json').exists():raise RuntimeError(p.name)
            if not all(file(p,c,k,'raw').exists()for k in groups[n]for c in costs):raise RuntimeError('raw still incomplete')
            try:select(n,pool)
            except Exception as e:failed(p,e);raise
if __name__=='__main__':run()
