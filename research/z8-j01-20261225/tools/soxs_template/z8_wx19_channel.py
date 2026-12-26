"""WX19 channel decomposition. Separate known budget permission, subsequent demand and returns."""
from .z8_wx19_sequence import *
channels=R/'z8-wx19-channel_20261226'
def run():
    channels.mkdir(exist_ok=True)
    p=read_json(review/'protocol.json')
    p.update(strategy_id='Z8.WX19-channel',data_visibility=dict(parent=verified(review),base=verified(rolesdir),logic=digest(Path(du.guard.__file__)),code=digest(Path(__file__))))
    p['parameters'].update(channel='事后机制分解。用t收盘目标申报前已有的净回收、第三仓可用空间和目标，比较释放→第三仓后5期净新增。先按原接收层，再加当期已有计划净增与空间是否超过旧库存。将后五期分首期与余四期。后两种对照包含可能的传导渠道，不作因果效应。两核心同火风险另按当时总名义及压力的各自过去126期一二三分位分层。')
    p['scoring']='若控制既有计划后效应消失，不能视作独立跨资产趋势；只记录条件联动，不启动或检验新仓位规则。'
    freeze(channels,p);result=[];blocks=[];risk0=[];actual=[];fractions=[]
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z);ds=z['ds'];n=len(ds)
        target=a['trace'];gate0=(target[:,3]-target[:,2])>1.e-9
        room=target[:,0]>target[:,2]+1.e-9
        pre=np.r_[gate0,False];space=np.r_[room,False]
        y=tuples(z['net'],5)[:,2];first=tuples(z['net'],1)[:,2];Y=np.c_[space,pre,first>1.e-5,(y-first)>1.e-5,y>1.e-5,tuples(z['power'],21)[:,2]]
        keys='space plan day1 rest day5 gain'.split()
        # No future sale or future price is used in how a date enters a group.
        for j in (0,1):
            for cause in ('fade','release'):
                src,cond=conditions(z,'D',j)[cause]
                group=masks(z,2,'D')
                for ph,l,h in spans:
                    ix=valid(z,'D',l,h)
                    for rule,clusters in [('initial',group),('capacity',group*2+space),('scheduled',group*4+space*2+pre)]:
                        t,yes,no=fair(ix,src,cond,clusters,Y)
                        meta=dict(cost=c,source=sleeves[j],cause=cause,phase=ph,condition=rule)
                        result.append(pack(meta,t,yes,no,keys))
                        if rule=='initial':
                            q=next(t for t in data(relay,'pairs')if t['cost']==c and t['phase']==ph and t['clock']=='D'and t['cause']==cause and t['source']==sleeves[j]and t['receiver']=='third')
                            np.testing.assert_allclose(yes[4]-no[4],float(q['increase_delta']),atol=1.e-12)
                        for w in [63,126]:blocks.append(dict(**meta,**ci(ix,src,cond,clusters,Y[:,4],w)))
        # Percentile ranks are calculated strictly against dates before the signal.
        total=z['gross'].sum(1)
        rank=lambda x:np.array([sum(x[i-126:i]<x[i]) for i in range(126,n)])
        strata=np.zeros(n,dtype=int);strata[126:]=3*np.minimum(2,rank(total)//42)+np.minimum(2,rank(z['pressure'])//42)
        future,book=future_values(z,a,b)
        for tf in ['D']:
            for case,index in [('fire',2),('metal',4)]:
                state0=(z[tf][:,:2,index]==1).sum(1)
                for ph,l,h in spans:
                    ix=valid(z,tf,max(l,126),h);x=state0==2;cond=state0>0
                    fields='dd down peak ultra netcash gain'.split()
                    target0=np.column_stack([book[t]for t in fields])
                    r,y0,b0=fair(ix,x,cond,strata,target0)
                    for w in [63,126]:
                        for k,name in enumerate(fields):
                            risk0.append(dict(cost=c,case=case,phase=ph,metric=name,yes=y0[k],no=b0[k],diff=y0[k]-b0[k],**r,**ci(ix,x,cond,strata,target0[:,k],w)))
        # Native open-to-mark outcomes. Compare the same release condition with the daily reference at identical dates.
        native0=data(panel,'native')
        for j,k in pairs:
            book0=[]
            for leg in (j,k):
                f=[r for r in native0 if r['cost']==c and r['sleeve']==sleeves[leg]]
                m=np.array([[float(q[n])for n in ('add','sell','filled_add','filled_sell')]for q in f])
                book0.append(m)
            order,rec=book0
            ok=(order[:,1]>order[:,0]+1.e-5)&(order[:,3]>order[:,2]+1.e-5)&(order[:,3]+1.e-5>=order[:,1])
            ix=np.arange(0,len(f)-5)
            out=np.array([(rec[i+1:i+6,2]-rec[i+1:i+6,3]).sum()>1.e-5 for i in ix])
            raw=np.array([list(ds).index(v['day'])for v in f])
            r=z['Dv'][raw,j];test=(r[:,2]<-1.e-5)&(r[:,6]>1.e-5)&(r[:,1]<1.e-5)
            net=tuples(z['net'],5)[:,k][raw[ix]]>1.e-5
            for typ,a0,b0 in [('native',ok[ix],out),('long',test[ix],net)]:
                actual.append(dict(cost=c,source=sleeves[j],receiver=sleeves[k],ledger=typ,n=len(ix),hits=sum(a0),base=sum(~a0),after=mean(b0[a0]),other=mean(b0[~a0]),match=sum(test[ix]==ok[ix])/len(ix)))
    for name,rows in [('channel',result),('blocks',blocks),('risk',risk0),('native',actual)]:rowsave(channels,name+'.csv',rows)
    finish(channels,dict(results=len(result),forward=0));print(verified(channels))
if __name__=='__main__':run()
