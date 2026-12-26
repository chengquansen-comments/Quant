"""JF33: response to signed aggressive volume. Daily completed bars only."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from .z8_jd01_inputs_r2 import *
from . import z8_jd01_inputs_r2 as oldD,z8_jd01_run as dRun,z8_jd01_audit as dAudit,z8_jf29_forces_r2 as prices
from . import z8_jf32_audit as prev32,z8_jf32_cohorts as before32
scan=root.with_name('z8-jf33-flow_20261226')
inp=root.with_name('z8-jf34-plans_20261226')
runpath=root.with_name('z8-jf34-38_20261226')
checks=root.with_name('z8-jf38-audit_20261226')
nativepath=root.with_name('z8-jf38-native_20261226')
assessment=root.with_name('z8-jf38-summary_20261226')
def raw_inputs():
    v=data(prices.panel,'volume')
    z=dict(np.load(prices.panel/'features.npz'))
    tapes=[]
    for i,coin in enumerate(coins):
        x=[q for q in v if q['asset']==coin]
        col=lambda s:np.array([float(q[s])for q in x])
        t=np.array([q['day']for q in x]);px=col('log');loc=z['pos'+coin]
        for j in np.flatnonzero(loc>=0):assert t[loc[j]]==z['cut'][i,j]<=z['dates'][j]
        tapes.append((t,px,col('volume'),col('buy'),np.log(col('contract_close')),loc))
    return z['dates'].tolist(),tapes
def lag0(x,n):return np.r_[np.full(n,np.nan),x[:-n]]
def roll(x,n):return np.r_[np.full(n-1,np.nan),np.lib.stride_tricks.sliding_window_view(x,n).sum(1)]
def calc(tape,g,contract=False):
    days,log,v,buy,trade,loc=tape
    p=trade if contract else log
    imbalance=2*buy-v
    signed=roll(imbalance,g)
    move=p-lag0(p,g)
    def norm(x):return np.maximum(np.sqrt(lag0(roll(x*x,42)/42,g)),1.e-12)
    q=signed/norm(signed);z=move/norm(move)
    flow=signed/roll(v,g)
    trend=lag0(p,g)-lag0(p,g+21)
    old=lag0(q,g)
    def relative(y):return roll(y,g)/g/(lag0(roll(y,42),g)/42)
    vals=dict(buy=relative(buy),sell=relative(v-buy),q=q,z=z,flow=flow,prior=trend,old=old,rv=roll(v,g)/g/(lag0(roll(v,42),g)/42),momentum=p-lag0(p,21),last=p-lag0(p,1))
    out={}
    for k,x in vals.items():
        y=x[np.maximum(0,loc)].copy();y[loc<0]=np.nan
        out[k]=y
    return out
def indicators(d,level=1.,rate=.5):
    q,z,m=d['q'],d['z'],d['prior']
    return dict(top=(q>=level)&(z<=rate*q)&(m>0),bottom=(q<=-level)&(z>=rate*q)&(m<0),
        stalled_buy=(q>=level)&(z<=0)&(m>0),stalled_sell=(q<=-level)&(z>=0)&(m<0),
        advance=(q>=level)&(z>rate*q)&(m>0),decline=(q<=-level)&(z<rate*q)&(m<0),
        flip_up=(q>0)&(d['old']<0),flip_down=(q<0)&(d['old']>0),
        price_top=(m>0)&(z<=rate),price_bottom=(m<0)&(z>=-rate))

primary=[];specs={};neighbors={};controls=[j1,up]
for j,mode in enumerate(('net','support','supply','flip','both','breadth'),33):
    keys=[]
    for tag,g,lv,width in [('main',3,1.25,.5),('short',1,1.25,.5),('long',5,1.25,.5),('lo',3,1.1,.4),('hi',3,1.4,.6)]:
        k=f'Z8.JF{j}-{mode}-{tag}@0.1.0'
        specs[k]=(mode,g,lv,width);keys.append(k)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
for mode in ('price','gross','steps','netonly','opposite','rebound','contract','slow'):
    specs[f'Z8.JF33-control-{mode}@0.1.0']=(mode,3,1.25,.5)
paired={k:k.replace('@','-JV01@')for k in primary};attr=list(paired.values())
new=list(specs);allkeys=controls+new;probe=controls+primary;focus=primary[2]
def earlier0(x,g):return np.any(np.lib.stride_tricks.sliding_window_view(np.r_[np.zeros(g-1,bool),x],g),1)
def signals(tapes,g,level,width,contract=False):
    r=[calc(v,g,contract)for v in tapes]
    all0={k:np.stack([d[k] for d in r],axis=1) for k in r[0]}
    for m in all0.values():m[:hstart,3]=np.nan
    out=[]
    for j,tape in enumerate(tapes):
        _,v,_,_,p,loc=tape
        d={k:val[:,j] for k,val in all0.items()}
        others=np.delete(all0['z'],j,axis=1)
        peers=np.isfinite(others).sum(1)
        price=p if contract else v
        def view(v):
            x=v[loc].copy();x[loc<0]=np.nan
            if j==3:x[:hstart]=np.nan
            return x
        d['recent']=view(price-lag0(price,5))
        d['low']=view(np.r_[np.full(5,np.nan),np.lib.stride_tricks.sliding_window_view(price,6).min(1)])
        d['close']=view(price)
        d['newday']=np.r_[True,loc[1:]!=loc[:-1]]
        d['eligible']=np.isfinite(d['q'])&np.isfinite(d['old'])
        qi=indicators(d,1+(level-1.25),width)
        d.update(net_top=qi['top'],net_bottom=qi['bottom'],flip_up=qi['flip_up'],flip_down=qi['flip_down'])
        d['pause']=np.abs(d['z'])<=width
        d['buying']=(d['prior']>0)&(d['buy']>=level)
        d['selling']=(d['prior']<0)&(d['sell']>=level)
        d['top']=d['buying']&d['pause']
        d['bottom']=d['selling']&d['pause']
        d['uptrend']=d['prior']>0;d['downtrend']=d['prior']<0
        d['bounce']=(d['recent']>0)&(d['momentum']<0)
        d['peer_bottom']=((others>0).sum(1)*2>=peers)&(peers>0)
        d['peer_top']=((others<0).sum(1)*2>=peers)&(peers>0)
        out.append(d)
    return out
def decide(x,mode,w):
    n=len(w)
    top=x['top'];bottom=x['bottom']
    if mode in ('net','netonly'):top=x['net_top'];bottom=x['net_bottom']
    if mode=='price':top=x['uptrend']&x['pause'];bottom=x['downtrend']&x['pause']
    if mode=='gross':top=x['buying'];bottom=x['selling']
    if mode=='opposite':top=top&(x['q']>0);bottom=bottom&(x['q']<0)
    if mode=='breadth':top=top&x['peer_top'];bottom=bottom&x['peer_bottom']
    if mode=='flip':
        top=earlier0(top,5)&x['flip_down'];bottom=earlier0(bottom,5)&x['flip_up']
    if mode in ('support','steps'):top=np.zeros_like(top)
    if mode in ('steps','supply','netonly','slow'):bottom=np.zeros_like(bottom)
    staged=mode not in ('supply','netonly','rebound')
    output=np.zeros((n,7));output[:,0]=1.
    cut=0;age=0;hit=False;threshold=np.nan;seed=-1;credit=-1;prior=False
    for i in range(n):
        if not x['eligible'][i]:continue
        if i and not x['newday'][i]:
            output[i,:2]=output[i-1,:2]
            if w[i]<=1.e-10:cut=0;output[i,0]=1.
            continue
        if bottom[i]:credit=i+5;threshold=x['low'][i]
        if x['close'][i]<threshold:credit=-1
        supported=credit>=i
        risk=bool(top[i]and w[i]>1.e-10)
        if w[i]<=1.e-10:
            cut=0;age=0;hit=False
        if risk:
            cut=min(3,cut+(2 if hit else 1));age=0
        elif cut:
            age+=1
            if supported or (x['z'][i]>0 and x['last'][i]>0)or age>=5:cut-=1
        hit=risk
        up0=bool(x['bounce'][i])
        if up0 and not prior:seed=i
        prior=up0
        # Delay only the outstanding gap. A smaller target never causes an extra sale through this limit.
        delay=0.
        if staged and up0 and seed>=0 and i-seed<2:
            delay=max(0.,.5-.25*(i-seed)-.25*supported)
        output[i]=[1.-cut*.025,delay,risk,bottom[i],supported,up0,up0 and i==seed]
    return output
def protocol(ds,tapes):
    p=read_json(dRun.runpath/'protocol.json')
    assert registration.configuration()['strategy']==j1
    src={q.name:verified(q)for q in [prices.panel,dRun.runpath,oldD.inp,dAudit.checks,prev32.audit,before32.confirm,root,source.inp]}
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    coverage=[]
    for g,lv,width in sorted({(v[1],v[2],v[3]) for v in specs.values()}):
        for j,d in enumerate(signals(tapes,g,lv,width)):
            for tag,l,h in spans:
                for what in ('buying','selling','net_top','net_bottom','top','bottom','bounce'):
                    hit=d['eligible'][l:h]&d[what][l:h]
                    other=d['eligible'][l:h]&~d[what][l:h]
                    ids=runs(hit)+l
                    coverage.append(dict(asset=coins[j],g=g,level=lv,width=width,test=what,phase=tag,
                      days=int(sum(hit)),other=int(sum(other)),episodes=len(ids),off=len(runs(other)),years=dict(Counter(ds[i][:4]for i in ids))))
    p.update(strategy_id='Z8.JF33-38-flow',variants=specs,controls=controls,baseline=j1,capital=size,
        parameters=dict(primary=primary,focus=focus,neighbors=neighbors,paired=paired,support=coverage,events=groups(),conditions=cases34,
         limits=gate.LIMITS,split=982,family=201,trial_sensitivity=2802,
         signals='过去g=3个完整UTC20日线，净主动量为主动买入减主动卖出。q、z分别以此前42个g期净量与对数变动的均方根标准化，重叠历史窗最迟止于本段之前。方向取本段开始前21日累计。JF33顺势净量至少1个单位而同向位移至多其一半。JF34/35用单侧主动数量相对此前42日均量至少1.25倍且绝对位移至多0.5个单位识别底部承接/顶部抛压，不将双向放量等同于净流入。另测价格、单侧量、净量、同号、合约价及恢复对照。邻域1/5日及1.10配0.4、1.40配0.6。',
         actions='四币统一。JF35顶部只减当期许可目标2.5%，连续确认再减5点至7.5%。无新压力且本段及最新一日上涨，或五个有效决策后，每次恢复2.5点，目标零重置。JF34只限新增。近21日下跌且近5日反弹的前两次，推迟净增加需求的50%、25%，之后或反弹条件消失解除；当日或此前5个共同决策内有承接且未再收破信号近6根收盘低点则提前释放25点。JF37联合，两类上限取严。承接也允许顶部减幅分步恢复。JF36再需近五次有压力/承接且净量跨零反向；JF38要求其余在篮至少一半同时走弱/走强。JF33采用净量替换触发。既有风控和实际未平数量优先。'),
        execution='2021-10-06至2026-12-10，2025-09-05收盘分段，入篮前不产生HYPE干预。纽约共同日使用已有UTC20日线，周末不创买卖点，分钟只作完整日汇总与成交。主压10/30bp，7.5万执行规模库存连续，现金归位收益复合。10万连续复利另核，V7长窗日损益，第三仓开盘代理。原预留审批，351、345和V7规则保留，新增限制不释放预留。无委托。',
        scoring='JF33–35重点。若量价错位有效，顶部后应少亏且覆盖错失涨幅，底部后应降低再破、相对固定分步提高净复利。先看首次事件后5期与10期，单币同组去重，同日等权，另看J01正目标。与J01、JV01上行比较，移植到JV01作反证。双成本较低共同Calmar，年化增20点且回撤不升或回撤降5点且年化不降，z2-robustness@1.0.0无豁免；参数扰动、独立事件及年度撤回、5个第三仓替换、同平均敞口、延迟和部分成交、原生、6/8块PBO及DSR。自631隔一期每126期扩展与504滚动，前瞻0。保留失败。',
        data_visibility=dict(sources=src,code=digest(Path(__file__)),daily=digest(prices.panel/'volume.csv'),engine=digest(Path(dRun.__file__))))
    return p

def run():
    inp.mkdir(exist_ok=True)
    ds,tapes=raw_inputs();p=protocol(ds,tapes)
    freeze(inp,p);print('frozen',flush=True)
    cache={};raw=[];daily=[];stats=[]
    for k,v in specs.items():
        mode,g,level,width=v;tag=(g,level,width,mode=='contract')
        if tag not in cache:cache[tag]=signals(tapes,*tag)
    d0=cache[3,1.25,.5,False]
    for j,d in enumerate(d0):
        for i in np.flatnonzero(d['eligible'][:-1]):
            daily.append(dict(asset=coins[j],date=ds[i],i=i,cut=tapes[j][0][tapes[j][-1][i]],**{k:float(v[i])for k,v in d.items()}))
    for c in cost:
        with np.load(oldD.inp/(c+'.npz'))as z:
            assert ds==z['dates'].tolist() and z['keys'][:2].tolist()==controls
            base={k:{n:z[n][j]for n in z.files if n not in ('dates','keys','lim')}for j,k in enumerate(controls)}
        values={};inverse={v:k for k,v in paired.items()}
        for k in allkeys+attr:
            ref=up if k in attr or k==up else j1
            cur=base[ref];w=cur['dyn25']
            limit=np.ones((len(ds),4));wait=np.zeros_like(limit)
            if k not in controls:
                mode,g,level,width=specs[inverse.get(k,k)]
                for j,d in enumerate(cache[g,level,width,mode=='contract']):
                    v=decide(d,mode,w[:,j]);limit[:,j]=v[:,0];wait[:,j]=v[:,1]
                    for h in (982,1171):np.testing.assert_array_equal(v[:h],decide(d,mode,w[:h,j]))
                    if j==3:assert np.all(limit[:982,j]==1) and np.all(wait[:982,j]==0)
                    for ph,l,h in spans:
                        a=v[l:h]
                        stats.append(dict(key=k,ref=ref,cost=c,asset=coins[j],phase=ph,top=sum(a[:,2]),cut_days=sum(a[:,0]<1),cut_runs=len(runs(a[:,0]<1)),
                        support=sum(a[:,3]),support_runs=len(runs(a[:,3].astype(bool))),defer=sum(a[:,1]>0),assist=sum((a[:,4]>0)&(a[:,5]>0)&(w[l:h,j]>0))))
                    if k in primary:
                        for i in np.flatnonzero((v[:-1,0]<1)|(v[:-1,1]>0)|(v[:-1,3]>0)):
                            raw.append(dict(cost=c,key=k,date=ds[i],asset=coins[j],scale=v[i,0],wait=v[i,1],sell_signal=v[i,2],support=v[i,3],unbroken=v[i,4],bounce=v[i,5],target=w[i,j]))
            values[k]=dict(cur,lim=limit,pending=wait)
        store(inp/(c+'.npz'),dates=ds,keys=allkeys+attr,**{n:np.stack([values[k][n]for k in allkeys+attr])for n in values[j1]})
        print(c,'done',flush=True)
    for n,v in [('features',daily),('signals',raw),('coverage',stats),('support',p['parameters']['support'])]:rowsave(inp,n+'.csv',v)
    finish(inp,dict(count=len(values),forward=0));print(verified(inp))
if __name__=='__main__':run()
