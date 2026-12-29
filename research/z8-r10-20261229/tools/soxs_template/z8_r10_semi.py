"""Long history V7 legs, frozen treatment at the 2017 inception."""
from .z8_r10_source import HOME,ROOT
from . import z8_jlv_semi as semi, z8_jlc60r_official as r, z8_jlr96_official as b
from .z6_k84_r3 import freeze,finish,verify,store,digest
from tools.market.jm8_v11 import write_frozen
from pathlib import Path
import numpy as np
import traceback

OUT=HOME/'z8-r10-semi_20261229'
def run():
    r.identity();b.identity()
    OUT.mkdir(exist_ok=True)
    deps=[semi.sm,semi.ZV,semi.SV/'inside']
    proto=dict(strategy_id='Z8.R10-V',strategy_version='0.1.0',variants=['Z8.R10-V-cool@0.1.0','Z8.R10-V-guarded@0.1.0'],
        baseline=b.ID,controls=[r.ID,b.ID],windows=['2017-01-03','2026-12-10'],capital='仓内归一，按原份额，不择优',
        data_visibility=dict(inputs={str(p.relative_to(HOME)):verify(p)for p in deps},scripts={p.name:digest(p) for p in [Path(__file__),Path(semi.__file__),Path(semi.sv.__file__)]}),
        parameters=dict(directions=['cool','exact'],early=True,post_check='normal 1301'),
        costs=['main','stress'],execution='原日级确认、原半导体成交和费用。2017年起即启用各自方向规则，另按原交接时钟复现末1301点。',
        scoring='不选参。双成本复算名义、资金和成交，标准开账逐项核验。作为三仓历史延伸输入。')
    freeze(OUT,proto)
    fn,_=semi.engine8()
    ds=semi.sv.a.history
    assert len(ds)==2499 and ds[0]=='2017-01-03'and ds[-1]=='2026-12-10'
    for key,folder,fil in [('cool',semi.sm,'cool'),('exact',semi.ZV,'guarded')]:
        for c in ('main','stress'):
            normal=fn((c,key,'normal',None))
            with np.load(folder/f'{c}-{fil}.npz')as src:
                for q,target in [('x','x'),('exp','e')]:np.testing.assert_allclose(normal[q][-1301:],src[target],rtol=1.e-10,atol=1.e-10)
            x=fn((c,key,'early',None))
            store(OUT/f'{c}-{key}.npz',dates=ds,**{k:x[k]for k in ['x','exp','flow','turn']})
            print(key,c,len(x['x']),flush=True)
    finish(OUT,dict(verified=4,orders=False,history_only=True))
    print(verify(OUT))
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (OUT/'protocol.json').exists()and not(OUT/'results.json').exists():
            write_frozen(OUT/'failed_run.json',dict(protocol_sha256=digest(OUT/'protocol.json'),error=str(e)[:320]))
        raise
