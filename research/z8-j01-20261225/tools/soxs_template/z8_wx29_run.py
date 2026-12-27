"""WX29/30/31/32: portfolio replay only, never an order interface."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from . import z8_wx24_check as core,z8_wx24_run as orig,z8_wx27_divergence as src
from .z8_wx24_run import w,d,rb,j,blocks
import numpy as np,time
from pathlib import Path
from functools import lru_cache
def out29(k):return w.R/('z8-wx29-'+k+'_20261227')
run29=out29('replay');check29=out29('audit');last29=out29('review')
ds=core.ds
centers=['J','P3','P4','E','M','R']
keys=centers+['C','S','F3','F4','Elo','Ehi','Mlo','Mhi','Rlo','Rhi','fixedE','fixedM','fixedR']
ids=dict(J=j,P3='WX29-price3',P4='WX29-price4',E='WX29-equal',M='WX31-resonance',R='WX32-retest',C='WX29-crypto',S='WX29-semi',F3='WX29-pure3',F4='WX29-pure4')
for key in keys[10:]:ids[key]=ids[key[-1]if key.startswith('fixed')else key[0]]+'-'+('old'if key.startswith('fixed')else key[1:])
names={k:j if k=='J'else 'Z8.'+val+'@1.0.0'for k,val in ids.items()}
cases=['normal','delay','half','stuck','vhalf','vstale']
def spec():
    assert not w.registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX29-32-replay',strategy_version='1.0.0',baseline=j,variants=names,controls=[j,names['P3'],names['P4']],capital=75000,costs=d.du.u.COST,windows=[ds[0],ds[982],ds[-1]],
      data_visibility=dict(parents={a.name:w.verified(a)for a in [src.raw27,src.turn27,src.extra27,src.A25,orig.P,d.inp]},code={Path(x.__file__).name:w.digest(Path(x.__file__))for x in [src,orig,d,d.simulator30,d.prior44,core,rb]},script=w.digest(Path(__file__))),
      parameters=dict(keys=keys,center=centers,conditions=cases,events=blocks,question='高位放量后，成交推进是否比固定3或4日转弱更早发现损失？多尺度确认与二次守低能否减少重复退出与失去反弹？完整J01每日账户净增量优先。固定规则不训练不选阈值。',
       support='已有高位等额转负预警，加密入篮前后35/7日，半导体14/3日，后段只有4和2组连续起点。采用小步、确认追加，无一次清仓。高位背景沿用WX27，近63共同期涨、近5未跌、前5涨、五期前位于当时63期上半部。主量门要求5原生日均额超过前21且上个五日均额段为正。',
       signals='P3/P4在主量门内分别以近3/4原生日标准化价格收益转负作对照，F3/F4去掉量门。E在主量门内最近一份5日均成交额推进为负。C、S分别单独作用于加密、V7。M在同一主量门内检验1、5、21份日均额三种尺度，要求5份转负，且1份或21份至少一种也转负。每腿按已完成日线63日均额、边界按量线性分摊，分别按自身波动归一后等权。固定三币只换量价信号，不改变交易篮子。V7看SOXX、SMH。两个核心独立，第三仓不加新信号。',
       stages='t预警下调当期J01允许目标5个百分点。后续5个共同决策内，若再报或5期累计跌且等额5份仍负，每天再下调5点，上限20点。P和F确认用各自价格方向。每次首报或再报刷新五期记忆。超过五期或连续两个决策原生三日价格回正，每日恢复5点。再次示警优先于恢复。邻档统一乘0.5/1.5。两核心按当时授权目标缩放，原清仓始终有效，不主动将释放额度再分配。R在M基础引入WX30，仅已有保护且出现连续两个5共同期跌、两份等额推进均负且跌幅缩小时，冻结恢复5期。五期都不破当时五期最低收盘才正常回补，失守多等五期，最长十期，不重复续锁。更紧约束优先，不增加减幅。所有版本独立编号。只研究，未变更J01。',
       validation='固定主张E/M/R。全族19路径中固定旧篮子只作敏感性，按其余16路径双成本较低共同Calmar和z2-robustness@1.0.0检验。复用前轮13个冻结时段，逐段贡献、删除最大1/3正段连续重放，年度、首尾126/252、6/8块PBO、DSR及历史族敏感性。按第631期以后每126期扩窗隔一日选主组。等平均敞口比例归因、原库存约束、延迟和部分成交、原生缺口均列示。无前瞻且未通过均不晋级。'),
      execution='纽约共同收盘日线决定仓位。加密只见已结束UTC20，次日08时起原345分钟成交，V7按原日损益及缩放费代理，第三仓原开盘代理。原状态连续，复合收益指数；第68期起信号有效，SOXX/SMH量只到2026-11-30，缺量后不新减或续锁，按到期恢复。分钟不择时。延迟用统一引擎延后一决策。',
      scoring='主压终值不降且最大回撤改善、Calmar提高及原全部门槛。分列实际执行、日历最大回撤及次数、控制代价。无个人账户读取与委托。')
def tape():
    O,raw=src.datasets();z=np.load(src.raw27/'state.npz')
    x=np.full((len(ds),6,5),np.nan)
    for j,(p,_,q,_,end)in enumerate(list(raw.values())[:6]):
        i=np.flatnonzero(end>=63);t=end[i]
        idx=t[:,None]-np.arange(63)
        vol=q[idx];r=p[idx]-p[idx-1];sig=np.sqrt((r*r).mean(1))
        for k,a in enumerate([1,5,21]):
            use=np.clip((a*vol.mean(1)[:,None]-vol.cumsum(1)+vol)/vol,0,1)
            np.testing.assert_allclose((use*vol).sum(1),vol.mean(1)*a,rtol=1.e-8)
            x[i,j,k]=(use*r).sum(1)/(sig*np.sqrt(a))
        for k,a in enumerate([3,4]):x[i,j,3+k]=(p[t]-p[t-a])/(sig*np.sqrt(5))
    np.testing.assert_allclose(x[68:1293,:,1],z['legs'][68:1293,:6,0],atol=1.e-9,equal_nan=True)
    return O,z,x
def material(O,z,x,fix=False):
    coin=x[:,:3].mean(1)
    if not fix:coin[982:]=x[982:,:4].mean(1)
    a=np.stack([coin,x[:,4:].mean(1)],1)
    v=z['fixed'if fix else 'money'][:,:2];p=O['px'][:,[3 if fix else 0,1]]
    n=len(p);u=np.arange(68,n);hi=np.lib.stride_tricks.sliding_window_view(p,64,axis=0)[u-68]
    base=np.zeros_like(p,dtype=bool)
    base[u]=(p[u]>p[u-63])&(p[u]>=p[u-5])&(p[u-5]>p[u-10])&(p[u-5]>=(hi.max(2)+hi.min(2))/2)
    gate=base&(v[:,:,6]>0)&(v[:,:,1]>0)
    neg=np.zeros_like(base);neg[u]=p[u]<p[u-5]
    bottom=neg&np.roll(neg,5,axis=0)&(v[:,:,0]<0)&(v[:,:,2]>0)
    return a,v,p,base,gate,neg,bottom
def limits(args,k):
    a,v,p,base,gate,neg,bottom=args
    key=k[-1]if k.startswith('fixed')else k[:1]if k.endswith(('lo','hi'))else k
    bad=a[:,:,1]<0
    if key in ['P3','F3']:bad=a[:,:,3]<0
    if key in ['P4','F4']:bad=a[:,:,4]<0
    start=(base if key.startswith('F')else gate)&bad
    if key in ('R','M'):start&=(a[:,:,0]<0)|(a[:,:,2]<0)
    if key=='C':start[:,1]=False
    if key=='S':start[:,0]=False
    if key=='J':start[:]=False
    step=.05*(.5 if k.endswith('lo')else 1.5 if k.endswith('hi')else 1)
    out=np.zeros((*p.shape,3))
    for j in range(2):
        cut=0;last=-100;lock=-100;expiry=-100;ok=True
        for t in range(len(p)):
            if start[t,j]:last=t
            if cut and key=='R'and bottom[t,j]and t>=expiry:
                lock=t;expiry=t+10;floor=p[t-4:t+1,j].min();ok=True
            if lock<t<=lock+5:ok=ok and p[t,j]>=floor
            wait=t<lock+5 or (not ok and t<expiry)
            if start[t,j]or (cut and t-last<=5 and neg[t,j]and bad[t,j]):cut=min(4,cut+1)
            elif not wait and (t-last>5 or (t>0 and min(a[t,j,3],a[t-1,j,3])>0)):cut=max(0,cut-1)
            if not cut:expiry=lock=-100;ok=True
            out[t,j]=1-step*cut,start[t,j],wait
    return out
def prepare():
    O,z,x=tape();a=material(O,z,x);b=material(O,z,x,True);limits0={}
    for k in keys:
        args=b if k.startswith('fixed')else a;v=limits(args,k);limits0[k]=v
        for n in [504,982,1197]:
            np.testing.assert_array_equal(limits(tuple(t[:n]for t in args),k),v[:n])
    for r in w.data(src.turn27,'daily'):
        if r['market']=='third':continue
        i=int(r['i']);g=int(r['market']=='v7')
        for key,tag in [('E','equal'),('P3','three'),('P4','four')]:
            assert limits0[key][i,g,1]==float(r[tag])
    return limits0,a
@lru_cache(None)
def bank(c):
    x=d.arrays(c);ref={n:v[d.allkeys.index(j)]for n,v in x.items()}
    return {k:dict(ref,lim=np.repeat(a[:,0,0,None],4,axis=1),v7=a[:,1,0])for k,a in data29.items()}
def init():
    global data29
    d.boot(d.state())
    with np.load(run29/'signals.npz')as z:data29={k:z[k]for k in keys}
replay=d.locally(orig.replay,arrays=bank)
def run():
    run29.mkdir(exist_ok=True);w.freeze(run29,spec());print('frozen',flush=True)
    v,a=prepare()
    w.store(run29/'signals.npz',**v,vol=a[0],base=a[3],gate=a[4],neg=a[5],bottom=a[6],price=a[2])
    init()
    for case in cases:
        for c in w.cost:
            for key in (keys if case=='normal'else centers if case in orig.cases else ['E','M','R']):
                z=replay(c,key,case)
                if key=='J':
                    for name in ['nav','cal','book']:np.testing.assert_allclose(z[name],core.load(c,'J',case)[name],atol=1.e-9)
                w.store(run29/f'{c}-{case}-{key}.npz',**z)
            print(case,c,flush=True)
    w.finish(run29,dict(forward=0,orders=False));print(w.verified(run29))
if __name__=='__main__':run()
