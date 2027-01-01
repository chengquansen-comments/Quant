"""Split confirmed growth and retained old inventory at the second authorized step."""
from .z8_muo_analysis import *
from .z8_muo_withdraw import out as removed
out=home/'15-execution'
def run():
    if sealed(out):return
    assert all(sealed(p)for p in [integrated,removed,metricsC])
    freeze(out,[integrated,removed,metricsC],dict(role='事后归因，不改选型。核对是否真的加仓、是否留住旧仓。各腿以上次标记折算。实际模拟收盘库存超过原申请加首档的部分，还要受获批目标和当期二档授权限制。先扣同向旧库存才计确认新增，其余为原有仓位覆盖。净持仓比较与逐段独立撤回相互核对。',restriction='不能把保留旧库存一律理解成因第二档少减，须另外配对首档对照的原方向、原库存、获批和实际持仓。'))
    try:
        events=episode_windows()
        leg=[];summary=[];groups=[]
        for c in costs:
            ctrl=raw(c,T);ablation=pick(table(removed,'checks'),cost=c,phase='actual',ref=T)
            for k in (M,F,H,K):
                x=raw(c,k);p=x['receipt'];s=x['inventoryTest'];f=x['stage']
                members=np.zeros((1300,5))
                for i in np.flatnonzero(f[:,9]>1.e-10):
                    assert i+1<1300
                    ep=next(j for j,(a0,b0)in enumerate(events,1)if a0<=i<b0)
                    native,first,approved,hold,added=p[i]
                    second=added-first;side=np.sign(second)
                    start=s[i,0]*s[i,1]/S;finish=s[i+1,0]*s[i,1]/S
                    base=np.maximum(0.,(native+first)*side)
                    actual=np.minimum(finish*side,approved*side)
                    overlap=np.minimum(abs(second),np.maximum(0.,actual-base))
                    increased=abs(rule.receipts(start,finish,native+first,second,approved))
                    kept=overlap-increased;left=abs(second)-overlap
                    assert min(kept)>-1.e-9 and min(left)>-1.e-9
                    old=ctrl['inventoryTest']
                    delta=side*(finish-old[i+1,0]*s[i,1]/S)
                    members[i]=np.array([abs(second).sum(),increased.sum(),kept.sum(),left.sum(),delta.sum()])*S
                    for j in np.flatnonzero(abs(second)>1.e-12):
                        leg.append(dict(key=k,cost=c,episode=ep,date=dates[cut+i],end=dates[cut+i+1],asset=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'][j],old=start[j]*S,oldRef=old[i,0,j]*s[i,1,j],proposal=(native[j]+first[j])*S,budget=second[j]*S,approved=approved[j]*S,approvedRef=ctrl['goal'][i,j]*S,closeAtSignal=finish[j]*S,closeRef=old[i+1,0,j]*s[i,1,j],extra=increased[j]*S,retained=kept[j]*S,unconfirmed=left[j]*S,relativeHeld=delta[j]*S))
                for ph in ('actual','dual','post','late'):
                    l,h=phases[ph];v=members[l-cut:h-cut]
                    summary.append(dict(key=k,cost=c,phase=ph,decisions=counts(v[:,0]),newDays=counts(v[:,1]),keptDays=counts(v[:,2]),**dict(zip(['budget','new','kept','unconfirmed','relativeHeld'],v.sum(0)))))
                if k!=F:continue
                for j,(i,r)in enumerate(events,1):
                    a0=members[i:r];t=pick(ablation,case='repair-'+str(j))
                    kind='新增'if a0[:,1].sum()>1.e-6 else '存量覆盖'if a0[:,2].sum()>1.e-6 else '未确认'if a0[:,0].sum()>1.e-6 else '无二档'
                    groups.append(dict(cost=c,episode=j,first=dates[cut+i],end=dates[cut+r],expand=int(signal()[0][r,0]==1),post=int(i>=982),style=kind,netWithout=t[0]['relative']if t else None,delta=t[0]['removedEffect']if t else None,cash=t[0]['cash']if t else None,**dict(zip(['budget','new','kept','unconfirmed','relativeHeld'],a0.sum(0)))))
        csvout(out,'legs',leg);csvout(out,'summary',summary);csvout(out,'episodes',groups)
        end(out,postHoc=True,records=len(leg))
    except Exception:fail(out);raise
if __name__=='__main__':run()
