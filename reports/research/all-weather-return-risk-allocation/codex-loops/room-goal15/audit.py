"""Independent replay of yearly qualification, path attribution and signal support from archived data."""
from pathlib import Path
from datetime import date
import argparse,json,hashlib
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
def read(f):return pd.read_csv(f,float_precision="round_trip")
def stat(r,days):
    years=((date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days+1)/365.2425
    x=np.r_[1.,(1+r).cumprod()]
    return x[-1]**(1/years)-1,(1-x/np.maximum.accumulate(x)).max(),-np.sort(r)[:int(np.ceil(.05*len(r)))].mean()
def segments(v):return np.flatnonzero(np.diff(np.r_[0,np.array(v,dtype=int),0])).reshape(-1,2)
def audit(e):
    for path,h in json.loads((ROOT/'freeze.json').read_text()).items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==h,path
    v=read(ROOT/'versions.csv').set_index('key')
    r=read(e/'returns.csv.gz')
    t=read(e/'training.csv');s=read(e/'selection.csv')
    dates=r.date.to_numpy()
    assert len(v)==51 and v.version.is_unique
    assert r.date.is_monotonic_increasing and r.date.is_unique
    assert len(t)==len(t.drop_duplicates(['key','year','source']))
    for z in t.itertuples():
        assert z.source in v.index and v.loc[z.source,'role']!='posthoc'
        horizon={'L10b':3,'L10c':7}.get(z.key,5)
        m=(dates>=str(z.year-horizon))&(dates<str(z.year))
        assert dates[m][0]==z.begin and dates[m][-1]==z.end
        scores=[];admit=True
        for mode in ('regular','high'):
            c,d,w=stat(r[z.source+'_'+mode].to_numpy()[m],dates[m])
            raw=stat(r['WALK_'+mode].to_numpy()[m],dates[m])[0]
            growth=z.key.startswith('L09')
            if not growth:admit &= d<=.10 and w<=.0125856
            scores.append(c-raw if growth else c)
            np.testing.assert_allclose([c,d,w],[getattr(z,mode+'_'+j)for j in ['cagr','max_drawdown','daily_es95']],rtol=0,atol=1.e-10)
        if growth:admit &= min(scores)>1.e-12
        assert abs(z.score-min(scores))<1.e-10 and z.admit==admit
    goals=read(e/'targets.csv')
    for z in s.itertuples():
        original=t[(t.key==z.key)&(t.year==z.year)&(t.admit==1)].sort_values('score',ascending=False,kind='stable')
        h=original.source.tolist()[:2 if z.key=='L10a' else 1]
        assert len(original)==z.admitted
        if not h:h=['WALK'if z.key.startswith('L09')else 'L01']
        assert z.selected=='+'.join(h)
    a=read(e/'checkpoints.csv')
    b=read(e/'five.csv');b=b[b['mode']=='regular'].set_index('key')
    assert len(a)==10
    for c in ['wood5','wood21','false5','up','down','es','turnover','over10','cagr','max_drawdown']:
        np.testing.assert_allclose(b.loc[a.key,c],a[c],atol=1.e-10)
    old=ROOT/'audit_before'
    change={}
    if old.exists():
        x=read(old/'selection.csv');change['selections_changed']=int((x.selected!=s.selected).sum())
        before=read(old/'early_targets.csv');after=goals[goals.key=='L08a']
        w='SPY TLT IEF GLD DBC QQQ BIL'.split()
        change['early_path_target_changes']=list(before.signal[(np.abs(before[w].values-after[w].values).max(1)>1.e-9)])
        orig=read(old/'checkpoints.csv')
        change['changed_primaries']=list(a.key[abs(orig.cagr-a.cagr)>1.e-10])
    sig=read(e/'signals.csv')
    rows=[]
    def support(k,label,x):
        x=np.asarray(x,dtype=bool)
        assert len(x)==222
        for side,mask in [('on',x),('off',~x)]:
            seg=segments(mask)
            rows.append(dict(key=k,state=label,side=side,months=mask.sum(),runs=len(seg),years=len(set(month[mask].str[:4]))))
    month=goals[goals.key=='WALK'].execution.reset_index(drop=True)
    for k,q in sig.groupby('key'):
        if k.startswith('L02'):support(k,'actually_held',q.kept>1.e-8)
        if k.startswith('L03'):support(k,'high_qqq',q.share>.5)
        if k.startswith(('L04','L06')):support(k,'positive_increment_request',q.extra>1.e-8)
        if k.startswith('L05'):support(k,'active',q.active>1.e-8)
        if k.startswith(('L07','L08')):support(k,'reduced',q.scale<1.-1.e-10)
        if k.startswith('L08'):support(k,'deep',q.scale<=.50+1.e-10)
    pd.DataFrame(rows).to_csv(e/'support.csv',index=False)
    result=dict(trials=len(v),training_rows_checked=len(t),annual_choices_checked=len(s),five_checked=len(a),**change)
    (e/'annual_audit.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=ROOT/'replay')
    audit(p.parse_args().out)

