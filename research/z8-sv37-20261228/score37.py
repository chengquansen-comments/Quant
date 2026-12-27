"""Target verification on normal paths only, preserving gaps. All units are fractions."""
import verify37 as check
from verify37 import D,R,load,m,np,json,defaultdict,save
def paired(k):return k.replace('@','-J01@')
pairs=[('inside','portfolio'),('follow','linked'),('confirm','combined')]
def audit():
    table=defaultdict(list)
    archived={}
    runs={}
    for a,b in pairs:
        source,target=R/a,R/b
        meta=load(source/'protocol.json');ref=meta['baseline']
        assert not load(source/'rejected.json')
        aux,data=m.reader(source);bb,port=m.reader(target)
        ds=bb['dates'].tolist();assert ds==aux['dates'][-1301:].tolist()
        assert all(row['train_end']<row['start'] for row in m.rows(source/'folds.csv'))
        missing={(x['cost'],x['key'],x['case']):x['missing'] for x in load(target/'unsupported.json')}
        if a=='inside':
            for i,q in enumerate(meta['parameters']['inventory'],1):
                table['inventory'].append(dict(id=i,signal=q,group='短模块' if i<=10 else '方向' if i<=21 else '外层'))
        for key in meta['parameters']['family']:
            cfg=meta['variants'][key]
            if key in archived:assert cfg==archived[key]
            else:
                archived[key]=cfg
                net=25-len(set(cfg['removed']))+len(cfg['added'])
                assert net==cfg['net']
                table['versions'].append(dict(stage=a,key=key,account=paired(key),retained=net,deleted=25-net,removed='|'.join(map(str,cfg['removed'])),added='|'.join(cfg['added']),
                    **{k:cfg[k] for k in ('mode','gear','up','down','gross','n','line')}))
            for c in ('main','stress'):
                base=data[c,ref,'normal'];old=port[c,paired(ref),'normal']
                item=(c,key,'normal');z=data[item];q=port.get((c,paired(key),'normal'))
                assert (item not in missing)==(q is not None)
                assert int(z['layout'])==3
                if (key,c) in runs:
                    orig=runs[key,c]
                    for track,fields in [(z,['x','flow','levels','exp']),(q,['nav','cal','book','legs','target','held','fees','filled'])]:
                        for field in fields:np.testing.assert_allclose(track[field],orig[field],rtol=1.e-11,atol=1.e-10)
                    continue
                runs[key,c]={**{f:z[f]for f in ['x','flow','levels','exp']},**({f:q[f]for f in ['nav','cal','book','legs','target','held','fees','filled']}if q else {})}
                net=cfg['net']
                for layer in ('semi','account'):
                    if layer=='semi':
                        y,x=(row['x'][-1301:,0] for row in (z,base));cal,cal0=y,x
                    else:
                        if q is None:continue
                        y,x=q['nav'],old['nav'];cal,cal0=q['cal'],old['cal']
                    u=m.wealth(ds,y,x,cal);v=m.wealth(ds,x,x,cal0)
                    drop=1-u['dd']/v['dd'];points=v['dd']-u['dd'];gain=u['relative']
                    cum=(u['multiple']-1)/(v['multiple']-1)-1
                    table['results'].append(dict(key=key,cost=c,layer=layer,retained=net,multiple=u['multiple'],rel=gain,rel_profit=cum,cagr=u['cagr'],
                       cagr_delta=u['cagr']-v['cagr'],rel_cagr=u['cagr']/v['cagr']-1,dd=u['dd'],drop=drop,points=points,
                       gain_ok=int(gain>=.2),dd_ok=int(drop>=.05),points_ok=int(points>=.05),strict=int(net<=12 and gain>=.20 and drop>=.05),
                       dd20=u['d20'],days20=u['days20'],recovery=u['underwater'],tail=u['tail'],capture=u['capture']))
                flags=z['levels'][-1301:-1,0];pred=base['levels'][-1301:-1,0]
                exposure=z['exp'][-1301:-1];base_ex=base['exp'][-1301:-1]
                assert np.allclose(np.abs(exposure).sum(1),z['x'][-1301:-1,2])
                table['activity'].append(dict(key=key,cost=c,missing=missing.get(item,0),cut=int(sum(flags<1)),boost=int(sum(flags>1)),
                    changed=int(sum(flags!=pred)),changed_position=int((abs(exposure-base_ex).max(axis=1)>1e-9).sum()),
                    path_dd_date=ds[np.argmax(1-z['x'][-1301:,0]/np.maximum.accumulate(z['x'][-1301:,0]))]))
                if q is not None:
                    def log(row):
                        t=row['legs'].sum(1)
                        return row['legs']*np.divide(np.log1p(t),t,where=t!=0,out=np.ones_like(t))[:,None]
                    diff=log(q)-log(old)
                    assert abs(np.expm1(diff.sum())-gain)<1.e-8
                    for label,mask in [('all',np.ones(1300,bool)),('pre',np.array(ds[:-1])<'2025-09-05'),('post',np.array(ds[:-1])>='2025-09-05')]:
                        v=diff[mask].sum(0)
                        table['legs'].append(dict(cost=c,key=key,phase=label,n=sum(mask),relative=np.expm1(v.sum()),crypto=v[0],semi=v[1],third=v[2]))
        del data,port
    for k,policy in archived.items():
        rows=[q for q in table['results'] if q['key']==k]
        inner=[q for q in rows if q['layer']=='semi'];outer=[q for q in rows if q['layer']=='account']
        net=policy['net']
        def info(q):
            if len(q)!=2:return [None]*4
            return [q[0]['rel'],q[1]['rel'],q[0]['dd'],q[1]['dd']]
        si,st,di,dt=info(inner);ai,at,pi,pt=info(outer)
        def score(rr):
            return min(min(q['rel']/.20,q['drop']/.05) for q in rr)
        table['screen'].append(dict(key=k,net=net,reduction=(25-net)/25,half=int(net<=12),
           semi_main=si,semi_stress=st,semi_dd_main=di,semi_dd_stress=dt,acct_main=ai,acct_stress=at,acct_dd_main=pi,acct_dd_stress=pt,
           semi_score=score(inner),both_score=score(rows) if outer else None,
           semi_pass=int(all(q['strict']for q in inner)),joint_pass=int(all(q['strict']for q in rows))if outer else None,
           preserve=int(all(q['rel']>=-1e-9 and q['drop']>=-1e-9 for q in rows))if outer else None))
    return table
if __name__=='__main__':save(audit(),True)
