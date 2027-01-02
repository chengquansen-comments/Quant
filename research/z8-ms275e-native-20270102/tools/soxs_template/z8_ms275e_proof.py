"""Read-only validation of the dedicated MS275E historical implementation."""
from pathlib import Path
import sys
from .z8_jlr96_official import REG, DATA, R, check, match, digest, read_json, write_frozen, catalog_lock

ID='Z8.MS275E@0.1.0'
KEY='275E'
SOURCE=R/'z8-ms273-275-compact_20270101'
BINDING=DATA/'backtest_catalog'/SOURCE.name/'MS275.binding.json'
BIND='2801c336326ee20bc03835d9ab47752eac2237c9645a0d3bd6332de76f857cd1'
PROOF=REG/'ms275e-v0.1.0'/'parity.json'

def evidence():
    from .z8_ms109b_official import sealed
    check(__debug__,'不得关闭断言')
    seals=sealed(SOURCE,BINDING.name,BIND)
    doc=read_json(BINDING)
    for label,p in [('html',BINDING.parent/'MS275.html'),('report',SOURCE/'report.md'),('state',SOURCE/'state.json'),
                    ('code',Path(__file__).with_name(doc['file'])),('display',Path(__file__).with_name('z8_muq_view.py'))]:
        match(p,doc[label])
    state=read_json(SOURCE/'state.json')
    check(len(seals)==15 and state['seals']==seals and state['versions'][KEY]==ID
          and state['leaders']==[KEY] and not state['promoted'] and not state['orders'],'冻结来源或版本异常')
    check('06b-pressure' in seals and '03-signals'in seals,'缺修订交接或信号账本')
    code=read_json(SOURCE/'06b-pressure'/'protocol.json')['data_visibility']['code']
    for f,v in code.items():
        check(Path(f).name==f,'冻结源路径异常')
        match(Path(__file__).with_name(f),v)
    check('z8_muq_book_r1.py' in code,'缺修订回放核')
    return seals

def run_job(job):
    import numpy as np
    sys.setrecursionlimit(max(sys.getrecursionlimit(),5500))
    from . import z8_muq_book_r1 as book
    c,case=job
    check(book.ids[KEY]==ID and book.X==KEY and book.N==1409 and book.cut==109,'回放版本不符')
    x,m=book.sim(c,KEY,1.075,case,True)
    book.j.checks.invariant(x)
    check(len(x['nav'])==1410 and len(x['goal'])==1300 and sum(m['minutes'])==2723100,'覆盖不足')
    checks=0
    if case=='normal':
        for tag,tape in [('normal',x),('normal-mm',m)]:
            path=book.fp(SOURCE/'03-signals',c,KEY,tag)
            ref=book.load(path)
            check(set(tape)==set(ref),'常规回放字段差异')
            for name,v in ref.items():
                np.testing.assert_array_equal(v,tape[name],err_msg=name)
                checks+=1
    _,p,h=book.j.checks.stress(x,m)
    parts=np.stack([m['peak_'+q]for q in ('equity','pending','buy_first','tie_first')],1)
    folder=SOURCE/('06b-pressure'if case=='single'else '06-pressure')
    truth=book.fp(folder,c,KEY,case+'-raw')
    ref=book.load(truth)
    fields=dict(x,pressure=p,heavy=h,parts=parts)
    for name,v in ref.items():
        np.testing.assert_array_equal(v,fields[name],err_msg=name)
        checks+=1
    sale=x['sales'];last=np.vstack((np.zeros_like(sale[:1]),sale[:-1]))
    step=np.where(np.any((last<=1.e-10)&(sale>last+1.e-10),axis=1),.025,.05)
    check(np.all(np.maximum(0.,sale-last).sum(1)<=step+1.e-9),'减仓步速不符')
    q=x['priority'];prior=np.r_[False,(q[:-1,7]+q[:-1,8])>1.e-10]
    check(np.all(q[:,7]+q[:,8]<=np.where(prior,.05,.025)+1.e-9)
          and not np.any((q[:,8]>1.e-10)&~prior),'第三仓主动回收规则不符')
    return dict(cost=c,scenario=case,version=ID,scale=1.075,periods=1409,decisions=1300,minutes=int(sum(m['minutes'])),
                exact_fields=checks,source_path=truth.relative_to(SOURCE).as_posix(),sha256=digest(truth),
                sale_periods=int(np.count_nonzero(sale.sum(1)>1.e-10)),active_recall=int(np.count_nonzero(q[:,8]>1.e-10)))

def replay():
    from concurrent.futures import ProcessPoolExecutor
    from tools.quant_research_slots import reserve
    from .z8_muq_batch import init
    init()
    jobs=[(c,case) for c in ('main','stress') for case in ('normal','single')]
    with reserve(maximum=5,startup_mib=1600,per_process_mib=550)as slots:
        evidence()
        if slots['processes']<=1:rows=list(map(run_job,jobs))
        else:
            with ProcessPoolExecutor(max_workers=slots['processes']-1,initializer=init)as pool:
                rows=list(pool.map(run_job,jobs))
    record=dict(strategy=ID,binding=BIND,through='2026-12-10',history_only=True,
                implementation='tools.soxs_template.z8_muq_book_r1.sim',parity=rows)
    PROOF.parent.mkdir(exist_ok=True,parents=True)
    with catalog_lock(REG):
        if PROOF.exists():check(read_json(PROOF)==record,'与已有复现凭证不符')
        else:write_frozen(PROOF,record)
    print('MS275E',digest(PROOF),[(t['cost'],t['scenario'],t['exact_fields']) for t in rows],flush=True)
if __name__=='__main__':replay()
