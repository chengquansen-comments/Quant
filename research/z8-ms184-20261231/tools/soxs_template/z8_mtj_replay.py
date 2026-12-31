"""Rounds 4, 5, 7, 8 and 9. Independently frozen validation replays, no retuning."""
from .z8_mtj_fit import *
def parentkey(k):return '129E'
def neighbor():
    q=arms[lead()]
    return {'150L':replace(q,amplitude=.75),'150H':replace(q,amplitude=1.25),'150S':replace(q,start=.75),'150F':replace(q,start=.85)}
def nulls(c):
    k=lead();v=regular(c,k);q=arms[k]
    level=v['permission'][:train-cut,1].mean()/1.075
    return {'152-flat':replace(q,fixed_cut=float(level)),'152-lag':replace(q,stale=True)}
def cuts_i(c):
    k=lead();x=regular(c,k);y=full(c,parentkey(k))
    changes=np.diff(np.log(x['nav']/y['nav']))
    sets={}
    for group,parts in [('event',breaks),('fixed',[(i,min(i+63,N))for i in range(cut,N,63)])]:
        positive=sorted([(i,j)for i,j in parts if i>=cut and changes[i:j].sum()>1.e-10],key=lambda q:-changes[slice(*q)].sum())
        for n in [1,3]:
            if len(positive)>=n:sets[c+group+str(n)]=sorted(positive[:n])
    return sets
def workers(c):
    k=lead();q=arms[k]
    cache={};rows=[];x=regular(c,k);parent0=parentkey(k)
    for case,parts in (cuts_i('main')|cuts_i('stress')).items():
        code=tuple(parts)
        if code not in cache:
            seq=[q]*1300
            for i,j in parts:seq[i-cut:j-cut]=[base_model(parent0)]*(j-i)
            v=simulate(c,k,q,route=seq)[0]
            np.testing.assert_allclose(v['nav'][:parts[0][0]+1],x['nav'][:parts[0][0]+1],rtol=1.e-10)
            storepath(ablation,c+'-'+case,v);cache[code]=case,v
        label,v=cache[code]
        for b in [parent0,'124E','E']:
            y=full(c,b);m0=metric(v,y,0,N)
            rows.append(dict(key=k,cost=c,case=case,file=label,ref=b,grouping='parent',start=dates[parts[0][0]],delta=v['nav'][-1]/x['nav'][-1]-1,**m0))
    if rows:save(ablation,'restore-'+c,rows)
    print(c,'restored',flush=True)
@lru_cache(2)
def folds(mode):
    seq=[base_model('129E')]*1300;records=[]
    bank={(c,k):source(c,k)for c in costs for k in ['129E','134C','124E',*trialsJ]}
    for j in range(525,N,126):
        b=j-525 if mode=='roll'else 0;end=min(N,j+126)
        def score(k):return min(metric(bank[c,k],full(c,'E'),b,j-21)['calmar']for c in costs)
        candidates=['129E','134C','124E',*trialsJ]
        values={t:score(t)for t in candidates};k=max(candidates,key=values.get)
        p=arms[k]if k in trialsJ else base_model(k)
        seq[j-cut:end-cut]=[p]*(end-j)
        records.append(dict(trainStart=dates[b],trainEnd=dates[j-21],start=dates[j],end=dates[end],key=k,lower=values[k],n=end-j))
    return seq,records
def walk(c):
    k=lead();q=arms[k];cache={};rows=[]
    for mode in ['expand','roll']:
        seq,records=folds(mode);key=tuple(seq)
        if key not in cache:
            x=simulate(c,k,q,route=seq)[0]
            np.testing.assert_allclose(x['nav'][:526],full(c,'129E')['nav'][:526],rtol=1.e-10)
            cache[key]=x
        x=cache[key];storepath(rolldir,c+'-'+mode,x)
        for b in ('129E','134C','124E','E'):
            y=full(c,b)
            for tag,l,r in [('joint',525,N),('late',train,N),('post',1091,N)]:
                rows.append(dict(cost=c,method=mode,ref=b,phase=tag,otherCM=metric(y,y,l,r)['calmar'],**metric(x,y,l,r)))
    save(rolldir,'walk-'+c,rows)
def prep_standard(c):
    k=lead();_,value=scales(c,k)
    for sc in stages[1:]:storepath(testdir,c+'-'+sc+'-standard',baseline(c,value,sc))
def examine(c):
    k=lead();q=arms[k];size,base=scales(c,k)
    saved={};args=[]
    for label,s,baseq in [('raw',1.075,1.075),('risk',size,base)]:
        for sc in stages:
            if (s,sc) in saved:x,mm=saved[s,sc]
            elif sc=='normal':
                path=rawdir if label=='raw' else fitdir
                x=regular(c,k,path);mm=course(c,k,path)
            else:
                x,logs,mm=simulate(c,k,q,scene='normal' if sc=='omit'else sc,scale=s,minute=True,omit=sc=='omit')
                persist(testdir,c,label,sc,x,logs,mm)
            saved[s,sc]=x,mm
            if sc=='normal' and label=='risk':ref=ref_path(c,k)
            elif baseq!=1.075:ref=load(testdir/f'{c}-{sc}-standard.npz')
            else:ref=F.stresspath(c,'E',sc)

            assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
            p,v=downside(x,mm)
            for power in (1.1,1.3,1.5):
                arr=pair.sheet(dict(x,nav=x['nav'][cut:]),power)
                for key,seq in arr.items():
                    if key=='upper':continue
                    args.append(dict(key=k,cost=c,series=label,case=sc,mult=power,stage=key,peak=max(seq),hits=sum(seq>=1.),day=dates[cut+int(seq.argmax())]))
    save(testdir,'shocks-'+c,args)

def controls(c,book,output):
    k=lead();rows=[]
    for name,model in book.items():
        v,t,m=simulate(c,name,model,minute=True)
        persist(output,c,name,'normal',v,t,m)
        _,risk=downside(v,m)
        for b in [k,'129E','E','124E']:
            y=source(c,b)
            for ph,(l,r)in segments.items():
                days0=risk[max(0,l-cut):r-cut]
                rows.append(dict(key=name,cost=c,phase=ph,ref=b,riskPeak=max(days0),hits=sum(days0>=1.),**metric(v,y,l,r)))
    save(output,'compare-'+c,rows)
def localtest(c):controls(c,neighbor(),neardir)
def clocktest(c):controls(c,nulls(c),placebo)
def detail(d):
    if d==rolldir:return dict(choose=lead(),folds={m:folds(m)[1]for m in ['expand','roll']},note='同一状态向前衔接。原倍率选择，配平已知整个训练段，不用于历史早折。')
    if d==ablation:return dict(choose=lead(),masks=cuts_i('main')|cuts_i('stress'),note='按相对直接母版的正对数贡献选择。全状态向前重演，保留负面及稀疏结果。')
    if d==neardir:return dict(choose=lead(),models={k:asdict(v)for k,v in neighbor().items()})
    if d==testdir:return dict(choose=lead(),clock=stages,pressure=[1.1,1.3,1.5],note='两档原倍率和锁定匹配倍率，日级审批与分钟核验。')
    return dict(choose=lead(),models={c:{k:asdict(v)for k,v in nulls(c).items()}for c in costs},note='前813期平均折扣比例恒定或只将附加压力信号延迟一个决策。')
def run():
    assert check(fitdir)
    rows=[(rolldir,walk,'147','复核扩展和滚动的原倍率时序选择，保留末段不足一折。'),(ablation,workers,'148','按收益增量切回母版，不重置存量。'),(neardir,localtest,'150','四个邻档不回选。'),(testdir,examine,'151','每档原倍率及等风险六情景，不用结果挑参数。'),(placebo,clocktest,'152','检验压力信号时间价值，保留恒定及延迟对照。')]
    with ProcessPoolExecutor(2) as pool:
        for p,fn,stage,txt in rows:
            if check(p):continue
            freeze(p,stage,[plan,rawdir,fitdir],detail(p))
            try:
                if p==testdir and any(scales(c,lead())[1]!=1.075 for c in costs):
                    with ProcessPoolExecutor(1)as iso:list(iso.map(prep_standard,costs))
                list(pool.map(fn,costs))
                end(p,txt,selected=lead())
            except Exception as err:failed(p,err);raise
if __name__=='__main__':run()
