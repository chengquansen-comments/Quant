"""Outcomes by underlying, including the part held on the identical internal path."""
from .z8_msv_validate import *
def recorded(c,k,s):
    if k=='46b' and s not in ('normal','stuck'):return eng.load(old.W/f'{s}-{c}-46b.npz')
    return sub(c,k,s)
T=H/'14-cross-r1'
Z=H/'15-evidence'
def byAsset(x,c):
    # Realized attribution, never an input to the gate.
    f=components(c,'late')
    b=x['book'];base0=1.075*(S-b[:,4])*b[:,23]
    if 'approval'in x and x['approval'].shape[1]==45:
        f0=x['approval'][:,14:17];w=abs(x['approval'][:,21:24])
        u=1+((f0-1)*w).sum(1)/np.maximum(1.e-12,w.sum(1))
        f=f*np.c_[f0,u]
    gain=f*base0[:,None]
    np.testing.assert_allclose(gain.sum(1),b[:,2],rtol=1.e-9,atol=1.e-6)
    pnl=np.c_[b[:,1],gain,-b[:,16],b[:,3]+b[:,16]]
    np.testing.assert_allclose(pnl.sum(1),b[:,0],rtol=1.e-9,atol=1.e-6)
    return pnl
def direction(x,c):
    y=eng.load(B/f'{c}.npz')['late'];d=eng.load(B/f'{c}-late-map.npz')['route']
    b=x['book'];q=1.075*(S-b[:,4])*b[:,23]
    z0=y[:,2]+y[:,6];q0=y[:,0]+y[:,4];q1=y[:,1]+y[:,5]
    if 'approval'in x and x['approval'].shape[1]==45:
        beta=x['approval'][:,14:17]
        z0*=np.c_[beta,np.ones(len(q))][np.arange(len(q)),d]
        q0*=beta[:,0];q1*=beta[:,0]
    else:beta=np.ones((len(q),3))
    a0=q*q0;a1=q*q1;dire=q*z0
    cash=b[:,2]-a0-a1-dire
    return np.c_[a0,a1,dire,cash]
def assess(emit,extended=False):
    names0=['coin','soxs','soxl','spy','shared','fee','third']
    for case in (['normal','stuck','single'] if not extended else ['half','half3','exOil','native']):
        for c in COST:
            base0=sub(c,'D',case)
            keys=refs+(picks() if extended else centers)
            for k in keys:
                x=recorded(c,k,case)
                event=dict(key=k,cost=c,case=case)
                emit('performance',**event,**a.stressrow(x,base0,case))
                if case=='native':continue
                intervals=['fixed','equity','submission','decision','upper']
                for power in [1.1,1.3,1.5]:
                    user=sheet(x,power);prior=sheet(base0,power)
                    for tag,val in user.items():
                        outside=np.array([v[:7]!='2024-11' for v in dates[CUT:-1]])
                        emit('pressure',**event,stage=tag,stress=power,outside=sum(val[outside]>=1.),peakOut=max(val[outside]),
                              worst=dates[CUT+int(np.argmax(val))],**audit.conditioned(val,prior[tag]))
                        if tag=='upper':continue
                        for i in np.flatnonzero((val>=1.)|(prior[tag]>=1.)):
                            emit('warnings',**event,stage=tag,stress=power,day=dates[CUT+i],end=dates[CUT+i+1],ratio=val[i],previous=prior[tag][i])
                if k in ['R','JLR96']:continue
                p0=byAsset(x,c);p1=byAsset(base0,c);d=p0-p1
                books=direction(x,c)-direction(base0,c)
                for ph in ['original','dual','post']:
                    l,r=spans[ph];sl=slice(l-CUT,r-CUT);v=d[sl];dd=books[sl]
                    idx=int(np.argmin(v.sum(1)))+l
                    emit('cash',**event,phase=ph,**dict(zip(names0,v.sum(0))),short1=sum(dd[:,0]),short2=sum(dd[:,1]),direction=sum(dd[:,2]),other=sum(dd[:,3]),
                      semi=v[:,1:6].sum(),net=v.sum(),worst=dates[idx],loss=v[idx-l].sum(),otherLeg=v[idx-l,1:6].sum())
                if k not in centers:continue
                f=x['approval']
                assert abs(f[:,24:31]-x['goal']).max()<1.e-9
                oldv=f[:,31:38]
                v0=f[:,17:24];new=f[:,24:31]
                def contain(w):return np.where(oldv*w>0,np.minimum(abs(oldv),abs(w)),0.)
                clipped=(contain(v0)-contain(new)).clip(0)
                assert np.max(clipped.sum(1)-f[:,8])<1.e-8
                n=lambda q:sum(q>1.e-9)
                emit('permission',**event,heldOverflow=n(f[:,0]-f[:,3]),changed=n(abs(new-v0).sum(1)),activeC=n(f[:,6]),activeV=n(f[:,7]),
                     reduced=n(f[:,8]),oldCut=n(clipped.sum(1)),intentC=sum(f[:,6])*S,intentV=sum(f[:,7])*S,trim=sum(f[:,8])*S,
                     drift=n(f[:,2]-np.maximum(f[:,3],f[:,0])),peak=max(f[:,2]),gap=max(f[:,2]-np.maximum(f[:,3],f[:,0])),
                     soxsFee=sum(x['fee'][:,0]),soxlFee=sum(x['fee'][:,1]),spyFee=sum(x['fee'][:,2]))
                for i in np.flatnonzero((abs(new-v0).sum(1)>1.e-9)|(f[:,0]>=.9)|(abs(d.sum(1))>10)):
                    emit('moves',**event,day=dates[CUT+i],end=dates[CUT+i+1],prior=f[i,0],bound=f[i,3],used=f[i,2],debt=f[i,5],
                     deniedCrypto=f[i,6],deniedSemi=f[i,7],cutOld=clipped[i].sum(),Bsoxs=f[i,14],Bsoxl=f[i,15],Bspy=f[i,16],
                     **dict(zip(names0,d[i])),value=d[i].sum(),rawScalePnl=x['payout'][i,1])
def output(folder,tables):
    for name,x in tables.items():tab(folder/f'{name}.csv',x)
def assessTen():
    folders=list(map(folder,centers))
    for p in [Y,*folders]:valid(p)
    lock(T,'MS53-62-attribution',[B,C,Y,*folders],dict(failure=digest(H/'14-cross'/'failed_run.json'),repair='R、JLR96采用不同的V7内层，不用SV44-live拆这两个正式对照。保留直接组合与分仓损益、压力和回撤。',scope='对正常、阻塞与延迟路径按三本账和三个工具分别复核总损益。费用和跨日风险独立列出。SOXS指空反向工具，对半导体为正向风险。持续时段只在后一共同收盘计一次。'),labels)
    table={}
    assess(lambda t,**v:table.setdefault(t,[]).append(v))
    output(T,table)
    done(T,count=len(centers))
if __name__=='__main__':
    try:assessTen()
    except Exception as e:fail(T,e);raise
