"""JY19. Locked attribution and stability diagnostics. No decisions or private order inputs."""
from .z8_jy_pool_r1 import *
from .z8_wx35_decision import signprob,holm
A17=loc('audit')
archive=[P17,B17,F,T,Y,YD,L,R16,H16,study]
def protocol():
    p=read_json(B17/'protocol.json')
    p.update(strategy_id='Z8.JY19-attribution',strategy_version='0.1.0',data_visibility=dict(source={f.name:verified(f)for f in archive},script=digest(Path(__file__))))
    p['parameters'].update(test='已查看原生和同期净值后冻结归因。按上一次正式协议的固定候选与J01比较，计算同一情景的独立净值、相对净值、三个分仓的现金差。预留减少与旧仓、目标、实际成交分列，不把同日结果当因果。当前第三仓信号、双核阶段和过去63期推进方向均按J01时间戳分层。首尾非重叠94/126/252，去年度、原13阶段，已有62条PBO与DSR不另挑族。按阶段边界作配对21和63期循环块复抽4000次，平均两成本对数差，非布油条件下每轮保留被抽中的非布油日期，不视两成本为独立行情。包括共同期最差5%、稳定性、压力风险。等敞口线性诊断不替代已重放对照。')
    return p
def readshort(c,k,s):
    f=P17/f'{s}-{k}-{c}.npz'
    if not f.exists()and k=='J01':f=P17/f'native-{k}-{c}.npz'
    return dict(np.load(f))
def readlong(c,k,s):
    if s=='normal'or (k=='J01'and s=='noRefund'):return real(c,k)
    if s in fullsteps:return named(B17,f'{s}-{k}-{c}.npz')
    if k=='J01':return named(T,f'{s}-{c}-J01.npz')
    return named(Y if k=='JY16'else YD,f'{c}-{k}-{s}.npz')
def ret(x):return np.diff(np.log(x['nav']))
def val(v):return np.expm1(v.sum())
def net(x):
    return x['raw'] if 'raw'in x else money(x)
def tr(x):return x['t'] if 't'in x else x['trace']
def attr(x,b,idx):
    d0=ret(x)-ret(b);v=net(x)-net(b)
    t=tr(x);r=tr(b);delta=v[idx].sum(0)
    return dict(n=len(idx),relative=val(d0[idx]),log=d0[idx].sum(),gain=val(ret(x)[idx]),refgain=val(ret(b)[idx]),wins=sum(d0[idx]>1e-9),cash=delta.sum(),crypto=delta[0],semi=delta[1],third=delta[2],release=(r[idx,0]-t[idx,0]).mean()*size,used=(t[idx,4]-r[idx,4]).mean())
def dd(x):return max(1-x/np.maximum.accumulate(x))
def bootci(z,mask,n,rng,w):
    v=[]
    for _ in range(20):
        ix=(rng.integers(n,size=(200,(n+w-1)//w,1))+np.arange(w))%n
        ix=ix.reshape(200,-1)[:,:n]
        v.extend(np.where(mask[ix],z[ix],0).sum(1))
    return np.expm1(np.quantile(v,[.025,.975]))
def run():
    A17.mkdir(exist_ok=True);freeze(A17,protocol());print('sealed',flush=True)
    tabs={s:[]for s in 'bridge short fills daily long groups rolling windows years blocks boot pressure'.split()}
    m=np.load(study/'clock.npz');ds=m['dates'].tolist()
    phases=m['mix21'][:1300]
    p=m['price'][:2];f=p[:,63:]-p[:,:-63];energy=np.r_[np.full(63,-1),(f[0]>0)*2+(f[1]>0)][:1300]
    rng=np.random.default_rng(171819);collect={}
    for c in cost:
        base=real(c,'J01')
        labels=base['asset']
        for s in scenarios:
            g={k:readshort(c,k,s)for k in names17};b=g['J01']
            for k,x in g.items():
                common=dict(cost=c,key=k,case=s)
                z=attr(x,b,np.arange(94))
                tabs['short'].append(dict(**common,**z,dd=dd(x['cal']),refdd=dd(b['cal']),trigger=x['trigger'].sum(),cost3=x['t'][:,7].sum(),fund3=x['t'][:,9].sum(),slip3=x['t'][:,10].sum(),fee=-x['fees'][:,1].sum(),fund=-x['fees'][:,0].sum()))
                if s in ['native','single','delay','half','thin','cross5','stuck','empty','venueHalf','trulyNoBNO','trulyNoLLY']:
                    for j0,sub in enumerate(['crypto','V7']):
                        for side in [-1,0,1]:
                            a=x['orders'][:,j0].sum(0)
                            r=a.sum(0)if side<0 else a[side]
                            if r[0]<=0:continue
                            tabs['fills'].append(dict(**common,leg=sub,side=side,request=r[0],timely=r[1],filled=r[2],notional=r[3],unfilled=r[4],rate=r[1]/r[0],final=r[2]/r[0]))
                    q=x['t'][:,11:13].sum(0)
                    if q[0]>0:tabs['fills'].append(dict(**common,leg='third',side=-1,request=q[0],timely=q[1],filled=q[1],notional='',unfilled=q[0]-q[1],rate=q[1]/q[0],final=q[1]/q[0]))
                if k=='J01':continue
                dn=ret(x)-ret(b)
                if s in ['native','single','proxy','noRefund','trulyNoBNO']:
                    for i in range(94):
                        r=x['raw'][i]-b['raw'][i]
                        tabs['daily'].append(dict(**common,signal=ds[start0+i],day=ds[start0+i+1],asset=b['assets'][i],active=x['assets'][i],log=dn[i],release=(b['t'][i,0]-x['t'][i,0])*size,prior=(x['t'][i,1]-b['t'][i,1])*size,crypto=r[0],semi=r[1],third=r[2],btc=x['coin'][i,0]-b['coin'][i,0],eth=x['coin'][i,1]-b['coin'][i,1],sol=x['coin'][i,2]-b['coin'][i,2],hype=x['coin'][i,3]-b['coin'][i,3],trigger=x['trigger'][i].sum()))
                    r=(b['t'][:,0]-x['t'][:,0])*size
                    for name,mask in [('free',r>1e-5),('hold',r< -1e-5),('same',abs(r)<=1e-5),('BNO',labels[-94:]=='BNO'),('nonBNO',labels[-94:]!='BNO')]:
                        ids=np.flatnonzero(mask)
                        if len(ids):tabs['groups'].append(dict(**common,period='native',group=name,**attr(x,b,ids)))
        for k in names17[1:]:
            v=real(c,k);change=ret(v)-ret(base)
            def gap(s):return (ret(readshort(c,k,s))-ret(readshort(c,'J01',s))).sum()
            q=gap('proxy');a=gap('native');v7=gap('v7');third=gap('third')
            carry=change[-94:].sum();before=change[:-94].sum()
            values=[before,carry,q-carry,(v7-q+a-third)/2,(third-q+a-v7)/2]
            assert abs(sum(values[1:])-a)<1.e-9
            tabs['bridge'].append(dict(cost=c,key=k,full=val(change),early=np.expm1(before),continued=np.expm1(carry),proxy=np.expm1(q),native=np.expm1(a),resetLog=q-carry,semiLog=values[3],thirdLog=values[4],execLog=a-q))
        for s in ['normal','single','delay','half','stuck','thin','half3','block3']+fullsteps:
            b=readlong(c,'J01',s)
            for k in names17[1:]:
                x=readlong(c,k,s);delta=ret(x)-ret(b)
                common=dict(cost=c,key=k,case=s)
                for ph,l,h in spans+[('prior',0,1206),('last',1206,1300)]:
                    tag0=dict(**common,period=ph)
                    ix=np.arange(l,h);metrics=funds.core.stats(x,b,l,h)
                    diff=attr(x,b,ix);diff.pop('relative')
                    gross=x['book'][l:h,8].mean()/size
                    scale=gross*size/b['book'][l:h,8].mean()
                    mr=np.diff(b['nav'][l:h+1])/b['nav'][l:h]
                    tabs['long'].append(dict(**tag0,**diff,**metrics,gross=gross,matched=np.expm1(np.log(metrics['multiple'])-np.log1p(mr*scale).sum()),refdd=funds.core.stats(b,b,l,h)['dd'],newFirst=x['peak'][l:h,3].max()))
                    if s not in ['normal','single','trulyNoBNO','exOilLag','noRefund']:continue
                    if ph in ['all','pre','post','last']:collect.setdefault((k,s,ph),[]).append(delta[l:h])
                    idx=labels[l:h]=='BNO'
                    modes={'BNO':idx,'nonBNO':~idx}
                    modes.update({'cycle'+str(i):phases[l:h]==i for i in range(4)})
                    modes.update({'energy'+str(i):energy[l:h]==i for i in range(4)})
                    modes.update({'asset'+v:labels[l:h]==v for v in np.unique(labels)})
                    for label,mask in modes.items():
                        ids=ix[mask]
                        if len(ids):tabs['groups'].append(dict(**tag0,group=label,**attr(x,b,ids)))
                    if ph=='prior':continue
                    for n in [94,126,252]:
                        if h-l<n:continue
                        a=np.r_[0,delta[l:h].cumsum()];rolling=np.expm1(a[n:]-a[:-n])
                        for anchor in ['head','tail']:
                            off=0 if anchor=='head'else (h-l)%n
                            vals=rolling[off::n]
                            w=rb.windows(ds[l:h+1],x['nav'][l:h+1],b['nav'][l:h+1],n,anchor=='tail')
                            tabs['windows'].append(dict(**tag0,width=n,anchor=anchor,wins=sum(vals>0),count=len(vals),calmar=w['wins'],status=w['status'],worst=min(vals),median=np.median(vals)))
                        if n==94 and ph!='last':
                            tabs['rolling'].append(dict(**tag0,n=len(rolling),positive=sum(rolling>0),worst=min(rolling),q05=np.quantile(rolling,.05),median=np.median(rolling),last=rolling[-1],pctile=np.mean(rolling<=np.expm1(delta[-94:].sum())+1.e-12)))
                if s in ['normal','single','trulyNoBNO','exOilLag','noRefund']:
                    for yr in sorted(set(x[:4]for x in ds[1:])):
                        mask=np.array([x[:4]==yr for x in ds[1:]])
                        tabs['years'].append(dict(**common,year=yr,relative=val(delta[mask]),ex=val(delta[~mask])))
                    groups={str(l):delta[l:h].sum()for l,h in old.blocks};pos=sorted([max(x,0)for x in groups.values()],reverse=True)
                    tabs['blocks'].append(dict(**common,**rb.concentration(groups),ex1=np.expm1(delta.sum()-sum(pos[:1])),ex3=np.expm1(delta.sum()-sum(pos[:3]))))
        print(c,flush=True)
    for (k,s,ph),both in collect.items():
        z=np.mean(both,axis=0);assert len(both)==2
        l,h={'all':(0,1300),'pre':(0,982),'post':(982,1300),'last':(1206,1300)}[ph]
        for group in ['all','nonBNO']if s in ['normal','single']else ['all']:
            mask=np.ones(len(z),bool)if group=='all'else labels[l:h]!='BNO'
            for n in [21,63]:
                lo,hi=bootci(z,mask,len(z),rng,n)
                tabs['boot'].append(dict(key=k,case=s,period=ph,group=group,width=n,relative=val(z[mask]),low=lo,high=hi))
    for name,r in tabs.items():
        if r:rowsave(A17,name+'.csv',r)
    finish(A17,dict(forward=0,orders=False,qualified=[]));print(verified(A17))
if __name__=='__main__':run()
