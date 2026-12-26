"""WX06. J01 target generator stays unchanged. Only price the existing reduction mandates."""
from .z8_wx01_ledger import *
from . import z2_robustness as gate
from types import SimpleNamespace
from itertools import product
import inspect,time
out=R/'z8-wx06-water_20261226'
test=R/'z8-wx06-check_20261226'
short=R/'z8-wx06-native_20261226'
final=R/'z8-wx06-eval_20261226'
du=base.du
nt=base.nt
G=du.settled.g
regions=base.groups()
labels=dict(A='普通减仓仅首挂',B='所有减仓仅开盘余量',C='所有减仓两段',D='同步换仓的减仓两段',E='仅清仓两段')
variants={f'{u}{h}':(u,h)for u in labels for h in (50,25,75)}
variants['C100']=('C',100)
names=['J01',*variants]
center=[u+'50'for u in labels]
main=['J01',*center]
neighbors={k:[k[0]+str(h)for h in (25,75)]for k in center}
ids={n:('Z8.WX06-'+n+'@0.1.0') if n!='J01'else j1 for n in names}
def setup():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    p=read_json(base.root/'protocol.json')
    for n,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h,n
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h,n
    src=[folder,study,base.root,base.basket,du.panel.out,base.extra]
    return dict(strategy_id='Z8.WX06-water',strategy_version='0.1.0',baseline=j1,controls=[j1],capital=size,windows=p['windows'],costs=p['costs'],variants=ids,
     parameters=dict(primary=center,labels=labels,neighbors=neighbors,settings=variants,scenarios=cases,events=regions,split=982,spans=spans,limits=gate.LIMITS,
       setup='主成本普通减仓未及时101/42天、清仓1/2天，压成本普通102/43天、清仓2/2天。第三仓净回收请求主222/63、压221/61天。全用统一类别，不以日期、单币或孤立阈值触发。旧J01信号与约束不变，只改原减多限价，不主动增减仓，不加信号。假设价格过远使旧仓持续，提高及时成交可能降低冲击风险，也可能损害成交价和反弹收益。若库存改善未转为两段收益与安全改善，不作升级。',
       price='以345原报价到该阶段开端价上方首跳的距离，向近端移动25/50/75%，按整跳向原报价截断，C100为边界。D只在提交存在新增与减仓同时请求时。决策时已知委托，不使用未来成交。退出与普通减仓分别计数。延迟沿用历史延迟一共同日口径。主压同基准。',
       risk='收盘按原J30分档压力。另对成交序列逐笔以08时价格和核心权益固定、V7按当时目标、未平旧仓占用，计算当日逐笔峰值、新增先成极端上界。85%预警和100%模拟不足。冲击同时另放大1.10倍。仅为压力指标。',shock=G.SEVERE.tolist(),
       third='长窗第三仓原开盘代理。回收仅允许净旧仓多余部分，扣买单预留、费用。T05/15/30/60/收盘核对原生已成交净额，单列不复投，不改变策略预留和交易。T1/1.5/2倍卖方参与率，上限保留原深度10%，买入不变，正常与薄量，94期原生7.5万重开复利。跨仓可划转时间无证据，不计入真实可用余额。各T变体ID为Z8.WX06-T{倍数}-{时点}@0.1.0，交叉报价主规格。',third_grid=[[1,1.5,2],[5,15,30,60,'close']],
       analysis='固定执行7.5万，状态连续，按净收益复合。主压按实际篮子前后982/318期、同窗虚拟双币和原生。按日和币种及卖出类别取较小请求作权重。另用原始J01同单分解避损、卖低代价。周期21/63与势能12只分层。保持同日预留剔除第三仓盈亏现金对照，按各仓平均名义事后配平。',
       audit='历史已见、独立前瞻0，不启用稀疏保险。首尾非重叠126/252，13段及年度逐段切回原报价、主压前三交叉撤销；扩展/504期，631期起隔一共同日每126期在中心及基准选双成本较低共同Calmar最高。六八块PBO，局部全族与拼接WX01已有59路径，DSR额外2611次历史敏感性。历史未齐为不足。年度、延迟、薄量、5基点穿价、减半及轮换积压。'),
     execution=p['execution'].split('J31')[0]+'四币无特例，仅日级信号。分钟成交模拟沿用原窗口、严格穿价、逐笔限额、资金费和费用。无自动委托。',
     scoring='水优先检验减仓及清仓及时率、余量、净回收，其余四维及双成本净值回撤、尾损和压力分别披露。强基线与同仓等敞口；双成本共同Calmar提升、年化提高20点且日历回撤不升或年化不降且回撤下降5点，z2-robustness@1.0.0全部门槛。水改善不替代风险或收益达标。',
     data_visibility=dict(previous={d.name:verified(d) for d in src},code={**p['data_visibility']['code'],**{v.name:digest(v)for v in map(Path,[__file__,gate.__file__,base.__file__,nt.__file__,du.guard.__file__])}}))
def shift(limit,opening,tick,h):
    near=int(np.floor(opening/tick+1.e-9))+1
    at=round(limit/tick)
    steps=max(0,(at-near)*h//100)
    return (at-steps)*tick if steps else limit
@lru_cache(None)
def custom(amt,fix):
    # A private replay function, checked against frozen paths. Never patch production code.
    s=inspect.getsource(fixed.simulator)
    needle="    env=dict(vars(du.settled)"
    assert s.count(needle)==1
    s=s.replace(needle,"    change('                    assert limit>0', '''                    if j<4 and reduce[j] and not buy:\n                        limit=wxquote(i,j,limit,a[begin,j,0],tick[j],begin==submit,flat[j],rotate)\n                    assert limit>0''')\n"+needle)
    env=dict(vars(fixed))
    exec(s,env)
    return env['simulator'](amt,fix)
def execute(c,k,case='normal',sch=None,native=None):
    start=0 if native is None else du.dates.index(native[1][0])
    plan=[];active=k
    for t in range(len(du.dates)):
        active=(sch or {}).get(t,active);plan.append(variants.get(active,('',0)))
    def price(i,j,limit,opening,tick,first,flat,rotate):
        u,h=plan[start+i]
        change=u=='C' or (u=='A'and first and not flat)or(u=='B'and not first)or(u=='D'and rotate)or(u=='E'and flat)
        return shift(limit,opening,tick,h) if change else limit
    sim=lambda amt,fix:fixed.locally(custom(amt,fix),wxquote=price)
    fn=fixed.locally(fixed.run_engine,simulator=sim)
    y=fn(c,j1,size,case,native=native,fixed=native is None)
    if native is None:
        raw=du.control[c][fixed.spec[j1][0]]
        np.testing.assert_array_equal(y.intent,raw if case!='delay' else np.vstack([raw[:1],raw[:-1]]))
    return y
def flowdetail(y):
    a=y.source;n=len(y.nav)-1
    orders=np.zeros((n,4,2,4))
    pre=[];rr=[];shots=[];at=[];cap=[]
    eq=[];first=[];tr={} 
    for v in a['bounds']:
        i,day,f,tier,bal,raw,after,before,requested,px,held,plan=v
        pre.append(held.copy());eq.append(bal);rr.append(px/bal)
    pre=np.stack(pre);scale=np.stack(rr)
    last=pre.copy();add=pre.copy();rem=pre.copy()
    e=np.array([t[3]for t in du.market[2]])
    for oid,r in enumerate(a['requests']):
        i,day,j,buy,red,flat,q,anchor=r[:8]
        if j<4 and red:orders[i,j,int(flat),0]=abs(q)*anchor
    new=np.zeros(n);old=np.zeros(n);rotate=np.zeros(n);bs=np.zeros(n);ss=np.zeros(n)
    for oid,j,h,p,q in a['fills']:
        r=a['requests'][oid];i=r[0]
        if j>=4:continue
        amount=q*scale[i,j]
        last[i,j]+=amount
        if q>0:add[i,j]+=amount
        # same minute fills are grouped later, independent of journal tie order
        if h<e[i]:
            if q>0:bs[i]+=q*r[7]
            else:ss[i]-=q*r[7]
        if q<0:
            orders[i,j,int(r[5]),1:]+=np.array([float(h<e[i])*r[7],r[7],p])*(-q)
        if at and at[-1]==(i,h):shots[-1]=last[i].copy()
        else:at.append((i,h));shots.append(last[i].copy());cap.append(i)
    v=np.vstack([pre,shots,add]);index=np.r_[np.arange(n),cap,np.arange(n)]
    money=np.array(eq)[index];stress=[]
    for shock in (G.SEVERE,G.SEVERE*1.1):
        w=G.stress(v,shock,money,du.settled.TABLE)
        peak=w[:n].copy()
        np.maximum.at(peak,cap,w[n:-n])
        stress.extend([peak,w[-n:]])
    return orders,np.stack(stress,1),bs
def full(task):
    c,k,case=task
    y=execute(c,k,case);d=observe(y,c)
    o,p,b=flowdetail(y);d.update(sales=o,peaks=p,bought=b,chosen=y.source['chosen'])
    np.testing.assert_allclose(o[:,:,:,1].sum(1),d['flow'][:,1:,0],atol=1.e-6)
    if k=='J01':
        rec=next(v for v in data(base.root,'paths') if int(v['size'])==size and v['cost']==c and v['key']==j1 and v['scenario']==case)
        ref=base.path_no(int(rec['i']));assert digest(ref)==rec['sha256']
        with np.load(ref)as z:
            for key in ['nav','cal','book']:np.testing.assert_allclose(d[key],z[key],atol=1.e-7,rtol=1.e-11)
    idx=out/'parts'/f'{c}-{k}-{case}.npz'
    store(idx,**d)
    return dict(cost=c,key=k,scenario=case,file=idx.name,sha256=digest(idx),error=y.source['error'])
def run():
    (out/'parts').mkdir(exist_ok=True,parents=True)
    p=setup();freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    tasks=[(c,k,s)for k in names for c in cost for s in (cases if k in main else ['normal'])]
    rows=[]
    with ProcessPoolExecutor(4,initializer=base.boot,initargs=(base.prepare(),))as pool:
        for j,row in enumerate(pool.map(full,tasks)):
            rows.append(row)
            if j%8==0:print(j+1,len(tasks),row['key'],flush=True)
    rowsave(out,'index.csv',rows)
    finish(out,dict(count=len(rows),max_error=max(t['error']for t in rows),forward=0))
    print(verified(out))
if __name__=='__main__':run()
