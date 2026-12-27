"""JY16: post hoc water-only priority. Retain fire under all pre-existing controls."""
from .z8_jy_integration_flow import *
from .z8_jy_integration_counter import schedule,near
from .z8_jy_integration_native_r2 import native,nt,L
Y=root('water')
candidates={'JY16':'JY15R','JY16D':'JY15'}
def source():
    return inspect.getsource(play).replace('if idx>=0 and credit+v>1.e-10:', 'if False:').replace("('all','C')","('all','C','core')").replace("('all','V')","('all','V','core')").replace('not rule or not on[i]',"not rule or (not on[i] and remove!='C')")
def run():
    stage(Y,'water',dict(parent=verified(D),baseAudit=verified(A),native=verified(L),extra='后验变体。JY16使用93，JY16D使用109，只对V7真实新增缺口解锁多余被动预留，保留原加密让位、原2.5点缓冲与原盈利增强。沿用已冻结的消融正常路径。先复核原生，再重放执行延迟、薄量及阻塞、相邻参数、原13段撤回、布油、滚动、同预留现金。原目标与风险不变。历史补验不作为前瞻。',variants={k:'Z8.'+k+'@0.1.0' for k in candidates}))
    nt.prepare_native();boot();env=dict(globals());exec(compile(source(),'<cash only>','exec'),env)
    ns=d.locally(native,inspect=SimpleNamespace(getsource=lambda f:source()if f is play else inspect.getsource(f)))
    idx=[];training=[];ds=d.du.dates
    for k,alias in candidates.items():
        for c in cost:
            p,tr,trigger=ns(c,alias)
            store(Y/f'{c}-{k}-native.npz',nav=p['nav'],cal=p['calendar'],trigger=trigger)
            print(c,k,'native',p['nav'][-1],flush=True)
    for k,alias in candidates.items():
        ref=grid[alias][0];orig={c:dict(np.load(D/f'{c}-{alias}-cash.npz'))for c in cost}
        def route(base):
            ret=[np.diff(np.log(orig[c]['nav']/readp(c,base)['nav']))for c in cost]
            return sorted(old.blocks,key=lambda q:-min(x[q[0]:q[1]].sum()for x in ret))
        r=route('J01');s0=route(ref)
        sw=[False]*1301
        for i in range(504,1300,126):
            h=min(1300,i+126)
            rank=lambda v:min(funds.core.stats(orig[c]if v==k else readp(c,ref),readp(c,ref),0,i-1)['calmar']for c in cost)
            pick=rank(k)>rank(ref);sw[i:h]=[pick]*(h-i)
            training.append(dict(key=k,start=ds[i],end=ds[h],trainEnd=ds[i-1],on=int(pick)))
        controls={'normal':{},'drop1':dict(off=r[:1]),'drop3':dict(off=r[:3]),'core3':dict(off=s0[:3],remove='core'),'walk':dict(switch=sw,remove='core'),
          'delay':dict(s='delay'),'single':dict(s='single'),'half':dict(s='half'),'half3':dict(s='half3'),'block3':dict(s='block3'),'thin':dict(s='thin'),'stuck':dict(s='stuck'),'lagV':dict(s='lagV'),'BNO':{},'catch3':dict(off=[(ds.index(t),ds.index(t)+1)for t in ['2026-03-30','2022-03-25','2024-02-27']],remove='C')}|near
        for label,opt in controls.items():
            if label.startswith('entry') and k=='JY16':continue
            for c in cost:
                if label=='BNO':opt=dict(off=[(i,i+1)for i,t in enumerate(readp(c,'J01')['asset'])if t=='BNO'],remove='T')
                if label=='normal':
                    x=orig[c];v,raw=cash(c,alias,x)
                    store(Y/f'{c}-{k}-reserve.npz',nav=v,raw=raw)
                else:x=env['play'](c,alias,**opt)
                if label=='walk':np.testing.assert_allclose(x['nav'][:505],readp(c,ref)['nav'][:505],rtol=1.e-9)
                name=f'{c}-{k}-{label}.npz';store(Y/name,**x)
                idx.append(dict(key=k,alias=alias,cost=c,case=label,file=name,mask=opt.get('off',[])if label!='BNO'else 'BNO'))
            print(k,label,flush=True)
    rowsave(Y,'index.csv',idx);rowsave(Y,'training.csv',training);finish(Y,dict(paths=len(idx),forward=0,orders=False));print(verified(Y))
if __name__=='__main__':run()
