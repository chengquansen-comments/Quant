"""WX26C. Conditional volume ablation and price-response tests after the initial comparison."""
from .z8_wx26_volume_r2 import *
def configQ():
    p=read_json(T/'protocol.json')
    p.update(strategy_id='Z8.WX26C-audit',strategy_version='1.0.0',variants={'Z8.WX26C-'+k+'@1.0.0':k for k in ['risk','M','MZ','MQ','Mhigh','MRVZ','full','flow','absorb','plusFlow','baseFlow','Mflow','MQflow']},
        data_visibility=dict(source={q.name:verified(q)for q in [P,T]},failed=digest(failed/'failed_run.json'),code=digest(Path(__file__))))
    p['parameters'].update(extra='主分析后冻结。各仓单独重训，识别强基准、MACD、MACD加量、成交量自然分界和加密主动差、压力响应与两者联合。主动差等于2倍5期主动买入量占比减1，承接代理为负的主动差乘其绝对值乘相对额除以1加净推进绝对值，不能当订单簿。分别和基准、五组合、MACD、MACD加量比较修复、延续和反转。用分仓净对数贡献为正与否复核，非真实交易。按期、延后、滚动、滞后量、固定篮子、年度剔除、去最强三组等反证。')
    return p
def run():
    Q.mkdir(exist_ok=True);freeze(Q,configQ());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];n=len(ds);f=np.load(T/'core.npz')
    logs=[];scores=[];ab=[];year=[];paths=[];volume=[]
    for case in ['main','stress','fixed','rolling','stale','late','lo','hi']:
        c='stress'if case=='stress'else 'main';q=5 if case=='late'else 0;d=params[q][-1]
        ids,B,TK=combine(O,f['turn'],f['flow'],case)
        if case=='stale':TK=np.roll(TK,1,axis=0)
        state,y,price,_,gap=tag25(O,q,ids)
        A=np.concatenate([features25(O,c,ids),gap[:,:,None],O[c+'5'][:,:,:5]],2)
        indicators0=indicators(O['px'][:,ids],{'lo':1,'hi':2}.get(case,0))
        G=O[c+'power']
        L=G[21+d:]-G[d:-21]
        ts=list(folds25(n,21,d));t=np.concatenate([b for a,b in ts])
        if case=='rolling':ts=[(a[a>=504+((b[0]-504)//126)*126-504],b)for a,b in ts]
        if case=='main':
            for i in t:
                for j in range(3):
                    volume.append(dict(day=ds[i],i=i,market=names[j],value=B[i,j,0],ratio=np.exp(B[i,j,0]),eff=B[i,j,1],flow=TK[i,0]if not j else None,absorb=TK[i,1]if not j else None,
                        state=labels25[state[i,j]],pnl=L[i,j],ret=price[i,j,0],up=int(y[i,j,0]),bear=int(y[i,j,1]),repair=int(y[i,j,2])))
        for j in [0,1,2]:
            aa=A[:,j:j+1];x=indicators0[:,j:j+1];m=x[:,:,4:6];b=B[:,j:j+1]
            parts=dict(risk=[],M=[m],MZ=[m,x[:,:,6:8]],MQ=[m,b],Mhigh=[m,(b[:,:,:1]>0).astype(float)],MRVZ=[x],full=[x,b])
            pairs=[('risk','M'),('risk','MQ'),('M','MQ'),('M','Mhigh'),('M','MZ'),('MRVZ','full')]
            if j==0:
                z=TK[:,None,:]
                parts.update(flow=[x,b,z[:,:,:1]],absorb=[x,b,z[:,:,1:]],plusFlow=[x,b,z],baseFlow=[z],Mflow=[m,z],MQflow=[m,b,z])
                pairs+= [('full','flow'),('full','absorb'),('full','plusFlow'),('risk','baseFlow'),('M','Mflow'),('MQ','MQflow'),('risk','Mflow'),('risk','plusFlow')]
            Y=np.concatenate([y[:,j:j+1,:3],(L[:,j:j+1,None]>0)],2)
            forecasts={}
            for model,layers in parts.items():
                X=np.concatenate([aa]+layers,2)
                forecasts[model]=np.concatenate([fit25(X,Y,tr,te)[0][:,0]for tr,te in ts])
            if not j and case in ('main','fixed'):
                g=[r for r in data(T,'scores')if r['case']==('taker'if case=='main'else 'takerFixed')and r['phase']=='all'and r['model']=='VRMZQF'and r['task']=='修复'][0]
                test=np.isin(state[t,0],[3,4,5]);np.testing.assert_allclose(((Y[t[test],0,2]-forecasts['plusFlow'][test,2])**2).mean(),float(g['brier']))
            for task,col,mask in [('延续',0,state[t,j]<=2),('反转',1,np.isin(state[t,j],[3,4,5])),('修复',2,np.isin(state[t,j],[3,4,5])),('涨后盈利',3,state[t,j]<=2),('跌后盈利',3,np.isin(state[t,j],[3,4,5]))]:
                for ph in phases:
                    tag=dict(case=case,market=names[j],phase=ph,task=task)
                    flag=mask&mask25(t,ph);u=t[flag];obs=Y[u,0,col];sel=np.isin(u,disjoint(u,21));years=np.array([day[:4]for day in ds[u]])
                    err={k:(obs-pred[flag,col])**2 for k,pred in forecasts.items()}
                    for left,right in pairs:
                        a=err[left];b0=err[right];change=a-b0
                        trial=dict(**tag,ref=left,model=right)
                        scores.append(dict(**trial,n=len(u),non=sel.sum(),rate=obs.mean(),gain=1-b0.mean()/a.mean(),apart=1-b0[sel].mean()/a[sel].mean(),auc0=auc(obs,forecasts[left][flag,col]),auc1=auc(obs,forecasts[right][flag,col])))
                        if case=='main'and ph=='all':
                            ab.append(dict(**trial,**inference(u,change)))
                            for yr in np.unique(years):
                                pick=years!=yr
                                year.append(dict(**trial,drop=yr,gain=1-b0[pick].mean()/a[pick].mean()))
                    if case=='main'and ph=='all':
                        for ii,r in zip(np.flatnonzero(flag),u):
                            paths.append(dict(market=names[j],task=task,i=r,day=ds[r],outcome=obs[np.searchsorted(u,r)],**{key:pred[ii,col]if key in forecasts else None for key,pred in [(k,forecasts.get(k))for k in ['risk','M','MZ','MQ','full','flow','absorb','plusFlow','baseFlow']]}))
        print(case,flush=True)
    holm(ab)
    for key,v in [('scores',scores),('blocks',ab),('year',year),('events',paths),('volume',volume)]:rowsave(Q,key+'.csv',v)
    finish(Q,dict(forward=0,count=len(ab)));print(verified(Q))
if __name__=='__main__':run()
