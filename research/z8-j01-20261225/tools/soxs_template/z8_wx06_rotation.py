"""WX06-D post hoc falsification: frozen D25 on basket substitutions and inventory timing."""
from .z8_wx06_eval import *
from .z8_wx06_native_r2 import venue,prev
more=R/'z8-wx06-rotation_20261226'
which=['J01','D25','D50']
def fn(k,continuous=False):
    def price(i,j,limit,opening,tick,first,flat,rotate):
        return shift(limit,opening,tick,variants[k][1])if k!='J01'and rotate else limit
    sim=lambda amt,fix:fixed.locally(custom(amt,fix),wxquote=price)
    game=fixed.locally(fixed.run_engine,simulator=sim)
    return lambda c,ignored,alt=None,native=None:game(c,j1,size,alt=alt,native=native,fixed=not continuous)
def alt(task):
    c,k,j=task
    y=fixed.locally(base.chk.alt_run,engine=fn(k))(c,k,j)
    return y.nav,y.calendar
def run():
    more.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX06-rotation',data_visibility=dict(parent=verified(final),tape=verified(native),code=digest(Path(__file__)),transfers=verify(base.transfers.out)))
    p['parameters'].update(reason='D25为已见结果表现较好的邻档。以下均属观察，不扩充参数。对比D50及J01，同期虚拟双币、第三仓四次单替换与全替换、94期原生固定及复利、按年切回、首次报价前压力与老仓连续积压。只记录，不晋级。',replacements=base.chk.cross.repl,holds=which)
    freeze(more,p)
    st=base.prepare();base.boot(st)
    nav=[];cal0=[];rows=[];days=[];holds=[]
    def save(c,k,label,v,q,l=0,d=0):
        row=dict(cost=c,key=k,i=len(nav),group=label,total=v[-1]/v[l]-1,dd=risk(q[d:])['dd'],start=l)
        if k!='J01' and not label.startswith('year'):
            r=next(a for a in rows if a['cost']==c and a['key']=='J01'and a['group']==label)
            row.update(rel=(row['total']+1)/(r['total']+1)-1,ddd=row['dd']-r['dd'])
        if label.startswith('year'):row['rel']=v[-1]/np.load(path('J01',c))['nav'][-1]-1
        nav.append(v);cal0.append(q);rows.append(row)
    for c in cost:
        for k in which:
            y=fn(k)(c,k)
            z=dict(np.load(path(k,c)));np.testing.assert_array_equal(z['nav'],y.nav)
            s=np.array([r[10] for r in y.source['bounds']]);eq=np.array([r[4]for r in y.source['bounds']])
            pre=G.stress(s,1.10*G.SEVERE,eq,du.settled.TABLE)
            assert np.all(pre<=z['peaks'][:,2]+1.e-8)
            for i in np.flatnonzero(z['peaks'][:,2]>=.85):
                days.append(dict(key=k,cost=c,day=du.dates[i],before=pre[i],peak=z['peaks'][i,2],newfirst=z['peaks'][i,3]))
            gap=(z['sales'][:,:,:,0]-z['sales'][:,:,:,1]).sum(2)
            for ph,l,r in spans:
                runs=[]
                for j in range(4):
                    for a,b in np.flatnonzero(np.diff(np.r_[False,gap[l:r,j]>1.e-6,False].astype(int))).reshape(-1,2):
                        runs.append(int(b-a))
                holds.append(dict(key=k,cost=c,phase=ph,missed=len(runs),repeat=sum(v>=2 for v in runs),longest=max(runs,default=0)))
        for yr in sorted(set(s[:4]for s in du.dates[:-1])):
            idx=[i for i,d in enumerate(du.dates[:-1])if d.startswith(yr)]
            y=execute(c,'D25',sch={min(idx):'J01',max(idx)+1:'D25'})
            save(c,'D25','year'+yr,y.nav,y.calendar)
    print('years',flush=True)
    tasks=list(product(cost,which,[(0,),(1,),(2,),(3,),(0,1,2,3)]))
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(st,))as pool:
        for (c,k,j),(v,q) in zip(tasks,pool.map(alt,tasks)):
            save(c,k,'basket'+'+'.join(base.chk.cross.repl[i]for i in j),v,q)
    print('basket',flush=True)
    base.boot(base.prepare(two=True))
    for c,k in product(cost,which):
        y=fn(k)(c,k)
        assert not any(t[2]==3 for t in y.source['requests'])
        save(c,k,'two',y.nav,y.calendar,982,1430)
    prev.prepare_native()
    for c,k,ledger,h,mode in product(cost,which,[False,True],[1,2],['liquid','thin']):
        f,fees=venue(mode,h);fees[0]=nt.ctx[c].fee
        a,t=fn(k,ledger)(c,k,native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],f,size))
        tag='native-'+('compound' if ledger else 'fixed')+'-'+mode+'-'+str(h)
        save(c,k,tag,a['nav'],a['calendar'])
        if k!='D25':
            v=next(q for q in data(native,'native')if q['key']==k and q['cost']==c and q['ledger']==('compound'if ledger else 'fixed')and q['mode']==mode and q['factor']==str(h))
            np.testing.assert_allclose(rows[-1]['total'],float(v['total']),atol=1.e-10)
    store(more/'paths.npz',**{'nav'+str(i):v for i,v in enumerate(nav)},**{'cal'+str(i):v for i,v in enumerate(cal0)})
    rowsave(more,'compare.csv',rows);rowsave(more,'risk.csv',days);rowsave(more,'holds.csv',holds)
    finish(more,dict(paths=len(rows),forward=0));print(verified(more))
if __name__=='__main__':run()
