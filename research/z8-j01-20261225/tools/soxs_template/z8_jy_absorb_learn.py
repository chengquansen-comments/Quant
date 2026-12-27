"""JY24. Assess whether absorption can be learned without reading future profit."""
from .z8_jy_absorb_stress import *
W=jy('learn')
def arms(x):
    a,b,c,v=x
    return np.stack([.5*((c-b)+(a-v)),.5*((v-b)+(a-c))],axis=-1)
def plan24(k,horizon):
    ds=clock23()['dates'].tolist()
    stocks={c:{s:load23(c,k,s)for s in modes23}for c in cost}
    # Label = full net portfolio effect, including execution and next-day inventory consequences.
    rates={c:arms([ret(stocks[c][s])for s in modes23[:4]]) for c in cost}
    route=['all']*1300;rows=[]
    for i in range(504,1300,126):
        h=min(i+126,1300);l=0 if horizon!='last'else i-1-252
        diff=np.min([r[l:i-1].sum(0)for r in rates.values()],0)
        q=('all'if diff[1]>0 else 'crypto')if diff[0]>0 else ('semi'if diff[1]>0 else 'cash')
        options=['all','stage','wait','buffer','phase','energy']
        score=lambda m:min(funds.core.stats(stocks[c][m],stocks[c]['all'],l,i-1)['calmar'] for c in cost)
        if horizon=='rank':q=max(options,key=score)
        route[i:h]=[q]*(h-i)
        rows.append(dict(key=k,rule=horizon,chosen=q,start=ds[i],end=ds[h],trainedFrom=ds[l],trainedTo=ds[i-1],crypto=diff[0],semi=diff[1]))
    return route,rows
def run():
    start23(W,'learn',dict(source=verified(G),extra='看到静态贡献后追加反证。第504期起每126期扩窗。用此前已完成且隔一日的四个完整账本累计净对数增量，两种加入顺序平分交互。每条核心双成本较低边际贡献大于零才允许使用原本份额，期内不择时。最近252期作为短记忆反证。另在即时、阶梯、等待、现金缓冲、分别判断、势能六个直接管理方案中按双成本较低Calmar滚动复选。每条路径重跑，切换时不断账，不挪用另一核心份额。另做全部主案同预留现金，分离交易与资金占用。',versions=['Z8.JY24-'+s+'@0.1.0'for s in ['expanding','last','rank']]))
    boot();idx=[];log=[]
    for k,r in product(parents,['expanding','last','rank']):
        route,rows=plan24(k,r);log+=rows
        for c in cost:
            x=replay23(c,k,'walk',route=route)
            np.testing.assert_allclose(x['nav'][:505],load23(c,k,'all')['nav'][:505],rtol=1.e-9)
            f=f'{c}-{k}-{r}.npz';store(W/f,**x);idx.append(dict(cost=c,key=k,rule=r,file=f))
            print(c,k,r,flush=True)
    for k,c,s in product(parents,cost,modes23):
        x=load23(c,k,s);v,t=cash(c,candidates[k],x)
        np.testing.assert_allclose(v[1:]/v[:-1]-1,money(x)[:,:2].sum(1)/size,atol=1.e-9)
        store(W/f'cash-{c}-{k}-{s}.npz',nav=v,raw=t)
        print('shadow',c,k,s,flush=True)
    rowsave(W,'paths.csv',idx);rowsave(W,'schedule.csv',log)
    finish(W,dict(orders=False,forward=0));print(verified(W))
if __name__=='__main__':run()
