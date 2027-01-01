"""Post hoc case study on frozen stress outputs. Never used as a signal or as a sample for selection."""
from .z8_mum_fit import *
out=home/'17-switch'
def run():
    if sealed(out):return
    assert sealed(pressC)
    freeze(out,[pressC,metricsC],dict(scope='在换仓阻塞差异已知后，核对原倍率与等风险路径中两版共同退出所有成分币并申请BTC时的期末旧仓。另列2025年8月11至20日同窗。只作归因，不调参。',comparison=[ids['258R'],ids[G]],windows='逐共同期间，主压分别，正常和换仓阻塞并列。观察两期从8月13日收盘至8月15日收盘。'))
    try:
        detail=[];cases=[];summary=[]
        for mode in modes:
            for c in costs:
                for sc in ['normal','stuck']:
                    a,b=[load(fp(pressC,c,k,sc+'-'+mode))for k in ['258R',G]]
                    l,r=dates.index('2025-08-13'),dates.index('2025-08-15')
                    assert dates[l:r+1]==['2025-08-13','2025-08-14','2025-08-15']
                    for x in (a,b):
                        np.testing.assert_allclose(np.diff(x['nav'])/x['nav'][:-1],x['rows'][:,:3].sum(1),atol=1e-9)
                    def rotate(x):
                        g=x['goal']
                        return (g[:,0]>1.e-10)&(abs(g[:,1:4]).sum(1)<1.e-10)&np.r_[False,abs(g[:-1,1:4]).sum(1)>1.e-10]
                    common=rotate(a)&rotate(b)
                    delta=(a['rows'][:,0]-b['rows'][:,0])*S
                    for i in range(N-cut):
                        j0=cut+i
                        if not common[i] and not ('2025-08-11'<=dates[j0]<'2025-08-20'):continue
                        row=dict(mode=mode,cost=c,case=sc,first=dates[j0],end=dates[j0+1],switch=int(common[i]),cryptoDelta=delta[j0],combDelta=(a['rows'][j0,:3]-b['rows'][j0,:3]).sum()*S)
                        for k,x in [('258R',a),(G,b)]:
                            row[k+'_crypto']=x['rows'][j0,0]*S
                            for col,y in [('target',x['goal'][i,:4]),('heldEnd',x['core'][i,:4])]:
                                for n,z0 in zip(('BTC','ETH','SOL','HYPE'),y):row[k+'_'+col+n]=z0
                        if common[i]:cases.append(row)
                        if '2025-08-11'<=dates[j0]<'2025-08-20':detail.append(row)
                    old=lambda x:abs(x['core'][:,1:4]).sum(1)
                    diff=old(a)-old(b)
                    summary.append(dict(mode=mode,cost=c,case=sc,common=int(common.sum()),candidateMore=sum(common&(diff>1e-9)),candidateLess=sum(common&(diff<-1e-9)),first=dates[l],end=dates[r],cryptoDelta=delta[l:r].sum(),combinedDelta=(a['rows'][l:r,:3]-b['rows'][l:r,:3]).sum()*S,heldAug14A=old(a)[l-cut],heldAug14B=old(b)[l-cut]))
        csvout(out,'dates',detail);csvout(out,'rotations',cases);csvout(out,'comparison',summary)
        end(out,postHoc=True,cases=len(cases))
    except Exception:fail(out);raise
if __name__=='__main__':run()
