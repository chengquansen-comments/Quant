"""Ex post leave-date-out test. Replay inventory from the start, do not zero a realized return."""
from .z8_wx06_eval import *
ablate=R/'z8-wx06-dates_20261226'
def run():
    ablate.mkdir(exist_ok=True)
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    order=data(xdir,'orders');targets=[];table=[]
    for c in cost:
        bydate=np.diff(np.log(np.load(path('D25',c))['nav']/np.load(path('J01',c))['nav']))
        dates=[int(i)for i in np.argsort(-bydate)[:3]]
        other=sorted([o for o in order if o['cost']==c and o['key']=='D25'],key=lambda o:-float(o['net']))[:3]
        assert [int(o['i'])for o in other]==dates
        targets.append(dates)
    assert targets[0]==targets[1]
    masks=[[dates[0]],[dates[1]],[dates[2]],dates[:2],dates]
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX06-dates',data_visibility=dict(source=verified(final),same=verified(xdir),code=digest(Path(__file__))))
    p['parameters'].update(masks=masks,keys=['D25','D50'],reason='事后反证。D25两档单日净值贡献最大三天与固定委托前三一致，均源于SOL。按全部币种同日退回J01报价，次日回到原版本，携带实际库存重放。分段撤销仍为正式口径。')
    freeze(ablate,p)
    base.boot(base.prepare());nav=[];cal0=[]
    for c,k,m in product(cost,['D25','D50'],masks):
        sch={i:'J01'for i in m};sch.update({i+1:k for i in m})
        y=execute(c,k,sch=sch)
        ref=np.load(path('J01',c))['nav']
        table.append(dict(cost=c,key=k,omit='+'.join(ds[i]for i in m),count=len(m),rel=y.nav[-1]/ref[-1]-1,dd=risk(y.calendar)['dd'],dcal=cal(y.nav,ds)-cal(ref,ds)))
        nav.append(y.nav);cal0.append(y.calendar)
    coins0=[]
    for c,k in product(cost,names):
        for j in coins:
            oo=[v for v in order if v['cost']==c and v['key']==k and v['coin']==j]
            coins0.append(dict(cost=c,key=k,coin=j,**{t:sum(float(v[t])for v in oo)for t in 'price extra net saved_fee'.split()}))
    rowsave(ablate,'days.csv',table);rowsave(ablate,'coins.csv',coins0)
    store(ablate/'paths.npz',nav=np.stack(nav),cal=np.stack(cal0))
    finish(ablate,dict(count=len(table),forward=0));print(verified(ablate))
if __name__=='__main__':run()
