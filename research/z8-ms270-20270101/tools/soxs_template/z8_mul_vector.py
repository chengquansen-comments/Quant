"""Same tier formula; accelerate only the bounds check on long minute arrays, with exact tests."""
from .z8_mul_serial import *
import importlib
def prep():
    import numpy as np
    from . import z8_jx124_engine as margin
    import inspect
    fn=margin.pressures
    # Nonempty arrays of integer bin indices. No changes to floating point operations or thresholds.
    code=inspect.getsource(fn)
    assert 'assert max(x)<len(caps)' in code
    scope=dict(fn.__globals__)
    exec(code.replace('assert max(x)<len(caps)','assert x.max()<len(caps)'),scope)
    fast=scope['pressures']
    rng=np.random.default_rng(253)
    for length in [1,2,1300,1440,4000]:
        ex=rng.uniform(-.5,.5,(length,7))
        np.testing.assert_array_equal(fast(ex,.4,1.3,.45,.15),fn(ex,.4,1.3,.45,.15))
    return margin,fast
if __name__=='__main__':
    check()
    module,fast=prep()
    from unittest.mock import patch
    with patch.object(module,'pressures',fast):
        for stage in sys.argv[1:]:
            check()
            print(stage,time.strftime('%H:%M:%S'),flush=True)
            importlib.import_module('.z8_mul_'+stage,__package__).run()
            gc.collect()
