from .z8_jf_transfer import *
failed=EARLY.with_name('z8-jearly-r2_20261225')
EARLY=failed.with_name('z8-jearly-r3_20261225')
def early():
    EARLY.mkdir(exist_ok=True)
    p=read_json(DIR/'protocol.json')
    p.update(strategy_id='Z8.JX-early-r3',baseline='Z8.JX-169@0.1.0',variants=['Z8.JX-195@0.1.0','Z8.JX-169@0.1.0'],windows=p['windows'][0],
        execution='早期仅有第三仓。2013-01-11起预热，2015年首个共同收盘至2021-10-05。10万U空仓起，固定最多50%可用，原目标第一步2.5个百分点随后5点，次日开盘撮合。前四腿按上市日线，后两种尚未上市且强制无目标。对照为同月度选取和同容量、不启用195过热退出及等待的169。含主压费用。无假设双核心收益，不计入前瞻。',
        data_visibility=dict(prior=digest(failed/'failed_run.json'),input=verified(DIR),script=digest(Path(__file__)),engine=digest(Path(du.guard.__file__))))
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
            for name,seq in [('195',s),('169',[(169,row[1],row[2],(-1,0.,0.,0.,-1,0.,0.,False,False))for row in s])]:
                b={name:(tuple(ar),seq,[1.]*N,'lgs',[(1.,)*6]*N,True,.5)}
                params={name:dict(scale=np.ones((N,2)),life=5,layer=False,cash=False,empty=False,dual=False,fraction=1.,off=[name],type='constant',rate=0.,quote=du.Q)}
                cb,tr=du.guard.bind(d,name,b,params,trace=True)
                nav=[1.e5]
                for i in range(N-1):
                    reserve,pnl,_=cb(i,nav[-1],np.zeros(7),nav[-1],np.zeros(7))
                    assert tr.rows[-1]['goal']<=.5+1.e-10 and reserve>=tr.rows[-1]['prior']*nav[-1]-1.e-6 and reserve<nav[-1]
                    nav.append(nav[-1]+pnl)
                y=np.array(nav)
                records.append(dict(variant='Z8.JX-'+name+'@0.1.0',cost=c,key=name,change=key,**metrics(t,y,y),
                  maxreserve=max(q['reserve']for q in tr.rows),mean=np.mean([q['actual_usd']/n for q,n in zip(tr.rows,y[1:])]),turn=sum(q['turn'] for q in tr.rows),fees=sum(q['fee']for q in tr.rows)))
                curves.append(y)
    rowsave(EARLY,'early.csv',records);store(EARLY/'paths.npz',dates=t,nav=np.stack(curves))
    finish(EARLY,dict(paths=len(records),scope='third_only',forward=0));print(verified(EARLY))

if __name__=='__main__':early()
