from pathlib import Path
import csv,json,hashlib
def build(base,d):
    root=base/'research'
    def read(name,n):
        path=root/('z8-'+name+'_20261227')
        f=path/(n+'.csv')
        rec=json.loads((path/'results.json').read_bytes())
        sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        assert sha(f)==rec['artifacts_sha256'][f.name] and sha(path/'protocol.json')==rec['protocol_sha256']
        return [r for r in csv.DictReader(f.open(encoding='utf-8-sig')) if r.get('case',r.get('scenario','normal'))=='normal']
    j='jx41-fixed75';a='wx24-check';b='wx38-effects'
    src={j:read(j,'metrics')+read(j,'segments'),a:read(a,'metrics'),b:read(b,'metrics')}
    obs=json.loads((root/'z8-jx41-fixed75_20261227/state.json').read_bytes())['observations']
    ids=[('J01 正式',b,'J'),('WX38-WF',b,'WF'),('WX24-VE',a,'VE'),('JV04',b,'F'),('WX06-D25',b,'W'),('WX38-WFE',b,'WFE'),('JD03',b,'E'),('JX37 仅标的扩张',j,obs[0]),('JX38 慢回收',j,obs[1]),('JX40 慢联合',j,obs[2]),('JX37 双周期原版',j,'Z8.JX37-cycle@0.1.0'),('JX40 联合原版',j,'Z8.JX40-joint@0.1.0')]
    def one(f,k,c,ph):
        x,=[u for u in src[f] if u['key']==k and u['phase']==ph and u['cost']==c]
        return x
    tab=[];md=['# J01 跨分支候选复核　2026-12-27','','固定执行规模 75,000 U，2021-10-06 至 2026-12-10，1,300 个纽约共同收益期。按三仓组合复合指数汇总主／压力成本。以 2025-09-05 收盘分段，终值差是候选相对同段 J01 的累计差。回撤按日历净值。仅整理已冻结历史，未新增试验或改动登记。','','|版本|年化|最大回撤|15%次数|相对终值|无 HYPE 终值差|有 HYPE 终值差|','|---|---:|---:|---:|---:|---:|---:|']
    for name,f,k in ids:
        vals=[]
        for c in ['main','stress']:
            for ph in ['all','pre','post']:
                v=one(f,k,c,ph);ref=one(b,'J',c,ph)
                for family,code in [(j,'Z8.J01-vote-style25@0.1.0'),(a,'J')]:
                    check=one(family,code,c,ph)
                    for q in ['cagr','dd','relative']:assert abs(float(check[q])-float(ref[q]))<1e-8
                    assert check.get('runs15',check.get('n15'))==ref['n15']
                tab.append(dict(name=name,source=f,key=k,cost=c,phase=ph,cagr=v['cagr'],dd=v['dd'],n15=v.get('runs15',v.get('n15')),relative=v['relative']))
            vals.append([format(float(tab[-3][q]),'.2%')for q in ['cagr','dd']]+[tab[-3]['n15']]+[format(float(r['relative']),'.2%')for r in tab[-3:]])
        md.append('|'+name+'|'+'|'.join('／'.join(u)for u in zip(*vals))+'|')
    md.extend(['','第三仓观察清单为 JX37-asset、JX38-release-slow、JX40-joint-slow。JX37 仅标的扩张的增益来自第三仓自身，JX40 慢联合与 JX38 慢回收的增益主要来自释放资金给核心。JX40 联合原版在两档成本均落后。JX40 慢联合和 JX38 慢回收在撤掉 2024-05-20 至 2025-05-08 的干预后均落后。相同历史上的不同分支不可直接相加。无独立前瞻通过记录。','','[第三仓固定规模原报告](data/local/soxs_template/research/z8-jx41-fixed75_20261227/report.md) · [分仓贡献与抗过拟合](data/local/soxs_template/research/z8-jx42-evidence75_20261227/evidence.csv) · [WX40–41](Z8-WX40-41.md) · [WX45–46](Z8-WX45-46.md) · [汇总 CSV](J01-WX-JX.csv) · [复算脚本](j01_wx_jx.py)'])
    with (d/'J01-WX-JX.csv').open('w',encoding='utf-8-sig',newline='')as fh:
        w=csv.DictWriter(fh,list(tab[0]));w.writeheader();w.writerows(tab)
    (d/'J01-WX-JX.md').write_text('\n'.join(md)+'\n','utf8')
    print('\n'.join(md[12:17]))
if __name__=='__main__':build(Path('data/local/soxs_template'),Path('.'))