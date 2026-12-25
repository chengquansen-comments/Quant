"""Matched changes of third-sleeve instruments, with a separate early-only module test."""
from .z8_jf_inputs_r2 import *
from . import z8_jf_inputs_r2 as inp
from types import SimpleNamespace
def metrics(day,nav,daily):
    dd=1-daily/np.maximum.accumulate(daily)
    x=gate.engine.nav_stats(nav,day)
    return dict(cagr=x['cagr'],total=x['total'],dd=max(dd),calmar=x['calmar'],sharpe=x['sharpe'],sortino=x['sortino'],es95=x['cvar95'],
        end=nav[-1],days20=int(sum(dd>=.20)),runs20=int(sum(np.maximum.reduceat(dd,np.flatnonzero(dd==0))>=.20)))
def series0(c,idx):
    with np.load(DIR/'prices.npz')as q,np.load(du.panel.out/(c+'.npz')) as z:
        days=q['days'].tolist();t=du.dates
        assert days[-len(t):]==t==z['dates'].tolist()
        cl,op,px=z['cl'],z['op'],z['px']
        ar=list(du.assets)
        for j in idx:
            ar[j]=assets1[j];px[:,j]=q['cl'][:,4+j];op[:,j]=q['op'][-len(t):,4+j];cl[:,j]=px[-len(t):,j]
    seq=du.parent.signals(px,t,1.)[0][195]
    short=du.parent.signals(px[:-150],t[:-150],1.)[0][195]
    assert str(seq[:-150])==str(short)
    return ar,cl,op,seq
def work(job):
    c,idx=job
    ar,cl,op,seq=series0(c,idx)
    d=du.ctx[c,'funded'];old=d.cl,d.op
    d.cl,d.op=dict(zip(ar,cl.T)),dict(zip(ar,op.T))
    key='orig' if not idx else '+'.join(assets1[j]for j in idx)
    book=(tuple(ar),seq,[1.]*len(du.dates),'lgs',[(1.,)*6]*len(du.dates),True,.5)
    res=[]
    try:
        for k in paths:
            y=engine(c,k,alt=book)
            if not idx:
                with np.load(root/'paths.npz')as z:
                    n=next(i for i,u in enumerate(data(root,'metrics'))if (u['cost'],u['key'],u['scenario'])==(c,k,'normal'))
                    np.testing.assert_array_equal(y.nav,z['nav'][n]);np.testing.assert_array_equal(y.calendar,z['cal'][n])
            m=du.metric(c,k,'normal',y)
            m.update(change=key,variant=versions[k],**metrics(du.dates,y.nav,y.calendar))
            before=du.dates.index('2025-09-05')
            m.update(pre=y.nav[before]/y.nav[0]-1,post=y.nav[-1]/y.nav[before]-1,net3=y.source['legs'][:,2].sum())
            res.append((m,y.nav,y.calendar,y.gross,y.reserve,y.source['legs']))
    finally:d.cl,d.op=old
    return res
def early():
    EARLY.mkdir(exist_ok=True)
    p=read_json(DIR/'protocol.json')
    p.update(strategy_id='Z8.JX-early',baseline='Z8.JX-169@0.1.0',variants=['Z8.JX-195@0.1.0','Z8.JX-169@0.1.0'],windows=p['windows'][0],
        execution='早期仅有第三仓。2013-01-11起预热，2015年首个共同收盘至2021-10-05。10万U空仓起，固定最多50%可用，原目标第一步2.5个百分点随后5点，次日开盘撮合。前四腿按上市日线，后两种尚未上市且强制无目标。对照为同月度选取和同容量、不启用195过热退出及等待的169。含主压费用。无假设双核心收益，不计入前瞻。',
        data_visibility=dict(input=verified(DIR),script=digest(Path(__file__)),engine=digest(Path(du.guard.__file__))))
    freeze(EARLY,p)
    with np.load(DIR/'prices.npz')as a:days=a['days'].tolist();panel=a['cl'];opens=a['op']
    first=days.index('2015-01-02');last=days.index('2021-10-06');t=days[first:last];N=len(t)
    records=[];curves=[]
    for idx in [[],*sets]:
        ids=[i+4 if i in idx else i for i in range(4)]
        key='+'.join(assets1[j] for j in idx)or 'orig'
        px=np.column_stack([panel[:last,ids],np.full((last,2),np.nan)])
        s=du.parent.signals(px,t,1.)[0][195]
        assert all(max(x[1][5:])==0 for x in s)
        cl=np.column_stack([px[first:,:4],np.ones((N,2))]);op=np.column_stack([opens[first:last,ids],np.ones((N,2))])
        ar=[(assets0+assets1)[i] for i in ids]+list(du.assets[4:])
        for c in cost:
            d=SimpleNamespace(ds=t,room=np.full(N,.5),cl=dict(zip(ar,cl.T)),op=dict(zip(ar,op.T)),fee=du.u.COST[c])
            for name,seq in [('195',s),('169',[(169,row[1],row[2],0.)for row in s])]:
                b={name:(tuple(ar),seq,[1.]*N,'lgs',[(1.,)*6]*N,True,.5)}
                params={name:dict(scale=np.ones((N,2)),life=5,layer=False,cash=False,empty=False,dual=False,fraction=1.,off=[name],type='constant',rate=0.,quote=du.Q)}
                cb,tr=du.guard.bind(d,name,b,params,trace=True)
                nav=[1.e5]
                for i in range(N-1):
                    reserve,pnl,_=cb(i,nav[-1],np.zeros(7),nav[-1],np.zeros(7))
                    assert reserve<=nav[-1]*.5+1.e-5
                    nav.append(nav[-1]+pnl)
                y=np.array(nav)
                records.append(dict(variant='Z8.JX-'+name+'@0.1.0',cost=c,key=name,change=key,**metrics(t,y,y),
                  mean=np.mean([q['actual_usd']/n for q,n in zip(tr.rows,y[1:])]),turn=sum(q['turn'] for q in tr.rows),fees=sum(q['fee']for q in tr.rows)))
                curves.append(y)
    rowsave(EARLY,'early.csv',records);store(EARLY/'paths.npz',dates=t,nav=np.stack(curves))
    finish(EARLY,dict(paths=len(records),scope='third_only',forward=0));print(verified(EARLY))
def run():
    OUT.mkdir(exist_ok=True)
    p=read_json(DIR/'protocol.json')
    p.update(strategy_id='Z8.JX-portfolios',variants=versions,windows=p['windows'][1],parameters=dict(p['parameters'],events=groups()),
        execution=read_json(root/'protocol.json')['execution']+' 只变更第三仓价格输入。六组含原篮子，均独立执行，实际未平与费用继承同一引擎。新篮子只作历史迁移，不进参数筛选。',data_visibility=dict(input=verified(DIR),parent=verified(root),code=digest(Path(__file__)),engine=digest(Path(jrun.__file__))))
    freeze(OUT,p);state=prepare()
    results=[]
    with ProcessPoolExecutor(4,initializer=boot,initargs=(state,))as pool:
        for v in pool.map(work,list(product(cost,[[],*sets]))):
            results+=v;print(len(results),flush=True)
    rowsave(OUT,'metrics.csv',[v[0]for v in results])
    store(OUT/'paths.npz',dates=du.dates,**{n:np.stack([v[i]for v in results])for i,n in enumerate(['nav','cal','gross','reserve','legs'],1)})
    finish(OUT,dict(total=len(results),forward=0));print(verified(OUT))
if __name__=='__main__':
    import sys
    early() if 'early' in sys.argv else run()
