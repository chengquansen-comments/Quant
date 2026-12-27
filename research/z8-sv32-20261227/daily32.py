"""Build a Chinese read-only daily view. A grouped line is not an order."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,io,math
D=Path(__file__).resolve().parent
def read(n):return list(csv.DictReader((D/(n+'.csv')).open(encoding='utf-8-sig')))
def make():
    labels={'REFILL':'普通补空','WEATHER_COVER':'天气减仓','TARGET':'目标维护','SWITCH_EXIT':'切换退出',
        'DAILY_SHOCK_PROTECTION':'日线保护','RISK_CUT':'风险减仓','MACRO_COVER':'宏观减仓','RESTORE':'恢复'}
    status={'FILLED':'已成','MISS':'未成','PARTIAL':'部分成交'}
    result=[]
    children={(q['cost'],q['index']):q for q in read('children')}
    by_day=defaultdict(list)
    for q in read('review'):by_day[q['cost'],q['day']].append(q)
    seen=Counter()
    for (cost,d),lst in sorted(by_day.items(),key=lambda p:(p[0][0]=='main',p[0][1]),reverse=True):
        lines=defaultdict(list);amt=defaultdict(float);fee=0.;refs=[];tot=0;outstanding=0
        for q in lst:
            hit=[children[cost,n]for n in q['indexes'].split('|')]
            assert len(hit)==int(q['count'])
            assert all(r['day']==d and r['side']==q['side'] and r['signal']==q['signal'] and r['asset']==q['asset']for r in hit)
            totals={z:math.fsum(float(r[z])for r in hit)for z in ('filled','fee')}
            for z in totals:assert math.isclose(totals[z],float(q[z]),rel_tol=2.e-10,abs_tol=1.e-11)
            amt[q['side']]+=totals['filled'];fee+=totals['fee']
            tot+=len(hit)
            outstanding+=sum(r['status']!='FILLED'for r in hit)
            refs.extend(r['index']for r in hit)
            for r in hit:seen[cost,r['index']]+=1
            feed='、'.join(r['gauge']for r in hit)
            if q['leg']=='long':feed='SMH'
            side='买'if q['side']=='buy'else '卖'
            states='、'.join(dict.fromkeys(status[r['status']]for r in hit))
            lines[q['leg']].append(f"{feed} {side}{q['asset']} {labels[q['reason']]}（{states}）")
        result.append({'模拟执行日':d,'成本':'主'if cost=='main'else '压力','短模块':' / '.join(lines['short'])or '—',
          '方向配置':' / '.join(lines['long'])or '—','原记录数':tot,'合并后条目':len(lst),'当日未全成记录':outstanding,
          '模拟买入额_初始权益单位':format(amt['buy'],'.10g'),'模拟卖出额_初始权益单位':format(amt['sell'],'.10g'),
          '模拟费用_初始权益单位':format(fee,'.10g'),'子记录索引_按成本查找':' '.join(refs)})
    assert len(seen)==len(children)and max(seen.values())==1
    return result
def run(create=False):
    rows=make();buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows);b=buf.getvalue().encode('utf-8-sig')
    f=D/'daily.csv'
    if create and not f.exists():
        with f.open('xb')as g:g.write(b)
    assert f.read_bytes()==b
    print('days',Counter(t['成本']for t in rows))
if __name__=='__main__':run(True)
