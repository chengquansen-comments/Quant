"""WX28D. Challenge the observed support effect against pure price, phase and time-cluster alternatives."""
from .z8_wx27_follow import *
first27=folder27('wx28-confirm')
extra27=folder27('wx28-confirm-r2')
def specX():
    p=read_json(report27/'protocol.json')
    p.update(strategy_id='Z8.WX28D-support-r2',strategy_version='1.0.1',variants={'Z8.WX28D-'+s+'@1.0.0':s for s in ['held','control','state','joint','high','low']},
     data_visibility=dict(failure=digest(first27/'failed_run.json'),parent=verified(report27),source=verified(raw27),code=digest(Path(__file__))))
    p['parameters'].update(support='追加反证。已知5期守低结果。t是双五期均跌的观察点。在t+3/5/7检查随后所有已完成共同收盘是否不低于截至t的最近5次收盘最低。以确认后的下一收盘执行假设起算至t+22，单列多迟1期。另用前10期最低或4/6等额、整日、三币、主动卖出量。先比较所有双跌、等额减速、加速及其他，再按每个市场首个起点间隔至少21期去重、21种固定起始偏移及删除贡献最大1/3个时间块。记录样本不足。所有成交量与判断仅用当时已知数据。原组合分仓贡献随原持仓动态变化，不当作实际可获利幅度。',
      forecasts='训练只用双五期下跌的已成熟结果，观察日更新已知风险基准。对照含仓别、动量波动、名义、五行、MACD、距低以及等待期表现；另加守低、减速与守低相互作用、等额与固定5日减速负对照。主任务为余下窗口收正与否，另列未来分仓贡献为正。按扩窗检验，训练和测试按原起点分段，未来标签到t+22。主成本三个市场合并4项增量各2个结果，63块配对校正，另列双核心及压力成本。若主要由局部时期或守低本身解释，不把等额减速当作可用的补仓信号。')
    return p
def run():
    if not (first27/'failed_run.json').exists():writer.write_frozen(first27/'failed_run.json',dict(protocol_sha256=digest(first27/'protocol.json'),error='五个行情序列与三个仓位的输入维度不一致，未拟合。仅保留三个主序列后按原协议复核。'))
    extra27.mkdir(exist_ok=True);freeze(extra27,specX());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];z=dict(np.load(raw27/'state.npz'));n=len(ds)
    results=[];records=[];tests=[];scores=[];shifts=[];gates=[]
    setups=[('money',5,5,1),('money',3,5,1),('money',7,5,1),('money',5,10,1),('money',5,5,2)]+[(m,5,5,1)for m in grids[1:]]
    for q,(mode,lag,L,d)in enumerate(setups):
        ids,t,h,_,Y,path,masks,groups,S,gap=get27(O,z,mode,0)
        p=O['px'][:,ids];v=z[mode]
        low=np.full_like(p,np.nan);low[L-1:]=np.lib.stride_tricks.sliding_window_view(p,L,axis=0).min(-1)
        wait=np.full_like(p,np.nan);wait[:-lag]=np.lib.stride_tricks.sliding_window_view(p[1:],lag,axis=0).min(-1)
        hold=wait>=low;valid=masks['absorb']|masks['relay']|masks['other']
        for c in (cost if not q else ['main']):
            P0=O[c+'power'];a=P0[t+22]-P0[t+lag+d]
            paths=np.expm1(p[t[:,None]+np.arange(lag+d,23)]-p[t+lag+d,None])
            mv=paths[:,-1];lo=paths.min(1);before=np.expm1(p[t+lag+d]-p[t+1])
            for state in ['all','absorb','relay','other']:
                gate=valid if state=='all'else masks[state]
                for scope,js in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1]),('third',[2])]:
                    if mode=='sell'and scope!='crypto':continue
                    if q and scope not in ('crypto','core'):continue
                    for ph in phases:
                        f=gate[t]&mask25(t,ph)[:,None]&np.isin(np.arange(3),js)
                        if not f.any():continue
                        for apart in [0,1]:
                            select=f.copy()
                            if apart:
                                for j in js:select[:,j]&=np.isin(t,disjoint(t[select[:,j]],21))
                            tag=dict(cost=c,q=q,mode=mode,lag=lag,L=L,d=d,state=state,scope=scope,phase=ph,apart=apart)
                            for bit in [0,1]:
                                use=select&(hold[t]==bit)
                                if use.any():
                                    results.append(dict(**tag,held=bit,n=use.sum(),win=mean(mv[use]>0),ret=mean(mv[use]),median=quant(mv[use],.5),low=mean(lo[use]),leg=mean(a[use]),already=mean(before[use])))
                            if q or apart or c!='main':continue
                            ix,j=np.nonzero(select);u=t[ix];side=hold[u,j];x=mv[ix,j]
                            if not(side.any()and (~side).any()):continue
                            block=np.where(u<982,(u-504)//63,100+(u-982)//63)
                            weight=(x-x.mean())*(side/side.sum()-(~side)/(~side).sum())
                            g=np.unique(block);order=g[np.argsort([-weight[block==k].sum()for k in g])]
                            for label,valid0 in [('each',u>=0),('drop1',~np.isin(block,order[:1])),('drop3',~np.isin(block,order[:3]))]+[('offset'+str(s),u%21==s)for s in range(21)]:
                                b0=valid0&side;b1=valid0&~side
                                if b0.any() and b1.any():shifts.append(dict(**tag,sample=label,n0=b0.sum(),n1=b1.sum(),blocks=len(np.unique(block[valid0])),advantage=mean(x[b0])-mean(x[b1])))
            if q:continue
            base=np.concatenate([features25(O,c),O[c+'5'][:,:,:5],v26.indicators(p,0)[:,:,[4,5]]],axis=2)
            r=np.arange(n-22)
            X=np.concatenate([base[r+lag],gap[r+lag,:,None],(p[r+lag]-p[r])[:,:,None],(p[r]-low[r])[:,:,None],
              O['v5'][r,:3,7:8],O['v5'][np.maximum(0,r-5),:3,7:8],v[r,:,6:7]],2)
            H=hold[r,:,None].astype(float);G=masks['absorb'][r,:,None].astype(float)
            Z=(O['v5'][r,:3,7:8]>O['v5'][np.maximum(0,r-5),:3,7:8]).astype(float)
            inputs0=[X,np.concatenate([X,H],2),np.concatenate([X,H,Z,H*Z],2),np.concatenate([X,H,G,H*G],2),np.concatenate([X,H,Z,H*Z,G,H*G],2)]
            y=np.stack([p[22:]>p[lag+d:len(p)-22+lag+d],P0[22:]>P0[lag+d:len(p)-22+lag+d]],2).astype(float)
            preds=np.full((len(inputs0),*y.shape),np.nan)
            for tr,te in folds25(n,21,1):
                ai,aj=np.nonzero(valid[tr]);bi,bj=np.nonzero(valid[te])
                if not len(bi):continue
                u=np.r_[tr[ai],te[bi]];j=np.r_[aj,bj];ii=np.arange(len(u))
                for m,xx in enumerate(inputs0):
                    preds[m,te[bi],bj]=fit25(xx[u,j][:,None,:],y[u,j][:,None,:],ii[:len(ai)],ii[len(ai):])[0][:,0]
            for scope,js in [('all',[0,1,2]),('core',[0,1]),('crypto',[0]),('v7',[1])]:
                for ph in phases:
                    sel=valid[t]&mask25(t,ph)[:,None]&np.isin(np.arange(3),js)
                    for ap in (0,1):
                        use=sel.copy()
                        if ap:
                            for j0 in js:use[:,j0]&=np.isin(t,disjoint(t[sel[:,j0]],21))
                        i,j=np.nonzero(use);u=t[i];dt,inverse=np.unique(u,return_inverse=True)
                        for m,label in enumerate(['market','pnl']):
                            err=(preds[:,u,j,m]-y[u,j,m])**2
                            assert np.isfinite(err).all()
                            e0=np.array([np.bincount(inverse,weights=b)/np.bincount(inverse)for b in err])
                            for k,(ref,full)in enumerate([(0,1),(1,2),(1,3),(2,4)]):
                                tag=dict(cost=c,scope=scope,phase=ph,apart=ap,task=label,ref=ref,full=full)
                                scores.append(dict(**tag,n=len(u),days=len(dt),gain=1-e0[full].mean()/e0[ref].mean()))
                                if ph=='all'and scope=='all'and ap==0:gates.append(dict(**tag,**inference(dt,e0[ref]-e0[full])))
    for c in cost:holm([r for r in gates if r['cost']==c])
    for k,a in [('support',results),('offset',shifts),('increment',scores),('gates',gates)]:rowsave(extra27,k+'.csv',a)
    finish(extra27,dict(forward=0,count=len(results)));print(verified(extra27))
if __name__=='__main__':run()
