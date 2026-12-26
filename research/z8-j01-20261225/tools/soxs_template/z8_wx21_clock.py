"""WX21A. Reconstruct the point-in-time distance to each confirmed reversal."""
from .z8_wx20_research import *
from datetime import date,timedelta,datetime,timezone
from . import z8_wx20_research as prev21
def dest21(n):return R/('z8-wx21-'+n+'_20261226')
tape21=dest21('clock');risk21=dest21('race');book21=dest21('ledger');end21=dest21('review')
names21=['crypto','semi','third','three','four']
ph21=[('all',504,1300),('pre',504,982),('post',982,1300),('early',1,504)]
methods21=['prior','clock','space','daily','race']
def proto21():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    assert digest(st.diagnostic.prices)==read_json(source/'protocol.json')['data_visibility']['price']
    return dict(strategy_id='Z8.WX21A-clocks',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=size,costs=du.u.COST,
        variants={f'Z8.WX21A-{name}-{k}@1.0.0':dict(series=name,k=k)for name in names21 for k in ks},
        windows=['2021-10-06','2023-10-09','2025-09-05','2026-12-10','2026-12-24'],
        data_visibility=dict(sources={q.name:verified(q)for q in [cycle,panel,rolesdir,ledger.out,source,turns20,prev21.final]},script=digest(Path(__file__)),crypto=digest(st.diagnostic.prices)),
        parameters=dict(phases=ph21,markets=names21,k=ks,primary='2.0',lookbacks=turns.length,n=4096,seed=260121,
        hypothesis='日线从上转下、已完成的周月仍向上时，风险扩散需等到周或月收线。到既有防线的剩余距离以及时钟快慢会影响先后。若只预测刻度先后而不能预测市场及J01剩余损失，不能增加防守。先看当时实仓、退出兑现、已有净减与利润留存。禁止用事后分组决策。',
        sequence='复用WX20的15个加密首报和跨市场对照。t+1至t+22首个已确认日修复与周或月转弱分胜负。主标签为高周期严格先到，同日、未决分列，同日按风险另验。t+1收盘至t+22收益与最低值单独验证，补看t+2、t+5仍未决的事件。起点不得跨982期。最早504期作历史基率预热。重叠按首日起每21期和相交窗口连通分组合并。前后段和三市场分列；固定三币、老四资产和1.5/2.5倍仅作压力测试。截止后缺标签不计。',
        models='prior按本市场已结束全部首报加Jeffreys半次先验，clock中性时钟按同一日周月日历、各层固定等价两倍自身典型波动距离，space为日线修复距离占其与最近周月防线距离之和，daily用三个真实距离但每日都可确认，race为真实距离和真实时钟联合。日线修复到上沿，周月下破到下沿。已处于慢边界外的距离按零进入space。各层新极值更新边界，模拟时波动以首报日冻结，不能用未来观测。对称无漂移高斯路径4096条，仅为同一假设下的排序工具，不声称真实价格分布。慢时钟用其原生收线价。每个事件同一随机序列。延后一与五期仍未决时更新，不追认已结束事件。',
        scores='唯一主检验是加密race相对clock预测严格先扩散的Brier改善，另对prior、space、daily分解，AUC仅描述。三仓分别配对，按相交窗口连通事件组做精确符号翻转或50000次模拟、整组自助95%区间和剔除1/3组；无HYPE与有HYPE、相邻倍数、去重、固定三币同向才保留。非主比较探索，多组不择优。下游以同一分数与21期市场损失、期间最差表现及J01主压分仓损失的一致性验证。原账本已有空仓、未平、利润留存、再入分列。不得把排序当成交易收益。',
        prospective='此前数据均为已见历史。12月10日后仅加密外部价格桥接，12月24日使用当日UTC20，独立记录起点必须在本协议冻结后。新到的数据与旧样本及补录严格分离。无自动任务、无真实交易。'),
        execution='日线在纽约共同收盘，原时钟提前收盘取最近已完成的UTC20；2026-12-24起按登记等到当日UTC20。加密周日与月末UTC20先结束，再映射共同决策。美股交易周月末按纽约收盘。未完成周月只用于量到既有边界的距离，无小时线。',scoring='市场与原账本诊断，不修改仓位。新增防守立项须主检验成组95%下限为正并且经济损失与事件排序的方向一致，时段及邻域不反转。独立前瞻另收。')
def convert21(x,ix,n,k):
    state,_=timeline(x,n,k)
    vol=np.r_[np.full(n,np.nan),np.lib.stride_tricks.sliding_window_view(np.diff(x),n).std(1,ddof=1)]
    st=state[ix];pivot=st[:,5].astype(int);u=st[:,0]
    assert np.all(pivot<=ix)
    lim=x[pivot]-k*u*vol[pivot]
    for end in np.unique(ix[[0,503,981,982,1180,-1]]):
        h,_=timeline(x[:end+1],n,k);np.testing.assert_allclose(state[:end+1],h)
    return np.c_[u,lim,vol[ix],x[ix],pivot,ix]
def build21():
    ds,tapes=turns.streams();z,a,b=inputs('main');assert ds==list(z['ds'])
    raw=read_json(funds.audit0/'ledger.json')['main']
    days,px,p4,assets,has=funds.third_clock(ds,raw)
    sched=clocks.du.u.official.x.PH.F.schedule(str(days[0]),'2027-03-01')
    cal=sorted(sched);ny=[t for t in cal if t>=ds[0]]
    for tf in periods:
        at=[i for i,d in enumerate(days)if tf=='D'or turns.periodkey(d,tf)!=turns.periodkey(cal[i+1],tf)]
        ind=np.searchsorted(days[at],ds,side='right')-1
        for name,y in [('third',px),('four',p4)]:tapes[name,tf]=days[at],y[at],ind
    rawP=st.diagnostic.load()
    cs=sorted(t for t in rawP['BTCUSDT'] if '2020-10-05'<=t<='2026-12-24')
    assert len(cs)==(date.fromisoformat(cs[-1])-date.fromisoformat(cs[0])).days+1
    native=np.array([[float(rawP[s][d])if j<3 or d>=clocks.splitday else np.nan for j,s in enumerate(st.diagnostic.syms)]for d in cs])
    assert np.isfinite(native[:,:3]).all()
    logret=np.diff(np.log(native),axis=0);marketprice=np.r_[0.,np.cumsum(np.nanmean(logret,axis=1))]
    obs=lambda d:d if d>='2026-12-24'or sched[d][1]>=clocks.du.u.official.x.r.closes(d) else str(date.fromisoformat(d)-timedelta(days=1))
    crypto_cut=[obs(d)for d in ny];all0=[d for d in ny if d<=cs[-1]]
    assert ny[:len(ds)]==ds
    with np.load(source/'features.npz')as A:
        assert (A['cut'][:,0]==crypto_cut[:len(ds)]).all()
    cc=np.searchsorted(cs,crypto_cut[:len(all0)],side='right')-1
    assert np.array_equal(np.array(cs)[cc],crypto_cut[:len(all0)])
    for tf in periods:
        if tf=='D':
            dates,x,loc=tapes['crypto',tf]
            more=marketprice[cc[len(ds):]]
            np.testing.assert_allclose(x[loc],marketprice[cc[:len(ds)]],atol=1.e-10)
            tapes['crypto',tf]=np.r_[dates,np.array(all0[len(ds):])],np.r_[x,more],np.arange(loc[0],loc[0]+len(all0))
        else:
            at=[i for i,d in enumerate(cs)if turns.periodkey(d,tf)!=turns.periodkey(str(date.fromisoformat(d)+timedelta(days=1)),tf)]
            loc=np.searchsorted(np.array(cs)[at],crypto_cut[:len(all0)],side='right')-1
            tapes['crypto',tf]=np.array(cs)[at],marketprice[at],loc
    bank=dict(dates=np.array(all0),calendar=np.array(ny),cut=np.array(crypto_cut),nativeday=np.array(cs),native=native)
    for name in names21:
        for tf in periods:
            dates,x,ix=tapes[name,tf];key=name+tf
            np.testing.assert_allclose(z[key],x[ix[:len(ds)]],atol=1.e-10)
            bank[key+'cut']=dates[ix]if not (tf=='D'and name in ('crypto','three'))else np.array(crypto_cut[:len(ix)])
            for k in ks:
                r=convert21(x,ix,turns.length[tf],k)
                np.testing.assert_array_equal(r[:len(ds),0],z[key+str(k)][:,0])
                bank[key+str(k)]=r
    return bank
def side21(bank,name,k):
    return np.stack([bank[name+t+str(k)][:,0]for t in periods],axis=1)
def notices21(S):
    return np.flatnonzero((S[:-1,0]==1)&(S[1:,0]==-1)&(S[1:,1:]==1).all(1))+1
def outcome21(S,i,h=22):
    pick=lambda ix:int(ix[0]+1)if len(ix)else h+1
    v=S[i+1:i+1+h];assert len(v)==h
    fx=pick(np.flatnonzero(v[:,0]>0));sp=pick(np.flatnonzero((v[:,1:]<0).any(1)))
    typ='open'if min(fx,sp)>h else 'tie'if fx==sp else 'repair'if fx<sp else 'spread'
    return typ,fx,sp
def run():
    tape21.mkdir(exist_ok=True);freeze(tape21,proto21());print('sealed',flush=True)
    bank=build21();old=data(turns20,'events');records=[];seen=[]
    for name,k in product(names21,ks):
        S=side21(bank,name,k)
        for i in notices21(S):
            day=bank['dates'][i]
            group0='bridge' if i>1300 else 'partial' if i+22>1300 else 'cross'if i<982<i+22 else 'early'if i<504 else phase_name(i)
            label,fix,spread=outcome21(S,i)if group0 in ('early','pre','post')else ('pending',None,None)
            if group0 in ('pre','post'):
                match=[r for r in old if r['asset']==('v7'if name=='semi'else name)and r['k']==str(k)and r['day']==day]
                assert len(match)==1 and match[0]['first']==label,(name,k,day)
                seen.append(match[0])
            records.append(dict(name=name,k=k,day=day,i=i,phase=group0,first=label,fix=fix,spread=spread))
    assert len(seen)==len(old)
    for c in cost:
        z,a,b=inputs(c);s=dict(np.load(rolesdir/(c+'.npz')))
        net=s['net'];p=s['power']
        due=np.maximum(b['exits']-b['closed'],0)
        np.testing.assert_allclose(s['Dv'][21:,:,1],due[20:],atol=1.e-5)
        bank[c+'Due']=np.vstack([np.zeros(3),due])/size
        bank[c+'Net']=net/size;bank[c+'Power']=p;bank[c+'Gross']=s['gross'];bank[c+'Roles']=s['D']
        bank[c+'Keep']=s['Dv'][:,:,5]
        bank[c+'Old']=np.r_[0.,a['roll'][:,16]/size]
    rowsave(tape21,'notices.csv',records);store(tape21/'clock.npz',**bank)
    finish(tape21,dict(count=len(seen),dates=len(bank['dates']),forward=0));print(verified(tape21))
if __name__=='__main__':run()
