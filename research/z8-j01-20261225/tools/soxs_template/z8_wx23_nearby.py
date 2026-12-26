"""WX23D. Can accumulated profit distinguish a dangerous high from other highs nearby?"""
from .z8_wx23_peaks import *
near23=research22('23-nearby')
def protoD():
    p=read_json(origin23/'protocol.json')
    p.update(strategy_id='Z8.WX23D-nearby',data_visibility=dict(source=verified(origin23),daily=verified(base22),code=digest(Path(__file__))),
        variants={'Z8.WX23D-'+k+'@1.0.0':k for k in ['near','cycle','lead','time','reject','opportunity']})
    p['parameters'].update(challenge='事后检验。首轮发现近21期V7累计净对数贡献对V7主导10%回撤有较高的全样本AUC。若只是高风险时期赚得多，不能区分同一段趋势里哪次新高真正危险。对每个风险新高只比较同段此前的正常新高，分别取过去21/63/126期和上次5%回撤后的连续新高段。每个事件等权。重叠对照、同一行情只做描述性检验，不拿新高日当作独立危机。',
        negative='完整历史与两段按连续净值新高，近14、21、28期累计利润、行业敞口、四腿正贡献分散度作对照。删除年份、对事件更换可比对照、时期内对新高标签作循环错位检验。仅对21期利润信号检验，每期枚举全部循环偏移并取两期笛卡尔积；三个周期、四组输入保守按12项校正。新高连续出现降低有效独立事件，旋转仅描述性。',
        fixed='在可见的每个新高都从t+1收盘起算后5和21期，不以之后再创新高重置。连续利润与后续最大下探、上涨、净增及前一日已知行业敞口的秩相关性，另将损失、上涨各自对利润较高起点的排序一致率作对照。用前一目标的行业敞口、V7预算、近21日行业波动及同向标识做事后偏秩相关，比较固定期限上下行是否不对称。剔除跨段、尾部不足与短预热窗口。'
    )
    return p
def pairA(x,y):
    return compare23(x,np.flatnonzero(y),np.flatnonzero(~y))
def statsD(x,y,n):
    visible=np.abs(y[:,None]-y[None,:])>1.e-12
    right=(x[:,None]-x[None,:])*(y[:,None]-y[None,:])
    return mean((right[visible]>0)+.5*(right[visible]==0))
def run():
    near23.mkdir(exist_ok=True);freeze(near23,protoD());print('sealed',flush=True)
    obs=data(origin23,'highs')
    local=[];summary=[];perms=[];cuts=[];points=[];economy=[]
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));P,legs,Y=paths23(z);ds=z['dates']
        dd=1-np.exp(Y-np.maximum.accumulate(Y))
        O=dict(np.load(source/'features.npz'));px=O['px'][:,1]
        vol=np.r_[np.zeros(21),np.lib.stride_tricks.sliding_window_view(np.diff(px),21).std(1,ddof=1)]
        for L in [21,14,28]:
            records=[r for r in obs if r['cost']==c and r['L']==str(L)and r['cut']=='10']
            idx=np.array([int(r['i'])for r in records]);bad=np.array([r['driver']=='semi'for r in records])
            values={k:np.array([float(r[k])for r in records])for k in ['positive','sector','byLeg','byPosition']}
            for j in np.flatnonzero(bad):
                day=idx[j];ph=phase_name(day);start=0 if day<982 else 982
                last=np.flatnonzero(dd[:day]>=.05)
                for key,a in [('21',day-21),('63',day-63),('126',day-126),('cycle',last[-1]+1 if len(last)else 0)]:
                    prev=np.flatnonzero((idx>=max(a,start))&(idx<day)&~bad)
                    row=dict(cost=c,L=L,window=key,day=ds[day],phase=ph,n=len(prev),prev=ds[idx[prev[-1]]]if len(prev)else None)
                    for k,x in values.items():
                        row[k]=mean((x[j]>x[prev])+.5*(x[j]==x[prev]))
                        row[k+'Last']=float(x[j]>x[prev[-1]])+.5*float(x[j]==x[prev[-1]]) if len(prev)else None
                    local.append(row)
            for ph,l,r in spans:
                valid=(idx>=l)&(idx<r)
                f=dict(cost=c,L=L,phase=ph);s=values['positive'][valid];y=bad[valid];t=idx[valid]
                for h in ['21','63','126','cycle']:
                    a=[q for q in local if q['window']==h and q['cost']==c and q['L']==L and(ph=='all'or q['phase']==ph)and q['n']>0]
                    summary.append(dict(**f,window=h,events=int(y.sum()),covered=len(a),**{name:mean([q[name]for q in a])for k in values for name in [k,k+'Last']}))
                if L!=21:continue
                auc0=pairA(s,y);units=rank23(s)*len(s)-.5
                # AUC via sum of midranks (zero based); circular shifts preserve positives per regime.
                pools=[]
                for seg in [t<982,t>=982]:
                    if not seg.any():continue
                    pools.append(np.array([np.roll(y[seg],shift)@units[seg] for shift in range(int(seg.sum()))]))
                prob=pools[0]if len(pools)==1 else (pools[0][:,None]+pools[1][None,:]).ravel()
                m=int(y.sum());null=(prob-m*(m-1)/2)/(m*(len(t)-m))
                assert abs(null[0]-auc0)<1.e-9
                p=np.mean(null>=auc0-1.e-10)
                perms.append(dict(**f,auc=auc0,n=len(null),med=np.median(null),hi=np.quantile(null,.95),p=p,adj=min(1.,12*p)))
                yrs=np.array([q[:4]for q in ds[t]])
                for yr in np.unique(yrs):
                    u=yrs!=yr
                    if not u.any():continue
                    cuts.append(dict(**f,year=yr,n=u.sum(),events=y[u].sum(),auc=pairA(s[u],y[u])))
                for H in [5,21]:
                    u=(t+H+1<=r)&~((t<982)&(t+1+H>982));v=t[u];xx=s[u]
                    a=P[v[:,None]+np.arange(1,H+2)]-P[v+1,None]
                    j=Y[v[:,None]+np.arange(1,H+2)]-Y[v+1,None]
                    controls=np.column_stack([np.ones(len(v)),rank23(z['sector'][v-1]),rank23(z['budget'][v-1]),rank23(vol[v]),z['both'][v-1]])
                    def residual(x):
                        y=rank23(x);return y-controls@np.linalg.lstsq(controls,y,rcond=None)[0]
                    fields=dict(loss=-a.min(1),upside=a.max(1),end=a[:,-1],overall=-j.min(1),book=j[:,-1])
                    for key,val in fields.items():
                        economy.append(dict(**f,H=H,n=len(v),metric=key,ordinal=statsD(xx,val,len(v)),rho=np.corrcoef(rank23(xx),rank23(val))[0,1],
                            partial=np.corrcoef(residual(xx),residual(val))[0,1],average=val.mean()))
                    if ph=='all':
                        for i,h0 in enumerate(v):points.append(dict(cost=c,H=H,i=h0,day=ds[h0],phase=phase_name(h0),gain=xx[i],exposure=z['sector'][h0-1],**{k:vv[i]for k,vv in fields.items()}))
    for k,g in [('nearby',local),('summary',summary),('rotate',perms),('exclude',cuts),('economy',economy),('points',points)]:rowsave(near23,k+'.csv',g)
    finish(near23,dict(rows=len(local),forward=0));print(verified(near23))
if __name__=='__main__':run()
