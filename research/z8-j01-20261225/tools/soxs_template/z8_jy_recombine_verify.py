"""JY33 full native and additional challenges. Keep original V7 quantities at submission."""
from .z8_jy_recombine_safety import *
from . import z8_jy_recombine_native as local
F33=loc28('verified')
@lru_cache(None)
def guarded():
    src=inspect.getsource(sim28.__wrapped__)
    token='    g=dict(vars(guard if'
    line='            unconstrained=(planned-held)*eq/px'
    init='            original33=f\n            f=limit33(i,f,held,planned-keep,eq)\n'+line
    target='            flat=(planned==0.)'
    nextline='            request[4:]=np.trunc(((keep+original33*(planned-keep)-held)*eq/px)[4:]/lot[4:])*lot[4:]\n'+target
    patch='    change('+repr(line)+','+repr(init)+')\n    change('+repr(target)+','+repr(nextline)+')\n'
    src=src.replace(token,'    src=src.replace(token,'+repr(patch)+'+token)\n'+token)
    env=dict(globals());exec(compile(src,'<native protection>','exec'),env)
    return env['sim28']('age')
def native33(c,k):
    line={'JY33':.85,'JY33H':.90,'JY33L':.80,'check':1.e4}[k]
    old={};records=[]
    def remember(i,carry,report,common,total):
        v=guard.stack(carry[4:]/total,common[4:]*(1-report['reserve']))
        old[i]=v,max(report['prior'],report['goal'])
    def limit(i,f0,held,add,eq):
        u,t=old[i]
        def check(f):
            x=guard.cleared(held,add,f,eq);x[4:]=u
            return guard.stress(x,t)
        before=check(f0);f=f0
        if before>line+1.e-10 and np.any(abs(add[:4])>1.e-10)and f0>0:
            lo=0.;hi=f0
            if check(0.)<line:
                for _ in range(16):
                    mid=(lo+hi)/2
                    if check(mid)<=line:lo=mid
                    else:hi=mid
            f=lo
        assert 0<=f<=f0
        records.append([i,f0,f,before,check(f),(f0-f)*sum(abs(add[:4]))*eq])
        return f

    prep=inspect.getsource(local.path_native)
    prep=prep.replace('    code=inspect.getsource(nt0.native)',"""    js=js.replace("row=step.last=call.last","row=step.last=call.last;remember(i,carry,row,common,eq)")
    e.update(age_sim=d.locally(guarded(),limit33=limit),remember=remember)
    code=inspect.getsource(nt0.native)""")
    env=dict(vars(local),remember=remember,limit=limit,guarded=guarded)
    exec(compile(prep,'<native check>','exec'),env)
    return env['path_native'](c,'JY31D')
def run():
    start(F33,'native-guard',dict(parent=verified(A33),extra='JY33及其两邻域上原生94期。只把追加限制放在加密新增上，保留V7原获批数量。复核关闭限制时JY31D原生净值。主85与80另测去布油和第三仓半量，80、90加测单次延迟。实际获准时压力和最不利目标重叠分开。'))
    local.nt.prepare_native();boot();native=[];log=[];pressure=[]
    for c in cost:
        b=np.load(L28/f'{c}-J01.npz')['nav']
        for k in ['check',*tests33]:
            a,t,f=native33(c,k);v=a['nav'];y=a['calendar']
            if k=='check':
                np.testing.assert_allclose(v,np.load(L28/f'{c}-JY31D.npz')['nav'],rtol=1.e-9);continue
            store(F33/f'{c}-{k}-native.npz',nav=v,cal=y,raw=a['raw'])
            native.append(dict(cost=c,key=k,total=v[-1]/size-1,relative=v[-1]/b[-1]-1,dd=max(1-y/np.maximum.accumulate(y))))
            print(c,k,native[-1],flush=True)
    for c in cost:
        for k in tests33:
            for case in ['normal','single','half','stuck','half3','exOil']:
                base=comp28(c,'J01',case)
                path=D33/f'{c}-{case}-{k}.npz'
                if path.exists():x=dict(np.load(path))
                elif case=='single' or (case in ['half3','exOil'] and k!='JY33H'):
                    code=inspect.getsource(instrument)
                    if case=='exOil':code=code.replace("'JY31D',s)","'JY31D','normal',without=True)")
                    env=dict(globals());exec(compile(code,'<JY33 stress>','exec'),env)
                    x=env['instrument'](c,case,k)
                    if case=='exOil':assert 'BNO'not in x['assets']
                    store(F33/path.name,**x)
                else:continue
                v=x['limits'];above=v[:,4]>=1.
                for ph,l,h in spans:
                    z=funds.core.stats(x,base,l,h)
                    log.append(dict(key=k,cost=c,case=case,phase=ph,**z,cashDelta=(x['book'][l:h,0]-base['book'][l:h,0]).sum(),reserve=x['book'][l:h,4].mean()/size,old=x['inv'][l:h,4].mean()/size,turn=x['book'][l:h,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),gross=x['book'][l:h,8].mean()/size))
                for name,sh,drop,mm in guard.scenes:
                    for clock,val,b in zip(['close','overlap'],pressure28(x,sh,drop,mm),pressure28(base,sh,drop,mm)):
                        pressure.append(dict(cost=c,key=k,case=case,test=name,clock=clock,n100=sum(val>=1),peak=max(val),added=sum((val>=1)&(b<1)),removed=sum((val<1)&(b>=1)),authorized100=sum(above),authorizedPeak=v[:,4].max()))
                print(c,k,case,flush=True)
    for n,rows in [('native',native),('metrics',log),('stress',pressure)]:rowsave(F33,n+'.csv',rows)
    finish(F33,dict(orders=False,forward=0));print(verified(F33))
if __name__=='__main__':run()
