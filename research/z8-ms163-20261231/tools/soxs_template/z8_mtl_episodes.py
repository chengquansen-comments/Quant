"""MS161. Full chronological replays for market clusters and model selection."""
from .z8_mtl_run import *
@lru_cache(4)
def masks(kind='raw'):
    sets={}
    for c in costs:
        x,y=read_fixed(c,'157T',kind),read_fixed(c,'129E',kind)
        series0=np.diff(np.log(x['nav']/y['nav']))
        best=sorted([(i,j)for i,j in breaks if i>=cut and series0[i:j].sum()>1.e-10],key=lambda p:-series0[slice(*p)].sum())
        for n in (1,3):
            if len(best)>=n:sets[c+str(n)]=sorted(best[:n])
    return sets
@lru_cache(4)
def schedule(mode):
    keys=['129E','157T']
    data0={(c,k):read_fixed(c,k,'raw')for k in keys for c in costs}
    seq=[Rule()]*1300;rows=[]
    for j in range(525,N,126):
        l=0 if mode=='expand' else j-525
        end0=min(N,j+126)
        def value(k):return min(a.z.metric(data0[c,k],l,j-21)['calmar']for c in costs)
        choice=max(keys,key=value)
        seq[j-cut:end0-cut]=[single if choice=='157T'else Rule()]*(end0-j)
        rows.append(dict(train=dates[l],endTraining=dates[j-21],first=dates[j],last=dates[end0],n=end0-j,choice=choice,T=value('157T'),base=value('129E')))
    return seq,rows
def replay(c):
    ref=read_fixed(c,'129E','raw');t=read_fixed(c,'157T','raw')
    cache={};timing=table(staged,c+'-157T-boost')[:-1]
    startset={i for i,r in enumerate(timing)if r['changed']=='1'}
    def solve(label,items):
        ix=tuple(sorted(set(items)&startset))
        if ix in cache:return cache[ix]
        if not ix:v=t
        elif set(ix)==startset:v=ref
        else:
            u=restore(c,episodes,label,ix)
            v=execute_book(c,label,single,u)[0]
            np.testing.assert_allclose(v['nav'][:cut+ix[0]+1],t['nav'][:cut+ix[0]+1],rtol=1.e-10)
        storepath(episodes,c+'-'+label,v)
        cache[ix]=(v,label)
        return cache[ix]
    rows=[];parts=[]
    def record(label,name,v,typ,l,r,items):
        for k in mainkeys:
            base=read_fixed(c,k,'raw')
            for ph,(i,j)in segments.items():
                q=metric(v,base,i,j);other=metric(base,base,i,j)
                rows.append(dict(cost=c,case=label,file=name,kind=typ,ref=k,phase=ph,first=dates[l],last=dates[r],off=len(items),baseDD=other['dd'],baseCM=other['calmar'],**q))
    for i,items in enumerate(clusters(c)):
        label=f'161C{i+1:02}'
        v,name=solve(label,items)
        l,r=cut+min(items),cut+max(items)+1
        stop=min(N,r+21)
        record(label,name,v,'cluster',l,r,items)
        for end0,ph in [(r,'last+1'),(stop,'last+22')]:
            on=metric(t,v,l,end0) if end0-l>=10 else None
            def draw(x):
                y=x['cal'][days[l]:days[end0]+1];return max(1-y/np.maximum.accumulate(y))
            delta=t['nav'][end0]/t['nav'][l]*v['nav'][l]/v['nav'][end0]-1
            parts.append(dict(cost=c,case=label,phase=ph,first=dates[l],lastSignal=dates[r-1],until=dates[end0],n=len(items),onDD=draw(t),offDD=draw(v),avoided=draw(v)-draw(t),relative=delta,final=t['nav'][-1]/v['nav'][-1]-1))
        print(c,label,flush=True)
    save(episodes,'clusters-'+c,parts)
    for label,pairs in masks().items():
        ix=[x-cut for i,j in pairs for x in range(i,j)if x-cut in startset]
        v,name=solve(label,ix)
        record(label,name,v,'best',pairs[0][0],pairs[-1][1],ix)
    walk=[]
    for method in ['expand','roll']:
        seq,_=schedule(method)
        ix=[i for i,q in enumerate(seq) if q.attack=='keep' and i in startset]
        v,name=solve(method,ix)
        np.testing.assert_allclose(v['nav'][:526],ref['nav'][:526],rtol=1.e-10)
        for b in mainkeys:
            y=read_fixed(c,b,'raw')
            for ph,l,r in [('walk',525,N),('late',train,N),('post',1091,N)]:
                walk.append(dict(cost=c,method=method,ref=b,phase=ph,file=name,**metric(v,y,l,r)))
    save(episodes,'walk-'+c,walk);save(episodes,'withdraw-'+c,rows)
def run():
    assert check(may)
    if check(episodes):return
    freeze(episodes,'161-episodes',[protocol,may],dict(controls={c:clusters(c)for c in costs},masks=masks(),walk={q:schedule(q)[1]for q in ('expand','roll')},interpret='所有无改动日规则与母版相同。以实际受影响的日期集合复用相同回放。逐组从首信号到末信号后一个共同日及其后21期查看重置高水位的回撤，分组区间互不重叠，另计连续组合。'))
    try:
        for c in costs:replay(c)
        end(episodes,'按危机分组、最佳段及时间选模逐项复核，整条路径保留反馈。',selected='157T')
    except Exception as err:failed(episodes,err);raise
if __name__=='__main__':run()
