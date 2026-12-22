"""Private follow-up. Only status refresh of open known orders with an existing receipt."""
from .z3_v29_private import *
def run():
    source=P/'observations.json'
    data=z.read_json(source)
    cutoff=data['cut']
    rows=data['records']
    snap=P/'extended.json'
    if not snap.exists():
        if '--read-known' not in sys.argv:raise RuntimeError('cached observations required')
        client=z.sync()
        for j,row in enumerate(rows):
            if row and row.get('status') not in z.ENDSTATES:
                check=z.lookup(client,row['symbol'],str(row['orderId']))
                if check and check['clientOrderId']==row['clientOrderId']:rows[j]=check
                else:rows[j]=None
        z.jm.write_frozen(snap,dict(records=rows,cut=z.now()))
    data=z.read_json(snap)
    t=study.tape();origin=t[-1];end=origin+len(t[0])*60000
    result={}
    for h in [60,1440]:
        stats=[]
        for n,v in enumerate(data['records']):
            if not v or v.get('timeInForce')!='GTX' or v.get('type')!='LIMIT':continue
            start=int(v['time'])//60000*60000;stop=start+h*60000
            if stop>data['cut'] or start<origin:continue
            if v['status'] in z.ENDSTATES and v['status']!='FILLED' and int(v['updateTime'])<stop:continue
            if v['status'] not in z.ENDSTATES and v['status']!='NEW':continue
            if int(v['updateTime'])>=stop and v['status'] not in z.ENDSTATES:continue
            if v['status']=='NEW' and float(v['executedQty'])!=0:continue
            j=z.SYMS.index(v['symbol']);i=(start-origin)//60000
            if stop<=end:bars=t[0][i:i+h,j]
            else:
                f=P/f'extension-{h}-{n}.json'
                if not f.exists():
                    if '--read-known' not in sys.argv:continue
                    try:q=z.klines(v['symbol'],start,stop)
                    except ValueError:continue
                    z.jm.write_frozen(f,q.tolist())
                bars=z.np.asarray(z.read_json(f))
            assert len(bars)==h
            price=float(v['price']);qty=float(v['origQty'])
            actual=int(v['status']=='FILLED' and int(v['updateTime'])<stop)
            row=dict(day=start//86400000,actual=actual,side=v['side'],first=int(actual and int(v['updateTime'])<start+60000))
            for tag in ('strict','touch'):
                s=bars.copy()
                if tag=='touch':s[:,[1,2]]=s[:,[2,1]]
                for c,vol in [('main',.01),('stress',.005)]:
                    row[tag+c]=int(z.filled(s,v['side'],price,qty,t[4][j],vol)>=qty-1e-10)
            stats.append(row)
        agg={}
        for side in ('ALL','BUY','SELL'):
            sample=[r for r in stats if side in ('ALL',r['side'])]
            agg[side]=dict(n=len(sample),days=len({r['day'] for r in sample}),actual=sum(r['actual'] for r in sample),first=sum(r['first'] for r in sample))
            for k in ('strictmain','strictstress','touchmain','touchstress'):
                agg[side][k]=dict(filled=sum(r[k] for r in sample),miss=sum(r[k]<r['actual'] for r in sample),false=sum(r[k]>r['actual'] for r in sample))
        print(h,agg['ALL'],agg['BUY']);result[h]=agg
    z.jm.write_frozen(P/'extended-aggregate.json',dict(results=result,private=True,code=z.sha(Path(__file__)),snapshot=z.sha(snap)))
if __name__=='__main__':run()
