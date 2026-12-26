"""Joint clock and realized path snapshots. Test transfer-like structures on predeclared regime cuts."""
from .z8_wx19_channel import *
snapshot=R/'z8-wx19-context_20261226'
def run():
    snapshot.mkdir(exist_ok=True)
    p=read_json(channels/'protocol.json')
    p.update(strategy_id='Z8.WX19-context',data_visibility=dict(panel=verified(rolesdir),source=verified(relay),code=digest(Path(__file__))))
    p['parameters'].update(style='只做诊断。每个接收仓另分已出现木、周月双强、周月双弱或分歧。火退及减仓兑现按期初接收仓激活状态和过去火分组；与当日同等接收条件下未触发的可比日对比。不给小样本排名。另对已完成期间首次进入三种方向组合分组记录可用起点，未来取五期木与二十一期贡献及价格空间。')
    p['scoring']='不挑选最优组合。观察其他仓的动作能否解释在自身方向和已有活动之外的差异。全部记录留作描述，后段样本有限。'
    freeze(snapshot,p)
    history=[];context=[];roll=[];detail=[]
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z);ds=z['ds'];n=len(ds)
        f,t=future_values(z,a,b)
        for j in range(3):
            for i in range(21,n):
                q=dict(cost=c,i=i,day=ds[i],sleeve=sleeves[j],phase=phase_name(i),gross=z['gross'][i,j],budget=z['capital'][i,j]/size,
                  log5=z['power'][i,j]-z['power'][i-5,j],log21=z['power'][i,j]-z['power'][i-21,j],pressure=z['pressure'][i],
                  next_five=float(f['increase'][i,j])if i+5<n and not i<982<i+5 else None,
                  next_credit=f['credit'][i,j]if i+21<n and not i<982<i+21 else None)
                for tf in periods:
                    mark=z[tf][i,j];at=z[tf+'i'][i];key=['crypto','semi','third'][j]
                    q[tf]=''.join(roles[p]for p in np.flatnonzero(mark>0)) if at>=0 else '缺'
                    q[tf+'_asof']=ds[at]if at>=0 else ''
                    q[tf+'_cut']=z[key+tf+'cut'][i]
                    q[tf+'_side']=int(z[key+tf+'2.0'][i,0])
                history.append(q)
        for j,k in pairs:
            w=market(z,k,'W');m=market(z,k,'M')
            up=np.r_[np.expm1(np.lib.stride_tricks.sliding_window_view(z['market'][:,k],22).max(1)-z['market'][:-21,k]),np.zeros(21)]
            down=np.r_[-np.expm1(np.lib.stride_tricks.sliding_window_view(z['market'][:,k],22).min(1)-z['market'][:-21,k]),np.zeros(21)]
            features='grow earn credit upside downside'.split()
            y=np.column_stack([f['increase'][:,k],f['profit'][:,k],f['credit'][:,k],up,down])
            for cause,(src,cond) in conditions(z,'D',j).items():
                if cause=='metal':continue
                for ph,l,h in spans:
                    ix=valid(z,'D',l,h)
                    for label,state0 in [('rising',w+m==2),('falling',w+m==-2),('split',w*m==-1),('sprout',z['D'][:,k,1]==1),('without',z['D'][:,k,1]==0)]:
                        x=ix[state0[ix]]
                        meta,yes,no=fair(x,src,cond,masks(z,k,'D'),y)
                        context.append(pack(dict(cost=c,cause=cause,phase=ph,source=sleeves[j],receiver=sleeves[k],state=label),meta,yes,no,features))
        # Calendar-only day-week-month as-of states. An independent W/M start appears once, never for all subsequent D bars.
        for j in range(3):
            v=np.stack([market(z,j,tf)for tf in periods],1)
            q=np.sign(v.sum(1))
            for ph,l,h in spans:
                ix=valid(z,'D',l,h)
                for mode in ['rising','falling','split']:
                    flag={'rising':(v==1).all(1),'falling':(v==-1).all(1),'split':(v.min(1)<0)&(v.max(1)>0)}[mode]
                    st=np.flatnonzero(flag&~np.r_[False,flag[:-1]])
                    sel=disjoint(np.intersect1d(st,ix),21)
                    roll.append(dict(cost=c,phase=ph,sleeve=sleeves[j],state=mode,n=len(sel),growth=mean(f['increase'][sel,j]),earning=mean(f['profit'][sel,j]),credit=mean(f['credit'][sel,j]),underlying=mean(f['asset'][sel,j])))
        # Outcome overlap is explicit in the main tables. This is a chronology-only direct non-overlap diagnostic for the two core signals.
        for typ,i0 in [('fire',2),('metal',4)]:
            count=(z['D'][:,:2,i0]==1).sum(1)
            for ph,l,h in spans:
                ix=valid(z,'D',max(l,126),h);eligible=ix[count[ix]>0]
                selected=disjoint(eligible,21)
                for mark in (1,2):
                    choose=selected[count[selected]==mark]
                    detail.append(dict(cost=c,phase=ph,case=typ,count=mark,n=len(choose),**{tag:mean(t[tag][choose])for tag in ['dd','peak','ultra','gain','netcash']}))
    for key,vals in [('history',history),('conditional',context),('first',roll),('joint',detail)]:rowsave(snapshot,key+'.csv',vals)
    finish(snapshot,dict(cells=len(context),forward=0));print(verified(snapshot))
if __name__=='__main__':run()
