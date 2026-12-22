"""Post-hoc fixed-pair reference, including mirrored leader roles."""
from itertools import permutations
from collections import Counter
from .lead_zh_l13 import (panel,inp,src,sha,read,RUN,POOL,SECTIONS,summary,
        datetime,timezone,Path,freeze,build,outcome,np)

OUT=RUN.with_name('l13_pairs')


def run():
    parent=read(RUN/'results.json')
    assert parent['protocol_sha256']==sha(RUN/'protocol.json')
    assert parent['artifacts_sha256']['ledger.json']==sha(RUN/'ledger.json')
    for name,h in read(RUN/'protocol.json')['source_sha256'].items():
        assert sha(Path(name))==h
    pairs={f'{POOL[j]}-{POOL[k]}':[j,k] for j,k in permutations(range(len(POOL)),2)}
    freeze(OUT/'protocol.json',dict(strategy_id='L1.3-pairs',strategy_version='0.1.0',
        variants=[k+'@0.1.0' for k in pairs],baseline='ZEC-HYPE@0.1.0',parent=sha(RUN/'results.json'),
        code_sha256=sha(Path(__file__)),frozen=datetime.now(timezone.utc).isoformat(),
        scope='事后参考，不择优。10币有向90组，首币≥1%、次币≥0.5%，其余按原四票、三个60日窗口、突破、成本与执行时钟。跨币对共享事件。留存各组全样本、删最佳两笔及同步剔除原先两个最大贡献日的结果。'))
    lo,lp=panel.leaders()
    fo,fp=panel.followers()
    funds=panel.fees()
    delta,basket,mask=panel.basic(lp,fp)
    oi=panel.holdings(panel.get_oi_days(lp))
    records={}
    stats={}
    for k,(a,b) in pairs.items():
        raw=mask[:,a]&mask[:,b]&(delta[:,a]>=.01)
        book=records[k]=[]
        for n,(start,end) in enumerate(zip(SECTIONS,SECTIONS[1:])):
            last=-1000
            for t in np.flatnonzero(raw[start:end-18])+start:
                if t-last<18:
                    continue
                last=int(t)
                row=build(k,last,(a,b),None,lo,lp,fo,fp,delta,basket,oi,n)
                if row.get('points',-1)>=4:
                    row.update(trade=outcome(row['i'],fo,funds,1),late=outcome(row['i'],fo,funds,5))
                book.append(row)
        passed=[v for v in book if 'trade' in v]
        def describe(rows,field='net10'):
            gains=[v['trade'][field] for v in rows]
            result=summary(gains,[v['signal'][:10] for v in rows])
            if len(gains)>2:
                result['omit2']=sum(sorted(gains)[:-2])/(len(gains)-2)
            return result
        stats[k]=dict(alerts=len(book),confirmed=sum('i' in t for t in book),
            net=describe(passed),stress=describe(passed,'net30'),
            sections=[describe([t for t in passed if t['section']==i]) for i in range(3)],
            remove_dates=describe([t for t in passed if t['signal'][:10] not in ('2026-11-04','2026-11-21')]))
    assert stats['ZEC-HYPE']['net']['mean']==parent['results']['fixed-4']['net10']['mean']
    freeze(OUT/'ledger.json',records)
    freeze(OUT/'results.json',dict(strategy_id='L1.3-pairs',strategy_version='0.1.0',
        protocol_sha256=sha(OUT/'protocol.json'),artifacts_sha256={'ledger.json':sha(OUT/'ledger.json')},pairs=stats))
    print(Counter(v['net']['n'] for v in stats.values()))


if __name__=='__main__':
    OUT.mkdir()
    try:
        run()
    except Exception as exc:
        freeze(OUT/'failed_run.json',dict(error=repr(exc)))
        raise
