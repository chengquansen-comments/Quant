"""Frozen SV01 full-portfolio study with an unchanged J01, ablation and exposure controls."""
from replay_r2 import *
import time
MATCH=ident('constant-gross');DIR=ident('constant-sector')
def protocol():
    active=wx.registration.configuration()
    assert active['strategy']==BASE and not active['orders_enabled']
    for name,h in wx.read_json(du.inputs.out/'results.json')['results']['cache'].items():
        assert wx.digest(du.inputs.raw/name)==h
    parents={q.name:wx.verify(q)for q in [clock,daily,market,feat,solo,prior,s.panel,du.inputs.out,jm.root,f.root,f.extra]}
    assert parents[prior.name]=='9f04a63a3fad3c780a6e4b1e4ca93d99cfef1c556ab06175a23f131246f947ac'
    files=[HOME/n for n in ['study.py','replay.py','signal_sv.py','replay_r2.py','study_r2.py']]+[UP/n for n in ['measure.py','robust.py','strategy_r2.py']]+[Path(m.__file__) for m in [du,du.guard,du.settled,f,nt,jm,robust.g]]
    return dict(strategy_id='Z8.SV01',strategy_version='0.1.0',baseline=BASE,controls=[BASE,MATCH,DIR],
      variants=spec,capital={'normal':100000,'fixed':75000,'native':75000,'standalone_index':1.},
      costs={'main':.001,'stress':.003},windows=['2021-10-06','2025-09-05','2026-07-29','2026-12-10'],
      execution='保留原J01三仓日级组合与库存模拟，只研究V7外层。10万复利主账，另7.5万归位与94期原生合约归位。原345、195、351。V7长窗按已有日净收益、当日目标与换手同比，额外调拨成本归V7，不把当日额度再贷给别仓。原生以未平库存与原预算较大者占用，按真实模拟委托估计。加密参与率1%/0.5%，第三仓长窗次开盘代理，分钟不能产生信号。',
      data_visibility=dict(first=wx.digest(failed/'protocol.json'),interruption=wx.digest(failed/'failed_run.json'),repair='首次运行在首条路径前中止。改为有观察回调才转发、常数配平不当作原版核验、配平重试保留各自原规模。策略与判据不变。',parent=parents,code={p.name:wx.digest(p)for p in files},registration=active['source'],
        git='fc7dd769d812c66e838f7397f562b1bfe6ccebbc',clock='旧历史共同日，纽约完成收盘与已完成加密日线，不回填新时钟。t日收盘只解释随后一期。SPY与两个ETF按历史交易日对齐，后采集历史档非实盘版本记录。'),
      parameters=dict(primary=K,family=family,neighbors=neighbors,events=groups,shocks=shocks,
        mechanism='行业上涨可持续，但创新高后两尺共同跌回突破前且落后于大盘预期时，新增同向风险可能放大亏损；连续下行能量恶化才进一步减持，双尺修复分段恢复。若上涨损耗覆盖避免损失，或同名义与延迟下失效则否定。WX势能预测未获许可。五行逐项对照，不计总分。',
        support='已见历史，只据事件数选标准周期。主成本无SPY、样本序号≥85、突破失守且行业和残差同负106日73连续段，隔21日得24次。15/21/30期对应88/73/63段，3/5/7日观察窗53/73/83段，42/63/84期估计72/73/71段。首段与持续确认独立评估；初始2.5点、最大7.5点，不用稀少的尾部反调上限。',
        signal='主版：SOXX、SMH之一收盘严格高于此前21日最高收盘，记录各自前高。未来5个共同收盘内以此前最近一次为准，两者均低于该前高且等权日对数变化为负、扣前63期β×同期SPY变化后仍负。无SPY且未扣预留的V7方向为正。压力首日若原方向目标上升，限制倍率2.5点；连续压力且21日上行均方根低于5日前、下行高于5日前时每次再降2.5点，至多3档。双涨且残差正恢复一档，连续无压力满5日起也可逐档退出保护。再次失败重新按连续规则处理，已收紧时不重复加首档。退出适用范围还原底层许可，不提升原上限。',
        controls='new仅首档，stock仅持续，no-energy移除上下行变化确认，no-market仅行业跌，unit-beta取1，slow连两次修复，repair只要双涨，negative取消突破失守条件，heat把能量要求提前，pair限SOXS与SOXL同向。邻域为高点15/30、观察3/7、β窗42/84、步长2/3点。逐个单尺替代与去大盘对照。constant-gross/sector 用主版相对基准平均名义或行业方向初估，逐项整账重放迭代至差≤0.0001或最多3轮。事后归因，不得当可交易基准。',
        impact='五行：外尺21/63成功修复前5期V7净贡献与失败，V7基准正贡献日捕获，日历水下均方根，共同期最差5%尾损与深回撤，未成、额外换手、基准V7独立10%回撤后谷底前三期贡献差。周期按WX02。另按实际作用日、正负、年度、最大单日、账户净值高水位分组。对照三仓及原V7按日净收益归一代理。最大单日检查为事后归因，不作先验。',
        validation='z2-robustness@1.0.0。主压较小共同收盘Calmar排序，主版本固定。6/8块PBO，DSR与累计至少2808+本族敏感性，非重叠126/252正反、13段逐次及前三交叉撤回、逐年撤回、从126训练至631之前隔一日，扩展与504滚动，每126重选。旧历史完整族未知，无独立前瞻。普通及更严20点年化或5点回撤双成本约束均列。'),
      scoring='两成本同时相对J01及等名义改善Calmar与净复利、回撤不恶化、原稳健性通过才值得提审。单项木火土金水改善只作取舍。不自动晋升。')
def init(state):
    f.boot(state)
    a=sources()
    for c in costs:
        np.testing.assert_allclose(du.control[c]['dyn25'],a[c],atol=1.e-11)
def job(args):
    c,k,t,sch,ratio=args
    path=out/'parts'/(c+'_'+k.split('@')[0]+'_'+t+'.npz')
    stamp=wx.digest(out/'protocol.json')
    if path.exists():
        with np.load(path)as z:
            assert z['stamp'].item()==stamp
            return {h:z[h]for h in z.files if h!='stamp'}
    p=replay(c,BASE if ratio is not None else k,t,sch,ratio)
    buf=io.BytesIO();np.savez_compressed(buf,stamp=stamp,**p)
    wx.atomic_write(path,buf.getvalue())
    return p
def execute():
    out.mkdir(exist_ok=True)
    wx.freeze(out,protocol());print('frozen',wx.digest(out/'protocol.json'),flush=True)
    aux=sources();ds=aux['dates'].tolist();data={};log=[];start=time.time()
    def batch(items):
        done=[pool.submit(job,q)for q in items]
        for (c,k,t,sch,ratio),future in zip(items,done):
            assert (c,k,t)not in data
            data[c,k,t]=future.result()
            log.append(dict(index=len(log),cost=c,key=k,scenario=t,plan=sch or {},constant=ratio))
            if len(log)%8==0 or len(log)<4:print(len(log),int(time.time()-start),flush=True)
    def jobs(keys,tags):
        return [(c,k,t,None,None)for k in keys for c in costs for t in tags]
    def matched(ks,tag):
        def avg(q,k):
            return (q['gross'][:,1] if k==MATCH else 3*(q['target'][:,5]-q['target'][:,4])).mean()
        todo=[]
        for c in costs:
            for k in ks:
                v=avg(data[c,K,tag],k);b=avg(data[c,BASE,tag],k)
                todo.append((c,k,tag,None,min(1.,v/b)))
        for j in range(3):
            batch(todo)
            later=[]
            for c,k,t,sch,z in todo:
                val=avg(data[c,k,t],k);goal=avg(data[c,K,tag],k)
                if abs(val-goal)>1.e-4 and j<2:
                    later.append((c,k,tag+'_match'+str(j+2),None,min(1.,z*goal/val)))
            if not later:break
            todo=later
    state=f.prepare()
    with ProcessPoolExecutor(3,initializer=init,initargs=(state,))as pool:
        batch(jobs(family,['normal']))
        matched([MATCH,DIR],'normal')
        test=jobs([BASE,K],shocks)+jobs([BASE,K,ident('new'),ident('stock'),ident('no-market')],['fixed'])
        sw=robust.analyze(ds,data,family,neighbors,groups,True)
        for c in costs:
            for label,sch in sw.items():test.append((c,K,label,sch,None))
            for j,(lo,hi) in enumerate(groups):test.append((c,K,'omit'+str(j),{lo:BASE,hi:K},None))
            for yr in sorted(set(d[:4] for d in ds[:-1])):
                v=[i for i,d in enumerate(ds[:-1])if d[:4]==yr]
                test.append((c,K,'year'+yr,{min(v):BASE,max(v)+1:K},None))
        for ref in costs:
            d=np.log(data[ref,K,'normal']['nav']/data[ref,BASE,'normal']['nav'])
            impact=[d[h]-d[l] for l,h in groups]
            schedule={}
            for j in sorted(sorted([i for i,x in enumerate(impact)if x>0],key=lambda i:-impact[i])[:3]):
                l,h=groups[j];schedule[l]=BASE;schedule[h]=K
            for c in costs:test.append((c,K,'remove3_'+ref,schedule,None))
        batch(test)
        matched([MATCH],'fixed')
        batch(jobs([BASE,K,ident('new'),ident('stock'),ident('no-market')],['native']))
        matched([MATCH],'native')
    for row in log:
        p=data[row['cost'],row['key'],row['scenario']]
        for h,x in p.items():
            if h in ('nav','cal','gross','legs','sv','turn','book','target','fees','held','filled','start','marked'):
                aux[f"{row['index']}_{h}"]=x
    buf=io.BytesIO();np.savez_compressed(buf,**aux)
    wx.atomic_write(out/'paths.npz',buf.getvalue())
    write_frozen(out/'index.json',log)
    print('finished',len(data),flush=True)
if __name__=='__main__':
    try:execute()
    except Exception as err:
        if (out/'protocol.json').is_file() and not (out/'failed_run.json').exists():
            write_frozen(out/'failed_run.json',dict(protocol_sha256=wx.digest(out/'protocol.json'),error=str(err)[:400]))
        raise

