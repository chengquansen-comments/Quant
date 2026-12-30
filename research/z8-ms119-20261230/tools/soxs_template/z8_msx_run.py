"""MS81–87 isolated strategy research on the MS69 ledger."""
from . import z8_msz_run as source,z8_msz_engine_r2 as engine0,z8_msv_adapter as adapter0
from .z8_msz_run import (np,Path,sys,json,inspect,hashlib,math,lru_cache,time,NS,eng,rt,proxy,ms,a,z,h,m,j,rb,days,dates,blocks,COST,N,CUT,LAUNCH,ROOT,spans,S,tab,rec,writer,freeze,read_json,digest,verify,atomic_write,finish,fail,ProcessPoolExecutor,pressure28,scenes,check0,done,valid,asdict,base,Rule,run0,legacy,oldrisk,guard,old,adapter,seed,book,core,compare,patch,ref,levels,parent,sheet,conditioned,same,counter)
from .z8_msx_policy import Test,approve,cap,replace
H=ROOT/'z8-ms81-87_20261230'
CAT=ROOT.parent/'backtest_catalog'/H.name
D=H/'00-map';P=H/'01-paired';E=H/'02-hazards';U=H/'03-controls';A=H/'04-audit'
refs=['69L','69J','R','JLR96']
trials={str(i):Test(policy=t) for i,t in enumerate(['L','net','drift','dual','both','edge','vOnly'],81)}
roles={'81':'关闭改动复现MS69L','82':'提前计入将结转的净义务','83':'对加密存量预留漂移','84':'同时计净义务与漂移','85':'V7 受限时统一两核新增','86':'只在原限新日计净义务和漂移','87':'只把竞争结果施于 V7'}
centers=list(trials)[1:]
for k in centers:
    for n,t in [('a',.85),('b',.95)]:
        trials[k+n]=replace(trials[k],ceiling=t)
names={k:'Z8.MS'+k+'@0.1.0'for k in trials}|{k:source.names[k]for k in refs}
ver={k:names[k]for k in refs}
def lock(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msx_*.py'))}
    src.update({Path(t.__file__).name:digest(Path(t.__file__))for t in [source,engine0,adapter0,ref,levels,parent,adapter,seed,base,run0,parent.prior,legacy,oldrisk,rt.motor,rt.motor.base7,guard,rb,proxy,eng,old]})
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=names['69L'],controls=ver,variants=ids or ver,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},clock='z8-window@1.0.0 纽约日线与UTC20按原短市截止。只用已完成收盘和实持、未平义务。下一时段收益只用于结算。'),
        execution='固定75000 U，复合收益指数。109期代理，2021-10-06按库存差成本衔接原1300期。加密345、V7按冻结的内层成交和独立外部缩放、第三仓次开。独立原生94期按合约订单成交。',scoring='双成本较低共同收盘Calmar排序，日历回撤与深度时间分列，z2-robustness@1.0.0。全部已见历史，不晋升。'))



@lru_cache(60)
def get(c,k):
    if k in refs:return source.get(c,k)
    return eng.load(P/f'{c}-{k}.npz')
def original(c,k,s):return source.raw(c,k,s)
def points(c,k,s):
    if k in refs:return original(c,k,s)
    folder=P if s in ('normal','half','half3')else E
    return eng.load(folder/f'{s}-{c}-{k}.npz')
@lru_cache(None)
def endpoints():
    # At approval the original net obligation is already known. Expose that value
    # to the new gate instead of reading any future ledger row.
    fns={}
    for name,needle,insert in [('late','self.memory,guard.stress)','self.memory,guard.stress,self.net.copy())'),
        ('early','bonus,memory,guard.stress)',"bonus,memory,guard.stress,np.asarray(state['next_v7']))")]:
        f=getattr(adapter0,name)
        src=inspect.getsource(f)
        assert src.count(needle)==1,needle
        ns=dict(vars(adapter0))
        exec(compile(src.replace(needle,insert),'<prior obligation>', 'exec'),ns)
        fns[name]=ns[name]
    layer=NS(**fns)
    hooks=NS(**(vars(cap)|dict(permit=approve)))
    return tuple(m.d.locally(getattr(engine0,k),models=trials,cap=hooks,adapter=layer)for k in ('late','early'))
def late(c,k,s='normal',scale=None,route=None):
    return endpoints()[0](c,k,scene=s,scale=scale,route=route)
def full(c,k,scale=None,route=None):
    x,t=late(c,k,scale=scale,route=None if route is None else route[CUT:])
    y,t['early']=endpoints()[1](c,k,scale=scale,route=None if route is None else route[:CUT])
    return eng.join(x,y),x,t
def low(k,ph='full'):return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def keep(k,ph):
    for c in COST:
        row=compare(get(c,k),get(c,'69L'),ph)
        if row['cagr']<row['otherCAGR']-1.e-10 or row['cm']<row['otherCM']-1.e-10 or row['dd']>row['otherDD']+1.e-10:return False
    return True
def safe(k):
    for c in COST:
        for s in ('normal','half','half3'):
            r=sheet(points(c,k,s),1.3)
            if any(max(r[t])>=1 for t in ('decision','submission','fixed','equity')):return False
    return True
def champion():
    safe0=[k for k in centers if safe(k)]
    return max(safe0 or centers,key=lambda k:(sum(keep(k,v)for v in ('full','pre','post')),low(k)))
def picks():return list(dict.fromkeys([champion(),max(centers,key=low),'84']))
def design():
    binding=source.CAT/'MSZ.binding.json'
    assert digest(binding)=='c3a9a80d379b13e42be5e35bd39e766e00ae4f9ade2d0fbb65827b9a359a9422'
    for name,sha in read_json(binding)['seals'].items():assert valid(source.H/name)==sha
    lock(D,'MS81-map',[source.D,source.P,source.A,source.ref.P],dict(parent=digest(binding),versions={k:asdict(t)for k,t in trials.items()},roles=roles,groups=blocks,
        motivation='已见加密减半与第三仓半量缺口集中2024年2月、11月。检验在批准前同时考虑将结转的风险义务与同向漂移，能否只占用新增许可而不损害趋势。若只对这两段有效、撤回失效或常规年化和回撤未守住即否定。',
        rule='不加指标和跨日状态。每个版本先完整遵守原69L。净义务用做出本次许可之前已有的当期净请求减拒绝量。漂移为对加密已占额做1.10倍压力计量，沿用原体系十个点的余量，不预测方向。82、83分别单测，84合并，86仅限原V7已受阻时。85仅原限新时改两核同批许可，87只改V7比例；在途和未卖均不释放本金。提前拒绝不保证已有仓能退出。',
        bounds='主90%，a/b为85%/95%，只检验邻域。基于已有边界，原高压样本稀疏，仅硬约束新增，其他恢复和分步规则不变。按MS69L首要比较，MS69J独立参照，正式R、JLR96辅助。必须连续三段两成本年化不降、日历回撤不深、共同收盘Calmar不降。常规、加密减半和第三仓半量1.3倍四时点无缺口优先，然后按达标窗数与低Calmar选复核。另查全窗低Calmar最高项与预设84，完整六场景与原生重开、1.1/1.3/1.5冲击、极端日期逐日并集；不能把同日期重复当证据。实盘订单与生产设置不变。',
        review='全部正常双成本与逐仓名义匹配。入选者重演高侧同总名义（容差0.001最多四次）、跨成本撤最佳和前三，撤两次已知缺口月份。按原14段、年度、季度、126与252首尾、扩展和滚动504隔一期、累计同窗去重6/8块PBO与DSR。保护须不新增超限，消除已知缺口，迟一期、同敞口及撤最大均占优；不足不晋升。可用数据截止2026-12-10。'),names)
    rows=[];evidence=[]
    for c in COST:
        for k in ('69L','69J'):
            for s in scenes:
                if s=='native':continue
                x=original(c,k,s);f=x['approval'];z0=sheet(x,1.3)
                for stage,v in z0.items():
                    if stage=='upper':continue
                    for cutoff in [.80,.85,.90,.95,1.]:
                        ix=np.flatnonzero(v>cutoff+1.e-10)
                        rows.append(dict(cost=c,key=k,case=s,stage=stage,limit=cutoff,above=len(ix),below=len(v)-len(ix),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
                    for i in np.flatnonzero(v>=.95):
                        evidence.append(dict(cost=c,key=k,case=s,stage=stage,day=dates[i+CUT],end=dates[i+CUT+1],pressure=v[i],old=f[i,0],equity=S+x['book'][i,0],vDebt=sum(abs(x['conservative'][i,4:7])),third=x['book'][i,5],addFraction=x['limits'][i,2]))
    tab(D/'coverage.csv',rows);tab(D/'baseline.csv',evidence)
    done(D,targets=centers)
def worker(c):
    for k in trials:
        v,x,b=full(c,k)
        if k=='81':
            same(v,get(c,'69L'),'compound')
            for key,original0 in x.items():np.testing.assert_array_equal(original0,original(c,'69L','normal')[key],err_msg=key)
        h.store(P/f'{c}-{k}.npz',**v)
        if k in centers or k=='81':
            h.store(P/f'normal-{c}-{k}.npz',**x,**b)
            for s in ['half','half3']if k!='81'else []:
                y,f=late(c,k,s)
                h.store(P/f'{s}-{c}-{k}.npz',**y,**f)
        print(c,k,round(low_single(c,k),5),time.strftime('%H:%M:%S'),flush=True)
def low_single(c,k):return z.metric(get(c,k),0,N)['calmar']
def run():
    if not (D/'results.json').exists():design()
    valid(D)
    lock(P,'MS82-87',[D,source.I,source.P],dict(roles=roles,stages=['normal','half','half3'],controls='81关闭新增干预，原母版逐值复核。'),names)
    with ProcessPoolExecutor(2)as ex:list(ex.map(worker,COST))
    tab(P/'screen.csv',[dict(key=k,low=low(k),safe=safe(k),**{v:keep(k,v) for v in ('full','pre','post')})for k in centers])
    done(P,leader=champion(),review=picks())
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P if (P/'protocol.json').exists()else D,e);raise
