"""WX22A. Reconcile four V7 signal sleeves, three traded tools and the J01 contribution."""
from .z8_wx21_watch import *
from . import z8_j21_alignment as j21
def research22(s):return R/('z8-wx'+s+'_20261226')
base22=research22('22-daily');events22=research22('22-events')
pre23=research22('23-energy');test23=research22('23-walk');end23=research22('23-review')
leg22=['shortSOXX','shortSMH','longSOXX','longSMH']
src22=['SOXS','SOXL','SPY']
def proto22():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    old=R/'z8-j22-25-events_20261225'
    r=du.inputs.r
    assert verify(r.PANEL)==read_json(du.inputs.out/'protocol.json')['data_visibility']['panel']
    return dict(strategy_id='Z8.WX22A-daily',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=size,costs=du.u.COST,
      variants={'Z8.WX22A-'+q+'@1.0.0':q for q in ['official','reference','capital','unassigned']},
      windows=['2021-10-06','2025-09-05','2026-12-10'],
      data_visibility=dict(sources={q.name:verified(q)for q in [end21,drivers21,tape21,source,panel,rolesdir,ledger.out,du.inputs.out,j21.out,j21.diag,old]},legs=verify(shares0),upstream=verify(r.PANEL),code=digest(Path(__file__))),
      parameters=dict(legs=leg22,tools=src22,thresholds=[.05,.1,.15,.20],split=982,
        hypothesis='能否把V7的方向与仓内名义、组合穿透敞口分清。首要假设是做空反向工具与做多正向工具同向，而部分长腿会切换工具。要区分持仓结构、初始倍率、临时增强与共享项。若深回撤主要来自其他仓、非同向或共享费用，不把同时持有作为根因。',
        method='用历史J01原目标、净损益、按日分仓资本和上游分腿输入逐期对账。四腿是SOXX/SMH的空、长模块，合约名义为SOXS、SOXL、SPY。历史真实目标按工具拆回对应信号腿时只按同工具原名义比例分配。保留上游收益参考和正式目标两层，禁止将两者差额视为已节省的损失。净损益一版列原始四腿和共享残差，另一版按上游原期初资本分摊至四腿。账户净对数贡献按日链接；峰值百分点另按每日权益加权。',
        leverage='V7目标总名义分别除固定执行规模和当期V7预算。行业日方向近似按3倍的SOXL减SOXS有符号净额，SPY另列，不是跨期实际Beta。1.05基础放大和实际增强倍率分层加法拆分，不是取消倍率的反事实交易。估值和目标均非实盘成交。',
        events='V7原净收益序列独立复合及J01原组合两本账分别列出所有回撤。首次达5/10/15/20%及峰谷、恢复三期与全修复分开，10%为重大。组合与WX21首次越线逐条对齐，主分段按首次10%越线，跨界峰谷另标。重置分段高水位复核。V7独立回撤不和组合混为一谈。'),
      execution='只读研究。原纽约共同交易日收盘决策，原有完整日线和成交模拟，不改变任何交易。首个信号日t目标与t至t+1的历史收益逐行对应。仅在后续已知仓位时评价，不用小时择时。',
      scoring='先核对全部仓位及净值；主压成本独立，按贡献、占用、回吐、时间和残差分别评价。WX23必须在预测前独立冻结。仅作历史分解，禁止根据峰谷提前行动。')
def div22(a,b):
    a,b=np.broadcast_arrays(a,b)
    return np.divide(a,b,out=np.zeros_like(a,dtype=float),where=abs(b)>1.e-12)
def input22(c):
    z,a,b=inputs(c);dates=z['ds'];n=len(dates)-1
    A=read_json(shares0/'ledger.json')[c]
    assert A['dates']==list(dates)
    X=du.inputs.r.unpack(du.inputs.r.PANEL,c)
    f=dict(np.load(du.inputs.out/(c+'.npz')))
    ctr=[q for q in data(panel,'capital')if q['cost']==c]
    assert [q['signal']for q in ctr]==list(dates[:-1])
    mult=np.array([float(q['vv'])for q in ctr]);budget=b['budget'][:,1]/size
    s=np.asarray(A['signed'])[:-1,4:,4:]
    scale=(1.-a['trace'][:,1])*mult
    actual=a['chosen'][:,4:]/size
    base=f['w'][:-1,4:];cash=budget*1.05*mult
    raw=s*cash[:,None,None];reference=raw.sum(1)
    np.testing.assert_allclose(actual,base*scale[:,None],atol=1.e-11)
    np.testing.assert_allclose(abs(actual).sum(1),a['book'][:,7]/size,atol=1.e-11)
    protection=div22(actual,reference)
    assert protection.min()>=-1.e-10 and protection.max()<1.0000001
    w=raw*protection[:,None,:]
    np.testing.assert_allclose(w.sum(1),actual,atol=1.e-11)
    assert (w[:,:,0]<=1.e-12).all()and (w[:,:,1:]>=-1.e-12).all()
    assert np.all((abs(s)>1.e-11).sum(2)<=1)
    unit=np.array(A['returns'])[:,1];unassigned=np.array(A['remainder'])[:,1]
    parts=np.array(A['parts'])[:,4:];capital=np.array(X['semi']['capital'])[:-1]
    credit=(parts+capital*unassigned[:,None])*cash[:,None]
    native=np.c_[parts,unassigned]*cash[:,None]
    np.testing.assert_allclose(credit,np.array(X['semi_credit'])*scale[:,None],atol=1.e-11)
    np.testing.assert_allclose(credit.sum(1),native.sum(1),atol=1.e-11)
    np.testing.assert_allclose(credit.sum(1),unit*cash,atol=1.e-11)
    np.testing.assert_allclose(native.sum(1),a['legs'][:,1]/size,atol=1.e-11)
    np.testing.assert_allclose(unit*cash,f['semi']*scale,atol=1.e-11)
    ret=a['legs']/size;net=ret.sum(1);logs=np.log1p(net)
    link=div22(logs,net);link[abs(net)<=1.e-12]=1.
    np.testing.assert_allclose(b['log'],ret*link[:,None],atol=1.e-11)
    np.testing.assert_allclose(np.log(a['nav']/a['nav'][0]),np.r_[0,logs.cumsum()],atol=1.e-10)
    c0=unit*budget
    add=np.column_stack([c0,c0*.05,c0*1.05*(mult-1)])
    np.testing.assert_allclose(add.sum(1),ret[:,1],atol=1.e-11)
    gross=abs(actual).sum(1);sector=actual[:,:2]@np.array([-3.,3.])
    both=(actual[:,0]<-1.e-10)&(actual[:,1]>1.e-10)
    tool=np.where(abs(w).max(2)<1.e-10,0,abs(w).argmax(2)+1)
    changed=np.r_[False,(tool[1:]!=tool[:-1]).any(1)]
    out=dict(dates=dates,ret=ret,net=net,log=b['log'],unit=unit,parts=parts,remainder=unassigned,
             credit=credit,native=native,capital=capital,budget=budget,mult=mult,base=base,actual=actual,reference=reference,
             w=w,raw=raw,tool=tool,changed=changed,link=link,add=add,gross=gross,sector=sector,both=both,
             lev=div22(gross,budget),pressure=a['book'][:,22],share=b['shares'][:-1,1],reserve=a['trace'][:,1],
             nav=a['nav']/a['nav'][0],standalone=np.r_[1.,np.cumprod(1.+unit)],mismatch=(abs(actual-reference).max(1)>1.e-9))
    assert np.all(out['nav']>0)and np.all(out['standalone']>0)
    return out
def run():
    base22.mkdir(exist_ok=True);freeze(base22,proto22());print('sealed',flush=True)
    daily=[];stats=[];audit={}
    for c in cost:
        x=input22(c);ds=x['dates'];store(base22/(c+'.npz'),**x)
        for i,d in enumerate(ds[:-1]):
            r=dict(cost=c,i=i,signal=d,day=ds[i+1],phase=phase_name(i))
            for key in 'gross lev sector budget mult reserve unit net changed mismatch both'.split():r[key]=float(x[key][i])
            for q in ['actual','reference']:
                r.update({q+s:v for s,v in zip(src22,x[q][i])})
            for j,nm in enumerate(leg22):
                tool=int(x['tool'][i,j])
                r[nm+'Tool']=(['cash']+src22)[tool]
                r[nm+'Target']=x['w'][i,j].sum();r[nm+'Direct']=x['native'][i,j];r[nm+'Credit']=x['credit'][i,j]
            r['residual']=x['native'][i,4];r['v7']=x['ret'][i,1];r['j01nav']=x['nav'][i+1]
            daily.append(r)
        for ph,l,h in spans:
            inside=(np.arange(len(ds)-1)>=l)&(np.arange(len(ds)-1)<h)
            for group,flag in [('all',inside),('pair',x['both']),('other',~x['both']),('switch',x['changed']),('keep',~x['changed']),('diff',x['mismatch'])]:
                t=np.flatnonzero(inside&flag)
                if not len(t):continue
                v=x['ret'][t,1];g=x['gross'][t];le=x['lev'][t];s=x['sector'][t]
                stats.append(dict(cost=c,phase=ph,state=group,n=len(t),fraction=len(t)/(h-l),gross=g.mean(),maxG=g.max(),lev=le.mean(),maxL=le.max(),above=(le>1).sum(),
                    aboveAccount=(g>1).sum(),sector=s.mean(),maxSector=s.max(),down=(v<0).sum(),loss=-v.clip(max=0).sum(),gain=v.clip(min=0).sum(),log=x['log'][t,1].sum(),worst=v.min(),best=v.max()))
        audit[c]=dict(cut=int(x['mismatch'].sum()),reconciliation=float(np.max(abs(x['credit'].sum(1)-x['ret'][:,1]))))
    rowsave(base22,'daily.csv',daily);rowsave(base22,'profiles.csv',stats);finish(base22,dict(audit=audit,forward=0));print(verified(base22))
if __name__=='__main__':run()
