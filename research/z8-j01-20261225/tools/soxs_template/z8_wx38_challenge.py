"""WX38C. Water plus growth, post-selection challenge. Never switch capital on event boundaries."""
from .z8_wx38_effects import *
from . import z8_wx38_switches as active
from .z8_wx24_run import blocks
import inspect
X=dest('wx38-challenge')
def configX():
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX38C-water',variants={'Z8.WX38C-'+k+'@1.0.0':k for k in ['W12','W38','WF12','WF38','WFE12','WFE38','removeW','slippage','paths']},
      data_visibility=dict(parent=verified(B),engine=digest(Path(active.__file__)),script=digest(Path(__file__))))
    p['parameters'].update(why='主结果已知后挑战WF。正常、延迟、半量、换仓阻塞、薄量、穿价5基点下比较J01、W、F、WF、FE、WFE，按相同日期与币种及任务类型配平卖出请求。新增先成情景仅为冻结权益的顺序压力，非真实强平概率。邻档为12%与38%，不按结果换参数。对WF相对F、W相对J、WFE相对FE只撤水模块，保持相同资金份额架构，从开账重跑同成本最强1、3段；WF再对J01作按组剔除的账面诊断，不伪造资本切换。')
    return p
def replayX(c,mask,s,levels):
    src=inspect.getsource(active.replay)
    src=src.replace('tick,25)if rotate','tick,levels[max(0,i-int(s=="delay"))])if rotate')
    src=src.replace('    return {k:book[k]',"""    sells,pressure,buys=quote.flowdetail(y)
    book.update(sales=sells,peak=pressure,buys=buys)
    return {k:book[k]""").replace("'flow','inv']","'flow','inv','sales','peak','buys']")
    env=dict(vars(active),levels=levels)
    exec(compile(src,'<WX38C price>','exec'),env)
    return env['replay'](c,mask,s)
def run():
    X.mkdir(exist_ok=True);freeze(X,configX());print('sealed',flush=True)
    d.boot(d.state());results=[];drops=[];day=[];order=[];scores=[];dates=d.du.dates
    for c in cost:
        for case in ['normal','delay','half','stuck','thin','cross5']:
            group={}
            for k in [0,1,4,5,20,21]:
                z=replayX(c,k,case,np.full(1301,25))
                if case=='normal'or k in [0,1,4]and case in cases:
                    for field in ['nav','cal']:np.testing.assert_allclose(z[field],read(c,k,case)[field],rtol=1.e-10)
                group[k]=z
                store(X/f'{c}-{case}-{k}.npz',nav=z['nav'],cal=z['cal'],peak=z['peak'],sales=z['sales'])
                for ph,l,h in spans:
                    m=funds.core.stats(z,group[0],l,h);p=z['peak'][l:h]
                    results.append(dict(cost=c,case=case,key=label(k),phase=ph,**m,peak=p[:,2].max(),newFirst=p[:,3].max(),warning=sum(p[:,2]>.85),short=sum(p[:,3]>1)))
            for k in [1,5,21]:
                x=group[k];y=group[k-1]
                for ph,l,h in spans:
                    s=x['sales'][l:h];r=y['sales'][l:h]
                    u=np.minimum(s[:,:,:,0],r[:,:,:,0])
                    rate=lambda t:np.sum(u*np.divide(t[:,:,:,1],t[:,:,:,0],out=np.zeros_like(u),where=t[:,:,:,0]>0))/u.sum()
                    order.append(dict(cost=c,case=case,phase=ph,key=label(k),vs=label(k-1),common=u.sum(),candidate=rate(s),reference=rate(r),delta=rate(s)-rate(r),relative=funds.core.stats(x,y,l,h)['relative']))
            print(c,case,flush=True)
        for k in [1,5,21]:
            x=read(c,k);y=read(c,k-1)
            for h0 in [12,38]:
                v=replayX(c,k,'normal',np.full(1301,h0))
                scores.append(dict(cost=c,key=label(k),step=h0,**funds.core.stats(v,y,0,1300),vsJ=funds.core.rel(v,read(c,0))))
                store(X/f'{c}-{k}-near{h0}.npz',nav=v['nav'],cal=v['cal'])
            gain=funds.core.groups(x,y);ordering=sorted(gain,key=gain.get,reverse=True)
            for n in [1,3]:
                levels=np.full(1301,25)
                for j in ordering[:n]:
                    l,h=blocks[int(j)];levels[l:h]=0
                v=replayX(c,k,'normal',levels)
                drops.append(dict(cost=c,key=label(k),vs=label(k-1),omit=n,segment=','.join(ordering[:n]),**funds.core.stats(v,y,0,1300),vsJ=funds.core.rel(v,read(c,0))))
                store(X/f'{c}-{k}-omit{n}.npz',nav=v['nav'],cal=v['cal'])
            g=funds.core.groups(x,read(c,0));a=np.array(list(g.values()))
            for n in range(4):
                day.append(dict(cost=c,key=label(k),omit=n,relative=np.expm1(np.sort(a)[:len(a)-n].sum())))
        print('done',c,flush=True)
    for tag,v in [('summary',results),('water',order),('withdraw',drops),('neighbors',scores),('exclude',day)]:rowsave(X,tag+'.csv',v)
    finish(X,dict(forward=0));print(verified(X))
if __name__=='__main__':run()
