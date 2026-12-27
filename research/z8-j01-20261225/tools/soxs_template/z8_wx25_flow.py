"""WX25B. Cross-scale directed function tests with explicit non-overlapping future outcomes."""
from .z8_wx25_state import *
def specB():
    p=read_json(A25/'protocol.json')
    p.update(strategy_id='Z8.WX25B-flow',variants={'Z8.WX25B-'+words[a]+words[b]+f'-{L}-{H}@1.0.0':[a,b,s,L,H]for a,b,s in edges for L in cycles for H in cycles[:3]},
        data_visibility=dict(parent=verified(A25),script=digest(Path(__file__))))
    p['parameters'].update(controls='各仓当日等权。目标过去与预测等长的已实现功能、仓别、名义及四周期标准化动量和总波动作基准，加入一个来源标记。回归方向以逐折增量模型系数按测试日期数加权。五行二元值0与1的历史条件差只作描述。误差改善对每日三仓等权均值按分段固定63、126期块双侧符号翻转，末尾不足整块保留。每档成本分别做120项Holm。')
    return p
def features25(O,c,ids=[0,1,2]):
    n=len(O['dates']);N=len(ids)
    a=[np.tile(np.eye(N),(n,1,1)),O[c+'gross'][:,:,None]]
    for l in cycles:
        x=O['v'+str(l)][:,ids]
        a.extend([x[:,:,5:6],np.log(x[:,:,2:3].clip(min=1.e-9))])
    return np.concatenate(a,2)
def folds25(n,h,d):
    t=np.arange(n-h-d);t=t[(t>=252)&~((t<982)&(t+h+d>982))]
    for cut in range(504,n-h-d,126):
        tr=t[t+h+d<cut];te=t[(t>=cut)&(t<cut+126)]
        if len(te):
            assert tr[-1]+h+d<te[0]
            yield tr,te
def fit25(X,Y,tr,te):
    a=X[tr].reshape(-1,X.shape[2]);x=X[te].reshape(-1,X.shape[2]);y=Y[tr].reshape(len(a),-1)
    m=a.mean(0);s=a.std(0).clip(min=1.e-8);a=((a-m)/s).clip(-4,4);x=((x-m)/s).clip(-4,4)
    x-=a.mean(0);a-=a.mean(0)
    beta=np.linalg.solve(a.T@a+.2*len(a)*np.eye(a.shape[1]),a.T@(y-y.mean(0)))
    return (x@beta+y.mean(0)).clip(0,1).reshape(len(te),X.shape[1],-1),beta[-1]
@lru_cache(None)
def flips(n):
    assert n<=16
    return (2*((np.arange(2**n)[:,None]>>np.arange(n))&1)-1).astype(float)
def inference(i,v):
    out={}
    for width in [63,126]:
        k=np.where(i<982,(i-504)//width,100+(i-982)//width)
        block=np.array([v[k==u].sum()for u in np.unique(k)])
        m=len(block);p=np.mean(abs(flips(m)@block)>=abs(block.sum())-1.e-11)
        out['p'+str(width)]=p
        if width==63:
            order=np.unique(k)[np.argsort(-block,kind='stable')]
            out.update(blocks=m,wins=(block>0).sum(),drop3=mean(v[~np.isin(k,order[:3])]),top3=ratio(np.sort(block.clip(min=0))[-3:].sum(),block.clip(min=0).sum()))
    return out
def holm(rows):
    q=0
    for j,r in enumerate(sorted(rows,key=lambda v:v['p63'])):
        q=max(q,min(1.,r['p63']*(len(rows)-j)));r['adjusted']=q
def mask25(t,ph):return np.ones(len(t),bool)if ph=='all'else (t<982)==(ph=='pre')
def run():
    B25.mkdir(exist_ok=True);freeze(B25,specB());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));n=len(O['dates']);records=[];checks=[];sub=[];audit=[]
    for c in cost:
        X=features25(O,c);tests=[]
        for H in cycles[:3]:
            u=O[c+str(H)][:,:,:5];y=u[H+1:]
            splits=list(folds25(n,H,1));t=np.concatenate([b for a,b in splits])
            for tr,te in splits:audit.append(dict(cost=c,H=H,last=tr[-1],end=tr[-1]+H+1,first=te[0],final=te[-1]))
            for b in range(5):
                x0=np.concatenate([X,u[:,:,b:b+1]],2);Y=y[:,:,b:b+1]
                base=np.concatenate([fit25(x0,Y,r,s)[0]for r,s in splits])[:,:,0]
                obs=Y[t,:,0];err=(obs-base)**2
                for a,goal,sign in edges:
                    if goal!=b:continue
                    for L in cycles:
                        tag=dict(cost=c,edge=words[a]+words[b],L=L,H=H,expect=sign)
                        flag=O[c+str(L)][:,:,a:a+1];x=np.concatenate([x0,flag],2)
                        result=[fit25(x,Y,r,s)for r,s in splits]
                        estimate=np.concatenate([r[0]for r in result])[:,:,0]
                        beta=np.concatenate([np.full(len(r[0]),r[1][0])for r in result])
                        loss=(obs-estimate)**2;delta=err-loss
                        tests.append(dict(**tag,**inference(t,delta.mean(1))))
                        for ph in phases:
                            f=mask25(t,ph);i=t[f];on=flag[i,:,0]>0;v=obs[f];d0=delta[f]
                            ix=np.isin(i,disjoint(i,H))
                            records.append(dict(**tag,phase=ph,n=len(i),non=ix.sum(),on=on.sum(),off=(~on).sum(),yes=mean(v[on]),no=mean(v[~on]),base=err[f].mean(),new=loss[f].mean(),gain=d0.mean(),apart=d0[ix].mean(),slope=beta[f].mean(),rightFold=mean(beta[f]*sign>0)))
                            for j in range(3):
                                sub.append(dict(**tag,phase=ph,name=names[j],n=len(i),active=on[:,j].sum(),gain=d0[:,j].mean(),apart=d0[ix,j].mean(),yes=mean(v[on[:,j],j]),no=mean(v[~on[:,j],j])))
        holm(tests);checks+=tests;print(c,flush=True)
    gates=[]
    for a,b,s in edges:
        for L in cycles:
            for H in cycles[:3]:
                match=lambda r:r['edge']==words[a]+words[b]and r['L']==L and r['H']==H
                z=list(filter(match,records));v=list(filter(match,checks))
                gates.append(dict(edge=words[a]+words[b],L=L,H=H,sign=s,direction=int(all(r['slope']*s>0 for r in z)),gain=int(all(r['gain']>0 for r in z)),apart=int(all(r['apart']>0 for r in z)),drop=int(all(r['drop3']>0 for r in v)),holm=int(all(r['adjusted']<.05 and r['p126']<.05 for r in v))))
    for r in gates:r['passed']=int(all(r[k] for k in ['direction','gain','apart','drop','holm']))
    for key,z in [('summary',records),('inference',checks),('sleeve',sub),('folds',audit),('gates',gates)]:rowsave(B25,key+'.csv',z)
    finish(B25,dict(passed=sum(r['passed']for r in gates),forward=0));print(verified(B25))
if __name__=='__main__':run()
