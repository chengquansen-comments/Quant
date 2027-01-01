"""Audit pre-screening and execution constraints without double counting repeated stage callbacks."""
from .z8_mua_fit import *
diag=home/'11-flow'
pairs=[('211H',D),('211U',D),('212O',D),('212Q','211H'),('212Q','212O'),('213P','212Q'),('213A','213P'),('214L','213P'),('214S','213P')]
def run():
    if sealed(diag):return
    assert sealed(matched)
    freeze(diag,[matched,coverage,*stages],dict(scope='研究归因，按独立重放比较机制变化。正增强保留率按同日申请金额，提交前按发生限额的不同决策日计数，不能当作实际成交笔数。危机复盘及按同一日的账本归因不参与选型。',pairs=pairs))
    try:
        tab=defaultdict(list)
        for c in costs:
            for mode in ['raw','risk']:
                books={k:book(c,k,mode)for k in [B,D,*active]}
                for k in active:
                    x=books[k];f=x['allocationX'];u=x['reviewA'];t=x['preA']
                    assert f.shape==(1300,3,16)and u.shape==(1300,13)
                    assert np.max(abs(u[:,9]-np.where(u[:,8]>0,u[:,8]*u[:,4],u[:,8])))<1.e-10
                    assert np.all((f[:,:,0]>0)==(f[:,:,1]>0))
                    changed=(u[:,8]-u[:,9]>1.e-10)
                    blocked=(u[:,8]>1.e-10)&(u[:,9]<=1.e-10)
                    cutdays=np.zeros(1300,dtype=bool)
                    cutdays[t[(t[:,1]-t[:,2]>1.e-10)&(t[:,7]>1.e-8),0].astype(int)]=True
                    for i in range(1300):
                        tab['steps'].append(dict(key=k,cost=c,mode=mode,day=dates[cut+i],price=u[i,2],full=u[i,3],line=u[i,0],fraction=u[i,4],thirdOld=u[i,5],original=u[i,7],wish=u[i,8],allowed=u[i,9],restricted=int(changed[i]),blocked=int(blocked[i]),submission=int(cutdays[i]),semiBase=sum(abs(u[i,10:])),semiGoal=sum(abs(x['goal'][i,4:])),cryptoGoal=sum(x['goal'][i,:4]),actual=sum(x['core'][i,:4])))
                    for ph in ['actual','earlyClean','dual','post','late','native94']:
                        l,r=phases[ph];s0=slice(l-cut,r-cut)
                        pos=np.maximum(0.,u[s0,8]).sum()
                        allowed=np.maximum(0.,u[s0,9]).sum()
                        b=books[B];d0=books[D]
                        dateix=np.flatnonzero(changed[s0])
                        diff=(x['rows'][l:r,:3]-b['rows'][l:r,:3]).sum(0)*S
                        burden=lambda x:abs(x['goal'][s0,4:]).sum(1)
                        v=burden(x);base=burden(b);mom=burden(d0)
                        ref=lambda obj:obj['nav'][r]/obj['nav'][l]
                        tab['totals'].append(dict(key=k,cost=c,mode=mode,phase=ph,requests=sum(u[s0,8]>1.e-10),reduced=sum(changed[s0]),clusters=int(len(dateix)>0)+sum(np.diff(dateix)>21),blocked=sum(blocked[s0]),submit=sum(cutdays[s0]),both=sum(changed[s0]&cutdays[s0]),retained=allowed/pos if pos else '',relative=ref(x)/ref(b)-1.,vsParent=ref(x)/ref(d0)-1.,crypto=diff[0],semi=diff[1],third=diff[2],net=sum(diff),semiAvg=v.mean(),baseAvg=base.mean(),parentAvg=mom.mean(),semiLower=sum(v+1.e-9<base),semiHigher=sum(v-1.e-9>base),semiShortfall=np.maximum(0.,base-v).mean(),spent=x['rows'][l:r,7].mean()))
                for ph in ['actual','dual','post','late','native94']:
                    l,r=phases[ph]
                    term=lambda k:books[k]['nav'][r]/books[k]['nav'][l]
                    for k,m0 in pairs:
                        x=books[k];p=books[m0];v=a.metric(x,p,l,r);w=a.metric(p,p,l,r)
                        d0=(x['rows'][l:r,:3]-p['rows'][l:r,:3]).sum(0)*S
                        tab['contrast'].append(dict(key=k,ref=m0,mode=mode,cost=c,phase=ph,relative=term(k)/term(m0)-1.,dd=v['dd']-w['dd'],calmar=v['calmar']-w['calmar'],crypto=d0[0],semi=d0[1],third=d0[2]))
                    tab['interaction'].append(dict(phase=ph,cost=c,mode=mode,early=term('211H')/term(D)-1.,order=term('212O')/term(D)-1.,joint=term('212Q')/term(D)-1.,interaction=term('212Q')*term(D)/(term('211H')*term('212O'))-1.))
        for key,rows in tab.items():csvout(diag,key,rows)
        end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()
