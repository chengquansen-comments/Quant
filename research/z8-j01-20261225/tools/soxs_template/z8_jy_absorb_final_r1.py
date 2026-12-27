"""Assemble corrected stress paths, demand ablations and family-wide audit."""
from .z8_jy_absorb_fix import *
FINAL=jy('verified-r1')
packs=[G,N,H,SX,W,U,B24,M,FIX]
modesFinal=modesAll+extra23
def loadcase(k,c,s,t):
    if s in extra23:return named(B24,f'{t}-{c}-{k}-{s}.npz')
    if t=='normal':return load23(c,k,s)
    if t in ['native','singleNative']:return named(N,f'{c}-{k}-{s}-'+('native'if t=='native'else'single')+'.npz')
    folder=H if t in ['single','trulyNoBNO']else FIX if k=='JY16D'and t in ['half3','block3']else SX
    return named(folder,f'{t}-{c}-{k}-{s}.npz')
def run():
    FINAL.mkdir(exist_ok=True);p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.JY23-27-final',strategy_version='0.1.1',data_visibility=dict(parent={f.name:verified(f)for f in packs},script=digest(Path(__file__))))
    p['variants'].update({k+'-'+s:'Z8.JY24B-'+k+'-'+s+'@0.1.0'for k,s in product(parents,extra23)})
    p['parameters'].update(update='最终按修订路径逐一重算，JY16D的第三仓半量与阻塞只读execution-r1。U中早期对应行和原execution对应路径作废。近邻及追加项按31条重算。用即期净收益与目标权重的独立反事实作审计，不倒推下单。')
    freeze(FINAL,p);print('sealed',flush=True)
    tables=[];small=[];checks=[];duo=[];ret0={};ds=clock23()['dates'].tolist()
    plans=list(product(parents,modesFinal));labels=[k+'-'+s for k,s in plans]+['J01']
    for c in cost:
        ret0[c]=[]
        for k in parents:
            for case in ['normal','single','trulyNoBNO','half','half3','stuck','block3','native','singleNative']:
                short=case in ['native','singleNative']
                if short:
                    which='single' if case=='singleNative'else 'native'
                    j0=readshort(c,'J01',which);a=readshort(c,k,which)
                else:j0=readlong(c,'J01',case);a=readlong(c,k,case)
                valid=modesFinal if case in ['normal','native']else modes23+extra23 if case in ['single','trulyNoBNO','singleNative']else ['all']+mainm[2:]
                for s in valid:
                    if s=='all'and case in ['half','stuck','half3','block3']:
                        r=load23(c,k,'all')['receipt'].copy();p0=(a['trace'][:,2]-a['trace'][:,0]).clip(min=0)
                        r[:,2]=p0;r[:,3:5]=p0[:,None]*r[:,:2];r[:,5]=0.
                        x=dict(a,receipt=r)
                        if k=='JY16D'and case in ['half3','block3']:np.testing.assert_allclose(r[:,2:6],loadcase(k,c,s,case)['receipt'][:,2:6],atol=1.e-9)
                    else:x=loadcase(k,c,s,case)
                    for ph,l,h in ([('native',0,94)]if short else slices if case=='normal'else spans):
                        meta=metrics23(x,j0,a,l,h,short)
                        if ph=='last':meta['disp']=None
                        t=dict(key=k,cost=c,case=case,period=ph,mode=s,**meta)
                        (small if short else tables).append(t)
                    if case!='normal':continue
                    v=x['nav'];ret0[c].append(np.diff(v)/v[:-1])
                    for ref,b in [('J01',j0),('all',a)]:
                        delta=ret(x)-ret(b)
                        g={str(l):delta[l:h].sum()for l,h in old.blocks}
                        z=rb.concentration(g);pos=sorted([max(0,value)for value in g.values()],reverse=True)
                        rates={}
                        for width,t in product([126,252],[False,True]):
                            r=rb.windows(ds,v,b['nav'],width,t)
                            rates[str(width)+('T'if t else 'H')]=r['wins']/r['count']
                        checks.append(dict(key=k,cost=c,mode=s,ref=ref,**rates,**z,ex1=np.expm1(sum(g.values())-sum(pos[:1])),ex3=np.expm1(sum(g.values())-sum(pos[:3]))))
            for s in modesFinal:
                a=load23(c,k,'all');b=get23(c,k,s)
                for t in ['pre','post','all']:
                    r=next(q for q in tables if q['key']==k and q['mode']==s and q['cost']==c and q['period']==t and q['case']=='normal')
                    first=next(q for q in tables if q['key']==k and q['mode']=='all' and q['cost']==c and q['period']==t and q['case']=='normal')
                    duo.append(dict(key=k,mode=s,cost=c,period=t,relative=r['parent'],ddDiff=r['dd']-first['dd'],cmDiff=r['calmar']-first['calmar'],captureDiff=r['capture']-first['capture'],turnDiff=r['annualTurn']-first['annualTurn']))
        nav=real(c,'J01')['nav'];ret0[c]=np.column_stack(ret0[c]+[np.diff(nav)/nav[:-1]])
    for r in checks:r.update(rb.dsr(ret0[r['cost']],plans.index((r['key'],r['mode'])),len(labels)))
    pbo=[];splits=[]
    for n in [6,8]:
        r=rb.audit.pbo(ret0,n,labels)
        pbo.append(dict(n=n,pbo=r['pbo'],count=len(r['splits'])))
        for q in r['splits']:splits.append(dict(n=n,**q))
    for n,t in [('results',tables),('native',small),('checks',checks),('relative',duo),('pbo',pbo),('splits',splits)]:rowsave(FINAL,n+'.csv',t)
    finish(FINAL,dict(paths=labels,qualified=[],forward=0,orders=False));print(verified(FINAL))
if __name__=='__main__':run()
