"""Repair only the iterable used for walk-forward ranking. Inherit the original 62 normal paths unchanged."""
from lean import *
import lean as initial
failed=initial.single
single=ROOT/'inside-r2'
def protocol():
    p=initial.protocol()
    assert load(failed/'protocol.json')==json.loads(json.dumps(p))
    assert digest(failed/'protocol.json')==load(failed/'failed_run.json')['protocol_sha256']
    p['data_visibility'].update(repair='候选排序仅比较预先允许的可切换集合，保留结构版本作为独立对照。首次计算的正常路径逐个核验，不改参数。',original=digest(failed/'protocol.json'),failure=digest(failed/'failed_run.json'),wrapper=digest(Path(__file__)),runner=digest(HERE/'trial25_r2.py'),files={p.name:digest(p)for p in sorted((failed/'parts').glob('*normal.npz'))})
    return p
