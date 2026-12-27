from tools.market import jm8_v11 as writer
"""WX26B. Evidence from relative traded value, volume and taker imbalance."""
from .z8_wx26_comparison import *
import gzip
from datetime import datetime,timezone
failed=R/'z8-wx26-volume_20261227'
T=R/'z8-wx26-volume-r2_20261227'
etf=Path('data/local/ai_all_weather/market/raw')
files=[etf/(n+'.json.gz')for n in ['SOXX','SMH']]+[R/'z8-lly128-raw_20261223/LLY.json',R/'z3-brkb-inputs_20261219/GLD.json.gz',R/'z3-brkb-inputs_20261219/SLV.json.gz',R/'z8-bullion-raw_20261223/BNO.json']
cash=R/'z8-jf29-forces-r2_20261226'
letters5='VRMZQ'
all5=[''.join(k)or 'base'for m in range(6)for k in combinations(letters5,m)]
def protoV():
    p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.WX26B-volume-r2',strategy_version='1.0.1',variants={'Z8.WX26B-'+m+'@1.0.0':m for m in all5+['flow','plusFlow']},
     data_visibility=dict(failure=digest(failed/"failed_run.json"),parent=verified(P),volume=verified(cash),etf={str(i):digest(f)for i,f in enumerate(files)},script=digest(Path(__file__))))
    p['parameters'].update(amount='新增Q后在同窗重新估计全32组合。每条腿的近5个完成日均成交额相对之前不重叠21日均值，取对数后同仓等权；第二列为篮子5期标准化动量除以相对量。对照只用股数或币数、只用相对量及量滞后一天。加密按原生UTC20日，HYPE按真实入篮时点，四币统一。美股按日成交股数乘收盘价近似，SOXX、SMH覆盖到11月30日；第三仓成交量仅为LLY、GLD、SLV、BNO四资产代理，另算固定三币及老四篮子。归档行情不保证历史首次发布可见，不填缺，不将量当作可用现金。加密另加主动买量差及卖压承接代理，取WX20同口径。',
       combined='主比较是在VRMZ上增加Q，主压分别对8任务做Holm；另检验五组相对强基准以及32配置Shapley，不择优。按仓、两段、126与63日期块、撤前三块、非重叠切片、替换篮子与滚动训练反证。主动买卖只在币内重训，分析卖出差与价格响应。按5期量高于此前均量的自然边界分组观察WX25已有状态，不用于定交易阈值。')
    return p
def extract(O):
    ds=O['dates'];n=len(ds);A=dict(np.load(source/'features.npz'))
    turn=np.full((n,10,2),np.nan);meta=[];flow=A['water'][:,:,[1,3]]
    source0=data(cash,'volume')
    for j,name in enumerate(universe[5:15]):
        if j<4:
            rows=[r for r in source0 if r['asset']==name]
            days=np.array([r['day']for r in rows]);raw=np.array([[float(r['approx']),float(r['volume'])]for r in rows])
            end=np.searchsorted(days,A['cut'][:,j],side='right')-1
            eligible=(end>=63)&(A['cut'][:,j]!='')
            assert (days[end[eligible]]==A['cut'][eligible,j]).all()
        else:
            f=files[j-4];q=json.load((gzip.open if f.suffix=='.gz'else open)(f,'rb'))['chart']['result'][0];assert q['meta']['symbol']==name
            a=q['indicators']['quote'][0];d={str(datetime.fromtimestamp(t,timezone.utc).date()):i for i,t in enumerate(q['timestamp'])}
            days=np.array([t for t in ds if t in d]);assert list(days)==list(ds[:len(days)])
            v=np.array([a['volume'][d[t]]for t in days],float);pc=np.array([a['close'][d[t]]for t in days],float)
            raw=np.c_[pc*v,v];end=np.arange(n);eligible=(end>=25)&(end<len(raw))
        assert np.isfinite(raw).all() and raw.min()>0
        for i in np.flatnonzero(eligible):
            k=end[i];turn[i,j]=np.log(raw[k-4:k+1].mean(0)/raw[k-25:k-4].mean(0))
        if j<4:np.testing.assert_allclose(turn[eligible,j,0],A['water'][eligible,j,0],atol=1.e-10)
        meta.append(dict(name=name,first=ds[eligible][0],last=ds[eligible][-1],n=eligible.sum(),source='perpetual'if j<4 else 'day'))
    return turn,flow,meta
def combine(O,a,flow,case):
    idx=[3,1,4]if case=='fixed'else [0,1,2]
    v=a[:,:,int(case=='units')];coin=v[:,:3].mean(1);tk=flow[:,:3].mean(1)
    if case!='fixed':coin[982:]=v[982:,:4].mean(1);tk[982:]=flow[982:].mean(1)
    q=np.c_[coin,v[:,4:6].mean(1),v[:,6:].mean(1)]
    if case=='stale':q=np.roll(q,1,axis=0);q[0]=np.nan
    f=np.stack([q,O['v5'][:,idx,5]*np.exp(-q)],2)
    return idx,f,tk
def run():
    if not (failed/"failed_run.json").exists():writer.write_frozen(failed/"failed_run.json",dict(protocol_sha256=digest(failed/"protocol.json"),error="成交量输入模块别名被历史导入覆盖，未进入模型计算。"))
    T.mkdir(exist_ok=True);freeze(T,protoV());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];n=len(ds)
    turn,flow,meta=extract(O);out=dict(turn=turn,flow=flow);summary=[];joint=[];shap=[];checks=[];conditions=[];evidence=[]
    for case in ['main','stress','units','stale','fixed','rolling','pure','late','taker','takerFixed']:
        c='stress'if case=='stress'else 'main';d=2 if case=='late'else 1;single=case.startswith('taker')
        ids,Q0,TK=combine(O,turn,flow,'fixed'if case=='takerFixed'else case)
        states,y,path,_,gap=tag25(O,5 if d==2 else 0,ids)
        B=np.concatenate([features25(O,c,ids),gap[:,:,None],O[c+'5'][:,:,:5]],2);k=B.shape[-1]
        X=np.concatenate([B,indicators(O['px'][:,ids],0),Q0],axis=2)
        if single:X=np.concatenate([X[:,:1],TK[:,None,:]],axis=2)
        stop=np.flatnonzero(np.isfinite(X).all((1,2)))[-1]+1
        assert np.isfinite(X[252:stop]).all()
        mlist=all5 if case in cost else ['base','Q','VRMZ','VRMZQ']
        if single:mlist+=['F','VRMZQF']
        for H in [5,21]:
            Y=O[c+'5'][H+d:,:,:5]if H==5 else y[:,:,:3]
            if single:Y=Y[:,:1]
            folds=[]
            for tr,te in folds25(n,H,d):
                te=te[te<stop]
                if not len(te):continue
                if case=='rolling':tr=tr[tr>=504+((te[0]-504)//126)*126-504]
                assert tr[-1]+H+d<te[0]
                folds.append((tr,te))
            t=np.concatenate([b for a,b in folds])
            cols=lambda m:list(range(k))+[k+j for j in range(X.shape[2]-k)if (letters5+'F')[j//2]in m and not (j==9 and case=='pure')]
            pred=np.stack([score26(X,Y,cols(m),folds)for m in mlist])
            if case in cost:
                out[case+str(H)]=pred;out[case+'y'+str(H)]=Y[t];out['t'+str(H)]=t
                with np.load(P/'predictions.npz')as z:
                    np.testing.assert_array_equal(t,z['t'+str(H)][:len(t)])
                    np.testing.assert_allclose(pred[[mlist.index(m)for m in family]],z[case+str(H)][:,:len(t)],atol=1.e-10)
            for j in range(Y.shape[2]):
                task=tasks[j+(5 if H==21 else 0)]
                lab=Y[t,:,j];err=(pred[:,:,:,j]-lab)**2
                ok=np.ones_like(lab,bool)if H==5 else np.isin(states[t,:lab.shape[1]],[0,1,2]if j==0 else [3,4,5])
                for name in (['crypto']if single else ['all','core','crypto','v7','third']if case in cost else ['all']):
                    sel=ok.copy()
                    if name=='core':sel[:,2]=False
                    if name in names[:3]:sel[:,np.arange(sel.shape[1])!=names.index(name)]=False
                    for ph in phases:
                        active=sel&mask25(t,ph)[:,None];w=active.sum(1);idx=w>0
                        days=t[idx];loss=(err[:,idx]*active[idx]).sum(2)/w[idx]
                        mse=loss.mean(1);sep=np.isin(days,disjoint(days,H))
                        tag=dict(case=case,task=task,market=name,phase=ph)
                        for mi,m in enumerate(mlist):
                            summary.append(dict(**tag,model=m,days=len(days),n=active.sum(),last=ds[days[-1]],brier=mse[mi],gain=1-mse[mi]/mse[0],auc=auc(lab[active],pred[mi,:,:,j][active])))
                        for ctrl,full in [('VRMZ','VRMZQ'),('base','VRMZQ')]+([('VRMZQ','VRMZQF')]if single else []):
                            i=mlist.index(ctrl);h=mlist.index(full);delta=loss[i]-loss[h]
                            joint.append(dict(**tag,base=ctrl,model=full,gain=1-mse[h]/mse[i],apart=1-loss[h,sep].mean()/loss[i,sep].mean(),non=sep.sum()))
                            if ph=='all'and (name=='all'and case in cost or single):
                                checks.append(dict(**tag,base=ctrl,model=full,**inference(days,delta)))
                        if case in cost:
                            from math import factorial
                            val=lambda m:1-mse[mlist.index(''.join(k for k in letters5 if k in m)or 'base')]/mse[0]
                            total=0
                            for key in letters5:
                                amount=0
                                for mm in all5:
                                    m=''if mm=='base'else mm
                                    if key not in m:amount+=(val(m+key)-val(m))*factorial(len(m))*factorial(4-len(m))/120
                                total+=amount;shap.append(dict(**tag,key=key,alone=val(key),added=val(letters5)-val(letters5.replace(key,'')),value=amount))
                            assert abs(total-val(letters5))<1.e-10
            if case=='main'and H==21:
                for j,name in enumerate(names[:3]):
                    for ph in phases:
                        for label,state in [('strong',[0]),('weak',[1]),('rise',[0,1,2]),('pull',[3,4,5]),('easing',[3]),('pressure',[4])]:
                            for large in [0,1]:
                                u=t[np.isin(states[t,j],state)&mask25(t,ph)&((Q0[t,j,0]>0)==large)]
                                if not len(u):continue
                                conditions.append(dict(market=name,phase=ph,state=label,high=large,n=len(u),non=len(disjoint(u,21)),up=mean(y[u,j,0]),bear=mean(y[u,j,1]),repair=mean(y[u,j,2]),ret=mean(path[u,j,0]),low=mean(path[u,j,1])))
        print(case,flush=True)
    for scenario in set((r['case'],r['base'])for r in checks):holm([r for r in checks if (r['case'],r['base'])==scenario])
    for task in tasks:
        r0=[r for r in joint if r['market']=='all'and r['base']=='VRMZ'and r['task']==task]
        g=[r for r in r0 if r['case']in cost];ctrl=[r for r in r0 if r['case']not in cost and r['phase']=='all']
        tests=[r for r in checks if r['task']==task and r['base']=='VRMZ'and r['case']in cost]
        evidence.append(dict(task=task,both=int(all(r['gain']>0 for r in g)),apart=int(all(r['apart']>0 for r in g)),controls=int(all(r['gain']>0 for r in ctrl)),drop=int(all((r['drop3']or 0)>0 for r in tests)),holm=int(all(r['adjusted']<.05 and r['p126']<.05 for r in tests))))
    for r in evidence:r['passed']=int(all(r[k]for k in ['both','apart','controls','drop','holm']))
    store(T/'core.npz',**out)
    for k,r in [('coverage',meta),('scores',summary),('joint',joint),('marginal',shap),('tests',checks),('conditions',conditions),('gates',evidence)]:rowsave(T,k+'.csv',r)
    finish(T,dict(forward=0,passed=sum(r['passed']for r in evidence)));print(verified(T))
if __name__=='__main__':run()
