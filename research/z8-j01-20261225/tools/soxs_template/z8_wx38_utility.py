"""WX39B. Set opportunity-cost boundaries, compare contextual guidance to realized interventions."""
from .z8_wx38_cycle import *
from .z8_wx35_decision import blocks as windows35
G=dest('wx39-test')
def protocolG():
    p=read_json(C/'protocol.json')
    p.update(strategy_id='Z8.WX39B-utility',data_visibility=dict(parent=verified(C),base=verified(B),code=digest(Path(__file__))))
    p['parameters'].update(bound='贡献按共同收益对数相加。措施在J01对照下跌日的净相对贡献是最多可用于弥补上涨损失的额度，不折算成下一日可以使用的资金。累计净收益不降，且最大日历回撤、最差5%损失及峰值压力不恶化为安全约束。按既有机制的主要指标也必须有改善。水为共同请求的退出及时率；木火按已知阶段的次期净对数贡献；土金按水下回撤均方根和尾损。另列等总名义净收益缩放归因。不得凭分段挑选交易方案。', 
      test='每个单独机制按此前全历史开关效果，按阶段汇总，取两成本均提高且较低者最高的阶段。木为解除原限制，基准为持续J49。下一完整窗口用独立从头回放的相同阶段干预比较同底座，另对比对四阶段等权平均的增量。没有正收益不开。主要为前端126期，改末端、252期、同阶段5/21和42/126归因只检验建议稳定程度。双底座、主压、未跨982期。干预时钟固定21/63，其余只作归因敏感性。每个完整时间窗按八个问题等权，双成本净胜和不伤代价分开计。选择次数不是独立行情样本。')
    return p
def action(c,a,bit,g):
    return dict(np.load(C/f'{c}-{a}-{bit}-{g}.npz'))
def run():
    G.mkdir(exist_ok=True);freeze(G,protocolG());print('sealed',flush=True)
    m=dict(np.load(study/'clock.npz'));dates=m['dates'].tolist()
    metrics=[];diagnosis=[];retest=[];out=[];bounds=[];individual=[];annual=[]
    for a in [0,4]:
        for bit in bits:
            off=a|2 if bit==1 else a;on=a if bit==1 else a|(1<<bit)
            tag=dict(anchor=label(a),role=names[bit],reference=label(off),switch=label(on))
            incr=[];book=[];j01=[];returns=[]
            for c in cost:
                batch=[read(c,off),read(c,on)]+[action(c,a,bit,g)for g in phases]
                z=stack(batch,m['dates']);book.append(z)
                lr=np.diff(np.log(z['nav']),axis=1);r=lr-lr[:1]
                incr.append(r);returns.append(lr);ref=read(c,0);j01.append(ref)
                for ph,l,h in spans:
                    measures=measure(z,m,l,h);base=funds.core.stats(batch[0],ref,l,h)
                    for u in range(1,6):
                        stage=tags[u-2]if u>1 else 'always'
                        x=batch[u];b=batch[0];v=funds.core.stats(x,ref,l,h)
                        change=dif(z,measures,0,u,l,h)
                        sl=slice(l,h);fall=lr[0,sl]<0;focus=m['mix21'][sl]==u-2 if u>1 else np.ones(h-l,bool)
                        delta=r[u,sl];up=delta[~fall].sum();down=delta[fall].sum()
                        risk=all(change[k]<=1.e-10 for k in ['peak','maxdd','es'])
                        metrics.append(dict(**tag,cost=c,phase=ph,stage=stage,**change,vsOwn=np.expm1(delta.sum()),vsJ=v['relative'],cagr=v['cagr'],calmar=v['calmar'],dd=v['dd'],n15=v['n15'],n20=v['n20'],
                          capture=v['capture'],primary=change[names[bit]],risk=int(risk),netPass=int(delta.sum()>1.e-10),dutyPass=int(change[names[bit]]>1.e-10),
                          full=int(risk and delta.sum()>1.e-10 and change[names[bit]]>1.e-10),inside=delta[focus].sum(),outside=delta[~focus].sum(),up=up,down=down,usable=max(0.,down),debit=max(0.,-up),
                          changed=int((abs(delta)>1.e-10).sum())))
                        if ph=='all'and u>1:
                            for yr in sorted(set(t[:4]for t in dates[:-1])):
                                sel=np.array([q[:4]!=yr for q in dates[:-1]])
                                annual.append(dict(**tag,cost=c,stage=stage,year=yr,relative=np.expm1(delta[sel].sum())))
            r=np.stack(incr)
            for g in tags:
                rows=[q for q in metrics if q['role']==names[bit]and q['anchor']==label(a)and q['stage']==g and q['phase']!='all']
                bounds.append(dict(**tag,stage=g,net=sum(q['netPass']for q in rows),own=sum(q['dutyPass']for q in rows),risk=sum(q['risk']for q in rows),full=sum(q['full']for q in rows),all4=int(all(q['full']for q in rows))))
            for width,alignment in [(126,'head'),(126,'tail'),(252,'head'),(252,'tail'),(318,'seam')]:
                for t,h in windows35(width,alignment):
                    future=r[:,2:,t:h].sum(2)
                    prior=r[:,1,:t]
                    for band in [5,21,42]:
                        reg=m['mix'+str(band)][:t]
                        values=np.array([prior[:,reg==g].sum(1)for g in phases])
                        best=np.argmax(values.min(1));used=values[best].min()>1.e-10
                        decision=best+2 if used else 0
                        delta=r[:,decision,t:h].sum(1)
                        record=dict(**tag,begin=dates[t],end=dates[h],width=width,align=alignment,band=band,phase='pre'if t<982 else 'post',chosen=tags[best]if used else 'none',active=int(used),
                            prior=values[best].min(),main=np.expm1(delta[0]),stress=np.expm1(delta[1]),positive=int(min(delta)>1.e-10),
                            better=int(used and np.all(delta>future.mean(1)+1.e-10)),available=int((future.min(0)>1.e-10).any()),best=int(used and best==np.argmax(future.min(0))))
                        if band==21:
                            obj=[];limits=[]
                            for z in book:
                                q=measure(z,m,t,h);v=dif(z,q,0,decision,t,h)
                                obj.append(v[names[bit]]);limits.append(max(v['peak'],v['es'],v['maxdd']))
                            record.update(own=int(min(obj)>1.e-10),safe=int(max(limits)<=1.e-10 and used),joint=int(min(obj)>1.e-10 and max(limits)<=1.e-10 and min(delta)>1.e-10))
                        else:record.update(own=None,safe=None,joint=None)
                        diagnosis.append(record)
            print(a,bit,flush=True)
    for band in [5,21,42]:
        for width,al in [(126,'head'),(126,'tail'),(252,'head'),(252,'tail'),(318,'seam')]:
            for ph in ['pre','post','all']:
                for role in ['any']+[names[i]for i in bits]:
                    sub=[r for r in diagnosis if r['width']==width and r['align']==al and r['band']==band and (ph=='all'or r['phase']==ph)and(role=='any'or r['role']==role)]
                    if not sub:continue
                    markers=sorted(set(r['begin']for r in sub))
                    count=lambda k:sum(r[k]for r in sub)if sub[0][k]is not None else None
                    retest.append(dict(band=band,width=width,align=al,phase=ph,role=role,n=len(sub),periods=len(markers),**{k:count(k)for k in ['active','positive','available','best','better','own','safe','joint']}))
    for k,v in [('outcomes',metrics),('bounds',bounds),('guide',diagnosis),('scores',retest),('years',annual)]:rowsave(G,k+'.csv',v)
    finish(G,dict(orders=False,forward=0));print(verified(G))
if __name__=='__main__':run()
