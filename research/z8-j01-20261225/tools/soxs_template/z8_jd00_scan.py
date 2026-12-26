"""JD01-05 plus JH01-05: daily price/volatility divergence and HYPE attribution."""
from .z8_jt03_inputs_r2 import *
from . import z8_jt03_inputs_r2 as priorT,z8_jt03_run as oldT,z8_jt03_audit as auditT,z8_j38_cycles as market38
scan=root.with_name('z8-jd00_20261226')
inp=root.with_name('z8-jd01-input_20261226')
runpath=root.with_name('z8-jd01-05_20261226')
checks=root.with_name('z8-jd05-audit_20261226')
nativepath=root.with_name('z8-jd05-native_20261226')
assessment=root.with_name('z8-jd05-summary_20261226')
hstart=982
grids=[[(5,21),(10,42),(21,63)],[(4,16),(8,32),(16,48)],[(6,26),(12,52),(26,78)]]
def mean(x,n):
    return np.r_[np.full(n-1,np.nan),np.lib.stride_tricks.sliding_window_view(x,n).mean(1)]
def lag(x,n):return np.r_[np.full(n,np.nan),x[:-n]]
def indicator(log,f,s):
    p=np.exp(log);ret=log-lag(log,1);spread=np.log(mean(p,f)/mean(p,s))
    def stats(n):
        u=np.sqrt(mean(np.maximum(ret,0.)**2,n));d=np.sqrt(mean(np.minimum(ret,0.)**2,n))
        return u,d,(u-d)/np.maximum(u+d,1.e-12)
    u,d,x=stats(f);u0,d0,x0=stats(s)
    fall=x<lag(x,f);rise=x>lag(x,f)
    top=(spread>0)&(x<x0)&fall
    bottom=(spread<0)&(x>x0)&rise
    return dict(top=top,bottom=bottom,spread=spread,u=u,d=d,x=x,slow=x0,rv=np.hypot(u,d),rv0=np.hypot(u0,d0),
        confirm=(spread>0)&(x>=x0)&(p>=mean(p,f)),negative=(spread<0)&(x<=x0)&(p<=mean(p,f)),
        accel=(d>d0)&(x<0)&fall,hot=(u>u0)&(x>0)&rise,
        high=(spread>0)&(log>lag(log,f))&fall,low=(spread<0)&(log<lag(log,f))&rise,
        maweak=(spread>0)&(p<mean(p,f)),marepair=(spread<0)&(p>mean(p,f)))
def markets():
    ds,tapes,hashes=market38.clocks()
    days,logs,loc=tapes[0,'D']
    P=st.diagnostic.load()
    syms=['BTCUSDT','ETHUSDT','SOLUSDT','HYPEUSDT']
    hd=np.array(sorted(d for d in P[syms[-1]]if d<=ds[-1]))
    prices=np.log(np.array([[P[s][t]for t in hd] for s in syms]))
    ih=np.maximum(0,np.searchsorted(hd,days[loc],side='right')-1)
    assert min(ih[hstart:])>=90 and np.all(hd[ih[hstart:]]==days[loc[hstart:]])
    return ds,dict(crypto=(days,logs,loc),v7=tapes[1,'D'],hype=(hd,prices[-1],ih),relative=(hd,prices[-1]-prices[1:3].mean(0),ih)),prices
def aligned(tape,grid,hype):
    days,logs,loc=tape
    results=[]
    for f,s in grid:
        m=indicator(logs,f,s)
        r={k:v[loc].copy() for k,v in m.items()}
        for k,v in r.items():
            if hype:v[:hstart]=0
            assert np.isfinite(v).all()
        results.append(r)
    return results
def runs(a):
    return np.flatnonzero(a&~np.r_[False,a[:-1]])

primary=[];neighbors={};specs={}
modes=['right','left','multi','v7','both','single','down','upside','residual','shock']
for j,mode in enumerate(modes):
    prefix=f'JD{j+1:02d}'if j<5 else f'JH{j-4:02d}'
    keys=[]
    for a,t in enumerate(['main','lo','hi']):
        k=f'Z8.{prefix}-{mode}-{t}@0.1.0';keys.append(k);specs[k]=(mode,a)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
for t in ('ma','strict','relative','shortvol'):
    specs[f'Z8.JD-ctrl-{t}@0.1.0']=(t,0)
new=list(specs);controls=[j1,up];allkeys=controls+new;probe=controls+primary;focus=primary[2]
paired={k:k.replace('@','-JV01@') for k in primary};attr=list(paired.values())
def raw_inputs():
    p=read_json(priorT.inp/'protocol.json')
    assert registration.configuration()['strategy']==j1
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    sources={q.name:verified(q)for q in [priorT.inp,oldT.runpath,auditT.checks,source.inp,root,market38.cycle_dir]}
    return p,sources
def run():
    scan.mkdir(exist_ok=True)
    p,src=raw_inputs();ds,tapes,px=markets()
    snapshots={};support=[];daily=[]
    for market,tape in tapes.items():
        start=hstart if market in ('hype','relative')else 0
        for grid,g in enumerate(grids):
            a=aligned(tape,g,bool(start))
            for j,v in enumerate(a):
                for n,x in v.items():snapshots[f'{market}_{grid}_{j}_{n}']=x
                for tag,l,h in spans:
                    l=max(l,start)
                    for name in ('top','bottom','high','low','maweak','marepair','hot','accel'):
                        hit=v[name][l:h];ids=runs(hit)+l
                        support.append(dict(market=market,grid=grid,scale=j,phase=tag,signal=name,days=sum(hit),episodes=len(ids),other=sum(~hit),offruns=len(runs(~hit)),years=dict(Counter(ds[i][:4]for i in ids))))
                if not grid:
                    daily.extend(dict(market=market,scale=j,day=ds[i],close=tape[0][tape[2][i]],**{k:float(x[i])for k,x in v.items()})for i in range(start,len(ds)-1))
        for stop in (1040,1210):
            l=tape[2][stop]+1
            v0=aligned((tape[0][:l],tape[1][:l],tape[2][:stop+1]),grids[0],bool(start))
            for j,v in enumerate(v0):
                for n,a in v.items():np.testing.assert_array_equal(a,snapshots[f'{market}_0_{j}_{n}'][:stop+1])
    p.update(strategy_id='Z8.JD00-JH00',baseline=j1,controls=controls,variants=specs,capital=size,
        parameters=dict(primary=primary,neighbors=neighbors,focus=focus,hype_focus=primary[5],paired=paired,events=groups(),conditions=cases34,limits=gate.LIMITS,grids=grids,
           family=163,trial_sensitivity=2764,split=982,
           price='加密等权对数价格指数按BTC、ETH、SOL，实际入篮收盘后加HYPE。半导体SOXX、SMH几何均价。单币HYPE另看相对ETH及SOL几何均价。原生完整日线均线5/21、10/42、21/63，按各市场收盘可见性向共同决策日对齐。',
           divergence='U和D为正负对数收益的全窗均方根。X=(U−D)/(U+D)，双零为0。短均线高于长线，短X低于长X且低于一个短窗前为顶背离，反向为底背离。单周期只看5/21，多周期需三组至少两组同向。右侧恢复为短均线高于长线且价格不低于短均线、短X不低于长X。净空半导体对称判断，按−SOXS+SOXL方向对齐。没有后验极值标签。',
           policy='JD01短周期减仓，仅右侧恢复。JD02允许底背离提前恢复。JD03多周期减仓与恢复，JD04仅V7多周期，JD05两仓。首次减当期目标5点，连续两次加10点至15点，每次确认恢复5点；21次共同决策未再减则分步解除；原目标为零或反向清除本层限制。JH01仅HYPE，JH05下行加速。单币步幅减半。所有回补限于当期获准目标，不开新方向。三组均线邻域及MA回落、价格延续的背离、单币相对强弱对照。',
           hvol='JH02/03/04只改HYPE单币月度风险量，分别用下行、上行、相对ETH和SOL等权收益的波动。与原60日方差等权混合，邻档25%/75%，单边二阶矩乘2。短波动对照21期。仅用当时可见日线，保留原系数边界，首次偏移至多1点，同向持续每月最多增2点，反向先退回。按原系数和15日优先减仓重建314与355。预留和原上游子策略输入保留。',
           observation='按条件首日后1、5、10、21共同期价格与原仓净现金另列，价格组内去重叠，跨组不可加。单列HYPE日线波动、同期同币对照与月度；按16个月分别撤前三贡献，复核同平均敞口。'),
        execution='2021-10-06到2026-12-10，前982和后318共同期，UTC20加密，纽约常规收盘以前可见最后一根，提前收盘用前一可见日。周末不独立决策。V7沿用长窗日收益代理，195与351、345均保留，分钟只判成交。实仓模拟库存连续，7.5万固定执行，主压单边10/30bp，10万起复利和原生合约另核。HYPE不回填。无委托。',
        scoring='顶部分歧可能先于下跌，底部分歧或减少卖低买高。反证为错失上涨、只是仓位降低、少数事件和比均线单独更弱。主审对J01，同时对JV01；同规则移植JV01作附加检验。HYPE仅入篮后验证，短窗不足不晋级。双成本较低共同Calmar选，z2-robustness@1.0.0全部，年化增20点且回撤不升或回撤降5点且年化不降。全期及分段，逐年与事件、延迟一个决策日及成交压力、五篮子、首尾126/252、扩展/滚动504自631隔一期重选、6/8块PBO及DSR，历史前瞻0，未覆盖全部历史试验。',
        data_visibility=dict(parent=src,script=digest(Path(__file__)),clock=digest(Path(market38.__file__)),prices=digest(st.diagnostic.prices)))
    freeze(scan,p)
    rowsave(scan,'support.csv',support);rowsave(scan,'daily.csv',daily)
    signals={};out=[];reg=[]
    for market,(days,log,loc)in tapes.items():
        values=log[loc]
        hype=market in ('hype','relative')
        signals[market+'_log']=values
        for j in range(3):
            base=f'{market}_0_{j}_'
            masks={n:snapshots[base+n]for n in ('top','bottom','high','low','maweak','marepair','hot','accel')}
            masks.update(bull=snapshots[base+'spread']>0,bear=snapshots[base+'spread']<0)
            if j==0:
                for n in ('top','bottom'):
                    masks['multi_'+n]=np.stack([snapshots[f'{market}_0_{t}_{n}']for t in range(3)]).sum(0)>=2
            for name,mask in masks.items():
                for tag,l,h in spans:
                    if hype:l=max(l,hstart)
                    for n in [1,5,10,21]:
                        ids=[]
                        for i in runs(mask[l:h])+l:
                            if i+n<=h and (not ids or i>=ids[-1]+n):ids.append(i)
                        r=dict(market=market,scale=j,signal=name,phase=tag,period=n,count=len(ids),mean=None,median=None,win=None,payoff=None,low=None,high=None,exbest=None)
                        if ids:
                            a=np.expm1(np.stack([values[i:i+n+1]-values[i]for i in ids]));y=a[:,-1]
                            pos=y[y>0];neg=-y[y<0]
                            r.update(mean=y.mean(),median=np.median(y),win=(y>0).mean(),payoff=pos.mean()/neg.mean()if len(pos)and len(neg)else None,
                               low=a.min(1).mean(),high=a.max(1).mean(),exbest=np.mean(np.delete(y,np.argmax(abs(y))))if len(y)>1 else None)
                        out.append(r)
    hd=tapes['hype'][0]
    for i in range(60,len(hd)):
        if hd[i]<ds[hstart]:continue
        changes=np.diff(px[:,i-60:i+1],axis=1);x=changes[-1];other=changes[1:3].mean(0)
        reg.append(dict(day=hd[i],price=np.exp(px[-1,i]),rv5=x[-5:].std(ddof=1),rv21=x[-21:].std(ddof=1),rv60=x.std(ddof=1),up=np.sqrt(np.mean(x.clip(0)**2)),down=np.sqrt(np.mean(np.minimum(x,0)**2)),relative=(x-other).std(ddof=1),corr=np.corrcoef(x,other)[0,1],beta=np.cov(x,other)[0,1]/np.var(other,ddof=1)))
    rowsave(scan,'hype.csv',reg);rowsave(scan,'outcomes.csv',out)
    store(scan/'features.npz',dates=ds,**snapshots,**signals)
    finish(scan,dict(dates=len(ds),forward=0));print(verified(scan))
if __name__=='__main__':run()
