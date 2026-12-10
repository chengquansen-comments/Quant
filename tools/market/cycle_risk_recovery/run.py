"""Run v3.0 M0–M1 against individually verified, frozen archive inputs."""
import argparse
import csv
import datetime as dt
from io import StringIO
import json
from pathlib import Path
import subprocess
import traceback

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market.position_trend_surface.analysis import features as price_factors, labels
from tools.market.position_trend_surface.run import series
from tools.market.position_trend_surface.inputs import sha
from .allocation import evaluate
from .analysis import analyze, factors_for


HERE=Path(__file__).parent
DEFAULT=Path("data/local/market_research/crypto_position_trend_surface/v3.0-cycle-risk-recovery")
V2=DEFAULT.parent/"v2.0-m012-20261210"
SOURCE_SHA="684ef04b0603795e9346810d1030267bbb66d239"


def read(path):
    return json.loads(path.read_bytes())


def write(run,path,value):
    atomic_write(run/path,canonical(value))


def freeze(run,protocol):
    raw=(HERE/"protocol.json").read_bytes()
    path=run/"artifacts/protocol.json"
    if path.exists() and path.read_bytes()!=raw:
        raise ValueError("existing research protocol differs")
    atomic_write(path,raw)
    terms=protocol["validation"]
    allocation=run/protocol["B"]["config"]
    settings=read(allocation)
    doc=f"""# v3.0 M0–M1 预注册研究协议

版本 {protocol['id']}。使用截止 {protocol['cutoff']} 的日线档案。历史已参与前轮研究，使用 E2 口径。完整预注册参数与模型矩阵见 [机器协议](artifacts/protocol.json)。

| 任务 | 主目标 | 最低经济效应 |
| --- | --- | --- |
| A 机会 | 365 日对数收益 MSE，R2 同时对照回撤和 SMA365 | 同原点误差下降 {protocol['A']['minimum_skill']:.0%} |
| B 配置 | 同资金终值，独立报告单位、资金加权、时间加权和回撤 | 见 [配置协议]({protocol['B']['config']}) |
| C 下行 | 30 日最大不利波动 MSE，同波动率、下行波动率及 EWMA 对照 | 同原点误差下降 {protocol['C']['minimum_skill']:.0%} |

减半时间使用已发生区块，下一 UTC 日线才生效。1460 日是事前固定尺度。前高使用已经观察到的收盘价。价格风险带用此前 1095 日对数价格对数年龄拟合，并保存逐日预测及样本内残差带。因子考察登记相邻窗口，保留全部结果。信号以已结束日线计算，诊断标签从次日收盘开始。配置实验单列真实交易所日收盘代理，保留资金、执行延迟、现金收益和费用口径。

扩展窗口隔离 h 日，训练必须在隔离前成熟，测试标签在同折成熟。跨周期按实际减半分组。A 和 C 各自采用 Holm、HAC、分折区块自助法、分离标签与最大贡献区间／周期剔除。{terms['gate']}

当前段允许预注册的 M1 价格／时间描述图和有限现货资金实验。多源综合、M5 市场修复二维、杠杆敞口和正式策略比较依后续证据推进。

协议 SHA-256 {sha(raw)}

配置协议 {settings['id']}，SHA-256 {sha(allocation.read_bytes())}
"""
    atomic_write(run/"research_protocol.md",doc.encode())
    write(run,"hypothesis_registry.json",{
        "H1":{"grade":"E0","test":"A growth risk and drawdown versus unconditional/SMA365"},
        "H2":{"grade":"E0","test":"A R2 vs DD/MA365, duration control and R2x exploratory"},
        "H3":{"grade":"E0","test":"A long-window and C short-window MAE conditional on cycle risk"},
        "H4":{"grade":"E0","test":"C price-trend partial proxy plus strong volatility baselines; flow research deferred"},
        "H5":{"grade":"E0","test":"B DCA terminal equity and separate fixed capital with equal financing"},
        "H6":{"grade":"E0","test":"M5–M6 after independent cycle-risk and recovery evidence"},
    })
    write(run,"factor_registry.json",{
        "version":"3.0","factors":protocol["factors"],"parameters":protocol["parameters"],
        "visibility":"archived BTC completed-bar and verified chain event experiment",
        "candidates_deferred":["MVRV","Realized Cap change","sentiment","vintage macro","stablecoin flow","breadth"],
    })
    write(run,"baseline_registry.json",{
        "A":protocol["A"]["models"],"C":protocol["C"]["models"],
        "B":{"DCA":settings["dca"],"fixed_capital":settings["fixed_capital"]},
        "final_only":{"JM8":"frozen native","Z2":"v1.3.0 frozen native crypto sleeve"},
    })
    write(run,"experiment_registry.json",{
        "scope":"M0/M1, M2 data only","protocol_sha256":sha(raw),
        "allocation_protocol_sha256":sha(allocation.read_bytes()),
        "tasks":{section:dict(id=protocol[section]["id"],status="registered") for section in ("A","B","C")},
        "source_phase":"complete source intake required before numerical outcomes",
    })
    return settings


def inputs(run,protocol):
    old=read(V2/"results.json")
    assert sha((V2/"results.json").read_bytes())==protocol["v2_result_sha256"]
    assert sha((V2/"inputs.json").read_bytes())==protocol["v2_input_sha256"]==old["inputs_sha256"]
    assert sha((V2/"protocol.json").read_bytes())==old["protocol_sha256"]
    assert sha((V2/"daily_factors.csv").read_bytes())==old["daily_factors_sha256"]
    v2p=read(V2/"protocol.json")
    interaction=[r for m in old["models"] for r in m["comparisons"] if r["model"]=="M4"]
    screen_pass=[r for r in old["screen"] if r["holdout"]["adjusted_p"] is not None
                 and r["holdout"]["adjusted_p"]<=v2p["stats"]["alpha"]]
    line=next(r for m in old["models"] for r in m["comparisons"] if r["id"]=="30/mae/M3-M1")
    assert len(old["screen"])==162 and len(interaction)==18 and not screen_pass
    assert all(not r["gate"]["passed"] for r in interaction)
    snapshot=read(V2/"inputs.json")["prices"]
    dates=np.arange(np.datetime64(min(snapshot["BTC-REF"])),np.datetime64(protocol["cutoff"])+1)
    data={key:snapshot[key] for key in ("BTC-REF","BTCUSDT")}
    write(run,"artifacts/btc_prices.json",data)
    prices={key:series(dates,raw) for key,raw in data.items()}
    halvings=[]
    for expected,height in zip(protocol["halvings"],[210000,420000,630000,840000],strict=True):
        path=run/f"artifacts/halving-{height}.json"
        block=read(path)
        timestamp=dt.datetime.fromtimestamp(block["timestamp"],dt.timezone.utc)
        assert height==block["height"] and len(block["id"])==64 and expected==timestamp.date().isoformat()
        halvings.append(dict(height=height,date=expected,timestamp=timestamp.isoformat(),
                             research_available_from=str(np.datetime64(expected)+1),hash=block["id"],
                             source=f"https://blockstream.info/api/block/{block['id']}",sha256=sha(path.read_bytes())))
    write(run,"artifacts/halving_timeline.json",halvings)
    with (V2/"daily_factors.csv").open(encoding="utf-8",newline="") as stream:
        historical={r["utc_session"]:r for r in csv.DictReader(stream)}
    scores=[]
    for key in v2p["primary_pair"]:
        scores.append(np.array([float(historical[str(day)][key]) if historical[str(day)][key] else np.nan
                                for day in dates]))
    v2=dict(results_sha256=protocol["v2_result_sha256"],input_sha256=old["inputs_sha256"],
            protocol_sha256=old["protocol_sha256"],ledger_sha256=sha((V2/"ledger.md").read_bytes()),
            report_sha256=sha((V2/"report.html").read_bytes()),screen_n=len(old["screen"]),screen_pass=len(screen_pass),
            interaction_n=len(interaction),interaction_pass=0,v2_30d_mae=line)
    return prices,dates,halvings,scores,v2,v2p


def audit(run,prices,dates,features_by_asset,protocol,v2p):
    cuts=("2015-12-31","2019-12-31","2023-12-31","2025-12-31")
    for key,close in prices.items():
        factor=features_by_asset[key]
        for cutoff in cuts:
            n=int(dates.searchsorted(np.datetime64(cutoff),side="right"))
            altered=close.copy()
            altered[n:]*=np.linspace(1.2,3.,len(close)-n)
            perturbed=price_factors(altered,v2p)
            a=factors_for(altered,dates,1-perturbed["P-C@2.0"],perturbed["T-A@2.0"],
                          protocol["parameters"],protocol["halvings"])
            for name,x in factor.items():
                np.testing.assert_allclose(x[:n],a[name][:n],atol=1e-11,rtol=0,equal_nan=True)
            event_dates=[d for d in protocol["halvings"] if np.datetime64(d)<dates[n-1]]
            if event_dates:
                p=price_factors(close[:n],v2p)
                b=factors_for(close[:n],dates[:n],1-p["P-C@2.0"],p["T-A@2.0"],
                              protocol["parameters"],event_dates)
                for name,x in factor.items():
                    np.testing.assert_allclose(x[:n],b[name],atol=1e-11,rtol=0,equal_nan=True)
            y,z=labels(close,365),labels(altered,365)
            for name in y:
                np.testing.assert_array_equal(y[name][:n-366],z[name][:n-366])
    trajectory=features_by_asset["BTC-REF"]
    t=int(dates.searchsorted(np.datetime64("2022-07-01")))
    x=np.log((dates-np.datetime64("2009-01-03")).astype(int))
    y=np.log(prices["BTC-REF"])
    prior=slice(t-protocol["parameters"]["growth_days"],t)
    beta, intercept=np.polyfit(x[prior],y[prior],1)
    point=beta*x[t]+intercept
    q=np.quantile(y[prior]-(beta*x[prior]+intercept),[.1,.9])+point
    np.testing.assert_allclose([point,*q],[trajectory[k][t] for k in
                    ("growth_center_log","growth_lo_log","growth_hi_log")],rtol=0,atol=1e-11)
    prospective=all(np.isnan(trajectory["time_risk"][dates<=np.datetime64(protocol["halvings"][0])]))
    assert prospective
    note="""# JM8 周期支撑与本轮因果审计

- JM8 研究冻结入口 tools/market/jm8.py 引用 jm7_btc。tools/market/jm7_btc.py 的 read_inputs 绑定 JM6 整合证据，tools/market/jm6.py 复用 JM5 integrated 的 build_targets。这里仅追溯源码和参数线，不把档位账本读入新模型。
- 原始 BTC 周期线自 tools/market/aiyuan_btc_cycle_aligned.py 的 decisions 逐日维护 EMA147，使用当日及已完成前缀的 SMA140 与 EMA147 较高者。tools/market/jm5_bear_cash.py 的 cycle_for 改的是确认边界和保底线的取值，未替换此 band 计算。原支撑带公式未见全历史回填或未来低点锚定。
- JM5 integrated 用 tools/market/jm3_floor_anchors.py 的 levels 构建保底分位线。当前及先前完成收盘构成滚动 730 日 25% 分位，先有 1,400 日预热。该模块另有周低点候选，只有完整左右窗口到达后才更新，未作为所选分位线输入。对照代码本身不验证归档行情的当日原始接收或补档。
- 本轮独立风险带以此前 1095 根完成日线拟合，锁定上一训练窗残差 Q10／Q90 后再与当期收盘比较。与 JM8 支撑带有不同的窗口、时钟和经济含义。
- 四个截止日同时完成参考价与 Binance 现货的未来价格扰动、前缀重算和标签成熟断言。未来减半事件从前缀输入移除，历史因子不变。2022-07-01 独立复算趋势中心及风险带。宏观、链上和情绪序列未进入本轮 A/B/C 的评价，单列可见性准备。
"""
    atomic_write(run/"artifacts/causality_audit.md",note.encode())
    audited_files=[f"tools/market/{name}.py" for name in (
                   "jm8","jm7_btc","jm6","jm5_integrated","jm5_bear_cash","jm3_floor_anchors",
                   "aiyuan_btc_cycle_handoff","aiyuan_btc_cycle_aligned")]
    return dict(prefix_cutoffs=cuts,asset_count=len(prices),next_day_halving_activation=True,
                independent_refit=str(dates[t]),lineage={p:sha(Path(p).read_bytes()) for p in audited_files})


def write_features(run,dates,prices,factors):
    for name,fields in factors.items():
        buf=StringIO()
        writer=csv.writer(buf,lineterminator="\n")
        writer.writerow(["utc_session","close",*fields])
        for i,d in enumerate(dates):
            src=[prices[name][i],*(v[i] for v in fields.values())]
            writer.writerow([str(d),*(format(x,".17g") if np.isfinite(x) else "" for x in src)])
        atomic_write(run/f"factors/{name}.csv",buf.getvalue().encode())


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",type=Path,default=DEFAULT)
    cli.add_argument("--freeze-only",action="store_true")
    args=cli.parse_args()
    run=args.run
    if (run/"results.json").exists():
        raise FileExistsError("completed research is immutable")
    protocol=read(HERE/"protocol.json")
    try:
        settings=freeze(run,protocol)
        if args.freeze_only:
            return
        manifest=run/"sources/source_manifest.json"
        assert manifest.is_file() and SOURCE_SHA in manifest.read_text(encoding="utf-8")
        assert (run/"cowen_evidence_registry.md").is_file()
        for i in (1205,1207,1208):
            name=f"cowen{i}.md"
            expected=subprocess.check_output(["git","show",f"{SOURCE_SHA}:docs/research/cowen/{name}"])
            assert expected==(run/"sources"/name).read_bytes()
        price,dates,halvings,v2_pair,v2,v2p=inputs(run,protocol)
        btc=factors_for(price["BTC-REF"],dates,1-v2_pair[0],v2_pair[1],protocol["parameters"],protocol["halvings"])
        spot=price_factors(price["BTCUSDT"],v2p)
        spot_features=factors_for(price["BTCUSDT"],dates,1-spot["P-C@2.0"],spot["T-A@2.0"],
                                  protocol["parameters"],protocol["halvings"])
        features={"BTC-REF":btc,"BTCUSDT":spot_features}
        proof=audit(run,price,dates,features,protocol,v2p)
        write_features(run,dates,price,features)
        print("Source, v2.0 and causal feature audits passed",flush=True)
        result=dict(version=protocol["id"],grade="E2",forward_n=0,inheritance=v2,halvings=halvings,causality=proof,
                    A=analyze(price["BTC-REF"],btc,dates,"A",protocol),
                    C=analyze(price["BTCUSDT"],spot_features,dates,"C",protocol),
                    B=evaluate(dates,price["BTCUSDT"],btc,protocol["halvings"],settings))
        result["produced_at_utc"]=dt.datetime.now(dt.timezone.utc).isoformat()
        result["provenance"]=dict(
            git_head=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
            source_commit=SOURCE_SHA,
            code={p.name:sha(p.read_bytes()) for p in sorted(HERE.glob("*.py"))},
            input_evidence={str(p.relative_to(run)):sha(p.read_bytes()) for p in [
                run/"artifacts/protocol.json",run/"artifacts/btc_prices.json",manifest,
                run/protocol["B"]["config"],run/"factors/BTC-REF.csv",run/"factors/BTCUSDT.csv"]})
        write(run,"results.json",result)
        print("Frozen results written",flush=True)
    except Exception:
        seq=len(list((run/"experiments").glob("failed_run_*.json")))+1
        write(run,f"experiments/failed_run_{seq:02d}.json",dict(protocol=protocol["id"],
              occurred_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),trace=traceback.format_exc()))
        raise


if __name__=="__main__":
    main()
