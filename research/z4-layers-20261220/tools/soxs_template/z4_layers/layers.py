"""Z4-L: controlled allocation experiments with the original Z3.73-20 overlays."""
from review import *
from bridge import BRIDGE
from dataclasses import replace
from itertools import permutations
from tools.soxs_template import z3_official
from pathlib import Path
PATH=ROOT/'z4-layers-r1_20261220'
OUTER=['O'+str(j) for j in range(8)]
INNER=['E']+['I'+str(j) for j in range(1,8)]
ORDER=['O0','O1','O3','O7','F','H','E','I1','I3','I7']
NODES=ORDER[1:]+['RP','HRP','FAC']
RESEARCH=OUTER+['F','H']+INNER+['RP','HRP','FAC']
NEAR={k:[k+'-90',k+'-95'] for k in NODES}
KEYS=RESEARCH+[j for pair in NEAR.values() for j in pair]
LINK={'E':'A1','I7':'A2','RP':'A3','HRP':'A4','FAC':'A5'}
V='@0.1.0'
def seed():
    data=read_json(s.shared.SOURCE/'ledger.json')
    evidence={u.name:z.pool.shared.old.verified(u) for u in [PANEL,STUDY,BRIDGE,s.shared.SOURCE,s.RUN,f.RUN,OUT]}
    support={}
    for c,row in data.items():
        days=row['sessions'];i=days.index(row['dates'][0]);m=np.array(row['marks'])
        estimate=audit.engine.vol_weights(m[:,:,0],252,0,1)
        shares=np.array(read_json(s.RUN/'ledger.json')[c]['shares'])[:,0]
        ix=np.array([j for j,r in enumerate(audit.engine.clocks(days)) if '2month' in r and j>i])
        info={}
        for bound in [.30,.35,.40]:
            target=np.clip(estimate[ix],bound,1-bound)
            info[str(bound)]={name:[days[j] for j in ix[test]] for name,test in
                [('below',estimate[ix]<bound),('above',estimate[ix]>1-bound),('inside',target==estimate[ix])]+[(str(b),abs(target-shares[ix-i])>b) for b in [.20,.25,.30]]}
        support[c]=dict(dates=[days[j] for j in ix],check=info,init=estimate[i-1])
    base=read_json(STUDY/'protocol.json')
    files=[Path(__file__),Path(__file__).with_name("simulate.py"),Path(__file__).with_name("checks.py"),Path(engine.__file__),Path(f.__file__),Path(z3_official.__file__),Path(g.p.__file__),Path(audit.__file__),Path(audit.engine.__file__),qa.src.align.SIGNAL,g.TIERS]
    params=dict(ids={k:'Z4-L-'+k+V for k in KEYS},control=FULL,sequence=ORDER,neighbors=NEAR,events=base['parameters']['events'],
        support=support,prior=read_json(STUDY/'family.json')['cumulative']['keys']+['Z4-B@0.1.0'],
        outer='O0至O7为完整三开关，位1去35/65目标夹限，位2去25百分点偏离带，位4由双月改为每日共同收盘审查含执行日。原始起点按前一期初始化。F仅将日倒波动改为50/50，H按已入篮腿数分配两类，E统一按四份原分量定义每腿。',
        inner='从E起三开关全组合，位1加密内部改为原A2倒波比例，位2半导体内部同理，位4释放两组总额为八腿倒波权重之和。其余RP、HRP、FAC从E单独换配置至原A3至A5，原始权重已因果滞后。90/95为从指定前序走90/95%的配置差额。各自重新计算保护。',
        diagnostic='O及I各六个顺序的对数终值Shapley和边际范围，另逐日按log(1+r)/r分摊到币种毛利、资金费、手续费和V7净额，四个点比较原Z4另加因子组。保留历史对照，旧A1至A5差包含所有非配置变化，不再开关保护。',
        safeguards='底层八腿与日历、1.05、加密30%原趋势公式按新暴露重算，21/252期动态预算5点步长、上限1.20、原预测递推保证金及成交保护全部开启。长窗沿用Z3的V7净代理，分量调整额外费用另算敏感性。无新信号，历史诊断，无自动晋升。')
    freeze(PATH,dict(strategy_id='Z4-L',strategy_version='0.1.0',baseline=FULL,capital=SEED,costs=COST,windows=base['windows'],parameters=params,
       execution='252期预热，纽约共同收盘定点、北京08被动、分钟只估成交和风险。入篮日已知成员，倒波配置收盘决策下一轮生效。延迟为加密订单和V7外层系数各迟一轮。原生独立七合约。压力冲击各合约逆向severe×1.1。',
       scoring='归因优先，不选冠军。按z2-robustness@1.0.0审计，双成本较低Calmar，去126预热，126/252首尾、历史累计与本轮6/8块、DSR、原13段交叉最佳撤销，平均名义/等波动事后归因，504扩训隔一轮126一折，全族及中心邻域。独立前瞻缺失。',data_visibility=dict(files={str(p.relative_to(x.Z1.REPO)):digest(p) for p in files},history=evidence)))
def outer(row,c,mask):
    days=row['sessions'];i=days.index(row['dates'][0]);m=np.array(row['marks']);px=m[:,:,0]
    rule=replace(x.Z1.RULE,floor=0 if mask&1 else .35,band=0 if mask&2 else .25)
    target=audit.engine.vol_weights(px,252,rule.floor,1)
    if mask&4:
        # Mark to market before testing the band. A new review may follow yesterday's effective order.
        a=target[i-1];weights=[];pending=None;trades=[]
        for j in range(i,len(days)):
            if j>i:
                p=a*px[j,0]/px[j-1,0];u=(1-a)*px[j,1]/px[j-1,1];a=p/(p+u)
            if pending is not None:
                a=pending;trades.append(days[j]);pending=None
            weights.append([a,1-a])
            if abs(a-target[j])>rule.band+1e-12:pending=target[j]
        return np.array(weights),trades
    v=audit.engine.outer(days,px,m[:,:,1],rule,start=i,fee_rate=COST[c],seed=SEED,vol=target,detail=True)
    return v['leg']/v['nav'][:,None],[t[0] for t in v['trades']]
def allocations(c,ds,b):
    shares={};trades={}
    source=read_json(s.shared.SOURCE/'ledger.json')[c]
    for j,k in enumerate(OUTER):
        v,trades[k]=outer(source,c,j)
        shares[k]=np.repeat(v,4,axis=1)
    np.testing.assert_allclose(shares['O0'],np.repeat(b['shares'],4,axis=1),atol=1e-12)
    n=len(ds);cut=ds.index(HYPE)
    shares['F']=np.full((n,8),.5)
    shares['H']=shares['F'].copy();shares['H'][:cut,:4]=3/7;shares['H'][:cut,4:]=4/7
    prev=unpack(STUDY,c+'-allocation')
    lag=np.maximum(0,np.arange(n)-1);lag[cut]=cut
    for k,j in LINK.items():
        shares[k]=np.array(prev[j]['base'])[lag]*4
        np.testing.assert_allclose(shares[k].sum(1),4,atol=1e-12)
        assert np.max(abs(shares[k][:cut,3]))==0
    for mask,k in enumerate(INNER[1:-1],1):
        pieces=[]
        for off,bit in [(0,1),(4,2)]:
            total=shares['I7' if mask&4 else 'E'][:,off:off+4].sum(1)
            adj=shares['I7' if mask&bit else 'E'][:,off:off+4]
            pieces.append(adj*(total/adj.sum(1))[:,None])
        shares[k]=np.column_stack(pieces)
    for k,near in NEAR.items():
        parent=ORDER[ORDER.index(k)-1] if k in ORDER else 'E'
        for key,r in zip(near,[.90,.95]):shares[key]=shares[parent]*(1-r)+shares[k]*r
    return shares,trades
def intentions(c,b):
    # Preserve each forecast separately before netting the V7 instruments.
    a=read_json(s.OLD)[c];t=read_json(s.TAIL)['scenario'][c];ds=b['dates']
    full=g.p.intentions(b,c,a,t)/np.repeat(b['shares'],[4,3],axis=1)
    pre=np.zeros((len(ds),4,3));clocks=x.PH.F.schedule(ds[0],ds[-1])
    market=a['market']|t['market']
    rows={v['date']:v for v in a['book']['ledger']+t['book']}
    cap=g.p.capacity;seeds,_,_=cap.infer_seeds(a,'2026-07-29','2026-11-18')
    for o in a['orders']+t['orders']:
        day=o['signal_date']
        if day not in clocks or not o['stages']:continue
        first=o['stages'][0]
        if first['phase']!='pre' or first['from_minute']!=clocks[day][1]:continue
        k=cap.LAYOUT.index((o['leg'],o['gauge']));u=market[day]['units'][k]*rows[day]['units']
        if k<2:u/=seeds[o['gauge']]
        sym=o['asset'];px=market[day]['close_signed_notional'][sym]/market[day]['close_signed_quantity'][sym]
        pre[ds.index(day),k,s.ASSETS.index(sym)-4]+=first['quantity']*u*px/rows[day]['nav']
    np.testing.assert_allclose(pre.sum(1),full[:,4:],atol=1e-11)
    return full[:,:4],pre
def plans(c,args,ds):
    b,ctx,scores,_=args[0];data,trend,current,goal,fee=ctx[1]
    row=unpack(PANEL,c);signals=np.array(row['signal']);signed=np.array(b['signed']);unit=np.array(row['unit'])[:,4:]
    now,future=old.budget(scores,read_json(d.inp.PANEL),(67,5))
    now=np.minimum(now,1.2);future=np.minimum(future,1.2)
    raw,pre=intentions(c,b)
    coef,trades=allocations(c,ds,b)
    out={};details={}
    for k in KEYS:
        u=coef[k]
        # Recenter the unchanged trend signal with contemporaneous allocated exposures.
        if k.startswith(('O','F','H','E')):
            tilt=trend[:,:4]
            nexttilt=.30*g.p.dyn.load(b,c)[2][:,2,:4] if k=='O0' else initial
            if k=='O0':initial=nexttilt
        else:
            adjusted=list(data);adjusted[3]=signed*u[:,:,None]
            book=dict(b,shares=np.ones((len(ds),2)))
            nexttilt=.30*g.z.features(book,adjusted)[1][:,2,:4]
            tilt=np.vstack([np.zeros(4),nexttilt[:-1]])
        cur=np.einsum('ij,ijk->ik',u,signed)*1.05
        cur[:,:4]*=now[:,None]*(1+tilt)
        forecast=cur.copy()
        forecast[:,:4]=raw*u[:,:4]*1.05*future[:,None]*(1+nexttilt)
        forecast[:,4:]+=np.einsum('ij,ijk->ik',u[:,4:],pre)*1.05
        scale=f.guard(b,(data,trend,cur,forecast,fee),d.cap.c.TABLE,d.cap.c.SEED,d.cap.c.STD,1)[3]
        w=cur*scale
        w[:,:4]=signals*u[:,:4]*1.05*now[:,None]*(1+tilt)*scale[:,:4]
        v=np.sum(u[:-1,4:]*unit,1)*1.05
        delayed=np.sum(np.vstack([u[0],u[:-2]])[:,4:]*unit,1)*1.05
        if k=='O0':
            orig,semi=map(np.array,read_json(OUT/'plans.json')['plans'][c][FULL])
            np.testing.assert_allclose(w,orig,rtol=0,atol=1e-10)
            np.testing.assert_allclose(v,semi,rtol=0,atol=1e-12)
            print(c,'O0 target error',abs(w-orig).max(),flush=True)
            w,v=orig,semi
        inc=(abs(np.diff(u[:,4:],axis=0,prepend=u[:1,4:]))*abs(signed[:,4:]).sum(2)).sum(1)*1.05
        out[k]=(w,v,delayed)
        if k in RESEARCH:details[k]=dict(coef=u,scale=scale,tilt=tilt,turn=inc,targets=w,credit=v)
    pack(PATH,c+'-targets',dict(details=details,now=now,future=future,trades=trades))
    return out,details


