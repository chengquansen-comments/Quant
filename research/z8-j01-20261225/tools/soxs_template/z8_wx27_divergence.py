"""WX27E. Is the apparent sign divergence just a shorter fixed lookback?"""
from .z8_wx27_audit import *
turn27=folder27('wx27-divergence')
def configX():
    p=read_json(end27/'protocol.json')
    p.update(strategy_id='Z8.WX27E-divergence',strategy_version='1.0.0',variants={'Z8.WX27E-'+s+'@1.0.0':s for s in ['joint','daily','horizon','fixed','overlap']},
        data_visibility=dict(source=verified(end27),clock=verified(raw27),script=digest(Path(__file__))))
    p['parameters'].update(divergence='事后反证。仅高位放量且上一等额段正，固定5共同期未跌。比较当前等额转负和未转负。原生近1至4日价格方向、同日按各腿等额段实际长度四舍五入取整日价格作负对照。按同等日期、合并两组后每市场21期间隔、只留同向连续预警首日报、按市场分别留每种状态的连通窗口首日、相邻等额、逐年、延迟复核。按方向重复或独特列真实数量。额外检验保持主样本固定把每个原生成交日赋予相同权重，及保持主样本量时钟但排除边界日分割。未改变初始预设。')
    return p
def run():
    turn27.mkdir(exist_ok=True);freeze(turn27,configX());print('sealed',flush=True)
    O,meta=datasets();ds=O['dates'];z=dict(np.load(raw27/'state.npz'))
    legs=np.zeros((len(ds),10,7))
    for j,(x,v,q,b,end)in enumerate(meta.values()):
        i=np.flatnonzero(end>=63);t=end[i];span=z['legs'][i,j,3];vol=np.sqrt(np.mean((x[t[:,None]-np.arange(63)]-x[t[:,None]-np.arange(1,64)])**2,1)*5)
        for k,r in enumerate([1,2,3,4,5,np.maximum(1,np.rint(span)).astype(int),np.maximum(1,np.ceil(span)).astype(int)]):
            legs[i,j,k]=(x[t]-x[t-r])/vol
    direct=np.stack([legs[:,:3].mean(1),legs[:,4:6].mean(1),legs[:,6:].mean(1)],1)
    direct[982:,0]=legs[982:,:4].mean(1)
    np.testing.assert_allclose(direct[252:1293,:,4],z['money'][252:1293,:,9],atol=1.e-9)
    cases=[];results=[];tests=[];unique=[];annual=[];bydate=[]
    for mode,q in settings():
        if mode=='sell':continue
        ids,t,h,d,Y,path,masks,groups,S,gap=get27(O,z,mode,q)
        raw=(masks['run']|masks['stall']|masks['broken'])&(O['v5'][:,ids,7]>=0)
        sel={'equal':masks['broken']}
        if mode=='money'and q==0:
            sel.update({k:direct[:,:,j]<0 for j,k in enumerate(['one','two','three','four','five','nearest','ceil'])})
            sel['simple5']=raw&False
            sel['whole']=z['whole'][:,:,0]<0
            sel['units']=z['units'][:,:,0]<0
            for i,j in zip(*np.nonzero(raw[t])):
                u=t[i]
                cases.append(dict(market=names[j],phase=phase_name(u),day=ds[u],i=u,stop=ds[u+h+d],price5=O['v5'][u,j,7],days=z['money'][u,j,3],current=z['money'][u,j,0],previous=z['money'][u,j,1],down=Y[u,j,3],ret=path[u,j,0],log=O['mainpower'][u+h+d,j]-O['mainpower'][u+d,j],**{k:int(flag[u,j])for k,flag in sel.items()}))
        for label,ind in sel.items():
            for ph in phases:
                for scope,jj in [('crypto',[0]),('v7',[1]),('core',[0,1]),('all',[0,1,2]),('third',[2])]:
                    keep=raw[t]&np.isin(np.arange(3),jj)&mask25(t,ph)[:,None]
                    for sample in ['daily','spaced','entry','cluster']:
                        use=keep.copy()
                        if sample=='spaced':
                            for j in jj:use[:,j]&=np.isin(t,disjoint(t[use[:,j]],h))
                        if sample in ('entry','cluster'):
                            for j in jj:
                                for flag in [ind,~ind]:
                                    v=t[use[:,j]&flag[t,j]];drop=v[1:][np.diff(v)<=(1 if sample=='entry'else h)]
                                    use[np.isin(t,drop),j]=False
                        a=use&ind[t];b=use&~ind[t]
                        tag=dict(mode=mode,q=q,method=label,phase=ph,scope=scope,sample=sample)
                        if not use.any():continue
                        y=Y[t,:,3];r=path[t,:,0]
                        pnl=O['mainpower'][t+d+h]-O['mainpower'][t+d]
                        results.append(dict(**tag,n=a.sum(),ref=b.sum(),hits=y[a].sum(),other=y[b].sum(),rate=mean(y[a]),baseline=mean(y[b]),ret=mean(r[a]),control=mean(r[b]),pnl=mean(pnl[a]),refPnl=mean(pnl[b]),auc=auc(y[use],ind[t][use].astype(float))))
                        if sample!='daily'or q or mode!='money'or not (a.any()and b.any()):continue
                        if scope=='core'and ph=='all':
                            diff=((y-y[use].mean())*(a/a.sum()-b/b.sum())).sum(1);day=use.any(1)
                            tests.append(dict(**tag,**inference(t[day],diff[day])))
                            yrs=np.array([s[:4]for s in ds[t]])
                            for yr in np.unique(yrs):
                                f=yrs[:,None]!=yr;annual.append(dict(method=label,year=yr,n=(a&f).sum(),rate=mean(y[a&f]),base=mean(y[b&f])))
                        if scope=='core':
                            for g in [0,1]:
                                for v0 in [0,1]:
                                    pick=use&(ind[t]==g)&(masks['broken'][t]==v0)
                                    if pick.any():unique.append(dict(method=label,phase=ph,flag=g,equal=v0,n=pick.sum(),rate=mean(y[pick]),ret=mean(r[pick])))
    holm(tests)
    for k,r in [('daily',cases),('summary',results),('tests',tests),('year',annual),('unique',unique)]:rowsave(turn27,k+'.csv',r)
    finish(turn27,dict(n=len(cases),forward=0));print(verified(turn27))
if __name__=='__main__':run()
