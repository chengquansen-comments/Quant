"""WX20E. Did J01 still have vulnerable positions when the daily reversal was knowable?"""
from .z8_wx20_breaks import *
def spec5():
    p=read_json(turns20/'protocol.json')
    p.update(strategy_id='Z8.WX20E-research',data_visibility=dict(sources={v.name:verified(v)for v in [source,test,cases20,turns20,rolesdir,panel]},script=digest(Path(__file__))),
        variants={'Z8.WX20E-'+key+'@1.0.0':key for key in ['timing','inventory','repair','release']})
    p['parameters'].update(timing='在WX20D首报里核对J01是否已经减仓，再观察后续损益集中在哪一段。每个事件展示前一收盘、首报、下一收盘和第五收盘的名义，以及t+1至t+22的分仓对数贡献。期间是否出现过水、木、金，按上一轮账本定义。名义含估值漂移，分列实际净增减。日线恢复或周月转弱的次序仅事后标注，首报时不可见。各段贡献可加，跨事件重叠不可加。分别报告无敞口、后五期先净缩、未缩；以已确认的日线重新向上是否先于周月转弱作归因，非交易建议。')
    p['scoring']='若首报本身不稳、已有仓位不足或等待修复时市场普遍已经反弹，则不另加防守规则。不得用事后路径触发动作。发布当前所有失败方向、无前瞻样本。'
    return p
def run():
    final.mkdir(exist_ok=True);freeze(final,spec5());events=data(turns20,'events')
    O=dict(np.load(source/'features.npz'));ds=O['dates'];rows=[];sums=[]
    for c in cost:
        z=dict(np.load(rolesdir/(c+'.npz')))
        for e in events:
            if e['asset']not in universe[:3]:continue
            j=universe.index(e['asset']);t=int(e['i']);T=t+1;b=t+22;assert ds[t]==e['day']
            v=z['gross'][:,j];P=z['power'][:,j];px=O['px'][:,j];net=z['net'][:,j];flags=z['D'][:,j]
            ts=np.arange(t,b+1)
            a=P[T:b+1]-P[T];ret=px[T:b+1]-px[T]
            fix=t+int(e['fix'])if e['fix']else None;lost=t+int(e['spread'])if e['spread']else None
            first=min(fix or b,lost or b)
            low=int(np.argmin(a));lo=int(np.argmin(ret))
            def diff(k):return (net[t+k]-net[t])/size
            line=dict(cost=c,**{k:e[k]for k in ['asset','phase','i','day','k','first','non','fix','spread']},
                 rebound=float(e['rebound'])if e['rebound']else None,dayMove=np.expm1(px[t]-px[t-1]),nextMove=np.expm1(px[T]-px[t]),
                 ret=np.expm1(ret[-1]),pathLow=np.expm1(ret[lo]),old=v[t-1],now=v[t],one=v[T],five=v[t+5],zero=int(v[t]<=1.e-9),zero1=int(v[T]<=1.e-9),
                 cut1=int(diff(1)<-1.e-9),cut5=int(diff(5)<-1.e-9),add5=int(diff(5)>1.e-9),net1=diff(1),net5=diff(5),wood=int(flags[T:b+1,1].any()),water=int(flags[T:b+1,0].any()),
                 metal=int(flags[t,4]),fire=int(flags[t,2]),earth=int(flags[t,3]),legLow=a[low],leg=a[-1],early=P[first]-P[T],rest=P[b]-P[first],loss=int(a[-1]<-1.e-10),
                 before=P[t]-P[t-1],gap=P[T]-P[t],preFix=(P[fix]-P[T])if fix else None,postFix=(P[b]-P[fix])if fix else None,
                 preSpread=(P[lost]-P[T])if lost else None,postSpread=(P[b]-P[lost])if lost else None)
            assert abs(line['early']+line['rest']-line['leg'])<1.e-12
            rows.append(line)
    for (c,name,k),a in grouped(rows,'cost asset k').items():
        for ph,l,r in spans:
            sub=[v for v in a if l<=int(v['i']) and int(v['i'])+22<=r]
            for key,take in [('all',sub),('apart',[v for v in sub if int(v['non'])]),('repaired',[v for v in sub if v['fix']]),('empty',[v for v in sub if v['zero']]),('reduced',[v for v in sub if not v['zero'] and v['cut5']]),('other',[v for v in sub if not v['zero'] and not v['cut5']])]+[(tag,[v for v in sub if v['first']==tag])for tag in ['spread','repair','tie','open']]:
                if not take:continue
                def avg(metric):return mean([v[metric]for v in take if v[metric]is not None])
                sums.append(dict(cost=c,asset=name,k=k,phase=ph,kind=key,n=len(take),**{t:avg(t)for t in 'dayMove nextMove ret pathLow old now one five zero zero1 cut1 cut5 add5 net1 net5 wood water metal fire earth legLow leg early rest loss before gap preFix postFix preSpread postSpread rebound'.split()},
                    typical=quant([v['rebound']for v in take if v['rebound']is not None],.5)))
    rowsave(final,'timing.csv',rows);rowsave(final,'decomposition.csv',sums)
    finish(final,dict(events=len(rows),profiles=len(sums),new_strategy=False,candidates=[],orders_enabled=False,forward=0))
    print(verified(final))
if __name__=='__main__':run()
