"""J46. Observe a broken range for 2n closed bars, leaving J01 intact."""
from .z8_j38_cycles import *
memory=root.with_name('z8-j46-memory_20261225')
def run():
    memory.mkdir(exist_ok=True)
    p=read_json(cycle_dir/'protocol.json')
    p.update(strategy_id='Z8.J46-memory@0.1.0',variants={f'Z8.J46-memory{n}@0.1.0':n for n in [4,5,6]},
        data_visibility=dict(parent=verified(cycle_dir),code=digest(Path(__file__))),
        execution='观察价格，不下单。使用J38的原生日周月完整收盘。各档各市场独立从样本内可见的第n+1根起。事件冻结后连续观察2n根，不重叠，边界事件保留但不纳入分段。首根跌破的前n根最低最高为固定支撑和阻力。前n根内首次收复记修复，此后再跟踪n根。',
        parameters=dict(n=[4,5,6],primary=5,label='低于支撑且创新事件低点为金，低于支撑但不再创新低为水。首次收回支撑为木，过阻力优先为火，守在区间内为土，重新跌破照实计金或水。首次收复后任一根再失守记失败。'),
        scoring='J38标签令金后水几乎不可能，检验固定支撑下收复是否可靠。报收复率、再破率、收复至后n根市场收益及最差位置，分前后段、邻档和日周月。全为已见历史事后诊断，非组合收益，无选优。')
    freeze(memory,p)
    pool=data(cycle_dir,'states');events=[];summary=[]
    for asset,t,n in product(sectors,freq,[4,5,6]):
        v=[r for r in pool if r['market']==asset and r['clock']==t]
        ds=[r['date']for r in v];z=np.cumsum(np.log1p([float(r['change'])for r in v]))
        i=n;batch=[]
        while i<len(z):
            lo=min(z[i-n:i]);hi=max(z[i-n:i])
            if z[i]>=lo:i+=1;continue
            h=min(i+2*n,len(z)-1)
            bottom=lo;prev=lo;path=''
            for x in z[i:h+1]:
                if x<lo:state='金' if x<bottom else '水'
                elif x>hi:state='火'
                elif prev<lo:state='木'
                else:state='土'
                path+=state;prev=x;bottom=min(x,bottom)
            j=next((k for k in range(i+1,min(h,i+n)+1)if z[k]>=lo),None)
            ok=h==i+2*n
            row=dict(market=asset,clock=t,n=n,start=ds[i],end=ds[h],complete=int(ok),sequence=path,breach=np.expm1(z[i]-lo),
                recovered=ds[j] if j else '',bars=j-i if j else None,again=None,ret=None,low=None,water=None)
            if j and j+n<=h:
                later=z[j+1:j+n+1]
                row.update(again=int(min(later)<lo),ret=np.expm1(later[-1]-z[j]),low=np.expm1(min(later)-z[j]),water=int('水' in path[:j-i]))
            batch.append(row);events.append(row)
            i=h+1
        for ph in ['all','pre','post']:
            a=[q for q in batch if q['complete'] and (ph=='all'or (q['end']<='2025-09-05'if ph=='pre' else q['start']>'2025-09-05'))]
            b=[q for q in a if q['recovered']]
            rr=[q['ret'] for q in b]
            summary.append(dict(market=asset,clock=t,n=n,phase=ph,events=len(a),recovered=len(b),with_water=sum(q['water']for q in b),again=sum(q['again']for q in b),
                median_bars=np.median([q['bars']for q in b])if b else None,mean=np.mean(rr)if b else None,median=np.median(rr)if b else None,positive=sum(u>0 for u in rr)))
    rowsave(memory,'episodes.csv',events);rowsave(memory,'summary.csv',summary)
    finish(memory,dict(count=len(events),forward=0));print(verified(memory))
if __name__=='__main__':run()
