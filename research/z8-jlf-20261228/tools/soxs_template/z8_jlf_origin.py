"""JLS61-64. Research-only inventory risk on JLR96's full account."""
from .z8_jlk_audit import *
from . import z8_jlk_audit as lab5
def path6(tag):return R/('z8-jlf-'+tag+'_20261228')
attr=path6('origin')
common6=dict(benchmark='JLR96 为研究母版，另与正式只读 JYP06 和 JPL37 对比。不修改登记或交易。复用统一账本、原351投票、三分账V7、原195第三仓和压力保护，删改项单列。',
 clock='2021-10-06 到 2026-12-10 共1300期，分界2025-09-05，982/318。固定75000 U，逐期净收益复合成指数。原交易日历和UTC20加密日线与纽约收盘均完成后决策，既有08时流程与第三仓次开。分钟仅估成交。主压10/30基点及原资金费、调拨、交易与占用成本。原生94期另起账。全部已见历史，独立前瞻零。',
 score='以双成本中较低的共同收盘Calmar作为唯一排名指标，不放宽z2-robustness@1.0.0。上限20组32项。两档分别要求Calmar严格提高、年化不降、日历最大回撤不增。另列20%次数、深度天数和原DEEP净贡献，不让分项替代主指标。',robust=principles['robustness'])
def lock6(f,tag,m,details,links):
    official.identity();f.mkdir(exist_ok=True)
    p=read_json(lab5.auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLF-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*ctrl,*m]},baseline=version(parent),controls={k:version(k)for k in ctrl},parameters=dict(models=m,events=old.blocks,windows=spans,details=details,rules=common6),scoring=common6['score'])
    p['data_visibility'].update(links6={a.name:verified(a)for a in sorted(set(links))},scripts6={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jlf*.py')})
    freeze(f,p);print(f.name,flush=True)
def clone61():
    # Track the actual incremental next-open purchases before the broker state advances.
    anchor='        net=sum(pl.values())-eq*resize*d.fee-carry_cost'
    line=anchor+"""
        gate.increments.append(sum(max(0.,units[s]-q.get(s,0.))*(d.cl[s][i+1]-op[s]*(1.+d.fee+.25*rate/365.25)) for s in universe))"""
    body=only(inspect.getsource(prep34),'    def native_bind():',f'    edit[{anchor!r}]={line!r}\n    def native_bind():')
    g=dict(prep34.__globals__);exec(compile(body,'<third cash>','exec'),g)
    return g['prep34']
def enriched(c):
    getter=inspect.getsource
    def observe(fn):
        src=getter(fn)
        if fn is prep34.__globals__['build']:
            src=only(src,'    return z\n',"""    z['snap']=np.array(watch.data)
    z['journal']=np.asarray(y.source['fills'])
    return z
""")
        return src
    third=[]
    class Observe(emergency()):
        increments=third
    # Clone only the JLR96 closure so the previous admissions remain unaltered.
    fn=d.locally(settled,layer=d.locally(layer,prep34=clone61()),emergency=lambda:Observe)
    with patch.object(inspect,'getsource',observe):x=fn(c,netset[parent])
    y=ledger(c,parent)
    for key in ['book','nav','cal','goal','limits','decision','conservative']:np.testing.assert_allclose(x[key],y[key],atol=1.e-7,rtol=1.e-10)
    assert len(third)==1300 and x['snap'].shape[0]==1301
    return x,np.asarray(third)
def coin_ledger(x,c):
    # For every period begin from the actual opening inventory. Exclude all
    # positive fills, including outstanding buys. Keep sales bounded by old units.
    bars,rates,terms=d.du.market[:3]
    end=np.array([v[3]for v in terms]);fee=d.du.u.COST[c]
    s=x['snap'];j=x['journal'];pos=s[:-1,0,:4].copy()
    full=pos.copy();pn=np.zeros_like(pos);allp=pn.copy()
    for i,(t,e) in enumerate(zip(np.r_[0,end[:-1]],end)):
        ret=s[i+1,1,:4]-s[i,1,:4]-rates[t:e,:4].sum(0)
        pn[i]=pos[i]*ret;allp[i]=pn[i]
    for oid,b,stamp,px,v in j:
        b=int(b);stamp=int(stamp);i=int(np.searchsorted(end,stamp,side='right'))
        if b>=4 or i>=len(end):continue
        def value(q):return q*(s[i+1,1,b]-px-rates[stamp:end[i],b].sum())-abs(q*px)*fee
        allp[i,b]+=value(v);full[i,b]+=v
        if v<0.:
            amt=max(v,-max(0.,pos[i,b]));pos[i,b]+=amt;pn[i,b]+=value(amt)
    np.testing.assert_allclose(full,s[1:,0,:4],atol=1.e-6,rtol=1.e-9)
    np.testing.assert_allclose(allp.sum(1),x['book'][:,1],atol=1.e-5,rtol=1.e-9)
    return allp,pn
def diagnose():
    ids={'JLS61':dict(method='逐期撤全部新增成交，保留原期初库存和实际可卖数量，每期独立重启。'),
         'JLS61-Vpx':dict(method='半导体新增改用调整价逐腿收盘估值作边界对照。')}
    lock6(attr,'source',ids,dict(intent='检验重亏是否主要来自旧仓，新增可能是盈利延续。事后分组最差1%、5%与全部，禁止向前使用。加密按成交时点到共同收盘扣费用及资金费，卖出不超过已有。第三仓去次开增量、费用、相应融资。V7净损益按穿透压力增量占比拆分，另算分腿价差。固定原调拨及其余现金流。不虚构V7长历史逐笔。仅当期归因，不拼接为策略收益。',input='以JLR96双成本复现为硬断言，另核对加密逐笔和账本。'),[D5,lab5.auditdir,B5])
    boot();daily=[];result=[];signals=[]
    for c in cost:
        x,t= enriched(c);p=money(x);coin,oldcoin=coin_ledger(x,c)
        s=x['snap'];held=s[:-1,0]*s[:-1,1]/size;goal=x['goal']
        keep=np.where(goal*held>0,np.sign(goal)*np.minimum(abs(held),abs(goal)),0.)
        w=stock.shock[4:];delta=(goal-keep)[:,4:]
        frac=(abs(delta)@w)/np.maximum(1e-10,abs(goal[:,4:])@w)
        adj=stock.tape8(c)['adj'][:,:3]
        proxy=np.sum(delta*(adj[1:]/adj[:-1]-1),axis=1)*size
        inc=np.c_[(coin-oldcoin).sum(1),frac*p[:,1],t]
        remained=p-inc;tot=p.sum(1)
        np.testing.assert_allclose(tot,x['book'][:,0],atol=1e-6)
        states=np.array([stock.state8(snap,size) for snap in s[:-1]])
        for i in range(len(p)):
            daily.append(dict(cost=c,first=d34[i],last=d34[i+1],pnl=tot[i],noAdd=remained[i].sum(),incC=inc[i,0],incV=inc[i,1],incT=t[i],vProxy=proxy[i],Vfraction=frac[i]))
        for ph,l,h in spans:
            for name,pl,jj in [('all',tot,inc.sum(1)),('crypto',p[:,0],inc[:,0]),('v7',p[:,1],inc[:,1]),('third',p[:,2],t)]:
                for pct in [1,5,100]:
                    n=int(np.ceil((h-l)*pct/100));ix=l+np.argsort(pl[l:h])[:n]
                    actual=pl[ix].sum();add=jj[ix].sum()
                    alt=add+(proxy[ix]-inc[ix,1]).sum() if name in ('all','v7')else add
                    result.append(dict(cost=c,phase=ph,sleeve=name,worstPct=pct,n=n,actual=actual,increment=add,noAdd=actual-add,share=(actual-add)/actual if abs(actual)>1.e-8 else 0.,altNoAdd=actual-alt,altShare=(actual-alt)/actual if abs(actual)>1.e-8 else 0.))
            for b,k in enumerate(['C','V']):
                v=states[l:h,:,b];valid=v[:,0]>1.e-9
                for label,j,levels in [('age',1,[10,12,14]),('stall',7,[5,10,12,14]),('draw',4,[.25,.50,.75])]:
                    for a in levels:
                        z=(v[:,j]>=a)&valid
                        signals.append(dict(cost=c,phase=ph,sleeve=k,field=label,line=a,valid=valid.sum(),below=(valid&~z).sum(),**count(z)))
        store(attr/f'{c}.npz',state=states,stock=s,marks=adj,net=p,inc=inc,proxy=proxy,crypto=coin,retained=oldcoin,actual=x['nav'],calendar=x['cal'])
        print(c,result[-12],flush=True)
    for name,v in [('daily',daily),('summary',result),('signals',signals)]:rowsave(attr,name+'.csv',v)
    finish(attr,dict(orders=False,forward=0));print(verified(attr))
if __name__=='__main__':
    try:diagnose()
    except Exception as e:record_failure(attr,e);raise

