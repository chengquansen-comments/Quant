"""WX23F. Same information, same test dates, different training cohorts."""
from .z8_wx23_fixed import *
def configF():
    p=read_json(high23/'protocol.json')
    p.update(strategy_id='Z8.WX23F-review',strategy_version='1.0.0',data_visibility=dict(source={q.name:verified(q)for q in [base22,events22,arch23,pre23,test23,origin23,near23,high23]},code=digest(Path(__file__))),
       variants={'Z8.WX23F-'+k+'@1.0.0':k for k in ['all','high','compact','gain','baseline','full']})
    p['parameters'].update(testF='WX23E同时改变了训练时点和模型复杂度。统一预热126期，每次从第504期按126期扩窗外推，目标只用下一收盘之后五期。分别在全日或仅组合新高日训练，在完全相同的新高日、非新高日各自评估简化风险对照、风险加近21期V7净对数贡献、WX23B强基准与完整组。额外复算只用新高且28期预热的上轮并核回原始误差。按全期、入篮前后两段列出。使用63期自然分块而非逐日增益，补充最大正块与前三块集中度、有效正块、负向贡献。只作反证，不能据此倒推交易。')
    p['scoring']='风险识别研究，不创建策略净值。WX23B原门槛不变。WX23E若三个最大贡献块撤回不通过，或优势只相对弱基准，禁止宣称稳定。'
    return p
def profiles23(t,delta,base):
    block=np.where(t<982,(t-504)//63,100+(t-982)//63);k=np.unique(block)
    impact=np.array([delta[block==j].sum()for j in k]);d0=np.array([base[block==j].sum()for j in k])
    pos=impact.clip(min=0);order=np.argsort(-impact,kind='stable')
    def omit(n):return ratio(impact[order[n:]].sum(),d0[order[n:]].sum())if len(order)>n else None
    return dict(blocks=len(k),positive=(pos>0).sum(),gains=pos.sum(),negative=impact.clip(max=0).sum(),best=ratio(pos.max(),pos.sum()),
      top3=ratio(pos[order[:3]].sum(),pos.sum()),effective=ratio(pos.sum()**2,pos@pos),drop1=omit(1),drop3=omit(3))
def run():
    end23.mkdir(exist_ok=True);freeze(end23,configF());print('sealed',flush=True)
    comp=[];groups=[];gate=[];blocklist=[]
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));P,legs,N=paths23(z);ds=z['dates']
        with np.load(pre23/(c+'.npz'))as a:
            x=a['x0'];y=a['y0']
        hot=N>=np.maximum.accumulate(N)-1.e-12
        X=np.column_stack([x,np.r_[np.zeros(21),P[21:]-P[:-21]]])
        C=[0,1,2,4];models=dict(risk=C,gain=C+[x.shape[1]],baseline=short23,full=sets23['joint'])
        u=np.arange(len(y));valid=(u>=126)&~((u<982)&(u+6>982))
        for train in ['all','high']:
            a=np.full((len(models),*y.shape),np.nan)
            for cut in range(504,len(y),126):
                tr=u[valid&(u+6<cut)&(hot[u]if train=='high'else True)]
                te=u[valid&(u>=cut)&(u<cut+126)]
                if len(te):
                    for j,cols in enumerate(models.values()):a[j,te]=forecast23(X,y,te,tr,cols)
            if train=='all':
                with np.load(test23/(c+'.npz'))as q:
                    np.testing.assert_allclose(a[2:],q['p0'][[1,5]],atol=1.e-10,equal_nan=True)
            for ph,l,r in spans:
                for test in ['all','high','other']:
                    ti=u[valid&(u>=max(l,504))&(u+6<=r)]
                    t=ti if test=='all'else ti[hot[ti]==(test=='high')]
                    assert len(t) and np.isfinite(a[:,t]).all()
                    loss=(a[:,t]-y[t])**2;ms=loss.mean(1)
                    for j,model in enumerate(models):
                        tag=dict(cost=c,phase=ph,train=train,test=test,model=model,days=len(t))
                        comp.append(dict(**tag,error=ms[j,0],book=ms[j,1],returnErr=ms[j,3],
                         vsRisk=1-ms[j,0]/ms[0,0],vsBaseline=1-ms[j,0]/ms[2,0],bookVsRisk=1-ms[j,1]/ms[0,1]))
                        if j==1:
                            for idx,name in [(0,'risk'),(2,'baseline')]:
                                delta=loss[idx,:,0]-loss[j,:,0]
                                groups.append(dict(**tag,control=name,**profiles23(t,delta,loss[idx,:,0])))
        A=[r for r in data(high23,'forecasts')if r['cost']==c]
        t=np.array([int(r['i'])for r in A]);base=np.array([(float(r['risk'])-float(r['observed']))**2 for r in A]);delta=np.array([float(r['delta'])for r in A])
        for ph,l,h in spans:
            take=(t>=l)&(t+6<=h);q=t[take];d=delta[take];b=base[take]
            adj=profiles23(q,d,b);key=dict(cost=c,phase=ph,train='high28',test='high',model='gain',days=len(q),control='risk')
            groups.append(dict(**key,**adj))
            e=next(r for r in data(high23,'bands')if r['cost']==c and r['phase']==ph)
            np.testing.assert_allclose([d.sum()/b.sum(),adj['drop1'],adj['drop3']],[float(e[i])for i in ['loss','drop1','drop3']])
            if ph=='all':
                block=np.where(q<982,(q-504)//63,100+(q-982)//63)
                for k in np.unique(block):
                    ids=q[block==k];blocklist.append(dict(cost=c,cluster=k,first=ds[ids[0]],last=ds[ids[-1]],n=len(ids),delta=d[block==k].sum(),ref=b[block==k].sum()))
        scores=[r for r in data(test23,'scores')if r['cost']==c and r['model']=='joint'and r['apart']=='0'and r['phase']=='all']
        primary=next(r for r in scores if r['q']=='0')
        for item,x0,passed in [('primary',float(primary['improvement']),float(primary['improvement'])>0),('book',float(primary['bookBetter']),float(primary['bookBetter'])>=0),
                             ('sensitivity',sum(float(r['improvement'])>0 for r in scores[1:])/9,sum(float(r['improvement'])>0 for r in scores[1:])>=7),
                             ('rareDrop3',adj['drop3'],adj['drop3']>0)]:
            if item=='rareDrop3':
                x0=next(row['drop3']for row in groups if row['cost']==c and row['train']=='high28'and row['phase']=='all');passed=x0>0
            gate.append(dict(cost=c,item=item,result=x0,status='pass'if passed else 'fail'))
        for k in ['new_nav','PBO','DSR','matched_exposure','future']:gate.append(dict(cost=c,item=k,result=None,status='not_tested'))
    for n,b in [('paired',comp),('concentration',groups),('groups',blocklist),('gates',gate)]:rowsave(end23,n+'.csv',b)
    finish(end23,dict(forward=0,orders=False,qualified=False,candidates=[],comparisons=len(comp)));print(verified(end23))
if __name__=='__main__':run()
