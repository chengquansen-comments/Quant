"""MS40. Attribute pressure to actual crypto inventory, V7 exposure and third-sleeve marked value."""
from .z8_msr_bridge import *
from .z8_jy_recombine_audit_r1 import guard
L=H/'07-limit'
def run():
    validate(G)
    lock(L,'40-pressure',[G,P,E],dict(method='事后分解所有压力日和距极端门槛5点内的日期。逐腿保持各自分档与方向，不给相关性抵扣。V7沿用原净名义口径，组合压力由加密模拟库存、半导体审批净名义及第三仓估值三项复合。原有损失上限和持仓不变，不产生订单。'),names|baseline)
    out=[];summary=[]
    for c in COST:
        for case in scenes[:-1]:
            for k in [*refs,*targets()]:
                if k in ('D','A'):x=book.original(c,'02'if k=='D'else'01',case)
                elif k in ('R','JLR96'):x=eng.anchored(c,k if k=='R'else'B',case)
                else:x=eng.load(P/f'late-{c}-{k}.npz' if case=='normal'else E/f'{case}-{c}-{k}.npz')
                core=x['core'];q=x['book'][:,5]/S
                allrisk=pressure28(x,1.3,.45,.15)[0]
                parts=[]
                for j0 in range(7):
                    v=np.zeros_like(core);v[:,j0]=core[:,j0]
                    parts.append(guard.pressures(v,np.zeros(len(v)),1.3,.45,.15))
                parts=np.array(parts).T
                third=guard.pressures(np.zeros_like(core),q,1.3,.45,.15)
                np.testing.assert_allclose(allrisk,parts.sum(1)+third,atol=1.e-10)
                ci=parts[:,:4].sum(1);vi=parts[:,4:].sum(1)
                danger=allrisk>=1.
                summary.append(dict(cost=c,case=case,key=k,warnings=sum(allrisk>=.95),hits=sum(danger),thirdAbsent=sum(danger&(q<1.e-10)),
                  bothCoresEnough=sum(danger&((ci+vi)>=1)),peak=max(allrisk),peakDecision=dates[CUT+int(allrisk.argmax())]))
                for i in np.flatnonzero((allrisk>=.95)|(np.arange(len(allrisk))==dates.index('2024-11-08')-CUT)):
                    out.append(dict(cost=c,key=k,case=case,day=dates[i+CUT],end=dates[i+CUT+1],grossC=sum(abs(core[i,:4])),grossV=sum(abs(core[i,4:])),markedT=q[i],
                        crypto=ci[i],semi=vi[i],third=third[i],total=allrisk[i],**dict(zip(['BTC','ETH','SOL','HYPE','V1','V2','V3'],parts[i]))))
    tab(L/'pressure.csv',out);tab(L/'summary.csv',summary)
    done(L,count=len(summary))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(L,e);raise
