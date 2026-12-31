"""MS136–138 frozen falsification protocol. Historical research only."""
from .z8_mtf_proof import *
from . import z8_mtf_proof as F,z8_mtf_audit_r1 as FA,z8_mte_proof as E0,z8_mtd_proof_r1 as D0,z8_mtf_run as FR
from itertools import product
from datetime import date
home=R/'z8-ms136-138_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
plan=home/'00-plan';one=home/'01-time';two=home/'02-events-r1';three=home/'03-execution'
CAND=['129E','124E','134C'];REF=['39S','E','JLR96'];ALL=CAND+REF
ALLIDS={k:tags[k]for k in ALL}|{k:E0.fullnames()[k]for k in ('130L','130H')}
segments=dict(spans,walk=(525,N))
breaks=[tuple(map(int,r))for r in a.blocks]
costs=['main','stress']
def cls(k):return {'E':'正式 MS109b','39S':'39S','JLR96':'JLR96'}.get(k,'MS'+k)
def pick(rr,**keys):return [r for r in rr if all(r[k]==v for k,v in keys.items())]
def diag(k):return 'Z8.MS'+k+'@0.1.0'
def masks():
    return {'137B%02d'%i:[(l,r)]for i,(l,r)in enumerate(breaks)if l>=cut}
def ids():
    return {k:diag(k)for k in ['136-expand','136-rolling',*masks(),'138-train-39S','138-train-MS109b','138-train-124E']}
def sealrun(folder,stage,parents,details):
    folder.mkdir(exist_ok=True,parents=True)
    src={p.name:digest(p)for p in Path(__file__).parent.glob('z8_mtg_*.py')}
    src.update(read(FA.audit/'protocol.json')['data_visibility']['code'])
    z.freeze(folder,dict(strategy_id='Z8.MS'+stage,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=ALLIDS,variants=ids(),capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},
        parameters=dict(focus=ALLIDS['129E'],details=details,controls=ALLIDS,base=asdict(parentRun.cfg('129E')),earning=asdict(parentRun.cfg('124E')),repair=asdict(F.cfg('134C'))),
        data_visibility=dict(inputs={str(t.relative_to(R)):z.verify(t)for t in parents},code=src,clock='纽约共同日线与 UTC20 按冻结策略，月前预热。所有分钟仅供成交及风险模拟，固定7.5万U执行，净收益连乘。2021-05-03至2026-12-10，前109期保留代理。'),
        execution='SV44-live/plainStep 半导体仓。两币参考交接、资格与账本分开，日内不增交易点。双费率及原资金费，未成交与结转仍占用。无实盘。',scoring='按三轮总方案，双成本较低共同收盘 Calmar，日历回撤，z2-robustness@1.0.0 原门槛。已见历史，材料不足不得判合格。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))



def frozen():
    if check(plan):return
    official.identity()
    prior=[]
    for engine,label,expected in [(base124,'MS125','ca3c047db9d7add8696a8d9694b8aa7164393a3ccf4df906f490d51014599e1a'),(parentRun,'MS130','27595e28860b3943444a68444acafae98caf8413d01ac5bb7dbbfa99c2bab372'),(FR,'MS135','9122dfe6da42f522f1aabd1741dbfa95188dc75a0b1d7492a23ec5e5e6a8bb6a')]:
        f=engine.cat/(label+'.binding.json')
        assert digest(f)==expected
        binding=read(f)
        for name,h in binding['seals'].items():
            folder=engine.home/name
            assert engine.check(folder)and z.verify(folder)==h
            prior.append(folder)
        assert digest(engine.home/'report.md')==binding['report']
    assert train==922 and cut==109 and len(breaks)==14 and breaks[0]==(0,cut)
    assert all(x[1]==y[0] for x,y in zip(breaks,breaks[1:]))and breaks[-1][1]==N
    sealrun(plan,'136-138',prior,dict(
        logic='三轮抗过拟合，不改策略。验证 MS129E 以限制新申请换取的防守是否稳定，MS124E 的收益能否跨阶段维持，MS134C 恢复的增量是否依赖少数事件。单列三个候选相对正式 MS109b、39S、JLR96 及收益母版，重点129E。已见历史，独立前瞻0。上轮全部失败保留。',
        time='MS136，126和252日全相位，首尾先验门槛另列，至少4窗统计，按其余所有偏移检验边界敏感性，不合并投票。滚动及扩展504期起，隔离21期，每126期按训练双成本低Calmar在129E、124E、134C中重选，平手按该顺序，仅作历史诊断，动态换仓保留前态。开始前129E，比较固定路径。六八块PBO看6个预设对照、上轮累计627项和上轮21项，双档自相关校正DSR。除固定对照外不新选优。HYPE分界2025-09-05，原执行段按109期切开。',
        events='MS137，主对象相对124E逐段撤掉MS129E机制，按原14组中的13个有效段重新走两币预演和正式模拟，含状态反馈。撤最佳及前三交叉复用此前重演。对各候选相对强对照按完整事件及自然年剔除净对数差做归因，全部符号翻转检验与63/126期成对循环块自助5000次，种子136000+长度。留原始及Holm校正结果。事件不必独立，仅作敏感性。',masks=masks(),
        execution='MS138，双成本各自用截至2024年末的训练段波动率，将129E对39S、MS109b、124E中训练风险高侧的核心申请倍率从1.075向下调。目标训练日收益标准差相对差0.5%以内，最多四次，以波动差最小取倍率，不用收益选。首步比例，后续割线斜率限定0.15到2倍单位变化，倍率下限0.80。锁定倍率后段不重配，报告剩余波动与平均名义差。另列已有全窗名义重演与残差。重算129E单次延迟、去油分钟边界并逐字段复核，回放130L/H邻档的加密半量。同窗六种日级压力，1.3倍不容缺口，1.5倍固定本金去重不比129E多。压力峰值距100%余量和模拟成交损益分列。',
        gates='普通门槛不豁免。累计及分段PBO不高于20%，校正DSR双档95%，126及252首尾非重叠胜率各60%，正贡献至少5段，最大30%及前三60%，相邻改善70%，撤最佳、迟一期、等名义、时序均须双档改善。原有不及格不抹去，训练匹配后后段年化、Calmar、索提诺不降，日历回撤不升。若未通过只列研究观察，禁止改正式与下单。'))
    finish(plan,selected='129E')
def metric(x,b,l,r):
    return oldb.a.stat(x,b,l,r)
def full(c,k):
    return F.data(c,k)if k in ALL else E0.data(c,k)
def storepath(d,f,x):
    z.store(d/(f+'.npz'),**{k:x[k] for k in ['nav','cal','rows','turn','book','goal','core','approval','limits','decision','rights','third'] if k in x})

def schedules(method):
    seq=[F.cfg('129E')]*1300;folds=[]
    for j in range(525,N,126):
        begin=0 if method=='expand' else j-525
        end=min(N,j+126)
        def score(k):return min(a.z.metric(full(c,k),begin,j-21)['calmar']for c in costs)
        k=max(CAND,key=score)
        folds.append(dict(method=method,trainStart=dates[begin],trainEnd=dates[j-21],gap=21,start=dates[j],end=dates[end],key=k,score=score(k),left=j,right=end))
        seq[j-cut:end-cut]=[F.cfg(k)]*(end-j)
    return seq,folds
def time_worker(c):
    cache={};records=[]
    for mode in ['expand','rolling']:
        seq,folds=schedules(mode);key=tuple(seq)
        if key not in cache:
            if all(t==F.cfg('129E')for t in key):v=full(c,'129E')
            else:v=F.simulate(c,'134C',F.cfg('134C'),route=seq)[0]
            np.testing.assert_allclose(v['nav'][:526],full(c,'129E')['nav'][:526],rtol=1.e-10)
            cache[key]=v
        v=cache[key];storepath(one,c+'-'+mode,v)
        for b in ALL:
            ref=full(c,b)
            for tag,l,r in [('joint',525,N),('post',1091,N),('late',922,N),*[(str(i+1),t['left'],t['right'])for i,t in enumerate(folds)]]:
                if r-l<20:continue  # The two-day tail remains inside the pooled score.
                result=metric(v,ref,l,r);other=metric(ref,ref,l,r)
                records.append(dict(cost=c,method=mode,ref=b,part=tag,l=l,r=r,otherCM=other['calmar'],otherDD=other['dd'],**result))
    save(one,'walk-'+c,records)
def event_worker(c):
    rec=[];x=full(c,'129E');y=full(c,'124E')
    for label,[(l,r)] in masks().items():
        route=[parentRun.cfg('129E')]*1300
        route[l-cut:r-cut]=[parentRun.cfg('124E')]*(r-l)
        v=parentRun.simulate(c,'129E',parentRun.cfg('129E'),route=route)[0]
        np.testing.assert_array_equal(v['nav'][:l+1],x['nav'][:l+1])
        storepath(two,c+'-'+label,v)
        inc=lambda t:(t['nav'][r]/t['nav'][l])
        total=v['nav'][-1]/x['nav'][-1]
        direct=inc(v)/inc(x)
        money=(v['rows'][:,:3]-x['rows'][:,:3]).sum(0)*S
        rec.append(dict(cost=c,event=label,start=dates[l],end=dates[r],periods=r-l,turnBack=total-1,direct=direct-1,later=total/direct-1,originalGain=inc(x)/inc(y)-1,cashDeltaCrypto=money[0],cashDeltaSemi=money[1],cashDeltaThird=money[2],vs39=v['nav'][-1]/full(c,'39S')['nav'][-1]-1,vsOfficial=v['nav'][-1]/full(c,'E')['nav'][-1]-1,**metric(v,y,0,N)))
    save(two,'withdraw-'+c,rec)
def train_vol(c,b):
    def vol(x):return np.std(np.diff(x['nav'][:train+1])/x['nav'][:train],ddof=1)
    v,w=full(c,'129E'),full(c,b)
    hi,low,k=(v,w,'129E') if vol(v)>=vol(w) else (w,v,b)
    target=vol(low)
    sz=1.075;diff=vol(hi)/target-1
    trials=[[sz,diff]];best=(abs(diff),sz,hi)
    for i in range(4):
        if best[0]<=.005:break
        slope=(1+diff)/sz
        if i:
            px,py=trials[-2]
            if abs(sz-px)>1.e-9:slope=np.clip((diff-py)/(sz-px),.15,2.)
        sz=float(np.clip(sz-diff/slope,.8,1.075))
        if any(abs(sz-t[0])<1.e-9 for t in trials):break
        if k=='E':
            late=a.entry(a.settings())[1](c,'109b','normal',scale=sz)[0]
            hi=z.engine9.splice(late,c)
        elif k=='39S':hi=base124.simulate(c,k,base124.cfg(k),scale=sz)[0]
        else:hi=parentRun.simulate(c,k,parentRun.cfg(k),scale=sz)[0]
        diff=vol(hi)/target-1
        trials.append([sz,diff])
        if abs(diff)<best[0]:best=(abs(diff),sz,hi)
    err,s,h=best
    left,right=(h,low) if k=='129E'else(low,h)
    storepath(three,c+'-train-'+b,h)
    rec=[]
    for ph,(l,r)in segments.items():
        std=lambda x:np.std(np.diff(x['nav'][l:r+1])/x['nav'][l:r],ddof=1)*np.sqrt(252)
        out=metric(left,right,l,r);other=metric(right,right,l,r)
        rec.append(dict(cost=c,ref=b,phase=ph,side=k,scale=s,error=err,matched=int(err<=.005),trials=trials,vol=std(left),refVol=std(right),refGross=other['gross'],otherCM=other['calmar'],otherDD=other['dd'],otherCAGR=other['cagr'],otherSortino=other['sortino'],**out))
    return rec
def execution(c):
    results=[]
    for k,rule in [('129E',parentRun.cfg('129E')),*E0.variants().items()]:
        for sc in (['single','omit'] if k=='129E'else ['half']):
            v,t,mm=parentRun.simulate(c,k,rule,scene='normal'if sc=='omit'else sc,minute=True,omit=sc=='omit')
            if k=='129E':parentRun.compare_path(v,E0.stresspath(c,k,sc))
            parentRun.persist(three,c,k,sc,v,t,mm)
    for b in ('39S','E','124E'):results.extend(train_vol(c,b))
    save(three,'match-'+c,results)
def run():
    frozen()
    with ProcessPoolExecutor(2)as pool:
        for d,fn,tag,note,parents in [
          (one,time_worker,'136',dict(folds={v:schedules(v)[1]for v in ['expand','rolling']},fixed=ALL),[plan]),
          (two,event_worker,'137',dict(interruption=digest(home/'02-events/failed_run.json'),revision='区分现金损益差和平均仓位字段，保持原协议。',masks=masks(),ref='124E',focus='129E'),[plan,one]),
          (three,execution,'138',dict(scenes=['single','omit','half'],base=1.075,train=train,volError=.005,neighbors=['130L','130H']),[plan,one,two])]:
            if check(d):continue
            sealrun(d,tag,parents,note)
            try:
                list(pool.map(fn,costs))
                finish(d,selected='129E')
            except Exception as err:failed(d,err);raise
if __name__=='__main__':run()
