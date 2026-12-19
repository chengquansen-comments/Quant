from . import z3_no_short_attribution as at
from .z3_no_short_attribution import *
RUN=ROOT/'z3-no-short-stability_20261220'
def run():
    data=read_json(n.RUN/'ledger.json')
    dates=data['dates']
    keys=sorted(k for k in data['paths']['main'] if 'no-short' in k)
    proto=n.protocol()
    proto.update(strategy_id='z3-no-short-stability',strategy_version='0.1.0',variants=keys,controls=[BASE,OLD],
        scoring='不重选。126/252全部滚动起点的Calmar和每种非重叠切法。落后窗剔除最差单日，按日历年分解。事后诊断，重叠窗非独立。')
    proto['data_visibility'].update(parent=z.pool.shared.old.verified(n.RUN),attribution=z.pool.shared.old.verified(at.RUN),script=n.digest(Path(__file__)))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        rows=read_json(at.RUN/'results.json')['results']
        lines=['# 无空头版稳健性复核','对照 '+BASE+'、'+OLD+'。历史数据，未重新选参。','','|成本|版本|长度|滚动胜率|切法达标率|切法最差|切法最佳|','|---|---|---|---|---|---|---|']
        results={};audit={}
        for c,paths in data['paths'].items():
            nav={k:np.array(paths[k]['nav']) for k in keys+[BASE,OLD]}
            out=results[c]={}
            audit[c]={}
            for h in (126,252):
                def series(v):return np.array([p.engine.nav_stats(v[i:i+h+1],dates[i:i+h+1])['calmar'] for i in range(len(v)-h)])
                ref=series(nav[BASE])
                for k in keys:
                    win=series(nav[k])>ref
                    rates=np.array([win[j::h].mean() for j in range(h)])
                    label=f'{k}-{h}'
                    audit[c][label]=win.tolist()
                    out[label]=[win.mean(),(rates>=.6).mean(),rates.min(),rates.max()]
                    lines.append(f'|{c}|{k}|{h}|'+''.join(f'{v:.1%}|' for v in out[label]))
            years={}
            for y in sorted(set(d[:4] for d in dates[1:])):
                mask=np.array([d[:4]==y for d in dates[1:]])
                years[y]=[np.diff(np.log(nav[OFF]/nav[k]))[mask].sum() for k in (BASE,OLD)]
            out['years']=years
            print(c,years)
            for mode,rr in rows[c].items():
                failed=[w for w in rr if not w['win']]
                summary=dict(n=len(rr),lost=len(failed),worseDD=sum(w['actual']['drawdown']>w['ref']['drawdown'] for w in failed),upNegative=sum(w['up']<0 for w in failed),riskNegative=sum(w['risk']<0 for w in failed),lowerReturn=sum(w['actual']['total']<w['ref']['total'] for w in failed),stillLowerAfterWorst=sum(sum(w['contrib'])-w['worst'][0]['gap']<0 for w in failed))
                out[mode]=summary
                print(mode,summary)
        lines+=['','切法达标率为各起点间隔一个整窗抽取后，胜率达到60%的切法占比。切法相互重叠，只作敏感性检查。','',
        '|成本|收益归属年|相对Z2对数贡献|相对20对数贡献|','|---|---|---|---|']
        for c,v in results.items():
            for year,(a,b) in v['years'].items():lines.append(f'|{c}|{year}|{a:.2%}|{b:.2%}|')
        d.save(RUN,proto,dict(results=results),dict(dates=dates,wins=audit),lines)
if __name__=='__main__':run()
