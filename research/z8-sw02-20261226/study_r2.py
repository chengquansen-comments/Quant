"""Freeze the complete family before replay. Safe to resume only when the protocol matches."""
from strategy_r2 import *
from concurrent.futures import ProcessPoolExecutor
from tools.market.jm8_v11 import write_frozen
from collections import defaultdict
import robust, io, time, traceback
failed=R/'z8-sw02_20261226'
out=R/'z8-sw02-r2_20261226'
shocks=['delay','half','stuck','thin','cross5','thirdhalf','overlap']
def protocol():
    active=wx.registration.configuration()
    assert active['strategy']==base and not active['orders_enabled']
    parents={p.name:wx.verify(p) for p in [panel,gas,five,alt,jm.root,f.root,f.extra,wx.folder,R/'z8-sw01_20261226',du.inputs.out]}
    for name,h in wx.read_json(du.inputs.out/'results.json')['results']['cache'].items():
        assert wx.digest(du.inputs.raw/name)==h
    src=[here/n for n in ('strategy_r2.py','study_r2.py','strategy.py','study.py','robust.py')]+[Path(m.__file__) for m in (gate,du,du.guard,jm,nt,f,du.settled,du.parent)]
    return dict(strategy_id='Z8.SW02',strategy_version='0.1.0',baseline=base,controls=controls,variants=design,
        capital={'compound':100000,'fixed':75000,'native':75000},costs=dict(main=.001,stress=.003),
        windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
        execution='10万统一账户日复利为主。另固定7.5万归位和94期7.5万原生归位。旧J01日线时钟，次期开盘代理，原345、V7净序列、实际模拟库存与资金费，参与率1%/0.5%。原生三仓独立成交，原第三仓执行函数扩一列，交易点仍为日级。全窗第三仓代理不计原生资金费。保持351投票及风险检查，旧仓与目标较大者锁定。禁止重用回款。',
        parameters=dict(repair='不改信号、时钟和主对照。已完成原始路径固化哈希并重用。现金没有第三仓卖单，跳过其专有冲击。七列盘口和方向对齐。第三仓半卖按新卖出首次减半，下一连续卖出可补余量以避免无穷小仓阻塞。只在新旧同换时限制为未占预留，其他单边买入沿用原公式。重跑相关路径。',family=keys,primary=joint,neighbors=neighbors,events=groups,shocks=shocks,standard=gate.ID,
          rationale='分散趋势与限额试错可能提供独立收益。核心回升时减少承诺和提前释放闲置额应缓解延迟。若复利不如对照、回收更慢、依赖个别事件、资金费或压力侵蚀则推翻。无先验强制满仓。',
          support='已看SW01。六项126收益合资格月63/63/63/63/0/0。21期正/非正起段前四67:68、68:69、71:72、62:62；SPCX仅5:6，ANT无。气21期正101/154，转正7，126期49全正，单独稀疏。主成本核心正增量912日267段，0.025/0.05以上535/407日。按邻值观察，不选收益最优。',
          rules='设计元组依次水、木、可贷比例、确认天数、扩池。水用原上限先乘0.75，再扣两核许可总绝对名义各自正增量之和，最低0，再原爬坡。被动预留只留原余额25%。木按每月首个共同日及起点用21期累计对数变化/平方和根正第一。首次至多1点，21正连续5日且63正可用半档，10日且63/126均正整档，目标按tanh正分，最低试探1点但不超cap。每步至多加2.5点。首弱减2.5点，再弱归零，恢复按新确认与试探。跨标的先退后建；硬限额优先。仅水用原195，六项消融不纳入新天然气。同预留按对应当日同场景R和351申请，重新检查保证金和缩放，保留调拨成本。取消第三仓只归还额度，保留原无空间时351申请。全部对照真实重跑。',
          recovery='固定dyn25未扣预留目标按加密、V7各自总绝对名义增长>1e-10的共同日，另列同升。用归还版逐腿同方向新增需求为分母，目标与期末锚价库存分别核对，同方向缺口截于单腿需求，求总量比，计比对照更差天数。V7长窗仅目标。严格无影响要求两成本两核心逐事件两种缺口相对J01及归还版都不增（1e-8权益容差），另列均值，不用均值掩盖局部退步。',
          robustness='预冻结主版，不按结果选优。双成本低Calmar排序。全族6/8块PBO、DSR及2808+本族，126/252头尾，13组逐段及按每成本前三交叉撤回、按年撤回、四类代理逐项与共同替换，分别保留旧仓连续。126起训练，631起每126隔1步扩展/504回放。逐仓等均名义缩至较低者仅归因。半减、轮换卡卖、额外日延迟、减成交量、5bp穿价。另压第三仓半卖，和换仓先买旧卖不成（只用已预留增量）。',
          audit='原20点年化且日历回撤不升或5点回撤且年化不降须双成本同一条件。三对照及两种现金配对，复利主版须双成本超过原版、归还、同预留现金，同时两核心无恶化。未通过或历史/前瞻不足不晋升。',
          universe='原LLY GLD SLV BNO代理、SPCX及ANT只用各自标准合约可见期；新增NATGAS从4月2日已完成价预热，首个有原生执行档案的2026-07-29才进入观察。历史固定名单视为事后选择，不宣称在当时全市场主动发现。'),
        data_visibility=dict(failed=wx.digest(failed/'failed_run.json'),prior=wx.digest(failed/'protocol.json'),reuse={v.name:wx.digest(v) for v in sorted((failed/'parts').glob('*.npz')) if not any(t in v.name for t in ('thirdhalf','overlap'))},parents=parents,source={p.name:wx.digest(p) for p in src},registration=active['source'],
          clock='已完成共同收盘和旧加密日切，不回填12月24日新时钟。无日内信号。预热缺失排除，衍生未来标签仅事后。'))

def init(state):
    f.boot(state)

def job(a):
    c,k,tag,mode,sch,sub,paired=a
    stamp=wx.digest(here/'strategy_r2.py')
    file=out/'parts'/(c+'_'+k.replace('@','_')+'_'+tag+'.npz')
    prior=failed/'parts'/file.name
    if prior.is_file() and tag not in ('thirdhalf','overlap'):
        h=wx.read_json(out/'protocol.json')['data_visibility']['reuse'][file.name]
        assert h==wx.digest(prior)
        file=prior;stamp=wx.digest(here/'strategy.py')
    if file.exists():
        with np.load(file) as z:
            assert z['engine'].item()==stamp
            return {k:z[k]for k in z.files if k!='engine'}
    path=run(c,k,tag if tag in shocks else 'normal',sch,sub,mode,paired)
    if k==base and tag=='normal':
        if mode=='compound':
            idx=next(i for i,q in enumerate(wx.data(jm.root,'metrics')) if q['cost']==c and q['key']==base and q['scenario']=='normal')
            folder=jm.root;name='paths'
        elif mode=='native':
            idx=next(i for i,q in enumerate(wx.data(f.extra,'native')) if q['cost']==c and q['key']==base)
            folder=f.extra;name='native'
        else:idx=costs.index(c);folder=wx.folder;name='detail'
        with np.load(folder/(name+'.npz')) as z:
            for key in ['nav','cal']:np.testing.assert_allclose(z[key][idx],path[key],rtol=1e-11,atol=1e-7)
    buf=io.BytesIO();np.savez_compressed(buf,engine=stamp,**path)
    wx.atomic_write(file,buf.getvalue())
    return path

def execute():
    out.mkdir(exist_ok=True)
    wx.freeze(out,protocol())
    print('frozen',wx.digest(out/'protocol.json'),flush=True)
    dates,px,sy,*_=prices()
    for n in (0,1):
        for end in (630,982,1230):
            np.testing.assert_allclose(signal(dates[:end],px[:end-len(dates)],n)[0],marks((),n)[:end],equal_nan=True)
    state=f.prepare()
    paths={};logs=[];times=time.time()
    def batch(pool,jobs):
        skip=[];entries=[]
        for c,k,tag,mode,sch,subs in jobs:
            item=(c,k,tag)
            assert item not in paths
            linked={cash:joint,cash0:base}.get(k)
            ref=paths[c,linked,tag]['book'][:,:3] if linked else None
            entries.append((item,(c,k,tag,mode,sch,subs,ref)))
        futures=[pool.submit(job,q) for _,q in entries]
        for (item,q),future in zip(entries,futures):
            p=future.result()
            c,k,tag,mode,sch,subs,ref=q
            paths[item]=p
            logs.append(dict(index=len(logs),cost=c,key=k,scenario=tag,mode=mode,schedule=sch or {},sub=subs))
            if len(logs)%10==0 or len(logs)<4:print('paths',len(logs),int(time.time()-times),flush=True)
    def tasks(ks,tags,mode='compound'):
        return [(c,k,t,mode,None,())for k in ks for c in costs for t in tags]
    with ProcessPoolExecutor(4,initializer=init,initargs=(state,))as pool:
        batch(pool,tasks([*keys,no],['normal']))
        sch=robust.analyze(dates,paths,keys,neighbors,groups,True)
        second=tasks([base,joint,no],shocks)+tasks([base,joint,no],['fixed'],'fixed')+tasks([cash,cash0],['normal'])
        for c in costs:
            for label,sw in sch.items():second.append((c,joint,label,'compound',sw,()))
            for i,(l,h) in enumerate(groups):second.append((c,joint,'omit'+str(i),'compound',{l:base,h:joint},()))
            for y in sorted(set(t[:4] for t in dates[:-1])):
                m=[i for i,t in enumerate(dates[:-1]) if t[:4]==y]
                second.append((c,joint,'year'+y,'compound',{min(m):base,max(m)+1:joint},()))
            for k in [base,joint]:
                for i,s in enumerate([(0,),(1,),(2,),(3,),(0,1,2,3)]):
                    second.append((c,k,'replace'+str(i),'compound',None,s))
        for tc in costs:
            delta=np.log(paths[tc,joint,'normal']['nav']/paths[tc,base,'normal']['nav'])
            effect=[delta[h]-delta[l] for l,h in groups]
            top=sorted([i for i,x in enumerate(effect) if x>0],key=lambda i:-effect[i])[:3]
            sw={}
            for i in sorted(top):
                l,h=groups[i];sw[l]=base;sw[h]=joint
            for c in costs:second.append((c,joint,'remove3_'+tc,'compound',sw,()))
        batch(pool,second)
        batch(pool,tasks([cash,cash0],shocks)+tasks([cash,cash0],['fixed'],'fixed'))
        batch(pool,tasks([base,joint,no,oldpool],['native'],'native'))
        batch(pool,tasks([cash,cash0],['native'],'native'))
    print('saving',len(logs),flush=True)
    arr={'dates':dates,'assets':sy,'signals':marks((),1),'scores':signal(dates,px,1)[1]}
    for c in costs:arr[c]=state['control'][c]['dyn25']
    for row in logs:
        path=paths[row['cost'],row['key'],row['scenario']]
        for k,v in path.items():
            if row['scenario'] in ('normal','fixed','native') or row['scenario'] in shocks or k in ('nav','cal','gross','legs'):
                arr[f"{row['index']}_{k}"]=v
    buf=io.BytesIO();np.savez_compressed(buf,**arr)
    wx.atomic_write(out/'paths.npz',buf.getvalue())
    write_frozen(out/'index.json',logs)
    print('saved',len(buf.getvalue()),flush=True)

if __name__=='__main__':
    try:execute()
    except Exception as e:
        traceback.print_exc()
        if (out/'protocol.json').is_file() and not (out/'results.json').exists() and not (out/'failed_run.json').exists():
            write_frozen(out/'failed_run.json',dict(strategy_id='Z8.SW02',protocol_sha256=wx.digest(out/'protocol.json'),error=str(e)[:350]))
        raise

