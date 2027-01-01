"""核对相对目录中的 MS275E 发布文件。只使用 Python 标准库。"""
from hashlib import sha256
import json
from pathlib import Path

root = Path(__file__).resolve().parent
def read(f):
    return json.loads((root/f).read_bytes())

def digest(f):
    return sha256((root/f).read_bytes()).hexdigest()

if not __debug__:
    raise RuntimeError('须启用断言')
checks = read('manifest.json')
for f,expected in checks.items():
    assert digest(f) == expected, f
reg = 'data/local/soxs_template/research_champions/'
role = read('runbooks/official-portfolio-review.json')
ptr = read(reg+role['pointer'])
record = read(reg+ptr['record'])
assert role['registration'] == ptr['sha256'] == digest(reg+ptr['record'])
assert role['strategy'] == ptr['strategy'] == record['strategy'] == 'Z8.MS275E@0.1.0'
assert role['entry_point'] == ptr['entry_point'] == record['entry_point']
assert record['runbook'] == role['runbook']
assert digest('runbooks/'+role['runbook']) == record['runbook_sha256']
for data in (ptr,record):
    assert data['read_only'] and not data['orders_enabled'] and not data['auto_promote']
    assert not data['qualified']
proof = reg+'ms275e-v0.1.0/parity.json'
assert digest(proof) == record['evidence']['parity']
assert read(proof)['binding'] == record['evidence']['binding']
assert len(read(proof)['parity']) == 4 and read(proof)['history_only']
assert record['validation']['counts'] == {'通过':32,'未通过':29,'证据不足':19}
for name in ('z8_ms275e_official','z8_ms275e_proof','z8_ms275e_review'):
    assert digest('tools/soxs_template/'+name+'.py') == record['evidence']['code'][name]
print(role['strategy'],len(checks),'项已核对')
