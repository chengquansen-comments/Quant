"""Read-only event, execution and cost diagnostics from the sealed paths."""
from evaluate import *
import csv,io
def extra_tables():
    result=defaultdict(list)
    cfg=m.read(combo/'protocol.json');names=cfg['parameters']['sequence'];base=names[1];j=names[0]
    keys=cfg['variants'];ev=cfg['parameters']['events']
    arr,port=m.reader(combo);ds=arr['dates'].tolist()
    _,inner=m.reader(focus)
    _,more=m.reader(extra)
    for i,q in more.items():
        if i in port:np.testing.assert_allclose(q['nav'],port[i]['nav'],rtol=1.e-10)
        else:port[i]=q
    for c in ['main','stress']:
        for k in names:
            if k==j:continue
            v=inner[c,keys[k],'normal']['x'][-1301:,0]
            for ref in [j,base]:
                if k==ref:continue
                v0=inner[c,keys[ref],'normal']['x'][-1301:,0]
                result['independent'].append(dict(cost=c,key=keys[k],baseline=keys[ref],**effects(v,v0,ev,ds)))
            for h in ['2023-07-18','2023-07-19','2023-07-20','2023-07-21']:
                i=ds.index(h);x=inner[c,keys[k],'normal']['x'][-1301:]
                result['gear'].append(dict(cost=c,key=keys[k],day=h,capital=x[i,8],gross_open=x[i,3],
                    gross_after=x[i,4],daily=v[i]/v[i-1]-1,net_j01=port[c,k,'normal']['legs'][i-1].sum()))
        for k in [base,names[4],names[8],names[9],names[10]]:
            v=port[c,k,'normal'];b=port[c,base,'normal'];orig=port[c,j,'normal']['nav']
            target=np.minimum(v['gross'].mean(0),b['gross'].mean(0))
            def matched(path):
                w=path['gross'].mean(0)
                now=path['legs']@np.divide(target,w,out=np.ones_like(w),where=w>0)
                return np.r_[1.,np.cumprod(1+now)]
            y0=matched(v);x0=matched(b)
            result['equal_gross'].append(dict(cost=c,key=k,relative=y0[-1]/x0[-1]-1,delta_calmar=m.wealth(ds,y0,x0)['calmar']-m.wealth(ds,x0,x0)['calmar'],
                            crypto=target[0],v7=target[1],third=target[2]))
            sign=np.log(v['nav']/b['nav'])
            for i,(l,h)in enumerate(ev):
                z=port.get((c,k,'omit'+str(i)))
                result['withdrawal'].append(dict(cost=c,key=k,event=i,start=ds[l],end=ds[h],log_delta=sign[h]-sign[l],
                   removed_relative=(z['nav'][-1]/b['nav'][-1]-1) if z else None))
            for t in ['normal','lagwood','lag','lag2','delay','half','partial','stale','SOXX','SMH','inherited','remove3','remove3_'+c,'orig3_'+c,'walk0','walk504']:
                trial=port.get((c,k,t))
                if not trial:continue
                val=trial['nav'][-1];paired=port.get((c,base,t),b)['nav'][-1]
                result['timing_grid'].append(dict(cost=c,key=k,case=t,vs_paired_sv12=val/paired-1,vs_own=val/v['nav'][-1]-1,
                    vs_normal_j01=val/orig[-1]-1 if t not in ('partial','half','stale')else None))
        for k in [names[9],names[10]]:
            v=port[c,k,'normal'];b=port[c,base,'normal']
            delta=pf.contributions(v)-pf.contributions(b)
            records=m.rows(focus/'restored.csv')
            good=sorted({ds.index(q['day'])-1 for q in records if q['cost']==c and q['case']=='normal'and float(q['filled']) and q['key']==keys[k]})
            for window in (1,5,21):
                last=-window
                for i in good:
                    if i-last<window or i+window>len(ds)-1:continue
                    last=i
                    z=delta[i:i+window].sum(0);prev=b['legs'][i:i+window,1].sum()
                    result['filled_windows'].append(dict(cost=c,key=k,first_fill=ds[i+1],start=ds[i],end=ds[i+window],window=window,
                       sv12_semiconductor=prev,v7_log=z[1],net_log=z.sum(),relative=np.expm1(z.sum())))
    return result
def encoded(items):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows([{a:format(v,'.11g') if isinstance(v,(float,np.floating)) else v for a,v in q.items()}for q in items])
    return buf.getvalue().encode('utf8')
def check():
    for name,rr in extra_tables().items():
        f=H/(name+'.csv')
        assert f.read_bytes()==encoded(rr),name
if __name__=='__main__':
    for name,rr in extra_tables().items():
        f=H/(name+'.csv')
        if f.exists():assert f.read_bytes()==encoded(rr)
        else:
            with f.open('xb')as file:file.write(encoded(rr))
        print(name,len(rr))
