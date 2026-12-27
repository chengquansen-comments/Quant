"""Portable comparison of all reduction trials against SV12 and original V7, re-anchored at the same close."""
from lens25 import *
pairs=[('inside-r2','portfolio'),('follow','linked'),('last','last-linked'),('check','check-linked')]
import csv,json,io
from collections import Counter
def ledger(fld,source,keys):
    aux,data=m.reader(root/fld)
    labels=m.read(root/source/'protocol.json')['variants']
    idx=0 if fld!=source else 0
    for (c,k,t),z in data.items():
        if k not in labels:continue
        name=labels[k]
        if t in ('normal','fixed','native') and (c,name,t)in keys:
            for item in ('nav','cal','legs','gross'):
                np.testing.assert_allclose(z[item],keys[c,name,t][item],rtol=1.e-10,atol=1.e-8)
        keys[c,name,t]=z
    return aux
def make():
    cfg=m.read(primary/'protocol.json');b=cfg['baseline'];v=cfg['controls'][1]
    groups=cfg['parameters']['events'];tab=defaultdict(list)
    inside={};account={};signed={};names={};counts={}
    for one,two in pairs:
        options=m.read(root/one/'protocol.json')['variants']
        a0,rr=m.reader(root/one)
        dates=a0['dates'].tolist();ds=dates[-1301:]
        for (c,k,t),row in rr.items():
            if k not in options and k not in (b,v) and not k.startswith(('Z8.SV09-earth@','Z8.SV10-metal@')):continue
            if t not in ('normal','lag','lag2','delay','partial','half','stale','SMH','SOXX'):continue
            if (c,k,t)in inside:
                for fld in ('x','execution','exposure'):np.testing.assert_allclose(inside[c,k,t][fld],row[fld],rtol=1e-10,atol=1e-9)
            inside[c,k,t]=row
            if t=='normal':
                if k in options:names[k]=options[k]
                if 'counts'in row:counts[c,k]=json.loads(str(row['counts']))
                if 'snapshot'in row:signed[c,k]=json.loads(str(row['snapshot']))
        del rr
        raw=ledger(two,two,account)
        assert raw['dates'].tolist()==ds
    names.update({k:{} for c,k,t in inside if t=='normal' and k not in names})
    for c in ('main','stress'):
        for a,k in [(v,'Z8.SV25-exactV7@0.1.0'),(b,'Z8.SV25-exact12@0.1.0')]:
            assert signed[c,a]==signed[c,k]and counts[c,k]['short']==counts[c,k]['long']==2
            for f in ('x','execution','exposure','outer'):np.testing.assert_array_equal(inside[c,a,'normal'][f],inside[c,k,'normal'][f])
            for t in ('normal','fixed','native'):
                for f in ('nav','cal','legs','gross','turn'):np.testing.assert_array_equal(account[c,a,t][f],account[c,k,t][f])
            tab['equality'].append(dict(cost=c,original=a,reduced=k,closes=2499,reference_hashes_identical=True,all_portfolio_modes_identical=True,**signed[c,k]))
    for k,r in names.items():
        if not r:continue
        vals=counts['main',k]
        num=(vals['short']+vals['long']) if vals else 6
        e,metal=r['earth'],r['metal']
        short=r['short']or 'both';long=r['long']or 'both'
        tab['structure'].append(dict(key=k,short=short,long=long,active=int(1 if r['short']else 2)+int(1 if r['long']else 2),
          replayed=num,plans=16 if k in (v,b) else 1,shadow=int(e=='shadow'),earth=e,metal=metal,repeat=int(r['repeat']and e!='off'),
          threshold=r['threshold']if e=='local'else (2.5 if e=='shadow'else None),step_scale=r['scale']if e!='off'else None,
          equal_groups=int('SV30-'in k),outer=r['outer'],changed_gear=vals.get('gear_changes',0)))
    for c in ('main','stress'):
        for k in sorted(names):
            if (c,k,'normal')not in account:continue
            for mode in ['independent','normal','fixed','native']:
                inner=mode=='independent'
                if not inner and (c,k,mode)not in account:continue
                def item(code):
                    if inner:
                        a=inside[c,code,'normal'];x=a['x'][-1301:,0]
                        return dict(nav=x,cal=x,gross=a['x'][-1301:-1,2,None],legs=(np.diff(x)/x[:-1])[:,None])
                    return account[c,code,mode]
                candidate=item(k)
                y=candidate['nav'];n=len(y)-1;d=ds[-n-1:]
                for ref in (b,v):
                    base=item(ref);x=base['nav']
                    stats0=m.wealth(d,x,x,base['cal']);stats=m.wealth(d,y,x,candidate['cal'])
                    delta=stats['dd']-stats0['dd']
                    target=np.minimum(base['gross'].mean(0),candidate['gross'].mean(0))
                    def match(z):
                        w=z['gross'].mean(0)
                        return np.log1p(z['legs']@np.divide(target,w,out=np.ones_like(w),where=w>0)).sum()
                    a=dict(cost=c,key=k,window=mode,reference=ref)
                    tab['preservation'].append(dict(**a,growth=stats['multiple'],terminal=y[-1]if not inner else stats['multiple'],cagr=stats['cagr'],base_cagr=stats0['cagr'],relative=stats['relative'],
                        dd=stats['dd'],base_dd=stats0['dd'],dd_delta=delta,calmar=stats['calmar'],matched=np.expm1(match(candidate)-match(base)),
                        tail=stats['tail'],tail_delta=stats['tail']-stats0['tail'],days15=stats['days15'],d15=stats['d15'],underwater=stats['underwater'],
                        strict=int(stats['relative']>=-1e-9 and delta<=1e-9),near=int(stats['relative']>=-.01-1e-9 and delta<=.0025+1e-9)))
                    if n!=1300:continue
                    if mode in ('normal','independent'):
                        tab['concentration'].append(dict(**a,**effects(y,x,groups,ds)))
                        for length in (126,252):
                            for side in ('head','tail'):
                                start=0 if side=='head'else (len(y)-1)%length
                                wins=joint=periods=0
                                for i in range(start,len(y)-length,length):
                                    sl=slice(i,i+length+1)
                                    g=m.wealth(ds[sl],y[sl],x[sl]);g0=m.wealth(ds[sl],x[sl],x[sl])
                                    ok=g['calmar']>g0['calmar']+1.e-10
                                    periods+=1;wins+=int(ok);joint+=int(ok and g['relative']>1e-10)
                                tab['windows'].append(dict(**a,width=length,side=side,wins=wins,n=periods,rate=wins/periods,joint=joint))
                    if ref!=b:continue
                    gain=np.diff(np.log(y/x))
                    for label,mask in [('pre',np.array(d[:-1])<'2025-09-05'),('post',np.array(d[:-1])>='2025-09-05')]+[(yr,np.array([s.startswith(yr)for s in d[:-1]]))for yr in sorted(set(s[:4]for s in d[:-1]))]:
                        tab['years'].append(dict(**a,period=label,n=sum(mask),relative=np.expm1(gain[mask].sum())))
                    if inner:
                        y0=inside[c,k,'normal']['x'][:-1300,0];x0=inside[c,b,'normal']['x'][:-1300,0]
                        past=m.wealth(dates[:-1300],y0,x0)
                        full=m.wealth(dates,inside[c,k,'normal']['x'][:,0],inside[c,b,'normal']['x'][:,0])
                        tab['prehistory'].append(dict(cost=c,key=k,start=dates[0],end=ds[0],growth=past['multiple'],relative=past['relative'],dd=past['dd'],long_relative=full['relative'],long_dd=full['dd']))
                    if mode=='normal':
                        j=int(np.argmax(1-y/np.maximum.accumulate(y)));i=int(np.argmax(y[:j]))
                        v1=pf.contributions(candidate)-pf.contributions(base)
                        part=pf.contributions(candidate)[i:j].sum(0)
                        tab['components'].append(dict(cost=c,key=k,delta_crypto=v1[:,0].sum(),delta_semi=v1[:,1].sum(),delta_third=v1[:,2].sum(),
                            peak=d[i],trough=d[j],close_dd=1-y[j]/y[i],crypto=part[0],semi=part[1],third=part[2]))
            for t in ('normal','lag','lag2','delay','partial','half','stale','SMH','SOXX','stuck','thin','overlap','cross5'):
                if (c,k,t)not in account or (c,b,t)not in account:continue
                z=account[c,k,t];q=account[c,b,t];solo=None
                if (c,k,t)in inside and (c,b,t)in inside:
                    v1=inside[c,k,t]['x'][-1301:,0];v0=inside[c,b,t]['x'][-1301:,0]
                    solo=(v1[-1]/v1[0])/(v0[-1]/v0[0])-1
                stat=m.wealth(ds,z['nav'],q['nav'],z['cal'])
                tab['stress'].append(dict(cost=c,key=k,case=t,vs12=stat['relative'],inside=solo,dd=stat['dd'],base_dd=max(1-q['cal']/np.maximum.accumulate(q['cal']))))
    for k in sorted(names):
        for ref in (b,v):
            q=[u for u in tab['preservation']if u['key']==k and u['reference']==ref and u['window']in ('normal','independent')]
            if not q:continue
            assert len(q)==4
            z={(u['window'],u['cost']):u for u in q}
            row=dict(key=k,reference=ref,strict=int(all(u['strict']for u in q)),near=int(all(u['near']for u in q)))
            for w in ('independent','normal'):
                for c in ('main','stress'):
                    u=z[w,c];pref=w+'_'+c+'_'
                    row.update({pref+q:u[q] for q in ('relative','dd_delta')})
            tab['screen'].append(row)
    return tab
def encode(items):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows([{a:format(v,'.10g') if isinstance(v,(float,np.floating)) else v for a,v in q.items()} for q in items])
    return buf.getvalue().encode('utf8')
def render(write=False):
    for key,arr in make().items():
        f=H/(key+'.csv')
        if write and not f.exists():
            with f.open('xb')as o:o.write(encode(arr))
        assert f.read_bytes()==encode(arr),key
        print(key,len(arr))
if __name__=='__main__':render(True)
