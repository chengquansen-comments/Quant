"""Append-only retrospective review of the MS190-193 group; no parameter search."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),10000))
import json
from collections import defaultdict
from math import isclose
from pathlib import Path
from . import z8_hype_floor as rule
from . import z8_mtu_fit_r1 as m
from .z8_mtu_plan import R,z,read,table,csvout,digest
source=m.home
dest=R/'z8-hype-floor-r1_20270101'
cat=R.parent/'backtest_catalog'/dest.name
base=m.B
def run():
    assert __debug__
    binding=m.cat/'MS193.binding.json'
    assert digest(binding)=='d5e193f85a7cf46841e6368dfec19da38b5ce557dadb589e7d911717baa49c99'
    state=read(source/'state.json')
    assert read(Path('runbooks/official-portfolio-review.json'))['strategy']==state['official']==m.ids[base]
    for name,sha in read(binding)['seals'].items():assert z.verify(source/name)==sha
    for k,path in [('report',source/'report.md'),('state',source/'state.json'),('html',m.cat/'MS193.html')]:
        assert digest(path)==read(binding)[k]
    dates=m.dates
    start,end,n=read(m.matched/'protocol.json')['windows']['post']
    i=dates.index(start);j=dates.index(end)
    assert (i,j,j-i)==(1091,1409,n)
    keys=[k for k in m.keys if k!=base]
    if (dest/'results.json').exists():
        print(z.verify(dest));return
    own=Path(__file__);f=Path(rule.__file__)
    dest.mkdir(exist_ok=True)
    z.freeze(dest,dict(strategy_id='Z8.HYPE-floor',strategy_version='1.0.0',baseline=m.ids[base],
       variants={k:m.ids[k]for k in keys},capital=m.S,costs={'main':.001,'stress':.003},windows={'post':[start,end,n]},
       parameters=dict(rule=rule.VERSION,revision='仅保留共享写入器生成的登记，避免重复写入。首轮结果已经封存，按同一原规则复核。',selection=False,original_selection=state['winner']),
       data_visibility=dict(binding=digest(binding),source_seals=state['seals'],code={a.name:digest(a)for a in [own,f]}),
       execution='复核同窗冻结三仓净值，日线决策不改动。按入篮收盘归一，组合连续，四项配对分别核算。',
       scoring='仅检验新增最低要求。原倍率、开发等风险各主压均要求终值和Calmar不低、日历最大回撤不高。保留原有更严格门槛。'))
    try:
        fit=table(m.matched,'fit')
        def group(name):
            q=defaultdict(list)
            for r in table(m.metrics,name):
                q[r['key'],r['mode'],r['cost']].append((r.get('day',r.get('i')),float(r['nav'])))
            return q
        nav,cal=group('nav'),group('calendar')
        def unit(k,u,c):
            x=nav[k,u,c][i:j+1]
            d=cal[k,u,c][m.days[i]:m.days[j]+1]
            assert [v for v,_ in x]==list(dates[i:j+1]) and [int(v)for v,_ in d]==list(range(m.days[i],m.days[j]+1))
            def dd(arr):
                p=w=0.
                for _,v in arr:p=max(p,v);w=max(w,1.-v/p)
                return w
            assert isclose(x[0][1],d[0][1]) and isclose(x[-1][1],d[-1][1])
            mult=x[-1][1]/x[0][1]
            return mult,(mult**(365.25/(len(d)-1))-1.)/dd(x),dd(d)
        source_rows=table(m.metrics,'metrics')
        data=[];summary=[]
        for k in keys:
            rx=[]
            for u,c in rule.CELLS:
                a,b,d=unit(k,u,c);v,w,e=unit(base,u,c)
                orig=m.one(source_rows,key=k,mode=u,cost=c,ref=base,phase='post')
                for col,val in [('relative',a/v-1),('calmar',b),('refCM',w),('dd',d),('refDD',e)]:
                    assert isclose(float(orig[col]),val,rel_tol=1.e-9,abs_tol=1.e-11)
                rx.append(dict(ref=base,mode=u,cost=c,n=n,first=start,end=end,multiple=a,refMultiple=v,calmar=b,refCM=w,dd=d,refDD=e))
            matches={c:m.one(fit,key=k,cost=c)['match']=='1'for c in m.costs}
            outcome,rows=rule.evaluate(rx,start=start,end=end,count=n,reference=base,matched=matches)
            data.extend(dict(key=k,version=m.ids[k],**r)for r in rows)
            summary.append(dict(version=m.ids[k],key=k,passed=sum(v['status']=='通过'for v in rows),verdict=outcome))
        csvout(dest,'cells',data);csvout(dest,'summary',summary)
        lines=['# 有 HYPE 段独立复核',f'按 {rule.VERSION} 对照 {m.ids[base]}。{start} 至 {end} 共 {n} 个共同收益期。承接前期仓位，仅重置评价起点。全部为已见历史。','共 '+str(len(keys))+' 个既有方案，达到全部四组最低要求的有 '+str(sum(r['verdict']=='通过'for r in summary))+' 个。禁止按这段历史重选或变更正式策略。','主、压成本均按当次已冻结倍率比较。表中显示相对终值、共同收盘 Calmar 差及日历最大回撤差。回撤差为正表示加深。未按显示精度做判断，其他验收仍有效。']
        for mode,title in [('raw','原倍率'),('risk','开发段等风险')]:
            body=['| 策略 | 终值差 主／压 | Calmar 差 主／压 | 回撤差 主／压 | 落后项 主／压 |','|---|---:|---:|---:|---|']
            for k in keys:
                both=[v for v in data if v['key']==k and v['mode']==mode]
                fmt=lambda key,form:'／'.join(format(v[key],form)if key in v else '缺' for v in both)
                row=[m.ids[k],fmt('relative','+.3%'),fmt('cm_delta','+.4f'),fmt('dd_delta','+.3%'),'／'.join(v['reasons']or '无'for v in both)]
                body.append('| '+' | '.join(row)+' |')
            lines.extend(['## '+title,'\n'.join(body)])
        m.atomic_write(dest/'report.md',('\n\n'.join(lines)+'\n').encode())
        z.finish(dest,dict(rule=rule.VERSION,observations=n,screened=len(keys),passed=[r['key']for r in summary if r['verdict']=='通过'],promoted=False,orders=False))
        cat.mkdir(parents=True,exist_ok=True)
        assert z.verify(dest)==digest(dest/'results.json')
        record=read(cat/'backtest_record.json')
        for name in ('results.json','report.md','protocol.json'):assert record['artifacts_sha256'][name]==digest(dest/name)
        assert (cat/'backtest.html').is_file()
        print(read(dest/'results.json')['results'])
    except Exception:m.fail(dest);raise
if __name__=='__main__':run()
