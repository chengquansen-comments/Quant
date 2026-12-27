"""JY33. Independent matched controls and extra sell stress for 80%."""
from .z8_jy_recombine_verify import *
U33=loc28('entry-controls')
def run():
    start(U33,'controls',dict(source=verified(F33),test='看到正常收盘上限后追加80%卖出半量与换仓阻塞，补全三档相同名义归因。按全窗实际平均名义降J01双核申请与V7收益，整账重算，容限0.10点，最多四次，只按误差调整。'))
    boot();tab=[];sc=[];events=[]
    for c in cost:
        for s in ['half','stuck']:
            x=instrument(c,s,'JY33L');b=comp28(c,'J01',s)
            store(U33/f'{c}-{s}-JY33L.npz',**x)
            for ph,l,h in spans:sc.append(dict(cost=c,key='JY33L',case=s,phase=ph,**funds.core.stats(x,b,l,h)))
            for typ,sh,drop,mm in guard.scenes:
                for clock,a,r in zip(['close','overlap'],pressure28(x,sh,drop,mm),pressure28(b,sh,drop,mm)):
                    events.append(dict(key='JY33L',case=s,cost=c,test=typ,clock=clock,n100=sum(a>=1),peak=max(a),added=sum((a>=1)&(r<1)),removed=sum((a<1)&(r>=1))))
        for k in tests33:
            x=dict(np.load(D33/f'{c}-normal-{k}.npz'));b=read28(c,'J01')
            mean=lambda y:y['book'][:,8].mean()/size
            target=mean(x);q=1.
            for i in range(4):
                q=min(1.,q*(1.-(mean(b)-target)/(b['book'][:,6:8].sum(1).mean()/size)))
                b=build(c,'J01',scale=float(q))
                if abs(mean(b)-target)<=.001:break
            store(U33/f'{c}-{k}-J01.npz',nav=b['nav'],cal=b['cal'],book=b['book'])
            for ph,l,h in spans:
                t=funds.core.stats(x,b,l,h);r=funds.core.stats(b,b,l,h)
                tab.append(dict(key=k,cost=c,phase=ph,scale=q,gap=mean(b)-target,ok=int(abs(mean(b)-target)<=.001),relative=t['relative'],ddChange=t['dd']-r['dd'],cmChange=t['calmar']-r['calmar']))
            print(c,k,mean(b)-target,flush=True)
    for k,y in [('metrics',sc),('stress',events),('equal',tab)]:rowsave(U33,k+'.csv',y)
    finish(U33,dict(orders=False,forward=0));print(verified(U33))
if __name__=='__main__':run()
