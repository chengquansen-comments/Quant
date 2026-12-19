"""Descriptive overlap of sleeve gross utilization. No trading signals or fills."""
from pathlib import Path
import hashlib
import json
import numpy as np

source = Path('data/local/soxs_template/research/z2-baseline-transfer-audit_20261219')
record = json.loads((source/'results.json').read_bytes())
for name,expected in {'protocol.json':record['protocol_sha256'],**record['artifacts_sha256']}.items():
    assert hashlib.sha256((source/name).read_bytes()).hexdigest()==expected
lines = ['# Z2 两仓名义敞口错位诊断 v0.1.0','',
    '2021-10-06 至 2026-12-10，共 1301 个纽约共同收盘，早期含代理。每仓总名义除以自身权益。接收侧超过 100%，另一侧低于表内观察线。连续满足条件计一段。回升按每段首日后五个共同收盘内原低仓侧达到自身权益 100% 计，尾段缺样不计。各天及相邻段可能相关。','',
    '|成本|低仓侧|观察线|天数|连续段|五日内回升段／完整段|','|---|---|---:|---:|---:|---:|']
notes = []
for cost,book in json.loads((source/'ledger.json').read_bytes()).items():
    days = book['dates']
    gross = np.array(book['marks'])[book['sessions'].index(days[0]):,:,1]
    assert len(gross)==len(days)==1301
    for i,label in enumerate(('加密','V7')):
        for cutoff in (.25,.5,1.):
            mask = (gross[:,i]<cutoff)&(gross[:,1-i]>1)
            starts = np.flatnonzero(mask & ~np.r_[False,mask[:-1]])
            complete = [s for s in starts if s+5<len(days)]
            rebound = sum(max(gross[s+1:s+6,i])>=1 for s in complete)
            lines.append(f'|{cost}|{label}|{cutoff:.0%}|{sum(mask)}|{len(starts)}|{rebound}/{len(complete)}|')
    notes.append(f"{cost} 两仓均超过自身权益 100% 的共同收盘有 {sum((gross>1).all(axis=1))} 个。")
lines += ['',*notes,'','这些计数只反映名义敞口。实际可调资金、保证金占用、原始加仓意图、被拒订单与新增收益仍需分别核实。','',
          '[计算代码](../../tools/soxs_template/z2_sleeve_overlap.py) · [来源账本](../../data/local/soxs_template/research/z2-baseline-transfer-audit_20261219/ledger.json)']
Path('reports/z2/sleeve-overlap.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
print(*lines[6:12],sep='\n')
