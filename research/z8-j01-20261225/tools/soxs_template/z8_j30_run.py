"""Fixed principal, continuous holdings. Index wealth and cash PnL remain separate."""
from .z8_j30_engine import *
from . import z8_j30_engine as fixedlib
from tools.market.jm8_v11 import write_frozen
work=root/'parts'
names=['buy','sell','exit']
fields=['requested','filled','realized','left','first','no_cross','no_volume','depth','orders','whole','partial']
asset_fields=['held','goal','over','missing','stale','pending_close','limit','round','minimum','raw_buy','raw_sell','pnl','mark']
measures=['cash','crypto','v7','third','locked','third_used','crypto_used','v7_used','gross','idle3','turn','coin_turn','v7_turn','third_turn','fee','fund','adj_fee','third_fee','clipped','bracket','pressure','mult_limited','pressure_ratio','v7_boost','crypto_boost']
def cases():
    return [(size,c,k,t)for size in sizes for k in (variants if size==75000 else mains)for c in cost for t in (tags if size==75000 and k in mains else ['normal','delay'] if k in mains else ['normal'])]
def protocol():
    p=read_json(prev29.root/'protocol.json')
    for n,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h,n
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h,n
    return dict(strategy_id='Z8.J30-fixed',strategy_version='0.1.0',baseline=j1,controls=mains,variants={k:spec[k]for k in variants},
     capital=sizes,windows=['2021-10-06','2025-09-05','2026-12-10'],costs=du.u.COST,
     parameters=dict(focus=75000,split=982,events=groups(),neighbors=nearby,scenarios=tags,main=mains,tasks=cases(),limits=gate.LIMITS,
       ledgers='固定本金按纽约共同收盘后只以外部现金流转回指定规模，保留所有库存与尚未结算的成交、第三仓和额度状态。独立输出每段现金盈亏，净日收益复合成指数，回撤按含休市日的指数。无实盘。',columns=dict(order=fields,symbol=asset_fields,portfolio=measures)),
     execution='冻结原J01历史日级时钟、345报价与各候选信号，交易日北京08时及开盘余量按分钟估算，主压成交量参与率1%/0.5%，资金费计入。正式预授权与第三仓参考额度沿用10万，实际保证金分档按提交时当前规模。V7净损益为日级代理，第三仓按历史开盘代理，单列94期原生7.5万。J31加密按信号锚价加权成交、分档最高名义和压力、数量截断、最小额、未穿价和量不足、收盘存量分别核算。保留两币同窗、成交流动性减半、5基点穿价、半成交和轮换减仓受阻。depth_free仅放宽穿价后的数量限制，fine_lot减小交易步长至1%并取消最小名义，均只用于诊断。另复算10万原复利账本逐日核验。',
     scoring='假设J25后段优势部分来自执行规模及库存。试验单位为原策略，不按规模选优。6规模主压及延迟一个决策。7.5万主验，所有主版本与J01比较双成本Calmar及现金、年化、日历回撤次数和深度、成交、尾损、资金利用。匹配平均总敞口，按13个冻结阶段撤回最佳、前三及逐段，年度与分段，首尾126/252、扩展与504滚动自631起隔一决策每126期按双成本较低共同Calmar选。局部完整10配置及主规格PBO六八块，DSR同时披露历史2611次搜寻敏感性，累计固定规模同窗未重演视为不足。z2-robustness@1.0.0 全门槛，年化提高20点且回撤不升或年化不降且回撤降5点，无稀疏豁免。已见历史，独立前瞻0。',
     data_visibility=dict(sources={a.name:verified(a)for a in (prev29.root,prev29.history,prev29.audit,prev25.root,home,du.inputs.out,du.panel.out,basket)},code={**p['data_visibility']['code'],**{Path(f).name:digest(Path(f))for f in [__file__,fixedlib.__file__,legacy.__file__,prev29.__file__,chk29.__file__,du.settled.__file__,du.guard.__file__]}}))
def diagnostics(y,c,size):
    a=y.source
    n=len(y.nav)-1
    o=np.zeros((n,4,3,len(fields)))
    h=np.zeros((n,4,len(asset_fields)))
    m=np.zeros((n,len(measures)))
    ix=du.ctx[c,'funded'].ix
    assert len(ix)==n+1
    np.testing.assert_allclose(y.calendar[ix],y.nav,rtol=1.e-11)
    np.testing.assert_allclose(a['rawflow'][:,2]+a['rawflow'][:,3],size,rtol=1.e-12)
    req=a['requests'];end=[t[3] for t in du.market[2]]
    for oid,j,at,p,q in a['fills']:
        i=req[oid][0]
        if j<4 and at>=end[i]:h[i,j,5]+=q
    for r in req:
        i,d,j,buy,red,flat,amount,anchor,filled,total,rem,touch,deep,first=r
        if j>=4:continue
        assert j<4 and buy!=red
        target=2 if flat else (1 if red else 0)
        gap=max(0.,abs(amount)-filled)
        whole=gap<du.market[4][j]*1.e-5
        o[i,j,target]+=[abs(amount)*anchor,filled*anchor,total,gap*anchor,first*anchor,
            gap*anchor*(not touch),gap*anchor*(touch and not deep),gap*anchor*deep,1,int(whole),int(not whole and filled>0)]
    for v in a['bounds']:
        i,d,f,tier,eq,raw,after,before,requested,px,held,plan=v
        h[i,:,6:11]=np.stack([abs(raw-after),abs(after-before),abs(before-requested),raw.clip(0),(-raw).clip(0)],axis=1)[:4]*px[:4,None]
        m[i,18:21]=[f<1,tier,int(f<1 and not tier)]
    v7=a['chosen'][:,4:];raw=a['raw'];flows=a['rawflow']
    ledger=a['ledger']
    for i,r in enumerate(y.trace):
        q=ledger[ix[i+1]-1];px=np.array(q[6][:4]);qty=np.array(q[5][:4]);goal=a['goals'][i,:4]
        h[i,:,:5]=np.stack([qty,goal,(qty-goal).clip(0),(goal-qty).clip(0),qty*(abs(goal)<1.e-12)],axis=1)*px[:,None]
        h[i,:,5]*=px;h[i,:,11]=a['coinp'][i];h[i,:,12]=px
        charge=-sum(q[10]for q in ledger[ix[i]:ix[i+1]])
        fund=sum(q[9] for q in ledger[ix[i]:ix[i+1]])
        lock,third=flows[i,3:5]
        used=sum(abs(h[i,:,0]));v=sum(abs(v7[i]))
        m[i,:18]=[sum(raw[i]),*raw[i],lock,third,used,v,used+v+third,max(0.,lock-third),
           y.turn[i],y.crypto_turn[i],y.v7turn[i],y.third_turn[i],charge,fund,r['resize']*size*du.u.COST[c],r['fee']]
        m[i,21]=int(r['margin_fraction']<1.-1.e-10)
        m[i,23:]=[r['vratio'],r['cratio']]
    m[:,22]=du.settled.g.stress(np.column_stack([h[:,:,0],v7])/size,du.settled.g.SEVERE,size,du.settled.TABLE)
    np.testing.assert_allclose(h[:,:,11].sum(1),raw[:,0],atol=1.e-7)
    np.testing.assert_allclose(o[:,:,:,0],o[:,:,:,1]+o[:,:,:,3],atol=1.e-7)
    np.testing.assert_allclose(o[:,:,:,3],o[:,:,:,5:8].sum(3),atol=1.e-7)
    np.testing.assert_allclose(m[:,0],np.diff(y.nav)/y.nav[:-1]*size,atol=1.e-7)
    assert min(h[:,:,0].min(),h[:,:,1].min())>=-1.e-6 and m[:,4].max()<size
    return dict(nav=y.nav,cal=y.calendar,book=m,hold=h,order=o)
def path_no(i):return work/f'{i:03d}.npz'
def job(entry):
    i,(size,c,k,t)=entry
    y=run_engine(c,k,size,t)
    detail=diagnostics(y,c,size)
    if t=='normal' and k in mains:
        store(path_no(i),**detail)
    else:
        store(path_no(i),nav=y.nav,cal=y.calendar,book=detail['book'],hold=detail['hold'][:,:,11],order=detail['order'].sum((1,2)))
    return dict(i=i,size=size,key=k,cost=c,scenario=t,end=y.nav[-1],cash=detail['book'][:,0].sum(),sha256=digest(path_no(i)))
def run():
    work.mkdir(exist_ok=True,parents=True);p=protocol();freeze(root,p)
    print('frozen',len(cases()),digest(root/'protocol.json'),flush=True)
    state=prepare()
    with ProcessPoolExecutor(6,initializer=boot,initargs=(state,))as pool:
        res=[]
        for i,r in enumerate(pool.map(job,enumerate(cases()))):
            res.append(r)
            if i%10==0:print(i+1,len(cases()),flush=True)
    rowsave(root,'paths.csv',res)
    finish(root,dict(n=len(res),forward=0));print(verified(root))
if __name__=='__main__':run()
