"""J47. Is the price repair actually visible, funded and consequential in J01?"""
from .z8_j46_memory import *
visiblepath=root.with_name('z8-j47-visible_20261225')
def run():
    visiblepath.mkdir(exist_ok=True)
    p=read_json(memory/'protocol.json')
    p.update(strategy_id='Z8.J47-visible@0.1.0',variants={f'Z8.J47-visible{n}@0.1.0':n for n in [4,5,6]},
        data_visibility=dict(events=verified(memory),parent=verified(cycle_dir),code=digest(Path(__file__))),
        execution='纯观察。J46日线首次收复和其下一根原生日线分别与J01决策时已见的最后日线精确匹配，周末或无共同决策日不补入，若重复用首次。下一根分守住支撑（土火）和失守（金水）。不把事后5日再破用于分组。原生半导体价格与V7多空并不等价。',
        scoring='分市场和成本统计所有匹配样本的目标、净增仓需求，及未来5个共同期该子仓净现金除以75000。每种时点独立去重叠，不跨组比较盈亏因果。保留删失。不得把条件统计当成迟一天交易的净收益。')
    freeze(visiblepath,p)
    episodes=data(memory,'episodes');history=data(cycle_dir,'states');joint=data(cycle_dir,'joint')
    detail=[];rows=[]
    for asset,c,n in product(sectors,cost,[4,5,6]):
        raw=[q for q in episodes if q['clock']=='D'and q['market']==asset and int(q['n'])==n and int(q['complete']) and q['recovered']]
        dates=[q['date']for q in history if q['market']==asset and q['clock']=='D']
        signals=[q for q in joint if q['market']==asset and q['cost']==c]
        lookup={q['D']:i for i,q in reversed(list(enumerate(signals)))}
        for offset in [0,1]:
            end=0;kept=[]
            for r in raw:
                obs=dates[dates.index(r['recovered'])+offset]
                state=r['sequence'][int(r['bars'])+offset]
                label='first'if not offset else ('lost'if state in '金水'else 'held')
                i=lookup.get(obs)
                flag='unseen'if i is None else 'short'if i+5>len(signals)else 'overlap'if i<end else 'ok'
                d=dict(market=asset,cost=c,n=n,start=r['start'],observed=obs,offset=offset,label=label,status=flag,signal='',end='',target=None,held=None,net=None)
                if flag=='ok':
                    end=i+5;s=signals[i]
                    d.update(signal=s['signal'],end=signals[end-1]['next'],target=float(s['target']),held=float(s['held']),net=sum(float(q['pnl'])for q in signals[i:end])/size)
                    kept.append(d)
                detail.append(d)
            for tag in (['first']if not offset else ['lost','held']):
                for ph in ['all','pre','post']:
                    a=[q for q in kept if q['label']==tag and (ph=='all'or(q['end']<='2025-09-05'if ph=='pre'else q['signal']>='2025-09-05'))]
                    nn=[q['net']for q in a]
                    rows.append(dict(market=asset,cost=c,n=n,phase=ph,label=tag,count=len(a),positive_target=sum(q['target']>1.e-9 for q in a),
                        increase=sum(q['target']>q['held']+1.e-9 for q in a),new=sum(q['target']>1.e-9 and q['held']<=1.e-9 for q in a),positive=sum(q>1.e-10 for q in nn),
                        mean=np.mean(nn)if a else None,median=np.median(nn)if a else None,exbest=sum(nn)-max([0]+nn)))
    rowsave(visiblepath,'visible.csv',detail);rowsave(visiblepath,'summary.csv',rows)
    finish(visiblepath,dict(count=len(detail),forward=0));print(verified(visiblepath))
if __name__=='__main__':run()
