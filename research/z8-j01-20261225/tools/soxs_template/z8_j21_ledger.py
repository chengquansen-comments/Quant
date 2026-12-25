"""J21. Calendar P&L of the frozen J01, with no changes to the signal or fill engine."""
from .z8_j20_run import *
from . import z3_sleeves as sv,z8_j20_run as j20,z8_j17_run as prior
from datetime import timedelta
out=root.with_name('z8-j21-ledger_20261225')
eventsdir=root.with_name('z8-j21-events_20261225')
legs=['BTC','ETH','SOL','HYPE','SOXX_short','SMH_short','SOXX_long','SMH_long','V7_other',*du.assets,'resize']
sleeves=['crypto','v7','third']
cuts=[5,10,15,20]
def aggregate(v):
    return np.stack([v[...,:4].sum(-1),v[...,4:9].sum(-1),v[...,9:].sum(-1)],axis=-1)
def protocol():
    p=read_json(root/'protocol.json')
    for name,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(name))==h,name
    for name,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/name)==h
    for n,h in read_json(sv.RUN/'protocol.json')['data_visibility']['sources'].items():assert digest(Path(n))==h,n
    refs={q.name:verified(q)for q in (home,root,prior.root,du.inputs.out,du.panel.out)}
    refs[sv.RUN.name]=verify(sv.RUN)
    p.update(strategy_id='Z8.J21-legs',strategy_version='0.1.0',baseline=j1,controls=[j1],variants=[j1],
        data_visibility=dict(parent=refs,script=digest(Path(__file__)),code=p['data_visibility']['code']),
        scoring='固定J01无新参数或选优。假设频繁亏损、深回撤和恢复贡献可能来自不同腿。优先复查双成本反复成为最大拖累、去最大事件后仍高、同时保留恢复能力的方向。观察首次跨阈和首次可见共同收盘后到谷底的损失；不把事后分解当可交易收益。无独立前瞻。',
        parameters=dict(legs=legs,sleeves=sleeves,split=splitday,thresholds=cuts,
          methodology='连续日历收盘净值。相邻创新高或收复原峰之间的独立水下段共计一次，严格超过5/10/15/20，阈值嵌套另列互斥。取最后峰、首次最低值、首个收复日，未恢复按截止日右删失。以峰值权益归一，损失为负损益取反，恢复为正损益，保留超额收复。全程以峰日归段，跨界单列识别。另做入篮日重置的独立前后窗及真实损益截断。所有贡献为峰值百分点，加总只衡量历史负担，不是账户回报率。V7按冻结四腿加残差，第三仓含核心缩放成本。'))
    return p
def crypto(y,c):
    a=y.source;rows=a['ledger'];fills=a['fills'];prices,f,terms,tick,lot=du.market[:5]
    pos=np.trunc(y.intent[0,:4]*100000/prices[0,:4,0]/lot[:4])*lot[:4]
    pos0=pos.copy();ptr=stamp=0
    values=[];fund=[];fee=[]
    for q in rows:
        at=q[1];paid=np.zeros(4);charges=np.zeros(4)
        while ptr<len(fills) and fills[ptr][2]<at:
            _,j,h,px,amt=fills[ptr]
            assert j<4 and stamp<=h
            paid+=pos*f[stamp:h,:4].sum(0)
            stamp=h
            pos[j]=np.rint((pos[j]+amt)/lot[j])*lot[j]
            charges[j]+=abs(px*amt)*du.u.COST[c]
            ptr+=1
        paid+=pos*f[stamp:at,:4].sum(0);stamp=at
        assert np.max(abs(pos-np.array(q[5][:4])))<1.e-8
        assert abs(paid.sum()+q[9])<1.e-6 and abs(charges.sum()+q[10])<1.e-6
        values.append(np.asarray(q[7][:4])-paid-charges)
        fund.append(-paid);fee.append(-charges)
    assert ptr==len(fills)
    return np.stack(values),np.stack(fund),np.stack(fee)
def reconstruct(c):
    y=engine(c,j1);a=y.source;rows=a['ledger']
    ds=du.dates;calendar=[ds[0]]+[v[0]for v in rows]
    ix=du.ctx[c,'funded'].ix
    assert [calendar[i] for i in ix]==ds
    assert all(str(date.fromisoformat(ds[0])+timedelta(days=i))==d for i,d in enumerate(calendar))
    ref=next(i for i,r in enumerate(data(root,'metrics'))if(r['key'],r['cost'],r['scenario'])==(j1,c,'normal'))
    with np.load(root/'paths.npz')as z:
        for k in ['nav','legs','coinp']:np.testing.assert_array_equal(a[k],z[k][ref])
        np.testing.assert_array_equal(y.calendar,z['cal'][ref])
    for v,t in zip(baseline.reference(j1,c),[y.nav,y.calendar]):np.testing.assert_array_equal(v,t)
    coin,fund,fee=crypto(y,c)
    b=read_json(sv.RUN/'ledger.json')[c]
    assert b['dates']==ds
    flow=a['flows']
    scale=np.array(b['shares'])[:-1,1]*1.05*flow[:,2]*np.array([q['vratio']for q in y.trace])
    v7=np.column_stack([np.array(b['parts'])[:,4:],np.array(b['remainder'])[:,1]])*scale[:,None]
    third=np.array([[q[s+'_pnl']for s in du.assets]+[-q['resize']*q['equity']*du.u.COST[c]] for q in y.trace])
    pnl=np.zeros((len(coin),len(legs)));pnl[:,:4]=coin;pnl[ix[1:]-1,4:]=np.column_stack([v7,third])
    common=np.add.reduceat(pnl,ix[:-1],axis=0)
    errors={}
    for key,u,v in [('coins',common[:,:4],a['coinp']),('sleeves',aggregate(common),a['legs']),('calendar',pnl.sum(1),np.diff(y.calendar)),('v7',v7.sum(1),flow[:,0]),('third',third.sum(1),flow[:,1])]:
        errors[key]=float(abs(u-v).max());assert errors[key]<1.e-5,(key,errors[key])
    assert np.allclose(flow[:,2]+flow[:,3],y.nav[:-1],rtol=1.e-12)
    print(c,errors,flush=True)
    return calendar,ix,dict(nav=y.calendar,pnl=pnl,fund=fund,fee=fee),errors
def run():
    out.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(out):
        freeze(out,protocol())
        boot(baseline.prepare())
        entries=[];errors={};packs=[]
        for c in cost:
            ds,ix,w,err=reconstruct(c);errors[c]=err;packs.append(w)
            for i,v in enumerate(w['pnl']):
                entries.append(dict(cost=c,day=ds[i+1],start=w['nav'][i],end=w['nav'][i+1],**dict(zip(sleeves,aggregate(v))),**dict(zip(legs,v)),fee_included=sum(w['fee'][i]),funding_included=sum(w['fund'][i])))
        rowsave(out,'daily.csv',entries)
        store(out/'daily.npz',dates=ds,ix=ix,columns=legs,costs=cost,**{k:np.stack([w[k]for w in packs])for k in packs[0]})
        finish(out,dict(errors=errors,dates=len(ds),returns=len(ds)-1,forward=0));print(verified(out))
if __name__=='__main__':run()
