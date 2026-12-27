"""WX40A. Counterfactual same-mandate execution and remaining executable headroom."""
from .z8_wx38_expansion import *
from . import z8_wx38_report as review38,z8_wx06_isolation as iso
import json,time
U=dest('wx40-mandates');V=dest('wx40-value');Y=dest('wx41-cards');Z=dest('wx41-review')
anchors=[0,4,16,20]
steps=[0,25,100]
def spec40():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX40A-mandates',strategy_version='1.0.0',baseline=j1,controls=[label(i)for i in anchors],
      variants={f'Z8.WX40A-{label(k)}-D{n}@1.0.0':[k,n]for k,n in product(anchors,steps)},windows=['2021-10-06','2025-09-05','2026-12-10'],capital=size,costs=d.du.u.COST,
      data_visibility=dict(source={s.name:verified(s)for s in [A,B,C,G,X,Z39,review38.E,iso.xdir,study]},code={Path(t.__file__).name:digest(Path(t.__file__))for t in [active,quote,iso,d,old]},script=digest(Path(__file__))),
      parameters=dict(support='主成本J01前后255/102个买卖同日，到下一共同收盘仍有减仓余量57/26天。稀疏，沿用已冻结的靠近25%，100%仅为同一被动报价架构的边界压力试验，不选参数。',
        question='当前能力、可触达余量与净改善分列。对J01、JV04、JD03、JV04加JD03四个原始账本，锁定实际模拟的换仓卖单逐笔重估。原价、靠近25%、靠近至首个被动价三档。只计算能改变的卖出任务，含清仓，不修改买入或触发点。以同一请求、数量和原阶段起价为准，至下一共同收盘，用原有库存估值比较。因更近报价首次成交只可能增加，原单无第二段时不补虚构订单。',
        accounting='共同成交部分均价变化净费用，增加成交部分相对收盘价净费用和资金费差，三项相加逐单核回。使用加权平均价分配，逐单盈亏是影子近端诊断，不重复计入组合。按同一开账规模逐期加总U，不当账户实际利润。以同一日将额外成交和代价相抵，主压、入篮前后、四币、周期和13阶段均保留。另以同一报价全程重做三仓及未平和预留反馈。额外比较25到100剩余额度，非理论最优。',
        plan='全族只读研究。再用过去已成熟的兑现差与共同收盘时已知状态做滚动预测；测试阶段不看未来成交，不改买卖点。门槛按既有双成本标准，若兑现改善却净增弱、时期依赖或撤回翻负，维持正式J01。'),
      execution='日线决策，原UTC20和纽约共同收盘可见，08时起既有挂价和开盘余量。严格穿价及原参与率，分钟仅用于成交估算，不接实盘。V7日收益与第三仓开盘代理。',
      scoring='固定指令先核验原价和逐单对账，再看实际重放及成本。收益、回撤、执行、压力分别列示，时间、篮子与留一事件敏感性均不得替代独立前瞻。')
def getbook(c,k,levels,s='normal'):
    code=inspect.getsource(active.replay)
    code=code[:code.index('    return {k:book')]+"""    return y,book"""
    code=code.replace('tick,25)if rotate','tick,levels[max(0,i-int(s=="delay"))])if rotate')
    env=dict(vars(active),levels=levels)
    exec(compile(code,'<WX40 historical quote>','exec'),env)
    return env['replay'](c,k,s)
def same(y,c,k,book):
    a=y.source;px,funding,terms,tick,lot=d.du.market[:5];part=.01 if c=='main'else .005
    fee=d.du.ctx[c,'funded'].fee
    buyers={r[0]for r in a['requests']if r[3]and r[2]<4}
    orig=quote.flowdetail(y)[0];result=[]
    for r,o in zip(a['requests'],a['orders'],strict=True):
        i,day,j,buy,red,flat,v,anchor=r[:8]
        if i not in buyers or j>=4 or buy or not red:continue
        e=terms[i][3];mark=px[e-1,j,3]
        def fill(step):
            left=abs(v);amt=0.;gross=0.;fund=0.;moves=0
            for start,end,limit in o[-1]:
                lp=quote.shift(limit,px[start,j,0],tick[j],step)
                if lp<limit-1.e-10 and start<e:moves+=1
                bars=px[start+1:min(e,end)-1,j]
                volume=np.where(bars[:,2]>lp,bars[:,5],0.)
                for t in np.flatnonzero(volume*part>=lot[j]):
                    q=min(left,np.floor(volume[t]*part/lot[j])*lot[j])
                    gross+=q*lp;amt+=q;left-=q
                    fund+=q*funding[start+2+int(t):e,j].sum()
                    if left<lot[j]*.5:break
                if left<lot[j]*.5:break
            return amt,gross/max(amt,1.e-14),fund,moves
        q0,p0,f0,_=fill(0)
        assert abs(q0*anchor-orig[i,j,int(flat),1])<1.e-5
        for step in steps[1:]:
            q1,p1,f1,m=fill(step);assert q1>=q0-1.e-7
            same=min(q0,q1)*(p1-p0)*(1-fee);extra=(q1-q0)*(p1*(1-fee)-mark)
            net=(q1*p1-q0*p0)*(1-fee)-(q1-q0)*mark+f1-f0
            assert abs(net-(same+extra+f1-f0))<1.e-5
            result.append(dict(cost=c,base=label(k),step=step,i=i,day=day,close=d.du.dates[i+1],phase='pre'if i<982 else 'post',coin=quote.coins[j],flat=int(flat),changed=int(m>0),
                request=abs(v)*anchor,before=q0*anchor,after=q1*anchor,price=same,extra=extra,funding=f1-f0,net=net))
    return result
def build():
    U.mkdir(exist_ok=True);freeze(U,spec40());print('sealed',flush=True)
    d.boot(d.state());m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist();orders=[];total=[];calendar=[];metrics=[]
    for c in cost:
        for k in anchors:
            y,b=getbook(c,k,np.zeros(1301));ref=read(c,k)
            for a in ['nav','cal','book','order']:np.testing.assert_allclose(b[a],ref[a],atol=1.e-8)
            rows=same(y,c,k,b);orders.extend(rows)
            for step in [25,100]:
                if step==25:x=read(c,k+1)
                else:
                    y,x=getbook(c,k+1,np.full(1301,100))
                    store(U/f'{c}-{k}-100.npz',**x)
                tag=dict(cost=c,base=label(k),step=step)
                r=[q for q in rows if q['step']==step]
                fields=['request','before','after','price','extra','funding','net']
                byday=np.zeros((1300,len(fields)))
                for q in r:byday[q['i']]+=np.array([q[n]for n in fields])
                log=np.diff(np.log(x['nav']/ref['nav']))
                for i,v in enumerate(byday):
                    calendar.append(dict(**tag,i=i,day=ds[i],phase='pre'if i<982 else 'post',stage=tags[m['mix21'][i]],**dict(zip(fields,v)),rel=log[i]))
                for ph,l,h in spans:
                    u=byday[l:h];a=u.sum(0);extra=u[:,2]-u[:,1]
                    assert np.allclose(u[:,3:6].sum(1),u[:,6],atol=1.e-5)
                    total.append(dict(**tag,phase=ph,**dict(zip(fields,a)),gap=a[0]-a[1],improved=a[2]-a[1],rate=(a[2]-a[1])/a[0],fraction=(a[2]-a[1])/(a[0]-a[1]),days=sum(u[:,0]>0),miss=sum(u[:,0]-u[:,1]>1.e-6),better=sum(extra>1.e-6),plus=sum(u[:,6]>1.e-6),minus=sum(u[:,6]<-1.e-6),relative=np.expm1(log[l:h].sum()),changed=sum(q['changed']for q in r if l<=q['i']<h)))
                    metrics.append(dict(**tag,phase=ph,**funds.core.stats(x,ref,l,h)))
            print(c,k,flush=True)
    for key,v in [('orders',orders),('summary',total),('daily',calendar),('metrics',metrics)]:rowsave(U,key+'.csv',v)
    finish(U,dict(n=len(orders),forward=0));print(verified(U))
if __name__=='__main__':build()
