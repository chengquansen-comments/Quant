"""Descriptive screening only. No portfolio weights or signals are fitted."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np

root = Path('data/local')
z2 = root/'soxs_template/research/z2-baseline-transfer-audit_20261219'
funds = root/'sqqq_allweather/gold_replacement/20261127T023410_418060Z'
files = {'GLD':'gold','KMLM':'kmlm','DBMF':'dbmf','DBC':'commodities','VTIP':'tips','BIL':'bills'}


def read(path):
    return json.loads(path.read_bytes())


def run():
    source = read(z2/'results.json')
    for file,digest in {'protocol.json':source['protocol_sha256'],**source['artifacts_sha256']}.items():
        assert sha256((z2/file).read_bytes()).hexdigest()==digest
    books = read(z2/'ledger.json')
    lines = ['# Z2 第三仓相关性与尾部观察 v0.1.0','',
        '2022-02-01 至 2026-10-16，纽约共同收盘，含早期代理。按两仓保护后各自单位净值识别同跌，按正式组合日收益排序取最差 5%。每列为对应 ETF 自身收益，未加入 Z2 复利回测。','',
        '|资产|成本|与加密相关|与 V7 相关|与 Z2 相关|年化波动|两仓同跌均收益|尾部均收益|尾部上涨日|尾部均收益/日波动|前段尾部均收益|后段尾部均收益|',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    hashes = {}
    for cost,b in books.items():
        series = {}
        for symbol,file in files.items():
            path = funds/f'standalone_full_{cost}_{file}.json'
            hashes[path.name] = sha256(path.read_bytes()).hexdigest()
            series[symbol] = {r['date']:r['close'] for r in read(path)['ledger']}
        dates = [d for d in b['dates'] if '2022-02-01'<=d<='2026-10-16']
        assert all(sorted(rows)==dates for rows in series.values())
        i = b['sessions'].index(dates[0])
        j = b['dates'].index(dates[0])
        marks = np.array(b['marks'])[i:i+len(dates),:,0]
        values = np.column_stack([marks,b['base'][j:j+len(dates)],*[list(s[d] for d in dates) for s in series.values()]])
        ret = values[1:]/values[:-1]-1
        both = (ret[:,0]<0)&(ret[:,1]<0)
        def tail(data):
            return data[np.argsort(data[:,2])[:int(np.ceil(len(data)*.05))]]
        worst = tail(ret)
        split = dates.index('2023-12-29')
        print(cost,len(ret),both.sum(),len(worst),worst[:,2].mean())
        for k,s in enumerate(series,3):
            a = ret[:,k]
            c = np.corrcoef(ret.T)[k,:3]
            sd = a.std(ddof=1)
            lines.append(f'|{s}|{cost}|{c[0]:.3f}|{c[1]:.3f}|{c[2]:.3f}|{sd*np.sqrt(252):.2%}|{a[both].mean():+.3%}|{worst[:,k].mean():+.3%}|{sum(worst[:,k]>0)}/{len(worst)}|{worst[:,k].mean()/sd:+.3f}|{tail(ret[:split])[:,k].mean():+.3%}|{tail(ret[split:])[:,k].mean():+.3%}|')
    lines+=['','前后段按 2023-12-29 收盘划分，分别重新识别最差 5%。仅作候选筛查，未检验加入第三仓后的交易成本、调拨、杠杆或未来收益。','',
        '[复算代码](../../tools/soxs_template/z2_third_sleeve_screen.py) · [Z2 来源](../../data/local/soxs_template/research/z2-baseline-transfer-audit_20261219/README.md)','',
        '## 工作区独立净值文件 SHA-256','',*[f'- {k}  `{v}`' for k,v in hashes.items()]]
    Path('reports/z2/third-sleeve-screen.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__=='__main__':
    run()
