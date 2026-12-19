"""Factorial and order-level audit of Z3.87 reductions. No new candidate selection."""
from .z3_causes87_audit import *
from itertools import permutations
from tools.data_center.storage import atomic_write
import csv,io
ATTR=ROOT/'z3-causes-87-attribution_20261220'
def vector(q):
    return np.array([q['pnl'],q['calendar_dd'],q['calmar'],q['exit']['coverage'],q['cagr']])
def run():
    ATTR.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    proto.update(strategy_id='z3-causes-87-attribution',scoring='冻结的16个组合，遍历24种加入顺序，整账本现金净差、逐日回撤、共同Calmar、减仓覆盖、年化。补充反证沿用84和86两组共同撤销区间。只归因，不再选参。')
    proto['data_visibility'].update(analysis=digest(Path(__file__)),source_protocol=digest(OUT/'protocol.json'))
    jm.write_frozen(ATTR/'protocol.json',proto)
    spans=proto['parameters']['events']
    tasks=[];tags={'full':'fixed'}
    for code,seq in proto['parameters']['common'].items():
        ids=sorted(spans.index(q) for q in seq)
        tag=tags[code]='off_'+LABEL+'_'+'_'.join(map(str,ids))
        tasks.extend((maskkey(m),c,tag,[(i,j,LABEL) for i,j in seq]) for m in range(1,16) for c in COST)
    execute(tasks)
    lines=['# Z3.87 执行贡献分解','','对照 '+LABEL+'，满配 '+CUT+'。每项独立使用50%靠近，平均边际值按24种加入次序计算，合计精确还原满配的变化。对照与两套共同撤销均重新结算。','','|成本|撤销|版本|独立净差U|平均贡献U|回撤差百分点|Calmar差|减仓覆盖差百分点|年化差百分点|','|---|---|---|---|---|---|---|---|---|']
    out={};book={}
    for c in COST:
        check=read_json(old.OUT/'ledger.json')['paths'][CUT][c]
        np.testing.assert_array_equal(take(CUT,c)['path']['nav'],check['nav'])
        book[c]={};out[c]={}
        for code,tag in tags.items():
            v=book[c][code]={maskkey(i):vector(take(maskkey(i),c,tag if i else 'fixed')['stats']).tolist() for i in range(16)}
            values=np.array([v[maskkey(i)] for i in range(16)])
            matrix=np.zeros((4,5))
            for perm in permutations(range(4)):
                m=0
                for j in perm:
                    after=m|1<<j
                    matrix[j]+=(values[after]-values[m])/24
                    m=after
            np.testing.assert_allclose(matrix.sum(0),values[-1]-values[0],atol=1e-8)
            out[c][code]={}
            for i,vec in enumerate(matrix):
                name=maskkey(1<<i)
                u=out[c][code][name]=dict(share=vec.tolist(),alone=(values[1<<i]-values[0]).tolist())
                lines.append(f"|{c}|{code}|{name}|{u['alone'][0]:+.2f}|{vec[0]:+.2f}|{100*vec[1]:+.3f}|{vec[2]:+.3f}|{100*vec[3]:+.3f}|{100*vec[4]:+.3f}|")
                print(lines[-1],flush=True)
        # Z3.84 is precisely the flat-50 and nonflat-target-cut-25 interaction.
        for code,kk in [('risk',[LABEL,MAIN,PARTIAL,A]),('flat',[LABEL,CENTERS[4],CENTERS[5],MAIN]),('ordinary',[LABEL,CENTERS[6],CENTERS[7],CENTERS[1]])]:
            baseval,one,two,pair=[vector(take(k,c)['stats']) for k in kk]
            out[c][code]=dict(first=((one-baseval+pair-two)/2).tolist(),second=((two-baseval+pair-one)/2).tolist())
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['成本','版本','信号日','币种','主因','整仓归零','多项收缩','普通对数收缩','预算对数收缩','趋势对数收缩','减仓数量','成交数量','剩余数量','原锚价','首挂','开盘改价'])
    dates=read_json(old.SOURCE/'plans.json')['dates']
    data=read_json(ROOT87/'factors.json')
    plans=read_json(old.SOURCE/'plans.json')['plans']
    for c in COST:
        targets=np.array(plans[c]['20'][0])
        for k in NAMES:
            rows=take(k,c)['cuts']
            for i,j,age,flat,lower,qty,filled,anchor,fail,quotes in rows:
                cat,logs,mix=data[c]['causes'][i][j]
                assert flat==(cat==0)
                if lower and not flat:
                    np.testing.assert_allclose(sum(logs),np.log(targets[i-1,j]/targets[i,j]),atol=1e-10)
                writer.writerow([c,k,dates[i],BUCKETS[2*j+1],CATS[cat],not targets[i,:4].any(),mix,*logs,qty,filled,max(qty-filled,0.),anchor,quotes[0][2],quotes[1][2] if len(quotes)>1 else ''])
    atomic_write(ATTR/'cuts.csv',buf.getvalue().encode('utf-8-sig'))
    d.save(ATTR,proto,dict(results=out,orders=digest(ATTR/'cuts.csv')),book,lines)
if __name__=='__main__':run()
