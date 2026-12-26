"""WX01. Independent five-objective measurement on sealed J01-family simulations."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from . import z8_jf21_efficiency as f21,z8_j30_run as base,z8_j30_engine as fixed
from .z8_jf21_efficiency import (verified,verify,digest,read_json,Path,np,root,coins,st,jd,j1,up,registration,atomic_write,canonical,cat,freeze,finish,rowsave,store,cost,spans)
from datetime import date,timedelta
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from functools import lru_cache
import json,csv
from collections import Counter
R=root.parent
folder=R/'z8-wx01-ledger_20261226'
study=R/'z8-wx02-cycle_20261226'
report=R/'z8-wx03-review_20261226'
size=75000
cases=['normal','delay','half','stuck','thin','cross5']
family=[
 ('j30','j30-fixed','j30-robust','j31-exec'),
 ('j34','j34-36','j34-36-checks','j34-36-native-r2'),
 ('j44','j44-cycle','j45-robust','j45-native'),
 ('j54','j48-54','j54-robust','j54-native'),
 ('jv','jv01-04','jv-audit','jv-native'),
 ('jv05','jv05-12','jv12-audit','jv12-native'),
 ('jt03','jt03-08','jt08-audit','jt08-native'),
 ('jd01','jd01-05','jd05-audit','jd05-native'),
 ('jf33','jf34-38','jf38-audit','jf38-native'),
 ('jf34p','jf34p','jf34p-audit','jf34p-native')]
early=['jmix195','jrob07-11','jrob12-14','j15-17','j18-20','j22-25']
def path(name):
    choices=list(R.glob('z8-'+name+'_2026122[56]'))
    assert len(choices)==1,name
    return choices[0]
def module(tag):return import_module('tools.soxs_template.z8_'+tag+'_run')
def data(d,n):return list(csv.DictReader((d/(n+'.csv')).open(encoding='utf-8-sig')))
def setup():
    active=registration.configuration()
    assert active['strategy']==j1 and not active['orders_enabled']
    sources={};mapping={};aux={};scripts={}
    for tag,name,a,n in family:
        d=path(name);p=read_json(d/'protocol.json')
        for v in [d,path(a),path(n)]:sources[v.name]=verified(v)
        keys=p['parameters']['main'if tag=='j30'else 'primary']
        assert all(k not in mapping for k in keys)
        mapping.update({k:tag for k in keys})
        lib=module(tag)
        scripts[Path(lib.__file__).name]=digest(Path(lib.__file__))
        if tag!='j30':
            assert lib.runpath==d
            if hasattr(lib,'inp') and isinstance(lib.inp,Path)and 'input' in lib.inp.name:
                sources[lib.inp.name]=verified(lib.inp)
    for name in early:
        d=path(name);sources[d.name]=verified(d)
        x=data(d,'metrics')
        aux[name]=list(dict.fromkeys(q['key']for q in x if q['cost']=='main'and q['scenario']=='normal'and q['key'].startswith('Z8.J')and q['key']!=j1 and q['key']not in mapping))
    for q in [f21.study,st.arc.out]:
        sources[q.name]=verify(q)
    assert digest(st.diagnostic.prices)==read_json(f21.study/'protocol.json')['data_visibility']['price']
    for k,h in read_json(base.du.inputs.out/'results.json')['results']['cache'].items():
        assert digest(base.du.inputs.raw/k)==h
    assert len(mapping)==59 and list(mapping)[0]==j1
    return dict(strategy_id='Z8.WX01-objectives',strategy_version='1.0.0',baseline=j1,variants=mapping,controls=[j1,up],capital=size,costs=base.du.u.COST,
     windows=['2021-10-06','2025-09-05','2026-12-10'],parameters=dict(historical=aux,spans=spans,stress=cases,systems=family,
       objective='木：21日线向上收复且21低于63的第一次机会，21期隔离。随后指数21期正向的前5期组合净对数参与和失败代价。火：全期指数净年化、上行捕获。土：水下均方根、最长水下天数、63期收益离散与换手。金：15/20%独立事件、最深回撤、尾部损失和压力越界。水：市场容量、实物库存退出和账户可回收空间分别衡量，实际模拟减仓与全平、未及时成交、第三仓占用和延迟代价。保留冲突，不做加权总分。',
       cycle='时钟为纽约共同收盘。加密当时已完成的UTC20等权对数指数与SOXX/SMH几何均价各半构成外部尺，另看分仓。价格高低于快线、快线高低于慢线划成修复、扩张、转弱、收缩。主21/63，对照5/21、42/126。当天状态只解释下一共同期收益，不做新交易。',
       potential='504期后，以截至当前的63期距高、距低、21期动量及波动和双核心21期收益差，寻找已走完且隔至少一日的21期历史路径。训练内标准化，按距离取互不重叠的12段，另看8/16。未来最大涨幅和最大跌幅分别平均，与当时已有历史均值比较四象限。真实未来仅评估。若各阶段排序不稳，仅作诊断。',
       interaction='相生五条跟踪退出、接力、趋势兑现、收益稳定、下行缓冲。相克五条看保护损失、资金迁移、旧仓占用、流动性束缚、盈利回吐。按同一组压力与市场事件比较。木火土金水系研究解释，不是市场因果。'),
     execution='还原7.5万固定规模主压、双成本与完整库存，逐点核验原权益。仅从模拟观察中提取成交与第三仓资金，原分钟数据只判断成交。补充历史10万起连续复利单列，不混排。未使用真实账户对账或交易。',
     scoring='既有回测的事后多目标再评价，所有候选沿用自身冻结版本与原验收结果。主样本为有完整同窗固定规模成交账本者。双成本、分段、五类执行扰动、同敞口原审计、历史最深事件与恢复。主压均减少15%和20%回撤次数或不增加其中一项且另一下降为深回撤方向改善；同步披露年化和最深代价。无单一冠军或新策略、无独立前瞻，未通过原门槛仍保留。历史单币例外不得进入四币统一规则建议。',
     data_visibility=dict(sources=sources,codes=scripts,accounting=digest(Path(fixed.__file__)),observer=digest(Path(__file__)),original=active['source']))
def load_reference(tag,keys,scenarios):
    d=path(next(n for t,n,_,_ in family if t==tag))
    if tag=='j30':
        for q in data(d,'paths'):
            if int(q['size'])!=size or q['key']not in keys or q['scenario']not in scenarios:continue
            f=base.path_no(int(q['i']));assert digest(f)==q['sha256']
            with np.load(f)as z:
                order=z['order'];order=order.sum((1,2)) if order.ndim==4 else order
                yield q,z['nav'],z['cal'],z['book'],order
    else:
        with np.load(d/'paths.npz')as z:
            m=data(d,'metrics');nav,cal,book,order=[z[k]for k in ['nav','cal','book','order']]
            for i,q in enumerate(m):
                if q['key']in keys and q['scenario']in scenarios:yield q,nav[i],cal[i],book[i],order[i]
def observe(y,c):
    a=y.source;d=base.diagnostics(y,c,size)
    h=d['hold'];o=d['order'];n=len(y.nav)-1
    # first fill and confirmed amount at the next common close, measured at signal price
    extra=np.zeros((n,3,4))
    deadlines=[q[3] for q in base.du.market[2]]
    groups=base.du.market[7]
    request=a['requests']
    for oid,j,at,px,amt in a['fills']:
        if j>=4:continue
        r=request[oid];i,day,side=r[:3];assert j==side
        kind=2 if r[5]else 1 if r[4]else 0
        submit=groups[i][0][2]
        assert day==groups[i][0][0] and at>=submit
        value=abs(amt)*r[7]
        if at<deadlines[i]:extra[i,kind,0]+=value
        extra[i,kind,1]+=value*min(1440,at-submit)
        extra[i,kind,2]+=value
        extra[i,kind,3]+=value*(1 if amt>0 else -1)*(px/r[7]-1)
    mini=o.sum(1)
    assert np.all(extra[:,:,2]<=mini[:,:,1]+1.e-5)
    extra[:,:,1]+=np.maximum(0.,mini[:,:,0]-extra[:,:,2])*1440
    trace=np.array([[r[n]for n in ['room','reserve','prior','goal','actual_usd','confirmed','eligible','settled','margin_fraction','slots']] for r in y.trace])
    np.testing.assert_allclose(trace[:,1]*size,d['book'][:,4],atol=1.e-6)
    return dict(nav=y.nav,cal=y.calendar,book=d['book'],order=mini,flow=extra,inv=h[:,:,0:6].sum(1),trace=trace,legs=d['book'][:,1:4],held=h[:,:,0])
def one_family(task):
    tag,keys=task;m=module(tag)
    if tag=='j30':m.boot(m.prepare())
    else:m.boot(m.state())
    results=[]
    for q,v,cal,b,o in load_reference(tag,keys,['normal']):
        c=q['cost'];key=q['key']
        y=fixed.run_engine(c,key,size)if tag=='j30'else m.engine(c,key)
        r=observe(y,c)
        for a,z in [(v,r['nav']),(cal,r['cal']),(b,r['book']),(o,r['order'].sum(1))]:
            np.testing.assert_allclose(a,z,rtol=1.e-11,atol=1.e-7,err_msg=key+' '+c)
        results.append((key,c,r))
    assert len(results)==len(keys)*2
    return results
def run():
    folder.mkdir(exist_ok=True)
    p=setup();freeze(folder,p)
    jobs=[(tag,[k for k,t in p['variants'].items()if t==tag])for tag,*_ in family]
    print('frozen',len(p['variants']),flush=True)
    rows=[];paths=[]
    with ProcessPoolExecutor(4)as pool:
        for i,batch in enumerate(pool.map(one_family,jobs)):
            for k,c,r in batch:
                rows.append(dict(i=len(rows),key=k,cost=c,tag=jobs[i][0]))
                paths.append(r)
            print(jobs[i][0],len(rows),flush=True)
    ds=read_json(base.du.signal.sleeves/'ledger.json')['main']['dates']
    rowsave(folder,'index.csv',rows)
    store(folder/'detail.npz',dates=ds,**{n:np.stack([r[n] for r in paths])for n in paths[0]})
    finish(folder,dict(paths=len(rows),independent_forward=0));print(verified(folder))
if __name__=='__main__':run()
