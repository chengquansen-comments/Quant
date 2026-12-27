"""Portable paired decomposition and observed threshold crossings."""
from lens import *
import csv,io,json
def make():
    out=defaultdict(list)
    order=m.rows(H/'orders.csv')+m.rows(H/'orders22.csv')
    by={}
    base=m.read(primary/'protocol.json')['baseline']
    keys=set()
    for q in order:
        by[q['cost'],q['key'],int(q['leg']),q['signal']]=q;keys.add(q['key'])
    for u in order:
        c=u['cost'];k=u['key']
        if k==base:continue
        b=by[c,base,int(u['leg']),u['signal']]
        if not (int(b['same'])and int(u['same'])and not int(b['pending'])and not int(u['pending'])):continue
        if float(b['order'])*float(b['qty'])>0 and not float(u['order']) and abs(float(u['ratio']))<float(u['tolerance']):
            out['crossings'].append(dict(cost=c,key=k,leg=u['leg'],signal=u['signal'],day=u['day'],baseline_gap=abs(float(b['ratio'])),
              gap=abs(float(u['ratio'])),tolerance=float(u['tolerance']),base_order=float(b['order']),order=float(u['order'])))
    for inside,folder in ((primary,combo),(guard,linked)):
        aux,raw=m.reader(inside);_,data=m.reader(folder)
        ds=aux['dates'][-1301:].tolist()
        cfg=m.read(folder/'protocol.json');events=cfg['parameters']['events']
        for k in sorted(keys-{base}):
            name=k.replace('@','-J01@')
            if ('main',k,'normal')not in raw or k not in m.read(inside/'protocol.json')['variants']:continue
            for c in ('main','stress'):
                one=raw[c,k,'normal'];b0=raw[c,base,'normal']
                ref=cfg['baseline']
                y=data[c,name,'normal'];b=data[c,ref,'normal']
                v=one['x'][-1301:,0];v0=b0['x'][-1301:,0]
                orders=json.loads(one['log'].item())
                actual={q['day']for q in orders if abs(q['fill'])>1.e-12}
                signal={q['day']for q in orders}
                change=np.diff(np.log(v/v0));p=np.diff(np.log(y['nav']/b['nav']))
                on=np.array([d in signal for d in ds[1:]],bool)
                fill=np.array([d in actual for d in ds[1:]],bool)
                idx=np.array([(d>='2023-01-03' and d<='2023-01-06')for d in ds[1:]])
                out['impact'].append(dict(cost=c,key=k,signals=len(signal),filled_days=len(actual),orders=len(orders),
                    hit=sum(bool(q['fill']) for q in orders),retries=sum(q['repeat']for q in orders),
                    signal_log=change[on].sum(),other_log=change[~on].sum(),fill_log=change[fill].sum(),jan_log=change[idx].sum(),
                    account_signal=p[on].sum(),account_other=p[~on].sum(),account_jan=p[idx].sum(),
                    fee_diff=(one['execution'][-1300:,4]-b0['execution'][-1300:,4]).sum(),
                    plan_diff=len(json.loads(one['switches'].item()))))
                out['source_concentration'].append(dict(cost=c,key=k,**effects(v,v0,events,ds)))
                for account,sign in [('V7',np.log(v/v0)),('J01',np.log(y['nav']/b['nav']))]:
                    for i,(l,h)in enumerate(events):
                        trial=(data if account=='J01'else raw).get((c,name if account=='J01'else k,'omit'+str(i)))
                        removed=None
                        if trial is not None:removed=(trial['nav'][-1]/b['nav'][-1] if account=='J01'else trial['x'][-1,0]/v0[-1])-1
                        out['withdrawal'].append(dict(cost=c,key=k,scope=account,event=i,start=ds[l],end=ds[h],
                           log_delta=sign[h]-sign[l],removed=removed))
                for t in ('normal','lag','lag2','delay','half','partial','stale','SOXX','SMH','remove3_'+c,'walk0','walk504'):
                    if (c,k,t)not in raw or (c,name,t)not in data:continue
                    inner=raw[c,k,t]['x'][-1,0]/raw.get((c,base,t),b0)['x'][-1,0]-1
                    portfolio=data[c,name,t]['nav'][-1]/data.get((c,ref,t),b)['nav'][-1]-1
                    out['timing'].append(dict(cost=c,key=k,case=t,inside=inner,account=portfolio))
                for q in orders:
                    line=by[c,k,int(q['leg']),q['signal']]
                    assert q['signal']<q['day'] and int(line['same']) and not int(line['pending'])
                    assert abs(float(line['order'])-q['request'])<1e-9
                    if q['role']=='wood':
                        assert q['age']>=0 and abs(q['request'])<=q['credit']*.25+1e-12
                    else:assert q['gain']>0 and q['trend']>0
                for i,day in enumerate(ds[:-1]):
                    if ds[i+1]in signal or abs(change[i])>1e-5 or idx[i]:
                        out['trace'].append(dict(cost=c,key=k,signal=day,day=ds[i+1],intervention=int(on[i]),
                          fill=int(fill[i]),v7_log=change[i],account_log=p[i],
                          end_gross=one['x'][-1301+i+1,2],base_gross=b0['x'][-1301+i+1,2]))
    return out
def encode(q):
    u=io.StringIO();w=csv.DictWriter(u,fieldnames=list(q[0]),lineterminator='\n')
    w.writeheader()
    w.writerows([{k:format(v,'.11g')if isinstance(v,(float,np.floating))else v for k,v in item.items()}for item in q])
    return u.getvalue().encode('utf-8')
def run(build=False):
    for name,items in make().items():
        t=H/(name+'.csv')
        if build and not t.exists():
            with t.open('xb')as f:f.write(encode(items))
        assert t.read_bytes()==encode(items),name
        print(name,len(items))
if __name__=='__main__':run(True)
