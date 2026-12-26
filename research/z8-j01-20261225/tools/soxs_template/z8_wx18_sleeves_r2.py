"""WX18. Three-sleeve clocks, attribution, executed inventory and budget flows on frozen J01."""
from .z8_wx17_order import *
from . import z8_wx17_flow_r2 as wf,z8_wx12_native_exits as live,z8_j31_verify as verify31,z2_sharing as sharing
from .z8_wx11_reserve import du,nt
first_pass=R/'z8-wx18-sleeves_20261226'
panel=R/'z8-wx18-sleeves-r2_20261226'
relay=R/'z8-wx19-relay_20261226'
forecast=R/'z8-wx19-power_20261226'
enddir=R/'z8-wx19-synthesis_20261226'
thirdpanel=R/'z8-cashonly247-input_20261224'
shares0=R/'z3-sleeves-verified_20261219'
audit0=R/'z2-baseline-transfer-audit_20261219'
sleeves=['crypto','v7','third']
cnames=['加密','V7','第三仓']
word=['water','wood','fire','earth','metal']
def third_clock(ds,raw):
    sessions=np.array(raw['sessions']);n=len(ds)
    with np.load(thirdpanel/'main.npz')as z:
        assets=z['assets'].tolist();x=z['px'][-len(sessions):].copy()
        assert z['dates'].tolist()==ds and list(sessions[-n:])==ds
        ix=np.isfinite(x)
        np.testing.assert_allclose(np.where(ix[-n:],x[-n:],1.),z['cl'])
    assert np.all((x>0)|~ix) and ix[:,:4].all()
    # Fixed proxy set, one return enters only when both endpoints exist.
    log=np.log(x);r=np.diff(log,axis=0);covers=np.isfinite(r)
    op=np.r_[0.,np.cumsum(np.nanmean(r,axis=1))]
    four=np.r_[0.,np.cumsum(np.mean(r[:,:4],axis=1))]
    np.testing.assert_allclose(op[:np.flatnonzero(ix[:,4:].any(1))[0]],four[:np.flatnonzero(ix[:,4:].any(1))[0]],atol=1.e-10)
    return sessions,op,four,assets,ix[-n:]
def timeline_inputs(ds):
    raw=read_json(audit0/'ledger.json')['main']
    days,px,p4,assets,has=third_clock(ds,raw)
    ny=sorted(clocks.du.u.official.x.PH.F.schedule(str(days[0]),'2026-12-31'))
    assert list(days)==ny[:len(days)]
    matrices={};quiet=[]
    for tf in periods:
        at=[i for i,d in enumerate(days)if tf=='D'or turns.periodkey(d,tf)!=turns.periodkey(ny[i+1],tf)]
        days0=days[at];loc=np.searchsorted(days0,ds,side='right')-1
        assert min(loc)>=turns.length[tf] and np.all(days0[loc]<=np.asarray(ds))
        matrices['at'+tf]=np.array(at)-len(days)+len(ds)
        for name,path0 in [('third',px),('four',p4)]:
            values=path0[at]
            matrices[name+tf]=values[loc]
            matrices[name+tf+'cut']=days0[loc]
            for k in ks:
                state,ev=timeline(values,turns.length[tf],k)
                for i in [126,504,982,1180]:
                    np.testing.assert_allclose(state[:loc[i]+1],timeline(values[:loc[i]+1],turns.length[tf],k)[0])
                matrices[name+tf+str(k)]=state[loc]
                if k==2.:
                    for b,side,p,limit in ev:
                        j=np.searchsorted(loc,b)
                        if b>loc[0]and j<len(ds):
                            quiet.append(dict(market=name,freq=tf,i=j,day=ds[j],cut=days0[b],side=side,pivot=days0[p],lag=b-p,threshold=limit))
    return matrices,quiet,assets,has
def validate_panel():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    src={d.name:verified(d)for d in [cycle,flowdir,checks,evidence,ledger.out,live.short,ledger.native]}
    for d in (shares0,thirdpanel,audit0):src[d.name]=verify(d)
    for name,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/name)==h
    return src
def protocol():
    note=first_pass/'failed_run.json'
    if not note.exists():base.write_frozen(note,dict(protocol_sha256=digest(first_pass/'protocol.json'),error='原生第三仓的总请求与成交按开盘价，退出日志按信号收盘价，直接相减出现负数。统一换算到开盘价后复核。原长窗与研究判据不变。'))
    return dict(strategy_id='Z8.WX18-sleeves-r2',strategy_version='1.0.0',capital=size,baseline=j1,controls=[j1],variants={f'Z8.WX18-{s}-{t}@1.0.0':'功能和时钟'for s,t in product(sleeves,periods)},
      windows=['2021-10-06','2025-09-05','2026-12-10'],costs=du.u.COST,data_visibility=dict(first=digest(note),sources=validate_panel(),script=digest(Path(__file__)),base=digest(Path(ledger.__file__)),sleeve=digest(Path(du.guard.__file__))),
      parameters=dict(spans=spans,markets=sleeves,functions=word,
        market='加密、V7沿用WX15当时可见外部篮子的方向变化。第三仓以195六标的已有连续两次收盘报价的等权对数收益，固定四老标的另列。上市前不接收益。三个尺度分别基于共同日、已完成周、已完成月，阈值两倍过往63日/13周/6月波动，保留1.5/2.5倍对照。外部行情与账户活动分开。',
        account_clock='三仓共同账按纽约日线收盘结账，周月仅完整最后一期结账后可用。窗口为1日、1周、1月。火及水的活动记忆为5日、1周、1月，土为21日、4周、3月。标记同时可发生，预热不足不判。所有活动只在收盘后成为后期观测，旧仓不提前释放。',
        roles='水为近窗至少一次净退出兑现且最新一期无未平卖单，衡量已兑现流动性，空仓没有申请不自动算水。木为本期净增名义为正，火为近窗对子账户组合净对数贡献为正，土为最近正峰值对数利润保留至少一半，金为本期计划净降低名义为正。加密用到达估值时点的成交，V7用三腿绝对名义目标变化作代理并另列方向，第三仓用开盘成交数量变化与确认净回收。金额按本期价格估计，不以市值变动替代交易。V7目标含价格和规模效应，不推断现金。长窗缺少两仓真实档位流动性，94期原生另核。', 
        funding='本金按已冻结上游两核心份额先剔除各自盈亏漂移，再识别调拨。第三仓预留变动和额度增强单列，实际持仓与未成交义务分开。一次名义收缩与另一仓增加不能证明直接划拨。上游变化若换算7.5万按当期核心预算，非账户真实转款。'),
      execution='沿用已封存J01原共同日级决策和交易。主压固定规模、持续库存，原日线与345执行时段不变。只复算量，不改指令。原生三仓重开94期复核代理。',scoring='逐期对齐原账；结算净值、三仓各腿、已成交时间和预留均须成立。只做观察与证伪，不申请交易晋级。')
def funding(c,a,ds):
    raw=read_json(audit0/'ledger.json')[c];ref0=read_json(shares0/'ledger.json')[c]
    sh=np.asarray(ref0['shares']);r=np.asarray(ref0['returns'])
    dates,check,weights,*_=sharing.prepare(raw,c)
    np.testing.assert_allclose(sh,weights,atol=1.e-11);assert ds==dates
    # Derive size-independent active reallocation net of reference price drift.
    mark=sh[:-1]*(1.+r);mark=mark/mark.sum(1,keepdims=True)
    drift=np.vstack([sh[:1],mark])
    events={t[0]:t[1]for t in check['trades']}
    assert set(np.array(ds)[abs(sh[:,0]-drift[:,0])>1.e-8])==set(events)
    core=size-a['book'][:,4]
    budgets=np.column_stack([core[:,None]*sh[:-1],a['book'][:,4]])
    np.testing.assert_allclose(budgets.sum(1),size,atol=1.e-6)
    return sh,drift,events,budgets
def observed(y,c,assets,ds):
    # Long-window crypto: assign each fill to the period when it is known, including previous mandates filled late.
    a=y.source;terms=du.market[2];ends=np.array([t[3]for t in terms]);n=len(ends)
    bought=np.zeros((n,3));sold=np.zeros((n,3));timely=np.zeros((n,3));requested=np.zeros((n,3));exit0=np.zeros((n,3))
    for oid,j,stamp,p,q in a['fills']:
        if j>=4:continue
        index=np.searchsorted(ends,stamp,side='right')
        assert index<n
        if q>0:bought[index,0]+=q*p
        else:sold[index,0]+=-q*p
        i=a['requests'][oid][0]
        if q<0 and stamp<ends[i]:timely[i,0]+=-q*a['requests'][oid][7]
    for r in a['requests']:
        i,d,j,buy,red,flat,q,anchor=r[:8]
        if j<4:
            if buy:requested[i,0]+=q*anchor
            else:exit0[i,0]+=-q*anchor
    V=abs(a['chosen'][:,4:]);diff=np.diff(V,axis=0,prepend=V[:1])
    bought[:,1]=requested[:,1]=diff.clip(min=0).sum(1)
    sold[:,1]=timely[:,1]=exit0[:,1]=(-diff).clip(min=0).sum(1)
    base0=read_json(shares0/'ledger.json')[c]
    v7ref=np.array(base0['parts'])[:,4:].sum(1)+np.array(base0['remainder'])[:,1]
    reserve=np.array([r['reserve']for r in y.trace])
    scale=np.array(base0['shares'])[:-1,1]*1.05*size*(1-reserve)*np.array([r['vratio']for r in y.trace])
    np.testing.assert_allclose(a['raw'][:,1],v7ref*scale,atol=1.e-6)
    with np.load(thirdpanel/(c+'.npz'))as z:op=z['op'];cl=z['cl']
    prev=np.zeros(6);thirdqty=[];profit=[]
    for i,row in enumerate(y.trace):
        assert ds[i]==row['signal']
        q=np.array([row[s+'_qty']for s in assets])
        p=np.array([row[s+'_pnl']for s in assets])
        wanted=np.array([row[s+'_target']for s in assets])*size/cl[i]
        delta=(q-prev)*op[i+1];wish=(wanted-prev)*op[i+1]
        bought[i,2]=delta.clip(min=0).sum();sold[i,2]=(-delta).clip(min=0).sum()
        exit0[i,2]=(-wish).clip(min=0).sum();requested[i,2]=wish.clip(min=0).sum()
        timely[i,2]=sold[i,2]
        np.testing.assert_allclose(p.sum()-row['resize']*size*du.u.COST[c],a['raw'][i,2],atol=1.e-6)
        assert abs(q@cl[i+1]-row['actual_usd'])<1.e-5
        prev=q;thirdqty.append(q*cl[i+1]);profit.append(p)
    assert np.all(timely<=exit0+1.e-5)
    return dict(add=bought,reduce=sold,exits=exit0,bids=requested,closed=timely,third=np.stack(thirdqty),parts=np.stack(profit))
def native_check(c):
    journal=[]
    f=live.venue(c,journal)
    x,t=ledger.execute(c,'J01',native=(nt.sl,nt.dates,nt.tape,nt.ctx[c],f,size))
    q0=next(q for q in data(ledger.native,'compare')if q['cost']==c and q['key']=='J01'and q['group']=='fixed')
    np.testing.assert_allclose(x['nav'][-1]/size-1,float(q0['total']),atol=1.e-10)
    n=len(t);r=np.zeros((n,3,4));end=[v[3]for v in nt.tape[2]]
    for oid,leg,at,p,q in x['fills']:
        v=x['requests'][oid];i=v[0]
        target=int(leg>=4);tag=1 if v[4] else 0
        if at<end[i]:r[i,target,2+tag]+=abs(q)*v[7]
    for v in x['requests']:
        i,d,j,_,red,flat,q,px=v[:8]
        r[i,int(j>=4),int(red)]+=abs(q)*px
    for i,h in enumerate(t):r[i,2,0]=h['request'];r[i,2,2]=h['matched']
    for v in journal:
        i=v['i'];j=list(nt.assets).index(v['asset']);adj=nt.venue.op[i+1,j]/nt.venue.cl[i,j]
        r[i,2,0]-=v['value']*adj;r[i,2,2]-=v['filled']*adj;r[i,2,1]+=v['value']*adj;r[i,2,3]+=v['filled']*adj
    assert np.min(r)>-1.e-5 and np.all(r[:,:,2:]<=r[:,:,:2]+1.e-5)
    return [dict(cost=c,sleeve=sleeves[j],i=i,signal=nt.dates[i],day=nt.dates[i+1],add=r[i,j,0],sell=r[i,j,1],filled_add=r[i,j,2],filled_sell=r[i,j,3],net_release=max(0.,r[i,j,3]-r[i,j,2])) for j in range(3)for i in range(n)]
def run():
    panel.mkdir(exist_ok=True)
    freeze(panel,protocol());print('frozen',flush=True)
    Z=dict(np.load(cycle/'states.npz'));ds=Z['ds'].tolist()
    z,turn,assets,has=timeline_inputs(ds)
    base.boot(base.prepare())
    assert du.dates==ds and list(du.assets)==assets
    transfer=[];books=[];native0=[]
    for c in cost:
        a,v=wf.account(c)
        y=ledger.execute(c,'J01')
        np.testing.assert_array_equal(a['nav'],y.nav);np.testing.assert_array_equal(a['cal'],y.calendar)
        sh,drift,events,budget=funding(c,a,ds)
        b=observed(y,c,assets,ds)
        np.testing.assert_allclose(b['closed'][:,0],a['flow'][:,1:,0].sum(1),atol=1.e-6)
        np.testing.assert_allclose(b['reduce'][:,2]+b['add'][:,2],a['book'][:,13]*size,atol=1.e-6)
        assert not np.any(b['third'][~has[1:]]>1.e-6)
        for day,signal in sorted(events.items()):
            i=ds.index(day)
            transfer.append(dict(cost=c,day=day,i=i,signal=signal,before=drift[i,0],after=sh[i,0],delta=sh[i,0]-drift[i,0],base=budget[i,:2].sum() if i<len(ds)-1 else None))
        # All post-interval data at index t are first used on date t, never on the signal initiating that interval.
        for i,row in enumerate(y.trace):
            books.append(dict(cost=c,i=i+1,signal=ds[i],day=ds[i+1],crypto=budget[i,0],v7=budget[i,1],third=budget[i,2],
                active=sh[i,0]-drift[i,0],drift=drift[i,0],share=sh[i,0],reserve=row['reserve'],prior=row['prior'],goal=row['goal'],room=row['room'],confirmed=row['confirmed'],
                request=row['requested'],eligible=row['eligible'],settled=row['settled'],vc=row['cratio'],vv=row['vratio'],extra_c=row['extraC'],extra_v=row['extraV']))
        store(panel/(c+'.npz'),dates=ds,log=v,budget=budget,shares=sh,drift=drift,**b)
        with np.load(first_pass/(c+'.npz'))as orig,np.load(panel/(c+'.npz'))as fresh:
            for n in orig.files:np.testing.assert_array_equal(orig[n],fresh[n])
        print('ledger',c,len(events),flush=True)
    verify31.prepare_native()
    for c in cost:native0+=native_check(c)
    rowsave(panel,'native.csv',native0);rowsave(panel,'capital.csv',books);rowsave(panel,'transfers.csv',transfer);rowsave(panel,'turns.csv',turn)
    store(panel/'third.npz',dates=ds,assets=assets,available=has,**z)
    finish(panel,dict(sets=2,periods=1300,assets=assets,forward=0));print(verified(panel))
if __name__=='__main__':run()
