"""Join both cohorts on SV31-three. Never impute a failed or unmappable path."""
from verify33 import D,R,load,m,np,json,defaultdict,save
def paired(k):return k.replace('@','-J01@')
def audit():
    output=defaultdict(list)
    observed=set()
    for a,b in [('inside-r3','portfolio'),('follow','linked')]:
        source,target=R/a,R/b
        meta=load(source/'protocol.json');ref=meta['baseline']
        aux,data=m.reader(source);bb,port=m.reader(target)
        ds=bb['dates'].tolist();assert ds==aux['dates'][-1301:].tolist()
        missing={(x['cost'],x['key'],x['case']):x['missing']for x in load(target/'unsupported.json')}
        rejects={(x['cost'],x['key'],x['case']):x['day']for x in load(source/'rejected.json')}
        if a=='inside-r3':
            for k in aux:
                if k.startswith('train_'):
                    _,c,key=k.split('_',2)
                    if (c,key,'normal')in data:np.testing.assert_allclose(aux[k],data[c,key,'normal']['x'][-1301:-40,0],rtol=1.e-10)
                    assert ds[len(aux[k])-1]=='2026-10-14'
                    assert all(r['train_end']<r['start']and r['train_end']<='2026-10-14'for r in m.rows(source/'folds.csv'))
        for c in ('main','stress'):
            base=data[c,ref,'normal']['x'][-1301:,0];old=port[c,paired(ref),'normal']
            for key in meta['variants']:
                if (key,c)in observed:continue
                observed.add((key,c))
                item=(c,key,'normal');k=paired(key);z=data.get(item);q=port.get((c,k,'normal'))
                status='survival_failed'if item in rejects else 'not_mapped'if item in missing else 'measured'
                assert (status=='measured')==(q is not None)
                def pair(y,x,cal,cal0):
                    u=m.wealth(ds,y,x,cal);v=m.wealth(ds,x,x,cal0)
                    return u['relative'],u['dd']-v['dd'],u['tail']-v['tail'],None
                solo=[None]*4 if z is None else pair(z['x'][-1301:,0],base,z['x'][-1301:,0],base)
                full=[None]*4 if q is None else pair(q['nav'],old['nav'],q['cal'],old['cal'])
                passed=status=='measured'and all(v[0]>=-1.e-9 and v[1]<=1.e-9 for v in (solo,full))
                output['screen'].append(dict(cost=c,key=key,status=status,failed=rejects.get(item),missing=missing.get(item),inside=solo[0],inside_dd=solo[1],account=full[0],account_dd=full[1],tail_change=full[2],preserved=int(passed)))
                if q is not None:
                    def log(q):
                        t=q['legs'].sum(1)
                        return q['legs']*np.divide(np.log1p(t),t,where=t!=0,out=np.ones_like(t))[:,None]
                    diff=log(q)-log(old)
                    assert abs(np.expm1(diff.sum())-full[0])<1.e-8
                    for label,mask in [('all',np.ones(1300,bool)),('pre',np.array(ds[:-1])<'2025-09-05'),('post',np.array(ds[:-1])>='2025-09-05')]:
                        v=diff[mask].sum(0)
                        output['legs'].append(dict(cost=c,key=key,phase=label,n=sum(mask),relative=np.expm1(v.sum()),crypto=v[0],semi=v[1],third=v[2]))
            item=(c,'Z8.SV34-noShallow@0.1.0','normal')
            src=data[item]
            if a=='inside-r3':
                mother=data[c,'Z8.SV33-compact@0.1.0','normal']
                def records(x):
                    y=defaultdict(list)
                    for v in json.loads(x['orders'].item()):
                        if v[2]=='long':y[v[0]].append(v)
                    return y
                original=records(mother);new=records(src)
                for d in json.loads(src['goals'].item()):
                    def orders(ll):
                        return '|'.join(v[4]+' '+v[5]+' '+v[9]for v in ll)
                    i=ds.index(d)
                    output['changes'].append(dict(cost=c,signal=d,next_day=ds[i+1],old_order=orders(original[d]),new_order=orders(new[d]),changed=int(original[d]!=new[d])))
            else:
                for (cc,key,t),u in data.items():
                    if cc!=c or key!=item[1]:continue
                    x=u['x'][-1301:,0];v=data.get((c,ref,t),data[c,ref,'normal'])['x'][-1301:,0]
                    q=port.get((c,paired(key),t))
                    y=port.get((c,paired(ref),t),old)
                    output['episodes'].append(dict(cost=c,case=t,inside=x[-1]/x[0]/(v[-1]/v[0])-1,account=q['nav'][-1]/y['nav'][-1]-1 if q else None,
                         dd=max(1-q['cal']/np.maximum.accumulate(q['cal'])) if q else None))
                prior=m.reader(R/'portfolio')[1][c,paired(item[1]),'normal']
                for col in ('nav','cal','target','legs','book','held','fees','filled'):
                    np.testing.assert_allclose(prior[col],port[c,paired(item[1]),'normal'][col],atol=1.e-10,rtol=1.e-10)
    return output
if __name__=='__main__':save(audit(),True)
