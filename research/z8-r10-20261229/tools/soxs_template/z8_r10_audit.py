"""R10 accounting and descriptive evidence. All comparisons are historical."""
from .z8_r10_run_r1 import *
from . import z2_robustness as robust
from itertools import combinations
import io
A=HOME/'z8-r10-audit_20261229'
def table(path,rows):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    content=buf.getvalue().encode('utf-8-sig')
    if path.exists():assert path.read_bytes()==content
    else:atomic_write(path,content)
def draw(nav):
    dd=1-nav/np.maximum.accumulate(nav)
    cuts=np.flatnonzero(dd<1.e-12)
    depth=np.maximum.reduceat(dd,cuts)
    trough=int(np.argmax(dd));peak=int(np.argmax(nav[:trough+1]))
    recovery=np.flatnonzero(nav[trough+1:]>=nav[peak])
    return dict(dd=dd.max(),n10=int((depth>=.10).sum()),n15=int((depth>=.15).sum()),n20=int((depth>=.20).sum()),days20=int((dd>=.20).sum()),
                longest=int(max(np.diff(np.r_[cuts,len(nav)]))-1),peak=peak,low=trough,recovery=trough+1+int(recovery[0])if len(recovery)else None)
def calmar(x,yrs):
    nav=np.r_[1.,(1+x).cumprod()]
    return (nav[-1]**(1/yrs)-1)/max(1.e-12,max(1-nav/np.maximum.accumulate(nav)))
@lru_cache(None)
def loadpair(k,c):
    z=dict(np.load(RUN/f'{k}-{c}.npz'))
    if k=='B':path=old.SOURCE/f'{c}-JLR96.npz';p=old
    else:path=reg.SOURCE/f'normal-{c}-JLC60-R.npz';p=reg
    p.match(path,read(p.BUNDLE/f'{c}-proof.json')['paths'][0]['sha256'])
    off=dict(np.load(path))
    dates=np.load(F/'features.npz')['dates']
    assert dates[0]==END0==z['dates'][-1]
    d=np.r_[z['dates'][:-1],dates]
    cal=np.r_[z['cal'][:-1],z['nav'][-1]*off['cal']/off['cal'][0]]
    nav=np.r_[z['nav'][:-1],z['nav'][-1]*off['nav']/off['nav'][0]]
    j=(d.astype('datetime64[D]')-np.datetime64(d[0])).astype(int)
    np.testing.assert_allclose(nav,cal[j],rtol=1.e-10)
    a=z['rows'];b=off['book']
    data=np.r_[a[:,:9],np.c_[b[:,1]/SCALE,(b[:,2]-b[:,16])/SCALE,(b[:,3]+b[:,16])/SCALE,b[:,8]/SCALE,b[:,6]/SCALE,b[:,7]/SCALE,b[:,5]/SCALE,b[:,4]/SCALE,np.full(1300,np.nan)]]
    r=np.diff(nav)/nav[:-1]
    np.testing.assert_allclose(r,data[:,:3].sum(1),rtol=1.e-10,atol=1.e-10)
    gross=data[:,3];np.testing.assert_allclose(gross,data[:,4:7].sum(1),atol=1.e-10)
    turn=np.r_[a[:,10],b[:,10]]
    exp=np.r_[a[:,9],off['limits'][:,4]]
    return SimpleNamespace(d=d.tolist(),j=j,nav=nav,cal=cal,rows=data,turn=turn,gross=gross,stress=exp,r=r,
                           at=len(a),handover=z['bridge'],ready=str(z['ready']),w=a[:,13:17],eth=z['trace'][:,1])
def spans(x):
    i=x.d.index
    out=dict(all=(0,len(x.r)),semi=(i('2017-01-03'),len(x.r)),warm=(i(x.ready),len(x.r)),solo=(0,i('2020-12-31')),
             dual=(i('2020-12-31'),x.at),early=(0,x.at),original=(x.at,len(x.r)),
             noHYPE=(0,i('2025-09-05')),originalPre=(x.at,i('2025-09-05')),HYPE=(i('2025-09-05'),len(x.r)))
    first=0
    for year in range(2016,2027):
        end=max(i for i,t in enumerate(x.d)if t[:4]==str(year))
        out[str(year)]=(first,end);first=end
    return out
def metrics(k,c,q,x,y,l,h):
    ci=x.j[l];cj=x.j[h];annual=(cj-ci)/365.25
    common=x.nav[l:h+1]/x.nav[l];calendar=x.cal[ci:cj+1]/x.cal[ci]
    dd=draw(calendar)
    for f in ('peak','low','recovery'):
        dd[f]=(date.fromisoformat(x.d[l])+timedelta(days=dd[f])).isoformat()if dd[f]is not None else ''
    cmdd=draw(common)['dd']
    ret=x.r[l:h];yr=common[-1]**(1/annual)-1
    turnover=x.turn[l:h].sum()/annual
    r=y.r[l:h];s=x.rows[l:h];w=y.gross[l:h]
    rate=s[:,3].mean()/w.mean()
    rel=np.log1p(ret)-np.log1p(r)
    return dict(key=k,id=uid(k),cost=c,window=q,start=x.d[l],end=x.d[h],n=h-l,multiple=common[-1],cagr=yr,**dd,commonDD=cmdd,
        calmar=yr/cmdd if cmdd else None,commonSharpe=ret.mean()/ret.std(ddof=1)*np.sqrt(252),
        sortino=ret.mean()/max(1.e-12,np.sqrt(np.mean(np.minimum(ret,0.)**2)))*np.sqrt(252),
        worst=ret.min(),worstEnd=x.d[l+1+int(ret.argmin())],es95=-np.sort(ret)[:int(np.ceil(len(ret)*.05))].mean(),
        turn=turnover,gross=s[:,3].mean(),crypto=s[:,4].mean(),semi=s[:,5].mean(),third=s[:,6].mean(),reserve=s[:,7].mean(),
        cashCrypto=s[:,0].sum()*SCALE,cashSemi=s[:,1].sum()*SCALE,cashThird=s[:,2].sum()*SCALE,
        upCapture=ret[r>0].sum()/r[r>0].sum() if (r>0).any()else None,
        relB=np.expm1(sum(rel)),matchMultiplier=rate,relativeMatched=np.expm1(sum(np.log1p(ret)-np.log1p(r*rate))),
        matchedCalmar=calmar(r*rate,annual),thirdVsSameReserveCash=np.expm1(sum(np.log1p(ret)-np.log1p(s[:,:2].sum(1)))))
def family(m):
    raw=np.stack([np.stack([m[k,c].r for k in variants],1)for c in FEE])
    def scores(a):
        v=np.concatenate([np.ones((2,1,len(variants))),np.cumprod(1+a,axis=1)],axis=1)
        dd=np.max(1-v/np.maximum.accumulate(v,axis=1),axis=1)
        return np.min((v[:,-1]**(252/a.shape[1])-1)/dd,axis=0)
    result={}
    for n in (6,8):
        blocks=np.array_split(np.arange(raw.shape[1]),n)
        losses=ties=total=0
        for group in combinations(range(n),n//2):
            mask=np.zeros(raw.shape[1],bool);mask[np.concatenate([blocks[g]for g in group])]=True
            tr=scores(raw[:,mask]);te=scores(raw[:,~mask]);best=int(tr.argmax())
            eq=np.isclose(te,te[best],rtol=1.e-11,atol=1.e-12)
            rank=((te[~eq]<te[best]).sum()+.5*eq.sum())/len(te)
            losses+=int(rank<.50);total+=1;ties+=int(eq.sum()>1 or np.isclose(tr,tr.max()).sum()>1)
        result[str(n)]=dict(losses=losses,total=total,ties=ties,pbo=losses/total)
    result['dsr']={c:robust.dsr(raw[i],0,len(variants))for i,c in enumerate(FEE)}
    return result

def run():
    A.mkdir(exist_ok=True)
    p=read(RUN/'protocol.json');p.update(strategy_id='Z8.R10-audit',inputs=verify(RUN),script=digest(Path(__file__)))
    freeze(A,p)
    data={(k,c):loadpair(k,c)for k in variants for c in FEE}
    allstats=[];roll=[];fund=[];events=[];stage=[];early=[];rel={}
    for (k,c),x in data.items():
        y=data['B',c]
        for q,(l,h)in spans(x).items():
            a=metrics(k,c,q,x,y,l,h);allstats.append(a)
            if k=='R'and q=='original':
                src=reg.history()['summaries'][c+'-all']
                np.testing.assert_allclose([a['dd'],a['cagr'],a['calmar'],a['n20'],a['days20']],
                   [src[t]for t in ('max_drawdown','cagr','calmar','over20','days20')],rtol=1e-10)
        if k in ('R','B','Rfull','Rcash','Rhold'):
            for i,r in enumerate(x.r):
                fund.append(dict(key=k,cost=c,decision=x.d[i],settlement=x.d[i+1],stage='proxy'if i<x.at else 'frozen',
                   net=r,index=x.nav[i+1],crypto=x.rows[i,0],v7=x.rows[i,1],third=x.rows[i,2],gross=x.gross[i],reserve=x.rows[i,7],turn=x.turn[i]))
        if k=='R':
            for j in range(x.at):
                t=x.d[j]
                if t<'2021':assert np.all(x.w[j,[0,2,3]]==0)
                early.append(dict(cost=c,day=t,BTC=x.w[j,0],ETH=x.w[j,1],SOL=x.w[j,2],HYPE=x.w[j,3],
                      pressure=x.stress[j],budgetShare=x.rows[j,8],ETHprior=x.eth[j]))
            for q in ('all','solo','original'):
                l,h=spans(x)[q]
                for width in (126,252):
                    for rev in (False,True):
                        a=robust.windows(x.d[l:h+1],x.nav[l:h+1],y.nav[l:h+1],width,rev)
                        for row in a.pop('rows'):stage.append(dict(cost=c,window=q,width=width,tail=rev,**row))
                        roll.append(dict(cost=c,window=q,width=width,tail=rev,**a))
            annual={v['window']:float(np.log1p(v['relB']))for v in allstats if v['key']==k and v['cost']==c and v['window'].isdigit()}
            z=robust.concentration(annual)
            for year,val in annual.items():events.append(dict(cost=c,year=year,logGain=val,without=np.expm1(sum(annual.values())-val)))
            report={n:float(np.expm1(sum(annual.values())-sum(sorted(annual.values(),reverse=True)[:n]))) for n in (1,3)}
            q=x.stress[:x.at];i=int(q.argmax())
            rel[c]=dict(concentration=z,withdraw=report,bridge=x.handover.tolist(),earlyPressure=dict(max=float(q.max()),day=x.d[i],over=int((q>=1).sum())))
    for n,a in [('metrics',allstats),('ledger',fund),('checks',early),('annual',events),('windows',roll),('walk',stage)]:
        table(A/(n+'.csv'),a)
    h=family(data)
    h.update(diagnostics=rel,priorPBO=.6285714285714286,qualified=False,forward=0,history_only=True,
        note='此前已知历史。局部家族含压力情形且后半段重复，PBO与DSR不作验收。撤年和匹配名义为算术归因，无独立样本。')
    write_frozen(A/'audit.json',h)
    for c in FEE:store(A/f'{c}-curves.npz',**{k:data[k,c].cal for k in variants})
    finish(A,dict(jointDays=len(data['R','main'].r),qualified=False,forward=0,orders=False))
    print(verify(A))
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (A/'protocol.json').exists()and not (A/'results.json').exists():write_frozen(A/'failed_run.json',dict(error=str(e)[:300],protocol_sha256=digest(A/'protocol.json')))
        raise
