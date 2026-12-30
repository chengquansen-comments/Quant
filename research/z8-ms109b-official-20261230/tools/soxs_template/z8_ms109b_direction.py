"""Read-only verification of the independent SMH direction subaccount only."""
from .z8_ms109b_official import check,ID,DATA,write_frozen,digest
from .z8_jlr96_review import clock,account,precheck
from tools.soxs_template import z8_jlv_semi as semi,z8_msz_semi as reduced,weather_v7_review_plan as weather,weather_bn_substitute_study as e
import numpy as np, inspect
from pathlib import Path
from unittest.mock import patch
def collect():
    day=clock.latest(account.now())
    check(__debug__ and precheck()['outputs']['main']['day']==day,'收盘未齐')
    m=weather.REPORTS/f'v7_{day.replace("-","")}_close_inputs'
    for name in ('recent_bounded','mix_bounded'):weather.verify_manifest(next((m/name).glob('*/manifest.json')),day)
    code=inspect.getsource(e.refresh_bundle).split("    assert all(signals")[0]+'    return signals\n'
    ns=dict(vars(e));exec(code,ns)
    with patch('socket.socket.connect',side_effect=ValueError('offline')):
     signals=ns['refresh_bundle']({},m)
    a,vc=semi.engine8();sv=semi.sv
    prefix=sv.prev.compiled[0]
    assert all(signals.get(d)==r for d,r in prefix.items()) and list(signals)[-1]==day
    def blend(d):return sv.rules['cool' if d>='2021-10-06'else sv.ref]
    warm=vc(blend)('SMH',signals,None)
    res=reduced.direction(signals,warm,'2021-10-06')
    x=Path('data/local/soxs_template/research/z8-sv43-r_20261229/inside2/main-SV44-live.npz')
    with np.load(x)as z:
        ds=z['dates'].tolist()
        assert len(ds)==1301 and all(res[d][0]==z['phase'][i] for i,d in enumerate(ds))
        assert all((res[d][1]or 'cash')==z['symbol'][i] for i,d in enumerate(ds))
        np.testing.assert_allclose(np.array([res[d][2:] for d in ds]),z['size'],atol=1.e-10,rtol=0)
    row=signals[day]['SMH']
    v=dict(strategy=ID,day=day,source=digest(clock.HOME/(day+'.json')),prefix=len(prefix),matched_direction=len(ds),last=res[day],previous=list(res.values())[-2],above200=bool(row['above200']),drawdown=float(row['dd']),scope='SMH_direction_only',orders_enabled=False)
    dest=DATA/'private'/'ms109b'/('direction-'+day+'.json')
    dest.parent.mkdir(parents=True,exist_ok=True)
    write_frozen(dest,v)
    return v
if __name__=='__main__': print(collect())