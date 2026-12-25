"""Post-hoc challenge. Do not treat moving offsets or resamples as additional independent history."""
from .z8_jrob_run import *
from . import z8_jrob_run as firstset,z8_jrob_cap_run as secondset
out=root.with_name('z8-jrob07-14-offsets_20261225')
def shifts(ds,y,b,width):
    dates=np.array([date.fromisoformat(x).toordinal()for x in ds])
    def calmar(a):
        v=np.lib.stride_tricks.sliding_window_view(a,width+1)
        dd=(1-v/np.maximum.accumulate(v,axis=1)).max(1)
        assert dd.min()>0
        return ((v[:,-1]/v[:,0])**(365.25/(dates[width:]-dates[:-width]))-1)/dd
    win=calmar(y)>calmar(b)+1.e-10
    results=[]
    for i in range(width):
        x0=win[i::width]
        assert len(x0)>=4
        results.append(dict(offset=i,wins=sum(x0),count=len(x0),rate=x0.mean()))
    rates=[t['rate'] for t in results]
    return results,dict(all_windows=win.mean(),minimum=min(rates),median=np.median(rates),offset_pass=np.mean(np.array(rates)>=.6))
def run():
    out.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J07-14-offsets',variants=settings|secondset.settings,scoring='事后检验全部126与252个起点，每个起点内不重叠。各起点相互依赖。用相同的63与126个共同收益日循环块配对重抽5000次，检验两个成本同时年化、Calmar及两项同胜的比例，仅作敏感性。按原13段及保守合并相邻5与6段。',data_visibility=dict(code=digest(Path(__file__)),parents={s.root.name:verified(s.root) for s in [firstset,secondset]}))
    freeze(out,p)
    nav={};paths={};combined={}
    for mod in (firstset,secondset):
        with np.load(mod.root/'paths.npz')as a:
            ds=a['dates'].tolist()
            for i,r in enumerate(data(mod.root,'metrics')):
                if r['scenario']!='normal':continue
                k=r['key'];c=r['cost'];v=a['nav'][i]
                if (k,c)in nav:np.testing.assert_array_equal(v,nav[k,c])
                nav[k,c]=v
    keys=[j1,*primary,*secondset.primary]
    records=[];rates=[];blocks=[];pbo={}
    for ref in refs:
        for k in keys:
            if ref==k:continue
            for c in cost:
                y,b=nav[k,c],nav[ref,c]
                delta=np.log(y/b)
                vals=[float(delta[j]-delta[i])for i,j in groups()]
                q=vals[:4]+[sum(vals[4:6])]+vals[6:]
                merged=gate.concentration(dict(enumerate(q)))
                for width in (126,252):
                    rows_,t=shifts(ds,y,b,width)
                    common=dict(key=k,ref=ref,cost=c,width=width)
                    rates.append(dict(**common,**t,merged_top3=merged['top3']))
                    records.extend(dict(**common,**o)for o in rows_)
    for n in (6,8):
        for tag,ks in [('combined',family+secondset.family),('main',keys[1:])]:
            def matrix(c):
                x0=np.column_stack([nav[k,c]for k in ks])
                return np.diff(x0,axis=0)/x0[:-1]
            pbo[tag+str(n)]=gate.audit.pbo({c:matrix(c)for c in cost},n,ks)
    returns={q:np.diff(np.log(v))for q,v in nav.items()}
    n=len(ds)-1
    for step in [63,126]:
        rng=np.random.default_rng(20261225+step)
        aggregate={}
        for _ in range(50):
            ids=(rng.integers(0,n,(100,(n+step-1)//step,1))+np.arange(step))%n
            ids=ids.reshape(100,-1)[:,:n]
            batch={}
            for k,c in product([style,*keys],cost):
                v=np.exp(np.column_stack([np.zeros(100),np.cumsum(returns[k,c][ids],axis=1)]))
                dd=(1-v/np.maximum.accumulate(v,1)).max(1)
                growth=v[:,-1]**(365.25/(date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days)-1
                batch[k,c]=np.column_stack([growth,growth/dd])
            for ref,k in product(refs,keys):
                if ref==k:continue
                both=np.logical_and.reduce([batch[k,c]>batch[ref,c]for c in cost])
                v=aggregate.setdefault((ref,k),np.zeros(3))
                v+=np.r_[both.sum(0),both.all(1).sum()]
        for (ref,k),t in aggregate.items():blocks.append(dict(ref=ref,key=k,step=step,growth=t[0]/5000,calmar=t[1]/5000,both=t[2]/5000))
    rowsave(out,'summary.csv',rates);rowsave(out,'moving.csv',records);rowsave(out,'paired.csv',blocks)
    finish(out,du.u.r.clean(dict(pbo=pbo,draws=5000,forward=0)))
    print({k:q0['pbo']for k,q0 in pbo.items()});print(verified(out))
if __name__=='__main__':run()
