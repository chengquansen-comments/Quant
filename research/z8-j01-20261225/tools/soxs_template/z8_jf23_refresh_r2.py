"""JF23-R2. Post hoc rolling-window attribution check against recent price momentum."""
from .z8_jf23_mechanism import *
speed=root.with_name('z8-jf23-refresh_20261226')
interrupted=speed
speed=root.with_name('z8-jf23-refresh-r2_20261226')
def eff(r):
    return r.sum()/max(abs(r).sum(),1.e-14)
def run():
    from tools.market.jm8_v11 import write_frozen
    write_frozen(interrupted/'failed_run.json',dict(protocol=digest(interrupted/'protocol.json'),error='分解辅助函数在前一模块为局部函数，未进入导入范围。修订入口显式定义原公式，保留原协议和失败记录。'))
    speed.mkdir(exist_ok=True)
    p=read_json(extra/'protocol.json')
    p.update(strategy_id='Z8.JF23-refresh-r2',variants={'Z8.JF23-R2@0.1.0':'新增行情主导与近期动量对照'},
       data_visibility=dict(source=verified(extra),previous=digest(interrupted/'failed_run.json'),features=verified(study),code=digest(Path(__file__))),
       scoring='事后追问，原否定不变。先移出、先加入和两种次序贡献取平均三种定义。仅在原始首个状态日内，比较5期价格差，窗口邻域16、26，变化邻域3、7。控制原有动量、涨跌日差、均线、波动、波动偏向及变化，增加最近g天动量与波动，比较同窗实际差及相对预测的残差差异。不新增交易策略。')
    freeze(speed,p);z=arrays();ds,tapes=ev.raw();rows=[];checks=[];tests=[]
    for n,g in [(21,5),(16,5),(26,5),(21,3),(21,7)]:
        field=lambda k:z[f'{k}_{n}_{g}']
        X=np.stack([np.ones_like(z['log']),field('mom'),field('breadth'),field('ma'),field('vol'),field('X'),field('dx'),field('du'),field('dd'),np.zeros_like(z['log']),np.zeros_like(z['log'])],axis=2)
        for j,(dates,v,loc) in enumerate(tapes[:4]):
            first=982 if j==3 else 0
            X[j,first:,-2]=v[loc[first:]]-v[loc[first:]-g]
            X[j,first:,-1]=np.sqrt(np.mean(np.lib.stride_tricks.sliding_window_view(np.diff(v),g)[loc[first:]-g]**2,1))
        j0,t0=np.where(np.isfinite(z['log'][:4,:-5]))
        select=~((t0<982)&(t0+5>982));idx=j0[select];t=t0[select]
        W=np.sqrt(1/np.bincount(t)[t])
        y=z['log'][idx,t+5]-z['log'][idx,t]
        pred={}
        for length in (0,504):
            result=np.full_like(z['log'],np.nan)
            for k in range(504,1296,126):
                tr=(t+5<k)&(t>=max(0,k-5-length)if length else t>=0)
                test=(t>=k)&(t<k+126)
                coef=np.linalg.lstsq(X[idx[tr],t[tr]]*W[tr,None],y[tr]*W[tr],rcond=None)[0]
                result[idx[test],t[test]]=X[idx[test],t[test]]@coef
            pred[length]=result
        cases=group(z,n,g,'strict',5)
        for order in ['remove','append','symmetric']:
            candidates=[]
            for j,i,s,val,low,high in cases:
                if j>3:continue
                _,v,loc=tapes[j];end=loc[i]
                r=np.diff(v[end-n-g:end+1]);old=eff(r[:-g]);current=eff(r[g:])
                A=current-eff(r[g:-g]);B=eff(r)-old
                fresh={'remove':A,'append':B,'symmetric':.5*(A+B)}[order]
                expired=current-old-fresh
                if abs(fresh)<=abs(expired):continue
                candidates.append((j,i,s,val,low,high))
                if n==21 and g==5 and order=='remove':
                    rows.append(dict(asset=assets[j],day=ds[i],kind=states[s],realized=val,recent_log=X[j,i,-2],fresh=fresh,expired=expired,
                        predicted=pred[0][j,i]if i>=504 else None,rolling=pred[504][j,i]if i>=504 else None))
            for name,(a,b) in pairs.items():
                for ph,l,h in spans:
                    u,w=[bydate(candidates,q,l,h,range(4))for q in (a,b)]
                    item=dict(test=name,n=n,g=g,order=order,phase=ph,left=len(u),right=len(w),raw=gap(u,w),
                        mean_left=np.mean([v[0]for v in u.values()])if u else None,mean_right=np.mean([v[0]for v in w.values()])if w else None)
                    for j in range(4):
                        omit=[bydate(candidates,q,l,h,[i for i in range(4)if i!=j])for q in (a,b)]
                        item['without_'+assets[j]]=gap(*omit)
                    checks.append(item)
                    for length in (0,504):
                        active=[(j,i,s,np.log1p(v),pred[length][j,i],X[j,i,-2]) for j,i,s,v,_,_ in candidates if i>=504]
                        sets=[bydate(active,q,l,h,range(4))for q in (a,b)]
                        line=dict(test=name,n=n,g=g,order=order,phase=ph,train=length,left=len(sets[0]),right=len(sets[1]),log_gap=None,expected=None,residual=None,momentum=None)
                        if all(sets):
                            a0,b0=[np.array(list(d.values())).mean(0)for d in sets]
                            real,estimate,prior=a0-b0
                            line.update(log_gap=real,expected=estimate,residual=real-estimate,momentum=prior)
                        tests.append(line)
    for f,r in [('events',rows),('gaps',checks),('residual',tests)]:rowsave(speed,f+'.csv',r)
    finish(speed,dict(rows=len(rows),forward=0));print(verified(speed))
if __name__=='__main__':run()
