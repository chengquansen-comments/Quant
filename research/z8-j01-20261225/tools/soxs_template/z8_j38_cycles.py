"""J38-J43. Daily, completed weekly and completed monthly states on two separate market clocks."""
from .z8_j32_scan_r2 import *
from . import z8_j37_links as study37,z8_j34_run as study34,z8_j34_native_r2 as fixed34
from . import z2_v7_directional_ma as mv
from itertools import groupby
from datetime import date,timedelta
import calendar
cycle_dir=root.with_name('z8-j38-43_20261225')
phases=['水','木','火','土','金']
sectors=['crypto','v7']
freq=['D','W','M']
def label(z,n=5):
    z=np.array(z)
    prev=np.lib.stride_tricks.sliding_window_view(z,n)[:-1]
    a=z[n:];res=np.select([a<prev.min(1),a>prev.max(1),a>prev[:,-1],a>=prev.mean(1)],[4,2,1,3],default=0)
    return np.r_[np.full(n,-1),res].astype(int)
def clocks():
    ds=feeds29()
    days0='2020-10-05'
    ny=du.u.official.x.PH.F.schedule(days0,'2026-12-31')
    eft,_,hashes=locally(mv.inputs,RECENT=old24.recent)({d:v for d,v in ny.items()if d<=ds[-1]})
    td=sorted(ny);ed=[d for d in td if d<=ds[-1]]
    assert ed[-len(ds):]==ds
    close=np.array([[eft[s][d]for s in mv.ETFS]for d in ed])
    np.testing.assert_array_equal(close[-len(ds):],old24.feeds()[1])
    P=st.diagnostic.load();cs=sorted(t for t in P['BTCUSDT'] if days0<=t<=ds[-1])
    assert len(cs)==(date.fromisoformat(cs[-1])-date.fromisoformat(cs[0])).days+1
    cr=[0.]
    for a,b in zip(cs,cs[1:]):
        syms=st.diagnostic.syms[:3]if a<splitday else st.diagnostic.syms
        cr.append(cr[-1]+np.mean([np.log(P[s][b]/P[s][a])for s in syms]))
    obs=[q['cut'] for q in data(st.arc.out,'main_frames')][:len(ds)]
    assert obs==[d if ny[d][1]>=du.u.official.x.r.closes(d)else str(date.fromisoformat(d)-timedelta(days=1))for d in ds]
    ans={}
    for j,(days,prices,visible)in enumerate([(cs,np.array(cr),obs),(ed,np.log(close).mean(1),ds)]):
        for period in freq:
            inds=[]
            for i,d in enumerate(days):
                val=date.fromisoformat(d);nxt=date.fromisoformat(td[i+1])if j else val+timedelta(days=1)
                if period=='D' or period=='W' and val.isocalendar()[:2]!=nxt.isocalendar()[:2] or period=='M'and val.month!=nxt.month:inds.append(i)
            stamps=np.array(days)[inds];cl=prices[inds]
            loc=np.searchsorted(stamps,visible,side='right')-1
            assert min(loc)>=6 and np.all(stamps[loc]<=np.array(visible))
            ans[j,period]=stamps,cl,loc
    return ds,ans,hashes
def counts(mask):
    ix=np.flatnonzero(mask)
    return len(ix),int(sum(np.diff(np.r_[-2,ix])>1))
def runs(mask):
    return np.flatnonzero(np.diff(np.r_[0,mask*1,0])).reshape(-1,2).tolist()
def context(S):
    day,week,month=S.T
    def side(u):return np.where((u==1)|(u==2),1,np.where((u==4)|(u==0),-1,0))
    w,m=side(week),side(month)
    return np.select([(w==1)&(m==1),(w==-1)&(m==-1),w*m<0],['双强','双弱','背离'],default='含土')
def account(T,P,B):
    target=np.c_[abs(T[:,:4]).sum(1),abs(T[:,4:]).sum(1)]
    carried=np.c_[abs(P[:,:4]).sum(1),abs(P[:,4:]).sum(1)]
    state=np.select([target<=1.e-9,target<carried-1.e-9,B>1+1.e-9,target>carried+1.e-9],[0,4,2,1],default=3)
    return target,carried,state
def run():
    cycle_dir.mkdir(exist_ok=True)
    idx=inputs();ds,tapes,hashes=clocks()
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J38-J43-cycle',capital=size,controls=[j1],variants={f'Z8.J{j}@0.1.0':label0 for j,label0 in enumerate(['三周期','旺衰','转化','共振','账户错位','风险补偿'],38)},
        execution='BTC ETH SOL 等权对数收益，2025-09-05收盘后才纳入HYPE。沿用各共同日实际可见的UTC20信号。半导体为SOXX、SMH等权对数价格，按纽约实际收盘。周和月均用各自完整最后一根，向后保持，不读本周月之后价格。账户用当日可见J01参考与前收库存，无额外交易。',
        scoring='回看已冻结J01。检验日金在大级别强势时是否更易修复，大级别转弱而账户仍扩张是否减少风险补偿。主观察各条件连续出现首日后1、5、21期，样本尾不足不计，同组同跨度不重叠；披露负证据，不按125格选择参数。无独立前瞻。',
        parameters=dict(look=[4,5,6],main=5,order=phases,
            labels='各级别最近5根已收价格之前高/低。收盘严格刷新低=金，严格刷新高=火，余下较上根涨=木，未涨且在前5根对数均值及以上=土，余下=水。水只表示低位停滞。木火为强，金水为弱。账户空目标水、收缩金、剩余已增强火、新增木、余为土。决策持仓对照含市值漂移。'),
        data_visibility=dict(base=verified(root),previous=verified(study37.rel),signals=verified(st.arc.out),script=digest(Path(__file__)),etf={k.name:v for k,v in hashes.items()},crypto=digest(st.diagnostic.prices)))
    freeze(cycle_dir,p)
    phases0=[];changes=[];life=[];joint=[];scores=[];coverage=[];save0={}
    for (a,t),(times,cl,loc)in tapes.items():
        state=label(cl)
        for cut in [len(cl)//2,len(cl)-1]:np.testing.assert_array_equal(label(cl[:cut]),state[:cut])
        take=np.flatnonzero((times>=(ds[0]))&(times<=times[loc[-1]]))
        for i in take:
            phases0.append(dict(market=sectors[a],clock=t,date=times[i],state=phases[state[i]],change=np.expm1(cl[i]-cl[i-1])))
        for j,ss in enumerate(phases):
            js=take[state[take]==j]
            js=js[js<take[-1]]
            for k,tar in enumerate(phases):
                m=sum(state[js+1]==k)
                changes.append(dict(market=sectors[a],clock=t,origin=ss,destination=tar,denom=len(js),count=m,prob=m/len(js)if len(js)else None))
            for l,h in runs(state[take]==j):
                start=take[l];end=take[h-1]
                life.append(dict(market=sectors[a],clock=t,state=ss,start=times[start],end=times[end],bars=h-l,left=int(l==0),right=int(h==len(take)),move=np.expm1(cl[end]-cl[start-1])))
    for n in [4,5,6]:
        S=np.stack([np.stack([label(tapes[j,t][1],n)[tapes[j,t][2]]for t in freq],axis=1) for j in range(2)],axis=1)
        save0['states'+str(n)]=S
        assert np.min(S)>=0
        for j in range(2):
            combo=S[:-1,j];tag=context(combo)
            for ph,l,h in spans:
                for key in product(range(5),repeat=3):
                    ids=np.flatnonzero((combo[l:h]==key).all(1))+l
                    coverage.append(dict(look=n,market=sectors[j],phase=ph,day=phases[key[0]],week=phases[key[1]],month=phases[key[2]],days=len(ids),runs=int(sum(np.diff(np.r_[-2,ids])>1)),years=dict(Counter(ds[i][:4]for i in ids))))
    for c in cost:
        z=books(idx,size,c,j1);m=z['book'];s=sample(c,idx)
        w,carry,A=account(s['target'],s['previous'],m[:,[24,23]])
        save0[c+'_w']=w;save0[c+'_held']=carry;save0[c+'_state']=A
        for j,asset in enumerate(sectors):
            d=save0['states5'][:-1,j];g=context(d)
            for i,row in enumerate(d):
                joint.append(dict(cost=c,market=asset,signal=ds[i],next=ds[i+1],**{t:tapes[j,t][0][tapes[j,t][2][i]]for t in freq},day=phases[row[0]],week=phases[row[1]],month=phases[row[2]],context=g[i],account=phases[A[i,j]],held=carry[i,j],target=w[i,j],pressure=s['risk'][i],pnl=m[i,1+j],combined=m[i,0]))
            for n in [4,5,6]:
                d=save0['states'+str(n)][:-1,j];g=context(d)
                for group in ['双强','双弱','背离','含土','全部']:
                    status=(g==group)if group!='全部'else np.ones(len(g),bool)
                    for kind,flag in [('全状态',w[:,j]>1.e-9),('日金',d[:,0]==4),('日木火',np.isin(d[:,0],[1,2])),('扩张',np.isin(A[:,j],[1,2])),('收缩',A[:,j]==4)]:
                        hit=flag&status
                        for ph,l,h in spans:
                            eligible=hit[l:h]
                            start=np.flatnonzero(eligible&~np.r_[False,eligible[:-1]])+l
                            for horizon in [1,5,21]:
                                ids=[]
                                for i in start:
                                    if i+horizon<=h and (not ids or i>=ids[-1]+horizon):ids.append(i)
                                ret=np.array([m[i:i+horizon,j+1].sum()/size for i in ids])
                                pos=ret[ret>1.e-10];neg=-ret[ret< -1.e-10]
                                r=dict(cost=c,market=asset,phase=ph,look=n,context=group,kind=kind,horizon=horizon,days=sum(eligible),runs=len(start),samples=len(ids),positive=len(pos),negative=len(neg),flat=len(ret)-len(pos)-len(neg))
                                if len(ret):r.update(mean=ret.mean(),median=np.median(ret),worst=ret.min(),win=len(pos)/len(ret),payoff=pos.mean()/neg.mean()if len(pos) and len(neg)else None,ex_best=ret.sum()-max(0,max(ret)),mean_exposure=w[ids,j].mean())
                                scores.append(r)
    for name,values in [('states',phases0),('transitions',changes),('runs',life),('joint',joint),('scores',scores),('coverage',coverage)]:rowsave(cycle_dir,name+'.csv',values)
    store(cycle_dir/'states.npz',dates=ds,**save0)
    finish(cycle_dir,dict(days=len(ds),forward=0));print(verified(cycle_dir))
if __name__=='__main__':run()

