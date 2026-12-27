"""WX35A. Test guidance from the five objectives before proposing another trading overlay."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from . import z8_wx04_frontiers as old,z8_wx33_report as profit,z8_wx26_flow_r2 as price
from .z8_wx01_ledger import R,verified,read_json,digest,Path,np,freeze,finish,data,store,rowsave,registration,j1,folder,study,cat,atomic_write,canonical
from datetime import date
def dest(s):return R/('z8-wx35-'+s+'_20261227')
A=dest('measure');B=dest('decision');C=dest('review')
roles='水木火土金';cost=['main','stress']
periods=[('all',0,1300),('pre',0,982),('post',982,1300)]
def config():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX35A-objectives',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=75000,costs=dict(main=.001,stress=.003),windows=['2021-10-06','2025-09-05','2026-12-10'],
        variants={'Z8.WX35-'+k+'@1.0.0':k for k in ['observed','previous','both','recent','role','growth','dual']},
        data_visibility=dict(source={q.name:verified(q)for q in [folder,study,old.details,profit.D,profit.B,price.A25,price.F25]},script=digest(Path(__file__))),
        parameters=dict(goal='先评价五项目标能否指导下一次实验。原WX04分项只作参考。用同日同成本J01配对、分期、不同市场周期、跨时期和未来非重叠区间检验。既有历史不视为新增前瞻。',
          cohort='锁定WX01的51个统一规则版本含J01，不含历史单币特例；另用WX34的T/N/G作已见机制反证，不进挑选池。不得事后挑版本补录。加密、V7为双核心，第三仓只使用原剩余额度。',
          water='加密减仓含清仓，逐日按同一任务类型的较小请求量配对，计算到下一共同收盘时已成交名义比例差。没有配对请求不评分。旧仓、清仓、未平和压力另报。不是逐币逐笔完全相同委托。无订单明细的策略不得填零。',
          wood='用独立于候选的双核心等权对数指数。在21/63均线修复状态，即价格高过快线但快线未上穿慢线的当日，统计随后一期候选相对J01净对数贡献均值，包含所有失败。旧版仅7个成功修复事件不足以指导。附5/21和42/126。没有该状态留空。',
          fire='外部指数处于扩张（价格高于快线且快线高于慢线）后一期相对净对数贡献。木火分开看。另对转弱和收缩状态归因，四类严格加总核回终值差。',
          earth='主指标为日历回撤平方均值的平方根相对J01下降量，计入深度和时间。另核最长水下时间、21期不重叠固定窗正峰值利润保留率与回吐额。不能靠低参与率推断留存能力。',
          metal='主指标为各自共同收盘最差5%日均损失的减少，另查同一批J01极端日期差值、最大日历回撤和超过10、15、20%连续独立回撤次数及恢复。保护与其反弹成本分列。不能用分位标签决定当日动作。',
          decisions='每个维度先按两档成本相对同窗J01的较小改善独立选一项。仅看过去，不调权；若没有正增量或缺数据，维持J01。并列按固定编号。对照含历史净收益首位、全候选平均和J01。另设无补偿组合门槛：双成本净终值不低，压力峰不高，水木火土金均可评价且不差于J01，至少一个严格好。只用于检验，非晋级授权。',
          validation='从252期起每126期比较随后一个完整126期。主要从起点向后分非重叠窗口，验证窗口不得跨982。末端反推和252期仅作敏感性。训练用此前全部期，另用最近252期与前后两个126期都同向的确认对照。分界另一次独立选择，用入篮前挑选，固定到入篮后，不与分折合并。检验候选功能、双成本净增、同向覆盖与是否错过可改善版本。按整段对照做单侧精确符号检验，5项目标Holm校正。判定有指导价值须双成本功能胜率至少60%、两个分段的多数完整区间均正，首尾均成立且优于单看收益的对照，校正后小于5%。时段不足、不通过者只允许定位问题，不能用于选策略。'),
        execution='基于已冻结的原始三仓净值、成交、共同收盘信号。t时状态只配对t至t+1收益。决策只看此前已成熟的成交和收益。不模拟新增策略、不使用小时线择时。',
        scoring='区分诊断、验证与准入。生存与已有义务优先，不以综合评分抵消违约或尾部风险。任何实际仓位变化仍需原策略完整验证与用户确认。')
def measures(Z,M,l,h,band=21):
    # rows correspond to a single version and cost. Reference index supplied by frozen mapping.
    ref=Z['ref'];q=slice(l,h)
    nav=Z['nav'][:,l:h+1];r=nav[:,1:]/nav[:,:-1]-1
    log=np.log1p(r);ex=log-log[ref];phase=M['mix'+str(band)][q]
    d=Z['D'];x=Z['cal'][:,d[l]:d[h]+1];dd=1-x/np.maximum.accumulate(x,axis=1)
    rms=np.sqrt((dd*dd).mean(1));mx=dd.max(1)
    tail=int(np.ceil(.05*(h-l)));es=-np.sort(r,axis=1)[:,:tail].mean(1)
    dates=np.argsort(r[ref],axis=1)[:,:tail]
    fixed=np.take_along_axis(r-r[ref],dates,axis=1).mean(1)
    b=Z['book'][:,q];o=Z['requests'][:,q];a=Z['timely'][:,q]
    both=np.minimum(o,o[ref]);rate=np.divide(a,o,out=np.zeros_like(o),where=o>1.e-9)
    def pair(p):
        amount=both[:,:,p].sum((1,2))
        return np.divide((both[:,:,p]*(rate[:,:,p]-rate[ref,:,p])).sum((1,2)),amount,out=np.full_like(amount,np.nan),where=amount>1.e-6)
    vals=dict(net=ex.sum(1),growth=log.sum(1),water=pair(slice(1,3)),flat=pair(slice(2,3)),
        matched=both[:,:,1:].sum((1,2))/75000,old=Z['stale'][:,q].mean(1)/75000,
        earth=rms[ref]-rms,metal=es[ref]-es,maxdd=mx,ulcer=rms,es=es,commonTail=fixed,
        peak=b[:,:,22].max(1),gross=b[:,:,8].mean(1)/75000,turn=b[:,:,10].sum(1),fee=b[:,:,14].sum(1),fund=b[:,:,15].sum(1))
    for n,key in enumerate(['wood','fire','weaken','decline']):
        mask=phase==n
        vals[key]=ex[:,mask].mean(1)if mask.any()else np.full(len(nav),np.nan)
        vals[key+'Log']=ex[:,mask].sum(1);vals[key+'N']=np.full(len(nav),mask.sum())
    np.testing.assert_allclose(sum(vals[k+'Log']for k in ['wood','fire','weaken','decline']),vals['net'],atol=1.e-10)
    span=(h-l)//21
    seg=log[:,:span*21].reshape(len(nav),span,21).cumsum(2)
    high=seg.max(2).clip(min=0);kept=seg[:,:,-1].clip(min=0)
    vals['keep']=np.divide(kept.sum(1),high.sum(1),out=np.full(len(nav),np.nan),where=high.sum(1)>0)
    vals['give']=(high-kept).mean(1)
    if band==21:
        for k in ['n10','n15','n20','duration','time15']:vals[k]=[]
        for v in dd:
            ix=np.flatnonzero(v<1.e-13);depth=np.maximum.reduceat(v,ix)
            for m in [10,15,20]:vals['n'+str(m)].append(int((depth>m*.01).sum()))
            vals['duration'].append(int(np.diff(np.r_[ix,len(v)]).max())-1)
            vals['time15'].append(int(sum(v>=.15)))
    return {k:np.asarray(a)for k,a in vals.items()}
columns=['water','wood','fire','earth','metal']
def get25():
    z=dict(np.load(folder/'detail.npz'));m=dict(np.load(study/'clock.npz'));ds=z['dates']
    assert np.array_equal(ds,m['dates'])
    index=data(folder,'index');idx={(q['cost'],q['key']):int(q['i'])for q in index}
    keys=[q['key']for q in index if q['cost']=='main'and not old.archive(q['key'])]
    assert len(keys)==51 and keys[0]==j1
    arr=[idx[c,k]for c in cost for k in keys]
    ref=np.repeat([0,len(keys)],len(keys))
    Z={k:z[k][arr]for k in ('nav','book','cal')}
    Z.update(ref=ref,requests=z['order'][arr,:,:,:1][:,:,:,0],timely=z['flow'][arr,:,:,0],stale=z['inv'][arr,:,4],dates=ds,D=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds]))
    np.testing.assert_allclose(Z['nav'],Z['cal'][:,Z['D']],atol=1.e-8)
    assert np.max(Z['timely']-Z['requests'])<1.e-5
    return Z,m,keys
def clean(q):
    return {k:None if isinstance(v,(float,np.floating))and not np.isfinite(v)else v for k,v in q.items()}
def run():
    A.mkdir(exist_ok=True);freeze(A,config());print('sealed',flush=True)
    Z,m,keys=get25();summary=[];cross=[];history=[]
    for ph,l,h in periods:
        for band in (21,5,42):
            v=measures(Z,m,l,h,band)
            for i in range(len(Z['ref'])):
                tag=dict(cost=cost[i//len(keys)],key=keys[i%len(keys)],phase=ph)
                if band==21:summary.append(clean(dict(**tag,**{k:x[i]for k,x in v.items()})))
                cross.append(clean(dict(**tag,band=band,**{k:v[k][i] for k in ['wood','fire','woodN','fireN']})))
    for t in range(252,1300-125,126):
        if t<982<t+126:continue
        for band in [21,5,42]:
            for l,h,stage in [(0,t,'past'),(t,t+126,'future')]:
                v=measures(Z,m,l,h,band)
                for i in range(len(Z['ref'])):
                    history.append(clean(dict(key=keys[i%len(keys)],cost=cost[i//len(keys)],cut=t,stage=stage,band=band,**{k:v[k][i]for k in columns+['net','peak']})))
    for key,x in [('roles',summary),('period',cross),('history',history)]:rowsave(A,key+'.csv',x)
    finish(A,dict(versions=len(keys),forward=0));print(verified(A))
if __name__=='__main__':run()
