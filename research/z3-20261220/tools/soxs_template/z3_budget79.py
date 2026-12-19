"""Z3.78 / 79 paired full-portfolio simulation on the same joint-close clock."""
from .z3_basket78 import *
from . import z3_basket78_build as build,z3_basket78 as inp
from .z3_factorial77 import engine,tape,p,gate,n,prior,last,exits,marg
from datetime import date
from tools.data_center.storage import atomic_write,canonical
OUT=ROOT/'z3-budget-79_20261220'
KEYS=[idof(h,v) for h in [True,False] for v in [-1,*CAPS]]
FAMILY=tuple(dict.fromkeys((*f.FAMILY,*[k for k in KEYS if k!=BASE])))
def make3(c,row,panel):
    book=row['panel'];marks=row['book'];goals=row['goals']
    old7=read_json(s.OLD)[c];recent=read_json(s.TAIL)['scenario'][c]
    def read(file):
        if file==g.p.INPUT/f'{c}.json':return goals
        return read_json(file)
    intend=bind(g.p.intentions,read_json=read)
    rec=bind(g.reconstruct,p=ns(g.p,intentions=intend))
    ctx=rec(book,c,old7,recent,1)
    score=d.cap.features(book,marks)
    score[:,0]=score[:,2]*[1,0]
    args=(book,{1:ctx},score,np.array(panel['ratio'])),None
    return args,row['signal']
def calculate(c,args,sig,panel):
    b,ctx,scores,_=args[0]
    zero=qa.src.align.inputs(args,sig)
    base=ctx[1][0][3]*np.repeat(b['shares'],4,axis=1)[:,:,None]
    w=base.sum(1);w[:,:4]=zero
    semi=np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]
    plans={-1:(w,semi)}
    for cap in CAPS:
        plans[cap]=f.plan(args,c,sig,panel,(1,1,1,cap),None)
    raw=old.budget(scores,panel,(67,5))[0]
    return plans,dict(mult=raw.tolist(),shares=b['shares'],tilt=ctx[1][1][:,:4].tolist())
def verify():
    proto=read_json(RUN/'protocol.json')
    for k,v in proto['data_visibility']['inputs'].items():assert digest(x.Z1.REPO/k)==v,k
    return proto
def freeze():
    OUT.mkdir(exist_ok=True)
    proto=verify()
    proto.update(strategy_id='z3-budget-79')
    proto['data_visibility'].update(simulator=digest(Path(__file__)),inputs3={c:digest(RUN/(c+'.json')) for c in x.Z1.FEES})
    proto['parameters'].update(family=FAMILY,split=HYPE,groups='原13段危机分组相交；按共同收盘同步差额，含与不含各自从同篮子0起算。20版另对10、60；防止短样本冒充通过。')
    if not (OUT/'protocol.json').exists():jm.write_frozen(OUT/'protocol.json',proto)
    else:assert read_json(OUT/'protocol.json')==json.loads(json.dumps(proto))
def run():
    freeze()
    dates,args=d.prepare()
    start=dates.index(HYPE)
    panel=read_json(d.inp.PANEL)
    signal=read_json(qa.src.align.SIGNAL)
    source=read_json(qa.src.TARGETS/'ledger.json')
    parent=read_json(f.RUN/'ledger.json')
    prev=read_json(marg.RUN/'ledger.json')
    plans={};info={}
    for c in args:
        a=plans[c]={};q=info[c]={}
        for h in [True,False]:
            inputs,sig=(args[c],signal[c]) if h else make3(c,read_json(RUN/(c+'.json')),panel)
            group,q[str(int(h))]=calculate(c,inputs,sig,panel)
            for v,(w,y) in group.items():
                k=idof(h,v)
                if h:
                    ref=parent['targets'][c].get(k,prev['targets'][c].get(k))
                    if ref is not None:
                        np.testing.assert_allclose(w,ref,atol=1e-10,rtol=0,err_msg=k)
                        w=np.array(ref)
                else:
                    assert np.max(abs(w[:,3]))==0.
                    r,b=a[idof(True,v)]
                    np.testing.assert_allclose(w[:start],r[:start],atol=1e-10,rtol=0,err_msg=k)
                    np.testing.assert_allclose(y[:start],b[:start],atol=1e-10,rtol=0,err_msg=k)
                    w[:start]=r[:start];y[:start]=b[:start]
                a[k]=w,y
        print(c,'both target prefixes passed',flush=True)
    atomic_write(OUT/'plans.json',canonical(dict(dates=dates,info=info,plans={c:{k:[w.tolist(),y.tolist()] for k,(w,y) in a.items()} for c,a in plans.items()})))
    _,ds,data=tape.load(dates);assert ds==dates
    sl,nd,minutes=engine.calendar('native',source)
    results={};ledger={}
    for c,a in plans.items():
        t=results[c]={};l=ledger[c]={}
        for h in (True,False):
            for v in [-1,*CAPS]:
                k=idof(h,v)
                t[k]={};l[k]={}
                w,y=a[k]
                for tag in (['normal','delay','native'] if v in [-1,*MAIN] else ['normal']):
                    native=tag=='native'
                    st,b=engine.replay(minutes if native else data,nd if native else dates,w[sl] if native else w,None if native else y,x.Z1.FEES[c],BASE if v==-1 else k,tag='delay' if tag=='delay' else 'normal',full=tag=='normal')
                    if h and k in parent['paths'][c]:
                        ref=parent['paths'][c][k].get('nav' if tag=='normal' else tag)
                        if ref:np.testing.assert_allclose(b['nav'],ref,rtol=1e-10)
                    if tag=='normal':
                        l[k].update({q:b[q] for q in ('nav','gross','calendar')})
                        l[k]['cost']=[[row[0],row[9],-row[10],row[11]/row[2]] for row in b['ledger']]
                        if not h:
                            np.testing.assert_array_equal(l[k]['nav'][:start+1],l[idof(True,v)]['nav'][:start+1])
                            assert all(abs(row[5][3])<1e-12 for row in b['ledger'])
                    else:l[k][tag]=b['nav']
                    t[k][tag]=st
                print(c,k,round(b['nav'][-1],2),flush=True)
        atomic_write(OUT/(c+'.json'),canonical(dict(paths=l,results=t)))
    lines=['# Z3.78 和 Z3.79 冻结路径','','全历史连续账本。三腿分支在入篮前与同上限四腿路径逐日净值一致。分段结果见配对审计。','','|版本|成本|全期年化|逐日回撤|共同Calmar|','|---|---|---|---|---|']
    for k in KEYS:
        for c,t in results.items():
            v=t[k]['normal'];lines.append(f"|{k}|{c}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|")
    d.save(OUT,read_json(OUT/'protocol.json'),dict(results=results),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()
