"""WX20D. Distinguish slow-cycle breaks at first notice from repeated warnings."""
from .z8_wx20_phases import *
turns20=dest('breaks')
def spec4():
    p=read_json(cases20/'protocol.json')
    p.update(strategy_id='Z8.WX20D-breaks',data_visibility=dict(parent=verified(cases20),opportunity=verified(source),price=verified(cycle),third=verified(panel),script=digest(Path(__file__))),
        variants={'Z8.WX20D-'+key+'@1.0.0':key for key in ['notice','ongoing','first','regime','before','after','marginal']})
    p['parameters'].update(reason='WX20C事后发现加密DUU日的下行先达率偏高。假设长周期上行中日级破坏是风险扩散的第一步，短期反复触发可能夸大独立证据。风险边界按21期定，另用252期历史波动，避免低波动压缩人为降低门槛。主指标为先下行概率，绝非择时收益。',
       event='当日已完成的周月方向同向上，日线从上转下为首报，日线持续向下为重复，日向上作同期参照。分别对比同样日转下但高周期未同向向上；全体、按起点间隔至少21期、5/21/63期路径、延后一日，分段、替换三币和四老资产、1.5和2.5倍反证。另分当天J01近五期火和留存的土。事件后首次日线修复与周或月转弱记录谁先发生，平局另列，不按未来条件选起点。分21期最低前后及结束时收益。另去掉1/3个最差终值，检验是否少数事件驱动。',
       extra='反证诊断。以前两轮冻结的价格特征为基准，加入高周期同上、日向下、两者交叉、交叉首报四项再做历史时间外推；扩窗和逐类留出。另用5期已得正贡献及土分解，分主压，均在当前共同收盘取值。无监督选择参数，基准短趋势与新特征同窗同训练。')
    p['scoring']='后验机制不能用于晋升。须看跨期先下概率误差下降，分段、晚一期同向，非重叠首报仍支持，去三事件不依赖单个大跌，机会成本由首次修复时的已反弹幅度表征。单独当日方向不是卖出信号。'
    return p
def flags20(Z,j,k):
    d,w,m=[market(Z,[0,1,2,4,3][j],t,k)for t in 'DWM']
    up=(w==1)&(m==1);red=d==-1;notice=red&(np.roll(d,1)==1)
    return up,red,notice,d
def newlabel(O):
    a=O['x'][:,:5].copy()
    v=np.lib.stride_tricks.sliding_window_view(np.diff(O['px'][:,:5],axis=0),252,axis=0).std(2,ddof=1)
    a[252:,:,3]=np.log(v)
    return label(O['px'][:,:5],a,21,1,1.)
def event20(O,Z,j,k,grouped,events,sens):
    ds=O['dates'];px=O['px'][:,j];up,red,notice,d=flags20(Z,j,k)
    fire,earth=Z['D'][:,min(j,2)if j<3 else (0 if j==3 else 2),2:4].T
    for q in [1,6,0,2,5]if k==2. else [1]:
        h,lag,bound=variants20[q] if q!=6 else (21,1,1.)
        y=O['y'+str(q)][:,j];n=len(y)
        states={'UUU':up&~red,'DUU':up&red,'break':up&notice,'again':up&red&~notice,'otherBreak':(~up)&notice}
        if k==2. and j<3 and q==1:
            states.update(quiet=up&red&(fire==0),warm=up&red&(fire==1),lost=up&red&(earth==0),keep=up&red&(earth==1))
        for ph,l,r in spans:
            common=(np.arange(n)>=max(l,504))&(np.arange(n)+h+lag<=r)&np.isfinite(y[:,0])
            for key,f in states.items():
                ids=np.flatnonzero(common&f[:n])
                if not len(ids):continue
                for apart,t in enumerate([ids,disjoint(ids,h)]):
                    z=dict(q=q,k=k,asset=universe[j],phase=ph,event=key,apart=apart,n=len(t))
                    grouped.append(dict(**z,**describe(y[t])))
                    if k==2. and q==1:
                        for kill in [1,3]:
                            if len(t)<=kill:continue
                            ii=t[np.argsort(y[t,9],kind='stable')[kill:]]
                            sens.append(dict(**z,kill=kill,**describe(y[ii])))
                if ph!='all' or q!=1 or key!='break':continue
                for t in ids:
                    T=t+lag;end=T+h
                    def first(x):
                        i=np.flatnonzero(x[t+1:end+1])
                        return int(i[0]+t+1)if len(i)else end+1
                    fix=first(d==1);lost=first(~up);exitday=min(fix,lost)
                    reason='open'if exitday>end else ('tie'if fix==lost else 'repair'if fix<lost else 'spread')
                    bottom=T+int(np.argmin(px[T:end+1]));known=min(fix,end)
                    bounce=np.expm1(px[known]-np.min(px[T:known+1]))
                    events.append(dict(i=t,day=ds[t],phase=phase_name(t),asset=universe[j],k=k,fire=fire[t],earth=earth[t],first=reason,non=int(t in disjoint(ids,h)),
                        fix=int(fix-t)if fix<=end else None,spread=int(lost-t)if lost<=end else None,bottom=ds[bottom],lag=bottom-T,
                        rebound=bounce if fix<=end else None,toFix=np.expm1(px[fix]-px[T])if fix<=end else None,afterFix=np.expm1(px[end]-px[fix])if fix<=end else None,
                        **dict(zip(ynames,y[t]))))
def extra20(O,Z,c,scores,unc):
    # All features are observable by the decision, not after the trigger.
    a=[]
    for j in range(3):
        up,red,notice,d=flags20(Z,j,2.)
        a.append(np.column_stack([up,red,up&red,up&notice,Z['D'][:,j,2:4]]))
    X=np.concatenate([O['x'][:,:3,:4],np.stack(a,axis=1)],axis=2)
    for q in [1,5,6]:
        h,d,k=variants20[q] if q!=6 else (21,1,1.)
        y=O['y'+str(q)][:,:3,:2];n=len(y);xx=X[:n]
        for mode in ['exp','leave']:
            out=np.full((4,*y.shape),np.nan)
            for t in range(504,n,126):
                for omit in (range(3)if mode=='leave'else [-1]):
                    i,j=np.nonzero(np.isfinite(y[:,:,0]));train=(j!=omit)&(i+h+d<t);pick=(i>=t)&(i<t+126)&((j==omit)if omit>=0 else True)
                    ii=i[train];jj=j[train];it=i[pick];jt=j[pick]
                    if not len(it):continue
                    assert ii.max()+h+d<it.min()
                    for m,cols in enumerate([core,list(range(8)),core+[8,9],list(range(10))]):
                        out[m,it,jt]=fit(xx[ii,jj],y[ii,jj],xx[it,jt],weights(ii,jj),cols)
            loss=(out-y)**2
            for ph,l,r in spans:
                i=np.flatnonzero(np.isfinite(out[0,:,0,0])&(np.arange(n)>=l)&(np.arange(n)+h+d<=r))
                for j in [-1,0,1,2]:
                    tar='pool'if j<0 else universe[j]
                    v=loss[:,i].mean(2)if j<0 else loss[:,i,j]
                    for m,model in enumerate(['base','cycle','profit','both']):
                        z=dict(q=q,cost=c,mode=mode,phase=ph,asset=tar,model=model)
                        e=v[0]-v[m]
                        scores.append(dict(**z,up=v[m,:,0].mean(),lower=v[m,:,1].mean(),betterUp=e[:,0].mean(),betterDown=e[:,1].mean()))
                        if m and q==1 and mode=='exp'and c=='main'and j<1:
                            lo,hi=intervals(i,e[:,1],63);unc.append(dict(**z,delta=e[:,1].mean(),lo=lo,hi=hi))
def run():
    turns20.mkdir(exist_ok=True);freeze(turns20,spec4());print('sealed',flush=True)
    O=dict(np.load(source/'features.npz'));O['y6']=newlabel(O)
    out={k:[] for k in ['states','events','exclude','forecast','blocks']}
    for c in cost:
        z,a,b=inputs(c);z.update(dict(np.load(rolesdir/(c+'.npz'))))
        if c=='main':
            for j in range(5):
                for k in ks:event20(O,z,j,k,*list(out.values())[:3])
        extra20(O,z,c,out['forecast'],out['blocks'])
    for k,v in out.items():rowsave(turns20,k+'.csv',v)
    finish(turns20,dict(records={k:len(v)for k,v in out.items()},forward=0));print(verified(turns20))
if __name__=='__main__':run()
