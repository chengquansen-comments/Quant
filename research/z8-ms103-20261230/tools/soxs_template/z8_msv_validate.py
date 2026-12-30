"""Paired robustness replay, no change to the ten mechanisms or previous runs."""
from .z8_msv_rounds import *
from . import z8_msu_counter as counter,z8_wx06_water as quote
G=H/'11-neighbors'
E=H/'12-stress'
U=H/'13-controls'
def picks():
    good=[k for k in centers if read_json(folder(k)/'results.json')['results']['safe']]
    return list(dict.fromkeys(['53','54',max(good or centers,key=low)]))
def masks(k):
    counterdelta=m.d.locally(counter.delta,get=get)
    return m.d.locally(counter.cuts,delta=counterdelta)(k)
def runwalk(mode):
    universe=['D',*centers];path=[GateRule()]*N;steps=[]
    for i in range(504,N,126):
        l=0 if mode=='expand'else max(0,i-505)
        end=min(i+126,N)
        score=lambda k:min(z.metric(get(c,k),l,i-1)['calmar']for c in COST)
        key=max(universe,key=score)
        path[i:end]=[GateRule()if key=='D'else family[key]]*(end-i)
        steps.append(dict(train=dates[l],trainEnd=dates[i-1],first=dates[i],until=dates[end],key=key,score=score(key)))
    return path,steps
def neighbors(c):
    for k in family:
        if k in centers:continue
        x,_,_=full(c,family[k])
        h.store(G/f'{c}-{k}.npz',**x)
        print(c,k,flush=True)
def record(c,k,s):
    tape=[];prev=quote.flowdetail
    def tap(y):
        out=prev(y)
        z0=y.source;b=z0['bounds']
        np.testing.assert_array_equal([v[0]for v in b],np.arange(1300))
        req=np.array([v[8][:4]for v in b]);px=np.array([v[9][:4]for v in b])
        prior=np.array([v[10][:4]*v[4]/S for v in b])
        plus=np.zeros_like(req);minus=np.zeros_like(req)
        first=np.full(len(b),np.inf);last=np.full(len(b),-np.inf)
        for oid,j0,t,p,qty in z0['fills']:
            i=z0['requests'][oid][0]
            if j0>3:continue
            if qty>0:plus[i,j0]+=qty;first[i]=min(first[i],t)
            else:minus[i,j0]-=qty;last[i]=max(last[i],t)
        tape.append((prior,plus*px/S,minus*px/S,np.maximum(-req,0.)*px/S,np.maximum(req,0.)*px/S,first,last))
        return out
    with patch.object(quote,'flowdetail',tap):x,b=late(c,family[k],s)
    if s in ('normal','stuck'):
        y=sub(c,k,s)
        for n in x:np.testing.assert_array_equal(y[n],x[n],err_msg=n)
    if s=='native':return x,b
    assert len(tape)==2
    prior,buy,sold,due,new,first,last=tape[-1]
    m0,q=old.existing(x);m0[:,:4]=prior
    def price(extra):
        w=m0.copy();w[:,:4]+=extra
        return old.calc(w,q)
    approved=price(new);ordered=price(buy);remaining=(due-sold).sum(1)
    assert max(approved-x['limits'][:,4])<1.e-8 and max(ordered-approved)<1.e-8
    swap=(due.sum(1)>1.e-9)&(buy.sum(1)>1.e-9)
    left=swap&(remaining>1.e-9)
    early=swap&~left&(first<last)
    tie=swap&~left&(first==last)
    b.update(arrival=np.c_[swap,left,early,tie,ordered,approved,price(buy-sold),buy.sum(1),due.sum(1),sold.sum(1)])
    return x,b
def stress(c):
    for k in picks():
        for s in ['half','half3','exOil','native','normal','stuck']:
            x,b=record(c,k,s)
            if s in ['normal','stuck']:h.store(E/f'{s}-{c}-{k}.npz',arrival=b['arrival'])
            else:h.store(E/f'{s}-{c}-{k}.npz',**x,**b)
            print(c,k,s,flush=True)
@lru_cache(14)
def sized(c,k,f):
    if k in family:return full(c,family[k],scale=f)[0]
    return counter.shrink(c,k,f)
matched=m.d.locally(counter.match,U=U,get=get,resized=sized)
def controls(c):
    vals=[];removed=[];walks=[]
    for k in picks():
        cache={}
        for name,sets in masks(k).items():
            token=tuple(map(tuple,sets))
            if token not in cache:
                schedule=[family[k]]*N
                for l,r in token:schedule[l:r]=[GateRule()]*(r-l)
                item=full(c,family[k],schedule=schedule)[0]
                np.testing.assert_allclose(item['nav'][:token[0][0]+1],get(c,k)['nav'][:token[0][0]+1],atol=1.e-9)
                file=f'omit-{c}-{k}-{name}.npz';h.store(U/file,**item);cache[token]=file,item
            file,item=cache[token]
            for ph in ['full','pre','post']:
                removed.append(dict(key=k,cost=c,case=name,file=file,**compare(item,get(c,'D'),ph)))
        print(c,k,'ablate',flush=True)
        for ph in ['full','post']:vals.append(matched(c,k,'D',ph))
        print(c,k,'same',flush=True)
    for label in ('expand','roll'):
        route,parts=runwalk(label)
        x=full(c,GateRule(),schedule=route)[0]
        np.testing.assert_allclose(x['nav'][:505],get(c,'D')['nav'][:505],atol=1.e-9)
        h.store(U/f'{label}-{c}.npz',**x)
        for k in ['D','29','44','51','R','JLR96']:
            for t in [dict(key='combined',first=dates[504],until=dates[-1]),*parts]:
                i,j0=dates.index(t['first']),dates.index(t['until'])
                v=z.metric(x,i,j0);y=z.metric(get(c,k),i,j0)
                walks.append(dict(method=label,ref=k,cost=c,first=t['first'],end=t['until'],key=t['key'],**v,otherCM=y['calmar'],relative=v['multiple']/y['multiple']-1))
    for n,t in [('matched',vals),('withdraw',removed),('walk',walks)]:tab(U/f'{n}-{c}.csv',t)
def run():
    for w in [B,C,Y,*map(folder,centers)]:valid(w)
    targets=picks()
    tests=[(G,neighbors,dict(near=['a','b'],method='二十条全组合邻域，同一权益和批准，参数已在00-design冻结，不参与中心择优。')),
       (E,stress,dict(picks=targets,method='常规、阻塞复查原始全路径，另跑去布油、加密减半、第三仓半量、原生94期。按实际模拟成交流计加密先买和旧减单未完，不混入V7真实分时成交。')),
       (U,controls,dict(picks=targets,events={k:masks(k)for k in targets},walk=[runwalk(t)[1] for t in ['expand','roll']],method='母版同期替换，旧仓、义务和未用机制时钟延续或暂停，不重新开账。配平高侧基础申请，限四次、名义差0.001。'))]
    with ProcessPoolExecutor(2)as pool:
        for out,func,notes in tests:
            if (out/'results.json').exists():valid(out);continue
            lock(out,'MS53-62-'+out.name,[Y,B,*map(folder,centers)],notes,labels)
            try:list(pool.map(func,COST));done(out,selected=targets)
            except Exception as e:fail(out,e);raise
if __name__=='__main__':run()
