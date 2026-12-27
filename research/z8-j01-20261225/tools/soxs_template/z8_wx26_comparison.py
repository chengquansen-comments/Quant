"""WX26. Incremental evidence for four indicator families under the WX25 clock."""
from .z8_wx25_episodes import *
from itertools import combinations
P=R/'z8-wx26-comparison_20261227'
Q=R/'z8-wx26-review_20261227'
letters='VRMZ'
family=[''.join(k)or 'base'for m in range(5)for k in combinations(letters,m)]
grid=[(21,14,12,26,9,21),(16,11,10,21,7,16),(26,18,15,32,11,26)]
tasks=list(words)+['延续','反转','修复']
def config26():
    p=read_json(F25/'protocol.json')
    p.update(strategy_id='Z8.WX26-comparison',strategy_version='1.0.0',variants={'Z8.WX26-'+m+'@1.0.0':m for m in family},
      data_visibility=dict(source={q.name:verified(q)for q in [A25,C25,F25]},scripts={q.name:digest(q)for q in [Path(__file__),Path(__file__).with_name('z8_wx25_flow.py'),Path(__file__).with_name('z8_wx25_paths.py')]}))
    p['parameters']=dict(grid=grid,objectives=tasks,groups=letters,
      question='价格信号能否识别五行功能、上涨后续与回调结果？方向性波动、RSI、MACD和偏离度各自增加多少信息，联合后是否只是重复计量？不预设信号符号，不用固定超买阈值。',
      indicators='V为21期正负半波动差除和及其5期变化。总振幅单列为控制。R为合成指数价格涨跌Wilder RSI14及5期变化。M为指数价格EMA12与26的差及该差减9期信号线，两者除现价。Z为对数价格21期含当前的总体标准分和5期变化。每族两列，标准化只看训练集。低高周期整组扰动。滚动简单涨跌和版RSI与效率的恒等式另验证。',
      controls='对照一为仓别、已知名义、5/21/63累计收益和五项过去5期功能，不含波动。主对照二为WX25的仓别、名义、5/21/63/252标准化动量、总波动、距高及五项过去5期功能。完整16种子集的逐项加入和移除，平均边际按全部排列的Shapley分配。另将主对照去掉总波动列但保留标准化动量作辅助检查。',
      targets='WX25的水木火土金功能用t+1收盘以后5个完整共同期。市场沿用WX25，63期向上时按5期正负取上涨与回调全部样本，延续为21期上界先达且守正，反转为下界先于收复且期末负，修复为先回到已知21期高点且期末正。对照使用WX25旺火、虚火、缓和、加压限定子集。三市场按日等权，另列双核心和各市场。压力成本、固定三币和老四资产、延后一期、近504期训练及参数邻域。只替换行情，原持仓不变。',
      fit='第252期开始积累训练，504期起每126期扩窗，严格排除尚未成熟标签及跨期样本。固定岭0.20，标准化裁至±4。训练使用所有成熟市场行，按状态评估。五行与价格分别评价。两阶段、逐期非重叠、删除最好三组、63和126期成组符号翻转，主检验8个结果乘15个子集Holm校正。区分信号方向与实际交易，成本不作独立行情。')
    p['scoring']='唯一联合主张为四组一起对强对照的Brier下降。要求主压两段均正、去重和去前三块均正，双邻域、延迟、滚动和篮子同向，120项校正p与126期块p均低于0.05。单项或局部改善只作观察。无新策略、交易或独立前瞻。'
    return p
def ema(x,n,wilder=False):
    a=1/n if wilder else 2/(1+n);out=np.empty_like(x)
    out[0]=x[0]
    for i in range(1,len(x)):
        out[i]=x[:n].mean(0)if wilder and i==n-1 else out[i-1]+a*(x[i]-out[i-1])
    return out
def lag5(x):return np.r_[np.full_like(x[:5],np.nan),x[5:]-x[:-5]]
def indicators(p,g):
    l,r,f,s,h,n=grid[g];price=np.exp(p);delta=np.diff(price,axis=0)
    pos=ema(delta.clip(min=0),r,True);neg=ema((-delta).clip(min=0),r,True)
    rs=np.vstack([np.full_like(p[:1],np.nan),50+50*div(pos-neg,pos+neg)])
    mac=ema(price,f)-ema(price,s);hist=mac-ema(mac,h)
    z=np.full_like(p,np.nan)
    q=np.lib.stride_tricks.sliding_window_view(p,n,axis=0)
    z[n-1:]=div(p[n-1:]-q.mean(-1),q.std(-1))
    b=moves(p,l)[:,:,3]
    return np.stack([b,lag5(b),rs,lag5(rs),mac/price,hist/price,z,lag5(z)],2)
def ranks(a):
    v=np.sort(a);return (np.searchsorted(v,a,'left')+np.searchsorted(v,a,'right'))/2
def score26(X,Y,indices,folds):
    return np.concatenate([fit25(X[:,:,indices],Y,tr,te)[0]for tr,te in folds])
def run():
    P.mkdir(exist_ok=True);freeze(P,config26());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];n=len(ds);px=O['px']
    signals=[indicators(px,g)for g in range(3)]
    for g,a in enumerate(signals):
        for last in [505,982,1200]:
            np.testing.assert_allclose(a[:last],indicators(px[:last],g),equal_nan=True)
    np.testing.assert_allclose(signals[0][252:,:,0],O['v21'][252:,:,3])
    r=np.lib.stride_tricks.sliding_window_view(np.diff(px,axis=0),21,axis=0)
    np.testing.assert_allclose(2*div(r.clip(min=0).sum(-1),abs(r).sum(-1))-1,O['v21'][21:,:,4],atol=1.e-12)
    corr=[];scores=[];preds={};tests=[];foldlog=[];marg=[];conditional=[]
    for j,name in enumerate(names[:3]):
        for ph,l,h in spans:
            u=np.arange(max(l,504),h)
            A=np.c_[signals[0][u,j,::2],signals[0][u,j,5],O['v21'][u,j,2],O['v21'][u,j,4]]
            C=np.corrcoef(np.stack([ranks(x)for x in A.T]))
            tag=['V','R','M','Z','hist','vol','eff']
            for i,k in combinations(range(7),2):corr.append(dict(market=name,phase=ph,one=tag[i],two=tag[k],rho=C[i,k]))
    for case in ['main','stress','simple','lo','hi','late','fixed','rolling','noVol']:
        c='stress'if case=='stress'else 'main';q=5 if case=='late'else 0
        ids=[3,1,4]if case=='fixed'else [0,1,2]
        states,y,path,_,gap=tag25(O,q,ids)
        base=features25(O,c,ids)
        if case=='simple':base=np.concatenate([base[:,:,:4],np.stack([O['v'+str(t)][:,ids,7]for t in (5,21,63)],2)],2)
        elif case=='noVol':base=base[:,:,[0,1,2,3,4,6,8,10]]
        else:base=np.concatenate([base,gap[:,:,None]],2)
        base=np.concatenate([base,O[c+'5'][:,:,:5]],2)
        k=base.shape[2];sig=signals[{'lo':1,'hi':2}.get(case,0)][:,ids]
        X=np.concatenate([base,sig],2)
        models=family if case in ['main','stress']else ['base','V','R','M','Z','RMZ','VRMZ']
        for H in [5,21]:
            delay=2 if q else 1
            Y=O[c+'5'][H+delay:,:,:5] if H==5 else y[:,:,:3]
            folds=[]
            for tr,te in folds25(n,H,delay):
                if case=='rolling':tr=tr[tr>=504+((te[0]-504)//126)*126-504]
                assert tr[-1]+H+delay<te[0]
                folds.append((tr,te));foldlog.append(dict(case=case,H=H,start=tr[0],last=tr[-1],mature=tr[-1]+H+delay,first=te[0],end=te[-1]))
            t=np.concatenate([te for tr,te in folds])
            A=np.stack([score26(X,Y,list(range(k))+[k+u for u in range(8)if letters[u//2]in m],folds)for m in models])
            assert np.isfinite(A).all()
            if case in ['main','stress']:
                preds[case+str(H)]=A;preds['t'+str(H)]=t;preds[case+'y'+str(H)]=Y[t]
            for col in range(Y.shape[-1]):
                task=tasks[col+(5 if H==21 else 0)]
                label=Y[t,:,col];err=(A[:,:,:,col]-label)**2
                ok=np.ones_like(label,bool)if H==5 else np.isin(states[t],[0,1,2]if col==0 else [3,4,5])
                for market in (['all','core','crypto','v7','third','strict']if case=='main'else ['all']):
                    if market=='strict'and H==5:continue
                    group=ok.copy()
                    if market=='core':group[:,2]=False
                    if market in names[:3]:group[:,np.arange(3)!=names.index(market)]=False
                    if market=='strict':group&=np.isin(states[t],[0,1]if col==0 else [3,4])
                    for ph in phases:
                        use=group&mask25(t,ph)[:,None];w=use.sum(1);i=w>0
                        if not i.any():continue
                        values=(err[:,i]*use[i]).sum(2)/w[i]
                        mse=values.mean(1);days=t[i];sep=np.isin(days,disjoint(days,H))
                        tag=dict(case=case,market=market,phase=ph,task=task)
                        for mi,m in enumerate(models):
                            scores.append(dict(**tag,model=m,n=len(days),count=use.sum(),apart=int(sep.sum()),rate=mean(label[use]),brier=mse[mi],gain=1-mse[mi]/mse[0],non=1-values[mi,sep].mean()/values[0,sep].mean(),auc=auc(label[use],A[mi,:,:,col][use])))
                            if mi and case in ['main','stress']and market=='all'and ph=='all':
                                tests.append(dict(case=case,task=task,model=m,**inference(days,values[0]-values[mi])))
                        if len(models)==16:
                            from math import factorial
                            val=lambda a:1-mse[models.index(''.join(k0 for k0 in letters if k0 in a)or 'base')]/mse[0]
                            total=0
                            for key in letters:
                                gain=0
                                for m in models:
                                    a=''if m=='base'else m
                                    if key in a:continue
                                    gain+=(val(a+key)-val(a))*factorial(len(a))*factorial(3-len(a))/24
                                total+=gain
                                marg.append(dict(**tag,component=key,alone=val(key),last=val(letters)-val(letters.replace(key,'')),shapley=gain))
                            assert abs(total-val(letters))<1.e-10
        print(case,flush=True)
    for c in cost:holm([r for r in tests if r['case']==c])
    gates=[]
    for task in tasks:
        for model in family[1:]:
            m=[r for r in scores if r['market']=='all'and r['model']==model and r['task']==task]
            g=[r for r in m if r['case']in cost]
            controls=[r for r in m if r['case']in ('lo','hi','late','fixed','rolling')and r['phase']=='all']
            z=[r for r in tests if r['task']==task and r['model']==model]
            gates.append(dict(task=task,model=model,both=int(all(r['gain']>0 for r in g)),apart=int(all(r['non']>0 for r in g)),drop=int(all((r['drop3']or 0)>0 for r in z)),correction=int(all(r['adjusted']<.05 and r['p126']<.05 for r in z)),controls=int(all(r['gain']>0 for r in controls))if controls else None))
    for r in gates:r['passed']=int(all(r[k]for k in ['both','apart','drop','correction','controls']))
    store(P/'predictions.npz',features=signals[0],**preds)
    for k,v in [('correlation',corr),('scores',scores),('inference',tests),('marginal',marg),('folds',foldlog),('gates',gates)]:rowsave(P,k+'.csv',v)
    finish(P,dict(forward=0,passed=sum(r['passed']for r in gates)));print(verified(P))
if __name__=='__main__':run()
