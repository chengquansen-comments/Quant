"""A single signed timer per major alt. Keep the upstream daily facts outside this kernel."""
from .z8_jlc_source import *
from math import log1p
coins7=dict(exact='两类时钟互斥，去无效退潮、旧成交量记忆与绝对涨幅分支。',
    timer='只保留原5日上限，去分币价格提前解锁。',
    simple='5日上限，不需要价格及连续背离边沿记忆。',
    event='保留分币价格提前解锁，无背离边沿记忆。',
    now='弱势只管当日，背离计时不改。',
    single='弱势和背离均进入同一个两日低档，不设独立暂停。',
    common='背离回补统一采用原两档中间的4%，不选择历史最优。')
def shrink(data):
    return {day:{**{k:r[k]for k in ['state','spot','warning','recovered','logs','btc10']},
        'legs':[{k:v[k]for k in ['z','price','expand','div','weak','break']}for v in r['legs']]}for day,r in data.items()}

def compact(data,mode='exact',remove=()):
    # q>0 counts future suspended days. q=-1 means weakened on the preceding close.
    heat=[False]*2;clock=[0]*2;ref=[0.,0.];fired=[False]*2
    ranks=deque();last=False;stop=None;clears=0;out={}
    for i,(t,r)in enumerate(data.items()):
        name='exact'if any(a<=t<b for a,b in remove)else mode
        on=r['state']=='normal'
        base=[];pulse=[];low=[];gross0=[]
        for j,x in enumerate(r['legs']):
            heat[j]=on and ((x['z']>2 and x['expand'])or(heat[j]and x['z']>0))
            full=1.5 if heat[j]else .7
            gross0.append(full)
            left=max(0,clock[j])
            if name=='single' or not heat[j]:
                left=0;fired[j]=False
            else:
                if left and name not in ('timer','simple')and x['price']>ref[j]:
                    left=0
                elif not left and x['div']and (name in ('event','simple')or not fired[j]):
                    left=5
                    if name not in ('timer','simple'):
                        ref[j]=x['price']*(1.04 if name=='common'else (1.03 if not j else 1.05))
                if name not in ('event','simple'):fired[j]=x['div']
            warn=on and (x['weak']or x['break']or(name=='single'and heat[j]and x['div']))
            soft=on and not left and (warn or (clock[j]<0 and name!='now'))
            clock[j]=left-1 if left else -int(warn)
            base.append(0. if left else .25 if soft else full)
            pulse.append(left>0);low.append(soft)
        if not ((on and any(base))or r['spot']):
            stop=None;clears=0
        elif stop is not None:
            clears=clears+1 if r['recovered']else 0
            if i-stop>=20 or clears>=2:stop=None;clears=0
        elif r['warning']and not last:stop=i
        last=r['warning']
        if not on:
            out[t]=dict(block=stop is not None)
            continue
        mother=base.copy()
        if stop is not None:base=[0.,0.]
        gross=sum(base);btc=False;gate=edge=absolute=0.
        if gross>0:
            now,prior=r['logs']
            absolute=sum(w*x for w,x in zip(base,now))/gross-sum(w*x for w,x in zip(base,prior))/gross
            edge=absolute-r['btc10']
            gate,btc=jm.kr.route(ranks,t,edge,absolute,('noAbsolute',))
        out[t]=dict(block=stop is not None,attack=heat.copy(),retreat=False,pulse=pulse,relative=low,
                    volume=[False,False],gross0=gross0,mother=mother,parent=base,rotate=btc,
                    eligible=gross>0,edge=edge,gate=gate,absolute=absolute,
                    target=[gross*.85,0.,0.]if btc else [0.,*base])
    return out

def targets(c,sig):
    return jm.make(c,'directM',sig,jm.paths(sig)[1])[:,:4]

def run():
    seal7(C7,'crypto',{'JLC-C-'+k:v for k,v in coins7.items()},dict(plan='先逐字段核对原始正常档，再经原314/355、保护与资金路径核对四腿目标。只有6和3个背离暂停段，未用收益率挑早解锁阈值。保持原恢复时钟与分步风控，仅把既存门槛作消融。',fields='保留突破、背离、相对弱势与放量本身。无效的旧放量状态和退潮分支不计经济压缩。'),[S7,T2,prev6.auditdir])
    d0=jm.data0()[0];data=shrink(d0);orig=csource.make_signal(d0,'two');rows=[]
    for k in coins7:
        sig=compact(data,k)
        if k=='exact':
            for t in d0:assert sig[t]==orig[t],(t,sig[t],orig[t])
        for c in cost:
            w=targets(c,sig)
            ref=np.load(T2/f'{c}-two.npz')['w']
            if k=='exact':np.testing.assert_array_equal(w,ref)
            store(C7/f'{c}-{k}.npz',w=w)
            diff=np.max(abs(w[:-1]-ref[:-1]),axis=1)>1e-10
            rows.append(dict(key=k,cost=c,daily=len(d0),changed=sum(sig[t]!=orig[t]for t in d0),
                         pre=sum(diff[:982]),post=sum(diff[982:]),**count(diff)))
            print(rows[-1],flush=True)
    rowsave(C7,'index.csv',rows);finish(C7,dict(orders=False,forward=0));print(verified(C7))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(C7,e);raise

