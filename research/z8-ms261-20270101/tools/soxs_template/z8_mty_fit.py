"""Develop on the 813 decision returns only. No score from the remaining 487 affects selection."""
from .z8_mty_book import *
def calibrate(task):
    c,k,goal=task
    x=path(c,k);m=path(c,k,True)
    if k in controls and abs(goal-float(one(table(lastStudy.matched,'fit'),cost=c,key=k)['goal']))<1.e-12:
        u=one(table(lastStudy.matched,'fit'),cost=c,key=k)
        if float(u['scale'])!=1.075:storex(matched,c,k,lastStudy.book(c,k),lastStudy.book(c,k,mm=True))
        return {q:(val if q in ('key','cost','steps')else float(val))for q,val in u.items()}
    v=vol(x,cut)
    trace=[(1.075,v/goal-1.)]
    best=abs(trace[-1][1]),1.075,x,m
    for _ in range(4):
        if best[0]<=.0024:break
        level,g=trace[-1]
        slope=(1.+g)/level
        if len(trace)>1:
            u,err=trace[-2]
            slope=float(np.clip((g-err)/(level-u),.15,2.))
        lv=float(np.clip(level-g/slope,.8,1.075))
        if min(abs(lv-s)for s,_ in trace)<1.e-9:break
        y,n=sim(c,k,lv)
        gap=vol(y,cut)/goal-1.
        trace.append((lv,gap))
        if abs(gap)<best[0]:best=abs(gap),lv,y,n
    _,level,y,n=best
    if level!=1.075:storex(matched,c,k,y,n)
    row=evaluate(c,k,x,m);u=evaluate(c,k,y,n)
    print('fit',c,k,round(level,5),round(u['cm'],5),flush=True)
    return dict(key=k,cost=c,goal=goal,scale=level,steps=json.dumps(trace),**{m0+col:v for m0,q in [('raw_',row),('risk_',u)] for col,v in q.items()if col not in ('key','cost')})
def rank(rows,k):
    d0=pick(rows,key=k);assert len(d0)==2
    heavy=0;hits=0
    for row in d0:
        mother=one(rows,key=B,cost=row['cost'])
        for m in ['raw','risk']:
            heavy+=max(0,int(row[m+'_heavy'])-int(mother[m+'_heavy']))
            hits+=int(row[m+'_hits'])
    return (-hits,min(int(q['match'])for q in d0),-heavy,*[min(float(r[f])for r in d0)for f in ['risk_cm','raw_cm','risk_sortino']])
def preserved(rows,key,base):
    if rank(rows,key)[:3]!=rank(rows,base)[:3]:return False
    for c in costs:
        v=one(rows,cost=c,key=key);w=one(rows,cost=c,key=base)
        for mode in ['raw_','risk_']:
            if v[mode+'cm']<.995*w[mode+'cm'] or v[mode+'dd']>w[mode+'dd']+.001 or v[mode+'cagr']<w[mode+'cagr']-.005:return False
    return True
def run():
    if sealed(matched):return
    assert all(sealed(p)for p in stages)
    goals={c:min(vol(path(c,k),cut)for k in keys)for c in costs}
    freeze(matched,[plan,*stages],dict(standard='仅813期开发波动，先向同成本共同最低波动拟合，双核心一起缩放；相对正式和母版各核0.5%。领先者并不自动晋升。',target=goals))
    try:
        with ProcessPoolExecutor(int(os.environ.get('MTY_N','4')))as pool:rows=list(pool.map(calibrate,[(c,k,goals[c])for k in keys for c in costs]))
        for q in rows:
            q['gap']=q['risk_vol']/one(rows,key=B,cost=q['cost'])['risk_vol']-1.
            q['motherGap']=q['risk_vol']/one(rows,key=D,cost=q['cost'])['risk_vol']-1.
            q['match']=int(max(abs(q['gap']),abs(q['motherGap']))<=.005)
        best=lambda g:max(g,key=lambda k:rank(rows,k))
        leaders=[best(g)for g in groups]
        top=best(active);win=top
        for k in ('206C','206L'):
            if preserved(rows,k,top):win=k;break
        csvout(matched,'fit',rows)
        csvout(matched,'rank',[dict(key=k,rank=str(rank(rows,k)),preserved=preserved(rows,k,top))for k in keys])
        end(matched,winner=win,top=top,groups=leaders,withParent=best([B]+active))
    except Exception:fail(matched);raise
def results():return read(matched/'results.json')['results']
def selected():return results()['winner']
@lru_cache(None)
def scale(c,k,mode='risk'):
    return 1.075 if mode=='raw'else float(one(table(matched,'fit'),key=k,cost=c)['scale'])
def book(c,k,mode='risk',mm=False):
    return path(c,k,mm)if scale(c,k,mode)==1.075 else load(fp(matched,c,k,'normal-mm'if mm else 'normal'))
if __name__=='__main__':run()