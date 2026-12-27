"""WX26D. Challenge taker-pressure effects with same-window price-only and per-asset controls."""
from .z8_wx26_review import *
bad=R/'z8-wx26-flow_20261227'
D=R/'z8-wx26-flow-r2_20261227'
def configD26():
    p=read_json(Q/'protocol.json')
    p.update(strategy_id='Z8.WX26D-flow-r2',strategy_version='1.0.1',variants={'Z8.WX26D-'+k+'@1.0.0':k for k in ['base','price','amount','flow','all','center','resid','position']},
       data_visibility=dict(failure=digest(bad/"failed_run.json"),source={q.name:verified(q)for q in [P,T,Q]},code=digest(Path(__file__))))
    p['parameters'].update(why='所有训练和测试均剔除982，因入篮首日缺少HYPE完整预热。事后反证。175个加密回调起点中170个为净主动卖出。检验是否仅是价格或长期成交偏向。各币以此前63个完整自然日的5日主动差均值为自身背景。此前对照为风险加MACD，再分别加同一原生5日净推进、相对量、主动差和响应、去背景后主动差和响应。将后二者对价格和量的线性部分用训练集投影剔除，复算增量。每折按过去成熟数据单独拟合，固定现金账户不变。',
       limits='在原生5期价量+风险+MACD对照上验证原始、去均值、正交化三种联合增量。每个成本、两段、总计；修复、反转、延续、回落后盈利。去年度、最强三块、非重叠敏感性。按主成本3种新增与4个任务校正。没有新交易规则。')
    return p
def flowsD(O):
    f=np.load(T/'core.npz');turn=f['turn'][:,:,0];imb=f['flow'][:,:,0]
    src=data(cash,'volume');raw=np.load(source/'features.npz');cuts=raw['cut']
    allx=np.full((len(cuts),4,6),np.nan)
    for j,name in enumerate(universe[5:9]):
        rows=[r for r in src if r['asset']==name];days=np.array([r['day']for r in rows])
        buy,vol,px=[np.array([float(r[k])for r in rows])for k in ['buy','volume','contract_close']]
        d=np.diff(np.log(px));flow=2*np.convolve(buy,np.ones(5),'valid')/np.convolve(vol,np.ones(5),'valid')-1
        for t in np.flatnonzero(np.isfinite(imb[:,j])):
            i=np.searchsorted(days,cuts[t,j],side='right')-1;h=i-4
            if h<63:continue
            g=flow[h];assert abs(imb[t,j]-g)<1.e-9
            z=g-flow[h-63:h].mean()
            ret=d[i-5:i].sum()/(d[i-63:i].std(ddof=1)*np.sqrt(5))
            a=np.exp(turn[t,j])/(1.+abs(ret))
            allx[t,j]=ret,turn[t,j],g,-g*abs(g)*a,z,-z*abs(z)*a
    a=allx[:,:3].mean(1);a[982:]=allx[982:].mean(1)
    assert np.flatnonzero(~np.isfinite(a[252:]).all(1)).tolist()==[730]
    return a
def run():
    if not (bad/'failed_run.json').exists():writer.write_frozen(bad/'failed_run.json',dict(error='HYPE入篮首日不足63个此前五日主动差。该日全部模型同时剔除，不补历史。',protocol_sha256=digest(bad/'protocol.json')))
    D.mkdir(exist_ok=True);freeze(D,configD26());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates'];n=len(ds);F=flowsD(O);s,y,price,_,gap=tag25(O,0,[0,1,2])
    splits=[(tr[tr!=982],te[te!=982])for tr,te in folds25(n,21,1)];t=np.concatenate([b for a,b in splits]);summary=[];inference0=[];details=[];years=[]
    for c in cost:
        x=np.c_[features25(O,c)[:,0],gap[:,0],O[c+'5'][:,0,:5],indicators(O['px'][:,:1],0)[:,0,4:6]]
        profit=O[c+'power'][22:,0]-O[c+'power'][1:-21,0]
        Y=np.c_[y[:,0,:3],profit>0][:,None,:]
        base=np.c_[x,F[:,:2]]
        arr=dict(base=x,price=np.c_[x,F[:,0]],amount=base,flow=np.c_[x,F[:,2:4]],all=np.c_[base,F[:,2:4]],center=np.c_[base,F[:,4:6]],resid=None)
        pred={}
        for label,z in arr.items():
            out=[]
            for tr,te in splits:
                if label=='resid':
                    design=np.c_[np.ones(n),base]
                    res=F[:,4:6]-design@np.linalg.lstsq(design[tr],F[tr,4:6],rcond=None)[0]
                    z=np.c_[base,res]
                out.append(fit25(z[:,None,:],Y,tr,te)[0][:,0])
            pred[label]=np.vstack(out)
        for task,k in [('修复',2),('延续',0),('反转',1),('跌后盈利',3)]:
            for ph in phases:
                flag=mask25(t,ph)&(s[t,0]<=2 if k==0 else np.isin(s[t,0],[3,4,5]));i=t[flag];obs=Y[i,0,k]
                sep=np.isin(i,disjoint(i,21));yrs=np.array([j[:4]for j in ds[i]])
                loss={q:(obs-v[flag,k])**2 for q,v in pred.items()}
                for model in arr:
                    a=loss['amount'];b=loss[model];tag=dict(cost=c,task=task,phase=ph,model=model)
                    summary.append(dict(**tag,n=len(i),non=sep.sum(),p=obs.mean(),err=b.mean(),delta=1-b.mean()/a.mean(),vsM=1-b.mean()/loss['base'].mean(),apart=1-b[sep].mean()/a[sep].mean(),auc=auc(obs,pred[model][flag,k])))
                    if ph=='all'and model in ['all','center','resid']:
                        inference0.append(dict(**tag,**inference(i,a-b)))
                        for yr in np.unique(yrs):
                            keep=yrs!=yr;years.append(dict(**tag,year=yr,gain=1-b[keep].mean()/a[keep].mean()))
                if c=='main'and ph=='all'and k==2:
                    for j,u in enumerate(i):details.append(dict(day=ds[u],phase=phase_name(u),outcome=obs[j],flow=F[u,2],center=F[u,4],relative=np.exp(F[u,1]),**{z:v[flag,k][j]for z,v in pred.items()if z not in ['flow','center']}))
    for c in cost:holm([r for r in inference0 if r['cost']==c])
    for name,r in [('scores',summary),('blocks',inference0),('forecasts',details),('year',years)]:rowsave(D,name+'.csv',r)
    finish(D,dict(forward=0,orders=False));print(verified(D))
if __name__=='__main__':run()
