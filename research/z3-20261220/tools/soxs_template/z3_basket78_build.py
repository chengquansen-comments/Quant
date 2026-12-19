from .z3_basket78 import *
from . import z3_basket78 as inp
from tools.data_center.storage import atomic_write,canonical
import inspect
def produce(c,slip,env,market,goals,book,scale):
    market7=read_json(s.OLD)[c]['market']|read_json(s.TAIL)['scenario'][c]['market']
    # Preserve V7 leg valuation. Replace the two stitched engines by one continuous JM8 segment.
    code=inspect.getsource(s.panel)
    code=code[:code.index('    seam =')] + """    seam = -1
    left = right = crypto_segment(pre['engine'],pre_market,plan[0],slip,pre['parent'],pre['opts'],times)
""" +code[code.index('    data = shared.prepare'):]
    scope=dict(vars(s))
    exec(code,scope)
    b=scope['panel']((env,c,slip,env,market,None,None,None,None,None,None),(goals,None),book,market7)
    prefix=b['dates'].index(x.SEAM)
    ref=read_json(s.RUN/'ledger.json')[c]
    for name in ('shares','signed','parts','returns'):
        np.testing.assert_allclose(np.array(b[name])[:prefix],np.array(ref[name])[:prefix],rtol=1e-8,atol=1e-10)
    assert not np.any(np.array(b['signed'])[:,:,3])
    sig={day:dict(mult=v,signal=[goals[day].get(k,0.)*v for k in s.CRYPTO]) for day,v in scale.items() if day in goals}
    result=dict(book=book,panel=b,signal=sig,goals=goals)
    atomic_write(RUN/(c+'.json'),canonical(result))
if __name__=='__main__':
    freeze()
    ensure=read_json(RUN/'protocol.json')
    assert ensure['data_visibility']['inputs'][Path(inp.__file__).relative_to(x.Z1.REPO).as_posix()]==digest(Path(inp.__file__))
    inp.run(produce)
