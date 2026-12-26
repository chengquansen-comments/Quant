"""Run from the Quant root. Observe only the existing J01 path. No private inputs."""
from pathlib import Path
import json, sys, hashlib
sys.path.insert(0,str(Path.cwd()))
from tools.soxs_template import z8_wx01_ledger as w

home=Path(__file__).resolve().parent
out=w.R/'z8-sw01_20261226'
mix=w.R/'z8-jmix195_20261225'
panel=w.R/'z8-cashonly247-input_20261224'
wx=[w.folder,w.study,w.R/'z8-wx03-review-r2_20261226',w.R/'z8-wx04-frontiers_20261226',w.R/'z8-wx05-links-r2_20261226']
j30=w.base.root
def protocol():
    record=w.registration.configuration()
    assert record['strategy']==w.j1 and not record['orders_enabled']
    sources={p.name:w.verified(p) for p in wx+[j30,mix]}
    sources[panel.name]=w.verify(panel)
    source=w.read_json(j30/'protocol.json')
    for n,h in w.read_json(w.folder/'protocol.json')['data_visibility'].items():
        if n=='accounting':assert w.digest(Path(w.fixed.__file__))==h
    return dict(strategy_id='Z8.SW01',strategy_version='1.0.0',baseline=w.j1,controls=[w.j1],variants={},
      capital=75000,costs=source['costs'],windows=source['windows'],execution=source['execution'],
      data_visibility=dict(sha256=sources,upstream='49e2afd61a3f2884b47aa0d05800ca615513ac78',
        code={Path(f).name:w.digest(Path(f)) for f in [__file__,w.base.__file__,w.fixed.__file__,w.__file__]},
        timing='旧共同收盘 t 决策，t+1 结算，严禁回填新时钟。按 982 分段，跨段标签剔除。先验仅含 t 当期决策资料和此前到期结果。'),
      parameters=dict(groups=source['parameters']['events'],h=[1,5,21,63],q=[.75,.9,.95],start=504,split=982,
        premise='行业与币圈趋势提供两种有同步尾险的收益来源。第三仓可分散也可阻碍核心恢复。预留不保证可用。若尾部同跌、回收慢、增量仅靠单次纳入或试错挤出核心则不支持更新。已知历史和既有观察，先冻结本轮派生统计，非盲测。',
        water='R=第三仓预留，O旧仓，G目标，P=R-max(O,G)。回收=(O-G)+与次开盘净售孰小。再生按R下降后回到原R的非重叠用时含删失。D_h=max(0,R_t-min未来h期R)；Q用截至t-1成熟全部历史分位，主90%，75/95对照。P覆盖Q和D按总额上限聚合，缺口、频率、校准、每h期抽样。另算七腿目标逐腿绝对名义正差合计的未来峰值，不抵旧仓，不与P相加。压力余量85%减上期双核压力，仅代理。',
        wood='统一四币目标、持有、净贡献；195全六项126收益正分月首排名、目标、持有、损益。核验再现原账本，禁止补造候选历史。WX02各自外尺，第三仓用双核混合，5/21、21/63主、42/126。按原修复事件隔21，成功与失败均保留，比较5/21期损益、逆向、持仓、撤最佳与前三。势能仅事后。',
        attribution='主压各自复核，按起始日、年份、前后段、13冻结组、周期；净现金与可加对数贡献、仓位、换手、尾部、共同亏损、费用。复核原生与执行扰动。'),
      scoring='事后描述，无新交易、参数搜索、冠军或自动晋升。金额覆盖分母为零留空，稀疏分组不推断。保留原失败及前瞻空缺。重算须逐日对齐原净值/三仓/库存。无全池资料不估发现率。')

if __name__=='__main__':
    out.mkdir(exist_ok=True)
    w.freeze(out,protocol())
    print('frozen',w.digest(out/'protocol.json'))
