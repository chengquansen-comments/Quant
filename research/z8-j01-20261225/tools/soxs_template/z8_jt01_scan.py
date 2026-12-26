"""JT01 / JT02: volatility asymmetry. Predeclare all JT03-08 variants before measuring outcomes."""
from .z8_jv05_inputs import *
from . import z8_jv05_inputs as prior5, z8_jv05_run as old5,z8_jv05_audit as audit5
scan=root.with_name('z8-jt01-02_20261226')
inp=root.with_name('z8-jt03-input_20261226')
runpath=root.with_name('z8-jt03-08_20261226')
checks=root.with_name('z8-jt08-audit_20261226')
nativepath=root.with_name('z8-jt08-native_20261226')
assessment=root.with_name('z8-jt08-summary_20261226')
primary=[];neighbors={};specs={}
for name,mode in [('03','defense'),('04','ratio'),('05','rise'),('06','joint'),('07','confirm'),('08','pause'),('08C','both')]:
    keys=[]
    for n in (21,16,26):
        k=f'Z8.JT{name}-{mode}{n}@0.1.0'
        keys.append(k);specs[k]=(mode,n)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
for kind in ['mom','ma','breadth','flat','stage']:
    specs[f'Z8.JT0{8 if kind=="stage" else 4}-{kind}@0.1.0']=(kind,21)
attr=[];new=list(specs);allkeys=controls+new;probe=controls+primary;focus=primary[3]
def feature(px,start,n):
    r=np.diff(np.log(px),axis=0)
    def windows(x,m,lag=0):
        w=np.lib.stride_tricks.sliding_window_view(x,m,axis=0)
        return w[np.maximum(0,np.arange(start,len(px))-m-lag)]
    def vol(m,lag=0):
        a=windows(r,m,lag)
        return np.sqrt(np.mean(np.maximum(a,0.)**2,2)),np.sqrt(np.mean(np.minimum(a,0.)**2,2))
    def diff(a,b):return (a-b)/np.maximum(a+b,1.e-12)
    U,D=vol(n);u,d=vol(n,5);ul,dl=vol(63);L=vol(252)[1]
    X=diff(U,D);dx=X-diff(u,d);gu=diff(U,u)
    a=windows(r,n);long=windows(r,63)
    amp=np.mean(abs(a)>1.e-12,axis=2)
    mom=np.tanh(a.sum(2)/np.maximum(np.linalg.norm(a,axis=2),1.e-12))
    above=px[start:]>windows(px[1:],63).mean(2)
    trend=(long.sum(2)>0)&above&(ul>dl)
    strong=trend&(X>0)&(mom>0)
    return dict(U=U,D=D,X=X,U5=u,D5=d,dx=dx,gu=gu,amp=amp,mom=mom,ma=above,
        breadth=np.sign(a).mean(2),strong=strong,trend=trend,L=L,raw=r[start:],mom63=long.sum(2),X63=diff(ul,dl))
def metrics(raw,n):
    px=np.asarray(raw['marks'])[:,:,0];start=len(px)-len(raw['dates'])
    assert start>=253 and all(date.fromisoformat(t).weekday()<5 for t in raw['sessions'])
    return feature(px,start,n)
def trend_score(f,kind):
    a=f['X'][:,0].clip(0);b=f['gu'][:,0].clip(0);v=f['dx'][:,0].clip(0)/2
    joint=(a>0)*(a+b+v)/3
    choice={'ratio':a,'rise':b,'joint':joint,'both':joint,'confirm':joint*f['trend'][:,0],
        'mom':f['mom'][:,0].clip(0),'ma':f['ma'][:,0].astype(float),'breadth':f['breadth'][:,0].clip(0),
        'flat':np.ones_like(a),'defense':np.zeros_like(a)}
    return choice[kind]*f['amp'][:,0]
def flags(f,j):
    x=f['X'][:,j];speed=f['dx'][:,j];gu=f['gu'][:,j]
    return {'all':np.ones(len(x),bool),'positive':x>0,'negative':x<0,'zero':(f['D'][:,j]+f['U'][:,j])==0,
        'cross':(x>0)&np.r_[False,x[:-1]<=0],'improving':(x>0)&(speed>0),'risingU':(gu>0)&(x>0)&(speed>0),
        'Donly':(gu<=0)&(x>0)&(speed>0),'weakening':(x<0)&(speed<0),'strong':f['strong'][:,j],
        'momentum':f['mom'][:,j]>0,'ma':f['ma'][:,j],'breadth':f['breadth'][:,j]>0}
def protocol():
    p=prior5.protocol()
    p.update(strategy_id='Z8.JT01-02-asymmetry',variants=specs,controls=controls,
        parameters=dict(stats=['Z8.JT01-support@0.1.0','Z8.JT02-forward@0.1.0'],focus=focus,primary=primary,neighbors=neighbors,events=groups(),
            family=129,trial_sensitivity=2730,split=982,conditions=cases34,limits=gate.LIMITS,
            analysis='冻结双核心预分配净值。5、16、21、26、63、252期对数收益正负部全窗均方根 U、D。X=(U−D)/(U+D)，双零为0。变化为与5期前之差，g=(U−U5)/(U+U5)。按主窗及邻域分无HYPE与有HYPE，状态首日去重叠，统计未来1、5、10、21、63期子仓净值变化、盈亏比、胜率、最差、最大有利与不利变动。基于入场前完整样本，不允许标签越过分段。OLS扩展窗从504开始每126期更新，隔离未到期标签，在动量、均线、正负天数差、总波动及活跃度之外加入X、变化和g，与原预测误差配对。',
            enhancement='所有候选沿用JV01上行本金。JT03仅允许负半边下行防守，不额外加仓。JT04正X，JT05正g，JT06在X正时取正X、正g、正ΔX/2均值，JT07再需63期累计为正、高于63期均线且63期X正。增强乘窗口非零样本占比，最多原倍率20点。21期下行大于252期时优先原下行防守；JT03邻档只扰动防守短窗，其余只扰动趋势窗口。日移最多5点，沿用一拍滞后。另测动量、均线、涨跌日比例差与固定额度对照。',
            pauses='JT08单独保留JV01风险倍率。用不受执行影响的JV01参考账本，按252期倒上行，奇数月首个纽约共同日偏离严格超过25点、35%至65%目标。拟转出方近n期净收益与X均正、63期确认时暂停；连续2个共同收盘不再强或X与U同时不再加速则释放，最多等5期。释放当日复核方向，下一收盘走差距25%，隔5期和10期再确认后走剩余50%、100%，新旧目标取较保守。方向失效取消。普通调拨沿用下一收盘一次执行。stage对照同样强势事件直接分步，JT08C叠加JT06。接管前252期配对预热，周末并入下一共同期。'),
        execution='J01历史共同收盘时钟，策略只见已完成日线，分钟仅估成交。主压单边10/30bp，7.5万固定执行本金，库存连续、指数复合，10万复利和94期原生另核。三币系数、351投票、314、355、345及V7规则沿用。无交易。',
        scoring='主检验JT06，重点JT04、JT08。若上行波动比有独立趋势信息应优于简单动量与被动增强；暂停调拨若改善也应优于同事件立即分步。双成本较低共同Calmar选，年化增20点且回撤不升或回撤减5点且年化不降。全部z2-robustness@1.0.0，无稀疏豁免。首尾126与252、同敞口、延迟、薄成交、穿价、半成交及旧仓积压。13段逐一与前三撤销、年度、篮子替换，扩展与滚动504自631每126隔一日重选，6/8块PBO与DSR。主审对J01，增量另对JV01。历史已见，独立前瞻为零。')
    p['data_visibility'].update(scan=digest(Path(__file__)),prior=verified(audit5.checks),lib=digest(Path(prior5.__file__)))
    return p
def run():
    scan.mkdir(exist_ok=True);freeze(scan,protocol())
    counts=[];out=[];pred=[];records=[]
    for c in cost:
        raw,s=assets(c);ds=s['dates']
        for n in [5,16,21,26,63,252]:
            f=metrics(raw,n)
            for j,market in enumerate(['crypto','v7']):
                x=f['X'][:,j];g=flags(f,j)
                path=np.r_[0.,np.cumsum(f['raw'][:,j])]
                if n in [16,21,26]:
                    for i,day in enumerate(ds[:-1]):
                        records.append(dict(cost=c,n=n,market=market,day=day,**{h:float(v[i,j]) for h,v in f.items()if h!='raw'}))
                for tag,l,h in spans:
                    for name,mask in g.items():
                        signal=mask[l:h]
                        if n==252 and name in ('risingU','Donly','weakening','improving'):continue
                        ids=np.flatnonzero(signal&~np.r_[False,signal[:-1]])+l
                        a=x[l:h][signal]
                        counts.append(dict(cost=c,market=market,n=n,phase=tag,label=name,days=len(a),episodes=len(ids),years=dict(Counter(ds[i][:4] for i in ids)),
                            zero_down=sum(f['D'][l:h,j][signal]==0),p10=np.quantile(a,.1)if len(a)else None,median=np.median(a)if len(a)else None,p90=np.quantile(a,.9)if len(a)else None))
                        if n not in (16,21,26):continue
                        for step in (1,5,10,21,63):
                            idx=[]
                            for i in (range(l,h)if name=='all'else ids):
                                if i+step<=h and (not idx or i>=idx[-1]+step):idx.append(i)
                            res=dict(cost=c,market=market,phase=tag,n=n,label=name,period=step,samples=len(idx),win=None,payoff=None,mean=None,median=None,low=None,high=None,worst=None,negative=None,flat=None,exbest=None)
                            if idx:
                                y=np.expm1(np.stack([path[i:i+step+1]-path[i]for i in idx]))
                                z=y[:,-1];w=z[z>1.e-10];loss=-z[z< -1.e-10]
                                res.update(win=len(w)/len(z),payoff=w.mean()/loss.mean()if len(w) and len(loss)else None,mean=z.mean(),median=np.median(z),low=y.min(1).mean(),high=y.max(1).mean(),worst=z.min(),negative=len(loss),flat=len(z)-len(loss)-len(w),exbest=(sum(z)-max(z))/(len(z)-1)if len(z)>1 else None)
                            out.append(res)
                if n!=21:continue
                A=np.column_stack([np.ones(len(x)),f['mom'][:,j],f['mom63'][:,j],f['ma'][:,j],f['breadth'][:,j],np.hypot(f['U'][:,j],f['D'][:,j]),f['amp'][:,j]])
                X=np.column_stack([A,x,f['dx'][:,j],f['gu'][:,j]])
                for step in (1,5,10,21,63):
                    y=path[step:]-path[:-step]
                    for k in range(504,len(y),126):
                        end=min(k+126,len(y));train=k-step
                        est=lambda mat:mat[k:end]@np.linalg.lstsq(mat[:train],y[:train],rcond=None)[0]
                        for i,(a,b0) in enumerate(zip(est(A),est(X)),k):
                            if i<982<i+step:continue
                            pred.append(dict(cost=c,market=market,phase='pre'if i<982 else 'post',step=step,fit_end=ds[train-1+step],start=ds[i],end=ds[i+step],log=y[i],base=a,augmented=b0))
    for name,r in [('coverage',counts),('outcomes',out),('daily',records),('oos',pred)]:rowsave(scan,name+'.csv',r)
    finish(scan,dict(count=len(out),forward=0));print(verified(scan))
if __name__=='__main__':run()
