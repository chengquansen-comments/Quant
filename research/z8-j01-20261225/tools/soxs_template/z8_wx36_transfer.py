"""WX37A. Purged historical transfer to a new family and a later time window."""
from .z8_wx36_structure import *
objectives=columns+['net','joint']
families37=['control','full']+['omit_'+k for k in columns]
def config37():
    p=read_json(A36/'protocol.json')
    p.update(strategy_id='Z8.WX37A-transfer',data_visibility=dict(source=verified(A36),ledger=verified(folder),clock=verified(study),code=digest(Path(__file__))),variants={'Z8.WX37A-'+k+'@1.0.0':k for k in families37})
    p['parameters'].update(transfer='在每个测试期，先把每个候选在此前同长度窗口的木火土金水与总名义、加密、V7、第三仓名义、换手、收益及峰值压力分别按两档较差值转成候选横截面中秩。风险控制不使用下一段数据。空缺阶段在预测中给居中值，另设缺失标志；不把无样本的未来岗位当失败。目标为下一段同项双成本均胜过J01。另测组合净收益、净收益为正且水下均方根和尾损不恶化的联合目标。',
       fit='每折只用以往所有已结束同宽度完整窗口对，训练标签不跨入篮。预测某一研究系列时，整个系列的历史行都不参与拟合。训练每期等权，同期家族各有一票。岭线性概率固定0.20，训练内标准化，裁至0到1。主检验126期、21/63、前端起点。末端、63和252、木火周期与仅主/压力、同阶段重复路径去重另列。单期先聚合各家族的误差，不把50个版本算50次。保留同家族参与训练作为敏感性。所有信号只用于确认职责，不触发订单。',
       direction='以完整模型减去某一行的模型为对照，五个主假设各验证一个同名功能。比较逐期Brier误差差异，对正改善做单侧精确符号检验并做五项Holm校正。同时与不含五行的模型比较。实际选择只在完整模型预测超过0.5时取首位，否则回到J01；对照为同一规则的非五行预测、上一段角色首位、上一段终值首位。选出功能后另核收益和联合保护。')
    p['scoring']='验证层次分开。稳定指导至少要求首尾两切法都较控制与删项模型改善、HYPE两段各自有改善、按功能推荐命中不少于60%且优于不含五行的对照、原主检验Holm校正小于0.05、两段各有至少四个独立126期。未满足列示具体不足，不改变正式策略。'
    return p
def split37(width,align):
    return [(a,b)for a,b in blocks(width,align)if a>=2*width]
def weighted(p,g,fold):
    w=np.zeros(len(p))
    for i in np.unique(fold):
        sel=fold==i;w[sel]=weights(g[sel])
    return w/w.sum()
def run():
    B37.mkdir(exist_ok=True);freeze(B37,config37());print('sealed',flush=True)
    Z,m,keys=get25();ds=Z['dates'];g=families(keys);keys=keys[1:];n=len(keys)
    @lru_cache(None)
    def panel(a,b,band):
        v=matrices(Z,m,a,b,band)
        q=measures(Z,m,a,b,21)
        return np.concatenate([v,np.stack([(q['peak'][Z['ref']]-q['peak']).reshape(2,n+1)[:,1:]],axis=-1)],axis=-1)
    def window(l,h,band,selected):
        x=panel(l,h,band)
        return x.min(0) if selected=='dual'else x[cost.index(selected)]
    def build(t,width,band,selected):
        x=window(t-width,t,band,selected);out=[]
        for v in x.T:
            known=np.isfinite(v);s=np.full(n,.5)
            if known.any():s[known]=mid(v[known])
            out.extend([s,(~known).astype(float)])
        return np.stack(out,1)
    def target(t,width,band,selected):
        y=window(t,t+width,band,selected)
        a=y[:,[0,1,2,3,4,9]]
        good=np.where(np.isfinite(a),(a>eps).astype(float),np.nan)
        return np.c_[good,((y[:,9]>eps)&(y[:,3]>=-eps)&(y[:,4]>=-eps)).astype(float)],y[:,9]
    records=[];gates=[];picks=[];predictions=[];folds=[];summary=[];missing=[]
    configs=[(126,'head',21,'dual','leave'),(126,'tail',21,'dual','leave'),(63,'head',21,'dual','leave'),(63,'tail',21,'dual','leave'),(252,'head',21,'dual','leave'),(252,'tail',21,'dual','leave')]+[(126,'head',b,c,f)for b,c,f in [(5,'dual','leave'),(42,'dual','leave'),(21,'main','leave'),(21,'stress','leave'),(21,'dual','seen'),(21,'dual','dedup')]]
    for width,align,band,selected,kind in configs:
        tag=dict(width=width,align=align,band=band,cost=selected,family=kind)
        primary=(width,align,band,selected,kind)==configs[0]
        for t,h in split37(width,align):
            past=[i for i in range(t-width,width-1,-width)if not i<982<i+width]
            if not past:continue
            assert max(past)+width<=t and h-t==width
            X=np.vstack([build(i,width,band,selected)for i in past]);x=build(t,width,band,selected)
            y=np.vstack([target(i,width,band,selected)[0]for i in past]);obs,net=target(t,width,band,selected)
            fold=np.repeat(past,n);fam=np.tile(g,len(past))
            present=window(t-width,t,band,selected)
            use=np.ones(n,bool)
            if kind=='dedup':
                _,ii=np.unique(np.round(present,10),axis=0,return_index=True);use[:]=False;use[ii]=True
            spec=dict(**tag,start=ds[t],end=ds[h],phase='pre'if t<982 else 'post')
            folds.append(dict(**spec,t=t,lastLabel=max(past)+width,blocks=len(past),count=use.sum()))
            for a,name in enumerate(objectives):
                valid=np.isfinite(obs[:,a])&use
                if not valid.any():
                    missing.append(dict(**spec,role=name));continue
                pp=np.full((len(families37),n),np.nan)
                for group in (['seen']if kind=='seen'else np.unique(g)):
                    tr=np.isfinite(y[:,a])&(fam!=group);te=(g==group)if kind!='seen'else use
                    if tr.sum()<2:continue
                    w=weighted(fold[tr],fam[tr],fold[tr])
                    for j,k in enumerate(families37):
                        cols=np.arange(x.shape[1])
                        if j==0:cols=cols[10:]
                        elif j>1:cols=np.delete(cols,[2*(j-2),2*(j-2)+1])
                        pp[j,te]=fit(X[tr][:,cols],y[tr,a],w,x[te][:,cols]).clip(0,1)
                if not np.all(np.isfinite(pp[:,valid])):
                    missing.append(dict(**spec,role=name));continue
                err=(pp[:,valid]-obs[valid,a])**2@weights(g[valid])
                if primary:
                    for i in np.flatnonzero(valid):
                        predictions.append(dict(**spec,role=name,key=keys[i],team=g[i],actual=obs[i,a],net=net[i],**dict(zip(families37,pp[:,i]))))
                records.append(dict(**spec,role=name,rate=weights(g[valid])@obs[valid,a],**dict(zip(families37,err))))
                for policy in ['full','control','previous','return']:
                    if policy in ['full','control']:
                        values=pp[int(policy=='full')];threshold=.5
                    else:
                        values=present[:,a if policy=='previous'and a<5 else 9];threshold=eps
                    value=np.where(use&np.isfinite(values),values,-np.inf);i=int(np.argmax(value));act=value[i]>threshold
                    # Only evaluate when the future metric is defined. The future never filters the pick.
                    picks.append(clean(dict(**spec,role=name,policy=policy,choice=keys[i]if act else j1,active=int(act),hit=obs[i,a]if act else 0.,net=np.expm1(net[i])if act else 0.,safe=obs[i,6]if act else 0.)))
        tests=[]
        for a,name in enumerate(objectives):
            rr=[r for r in records if all(r[k]==v for k,v in tag.items())and r['role']==name]
            if not rr:continue
            for ph in ['all','pre','post']:
                q=[r for r in rr if ph=='all'or ph==r['phase']]
                if not q:continue
                m0=np.array([[r[k]for k in families37]for r in q]);avg=m0.mean(0)
                metric='omit_'+name if a<5 else 'control'
                gap=np.array([r[metric]-r['full']for r in q]);nz=abs(gap)>1.e-12;win=(gap>1.e-12).sum()
                part=dict(**tag,role=name,phase=ph,n=len(q),wins=win,p=signprob(int(nz.sum()),int(win)),full=avg[1],base=avg[0],vsBase=1-avg[1]/max(avg[0],1e-12))
                for j,k in enumerate(columns):part[k]=1-avg[1]/max(avg[j+2],1.e-12)
                summary.append(part)
                if ph=='all'and a<5:tests.append(part)
        holm(tests);print(tag,flush=True)
    for r in summary:r.setdefault('adjusted',None)
    for name in columns:
        group=[r for r in summary if r['role']==name and r['width']==126 and r['band']==21 and r['family']=='leave'and r['cost']=='dual']
        tests=[r for r in picks if r['role']==name and r['width']==126 and r['band']==21 and r['family']=='leave'and r['cost']=='dual']
        def count(method,al):
            choices=[r for r in tests if r['policy']==method and r['align']==al]
            return sum(r['hit']or 0 for r in choices)
        z=dict(role=name,support=int(len(group)==6 and all(r['n']>=4 for r in group)),effect=int(all(r['vsBase']>0 and r[name]>0 for r in group)),
             choice=int(all(count('full',al)>count('control',al) and count('full',al)>=.6*sum(r['policy']=='full'and r['align']==al for r in tests)for al in ['head','tail'])),
             holm=int(next(r for r in group if r['phase']=='all'and r['align']=='head')['adjusted']<.05))
        z['passed']=int(all(z[k]for k in ['support','effect','choice','holm']));gates.append(z)
    for k,arr in [('blocks',records),('scores',summary),('choices',picks),('folds',folds),('predictions',predictions),('gates',gates),('missing',missing)]:
        if arr:rowsave(B37,k+'.csv',arr)
    finish(B37,dict(qualified=sum(r['passed']for r in gates),forward=0));print(verified(B37))
if __name__=='__main__':run()
