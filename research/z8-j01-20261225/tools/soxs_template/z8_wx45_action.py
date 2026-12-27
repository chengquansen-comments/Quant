"""WX46A. Run the full family and delay, volume and inventory stresses."""
from .z8_wx45_capacity import *
centres=major+['v7','crypto']
def proto46():
    p=read_json(A45/'protocol.json')
    p.update(strategy_id='Z8.WX46A-action',data_visibility=dict(source=verified(A45),script=digest(Path(__file__))))
    p['parameters'].update(audit='前后逐段核回V7名义和三仓归因。新先成情景用原压力引擎及同币先加后退冲击上界两项分列，第三仓预留是保守假设。极端日10%、8%、5%与15%日历回撤均固定。earth为主，六近邻，单仓v7和crypto也做名义匹配。')
    return p
def metrics46(x,b,c,key,s):
    z=x['trace45'];a=x['book'];r=a[:,0]/size
    np.testing.assert_allclose(r,np.diff(x['nav'])/x['nav'][:-1],atol=1.e-9)
    np.testing.assert_allclose(a[:,1:4].sum(1),a[:,0],atol=1.e-7)
    np.testing.assert_allclose(a[:,7]/size,z[:,15]*(1-z[:,7]),atol=1.e-8)
    totals=[]
    for ph,l,h in spans:
        w=a[l:h];p=x['peak'][l:h];tr=z[l:h];q=r[l:h]
        risk=tr[:,8]+tr[:,9]+tr[:,13];actual=w[:,6]/size*.15+tr[:,9]+tr[:,13]
        m=funds.core.stats(x,b,l,h)
        totals.append(dict(cost=c,case=s,key=key,phase=ph,**m,gross=w[:,8].mean()/size,cr=w[:,6].mean()/size,v=w[:,7].mean()/size,reserve=w[:,4].mean()/size,turn=w[:,10].sum(),fees=w[:,14].sum(),fund=w[:,15].sum(),old=x['inv'][l:h,4].mean()/size,peak=p[:,2].max(),newFirst=p[:,3].max(),breach=sum(p[:,3]>1),
            loss5=sum(q<=-.05),loss8=sum(q<=-.08),loss10=sum(q<=-.10),loss15=sum(q<=-.15),tail20=np.sort(q)[:min(20,len(q))].mean(),cutC=sum(tr[:,6]>1.e-9),cutV=sum(tr[:,7]>1.e-9),
            p95=np.quantile(risk,.95),intended=risk.max(),inventory=actual.max(),over=sum(risk>.15+1.e-8),first=tr[:,23].max(),first15=sum(tr[:,23]>.15+1.e-9)))
    return totals
def run():
    B46.mkdir(exist_ok=True);freeze(B46,proto46());print('sealed',flush=True)
    d.boot(d.state());table=[];index=[]
    for s in ['normal','delay','half','stuck']:
        for c in cost:
            b=read(c,0,s)
            for k in (keys45 if s=='normal'else ['J','metal','earth','new','v7']):
                x=dict(np.load(A45/(c+'.npz')))if s=='normal'and k=='J'else replay45(c,k,s)
                if k=='J':
                    for f in ['book','nav','cal']:np.testing.assert_allclose(x[f],b[f],atol=1.e-8)
                table+=metrics46(x,b,c,k,s)
                name=f'{c}-{s}-{k}.npz';store(B46/name,**x)
                index.append(dict(key=k,cost=c,case=s,file=name,sha=digest(B46/name)))
                print(s,c,k,flush=True)
    rowsave(B46,'metrics.csv',table);rowsave(B46,'index.csv',index)
    finish(B46,dict(paths=len(index),forward=0,orders=False));print(verified(B46))
if __name__=='__main__':run()
