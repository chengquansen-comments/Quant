"""Additional read-only diagnostics across all models. No optimization."""
from .z8_mtn_audit import *
from .z8_mtn_secondary import side
detail=home/'08-exposure'
def peak(c,k,use):
    aa=fit(c,k) if k!=B else None
    if use=='risk'and aa and float(aa['scale'])!=spec(k).scale:
        return pair_path(c,k),load(pathN(k)/f'{c}-{k}-matched-minutes.npz')
    return normal(c,k)
def run():
    if check(detail):return
    assert check(side)and check(pressureN)
    freeze(detail,'169-attribution',[*rounds,pressureN,side,evidence],dict(notes='事后逐项复核前七条正常路径压力峰值、发生时点与热度。按高于原单仓15%许可日是否出现绝对风险放大分列，交叉观察168C，绝不再选择。'))
    try:
        t=defaultdict(list)
        for c in costs:
            for k in [B,*trials]:
                for use in ('raw','risk'):
                    x,m=peak(c,k,use);parts,v=downside(x,m)
                    severe=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
                    ix=int(np.argmax(v))
                    t['normal'].append(dict(cost=c,key=k,series=use,peak=max(v),day=dates[cut+ix],stage=max(parts,key=lambda tag:parts[tag][ix]),hits=int(sum(v>=1.)),heavy=sum(severe>=1.),days='|'.join(dates[cut+i]for i in np.flatnonzero(v>=1.)),crypto=x['approval'][ix,11],semi=x['approval'][ix,12]))
                    for j in np.flatnonzero(v>=1.):
                        t['breaches'].append(dict(cost=c,key=k,series=use,day=dates[cut+j],peak=v[j],stage=max(parts,key=lambda tag:parts[tag][j]),crypto=x['approval'][j,11],semi=x['approval'][j,12],owed=x['decision'][j,22],gross=sum(abs(x['core'][j]))))
            for dest in (pressureN,side):
                if not (dest/f'daily-{c}.csv').exists():continue
                data=table(dest,'daily-'+c)
                for use in ('raw','risk'):
                    base=pick(data,key=B,series=use)
                    other=[r for r in data if r['key']!=B and r['series']==use]
                    assert len(base)==len(other)==7800
                    def hits(x,field):return {v['day']for v in x if num(v,field)>=1.}
                    for field in ['pressure','heavy']:
                        v=hits(other,field);w=hits(base,field)
                        z0=max(other,key=lambda q:num(q,field))
                        t['union'].append(dict(cost=c,key=z0['key'],series=use,power='1.3'if field=='pressure'else '1.5',hits=len(v),ref=len(w),peak=z0[field],day=z0['day'],case=z0['case'],added='|'.join(sorted(v-w)),removed='|'.join(sorted(w-v))))
        for name,rec in t.items():save(detail,name,rec)
        end(detail,'保留所有正常情景与两条扩展压力诊断。',selected=subject())
    except Exception as e:failed(detail,e);raise
if __name__=='__main__':run()
